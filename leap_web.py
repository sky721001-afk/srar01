"""網頁「乖離反彈」（訊號名：或躍在淵）用的資料：data/leap_web.json。
不連網，只讀 data/ 裡已經有的檔案。每天收盤後跟著 daily.yml 跑。

訊號（使用者自己的權證短線招）：
  收盤低於 20MA 15% 以上（20日乖離 <= -15%），而且當天量 >= 前 20 日均量 2 倍（不含當天），前 20 日均量 >= 200 張。
大盤恐慌度：當天（前 20 日均量 >= 200 張的股票裡）收盤低於自己 20MA 10% 以上的比例。
  恐慌度 >= 50% 的訊號 = 強；其他 = 弱（回測：恐慌日 5 天勝率約 9 成，平常日子約一半）。
排除：近 21 個交易日內有單日漲跌超過 10.5% 的股票（除權息、減資、分割等未還原跳空會讓乖離失真）。

輸出（數字都是一般數字，6.1 = 6.1%）：
  date    最新價量日
  params  門檻
  panic   近 250 個交易日 [日期, 恐慌度, 訊號數]
  hist    歷史訊號（2023/11 起）[日期, 代號, 收盤, 乖離, 量倍, 成交量張, 恐慌度, 1日, 3日, 5日, 10日]（收盤買、N 天後收盤賣）
  names   代號 -> [名稱, 市場, 主產業]
  summary 本頁歷史訊號的統計（恐慌日／平常／全部 × 1/3/5/10 天）
  long    長期回測（data/backtest/bias_vol_panic_episodes.csv、bias_vol_by_year.csv，有就放）
  live    盤中用，代號 -> [昨收, 近19日收盤合計, 近20日均量(張)]：下一個交易日盤中
          20MA = (近19日收盤合計 + 現價) / 20，現價 <= 0.0425*S19/0.9575 就是乖離 <= -15%
"""
import glob
import json
import math
import os
import re

import numpy as np
import pandas as pd

OUT = "data/leap_web.json"
TH, VM, MINV, PANIC, PANIC_TH = -0.15, 2.0, 200, 50, -0.10
HS = [1, 3, 5, 10]
START = "2023/11/01"


def clean(v, nd=2):
    if v is None:
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, nd)
    return v


def load():
    fs = []
    if os.path.exists("data/hist/price_2023.csv.gz"):
        fs.append("data/hist/price_2023.csv.gz")
    fs += sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    df = pd.concat([pd.read_csv(f, dtype={"代號": str}, usecols=["日期", "市場", "代號", "收", "成交股數"], encoding="utf-8-sig")
                    for f in fs], ignore_index=True)
    df.columns = ["date", "mkt", "code", "c", "v"]
    df = df[df.code.str.fullmatch(r"[1-9]\d{3}") & ~df.code.str.startswith("91")]
    df["c"] = pd.to_numeric(df.c, errors="coerce")
    df["v"] = pd.to_numeric(df.v, errors="coerce") / 1000
    df = df.dropna(subset=["c"]).query("c > 0")
    df = df[df.date >= "2023/09/01"]
    return df.drop_duplicates(["code", "date"], keep="last").sort_values(["code", "date"]).reset_index(drop=True)


