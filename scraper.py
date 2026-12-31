"""每天抓取各股「主力買賣超」，記錄 (合計買超張數 - 合計賣超張數) 到 data/主力淨買超_年度.csv（一年一個檔，讀寫見 netbuy_io.py）
來源：富邦 e-brokerdj 券商分點進出明細（近一日）
v3：多條線同時抓、即時顯示進度、整數輸出；改用歷史資料網址，一次回補約 45 個交易日，漏掉的日子也補得回來
"""
import os
import re
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
from bs4 import BeautifulSoup

from netbuy_io import load_netbuy, save_netbuy

# 先抓富邦；富邦連不上或一直錯誤時，改抓康和（同一套 MoneyDJ 頁面，2026/12/16 比對過數字完全一樣，見 source_check.py）
HOSTS = ["https://fubon-ebrokerdj.fbs.com.tw", "https://concords.moneydj.com"]
URL = "{host}/z/zc/zco/zco_{code}.djhtm"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
SERIES_URL = "{host}/Z/ZC/ZCO/CZCO.DJBCD?A={code}"  # 主力進出比較圖的資料（約 45 個交易日）
INCLUDE_OTC = True    # 是否連上櫃股票一起抓（不要上櫃就改成 False）
START_CODE = "1101"
WORKERS = 4            # 同時抓幾檔（2026/12/31 起只在分點流程沒抓齊時才自己抓，放慢成 4 條線）
SLEEP_SEC = 0.2       # 每條線抓完一檔後的停頓
TIMEOUT = 15          # 單次請求最久等幾秒


CUSTOM_FILE = "stocks.csv"   # 你自己整理的股票清單（前兩欄：代號、名稱）


