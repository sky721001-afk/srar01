"""抓大盤指數（加權指數、櫃買指數）每日收盤，存成 data/index.csv：日期、加權指數、櫃買指數。
用途：市場寬度圖對照大盤（看背離）、之後算「比大盤強的股票」（個股漲幅 − 大盤漲幅）。
資料來源（都是官方月資料，一次一個月）：
  加權指數：證交所 發行量加權股價指數歷史資料（TAIEX/MI_5MINS_HIST）
  櫃買指數：櫃買中心 櫃買指數歷史資料（indexInfo/inx）
日期格式和 price_YYYY.csv 一致（2026/12/11）。
用法：
  python index_price.py              正式：沒有檔案就從 2025/01 抓到今天；有檔案就只補最近兩個月
  python index_price.py --test       試跑：只抓最近兩個月，印出結果，寫到 index_test.csv，不動正式檔
  python index_price.py --full       從 2025/01 全部重抓
"""
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

OUT = "data/index.csv"
START = (2025, 1)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TWSE_URL = "https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST?date={ymd}&response=json"
TPEX_URL = "https://www.tpex.org.tw/www/zh-tw/indexInfo/inx?date={slash}&id=&response=json"
TPEX_OLD_URL = "https://www.tpex.org.tw/web/stock/iNdex_info/inx/inx_result.php?l=zh-tw&d={roc}&o=json"   # 舊版網址，新網址抓不到時當後備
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
        except Exception as e:      # 網路、被擋、回傳不是 JSON 都重試
            last = e
            time.sleep(2 * (i + 1))
    print(f"  取不到 {url}：{last}", flush=True)
    return None


def find_tables(obj, out=None):
    """遞迴找出所有同時有 fields 和 data 的表（證交所、櫃買的回傳格式不太一樣）。"""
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
    if y < 1911:          # 民國年（115）轉西元；已經是西元（2026）就直接用
        y += 1911
    return f"{y:04d}/{int(m.group(2)):02d}/{int(m.group(3)):02d}"


def parse_ohlc(j):
    """回傳 {日期(2026/12/11): (開, 高, 低, 收)}。照欄名找：開盤/開市、最高、最低、收盤/收市；日期欄用民國年格式辨認。
    開高低找不到時用收盤補（只影響K棒形狀，不影響收盤）。"""
    res = {}
    if j is None:
        return res
    for t in find_tables(j):
        fields = [re.sub(r"<[^>]+>|\s", "", str(f)) for f in t["fields"]]
        pick = lambda *keys: next((i for i, f in enumerate(fields) if any(k in f for k in keys)), None)
        ci = pick("收盤", "收市")
        if ci is None:
            continue
        oi, hi, li = pick("開盤", "開市"), pick("最高"), pick("最低")
        for row in t["data"]:
            if not isinstance(row, list) or len(row) <= ci:
                continue
            d = roc_to_date(row[0])
            c = num(row[ci])
            if not d or c is None:
                continue
            g = lambda i: (num(row[i]) if i is not None and i < len(row) else None) or c
            res[d] = (g(oi), g(hi), g(li), c)
    if not res and isinstance(j, dict) and isinstance(j.get("aaData"), list):    # 舊版櫃買格式：[日期, 開市, 最高, 最低, 收市, 漲跌]
        for row in j["aaData"]:
            if isinstance(row, list) and len(row) >= 5:
                d = roc_to_date(row[0])
                c = num(row[4])
                if d and c is not None:
                    res[d] = tuple((num(row[i]) or c) for i in (1, 2, 3)) + (c,)
    return res


def parse_index(j):
    """回傳 {日期: 收盤指數}。"""
    return {d: v[3] for d, v in parse_ohlc(j).items()}


_month_cache = {}


