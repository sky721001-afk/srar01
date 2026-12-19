"""美股創新高清單：data/us/us_high.json（網頁 us.html 用）＋ data/us/us_summary.json（盤前簡報用的小摘要）。

資料來源（全部免費、不用登入）：
  股票清單   Nasdaq 官網篩選器（api.nasdaq.com screener，NYSE＋Nasdaq＋NYSE American 全部普通股）
  交易所     nasdaqtrader.com 的 nasdaqtraded.txt
  股價       Yahoo Finance（yfinance，每天重抓近 2 年日K，還原分割）
  細產業     Yahoo Finance 的 industry（約 145 類，例如「Semiconductor Equipment & Materials」），
             第一次抓到就存進 data/us/industry.csv，之後固定不改，所以分類每天都一樣；
             Yahoo 沒給的才暫時用 Nasdaq 官網的 industry。
  台灣相關   data/us/tw_supply.csv，手動維護（代號,台灣相關,類型,理由；類型 = 供應鏈／同題材／同一家）。

排除：SPAC（Nasdaq 產業 Blank Checks、Yahoo 產業 Shell Companies、名稱是 Acquisition Corp…）、特別股、權證、
      Units、Rights、債券、ETF／基金（Yahoo quoteType 不是 EQUITY）。

創新高／新低（和台股 high_web.py 同一套，看收盤）：
  創N日新高 = 今天收盤 ≥ 前 N 個交易日（不含今天）每一天的收盤，打平也算；新低反過來。
  N = 100（100日）、252（52週）。今天沒成交的不算；上市不到 N+1 天的不算。
流動性：20日平均成交金額（收盤 × 成交量）≥ 門檻才算，門檻 100萬／500萬／2000萬美元三檔（網頁可切）。
"""
import io, json, math, os, re, sys, time
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import requests

OUT = "data/us/us_high.json"
SUMMARY = "data/us/us_summary.json"
RS_OUT = "data/us/us_rs.json"
IND_FILE = "data/us/industry.csv"
TW_FILE = "data/us/tw_supply.csv"
LEVELS = [1, 5, 20]          # 百萬美元
DEFAULT_LEVEL = 5
KEEP_DAYS = 250
INDEX_DAYS = 260
INFO_MINUTES = float(os.environ.get("INFO_MINUTES", "8"))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9"}
INDEXES = [("S&P 500", "^GSPC"), ("Nasdaq", "^IXIC"), ("費半", "^SOX"), ("道瓊", "^DJI")]

SECTOR_ZH = {"Technology": "科技", "Healthcare": "醫療", "Financial Services": "金融", "Industrials": "工業",
             "Consumer Cyclical": "非必需消費", "Consumer Defensive": "必需消費", "Energy": "能源",
             "Basic Materials": "原物料", "Communication Services": "通訊服務", "Real Estate": "不動產", "Utilities": "公用事業"}
IND_ZH = {
 # 科技
 "Semiconductors": "半導體", "Semiconductor Equipment & Materials": "半導體設備材料", "Computer Hardware": "電腦硬體／伺服器",
 "Electronic Components": "電子零組件", "Communication Equipment": "通訊設備", "Consumer Electronics": "消費電子",
 "Scientific & Technical Instruments": "科學儀器", "Electronics & Computer Distribution": "電子通路",
 "Software - Application": "應用軟體", "Software - Infrastructure": "基礎軟體", "Information Technology Services": "資訊服務",
 "Solar": "太陽能",
 # 工業
 "Electrical Equipment & Parts": "電力設備", "Aerospace & Defense": "航太國防", "Specialty Industrial Machinery": "特殊工業機械",
 "Farm & Heavy Construction Machinery": "農機重機", "Engineering & Construction": "工程營建", "Building Products & Equipment": "建築設備",
 "Industrial Distribution": "工業品通路", "Metal Fabrication": "金屬加工", "Pollution & Treatment Controls": "汙染防治",
 "Tools & Accessories": "工具", "Specialty Business Services": "專業商業服務", "Consulting Services": "顧問服務",
 "Rental & Leasing Services": "租賃", "Security & Protection Services": "保全", "Staffing & Employment Services": "人力派遣",
 "Conglomerates": "綜合企業", "Infrastructure Operations": "基礎建設營運", "Business Equipment & Supplies": "辦公設備",
 "Airports & Air Services": "機場", "Airlines": "航空", "Railroads": "鐵路", "Marine Shipping": "航運", "Trucking": "卡車貨運",
 "Integrated Freight & Logistics": "物流", "Waste Management": "廢棄物處理",
 # 醫療
 "Biotechnology": "生技", "Drug Manufacturers - General": "大型藥廠", "Drug Manufacturers - Specialty & Generic": "特殊／學名藥",
 "Healthcare Plans": "健康保險", "Medical Care Facilities": "醫療院所", "Pharmaceutical Retailers": "藥局",
 "Health Information Services": "醫療資訊", "Medical Devices": "醫療器材", "Medical Instruments & Supplies": "醫療儀器耗材",
 "Diagnostics & Research": "診斷研究", "Medical Distribution": "醫藥通路",
 # 金融
 "Asset Management": "資產管理", "Banks - Diversified": "大型銀行", "Banks - Regional": "區域銀行", "Mortgage Finance": "房貸金融",
 "Capital Markets": "券商投行", "Financial Data & Stock Exchanges": "金融數據／交易所", "Insurance - Life": "壽險",
 "Insurance - Property & Casualty": "產險", "Insurance - Reinsurance": "再保險", "Insurance - Specialty": "特殊保險",
 "Insurance Brokers": "保險經紀", "Insurance - Diversified": "綜合保險", "Shell Companies": "空殼公司",
 "Financial Conglomerates": "金融集團", "Credit Services": "信貸服務",
 # 非必需消費
 "Auto & Truck Dealerships": "汽車經銷", "Auto Manufacturers": "汽車製造", "Auto Parts": "汽車零組件", "Recreational Vehicles": "休旅車",
 "Furnishings, Fixtures & Appliances": "家具家電", "Residential Construction": "住宅營建", "Textile Manufacturing": "紡織",
 "Apparel Manufacturing": "成衣製造", "Footwear & Accessories": "鞋類配件", "Packaging & Containers": "包裝容器",
 "Personal Services": "個人服務", "Restaurants": "餐廳", "Apparel Retail": "服飾零售", "Department Stores": "百貨",
 "Home Improvement Retail": "居家修繕零售", "Luxury Goods": "精品", "Internet Retail": "網路零售", "Specialty Retail": "專門零售",
 "Gambling": "博弈", "Leisure": "休閒", "Lodging": "旅館", "Resorts & Casinos": "度假村／賭場", "Travel Services": "旅遊服務",
 # 必需消費
 "Beverages - Brewers": "啤酒", "Beverages - Wineries & Distilleries": "酒廠", "Beverages - Non-Alcoholic": "飲料",
 "Confectioners": "糖果", "Farm Products": "農產品", "Household & Personal Products": "家用個人用品", "Packaged Foods": "包裝食品",
 "Education & Training Services": "教育", "Discount Stores": "量販店", "Food Distribution": "食品通路", "Grocery Stores": "超市",
 "Tobacco": "菸草",
 # 能源
 "Oil & Gas Drilling": "油氣鑽探", "Oil & Gas E&P": "油氣探勘生產", "Oil & Gas Integrated": "綜合油氣", "Oil & Gas Midstream": "油氣中游",
 "Oil & Gas Refining & Marketing": "煉油", "Oil & Gas Equipment & Services": "油氣設備服務", "Thermal Coal": "動力煤", "Uranium": "鈾",
 # 原物料
 "Agricultural Inputs": "農業資材", "Building Materials": "建材", "Chemicals": "化學", "Specialty Chemicals": "特用化學",
 "Lumber & Wood Production": "木材", "Paper & Paper Products": "紙業", "Aluminum": "鋁", "Copper": "銅",
 "Other Industrial Metals & Mining": "工業金屬採礦", "Gold": "黃金", "Silver": "白銀", "Other Precious Metals & Mining": "貴金屬採礦",
 "Coking Coal": "煉焦煤", "Steel": "鋼鐵",
 # 通訊服務
 "Advertising Agencies": "廣告", "Broadcasting": "廣播電視", "Electronic Gaming & Multimedia": "電玩遊戲", "Entertainment": "娛樂",
 "Internet Content & Information": "網路內容", "Publishing": "出版", "Telecom Services": "電信服務",
 # 不動產
 "Real Estate - Development": "不動產開發", "Real Estate Services": "不動產服務", "Real Estate - Diversified": "綜合不動產",
 "REIT - Healthcare Facilities": "REIT 醫療", "REIT - Hotel & Motel": "REIT 旅館", "REIT - Industrial": "REIT 工業／倉儲",
 "REIT - Office": "REIT 辦公", "REIT - Residential": "REIT 住宅", "REIT - Retail": "REIT 零售", "REIT - Mortgage": "REIT 房貸",
 "REIT - Specialty": "REIT 特殊（機房、基地台）", "REIT - Diversified": "REIT 綜合",
 # 公用事業
 "Utilities - Independent Power Producers": "獨立發電", "Utilities - Renewable": "再生能源發電", "Utilities - Regulated Water": "水務",
 "Utilities - Regulated Electric": "電力公用", "Utilities - Regulated Gas": "天然氣公用", "Utilities - Diversified": "綜合公用",
}
BAD_NAME = re.compile(r"(Acquisition (Corp|Corporation|Co\b|Company|Ltd|Limited|Holdings|Inc)|Preferred|Depositary Shares.*(Series|%|Preferred)|"
                      r"\bWarrants?\b|\bUnits?\b|\bRights?\b|\bNotes? due\b|Debentures|\d+(\.\d+)?% )", re.I)


