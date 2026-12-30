"""績效王：單一分點在單一檔股票的每一趟買賣，算已實現／未實現，依分點排行；另外記最近幾天各分點的大買（給「追蹤」用）。

group_scan.py 在每檔股票的偷吃紀錄算完後呼叫 add_stock()，最後呼叫 finish()。
輸出（data/geo/king/）：
- king.json：每個分點的彙總（趟數、賺的趟數、平均已實現、已實現損益萬元、未實現損益萬元、最近一趟）
- t/NN.json：每個分點的每一趟明細，依分點名稱雜湊分 64 份，點開才讀；只加不刪（舊的趟次這次沒算到也留著）
- r/NN.json：最近 60 個交易日每個分點在每檔的每日買賣超（張、萬元），網頁的「追蹤」照你自己填的天數和金額算

一趟（2026-12-29）：
- 起點＝偷吃（40 個交易日內買超 ≥ 10 張且 ≥ 成交量 1%、幾乎不賣、買 3 天以上）那段期間的第一天；
  終點＝同一分點同一檔下一趟的起點前一天，或最新一天。
- 每天買超用當天收盤（還原）加碼、算平均成本；賣超先扣這趟買的部位，賣價＝當天收盤。這趟以前的舊部位賣掉不算。
- 已實現＝賣掉那些張（賣價－成本）÷ 成本；未實現＝還抱著的張數，最新收盤比成本。
- 出清＝還抱著 ≤ 最多時的 10%，那天定案。
- 總公司分點（名字沒有「-」）、法人專戶、隔日衝不列。
"""
import hashlib
import json
import os
from datetime import datetime

import numpy as np

DIR = "king"
CLOSE_LEFT = 0.10
NSHARD = 64
RECENT = 60
RECENT_MIN = 300   # 萬元；網頁追蹤金額門檻最低就是這個


def shard(b):
    return int(hashlib.md5(b.encode("utf-8")).hexdigest()[:4], 16) % NSHARD


