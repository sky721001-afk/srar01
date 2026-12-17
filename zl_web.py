"""網頁「主力排行」用的資料：data/zl_web.json。
不連網，只讀 data/ 裡已經有的檔案。

主力的定義和 summarize.py（netbuy_summary.csv 的 5日合計、5日股本比…，也就是創新高清單、CB專區的「主5、主10」）同一套：
  每天的主力買賣超 = 富邦主力進出頁「買超前15分點合計 − 賣超前15分點合計」（張），存在 data/主力淨買超_YYYY.csv
  N 日主力 = 最近 N 個交易日加總；股本比 = N 日主力 ÷ 發行張數（抓不到發行張數就用 股本億 × 10,000 張估）
  N = 5、10、20、60。

60 日需要 60 個交易日，主力淨買超檔目前還不夠長時，最早那幾天改用分點檔 data/branch/（籌碼K用的，
同一個富邦頁面的前15大買超、賣超分點）自己加：買進−賣出 全部加起來。兩種算法在重疊的日子幾乎一樣
（每天差 0～幾張，是富邦每個分點各自四捨五入成張的關係）。主力淨買超檔滿 60 天後就不會再用到分點檔。

另外，主力淨買超檔有少數格子單位錯成「股」（數字大約是分點加總的 1000 倍，例如 2026/10/06 的群創），
這裡遇到就改用分點加總，並在 log 印出來。不會改動原本的主力淨買超檔。

輸出（價格、成交量、產業、相對強勢由網頁另外讀 rs_web.json，這裡不重複放）：
  date    主力資料日
  win     [5, 10, 20, 60]
  days    最近 60 個交易日（舊到新）
  fill    最早幾天是用分點檔補的（0 = 全部來自主力淨買超檔）
  rows    一檔一列：c 代號、n 名稱、s [5/10/20/60 日主力張數]、r [5/10/20/60 日股本比，一般數字 1.23 = 1.23%]、
          d 最近 60 天每天主力張數（舊到新，沒資料 = null）
"""
import glob, json, math, os, re, sys

import numpy as np
import pandas as pd

from netbuy_io import load_netbuy

OUT = "data/zl_web.json"
WINDOWS = [5, 10, 20, 60]
DAYS = 60
MIN_COVER = 0.8        # 和 summarize.py 一樣：最新一天至少要有近期最多檔數的 80% 才算完整
CAPITAL = "data/capital.csv"
CHECK_CODES = ["1101", "2330", "3617"]
# 每天的雲端流程（daily.yml）為了快，不下載好幾百 MB 的 data/branch/。
# 所以有分點檔時（本機或分點流程），把用得到的那幾天的分點加總存一份小檔，沒有分點檔時就讀這份。
CACHE = "data/zl_branch_sum.csv"
_cache = None


def _read_cache():
    global _cache
    if _cache is None:
        _cache = pd.read_csv(CACHE, dtype={"代號": str}, encoding="utf-8-sig").set_index("代號") if os.path.exists(CACHE) else pd.DataFrame()
    return _cache


def branch_day(day):
    """分點檔某一天：每檔 (買進−賣出) 全部加總。沒有分點檔就讀小檔；都沒有就回 None。"""
    y, md = day[:4], day[5:7] + day[8:10]
    paths = glob.glob(f"data/branch/{y}/{md}/*.csv")
    if paths:
        b = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in paths], ignore_index=True)
        b["net"] = pd.to_numeric(b["買進"], errors="coerce") - pd.to_numeric(b["賣出"], errors="coerce")
        return b.groupby("代號")["net"].sum()
    c = _read_cache()
    return pd.to_numeric(c[day], errors="coerce").dropna() if day in c.columns else None


def branch_days():
    if os.path.exists("data/branch/index.csv"):
        ix = pd.read_csv("data/branch/index.csv", encoding="utf-8-sig")
        return sorted(ix["日期"].astype(str))
    return sorted(_read_cache().columns)


def load_price():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))[-2:]
    parts = [pd.read_csv(p, dtype={"代號": str}, usecols=["日期", "代號", "收"], encoding="utf-8-sig") for p in paths]
    return pd.concat(parts, ignore_index=True).drop_duplicates(["日期", "代號"], keep="last")


