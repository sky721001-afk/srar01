"""地緣偷吃：找「同一組人」——幾個彼此很近的分點，在同一段期間只買不賣、慢慢吃貨。

資料：data/branch（每天每檔 買超前15＋賣超前15）、data/k（日K）、data/geo/branch.csv、data/geo/company.csv。

偷吃分點（某檔、某段期間 W 個交易日）：
  買超 ≥ max(MIN_LOT 張, 區間成交量的 MIN_SHARE%)，賣出 ≤ 買進的 MAX_SELL%，買超天數 ≥ MIN_DAYS。
群組：偷吃分點彼此距離 ≤ RADIUS 公里（70，台南到北港約 60 公里）就連在一起（A 近 B、B 近 C，三個算一組），至少 MIN_SIZE 家。
同步天數：群組裡 ≥2 家同一天都買超的天數。
橫盤：區間漲跌、收盤和月線（MA20）的距離，網頁可以篩。

低買高賣紀錄（每個分點）：過去每一次「偷吃」（40 日期間符合上面條件，同分點同檔 40 天內只算一次），
  之後 120 個交易日內，賣超累計到偷吃張數的一半：賣出收盤均價 > 偷吃成本（買進日收盤依張數加權）＝高賣，否則低賣；
  沒賣到一半＝還抱著。勝率＝高賣 ÷（高賣＋低賣＋抱著）。和高勝率分點頁同一套「賣一半、比價格」的規則，
  只是起點換成「偷吃」而不是單日大買（地方分點單日很少到 1,000 萬，大買的門檻會漏掉它們）。
  回測時只用「當天以前已經有結果」的紀錄，不偷看未來。

輸出：
  data/geo/group_rank.json   最新一天的地緣偷吃排行（20/40/60 日三種期間）
  data/geo/branch_track.json 每個分點的偷吃紀錄（給潛龍鏡）
  data/geo/group_bt.json     回測：出現群組之後 20/60 日的表現，和同時期其他股票比
用法：python group_scan.py [--bt-step 5]
"""
import argparse
import glob
import json
import math
import os
import time
from bisect import bisect_left
from datetime import datetime

import numpy as np
import pandas as pd

WS = [20, 40, 60]
MIN_LOT, MIN_SHARE, MAX_SELL, MIN_DAYS = 10, 1.0, 10.0, 3
RADIUS, MIN_SIZE = 70.0, 3
EP_W, EP_GAP, EP_H = 40, 40, 120
OUT = "data/geo"


def log(*a):
    print(*a, flush=True)


def km(la1, lo1, la2, lo2):
    la1, lo1, la2, lo2 = map(np.radians, (la1, lo1, la2, lo2))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(h))


def km1(a, b):
    la1, lo1, la2, lo2 = math.radians(a[0]), math.radians(a[1]), math.radians(b[0]), math.radians(b[1])
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def wilson_low(w, n, z=1.96):
    if n == 0:
        return 0.0
    p = w / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - r) / d


def load_branch():
    parts = []
    for d in sorted(glob.glob("data/branch/20[0-9][0-9]/[0-9][0-9][0-9][0-9]")):
        y, md = d.split("/")[-2:]
        day = f"{y}/{md[:2]}/{md[2:]}"
        for f in glob.glob(d + "/*.csv"):
            try:
                x = pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig")
            except Exception:
                continue
            x["日期"] = day
            parts.append(x)
    br = pd.concat(parts, ignore_index=True)
    br = br.groupby(["代號", "日期", "分點"], as_index=False)[["買進", "賣出"]].sum()
    return br


def load_k(first):
    fs = sorted(glob.glob("data/k/20[0-9][0-9]/*.csv"))
    fs = [f for f in fs if int(f.split("/")[2]) >= int(first[:4]) - 1]
    df = pd.concat((pd.read_csv(f, usecols=["代號", "日期", "高", "收", "張"], dtype={"代號": str}, encoding="utf-8-sig")
                    for f in fs), ignore_index=True)
    df = df[df["代號"].str.fullmatch(r"[1-9]\d{3}")].drop_duplicates(["代號", "日期"]).sort_values(["代號", "日期"])
    df["ma20"] = df.groupby("代號")["收"].transform(lambda s: s.rolling(20, min_periods=15).mean())
    return df


