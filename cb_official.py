"""CB 每日行情（官方免費版）：直接用櫃買中心每日檔（cb_hist.py 已經抓好的 data/cb_hist/q_YYYY、d_YYYY），
做出和 cb.py（MoneyDJ 逐檔抓）一樣的 data/cb_price_YYYY.csv。2026/12/31 起取代 cb.py（MoneyDJ 擋我們；cb.py 留著當備援）。
  有成交（等價）：開高低收、量＝等價張數，來自買賣斷行情表 RSta0113（q_YYYY）
  沒成交：開＝高＝低＝收＝轉換公司債資訊看板 RSdrs001 的參考價（d_YYYY），量 0
  漲跌＝收−前一個交易日的收，漲跌幅＝漲跌÷前一日收×100（兩位小數）
2026/12/29、12/30 和 MoneyDJ 抓的逐欄比對過（見 --compare）。
用法：
  python cb_official.py                     最近 5 個交易日（cb_hist 有的日子）
  python cb_official.py --date 2026-12-30   只做這一天
  python cb_official.py --date 2026-12-30 --compare   只比對：和已存的同一天比，不寫檔
"""
import argparse, glob, os

import pandas as pd

from cb import COLS, save


def load(kind, years):
    frames = []
    for y in years:
        p = f"data/cb_hist/{kind}_{y}.csv.gz"
        if os.path.exists(p):
            frames.append(pd.read_csv(p, dtype={"代號": str}, low_memory=False))
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["日期"] = pd.to_datetime(df["日期"].astype(str), format="%Y%m%d").dt.strftime("%Y/%m/%d")
    return df


def build(days):
    """days: YYYY/MM/DD 舊到新。回傳 list of dict（COLS）。"""
    years = sorted({int(d[:4]) for d in days} | {int(days[0][:4]) - 1})
    q, dd = load("q", years), load("d", years)
    if q.empty or dd.empty:
        return []
    all_days = sorted(set(dd["日期"]))
    rows = []
    for day in days:
        if day not in all_days:
            print(f"{day}：櫃買還沒有這天的檔案，跳過", flush=True)
            continue
        prev_day = max((x for x in all_days if x < day), default=None)
        qd = q[q["日期"] == day].set_index("代號")
        board = dd[dd["日期"] == day].drop_duplicates("代號").set_index("代號")
        prev = prev_close(q, dd, prev_day) if prev_day else {}
        for code, b in board.iterrows():
            if code in qd.index and pd.notna(qd.loc[code, "收"]):
                r = qd.loc[code]
                o, h, l, c, v = r["開"], r["高"], r["低"], r["收"], r["單位"]
            else:
                ref = b["參考價"]
                if pd.isna(ref):
                    continue
                o = h = l = c = ref
                v = 0
            pc = prev.get(code)
            chg = round(c - pc, 2) if pc is not None else None
            pct = round(chg / pc * 100, 2) if pc else None
            rows.append(dict(zip(COLS, [day, code, b["名稱"], o, h, l, c, chg, pct, int(v or 0)])))
        print(f"{day}：{len(rows)} 檔（累計）", flush=True)
    return rows


def prev_close(q, dd, day):
    """前一個交易日每檔的收：有成交用收盤，沒成交用參考價。"""
    out = {}
    for code, ref in dd[dd["日期"] == day].drop_duplicates("代號").set_index("代號")["參考價"].items():
        if pd.notna(ref):
            out[code] = float(ref)
    for code, c in q[q["日期"] == day].drop_duplicates("代號").set_index("代號")["收"].items():
        if pd.notna(c):
            out[code] = float(c)
    return out


def compare(day, rows):
    p = f"data/cb_price_{day[:4]}.csv"
    old = pd.read_csv(p, dtype={"債券代號": str}, encoding="utf-8-sig")
    old = old[old["日期"] == day].set_index("債券代號")
    new = pd.DataFrame([r for r in rows if r["日期"] == day]).set_index("債券代號")
    both = old.index.intersection(new.index)
    print(f"比對 {day}：已存 {len(old)} 檔、官方 {len(new)} 檔、兩邊都有 {len(both)} 檔", flush=True)
    for col in COLS[3:]:
        a, b = pd.to_numeric(old.loc[both, col], errors="coerce"), pd.to_numeric(new.loc[both, col], errors="coerce")
        diff = ~((a - b).abs() <= 0.0051) & ~(a.isna() & b.isna())
        eg = ", ".join(f"{k}:{a[k]}→{b[k]}" for k in list(diff[diff].index[:4]))
        print(f"  {col}：{int(diff.sum())} 檔不同" + (f"（例 {eg}）" if eg else ""), flush=True)
    print("  只有已存的：", list(old.index.difference(new.index)[:10]), flush=True)
    print("  只有官方的：", list(new.index.difference(old.index)[:10]), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--compare", action="store_true")
    a = ap.parse_args()
    if a.date:
        days = [a.date.replace("-", "/")]
    else:
        dd = load("d", sorted({int(p[-11:-7]) for p in glob.glob("data/cb_hist/d_*.csv.gz")})[-2:])
        days = sorted(set(dd["日期"]))[-a.days:] if not dd.empty else []
    rows = build(days)
    if a.compare:
        for d in days:
            compare(d, rows)
        return
    if not rows:
        raise SystemExit("櫃買每日檔一筆都沒有，不寫檔")
    info = save(rows)
    print(f"已存 {len(rows)} 列：{info}", flush=True)
    latest = latest_price_day()
    if not a.date and latest and latest not in {r["日期"] for r in rows}:
        raise SystemExit(f"櫃買還沒有最新交易日 {latest} 的檔案（退回 MoneyDJ 逐檔抓）")


def latest_price_day():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if os.path.basename(p)[6:10].isdigit() and len(os.path.basename(p)) == 14)
    if not paths:
        return ""
    return pd.read_csv(paths[-1], usecols=["日期"], dtype=str, encoding="utf-8-sig")["日期"].max()


if __name__ == "__main__":
    main()
