"""年報十大股東試抓（只測不存）：
1. 電子書 doc.twse.com.tw 列出幾檔股票每年 F 類（股東會相關）檔案，看有沒有單獨的「前十大股東」檔（例如 F17）。
2. 下載前十大股東檔或年報，抽文字，印出十大股東那段和停止過戶日，看能不能解析。
只印結果，不寫任何 data 檔案。
"""
import io, re, sys, time
import requests, urllib3
urllib3.disable_warnings()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
BASE = "https://doc.twse.com.tw/server-java/t57sb01"
S = requests.Session(); S.headers.update(UA)

def get(url, **kw):
    for k in range(3):
        try:
            r = S.get(url, timeout=(15, 60), verify=False, **kw)
            return r
        except Exception as e:
            print("  連線失敗", type(e).__name__, e); time.sleep(5)

def post(url, data):
    for k in range(3):
        try:
            return S.post(url, data=data, timeout=(15, 60), verify=False)
        except Exception as e:
            print("  連線失敗", type(e).__name__, e); time.sleep(5)

def txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()

def list_files(co, year):
    r = get(f"{BASE}?step=1&colorchg=1&co_id={co}&year={year}&mtype=F&")
    if r is None: return []
    r.encoding = "big5"
    h = r.text
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S | re.I):
        m = re.search(r"readfile2?\(\s*['\"](\w+)['\"]\s*,\s*['\"](\w+)['\"]\s*,\s*['\"]([^'\"]+)['\"]", tr)
        if m:
            rows.append((m.group(3), txt(tr)[:160]))
    if not rows:
        print(f"  {co} {year}: HTTP {r.status_code} 長度 {len(h)} 開頭 {txt(h)[:300]}")
    return rows

def download(co, fn):
    r = post(BASE, {"step": "9", "kind": "F", "co_id": co, "filename": fn})
    if r is None: return None
    r.encoding = "big5"
    m = re.search(r"href=['\"]?(/pdf/[^'\" >]+)", r.text, re.I)
    if not m:
        print("   找不到 pdf 連結：", txt(r.text)[:200]); return None
    time.sleep(1)
    p = get("https://doc.twse.com.tw" + m.group(1))
    print(f"   下載 {fn}: HTTP {p.status_code} {len(p.content)} bytes")
    return p.content if p.status_code == 200 else None

def show_top10(pdf_bytes, label):
    import pdfplumber
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        n = len(pdf.pages); print(f"   {label}: {n} 頁")
        hit = None
        for i, pg in enumerate(pdf.pages):
            t = pg.extract_text() or ""
            if re.search(r"前十名之股東|前十大股東", t) and re.search(r"\d{1,3}(,\d{3}){2,}", t):
                hit = (i, t); break
        if not hit:
            print("   沒找到十大股東頁"); return
        i, t = hit
        print(f"   --- 第 {i+1} 頁文字（前 2500 字）---")
        print(t[:2500])
        tbls = pdf.pages[i].extract_tables()
        for tb in tbls[:2]:
            print("   --- 表格 ---")
            for row in tb[:16]:
                print("   ", row)
        # 停止過戶日 / 基準日
        allt = " ".join((pdf.pages[j].extract_text() or "") for j in range(max(0, i-1), min(n, i+2)))
        for m in re.finditer(r"(停止過戶|基準日|停止過戶日)[^。\n]{0,40}", allt):
            print("   日期線索:", m.group(0))

CODES = sys.argv[1:] or ["4939", "8039", "3617", "2330"]
for co in CODES:
    for y in (112, 113, 114, 115):
        files = list_files(co, y)
        print(f"== {co} 民國{y}：{len(files)} 個檔")
        for fn, d in files:
            print("   ", fn, "|", d)
        time.sleep(2)

# 下載測試：每檔挑最新一份 F17（若無則年報 F04）
for co in CODES[:3]:
    allf = []
    for y in (114, 113, 112):
        allf += [fn for fn, _ in list_files(co, y)]
        time.sleep(1)
    for kind in ("F17", "F04"):
        cand = sorted([f for f in allf if kind in f], reverse=True)
        if cand:
            b = download(co, cand[0])
            if b:
                try:
                    show_top10(b, cand[0])
                except Exception as e:
                    print("   解析失敗", type(e).__name__, e)
            time.sleep(2)
