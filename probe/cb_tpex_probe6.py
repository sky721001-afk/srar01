import json, requests
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
B="https://www.tpex.org.tw/www/zh-tw/"
def j(action, method="post", **p):
    p["response"]="json"
    r = (S.post(B+action, data=p, timeout=60) if method=="post" else S.get(B+action, params=p, timeout=60))
    try: d=r.json()
    except Exception: d={"raw":r.text[:300]}
    s=json.dumps(d, ensure_ascii=False); print("==", action, method, p, r.status_code, s[:900]); return d
def csv(u, n=2500):
    if u.startswith("/"): u="https://www.tpex.org.tw"+u
    r=S.get(u,timeout=60); t=None
    for enc in ("utf-8-sig","cp950"):
        try: t=r.content.decode(enc); break
        except Exception: pass
    print("-- CSV", u, r.status_code, len(r.content)); print((t or r.content[:300])[:n]); print()
got=None
for ds in ["2016/03/01","2016/03/02","20160302","105/03/02","2016-03-02","201603"]:
    for m in ["post","get"]:
        d=j("bond/cbDaily", m, date=ds, fileCode="rsta0113")
        if d.get("tables"): got=d; break
    if got: break
if got:
    for row in got["tables"][0]["data"][:1]:
        csv(row[1])
    for fc in ["cbdrs001","rsrdp010","rsta0211"]:
        d=j("bond/cbDaily","post" , date=ds, fileCode=fc)
        if d.get("tables"): csv(d["tables"][0]["data"][0][1])
    for ds2 in ["2005/01/03","2008/01/02","2026/12/24"]:
        d=j("bond/cbDaily","post", date=ds2, fileCode="rsta0113")
        if d.get("tables"): csv(d["tables"][0]["data"][-1][1], 800)
d=j("bond/convDelist"); 
try: print("delist total", d["tables"][0].get("totalCount"), d["tables"][0]["data"][-3:])
except Exception as e: print(e)
