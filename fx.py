"""抓美元兌新台幣（USD/TWD）每日 開、高、低、收，存成 data/fx_usdtwd.csv：日期、開、高、低、收。
用途：創新高清單頁的「今日K」台幣卡、大盤圖的「台幣」按鈕。
資料來源：鉅亨網行情圖資料（FX:USDTWD:FOREX，台北外匯市場 09:00–16:00，收盤價和期交所公告的美元／新台幣參考匯率一致）。
數字變大 = 美元變貴 = 台幣貶值；數字變小 = 台幣升值。
日期格式和 price_YYYY.csv 一致（2026/12/16）。
用法：
  python fx.py          抓最近約 400 天，和舊檔合併（同一天以新抓的為準）
  python fx.py --test   只印出最近 5 天，不寫檔
"""
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

OUT = "data/fx_usdtwd.csv"
URL = "https://ws.api.cnyes.com/ws/api/v1/charting/history?symbol=FX:USDTWD:FOREX&resolution=D&quote=1&from={a}&to={b}"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TW = timezone(timedelta(hours=8))
TEST = "--test" in sys.argv


def fetch(days=400):
    now = int(time.time())
    url = URL.format(a=now + 86400, b=now - days * 86400)   # 鉅亨的 from 是新、to 是舊
    last = None
    for i in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            r.raise_for_status()
            d = r.json()["data"]
            if d.get("s") != "ok" or not d.get("t"):
                raise ValueError("沒有資料")
            rows = []
            for t, o, h, l, c in zip(d["t"], d["o"], d["h"], d["l"], d["c"]):
                if None in (o, h, l, c):
                    continue
                rows.append([datetime.fromtimestamp(t, TW).strftime("%Y/%m/%d"), o, h, l, c])
            q = d.get("quote") or {}
            return pd.DataFrame(rows, columns=["日期", "開", "高", "低", "收"]).sort_values("日期"), q
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"台幣匯率抓不到：{last}")


def main():
    df, q = fetch()
    print(f"抓到 {len(df)} 天，{df['日期'].iloc[0]} ~ {df['日期'].iloc[-1]}")
    print(df.tail(5).to_string(index=False))
    if TEST:
        print("即時報價欄位：", {k: q.get(k) for k in ("6", "11", "12", "13", "21", "56", "isTrading")})
        return
    if os.path.exists(OUT):
        old = pd.read_csv(OUT, encoding="utf-8-sig")
        df = pd.concat([old[~old["日期"].isin(df["日期"])], df]).sort_values("日期")
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"寫入 {OUT}：{len(df)} 天")


if __name__ == "__main__":
    main()
