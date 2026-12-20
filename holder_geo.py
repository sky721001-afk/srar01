"""大股東登記地址 → 地緣第二個基準點（使用者 12-20：台鋼集團高層住台南，沛波公司在外地，但台南分點還是抓得到他們）。

1. 讀 data/top10/top10.csv，每檔取最新一年的前十大股東，只留「法人」（名稱有 公司／(股)／投資／實業…），
   排除 託管、基金、保險、銀行、信託、退休、外國名稱、財團法人、政府單位；自然人不查地址。
2. 每個法人股東到經濟部商工登記公開資料（data.gcis.nat.gov.tw，免費）查登記地址：
   先用名稱關鍵字查統編，再用統編查公司基本資料（Company_Location）。結果快取在 data/geo/holder_cache.csv。
3. 集團母公司（data/geo/conglomerates.csv 的集團 → PARENT）也當基準點，例如台鋼集團 → 台灣鋼鐵。
4. 地址用 geo.py 的 Nominatim 轉座標（同一份 geocode_cache.csv）。
5. 輸出 data/geo/anchors.json：{代號: [[股東名, 持股%, lat, lng], ...]}（不含公司本身，公司座標在 company.csv）。

python holder_geo.py --minutes 300 [--codes 6248 2012] [--debug]
"""
import argparse, csv, json, os, re, sys, time
import pandas as pd, requests
import geo

OUT = "data/geo"
HC = f"{OUT}/holder_cache.csv"
PARENT = {"台鋼集團": "台灣鋼鐵股份有限公司"}
API_KW = "https://data.gcis.nat.gov.tw/od/data/api/6BBA2268-1367-4B42-9CCA-BC17499EBE8C"
API_BASIC = "https://data.gcis.nat.gov.tw/od/data/api/5F64D864-61CB-4D0D-8AD9-492047CC1EA6"
LEG = re.compile(r"公司|\(股\)|股份|有限|投資|實業|企業|控股|開發|建設|工業|興業|科技")
EXC = re.compile(r"託管|基金|保險|銀行|退休|郵政|信託|專戶|帳戶|證券投資|ETF|指數|人壽|國庫|財政部|財團法人|勞動部|國家發展|行政院|[A-Za-z]{3,}")
TAIL = re.compile(r"(董事長|法人代表|代表人|負責人|經理|公司經理).*$")
HC_COLS = ["股東", "查詢", "統編", "登記名稱", "地址", "狀態"]
DEBUG = False
try:
    from opencc import OpenCC
    S2T = OpenCC("s2t").convert
except Exception:
    S2T = lambda s: s


def norm(name):
    """股東名 → (完整名稱, 關鍵字)"""
    n = S2T(re.sub(r"\s", "", str(name)))
    n = re.sub(r"同一人$", "", TAIL.sub("", n))
    n = n.replace("（", "(").replace("）", ")")
    n = re.sub(r"\(股\)公司|\(股\)$", "股份有限公司", n)
    n = re.sub(r"股份有限$", "股份有限公司", n)
    n = re.sub(r"\(股\)", "股份有限公司", n)
    core = re.sub(r"(股份有限公司|有限公司|公司)$", "", n)
    if not n.endswith("公司"):
        n = core + "股份有限公司"
    return n, core


_last = [0.0]


def gcis(url, filt):
    wait = 0.35 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for k in range(3):
        _last[0] = time.time()
        try:
            r = requests.get(url, params={"$format": "json", "$filter": filt, "$skip": 0, "$top": 50},
                             headers=geo.UA_WEB, timeout=30)
            if DEBUG:
                print("   GCIS", r.status_code, filt, r.text[:300])
            if r.status_code == 200:
                t = r.text.strip()
                return json.loads(t) if t else []
            if r.status_code in (429, 503):
                time.sleep(30)
        except Exception as e:
            print("   GCIS 失敗", type(e).__name__, filt)
            time.sleep(5)
    return None


