"""美股「台灣相關」同題材自動配對。

讀 data/us/us_high.json、us_rs.json 每檔美股的題材（tg），換成台股同題材（data/themes.csv），
挑近 20 日平均成交額最大的 2 檔台股，寫進每列的 "ta" 欄位（頁面在沒有手動 tw 時才顯示）。
手動表 data/us/tw_supply.csv（供應鏈／同一家／同題材）優先；這裡永遠只產生「同題材」，不自動加供應鏈。
"""
import json
import os

import pandas as pd

US_FILES = ["data/us/us_high.json", "data/us/us_rs.json"]
TW_THEMES = "data/themes.csv"
TW_NAMES = "data/theme_user.csv"
PRICE = "data/price_{y}.csv"
PICK = 2

# 美股題材 → 台股題材（只放意思真的一樣的；沒有對應的台股題材就不配）
MAP = {
    "資安": "資安",
    "資料中心": "AI伺服器",
    "AI算力": "AI伺服器",
    "光通訊": "光通訊",
    "記憶體": "記憶體",
    "機器人": "機器人",
    "無人機": "無人機",
    "太空": "低軌衛星",
    "儲能電池": "儲能",
    "氫能": "氫能",
    "電動車": "電動車",
    "電網": "重電",
    "網通": "網通",
    "國防": "軍工",
}


def turnover():
    """台股近 20 個交易日平均成交金額（元）。"""
    import datetime
    y = datetime.date.today().year
    fs = [PRICE.format(y=y - 1), PRICE.format(y=y)]
    p = pd.concat([pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig") for f in fs if os.path.exists(f)])
    days = sorted(p["日期"].unique())[-20:]
    p = p[p["日期"].isin(days)]
    p["amt"] = pd.to_numeric(p["收"], errors="coerce") * pd.to_numeric(p["成交股數"], errors="coerce")
    return p.groupby("代號")["amt"].sum() / len(days)


def build():
    th = pd.read_csv(TW_THEMES, dtype=str, encoding="utf-8-sig")
    nm = pd.read_csv(TW_NAMES, dtype=str, encoding="utf-8-sig")
    name = dict(zip(nm["代號"], nm["名稱"]))
    amt = turnover()
    top = {}
    for us_t, tw_t in MAP.items():
        codes = [c for c in th.loc[th["題材"] == tw_t, "代號"].unique() if c in name and c in amt.index]
        codes.sort(key=lambda c: -amt[c])
        if codes:
            top[us_t] = (tw_t, codes[:PICK])
    return top, name


def main():
    top, name = build()
    for f in US_FILES:
        if not os.path.exists(f):
            continue
        d = json.load(open(f, encoding="utf-8"))
        n = 0

        def walk(o):
            nonlocal n
            if isinstance(o, dict):
                if "c" in o and "tg" in o:
                    o.pop("ta", None)
                    for t in (o.get("tg") or []):
                        if t in top:
                            tw_t, cs = top[t]
                            o["ta"] = {"s": " ".join(f"{name[c]}({c})" for c in cs), "t": "同題材",
                                       "w": f"自動配對：美股題材「{t}」→ 台股題材「{tw_t}」，取近20日成交額最大的 {len(cs)} 檔"}
                            n += 1
                            break
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(d)
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"{f}: 自動同題材 {n} 列", flush=True)
    for t, (tw_t, cs) in top.items():
        print(f"  {t} → {tw_t}: {' '.join(name[c] + '(' + c + ')' for c in cs)}")


if __name__ == "__main__":
    main()
