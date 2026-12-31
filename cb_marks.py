"""潛龍鏡「可轉換」標記：data/cb_hist/d_*.csv.gz（櫃買轉換公司債資訊看板每日快照）→ data/cb/marks/<代號前兩碼>.json
{股票代號: [{"id":債券代號,"n":名稱,"st":[[生效日,轉換價],...],"e":最後一天有快照的日子,"live":還在流通}]}
轉換價變動的日子：用「下次轉換價生效日」（晚於上一次變動、不晚於這一筆快照才用），否則用快照日（看板有時晚幾天才更新）。轉換價是原始價，沒有還原。
python cb_marks.py
"""
import csv, glob, gzip, json, os
from collections import defaultdict

H = "data/cb_hist"
OUT = "data/cb/marks"
SINCE = "20160101"


def fd(s):  # 20260102 → 2026/01/02
    return f"{s[:4]}/{s[4:6]}/{s[6:8]}"


def main():
    rows = defaultdict(list)
    for f in sorted(glob.glob(f"{H}/d_*.csv.gz")):
        if os.path.basename(f)[2:6] < SINCE[:4]:
            continue
        with gzip.open(f, "rt", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if r["日期"] < SINCE:
                    continue
                try:
                    cp = float(r["轉換價格"])
                except (TypeError, ValueError):
                    continue
                if cp <= 0:
                    continue
                rows[r["代號"]].append((r["日期"], cp, r["名稱"], (r["下次轉換價生效日"] or "").replace("/", "")))
    last_day = max(d for v in rows.values() for d, *_ in v)
    out = defaultdict(dict)
    for cid, v in rows.items():
        v.sort()
        st = []
        for d, cp, nm, eff in v:
            if not st:
                st.append([fd(d), cp])
            elif cp != st[-1][1]:
                day = eff if eff and st[-1][0].replace("/", "") < eff <= d else d
                st.append([fd(day), cp])
        stock = cid[:4]
        out[stock[:2]].setdefault(stock, []).append({"id": cid, "n": v[-1][2], "st": st, "e": fd(v[-1][0]), "live": v[-1][0] == last_day})
    os.makedirs(OUT, exist_ok=True)
    for nn, m in out.items():
        with open(f"{OUT}/{nn}.json", "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, separators=(",", ":"))
    print("stocks", sum(len(m) for m in out.values()), "files", len(out), "last", last_day)


if __name__ == "__main__":
    main()
