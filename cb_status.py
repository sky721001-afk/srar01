"""CB 歷史匯入進度：哪些 CB 已經有完整歷史、哪些還沒上傳。
讀 data/cb_base.csv（目前所有 CB）和 data/cb_price_YYYY.csv（行情），輸出：
  data/cb_import_status.csv   每檔 CB 一列：債券代號、債券名稱、標的、發行日、最早行情日、最新行情日、筆數、狀態
  並在 log 印出「還沒上傳」的清單（代號 名稱 發行日）。
另外檢查「中間缺漏」：同一檔相鄰兩筆行情相隔超過 20 天 → 疑似中間缺漏（匯出檔日期範圍沒接上）。
判斷方式：最早行情日 距離 發行日 在 14 天內 → 已有完整歷史；更晚 → 只有每日抓的（歷史還沒上傳）；完全沒有行情 → 沒有資料。
"""
import glob
import pandas as pd

GAP_DAYS = 20     # 相鄰兩筆行情相隔超過幾天，視為中間缺漏（冷門 CB 偶爾沒成交，所以抓寬一點）
GRACE_DAYS = 14   # 發行日到第一天有成交，最多容許幾天（掛牌、休假）


def main():
    base = pd.read_csv("data/cb_base.csv", dtype=str, encoding="utf-8-sig")
    base["發行日"] = pd.to_datetime(base["發行日期"], errors="coerce")
    frames = []
    for p in sorted(glob.glob("data/cb_price_*.csv")):
        frames.append(pd.read_csv(p, dtype={"債券代號": str}, encoding="utf-8-sig", usecols=["日期", "債券代號"]))
    px = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["日期", "債券代號"])
    px["日期"] = pd.to_datetime(px["日期"], errors="coerce")
    g = px.groupby("債券代號")["日期"].agg(最早行情日="min", 最新行情日="max", 筆數="count")
    px = px.dropna(subset=["日期"]).sort_values(["債券代號", "日期"])
    px["相隔"] = px.groupby("債券代號")["日期"].diff().dt.days
    gp = px.groupby("債券代號")["相隔"].max()
    out = base[["債券代號", "標的債券", "轉換標的代碼", "發行日"]].copy()
    out = out.join(g, on="債券代號").join(gp.rename("最大相隔天數"), on="債券代號")
    def status(r):
        if pd.isna(r["最早行情日"]):
            return "沒有行情"
        if pd.notna(r["發行日"]) and (r["最早行情日"] - r["發行日"]).days > GRACE_DAYS:
            return "歷史未上傳"
        if pd.notna(r["最大相隔天數"]) and r["最大相隔天數"] > GAP_DAYS:
            return "疑似中間缺漏"
        return "已有完整歷史"
    out["筆數"] = out["筆數"].fillna(0).astype(int)
    out["狀態"] = out.apply(status, axis=1)
    for c in ["發行日", "最早行情日", "最新行情日"]:
        out[c] = out[c].dt.strftime("%Y/%m/%d")
    out = out.rename(columns={"標的債券": "債券名稱", "轉換標的代碼": "標的"})
    out = out.sort_values(["狀態", "發行日"], ascending=[False, True])
    out.to_csv("data/cb_import_status.csv", index=False, encoding="utf-8-sig")
    n = out["狀態"].value_counts()
    done, todo = int(n.get("已有完整歷史", 0)), int(n.get("歷史未上傳", 0)) + int(n.get("沒有行情", 0)) + int(n.get("疑似中間缺漏", 0))
    print(f"CB 歷史匯入進度：共 {len(out)} 檔，已有完整歷史 {done} 檔，還沒上傳 {todo} 檔", flush=True)
    miss = out[out["狀態"] != "已有完整歷史"]
    if len(miss):
        print("還沒上傳的 CB（代號 名稱 發行日 目前最早行情日）：", flush=True)
        for _, r in miss.iterrows():
            print(f"  {r['債券代號']} {r['債券名稱']}  發行 {r['發行日']}  現有最早 {r['最早行情日']}  最大空窗 {r['最大相隔天數']} 天  [{r['狀態']}]", flush=True)


if __name__ == "__main__":
    main()
