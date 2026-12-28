import sys,time,urllib.request,re,html
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36','Accept-Language':'zh-TW,zh;q=0.9'}
N=r'([\d,]+(?:\.\d+)?)'
pat=re.compile(r'(20\d{6})\s+'+r'\s+'.join([N]*12))
for c in sys.argv[1:]:
    u=f'https://norway.twsthr.info/StockHolders.aspx?stock={c}'
    b=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read().decode('utf-8','replace')
    t=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'<script.*?</script>','',b,flags=re.S))))
    i=t.find('>400張 大股東 持有張數');j=t.find('小於 1張',i)
    m=pat.findall(t[i:j])
    print(c,'detail weeks',len(m),'newest',m[0][0],'oldest',m[-1][0])
    for s in re.findall(r'<script.*?</script>',b,flags=re.S):
        nm=re.search(r'var (\w+);',s)
        if not nm:continue
        cats=re.search(r'categories:\s*\[([^\]]*)\]',s)
        cl=cats.group(1).split(',') if cats else []
        ser=re.findall(r"name:\s*'([^']*)'[^\[]*?data:\s*\[([^\]]*)\]",s,re.S)
        print(' S',nm.group(1),'cats',len(cl),cl[:1],cl[-1:],[(n,len(d.split(',')),d.split(',')[-1].strip()) for n,d in ser][:6])
    time.sleep(5)
