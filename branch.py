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
# 2026/12/31 加國泰（使用者給的 djinfo.cathaysec.com.tw，同一套 MoneyDJ 頁面）當第三家備援
HOSTS = ["https://fubon-ebrokerdj.fbs.com.tw", "https://concords.moneydj.com", "https://djinfo.cathaysec.com.tw"]
HOSTS_FUBON = HOSTS[0]
HOST_KEYS = {"fubon": HOSTS[0], "concords": HOSTS[1], "cathay": HOSTS[2]}
URL_LATEST = "{host}/z/zc/zco/zco_{code}.djhtm"                  # 最近一日
URL_DATE = "{host}/z/zc/zco/zco.djhtm?a={code}&e={d}&f={d}"       # 自訂起訖日（起＝訖＝同一天）
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["代號", "分點", "買進", "賣出"]
# 2026/12/31 使用者：「抓慢一點 別讓他們擋了」→ 預設改成 2 條線、每條線抓完一檔停 1.5～2.5 秒
# （全部約每秒 0.9 檔，2000 檔約 40 分鐘；以前 8 條線、停 0.1～0.4 秒，約 5 分鐘抓完但會被擋）
WORKERS = 2           # 同時抓幾檔（可用 --workers 改）
DELAY = (1.5, 2.5)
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

    bm = re.search(r"合計買超張數\s*([\d,]+)", text)
    sm = re.search(r"合計賣超張數\s*([\d,]+)", text)
    net = int(bm.group(1).replace(",", "")) - int(sm.group(1).replace(",", "")) if bm and sm else None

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
    return day, [(n, b, s) for n, (b, s) in rows.items()], net


def has_date(html, date):
    """指定日期模式：頁面上要出現這一天（YYYY/MM/DD），才算富邦真的給了那天的資料。"""
    y, m, d = date.split("-")
    return f"{y}/{int(m):02d}/{int(d):02d}" in html


# 被拒先停（2026/12/31 加，使用者：「那就慢慢抓」）：這一輪那家連續被拒 REFUSE_STREAK 次，就全部一起停 PAUSES[k] 秒，
# 之後每頁多等 1 秒（最多多等 MAX_EXTRA 秒）再繼續，寧可抓到深夜也不硬衝。不換家、不換機器。
# 那家長時間完全不給（連續 DEAD_PAUSES 次停完一回來就又被拒、中間一檔都沒抓到），或停滿 len(PAUSES) 次，
# 或這輪跑到 MAX_MINUTES，就收工：存已經抓到的，缺的交給下一輪排程（20:47、22:47、隔天 08:17）補。
REFUSE_STREAK = 6
PAUSES = [300, 600, 900, 1200, 1800, 1800, 1800, 1800]
MAX_EXTRA = 8.0
DEAD_PAUSES = 4
MAX_MINUTES = 270
_gate = defaultdict(lambda: {"streak": 0, "refusing": False, "why": Counter()})
_pace = {"until": 0.0, "pauses": 0, "extra": 0.0, "stop": False, "ok_since": 0, "dry": 0, "deadline": 0.0}


def host_name(host):
    return "富邦" if "fubon" in host else "康和" if "concords" in host else "國泰"


def primary_host():
    return _state.get("primary") or HOSTS[0]


def host_order():
    """先抓主要那家，其他照 HOSTS 順序當備援（一檔一次只問一家，不同時抓多家）。"""
    first = primary_host()
    return [first] + [h for h in HOSTS if h != first]


def gate_wait():
    while True:
        with _lock:
            wait = _pace["until"] - time.time()
            extra = _pace["extra"]
        if wait <= 0:
            break
        time.sleep(min(wait, 15))
    if extra:
        time.sleep(extra)


def gate_ok(host):
    with _lock:
        _pace["ok_since"] += 1
        _gate[host]["streak"] = 0
        _gate[host]["refusing"] = False


