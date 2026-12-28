import sys,time,urllib.request,re,html
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36','Accept-Language':'zh-TW,zh;q=0.9'}
def cells(tr):return [re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',c))).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',tr,re.S)]
for c in sys.argv[1:]:
    u=f'https://norway.twsthr.info/StockHolders.aspx?stock={c}'
    b=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read().decode('utf-8','replace')
    trs=re.findall(r'<tr[^>]*>(.*?)</tr>',b,re.S)
    print(c,'rows',len(trs))
    hdr=[t for t in trs if '資料日期' in t or '股東' in t]
    for t in hdr[:6]:print(' H',cells(t)[:30])
    dr=[cells(t) for t in trs if re.search(r'\b20\d{6}\b',re.sub(r'<[^>]+>',' ',t))]
    print(' daterows',len(dr))
    for r in dr[:3]+dr[-3:]:print(' R',r[:30])
    time.sleep(5)
