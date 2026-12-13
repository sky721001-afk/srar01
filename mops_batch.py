"""內部人持股異動：全市場批次抓取（一個月一輪），存成年度檔 data/insider_YYYY.csv。
用法：
  python mops_batch.py                 抓「上個月」全部股票（沒抓過的才抓，可續跑）
  python mops_batch.py --ym 11510      指定民國年月
  python mops_batch.py --limit 30      只抽 30 檔（均勻分布，含上櫃）先試跑
  python mops_batch.py --refresh       已抓過的也重抓（補晚申報的資料）
輸出欄位：資料年月, 代號, 統計買賣超, 私募, 設質, 董事長, 總經理, 財務主管, 原始列數, 狀態（單位：張）
"""
import argparse, glob, os, random, re, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

import pandas as pd

from collections import deque

from mops_insider import Blocked, fetch_page, parse_page, summarize

COLS = ["資料年月", "代號", "統計買賣超", "私募", "設質", "董事長", "總經理", "財務主管", "原始列數", "狀態"]
DELAY = (1.5, 3.0)          # 每檔之間隨機等待秒數（單執行緒，慢慢抓比較不會被擋）
COOLDOWNS = [180, 300, 600, 600, 900, 900]   # 被擋時依序等待的秒數，全部用完仍被擋就先存檔結束
SAVE_EVERY = 150


def today_tw():
    return (datetime.now(timezone.utc) + timedelta(hours=8)).date()


def default_ym():
    d = today_tw()
    y, m = (d.year - 1, 12) if d.month == 1 else (d.year, d.month - 1)
    return f"{y - 1911}{m:02d}"


def out_path(ym):
    return f"data/insider_{int(ym[:-2]) + 1911}.csv"


# 不用抓的股票：金控股（內部人資料用不到，MOPS 對它們回應也不穩）
EXCLUDE = {"2880", "2881", "2882", "2883", "2884", "2885", "2886", "2887", "2889", "2890", "2891", "2892", "5880"}


def stock_codes():
    """股票代號清單：從價量檔取最近出現過的 4 碼個股（1xxx~9xxx，排除 00xx 的 ETF）。"""
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        raise SystemExit("找不到 data/price_*.csv，沒有股票清單")
    df = pd.read_csv(paths[-1], usecols=["代號"], dtype=str, encoding="utf-8-sig")
    codes = sorted({c.strip() for c in df["代號"].dropna() if re.fullmatch(r"[1-9]\d{3}", c.strip()) and c.strip() not in EXCLUDE})
    return codes


def load_out(ym):
    p = out_path(ym)
    if os.path.exists(p):
        return pd.read_csv(p, dtype={"資料年月": str, "代號": str}, encoding="utf-8-sig")
    return pd.DataFrame(columns=COLS)


def save_out(ym, new_rows):
    if not new_rows:
        return
    old = load_out(ym)
    add = pd.DataFrame(new_rows, columns=COLS)
    key = set(zip(add["資料年月"], add["代號"]))
    old = old[[k not in key for k in zip(old["資料年月"], old["代號"])]]
    allr = pd.concat([old, add], ignore_index=True).sort_values(["資料年月", "代號"])
    os.makedirs("data", exist_ok=True)
    allr.to_csv(out_path(ym), index=False, encoding="utf-8-sig")


