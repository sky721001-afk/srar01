"""月營收摘要：每檔股票最新一個月的營收「創幾個月新高」，存成 data/revenue_summary.csv。
讀 data/revenue_YYYY.csv，不連網，幾秒就跑完。
用法：python revenue_summary.py [--src 資料夾] [--out 檔名]（預設 data → data/revenue_summary.csv）
定義：從最新月往前數，最新月營收比「之前連續幾個月」都高。
  創N個月新高 N = 往前連續比自己低的月數 + 1（含當月）。例：比前 23 個月都高 → 創 24 個月新高。
  N = 1 代表沒有比上個月高（沒創高）。N 最大到資料有幾個月（富邦版 48 個月；公開資訊觀測站版 2013/01 起）。
輸出欄位：代號, 最新月份(民國,如11511), 營收(仟元), 月增率, 年增率, 創高月數, 可比月數
  可比月數 = 該檔實際有幾個月資料（太少時創高月數參考性低）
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
    rows = []
    for code, g in df.groupby("代號", sort=True):
        rev = g["營收"].tolist()
        last = rev[-1]
        n = 1
        for v in reversed(rev[:-1]):
            if v < last:
                n += 1
            else:
                break
        r = g.iloc[-1]
        rows.append([code, int(r["資料年月"]), last, r.get("月增率"), r.get("年增率"), n, len(rev)])
    out = pd.DataFrame(rows, columns=["代號", "最新月份", "營收", "月增率", "年增率", "創高月數", "可比月數"])
    out.to_csv(a.out, index=False, encoding="utf-8-sig")
    print(f"完成：{len(out)} 檔；最新月份 {out['最新月份'].max()}；創12個月新高以上 {(out['創高月數']>=12).sum()} 檔")


if __name__ == "__main__":
    main()
