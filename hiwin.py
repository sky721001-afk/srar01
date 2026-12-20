"""高勝率分點（低買高賣）回測：每個券商分點「大買」一檔股票之後，5日、10日、1月、3月、半年的漲跌，算勝率、平均報酬、次數。
資料：data/branch（每天每檔 買超前15＋賣超前15 分點）、data/k（日K、成交張數）、data/index_k.csv（加權/櫃買）。
大買的定義（一筆＝某分點某天在某檔的買超）：
  買超張數 ≥ 該股前 20 日平均成交量的 5%，且買超金額 ≥ 1,000 萬（用當天收盤價估）。
  同一分點同一檔 10 個交易日內只算第一次（連續幾天買同一波，算一次）。
報酬：用大買當天收盤價當進場價（分點真正成本拿不到），看第 N 個交易日收盤（N＝5、10、20、60、120）；
  如果分點在第 N 天之前已經賣掉買進量的一半，改用它賣出那幾天的收盤均價（賣掉後的漲跌不算它的）。
超額：同期間減掉大盤（上市減加權、上櫃減櫃買）。
低買高賣：同一個週期內，這個分點的庫存（大買後每天買賣超累加，繼續加碼也算）掉到曾經最高庫存的一半以下＝下車，
  賣出那幾天的收盤均價（依張數加權）高於進場價＝高賣，低於＝低賣；週期內沒賣到一半＝還抱著。
排名（每個週期各自排）：勝率的 95% 信心下限（次數少的分點會被往下拉，避免運氣好的少數幾筆排前面），
  至少 12 筆、至少 5 檔不同股票才排名；信心下限 ≥ 50 算「高勝率分點」。
驗證：用前半段資料選出的高勝率分點，在後半段（沒拿來選的資料）再算一次勝率。
輸出：data/hiwin/hiwin.json（排行＋範例＋最近高手買進，給高勝率分點頁）、
      data/hiwin/tags.json（最近 20 個交易日高勝率分點買過的股票＋高勝率分點名單，給各頁股名旁和潛龍鏡分點表的「高」標籤）。
用法：python hiwin.py            加 --events 另存每筆大買明細 data/hiwin/events.csv.gz（不進 GitHub）
"""
import glob, json, math, os, sys, time
from bisect import bisect_right
from datetime import datetime

import numpy as np
import pandas as pd

MIN_RATIO = 0.05      # 買超張數 / 前20日均量
MIN_VALUE = 1e7       # 買超金額（元）
GAP = 10              # 同分點同檔幾個交易日內只算一次
HS = [5, 10, 20, 60, 120]   # 週期（交易日）：5日、10日、1個月、3個月、半年
HN = {"5": "5日", "10": "10日", "20": "1月", "60": "3月", "120": "半年"}
TOP = 300             # 每個週期取前幾名的分點放進網頁資料
MIN_N = 12            # 排名最少筆數
MIN_STOCKS = 5        # 排名最少幾檔不同股票
HIGH_LO = 50          # 信心下限 ≥ 這個％ 才算「高勝率分點」（全部大買平均約 47%）
RECENT = 20           # 「最近高手買進」看最近幾個交易日
DT_DAYS, DT_SHARE, DT_MIN = 6, 0.5, 5   # 隔日衝／短沖：至少 5 筆大買、一半以上在 6 個交易日內就賣掉一半（中位數 ≤ 6 天，少數長抱拉不過關）→ 不標「高」，分點旁標「隔」
OUT = os.environ.get("HIWIN_OUT", "data/hiwin")   # 預覽時改寫到 data/hiwin_pre
ADJ = os.environ.get("ADJ", "0") == "1"           # 1＝還原除權息、減資（adjust.py，讀 data/k/corpact.csv）
def wilson_low(w, n, z=1.96):
    if n == 0:
        return 0.0
    p = w / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - r) / d


