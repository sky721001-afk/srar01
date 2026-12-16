"""法說會日期（公開資訊觀測站舊版「法人說明會一覽表」t100sb02_1）。
抓上市、上櫃「這個月 + 下個月」的法說會，存成 data/conference.csv：
  代號, 名稱, 日期(YYYY/MM/DD), 時間, 市場
網頁 CB專區用它在股名下面標「今日法說」。
抓失敗的月份沿用上次的資料（不會被清空）；超過 60 天前的舊資料會刪掉，檔案不會越長越大。
"""
import os, re, time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import urllib3

urllib3.disable_warnings()
URL = "https://mopsov.twse.com.tw/mops/web/ajax_t100sb02_1"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
      "Referer": "https://mopsov.twse.com.tw/mops/web/t100sb02_1"}
OUT = "data/conference.csv"
MARKETS = {"sii": "上市", "otc": "上櫃"}
KEEP_DAYS = 60


def _txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x).replace("\xa0", " ").replace("&nbsp;", " ")).strip()


def fetch(typek, roc_year, month):
    data = {"encodeURIComponent": "1", "step": "1", "firstin": "1", "off": "1", "TYPEK": typek,
            "year": str(roc_year), "month": str(month), "co_id": ""}
    verify = True
    for k in range(3):
        try:
            r = requests.post(URL, data=data, headers=UA, timeout=(15, 60), verify=verify)
            if r.status_code == 200 and ("公司代號" in r.text or "查無" in r.text):
                return r.text
            print(f"  {typek} {roc_year}/{month} 第{k+1}次：HTTP {r.status_code}，長度 {len(r.text)}，"
                  f"開頭：{_txt(r.text)[:120]}", flush=True)
        except requests.exceptions.SSLError:
            verify = False
        except Exception as e:
            print(f"  {typek} {roc_year}/{month} 第{k+1}次連線失敗：{type(e).__name__}", flush=True)
        time.sleep(5 * (k + 1))
    return None


def parse(html, market):
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S | re.I):
        tds = [_txt(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
        if len(tds) < 4 or not re.fullmatch(r"\d{4,6}[A-Z]?", tds[0]):
            continue
        dates = re.findall(r"(\d{2,3})/(\d{1,2})/(\d{1,2})", tds[2])
        if not dates:
            continue
        # 有時是一段期間（例如 115/12/09 至 115/12/10）：3 天內的每一天都記；
        # 更長的通常是一連串的投資人拜會（例如兩週），只記第一天，免得每天都標「今日法說」
        y, m, d = (int(v) for v in dates[0])
        start = datetime(y + 1911, m, d)
        end = start
        if len(dates) > 1:
            y2, m2, d2 = (int(v) for v in dates[1])
            end = max(start, datetime(y2 + 1911, m2, d2))
            if (end - start).days > 2:
                end = start
        day = start
        while day <= end:
            rows.append({"代號": tds[0], "名稱": tds[1], "日期": day.strftime("%Y/%m/%d"), "時間": tds[3], "市場": market})
            day += timedelta(days=1)
    return rows


def main():
    now = datetime.now(timezone.utc) + timedelta(hours=8)
    months = [(now.year, now.month)]
    nxt = (now.replace(day=1) + timedelta(days=32))
    months.append((nxt.year, nxt.month))

    got, ok_keys = [], set()
    for typek, market in MARKETS.items():
        for y, m in months:
            html = fetch(typek, y - 1911, m)
            if html is None:
                print(f"{market} {y}/{m:02d}：抓不到，沿用舊資料", flush=True)
                continue
            rows = parse(html, market)
            ok_keys.add((market, f"{y}/{m:02d}"))
            got += rows
            print(f"{market} {y}/{m:02d}：{len(rows)} 筆", flush=True)
            time.sleep(3)

    new = pd.DataFrame(got, columns=["代號", "名稱", "日期", "時間", "市場"])
    if os.path.exists(OUT):
        old = pd.read_csv(OUT, dtype={"代號": str}, encoding="utf-8-sig")
        # 這次有抓成功的「市場+月份」用新的，其他沿用舊的
        old_key = list(zip(old["市場"], old["日期"].str[:7]))
        old = old[[k not in ok_keys for k in old_key]]
        new = pd.concat([old, new], ignore_index=True)
    cutoff = (now - timedelta(days=KEEP_DAYS)).strftime("%Y/%m/%d")
    new = new[new["日期"] >= cutoff].drop_duplicates(["代號", "日期"]).sort_values(["日期", "代號"])
    if not ok_keys and not os.path.exists(OUT):
        raise SystemExit("法說會一筆都沒抓到，也沒有舊檔")
    new.to_csv(OUT, index=False, encoding="utf-8-sig")
    today = now.strftime("%Y/%m/%d")
    t = new[new["日期"] == today]
    print(f"已寫入 {OUT}：{len(new)} 筆；今天（{today}）{len(t)} 家：{'、'.join(t['名稱'].head(30))}", flush=True)


if __name__ == "__main__":
    main()