def norm_ind(s):
    if not isinstance(s, str) or not s.strip():
        return ""
    return re.sub(r"\s*[—–-]\s*", " - ", s.strip())


def clean_name(n):
    n = re.sub(r"\s+", " ", str(n)).strip()
    n = re.sub(r"\s*(Class [A-Z] )?(Common Stock|Ordinary Shares|Common Shares|Subordinate Voting Shares|American Depositary Shares|"
               r"American Depositary Receipts?|ADS|Common Units|Shares of Beneficial Interest|Capital Stock|Registered Shares)\b.*$", "", n, flags=re.I)
    return n.strip(" ,.") or n


def num(v):
    try:
        v = float(str(v).replace("$", "").replace(",", "").replace("%", ""))
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def clean(v, d=None):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        if not math.isfinite(v):
            return None
        return round(v, d) if d is not None else v
    return v


# ---------- 1. 股票清單 ----------
UNI_CACHE = "data/us/universe.csv"
UNI_SRC = ""
NASDAQ_HDR = dict(UA, Origin="https://www.nasdaq.com", Referer="https://www.nasdaq.com/market-activity/stocks/screener")


def nasdaq_rows():
    """Nasdaq 篩選器全清單。這個網址偶爾整個卡住不回應，所以每次成功都存一份備份。"""
    for i in range(3):
        try:
            r = requests.get("https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true", headers=NASDAQ_HDR, timeout=(15, 45))
            r.raise_for_status()
            rows = r.json()["data"]["rows"]
            if len(rows) > 3000:
                pd.DataFrame(rows)[["symbol", "name", "lastsale", "marketCap", "sector", "industry", "country"]].to_csv(UNI_CACHE, index=False)
                return rows, "Nasdaq"
        except Exception as e:
            print("Nasdaq 清單重試", i, e, flush=True)
            time.sleep(10)
    if os.path.exists(UNI_CACHE):  # 退一步：上一次成功抓到的清單
        c = pd.read_csv(UNI_CACHE, dtype=str, keep_default_na=False)
        if len(c) > 3000:
            print(f"Nasdaq 抓不到，改用上次存的清單 {len(c)} 檔", flush=True)
            return c.to_dict("records"), "備份清單"
    if os.path.exists(IND_FILE):   # 再退一步：已分類過的股票（市值從上一份結果補）
        t = pd.read_csv(IND_FILE, dtype=str, keep_default_na=False)
        mc = {}
        try:
            for r in json.load(open(OUT, encoding="utf-8"))["rows"]:
                if r.get("mc"):
                    mc[r["c"]] = str(round(r["mc"] * 1e9))
        except Exception:
            pass
        rows = [{"symbol": r["symbol"].replace("-", "/"), "name": r["name"], "marketCap": mc.get(r["symbol"], ""),
                 "sector": r["nasdaq_sector"], "industry": r["nasdaq_industry"], "country": r["country"]} for _, r in t.iterrows()]
        if len(rows) > 3000:
            print(f"Nasdaq 抓不到，改用已分類的股票 {len(rows)} 檔（今天沒有新上市）", flush=True)
            return rows, "已分類清單"
    raise SystemExit("抓不到 Nasdaq 股票清單，也沒有備份")


