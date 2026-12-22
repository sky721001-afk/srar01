"""大股東分點對照：用年報前十大股東「今年－去年」的張數差，對同一段期間每個分點的累計買超，
找出最像是那位股東在用的分點（例如元太買台虹、亞電沒申報，但十大股東看得到）。

資料：data/top10/top10.csv（top10.py）、data/branch（每天每檔買超前15＋賣超前15）、data/branch/index.csv（有哪些日子）。
期間：兩份年報的基準日之間。股東名冊是基準日（停止過戶）前一天的持股，成交是 T+2 交割，
      所以分點用「上一個基準日前 2 個交易日之後」到「這個基準日前 2 個交易日」的成交。
算法：
  1. 每位股東：增加張數 = 今年股數 − 去年股數（新進前十大的，去年不在名單上，用去年第十名的股數當上限，
     增加張數記成「至少」）。只看增加 ≥ 300 張 的。
  2. 每個分點：同期間累計買超（只算進入前15那幾天）、買進天數、買進比（買 /(買+賣)）。
  3. 比例 = 分點買超 / 增加張數。0.7～1.3 而且一路買（買進比 ≥ 0.8、買進天數 ≥ 5）＝候選。
  4. 信心：高＝比例 0.8～1.2、第二名差很多（第二名比例 < 0.5）、分點資料涵蓋期間 ≥ 90%；
          中＝比例 0.7～1.3；其他低。資料只有每天前 15 名，所以分點買超是估計，小量買的日子會漏掉。
  5. 同一位股東在兩檔以上都對到同一個分點 → 「確認」。
輸出：data/top10/changes.csv（每位股東每段期間的張數變化）
      data/top10/match.csv（候選分點）、data/top10/holder_branch.json（給潛龍鏡標籤用：分點 → 股東＋證據）
用法：python top10_match.py [--codes 8039 4939]
"""
import argparse, csv, glob, json, os, re
from collections import defaultdict
from datetime import datetime

OUT = "data/top10"
MIN_LOTS = 300        # 增加至少幾張才找分點
LAG = 2               # T+2 交割


def _s2t():
    try:
        from opencc import OpenCC
        return OpenCC("s2t").convert
    except Exception:
        return lambda x: x


def load_top10():
    from top10 import holder_key
    conv = _s2t()
    rows = list(csv.DictReader(open(f"{OUT}/top10.csv", encoding="utf-8")))
    for r in rows:                     # OCR 出來的簡體字轉繁體，key 重算，跨年才對得起來
        if r.get("來源") == "ocr":
            r["股東"] = conv(r["股東"])
            r["股東key"] = holder_key(r["股東"])
    # 每份名冊 = (代號, 檔名)。基準日：PDF 上印的日期；沒印、或日期不合理（在股東會之後、或早於股東會 400 天）
    # → 用股東會日期往前 60 天推估（停止過戶一般在股東會前 60 天），標「估」。
    from datetime import date, timedelta
    reps = defaultdict(dict)
    for r in rows:
        reps[(r["代號"], r["檔名"])][r["股東key"]] = r
    by_code = defaultdict(list)
    n_est = n_dup = 0
    for (c, fn), m in reps.items():
        mm = re.search(r"_(\d{4})(\d{2})(\d{2})F\d\d\.pdf$", fn, re.I)
        agm = date(int(mm.group(1)), int(mm.group(2)), int(mm.group(3))) if mm else None
        d = next(iter(m.values()))["基準日"]
        est = False
        try:
            dd = date.fromisoformat(d) if d else None
        except ValueError:
            dd = None
        if agm and (dd is None or dd >= agm or (agm - dd).days > 400):
            dd, est = agm - timedelta(days=60), True
        if dd is None:
            continue
        n_est += est
        for r in m.values():
            r["估日"] = "是" if est else ""
        by_code[c].append((dd.isoformat(), m))
    for c in list(by_code):
        lst = sorted(by_code[c], key=lambda x: x[0])
        keep = []
        for d, m in lst:
            sig = {k: r["股數"] for k, r in m.items()}
            if keep and sig == {k: r["股數"] for k, r in keep[-1][1].items()}:
                n_dup += 1                     # 公司把去年的名冊再上傳一次（例如 8040）：使用者規則＝那年當作沒變動，照樣算一段
            if keep and keep[-1][0] == d:
                keep[-1] = (d, m)              # 同一天兩份：用後面那份
                continue
            keep.append((d, m))
        by_code[c] = keep
    print(f"名冊 {len(reps)} 份；基準日推估 {n_est} 份；重複上傳（和前一份一模一樣，當作那年沒變動）{n_dup} 份")
    return by_code


