"""內部人逐人資料（公開資訊觀測站 ajax_query6_1）：每檔每月抓一次，只存「有異動」的人，供內部人頁、經理人戰績表、籌碼K 共用。

輸出（每個申報月份一組，月份用民國年月，例如 11511）：
  data/insider_p/11511.csv       有異動的每一列（買賣、其它原因、私募、信託、設質/解質任一不是 0）
      代號, 序(頁面第幾列), 身份別, 姓名, 種類(普通股/特別股), 頭, 頭身份, 集中增, 其它增, 私募增, 信託增, 設質,
      集中減, 其它減, 私募減, 信託減, 解質, 月底持股, 月底設質     （單位：股）
      「頭」＝這一列屬於誰：本人列是自己；配偶及未成年子女、利用他人名義的列是上面那位本人（頁面依人分組排列）。
      同一個帳戶在不同身份別會重複出現，這裡照頁面原樣存，歸戶時（insider_web.py）再去重合併。
  data/insider_p/11511_done.csv  這個月抓過哪些股票：代號, 列數, 異動列數, 市場, 狀態（ok / 無資料）
用法：
  python insider_people.py --ym 11511,11510            指定月份（只抓還沒抓過的股票，可續跑）
  python insider_people.py --ym 11511 --limit 40       均勻抽 40 檔試跑
  python insider_people.py --plan 36 --chunk 3         印出最近 36 個月裡還沒抓完的月份，每 3 個一組（給 GitHub 平行跑用）
速度：單執行緒、每檔間隔約 1 秒（實測 2026-12-17：這樣連抓 160 檔沒被擋；3 條同時抓 49 檔就被擋），一個月全部約 1.5 小時。
"""
import argparse, glob, json, os, random, re, sys, time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import urllib3

urllib3.disable_warnings()
URL = "https://mopsov.twse.com.tw/mops/web/ajax_query6_1"
REFERER = "https://mopsov.twse.com.tw/mops/web/query6_1"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
OUT = "data/insider_p"
COLS = ["代號", "序", "身份別", "姓名", "種類", "頭", "頭身份", "集中增", "其它增", "私募增", "信託增", "設質",
        "集中減", "其它減", "私募減", "信託減", "解質", "月底持股", "月底設質"]
DONE_COLS = ["代號", "列數", "異動列數", "市場", "狀態"]
GAP = (0.8, 1.3)                              # 每檔之間等待秒數
COOLDOWNS = [120, 300, 600, 900, 900, 1200]   # 被擋時依序休息的秒數
EXCLUDE = {"2880", "2881", "2882", "2883", "2884", "2885", "2886", "2887", "2889", "2890", "2891", "2892", "5880"}
S = requests.Session()


class Blocked(Exception):
    pass


def tw_now():
    return datetime.now(timezone.utc) + timedelta(hours=8)


def latest_ym():
    """已公布的最新申報月份：每月 15 日前公司申報上個月，所以 16 日（含）以後才算上個月，之前算上上個月。"""
    d = tw_now()
    back = 1 if d.day >= 16 else 2
    y, m = d.year, d.month - back
    while m <= 0:
        y, m = y - 1, m + 12
    return f"{y - 1911}{m:02d}"


def ym_add(ym, k):
    y, m = int(ym[:-2]), int(ym[-2:])
    i = y * 12 + (m - 1) + k
    return f"{i // 12}{i % 12 + 1:02d}"


def fetch(co, ym):
    form = dict(encodeURIComponent="1", step="1", firstin="1", off="1", queryName="co_id", inpuType="co_id",
                TYPEK="all", isnew="false", co_id=co, year=ym[:-2], month=ym[-2:])
    for k in range(3):
        try:
            r = S.post(URL, data=form, timeout=(15, 45), verify=False, allow_redirects=False,
                       headers={"User-Agent": UA, "Referer": REFERER})
        except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as e:
            if k < 2:                     # 連不上常常只是一下子：先等 20 秒再試，連兩次都不行才算被擋
                time.sleep(20)
                continue
            raise Blocked(type(e).__name__)
        except Exception as e:
            print(f"  {co} 第{k + 1}次：{type(e).__name__}", flush=True)
            time.sleep(3)
            continue
        t = r.text
        if r.status_code in (301, 302, 303, 307, 308, 403, 429) or "FOR SECURITY REASONS" in t or "安全性考量" in t:
            raise Blocked(f"HTTP {r.status_code}")
        if r.status_code == 200 and ("資料年月" in t or "查無" in t or "不繼續公開發行" in t or "免申報" in t):
            return t
        print(f"  {co} 第{k + 1}次：HTTP {r.status_code} 長度 {len(t)}", flush=True)
        time.sleep(3)
    return None


