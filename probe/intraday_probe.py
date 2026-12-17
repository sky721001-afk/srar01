"""盤中即時資料源測試（只測不存，不改任何正式資料）。

用法：
  python probe/intraday_probe.py discover        # 每個來源打一次，看回什麼
  python probe/intraday_probe.py run --minutes 20 # 各來源同時跑全市場與自選股，記錄速度
"""
import argparse, csv, json, os, sys, time, threading, statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import requests

TW = timezone(timedelta(hours=8))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
OUT = os.environ.get("PROBE_OUT", "probe_out")
os.makedirs(OUT, exist_ok=True)


def now():
    return datetime.now(TW).strftime("%H:%M:%S.%f")[:-3]


def load_codes():
    """最後一個交易日有成交的個股，帶上市/上櫃。"""
    last, rows = None, []
    with open("data/price_2026.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["日期"] != last:
                last, rows = r["日期"], []
            rows.append((r["代號"], "tse" if r["市場"] == "上市" else "otc"))
    return rows


def load_cbs():
    with open("data/cb_summary.csv", encoding="utf-8-sig") as f:
        return [r["債券代號"] for r in csv.DictReader(f)]


S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept": "application/json,text/plain,*/*",
                  "Accept-Language": "zh-TW,zh;q=0.9"})


def get(url, referer=None, timeout=10):
    h = {"Referer": referer} if referer else {}
    t = time.time()
    try:
        r = S.get(url, headers=h, timeout=timeout)
        return r.status_code, time.time() - t, r.text
    except Exception as e:
        return -1, time.time() - t, repr(e)


# ---------- 各來源的網址 ----------
def mis_url(items):  # items: ["tse_2330", "otc_6488"]
    return ("https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch="
            + "|".join(i + ".tw" for i in items) + f"&json=1&delay=0&_={int(time.time()*1000)}")


def cnyes_url(syms, column=None):  # syms: ["TWS:2330:STOCK"]
    u = "https://ws.api.cnyes.com/ws/api/v1/quote/quotes/" + ",".join(syms)
    u += f"?column={column}" if column else "?"
    if os.environ.get("CNYES_BUST"):
        u += f"&_={time.time_ns()}"
    return u


def yahoo_url(syms):  # syms: ["2330.TW", "6488.TWO"]
    return ("https://tw.stock.yahoo.com/_td-stock/api/resource/StockServices.stockList;"
            "fields=avgPrice%2Corderbook;symbols=" + "%2C".join(syms))


def show(tag, res, n=500):
    code, sec, text = res
    print(f"[{now()}] {tag}: HTTP {code}  {sec*1000:.0f}ms  {len(text)}字")
    print("   ", text[:n].replace("\n", " "))
    sys.stdout.flush()


def discover():
    codes = load_codes()
    cbs = load_cbs()
    print(f"個股 {len(codes)} 檔，CB {len(cbs)} 檔，例 CB：{cbs[:5]}")
    mk = dict(codes)
    cb3 = cbs[:3]
    # MIS
    show("MIS 2檔", get(mis_url(["tse_2330", "otc_6488"]), "https://mis.twse.com.tw/stock/index.jsp"))
    show("MIS CB(otc)", get(mis_url([f"otc_{c}" for c in cb3]), "https://mis.twse.com.tw/stock/index.jsp"))
    show("MIS CB(tse)", get(mis_url([f"tse_{c}" for c in cb3]), "https://mis.twse.com.tw/stock/index.jsp"), 300)
    for n in (100, 200):
        time.sleep(2)
        items = [f"{m}_{c}" for c, m in codes[:n]]
        code, sec, text = get(mis_url(items), "https://mis.twse.com.tw/stock/index.jsp")
        try:
            k = len(json.loads(text).get("msgArray", []))
        except Exception:
            k = "解析失敗"
        print(f"[{now()}] MIS 批次{n}: HTTP {code} {sec*1000:.0f}ms 回 {k} 檔；網址長 {len(mis_url(items))}")
    # 鉅亨
    ref = "https://www.cnyes.com/"
    show("鉅亨 2檔", get(cnyes_url(["TWS:2330:STOCK", "TWS:6488:STOCK"]), ref), 1500)
    show("鉅亨 2檔 column", get(cnyes_url(["TWS:2330:STOCK", "TWS:6488:STOCK"], "K,E,KEY,M,AI"), ref), 800)
    for kind in ("BOND", "STOCK", "CB"):
        show(f"鉅亨 CB({kind})", get(cnyes_url([f"TWS:{c}:{kind}" for c in cb3]), ref), 400)
    for n in (100, 200):
        syms = [f"TWS:{c}:STOCK" for c, m in codes[:n]]
        code, sec, text = get(cnyes_url(syms, "K,E,KEY,M,AI"), ref)
        try:
            k = len(json.loads(text).get("data", []))
        except Exception:
            k = "解析失敗 " + text[:150]
        print(f"[{now()}] 鉅亨 批次{n}: HTTP {code} {sec*1000:.0f}ms 回 {k} 檔")
    # Yahoo
    yref = "https://tw.stock.yahoo.com/"
    show("Yahoo 2檔", get(yahoo_url(["2330.TW", "6488.TWO"]), yref), 1500)
    show("Yahoo CB", get(yahoo_url([f"{c}.TWO" for c in cb3]), yref), 600)
    for n in (100, 200):
        syms = [f"{c}.{'TW' if m == 'tse' else 'TWO'}" for c, m in codes[:n]]
        code, sec, text = get(yahoo_url(syms), yref)
        try:
            k = len(json.loads(text))
        except Exception:
            k = "解析失敗 " + text[:150]
        print(f"[{now()}] Yahoo 批次{n}: HTTP {code} {sec*1000:.0f}ms 回 {k} 檔")
    show("Yahoo 排行", get("https://tw.stock.yahoo.com/_td-stock/api/resource/StockServices.rank;"
                          "exchange=TAI;limit=100;offset=0;period=day;sortBy=-changePercent", yref), 600)
    show("Yahoo 分時", get("https://tw.quote.finance.yahoo.net/quote/q?type=tick&perd=1m&mkt=10&sym=2330", yref), 400)


# ---------- 持續測試 ----------
SAMPLE = ["2330", "2317", "2454", "2603", "3231", "6488", "8299", "5274", "3105", "6547"]
LOCK = threading.Lock()
LOGN, ERRN, LASTS = {}, {}, {}


def log(obj):
    obj["at"] = now()
    LOGN[obj["src"] + obj["stage"]] = LOGN.get(obj["src"] + obj["stage"], 0) + 1
    k = LOGN[obj["src"] + obj["stage"]]
    en = ERRN.setdefault(obj["src"] + obj["stage"], [0])
    if k <= 2 or (obj["errors"] and en[0] < 4) or k % 50 == 0:
        if obj["errors"]:
            en[0] += 1
        print("  EV", json.dumps(obj, ensure_ascii=False)); sys.stdout.flush()
    with LOCK:
        with open(f"{OUT}/events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def sample_row(src, code, price, qtime, vol, fetched):
    with LOCK:
        new = not os.path.exists(f"{OUT}/samples.csv")
        with open(f"{OUT}/samples.csv", "a", encoding="utf-8") as f:
            if new:
                f.write("抓取時間,來源,代號,價,成交時間,量\n")
            f.write(f"{fetched},{src},{code},{price},{qtime},{vol}\n")


def fnum(x):
    try:
        v = float(x)
        return v
    except Exception:
        return None


def ts_tw(sec):
    return datetime.fromtimestamp(sec, TW).strftime("%H:%M:%S")


class Source:
    """每個來源：parse(text) -> {code: (價, 成交時間秒, 量)}；None=被擋/格式錯。"""
    name = ""
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update(S.headers)

    def fetch(self, batch):
        t = time.time()
        try:
            r = self.s.get(self.url(batch), headers={"Referer": self.ref}, timeout=10)
            sec = time.time() - t
            if r.status_code != 200:
                return None, sec, f"HTTP {r.status_code}"
            d = self.parse(r.text)
            if d is None:
                return None, sec, "格式錯/空 " + r.text[:120].replace("\n", " ")
            return d, sec, ""
        except Exception as e:
            return None, time.time() - t, repr(e)[:120]


class MIS(Source):
    name = "MIS"
    ref = "https://mis.twse.com.tw/stock/index.jsp"
    def url(self, batch):
        return mis_url(batch)
    def parse(self, text):
        try:
            arr = json.loads(text).get("msgArray", [])
        except Exception:
            return None
        if not arr:
            return None
        out = {}
        for m in arr:
            c = m.get("c")
            if not c:
                continue
            p = fnum(m.get("z"))
            if p is None:  # 這一刻沒成交價，用最佳買價當參考
                b = (m.get("b") or "").split("_")[0]
                p = fnum(b)
            tl = fnum(m.get("tlong"))
            out[c] = (p, tl / 1000 if tl else None, fnum(m.get("v")))
        return out


class Cnyes(Source):
    name = "鉅亨"
    ref = "https://www.cnyes.com/"
    def url(self, batch):
        return cnyes_url([f"TWS:{b.split('_')[1]}:STOCK" for b in batch], "K,E,KEY,M,AI")
    def parse(self, text):
        try:
            j = json.loads(text)
        except Exception:
            return None
        if j.get("statusCode") != 200 or not j.get("data"):
            return None
        out = {}
        for m in j["data"]:
            c = str(m.get("200010") or m.get("0", "").split(":")[1])
            out[c] = (fnum(m.get("6")), fnum(m.get("200007")), fnum(m.get("200013") or m.get("800001")))
        return out


class Yahoo(Source):
    name = "Yahoo"
    ref = "https://tw.stock.yahoo.com/"
    def url(self, batch):
        return yahoo_url([f"{b.split('_')[1]}.{'TW' if b.startswith('tse') else 'TWO'}" for b in batch])
    def parse(self, text):
        try:
            arr = json.loads(text)
        except Exception:
            return None
        if not isinstance(arr, list) or not arr:
            return None
        out = {}
        for m in arr:
            c = (m.get("symbol") or m.get("systexId") or "").split(".")[0]
            p = fnum((m.get("price") or {}).get("raw"))
            t = m.get("regularMarketTime")
            try:
                tsec = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() if t else None
            except Exception:
                tsec = None
            out[c] = (p, tsec, fnum(m.get("volume")) if not isinstance(m.get("volume"), dict) else fnum(m["volume"].get("raw")))
        return out


def sweep(src, items, size, workers, gap):
    batches = [items[i:i + size] for i in range(0, len(items), size)]
    got, errs, lat = {}, [], []
    def one(b):
        d, sec, err = src.fetch(b)
        if gap:
            time.sleep(gap)
        return d, sec, err
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for d, sec, err in ex.map(one, batches):
            lat.append(sec)
            if d is None:
                errs.append(err)
            else:
                got.update(d)
    return got, errs, lat, time.time() - t0, len(batches)


def stage_loop(src, items, label, size, workers, gap, minutes, pause, sample=True):
    end = time.time() + minutes * 60
    n = 0
    durs, freshs, errn, errs1, gotn, lagk = [], [], 0, [], [], []
    while time.time() < end:
        t0 = time.time()
        got, errs, lat, dur, nb = sweep(src, items, size, workers, gap)
        n += 1
        fetched = time.time()
        priced = sum(1 for v in got.values() if v[0] is not None)
        # 新鮮度：近 60 秒內有成交的檔，報價時間落後抓取時間幾秒
        lags = [fetched - v[1] for v in got.values() if v[1] and 0 <= fetched - v[1] < 60]
        fresh = statistics.median(lags) if lags else None
        durs.append(dur); errn += len(errs); gotn.append(priced)
        if errs and len(errs1) < 3:
            errs1.append(errs[0][:100])
        if fresh is not None:
            freshs.append(fresh)
        for kc in ("2330", "2317", "2454"):
            if kc in got and got[kc][1]:
                lagk.append(fetched - got[kc][1])
        log({"src": src.name, "stage": label, "sweep": n, "sec": round(dur, 2), "batches": nb,
             "size": size, "workers": workers, "gap": gap, "symbols": len(items), "got": len(got),
             "priced": priced, "errors": len(errs), "err_sample": errs[:2],
             "req_ms_med": round(statistics.median(lat) * 1000) if lat else None,
             "fresh_lag_med": round(fresh, 1) if fresh is not None else None,
             "active60": len(lags)})
        if sample and fetched - LASTS.get(src.name, 0) >= 60:
            LASTS[src.name] = fetched
            fs = datetime.fromtimestamp(fetched, TW).strftime("%H:%M:%S")
            for c in SAMPLE:
                if c in got:
                    p, qt, v = got[c]
                    sample_row(src.name, c, p, ts_tw(qt) if qt else "", v, fs)
        if errs and len(errs) == nb:  # 整輪被擋，退避
            time.sleep(30)
        else:
            rest = pause - (time.time() - t0)
            if rest > 0:
                time.sleep(rest)
    msg = (f"[{now()}] {src.name} {label}: {n} 輪，每輪中位 {statistics.median(durs):.2f}s，"
           f"最快 {min(durs):.2f}s，錯誤 {errn} 次，新鮮度中位 "
           f"{statistics.median(freshs):.1f}s" if durs and freshs else
           f"[{now()}] {src.name} {label}: {n} 輪，錯誤 {errn} 次（無新鮮度資料）")
    if lagk:
        lagk.sort()
        msg += f"；台積鴻海聯發科成交落後 中位{statistics.median(lagk):.1f}s 九成內{lagk[int(len(lagk)*0.9)]:.1f}s 最大{lagk[-1]:.0f}s"
    msg += f"；每輪有價 {min(gotn) if gotn else 0}~{max(gotn) if gotn else 0} 檔；錯誤例 {errs1}"
    print(msg); sys.stdout.flush()
    return msg


def yahoo_batch_probe(items):
    y = Yahoo()
    for n in (60, 50, 40, 30, 20, 10):
        d, sec, err = y.fetch(items[:n])
        print(f"[{now()}] Yahoo 批次{n}: {'OK ' + str(len(d)) + '檔' if d else '失敗 ' + err} {sec*1000:.0f}ms")
        if d:
            return n
        time.sleep(1)
    return 10


def mis_batch_probe(items):
    m = MIS()
    best = 100
    for n in (120, 140, 160, 180):
        d, sec, err = m.fetch(items[:n])
        print(f"[{now()}] MIS 批次{n}: {'OK ' + str(len(d)) + '檔' if d else '失敗 ' + err} {sec*1000:.0f}ms")
        if d and len(d) >= n * 0.95:
            best = n
        else:
            break
        time.sleep(2)
    return best


def run(minutes, plan, start=""):
    if start:  # 等到指定的台灣時間才開始
        hh, mm = map(int, start.split(":"))
        target = datetime.now(TW).replace(hour=hh, minute=mm, second=0, microsecond=0)
        wait = (target - datetime.now(TW)).total_seconds()
        print(f"[{now()}] 等到 {start} 才開始（{max(wait,0):.0f} 秒）"); sys.stdout.flush()
        if wait > 0:
            time.sleep(wait)
    codes = load_codes()
    cbs = load_cbs()
    stocks = [f"{m}_{c}" for c, m in codes]
    cbitems = [f"otc_{c}" for c in cbs]
    watch = [f"{m}_{c}" for c, m in codes if c in SAMPLE] + stocks[:20]
    print(f"[{now()}] 個股 {len(stocks)}、CB {len(cbitems)}、自選 {len(watch)}")
    ysize = yahoo_batch_probe(stocks)
    msize = mis_batch_probe(stocks)
    seg = minutes / 4
    results = []
    def mis_plan():
        m = MIS()
        results.append(stage_loop(m, stocks, "全市場 一次一批 間隔1s", msize, 1, 1.0, seg, 0))
        results.append(stage_loop(m, cbitems, "CB全部 一次一批 間隔1s", msize, 1, 1.0, seg / 2, 3, sample=False))
        results.append(stage_loop(m, watch, "自選30檔 每秒", 30, 1, 0, seg / 2, 1))
        results.append(stage_loop(m, stocks, "全市場 一次一批 間隔0.5s", msize, 1, 0.5, seg / 2, 0))
        results.append(stage_loop(m, stocks, "全市場 一次一批 不間隔", msize, 1, 0, seg / 2, 0))
        results.append(stage_loop(m, stocks, "全市場 同時4批", msize, 4, 0, seg, 0))
    def cnyes_plan():
        c = Cnyes()
        results.append(stage_loop(c, stocks, "全市場 一次一批", 200, 1, 0, seg, 0))
        results.append(stage_loop(c, stocks, "全市場 同時4批", 200, 4, 0, seg, 0))
        results.append(stage_loop(c, stocks, "全市場 同時10批", 200, 10, 0, seg, 0))
        results.append(stage_loop(c, watch, "自選30檔 每秒", 30, 1, 0, seg, 1))
    def yahoo_plan():
        y = Yahoo()
        results.append(stage_loop(y, stocks, "全市場 同時4批", ysize, 4, 0, seg, 0))
        results.append(stage_loop(y, stocks, "全市場 同時10批", ysize, 10, 0, seg, 0))
        results.append(stage_loop(y, [f"otc_{c}" for c in cbs], "CB全部 同時4批", ysize, 4, 0, seg, 3, sample=False))
        results.append(stage_loop(y, watch, "自選30檔 每秒", 30, 1, 0, seg, 1))
    plans = {"mis": mis_plan, "cnyes": cnyes_plan, "yahoo": yahoo_plan}
    ths = [threading.Thread(target=plans[p]) for p in plan.split(",")]
    for t in ths: t.start()
    for t in ths: t.join()
    if os.path.exists(f"{OUT}/samples.csv"):
        print("\n===== 抽樣價格 =====")
        print(open(f"{OUT}/samples.csv", encoding="utf-8").read()[-60000:])
    print("\n===== 總結 =====")
    for r in results:
        print(r)


def cors():
    """網頁（github.io）能不能在瀏覽器直接抓這些來源：看 Access-Control-Allow-Origin。"""
    origin = "https://sky721001-afk.github.io"
    tests = {
        "MIS": mis_url(["tse_2330", "otc_6488", "otc_11011"]),
        "鉅亨": cnyes_url(["TWS:2330:STOCK", "TWS:6488:STOCK"], "K,E,KEY,M,AI"),
        "Yahoo": yahoo_url(["2330.TW", "11011.TWO"]),
    }
    for k, u in tests.items():
        for method in ("OPTIONS", "GET"):
            try:
                h = {"Origin": origin, "Access-Control-Request-Method": "GET"}
                r = S.request(method, u, headers=h, timeout=10)
                acao = {x: r.headers.get(x) for x in r.headers if x.lower().startswith("access-control")}
                print(f"[{now()}] {k} {method}: HTTP {r.status_code} {acao or '沒有 CORS 標頭'}")
            except Exception as e:
                print(f"[{now()}] {k} {method}: {e!r}"[:200])
    sys.stdout.flush()


def jump(minutes, codes_arg=""):
    """同一檔連續抓，看會不會拿到比上一次更舊的成交時間或更小的成交量（回跳）。"""
    codes = codes_arg.split(",") if codes_arg else SAMPLE
    mk = dict(load_codes())
    srcs = [Cnyes(), Yahoo(), MIS()]
    items = [f"{mk.get(c, 'tse')}_{c}" for c in codes]
    last = {s.name: {} for s in srcs}
    stats = {s.name: [0, 0, 0] for s in srcs}  # 次數、回跳、失敗
    end = time.time() + minutes * 60
    shown = {s.name: 0 for s in srcs}
    while time.time() < end:
        for s in srcs:
            d, sec, err = s.fetch(items)
            stats[s.name][0] += 1
            if d is None:
                stats[s.name][2] += 1
                continue
            for c, (p, t, v) in d.items():
                o = last[s.name].get(c)
                if o and t and o[1] and (t < o[1] or (t == o[1] and v is not None and o[2] is not None and v < o[2])):
                    stats[s.name][1] += 1
                    if shown[s.name] < 8:
                        shown[s.name] += 1
                        print(f"[{now()}] {s.name} {c} 回跳：上次 {o[0]} @{ts_tw(o[1])} 量{o[2]} → 這次 {p} @{ts_tw(t)} 量{v}")
                    continue
                last[s.name][c] = (p, t, v)
        time.sleep(1 if s.name != "MIS" else 2)
    for k, (n, b, f) in stats.items():
        print(f"[{now()}] {k}: 抓 {n} 次，回跳 {b} 筆，失敗 {f} 次")


def rawdump(minutes, codes_arg=""):
    """鉅亨原始欄位逐秒印出，查成交量來回跳。"""
    code = (codes_arg or "2471").split(",")[0]
    end = time.time() + minutes * 60
    i = 0
    prev = None
    while time.time() < end:
        for col in ("K,E,KEY,M,AI", None):
            code_, sec, text = get(cnyes_url([f"TWS:{code}:STOCK"], col), "https://www.cnyes.com/")
            try:
                d = json.loads(text)["data"][0]
            except Exception:
                print(f"[{now()}] 失敗 {text[:120]}"); continue
            keep = {k: d.get(k) for k in ("6", "200007", "200013", "800001", "800002", "200067", "13", "12")}
            if i < 6:
                nums = {k: v for k, v in d.items() if isinstance(v, (int, float)) or (isinstance(v, str) and v.replace('.', '', 1).isdigit())}
                print(f"[{now()}] col={col} 全部數字欄位 {json.dumps(nums, ensure_ascii=False)[:1500]}")
            print(f"[{now()}] col={col} {sec*1000:.0f}ms {json.dumps(keep, ensure_ascii=False)}")
        i += 1
        time.sleep(1)


def ypace(minutes):
    """只測 Yahoo：找出不被限流的全市場速度，同時每 5 秒抓全部 CB。"""
    codes = load_codes(); cbs = load_cbs()
    stocks = [f"{m}_{c}" for c, m in codes]
    seg = minutes / 4
    res = []
    def full():
        y = Yahoo()
        res.append(stage_loop(y, stocks, "全市場 一次一批", 60, 1, 0, seg, 0))
        res.append(stage_loop(y, stocks, "全市場 同時2批", 60, 2, 0, seg, 0))
        res.append(stage_loop(y, stocks, "全市場 一次一批 每8秒一輪", 60, 1, 0, seg, 8))
        res.append(stage_loop(y, stocks, "全市場 同時3批", 60, 3, 0, seg, 0))
    def cb():
        y = Yahoo(); y.name = "YahooCB"
        res.append(stage_loop(y, [f"otc_{c}" for c in cbs], "CB全部 每5秒", 60, 1, 0, minutes, 5, sample=False))
    ths = [threading.Thread(target=full), threading.Thread(target=cb)]
    for t in ths: t.start()
    for t in ths: t.join()
    print("\n===== 總結 =====")
    for r in res:
        print(r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["discover", "run", "cors", "jump", "raw", "ypace"])
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--plan", default="mis,cnyes,yahoo")
    ap.add_argument("--start", default="")
    ap.add_argument("--codes", default="")
    ap.add_argument("--bust", action="store_true")
    a = ap.parse_args()
    if a.mode == "discover":
        discover()
    elif a.mode == "cors":
        cors()
    elif a.mode == "ypace":
        ypace(a.minutes)
    elif a.mode == "raw":
        rawdump(a.minutes, a.codes)
    elif a.mode == "jump":
        jump(a.minutes, a.codes)
    else:
        run(a.minutes, a.plan, a.start)
