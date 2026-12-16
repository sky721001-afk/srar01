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
"""
import json, math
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
    b = pd.read_csv("data/cb_summary.csv", dtype={"債券代號": str, "股票代號": str}, encoding="utf-8-sig")
    n = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, encoding="utf-8-sig").drop_duplicates("代號", keep="last").set_index("代號")

    day = b["CB行情日"].dropna().max()
    b = b[b["CB行情日"] == day].copy()           # 只留最新一天有行情的 CB

    s = b["股票代號"]
    b["股名"] = s.map(n["名稱"])
    b["產業"] = s.map(n["主產業"])
    b["主20"] = (pd.to_numeric(s.map(n["20日股本比"]), errors="coerce") * 100).round(2)
    close = pd.to_numeric(s.map(n["收盤價"]), errors="coerce")
    hi100 = pd.to_numeric(s.map(n["近100日最高收盤"]), errors="coerce")
    b["離100高"] = ((close / hi100 - 1) * 100).round(1)

    pin = b["價內外"].between(PIN_LO, PIN_HI)
    new20 = b[pin & (b["創20日新高"] == 1) & (b["CB成交量"] > 30)].sort_values("量比", ascending=False)
    volup = b[pin & (b["CB成交量"] > b["近5日均量"]) & (b["近5日均量"] >= 50)].sort_values("量比", ascending=False)

    COLS = {"債券代號": "id", "債券名稱": "name", "股票代號": "code", "股名": "stock", "產業": "ind",
            "CB收盤": "close", "CB漲跌幅": "chg", "CB成交量": "vol", "近5日均量": "avg5", "量比": "vr",
            "股價": "px", "轉換價": "conv", "餘額張數": "bal", "餘額比例": "balpct", "溢價率": "prem", "價內外": "pin",
            "閉鎖期剩餘天數": "lock", "到期日": "mature", "到期剩餘天數": "days", "最新賣回日": "put", "賣回剩餘天數": "putdays",
            "主20": "z20", "近10日融資增減": "m10", "近10日融券增減": "s10", "券資比": "sm", "離100高": "off100"}
    rows = []
    for _, r in b.iterrows():
        rows.append({k: clean(r[c]) for c, k in COLS.items()})

    out = {
        "date": day,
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
