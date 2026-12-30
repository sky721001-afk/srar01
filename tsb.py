"""庫藏股（公司買回自己股份）資料：公開資訊觀測站「買回自己公司股份彙總統計表」t35sc09，上市＋上櫃，97 年起全部。
每一次董事會決議一列：決議日、目的、預定買回股數、價格區間、預定期間、是否執行完畢、已買回股數、執行率、均價、佔股本、未執行完畢原因。
寫 data/tsb/tsb.csv（每次整份重抓覆蓋）。python tsb.py
"""
import csv, os, re, sys, time
import requests, urllib3
urllib3.disable_warnings()

B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
OUT = "data/tsb/tsb.csv"
COLS = ["市場", "代號", "名稱", "決議日", "目的", "上限金額", "預定股數", "價低", "價高", "起", "迄", "完畢",
        "已買股數", "註銷轉讓股數", "執行率", "總金額", "均價", "佔股本", "原因"]


def txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


def roc(s):
    m = re.fullmatch(r"(\d{2,3})/(\d{1,2})/(\d{1,2})", s.strip())
    return f"{int(m.group(1)) + 1911}/{int(m.group(2)):02d}/{int(m.group(3)):02d}" if m else ""


def n(s):
    return s.replace(",", "").strip()


def fetch(tk):
    for k in range(6):
        try:
            r = requests.post(B + "ajax_t35sc09", data=dict(encodeURIComponent="1", step="1", firstin="1", off="1",
                              TYPEK=tk, co_id="", isnew="false"),
                              headers=dict(UA, Referer=B + "t35sc09"), timeout=(20, 300), verify=False)
            r.encoding = "utf-8"
            if r.status_code == 200 and "彙總統計表" in r.text and len(r.text) > 100000:
                return r.text
            print(f"  {tk} 第{k+1}次 HTTP {r.status_code} len={len(r.text)} {txt(r.text)[:80]}", flush=True)
        except Exception as e:
            print(f"  {tk} 第{k+1}次 {type(e).__name__}", flush=True)
        time.sleep(30 * (k + 1))
    return None


def parse(t, mk):
    rows, bad = [], {}
    for tr in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t):
        tds = [txt(x) for x in re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr)]
        if len(tds) < 18 or not re.fullmatch(r"\d+", tds[0]) or not re.fullmatch(r"\d{4}[A-Z]?", tds[1]):
            if len(tds) >= 10 and re.fullmatch(r"\d+", tds[0] if tds else ""):
                bad[len(tds)] = bad.get(len(tds), 0) + 1
            continue
        if len(tds) == 20:      # 序號 代號 名稱 決議日 目的 上限 預定 最低 最高 起 迄 完畢 一定標準 已買 註銷轉讓 比例 金額 均價 佔比 原因
            c = tds[1:12] + tds[13:20]
        elif len(tds) == 19:    # 沒有「買回達一定標準資料」欄
            c = tds[1:19]
        else:
            bad[len(tds)] = bad.get(len(tds), 0) + 1
            continue
        d = dict(zip(COLS[1:], c))
        for k in ("決議日", "起", "迄"):
            d[k] = roc(d[k])
        if not d["決議日"]:
            bad["date"] = bad.get("date", 0) + 1
            continue
        for k in ("上限金額", "預定股數", "價低", "價高", "已買股數", "註銷轉讓股數", "執行率", "總金額", "均價", "佔股本"):
            d[k] = n(d[k])
        d["原因"] = d["原因"][:120]
        rows.append(dict(d, 市場=mk))
    print(f"{mk} {len(rows)} 列，格式不符 {bad}", flush=True)
    return rows


def main():
    rows = []
    for tk, mk in (("sii", "上市"), ("otc", "上櫃")):
        t = fetch(tk)
        if not t:
            sys.exit(f"{mk} 抓不到")
        rows += parse(t, mk)
        time.sleep(5)
    if len(rows) < 3000:
        sys.exit(f"列數太少 {len(rows)}，不覆蓋")
    rows.sort(key=lambda d: (d["決議日"], d["代號"]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
    print("寫入", OUT, len(rows), "列；最新決議日", rows[-1]["決議日"], flush=True)


if __name__ == "__main__":
    main()
