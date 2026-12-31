"""（2026/12/31 起改用 margin_official.py 官方版，這支留著當備援）融資融券：全部上市櫃股票（股票清單同 revenue.py：最新 data/price_YYYY.csv 的 4 碼個股，約 2000 檔），富邦 zcn 頁，每檔近 40 個交易日。
用法：
  python margin.py                  抓全部股票
  python margin.py --limit 20       只抽 20 檔試跑
  python margin.py --codes 6715,2330  只抓這幾檔
輸出：data/margin_YYYYMM.csv（每個月一檔，避免單檔太大；同日同股只留最新一筆，會一直累計）
欄位：日期(YYYY-MM-DD), 代號, 融資買進, 融資賣出, 融資現償, 融資餘額, 融資增減, 融資限額, 融資使用率(%),
      融券賣出, 融券買進, 券償, 融券餘額, 融券增減, 券資比(%), 資券相抵　（單位：張）
"""
import argparse, glob, os, random, re, time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests
from bs4 import BeautifulSoup

URL = "https://fubon-ebrokerdj.fbs.com.tw/z/zc/zcn/zcn.djhtm?a={code}&b=4"      # b=4：近 40 日
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["日期", "代號", "融資買進", "融資賣出", "融資現償", "融資餘額", "融資增減", "融資限額", "融資使用率",
        "融券賣出", "融券買進", "券償", "融券餘額", "融券增減", "券資比", "資券相抵"]
WORKERS = 4
DELAY = (0.1, 0.4)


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
        if len(cells) != 15 or not re.fullmatch(r"\d{2,3}/\d{2}/\d{2}", cells[0]):
            continue
        y, m, d = cells[0].split("/")
        date = f"{int(y) + 1911}-{m}-{d}"
        v = [num(c) for c in cells[1:]]
        out.append(dict(zip(COLS, [date, code] + v)))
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


def out_path(ym):
    return f"data/margin_{ym}.csv"


def save(new_rows):
    """只讀寫這批資料碰到的月份檔，每個月一檔。"""
    if not new_rows:
        return
    new = pd.DataFrame(new_rows, columns=COLS)
    new["月"] = new["日期"].str[:7].str.replace("-", "")
    os.makedirs("data", exist_ok=True)
    for ym, g in new.groupby("月"):
        g = g.drop(columns="月")
        p = out_path(ym)
        if os.path.exists(p):
            g = pd.concat([pd.read_csv(p, dtype={"日期": str, "代號": str}, encoding="utf-8-sig"), g], ignore_index=True)
        g = g.drop_duplicates(["日期", "代號"], keep="last").sort_values(["日期", "代號"])
        g.to_csv(p, index=False, encoding="utf-8-sig")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--codes", default="")
    a = ap.parse_args()
    t0 = time.time()
    codes = [c.strip() for c in a.codes.split(",") if c.strip()] if a.codes else stock_codes()
    if a.limit and not a.codes and a.limit < len(codes):
        step = len(codes) / a.limit
        codes = [codes[int(i * step)] for i in range(a.limit)]
    print(f"本次要抓 {len(codes)} 檔")

    rows, ok, empty, fail = [], 0, 0, []
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(fetch, c): c for c in codes}
        for f in as_completed(futs):
            c = futs[f]
            r = f.result()
            if r is None:
                fail.append(c)
            elif not r:
                empty += 1
            else:
                ok += 1
                rows.extend(r)
            n = ok + empty + len(fail)
            if n % 100 == 0:
                print(f"  進度 {n}/{len(codes)}（成功 {ok}、無資料 {empty}、失敗 {len(fail)}）", flush=True)
            if rows and n % 500 == 0:
                save(rows); rows = []
    save(rows)
    last = max((r["日期"] for r in rows), default="（最後一批）")
    print(f"完成：成功 {ok}、無資料 {empty}、失敗 {len(fail)}，最新交易日 {last}，用 {time.time() - t0:.0f} 秒")
    if fail:
        print("失敗代號：", ",".join(fail))


if __name__ == "__main__":
    main()
