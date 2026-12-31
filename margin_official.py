"""融資融券（官方免費版）：證交所 MI_MARGN（上市）＋櫃買中心融資融券餘額（上櫃），一天各一個請求就是全市場。
2026/12/31 起取代富邦 zcn 頁（margin.py，每晚 2000 檔 × 3 次，富邦 12/30 起擋我們；margin.py 留著當備援）。
輸出和 margin.py 一樣：data/margin_YYYYMM.csv，欄位、單位（張）、算法都一樣：
  融資增減＝今日餘額−前日餘額，融資使用率＝融資餘額÷融資限額×100，券資比＝融券餘額÷融資餘額×100（都取兩位小數）
用法：
  python margin_official.py                     最近 5 個交易日（沒抓到的日子會補）
  python margin_official.py --date 2026-12-29   只抓這一天
  python margin_official.py --days 40           最近 40 個交易日
  python margin_official.py --date 2026-12-29 --compare   只比對：和已存的（富邦抓的）同一天資料比，不寫檔
  python margin_official.py --probe --date 2026-12-29     印出兩邊官方 API 的欄位，看格式有沒有變
"""
import argparse, glob, os, re, time

import pandas as pd
import requests

from margin import COLS, save

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TWSE = "https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?date={ymd}&selectType=ALL&response=json"
TPEX = [
    "https://www.tpex.org.tw/www/zh-tw/margin/balance?date={y}%2F{m}%2F{d}&response=json",
    "https://www.tpex.org.tw/web/stock/margin_trading/margin_balance/margin_bal_result.php?l=zh-tw&o=json&d={roc}/{m}/{d}",
]


def num(x):
    s = str(x).replace(",", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def get_json(url):
    for i in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 + i * 5)
    return None


def find_table(js):
    """回傳 (fields, data)：找有「代號」欄、資料最多的那張表（新舊格式都試）。"""
    cands = []
    if isinstance(js, dict):
        for t in js.get("tables", []) or []:
            cands.append((t.get("fields") or [], t.get("data") or []))
        if js.get("fields") and js.get("data"):
            cands.append((js["fields"], js["data"]))
        if js.get("aaData"):
            cands.append(([], js["aaData"]))
    cands = [c for c in cands if c[1]]
    return max(cands, key=lambda c: len(c[1])) if cands else ([], [])


def rows_twse(js, date):
    """MI_MARGN 欄位：代號,名稱,融資(買進,賣出,現金償還,前日餘額,今日餘額,次一營業日限額),
    融券(買進,賣出,現券償還,前日餘額,今日餘額,次一營業日限額),資券互抵,註記"""
    fields, data = find_table(js)
    out = []
    for r in data:
        code = str(r[0]).strip()
        if not re.fullmatch(r"[1-9]\d{3}", code):
            continue
        v = [num(x) for x in r[2:15]]
        if None in v[:12]:
            continue
        fb, fs, fr, fprev, fbal, flim, sb, ss, sr, sprev, sbal, slim, offset = v
        out.append(make(date, code, fb, fs, fr, fbal, fprev, flim, ss, sb, sr, sbal, sprev, offset))
    return out, fields


def rows_tpex(js, date):
    """櫃買欄位：代號,名稱,前資餘額,資買,資賣,現償,資餘額,資屬證金,資使用率,資限額,
    前券餘額,券賣,券買,券償,券餘額,券屬證金,券使用率,券限額,資券相抵,備註"""
    fields, data = find_table(js)
    out = []
    for r in data:
        code = str(r[0]).strip()
        if not re.fullmatch(r"[1-9]\d{3}", code):
            continue
        v = [num(x) for x in r[2:19]]
        fprev, fb, fs, fr, fbal, _, _, flim, sprev, ss, sb, sr, sbal, _, _, slim, offset = v
        if None in (fprev, fb, fs, fr, fbal, flim, sprev, ss, sb, sr, sbal):
            continue
        out.append(make(date, code, fb, fs, fr, fbal, fprev, flim, ss, sb, sr, sbal, sprev, offset or 0))
    return out, fields


def make(date, code, fb, fs, fr, fbal, fprev, flim, ss, sb, sr, sbal, sprev, offset):
    use = round(fbal / flim * 100, 2) if flim else 0.0
    ratio = round(sbal / fbal * 100, 2) if fbal else 0.0
    vals = [date, code, fb, fs, fr, fbal, fbal - fprev, flim, use, ss, sb, sr, sbal, sbal - sprev, ratio, offset]
    return dict(zip(COLS, vals))


def fetch_day(date, probe=False):
    """date: YYYY-MM-DD。回傳這一天上市＋上櫃的列；官方還沒有這天（假日或還沒公布）回傳 []。"""
    y, m, d = date.split("-")
    out = []
    js = get_json(TWSE.format(ymd=f"{y}{m}{d}"))
    tw, f1 = rows_twse(js, date) if js else ([], [])
    if probe:
        print("證交所欄位：", f1, "｜", len(tw), "檔", flush=True)
    out += tw
    time.sleep(2)
    for u in TPEX:
        js = get_json(u.format(y=y, m=m, d=d, roc=int(y) - 1911))
        tp, f2 = rows_tpex(js, date) if js else ([], [])
        if probe:
            print("櫃買欄位：", u.split("?")[0], f2, "｜", len(tp), "檔", flush=True)
        if tp:
            out += tp
            break
        time.sleep(2)
    print(f"{date}：上市 {len(tw)} 檔、上櫃 {len(out) - len(tw)} 檔", flush=True)
    return out


def recent_days(n):
    days = set()
    for p in sorted(glob.glob("data/price_*.csv")):
        if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)):
            days |= set(pd.read_csv(p, usecols=["日期"], dtype=str, encoding="utf-8-sig")["日期"].dropna())
    return [d.replace("/", "-") for d in sorted(d for d in days if re.fullmatch(r"\d{4}/\d{2}/\d{2}", d))][-n:]


def compare(date, rows):
    p = f"data/margin_{date[:4]}{date[5:7]}.csv"
    if not os.path.exists(p):
        print("沒有已存的資料可比", flush=True)
        return
    old = pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig")
    old = old[old["日期"] == date].set_index("代號")
    new = pd.DataFrame(rows).set_index("代號")
    both = old.index.intersection(new.index)
    print(f"比對 {date}：已存 {len(old)} 檔、官方 {len(new)} 檔、兩邊都有 {len(both)} 檔", flush=True)
    for c in COLS[2:]:
        a, b = old.loc[both, c].astype(float), new.loc[both, c].astype(float)
        diff = (a - b).abs() > (0.011 if c in ("融資使用率", "券資比") else 0)
        eg = ", ".join(f"{k}:{a[k]}→{b[k]}" for k in list(diff[diff].index[:3]))
        print(f"  {c}：{int(diff.sum())} 檔不同" + (f"（例 {eg}）" if eg else ""), flush=True)
    print("  只有已存的：", list(old.index.difference(new.index)[:10]), flush=True)
    print("  只有官方的：", list(new.index.difference(old.index)[:10]), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--probe", action="store_true")
    a = ap.parse_args()
    days = [a.date] if a.date else recent_days(a.days)
    allrows = []
    for d in days:
        rows = fetch_day(d, probe=a.probe)
        if a.compare:
            compare(d, rows)
        allrows += rows
        time.sleep(3)
    if a.compare or a.probe:
        return
    if not allrows:
        raise SystemExit("官方一筆都沒抓到，不寫檔")
    save(allrows)
    print(f"已存 {len(allrows)} 列（{len(days)} 天）", flush=True)


if __name__ == "__main__":
    main()
