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

from disp_predict import disposal_ahead, disposal_rules, first_clause, lim_k, sixth_clause, third_clause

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


CN = "零一二三四五六七八九十"


def roc(d):
    y, m, dd = d.split("/")
    return f"{int(y) - 1911}年{m}月{dd}日"


def notice_txt(c, st, note, dates, D):
    """官方「注意累計」名單沒列的（多半是處置中的股票），照每日注意公告排成和官方一樣的寫法。"""
    try:
        if note is None or D not in dates:
            return None
        i = dates.index(D)
        got = set(note.loc[note["代號"] == c, "日期"])
        if st.startswith("連"):
            n = int(st[1:])
            return f"{roc(dates[i - n + 1])}至{roc(D)}連續{CN[n]}次" if all(dates[i - j] in got for j in range(n)) else None
        if "中" in st:
            a, b = st.split("中")
            w = dates[i - int(a) + 1: i + 1]
            k = sum(d in got for d in w)
            return f"{roc(w[0])}至{roc(D)}等{CN[int(a)]}個營業日已有{CN[k]}次"
    except Exception:
        return None
    return None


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
            # 盤中重算用（disp.html）：最近 19 天收盤加總、平方加總、最近 20 天加總、最近 5 天均量
            o["lv"] = [r1(cl[-19:].sum(), 2), r1((cl[-19:] ** 2).sum(), 2), r1(w.sum(), 2), r1(vol[-5:].mean(), 1)]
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
    order = {"必關股": 0, "量到必關": 0.5}
    warn.sort(key=lambda r: (order.get(r["st"], 1), -int(re.sub(r"\D.*", "", r["st"][1:]) or 0) if r["st"].startswith("連") else 0, r["c"]))

    # 第一款預測：明天收盤到多少會被列注意（官方條文反推）
    f1, f1meta = [], {}
    try:
        f1, f1meta = first_clause(px, D)
    except Exception as ex:
        print("第一款預測失敗：", type(ex).__name__, ex, flush=True)
    f3 = []
    try:
        f3 = third_clause(px, D)
    except Exception as ex:
        print("第三款預測失敗：", type(ex).__name__, ex, flush=True)
    f6 = []
    try:
        f6 = sixth_rows(px, D, nb)
    except Exception as ex:
        print("第六款預測失敗：", type(ex).__name__, ex, flush=True)
    names = nb["名稱"].to_dict() if "名稱" in nb.columns else {}
    wst = {c: (w.get("st") or "注意") for c, w in (marks.get("warn") or {}).items()}
    jailset = {r["c"] for r in jail} | {r["c"] for r in soon}
    note = pd.read_csv("data/notice_hist.csv", dtype=str, encoding="utf-8-sig") if os.path.exists("data/notice_hist.csv") else None
    todayk = {}
    if note is not None:
        nd = note[note["日期"] == D]
        todayk = dict(zip(nd["代號"], nd["款"].fillna("")))
    for r in f1 + f3 + f6:
        st = stats(r["c"])
        if st:
            cl = st.pop("_cl"); st.pop("_dates"); st.pop("_vol")
            r.update({k: st.get(k) for k in ("px", "chg", "vol", "vr", "pos", "slope", "ind", "ma20", "m5", "m10", "lv")})
            r["sp"] = [r1(x, 2) for x in cl[-12:]]
        r["n"] = names.get(r["c"])
        r["warn"] = wst.get(r["c"])
        r["jail"] = r["c"] in jailset
        r["k"] = todayk.get(r["c"])
        mine = ep[ep["代號"] == r["c"]]
        r["yr"] = int((mine["起"] >= f"{Dd.year}/01/01").sum())
    alld = sorted(px["日期"].unique())
    rules = {}
    if note is not None:
        try:
            rules = disposal_rules(sorted(px["日期"].unique()), D, note, ep.rename(columns={}))
        except Exception as ex:
            print("處置條件計算失敗：", type(ex).__name__, ex, flush=True)
    for r in f1:
        r["disp"] = (rules.get(r["c"]) or {}).get("k1") or []
    f1.sort(key=lambda r: (not r["disp"], abs(r["need"])))
    for r in f3:
        r["disp"] = (rules.get(r["c"]) or {}).get("any") or []
        r["vx"] = round(r["vneed"] / max(r["v"], 1), 2)          # 明天的量要是今天的幾倍
        if r.get("sp") and len(r["sp"]) >= 5:
            r["base"] = r["sp"][-5]                                # 明天那段六天的第一天收盤
    f3.sort(key=lambda r: (not r["disp"], max(r["vx"], 1.0), abs(r["need"])))
    for r in f6:
        r["disp"] = (rules.get(r["c"]) or {}).get("any") or []
        r["vx"] = round(r["vneed"] / max(r["v"], 1), 2)
        c0 = float(r["px"]) if r.get("px") else None
        if c0:
            r["ahead"] = [{"k": k, "p": r["price"], "v": r["vneed"]} if r["price"] <= lim_k(c0, k)[0] else {"k": k} for k in (2, 3, 4)]
    f6.sort(key=lambda r: (not r["disp"], max(r["vx"], 1.0), abs(r["need"])))
    # 2～4 日門檻：第 k 個交易日收盤到多少會被列（中間幾天不知道，只看第 k 天比今天）
    try:
        ah1, ah3 = {}, {}
        for k in (2, 3, 4):
            for r in first_clause(px, D, k)[0]:
                ah1.setdefault((r["c"], r["dir"]), {})[k] = {"p": r["price"]}
            for r in third_clause(px, D, k):
                ah3.setdefault((r["c"], r["dir"]), {})[k] = {"p": r["price"], "v": r["vneed"]}
        dk = disposal_ahead(sorted(px["日期"].unique()), D, note, ep, {r["c"] for r in f1 + f3 + f6}) if note is not None else {}
        for r in f6:
            r["dk"] = (dk.get(r["c"]) or {}).get("k8")
        for rows, ah, mode in ((f1, ah1, "k1"), (f3, ah3, "k8")):
            for r in rows:
                a = ah.get((r["c"], r["dir"]), {})
                r["ahead"] = [dict(k=k, **a[k]) if k in a else {"k": k} for k in (2, 3, 4)]
                r["dk"] = (dk.get(r["c"]) or {}).get(mode)
    except Exception as ex:
        print("2～4 日門檻失敗：", type(ex).__name__, ex, flush=True)
    # 必關股：明天收在跌停（漲方向）或漲停（跌方向）都還是會被列第一款，而且列了就處置。
    must = {}
    for r in f1:
        v = rules.get(r["c"]) or {}
        if not (r["disp"] or v.get("any")) or not r.get("px"):
            continue
        lu, ld = lim_k(float(r["px"]), 1)
        if (r["dir"] == "up" and r["price"] <= ld) or (r["dir"] == "dn" and r["price"] >= lu):
            r["must"] = True
            r["warn"] = "必關股"
            must[r["c"]] = "跌停也會列第一款" if r["dir"] == "up" else "漲停也會列第一款"
    # 訊號歷史：必關股記在「必關那天」（下一個交易日），之後回測放空／出關買點用
    try:
        sig_log([dict(日期=f(nxt), 訊號="必關股", 代號=r["c"], 名稱=r.get("n"), 方向=r["dir"], 前收=r.get("px"),
                      位階=r.get("pos"), 月線距離=r1((float(r["px"]) / r["ma20"] - 1) * 100) if r.get("ma20") else None,
                      主5=r.get("m5"), 主10=r.get("m10"), 來源="即時") for r in f1 if r.get("must")])
    except Exception as ex:
        print("訊號歷史寫入失敗：", type(ex).__name__, ex, flush=True)
    # 量到必關：明天收跌停也過第六款的價門檻（本益比、淨值比），只差當天量，而且列了就處置
    must6 = {}
    for r in f6:
        if r["c"] in must or not r["disp"] or not r.get("px"):
            continue
        lu, ld = lim_k(float(r["px"]), 1)
        if r["price"] <= ld:
            r["warn"] = "量到必關"
            must6[r["c"]] = f"跌停也過第六款，量 ≥ {r['vneed']:,} 張就關" + ("（還要大戶集中）" if r.get("conc") else "")
    jper = {r["c"]: f"{r['s'][5:]}–{r['e'][5:]}" for r in jail + soon if r.get("s") and r.get("e")}
    for r in warn:
        r["disp"] = (rules.get(r["c"]) or {}).get("any") or []
        r["jail"] = r["c"] in jailset
    have = {r["c"] for r in warn}
    for c, v in rules.items():
        if c in have:
            continue
        st = f"連{v['n1']}" if "連3" in v["k1"] and v["k1"] == ["連3"] else (f"連{v['c5']}" if v["c5"] >= 4 else f"{9}中{v['n10']}")
        rec = {"c": c, "n": names.get(c), "st": st, "txt": "依官方注意公告推算", "disp": v["any"], "k1only": not v["any"],
               "jail": c in jailset, "mine": True, "txt2": notice_txt(c, st, note, alld, D)}
        sx = stats(c)
        if sx:
            for k in ("_dates", "_cl", "_vol"):
                sx.pop(k)
            rec.update(sx)
        mine = ep[ep["代號"] == c]
        rec["m"] = mine["市場"].iloc[-1] if len(mine) else None
        rec["yr"] = int((mine["起"] >= f"{Dd.year}/01/01").sum())
        rec["rep"] = bool((mine["起"] >= f(cal_back(cal, nxt, 30))).any())
        warn.append(rec)
    for r in warn:
        if r["c"] in jper:
            r["jd"] = jper[r["c"]]
    for r in warn:
        if r["c"] in must and r.get("st") != "必關股":
            r["was"], r["st"], r["why"] = r.get("st"), "必關股", must[r["c"]]
        elif r["c"] in must6 and r.get("st") not in ("必關股", "量到必關"):
            r["was"], r["st"], r["why"] = r.get("st"), "量到必關", must6[r["c"]]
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
           "yearCount": int((other["起"] >= f"{Dd.year}/01/01").sum()),
           "f1": f1, "f1meta": f1meta, "f3": f3, "f6": f6, "f6date": F6DATE.get("d")}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{OUT}：資料日 {D}，坐牢中 {len(jail)}、將處置 {len(soon)}、近日出關 {len(outs)}、快處置 {len(warn)}", flush=True)
    for r in jail + soon + outs:
        print(f"  {r['c']} {r['n']} {r['s']}~{r['e']} 出關{r['out']} {r['min']}分 {'累犯' if r['rep'] else '初犯'} 次{r['nth']} 今年{r['yr']} "
              f"收{r.get('px')} {r.get('chg')}% 位階{r.get('pos')} 月斜{r.get('slope')} 累幅{r.get('cum')} 剩{r['left']} 主5 {r.get('m5')} 主10 {r.get('m10')}", flush=True)
    for r in f1[:15]:
        print(f"  第一款 {r['c']} {r.get('n')} {r['dir']} 門檻{r['price']} ({r['need']}%) 2~4日{[a.get('p') for a in r.get('ahead', [])]} 處{r.get('dk')} 五日{r['s5']} {r.get('warn') or ''} {'處置中' if r['jail'] else ''} 今天款{r.get('k')}", flush=True)
    for r in f6[:10]:
        print("  第六款", r["c"], r.get("n"), "門檻", r["price"], f"({r['need']}%)", "量≥", r["vneed"], "今天", r["v"], "處" if r["disp"] else "", r.get("warn") or "", flush=True)
    for r in f3[:10]:
        print(f"  第三款 {r['c']} {r.get('n')} {r['dir']} 門檻{r['price']} ({r['need']}%) 量≥{r['vneed']} 今天{r['v']} {'處置' if r['disp'] else ''}", flush=True)
    for r in warn:
        print(f"  快處置 {r['c']} {r['n']} {r['st']} 收{r.get('px')} {r.get('chg')}% {r.get('why') or ''}", flush=True)


