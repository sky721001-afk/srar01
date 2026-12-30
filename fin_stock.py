"""潛龍鏡「財報」面板用的每檔季財報：data/fin/前兩碼.csv。
讀 data/finance_YYYY.csv（finance.py 產生），不連網，幾秒就跑完。
用法：python fin_stock.py [--src data]
輸出欄位：代號, 季序(如 1153), EPS, 業內, 業外, 毛利率, 營益率, 營收(百萬), 稅後淨利(百萬)
  業內／業外 = 把單季 EPS 按「營業利益：營業外收支」佔稅前淨利的比例拆開（稅和少數股權視為同比例），兩段加起來就是 EPS。
    營業外收支 = 稅前淨利 − 營業利益（早期報表沒有業外欄位，一律這樣算，兩段才剛好加總）。
    稅前和 EPS 正負號不同或稅前是 0（稅、少數股權把正負翻過來）時改用每股換算：
    業外每股 = 營業外收支 × (EPS÷稅後淨利)，業內 = EPS − 業外；連這個也不能用時借最近一季的換算比例。
"""
import argparse, glob, os, re
import pandas as pd


def sgn(x):
    return (x > 0) - (x < 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data")
    a = ap.parse_args()
    paths = [p for p in glob.glob(os.path.join(a.src, "finance_*.csv")) if re.fullmatch(r"finance_\d{4}\.csv", os.path.basename(p))]
    df = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in sorted(paths)], ignore_index=True)
    df = df.dropna(subset=["季序", "代號", "EPS"])
    df["季序"] = df["季序"].astype(int)
    df = df.drop_duplicates(["代號", "季序"], keep="last").sort_values(["代號", "季序"])
    rows = []
    for code, g in df.groupby("代號", sort=True):
        kprev = None
        for r in g.itertuples(index=False):
            eps = float(r.EPS)
            op = r.營業利益; pre = r.稅前淨利; net = r.稅後淨利
            ino = nop = None
            if pd.notna(op) and pd.notna(pre):
                op = float(op); pre = float(pre); xo = pre - op
                if eps != 0 and pre != 0 and sgn(pre) == sgn(eps):
                    k = eps / pre
                    ino, nop = k * op, k * xo
                    if pd.notna(net) and net and sgn(net) == sgn(eps):
                        kprev = eps / float(net)
                else:
                    k2 = None
                    if pd.notna(net) and net and eps and sgn(float(net)) == sgn(eps):
                        k2 = eps / float(net); kprev = k2
                    k2 = k2 if k2 is not None else kprev
                    if k2 is not None:
                        nop = xo * k2; ino = eps - nop
            def f(x, d=2):
                return "" if x is None or pd.isna(x) else round(float(x), d)
            rows.append([code, r.季序, f(eps), f(ino), f(nop), f(r.毛利率), f(r.營益率), f(r.營收, 0), f(r.稅後淨利, 0)])
    out = pd.DataFrame(rows, columns=["代號", "季序", "EPS", "業內", "業外", "毛利率", "營益率", "營收", "稅後淨利"])
    for c in ("營收", "稅後淨利"):
        out[c] = out[c].map(lambda v: "" if v == "" else int(v))
    os.makedirs(os.path.join(a.src, "fin"), exist_ok=True)
    n = 0
    for p2, g in out.groupby(out["代號"].str[:2]):
        g.to_csv(os.path.join(a.src, "fin", f"{p2}.csv"), index=False)
        n += 1
    monthly(a.src)
    print(f"寫出 {n} 個檔、{len(out)} 筆、{out['代號'].nunique()} 檔股票")


def monthly(src):
    paths = [p for p in glob.glob(os.path.join(src, "revenue_*.csv")) if re.fullmatch(r"revenue_\d{4}\.csv", os.path.basename(p))]
    df = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in sorted(paths)], ignore_index=True)
    df = df.dropna(subset=["資料年月", "代號", "營收"])
    df["資料年月"] = df["資料年月"].astype(int)
    df = df.drop_duplicates(["代號", "資料年月"], keep="last").sort_values(["代號", "資料年月"])
    start = int(df["資料年月"].min())
    same = set()
    bp = os.path.join(src, "revenue_basis.csv")
    if os.path.exists(bp):
        b = pd.read_csv(bp, dtype={"代號": str}, encoding="utf-8-sig")
        same = set(b.loc[(b["比值"] - 1).abs() < 0.02, "代號"])
    IFRS = 10101
    out = {}
    for code, g in df.groupby("代號", sort=True):
        first = int(g["資料年月"].iloc[0])
        full = code in same or first >= IFRS
        cmp_from = 0 if full else IFRS          # 口徑不同的老公司：只拿 2012/01 起比
        ym = g["資料年月"].tolist(); rev = g["營收"].tolist(); yoy = g["年增率"].tolist()
        i0 = next((i for i, x in enumerate(ym) if x >= cmp_from), len(ym))
        for i in range(len(ym)):
            tag = ""
            if i >= i0:
                n = 1
                for j in range(i - 1, i0 - 1, -1):
                    if rev[j] < rev[i]:
                        n += 1
                    else:
                        break
                if n == i - i0 + 1 and full and first > start and n >= 12:
                    tag = "A"
                elif n >= 12:
                    tag = "Y"
            y = "" if pd.isna(yoy[i]) else f"{float(yoy[i]):g}"
            out.setdefault(code[:2], []).append(f"{code},{ym[i]},{int(round(rev[i]))},{y},{tag}")
    od = os.path.join(src, "fin")
    for nn, rows in out.items():
        with open(os.path.join(od, f"m{nn}.csv"), "w", encoding="utf-8") as fh:
            fh.write("代號,年月,營收,年增率,高\n" + "\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
