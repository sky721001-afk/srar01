"""把每日主力淨買超（data/主力淨買超.csv）彙總成 5 日、10 日、20 日合計，輸出 data/netbuy_summary.csv。
Excel 策略表只要讀這一份小檔案，不用自己算。
"""
import glob
import os
import re

import numpy as np
import pandas as pd

from netbuy_io import load_netbuy

CAPITAL = "data/capital.csv"   # 代號、股本億（由 capital.py 產生，沒有這個檔案就不算股本比）
OUT = "data/netbuy_summary.csv"
WINDOWS = [5, 10, 20, 60]   # 短、中、長線籌碼：單日 + 5／10／20／60 日
NEWHIGH_WINDOWS = [20]   # 籌碼創幾日新高。之後想加半年（約 120 個交易日）就改成 [20, 120]
VOL_AVG_WINDOWS = [5, 10]      # 均量（單位：張）
INTRADAY_MA_WINDOWS = [20]     # 盤中均線用：輸出「前 N-1 日收盤合計」。Excel 算法：N 日均線 =（合計 ＋ 即時價）÷ N
PRICE_NEWHIGH = {"創100日新高": 100, "創1年新高": 240}   # 欄位名稱: 交易日數（1 年 = 240 個交易日）
PRICE_NEWLOW_WINDOWS = [100, 240]   # 盤中創新低用：近 100 日、近 240 日（1 年）最低收盤
NEWHIGH_PRICE_BASIS = "收"    # 用哪個價格判斷新高："收" = 收盤價；之後想改最高價就改成 "高"
RETURN_WINDOWS = [5, 10, 20, 60]   # 近 N 個交易日漲幅（小數，0.3 = 30%）；5 日 = 一週
RS_WINDOWS = [3, 10, 20, 60]   # 相對強度（N日強於大盤）要算哪些週期；Excel 想用哪個週期的門檻，這裡就要有。想加週期就在這裡加數字，例如 [3, 5, 10, 20, 60]
INDEX_FILE = "data/index.csv"          # 大盤指數（index_price.py 產生）：日期、加權指數、櫃買指數
INDEX_RET_OUT = "data/index_return.csv"   # 大盤漲幅（給 Excel 顯示用）：加權、櫃買各一列，欄位 = RS_WINDOWS 各週期，小數
INDUSTRY_FILE = "data/industry.csv"   # 富邦所屬產業，由 industry.py 每週更新
INDUSTRY_TOP = 3                      # 「所屬產業」欄只放前幾個（完整的在 data/industry_long.csv）
CHECK_CODES = ["1101", "6488", "2330"]   # 核對用：log 會印出這幾檔的數字，拿去對你的看盤軟體
PRICE_COVER = 0.9              # 價量某一天，上市、上櫃都要有近期最多檔數的 90%，才當成完整的一天
MIN_COVER = 0.8         # 最新一天至少要有「近期最多檔數」的 80% 股票有資料，才當成完整的一天


def load_price():
    """讀所有年度價量檔（price_2025.csv、price_2026.csv…）接成一張表，跨年自然接起來。"""
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        return None
    parts = [pd.read_csv(p, dtype={"代號": str}, usecols=["日期", "市場", "代號", "高", "收", "成交股數"], encoding="utf-8-sig") for p in paths]
    return pd.concat(parts, ignore_index=True).drop_duplicates(["日期", "代號"], keep="last")


def _tick(p):
    """台股股票升降單位（依價格區間）。"""
    return np.select([p < 10, p < 50, p < 100, p < 500, p < 1000], [0.01, 0.05, 0.1, 0.5, 1.0], default=5.0)


def limit_prices(prev):
    """用前一日收盤算漲停價（+10% 後依升降單位無條件捨去）、跌停價（-10% 後無條件進位）。"""
    p = pd.to_numeric(prev, errors="coerce").to_numpy(dtype=float)
    up_raw, dn_raw = p * 1.1, p * 0.9
    up_t, dn_t = _tick(up_raw), _tick(dn_raw)
    up = np.round(np.floor(up_raw / up_t + 1e-9) * up_t, 2)
    dn = np.round(np.ceil(dn_raw / dn_t - 1e-9) * dn_t, 2)
    return pd.Series(up, index=prev.index), pd.Series(dn, index=prev.index)


