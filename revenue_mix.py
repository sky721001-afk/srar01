"""抓富邦「基本資料」頁的「營收比重」（公司自己寫的產品比重，例如：錫棒,錫球及錫絲66.96%、錫膏22.17%、其他10.60% (2025年)）。
存成 data/revenue_mix.csv：代號、營收比重（原文）、年度。
這是公司自己的產品名稱，各家寫法不同，只拿來「滑過看」和給核心分類建議參考，不拿來算熱度。
一年才變一次，每週跟所屬產業一起跑（見 .github/workflows/industry.yml）。
富邦抓不到的改用康和（同一套 MoneyDJ 頁面）；兩邊都失敗的沿用上次，不會被清空。
"""
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests
from bs4 import BeautifulSoup

from industry import get_codes

URLS = ["https://fubon-ebrokerdj.fbs.com.tw/z/zc/zca/zca_{code}.djhtm",
        "https://concords.moneydj.com/z/zc/zca/zca_{code}.djhtm"]
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
OUT = "data/revenue_mix.csv"
WORKERS = 5
SLEEP_SEC = 0.3
TIMEOUT = 20
RETRIES = 2
MAX_FAIL_RATIO = 0.2      # 失敗超過 20%，就不覆蓋舊檔
SAMPLE = []               # 第一個看不懂的頁面開頭（診斷用）


def parse(html):
    """回傳營收比重原文（沒有這一格的公司回傳空字串）；頁面不像基本資料頁回傳 None。"""
    soup = BeautifulSoup(html, "html.parser")
    for td in soup.find_all(["td", "th"]):
        if td.get_text(strip=True) == "營收比重":
            nxt = td.find_next_sibling(["td", "th"])
            if nxt is not None:
                return re.sub(r"\s+", " ", nxt.get_text(" ", strip=True)).strip()
    text = soup.get_text(" ", strip=True)
    if "董事長" in text or "公司名稱" in text:      # 是基本資料頁，只是沒寫營收比重
        return ""
    return None


def fetch(code):
    last_err = None
    for url in URLS:
        for i in range(RETRIES):
            try:
                r = requests.get(url.format(code=code), headers=HEADERS, timeout=TIMEOUT)
                if r.status_code == 200:
                    html = r.content.decode("cp950", errors="ignore")
                    mix = parse(html)
                    if mix is not None:
                        time.sleep(SLEEP_SEC)
                        return code, mix, None
                    last_err = "頁面沒有營收比重"
                    if not SAMPLE:
                        SAMPLE.append(f"{code} {url.split('/')[2]} 長度 {len(r.content)}：{BeautifulSoup(html, 'html.parser').get_text(' ', strip=True)[:160]!r}")
                else:
                    last_err = f"HTTP {r.status_code}"
            except Exception as e:
                last_err = str(e)[:80]
            time.sleep(1.5 * (i + 1))
    return code, None, last_err


def year_of(mix):
    m = re.search(r"\((\d{4})年\)\s*$", mix or "")
    return int(m[1]) if m else None


def main():
    codes = get_codes()
    print(f"要抓 {len(codes)} 檔的營收比重", flush=True)
    old = {}
    if os.path.exists(OUT):
        o = pd.read_csv(OUT, dtype={"代號": str}, encoding="utf-8-sig", keep_default_na=False)
        old = dict(zip(o["代號"], o["營收比重"]))
    result, failed, done = {}, {}, 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for f in as_completed([ex.submit(fetch, c) for c in codes]):
            code, mix, err = f.result()
            done += 1
            if mix is None:
                failed[code] = err
            else:
                result[code] = mix
            if done % 200 == 0:
                print(f"進度 {done}/{len(codes)}（失敗 {len(failed)}）", flush=True)
    print(f"完成：成功 {len(result)} 檔、失敗 {len(failed)} 檔", flush=True)
    for c, e in list(failed.items())[:15]:
        print(f"  失敗 {c}：{e}", flush=True)
    if SAMPLE:
        print("看不懂的頁面：", SAMPLE[0], flush=True)
    if len(failed) > len(codes) * MAX_FAIL_RATIO:
        print("失敗太多，這次不覆蓋舊檔", flush=True)
        raise SystemExit(1)
    for c in failed:
        if c in old:
            result[c] = old[c]
    rows = [[c, result[c], year_of(result[c])] for c in sorted(result)]
    df = pd.DataFrame(rows, columns=["代號", "營收比重", "年度"])
    df["年度"] = df["年度"].astype("Int64")
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    empty = sum(1 for r in rows if not r[1])
    print(f"已寫入 {OUT}：{len(rows)} 檔（沒寫營收比重的 {empty} 檔）；年度分布 {df['年度'].value_counts().to_dict()}", flush=True)
    for c in ["3305", "2330", "6708"]:
        if c in result:
            print(f"  {c}：{result[c]}", flush=True)


if __name__ == "__main__":
    main()
