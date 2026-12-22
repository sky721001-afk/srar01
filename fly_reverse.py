"""反查：飆股手前 30 名（1月／3月／半年）的分點，背後對得到哪位年報十大股東（只出名單，不改標記）。
用現成的 data/top10/changes.csv（股東每段期間的張數變化）＋ data/branch 每天前15大。
條件（一段期間）：分點同期買超、一路買（買進比 ≥0.75、≥3 天）、在這檔這段期間買超前 5 名；
  張數對得上：增減＝分點買超是增加張數的 0.7～1.3 倍；新進＝介於「至少增加」×0.7 到「今年持股」×1.2。
同一個分點＋同一位股東跨幾檔就排前面。輸出 data/top10/fly_reverse.csv。
"""
import csv, json, re
from collections import defaultdict
import top10_match as tm

tags = json.load(open("data/hiwin/fly_tags.json", encoding="utf-8"))
fly = {}
for h, lst in tags["top"].items():
    for x in lst:
        fly.setdefault(x[0], []).append({"20": "1月", "60": "3月", "120": "半年"}.get(h, h) + f"第{x[1]}")
print(f"飆股手前30（各週期合併）{len(fly)} 個分點")

ch_all = [r for r in csv.DictReader(open("data/top10/changes.csv", encoding="utf-8"))]
want = [r for r in ch_all if int(r["增加張數"]) >= tm.MIN_LOTS
        and not re.search(r"受託|託管|專戶|基金|勞工退休|保險|郵政|ETF|信託", r["股東"])]
bdays = tm.trade_days(); tdays = tm.all_trade_days() or bdays; bset = set(bdays)
wins, need = [], set()
for ch in want:
    s, e = tm.shift(tdays, ch["起"], tm.LAG), tm.shift(tdays, ch["迄"], tm.LAG)
    have = [d for d in tdays if s < d <= e and d in bset]
    win = [d for d in tdays if s < d <= e]
    if len(have) < 0.6 * max(1, len(win)):
        continue
    wins.append((ch, have)); need.update(have)
data = tm.load_branch({ch["代號"] for ch, _ in wins}, sorted(need))
sn = tm.short_names()
hits = []
for ch, have in wins:
    agg = defaultdict(lambda: [0, 0, 0])
    for d in have:
        for br, (b, s) in data[ch["代號"]].get(d, {}).items():
            g = agg[br]; g[0] += b; g[1] += s; g[2] += 1 if b > s else 0
    order = sorted(((b - s, br) for br, (b, s, _) in agg.items() if b - s > 0), reverse=True)
    rank = {br: i + 1 for i, (_, br) in enumerate(order)}
    inc, lo = int(ch["增加張數"]), int(ch["增加張數"])
    hi = float(ch["今年張數"] or 0)
    for br in fly:
        if br not in agg or rank.get(br, 99) > 5:
            continue
        b, s, nd = agg[br]; net = b - s
        if nd < 3 or b / (b + s) < 0.75:
            continue
        ok = (0.7 * lo <= net <= 1.2 * hi) if ch["類型"] == "新進（至少）" else (0.7 <= net / inc <= 1.3)
        if ok:
            hits.append({"分點": br, "飆股手": "、".join(fly[br]), "股東": ch["股東"], "股東key": ch["股東key"],
                         "代號": ch["代號"], "起": ch["起"], "迄": ch["迄"], "類型": ch["類型"], "增加張數": inc,
                         "今年張數": ch["今年張數"], "分點買超": net, "比例": round(net / inc, 2), "名次": rank[br],
                         "買超天數": nd, "估日": ch["估日"]})
pair = defaultdict(set)
for h in hits:
    pair[(h["分點"], h["股東key"])].add(h["代號"])
for h in hits:
    h["跨檔"] = len(pair[(h["分點"], h["股東key"])])
hits.sort(key=lambda h: (-h["跨檔"], h["分點"], h["股東key"], h["代號"]))
cols = ["分點", "飆股手", "股東", "代號", "起", "迄", "類型", "增加張數", "今年張數", "分點買超", "比例", "名次", "買超天數", "估日", "跨檔"]
with open("data/top10/fly_reverse.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(hits)
# 給大人蹤「十大股東」頁：只放跨 2 檔以上的（只對到 1 檔的分不出是誰，不放）
from datetime import datetime
nm = {}
try:
    nm = {r[0].strip(): r[1].strip() for r in csv.reader(open("data/k/names.csv", encoding="utf-8-sig")) if len(r) > 1}
except Exception:
    pass
groups = []
for (br, hk), codes in pair.items():
    if len(codes) < 2:
        continue
    hs = [h for h in hits if h["分點"] == br and h["股東key"] == hk]
    groups.append({"br": br, "fly": fly[br], "holder": hs[0]["股東"], "short": tm.short(hs[0]["股東"], sn), "n": len(codes),
                   "items": [{"code": h["代號"], "name": nm.get(h["代號"], ""), "from": h["起"], "to": h["迄"],
                              "new": h["類型"].startswith("新進"), "inc": h["增加張數"], "hold": int(float(h["今年張數"] or 0)),
                              "net": h["分點買超"], "rank": h["名次"], "est": bool(h["估日"])} for h in sorted(hs, key=lambda h: h["迄"], reverse=True)]})
groups.sort(key=lambda g: (-g["n"], g["br"]))
json.dump({"updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "groups": groups},
          open("data/top10/fly_reverse.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"對到 {len(hits)} 筆；分點×股東 {len(pair)} 組；跨 ≥2 檔 {sum(len(v) >= 2 for v in pair.values())} 組")
names = {}
try:
    names = {r[0]: r[1] for r in csv.reader(open("data/k/names.csv", encoding="utf-8-sig"))}
except Exception:
    pass
last = None
for h in hits:
    k = (h["分點"], h["股東key"])
    if k != last:
        print(f"\n■ {h['分點']}（{h['飆股手']}）≈ {h['股東']}：{h['跨檔']} 檔")
        last = k
    print(f"   {h['代號']} {names.get(h['代號'],'')} {h['起']}→{h['迄']}{'(估日)' if h['估日'] else ''} {h['類型']} +{h['增加張數']:,}"
          f"{'（今年持股 '+format(int(h['今年張數']),',')+'）' if h['類型'].startswith('新進') else ''} ／ 分點買超 +{h['分點買超']:,}（第{h['名次']}名，{h['買超天數']}天）")
