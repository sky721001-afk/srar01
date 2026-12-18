"""抓取富邦「所屬產業」（細產業），存成：
  data/industry.csv       一檔一列：代號、主產業（第一個）、產業數、所屬產業（全部，用「｜」串起來）
  data/industry_long.csv  一檔一個產業一列：代號、順序（1 = 富邦列在最前面）、產業
產業分類很少變，每週全部重抓一次（industry.yml）；每天收盤後用 --new 只補新上市的（themes.yml）。
抓失敗的股票，沿用上次的資料，不會被清空。
"""
import glob
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests
from bs4 import BeautifulSoup

URL = "https://fubon-ebrokerdj.fbs.com.tw/Z/ZC/ZCS/ZCS_{code}.djhtm"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
OUT_WIDE = "data/industry.csv"
OUT_LONG = "data/industry_long.csv"
WORKERS = 5
SLEEP_SEC = 0.3
TIMEOUT = 20
RETRIES = 3
MAX_FAIL_RATIO = 0.2     # 失敗超過 20%，就不覆蓋舊檔
JOIN = "｜"


def get_codes():
    """股票清單：優先用價量檔最新一天的代號，沒有就用 netbuy_summary.csv。"""
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    codes = set()
    if paths:
        df = pd.read_csv(paths[-1], dtype={"代號": str}, usecols=["日期", "代號"], encoding="utf-8-sig")
        codes = set(df[df["日期"] == df["日期"].max()]["代號"])
    if os.path.exists("data/netbuy_summary.csv"):     # 最後一天沒成交（停牌、處置）的也要補產業
        codes |= set(pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig")["代號"])
    return sorted(c for c in codes if re.fullmatch(r"\d{4}", c) and c >= "1101")


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    for td in soup.find_all(["td", "th"]):
        if td.get_text(strip=True) == "所屬產業":
            nxt = td.find_next_sibling(["td", "th"])
            if nxt is not None:
                text = nxt.get_text(" ", strip=True)
                parts, seen = [], set()
                for p in re.split(r"[，,、]", text):
                    p = p.strip()
                    if p and p not in seen:
                        seen.add(p)
                        parts.append(p)
                return parts
    return None     # 找不到「所屬產業」這一格 = 頁面結構不對，視為失敗


def fetch(code):
    last_err = None
    for i in range(RETRIES):
        try:
            r = requests.get(URL.format(code=code), headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 200:
                html = r.content.decode("cp950", errors="ignore")
                parts = parse(html)
                if parts is not None:
                    time.sleep(SLEEP_SEC)
                    return code, parts, None
                last_err = "頁面沒有「所屬產業」"
            else:
                last_err = f"HTTP {r.status_code}"
        except Exception as e:
            last_err = str(e)[:80]
        time.sleep(1.5 * (i + 1))
    return code, None, last_err


def load_old():
    if os.path.exists(OUT_LONG):
        old = pd.read_csv(OUT_LONG, dtype={"代號": str}, encoding="utf-8-sig")
        return {c: g.sort_values("順序")["產業"].tolist() for c, g in old.groupby("代號")}
    return {}


def main():
    import sys
    codes = get_codes()
    old = load_old()
    only_new = "--new" in sys.argv      # 每天收盤後：只補新上市（還沒有產業）的股票，舊的全部照留
    if only_new:
        codes = [c for c in codes if c not in old]
        if not codes:
            print("沒有新股票要補產業", flush=True)
            return
    print(f"要抓 {len(codes)} 檔", flush=True)
    result, failed = {}, {}
    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(fetch, c) for c in codes]
        for f in as_completed(futs):
            code, parts, err = f.result()
            done += 1
            if parts is None:
                failed[code] = err
            else:
                result[code] = parts
            if done % 200 == 0:
                print(f"進度 {done}/{len(codes)}（失敗 {len(failed)}）", flush=True)
    print(f"完成：成功 {len(result)} 檔、失敗 {len(failed)} 檔", flush=True)
    for c, e in list(failed.items())[:15]:
        print(f"  失敗 {c}：{e}", flush=True)
    if len(failed) > len(codes) * MAX_FAIL_RATIO:
        print("失敗太多，這次不覆蓋舊檔", flush=True)
        raise SystemExit(1)
    for c in failed:                    # 失敗的沿用上次
        if c in old:
            result[c] = old[c]
    if only_new:
        result = {**old, **result}
    wide, long_rows = [], []
    for c in sorted(result):
        parts = result[c]
        wide.append([c, parts[0] if parts else "", len(parts), JOIN.join(parts)])
        for i, p in enumerate(parts, 1):
            long_rows.append([c, i, p])
    os.makedirs("data", exist_ok=True)
    pd.DataFrame(wide, columns=["代號", "主產業", "產業數", "所屬產業"]).to_csv(OUT_WIDE, index=False, encoding="utf-8-sig")
    pd.DataFrame(long_rows, columns=["代號", "順序", "產業"]).to_csv(OUT_LONG, index=False, encoding="utf-8-sig")
    n = pd.Series([len(result[c]) for c in result])
    print(f"已寫入 {OUT_WIDE}：{len(wide)} 檔（沒有任何產業的 {int((n == 0).sum())} 檔）；{OUT_LONG}：{len(long_rows)} 列", flush=True)
    print(f"每檔產業數：平均 {n.mean():.1f}、最多 {int(n.max())}、超過 5 個的有 {int((n > 5).sum())} 檔", flush=True)
    print("標籤最多的前 10 個產業：", dict(pd.Series([p for c in result for p in result[c]]).value_counts().head(10)), flush=True)


if __name__ == "__main__":
    main()
