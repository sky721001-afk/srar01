"""私募案資料（公開資訊觀測站「私募資料查詢」t116sb01，上市＋上櫃）。

1. 清單：每家每一案的董事會（或股東會）決議日、年度/期別、有沒有「股款繳納完成」申報。
2. 明細：每一個普通股私募期別抓「股款或價款繳納完成日起十五日內申報」那頁：
   繳款完成日、交付日、定價日、股數、單價、金額、當時實收資本額、應募人與關係（原文）。
寫 data/pp/pp_list.csv、data/pp/pp_detail.csv（可接續；已抓過的期別不重抓）。
python pp_fetch.py --minutes 300 [--push]
"""
import argparse, csv, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import requests, urllib3
urllib3.disable_warnings()

B = "https://mopsov.twse.com.tw/mops/web/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
D = "data/pp"
LIST = f"{D}/pp_list.csv"
DET = f"{D}/pp_detail.csv"
LCOLS = ["市場", "代號", "名稱", "種類", "stock_kind", "決議日", "決議類型", "年度", "期別", "繳款type", "tk"]
EXTRA = f"{D}/extra_codes.txt"   # 已下市（目前清單查不到）的代號，逐檔查
DCOLS = ["代號", "決議日", "年度", "期別", "狀態", "實收資本額", "繳款日", "交付日", "定價日", "股數", "單價", "金額", "應募人原文"]
local = threading.local()


def sess():
    if not hasattr(local, "s"):
        local.s = requests.Session()
    return local.s


def txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x).replace("&nbsp;", " ")).strip()


def post(data, tries=6):
    for k in range(tries):
        try:
            r = sess().post(B + "ajax_t116sb01", data=data, headers=dict(UA, Referer=B + "t116sb01"),
                            timeout=(15, 120), verify=False, allow_redirects=False)
            r.encoding = "utf-8"
            t = r.text
            if r.status_code == 200 and ("公開資訊觀測站" in t) and ("安全性" not in t[:3000]) and len(t) > 1500:
                return t
            if r.status_code == 200 and re.search(r"查無|無符合|不存在|請輸入", t) and "安全性" not in t:
                return t
            print(f"  第{k+1}次 HTTP {r.status_code} len={len(t)} {txt(t)[:80]}", flush=True)
        except Exception as e:
            print(f"  第{k+1}次 {type(e).__name__}", flush=True)
        time.sleep(20 * (k + 1))
    return None


def get_list(extra=True):
    rows = []
    jobs = [("sii", "上市", ""), ("otc", "上櫃", "")]
    if extra and os.path.exists(EXTRA):
        jobs += [("all", "下市", c.strip()) for c in open(EXTRA, encoding="utf-8") if c.strip()]
    for tk, mk, code in jobs:
        last = None
        t = post(dict(encodeURIComponent="1", step="1", firstin="1", off="1", queryName="co_id", inpuType="co_id",
                      TYPEK=tk, isnew="false", co_id=code), tries=3 if code else 6)
        if not t:
            if code:
                continue
            sys.exit(f"{mk} 清單抓不到")
        m = re.search(r"t116sb01_fm[\s\S]{0,400}?name='TYPEK' value='(\w+)'", t)
        ftk = m.group(1) if m else tk
        for tr in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t):
            tds = re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr)
            if not tds or "<th" in tr:
                continue
            if re.fullmatch(r"\d{4}[A-Z]?", txt(tds[0])):
                co, name, kind = txt(tds[0]), txt(tds[1]), txt(tds[2])
                last = (co, name, kind)
            elif last:
                co, name, kind = last
            else:
                continue
            m1 = re.search(r"report_type\.value='(1(?:_1)?)';[^\"]*?decide_date\.value='(\d+)';[^\"]*?stock_kind\.value='(\w+)'", tr)
            pays = re.findall(r"report_type\.value='(4(?:_1)?)';[^\"]*?decide_date\.value='(\d+)';[^\"]*?stock_kind\.value='(\w+)';[^\"]*?year\.value='(\d+)';[^\"]*?seq_no\.value='(\d+)'", tr)
            prs = re.findall(r"report_type\.value='(3(?:_1)?)';[^\"]*?decide_date\.value='(\d+)';[^\"]*?stock_kind\.value='(\w+)';[^\"]*?year\.value='(\d+)';[^\"]*?seq_no\.value='(\d+)'", tr)
            dd = m1.group(2) if m1 else (pays[0][1] if pays else (prs[0][1] if prs else ""))
            sk = m1.group(3) if m1 else (pays[0][2] if pays else (prs[0][2] if prs else ""))
            base = dict(tk=ftk, 市場=mk, 代號=co, 名稱=name, 種類=kind, stock_kind=sk, 決議日=dd, 決議類型=m1.group(1) if m1 else "")
            seen = set()
            for rt, d2, s2, y, q in pays:
                rows.append(dict(base, 決議日=d2 or dd, 年度=y, 期別=q, 繳款type=rt)); seen.add((y, q))
            for rt, d2, s2, y, q in prs:
                if (y, q) not in seen:
                    rows.append(dict(base, 決議日=d2 or dd, 年度=y, 期別=q, 繳款type=""))
            if not pays and not prs and (m1 or re.fullmatch(r"\d{4}[A-Z]?", txt(tds[0]))):
                rows.append(dict(base, 年度="", 期別="", 繳款type=""))
        if not code:
            print(f"{mk} 清單 {sum(1 for r in rows if r['市場'] == mk)} 列", flush=True)
        time.sleep(1.5 if code else 3)
    print(f"下市逐檔 {sum(1 for r in rows if r['市場'] == '下市')} 列", flush=True)
    # 同一列年度/期別欄可能沒按鈕：上一列決議接續的期別會出現在 odd/even 的下一列，已用正則從整列抓
    with open(LIST, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, LCOLS); w.writeheader(); w.writerows(rows)
    return rows


