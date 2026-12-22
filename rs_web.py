"""網頁「相對強勢」用的資料：data/rs_web.json。
不連網，只讀 data/ 裡已經有的檔案（price_YYYY.csv、index.csv、netbuy_summary.csv、industry_long.csv 等）。

相對強度（和 summarize.py 的「N日強於大盤」、Excel「相對強度」分頁同一套算法）：
  N日強於大盤 = 個股近 N 日漲幅 − 所屬大盤同期漲幅（上市股對加權指數、上櫃股對櫃買指數）
  個股近 N 日漲幅 = 最新收盤 ÷ N 個交易日前收盤 − 1；N 個交易日前還沒上市的新股留空白。沒成交的日子沿用前一個收盤。
  N = 3、10、20、60。只算 netbuy_summary.csv 裡的股票（一般上市櫃個股）。

為了之後盤中版可以直接接即時報價，檔案裡每檔股票放的是「N 個交易日前的收盤（基準價）」，
網頁用 (現價 ÷ 基準價 − 1) − (大盤現值 ÷ 大盤基準 − 1) 自己算；盤後就拿收盤價算，盤中換成即時價，不用改版面。

輸出：
  date     最新價量日
  win      [3, 10, 20, 60]
  index    {"上市": {"name": "加權", "now": 今天收, "prev": 昨收, "base": [各週期基準]}, "上櫃": {...}}
  rows     一檔一列：c 代號、n 名稱、m 上市/上櫃、ind 主產業、tag 標籤產業、heat 熱度排名、
           px 收盤、pc 昨收、vol 成交量(張)、a5 5日均量(張)、b [3/10/20/60 日前收盤]、
           bn 盤中用的基準價（下一個交易日往回數 3/10/20/60 天的收盤），大盤也有 basen
           rl 近 RL_DAYS 天的強弱線（個股 ÷ 大盤，第一天 = 100）
數字全是一般數字（6.1 代表 6.1%）。
"""
import glob, json, math, os, re
import numpy as np
import pandas as pd

OUT = "data/rs_web.json"
WINDOWS = [3, 10, 20, 60]
RL_DAYS = 40          # 每檔附的強弱線天數（表格裡的小線圖）
PRICE_COVER = 0.9


def clean(v, nd=2):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        if math.isinf(v):
            return None
        return round(v, nd)
    return v


def load_price():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    parts = [pd.read_csv(p, dtype={"代號": str}, usecols=["日期", "市場", "代號", "收", "成交股數"], encoding="utf-8-sig") for p in paths]
    df = pd.concat(parts, ignore_index=True).drop_duplicates(["日期", "代號"], keep="last").reset_index(drop=True)
    import adjust  # 還原減資、配股（現金配息不還原；成交量不動）
    return adjust.adj_k(df, price_cols=("收",), lot_cols=(), cash=False)