def load_geo():
    b = pd.read_csv(f"{OUT}/branch.csv", dtype=str, encoding="utf-8")
    b = b[b["lat"].notna() & (b["lat"] != "")]
    bc = {r.分點: (float(r.lat), float(r.lng)) for r in b.itertuples()}
    c = pd.read_csv(f"{OUT}/company.csv", dtype=str, encoding="utf-8")
    c = c[c["lat"].notna() & (c["lat"] != "")]
    cc = {r.代號: (float(r.lat), float(r.lng)) for r in c.itertuples()}
    return bc, cc


def area(lat, lng):
    if lng > 121.35 and lat < 24.9:
        return "東部"
    if lat >= 24.6:
        return "北部"
    if lat >= 23.5:
        return "中部"
    return "南部"


def clusters(idx, coords):
    """單一連結：距離 ≤ RADIUS 就同組。idx：候選分點的欄位編號；coords：(lat,lng) 或 None"""
    n = len(idx)
    par = list(range(n))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for i in range(n):
        if coords[i] is None:
            continue
        for j in range(i + 1, n):
            if coords[j] is None:
                continue
            if km1(coords[i], coords[j]) <= RADIUS:
                par[f(i)] = f(j)
    g = {}
    for i in range(n):
        if coords[i] is not None:
            g.setdefault(f(i), []).append(idx[i])
    return [v for v in g.values() if len(v) >= MIN_SIZE]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bt-step", type=int, default=5, help="回測每隔幾個交易日看一次")
    ap.add_argument("--probe", default="", help="只印某檔某天的群組，例如 6241:2026/12/10:44")
    args = ap.parse_args()
    t0 = time.time()
    br = load_branch()
    bdays = sorted(br["日期"].unique())
    k = load_k(bdays[0])
    bc, cc = load_geo()
    names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)
    log(f"載入：分點 {len(br):,} 列 {len(bdays)} 天（{bdays[0]}～{bdays[-1]}），K {len(k):,} 列，"
        f"分點座標 {len(bc)}，公司座標 {len(cc)}，{time.time()-t0:.0f}s")

    known = []
    if os.path.exists(f"{OUT}/known_groups.json"):
        known = json.load(open(f"{OUT}/known_groups.json", encoding="utf-8"))

    def known_of(names_):
        s_ = set(names_)
        best = None
        for kg in known:
            hit = len(s_ & set(kg["br"]))
            if hit >= 3 and hit >= len(kg["br"]) * 0.5 and (not best or hit > best[1]):
                best = (kg, hit)
        return best[0] if best else None

    # 集團：data/geo/conglomerates.csv（集團,代號,來源，來源寫出處）優先；
    # 沒寫在裡面的股票，用富邦「公司互動」的直接被投資關係（data/relations.csv）當「相關公司」。
    nb = {}
    if os.path.exists("data/relations.csv"):
        rel = pd.read_csv("data/relations.csv", dtype=str, encoding="utf-8-sig")
        for r in rel[rel["類型"] == "台股"].itertuples():
            nb.setdefault(r.代號, set()).add(r.對象代號)
            nb.setdefault(r.對象代號, set()).add(r.代號)
    manual = {}
    msrc = {}
    if os.path.exists(f"{OUT}/conglomerates.csv"):
        for r in pd.read_csv(f"{OUT}/conglomerates.csv", dtype=str, encoding="utf-8-sig").itertuples():
            manual.setdefault(r.集團, []).append(r.代號)
            msrc[(r.集團, r.代號)] = r.來源
    conglom = {}      # 代號 → (集團名稱, 成員, 來源)；手動檔優先，其他只看直接的投資關係（不一路連下去，免得連成一大串）
    for c_, ns in nb.items():
        conglom[c_] = ("", sorted(ns | {c_}), "公司互動")
    for nm, cs in manual.items():
        for c_ in cs:
            conglom[c_] = (nm, sorted(set(cs)), msrc.get((nm, c_), "手動"))
    with open(f"{OUT}/conglom.json", "w", encoding="utf-8") as f:
        json.dump({c_: [v[0], v[1], v[2]] for c_, v in conglom.items()}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"集團：{len(conglom)} 檔有同集團股票")

    def same_cg(a, b):
        return a in conglom and b in conglom.get(a, ("", []))[1]

    bdset = set(bdays)
    kg = {c: s for c, s in k.groupby("代號", sort=False)}     # 每檔日K（名稱 kg 不要在下面重複用）
    episodes = []          # (分點, 代號, 偷吃日, 結果日, 結果, 張, 成本, r20, r60)
    # 每檔的陣列用到才算、只留最近一檔（全部留著會用掉幾十 GB 記憶體）
    br = br.sort_values(["代號", "日期"]).reset_index(drop=True)
    codes_arr = br["代號"].values
    ucodes, starts = np.unique(codes_arr, return_index=True)
    ends = list(starts[1:]) + [len(br)]
    span = {c: (a, b) for c, a, b in zip(ucodes, starts, ends)}

    def build(code):
        kk = kg.get(code)
        if kk is None or code not in span:
            return None
        kk = kk[kk["日期"] >= bdays[0]]
        kk = kk[kk["日期"].isin(bdset)].reset_index(drop=True)
        if len(kk) < 30:
            return None
        days = kk["日期"].tolist()
        di = {d: i for i, d in enumerate(days)}
        a, b = span[code]
        s = br.iloc[a:b]
        s = s[s["日期"].isin(di)]
        bn = sorted(s["分點"].unique())
        bi = {b_: i for i, b_ in enumerate(bn)}
        nd, nb = len(days), len(bn)
        B = np.zeros((nd + 1, nb), np.float32)
        S = np.zeros((nd + 1, nb), np.float32)
        r_ = s["日期"].map(di).values + 1
        c_ = s["分點"].map(bi).values
        B[r_, c_] = s["買進"].values
        S[r_, c_] = s["賣出"].values
        NET = B - S
        BD = (NET > 0).astype(np.int16)
        cB, cS, cBD = B.cumsum(0), S.cumsum(0), BD.cumsum(0)
        close = kk["收"].values.astype(float)
        high = kk["高"].values.astype(float)
        vol = np.concatenate([[0], kk["張"].values.astype(float).cumsum()])
        cBV = (B[1:] * close[:, None]).cumsum(0)
        cBV = np.vstack([np.zeros((1, nb), np.float32), cBV])
        return dict(days=days, bn=bn, NET=NET, cB=cB, cS=cS, cBD=cBD, cBV=cBV,
                    close=close, high=high, vol=vol, ma20=kk["ma20"].values.astype(float))

    class Lazy:
        def __init__(self):
            self.ok = [c for c in ucodes if c in kg]
            self.last = (None, None)

        def __getitem__(self, c):
            if self.last[0] != c:
                self.last = (c, build(c))
            if self.last[1] is None:
                raise KeyError(c)
            return self.last[1]

        def items(self):
            for c in self.ok:
                d = self.get(c)
                if d is not None:
                    yield c, d

        def get(self, c):
            try:
                return self[c]
            except KeyError:
                return None
    stock_data = Lazy()

    for code, d in stock_data.items():
        days, NET, cB, cS, cBD, cBV, close, vol = (d["days"], d["NET"], d["cB"], d["cS"], d["cBD"], d["cBV"], d["close"], d["vol"])
        bn = d["bn"]
        nd = len(days)
        # ---- 偷吃紀錄（EP_W 日期間） ----
        W = EP_W
        if nd > W:
            wB = cB[W + 1:] - cB[1:nd + 1 - W]
            wS = cS[W + 1:] - cS[1:nd + 1 - W]
            wD = cBD[W + 1:] - cBD[1:nd + 1 - W]
            wV = (vol[W:] - vol[:nd + 1 - W])[1:, None]
            wN = wB - wS
            ok = (wN >= np.maximum(MIN_LOT, wV * MIN_SHARE / 100)) & (wS <= wB * MAX_SELL / 100) & (wD >= MIN_DAYS)
            ts, bs = np.nonzero(ok)
            last = {}
            for t, b in zip(ts, bs):
                T = t + W - 1 + 1 - 1      # 期間最後一天（days 的索引）
                T = t + W - 1
                if b in last and T - last[b] < EP_GAP:
                    continue
                last[b] = T
                q = float(wN[t, b])
                cost = float((cBV[T + 1, b] - cBV[T + 1 - W, b]) / max(1.0, cB[T + 1, b] - cB[T + 1 - W, b]))
                need, got, amt, res, rday = 0.5 * q, 0.0, 0.0, None, None
                for j in range(T + 1, min(nd, T + 1 + EP_H)):
                    x = NET[j + 1, b]
                    if x < 0:
                        take = min(-x, need - got)
                        got += take
                        amt += take * close[j]
                        if got >= need - 1e-9:
                            res = "高賣" if amt / got > cost else "低賣"
                            rday = days[j]
                            break
                # 分點自己的報酬：賣到一半就用它的賣出均價（之後的漲跌不算），還抱著就用期滿那天收盤
                if res is not None:
                    hret = (amt / got / cost - 1) * 100
                elif nd - 1 - T >= EP_H:
                    res, rday = "抱著", days[T + EP_H]
                    hret = (close[T + EP_H] / cost - 1) * 100
                else:
                    hret = None
                r20 = (close[T + 20] / close[T] - 1) * 100 if T + 20 < nd else None
                r60 = (close[T + 60] / close[T] - 1) * 100 if T + 60 < nd else None
                episodes.append((bn[b], code, days[T], rday, res, q, cost, r20, r60, hret))
    log(f"每檔陣列 {len(stock_data.ok)} 檔，偷吃紀錄 {len(episodes):,} 筆，{time.time()-t0:.0f}s")

    ep = pd.DataFrame(episodes, columns=["分點", "代號", "日期", "結果日", "結果", "張", "成本", "r20", "r60", "報酬"])
    # 每個分點：依「結果日」排序的累計，回測查「某天以前已知」用
    track_hist = {}
    for b, s in ep[ep["結果"].notna()].sort_values("結果日").groupby("分點"):
        track_hist[b] = (s["結果日"].tolist(), np.cumsum((s["結果"] == "高賣").values), np.arange(1, len(s) + 1),
                         np.cumsum(s["報酬"].fillna(0).values))

    def track(b, before=None):
        h = track_hist.get(b)
        if not h:
            return 0, 0, 0.0
        if before is None:
            return int(h[2][-1]), int(h[1][-1]), float(h[3][-1])
        i = bisect_left(h[0], before)
        return (int(h[2][i - 1]), int(h[1][i - 1]), float(h[3][i - 1])) if i else (0, 0, 0.0)

    def groups_at(code, T, W, before=None):
        d = stock_data[code]
        if T + 1 - W < 0:
            return [], None
        wB = d["cB"][T + 1] - d["cB"][T + 1 - W]
        wS = d["cS"][T + 1] - d["cS"][T + 1 - W]
        wD = d["cBD"][T + 1] - d["cBD"][T + 1 - W]
        wV = d["vol"][T + 1] - d["vol"][T + 1 - W]
        wN = wB - wS
        ok = (wN >= max(MIN_LOT, wV * MIN_SHARE / 100)) & (wS <= wB * MAX_SELL / 100) & (wD >= MIN_DAYS)
        idx = np.nonzero(ok)[0].tolist()
        info = dict(vol=wV, cand=[d["bn"][i] for i in idx])
        if len(idx) < MIN_SIZE:
            return [], info
        co = [bc.get(d["bn"][i]) for i in idx]
        out = []
        for g in clusters(idx, co):
            net = float(wN[g].sum())
            seg = d["NET"][T + 2 - W:T + 2, g] > 0
            sync = int((seg.sum(1) >= 2).sum())
            n_, w_, rs_ = 0, 0, 0.0
            for i in g:
                a, b_, c_ = track(d["bn"][i], before)
                n_ += a
                w_ += b_
                rs_ += c_
            out.append(dict(g=g, net=net, share=net / wV * 100 if wV else 0, sync=sync, tn=n_, tw=w_, tr=rs_ / n_ if n_ else None,
                            lo=wilson_low(w_, n_) * 100))
        return out, info

    if args.probe:
        for p in args.probe.split(","):
            code, day, W = p.split(":")
            d = stock_data[code]
            T = d["days"].index(day)
            gs, info = groups_at(code, T, int(W))
            log(f"{code} {day} {W}日 成交量 {info and info['vol']}：{len(gs)} 組")
            for g in gs:
                log(f"  買超 {g['net']:.0f} 佔量 {g['share']:.1f} 同步 {g['sync']} 紀錄 {g['tw']}/{g['tn']}："
                    + "、".join(d["bn"][i] for i in g["g"]))
        return

    # ---------- 最新一天排行 ----------
    rank = {}
    latest = bdays[-1]
    for W in WS:
        rows = []
        for code, d in stock_data.items():
            if d["days"][-1] != latest:
                continue
            T = len(d["days"]) - 1
            gs, info = groups_at(code, T, W)
            if not gs:
                continue
            cl = d["close"]
            chg = (cl[T] / cl[T - W] - 1) * 100 if T - W >= 0 else None
            ma = d["ma20"][T]
            hi = float(np.nanmax(d["high"][T + 1 - W:T + 1]))
            cpos = cc.get(code)
            for g in gs:
                mem = []
                for i in sorted(g["g"], key=lambda i: -(d["cB"][T + 1, i] - d["cB"][T + 1 - W, i] - d["cS"][T + 1, i] + d["cS"][T + 1 - W, i])):
                    bnm = d["bn"][i]
                    bb = float(d["cB"][T + 1, i] - d["cB"][T + 1 - W, i])
                    ss = float(d["cS"][T + 1, i] - d["cS"][T + 1 - W, i])
                    la, lo = bc[bnm]
                    dk = round(float(km(la, lo, *cpos)), 1) if cpos else None
                    tn, tw, _ = track(bnm)
                    mem.append([bnm, int(bb - ss), int(bb), int(ss), dk, round(la, 4), round(lo, 4), tn, tw])
                lats = [m[5] for m in mem]
                lngs = [m[6] for m in mem]
                dists = [m[4] for m in mem if m[4] is not None]
                # 群組每天合計買超（期間內），畫小圖用
                daily = d["NET"][T + 2 - W:T + 2, g["g"]].sum(1)
                rows.append({
                    "c": code, "n": names.get(code, ""), "area": area(float(np.mean(lats)), float(np.mean(lngs))),
                    "m": mem, "net": int(g["net"]), "share": round(g["share"], 1), "sync": g["sync"],
                    "chg": round(chg, 1) if chg is not None else None,
                    "ma": round((cl[T] / ma - 1) * 100, 1) if ma == ma and ma else None,
                    "hi": round((cl[T] / hi - 1) * 100, 1), "close": round(float(cl[T]), 2),
                    "d0": d["days"][T + 1 - W], "d1": d["days"][T],
                    "dmin": min(dists) if dists else None, "davg": round(float(np.mean(dists)), 1) if dists else None,
                    "tn": g["tn"], "tw": g["tw"], "lo": round(g["lo"], 1),
                    "tr": None if g["tr"] is None else round(g["tr"], 1),
                    "kn": (lambda kg: kg["name"] if kg else None)(known_of([m[0] for m in mem])),
                    "same": (lambda kg: bool(kg and kg.get("c") and kg["c"] != code and same_cg(code, kg["c"])))(known_of([m[0] for m in mem])),
                    "jt": [conglom[code][0], [c_ for c_ in conglom[code][1] if c_ != code][:8]] if code in conglom else None,
                    "cum": [int(x) for x in np.cumsum(daily)],
                    "px": [round(float(x), 2) for x in cl[T + 1 - W:T + 1]],
                })
        rows.sort(key=lambda r: (-(r["share"] * (0.5 + r["lo"] / 100))))
        rank[str(W)] = rows
        log(f"排行 {W} 日：{len(rows)} 組")

    os.makedirs(OUT, exist_ok=True)
    cpos_out = {c: [round(cc[c][0], 4), round(cc[c][1], 4)] for c in cc}
    with open(f"{OUT}/group_rank.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "date": latest, "range": [bdays[0], bdays[-1]],
                   "rule": {"min_lot": MIN_LOT, "min_share": MIN_SHARE, "max_sell": MAX_SELL, "min_days": MIN_DAYS,
                            "radius": RADIUS, "min_size": MIN_SIZE, "ep_w": EP_W, "ep_h": EP_H},
                   "rank": rank}, f, ensure_ascii=False, separators=(",", ":"))

    # ---------- 分點紀錄（給潛龍鏡） ----------
    bt = {}
    for b, s in ep.groupby("分點"):
        dec = s[s["結果"].notna()]
        n_, w_ = len(dec), int((dec["結果"] == "高賣").sum())
        hr = dec["報酬"].dropna()
        bt[b] = [n_, w_, round(wilson_low(w_, n_) * 100, 1), round(float(hr.mean()), 1) if len(hr) else None, len(s)]
    with open(f"{OUT}/branch_track.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "cols": ["次數", "高賣", "信心下限", "平均報酬（只算抱著期間）", "全部含未定"],
                   "br": bt}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"分點紀錄 {len(bt)} 個，{time.time()-t0:.0f}s")

    # ---------- 回測 ----------
    res, hist_groups, known_hits = [], [], {}
    for code, d in stock_data.items():
        nd = len(d["days"])
        cl, hg = d["close"], d["high"]
        for T in range(60, nd - 1, args.bt_step):
            r20 = (cl[T + 20] / cl[T] - 1) * 100 if T + 20 < nd else np.nan
            r60 = (cl[T + 60] / cl[T] - 1) * 100 if T + 60 < nd else np.nan
            mx60 = (np.max(hg[T + 1:min(nd, T + 61)]) / cl[T] - 1) * 100 if T + 60 < nd else np.nan
            prev_hi = np.max(hg[T - 59:T + 1])
            brk = float(np.max(hg[T + 1:T + 21]) > prev_hi) if T + 20 < nd else np.nan
            chg = (cl[T] / cl[T - 40] - 1) * 100
            ma = d["ma20"][T]
            mad = (cl[T] / ma - 1) * 100 if ma == ma and ma else np.nan
            gs, info_ = groups_at(code, T, 40, before=d["days"][T])
            for g in gs:
                hist_groups.append((code, d["days"][T], tuple(sorted(d["bn"][i] for i in g["g"])), g["share"], g["net"]))
            if info_ and known:
                cs = set(info_["cand"])
                for kgp in known:
                    hit = sorted(cs & set(kgp["br"]))
                    if len(hit) >= 3:
                        known_hits.setdefault(kgp["name"], []).append((code, d["days"][T], hit, r60 if r60 == r60 else None, mx60 if mx60 == mx60 else None))
            best = max(gs, key=lambda g: g["share"]) if gs else None
            res.append((code, d["days"][T], r20, r60, mx60, brk, chg, mad,
                        len(gs), best["share"] if best else 0, len(best["g"]) if best else 0,
                        best["sync"] if best else 0, best["tn"] if best else 0, best["lo"] if best else 0))
    bt_df = pd.DataFrame(res, columns=["代號", "日期", "r20", "r60", "mx60", "brk", "chg", "ma", "ng", "share", "size", "sync", "tn", "lo"])
    log(f"回測樣本 {len(bt_df):,}（每 {args.bt_step} 天看一次），{time.time()-t0:.0f}s")

    def summ(x):
        x20 = x[x["r20"].notna()]
        x60 = x[x["r60"].notna()]
        return {"n": int(len(x20)), "w20": round(float((x20["r20"] > 0).mean() * 100), 1) if len(x20) else None,
                "r20": round(float(x20["r20"].mean()), 2) if len(x20) else None,
                "n60": int(len(x60)), "w60": round(float((x60["r60"] > 0).mean() * 100), 1) if len(x60) else None,
                "r60": round(float(x60["r60"].mean()), 2) if len(x60) else None,
                "mx60": round(float(x60["mx60"].median()), 1) if len(x60) else None,
                "brk": round(float(x20["brk"].mean() * 100), 1) if len(x20) else None}

    quiet = (bt_df["chg"].abs() <= 10) & (bt_df["ma"].abs() <= 5)
    has = bt_df["ng"] > 0
    cases = {
        "全部": bt_df,
        "橫盤（40日漲跌 ±10、離月線 ±5）": bt_df[quiet],
        "有群組": bt_df[has],
        "橫盤＋有群組": bt_df[quiet & has],
        "橫盤＋群組買超 ≥5% 成交量": bt_df[quiet & has & (bt_df["share"] >= 5)],
        "橫盤＋群組買超 ≥10% 成交量": bt_df[quiet & has & (bt_df["share"] >= 10)],
        "橫盤＋群組 ≥5 家": bt_df[quiet & has & (bt_df["size"] >= 5)],
        "橫盤＋群組有紀錄 ≥10 次且信心下限 ≥50": bt_df[quiet & has & (bt_df["tn"] >= 10) & (bt_df["lo"] >= 50)],
        "橫盤＋群組有紀錄 ≥10 次但信心下限 <40": bt_df[quiet & has & (bt_df["tn"] >= 10) & (bt_df["lo"] < 40)],
        "橫盤＋買超≥5%＋信心下限 ≥50": bt_df[quiet & has & (bt_df["share"] >= 5) & (bt_df["tn"] >= 10) & (bt_df["lo"] >= 50)],
    }
    out = {k_: summ(v) for k_, v in cases.items()}
    for k_, v in out.items():
        log(f"  {k_}：{v}")
    # 範例：橫盤＋群組，之後 60 日最大漲幅最多的幾個
    ex = bt_df[quiet & has & bt_df["mx60"].notna()].sort_values("mx60", ascending=False).head(15)
    with open(f"{OUT}/group_bt.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "range": [bdays[0], bdays[-1]], "step": args.bt_step,
                   "window": 40, "cases": out,
                   "examples": [[r.代號, names.get(r.代號, ""), r.日期, round(r.share, 1), int(r.size), round(r.mx60, 1),
                                 None if pd.isna(r.r60) else round(r.r60, 1)] for r in ex.itertuples()]},
                  f, ensure_ascii=False, separators=(",", ":"))
    # ---------- 分點指紋：同一組分點在不同股票重複出現 ----------
    eps = []      # 每檔股票一段期間（相隔 60 個交易日內的群組合併）的分點集合
    day_ix = {d_: i for i, d_ in enumerate(bdays)}
    for code, s_ in pd.DataFrame(hist_groups, columns=["c", "d", "m", "sh", "net"]).groupby("c") if hist_groups else []:
        cur = None
        for r in s_.sort_values("d").itertuples():
            if cur and day_ix[r.d] - day_ix[cur["d1"]] <= 60:
                cur["m"] |= set(r.m)
                cur["d1"] = r.d
                cur["net"] = max(cur["net"], r.net)
            else:
                if cur:
                    eps.append(cur)
                cur = {"c": code, "d0": r.d, "d1": r.d, "m": set(r.m), "net": r.net}
        if cur:
            eps.append(cur)
    n = len(eps)
    par = list(range(n))

    def fp(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    inv = {}
    for i, e in enumerate(eps):
        for b in e["m"]:
            inv.setdefault(b, []).append(i)
    for i, e in enumerate(eps):
        cnt = {}
        for b in e["m"]:
            for j in inv[b]:
                if j > i and eps[j]["c"] != e["c"]:
                    cnt[j] = cnt.get(j, 0) + 1
        for j, c_ in cnt.items():
            if c_ >= 3 and c_ / len(e["m"] | eps[j]["m"]) >= 0.4:
                par[fp(i)] = fp(j)
    fam = {}
    for i in range(n):
        fam.setdefault(fp(i), []).append(eps[i])
    fams = []
    for lst in fam.values():
        stocks = {e["c"] for e in lst}
        if len(stocks) < 3:
            continue
        freq = {}
        for e in lst:
            for b in e["m"]:
                freq[b] = freq.get(b, 0) + 1
        core = sorted([b for b, f_ in freq.items() if f_ >= max(2, len(lst) * 0.5)], key=lambda b: -freq[b])
        if len(core) < 3:
            continue
        la = np.mean([bc[b][0] for b in core if b in bc])
        lo = np.mean([bc[b][1] for b in core if b in bc])
        fams.append({"core": core, "area": area(la, lo), "n": len(stocks),
                     "eps": sorted([[e["c"], names.get(e["c"], ""), e["d0"], e["d1"], len(e["m"] & set(core))] for e in lst],
                                   key=lambda x: x[2], reverse=True)[:40]})
    fams.sort(key=lambda f_: -f_["n"])
    kh = {}
    for nm, lst in known_hits.items():
        by = {}
        for c_, d_, hit, r60, mx in lst:
            x = by.setdefault(c_, {"c": c_, "n": names.get(c_, ""), "d0": d_, "d1": d_, "hit": set(), "mx": mx})
            x["d1"] = d_
            x["hit"] |= set(hit)
            if mx is not None and (x["mx"] is None or mx > x["mx"]):
                x["mx"] = mx
        org = next((kg.get("c") for kg in known if kg["name"] == nm), None)
        kh[nm] = sorted([[v["c"], v["n"], v["d0"], v["d1"], sorted(v["hit"]), None if v["mx"] is None else round(v["mx"], 1),
                          bool(org and v["c"] != org and same_cg(v["c"], org))]
                         for v in by.values()], key=lambda x: x[3], reverse=True)
    with open(f"{OUT}/fingerprints.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "range": [bdays[0], bdays[-1]],
                   "families": fams[:80], "known": kh}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"分點指紋：{len(eps)} 段群組，重複出現的組合 {len(fams)} 個；已命名組合出現："
        + "；".join(f"{k_} {len(v)} 檔" for k_, v in kh.items()))
    log(f"完成 {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