def universe():
    rows, src = nasdaq_rows()
    df = pd.DataFrame(rows)
    df["symbol"] = df["symbol"].str.strip()
    ex = {}
    try:
        t = requests.get("https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt", headers=UA, timeout=60).text
        tx = pd.read_csv(io.StringIO(t), sep="|", dtype=str).dropna(subset=["Symbol"])
        tx = tx[tx["Test Issue"] == "N"]
        etf = set(tx.loc[tx["ETF"] == "Y", "Symbol"])
        ex = dict(zip(tx["Symbol"], tx["Listing Exchange"].map({"Q": "Nasdaq", "N": "NYSE", "A": "NYSE American", "P": "NYSE Arca", "Z": "Cboe"})))
    except Exception as e:
        print("nasdaqtrader 讀不到（交易所欄空白）", e, flush=True)
        etf = set()
    df["dot"] = df["symbol"].str.replace("/", ".", regex=False)
    keep = (~df["symbol"].str.contains(r"[\^$]", regex=True)
            & ~df["symbol"].str.contains(r"\.(WS|U|R|W)$|/(WS|U|R|W)$", regex=True)
            & (df["industry"] != "Blank Checks")
            & ~df["name"].str.contains(BAD_NAME, regex=True)
            & ~df["dot"].isin(etf))
    print(f"Nasdaq 清單 {len(df)} 檔，排除 SPAC／特別股／權證等後 {int(keep.sum())} 檔", flush=True)
    df = df[keep].copy()
    df["yf"] = df["symbol"].str.replace("/", "-", regex=False).str.replace(".", "-", regex=False)
    df["exch"] = df["dot"].map(ex)
    df["mcap"] = df["marketCap"].map(num)
    df["px0"] = df["lastsale"].map(num) if "lastsale" in df.columns else None
    global UNI_SRC
    UNI_SRC = src
    return df.drop_duplicates("yf")


# ---------- 2. 細產業（固定） ----------
def load_ind():
    if os.path.exists(IND_FILE):
        return pd.read_csv(IND_FILE, dtype=str, keep_default_na=False).set_index("symbol")
    return pd.DataFrame(columns=["name", "quote_type", "sector", "industry", "nasdaq_sector", "nasdaq_industry", "country", "first_seen"]).rename_axis("symbol")


def fill_ind(ind, uni, today):
    import yfinance as yf
    for _, r in uni.iterrows():
        s = r["yf"]
        if s not in ind.index:
            ind.loc[s] = {"name": clean_name(r["name"]), "quote_type": "", "sector": "", "industry": "",
                          "nasdaq_sector": r.get("sector") or "", "nasdaq_industry": r.get("industry") or "",
                          "country": r.get("country") or "", "first_seen": today}
        elif not ind.at[s, "nasdaq_industry"] and r.get("industry"):
            ind.at[s, "nasdaq_industry"] = r["industry"]
    todo = [s for s in uni["yf"] if not ind.at[s, "quote_type"]]
    # 市值大的先抓
    mc = dict(zip(uni["yf"], uni["mcap"].fillna(0)))
    todo.sort(key=lambda s: -mc.get(s, 0))
    t0, n, fails = time.time(), 0, 0
    print(f"細產業：還沒分類 {len(todo)} 檔，這次最多抓 {INFO_MINUTES:g} 分鐘", flush=True)
    for s in todo:
        if time.time() - t0 > INFO_MINUTES * 60:
            break
        try:
            inf = yf.Ticker(s).info or {}
            qt = inf.get("quoteType") or ""
            if not qt:
                raise ValueError("no quoteType")
            ind.at[s, "quote_type"] = qt
            ind.at[s, "sector"] = inf.get("sector") or ""
            ind.at[s, "industry"] = norm_ind(inf.get("industry"))
            n += 1
            fails = 0
        except Exception as e:
            fails += 1
            if fails >= 15:
                print("Yahoo 連續失敗，下次再補：", e, flush=True)
                break
            time.sleep(2 * fails)
    print(f"細產業：這次補了 {n} 檔，花 {time.time()-t0:.0f} 秒", flush=True)
    return ind


# ---------- 3. 股價 ----------
def prices(syms):
    import yfinance as yf
    frames = []
    for i in range(0, len(syms), 400):
        ch = syms[i:i + 400]
        for k in range(3):
            try:
                df = yf.download(ch, period="2y", interval="1d", group_by="ticker", auto_adjust=True, threads=True, progress=False)
                break
            except Exception as e:
                print("下載重試", e, flush=True)
                time.sleep(10)
        frames.append(df)
        print(f"股價 {i + len(ch)}/{len(syms)}", flush=True)
    big = pd.concat(frames, axis=1)
    big = big.loc[:, ~big.columns.duplicated()]
    C = big.xs("Close", axis=1, level=1)
    V = big.xs("Volume", axis=1, level=1)
    # 補抓第一次沒抓到的
    miss = [s for s in syms if s not in C.columns or C[s].notna().sum() == 0]
    if miss:
        print(f"補抓 {len(miss)} 檔", flush=True)
        try:
            df = yf.download(miss, period="2y", interval="1d", group_by="ticker", auto_adjust=True, threads=False, progress=False)
            if len(miss) == 1:
                df.columns = pd.MultiIndex.from_product([miss, df.columns])
            C = pd.concat([C.drop(columns=[m for m in miss if m in C.columns]), df.xs("Close", axis=1, level=1)], axis=1)
            V = pd.concat([V.drop(columns=[m for m in miss if m in V.columns]), df.xs("Volume", axis=1, level=1)], axis=1)
        except Exception as e:
            print("補抓失敗", e, flush=True)
    C.index = pd.to_datetime(C.index).tz_localize(None).normalize()
    V.index = C.index
    # 同一天可能有兩列（最後一天的時間戳記不是開盤時間），合成一列
    C = C.groupby(level=0).last(); V = V.groupby(level=0).last()
    print("近 4 天每天有收盤的檔數（2年資料）：", C.notna().sum(axis=1).tail(4).to_dict(), flush=True)
    # 拿掉大部分股票都沒資料的日子（假日、半天殘值）
    good = (C.notna().sum(axis=1) >= 0.5 * C.shape[1]) | (C.index == C.index.max())
    return C[good].sort_index(), V[good].sort_index()


def topup(C, V, day):
    """Yahoo 的日K在收盤後幾個小時，最後一天常常是空的（收盤價只在 meta 裡）。
    那天沒收盤價的股票，直接讀 Yahoo 線圖 API 的 meta（regularMarketPrice、regularMarketVolume）補上。"""
    from concurrent.futures import ThreadPoolExecutor
    day = pd.Timestamp(day)
    if day not in C.index:
        C.loc[day] = np.nan
        V.loc[day] = np.nan
        C = C.sort_index(); V = V.reindex(C.index)
    need = [s for s in C.columns if pd.isna(C.at[day, s])]
    print(f"{day.date()} 沒收盤價的 {len(need)} 檔，改讀 Yahoo meta 補", flush=True)
    sess = requests.Session()

    def one(s):
        for k in range(3):
            try:
                r = sess.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=5d&interval=1d", headers=UA, timeout=20)
                if r.status_code == 429:
                    time.sleep(5 * (k + 1)); continue
                m = r.json()["chart"]["result"][0]["meta"]
                t = pd.Timestamp(m["regularMarketTime"], unit="s", tz="America/New_York").tz_localize(None).normalize()
                if t == day and m.get("regularMarketPrice"):
                    return s, float(m["regularMarketPrice"]), float(m.get("regularMarketVolume") or 0)
                return s, None, None
            except Exception:
                time.sleep(2)
        return s, None, None

    got = 0
    with ThreadPoolExecutor(12) as ex:
        for s, p, v in ex.map(one, need):
            if p is not None:
                C.at[day, s] = p
                V.at[day, s] = v
                got += 1
    print(f"meta 補上 {got} 檔", flush=True)
    return C, V


