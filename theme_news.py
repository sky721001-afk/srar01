"""台股新聞題材候選：每天對當天創 100 日新高和漲停的股票，抓近 30 天新聞標題找題材（使用者 12/18 的防誤判條件）。

來源（免費、只讀）：Google 新聞 RSS 搜尋「"名稱" 代號」＋鉅亨網關鍵字新聞，每檔隔 2.5 秒。
條件：
  1. 標題要有這檔股票的名稱，或 (代號)／開頭是代號（避免「2035年」被當成唐榮 2035）
  2. 題材字要跟股票在同一句（以 ，。！？；｜： 切句）
  3. 至少 2 篇、來自 2 家以上（轉貼同一篇只算一篇）；公司自己發的「名稱:」重訊標題不算
  4. 只看近 30 天
結果先當「候選」，跟 FinLab／手動題材分開（theme_site.json 的 n 欄位），每個候選都留文章紀錄。
自動升格（使用者 12/19 說正式上線）：同一檔同一個題材在 3 個不同日子都過門檻 → 寫進 data/theme_news_promoted.csv，
當天就補進 data/themes.csv（來源=新聞），之後 themes.py 每天也會併進來，變成正式題材。
新聞看到的股票保留 30 天（之後沒再創高就拿掉）。

輸出 data/theme_news.json、docs/theme_news.html（紀錄頁）。
"""
import collections, csv, html, json, os, re, sys, time, urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
DAYS = 30
OUT = "data/theme_news.json"
PAGE = "docs/theme_news.html"
PROMO = "data/theme_news_promoted.csv"   # 題材,代號,名稱,升格日,天數,篇數
PROMO_DAYS = 3
TW = timezone(timedelta(hours=8))
# 同義字（左邊用 FinLab 題材名稱）；不收產業名稱（營建、生技…），那些看細產業就好
SYN = {"UPS": ["UPS", "不斷電"], "資安": ["資安", "網安", "PQC", "後量子", "資訊安全"], "機器人": ["機器人", "機械手臂"],
       "低軌衛星": ["低軌衛星", "衛星"], "散熱": ["散熱", "液冷", "水冷"], "CPO": ["CPO", "共同封裝光學"], "重電": ["重電", "電網"],
       "軍工": ["軍工", "國防", "軍用"], "光通訊": ["光通訊", "光模組", "光收發"], "記憶體": ["記憶體", "DRAM", "NAND"],
       "PCB": ["PCB", "印刷電路板"], "被動元件": ["被動元件", "MLCC"], "網通": ["網通", "交換器", "WiFi", "Wi-Fi"],
       "輝達": ["輝達", "NVIDIA"], "蘋果": ["蘋果", "Apple"], "工業電腦": ["工業電腦", "IPC", "邊緣運算"], "氫能": ["氫能", "氫氣"],
       "碳化矽": ["碳化矽", "SiC"], "氮化鎵": ["氮化鎵", "GaN"], "車用電子": ["車用電子"], "先進封裝": ["先進封裝", "CoWoS"],
       "量子電腦": ["量子電腦", "量子運算"], "太陽能": ["太陽能"]}
# 留言區／網友貼文不算新聞（使用者 12/19：股市爆料同學會是理財寶的留言區，垃圾資訊）
BAD_SRC = {"CMoney", "鉅亨號", "聚財網"}          # CMoney = 理財寶 股市爆料同學會 社團；鉅亨號、聚財網 = 網友貼文
BAD_T = ("爆料同學會", "討論牆", "的貼文", "熱門話題｜")
SPLIT = re.compile(r"[，,。！!？?；;｜|：:]")