def add_price_columns(out):
    """收盤價、單日成交量（張）、5／10 日均量（張）、盤中均線用的前 N-1 日收盤合計。"""
    px = load_price()
    if px is None:
        print("找不到 data/price_*.csv，這次不計算價量欄位", flush=True)
        return
    counts = px.groupby(["日期", "市場"]).size().unstack(fill_value=0).sort_index()
    cal = list(counts.index)
    ref = counts.tail(30).max()
    incomplete = [d for d in cal[-30:] if (counts.loc[d] < ref * PRICE_COVER).any()]
    while cal and cal[-1] in incomplete:          # 最新幾天如果還沒抓完整（例如上櫃還沒公布），先不用
        print(f"注意：價量 {cal[-1]} 還沒抓完整（{ {k: int(v) for k, v in counts.loc[cal[-1]].items()} }），這次彙總改用更早一天", flush=True)
        incomplete.remove(cal[-1])
        cal.pop()
    for d in incomplete:                           # 中間缺的日子只提醒，不處理
        print(f"警告：價量 {d} 的檔數偏少 { {k: int(v) for k, v in counts.loc[d].items()} }，均量可能被拉低，建議重抓該日", flush=True)
    last = cal[-1]
    px = px[px["日期"].isin(cal)]
    close = px.pivot(index="代號", columns="日期", values="收").reindex(columns=cal)
    vol = px.pivot(index="代號", columns="日期", values="成交股數").reindex(columns=cal)
    first = px.groupby("代號")["日期"].min().reindex(vol.index)
    code = out["代號"]
    out["價量日"] = last
    filled = close.ffill(axis=1)                   # 沒成交的日子，收盤價沿用前一個收盤價（和看盤軟體一樣）
    out["收盤價"] = code.map(filled[last])
    out["漲停價"], out["跌停價"] = limit_prices(out["收盤價"])   # 盤中 Excel 拿成交價跟它比，就知道有沒有鎖漲停
    if len(cal) >= 2:          # 盤後用：今天是否收在漲停（今天的漲停價 = 前一個交易日收盤 +10%；沒有前一天的，例如今天才上市，留空白）
        prev_close = code.map(filled[cal[-2]])
        up_today, _ = limit_prices(prev_close)
        last_close = pd.to_numeric(code.map(close[last]), errors="coerce")
        hit_up = (last_close.round(2) >= up_today - 1e-9) & last_close.notna() & up_today.notna()
        out["今日漲停"] = pd.Series(np.where(up_today.isna(), np.nan, hit_up.astype(float)), index=out.index).astype("Int64")
        print(f"今日漲停（{last} 收盤 >= 用前一日收盤算的漲停價）：{int((out['今日漲停'] == 1).sum())} 檔", flush=True)
    out["成交量張"] = code.map(np.floor(vol[last].fillna(0) / 1000 + 1e-9)).astype("Int64")   # 無條件捨去，和看盤軟體一致
    for n in VOL_AVG_WINDOWS:
        col = f"{n}日均量"
        if len(cal) < n:
            out[col] = pd.NA
            continue
        win = cal[-n:]
        avg = np.floor(vol[win].fillna(0).mean(axis=1) / 1000 + 1e-9).where(first <= win[0])   # 無條件捨去；窗口第一天前就上市的才算；沒成交的日子算 0 張
        out[col] = code.map(avg).astype("Int64")
    for n in INTRADAY_MA_WINDOWS:
        k, col = n - 1, f"前{n - 1}日收盤合計"
        if len(cal) < k:
            out[col] = pd.NA
            continue
        win = cal[-k:]
        total = filled[win].sum(axis=1, min_count=k).where(first <= win[0]).round(2)
        out[col] = code.map(total)
        # 盤後：20MA 與 20 日乖離率（乖離率 = (收盤 - MA) / MA，小數，例如 0.0332 = 3.32%）
        ma = (filled[cal[-n:]].mean(axis=1, skipna=False)).where(first <= cal[-n]) if len(cal) >= n else None
        if ma is not None:
            out[f"{n}MA"] = code.map(ma.round(2))
            out[f"{n}日乖離率"] = code.map(((filled[last] - ma) / ma).round(4))
    for n in RETURN_WINDOWS:    # 近 N 日漲幅 = 最新收盤 ÷ N 個交易日前收盤 - 1；N 個交易日前還沒上市的新股留空白
        col = f"{n}日漲幅"
        if len(cal) <= n:
            out[col] = pd.NA
            continue
        base_day = cal[-1 - n]
        ret = (filled[last] / filled[base_day] - 1).where(first <= base_day).round(4)
        out[col] = code.map(ret)
    # 相對強度：個股近 N 日漲幅 - 所屬大盤同期漲幅（上市股對加權指數、上櫃股對櫃買指數）。小數，0.05 = 強於大盤 5 個百分點。
    # 大盤漲幅用和個股同一組「最新價量日」「N 個交易日前」的日期去查；任一天沒有指數資料就留空白。
    out["上市櫃別"] = code.map(px.groupby("代號")["市場"].last())
    if os.path.exists(INDEX_FILE):
        idx = pd.read_csv(INDEX_FILE, encoding="utf-8-sig").drop_duplicates("日期", keep="last").set_index("日期")
        idx_table = {"加權": {"大盤": "加權", "價量日": last}, "櫃買": {"大盤": "櫃買", "價量日": last}}   # 存成 data/index_return.csv
        for n in RS_WINDOWS:
            if len(cal) <= n:
                continue
            base_day = cal[-1 - n]
            rets = {}
            for mkt, ic in (("上市", "加權指數"), ("上櫃", "櫃買指數")):
                try:
                    rets[mkt] = float(idx.loc[last, ic]) / float(idx.loc[base_day, ic]) - 1
                except (KeyError, ValueError, ZeroDivisionError):
                    rets[mkt] = np.nan
            idx_table["加權"][f"{n}日"] = round(rets["上市"], 4) if pd.notna(rets["上市"]) else np.nan
            idx_table["櫃買"][f"{n}日"] = round(rets["上櫃"], 4) if pd.notna(rets["上櫃"]) else np.nan
            idx_ret = out["上市櫃別"].map(rets)
            stock_ret = code.map((filled[last] / filled[base_day] - 1).where(first <= base_day))      # N 個交易日前還沒上市的新股留空白
            out[f"{n}日強於大盤"] = (stock_ret - idx_ret).round(4)
            if n in (1, 3, 5, 10, 20, 60):
                print(f"相對強度 {n} 日：加權 {rets['上市'] * 100:.2f}%、櫃買 {rets['上櫃'] * 100:.2f}%；強於大盤 {int((out[f'{n}日強於大盤'] > 0).sum())} 檔、弱於 {int((out[f'{n}日強於大盤'] < 0).sum())} 檔", flush=True)
        cols_ret = ["大盤", "價量日"] + [f"{n}日" for n in RS_WINDOWS]
        pd.DataFrame(list(idx_table.values())).reindex(columns=cols_ret).to_csv(INDEX_RET_OUT, index=False, encoding="utf-8-sig")
        print(f"已寫入 {INDEX_RET_OUT}（大盤漲幅，價量日 {last}）", flush=True)
    else:
        print("找不到 data/index.csv，這次不計算相對強度", flush=True)
    # 新股提示：首次出現日 = 價量資料裡第一次看到這檔的日期；已交易天數 = 到最新價量日為止，有幾個交易日在價量檔裡有這檔。
    # 價量資料起點（cal[0]）當天就有的股票，無法判斷是不是新股，首次出現日留空白，已交易天數照算。
    seen = px.groupby("代號")["日期"].nunique()
    out["已交易天數"] = code.map(seen).astype("Int64")
    out["首次出現日"] = code.map(first.where(first > cal[0]))
    new_today = int((out["首次出現日"] == last).sum())
    print(f"新股：最新價量日 {last} 首次出現的有 {new_today} 檔；最近 5 個交易日內首次出現的有 {int(out['首次出現日'].isin(cal[-5:]).sum())} 檔", flush=True)
    # 價格創新高：今天的價格 >= 前 N 個交易日（不含今天）每一天的價格，打平也算。
    # 今天沒成交不算；歷史不到 N 天的新股留空白。沒成交的日子沿用前一個價格，不影響前 N 天的最高值。
    basis = px.pivot(index="代號", columns="日期", values=NEWHIGH_PRICE_BASIS).reindex(columns=cal)
    basis_filled = basis.ffill(axis=1)
    for col, n in PRICE_NEWHIGH.items():
        if len(cal) < n + 1:
            out[col] = pd.NA
            print(f"{col}需要至少 {n + 1} 個交易日的價量，目前只有 {len(cal)} 個", flush=True)
            continue
        prior = cal[-(n + 1):-1]
        hit = (basis[last] >= basis_filled[prior].max(axis=1)) & basis[last].notna()
        eligible = first <= prior[0]
        flag = pd.Series(np.where(eligible, hit.astype(int), -1), index=basis.index).replace(-1, pd.NA).astype("Int64")
        out[col] = code.map(flag).astype("Int64")
        # 盤中用：「到最新價量日為止（含最新日）」最近 N 個交易日的最高價位。
        # 明天盤中的「前 N 個交易日」就是這一段，Excel 即時價 >= 這個數字 就是盤中創新高（打平也算）。
        # 注意：和上面盤後旗標用的區間不同，盤後旗標是拿最新日去比「不含最新日」的前 N 日。
        thr_col = f"近{n}日最高{'收盤' if NEWHIGH_PRICE_BASIS == '收' else '價'}"
        thr = basis_filled[cal[-n:]].max(axis=1).where(first <= cal[-n])
        out[thr_col] = code.map(thr)
        print(f"{col}（用{'收盤價' if NEWHIGH_PRICE_BASIS == '收' else '最高價'}，前 {n} 個交易日）：{int((flag == 1).sum())} 檔創新高，{int((flag == 0).sum())} 檔沒有，{int(flag.isna().sum())} 檔歷史不夠（留空白）", flush=True)
    for n in PRICE_NEWLOW_WINDOWS:     # 盤中創新低：只輸出門檻（近 N 日最低收盤，含最新日），Excel 即時價 <= 門檻 就是創新低（打平也算）
        if len(cal) < n:
            print(f"創新低 {n} 日需要至少 {n} 個交易日的價量，目前只有 {len(cal)} 個", flush=True)
            continue
        low_thr = filled[cal[-n:]].min(axis=1).where(first <= cal[-n])
        out[f"近{n}日最低收盤"] = code.map(low_thr)
        today_low = int(((filled[last] <= low_thr) & low_thr.notna()).sum())
        print(f"近{n}日最低收盤（用收盤價，含最新日）：{int(low_thr.notna().sum())} 檔有門檻；最新一天收在最低的有 {today_low} 檔", flush=True)
    print(f"價量：用到 {cal[0]} ~ {last}，共 {len(cal)} 個交易日；收盤價 {int(out['收盤價'].notna().sum())} 檔、5日均量 {int(out['5日均量'].notna().sum()) if '5日均量' in out else 0} 檔有數字", flush=True)
    for c in CHECK_CODES:
        r = out[out["代號"] == c]
        if len(r) and c in filled.index and len(cal) >= 20:
            r = r.iloc[0]
            ma20 = filled.loc[c, cal[-20:]].mean()
            print(f"核對 {c} {r['名稱']}（{last}）：收盤 {r['收盤價']}、量 {r['成交量張']} 張、5日均量 {r['5日均量']}、10日均量 {r['10日均量']}、20MA {ma20:.2f}、前19日合計 {r['前19日收盤合計']}", flush=True)


