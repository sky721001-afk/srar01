"""飆股手分點回測：分點短期布局（10 個交易日內）之後，波段最高漲到 +30%／+50%／+100% 的比例。
布局：某分點在某檔第一次「大買」（買超 ≥ 前20日均量 5% 且 ≥ 1,000 萬）起算 10 個交易日，
  這 10 天裡它在前15大裡的買超合計＝布局張數，買超那幾天收盤價依張數加權＝布局均價。
  同分點同檔布局結束前不再開新的一筆。
波段漲幅：布局均價 → 第一次大買後 20／60／120 個交易日內、這個分點還抱著的期間的最高收盤價
  （庫存掉到曾經最高庫存一半以下那天為止；之後的漲幅不算它的。之後繼續加碼的算進庫存）。
大噴率：漲幅 ≥ 30（也看 50、100）的比例；排名用大噴率的 95% 信心下限（筆數少的往下拉），至少 10 筆、5 檔。
高點附近賣：期間內這個分點賣出到布局張數的一半，賣出收盤均價 ≥ 布局均價 × 1.2。
驗證：前半段選分點，後半段看大噴率，和同期間全部布局的大噴率比。
"""
import glob, json, math, os, sys, time
from bisect import bisect_right
from datetime import datetime
import numpy as np, pandas as pd

MIN_RATIO, MIN_VALUE, W = 0.05, 1e7, 10
HS = [20, 60, 120]
HN = {"20": "1月", "60": "3月", "120": "半年"}
TH = [30, 50, 100]
MIN_N, MIN_STOCKS = 10, 5
DT_DAYS, DT_SHARE, DT_MIN = 6, 0.5, 5
OUT_DAYS = 3   # 「已出」：布局後 3 個交易日內就賣掉一半以上（多半是隔日衝，不是布局）
OUT = os.environ.get("HIWIN_OUT", "data/hiwin")   # 預覽時改寫到 data/hiwin_pre
SPEC_SOLD = float(os.environ.get("SPEC_SOLD", "0.5"))   # 期望值那檔只算「這批賣掉 ≥ 一半」的趟數（12/28 使用者「換上」；沒賣的帳面獲利不算，設 0＝舊算法）
ADJ = os.environ.get("ADJ", "0") == "1"           # 1＝還原除權息、減資（adjust.py，讀 data/k/corpact.csv）
def wl(w, n, z=1.96):
    if n == 0: return 0.0
    p = w / n; d = 1 + z*z/n; c = p + z*z/(2*n)
    return (c - z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))) / d

def load_k():
    fs = sorted(glob.glob("data/k/20[0-9][0-9]/*.csv"))
    df = pd.concat((pd.read_csv(f, usecols=["代號","日期","收","張"], dtype={"代號": str}, encoding="utf-8-sig") for f in fs), ignore_index=True)
    df = df[df["代號"].str.fullmatch(r"[1-9]\d{3}")].drop_duplicates(["代號","日期"]).sort_values(["代號","日期"]).reset_index(drop=True)
    if ADJ:
        import adjust
        df = adjust.adj_k(df)
    g = df.groupby("代號", sort=False)
    df["ix"] = g.cumcount()
    df["avg20"] = g["張"].transform(lambda s: s.shift(1).rolling(20, min_periods=10).mean())
    return df

def load_branch():
    parts = []
    for d in sorted(glob.glob("data/branch/20[0-9][0-9]/[0-9][0-9][0-9][0-9]")):
        y, md = d.split("/")[-2:]
        for f in glob.glob(d + "/*.csv"):
            try: x = pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig")
            except Exception: continue
            x["日期"] = f"{y}/{md[:2]}/{md[2:]}"; parts.append(x)
    br = pd.concat(parts, ignore_index=True)
    br["淨"] = br["買進"].fillna(0) - br["賣出"].fillna(0)
    return br.groupby(["代號","分點","日期"], as_index=False)["淨"].sum()

