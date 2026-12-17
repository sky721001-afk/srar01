"""回測：20MA 負乖離過大 + 爆量 → 反彈？

訊號（signal day t）：
  乖離 = 收盤 / 20MA(含當日) - 1 <= -門檻
  爆量 = 當日成交量 >= 倍數 × 前 20 日均量（不含當日）
排除：前 20 日均量 < 200 張；視窗內有單日漲跌 > 10.5%（除權息/減資/分割等未還原跳空）。
報酬：
  收盤進場 = C[t+h] / C[t] - 1
  隔日開盤進場 = C[t+h] / O[t+1] - 1（h=1 即隔天開盤買、收盤賣）
只用 repo 內 data/hist/price_*.csv.gz（證交所 2004 起、櫃買 2007 起）和 data/price_2023..2026.csv（未還原日價）。
輸出：data/backtest/bias_vol_*.csv
"""
import os
import sys
import numpy as np
import pandas as pd

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUT = os.path.join(D, "backtest")
HS = [1, 3, 5, 10]
COST = 0.00585  # 手續費 0.1425%×2 + 證交稅 0.3%


def load():
    import glob
    fs = sorted(glob.glob(os.path.join(D, "hist", "price_*.csv.gz"))) + [
        os.path.join(D, f"price_{y}.csv") for y in (2023, 2024, 2025, 2026)]
    df = pd.concat([pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig") for f in fs])
    df.columns = ["date", "mkt", "code", "o", "h", "l", "c", "v"]
    df = df[df.code.str.fullmatch(r"[1-9]\d{3}") & ~df.code.str.startswith("91")]
    df["date"] = pd.to_datetime(df.date)
    for k in "ohlcv":
        df[k] = pd.to_numeric(df[k], errors="coerce")
    df = df.dropna(subset=["c"]).query("c > 0")
    df = df.drop_duplicates(["code", "date"], keep="last").sort_values(["code", "date"])
    return df.reset_index(drop=True)


def features(df):
    g = df.groupby("code", sort=False)
    df["ma20"] = g.c.transform(lambda s: s.rolling(20).mean())
    df["vavg"] = g.v.transform(lambda s: s.shift(1).rolling(20).mean())
    df["bias"] = df.c / df.ma20 - 1
    df["vr"] = df.v / df.vavg
    ret = g.c.pct_change()
    df["jump"] = (ret.abs() > 0.105).astype(int)
    # 視窗內有異常跳空：前 21 天 + 後 10 天
    back = g.jump.transform(lambda s: s.rolling(21, min_periods=1).max())
    fwd = g.jump.transform(lambda s: s[::-1].rolling(10, min_periods=1).max()[::-1].shift(-1))
    df["bad"] = (back > 0) | (fwd > 0)
    o1 = g.o.shift(-1)
    for h in HS:
        ch = g.c.shift(-h)
        df[f"rc{h}"] = ch / df.c - 1
        df[f"ro{h}"] = ch / o1 - 1
    df["year"] = df.date.dt.year
    return df


def disp_flag(df):
    p = os.path.join(D, "disp_hist.csv")
    dh = pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig")
    dh = dh[dh["代號"].str.fullmatch(r"\d{4}")]
    s = set()
    for _, r in dh.iterrows():
        for d in pd.date_range(r["起"], r["迄"]):
            s.add((r["代號"], d))
    df["disp"] = [(c, d) in s for c, d in zip(df.code, df.date)]
    df["disp_cover"] = df.date >= pd.to_datetime(dh["起"]).min()
    return df


def stats(x, col):
    r = x[col].dropna()
    if len(r) == 0:
        return {}
    return {"n": len(r), "mean%": r.mean() * 100, "median%": r.median() * 100,
            "win%": (r > 0).mean() * 100, "net_win%": (r > COST).mean() * 100,
            "p10%": r.quantile(0.1) * 100, "min%": r.min() * 100,
            "days": x.loc[r.index, "date"].nunique()}


def main():
    os.makedirs(OUT, exist_ok=True)
    df = features(load())
    df = disp_flag(df)
    base = df[(df.vavg >= 200_000) & ~df.bad & df.ma20.notna()].copy()
    # 大盤恐慌度：當天（流動性足夠的股票中）收盤低於自己 20MA 10% 以上的比例
    br = base.groupby("date").bias.apply(lambda b: (b <= -0.10).mean() * 100).rename("breadth")
    base = base.join(br, on="date")
    prow = []
    for bt in (0, 30, 40, 50, 60, 70):
        for th in (0.10, 0.15, 0.20):
            for vm in (1.5, 2.0, 3.0):
                sig = base[(base.bias <= -th) & (base.vr >= vm) & (base.breadth >= bt)]
                for mode in ("c", "o"):
                    for h in HS:
                        prow.append({"恐慌度>=": bt, "乖離": f"-{int(th*100)}%", "量倍": vm,
                                     "進場": "收盤" if mode == "c" else "隔日開盤", "持有天": h,
                                     **stats(sig, f"r{mode}{h}")})
    pd.DataFrame(prow).round(2).to_csv(os.path.join(OUT, "bias_vol_panic_grid.csv"), index=False, encoding="utf-8-sig")
    # 建議規則：-15%、2 倍量、恐慌度 >= 50%，依月份（每次大跌）分開看；也列出原招（無恐慌條件）每年
    rec = base[(base.bias <= -0.15) & (base.vr >= 2.0)].copy()
    rec["月"] = rec.date.dt.strftime("%Y-%m")
    erow = []
    for (mon, panic), x in rec.groupby(["月", rec.breadth >= 50]):
        if not panic:
            continue
        erow.append({"月": mon, "天數": x.date.nunique(), "最大恐慌度": round(x.breadth.max(), 1),
                     **{f"{k}_{h}天": v for h in (1, 3, 5, 10) for k, v in stats(x, f"rc{h}").items() if k in ("n", "mean%", "win%")},
                     **{f"開盤進場_{k}_5天": v for k, v in stats(x, "ro5").items() if k in ("mean%", "win%")}})
    pd.DataFrame(erow).round(2).to_csv(os.path.join(OUT, "bias_vol_panic_episodes.csv"), index=False, encoding="utf-8-sig")
    yrow = []
    for y, x in rec.groupby("year"):
        for lab, xx in (("全部", x), ("恐慌>=50", x[x.breadth >= 50]), ("平常<30", x[x.breadth < 30])):
            yrow.append({"年": y, "條件": lab, **stats(xx, "rc5")})
    pd.DataFrame(yrow).round(2).to_csv(os.path.join(OUT, "bias_vol_by_year.csv"), index=False, encoding="utf-8-sig")
    rows = []
    for th in (0.10, 0.15, 0.20):
        for vm in (1.5, 2.0, 3.0):
            sig = base[(base.bias <= -th) & (base.vr >= vm)]
            for mode in ("c", "o"):
                for h in HS:
                    st = stats(sig, f"r{mode}{h}")
                    rows.append({"乖離": f"-{int(th*100)}%", "量倍": vm, "進場": "收盤" if mode == "c" else "隔日開盤",
                                 "持有天": h, **st})
                    for y in sorted(sig.year.unique()):
                        st = stats(sig[sig.year == y], f"r{mode}{h}")
                        rows.append({"乖離": f"-{int(th*100)}%", "量倍": vm, "進場": "收盤" if mode == "c" else "隔日開盤",
                                     "持有天": h, "年": int(y), **st})
    res = pd.DataFrame(rows)
    res.round(2).to_csv(os.path.join(OUT, "bias_vol_grid.csv"), index=False, encoding="utf-8-sig")

    main_sig = base[(base.bias <= -0.15) & (base.vr >= 2.0)].copy()
    keep = ["date", "mkt", "code", "c", "ma20", "bias", "vr", "v", "breadth", "disp"] + [f"r{m}{h}" for m in "co" for h in HS]
    out = main_sig[keep].copy()
    out["bias"] = (out.bias * 100).round(1)
    out["vr"] = out.vr.round(2)
    out["breadth"] = out.breadth.round(1)
    out["ma20"] = out.ma20.round(2)
    for k in [f"r{m}{h}" for m in "co" for h in HS]:
        out[k] = (out[k] * 100).round(2)
    out.to_csv(os.path.join(OUT, "bias_vol_signals_15_2x.csv"), index=False, encoding="utf-8-sig")
    print("rows", len(df), "base", len(base), "signals -15/2x", len(main_sig))


if __name__ == "__main__":
    main()
