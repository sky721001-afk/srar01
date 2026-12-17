"""美股資料來源測試 2（只印結果，不寫 data）：全市場股價批次下載速度、Yahoo 細產業。"""
import json, re, sys, time
import requests, pandas as pd

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "application/json, text/plain, */*"}
rows = requests.get("https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true", headers=UA, timeout=60).json()["data"]["rows"]
bad = re.compile(r"(Acquisition|Preferred|Depositary Shares|Warrant|Rights?\b|Units?\b|Notes due|% )", re.I)
uni = []
for x in rows:
    s = x["symbol"].strip()
    if any(c in s for c in "^.$") or x.get("industry") == "Blank Checks" or bad.search(x["name"]):
        continue
    uni.append(s.replace("/", "-"))
print("universe after basic filter:", len(uni), flush=True)

import yfinance as yf
t0 = time.time(); ok = 0; fail = []
for i in range(0, len(uni), 250):
    ch = uni[i:i+250]
    df = yf.download(ch, period="2y", interval="1d", group_by="ticker", auto_adjust=False, threads=False, progress=False)
    lv = set(df.columns.get_level_values(0)) if len(df) else set()
    for k in ch:
        if k in lv and df[k]["Close"].notna().sum() > 5: ok += 1
        else: fail.append(k)
    print(f"chunk {i}: {time.time()-t0:.0f}s ok={ok}", flush=True)
print("FULL download:", f"{time.time()-t0:.0f}s ok={ok} fail={len(fail)} sample_fail={fail[:30]}", flush=True)

t0 = time.time(); got = {}; miss = 0
for k in uni[:300]:
    try:
        inf = yf.Ticker(k).info
        got[k] = (inf.get("sector"), inf.get("industry"))
        if not inf.get("industry"): miss += 1
    except Exception as e:
        miss += 1
print("INFO 300:", f"{time.time()-t0:.0f}s miss={miss}", flush=True)
inds = {}
for v in got.values(): inds[v[1]] = inds.get(v[1], 0) + 1
print(sorted(inds.items(), key=lambda kv: -(kv[1]))[:60])
for k in ("BE", "VRT", "NVDA", "AAPL", "AMAT", "SMCI", "ANET", "CLS", "TSM"):
    try: inf = yf.Ticker(k).info; print(k, inf.get("sector"), "|", inf.get("industry"))
    except Exception as e: print(k, e)
