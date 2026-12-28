// 細產業＋題材（全站共用）。資料 = data/theme_site.json，每天收盤後雲端自動更新：
//   細產業 = 富邦產業併成固定 150 個名稱，每檔一個；題材 = FinLab 公開概念股清單，一檔可以好幾個
//   fine：[熱度排名, 細產業, 大類, 創高, 漲停, 檔數, 均漲]；theme：[熱度排名, 題材, 創高, 漲停, 檔數, 均漲]；s[代號] = [名稱, 細產業, [題材...]]
// 用法：Cls.load().then(()=>{ Cls.ind(c) 細產業, Cls.heat(c) 熱度前 10 的名次, Cls.th(c) 題材（今天亮火的排前面）, Cls.pills(c,3) 小圓標 HTML })
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/theme_site.json';
  const C={N:{},S:null,F:{},T:{},HOT:{},date:'',src:'',basis:'',fineHeat:[],themeHeat:[],P:null};
  const st=document.createElement('style');
  st.textContent='.cpl{display:inline-block;font-size:11.5px;line-height:1;padding:3px 7px;border-radius:999px;border:1px solid #2c3540;color:#a9b4c2;background:#1a2028;margin:0 4px 0 0;white-space:nowrap;font-weight:400}'+
    '.cpl.hot{color:#ffb36b;border-color:#6b3a14;background:#2a1a0e;font-weight:600}.cpl.mo{color:#9aa6b4;border-style:dashed;border-color:#3a4552;background:none;cursor:pointer}.cpl.mo:hover{color:#e6ebf2;border-color:#6b7888}.cfit{display:inline-flex;flex-wrap:nowrap;align-items:center;vertical-align:middle;max-width:100%;overflow:hidden}.cfit .cx{display:none}.cfit>.cpl{flex-shrink:0}.cfit:not(.cxo)>.cpl[data-cf]:first-child{flex-shrink:1;min-width:2.2em;overflow:hidden;text-overflow:ellipsis}.cfit.cxo{flex-wrap:wrap;row-gap:4px;overflow:visible;white-space:normal}.cfit.cxo .cx{display:inline-block}.cfit.cxo{max-width:24em}td[data-rzw] .cfit.cxo{max-width:100%}.cfit.cxo>.cpl.mo{display:none}th.rzt{position:relative}th .rzh{position:absolute;top:0;right:0;width:9px;height:100%;cursor:col-resize;z-index:4;touch-action:none;background:linear-gradient(90deg,transparent 7px,#2c343e 7px,#2c343e 8px,transparent 8px) no-repeat 0 25%/100% 50%}th .rzh:hover,th .rzh.on{background:linear-gradient(90deg,transparent 5px,#e8b931 5px,#e8b931 8px,transparent 8px)}.rzreset{font:inherit;font-size:12.5px;color:#9aa6b4;background:none;border:1px solid #333b45;border-radius:999px;padding:3px 10px;cursor:pointer}.rzreset:hover{color:#ffd75e;border-color:#e8b931}.rzreset[hidden]{display:none}.cpl.cl{display:none}.cfit.cxo>.cpl.cl{display:inline-block}body.rzing,body.rzing *{cursor:col-resize!important;user-select:none}'+
    '[data-cf],[data-cx]{cursor:pointer;-webkit-tap-highlight-color:rgba(232,185,49,.25)}.cpl[data-cf]{transition:border-color .12s,color .12s,background .12s}.cpl[data-cf]:hover{border-color:#6b7888;color:#f2f5f9;background:#232b35}.cind[data-cf]{border-bottom:1px dotted rgba(232,185,49,.45);padding:2px 0}.cpl.hot[data-cf]:hover{border-color:#b0611f;color:#ffc48a}.cind[data-cf]:hover{border-bottom-style:solid;border-bottom-color:#e8b931;color:#ffd75e}'+
    '.cpl.on{border-color:#e8b931;color:#ffd75e;background:#3a2e10}.cind.on{color:#ffd75e}'+
    '#clschip{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:60;display:none;align-items:center;gap:8px;background:#2a2410f2;border:1px solid #e8b931;color:#ffd75e;border-radius:999px;padding:7px 10px 7px 15px;font-size:13.5px;box-shadow:0 6px 20px #000b}'+
    '.cself{display:inline-block;font-size:10.5px;line-height:1;padding:2px 5px;border-radius:999px;margin-left:5px;border:1px solid;background:none;font-weight:400;vertical-align:1px;white-space:nowrap}.cself.hi{color:#d4b25e;border-color:#5a4a24}.cself.lu{color:#cf8f78;border-color:#5a3429}.cpl.hot.dimf{color:#8f99a6;border-color:#343c46;background:#1a2028;font-weight:400}.cpl.hot.dimf[data-cf]:hover{color:#c9d1db;border-color:#55606d}.fz,.cfire.dimf{filter:grayscale(1);opacity:.55}'+
    '.cpl.wh{color:#b8a5d6;border-color:#463a62;background:#1d1a27}.cpl.wh[data-cf]:hover{color:#d3c4ee;border-color:#66578a;background:#252034}.cpl.wl{color:#93bfa2;border-color:#2e4f3c;background:#16211b}.cpl.wl[data-cf]:hover{color:#b2d8bf;border-color:#46705a;background:#1c2a22}.cpl.wh.on,.cpl.wl.on,.cpl.hot.on{border-color:#e8b931;color:#ffd75e;background:#3a2e10}'+
    '.cfire{margin-right:2px}.cpl.nw{color:#d9b866;border:1px dashed #5c4c22;background:none}.cpl.nw[data-cf]:hover{color:#f0d488;border-color:#8a7232;background:none}'+
    '#clschip button{font:inherit;background:#e8b93133;border:0;color:#ffd75e;border-radius:50%;width:22px;height:22px;cursor:pointer;line-height:1}';
  document.head.appendChild(st);
  C.load=function(){return C.P||(C.P=fetch(URL+'?t='+Date.now()).then(r=>r.ok?r.json():null).catch(()=>null).then(d=>{
    if(!d)return null;C.S=d.s||{};C.N=d.n||{};C.date=d.date||'';C.src=d.src||'';C.basis=d.basis||'';
    (d.fine||[]).forEach(f=>C.F[f[1]]=f);(d.theme||[]).forEach(t=>{C.T[t[1]]=t;if(t[2]>0)C.HOT[t[1]]=t[2];});
    C.fineHeat=(d.fine||[]).filter(f=>f[0]>0).sort((a,b)=>a[0]-b[0]);
    C.themeHeat=(d.theme||[]).filter(t=>t[0]>0).sort((a,b)=>a[0]-b[0]);
    return d;}));};
  C.ind=c=>C.S&&C.S[c]?C.S[c][1]:'';
  C.big=c=>{const f=C.F[C.ind(c)];return f?f[2]:'';};
  C.heat=c=>{const f=C.F[C.ind(c)];return f&&f[0]&&f[0]<=10?f[0]:null;};
  C.thAll=c=>C.S&&C.S[c]?(C.S[c][2]||[]):[];
  // 題材和細產業同名（例如工業電腦）就不重複列小圓標，🔥 改亮在細產業上
  C.th=c=>{const i=C.ind(c);return C.thAll(c).filter(t=>t!==i).sort((x,y)=>(C.HOT[y]||0)-(C.HOT[x]||0));};
  C.pillsOf=function(a,max,cc){const me=cc&&C.selfOn&&C.SELF?C.SELF[cc]||{}:null;if(!a||!a.length)return '';
    const on=t=>C.flt&&C.flt.k==='題材'&&C.flt.v===t?' on':'';
    const one=(t,k)=>{const x=k>=max&&max?' cx':'';if(t[0]==='\u2027'){t=t.slice(1);const q=(C.N_[t]||'');return `<span class="cpl nw${on(t)}${x}" data-cf="題材|${t}" title="新聞候選題材（還沒列入正式題材）${q}・點一下只看${t}">${t}</span>`;}return C.HOT[t]?(me&&!me.hi?`<span class="cpl hot dimf${on(t)}${x}" data-cf="題材|${t}" title="${t}：今天 ${C.HOT[t]} 檔創 100 日新高，這檔自己還沒創高（同族群還沒跟上）・點一下只看${t}"><span class="fz">🔥</span>${t}</span>`:`<span class="cpl hot${on(t)}${x}" data-cf="題材|${t}" title="${t}：今天 ${C.HOT[t]} 檔創 100 日新高${me?'，這檔自己也創高':''}・點一下只看${t}">🔥${t}</span>`):`<span class="cpl${on(t)}${x}" data-cf="題材|${t}" title="點一下只看${t}">${t}</span>`;};
    if(!max)return a.map((t,k)=>one(t,k)).join('');
    // 全部都畫出來，放不下的先藏起來；欄位拉寬時 C.fit() 依寬度多露幾個，+N 點一下全部展開
    return `<span class="cfit" data-max="${max}">${a.map((t,k)=>one(t,k)).join('')}${a.length>1?`<span class="cpl mo" data-cx="1" title="點一下全部展開"${a.length>max?'':' style="display:none"'}>+${Math.max(0,a.length-max)}</span><span class="cpl mo cl" data-cl="1" title="收起來">收起</span>`:''}</span>`;};
  // 新聞候選題材（theme_news.py）：虛線金字，跟 FinLab 題材分開，排在後面
  C.nw=c=>(C.N[c]||[]).map(a=>a[0]);C.N_={};
  C.pills=(c,max)=>{(C.N[c]||[]).forEach(a=>C.N_[a[0]]=`：近 30 天新聞 ${a[1]} 篇、${a[2]} 家，第 ${a[3]||1}/3 天過門檻（3 天自動升正式）`);return C.pillsOf(C.th(c).concat(C.nw(c).map(t=>'\u2027'+t)),max,c);};
  // 細產業文字（可點）＋熱度名次；名次的樣式由頁面自己的 i 標籤決定
  C.indHtml=(c,withHeat)=>{const t=C.ind(c);if(!t)return '';const h=withHeat===false?null:C.heat(c);const on=C.flt&&C.flt.k==='產業'&&C.flt.v===t?' on':'';
    const me=C.selfOn&&C.SELF?C.SELF[c]||{}:null;const f=C.HOT[t]&&C.thAll(c).includes(t)?(me&&!me.hi?`<span class="cfire dimf" title="${t} 題材今天 ${C.HOT[t]} 檔創 100 日新高，這檔自己還沒創高">🔥</span>`:`<span class="cfire" title="${t} 題材今天 ${C.HOT[t]} 檔創 100 日新高">🔥</span>`):'';
    return `${f}<span class="cind${on}" data-cf="產業|${t}" title="點一下只看${t}">${t}</span>${h?`<i>${h}</i>`:''}`;};
  // ---- 點標籤篩選：點細產業或題材 → 只看那個，再點一次或按 ✕ 取消。頁面設 Cls.onFilter = 重畫函式，清單用 Cls.match(代號) 過濾 ----
  C.flt=null;C.onFilter=null;C.chip=true;
  // 點細產業：那個細產業＋同名題材的股票都算（點「矽晶圓」= 細產業矽晶圓和 FinLab 矽晶圓概念股）
  C.match=c=>!C.flt||(C.flt.k==='題材'?C.thAll(c).includes(C.flt.v)||C.nw(c).includes(C.flt.v):C.ind(c)===C.flt.v||C.thAll(c).includes(C.flt.v)||C.nw(c).includes(C.flt.v));
  function chip(){let el=document.getElementById('clschip');
    if(!el){el=document.createElement('div');el.id='clschip';document.body.appendChild(el);
      el.addEventListener('click',e=>{if(e.target.closest('button'))C.set(null);});}
    if(!C.flt||!C.chip){el.style.display='none';return;}
    el.innerHTML=`只看${C.flt.k}：<b>${C.flt.v}</b><button aria-label="取消篩選" title="取消篩選">✕</button>`;el.style.display='flex';}
  C.set=function(k,v){C.flt=!k||!v||(C.flt&&C.flt.k===k&&C.flt.v===v)?null:{k,v};chip();if(C.onFilter)C.onFilter(C.flt);};
  document.addEventListener('click',e=>{const x=e.target.closest&&e.target.closest('[data-cx]');
    if(x){e.stopPropagation();e.preventDefault();x.parentElement.classList.add('cxo');return;}
    const xc=e.target.closest&&e.target.closest('[data-cl]');if(xc){e.stopPropagation();e.preventDefault();xc.parentElement.classList.remove('cxo');C.fit(xc.closest('td,th')||undefined);return;}
    const el=e.target.closest&&e.target.closest('[data-cf]');if(!el)return;
    e.stopPropagation();e.preventDefault();const i=el.dataset.cf.indexOf('|');C.set(el.dataset.cf.slice(0,i),el.dataset.cf.slice(i+1));},true);
  C.text=c=>C.ind(c)+' '+C.big(c)+' '+C.thAll(c).join(' ');   // 給搜尋用
  C.label=()=>C.src?`題材資料 FinLab ${C.src}，分類 ${C.date} 更新`:'';
  // ---- 題材小圓標依欄寬顯示：欄位拉寬就多露幾個，剩下的收在 +N ----
  C.fit=function(root){(root||document).querySelectorAll('.cfit:not(.cxo)').forEach(el=>{
    const td=el.closest('td,th');const ps=[...el.querySelectorAll('.cpl[data-cf]')],mo=el.querySelector('.cpl.mo');
    const wide=td&&td.dataset.rzw;let n;
    if(!wide)n=+el.dataset.max||ps.length;
    else{const cs=getComputedStyle(td),avail=td.clientWidth-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight);
      ps.forEach(p=>p.classList.remove('cx'));let used=0;n=0;
      for(let k=0;k<ps.length;k++){const w=ps[k].offsetWidth+4,rest=k<ps.length-1?34:0;if(used+w+rest>avail&&k>0)break;if(used+w>avail&&k===0){n=1;break;}used+=w;n++;}}
    ps.forEach((p,k)=>p.classList.toggle('cx',k>=n));
    if(mo){mo.style.display=n<ps.length?'':'none';mo.textContent='+'+(ps.length-n);mo.title='還有：'+ps.slice(n).map(p=>p.textContent).join('、')+'・點一下全部展開';}});};
  // ---- 欄寬拖拉（頁面設 Cls.rz = true 才開）：拖欄位名稱右邊的線改寬窄，記在這台電腦；雙擊那條線恢復 ----
  const RK='colw2:'+(location.pathname.split('/').pop()||'index');let RW={};try{RW=JSON.parse(localStorage.getItem(RK)||'{}');}catch(e){}
  const rst=document.createElement('style');document.head.appendChild(rst);let dragged=0;
  function rzApply(){if(!C.rz)return;let css='';
    document.querySelectorAll('table').forEach((tb,ti)=>{const ths=tb.querySelectorAll('thead th');if(!ths.length)return;
      if(!tb.dataset.rzid)tb.dataset.rzid='t'+ti;
      ths.forEach((th,k)=>{const key=th.dataset.k||th.textContent.trim();th.classList.add('rzt');
        if(!th.querySelector('.rzh')){const h=document.createElement('span');h.className="rzh";h.setAttribute("role","separator");h.setAttribute("aria-orientation","vertical");h.setAttribute("aria-label","拖拉改「"+(th.firstChild&&th.firstChild.textContent||key).trim()+"」欄寬");h.title='拖拉改欄寬・雙擊恢復';h.dataset.key=key;th.appendChild(h);}
        const w=RW[key];const sel=`table[data-rzid="${tb.dataset.rzid}"] tr>*:nth-child(${k+1})`;
        if(w){css+=`${sel}{width:${w}px;min-width:${w}px;max-width:${w}px;overflow:hidden;text-overflow:ellipsis}`;
          tb.querySelectorAll(`tbody tr>td:nth-child(${k+1})`).forEach(td=>td.dataset.rzw=w);}});});
    rst.textContent=css;const has=Object.keys(RW).length>0;document.querySelectorAll('[data-rzreset]').forEach(b=>b.hidden=!has);}
  let pend=0;const tick=()=>{if(pend)return;pend=requestAnimationFrame(()=>{pend=0;rzApply();C.fit();});};
  new MutationObserver(ms=>{if(ms.some(m=>[...m.addedNodes].some(n=>n.nodeType===1&&(n.matches&&(n.matches('table,thead,tbody,tr')||n.querySelector&&n.querySelector('.cfit,thead'))))))tick();}).observe(document.documentElement,{childList:true,subtree:true});
  addEventListener('resize',tick);
  document.addEventListener('pointerdown',e=>{const h=e.target.closest&&e.target.closest('.rzh');if(!h)return;e.preventDefault();e.stopPropagation();
    const th=h.parentElement,x0=e.clientX,w0=th.getBoundingClientRect().width,key=h.dataset.key;h.classList.add('on');document.body.classList.add('rzing');dragged=0;
    const mv=ev=>{dragged=1;RW[key]=Math.max(32,Math.round(w0+ev.clientX-x0));rzApply();C.fit();};
    const up=()=>{removeEventListener('pointermove',mv);removeEventListener('pointerup',up);removeEventListener('pointercancel',up);h.classList.remove('on');document.body.classList.remove('rzing');
      try{localStorage.setItem(RK,JSON.stringify(RW));}catch(e){}setTimeout(()=>dragged=0,0);};
    addEventListener('pointermove',mv);addEventListener('pointerup',up);addEventListener('pointercancel',up);try{h.setPointerCapture(e.pointerId);}catch(x){}},true);
  document.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('[data-rzreset]')){e.preventDefault();C.rzReset();return;}if(e.target.closest&&e.target.closest('.rzh')||dragged){e.stopPropagation();e.preventDefault();}},true);
  document.addEventListener('dblclick',e=>{const h=e.target.closest&&e.target.closest('.rzh');if(!h)return;e.stopPropagation();delete RW[h.dataset.key];
    try{localStorage.setItem(RK,JSON.stringify(RW));}catch(x){}document.querySelectorAll('td[data-rzw]').forEach(td=>delete td.dataset.rzw);rzApply();C.fit();},true);
  C.rzReset=()=>{RW={};try{localStorage.removeItem(RK);}catch(x){}document.querySelectorAll('td[data-rzw]').forEach(td=>delete td.dataset.rzw);rzApply();C.fit();};
  // 12/28 盤中熱度（共用，和飛龍策同一套）：頁面把即時報價整理成 [{c, hi 盤中創100日新高, lu 漲停, chg 漲跌%}] 丟進 C.live(A, '11:17')，
  // 細產業／題材熱度、🔥、產業旁黃色名次都照收盤版同一條規則重排：創高家數 → 漲停家數 → 平均漲幅；收盤版資料進來或頁面叫 C.liveClose() 就換回
  let L0=null;C.liveT='';
  C.live=function(A,t){
    if(!C.S||!A||!A.length)return;
    if(!L0)L0={F:C.F,T:C.T,HOT:C.HOT,fh:C.fineHeat,th:C.themeHeat};
    const gf={},gt={},add=(G,k,x)=>{const g=G[k]||(G[k]={hi:0,lim:0,n:0,s:0,m:0});g.n++;if(x.hi)g.hi++;if(x.lu)g.lim++;if(x.chg!=null){g.s+=x.chg;g.m++;}};
    A.forEach(x=>{const f=C.ind(x.c);if(f)add(gf,f,x);C.thAll(x.c).forEach(k=>add(gt,k,x));});
    const anyHi=A.some(x=>x.hi),key=anyHi?'hi':'lim';
    const rk=G=>{const e=Object.entries(G).map(([k,g])=>[k,g,g.m?g.s/g.m:-99]);
      const hot=e.filter(x=>x[1][key]>0).sort((a,b)=>(anyHi?b[1].hi-a[1].hi:0)||b[1].lim-a[1].lim||b[2]-a[2]);
      const r={};hot.forEach((x,i)=>r[x[0]]=i+1);return [e,r];};
    const [ef,rf]=rk(gf),[et,rt]=rk(gt),F={},T={},HOT={};
    ef.forEach(([k,g,a])=>F[k]=[rf[k]||0,k,(L0.F[k]||[])[2]||'',g.hi,g.lim,g.n,Math.round(a*100)/100]);
    et.forEach(([k,g,a])=>{T[k]=[rt[k]||0,k,g.hi,g.lim,g.n,Math.round(a*100)/100];if(g.hi>0)HOT[k]=g.hi;});
    C.F=F;C.T=T;C.HOT=HOT;C.liveT=t||'';
    C.fineHeat=Object.values(F).filter(f=>f[0]>0).sort((a,b)=>a[0]-b[0]);
    C.themeHeat=Object.values(T).filter(x=>x[0]>0).sort((a,b)=>a[0]-b[0]);
    document.dispatchEvent(new Event('cls-live'));
  };
  C.liveClose=function(){C.SELF=null;if(!L0)return;C.F=L0.F;C.T=L0.T;C.HOT=L0.HOT;C.fineHeat=L0.fh;C.themeHeat=L0.th;L0=null;C.liveT='';document.dispatchEvent(new Event('cls-live'));};
  // 漲停價：昨收 × 1.1 往下取到跳動單位（和飛龍策 limUp 一樣）
  C.limUp=pc=>{const x=pc*1.1,t=x<10?0.01:x<50?0.05:x<100?0.1:x<500?0.5:x<1000?1:5;return Math.floor(x/t+1e-6)*t;};
  // 12/28：和飛龍策完全同一份門檻（high_live_ref.json：每檔昨收、前100日最高收盤），排名才會一模一樣
  let RP=null;C.liveRef=null;
  C.loadRef=()=>RP||(RP=fetch('https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/high_live_ref.json?t='+Math.floor(Date.now()/600000),{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null).then(d=>{C.liveRef=d&&d.ref||null;return C.liveRef;}));
  // Qs = {代號: 即時報價 {p 現價, pc 漲跌%, v 量}}；照飛龍策 liveTick 同樣算 hi／lu／chg，再丟進 C.live
  C.liveQ=function(Qs,t){const R=C.liveRef;if(!R)return false;const A=[];
    for(const c in R){const a=R[c],q=Qs[c];if(!q||!(q.v>0))continue;const px=q.p;
      A.push({c,hi:a[6]!=null&&px>=a[6],lu:a[5]>0&&px>=C.limUp(a[5])-1e-9,chg:q.pc!=null?q.pc:(a[5]?(px/a[5]-1)*100:null)});}
    if(A.length<100)return false;const S={};A.forEach(x=>S[x.c]=x);C.SELF=S;C.live(A,t);return true;};
  // 12/28 預覽：每一檔自己今天的盤中狀態（和飛龍策同一份門檻）。自己創 100 日新高＝暗金「新高」，漲停＝暗橘「漲停」；族群 🔥 但自己還沒創高 → 🔥 變灰
  C.SELF=null;C.selfOn=/[?&]self\b/.test(location.search);   // 每檔標記先收起來（網址加 ?self 才看）
  // 12/28 上線（使用者設計，備份 cls_precap.js）：熱門族群膠囊照「為什麼熱」上色：創高家數 ≥ 漲停家數＝暗紫，漲停比創高多＝暗綠；點了（篩選中）才亮金色
  C.why=(k,t)=>{const g=k==='產業'?C.F[t]:C.T[t];if(!g)return {c:'',s:''};const hi=k==='產業'?g[3]:g[2],lu=k==='產業'?g[4]:g[3];
    return {c:lu>hi?' wl':hi>0?' wh':lu>0?' wl':'',s:[hi>0?`今天 ${hi} 檔創 100 日新高`:'',lu>0?`${lu} 檔漲停`:''].filter(Boolean).join('、')};};
  C.selfTag=(c,noHi)=>{const s=C.selfOn&&C.SELF&&C.SELF[c];if(!s)return '';if(s.lu)return `<span class="cself lu" title="盤中漲停${s.hi?'，也創 100 日新高':''}（${C.liveT}）">漲停</span>`;if(s.hi&&!noHi)return `<span class="cself hi" title="盤中自己創 100 日新高（${C.liveT}）">新高</span>`;return '';};
  // 12/28：沒有自己盤中迴圈的頁面（潛龍鏡、CB專區、處置、題材表…）叫 C.autoLive()：平日 9:00 後、收盤版資料還不是今天的時候，
  // 每 30 秒抓全市場即時報價（live/feed.js：RTD 優先、鉅亨備援），照飛龍策同一套重排熱度，頁面聽 'cls-live' 事件重畫
  C.autoLive=function(){
    if(C._al||typeof LiveFeed==='undefined')return;C._al=1;
    const tp=()=>{const p=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false,weekday:'short'}).formatToParts(new Date()).map(x=>[x.type,x.value]));
      return {d:p.year+p.month+p.day,m:(+p.hour%24)*60+ +p.minute,wd:p.weekday,t:String(+p.hour%24).padStart(2,'0')+':'+p.minute};};
    const day=s=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(s*1000)).replace(/-/g,'');
    let busy=false;
    async function tick(){
      if(busy)return;const t=tp();
      if(['Sat','Sun'].includes(t.wd)||t.m<9*60||String(C.date||'').replace(/\D/g,'')===t.d)return;   // 週末、開盤前、收盤版已經是今天 → 不動
      busy=true;
      try{
        const R=C.liveRef||await C.loadRef();if(!R)return;
        const codes=Object.keys(R),Qs={},bs=[];for(let i=0;i<codes.length;i+=200)bs.push(codes.slice(i,i+200));
        await Promise.all(bs.map(b=>LiveFeed.quotes(b).then(r=>{for(const d of r.data)if(d&&d.p!=null)Qs[d.c]=d;}).catch(()=>{})));
        let newest=0;for(const c in Qs)if(Qs[c].t>newest)newest=Qs[c].t;
        if(!newest||day(newest)!==t.d)return;   // 報價不是今天的（假日）
        C.liveQ(Qs,t.t);
      }catch(e){console.warn(e);}finally{busy=false;}
    }
    tick();setInterval(tick,30000);
  };
  window.Cls=C;
})();
