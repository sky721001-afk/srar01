import re, requests
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
for p in ["bond/info/statistics-cb/day.html","bond/issue/cbond/delisted.html","bond/issue/cbond/option.html","bond/issue/cbond/listed.html"]:
    r = S.get("https://www.tpex.org.tw/zh-tw/"+p, timeout=30); t = r.content.decode("utf-8","replace")
    for s in re.findall(r"<script[^>]*>(.*?)</script>", t, re.S):
        if s.strip(): print("=====", p, "\n", s.strip()[:3000], "\n")
    for m in re.findall(r'<(?:select|input)[^>]*>', t): print("  form:", m[:200])
    for m in re.findall(r'<option[^>]*>[^<]*', t)[:20]: print("  opt:", m[:150])
