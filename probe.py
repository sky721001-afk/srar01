"""一次性測試：富邦分點頁能抓多舊的資料（測完就刪）"""
import re, requests
from bs4 import BeautifulSoup
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
B = "https://fubon-ebrokerdj.fbs.com.tw"

def get(url):
    r = requests.get(url, headers=H, timeout=30)
    return r.status_code, r.content.decode("cp950", errors="ignore")

def rows(html):
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for tr in soup.find_all("tr"):
        c = [t.get_text(strip=True) for t in tr.find_all("td", recursive=False)]
        if 8 <= len(c) <= 12 and re.fullmatch(r"[-\d,]+", c[1] or "x"):
            out.append(c[:5])
    return out

print("=== 區間/單日 主力進出 zco ===")
for e, f in [][:0] and [("2026-12-16","2026-12-16"),("2026-10-1","2026-10-1"),("2026-9-8","2026-9-8"),
             ("2025-6-2","2025-6-2"),("2024-1-2","2024-1-2"),("2023-1-3","2023-1-3"),("2024-1-2","2024-3-29")]:
    s, h = get(f"{B}/z/zc/zco/zco.djhtm?a=3617&e={e}&f={f}")
    m = re.search(r"(\d{4}/\d{1,2}/\d{1,2})\s*~?\s*(\d{4}/\d{1,2}/\d{1,2})?", h)
    r = rows(h)
    print(e, f, "status", s, "日期字樣", m.group(0) if m else None, "列數", len(r), "前2列", r[:2])

print("=== zco 頁裡的分點連結 ===")
s, h = get(f"{B}/z/zc/zco/zco_3617.djhtm")
links = sorted(set(re.findall(r'[\w/\.]*zco0[^"\'\s>]*', h)))
print(len(links), links[:6])
link = next((l for l in links if re.search(r"BHID=\d", l) and "b=" in l), None)
if link:
    q = dict(re.findall(r"([A-Za-z]+)=([^&]+)", link)); print("連結", link)
    print("參數", q)
    for d, e2 in [("2023-12-1","2026-12-16"),("2021-1-4","2021-3-31")]:
        u = f"{B}/z/zc/zco/zco0/zco0.djhtm?A=3617&BHID={q.get('BHID')}&b={q.get('b')}&C=1&D={d}&E={e2}&ver=V3"
        s, h2 = get(u)
        soup = BeautifulSoup(h2, "html.parser")
        t = soup.find(id="oMainTable")
        trs = t.find_all("tr") if t else []
        data = [[x.get_text(strip=True) for x in tr.find_all("td")] for tr in trs]
        data = [x for x in data if x and re.match(r"\d", x[0])]
        print(d, e2, "status", s, "日資料筆數", len(data), "最舊", data[-1:] , "最新", data[:1])