def work(code, ym):
    time.sleep(random.uniform(*DELAY))
    try:
        html = fetch_page(code, int(ym[:-2]), int(ym[-2:]))
    except Blocked as e:
        return code, None, "BLOCKED"
    if html is None:
        return code, None, "連線失敗"
    page_ym, rows = parse_page(html)
    if page_ym and page_ym != ym:
        return code, None, f"頁面年月{page_ym}≠{ym}"
    if not rows:
        return code, dict(zip(COLS, [ym, code, 0, 0, 0, 0, 0, 0, 0, "無資料"])), ""
    res, n_raw, _ = summarize(rows)
    r = [ym, code] + [round(res[c], 3) for c in ["統計買賣超", "私募", "設質", "董事長", "總經理", "財務主管"]] + [n_raw, "ok"]
    return code, dict(zip(COLS, r)), ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ym", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--codes", default="", help="只重抓這幾檔（逗號隔開，會覆蓋舊結果）")
    ap.add_argument("--max-minutes", type=float, default=300, help="超過這個分鐘數就存檔收工（工作流程上限 330 分鐘）")
    a = ap.parse_args()
    ym = a.ym.strip() or default_ym()
    if not re.fullmatch(r"\d{5}", ym):
        raise SystemExit(f"資料年月格式要像 11510，收到：{ym!r}")
    codes = stock_codes()
    print(f"資料年月 {ym}：股票清單 {len(codes)} 檔", flush=True)
    if a.limit and a.limit < len(codes):
        step = len(codes) / a.limit
        codes = [codes[int(i * step)] for i in range(a.limit)]
        print(f"試跑：均勻抽 {len(codes)} 檔（{codes[0]} … {codes[-1]}）", flush=True)
    if a.codes.strip():
        codes = [c.strip() for c in a.codes.split(",") if c.strip()]
        a.refresh = True
        print(f"只重抓指定的 {len(codes)} 檔：{','.join(codes)}", flush=True)
    if not a.refresh:
        done = load_out(ym)
        done = set(done.loc[done["資料年月"] == ym, "代號"])
        todo = [c for c in codes if c not in done]
        print(f"已抓過 {len(codes) - len(todo)} 檔，這次要抓 {len(todo)} 檔", flush=True)
    else:
        todo = codes
    if not todo:
        print("沒有需要抓的，結束", flush=True)
        return
    t0 = time.time()
    buf, fails, n_ok, n_empty = [], [], 0, 0
    queue, blocks, k, aborted = deque(todo), 0, 0, False
    while queue:
        if time.time() - t0 > a.max_minutes * 60:
            print(f"⏱ 已跑滿 {a.max_minutes:.0f} 分鐘，先存檔收工；還剩 {len(queue)} 檔，再跑一次會接著抓", flush=True)
            aborted = True
            break
        code = queue.popleft()
        code, row, err = work(code, ym)
        if err == "BLOCKED":
            queue.appendleft(code)
            if blocks >= len(COOLDOWNS):
                print("⚠ 一直被網站擋住，先存檔結束；過一陣子（或隔天）再跑一次會從這裡接著抓", flush=True)
                aborted = True
                break
            wait = COOLDOWNS[blocks]
            if time.time() - t0 + wait > a.max_minutes * 60:
                wait = max(0, a.max_minutes * 60 - (time.time() - t0))
            blocks += 1
            save_out(ym, buf)
            buf = []
            print(f"  被擋（{code}），已完成 {k} 檔，休息 {wait} 秒後再試（第 {blocks} 次）", flush=True)
            time.sleep(wait)
            continue
        blocks = 0
        k += 1
        if row is None:
            fails.append((code, err))
        else:
            buf.append(row)
            n_ok += row["狀態"] == "ok"
            n_empty += row["狀態"] == "無資料"
        if len(buf) >= SAVE_EVERY:
            save_out(ym, buf)
            buf = []
        if k % 100 == 0 or not queue:
            print(f"進度 {k}/{len(todo)}，已用 {time.time() - t0:.0f} 秒；成功 {n_ok}、無資料 {n_empty}、失敗 {len(fails)}", flush=True)
    save_out(ym, buf)
    print(f"完成：成功 {n_ok}、無資料 {n_empty}、失敗 {len(fails)}，用 {time.time() - t0:.0f} 秒 → {out_path(ym)}", flush=True)
    if fails:
        print("失敗的股票（重跑一次會自動補）：" + "、".join(f"{c}({e})" for c, e in fails[:30]) + (" …" if len(fails) > 30 else ""), flush=True)
    if len(fails) > 0.3 * len(todo):
        print("⚠ 失敗超過 30%，可能被擋或網站異常，請查看上面的訊息", flush=True)
    d = load_out(ym)
    t = d[d["代號"] == "1101"]
    if len(t):
        print("核對 1101 台泥：" + str(t.iloc[0].to_dict()), flush=True)


if __name__ == "__main__":
    main()
