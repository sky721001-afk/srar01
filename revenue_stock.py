"""潛龍鏡「營收」副圖用的每檔月營收：data/rev/前兩碼.csv。
讀 data/revenue_YYYY.csv（mops_revenue.py 產生），不連網，幾秒就跑完。
用法：python revenue_stock.py [--src data] [--years 6]
輸出欄位：代號, 年月(YYYY-MM), 營收(仟元), 月增率, 年增率, 創高
  只留最近 years 年（網頁K線最多讀 4 年，多留的是給創高月數往回比）。
  創高 = 那個月營收比之前連續幾個月都高（含當月），算法和 revenue_summary.py 一樣；≥12 就是一年新高。
  營收口徑：revenue_basis.csv 比值不是 1 的公司只從 2012/01 起比（2013 年起改報合併營收）。
"""
import argparse, datetime, glob, os, re
import pandas as pd

IFRS = 10101


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data")
    ap.add_argument("--years", type=int, default=6)
    a = ap.parse_args()
    paths = [p for p in glob.glob(os.path.join(a.src, "revenue_*.csv")) if re.fullmatch(r"revenue_\d{4}\.csv", os.path.basename(p))]
    df = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in sorted(paths)], ignore_index=True)
    df = df.dropna(subset=["資料年月", "代號", "營收"])
    df["資料年月"] = df["資料年月"].astype(int)
    df = df.drop_duplicates(["代號", "資料年月"], keep="last").sort_values(["代號", "資料年月"])
    same = set()
    bp = os.path.join(a.src, "revenue_basis.csv")
    if os.path.exists(bp):
        b = pd.read_csv(bp, dtype={"代號": str}, encoding="utf-8-sig")
        same = set(b.loc[(b["比值"] - 1).abs() < 0.02, "代號"])
    y0 = datetime.date.today().year - a.years + 1          # 西元起始年
    keep_from = (y0 - 1911) * 100 + 1
    out = {}
    for code, g in df.groupby("代號", sort=True):
        if not (g["資料年月"] >= keep_from).any():
            continue
        if not (code in same or int(g["資料年月"].iloc[0]) >= IFRS):
            g = g[g["資料年月"] >= IFRS]
        ym = g["資料年月"].tolist(); rev = g["營收"].tolist()
        mom = g["月增率"].tolist(); yoy = g["年增率"].tolist()
        for i, v in enumerate(rev):
            if ym[i] < keep_from:
                continue
            n = 1
            for j in range(i - 1, -1, -1):
                if rev[j] < v:
                    n += 1
                else:
                    break
            y, m = divmod(ym[i], 100)
            f = lambda t: "" if pd.isna(t) else f"{float(t):g}"
            out.setdefault(code[:2], []).append(f"{code},{y + 1911}-{m:02d},{int(round(v))},{f(mom[i])},{f(yoy[i])},{n}")
    od = os.path.join(a.src, "rev")
    os.makedirs(od, exist_ok=True)
    for nn, rows in out.items():
        with open(os.path.join(od, f"{nn}.csv"), "w", encoding="utf-8") as fh:
            fh.write("代號,年月,營收,月增率,年增率,創高\n" + "\n".join(rows) + "\n")
    print(f"完成：{len(out)} 個檔、{sum(len(r) for r in out.values())} 筆（{y0} 年起）")


if __name__ == "__main__":
    main()