def fetch(code, name, now):
    arts = []
    q = urllib.parse.quote(f'"{name}" {code}')
    try:
        x = requests.get(f"https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant", headers=UA, timeout=40).text
        for it in re.findall(r"<item>(.*?)</item>", x, re.S):
            ti = html.unescape(re.sub(r"<.*?>", "", (re.search(r"<title>(.*?)</title>", it, re.S) or [None, ""])[1]))
            src = html.unescape((re.search(r"<source[^>]*>(.*?)</source>", it, re.S) or [None, ""])[1])
            m = re.search(r"<pubDate>(.*?)</pubDate>", it)
            try:
                dt = parsedate_to_datetime(m.group(1)) if m else None
            except Exception:
                dt = None
            if src and ti.endswith(" - " + src):
                ti = ti[: -len(" - " + src)]
            link = (re.search(r"<link>(.*?)</link>", it, re.S) or [None, ""])[1].strip()
            if dt and now - dt <= timedelta(days=DAYS):
                arts.append({"t": ti, "s": src or "Google新聞", "d": dt.astimezone(TW).strftime("%Y-%m-%d"), "u": link})
    except Exception as e:
        print(code, "google", str(e)[:80], flush=True)
    time.sleep(2.5)
    try:
        j = requests.get(f"https://ess.api.cnyes.com/ess/api/v1/news/keyword?q={code}&limit=30&page=1", headers=UA, timeout=40).json()
        for it in j["data"]["items"]:
            ts = it.get("publishAt")
            dt = datetime.fromtimestamp(ts, timezone.utc) if ts else None
            if dt and now - dt <= timedelta(days=DAYS):
                arts.append({"t": re.sub(r"</?mark>", "", it.get("title") or ""), "s": "鉅亨網",
                             "d": dt.astimezone(TW).strftime("%Y-%m-%d"), "u": f"https://news.cnyes.com/news/id/{it.get('newsId')}"})
    except Exception as e:
        print(code, "cnyes", str(e)[:80], flush=True)
    time.sleep(2.5)
    return arts


def hit(k, c):
    """題材字在這句裡；英文字前後不能再接英文字（SiC 不能算進 ASIC、IPC 不能算進 IPCam）。"""
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9\-]*", k):
        return re.search(r"(?<![A-Za-z])" + re.escape(k) + r"(?![A-Za-z])", c, re.I) is not None
    return k in c


def judge(code, name, arts, have, KW, phr):
    base = name.replace("-KY", "").replace("-創", "").replace("KY創", "")
    cre = re.compile(r"[(（]" + code + r"[)）]|^" + code + r"\s")
    seen, hits = set(), collections.defaultdict(list)
    for a in arts:
        ti = a["t"].strip()
        if a["s"] in BAD_SRC or any(b in ti for b in BAD_T):
            continue
        core = re.sub(r"^討論牆\s*[|｜]\s*", "", ti)
        if not core.startswith(code):
            core = re.split(r" - |｜|\| ", core)[0]
        key = re.sub(r"\W", "", core)[:22]
        if key in seen:
            continue
        seen.add(key)
        if ti.startswith(base + ":") or ti.startswith(name + ":"):
            continue
        clauses = [c for c in SPLIT.split(ti) if base in c or cre.search(c)]
        if not clauses:
            continue
        for th, kws in KW.items():
            if any(hit(k, c) for k in kws for c in clauses):
                hits[th].append(a)
        for m in re.findall(r"([\u4e00-\u9fffA-Za-z]{2,6})(?:題材|概念股|族群)", ti):
            phr[m] += 1
    res = {}
    for th, lst in hits.items():
        src = sorted({a["s"] for a in lst})
        st = "已有" if th in have else ("新候選" if len(lst) >= 2 and len(src) >= 2 else "不夠")
        res[th] = {"st": st, "n": len(lst), "src": src, "ex": [[a["d"], a["s"], a["t"], a["u"]] for a in lst[:3]]}
    return res


