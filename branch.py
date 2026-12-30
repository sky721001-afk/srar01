"""分點資料：每檔股票每天的「買超前15、賣超前15」券商分點（富邦主力進出頁），給籌碼K網頁用。
用法：
  python branch.py                          抓全部股票的最近一日
  python branch.py --codes 2330,3617        只抓這幾檔（先用這個驗證）
  python branch.py --limit 20               只抽 20 檔試跑
  python branch.py --date 2026-12-15        抓指定某一天（用富邦的自訂起訖日網址，回補歷史用）
  python branch.py --since 2023-12-18       列出這天以後所有還沒抓齊的日子（新的在前，3年回補用）
  python branch.py --date 2024-01-15 --host concords   先抓康和、富邦當備援（回補用，分散兩邊負擔）
  python branch.py --list-missing 60        列出最近 60 個交易日裡還沒抓齊的日子（新的在前，給回補流程用）
  python branch.py --date 2024-01-15 --limit 50 --dry   試跑：只抓不存（測舊日期富邦有沒有、要多久）
  python branch.py --index                  重寫 data/branch/index.csv（已存的日子和檔數，給網頁知道有哪幾天）
輸出：data/branch/YYYY/MMDD/NN.csv（NN＝代號前兩碼，例如 2330 存在 23.csv）
      每天一個資料夾、寫完就不再改，檔案小，網頁查詢時只讀需要的那幾個檔。
欄位：代號, 分點, 買進, 賣出（單位：張；買賣超＝買進−賣出，網頁自己算）
股票清單同 margin.py：最新 data/price_YYYY.csv 的 4 碼個股。
"""
import argparse, glob, hashlib, os, random, re, statistics, threading, time
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests
from bs4 import BeautifulSoup

# 先抓富邦；富邦連不上或一直錯誤時，改抓康和（同一套 MoneyDJ 頁面，2026/12/16 比對過數字完全一樣，見 source_check.py）
HOSTS = ["https://fubon-ebrokerdj.fbs.com.tw", "https://concords.moneydj.com"]
HOSTS_FUBON = HOSTS[0]
URL_LATEST = "{host}/z/zc/zco/zco_{code}.djhtm"                  # 最近一日
URL_DATE = "{host}/z/zc/zco/zco.djhtm?a={code}&e={d}&f={d}"       # 自訂起訖日（起＝訖＝同一天）
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["代號", "分點", "買進", "賣出"]
WORKERS = 8           # 同時抓幾檔（可用 --workers 改）
DELAY = (0.1, 0.4)
SKIP_WORDS = ("合計", "平均", "券商", "買進", "賣出", "買超", "賣超", "名稱")

# 康和備援（2026/12/30 加）：富邦平常一頁 0.3 秒左右，12/30 晚上慢到 15 秒以上，2000 檔抓了 74 分鐘。
# 每次向富邦要資料都記下花了幾秒；最近 SLOW_N 次的中位數超過 SLOW_SEC 秒，這一輪剩下的股票就改先抓康和（富邦變備援）。
# 抓「最近一日」時，康和頁面的日期要和富邦已抓到的最新日期一樣才收，康和還沒更新到今天的那檔改回富邦抓，不會把今天漏掉。
SLOW_SEC = 3.0
SLOW_N = 24
_lock = threading.Lock()
_fubon_secs = deque(maxlen=SLOW_N)
_state = {"switched": False, "fubon_day": "", "host_count": Counter(), "slow_sec": SLOW_SEC}


def stock_codes():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        raise SystemExit("找不到 data/price_*.csv，沒有股票清單")
    df = pd.read_csv(paths[-1], usecols=["代號"], dtype=str, encoding="utf-8-sig")
    return sorted({c.strip() for c in df["代號"].dropna() if re.fullmatch(r"[1-9]\d{3}", c.strip())})


