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
    # 主力 5/10/20/60（股本比 %）：直接用金翠榜同一份 zl_web.json（每日流程裡 zl_web.py 先算好）
    ZW = json.load(open("data/zl_web.json", encoding="utf-8"))
    zdate = ZW["days"][-1] if ZW.get("days") else None
    cap = n["發行張數"].astype(float)
    zz = {k: pd.Series({r["c"]: r["r"][i] for r in ZW["rows"] if r.get("r")}) for i, k in enumerate((5, 10, 20, 60))}
    D = {r["c"]: r.get("d") or [] for r in ZW["rows"]}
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
    # 12/22 可調條件：分類一起放進來（網頁和全站通知都用這份，跟回測同一套分類）
    for c in s:
        s[c] += [T[c][1] if c in T and T[c][1] else None, (T[c][2] or []) if c in T else []]
    prev = C.iloc[-2]
    ch = (C.iloc[-1] / prev - 1) * 100
    hi = C.iloc[-1] >= C.iloc[-101:-1].max() - 1e-9
    def tick(x):
        return np.select([x < 10, x < 50, x < 100, x < 500, x < 1000], [0.01, 0.05, 0.1, 0.5, 1.0], 5.0)
    lim = np.floor(prev * 1.1 / tick(prev * 1.1) + 1e-6) * tick(prev * 1.1)
    lu = C.iloc[-1] >= lim - 1e-9   # 今天收盤 = 漲停價（用昨收算，和網頁盤中同一套）
    ma = C.iloc[-20:].mean()
    bias = (C.iloc[-1] / ma - 1) * 100
    # 盤中只看得到昨天以前的主力：主力資料日 = 今天就去掉今天那一天，不然（主力還沒更新）直接用
    if zdate == last:
        zp = {k: pd.Series({c: sum(y or 0 for y in v[-k - 1:-1]) / cap.get(c) * 100 for c, v in D.items() if len(v) > min(k, len(v) - 1) > 0 and cap.get(c, 0) > 0}) for k in (5, 10, 20, 60)}  # 60 日資料只有 60 天時用前 59 天
    else:
        zp = zz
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
        if c not in T or lu.get(c, False):  # 12/21 使用者：拿掉「沒創新高」（乖離≤0 本來就排掉創高股，回測不變）
            continue
        mine = [g for g in top if (g[0] == "產業" and T[c][1] == g[1]) or (g[0] == "題材" and g[1] in (T[c][2] or []))]
        if not mine or pd.isna(bias.get(c)):
            continue
        z5 = zp[5].get(c)
        if bias[c] <= P["bias"] and z5 is not None and z5 >= P["z5"] and (s[c][8] or 0) >= P["avgvol"]:
            hits.append([c, num(C[c].iloc[-1]), num(ch[c]), num(bias[c], 1), num(z5), num(zp[10].get(c)), num(zp[20].get(c)), num(zp[60].get(c)),
                         "、".join(g[1] for g in mine)])
    # 12/22 可調條件：收盤版每檔的值（網頁依使用者條件自己算族群和名單）
    x = {}
    for c in s:
        if pd.isna(ch.get(c)):
            continue
        x[c] = [num(C[c].iloc[-1]), num(ch[c]), num(bias.get(c), 2), int(bool(hi.get(c, False))), int(bool(lu.get(c, False))),
                *[num(zp[k].get(c)) for k in (5, 10, 20, 60)]]
    bt = None
    try:
        g = pd.read_csv("data/backtest/lag_web_bt.csv", encoding="utf-8-sig")
        bt = [{k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in r.items()} for r in g.to_dict("records")]
    except Exception:
        pass
    out = {"date": last, "params": P, "s": s, "cond": {"z": [P["z5"], None, None, None], "bias": P["bias"], "vol": P["avgvol"], "top": P["top"], "nolu": 1},
           "today": {"groups": top, "hits": hits, "x": x}, "bt": bt}
    json.dump(out, open("data/lag_web.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(f"已寫入 data/lag_web.json：{last}，{len(s)} 檔；族群 {[g[1] for g in top]}；成立 {len(hits)} 檔", flush=True)


if __name__ == "__main__":
    main()
