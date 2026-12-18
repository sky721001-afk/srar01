"""暫時測試：免費題材來源抓不抓得到（只讀公開頁面，慢慢讀，不寫任何檔案）。測完刪掉。"""
import re, time, io, json, urllib.parse
import requests
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
def get(u, **kw):
    try:
        r = requests.get(u, headers=UA, timeout=40, **kw); return r.status_code, r.content
    except Exception as e:
        return -1, str(e)[:100].encode()
def show(tag, u, check=None):
    code, b = get(u); time.sleep(2.5)
    txt = b.decode('utf-8', 'ignore')
    extra = check(txt, b) if check and code == 200 else ''
    print(f"== {tag} | {code} | {len(b)} bytes | {extra}\n   {u}\n   head: {txt[:160]!r}", flush=True)
    return code, txt, b
tick = lambda t, b: f"tickers-like={len(set(re.findall(r'\b[A-Z]{2,5}\b', t)))}"
# ---------- US theme ETF holdings ----------
for t in ["qtum", "cibr", "botz", "nlr", "arkx"]:
    show(f"stockanalysis {t}", f"https://stockanalysis.com/etf/{t}/holdings/",
         lambda x, b: f"stock-links={len(set(re.findall(r'/stocks/([a-z.\-]+)/', x)))}")
show("ssga XAR xlsx", "https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/holdings-daily-us-en-xar.xlsx", lambda x, b: f"xlsx={b[:2]==b'PK'}")
show("ssga ROKT xlsx", "https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/holdings-daily-us-en-rokt.xlsx", lambda x, b: f"xlsx={b[:2]==b'PK'}")
show("ishares SOXX csv", "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?fileType=csv&fileName=SOXX_holdings&dataType=fund", tick)
show("ark ARKX csv", "https://assets.ark-funds.com/fund-documents/funds-etf-csv/ARK_SPACE_EXPLORATION_&_INNOVATION_ETF_ARKX_HOLDINGS.csv", tick)
show("globalx BOTZ page", "https://www.globalxetfs.com/funds/botz/", lambda x, b: f"csv-links={re.findall(r'https?://[^\"]+holdings[^\"]+\.csv', x)[:2]}")
show("firsttrust CIBR", "https://www.ftportfolios.com/Retail/Etf/EtfHoldings.aspx?Ticker=CIBR", tick)
show("vaneck NLR", "https://www.vaneck.com/us/en/investments/uranium-nuclear-energy-etf-nlr/holdings/", tick)
show("invesco TAN", "https://www.invesco.com/us/financial-products/etfs/holdings/main/holdings/0?audienceType=Investor&action=download&ticker=TAN", tick)
show("defiance QTUM", "https://www.defianceetfs.com/qtum/", tick)
# ---------- Taiwan news by stock ----------
for code, name in [("3617", "碩天"), ("4576", "大銀微系統"), ("6245", "立端")]:
    q = urllib.parse.quote(f"{name} {code}")
    c, t, b = show(f"googlenews {code}", f"https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
                   lambda x, b: f"items={x.count('<item>')}")
    if c == 200:
        for ti, src in re.findall(r'<item><title>(.*?)</title>.*?<source[^>]*>(.*?)</source>', t)[:6]:
            print("     -", src, "|", ti[:80])
    c, t, b = show(f"cnyes {code}", f"https://ess.api.cnyes.com/ess/api/v1/news/keyword?q={code}&limit=10&page=1",
                   lambda x, b: f"titles={len(re.findall(r'\"title\"', x))}")
    if c == 200:
        try:
            for it in json.loads(t)['data']['items'][:5]: print("     -", it.get('title'), "|", (it.get('summary') or '')[:60])
        except Exception as e: print("     parse", e)
    show(f"yahoo {code}", f"https://tw.stock.yahoo.com/quote/{code}.TW/news", lambda x, b: f"name-hits={x.count(name)}")
    show(f"moneydj {code}", f"https://www.moneydj.com/kmdj/search/list.aspx?_QueryType_=NW&_Query_={urllib.parse.quote(name)}", lambda x, b: f"name-hits={x.count(name)}")
