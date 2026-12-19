"""只讀探測（第4次）：抽查歷史新高——證交所年資料、櫃買上櫃首月前有沒有資料。不寫任何檔案。"""
import time, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def show(name, url, n=700):
    try:
        r = requests.get(url, headers=H, timeout=60)
        print(f"{name}: HTTP {r.status_code} 內容={r.text[:n]!r}", flush=True)
    except Exception as e:
        print(f"{name}: 失敗 {e}", flush=True)
    time.sleep(4)
for c in ("4576", "2254", "7765", "2395"):
    show(f"FMNPTK {c}", f"https://www.twse.com.tw/rwd/zh/afterTrading/FMNPTK?stockNo={c}&response=json", 2500)
T = "https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStock?code={c}&date={d}&response=json"
for c, d in (("4198", "2014/11/01"), ("4198", "2014/12/01"), ("3147", "2018/04/01"), ("3147", "2018/05/01"), ("6590", "2018/11/01"), ("8272", "2024/09/01")):
    show(f"櫃買 {c} {d}", T.format(c=c, d=d.replace("/", "%2F")), 400)
