"""每日價量：抓證交所（上市）與櫃買中心（上櫃）的全市場收盤行情，存成年度檔 data/price_YYYY.csv。

用法：
  python price.py                          # 補最近 7 天內缺的日子（每天排程用）
  python price.py 2026-12-01 2026-12-10    # 補指定範圍（回補用）
環境變數：
  MAX_DATES   這次最多處理幾個日期（分批回補用，預設 60）
欄位：日期、市場、代號、開、高、低、收、成交股數（股，不是張；換成張要除以 1000）
"""
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["日期", "市場", "代號", "開", "高", "低", "收", "成交股數"]
CLOSED_FILE = "data/price_closed_days.csv"   # 確認休市的日子（日期,市場），不要每次重查
SLEEP_SEC = 4                                # 每個請求之間的間隔，避免被擋
MAX_DATES = int(os.environ.get("MAX_DATES", "60"))
START_CODE = "1101"

TWSE_URL = "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={ymd}&type=ALLBUT0999&response=json"
TPEX_URL = "https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={slash}&type=EW&id=&response=json&order=0&sort=asc"


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def find_tables(obj, out=None):
    out = [] if out is None else out
    if isinstance(obj, dict):
        if isinstance(obj.get("fields"), list) and isinstance(obj.get("data"), list):
            out.append((obj.get("title", ""), obj["fields"], obj["data"]))
        for v in obj.values():
            find_tables(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_tables(v, out)
    return out


def clean_field(f):
    return str(f).replace("<br>", "").strip()


def num(x):
    s = str(x).replace(",", "").strip()
    if s in ("", "--", "-", "---", "X0.00"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


class NoData(Exception):
    """該日該市場沒有資料（休市日，或今天還沒公布）。"""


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


def table_rows(j, code_names, close_names):
    """從 JSON 找出收盤行情表，回傳 (欄位名稱清單, 資料列)。找不到回傳 (None, [])。"""
    best = None
    for _, fields, data in find_tables(j):
        names = [clean_field(f) for f in fields]
        if any(c in names for c in code_names) and any(c in names for c in close_names) and "成交股數" in names:
            if best is None or len(data) > len(best[1]):
                best = (names, data)
    return best if best else (None, [])


def pick(names, *cands):
    for c in cands:
        if c in names:
            return names.index(c)
    raise KeyError(cands)


def fetch_market(market, d):
    ymd = d.strftime("%Y%m%d")
    if market == "上市":
        j = get_json(TWSE_URL.format(ymd=ymd))
        stat = str(j.get("stat", ""))
        if "沒有符合條件" in stat:
            raise NoData(stat)
        if stat != "OK":
            raise RuntimeError(f"證交所回應異常：{stat}")
        code_names, close_names, o, h, l, c = ["證券代號"], ["收盤價"], "開盤價", "最高價", "最低價", "收盤價"
    else:
        j = get_json(TPEX_URL.format(slash=d.strftime("%Y/%m/%d").replace("/", "%2F")))
        if str(j.get("stat", "")).lower() != "ok":
            raise RuntimeError(f"櫃買回應異常：{j.get('stat')}")
        code_names, close_names, o, h, l, c = ["代號"], ["收盤"], "開盤", "最高", "最低", "收盤"
    if str(j.get("date", "")) != ymd:
        raise RuntimeError(f"回傳日期 {j.get('date')} 與要求的 {ymd} 不符，不收")
    names, data = table_rows(j, code_names, close_names)
    if names is None:
        raise RuntimeError("找不到收盤行情表")
    if not data:
        raise NoData("0 列")
    ic, io, ih, il, ic2, iv = pick(names, *code_names), pick(names, o), pick(names, h), pick(names, l), pick(names, c), pick(names, "成交股數")
    rows = []
    for x in data:
        code = str(x[ic]).strip()
        if re.fullmatch(r"\d{4}", code) and code >= START_CODE:
            vol = num(x[iv])
            rows.append([d.strftime("%Y/%m/%d"), market, code, num(x[io]), num(x[ih]), num(x[il]), num(x[ic2]), int(vol) if vol is not None else None])
    return rows


def read_done():
    done = set()
    if os.path.isdir("data"):
        for f in sorted(os.listdir("data")):
            if re.fullmatch(r"price_\d{4}\.csv", f):
                df = pd.read_csv(os.path.join("data", f), usecols=["日期", "市場"], encoding="utf-8-sig")
                done |= set(zip(df["日期"], df["市場"]))
    closed = set()
    if os.path.exists(CLOSED_FILE):
        df = pd.read_csv(CLOSED_FILE, encoding="utf-8-sig")
        closed = set(zip(df["日期"], df["市場"]))
    return done, closed


def flush(buffer, closed_new):
    """把暫存的資料併進對應年度檔（同一天同一檔重複就以新的為準）。"""
    os.makedirs("data", exist_ok=True)
    if buffer:
        new = pd.DataFrame(buffer, columns=COLS)
        for year, part in new.groupby(new["日期"].str[:4]):
            path = f"data/price_{year}.csv"
            if os.path.exists(path):
                old = pd.read_csv(path, dtype={"代號": str}, encoding="utf-8-sig")
                part = pd.concat([old, part], ignore_index=True)
            part = part.drop_duplicates(["日期", "市場", "代號"], keep="last").sort_values(["日期", "市場", "代號"])
            part["成交股數"] = pd.to_numeric(part["成交股數"], errors="coerce").astype("Int64")
            part.to_csv(path, index=False, encoding="utf-8-sig")
    if closed_new:
        old = pd.read_csv(CLOSED_FILE, encoding="utf-8-sig") if os.path.exists(CLOSED_FILE) else pd.DataFrame(columns=["日期", "市場"])
        pd.concat([old, pd.DataFrame(sorted(closed_new), columns=["日期", "市場"])]).drop_duplicates().sort_values(["日期", "市場"]).to_csv(CLOSED_FILE, index=False, encoding="utf-8-sig")


def main(argv):
    end = datetime.strptime(argv[2], "%Y-%m-%d").date() if len(argv) >= 3 else today_tw()
    start = datetime.strptime(argv[1], "%Y-%m-%d").date() if len(argv) >= 2 else end - timedelta(days=7)
    today = today_tw()
    done, closed = read_done()
    todo = []
    d = start
    while d <= end:
        if d.weekday() < 5:
            pending = [m for m in ("上市", "上櫃") if (d.strftime("%Y/%m/%d"), m) not in done and (d.strftime("%Y/%m/%d"), m) not in closed]
            if pending:
                todo.append((d, pending))
        d += timedelta(days=1)
    print(f"範圍 {start} ~ {end}，需要處理 {len(todo)} 天，這次最多處理 {MAX_DATES} 天", flush=True)

    buffer, closed_new, errors, added, processed = [], set(), [], 0, 0
    for d, markets in todo[:MAX_DATES]:
        processed += 1
        got = {}
        for m in markets:
            try:
                rows = fetch_market(m, d)
                buffer += rows
                got[m] = len(rows)
            except NoData:
                if d < today:                       # 過去的日子沒資料 = 休市；今天還沒公布不算
                    closed_new.add((d.strftime("%Y/%m/%d"), m))
                got[m] = "休市/未公布"
            except Exception as e:
                errors.append(f"{d} {m}：{e}")
                got[m] = "失敗"
            time.sleep(SLEEP_SEC)
        added += sum(v for v in got.values() if isinstance(v, int))
        print(f"{d} {got}", flush=True)
        if processed % 10 == 0:
            flush(buffer, closed_new)
            buffer, closed_new = [], set()
    flush(buffer, closed_new)
    left = len(todo) - processed
    print(f"完成：處理 {processed} 天，新增 {added} 列，失敗 {len(errors)} 項，還有 {left} 天沒處理", flush=True)
    for e in errors[:10]:
        print("  失敗：", e, flush=True)


if __name__ == "__main__":
    main(sys.argv)
