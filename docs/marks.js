/* 處置／快處置標記：全部網頁共用（創新高清單、CB專區、籌碼K）。
   資料：data/disp_marks.json（disposal.py 每天收盤後產生，來源證交所、櫃買中心官方公告）。
   用法：
     <script src="marks.js"></script>
     DispMarks.load().then(()=>重畫);      // 讀一次就好
     DispMarks.html('3529')                  // 股名下面那顆標籤的 HTML，沒有就是 ''
     DispMarks.tag('3529')                   // 處置欄的細框標籤 HTML
     DispMarks.short('3529')                 // 給欄位用的短字：「12/21出關」「12/18起」「快處置 連2」
     DispMarks.get('3529')                   // {kind:'disp'|'warn', ...原始欄位}
*/
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/disp_marks.json';
  let M=null,P=null;
  const css=`
.mk{display:inline-flex;align-items:center;gap:5px;margin-top:3px;padding:1px 7px 1px 6px;border-radius:4px;font-size:10.5px;line-height:16px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums;letter-spacing:.2px;vertical-align:middle;max-width:none!important;overflow:visible!important}
.mk b{font-weight:800}
.mk em{font-style:normal;font-weight:500;opacity:.78}
.mk .dot{width:5px;height:5px;border-radius:50%;background:currentColor;flex:none}
.mk.dp{background:rgba(240,68,58,.14);color:#ff8f86;box-shadow:inset 0 0 0 1px rgba(240,68,58,.35)}
.mk.dp.last{background:rgba(240,68,58,.08);color:#f2b0aa;box-shadow:inset 0 0 0 1px rgba(240,68,58,.22)}
.mk.nx{background:linear-gradient(180deg,#ff5d52,#d9342a);color:#fff;box-shadow:0 0 8px -2px rgba(240,68,58,.75);border-radius:4px}
.mk.nx em{opacity:.9}
.mk.wn{background:rgba(243,195,91,.10);color:#f3c35b;box-shadow:inset 0 0 0 1px rgba(243,195,91,.38)}
.mkw{display:block;line-height:1}
.dpt{display:inline-flex;align-items:center;border:1px solid;border-radius:4px;background:transparent;font-size:10.5px;line-height:15px;font-weight:700;white-space:nowrap;letter-spacing:.02em;font-variant-numeric:tabular-nums;vertical-align:1px}
.dpt+.dpt{margin-left:5px}
.dpt>i{font-style:normal;padding:0 5px}
.dpt>i.k{font-weight:800}
.dpt>i.s{font-weight:600;padding-left:0}
.dpt.dp{border-color:rgba(240,68,58,.6);color:#ff8f86}
.dpt.dp>i.s{color:#e9a29b}
.dpt.dp.last{border-color:rgba(240,68,58,.35);color:#e9a29b}
.dpt.dp.last>i.s{color:#b9a3a0}
.dpt.nx{border-color:#ff6a5f;color:#fff;background:linear-gradient(180deg,#ff5d52,#d9342a);box-shadow:0 0 8px -2px rgba(240,68,58,.75)}
.dpt.nx>i.s{color:#ffe1de}
.dpt.wn{border-color:rgba(243,195,91,.55);color:#f3c35b}
.dpt.wn>i.s{color:#d9c08a}
.dpt.lvs,.dpt.lvn{color:#fff;border-color:transparent;font-size:11px;line-height:16px}
.dpt.lvn{color:#e6b48a;border-color:#7a4420}
.dpt.lvs{background:linear-gradient(180deg,#ff5d52,#d9342a);box-shadow:0 0 8px -2px rgba(240,68,58,.75)}
.dpt.lvn{background:linear-gradient(180deg,#5c3215,#46260f);box-shadow:none}
.dpt.lvs>i.s,.dpt.lvn>i.s{color:#ffe6e2;font-weight:600}
.dpt.lvn>i.s{color:#c79a76}
.mk.lvs,.mk.lvn{color:#fff}
.mk.lvn{color:#e6b48a}
.mk.lvs{background:linear-gradient(180deg,#ff5d52,#d9342a);box-shadow:0 0 8px -2px rgba(240,68,58,.75)}
.mk.lvn{background:linear-gradient(180deg,#5c3215,#46260f);color:#e6b48a;box-shadow:inset 0 0 0 1px #7a4420}
.mk.lvs em,.mk.lvn em{opacity:.92}`;
  const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  const md=s=>s?s.slice(5):'';
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  function get(c){
    if(!M||!c)return null;c=String(c).toUpperCase();
    if(M.disp[c])return Object.assign({kind:'disp'},M.disp[c]);
    if(M.warn[c])return Object.assign({kind:'warn'},M.warn[c]);
    return null;
  }
  function title(m){
    if(m.kind==='warn')return `證交所／櫃買公布：注意累計次數可能達處置標準，下一個交易日再被列注意就會公告處置。\n公告原文：${m.txt||''}`;
    return `處置期間 ${m.s} ~ ${m.e}，共 ${m.days} 個交易日`+(m.min?`，約每 ${m.min} 分鐘撮合一次`:'')+
      (m.nth?`，第 ${m.nth} 次處置`:'')+`\n${md(m.out)} 出關（恢復正常交易）`+`\n資料：證交所／櫃買中心公告，${M.ref} 為準`;
  }
  function html(c){
    const L=liveOf(c);
    if(L)return `<span class="mkw" data-dmh="${esc(L.c)}"><span class="mk ${L.st==='sure'?'lvs':'lvn'}" title="${esc(ltitle(L))}"><b>${lab(L)}</b><em>· 盤中 ${esc(L.k)}</em></span></span>`;
    const m=get(c);if(!m)return '';
    const mins=m.min?` ${m.min}分盤`:'';
    let cls,body;
    if(m.kind==='warn'){cls='wn';body=`<span class="dot"></span><b>注意</b>再1次處置${m.st?`<em>· ${esc(m.st)}</em>`:''}`;}
    else if(m.st==='將處置'){cls='nx';body=`<b>${md(m.s)}起處置</b>${mins}<em>· ${md(m.out)}出關</em>`;}
    else if(m.left<=1){cls='dp last';body=`<b>處置</b>${mins}<em>· 最後一天，${md(m.out)}出關</em>`;}
    else{cls='dp';body=`<b>處置</b>${mins}<em>· 第${m.day}/${m.days}天 · ${md(m.out)}出關</em>`;}
    return `<span class="mkw" data-dmh="${esc(String(c).toUpperCase())}"><span class="mk ${cls}" title="${esc(title(m))}">${body}</span></span>`;
  }
  // 處置欄用的細框標籤（和 CB、1年/5年 同一種樣子：深底、細框、彩色字，不填亮色）
  function tag(c){
    const L=liveOf(c);
    if(L)return `<span class="dpt ${L.st==='sure'?'lvs':'lvn'}" data-dmt="${esc(L.c)}" title="${esc(ltitle(L))}"><i class="k">${lab(L)}</i><i class="s">${esc(L.k)}</i></span>`;
    const m=get(c);if(!m)return '';
    const mins=m.min?`<i class="s">${m.min}分盤</i>`:'';
    let cls,body;
    if(m.kind==='warn'){cls='wn';body=`<i class="k">快處置</i>${m.st?`<i class="s">${esc(m.st)}</i>`:''}`;}
    else if(m.st==='將處置'){cls='nx';body=`<i class="k">${md(m.s)}起處置</i>${mins}`;}
    else{cls='dp'+(m.left<=1?' last':'');body=`<i class="k">處置</i>${mins}<i class="s">${md(m.out)}出關</i>`;}
    return `<span class="dpt ${cls}" data-dmt="${esc(String(c).toUpperCase())}" title="${esc(title(m))}">${body}</span>`;
  }
  function short(c){
    const m=get(c);if(!m)return '';
    if(m.kind==='warn')return '快處置'+(m.st?' '+m.st:'');
    if(m.st==='將處置')return md(m.s)+'起';
    return md(m.out)+'出關';
  }
  function load(){
    if(!P)P=fetch(URL+'?t='+Math.floor(Date.now()/60000),{cache:'no-cache'}).then(r=>{if(!r.ok)throw r.status;return r.json()})
      .then(d=>{M=d;return d}).catch(()=>{M=null;return null});
    return P;
  }
  // ---------- 盤中必關（和處置專區同一套算法）----------
  // 只盯「列了就處置」的幾檔：用 disp_web.json 的第一／三／六款門檻 × 盤中報價，
  // 確定＝今天收跌停（漲停）也會被列；照現價＝現在收盤就會被列。頁面有 LiveFeed（RTD）就用它，沒有就直接抓鉅亨那幾檔。
  const WEB='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/disp_web.json';
  const CNY='https://ws.api.cnyes.com/ws/api/v1/quote/quotes/';
  const KN={f1:'第一款',f3:'第三款',f6:'第六款'};
  let W=null,LIVE={},lvTimer=null,lvBusy=false;const lsubs=[];
  const r2=v=>Math.round(v*100)/100;
  const tickOf=p=>p<10?0.01:p<50?0.05:p<100?0.1:p<500?0.5:p<1000?1:5;
  const limUp=pc=>{const x=pc*1.1,t=tickOf(x);return r2(Math.floor(x/t+1e-6)*t);};
  const limDn=pc=>{const x=pc*0.9,t=tickOf(x);return r2(Math.ceil(x/t-1e-6)*t);};
  function tpe(){const p=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false,weekday:'short'}).formatToParts(new Date()).map(x=>[x.type,x.value]));
    return {d:`${p.year}/${p.month}/${p.day}`,m:(+p.hour%24)*60+ +p.minute,wd:p.weekday};}
  const dayOf=s=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(s*1000)).replace(/-/g,'/');
  function liveOf(c){return c?LIVE[String(c).toUpperCase()]||null:null;}
  function lab(L){return L.jail?(L.st==='sure'?'明天延關':'照現價延關'):(L.st==='sure'?'明天關':'照現價關');}
  function ltitle(L){return (L.jail?'處置中，再被列注意就延長處置。\n':'')+(L.st==='sure'?'盤中確定必關：今天收跌停／漲停也會被列注意，明天開始處置。':'照現價會關：現在收盤就會被列注意，明天開始處置；收盤前還會變。')+
    '\n'+L.why+`\n${L.lt?'第一款門檻跟著大盤、同類股即時重算':'門檻用 '+(W?W.date:'')+' 收盤算'}，報價 ${L.src}`;}
  function cands(){const o=[];if(!W)return o;for(const k of ['f1','f3','f6'])for(const r of (W[k]||[]))if(r.disp&&r.disp.length&&!r.conc)o.push([k,r]);return o;}
  async function quotes(codes){
    if(typeof LiveFeed!=='undefined'){try{const r=await LiveFeed.quotes(codes);const st=LiveFeed.check();return {q:r.data,src:st.source==='RTD'?'RTD':'鉅亨'};}catch(e){}}
    const r=await fetch(CNY+codes.map(c=>`TWS:${c}:STOCK`).join(',')+'?column=K,E,KEY,M,AI&_='+Date.now(),{cache:'no-store'});
    const j=await r.json();if(j.statusCode!==200||!Array.isArray(j.data))throw 0;
    return {q:j.data.map(d=>({c:String(d['200010']),p:d['6'],pc:d['56'],v:d['200013']??d['800001'],t:d['200007'],up:d['75'],dn:d['76']})),src:'鉅亨'};
  }
  function patchDom(changed){
    for(const c of changed){
      document.querySelectorAll(`[data-dmt="${c}"]`).forEach(e=>{const h=tag(c);if(h)e.outerHTML=h;});
      document.querySelectorAll(`[data-dmh="${c}"]`).forEach(e=>{const h=html(c);if(h)e.outerHTML=h;});
    }
  }
  // 第一款門檻盤中重算：全體、同類股平均加上其他股票今天的漲跌（RTD 有在送才算）
  function tk(p){return p<10?0.01:p<50?0.05:p<100?0.1:p<500?0.5:p<1000?1:5;}
  const rr=v=>Math.round(v*100)/100;
  function upT(x){const t=tk(x);return rr(Math.ceil(rr(x/t*1e4)/1e4-1e-9)*t);}
  function dnT(x){const t=tk(x);return rr(Math.floor(rr(x/t*1e4)/1e4+1e-9)*t);}
  function thr1(r){
    const M=W.f1meta||{},L=M.live;if(!L||typeof LiveFeed==='undefined'||!LiveFeed.rtdAlive())return null;
    const m=L.mkt[r.m],g=L.grp[r.g];if(!m||!(r.px>0)||r.s5==null)return null;
    const S=LiveFeed.rtd.stk||{},chg=c=>{const x=S[c];return x&&x.p!=null&&x.c!=null?+x.c:0;};
    const own=chg(r.c);let a=0;for(const c of m[2])a+=chg(c);const Am=(a-own)/m[1],fm=1-1/Math.max(m[1],2);
    let Ag=0,fg=null;if(g){let b=0;for(const c of g[2])b+=chg(c);Ag=(b-own)/g[1];fg=g[1]>1?1-1/g[1]:null;}
    const HI=(M.hi||{})[r.m]||35,DF=M.diff||30,U=r.dir==='up';let need;
    if(U){need=Math.max(HI-r.s5+0.01,(DF+m[0]+Am-r.s5)/fm);if(fg)need=Math.max(need,(DF+g[0]+Ag-r.s5)/fg);}
    else{need=Math.min(-HI-r.s5-0.01,(-DF+m[0]+Am-r.s5)/fm);if(fg)need=Math.min(need,(-DF+g[0]+Ag-r.s5)/fg);}
    return U?upT(r.px*(1+need/100)):dnT(r.px*(1+need/100));
  }
  async function liveTick(){
    if(lvBusy||!W)return;const t=tpe();
    if(['Sat','Sun'].includes(t.wd)||t.m<9*60||!(W.date<t.d)){if(Object.keys(LIVE).length){const ch=Object.keys(LIVE);LIVE={};patchDom(ch);lsubs.forEach(f=>f());}return;}
    const C=cands();if(!C.length)return;
    lvBusy=true;
    try{
      const {q,src}=await quotes([...new Set(C.map(x=>x[1].c))]);const Q={};let newest=0;
      for(const d of q)if(d&&d.p>0){Q[d.c]=d;if(d.t>newest)newest=d.t;}
      if(!newest||dayOf(newest)!==t.d)return;           // 報價不是今天的（還沒開盤或資料舊）就不標
      const N={};
      for(const [k,r] of C){
        const d=Q[r.c];if(!d||!(r.px>0)||r.price==null)continue;
        const lt=k==='f1'?thr1(r):null,P=lt??r.price;
        const U=r.dir==='up',up=d.up>0?d.up:limUp(r.px),dn=d.dn>0?d.dn:limDn(r.px);
        const pass=U?d.p>=P:d.p<=P,sure=U?P<=dn+1e-9:P>=up-1e-9,vok=r.vneed==null||(d.v||0)>=r.vneed;
        const st=vok&&sure?'sure':vok&&pass?'now':null;if(!st)continue;
        const o=N[r.c]||(N[r.c]={c:r.c,st:'now',ks:[],ws:[],src,jail:!!(M&&M.disp&&M.disp[r.c])});
        if(lt!=null)o.lt=1;
        o.ks.push(KN[k]);o.ws.push(KN[k]+(sure?(U?' 跌停也會列':' 漲停也會列'):` 現價 ${d.p} 過門檻 ${P}`));if(st==='sure')o.st='sure';
      }
      for(const c in N){N[c].k=N[c].ks.join('・');N[c].why=N[c].ws.join('；');}
      const sig=o=>Object.keys(o).sort().map(c=>c+o[c].st+o[c].k+o[c].why).join('|');
      if(sig(N)!==sig(LIVE)){const ch=[...new Set([...Object.keys(N),...Object.keys(LIVE)])];LIVE=N;patchDom(ch);lsubs.forEach(f=>{try{f()}catch(e){}});}
    }catch(e){}finally{lvBusy=false;}
  }
  function startLive(){
    if(lvTimer)return;
    fetch(WEB+'?t='+Math.floor(Date.now()/600000),{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(d=>{
      if(!d)return;W={date:d.date,f1:d.f1,f3:d.f3,f6:d.f6};liveTick();
      lvTimer=setInterval(liveTick,typeof LiveFeed!=='undefined'?5000:15000);
    }).catch(()=>{});
  }
  function onLive(fn){lsubs.push(fn);}
  window.DispMarks={load,get,html,tag,short,data:()=>M,live:liveOf,onLive};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',startLive);else startLive();
})();
