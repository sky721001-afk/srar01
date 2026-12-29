"""千軍績效排行：每一段「千軍共進」（同一組分點一起偷吃）的已實現／未實現戰績，存檔只加不刪。

由 group_scan.py 在算完群組分段後呼叫（compute），輸出 data/geo/qj_perf.json。

算法（2026-12-29）：
- 一段＝同一檔相隔 60 個交易日內的群組合併（和戰績簿同一套分段）；分點只留出現在一半以上那幾天的核心分點，
  再排除總公司分點（名字沒有「-」）、法人專戶、隔日衝、大眾分點，剩 3 家以上才算。
- 起點＝第一次出現往前 40 個交易日（群組條件看的就是這 40 天），終點＝下一段同一檔的起點前一天或最新一天。
- 每家分點、每天看買賣超：買超當天收盤（還原價）加碼、算移動平均成本；賣超先扣掉手上這段買的部位，
  賣價＝當天收盤（還原價）。這段以前就有的舊部位賣掉不算。分點資料只有張數，價格一律用當天收盤估。
- 已實現＝賣掉那些張（賣價－成本）÷ 成本；未實現＝還抱著的張數，最新收盤比成本。全部分點合起來算（金額加權）。
- 出清＝還抱著的張數 ≤ 最多時的 10%，那天起這段就定案，之後不再變。
"""
import json
import os
from datetime import datetime

import numpy as np

FILE = "qj_perf.json"
CLOSE_LEFT = 0.10   # 剩不到最多時的 10% 就算出清


def ep_calc(d, core_ix, i0, i_end):
    """d：group_scan 的 stock_data[code]；core_ix：分點欄位；i0..i_end：天的 index（含）。"""
    NET = d["NET"]          # (nd+1) × nb，第 0 列是 0
    cl = d["close"]
    pos = np.zeros(len(core_ix))
    cost = np.zeros(len(core_ix))     # 部位總成本（元／千股）
    peak_tot = 0.0
    sold_q = sold_cost = sold_val = 0.0
    bought_q = 0.0
    closed = None
    first_sell = None
    for t in range(i0, i_end + 1):
        net = NET[t + 1, core_ix].astype(float)
        p = float(cl[t])
        buy = np.where(net > 0, net, 0.0)
        if buy.any():
            pos += buy
            cost += buy * p
            bought_q += float(buy.sum())
        sel = np.where(net < 0, np.minimum(-net, pos), 0.0)
        if sel.any():
            avg = np.divide(cost, pos, out=np.zeros_like(cost), where=pos > 0)
            sold_q += float(sel.sum())
            sold_cost += float((sel * avg).sum())
            sold_val += float(sel.sum()) * p
            cost -= sel * avg
            pos -= sel
            if first_sell is None:
                first_sell = t
        tot = float(pos.sum())
        peak_tot = max(peak_tot, tot)
        if first_sell is not None and peak_tot > 0 and tot <= CLOSE_LEFT * peak_tot:
            closed = t
            break
    last = closed if closed is not None else i_end
    hold_q = float(pos.sum())
    hold_cost = float(cost.sum())
    real = (sold_val / sold_cost - 1) * 100 if sold_cost > 0 else None
    unreal = (hold_q * float(cl[last]) / hold_cost - 1) * 100 if hold_cost > 0 and hold_q > 0 else None
    return dict(bq=bought_q, sq=sold_q, hq=hold_q, real=real, unreal=unreal,
                avg=(sold_cost + hold_cost) / max(1e-9, (sold_q + hold_q)) if (sold_q + hold_q) else None,
                sell_avg=sold_val / sold_q if sold_q else None, closed=closed, peak=peak_tot)


