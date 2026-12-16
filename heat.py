"""產業熱度排名（今天）：用富邦細產業（data/industry_long.csv，一檔可以屬於好幾個產業）算。
  依據 BASIS（預設「創高100」，和 Excel 一樣）：排名先看產業裡今天「創100日新高」的家數，多的在前；
  一樣多再看漲停家數，再一樣看產業內平均漲幅。今天沒有任何創高的產業不排名。
  創100日新高 來自 data/netbuy_summary.csv（Excel 用的同一欄，收盤 >= 前 100 個交易日最高收盤）。
  BASIS = "漲停"，或 netbuy_summary 沒有創高資料時，改用舊算法：漲停家數 → 平均漲幅，沒有漲停的產業不排名。
  每檔的標籤：所屬產業有排進前 TOP 名，就標排名最前面的那個產業和名次；沒有就標主產業、不標名次。
  今日漲停 來自 data/netbuy_summary.csv；漲幅 = 價量檔最後兩天收盤算。
輸出 data/industry_heat.csv（排名, 產業, 創高家數, 漲停家數, 檔數, 平均漲幅, 日期, 依據），網頁 CB專區、籌碼K 都可以用。
單獨跑：python heat.py
"""
import glob, os, re
import pandas as pd

OUT = "data/industry_heat.csv"
BASIS = os.environ.get("HEAT_BASIS", "創高100")   # "創高100"（預設，同 Excel）或 "漲停"
TOP = 10      # 股名下面的標籤：所屬產業排進前 10 名才換成那個熱門產業並標排名，不然就標主產業


def daily_change():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        return pd.Series(dtype=float), None
    p = pd.concat([pd.read_csv(x, dtype={"代號": str}, encoding="utf-8-sig", usecols=["日期", "代號", "收"])
                   for x in paths[-2:]], ignore_index=True)
    ds = sorted(p["日期"].dropna().unique())[-2:]
    if len(ds) < 2:
        return pd.Series(dtype=float), ds[-1] if ds else None
    a = p[p["日期"] == ds[0]].drop_duplicates("代號", keep="last").set_index("代號")["收"]
    b = p[p["日期"] == ds[1]].drop_duplicates("代號", keep="last").set_index("代號")["收"]
    return ((b / a - 1) * 100).dropna(), ds[1]


def build():
    """回傳 (產業排名表 DataFrame, 每檔股票 → (標籤產業, 排名或None) 的 dict, 日期)。"""
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last")
    L = pd.read_csv("data/industry_long.csv", dtype={"代號": str}, encoding="utf-8-sig")
    chg, day = daily_change()
    ni = n.set_index("代號")
    lim = pd.to_numeric(ni["今日漲停"], errors="coerce").fillna(0)
    hi = pd.to_numeric(ni["創100日新高"], errors="coerce").fillna(0) if "創100日新高" in ni else pd.Series(dtype=float)
    basis = "創高100" if BASIS != "漲停" and (hi > 0).any() else "漲停"
    L["lim"] = L["代號"].map(lim).fillna(0)
    L["hi"] = L["代號"].map(hi).fillna(0)
    L["chg"] = L["代號"].map(chg)
    g = L.groupby("產業").agg(創高家數=("hi", "sum"), 漲停家數=("lim", "sum"), 檔數=("代號", "size"), 平均漲幅=("chg", "mean")).reset_index()
    keys = ["創高家數", "漲停家數", "平均漲幅"] if basis == "創高100" else ["漲停家數", "平均漲幅"]
    g = g[g[keys[0]] > 0].sort_values(keys, ascending=False).reset_index(drop=True)
    g["排名"] = range(1, len(g) + 1)
    g["創高家數"] = g["創高家數"].astype(int)
    g["漲停家數"] = g["漲停家數"].astype(int)
    g["平均漲幅"] = g["平均漲幅"].round(2)
    g["日期"] = day
    g["依據"] = basis
    rank = g.set_index("產業")["排名"]

    main_ind = n.set_index("代號")["主產業"] if "主產業" in n else pd.Series(dtype=str)
    L["rank"] = L["產業"].map(rank)
    best = L[L["rank"] <= TOP].sort_values(["rank", "順序"]).drop_duplicates("代號").set_index("代號")
    tag = {}
    for code in set(L["代號"]) | set(main_ind.index):
        if code in best.index:
            tag[code] = (best.at[code, "產業"], int(best.at[code, "rank"]))
        else:
            mi = main_ind.get(code)
            tag[code] = (mi if isinstance(mi, str) and mi else None, None)
    return g[["排名", "產業", "創高家數", "漲停家數", "檔數", "平均漲幅", "日期", "依據"]], tag, day


def main():
    g, _, day = build()
    g.to_csv(OUT, index=False, encoding="utf-8-sig")
    b = g["依據"].iat[0] if len(g) else BASIS
    print(f"已寫入 {OUT}：{day}，依據 {b}，{len(g)} 個產業上榜；前 10：" +
          "、".join(f"{r.產業}(創高{r.創高家數}/漲停{r.漲停家數})" for r in g.head(10).itertuples()), flush=True)


if __name__ == "__main__":
    main()
