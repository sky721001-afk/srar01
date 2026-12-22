"""試抓官方變更面額資料（只印，不存）—— 櫃買新網站。"""
import requests, re
H = {"User-Agent": "Mozilla/5.0"}
B = "https://www.tpex.org.tw"
def show(name, r):
    print(f"== {name} HTTP {r.status_code} len {len(r.text)}")
    try: d = r.json()
    except Exception:
        print("  not json:", re.sub(r"\s+", " ", r.text)[:120]); return
    print("  keys:", list(d.keys())[:15], d.get("stat"))
    for t in ([d] if "fields" in d else []) + d.get("tables", [])[:3]:
        print("  fields:", t.get("fields")); print("  n:", len(t.get("data", []))); [print("   ", x) for x in t.get("data", [])[:80]]
for page in ["/zh-tw/announce/market/change/reference.html", "/zh-tw/announce/market/change.html"]:
    r = requests.get(B + page, headers=H, timeout=60)
    print("== PAGE", page, r.status_code)
    txt = r.text
    srcs = re.findall(r'<script[^>]+src="([^"]+)"', txt)
    print("  scripts:", srcs)
    for m in sorted(set(re.findall(r'["\'`](/www/[^"\'`\s]+)', txt))): print("  api in page:", m)
    for m in re.findall(r'(?:url|api|action|data-url|data-api)\s*[:=]\s*["\']([^"\']+)', txt): print("  url attr:", m)
    for s in srcs:
        if s.startswith("http") and "tpex" not in s: continue
        try:
            js = requests.get(s if s.startswith("http") else B + s, headers=H, timeout=60).text
            hits = sorted(set(re.findall(r'["\'`](/www/[^"\'`\s]{3,80})', js)))
            if hits: print("  ", s, "->", hits[:40])
        except Exception as e: print("  js err", s, e)
F = {"startDate": "2023/11/01", "endDate": "2026/12/22", "response": "json"}
for p in ["/www/zh-tw/announce/market/change/reference", "/www/zh-tw/announce/change/reference", "/www/zh-tw/bulletin/changeReference", "/www/zh-tw/bulletin/change", "/www/zh-tw/announce/market/change", "/www/zh-tw/bulletin/reference"]:
    try: show("POST " + p, requests.post(B + p, data=F, headers=H, timeout=60))
    except Exception as e: print("==", p, "ERR", e)
