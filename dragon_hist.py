"""龍訊號回測用：舊的處置公告（官方查詢，按月抓）→ data/dragon/disp_old.csv

只寫自己的檔，不動處置專區的 disp_hist.csv。
用法：python dragon_hist.py --from 2015/01/01 --to 2025/10/31   （空白＝2015/01/01～2025/10/31）
"""
import datetime as dt
import os
import sys
import time

import pandas as pd

from disp_history import HCOLS, months, punish_tpex, punish_twse

OUT = "data/dragon/disp_old.csv"


def arg(name, default):
    v = sys.argv[sys.argv.index(name) + 1] if name in sys.argv else ""
    return v or default


def main():
    a = dt.datetime.strptime(arg("--from", "2015/01/01"), "%Y/%m/%d").date()
    b = dt.datetime.strptime(arg("--to", "2025/10/31"), "%Y/%m/%d").date()
    rows, fail = [], []
    for s, e in months(a, b):
        for name, fn in (("上市", punish_twse), ("上櫃", punish_tpex)):
            try:
                got = fn(s, e)
                rows += got
                print(f"處置{name} {s}~{e}：{len(got)} 筆", flush=True)
            except Exception as ex:
                fail.append(f"{name} {s}")
                print(f"處置{name} {s}~{e} 抓不到：{type(ex).__name__}: {ex}", flush=True)
            time.sleep(1.2)
    df = pd.DataFrame(rows, columns=HCOLS)
    os.makedirs("data/dragon", exist_ok=True)
    if os.path.exists(OUT):
        old = pd.read_csv(OUT, dtype={"代號": str}, encoding="utf-8-sig")
        df = pd.concat([old.reindex(columns=HCOLS), df], ignore_index=True)
    df = df.drop_duplicates(["代號", "起"], keep="last").sort_values(["起", "代號"]).reset_index(drop=True)
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"共 {len(df)} 筆，抓不到 {len(fail)} 個月：{fail[:30]}", flush=True)
    print(df.groupby(df["起"].str[:4]).size().to_string(), flush=True)


if __name__ == "__main__":
    main()
