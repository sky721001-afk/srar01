"""集保股權分散表（集保結算所 TDCC，免費、官方）→ 潛龍鏡「集保」副圖。

每檔每週一列：總股東人數、400 張以上大戶人數與持股比、1000 張以上大戶人數與持股比。
  data/tdcc/前兩碼.csv  欄位：代號,日期,總人數,大400人,大400比,大1000人,大1000比,大400張,大1000張
  （比例＝那級持股股數 ÷ 集保總股數 × 100，小數兩位；日期 YYYY/MM/DD，和 data/k 一樣）

兩種抓法：
  python tdcc.py --weekly
      開放資料 opendata.tdcc.com.tw（id=1-5），一次拿到全市場最新一週，每週排程用。
  python tdcc.py --backfill --shard 0/4 --minutes 300
      集保網站「股權分散表查詢」qryStock，一檔一週一查，網站只留最近約一年（51 週）。
      從新往舊、一週一週補，時間到就存檔停下，下次接著補；--shard 把股票分給幾個工作一起跑。
只抓 data/k/names.csv 裡的股票（網站上的上市櫃個股）。
持股分級：12＝400,001～600,000 股、13、14、15＝1,000,001 股以上；17＝合計。
"""
import argparse
import csv
import io
import os
import re
import subprocess
import sys
import time

import requests

DIR = "data/tdcc"
COLS = ["代號", "日期", "總人數", "大400人", "大400比", "大1000人", "大1000比", "大400張", "大1000張"]
QRY = "https://www.tdcc.com.tw/portal/zh/smWeb/qryStock"
OD = "https://opendata.tdcc.com.tw/getOD.ashx?id=1-5"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def codes():
    with open("data/k/names.csv", encoding="utf-8-sig") as f:
        return sorted(r["代號"] for r in csv.DictReader(f) if re.fullmatch(r"\d{4}", r["代號"]))


def shard_codes(shard, nsh):
    """同一個前兩碼的股票一定分在同一份：每份只寫自己的檔案，幾份同時存回才不會互相蓋掉"""
    by = {}
    for c in codes():
        by.setdefault(c[:2], []).append(c)
    load_ = [0] * nsh
    mine = []
    for p in sorted(by, key=lambda p: -len(by[p])):   # 大的先分，分給目前最少的那份
        k = load_.index(min(load_))
        load_[k] += len(by[p])
        if k == shard:
            mine += by[p]
    return sorted(mine)


