import urllib.request
import time
import random 
import os
import csv
from datetime import datetime
from bs4 import BeautifulSoup

# 1. 設定目標年月 (今天是 2026/12/10，自動抓上個月 2026/11，即民國 115 年 11 月)
now = datetime.now()
target_year = now.year if now.month > 1 else now.year - 1
target_month = now.month - 1 if now.month > 1 else 12
roc_year = target_year - 1911
ym_str = f"{target_year}/{target_month:02d}"

print(f"開始抓取 {ym_str} (民國 {roc_year} 年 {target_month} 月) 董事長買賣超...")

# 2. 自動從證交所與櫃買中心取得最新全市場股票代號與名稱
def get_all_stocks():
    stocks = {}
    base_isin = "https://" + "https://twse.com.tw/isin/C_public.jsp?strMode="
    urls = [base_isin + "2", base_isin + "4"] # 2=上市, 4=上櫃
    for url in urls:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        html = urllib.request.urlopen(req, timeout=15).read().decode('cp950', errors='ignore')
        soup = BeautifulSoup(html, 'html.parser')
        for tr in soup.find_all('tr'):
            tds = tr.find_all('td')
            if len(tds) >= 6 and tds[5].text.strip() == 'ESVUFR': # 普通股
                code_name = tds[0].text.strip().split('\u3000')
                if len(code_name) == 2 and len(code_name[0]) == 4:
                    stocks[code_name[0]] = code_name[1]
    return stocks

# 3. 查詢單一股票 MOPS 內部人異動 (移植你的 VBA 邏輯)
def fetch_stock_chairman(stock_id):
    base_mops = "https://" + "https://twse.com.tw/mops/web/ajax_query6_1"
    url = (
        f"{base_mops}?step=1&firstin=1&off=1&keyword4=&code1=&TYPEK2=&checkbtn="
        f"&queryName=co_id&inpuType=co_id&TYPEK=all&isnew=false"
        f"&co_id={stock_id}&year={roc_year}&month={target_month}"
    )
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            html = urllib.request.urlopen(req, timeout=10).read().decode('utf-8', errors='ignore')
            soup = BeautifulSoup(html, 'html.parser')
            
            net_buy_shares = 0
            last_title = ""
            
            for tr in soup.find_all('tr'):
                tds = tr.find_all('td')
                if len(tds) >= 6:
                    name = tds[0].text.strip()
                    title = tds[1].text.strip().replace('\u3000', '')
                    if not name:
                        continue
                    # 移植「子女修正」：職稱空白繼承上一列並標記★家人
                    if title == "" and last_title != "":
                        title = last_title + "★家人"
                    else:
                        last_title = title
                        
                    # 篩選「董事長」(含董事長★家人)
                    if "董事長" in title:
                        inc_str = tds[3].text.strip().replace(',', '')
                        dec_str = tds[4].text.strip().replace(',', '')
                        inc = sum(float(x) for x in inc_str.split('\n') if x.strip().replace('.','').isdigit())
                        dec = sum(float(x) for x in dec_str.split('\n') if x.strip().replace('.','').isdigit())
                        net_buy_shares += (inc - dec)
                        
            return round(net_buy_shares / 1000.0, 3) # 換算為張數
        except Exception:
            time.sleep(2)
    return 0

# 主程式執行
stocks = get_all_stocks()
print(f"共取得 {len(stocks)} 檔上市櫃股票")

results = {}
for idx, (code, name) in enumerate(sorted(stocks.items()), 1):
    results[code] = fetch_stock_chairman(code)
    if idx % 100 == 0:
        print(f"進度: {idx}/{len(stocks)}")
    time.sleep(random.uniform(1.0, 2.0)) # 防封鎖間隔

# 4. 寫入或更新 data/chairman_net_buy/all.csv
os.makedirs("data/chairman_net_buy", exist_ok=True)
csv_path = "data/chairman_net_buy/all.csv"

existing_data = {}
headers = ["代號", "名稱"]

if os.path.exists(csv_path):
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        rows = list(reader)
        if rows:
            headers = rows[0]
            for r in rows[1:]:
                if len(r) >= 2:
                    existing_data[r[0]] = r

if ym_str not in headers:
    headers.append(ym_str)
col_idx = headers.index(ym_str)

all_codes = sorted(set(list(existing_data.keys()) + list(stocks.keys())))
output_rows = [headers]

for code in all_codes:
    name = stocks.get(code, existing_data.get(code, ["", ""])[1])
    row = existing_data.get(code, [code, name])
    while len(row) < len(headers):
        row.append("0")
    row[1] = name
    row[col_idx] = str(results.get(code, 0))
    output_rows.append(row)

with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerows(output_rows)

print(f"完成！已成功將 {ym_str} 數據寫入 {csv_path}")
