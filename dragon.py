"""龍訊號（處置股訊號監控）：訊號歷史、之後漲跌、勝率、明天盤中觸發價

訊號（每段處置每種訊號只算一次；處置期間＝處置起日～迄日；價格用當天盤中能碰到的價）
  潛龍在淵  處置中拉回月線：盤中價跌到「月線 ×1.03」（月線含當下價），且昨天收盤還在這價之上
  見龍在田  處置中先跌（低點比處置前收盤跌 ≥10%），再從低點彈回 10%
  飛龍在天  潛龍在淵之後 20 個交易日內，價格比潛龍觸發價又漲 10%
  龍困淺灘  處置中價格比處置前收盤跌 10%；跌 20% 另記「龍困淺灘 -20%」
觸發價：盤中碰到門檻就用門檻價；開盤就跳過門檻就用開盤價。
之後漲跌：當天收、1/5/10 個交易日後收盤，對觸發價 %；碰10＝10 日內最高價有沒有比觸發價高 10%。
條件（只用觸發前一天收盤以前就知道的資料）：主5/主10＝主力 5/10 日買賣超 ÷ 同期成交量 ×100，
  主力狀態（主5、主10 都 >0 未跑；主5 <0 出逃；其他分歧）、位階、月線距離（觸發價對月線 %）、
  處置第幾天、從處置前收盤算的跌幅、處置前 20 日漲幅、新制（處置起日 ≥2026/08/10）、初犯/累犯、市場。

讀：data/dragon/disp_old.csv（舊處置，dragon_hist.py 回補）、data/disp_hist.csv、data/disposal.csv（處置專區、共用，只讀）
    股價 data/hist/price_*.csv.gz、data/price_20*.csv；主力 data/dragon/zl_daily.csv（＋data/主力淨買超_YYYY.csv 補新日期）
寫：data/dragon/signals.csv（訊號歷史）、data/dragon_web.json（網頁）
用法：python dragon.py          每天：重算最近一年開始的處置，舊訊號保留
      python dragon.py --full   全部重算（2015 起）
"""
import datetime as dt
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

SIG = "data/dragon/signals.csv"
ZL = "data/dragon/zl_daily.csv"
WEB = "data/dragon_web.json"
NEW_RULE = "2026/08/10"
LIVE_FROM = "2026/12/18"          # 這天起每天收盤記錄（之前的都是回測補的）
FULL = "--full" in sys.argv
BASE = {}
NAMES = ["潛龍在淵", "見龍在田", "飛龍在天", "龍困淺灘", "龍困淺灘 -20%"]
COLS = ["日期", "訊號", "代號", "名稱", "市場", "觸發價", "處置起", "處置迄", "第幾天", "新制", "累犯",
        "主5", "主10", "主力", "位階", "月線距離", "處置跌幅", "前漲幅", "當天", "1日", "5日", "10日", "碰10", "來源"]


def p(s):
    return dt.datetime.strptime(str(s), "%Y/%m/%d").date()


def r(x, k=1):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def episodes():
    cols = ["代號", "名稱", "市場", "公告日", "起", "迄", "次"]
    parts = []
    for path in ("data/dragon/disp_old.csv", "data/disp_hist.csv", "data/disposal.csv"):
        if os.path.exists(path):
            parts.append(pd.read_csv(path, dtype={"代號": str}, encoding="utf-8-sig").reindex(columns=cols))
    ep = pd.concat(parts, ignore_index=True)
    ep = ep[ep["代號"].str.fullmatch(r"\d{4}", na=False) & ep["起"].notna() & ep["迄"].notna()]
    ep = ep.drop_duplicates(["代號", "起"], keep="last").sort_values(["代號", "起"]).reset_index(drop=True)
    return ep


def load_px(codes, since):
    files = [f for f in sorted(glob.glob("data/hist/price_*.csv.gz")) if f[-11:-7] >= since[:4]]
    files += [f for f in sorted(glob.glob("data/price_20*.csv")) if f[-8:-4] >= since[:4]]
    parts = []
    for f in files:
        d = pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig")
        parts.append(d[d["代號"].isin(codes) & (d["日期"] >= since)])
    px = pd.concat(parts, ignore_index=True).drop_duplicates(["代號", "日期"], keep="last").sort_values(["代號", "日期"])
    return {c: g.reset_index(drop=True) for c, g in px.groupby("代號")}


