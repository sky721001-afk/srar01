"""上市櫃公司全名 → data/pp/co_full.csv（代號,簡稱,全名,市場）。私募追蹤用來認出應募人裡的集團公司。
來源：公開資訊觀測站 opendata t187ap03_L / t187ap03_O（CSV），失敗再試證交所、櫃買 OpenAPI。抓不到的市場保留舊資料。"""
import csv, io, os, time, requests
H = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
SRC = {"上市": ["https://mopsfin.twse.com.tw/opendata/t187ap03_L.csv", "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"],
       "上櫃": ["https://mopsfin.twse.com.tw/opendata/t187ap03_O.csv", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O",
               "https://openapi.tpex.org.tw/v1/mopsfin_t187ap03_O", "https://www.tpex.org.tw/openapi/v1/mopsfe_t187ap03_O"]}
OUT = "data/pp/co_full.csv"


def get(url):
    for k in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60); r.raise_for_status()
            if url.endswith(".csv"):
                return list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig", "replace"))))
            return r.json()
        except Exception as e:
            print("  ", url, k, e); time.sleep(5)
    return None


old = {}
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT, encoding="utf-8-sig")):
        old.setdefault(r["市場"], []).append((r["代號"], r["簡稱"], r["全名"], r["市場"]))
rows = []
for mk, urls in SRC.items():
    got = []
    for u in urls:
        d = get(u) or []
        for x in d:
            c = (x.get("公司代號") or x.get("SecuritiesCompanyCode") or "").strip()
            full = (x.get("公司名稱") or x.get("CompanyName") or "").strip()
            short = (x.get("公司簡稱") or x.get("CompanyAbbreviation") or "").strip()
            if c and full: got.append((c, short, full, mk))
        if len(got) > 300:
            print(mk, len(got), "筆", u); break
        got = []
    rows += got or old.get(mk, [])
    if not got: print(mk, "抓不到，沿用舊的", len(old.get(mk, [])))
if len(rows) > 1000:
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["代號", "簡稱", "全名", "市場"]); w.writerows(rows)
print("寫入", len(rows))
