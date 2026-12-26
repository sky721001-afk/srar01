import json, requests
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
B="https://www.tpex.org.tw/www/zh-tw/"
def j(action, **p):
    p["response"]="json"
    r = S.post(B+action, data=p, timeout=60)
    print("==", action, p, r.status_code, len(r.content)); 
    try: d=r.json()
    except Exception: print(r.text[:500]); return None
    s=json.dumps(d, ensure_ascii=False); print(s[:1500]); return d
def csv(u, n=1500):
    if u.startswith("/"): u="https://www.tpex.org.tw"+u
    r=S.get(u,timeout=60); t=None
    for enc in ("utf-8-sig","cp950","big5"):
        try: t=r.content.decode(enc); break
        except Exception: pass
    print("-- CSV", u, r.status_code, len(r.content)); print((t or "")[:n]); print()
for ym in ["2008/01","2016/03","2026/12"]:
    for fc in ["rsta0113","cbdrs001"]:
        d=j("bond/cbDaily", date=ym, fileCode=fc)
        try:
            rows=d["tables"][0]["data"]; csv(rows[0][1]); 
        except Exception as e: print("no rows", e)
j("bond/convDelist")
j("bond/putProvision", startDate="2013/11/01", endDate="2014/02/01")
