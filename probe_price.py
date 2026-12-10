"""探測：證交所（上市）和櫃買中心（上櫃）的「每日全市場收盤行情」能不能用日期查，格式長什麼樣。
只印出資訊，不寫任何資料檔，用來決定正式的價量抓取程式怎麼寫。
"""
import json
import time

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TEST_DATES = ["2026-12-09", "2025-12-01", "2024-12-02"]   # 最近一天、約一年前、約兩年前（都是週一）
WATCH = {"2330": "台積電", "2049": "上銀", "6488": "環球晶"}


def twse_urls(d):
    ymd = d.replace("-", "")
    return [
        f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={ymd}&type=ALLBUT0999&response=json",
        f"https://www.twse.com.tw/exchangeReport/MI_INDEX?response=json&date={ymd}&type=ALLBUT0999",
    ]


def tpex_urls(d):
    y, m, dd = d.split("-")
    roc = f"{int(y) - 1911}/{m}/{dd}"
    return [
        f"https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php?l=zh-tw&d={roc}&o=json",
        f"https://www.tpex.org.tw/web/stock/aftertrading/otc_quotes_no1430/stk_wn1430_result.php?l=zh-tw&d={roc}&se=EW&o=json",
    ]


def find_tables(obj, out=None):
    """遞迴找出所有「欄位名稱 + 資料列」的表（新舊兩種 JSON 格式都處理）。"""
    out = [] if out is None else out
    if isinstance(obj, dict):
        if isinstance(obj.get("fields"), list) and isinstance(obj.get("data"), list):
            out.append((obj.get("title", ""), obj["fields"], obj["data"]))
        for k, v in obj.items():
            if k.startswith("fields") and isinstance(v, list):
                suffix = k[len("fields"):]
                if suffix and isinstance(obj.get("data" + suffix), list):   # fields9 / data9 這種舊格式
                    out.append((obj.get("title" + suffix, k), v, obj["data" + suffix]))
            find_tables(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_tables(v, out)
    return out


def show(label, url):
    print(f"\n--- {label} ---\n{url}", flush=True)
    t0 = time.time()
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
    except Exception as e:
        print(f"連線失敗：{type(e).__name__}: {e}", flush=True)
        return
    print(f"HTTP {r.status_code}，{len(r.content)} bytes，{time.time() - t0:.1f} 秒", flush=True)
    try:
        j = r.json()
    except Exception:
        print("不是 JSON，前 200 字：", r.text[:200].replace("\n", " "), flush=True)
        return
    if isinstance(j, dict):
        print("最上層欄位：", list(j.keys())[:12], "| stat =", j.get("stat"), flush=True)
    tables = find_tables(j)
    shown = False
    for title, fields, data in tables:
        if any("收盤" in str(f) or "Close" in str(f) for f in fields):
            shown = True
            print(f"表：{title}｜{len(data)} 列", flush=True)
            print("欄位：", fields, flush=True)
            print("前 2 列：", data[:2], flush=True)
            for row in data:
                if str(row[0]).strip() in WATCH:
                    print("  ", WATCH[str(row[0]).strip()], "→", row, flush=True)
    if not shown and isinstance(j, dict) and isinstance(j.get("aaData"), list):   # 舊版櫃買格式
        data = j["aaData"]
        print(f"aaData：{len(data)} 列；前 2 列：{data[:2]}", flush=True)
        for row in data:
            if str(row[0]).strip() in WATCH:
                print("  ", WATCH[str(row[0]).strip()], "→", row, flush=True)
        shown = True
    if not shown:
        print("找不到含「收盤價」的表。前 300 字：", json.dumps(j, ensure_ascii=False)[:300], flush=True)


def main():
    for d in TEST_DATES:
        print(f"\n================ 日期 {d} ================", flush=True)
        for u in twse_urls(d):
            show("證交所（上市）", u)
            time.sleep(5)
        for u in tpex_urls(d):
            show("櫃買中心（上櫃）", u)
            time.sleep(5)


if __name__ == "__main__":
    main()
