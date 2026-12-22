"""或躍在淵：2004 年起的長期回測和多空循環表 → data/backtest/leap_cycle.json（12/22 起跟著 daily.yml 每天跑，約 1 分鐘）。
口徑和 leap_web.py 一樣（未還原日價，近 21 天有單日漲跌超過 10.5% 的排除，報酬遇到跳空不算）。
創 100 日新低改看占比：分母＝當天有滿 100 個交易日資料、近 10 天有成交的一般上市櫃股票（和算新低同一批）。
創 100 日新高占比同一個分母。上市 2004 起、上櫃 2007 起（2007 以前分母只有上市）。
大盤：加權指數只有 2023/12 起（data/index_k.csv），更早用全市場等權指數（每天所有股票平均漲跌，跳空排除）代替。
輸出：
  thr     各門檻（只看恐慌度、300 家、占比 10/15/20/25%）強訊號 5 天成績
  summary 占比門檻 NLP 的強訊號／其他／全部 × 1/3/5/10 天，tiers（深、量），episodes（每月）
  cycles  每次大跌：高點、低點、跌幅（等權／加權）、底部前後新低占比和恐慌度最高、之後 20/60 日、前一段多頭的新高占比最高
  series  每週一筆 [日期, 恐慌度, 新低占比, 新高占比, 等權指數]
"""
import glob, json, math, os, re
import numpy as np
import pandas as pd

OUT = "data/backtest/leap_cycle.json"
OUT_B = "data/backtest/leap_breadth.json"   # 全景圖：每天 [日期, 100日新高%, 100日新低%, 1年新高%, 1年新低%, 恐慌度, 等權指數, 加權, 強訊號檔數, 普通股成交金額億]
NLP = 15
CYCLES = [("2008", "2008/01/01", "2008/12/31"), ("2011", "2011/07/01", "2011/12/31"), ("2015", "2015/06/01", "2015/09/30"),
          ("2018", "2018/10/01", "2018/12/31"), ("2020", "2020/02/01", "2020/04/30"), ("2021/5", "2021/05/01", "2021/05/31"),
          ("2022", "2022/06/01", "2022/12/31"), ("2024/8", "2024/07/20", "2024/09/30"), ("2025/4", "2025/03/01", "2025/05/31"),
          ("2026", "2026/07/01", "2099/12/31")]


def clean(v, nd=2):
    if v is None:
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        return None if math.isnan(v) or math.isinf(v) else round(v, nd)
    return v