def lookup(full, core):
    """回傳 (統編, 登記名稱, 地址, 狀態)"""
    d = gcis(API_KW, f"Company_Name like {core} and Company_Status eq 01")
    if d == [] and ("台" in core or "臺" in core):          # 登記名稱 台／臺 可能不同
        alt = core.replace("台", "臺") if "台" in core else core.replace("臺", "台")
        d = gcis(API_KW, f"Company_Name like {alt} and Company_Status eq 01")
        if d:
            full, core = full.replace(core, alt), alt
    if d is None:
        return "", "", "", "err"
    if not d:
        return "", "", "", "none"
    rows = [x for x in d if isinstance(x, dict)]
    pick = None
    for want in (full, core + "股份有限公司", core + "有限公司", core):
        pick = next((x for x in rows if x.get("Company_Name") == want), None)
        if pick:
            break
    if not pick and len(rows) == 1:
        pick = rows[0]
    if not pick:
        return "", "", "", "many"
    ban = pick.get("Business_Accounting_NO", "")
    addr = pick.get("Company_Location", "")
    if not addr and ban:
        b = gcis(API_BASIC, f"Business_Accounting_NO eq {ban}")
        if b:
            addr = (b[0] or {}).get("Company_Location", "") if isinstance(b[0], dict) else ""
    return ban, pick.get("Company_Name", ""), addr, "ok" if addr else "noaddr"


def load_hc():
    if not os.path.exists(HC):
        return {}
    return {r["股東"]: r for r in csv.DictReader(open(HC, encoding="utf-8"))}


def save_hc(c):
    with open(HC, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, HC_COLS)
        w.writeheader()
        for k in sorted(c):
            w.writerow({x: c[k].get(x, "") for x in HC_COLS})


def main():
    global DEBUG
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=300)
    ap.add_argument("--codes", default="")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--write", action="store_true", help="--codes 時也寫 anchors.json")
    a = ap.parse_args()
    DEBUG = a.debug
    t0 = time.time()
    t = pd.read_csv("data/top10/top10.csv", dtype=str)
    t = t[t["股數"].str.fullmatch(r"\d+", na=False)]
    leg = t[t["股東"].str.contains(LEG) & ~t["股東"].str.contains(EXC)].copy()
    cg = pd.read_csv(f"{OUT}/conglomerates.csv", dtype=str)
    extra = [(r.代號, PARENT[r.集團], "") for r in cg.itertuples() if r.集團 in PARENT]
    todo = [(r.代號, r.股東, r.比率) for r in leg.sort_values("股東會年", ascending=False).itertuples()] + extra
    if a.codes:
        cs = set(a.codes.split())
        todo = [x for x in todo if x[0] in cs]
    print(f"十大股東 {t['代號'].nunique()} 檔，法人股東 {len(leg)} 筆（{leg['股東'].nunique()} 個名稱），集團母公司 {len(extra)} 筆")
    hc = load_hc()
    cache = geo.load_cache()
    names = list(dict.fromkeys(x[1] for x in todo))
    nq = ng = 0
    stop = False
    for i, nm in enumerate(names):
        if time.time() - t0 > a.minutes * 60:
            stop = True
            break
        if nm not in hc or hc[nm].get("狀態") == "err":
            full, core = norm(nm)
            ban, reg, addr, stt = lookup(full, core)
            hc[nm] = {"股東": nm, "查詢": core, "統編": ban, "登記名稱": reg, "地址": addr, "狀態": stt}
            nq += 1
            if DEBUG or nq <= 5:
                print(f"  {nm} → {core} → {stt} {reg} {addr}")
        addr = hc[nm].get("地址", "")
        if addr and addr not in cache:
            geo.geocode(addr, cache)
            ng += 1
        if (i + 1) % 200 == 0:
            print(f"  {i+1}/{len(names)} 查商工 {nq} 查座標 {ng} {time.time()-t0:.0f}s")
            if not a.codes:
                save_hc(hc); geo.save_cache(cache)
    if not a.codes:
        save_hc(hc); geo.save_cache(cache)
    st = pd.Series([v.get("狀態", "") for v in hc.values()]).value_counts().to_dict()
    print("商工查詢結果", st)
    if not a.codes or a.write:
        build(t, leg, hc, cache, cg)
    if stop:
        open("/tmp/holder_geo_more", "w").write("1")



