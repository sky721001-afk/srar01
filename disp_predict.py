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


def first_clause(px, D):
    """px：價量長表（日期, 市場, 代號, 收）。回傳明天可能被列第一款的股票。"""
    x = px[px["代號"].str.fullmatch(r"\d{4}", na=False)]
    dates = sorted(x["日期"].unique())
    dates = dates[dates.index(D) - 12: dates.index(D) + 1]
    x = x[x["日期"].isin(dates)]
    mk = x.groupby("代號")["市場"].last()
    C = x.pivot_table(index="日期", columns="代號", values="收", aggfunc="last").sort_index()
    traded = C.loc[D].notna()
    C = C.ffill()
    P = (C / C.shift(1) - 1) * 100
    S5 = P.iloc[-5:].sum(min_count=5)          # D-4..D 五天
    S6 = P.iloc[-6:].sum(min_count=6)
    bad = (P.iloc[-6:].abs() > 10.6).any()     # 參考價調整過（除權息、減資）→ 略過
    base = C.iloc[-5]                          # 明天那段六天的第一天 = D-4
    cl = C.iloc[-1]
    sec = pd.read_csv("data/disp_sector.csv", dtype=str, encoding="utf-8-sig").set_index("代號")["產業別"] \
        if os.path.exists("data/disp_sector.csv") else pd.Series(dtype=str)
    grp = pd.Series({c: f"{mk.get(c)}-{sec.get(c, 'NA')}" for c in C.columns})
    ok = traded & ~bad & S5.notna()
    mS5 = S5[ok].groupby(mk.reindex(S5.index)[ok]).mean()
    gS5 = S5[ok].groupby(grp[ok]).mean()
    out = []
    for c in S5.index[ok]:
        m = mk.get(c)
        if m not in HI:
            continue
        s5, c0, b = S5[c], cl[c], base[c]
        mm, gg = mS5.get(m, 0.0), gS5.get(grp[c], 0.0)
        lim_up, lim_dn = dn_tick(c0 * 1.1), up_tick(c0 * 0.9)
        # 漲方向：明天漲幅 p（%）至少要多少
        dmin = max(DIFF + mm - s5, DIFF + gg - s5)
        a = max(HI[m] - s5 + EPS, dmin)
        bb = max(LO[m] - s5 + EPS, ((b + GAP[m]) / c0 - 1) * 100, dmin)
        for need, why in sorted(((a, "pct"), (bb, "gap"))):
            pr = max(up_tick(c0 * (1 + need / 100)), lim_dn)
            if pr <= lim_up:
                out.append(dict(c=c, m=m, dir="up", need=round(float(pr / c0 - 1) * 100, 2), price=float(pr), lim=float(lim_up),
                                why=why, s5=round(float(s5), 2), s6=round(float(S6[c]), 2), base=round(float(b), 2)))
                break
        # 跌方向
        dmax = min(-DIFF + mm - s5, -DIFF + gg - s5)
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
