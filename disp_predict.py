"""處置專區：第一款（六日累積漲跌）明天的價格門檻。

官方條文（注意交易資訊第一款）：
  最近六個營業日（含當日）累積收盤價漲跌百分比
    上市 超過 32%，或超過 25% 且起迄兩日收盤價差達 50 元
    上櫃 超過 30%，或超過 23% 且起迄兩日收盤價差達 40 元
  且與全體、同類股同期間累積漲跌的差距都在 20 個百分點以上。

用 2025/11 以來的官方注意公告回測過（disp_history.py 的 notice_hist.csv）：
  ・累積漲跌 = 六天每日漲跌幅相加（公告上的百分比和這個算法 97.5% 到小數第二位一樣）
  ・價差 = 今天收盤 − 第一天收盤
  ・全體、同類股 = 同市場、同官方產業別（disp_sector.csv）所有股票累積漲跌的平均
  這樣算出的名單 96% 真的被公告，官方名單 93% 有算到。
明天的門檻：前五天已知，假設其他股票明天不動，反推明天收盤要到多少才會成立。
除權息、減資等參考價調整那幾天會失真，這種股票先略過。
"""
import math
import os

import numpy as np
import pandas as pd

HI = {"上市": 32.0, "上櫃": 30.0}
LO = {"上市": 25.0, "上櫃": 23.0}
GAP = {"上市": 50.0, "上櫃": 40.0}
DIFF = 20.0
EPS = 0.01


def tick(p):
    for lim, t in ((10, 0.01), (50, 0.05), (100, 0.1), (500, 0.5), (1000, 1.0)):
        if p < lim:
            return t
    return 5.0


def up_tick(x):
    t = tick(x)
    return round(math.ceil(round(x / t, 6)) * t, 2)


def dn_tick(x):
    t = tick(x)
    return round(math.floor(round(x / t, 6)) * t, 2)


def lim_k(c0, k):
    """連續 k 天漲停／跌停後的價（每天照升降單位算）。"""
    up = dn = c0
    for _ in range(k):
        up, dn = dn_tick(up * 1.1), up_tick(dn * 0.9)
    return up, dn


def first_clause(px, D, k=1):
    """px：價量長表（日期, 市場, 代號, 收）。回傳第 k 個交易日後可能被列第一款的股票。

    k > 1（2～4 日門檻）：中間幾天的漲跌不知道，只看第 k 天收盤比今天收盤的漲跌，
    六日裡已經知道的那幾天照實算；量和其他股票一樣假設不動。"""
    x = px[px["代號"].str.fullmatch(r"\d{4}", na=False)]
    dates = sorted(x["日期"].unique())
    dates = dates[dates.index(D) - 12: dates.index(D) + 1]
    x = x[x["日期"].isin(dates)]
    mk = x.groupby("代號")["市場"].last()
    C = x.pivot_table(index="日期", columns="代號", values="收", aggfunc="last").sort_index()
    traded = C.loc[D].notna()
    C = C.ffill()
    P = (C / C.shift(1) - 1) * 100
    kn = 6 - k
    S5 = P.iloc[-kn:].sum(min_count=kn)        # 那段六天裡已經知道的幾天（k=1：D-4..D 五天）
    S6 = P.iloc[-6:].sum(min_count=6)
    bad = (P.iloc[-6:].abs() > 10.6).any()     # 參考價調整過（除權息、減資）→ 略過
    base = C.iloc[-kn]                         # 那段六天的第一天收盤
    cl = C.iloc[-1]
    sec = pd.read_csv("data/disp_sector.csv", dtype=str, encoding="utf-8-sig").set_index("代號")["產業別"] \
        if os.path.exists("data/disp_sector.csv") else pd.Series(dtype=str)
    grp = pd.Series({c: f"{mk.get(c)}-{sec.get(c, 'NA')}" for c in C.columns})
    ok = traded & ~bad & S5.notna()
    mS5 = S5[ok].groupby(mk.reindex(S5.index)[ok]).mean()
    mN = S5[ok].groupby(mk.reindex(S5.index)[ok]).size()
    gS5 = S5[ok].groupby(grp[ok]).mean()
    gN = S5[ok].groupby(grp[ok]).size()
    out = []
    for c in S5.index[ok]:
        m = mk.get(c)
        if m not in HI:
            continue
        s5, c0, b = S5[c], cl[c], base[c]
        mm, gg = mS5.get(m, 0.0), gS5.get(grp[c], 0.0)
        # 平均裡也有這檔自己：它明天漲 p，平均跟著動 p/n，所以差距只長 p×(1-1/n)。
        # 同類只有它自己一檔（例如風青）→ 官方照樣列，同類差距不看。
        fm = 1 - 1 / max(int(mN.get(m, 1)), 2)
        ng = int(gN.get(grp[c], 1))
        fg = 1 - 1 / ng if ng > 1 else None
        lim_up, lim_dn = lim_k(c0, k)
        # 漲方向：明天漲幅 p（%）至少要多少
        dmin = (DIFF + mm - s5) / fm
        if fg:
            dmin = max(dmin, (DIFF + gg - s5) / fg)
        a = max(HI[m] - s5 + EPS, dmin)
        bb = max(LO[m] - s5 + EPS, ((b + GAP[m]) / c0 - 1) * 100, dmin)
        for need, why in sorted(((a, "pct"), (bb, "gap"))):
            pr = max(up_tick(c0 * (1 + need / 100)), lim_dn)
            if pr <= lim_up:
                out.append(dict(c=c, m=m, dir="up", need=round(float(pr / c0 - 1) * 100, 2), price=float(pr), lim=float(lim_up),
                                why=why, s5=round(float(s5), 2), s6=round(float(S6[c]), 2), base=round(float(b), 2)))
                break
        # 跌方向
        dmax = (-DIFF + mm - s5) / fm
        if fg:
            dmax = min(dmax, (-DIFF + gg - s5) / fg)
        a = min(-HI[m] - s5 - EPS, dmax)
        bb = min(-LO[m] - s5 - EPS, ((b - GAP[m]) / c0 - 1) * 100, dmax)
        for need, why in sorted(((a, "pct"), (bb, "gap")), reverse=True):
            pr = min(dn_tick(c0 * (1 + need / 100)), lim_up)
            if pr >= lim_dn and pr > 0:
                out.append(dict(c=c, m=m, dir="dn", need=round(float(pr / c0 - 1) * 100, 2), price=float(pr), lim=float(lim_dn),
                                why=why, s5=round(float(s5), 2), s6=round(float(S6[c]), 2), base=round(float(b), 2)))
                break
    out.sort(key=lambda r: abs(r["need"]))
    return out, {"mkt": {k: round(float(v), 2) for k, v in mS5.items()}}


