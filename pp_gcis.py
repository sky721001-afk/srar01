"""私募法人應募人的商工登記：統編、負責人（代表人）、董監事名單 → data/pp/gcis_subs.csv（可接續）。
只查 data/pp/corp_subs.txt 裡的公司名稱。資料是「現在」的登記，不是當年。"""
import csv, json, os, re, sys, time
import requests
KW = "https://data.gcis.nat.gov.tw/od/data/api/6BBA2268-1367-4B42-9CCA-BC17499EBE8C"
BASIC = "https://data.gcis.nat.gov.tw/od/data/api/5F64D864-61CB-4D0D-8AD9-492047CC1EA6"
DIR = "https://data.gcis.nat.gov.tw/od/data/api/4E5F7653-1B91-4DDC-99D5-468530FAE396"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
IN, OUT = "data/pp/corp_subs.txt", "data/pp/gcis_subs.csv"
COLS = ["名稱", "統編", "登記名稱", "狀態", "負責人", "董監"]
_last = [0.0]
DBG = [3]


def q(url, filt):
    w = 0.4 - (time.time() - _last[0])
    if w > 0: time.sleep(w)
    for k in range(3):
        _last[0] = time.time()
        try:
            r = requests.get(url, params={"$format": "json", "$filter": filt, "$skip": 0, "$top": 50}, headers=UA, timeout=30)
            if DBG[0] > 0:
                DBG[0] -= 1; print("  DBG", r.status_code, filt, r.text[:400], flush=True)
            if r.status_code == 200:
                t = r.text.strip(); return json.loads(t) if t else []
            if r.status_code in (429, 503): time.sleep(30)
        except Exception as e:
            print("  失敗", type(e).__name__, filt, flush=True); time.sleep(5)
    return None


def norm(n):
    n = n.replace("（股）", "股份有限公司").replace("(股)", "股份有限公司").replace("股份有限公司公司", "股份有限公司")
    return n


def main():
    names = [x.strip() for x in open(IN, encoding="utf-8") if x.strip()]
    done = {}
    if os.path.exists(OUT):
        done = {r["名稱"]: r for r in csv.DictReader(open(OUT, encoding="utf-8")) if r["狀態"] in ("ok", "many")}
    t0 = time.time()
    for i, n in enumerate(names):
        if n in done: continue
        if time.time() - t0 > float(sys.argv[1] if len(sys.argv) > 1 else 300) * 60: break
        full = norm(n); core = re.sub(r"(股份有限公司|有限公司)$", "", full)
        res = dict(名稱=n, 統編="", 登記名稱="", 狀態="none", 負責人="", 董監="")
        d = q(KW, f"Company_Name like {core} and Company_Status eq 01")
        if d == [] and ("台" in core or "臺" in core):
            alt = core.replace("台", "臺") if "台" in core else core.replace("臺", "台")
            d = q(KW, f"Company_Name like {alt} and Company_Status eq 01"); full = full.replace(core, alt)
        if d is None:
            res["狀態"] = "err"
        elif d:
            rows = [x for x in d if isinstance(x, dict)]
            pick = next((x for x in rows if x.get("Company_Name") == full), None) or (rows[0] if len(rows) == 1 else None)
            if not pick:
                res["狀態"] = "many"
            else:
                ban = pick.get("Business_Accounting_NO", "")
                res.update(統編=ban, 登記名稱=pick.get("Company_Name", ""), 狀態="ok", 負責人=pick.get("Responsible_Name", "") or "")
                if ban:
                    if not res["負責人"]:
                        b = q(BASIC, f"Business_Accounting_NO eq {ban}")
                        if b and isinstance(b[0], dict): res["負責人"] = b[0].get("Responsible_Name", "")
                    dd = q(DIR, f"Business_Accounting_NO eq {ban}")
                    if dd:
                        ppl = []
                        for x in dd:
                            if isinstance(x, dict):
                                ppl.append(f"{x.get('Person_Position_Name','')}:{x.get('Person_Name','')}:{x.get('Juristic_Person_Name','')}")
                        res["董監"] = "|".join(ppl)
        done[n] = res
        if i % 50 == 0: print(i, n, res["狀態"], res["負責人"], flush=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(done.values())
    print("完成", len(done), "/", len(names), {s: sum(1 for r in done.values() if r["狀態"] == s) for s in ("ok", "none", "many", "err")})


if __name__ == "__main__":
    main()
