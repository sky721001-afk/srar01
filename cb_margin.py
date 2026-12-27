"""CB 母股的融資融券（CB歷史走勢查詢的副圖用）：證交所 MI_MARGN（上市）＋櫃買融資融券餘額（上櫃），官方免費。
只留有發過 CB 的股票，欄位：日期、代號、資餘、券餘、券償（融券現券償還）、互抵（資券互抵），單位張。
寫 data/cb_hist/m_YYYY.csv.gz；data/cb_hist/m_done.csv 記錄哪天哪個市場抓過。新到舊回補，可以中斷接著跑。
  python cb_margin.py --minutes 300      # 回補
  python cb_margin.py --recent 10        # 每天排程：補最近 10 天
"""
import argparse, csv, glob, gzip, os, re, threading, time
from datetime import datetime, timedelta, timezone

import marginh as M

OUT = "data/cb_hist"
COLS = ["日期", "代號", "資餘", "券餘", "券償", "互抵"]


def cb_stocks():
    s = set()
    for p in glob.glob(f"{OUT}/q_*.csv.gz"):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                s.add(r["代號"][:4])
    for p in glob.glob("data/cb_price_[0-9][0-9][0-9][0-9].csv"):
        with open(p, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                s.add(r["債券代號"][:4])
    return s


def pick(names, *cands):
    for i, n in enumerate(names):
        if any(n == c or n.startswith(c) for c in cands):
            return i
    return None


def parse(j, d, keep):
    best = None
    for fields, data in M.find_tables(j):
        names = [re.sub(r"<[^>]*>|\s", "", str(x)) for x in fields]
        try:
            cols = M.columns(names)
        except StopIteration:
            continue
        if best is None or len(data) > len(best[2]):
            best = (names, cols, data)
    if best is None:
        raise M.NoData("找不到融資融券表")
    names, (ic, mp, mn, sp, sn), data = best
    ir = pick(names, "現券償還", "券償")
    io = pick(names, "資券互抵", "資券相抵")
    rows = []
    for x in data:
        code = str(x[ic]).strip()
        if code not in keep:
            continue
        mv, sv = M.num(x[mn]), M.num(x[sn])
        if mv is None or sv is None:
            continue
        rp = M.num(x[ir]) if ir is not None else None
        of = M.num(x[io]) if io is not None else None
        rows.append({"日期": d.strftime("%Y%m%d"), "代號": code, "資餘": round(mv), "券餘": round(sv),
                     "券償": "" if rp is None else round(rp), "互抵": "" if of is None else round(of)})
    return rows


def fetch(market, d, keep):
    if market == "上市":
        j = M.get_json(M.TWSE_URL.format(ymd=d.strftime("%Y%m%d")))
        stat = str(j.get("stat", ""))
        if "沒有符合條件" in stat or "查詢日期" in stat:
            raise M.NoData(stat)
        if stat != "OK":
            raise RuntimeError(f"證交所回應異常：{stat}")
        return parse(j, d, keep)
    last = None
    for url in M.TPEX_URLS:
        u = url.format(slash=d.strftime("%Y/%m/%d").replace("/", "%2F"), roc=f"{d.year - 1911}/{d.month:02d}/{d.day:02d}")
        try:
            return parse(M.get_json(u), d, keep)
        except Exception as e:
            last = e
    raise last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=300)
    ap.add_argument("--recent", type=int, default=0)
    a = ap.parse_args()
    t0 = time.time()
    keep = cb_stocks()
    days = []
    with open(f"{OUT}/done.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["q"] == "ok":
                days.append(datetime.strptime(r["日期"], "%Y%m%d").date())
    today = datetime.now(timezone(timedelta(hours=8))).date()
    d = max(days) if days else today
    while d < today:                       # 櫃買 CB 檔還沒回補到的最近幾天
        d += timedelta(days=1)
        if d.weekday() < 5:
            days.append(d)
    days = sorted(set(days), reverse=True)
    done = set()
    p = f"{OUT}/m_done.csv"
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            done = {(r["日期"], r["市場"]) for r in csv.DictReader(f)}
    if a.recent:
        days = [x for x in days if (today - x).days <= a.recent]
        done = {k for k in done if (today - datetime.strptime(k[0], "%Y%m%d").date()).days > a.recent}
    lock = threading.Lock()
    buf, newdone = [], []
    print(f"股票 {len(keep)} 檔，日期 {len(days)} 天，已做 {len(done)}", flush=True)

    def worker(market, gap):
        n = 0
        for x in days:
            ds = x.strftime("%Y%m%d")
            if (ds, market) in done:
                continue
            if (time.time() - t0) / 60 > a.minutes:
                break
            try:
                rows = fetch(market, x, keep)
                st = "ok"
            except M.NoData:
                rows, st = [], "none"
            except Exception as e:
                print(f"  {market} {ds} 失敗：{e}", flush=True)
                time.sleep(gap * 3)
                continue
            with lock:
                buf.extend(rows); newdone.append({"日期": ds, "市場": market, "狀態": st})
            n += 1
            if n % 200 == 0:
                print(f"  {market} 做到 {ds}（{n} 天，{(time.time()-t0)/60:.0f} 分）", flush=True)
            time.sleep(gap)

    ts = [threading.Thread(target=worker, args=("上市", 3.0)), threading.Thread(target=worker, args=("上櫃", 1.5))]
    stop = threading.Event()

    def saver():
        while not stop.wait(600):
            save(lock, buf, newdone)
    sv = threading.Thread(target=saver, daemon=True); sv.start()
    [t.start() for t in ts]; [t.join() for t in ts]
    stop.set(); save(lock, buf, newdone)
    with open(p, encoding="utf-8") as f:
        done = {(r["日期"], r["市場"]) for r in csv.DictReader(f)}
    left = sum(1 for x in days for m in ("上市", "上櫃") if (x.strftime("%Y%m%d"), m) not in done)
    print(f"還剩 {left} 個（日期×市場）", flush=True)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"left={0 if a.recent else left}\n")


def save(lock, buf, newdone):
    with lock:
        rows, nd = buf[:], newdone[:]
        buf.clear(); newdone.clear()
    if not nd:
        return
    by = {}
    for r in rows:
        by.setdefault(r["日期"][:4], []).append(r)
    for y, part in by.items():
        path = f"{OUT}/m_{y}.csv.gz"
        old = []
        if os.path.exists(path):
            with gzip.open(path, "rt", encoding="utf-8") as f:
                old = list(csv.DictReader(f))
        keyset = {(r["日期"], r["代號"]) for r in part}
        allr = [r for r in old if (r["日期"], r["代號"]) not in keyset] + part
        allr.sort(key=lambda r: (r["日期"], r["代號"]))
        with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(allr)
    p = f"{OUT}/m_done.csv"
    old = []
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            old = list(csv.DictReader(f))
    k = {(r["日期"], r["市場"]) for r in nd}
    allr = [r for r in old if (r["日期"], r["市場"]) not in k] + nd
    allr.sort(key=lambda r: (r["日期"], r["市場"]))
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["日期", "市場", "狀態"]); w.writeheader(); w.writerows(allr)
    print(f"  存檔 {len(nd)} 個（日期×市場），{len(rows)} 列", flush=True)


if __name__ == "__main__":
    main()
