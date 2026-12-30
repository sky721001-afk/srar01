"""地緣分點用的座標資料 → data/geo/

1. 公司地址：證交所「上市公司基本資料」、櫃買中心「上櫃公司基本資料」開放資料（住址欄）。
2. 券商地址：證交所開放資料 OpenData_BRK01（總公司）、OpenData_BRK02（分公司），用證券商代號對應。
3. 富邦/康和網頁上的分點名稱（例如「凱基-台北」）→ 證券商代號：MoneyDJ 券商清單。
4. 地址轉座標：OpenStreetMap Nominatim（免費，每秒最多 1 次，結果存在 data/geo/geocode_cache.csv，
   之後只查新地址或改過的地址）。查不到門牌就退到路名，再退到鄉鎮區。

輸出：
  data/geo/company.csv  代號,名稱,地址,lat,lng,精度
  data/geo/branch.csv   分點,代號,地址,lat,lng,精度      （分點 = 富邦網頁上的名稱）
  精度：1 門牌附近、2 同一條路、3 鄉鎮區中心、空白＝沒查到
這支程式不會讓流程失敗：任何一個來源抓不到就保留舊檔。
"""
import argparse
import csv
import io
import math
import os
import re
import sys
import time

import requests

OUT = "data/geo"
CACHE = f"{OUT}/geocode_cache.csv"
UA_WEB = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
# Nominatim 要求寫明用途、不要用瀏覽器假身分
UA_GEO = {"User-Agent": "tw-stock-geo/1.0 (personal research; cached, 1 req/s)", "Accept-Language": "zh-TW"}