# 第三款：六日累積漲跌 + 爆量
#   上市 累積漲跌超過 25%、上櫃 超過 27%，且當天成交量 ≥ 最近 60 個營業日（含當天）平均量的 5 倍，
#   且和全市場同期累積漲跌差 20 個百分點以上（同類股差距這款不看）。
#   成交量下限：上市 500 張（官方公告最小 504 張），上櫃 200 張（回測找到的）。
#   回測 2025/11 起 1,382 筆第三款公告：抓到 99%，算出的 87% 真的被列（其餘多半同天被列別款）。
# 明天的量門檻：V ≥ 5 × (前 59 天總量 + V) / 60  →  V ≥ 前 59 天總量 / 11
T3 = {"上市": 25.0, "上櫃": 27.0}
VMIN3 = {"上市": 500, "上櫃": 200}


def third_clause(px, D, k=1):
    """px：價量長表（日期, 市場, 代號, 收, 成交股數）。回傳第 k 個交易日後可能被列第三款的股票（價和量都要到）。
    k > 1：價同 first_clause；量假設中間幾天 0 張（權證小哥也是這樣算，南亞差 0.3%）。"""
    x = px[px["代號"].str.fullmatch(r"\d{4}", na=False)]
    dates = sorted(x["日期"].unique())
    i = dates.index(D)
    dates = dates[max(0, i - 60): i + 1]
    x = x[x["日期"].isin(dates)]
    mk = x.groupby("代號")["市場"].last()
    C = x.pivot_table(index="日期", columns="代號", values="收", aggfunc="last").sort_index()
    V = (x.pivot_table(index="日期", columns="代號", values="成交股數", aggfunc="last").sort_index()
         .reindex(index=C.index, columns=C.columns).astype(float) / 1000).fillna(0)
    traded = C.loc[D].notna()
    C = C.ffill()
    P = (C / C.shift(1) - 1) * 100
    kn = 6 - k
    S5 = P.iloc[-kn:].sum(min_count=kn)
    bad = (P.iloc[-6:].abs() > 10.6).any()
    cl = C.iloc[-1]
    sum59 = V.iloc[-(60 - k):].sum()
    nhist = C.notna().sum()
    ok = traded & ~bad & S5.notna() & (nhist >= 60)
    mS5 = S5[ok].groupby(mk.reindex(S5.index)[ok]).mean()
    mN3 = S5[ok].groupby(mk.reindex(S5.index)[ok]).size()
    out = []
    for c in S5.index[ok]:
        m = mk.get(c)
        if m not in T3:
            continue
        s5, c0, mm = S5[c], cl[c], mS5.get(m, 0.0)
        fm = 1 - 1 / max(int(mN3.get(m, 1)), 2)      # 平均裡也有它自己
        lim_up, lim_dn = lim_k(c0, k)
        vneed = int(max(VMIN3[m], math.ceil(sum59[c] / 11)))
        vavg = float(sum59[c] + V[c].iloc[-60]) / 60 if len(V) >= 60 else float(V[c].mean())
        base = dict(c=c, m=m, s5=round(float(s5), 2), vneed=vneed, v=int(round(V[c].iloc[-1])),
                    vavg=int(round(vavg)), lim=None)
        need = max(T3[m] - s5 + EPS, (DIFF + mm - s5) / fm)
        pr = max(up_tick(c0 * (1 + need / 100)), lim_dn)
        if pr <= lim_up:
            out.append(dict(base, dir="up", price=float(pr), lim=float(lim_up), need=round(float(pr / c0 - 1) * 100, 2)))
        need = min(-T3[m] - s5 - EPS, (-DIFF + mm - s5) / fm)
        pr = min(dn_tick(c0 * (1 + need / 100)), lim_up)
        if pr >= lim_dn and pr > 0:
            out.append(dict(base, dir="dn", price=float(pr), lim=float(lim_dn), need=round(float(pr / c0 - 1) * 100, 2)))
    out.sort(key=lambda r: abs(r["need"]))
    return out


