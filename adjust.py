"""還原除權息、減資（讀 data/k/corpact.csv，corpact.py 每晚抓官方參考價）。

adj_k(df)：日K（代號、日期、收、張…）—— 除權息日／減資恢復日以前的價格乘「參考價÷前收」，
           權、權息、減資以前的張數乘「前收÷參考價」（換算成現在的股數）。
adj_lots(df, col)：分點買賣超張數，同上換算股數（給庫存、賣一半判斷用）。
沒有 corpact.csv 時什麼都不做。
"""
import os
import numpy as np
import pandas as pd

P = "data/k/corpact.csv"
PAR = "data/k/parchg.csv"   # 變更面額（國巨*、智通* 這種分割）
USE_PAR = os.environ.get("ADJ_PAR", "1") == "1"   # 12/23 使用者「現在換」：預設一起還原；ADJ_PAR=0 可關掉


def _read():
    e = pd.read_csv(P, dtype={"代號": str}, encoding="utf-8-sig")
    if USE_PAR and os.path.exists(PAR):
        e = pd.concat([e, pd.read_csv(PAR, dtype={"代號": str}, encoding="utf-8-sig")], ignore_index=True)
    return e


def _events(cash=True):
    if not os.path.exists(P):
        return None
    e = _read()
    e = e[(e["前收"] > 0) & (e["參考價"] > 0)].copy()
    if not cash:  # 只還原減資、配股（權、權息），純現金配息（息）不還原
        e = e[e["類型"].astype(str).str.contains("權|減資|面額")]
    e["fp"] = e["參考價"] / e["前收"]
    share = e["類型"].astype(str).str.contains("權|減資|面額")
    e["fs"] = np.where(share, e["前收"] / e["參考價"], 1.0)
    e["d"] = e["日期"].str.replace("/", "").astype(int)
    # 同一天多筆（少見）就相乘；每檔由後往前累乘＝這天「以前」要乘的總因子
    e = e.groupby(["代號", "d"], as_index=False)[["fp", "fs"]].prod().sort_values(["代號", "d"])
    e["cp"] = e.iloc[::-1].groupby("代號")["fp"].cumprod()
    e["cs"] = e.iloc[::-1].groupby("代號")["fs"].cumprod()
    return e


_E = None
_EC = {}


def factors(codes, dates, cash=True):
    """每列（代號, 日期 yyyy/mm/dd）要乘的價格因子、股數因子：這天之後所有事件的乘積。"""
    global _E
    if not cash:
        if False not in _EC:
            _EC[False] = _events(False)
        E = _EC[False]
    else:
        if _E is None:
            _E = _events()
        E = _E
    n = len(codes)
    if E is None or not len(E):
        return np.ones(n), np.ones(n)
    q = pd.DataFrame({"代號": np.asarray(codes), "d": pd.Series(dates).str.replace("/", "").astype(int).values, "i": np.arange(n)})
    q = q.sort_values("d")
    ev = E[["代號", "d", "cp", "cs"]].rename(columns={"d": "de"}).sort_values("de")
    # 找這天之後（不含當天）第一個事件，它的累乘值就是答案
    q["d1"] = q["d"] + 1
    r = pd.merge_asof(q.sort_values("d1"), ev, left_on="d1", right_on="de", by="代號", direction="forward")
    r = r.sort_values("i")
    return r["cp"].fillna(1.0).values, r["cs"].fillna(1.0).values


def adj_k(df, price_cols=("開", "高", "低", "收"), lot_cols=("張",), cash=True):
    fp, fs = factors(df["代號"].values, df["日期"].values, cash)
    for c in price_cols:
        if c in df:
            df[c] = df[c] * fp
    for c in lot_cols:
        if c in df:
            df[c] = df[c] * fs
    return df


def adj_lots(df, cols=("淨",)):
    _, fs = factors(df["代號"].values, df["日期"].values)
    for c in cols:
        if c in df:
            df[c] = df[c] * fs
    return df


def affected(start=None):
    """減資、權（配股）事件清單，給報告用。"""
    if not os.path.exists(P):
        return pd.DataFrame()
    e = _read()
    if start:
        e = e[e["日期"] >= start]
    return e
