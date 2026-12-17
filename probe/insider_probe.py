"""內部人逐人資料試抓（只印不存）：看頁面每一列的內容、舊月份抓不抓得到、POST/GET 被擋頻率與速度。"""
import random, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests, urllib3
urllib3.disable_warnings()

BASE = "https://mopsov.twse.com.tw/mops/web/ajax_query6_1"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
S = requests.Session()


def fetch(co, ym, method="POST"):
    y, m = ym[:-2], ym[-2:]
    form = dict(encodeURIComponent="1", step="1", firstin="1", off="1", queryName="co_id", inpuType="co_id",
                TYPEK="all", isnew="false", co_id=co, year=y, month=m)
    t = time.time()
    try:
        if method == "POST":
            r = S.post(BASE, data=form, timeout=(15, 45), verify=False, allow_redirects=False,
                       headers={"User-Agent": UA, "Referer": "https://mopsov.twse.com.tw/mops/web/query6_1"})
        else:
            r = S.get(BASE, params=dict(form, keyword4="", code1="", TYPEK2="", checkbtn=""), timeout=(15, 45),
                      verify=False, allow_redirects=False, headers={"User-Agent": UA})
        txt = r.text
        st = "ok" if "資料年月" in txt else ("blocked" if (r.status_code in (301, 302, 307, 403, 429, 503) or "SECURITY" in txt or "安全性" in txt) else f"other{r.status_code}")
        return st, txt, time.time() - t, r.status_code, len(txt)
    except Exception as e:
        return "err:" + type(e).__name__, "", time.time() - t, 0, 0


def txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


def nums(x):
    x = re.sub(r"身份別備註：[\s\S]*$", "", x)
    out = []
    for p in re.split(r"<br\s*/?>", x, flags=re.I):
        t = txt(p).replace(",", "")
        if t == "":
            continue
        try:
            out.append(float(t))
        except ValueError:
            out.append(t)
    return out


def rows_of(html):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S | re.I):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)
        if len(tds) != 7:
            continue
        out.append([txt(tds[0]), txt(tds[1]), txt(tds[2]), nums(tds[3]), nums(tds[4]), nums(tds[5]), nums(tds[6])])
    return out


def show(co, ym):
    st, html, dt, code, n = fetch(co, ym)
    head = re.search(r"本資料由\s*[（(]([^)）]+)[)）]\s*([^\s<]+)", html)
    print(f"\n===== {co} {ym}: {st} HTTP{code} {n}B {dt:.1f}s {head.groups() if head else ''}", flush=True)
    rs = rows_of(html)
    for i, r in enumerate(rs):
        ch = any(isinstance(v, float) and v for v in r[4] + r[5])
        print(f"{i:3d}{'*' if ch else ' '} {r[0]} | {r[1]} | {r[2]} | 上月{r[3]} | 增{r[4]} | 減{r[5]} | 月底{r[6]}", flush=True)
    if not rs:
        print(txt(html)[:400])
    m = re.search(r"<tr[^>]*>\s*<t[hd][^>]*>[\s\S]{0,3000}?</tr>", html)
    if m and co == "2540":
        print("首列原始：", re.sub(r"\s+", " ", m.group(0))[:1500])
    return rs


def speed(method, codes, ym, workers, delay):
    t0 = time.time(); res = {"ok": 0, "blocked": 0, "other": 0}; nrows = []; nch = []; firstblock = None

    def one(c):
        time.sleep(random.uniform(*delay))
        return c, fetch(c, ym, method)

    done = 0
    with ThreadPoolExecutor(workers) as ex:
        for c, (st, html, dt, code, n) in ex.map(one, codes):
            done += 1
            k = st if st in res else "other"
            res[k] += 1
            if st == "blocked" and firstblock is None:
                firstblock = done
                print(f"   第一次被擋：第 {done} 檔 {c}，HTTP{code} {n}B 內容：{txt(html)[:120]}", flush=True)
            if st == "ok":
                rs = rows_of(html)
                nrows.append(len(rs))
                nch.append(sum(1 for r in rs if any(isinstance(v, float) and v for v in r[4] + r[5])))
    el = time.time() - t0
    print(f"[{method} workers={workers} delay={delay}] {len(codes)} 檔 {el:.0f}s ({el/len(codes):.2f}s/檔) {res} "
          f"平均列數 {sum(nrows)/max(1,len(nrows)):.1f}、有異動列 {sum(nch)/max(1,len(nch)):.1f}", flush=True)
    return res


def main():
    import pandas as pd
    df = pd.read_csv("data/price_2026.csv", usecols=["代號"], dtype=str, encoding="utf-8-sig")
    codes = sorted({c for c in df["代號"].dropna() if re.fullmatch(r"[1-9]\d{3}", c)})
    random.seed(7)
    for co, ym in [("2540", "11312"), ("3617", "11511"), ("6488", "11403"), ("2540", "10501"), ("2330", "10601"), ("1101", "10512")]:
        show(co, ym)
        time.sleep(2)
    print("\n===== 速度測試（11510）", flush=True)
    pick = random.sample(codes, 400)
    plan = [("POST", pick[0:80], 1, (0.8, 1.2)), ("GET", pick[80:160], 1, (0.8, 1.2)),
            ("POST", pick[160:280], 3, (0.3, 0.8)), ("POST", pick[280:400], 2, (1.0, 1.5))]
    for m, cs, w, d in plan:
        r = speed(m, cs, "11510", w, d)
        if r["blocked"]:
            print("   被擋，休息 120 秒", flush=True); time.sleep(120)
        else:
            time.sleep(20)


if __name__ == "__main__":
    main()