F6DATE = {}


def sixth_rows(px, D, nb):
    """第六款：讀本益比檔（data/pe_YYYY.csv）最近一天；如果比價量日舊，就按收盤比例換算到 D。"""
    files = sorted(glob.glob("data/pe_20*.csv"))[-2:]
    if not files:
        return []
    pe = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in files], ignore_index=True)
    pe = pe[pe["日期"] <= D]
    if pe.empty:
        return []
    d0 = pe["日期"].max()
    pe = pe[pe["日期"] == d0].copy()
    if d0 != D:
        c = px.pivot_table(index="日期", columns="代號", values="收", aggfunc="last")
        if d0 in c.index and D in c.index:
            ratio = (c.loc[D] / c.loc[d0]).reindex(pe["代號"]).values
            pe["本益比"] = pe["本益比"] * ratio
            pe["淨值比"] = pe["淨值比"] * ratio
        pe["日期"] = D
    F6DATE["d"] = d0
    sec = pd.read_csv("data/disp_sector.csv", dtype=str, encoding="utf-8-sig")
    iss = nb["發行張數"].dropna().to_dict() if "發行張數" in nb.columns else {}
    rows = sixth_clause(px, pe, iss, dict(zip(sec["代號"], sec["產業別"])), D)
    for r in rows:
        if r["price"] is None:                 # 同產業倍數到不了，只能靠單一券商／大戶集中
            r["price"], r["conc"] = r["price_c"], True
    return rows


SIG = "data/disp_signals.csv"
SIG_COLS = ["日期", "訊號", "代號", "名稱", "方向", "前收", "位階", "月線距離", "主5", "主10", "來源"]


def sig_log(rows):
    """訊號歷史：同一天同一檔同一訊號只留一筆（重跑以最後一次為準）。回補的列 來源=回測。"""
    old = pd.read_csv(SIG, dtype={"代號": str}, encoding="utf-8-sig") if os.path.exists(SIG) else pd.DataFrame(columns=SIG_COLS)
    new = pd.DataFrame(rows, columns=SIG_COLS)
    if new.empty and os.path.exists(SIG):
        return
    allr = pd.concat([old, new], ignore_index=True).drop_duplicates(["日期", "訊號", "代號"], keep="last")
    allr.sort_values(["日期", "訊號", "代號"]).to_csv(SIG, index=False, encoding="utf-8-sig")


def cal_back(cal, d, n):
    for _ in range(n):
        d = cal.step(d, -1)
    return d


if __name__ == "__main__":
    main()
