"""或躍在淵「族群補漲」用的資料：data/lag_web.json（收盤後算一次，盤中網頁拿即時價套上去）。
規則（backtest_lag.py 回測挑出來的，12/21）：
  族群 = 今天創100日新高家數 → 漲停家數 → 平均漲幅 排名的細產業前 3 名＋題材前 3 名（盤中用即時價重排）
  成立 = 族群裡今天沒創新高、沒漲停，現價 ≤ 20MA（乖離 ≤ 0），主5 ≥ 0.5（主力 5 日買超 ≥ 發行張數 0.5%），5日均量 ≥ 500 張
  主力 5／10／20／60 日都買超 → 四週期標示
輸出：
  s[代號] = [名稱, 昨收, 前19日收盤合計(含今天), 100日新高門檻(前100日最高收盤), 主5, 主10, 主20, 主60, 5日均量, 市場]
  （給明天盤中用：明天的 20MA = (前19日收盤合計 + 現價) ÷ 20；現價 ≥ 門檻 = 盤中創 100 日新高）
  today = 今天收盤算的族群和成立名單；bt = 回測成績
"""
import glob, json, math
import numpy as np
import pandas as pd

P = {"top": 3, "bias": 0, "z5": 0.5, "avgvol": 500}


def num(x, d=2):
    return None if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else round(float(x), d)


def main():
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    uni = set(n.index)
    px = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in sorted(glob.glob("data/price_20[0-9][0-9].csv"))[-2:]], ignore_index=True)
    px = px[px["代號"].isin(uni)].drop_duplicates(["日期", "代號"], keep="last")
    C = px.pivot(index="日期", columns="代號", values="收").sort_index().ffill()
    cal = list(C.index)
    last = cal[-1]
    # 主力 5/10/20/60：分點檔（富邦前 15 大買超－賣超），和金翠榜同一套
    days = [l.split(",")[0] for l in open("data/branch/index.csv", encoding="utf-8").read().splitlines()[1:]][-60:]
    Z = {}
    for d in days:
        y, m, dd = d.split("/")
        fs = glob.glob(f"data/branch/{y}/{m}{dd}/*.csv")
        if fs:
            b = pd.concat([pd.read_csv(f, dtype={"代號": str}, usecols=["代號", "買進", "賣出"]) for f in fs], ignore_index=True)
            Z[d] = (b["買進"] - b["賣出"]).groupby(b["代號"]).sum()
    Z = pd.DataFrame(Z).fillna(0)
    cap = n["發行張數"].astype(float)
    zz = {k: (Z.iloc[:, -k:].sum(axis=1) / cap * 100) for k in (5, 10, 20, 60)}
    s19 = C.iloc[-19:].sum()
    hi100 = C.iloc[-100:].max()
    s = {}
    for c in C.columns:
        if pd.isna(C[c].iloc[-1]):
            continue
        s[c] = [n.at[c, "名稱"], num(C[c].iloc[-1]), num(s19[c]), num(hi100[c]),
                *[num(zz[k].get(c), 2) for k in (5, 10, 20, 60)], num(n.at[c, "5日均量"], 0), n.at[c, "上市櫃別"] if isinstance(n.at[c, "上市櫃別"], str) else None]

    # 今天收盤版
    T = json.load(open("data/theme_site.json", encoding="utf-8"))["s"]
    prev = C.iloc[-2]
    ch = (C.iloc[-1] / prev - 1) * 100
    hi = C.iloc[-1] >= C.iloc[-101:-1].max() - 1e-9
    lu = pd.to_numeric(n["今日漲停"], errors="coerce").fillna(0) > 0
    ma = C.iloc[-20:].mean()
    bias = (C.iloc[-1] / ma - 1) * 100
    zp = {k: (Z.iloc[:, -k - 1:-1].sum(axis=1) / cap * 100) for k in (5, 10, 20, 60)}   # 盤中只看得到昨天以前的主力
    G = {}
    for c in s:
        if pd.isna(ch.get(c)):
            continue
        keys = ([("產業", T[c][1])] if c in T and T[c][1] else []) + [("題材", t) for t in (T.get(c, [0, 0, []])[2] or [])]
        for k in keys:
            g = G.setdefault(k, [0, 0, []])
            g[0] += int(hi.get(c, False)); g[1] += int(lu.get(c, False)); g[2].append(ch[c])
    top = []
    for kind in ("產業", "題材"):
        e = [(k[1], v[0], v[1], float(np.mean(v[2]))) for k, v in G.items() if k[0] == kind and v[0] > 0]
        e.sort(key=lambda x: (-x[1], -x[2], -x[3]))
        top += [[kind, a, b, cc, round(d, 2)] for a, b, cc, d in e[:P["top"]]]
    hits = []
    for c in s:
        if c not in T or hi.get(c, False) or lu.get(c, False):
            continue
        mine = [g for g in top if (g[0] == "產業" and T[c][1] == g[1]) or (g[0] == "題材" and g[1] in (T[c][2] or []))]
        if not mine or pd.isna(bias.get(c)):
            continue
        z5 = zp[5].get(c)
        if bias[c] <= P["bias"] and z5 is not None and z5 >= P["z5"] and (s[c][8] or 0) >= P["avgvol"]:
            hits.append([c, num(C[c].iloc[-1]), num(ch[c]), num(bias[c], 1), num(z5), num(zp[10].get(c)), num(zp[20].get(c)), num(zp[60].get(c)),
                         "、".join(g[1] for g in mine)])
    bt = None
    try:
        g = pd.read_csv("data/backtest/lag_web_bt.csv", encoding="utf-8-sig")
        bt = [{k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in r.items()} for r in g.to_dict("records")]
    except Exception:
        pass
    out = {"date": last, "params": P, "s": s, "today": {"groups": top, "hits": hits}, "bt": bt}
    json.dump(out, open("data/lag_web.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(f"已寫入 data/lag_web.json：{last}，{len(s)} 檔；族群 {[g[1] for g in top]}；成立 {len(hits)} 檔", flush=True)


if __name__ == "__main__":
    main()
