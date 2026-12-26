"""試探櫃買中心 CB 歷史資料的網址（只印，不存）。"""
import re, sys, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
S = requests.Session(); S.headers.update(H)
def get(u, n=800, enc=None):
    try:
        r = S.get(u, timeout=30)
        t = r.content.decode(enc or r.apparent_encoding or "utf-8", "replace")
        print(f"== {r.status_code} {len(r.content)} {u}\n{t[:n]}\n", flush=True)
        return t
    except Exception as e:
        print(f"== ERR {u} {e}", flush=True); return ""
pages = sys.argv[1:] or [
 "https://www.tpex.org.tw/zh-tw/bond/info/statistics-cb/day.html",
 "https://www.tpex.org.tw/zh-tw/bond/info/statistics-cb.html",
 "https://www.tpex.org.tw/zh-tw/bond/issue/cbond.html",
 "https://www.tpex.org.tw/zh-tw/bond/issue/cbond/listed.html",
 "https://www.tpex.org.tw/zh-tw/bond/info/cbond.html",
]
seen=set()
for p in pages:
    t = get(p, 300)
    links = set(re.findall(r'(?:href|src)="([^"]+)"', t))
    for l in sorted(links):
        if any(k in l for k in ("bond","cb","storage",".js")): print("  link", l)
    for m in sorted(set(re.findall(r'["\'](/www/[^"\']+|/storage/[^"\']+|/web/bond[^"\']+)["\']', t))): print("  api", m)
    for js in [l for l in links if l.endswith(".js") or ".js?" in l]:
        u = js if js.startswith("http") else "https://www.tpex.org.tw" + (js if js.startswith("/") else "/"+js)
        if u in seen: continue
        seen.add(u)
        try:
            jt = S.get(u, timeout=30).text
        except Exception: continue
        for m in sorted(set(re.findall(r'["\'`](/?(?:www|storage|web)/[^"\'`]{3,120})["\'`]', jt))):
            if "bond" in m.lower() or "cb" in m.lower(): print("  js", js[-40:], m)
