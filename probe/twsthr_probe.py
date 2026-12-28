import sys,time,urllib.request,os
os.makedirs('out',exist_ok=True)
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36','Accept-Language':'zh-TW,zh;q=0.9'}
for c in sys.argv[1:]:
    u=f'https://norway.twsthr.info/StockHolders.aspx?stock={c}'
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60)
        b=r.read();open(f'out/{c}.html','wb').write(b)
        print(c,'status',r.status,'bytes',len(b))
    except Exception as e: print(c,'error',type(e).__name__,str(e)[:120])
    time.sleep(5)
