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
MIN_CONC = 1.0        # 地緣高手：期間買超金額至少佔這家分點期間總買進的 1%（大券商總部型分點買什麼都很分散，自然排掉）
NEAR_MIN, NEAR_MAX, NEAR_K = 3.0, 15.0, 10   # 地緣：離公司最近的 10 家分點那個距離（至少 3、最多 15 公里）；台北密集區自然變小
NEAR_MAX_S = float(os.environ.get("NEAR_S", 20.0))   # 南部公司地緣半徑（12/28 上線：一律 20 公里，使用者「頂多20」；舊規則 NEAR_S=15 NEAR_SFIX=0 NEAR_TOP=400）
NEAR_FIX_S = os.environ.get("NEAR_SFIX", "1") == "1"   # 南部公司一律用 NEAR_S 公里（12/28 使用者：台南高雄貼近、高雄狹長，公司在台南住高雄的人很多）
NEAR_TOP = int(os.environ.get("NEAR_TOP", 600))   # 全部地緣每個期間最多列幾檔（南部一律 20 公里會多 130 檔，放到 600 才不會擠掉北、中部）
EP_W, EP_GAP, EP_H = 40, 40, 120
HALL_MIN = 30.0     # 戰績簿門檻：之後 60 日最高漲幅（使用者 12/20 定 30%）
OUT = "data/geo"
WOUT = os.environ.get("GEO_OUT", OUT)        # 預覽：寫到別的資料夾（讀還是 data/geo）
GROUP_ON = os.environ.get("GROUP_ON") == "1"   # 12/31 使用者不用「同一組人」：預設不找群組（在地伏龍照算）；要再找設 GROUP_ON=1
KING_ON = os.environ.get("KING_ON") == "1"     # 12/31 績效王網頁已拿掉：預設不算；要再算設 KING_ON=1
ANCHOR = os.environ.get("ANCHOR") == "1"     # 1＝地緣也算離十大法人股東／相連公司登記地址最近的（data/geo/anchors.json，最新年報）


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
    df = df[df["代號"].str.fullmatch(r"[1-9]\d{3}")].drop_duplicates(["代號", "日期"]).sort_values(["代號", "日期"]).reset_index(drop=True)
    import adjust  # 還原除權息、減資：期間漲跌、離月線、離高點用還原價（張數不動）
    df = adjust.adj_k(df, price_cols=("高", "收"), lot_cols=())
    df["ma20"] = df.groupby("代號")["收"].transform(lambda s: s.rolling(20, min_periods=15).mean())
    return df