def compute(segs, stock_data, names, out_dir, read_dir, skip, known, ep_w=40, min_size=3, log=print):
    """segs：[(code, d0, d1, core_list)]，同一檔照 d0 排。skip(b)＝True 的分點不算。"""
    p_old = f"{read_dir}/{FILE}"
    try:
        old = json.load(open(p_old, encoding="utf-8"))
        old_rows = old.get("rows", []) if old.get("v") == 1 else []
    except Exception:
        old_rows = []
    arch = {(r[0], r[2]): r for r in old_rows}
    today = datetime.now().strftime("%Y/%m/%d")
    by = {}
    for s in segs:
        by.setdefault(s[0], []).append(s)
    n_new = n_upd = 0
    latest = None
    for code, lst in by.items():
        d = stock_data.get(code)
        if d is None:
            continue
        days = d["days"]
        di = {x: i for i, x in enumerate(days)}
        lst = sorted(lst, key=lambda s: s[1])
        starts = []
        for s in lst:
            if s[1] in di and s[2] in di:
                starts.append(max(0, di[s[1]] - (ep_w - 1)))
            else:
                starts.append(None)
        for k, s in enumerate(lst):
            _, d0, d1, core = s
            if starts[k] is None:
                continue
            key = (code, d0)
            if key in arch and arch[key][9] in ("出清", "換段"):
                continue          # 已定案，不再動
            core = [b for b in core if not skip(b)]
            ix = [d["bn"].index(b) for b in core if b in d["bn"]]
            if len(ix) < min_size:
                continue
            i0 = starts[k]
            nxt = next((starts[j] for j in range(k + 1, len(lst)) if starts[j] is not None), None)
            i_end = max(di[d1], nxt - 1) if nxt is not None else len(days) - 1
            r = ep_calc(d, ix, i0, i_end)
            if r["bq"] <= 0:
                continue
            latest = days[-1] if latest is None or days[-1] > latest else latest
            st = "出清" if r["closed"] is not None else ("出場中" if r["sq"] > 0 else "持有中")
            if r["closed"] is None and nxt is not None:
                st = "換段"   # 下一段又開始了：這段停在下一段起點前一天，不再更新
            row = [code, names.get(code, ""), d0, d1, sorted(core),
                   None if r["real"] is None else round(r["real"], 1),
                   round(r["sq"] / r["bq"] * 100) if r["bq"] else 0,
                   None if r["unreal"] is None else round(r["unreal"], 1),
                   round(r["hq"] / r["bq"] * 100) if r["bq"] else 0,
                   st,
                   days[r["closed"]] if r["closed"] is not None else (days[i_end] if st == "換段" else None),
                   arch[key][11] if key in arch else today,
                   int(round(r["bq"])),
                   None if r["avg"] is None else round(r["avg"], 2),
                   None if r["sell_avg"] is None else round(r["sell_avg"], 2),
                   known(core), days[i0]]
            if key in arch:
                n_upd += 1
            else:
                n_new += 1
            arch[key] = row
    rows = sorted(arch.values(), key=lambda r: (r[5] is None, -(r[5] if r[5] is not None else (r[7] or -999))))
    cols = ["代號", "名稱", "第一次出現", "最後一次出現", "分點", "已實現%", "已賣%（佔買進）", "未實現%", "還抱%（佔買進）",
            "狀態", "定案日", "收錄日", "買進張數", "成本（還原）", "賣出均價（還原）", "已命名組合", "起算日"]
    os.makedirs(out_dir, exist_ok=True)
    with open(f"{out_dir}/{FILE}", "w", encoding="utf-8") as f:
        json.dump({"v": 1, "updated": datetime.now().strftime("%Y/%m/%d %H:%M"), "date": latest,
                   "rule": {"ep_w": ep_w, "min_size": min_size, "close_left": CLOSE_LEFT}, "cols": cols, "rows": rows},
                  f, ensure_ascii=False, separators=(",", ":"))
    log(f"千軍績效排行：{len(rows)} 段（新收 {n_new}、更新 {n_upd}），出清 {sum(r[9] == '出清' for r in rows)}")
    return rows
