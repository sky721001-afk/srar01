"""除權息、減資參考價（證交所、櫃買中心官方公告）→ data/k/corpact.csv

欄位：代號, 日期（除權息日／減資恢復買賣日，yyyy/mm/dd）, 類型（息／權／權息／減資）, 前收, 參考價
  價格還原因子＝參考價 ÷ 前收：這天以前的收盤價乘上它，報酬才不會被除權息、減資的跳空算錯。
  股數因子（只在權、權息、減資）＝前收 ÷ 參考價（近似）：這天以前的張數乘上它，換算成現在的股數。
來源：TWSE TWT49U（除權除息計算結果表）、TWTAUU（減資恢復買賣參考價）；TPEx exDailyQ、revivt。
用法：python corpact.py [起日 yyyymmdd，預設 3 年前]
"""
import csv, os, re, sys, time
from datetime import date, timedelta
import requests

H = {"User-Agent": "Mozilla/5.0"}
OUT = "data/k/corpact.csv"
PAR = "data/k/parchg.csv"   # 變更面額（分割／反分割），另存一份：網頁 K 線還原一定用；後端排名（戰、飆股手…）要 ADJ_PAR=1 才用（見 adjust.py）


def roc(s):
    """112年12月19日 / 112/12/19 / 1130205 → 2023/12/19"""
    n = re.findall(r"\d+", s)
    if len(n) == 1 and len(n[0]) == 7:
        n = [n[0][:3], n[0][3:5], n[0][5:]]
    y, m, d = (int(x) for x in n[:3])
    return f"{y + 1911:04d}/{m:02d}/{d:02d}"


def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None


def get(url, data=None):
    for i in range(4):
        try:
            r = requests.post(url, data=data, headers=H, timeout=90) if data else requests.get(url, headers=H, timeout=90)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print("  重試", i + 1, e)
            time.sleep(5 * (i + 1))
    raise SystemExit(f"抓不到 {url}")


def rows_of(d):
    if "fields" in d:
        return d["fields"], d.get("data", [])
    t = (d.get("tables") or [{}])[0]
    return t.get("fields", []), t.get("data", [])


