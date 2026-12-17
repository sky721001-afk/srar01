"""處置專區網頁資料 → data/disp_web.json

讀：data/disposal.csv（共用，處置公告）、data/disp_hist.csv（處置歷史回補）、data/disp_marks.json（共用，快處置名單）、
    data/holidays.csv、data/price_YYYY.csv、data/netbuy_summary.csv
算（以最新價量日 D 為準）：
  位階 = round(5 ×（收盤 − 20MA）÷ 近20日收盤標準差)　月斜 = 20MA 今天比昨天 %
  累幅 = 收盤 ÷ 處置起日前一交易日收盤 − 1　　　　　剩天 = D 之後到處置迄日還有幾個交易日
  主5/主10 = 主力 5/10 日買賣超 ÷ 同期成交量 ×100　　量比 = 今日量 ÷ 前5日均量
  初犯/累犯 = 公告寫第幾次處置；沒寫就看處置起日往前 30 個交易日內有沒有被處置過
  今年次數 = 今年開始的處置次數（含這次）
"""
import datetime as dt
import glob
import json
import os
import re

import numpy as np
import pandas as pd

TW = dt.timezone(dt.timedelta(hours=8))
OUT = "data/disp_web.json"


def p(s):
    return dt.datetime.strptime(str(s), "%Y/%m/%d").date()


def f(d):
    return d.strftime("%Y/%m/%d")


class Cal:
    def __init__(self):
        off = set()
        if os.path.exists("data/holidays.csv"):
            off = set(pd.read_csv("data/holidays.csv", dtype=str, encoding="utf-8-sig")["日期"])
        self.off = off

    def open(self, d):
        return d.weekday() < 5 and f(d) not in self.off

    def step(self, d, k=1):
        while True:
            d += dt.timedelta(days=k)
            if self.open(d):
                return d

    def between(self, a, b):
        """a 之後到 b（含 b）有幾個交易日。"""
        n, d = 0, a
        while d < b:
            d += dt.timedelta(days=1)
            n += self.open(d)
        return n


def r1(x, k=1):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def episodes():
    cols = ["代號", "名稱", "市場", "公告日", "起", "迄", "分鐘", "天數", "次"]
    parts = []
    for path in ("data/disp_hist.csv", "data/disposal.csv"):        # 共用檔放後面，同一檔同起日以它為準
        if os.path.exists(path):
            parts.append(pd.read_csv(path, dtype={"代號": str}, encoding="utf-8-sig").reindex(columns=cols))
    ep = pd.concat(parts, ignore_index=True)
    ep = ep[ep["代號"].str.fullmatch(r"\d{4}[A-Z]?", na=False)]       # 只要股票（權證、CB 另外算）
    ep = ep.drop_duplicates(["代號", "起"], keep="last").sort_values(["代號", "起"]).reset_index(drop=True)
    return ep


