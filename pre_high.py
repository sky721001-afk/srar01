"""歷史新高要用：上市櫃比我們每日資料還早的股票，補「每日資料開始以前」的最高價。
每日資料（data/hist + data/price_YYYY.csv）證交所從 2004/02/11、櫃買從 2007 年起才有，
更早上市櫃的股票要另外查，才知道現在是不是「上市櫃以來」最高：
  上市：證交所「個股年成交資訊」（FMNPTK，民國 80 年起每年最高價，一檔一次查完）。
        這是盤中最高價，比收盤高或一樣，所以只會讓歷史新高更難成立，不會誤標。
        民國 80 年就已經上市的（更早的價錢查不到），標成不完整，網頁不標歷史。
  上櫃（或上市前在櫃買）：櫃買「個股日成交資訊」（民國 83 年起，一個月一次），從每日資料開始前一個月往回查到上櫃。
離自己高點越近的股票先查；時間到就停，下次接著查。查完一檔就固定不變。
產出 data/hist/pre_high.csv：代號, 舊最高, 舊最高日, 查到最早, 完整(1/0), 查詢日
用法：python pre_high.py [--minutes 300]
"""
import argparse
import glob
import os
import random
import re
import time
from datetime import date, datetime

import pandas as pd

from price import get_json, num

OUT = "data/hist/pre_high.csv"
FMNPTK = "https://www.twse.com.tw/rwd/zh/afterTrading/FMNPTK?stockNo={c}&response=json"
TPEX_DAY = "https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStock?code={c}&date={y}%2F{m:02d}%2F01&response=json"
TPEX_FIRST = (1994, 1)


def load_all():
    paths = sorted(glob.glob("data/hist/price_*.csv.gz")) + sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    px = pd.concat([pd.read_csv(p, dtype={"代號": str}, usecols=["日期", "市場", "代號", "收"], encoding="utf-8-sig") for p in paths], ignore_index=True)
    return px.dropna(subset=["收"]).drop_duplicates(["日期", "代號"], keep="last")


def nap(fast=False):
    time.sleep(random.uniform(1.8, 2.6) if fast else random.uniform(3.5, 5))


def twse_years(c, first):
    """證交所年資料：回傳 (每日資料開始前的最高價, 那年, 最早年度)。"""
    j = get_json(FMNPTK.format(c=c))
    nap()
    rows = []
    for t in j.get("tables", []) if isinstance(j, dict) else []:
        if (t.get("fields") or [""])[0] == "年度":   # 第二張表是「近年最高價」摘要，不要
            rows += t.get("data") or []
    best, when, y0 = None, None, None
    for r in rows:
        y = int(str(r[0]).strip()) + 1911
        y0 = y if y0 is None else min(y0, y)
        hi = num(r[4])
        md = str(r[5]).strip()
        try:
            hd = date(y, int(md.split("/")[0]), int(md.split("/")[1]))
        except Exception:
            hd = date(y, 12, 31)
        if hi is None or hd >= first:
            continue
        if best is None or hi > best:
            best, when = hi, hd.strftime("%Y/%m/%d")
    return best, when, y0


