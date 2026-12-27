"""CB 歷史資料回補（含已下市）：櫃買中心每日檔，免費官方資料。
  - 買賣斷交易行情表 RSta0113（民國96年1月起）：每檔 CB 每天的開高低收、張數；等價和議價分開
  - 轉換公司債資訊看板 RSdrs001（民國98年12月起）：轉換價格、下次轉換價生效日、賣回、強制贖回、
    終止櫃檯買賣日、原始發行總額、上月底餘額、轉換標的股價
寫到 data/cb_hist/q_YYYY.csv.gz（行情）和 d_YYYY.csv.gz（看板），一年一檔；
data/cb_hist/done.csv 記錄哪些日期抓過（ok / none=那天沒檔案，多半是假日）。
可以中斷：下次從還沒抓的日期接著抓。--minutes 控制這次最多跑多久。
每天的排程也可以跑（只會補最近幾天）。
"""
import argparse, csv, gzip, io, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import requests

OUT = "data/cb_hist"
BASE = "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/{y}/{y}{m:02d}/{f}.{y}{m:02d}{d:02d}-C.csv"
START_Q = date(2007, 1, 2)
START_D = date(2009, 12, 1)
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
QCOLS = ["日期", "代號", "名稱", "開", "高", "低", "收", "單位", "均價", "議收", "議單位", "參價"]
DCOLS = ["日期", "代號", "名稱", "轉換起日", "轉換迄日", "轉換價格", "下次轉換價生效日", "賣回起日", "賣回迄日", "賣回價",
         "贖回起日", "贖回迄日", "贖回價", "終止日", "原始發行總額", "上月底餘額", "參考價", "標的價", "停止起日", "停止迄日", "票面利率"]
S = requests.Session(); S.headers.update(H)
XLS_IDX = [0, 1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]   # 多兩欄「最近停止轉換起迄日」的版本


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def get(url):
    for i in range(4):
        try:
            r = S.get(url, timeout=40)
            if r.status_code == 404:
                return None
            if r.status_code == 200:
                if r.content[:5] in (b"<!DOC", b"<html", b"<!doc"):
                    return None
                for enc in ("utf-8-sig", "cp950", "big5"):
                    try:
                        return r.content.decode(enc)
                    except UnicodeDecodeError:
                        pass
                return r.content.decode("cp950", "replace")
        except Exception:
            pass
        time.sleep(2 + 3 * i)
    raise RuntimeError("抓不到 " + url)


def rows(text):
    for rec in csv.reader(io.StringIO(text)):
        if rec and rec[0] == "BODY":
            yield [x.strip() for x in rec[1:]]


