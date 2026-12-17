// 細產業＋題材（全站共用）。資料 = data/theme_site.json，每天收盤後雲端自動更新：
//   細產業 = 富邦產業併成固定 150 個名稱，每檔一個；題材 = FinLab 公開概念股清單，一檔可以好幾個
//   fine：[熱度排名, 細產業, 大類, 創高, 漲停, 檔數, 均漲]；theme：[熱度排名, 題材, 創高, 漲停, 檔數, 均漲]；s[代號] = [名稱, 細產業, [題材...]]
// 用法：Cls.load().then(()=>{ Cls.ind(c) 細產業, Cls.heat(c) 熱度前 10 的名次, Cls.th(c) 題材（今天亮火的排前面）, Cls.pills(c,3) 小圓標 HTML })
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/theme_site.json';
  const C={S:null,F:{},T:{},HOT:{},date:'',src:'',basis:'',fineHeat:[],themeHeat:[],P:null};
  const st=document.createElement('style');
  st.textContent='.cpl{display:inline-block;font-size:11.5px;line-height:1;padding:3px 7px;border-radius:999px;border:1px solid #2c3540;color:#a9b4c2;background:#1a2028;margin:0 4px 0 0;white-space:nowrap;font-weight:400}'+
    '.cpl.hot{color:#ffb36b;border-color:#6b3a14;background:#2a1a0e;font-weight:600}.cpl.mo{color:#9aa6b4;border-style:dashed;border-color:#3a4552;background:none;cursor:pointer}.cpl.mo:hover{color:#e6ebf2;border-color:#6b7888}.cxr{display:none}.cxo>.cxr{display:inline}.cxo>.cpl.mo{display:none}'+
    '[data-cf],[data-cx]{cursor:pointer;-webkit-tap-highlight-color:rgba(232,185,49,.25)}.cpl[data-cf]{transition:border-color .12s,color .12s,background .12s}.cpl[data-cf]:hover{border-color:#6b7888;color:#f2f5f9;background:#232b35}.cind[data-cf]{border-bottom:1px dotted rgba(232,185,49,.45);padding:2px 0}.cpl.hot[data-cf]:hover{border-color:#b0611f;color:#ffc48a}.cind[data-cf]:hover{border-bottom-style:solid;border-bottom-color:#e8b931;color:#ffd75e}'+
    '.cpl.on{border-color:#e8b931;color:#ffd75e;background:#3a2e10}.cind.on{color:#ffd75e}'+
    '#clschip{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:60;display:none;align-items:center;gap:8px;background:#2a2410f2;border:1px solid #e8b931;color:#ffd75e;border-radius:999px;padding:7px 10px 7px 15px;font-size:13.5px;box-shadow:0 6px 20px #000b}'+
    '.cfire{margin-right:2px}'+
    '#clschip button{font:inherit;background:#e8b93133;border:0;color:#ffd75e;border-radius:50%;width:22px;height:22px;cursor:pointer;line-height:1}';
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
  C.thAll=c=>C.S&&C.S[c]?(C.S[c][2]||[]):[];
  // 題材和細產業同名（例如工業電腦）就不重複列小圓標，🔥 改亮在細產業上
  C.th=c=>{const i=C.ind(c);return C.thAll(c).filter(t=>t!==i).sort((x,y)=>(C.HOT[y]||0)-(C.HOT[x]||0));};
  C.pillsOf=function(a,max){if(!a||!a.length)return '';const sh=max?a.slice(0,max):a;
    const on=t=>C.flt&&C.flt.k==='題材'&&C.flt.v===t?' on':'';
    return sh.map(t=>C.HOT[t]?`<span class="cpl hot${on(t)}" data-cf="題材|${t}" title="${t}：今天 ${C.HOT[t]} 檔創 100 日新高・點一下只看${t}">🔥${t}</span>`:`<span class="cpl${on(t)}" data-cf="題材|${t}" title="點一下只看${t}">${t}</span>`).join('')+
      (max&&a.length>max?`<span class="cpl mo" data-cx="1" title="還有：${a.slice(max).join('、')}・點一下全部展開">+${a.length-max}</span><span class="cxr">${C.pillsOf(a.slice(max))}</span>`:'');};
  C.pills=(c,max)=>C.pillsOf(C.th(c),max);
  // 細產業文字（可點）＋熱度名次；名次的樣式由頁面自己的 i 標籤決定
  C.indHtml=(c,withHeat)=>{const t=C.ind(c);if(!t)return '';const h=withHeat===false?null:C.heat(c);const on=C.flt&&C.flt.k==='產業'&&C.flt.v===t?' on':'';
    const f=C.HOT[t]&&C.thAll(c).includes(t)?`<span class="cfire" title="${t} 題材今天 ${C.HOT[t]} 檔創 100 日新高">🔥</span>`:'';
    return `${f}<span class="cind${on}" data-cf="產業|${t}" title="點一下只看${t}">${t}</span>${h?`<i>${h}</i>`:''}`;};
  // ---- 點標籤篩選：點細產業或題材 → 只看那個，再點一次或按 ✕ 取消。頁面設 Cls.onFilter = 重畫函式，清單用 Cls.match(代號) 過濾 ----
  C.flt=null;C.onFilter=null;C.chip=true;
  // 點細產業：那個細產業＋同名題材的股票都算（點「矽晶圓」= 細產業矽晶圓和 FinLab 矽晶圓概念股）
  C.match=c=>!C.flt||(C.flt.k==='題材'?C.thAll(c).includes(C.flt.v):C.ind(c)===C.flt.v||C.thAll(c).includes(C.flt.v));
  function chip(){let el=document.getElementById('clschip');
    if(!el){el=document.createElement('div');el.id='clschip';document.body.appendChild(el);
      el.addEventListener('click',e=>{if(e.target.closest('button'))C.set(null);});}
    if(!C.flt||!C.chip){el.style.display='none';return;}
    el.innerHTML=`只看${C.flt.k}：<b>${C.flt.v}</b><button aria-label="取消篩選" title="取消篩選">✕</button>`;el.style.display='flex';}
  C.set=function(k,v){C.flt=!k||!v||(C.flt&&C.flt.k===k&&C.flt.v===v)?null:{k,v};chip();if(C.onFilter)C.onFilter(C.flt);};
  document.addEventListener('click',e=>{const x=e.target.closest&&e.target.closest('[data-cx]');
    if(x){e.stopPropagation();e.preventDefault();x.parentElement.classList.add('cxo');return;}
    const el=e.target.closest&&e.target.closest('[data-cf]');if(!el)return;
    e.stopPropagation();e.preventDefault();const i=el.dataset.cf.indexOf('|');C.set(el.dataset.cf.slice(0,i),el.dataset.cf.slice(i+1));},true);
  C.text=c=>C.ind(c)+' '+C.big(c)+' '+C.thAll(c).join(' ');   // 給搜尋用
  C.label=()=>C.src?`題材資料 FinLab ${C.src}，分類 ${C.date} 更新`:'';
  window.Cls=C;
})();
