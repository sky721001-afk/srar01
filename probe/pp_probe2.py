"""私募資料查詢（t116sb01 / t116sb01_new）試抓：印表單送出方式、一家公司與全市場查詢的結果欄位。只印不存。"""
import re, time
import requests, urllib3
urllib3.disable_warnings()
B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
S = requests.Session()


def txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


for pg in ["t116sb01", "t116sb01_new"]:
    r = S.get(B + pg, headers=UA, timeout=30, verify=False)
    t = r.text
    i = t.find('id="search"')
    form = t[t.find("<form"):][:6000] if "<form" in t else ""
    print("==", pg, r.status_code)
    for m in re.finditer(r"ajax_[a-z0-9_]+", t):
        print("   ajax:", t[max(0, m.start() - 300): m.end() + 300].replace("\n", " ")[:600])
        break
    sel = re.findall(r"<select[\s\S]*?</select>", t)
    for s in sel[:6]:
        print("   select:", txt(s)[:200], re.findall(r"name=['\"]?(\w+)", s)[:2], re.findall(r"value=['\"]?([^'\" >]+)", s)[:12])
    for m in re.finditer(r"<input[^>]+>", t):
        if "hidden" in m.group(0) or "text" in m.group(0) or "radio" in m.group(0):
            print("   input:", m.group(0)[:160])
    time.sleep(2)


def q(pg, **kw):
    form = dict(encodeURIComponent="1", step="1", firstin="1", off="1", queryName="co_id", inpuType="co_id", TYPEK="all", isnew="false")
    form.update(kw)
    r = S.post(B + "ajax_" + pg, data=form, headers=dict(UA, Referer=B + pg), timeout=(15, 90), verify=False)
    r.encoding = "utf-8"
    t = r.text
    rows = re.findall(r"<tr[\s\S]*?</tr>", t)
    print(f"-- {pg} {kw} HTTP {r.status_code} len={len(t)} rows={len(rows)}")
    print("   head:", txt(t)[:700])
    for row in rows[:8]:
        print("   row:", txt(row)[:400])
    links = re.findall(r"onclick=\"[^\"]{0,300}\"", t)
    for l in links[:4]:
        print("   onclick:", l[:300])
    time.sleep(3)
    return t


for co in ["6116", "2489", "4743", "3149"]:
    q("t116sb01", co_id=co)
q("t116sb01", co_id="", TYPEK="sii")
q("t116sb01_new", co_id="", TYPEK="sii")
q("t116sb01_new", co_id="6116")
q("t116sb01_new", TYPEK="sii", year="113")
