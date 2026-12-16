"""產業熱度排名（今天）：用富邦細產業（data/industry_long.csv，一檔可以屬於好幾個產業）算。
  排名先看「今天漲停家數」多的在前；家數一樣，看產業內股票今天平均漲幅高的在前。
  今天沒有任何漲停的產業不排名。
  每檔的標籤：所屬產業有排進前 TOP 名，就標排名最前面的那個產業和名次；沒有就標主產業、不標名次。
  今日漲停 來自 data/netbuy_summary.csv；漲幅 = 價量檔最後兩天收盤算。
輸出 data/industry_heat.csv（排名, 產業, 漲停家數, 檔數, 平均漲幅, 日期），網頁 CB專區、籌碼K 都可以用。
單獨跑：python heat.py
"""
import glob, os, re
import pandas as pd

OUT = "data/industry_heat.csv"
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
    lim = pd.to_numeric(n.set_index("代號")["今日漲停"], errors="coerce").fillna(0)
    L["lim"] = L["代號"].map(lim).fillna(0)
    L["chg"] = L["代號"].map(chg)
    g = L.groupby("產業").agg(漲停家數=("lim", "sum"), 檔數=("代號", "size"), 平均漲幅=("chg", "mean")).reset_index()
    g = g[g["漲停家數"] > 0].sort_values(["漲停家數", "平均漲幅"], ascending=False).reset_index(drop=True)
    g["排名"] = range(1, len(g) + 1)
    g["漲停家數"] = g["漲停家數"].astype(int)
    g["平均漲幅"] = g["平均漲幅"].round(2)
    g["日期"] = day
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
    return g[["排名", "產業", "漲停家數", "檔數", "平均漲幅", "日期"]], tag, day


def main():
    g, _, day = build()
    g.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}：{day}，{len(g)} 個產業有漲停；前 10：" +
          "、".join(f"{r.產業}({r.漲停家數})" for r in g.head(10).itertuples()), flush=True)


if __name__ == "__main__":
    main()
