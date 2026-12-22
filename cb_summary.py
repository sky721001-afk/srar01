"""CB 每檔彙總：一檔 CB 一列，輸出 data/cb_summary.csv。
資料來源：data/cb_base.csv（統一清單）＋ data/cb_price_YYYY.csv（CB 每日行情）＋ data/price_YYYY.csv（股票收盤）。
溢價率用「同一天」的 CB 收盤與股票收盤算，不會有盤後 CB 價配盤中股價的誤差。
  轉換價值 = 股價 ÷ 轉換價 × 100
  溢價率(%) = CB收盤 ÷ 轉換價值 − 1
  價內外(%) = 股價 ÷ 轉換價 − 1      （正＝價內，負＝價外）
  閉鎖期剩餘天數 = 發行日 + 3 個月 − 今天（≤0 顯示 0，代表已過）
  到期剩餘天數 = 到期日 − 今天
策略欄位（用每檔 CB 自己的行情歷史算）：
  已有行情天數   這檔 CB 目前有幾筆行情
  近20日最高收盤 最近 20 筆行情的最高收盤（含最新一天）；不足 20 筆留空
  創20日新高     最新收盤 ≥ 近20日最高收盤 → 1，否則 0；資料不足 20 筆、或這檔最新行情不是全市場最新一天 → 留空
  近5日均量      最新一天「之前」5 筆行情的平均成交量（不含最新一天）；不足 5 筆留空
  量比           最新成交量 ÷ 近5日均量；均量為 0 或留空時留空
融資融券欄位（讀 data/margin_YYYYMM.csv，用「全市場最近 10 個交易日」算，沒有紀錄的日子當 0）：
  近10日融資增減  這檔股票最近 10 個交易日融資增減（張）加總；這檔完全沒有融資融券紀錄 → 留空
  近10日融券增減  同上，融券
  券資比          最新一個交易日的券資比（%，已是 6.1 這種數字）；那天沒紀錄 → 留空
"""
import glob, os, re
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd

OUT = "data/cb_summary.csv"


def read_years(prefix, **kw):
    paths = sorted(p for p in glob.glob(f"data/{prefix}_*.csv")
                   if re.fullmatch(prefix + r"_\d{4}\.csv", os.path.basename(p)))
    if not paths:
        return None
    return pd.concat([pd.read_csv(p, encoding="utf-8-sig", **kw) for p in paths], ignore_index=True)


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip().replace({"-": None, "nan": None, "": None}), errors="coerce")


def margin_10d(n=10):
    """回傳 (近 n 個交易日融資/融券增減加總表, 使用的日期清單)；沒有資料檔就回傳 (None, [])。"""
    paths = sorted(p for p in glob.glob("data/margin_*.csv") if re.fullmatch(r"margin_\d{6}\.csv", os.path.basename(p)))
    if not paths:
        return None, []
    m = pd.concat([pd.read_csv(p, encoding="utf-8-sig", dtype={"代號": str, "日期": str},
                               usecols=["日期", "代號", "融資增減", "融券增減", "券資比"]) for p in paths], ignore_index=True)
    days = sorted(m["日期"].dropna().unique())[-n:]
    w = m[m["日期"].isin(days)].groupby("代號")[["融資增減", "融券增減"]].sum()
    w = w.reindex(sorted(set(m["代號"]))).fillna(0)          # 有紀錄但這 10 天都沒動 → 0
    last = m[m["日期"] == days[-1]].drop_duplicates("代號", keep="last").set_index("代號")["券資比"]
    w["券資比"] = last.reindex(w.index)                      # 最新一個交易日的券資比（%）；那天沒紀錄 → 空
    return w, days