def gate_refused(host, why):
    with _lock:
        g = _gate[host]
        g["why"][why] += 1
        if _pace["stop"] or _pace["until"] > time.time():
            return
        g["streak"] += 1
        if g["streak"] < REFUSE_STREAK:
            return
        g["streak"] = 0
        g["refusing"] = True
        _pace["dry"] = _pace["dry"] + 1 if _pace["ok_since"] == 0 and _pace["pauses"] else 0
        _pace["ok_since"] = 0
        if _pace["pauses"] >= len(PAUSES) or _pace["dry"] >= DEAD_PAUSES:
            _pace["stop"] = True
            why = f"已經停過 {_pace['pauses']} 次" if _pace["dry"] < DEAD_PAUSES else f"連續 {DEAD_PAUSES} 次停完一檔都沒給"
            print(f"*** {host_name(host)}還在拒絕（{why}），這輪先收工，缺的交給下一輪排程", flush=True)
            return
        sec = PAUSES[_pace["pauses"]]
        _pace["pauses"] += 1
        _pace["until"] = time.time() + sec
        _pace["extra"] = min(MAX_EXTRA, _pace["extra"] + 1.0)
        for h in HOSTS:
            _gate[h]["refusing"] = False   # 停完每家都再給一次機會
        print(f"*** {host_name(host)}連續被拒（{dict(g['why'])}），"
              f"全部先停 {sec // 60} 分鐘，之後每頁多等 {_pace['extra']:.0f} 秒", flush=True)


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
            _state["switched"] = True   # 只記錄，不再換家
            print(f"*** 富邦太慢（最近 {SLOW_N} 次中位數 {statistics.median(_fubon_secs):.1f} 秒），"
                  f"剩下的改先抓康和，富邦當備援", flush=True)


def pick_host(first):
    """2026/12/31 起每晚只用一家：開跑前從 first 開始依序各試一頁（2330），第一家給正常頁面的就用它抓完這一輪。
    抓的途中被拒就照「被拒先停」暫停／收工，不換到別家躲限制。"""
    order = [first] + [h for h in HOSTS if h != first]
    for host in order:
        try:
            r = requests.get(URL_LATEST.format(host=host, code="2330"), headers=HEADERS, timeout=30)
            html = r.content.decode("cp950", errors="ignore")
            if r.status_code == 200 and "最後更新日" in html:
                print(f"這一輪用{host_name(host)}抓", flush=True)
                return host
            print(f"{host_name(host)}試抓不成功（HTTP {r.status_code}），試下一家", flush=True)
        except requests.RequestException as e:
            print(f"{host_name(host)}連不上（{type(e).__name__}），試下一家", flush=True)
        time.sleep(3)
    return None


def fetch(code, date):
    """只向這一輪選好的那一家抓（見 pick_host）。"""
    if _pace["deadline"] and time.time() > _pace["deadline"] and not _pace["stop"]:
        with _lock:
            if not _pace["stop"]:
                _pace["stop"] = True
                print(f"*** 這輪已經跑了 {MAX_MINUTES} 分鐘，先收工，缺的交給下一輪排程", flush=True)
    if _pace["stop"]:
        return None
    host = primary_host()
    res = fetch_from(host, code, date)
    if res is not None:
        with _lock:
            _state["host_count"][host_name(host)] += 1
    return res


def fetch_from(host, code, date):
    url = URL_DATE.format(host=host, code=code, d=date) if date else URL_LATEST.format(host=host, code=code)
    time.sleep(random.uniform(*DELAY))
    for i in range(3):
        if _pace["stop"]:
            return None
        gate_wait()
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code != 200:
                gate_refused(host, f"HTTP {r.status_code}")
                time.sleep(2 + i * 3)
                continue
            html = r.content.decode("cp950", errors="ignore")
            if not date and "最後更新日" not in html:
                # 正常頁面一定有「最後更新日」；沒有＝對方給了空白頁或錯誤頁（12/31 國泰抓 100 多頁後就這樣），當作被拒
                gate_refused(host, "空白頁")
                time.sleep(2 + i * 3)
                continue
            if date and not has_date(html, date):
                return ("日期不符", [], None)
            gate_ok(host)
            return parse_page(html)
        except requests.RequestException as e:
            gate_refused(host, type(e).__name__)
            time.sleep(2 + i * 3)
    return None


