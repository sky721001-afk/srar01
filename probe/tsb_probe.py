"""庫藏股資料來源試抓：公開資訊觀測站 t35sc09 等頁，只印結果。"""
import re, sys, time, requests, urllib3
urllib3.disable_warnings()
B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
def txt(x): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()
s = requests.Session()
for pg in sys.argv[1:] or ["t35sc09"]:
    r = s.get(B + pg, headers=UA, timeout=60, verify=False)
    r.encoding = "utf-8"; t = r.text
    print("=====", pg, r.status_code, len(t))
    print(txt(t)[:600])
    for f in re.findall(r"<(?:input|select)[^>]*name=['\"]?(\w+)['\"]?[^>]*>", t)[:60]: print("field", f)
    for m in re.findall(r"<(?:input|select)[^>]*>", t)[:60]: print("  ", m[:200])
    for m in re.findall(r"<option[^>]*>[^<]*", t)[:40]: print("  opt", m[:120])
    time.sleep(3)
    for data in [dict(encodeURIComponent="1", step="1", firstin="1", off="1", TYPEK="sii", RD="1", d1="1150101", d2="1151231", co_id=""),
                 dict(encodeURIComponent="1", step="1", firstin="1", off="1", TYPEK="sii", co_id="6603", isnew="false"),
                 dict(encodeURIComponent="1", step="1", firstin="1", off="1", TYPEK="otc", co_id="6603", isnew="false", RD="1", d1="1100101", d2="1151231")]:
        r = s.post(B + "ajax_" + pg, data=data, headers=dict(UA, Referer=B + pg), timeout=120, verify=False)
        r.encoding = "utf-8"; t = r.text
        print("--- POST", data, r.status_code, len(t))
        print(txt(t)[:1500])
        trs = re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t)
        print("rows", len(trs))
        for tr in trs[:6]: print("  TR", txt(tr)[:400])
        for f in re.findall(r"<input[^>]*>", t)[:20]: print("  inp", f[:200])
        time.sleep(4)
