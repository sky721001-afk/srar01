"""補 2023/11 以前的「月底收盤」（內部人頁 10 年回補、低檔判斷要用）。
每月只抓最後一個交易日的全市場收盤：上市用證交所 MI_INDEX、上櫃用櫃買中心，從月底往前找到有資料的那天。
產出：data/price_monthend_old.csv（資料年月, 代號, 月底收盤）。已抓過的月份會跳過，可以分次跑。
用法：python price_monthend_old.py --from 10301 --to 11211 [--limit 3]
"""
import argparse
import calendar
import os
import random
import time
from datetime import date, timedelta

import pandas as pd

from price import NoData, fetch_market

OUT = "data/price_monthend_old.csv"


def months(a, b):
    y, m = divmod(int(a), 100)
    while y * 100 + m <= int(b):
        yield y * 100 + m
        m += 1
        if m > 12:
            y, m = y + 1, 1


def last_trading(market, ym):
    y, m = divmod(ym, 100)
    d = date(y + 1911, m, calendar.monthrange(y + 1911, m)[1])
    for _ in range(12):
        if d.weekday() < 5:
            try:
                rows = fetch_market(market, d)
                return d, rows
            except NoData:
                pass
            time.sleep(random.uniform(2.5, 4))
        d -= timedelta(days=1)
    raise RuntimeError(f"{market} {ym} 找不到月底交易日")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="a", default="10301")
    ap.add_argument("--to", dest="b", default="11211")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    old = pd.read_csv(OUT, dtype={"資料年月": str, "代號": str}, encoding="utf-8-sig") if os.path.exists(OUT) else pd.DataFrame(columns=["資料年月", "代號", "月底收盤", "市場"])
    done = set(zip(old["資料年月"], old["市場"]))
    new, n = [], 0
    for ym in months(a.a, a.b):
        for mk in ("上市", "上櫃"):
            if (str(ym), mk) in done:
                continue
            try:
                d, rows = last_trading(mk, ym)
            except Exception as e:
                print(f"{ym} {mk} 失敗：{e}", flush=True)
                continue
            got = [[str(ym), r[2], r[6], mk] for r in rows if r[6]]
            new += got
            print(f"{ym} {mk} {d:%Y/%m/%d} {len(got)} 檔", flush=True)
            time.sleep(random.uniform(2.5, 4))
        n += 1
        if a.limit and n >= a.limit:
            break
    if new:
        out = pd.concat([old, pd.DataFrame(new, columns=["資料年月", "代號", "月底收盤", "市場"])], ignore_index=True)
        out = out.drop_duplicates(["資料年月", "代號"], keep="last").sort_values(["代號", "資料年月"])
        out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"新增 {len(new)} 列 → {OUT}", flush=True)


if __name__ == "__main__":
    main()
