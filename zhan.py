"""「戰」分點：在這檔「偷吃」過 ≥3 次、全部高賣、平均報酬 ≥10%、分點離公司 ≤15 公里（使用者 12/20：像 6913 兆豐-東門、6151 永豐金-桃園「曾經百戰過」）。

偷吃規則和 group_scan.py 一樣（40 個交易日內買超 ≥10 張且 ≥成交量 1%、賣出 ≤買進 10%、買超 ≥3 天；120 天內賣掉一半就結束，
賣出均價 > 成本＝高賣，沒賣到一半＝抱著）；價格和張數用 adjust.py 還原除權息、減資。隔日衝分點不算。
驗證（2023/12～2026/12，前半段選、後半段看）：戰分點又偷吃後 3 個月股價勝率 50.0 對全部偷吃 42.8，平均 +6.6 對 +1.9（24 次、9 檔）。

輸出 data/hiwin/zhan.json：
  st：{代號: {分點: [有結果次數, 高賣, 平均報酬, 還沒結果, 離公司km, 1, [[偷吃日, 結果, 報酬, 張, 成本]...最近 8 次]]}}（只有戰分點；外資・總公司不算）
  now：戰分點在這檔最新一次偷吃還抱著的清單（給百戰之師）
"""
import glob, json, math, os, sys, time
from datetime import datetime
import numpy as np, pandas as pd
import adjust
MIN_LOT, MIN_SHARE, MAX_SELL, MIN_DAYS = 10, 1.0, 10.0, 3
EP_W, EP_GAP, EP_H = 40, 40, 120
Z_N, Z_AVG, Z_KM = 3, 15.0, 15.0   # 3 趟以上全部高賣、平均 ≥15%（使用者：勝率高、不用多）
Z_BN, Z_BAVG = 4, 15.0                          # 或「大將」：4 趟以上、最多輸 1 趟、平均 ≥15%
OUT = os.environ.get("ZHAN_OUT", "data/hiwin/zhan.json")
ANCHOR = os.environ.get("ANCHOR") == "1"   # 1＝距離也算離十大法人股東／集團母公司登記地址（data/geo/anchors.json）最近的那個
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
print("偷吃紀錄", len(ep), f"{time.time()-t0:.0f}s")
if os.environ.get("EP_DUMP"):
    ep.to_pickle(os.environ["EP_DUMP"])
b_ = pd.read_csv("data/geo/branch.csv", dtype=str); b_ = b_[b_["lat"].notna() & (b_["lat"] != "")]
b_ = b_[b_["對應"] != "地名"] if "對應" in b_.columns else b_   # 用地名估的位置不算（12/30 使用者「估的不算」）
c_ = pd.read_csv("data/geo/company.csv", dtype=str); c_ = c_[c_["lat"].notna() & (c_["lat"] != "")]
bc = {r.分點: (float(r.lat), float(r.lng)) for r in b_.itertuples()}; cc = {r.代號: (float(r.lat), float(r.lng)) for r in c_.itertuples()}
def km(a, z):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *z))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 6371*2*math.asin(math.sqrt(h))
import anchor_pts
def dist(b, code):
    """(km, 基準點)：基準點空字串＝公司本身；ANCHOR=1 時也算大股東／集團據點（最新一份年報）"""
    if b not in bc:
        return None, ""
    best = (km(bc[b], cc[code]), "") if code in cc else (None, "")
    for nm, la, lo in (anchor_pts.points(code) if ANCHOR else []):
        d = km(bc[b], (la, lo))
        if best[0] is None or d < best[0]:
            best = (d, nm)
    return best
dt = set()
if os.path.exists("data/hiwin/tags.json"):
    dt = set(json.load(open("data/hiwin/tags.json", encoding="utf-8")).get("dt", []))
names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)
r1 = lambda v: None if v is None or v != v else round(float(v), 1)
st, now, nz = {}, [], 0
for (code, b), s in ep.sort_values("日期").groupby(["代號", "分點"]):
    if b in dt or len(s) < 2:
        continue
    dec = s[s["結果"].notna()]
    n, w = len(dec), int((dec["結果"] == "高賣").sum())
    avg = float(dec["報酬"].mean()) if n else None
    d_km, via = dist(b, code)
    rr = dec["報酬"]
    win = n >= Z_N and w == n and avg is not None and avg >= Z_AVG
    gen = n >= Z_BN and w >= n - 1 and avg is not None and avg >= Z_BAVG
    z = int("-" in b and (win or gen) and d_km is not None and d_km <= Z_KM)
    nz += z
    e8 = [[r.日期, r.結果 if isinstance(r.結果, str) else "", r1(r.報酬), int(round(r.張)), round(float(r.成本), 2)] for r in s.itertuples()][-8:]
    if z:      # 只存戰分點（潛龍鏡標「戰」用），檔案才小
        st.setdefault(code, {})[b] = [n, w, r1(avg), int(s["結果"].isna().sum()), r1(d_km), z, e8] + ([via] if via else [])
    last = s.iloc[-1]
    if z and not isinstance(last["結果"], str) and code in LAST:
        cl, n20, _ = LAST[code]
        now.append({"c": code, "n": names.get(code, ""), "b": b, "t": n, "w": w, "avg": r1(avg), "d": last["日期"],
                    "lot": int(round(last["張"])), "cost": round(float(last["成本"]), 2), "close": round(cl, 2),
                    "now": r1((cl / last["成本"] - 1) * 100) if last["成本"] else None,
                    "n20": int(round(n20.get(b, 0))), "km": r1(d_km), **({"via": via} if via else {})})
now.sort(key=lambda r: r["d"], reverse=True)
latest = max(v[2] for v in LAST.values()) if LAST else None
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "date": latest,
               "anchor": int(ANCHOR), "rule": {"n": Z_N, "avg": Z_AVG, "km": Z_KM, "bn": Z_BN, "bavg": Z_BAVG, "ep_w": EP_W, "ep_h": EP_H},
               "st": st, "rows": now}, f, ensure_ascii=False, separators=(",", ":"))
print(f"戰分點 {nz} 組，還抱著 {len(now)} 組，{time.time()-t0:.0f}s → {OUT}")
