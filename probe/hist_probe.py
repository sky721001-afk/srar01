"""只讀探測（第3次）：FMNPTK 實際格式；櫃買有沒有一次給一年的個股月/年資料。不寫任何檔案。"""
import time, requests, json
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def show(name, url, n=1500):
    try:
        t = time.time(); r = requests.get(url, headers=H, timeout=60)
        print(f"{name}: HTTP {r.status_code} {time.time()-t:.1f}s 長度 {len(r.text)} 內容={r.text[:n]!r}", flush=True)
    except Exception as e:
        print(f"{name}: 失敗 {e}", flush=True)
    time.sleep(4)
show("FMNPTK 2412", "https://www.twse.com.tw/rwd/zh/afterTrading/FMNPTK?stockNo=2412&response=json", 3000)
for u in ["https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStockMonthly?code=6199&date=2005%2F01%2F01&response=json",
          "https://www.tpex.org.tw/www/zh-tw/statistics/stkMonthly?code=6199&date=2005%2F01%2F01&response=json",
          "https://www.tpex.org.tw/www/zh-tw/afterTrading/monthlyTrading?code=6199&date=2005%2F01%2F01&response=json",
          "https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStockYearly?code=6199&response=json",
          "https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStock?code=6199&date=2005%2F01%2F01&response=json"]:
    show(u.split("/")[-1][:40], u, 800)
