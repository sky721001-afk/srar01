"""每日本益比、股價淨值比（證交所 BWIBBU_d、櫃買 peQryDate）→ data/pe_YYYY.csv

處置專區第六款用：本益比、股價淨值比異常且週轉率過高。
欄位：日期, 代號, 市場, 收, 本益比, 淨值比（本益比空白 = 虧損或沒有）
用法：python pe.py（最近 5 個交易日缺的補）　python pe.py --start 2025/10/01（回補）
"""
import argparse
import datetime as dt
import glob
import os
import time

import pandas as pd
import requests

HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
COLS = ["日期", "代號", "市場", "收", "本益比", "淨值比"]


def get(url, tries=4):
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=HDR, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            err = e
            time.sleep(3 * (i + 1))
    raise err


def num(x):
    try:
        s = str(x).replace(",", "").strip()
        return float(s) if s not in ("", "-", "--", "N/A") else None
    except ValueError:
        return None


def twse(d):
    j = get(f"https://www.twse.com.tw/rwd/zh/afterTrading/BWIBBU_d?date={d:%Y%m%d}&selectType=ALL&response=json")
    if j.get("stat") != "OK" or not j.get("data"):
        return []
    f = j["fields"]
    ic, ip, ipe, ipb = f.index("證券代號"), f.index("收盤價"), f.index("本益比"), f.index("股價淨值比")
    return [dict(日期=f"{d:%Y/%m/%d}", 代號=r[ic].strip(), 市場="上市", 收=num(r[ip]), 本益比=num(r[ipe]), 淨值比=num(r[ipb]))
            for r in j["data"]]


def tpex(d):
    j = get(f"https://www.tpex.org.tw/www/zh-tw/afterTrading/peQryDate?date={d:%Y/%m/%d}&response=json")
    tabs = j.get("tables") or []
    if not tabs or not tabs[0].get("data"):
        return []
    f = tabs[0]["fields"]
    def ix(*names):
        for n in names:
            for i, x in enumerate(f):
                if n in x:
                    return i
        raise KeyError(names)
    ic, ipe, ipb = ix("代號"), ix("本益比"), ix("淨值比")
    return [dict(日期=f"{d:%Y/%m/%d}", 代號=str(r[ic]).strip(), 市場="上櫃", 收=None, 本益比=num(r[ipe]), 淨值比=num(r[ipb]))
            for r in tabs[0]["data"]]


def trade_days(a, b):
    """用價量檔的日期當交易日（只補有價量的日子）"""
    ds = set()
    for y in range(a.year, b.year + 1):
        p = f"data/price_{y}.csv"
        if os.path.exists(p):
            ds |= set(pd.read_csv(p, usecols=["日期"], encoding="utf-8-sig")["日期"].unique())
    return sorted(d for d in ds if f"{a:%Y/%m/%d}" <= d <= f"{b:%Y/%m/%d}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="")
    a = ap.parse_args()
    today = dt.datetime.utcnow() + dt.timedelta(hours=8)
    start = dt.datetime.strptime(a.start, "%Y/%m/%d") if a.start else today - dt.timedelta(days=10)
    have = set()
    for p in glob.glob("data/pe_20*.csv"):
        x = pd.read_csv(p, usecols=["日期", "市場"], encoding="utf-8-sig").drop_duplicates()
        have |= set(zip(x["日期"], x["市場"]))
    days = trade_days(start, today)
    print("要看的交易日", len(days), flush=True)
    new = []
    for ds in days:
        d = dt.datetime.strptime(ds, "%Y/%m/%d")
        for mk, fn in (("上市", twse), ("上櫃", tpex)):
            if (ds, mk) in have:
                continue
            try:
                rows = fn(d)
                print(ds, mk, len(rows), flush=True)
                new += rows
            except Exception as e:
                print(ds, mk, "失敗", type(e).__name__, e, flush=True)
            time.sleep(3)
        if len(new) > 20000:
            save(new); new = []
    save(new)


def save(rows):
    if not rows:
        return
    df = pd.DataFrame(rows, columns=COLS)
    df["y"] = df["日期"].str[:4]
    for y, g in df.groupby("y"):
        p = f"data/pe_{y}.csv"
        old = pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") if os.path.exists(p) else pd.DataFrame(columns=COLS)
        allr = pd.concat([old, g[COLS]], ignore_index=True).drop_duplicates(["日期", "代號"], keep="last")
        allr.sort_values(["日期", "代號"]).to_csv(p, index=False, encoding="utf-8-sig")
        print("存", p, len(allr), flush=True)


if __name__ == "__main__":
    main()
