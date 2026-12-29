"""上市櫃公司全名 → data/pp/co_full.csv（代號,簡稱,全名）。私募追蹤用來認出應募人裡的集團公司。
來源：證交所 OpenAPI t187ap03_L（上市）、櫃買 OpenAPI mopsfe_t187ap03_O（上櫃）。"""
import csv, requests
H = {"User-Agent": "Mozilla/5.0"}
SRC = [("https://openapi.twse.com.tw/v1/opendata/t187ap03_L", "上市"),
       ("https://www.tpex.org.tw/openapi/v1/mopsfe_t187ap03_O", "上櫃")]
rows = []
for url, mk in SRC:
    try:
        d = requests.get(url, headers=H, timeout=60).json()
    except Exception as e:
        print(mk, "失敗", e); continue
    for x in d:
        c = (x.get("公司代號") or x.get("SecuritiesCompanyCode") or "").strip()
        full = (x.get("公司名稱") or x.get("CompanyName") or "").strip()
        short = (x.get("公司簡稱") or x.get("CompanyAbbreviation") or "").strip()
        if c and full:
            rows.append((c, short, full, mk))
    print(mk, len(d), "筆；欄位", list(d[0])[:8] if d else [])
if len(rows) > 1000:
    with open("data/pp/co_full.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["代號", "簡稱", "全名", "市場"]); w.writerows(rows)
print("寫入", len(rows))