class King:
    def __init__(self, names, cap_lots, skip):
        self.names, self.cap, self.skip = names, cap_lots, skip
        self.trips = {}     # 分點 → [row]
        self.recent = {}    # 分點 → {代號: [[日期, 買賣超張, 萬元], ...]}
        self.latest = None

    def add_stock(self, code, d, eps):
        """eps：[(分點欄位 b, 偷吃期間最後一天 T)]。"""
        days, NET, cl, hi = d["days"], d["NET"], d["close"], d["high"]
        nd = len(days)
        if self.latest is None or days[-1] > self.latest:
            self.latest = days[-1]
        by = {}
        for b, T in eps:
            by.setdefault(int(b), []).append(int(T))
        for b, Ts in by.items():
            bn = d["bn"][b]
            if self.skip(bn):
                continue
            Ts = sorted(Ts)
            starts = [max(0, T - 39) for T in Ts]
            col = NET[1:, b].astype(float).tolist()
            k, prev_close = 0, -1
            while k < len(Ts):
                # 一趟：從這次偷吃的 40 天第一天起，一直算到出清；中間又成立的偷吃算同一趟加碼
                T = Ts[k]
                i0 = max(starts[k], prev_close + 1)
                pos = cost = peak = 0.0
                bq = sq = scost = sval = 0.0
                closed = half_t = half_px = None
                sold_any = False
                for t in range(i0, nd):
                    x = col[t]
                    p = float(cl[t])
                    if x > 0:
                        pos += x
                        cost += x * p
                        bq += x
                    elif x < 0 and pos > 0:
                        q = min(-x, pos)
                        avg = cost / pos
                        sq += q
                        scost += q * avg
                        sval += q * p
                        cost -= q * avg
                        pos -= q
                        sold_any = True
                    if pos > peak:
                        peak = pos
                    if half_t is None and t >= T and peak > 0 and sq >= 0.5 * peak:
                        half_t, half_px = t, sval / sq
                    if sold_any and peak > 0 and pos <= CLOSE_LEFT * peak and t >= T:
                        closed = t
                        break
                i_end = nd - 1
                nxt = k + 1
                if closed is not None:
                    while nxt < len(Ts) and Ts[nxt] <= closed:
                        nxt += 1
                    prev_close = closed
                else:
                    nxt = len(Ts)
                k_this, k = k, nxt
                if bq <= 0:
                    continue
                last = closed if closed is not None else i_end
                avg_all = (scost + cost) / (sq + pos) if (sq + pos) > 0 else None
                if not avg_all:
                    continue
                real = (sval / scost - 1) * 100 if scost > 0 else None
                unreal = (pos * float(cl[last]) / cost - 1) * 100 if cost > 0 and pos > 0 else None
                hx = [round((float(np.max(hi[T + 1:T + 1 + n])) / avg_all - 1) * 100, 1) if T + 1 < nd else None
                      for n in (20, 60, 120)]
                st = "出清" if closed is not None else ("出場中" if sq > 0 else "持有中")
                self.trips.setdefault(bn, []).append([
                    code, self.names.get(code, ""), days[T], int(round(bq)), round(avg_all, 2), *hx,
                    (half_t - T) if half_t is not None else None, round(half_px, 2) if half_px else None,
                    None if real is None else round(real, 1), None if unreal is None else round(unreal, 1),
                    round(sq / bq * 100), st,
                    days[last] if st in ("出清", "換段") else None,
                    round((sval - scost) / 10, 1),                                   # 已實現損益（萬元）：張×1000 股
                    round((pos * float(cl[last]) - cost) / 10, 1) if st not in ("出清", "換段") else 0.0,
                    days[i0]])
        # 最近 RECENT 天每家分點的每日買賣超（追蹤用）
        r0 = max(0, nd - RECENT)
        blk = NET[r0 + 1:nd + 1]
        tt, bb = np.nonzero(blk)
        for t, b in zip(tt.tolist(), bb.tolist()):
            bn = d["bn"][b]
            if self.skip(bn):
                continue
            q = float(blk[t, b])
            self.recent.setdefault(bn, {}).setdefault(code, []).append(
                [days[r0 + t], int(round(q)), round(q * float(cl[r0 + t]) / 10, 1)])

    def finish(self, out_dir, read_dir, log=print):
        od = f"{out_dir}/{DIR}"
        os.makedirs(f"{od}/t", exist_ok=True)
        cols = ["代號", "名稱", "布局日", "布局張", "均價", "1月最高%", "3月最高%", "半年最高%", "賣一半（布局日後幾天）",
                "賣一半均價", "已實現%", "未實現%", "已賣%", "狀態", "定案日", "已實現損益萬", "未實現損益萬", "起算日"]
        # 只加不刪：舊檔有、這次沒算到的趟次留著
        shards = {i: {} for i in range(NSHARD)}
        for i in range(NSHARD):
            try:
                old = json.load(open(f"{read_dir}/{DIR}/t/{i:02d}.json", encoding="utf-8")).get("br", {})
            except Exception:
                old = {}
            for bn, rows in old.items():
                shards[i][bn] = {(r[0], r[2]): r for r in rows}
        for bn, rows in self.trips.items():
            s = shards[shard(bn)].setdefault(bn, {})
            for r in rows:
                s[(r[0], r[2])] = r
        summ = []
        for i in range(NSHARD):
            out = {}
            for bn, m in shards[i].items():
                rows = sorted(m.values(), key=lambda r: r[2], reverse=True)
                out[bn] = rows
                sold = [r for r in rows if r[10] is not None]
                win = sum(1 for r in sold if r[10] > 0)
                summ.append([bn, len(rows), len(sold), win,
                             round(float(np.mean([r[10] for r in sold])), 1) if sold else None,
                             round(sum(r[15] for r in rows), 1), round(sum(r[16] for r in rows), 1),
                             rows[0][2] if rows else None, i,
                             sum(1 for r in sold if r[10] >= 100)])
            with open(f"{od}/t/{i:02d}.json", "w", encoding="utf-8") as f:
                json.dump({"cols": cols, "br": out}, f, ensure_ascii=False, separators=(",", ":"))
        summ.sort(key=lambda r: -r[5])
        # 追蹤用的每日買賣超：只留「從某天累計到今天」最多到 RECENT_MIN 萬以上的（分點, 股票），檔案才不會太大
        def _mx(v):
            s_ = mx = 0.0
            for x in reversed(v):
                s_ += x[2]; mx = max(mx, s_)
            return mx
        self.recent = {bn: kept for bn, m in self.recent.items()
                       if (kept := {c: v for c, v in m.items() if _mx(v) >= RECENT_MIN})}
        with open(f"{od}/king.json", "w", encoding="utf-8") as f:
            json.dump({"updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "date": self.latest,
                       "cols": ["分點", "趟數", "已賣趟數", "賺的趟數", "平均已實現%", "已實現損益萬", "未實現損益萬", "最近一趟", "分檔", "破倍趟數"],
                       "rows": summ, "cap": {c: int(v) for c, v in self.cap.items()},
                       "names": {c: self.names.get(c, "") for m in self.recent.values() for c in m}},
                      f, ensure_ascii=False, separators=(",", ":"))
        alld = sorted({x[0] for m in self.recent.values() for v in m.values() for x in v})[-RECENT:]
        di = {x: i for i, x in enumerate(alld)}
        os.makedirs(f"{od}/r", exist_ok=True)
        rs = {i: {} for i in range(NSHARD)}
        for bn, m in self.recent.items():
            rs[shard(bn)][bn] = {c: [[di[x[0]], x[1], x[2]] for x in v if x[0] in di] for c, v in m.items()}
        for i in range(NSHARD):
            with open(f"{od}/r/{i:02d}.json", "w", encoding="utf-8") as f:
                json.dump({"dates": alld, "br": rs[i]}, f, ensure_ascii=False, separators=(",", ":"))
        log(f"績效王：{len(summ)} 個分點、{sum(r[1] for r in summ):,} 趟；最近 {len(alld)} 天買賣超 {sum(len(v) for m in self.recent.values() for v in m.values()):,} 筆")
