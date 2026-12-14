"""把每日價量濃縮成「每檔每月」一列，給 Excel 的內部人圖表對照股價用（Excel 不必讀幾十萬列的每日價量）。
資料來源：data/price_YYYY.csv。產出：data/price_monthly.csv
欄位：資料年月（民國年+月，例如 11411，和內部人資料一致）、代號、月均收盤、月底收盤、月最高收盤、月最低收盤、交易日數。
價量資料從 2025/01 開始，更早的月份沒有資料（圖上會是空白）。當月（還沒結束）也會算，用到目前為止的交易日。
"""
import glob
import os
import re

import pandas as pd

OUT = "data/price_monthly.csv"


def main():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        raise SystemExit("找不到 data/price_YYYY.csv，這次不產生月價")
    px = pd.concat([pd.read_csv(p, dtype={"代號": str}, usecols=["日期", "代號", "收"], encoding="utf-8-sig") for p in paths], ignore_index=True)
    px = px.drop_duplicates(["日期", "代號"], keep="last")
    px["收"] = pd.to_numeric(px["收"], errors="coerce")
    px = px.dropna(subset=["收"])
    d = pd.to_datetime(px["日期"], format="%Y/%m/%d", errors="coerce")
    px = px[d.notna()].copy()
    d = d[d.notna()]
    px["資料年月"] = (d.dt.year - 1911) * 100 + d.dt.month
    px["_d"] = d
    px = px.sort_values(["代號", "_d"])
    g = px.groupby(["資料年月", "代號"])["收"]
    out = pd.DataFrame({
        "月均收盤": g.mean().round(2),
        "月底收盤": g.last(),
        "月最高收盤": g.max(),
        "月最低收盤": g.min(),
        "交易日數": g.size(),
    }).reset_index().sort_values(["代號", "資料年月"])
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}：{len(out)} 列、{out['代號'].nunique()} 檔、月份 {out['資料年月'].min()} ~ {out['資料年月'].max()}", flush=True)


if __name__ == "__main__":
    main()