def main():
    today = pd.Timestamp((datetime.now(timezone.utc) + timedelta(hours=8)).date())
    base = pd.read_csv("data/cb_base.csv", dtype=str, encoding="utf-8-sig")
    cbp = read_years("cb_price", dtype={"債券代號": str})
    stk = read_years("price", dtype={"代號": str})
    if cbp is None or stk is None:
        raise SystemExit("缺 cb_price 或 price 檔，這次不產生 CB 彙總")

    EN = {"最新賣回日": "latest_sale_date", "最新賣回價": "latest_sale_price", "強制贖回日": "mandatory_redemption_date"}   # 統一接口的英文欄位名（舊清單還沒改成中文時用）

    def col(name):
        """先找中文欄位，找不到再找英文名，都沒有就回傳空值，不讓整支程式掛掉。"""
        for k in (name, EN.get(name)):
            if k and k in base.columns:
                return base[k]
        return pd.Series([None] * len(base), index=base.index, dtype="object")

    b = pd.DataFrame({
        "債券代號": base["債券代號"].str.strip(),
        "債券名稱": base["標的債券"],
        "股票代號": base["轉換標的代碼"].str.strip(),
        "發行日": pd.to_datetime(base["發行日期"], errors="coerce"),
        "到期日": pd.to_datetime(base["到期日"], errors="coerce"),
        "轉換價": num(base["轉換價格"]),
        "餘額張數": num(base["流通餘額(張數)"]),
        "餘額比例": num(base["餘額比例"]),
        "最新賣回日": pd.to_datetime(col("最新賣回日"), errors="coerce"),
        "最新賣回價": num(col("最新賣回價")),
        "強制贖回日": pd.to_datetime(col("強制贖回日"), errors="coerce"),
    })

    # 每檔 CB 取最新一筆行情
    cbp["日期"] = pd.to_datetime(cbp["日期"])
    last = cbp.sort_values("日期").groupby("債券代號").tail(1)[["債券代號", "日期", "收", "量", "漲跌幅"]]
    last = last.rename(columns={"日期": "CB行情日", "收": "CB收盤", "量": "CB成交量", "漲跌幅": "CB漲跌幅"})
    b = b.merge(last, on="債券代號", how="left")

    # 策略欄位：每檔 CB 一筆一筆往回看
    cbp["收"] = pd.to_numeric(cbp["收"], errors="coerce")
    cbp["量"] = pd.to_numeric(cbp["量"], errors="coerce")
    latest_day = cbp["日期"].max()
    rows = []
    for code, g in cbp.dropna(subset=["收"]).drop_duplicates(["債券代號", "日期"], keep="last").sort_values("日期").groupby("債券代號"):
        n = len(g)
        r = {"債券代號": code, "已有行情天數": n}
        fresh = g["日期"].iloc[-1] == latest_day          # 這檔在全市場最新一天有行情才算
        if n >= 20:
            hi = g["收"].iloc[-20:].max()
            r["近20日最高收盤"] = hi
            if fresh:
                r["創20日新高"] = int(g["收"].iloc[-1] >= hi)
            # 12/22 使用者：近20日創高紀錄（CB 自己的收盤，不是母股）：最近 20 個交易日裡，哪幾天收盤創 20 日新高
            rm = g["收"].rolling(20, min_periods=20).max()
            hit = (g["收"] >= rm) & rm.notna()
            last20 = hit.iloc[-20:]
            r["近20日創高"] = int(last20.sum())
            r["創高序列"] = "".join("1" if h else "0" for h in last20)   # 由舊到新，最後一位 = 最新一天
            r["創高日"] = " ".join(d.strftime("%m/%d") for d, h in zip(g["日期"].iloc[-20:], last20) if h)
        # 12/22 盤中用：明天（盤中）算 20 日新高、5 日均量要用的門檻（只用已收盤的日子）
        if n >= 19:
            r["前19日最高"] = g["收"].iloc[-19:].max()
        if n >= 5:
            r["盤中5日均量"] = round(g["量"].iloc[-5:].mean(), 1)
        if n >= 6:
            avg5 = g["量"].iloc[-6:-1].mean()
            r["近5日均量"] = round(avg5, 1)
            if fresh and avg5 and avg5 > 0 and pd.notna(g["量"].iloc[-1]):
                r["量比"] = round(g["量"].iloc[-1] / avg5, 2)
        rows.append(r)
    b = b.merge(pd.DataFrame(rows), on="債券代號", how="left")
    b["已有行情天數"] = b["已有行情天數"].fillna(0).astype(int)
    b["創20日新高"] = b["創20日新高"].astype("Int64")

    # 股票收盤：同一天；沒有同一天就留空（避免日期不同步算出錯誤溢價）
    stk["日期"] = pd.to_datetime(stk["日期"])
    s = stk[["日期", "代號", "收"]].rename(columns={"代號": "股票代號", "收": "股價", "日期": "CB行情日"})
    s = s.drop_duplicates(["CB行情日", "股票代號"], keep="last")
    b = b.merge(s, on=["CB行情日", "股票代號"], how="left")

    b["轉換價值"] = (b["股價"] / b["轉換價"] * 100).round(2)
    b["溢價率"] = ((b["CB收盤"] / b["轉換價值"] - 1) * 100).round(2)
    b["價內外"] = ((b["股價"] / b["轉換價"] - 1) * 100).round(2)
    lock_end = b["發行日"].apply(lambda d: d + pd.DateOffset(months=3) if pd.notna(d) else pd.NaT)
    b["閉鎖期剩餘天數"] = (lock_end - today).dt.days.clip(lower=0)
    b["到期剩餘天數"] = (b["到期日"] - today).dt.days
    b["賣回剩餘天數"] = (b["最新賣回日"] - today).dt.days

    w, mdays = margin_10d(10)
    if w is None:
        b["近10日融資增減"] = pd.NA
        b["近10日融券增減"] = pd.NA
        b["券資比"] = pd.NA
    else:
        b["近10日融資增減"] = b["股票代號"].map(w["融資增減"]).round().astype("Int64")
        b["近10日融券增減"] = b["股票代號"].map(w["融券增減"]).round().astype("Int64")
        b["券資比"] = pd.to_numeric(b["股票代號"].map(w["券資比"]), errors="coerce").round(2)
        print(f"融資融券：用 {mdays[0]} ~ {mdays[-1]} 共 {len(mdays)} 個交易日；有數字 {b['近10日融資增減'].notna().sum()} 檔 CB", flush=True)

    for c in ["發行日", "到期日", "最新賣回日", "強制贖回日", "CB行情日"]:
        b[c] = b[c].dt.strftime("%Y/%m/%d")
    b["CB成交量"] = b["CB成交量"].astype("Int64")
    cols = ["債券代號", "債券名稱", "股票代號", "CB行情日", "CB收盤", "CB漲跌幅", "CB成交量",
            "股價", "轉換價", "轉換價值", "溢價率", "價內外", "餘額張數", "餘額比例",
            "發行日", "閉鎖期剩餘天數", "到期日", "到期剩餘天數", "最新賣回日", "賣回剩餘天數", "最新賣回價", "強制贖回日",
            "已有行情天數", "近20日最高收盤", "創20日新高", "近20日創高", "創高日", "創高序列", "前19日最高", "盤中5日均量", "近5日均量", "量比", "近10日融資增減", "近10日融券增減", "券資比"]
    b = b[cols].sort_values(["股票代號", "債券代號"])
    b.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}：{len(b)} 檔 CB；有算出溢價率 {b['溢價率'].notna().sum()} 檔；"
          f"行情日 {b['CB行情日'].dropna().max()}", flush=True)
    miss = b[b["CB收盤"].notna() & b["股價"].isna()]
    if len(miss):
        print(f"⚠ {len(miss)} 檔 CB 當天找不到同日股票收盤（溢價率留空），例：{', '.join(miss['債券名稱'].head(5))}", flush=True)


if __name__ == "__main__":
    main()