def index_k():
    import time
    import yfinance as yf
    out = []
    for name, t in INDEXES:
        k = []
        for tries in range(3):  # 一次抓一檔，空的就重試（多執行緒偶爾 database is locked）
            try:
                d = yf.download(t, period="2y", interval="1d", auto_adjust=False, threads=False, progress=False)
                if isinstance(d.columns, pd.MultiIndex):
                    d.columns = d.columns.get_level_values(0)
                d = d.dropna(subset=["Close"]).tail(INDEX_DAYS)
                k = [[ix.strftime("%Y-%m-%d"), round(float(r.Open), 2), round(float(r.High), 2), round(float(r.Low), 2), round(float(r.Close), 2)]
                     for ix, r in d.iterrows()]
            except Exception as e:
                print("指數讀不到", name, tries + 1, e)
            if k:
                break
            time.sleep(3)
        out.append({"name": name, "k": k})
    return out


# ---------- 3c. 公司簡介 → 題材（Yahoo 英文簡介關鍵字，加手動修正表） ----------
DESC_FILE = "data/us/desc.csv.gz"
DESC_MINUTES = float(os.environ.get("DESC_MINUTES", "3"))
THEME_HEAD = 350
# 這幾個題材只算這些 Yahoo 產業（大藥廠、通路什麼都做，不標）
THEME_IND_ONLY = {"抗癌藥": ("Biotechnology",), "罕見疾病": ("Biotechnology", "Drug Manufacturers - Specialty"),
                  "雲端軟體": ("Software",), "腦神經": ("Biotechnology", "Drug Manufacturers - Specialty", "Medical", "Medical Care")}
THEME_MANUAL = "data/us/theme_manual.csv"   # 代號,題材,動作(加/拿掉)
THEME_ETF = "data/us/theme_etf.csv"         # us_theme_etf.py：主題 ETF 持股補的題材
NOT_HC = ("Healthcare",)
# (題材, 關鍵字, 只算這些大類 None=不限, 排除這些大類)
THEME_RULES = [
    ("量子電腦", r"quantum comput|quantum processor|qubit|quantum network|quantum-safe|post-quantum|quantum technolog|quantum sens|quantum-resistant", None, ()),
    ("資安", r"\bcyber|cybersecurity|cyber security|cyber-security|endpoint (security|protection)|network security|zero trust|identity security|identity and access|threat (detection|intelligence|protection)|security operations|firewall|data security|security service edge|\bsase\b|\bxdr\b|\bsiem\b", ("Technology", "Industrials", "Communication Services"), ()),
    ("資料中心", r"data cent(er|re)", None, ()),
    ("AI算力", r"ai infrastructure|infrastructure for ai|service the global ai|gpu cluster|gpu cloud|ai cloud|accelerated computing|ai compute|\(ai\) infrastructure|ai factor(y|ies)|ai data cent", None, NOT_HC),
    ("核能", r"nuclear (power|energy|reactor|fuel|plant|generation)|uranium|small modular reactor|\bsmrs?\b|microreactor|fusion (energy|power)", None, NOT_HC),
    ("太空", r"spacecraft|launch vehicle|launch service|space-based|space station|lunar|in-orbit|satellite constellation|low earth orbit|space systems|space exploration|space infrastructure|space economy|satellite-to-|direct-to-device|constellation of|constellations of|satellite (services|communications?|broadband|connectivity|network)", None, ()),
    ("機器人", r"robot|humanoid", None, ()),
    ("無人機", r"\bdrones?\b|unmanned aerial|unmanned aircraft|\bc?-?uas\b|counter-uas|loitering munition|unmanned systems", None, ()),
    ("加密貨幣", r"bitcoin|digital asset|cryptocurrenc|crypto asset|blockchain|stablecoin|ethereum", None, ()),
    ("稀土礦產", r"rare earth|critical mineral|antimony|tungsten|gallium|germanium|graphite", ("Basic Materials", "Industrials", "Energy"), ()),
    ("儲能電池", r"lithium-ion|battery storage|energy storage system|battery energy storage|solid-state batter|battery cell|battery materials|lithium (mining|production|brine|hydroxide|carbonate)", None, NOT_HC),
    ("太陽能", r"\bsolar\b", ("Technology", "Utilities", "Industrials", "Energy"), ()),
    ("氫能", r"hydrogen|fuel cell", None, NOT_HC),
    ("電動車", r"electric vehicle|\bevs?\b|ev charging", ("Consumer Cyclical", "Industrials", "Technology"), ()),
    ("自駕車", r"autonomous (driving|vehicle|trucking)|self-driving|lidar|robotaxi", None, ()),
    ("光通訊", r"optical (network|communication|interconnect|transceiver|component|module)|photonic|transceiver|co-packaged optic", ("Technology",), ()),
    ("記憶體", r"\bdram\b|\bnand\b|memory (chip|product|solution|semiconductor)|high bandwidth memory|\bhbm\b|flash memory", ("Technology",), ()),
    ("電網", r"power grid|electric grid|grid (infrastructure|modernization|equipment)|transmission and distribution|switchgear|\btransformers?\b", ("Industrials", "Utilities"), ()),
    ("減重藥", r"obesity|glp-1|weight (loss|management)", ("Healthcare",), ()),
    ("基因細胞療法", r"gene therap|gene editing|crispr|cell therap|car-t|base editing|rna editing", ("Healthcare",), ()),
    ("飛行車", r"evtol|air taxi|advanced air mobility|vertical take-?off", None, ()),
    ("3D列印", r"3d print|additive manufacturing", None, ()),
    ("大麻", r"cannabis|marijuana", None, ()),
    # 範圍較大的題材（排在後面，同一檔最多顯示 2 個，前面的熱門題材優先）
    ("AI應用", r"ai-powered|artificial intelligence-powered|ai-driven|ai-native|agentic|generative ai|enterprise artificial intelligence|ai platform", ("Technology", "Communication Services", "Industrials", "Consumer Cyclical", "Financial Services"), ()),
    ("國防", r"\bdefense\b|military|missile|munition|warfighter|national security", ("Industrials", "Technology"), ()),
    ("雲端軟體", r"cloud-native|cloud-based|software-as-a-service|\bsaas\b|cloud platform|subscription software", ("Technology",), ()),
    ("網通", r"network(ing)? (infrastructure|equipment)|ethernet|wi-fi|switches and routers|wireless (network|access)", ("Technology",), ()),
    ("金融科技", r"payments? (company|platform|solution|processing|network)|fintech|digital wallet|buy now, pay later|neobank|digital bank|online brokerage", ("Technology", "Financial Services", "Industrials"), ()),
    ("電商", r"e-commerce|online marketplace|internet websites|online retail", ("Consumer Cyclical", "Consumer Defensive", "Communication Services"), ()),
    ("社群交友", r"social network|online dating|dating app", ("Communication Services", "Technology"), ()),
    ("串流影音", r"streaming", ("Communication Services",), ()),
    ("寬頻電信", r"broadband|fiber-to|5g network|wireless carrier|mobile network operator", ("Communication Services",), ()),
    ("旅遊", r"cruise (line|ship|vacation|compan)|cruise operations|travel (services|company|platform)|online travel|hotels? and resorts|vacation ownership|vacation rental", ("Consumer Cyclical",), ()),
    ("數位醫療", r"telehealth|virtual care|digital health|digital clinic|remote patient monitoring|digital musculoskeletal", ("Healthcare",), ()),
    ("抗癌藥", r"oncology|cancer|tumor", ("Healthcare",), ()),
    ("罕見疾病", r"rare disease|orphan drug|rare (genetic|neurological|metabolic)", ("Healthcare",), ()),
    ("腦神經", r"neurostimulation|neuromodulation|neurolog|\beeg\b|brain|psychiatr|mental health|depression|alzheimer|parkinson", ("Healthcare",), ()),
]


