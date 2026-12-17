"""美股資料來源測試（只印結果，不寫 data）。"""
import io, json, sys, time
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9"}

def t(name, fn):
    s = time.time()
    try:
        r = fn()
        print(f"== {name}: OK {time.time()-s:.1f}s :: {r}", flush=True)
    except Exception as e:
        print(f"== {name}: FAIL {time.time()-s:.1f}s :: {type(e).__name__} {e}", flush=True)

def nasdaq_screener():
    r = requests.get("https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true", headers=UA, timeout=60)
    r.raise_for_status()
    rows = r.json()["data"]["rows"]
    inds = {}
    secs = set()
    for x in rows:
        inds[x.get("industry") or ""] = inds.get(x.get("industry") or "", 0) + 1
        secs.add(x.get("sector"))
    print("fields:", list(rows[0].keys()))
    for x in rows[:3]: print(x)
    for k in ("AAPL", "BE", "NVDA", "VRT"):
        print([x for x in rows if x["symbol"] == k])
    print("industries:", len(inds), "sectors:", len(secs))
    print(sorted(inds.items(), key=lambda kv: -kv[1])[:40])
    print("blank industry:", inds.get("", 0))
    return f"rows={len(rows)}"

def nasdaqtrader():
    r = requests.get("https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt", headers=UA, timeout=60)
    r.raise_for_status()
    lines = r.text.splitlines()
    print(lines[0]); print(lines[1]); print(lines[-1])
    return f"lines={len(lines)}"

def yahoo_chart():
    r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=2y&interval=1d", headers=UA, timeout=30)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    return f"bars={len(res['timestamp'])} last_close={res['indicators']['quote'][0]['close'][-1]}"

def yf_batch():
    import yfinance as yf
    r = requests.get("https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true", headers=UA, timeout=60)
    syms = [x["symbol"] for x in r.json()["data"]["rows"] if "^" not in x["symbol"] and "/" not in x["symbol"]][:400]
    s = time.time()
    df = yf.download(syms, period="2y", interval="1d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
    ok = sum(1 for k in syms if k in df.columns.get_level_values(0) and df[k]["Close"].notna().sum() > 100)
    return f"400 tickers in {time.time()-s:.1f}s, ok={ok}, shape={df.shape}, last={df.index[-1]}"

def stooq():
    r = requests.get("https://stooq.com/q/d/l/?s=aapl.us&i=d", headers=UA, timeout=30)
    return f"status={r.status_code} head={r.text[:200]!r}"

def nasdaq_hist():
    r = requests.get("https://api.nasdaq.com/api/quote/AAPL/historical?assetclass=stocks&fromdate=2024-12-01&limit=600&todate=2026-12-17", headers=UA, timeout=30)
    d = r.json()["data"]
    return f"total={d.get('totalRecords')} first={d['tradesTable']['rows'][0]}"

for name, fn in [("nasdaq_screener", nasdaq_screener), ("nasdaqtrader", nasdaqtrader), ("yahoo_chart", yahoo_chart),
                 ("stooq", stooq), ("nasdaq_hist", nasdaq_hist), ("yf_batch", yf_batch)]:
    t(name, fn)
