"""私募案資料來源試抓（只印不存）：找公開資訊觀測站裡私募相關頁面的代碼、表單欄位，試一年份的查詢結果。"""
import re, sys, time
import requests, urllib3
urllib3.disable_warnings()
B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
S = requests.Session()


def txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


def get(u, **kw):
    try:
        r = S.get(u, headers=UA, timeout=(15, 45), verify=False, **kw)
        r.encoding = r.apparent_encoding if not r.encoding or r.encoding.lower() == "iso-8859-1" else r.encoding
        return r.status_code, r.text
    except Exception as e:
        return 0, type(e).__name__


def post(u, data, ref):
    try:
        r = S.post(u, data=data, headers=dict(UA, Referer=ref), timeout=(15, 60), verify=False)
        r.encoding = "utf-8"
        return r.status_code, r.text
    except Exception as e:
        return 0, type(e).__name__


# 1) 找選單裡的私募項目
for u in [B + "index", "https://mopsov.twse.com.tw/mops/web/js/mops1.js", "https://mopsov.twse.com.tw/mops/web/menu.htm"]:
    st, t = get(u)
    print("==", u, st, len(t))
    for m in re.finditer(r"私募", t):
        print("   ...", re.sub(r"\s+", " ", t[max(0, m.start() - 250): m.end() + 120]))
    time.sleep(2)

# 2) 一批候選頁代碼：印標題與表單欄位
cands = sys.argv[1:] or ["t116sb01", "t116sb02", "t116sb03", "t116sb04", "t116sb05", "t116sb06", "t108sb27", "t108sb28",
                         "t78sb39", "t78sb40", "t146sb10", "t162sb01", "t05st35", "t08sb13", "t08sb14", "t08sb17"]
for c in cands:
    st, t = get(B + c)
    title = txt(" ".join(re.findall(r"<td[^>]*class=\"?(?:reportName|pageTitle)[^>]*>([\s\S]*?)</td>", t)))[:80]
    h = txt(" ".join(re.findall(r"<h\d[^>]*>([\s\S]*?)</h\d>", t)))[:80]
    names = sorted(set(re.findall(r"name=['\"]?([A-Za-z_0-9]+)", t)))
    hit = "私募" in t
    print(f"== {c} {st} len={len(t)} 私募={hit} title={title or h}")
    print("   fields:", names[:40])
    if hit:
        for m in list(re.finditer(r"私募", t))[:4]:
            print("   ...", txt(t[max(0, m.start() - 150): m.end() + 150])[:240])
    time.sleep(2)
