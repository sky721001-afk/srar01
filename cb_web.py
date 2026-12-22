"""網頁 CB專區用的資料：把 data/cb_summary.csv 和 data/netbuy_summary.csv 合成一個小 JSON，網頁打開就能直接畫，不用在瀏覽器裡算。
輸出 data/cb_web.json：
  date        CB 行情日（全市場最新一天）
  netbuy_date 主力資料日（netbuy_summary 的資料日）
  margin_note 融資融券用的天數說明
  rows        每檔 CB 一列（只放有行情的），欄位見 COLS
  new20       CB創20日新高 的債券代號清單：創20日新高=1、成交量>30張、價內外 −20~+15
  volup       CB量增排行 的債券代號清單：成交量>近5日均量、近5日均量≥50張、價內外 −20~+15，依量比由大到小
數字全是一般數字（6.1 代表 6.1%，不是 0.061）。
  主20     = 近20日主力買賣超合計 ÷ 發行張數 × 100（netbuy_summary 的 20日股本比 × 100）
  離100高  = 收盤 ÷ 近100日最高收盤 − 1，× 100
總表用的欄位（和 Excel CB選股一樣的算法）：
  一年後   發行日到今天已滿一年 → 1
  剩一年   到期剩餘天數 ≤ 365 → 1
  內部人   最近 3 個月內部人統計買賣超合計（張，data/insider_YYYY.csv）；0 留空
  設質12   最近 12 個月內部人設質合計（張）；0 留空
  營收創高 data/revenue_summary.csv 的創高月數（1 代表沒創高，留空）
  被投資   data/relations_summary.csv
標籤（股名下面）：
  tag   產業標籤：這檔所屬產業裡今天熱度排名最前面的那個（heat.py）；都沒排名就用主產業
  heat  那個產業今天的熱度排名（照今天創100日新高家數排，同 Excel；沒有創高資料時改用漲停家數）；heat_date 是排名用的日期
  conf  這檔近期的法說會日期清單（data/conference.csv，conference.py 每天抓）；網頁拿來跟今天比，標「今日法說」
putpx 最新賣回價；call 強制贖回日（公司行使贖回權、提前收回，收回後終止櫃買交易；來源同 cb_base 的統一證券 CB 資料）。
rows 放 cb_summary 的全部 CB；qd 是這檔最新行情日（不是全市場最新一天時，網頁會標灰）。
"""
import glob, json, math, os, re
from datetime import datetime, timedelta, timezone
import pandas as pd

OUT = "data/cb_web.json"
PIN_LO, PIN_HI = -20, 15


def clean(v):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, float):
        if math.isinf(v):
            return None
        return round(v, 2)
    if hasattr(v, "item"):
        v = v.item()
        return round(v, 2) if isinstance(v, float) else v
    return v