def update_desc(order):
    import gzip
    d = {}
    if os.path.exists(DESC_FILE):
        t = pd.read_csv(DESC_FILE, dtype=str, keep_default_na=False)
        d = dict(zip(t["symbol"], t["summary"]))
    todo = [x for x in order if x not in d]
    if todo and DESC_MINUTES > 0:
        import warnings
        import yfinance as yf
        from concurrent.futures import ThreadPoolExecutor
        warnings.filterwarnings("ignore", category=DeprecationWarning)
        t0, got, miss = time.time(), 0, 0

        def one(x):
            try:
                inf = yf.Ticker(x).info or {}
                if not inf.get("quoteType"):
                    return x, None
                return x, (inf.get("longBusinessSummary") or "").replace("\n", " ").strip()[:2000]
            except Exception:
                return x, None
        for i in range(0, len(todo), 4):
            if time.time() - t0 > DESC_MINUTES * 60:
                break
            if miss >= 20:   # 多半被限速 → 停一下
                time.sleep(45)
                miss = 0
            with ThreadPoolExecutor(4) as ex:
                for x, v in ex.map(one, todo[i:i + 4]):
                    if v is None:
                        miss += 1
                    else:
                        d[x] = v      # 空字串也存，代表 Yahoo 沒簡介，不再重抓
                        got += 1
                        miss = 0
        print(f"公司簡介：缺 {len(todo)} 檔（成交額大的先補），這次補到 {got} 檔，花 {time.time() - t0:.0f} 秒", flush=True)
        pd.DataFrame({"symbol": list(d), "summary": list(d.values())}).sort_values("symbol").to_csv(DESC_FILE, index=False, compression="gzip")
    return d


def themes_of(desc, ind):
    """每檔股票的題材清單（依 THEME_RULES 順序），再套手動修正表。"""
    rules = [(n, re.compile(rx, re.I), only, excl) for n, rx, only, excl in THEME_RULES]
    out = {}
    for s, txt in desc.items():
        if not txt:
            continue
        sec = ind.at[s, "sector"] if s in ind.index else ""
        yind = ind.at[s, "industry"] if s in ind.index else ""
        # 主業才算：關鍵字出現在簡介開頭（前 THEME_HEAD 字，通常是公司在做什麼），或整篇出現 3 次以上
        tg = [n for n, rx, only, excl in rules if (only is None or sec in only) and sec not in excl
              and (n not in THEME_IND_ONLY or any(yind.startswith(x) for x in THEME_IND_ONLY[n]))
              and (rx.search(txt[:THEME_HEAD]) or len(rx.findall(txt)) >= 3)]
        for n, iname in (("太陽能", "Solar"), ("核能", "Uranium")):
            if yind == iname and n not in tg:
                tg.insert(0, n)
        if tg:
            out[s] = tg
    removed = set()
    if os.path.exists(THEME_MANUAL):
        t = pd.read_csv(THEME_MANUAL, dtype=str, keep_default_na=False)
        for _, r in t.iterrows():
            s = r["代號"].strip().upper().replace(".", "-")
            th = r["題材"].strip()
            if not s or not th:
                continue
            cur = out.setdefault(s, [])
            if r.get("動作", "").strip() == "拿掉":
                removed.add((s, th))
                if th in cur:
                    cur.remove(th)
            elif th not in cur:
                cur.insert(0, th)
    # 主題 ETF 持股補的題材（us_theme_etf.py 已擋雜訊）：只補到每檔 2 個，手動拿掉的不補
    if os.path.exists(THEME_ETF):
        t = pd.read_csv(THEME_ETF, dtype=str, keep_default_na=False)
        for _, r in t.iterrows():
            s, th = r["代號"].strip().upper(), r["題材"].strip()
            cur = out.setdefault(s, [])
            if s and th and th not in cur and len(cur) < 2 and (s, th) not in removed:
                cur.append(th)
    return {k: v for k, v in out.items() if v}


# ---------- 4. 計算 ----------
def flags(C):
    F = C.ffill()
    res = {}
    for key, w in (("100", 100), ("52", 252)):
        prior = F.shift(1)
        pmax = prior.rolling(w, min_periods=w).max()
        pmin = prior.rolling(w, min_periods=w).min()
        has = C.notna()
        res["hi" + key] = has & (C >= pmax - 1e-9) & pmax.notna()
        res["lo" + key] = has & (C <= pmin + 1e-9) & pmin.notna()
    return res, F


def streak(s):
    n = 0
    for v in reversed(s.tolist()):
        if not v:
            break
        n += 1
    return n



# ---------- 3b. 股數（算市值用：市值 = 股數 × 收盤；Nasdaq 清單卡住的日子也有市值） ----------
SHARES_FILE = "data/us/shares.csv"
SHARES_MINUTES = float(os.environ.get("SHARES_MINUTES", "6"))