def load_zl():
    z = pd.read_csv(ZL, dtype={"代號": str}, encoding="utf-8-sig") if os.path.exists(ZL) else \
        pd.DataFrame(columns=["日期", "代號", "主力"])
    have = set(z["日期"])
    add = []
    for f in sorted(glob.glob("data/主力淨買超_20*.csv")):        # 爬蟲每天的主力淨買超（全部股票）
        m = pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig")
        for c in m.columns[2:]:
            if len(c) == 10:
                s = m[["代號", c]].dropna()
                add.append(pd.DataFrame({"日期": c, "代號": s["代號"], "主力": s[c].astype(int)}))
    if add:
        a = pd.concat(add, ignore_index=True)
        new = a[~a["日期"].isin(have)]
        z = pd.concat([z, a], ignore_index=True).drop_duplicates(["日期", "代號"], keep="first")
        if len(new):                                    # 存檔只留處置過的股票，檔案小；其他的每次從爬蟲檔讀
            keep = set(episodes()["代號"])
            z[z["代號"].isin(keep)].sort_values(["日期", "代號"]).to_csv(ZL, index=False, encoding="utf-8-sig")
    return {c: dict(zip(g["日期"], g["主力"])) for c, g in z.groupby("代號")}


def ma_thr(s19, k):
    """價 P 使 P = (s19+P)/20 × k，也就是含當下價的月線乘 k。"""
    return s19 * k / (20 - k)


Q_POS = float(os.environ.get("Q_POS", 3))


def q_thr(w):
    """潛龍價：昨天為止 20 日月線 + 位階 Q_POS 對應的價（位階 = 5×(價−月線)÷標準差）。"""
    return w.mean() + Q_POS * w.std() / 5


def scan(e, g, zl, prior_starts):
    """一段處置裡的龍訊號。g＝這檔股價（日期排序）。"""
    dates = g["日期"].values
    o, h, l, c = (g[k].astype(float).values for k in ("開", "高", "低", "收"))
    c = pd.Series(c).ffill().values
    o = np.where(np.isfinite(o), o, c)
    h = np.where(np.isfinite(h), h, c)
    l = np.where(np.isfinite(l), l, c)
    v = np.nan_to_num(g["成交股數"].astype(float).values) / 1000
    S, E = e["起"], e["迄"]
    bi = np.searchsorted(dates, S) - 1           # 處置前一天
    if bi < 21:
        return []
    ei = np.searchsorted(dates, E, side="right") - 1
    if ei <= bi:
        return []
    base = c[bi]
    z = zl or {}
    newr = S >= NEW_RULE
    rep = any((p(S) - p(x)).days <= 45 for x in prior_starts)
    pre = (base / c[bi - 20] - 1) * 100 if bi >= 20 else np.nan
    out, done = [], set()

    def add(name, t, px):
        if name in done:
            return
        done.add(name)
        w = c[t - 19:t]
        ma = (w.sum() + px) / 20
        sd = np.std(np.append(w, px))
        m5 = m10 = None
        if all(d in z for d in dates[t - 5:t]):
            vv = v[t - 5:t].sum()
            m5 = sum(z[d] for d in dates[t - 5:t]) / vv * 100 if vv > 0 else None
        if all(d in z for d in dates[t - 10:t]):
            vv = v[t - 10:t].sum()
            m10 = sum(z[d] for d in dates[t - 10:t]) / vv * 100 if vv > 0 else None
        st = None
        if m5 is not None and m10 is not None:
            st = "未跑" if m5 > 0 and m10 > 0 else ("出逃" if m5 < 0 else "分歧")

        def fw(k):
            return r((c[t + k] / px - 1) * 100) if t + k < len(c) else None
        hit = None
        if t + 1 < len(c):
            hit = int(h[t + 1:t + 11].max() >= px * 1.1 - 1e-9) if t + 10 < len(c) or h[t + 1:].max() >= px * 1.1 else None
        out.append({"日期": dates[t], "訊號": name, "代號": e["代號"], "名稱": e["名稱"], "市場": e["市場"],
                    "觸發價": r(px, 2), "處置起": S, "處置迄": E, "第幾天": int(t - bi), "新制": int(newr), "累犯": int(rep),
                    "主5": r(m5), "主10": r(m10), "主力": st,
                    "位階": int(round(5 * (px - ma) / sd)) if sd > 0 else 0,
                    "月線距離": r((px / ma - 1) * 100), "處置跌幅": r((px / base - 1) * 100), "前漲幅": r(pre),
                    "當天": r((c[t] / px - 1) * 100), "1日": fw(1), "5日": fw(5), "10日": fw(10), "碰10": hit,
                    "來源": "每日" if dates[t] >= LIVE_FROM else "回測"})
        return px

    qpx = qt = None
    lo = np.inf
    for t in range(bi + 1, min(ei, len(c) - 1) + 1):
        # 潛龍在淵：位階（用昨天為止 20 日月線、標準差）跌到 ≤3
        thr = q_thr(c[t - 20:t])
        if "潛龍在淵" not in done and l[t] <= thr:
            qpx, qt = add("潛龍在淵", t, min(o[t], thr)), t
        # 見龍在田：之前低點跌 ≥10%，今天從低點彈 10%
        if "見龍在田" not in done and lo <= base * 0.9 and h[t] >= lo * 1.1:
            add("見龍在田", t, max(o[t], lo * 1.1))
        # 龍困淺灘
        for name, k in (("龍困淺灘", 0.9), ("龍困淺灘 -20%", 0.8)):
            if name not in done and c[t - 1] > base * k and l[t] <= base * k:
                add(name, t, min(o[t], base * k))
        lo = min(lo, l[t])
    if qt is not None:                                # 飛龍在天：潛龍之後 20 天內又漲 10%
        first = qt if abs(qpx - o[qt]) < 1e-9 else qt + 1   # 開盤就觸發的，當天後來漲 10% 也算
        for t in range(first, min(qt + 20, len(c) - 1) + 1):
            if h[t] >= qpx * 1.1:
                add("飛龍在天", t, max(o[t], qpx * 1.1))
                break
    return out


