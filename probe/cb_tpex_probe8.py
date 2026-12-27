import json, requests, re
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
B="https://www.tpex.org.tw/www/zh-tw/"
for ds in ["2010/01/01","2012/06/01","2015/06/01","2016/12/01","2017/01/01","2017/02/01"]:
    d=S.post(B+"bond/cbDaily", data={"date":ds,"fileCode":"cbdrs001","response":"json"}, timeout=60).json()
    rows=d.get("tables",[{}])[0].get("data",[])
    print(ds, len(rows), rows[:2])
for u in ["http://hist.tpex.org.tw/Hist/BOND_TRADING_INFO/BONDS_INFO/DAILY/rsta0113.HTML",
          "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/2012/201206/RSdrs001.20120601-C.csv",
          "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/2012/201206/CBdrs001.20120601-C.xls",
          "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/2016/201612/RSdrs001.20161201-C.csv"]:
    try:
        r=S.get(u,timeout=40); print("==",u,r.status_code,len(r.content)); print(r.content[:300])
    except Exception as e: print("ERR",u,e)
# 其他可能有歷史轉換價的：債券發行資料
for a,p in [("bond/convSearch",{"searchNo":""}),("api/tpexList",{"name":"bondIssuer"})]:
    try:
        r=S.post(B+a,data=dict(p,response="json"),timeout=60); print("==",a,r.status_code,r.text[:800])
    except Exception as e: print("ERR",a,e)
