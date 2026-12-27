# 集保股權分散表試抓（只印摘要，不存檔）
import re, sys, io, csv, time, requests
H = {"User-Agent": "Mozilla/5.0"}
s = requests.Session(); s.headers.update(H)

print("== opendata 1-5 ==")
try:
    r = s.get("https://opendata.tdcc.com.tw/getOD.ashx?id=1-5", timeout=90)
    t = r.content.decode("utf-8-sig", "replace")
    rows = list(csv.reader(io.StringIO(t)))
    print("status", r.status_code, "rows", len(rows), "header", rows[0] if rows else None)
    dates = sorted({x[0] for x in rows[1:] if x})
    print("dates", dates[:3], len(dates))
    print("codes", len({x[1] for x in rows[1:] if len(x) > 1}))
    for x in rows[1:]:
        if len(x) > 1 and x[1].strip() == "2330": print(x)
except Exception as e:
    print("opendata err", type(e).__name__, e)

print("== qryStock ==")
try:
    u = "https://www.tdcc.com.tw/portal/zh/smWeb/qryStock"
    r = s.get(u, timeout=60)
    print("get", r.status_code, len(r.text))
    tok = re.search(r'name="SYNCHRONIZER_TOKEN"[^>]*value="([^"]+)"', r.text) or re.search(r'value="([^"]+)"[^>]*name="SYNCHRONIZER_TOKEN"', r.text)
    ds = re.findall(r'<option[^>]*value="(\d{8})"', r.text)
    print("token", bool(tok), "dates", len(ds), ds[:2], ds[-2:])
    for d in [ds[0], ds[-1]] if ds else []:
        r = s.get(u, timeout=60)
        tok = re.search(r'name="SYNCHRONIZER_TOKEN"[^>]*value="([^"]+)"', r.text) or re.search(r'value="([^"]+)"[^>]*name="SYNCHRONIZER_TOKEN"', r.text)
        data = {"SYNCHRONIZER_TOKEN": tok.group(1) if tok else "", "SYNCHRONIZER_URI": "/portal/zh/smWeb/qryStock",
                "method": "submit", "firDate": ds[0], "scaDate": d, "sqlMethod": "StockNo",
                "stockNo": "2330", "stockName": ""}
        t0 = time.time(); p = s.post(u, data=data, timeout=60)
        cells = re.findall(r"<td[^>]*>(.*?)</td>", p.text, re.S)
        cells = [re.sub(r"<[^>]+>|\s+", "", c) for c in cells]
        print("post", d, p.status_code, round(time.time() - t0, 2), "s cells", len(cells), cells[:12], cells[-12:])
    # 不帶 token 試一次
    p = s.post(u, data={"method": "submit", "firDate": ds[0], "scaDate": ds[5], "sqlMethod": "StockNo", "stockNo": "2330", "stockName": ""}, timeout=60)
    print("no-token post", p.status_code, len(re.findall(r"<td", p.text)))
except Exception as e:
    print("qry err", type(e).__name__, e)

print("== QryStockAjax ==")
try:
    r = s.post("https://www.tdcc.com.tw/smWeb/QryStockAjax.do", data={"REQ_OPR": "qrySelScaDates"}, timeout=60)
    print(r.status_code, r.text[:300])
except Exception as e:
    print("ajax err", type(e).__name__, e)