def main():
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    px = load_price()

    # 交易日：和 summarize.py 一樣，最新幾天如果還沒抓完整先不用
    counts = px.groupby(["日期", "市場"]).size().unstack(fill_value=0).sort_index()
    cal = list(counts.index)
    ref = counts.tail(30).max()
    while cal and (counts.loc[cal[-1]] < ref * PRICE_COVER).any():
        print(f"注意：價量 {cal[-1]} 還沒抓完整，改用更早一天", flush=True)
        cal.pop()
    last = cal[-1]
    px = px[px["日期"].isin(cal)]
    first = px.groupby("代號")["日期"].min()
    mkt = px.groupby("代號")["市場"].last()
    px = px[px["代號"].isin(n.index)]
    close = px.pivot(index="代號", columns="日期", values="收").reindex(columns=cal)
    vol = px.pivot(index="代號", columns="日期", values="成交股數").reindex(columns=cal)
    filled = close.ffill(axis=1)

    idx = pd.read_csv("data/index.csv", encoding="utf-8-sig").drop_duplicates("日期", keep="last").set_index("日期")
    icol = {"上市": ("加權", "加權指數"), "上櫃": ("櫃買", "櫃買指數")}

    def ival(day, col):
        try:
            v = float(idx.loc[day, col])
            return v if v > 0 else None
        except (KeyError, ValueError, TypeError):
            return None

    index = {}
    for m, (name, col) in icol.items():
        index[m] = {"name": name, "now": ival(last, col), "prev": ival(cal[-2], col) if len(cal) >= 2 else None,
                    "base": [ival(cal[-1 - w], col) if len(cal) > w else None for w in WINDOWS],
                    # 盤中用：今天還沒收盤，往回數 N 天的基準要少退一天（今天算第 0 天）
                    "basen": [ival(cal[-w], col) if len(cal) >= w else None for w in WINDOWS]}

    # 強弱線：個股收盤 ÷ 所屬大盤，最近 RL_DAYS 天，第一天 = 100
    rl_days = cal[-RL_DAYS:]
    ix_line = {m: pd.Series({d: ival(d, icol[m][1]) for d in rl_days}, dtype=float) for m in icol}

    # 產業標籤 + 熱度（和創新高清單、CB專區同一套）
    tag = {}
    heat_date = None
    try:
        import heat
        _, tag, heat_date = heat.build()
    except Exception as e:
        print(f"產業熱度沒算：{type(e).__name__}: {e}", flush=True)

    a5 = pd.to_numeric(n.get("5日均量"), errors="coerce")
    vol_lots = np.floor(vol[last].fillna(0) / 1000 + 1e-9)
    prev_day = cal[-2] if len(cal) >= 2 else None

    rows = []
    for c in close.index:
        if pd.isna(filled.at[c, last]):
            continue
        m = mkt.get(c)
        fd = first.get(c)
        b = [clean(filled.at[c, cal[-1 - w]]) if len(cal) > w and fd is not None and fd <= cal[-1 - w] else None for w in WINDOWS]
        bn = [clean(filled.at[c, cal[-w]]) if len(cal) >= w and fd is not None and fd <= cal[-w] else None for w in WINDOWS]
        rl = None
        if m in ix_line:
            s = (filled.loc[c, rl_days] / ix_line[m]).dropna()
            s = s[[d for d in s.index if fd is not None and d >= fd]]
            if len(s) >= 5:
                rl = [clean(v / s.iloc[0] * 100, 1) for v in s]
        t = tag.get(c, (None, None))
        rows.append({
            "c": c, "n": clean(n.at[c, "名稱"]), "m": m,
            "ind": clean(n.at[c, "主產業"]) if "主產業" in n else None, "tag": t[0], "heat": clean(t[1]),
            "px": clean(filled.at[c, last]), "pc": clean(filled.at[c, prev_day]) if prev_day else None,
            "vol": clean(vol_lots.get(c)), "a5": clean(a5.get(c)),
            "b": b, "bn": bn, "rl": rl,
        })

    out = {"date": last, "heat_date": heat_date, "win": WINDOWS, "rl_days": RL_DAYS,
           "index": index, "rows": rows}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"已寫入 {OUT}：價量日 {last}；{len(rows)} 檔；檔案 {os.path.getsize(OUT) / 1024:.0f} KB", flush=True)
    for m, v in index.items():
        rets = [round((v['now'] / x - 1) * 100, 2) if v['now'] and x else None for x in v["base"]]
        print(f"  {v['name']}：{dict(zip(WINDOWS, rets))}", flush=True)

    # 核對：和 netbuy_summary 的「N日強於大盤」比（網頁的算法在這裡用 Python 重算一次）
    for i, w in enumerate(WINDOWS):
        col = f"{w}日強於大盤"
        if col not in n:
            continue
        diff, cnt = [], 0
        for r in rows:
            ib = index.get(r["m"], {})
            if not (r["b"][i] and ib.get("now") and ib["base"][i]):
                continue
            mine = (r["px"] / r["b"][i] - 1) - (ib["now"] / ib["base"][i] - 1)
            theirs = pd.to_numeric(n.at[r["c"], col], errors="coerce")
            if pd.notna(theirs):
                cnt += 1
                diff.append(abs(mine - theirs))
        bad = sum(d > 0.0002 for d in diff)
        print(f"核對 {col}：比了 {cnt} 檔，差超過 0.02 個百分點的 {bad} 檔", flush=True)


if __name__ == "__main__":
    main()
