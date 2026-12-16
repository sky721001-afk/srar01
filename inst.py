"""每日外資、投信買賣超：抓證交所（上市 T86）與櫃買中心（上櫃）的三大法人個股日報，存成年度檔 data/inst_YYYY.csv。

用法：
  python inst.py                          # 補最近 7 天內缺的日子（每天排程用）
  python inst.py 2024-11-01 2026-12-16    # 補指定範圍（回補用）
環境變數：
  MAX_DATES   這次最多處理幾個日期（預設 60）
只處理 data/price_YYYY.csv 裡有的交易日（休市日自動略過）。
欄位：日期、市場、代號、外資、投信（單位：張，＝股數÷1000 四捨五入；正數買超、負數賣超）
外資＝外資及陸資（不含外資自營商）＋外資自營商，和證交所「外資及陸資」合計相同。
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
COLS = ["日期", "市場", "代號", "外資", "投信"]
SLEEP_SEC = 4
MAX_DATES = int(os.environ.get("MAX_DATES", "60"))
TWSE_URL = "https://www.twse.com.tw/rwd/zh/fund/T86?date={ymd}&selectType=ALLBUT0999&response=json"
TPEX_URLS = [
    "https://www.tpex.org.tw/www/zh-tw/insti/dailyTrade?type=Daily&sect=EW&date={slash}&response=json",
    "https://www.tpex.org.tw/web/stock/3insti/daily_trade/3itrade_hedge_result.php?l=zh-tw&o=json&se=EW&t=D&d={roc}",
]


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def find_tables(obj, out=None):
    out = [] if out is None else out
    if isinstance(obj, dict):
        if isinstance(obj.get("fields"), list) and isinstance(obj.get("data"), list):
            out.append((obj["fields"], obj["data"]))
        for v in obj.values():
            find_tables(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_tables(v, out)
    return out


def num(x):
    s = str(x).replace(",", "").strip()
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
    """回傳 (代號欄, [外資欄...], 投信欄)。有外資合計欄就只用它，沒有就把「不含外資自營商」和「外資自營商」相加。"""
    ic = next(i for i, n in enumerate(names) if n in ("證券代號", "代號"))
    net = [i for i, n in enumerate(names) if "買賣超" in n]
    fx = [i for i in net if "外" in names[i]]
    total = [i for i in fx if "不含" not in names[i] and "自營商" not in names[i]]
    fx = total[:1] if total else [i for i in fx if "不含" in names[i] or "外資自營商" in names[i]]
    it = next(i for i in net if "投信" in names[i])
    if not fx:
        raise KeyError("找不到外資買賣超欄")
    return ic, fx, it


def parse_tpex(j, d, market):
    """櫃買的欄位名稱只有「買進股數、賣出股數、買賣超股數」重複 7 組，要靠位置：
    2-4 外資及陸資(不含外資自營商)、5-7 外資自營商、8-10 外資及陸資合計、11-13 投信、
    14-16 自營商(自行買賣)、17-19 自營商(避險)、20-22 自營商合計、23 三大法人合計。
    用「合計＝各項相加」核對位置對不對，不對就不收。"""
    for fields, data in find_tables(j):
        names = [str(f).strip() for f in fields]
        if not names or names[0] != "代號" or len(names) < 24 or "合計" not in names[23]:
            continue
        rows, good, bad = [], 0, 0
        for x in data:
            v = [num(c) or 0 for c in x[:24]]
            if abs(v[10] - (v[4] + v[7])) < 1 and abs(v[23] - (v[10] + v[13] + v[22])) < 1:
                good += 1
            else:
                bad += 1
            code = str(x[0]).strip()
            if re.fullmatch(r"\d{4}", code) and code >= "1101":
                rows.append([d.strftime("%Y/%m/%d"), market, code, round(v[10] / 1000), round(v[13] / 1000)])
        if bad > good * 0.01:
            raise RuntimeError(f"櫃買欄位位置核對不過（對 {good}、錯 {bad}）")
        if not rows:
            raise NoData("0 列")
        return rows, names
    raise NoData("找不到三大法人表")


def parse(j, d, market):
    best = None
    for fields, data in find_tables(j):
        names = [str(f).replace("<br>", "").replace(" ", "").strip() for f in fields]
        if any(n in ("證券代號", "代號") for n in names) and any("投信" in n for n in names):
            if best is None or len(data) > len(best[1]):
                best = (names, data)
    if best is None:
        raise NoData("找不到三大法人表")
    names, data = best
    if not data:
        raise NoData("0 列")
    ic, fx, it = columns(names)
    rows = []
    for x in data:
        code = str(x[ic]).strip()
        if not re.fullmatch(r"\d{4}", code) or code < "1101":
            continue
        f = sum(num(x[i]) or 0 for i in fx)
        t = num(x[it]) or 0
        rows.append([d.strftime("%Y/%m/%d"), market, code, round(f / 1000), round(t / 1000)])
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
        try:
            u = url.format(slash=d.strftime("%Y/%m/%d").replace("/", "%2F"),
                           roc=f"{d.year - 1911}/{d.month:02d}/{d.day:02d}")
            j = get_json(u)
            got = str(j.get("date") or j.get("reportDate") or "")
            digits = re.sub(r"\D", "", got)
            if digits and digits not in (d.strftime("%Y%m%d"), f"{d.year - 1911}{d.month:02d}{d.day:02d}"):
                raise RuntimeError(f"回傳日期 {got} 不符")
            return parse_tpex(j, d, market)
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
    for p in glob.glob("data/inst_[0-9][0-9][0-9][0-9].csv"):
        df = pd.read_csv(p, usecols=["日期", "市場"], dtype=str, encoding="utf-8-sig")
        done |= set(zip(df["日期"], df["市場"]))
    return done


def flush(buffer):
    if not buffer:
        return
    new = pd.DataFrame(buffer, columns=COLS)
    for year, part in new.groupby(new["日期"].str[:4]):
        path = f"data/inst_{year}.csv"
        if os.path.exists(path):
            old = pd.read_csv(path, dtype={"代號": str}, encoding="utf-8-sig")
            part = pd.concat([old, part], ignore_index=True)
        part = part.drop_duplicates(["日期", "市場", "代號"], keep="last").sort_values(["日期", "市場", "代號"])
        part.to_csv(path, index=False, encoding="utf-8-sig")


def main(argv):
    end = datetime.strptime(argv[2], "%Y-%m-%d").date() if len(argv) >= 3 else today_tw()
    start = datetime.strptime(argv[1], "%Y-%m-%d").date() if len(argv) >= 2 else end - timedelta(days=7)
    trade, done = trading_days(), read_done()
    todo = []
    d = start
    while d <= end:
        s = d.strftime("%Y/%m/%d")
        pending = [m for m in ("上市", "上櫃") if (s, m) in trade and (s, m) not in done]
        if pending:
            todo.append((d, pending))
        d += timedelta(days=1)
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
                    for r in [r for r in rows if r[2] in ("2330", "3617", "6913", "2471")][:3]:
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
