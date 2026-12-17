"""抓每檔股票的股本（實收資本額，換算成億元）→ data/capital.csv
來源：證交所「上市公司基本資料」、櫃買中心「上櫃公司基本資料」開放資料。
這支程式不會讓整個流程失敗：抓不到就保留舊檔，只印出提醒。
"""
import os
import re

import pandas as pd
import requests

OUT = "data/capital.csv"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
SOURCES = {
    "上市": ["https://openapi.twse.com.tw/v1/opendata/t187ap03_L"],
    "上櫃": [
        "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O",
        "https://openapi.tpex.org.tw/v1/mopsfin_t187ap03_O",
    ],
}
# 證交所的欄位是中文，櫃買中心的欄位是英文，兩種都認
CODE_KEYS = ["公司代號", "SecuritiesCompanyCode"]
CAP_KEYS = ["實收資本額", "Paidin.Capital.NTDollars"]


def to_float(x):
    try:
        return float(re.sub(r"[^\d.]", "", str(x)))
    except ValueError:
        return None


def fetch(urls):
    for u in urls:
        try:
            data = requests.get(u, headers=HEADERS, timeout=30).json()
            if isinstance(data, list) and data:
                return u, data
            print(f"  {u} 回傳內容不是清單或是空的", flush=True)
        except Exception as e:
            print(f"  {u} 失敗：{type(e).__name__}", flush=True)
    return None, []


def main():
    rows = []
    failed = []
    for label, urls in SOURCES.items():
        u, data = fetch(urls)
        if not data:
            print(f"{label}：取不到資料", flush=True)
            failed.append(label)
            continue
        code_key = next((k for k in CODE_KEYS if k in data[0]), None)
        cap_key = next((k for k in CAP_KEYS if k in data[0]), None)
        if not code_key or not cap_key:
            print(f"{label}：找不到代號或股本欄位，實際欄位有：{list(data[0].keys())}", flush=True)
            continue
        # 已發行普通股數：證交所是中文欄位（已發行普通股數或TDR原股發行股數），櫃買是 IssueShares
        shares_key = next((k for k in data[0] if k == "IssueShares" or "已發行普通股數" in k), None)
        if not shares_key:
            print(f"{label}：找不到已發行股數欄位，這個市場的股本比會改用「股本 ÷ 面額10元」估算", flush=True)
        n = 0
        for d in data:
            code = str(d.get(code_key, "")).strip()
            cap = to_float(d.get(cap_key))
            if re.fullmatch(r"\d{4}", code) and cap and cap > 0:
                shares = to_float(d.get(shares_key)) if shares_key else None
                lots = round(shares / 1000, 3) if shares and shares > 0 else None   # 1 張 = 1000 股
                rows.append((code, round(cap / 1e8, 4), lots))   # 實收資本額是「元」，除以 1 億 = 億元
                n += 1
        print(f"{label}：{n} 檔（來源 {u}）", flush=True)

    if not rows:
        print("沒有取得任何股本資料，保留舊檔（如果有的話）", flush=True)
        return
    df = pd.DataFrame(rows, columns=["代號", "股本億", "發行張數"]).drop_duplicates("代號")
    # 某個市場這次抓不到：舊檔裡那些股票照舊保留，不要整批消失（2026/12/17 櫃買抓失敗，上櫃 900 檔股本比變空白）
    if failed and os.path.exists(OUT):
        old = pd.read_csv(OUT, dtype={"代號": str}, encoding="utf-8-sig")
        keep = old[~old["代號"].isin(df["代號"])]
        if len(keep):
            df = pd.concat([df, keep[["代號", "股本億", "發行張數"]]], ignore_index=True)
            print(f"{'、'.join(failed)}這次抓不到，沿用舊檔的 {len(keep)} 檔", flush=True)
    have = df["發行張數"].notna()
    print(f"有發行張數的股票：{int(have.sum())} 檔", flush=True)
    if have.any():
        # 發行張數 × 1000 股 × 10 元 ≈ 股本；差很多代表面額不是 10 元（例如部分外國公司）或有特別股
        implied = df.loc[have, "發行張數"] * 1000 * 10 / (df.loc[have, "股本億"] * 1e8)
        odd = df.loc[have][(implied - 1).abs() > 0.05]
        print(f"面額可能不是 10 元（或有特別股）的股票：{len(odd)} 檔，例：{list(odd['代號'][:5])}", flush=True)
    med = df["股本億"].median()
    print(f"共 {len(df)} 檔，股本中位數 {med:.2f} 億", flush=True)
    if not (0.5 <= med <= 200):
        print("提醒：股本中位數看起來不合理，單位可能不是「元」，請檢查後再使用", flush=True)
    os.makedirs("data", exist_ok=True)
    df.sort_values("代號").to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:      # 股本是附加資訊，出錯也不要讓每日流程中斷
        print(f"capital.py 發生錯誤（已略過）：{type(e).__name__}: {e}", flush=True)
