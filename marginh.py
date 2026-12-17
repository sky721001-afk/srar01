"""每日融資融券餘額（籌碼K副圖用）：抓證交所（上市 MI_MARGN）與櫃買中心（上櫃）的融資融券日報，
存成年度檔 data/marginh_YYYY.csv。官方資料，免費，可以回補好幾年。

用法：
  python marginh.py                          # 補最近 10 天內缺的日子（每天排程用）
  python marginh.py 2023-12-01 2026-12-16    # 補指定範圍（回補用，新到舊）
環境變數：
  MAX_DATES   這次最多處理幾個日期（預設 60）
只處理 data/price_YYYY.csv 裡有的交易日（休市日自動略過）。
欄位：日期、市場、代號、資餘、資增、券餘、券增（單位：張；增＝今日餘額－前日餘額）
（和 margin.py 不同：那支抓富邦近 40 天、欄位比較細，給 CB 彙總用；這支抓官方、可以回補很久。）
"""
import glob
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["日期", "市場", "代號", "資餘", "資增", "券餘", "券增"]
SLEEP_SEC = 4
MAX_DATES = int(os.environ.get("MAX_DATES", "60"))
TWSE_URL = "https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?date={ymd}&selectType=ALL&response=json"
TPEX_URLS = [
    "https://www.tpex.org.tw/www/zh-tw/margin/balance?date={slash}&response=json",
    "https://www.tpex.org.tw/web/stock/margin_trading/margin_balance/margin_bal_result.php?l=zh-tw&o=json&d={roc}",
]
# 櫃買舊網址沒有欄位名稱（只有 aaData），照官網表頭的位置
TPEX_OLD_FIELDS = ["代號", "名稱", "前資餘額", "資買", "資賣", "現償", "資餘額", "資屬證金", "資使用率", "資限額",
                   "前券餘額", "券賣", "券買", "券償", "券餘額", "券屬證金", "券使用率", "券限額", "資券相抵", "備註"]


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def find_tables(obj, out=None):
    out = [] if out is None else out
    if isinstance(obj, dict):
        if isinstance(obj.get("fields"), list) and isinstance(obj.get("data"), list):
            out.append((obj["fields"], obj["data"]))
        if isinstance(obj.get("aaData"), list) and obj["aaData"] and len(obj["aaData"][0]) >= 15:
            out.append((TPEX_OLD_FIELDS, obj["aaData"]))
        for v in obj.values():
            find_tables(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_tables(v, out)
    return out


def num(x):
    s = re.sub(r"<[^>]*>", "", str(x)).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


class NoData(Exception):
    pass


def get_json(url):
    last = None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r.json()
        except Exception as e:
            last = e
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"請求失敗：{type(last).__name__}: {last}")


def columns(names):
    """回傳 (代號, 資前, 資今, 券前, 券今) 的欄位位置。
    證交所：融資、融券各有一組「前日餘額、今日餘額」，名稱重複，照出現順序；櫃買：前資餘額、資餘額、前券餘額、券餘額。"""
    ic = next(i for i, n in enumerate(names) if n in ("代號", "證券代號", "股票代號"))
    prev = [i for i, n in enumerate(names) if n.startswith("前日餘額")]
    now = [i for i, n in enumerate(names) if n.startswith("今日餘額")]
    if len(prev) >= 2 and len(now) >= 2:
        return ic, prev[0], now[0], prev[1], now[1]
    f = lambda pred: next(i for i, n in enumerate(names) if pred(n))
    return (ic, f(lambda n: n.startswith("前資餘額")), f(lambda n: n.startswith("資餘額")),
            f(lambda n: n.startswith("前券餘額")), f(lambda n: n.startswith("券餘額")))


def parse(j, d, market):
    best = None
    for fields, data in find_tables(j):
        names = [re.sub(r"<[^>]*>|\s", "", str(x)) for x in fields]
        try:
            cols = columns(names)
        except StopIteration:
            continue
        if best is None or len(data) > len(best[2]):
            best = (names, cols, data)
    if best is None:
        raise NoData("找不到融資融券表")
    names, (ic, mp, mn, sp, sn), data = best
    rows = []
    for x in data:
        code = str(x[ic]).strip()
        if not re.fullmatch(r"\d{4}", code) or code < "1101":
            continue
        v = [num(x[i]) for i in (mp, mn, sp, sn)]
        if any(t is None for t in v):
            continue
        rows.append([d.strftime("%Y/%m/%d"), market, code, round(v[1]), round(v[1] - v[0]), round(v[3]), round(v[3] - v[2])])
    if not rows:
        raise NoData("0 列")
    return rows, names


