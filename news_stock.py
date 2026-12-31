"""每檔股票的新聞日期（給潛龍鏡 K 線下方的新聞標記）→ data/news/NN.json（NN = 代號前兩碼）

來源（免費、只讀，和 theme_news.py 同一套）：Google 新聞 RSS 搜尋「"名稱" 代號」、鉅亨網關鍵字新聞。
只留標題裡有這檔名稱或 (代號) 的新聞，轉貼同一篇只算一篇，保留近 400 天。
每晚先抓「地緣偷吃排行」的股票，剩下的時間輪流抓全市場（最久沒抓的先抓），幾天輪完一圈。
用法：python news_stock.py [--minutes 50] [--codes 6241,2330]
"""
import argparse
import glob
import html
import json
import os
import re
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
TW = timezone(timedelta(hours=8))
OUT = "data/news"
KEEP = 400
GAP = 2.5


def log(*a):
    print(*a, flush=True)


def fetch(code, name):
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
            if dt:
                arts.append([dt.astimezone(TW).strftime("%Y/%m/%d"), src or "Google新聞", ti.strip(), link])
    except Exception as e:
        log(code, "google", str(e)[:80])
    time.sleep(GAP)
    try:
        j = requests.get(f"https://ess.api.cnyes.com/ess/api/v1/news/keyword?q={code}&limit=50&page=1", headers=UA, timeout=40).json()
        for it in j["data"]["items"]:
            ts = it.get("publishAt")
            if ts:
                arts.append([datetime.fromtimestamp(ts, timezone.utc).astimezone(TW).strftime("%Y/%m/%d"), "鉅亨網",
                             re.sub(r"</?mark>", "", it.get("title") or "").strip(), f"https://news.cnyes.com/news/id/{it.get('newsId')}"])
    except Exception as e:
        log(code, "cnyes", str(e)[:80])
    time.sleep(GAP)
    return arts


# 理財寶「股市爆料同學會」這類是網友留言區，不是新聞（使用者 12/19）
JUNK = re.compile(r"同學會|討論區")


def keep_rel(code, name, arts):
    base = name.replace("-KY", "").replace("-創", "").replace("KY創", "").replace("*", "")
    cre = re.compile(r"[(（]" + code + r"[)）]|^" + code + r"\s")
    seen, out = set(), []
    for a in sorted(arts, key=lambda a: a[0]):
        ti = a[2]
        if JUNK.search(ti) or JUNK.search(a[1] or ""):
            continue
        if not (base and base in ti) and not cre.search(ti):
            continue
        key = re.sub(r"\W", "", re.split(r" - |｜|\| ", ti)[0])[:22]
        if key in seen:
            continue
        seen.add(key)
        out.append(a)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=50)
    ap.add_argument("--codes", default="")
    args = ap.parse_args()
    t0 = time.time()
    names = dict(pd.read_csv("data/k/names.csv", dtype=str, encoding="utf-8-sig").values)
    os.makedirs(OUT, exist_ok=True)
    st_p = f"{OUT}/state.json"
    state = json.load(open(st_p, encoding="utf-8")) if os.path.exists(st_p) else {}

    pri = []
    if args.codes:
        pri = [c.strip() for c in args.codes.split(",") if c.strip()]
    else:
        for fn in ("group_rank.json", "group_near.json"):   # 12/31 同組群組不算了，在地伏龍（group_near）也排前面
            try:
                g = json.load(open(f"data/geo/{fn}", encoding="utf-8"))
                for rows in g["rank"].values():
                    pri += [r["c"] for r in rows]
            except Exception:
                pass
    pri = [c for c in dict.fromkeys(pri) if c in names]
    today = datetime.now(TW).strftime("%Y/%m/%d")
    pri = [c for c in pri if state.get(c) != today]
    rest = sorted((c for c in names if re.fullmatch(r"[1-9]\d{3}", c) and c not in pri), key=lambda c: state.get(c, ""))
    order = pri + ([] if args.codes else rest)
    log(f"優先 {len(pri)} 檔，輪流 {len(rest)} 檔，時間上限 {args.minutes} 分")

    files = {}

    def load(nn):
        if nn not in files:
            p = f"{OUT}/{nn}.json"
            files[nn] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        return files[nn]

    cut = (datetime.now(TW) - timedelta(days=KEEP)).strftime("%Y/%m/%d")
    done = 0
    for c in order:
        if time.time() - t0 > args.minutes * 60:
            break
        arts = keep_rel(c, names[c], fetch(c, names[c]))
        f = load(c[:2])
        old = f.get(c, [])
        merged = keep_rel(c, names[c], old + arts)
        f[c] = [a for a in merged if a[0] >= cut]
        state[c] = today
        done += 1
        if done <= 5 or done % 50 == 0:
            log(f"  [{done}] {c} {names[c]}：這次 {len(arts)} 篇，共 {len(f[c])} 篇，最早 {f[c][0][0] if f[c] else '-'}")
    for nn, f in files.items():
        with open(f"{OUT}/{nn}.json", "w", encoding="utf-8") as fh:
            json.dump(f, fh, ensure_ascii=False, separators=(",", ":"))
    with open(st_p, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    log(f"完成 {done} 檔，{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
