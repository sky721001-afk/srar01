"""處置股與「注意・再1次就處置」名單，全部網頁共用。

來源（官方公告，盤後發布）：
  處置   上市 https://openapi.twse.com.tw/v1/announcement/punish
         上櫃 https://www.tpex.org.tw/openapi/v1/tpex_disposal_information
  快處置 上市 https://openapi.twse.com.tw/v1/announcement/notetrans   （公布注意累計次數可能達處置標準）
         上櫃 https://www.tpex.org.tw/openapi/v1/tpex_trading_warning_note （注意累計次數異常）
  休市日 https://www.twse.com.tw/rwd/zh/holidaySchedule/holidaySchedule?response=json&date=YYYY0101

寫出：
  data/disposal.csv    處置公告累積歷史（代號, 名稱, 市場, 公告日, 起, 迄, 措施, 分鐘, 天數, 次）
  data/disp_warn.csv   最新一份快處置名單（代號, 名稱, 市場, 資料日, 狀態, 情形）
  data/holidays.csv    證交所休市日（日期, 名稱）
  data/disp_marks.json 網頁用的標記（格式見 build_marks 的說明）

日期一律存西元 YYYY/MM/DD。同一檔同一個起日只留最新一筆。哪個來源抓不到就沿用舊檔。
`python disposal.py --test` 只印出結果，不寫檔。
"""
import datetime as dt
import json
import os
import re
import sys
import time

import pandas as pd
import requests

OUT = "data/disposal.csv"
WARN = "data/disp_warn.csv"
HOL = "data/holidays.csv"
MARKS = "data/disp_marks.json"
SRC = {"上市": "https://openapi.twse.com.tw/v1/announcement/punish",
       "上櫃": "https://www.tpex.org.tw/openapi/v1/tpex_disposal_information"}
WSRC = {"上市": "https://openapi.twse.com.tw/v1/announcement/notetrans",
        "上櫃": "https://www.tpex.org.tw/openapi/v1/tpex_trading_warning_note"}
HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
DATE = re.compile(r"(\d{2,4})[/.\-年](\d{1,2})[/.\-月](\d{1,2})")
CN = {"零": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
NUM = r"([0-9]+|[零一二兩三四五六七八九十]+)"
TW = dt.timezone(dt.timedelta(hours=8))
TEST = "--test" in sys.argv


def cn_num(s):
    s = str(s or "").strip()
    if s.isdigit():
        return int(s)
    if "十" in s:
        a, _, b = s.partition("十")
        a = CN.get(a, None) if a else 1
        b = CN.get(b, None) if b else 0
        return None if a is None or b is None else a * 10 + b
    return CN.get(s)


def to_date(y, m, d):
    y = int(y)
    if y < 1911:
        y += 1911
    return f"{y:04d}/{int(m):02d}/{int(d):02d}"


def dates_in(text):
    out = [to_date(*m.groups()) for m in DATE.finditer(str(text or ""))]
    if not out:                                         # 1151216 這種 7 碼民國日期
        for m in re.finditer(r"(?<!\d)(\d{3})(\d{2})(\d{2})(?!\d)", str(text or "")):
            out.append(to_date(*m.groups()))
    return out


def pick(rec, *keys):
    for k in rec:
        if any(k.lower() == x.lower() for x in keys):
            return rec[k]
    for k in rec:
        if any(x.lower() in k.lower() for x in keys):
            return rec[k]
    return None


def get_json(url, tries=4):
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=HDR, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            err = e
            time.sleep(2 * (i + 1))
    raise err


def minutes(text):
    """撮合間隔：公告寫「約每二分鐘」「每5分鐘」之類，照原文解析，不寫死。"""
    m = re.search(r"每\s*" + NUM + r"\s*分鐘", str(text or ""))
    return cn_num(m.group(1)) if m else None


def total_days(text):
    """處置共幾個營業日：只從「處置期間／處置起訖期間」後面找，避免抓到原因裡的「連續三個營業日」。"""
    t = str(text or "")
    i = max(t.find("處置期間"), t.find("處置起訖期間"))
    m = re.search(NUM + r"\s*個營業日", t[i:] if i >= 0 else t)
    return cn_num(m.group(1)) if m else None


def nth(text):
    m = re.search(r"第\s*" + NUM + r"\s*次處置", str(text or ""))
    return cn_num(m.group(1)) if m else None


# ---------- 處置 ----------
def fetch(market, url):
    js = get_json(url)
    print(f"處置 {market}：{len(js)} 筆；欄位 {list(js[0].keys()) if js else []}", flush=True)
    if js:
        print(f"處置 {market} 第一筆：{js[0]}", flush=True)
    rows = []
    for rec in js:
        code = str(pick(rec, "Code", "SecuritiesCompanyCode", "證券代號") or "").strip().upper()
        if not re.fullmatch(r"\d{4,6}[A-Z]?", code):
            continue
        name = str(pick(rec, "Name", "CompanyName", "證券名稱") or "").strip()
        period = pick(rec, "DispositionPeriod", "Period", "處置期間", "處置起迄")
        ds = sorted(dates_in(period))
        if len(ds) < 2:
            ds = dates_in(" ".join(str(v) for v in rec.values()))[-2:]
        if len(ds) < 2:
            continue
        ann = dates_in(pick(rec, "Date", "公告日期"))
        meas = str(pick(rec, "DispositionMeasures", "Measures", "處置措施", "DisposalCondition") or "")
        full = " ".join(str(v) for v in rec.values())          # 上市的撮合分鐘在 Detail、上櫃在 DisposalCondition
        detail = str(pick(rec, "Detail") or "") + " " + meas
        rows.append({"代號": code, "名稱": name, "市場": market, "公告日": ann[0] if ann else None,
                     "起": ds[0], "迄": ds[-1], "措施": meas[:80].strip(),
                     "分鐘": minutes(detail) or minutes(full), "天數": total_days(detail) or total_days(full),
                     "次": nth(full)})
    return rows


# ---------- 快處置（注意累計次數可能達處置標準）----------
def short_state(text):
    """公告原文 → 短狀態：「連續四次」→ 連4；「等九個營業日已有五次」→ 9中5。照原文，不自己推算。"""
    t = str(text or "")
    m = re.search(r"連續\s*" + NUM + r"\s*次", t)
    if m and cn_num(m.group(1)):
        return f"連{cn_num(m.group(1))}"
    m = re.search(NUM + r"\s*個營業日[^0-9零一二兩三四五六七八九十]{0,6}" + NUM + r"\s*次", t)
    if m and cn_num(m.group(1)) and cn_num(m.group(2)):
        return f"{cn_num(m.group(1))}中{cn_num(m.group(2))}"
    return ""


def fetch_warn(market, url):
    js = get_json(url)
    print(f"快處置 {market}：{len(js)} 筆；欄位 {list(js[0].keys()) if js else []}", flush=True)
    if js:
        print(f"快處置 {market} 第一筆：{js[0]}", flush=True)
    rows = []
    for rec in js:
        code = str(pick(rec, "Code", "SecuritiesCompanyCode", "證券代號") or "").strip().upper()
        if not re.fullmatch(r"\d{4,6}[A-Z]?", code):
            continue
        txt = str(pick(rec, "RecentlyMetAttentionSecuritiesCriteria", "AccumulationSituation", "情形") or "").strip()
        d = dates_in(pick(rec, "Date", "日期"))
        rows.append({"代號": code, "名稱": str(pick(rec, "Name", "CompanyName", "證券名稱") or "").strip(),
                     "市場": market, "資料日": d[0] if d else None, "狀態": short_state(txt), "情形": txt[:200]})
    return rows


# ---------- 休市日 ----------
def holidays(years):
    old = pd.read_csv(HOL, dtype=str, encoding="utf-8-sig") if os.path.exists(HOL) else pd.DataFrame(columns=["日期", "名稱"])
    rows = []
    for y in years:
        try:
            js = get_json(f"https://www.twse.com.tw/rwd/zh/holidaySchedule/holidaySchedule?response=json&date={y}0101", 2)
            for r in js.get("data") or []:
                d, nm = str(r[0]), str(r[1])
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or "開始交易" in nm or "最後交易" in nm:
                    continue
                rows.append({"日期": d.replace("-", "/"), "名稱": nm})
            print(f"休市日 {y}：{sum(1 for r in rows if r['日期'].startswith(str(y)))} 天", flush=True)
        except Exception as e:
            print(f"休市日 {y} 抓不到，沿用舊檔：{type(e).__name__}: {e}", flush=True)
    h = pd.concat([old, pd.DataFrame(rows, columns=["日期", "名稱"])], ignore_index=True)
    return h.drop_duplicates("日期", keep="last").sort_values("日期")


class Cal:
    def __init__(self, hol):
        self.off = set(hol["日期"])

    def is_open(self, d):
        return d.weekday() < 5 and d.strftime("%Y/%m/%d") not in self.off

    def step(self, d, k):
        while True:
            d += dt.timedelta(days=k)
            if self.is_open(d):
                return d

    def count(self, a, b):
        """a 到 b（含兩端）有幾個交易日。"""
        n, d = 0, a
        while d <= b:
            n += self.is_open(d)
            d += dt.timedelta(days=1)
        return n


def p(s):
    return dt.datetime.strptime(s, "%Y/%m/%d").date()


def build_marks(disp, warn, hol, now):
    """disp_marks.json：
    {"ref": 標記對應的交易日, "updated": 產生時間,
     "disp": {代號: {"n","m","s","e","out"出關日,"min"撮合分鐘,"days"共幾天,"day"第幾天,"left"含今天還剩幾天,
                     "nth"第幾次處置,"st": "處置中"|"將處置"}},
     "warn": {代號: {"n","m","d"資料日,"st"連N或N中M,"txt"公告原文}}}
    ref = 今天（交易日且台灣時間 08:00 後），不然往前找最近一個交易日。已出關的不列；處置中的不再列進 warn。"""
    cal = Cal(hol)
    today = now.date()
    ref = today if cal.is_open(today) and now.hour >= 8 else cal.step(today, -1)
    out = {"ref": ref.strftime("%Y/%m/%d"), "updated": now.strftime("%Y/%m/%d %H:%M"), "disp": {}, "warn": {}}
    for _, r in disp.sort_values(["公告日", "起"], na_position="first").iterrows():
        try:
            s, e = p(r["起"]), p(r["迄"])
        except Exception:
            continue
        if e < ref:
            continue
        days = r.get("天數")
        days = int(days) if pd.notna(days) else cal.count(s, e)
        mk = {"n": r["名稱"], "m": r["市場"], "s": r["起"], "e": r["迄"],
              "out": cal.step(e, 1).strftime("%Y/%m/%d"),
              "min": int(r["分鐘"]) if pd.notna(r.get("分鐘")) else None, "days": days,
              "day": cal.count(s, ref) if s <= ref else 0, "left": cal.count(max(s, ref), e),
              "nth": int(r["次"]) if pd.notna(r.get("次")) else None, "st": "處置中" if s <= ref else "將處置"}
        old = out["disp"].get(r["代號"])
        if old is None or mk["e"] >= old["e"]:                 # 同一檔多筆：取迄日最晚的
            out["disp"][r["代號"]] = mk
    prev = cal.step(ref, -1).strftime("%Y/%m/%d")
    for _, r in warn.iterrows():
        c = r["代號"]
        if c in out["disp"]:
            continue
        d = r.get("資料日") if pd.notna(r.get("資料日")) else None
        if d and d < prev:                                     # 舊名單（交易日已過）不標
            continue
        out["warn"][c] = {"n": r["名稱"], "m": r["市場"], "d": d, "st": r["狀態"] if pd.notna(r["狀態"]) else "",
                          "txt": r["情形"] if pd.notna(r["情形"]) else ""}
    return out


def main():
    now = dt.datetime.now(TW)
    # 處置
    rows, ok = [], 0
    for market, url in SRC.items():
        try:
            rows += fetch(market, url)
            ok += 1
        except Exception as e:
            print(f"{market} 處置股抓不到：{type(e).__name__}: {e}", flush=True)
    cols = ["代號", "名稱", "市場", "公告日", "起", "迄", "措施", "分鐘", "天數", "次"]
    new = pd.DataFrame(rows, columns=cols)
    if os.path.exists(OUT):
        old = pd.read_csv(OUT, dtype={"代號": str}, encoding="utf-8-sig")
        new = pd.concat([old.reindex(columns=cols), new], ignore_index=True)
    disp = new.drop_duplicates(["代號", "起"], keep="last").sort_values(["起", "代號"])
    print(f"處置：共 {len(disp)} 筆；本次抓到 {len(rows)} 筆：" +
          "、".join(f"{r['代號']}{r['名稱']}({r['起']}~{r['迄']},{r['分鐘']}分,{r['天數']}天)" for r in rows[:40]), flush=True)

    # 快處置：只要一個市場抓到就換成新名單（另一個市場沿用舊的）
    wcols = ["代號", "名稱", "市場", "資料日", "狀態", "情形"]
    warn = pd.read_csv(WARN, dtype=str, encoding="utf-8-sig") if os.path.exists(WARN) else pd.DataFrame(columns=wcols)
    for market, url in WSRC.items():
        try:
            w = pd.DataFrame(fetch_warn(market, url), columns=wcols)
            if market == "上市" and len(w):                     # 上市名單沒有日期，用抓的那一刻對應的交易日
                w["資料日"] = None
            warn = pd.concat([warn[warn["市場"] != market], w], ignore_index=True)
            print(f"快處置 {market}：" + "、".join(f"{r['代號']}{r['名稱']}[{r['狀態']}]" for _, r in w.iterrows()), flush=True)
        except Exception as e:
            print(f"{market} 快處置名單抓不到，沿用舊的：{type(e).__name__}: {e}", flush=True)

    hol = holidays([now.year, now.year + 1] if now.month == 12 else [now.year])
    # 上市快處置名單：抓的時間若在收盤後，算今天的；不然算前一個交易日的
    cal = Cal(hol)
    tdate = now.date() if cal.is_open(now.date()) and now.hour >= 15 else cal.step(now.date(), -1)
    warn.loc[(warn["市場"] == "上市") & warn["資料日"].isna(), "資料日"] = tdate.strftime("%Y/%m/%d")
    marks = build_marks(disp, warn, hol, now)
    print(f"標記（{marks['ref']}）：處置 {len(marks['disp'])} 檔、快處置 {len(marks['warn'])} 檔", flush=True)
    for c, m in list(marks["disp"].items())[:40]:
        print(f"  處置 {c} {m['n']} {m['st']} 第{m['day']}/{m['days']}天 {m['min']}分盤 出關{m['out'][5:]}", flush=True)
    for c, m in marks["warn"].items():
        print(f"  快處置 {c} {m['n']} {m['st']}｜{m['txt'][:60]}", flush=True)
    if TEST:
        return
    if ok == 0 and not os.path.exists(OUT):
        sys.exit(1)
    disp.to_csv(OUT, index=False, encoding="utf-8-sig")
    warn.to_csv(WARN, index=False, encoding="utf-8-sig")
    hol.to_csv(HOL, index=False, encoding="utf-8-sig")
    with open(MARKS, "w", encoding="utf-8") as f:
        json.dump(marks, f, ensure_ascii=False, separators=(",", ":"))
    print(f"已寫入 {OUT}、{WARN}、{HOL}、{MARKS}", flush=True)


if __name__ == "__main__":
    main()
