"""題材／細產業網頁資料（像 MUSE：細產業一個 + 題材小標籤，有人創高的題材亮火）。不連網。

來源：
  data/fine_industry.csv  每檔一個細產業（fine_industry.py，富邦產業併成固定 150 個）
  data/themes.csv         題材成分（themes.py，FinLab 公開概念股清單每天收盤後更新＋手動補的）
  data/netbuy_summary.csv 名稱、今日漲停、創100日新高
熱度規則同 heat.py：今天創 100 日新高家數 → 漲停家數 → 平均漲幅；沒有創高資料時改用 漲停 → 平均漲幅。
題材裡只要有一檔今天創 100 日新高就亮火（hi > 0）。

輸出 data/theme_site.json：
  date 價量日, basis, src 題材來源日期, fine [[排名, 細產業, 大類, 創高, 漲停, 檔數, 平均漲幅]...],
  theme [[排名或0, 題材, 創高, 漲停, 檔數, 平均漲幅]...]（全部題材，排名 0 = 今天沒熱度）,
  s {代號: [名稱, 細產業, [題材...]]}
"""
import json
import os

import pandas as pd

from heat import daily_change

OUT = "data/theme_site.json"


def rank(df, col, basis):
    g = df[df[col] != ""].groupby(col).agg(hi=("hi", "sum"), lim=("lim", "sum"), n=("c", "size"), avg=("chg", "mean")).reset_index()
    keys = ["hi", "lim", "avg"] if basis == "創高100" else ["lim", "avg"]
    g = g.sort_values(keys, ascending=False).reset_index(drop=True)
    hot = g[keys[0]] > 0
    g["rank"] = 0
    g.loc[hot, "rank"] = range(1, int(hot.sum()) + 1)
    return g


def r2(x):
    return None if pd.isna(x) else round(float(x), 2)


def main():
    f = pd.read_csv("data/fine_industry.csv", dtype={"代號": str}, encoding="utf-8", keep_default_na=False)
    fine = dict(zip(f["代號"], f["細產業"]))
    big = dict(zip(f["細產業"], f["大類"]))
    themes = {}
    src = ""
    if os.path.exists("data/themes.csv"):
        t = pd.read_csv("data/themes.csv", dtype={"代號": str}, encoding="utf-8", keep_default_na=False)
        for c, name in zip(t["代號"], t["題材"]):
            themes.setdefault(c, []).append(name)
        src = max((d for d in t["來源日期"] if d), default="")
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last")
    names = dict(zip(n["代號"], n["名稱"]))
    ni = n.set_index("代號")
    lim = pd.to_numeric(ni.get("今日漲停"), errors="coerce").fillna(0)
    hi = pd.to_numeric(ni["創100日新高"], errors="coerce").fillna(0) if "創100日新高" in ni else pd.Series(dtype=float)
    chg, day = daily_change()
    basis = "創高100" if (hi > 0).any() else "漲停"

    codes = sorted(set(names) | set(fine))
    df = pd.DataFrame({"c": codes})
    df["fine"] = df["c"].map(fine).fillna("")
    df["lim"] = df["c"].map(lim).fillna(0)
    df["hi"] = df["c"].map(hi).fillna(0)
    df["chg"] = df["c"].map(chg)
    long = df[["c", "lim", "hi", "chg"]].merge(
        pd.DataFrame([(c, x) for c, xs in themes.items() for x in xs], columns=["c", "theme"]), on="c", how="right")
    long[["lim", "hi"]] = long[["lim", "hi"]].fillna(0)

    gf = rank(df, "fine", basis)
    gt = rank(long, "theme", basis)
    out = {
        "date": day, "basis": basis, "src": src,
        "fine": [[int(r["rank"]), r["fine"], big.get(r["fine"], ""), int(r["hi"]), int(r["lim"]), int(r["n"]), r2(r["avg"])]
                 for _, r in gf.iterrows()],
        "theme": [[int(r["rank"]), r["theme"], int(r["hi"]), int(r["lim"]), int(r["n"]), r2(r["avg"])] for _, r in gt.iterrows()],
        "s": {c: [names.get(c, ""), fine.get(c, ""), themes.get(c, [])] for c in codes},
    }
    # 新聞題材候選（theme_news.py）：跟 FinLab 題材分開放，n[代號] = [[題材, 篇數, 家數, 過門檻天數], ...]（3 天會自動升成正式題材）
    if os.path.exists("data/theme_news.json"):
        nw = json.load(open("data/theme_news.json", encoding="utf-8"))
        n = {}
        for c, o in nw.get("stocks", {}).items():
            cur = set(themes.get(c, [])) | {fine.get(c, "")}
            a = [[t, v["n"], len(v["src"]), v.get("days", 1)] for t, v in o.get("res", {}).items() if v.get("st") == "新候選" and t not in cur]
            if a:
                n[c] = a
        out["n"] = n
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    lit = [r for r in out["theme"] if r[2] > 0]
    print(f"已寫入 {OUT}：{day}，依據 {basis}，題材來源 {src or '（還沒有題材資料）'}；{len(codes)} 檔，"
          f"細產業 {len(out['fine'])}、題材 {len(out['theme'])}（今天亮火 {len(lit)}）；{os.path.getsize(OUT) / 1024:.0f} KB", flush=True)
    print("細產業熱度前 10：" + "、".join(f"{r[1]}({r[3]}/{r[4]})" for r in out["fine"][:10]), flush=True)
    print("題材熱度前 10：" + "、".join(f"{r[1]}({r[2]}/{r[3]})" for r in out["theme"][:10]), flush=True)


if __name__ == "__main__":
    main()