# ---------- 每年一份快照 + 自動找集團 ----------
BROAD = 8          # 同一個法人在超過 8 檔當大股東＝投資型（像大型投資公司），不拿來連集團、也不當基準點
GMAX = 30          # 集團超過 30 檔就不合併據點（太大，等於全台都近）
SHRINK = 1 / 3     # 這年持股不到以前最多時的 1/3（例如元太出清亞電）就不算了


def listed_ban():
    """上市櫃公司 統編 → 代號（證交所／觀測站公開資料）"""
    m = {}
    for urls in geo.COMPANY_SRC.values():
        for u in urls:
            try:
                d = geo.read_table(u)
            except Exception:
                d = None
            if not d:
                continue
            k = list(d[0].keys())
            ck = next((x for x in k if x in ("公司代號", "SecuritiesCompanyCode")), None)
            bk = next((x for x in k if "統一編號" in x or x == "UnifiedBusinessNo"), None)
            if ck and bk:
                for r in d:
                    b = re.sub(r"\D", "", str(r.get(bk, "")))
                    if b:
                        m[b] = str(r.get(ck, "")).strip()
                break
    print("上市櫃統編", len(m))
    return m


def city(addr):
    x = geo.clean_addr(addr) if addr else ""
    mm = re.match(r"(.{2}[市縣])", x.replace("台", "臺"))
    return mm.group(1) if mm else ""


