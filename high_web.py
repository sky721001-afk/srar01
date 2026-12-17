"""網頁「盤後創新高清單」用的資料：data/high_web.json。
不連網，只讀 data/ 裡已經有的檔案（price_YYYY.csv、netbuy_summary.csv、index_k.csv、revenue_summary.csv、
insider_YYYY.csv、relations_summary.csv、cb_summary.csv、disposal.csv、industry_heat.csv、fx_usdtwd.csv）。

創新高／新低的算法（和 summarize.py 的「創100日新高」「創1年新高」同一套）：
  創N日新高 = 今天收盤 >= 前 N 個交易日（不含今天）每一天的收盤，打平也算
  創N日新低 = 今天收盤 <= 前 N 個交易日（不含今天）每一天的收盤，打平也算
  N = 100（100日）、240（1年）。今天沒成交的不算；上市不到 N+1 天的不算。沒成交的日子沿用前一個收盤。
  只算 netbuy_summary.csv 裡的股票（富邦主力清單，一般個股，不含 ETF、權證）。

輸出：
  date      最新價量日
  counts    每天 [日期, 100日新高, 100日新低, 1年新高, 1年新低, 當天有成交檔數, 上市成交億, 上櫃成交億, 成交金額÷前20日均量]
            （最近 KEEP_DAYS 天，算得出來的才放；成交金額來自 market_vol.csv，沒有就是 null）
  index     加權、櫃買、台幣（美元兌新台幣，fx_usdtwd.csv）最近 INDEX_DAYS 天 [日期, 開, 高, 低, 收]
  heat      產業熱度（industry_heat.csv 前 15 名）
  lim       今日漲停股 {date, s:[[代號, 名稱, 漲幅, 收盤, 市場, [所屬細產業…]]]}
  rows      今天出現在任一清單的股票，一檔一列；f = 旗標字串（H=100日新高 L=100日新低 Y=1年新高 W=1年新低）
數字全是一般數字（6.1 代表 6.1%）。
"""
import glob, json, math, os, re
import numpy as np
import pandas as pd

OUT = "data/high_web.json"
WINDOWS = {"100": 100, "1y": 240}
KEEP_DAYS = 250
INDEX_DAYS = 260
PRICE_COVER = 0.9


def clean(v):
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
        return round(v, 2)
    return v


def load_price():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    parts = [pd.read_csv(p, dtype={"代號": str}, usecols=["日期", "市場", "代號", "收", "成交股數"], encoding="utf-8-sig") for p in paths]
    return pd.concat(parts, ignore_index=True).drop_duplicates(["日期", "代號"], keep="last")


