"""美股資料來源測試 3：最後一天缺資料的原因（只印結果）。"""
import time, requests, pandas as pd, yfinance as yf
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
syms = ["AAPL", "MSFT", "BE", "VRT", "NVDA", "A", "AA", "ZTS", "XOM", "LSCC", "RLAY", "CHT", "TSM", "KO", "JPM", "ZION", "MMM", "GE"]
df = yf.download(syms, period="5d", interval="1d", group_by="ticker", auto_adjust=True, threads=True, progress=False)
print("download index:", list(df.index))
for s in syms:
    print(s, "close:", df[s]["Close"].round(2).tolist())
for s in ["AAPL", "XOM", "ZTS"]:
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=5d&interval=1d", headers=UA, timeout=30).json()["chart"]["result"][0]
    print(s, "ts:", [pd.Timestamp(t, unit="s", tz="America/New_York").strftime("%m-%d %H:%M") for t in r["timestamp"]],
          "close:", r["indicators"]["quote"][0]["close"], "meta:", r["meta"].get("regularMarketTime"), r["meta"].get("regularMarketPrice"))
    h = yf.Ticker(s).history(period="5d")
    print(s, "history:", [(str(i)[:16], round(c, 2)) for i, c in h["Close"].items()])