def main():
    df, src = load_netbuy()
    if df is None:
        raise SystemExit("找不到主力淨買超檔")
    df = df.drop_duplicates("代號", keep="last").set_index("代號")
    names = df["名稱"]
    date_cols = sorted(c for c in df.columns if c != "名稱")
    vals = df[date_cols].apply(pd.to_numeric, errors="coerce")
    cnt = vals.notna().sum()
    ref = cnt.tail(10).max()
    complete = [d for d in date_cols if cnt[d] >= ref * MIN_COVER]
    latest = complete[-1]
    nb_days = [d for d in date_cols if d <= latest]

    # 交易日：主力淨買超檔的日子 + 分點檔裡更早的日子
    early = [d for d in branch_days() if d < nb_days[0]]
    cal = (early + nb_days)[-DAYS:]
    fill = [d for d in cal if d not in nb_days]

    mat = pd.DataFrame(index=vals.index, columns=cal, dtype="float64")
    for d in cal:
        if d in nb_days:
            mat[d] = vals[d]
        else:
            br = branch_day(d)
            if br is not None:
                mat[d] = br.reindex(mat.index)

    # 單位錯成「股」的格子：主力淨買超 ≈ 分點加總 × 1000 → 改用分點加總
    fixed = []
    for d in nb_days:
        if d not in cal:
            continue
        col = mat[d]
        sus = col[(col.abs() >= 5000)].index      # 先挑大數字，只對這些去讀分點檔
        if len(sus) == 0:
            continue
        br = None
        for c in sus:
            v = col[c]
            if br is None:
                br = branch_day(d)
                if br is None:
                    break
            b = br.get(c)
            if b is None or pd.isna(b) or b == 0:
                continue
            if abs(v - b * 1000) <= max(1500, abs(v) * 0.01) and abs(v) > abs(b) * 100:
                fixed.append((d, c, names.get(c), int(v), int(b)))
                mat.at[c, d] = b
    for d, c, n, v, b in fixed:
        print(f"修正單位：{d} {c} {n} 主力淨買超檔 {v:,} → 分點加總 {b:,} 張", flush=True)

    # 有分點資料夾時，更新小檔：補的那幾天 + 有修正的那幾天
    if glob.glob("data/branch/*/"):
        keep = sorted(set(fill) | {d for d, *_ in fixed})
        cols = {}
        for d in keep:
            br = branch_day(d)
            if br is not None:
                cols[d] = br
        if cols:
            pd.DataFrame(cols).astype("Int64").rename_axis("代號").to_csv(CACHE, encoding="utf-8-sig")
            print(f"已更新 {CACHE}：{len(cols)} 天（{', '.join(cols)}）", flush=True)

    # 發行張數（和 summarize.py 一樣）
    lots = pd.Series(np.nan, index=mat.index)
    if os.path.exists(CAPITAL):
        cap = pd.read_csv(CAPITAL, dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號").set_index("代號")
        l = pd.to_numeric(cap.get("發行張數"), errors="coerce").reindex(mat.index)
        est = (pd.to_numeric(cap["股本億"], errors="coerce") * 10000).reindex(mat.index)
        lots = l.where(l > 0).fillna(est.where(est > 0))

    sums, ratios = {}, {}
    for w in WINDOWS:
        if len(cal) < w:
            sums[w] = pd.Series(np.nan, index=mat.index)
        else:
            sums[w] = mat[cal[-w:]].sum(axis=1, min_count=1).round()
        ratios[w] = (sums[w] / lots * 100).round(2)

    def num(v, nd=None):
        if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
            return None
        if pd.isna(v):
            return None
        return int(v) if nd is None else round(float(v), nd)

    # 離100高：收盤 ÷ 近100日最高收盤 − 1（netbuy_summary.csv，和創新高清單的 off100 同一套）；新高 = 今天創100日新高
    # 乖離 = 收盤離 20MA 幾 %（netbuy_summary 的 20日乖離率 × 100，和創新高清單同一套）
    off100, new100, bias = {}, {}, {}
    if os.path.exists("data/netbuy_summary.csv"):
        ns = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
        px = pd.to_numeric(ns.get("收盤價"), errors="coerce")
        hi = pd.to_numeric(ns.get("近100日最高收盤"), errors="coerce")
        off100 = ((px / hi - 1) * 100).round(1).to_dict()
        new100 = (pd.to_numeric(ns.get("創100日新高"), errors="coerce") == 1).to_dict()
        bias = (pd.to_numeric(ns.get("20日乖離率"), errors="coerce") * 100).round(1).to_dict()

    # 盤中用的參考值（zl.html 盤中拿即時價自己算）：pc = 最新收盤，s19 = 最近 19 天收盤加總（+現價 ÷ 20 = 盤中 20MA），
    # h99 = 最近 99 天最高收盤（和現價比 = 盤中近 100 日最高）；沒成交的日子沿用前一個收盤
    live, out_live_date = {}, None
    try:
        P = load_price()
        cl = P.pivot_table(index="代號", columns="日期", values="收", aggfunc="last")
        cl = cl[sorted(cl.columns)].apply(pd.to_numeric, errors="coerce").ffill(axis=1)
        if len(cl.columns) >= 100:
            last = cl.columns[-1]
            s19 = cl[cl.columns[-19:]].sum(axis=1, min_count=19)
            h99 = cl[cl.columns[-99:]].max(axis=1)
            for c in cl.index:
                if pd.notna(cl.at[c, last]):
                    live[c] = (round(float(cl.at[c, last]), 2), round(float(s19[c]), 2) if pd.notna(s19[c]) else None,
                               round(float(h99[c]), 2) if pd.notna(h99[c]) else None)
            out_live_date = str(last)
            # 前19日收盤合計用 netbuy_summary 那欄（和 Excel 盤中 20MA 同一套）
            if os.path.exists("data/netbuy_summary.csv"):
                S = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
                if "前19日收盤合計" in S:
                    t19 = pd.to_numeric(S["前19日收盤合計"], errors="coerce")
                    for c in list(live):
                        v = t19.get(c)
                        live[c] = (live[c][0], round(float(v), 2) if v is not None and pd.notna(v) else None, live[c][2])
    except Exception as e:
        print(f"盤中參考值算不出來（不影響盤後）：{e}", flush=True)

    rows = []
    for c in mat.index:
        if mat.loc[c].notna().sum() == 0:
            continue
        rows.append({
            "c": c, "n": names.get(c),
            "s": [num(sums[w].get(c)) for w in WINDOWS],
            "r": [num(ratios[w].get(c), 2) for w in WINDOWS],
            "d": [num(v) for v in mat.loc[c, cal]],
        })
        o = off100.get(c)
        if o is not None and not pd.isna(o):
            rows[-1]["h"] = 0.0 if new100.get(c) else float(o)
            if new100.get(c):
                rows[-1]["hn"] = 1
        b = bias.get(c)
        if b is not None and not pd.isna(b):
            rows[-1]["b"] = float(b)
        if c in live:
            rows[-1]["pc"], rows[-1]["s19"], rows[-1]["h99"] = live[c]

    out = {"date": latest, "win": WINDOWS, "days": cal, "fill": len(fill), "ldate": out_live_date, "rows": rows}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"已寫入 {OUT}：主力資料日 {latest}；{len(rows)} 檔；{len(cal)} 個交易日"
          f"（其中最早 {len(fill)} 天用分點檔補：{fill[0] if fill else '-'}～{fill[-1] if fill else '-'}）；"
          f"檔案 {os.path.getsize(OUT) / 1024:.0f} KB", flush=True)

    # 核對：5／10／20 日和 netbuy_summary.csv 比（應該完全一樣）
    if os.path.exists("data/netbuy_summary.csv"):
        n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
        for w in WINDOWS:
            col = f"{w}日合計"
            if col not in n:
                continue
            theirs = pd.to_numeric(n[col], errors="coerce")
            j = pd.concat([sums[w], theirs], axis=1, keys=["mine", "theirs"]).dropna()
            if j.empty:
                print(f"核對 {w}日：netbuy_summary 這欄還是空白（主力淨買超檔不滿 {w} 天），不能比", flush=True)
                continue
            bad = j[(j.mine - j.theirs).abs() > 0]
            print(f"核對 {w}日：比了 {len(j)} 檔，不一樣的 {len(bad)} 檔 {bad.head(5).to_dict('index') if len(bad) else ''}", flush=True)
    for c in CHECK_CODES:
        if c in sums[5].index:
            print(f"  {c} {names.get(c)}：" + "、".join(f"{w}日 {num(sums[w].get(c))} 張（{num(ratios[w].get(c), 2)}）" for w in WINDOWS), flush=True)


if __name__ == "__main__":
    main()
