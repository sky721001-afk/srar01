"""回測「族群落後補漲」（12/21 使用者設計）：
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

codes = list(C.columns)
fi = pd.Series({c: fine.get(c) for c in codes})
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
    gf = g[g["hi"] > 0].sort_values(["hi", "lu", "avg"], ascending=False).head(3)
    ex = df.reset_index().rename(columns={"index": "代號"})
    ex["th"] = ex["代號"].map(them)
    ex = ex.explode("th").dropna(subset=["th"])
    gt = ex.groupby("th").agg(hi=("hi", "sum"), lu=("lu", "sum"), avg=("chg", "mean"))
    gt = gt[gt["hi"] > 0].sort_values(["hi", "lu", "avg"], ascending=False).head(3)
    grp = {}
    for k, r in gf.iterrows():
        for c in df.index[df["fine"] == k]:
            grp.setdefault(c, []).append(("產業", k, r["avg"], int(r["hi"])))
    for k, r in gt.iterrows():
        for c in ex.loc[ex["th"] == k, "代號"]:
            grp.setdefault(c, []).append(("題材", k, r["avg"], int(r["hi"])))
    for c, gs in grp.items():
        if df.at[c, "hi"] or df.at[c, "lu"]:
            continue
        gap = df.at[c, "chg"] - max(x[2] for x in gs)
        out.append([d, c, "、".join(f"{x[0]}:{x[1]}" for x in gs), round(df.at[c, "chg"], 2), round(gap, 2),
                    round(bias.at[d, c], 2) if pd.notna(bias.at[d, c]) else None, V.at[d, c],
                    *[Zp[n].at[d, c] / cap.get(c, np.nan) * 100 if cap.get(c, 0) > 0 and pd.notna(Zp[n].at[d, c]) else np.nan for n in (5, 10, 20, 60)],
                    f5.at[d, c], f10.at[d, c], o5.at[d, c], o10.at[d, c]])
    if i % 100 == 0:
        print(d, len(out), f"{time.time()-t0:.0f}s", flush=True)

R = pd.DataFrame(out, columns=["日期", "代號", "族群", "漲幅", "落後", "乖離", "張", "主5", "主10", "主20", "主60", "r5", "r10", "o5", "o10"])
os.makedirs("data/backtest", exist_ok=True)
R.round(3).to_csv("data/backtest/lag_signals.csv", index=False, encoding="utf-8-sig")


def stat(m, name):
    x = R[m].dropna(subset=["r5"])
    y = R[m].dropna(subset=["r10"])
    return [name, len(x), x["日期"].nunique(), round((x["r5"] > 0).mean() * 100, 1), round(x["r5"].mean(), 2),
            round((y["r10"] > 0).mean() * 100, 1) if len(y) else None, round(y["r10"].mean(), 2) if len(y) else None,
            round((x["o5"] > 0).mean() * 100, 1), round(x["o5"].mean(), 2)]


base = R["張"] >= 500
cold = base & (R["乖離"] <= 10)
lag = cold & (R["落後"] <= -2)
g = []
for nm, m in [("族群裡沒漲（量≥500張）", base), ("＋乖離≤10", cold), ("＋落後族群≥2%", lag), ("＋落後≥4%", cold & (R["落後"] <= -4))]:
    g.append(stat(m, nm))
for lagm, ln in [(cold, "乖離≤10"), (lag, "乖離≤10＋落後≥2%")]:
    for zm, zn in [(R["主5"] > 0, "主5>0"), (R["主10"] > 0, "主10>0"), ((R["主5"] > 0) & (R["主10"] > 0), "主5、主10>0"),
                   ((R["主5"] > 0) & (R["主10"] > 0) & (R["主20"] > 0) & (R["主60"] > 0), "四週期都>0"),
                   (R["主5"] >= 0.5, "主5≥0.5"), (R["主10"] >= 1, "主10≥1"), (R["主20"] >= 2, "主20≥2")]:
        g.append(stat(lagm & zm, f"{ln}＋{zn}"))
G = pd.DataFrame(g, columns=["條件", "筆數", "天數", "5日勝率", "5日均報", "10日勝率", "10日均報", "隔天開盤進5日勝率", "隔天開盤進5日均報"])
G.to_csv("data/backtest/lag_grid.csv", index=False, encoding="utf-8-sig")
# 對照：同期全市場量≥500張的股票
allr = f5.stack()
print(G.to_string(index=False))
print(f"期間 {R['日期'].min()}～{R['日期'].max()}；完成 {time.time()-t0:.0f}s")
