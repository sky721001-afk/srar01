import json, requests
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
B="https://www.tpex.org.tw/www/zh-tw/"
def j(action, **p):
    p["response"]="json"; r = S.post(B+action, data=p, timeout=60)
    try: d=r.json()
    except Exception: d={"raw":r.text[:300]}
    print("==", action, p, json.dumps(d, ensure_ascii=False)[:700]); return d
def csv(u, n=4000):
    if u.startswith("/"): u="https://www.tpex.org.tw"+u
    r=S.get(u,timeout=60); t=None
    for enc in ("utf-8-sig","cp950"):
        try: t=r.content.decode(enc); break
        except Exception: pass
    print("-- FILE", u, r.status_code, len(r.content)); print((t if t else repr(r.content[:300]))[:n]); print()
for ds in ["2026/12/01","2010/01/01","2009/12/01","2015/06/01"]:
    d=j("bond/cbDaily", date=ds, fileCode="cbdrs001")
    rows=d.get("tables",[{}])[0].get("data",[])
    if rows: csv(rows[0][1]); break
# 2007 rsta0113 sample + 2026 sample tail
csv("/storage/bond_zone/tradeinfo/cb/2007/200701/RSta0113.20070102-C.csv", 1500)
csv("/storage/bond_zone/tradeinfo/cb/2026/202612/RSta0113.20261224-C.csv", 1500)
d=j("bond/convDelist"); t=d["tables"][0]; print("delist n", len(t["data"]), t["data"][-3:])
