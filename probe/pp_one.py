"""試抓一檔私募：清單列出所有決議／訂價／繳款按鈕，並把每個訂價、繳款明細的重點印出來。只印不存。"""
import re, sys, time, requests, urllib3
urllib3.disable_warnings()
B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
s = requests.Session()
txt = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


def post(d):
    for k in range(4):
        try:
            r = s.post(B + "ajax_t116sb01", data=d, headers=dict(UA, Referer=B + "t116sb01"), timeout=(15, 90), verify=False)
            r.encoding = "utf-8"
            if r.status_code == 200 and len(r.text) > 500:
                return r.text
            print("retry", r.status_code, len(r.text))
        except Exception as e:
            print("retry", type(e).__name__)
        time.sleep(15 * (k + 1))
    return ""


for co in sys.argv[1:] or ["3508"]:
    for tk in ("otc", "sii"):
        t = post(dict(encodeURIComponent="1", step="1", firstin="1", off="1", queryName="co_id", inpuType="co_id", TYPEK=tk, isnew="false", co_id=co))
        btn = re.findall(r"report_type\.value='([\d_]+)';[^\"]*?decide_date\.value='(\d+)';[^\"]*?stock_kind\.value='(\w+)';(?:[^\"]*?year\.value='(\d*)';[^\"]*?seq_no\.value='(\d*)')?", t)
        if not btn:
            continue
        print(co, tk, "按鈕", len(btn))
        for rt, dd, sk, y, q in btn:
            if dd < "1150101": continue
            print(" ", rt, dd, sk, y, q)
            if rt[0] in "34":
                t2 = post(dict(firstin="true", TYPEK=tk, step="2", report_type=rt, co_id=co, decide_date=dd, stock_kind=sk, year=y, seq_no=q, ys=""))
                x = txt(t2)
                for lab in ("定價日", "訂價日", "股款繳納日", "繳款", "交付日", "私募價格", "每股", "股數", "總金額"):
                    for m in re.finditer(lab, x):
                        print("     ", x[m.start():m.start() + 70]); break
                i = x.find("應募人")
                print("      應募人:", x[i:i + 300] if i >= 0 else "-")
            time.sleep(2)
        break
