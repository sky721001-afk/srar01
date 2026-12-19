"""（舊版備份，已改用 mops_revenue.py 公開資訊觀測站）月營收：全市場批次抓取（富邦 zch 頁，一檔一頁，含近 48 個月歷史），存成年度檔 data/revenue_YYYY.csv。
用法：
  python revenue.py                 抓全部股票（已有 40 個月以上歷史的跳過，可續跑）
  python revenue.py --limit 20      只抽 20 檔（均勻分布）先試跑
  python revenue.py --refresh       全部重抓（每月更新用）
  python revenue.py --codes 2330,2317   只抓這幾檔
輸出欄位：資料年月(民國,如11511), 代號, 營收, 月增率, 去年同期營收, 年增率, 累計營收, 累計年增率
單位：營收為仟元；增率為百分比數字（例 -4.26 代表 -4.26%）。
"""
import argparse, glob, os, random, re, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
from bs4 import BeautifulSoup

URL = "https://fubon-ebrokerdj.fbs.com.tw/z/zc/zch/zch_{code}.djhtm"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["資料年月", "代號", "營收", "月增率", "去年同期營收", "年增率", "累計營收", "累計年增率"]
WORKERS = 4
DELAY = (0.1, 0.4)
SAVE_EVERY = 200
FULL_MONTHS = 40        # 已有這麼多個月歷史的股票，視為補齊，續跑時跳過


def stock_codes():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        raise SystemExit("找不到 data/price_*.csv，沒有股票清單")
    df = pd.read_csv(paths[-1], usecols=["代號"], dtype=str, encoding="utf-8-sig")
    return sorted({c.strip() for c in df["代號"].dropna() if re.fullmatch(r"[1-9]\d{3}", c.strip())})


def num(s):
    s = s.replace(",", "").replace("%", "").strip()
    if s in ("", "-", "--", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_page(html, code):
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for tr in soup.find_all("tr"):
        cells = [c.get_text(strip=True) for c in tr.find_all(["td", "th"])]
        cells = [c for c in cells if c != ""]
        if not cells or not re.fullmatch(r"\d{2,3}/\d{1,2}", cells[0]):
            continue
        y, m = cells[0].split("/")
        ym = f"{int(y)}{int(m):02d}"
        rest = cells[1:]
        pct = [c for c in rest if c.endswith("%")]
        nonpct = [c for c in rest if not c.endswith("%")]
        if len(rest) == 6 and len(pct) == 3 and len(nonpct) == 3:       # 完整 7 欄
            rev, last, cum = nonpct
            mom, yoy, cyoy = pct
        elif nonpct:                                                       # 早期少了去年同期/年增率
            rev = nonpct[0]
            cum = nonpct[-1] if len(nonpct) >= 2 else None
            last = None
            mom = pct[0] if pct else None
            yoy = cyoy = None
        else:
            continue
        out.append({"資料年月": ym, "代號": code, "營收": num(rev),
                    "月增率": num(mom) if mom else None,
                    "去年同期營收": num(last) if last else None,
                    "年增率": num(yoy) if yoy else None,
                    "累計營收": num(cum) if cum else None,
                    "累計年增率": num(cyoy) if cyoy else None})
    return out


def fetch(code):
    time.sleep(random.uniform(*DELAY))
    for i in range(3):
        try:
            r = requests.get(URL.format(code=code), headers=HEADERS, timeout=30)
            if r.status_code != 200:
                time.sleep(2 + i * 3)
                continue
            return parse_page(r.content.decode("cp950", errors="ignore"), code)
        except requests.RequestException:
            time.sleep(2 + i * 3)
    return None


def out_path(year):
    return f"data/revenue_fubon/revenue_{year}.csv"


def load_all():
    frames = []
    for p in glob.glob("data/revenue_fubon/revenue_*.csv"):
        if re.fullmatch(r"revenue_\d{4}\.csv", os.path.basename(p)):
            frames.append(pd.read_csv(p, dtype={"資料年月": str, "代號": str}, encoding="utf-8-sig"))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLS)


def save(new_rows):
    if not new_rows:
        return
    allr = pd.concat([load_all(), pd.DataFrame(new_rows, columns=COLS)], ignore_index=True)
    allr = allr.drop_duplicates(["資料年月", "代號"], keep="last").sort_values(["資料年月", "代號"])
    os.makedirs("data/revenue_fubon", exist_ok=True)
    allr["年"] = allr["資料年月"].str[:-2].astype(int) + 1911
    for y, g in allr.groupby("年"):
        g.drop(columns="年").to_csv(out_path(y), index=False, encoding="utf-8-sig")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--codes", default="")
    ap.add_argument("--max-minutes", type=float, default=300)
    a = ap.parse_args()
    t0 = time.time()

    codes = [c.strip() for c in a.codes.split(",") if c.strip()] if a.codes else stock_codes()
    if a.limit and not a.codes and a.limit < len(codes):
        step = len(codes) / a.limit
        codes = [codes[int(i * step)] for i in range(a.limit)]
    if not a.refresh and not a.codes:
        have = load_all().groupby("代號").size()
        done = set(have[have >= FULL_MONTHS].index)
        codes = [c for c in codes if c not in done]
    print(f"本次要抓 {len(codes)} 檔")

    rows, ok, fail, empty = [], 0, [], 0
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {}
        it = iter(codes)
        stop = False
        for c in it:
            futs[ex.submit(fetch, c)] = c
            if len(futs) >= WORKERS * 3:
                break
        while futs:
            for f in as_completed(list(futs)):
                c = futs.pop(f)
                r = f.result()
                if r is None:
                    fail.append(c)
                elif not r:
                    empty += 1
                else:
                    ok += 1
                    rows.extend(r)
                n = ok + empty + len(fail)
                if n % 50 == 0:
                    print(f"  進度 {n}/{len(codes)}（成功 {ok}、無資料 {empty}、失敗 {len(fail)}）", flush=True)
                if rows and n % SAVE_EVERY == 0:
                    save(rows); rows = []
                if (time.time() - t0) / 60 > a.max_minutes:
                    stop = True
                if not stop:
                    nxt = next(it, None)
                    if nxt:
                        futs[ex.submit(fetch, nxt)] = nxt
                break
            if stop and not futs:
                break
    save(rows)
    print(f"完成：成功 {ok}、無資料 {empty}、失敗 {len(fail)}")
    if fail:
        print("失敗代號：", ",".join(fail[:60]), "..." if len(fail) > 60 else "")
    if stop:
        print("已達時間上限，先存檔結束；再跑一次會接著補。")


if __name__ == "__main__":
    main()
