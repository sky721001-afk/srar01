import re, sys, requests
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
for u in ["https://www.tpex.org.tw/zh-tw/bond/info/statistics-cb/day.html","https://www.tpex.org.tw/zh-tw/bond/issue/cbond/listed.html"]:
    t = S.get(u, timeout=30).text
    i = t.find("<main"); i = i if i>0 else t.find("<body")
    body = re.sub(r"\s+"," ",t[i:])
    print("=====", u); print(body[:6000]); print()
for js in ["/rsrc/js/tables.js","/rsrc/js/main.js"]:
    t = S.get("https://www.tpex.org.tw"+js, timeout=30).text
    print("=====", js, len(t))
    for m in sorted(set(re.findall(r'["\'`]([^"\'`]*(?:/www/|/storage/|bond|Stat)[^"\'`]*)["\'`]', t)))[:80]: print("  ", m)
    i = t.find("ajax"); print(t[:1500])
