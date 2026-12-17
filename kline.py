"""籌碼K網頁用的K線資料：把 data/price_YYYY.csv（全市場一年一檔、很大）拆成每兩碼一個小檔。
用法：python kline.py
輸出：data/k/YYYY/NN.csv（NN＝代號前兩碼，例如 2330 在 data/k/2026/23.csv）
      欄位：代號,日期,開,高,低,收,張,外資,投信,資餘,資增,券餘,券增（張＝成交股數÷1000，四捨五入；外資、投信是買賣超張數；
            資餘/資增/券餘/券增是融資、融券餘額和當日增減（張，來自 marginh.py）；沒資料留空）
      data/k/names.csv：代號,名稱（從 netbuy_summary.csv 和主力淨買超檔取）
網頁查一檔股票只要讀這幾個小檔，不用下載整年的大檔。內容沒變的檔不會重寫。
"""
import csv, glob, os, re
from collections import defaultdict


def write_if_changed(path, text):
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if text != old:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return 1
    return 0


def fmt(x):
    v = float(x)
    return str(int(v)) if v == int(v) else f"{v:g}"


def load_inst(year):
    out = {}
    p = f"data/inst_{year}.csv"
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                out[(r["代號"].strip(), r["日期"].strip())] = (r["外資"], r["投信"])
    return out


def load_margin(year):
    out = {}
    p = f"data/marginh_{year}.csv"
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                out[(r["代號"].strip(), r["日期"].strip())] = (r["資餘"], r["資增"], r["券餘"], r["券增"])
    return out


def main():
    changed = 0
    for p in sorted(glob.glob("data/price_[0-9][0-9][0-9][0-9].csv")):
        year = re.search(r"(\d{4})", p).group(1)
        groups = defaultdict(list)
        inst = load_inst(year)
        mg = load_margin(year)
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                c, d = (r.get("代號") or "").strip(), (r.get("日期") or "").strip()
                if not re.fullmatch(r"[0-9A-Z]{4,6}", c) or not d:
                    continue
                try:
                    row = [c, d, fmt(r["開"]), fmt(r["高"]), fmt(r["低"]), fmt(r["收"]),
                           str(round(float(r["成交股數"] or 0) / 1000)), *inst.get((c, d), ("", "")),
                           *mg.get((c, d), ("", "", "", ""))]
                except (TypeError, ValueError):
                    continue
                groups[c[:2]].append(row)
        for nn, rows in groups.items():
            rows.sort(key=lambda r: (r[0], r[1]))
            text = "代號,日期,開,高,低,收,張,外資,投信,資餘,資增,券餘,券增\n" + "".join(",".join(r) + "\n" for r in rows)
            changed += write_if_changed(f"data/k/{year}/{nn}.csv", text)
        print(f"{year}：{len(groups)} 個檔", flush=True)

    names = {}
    for p in sorted(glob.glob("data/主力淨買超_*.csv")) + ["data/netbuy_summary.csv"]:
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                c, n = (r.get("代號") or "").strip(), (r.get("名稱") or "").strip()
                if c and n:
                    names[c] = n
    text = "代號,名稱\n" + "".join(f"{c},{names[c]}\n" for c in sorted(names))
    changed += write_if_changed("data/k/names.csv", text)
    print(f"名稱 {len(names)} 檔；這次改了 {changed} 個檔", flush=True)


if __name__ == "__main__":
    main()
