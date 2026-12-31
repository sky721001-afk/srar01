"""（2026/12/31 起改用 cb_official.py 櫃買官方每日檔，這支留著當備援）抓 MoneyDJ 每檔可轉債（CB）的每日行情：開、高、低、收、漲跌、漲跌幅、成交量。
CB 清單來自 data/cb_base.csv（統一 CBA 的已發行 CB 資料，欄位「債券代號」）。
結果一年一個檔，累積存在 data/cb_price_2026.csv、cb_price_2027.csv…（一檔 CB 一天一列）。
同一天重抓會覆蓋，沒抓到的 CB 不會影響其他檔。頁面是依「欄位名稱」找數字，不靠第幾列第幾欄。
"""
import glob
import os
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
from bs4 import BeautifulSoup

URL = "https://concords.moneydj.com/z/zc/zca/zca_{code}.djhtm"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
BASE = "data/cb_base.csv"
OUT = "data/cb_price_{year}.csv"
WORKERS = 5
SLEEP_SEC = 0.2
TIMEOUT = 20
RETRIES = 3
STALE_DAYS = 5               # CB 清單超過幾天沒更新就在 log 提醒（統一一週可能更新兩次，所以抓 5 天）
MAX_FAIL_RATIO = 0.3          # 失敗超過 30% 就不寫檔（多半是網站出問題，不要用殘缺的資料）
LABELS = {"開盤": "開", "最高價": "高", "最低價": "低", "收盤價": "收", "漲跌": "漲跌", "漲跌幅": "漲跌幅", "成交量": "量"}
COLS = ["日期", "債券代號", "債券名稱", "開", "高", "低", "收", "漲跌", "漲跌幅", "量"]
SAMPLE = []                   # 第一個抓不到的頁面開頭（診斷用：看是被擋、維護頁、還是改版）
CHECK_CODES = ["11011"]       # 核對用：log 會印出這幾檔的數字


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def num(s):
    s = str(s).replace(",", "").replace("%", "").replace("+", "").strip()
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else None


def parse(html, today):
    """回傳 {日期, 開, 高, 低, 收, 漲跌, 漲跌幅, 量}；頁面不對（查無資料、找不到最近交易日或收盤價）回傳 None。"""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    m = re.search(r"最近交易日\s*[:：]\s*(\d{1,2})/(\d{1,2})", text)
    if not m:
        return None
    month, day = int(m[1]), int(m[2])
    year = today.year - 1 if month > today.month + 1 else today.year     # 一月跑到十二月的資料 → 去年
    cells = [td.get_text(strip=True) for td in soup.find_all(["td", "th"])]
    vals = {}
    for i, t in enumerate(cells[:-1]):
        key = LABELS.get(t)
        if key and key not in vals:
            vals[key] = num(cells[i + 1])
    if vals.get("收") is None:
        return None
    for key in LABELS.values():        # 頁面少了某個欄位就留空白，不要讓整支程式當掉
        vals.setdefault(key, None)
    vals["日期"] = f"{year:04d}/{month:02d}/{day:02d}"
    return vals


