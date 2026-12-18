"""預覽用：主題 ETF 持股 → 美股題材候選。只讀公開持股頁，慢慢讀，結果寫到 out/us_etf.json（不改網站）。"""
import io, json, os, re, time
import requests
import pandas as pd
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
ETF = {  # 題材 → [(ETF, 來源)]；題材名稱和美股頁現有的一樣
    "量子電腦": [("QTUM", "sa")],
    "資安": [("CIBR", "ft"), ("FITE", "ssga"), ("HACK", "sa"), ("BUG", "sa")],
    "資料中心": [("DTCR", "sa"), ("SRVR", "sa")],
    "核能": [("NLR", "sa"), ("URA", "sa"), ("URNM", "sa"), ("NUKZ", "sa")],
    "太空": [("ROKT", "ssga"), ("ARKX", "ark"), ("UFO", "sa")],
    "機器人": [("BOTZ", "sa"), ("ROBO", "sa")],
    "加密貨幣": [("WGMI", "sa"), ("BKCH", "sa"), ("BLOK", "sa")],
    "稀土礦產": [("REMX", "sa")],
    "儲能電池": [("LIT", "sa"), ("BATT", "sa")],
    "太陽能": [("TAN", "sa")],
    "氫能": [("HDRO", "sa"), ("HYDR", "sa")],
    "電動車": [("IDRV", "sa"), ("DRIV", "sa")],
    "自駕車": [("HAIL", "ssga")],
    "電網": [("GRID", "ft")],
    "基因細胞療法": [("ARKG", "ark"), ("GNOM", "sa")],
    "3D列印": [("PRNT", "sa")],
    "大麻": [("MSOS", "sa")],
}
ARK = {"ARKX": "ARK_SPACE_EXPLORATION_&_INNOVATION_ETF_ARKX_HOLDINGS.csv", "ARKG": "ARK_GENOMIC_REVOLUTION_ETF_ARKG_HOLDINGS.csv"}

def get(u):
    r = requests.get(u, headers=UA, timeout=40); time.sleep(2.5); r.raise_for_status(); return r

def sa(t):
    h = get(f"https://stockanalysis.com/etf/{t.lower()}/holdings/").text
    out, seen = [], set()
    for m in re.finditer(r'/stocks/([a-z.\-]+)/"[^>]*>([^<]*)<.*?([\d.]+)%', h, re.S):
        s = m.group(1).upper().replace(".", "-")
        if s in seen: continue
        seen.add(s); out.append([s, float(m.group(3))])
    if not out:
        for s in dict.fromkeys(re.findall(r'/stocks/([a-z.\-]+)/', h)):
            out.append([s.upper().replace(".", "-"), None])
    return out

def ssga(t):
    b = get(f"https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{t.lower()}.xlsx").content
    raw = pd.read_excel(io.BytesIO(b), header=None)
    hr = next(i for i in range(len(raw)) if "Ticker" in [str(x).strip() for x in raw.iloc[i].tolist()])
    df = pd.read_excel(io.BytesIO(b), header=hr)
    return [[str(r["Ticker"]).strip().upper().replace(".", "-"), float(r["Weight"]) if pd.notna(r.get("Weight")) else None]
            for _, r in df.iterrows() if isinstance(r.get("Ticker"), str) and r["Ticker"].strip() not in ("", "-")]

def ark(t):
    df = pd.read_csv(io.StringIO(get("https://assets.ark-funds.com/fund-documents/funds-etf-csv/" + ARK[t]).text))
    out = []
    for _, r in df.iterrows():
        tk = str(r.get("ticker") or "").split()[0].upper() if isinstance(r.get("ticker"), str) else ""
        if tk: out.append([tk.replace(".", "-"), float(str(r.get("weight (%)", "0")).strip("%") or 0)])
    return out

def ft(t):
    h = get(f"https://www.ftportfolios.com/Retail/Etf/EtfHoldings.aspx?Ticker={t}").text
    best = []
    for df in pd.read_html(io.StringIO(h)):
        cols = [str(c) for c in df.columns]
        tc = next((c for c in cols if "Identifier" in c or "Ticker" in c), None)
        wc = next((c for c in cols if "Weight" in c), None)
        if tc and len(df) > len(best):
            best = [[str(x).split()[0].upper().replace(".", "-"), float(str(w).strip("%")) if wc and re.match(r"^[\d.]+%?$", str(w)) else None]
                    for x, w in zip(df[tc], df[wc] if wc else [None] * len(df)) if isinstance(x, str)]
    return best

FN = {"sa": sa, "ssga": ssga, "ark": ark, "ft": ft}
res = {"themes": {}, "status": []}
for th, lst in ETF.items():
    for t, src in lst:
        try:
            h = FN[src](t)
            res["status"].append([th, t, src, "ok", len(h)])
            res["themes"].setdefault(th, []).append({"etf": t, "src": src, "h": h})
        except Exception as e:
            res["status"].append([th, t, src, "fail: " + str(e)[:80], 0])
        print(res["status"][-1], flush=True)
os.makedirs("out", exist_ok=True)
json.dump(res, open("out/us_etf.json", "w"), ensure_ascii=False)
