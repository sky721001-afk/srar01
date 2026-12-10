"""探測 v2：證交所（上市）和櫃買中心（上櫃）的每日全市場收盤行情。
每個日期、每個來源只印一行摘要（HTTP 狀態、回傳自己標示的日期、列數、三檔股票的收盤與成交股數），
用來確認「用日期查歷史」是真的有照日期回傳，而不是永遠回傳最新一天。不寫任何資料檔。
"""
import time

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
# 最近一天、昨天、約一年前、年初、一個週六（休市日，看它怎麼回應）
TEST_DATES = ["2026-12-09", "2026-12-10", "2025-12-01", "2025-01-02", "2026-12-12"]
WATCH = ["2330", "2049", "6488"]


def roc(d):
    y, m, dd = d.split("-")
    return f"{int(y) - 1911}/{m}/{dd}"


SOURCES = [
    ("證交所", lambda d: f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={d.replace('-', '')}&type=ALLBUT0999&response=json"),
    ("櫃買A(行情)", lambda d: f"https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php?l=zh-tw&d={roc(d)}&o=json"),
    ("櫃買B(收盤行情)", lambda d: f"https://www.tpex.org.tw/web/stock/aftertrading/otc_quotes_no1430/stk_wn1430_result.php?l=zh-tw&d={roc(d)}&se=EW&o=json"),
    # 你的 VBA 用的網址（日期是西元，/ 要編成 %2F），VBA 讀的是 html，這裡改成 json 試試
    ("櫃買C(你的VBA網址)", lambda d: f"https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={d.replace('-', '%2F')}&type=EW&id=&response=json&order=0&sort=asc"),
]


def find_tables(obj, out=None):
    out = [] if out is None else out
    if isinstance(obj, dict):
        if isinstance(obj.get("fields"), list) and isinstance(obj.get("data"), list):
            out.append((obj.get("title", ""), obj["fields"], obj["data"]))
        for k, v in obj.items():
            if k.startswith("fields") and isinstance(v, list):
                suffix = k[len("fields"):]
                if suffix and isinstance(obj.get("data" + suffix), list):
                    out.append((obj.get("title" + suffix, k), v, obj["data" + suffix]))
            find_tables(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_tables(v, out)
    return out


def idx(fields, *names):
    clean = [str(f).replace("<br>", "").strip() for f in fields]
    for n in names:
        if n in clean:
            return clean.index(n)
    return None


def one_line(label, d, url):
    t0 = time.time()
    try:
        r = requests.get(url, headers=HEADERS, timeout=40)
    except Exception as e:
        return f"{label} {d} | 連線失敗 {type(e).__name__}"
    head = f"{label} {d} | HTTP {r.status_code} {time.time() - t0:.1f}秒"
    try:
        j = r.json()
    except Exception:
        return head + " | 不是 JSON：" + r.text[:60].replace("\n", " ")
    resp_date = j.get("date") if isinstance(j, dict) else None
    stat = j.get("stat") if isinstance(j, dict) else None
    best = None
    for title, fields, data in find_tables(j):
        if idx(fields, "證券代號", "代號") is not None and idx(fields, "收盤價", "收盤") is not None and idx(fields, "成交股數") is not None:
            if best is None or len(data) > len(best[2]):
                best = (title, fields, data)
    if not best:
        return head + f" | 回傳日期={resp_date} stat={stat} | 沒有收盤行情表"
    title, fields, data = best
    ic, ip, iv = idx(fields, "證券代號", "代號"), idx(fields, "收盤價", "收盤"), idx(fields, "成交股數")
    rows = {str(x[ic]).strip(): x for x in data}
    watch = " ".join(f"{c}:收{rows[c][ip]}/量{rows[c][iv]}" if c in rows else f"{c}:無" for c in WATCH)
    return head + f" | 回傳日期={resp_date} stat={stat} | {title[:18]} {len(data)}列 | {watch}"


def stock_day_line(d, code="2330"):
    """你的 VBA 用的上市網址：個股、整個月的每日資料。拿來和上面「證交所」全市場那天的數字交叉核對。"""
    url = f"https://www.twse.com.tw/exchangeReport/STOCK_DAY?response=json&date={d.replace('-', '')}&stockNo={code}"
    t0 = time.time()
    try:
        r = requests.get(url, headers=HEADERS, timeout=40)
        j = r.json()
    except Exception as e:
        return f"證交所個股月檔 {code} {d} | 失敗 {type(e).__name__}"
    head = f"證交所個股月檔 {code} {d} | HTTP {r.status_code} {time.time() - t0:.1f}秒 | stat={j.get('stat')} | {len(j.get('data') or [])} 列"
    fields = j.get("fields") or []
    target = roc(d)
    row = next((x for x in (j.get("data") or []) if str(x[0]).strip() == target), None)
    return head + f" | 欄位={fields} | {target}：{row if row else '當月沒有這一天（休市或尚未收盤）'}"


def main():
    for d in TEST_DATES:
        for label, make in SOURCES:
            print(one_line(label, d, make(d)), flush=True)
            time.sleep(5)
        print(flush=True)
    print("---- 交叉核對：你的 VBA 用的上市網址（個股、整月）----", flush=True)
    for d in TEST_DATES[:1] + TEST_DATES[2:4]:
        print(stock_day_line(d), flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
