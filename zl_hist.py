"""主力買賣超歷史（給潛龍鏡主力副圖往前補到分點資料的第一天）

主力買賣超 = 富邦主力進出頁「買超前15分點合計 − 賣超前15分點合計」（張）。
data/branch/ 每天每檔存的正是這 30 個分點的買進、賣出，所以把那天這檔所有分點的（買進 − 賣出）加起來，
就是那天的主力買賣超。2026/10/05～12/28 跟爬蟲的 data/主力淨買超_2026.csv 比過：98% 差 2 張以內、
99.8% 差 5 張以內（差距是富邦每個分點各自四捨五入成張的關係）。

輸出（網頁只讀，不會改到主力淨買超檔，也不影響金翠榜、主5/主10/主20 這些排行）：
  data/zlh/NN.csv   主力淨買超檔第一天以前的每天（NN＝代號前兩碼），寬表：代號,日期1,日期2,…
                    這段日子不會再變，只有第一次（或 --full）才會寫
  data/zlh/fill.csv 主力淨買超檔已經開始以後，那天爬蟲沒抓到、但分點檔有的格子：日期,代號,主力
                    （網頁上的「缺 N 天」會少掉這些）
用法：python zl_hist.py          每天：只重算主力淨買超檔開始以後的補洞（快）；NN.csv 沒有才整段算
      python zl_hist.py --full   全部重算
"""
import csv
import glob
import os
import sys
from collections import defaultdict

from netbuy_io import load_netbuy

BR = "data/branch"
OUT = "data/zlh"


def day_dirs(since=None):
    out = []
    for p in sorted(glob.glob(f"{BR}/20*/[0-9]*")):
        y, md = p.split("/")[-2:]
        if len(md) != 4:
            continue
        d = f"{y}/{md[:2]}/{md[2:]}"
        if since is None or d >= since:
            out.append((d, p))
    return out


def day_sum(path):
    m = defaultdict(float)
    for f in glob.glob(f"{path}/*.csv"):
        with open(f, encoding="utf-8-sig") as fh:
            r = csv.reader(fh)
            next(r, None)
            for row in r:
                if len(row) < 4:
                    continue
                try:
                    m[row[0].strip()] += float(row[2]) - float(row[3])
                except ValueError:
                    pass
    return {c: int(round(v)) for c, v in m.items()}


def main():
    full = "--full" in sys.argv
    nb, src = load_netbuy()
    if nb is None:
        raise SystemExit("找不到主力淨買超檔")
    ocols = sorted(c for c in nb.columns if c not in ("代號", "名稱"))
    first = ocols[0]
    print(f"主力淨買超檔：{src}，從 {first} 起", flush=True)
    os.makedirs(OUT, exist_ok=True)

    have_hist = bool(glob.glob(f"{OUT}/[0-9][0-9].csv"))
    days = day_dirs(None if (full or not have_hist) else first)
    sums = {}
    for i, (d, p) in enumerate(days):
        sums[d] = day_sum(p)
        if i % 100 == 0:
            print(f"  {d} {len(sums[d])} 檔", flush=True)

    # 1) 主力淨買超檔以前的日子 → NN.csv
    pre = [d for d in sorted(sums) if d < first]
    if pre:
        by = defaultdict(dict)
        for d in pre:
            for c, v in sums[d].items():
                by[c][d] = v
        groups = defaultdict(list)
        for c in sorted(by):
            groups[c[:2]].append(c)
        for nn, codes in sorted(groups.items()):
            ds = sorted({d for c in codes for d in by[c]})
            with open(f"{OUT}/{nn}.csv", "w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["代號"] + ds)
                for c in codes:
                    w.writerow([c] + [by[c].get(d, "") for d in ds])
        print(f"寫 {len(groups)} 個 NN.csv：{pre[0]} ~ {pre[-1]}，{len(pre)} 天，{len(by)} 檔", flush=True)

    # 2) 主力淨買超檔開始以後的補洞 → fill.csv
    ob = nb.set_index("代號")
    rows = []
    for d in sorted(sums):
        if d < first:
            continue
        col = ob[d] if d in ob.columns else None
        for c, v in sorted(sums[d].items()):
            if col is not None and c in col.index and col[c] == col[c]:   # 爬蟲那天有這檔 → 不用補
                continue
            rows.append((d, c, v))
    with open(f"{OUT}/fill.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["日期", "代號", "主力"])
        w.writerows(rows)
    print(f"補洞 {len(rows)} 格（{first} 以後爬蟲沒抓到、分點檔有）", flush=True)


if __name__ == "__main__":
    main()
