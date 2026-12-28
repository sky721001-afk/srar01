import sys,time,urllib.request,re,html,csv
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36','Accept-Language':'zh-TW,zh;q=0.9'}
N=r'([\d,]+(?:\.\d+)?)'
pat=re.compile(r'(20\d{6})\s+'+r'\s+'.join([N]*12))
f=lambda s:float(s.replace(',',''))
for c in sys.argv[1:]:
    t0=time.time()
    u=f'https://norway.twsthr.info/StockHolders.aspx?stock={c}'
    b=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read().decode('utf-8','replace')
    t=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'<script.*?</script>','',b,flags=re.S))))
    i=t.find('>400張 大股東 持有張數');j=t.find('小於 1張',i)
    W={}
    for r in pat.findall(t[i:j]):
        d=f'{r[0][:4]}/{r[0][4:6]}/{r[0][6:]}';tot=f(r[1])
        W[d]=dict(總人數=int(f(r[2])),大400人=int(f(r[6])),大400比=f(r[5]),大1000人=int(f(r[10])),大1000比=f(r[11]),大400張=int(f(r[4])),大1000張=round(tot*f(r[11])/100))
    off={row['日期']:row for row in csv.DictReader(open(f'data/tdcc/{c[:2]}.csv',encoding='utf-8-sig')) if row['代號']==c}
    ov=sorted(set(W)&set(off));bad={}
    for d in ov:
        for k in ['總人數','大400人','大400比','大1000人','大1000比','大400張']:
            if abs(float(off[d][k])-W[d][k])>(0.011 if '比' in k else 0.5):bad.setdefault(k,[]).append(d)
        e=abs(float(off[d]['大1000張'])-W[d]['大1000張'])/max(1,float(off[d]['大1000張']))
        if e>0.001:bad.setdefault('大1000張(估)',[]).append(d)
    print(c,'sec',round(time.time()-t0,1),'weeks',len(W),min(W),max(W),'official',len(off),'overlap',len(ov),'missing',sorted(set(off)-set(W))[:5])
    print(' mismatch',{k:(len(v),v[:4]) for k,v in bad.items()} or 'none')
    for d in ov[:1]:print(' e.g.',d,'site',W[d],'off',{k:off[d][k] for k in W[d]})
    time.sleep(5)
