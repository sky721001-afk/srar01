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
    a = ap.parse_args()
    DEBUG = a.debug
    t0 = time.time()
    t = pd.read_csv("data/top10/top10.csv", dtype=str)
    t = t[t["股數"].str.fullmatch(r"\d+", na=False)]
    t = t[t["股東會年"] == t.groupby("代號")["股東會年"].transform("max")]
    leg = t[t["股東"].str.contains(LEG) & ~t["股東"].str.contains(EXC)].copy()
    cg = pd.read_csv(f"{OUT}/conglomerates.csv", dtype=str)
    extra = [(r.代號, PARENT[r.集團], "") for r in cg.itertuples() if r.集團 in PARENT]
    todo = [(r.代號, r.股東, r.比率) for r in leg.itertuples()] + extra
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
    anc = {}
    for code, nm, pct in todo:
        h = hc.get(nm)
        if not h or not h.get("地址"):
            continue
        g = cache.get(h["地址"])
        if not g or not g.get("lat"):
            continue
        lab = h.get("登記名稱") or nm
        lab = re.sub(r"(股份有限公司|有限公司)$", "", lab)
        row = [lab, float(pct) if pct and re.fullmatch(r"[\d.]+", pct) else None, round(float(g["lat"]), 5), round(float(g["lng"]), 5)]
        if not any(r[0] == lab for r in anc.get(code, [])):
            anc.setdefault(code, []).append(row)
    print(f"有基準點的股票 {len(anc)} 檔、{sum(map(len, anc.values()))} 個點，{'沒跑完（下一輪接著）' if stop else '全部查完'}，{time.time()-t0:.0f}s")
    for c in (a.codes.split() if a.codes else ["6248"]):
        print("  ", c, anc.get(c))
    if not a.codes:
        with open(f"{OUT}/anchors.json", "w", encoding="utf-8") as f:
            json.dump(anc, f, ensure_ascii=False, separators=(",", ":"))
    if stop:
        open("/tmp/holder_geo_more", "w").write("1")


if __name__ == "__main__":
    main()