def codes_on(day):
    """回補舊日期用：那一天有交易的 4 碼個股（從那年的價量檔取），已下市的也抓得到；找不到就用最新清單。"""
    p = f"data/price_{day[:4]}.csv"
    if os.path.exists(p):
        df = pd.read_csv(p, usecols=["日期", "代號"], dtype=str, encoding="utf-8-sig")
        got = sorted({c.strip() for c in df.loc[df["日期"] == day, "代號"].dropna() if re.fullmatch(r"[1-9]\d{3}", c.strip())})
        if got:
            return got
    return stock_codes()


def num(s):
    s = s.replace(",", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def is_name(s):
    return bool(s) and num(s) is None and len(s) <= 20 and not any(w in s for w in SKIP_WORDS)


def parse_page(html):
    """回傳 (資料日期 YYYY/MM/DD 或 None, [(分點, 買進, 賣出), ...])。
    頁面每一列：左半是買超分點（名稱、買進、賣出、買超、佔比），右半是賣超分點（同樣欄位）。"""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    m = re.search(r"最後更新日[：:]\s*(\d{4}/\d{2}/\d{2})", text)
    day = m.group(1) if m else None

    rows = {}
    for tr in soup.find_all("tr"):
        cells = [c.get_text(strip=True).replace("\xa0", "") for c in tr.find_all("td", recursive=False)]
        if not 8 <= len(cells) <= 12:
            continue
        # 找出這一列裡每個「分點名稱＋後面至少三個數字」的位置
        for i in range(len(cells) - 3):
            if is_name(cells[i]) and all(num(cells[i + k]) is not None for k in (1, 2, 3)):
                b, s = num(cells[i + 1]), num(cells[i + 2])
                rows.setdefault(cells[i], (int(b), int(s)))
    return day, [(n, b, s) for n, (b, s) in rows.items()]


def has_date(html, date):
    """指定日期模式：頁面上要出現這一天（YYYY/MM/DD），才算富邦真的給了那天的資料。"""
    y, m, d = date.split("-")
    return f"{y}/{int(m):02d}/{int(d):02d}" in html


def note_speed(host, secs, res, date):
    """記富邦的速度和它給的最新日期；太慢就切到康和先抓。"""
    if host != HOSTS_FUBON:
        return
    with _lock:
        if res is not None and not date and res[0] and res[0] != "日期不符" and res[0] > _state["fubon_day"]:
            _state["fubon_day"] = res[0]
        _fubon_secs.append(secs)
        if (not _state["switched"] and len(_fubon_secs) >= SLOW_N
                and statistics.median(_fubon_secs) > _state["slow_sec"]):
            _state["switched"] = True
            print(f"*** 富邦太慢（最近 {SLOW_N} 次中位數 {statistics.median(_fubon_secs):.1f} 秒），"
                  f"剩下的改先抓康和，富邦當備援", flush=True)


def fetch(code, date):
    """富邦抓不到（連不上或一直回錯誤）才換康和；--host concords 時反過來，先康和再富邦（回補用，分散兩邊的負擔）。
    富邦太慢時（見 SLOW_SEC）自動改成先康和。"""
    hosts = list(HOSTS)
    if _state["switched"] and hosts[0] == HOSTS_FUBON:
        hosts.reverse()
    for host in hosts:
        t = time.time()
        res = fetch_from(host, code, date)
        note_speed(host, time.time() - t, res, date)
        if res is None:
            continue
        # 最近一日模式：康和的日期比富邦舊（康和還沒更新到今天），這檔改問下一家
        if (not date and host != HOSTS_FUBON and _state["fubon_day"]
                and res[0] and res[0] != "日期不符" and res[0] < _state["fubon_day"] and host != hosts[-1]):
            continue
        with _lock:
            _state["host_count"]["康和" if host != HOSTS_FUBON else "富邦"] += 1
        return res
    return None


def fetch_from(host, code, date):
    url = URL_DATE.format(host=host, code=code, d=date) if date else URL_LATEST.format(host=host, code=code)
    time.sleep(random.uniform(*DELAY))
    for i in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code != 200:
                time.sleep(2 + i * 3)
                continue
            html = r.content.decode("cp950", errors="ignore")
            if date and not has_date(html, date):
                return ("日期不符", [])
            return parse_page(html)
        except requests.RequestException:
            time.sleep(2 + i * 3)
    return None


def save(day, rows):
    """day: YYYY/MM/DD。每個前兩碼一個檔，同檔裡同一檔股票重抓會整批覆蓋。"""
    y, m, d = day.split("/")
    folder = f"data/branch/{y}/{m}{d}"
    os.makedirs(folder, exist_ok=True)
    new = pd.DataFrame(rows, columns=COLS)
    for prefix, g in new.groupby(new["代號"].str[:2]):
        p = f"{folder}/{prefix}.csv"
        if os.path.exists(p):
            old = pd.read_csv(p, dtype={"代號": str}, encoding="utf-8")
            g = pd.concat([old[~old["代號"].isin(g["代號"])], g], ignore_index=True)
        g = g.sort_values(["代號", "買進"], ascending=[True, False])
        g.to_csv(p, index=False, encoding="utf-8")   # 不加 BOM，網頁讀比較單純


def trading_days():
    """從 data/price_YYYY.csv 的日期欄取出所有交易日（YYYY/MM/DD，舊到新）。"""
    days = set()
    for p in sorted(glob.glob("data/price_*.csv")):
        if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)):
            days |= set(pd.read_csv(p, usecols=["日期"], dtype=str, encoding="utf-8-sig")["日期"].dropna())
    return sorted(d for d in days if re.fullmatch(r"\d{4}/\d{2}/\d{2}", d))


