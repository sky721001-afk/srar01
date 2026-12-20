"""新舊地緣距離回測：只看公司地址 vs 公司或任一大股東／集團母公司登記地址（取最近）。

讀 zhan.py 存的偷吃紀錄（EP_DUMP=/tmp/ep.pkl）、data/geo/anchors.json，寫 data/hiwin_pre/anchor_bt.json（signal_report.html 讀）。
前半段（結果日 < SPLIT）選「戰」分點組，後半段（偷吃日 ≥ SPLIT）看偷吃後 60 個交易日（約 3 個月）股價。
在地伏龍用簡化版比：分點在基準點「附近」（最近 10 家分點那個距離，3～15 公里）的偷吃，後半段的高賣率和 3 個月股價。
"""
import json, math, os
from datetime import datetime
import numpy as np, pandas as pd

SPLIT = "2025/06/25"
Z_N, Z_AVG, Z_KM, Z_BN, Z_BAVG = 3, 15.0, 15.0, 4, 15.0
NEAR_MIN, NEAR_MAX, NEAR_K = 3.0, 15.0, 10
OUT = "data/hiwin_pre/anchor_bt.json"
CHECK = [("6248", ["玉山-台南", "永豐金-台南", "凱基-台南"]),          # 使用者的例子：台鋼集團
         ("3085", ["台新-左楠", "元大-東港", "元大-三民", "群益金鼎-高雄", "凱基-永康"]),
         ("8039", ["兆豐-南京"]), ("4939", ["兆豐-南京"])]                 # 元太系（亞電：元太 2026 出清）

ep = pd.read_pickle(os.environ.get("EP_DUMP", "/tmp/ep.pkl"))
dt = set(json.load(open("data/hiwin/tags.json", encoding="utf-8")).get("dt", [])) if os.path.exists("data/hiwin/tags.json") else set()
ep = ep[ep["分點"].str.contains("-") & ~ep["分點"].isin(dt)].copy()
b_ = pd.read_csv("data/geo/branch.csv", dtype=str); b_ = b_[b_["lat"].notna() & (b_["lat"] != "")]
c_ = pd.read_csv("data/geo/company.csv", dtype=str); c_ = c_[c_["lat"].notna() & (c_["lat"] != "")]
BN = list(b_["分點"]); BXY = b_[["lat", "lng"]].astype(float).values
bidx = {b: i for i, b in enumerate(BN)}
cc = {r.代號: (float(r.lat), float(r.lng)) for r in c_.itertuples()}
import anchor_pts
anc = anchor_pts.A
names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)


def kmv(la, lo, xy):
    la1, lo1 = np.radians(la), np.radians(lo)
    la2, lo2 = np.radians(xy[:, 0]), np.radians(xy[:, 1])
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(h))


MODES = (0, 1, 2)   # 0＝只看公司  1＝公司＋大股東  2＝公司＋大股東＋集團據點


def points(code, new, sn):
    p = [("", *cc[code])] if code in cc else []
    if new and sn:
        x = anc.get("s", {}).get(code, {}).get(sn)
        if x:
            p += [(h[0], h[2], h[3]) for h in x.get("h", [])]
            if new == 2 and x.get("g"):
                p += [(q[0], q[1], q[2]) for q in anc["gp"][sn].get(x["g"], [])]
    return p


D = {}
def arr(code, new, sn):
    k = (code, new, sn if new else None)
    if k not in D:
        best = np.full(len(BN), np.inf); near = np.zeros(len(BN), bool); via = np.array([""] * len(BN), dtype=object)
        for nm, la, lo in points(code, new, sn):
            d = kmv(la, lo, BXY)
            r = min(NEAR_MAX, max(NEAR_MIN, np.sort(d)[NEAR_K - 1]))
            near |= d <= r
            m = d < best; best[m] = d[m]; via[m] = nm
        D[k] = (best, near, via)
    return D[k]


def look(code, b, new, date=None):
    if b not in bidx:
        return None, False, ""
    best, near, via = arr(code, new, anchor_pts.snap_at(date))
    i = bidx[b]
    return (None if not np.isfinite(best[i]) else float(best[i])), bool(near[i]), via[i]


for new in MODES:
    v = [look(c, b, new, d) for c, b, d in zip(ep["代號"], ep["分點"], ep["日期"])]      # 每次偷吃用當時的年報
    ep[f"near{new}"] = [x[1] for x in v]
    w = {(c, b): look(c, b, new, SPLIT) for c, b in set(zip(ep["代號"], ep["分點"]))}       # 戰：前半段選的時候
    ep[f"kmis{new}"] = [w[(c, b)][0] for c, b in zip(ep["代號"], ep["分點"])]
    w = {(c, b): look(c, b, new) for c, b in set(zip(ep["代號"], ep["分點"]))}              # 戰：現在（最新年報）
    ep[f"km{new}"] = [w[(c, b)][0] for c, b in zip(ep["代號"], ep["分點"])]
    ep[f"via{new}"] = [w[(c, b)][2] for c, b in zip(ep["代號"], ep["分點"])]


def stats(r):
    r = r.dropna()
    if not len(r):
        return {"n": 0}
    w, l = r[r > 0], r[r <= 0]
    aw, al = (float(w.mean()) if len(w) else 0.0), (float(l.mean()) if len(l) else 0.0)
    return {"n": int(len(r)), "win": round(100 * len(w) / len(r), 1), "avg": round(float(r.mean()), 2),
            "med": round(float(r.median()), 2), "aw": round(aw, 1), "al": round(al, 1),
            "pay": round(aw / -al, 2) if al < 0 else None}


