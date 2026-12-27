import requests, xlrd
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
for u in ["https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/2009/200912/CBdrs001.20091201-C.xls",
          "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/2012/201206/CBdrs001.20120601-C.xls",
          "https://www.tpex.org.tw/storage/bond_zone/tradeinfo/cb/2016/201612/CBdrs001.20161201-C.xls"]:
    r=S.get(u,timeout=60); print("==",u,r.status_code,len(r.content))
    if r.content[:4]!=b'\xd0\xcf\x11\xe0': print(r.content[:100]); continue
    b=xlrd.open_workbook(file_contents=r.content); sh=b.sheet_by_index(0)
    print(sh.nrows, sh.ncols)
    for i in range(min(9,sh.nrows)): print([str(x)[:14] for x in sh.row_values(i)])