def fetch_market(market, d):
    if market == "上市":
        j = get_json(TWSE_URL.format(ymd=d.strftime("%Y%m%d")))
        stat = str(j.get("stat", ""))
        if "沒有符合條件" in stat or "查詢日期" in stat:
            raise NoData(stat)
        if stat != "OK":
            raise RuntimeError(f"證交所回應異常：{stat}")
        if str(j.get("date", "")) not in ("", d.strftime("%Y%m%d")):
            raise RuntimeError(f"回傳日期 {j.get('date')} 不符")
        return parse(j, d, market)
    last = None
    for url in TPEX_URLS:
        u = url.format(slash=d.strftime("%Y/%m/%d").replace("/", "%2F"),
                       roc=f"{d.year - 1911}/{d.month:02d}/{d.day:02d}")
        try:
            j = get_json(u)
            got = str(j.get("date") or j.get("reportDate") or "")
            digits = re.sub(r"\D", "", got)
            if digits and digits not in (d.strftime("%Y%m%d"), f"{d.year - 1911}{d.month:02d}{d.day:02d}"):
                raise RuntimeError(f"回傳日期 {got} 不符")
            return parse(j, d, market)
        except Exception as e:
            if isinstance(e, NoData) and "j" in locals():   # 印出回應的樣子，方便看格式
                print(f"  櫃買回應（{u[:70]}）：keys={list(j)[:12]} 內容={str(j)[:400]}", flush=True)
            last = e
    raise last if isinstance(last, NoData) else RuntimeError(f"櫃買兩個網址都失敗：{last}")


def trading_days():
    days = set()
    for p in glob.glob("data/price_[0-9][0-9][0-9][0-9].csv"):
        df = pd.read_csv(p, usecols=["日期", "市場"], dtype=str, encoding="utf-8-sig")
        days |= set(zip(df["日期"], df["市場"]))
    return days


def read_done():
    done = set()
    for p in glob.glob("data/marginh_[0-9][0-9][0-9][0-9].csv"):
        df = pd.read_csv(p, usecols=["日期", "市場"], dtype=str, encoding="utf-8-sig")
        done |= set(zip(df["日期"], df["市場"]))
    return done


def flush(buffer):
    if not buffer:
        return
    new = pd.DataFrame(buffer, columns=COLS)
    for year, part in new.groupby(new["日期"].str[:4]):
        path = f"data/marginh_{year}.csv"
        if os.path.exists(path):
            old = pd.read_csv(path, dtype={"代號": str}, encoding="utf-8-sig")
            part = pd.concat([old, part], ignore_index=True)
        part = part.drop_duplicates(["日期", "市場", "代號"], keep="last").sort_values(["日期", "市場", "代號"])
        part.to_csv(path, index=False, encoding="utf-8-sig")


def main(argv):
    end = datetime.strptime(argv[2], "%Y-%m-%d").date() if len(argv) >= 3 else today_tw()
    start = datetime.strptime(argv[1], "%Y-%m-%d").date() if len(argv) >= 2 else end - timedelta(days=10)
    trade, done = trading_days(), read_done()
    todo = []
    d = end
    while d >= start:                      # 新到舊：先補近的，網頁馬上看得到
        s = d.strftime("%Y/%m/%d")
        pending = [m for m in ("上市", "上櫃") if (s, m) in trade and (s, m) not in done]
        if pending:
            todo.append((d, pending))
        d -= timedelta(days=1)
    print(f"範圍 {start} ~ {end}，需要處理 {len(todo)} 天，這次最多處理 {MAX_DATES} 天", flush=True)
    buffer, errors, processed, shown = [], [], 0, set()
    for d, markets in todo[:MAX_DATES]:
        processed += 1
        got = {}
        for m in markets:
            try:
                rows, names = fetch_market(m, d)
                if m not in shown:          # 第一次印出欄位名稱和幾檔，方便對照
                    shown.add(m)
                    print(f"  {m} 欄位：{names}", flush=True)
                    for r in [r for r in rows if r[2] in ("2330", "3617", "6913", "2471", "1101")][:3]:
                        print(f"  {m} {r}", flush=True)
                buffer += rows
                got[m] = len(rows)
            except NoData as e:
                got[m] = f"沒資料（{e}）"
            except Exception as e:
                errors.append(f"{d} {m}：{e}")
                got[m] = "失敗"
            time.sleep(SLEEP_SEC)
        print(f"{d} {got}", flush=True)
        if processed % 20 == 0:
            flush(buffer)
            buffer = []
    flush(buffer)
    print(f"完成：處理 {processed} 天，失敗 {len(errors)} 項，還有 {len(todo) - processed} 天沒處理", flush=True)
    for e in errors[:10]:
        print("  失敗：", e, flush=True)


if __name__ == "__main__":
    main(sys.argv)
