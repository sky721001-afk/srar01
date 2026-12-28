"""一次性：抓美股題材龍頭（2014 起）＋加權/櫃買指數（2013 起）日K，給回測用。
資料來源 Yahoo Finance（yfinance，免費）。輸出 data/us/us_leader_hist.csv
長格式：date,ticker,open,high,low,close,adj_close,volume（open/high/low/close 為未還原，adj_close 為還原收盤）
"""
import sys, time
import pandas as pd
import yfinance as yf

US = ["NVDA","AMD","AVGO","AAPL","AMZN","DELL","AMAT","ASML","TSLA","BE",
      "CSCO","SMCI","WDC","STX","CBRS","LLY","NVO","GEV","ETN","VRT",
      "MU","ANET","CLS","COHR","LITE","TSM","ASX","UMC","ORCL","MRVL"]
IDX = ["^TWII", "^TWOII"]
OUT = "data/us/us_leader_hist.csv"

def fetch(t, start):
    for k in range(3):
        try:
            d = yf.download(t, start=start, interval="1d", auto_adjust=False,
                            actions=False, threads=False, progress=False)
            if d is not None and len(d):
                if isinstance(d.columns, pd.MultiIndex):
                    d.columns = d.columns.get_level_values(0)
                return d
        except Exception as e:
            print(f"  {t} 第{k+1}次失敗：{type(e).__name__}")
        time.sleep(5 * (k + 1))
    return None

rows, missing = [], []
for t, start in [(x, "2014-01-01") for x in US] + [(x, "2013-01-01") for x in IDX]:
    d = fetch(t, start)
    if d is None or not len(d):
        print(f"{t}: 沒有資料"); missing.append(t); continue
    d = d.dropna(subset=["Close"])
    o = pd.DataFrame({
        "date": d.index.strftime("%Y-%m-%d"), "ticker": t,
        "open": d["Open"].round(4).values, "high": d["High"].round(4).values,
        "low": d["Low"].round(4).values, "close": d["Close"].round(4).values,
        "adj_close": d.get("Adj Close", d["Close"]).round(4).values,
        "volume": d["Volume"].fillna(0).astype("int64").values})
    print(f"{t}: {len(o)} 筆 {o.date.iloc[0]} ~ {o.date.iloc[-1]}")
    rows.append(o)
    time.sleep(1)

if not rows:
    sys.exit("全部抓不到")
df = pd.concat(rows, ignore_index=True)
df.to_csv(OUT, index=False)
print(f"寫入 {OUT}：{len(df)} 筆，{df.ticker.nunique()} 檔")
if missing:
    print("Yahoo 沒回的代號：", " ".join(missing))
