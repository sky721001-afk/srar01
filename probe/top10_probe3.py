"""十大股東試抓第 3 輪（只測不存）：列檔能不能一次列多年（year 空白）、PDF 能不能直接用 /pdf/檔名 下載、查詢過量的門檻。"""
import re, sys, time, requests, urllib3
urllib3.disable_warnings()
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
B = "https://doc.twse.com.tw/server-java/t57sb01"
def g(u, **k):
    r = S.get(u, timeout=60, verify=False, **k); r.encoding = "big5"; return r
for yr in ["", "0", "115"]:
    r = g(f"{B}?step=1&colorchg=1&co_id=8039&year={yr}&mtype=F&")
    names = re.findall(r"readfile2?\(\s*['\"]F['\"]\s*,\s*['\"]\w+['\"]\s*,\s*['\"]([^'\"]+\.pdf)", r.text)
    print(f"year='{yr}': HTTP {r.status_code}, {len(names)} 檔, F17: {[n for n in names if 'F17' in n]}", re.sub(r'<[^>]+>|\s+', ' ', r.text)[:200] if not names else "")
    time.sleep(3)
for u in ["https://doc.twse.com.tw/pdf/2025_8039_20250527F17.pdf"]:
    r = S.get(u, timeout=60, verify=False)
    print(u, r.status_code, r.headers.get("content-type"), len(r.content), r.content[:5])
    time.sleep(3)
# 門檻：連續列檔，間隔 gap，看第幾次出現查詢過量
for gap in (1.0, 0.5):
    n = 0; t0 = time.time()
    for co in ["1101", "1102", "1103", "1104", "1108", "1109", "1110", "1201", "1203", "1210", "1213", "1215", "1216", "1217", "1218", "1219", "1220", "1225", "1227", "1229"] * 2:
        r = g(f"{B}?step=1&colorchg=1&co_id={co}&year=114&mtype=F&"); n += 1
        if "查詢過量" in r.text:
            print(f"gap {gap}: 第 {n} 次查詢過量（{time.time()-t0:.0f} 秒）"); break
        time.sleep(gap)
    else:
        print(f"gap {gap}: {n} 次都沒事（{time.time()-t0:.0f} 秒）")
    time.sleep(90)