def main():
    end = date.today()
    start = sys.argv[1] if len(sys.argv) > 1 else (end - timedelta(days=3 * 366 + 30)).strftime("%Y%m%d")
    s8, e8 = start, end.strftime("%Y%m%d")
    s_tw = f"{s8[:4]}/{s8[4:6]}/{s8[6:]}"; e_tw = end.strftime("%Y/%m/%d")
    out = []
    # 上市 除權息
    f, rs = rows_of(get(f"https://www.twse.com.tw/rwd/zh/exRight/TWT49U?startDate={s8}&endDate={e8}&response=json"))
    i = {k: f.index(k) for k in ["資料日期", "股票代號", "除權息前收盤價", "除權息參考價", "權/息"]}
    for r in rs:
        out.append([r[i["股票代號"]].strip(), roc(r[i["資料日期"]]), r[i["權/息"]].strip(), num(r[i["除權息前收盤價"]]), num(r[i["除權息參考價"]])])
    n1 = len(out)
    # 上市 減資
    f, rs = rows_of(get(f"https://www.twse.com.tw/rwd/zh/reducation/TWTAUU?startDate={s8}&endDate={e8}&response=json"))
    i = {k: f.index(k) for k in ["恢復買賣日期", "股票代號", "停止買賣前收盤價格", "恢復買賣參考價"]}
    for r in rs:
        out.append([r[i["股票代號"]].strip(), roc(r[i["恢復買賣日期"]]), "減資", num(r[i["停止買賣前收盤價格"]]), num(r[i["恢復買賣參考價"]])])
    n2 = len(out)
    # 上櫃 除權息
    f, rs = rows_of(get("https://www.tpex.org.tw/www/zh-tw/bulletin/exDailyQ", {"startDate": s_tw, "endDate": e_tw, "response": "json"}))
    i = {k: f.index(k) for k in ["除權息日期", "代號", "除權息前收盤價", "除權息參考價", "權/息"]}
    for r in rs:
        t = r[i["權/息"]].strip().replace("除", "")
        out.append([r[i["代號"]].strip(), roc(r[i["除權息日期"]]), t, num(r[i["除權息前收盤價"]]), num(r[i["除權息參考價"]])])
    n3 = len(out)
    # 上櫃 減資
    f, rs = rows_of(get("https://www.tpex.org.tw/www/zh-tw/bulletin/revivt", {"startDate": s_tw, "endDate": e_tw, "response": "json"}))
    i = {k: f.index(k) for k in ["恢復買賣日期", "股票代號", "最後交易日之收盤價格", "減資恢復買賣開始日參考價格"]}
    for r in rs:
        out.append([r[i["股票代號"]].strip(), roc(r[i["恢復買賣日期"]]), "減資", num(r[i["最後交易日之收盤價格"]]), num(r[i["減資恢復買賣開始日參考價格"]])])
    # 只留普通股（4 碼）、價格都有的
    keep = [x for x in out if re.fullmatch(r"[1-9]\d{3}", x[0]) and x[3] and x[4] and x[3] > 0 and x[4] > 0]
    keep = sorted({(x[0], x[1], x[2]): x for x in keep}.values(), key=lambda x: (x[0], x[1]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["代號", "日期", "類型", "前收", "參考價"])
        w.writerows(keep)
    kinds = {}
    for x in keep:
        kinds[x[2]] = kinds.get(x[2], 0) + 1
    print(f"上市除權息 {n1}、上市減資 {n2 - n1}、上櫃除權息 {n3 - n2}、上櫃減資 {len(out) - n3}；普通股 {len(keep)} 筆 {kinds} → {OUT}")


def par_change(s8, e8, s_tw, e_tw):
    """變更面額恢復買賣參考價（證交所 TWTB8U、櫃買 pvChgRslt）→ data/k/parchg.csv
    欄位同 corpact.csv（類型＝面額）：前收＝停止買賣前收盤，參考價＝恢復買賣參考價；比例＝前收÷參考價（國巨 546→136.5＝4 倍）。"""
    out = []
    f, rs = rows_of(get(f"https://www.twse.com.tw/rwd/zh/change/TWTB8U?startDate={s8}&endDate={e8}&response=json"))
    i = {k: f.index(k) for k in ["恢復買賣日期", "股票代號", "停止買賣前收盤價格", "恢復買賣參考價"]}
    for r in rs:
        out.append([r[i["股票代號"]].strip(), roc(r[i["恢復買賣日期"]]), "面額", num(r[i["停止買賣前收盤價格"]]), num(r[i["恢復買賣參考價"]])])
    n1 = len(out)
    try:
        f, rs = rows_of(get("https://www.tpex.org.tw/www/zh-tw/bulletin/pvChgRslt", {"startDate": s_tw, "endDate": e_tw, "response": "json"}))
        print("櫃買變更面額欄位：", f)
        def col(*keys):
            for j, name in enumerate(f):
                if all(k in name for k in keys):
                    return j
            raise KeyError(keys)
        jd, jc = col("恢復"), col("代號")
        jp = next((j for j, n in enumerate(f) if ("前" in n or "最後" in n) and "收盤" in n), None)
        jq = next((j for j, n in enumerate(f) if "參考價" in n and "試算" not in n), None)
        for r in rs:
            out.append([str(r[jc]).strip(), roc(str(r[jd])), "面額", num(r[jp]), num(r[jq])])
    except Exception as e:
        print("櫃買變更面額沒抓到：", type(e).__name__, e)
    keep = [x for x in out if re.fullmatch(r"[1-9]\d{3}", x[0]) and x[3] and x[4] and x[3] > 0 and x[4] > 0]
    keep = sorted({(x[0], x[1]): x for x in keep}.values(), key=lambda x: (x[0], x[1]))
    if not keep:
        print("變更面額一筆都沒有，不覆蓋舊檔"); return
    with open(PAR, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["代號", "日期", "類型", "前收", "參考價"])
        w.writerows(keep)
    print(f"變更面額：上市 {n1}、上櫃 {len(out) - n1}；普通股 {len(keep)} 筆 → {PAR}")
    for x in keep:
        print("  ", x, "比例", round(x[3] / x[4], 3))


if __name__ == "__main__":
    main()
    try:
        end = date.today()
        a = sys.argv[1] if len(sys.argv) > 1 else (end - timedelta(days=3 * 366 + 30)).strftime("%Y%m%d")
        par_change(a, end.strftime("%Y%m%d"), f"{a[:4]}/{a[4:6]}/{a[6:]}", end.strftime("%Y/%m/%d"))
    except SystemExit as e:
        print("變更面額沒抓到，用舊的：", e)
    except Exception as e:
        print("變更面額沒抓到，用舊的：", type(e).__name__, e)
