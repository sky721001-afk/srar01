"""主力淨買超的讀寫：一年一個檔案（data/主力淨買超_2026.csv、主力淨買超_2027.csv…）。
scraper.py 和 summarize.py 都從這裡讀寫，兩邊看到的是同一張接好的寬表（代號、名稱、一天一欄）。

- 讀：有年度檔就把所有年度檔接起來；沒有年度檔但有舊的 data/主力淨買超.csv，就讀舊檔（第一次轉換用）。
- 寫：依日期欄的年份拆成各年度檔。最新一年保留全部股票，較早的年度只留當年有資料的股票。
- 舊的 data/主力淨買超.csv 不會被刪，也不會再被更新；確認年度檔沒問題後，你可以自己從 GitHub 刪掉它。
"""
import glob
import os
import re

import pandas as pd

LEGACY = "data/主力淨買超.csv"
PATTERN = "data/主力淨買超_{year}.csv"
_YEAR_FILE = re.compile(r"主力淨買超_(\d{4})\.csv")


def year_files():
    paths = [p for p in glob.glob("data/主力淨買超_*.csv") if _YEAR_FILE.fullmatch(os.path.basename(p))]
    return sorted(paths)


def _read(path):
    return pd.read_csv(path, dtype={"代號": str}, encoding="utf-8-sig")


def load_netbuy():
    """回傳 (表, 來源說明)。表沒有任何檔案時回傳 (None, '')。"""
    paths = year_files()
    if not paths:
        if os.path.exists(LEGACY):
            return _read(LEGACY), "舊檔 data/主力淨買超.csv（還沒轉成年度檔）"
        return None, ""
    frames, names = [], []
    for p in paths:
        df = _read(p)
        df = df.drop_duplicates("代號", keep="last")
        names.append(df[["代號", "名稱"]])
        frames.append(df.drop(columns=["名稱"]).set_index("代號"))
    seen, parts = set(), []
    for f in reversed(frames):                 # 同一天出現在兩個檔案時，後面（較新）的檔案優先
        keep = [c for c in f.columns if c not in seen]
        seen.update(keep)
        parts.append(f[keep])
    wide = pd.concat(parts[::-1], axis=1, join="outer")
    wide = wide[sorted(wide.columns)].copy()
    name_map = pd.concat(names).drop_duplicates("代號", keep="last").set_index("代號")["名稱"]   # 名稱以最新的年度檔為準
    wide.insert(0, "名稱", name_map.reindex(wide.index).to_numpy())
    out = wide.rename_axis("代號").reset_index()
    return out, f"{len(paths)} 個年度檔（{os.path.basename(paths[0])} ~ {os.path.basename(paths[-1])}）"


def save_netbuy(df):
    """df：代號、名稱、日期欄（YYYY/MM/DD）。依年份拆檔寫出，回傳 {年: (檔案, 日期欄數, 股票數)}。"""
    date_cols = sorted(c for c in df.columns if c not in ("代號", "名稱"))
    years = sorted({c[:4] for c in date_cols})
    os.makedirs("data", exist_ok=True)
    info = {}
    for y in years:
        cols = [c for c in date_cols if c.startswith(y)]
        sub = df[["代號", "名稱"] + cols]
        if y != years[-1]:
            sub = sub[sub[cols].notna().any(axis=1)]      # 較早的年度：只留當年有資料的股票
        sub = sub.sort_values("代號")
        path = PATTERN.format(year=y)
        sub.to_csv(path, index=False, encoding="utf-8-sig")
        info[y] = (path, len(cols), len(sub))
    return info