def main():
    fs = sorted(glob.glob("data/hist/price_*.csv.gz")) + sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    df = pd.concat([pd.read_csv(f, dtype={"代號": str}, usecols=["日期", "市場", "代號", "收", "成交股數"], encoding="utf-8-sig") for f in fs], ignore_index=True)
    df.columns = ["date", "mkt", "code", "c", "v"]
    df = df[df.code.str.fullmatch(r"[1-9]\d{3}") & ~df.code.str.startswith("91")]
    df["c"] = pd.to_numeric(df.c, errors="coerce")
    df["v"] = pd.to_numeric(df.v, errors="coerce") / 1000
    df = df.dropna(subset=["c"]).query("c > 0").drop_duplicates(["code", "date"], keep="last").sort_values(["code", "date"]).reset_index(drop=True)
    cnt = df.groupby("date").size()
    df = df[df.date <= cnt[cnt >= cnt.tail(30).median() * 0.9].index.max()]
    g = df.groupby("code", sort=False)
    roll = lambda s, n, f, mp=None: getattr(s.groupby(df.code).rolling(n, min_periods=mp), f)().reset_index(level=0, drop=True)
    df["ma20"] = roll(df.c, 20, "mean")
    df["vavg"] = roll(g.v.shift(1), 20, "mean")
    df["bias"] = df.c / df.ma20 - 1
    df["vr"] = df.v / df.vavg
    df["ret"] = g.c.pct_change()
    jump = (df.ret.abs() > 0.105).astype(int)
    df["jb"] = roll(jump, 21, "max", 1) > 0
    fw = jump[::-1].groupby(df.code[::-1]).rolling(10, min_periods=1).max().reset_index(level=0, drop=True)[::-1]
    df["jf"] = fw.groupby(df.code).shift(-1) > 0
    for h in (1, 3, 5, 10):
        df[f"r{h}"] = g.c.shift(-h) / df.c - 1
        df.loc[df.jf, f"r{h}"] = np.nan
    liq = df[(df.vavg >= 200) & df.ma20.notna()]
    panic = liq.groupby("date").bias.apply(lambda b: (b <= -0.10).mean() * 100)
    raw = df.pivot(index="date", columns="code", values="c").sort_index()
    T = raw.ffill()
    pmin, pmax = T.shift(1).rolling(100, min_periods=100).min(), T.shift(1).rolling(100, min_periods=100).max()
    ok = raw.notna() & pmin.notna()
    alive = raw.notna().rolling(10, min_periods=1).max() > 0
    mk = pd.DataFrame({"panic": panic, "nl": ((T <= pmin) & ok).sum(axis=1), "nh": ((T >= pmax) & ok).sum(axis=1),
                       "den": (pmin.notna() & alive).sum(axis=1)})
    mk = mk[mk.den > 0].copy()
    mk["nlp"], mk["nhp"] = mk.nl / mk.den * 100, mk.nh / mk.den * 100
    ymin, ymax = T.shift(1).rolling(240, min_periods=240).min(), T.shift(1).rolling(240, min_periods=240).max()
    yok = raw.notna() & ymin.notna()
    yden = (ymin.notna() & alive).sum(axis=1).reindex(mk.index)
    mk["ylp"] = ((T <= ymin) & yok).sum(axis=1).reindex(mk.index) / yden.replace(0, np.nan) * 100
    mk["yhp"] = ((T >= ymax) & yok).sum(axis=1).reindex(mk.index) / yden.replace(0, np.nan) * 100
    r = df[~(df.ret.abs() > 0.105)].groupby("date").ret.mean().reindex(mk.index).fillna(0)
    mk["ew"] = (1 + r).cumprod() * 100
    mk["amt"] = (df.c * df.v * 1000).groupby(df.date).sum().reindex(mk.index) / 1e8   # 普通股成交金額（億，收盤價×股數估）
    D = list(mk.index)
    ix = {d: i for i, d in enumerate(D)}

    sig = df[(df.bias <= -0.15) & (df.vr >= 2) & (df.vavg >= 200) & ~df.jb & df.date.isin(mk.index)].copy()
    sig = sig.join(mk[["nl", "nlp"]], on="date")
    sig["panic"] = sig.date.map(panic)

    def waves(dates):
        w = []
        for d in sorted(set(dates)):
            if w and ix[d] - ix[w[-1][-1]] <= 20:
                w[-1].append(d)
            else:
                w.append([d])
        return w

    def stat(x, k="r5"):
        s = x[k].dropna() * 100
        if not len(s):
            return None
        return {"n": int(len(s)), "avg": clean(s.mean()), "med": clean(s.median()), "win": clean((s > 0).mean() * 100, 1),
                "p10": clean(s.quantile(0.1)), "min": clean(s.min()), "days": int(x.loc[s.index, "date"].nunique())}

    P = sig.panic >= 50
    thr = []
    for lab, key, m in [("只看恐慌度", "panic", P), ("創低 300 家（現在）", "n300", P & (sig.nl >= 300))] + \
                       [(f"新低占比 {t}%", f"p{t}", P & (sig.nlp >= t)) for t in (10, 15, 20, 25)]:
        s = stat(sig[m])
        thr.append({"lab": lab, "key": key, "waves": len(waves(sig[m].date)), **s,
                    "r1": (stat(sig[m], "r1") or {}).get("avg"), "r10": (stat(sig[m], "r10") or {}).get("avg")})
    strong = P & (sig.nlp >= NLP)
    summary = {}
    for lab, x in (("panic", sig[strong]), ("calm", sig[~strong]), ("old", sig[P]), ("all", sig)):
        summary[lab] = {str(h): stat(x, f"r{h}") for h in (1, 3, 5, 10)}
    deep, v35 = sig.bias <= -0.25, (sig.vr >= 3) & (sig.vr < 5)
    summary["tiers"] = {k: stat(sig[strong & m]) for k, m in (("deep", deep), ("vol", v35), ("both", deep & v35), ("none", ~deep & ~v35))}
    sp = sig[strong].copy()
    sp["mon"] = sp.date.str[:7]
    summary["episodes"] = [{"mon": mon, "days": int(x.date.nunique()), "n": int(len(x)), "peak": clean(x.panic.max(), 1), "nl": clean(x.nl.max(), 0),
                            "nlp": clean(x.nlp.max(), 1), "r1": stat(x, "r1"), "r5": stat(x, "r5")} for mon, x in sp.groupby("mon")]

    tw = pd.read_csv("data/index_k.csv", encoding="utf-8-sig")
    tw = tw[tw["代號"] == "加權"].set_index("日期")["收"]
    twl = list(tw.index)
    ew = mk.ew
    cycles, prev = [], None
    for lab, a, b in CYCLES:
        w = ew[(ew.index >= a) & (ew.index <= b)]
        if not len(w):
            continue
        tr = w.idxmin()
        lo_i = ix[prev] if prev else max(0, ix[tr] - 250)
        pk = ew.iloc[lo_i:ix[tr] + 1].idxmax()
        span = mk.iloc[ix[pk]:min(len(D), ix[tr] + 6)]
        up = mk.iloc[max(lo_i, ix[pk] - 60):ix[pk] + 1]
        aft = lambda n: clean((ew.iloc[ix[tr] + n] / ew[tr] - 1) * 100, 1) if ix[tr] + n < len(D) else None
        twa = lambda n: clean((tw.iloc[twl.index(tr) + n] / tw[tr] - 1) * 100, 1) if tr in tw.index and twl.index(tr) + n < len(tw) else None
        st = sig[strong & (sig.date >= pk) & (sig.date <= span.index[-1])]
        cycles.append({"lab": lab, "peak": pk, "trough": tr, "days": ix[tr] - ix[pk], "ew": clean((ew[tr] / ew[pk] - 1) * 100, 1),
                       "tw": clean((tw[tr] / tw.loc[pk:tr].max() - 1) * 100, 1) if pk in tw.index and tr in tw.index else None,
                       "nlp": clean(span.nlp.max(), 1), "nlpd": span.nlp.idxmax(), "nl": int(span.nl.max()), "panic": clean(span.panic.max(), 1),
                       "panicd": span.panic.idxmax(), "ew20": aft(20), "ew60": aft(60), "tw20": twa(20), "tw60": twa(60),
                       "nhp": clean(up.nhp.max(), 1), "nhpd": up.nhp.idxmax(), "nh": int(up.nh.max()),
                       "sdays": int(st.date.nunique()), "s5": stat(st)})
        prev = tr
    ns = sig[strong].groupby("date").size()
    br = [[d, clean(a, 2), clean(b, 2), clean(c, 2), clean(e, 2), clean(p, 1), clean(w, 2), clean(tw.get(d), 2), int(ns.get(d, 0)), clean(m, 0)]
          for d, a, b, c, e, p, w, m in mk[["nhp", "nlp", "yhp", "ylp", "panic", "ew", "amt"]].itertuples()]
    with open(OUT_B, "w", encoding="utf-8") as fh:
        json.dump({"date": D[-1], "cols": ["date", "nh100", "nl100", "nh1y", "nl1y", "panic", "ew", "twii", "strong", "amt"], "rows": br,
                   "cycles": [[c["lab"], c["peak"], c["trough"]] for c in cycles]}, fh, ensure_ascii=False, separators=(",", ":"))
    wk = mk.iloc[::5]
    series = [[d, clean(p, 1), clean(a, 1), clean(b, 1), clean(e, 1)] for d, p, a, b, e in wk[["panic", "nlp", "nhp", "ew"]].itertuples()]
    out = {"date": D[-1], "from": sig.date.min(), "nlp": NLP, "den": int(mk.den.iloc[-1]), "thr": thr, "summary": summary, "cycles": cycles, "series": series}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"寫入 {OUT}：{D[0]}～{D[-1]}，分母 {out['den']} 檔", flush=True)
    for t in thr:
        print(t["lab"], t["n"], t["days"], t["waves"], t["win"], t["avg"], t["min"])


if __name__ == "__main__":
    main()