def load_k():
    fs = sorted(glob.glob("data/k/20[0-9][0-9]/*.csv"))
    df = pd.concat((pd.read_csv(f, usecols=["代號", "日期", "收", "張"], dtype={"代號": str}, encoding="utf-8-sig") for f in fs),
                   ignore_index=True)
    df = df[df["代號"].str.fullmatch(r"[1-9]\d{3}")].drop_duplicates(["代號", "日期"]).sort_values(["代號", "日期"])
    if ADJ:
        import adjust
        df = adjust.adj_k(df.reset_index(drop=True))
    g = df.groupby("代號", sort=False)
    df["ix"] = g.cumcount()
    df["avg20"] = g["張"].transform(lambda s: s.shift(1).rolling(20, min_periods=10).mean())
    for h in HS:
        df[f"c{h}"] = g["收"].shift(-h)
        df[f"d{h}"] = g["日期"].shift(-h)
    return df.reset_index(drop=True)


def load_index():
    ik = pd.read_csv("data/index_k.csv", encoding="utf-8-sig")
    return {m: dict(zip(s["日期"], s["收"])) for m, s in ik.groupby("代號")}


def load_market():
    p = "data/disp_sector.csv"
    if not os.path.exists(p):
        return {}
    s = pd.read_csv(p, dtype=str, encoding="utf-8-sig")
    return dict(zip(s["代號"], s["市場"]))


def load_branch():
    days = []
    for d in sorted(glob.glob("data/branch/20[0-9][0-9]/[0-9][0-9][0-9][0-9]")):
        y, md = d.split("/")[-2:]
        days.append((f"{y}/{md[:2]}/{md[2:]}", d))
    parts = []
    for day, d in days:
        for f in glob.glob(d + "/*.csv"):
            try:
                x = pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig")
            except Exception:
                continue
            x["日期"] = day
            parts.append(x)
    br = pd.concat(parts, ignore_index=True)
    br["淨"] = br["買進"].fillna(0) - br["賣出"].fillna(0)
    br = br.groupby(["代號", "分點", "日期"], as_index=False)["淨"].sum()
    return br, [d for d, _ in days]


