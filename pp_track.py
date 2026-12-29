"""大人蹤「私募」切換的資料：自家人私募追蹤名單 → data/pp/pp_track.json
- 即將繳款：近 15 個月董事會通過、還沒繳款、申報表勾「應募人含內部人或關係人」或名單有董事長的普通股私募（pp_pending.csv）。
- 追蹤名單：近 3 年繳款、自家人認購的普通股私募（pp_detail.csv）。
  自家人＝認購金額>0 的應募人裡，關係欄寫董事長／董監／經理人／大股東／法人股東／關係人／內部人（不含「增資後成為大股東」），
  或法人應募人的商工登記負責人／董監名字對上這檔的內部人（gcis_subs.csv、內部人申報 data/insider_p）。
- 家族市場淨買：內部人申報「頭」是那些自家人的列（本人、配偶未成年子女、利用他人名義），加上自家公司本身，
  從繳款前 6 個月到最新申報月的集中市場淨買（張）；最近 3 個申報月合計淨賣＝家族在賣。
- 私募價、現價都換成還原價（adjust.py；除權息、減資、變更面額）。
"""
import csv, glob, html, json, os, re, unicodedata, datetime
import numpy as np, pandas as pd
import adjust

D = "data/pp"
nf = lambda s: unicodedata.normalize("NFKC", str(s if s == s else "") if s is not None else "")
ROW = re.compile(r"(?:(?<=\s)|^)(\S{1,60}?)\s+([\d,]+\.\d{3})\s+([\d.]+)\s+([\d.]+)\s+(\S+)")
NEG = re.compile(r"^(非|無|不是|否)")
INS_RE = re.compile(r"董事|監察人|經理|大股東|法人股東|關係人|內部人")
FAM_RE = re.compile(r"配偶|子|女|親等|親屬|家|兄|弟|姊|妹|父|母")


