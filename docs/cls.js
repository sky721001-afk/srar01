// 細產業＋題材（全站共用）。資料 = data/theme_site.json，每天收盤後雲端自動更新：
//   細產業 = 富邦產業併成固定 150 個名稱，每檔一個；題材 = FinLab 公開概念股清單，一檔可以好幾個
//   fine：[熱度排名, 細產業, 大類, 創高, 漲停, 檔數, 均漲]；theme：[熱度排名, 題材, 創高, 漲停, 檔數, 均漲]；s[代號] = [名稱, 細產業, [題材...]]
// 用法：Cls.load().then(()=>{ Cls.ind(c) 細產業, Cls.heat(c) 熱度前 10 的名次, Cls.th(c) 題材（今天亮火的排前面）, Cls.pills(c,3) 小圓標 HTML })
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/theme_site.json';
  const C={S:null,F:{},T:{},HOT:{},date:'',src:'',basis:'',fineHeat:[],themeHeat:[],P:null};
  const st=document.createElement('style');
  st.textContent='.cpl{display:inline-block;font-size:11.5px;line-height:1;padding:3px 7px;border-radius:999px;border:1px solid #2c3540;color:#a9b4c2;background:#1a2028;margin:0 4px 0 0;white-space:nowrap;font-weight:400}'+
    '.cpl.hot{color:#ffb36b;border-color:#6b3a14;background:#2a1a0e;font-weight:600}.cpl.mo{color:#6c7684;border-color:transparent;background:none;padding-left:1px}';
  document.head.appendChild(st);
  C.load=function(){return C.P||(C.P=fetch(URL+'?t='+Date.now()).then(r=>r.ok?r.json():null).catch(()=>null).then(d=>{
    if(!d)return null;C.S=d.s||{};C.date=d.date||'';C.src=d.src||'';C.basis=d.basis||'';
    (d.fine||[]).forEach(f=>C.F[f[1]]=f);(d.theme||[]).forEach(t=>{C.T[t[1]]=t;if(t[2]>0)C.HOT[t[1]]=t[2];});
    C.fineHeat=(d.fine||[]).filter(f=>f[0]>0).sort((a,b)=>a[0]-b[0]);
    C.themeHeat=(d.theme||[]).filter(t=>t[0]>0).sort((a,b)=>a[0]-b[0]);
    return d;}));};
  C.ind=c=>C.S&&C.S[c]?C.S[c][1]:'';
  C.big=c=>{const f=C.F[C.ind(c)];return f?f[2]:'';};
  C.heat=c=>{const f=C.F[C.ind(c)];return f&&f[0]&&f[0]<=10?f[0]:null;};
  C.th=c=>{const a=C.S&&C.S[c]?(C.S[c][2]||[]).slice():[];return a.sort((x,y)=>(C.HOT[y]||0)-(C.HOT[x]||0));};
  C.pillsOf=function(a,max){if(!a||!a.length)return '';const sh=max?a.slice(0,max):a;
    return sh.map(t=>C.HOT[t]?`<span class="cpl hot" title="${t}：今天 ${C.HOT[t]} 檔創 100 日新高">🔥${t}</span>`:`<span class="cpl">${t}</span>`).join('')+
      (max&&a.length>max?`<span class="cpl mo" title="${a.slice(max).join('、')}">+${a.length-max}</span>`:'');};
  C.pills=(c,max)=>C.pillsOf(C.th(c),max);
  C.text=c=>C.ind(c)+' '+C.big(c)+' '+C.th(c).join(' ');   // 給搜尋用
  C.label=()=>C.src?`題材資料 FinLab ${C.src}，分類 ${C.date} 更新`:'';
  window.Cls=C;
})();
