"""族群補漲「可調條件」用的回測明細（12/22）：和 backtest_lag.py 同一套，但
  族群取到前 5 名（記名次）、漲停的也留著（標記），5日均量用前 5 天（盤中看得到的），
  輸出精簡訊號表 data/lag_bt_sig.json，網頁依使用者條件即時算勝率。
原說明：回測「族群落後補漲」（12/21 使用者設計）：
  每天取「創100日新高家數 → 漲停家數 → 平均漲幅」排名的細產業前 3 名、題材前 3 名（最多 6 個族群），
  只列這些族群裡今天還沒漲的股票（沒創新高、沒漲停、20MA 乖離 ≤ 門檻、今天漲幅落後族群平均），
  再看主力有沒有買（主力 = 富邦前 15 大分點買超－賣超，用前一天以前的資料，盤中看得到的）。
  報酬用還原價（adjust.py），進場 = 訊號日收盤（盤中訊號的近似）、也算隔天開盤進場；看 5、10 日。
  族群分類用現在的細產業／題材（theme_site.json），有一點後見之明，報告裡會寫。
輸出 data/backtest/lag_grid.csv（各條件勝率）、data/backtest/lag_signals.csv（訊號明細）。
python backtest_lag.py
"""
import glob, json, os, sys, time
import numpy as np
import pandas as pd
import adjust

t0 = time.time()
U = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last")
uni = set(U["代號"])
cap = U.set_index("代號")["發行張數"].astype(float)

# ---- 價格（還原） ----
px = pd.concat([pd.read_csv(f"data/price_{y}.csv", dtype={"代號": str}, encoding="utf-8-sig") for y in (2023, 2024, 2025, 2026)], ignore_index=True)
px = px[px["代號"].isin(uni)].drop_duplicates(["日期", "代號"], keep="last")
raw = px.copy()
px = adjust.adj_k(px, price_cols=("開", "高", "低", "收"), lot_cols=())
C = px.pivot(index="日期", columns="代號", values="收").sort_index()
O = px.pivot(index="日期", columns="代號", values="開").reindex(C.index)
V = (raw.pivot(index="日期", columns="代號", values="成交股數").reindex(C.index) / 1000)
RC = raw.pivot(index="日期", columns="代號", values="收").reindex(C.index)
cal = list(C.index)
print(f"價格 {len(cal)} 天、{C.shape[1]} 檔　{time.time()-t0:.0f}s", flush=True)

# ---- 主力（分點） ----
days = [l.split(",")[0] for l in open("data/branch/index.csv", encoding="utf-8").read().splitlines()[1:]]
rows = {}
for d in days:
    y, m, dd = d.split("/")
    fs = glob.glob(f"data/branch/{y}/{m}{dd}/*.csv")
    if not fs:
        continue
    b = pd.concat([pd.read_csv(f, dtype={"代號": str}, usecols=["代號", "買進", "賣出"]) for f in fs], ignore_index=True)
    rows[d] = (b["買進"] - b["賣出"]).groupby(b["代號"]).sum()
Z = pd.DataFrame(rows).T.reindex(C.index)
print(f"主力 {len(rows)} 天　{time.time()-t0:.0f}s", flush=True)
has = Z.notna().any(axis=1)
Zs = {n: Z.fillna(0).rolling(n, min_periods=n).sum() for n in (5, 10, 20, 60)}
# 盤中只看得到昨天以前的主力
Zp = {n: z.shift(1) for n, z in Zs.items()}

# ---- 分類 ----
T = json.load(open("data/theme_site.json", encoding="utf-8"))
S = T["s"]
fine = {c: v[1] for c, v in S.items() if v[1]}
them = {c: v[2] or [] for c, v in S.items()}

# ---- 每天指標 ----
prevmax = C.shift(1).rolling(100, min_periods=100).max()
hi = (C >= prevmax - 1e-9) & C.notna()
chg = (C / C.shift(1) - 1) * 100
pcr = RC.shift(1)


