"""只讀探測：舊的每日收盤從哪一年開始有（證交所、櫃買）。不寫任何檔案。"""
import json, time, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def show(name, url):
    try:
        r = requests.get(url, headers=H, timeout=60)
        t = r.text
        try:
            j = r.json()
            keys = list(j.keys())[:12] if isinstance(j, dict) else type(j).__name__
            stat = j.get("stat") if isinstance(j, dict) else None
            n = 0
            def walk(o):
                nonlocal n
                if isinstance(o, dict):
                    if isinstance(o.get("data"), list): n = max(n, len(o["data"]))
                    for v in o.values(): walk(v)
                elif isinstance(o, list):
                    for v in o: walk(v)
            walk(j)
            print(f"{name}: HTTP {r.status_code} stat={stat} keys={keys} 最大表列數={n} 開頭={t[:300]!r}", flush=True)
        except Exception:
            print(f"{name}: HTTP {r.status_code} 非JSON 長度 {len(t)} 開頭={t[:300]!r}", flush=True)
    except Exception as e:
        print(f"{name}: 失敗 {e}", flush=True)
    time.sleep(4)
TW = "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={}&type=ALLBUT0999&response=json"
for d in ("20040211", "20040210", "20000104", "19990105"):
    show(f"證交所 MI_INDEX {d}", TW.format(d))
show("證交所 MI_INDEX ALL 20000104", "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date=20000104&type=ALL&response=json")
TP = "https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={}&type=EW&id=&response=json&order=0&sort=asc"
for d in ("2007/01/02", "2006/12/29", "2000/01/04", "1995/01/05"):
    show(f"櫃買 otc {d}", TP.format(d.replace("/", "%2F")))
show("櫃買 舊版 95/12/29", "https://www.tpex.org.tw/web/stock/aftertrading/otc_quotes_no1430/stk_wn1430_result.php?l=zh-tw&d=95/12/29&se=EW")
show("證交所 FMNPTK 2002", "https://www.twse.com.tw/rwd/zh/afterTrading/FMNPTK?stockNo=2002&response=json")
show("證交所 FMNPTK 2330", "https://www.twse.com.tw/rwd/zh/afterTrading/FMNPTK?stockNo=2330&response=json")
show("證交所 STOCK_DAY 2002 199901", "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?date=19990101&stockNo=2002&response=json")
show("櫃買 個股年成交 5347", "https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStockYearly?code=5347&response=json")