def promote(J, rows):
    """3 個不同日子都過門檻的候選 → 正式題材（寫 PROMO，並當天補進 themes.csv）。"""
    old = list(csv.DictReader(open(PROMO, encoding="utf-8-sig"))) if os.path.exists(PROMO) else []
    have = {(r["題材"], r["代號"]) for r in old}
    new = []
    for k, ds in J.get("seen", {}).items():
        c, t = k.split("|", 1)
        if len(ds) >= PROMO_DAYS and (t, c) not in have:
            o = J["stocks"].get(c, {})
            v = o.get("res", {}).get(t, {})
            new.append({"題材": t, "代號": c, "名稱": o.get("n", ""), "升格日": ds[-1], "天數": str(len(ds)), "篇數": str(v.get("n", ""))})
    if not new:
        return
    with open(PROMO, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["題材", "代號", "名稱", "升格日", "天數", "篇數"])
        w.writeheader()
        w.writerows(old + new)
    cur = {(r["題材"], r["代號"]) for r in rows}
    add = [r for r in new if (r["題材"], r["代號"]) not in cur]
    if add:
        with open("data/themes.csv", "a", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            for r in add:
                w.writerow([r["題材"], r["代號"], f"新聞 {r['天數']} 天都提到", r["升格日"], "新聞"])
    print("升成正式題材：", [(r["代號"], r["名稱"], r["題材"]) for r in new], flush=True)


def page(J):
    E = html.escape
    rows = {"新候選": [], "已有": [], "不夠": []}
    for code, o in sorted(J["stocks"].items(), key=lambda kv: kv[1]["d"], reverse=True):
        for th, v in o["res"].items():
            cls = {"新候選": "q", "已有": "ok", "不夠": "no"}[v["st"]]
            dd = "<br>第 %s/3 天" % v.get("days", 1) if v["st"] == "新候選" else ""
            arts = "<br>".join(f'<span class=m>{E(d)} {E(s)}</span>　<a href="{E(u)}" target=_blank rel=noopener>{E(t)}</a>' for d, s, t, u in v["ex"])
            rows[v["st"]].append(f"<tr><td class=m>{E(o['d'][5:])}</td><td class=c>{code}</td><td>{E(o['n'])}</td><td><span class=\"tag {'new' if v['st']=='新候選' else ''}\">{E(th)}</span></td><td class={cls}>{v['st']}</td><td class=m>{v['n']}篇／{len(v['src'])}家{dd}</td><td class=t>{arts}</td></tr>")
    H = "<tr><th>查的日期</th><th>代號</th><th>名稱</th><th>題材</th><th>結果</th><th>篇數／來源</th><th>文章紀錄（最多 3 篇）</th></tr>"
    pro = list(csv.DictReader(open(PROMO, encoding="utf-8-sig"))) if os.path.exists(PROMO) else []
    prow = "".join(f"<tr><td class=m>{E(r['升格日'])}</td><td class=c>{E(r['代號'])}</td><td>{E(r['名稱'])}</td><td><span class=tag>{E(r['題材'])}</span></td><td class=ok>已升正式</td><td class=m>{E(r['天數'])} 天</td><td></td></tr>" for r in reversed(pro))
    pro_h = f'<h2>已升成正式題材（3 個不同日子都過門檻）</h2><table>{H}{prow}</table>' if pro else ''
    phr = "、".join(E(p) for p, n in J.get("phr", []) if n >= 2)[:600]
    css = (":root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#0b0d10;color:#e8ebef;font:14.5px/1.55 'Noto Sans TC','Microsoft JhengHei',system-ui,sans-serif}"
           "main{max-width:1280px;margin:auto;padding:16px}h1{font-size:21px;margin:0 0 4px}h1 a{font-size:13px;color:#8a93a0;margin-left:12px;font-weight:400}.intro{color:#8a93a0;font-size:13.5px;line-height:1.7}.intro b{color:#e8ebef}"
           "h2{font-size:15.5px;margin:18px 0 6px}table{width:100%;border-collapse:collapse;font-size:13.5px}th{color:#8a93a0;font-weight:500;text-align:left;border-bottom:1px solid #262c35;padding:5px 8px}td{border-bottom:1px solid #1a1f26;padding:5px 8px;vertical-align:top}"
           ".c{color:#4fc3d9;font-weight:700}.m{color:#8a93a0}.ok{color:#1fbf6b}.no{color:#f0443a}.q{color:#f3c35b}.tag{color:#c9d3df;border:1px solid #333b46;border-radius:10px;padding:0 7px;white-space:nowrap;font-size:12.5px}.tag.new{color:#e0c070;border:1px dashed #6a5a2a}"
           "a{color:#9fb6cf;text-decoration:none}a:hover{text-decoration:underline}.t{max-width:560px}")
    return (f'<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow"><meta name="viewport" content="width=device-width,initial-scale=1"><title>新聞題材候選紀錄</title><style>{css}</style></head><body><main>'
            f'<h1>新聞題材候選紀錄<a href="themes.html">← 題材表</a></h1><p class=intro>更新 {E(J["upd"])}。每天收盤後對當天創 100 日新高和漲停的股票抓近 30 天新聞標題。<b>標題要有股票名稱或代號、題材字跟股票同一句、至少 2 篇且 2 家以上</b>才列成候選。候選在各頁以虛線金字標籤顯示，跟 FinLab 題材分開；同一題材在 3 個不同日子都過門檻就自動升成正式題材。查過的股票保留 30 天。</p>'
            f'{pro_h}<h2>新候選（同一題材 3 個不同日子都過門檻就自動升成正式題材）</h2><table>{H}{"".join(rows["新候選"])}</table><h2>文章也證實已有的題材</h2><table>{H}{"".join(rows["已有"])}</table>'
            f'<h2>沒過門檻（只有 1 篇或 1 家，不加）</h2><table>{H}{"".join(rows["不夠"])}</table><h2>標題常出現的說法（以後可以加成題材字）</h2><p class=intro>{phr}</p></main></body></html>')


def rs_top(n=30):
    """3日相對強勢前 n 名：3 日漲幅 − 加權／櫃買 3 日漲幅（和相對強勢頁一樣）。"""
    d = json.load(open("data/rs_web.json", encoding="utf-8"))
    ix = {k: v["now"] / v["base"][0] - 1 for k, v in d["index"].items()}
    sc = []
    for r in d["rows"]:
        b = (r.get("b") or [None])[0]
        if b and r.get("px") and r.get("m") in ix:
            sc.append(((r["px"] / b - 1 - ix[r["m"]]) * 100, r["c"]))
    return [c for _, c in sorted(sc, reverse=True)[:n]]


def preview(hw, extra):
    """全市場版預覽（不改正式資料）：當天漲停＋創100日新高＋指定代號，查新聞題材，寫 data/theme_news_preview.json、docs/theme_news_preview.html。"""
    rows = list(csv.DictReader(open("data/themes.csv", encoding="utf-8-sig")))
    have = collections.defaultdict(set)
    for r in rows:
        have[r["代號"]].add(r["題材"])
    KW = {n: [n] for n in sorted({r["題材"] for r in rows})}
    for k, v in SYN.items():
        KW[k] = sorted(set(KW.get(k, [])) | set(v), key=len, reverse=True)
    names = {r["c"]: r["n"] for r in hw["rows"]}
    uni = {}
    only = "--only" in sys.argv   # 只查指定代號（例如相對強勢前 30）
    for r in ([] if only else hw["rows"]):
        if str(r.get("f", "")).startswith("H"):
            uni[r["c"]] = "創高"
    for x in ([] if only else (hw.get("lim") or {}).get("s", [])):
        names.setdefault(x[0], x[1])
        uni[x[0]] = "漲停" if x[0] not in uni else uni[x[0]] + "＋漲停"
    import pandas as pd
    nb = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, usecols=["代號", "名稱"])
    allname = dict(zip(nb["代號"], nb["名稱"]))
    for c in extra:
        names.setdefault(c, allname.get(c, c))
        uni.setdefault(c, "強勢前30" if only else "指定")
    now = datetime.now(timezone.utc)
    phr = collections.Counter()
    today = datetime.now(TW).strftime("%Y-%m-%d")
    P = {"stocks": {}, "why": uni, "upd": datetime.now(TW).strftime("%Y-%m-%d %H:%M"), "date": hw.get("date", "")}
    for c, why in uni.items():
        arts = fetch(c, names[c], now)
        res = judge(c, names[c], arts, have[c], KW, phr)
        P["stocks"][c] = {"n": names[c], "d": today, "res": res, "why": why, "have": sorted(have[c]), "na": len(arts)}
        print(c, names[c], why, len(arts), {k: v["st"] for k, v in res.items()}, flush=True)
    P["phr"] = phr.most_common(60)
    json.dump(P, open("data/theme_news_preview.json", "w", encoding="utf-8"), ensure_ascii=False)
    pg = page(P).replace("<title>新聞題材候選紀錄", "<title>全市場新聞題材預覽").replace(">新聞題材候選紀錄<", ">全市場新聞題材預覽（還沒上線）<")
    open("docs/theme_news_preview.html", "w", encoding="utf-8").write(pg)


