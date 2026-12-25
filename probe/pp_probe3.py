"""私募資料查詢明細頁試抓：印清單頁 t116sb01_fm 表單，抓幾筆董事會決議／定價／繳款明細，印欄位。只印不存。"""
import re, time
import requests, urllib3
urllib3.disable_warnings()
B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
S = requests.Session()


def txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


def lst(co):
    form = dict(encodeURIComponent="1", step="1", firstin="1", off="1", queryName="co_id", inpuType="co_id", TYPEK="all", isnew="false", co_id=co)
    r = S.post(B + "ajax_t116sb01", data=form, headers=dict(UA, Referer=B + "t116sb01"), timeout=(15, 90), verify=False)
    r.encoding = "utf-8"
    return r.text


t = lst("3149")
m = re.search(r"<form[^>]*t116sb01_fm[\s\S]*?</form>", t)
print("FORM:", m.group(0)[:3000] if m else "none")
for s in re.findall(r"function openWindow[\s\S]{0,1500}", t)[:1]:
    print("JS:", s)
print("TABLE ROW HTML:", re.findall(r"<tr[\s\S]*?</tr>", t)[3][:3000])

hidden = dict(re.findall(r"<input type=['\"]?hidden['\"]? name=['\"]?(\w+)['\"]? value=['\"]?([^'\" >]*)", m.group(0))) if m else {}
print("hidden:", hidden)
act = re.search(r"action=['\"]?([^'\" >]+)", m.group(0)).group(1) if m else "ajax_t116sb01"
print("action:", act)
for args in [dict(report_type="1", co_id="3149", decide_date="960926", stock_kind="1"),
             dict(report_type="3", co_id="3149", decide_date="960926", stock_kind="1", year="96", seq_no="1"),
             dict(report_type="4", co_id="3149", decide_date="960926", stock_kind="1", year="96", seq_no="1"),
             dict(report_type="1_1", co_id="1316", decide_date="1011115", stock_kind="1"),
             dict(report_type="3_1", co_id="1316", decide_date="1011115", stock_kind="1", year="102", seq_no="1"),
             dict(report_type="4_1", co_id="1316", decide_date="1011115", stock_kind="1", year="102", seq_no="1")]:
    data = dict(hidden); data.update(args)
    u = act if act.startswith("http") else ("https://mopsov.twse.com.tw" + act if act.startswith("/") else B + act)
    r = S.post(u, data=data, headers=dict(UA, Referer=B + "t116sb01"), timeout=(15, 90), verify=False)
    r.encoding = "utf-8"
    print(f"\n### {args} HTTP {r.status_code} len={len(r.text)}")
    print(txt(r.text)[:2500])
    time.sleep(3)
