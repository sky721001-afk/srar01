"""全站產業 / 題材（使用者自己的分類）網頁資料。不連網，只讀 data/ 裡已經有的檔案。

來源：
  data/theme_user.csv   使用者自己手打的「產業」（大分類）和「核心分類」（題材），原文照用，只有使用者確認才改。
  data/industry.csv     使用者沒分類的股票（多半是新上市），產業改用富邦所屬產業，跳過一個字的原料名（金、銅、鉛…）。
  data/revenue_mix.csv  富邦營收比重（每週），只給滑過看。

熱度：用使用者的「產業」算（一檔一個產業），規則和 heat.py 一樣：
  今天創 100 日新高家數 → 漲停家數 → 平均漲幅；沒有創高資料時改用 漲停 → 平均漲幅。
核心分類也照同一套排一份（之後題材熱度用）。

輸出：
  data/theme_web.json   date, basis, ind 產業排名, core 核心分類排名, s 每檔 [產業, 核心分類, 來源 u=你的/f=富邦, 產業熱度排名或0]
  data/revenue_mix.json 每檔營收比重原文（另外一個檔，網頁有需要才讀）
"""
import json
import os

import pandas as pd

from heat import daily_change

USER = "data/theme_user.csv"
FUBON = "data/industry.csv"
MIX = "data/revenue_mix.csv"
OUT = "data/theme_web.json"
OUT_MIX = "data/revenue_mix.json"
TOP_LIST = 40      # 排名表只放前幾名（熱度標籤只標前 10，見網頁）


def fubon_fallback():
    if not os.path.exists(FUBON):
        return {}
    f = pd.read_csv(FUBON, dtype={"代號": str}, encoding="utf-8-sig", keep_default_na=False)
    out = {}
    for c, s in zip(f["代號"], f["所屬產業"]):
        parts = [p for p in str(s).split("｜") if p]
        pick = next((p for p in parts if len(p) > 1), parts[0] if parts else "")
        if pick:
            out[c] = pick
    return out


def rank(df, col, basis):
    g = df[df[col] != ""].groupby(col).agg(hi=("hi", "sum"), lim=("lim", "sum"), n=("c", "size"), avg=("chg", "mean")).reset_index()
    keys = ["hi", "lim", "avg"] if basis == "創高100" else ["lim", "avg"]
    g = g[g[keys[0]] > 0].sort_values(keys, ascending=False).reset_index(drop=True)
    g["rank"] = range(1, len(g) + 1)
    return g


def main():
    u = pd.read_csv(USER, dtype={"代號": str}, encoding="utf-8-sig", keep_default_na=False)
    user = {c: (i.strip(), k.strip()) for c, i, k in zip(u["代號"], u["產業"], u["核心分類"])}
    fb = fubon_fallback()
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last")
    codes = sorted(set(n["代號"]) | set(user))
    rows = []
    for c in codes:
        ind, core = user.get(c, ("", ""))
        src = "u"
        if not ind:
            ind, src = fb.get(c, ""), "f"
        rows.append([c, ind, core, src])
    df = pd.DataFrame(rows, columns=["c", "ind", "core", "src"])

    ni = n.set_index("代號")
    lim = pd.to_numeric(ni.get("今日漲停"), errors="coerce").fillna(0)
    hi = pd.to_numeric(ni["創100日新高"], errors="coerce").fillna(0) if "創100日新高" in ni else pd.Series(dtype=float)
    chg, day = daily_change()
    basis = "創高100" if (hi > 0).any() else "漲停"
    df["lim"] = df["c"].map(lim).fillna(0)
    df["hi"] = df["c"].map(hi).fillna(0)
    df["chg"] = df["c"].map(chg)

    gi = rank(df, "ind", basis)
    gc = rank(df, "core", basis)
    ir = dict(zip(gi["ind"], gi["rank"]))

    def lst(g, col):
        return [[int(r["rank"]), r[col], int(r["hi"]), int(r["lim"]), int(r["n"]),
                 None if pd.isna(r["avg"]) else round(float(r["avg"]), 2)] for _, r in g.head(TOP_LIST).iterrows()]

    out = {"date": day, "basis": basis,
           "ind": lst(gi, "ind"), "core": lst(gc, "core"),
           "s": {r.c: [r.ind, r.core, r.src, int(ir.get(r.ind, 0))] for r in df.itertuples()}}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    nu = int((df["src"] == "u").sum())
    print(f"已寫入 {OUT}：{day}，依據 {basis}；{len(df)} 檔（你的分類 {nu}、富邦補 {len(df) - nu}；有核心分類 {int((df['core'] != '').sum())}）；"
          f"檔案 {os.path.getsize(OUT) / 1024:.0f} KB", flush=True)
    print("產業熱度前 10：" + "、".join(f"{r[1]}(創高{r[2]}/漲停{r[3]})" for r in out["ind"][:10]), flush=True)
    print("核心分類前 10：" + "、".join(f"{r[1]}(創高{r[2]}/漲停{r[3]})" for r in out["core"][:10]), flush=True)

    if os.path.exists(MIX):
        m = pd.read_csv(MIX, dtype={"代號": str}, encoding="utf-8-sig", keep_default_na=False)
        mix = {c: s for c, s in zip(m["代號"], m["營收比重"]) if s}
        with open(OUT_MIX, "w", encoding="utf-8") as fh:
            json.dump(mix, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"已寫入 {OUT_MIX}：{len(mix)} 檔", flush=True)
    else:
        print(f"還沒有 {MIX}（每週產業流程抓），營收比重先不輸出", flush=True)


if __name__ == "__main__":
    main()