def stocks_saved(day):
    """某一天已存了幾檔。"""
    y, m, d = day.split("/")
    n = set()
    for p in glob.glob(f"data/branch/{y}/{m}{d}/*.csv"):
        n |= set(pd.read_csv(p, usecols=["代號"], dtype=str, encoding="utf-8")["代號"])
    return len(n)


def list_missing(n, since=""):
    """最近 n 個交易日（或 since 那天以後的所有交易日）裡，存不到 1500 檔的日子（新的在前），印成 YYYY-MM-DD 一行一個。
    已存的檔數先看 data/branch/index.csv，比逐檔打開快很多；index 沒列到的日子才去數檔案。"""
    days = trading_days()
    days = [d for d in days if d >= since.replace("-", "/")] if since else days[-n:]
    saved = {}
    if os.path.exists("data/branch/index.csv"):
        for line in open("data/branch/index.csv", encoding="utf-8").read().splitlines()[1:]:
            d, _, c = line.partition(",")
            saved[d] = int(c or 0)
    for day in reversed(days):
        if saved.get(day, 0) >= 1500:
            continue
        if stocks_saved(day) < 1500:
            print(day.replace("/", "-"))


def write_index():
    """data/branch/index.csv：日期,檔數，每個已存的日子一列（舊到新）。"""
    rows = []
    for folder in sorted(glob.glob("data/branch/[0-9][0-9][0-9][0-9]/[0-9][0-9][0-9][0-9]")):
        y, md = folder.split("/")[-2:]
        day = f"{y}/{md[:2]}/{md[2:]}"
        n = stocks_saved(day)
        if n:
            rows.append(f"{day},{n}")
    text = "日期,檔數\n" + "".join(r + "\n" for r in rows)
    path = "data/branch/index.csv"
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if text != old:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    print(f"index.csv：{len(rows)} 天", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--codes", default="")
    ap.add_argument("--date", default="", help="YYYY-MM-DD；留空＝最近一日")
    ap.add_argument("--workers", type=int, default=WORKERS)
    ap.add_argument("--list-missing", type=int, default=0)
    ap.add_argument("--index", action="store_true")
    ap.add_argument("--dry", action="store_true", help="只抓不存（試跑用）")
    ap.add_argument("--since", default="", help="配合 --list-missing：列出這天（YYYY-MM-DD）以後所有沒抓齊的日子")
    ap.add_argument("--host", default="fubon", choices=["fubon", "concords"], help="先抓哪一家（另一家當備援）")
    ap.add_argument("--slow-sec", type=float, default=SLOW_SEC, help="富邦中位數超過幾秒就改先抓康和（測試用可調小）")
    a = ap.parse_args()
    _state["slow_sec"] = a.slow_sec
    if a.index:
        write_index()
        return
    if a.host == "concords":
        HOSTS.reverse()
    if a.list_missing or a.since:
        list_missing(a.list_missing, a.since)
        return
    t0 = time.time()

    date = ""
    if a.date:
        y, m, d = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", a.date.strip()).groups()
        date = f"{int(y)}-{int(m)}-{int(d)}"          # 富邦網址用不補零的寫法
    if a.codes:
        codes = [c.strip() for c in a.codes.split(",") if c.strip()]
    elif date:
        codes = codes_on(f"{int(y)}/{int(m):02d}/{int(d):02d}")
    else:
        codes = stock_codes()
    if a.limit and not a.codes and a.limit < len(codes):
        step = len(codes) / a.limit
        codes = [codes[int(i * step)] for i in range(a.limit)]
    print(f"本次要抓 {len(codes)} 檔，日期：{a.date or '最近一日'}，同時 {a.workers} 條線，先抓 {HOSTS[0]}", flush=True)

    by_day = defaultdict(list)
    ok, empty, fail, shown, wrong = 0, 0, [], 0, 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(fetch, c, date): c for c in codes}
        for f in as_completed(futs):
            c = futs[f]
            res = f.result()
            if res is None:
                fail.append(c)
            else:
                day, rows = res
                if day == "日期不符":
                    wrong += 1
                    rows = []
                elif date:
                    day = f"{y}/{int(m):02d}/{int(d):02d}"
                if not rows or not day:
                    empty += 1
                else:
                    ok += 1
                    by_day[day].extend((c, n, b, s) for n, b, s in rows)
                    if shown < 3:   # 印幾檔出來，方便和富邦網頁對照
                        shown += 1
                        top = sorted(rows, key=lambda r: r[1] - r[2], reverse=True)
                        print(f"--- {c} {day}：讀到 {len(rows)} 個分點", flush=True)
                        print("  買超前3：" + "、".join(f"{n} {b - s:+d}" for n, b, s in top[:3]), flush=True)
                        print("  賣超前3：" + "、".join(f"{n} {b - s:+d}" for n, b, s in top[::-1][:3]), flush=True)
            n = ok + empty + len(fail)
            if n % 100 == 0:
                print(f"  進度 {n}/{len(codes)}（成功 {ok}、無資料 {empty}、失敗 {len(fail)}，已用 {time.time() - t0:.0f} 秒）", flush=True)

    for day, rows in by_day.items():
        if a.dry:
            h = hashlib.md5("\n".join(",".join(map(str, r)) for r in sorted(rows)).encode()).hexdigest()[:12]
            print(f"（試跑不存）{day}：{len({r[0] for r in rows})} 檔、{len(rows)} 列，內容指紋 {h}", flush=True)
            continue
        save(day, rows)
        print(f"已寫入 data/branch/{day[:4]}/{day[5:7]}{day[8:]}/：{len({r[0] for r in rows})} 檔、{len(rows)} 列", flush=True)
    if by_day and not a.dry:
        write_index()
    print(f"完成：成功 {ok}、無資料 {empty}（其中日期不符 {wrong}）、失敗 {len(fail)}，用 {time.time() - t0:.0f} 秒", flush=True)
    src = "、".join(f"{k} {v} 檔" for k, v in _state["host_count"].items())
    print(f"資料來源：{src or '無'}" + ("（中途因富邦太慢改先抓康和）" if _state["switched"] else ""), flush=True)
    if fail:
        print("失敗代號：", ",".join(fail[:50]))


if __name__ == "__main__":
    main()
