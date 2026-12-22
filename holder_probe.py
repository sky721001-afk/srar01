"""單一大股東測試（只印不存）：python holder_probe.py 陳族元
列出他在哪些股票、哪幾年的前十大，每段期間增加幾張（新進的給範圍：至少～最多），
各期間買超最多的分點，再跨股票找「同一個分點」在他每檔進場期間都大買的。"""
import sys, re
from collections import defaultdict
import top10_match as tm

args = sys.argv[1:]
WATCH = []
if "--br" in args:
    i = args.index("--br"); WATCH = args[i + 1:]; args = args[:i]
name = args[0]
reps = tm.load_top10()
bdays = tm.trade_days()
tdays = tm.all_trade_days() or bdays
bset = set(bdays)
key = None
wins = []
for c, lst in reps.items():
    for i, (d1, m1) in enumerate(lst):
        hit = [k for k, r in m1.items() if name in r["股東"]]
        if not hit:
            continue
        k = hit[0]; key = k
        cur = int(m1[k]["股數"]) / 1000
        if i == 0:
            print(f"{c} {d1}：{cur:,.0f} 張（前面沒有更早的名冊）")
            continue
        d0, m0 = lst[i - 1]
        if k in m0:
            lo = hi = cur - int(m0[k]["股數"]) / 1000; kind = "增減"
        else:
            tenth = min(int(r["股數"]) for r in m0.values()) / 1000
            lo, hi = cur - tenth, cur; kind = "新進"
        est = "（基準日推估）" if (m1[k].get("估日") or next(iter(m0.values())).get("估日")) else ""
        wins.append((c, d0, d1, lo, hi, kind, est))
need = set(); W = []
for c, d0, d1, lo, hi, kind, est in wins:
    s, e = tm.shift(tdays, d0, tm.LAG), tm.shift(tdays, d1, tm.LAG)
    have = [d for d in tdays if s < d <= e and d in bset]
    need.update(have); W.append((c, d0, d1, lo, hi, kind, est, have))
data = tm.load_branch({w[0] for w in W}, sorted(need))
names = dict((r["代號"], r["名稱"]) for r in tm.csv.DictReader(open("data/k/names.csv", encoding="utf-8-sig")))
cross = defaultdict(list)
for c, d0, d1, lo, hi, kind, est, have in W:
    agg = defaultdict(lambda: [0, 0, 0])
    for d in have:
        for br, (b, s) in data[c].get(d, {}).items():
            g = agg[br]; g[0] += b; g[1] += s; g[2] += b > s
    top = sorted(agg.items(), key=lambda x: -(x[1][0] - x[1][1]))[:6]
    rng = f"{lo:,.0f}" if kind == "增減" else f"{max(lo,0):,.0f}～{hi:,.0f}"
    print(f"\n== {c} {names.get(c,'')} {d0}→{d1} {kind} {rng} 張 {est}（分點資料 {len(have)} 天）")
    for br, (b, s, nd) in top:
        net = b - s
        print(f"   {br} 買超 {net:+,}（買 {b:,} 賣 {s:,}，買超 {nd} 天）")
    for br in WATCH:
        b, s, nd = agg.get(br, [0, 0, 0])
        rank = 1 + sum(1 for x in agg.values() if x[0] - x[1] > b - s) if (b or s) else None
        print(f"   ▶ {br}：{'沒進過前15' if not (b or s) else f'買超 {b - s:+,}（買 {b:,} 賣 {s:,}，買超 {nd} 天，第 {rank} 名）'}")
    for br, (b, s, nd) in agg.items():
        net = b - s
        if net <= 0 or b + s == 0 or b / (b + s) < 0.75:
            continue
        lo2 = max(lo, 0) * 0.6
        if lo2 <= net <= hi * 1.4 and net >= 100:
            cross[br].append((c, net, round(net / hi, 2)))
print("\n== 跨股票：在他兩檔以上的進場期間，買超都落在他增加張數範圍內的分點")
for br, v in sorted(cross.items(), key=lambda x: -len(x[1])):
    if len(v) >= 2:
        print(f"   {br}：{len(v)} 檔  " + "、".join(f"{c}{names.get(c,'')} {n:+,}" for c, n, r in v))