def update_shares(uni, today, order):
    """order = 成交額大到小，先補大的（Yahoo 一次大概只讓抓一千多檔，其他留到下次）。"""
    sh = {}
    if os.path.exists(SHARES_FILE):
        t = pd.read_csv(SHARES_FILE, dtype=str, keep_default_na=False)
        sh = {r["symbol"]: (float(r["shares"]), r["asof"], r["src"]) for _, r in t.iterrows() if num(r["shares"])}
    if UNI_SRC == "Nasdaq":   # Nasdaq 有市值和現價 → 直接換算股數，不用另外抓
        for _, r in uni.iterrows():
            if pd.notna(r.get("mcap")) and pd.notna(r.get("px0")) and r["mcap"] > 0 and r["px0"] > 0:
                sh[r["yf"]] = (r["mcap"] / r["px0"], today, "nasdaq")
    want = set(uni["yf"])
    todo = [x for x in order if x in want and x not in sh]
    if todo:
        import warnings
        import yfinance as yf
        warnings.filterwarnings("ignore", category=DeprecationWarning)
        t0, got, miss = time.time(), 0, 0
        for i in range(0, len(todo), 6):
            if time.time() - t0 > SHARES_MINUTES * 60:
                break
            if miss >= 30:   # 連續抓不到 → 多半被限速，停一下再試
                time.sleep(45)
                miss = 0
            from concurrent.futures import ThreadPoolExecutor

            def one(x):
                try:
                    v = yf.Ticker(x).fast_info["shares"]
                    return x, float(v) if v else None
                except Exception:
                    return x, None
            with ThreadPoolExecutor(6) as ex:
                for x, v in ex.map(one, todo[i:i + 6]):
                    if v:
                        sh[x] = (v, today, "yahoo")
                        got += 1
                        miss = 0
                    else:
                        miss += 1
        print(f"股數：缺 {len(todo)} 檔（成交額大的先補），這次從 Yahoo 補到 {got} 檔，花 {time.time() - t0:.0f} 秒", flush=True)
    pd.DataFrame([{"symbol": k, "shares": round(v[0]), "asof": v[1], "src": v[2]} for k, v in sorted(sh.items())]).to_csv(SHARES_FILE, index=False)
    return {k: v[0] for k, v in sh.items()}