def trade_days():
    ds = []
    for r in csv.DictReader(open("data/branch/index.csv", encoding="utf-8-sig")):
        ds.append(r["日期"].replace("/", "-"))
    return sorted(ds)


def all_trade_days():
    """全部交易日（含分點還沒補到的日子），用 data/index.csv 或價量檔；找不到就用分點日子。"""
    out = set()
    if os.path.exists("data/index_k.csv"):
        for r in csv.DictReader(open("data/index_k.csv", encoding="utf-8-sig")):
            out.add(r["日期"][:10].replace("/", "-"))
    if os.path.exists("data/index.csv"):
        for r in csv.reader(open("data/index.csv", encoding="utf-8-sig")):
            if r and re.match(r"\d{4}[/-]\d{2}[/-]\d{2}", r[0]):
                out.add(r[0][:10].replace("/", "-"))
    return sorted(out) or None


def weekdays(s, e):
    from datetime import date, timedelta
    a, b = date.fromisoformat(s), date.fromisoformat(e)
    n, d = 0, a + timedelta(days=1)
    while d <= b:
        n += d.weekday() < 5
        d += timedelta(days=1)
    return n


def shift(days, d, n):
    """d 之前第 n 個交易日（d 本身不算）。"""
    i = 0
    import bisect
    i = bisect.bisect_left(days, d)
    return days[max(0, i - n)] if days else d


def load_branch(codes, days):
    """回傳 {代號: {日期: {分點: 買賣超張數(買,賣)}}}，只讀需要的股票。"""
    pre = defaultdict(set)
    for c in codes:
        pre[c[:2]].add(c)
    data = defaultdict(lambda: defaultdict(dict))
    for d in days:
        y, md = d[:4], d[5:7] + d[8:10]
        for p, cs in pre.items():
            f = f"data/branch/{y}/{md}/{p}.csv"
            if not os.path.exists(f):
                continue
            for r in csv.DictReader(open(f, encoding="utf-8-sig")):
                c = r["代號"].strip()
                if c in cs:
                    try:
                        b, s = int(float(r["買進"] or 0)), int(float(r["賣出"] or 0))
                    except ValueError:
                        continue
                    data[c][d][r["分點"]] = (b, s)
    return data


def short_names():
    try:
        return [r["名稱"] for r in csv.DictReader(open("data/k/names.csv", encoding="utf-8-sig")) if len(r["名稱"]) >= 2]
    except Exception:
        return []


def short(holder, names):
    """元太科技工業股份有限公司 → 元太（上市櫃公司用股票簡稱）；中外古今股份有限公司 → 中外古今；個人名字不動。"""
    h = re.sub(r"\s", "", holder)
    h = re.split(r"負責人|代表人", h)[0].strip(":：")
    if re.search(r"公司|銀行|基金", h):
        best = max((n for n in names if h.startswith(n)), key=len, default="")
        if best:
            return best
        h = re.sub(r"(股份有限公司|\(股\)公司|（股）公司|有限公司|股份公司|公司)$", "", h)
    return h