def run(ep, since_start):
    todo = ep[ep["起"] >= since_start]
    codes = set(todo["代號"])
    yr = str(int(since_start[:4]) - 1) + since_start[4:]
    px = load_px(codes, yr)
    zl = load_zl()
    starts = ep.groupby("代號")["起"].apply(list).to_dict()
    rows, base = [], []
    for _, e in todo.iterrows():
        g = px.get(e["代號"])
        if g is None:
            continue
        prior = [x for x in starts.get(e["代號"], []) if x < e["起"]]
        rows += scan(e, g, zl.get(e["代號"]), prior)
        dates, c = g["日期"].values, g["收"].astype(float).ffill().values     # 對照：處置期間任一天收盤買、抱 5 天
        bi, ei = np.searchsorted(dates, e["起"]), np.searchsorted(dates, e["迄"], side="right") - 1
        base += [(c[t + 5] / c[t] - 1) * 100 for t in range(max(bi, 1), ei + 1) if t + 5 < len(c)]
    b = np.array(base)
    BASE.update({"n": int(len(b)), "win": r((b > 0).mean() * 100, 0), "avg": r(b.mean())} if len(b) else {})
    return pd.DataFrame(rows, columns=COLS), px


def stats(df):
    """每種訊號、每個條件的筆數、勝率、平均。"""
    df = df.copy()
    for k in ("1日", "5日", "10日"):                 # 收盤站回才買：當天收盤 > 觸發價，用收盤價算
        df["c" + k] = ((1 + df[k] / 100) / (1 + df["當天"] / 100) - 1) * 100
        df.loc[~(df["當天"] > 0), "c" + k] = np.nan

    def one(s):
        o = {"n": int(len(s))}
        for k in ("當天", "1日", "5日", "10日", "c1日", "c5日", "c10日"):
            x = s[k].dropna()
            o[k] = {"n": int(len(x)), "win": r((x > 0).mean() * 100, 0) if len(x) else None,
                    "avg": r(x.mean()) if len(x) else None, "med": r(x.median()) if len(x) else None}
        hh = s["碰10"].dropna()
        o["碰10"] = r(hh.mean() * 100, 0) if len(hh) else None
        y = s.dropna(subset=["5日"]).groupby(s["日期"].str[:4])["5日"].apply(lambda x: (x > 0).mean())
        o["bad"] = [int((y < 0.5).sum()), int(len(y))]          # 勝率不到一半的年數 / 年數
        return o

    def bucket(s):
        b = {}
        b["主力"] = {k: one(s[s["主力"] == k]) for k in ("未跑", "分歧", "出逃")}
        b["位階"] = {k: one(s[f(s["位階"])]) for k, f in (("≤0", lambda x: x <= 0), ("1~3", lambda x: x.between(1, 3)),
                                                          ("4~5", lambda x: x.between(4, 5)), ("≥6", lambda x: x >= 6))}
        b["處置跌幅"] = {k: one(s[f(s["處置跌幅"])]) for k, f in (("跌≥15", lambda x: x <= -15), ("跌5~15", lambda x: x.between(-15, -5, "right")),
                                                              ("±5", lambda x: x.between(-5, 5, "right")), ("漲>5", lambda x: x > 5))}
        b["第幾天"] = {k: one(s[f(s["第幾天"])]) for k, f in (("1~2", lambda x: x <= 2), ("3~5", lambda x: x.between(3, 5)),
                                                            ("6+", lambda x: x >= 6))}
        b["制度"] = {"新制": one(s[s["新制"] == 1]), "舊制": one(s[s["新制"] == 0])}
        b["初累"] = {"初犯": one(s[s["累犯"] == 0]), "累犯": one(s[s["累犯"] == 1])}
        b["市場"] = {k: one(s[s["市場"] == k]) for k in ("上市", "上櫃")}
        b["前漲幅"] = {k: one(s[f(s["前漲幅"])]) for k, f in (("≥50", lambda x: x >= 50), ("30~50", lambda x: x.between(30, 50, "left")),
                                                            ("<30", lambda x: x < 30))}
        return b

    out = {}
    for name in NAMES:
        s = df[df["訊號"] == name]
        out[name] = {"all": one(s), "by": bucket(s), "from": s["日期"].min() if len(s) else None}
    return out