def geo_km(recent):
    """布局表「大額」旁的公里數（12/27 使用者）：{"分點|代號": [離公司幾公里, 分點在台北(台北市/新北市)=1, 這家公司的地緣半徑]}，找不到地址就不放"""
    try:
        b = pd.read_csv("data/geo/branch.csv", dtype=str, encoding="utf-8")
        c = pd.read_csv("data/geo/company.csv", dtype=str, encoding="utf-8")
    except Exception as e:
        print("geo_km 讀不到地址檔：", e)
        return {}
    bp = {r.分點: (float(r.lat), float(r.lng), int(any(t in str(r.地址) for t in ("台北市", "臺北市", "新北市"))))
          for r in b.itertuples() if r.lat == r.lat and r.lng == r.lng and getattr(r, "對應", "") != "地名"}   # 估的位置不算
    cp = {r.代號: (float(r.lat), float(r.lng)) for r in c.itertuples() if r.lat == r.lat and r.lng == r.lng}
    try:   # 每家公司的地緣半徑（group_scan.py 算的：最近第 10 家分點的距離，3～15 公里）
        nr = {k: v for k, v in json.load(open("data/geo/near_r.json", encoding="utf-8")).items() if not k.startswith("_")}
    except Exception:
        nr = {}
    out = {}
    for e in recent:
        bb, cc = bp.get(e[3]), cp.get(e[1])
        if not bb or not cc:
            continue
        la1, lo1, la2, lo2 = map(math.radians, (bb[0], bb[1], cc[0], cc[1]))
        h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
        out[f"{e[3]}|{e[1]}"] = [round(2 * 6371 * math.asin(math.sqrt(h)), 1), bb[2], nr.get(e[1])]
    return out


def main():
    t0 = time.time()
    k = load_k(); br = load_branch()
    if ADJ:
        import adjust
        br = adjust.adj_lots(br)
        print("已還原除權息、減資（價格與張數）")
    days = sorted(br["日期"].unique())
    m = br.merge(k, on=["代號","日期"], how="inner")
    m["big"] = (m["淨"] >= MIN_RATIO*m["avg20"]) & (m["淨"]*m["收"]*1000 >= MIN_VALUE) & m["avg20"].notna()
    closes = {c: s["收"].values for c, s in k.groupby("代號", sort=False)}
    dates_by = {c: s["日期"].values for c, s in k.groupby("代號", sort=False)}
    rows = []
    for (b, c), s in m.groupby(["分點","代號"], sort=False):
        if not s["big"].any(): continue
        s = s.sort_values("ix"); ix = s["ix"].values; net = s["淨"].values; cl = s["收"].values; big = s["big"].values
        cs = closes[c]; j = 0; n = len(ix)
        while j < n:
            if not big[j]: j += 1; continue
            x0 = ix[j]; q = 0.0; amt = 0.0; bd = 0; jj = j
            while jj < n and ix[jj] < x0 + W:
                if net[jj] > 0: q += net[jj]; amt += net[jj]*cl[jj]; bd += 1
                jj += 1
            cost = amt / q
            # 找這個分點「庫存剩不到一半」的那天：從第一次大買起累加它每天的買賣超（之後繼續加碼也算進庫存），
            # 庫存掉到曾經最高庫存的一半以下＝下車。分批長抱、一路加碼的不會被當成賣掉。
            pos = peak = float(net[j]); sa = sq = 0.0; at = sp = np.nan
            t = j + 1
            while t < n and ix[t] <= x0 + max(HS):
                pos += net[t]
                if net[t] < 0: sq += -net[t]; sa += -net[t]*cl[t]
                if pos > peak: peak = pos
                elif pos <= 0.5 * peak and sq > 0:
                    at, sp = ix[t]-x0, sa/sq; break
                t += 1
            # 已實現：只算這次布局那批張數（布局期間買進的）的賣出；後來加碼的不算進這一趟（另外算一筆）
            # 賣出先扣這批，扣光（或整個庫存賣光）為止；還沒扣光就算到最新一天
            pz = 0.0; own = 0.0; rq = ra = 0.0; t = j; done = False
            while t < n:
                if net[t] > 0:
                    if ix[t] < x0 + W: own += net[t]
                elif net[t] < 0:
                    sz = min(-net[t], own, max(pz, 0.0))
                    if sz > 0: rq += sz; ra += sz * cl[t]; own -= sz
                pz += net[t]
                if pz <= 0: own = 0.0
                if own <= 1e-9 and rq > 0 and ix[t] >= x0 + W - 1: done = True; break
                t += 1
            own = min(own, q)
            rem_t = 0.0 if done else max(0.0, min(own, max(pz, 0.0)))   # 這一趟還沒賣的（只算這批張數）
            hi_end = (ix[t] + 1) if done else len(cs)   # 抱著的期間：到這批賣光那天（沒賣光就到最新）
            pk_all = (cs[x0:hi_end].max() / cost - 1) * 100
            rec = [b, c, dates_by[c][x0], round(q), round(cost, 3), bd, len(cs) - 1 - x0]
            rec_now = float(net[j:].sum())   # 現在庫存：第一次大買那天起到最新一天的買賣超合計（只算進前15大的日子）
            for h in HS:
                # 只算分點還抱著的期間：賣掉一半那天之後的漲幅不算它的
                end = h if (np.isnan(at) or at > h) else int(at)
                if x0 + h < len(cs):   # 整個週期都有資料才算（最近的布局不會只留下提早賣掉的）
                    seg = cs[x0+1:x0+end+1]; p = int(np.argmax(seg))
                    rec += [round((seg[p]/cost - 1)*100, 2), p + 1]
                else:
                    rec += [np.nan, np.nan]
            rec += [at, sp, rec_now, round(rq), round(ra / rq, 3) if rq > 0 else np.nan, round(rem_t), round(pk_all, 2)]
            rows.append(rec)
            j = jj
    cols = ["分點","代號","日期","張","均價","買天","剩"] + [f"{p}{h}" for h in HS for p in ("g","t")] + ["賣天","賣價","庫","實賣張","實賣價","餘","全高"]
    ev = pd.DataFrame(rows, columns=cols)
    print(f"載入+布局 {len(ev):,} 筆，{len(days)} 天，{time.time()-t0:.0f}s")
    if "--events" in sys.argv:
        ev.to_csv(f"{OUT}/fly_events.csv.gz", index=False, compression="gzip")
    report(ev, k, days, br)