def main():
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    uni = universe()
    ind = load_ind()
    ind = fill_ind(ind, uni, today_str)
    os.makedirs("data/us", exist_ok=True)
    ind.sort_index().reset_index().to_csv(IND_FILE, index=False)

    # 確定不是普通股的（ETF、基金…）、Yahoo 說是 SPAC 的，拿掉
    qt = ind["quote_type"].reindex(uni["yf"]).fillna("")
    yind = ind["industry"].reindex(uni["yf"]).fillna("")
    uni = uni[((qt.values == "") | (qt.values == "EQUITY")) & (yind.values != "Shell Companies")]
    syms = uni["yf"].tolist()
    print(f"要算的股票 {len(syms)} 檔", flush=True)

    ix = index_k()
    C, V = prices(syms)
    ixd = [x["k"][-1][0] for x in ix if x["k"]]
    if ixd:
        C, V = topup(C, V, max(ixd))
        good = C.notna().sum(axis=1) >= 0.5 * C.shape[1]
        C, V = C[good], V[good]
    last = C.index[-1]
    D = last.strftime("%Y-%m-%d")
    print(f"最新交易日 {D}，有資料 {int(C.loc[last].notna().sum())} 檔", flush=True)
    fl, F = flags(C)
    DV = (F * V.fillna(0)).rolling(20, min_periods=10).mean() / 1e6       # 20日平均成交金額（百萬美元）
    AV = V.shift(1).rolling(20, min_periods=10).mean()
    SH = update_shares(uni, today_str, DV.loc[last].sort_values(ascending=False).index.tolist())
    DESC = update_desc(DV.loc[last].sort_values(ascending=False).index.tolist())
    TH = themes_of(DESC, ind)

    # 家數走勢：每個流動性門檻各一份
    days = C.index[-KEEP_DAYS:]
    ok100 = F.shift(1).rolling(100, min_periods=100).max().notna().any(axis=1)
    ok52 = F.shift(1).rolling(252, min_periods=252).max().notna().any(axis=1)
    WITCH = set()
    for y in sorted({d.year for d in C.index}):
        for m in (3, 6, 9, 12):
            f = pd.Timestamp(y, m, 1)
            f = f + pd.Timedelta(days=(4 - f.weekday()) % 7 + 14)      # 第三個星期五
            td = [d for d in C.index if f - pd.Timedelta(days=4) <= d <= f]
            if td:
                WITCH.add(td[-1])
    counts = {}
    for L in LEVELS:
        liq = DV >= L
        # 成交金額（億美元）：當天有成交、20日平均成交額過門檻的股票加總；量比 = 當天 ÷ 前20日平均（和台股飛龍策同算法）
        amt = (C * V.fillna(0)).where(C.notna() & liq).sum(axis=1) / 1e8
        amt = amt.where(amt > 0)
        # 四巫日（3/6/9/12 月第三個星期五，休市就提前一天）成交量會失真：標出來、不算進前20日均量
        amr = amt / amt.where(~amt.index.isin(WITCH)).shift(1).rolling(20, min_periods=15).mean()
        rows = []
        for d in days:
            a = C.loc[d].notna() & liq.loc[d]
            rows.append([d.strftime("%Y-%m-%d"),
                         int((fl["hi100"].loc[d] & a).sum()) if ok100.get(d, False) else None,
                         int((fl["lo100"].loc[d] & a).sum()) if ok100.get(d, False) else None,
                         int((fl["hi52"].loc[d] & a).sum()) if ok52.get(d, False) else None,
                         int((fl["lo52"].loc[d] & a).sum()) if ok52.get(d, False) else None,
                         int(a.sum()),
                         clean(float(amt.get(d)), 1) if pd.notna(amt.get(d)) else None,
                         clean(float(amr.get(d)), 3) if pd.notna(amr.get(d)) else None,
                         1 if d in WITCH else 0])
        counts[str(L)] = rows

    meta = uni.set_index("yf")
    # 市值（十億美元）：股數 × 收盤；沒有股數的用 Nasdaq 的市值
    MC = pd.Series({x: SH[x] * float(F.at[last, x]) / 1e9 for x in C.columns if x in SH and pd.notna(F.at[last, x])}, dtype=float)
    for x, v in meta["mcap"].items():
        if x in C.columns and x not in MC.index and v and not pd.isna(v):
            MC[x] = v / 1e9
    tw = {}
    if os.path.exists(TW_FILE):
        t = pd.read_csv(TW_FILE, dtype=str, keep_default_na=False)
        name_col = "台灣相關" if "台灣相關" in t.columns else "台灣供應鏈"
        tw = {r["代號"].strip().upper().replace(".", "-"): {"s": r[name_col].strip(), "t": (r.get("類型") or "").strip(), "w": (r.get("理由") or "").strip()}
              for _, r in t.iterrows() if r.get("代號") and r[name_col].strip()}

    def ind_of(s):
        en = ind.at[s, "industry"] if s in ind.index else ""
        if en:
            return IND_ZH.get(en, en), en, ""
        nas = ind.at[s, "nasdaq_industry"] if s in ind.index else ""
        return (nas or "未分類"), "", "n"

    # 今天上榜：任一清單、流動性 ≥ 最低門檻
    t = {k: v.loc[last] for k, v in fl.items()}
    pick = (t["hi100"] | t["hi52"] | t["lo100"] | t["lo52"]) & (DV.loc[last] >= LEVELS[0])
    win20 = {k: v.iloc[-20:].sum() for k, v in fl.items()}
    prev60_52 = fl["hi52"].iloc[-61:-1].sum()
    prev60_100 = fl["hi100"].iloc[-61:-1].sum()
    max52 = F.shift(1).rolling(252, min_periods=252).max().loc[last]
    max100 = F.shift(1).rolling(100, min_periods=100).max().loc[last]
    min52 = F.shift(1).rolling(252, min_periods=252).min().loc[last]
    pc = F.iloc[-2]
    rows = []
    for s in pick[pick].index:
        c = float(C.at[last, s])
        f = "".join(ch for k, ch in (("hi100", "H"), ("hi52", "Y"), ("lo100", "L"), ("lo52", "W")) if bool(t[k][s]))
        zh, en, src = ind_of(s)
        sec = ind.at[s, "sector"] if s in ind.index else ""
        def ret(n):
            if len(F) <= n or pd.isna(F[s].iloc[-1 - n]) or not F[s].iloc[-1 - n]:
                return None
            return (c / F[s].iloc[-1 - n] - 1) * 100
        m = meta.loc[s] if s in meta.index else {}
        rows.append({
            "c": s.replace("-", "."), "n": clean_name(m.get("name", "")) if len(m) else (ind.at[s, "name"] if s in ind.index else s),
            "f": f, "ind": zh, "ien": en, "isrc": src, "sec": SECTOR_ZH.get(sec, sec),
            "x": (m.get("exch") if len(m) and isinstance(m.get("exch"), str) else None),
            "px": clean(c, 2), "chg": clean((c / pc[s] - 1) * 100, 2) if pd.notna(pc[s]) and pc[s] else None,
            "dv": clean(float(DV.at[last, s]), 1), "vr": clean(float(V.at[last, s]) / AV.at[last, s], 2) if pd.notna(AV.at[last, s]) and AV.at[last, s] else None,
            "mc": clean(float(MC[s]), 2) if s in MC.index else None,
            "h20": int(win20["hi100"][s]), "y20": int(win20["hi52"][s]), "l20": int(win20["lo100"][s]), "w20": int(win20["lo52"][s]),
            "s100": streak(fl["hi100"][s].iloc[-30:]), "s52": streak(fl["hi52"][s].iloc[-30:]),
            "new52": bool(t["hi52"][s]) and int(prev60_52[s]) == 0, "new100": bool(t["hi100"][s]) and int(prev60_100[s]) == 0,
            "off52": clean((c / max(max52[s], c) - 1) * 100, 1) if pd.notna(max52[s]) and max52[s] else None,
            "brk52": clean((c / max52[s] - 1) * 100, 1) if pd.notna(max52[s]) and max52[s] else None,
            "brk100": clean((c / max100[s] - 1) * 100, 1) if pd.notna(max100[s]) and max100[s] else None,
            "up52": clean((c / min52[s] - 1) * 100, 1) if pd.notna(min52[s]) and min52[s] else None,
            "r20": clean(ret(20), 1), "r60": clean(ret(60), 1),
            "tw": tw.get(s), "tg": TH.get(s),
        })

    # 產業熱度：每個門檻 × (今天 52週新高家數, 近5日累計, 今天 100日新高家數, 近5日累計, 這個產業總檔數)
    zh_of = pd.Series({s: ind_of(s)[0] for s in C.columns})
    heat = {}
    for L in LEVELS:
        liq = DV.iloc[-5:] >= L
        tot = (C.loc[last].notna() & (DV.loc[last] >= L)).groupby(zh_of).sum()
        h52 = (fl["hi52"].iloc[-5:] & liq)
        h100 = (fl["hi100"].iloc[-5:] & liq)
        tab = pd.DataFrame({"n52": h52.iloc[-1].groupby(zh_of).sum(), "n52_5": h52.sum().groupby(zh_of).sum(),
                            "n100": h100.iloc[-1].groupby(zh_of).sum(), "n100_5": h100.sum().groupby(zh_of).sum(), "tot": tot}).fillna(0)
        tab = tab[(tab["n52_5"] > 0) | (tab["n100_5"] > 0)].sort_values(["n52", "n52_5", "n100"], ascending=False)
        heat[str(L)] = [[k, int(r.n52), int(r.n52_5), int(r.n100), int(r.n100_5), int(r.tot)] for k, r in tab.iterrows()]

    # 飆股排行：近 1/3/6/12 個月（21/63/126/252 個交易日）漲幅，每個期間 × 市值門檻各取前 60（20日均成交額 ≥ 最低門檻）
    MOM_P = {"1": 21, "3": 63, "6": 126, "12": 252}
    MOM_CAP = [2, 10, 50]   # 十億美元 → 20億／100億／500億
    lastF, has = F.loc[last], C.loc[last].notna()
    dv_ok = DV.loc[last] >= LEVELS[0]
    mcx = MC.reindex(C.columns)
    Rn = {k: (lastF / F.iloc[-1 - n] - 1) * 100 if len(F) > n else pd.Series(dtype=float) for k, n in MOM_P.items()}
    hi252 = F.iloc[-252:].max()
    mtop, mset = {}, set()
    for k in MOM_P:
        mtop[k] = {}
        for cap in MOM_CAP:
            el = Rn[k][(mcx >= cap) & dv_ok & has & Rn[k].notna()]
            ids = el.nlargest(60).index.tolist()
            mtop[k][str(cap)] = [x.replace("-", ".") for x in ids]
            mset.update(ids)
    mrows = []
    for s in sorted(mset):
        c = float(C.at[last, s])
        zh, en, src = ind_of(s)
        sec = ind.at[s, "sector"] if s in ind.index else ""
        m = meta.loc[s] if s in meta.index else {}
        mrows.append({
            "c": s.replace("-", "."), "n": clean_name(m.get("name", "")) if len(m) else (ind.at[s, "name"] if s in ind.index else s),
            "ind": zh, "sec": SECTOR_ZH.get(sec, sec), "x": (m.get("exch") if len(m) and isinstance(m.get("exch"), str) else None),
            "px": clean(c, 2), "chg": clean((c / pc[s] - 1) * 100, 2) if pd.notna(pc[s]) and pc[s] else None,
            "dv": clean(float(DV.at[last, s]), 1), "mc": clean(float(mcx[s]), 2) if pd.notna(mcx[s]) else None,
            "r1": clean(Rn["1"].get(s), 1), "r3": clean(Rn["3"].get(s), 1), "r6": clean(Rn["6"].get(s), 1), "r12": clean(Rn["12"].get(s), 1),
            "off": clean((lastF[s] / hi252[s] - 1) * 100, 1) if pd.notna(hi252[s]) and hi252[s] else None,
            "f": "".join(ch for kk, ch in (("hi100", "H"), ("hi52", "Y")) if bool(t[kk][s])),
            "y20": int(win20["hi52"][s]), "tw": tw.get(s), "tg": TH.get(s),
        })
    mom = {"caps": MOM_CAP, "top": mtop, "rows": mrows}

    # 相對強勢：個股近 3/10/20/60 日漲幅 − 大盤（標普500／那斯達克，網頁切換），另寫一個檔給 us_rs.html
    try:
        RS_WIN = [3, 10, 20, 60]
        RL_DAYS = 40
        ixs = {}
        for key, nm in (("spx", "S&P 500"), ("ixic", "Nasdaq")):
            k = next((x["k"] for x in ix if x["name"] == nm), [])
            ser = pd.Series({pd.Timestamp(r[0]): r[4] for r in k}, dtype=float)
            ser = ser.reindex(ser.index.union(F.index)).ffill().reindex(F.index)
            ixs[key] = ser
        heat_rk = {h[0]: i + 1 for i, h in enumerate(heat[str(DEFAULT_LEVEL)][:10]) if h[1] > 0}
        DVT = F.loc[last] * V.loc[last].fillna(0) / 1e6
        sel = has & (DV.loc[last] >= LEVELS[0])
        spx = ixs["spx"]
        rsrows = []
        for s in sel[sel].index:
            c = float(C.at[last, s])
            zh, en, src = ind_of(s)
            sec = ind.at[s, "sector"] if s in ind.index else ""
            m = meta.loc[s] if s in meta.index else {}
            b = [clean(float(F[s].iloc[-1 - n]), 4) if len(F) > n and pd.notna(F[s].iloc[-1 - n]) and F[s].iloc[-1 - n] else None for n in RS_WIN]
            tail = F[s].iloc[-RL_DAYS - 1:]
            rat = (tail / spx.iloc[-RL_DAYS - 1:]).dropna()
            rl = [round(float(v / rat.iloc[0] * 100), 1) for v in rat] if len(rat) >= 2 and len(rat) == len(tail) else None
            rsrows.append({
                "c": s.replace("-", "."), "n": clean_name(m.get("name", "")) if len(m) else (ind.at[s, "name"] if s in ind.index else s),
                "ind": zh, "sec": SECTOR_ZH.get(sec, sec), "x": (m.get("exch") if len(m) and isinstance(m.get("exch"), str) else None),
                "px": clean(c, 4), "pc": clean(float(pc[s]), 4) if pd.notna(pc[s]) else None, "b": b,
                "dv": clean(float(DV.at[last, s]), 1), "dvt": clean(float(DVT[s]), 1),
                "mc": clean(float(mcx[s]), 2) if pd.notna(mcx[s]) else None, "rl": rl,
                "f": "".join(ch for kk, ch in (("hi100", "H"), ("hi52", "Y")) if bool(t[kk][s])),
                "heat": heat_rk.get(zh), "tw": tw.get(s), "tg": TH.get(s),
            })
        def ixo(key, name):
            x = ixs[key]
            return {"name": name, "now": clean(float(x.iloc[-1]), 2), "prev": clean(float(x.iloc[-2]), 2),
                    "base": [clean(float(x.iloc[-1 - n]), 2) if pd.notna(x.iloc[-1 - n]) else None for n in RS_WIN],
                    "rl": [clean(float(v), 2) for v in x.iloc[-RL_DAYS - 1:]]}
        hot_th = {}
        for s in C.columns:
            if s in TH and (bool(t["hi52"][s]) or bool(t["hi100"][s])) and DV.at[last, s] >= DEFAULT_LEVEL:
                for th in TH[s]:
                    hot_th[th] = hot_th.get(th, 0) + 1
        rs_out = {"date": D, "built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "win": RS_WIN, "rl_days": RL_DAYS,
                  "levels": LEVELS, "default_level": DEFAULT_LEVEL,
                  "index": {"spx": ixo("spx", "標普500"), "ixic": ixo("ixic", "那斯達克")}, "themes": [r[0] for r in THEME_RULES], "hot_themes": hot_th, "rows": rsrows}
        with open(RS_OUT, "w", encoding="utf-8") as fh:
            json.dump(rs_out, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"相對強勢 {len(rsrows)} 檔寫入 {RS_OUT}", flush=True)
    except Exception as e:
        print("相對強勢算不出來（創高清單照常）：", repr(e), flush=True)

    out = {"date": D, "built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "levels": LEVELS, "default_level": DEFAULT_LEVEL,
           "universe": int(C.loc[last].notna().sum()), "counts": counts, "heat": heat, "index": ix,
           "ind_done": int((ind["quote_type"] != "").sum()), "ind_all": int(len(ind)), "rows": rows, "mom": mom}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))

    # 小摘要（盤前簡報用）
    cd = counts[str(DEFAULT_LEVEL)][-1]
    lv = DV.loc[last] >= DEFAULT_LEVEL
    top = sorted([r for r in rows if "Y" in r["f"] and (r["dv"] or 0) >= DEFAULT_LEVEL], key=lambda r: -(r["mc"] or 0))
    summ = {"date": D, "liquidity": f"20日均成交額 ≥ {DEFAULT_LEVEL}百萬美元",
            "index": {x["name"]: (round((x["k"][-1][4] / x["k"][-2][4] - 1) * 100, 2) if len(x["k"]) > 1 else None) for x in ix},
            "counts": {"52週新高": cd[3], "52週新低": cd[4], "100日新高": cd[1], "100日新低": cd[2], "有成交檔數": cd[5]},
            "top_industries_52w": [{"產業": h[0], "今天": h[1], "近5日": h[2], "產業檔數": h[5]} for h in heat[str(DEFAULT_LEVEL)][:10]],
            "largest_52w_highs": [{"代號": r["c"], "名稱": r["n"], "產業": r["ind"], "漲幅": r["chg"], "市值億美元": round(r["mc"] * 10, 0) if r["mc"] else None,
                                   "台灣相關": (r["tw"] or {}).get("s", ""), "類型": (r["tw"] or {}).get("t", "")} for r in top[:15]],
            "repeat_52w_highs": [{"代號": r["c"], "名稱": r["n"], "產業": r["ind"], "近20日創高次數": r["y20"], "台灣相關": (r["tw"] or {}).get("s", ""), "類型": (r["tw"] or {}).get("t", "")}
                                 for r in sorted(top, key=lambda r: -r["y20"]) if r["y20"] >= 5][:20],
            "momentum_6m_cap10B": [{"代號": r["c"], "名稱": r["n"], "產業": r["ind"], "近6月漲幅": r["r6"], "市值億美元": round(r["mc"] * 10, 0) if r["mc"] else None}
                                   for r in sorted([r for r in mrows if r["c"] in set(mtop["6"]["10"][:15])], key=lambda r: -(r["r6"] or 0))]}
    with open(SUMMARY, "w", encoding="utf-8") as fh:
        json.dump(summ, fh, ensure_ascii=False, indent=1)
    unk = sorted({r["ien"] for r in rows if r["ien"] and r["ien"] not in IND_ZH})
    print(f"已寫入 {OUT}：{D}；門檻 {DEFAULT_LEVEL}M 52週新高 {cd[3]}、新低 {cd[4]}、100日新高 {cd[1]}、新低 {cd[2]}；上榜 {len(rows)} 檔；"
          f"細產業已分類 {out['ind_done']}/{out['ind_all']}；沒翻譯的產業：{unk}", flush=True)


if __name__ == "__main__":
    main()
