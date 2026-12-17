"""抓大盤每日成交金額（上市、上櫃），存成 data/market_vol.csv：日期、上市億、上櫃億。
用途：創新高清單網頁「家數走勢」下面的成交金額柱，標出爆量的日子。
資料來源（官方月資料，一次一個月）：
  上市：證交所 市場成交資訊（afterTrading/FMTQIK），成交金額，單位元（含零股、盤後定價、鉅額）
  上櫃：櫃買中心 日成交量值指數（afterTrading/tradingIndex），金額，單位仟元（上櫃股票）
日期格式和 price_YYYY.csv 一致（2026/12/16）。
用法：
  python market_vol.py           沒有檔案就從 START 抓到今天；有檔案就只補最近兩個月
  python market_vol.py --test    只抓最近兩個月，印出結果，不寫檔
  python market_vol.py --full    從 START 全部重抓
"""
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

OUT = "data/market_vol.csv"
START = (2024, 11)       # 和 index_k.csv 一樣從 2024/11 起
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TWSE_URL = "https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?date={ymd}&response=json"
TPEX_URL = "https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingIndex?date={slash}&response=json"
TEST = "--test" in sys.argv
FULL = "--full" in sys.argv


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def get_json(url):
    last = None
    for i in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    print(f"  取不到 {url}：{last}", flush=True)
    return None


def find_tables(obj, out=None):
    if out is None:
        out = []
    if isinstance(obj, dict):
        if isinstance(obj.get("fields"), list) and isinstance(obj.get("data"), list):
            out.append(obj)
        for v in obj.values():
            find_tables(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_tables(v, out)
    return out


def num(x):
    try:
        return float(str(x).replace(",", "").strip())
    except ValueError:
        return None


def roc_to_date(s):
    m = re.fullmatch(r"\s*(\d{2,4})[/-](\d{1,2})[/-](\d{1,2})\s*", str(s))
    if not m:
        return None
    y = int(m.group(1))
    if y < 1911:
        y += 1911
    return f"{y:04d}/{int(m.group(2)):02d}/{int(m.group(3)):02d}"


def parse_amount(j):
    """回傳 {日期: 成交金額（億元）}。找欄名有「金額」的欄；欄名有「仟」就是仟元，否則是元。"""
    res = {}
    if j is None:
        return res
    for t in find_tables(j):
        fields = [re.sub(r"<[^>]+>|\s", "", str(f)) for f in t["fields"]]
        ai = next((i for i, f in enumerate(fields) if "金額" in f), None)
        if ai is None:
            continue
        unit = 1e5 if "仟" in fields[ai] else 1e8
        for row in t["data"]:
            if not isinstance(row, list) or len(row) <= ai:
                continue
            d, v = roc_to_date(row[0]), num(row[ai])
            if d and v is not None:
                res[d] = round(v / unit, 2)
    return res


def months(start, end):
    y, m = start
    while (y, m) <= (end.year, end.month):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def main():
    today = today_tw()
    old = None
    if os.path.exists(OUT) and not FULL and not TEST:
        old = pd.read_csv(OUT, dtype={"日期": str}, encoding="utf-8-sig")
    prev = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    if TEST:
        start = prev
    elif old is not None and len(old):
        last = old["日期"].max().split("/")
        start = min((int(last[0]), int(last[1])), prev)    # 至少補到上個月
    else:
        start = START
    twse, tpex = {}, {}
    for y, m in months(start, today):
        d1 = date(y, m, 1)
        a = parse_amount(get_json(TWSE_URL.format(ymd=d1.strftime("%Y%m%d"))))
        b = parse_amount(get_json(TPEX_URL.format(slash=d1.strftime("%Y/%m/%d"))))
        twse.update(a)
        tpex.update(b)
        print(f"{y}/{m:02d}：上市 {len(a)} 天、上櫃 {len(b)} 天", flush=True)
        time.sleep(1.0)
    if not twse and not tpex:
        print("上市、上櫃成交金額都沒抓到，不覆蓋舊檔", flush=True)
        sys.exit(1)
    new = pd.DataFrame({"日期": sorted(set(twse) | set(tpex))})
    new["上市億"] = new["日期"].map(twse)
    new["上櫃億"] = new["日期"].map(tpex)
    if old is not None and len(old):
        new = pd.concat([old, new], ignore_index=True).drop_duplicates("日期", keep="last")
    new = new.sort_values("日期")
    print(new.tail(6).to_string(index=False), flush=True)
    if TEST:
        return
    os.makedirs("data", exist_ok=True)
    new.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"寫入 {OUT}，共 {len(new)} 天（{new['日期'].min()} ~ {new['日期'].max()}）；上市缺 {int(new['上市億'].isna().sum())} 天、上櫃缺 {int(new['上櫃億'].isna().sum())} 天", flush=True)


if __name__ == "__main__":
    main()
