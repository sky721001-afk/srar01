"""單一股東 × 飆股手布局交叉檢查（只印不存）：
拿這位股東在年報十大股東的每段期間（changes.csv），看指定分點在那檔有沒有「飆股手式布局」
（第一次大買：買超 ≥ 前20日均量 5% 且 ≥ 1,000 萬，起算 10 個交易日；規則同 fly.py），
布局日在不在股東持股增加的期間內，布局後漲多少。
用法：python fly_holder.py 陳族元 鄭雅蘋 --br 富邦-新店
"""
import argparse, csv, glob
import numpy as np, pandas as pd
import fly

ap = argparse.ArgumentParser()
ap.add_argument("holders", nargs="+")
ap.add_argument("--br", nargs="+", default=["富邦-新店"])
a = ap.parse_args()

win = [r for r in csv.DictReader(open("data/top10/changes.csv", encoding="utf-8")) if r["股東"] in a.holders]
codes = sorted({r["代號"] for r in win})
names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)

ks = []
for f in sorted(glob.glob("data/k/20[0-9][0-9]/*.csv")):
    x = pd.read_csv(f, usecols=["代號", "日期", "收", "張"], dtype={"代號": str}, encoding="utf-8-sig")
    ks.append(x[x["代號"].isin(codes)])
k = pd.concat(ks).drop_duplicates(["代號", "日期"]).sort_values(["代號", "日期"]).reset_index(drop=True)
g = k.groupby("代號", sort=False)
k["ix"] = g.cumcount()
k["avg20"] = g["張"].transform(lambda s: s.shift(1).rolling(20, min_periods=10).mean())

parts = []
for d in sorted(glob.glob("data/branch/20[0-9][0-9]/[0-9][0-9][0-9][0-9]")):
    y, md = d.split("/")[-2:]
    for f in glob.glob(d + "/*.csv"):
        try:
            x = pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig")
        except Exception:
            continue
        x = x[x["代號"].isin(codes) & x["分點"].isin(a.br)]
        if len(x):
            x = x.copy(); x["日期"] = f"{y}/{md[:2]}/{md[2:]}"; parts.append(x)
br = pd.concat(parts, ignore_index=True)
br["淨"] = br["買進"].fillna(0) - br["賣出"].fillna(0)
br = br.groupby(["代號", "分點", "日期"], as_index=False)["淨"].sum()
m = br.merge(k, on=["代號", "日期"], how="inner")
m["big"] = (m["淨"] >= fly.MIN_RATIO * m["avg20"]) & (m["淨"] * m["收"] * 1000 >= fly.MIN_VALUE) & m["avg20"].notna()
closes = {c: s["收"].values for c, s in k.groupby("代號", sort=False)}
dates_by = {c: s["日期"].values for c, s in k.groupby("代號", sort=False)}

ev = []
for (b, c), s in m.groupby(["分點", "代號"], sort=False):
    s = s.sort_values("ix"); ix = s["ix"].values; net = s["淨"].values; cl = s["收"].values; big = s["big"].values
    cs = closes[c]; j = 0; n = len(ix)
    while j < n:
        if not big[j]:
            j += 1; continue
        x0 = ix[j]; q = amt = 0.0; jj = j
        while jj < n and ix[jj] < x0 + fly.W:
            if net[jj] > 0:
                q += net[jj]; amt += net[jj] * cl[jj]
            jj += 1
        cost = amt / q
        pos = peak = float(net[j]); sq = 0.0; at = np.nan; t = j + 1
        while t < n and ix[t] <= x0 + 120:
            pos += net[t]
            if net[t] < 0: sq += -net[t]
            if pos > peak: peak = pos
            elif pos <= 0.5 * peak and sq > 0:
                at = ix[t] - x0; break
            t += 1
        gs = []
        for h in (20, 60, 120):
            end = h if (np.isnan(at) or at > h) else int(at)
            seg = cs[x0 + 1:min(x0 + end + 1, len(cs))]
            gs.append(round((seg.max() / cost - 1) * 100, 1) if len(seg) else None)
        ev.append((b, c, str(dates_by[c][x0]).replace("/", "-"), round(q), round(cost, 2), gs, at))
        j = jj

print(f"分點 {a.br}；股東 {a.holders}；{len(codes)} 檔；布局 {len(ev)} 筆\n")
hit = 0
for r in sorted(win, key=lambda r: (r["代號"], r["起"])):
    c = r["代號"]
    es = [e for e in ev if e[1] == c]
    inside = [e for e in es if r["起"] <= e[2] <= r["迄"]]
    hit += bool(inside)
    print(f"{c} {names.get(c,'')} {r['股東']} 期間 {r['起']}→{r['迄']}{'(估日)' if r['估日'] else ''} 增 ≥{r['增加張數']}張；期間內布局 {len(inside)} 筆")
    for e in es:
        tag = "★期間內" if e in inside else ("  之後" if e[2] > r["迄"] else "  之前")
        print(f"   {tag} {e[0]} {e[2]} {e[3]:,}張 均價{e[4]}  最高 20日{e[5][0]}% 60日{e[5][1]}% 120日{e[5][2]}%  {'賣一半於第'+str(int(e[6]))+'天' if not np.isnan(e[6]) else '沒賣一半'}")
print(f"\n期間內有布局：{hit}/{len(win)} 段")