def add_industry_columns(out):
    """主產業（富邦列在最前面的）、所屬產業（前 INDUSTRY_TOP 個，用「｜」串起來）、產業數。沒有資料的留空白。"""
    if not os.path.exists(INDUSTRY_FILE):
        print("找不到 data/industry.csv，這次不加產業欄位", flush=True)
        return
    ind = pd.read_csv(INDUSTRY_FILE, dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號").set_index("代號")
    ind["所屬產業"] = ind["所屬產業"].fillna("")
    top = ind["所屬產業"].map(lambda x: "｜".join(x.split("｜")[:INDUSTRY_TOP]) if x else "")
    out["主產業"] = out["代號"].map(ind["主產業"]).fillna("")
    out["所屬產業"] = out["代號"].map(top).fillna("")
    out["產業數"] = out["代號"].map(ind["產業數"]).astype("Int64")
    print(f"產業：{int((out['主產業'] != '').sum())} 檔有產業、{int((out['主產業'] == '').sum())} 檔沒有（留空白）；所屬產業只放前 {INDUSTRY_TOP} 個", flush=True)


def main():
    df, src = load_netbuy()
    if df is None:
        raise SystemExit("找不到 data/主力淨買超_年度.csv（也沒有舊的 data/主力淨買超.csv）")
    print(f"讀入主力資料：{src}", flush=True)
    date_cols = sorted(c for c in df.columns if c not in ("代號", "名稱"))
    vals = df[date_cols].apply(pd.to_numeric, errors="coerce")
    cnt = vals.notna().sum()

    # 找出「完整的最新一天」：富邦還在陸續更新時，最新那天可能只有一部分股票有資料
    ref = cnt.tail(10).max()
    complete = [d for d in date_cols if cnt[d] >= ref * MIN_COVER]
    latest = complete[-1]
    if latest != date_cols[-1]:
        print(f"注意：最新欄位 {date_cols[-1]} 只有 {cnt[date_cols[-1]]} 檔有資料（還沒更新完），彙總改用 {latest}", flush=True)
    cols = [d for d in date_cols if d <= latest]

    out = pd.DataFrame({"代號": df["代號"], "名稱": df["名稱"], "資料日": latest})
    out["單日"] = vals[latest]
    for n in WINDOWS:
        if len(cols) < n:
            # 歷史還不夠長：留空白，避免拿 45 天的合計冒充 60 日
            out[f"{n}日合計"] = pd.NA
            print(f"{n} 日需要至少 {n} 個交易日，目前只有 {len(cols)} 個，還要約 {n - len(cols)} 個交易日才會有數字", flush=True)
            continue
        sub = vals[cols[-n:]]
        out[f"{n}日合計"] = sub.sum(axis=1, min_count=1)      # 整段都沒資料就留空白
    for c in out.columns:
        if c not in ("代號", "名稱", "資料日"):
            out[c] = pd.to_numeric(out[c], errors="coerce").astype("Int64")

    # 股本比 = 主力買賣超張數 ÷ 發行張數。存成小數（0.0232 = 2.32%），Excel 用百分比格式顯示。
    # 發行張數取自證交所／櫃買的已發行股數；抓不到的股票，改用「股本億 × 10,000 張」估算（以面額 10 元計）。
    if os.path.exists(CAPITAL):
        cap = pd.read_csv(CAPITAL, dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號").set_index("代號")
        out["股本億"] = out["代號"].map(cap["股本億"])
        lots = out["代號"].map(cap["發行張數"]) if "發行張數" in cap.columns else pd.Series(float("nan"), index=out.index)
        estimate = (out["股本億"] * 10000).where(out["股本億"] > 0)
        base = lots.where(lots > 0).fillna(estimate)
        ratio_sources = [("單日", "單日")] + [(f"{n}日", f"{n}日合計") for n in WINDOWS]
        for label, col in ratio_sources:
            out[f"{label}股本比"] = (pd.to_numeric(out[col], errors="coerce").astype("float64") / base).round(6)
        out["發行張數"] = lots   # 放在最後一欄，不影響前面欄位的位置
        missing = int(base.isna().sum())
        print(f"股本比：{len(out) - missing} 檔有基準資料（其中 {int(lots.where(lots > 0).notna().sum())} 檔用實際發行張數），{missing} 檔沒有（該檔股本比留空白）", flush=True)
    else:
        print("找不到 data/capital.csv，這次不計算股本比", flush=True)

    # 籌碼新高：把每天的主力買賣超一天一天加起來變成「累積籌碼線」，
    # 今天的累積值比前 N 個交易日的每一天都高 → 1，否則 0。空白的日子當作 0，不看有效天數。
    # 等價寫法：最近 1 天、2 天、…、N 天的合計全部大於 0（所以今天一定要是買超）。
    for n in NEWHIGH_WINDOWS:
        col = f"{n}日籌碼新高"
        if len(cols) < n:
            out[col] = pd.NA
            print(f"{col}需要至少 {n} 個交易日，目前只有 {len(cols)} 個，還要約 {n - len(cols)} 個交易日才會有數字", flush=True)
            continue
        sub = vals[cols[-n:]]
        newest_first = sub.fillna(0).to_numpy(dtype=float)[:, ::-1]       # 空白（沒成交或沒資料）一律當作 0，照樣計算
        flag = (newest_first.cumsum(axis=1) > 0).all(axis=1).astype(int)
        out[col] = pd.Series(flag, index=out.index).astype("Int64")
        print(f"{col}：{int((flag == 1).sum())} 檔創新高，{int((flag == 0).sum())} 檔沒有", flush=True)

    try:
        add_price_columns(out)
    except Exception as e:                       # 價量算不出來也要讓主力彙總照常輸出
        print(f"價量欄位這次沒算出來：{type(e).__name__}: {e}", flush=True)

    try:
        add_industry_columns(out)
    except Exception as e:                       # 產業算不出來也不影響其他欄位
        print(f"產業欄位這次沒加進去：{type(e).__name__}: {e}", flush=True)

    out.sort_values("代號").to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}：{len(out)} 檔，資料日 {latest}，視窗 {WINDOWS} 日", flush=True)


if __name__ == "__main__":
    main()
