"""匯入 XQ（QX）匯出的 CB 歷史日線，合併進 data/cb_price_YYYY.csv。
用法：把 XQ「輸出到Excel」的檔案（.xlsx）丟進 repo 的 import/cb/ 資料夾，工作流程「匯入CB歷史」會自動處理：
  1. 從工作表名稱或檔名取債券代號，例如 崧騰三(34843) → 34843
  2. 日期、開、高、低、收、量 轉成和每日抓取一樣的欄位（漲跌、漲跌幅用前一天收盤算）
  3. 合併進 data/cb_price_年份.csv；同一天同一檔以「每日抓取」的為準（不會被歷史檔蓋掉）
  4. 處理成功的檔案會從 import/cb/ 刪掉（資料已經在 cb_price 裡）；有問題的留著並印出原因
"""
import glob, os, re, sys

import pandas as pd

IN_DIR = "import/cb"
OUT = "data/cb_price_{year}.csv"
COLS = ["日期", "債券代號", "債券名稱", "開", "高", "低", "收", "漲跌", "漲跌幅", "量"]
ALIASES = {
    "日期": ["時間", "日期", "Date"],
    "開": ["開盤價", "開盤", "開"],
    "高": ["最高價", "最高", "高"],
    "低": ["最低價", "最低", "低"],
    "收": ["收盤價", "收盤", "收"],
    "量": ["成交量", "量"],
}


def base_names():
    try:
        b = pd.read_csv("data/cb_base.csv", dtype=str, encoding="utf-8-sig")
        return dict(zip(b["債券代號"], b["標的債券"]))
    except Exception:
        return {}


def find_code(sheet, filename):
    for s in (sheet, os.path.basename(filename)):
        m = re.search(r"\((\d{4,6})\)", s) or re.search(r"(\d{5,6})", s)
        if m:
            return m.group(1)
    return None


def read_one(path, names):
    x = pd.ExcelFile(path)
    sheet = x.sheet_names[0]
    code = find_code(sheet, path)
    if not code:
        raise ValueError("找不到債券代號（工作表名稱或檔名要有 5 碼代號，例如 崧騰三(34843)）")
    df = x.parse(sheet)
    pick = {}
    for std, alts in ALIASES.items():
        hit = next((a for a in alts if a in df.columns), None)
        if hit is None:
            raise ValueError(f"缺欄位：{std}（找過 {alts}）")
        pick[std] = df[hit]
    d = pd.DataFrame(pick)
    d["日期"] = pd.to_datetime(d["日期"], errors="coerce")
    for c in ["開", "高", "低", "收", "量"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["日期", "收"]).sort_values("日期").drop_duplicates("日期", keep="last")
    prev = d["收"].shift(1)
    d["漲跌"] = (d["收"] - prev).round(4)
    d["漲跌幅"] = ((d["收"] / prev - 1) * 100).round(2)
    d["日期"] = d["日期"].dt.strftime("%Y/%m/%d")
    name = names.get(code) or re.sub(r"\(.*", "", sheet).strip()
    d.insert(1, "債券代號", code)
    d.insert(2, "債券名稱", name)
    return code, name, d[COLS]


def merge_into_years(new):
    info = {}
    for year, part in new.groupby(new["日期"].str[:4]):
        path = OUT.format(year=year)
        if os.path.exists(path):
            old = pd.read_csv(path, dtype={"債券代號": str}, encoding="utf-8-sig")
            # 匯入的放前面，舊檔（含每日抓取）放後面，重複時留後面的
            part = pd.concat([part, old.reindex(columns=COLS)], ignore_index=True)
        part = part.drop_duplicates(["日期", "債券代號"], keep="last").sort_values(["日期", "債券代號"])
        part["量"] = pd.to_numeric(part["量"], errors="coerce").round().astype("Int64")
        os.makedirs("data", exist_ok=True)
        part.to_csv(path, index=False, encoding="utf-8-sig")
        info[year] = (path, len(part))
    return info


def main():
    files = sorted(glob.glob(os.path.join(IN_DIR, "*.xlsx")) + glob.glob(os.path.join(IN_DIR, "*.xls")))
    files = [f for f in files if not os.path.basename(f).startswith("~$")]
    if not files:
        print(f"{IN_DIR}/ 裡沒有檔案，沒事做", flush=True)
        return
    names = base_names()
    ok, bad, frames = [], [], []
    for f in files:
        try:
            code, name, d = read_one(f, names)
        except Exception as e:
            bad.append((f, str(e)))
            print(f"✗ {os.path.basename(f)}：{e}", flush=True)
            continue
        in_base = "（清單有）" if code in names else "（⚠ 不在 cb_base 清單，可能已到期）"
        print(f"✓ {os.path.basename(f)}：{name}({code}) {d['日期'].iloc[0]} ～ {d['日期'].iloc[-1]}，{len(d)} 天 {in_base}", flush=True)
        frames.append(d)
        ok.append(f)
    if frames:
        info = merge_into_years(pd.concat(frames, ignore_index=True))
        for y, (p, n) in sorted(info.items()):
            print(f"已寫入 {p}：共 {n} 列", flush=True)
        for f in ok:
            os.remove(f)
    print(f"完成：成功 {len(ok)} 檔、失敗 {len(bad)} 檔", flush=True)
    if bad:
        print("失敗的檔案留在 import/cb/，改好再丟一次", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