def summarize(lv):
    """lv: {分級: (人數, 股數)} → 一列的數字；沒有合計就回 None"""
    if 17 not in lv and all(k in lv for k in range(1, 16)):   # 沒有合計列就自己加
        lv = dict(lv)
        lv[17] = (sum(lv[k][0] for k in range(1, 17) if k in lv), sum(lv[k][1] for k in range(1, 17) if k in lv))
    if 17 not in lv or not lv[17][1]:
        return None
    tot_p, tot_s = lv[17]
    g = lambda ks, i: sum(lv.get(k, (0, 0))[i] for k in ks)
    big4, big10 = (12, 13, 14, 15), (15,)
    return [tot_p, g(big4, 0), round(g(big4, 1) / tot_s * 100, 2), g(big10, 0), round(g(big10, 1) / tot_s * 100, 2),
            g(big4, 1) // 1000, g(big10, 1) // 1000]


def load(prefix):
    path = os.path.join(DIR, prefix + ".csv")
    rows = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                rows[(r["代號"], r["日期"])] = [r.get(c) or "" for c in COLS]
    return rows


def save(prefix, rows):
    os.makedirs(DIR, exist_ok=True)
    path = os.path.join(DIR, prefix + ".csv")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for k in sorted(rows):
            w.writerow(rows[k])
    os.replace(tmp, path)


def fmt_date(d8):
    return f"{d8[:4]}/{d8[4:6]}/{d8[6:]}"


def push(msg):
    """在 GitHub Actions 裡存回 GitHub，中途停掉也不會白跑（本機跑不會推）。"""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    sh = ('git add data/tdcc && (git diff --cached --quiet || (git commit -q -m "%s" && '
          'for i in 1 2 3 4 5 6; do git pull -q --rebase -X theirs && git push -q && break; '
          'git rebase --abort 2>/dev/null; sleep $((10 + RANDOM %% 30)); done))') % msg
    subprocess.run(sh, shell=True)


# ---------- 每週：開放資料 ----------
def weekly():
    want = set(codes())
    r = requests.get(OD, headers=UA, timeout=120)
    r.raise_for_status()
    lv = {}
    date = None
    for x in csv.reader(io.StringIO(r.content.decode("utf-8-sig", "replace"))):
        if len(x) < 6 or not x[2].strip().isdigit():
            continue
        c = x[1].strip()
        if c not in want:
            continue
        date = x[0].strip()
        lv.setdefault(c, {})[int(x[2])] = (int(x[3] or 0), int(x[4] or 0))
    if not date or len(lv) < 500:
        sys.exit(f"開放資料看起來不完整（{len(lv)} 檔），這次不存")
    d = fmt_date(date)
    by = {}
    for c, v in lv.items():
        s = summarize(v)
        if s:
            by.setdefault(c[:2], {})[(c, d)] = [c, d] + s
    n = 0
    for p, new in by.items():
        rows = load(p)
        rows.update(new)
        n += len(new)
        save(p, rows)
    print(f"集保 {d}：{n} 檔")


# ---------- 回補：qryStock ----------
class Qry:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update(UA)
        self.tok = None
        self.dates = []

    def refresh(self):
        r = self.s.get(QRY, timeout=60)
        r.raise_for_status()
        self._take(r.text)
        self.dates = re.findall(r'<option[^>]*value="(\d{8})"', r.text)

    def _take(self, html):
        m = (re.search(r'name="SYNCHRONIZER_TOKEN"[^>]*value="([^"]+)"', html)
             or re.search(r'value="([^"]+)"[^>]*name="SYNCHRONIZER_TOKEN"', html))
        if m:
            self.tok = m.group(1)

    def one(self, code, d8):
        """回傳 {分級: (人數, 股數)}；查無資料回 {}"""
        for t in range(4):
            try:
                if not self.tok:
                    self.refresh()
                data = {"SYNCHRONIZER_TOKEN": self.tok, "SYNCHRONIZER_URI": "/portal/zh/smWeb/qryStock",
                        "method": "submit", "firDate": self.dates[0], "scaDate": d8, "sqlMethod": "StockNo",
                        "stockNo": code, "stockName": ""}
                r = self.s.post(QRY, data=data, timeout=60)
                r.raise_for_status()
                self._take(r.text)
                lv = parse(r.text)
                if lv or "查無此資料" in r.text:
                    return lv
                self.tok = None   # 沒有表格也沒說查無：多半是 token 過期，重拿一次
            except Exception:
                self.tok = None
                time.sleep(5 * (t + 1))
        raise RuntimeError("查不到")


def parse(html):
    lv = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        td = [re.sub(r"<[^>]+>|\s|,", "", x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(td) < 5:
            continue
        if "合計" in td[1]:
            k = 17
        elif "差異" in td[1]:
            k = 16
        elif td[0].isdigit() and 1 <= int(td[0]) <= 15:
            k = int(td[0])
        else:
            continue
        lv[k] = (int(td[2]) if td[2].isdigit() else 0, int(td[3]) if td[3].isdigit() else 0)
    return lv


def backfill(shard, nsh, minutes, dates_limit=None, only=None):
    t0 = time.time()
    q = Qry()
    q.refresh()
    dates = q.dates[: dates_limit] if dates_limit else q.dates   # 網站給的順序：新 → 舊
    cs = only or shard_codes(shard, nsh)
    pre = sorted({c[:2] for c in cs})
    store = {p: load(p) for p in pre}
    none_path = os.path.join(DIR, f"_none_{shard}.txt")   # 查過、確定沒資料的（新上市前的週）
    nodata = set(open(none_path).read().split()) if os.path.exists(none_path) else set()
    left = 0
    done = 0
    errs = 0
    last_save = time.time()
    dirty = set()
    stop = False
    for d8 in dates:
        d = fmt_date(d8)
        for c in cs:
            old = store[c[:2]].get((c, d))
            if (old and old[-1] != "") or f"{c}|{d8}" in nodata:   # 舊格式（沒有張數）的列也重抓
                continue
            if stop or time.time() - t0 > minutes * 60:
                stop = True
                left += 1
                continue
            try:
                lv = q.one(c, d8)
            except Exception:
                errs += 1
                left += 1
                if errs > 50:
                    stop = True
                continue
            s = summarize(lv) if lv else None
            if s:
                store[c[:2]][(c, d)] = [c, d] + s
                dirty.add(c[:2])
            else:
                nodata.add(f"{c}|{d8}")
            done += 1
            time.sleep(0.15)
            if time.time() - last_save > 20 * 60:
                for p in dirty:
                    save(p, store[p])
                os.makedirs(DIR, exist_ok=True)
                open(none_path, "w").write("\n".join(sorted(nodata)))
                dirty = set()
                push(f"tdcc backfill shard {shard}")
                last_save = time.time()
        if not stop:
            print(f"{d} 補完")
    for p in dirty:
        save(p, store[p])
    os.makedirs(DIR, exist_ok=True)
    open(none_path, "w").write("\n".join(sorted(nodata)))
    if done == 0 and left:
        print("這次一筆都沒查到，先停下不接著跑（可能網站擋了或改版）")
        left = 0
    print(f"這次查了 {done} 筆，失敗 {errs}，還剩 {left} 筆；網站可查 {fmt_date(dates[-1])} ～ {fmt_date(dates[0])}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"left={left}\n")
    return left


def test():
    """只印 2330、3617 最新和最舊一週的解析結果，跟開放資料對一下；不存檔"""
    q = Qry()
    q.refresh()
    print("可查週數", len(q.dates), q.dates[0], q.dates[-1])
    for c in ("2330", "3617"):
        for d8 in (q.dates[0], q.dates[-1]):
            lv = q.one(c, d8)
            print(c, d8, sorted(lv), summarize(lv))
    print("查無", q.one("9999", q.dates[0]))
    r = requests.get(OD, headers=UA, timeout=120)
    lv = {}
    for x in csv.reader(io.StringIO(r.content.decode("utf-8-sig", "replace"))):
        if len(x) >= 6 and x[1].strip() in ("2330", "3617") and x[2].strip().isdigit():
            lv.setdefault(x[1].strip(), {})[int(x[2])] = (int(x[3] or 0), int(x[4] or 0))
    for c, v in lv.items():
        print("開放資料", c, sorted(v), summarize(v))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--weekly", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--minutes", type=float, default=300)
    a = ap.parse_args()
    if a.test:
        test()
    elif a.weekly:
        weekly()
    elif a.backfill:
        i, n = map(int, a.shard.split("/"))
        backfill(i, n, a.minutes)