def disposal_rules(dates, D, notes, hist):
    """明天再被列注意時，會不會觸發處置。

    notes：notice_hist（日期, 代號, 款）；hist：處置歷史（代號, 公告日）。
    回測 2025/12 起：上次處置公告日之後的注意才重新起算，處置中也照算；
    這樣算 974 次處置公告抓到 972 次，算出會處置的 100% 真的處置。
    回傳 {代號: {"k1": 列第一款就處置的條件, "any": 列第一到八款就處置的條件}}
    """
    di = {d: i for i, d in enumerate(dates)}
    if D not in di:
        return {}
    i = di[D]
    n = notes[notes["代號"].str.fullmatch(r"\d{4}", na=False)].copy()
    ks = n["款"].fillna("").str.split(",")
    n["k1"] = ks.apply(lambda l: "1" in l)
    n["k8"] = ks.apply(lambda l: any(k in {"1", "2", "3", "4", "5", "6", "7", "8"} for k in l))
    last = hist.groupby("代號")["公告日"].max()
    out = {}
    for c, g in n[n["日期"] >= dates[max(0, i - 30)]].groupby("代號"):
        if c in last.index:
            g = g[g["日期"] > last[c]]
        k1 = {di[d] for d in g.loc[g["k1"], "日期"] if d in di}
        k8 = {di[d] for d in g.loc[g["k8"], "日期"] if d in di}
        any_ = []
        if all(j in k8 for j in range(i - 3, i + 1)):
            any_.append("連5")
        if sum(j in k8 for j in range(i - 8, i + 1)) >= 5:
            any_.append("10中6")
        if sum(j in k8 for j in range(i - 28, i + 1)) >= 11:
            any_.append("30中12")
        one = (["連3"] if (i in k1 and i - 1 in k1) else []) + any_
        if one or any_:
            out[c] = {"k1": one, "any": any_,
                      "n1": sum(1 for j in range(i - 2, i + 1) if j in k1),
                      "c5": next((m for m in range(5) if (i - m) not in k8), 5),
                      "n10": sum(j in k8 for j in range(i - 8, i + 1)), "n30": sum(j in k8 for j in range(i - 28, i + 1))}
    return out


def disposal_ahead(dates, D, notes, hist, codes, kmax=4):
    """假設從明天起每天都被列注意，第幾天會處置。

    回傳 {代號: {"k1": 每天都列第一款時最早第幾天處置, "k8": 每天都列其他款（第一到八款、不是第一款）時}}，
    都到不了 kmax 就是 None。規則同 disposal_rules（上次處置公告後重新起算）。"""
    di = {d: i for i, d in enumerate(dates)}
    if D not in di:
        return {}
    i = di[D]
    n = notes[notes["代號"].str.fullmatch(r"\d{4}", na=False)].copy()
    ks = n["款"].fillna("").str.split(",")
    n["k1"] = ks.apply(lambda l: "1" in l)
    n["k8"] = ks.apply(lambda l: any(k in {"1", "2", "3", "4", "5", "6", "7", "8"} for k in l))
    n = n[n["日期"] >= dates[max(0, i - 30)]]
    last = hist.groupby("代號")["公告日"].max()
    gby = {c: g for c, g in n.groupby("代號")}
    out = {}
    for c in codes:
        g = gby.get(c)
        if g is not None and c in last.index:
            g = g[g["日期"] > last[c]]
        k1 = set() if g is None else {di[d] for d in g.loc[g["k1"], "日期"] if d in di}
        k8 = set() if g is None else {di[d] for d in g.loc[g["k8"], "日期"] if d in di}
        res = {}
        for mode in ("k1", "k8"):
            a1, a8 = set(k1), set(k8)
            res[mode] = None
            for kk in range(1, kmax + 1):
                j = i + kk
                a8.add(j)
                if mode == "k1":
                    a1.add(j)
                hit = (all(x in a8 for x in range(j - 4, j + 1)) or sum(x in a8 for x in range(j - 9, j + 1)) >= 6
                       or sum(x in a8 for x in range(j - 29, j + 1)) >= 12 or all(x in a1 for x in range(j - 2, j + 1)))
                if hit:
                    res[mode] = kk
                    break
        out[c] = res
    return out