def _read_json(path):
    try:
        import json
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def priority_order(codes):
    """2026/12/31 使用者選的抓取順序（抓不滿全部時，重要的先抓到；不多抓任何一頁）：
    1) 有戰、飆、地緣高手標記的股票（zhan.json、fly_tags.json 的布局／事件、tags.json、地緣高手）
    2) 金翠榜前段（5 日主力買超最大的 150 檔）和飛龍策創新高清單
    3) 當天成交金額大的
    4) 其他
    自選股存在各人的瀏覽器裡，雲端看不到，所以不在裡面。"""
    is_code = lambda c: isinstance(c, str) and re.fullmatch(r"[1-9]\d{3}", c)
    t1 = set()
    z = _read_json("data/hiwin/zhan.json") or {}
    t1 |= {c for c in (z.get("st") or {}) if is_code(c)}
    t1 |= {r.get("c") for r in (z.get("rows") or []) if isinstance(r, dict) and is_code(r.get("c"))}
    f = _read_json("data/hiwin/fly_tags.json") or {}
    for v in (f.get("lay") or {}).values():
        t1 |= {c for c in v if is_code(c)}
    t1 |= {e[1] for e in (f.get("ev") or []) if isinstance(e, list) and len(e) > 1 and is_code(e[1])}
    t = _read_json("data/hiwin/tags.json") or {}
    for v in (t.get("tags") or {}).values():
        t1 |= {c for c in v if is_code(c)}
    g = _read_json("data/geo/spec_now.json")
    if isinstance(g, dict):
        t1 |= {c for c in g if is_code(c)}
    t2 = set()
    zl = _read_json("data/zl_web.json") or {}
    rows = [r for r in (zl.get("rows") or []) if isinstance(r, dict) and r.get("s")]
    rows.sort(key=lambda r: -(r["s"][0] or 0))
    t2 |= {r["c"] for r in rows[:150] if is_code(r.get("c"))}
    hw = _read_json("data/high_web.json") or {}
    t2 |= {r.get("c") for r in (hw.get("rows") or []) if isinstance(r, dict) and is_code(r.get("c"))}
    value = {}
    try:
        paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
        df = pd.read_csv(paths[-1], usecols=["日期", "代號", "收", "成交股數"], dtype={"代號": str}, encoding="utf-8-sig")
        df = df[df["日期"] == df["日期"].max()]
        value = dict(zip(df["代號"], pd.to_numeric(df["收"], errors="coerce").fillna(0) * pd.to_numeric(df["成交股數"], errors="coerce").fillna(0)))
    except Exception:
        pass
    tier = lambda c: 0 if c in t1 else 1 if c in t2 else 2
    out = sorted(codes, key=lambda c: (tier(c), -value.get(c, 0), c))
    n1 = sum(1 for c in codes if c in t1); n2 = sum(1 for c in codes if c not in t1 and c in t2)
    print(f"抓取順序：戰／飆／地緣 {n1} 檔 → 金翠榜／創新高 {n2} 檔 → 其他 {len(codes) - n1 - n2} 檔（依成交金額大到小）", flush=True)
    return out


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


def save_net(day, nets):
    """day: YYYY/MM/DD；nets: {代號: 主力買賣超}。存 data/zl_day/YYYYMMDD.csv（代號,主力），
    每日主力買賣超流程（scraper.py）直接用這個檔，不必再去富邦／康和把同一頁抓一次。同檔已有的股票會被新抓的覆蓋。"""
    os.makedirs("data/zl_day", exist_ok=True)
    p = f"data/zl_day/{day.replace('/', '')}.csv"
    old = {}
    if os.path.exists(p):
        for line in open(p, encoding="utf-8").read().splitlines()[1:]:
            c, _, v = line.partition(",")
            if c and v:
                old[c] = v
    old.update({c: str(v) for c, v in nets.items()})
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write("代號,主力\n" + "".join(f"{c},{old[c]}\n" for c in sorted(old)))
    return len(old)


