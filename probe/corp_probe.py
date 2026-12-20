"""試抓官方除權息、減資參考價（只印，不存）。"""
import requests, json, sys
H = {"User-Agent": "Mozilla/5.0"}
U = [
 ("TWSE 除權息 TWT49U", "get", "https://www.twse.com.tw/rwd/zh/exRight/TWT49U?startDate=20231219&endDate=20261218&response=json", None),
 ("TWSE 減資 TWTAUU", "get", "https://www.twse.com.tw/rwd/zh/reducation/TWTAUU?startDate=20231219&endDate=20261218&response=json", None),
 ("TPEx 除權息 new", "post", "https://www.tpex.org.tw/www/zh-tw/bulletin/exDailyQ", {"startDate": "2023/12/19", "endDate": "2026/12/18", "response": "json"}),
 ("TPEx 除權息 old", "get", "https://www.tpex.org.tw/web/stock/exright/dailyquo/exDailyQ_result.php?l=zh-tw&d=112/12/19&ed=115/12/18", None),
 ("TPEx 減資 new", "post", "https://www.tpex.org.tw/www/zh-tw/bulletin/revivt", {"startDate": "2023/12/19", "endDate": "2026/12/18", "response": "json"}),
 ("TPEx 減資 old", "get", "https://www.tpex.org.tw/web/bulletin/revivt/revivt_result.php?l=zh-tw&d=112/12/19&ed=115/12/18", None),
]
for name, m, url, data in U:
    try:
        r = requests.post(url, data=data, headers=H, timeout=60) if m == "post" else requests.get(url, headers=H, timeout=60)
        print(f"== {name} HTTP {r.status_code} len {len(r.text)}")
        try:
            d = r.json()
        except Exception:
            print("  not json:", r.text[:300].replace("\n", " ")); continue
        print("  keys:", list(d.keys())[:15])
        if "fields" in d:
            print("  fields:", d["fields"]); print("  n:", len(d.get("data", []))); print("  rows:", d.get("data", [])[:2], d.get("data", [])[-1:])
        for t in d.get("tables", [])[:2]:
            print("  table fields:", t.get("fields")); print("  n:", len(t.get("data", []))); print("  rows:", t.get("data", [])[:2], t.get("data", [])[-1:])
        if "aaData" in d:
            print("  aaData n:", len(d["aaData"])); print("  rows:", d["aaData"][:2], d["aaData"][-1:])
    except Exception as e:
        print(f"== {name} ERR {e}")