def main():
    cal = Cal()
    years = sorted(glob.glob("data/price_20*.csv"))[-2:]
    px = pd.concat([pd.read_csv(y, dtype={"代號": str}, encoding="utf-8-sig") for y in years], ignore_index=True)
    px = px.drop_duplicates(["代號", "日期"], keep="last").sort_values(["代號", "日期"])
    D = px["日期"].max()
    Dd = p(D)
    nxt = cal.step(Dd)
    by = {c: g for c, g in px.groupby("代號")}

    nb = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").set_index("代號")
    ep = episodes()
    marks = json.load(open("data/disp_marks.json", encoding="utf-8")) if os.path.exists("data/disp_marks.json") else {}

    def stats(code):
        g = by.get(code)
        if g is None or g.empty or g["日期"].iloc[-1] != D:
            return None
        cl = g["收"].astype(float).ffill().values
        vol = (g["成交股數"].astype(float).values / 1000).round()
        o = {"px": r1(cl[-1], 2), "chg": r1((cl[-1] / cl[-2] - 1) * 100, 2) if len(cl) > 1 else None,
             "vol": int(vol[-1]), "vr": r1(vol[-1] / vol[-6:-1].mean(), 2) if len(vol) > 5 and vol[-6:-1].mean() > 0 else None}
        if len(cl) >= 21:
            w = cl[-20:]
            ma, sd, ma0 = w.mean(), w.std(), cl[-21:-1].mean()
            o["pos"] = int(round(5 * (cl[-1] - ma) / sd)) if sd > 0 else 0
            o["slope"] = r1((ma / ma0 - 1) * 100)
            o["ma20"] = r1(ma, 2)
        o["_dates"], o["_cl"], o["_vol"] = list(g["日期"].values), cl, vol
        if code in nb.index:
            r = nb.loc[code]
            for k, n in (("m5", 5), ("m10", 10)):
                v = vol[-n:].sum()
                val = r.get(f"{n}日合計")
                o[k] = r1(val / v * 100) if pd.notna(val) and v > 0 and r.get("資料日") == D else None
            o["ind"] = r.get("主產業") if pd.notna(r.get("主產業")) else None
        return o

    def row(e):
        code = e["代號"]
        st = stats(code)
        s, ee = p(e["起"]), p(e["迄"])
        mine = ep[ep["代號"] == code]
        prior = mine[mine["起"] < e["起"]]
        win = f(cal_back(cal, s, 30))
        nth = int(e["次"]) if pd.notna(e["次"]) else None
        repeat = (nth >= 2) if nth else bool((prior["起"] >= win).any())
        out = cal.step(ee)
        mins = int(e["分鐘"]) if pd.notna(e["分鐘"]) else None
        days = int(e["天數"]) if pd.notna(e["天數"]) else cal.between(cal.step(s, -1), ee)
        rec = {"c": code, "n": e["名稱"], "m": e["市場"], "s": e["起"], "e": e["迄"], "out": f(out),
               "min": mins, "days": days, "nth": nth, "rep": repeat,
               "yr": int(((mine["起"] >= f"{Dd.year}/01/01") & (mine["起"] <= e["起"])).sum()),
               "day": cal.between(cal.step(s, -1), Dd) if s <= Dd else 0,
               "left": cal.between(Dd, ee) if ee > Dd else 0}
        if st:
            dates, cl = st.pop("_dates"), st.pop("_cl")
            st.pop("_vol")
            rec.update(st)
            # 基準價：處置起日前一交易日收盤；走勢：基準日前 10 天起到 D（最多 40 天）
            bi = max([i for i, d in enumerate(dates) if d < e["起"]], default=None)
            if bi is not None and s <= Dd:
                rec["base"] = r1(cl[bi], 2)
                rec["cum"] = r1((cl[-1] / cl[bi] - 1) * 100)
                seg = cl[bi:]
                rec["lo"] = r1((seg.min() / cl[bi] - 1) * 100)
                rec["hi"] = r1((seg.max() / cl[bi] - 1) * 100)
            ei = max([i for i, d in enumerate(dates) if d <= e["迄"]], default=None)
            if bi is not None and ee < Dd and ei is not None:        # 已出關：處置期間漲跌、出關後漲跌
                rec["dcum"] = r1((cl[ei] / cl[bi] - 1) * 100)
                rec["after"] = r1((cl[-1] / cl[ei] - 1) * 100)
            a = max(0, (bi if bi is not None else len(cl) - 30) - 12)
            a = max(a, len(cl) - 40)
            rec["sp"] = [r1(x, 2) for x in cl[a:]]
            rec["spd"] = dates[a]
            rec["si"] = next((i for i, d in enumerate(dates[a:]) if d >= e["起"]), None)
            rec["ei"] = next((i for i, d in enumerate(dates[a:]) if d >= e["迄"]), None)
        return rec

    # 每檔取最新一段（續關、重疊時以迄日最晚的為準）
    latest = ep.sort_values(["起", "迄"]).groupby("代號").tail(1)
    jail, soon, outs = [], [], []
    for _, e in latest.iterrows():
        s, ee = p(e["起"]), p(e["迄"])
        if s <= Dd <= ee:
            jail.append(row(e))
        elif s > Dd:
            soon.append(row(e))
        elif ee < Dd and cal.step(ee) >= cal_back(cal, Dd, 3):    # 最近 3 個交易日內出關的，留著看出關後表現
            outs.append(row(e))
    # 出關名單另外加：處置最後一天就是 D（下一個交易日出關）的已在 jail 裡，網頁依出關日分區
    warn = []
    for c, w in (marks.get("warn") or {}).items():
        if not re.fullmatch(r"\d{4}[A-Z]?", c):
            continue
        rec = {"c": c, "n": w.get("n"), "m": w.get("m"), "st": w.get("st") or "注意", "txt": w.get("txt"), "d": w.get("d")}
        st = stats(c)
        if st:
            for k in ("_dates", "_cl", "_vol"):
                st.pop(k)
            rec.update(st)
        prior = ep[ep["代號"] == c]
        rec["yr"] = int((prior["起"] >= f"{Dd.year}/01/01").sum())
        rec["rep"] = bool((prior["起"] >= f(cal_back(cal, nxt, 30))).any())
        warn.append(rec)
    order = {"必關股": 0}
    warn.sort(key=lambda r: (order.get(r["st"], 1), -int(re.sub(r"\D.*", "", r["st"][1:]) or 0) if r["st"].startswith("連") else 0, r["c"]))

    trading = []
    d = cal.step(Dd, -1)
    for _ in range(8):
        trading.append(f(d))
        d = cal.step(d)
    other = ep.copy()
    res = {"date": D, "next": f(nxt), "built": dt.datetime.now(TW).strftime("%Y/%m/%d %H:%M"),
           "marks_updated": marks.get("updated"), "trading": trading,
           "jail": sorted(jail, key=lambda r: (r["e"], r["c"])), "soon": soon, "out": outs, "warn": warn,
           "yearCount": int((other["起"] >= f"{Dd.year}/01/01").sum())}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{OUT}：資料日 {D}，坐牢中 {len(jail)}、將處置 {len(soon)}、近日出關 {len(outs)}、快處置 {len(warn)}", flush=True)
    for r in jail + soon + outs:
        print(f"  {r['c']} {r['n']} {r['s']}~{r['e']} 出關{r['out']} {r['min']}分 {'累犯' if r['rep'] else '初犯'} 次{r['nth']} 今年{r['yr']} "
              f"收{r.get('px')} {r.get('chg')}% 位階{r.get('pos')} 月斜{r.get('slope')} 累幅{r.get('cum')} 剩{r['left']} 主5 {r.get('m5')} 主10 {r.get('m10')}", flush=True)
    for r in warn:
        print(f"  快處置 {r['c']} {r['n']} {r['st']} 收{r.get('px')} {r.get('chg')}%", flush=True)


def cal_back(cal, d, n):
    for _ in range(n):
        d = cal.step(d, -1)
    return d


if __name__ == "__main__":
    main()
