"""試抓官方變更面額資料（只印，不存）。"""
import requests, json, re
H = {"User-Agent": "Mozilla/5.0"}
def show(name, r):
    print(f"== {name} HTTP {r.status_code} len {len(r.text)}")
    try:
        d = r.json()
    except Exception:
        print("  not json:", r.text[:200].replace("\n", " ")); return
    if isinstance(d, list):
        print("  list n", len(d), d[:3]); return
    print("  keys:", list(d.keys())[:15], d.get("stat"))
    if "fields" in d:
        print("  fields:", d["fields"]); print("  n:", len(d.get("data", []))); [print("   ", x) for x in d.get("data", [])[:60]]
    for t in d.get("tables", [])[:3]:
        print("  table fields:", t.get("fields")); print("  n:", len(t.get("data", []))); [print("   ", x) for x in t.get("data", [])[:60]]
    if "aaData" in d:
        print("  aaData n:", len(d["aaData"])); [print("   ", x) for x in d["aaData"][:60]]
G = []
for p in ["change/TWTB7U", "change/TWTB8U", "change/TWTAVU", "change/TWTBAU", "change/TWTB9U", "parValue/TWTB8U", "split/TWTCAU", "split/TWTCBU", "change/TWTCAU"]:
    G.append((p, f"https://www.twse.com.tw/rwd/zh/{p}?startDate=20231101&endDate=20261222&response=json"))
for name, u in G:
    try:
        show(name, requests.get(u, headers=H, timeout=60))
    except Exception as e:
        print("==", name, "ERR", e)
# 官方 openapi 目錄裡找「面額」
for name, u in [("TWSE openapi", "https://openapi.twse.com.tw/v1/swagger.json"), ("TPEx openapi", "https://www.tpex.org.tw/openapi/swagger.json")]:
    try:
        r = requests.get(u, headers=H, timeout=60); print("==", name, r.status_code, len(r.text))
        d = r.json()
        for path, v in d.get("paths", {}).items():
            s = json.dumps(v, ensure_ascii=False)
            if re.search("面額|分割|減資", s):
                print("  ", path, re.findall(r'"summary": "([^"]+)"', s)[:2])
    except Exception as e:
        print("==", name, "ERR", e)
# TPEx 舊新網址猜測
for p in ["www/zh-tw/bulletin/parvalue", "www/zh-tw/bulletin/parValue", "www/zh-tw/bulletin/chgpar", "www/zh-tw/bulletin/revivtPar", "www/zh-tw/bulletin/facevalue", "www/zh-tw/bulletin/stkFaceValue"]:
    u = "https://www.tpex.org.tw/" + p
    try:
        show("TPEx " + p, requests.post(u, data={"startDate": "2023/11/01", "endDate": "2026/12/22", "response": "json"}, headers=H, timeout=60))
    except Exception as e:
        print("== TPEx", p, "ERR", e)
# TPEx 網頁找 面額 相關連結
for u in ["https://www.tpex.org.tw/zh-tw/mainboard/listed/flexible-face-value.html", "https://www.tpex.org.tw/zh-tw/mainboard/trading/info/revivt.html"]:
    try:
        r = requests.get(u, headers=H, timeout=60); print("==", u, r.status_code)
        for m in set(re.findall(r'(?:href|src|url)[=:]\s*["\']([^"\']+)["\']', r.text)):
            if re.search("par|face|revivt|bulletin", m, re.I): print("   ", m)
        for m in set(re.findall(r'["\'](/www/[^"\']+)["\']', r.text)): print("   api?", m)
    except Exception as e:
        print("==", u, "ERR", e)