def report(ev, k, days, br=None):
    names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)
    r1 = lambda v: None if v is None or pd.isna(v) else round(float(v), 1)
    base, valid, ranks, fly = {}, {}, {}, {}
    dt = set(b for b, q in ev.groupby("分點")["賣天"] if len(q) >= DT_MIN and (q <= DT_DAYS).mean() >= DT_SHARE)
    print(f"隔日衝分點 {len(dt)} 個")
    for h in HS:
        d = ev[ev[f"g{h}"].notna()].copy()
        d["hit"] = d[f"g{h}"] >= TH[0]
        d["hs"] = (d["賣天"] <= h) & (d["賣價"] >= d["均價"] * 1.2)
        base[h] = {"n": int(len(d)), "start": d["日期"].min(), "end": d["日期"].max(),
                   **{f"r{t}": r1((d[f"g{h}"] >= t).mean() * 100) for t in TH}}
        g = d.groupby("分點")
        a = pd.DataFrame({"n": g.size(), "k": g["代號"].nunique(),
                          **{f"w{t}": g[f"g{h}"].apply(lambda x, t=t: int((x >= t).sum())) for t in TH},
                          "med": g[f"g{h}"].median(), "tp": g[f"t{h}"].median(), "hs": g["hs"].sum()})
        a = a[(a["n"] >= MIN_N) & (a["k"] >= MIN_STOCKS)]
        a["lo"] = [wl(w, n) * 100 for w, n in zip(a[f"w{TH[0]}"], a["n"])]
        a = a.sort_values("lo", ascending=False)
        ranks[h] = a
        fly[h] = set(a[a["lo"] >= base[h][f"r{TH[0]}"] * 1.5].index) - dt
        # 驗證：前半段選（信心下限 ≥ 前半段大噴率 × 1.5），後半段看
        dd = sorted(d["日期"].unique()); mid = dd[len(dd) // 2]
        A, B = d[d["日期"] < mid], d[d["日期"] >= mid]
        ga = A.groupby("分點").agg(n=("hit", "size"), w=("hit", "sum"), k=("代號", "nunique"))
        ga = ga[(ga["n"] >= MIN_N) & (ga["k"] >= MIN_STOCKS)]
        pick = [b for b, w, n in zip(ga.index, ga["w"], ga["n"]) if wl(w, n) >= A["hit"].mean() * 1.5 and b not in dt]
        tb = B[B["分點"].isin(pick)]
        valid[h] = {"split": mid, "picked": len(pick), "n": int(len(tb)),
                    "r": r1(tb["hit"].mean() * 100) if len(tb) else None, "base_r": r1(B["hit"].mean() * 100),
                    "stocks": int(tb[tb["hit"]]["代號"].nunique())}
        print(f"  {h}日：{len(d):,} 筆，大噴率 {base[h]['r30']}，排名 {len(a)}，飆股手 {len(fly[h])}；驗證 {valid[h]}")
    keep = set()
    for h in HS:
        keep |= set(ranks[h].head(300).index)
    rows = []
    for b in sorted(keep):
        row = [b, 0 if "-" in b else 1]
        for h in HS:
            a = ranks[h]
            if b in a.index:
                x = a.loc[b]
                row.append([int(x["n"]), int(x["k"])] + [r1(x[f"w{t}"] / x["n"] * 100) for t in TH]
                           + [r1(x["med"]), None if pd.isna(x["tp"]) else int(x["tp"]), r1(x["hs"] / x["n"] * 100), r1(x["lo"])])
            else:
                row.append(None)
        rows.append(row)
    # 已實現＋未實現：賣掉的部分用實際賣出均價，還沒賣的（現在庫存）用最新收盤，對布局均價算這一趟現在的總損益
    lastp = k.groupby("代號")["收"].last()
    ev["rem"] = ev["餘"]
    ev["last"] = ev["代號"].map(lastp)
    den = (ev["實賣張"] + ev["rem"]) * ev["均價"]
    ev["fin"] = np.where(den > 0, ((ev["實賣張"] * ev["實賣價"].fillna(0) + ev["rem"] * ev["last"]) / den - 1) * 100, np.nan)
    # 抱上抱下：抱著的期間曾經漲到 +30% 以上，但這一趟現在總損益不到最高時的 1/4（漲上去沒賣、又吐回 3/4 以上）
    back = {}
    for b, s in ev[ev["分點"].isin(keep) & (ev["全高"] >= 30) & ev["fin"].notna()].groupby("分點"):
        back[b] = [int((s["fin"] < s["全高"] * 0.25).sum()), int(len(s)), r1(s["全高"].mean()), r1(s["fin"].mean())]
    # 實得報酬排名用：每筆布局（至少 20 個交易日前的）現在的總損益（已賣用實際賣價、沒賣用最新收盤）
    # 期望值：每筆平均，單筆最多算到 +100（避免一筆爆發撐高）；已實現賺到的部分再加 25%（真的拿走獲利排前面）
    BONUS = 0.25; CAP = 100.0
    rv = ((ev["實賣價"] / ev["均價"] - 1) * 100).clip(lower=0, upper=CAP).fillna(0)
    tot = ev["實賣張"] + ev["rem"]
    ev["sc"] = ev["fin"].clip(upper=CAP) + BONUS * np.where(tot > 0, ev["實賣張"] / tot, 0) * rv
    real = {}
    for b, s in ev[ev["分點"].isin(keep) & (ev["剩"] >= 20) & ev["fin"].notna()].groupby("分點"):
        f = s["fin"]
        real[b] = [int(len(f)), r1(s["sc"].mean()), r1((f > 0).mean() * 100), r1(f.mean()), r1(f.median()), r1((s["實賣張"] > 0).mean() * 100)]
    # 範例：每個分點漲最多的 8 筆（看最長週期）
    ex = {}
    e2 = ev[ev["分點"].isin(keep)].copy()
    e2["best"] = e2[[f"g{h}" for h in HS]].max(axis=1)
    for b, s in e2.sort_values("best", ascending=False).groupby("分點"):
        ex[b] = [[r.日期, r.代號, names.get(r.代號, ""), int(r.張), round(r.均價, 2), int(r.買天)]
                 + [r1(getattr(r, f"g{h}")) for h in HS] + [None if pd.isna(r.賣天) else int(r.賣天), r1(r.賣價), int(r.實賣張), None if pd.isna(r.實賣價) else round(float(r.實賣價), 2), int(round(r.rem)), None if (r.rem <= 0 or pd.isna(r.last)) else r1((r.last / r.均價 - 1) * 100), r1(r.fin), r1(r.全高)]
                 for r in s.head(8).itertuples()]
    # 最近 20 個交易日飆股手的布局
    dates = sorted(k["日期"].unique()); cut = dates[-20]
    last = k.groupby("代號")["收"].last().to_dict()
    anyf = set().union(*fly.values())
    # 大額布局：單筆布局金額 ≥ 1 億的分點（不是飆股手也列；外資・總公司、隔日衝除外），頁面上可再調門檻（預設 1 億，12/26 起）
    big = (ev["張"] * ev["均價"] * 1000 >= 1e8) & ev["分點"].str.contains("-", regex=False) & ~ev["分點"].isin(dt)
    # 專屬那檔：分點整體實得期望值夠高，而且在「這一檔」以前布局過幾次、大多有賺（頁面再照自己的門檻篩，預設期望值 ≥15、這檔 ≥2 次、平均 ≥20）
    spec = {}
    hst = ev[(ev["剩"] >= 20) & ev["fin"].notna()]
    if SPEC_SOLD > 0:
        hst = hst[hst["實賣張"] >= SPEC_SOLD * (hst["實賣張"] + hst["餘"])]
    for b in [b for b, v in real.items() if v[1] is not None and v[1] >= 5 and "-" in b and b not in dt]:
        for c, g in hst[hst["分點"] == b].groupby("代號"):
            f = g["fin"]
            if len(f) >= 2 and (f > 0).mean() > 0.5 and f.mean() >= 10:
                spec.setdefault(b, {})[c] = [int(len(f)), int(round((f > 0).mean() * 100)), r1(f.mean())]
    pairs = {(b, c) for b, d in spec.items() for c in d}
    big = big | pd.Series([(b, c) in pairs for b, c in zip(ev["分點"], ev["代號"])], index=ev.index)
    recent = [[r.日期, r.代號, names.get(r.代號, ""), r.分點, int(r.張), round(r.均價, 2),
               r1((last.get(r.代號, np.nan) / r.均價 - 1) * 100), [h for h in HS if r.分點 in fly[h]],
               int(round(r.庫)), 1 if (not pd.isna(r.賣天) and r.賣天 <= OUT_DAYS) else 0]   # 現在庫存、已出（布局後 3 個交易日內賣掉一半以上）
              for r in ev[(ev["日期"] >= cut) & (ev["分點"].isin(anyf) | big)].sort_values("日期", ascending=False).itertuples()]
    # 布局表「累計庫存走勢」小圖：最近 24 個交易日，每個（分點, 股票）每天在前15大的買賣超張數（不在前15大＝0，頁面畫灰點）
    inv = None
    if br is not None:
        d24 = days[-24:]
        pr = {(e[3], e[1]) for e in recent}
        sub = br[br["日期"].isin(d24)]
        sub = sub[[(b, c) in pr for b, c in zip(sub["分點"], sub["代號"])]]
        di = {d: i for i, d in enumerate(d24)}
        ser = {}
        for r in sub.itertuples():
            a = ser.setdefault(f"{r.分點}|{r.代號}", [0] * len(d24))
            a[di[r.日期]] += int(round(r.淨))
        # 每檔那 24 天的成交量（張），網頁用「當天買超佔成交量 %」畫柱子高度，各檔同一把尺（12/26）
        cs = {c for _, c in pr}
        kv = k[k["代號"].isin(cs) & k["日期"].isin(d24)]
        vol = {}
        for r in kv.itertuples():
            vol.setdefault(r.代號, [0] * len(d24))[di[r.日期]] = int(round(r.張))
        inv = {"days": d24, "s": ser, "v": vol}
    # 每個分點「平常抱幾天」：每趟布局到賣掉一半的交易日數取中位數（抱超過 120 天沒賣算 121，還沒滿 120 天又還沒賣的不算）
    hd = ev["賣天"].where(ev["賣天"].notna(), np.where(ev["剩"] >= max(HS), max(HS) + 1, np.nan))
    hold = {b: int(v) for b, v in hd.groupby(ev["分點"]).median().dropna().items() if b in keep}
    kmd = geo_km(recent)
    out = {"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "range": [days[0], days[-1]], "days": len(days),
           "H": HS, "HN": HN, "TH": TH, "rule": {"ratio": MIN_RATIO, "value": MIN_VALUE, "w": W, "min_n": MIN_N,
           "min_stocks": MIN_STOCKS, "mult": 1.5, "events": int(len(ev)),
           "dt_days": DT_DAYS, "dt_share": DT_SHARE, "dt_min": DT_MIN},
           "base": {str(h): base[h] for h in HS}, "valid": {str(h): valid[h] for h in HS},
           "fly": {str(h): len(fly[h]) for h in HS}, "ranked": {str(h): len(ranks[h]) for h in HS},
           "br": rows, "examples": ex, "recent": recent, "dt": sorted(dt & keep), "hold": hold, "back": back, "real": real, "spec": spec, "inv": inv, "km": kmd}
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/fly.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    # 「飆」標籤用的小檔：每個週期大噴率信心下限前 30 名分點（只看分點，不含外資・總公司），
    # 和它們最近 20 個交易日的布局（還抱著＝還沒賣掉布局張數一半）。網頁再依門檻（前幾名、最近幾天、布局金額）篩。
    topb = {str(h): [[b, i + 1, r1(x["lo"]), r1(x[f"w{TH[0]}"] / x["n"] * 100), int(x["n"])]
                     for i, (b, x) in enumerate(ranks[h][[("-" in b and b not in dt) for b in ranks[h].index]].head(30).iterrows())] for h in HS}
    tb_all = set(b for v in topb.values() for b, *_ in v)
    pos = {x: i for i, x in enumerate(dates)}
    last_i = len(dates) - 1
    tg = []
    for r in ev[(ev["日期"] >= dates[-20]) & ev["分點"].isin(tb_all)].sort_values("日期", ascending=False).itertuples():
        ago = last_i - pos.get(r.日期, last_i)
        hold = 1 if (pd.isna(r.賣天) or r.賣天 > ago) else 0
        tg.append([r.日期, r.代號, names.get(r.代號, ""), r.分點, int(r.張), int(round(r.張 * r.均價 / 10)), int(ago), hold,
                   None if pd.isna(r.賣天) else int(r.賣天)])
    # 潛龍鏡前15大用：讓這檔上「最近 20 天飆股手布局」榜的飆股手分點（和金翠榜布局表同規則：只看分點、沒賣、庫存 ≥ 50%）
    lay = {str(h): {} for h in HS}
    for e in recent:
        if "-" not in e[3] or e[9] or (e[8] is not None and e[4] and e[8] / e[4] < 0.5):
            continue
        for h in e[7]:
            lay[str(h)].setdefault(e[1], [])
            if e[3] not in lay[str(h)][e[1]]:
                lay[str(h)][e[1]].append(e[3])
    with open(f"{OUT}/fly_tags.json", "w", encoding="utf-8") as f:
        json.dump({"updated": out["updated"], "end": days[-1], "HN": HN, "top": topb, "lay": lay, "ev": tg}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"分點表 {len(rows)}，最近 {len(recent)} 筆")

if __name__ == "__main__":
    main()
