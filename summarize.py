"""把每日主力淨買超（data/主力淨買超.csv）彙總成 5 日、10 日、20 日合計，輸出 data/netbuy_summary.csv。
Excel 策略表只要讀這一份小檔案，不用自己算。
"""
import os

import numpy as np
import pandas as pd

SRC = "data/主力淨買超.csv"
CAPITAL = "data/capital.csv"   # 代號、股本億（由 capital.py 產生，沒有這個檔案就不算股本比）
OUT = "data/netbuy_summary.csv"
WINDOWS = [5, 10, 20, 60]   # 短、中、長線籌碼：單日 + 5／10／20／60 日
NEWHIGH_WINDOWS = [20]   # 籌碼創幾日新高。之後想加半年（約 120 個交易日）就改成 [20, 120]
MIN_COVER = 0.8         # 最新一天至少要有「近期最多檔數」的 80% 股票有資料，才當成完整的一天


def main():
    df = pd.read_csv(SRC, dtype={"代號": str}, encoding="utf-8-sig")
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
            out[f"{n}日有效天數"] = pd.NA
            print(f"{n} 日需要至少 {n} 個交易日，目前只有 {len(cols)} 個，還要約 {n - len(cols)} 個交易日才會有數字", flush=True)
            continue
        sub = vals[cols[-n:]]
        out[f"{n}日合計"] = sub.sum(axis=1, min_count=1)      # 整段都沒資料就留空白
        out[f"{n}日有效天數"] = sub.notna().sum(axis=1)       # 這段期間實際有幾天有資料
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
    # 今天的累積值比前 N 個交易日的每一天都高 → 1，否則 0。
    # 等價寫法：最近 1 天、2 天、…、N 天的合計全部大於 0（所以今天一定要是買超）。
    for n in NEWHIGH_WINDOWS:
        col = f"{n}日籌碼新高"
        if len(cols) < n:
            out[col] = pd.NA
            print(f"{col}需要至少 {n} 個交易日，目前只有 {len(cols)} 個，還要約 {n - len(cols)} 個交易日才會有數字", flush=True)
            continue
        sub = vals[cols[-n:]]
        newest_first = sub.fillna(0).to_numpy(dtype=float)[:, ::-1]       # 沒資料的日子當作沒有變動
        all_positive = (newest_first.cumsum(axis=1) > 0).all(axis=1)
        enough = sub.notna().sum(axis=1).to_numpy() >= np.ceil(n * MIN_COVER)   # 有效天數不夠不判斷
        today_ok = sub.iloc[:, -1].notna().to_numpy()                         # 今天要有資料
        flag = np.where(enough & today_ok, all_positive.astype(int), -1)
        out[col] = pd.Series(flag, index=out.index).replace(-1, pd.NA).astype("Int64")
        print(f"{col}：{int((flag == 1).sum())} 檔創新高，{int((flag == 0).sum())} 檔沒有，{int((flag == -1).sum())} 檔資料不足（留空白）", flush=True)

    out.sort_values("代號").to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}：{len(out)} 檔，資料日 {latest}，視窗 {WINDOWS} 日", flush=True)


if __name__ == "__main__":
    main()