def tick(x):
    return np.select([x < 10, x < 50, x < 100, x < 500, x < 1000], [0.01, 0.05, 0.1, 0.5, 1.0], 5.0)


lp = np.floor(pcr * 1.1 / tick(pcr * 1.1) + 1e-6) * tick(pcr * 1.1)
lu = (RC >= lp - 1e-9) & RC.notna()
ma20 = C.rolling(20, min_periods=20).mean()
bias = (C / ma20 - 1) * 100
f5 = (C.shift(-5) / C - 1) * 100
f10 = (C.shift(-10) / C - 1) * 100
o5 = (C.shift(-5) / O.shift(-1) - 1) * 100
o10 = (C.shift(-10) / O.shift(-1) - 1) * 100

V5 = V.shift(1).rolling(5, min_periods=5).mean()
codes = list(C.columns)
fi = pd.Series({c: fine.get(c) for c in codes})
TOPN, BMAX, VMIN = 5, 10, 300
out = []
start = cal.index(next(d for d in cal if has.get(d, False))) + 60
for i in range(start, len(cal)):
    d = cal[i]
    h, l, ch = hi.loc[d], lu.loc[d], chg.loc[d]
    ok = C.loc[d].notna() & ch.notna()
    if ok.sum() < 500:
        continue
    df = pd.DataFrame({"hi": h[ok].astype(int), "lu": l[ok].astype(int), "chg": ch[ok]})
    df["fine"] = fi.reindex(df.index)
    g = df.dropna(subset=["fine"]).groupby("fine").agg(hi=("hi", "sum"), lu=("lu", "sum"), avg=("chg", "mean"))
    gf = g[g["hi"] > 0].sort_values(["hi", "lu", "avg"], ascending=False).head(TOPN)
    ex = df.reset_index().rename(columns={"index": "代號"})
    ex["th"] = ex["代號"].map(them)
    ex = ex.explode("th").dropna(subset=["th"])
    gt = ex.groupby("th").agg(hi=("hi", "sum"), lu=("lu", "sum"), avg=("chg", "mean"))
    gt = gt[gt["hi"] > 0].sort_values(["hi", "lu", "avg"], ascending=False).head(TOPN)
    rk = {}
    for j, k in enumerate(gf.index):
        for c in df.index[df["fine"] == k]:
            rk[c] = min(rk.get(c, 9), j + 1)
    for j, k in enumerate(gt.index):
        for c in ex.loc[ex["th"] == k, "代號"]:
            rk[c] = min(rk.get(c, 9), j + 1)
    bd, vd = bias.loc[d], V5.loc[d]
    for c, r in rk.items():
        b, v = bd.get(c), vd.get(c)
        if pd.isna(b) or b > BMAX or pd.isna(v) or v < VMIN or pd.isna(f5.at[d, c]):
            continue
        zz = [Zp[n].at[d, c] / cap[c] * 100 if cap.get(c, 0) > 0 and pd.notna(Zp[n].at[d, c]) else None for n in (5, 10, 20, 60)]
        if zz[0] is None:
            continue
        r10 = f10.at[d, c]
        out.append([i, r, int(df.at[c, "lu"]), round(b * 10), int(round(v)), *[round(z * 100) for z in zz],
                    round(f5.at[d, c] * 100), None if pd.isna(r10) else round(r10 * 100)])
    if i % 100 == 0:
        print(d, len(out), f"{time.time()-t0:.0f}s", flush=True)
first = cal[start]
json.dump({"made": cal[-1], "from": first, "to": cal[out[-1][0]] if out else None, "days": [cal[k] for k in sorted({o[0] for o in out})],
           "range": {"top": TOPN, "bias": BMAX, "vol": VMIN},
           "cols": ["日", "族群名次", "漲停", "乖離x10", "5日均量", "主5x100", "主10x100", "主20x100", "主60x100", "5日報x100", "10日報x100"],
           "rows": out}, open("data/lag_bt_sig.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("rows", len(out), f"{time.time()-t0:.0f}s")
