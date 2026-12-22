"""CB 盤中報價轉接（免費備援）。
盤中每隔 GAP 秒向 Yahoo 抓全部 CB 報價，有變動的寫到雲端即時資料庫 /live/cb/{代號}，
心跳寫 /live/hb/cb。沒設 FIREBASE_SECRET 時只抓不寫（試跑用，會印出樣本）。
"""
import argparse, csv, json, os, sys, time
from datetime import datetime, timezone, timedelta
import requests

TPE = timezone(timedelta(hours=8))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept": "application/json,text/plain,*/*",
                  "Accept-Language": "zh-TW,zh;q=0.9", "Referer": "https://tw.stock.yahoo.com/"})
DB = os.environ.get("FIREBASE_URL", "").rstrip("/")
SECRET = os.environ.get("FIREBASE_SECRET", "")


def now():
    return datetime.now(TPE)


def load_cbs():
    with open("data/cb_summary.csv", encoding="utf-8-sig") as f:
        return [r["債券代號"].strip() for r in csv.DictReader(f) if r["債券代號"].strip()]


def yahoo(codes):
    u = ("https://tw.stock.yahoo.com/_td-stock/api/resource/StockServices.stockList;"
         "fields=avgPrice%2Corderbook;symbols=" + "%2C".join(f"{c}.TWO" for c in codes))
    r = S.get(u, timeout=10)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    return r.json()


def raw(x):
    if isinstance(x, dict):
        x = x.get("raw")
    if isinstance(x, str):
        x = x.replace("%", "").replace(",", "").strip()
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse(m):
    c = (m.get("symbol") or m.get("systexId") or "").split(".")[0]
    p = raw(m.get("price"))
    y = raw(m.get("previousClose")) or raw(m.get("regularMarketPreviousClose"))
    pc = raw(m.get("changePercent"))
    if pc is None and p is not None and y:
        pc = (p - y) / y * 100
    t = m.get("regularMarketTime")
    try:
        t = int(datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()) if t else None
    except Exception:
        t = None
    v = raw(m.get("volume"))
    v = round(v / 1000) if v is not None else None      # Yahoo 給股數，轉成張
    return c, {"p": p, "c": round(pc, 4) if pc is not None else None, "v": v, "t": t}


def post(body):
    r = requests.patch(f"{DB}/live.json?auth={SECRET}", data=json.dumps(body), timeout=10)
    if r.status_code != 200:
        raise RuntimeError(f"寫入失敗 HTTP {r.status_code}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gap", type=float, default=30)
    ap.add_argument("--end", default="13:35")
    ap.add_argument("--minutes", type=float, default=300)
    a = ap.parse_args()
    cbs = load_cbs()
    write = bool(DB and SECRET)
    print(f"[{now():%H:%M:%S}] CB {len(cbs)} 檔，每 {a.gap:.0f} 秒一輪，{'寫入雲端' if write else '只抓不寫（試跑）'}", flush=True)
    eh, em = map(int, a.end.split(":"))
    stop = time.time() + a.minutes * 60
    sent, first = {}, True
    # 12/22 使用者：會被擋就慢慢放慢。有錯誤就往下一階放慢，連續 10 輪沒錯再快回一階
    steps = sorted({a.gap, 30, 40, 60, 90, 120}); lv = steps.index(a.gap); ok = 0
    while time.time() < stop and (now().hour, now().minute) <= (eh, em):
        t0 = time.time()
        got, errs = {}, 0
        for i in range(0, len(cbs), 60):
            try:
                for m in yahoo(cbs[i:i + 60]):
                    c, d = parse(m)
                    if c and d["p"] is not None:
                        got[c] = d
            except Exception as e:
                errs += 1
                print(f"  一批失敗：{e}", flush=True)
            time.sleep(0.5)
        if first and got:
            k = next(iter(got))
            print("  樣本：", k, got[k], flush=True)
            first = False
        last = max((d["t"] or 0) for d in got.values()) if got else 0
        lag = time.time() - last if last else None
        body = {f"cb/{c}": d for c, d in got.items() if sent.get(c) != d}
        if write:
            body.update({"hb/cb": {".sv": "timestamp"}, "hb/cbRows": len(got), "hb/cbLast": last})
            try:
                post(body)
                sent.update({c: got[c] for c in got})
            except Exception as e:
                errs += 1
                sent.clear()
                print(f"  {e}", flush=True)
        else:
            sent.update(got)
        print(f"[{now():%H:%M:%S}] 抓到 {len(got)} 檔，變動 {len(body)}，錯誤 {errs}，"
              f"最新成交 {datetime.fromtimestamp(last, TPE):%H:%M:%S}" + (f"（落後 {lag:.0f} 秒）" if lag else "") if last
              else f"[{now():%H:%M:%S}] 抓到 0 檔，錯誤 {errs}", flush=True)
        if errs:
            ok = 0
            if lv < len(steps) - 1:
                lv += 1; print(f"  有錯誤，放慢成 {steps[lv]:.0f} 秒一輪", flush=True)
        else:
            ok += 1
            if ok >= 10 and steps[lv] > a.gap:
                lv -= 1; ok = 0; print(f"  連續 10 輪正常，加快成 {steps[lv]:.0f} 秒一輪", flush=True)
        time.sleep(max(1, steps[lv] - (time.time() - t0)))


if __name__ == "__main__":
    main()