def tpex_back(c, y, m, allow_empty, stop_before):
    """櫃買個股日成交：從 (y, m) 往回一個月一個月查，日期早於 stop_before 的收盤取最高。"""
    best, when, earliest, empty, found = None, None, None, 0, False
    while (y, m) >= TPEX_FIRST:
        j = get_json(TPEX_DAY.format(c=c, y=y, m=m))
        nap(fast=True)
        data = []
        for t in j.get("tables", []) if isinstance(j, dict) else []:
            data += t.get("data") or []
        got = 0
        for r in data:
            try:
                ry, rm, rd = (int(x) for x in str(r[0]).strip().rstrip("*＊").split("/"))
                d = date(ry + 1911, rm, rd)
            except Exception:
                continue
            cl = num(r[6])
            if cl is None or d >= stop_before:
                continue
            got += 1
            earliest = d if earliest is None else min(earliest, d)
            if best is None or cl > best:
                best, when = cl, d.strftime("%Y/%m/%d")
        if got:
            found, empty = True, 0
        else:
            empty += 1
            if empty >= (3 if found else allow_empty):
                break
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return best, when, earliest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=300)
    a = ap.parse_args()
    t0 = time.time()
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last")
    px = load_all()
    px = px[px["代號"].isin(set(n["代號"]))]
    start = px.groupby("市場")["日期"].min().to_dict()
    days = sorted(px["日期"].unique())
    k = {d: i for i, d in enumerate(days)}
    g = px.sort_values("日期").groupby("代號")
    first = g.first()[["日期", "市場"]]
    info = pd.DataFrame({"首日": first["日期"], "首市場": first["市場"], "最高": g["收"].max(), "最新": g["收"].last()})
    s_tw, s_tp = k[start["上市"]], k[start["上櫃"]]
    # 每日資料開始後 20 個交易日內就有的 = 更早就上市櫃了；上市首日在櫃買資料開始以前的，也可能是從櫃買轉上市
    info["舊"] = info["首日"].map(k) <= max(s_tw, s_tp) + 20
    todo = info[info["舊"]].copy()
    done = pd.read_csv(OUT, dtype={"代號": str}, encoding="utf-8-sig") if os.path.exists(OUT) else pd.DataFrame(columns=["代號", "舊最高", "舊最高日", "查到最早", "完整", "查詢日"])
    todo = todo[~todo.index.isin(set(done["代號"]))]
    todo["近"] = todo["最新"] / todo["最高"]
    todo = todo.sort_values("近", ascending=False)
    print(f"資料起日 {start}；早於資料的股票 {int(info['舊'].sum())} 檔，還要查 {len(todo)} 檔", flush=True)
    out, fails = [], 0
    today = datetime.now().strftime("%Y/%m/%d")

    def save():
        if out:
            pd.concat([done, pd.DataFrame(out)], ignore_index=True).drop_duplicates("代號", keep="last").sort_values("代號").to_csv(OUT, index=False, encoding="utf-8-sig")

    import threading
    lock = threading.Lock()
    queue = list(todo.iterrows())
    state = {"fails": 0, "stop": False}

    def one(c, r):
        F = datetime.strptime(r["首日"], "%Y/%m/%d").date()
        best, when, earliest, full = None, None, None, 1
        if r["首市場"] == "上市" and k[r["首日"]] <= s_tw + 20:
            best, when, y0 = twse_years(c, F)
            earliest = f"{y0}" if y0 else None
            if y0 is None or y0 <= 1991:
                full = 0                        # 民國 80 年以前就上市，更早的價錢查不到
            if y0 and y0 >= 1994:               # 上市前可能在櫃買
                b2, w2, e2 = tpex_back(c, y0, 12, 13, date(y0, 12, 31) if F.year > y0 else F)
                if b2 is not None and (best is None or b2 > best):
                    best, when = b2, w2
                if e2:
                    earliest = e2.strftime("%Y/%m/%d")
        else:
            allow = 2 if r["首市場"] == "上市" else 13
            best, when, e2 = tpex_back(c, F.year, F.month, allow, F)
            earliest = e2.strftime("%Y/%m/%d") if e2 else None
            if e2 is not None and (e2.year, e2.month) <= TPEX_FIRST:
                full = 0                        # 查到民國 83 年 1 月還有資料，更早的查不到
        return {"代號": c, "舊最高": best, "舊最高日": when, "查到最早": earliest, "完整": full, "查詢日": today}

    def worker():
        while True:
            with lock:
                if state["stop"] or not queue:
                    return
                if time.time() - t0 > a.minutes * 60:
                    state["stop"] = True
                    print("時間到，先停，下次接著查", flush=True)
                    return
                c, r = queue.pop(0)
            try:
                row = one(c, r)
                with lock:
                    out.append(row)
                    print(f"{c} 首日 {r['首日']}（{r['首市場']}）舊最高 {row['舊最高']}（{row['舊最高日']}）查到最早 {row['查到最早']} 完整 {row['完整']}；資料內最高 {r['最高']}、最新 {r['最新']}", flush=True)
                    if len(out) % 10 == 0:
                        save()
            except Exception as e:
                with lock:
                    state["fails"] += 1
                    print(f"{c} 失敗：{e}", flush=True)
                    if state["fails"] >= 15:
                        state["stop"] = True
                        print("失敗太多次，先停", flush=True)

    ths = [threading.Thread(target=worker) for _ in range(2)]   # 兩檔同時查，速度約兩倍
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    fails = state["fails"]
    save()
    left = len(todo) - len(out)
    print(f"這次查了 {len(out)} 檔，失敗 {fails}，還剩 {left} 檔", flush=True)
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as fh:
        fh.write(f"left={left if len(out) >= 5 else 0}\n")


if __name__ == "__main__":
    main()