def _txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ").replace("\xa0", " ")).strip()


def _nums(x, n=5):
    x = re.sub(r"身份別備註：[\s\S]*$", "", x)
    out = []
    for p in re.split(r"<br\s*/?>", x, flags=re.I):
        t = _txt(p).replace(",", "")
        if t == "":
            continue
        try:
            out.append(int(round(float(t))))
        except ValueError:
            pass
    return (out + [0] * n)[:n]


def clean_name(s):
    return re.sub(r"\s+", "", re.sub(r"[\ue000-\uf8ff]", "", s))      # 罕用字私有區碼位去掉


def parse(html):
    """回傳 (資料年月, 市場, 每一列)。每列已標上「頭」（這列屬於哪位本人）。"""
    m = re.search(r"資料年月[：:]\s*(\d{5})", html)
    ym = m.group(1) if m else ""
    mk = re.search(r"本資料由\s*[（(]([^)）]+)[)）]", html)
    market = (mk.group(1).replace("公司", "").strip() if mk else "")
    rows, cur, last = [], None, {}
    for i, tr in enumerate(re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S | re.I)):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)
        if len(tds) != 7:
            continue
        role, name, kind = _txt(tds[0]), clean_name(_txt(tds[1])), _txt(tds[2])
        if role == "身份別":
            continue
        inc, dec, end = _nums(tds[4]), _nums(tds[5]), _nums(tds[6])
        if "配偶及未成年子女" in role:
            base = role.split("之配偶")[0]
            if cur and (cur[1] == base or cur[1] == base + "本人" or base == cur[1] + "本人"):
                head = cur
            else:
                head = last.get(base) or last.get(base + "本人") or cur
        elif "利用他人名義" in role:
            head = cur
        else:
            if name:
                cur = (name, role)
                last[role] = cur
            head = cur if name else None
        rows.append({"序": len(rows), "身份別": role, "姓名": name, "種類": kind,
                     "頭": head[0] if head else "", "頭身份": head[1] if head else "",
                     "集中增": inc[0], "其它增": inc[1], "私募增": inc[2], "信託增": inc[3], "設質": inc[4],
                     "集中減": dec[0], "其它減": dec[1], "私募減": dec[2], "信託減": dec[3], "解質": dec[4],
                     "月底持股": end[0], "月底設質": end[3]})
    return ym, market, rows


def changed(r):
    return any(r[k] for k in ("集中增", "其它增", "私募增", "信託增", "設質", "集中減", "其它減", "私募減", "信託減", "解質"))


def stock_codes():
    codes = set()
    for p in glob.glob("data/price_*.csv"):
        if not re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)):
            continue
        df = pd.read_csv(p, usecols=["代號"], dtype=str, encoding="utf-8-sig")
        codes |= {c.strip() for c in df["代號"].dropna() if re.fullmatch(r"[1-9]\d{3}", c.strip())}
    return sorted(codes - EXCLUDE)


def path(ym, done=False):
    return f"{OUT}/{ym}{'_done' if done else ''}.csv"


def load(ym, done=False):
    p = path(ym, done)
    if os.path.exists(p):
        return pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig")
    return pd.DataFrame(columns=DONE_COLS if done else COLS)


def save(ym, rows, dones):
    """把這一批新抓的加進月份檔（同代號舊資料換成新的）。"""
    if not dones:
        return
    os.makedirs(OUT, exist_ok=True)
    codes = {d["代號"] for d in dones}
    old = load(ym)
    new = pd.concat([old[~old["代號"].isin(codes)], pd.DataFrame(rows, columns=COLS)], ignore_index=True)
    new.sort_values(["代號", "序"]).to_csv(path(ym), index=False, encoding="utf-8-sig")
    oldd = load(ym, True)
    newd = pd.concat([oldd[~oldd["代號"].isin(codes)], pd.DataFrame(dones, columns=DONE_COLS)], ignore_index=True)
    newd.sort_values("代號").to_csv(path(ym, True), index=False, encoding="utf-8-sig")