def main():
    df = load()
    # 最新幾天如果還沒抓完整（筆數太少）先不用
    cnt = df.groupby("date").size()
    full = cnt[cnt >= cnt.tail(30).median() * 0.9].index
    df = df[df.date <= full.max()]
    last = df.date.max()

    g = df.groupby("code", sort=False)
    df["ma20"] = g.c.transform(lambda s: s.rolling(20).mean())
    df["s19"] = g.c.transform(lambda s: s.rolling(19).sum())
    df["vavg"] = g.v.transform(lambda s: s.shift(1).rolling(20).mean())
    df["v20"] = g.v.transform(lambda s: s.rolling(20).mean())
    df["bias"] = df.c / df.ma20 - 1
    df["vr"] = df.v / df.vavg
    jump = (g.c.pct_change().abs() > 0.105).astype(int)
    df["jb"] = jump.groupby(df.code).transform(lambda s: s.rolling(21, min_periods=1).max()) > 0
    df["jf"] = jump.groupby(df.code).transform(lambda s: s[::-1].rolling(10, min_periods=1).max()[::-1].shift(-1)) > 0
    for h in HS:
        df[f"r{h}"] = g.c.shift(-h) / df.c - 1
    # 被除權息、減資跳空影響的那幾天報酬不算
    for h in HS:
        df.loc[df.jf, f"r{h}"] = np.nan

    liq = df[(df.vavg >= MINV) & df.ma20.notna()]
    panic = liq.groupby("date").bias.apply(lambda b: (b <= PANIC_TH).mean() * 100)
    df["panic"] = df.date.map(panic)

    sig = df[(df.bias <= TH) & (df.vr >= VM) & (df.vavg >= MINV) & ~df.jb & (df.date >= START)].copy()
    nsig = sig.groupby("date").size()

    names = {}
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    mk = df.drop_duplicates("code", keep="last").set_index("code").mkt
    for c in set(sig.code) | set(df[df.date == last].code):
        names[c] = [clean(n.at[c, "名稱"]) if c in n.index else c, clean(mk.get(c)),
                    clean(n.at[c, "主產業"]) if c in n.index and "主產業" in n.columns else None]

    hist = [[d, c, clean(px), clean(b * 100, 1), clean(vr, 2), clean(v, 0), clean(p, 1)] + [clean(r * 100 if pd.notna(r) else None, 2) for r in rs]
            for d, c, px, b, vr, v, p, *rs in sig[["date", "code", "c", "bias", "vr", "v", "panic"] + [f"r{h}" for h in HS]].itertuples(index=False)]
    hist.sort(key=lambda r: (r[0], r[3]), reverse=False)

    def stat(x, k):
        r = x[k].dropna() * 100
        if not len(r):
            return None
        return {"n": int(len(r)), "avg": clean(r.mean()), "med": clean(r.median()), "win": clean((r > 0).mean() * 100, 1),
                "p10": clean(r.quantile(0.1)), "min": clean(r.min()), "days": int(x.loc[r.index, "date"].nunique())}

    summary = {}
    for lab, x in (("panic", sig[sig.panic >= PANIC]), ("calm", sig[sig.panic < PANIC]), ("all", sig)):
        summary[lab] = {str(h): stat(x, f"r{h}") for h in HS}
    ep = []
    sp = sig[sig.panic >= PANIC].copy()
    sp["mon"] = sp.date.str[:7]
    for mon, x in sp.groupby("mon"):
        ep.append({"mon": mon, "days": int(x.date.nunique()), "n": int(len(x)), "peak": clean(x.panic.max(), 1),
                   **{f"r{h}": stat(x, f"r{h}") for h in (1, 5)}})
    summary["episodes"] = ep

    long = {}
    for key, f in (("episodes", "data/backtest/bias_vol_panic_episodes.csv"), ("years", "data/backtest/bias_vol_by_year.csv")):
        if os.path.exists(f):
            t = pd.read_csv(f, encoding="utf-8-sig")
            long[key] = {"cols": list(t.columns), "rows": [[clean(v) for v in r] for r in t.itertuples(index=False)]}

    # 盤中門檻：最新一天收盤後算好，給下一個交易日用
    L = df[(df.date == last) & (df.v20 >= MINV) & df.s19.notna() & ~df.jb]
    live = {c: [clean(px), clean(s19, 3), clean(v20, 0)] for c, px, s19, v20 in L[["code", "c", "s19", "v20"]].itertuples(index=False)}
    for c in live:
        if c not in names:
            names[c] = [clean(n.at[c, "名稱"]) if c in n.index else c, clean(mk.get(c)),
                        clean(n.at[c, "主產業"]) if c in n.index and "主產業" in n.columns else None]

    pan = [[d, clean(p, 1), int(nsig.get(d, 0))] for d, p in panic.tail(250).items()]
    out = {"date": last, "params": {"bias": TH * 100, "vr": VM, "minv": MINV, "panic": PANIC, "panic_bias": PANIC_TH * 100},
           "panic": pan, "hist_cols": ["date", "code", "px", "bias", "vr", "vol", "panic"] + [f"r{h}" for h in HS],
           "hist": hist, "names": names, "summary": summary, "long": long, "live": live}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"已寫入 {OUT}：{last}，恐慌度 {panic.iloc[-1]:.1f}%，今天訊號 {int(nsig.get(last, 0))} 檔，歷史訊號 {len(hist)} 筆，盤中門檻 {len(live)} 檔", flush=True)


if __name__ == "__main__":
    main()