def num(s):
    s = (s or "").replace(",", "").replace("+", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def fmt(x):
    if x is None:
        return ""
    return ("%.4f" % x).rstrip("0").rstrip(".")


def parse_q(text, ds):
    out, cur = [], None
    for r in rows(text):
        if len(r) < 15:
            continue
        code, name, kind = r[0], r[1], r[2]
        if code:
            cur = {"日期": ds, "代號": code, "名稱": name, "參價": fmt(num(r[12]))}
            out.append(cur)
        if cur is None:
            continue
        c, o, h, l, u, avg = num(r[3]), num(r[5]), num(r[6]), num(r[7]), num(r[9]), num(r[11])
        if kind.startswith("等"):
            cur.update({"開": fmt(o), "高": fmt(h), "低": fmt(l), "收": fmt(c), "單位": fmt(u), "均價": fmt(avg)})
        elif kind.startswith("議") and c is not None:
            cur.update({"議收": fmt(c), "議單位": fmt(u)})
    return [x for x in out if x.get("收") or x.get("議收")]


def parse_d(text, ds):
    out = []
    for r in rows(text):
        if len(r) < 20 or not r[0]:
            continue
        if len(r) >= 22:            # 2017 年初的檔多兩欄「最近停止轉換起迄日」（和舊 xls 一樣）
            r = [r[x] for x in XLS_IDX]
        v = [ds] + r[:20]
        for i in (4, 5, 7, 8, 9, 10, 11, 13, 14, 19, 20):      # 日期欄：沒有斜線的 20170409 補成 2017/04/09
            x = v[i].replace("/", "")
            if len(x) == 8 and x.isdigit():
                v[i] = f"{x[:4]}/{x[4:6]}/{x[6:]}"
        for i in (5, 9, 12, 14, 15, 16, 17, 20):
            n = num(v[i]); v[i] = fmt(n) if n is not None else ""
        out.append(dict(zip(DCOLS, v)))
    return out


XLS = "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/{y}/{y}{m:02d}/CBdrs001.{y}{m:02d}{d:02d}-C.xls"


def get_xls(dt, ds):
    """2009/12～2017/01 看板只有 xls 檔。"""
    url = XLS.format(y=dt.year, m=dt.month, d=dt.day)
    for i in range(4):
        try:
            r = S.get(url, timeout=40)
            if r.status_code == 404 or r.content[:4] != b"\xd0\xcf\x11\xe0":
                return None
            import xlrd
            sh = xlrd.open_workbook(file_contents=r.content).sheet_by_index(0)
            out = []
            for j in range(sh.nrows):
                v = [str(x).strip() for x in sh.row_values(j)]
                if len(v) < 22 or not v[0] or not v[0][:4].isdigit():
                    continue
                v[0] = v[0].split(".")[0]
                row = [ds] + [v[x] for x in XLS_IDX]
                for x in (5, 9, 12, 14, 15, 16, 17, 20):
                    n = num(row[x]); row[x] = fmt(n) if n is not None else ""
                out.append(dict(zip(DCOLS, row)))
            return out or None
        except Exception:
            time.sleep(2 + 3 * i)
    raise RuntimeError("抓不到 " + url)


def fetch_day(dt, skip_q=False):
    ds = dt.strftime("%Y%m%d")
    res = {"date": ds, "q": None, "d": None, "skip_q": skip_q}
    if not skip_q:
        q = get(BASE.format(y=dt.year, m=dt.month, d=dt.day, f="RSta0113"))
        res["q"] = parse_q(q, ds) if q else None
    if dt >= START_D:
        d = get(BASE.format(y=dt.year, m=dt.month, d=dt.day, f="RSdrs001"))
        res["d"] = parse_d(d, ds) if d else get_xls(dt, ds)
    return res


def load_done():
    p = f"{OUT}/done.csv"
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return {r["日期"]: r for r in csv.DictReader(f)}


def save_year(kind, year, new_rows, cols):
    p = f"{OUT}/{kind}_{year}.csv.gz"
    old = []
    if os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            old = list(csv.DictReader(f))
    dates = {r["日期"] for r in new_rows}
    keep = [r for r in old if r["日期"] not in dates] + new_rows
    keep.sort(key=lambda r: (r["日期"], r["代號"]))
    with gzip.open(p, "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(keep)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=300)
    ap.add_argument("--recent", type=int, default=0, help="只重抓最近 N 天（每日排程用）")
    ap.add_argument("--fix-d", action="store_true", help="只補看板（d）還是 none 的日子（舊的 xls 檔）")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    done = load_done()
    end = today_tw()
    days, d = [], START_Q
    while d <= end:
        if d.weekday() < 5:
            ds = d.strftime("%Y%m%d")
            recent = a.recent and (end - d).days <= a.recent
            if a.fix_d:
                r0 = done.get(ds)
                if r0 and r0["q"] == "ok" and r0["d"] == "none" and d >= START_D:
                    days.append(d)
            elif recent or ds not in done:
                days.append(d)
        d += timedelta(days=1)
    print(f"要抓 {len(days)} 天", flush=True)
    pending = {}
    fails = 0
    def flush():
        by = {}
        for res in pending.values():
            y = res["date"][:4]
            by.setdefault(y, {"q": [], "d": []})
            by[y]["q"] += res["q"] or []
            by[y]["d"] += res["d"] or []
        for y, v in by.items():
            if v["q"]: save_year("q", y, v["q"], QCOLS)
            if v["d"]: save_year("d", y, v["d"], DCOLS)
        for res in pending.values():
            if res.get("skip_q"):
                done[res["date"]]["d"] = "ok" if res["d"] else "none"; continue
            done[res["date"]] = {"日期": res["date"], "q": "ok" if res["q"] else "none",
                                 "d": "ok" if res["d"] else ("none" if res["date"] >= START_D.strftime("%Y%m%d") else "-")}
        with open(f"{OUT}/done.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["日期", "q", "d"]); w.writeheader()
            w.writerows(sorted(done.values(), key=lambda r: r["日期"]))
        print(f"  存檔 {len(pending)} 天，累計 {len(done)}，{(time.time()-t0)/60:.1f} 分", flush=True)
        pending.clear()
    left = len(days)
    with ThreadPoolExecutor(4) as ex:
        for i in range(0, len(days), 40):
            if (time.time() - t0) / 60 > a.minutes:
                break
            chunk = days[i:i + 40]
            for dt, res in zip(chunk, ex.map(lambda x: _safe(x, a.fix_d), chunk)):
                if res is None:
                    fails += 1; continue
                # 今天的檔還沒出來就不記成 none，下次再抓
                if not a.fix_d and res["q"] is None and (end - dt).days <= 3:
                    continue
                pending[res["date"]] = res
                left -= 1
            if len(pending) >= 200 or i + 40 >= len(days):
                flush()
    if pending:
        flush()
    left = 0 if a.fix_d else max(0, sum(1 for x in days if x.strftime("%Y%m%d") not in done and (end - x).days > 3))
    print(f"這次失敗 {fails} 天，還剩 {left} 天", flush=True)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"left={left}\n")


def _safe(dt, skip_q=False):
    try:
        return fetch_day(dt, skip_q)
    except Exception as e:
        print("  失敗", dt, e, flush=True)
        return None


if __name__ == "__main__":
    main()