def missing(ym, codes):
    d = load(ym, True)
    return [c for c in codes if c not in set(d["代號"])]


def run_month(ym, codes, deadline, refresh=False):
    todo = codes if refresh else missing(ym, codes)
    print(f"\n== {ym}：要抓 {len(todo)} 檔（清單 {len(codes)} 檔）", flush=True)
    rows, dones, blocks, t0, n = [], [], 0, time.time(), 0
    i = 0
    while i < len(todo):
        if time.time() > deadline:
            save(ym, rows, dones)
            print(f"⏱ 時間到，{ym} 還剩 {len(todo) - i} 檔，下次接著抓", flush=True)
            return False
        co = todo[i]
        time.sleep(random.uniform(*GAP))
        try:
            html = fetch(co, ym)
        except Blocked as e:
            if blocks >= len(COOLDOWNS):
                save(ym, rows, dones)
                print("⚠ 一直被擋，先存檔結束", flush=True)
                return False
            wait = min(COOLDOWNS[blocks], max(0, deadline - time.time()))
            blocks += 1
            save(ym, rows, dones)
            rows, dones = [], []
            print(f"  被擋（{co}，{e}），已抓 {n} 檔，休息 {wait:.0f} 秒（第 {blocks} 次）", flush=True)
            time.sleep(wait)
            S.cookies.clear()
            continue
        blocks = 0
        i += 1
        n += 1
        if html is None:
            print(f"  {co}：抓不到，略過（下次再補）", flush=True)
            continue
        pym, market, rs = parse(html)
        if pym and pym != ym:
            print(f"  {co}：頁面年月 {pym} ≠ {ym}，略過", flush=True)
            continue
        ch = [dict(r, 代號=co) for r in rs if changed(r)]
        rows += ch
        dones.append({"代號": co, "列數": len(rs), "異動列數": len(ch), "市場": market, "狀態": "ok" if rs else "無資料"})
        if len(dones) >= 150:
            save(ym, rows, dones)
            rows, dones = [], []
        if n % 200 == 0:
            print(f"  {ym} 進度 {n}/{len(todo)}，{time.time() - t0:.0f} 秒", flush=True)
    save(ym, rows, dones)
    d = load(ym, True)
    print(f"✔ {ym} 完成：{len(d)} 檔（有資料 {int((d['狀態'] == 'ok').sum())}），異動列 {len(load(ym))}，用 {time.time() - t0:.0f} 秒", flush=True)
    return True


def plan(months, chunk, codes):
    top = latest_ym()
    todo = []
    for k in range(months):
        ym = ym_add(top, -k)
        left = len(missing(ym, codes))
        if left > 30:
            todo.append(ym)
    groups = [",".join(todo[i:i + chunk]) for i in range(0, len(todo), chunk)]
    print(json.dumps(groups))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ym", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--codes", default="")
    ap.add_argument("--max-minutes", type=float, default=320)
    ap.add_argument("--plan", type=int, default=0)
    ap.add_argument("--chunk", type=int, default=3)
    a = ap.parse_args()
    codes = stock_codes()
    if a.plan:
        return plan(a.plan, a.chunk, codes)
    if a.codes.strip():
        codes = [c.strip() for c in a.codes.split(",") if c.strip()]
    elif a.limit and a.limit < len(codes):
        step = len(codes) / a.limit
        codes = [codes[int(i * step)] for i in range(a.limit)]
    yms = [y.strip() for y in (a.ym or latest_ym()).split(",") if y.strip()]
    deadline = time.time() + a.max_minutes * 60
    for ym in yms:
        if not re.fullmatch(r"\d{5}", ym):
            raise SystemExit(f"月份格式要像 11511：{ym!r}")
        if not run_month(ym, codes, deadline, a.refresh):
            break


if __name__ == "__main__":
    main()
