"""市場寬度：每個交易日有幾檔創 100 日新高／新低、創 1 年新高／新低，存成 data/breadth.csv（Excel 讀它畫趨勢圖）。

判斷標準和 summarize.py 的「創100日新高／創1年新高」完全一樣：
  用收盤價；新高 = 當天收盤 >= 前 N 個交易日（不含當天）每一天的收盤（打平也算）
  新低 = 當天收盤 <= 前 N 個交易日（不含當天）每一天的收盤（打平也算）
  N = 100（創100日）、240（創1年）；當天沒成交不算；歷史不到 N 天的（新股）不算；沒成交的日子沿用前一個收盤價
每次都用全部歷史重算（很快），所以不用擔心接不接得起來；之後資料補抓、修正也會自動跟著更新。
輸出欄位：日期、創100日新高、創100日新低、創1年新高、創1年新低、有交易家數（全市場）；
  上市／上櫃各自的創100日新高、新低、有交易家數；全市場／上市／上櫃的淨值（新高 − 新低）和淨值 5 日平均
"""
import glob
import os
import re
import sys

import numpy as np
import pandas as pd

OUT = "data/breadth.csv"
SUMMARY = "data/netbuy_summary.csv"      # 用它的代號當範圍（和 Excel「雲端彙總」同一批股票）；沒有這個檔就只算 4 位數字代號
WINDOWS = {"100日": 100, "1年": 240}     # 欄位名稱: 交易日數（1 年 = 240 個交易日）
PRICE_COVER = 0.9                        # 某一天上市、上櫃都要有近期最多檔數的 90%，才當成完整的一天
TEST = "--test" in sys.argv              # 試跑：輸出到 breadth_test.csv，不動正式檔


def load_price():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        return None
    parts = [pd.read_csv(p, dtype={"代號": str}, usecols=["日期", "市場", "代號", "收"], encoding="utf-8-sig") for p in paths]
    return pd.concat(parts, ignore_index=True).drop_duplicates(["日期", "代號"], keep="last")


def main():
    px = load_price()
    if px is None:
        print("找不到 data/price_*.csv，結束", flush=True)
        return
    counts = px.groupby(["日期", "市場"]).size().unstack(fill_value=0).sort_index()
    cal = list(counts.index)
    ref = counts.rolling(30, min_periods=1).max()
    bad = [d for d in cal if (counts.loc[d] < ref.loc[d] * PRICE_COVER).any()]
    while cal and cal[-1] in bad:      # 最新幾天還沒抓完整（例如上櫃還沒公布），先不算
        print(f"注意：{cal[-1]} 還沒抓完整 { {k: int(v) for k, v in counts.loc[cal[-1]].items()} }，這次不算這一天", flush=True)
        bad.remove(cal[-1])
        cal.pop()
    for d in bad:
        print(f"警告：{d} 檔數偏少 { {k: int(v) for k, v in counts.loc[d].items()} }，當天的家數可能偏低，建議重抓該日價量", flush=True)

    if os.path.exists(SUMMARY):
        codes = set(pd.read_csv(SUMMARY, dtype={"代號": str}, usecols=["代號"], encoding="utf-8-sig")["代號"])
        px = px[px["代號"].isin(codes)]
        scope = f"和 Excel 雲端彙總同一批（{len(codes)} 檔）"
    else:
        px = px[px["代號"].str.fullmatch(r"\d{4}")]
        scope = "4 位數字代號（找不到 netbuy_summary.csv）"
    px = px[px["日期"].isin(cal)]
    close = px.pivot(index="日期", columns="代號", values="收").reindex(cal)      # 列 = 日期、欄 = 股票
    filled = close.ffill(axis=0)
    out = pd.DataFrame(index=close.index)
    mk = px.groupby("代號")["市場"].last().reindex(close.columns)       # 每檔股票屬於上市或上櫃
    cols = {m: list(mk.index[mk == m]) for m in ("上市", "上櫃")}
    for name, n in WINDOWS.items():
        prior_max = filled.shift(1).rolling(n, min_periods=n).max()      # 前 n 個交易日（不含當天）的最高收盤；不到 n 天或新股 = NaN
        prior_min = filled.shift(1).rolling(n, min_periods=n).min()
        has = close.notna() & prior_max.notna()
        hi_df = (close >= prior_max) & has
        lo_df = (close <= prior_min) & has
        enough = prior_max.notna().any(axis=1)                            # 歷史還不到 n 天的日子留空白
        out[f"創{name}新高"] = hi_df.sum(axis=1).where(enough).astype("Int64")
        out[f"創{name}新低"] = lo_df.sum(axis=1).where(enough).astype("Int64")
        if n == 100:                                                      # 分市場、淨值（新高 - 新低）、淨值 5 日平均：只做 100 日
            out["有交易家數"] = close.notna().sum(axis=1).astype("Int64")
            for m, cs in cols.items():
                out[f"{m}創100日新高"] = hi_df[cs].sum(axis=1).where(enough).astype("Int64")
                out[f"{m}創100日新低"] = lo_df[cs].sum(axis=1).where(enough).astype("Int64")
                out[f"{m}有交易家數"] = close[cs].notna().sum(axis=1).astype("Int64")
            for label, hi_c, lo_c in (("全市場", "創100日新高", "創100日新低"), ("上市", "上市創100日新高", "上市創100日新低"), ("上櫃", "上櫃創100日新高", "上櫃創100日新低")):
                net = out[hi_c].astype("Float64") - out[lo_c].astype("Float64")
                out[f"{label}淨值"] = net.astype("Int64")
                out[f"{label}淨值5日均"] = net.astype("float64").rolling(5, min_periods=5).mean().round(1)
    if "有交易家數" not in out:
        out["有交易家數"] = close.notna().sum(axis=1).astype("Int64")
    out = out.reset_index().rename(columns={"index": "日期"})
    out = out.rename(columns={out.columns[0]: "日期"})
    path = OUT.replace(".csv", "_test.csv") if TEST else OUT
    out.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"範圍：{scope}；共 {len(out)} 個交易日（{cal[0]} ~ {cal[-1]}），寫入 {path}", flush=True)
    print(out.tail(8).to_string(index=False), flush=True)
    # 核對：最新一天的家數，應該和雲端彙總「創100日新高／創1年新高」加總一致
    if os.path.exists(SUMMARY):
        s = pd.read_csv(SUMMARY, dtype={"代號": str}, encoding="utf-8-sig")
        if "價量日" in s.columns and str(s["價量日"].iloc[0]) == str(cal[-1]):
            for col in ["創100日新高", "創1年新高"]:
                if col in s.columns:
                    mine = out.iloc[-1][col]
                    theirs = int((pd.to_numeric(s[col], errors="coerce") == 1).sum())
                    print(f"核對 {col}：這支程式 {mine} 檔，雲端彙總 {theirs} 檔 → {'一致' if int(mine) == theirs else '不一致，請告訴我'}", flush=True)


if __name__ == "__main__":
    main()
