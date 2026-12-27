"""CB 歷史走勢查詢（含已下市）的網頁資料。讀 cb_hist.py 存的櫃買每日檔 + 股價，寫：
  data/cb_hk/<代號>.json   每檔一個：
     k   = [[日期, 開, 高, 低, 收, 量, 母股收盤, 轉換價, 母股資餘, 資增, 券餘, 券償], ...]  （CB 有成交的日子；沒等價成交、只有議價就用議價收市畫一字線）
     bal = [[日期, 轉換餘額%], ...]  只記有變的那天（看板的「上月底發行餘額」÷ 原始發行總額）
     ev  = [[日期, 類別, 說明], ...]  轉換價調整 / 賣回 / 提前贖回公告 / 贖回 / 停止轉換 / 下櫃
  data/cb_hk/index.json    所有 CB 一列（查詢、飆破200 表用）
  data/cb_hk/rise.json     曾飆破200 的 CB 起漲那天長什麼樣（統計，給你看結果，不是訊號）
只重寫內容有變的檔，已下市的檔寫一次之後就不會再動。
"""
import bisect, csv, glob, gzip, json, math, os, re, sys
from collections import defaultdict
from datetime import date, datetime

OUT = "data/cb_hk"
H = "data/cb_hist"


def f(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def d8(s):
    s = (s or "").strip().replace("/", "")
    return int(s) if len(s) == 8 and s.isdigit() else None


def todate(n):
    return date(n // 10000, n // 100 % 100, n % 100)


def days(a, b):
    return (todate(b) - todate(a)).days


def read_gz(pattern):
    for p in sorted(glob.glob(pattern)):
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            yield from csv.DictReader(fh)


def load_quotes():
    q = defaultdict(list)
    names = {}
    for r in read_gz(f"{H}/q_*.csv.gz"):
        d = int(r["日期"]); c = f(r["收"]); u = f(r["單位"]) or 0; uc = f(r["議收"]); uu = f(r["議單位"]) or 0
        if c:
            o, h, l = f(r["開"]) or c, f(r["高"]) or c, f(r["低"]) or c
            row = [d, o, h, l, c, int(u + uu), 0]
        elif uc:
            row = [d, uc, uc, uc, uc, int(uu), 1]   # 只有議價
        else:
            continue
        q[r["代號"]].append(row)
        names[r["代號"]] = r["名稱"]
    # 每日抓的（MoneyDJ，2021/12 起）補櫃買檔沒有的日子（例如還沒回補到的最近幾天）
    for p in sorted(glob.glob("data/cb_price_[0-9][0-9][0-9][0-9].csv")):
        with open(p, encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                c = f(r["收"])
                if not c:
                    continue
                d = int(r["日期"].replace("/", ""))
                o, h, l = f(r["開"]) or c, f(r["高"]) or c, f(r["低"]) or c
                q[r["債券代號"]].append([d, o, h, l, c, int(f(r["量"]) or 0), 2])
                names.setdefault(r["債券代號"], r["債券名稱"])
    for k, v in q.items():
        v.sort(key=lambda x: (x[0], x[6] == 2))
        seen, out = set(), []
        for row in v:            # 同一天櫃買檔優先
            if row[0] in seen:
                continue
            seen.add(row[0]); out.append(row)
        q[k] = out
    return q, names


def load_board():
    b = defaultdict(list)
    for r in read_gz(f"{H}/d_*.csv.gz"):
        b[r["代號"]].append(r)
    for v in b.values():
        v.sort(key=lambda r: r["日期"])
    return b


def load_stock(codes):
    """母股每日收盤（未還原，轉換價本來就會跟著除權息調整）。"""
    px = defaultdict(dict)
    files = sorted(glob.glob("data/hist/price_*.csv.gz")) + sorted(glob.glob("data/price_[0-9][0-9][0-9][0-9].csv"))
    for p in files:
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rt", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                c = r["代號"]
                if c in codes:
                    v = f(r["收"])
                    if v:
                        px[c][int(r["日期"].replace("/", ""))] = (v, f(r["高"]) or v, f(r["低"]) or v)
    return px


def load_margin(codes):
    """母股融資融券（cb_margin.py）：{代號: {日期: [資餘, 資增, 券餘, 券償]}}；資增 = 和母股前一個有資料的交易日比。"""
    raw = defaultdict(dict)
    for r in read_gz(f"{H}/m_*.csv.gz"):
        if r["代號"] in codes:
            raw[r["代號"]][int(r["日期"])] = (int(r["資餘"]), int(r["券餘"]), int(r["券償"]) if r["券償"] not in ("", None) else None)
    out = {}
    for c, m in raw.items():
        prev, o = None, {}
        for d in sorted(m):
            a, b, rp = m[d]
            o[d] = [a, None if prev is None else a - prev, b, rp]
            prev = a
        out[c] = o
    return out


def stock_of(cid, board_rows):
    return cid[:4]


def events(rows, last_trade, maturity):
    ev, prev = [], None
    seen_put, seen_call, seen_stop = set(), set(), set()
    for r in rows:
        d = int(r["日期"])
        cp = f(r["轉換價格"])
        if prev is not None:
            pcp = f(prev["轉換價格"])
            if cp and pcp and abs(cp - pcp) > 1e-6:
                ev.append([d, "cp", f"轉換價 {pcp:g} → {cp:g}"])
        ps, pe, pp = d8(r["賣回起日"]), d8(r["賣回迄日"]), f(r["賣回價"])
        if pe and pe not in seen_put:
            seen_put.add(pe)
            ev.append([pe, "put", f"賣回日 {fmtd(pe)}" + (f"，賣回價 {pp:g}" if pp else "") + (f"（申請 {fmtd(ps)} 起）" if ps else "")])
        cs, ce, cpx = d8(r["贖回起日"]), d8(r["贖回迄日"]), f(r["贖回價"])
        if (cs or ce) and (cs, ce) not in seen_call:
            seen_call.add((cs, ce))
            ev.append([d, "callann", f"提前贖回公告：贖回基準日 {fmtd(ce or cs)}" + (f"，贖回價 {cpx:g}" if cpx else "")])
        ss, se = d8(r["停止起日"]), d8(r["停止迄日"])
        if ss and (ss, se) not in seen_stop:
            seen_stop.add((ss, se))
            ev.append([ss, "stop", f"停止交易 {fmtd(ss)}" + (f" ~ {fmtd(se)}" if se else "")])
        prev = r
    if last_trade:
        ev.append([last_trade, "end", "最後交易日" + (f"（到期日 {fmtd(maturity)}）" if maturity else "")])
    ev.sort(key=lambda e: e[0])
    return ev


def fmtd(n):
    return f"{n // 10000}/{n // 100 % 100:02d}/{n % 100:02d}" if n else ""


def write_if_changed(path, obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            if fh.read() == s:
                return False
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(s)
    return True


def main():
    os.makedirs(OUT, exist_ok=True)
    q, names = load_quotes()
    board = load_board()
    today = int(datetime.now().strftime("%Y%m%d"))
    last_market = max((v[-1][0] for v in q.values() if v), default=today)
    codes = {stock_of(c, None) for c in q}
    px = load_stock(codes)
    mg = load_margin(codes)
    sname = {}
    for cid, n in names.items():          # 母股名稱：CB 名稱去掉後面的「一二三…」「KY」「永」
        sname.setdefault(stock_of(cid, None), re.sub(r"(KY)?[一二三四五六七八九十]+(KY)?$", "", re.sub(r"([A-Z]\d*)?永$", "", n.strip())) or n)
    index, wrote = [], 0
    for cid, k in q.items():
        if not k:
            continue
        stk = stock_of(cid, None)
        sp = px.get(stk, {})
        mgs = mg.get(stk, {})
        rows = board.get(cid, [])
        bmap = {int(r["日期"]): r for r in rows}
        # 每天的轉換價（看板那天沒有就沿用前一天）
        cp_by_day, cur, bi = {}, None, 0
        bdays = sorted(bmap)
        out_k = []
        sdays = sorted(sp)
        import bisect
        for row in k:
            d = row[0]
            while bi < len(bdays) and bdays[bi] <= d:
                cur = f(bmap[bdays[bi]]["轉換價格"]) or cur; bi += 1
            s = sp.get(d)
            if s is None and sdays:            # 母股那天沒成交 → 用之前最近一天
                j = bisect.bisect_right(sdays, d) - 1
                s = sp[sdays[j]] if j >= 0 and days(sdays[j], d) <= 10 else None
            m = mgs.get(d)
            out_k.append(row[:6] + [s[0] if s else None, cur] + (m if m else [None, None, None, None]))
        bal, lastb = [], None
        orig = None
        for r in rows:
            o, b = f(r["原始發行總額"]), f(r["上月底餘額"])
            if o:
                orig = o
            if o and b is not None:
                v = round(b / o * 100, 2)
                if v != lastb:
                    bal.append([int(r["日期"]), v]); lastb = v
        first, last = k[0][0], k[-1][0]
        maturity = d8(rows[-1]["轉換迄日"]) if rows else None
        term = d8(rows[-1]["終止日"]) if rows else None
        live = days(last, last_market) <= 20 and not (term and term <= last_market)
        ev = events(rows, None if live else last, maturity)
        # 結局
        called = any(e[1] == "callann" for e in ev)
        if live:
            outcome = "掛牌中"
        elif called:
            outcome = "提前贖回"
        elif maturity and abs(days(last, maturity)) <= 45:
            outcome = "到期"
        elif lastb is not None and lastb <= 5:
            outcome = "轉換完"
        elif rows and any(e[1] == "put" and abs(days(e[0], last)) <= 20 for e in ev):
            outcome = "賣回"
        elif rows:
            outcome = "提前下櫃"
        else:
            outcome = "—"
        hi_i = max(range(len(k)), key=lambda i: (k[i][2], -i))
        hc_i = max(range(len(k)), key=lambda i: (k[i][4], -i))
        pre07 = first <= 20070110          # 櫃買每日檔從 2007/01 起，在那之前就掛牌的不知道發行日
        s0 = out_k[0][6]; sh = out_k[hi_i][6]
        stkchg = round((sh / s0 - 1) * 100, 1) if s0 and sh and not pre07 else None
        cs = d8(rows[0]["轉換起日"]) if rows else None
        obj = {"id": cid, "name": names.get(cid, ""), "stock": stk, "sname": sname.get(stk, ""),
               "k": out_k, "bal": bal, "ev": ev, "maturity": maturity, "cs": cs, "outcome": outcome, "pre07": pre07,
               "src": "櫃買中心每日檔" + ("（2009/12 前沒有轉換價資料）" if first < 20091201 else "")}
        if write_if_changed(f"{OUT}/{cid}.json", obj):
            wrote += 1
        index.append({"id": cid, "name": names.get(cid, ""), "stock": stk, "sname": sname.get(stk, ""),
                      "first": first, "last": last, "max": k[hi_i][2], "maxd": k[hi_i][0],
                      "maxc": k[hc_i][4], "d2max": None if pre07 else days(first, k[hi_i][0]), "stkchg": stkchg, "pre07": pre07,
                      "outcome": outcome, "live": live, "n": len(k), "cp": cur})
    index.sort(key=lambda r: -r["max"])
    write_if_changed(f"{OUT}/index.json", {"date": last_market, "rows": index})
    print(f"CB 歷史：{len(index)} 檔，重寫 {wrote} 檔；曾破200 {sum(1 for r in index if r['max'] >= 200)} 檔（已下市 {sum(1 for r in index if r['max'] >= 200 and not r['live'])}）")
    rise(index, px)


# ---------- 起漲統計 ----------
def rise(index, px):
    import statistics as st
    feats, base = [], []
    life_time = defaultdict(int); stage150 = []
    for r in index:
        try:
            obj = json.load(open(f"{OUT}/{r['id']}.json", encoding="utf-8"))
        except Exception:
            continue
        k = obj["k"]
        if len(k) < 30:
            continue
        sp = px.get(r["stock"], {}); sd = sorted(sp)
        import bisect
        def stockpos(d):
            j = bisect.bisect_right(sd, d) - 1
            if j < 60:
                return None
            w = [sp[x] for x in sd[max(0, j - 249):j + 1]]
            c = w[-1][0]; hi = max(x[1] for x in w); lo = min(x[2] for x in w)
            m20 = sum(x[0] for x in w[-20:]) / 20
            h60 = max(x[1] for x in w[-60:])
            return {"pos250": round((c - lo) / (hi - lo) * 100, 1) if hi > lo else None,
                    "bias20": round((c / m20 - 1) * 100, 2), "off60": round((c / h60 - 1) * 100, 2)}
        def feat(i):
            row = k[i]; c, sc, cp = row[4], row[6], row[7]
            fv = {"d": row[0], "cb": c}
            if not obj.get("pre07"):
                fv["age"] = days(k[0][0], row[0])
            if sc and cp:
                cv = 100 / cp * sc
                if 5 < cv < 5000 and -60 < (c / cv - 1) * 100 < 500:      # 資料怪的（換股、代號沿用）不算
                    fv["prem"] = round((c / cv - 1) * 100, 2); fv["parity"] = round(cv - 100, 2)
            sp_ = stockpos(row[0])
            if sp_:
                fv.update(sp_)
            balv = None
            for d, v in obj["bal"]:
                if d <= row[0]:
                    balv = v
            if balv is not None:
                fv["bal"] = balv
            return fv
        # 基準：每檔每 20 個交易日取一天（2009/12 以後才有溢價率）
        for i in range(20, len(k), 20):
            if k[i][0] >= 20091201:
                base.append(feat(i))
        mat = obj.get("maturity"); puts = sorted(e[0] for e in obj["ev"] if e[1] == "put")
        first = k[0][0]
        # 階段的時間佔比（只算到期日已知、已下市的，才知道整段一生）
        if mat and not r["live"] and not obj.get("pre07"):
            for i in range(0, len(k), 5):
                life_time[band(days(first, k[i][0]), days(k[i][0], mat))] += 1
        hc_all = max(range(len(k)), key=lambda i: (k[i][4], -i))
        if 150 <= r["max"] < 200 and not r["live"] and not obj.get("pre07"):
            si = start_of(k, hc_all)
            stage150.append(stage(k, si, hc_all, first, mat, puts, obj.get("cs")))
        if r["max"] < 200:
            continue
        hc = max(range(len(k)), key=lambda i: (k[i][4], -i))
        st_i = start_of(k, hc)
        fv = feat(st_i)
        # 起漲點隔天才買；一價鎖漲停買不到 → 順延到第一天能成交
        bi = st_i + 1
        while bi <= hc and k[bi][1] == k[bi][2] == k[bi][3] and k[bi - 1][4] and k[bi][4] >= k[bi - 1][4] * 1.095:
            bi += 1
        if bi <= hc:
            fv["buy"] = k[bi][1]; fv["gain"] = round((k[hc][4] / k[bi][1] - 1) * 100, 1)
        fv["peak"] = k[hc][4]; fv["d2peak"] = hc - st_i; fv["id"] = r["id"]; fv["name"] = r["name"]
        if not obj.get("pre07"):
            fv.update(stage(k, st_i, hc, first, mat, puts, obj.get("cs")))
        feats.append(fv)

    def summ(rows, key):
        v = sorted(x[key] for x in rows if x.get(key) is not None)
        if len(v) < 5:
            return None
        q = lambda p: v[min(len(v) - 1, int(p * (len(v) - 1) + .5))]
        return {"n": len(v), "p25": q(.25), "med": q(.5), "p75": q(.75)}
    keys = ["cb", "prem", "parity", "pos250", "bias20", "off60", "bal", "age"]
    out = {"n": len(feats), "n_prem": sum(1 for x in feats if "prem" in x),
           "start": {k_: summ(feats, k_) for k_ in keys}, "base": {k_: summ(base, k_) for k_ in keys},
           "run": {k_: summ(feats, k_) for k_ in ["d2peak", "gain", "peak"]},
           "share": share(feats, base), "cases": sorted(feats, key=lambda x: -x["peak"]),
           "stage": stage_summary(feats, stage150, life_time)}
    write_if_changed(f"{OUT}/rise.json", out)
    print(f"起漲統計：{len(feats)} 檔（有溢價率 {out['n_prem']}），基準 {len(base)} 天")


def start_of(k, hc):
    """起漲日：最高收盤往前一年內的收盤低點當底，從底往後最後一天收盤還在「底 × 1.08」以內的那天
    （就是真的離開底部、開始一路漲上去的前一天；不會被掛牌第一天的低價卡住）。"""
    lo_from = max(0, hc - 250)
    base = min(k[i][4] for i in range(lo_from, hc + 1))
    st = lo_from
    for i in range(lo_from, hc + 1):
        if k[i][4] <= base * 1.08:
            st = i
    return st


BANDS = ["發行3個月內", "3~12個月", "第2年", "第3年起", "最後一年"]


def band(age, dtm):
    """發行後第幾天 age、離到期 dtm 天 → 階段。最後一年優先（三年期 CB 的第3年就是最後一年）。"""
    if age < 90:
        return BANDS[0]
    if dtm is not None and dtm <= 365:
        return BANDS[4]
    if age < 365:
        return BANDS[1]
    if age < 730:
        return BANDS[2]
    return BANDS[3]


def stage(k, si, hi, first, mat, puts, cs):
    a0, a1 = days(first, k[si][0]), days(first, k[hi][0])
    o = {"age_s": a0, "age_p": a1, "mat_known": bool(mat),
         "band_s": band(a0, days(k[si][0], mat) if mat else None), "band_p": band(a1, days(k[hi][0], mat) if mat else None)}
    if mat:
        life = max(1, days(first, mat))
        o["life_s"] = round(a0 / life * 100, 1); o["life_p"] = round(a1 / life * 100, 1)
    if cs:
        o["cs_s"] = days(cs, k[si][0])
    nxt = [p for p in puts if p >= k[si][0]]
    if nxt:
        o["put_s"] = days(k[si][0], nxt[0])
    return o


def stage_summary(feats, s150, life_time):
    def dist(rows, key):
        rr = [x for x in rows if x.get("mat_known")]
        n = len(rr)
        return {"n": n, "pct": {b: round(sum(1 for x in rr if x[key] == b) / n * 100, 1) if n else None for b in BANDS}}
    def q(rows, key):
        v = sorted(x[key] for x in rows if x.get(key) is not None)
        if len(v) < 5:
            return None
        g = lambda p: v[min(len(v) - 1, int(p * (len(v) - 1) + .5))]
        return {"n": len(v), "p25": g(.25), "med": g(.5), "p75": g(.75)}
    tot = sum(life_time.values()) or 1
    pre_put = [x for x in feats if x.get("put_s") is not None]
    return {"bands": BANDS,
            "start200": dist(feats, "band_s"), "peak200": dist(feats, "band_p"),
            "start150": dist(s150, "band_s"), "peak150": dist(s150, "band_p"),
            "time": {b: round(life_time[b] / tot * 100, 1) for b in BANDS},
            "life_s": q(feats, "life_s"), "life_p": q(feats, "life_p"),
            "age_s": q(feats, "age_s"), "age_p": q(feats, "age_p"), "cs_s": q(feats, "cs_s"),
            "put180": {"n": len(pre_put), "pct": round(sum(1 for x in pre_put if x["put_s"] <= 180) / len(pre_put) * 100, 1) if pre_put else None}}


def share(feats, base):
    """幾個簡單條件：起漲那天符合的比例 vs 平常日子符合的比例。"""
    conds = [("CB ≤ 110", lambda x: x["cb"] <= 110),
             ("溢價率 ≤ 10", lambda x: x.get("prem") is not None and x["prem"] <= 10),
             ("價內外 −15 ~ +10", lambda x: x.get("parity") is not None and -15 <= x["parity"] <= 10),
             ("母股在一年區間下半", lambda x: x.get("pos250") is not None and x["pos250"] <= 50),
             ("母股離60日高 ≤ −15", lambda x: x.get("off60") is not None and x["off60"] <= -15),
             ("轉換餘額 ≥ 90", lambda x: x.get("bal") is not None and x["bal"] >= 90),
             ("發行未滿一年", lambda x: x.get("age") is not None and x["age"] < 365)]
    out = []
    for name, fn in conds:
        a = [x for x in feats]; b = base
        def pct(rows, need):
            rr = [x for x in rows if need(x)]
            return (round(sum(1 for x in rr if fn(x)) / len(rr) * 100, 1), len(rr)) if rr else (None, 0)
        need = (lambda x: x.get("prem") is not None) if ("溢價" in name or "價內外" in name) else \
               (lambda x: x.get("pos250") is not None) if "母股" in name else \
               (lambda x: x.get("bal") is not None) if "餘額" in name else \
               (lambda x: x.get("age") is not None) if "發行" in name else (lambda x: True)
        pa, na = pct(a, need); pb, nb = pct(b, need)
        out.append({"cond": name, "start": pa, "n": na, "base": pb, "nb": nb})
    return out


if __name__ == "__main__":
    main()