COMPANY_SRC = {
    "上市": ["https://mopsfin.twse.com.tw/opendata/t187ap03_L.csv", "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"],
    # 櫃買 openapi 的地址是英文，先用公開資訊觀測站的中文 csv
    "上櫃": ["https://mopsfin.twse.com.tw/opendata/t187ap03_O.csv", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O"],
}
BRK_SRC = {
    "總公司": ["https://openapi.twse.com.tw/v1/brokerService/brokerList"],
    "分公司": ["https://mopsfin.twse.com.tw/opendata/OpenData_BRK02.csv"],
}
DJ_HOSTS = ["https://fubon-ebrokerdj.fbs.com.tw", "https://concords.moneydj.com"]
DJ_PATHS = ["/z/js/zbrokerjs.djjs", "/z/js/zbrokerjs.js"]


def log(*a):
    print(*a, flush=True)


def get(url, **kw):
    r = requests.get(url, headers=kw.pop("headers", UA_WEB), timeout=kw.pop("timeout", 40), **kw)
    r.raise_for_status()
    return r


def decode(b):
    for enc in ("utf-8-sig", "cp950", "big5"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "replace")


# ---------- 公司 ----------
def fetch_companies():
    rows = {}
    for label, urls in COMPANY_SRC.items():
        data = None
        for u in urls:
            try:
                d = read_table(u)
                if d:
                    data = d
                    break
            except Exception as e:
                log(f"  {u} 失敗：{type(e).__name__}")
        if not data:
            log(f"公司 {label}：取不到")
            continue
        keys = list(data[0].keys())
        ck = next((k for k in keys if k in ("公司代號", "SecuritiesCompanyCode")), None)
        nk = next((k for k in keys if k in ("公司簡稱", "CompanyAbbreviation")), None)
        ak = next((k for k in keys if k in ("住址", "Address", "地址")), None)
        if not ak or not ck:
            log(f"公司 {label}：找不到地址欄位，欄位有 {keys}")
            continue
        for r in data:
            c = str(r.get(ck, "")).strip()
            if c:
                rows[c] = {"代號": c, "名稱": str(r.get(nk, "")).strip(), "地址": clean_space(r.get(ak, "")), "市場": label}
        log(f"公司 {label}：{len(data)} 筆，例：{data[0].get(ck)} {data[0].get(ak)}")
    return rows


def clean_space(s):
    return re.sub(r"\s+", "", str(s or "")).replace("　", "")


# ---------- 券商 ----------
def read_table(u):
    r = get(u)
    if u.endswith(".csv"):
        t = decode(r.content)
        return list(csv.DictReader(io.StringIO(t)))
    d = r.json()
    return d if isinstance(d, list) else []


def fetch_brokers():
    """回傳 {證券商代號: {名稱, 地址}}"""
    out = {}
    for label, urls in BRK_SRC.items():
        rows = None
        for u in urls:
            try:
                rows = read_table(u)
                if rows:
                    break
            except Exception as e:
                log(f"  {u} 失敗：{type(e).__name__}")
        if not rows:
            log(f"券商 {label}：取不到")
            continue
        keys = list(rows[0].keys())
        log(f"券商 {label} 欄位：{keys}，第一筆：{rows[0]}")
        ck = next((k for k in keys if "代號" in k or k == "Code"), None)
        nk = next((k for k in keys if "名稱" in k or "簡稱" in k or k == "Name"), None)
        ak = next((k for k in keys if "地址" in k or k == "Address"), None)
        if not (ck and nk and ak):
            log(f"券商 {label}：欄位對不上，跳過")
            continue
        for r in rows:
            c = str(r[ck]).strip()   # 代號分大小寫（永豐金 9A9G 天母、9A9g 內湖），不能轉大寫
            a = clean_space(r[ak])
            if c:
                out[c] = {"名稱": clean_space(r[nk]), "地址": a, "類別": label}
        log(f"券商 {label}：{len(rows)} 筆，欄位 {keys}，例：{rows[0]}")
    return out


def fetch_dj_names():
    """MoneyDJ 券商清單 → {網頁名稱: 證券商代號}"""
    for h in DJ_HOSTS:
        for p in DJ_PATHS:
            try:
                t = decode(get(h + p, timeout=30).content)
            except Exception as e:
                log(f"  {h}{p} 失敗：{type(e).__name__}")
                continue
            pairs = re.findall(r"([0-9A-Za-z]{4}),([^!;'\",]+)", t)
            if len(pairs) > 100:
                m = {}
                for code, name in pairs:
                    m.setdefault(name.strip(), code)   # 分大小寫
                log(f"MoneyDJ 券商清單 {h}{p}：{len(m)} 個名稱，例：{list(m.items())[:5]}")
                return m
            log(f"  {h}{p} 內容看不懂（{len(pairs)} 組），前 200 字：{t[:200]!r}")
    return {}


def branch_names_seen(root="data/branch"):
    """repo 裡最近幾個月實際出現過的分點名稱"""
    seen = set()
    if not os.path.isdir(root):
        return seen
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.endswith(".csv") and f != "index.csv":
                try:
                    with open(os.path.join(dp, f), encoding="utf-8-sig") as fh:
                        for r in csv.DictReader(fh):
                            seen.add(r["分點"])
                except Exception:
                    pass
    return seen


def norm_brk(s):
    s = re.sub(r"(股份有限公司|證券|分公司|有限公司|綜合|\(.*?\)|（.*?）)", "", s)
    return s.replace("台", "臺").replace("-", "")


# ---------- 地址轉座標 ----------
CITY = r"(臺北市|台北市|新北市|桃園市|臺中市|台中市|臺南市|台南市|高雄市|基隆市|新竹市|嘉義市|新竹縣|苗栗縣|彰化縣|南投縣|雲林縣|嘉義縣|屏東縣|宜蘭縣|花蓮縣|臺東縣|台東縣|澎湖縣|金門縣|連江縣)"
FW = str.maketrans("０１２３４５６７８９－", "0123456789-")
DIST = r"(.{1,3}?區|.{1,3}?[鄉鎮市])"
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


# 證交所券商地址有不少還是改制前的舊名（例如「彰化縣員林鎮」2015 年起是員林市、
# 「台中縣沙鹿鎮」2010 年起是臺中市沙鹿區），地圖查不到舊名，先換成現在的名稱
OLD_COUNTY = {"臺北縣": "新北市", "臺中縣": "臺中市", "臺南縣": "臺南市", "高雄縣": "高雄市", "桃園縣": "桃園市"}
OLD_TOWN = {"彰化縣員林鎮": "彰化縣員林市", "苗栗縣頭份鎮": "苗栗縣頭份市", "新竹縣竹北鄉": "新竹縣竹北市"}


def new_admin(a):
    for o, n in OLD_TOWN.items():
        a = a.replace(o, n)
    m = re.search(r"(臺北縣|臺中縣|臺南縣|高雄縣|桃園縣)([^區]{1,3}?)[鄉鎮市]", a)
    if m:
        a = a[:m.start()] + OLD_COUNTY[m.group(1)] + m.group(2) + "區" + a[m.end():]
    # 縣名改了、鄉鎮市沒改（例如「新北市三重市」）
    m = re.search(r"(新北市|臺中市|臺南市|高雄市|桃園市)([^區市縣]{1,3}?)[鄉鎮市](?!場|集|政|府|民|中|區)", a)
    if m and not re.match(r"[^區]{1,3}?區", a[m.end(1):]):
        a = a[:m.end(1)] + m.group(2) + "區" + a[m.end():]
    return a


def clean_addr(a):
    a = clean_space(a).translate(FW)
    a = re.sub(r"^\d{3,6}", "", a)                 # 郵遞區號
    a = re.sub(r"^(中華民國|臺灣省|台灣省|台灣|臺灣)", "", a)
    a = re.sub(r"[（(].*?[)）]", "", a)
    a = a.replace("台", "臺").replace("巿", "市")
    a = new_admin(a)
    a = re.sub(r"(\d+)之\d+號", r"\1號", a)
    a = re.sub(r"號.*$", "號", a)                  # 樓層、室、之幾 都不要
    m = re.search(CITY, a)
    if m and m.start() > 0:                         # 例如「新竹科學工業園區新竹市…」
        a = a[m.start():]
    return a


def addr_levels(a):
    """回傳 [(查詢字串, 精度)]，由細到粗"""
    a = clean_addr(a)
    out = []
    if "號" in a and os.environ.get("GEO_HOUSE"):
        out.append((a, 1))
    m = re.match(CITY + r"?" + DIST + r"?(.*?(路|街|大道)(.{1,2}段)?)", a)
    if m and m.group(3):
        road = (m.group(1) or "") + (m.group(2) or "") + m.group(3)
        out.append((road, 2))
    m = re.match(CITY + DIST, a)
    if m:
        out.append((m.group(1) + m.group(2), 3))
    elif re.match(CITY, a):
        out.append((re.match(CITY, a).group(1), 4))
    seen, res = set(), []
    for q, lv in out:
        if q not in seen:
            seen.add(q)
            res.append((q, lv))
    return res


def load_cache():
    c = {}
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                c[r["地址"]] = r
    return c


def save_cache(c):
    os.makedirs(OUT, exist_ok=True)
    with open(CACHE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["地址", "lat", "lng", "精度", "查詢"])
        w.writeheader()
        for k in sorted(c):
            w.writerow({x: c[k].get(x, "") for x in ["地址", "lat", "lng", "精度", "查詢"]})


_last = [0.0]


def nominatim(q, must=""):
    wait = 1.1 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    try:
        r = requests.get("https://nominatim.openstreetmap.org/search",
                         params={"q": q, "format": "jsonv2", "limit": 3, "countrycodes": "tw"},
                         headers=UA_GEO, timeout=30)
        if r.status_code == 429 or r.status_code == 403:
            log(f"  Nominatim 回 {r.status_code}，停 60 秒")
            time.sleep(60)
            return None
        d = r.json()
        for x in d:
            dn = x.get("display_name", "").replace("台", "臺")
            if must and must not in dn:
                continue
            return float(x["lat"]), float(x["lon"])
    except Exception as e:
        log(f"  Nominatim 失敗：{type(e).__name__}")
    return None


PLACE_TYPES = {"city", "town", "suburb", "village", "municipality", "county", "quarter", "city_district", "borough", "hamlet", "neighbourhood"}


def geocode_place(name, cache):
    """收掉的分點沒有地址：用分點名稱裡的地名（例如「元大-三峽」的三峽）查鄉鎮區中心"""
    key = "地名:" + name
    if key in cache and (cache[key].get("lat") or cache[key].get("查詢") == "x"):
        return cache[key]
    p = None
    nm = name.replace("台", "臺")
    for q in (name + "區", name):
        wait = 1.1 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            d = requests.get("https://nominatim.openstreetmap.org/search",
                             params={"q": q, "format": "jsonv2", "limit": 3, "countrycodes": "tw"},
                             headers=UA_GEO, timeout=30).json()
        except Exception:
            d = []
        for x in d:
            # 第一段名稱要真的有這個地名（避免「台南」對到臺中市南區、「板新」對到臺東）；不要村里
            first = x.get("display_name", "").split(",")[0].replace("台", "臺")
            if nm not in first or x.get("addresstype") in ("village", "hamlet", "neighbourhood"):
                continue
            if x.get("addresstype") in PLACE_TYPES or x.get("type") == "administrative":
                p = (float(x["lat"]), float(x["lon"]), q)
                break
        if p:
            break
    # 查不到記「x」，下次就不再查
    cache[key] = {"地址": key, "lat": f"{p[0]:.6f}" if p else "", "lng": f"{p[1]:.6f}" if p else "",
                  "精度": "3" if p else "", "查詢": p[2] if p else "x"}
    return cache[key]


def retry_old(addr, cache):
    """舊地名當初查不到，現在會先換成新名稱，要重查一次"""
    c = cache.get(addr)
    if not c or c.get("lat") or c.get("查詢") == "x":
        return False
    t = clean_space(addr).translate(FW).replace("台", "臺").replace("巿", "市")
    return new_admin(t) != t


def geocode(addr, cache):
    if addr in cache:                      # 查過的（包括查不到的）不再查
        if not retry_old(addr, cache):
            return cache[addr]
    lv_all = addr_levels(addr)
    must = ""
    m = re.match(CITY + DIST, clean_addr(addr))
    if m:
        must = m.group(2)                         # 結果一定要在同一個鄉鎮區，避免對到別縣市同名的路
    for q, lv in lv_all:
        p = nominatim(q, must)
        if p:
            cache[addr] = {"地址": addr, "lat": f"{p[0]:.6f}", "lng": f"{p[1]:.6f}", "精度": str(lv), "查詢": q}
            return cache[addr]
    cache[addr] = {"地址": addr, "lat": "", "lng": "", "精度": "", "查詢": "x"}
    return cache[addr]


def write_csv(path, rows, cols):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--geocode", type=int, default=0, help="最多查幾個新地址（0＝不查，-1＝全部）")
    ap.add_argument("--minutes", type=float, default=300, help="查座標最多跑幾分鐘")
    args = ap.parse_args()

    comps = fetch_companies()
    brks = fetch_brokers()
    dj = fetch_dj_names()
    seen = branch_names_seen()
    log(f"repo 裡看過的分點名稱：{len(seen)}")

    # 分點名稱 → 代號 → 地址
    by_norm = {}
    for c, b in brks.items():
        by_norm.setdefault(norm_brk(b["名稱"]), c)
    names = sorted(seen | set(dj))
    branch_rows, miss, code_of = [], [], {}
    for n in names:
        code = dj.get(n)
        how = "代號"
        if not code or code not in brks:
            code = by_norm.get(norm_brk(n))
            how = "名稱"
        if code and code in brks:
            code_of[n] = code
            branch_rows.append({"分點": n, "代號": code, "地址": brks[code]["地址"], "對應": how})
        elif n in seen:
            miss.append(n)
    # 證交所表上寫「同上」的分點：用券商官網的地址（data/geo/branch_fix.csv，人工從官網抄的）
    fix = {}
    if os.path.exists(f"{OUT}/branch_fix.csv"):
        with open(f"{OUT}/branch_fix.csv", encoding="utf-8") as f:
            fix = {r["分點"]: r["地址"] for r in csv.DictReader(f) if r.get("地址")}
    for r in branch_rows:
        if r["分點"] in fix:
            r["地址"], r["對應"] = fix[r["分點"]], "官網"
    have_fix = {r["分點"] for r in branch_rows}
    for n in [n for n in miss if n in fix and n not in have_fix]:
        branch_rows.append({"分點": n, "代號": dj.get(n, ""), "地址": fix[n], "對應": "官網"})
        miss.remove(n)
    # 沒有營業廳的分點（地址寫「免設」「無」「同上」）：跟收掉的分點一樣用名稱裡的地名，標成約略
    # 表上寫「同上」的列，排序跟原表不同，看不出是哪一列，也一樣用地名
    no_addr = [r for r in branch_rows if not re.search(r"[路街號段巷]", r["地址"])]
    if no_addr:
        log(f"地址不是地址的分點：{[(r['分點'], r['地址']) for r in no_addr]}")
        branch_rows = [r for r in branch_rows if r not in no_addr]
        miss += [r["分點"] for r in no_addr]
    # 對不到的分點，印出證交所表上名稱有同一個地名的列，方便人工對照
    for n in miss:
        if "-" in n:
            pl = n.split("-", 1)[1][:2]
            cand = [(c, b["名稱"], b["地址"][:24]) for c, b in brks.items() if pl and pl in b["名稱"]]
            log(f"  對不到 {n}（{dj.get(n, '')}）：證交所表上有「{pl}」的 {cand[:6]}")
    hq_like = [n for n in miss if "-" not in n]
    place_try = [n for n in miss if "-" in n and len(n.split("-", 1)[1]) >= 2]
    log(f"分點對到地址：{len(branch_rows)}；repo 裡出現過但對不到：{len(miss)}，例：{miss[:40]}")

    if not comps and not branch_rows:
        log("兩邊都沒有資料，不寫檔")
        return

    cache = load_cache()
    todo = [r["地址"] for r in branch_rows + list(comps.values())
            if r["地址"] and (r["地址"] not in cache or retry_old(r["地址"], cache))]
    todo = list(dict.fromkeys(todo))
    # 先查分點（數量少、每檔股票都用得到），再查公司
    log(f"要查座標的新地址：{len(todo)}")
    lim = len(todo) if args.geocode < 0 else args.geocode
    t0, done = time.time(), 0
    for a in todo[:lim]:
        if time.time() - t0 > args.minutes * 60:
            log("時間到，下次接著查")
            break
        g = geocode(a, cache)
        done += 1
        if done <= 30 or done % 100 == 0:
            log(f"  [{done}] {a} → {g.get('lat')},{g.get('lng')} 精度{g.get('精度')} 用「{g.get('查詢')}」")
        if done % 200 == 0:
            save_cache(cache)
    if done:
        save_cache(cache)
    # 收掉的分點：用名稱裡的地名
    placed = 0
    for n in place_try:
        if time.time() - t0 > args.minutes * 60:
            break
        g = geocode_place(n.split("-", 1)[1], cache)
        key = g["地址"]
        branch_rows.append({"分點": n, "代號": dj.get(n, "") or code_of.get(n, ""), "地址": key, "對應": "地名"})
        placed += bool(g.get("lat"))
    save_cache(cache)
    log(f"沒有地址的分點用地名查：{len(place_try)} 個，查到 {placed}；總公司名稱對不到：{hq_like}")

    def attach(r):
        g = cache.get(r["地址"], {})
        r["lat"], r["lng"], r["精度"] = g.get("lat", ""), g.get("lng", ""), g.get("精度", "")
        return r

    crows = [attach(r) for r in sorted(comps.values(), key=lambda x: x["代號"])]
    brows = [attach(r) for r in branch_rows]
    # 上次有真地址座標、這次卻只剩地名或沒有座標的分點（例如證交所表上名稱變了對不到）：沿用上次
    prev = {}
    if os.path.exists(f"{OUT}/branch.csv"):
        with open(f"{OUT}/branch.csv", encoding="utf-8") as f:
            prev = {r["分點"]: r for r in csv.DictReader(f)}
    kept = []
    for i, r in enumerate(brows):
        o = prev.get(r["分點"])
        if o and o.get("lat") and o.get("對應") != "地名" and (not r.get("lat") or r.get("對應") == "地名"):
            brows[i] = o
            kept.append(r["分點"])
    have = {r["分點"] for r in brows}
    gone = [o for n, o in prev.items() if n not in have and o.get("lat")]
    brows += gone
    log(f"沿用上次座標：{kept}；這次沒出現、保留上次的：{[o['分點'] for o in gone]}")
    if crows:
        write_csv(f"{OUT}/company.csv", crows, ["代號", "名稱", "市場", "地址", "lat", "lng", "精度"])
    if brows:
        write_csv(f"{OUT}/branch.csv", brows, ["分點", "代號", "地址", "lat", "lng", "精度", "對應"])
    for lab, rs in (("公司", crows), ("分點", brows)):
        cnt = {}
        for r in rs:
            cnt[r["精度"] or "沒有"] = cnt.get(r["精度"] or "沒有", 0) + 1
        log(f"{lab} {len(rs)} 筆，精度分布 {dict(sorted(cnt.items()))}")


if __name__ == "__main__":
    main()
