"""更新 CB 清單：向統一證券 CBAS 的資料接口（GetIssuedCBSchedule）要已發行 CB 資料，存成 data/cb_base.csv。
cb.py（每日行情）會讀這份清單，所以新發行的 CB 一天內就會被納入，不用再手動下載 Excel。
- 欄位名稱沿用你原本 Excel 的中文欄名；接口多出來的欄位用原本的英文名稱附在後面，不丟資料。
- 抓失敗、回應不對、檔數太少，都不會覆蓋舊的 cb_base.csv（舊清單繼續用，cb.py 會提醒清單太舊）。
"""
import os
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

URL = "https://cbas16889.pscnet.com.tw/api/CbasQuote/GetIssuedCBSchedule"   # 網址若改版，到統一頁面 F12 → Network 重新找
REFERER = "https://cbas16889.pscnet.com.tw/marketInfo/issued"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Accept": "application/json, text/plain, */*",
    "Referer": REFERER,
}
OUT = "data/cb_base.csv"
RAW_OUT = "data/cb_list_raw.csv"
MIN_COUNT = 200          # 檔數少於這個就當作回應不對，不覆蓋舊檔（目前約 388 檔）
TIMEOUT = 60
RETRIES = 3

# 接口欄位 → 你原本 Excel 的中文欄名（只列出確定的；沒列到的欄位會用英文原名附在後面）
RENAME = {
    "bond_code": "債券代號",
    "underlying_bond": "標的債券",
    "issue_date": "發行日期",
    "expiry_date": "到期日",
    "circulation": "發行量(億)",
    "circulating_balance": "流通餘額(張數)",
    "balance_ratio": "餘額比例",
    "tcri": "TCRI",
    "guarantee_situation": "擔保情形",
    "conversion_price": "轉換價格",
    "convert_target_code": "轉換標的代碼",
    "underlying_stock_market_price": "標的股票市價",
    "underlying_stock_historical_volatility": "標的股票歷史波動率(65D)",
    "convertible_bond_market_price": "可轉債市價",
    "average_daily_volume_of_convertible_bonds_5d": "可轉債日均量(5D)",
    "average_daily_volume_of_convertible_bonds_20d": "可轉債日均量(20D)",
    "convertible_bond_turnover": "可轉債成交量",
    "conversion_ratio": "轉換比例",
    "conversion_value": "轉換價值",
    "the_degree_of_price_inside_and_outside": "價內外程度",
    "premium_rate": "溢(折)價率",
    "latest_sale_date": "最新賣回日",
    "latest_sale_price": "最新賣回價",
    "period": "期間",
    "sell_back_yield": "賣回收益率",
    "ten_percent_interest_tax_deduction": "扣10%利息所得稅",
    "stop_conversion_date": "停止轉換起日",
    "stop_converting_until_date": "停止轉換迄日",
    "mandatory_redemption_date": "強制贖回日",
    "reset_conversion_price": "重設轉換價(反稀釋)",
    "reset_conversion_day": "重設轉換日",
    "reset_price": "重設價格",
    "create_date": "統一資料時間",
}


def today_tw():
    return datetime.now(timezone(timedelta(hours=8))).date()


def fetch():
    last = None
    for i in range(RETRIES):
        try:
            r = requests.get(URL, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code != 200:
                last = f"HTTP {r.status_code}"
            else:
                data = r.json()
                result = data.get("result") if isinstance(data, dict) else None
                if isinstance(result, list) and result:
                    return result, data.get("message")
                last = f"回應裡沒有 result 清單（message={data.get('message') if isinstance(data, dict) else type(data).__name__}）"
        except Exception as e:
            last = str(e)[:120]
        print(f"第 {i + 1} 次失敗：{last}", flush=True)
        if i < RETRIES - 1:
            import time
            time.sleep(3 * (i + 1))
    raise SystemExit(f"抓不到 CB 清單（{last}），保留舊的 cb_base.csv，不更新")


def main():
    os.makedirs("data", exist_ok=True)
    result, message = fetch()
    df = pd.DataFrame(result).astype(str).apply(lambda s: s.str.strip())
    df = df.replace({"None": "", "nan": ""})
    print(f"接口回應：{message}，共 {len(df)} 筆，欄位 {len(df.columns)} 個", flush=True)
    if "bond_code" not in df.columns:
        raise SystemExit(f"回應裡找不到 bond_code 欄位（實際欄位：{list(df.columns)[:10]}），保留舊檔，不更新")
    df = df[df["bond_code"] != ""].drop_duplicates("bond_code", keep="last")
    if len(df) < MIN_COUNT:
        raise SystemExit(f"只有 {len(df)} 檔，少於 {MIN_COUNT}，應該是回應不完整，保留舊檔，不更新")

    df.to_csv(RAW_OUT, index=False, encoding="utf-8-sig")                 # 原始欄位完整備份
    unknown = [c for c in df.columns if c not in RENAME]
    out = df.rename(columns=RENAME)
    ordered = [RENAME[k] for k in RENAME if k in df.columns] + unknown
    out = out[ordered]
    out["清單日期"] = f"{today_tw():%Y/%m/%d}"
    old_n = None
    if os.path.exists(OUT):
        try:
            old = pd.read_csv(OUT, dtype=str, encoding="utf-8-sig")
            old_n = len(old)
            new_codes = sorted(set(out["債券代號"]) - set(old["債券代號"]))
            gone = sorted(set(old["債券代號"]) - set(out["債券代號"]))
            if new_codes:
                names = dict(zip(out["債券代號"], out["標的債券"]))
                print("新增 CB：" + "、".join(f"{c}{names[c]}" for c in new_codes[:20]) + (f" …共 {len(new_codes)} 檔" if len(new_codes) > 20 else ""), flush=True)
            if gone:
                print(f"清單中消失（下市／到期）：{len(gone)} 檔，例：{gone[:10]}（歷史行情仍保留在 cb_price 檔案）", flush=True)
        except Exception as e:
            print(f"舊清單讀取失敗，略過比對：{e}", flush=True)
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}：{len(out)} 檔 CB（舊清單 {old_n if old_n is not None else '無'} 檔），清單日期 {today_tw():%Y/%m/%d}", flush=True)
    if unknown:
        print(f"接口還有這些欄位原樣保留：{unknown}", flush=True)


if __name__ == "__main__":
    main()
