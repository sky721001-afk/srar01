"""回補 2023/11 以前的每日價量（創新高頁的 5年、歷史新高要用）。
來源和每天排程一樣：證交所 MI_INDEX（2004/02/11 起才有）、櫃買中心每日收盤行情（2007 年起）。免費、官方。
從新往舊抓（先補到 5 年，再一路補到最早），上市、上櫃兩邊同時抓，每 60 分鐘存回 GitHub 一次，時間到就停，下次接著跑。
產出：data/hist/price_YYYY.csv.gz（欄位同 price_YYYY.csv）、data/hist/closed_days.csv（確認沒資料的日子）。
不動 data/price_YYYY.csv，所以每天的排程完全不受影響。
用法：python hist_price.py [--end 2023-11-30] [--minutes 320]
"""
import argparse
import os
import random
import subprocess
import threading
import time
from datetime import date, datetime, timedelta

import pandas as pd

from price import COLS, NoData, fetch_market

DIR = "data/hist"
CLOSED = os.path.join(DIR, "closed_days.csv")
FIRST = {"上市": date(2004, 2, 11), "上櫃": date(2007, 1, 2)}   # 官方網站最早查得到的日子


def read_done():
    done = set()
    for f in sorted(os.listdir(DIR)) if os.path.isdir(DIR) else []:
        if f.startswith("price_") and f.endswith(".csv.gz"):
            df = pd.read_csv(os.path.join(DIR, f), usecols=["日期", "市場"], encoding="utf-8-sig")
            done |= set(zip(df["日期"], df["市場"]))
    closed = set()
    if os.path.exists(CLOSED):
        df = pd.read_csv(CLOSED, encoding="utf-8-sig")
        closed = set(zip(df["日期"], df["市場"]))
    return done, closed


def flush(buf, closed_new):
    os.makedirs(DIR, exist_ok=True)
    if buf:
        new = pd.DataFrame(buf, columns=COLS)
        for year, part in new.groupby(new["日期"].str[:4]):
            path = os.path.join(DIR, f"price_{year}.csv.gz")
            if os.path.exists(path):
                part = pd.concat([pd.read_csv(path, dtype={"代號": str}, encoding="utf-8-sig"), part], ignore_index=True)
            part = part.drop_duplicates(["日期", "市場", "代號"], keep="last").sort_values(["日期", "市場", "代號"])
            part["成交股數"] = pd.to_numeric(part["成交股數"], errors="coerce").astype("Int64")
            part.to_csv(path, index=False, encoding="utf-8-sig", compression={"method": "gzip", "mtime": 0})
    if closed_new:
        old = pd.read_csv(CLOSED, encoding="utf-8-sig") if os.path.exists(CLOSED) else pd.DataFrame(columns=["日期", "市場"])
        pd.concat([old, pd.DataFrame(sorted(closed_new), columns=["日期", "市場"])]).drop_duplicates().sort_values(["日期", "市場"]).to_csv(CLOSED, index=False, encoding="utf-8-sig")


def push(msg):
    """在 GitHub Actions 裡每隔一段就存回 GitHub，中途停掉也不會白跑（本機跑不會推）。"""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    sh = ('git add data/hist && (git diff --cached --quiet || (git commit -q -m "%s" && '
          'for i in 1 2 3 4 5; do git pull -q --rebase -X theirs && git push -q && break; '
          'git rebase --abort 2>/dev/null; sleep $((10 + RANDOM %% 20)); done))') % msg
    r = subprocess.run(["bash", "-c", sh], capture_output=True, text=True)
    print(f"存回 GitHub：{'OK' if r.returncode == 0 else r.stderr[-300:]}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default="2023-11-30")
    ap.add_argument("--minutes", type=float, default=320)
    ap.add_argument("--push-every", type=float, default=60, help="幾分鐘存回 GitHub 一次")
    a = ap.parse_args()
    t0 = time.time()
    end = datetime.strptime(a.end, "%Y-%m-%d").date()
    done, closed = read_done()
    todo = {}
    for m in ("上市", "上櫃"):
        todo[m] = []
        d = end
        while d >= FIRST[m]:
            if d.weekday() < 5 and (d.strftime("%Y/%m/%d"), m) not in done | closed:
                todo[m].append(d)
            d -= timedelta(days=1)
    print(f"還要補：上市 {len(todo['上市'])} 天、上櫃 {len(todo['上櫃'])} 天，這次最多跑 {a.minutes:.0f} 分鐘（兩個市場同時抓）", flush=True)

    lock = threading.Lock()
    buf, closed_new = [], set()
    stat = {m: {"n": 0, "good": 0, "fails": 0, "stop": False, "at": None} for m in todo}

    def worker(m):
        st, streak = stat[m], 0
        for d in todo[m]:
            if time.time() - t0 > a.minutes * 60:
                break
            try:
                rows = fetch_market(m, d)
                with lock:
                    buf.extend(rows)
                got, streak = len(rows), 0
            except NoData:
                with lock:
                    closed_new.add((d.strftime("%Y/%m/%d"), m))
                got, streak = "沒資料", 0
            except Exception as e:
                got = f"失敗 {e}"
                st["fails"] += 1
                streak += 1
            st["n"] += 1
            st["good"] += not str(got).startswith("失敗")
            st["at"] = d
            print(f"{m} {d} {got}", flush=True)
            if streak >= 12:
                print(f"{m} 連續失敗太多次，可能被擋，先停", flush=True)
                st["stop"] = True
                break
            time.sleep(random.uniform(3, 4))

    def save(push_too):
        nonlocal buf, closed_new
        with lock:
            b, c = buf, closed_new
            buf, closed_new = [], set()
        flush(b, c)
        if push_too:
            push(f"hist price backfill 上市到 {stat['上市']['at']}、上櫃到 {stat['上櫃']['at']}")

    ths = [threading.Thread(target=worker, args=(m,), daemon=True) for m in todo]
    for t in ths:
        t.start()
    last_push = time.time()
    while any(t.is_alive() for t in ths):
        time.sleep(10)
        if time.time() - last_push > a.push_every * 60:
            save(True)
            last_push = time.time()
    save(False)
    left = sum(len(todo[m]) - stat[m]["n"] for m in todo)
    good = sum(stat[m]["good"] for m in todo)
    for m in todo:
        print(f"{m}：這次 {stat[m]['n']} 天（到 {stat[m]['at']}），失敗 {stat[m]['fails']}，還剩 {len(todo[m]) - stat[m]['n']} 天", flush=True)
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as fh:
        # 剩下的如果都是一直失敗的日子，就不要無限接力
        fh.write(f"left={left if good >= 30 else 0}\n")
        fh.write(f"good={1 if left == 0 else 0}\n")       # 全部補完（不是因為一直失敗才停）


if __name__ == "__main__":
    main()
