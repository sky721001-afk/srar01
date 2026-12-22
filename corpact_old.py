"""舊的除權息、減資、變更面額參考價（一年一年抓，給 10 年還原用）→ data/k/corpact_old.csv、data/k/parchg_old.csv

corpact.py 每晚只抓近 3 年寫 data/k/corpact.csv；更早的事件不會再變，這支抓一次存起來就好。
直接借用 corpact.py 的抓法（同樣的官方來源），只是把「今天」換成每年年底、輸出換成暫存檔再合併。
用法：python corpact_old.py [起年，預設 2014] [迄年，預設 2023]
"""
import csv, datetime, os, sys, time

import corpact

OUT = "data/k/corpact_old.csv"
PAR = "data/k/parchg_old.csv"


def main():
    y0 = int(sys.argv[1]) if len(sys.argv) > 1 else 2014
    y1 = int(sys.argv[2]) if len(sys.argv) > 2 else 2023
    ev, par, bad = {}, {}, []
    os.makedirs("tmp_corpact", exist_ok=True)
    for y in range(y0, y1 + 1):
        end = (y, 12, 31)

        class D(datetime.date):
            @classmethod
            def today(cls):
                return cls(*end)

        corpact.date = D
        corpact.OUT = f"tmp_corpact/c{y}.csv"
        corpact.PAR = f"tmp_corpact/p{y}.csv"
        a = f"{y}0101"
        sys.argv = ["corpact.py", a]
        try:
            corpact.main()
        except SystemExit as e:
            print(y, "除權息/減資沒抓到", e); bad.append(y)
        try:
            corpact.par_change(a, f"{y}1231", f"{y}/01/01", f"{y}/12/31")
        except SystemExit as e:
            print(y, "變更面額沒抓到", e)
        for fn, store in ((corpact.OUT, ev), (corpact.PAR, par)):
            if os.path.exists(fn):
                with open(fn, encoding="utf-8-sig") as fh:
                    for r in csv.DictReader(fh):
                        store[(r["代號"], r["日期"], r["類型"])] = r
        time.sleep(3)
    for fn, store in ((OUT, ev), (PAR, par)):
        rows = sorted(store.values(), key=lambda r: (r["代號"], r["日期"]))
        with open(fn, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=["代號", "日期", "類型", "前收", "參考價"])
            w.writeheader(); w.writerows(rows)
        print(fn, len(rows), "筆")
    if bad:
        print("沒抓到的年份：", bad)


if __name__ == "__main__":
    main()
