"""預覽用：台股今天創新高的股票，抓新聞標題找題材。只讀公開新聞列表，慢慢讀，結果寫到 out/tw_news.json（不改網站）。"""
import json, os, re, time, html, urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import requests
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
DAYS = 30
d = json.load(open("data/high_web.json", encoding="utf-8"))
stocks = [(r["c"], r["n"]) for r in d["rows"] if str(r.get("f", "")).startswith("H")]
now = datetime.now(timezone.utc)
out = {"date": d.get("date"), "stocks": {}}
for code, name in stocks:
    arts = []
    try:
        q = urllib.parse.quote(f'"{name}" {code}')
        x = requests.get(f"https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant", headers=UA, timeout=40).text
        for it in re.findall(r"<item>(.*?)</item>", x, re.S):
            ti = html.unescape(re.sub(r"<.*?>", "", (re.search(r"<title>(.*?)</title>", it, re.S) or [None, ""])[1]))
            src = html.unescape((re.search(r"<source[^>]*>(.*?)</source>", it, re.S) or [None, ""])[1])
            pd_ = re.search(r"<pubDate>(.*?)</pubDate>", it)
            try: dt = parsedate_to_datetime(pd_.group(1)) if pd_ else None
            except Exception: dt = None
            if src and ti.endswith(" - " + src): ti = ti[: -len(" - " + src)]
            link = (re.search(r"<link>(.*?)</link>", it, re.S) or [None, ""])[1]
            arts.append({"t": ti, "s": src or "Google新聞", "d": dt.strftime("%Y-%m-%d") if dt else "", "u": link, "old": bool(dt and now - dt > timedelta(days=DAYS))})
    except Exception as e:
        out.setdefault("err", []).append([code, "google", str(e)[:80]])
    time.sleep(2.5)
    try:
        j = requests.get(f"https://ess.api.cnyes.com/ess/api/v1/news/keyword?q={code}&limit=30&page=1", headers=UA, timeout=40).json()
        for it in j["data"]["items"]:
            ti = re.sub(r"</?mark>", "", it.get("title") or "")
            ts = it.get("publishAt")
            dt = datetime.fromtimestamp(ts, timezone.utc) if ts else None
            arts.append({"t": ti, "s": "鉅亨網", "d": dt.strftime("%Y-%m-%d") if dt else "", "u": f"https://news.cnyes.com/news/id/{it.get('newsId')}", "old": bool(dt and now - dt > timedelta(days=DAYS))})
    except Exception as e:
        out.setdefault("err", []).append([code, "cnyes", str(e)[:80]])
    time.sleep(2.5)
    out["stocks"][code] = {"n": name, "a": arts}
    print(code, name, len(arts), flush=True)
os.makedirs("out", exist_ok=True)
json.dump(out, open("out/tw_news.json", "w"), ensure_ascii=False)
