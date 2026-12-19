"""十大股東試抓第 2 輪（只測不存）：亞電 4939 的 F17 為什麼抽不到文字（掃描圖？），試 OCR；並測查詢間隔。"""
import io, re, sys, time
import requests, urllib3
urllib3.disable_warnings()
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
BASE = "https://doc.twse.com.tw/server-java/t57sb01"
GAP = float(sys.argv[1]) if len(sys.argv) > 1 else 3

def req(method, url, **kw):
    for k in range(4):
        try:
            r = S.request(method, url, timeout=(20, 90), verify=False, **kw)
            r.encoding = "big5"
            if "查詢過量" in r.text[:2000] if r.headers.get("content-type", "").startswith("text") else False:
                print("   查詢過量，等 30 秒"); time.sleep(30); continue
            return r
        except Exception as e:
            print("   連線失敗", type(e).__name__); time.sleep(10)

def files(co, y):
    r = req("GET", f"{BASE}?step=1&colorchg=1&co_id={co}&year={y}&mtype=F&")
    time.sleep(GAP)
    return re.findall(r"readfile2?\(\s*['\"]F['\"]\s*,\s*['\"]\w+['\"]\s*,\s*['\"]([^'\"]+F17\.pdf)['\"]", r.text) if r else []

def pdf(co, fn):
    r = req("POST", BASE, data={"step": "9", "kind": "F", "co_id": co, "filename": fn}); time.sleep(GAP)
    m = re.search(r"href=['\"]?(/pdf/[^'\" >]+)", r.text, re.I) if r else None
    if not m: return None
    p = req("GET", "https://doc.twse.com.tw" + m.group(1)); time.sleep(GAP)
    return p.content if p is not None and p.status_code == 200 else None

import pdfplumber, pytesseract
t0 = time.time(); n = 0
for co in sys.argv[2:] or ["4939"]:
    for y in (112, 113, 114, 115):
        for fn in files(co, y):
            b = pdf(co, fn); n += 1
            if not b: print(co, fn, "下載失敗"); continue
            with pdfplumber.open(io.BytesIO(b)) as doc:
                pg = doc.pages[0]
                t = pg.extract_text() or ""
                print(f"== {fn}: {len(doc.pages)} 頁, 文字 {len(t)} 字, 圖片 {len(pg.images)} 張, chars {len(pg.chars)}")
                print(t[:600])
                if len(re.findall(r"\d{1,3}(?:,\d{3}){2,}", t)) < 5:
                    img = pg.to_image(resolution=300).original
                    o = pytesseract.image_to_string(img, lang="chi_tra+eng", config="--psm 6")
                    print("   --- OCR ---"); print(o[:2500])
print(f"{n} 個檔，{time.time()-t0:.0f} 秒，間隔 {GAP} 秒")
