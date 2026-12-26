"""飛龍策「內部人」欄用：每檔近一年（最近 12 個申報月）內部人在市場上的淨買賣張數＋逐人明細。

資料：data/insider_web/<代號>.json（大人蹤同一份，已歸戶去重；只算「自有股數（集中）」買賣，
      其它原因移轉、私募、信託不算；疑似非市場買進的法人大額增加（insider_web 的排除標記）也不算）。
私募：data/pp/pp_detail.csv 的繳款日（公開資訊觀測站私募資料）＋內部人申報裡的私募增加，最近 3 年內有就標記。
股本：data/capital.csv 發行張數（頁面顯示 淨張數 ÷ 發行張數 × 100，純數字）。
12/26 使用者改用股本比；回測（股價<20、沒私募，抱3年）佔股本 0.2～1% 勝率約 82%，一般 77.6%，差距小 → 頁面不標金色。

輸出 data/insider_1y.json：
  {"from": "11412", "to": "11511", "upd": "...", "s": {代號: [淨張數, 3年內有私募(0/1), [[姓名, 身分, 淨張數], ...前 8 人], 其餘人數, 其餘淨張數, 發行張數]}}
"""
import glob, json, os
from datetime import datetime, timedelta, timezone

import pandas as pd

SRC = "data/insider_web"
OUT = "data/insider_1y.json"
TOP = 8


def ym_add(ym, k):
    y, m = int(ym[:-2]), int(ym[-2:])
    i = y * 12 + m - 1 + k
    return f"{i // 12}{i % 12 + 1:02d}"


def rnd(x):
    v = round(x, 1)
    return int(round(v)) if abs(v) >= 10 or v == int(v) else v


def main():
    months = json.load(open(f"{SRC}/index.json", encoding="utf-8"))["months"]
    last = months[-1]
    first = ym_add(last, -11)
    win = {ym_add(last, -k) for k in range(12)}
    win36 = {ym_add(last, -k) for k in range(36)}
    # 3 年內私募（繳款日）
    pp = set()
    if os.path.exists("data/pp/pp_detail.csv"):
        d = pd.read_csv("data/pp/pp_detail.csv", dtype=str, encoding="utf-8-sig")
        t = pd.to_datetime(d["繳款日"], errors="coerce")
        cut = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None) - timedelta(days=3 * 365 + 31)
        pp = set(d.loc[t >= cut, "代號"])
    cap = {}
    if os.path.exists("data/capital.csv"):
        c = pd.read_csv("data/capital.csv", dtype={"代號": str}, encoding="utf-8-sig")
        cap = dict(zip(c["代號"], c["發行張數"]))
    out = {}
    for f in glob.glob(f"{SRC}/*.json"):
        if f.endswith("index.json"):
            continue
        doc = json.load(open(f, encoding="utf-8"))
        co = doc["c"]
        ps = doc.get("p", [])
        # 公開資訊觀測站有時把同一個法人帳戶的名字截短再列一次（例 2254 英屬維京群島商ＧＡＬＡＸＹＩＮＶＥＳＴ…）：
        # 同月同張數、名字是另一人的開頭 → 短名那筆不算，避免重複
        dup = set()
        for a in ps:
            for b in ps:
                if a is not b and len(a["n"]) >= 6 and b["n"] != a["n"] and b["n"].startswith(a["n"]):
                    eb = {(e[0], e[3]) for e in b["e"]}
                    dup |= {(a["n"], e[0], e[3]) for e in a["e"] if (e[0], e[3]) in eb}
        ppl = []
        for p in ps:
            net = sum(e[3] for e in p["e"] if e[0] in win and not e[9] and (p["n"], e[0], e[3]) not in dup)
            if abs(net) >= 0.5:
                rs = []
                for r in p["r"]:
                    r = r.replace("（法人代表）", "")
                    if r not in rs:
                        rs.append(r)
                ppl.append([p["n"], "、".join(rs[:2]), net])
        has_pp = co in pp or any((v[4] or 0) > 0 for ym, v in doc.get("agg", {}).items() if ym in win36)
        if not ppl and not has_pp:
            continue
        tot = sum(x[2] for x in ppl)
        ppl.sort(key=lambda x: -abs(x[2]))
        top, rest = ppl[:TOP], ppl[TOP:]
        out[co] = [rnd(tot), 1 if has_pp else 0, [[n, r, rnd(v)] for n, r, v in top],
                   len(rest), rnd(sum(x[2] for x in rest)), int(cap[co]) if co in cap and cap[co] == cap[co] else None]
    now = (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y/%m/%d %H:%M")
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"from": first, "to": last, "upd": now, "s": out}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"近一年內部人：{len(out)} 檔（{first}–{last}）→ {OUT}，{os.path.getsize(OUT)//1024} KB", flush=True)


if __name__ == "__main__":
    main()