def load_custom_list():
    """讀取 stocks.csv，用來補上證交所清單沒有的股票（創新板、上櫃等）。沒有這個檔案就略過。"""
    if not os.path.exists(CUSTOM_FILE):
        return []
    try:
        df = pd.read_csv(CUSTOM_FILE, dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(CUSTOM_FILE, dtype=str, encoding="cp950")
    rows = []
    for _, r in df.iterrows():
        code = str(r.iloc[0]).strip()
        name = ""
        if df.shape[1] > 1 and pd.notna(r.iloc[1]):
            name = str(r.iloc[1]).strip()
        if re.fullmatch(r"\d{4}", code):
            rows.append((code, name))
    return rows


def get_openapi_list():
    """證交所開放資料：上市公司基本資料（第一版就是用這個，已驗證可用）。"""
    data = requests.get("https://openapi.twse.com.tw/v1/opendata/t187ap03_L",
                        headers=HEADERS, timeout=30).json()
    rows = []
    for d in data:
        code = str(d.get("公司代號", "")).strip()
        name = str(d.get("公司簡稱", "")).strip()
        if re.fullmatch(r"\d{4}", code) and code >= START_CODE:
            rows.append((code, name))
    return rows


def get_isin_list(mode):
    """證交所「國際證券辨識號碼一覽表」：mode=2 上市（含創新板）、mode=4 上櫃。新掛牌的股票會自動出現。"""
    url = f"https://isin.twse.com.tw/isin/C_public.jsp?strMode={mode}"
    r = requests.get(url, headers=HEADERS, timeout=30)
    soup = BeautifulSoup(r.content.decode("cp950", errors="ignore"), "html.parser")
    rows, markets, section = [], Counter(), ""
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        if len(tds) <= 1:                      # 分類標題列，例如「股票」「ETF」
            section = tds[0].get_text(strip=True)
            continue
        if section != "股票":
            continue
        parts = re.split(r"\s+", tds[0].get_text(strip=True), maxsplit=1)
        code = parts[0]
        name = parts[1] if len(parts) > 1 else ""
        if re.fullmatch(r"\d{4}", code) and code >= START_CODE:
            rows.append((code, name))
            if len(tds) > 3:
                markets[tds[3].get_text(strip=True)] += 1
    return rows, markets


def get_stock_list():
    """合併三個來源：證交所開放資料、ISIN 清單（上市／創新板／上櫃）、你自己的 stocks.csv。"""
    merged = {}

    custom = load_custom_list()
    merged.update(dict(custom))

    isin_all = []
    modes = [(2, "上市")] + ([(4, "上櫃")] if INCLUDE_OTC else [])
    for mode, label in modes:
        try:
            rows, markets = get_isin_list(mode)
            print(f"ISIN {label}清單：{len(rows)} 檔 {dict(markets)}", flush=True)
            isin_all += rows
        except Exception as e:
            print(f"ISIN {label}清單取得失敗，略過（{e}）", flush=True)
    merged.update(dict(isin_all))

    openapi = []
    try:
        openapi = get_openapi_list()
        print(f"證交所開放資料：{len(openapi)} 檔", flush=True)
    except Exception as e:
        print(f"證交所開放資料取得失敗，略過（{e}）", flush=True)
    merged.update(dict(openapi))  # 名稱以證交所開放資料為準

    if not merged:
        raise SystemExit("三個股票清單來源都失敗，結束")
    print(f"stocks.csv：{len(custom)} 檔；合計 {len(merged)} 檔", flush=True)
    return sorted(merged.items())


def fetch_one(code):
    """回傳 (資料日期, 淨買超)；抓不到回傳 (None, None)。富邦沒回應才換康和。"""
    result = (None, None)
    for host in HOSTS:
        answered = False
        for attempt in range(3):
            try:
                r = requests.get(URL.format(host=host, code=code), headers=HEADERS, timeout=TIMEOUT)
                if r.status_code != 200:
                    time.sleep(2 * (attempt + 1))
                    continue
                answered = True
                html = r.content.decode("cp950", errors="ignore")  # 網頁是 Big5 編碼
                text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
                buy = re.search(r"合計買超張數\s*([\d,]+)", text)
                sell = re.search(r"合計賣超張數\s*([\d,]+)", text)
                day = re.search(r"最後更新日[：:]\s*(\d{4}/\d{2}/\d{2})", text)
                if buy and sell and day:
                    net = int(buy.group(1).replace(",", "")) - int(sell.group(1).replace(",", ""))
                    result = (day.group(1), net)
                break  # 頁面有回應就不重試（沒資料的股票重試也沒用）
            except Exception:
                time.sleep(2 * (attempt + 1))
        if answered:
            break
    time.sleep(SLEEP_SEC)
    return result


def norm_date(c):
    """日期標題統一成 YYYY/MM/DD（補零）。不是日期的標題原樣回傳。"""
    m = re.fullmatch(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", str(c).strip())
    return f"{int(m[1]):04d}/{int(m[2]):02d}/{int(m[3]):02d}" if m else c


def clean_columns(df):
    """同一天出現不同寫法（例如 2026/12/08 和 2026/12/8）時合併成一欄，數字取第一個有值的。"""
    groups = {}
    for c in df.columns:
        groups.setdefault(c if c in ("代號", "名稱") else norm_date(c), []).append(c)
    out = {}
    for name, srcs in groups.items():
        if name in ("代號", "名稱"):
            out[name] = df[srcs[0]]
        else:
            s = pd.to_numeric(df[srcs[0]], errors="coerce")
            for o in srcs[1:]:
                s = s.combine_first(pd.to_numeric(df[o], errors="coerce"))
            out[name] = s
    return pd.DataFrame(out)


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def parse_series(text, today):
    """解析 CZCO.DJBCD。內容是三段、以空白隔開：日期(MMDD)、股價、主力買賣超，各段以逗號分隔。
    回傳 {'YYYY/MM/DD': 主力買賣超}；格式不對回傳 None。"""
    parts = text.strip().split()
    if len(parts) < 3:
        return None
    dates, nets = parts[0].split(","), parts[2].split(",")
    if not dates or len(dates) != len(nets) or not all(re.fullmatch(r"\d{4}", d) for d in dates):
        return None
    def to_int(x):
        """空白或「-」代表那天沒有資料，記成缺值，不影響其他天。"""
        try:
            return int(float(x))
        except ValueError:
            return None

    values = [to_int(x) for x in nets]
    if all(v is None for v in values):
        return None
    # 日期只有月日：最後一天視為今年（若月份比今天大很多就是去年），往回推時月份變大代表跨年
    n = len(dates)
    year = today.year
    if int(dates[-1][:2]) > today.month + 1:
        year -= 1
    out, prev_m = {}, int(dates[-1][:2])
    for k in range(n - 1, -1, -1):
        m = int(dates[k][:2])
        if k < n - 1 and m > prev_m:
            year -= 1
        prev_m = m
        if values[k] is not None:
            out[f"{year}/{dates[k][:2]}/{dates[k][2:]}"] = values[k]
    return dict(sorted(out.items()))


def fetch_series(code):
    if _deadline[0] and time.time() > _deadline[0]:
        return {}, "none", "時間到"
    return _fetch_series(code)


def _fetch_series(code):
    """先用歷史資料網址（一次拿到好幾十天）；失敗就退回抓當天網頁。
    富邦連不上或一直回錯誤時，換康和再試一次。
    回傳 ({日期: 淨買超}, 來源, 失敗原因)，來源是 'series'、'page' 或 'none'。"""
    series, reason = None, ""
    for host in HOSTS:
        headers = dict(HEADERS, Referer=URL.format(host=host, code=code))
        answered = False
        for attempt in range(3):
            try:
                r = requests.get(SERIES_URL.format(host=host, code=code), headers=headers, timeout=TIMEOUT)
                if r.status_code == 200:
                    answered = True
                    text = r.content.decode("utf-8", errors="ignore")
                    series = parse_series(text, today_tw())
                    if not series:
                        reason = "解析失敗：" + text.strip()[:60].replace("\n", " ")
                else:
                    reason = f"HTTP {r.status_code}"
                    if r.status_code in (403, 429, 500, 502, 503, 504):  # 太頻繁或對方忙碌：等一下再試
                        time.sleep(3 * (attempt + 1))
                        continue
                    answered = True
                break
            except Exception as e:
                reason = f"例外 {type(e).__name__}"
                time.sleep(2 * (attempt + 1))
        if answered:
            break
    time.sleep(SLEEP_SEC)
    if series:
        return series, "series", ""
    d, net = fetch_one(code)
    if d:
        return {d: net}, "page", reason
    return {}, "none", reason


ZL_DAY = "data/zl_day/{d}.csv"   # 分點流程（branch.py）同一頁順便存的主力買賣超：代號,主力


def latest_trading_day():
    """價量檔最後一天（盤後股價早場 16:20 左右就有今天）。"""
    import glob as _g
    files = sorted(p for p in _g.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not files:
        return ""
    last = ""
    with open(files[-1], encoding="utf-8-sig") as f:
        for line in f:
            d = line[:10]
            if re.fullmatch(r"\d{4}/\d{2}/\d{2}", d) and d > last:
                last = d
    return last


def read_zl_day(day, from_remote=False):
    """讀分點流程存的當天主力買賣超；from_remote 時先 git fetch 看 GitHub 上最新的（分點流程可能剛存）。回傳 {代號: 主力}。"""
    path = ZL_DAY.format(d=day.replace("/", ""))
    text = None
    if from_remote:
        try:
            subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", "main"], check=True, timeout=120)
            text = subprocess.run(["git", "show", f"FETCH_HEAD:{path}"], capture_output=True, text=True,
                                  timeout=60).stdout
        except Exception as e:
            print(f"  看 GitHub 上的 {path} 失敗：{e}", flush=True)
    elif os.path.exists(path):
        text = open(path, encoding="utf-8").read()
    out = {}
    for line in (text or "").splitlines()[1:]:
        c, _, v = line.partition(",")
        try:
            out[c.strip()] = int(v)
        except ValueError:
            pass
    return out


def from_branch_job(stocks):
    """2026/12/31 起：主力買賣超直接用分點流程那一輪抓到的同一頁（data/zl_day），不再自己去富邦／康和重抓一次，
    少一半的請求、也比較不會被擋。分點流程還沒存好就每 2 分鐘看一次，最多等 WAIT_MIN 分鐘；
    等不到才自己抓（只抓還沒有的股票）。回傳 (results, 還要自己抓的股票)。"""
    day = latest_trading_day()
    if not day:
        return {}, stocks
    want = {c for c, _ in stocks}
    zl = read_zl_day(day)
    end = time.time() + WAIT_MIN * 60
    while len(zl) < ZL_ENOUGH and time.time() < end:
        print(f"分點流程還沒存好 {day} 的主力買賣超（現在 {len(zl)} 檔），2 分鐘後再看", flush=True)
        time.sleep(120)
        zl = read_zl_day(day, from_remote=True) or zl
    results = {c: {day: v} for c, v in zl.items() if c in want}
    rest = [(c, n) for c, n in stocks if c not in zl]
    print(f"{day}：分點流程那一輪已有 {len(results)} 檔主力買賣超，還缺 {len(rest)} 檔", flush=True)
    return results, rest


WAIT_MIN = 30      # 最多等分點流程幾分鐘
SELF_MAX_MIN = 25  # 自己抓最多抓幾分鐘（被擋時不要一直敲、也不要拖到後面的步驟）
_deadline = [0.0]
ZL_ENOUGH = 1900   # 分點流程存到這麼多檔就算齊了


def main():
    stocks = get_stock_list()
    results, todo = from_branch_job(stocks)
    # 2026/12/31 使用者：慢慢抓、不要被擋 → 缺的不自己去富邦／康和再抓一次，等分點流程（慢慢抓、會一路補到深夜／隔天早上）
    # 存好後，下一輪主力流程（22:23、隔天 08:07）就會補上。
    print(f"缺的 {len(todo)} 檔不另外抓，等分點流程補", flush=True)
    todo = []
    total = len(todo)
    _deadline[0] = time.time() + SELF_MAX_MIN * 60
    print(f"自己抓 {total} 檔，同時抓 {WORKERS} 檔", flush=True)

    source = Counter()
    reasons, samples = Counter(), {}
    done = 0
    start = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(fetch_series, code): code for code, _ in todo}
        for fut in as_completed(futures):
            code = futures[fut]
            s, src_kind, reason = fut.result()
            source[src_kind] += 1
            if reason:
                key = reason.split("：")[0]
                reasons[key] += 1
                samples.setdefault(key, [])
                if len(samples[key]) < 3:
                    samples[key].append((code, reason))
            if s:
                results[code] = {**results.get(code, {}), **s}
            done += 1
            if done % 100 == 0 or done == total:
                print(f"進度 {done}/{total}，已用 {int(time.time() - start)} 秒", flush=True)

    print(f"來源統計：歷史網址 {source['series']} 檔、退回網頁 {source['page']} 檔、都沒有資料 {source['none']} 檔", flush=True)
    for key, n in reasons.most_common():
        eg = "；".join(f"{c} → {r}" for c, r in samples[key])
        print(f"歷史網址沒成功的原因：{key} × {n} 檔（例：{eg}）", flush=True)
    if not results:
        print("分點流程還沒有今天的主力買賣超，這輪先不寫檔（後面的價量、網頁步驟照常跑）", flush=True)
        return

    counts = Counter(d for s in results.values() for d in s)
    all_dates = sorted(counts)
    print(f"日期範圍 {all_dates[0]} ~ {all_dates[-1]}，共 {len(all_dates)} 個交易日；最新一天 {counts[all_dates[-1]]} 檔有資料", flush=True)
    edge = sorted(set(all_dates[:3] + all_dates[-3:]))
    print("各日期有資料的檔數（最早 3 天、最近 3 天）：" + "、".join(f"{d}:{counts[d]}" for d in edge), flush=True)

    os.makedirs("data", exist_ok=True)
    df, src = load_netbuy()
    if df is not None:
        print(f"讀入主力資料：{src}", flush=True)
        n_before = len(df.columns) - 2
        df = clean_columns(df)
        if len(df.columns) - 2 != n_before:
            print(f"日期標題寫法不一致，已合併：{n_before} 欄 → {len(df.columns) - 2} 欄", flush=True)
    else:
        df = pd.DataFrame({"代號": [c for c, _ in stocks], "名稱": [n for _, n in stocks]})

    # 新上市的股票補一列
    known = set(df["代號"])
    new_rows = [{"代號": c, "名稱": n} for c, n in stocks if c not in known]
    if new_rows:
        df = pd.concat([df, pd.DataFrame(new_rows)], ignore_index=True)

    for d in all_dates:
        values = {c: s[d] for c, s in results.items() if d in s}
        mapped = df["代號"].map(values)
        if d in df.columns:
            # 已有的日期：新抓到的覆蓋舊的，沒抓到的保留原本的數字（不會被清空）
            mapped = mapped.combine_first(pd.to_numeric(df[d], errors="coerce"))
        df[d] = mapped

    # 日期欄位由舊到新排好；數字統一成整數（沒資料的留空白）
    date_cols = sorted(c for c in df.columns if c not in ("代號", "名稱"))
    df = df[["代號", "名稱"] + date_cols]
    for c in date_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")

    # 只有極少數股票有資料的日期欄（例如停牌股往前延伸出的零星日期）不收；最近兩天一律保留
    threshold = min(max(20, int(len(df) * 0.03)), max(1, len(df) // 2))
    cnt = df[date_cols].notna().sum()
    sparse = [c for c in date_cols[:-2] if cnt[c] < threshold]
    if sparse:
        print(f"移除 {len(sparse)} 個稀疏日期欄（每欄不到 {threshold} 檔有資料），例：{sparse[:3]}", flush=True)
        df = df.drop(columns=sparse)
        date_cols = [c for c in date_cols if c not in sparse]

    df = df.sort_values("代號")
    info = save_netbuy(df)
    for y, (path, n_dates, n_rows) in info.items():
        print(f"已寫入 {path}：{n_dates} 個日期欄、{n_rows} 檔", flush=True)
    print(f"主力資料合計 {len(date_cols)} 個日期欄", flush=True)


if __name__ == "__main__":
    main()
