"""大股東分點「很確定」標記：在 data/top10/holder_branch.json 每筆加 s=1。
條件（使用者 12-28「要很確定」）：
  1. conf == 確認（同一股東和同一分點在兩檔以上都對到）
  2. 同一份名冊裡，沒有別的前十大股東增加張數落在分點買超的 0.6～1.4 倍
     （新上榜的人增加多少不知道，用他的持股張數當上限，也算進去）
潛龍鏡的大股東分點標籤只顯示 s=1 的。top10_web.py 之後跑。"""
import json, glob
OUT = "data/top10"
W = {}
for f in glob.glob(f"{OUT}/web/*.json"):
    W.update(json.load(open(f, encoding="utf-8")))
p = f"{OUT}/holder_branch.json"
d = json.load(open(p, encoding="utf-8"))

def strict(x):
    if x.get("conf") != "確認":
        return False
    R = next((r for r in W.get(str(x["code"]), []) if r["d"] == x["to"]), None)
    if not R:
        return False
    for row in R["r"]:
        if row[0].startswith(x["short"]):
            continue
        ch = row[3] if row[3] is not None else row[1]
        if ch and ch > 0 and 0.6 <= ch / max(1, x["net"]) <= 1.4:
            return False
    return True

# 同一個分點「確認」對到兩個以上不同的人：只留對到最多檔的那位（例：兆豐-南京 元太 2 檔，吳振隆 1 檔 → 吳振隆不標）
from collections import defaultdict
cnt = defaultdict(lambda: defaultdict(set))
for k, m in d.get("codes", {}).items():
    for b, v in m.items():
        for x in v:
            if x.get("conf") == "確認":
                cnt[b][x["short"]].add(k)
best = {b: max(h, key=lambda s: len(h[s])) for b, h in cnt.items()}
def ok_owner(b, x):
    h = cnt.get(b)
    return not h or len(h) == 1 or (best[b] == x["short"] and len(h[best[b]]) > max(len(c) for s, c in h.items() if s != best[b]))

n = 0
for grp in (d.get("codes", {}).values(), [d.get("branches", {})]):
    for m in grp:
        for b, v in m.items():
            for x in v:
                if "-" in b and strict(x) and ok_owner(b, x):
                    x["s"] = 1; n += 1
                else:
                    x.pop("s", None)
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("很確定", n)
