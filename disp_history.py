"""處置專區用的歷史資料（官方公告查詢，按月回補，每天再補最近 40 天）。

  處置歷史 上市 https://www.twse.com.tw/rwd/zh/announcement/punish?response=json&startDate=&endDate=
           上櫃 https://www.tpex.org.tw/www/zh-tw/bulletin/disposal?startDate=&endDate=&type=all...
  注意歷史 上市 https://www.twse.com.tw/rwd/zh/announcement/notice?response=json&startDate=&endDate=
           上櫃 https://www.tpex.org.tw/www/zh-tw/bulletin/attention?startDate=&endDate=&type=all...

寫出：
  data/disp_hist.csv    處置公告歷史（代號, 名稱, 市場, 公告日, 起, 迄, 分鐘, 天數, 次, 原因）
  data/notice_hist.csv  每日注意股歷史（日期, 代號, 名稱, 市場, 款, 原文）
  data/disp_sector.csv  官方產業別（代號, 市場, 產業別），算第一款「同類股」比較用

用法：python disp_history.py            每天：補最近 40 天
      python disp_history.py --from 2026/01/01   回補到指定日
      加 --test 只印不寫
和 disposal.py（共用標記）分開，不改它的檔案。
"""
import datetime as dt
import os
import re
import sys
import time

import pandas as pd
import requests

from disposal import cn_num, dates_in, minutes, total_days, nth, NUM

HIST = "data/disp_hist.csv"
NOTE = "data/notice_hist.csv"
HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
TW = dt.timezone(dt.timedelta(hours=8))
TEST = "--test" in sys.argv
HCOLS = ["代號", "名稱", "市場", "公告日", "起", "迄", "分鐘", "天數", "次", "原因"]
NCOLS = ["日期", "代號", "名稱", "市場", "款", "原文"]
SHOWN = set()


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def get(url, params=None, tries=4):
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=HDR, timeout=40)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            err = e
            time.sleep(3 * (i + 1))
    raise err


def show(tag, row):
    if tag not in SHOWN:
        SHOWN.add(tag)
        print(f"  [{tag}] 第一筆：{row}", flush=True)


def clean(s):
    return re.sub(r"<[^>]+>", " ", str(s or "")).replace("\u3000", " ").strip()


def clauses(text):
    """注意原因 → 款號（第一款…）。原文可能有多款，用逗號接。"""
    out = []
    for m in re.finditer(r"第\s*" + NUM + r"\s*款", text):
        n = cn_num(m.group(1))
        if n and n not in out:
            out.append(n)
    return ",".join(str(n) for n in out)


def rows_of(js):
    if isinstance(js, dict):
        if isinstance(js.get("data"), list):
            return js.get("fields") or [], js["data"]
        for t in js.get("tables") or []:
            if isinstance(t.get("data"), list):
                return t.get("fields") or [], t["data"]
    return [], []


def col(fields, row, *keys, default=None):
    for i, f in enumerate(fields):
        if any(k in str(f) for k in keys) and i < len(row):
            return row[i]
    return default


# ---------- 處置 ----------
def punish_twse(a, b):
    js = get("https://www.twse.com.tw/rwd/zh/announcement/punish",
             {"response": "json", "startDate": a.strftime("%Y%m%d"), "endDate": b.strftime("%Y%m%d")})
    f, data = rows_of(js)
    if data:
        show("處置上市 欄位", f)
        show("處置上市", data[0])
    out = []
    for r in data:
        code = clean(col(f, r, "證券代號", default=r[2] if len(r) > 2 else "")).upper()
        name = clean(col(f, r, "證券名稱", default=r[3] if len(r) > 3 else ""))
        period = clean(col(f, r, "處置起迄", "處置期間", default=r[6] if len(r) > 6 else ""))
        detail = clean(col(f, r, "處置內容", "處置措施", default=r[-1]))
        whole = " ".join(clean(x) for x in r)
        ds = sorted(dates_in(period))
        ann = dates_in(col(f, r, "公布日期", default=r[1] if len(r) > 1 else ""))
        if not re.fullmatch(r"\d{4,6}[A-Z]?", code) or len(ds) < 2:
            continue
        out.append({"代號": code, "名稱": name, "市場": "上市", "公告日": ann[0] if ann else None,
                    "起": ds[0], "迄": ds[-1], "分鐘": minutes(detail) or minutes(whole),
                    "天數": total_days(detail) or total_days(whole), "次": nth(whole),
                    "原因": clean(col(f, r, "處置條件", "原因", default=""))[:60]})
    return out


