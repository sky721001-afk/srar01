"""試抓：已訂價但沒有繳款紀錄的私募（probe/pp_pu.csv），印訂價日、價格、股數、金額、應募人、決議頁內部人勾選。只印不存。"""
import csv, re, sys, time, requests, urllib3
from concurrent.futures import ThreadPoolExecutor
urllib3.disable_warnings()
B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
txt = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


def post(s, d):
    for k in range(4):
        try:
            r = s.post(B + "ajax_t116sb01", data=d, headers=dict(UA, Referer=B + "t116sb01"), timeout=(15, 90), verify=False)
            r.encoding = "utf-8"
            if r.status_code == 200 and len(r.text) > 500:
                return r.text
        except Exception:
            pass
        time.sleep(10 * (k + 1))
    return ""


def work(r):
    s = requests.Session()
    tk = r["tk"] or ("sii" if r["市場"] == "上市" else "otc")
    rt = r["決議類型"] or "1_1"
    rt3 = "3_1" if rt.endswith("_1") else "3"
    t3 = txt(post(s, dict(firstin="true", TYPEK=tk, step="2", report_type=rt3, co_id=r["代號"], decide_date=r["決議日"],
                          stock_kind=r["stock_kind"] or "1", year=r["年度"], seq_no=r["期別"], ys="")))
    time.sleep(1)
    t1 = txt(post(s, dict(firstin="true", TYPEK=tk, step="2", report_type=rt, co_id=r["代號"], decide_date=r["決議日"],
                          stock_kind=r["stock_kind"] or "1", year="", seq_no="", ys="")))
    def g(pat, t):
        m = re.search(pat, t); return m.group(1) if m else ""
    o = dict(c=r["代號"], dd=r["決議日"], y=r["年度"], q=r["期別"],
             pd=g(r"私募定價日期\s*(\S+)", t3), px=g(r"實際私募價格 ([\d.,]+)", t3), ref=g(r"參考價格 ([\d.,]+)", t3),
             sh=g(r"本次私募總股數\(如為公司債，則為張數\) ([\d,]+)", t3), amt=g(r"本次私募總金額 \(單位：新台幣元\) ([\d,.]+)", t3),
             ins=g(r"應募人是否含有公司內部人或關係人\s*([●○])是", t1))
    i = t3.find("應募人"); o["subs"] = t3[i:i + 400] if i >= 0 else ""
    j = t3.find("備註"); o["note"] = t3[j:j + 200] if j >= 0 else ""
    if not t3: o["err"] = "no3"
    time.sleep(1)
    return o


rows = list(csv.DictReader(open("probe/pp_pu.csv", encoding="utf-8")))
with ThreadPoolExecutor(3) as ex:
    for o in ex.map(work, rows):
        print("PU\t" + "\t".join(str(o.get(k, "")).replace("\t", " ") for k in ("c", "dd", "y", "q", "pd", "px", "ref", "sh", "amt", "ins", "err", "subs", "note")), flush=True)
print("DONE", len(rows))