def build(t, leg, hc, cache, cg):
    comp = pd.read_csv(f"{OUT}/company.csv", dtype=str)
    comp = comp[comp["lat"].notna() & (comp["lat"] != "")]
    cxy = {r.代號: (r.名稱, round(float(r.lat), 5), round(float(r.lng), 5), city(r.地址)) for r in comp.itertuples()}
    ban2code = listed_ban()

    def pt(nm):
        h = hc.get(nm)
        if not h or not h.get("地址") or not h.get("統編"):
            return None
        g = cache.get(h["地址"])
        if not g or not g.get("lat"):
            return None
        lab = re.sub(r"(股份有限公司|有限公司)$", "", h.get("登記名稱") or nm)
        return h["統編"], lab, round(float(g["lat"]), 5), round(float(g["lng"]), 5), city(h["地址"])

    leg = leg.copy()
    leg["股數"] = leg["股數"].astype(float)
    leg["y"] = leg["股東會年"].astype(int)
    years = sorted(leg["y"].unique())
    par = {}
    for r in cg.itertuples():
        if r.集團 in PARENT:
            par.setdefault(r.代號, []).append(PARENT[r.集團])
    out = {"snap": [], "s": {}, "gp": {}, "groups": {}}
    for Y in years:
        snap = f"{Y}/07/01"            # 年報 6 月底前出來，7/1 起才用（回測不偷看）
        rows = {}
        gb = dict(list(leg[leg["y"] <= Y].groupby("代號")))
        for code in sorted(set(gb) | set(par)):
            g = gb.get(code)
            hold = []
            if g is not None and g["y"].max() >= Y - 1:
                yy = g["y"].max(); cur = g[g["y"] == yy]
            else:
                cur = leg.iloc[0:0]
            for r in cur.itertuples():
                prev = g[(g["y"] < r.y) & (g["股東key"] == r.股東key)]["股數"].max()
                if prev == prev and r.股數 < prev * SHRINK:
                    continue
                p = pt(r.股東)
                if p:
                    hold.append((*p, float(r.比率) if re.fullmatch(r"[\d.]+", str(r.比率)) else None))
            for nm in par.get(code, []):
                p = pt(nm)
                if p:
                    hold.append((*p, None))
            if hold:
                rows[code] = hold
        cnt = {}
        for hs in rows.values():
            for b in {h[0] for h in hs}:
                cnt[b] = cnt.get(b, 0) + 1
        pban = {pt(nm)[0] for v in par.values() for nm in v if pt(nm)}          # 集團母公司不算投資型
        broad = {b for b, n in cnt.items() if n > BROAD and b not in ban2code and b not in pban}
        rows = {c: [h for h in hs if h[0] not in broad] for c, hs in rows.items()}
        # 集團：上市櫃公司當大股東 → 連在一起；兩檔共同法人大股東 ≥2 家 → 連在一起
        up = {}
        def f(x):
            up.setdefault(x, x)
            while up[x] != x:
                up[x] = up[up[x]]; x = up[x]
            return x
        def u(a_, b_):
            up[f(a_)] = f(b_)
        own = {}
        for c, hs in rows.items():
            for h in hs:
                lc = ban2code.get(h[0])
                if lc and lc != c:
                    u(c, lc)
                own.setdefault(h[0], set()).add(c)
        pc = {}
        for c, v in par.items():                      # 同一個集團母公司（conglomerates.csv）→ 連在一起
            if c in rows:
                for nm in v:
                    pc.setdefault(nm, []).append(c)
        for v in pc.values():
            for c in v[1:]:
                u(v[0], c)
        cs = list(rows)
        sets = {c: {h[0] for h in rows[c]} for c in cs}
        for i, c1 in enumerate(cs):
            for c2 in cs[i + 1:]:
                if len(sets[c1] & sets[c2]) >= 2:
                    u(c1, c2)
        comps = {}
        for c in set(up):
            comps.setdefault(f(c), set()).add(c)
        gp, gid_of, info = {}, {}, []
        for k, (root, mem) in enumerate(sorted(comps.items(), key=lambda kv: -len(kv[1]))):
            if len(mem) < 2 or len(mem) > GMAX:
                if len(mem) > GMAX:
                    print(f"  {snap} 集團太大不合併：{len(mem)} 檔")
                continue
            pts = {}
            for c in mem:
                if c in cxy:
                    pts["c" + c] = [cxy[c][0], cxy[c][1], cxy[c][2], cxy[c][3]]
                for h in rows.get(c, []):
                    pts[h[0]] = [h[1], h[2], h[3], h[4]]
            names_ = {}
            for c in mem:
                for h in rows.get(c, []):
                    names_[h[1]] = names_.get(h[1], 0) + 1
            lab = max(names_, key=names_.get) if names_ else cxy.get(sorted(mem)[0], ("",))[0]
            gid = f"g{k}"
            gp[gid] = list(pts.values())
            for c in mem:
                gid_of[c] = gid
            info.append({"id": gid, "n": lab, "m": sorted(mem), "pts": len(pts),
                         "city": sorted({p[3] for p in pts.values() if p[3]})})
        out["snap"].append(snap)
        out["gp"][snap] = gp
        out["groups"][snap] = info
        for c in set(rows) | set(gid_of):
            out["s"].setdefault(c, {})[snap] = {"h": [[h[1], h[5], h[2], h[3]] for h in rows.get(c, [])], "g": gid_of.get(c, "")}
        print(f"  快照 {snap}：有大股東座標 {len(rows)} 檔，集團 {len(info)} 個（{sum(len(i['m']) for i in info)} 檔），投資型法人 {len(broad)} 個不算")
        for i in info[:8]:
            print(f"    {i['n']}：{len(i['m'])} 檔 {','.join(i['m'][:10])}  據點 {i['pts']} 個 {'、'.join(i['city'])}")
    with open(f"{OUT}/anchors.json", "w", encoding="utf-8") as fo:
        json.dump(out, fo, ensure_ascii=False, separators=(",", ":"))
    last = out["snap"][-1] if out["snap"] else None
    for c in ("6248", "3085", "8039", "4939"):
        print("   ", c, json.dumps(out["s"].get(c, {}).get(last), ensure_ascii=False)[:300])


if __name__ == "__main__":
    main()