def load_geo():
    b = pd.read_csv(f"{OUT}/branch.csv", dtype=str, encoding="utf-8")
    b = b[b["lat"].notna() & (b["lat"] != "")]
    # 用地名估的位置（沒有門牌地址的分點）不算地緣（12/30 使用者「估的不算」）
    if "對應" in b.columns:
        b = b[b["對應"] != "地名"]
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
    os.makedirs(WOUT, exist_ok=True)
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
    try:   # 發行張數（佔股本% 用）
        _cp = pd.read_csv("data/capital.csv", dtype={"代號": str}, encoding="utf-8-sig")
        cap_lots = {r.代號: float(r.發行張數) for r in _cp.itertuples() if r.發行張數 == r.發行張數 and float(r.發行張數) > 0}
    except Exception:
        cap_lots = {}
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
    with open(f"{WOUT}/conglom.json", "w", encoding="utf-8") as f:
        json.dump({c_: [v[0], v[1], v[2]] for c_, v in conglom.items()}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"集團：{len(conglom)} 檔有同集團股票")

    def same_cg(a, b):
        return a in conglom and b in conglom.get(a, ("", []))[1]

    bdset = set(bdays)
    kg = {c: s for c, s in k.groupby("代號", sort=False)}     # 每檔日K（名稱 kg 不要在下面重複用）
    episodes = []          # (分點, 代號, 偷吃日, 結果日, 結果, 張, 成本, r20, r60, 報酬)
    skill_ev = []          # 大買：(分點, 代號, 日期, 20日報酬（只算抱著期間）, 布局後最大漲幅)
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

    # 績效王（king.py）：每個分點每一趟的已實現／未實現＋最近幾天大買
    try:
        if not KING_ON:
            raise RuntimeError("KING_ON 沒開，績效王不算")
        import king
        try:
            _dtk = set(json.load(open("data/hiwin/tags.json", encoding="utf-8")).get("dt", []))
        except Exception:
            _dtk = set()
        KG = king.King(names, cap_lots, lambda b: "-" not in b or "法人" in b or b in _dtk)
    except Exception as e:
        KG = None
        log(f"績效王初始化失敗：{e!r}")
    for code, d in stock_data.items():
        days, NET, cB, cS, cBD, cBV, close, vol = (d["days"], d["NET"], d["cB"], d["cS"], d["cBD"], d["cBV"], d["close"], d["vol"])
        bn = d["bn"]
        nd = len(days)
        # ---- 大買（和高勝率、飆股手同一個門檻：買超 ≥ 前20日均量 5% 且 ≥ 1,000 萬），給「地緣＋高手」用 ----
        dv = np.diff(vol)
        avg20 = np.array([dv[max(0, i - 20):i].mean() if i >= 10 else np.nan for i in range(nd)])
        net_d = NET[1:]                                   # nd × nb
        big = (net_d >= 0.05 * avg20[:, None]) & (net_d * close[:, None] * 1000 >= 1e7)
        tt, bb = np.nonzero(big)
        lastb = {}
        for t_, b_ in sorted(zip(tt, bb), key=lambda x: (x[1], x[0])):
            if b_ in lastb and t_ - lastb[b_] <= 10:
                continue
            lastb[b_] = t_
            # 高勝率：20 日後漲沒漲，期間內賣到一半就用它的賣出均價（賣掉後的漲跌不算）
            q = float(net_d[t_, b_])
            need, got, amt, hr = 0.5 * q, 0.0, 0.0, None
            for j in range(t_ + 1, min(nd, t_ + 21)):
                x = net_d[j, b_]
                if x < 0:
                    take = min(-x, need - got)
                    got += take
                    amt += take * close[j]
                    if got >= need - 1e-9:
                        hr = (amt / got / close[t_] - 1) * 100
                        break
            if hr is None and t_ + 20 < nd:
                hr = (close[t_ + 20] / close[t_] - 1) * 100
            # 飆股手：10 天布局均價 → 60 天內、庫存沒掉到最高一半以前的最高收盤
            lay = net_d[t_:t_ + 10, b_]
            lq = float(lay[lay > 0].sum())
            fx = None
            if lq > 0 and t_ + 60 < nd:
                cost = float((lay.clip(min=0) * close[t_:t_ + 10]).sum() / lq)
                inv, peak, mx = 0.0, 0.0, 0.0
                for j in range(t_, t_ + 61):
                    inv += net_d[j, b_]
                    peak = max(peak, inv)
                    if j >= t_ + 1 and inv < peak * 0.5:
                        break
                    mx = max(mx, close[j])
                fx = (mx / cost - 1) * 100
            skill_ev.append((bn[b_], code, days[t_], hr, fx))
        # ---- 偷吃紀錄（EP_W 日期間） ----
        _kep = []
        W = EP_W
        if nd > W:
            wB = cB[W + 1:] - cB[1:nd + 1 - W]
            wS = cS[W + 1:] - cS[1:nd + 1 - W]
            wD = cBD[W + 1:] - cBD[1:nd + 1 - W]
            wV = (vol[W:] - vol[:nd + 1 - W])[1:, None]
            wV = np.maximum(wV, wB.sum(1, keepdims=True))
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
                _kep.append((b, T))
        if KG is not None:
            try:
                KG.add_stock(code, d, _kep)
            except Exception as e:
                log(f"績效王 {code} 失敗：{e!r}")
    log(f"每檔陣列 {len(stock_data.ok)} 檔，偷吃紀錄 {len(episodes):,} 筆，{time.time()-t0:.0f}s")
    if KG is not None:
        if os.environ.get("KING_DUMP"):
            try:
                import pickle
                _sk, KG.skip = KG.skip, None
                pickle.dump(KG, open(os.environ["KING_DUMP"], "wb"))
                KG.skip = _sk
            except Exception as e:
                log(f"績效王暫存失敗：{e!r}")
        try:
            KG.finish(WOUT, OUT, log=log)
        except Exception as e:
            log(f"績效王輸出失敗：{e!r}")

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

    def groups_at(code, T, W, before=None, excl=False):
        d = stock_data[code]
        if T + 1 - W < 0:
            return [], None
        wB = d["cB"][T + 1] - d["cB"][T + 1 - W]
        wS = d["cS"][T + 1] - d["cS"][T + 1 - W]
        wD = d["cBD"][T + 1] - d["cBD"][T + 1 - W]
        wV = d["vol"][T + 1] - d["vol"][T + 1 - W]
        # 鉅額、盤後交易不算在一般成交量，但會出現在分點裡：成交量取兩者大的，佔量比才不會超過 100
        wV = max(float(wV), float(wB.sum()))
        wN = wB - wS
        ok = (wN >= max(MIN_LOT, wV * MIN_SHARE / 100)) & (wS <= wB * MAX_SELL / 100) & (wD >= MIN_DAYS)
        idx = np.nonzero(ok)[0].tolist()
        if excl:   # 總公司（名字沒有「-」）、法人專戶、隔日衝分點不算
            idx = [i for i in idx if "-" in d["bn"][i] and "法人" not in d["bn"][i] and d["bn"][i] not in dt_]
        info = dict(vol=wV, cand=[d["bn"][i] for i in idx])
        if len(idx) < MIN_SIZE or not GROUP_ON:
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

    # ---------- 分點本事（給「地緣＋高手」） ----------
    sk = pd.DataFrame(skill_ev, columns=["分點", "代號", "日期", "hr", "fx"])
    off_hw, off_fly = set(), set()
    try:
        off_hw = set(json.load(open("data/hiwin/tags.json", encoding="utf-8")).get("br", {}).keys())
    except Exception:
        pass
    try:
        ft = json.load(open("data/hiwin/fly_tags.json", encoding="utf-8")).get("top", {})
        for lst in ft.values():
            off_fly |= {x[0] for x in lst}
    except Exception:
        pass
    # 隔日衝分點（高勝率那邊算的：大多數大買 6 天內就賣掉一半）不算高手
    try:
        dt_ = set(json.load(open("data/hiwin/tags.json", encoding="utf-8")).get("dt", []))
    except Exception:
        dt_ = set()
    off_hw -= dt_
    off_fly -= dt_
    skill = {}
    for b, s_ in sk.groupby("分點"):
        if b in dt_:
            continue
        h = s_["hr"].dropna()
        f_ = s_["fx"].dropna()
        hw_n, hw_w = len(h), int((h > 0).sum())
        fl_n, fl_h = len(f_), int((f_ >= 30).sum())
        hw = b in off_hw or (hw_n >= 3 and hw_w / hw_n >= 2 / 3)
        fl = b in off_fly or (fl_n >= 2 and fl_h >= 1 and fl_h / fl_n >= 0.5)
        if hw or fl:
            skill[b] = [hw_n, hw_w, round(float(h.mean()), 1) if hw_n else None, fl_n, fl_h,
                        int(b in off_hw), int(b in off_fly)]
    for b in off_hw | off_fly:
        skill.setdefault(b, [0, 0, None, 0, 0, int(b in off_hw), int(b in off_fly)])
    with open(f"{WOUT}/branch_skill.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"),
                   "cols": ["大買次數", "20日賺（只算抱著期間）", "20日平均", "布局次數", "大噴（≥30%）", "高勝率排行上", "飆股手排行上"],
                   "br": skill}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"分點本事：大買 {len(sk):,} 筆，高勝率或飆股手 {len(skill)} 個（排行上的 {len(off_hw | off_fly)}）")

    # 大眾分點：最近 120 個交易日進過前15大的股票檔數排前 10% 的分點（像大券商的總部型分點，台北每家公司附近都有），不算地緣高手
    recent_days = set(bdays[-120:])
    breadth = br[br["日期"].isin(recent_days)].groupby("分點")["代號"].nunique()
    wide = set(breadth[breadth >= breadth.quantile(0.9)].index)
    log(f"大眾分點（不算地緣）：{len(wide)} 個，門檻 {breadth.quantile(0.9):.0f} 檔，例：{list(breadth.sort_values(ascending=False).index[:5])}")
    # 分點每天的總買進金額（萬元）：拿來看「這段期間它的錢有多少在這一檔」——地緣分點會集中，大券商總部型分點很分散
    px_ = k[["代號", "日期", "收"]]
    tmp = br[["分點", "代號", "日期", "買進"]].merge(px_, on=["代號", "日期"], how="inner")
    tmp["v"] = tmp["買進"].astype(np.float64) * tmp["收"].astype(np.float64) / 10
    bv = tmp.groupby(["分點", "日期"])["v"].sum().unstack(fill_value=0.0).reindex(columns=bdays, fill_value=0.0)
    del tmp
    bv_i = {b_: i for i, b_ in enumerate(bv.index)}
    bv_c = np.hstack([np.zeros((len(bv), 1)), bv.values.cumsum(1)])
    gday = {d_: i for i, d_ in enumerate(bdays)}

    def conc(bnm, code_close, d0, d1, net_lots):
        """期間買超金額 ÷ 這家分點期間總買進金額（%）"""
        i = bv_i.get(bnm)
        if i is None:
            return 0.0
        tot = bv_c[i, gday[d1] + 1] - bv_c[i, gday[d0]]
        return net_lots * code_close / 10 / tot * 100 if tot > 0 else 0.0

    # 每家公司的地緣半徑
    bxy = np.array(list(bc.values()))
    near_r = {}
    for c_, (la, lo) in cc.items():
        dd = km(la, lo, bxy[:, 0], bxy[:, 1])
        near_r[c_] = NEAR_MAX_S if NEAR_FIX_S and area(la, lo) == "南部" else float(min(NEAR_MAX_S if area(la, lo) == "南部" else NEAR_MAX, max(NEAR_MIN, np.sort(dd)[NEAR_K - 1])))
    APTS = {}
    if ANCHOR:
        import anchor_pts
        for c_ in cc:
            pts = []
            for nm_, la, lo in anchor_pts.points(c_):
                dd = km(la, lo, bxy[:, 0], bxy[:, 1])
                pts.append((la, lo, float(min(NEAR_MAX, max(NEAR_MIN, np.sort(dd)[NEAR_K - 1])))))
            if pts:
                APTS[c_] = pts
        log(f"大股東／相連公司基準點：{len(APTS)} 檔")

    def geo_d(bnm, code):
        """(最近距離, 是否在任一基準點的地緣半徑內)：公司本身＋（ANCHOR 時）大股東、相連公司"""
        cp = cc.get(code)
        d0 = km1(bc[bnm], cp) if cp else None
        best, ok = d0, (d0 is not None and code in near_r and d0 <= near_r[code])
        for la, lo, r in APTS.get(code, []):
            d = km1(bc[bnm], (la, lo))
            ok = ok or d <= r
            best = d if best is None or d < best else best
        return best, ok

    with open(f"{WOUT}/near_r.json", "w", encoding="utf-8") as f:
        json.dump({**{c_: round(v, 1) for c_, v in near_r.items()}, "_wide": sorted(wide),
                   "_bv": {b_: round(float(v), 1) for b_, v in bv.iloc[:, -120:].mean(1).items() if v > 0}}, f, ensure_ascii=False, separators=(",", ":"))

    def grp_ret(d, ix, T, W):
        """這組人的報酬：最新收盤 ÷ 他們在期間內的買進均價（每天收盤 × 買進張數加權，還原價）− 1"""
        ix = list(ix)
        bb = float((d["cB"][T + 1, ix] - d["cB"][T + 1 - W, ix]).sum())
        if bb <= 0:
            return None
        cost = float((d["cBV"][T + 1, ix] - d["cBV"][T + 1 - W, ix]).sum()) / bb
        return round((float(d["close"][T]) / cost - 1) * 100, 1) if cost > 0 else None

    # ---------- 最新一天排行 ----------
    latest = bdays[-1]
    try:   # 戰（zhan.py 每晚算）：{代號: {分點: [...]}}
        zst = json.load(open("data/hiwin/zhan.json", encoding="utf-8")).get("st", {})
    except Exception:
        zst = {}

    lbst = {}   # 每檔每家分點自己的紀錄（上一次 group_scan 寫的 data/geo/st/*.json）：[有結果次數, 高賣, 平均報酬, ...]
    for f_ in glob.glob("data/geo/st/*.json"):
        try:
            lbst.update(json.load(open(f_, encoding="utf-8")))
        except Exception:
            pass

    def lb_of(code, b):
        """地緣低買高賣：在這檔至少 2 趟有結果、高賣趟數多過其他、平均報酬 ≥ 10%"""
        x = lbst.get(code, {}).get(b)
        return [x[0], x[1], x[2]] if x and x[0] >= 2 and x[1] * 2 > x[0] and x[2] is not None and x[2] >= 10 else None

    def is_fly(b):
        k = skill.get(b)
        return bool(k and (k[6] or (k[3] >= 2 and k[4] >= 1 and k[4] / k[3] >= 0.5)))

    def build_rank(excl=False, dh2=False, alln=False):   # alln：全部地緣（公司附近期間買超就列，不看戰／低買高賣、不找群組）
        rank = {}
        conc_log = []
        for W in WS:
            rows = []
            for code, d in stock_data.items():
                if d["days"][-1] != latest:
                    continue
                T = len(d["days"]) - 1
                if alln:
                    if T + 1 - W < 0:
                        continue
                    gs, info = [], dict(vol=float(d["vol"][T + 1] - d["vol"][T + 1 - W]))
                else:
                    gs, info = groups_at(code, T, W, excl=excl)
                cpos = cc.get(code)
                # 整檔的地緣高手（不限群組）：期間買超、離公司 ≤ NEAR_HI 公里、又是高勝率或飆股手（筆數少也算）
                dh = []
                if cpos and code in near_r:
                    wB_ = d["cB"][T + 1] - d["cB"][T + 1 - W]
                    wS_ = d["cS"][T + 1] - d["cS"][T + 1 - W]
                    vv = info["vol"] if info else 0
                    for i in np.nonzero((wB_ - wS_ >= (MIN_LOT if alln else max(MIN_LOT, vv * 0.005))) & (wS_ <= wB_ * 0.3))[0]:   # 全部地緣（12-26）：不再用 0.5% 成交量門檻，網頁上自己輸入幾 %
                        bnm = d["bn"][i]
                        zh_ = zst.get(code, {}).get(bnm) if dh2 else None
                        lb_ = lb_of(code, bnm) if dh2 else None
                        if (("法人" not in bnm) if alln else ((zh_ or lb_) if dh2 else bnm in skill)) and bnm in bc and "-" in bnm and bnm not in wide:
                            dk, ok_ = geo_d(bnm, code)
                            cn_ = conc(bnm, float(d["close"][T]), d["days"][T + 1 - W], d["days"][T], float(wB_[i] - wS_[i]))
                            if ok_ and W == 40:
                                conc_log.append(cn_)
                            if ok_ and (alln or cn_ >= MIN_CONC):
                                sk_ = skill.get(bnm, [0, 0, None, 0, 0, 0, 0])
                                dh.append([bnm, round(dk, 1), int(wB_[i] - wS_[i]), sk_[0], sk_[1], sk_[3], sk_[4], sk_[5], sk_[6], round(cn_, 1)]
                                          + ([[zh_[0], zh_[1], zh_[2]] if zh_ else None, lb_] if dh2 else []))
                    dh.sort(key=lambda x: -x[2])
                if not gs and not dh:
                    continue
                cl = d["close"]
                chg = (cl[T] / cl[T - W] - 1) * 100 if T - W >= 0 else None
                ma = d["ma20"][T]
                hi = float(np.nanmax(d["high"][T + 1 - W:T + 1]))
                base = {
                    "dh": dh[:5], "c": code, "n": names.get(code, ""),
                    "chg": round(chg, 1) if chg is not None else None,
                    "ma": round((cl[T] / ma - 1) * 100, 1) if ma == ma and ma else None,
                    "hi": round((cl[T] / hi - 1) * 100, 1), "close": round(float(cl[T]), 2),
                    "d0": d["days"][T + 1 - W], "d1": d["days"][T],
                    "jt": [conglom[code][0], [c_ for c_ in conglom[code][1] if c_ != code][:8]] if code in conglom else None,
                    "px": [round(float(x), 2) for x in cl[T + 1 - W:T + 1]],
                }
                if not gs:
                    # 只有地緣高手、沒有群組：也列出來（最強一級看的是地緣高手）
                    i_ = [d["bn"].index(x[0]) for x in dh[:5]]
                    daily = d["NET"][T + 2 - W:T + 2, i_].sum(1)
                    rows.append({**base, **({"vol": int(info["vol"])} if alln and info else {}), "gr": grp_ret(d, i_, T, W), "area": "", "m": [], "net": int(sum(x[2] for x in dh[:5])),
                                 "share": round(sum(x[2] for x in dh[:5]) / info["vol"] * 100, 1) if info and info["vol"] else 0,
                                 "sync": 0, "dmin": dh[0][1], "davg": None, "tn": 0, "tw": 0, "lo": 0, "tr": None,
                                 "kn": None, "same": False, "cum": [int(x) for x in np.cumsum(daily)]})
                    continue
                for g in gs:
                    mem = []
                    for i in sorted(g["g"], key=lambda i: -(d["cB"][T + 1, i] - d["cB"][T + 1 - W, i] - d["cS"][T + 1, i] + d["cS"][T + 1 - W, i])):
                        bnm = d["bn"][i]
                        bb = float(d["cB"][T + 1, i] - d["cB"][T + 1 - W, i])
                        ss = float(d["cS"][T + 1, i] - d["cS"][T + 1 - W, i])
                        la, lo = bc[bnm]
                        dk = geo_d(bnm, code)[0]
                        dk = round(dk, 1) if dk is not None else None
                        tn, tw, _ = track(bnm)
                        sk_ = skill.get(bnm)
                        mem.append([bnm, int(bb - ss), int(bb), int(ss), dk, round(la, 4), round(lo, 4), tn, tw,
                                    (1 if sk_ and (sk_[5] or (sk_[0] and sk_[1] / sk_[0] >= .6)) else 0) + (2 if sk_ and (sk_[6] or sk_[4]) else 0)])
                    lats = [m[5] for m in mem]
                    lngs = [m[6] for m in mem]
                    dists = [m[4] for m in mem if m[4] is not None]
                    daily = d["NET"][T + 2 - W:T + 2, g["g"]].sum(1)      # 群組每天合計買超（畫小圖用）
                    kg_ = known_of([m[0] for m in mem])
                    rows.append({**base, "gr": grp_ret(d, g["g"], T, W),
                        "area": area(float(np.mean(lats)), float(np.mean(lngs))),
                        "m": mem, "net": int(g["net"]), "share": round(g["share"], 1), "sync": g["sync"],
                        "dmin": min(dists) if dists else None, "davg": round(float(np.mean(dists)), 1) if dists else None,
                        "tn": g["tn"], "tw": g["tw"], "lo": round(g["lo"], 1),
                        "tr": None if g["tr"] is None else round(g["tr"], 1),
                        "kn": kg_["name"] if kg_ else None,
                        "same": bool(kg_ and kg_.get("c") and kg_["c"] != code and same_cg(code, kg_["c"])),
                        "cum": [int(x) for x in np.cumsum(daily)],
                    })
            for r in rows:
                dset = {x[0] for x in r["dh"]}
                r["tier"] = 3 if any(m[0] in dset for m in r["m"]) else 2 if r["dh"] else 1
                r["cap"] = round(r["net"] / cap_lots[r["c"]] * 100, 2) if r["c"] in cap_lots else None
            if alln:
                for r in rows:
                    r["tier"] = 2 if any(x[10] or x[11] for x in r["dh"]) else 1
                rows.sort(key=lambda r: -(r["cap"] or 0))
                rows = rows[:NEAR_TOP]
            else:
                rows.sort(key=lambda r: (-r["tier"], -(r["share"] * (0.5 + r["lo"] / 100))))
            rank[str(W)] = rows
            log(f"排行 {W} 日：{len(rows)} 組")
            if W == 40 and conc_log:
                q_ = np.percentile(conc_log, [25, 50, 75, 90])
                log(f"  地緣＋高手候選 {len(conc_log)} 個，買超佔該分點總買進 %：25/50/75/90 分位 {q_.round(2).tolist()}")
        return rank

    # 12-22 上線：地緣高手 = 公司附近＋（戰 或 在這檔低買高賣 2 趟以上、高賣多、平均 ≥10%），拿掉高勝率／飆股手（舊規則見 git ca6957fd 之前）
    rank = build_rank(True, True)
    rank_near = build_rank(True, True, True)   # 全部地緣：公司附近期間買超就列（使用者 12-22「沒有任何條件的地緣分點」）

    os.makedirs(WOUT, exist_ok=True)
    cpos_out = {c: [round(cc[c][0], 4), round(cc[c][1], 4)] for c in cc}
    with open(f"{WOUT}/group_rank.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "date": latest, "range": [bdays[0], bdays[-1]],
                   "rule": {"min_lot": MIN_LOT, "min_share": MIN_SHARE, "max_sell": MAX_SELL, "min_days": MIN_DAYS,
                            "radius": RADIUS, "min_size": MIN_SIZE, "ep_w": EP_W, "ep_h": EP_H, "dh2": 1},
                   "rank": rank}, f, ensure_ascii=False, separators=(",", ":"))
    with open(f"{WOUT}/group_near.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "date": latest, "range": [bdays[0], bdays[-1]],
                   "rule": {"min_lot": MIN_LOT, "alln": 1, "top": NEAR_TOP, "pct": "page"}, "rank": rank_near}, f, ensure_ascii=False, separators=(",", ":"))

    # ---------- 分點紀錄（給潛龍鏡） ----------
    bt = {}
    for b, s in ep.groupby("分點"):
        dec = s[s["結果"].notna()]
        n_, w_ = len(dec), int((dec["結果"] == "高賣").sum())
        hr = dec["報酬"].dropna()
        bt[b] = [n_, w_, round(wilson_low(w_, n_) * 100, 1), round(float(hr.mean()), 1) if len(hr) else None, len(s)]
    with open(f"{WOUT}/branch_track.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "cols": ["次數", "高賣", "信心下限", "平均報酬（只算抱著期間）", "全部含未定"],
                   "br": bt}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"分點紀錄 {len(bt)} 個，{time.time()-t0:.0f}s")

    # ---------- 每檔股票裡每家分點自己的紀錄（使用者 12/19：兆豐-東門 只是 6913 很會低買高賣）----------
    # data/geo/st/NN.json：{代號: {分點: [有結果次數, 高賣, 平均報酬, 還沒結果, [[偷吃日, 結果, 報酬, 張, 成本]...]]}}
    st_dir = f"{WOUT}/st"
    os.makedirs(st_dir, exist_ok=True)
    per = {}
    for (code, b), s_ in ep.sort_values("日期").groupby(["代號", "分點"]):
        if b in dt_:          # 隔日衝分點（高勝率那邊的名單）不算這檔的老手
            continue
        dec = s_[s_["結果"].notna()]
        if len(s_) < 2 and not len(dec):
            continue
        hr = dec["報酬"].dropna()
        eps = [[r.日期, r.結果 if isinstance(r.結果, str) else "", None if r.報酬 != r.報酬 or r.報酬 is None else round(float(r.報酬), 1), int(r.張), round(float(r.成本), 2)]
               for r in s_.itertuples()][-8:]
        per.setdefault(code[:2], {}).setdefault(code, {})[b] = [
            len(dec), int((dec["結果"] == "高賣").sum()), round(float(hr.mean()), 1) if len(hr) else None,
            int(s_["結果"].isna().sum()), eps]
    for f_ in glob.glob(f"{st_dir}/*.json"):
        os.remove(f_)
    for k, v in per.items():
        with open(f"{st_dir}/{k}.json", "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    log(f"每檔分點紀錄：{sum(len(x) for v in per.values() for x in v.values()):,} 組，{len(per)} 個檔")

    # ---------- 專在買（使用者 12/19：最近有「專」的要怎麼查）----------
    # 這檔做過 ≥2 次、多數高賣的分點，最後一次偷吃還沒結果（還抱著）→ 全市場清單
    spec = []
    for k, v in per.items():
        for code, brs in v.items():
            d = stock_data.get(code)
            if not d:
                continue
            for b, x in brs.items():
                if not (x[0] >= 2 and x[1] * 2 > x[0]) or not x[4] or x[4][-1][1] != "":
                    continue
                last = x[4][-1]
                cl = float(d["close"][-1])
                try:
                    bi = list(d["bn"]).index(b)
                    n20 = int(round(float((d["cB"][-1][bi] - d["cB"][-21][bi]) - (d["cS"][-1][bi] - d["cS"][-21][bi]))))
                except (ValueError, IndexError):
                    n20 = None
                cpos = cc.get(code)
                spec.append({"c": code, "n": names.get(code, ""), "b": b, "t": x[0], "w": x[1], "avg": x[2],
                             "d": last[0], "lot": last[3], "cost": last[4], "close": round(cl, 2),
                             "now": round((cl / last[4] - 1) * 100, 1) if last[4] else None, "n20": n20,
                             "km": round(km1(bc[b], cpos), 1) if (cpos and b in bc) else None})
    spec.sort(key=lambda r: r["d"], reverse=True)
    with open(f"{WOUT}/spec_now.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "date": latest, "rows": spec}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"專在買：{len(spec)} 組")


    # 12-29 金翠榜換成績效王＋在地伏龍地緣高手版：下面的回測、分點指紋、戰績簿、千軍績效排行網頁都不再用，
    # 每晚不跑（已存的檔案留著）；要再跑設環境變數 GROUP_EXTRA=1
    if not os.environ.get("GROUP_EXTRA"):
        log(f"完成（回測／分點指紋／戰績簿／千軍績效不跑）{time.time()-t0:.0f}s")
        return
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
    with open(f"{WOUT}/group_bt.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "range": [bdays[0], bdays[-1]], "step": args.bt_step,
                   "window": 40, "cases": out,
                   "examples": [[r.代號, names.get(r.代號, ""), r.日期, round(r.share, 1), int(r.size), round(r.mx60, 1),
                                 None if pd.isna(r.r60) else round(r.r60, 1)] for r in ex.itertuples()]},
                  f, ensure_ascii=False, separators=(",", ":"))
    # ---------- 分點指紋：同一組分點在不同股票重複出現 ----------
    eps = []      # 每檔股票一段期間（相隔 60 個交易日內的群組合併）的分點集合
    day_ix = {d_: i for i, d_ in enumerate(bdays)}
    # 大眾分點（大券商總部、外資）到處都有，不算指紋
    for code, s_ in pd.DataFrame(hist_groups, columns=["c", "d", "m", "sh", "net"]).groupby("c") if hist_groups else []:
        cur = None
        for r in s_.sort_values("d").itertuples():
            if cur and day_ix[r.d] - day_ix[cur["d1"]] <= 60:
                cur["m"] |= set(r.m) - wide
                cur["d1"] = r.d
                cur["net"] = max(cur["net"], r.net)
            else:
                if cur:
                    eps.append(cur)
                cur = {"c": code, "d0": r.d, "d1": r.d, "m": set(r.m) - wide, "net": r.net}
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

    # ---------- 戰績簿：同一組人偷吃完、之後 60 日最高漲幅 ≥ HALL_MIN 的，記下來（只加不刪） ----------
    # 一段＝同一檔相隔 60 個交易日內的群組合併；名單只留出現在一半以上那幾天的分點（核心）。
    # 漲幅＝最後一次出現那天收盤（還原價）→ 之後 60 個交易日內最高價。還沒滿 60 天的先不收。
    hall_p = f"{OUT}/hall.json"
    try:
        hj = json.load(open(hall_p, encoding="utf-8"))
        hall_old = hj.get("rows", []) if hj.get("v") == 2 else []
    except Exception:
        hall_old = []
    hall = {(h[0], h[2]): h for h in hall_old}
    today_ = datetime.now().strftime("%Y/%m/%d")
    allseg, qj_segs = [], []
    hg_df = pd.DataFrame(hist_groups, columns=["c", "d", "m", "sh", "net"]) if hist_groups else None
    for code, s_ in (hg_df.groupby("c") if hg_df is not None else []):
        d = stock_data.get(code)
        if d is None:
            continue
        segs, cur = [], None
        for r in s_.sort_values("d").itertuples():
            if cur and day_ix[r.d] - day_ix[cur["d1"]] <= 60:
                cur["d1"] = r.d
                cur["days"].add(r.d)
                for b in set(r.m) - wide:
                    cur["f"][b] = cur["f"].get(b, 0) + 1
            else:
                cur = {"d0": r.d, "d1": r.d, "days": {r.d}, "f": {b: 1 for b in set(r.m) - wide}}
                segs.append(cur)
        for sg_ in segs:
            nd_ = len(sg_["days"])
            core = sorted(b for b, f_ in sg_["f"].items() if f_ >= max(1, nd_ / 2))
            if len(core) < MIN_SIZE or sg_["d1"] not in d["days"]:
                continue
            qj_segs.append((code, sg_["d0"], sg_["d1"], core))
            T = d["days"].index(sg_["d1"])
            if T + 60 >= len(d["days"]):
                continue
            mx = (float(np.max(d["high"][T + 1:T + 61])) / float(d["close"][T]) - 1) * 100
            allseg.append([code, sg_["d0"], sg_["d1"], core, round(mx, 1)])
            if mx >= HALL_MIN and (code, sg_["d0"]) not in hall:
                hall[(code, sg_["d0"])] = [code, names.get(code, ""), sg_["d0"], sg_["d1"], core, round(mx, 1), today_]
    hall_rows = sorted(hall.values(), key=lambda h: -h[5])
    with open(hall_p if WOUT == OUT else f"{WOUT}/hall.json", "w", encoding="utf-8") as f:
        json.dump({"v": 2, "updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "min": HALL_MIN, "rows": hall_rows}, f, ensure_ascii=False, separators=(",", ":"))
    # 千軍績效排行：每一段的已實現／未實現（qj_perf.py，data/geo/qj_perf.json，只加不刪）
    try:
        import qj_perf

        def _kn(core_):
            for kg in known:
                if len(set(core_) & set(kg["br"])) >= 3:
                    return kg["name"]
            return None
        if os.environ.get("QJ_DUMP"):
            import pickle
            pickle.dump(qj_segs, open(os.environ["QJ_DUMP"], "wb"))
        qj_perf.compute(qj_segs, stock_data, names, WOUT, OUT,
                        lambda b: "-" not in b or "法人" in b or b in dt_ or b in wide, _kn, ep_w=EP_W, min_size=MIN_SIZE, log=log)
    except Exception as e:
        log(f"千軍績效排行失敗：{e!r}")
    # 研究：之後出現的一段，跟「更早已結束」的大賺紀錄有 3 家以上相同核心分點 → 這一段之後 60 日最高漲幅
    study = []
    for sg in allseg:
        best = None
        for h in hall_rows:
            if h[0] == sg[0] or h[3] >= sg[1]:
                continue
            hit = sorted(set(h[4]) & set(sg[3]))
            if len(hit) >= 3 and (not best or h[5] > best[0][5]):
                best = (h, hit)
        if best:
            h, hit = best
            study.append([sg[0], names.get(sg[0], ""), sg[1], sg[2], sg[4], h[0], h[1], h[2], h[3], h[5], hit])
    with open(f"{WOUT}/hall_study.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "all_segments": len(allseg),
                   "all_avg": round(float(np.mean([a[4] for a in allseg])), 1) if allseg else None,
                   "all_hit30": round(float(np.mean([a[4] >= 30 for a in allseg])) * 100, 1) if allseg else None,
                   "rows": study}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"戰績簿：{len(hall_rows)} 組（之後 60 日最高 ≥ {HALL_MIN}%）")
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

        def now_ret(v):
            # 還沒滿 60 天：這組分點在期間（第一次出現往前 40 個交易日到最後一次）的買進均價 → 最新收盤
            if v["mx"] is not None:
                return None
            d = stock_data.get(v["c"])
            if not d or v["d0"] not in d["days"] or v["d1"] not in d["days"]:
                return None
            i0 = max(0, d["days"].index(v["d0"]) - (EP_W - 1))
            i1 = d["days"].index(v["d1"])
            ix = [d["bn"].index(b) for b in v["hit"] if b in d["bn"]]
            if not ix:
                return None
            bb = float((d["cB"][i1 + 1, ix] - d["cB"][i0, ix]).sum())
            vv = float((d["cBV"][i1 + 1, ix] - d["cBV"][i0, ix]).sum())
            if bb <= 0:
                return None
            return round((float(d["close"][-1]) / (vv / bb) - 1) * 100, 1)

        kh[nm] = sorted([[v["c"], v["n"], v["d0"], v["d1"], sorted(v["hit"]), None if v["mx"] is None else round(v["mx"], 1),
                          bool(org and v["c"] != org and same_cg(v["c"], org)), now_ret(v)]
                         for v in by.values()], key=lambda x: x[3], reverse=True)
    with open(f"{WOUT}/fingerprints.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "range": [bdays[0], bdays[-1]],
                   "families": fams[:80], "known": kh}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"分點指紋：{len(eps)} 段群組，重複出現的組合 {len(fams)} 個；已命名組合出現："
        + "；".join(f"{k_} {len(v)} 檔" for k_, v in kh.items()))
    log(f"完成 {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