def fetch_month(y, m):
    """抓某個月的加權、櫃買（開高低收），同一個月只抓一次。"""
    if (y, m) in _month_cache:
        return _month_cache[(y, m)]
    d1 = date(y, m, 1)
    a = parse_ohlc(get_json(TWSE_URL.format(ymd=d1.strftime("%Y%m%d"))))
    jb = get_json(TPEX_URL.format(slash=d1.strftime("%Y/%m/%d").replace("/", "%2F")))
    b = parse_ohlc(jb)
    if not b:
        print(f"  櫃買新網址沒解析出資料，回傳開頭：{str(jb)[:300]}", flush=True)
        jb2 = get_json(TPEX_OLD_URL.format(roc=f"{y - 1911}/{m:02d}"))
        b = parse_ohlc(jb2)
        if not b:
            print(f"  櫃買舊網址也沒資料，回傳開頭：{str(jb2)[:300]}", flush=True)
    time.sleep(1.0)
    _month_cache[(y, m)] = (a, b)
    return a, b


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
    if os.path.exists(OUT) and not FULL:
        old = pd.read_csv(OUT, dtype=str, encoding="utf-8-sig")
    if old is not None and len(old) and not TEST:
        last = old["日期"].max().split("/")
        start = (int(last[0]), int(last[1]))
        prev = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        start = min(start, prev)          # 至少補到上個月，順便修正月初可能漏的
    elif TEST:
        start = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    else:
        start = START
    twse, tpex = {}, {}
    for y, m in months(start, today):
        a, b = fetch_month(y, m)
        twse.update({d: v[3] for d, v in a.items()})
        tpex.update({d: v[3] for d, v in b.items()})
        print(f"{y}/{m:02d}：加權 {len(a)} 天、櫃買 {len(b)} 天", flush=True)
    if not twse and not tpex:
        print("兩個指數都沒抓到，結束（不覆蓋舊檔）", flush=True)
        sys.exit(1)
    new = pd.DataFrame({"日期": sorted(set(twse) | set(tpex))})
    new["加權指數"] = new["日期"].map(twse)
    new["櫃買指數"] = new["日期"].map(tpex)
    if old is not None and len(old) and not TEST:
        old = old.copy()
        old["加權指數"] = pd.to_numeric(old["加權指數"], errors="coerce")
        old["櫃買指數"] = pd.to_numeric(old["櫃買指數"], errors="coerce")
        new = pd.concat([old, new], ignore_index=True).drop_duplicates("日期", keep="last")
    new = new.sort_values("日期")
    path = OUT.replace(".csv", "_test.csv") if TEST else OUT
    os.makedirs("data", exist_ok=True)
    new.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"寫入 {path}，共 {len(new)} 天（{new['日期'].min()} ~ {new['日期'].max()}）；加權缺 {int(new['加權指數'].isna().sum())} 天、櫃買缺 {int(new['櫃買指數'].isna().sum())} 天", flush=True)
    print(new.tail(6).to_string(index=False), flush=True)
    if twse and not tpex:
        print("注意：只有加權抓到，櫃買沒抓到（網址或格式可能要調整），請把這個畫面給我", flush=True)
    if tpex and not twse:
        print("注意：只有櫃買抓到，加權沒抓到（網址或格式可能要調整），請把這個畫面給我", flush=True)


K_OUT = "data/index_k.csv"     # 籌碼K網頁「比對K線」用：代號(加權/櫃買),日期,開,高,低,收
K_START = (2023, 12)           # 和分點資料一樣往回約 3 年（個股K線小檔也回補到 2023/12）


def update_k():
    today = today_tw()
    old = None
    if os.path.exists(K_OUT) and not FULL and not TEST:
        old = pd.read_csv(K_OUT, dtype=str, encoding="utf-8-sig")
    if old is not None and len(old):
        last = old["日期"].max().split("/")
        prev = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        start = min((int(last[0]), int(last[1])), prev)
        first = old["日期"].min().split("/")
        if (int(first[0]), int(first[1])) > K_START:      # 起點往前移了：這次從新起點整段補一次
            start = K_START
    elif TEST:
        start = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    else:
        start = K_START
    rows = []
    for y, m in months(start, today):
        a, b = fetch_month(y, m)
        for name, part in (("加權", a), ("櫃買", b)):
            for d, (o, h, l, c) in part.items():
                rows.append({"代號": name, "日期": d, "開": o, "高": h, "低": l, "收": c})
        print(f"K線 {y}/{m:02d}：加權 {len(a)} 天、櫃買 {len(b)} 天", flush=True)
    if not rows:
        print("指數K線沒抓到，不覆蓋舊檔", flush=True)
        return
    new = pd.DataFrame(rows)
    if old is not None and len(old):
        new = pd.concat([old, new.astype(str)], ignore_index=True)
    new = new.drop_duplicates(["代號", "日期"], keep="last").sort_values(["代號", "日期"])
    path = K_OUT.replace(".csv", "_test.csv") if TEST else K_OUT
    new.to_csv(path, index=False, encoding="utf-8-sig")
    for name in ("加權", "櫃買"):
        part = new[new["代號"] == name]
        if len(part):
            print(f"{path} {name}：{len(part)} 天（{part['日期'].min()} ~ {part['日期'].max()}）", flush=True)
    print(new.tail(4).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
    update_k()
