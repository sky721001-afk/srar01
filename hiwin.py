"""高勝率分點（低買高賣）回測：每個券商分點「大買」一檔股票之後，5 日、20 日的漲跌，算勝率、平均報酬、次數。
資料：data/branch（每天每檔 買超前15＋賣超前15 分點）、data/k（日K、成交張數）、data/index_k.csv（加權/櫃買）。
大買的定義（一筆＝某分點某天在某檔的買超）：
  買超張數 ≥ 該股前 20 日平均成交量的 5%，且買超金額 ≥ 1,000 萬（用當天收盤價估）。
  同一分點同一檔 10 個交易日內只算第一次（連續幾天買同一波，算一次）。
報酬：用大買當天收盤價當進場價（分點真正成本拿不到），看第 5、20 個交易日收盤。
超額：同期間減掉大盤（上市減加權、上櫃減櫃買）。
低買高賣：大買後 60 個交易日內，這個分點在賣超前15 裡累計賣出到買進的一半，
  賣出那幾天的收盤均價（依張數加權）高於進場價＝高賣，低於＝低賣；60 天內沒賣到一半＝還抱著。
排名：20 日勝率的 95% 信心下限（次數少的分點會被往下拉，避免運氣好的少數幾筆排前面），
  至少 12 筆、至少 5 檔不同股票才排名；信心下限 ≥ 50 算「高勝率分點」。
驗證：用前半段資料選出的高勝率分點，在後半段（沒拿來選的資料）再算一次勝率。
輸出：data/hiwin/hiwin.json（排行＋範例＋最近高手買進）。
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
SELL_WIN = 60         # 低買高賣：看幾個交易日內的賣出
MIN_N = 12            # 排名最少筆數
MIN_STOCKS = 5        # 排名最少幾檔不同股票
HIGH_LO = 50          # 信心下限 ≥ 這個％ 才算「高勝率分點」（全部大買平均約 47%）
RECENT = 20           # 「最近高手買進」看最近幾個交易日
OUT = "data/hiwin"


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
    g = df.groupby("代號", sort=False)
    df["ix"] = g.cumcount()
    df["avg20"] = g["張"].transform(lambda s: s.shift(1).rolling(20, min_periods=10).mean())
    for h in (5, 20):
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

    # 報酬與超額
    def idx_ret(row_m, d0, d1):
        s = idx.get("櫃買" if row_m == "上櫃" else "加權", {})
        a, b = s.get(d0), s.get(d1)
        return (b / a - 1) if a and b else np.nan

    mk = ev["代號"].map(mkt).fillna("上市").values
    for h in (5, 20):
        ev[f"r{h}"] = (ev[f"c{h}"] / ev["收"] - 1) * 100
        ev[f"x{h}"] = ev[f"r{h}"] - np.array([idx_ret(a, b, c) * 100 if isinstance(c, str) else np.nan
                                               for a, b, c in zip(mk, ev["日期"].values, ev[f"d{h}"].values)])

    # 低買高賣：之後 SELL_WIN 天內賣出一半的收盤均價
    seq = {}
    for (b, c), s in m[["分點", "代號", "ix", "淨", "收"]].groupby(["分點", "代號"], sort=False):
        s = s.sort_values("ix")
        seq[(b, c)] = (s["ix"].values, s["淨"].values, s["收"].values)
    last_ix = k.groupby("代號")["ix"].max().to_dict()
    res, sell_px = [], []
    for b, c, x, q, px in zip(ev["分點"].values, ev["代號"].values, ev["ix"].values, ev["淨"].values, ev["收"].values):
        ixs, nets, cls = seq[(b, c)]
        j = bisect_right(ixs, x)
        need, got, amt = 0.5 * q, 0.0, 0.0
        out = None
        while j < len(ixs) and ixs[j] <= x + SELL_WIN:
            if nets[j] < 0:
                take = min(-nets[j], need - got)
                got += take
                amt += take * cls[j]
                if got >= need - 1e-9:
                    avg = amt / got
                    out = ("高賣" if avg > px else "低賣", avg)
                    break
            j += 1
        if out is None:
            out = ("抱著", np.nan) if last_ix.get(c, 0) >= x + SELL_WIN else ("未定", np.nan)
        res.append(out[0])
        sell_px.append(out[1])
    ev["賣"] = res
    ev["賣價"] = sell_px

    # 分點彙總
    done = ev[ev["r20"].notna()]
    base_w = (done["r20"] > 0).mean() * 100
    rows = []
    for b, s in done.groupby("分點"):
        n = len(s)
        w = int((s["r20"] > 0).sum())
        sold = s[s["賣"].isin(["高賣", "低賣", "抱著"])]
        hi = int((sold["賣"] == "高賣").sum())
        rows.append({
            "分點": b, "n": n, "檔": int(s["代號"].nunique()),
            "w20": round(w / n * 100, 1), "w5": round((s["r5"] > 0).mean() * 100, 1),
            "r5": round(s["r5"].mean(), 2), "r20": round(s["r20"].mean(), 2),
            "x20": round(s["x20"].mean(), 2), "xw20": round((s["x20"] > 0).mean() * 100, 1),
            "hs": round(hi / len(sold) * 100, 1) if len(sold) else None, "hsn": len(sold),
            "lo": round(wilson_low(w, n) * 100, 1),
            "外": 0 if "-" in b else 1,   # 1＝外資或總公司（名稱沒有「-」的），不是單一分點
        })
    allb = pd.DataFrame(rows)
    rk = allb[(allb["n"] >= MIN_N) & (allb["檔"] >= MIN_STOCKS)].sort_values(["lo", "r20"], ascending=False)
    rk = rk.reset_index(drop=True)
    rk["名"] = rk.index + 1
    top = rk.head(300)
    top_set = set(rk[(rk["lo"] >= HIGH_LO)]["分點"])   # 「高勝率」：信心下限 ≥ HIGH_LO

    # 驗證：用前半段選出的高勝率分點，看後半段（沒看過的資料）表現
    dd = sorted(done["日期"].unique())
    mid = dd[len(dd) // 2]
    a, bh = done[done["日期"] < mid], done[done["日期"] >= mid]
    ga = a.groupby("分點").agg(n=("r20", "size"), w=("r20", lambda x: int((x > 0).sum())), k=("代號", "nunique"))
    ga = ga[(ga["n"] >= 10) & (ga["k"] >= MIN_STOCKS)]
    pick = [b for b, w, n in zip(ga.index, ga["w"], ga["n"]) if wilson_low(w, n) * 100 >= HIGH_LO]
    tb = bh[bh["分點"].isin(pick)]
    val = {"split": mid, "picked": len(pick), "n": int(len(tb)),
           "w20": round((tb["r20"] > 0).mean() * 100, 1) if len(tb) else None,
           "r20": round(tb["r20"].mean(), 2) if len(tb) else None,
           "base_w20": round((bh["r20"] > 0).mean() * 100, 1), "base_r20": round(bh["r20"].mean(), 2)}

    # 每個排名分點的最近 8 筆範例
    names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)
    ex = {}
    evs = ev.sort_values("日期", ascending=False)
    for b, s in evs[evs["分點"].isin(set(top["分點"]))].groupby("分點"):
        ex[b] = [[r.日期, r.代號, names.get(r.代號, ""), int(r.淨), round(r.收, 2),
                  None if pd.isna(r.r5) else round(r.r5, 1), None if pd.isna(r.r20) else round(r.r20, 1), r.賣]
                 for r in s.head(8).itertuples()]

    # 最近高手買進
    dates = sorted(k["日期"].unique())
    cut = dates[-RECENT] if len(dates) >= RECENT else dates[0]
    latest_close = k.groupby("代號")["收"].last().to_dict()
    rinfo = rk.set_index("分點")
    recent = []
    for r in ev[(ev["日期"] >= cut) & ev["分點"].isin(top_set)].sort_values("日期", ascending=False).itertuples():
        bi = rinfo.loc[r.分點]
        now = latest_close.get(r.代號)
        recent.append([r.日期, r.代號, names.get(r.代號, ""), r.分點, int(r.淨), round(r.收, 2),
                       round((now / r.收 - 1) * 100, 1) if now else None, float(bi["w20"]), int(bi["n"]), int(bi["名"])])

    os.makedirs(OUT, exist_ok=True)
    cols = ["名", "分點", "n", "檔", "w20", "w5", "r5", "r20", "x20", "xw20", "hs", "hsn", "lo", "外"]
    out = {
        "updated": datetime.now().strftime("%Y/%m/%d %H:%M"),
        "range": [bdays[0], bdays[-1]], "days": len(bdays),
        "rule": {"ratio": MIN_RATIO, "value": MIN_VALUE, "gap": GAP, "sell_win": SELL_WIN, "min_n": MIN_N, "min_stocks": MIN_STOCKS},
        "base": {"n": int(len(done)), "w20": round(base_w, 1), "r20": round(done["r20"].mean(), 2),
                 "w5": round((done["r5"] > 0).mean() * 100, 1), "r5": round(done["r5"].mean(), 2),
                 "branches": int(done["分點"].nunique()), "ranked": int(len(rk)), "high": len(top_set)},
        "cols": cols, "rank": top[cols].astype(object).where(top[cols].notna(), None).values.tolist(),
        "examples": ex, "recent": recent[:300], "valid": val,
    }
    with open(f"{OUT}/hiwin.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    if "--events" in sys.argv:   # 每筆大買明細（約 5MB，只在要查的時候輸出，不存進 GitHub）
        ev[["日期", "代號", "分點", "淨", "收", "avg20", "r5", "r20", "x5", "x20", "賣", "賣價"]].round(3).to_csv(
            f"{OUT}/events.csv.gz", index=False, compression="gzip")
    print(f"全部大買 20日勝率 {base_w:.1f}%，排名分點 {len(rk)}，高勝率 {len(top_set)}，最近買進 {len(recent)} 筆，{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