def tomorrow(ep, px, D, sig, zl):
    """明天（下一個交易日）處置中的股票，各訊號的觸發價，給網頁盤中比對。"""
    nxt_open = []
    rows = []
    for _, e in ep[(ep["迄"] > D)].sort_values("起").groupby("代號").tail(1).iterrows():   # 迄 > D：明天還在處置（或已公告）
        g = px.get(e["代號"])
        if g is None or g["日期"].iloc[-1] != D:
            continue
        dates = g["日期"].values
        c = g["收"].astype(float).ffill().values
        l = g["低"].astype(float).fillna(pd.Series(c)).values
        if len(c) < 21:
            continue
        bi = np.searchsorted(dates, e["起"]) - 1
        started = e["起"] <= D
        base = c[bi] if started else c[-1]
        thr = q_thr(c[-20:])
        lo = l[bi + 1:].min() if started and bi + 1 < len(l) else np.inf
        rows.append({"c": e["代號"], "n": e["名稱"], "m": e["市場"], "s": e["起"], "e": e["迄"], "px": r(c[-1], 2),
                     "base": r(base, 2), "ma": r((c[-19:].sum() + c[-1]) / 20, 2), "q": r(thr, 2),
                     "k10": r(base * 0.9, 2), "k20": r(base * 0.8, 2),
                     "lo": r(lo, 2) if np.isfinite(lo) else None,
                     "j": r(lo * 1.1, 2) if np.isfinite(lo) and lo <= base * 0.9 else None,
                     "s19": r(c[-19:].sum(), 2)})
        o = rows[-1]
        o["chg"] = r((c[-1] / c[-2] - 1) * 100, 2) if len(c) > 1 else None
        w = c[-20:]
        o["pos"] = int(round(5 * (c[-1] - w.mean()) / w.std())) if w.std() > 0 else 0
        o["cum"] = r((c[-1] / base - 1) * 100) if started else None
        z = zl.get(e["代號"]) or {}
        v = np.nan_to_num(g["成交股數"].astype(float).values) / 1000
        for k, n in (("m5", 5), ("m10", 10)):
            ds = dates[-n:]
            o[k] = r(sum(z[d] for d in ds) / v[-n:].sum() * 100) if all(d in z for d in ds) and v[-n:].sum() > 0 else None
        o["zl"] = None if o["m5"] is None or o["m10"] is None else \
            ("未跑" if o["m5"] > 0 and o["m10"] > 0 else ("出逃" if o["m5"] < 0 else "分歧"))
        mine = sig[(sig["代號"] == e["代號"]) & (sig["處置起"] == e["起"])]
        o["done"] = sorted(set(mine["訊號"]))
        q = mine[mine["訊號"] == "潛龍在淵"]
        if len(q) and "飛龍在天" not in o["done"]:
            qi = np.searchsorted(dates, q["日期"].iloc[0])
            if len(dates) - 1 - qi < 20:
                o["f"] = r(float(q["觸發價"].iloc[0]) * 1.1, 2)
        o["day"] = int(len(dates) - 1 - bi) if started else 0
    # 已出關、但 20 天內有潛龍還沒飛龍的也盯
    have = {o["c"] for o in rows}
    q = sig[(sig["訊號"] == "潛龍在淵")]
    for _, x in q.iterrows():
        g = px.get(x["代號"])
        if x["代號"] in have or g is None or g["日期"].iloc[-1] != D:
            continue
        dates = g["日期"].values
        qi = np.searchsorted(dates, x["日期"])
        if len(dates) - 1 - qi >= 20 or ((sig["代號"] == x["代號"]) & (sig["處置起"] == x["處置起"]) & (sig["訊號"] == "飛龍在天")).any():
            continue
        c = g["收"].astype(float).ffill().values
        rows.append({"c": x["代號"], "n": x["名稱"], "m": x["市場"], "s": x["處置起"], "e": x["處置迄"], "px": r(c[-1], 2),
                     "chg": r((c[-1] / c[-2] - 1) * 100, 2), "f": r(float(x["觸發價"]) * 1.1, 2), "out": True,
                     "done": ["潛龍在淵"], "s19": r(c[-19:].sum(), 2)})
        have.add(x["代號"])
    return rows


