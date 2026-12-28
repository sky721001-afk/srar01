import sys,time,urllib.request,re,html
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36','Accept-Language':'zh-TW,zh;q=0.9'}
N=r'([\d,]+(?:\.\d+)?)'
pat=re.compile(r'(20\d{6})\s+'+r'\s+'.join([N]*12))
for c in sys.argv[1:]:
    u=f'https://norway.twsthr.info/StockHolders.aspx?stock={c}'
    b=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read().decode('utf-8','replace')
    t=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'<script.*?</script>','',b,flags=re.S))))
    m=pat.findall(t)
    print(c,'weeks',len(m),'newest',m[0][0] if m else '-','oldest',m[-1][0] if m else '-')
    for r in m[:2]+m[-2:]:print(' R',r)
    for x in re.findall(r'(?:全部|顯示|more|all|__VIEWSTATE|__doPostBack\([^)]*\))',b,re.I)[:0]:pass
    print(' ctl',sorted(set(re.findall(r'__doPostBack\(&#39;([^&]+)&#39;',b)))[:15], 'forms',len(re.findall(r'<form',b)),'viewstate','__VIEWSTATE' in b)
    print(' links',sorted(set(re.findall(r'href="([^"]*StockHolders[^"]*)"',b)))[:10])
    print(' btns',re.findall(r'<input[^>]*type="(?:submit|button)"[^>]*>',b)[:6])
    time.sleep(5)
