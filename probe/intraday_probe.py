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
    return u + (f"?column={column}" if column else "")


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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["discover", "run"])
    ap.add_argument("--minutes", type=float, default=20)
    a = ap.parse_args()
    if a.mode == "discover":
        discover()