def main():
    b = pd.read_csv("data/cb_summary.csv", dtype={"債券代號": str, "股票代號": str, "創高序列": str}, encoding="utf-8-sig")
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")

    day = b["CB行情日"].dropna().max()
    today = pd.Timestamp((datetime.now(timezone.utc) + timedelta(hours=8)).date())
    b["一年後"] = (pd.to_datetime(b["發行日"], errors="coerce") + pd.DateOffset(years=1) <= today).astype(int)
    b["剩一年"] = (b["到期剩餘天數"] <= 365).astype(int)

    s = b["股票代號"]
    b["股名"] = s.map(n["名稱"])
    b["產業"] = s.map(n["主產業"])
    b["主20"] = (pd.to_numeric(s.map(n["20日股本比"]), errors="coerce") * 100).round(2)
    close = pd.to_numeric(s.map(n["收盤價"]), errors="coerce")
    hi100 = pd.to_numeric(s.map(n["近100日最高收盤"]), errors="coerce")
    b["離100高"] = ((close / hi100 - 1) * 100).round(1)

    # 內部人 3 個月、設質 12 個月
    ins = [p for p in glob.glob("data/insider_*.csv") if re.fullmatch(r"insider_\d{4}\.csv", os.path.basename(p))]
    ins_month = None
    if ins:
        d = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in ins], ignore_index=True)
        ms = sorted(d["資料年月"].dropna().unique())
        ins_month = int(ms[-1])
        i3 = d[d["資料年月"].isin(ms[-3:])].groupby("代號")["統計買賣超"].sum().round()
        p12 = d[d["資料年月"].isin(ms[-12:])].groupby("代號")["設質"].sum().round()
        b["內部人"] = s.map(i3).where(lambda x: x != 0)
        b["設質12"] = s.map(p12).where(lambda x: x != 0)
    else:
        b["內部人"] = None
        b["設質12"] = None
    rev = pd.read_csv("data/revenue_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    b["營收創高"] = s.map(rev["創高月數"]).where(lambda x: x > 1)
    rel = pd.read_csv("data/relations_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")
    b["被投資"] = s.map(rel["被投資"])

    # 產業標籤 + 熱度排名
    heat_date = None
    try:
        import heat
        g, tag, heat_date = heat.build()
        g.to_csv(heat.OUT, index=False, encoding="utf-8-sig")
        b["tag"] = s.map(lambda c: tag.get(c, (None, None))[0])
        b["heat"] = s.map(lambda c: tag.get(c, (None, None))[1])
    except Exception as e:
        print(f"產業熱度這次沒算：{type(e).__name__}: {e}", flush=True)
        b["tag"], b["heat"] = b["產業"], None
    # 法說會：今天往前 3 天到往後 30 天
    conf = {}
    if os.path.exists("data/conference.csv"):
        c = pd.read_csv("data/conference.csv", dtype={"代號": str}, encoding="utf-8-sig")
        lo = (today - pd.Timedelta(days=3)).strftime("%Y/%m/%d")
        hi = (today + pd.Timedelta(days=30)).strftime("%Y/%m/%d")
        c = c[(c["日期"] >= lo) & (c["日期"] <= hi)]
        conf = c.groupby("代號")["日期"].apply(lambda x: sorted(set(x))).to_dict()
    b["conf"] = s.map(lambda c: conf.get(c))

    live = b["CB行情日"] == day
    # 12/19 使用者：準備下市的 CB（公司公告強制贖回、提前收回）任何策略都不要標；只排除那一檔 CB，同公司其他 CB 照常
    called = b["強制贖回日"].fillna("").astype(str).str.strip() != "" if "強制贖回日" in b else False
    pin = live & ~called & b["價內外"].between(PIN_LO, PIN_HI)
    new20 = b[pin & (b["創20日新高"] == 1) & (b["CB成交量"] > 30)].sort_values("量比", ascending=False)
    volup = b[pin & (b["CB成交量"] > b["近5日均量"]) & (b["近5日均量"] >= 50)].sort_values("量比", ascending=False)

    COLS = {"債券代號": "id", "債券名稱": "name", "股票代號": "code", "股名": "stock", "產業": "ind",
            "CB收盤": "close", "CB漲跌幅": "chg", "CB成交量": "vol", "近5日均量": "avg5", "量比": "vr",
            "股價": "px", "轉換價": "conv", "餘額張數": "bal", "餘額比例": "balpct", "溢價率": "prem", "價內外": "pin",
            "閉鎖期剩餘天數": "lock", "到期日": "mature", "到期剩餘天數": "days", "最新賣回日": "put", "賣回剩餘天數": "putdays", "最新賣回價": "putpx", "強制贖回日": "call", "近20日創高": "h20", "創高日": "h20d", "創高序列": "h20s", "前19日最高": "hi19", "盤中5日均量": "avg5n",
            "主20": "z20", "近10日融資增減": "m10", "近10日融券增減": "s10", "券資比": "sm", "離100高": "off100",
            "CB行情日": "qd", "發行日": "issue", "一年後": "y1", "剩一年": "left1", "內部人": "ins3", "設質12": "pl12",
            "營收創高": "revhi", "被投資": "inv",
            "tag": "tag", "heat": "heat", "conf": "conf"}
    rows = []
    for _, r in b.iterrows():
        rows.append({k: clean(r[c]) for c, k in COLS.items()})

    out = {
        "date": day,
        "insider_month": ins_month,
        "revenue_month": clean(rev["最新月份"].dropna().max()),
        "rev_ath": sorted(str(c) for c in rev.index[rev["歷史新高"].fillna(0).astype(int) == 1]) if "歷史新高" in rev else [],
        "heat_date": heat_date,
        "netbuy_date": clean(n["資料日"].dropna().max()) if "資料日" in n else None,
        "rows": rows,
        "new20": new20["債券代號"].tolist(),
        "volup": volup["債券代號"].tolist(),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"已寫入 {OUT}：行情日 {day}，{len(rows)} 檔 CB；創20日新高 {len(new20)} 檔：{'、'.join(new20['債券名稱'])}；"
          f"量增 {len(volup)} 檔：{'、'.join(volup['債券名稱'])}", flush=True)


if __name__ == "__main__":
    main()