def punish_tpex(a, b):
    js = get("https://www.tpex.org.tw/www/zh-tw/bulletin/disposal",
             {"startDate": a.strftime("%Y/%m/%d"), "endDate": b.strftime("%Y/%m/%d"), "type": "all",
              "reason": "-1", "measure": "-1", "order": "date", "response": "json"})
    f, data = rows_of(js)
    if data:
        show("處置上櫃 欄位", f)
        show("處置上櫃", data[0])
    out = []
    for r in data:
        code = clean(col(f, r, "證券代號", default=r[2] if len(r) > 2 else "")).upper()
        name = re.sub(r"\(.*$", "", clean(col(f, r, "證券名稱", default=r[3] if len(r) > 3 else ""))).strip()
        period = clean(col(f, r, "處置起訖", "處置期間", default=r[5] if len(r) > 5 else ""))
        whole = " ".join(clean(x) for x in r)
        ds = sorted(dates_in(period))
        ann = dates_in(col(f, r, "公布日期", default=r[1] if len(r) > 1 else ""))
        if not re.fullmatch(r"\d{4,6}[A-Z]?", code) or len(ds) < 2:
            continue
        out.append({"代號": code, "名稱": name, "市場": "上櫃", "公告日": ann[0] if ann else None,
                    "起": ds[0], "迄": ds[-1], "分鐘": minutes(whole), "天數": total_days(whole), "次": nth(whole),
                    "原因": clean(col(f, r, "處置原因", default=""))[:60]})
    return out


# ---------- 注意 ----------
def notice_twse(a, b):
    js = get("https://www.twse.com.tw/rwd/zh/announcement/notice",
             {"response": "json", "startDate": a.strftime("%Y%m%d"), "endDate": b.strftime("%Y%m%d"),
              "querytype": "1", "selectType": ""})
    f, data = rows_of(js)
    if data:
        show("注意上市 欄位", f)
        show("注意上市", data[0])
    out = []
    for r in data:
        code = clean(col(f, r, "證券代號", default=r[1] if len(r) > 1 else "")).upper()
        d = dates_in(col(f, r, "日期", default=r[-1]))
        txt = clean(col(f, r, "注意交易資訊", "原因", default=" ".join(clean(x) for x in r)))
        if not re.fullmatch(r"\d{4,6}[A-Z]?", code) or not d:
            continue
        out.append({"日期": d[0], "代號": code, "名稱": clean(col(f, r, "證券名稱", default="")),
                    "市場": "上市", "款": clauses(txt), "原文": txt[:160]})
    return out


def notice_tpex(a, b):
    js = get("https://www.tpex.org.tw/www/zh-tw/bulletin/attention",
             {"startDate": a.strftime("%Y/%m/%d"), "endDate": b.strftime("%Y/%m/%d"), "type": "all",
              "order": "date", "response": "json"})
    f, data = rows_of(js)
    if data:
        show("注意上櫃 欄位", f)
        show("注意上櫃", data[0])
    out = []
    for r in data:
        code = clean(col(f, r, "證券代號", default=r[2] if len(r) > 2 else "")).upper()
        d = dates_in(col(f, r, "公布日期", "日期", default=r[1] if len(r) > 1 else ""))
        txt = clean(col(f, r, "注意交易資訊", "原因", default=" ".join(clean(x) for x in r)))
        if not re.fullmatch(r"\d{4,6}[A-Z]?", code) or not d:
            continue
        out.append({"日期": d[0], "代號": code,
                    "名稱": re.sub(r"\(.*$", "", clean(col(f, r, "證券名稱", default=""))).strip(),
                    "市場": "上櫃", "款": clauses(txt), "原文": txt[:160]})
    return out


