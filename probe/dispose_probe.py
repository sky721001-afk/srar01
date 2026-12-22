"""處分有價證券公告試抓（只測不存）：觀測站歷史重大訊息（舊版 ajax_t05st01），看元太 8069 出清亞電那幾則的標題和內文格式。"""
import re, sys, time, requests, urllib3
urllib3.disable_warnings()
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
txt = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()
co = sys.argv[1] if len(sys.argv) > 1 else "8069"
for y in (115, 114):
    data = {"encodeURIComponent": "1", "step": "1", "firstin": "1", "off": "1", "queryName": "co_id", "inpuType": "co_id",
            "TYPEK": "all", "co_id": co, "year": str(y), "month": "", "b_date": "", "e_date": ""}
    r = S.post("https://mopsov.twse.com.tw/mops/web/ajax_t05st01", data=data, timeout=60, verify=False)
    r.encoding = "utf-8"
    h = r.text
    print(f"== {co} 民國{y}: HTTP {r.status_code} 長度 {len(h)}")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S)
    hits = [txt(x) for x in rows if "處分" in x or "取得" in x]
    print(f"   共 {len(rows)} 列，含處分/取得 {len(hits)} 列")
    for x in hits[:15]:
        print("   ", x[:220])
    if not rows:
        print(txt(h)[:600])
    # 第一則處分的內文：按鈕的 onclick 參數
    m = re.search(r"<tr[^>]*>((?:(?!</tr>).)*處分(?:(?!</tr>).)*)</tr>", h, re.S)
    if m:
        print("   --- 原始列 ---"); print(m.group(1)[:1500])
    time.sleep(4)
