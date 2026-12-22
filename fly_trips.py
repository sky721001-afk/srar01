"""飆股手背後是誰：每組分點的「整趟」戰績（和「戰」同一套算法：偷吃 → 120 天內賣掉一半＝高賣／低賣，沒賣到一半＝抱著；
價格張數還原除權息、減資）。算兩種：對到的那幾檔、這個分點全部股票。寫回 data/top10/fly_reverse.json 的 trip／all。"""
import glob, json, math, os, sys, time
import numpy as np, pandas as pd
import adjust
MIN_LOT, MIN_SHARE, MAX_SELL, MIN_DAYS = 10, 1.0, 10.0, 3
EP_W, EP_GAP, EP_H = 40, 40, 120
FR = "data/top10/fly_reverse.json"
J = json.load(open(FR, encoding="utf-8"))
BRS = {g["br"] for g in J["groups"]}
t0 = time.time()
parts = []
for d in sorted(glob.glob("data/branch/20[0-9][0-9]/[0-9][0-9][0-9][0-9]")):
    y, md = d.split("/")[-2:]
    day = f"{y}/{md[:2]}/{md[2:]}"
    for f in glob.glob(d + "/*.csv"):
        try:
            x = pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig")
        except Exception:
            continue
        x = x[x["分點"].isin(BRS)]
        if len(x):
            x["日期"] = day
            parts.append(x)
br = pd.concat(parts, ignore_index=True)
br = br.groupby(["代號", "日期", "分點"], as_index=False)[["買進", "賣出"]].sum()
br = adjust.adj_lots(br, cols=("買進", "賣出"))
bdays = sorted(br["日期"].unique())
fs = sorted(glob.glob("data/k/20[0-9][0-9]/*.csv"))
k = pd.concat((pd.read_csv(f, usecols=["代號", "日期", "收", "張"], dtype={"代號": str}, encoding="utf-8-sig") for f in fs), ignore_index=True)
k = k[k["代號"].str.fullmatch(r"[1-9]\d{3}")].drop_duplicates(["代號", "日期"]).sort_values(["代號", "日期"]).reset_index(drop=True)
k = adjust.adj_k(k)
print("載入", len(br), len(k), f"{time.time()-t0:.0f}s", flush=True)
bdset = set(bdays)
kg = {c: s for c, s in k.groupby("代號", sort=False)}
br = br.sort_values(["代號", "日期"]).reset_index(drop=True)
eps = []
LAST = {}
for code, s0 in br.groupby("代號", sort=False):
    kk = kg.get(code)
    if kk is None:
        continue
    kk = kk[kk["日期"].isin(bdset)].reset_index(drop=True)
    if len(kk) < 60:
        continue
    days = kk["日期"].tolist(); di = {d: i for i, d in enumerate(days)}
    s = s0[s0["日期"].isin(di)]
    bn = sorted(s["分點"].unique()); bi = {b: i for i, b in enumerate(bn)}
    nd, nb = len(days), len(bn)
    B = np.zeros((nd + 1, nb), np.float32); S = np.zeros((nd + 1, nb), np.float32)
    r_ = s["日期"].map(di).values + 1; c_ = s["分點"].map(bi).values
    B[r_, c_] = s["買進"].values; S[r_, c_] = s["賣出"].values
    NET = B - S; BD = (NET > 0).astype(np.int16)
    cB, cS, cBD = B.cumsum(0), S.cumsum(0), BD.cumsum(0)
    close = kk["收"].values.astype(float)
    vol = np.concatenate([[0], kk["張"].values.astype(float).cumsum()])
    cBV = np.vstack([np.zeros((1, nb), np.float32), (B[1:] * close[:, None]).cumsum(0)])
    LAST[code] = (float(close[-1]), {bn[i]: float(NET[max(1, nd - 19):nd + 1, i].sum()) for i in range(nb)}, days[-1])
    W = EP_W
    if nd <= W:
        continue
    wB = cB[W + 1:] - cB[1:nd + 1 - W]; wS = cS[W + 1:] - cS[1:nd + 1 - W]; wD = cBD[W + 1:] - cBD[1:nd + 1 - W]
    wV = (vol[W:] - vol[:nd + 1 - W])[1:, None]; wV = np.maximum(wV, wB.sum(1, keepdims=True))
    wN = wB - wS
    ok = (wN >= np.maximum(MIN_LOT, wV * MIN_SHARE / 100)) & (wS <= wB * MAX_SELL / 100) & (wD >= MIN_DAYS)
    ts, bs = np.nonzero(ok)
    last = {}
    for t, b in zip(ts, bs):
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
                take = min(-x, need - got); got += take; amt += take * close[j]
                if got >= need - 1e-9:
                    res = "高賣" if amt / got > cost else "低賣"; rday = days[j]; break
        if res is not None:
            hret = (amt / got / cost - 1) * 100
        elif nd - 1 - T >= EP_H:
            res, rday = "抱著", days[T + EP_H]; hret = (close[T + EP_H] / cost - 1) * 100
        else:
            hret = None
        r60 = (close[T + 60] / close[T] - 1) * 100 if T + 60 < nd else None
        r20 = (close[T + 20] / close[T] - 1) * 100 if T + 20 < nd else None
        c40 = (close[T] / close[T - 40] - 1) * 100 if T >= 40 else None
        ma = close[max(0, T - 19):T + 1].mean()
        eps.append((bn[b], code, days[T], rday, res, q, cost, r20, r60, hret, c40, (close[T] / ma - 1) * 100))
ep = pd.DataFrame(eps, columns=["分點", "代號", "日期", "結果日", "結果", "張", "成本", "r20", "r60", "報酬", "c40", "ma20d"])
ep = ep[ep["結果"].notna()]
def st(d):
    n = len(d)
    if not n:
        return None
    w = int((d["結果"] == "高賣").sum())
    return {"n": n, "w": w, "hold": int((d["結果"] == "抱著").sum()), "win": round(w / n * 100), "avg": round(float(d["報酬"].mean()), 1),
            "worst": round(float(d["報酬"].min()), 1), "best": round(float(d["報酬"].max()), 1)}
for g in J["groups"]:
    codes = {i["code"] for i in g["items"]}
    e = ep[ep["分點"] == g["br"]]
    g["trip"] = st(e[e["代號"].isin(codes)]); g["all"] = st(e)
    print(g["br"], g["holder"], "對到的幾檔", g["trip"], "全部", g["all"])
json.dump(J, open(FR, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
