"""美股題材擴充：主題 ETF 持股 → data/us/theme_etf.csv（us_high.py 的 themes_of 讀，每檔最多 2 個題材）。

只讀公開持股頁（stockanalysis 前 25 大、SSGA／ARK 全部持股），每檔 ETF 隔 2.5 秒，免費。
某檔 ETF 抓不到就沿用上次存的持股（data/us/etf_holdings.json）。
擋雜訊（預覽 12/19 使用者看過、說上線）：
  A. 簡介本身有這題材的字（us_high THEME_RULES，整篇任何位置）且市值 < 1000 億美元，且 2 檔以上同題材 ETF 持有或權重 ≥1%
  B. 或 市值 < 300 億美元、不是同時在 3 個以上題材的 ETF 裡、且 2 檔以上同題材 ETF 持有或權重 ≥3%
  「存疑」= 只有 1 檔 ETF、簡介也沒寫 → 不加。
"""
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

HOLD = "data/us/etf_holdings.json"
OUT = "data/us/theme_etf.csv"


def main():
    old = json.load(open(HOLD, encoding="utf-8")) if os.path.exists(HOLD) else {}
    hold, status = {}, []
    for th, lst in ETF.items():
        for t, src in lst:
            try:
                h = FN[src](t)
                if not h:
                    raise ValueError("0 rows")
                hold[t] = {"th": th, "h": h}
                status.append([t, "ok", len(h)])
            except Exception as e:
                if t in old:
                    hold[t] = old[t]
                status.append([t, "fail " + str(e)[:60], len(old.get(t, {}).get("h", []))])
            print(status[-1], flush=True)
    if sum(1 for s in status if s[1] == "ok") < len(status) // 2:
        print("大部分 ETF 抓不到，這次不改", flush=True)
        return
    json.dump(hold, open(HOLD, "w", encoding="utf-8"), ensure_ascii=False)

    from us_high import THEME_RULES
    rx = {n: re.compile(r, re.I) for n, r, _, _ in THEME_RULES}
    rs = json.load(open("data/us/us_rs.json", encoding="utf-8"))
    mc = {r["c"]: (r.get("mc") or 0) for r in rs["rows"]}
    desc = pd.read_csv("data/us/desc.csv.gz", dtype=str, keep_default_na=False)
    D = dict(zip(desc.symbol, desc.summary))
    by = {}   # (代號, 題材) -> [(ETF, 權重)]
    ths = {}
    for t, v in hold.items():
        for tk, w in v["h"]:
            if tk in mc:
                by.setdefault((tk, v["th"]), []).append((t, w or 0))
                ths.setdefault(tk, set()).add(v["th"])
    rows = []
    for (tk, th), lst in sorted(by.items()):
        n_etf = len({e for e, _ in lst}); w = max(x for _, x in lst); m = mc[tk]
        kw = bool(th in rx and rx[th].search(D.get(tk, "")))
        gen = len(ths[tk]) >= 3
        ok = (kw and m < 100 and (n_etf >= 2 or w >= 1)) or (m < 30 and not gen and (n_etf >= 2 or w >= 3))
        if ok and (kw or n_etf >= 2):   # 只有 1 檔 ETF、簡介也沒寫 = 存疑，不加
            rows.append([tk, th, "/".join(sorted({e for e, _ in lst})), round(w, 1), "簡介" if kw else ""])
    pd.DataFrame(rows, columns=["代號", "題材", "ETF", "最高權重", "依據"]).to_csv(OUT, index=False, encoding="utf-8")
    print("theme_etf", len(rows), "tags", len({r[0] for r in rows}), "stocks", flush=True)


if __name__ == "__main__":
    main()