def main():
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    px = load_price()
    px = px[px["代號"].isin(n.index)]

    # 交易日：最新幾天如果還沒抓完整（例如上櫃還沒公布）先不用，和 summarize.py 一樣
    counts = px.groupby(["日期", "市場"]).size().unstack(fill_value=0).sort_index()
    cal = list(counts.index)
    ref = counts.tail(30).max()
    while cal and (counts.loc[cal[-1]] < ref * PRICE_COVER).any():
        print(f"注意：價量 {cal[-1]} 還沒抓完整，改用更早一天", flush=True)
        cal.pop()
    last = cal[-1]
    px = px[px["日期"].isin(cal)]

    close = px.pivot(index="代號", columns="日期", values="收").reindex(columns=cal)
    vol = px.pivot(index="代號", columns="日期", values="成交股數").reindex(columns=cal)
    filled = close.ffill(axis=1)
    T = filled.T                      # 列 = 日期
    traded = close.T.notna()
    flags = {}
    for key, w in WINDOWS.items():
        prior = T.shift(1)
        pmax = prior.rolling(w, min_periods=w).max()
        pmin = prior.rolling(w, min_periods=w).min()
        flags[f"hi{key}"] = (T >= pmax) & traded & pmax.notna()
        flags[f"lo{key}"] = (T <= pmin) & traded & pmin.notna()

    # 每天家數（只放每個窗口都算得出來的日子；1 年算不出來的日子留 null）
    have100 = T.shift(1).rolling(100, min_periods=100).max().notna().any(axis=1)
    have1y = T.shift(1).rolling(240, min_periods=240).max().notna().any(axis=1)
    # 大盤成交金額（上市、上櫃，億元）和「今天 ÷ 前 20 日平均」的倍數，網頁用來標爆量
    mv = {}
    if os.path.exists("data/market_vol.csv"):
        v = pd.read_csv("data/market_vol.csv", dtype={"日期": str}, encoding="utf-8-sig").drop_duplicates("日期", keep="last").sort_values("日期").set_index("日期")
        tot = v["上市億"].fillna(0) + v["上櫃億"].fillna(0)
        tot = tot[(v["上市億"].notna()) & (v["上櫃億"].notna())]
        ratio = tot / tot.shift(1).rolling(20, min_periods=20).mean()
        for d in tot.index:
            mv[d] = [clean(v.at[d, "上市億"]), clean(v.at[d, "上櫃億"]), clean(ratio.get(d))]
    rows_c = []
    for d in cal[-KEEP_DAYS:]:
        if not have100.get(d, False):
            continue
        y_ok = bool(have1y.get(d, False))
        rows_c.append([d,
                       int(flags["hi100"].loc[d].sum()), int(flags["lo100"].loc[d].sum()),
                       int(flags["hi1y"].loc[d].sum()) if y_ok else None,
                       int(flags["lo1y"].loc[d].sum()) if y_ok else None,
                       int(traded.loc[d].sum())] + mv.get(d, [None, None, None]))

    # 近 20 個交易日創 100 日新高、新低的次數
    hi20 = flags["hi100"].tail(20).sum()
    lo20 = flags["lo100"].tail(20).sum()

    # 今天的清單
    today = {k: v.loc[last] for k, v in flags.items()}
    pick = today["hi100"] | today["lo100"] | today["hi1y"] | today["lo1y"]
    codes = list(pick[pick].index)

    prev = filled[cal[-2]] if len(cal) >= 2 else None
    chg = ((filled[last] / prev - 1) * 100) if prev is not None else pd.Series(dtype=float)
    vol_lots = np.floor(vol[last].fillna(0) / 1000 + 1e-9)

    def num(col, scale=1.0, nd=2):
        s = pd.to_numeric(n[col], errors="coerce") if col in n else pd.Series(dtype=float)
        return (s * scale).round(nd)

    z5, z10, z20 = num("5日股本比", 100), num("10日股本比", 100), num("20日股本比", 100)
    bias = num("20日乖離率", 100, 1)
    avg5 = pd.to_numeric(n.get("5日均量"), errors="coerce")
    hi1y_px = pd.to_numeric(n.get("近240日最高收盤"), errors="coerce")
    hi100_px = pd.to_numeric(n.get("近100日最高收盤"), errors="coerce")

    # 營收創高、內部人、設質、被投資（和 CB專區同一套算法）
    rev = pd.read_csv("data/revenue_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    rel = pd.read_csv("data/relations_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    ins = [p for p in glob.glob("data/insider_*.csv") if re.fullmatch(r"insider_\d{4}\.csv", os.path.basename(p))]
    i3 = p12 = pd.Series(dtype=float)
    ins_month = None
    if ins:
        d = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in ins], ignore_index=True)
        ms = sorted(d["資料年月"].dropna().unique())
        ins_month = int(ms[-1])
        i3 = d[d["資料年月"].isin(ms[-3:])].groupby("代號")["統計買賣超"].sum().round()
        p12 = d[d["資料年月"].isin(ms[-12:])].groupby("代號")["設質"].sum().round()

    # 可轉債：還有行情的 CB 名稱
    cb = {}
    if os.path.exists("data/cb_summary.csv"):
        b = pd.read_csv("data/cb_summary.csv", dtype={"債券代號": str, "股票代號": str}, encoding="utf-8-sig")
        b = b[b["到期剩餘天數"].fillna(0) > 0] if "到期剩餘天數" in b else b
        cb = b.groupby("股票代號")["債券名稱"].apply(lambda x: "、".join(sorted(set(x)))).to_dict()

    # 處置股：處置中（至MM/DD）或已公告即將處置（MM/DD起）
    disp = {}
    if os.path.exists("data/disposal.csv"):
        dp = pd.read_csv("data/disposal.csv", dtype={"代號": str}, encoding="utf-8-sig")
        dp = dp[dp["迄"] >= last].sort_values("起")          # 處置中，或已公告、下個交易日開始
        for c, g in dp.groupby("代號"):
            r = g.iloc[0]
            disp[c] = f"至{r['迄'][5:]}" if r["起"] <= last else f"{r['起'][5:]}起"

    # 產業標籤 + 熱度
    tag = {}
    heat_rows, heat_date = [], None
    try:
        import heat
        g, tag, heat_date = heat.build()
        heat_rows = [[clean(r["排名"]), r["產業"], clean(r["創高家數"]), clean(r["漲停家數"]), clean(r["檔數"])]
                     for _, r in g.head(15).iterrows()]
    except Exception as e:
        print(f"產業熱度沒算：{type(e).__name__}: {e}", flush=True)

    rows = []
    for c in codes:
        f = "".join(ch for k, ch in (("hi100", "H"), ("lo100", "L"), ("hi1y", "Y"), ("lo1y", "W")) if bool(today[k].get(c, False)))
        t = tag.get(c, (None, None))
        a5 = avg5.get(c)
        vr = (vol_lots.get(c) / a5) if a5 and a5 > 0 else None
        rv = rev["創高月數"].get(c) if c in rev.index else None
        rows.append({
            "c": c, "n": clean(n.at[c, "名稱"]), "m": clean(n.at[c, "上市櫃別"]) if "上市櫃別" in n else None,
            "ind": clean(n.at[c, "主產業"]) if "主產業" in n else None, "tag": t[0], "heat": clean(t[1]),
            "f": f, "px": clean(filled.at[c, last]), "chg": clean(round(chg.get(c), 2)) if c in chg and pd.notna(chg.get(c)) else None,
            "vol": clean(vol_lots.get(c)), "vr": clean(round(vr, 2)) if vr is not None else None,
            "z5": clean(z5.get(c)), "z10": clean(z10.get(c)), "z20": clean(z20.get(c)), "bias": clean(bias.get(c)),
            "off1y": clean(round((filled.at[c, last] / hi1y_px.get(c) - 1) * 100, 1)) if pd.notna(hi1y_px.get(c)) else None,
            "off100": clean(round((filled.at[c, last] / hi100_px.get(c) - 1) * 100, 1)) if pd.notna(hi100_px.get(c)) else None,
            "h20": int(hi20.get(c, 0)), "l20": int(lo20.get(c, 0)),
            "rev": clean(rv) if rv is not None and pd.notna(rv) and rv > 1 else None,
            "ins": clean(i3.get(c)) if c in i3 and i3.get(c) != 0 else None,
            "pl": clean(p12.get(c)) if c in p12 and p12.get(c) != 0 else None,
            "inv": clean(rel["被投資"].get(c)) if c in rel.index else None,
            "cb": cb.get(c), "disp": disp.get(c),
        })

    idx = []
    if os.path.exists("data/index_k.csv"):
        k = pd.read_csv("data/index_k.csv", encoding="utf-8-sig")
        for name in ("加權", "櫃買"):
            s = k[k["代號"] == name].tail(INDEX_DAYS)
            idx.append({"name": name, "k": [[r["日期"], clean(r["開"]), clean(r["高"]), clean(r["低"]), clean(r["收"])] for _, r in s.iterrows()]})
    # 美元兌新台幣（fx.py 抓的），數字變大 = 台幣貶值
    if os.path.exists("data/fx_usdtwd.csv"):
        f = pd.read_csv("data/fx_usdtwd.csv", encoding="utf-8-sig").tail(INDEX_DAYS)
        idx.append({"name": "台幣", "k": [[r["日期"]] + [round(float(r[c]), 4) for c in ("開", "高", "低", "收")] for _, r in f.dropna().iterrows()]})

    # 每檔所屬的全部產業（網頁點熱門產業時用）
    tagmap = {}
    if os.path.exists("data/industry_long.csv"):
        L = pd.read_csv("data/industry_long.csv", dtype={"代號": str}, encoding="utf-8-sig")
        L = L[L["代號"].isin(codes)]
        tagmap = L.groupby("代號")["產業"].apply(list).to_dict()

    # 今日漲停（網頁「漲停產業」用）：一檔一列 [代號, 名稱, 漲幅, 收盤, 市場, [所屬細產業…]]，產業分組在網頁上做，
    # 之後盤中服務只要給同樣格式的漲停清單，網頁就能即時重算
    lim = {"date": last, "s": []}
    try:
        lu = n[pd.to_numeric(n["今日漲停"], errors="coerce") == 1]
        if "價量日" in lu:
            lu = lu[lu["價量日"].astype(str).str.replace("-", "/") == last]
        Lall = pd.read_csv("data/industry_long.csv", dtype={"代號": str}, encoding="utf-8-sig") if os.path.exists("data/industry_long.csv") else None
        for c in lu.index:
            inds = list(Lall[Lall["代號"] == c].sort_values("順序")["產業"]) if Lall is not None else []
            if not inds and isinstance(n.at[c, "主產業"], str):
                inds = [n.at[c, "主產業"]]
            cg = chg.get(c) if c in chg else None
            lim["s"].append([c, clean(n.at[c, "名稱"]), clean(round(cg, 2)) if cg is not None and pd.notna(cg) else None,
                             clean(filled.at[c, last]) if c in filled.index else None,
                             clean(n.at[c, "上市櫃別"]) if "上市櫃別" in n else None, inds])
        lim["s"].sort(key=lambda r: -(r[2] or 0))
    except Exception as e:
        print(f"漲停清單沒算：{type(e).__name__}: {e}", flush=True)

    write_live_ref(last, cal, filled, close, flags, n, tag, avg5, z5, z10, z20, bias, hi1y_px, rev, i3, p12, rel, cb, disp)

    out = {"date": last, "tagmap": tagmap, "lim": lim, "counts": rows_c, "index": idx, "heat": heat_rows, "heat_date": heat_date,
           "insider_month": ins_month, "revenue_month": clean(rev["最新月份"].dropna().max()),
           "rows": rows}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    tc = rows_c[-1] if rows_c else None
    print(f"已寫入 {OUT}：價量日 {last}；今天 100日新高 {tc[1]}、100日新低 {tc[2]}、1年新高 {tc[3]}、1年新低 {tc[4]}（有成交 {tc[5]} 檔）；"
          f"清單共 {len(rows)} 檔；家數歷史 {len(rows_c)} 天（{rows_c[0][0]} 起）", flush=True)
    # 核對：和 netbuy_summary 的旗標比
    for col, key in (("創100日新高", "hi100"), ("創1年新高", "hi1y")):
        if col in n:
            mine = set(c for c in n.index if bool(today[key].get(c, False)))
            theirs = set(n.index[pd.to_numeric(n[col], errors="coerce") == 1])
            print(f"核對 {col}：這裡 {len(mine)} 檔，netbuy_summary {len(theirs)} 檔，只在這裡 {sorted(mine - theirs)[:10]}，只在那裡 {sorted(theirs - mine)[:10]}", flush=True)