def months(a, b):
    s = a
    while s <= b:
        e = min(b, (s.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1))
        yield s, e
        s = e + dt.timedelta(days=1)


SECT = "data/disp_sector.csv"
SECT_SRC = (("上市", "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"),
            ("上櫃", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O"))


def sectors():
    """官方公司基本資料的產業別代碼（上市 openapi、上櫃 openapi）。"""
    out = []
    for mkt, url in SECT_SRC:
        try:
            js = get(url)
        except Exception as ex:
            print(f"產業別 {mkt} 抓不到：{type(ex).__name__}: {ex}", flush=True)
            continue
        if not js:
            continue
        show("產業別" + mkt, js[0])
        keys = list(js[0].keys())
        kc = next((k for k in keys if k in ("公司代號", "SecuritiesCompanyCode")), None) or \
            next((k for k in keys if "代號" in k or "Code" in k), None)
        ki = next((k for k in keys if "產業" in k or "Industry" in k), None)
        if not kc or not ki:
            print(f"產業別 {mkt} 欄位對不上：{keys}", flush=True)
            continue
        for r in js:
            c = str(r.get(kc, "")).strip()
            if c:
                out.append([c, mkt, str(r.get(ki, "")).strip()])
    return out


def merge(path, cols, new, keys):
    df = pd.DataFrame(new, columns=cols)
    if os.path.exists(path):
        old = pd.read_csv(path, dtype={"代號": str, "款": str}, encoding="utf-8-sig")
        df = pd.concat([old.reindex(columns=cols), df], ignore_index=True)
    return df.drop_duplicates(keys, keep="last").sort_values(keys).reset_index(drop=True)


def main():
    today = dt.datetime.now(TW).date()
    start = arg("--from")
    a = dt.datetime.strptime(start, "%Y/%m/%d").date() if start else today - dt.timedelta(days=40)
    hist, note, fail = [], [], []
    for s, e in months(a, today):
        for name, fn, bucket in (("處置上市", punish_twse, hist), ("處置上櫃", punish_tpex, hist),
                                 ("注意上市", notice_twse, note), ("注意上櫃", notice_tpex, note)):
            try:
                got = fn(s, e)
                bucket += got
                print(f"{name} {s}~{e}：{len(got)} 筆", flush=True)
            except Exception as ex:
                fail.append(name)
                print(f"{name} {s}~{e} 抓不到：{type(ex).__name__}: {ex}", flush=True)
            time.sleep(1.5)
    sec = sectors()
    print(f"產業別 {len(sec)} 檔", flush=True)
    h = merge(HIST, HCOLS, hist, ["代號", "起"])
    n = merge(NOTE, NCOLS, note, ["日期", "代號"])
    print(f"處置歷史共 {len(h)} 筆（本次 {len(hist)}），注意歷史共 {len(n)} 筆（本次 {len(note)}）", flush=True)
    print(h.tail(15).to_string(), flush=True)
    print(n.tail(15).to_string(), flush=True)
    if TEST:
        return
    os.makedirs("data", exist_ok=True)
    if hist:
        h.to_csv(HIST, index=False, encoding="utf-8-sig")
    if note:
        n.to_csv(NOTE, index=False, encoding="utf-8-sig")
    if sec:
        pd.DataFrame(sec, columns=["代號", "市場", "產業別"]).drop_duplicates("代號", keep="last") \
            .to_csv(SECT, index=False, encoding="utf-8-sig")
    print("已寫入", HIST if hist else "", NOTE if note else "", flush=True)


if __name__ == "__main__":
    main()