def zhan_pairs(e, new, before=None):
    kc = f"kmis{new}" if before else f"km{new}"
    out = {}
    for (code, b), s in e.groupby(["代號", "分點"]):
        dec = s[s["結果"].notna()]
        if before:
            dec = dec[dec["結果日"] < before]
        n = len(dec)
        if n < Z_N:
            continue
        w = int((dec["結果"] == "高賣").sum()); avg = float(dec["報酬"].mean())
        ok = (w == n and avg >= Z_AVG) or (n >= Z_BN and w >= n - 1 and avg >= Z_BAVG)
        k = s[kc].iloc[0]
        if ok and k is not None and k == k and k <= Z_KM:
            out[(code, b)] = (n, w, round(avg, 1), round(k, 1), s[f"via{new}"].iloc[0])
    return out


base = ep[ep["日期"] >= SPLIT]
last = anchor_pts.snap_at()
res = {"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "split": SPLIT, "snap": anc.get("snap", []),
       "cover": {"stocks": sum(1 for v in anc.get("s", {}).values() if last in v),
                 "groups": len(anc.get("groups", {}).get(last, [])), "gstocks": sum(len(g["m"]) for g in anc.get("groups", {}).get(last, [])),
                 "linked": sum(1 for v in anc.get("s", {}).values() if (v.get(last) or {}).get("g"))},
       "groups": [{"n": g["n"], "m": [[c, names.get(c, "")] for c in g["m"]], "pts": g["pts"], "city": g["city"]} for g in anc.get("groups", {}).get(last, [])[:15]],
       "base": stats(base["r60"]), "zhan": {}, "local": {}}
pairs_all = {}
for new in MODES:
    P = zhan_pairs(ep, new, before=SPLIT)
    oos = ep[ep.set_index(["代號", "分點"]).index.isin(list(P)) & (ep["日期"] >= SPLIT)]
    pairs_all[new] = zhan_pairs(ep, new)
    res["zhan"][str(new)] = {"pairs_is": len(P), "oos": stats(oos["r60"]), "oos_stocks": int(oos.loc[oos["r60"].notna(), "代號"].nunique()),
                             "pairs_all": len(pairs_all[new])}
    L = base[base[f"near{new}"]]
    dec = L[L["結果"].isin(["高賣", "低賣", "抱著"])]
    res["local"][str(new)] = {"eps": int(len(L)), "stocks": int(L["代號"].nunique()),
                              "hi": round(100 * float((dec["結果"] == "高賣").mean()), 1) if len(dec) else None,
                              "r60": stats(L["r60"])}
# 只有新基準點才抓到的
only = base[base["near2"] & ~base["near0"]]
dec = only[only["結果"].isin(["高賣", "低賣", "抱著"])]
res["local"]["only"] = {"eps": int(len(only)), "stocks": int(only["代號"].nunique()),
                        "hi": round(100 * float((dec["結果"] == "高賣").mean()), 1) if len(dec) else None, "r60": stats(only["r60"])}
allb = base[base["結果"].isin(["高賣", "低賣", "抱著"])]
res["local"]["base_hi"] = round(100 * float((allb["結果"] == "高賣").mean()), 1)
def okm(c, b):
    k = ep.loc[(ep["代號"] == c) & (ep["分點"] == b), "km0"].iloc[0]
    return None if k is None or k != k else round(float(k), 1)


newz = [k for k in pairs_all[2] if k not in pairs_all[0]]
res["zhan"]["new_pairs"] = [{"c": c, "n": names.get(c, ""), "b": b, "t": v[0], "w": v[1], "avg": v[2], "km": v[3], "via": v[4],
                             "old_km": okm(c, b)}
                            for (c, b), v in ((k, pairs_all[2][k]) for k in newz)]
oz = ep[ep.set_index(["代號", "分點"]).index.isin(newz) & (ep["日期"] >= SPLIT)]
res["zhan"]["new_only_oos"] = stats(oz["r60"])
# 使用者舉的例子（沛波、新零售）
res["checks"] = []
for code, bs in CHECK:
    chk = []
    for b in bs:
        s = ep[(ep["代號"] == code) & (ep["分點"] == b)]
        k0, n0, _ = look(code, b, 0); k1, n1, v1 = look(code, b, 2)
        dec = s[s["結果"].notna()]
        chk.append({"b": b, "km0": None if k0 is None else round(k0, 1), "km1": None if k1 is None else round(k1, 1), "via": v1,
                    "near0": n0, "near1": n1, "eps": int(len(s)), "t": int(len(dec)), "w": int((dec["結果"] == "高賣").sum()),
                    "avg": round(float(dec["報酬"].mean()), 1) if len(dec) else None, "zhan": (code, b) in pairs_all[2]})
    xx = anc.get("s", {}).get(code, {}).get(last) or {}
    gg = next((g for g in anc.get("groups", {}).get(last, []) if code in g["m"]), None)
    res["checks"].append({"c": code, "n": names.get(code, ""), "anchors": [h[0] for h in xx.get("h", [])], "group": gg and gg["n"], "rows": chk})
res["check"] = res["checks"][0]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(json.dumps({k: res[k] for k in ("cover", "groups", "base", "zhan", "local", "checks")}, ensure_ascii=False)[:4000])