def roc(s):
    m = re.search(r"(\d{2,3})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", s or "")
    if not m:
        m = re.search(r"(\d{2,3})/(\d{1,2})/(\d{1,2})", s or "")
    return f"{int(m.group(1)) + 1911}/{int(m.group(2)):02d}/{int(m.group(3)):02d}" if m else ""


def num(p, t):
    m = re.search(p, t)
    return m.group(1).replace(",", "") if m else ""


def parse(t):
    s = txt(t)
    def after(label, n=40):
        i = s.find(label)
        return s[i + len(label): i + len(label) + n] if i >= 0 else ""
    out = dict(
        實收資本額=num(r"實收資本額 ([\d,]+)", s),
        繳款日=roc(after("股款或價款繳納完成日期")),
        交付日=roc(after("交付日期(註二)") or after("交付日期")),
        定價日=roc(after("定價日期")),
        股數=num(r"本次私募總股數\(如為公司債，則為張數\) ([\d,]+)", s),
        單價=num(r"私募單位價格 \(單位:新台幣元\) ([\d.,]+)", s),
        金額=num(r"本次私募總金額 \(單位：新台幣元\) ([\d,.]+)", s),
    )
    i = s.find("私募對象")
    j = s.find("本網頁各項資料")
    out["應募人原文"] = s[i: j if j > i else i + 6000][:6000] if i >= 0 else ""
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=300)
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--no-extra", action="store_true", help="不查已下市公司（每晚更新用）")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(D, exist_ok=True)
    rows = get_list(not a.no_extra)
    done = {}
    if os.path.exists(DET):
        with open(DET, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if r["狀態"] == "ok":
                    done[(r["代號"], r["決議日"], r["年度"], r["期別"])] = r
    todo, keys = [], set()
    for r in rows:
        if r["種類"] != "普通股" or not r["繳款type"]:
            continue
        k = (r["代號"], r["決議日"], r["年度"], r["期別"])
        if k in done or k in keys:
            continue
        keys.add(k); todo.append(r)
    print(f"普通股已繳款期別：已抓 {len(done)}，要抓 {len(todo)}", flush=True)
    res = dict(done)
    lock = threading.Lock()
    stop = [False]

    def work(r):
        if stop[0] or time.time() - t0 > a.minutes * 60:
            stop[0] = True
            return
        k = (r["代號"], r["決議日"], r["年度"], r["期別"])
        t = post(dict(firstin="true", TYPEK=r.get("tk") or ("sii" if r["市場"] == "上市" else "otc"), step="2", report_type=r["繳款type"],
                      co_id=r["代號"], decide_date=r["決議日"], stock_kind=r["stock_kind"], year=r["年度"], seq_no=r["期別"], ys=""))
        d = dict(代號=k[0], 決議日=k[1], 年度=k[2], 期別=k[3], 狀態="ok" if t else "fail")
        if t:
            d.update(parse(t))
        with lock:
            res[k] = d
            n = len(res) - len(done)
            if n % 50 == 0:
                print(f"  {n}/{len(todo)} {k} {d.get('繳款日')} {d.get('股數')} {round(time.time() - t0)}s", flush=True)
        time.sleep(1.0)

    def save():
        with lock:
            items = sorted(res.items())
        with open(DET, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, DCOLS); w.writeheader()
            for k, v in items:
                w.writerow({c: v.get(c, "") for c in DCOLS})

    def push():
        if not a.push:
            return
        sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True)
        sh('git config user.name bot; git config user.email bot@users.noreply.github.com')
        sh(f"git add {D}")
        if sh("git diff --cached --quiet").returncode == 0:
            return
        sh('git commit -qm "private placement cases (partial)"')
        for i in range(5):
            if sh("git pull -q --rebase -X theirs && git push -q").returncode == 0:
                print("  已先存回 GitHub", flush=True); return
            sh("git rebase --abort"); time.sleep(10)

    with ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(work, r) for r in todo]
        last = time.time()
        while not all(f.done() for f in futs):
            time.sleep(5)
            if time.time() - last > 600:
                save(); push(); last = time.time()
    save()
    left = sum(1 for r in todo if (r["代號"], r["決議日"], r["年度"], r["期別"]) not in res or res[(r["代號"], r["決議日"], r["年度"], r["期別"])]["狀態"] != "ok")
    print(f"完成：明細 {len(res)} 筆，剩 {left}", flush=True)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"left={left}\n")


if __name__ == "__main__":
    main()
