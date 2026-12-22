"""試抓官方變更面額資料（只印，不存）—— 櫃買。"""
import requests, re
H = {"User-Agent": "Mozilla/5.0"}
def show(name, r):
    print(f"== {name} HTTP {r.status_code} len {len(r.text)}")
    try:
        d = r.json()
    except Exception:
        t = re.sub(r"\s+", " ", r.text); print("  not json:", t[:150]); return
    if isinstance(d, list):
        print("  list n", len(d), d[:3]); return
    print("  keys:", list(d.keys())[:15], d.get("stat"))
    for t in ([d] if "fields" in d else []) + d.get("tables", [])[:3]:
        print("  fields:", t.get("fields")); print("  n:", len(t.get("data", []))); [print("   ", x) for x in t.get("data", [])[:80]]
    if "aaData" in d:
        print("  aaData n:", len(d["aaData"])); [print("   ", x) for x in d["aaData"][:80]]
F = {"startDate": "2023/11/01", "endDate": "2026/12/22", "response": "json"}
for p in ["parvaluechg", "parvaluechgRslt", "parvaluechg/rslt", "parValueChg", "parvalueChg", "parvaluechgAnn", "parvaluechg/announcement"]:
    for base in ["https://www.tpex.org.tw/www/zh-tw/bulletin/"]:
        try: show("POST " + p, requests.post(base + p, data=F, headers=H, timeout=60))
        except Exception as e: print("==", p, "ERR", e)
for u in ["https://www.tpex.org.tw/web/bulletin/parvaluechg/rslt_result.php?l=zh-tw&d=112/11/01&ed=115/12/22",
          "https://www.tpex.org.tw/web/bulletin/parvaluechg/rslt.php?l=zh-tw",
          "https://www.tpex.org.tw/web/bulletin/parvaluechg/announcement.php?l=zh-tw",
          "https://www.tpex.org.tw/web/bulletin/parvaluechg/announcement_result.php?l=zh-tw"]:
    try:
        r = requests.get(u, headers=H, timeout=60, allow_redirects=True)
        print("== GET", u, r.status_code, "->", r.url, len(r.text))
        for m in sorted(set(re.findall(r'["\'](/www/[^"\'\s]+|[^"\'\s]*_result\.php[^"\'\s]*|[^"\'\s]*/bulletin/[^"\'\s]+)["\']', r.text))): print("    link", m)
        try: show(" json", r)
        except Exception: pass
    except Exception as e: print("== GET", u, "ERR", e)
