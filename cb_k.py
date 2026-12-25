"""CB 自己的日K（CB專區點「CB」標籤打開的K線圖用）

讀 data/cb_price_YYYY.csv（櫃買中心 CB 每日行情，cb.py 每天存的），
替 data/cb_web.json 裡每一檔 CB 寫一個小檔 data/cb_k/<債券代號>.json：
  {"id":..., "name":..., "k":[[日期YYYYMMDD, 開, 高, 低, 收, 量], ...]}
網頁點哪一檔才讀哪一檔，很快。已經不在清單裡的舊檔會刪掉。
"""
import glob, json, os
import pandas as pd

OUT = "data/cb_k"

def main():
    web = json.load(open("data/cb_web.json", encoding="utf-8"))
    ids = {r["id"]: r["name"] for r in web["rows"]}
    fs = sorted(glob.glob("data/cb_price_[0-9][0-9][0-9][0-9].csv"))
    d = pd.concat([pd.read_csv(f, dtype={"債券代號": str}, encoding="utf-8-sig") for f in fs], ignore_index=True)
    d = d[d["債券代號"].isin(ids)]
    for c in ["開", "高", "低", "收", "量"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["收"]).drop_duplicates(["債券代號", "日期"], keep="last").sort_values(["債券代號", "日期"])
    os.makedirs(OUT, exist_ok=True)
    n = 0
    for cid, g in d.groupby("債券代號"):
        k = []
        for r in g.itertuples(index=False):
            c = float(r.收)
            o = float(r.開) if r.開 == r.開 and r.開 > 0 else c
            h = float(r.高) if r.高 == r.高 and r.高 > 0 else max(o, c)
            l = float(r.低) if r.低 == r.低 and r.低 > 0 else min(o, c)
            v = int(r.量) if r.量 == r.量 else 0
            k.append([int(str(r.日期).replace("/", "")), o, h, l, c, v])
        with open(f"{OUT}/{cid}.json", "w", encoding="utf-8") as f:
            json.dump({"id": cid, "name": ids[cid], "k": k}, f, ensure_ascii=False, separators=(",", ":"))
        n += 1
    for p in glob.glob(f"{OUT}/*.json"):
        if os.path.basename(p)[:-5] not in ids:
            os.remove(p)
    print(f"已寫入 {OUT}：{n} 檔 CB 日K（行情日 {web['date']}）")

if __name__ == "__main__":
    main()
