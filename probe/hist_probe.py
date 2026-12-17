"""只讀探測（第2次）：櫃買 2007 年以前、個股歷史有沒有官方來源；證交所個股年成交。不寫任何檔案。"""
import time, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def show(name, url):
    try:
        r = requests.get(url, headers=H, timeout=60)
        print(f"{name}: HTTP {r.status_code} 長度 {len(r.text)} 開頭={r.text[:500]!r}", flush=True)
    except Exception as e:
        print(f"{name}: 失敗 {e}", flush=True)
    time.sleep(4)
TP = "https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={}&type=EW&id=&response=json&order=0&sort=asc"
for d in ("2007/01/02", "2007/01/03", "2007/04/02"):
    show(f"櫃買 otc {d}", TP.format(d.replace("/", "%2F")))
for d in ("2001/06/01", "2006/06/01", "2007/06/01"):
    show(f"櫃買 個股日成交 5483 {d}", f"https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStock?code=5483&date={d.replace('/', '%2F')}&response=json")
show("櫃買 個股月成交 5483", "https://www.tpex.org.tw/www/zh-tw/statistics/stkMonthly?code=5483&response=json")
show("證交所 FMNPTK 2498", "https://www.twse.com.tw/rwd/zh/afterTrading/FMNPTK?stockNo=2498&response=json")
show("證交所 FMNPTK 5483(上櫃)", "https://www.twse.com.tw/rwd/zh/afterTrading/FMNPTK?stockNo=5483&response=json")