LIVE_REF = "data/high_live_ref.json"


def write_live_ref(last, cal, filled, close, flags, n, tag, avg5, z5, z10, z20, bias, hi1y_px, rev, i3, p12, rel, cb, disp):
    """盤中創新高用的門檻：下一個交易日盤中，現價 >= hi 就是創 N 日新高（<= lo 是新低），和盤後同一套算法。
    hi/lo 取最近 N 個交易日（含最新價量日）的收盤，沒成交的日子沿用前一個收盤；歷史不足 N 天的給 null。
    每檔 [名稱, 市場, 主產業, 產業標籤, 熱度, 昨收, hi100, lo100, hi1y, lo1y, 5日均量, 主5, 主10, 主20, 乖離,
          近19日創100高次數, 近19日創100低次數, 營收創高, 內部人, 設質, 被投資, CB, 處置, 近240日最高收盤]"""
    if len(cal) < 2:
        return
    T = filled.T
    th = {}
    for key, w in WINDOWS.items():
        win = T.tail(w)
        ok = len(win) >= w
        th[key] = (win.max() if ok else None, win.min() if ok else None)
    h19 = flags["hi100"].tail(19).sum()
    l19 = flags["lo100"].tail(19).sum()
    tagmap = {}
    if os.path.exists("data/industry_long.csv"):
        L = pd.read_csv("data/industry_long.csv", dtype={"代號": str}, encoding="utf-8-sig")
        tagmap = L[L["代號"].isin(filled.index)].groupby("代號")["產業"].apply(list).to_dict()

    def g(s, c):
        return clean(s.get(c)) if s is not None and c in s.index else None

    ref = {}
    for c in filled.index:
        if c not in n.index or pd.isna(filled.at[c, last]):
            continue
        t = tag.get(c, (None, None))
        rv = rev["創高月數"].get(c) if c in rev.index else None
        ref[c] = [clean(n.at[c, "名稱"]), clean(n.at[c, "上市櫃別"]) if "上市櫃別" in n else None,
                  clean(n.at[c, "主產業"]) if "主產業" in n else None, t[0], clean(t[1]),
                  clean(filled.at[c, last]),
                  g(th["100"][0], c), g(th["100"][1], c), g(th["1y"][0], c), g(th["1y"][1], c),
                  g(avg5, c), g(z5, c), g(z10, c), g(z20, c), g(bias, c),
                  int(h19.get(c, 0)), int(l19.get(c, 0)),
                  clean(rv) if rv is not None and pd.notna(rv) and rv > 1 else None,
                  clean(i3.get(c)) if c in i3 and i3.get(c) != 0 else None,
                  clean(p12.get(c)) if c in p12 and p12.get(c) != 0 else None,
                  clean(rel["被投資"].get(c)) if c in rel.index else None,
                  cb.get(c), disp.get(c), g(hi1y_px, c)]
    with open(LIVE_REF, "w", encoding="utf-8") as fh:
        json.dump({"date": last, "ref": ref, "tagmap": tagmap}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"已寫入 {LIVE_REF}：{len(ref)} 檔（{last} 收盤後的門檻，給下一個交易日盤中用）", flush=True)


if __name__ == "__main__":
    main()