def main():
    ep = episodes()
    D_all = None
    if FULL or not os.path.exists(SIG):
        df, px = run(ep, "2015/01/01")
    else:
        old = pd.read_csv(SIG, dtype={"代號": str}, encoding="utf-8-sig")
        cut = (dt.date.today() - dt.timedelta(days=365)).strftime("%Y/%m/%d")
        new, px = run(ep, cut)
        df = pd.concat([old[old["處置起"] < cut].reindex(columns=COLS), new], ignore_index=True)
    # 每日的訊號第一次被記到的那天保留「每日」
    df = df.sort_values(["日期", "代號", "訊號"]).reset_index(drop=True)
    os.makedirs("data/dragon", exist_ok=True)
    df.to_csv(SIG, index=False, encoding="utf-8-sig")
    D_all = max(g["日期"].iloc[-1] for g in px.values())
    print(f"訊號 {len(df)} 筆，最新價量日 {D_all}", flush=True)
    print(df.groupby("訊號").size().to_string(), flush=True)
    st = stats(df)
    recent = df[df["日期"] >= sorted(df["日期"].unique())[-60]] if len(df) else df
    tm = tomorrow(ep, px, D_all, df, load_zl())
    web = {"D": D_all, "upd": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y/%m/%d %H:%M"),
           "stats": st, "recent": json.loads(recent.to_json(orient="records", force_ascii=False)),
           "watch": tm, "base": BASE if FULL or not os.path.exists(WEB) else (json.load(open(WEB, encoding="utf-8")).get("base") or BASE), "first": df["日期"].min() if len(df) else None, "n": int(len(df))}
    with open(WEB, "w", encoding="utf-8") as fh:
        json.dump(web, fh, ensure_ascii=False, separators=(",", ":"))
    for k, v in st.items():
        a = v["all"]
        print(k, a["n"], "5日勝", a["5日"]["win"], "均", a["5日"]["avg"], "碰10", a["碰10"], flush=True)


if __name__ == "__main__":
    main()