def latest_trading_day():
    """最新的交易日（價量檔最後一天，盤後股價早場 16:20 左右就有今天）。"""
    days = trading_days()
    return days[-1] if days else ""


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
    ap.add_argument("--host", default="fubon", choices=list(HOST_KEYS), help="先抓哪一家（其他家當備援）")
    ap.add_argument("--only-missing", action="store_true",
                    help="最近一日模式：今天已經存好的股票不再抓，只補缺的（全部都有就直接結束）")
    ap.add_argument("--slow-sec", type=float, default=SLOW_SEC, help="富邦中位數超過幾秒就改先抓康和（測試用可調小）")
    a = ap.parse_args()
    _state["slow_sec"] = a.slow_sec
    if a.index:
        write_index()
        return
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
    if a.only_missing and not date and not a.codes:
        day0 = latest_trading_day()
        have = set()
        if day0:
            y0, m0, d0 = day0.split("/")
            for p in glob.glob(f"data/branch/{y0}/{m0}{d0}/*.csv"):
                have |= set(pd.read_csv(p, usecols=["代號"], dtype=str, encoding="utf-8")["代號"])
            zp = f"data/zl_day/{y0}{m0}{d0}.csv"
            if os.path.exists(zp):   # 沒有主力合計的也要補抓（12/31 以前存的分點沒有這個檔）
                have &= set(pd.read_csv(zp, usecols=["代號"], dtype=str, encoding="utf-8")["代號"])
            else:
                have = set()
        before = len(codes)
        codes = [c for c in codes if c not in have]
        print(f"只補缺的：{day0} 已存 {before - len(codes)} 檔，還要抓 {len(codes)} 檔", flush=True)
        if len(codes) <= 40:
            # 剩沒幾檔多半是當天沒交易／沒資料的，不值得再去敲門
            print("缺的不到 40 檔（多半是當天沒交易的），不用再抓", flush=True)
            return
    if a.limit and not a.codes and a.limit < len(codes):
        step = len(codes) / a.limit
        codes = [codes[int(i * step)] for i in range(a.limit)]
    _state["primary"] = pick_host(HOST_KEYS[a.host])
    if not _state["primary"]:
        print("三家都試抓不成功，這一輪先不抓，交給下一輪排程", flush=True)
        return
    if not date and not a.codes:
        codes = priority_order(codes)
    print(f"本次要抓 {len(codes)} 檔，日期：{a.date or '最近一日'}，同時 {a.workers} 條線，先抓 {host_name(primary_host())}", flush=True)

    _pace["deadline"] = t0 + MAX_MINUTES * 60
    by_day = defaultdict(list)
    net_day = defaultdict(dict)
    saved_upto = defaultdict(int)   # 每 200 檔先存一次，萬一這輪被中斷，已抓到的不會白費

    def checkpoint():
        if a.dry:
            return
        for d0, rows0 in by_day.items():
            if len(rows0) > saved_upto[d0]:
                save(d0, rows0[saved_upto[d0]:])
                saved_upto[d0] = len(rows0)
            if net_day.get(d0):
                save_net(d0, net_day[d0])
    ok, empty, fail, shown, wrong = 0, 0, [], 0, 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(fetch, c, date): c for c in codes}
        for f in as_completed(futs):
            c = futs[f]
            res = f.result()
            if res is None:
                fail.append(c)
            else:
                day, rows, net = res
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
                    if net is not None:
                        net_day[day][c] = net
                    if shown < 3:   # 印幾檔出來，方便和富邦網頁對照
                        shown += 1
                        top = sorted(rows, key=lambda r: r[1] - r[2], reverse=True)
                        print(f"--- {c} {day}：讀到 {len(rows)} 個分點", flush=True)
                        print("  買超前3：" + "、".join(f"{n} {b - s:+d}" for n, b, s in top[:3]), flush=True)
                        print("  賣超前3：" + "、".join(f"{n} {b - s:+d}" for n, b, s in top[::-1][:3]), flush=True)
            n = ok + empty + len(fail)
            if n % 200 == 0:
                checkpoint()
            if n % 100 == 0:
                print(f"  進度 {n}/{len(codes)}（成功 {ok}、無資料 {empty}、失敗 {len(fail)}，已用 {time.time() - t0:.0f} 秒）", flush=True)

    for day, rows in by_day.items():
        if a.dry:
            h = hashlib.md5("\n".join(",".join(map(str, r)) for r in sorted(rows)).encode()).hexdigest()[:12]
            print(f"（試跑不存）{day}：{len({r[0] for r in rows})} 檔、{len(rows)} 列，內容指紋 {h}", flush=True)
            continue
        if len(rows) > saved_upto[day]:
            save(day, rows[saved_upto[day]:])
        if net_day.get(day):
            n = save_net(day, net_day[day])
            print(f"主力買賣超（合計買超−合計賣超）存到 data/zl_day/{day.replace('/', '')}.csv：共 {n} 檔", flush=True)
        print(f"已寫入 data/branch/{day[:4]}/{day[5:7]}{day[8:]}/：{len({r[0] for r in rows})} 檔、{len(rows)} 列", flush=True)
    if by_day and not a.dry:
        write_index()
    print(f"完成：成功 {ok}、無資料 {empty}（其中日期不符 {wrong}）、失敗 {len(fail)}，用 {time.time() - t0:.0f} 秒", flush=True)
    src = "、".join(f"{k} {v} 檔" for k, v in _state["host_count"].items())
    for host, g in _gate.items():
        if g["why"]:
            print(f"{host_name(host)} 被拒紀錄：{dict(g['why'])}", flush=True)
    if _pace["pauses"]:
        print(f"被拒時一起停過 {_pace['pauses']} 次" + ("，最後先收工" if _pace["stop"] else ""), flush=True)
    print(f"資料來源：{src or '無'}" + ("（中途因富邦太慢改先抓康和）" if _state["switched"] else ""), flush=True)
    if fail:
        print("失敗代號：", ",".join(fail[:50]))


if __name__ == "__main__":
    main()
