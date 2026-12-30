"""潛龍鏡「事件」標記：data/ev/<代號前兩碼>.json，{代號: {dp: 處置, cf: 法說會, rv: 營收創高, eps: 季EPS創高}}。
  dp  [起, 迄, 天數, 分鐘, 次]              data/ev/disp.csv（ev_fetch.py）
  cf  [日期, 時間]                          data/ev/conf.csv（ev_fetch.py）
  rv  [公布日, 年月, 創N個月新高, 年增率]     data/rev/前兩碼.csv，創高 ≥12 個月才標；公布日用法定最晚日（次月 10 日）
  eps [公布日, 季別, EPS, 創N季新高(0=資料內歷史新高)]  data/finance_*.csv 單季 EPS，比前面至少 8 季都高、EPS>0 才標；
      公布日用法定最晚日（Q1 5/15、Q2 8/14、Q3 11/14、Q4 隔年 3/31）
只放 2023 年起的事件（潛龍鏡最多看 3 年）。python ev_marks.py
"""
import csv, datetime as dt, glob, json, os
from collections import defaultdict

D = "data/ev"
SINCE = "2023/01/01"
TODAY = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).strftime("%Y/%m/%d")
M = defaultdict(lambda: defaultdict(list))


def rd(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fnum(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def cap(d):
    return min(d, TODAY)


for r in rd(f"{D}/disp.csv"):
    c = r["代號"]
    if len(c) != 4 or not r["起"] or r["迄"] < SINCE:
        continue
    M[c]["dp"].append([r["起"], r["迄"], fnum(r["天數"]), fnum(r["分鐘"]), fnum(r["次"])])

for r in rd(f"{D}/conf.csv"):
    if r["日期"] >= SINCE and len(r["代號"]) == 4:
        M[r["代號"]]["cf"].append([r["日期"], r.get("時間", "")])

for p in sorted(glob.glob("data/rev/*.csv")):
    for r in rd(p):
        n = fnum(r["創高"]) or 0
        if n < 12:
            continue
        y, m = int(r["年月"][:4]), int(r["年月"][5:7])
        y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
        d = cap(f"{y2}/{m2:02d}/10")
        if d >= SINCE:
            M[r["代號"]]["rv"].append([d, r["年月"], int(n), fnum(r["年增率"])])

eps = defaultdict(dict)
for p in sorted(glob.glob("data/finance_*.csv")):
    for r in rd(p):
        v = fnum(r["EPS"])
        if v is not None and r["季序"]:
            eps[r["代號"]][int(r["季序"])] = (r["季別"], v)
DUE = {1: "05/15", 2: "08/14", 3: "11/14"}
for c, qs in eps.items():
    ks = sorted(qs)
    for i, k in enumerate(ks):
        if i < 8:
            continue
        q, v = qs[k]
        if v <= 0:
            continue
        n = 0
        for j in range(i - 1, -1, -1):
            if qs[ks[j]][1] >= v:
                break
            n += 1
        if n < 8:
            continue
        y, s = k // 10 + 1911, k % 10
        d = cap(f"{y}/{DUE[s]}" if s in DUE else f"{y + 1}/03/31")
        if d >= SINCE:
            M[c]["eps"].append([d, q, v, 0 if n == i else n])

out = defaultdict(dict)
for c, m in M.items():
    out[c[:2]][c] = {k: sorted(v) for k, v in m.items()}
os.makedirs(D, exist_ok=True)
for f in glob.glob(f"{D}/[0-9][0-9].json"):
    os.remove(f)
for nn, m in out.items():
    json.dump(m, open(f"{D}/{nn}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
cnt = defaultdict(int)
for m in M.values():
    for k, v in m.items():
        cnt[k] += len(v)
print("事件標記", dict(cnt), "檔數", len(M), flush=True)