def main():
    t0 = time.time()
    k = load_k()
    idx = load_index()
    mkt = load_market()
    br, bdays = load_branch()
    if ADJ:
        import adjust
        br = adjust.adj_lots(br)
        print("已還原除權息、減資（價格與張數）")
    print(f"載入：K {len(k):,} 列，分點 {len(br):,} 列，{len(bdays)} 天（{bdays[0]}～{bdays[-1]}），{time.time()-t0:.0f}s")

    m = br.merge(k, on=["代號", "日期"], how="inner")
    m["值"] = m["淨"] * m["收"] * 1000
    cand = m[(m["淨"] >= MIN_RATIO * m["avg20"]) & (m["值"] >= MIN_VALUE) & m["avg20"].notna()]
    cand = cand.sort_values(["分點", "代號", "ix"])

    # 同分點同檔 GAP 天內只留第一筆
    keep = np.zeros(len(cand), bool)
    last_key, last_ix = None, -999
    for i, (b, c, x) in enumerate(zip(cand["分點"].values, cand["代號"].values, cand["ix"].values)):
        key = (b, c)
        if key != last_key or x - last_ix > GAP:
            keep[i] = True
            last_key, last_ix = key, x
    ev = cand[keep].copy()
    print(f"大買候選 {len(cand):,} 筆，去掉連續買同一波後 {len(ev):,} 筆")

    # 報酬與超額（每個週期都算）
    def idx_ret(row_m, d0, d1):
        s = idx.get("櫃買" if row_m == "上櫃" else "加權", {})
        a, b = s.get(d0), s.get(d1)
        return (b / a - 1) if a and b else np.nan

    mk = ev["代號"].map(mkt).fillna("上市").values
    for h in HS:
        ev[f"r{h}"] = (ev[f"c{h}"] / ev["收"] - 1) * 100
        ev[f"x{h}"] = ev[f"r{h}"] - np.array([idx_ret(a, b, c) * 100 if isinstance(c, str) else np.nan
                                               for a, b, c in zip(mk, ev["日期"].values, ev[f"d{h}"].values)])

    # 低買高賣：大買後第幾天累計賣出到買進的一半、那時的賣出收盤均價（看到最長週期為止）
    seq = {}
    for (b, c), s in m[["分點", "代號", "ix", "淨", "收"]].groupby(["分點", "代號"], sort=False):
        s = s.sort_values("ix")
        seq[(b, c)] = (s["ix"].values, s["淨"].values, s["收"].values)
    last_ix = k.groupby("代號")["ix"].max().to_dict()
    sold_at, sell_px = [], []
    for b, c, x, q in zip(ev["分點"].values, ev["代號"].values, ev["ix"].values, ev["淨"].values):
        ixs, nets, cls = seq[(b, c)]
        j = bisect_right(ixs, x)
        # 庫存掉到曾經最高庫存一半以下那天＝下車（大買後繼續加碼也算進庫存，分批長抱不會被當成賣掉）；
        # 賣價＝這段期間賣出那幾天的收盤均價（依張數加權）
        pos = peak = float(q); sq = amt = 0.0
        at, avg = np.nan, np.nan
        while j < len(ixs) and ixs[j] <= x + max(HS):
            pos += nets[j]
            if nets[j] < 0:
                sq += -nets[j]; amt += -nets[j] * cls[j]
            if pos > peak:
                peak = pos
            elif pos <= 0.5 * peak and sq > 0:
                at, avg = ixs[j] - x, amt / sq
                break
            j += 1
        sold_at.append(at)
        sell_px.append(avg)
    ev["賣天"] = sold_at
    ev["賣價"] = sell_px
    ev["剩"] = ev["代號"].map(last_ix) - ev["ix"]          # 大買後資料還有幾天
    for h in HS:
        hit = ev["賣天"] <= h
        ev[f"s{h}"] = np.where(hit, np.where(ev["賣價"] > ev["收"], "高賣", "低賣"),
                               np.where(ev["剩"] >= h, "抱著", "未定"))

    # 隔日衝分點：大買後 DT_DAYS 個交易日內就下車的比例 ≥ DT_SHARE（今天買隔天賣），排名留著但不算高勝率
    dt = set(b for b, q in ev.groupby("分點")["賣天"] if len(q) >= DT_MIN and (q <= DT_DAYS).mean() >= DT_SHARE)
    print(f"隔日衝分點 {len(dt)} 個")

    # 只算分點還抱著的期間：週期內已經賣掉買進量一半的，報酬改用它賣出那幾天的收盤均價（賣掉後的漲跌不算它的），
    # 超額也只減到賣出那天的大盤；週期內沒賣到一半的，照第 N 天收盤算。整個週期都有資料才算（c{h} 有值）。
    dates_by = {c: s["日期"].values for c, s in k.groupby("代號", sort=False)}
    sd_date = np.array([dates_by[c][int(x + sd)] if not pd.isna(sd) and int(x + sd) < len(dates_by[c]) else None
                        for c, x, sd in zip(ev["代號"].values, ev["ix"].values, ev["賣天"].values)], dtype=object)
    for h in HS:
        sold = (ev["賣天"] <= h).values
        full = ev[f"c{h}"].notna().values
        r = np.where(sold, (ev["賣價"] / ev["收"] - 1) * 100, ev[f"r{h}"])
        ev[f"r{h}"] = np.where(full, r, np.nan)
        endd = np.where(sold, sd_date, ev[f"d{h}"].values)
        ev[f"x{h}"] = ev[f"r{h}"] - np.array([idx_ret(a, b, c) * 100 if isinstance(c, str) else np.nan
                                               for a, b, c in zip(mk, ev["日期"].values, endd)])

    # 每個週期：分點彙總、排名、驗證
    names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)
    stats, base, valid, high = {}, {}, {}, {}
    for h in HS:
        done = ev[ev[f"r{h}"].notna()]
        base[h] = {"n": int(len(done)), "w": round((done[f"r{h}"] > 0).mean() * 100, 1) if len(done) else None,
                   "r": round(done[f"r{h}"].mean(), 2) if len(done) else None,
                   "start": done["日期"].min() if len(done) else None, "end": done["日期"].max() if len(done) else None}
        g = done.groupby("分點")
        agg = pd.DataFrame({
            "n": g.size(), "k": g["代號"].nunique(),
            "w": g[f"r{h}"].apply(lambda x: int((x > 0).sum())),
            "r": g[f"r{h}"].mean(), "x": g[f"x{h}"].mean(),
            "hi": g[f"s{h}"].apply(lambda x: int((x == "高賣").sum())),
            "hd": g[f"s{h}"].apply(lambda x: int(x.isin(["高賣", "低賣", "抱著"]).sum())),
        })
        agg["lo"] = [wilson_low(w, n) * 100 for w, n in zip(agg["w"], agg["n"])]
        agg["ok"] = (agg["n"] >= MIN_N) & (agg["k"] >= MIN_STOCKS)
        stats[h] = agg
        high[h] = set(agg[agg["ok"] & (agg["lo"] >= HIGH_LO)].index) - dt
        dd = sorted(done["日期"].unique())
        if len(dd) >= 40:
            mid = dd[len(dd) // 2]
            a, bh = done[done["日期"] < mid], done[done["日期"] >= mid]
            ga = a.groupby("分點").agg(n=(f"r{h}", "size"), w=(f"r{h}", lambda x: int((x > 0).sum())), k=("代號", "nunique"))
            ga = ga[(ga["n"] >= 10) & (ga["k"] >= MIN_STOCKS)]
            pick = [b for b, w, n in zip(ga.index, ga["w"], ga["n"]) if wilson_low(w, n) * 100 >= HIGH_LO and b not in dt]
            tb = bh[bh["分點"].isin(pick)]
            valid[h] = {"split": mid, "picked": len(pick), "n": int(len(tb)),
                        "w": round((tb[f"r{h}"] > 0).mean() * 100, 1) if len(tb) else None,
                        "r": round(tb[f"r{h}"].mean(), 2) if len(tb) else None,
                        "base_w": round((bh[f"r{h}"] > 0).mean() * 100, 1), "base_r": round(bh[f"r{h}"].mean(), 2)}
        print(f"  {h}日：{len(done):,} 筆，平均勝率 {base[h]['w']}，排名 {int(agg['ok'].sum())}，高勝率 {len(high[h])}")

    # 分點表：任一週期排得上名的分點，每個週期一組 [筆數, 檔數, 勝率, 平均報酬, 超額, 低買高賣, 信心下限]（排不上名的週期是 null）
    keep_b = set()
    for h in HS:
        a = stats[h][stats[h]["ok"]].sort_values("lo", ascending=False)
        keep_b |= set(a.head(TOP).index)
    r1 = lambda v: None if v is None or pd.isna(v) else round(float(v), 1)
    r2 = lambda v: None if v is None or pd.isna(v) else round(float(v), 2)
    br_rows = []
    for b in sorted(keep_b):
        row = [b, 0 if "-" in b else 1]
        for h in HS:
            a = stats[h]
            if b in a.index and a.at[b, "ok"]:
                x = a.loc[b]
                row.append([int(x["n"]), int(x["k"]), r1(x["w"] / x["n"] * 100), r2(x["r"]), r2(x["x"]),
                            r1(x["hi"] / x["hd"] * 100) if x["hd"] else None, r1(x["lo"])])
            else:
                row.append(None)
        br_rows.append(row)

    # 範例：每個分點最近 8 筆大買，附各週期報酬和最長週期內有沒有高賣
    ex = {}
    evs = ev[ev["分點"].isin(keep_b)].sort_values("日期", ascending=False)
    for b, s in evs.groupby("分點"):
        ex[b] = [[r.日期, r.代號, names.get(r.代號, ""), int(r.淨), round(r.收, 2)]
                 + [r1(getattr(r, f"r{h}")) for h in HS]
                 + [None if pd.isna(r.賣天) else int(r.賣天), r1(r.賣價)]
                 for r in s.head(8).itertuples()]

    # 最近 RECENT 個交易日：任一週期的高勝率分點大買（網頁依選的週期篩）
    dates = sorted(k["日期"].unique())
    cut = dates[-RECENT] if len(dates) >= RECENT else dates[0]
    latest_close = k.groupby("代號")["收"].last().to_dict()
    any_high = set().union(*high.values())
    recent, tags = [], {str(h): {} for h in HS}
    for r in ev[(ev["日期"] >= cut) & ev["分點"].isin(any_high)].sort_values("日期", ascending=False).itertuples():
        now = latest_close.get(r.代號)
        hs_ = [h for h in HS if r.分點 in high[h]]
        recent.append([r.日期, r.代號, names.get(r.代號, ""), r.分點, int(r.淨), round(r.收, 2),
                       round((now / r.收 - 1) * 100, 1) if now else None, hs_])
        for h in hs_:
            a = stats[h].loc[r.分點]
            tags[str(h)].setdefault(r.代號, []).append([r.日期, r.分點, int(r.淨), r1(a["w"] / a["n"] * 100), int(a["n"])])

    os.makedirs(OUT, exist_ok=True)
    out = {
        "updated": datetime.now().strftime("%Y/%m/%d %H:%M"),
        "range": [bdays[0], bdays[-1]], "days": len(bdays), "H": HS, "HN": HN,
        "rule": {"ratio": MIN_RATIO, "value": MIN_VALUE, "gap": GAP, "min_n": MIN_N, "min_stocks": MIN_STOCKS,
                 "high_lo": HIGH_LO, "recent": RECENT, "events": int(len(ev)),
                 "dt_days": DT_DAYS, "dt_share": DT_SHARE, "dt_min": DT_MIN},
        "base": {str(h): base[h] for h in HS}, "valid": {str(h): valid.get(h) for h in HS},
        "high": {str(h): len(high[h]) for h in HS}, "ranked": {str(h): int(stats[h]["ok"].sum()) for h in HS},
        "br": br_rows, "examples": ex, "recent": recent, "dt": sorted(dt & keep_b),
    }
    with open(f"{OUT}/hiwin.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    with open(f"{OUT}/tags.json", "w", encoding="utf-8") as f:   # 給各頁股名旁「高」標籤用的小檔
        brs = {b: {str(h): [r1(stats[h].at[b, "w"] / stats[h].at[b, "n"] * 100), int(stats[h].at[b, "n"]), r1(stats[h].at[b, "lo"])]
                   for h in HS if b in high[h]} for b in any_high}   # 高勝率分點本身（潛龍鏡分點表的「高」用）
        json.dump({"updated": out["updated"], "end": bdays[-1], "recent": RECENT, "HN": HN, "tags": tags, "br": brs, "dt": sorted(dt)},
                  f, ensure_ascii=False, separators=(",", ":"))
    if "--events" in sys.argv:   # 每筆大買明細（只在要查的時候輸出，不存進 GitHub）
        cols = ["日期", "代號", "分點", "淨", "收", "avg20", "賣天", "賣價"] + [f"{p}{h}" for h in HS for p in "rxs"]
        ev[cols].round(3).to_csv(f"{OUT}/events.csv.gz", index=False, compression="gzip")
    print(f"共 {len(ev):,} 筆大買，分點表 {len(br_rows)} 個，最近 {len(recent)} 筆，{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
