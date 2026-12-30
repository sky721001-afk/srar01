"""題材表「營收創高」產業排行用的資料：data/rev_high.json。
讀 data/revenue_YYYY.csv（公開資訊觀測站月營收）＋ data/disp_sector.csv（官方產業別），不連網，幾秒跑完。
每檔上市、上櫃股票、最近 13 個月，各月「當月營收創幾個月新高」（定義同 revenue_summary.py：
  往前連續比自己低的月數 + 1；2013 年改合併營收、口徑有變的公司只拿 2012/01 起來比）。
網頁再依使用者填的 N 個月（或歷史）、最少家數，自己算各產業佔比、排名、連續幾個月在前十。
輸出：
  months  最近 13 個月（民國年月，舊→新，最後一個 = 最新月份）
  ind     官方產業別代碼 → 名稱
  s[代號] = [產業別代碼, n 列表, 歷史新高的月份位置列表, 最新月營收(億), 月增率, 年增率]
    n 列表：沒公布 = null；n 是負的 = 比資料裡這檔所有可比月份都高（|n| = 可比月數，至少 12 個月），
    真的看得到全部營收（上市櫃後每個月都有、口徑一致）才另外列在「歷史新高的月份位置」。
"""
import glob, json, os, re
from datetime import datetime, timezone, timedelta
import pandas as pd

IND = {"01": "水泥", "02": "食品", "03": "塑膠", "04": "紡織纖維", "05": "電機機械", "06": "電器電纜", "08": "玻璃陶瓷",
       "09": "造紙", "10": "鋼鐵", "11": "橡膠", "12": "汽車", "14": "建材營造", "15": "航運", "16": "觀光餐旅",
       "17": "金融保險", "18": "貿易百貨", "19": "綜合", "20": "其他", "21": "化學", "22": "生技醫療", "23": "油電燃氣",
       "24": "半導體", "25": "電腦及週邊", "26": "光電", "27": "通信網路", "28": "電子零組件", "29": "電子通路",
       "30": "資訊服務", "31": "其他電子", "32": "文化創意", "33": "農業科技", "34": "電子商務", "35": "綠能環保",
       "36": "數位雲端", "37": "運動休閒", "38": "居家生活", "80": "管理股票", "91": "存託憑證"}
NM = 13
IFRS = 10101


def prev(m, k=1):
    y, mo = divmod(m, 100)
    t = y * 12 + mo - 1 - k
    return (t // 12) * 100 + t % 12 + 1


def r2(x):
    try:
        return None if pd.isna(x) else round(float(x), 2)
    except Exception:
        return None


def main():
    paths = [p for p in glob.glob("data/revenue_*.csv") if re.fullmatch(r"revenue_\d{4}\.csv", os.path.basename(p))]
    df = pd.concat([pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig") for p in paths], ignore_index=True)
    df = df.dropna(subset=["資料年月", "代號", "營收"])
    df["資料年月"] = df["資料年月"].astype(int)
    df = df.drop_duplicates(["代號", "資料年月"], keep="last").sort_values(["代號", "資料年月"])
    start = int(df["資料年月"].min())
    sec = pd.read_csv("data/disp_sector.csv", dtype=str, encoding="utf-8-sig").set_index("代號")["產業別"].to_dict()
    same = set()
    if os.path.exists("data/revenue_basis.csv"):
        b = pd.read_csv("data/revenue_basis.csv", dtype={"代號": str}, encoding="utf-8-sig")
        same = set(b.loc[(b["比值"] - 1).abs() < 0.02, "代號"])
    df = df[df["代號"].isin(sec)]
    last = int(df["資料年月"].max())
    months = [prev(last, k) for k in range(NM - 1, -1, -1)]
    S = {}
    for code, g in df.groupby("代號", sort=True):
        first = int(g["資料年月"].iloc[0])
        full = code in same or first >= IFRS
        if not full:
            g = g[g["資料年月"] >= IFRS]
        if g.empty or int(g["資料年月"].iloc[-1]) < months[0]:
            continue
        ym = g["資料年月"].tolist()
        rv = g["營收"].tolist()
        pos = {m: i for i, m in enumerate(ym)}
        ns, ah = [], []
        for m in months:
            i = pos.get(m)
            if i is None:
                ns.append(None); continue
            v, n = rv[i], 1
            for j in range(i - 1, -1, -1):
                if rv[j] < v:
                    n += 1
                else:
                    break
            top = n == i + 1 and i + 1 >= 12
            ns.append(-n if top else n)
            if top and full and first > start:
                ah.append(len(ns) - 1)
        r = g.iloc[-1]
        latest = int(r["資料年月"]) == last
        S[code] = [sec[code], ns, ah, round(float(r["營收"]) / 1e5, 2) if latest else None,
                   r2(r.get("月增率")) if latest else None, r2(r.get("年增率")) if latest else None]
    tw = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    out = {"months": months, "upd": tw, "ind": IND, "s": S}
    with open("data/rev_high.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    rep = sum(1 for v in S.values() if v[1][-1] is not None)
    print(f"完成：{len(S)} 檔；最新 {last}，已公布 {rep}；檔案 {os.path.getsize('data/rev_high.json')//1024} KB")


if __name__ == "__main__":
    main()
