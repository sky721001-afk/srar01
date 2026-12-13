"""公司互動裡的「被投資」（誰投資這家公司，例如 6913 鴻呈被 2395 研華投資）：全部上市櫃股票，富邦 ZC00 頁，每檔一頁。
股票清單同 margin.py：最新 data/price_YYYY.csv 的 4 碼個股，約 2000 檔。
用法：
  python relations.py                  抓全部股票 → data/relations.csv（整份重寫）
  python relations.py --limit 20       只抽 20 檔試跑 → data/relations_test.csv
  python relations.py --codes 6913,2330  只抓這幾檔 → data/relations_test.csv
輸出欄位：代號, 名稱, 關係, 對象代號, 對象名稱, 類型
  關係：只留「被投資」（網頁上其他格：供應商、競爭者、客戶、轉投資、策略聯盟都不要）
  類型：台股（有 4 碼代號）／外股（有代號但是國外，例如 8159.HK）／無代號（只有名稱，例如 DIC Group）
"""
import argparse, glob, os, random, re, time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests

URL = "https://fubon-ebrokerdj.fbs.com.tw/Z/ZC/ZC0/ZC00/ZC00_{code}.djhtm"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["代號", "名稱", "關係", "對象代號", "對象名稱", "類型"]
LABELS = ["供應商", "競爭者", "客戶", "轉投資", "被投資", "策略聯盟"]      # 網頁裡的順序：上排 3 格、下排 3 格
KEEP = {"被投資"}                                                       # 只留這個
WORKERS = 4
DELAY = (0.1, 0.4)

CELL = re.compile(r'<td[^>]*class="t3t1"[^>]*>(.*?)</td>', re.S | re.I)
STK = re.compile(r"GenLink2stk\('([A-Za-z]*)(\d{4}[A-Za-z]?)'\s*,\s*'([^']*)'\)")
LINK = re.compile(r'<a [^>]*href="[^"]*[?&]a=([^"&]+)"[^>]*>(.*?)</a>', re.S | re.I)
TITLE = re.compile(r'class="t10"[^>]*>\s*(.*?)\((\w+)\)公司互動', re.S)


def stock_codes():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        raise SystemExit("找不到 data/price_*.csv，沒有股票清單")
    df = pd.read_csv(paths[-1], usecols=["代號"], dtype=str, encoding="utf-8-sig")
    return sorted({c.strip() for c in df["代號"].dropna() if re.fullmatch(r"[1-9]\d{3}", c.strip())})


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s).replace("&nbsp;", " ")).strip()


def parse_page(html, code):
    """回傳 (rows, status)；status：ok／empty（沒有互動表）／format（格式不對）。"""
    cells = CELL.findall(html)
    if not cells:
        return [], "empty"
    if len(cells) != 6:
        return [], "format"
    t = TITLE.search(html)
    name = clean(t.group(1)) if t else ""
    rows = []
    for label, cell in zip(LABELS, cells):
        if label not in KEEP:
            continue
        for blk in cell.split('<div class="t3t1">')[1:]:
            m = STK.search(blk)
            if m:
                rows.append([code, name, label, m.group(2), m.group(3).strip(), "台股"])
                continue
            m = LINK.search(blk)
            if m:
                rows.append([code, name, label, m.group(1).strip(), clean(m.group(2)), "外股"])
                continue
            text = clean(blk)
            if text:
                rows.append([code, name, label, "", text, "無代號"])
    return rows, "ok"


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--codes", default="")
    a = ap.parse_args()
    t0 = time.time()
    codes = [c.strip() for c in a.codes.split(",") if c.strip()] if a.codes else stock_codes()
    test = bool(a.codes) or bool(a.limit)
    if a.limit and not a.codes and a.limit < len(codes):
        step = len(codes) / a.limit
        codes = [codes[int(i * step)] for i in range(a.limit)]
    print(f"本次要抓 {len(codes)} 檔（{'試跑' if test else '全部'}）", flush=True)

    rows, ok, empty, bad, fail = [], 0, 0, [], []
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(fetch, c): c for c in codes}
        for f in as_completed(futs):
            c = futs[f]
            r = f.result()
            if r is None:
                fail.append(c)
            else:
                data, status = r
                if status == "ok":
                    ok += 1
                    rows.extend(data)
                elif status == "empty":
                    empty += 1
                else:
                    bad.append(c)
            n = ok + empty + len(bad) + len(fail)
            if n % 100 == 0:
                print(f"  進度 {n}/{len(codes)}（成功 {ok}、無互動表 {empty}、格式異常 {len(bad)}、失敗 {len(fail)}）", flush=True)

    df = pd.DataFrame(rows, columns=COLS).sort_values(["代號", "關係", "對象代號", "對象名稱"]).reset_index(drop=True)
    os.makedirs("data", exist_ok=True)
    path = "data/relations_test.csv" if test else "data/relations.csv"
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"完成：成功 {ok}、無互動表 {empty}、格式異常 {len(bad)}、失敗 {len(fail)}，共 {len(df)} 筆關係，寫入 {path}，用 {time.time() - t0:.0f} 秒")
    if len(df):
        print("各關係筆數：", df["關係"].value_counts().to_dict())
        print("類型：", df["類型"].value_counts().to_dict())
    if bad:
        print("格式異常代號：", ",".join(bad[:30]))
    if fail:
        print("失敗代號：", ",".join(fail[:30]))
    if len(df):
        print("--- 前 15 筆 ---")
        print(df.head(15).to_string(index=False))


if __name__ == "__main__":
    main()
