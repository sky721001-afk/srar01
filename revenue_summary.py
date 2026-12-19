"""月營收摘要：每檔股票最新一個月的營收「創幾個月新高」，存成 data/revenue_summary.csv。
讀 data/revenue_YYYY.csv，不連網，幾秒就跑完。
用法：python revenue_summary.py [--src 資料夾] [--out 檔名]（預設 data → data/revenue_summary.csv）
定義：從最新月往前數，最新月營收比「之前連續幾個月」都高。
  創N個月新高 N = 往前連續比自己低的月數 + 1（含當月）。例：比前 23 個月都高 → 創 24 個月新高。
  N = 1 代表沒有比上個月高（沒創高）。N 最大到資料有幾個月（富邦版 48 個月；公開資訊觀測站版 2013/01 起）。
輸出欄位：代號, 最新月份(民國,如11511), 營收(仟元), 月增率, 年增率, 創高月數, 可比月數, 首月, 歷史新高
  可比月數 = 該檔實際有幾個月資料（太少時創高月數參考性低）
  首月 = 這檔最早一個月的資料
  歷史新高 = 1：最新月比「這檔所有可比的月份」都高，而且看得到它全部的營收（首月比整份資料最早的月份晚，
    也就是上市、上櫃、興櫃之後的每個月都有），而且至少 12 個月。資料開始前就有的老公司不標，只寫月數。
  營收口徑：2013 年起改報合併營收，2012 年被重編。revenue_basis.csv 比值不是 1 的公司（2012 年以前是舊口徑），
    只拿 2012 年 1 月起的月份來比，而且 2012 年以前就有資料的不標歷史。
"""
import argparse, glob, os, re
import pandas as pd

OUT = "data/revenue_summary.csv"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    paths = [p for p in glob.glob(os.path.join(a.src, "revenue_*.csv")) if re.fullmatch(r"revenue_\d{4}\.csv", os.path.basename(p))]
    if not paths:
        raise SystemExit("找不到 data/revenue_YYYY.csv")
    df = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in paths], ignore_index=True)
    df = df.dropna(subset=["資料年月", "代號", "營收"])
    df["資料年月"] = df["資料年月"].astype(int)
    df = df.drop_duplicates(["代號", "資料年月"], keep="last").sort_values(["代號", "資料年月"])
    start = int(df["資料年月"].min())          # 整份資料最早的月份
    bp = os.path.join(a.src, "revenue_basis.csv")
    same = set()
    if os.path.exists(bp):
        b = pd.read_csv(bp, dtype={"代號": str}, encoding="utf-8-sig")
        same = set(b.loc[(b["比值"] - 1).abs() < 0.02, "代號"])
    IFRS = 10101
    rows = []
    for code, g in df.groupby("代號", sort=True):
        first = int(g["資料年月"].iloc[0])
        full = code in same or first >= IFRS        # 全部月份同一個口徑
        if not full:
            g = g[g["資料年月"] >= IFRS]
            if g.empty:
                continue
        rev = g["營收"].tolist()
        last = rev[-1]
        n = 1
        for v in reversed(rev[:-1]):
            if v < last:
                n += 1
            else:
                break
        r = g.iloc[-1]
        ath = int(n == len(rev) and full and first > start and len(rev) >= 12)
        rows.append([code, int(r["資料年月"]), last, r.get("月增率"), r.get("年增率"), n, len(rev), first, ath])
    out = pd.DataFrame(rows, columns=["代號", "最新月份", "營收", "月增率", "年增率", "創高月數", "可比月數", "首月", "歷史新高"])
    out.to_csv(a.out, index=False, encoding="utf-8-sig")
    print(f"完成：{len(out)} 檔；最新月份 {out['最新月份'].max()}；創12個月新高以上 {(out['創高月數']>=12).sum()} 檔；歷史新高 {int(out['歷史新高'].sum())} 檔（資料從 {start} 起）")


if __name__ == "__main__":
    main()