def addm(ym, k):
    y, m = divmod(ym, 100); t = y * 12 + m - 1 + k
    return (t // 12) * 100 + t % 12 + 1


def clean_name(n):
    n = re.sub(r"^[^\u4e00-\u9fffA-Za-z]*", "", n)
    return re.sub(r"^[一二三四五六七八九十\d]+[).、．]", "", n)


BAD = re.compile(r"銀行|保險|證券|投信|投顧|基金|信託|人壽")
CO = re.compile(r"([\u4e00-\u9fffA-Za-z0-9()（）]{2,30}?(?:股份)?有限公司)")


def norm_co(n):
    n = nf(n).replace(" ", "").replace("臺", "台").replace("(股)", "股份有限").replace("（股）", "股份有限")
    return n.replace("股份有限有限公司", "股份有限公司")


def make_listed(names):
    """上市櫃公司全名 → (代號, 簡稱)；應募人名字要和全名完全一樣才算集團（data/pp/co_full.csv）。"""
    full = {}
    f = f"{D}/co_full.csv"
    if os.path.exists(f):
        for r in pd.read_csv(f, dtype=str, encoding="utf-8-sig").fillna("").itertuples():
            full[norm_co(r.全名)] = (r.代號, nf(names.get(r.代號, r.簡稱) or r.簡稱).replace("*", ""))

    def listed(nm):
        nm = nm if "(股)" in nm or "（股）" in nm else re.sub(r"\(.*?\)|（.*?）", "", nm)
        if BAD.search(nm): return None
        return full.get(norm_co(nm))
    return listed


def find_groups(text, self_code, listed):
    """應募人文字裡的上市櫃公司（後面緊跟持股 % 的是『法人應募人的股東』，不算）。"""
    out = []
    t = nf(text)
    for m in CO.finditer(t):
        nm = re.sub(r"^.*?(?:[:：、,，/]|\d[.)、])", "", m.group(1))
        nm = re.sub(r"^[()（）]+", "", nm)
        if re.match(r"\s*[\d.]+\s*%", t[m.end():m.end() + 10]):
            continue
        hit = listed(nm)
        if hit and hit[0] != self_code and hit[1] not in out:
            out.append(hit[1])
    return out


def load_prices():
    fs = sorted(glob.glob("data/hist/price_202[23].csv.gz")) + sorted(glob.glob("data/price_20*.csv"))[-4:]   # 宣布日可能早於 2023/12
    p = pd.concat([pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig", usecols=["日期", "代號", "高", "低", "收", "成交股數"]) for f in fs])
    p = p[p["收"] > 0].drop_duplicates(["代號", "日期"], keep="last").sort_values(["代號", "日期"])
    return p


def main():
    names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig")[["代號", "名稱"]].values)
    listed = make_listed(names)
    det = pd.read_csv(f"{D}/pp_detail.csv", dtype=str, encoding="utf-8-sig")
    det = det[det["狀態"] == "ok"].copy()
    det["pay"] = det["繳款日"].fillna("")
    lst = pd.read_csv(f"{D}/pp_list.csv", dtype=str, encoding="utf-8-sig")
    mk = lst.drop_duplicates("代號").set_index("代號")["市場"].to_dict()
    gc = pd.read_csv(f"{D}/gcis_subs.csv", dtype=str).fillna("") if os.path.exists(f"{D}/gcis_subs.csv") else pd.DataFrame(columns=["名稱", "負責人", "董監"])
    GC = {}
    for r in gc.itertuples():
        ppl = {nf(r.負責人)} if r.負責人 else set()
        for x in r.董監.split("|"):
            q = x.split(":")
            for v in q[1:3]:
                if v: ppl.add(nf(v))
        GC[nf(r.名稱)] = (nf(r.負責人), ppl)
    # 內部人
    fs = [f for f in sorted(glob.glob("data/insider_p/*.csv")) if "done" not in f]
    ins = pd.concat([pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig").assign(ym=int(os.path.basename(f)[:5])) for f in fs[-60:]])
    for c in ("姓名", "頭", "身份別", "頭身份"):
        ins[c] = ins[c].map(nf)
    ins["who"] = ins["姓名"].where(ins["姓名"] != "", ins["頭"] + "★")
    ins = ins.drop_duplicates(["代號", "ym", "who", "集中增", "集中減"])
    ins["net"] = (ins["集中增"] - ins["集中減"]) / 1000
    ins["ad"] = (ins["ym"] // 100 + 1911) * 100 + ins["ym"] % 100
    LAST_INS = int(ins["ad"].max())
    INS = {k: v for k, v in ins.groupby("代號")}
    # 價格
    P = load_prices()
    last_day = P["日期"].max()
    G = {k: (v["日期"].values, v["收"].values.astype(float), v["成交股數"].values.astype(float)) for k, v in P.groupby("代號")}
    today = datetime.datetime.strptime(last_day, "%Y/%m/%d")
    ALLDAYS = np.sort(P["日期"].unique())
    HL = {k: (v["高"].values.astype(float), v["低"].values.astype(float)) for k, v in P.groupby("代號")}

    def entry_on(co, d):
        """繳款日（或之後）第一個買得到的日子：一字鎖漲停（高＝低、漲 9.5% 以上）就往後順延。"""
        ds, c, _ = G[co]; hi, lo = HL[co]
        i = int(np.searchsorted(ds, d, side="left"))
        while i < len(ds):
            locked = i > 0 and hi[i] == lo[i] and c[i] / c[i - 1] - 1 >= 0.095
            if not locked: return i
            i += 1
        return None
    since = (today - datetime.timedelta(days=365 * 3 + 1)).strftime("%Y/%m/%d")

    def px_on(co, d):
        if co not in G: return None, None
        ds, c, v = G[co]; i = np.searchsorted(ds, d, side="right") - 1
        return (i, c[i]) if i >= 0 else (None, None)

    tracked = []
    for r in det[det["pay"] >= since].drop_duplicates(["代號", "pay", "股數"]).itertuples():
        co, pay = r.代號, r.pay
        s = nf(r.應募人原文)
        pm = int(pay.replace("/", "")) // 100
        near = INS.get(co, ins.iloc[0:0])
        near = near[(near["ad"] >= addm(pm, -24)) & (near["ad"] <= addm(pm, 24))]
        people = (set(near["頭"]) | set(near["姓名"])) - {""}
        chair_heads = set(near.loc[near["身份別"].str.contains("董事長") | near["頭身份"].str.contains("董事長"), "頭"]) - {""}
        heads, subs = set(), []
        for m in ROW.finditer(s):
            amt = float(m.group(2).replace(",", "")); nm = clean_name(m.group(1)); rel = m.group(5)
            if amt <= 0: continue
            kind = ""
            if not NEG.match(rel) and "董事長" in rel:
                corp = bool(re.search(r"公司|Limited|LTD|Ltd|Inc|Corp", nm))
                kind = "董事長的公司" if corp else ("董事長家人" if FAM_RE.search(rel.replace("董事長", "")) else "董事長本人")
                heads |= chair_heads
            elif not NEG.match(rel) and not re.search(r"後.*大股東|成為", rel) and INS_RE.search(rel):
                corp = bool(re.search(r"公司|Limited|LTD|Ltd|Inc|Corp", nm))
                if re.search(r"大股東|法人股東", rel):
                    kind = "大股東"
                elif re.search(r"董事|監察人", rel):
                    kind = "董監" + ("（法人）" if corp else "")
                elif re.search(r"經理", rel):
                    kind = "經理人"
                else:
                    kind = "關係人" + ("的公司" if corp else "")
                heads |= set(near.loc[(near["姓名"] == nm) | (near["頭"] == nm), "頭"]) | ({nm} if nm in people else set())
            g = GC.get(nm)
            if g:
                hit = g[1] & people
                if hit:
                    hh = set(near.loc[near["姓名"].isin(hit) | near["頭"].isin(hit), "頭"])
                    heads |= hh | ({nm} if nm in people else set())
                    kind = ("董事長的公司" if hh & chair_heads else "自家公司") + f"（{g[0] or '、'.join(sorted(hit))}）"
            if kind:
                lh = listed(nm) if re.search("公司", nm) else None   # (代號, 簡稱)
                subs.append(dict(n=nm[:28], k=kind, a=round(amt / 1e8, 2), **({"g": lh[1]} if lh and lh[0] != co else {})))
        heads -= {""}
        if not subs:
            continue
        i0, c0 = px_on(co, pay)
        if i0 is None: continue
        ds, cl, vol = G[co]
        if ds[-1] < ALLDAYS[-10]:
            continue                                    # 已停止交易（下市、合併）
        fp, _ = adjust.factors([co], [pay])
        ei = entry_on(co, pay)
        if ei is not None:
            fe, _ = adjust.factors([co], [ds[ei]])
            since_pay = round((cl[-1] / (cl[ei] * fe[0]) - 1) * 100, 1)
        else:
            since_pay = None
        ad = int(r.決議日); ann_d = f"{ad // 10000 + 1911}/{ad // 100 % 100:02d}/{ad % 100:02d}"
        ai = entry_on(co, ann_d) if ann_d >= ds[0] else None
        if ai is not None:
            fa, _ = adjust.factors([co], [ds[ai]])
            since_ann = round((cl[-1] / (cl[ai] * fa[0]) - 1) * 100, 1)
        else:
            since_ann = None
        ppx = float(r.單價 or 0)
        cap = float(r.實收資本額 or 0) / 10 * c0
        amt = float(r.金額 or 0)
        fam = INS.get(co, ins.iloc[0:0])
        fam = fam[fam["頭"].isin(heads) & (fam["ad"] >= addm(pm, -6))]
        mon = fam.groupby("ad")["net"].sum()
        last3 = sum(mon.get(addm(LAST_INS, -k), 0) for k in range(3))
        famnet = float(mon.sum())
        day_i = np.searchsorted(ds, pay, side="left")
        tracked.append(dict(
            c=co, n=names.get(co, ""), mk=mk.get(co, ""), pay=pay, ann=r.決議日,
            ppx=round(ppx * fp[0], 2), ppx_raw=ppx, now=float(cl[-1]),
            vs=round((cl[-1] / (ppx * fp[0]) - 1) * 100, 1) if ppx else None,
            amt=round(amt / 1e8, 2), ratio=round(amt / cap * 100, 1) if cap else None,
            cap=round(cap / 1e8, 1), px_pay=float(c0), sp=since_pay,
            sp_day=str(ds[ei]) if ei is not None else "", ann_d=ann_d, sa=since_ann,
            sa_day=str(ds[ai]) if ai is not None else "",
            subs=subs, chair=int(any(x["k"].startswith("董事長") for x in subs)),
            fam=round(famnet), fam_last3=round(last3), selling=int(last3 < 0 and famnet != 0),
            low=int(c0 < 20 and cap < 20e8 and amt > cap * 0.3),
            fresh=int(len(ALLDAYS) - np.searchsorted(ALLDAYS, pay, side="left") <= 5),
            val=round(float(np.nanmean(vol[-20:] * cl[-20:])) / 1e4),
        ))
    # 同一天繳款的多筆（分次、不同價格同日）合成一列
    merged = {}
    for t in tracked:
        k = (t["c"], t["pay"])
        if k not in merged:
            merged[k] = t; continue
        m = merged[k]
        m["amt"] = round(m["amt"] + t["amt"], 2)
        if m["ratio"] is not None and t["ratio"] is not None: m["ratio"] = round(m["ratio"] + t["ratio"], 1)
        for s_ in t["subs"]:
            hit = next((x for x in m["subs"] if x["n"] == s_["n"] and x["k"] == s_["k"]), None)
            if hit: hit["a"] = round(hit["a"] + s_["a"], 2)
            else: m["subs"].append(s_)
        for f in ("chair", "low", "fresh"): m[f] = max(m[f], t[f])
        m["low"] = int(m["low"] or (m["px_pay"] < 20 and m["cap"] < 20 and m["ratio"] and m["ratio"] > 30))
    tracked = sorted(merged.values(), key=lambda x: x["pay"], reverse=True)

    upcoming = []
    pf = f"{D}/pp_pending.csv"
    paid_by_dec = {}
    for r in det.itertuples():
        paid_by_dec.setdefault((r.代號, r.決議日), []).append(r.pay)
    tday = int(last_day.replace("/", ""))
    # 過去紀錄：每家公司普通股私募的決議（股東會、董事會）次數 vs 真的有繳款的次數
    DEC = {}
    for r in lst[lst["種類"] == "普通股"].dropna(subset=["決議日"]).itertuples():
        DEC.setdefault(r.代號, set()).add(int(r.決議日))
    for r in pd.read_csv(f"{D}/pp_pending.csv", dtype=str, encoding="utf-8-sig").itertuples() if os.path.exists(f"{D}/pp_pending.csv") else []:
        DEC.setdefault(r.代號, set()).add(int(r.決議日))
    DEC = {k: sorted(v) for k, v in DEC.items()}
    if os.path.exists(pf):
        pend = pd.read_csv(pf, dtype=str, encoding="utf-8-sig").fillna("")
        seen = set()
        for r in pend.itertuples():
            grp = find_groups(r.應募人原文, r.代號, listed)
            if not (r.內部人勾選 == "是" or r.董事長 == "是" or grp):
                continue                                # 外人（非集團、非自家人）不列
            dd = int(r.決議日); ad = f"{dd // 10000 + 1911}/{dd // 100 % 100:02d}/{dd % 100:02d}"
            adi = int(ad.replace("/", ""))
            dl = adi + 10000 + 300                      # 期限約＝決議日＋15 個月（股東會決議後一年內要辦完）
            if dl % 10000 // 100 > 12: dl += 10000 - 1200
            pays = sorted(paid_by_dec.get((r.代號, r.決議日), []))
            if r.訂價日 and not (pays and pays[-1] >= r.訂價日):
                late = (pd.Timestamp(str(tday)) - pd.Timestamp(r.訂價日)).days
                st = "訂價後未繳" if late > 21 else "已訂價"   # 過去 1,758 筆：8 成在訂價後 14 天內繳款
            elif pays:
                last_pay = int(pays[-1].replace("/", ""))
                if (pd.Timestamp(str(tday)) - pd.Timestamp(str(last_pay))).days > 10:
                    continue                            # 已繳款超過 10 天：在下面主名單
                st = "已繳款"
            elif tday > dl:
                st = "逾期未辦"
            else:
                st = "已通過"
            # 以「年」算：資料裡（2006 起）有幾年通過私募、其中幾年真的繳款（同一年股東會＋董事會只算一次）
            cy = int(r.決議日) // 10000
            past = [x for x in DEC.get(r.代號, []) if x // 10000 < cy]
            yrs = sorted({x // 10000 for x in past})
            paid_y = {x // 10000 for x in past if (r.代號, str(x)) in paid_by_dec}
            past, past_paid = yrs, len(paid_y & set(yrs))
            key = (r.代號, r.決議日, r.年度, r.期別)
            if key in seen: continue
            seen.add(key)
            seg = nf(r.應募人原文)
            mm = re.search(r"(?:名單|應募人為|暫訂為)[^：:︰]*[：:︰]\s*(.{0,160})", seg)
            who = (mm.group(1) if mm else seg[9:200])
            who = html.unescape(who)
            who = re.sub(r"-{3,}|應募人(名稱)?\s*與(本)?公司之關係|^[\s:：]+|註[一二三四五六七]:.*", " ", who)
            who = re.sub(r"\s+", " ", who).strip()
            upcoming.append(dict(c=r.代號, n=names.get(r.代號, r.名稱), ann=ad, st=st,
                                 dl=f"{dl // 10000}/{dl // 100 % 100:02d}", price_day=r.訂價日, price=r.訂價,
                                 sh=round(float(r.股數) / 1000) if r.股數 else None,
                                 pay=pays[-1] if st == "已繳款" else "",
                                 chair=int(r.董事長 == "是"), who=who[:160],
                                 ins=int(r.內部人勾選 == "是" or r.董事長 == "是"), grp=grp[:3],
                                 hist=[len(past), past_paid], rare=int(len(past) >= 2 and past_paid * 3 <= len(past)),
                                 new=int((pd.Timestamp(str(tday)) - pd.Timestamp(str(adi))).days <= 14),
                                 now=float(G[r.代號][1][-1]) if r.代號 in G else None))
        order = {"已訂價": 0, "已繳款": 1, "已通過": 2, "訂價後未繳": 3, "逾期未辦": 4}
        upcoming.sort(key=lambda x: (order[x["st"]], -int((x["price_day"] or x["ann"]).replace("/", ""))))
    # 提醒用：每列第一次出現在名單的日期（台灣日期）。新出現＝first 等於 run
    run = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).strftime("%Y/%m/%d")
    sf = f"{D}/pp_seen.csv"
    seen_d = dict(pd.read_csv(sf, dtype=str).values) if os.path.exists(sf) else {}
    first_run = not seen_d
    for t in tracked:
        t["td"] = int(len(ALLDAYS) - np.searchsorted(ALLDAYS, t["pay"], side="left") - 1)   # 繳款日到最新交易日隔幾個交易日（0＝最新交易日）
        k = f"T|{t['c']}|{t['pay']}"
        t["first"] = seen_d.setdefault(k, "" if first_run else run)
    for u in upcoming:
        k = f"U|{u['c']}|{u['ann']}|{u['st']}"
        u["first"] = seen_d.setdefault(k, "" if first_run else run)
    pd.DataFrame(sorted(seen_d.items()), columns=["key", "first"]).to_csv(sf, index=False)
    alerts = [dict(kind="剛繳款", c=t["c"], n=t["n"], pay=t["pay"], who="、".join(x["k"] for x in t["subs"][:3]),
                   ratio=t["ratio"], fam=t["fam"], low=t["low"]) for t in tracked if t["first"] == run and t["fresh"]]
    alerts += [dict(kind="剛公告", c=u["c"], n=u["n"], ann=u["ann"], grp=u["grp"]) for u in upcoming
               if u["first"] == run and u["grp"] and u["st"] == "已通過"]
    alerts += [dict(kind=u["st"], c=u["c"], n=u["n"], ann=u["ann"], grp=u["grp"]) for u in upcoming
               if u["first"] == run and u["st"] in ("已訂價", "訂價後未繳", "逾期未辦")]
    # 近 4 季 EPS（data/finance_YYYY.csv 單季 EPS）：合計、最新一季、剛由虧轉盈（最新一季 > 0、前一季 < 0）
    fins = sorted(glob.glob("data/finance_20*.csv"))[-3:]
    EPS = {}
    if fins:
        fe = pd.concat([pd.read_csv(f, dtype={"代號": str}, encoding="utf-8-sig", usecols=["季別", "季序", "代號", "EPS"]) for f in fins])
        fe = fe.dropna(subset=["EPS"]).drop_duplicates(["代號", "季序"], keep="last").sort_values(["代號", "季序"])
        for co, v in fe.groupby("代號"):
            q = v.季序.values; e = v.EPS.values.astype(float)
            qi = (q // 10) * 4 + q % 10
            if len(q) < 4 or qi[-1] - qi[-4] != 3: continue
            EPS[co] = dict(eps4=round(float(e[-4:].sum()), 2), epsq=round(float(e[-1]), 2), eq=str(v.季別.values[-1]),
                           turn=bool(e[-1] > 0 and e[-2] < 0))
    for row in upcoming + tracked:
        row.update(EPS.get(row["c"], {}))
    out = dict(updated=last_day, run=run, ins_month=LAST_INS, alerts=alerts, upcoming=upcoming, tracked=tracked,
               bt=dict(note="2017 後回測：自家人認購＋家族市場淨買≥50張，3年內曾翻倍 66%、抱3年勝率 69%（42 筆）；抱1年勝率不到五成。"))
    def clean(o):
        if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
        if isinstance(o, list): return [clean(v) for v in o]
        if isinstance(o, float) and not np.isfinite(o): return None
        return o
    with open(f"{D}/pp_track.json", "w", encoding="utf-8") as f:
        json.dump(clean(out), f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print("即將繳款", len(upcoming), "追蹤", len(tracked), "家族在賣", sum(t["selling"] for t in tracked), "剛繳款", sum(t["fresh"] for t in tracked))


if __name__ == "__main__":
    main()