def lots(r):
    return int(r["股數"]) / 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", nargs="*")
    a = ap.parse_args()
    reps = load_top10()
    bdays = trade_days()
    tdays = all_trade_days() or bdays
    if a.codes:
        reps = {c: v for c, v in reps.items() if c in a.codes}

    # 1. 張數變化
    changes = []
    for c, lst in reps.items():
        for (d0, m0), (d1, m1) in zip(lst, lst[1:]):
            if not ("2000" < d0 < d1):
                continue
            tenth0 = min(lots(r) for r in m0.values()) if m0 else 0
            for k, r1 in m1.items():
                ocr = r1["來源"] == "ocr" or (k in m0 and m0[k]["來源"] == "ocr")
                est = r1.get("估日") == "是" or next(iter(m0.values())).get("估日") == "是"
                if k in m0:
                    delta, kind = lots(r1) - lots(m0[k]), "增減"
                else:
                    delta, kind = lots(r1) - tenth0, "新進（至少）"
                changes.append({"代號": c, "股東": r1["股東"], "股東key": k, "起": d0, "迄": d1,
                                "去年張數": round(lots(m0[k])) if k in m0 else "", "今年張數": round(lots(r1)),
                                "增加張數": round(delta), "類型": kind, "持股比率": r1["比率"], "OCR": "是" if ocr else "",
                                "估日": "是" if est else ""})
    changes.sort(key=lambda r: (r["代號"], r["迄"], -r["增加張數"]))
    with open(f"{OUT}/changes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(changes[0].keys()) if changes else ["代號"])
        w.writeheader(); w.writerows(changes)

    # 2. 對分點
    want = [ch for ch in changes if (ch["增加張數"] >= MIN_LOTS or (ch["增加張數"] <= -MIN_LOTS and ch["類型"] == "增減")) and not re.search(r"受託|託管|專戶|基金|勞工退休|保險|郵政|ETF|信託", ch["股東"])]
    need_days = set()
    wins = []
    for ch in want:
        s = shift(tdays, ch["起"], LAG)
        e = shift(tdays, ch["迄"], LAG)
        win = [d for d in tdays if s < d <= e]
        have = [d for d in win if d in set(bdays)]
        wins.append((ch, win, have))
        need_days.update(have)
    bset = set(bdays)
    data = load_branch({ch["代號"] for ch in want}, sorted(need_days))
    matches = []
    relax = []
    for ch, win, have in wins:
        denom = max(len(win), int(weekdays(shift(tdays, ch["起"], LAG), shift(tdays, ch["迄"], LAG)) * 0.95))
        cov = len(have) / denom if denom else 0
        if cov < 0.3:
            continue
        agg = defaultdict(lambda: [0, 0, 0])          # 分點 → [買, 賣, 買超天數]
        for d in have:
            for br, (b, s) in data[ch["代號"]].get(d, {}).items():
                g = agg[br]; g[0] += b; g[1] += s; g[2] += 1 if b > s else 0
        target = ch["增加張數"]
        cands = []
        sell = target < 0
        for br, (b, s, nd) in agg.items():
            net = b - s
            if (net <= 0 and not sell) or (net >= 0 and sell):
                continue
            ratio = net / target
            buy_share = (b if not sell else s) / (b + s) if b + s else 0
            if sell:
                nd = sum(1 for d in have if (lambda x: x and x[1] > x[0])(data[ch["代號"]].get(d, {}).get(br)))
            cands.append((abs(1 - ratio), br, net, ratio, nd, buy_share))
        cands.sort()
        if not sell and cov >= 0.6:                # 給「常客」用：這段期間買超前 3 名的國內分點
            top3 = sorted((x for x in cands if "-" in x[1]), key=lambda x: -x[2])[:3]
            relax.append((ch, cov, [(x[1], x[2], x[3], x[4], x[5]) for x in top3]))
        good = [x for x in cands if 0.5 <= x[3] <= 1.6 and x[5] >= 0.75 and x[4] >= 3]
        if not good:
            continue
        best = good[0]
        second = next((x for x in cands if x[1] != best[1]), None)
        r2 = second[3] if second else 0
        if 0.8 <= best[3] <= 1.2 and r2 < 0.5 and cov >= 0.9 and not ch["OCR"] and not ch["估日"]:
            conf = "高"
        elif 0.7 <= best[3] <= 1.3 and cov >= 0.6:
            conf = "中"
        else:
            conf = "低"
        matches.append({"代號": ch["代號"], "股東": ch["股東"], "股東key": ch["股東key"], "起": ch["起"], "迄": ch["迄"],
                        "增加張數": target, "類型": ch["類型"] if target > 0 else "減少", "分點": best[1], "分點買超": best[2],
                        "比例": round(best[3], 2), "買超天數": best[4], "買進比": round(best[5], 2),
                        "第二名": second[1] if second else "", "第二名比例": round(r2, 2),
                        "涵蓋率": round(cov, 2), "信心": conf, "OCR": ch["OCR"], "估日": ch["估日"]})

    # 2b. 同一檔、同一段期間、同一個分點只歸給最像的那位股東（其他人的增加量只是剛好接近）
    best = {}
    for m in matches:
        k = (m["代號"], m["起"], m["迄"], m["分點"])
        sc = ({"高": 0, "中": 1, "低": 2}[m["信心"]], abs(1 - m["比例"]), -abs(m["增加張數"]))
        if k not in best or sc < best[k][0]:
            best[k] = (sc, m)
    matches = [v[1] for v in best.values()]

    # 3. 同一股東、同一分點在多檔出現 → 確認
    seen = defaultdict(set)
    for m in matches:
        if m["類型"] != "減少" and m["信心"] in ("高", "中"):     # 低的不算數，才不會「一檔中＋一檔低」就變確認
            seen[(m["股東key"], m["分點"])].add(m["代號"])
    for m in matches:
        n = len(seen[(m["股東key"], m["分點"])] | ({m["代號"]} if m["類型"] == "減少" and seen[(m["股東key"], m["分點"])] else set()))
        m["同分點檔數"] = n
        if n >= 2 and m["信心"] != "低":
            m["信心"] = "確認"
    matches.sort(key=lambda m: ({"確認": 0, "高": 1, "中": 2, "低": 3}[m["信心"]], m["代號"]))
    cols = ["代號", "股東", "股東key", "起", "迄", "增加張數", "類型", "分點", "分點買超", "比例", "買超天數", "買進比",
            "第二名", "第二名比例", "涵蓋率", "信心", "OCR", "估日", "同分點檔數"]
    with open(f"{OUT}/match.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(matches)

    # 3b. 常客（使用者 12-22：申報張數和分點日期本來就會差一點，跨檔交叉比對大致對得上就算）：
    #     同一位股東，同一個國內分點，在 ≥3 檔、而且佔他有買的期間 ≥40%，都是「那段期間買超前 3 名、一路買
    #     （買進比 ≥0.75、≥3 天）、張數大致對得上」→ 那幾檔都標（各自標自己家：只標名冊有增加、這個分點也對得上的那檔）。
    #     張數放寬：增減＝分點買超是增加張數的 0.5～1.6 倍；新進＝介於「至少增加」的一半到「今年持股」的 1.3 倍。
    def loose_ok(ch, net, ratio, nd, share):
        if share < 0.75 or nd < 3:
            return False
        if ch["類型"] == "新進（至少）":
            return 0.5 * ch["增加張數"] <= net <= 1.3 * float(ch["今年張數"] or 0)
        return 0.5 <= ratio <= 1.6
    hold_wins = defaultdict(set)
    pair_hits = defaultdict(dict)                 # (股東, 分點) → {代號: (ch, net, ratio, cov)}
    for ch, cov, top3 in relax:
        hold_wins[ch["股東key"]].add((ch["代號"], ch["起"]))
        for br, net, ratio, nd, share in top3:
            if loose_ok(ch, net, ratio, nd, share):
                pair_hits[(ch["股東key"], br)].setdefault(ch["代號"], (ch, net, ratio, cov))
    regular = {k: v for k, v in pair_hits.items()
               if len(v) >= 3 and len(v) >= 0.4 * len({c for c, _ in hold_wins[k[0]]})}
    print(f"常客（同股東同分點跨檔）{len(regular)} 組")
    for (hk, br), v in sorted(regular.items(), key=lambda kv: -len(kv[1])):
        n_all = len({c for c, _ in hold_wins[hk]})
        print(f"  {next(iter(v.values()))[0]['股東']} ≈ {br}：{len(v)}/{n_all} 檔 " + " ".join(f"{c}({x[1]:+}/{x[0]['增加張數']})" for c, x in sorted(v.items())))

    # 4. 給網頁：只在「那位股東真的有買（十大股東名冊增加）」的那檔股票標（使用者規則：沒買只是同分點別亂標）。
    #    一檔要標：這筆對照本身是 確認／高；或同一位股東＋同一個分點在別檔已確認過，這檔也對到（中、低也算）。
    conf_pair = {(m["股東key"], m["分點"]) for m in matches if m["信心"] == "確認"}
    hb = defaultdict(list)
    by_code = defaultdict(lambda: defaultdict(list))
    sn = short_names()
    for m in matches:
        if m["類型"] == "減少":
            continue
        if m["信心"] in ("確認", "高") or (m["信心"] == "中" and (m["股東key"], m["分點"]) in conf_pair):
            e = {"holder": m["股東"], "short": short(m["股東"], sn), "code": m["代號"], "from": m["起"], "to": m["迄"],
                 "inc": m["增加張數"], "net": m["分點買超"], "ratio": m["比例"],
                 "conf": m["信心"] if m["信心"] in ("確認", "高") else "確認", "cov": m["涵蓋率"], "est": bool(m["估日"])}
            by_code[m["代號"]][m["分點"]].append(e)
            hb[m["分點"]].append(e)
    n_reg = 0
    reg_code = defaultdict(lambda: defaultdict(list))
    for (hk, br), v in regular.items():
        for c, (ch, net, ratio, cov) in v.items():
            if any(e["holder"] == ch["股東"] for e in by_code[c].get(br, [])):
                continue
            e = {"holder": ch["股東"], "short": short(ch["股東"], sn), "code": c, "from": ch["起"], "to": ch["迄"],
                 "inc": ch["增加張數"], "net": net, "ratio": round(ratio, 2), "conf": "確認", "cov": round(cov, 2),
                 "est": bool(ch["估日"]), "reg": len(v)}
            reg_code[c][br].append(e); n_reg += 1
    # 先另存一份（預覽用），使用者說好再併進 holder_branch.json
    json.dump({"updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "codes": reg_code},
              open(f"{OUT}/holder_branch_reg.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"常客多標 {n_reg} 筆，{len(reg_code)} 檔")
    json.dump({"updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "codes": by_code, "branches": hb},
              open(f"{OUT}/holder_branch.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"張數變化 {len(changes)} 筆；要找分點的 {len(want)} 筆；對到 {len(matches)} 筆"
          f"（確認 {sum(m['信心']=='確認' for m in matches)}、高 {sum(m['信心']=='高' for m in matches)}、中 {sum(m['信心']=='中' for m in matches)}）")
    for m in matches[:40]:
        print(f"  {m['信心']} {m['代號']} {m['股東']} {m['起']}→{m['迄']} {m['增加張數']:+}張 ≈ {m['分點']} {m['分點買超']:+}"
              f"（{m['比例']}倍，{m['買超天數']}天，買進比{m['買進比']}，第二名 {m['第二名']} {m['第二名比例']}，涵蓋{m['涵蓋率']}）")


if __name__ == "__main__":
    main()