def main():
    hw = json.load(open("data/high_web.json", encoding="utf-8"))
    if "--rs" in sys.argv:   # 3日相對強勢前 30（rs_web.json），加到 --add
        sys.argv.append("--add=" + ",".join(rs_top()))
    if "--preview" in sys.argv:
        extra = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--add=")]
        return preview(hw, [c for a in extra for c in a.split(",") if c])
    J = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"stocks": {}, "done": ""}
    day = hw.get("date", "")
    if J.get("done") == day and "--force" not in sys.argv:
        print("今天已經查過", day)
        return
    rows = list(csv.DictReader(open("data/themes.csv", encoding="utf-8-sig")))
    have = collections.defaultdict(set)
    for r in rows:
        have[r["代號"]].add(r["題材"])
    KW = {n: [n] for n in sorted({r["題材"] for r in rows})}
    for k, v in SYN.items():
        KW[k] = sorted(set(KW.get(k, [])) | set(v), key=len, reverse=True)
    now = datetime.now(timezone.utc)
    phr = collections.Counter(dict(J.get("phr", [])))
    today = datetime.now(TW).strftime("%Y-%m-%d")
    # 查哪些：當天創 100 日新高＋當天漲停＋3日相對強勢前 30（使用者 12/21 「好，今晚開始」）
    todo = {r["c"]: r["n"] for r in hw["rows"] if str(r.get("f", "")).startswith("H")}
    for x in (hw.get("lim") or {}).get("s", []):
        todo.setdefault(x[0], x[1])
    # ＋3日相對強勢前 30（使用者 12/22 「兩個都上」）
    try:
        import pandas as pd
        nb = pd.read_csv("data/netbuy_summary.csv", dtype={"代號": str}, usecols=["代號", "名稱"])
        nm = dict(zip(nb["代號"], nb["名稱"]))
        for c in rs_top(30):
            if c in nm:
                todo.setdefault(c, nm[c])
    except Exception as e:
        print("相對強勢前30讀不到", str(e)[:80], flush=True)
    for code, name in todo.items():
        arts = fetch(code, name, now)
        J["stocks"][code] = {"n": name, "d": today, "res": judge(code, name, arts, have[code], KW, phr)}
        print(code, name, len(arts), {k: v["st"] for k, v in J["stocks"][code]["res"].items()}, flush=True)
    seen = J.setdefault("seen", {})
    for c, o in J["stocks"].items():
        if o["d"] != today:
            continue
        for t, v in o["res"].items():
            if v["st"] == "新候選":
                ds = seen.setdefault(f"{c}|{t}", [])
                if day not in ds:
                    ds.append(day)
                v["days"] = len(ds)
    promote(J, rows)
    cut = (datetime.now(TW) - timedelta(days=DAYS)).strftime("%Y-%m-%d")
    J["stocks"] = {c: o for c, o in J["stocks"].items() if o["d"] >= cut}
    J["phr"] = phr.most_common(60)
    J["done"] = day
    J["upd"] = datetime.now(TW).strftime("%Y-%m-%d %H:%M")
    json.dump(J, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    open(PAGE, "w", encoding="utf-8").write(page(J))


if __name__ == "__main__":
    main()