def fetch(code, today):
    last_err = None
    for i in range(RETRIES):
        try:
            r = requests.get(URL.format(code=code), headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 200:
                row = parse(r.content.decode("cp950", errors="ignore"), today)
                if row is not None:
                    time.sleep(SLEEP_SEC)
                    return code, row, None
                last_err = "頁面沒有最近交易日或收盤價"
                if not SAMPLE:
                    txt = BeautifulSoup(r.content.decode("cp950", errors="ignore"), "html.parser").get_text(" ", strip=True)
                    SAMPLE.append(f"{code} 狀態 {r.status_code}、長度 {len(r.content)}、開頭：{txt[:200]!r}")
            else:
                last_err = f"HTTP {r.status_code}"
        except Exception as e:
            last_err = str(e)[:80]
        time.sleep(1.5 * (i + 1))
    return code, None, last_err


def load_codes():
    """回傳 {債券代號: 債券名稱}。名稱一起存進歷史，CB 下市後還看得出是哪一檔。"""
    if not os.path.exists(BASE):
        raise SystemExit(f"找不到 {BASE}（要先把統一的已發行CB資料放進 data/cb_base.csv）")
    df = pd.read_csv(BASE, dtype={"債券代號": str, "標的債券": str}, encoding="utf-8-sig").dropna(subset=["債券代號"])
    df["債券代號"] = df["債券代號"].str.strip()
    if "清單日期" in df.columns and df["清單日期"].notna().any():
        base_day = datetime.strptime(df["清單日期"].dropna().max(), "%Y/%m/%d").date()
        age = (today_tw() - base_day).days
        flag = f"⚠ 超過 {STALE_DAYS} 天沒更新，可能少了新發行的 CB，請更新 data/cb_base.csv" if age > STALE_DAYS else "OK"
        print(f"CB 清單日期 {base_day:%Y/%m/%d}（{age} 天前）：{flag}", flush=True)
    if "發行日期" in df.columns:        # 還沒發行的 CB（統一會先列出預計發行的）MoneyDJ 還沒有頁面，先略過，等發行日到了再抓
        issue = pd.to_datetime(df["發行日期"], format="%Y/%m/%d", errors="coerce").dt.date
        future = issue.notna() & (issue > today_tw())
        if future.any():
            print(f"略過 {int(future.sum())} 檔尚未發行的 CB（發行日在今天之後）", flush=True)
        df = df[~future]
    name_col = "標的債券" if "標的債券" in df.columns else None
    return {c: (str(n).strip() if name_col and pd.notna(n) else "") for c, n in zip(df["債券代號"], df[name_col] if name_col else [""] * len(df)) if c}


def save(rows):
    """rows：list of dict。依年份寫到 data/cb_price_YYYY.csv，和舊資料合併，同一天同一檔以新抓的為準。"""
    new = pd.DataFrame(rows, columns=COLS)
    info = {}
    for year, part in new.groupby(new["日期"].str[:4]):
        path = OUT.format(year=year)
        if os.path.exists(path):
            old = pd.read_csv(path, dtype={"債券代號": str}, encoding="utf-8-sig")
            part = pd.concat([old, part], ignore_index=True)
        part = part.reindex(columns=COLS)
        part = part.drop_duplicates(["日期", "債券代號"], keep="last").sort_values(["日期", "債券代號"])
        part["量"] = pd.to_numeric(part["量"], errors="coerce").round().astype("Int64")
        part.to_csv(path, index=False, encoding="utf-8-sig")
        info[year] = (path, len(part))
    return info


def main():
    os.makedirs("data", exist_ok=True)
    today = today_tw()
    names = load_codes()
    codes = sorted(names)
    print(f"CB 清單 {len(codes)} 檔，開始抓 MoneyDJ 日行情", flush=True)
    rows, fails, start = [], {}, time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(fetch, c, today) for c in codes]
        for n, f in enumerate(as_completed(futs), 1):
            code, row, err = f.result()
            if row is None:
                fails[code] = err
            else:
                rows.append({"債券代號": code, "債券名稱": names[code], **row})
            if n % 100 == 0 or n == len(codes):
                print(f"進度 {n}/{len(codes)}，已用 {int(time.time() - start)} 秒", flush=True)
    print(f"成功 {len(rows)} 檔、失敗 {len(fails)} 檔", flush=True)
    for reason, k in Counter(fails.values()).most_common():
        eg = [c for c, r in fails.items() if r == reason][:5]
        print(f"失敗原因：{reason} × {k} 檔（例：{eg}）", flush=True)
    if SAMPLE:
        print("診斷：第一個失敗頁面 → " + SAMPLE[0], flush=True)
    if len(fails) > len(codes) * MAX_FAIL_RATIO or not rows:
        raise SystemExit("失敗太多，這次不寫檔（避免用殘缺資料）")
    dates = Counter(r["日期"] for r in rows)
    print("各交易日有幾檔 CB：" + "、".join(f"{d}:{n}" for d, n in sorted(dates.items())[-5:]), flush=True)
    for r in rows:
        if r["債券代號"] in CHECK_CODES:
            print(f"核對 {r['債券代號']} {r['債券名稱']}（{r['日期']}）：開 {r['開']}、高 {r['高']}、低 {r['低']}、收 {r['收']}、漲跌 {r['漲跌']}、漲跌幅 {r['漲跌幅']}%、量 {r['量']}", flush=True)
    for year, (path, n) in save(rows).items():
        print(f"已寫入 {path}：累計 {n} 列", flush=True)


if __name__ == "__main__":
    main()
