/* CB歷史走勢查詢（含已下市）— CB專區裡的一塊，不另開頁籤。
   資料：data/cb_hk/index.json（所有 CB 一列）、data/cb_hk/<代號>.json（K線＋母股＋轉換價＋餘額＋事件）、data/cb_hk/rise.json（起漲統計）
   每天收盤後雲端先算好，頁面只讀現成檔。 */
(function(){
const BASE=(window.CBH_BASE||'../data/')+'cb_hk/';
const $=id=>document.getElementById(id);
const LS={get:(k,d)=>{try{const v=localStorage.getItem('cbh_'+k);return v==null?d:JSON.parse(v);}catch(e){return d;}},set:(k,v)=>{try{localStorage.setItem('cbh_'+k,JSON.stringify(v));}catch(e){}}};
const ST={idx:null,byId:{},cache:{},cur:null,rng:LS.get('rng',0),per:LS.get('per','d'),hov:-1,
  show:Object.assign({cv:true,stk:false,ev:true,bal:true,prem:true},LS.get('show',{})),
  sort:LS.get('sort',{k:'max',d:-1}),flt:LS.get('flt','all'),open:LS.get('open',true)};
const EVC={cp:['轉','#7f9cc0','轉換價調整'],put:['賣','#d2a24c','賣回'],callann:['贖','#e0705f','提前贖回公告'],stop:['停','#8a93a0','停止交易'],end:['終','#8a93a0','最後交易日']};
const OUTC={'提前贖回':'#d98a7e','轉換完':'#c9a85a','到期':'#8a93a0','賣回':'#9db0c7','提前下櫃':'#8a93a0','掛牌中':'#6fb7c7','—':'#5d6570'};
const f2=v=>v==null?'–':(+v).toFixed(2), fd=n=>{n=String(n);return n.slice(0,4)+'/'+n.slice(4,6)+'/'+n.slice(6);};
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const dnum=n=>{n=String(n);return new Date(+n.slice(0,4),+n.slice(4,6)-1,+n.slice(6));};

const CSS=`
#cbh{margin:0 0 14px;background:var(--pan);border:1px solid var(--line);border-radius:10px;overflow:hidden}
#cbh .hh{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;padding:10px 14px 8px;border-bottom:1px solid #1d2229}
#cbh .hh h2{font-size:17px;margin:0;color:#cfd5dc;font-weight:700;letter-spacing:.03em}
#cbh .tagd{font-size:11px;color:#8a93a0;border:1px solid #2e353f;border-radius:9px;padding:0 7px}
#cbh .q{position:relative}
#cbh .q input{font:inherit;font-size:14px;width:250px;padding:5px 10px;background:#0f1216;border:1px solid #2a313b;border-radius:7px;color:#cfd5dc;outline:none}
#cbh .q input:focus{border-color:#3d4652}
#cbh .sug{position:absolute;z-index:30;top:100%;left:0;margin-top:3px;width:340px;max-height:330px;overflow:auto;background:#151a20;border:1px solid #2a313b;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.45)}
#cbh .sug div{padding:5px 10px;font-size:13px;color:#b9c0c9;cursor:pointer;display:flex;gap:8px}
#cbh .sug div:hover,#cbh .sug div.on{background:#1e242c}
#cbh .sug i{font-style:normal;color:#6b7380;margin-left:auto;font-size:12px}
#cbh .hbtn{font:inherit;font-size:12.5px;padding:3px 11px;border-radius:7px;border:1px solid #2a313b;background:transparent;color:#8a93a0;cursor:pointer}
#cbh .hbtn:hover{color:#cfd5dc;border-color:#3a424d}
#cbh .hh .sp{margin-left:auto}
#cbh .bd{display:flex;gap:12px;padding:10px 12px 12px;align-items:flex-start}
#cbh .cw{flex:1 1 auto;min-width:0}
#cbh .tw2{flex:0 0 590px;display:flex;flex-direction:column;border:1px solid #1f252d;border-radius:8px;overflow:hidden;height:640px}
#cbh[data-closed] .bd,#cbh[data-closed] .rise{display:none}
#cbh .ti{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline;font-size:13px;color:#8a93a0;font-variant-numeric:tabular-nums}
#cbh .ti b{color:#cfd5dc;font-size:17px;font-weight:700;margin-right:2px}
#cbh .ti .v{color:#b9c0c9}
#cbh .oc{font-size:11.5px;border:1px solid currentColor;border-radius:8px;padding:0 7px;opacity:.85}
#cbh .tl{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0 4px}
#cbh .seg{display:inline-flex;border:1px solid #262c35;border-radius:7px;overflow:hidden}
#cbh .seg button{font:inherit;font-size:12.5px;padding:2px 10px;border:0;background:transparent;color:#7d8693;cursor:pointer}
#cbh .seg button+button{border-left:1px solid #262c35}
#cbh .seg button.on{color:#e3c47a;background:#1b1912}
#cbh .tg{font:inherit;font-size:12px;padding:2px 9px;border-radius:12px;border:1px solid #262c35;background:transparent;color:#6b7380;cursor:pointer;display:inline-flex;align-items:center;gap:5px}
#cbh .tg i{display:inline-block;width:12px;height:2px;border-radius:1px;background:currentColor;opacity:.5}
#cbh .tg.on{color:#b9c0c9;border-color:#343b45}
#cbh .tg.on i{opacity:1}
#cbh .ci{font-size:12.5px;color:#8a93a0;font-variant-numeric:tabular-nums;display:flex;flex-wrap:wrap;gap:2px 12px;min-height:20px;margin:2px 0 2px}
#cbh .ci b{font-weight:600}
#cbh .up{color:var(--up)}#cbh .dn{color:var(--dn)}
#cbh canvas{display:block;width:100%}
#cbh .tip{position:fixed;z-index:40;max-width:300px;background:#151a20;border:1px solid #2e353f;border-radius:7px;padding:6px 9px;font-size:12.5px;color:#b9c0c9;pointer-events:none;box-shadow:0 6px 18px rgba(0,0,0,.45);line-height:1.55}
#cbh .tip em{font-style:normal;font-weight:700}
#cbh .nt{font-size:12px;color:#474d55;margin-top:6px;line-height:1.6}
#cbh .th2{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;padding:8px 10px;background:#161b21;border-bottom:1px solid #1f252d;font-size:13px}
#cbh .th2 h3{font-size:14px;margin:0;color:#c9a85a;font-weight:700}
#cbh .th2 .n{color:#6b7380;font-size:12px}
#cbh .th2 .seg{margin-left:auto}
#cbh .tb{overflow:auto;flex:1 1 auto}
#cbh table{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap;font-variant-numeric:tabular-nums}
#cbh thead th{position:sticky;top:0;background:#171c22;color:#6b7380;font-weight:500;text-align:right;padding:6px 6px;font-size:12px;cursor:pointer;user-select:none;border-bottom:1px solid #222830}
#cbh thead th:hover{color:#b9c0c9}
#cbh thead th.s{color:#d9b660}
#cbh thead th:first-child,#cbh tbody td:first-child{text-align:left}
#cbh tbody td{padding:5px 6px;border-bottom:1px solid #1a1f26;text-align:right;color:#a9b1bb}
#cbh tbody tr{cursor:pointer}
#cbh tbody tr:hover td{background:#181d24}
#cbh tbody tr.on td{background:#1b1f26}
#cbh tbody tr.on td:first-child{box-shadow:inset 2px 0 0 #c9a85a}
#cbh td .nm{color:#c3c9d0}#cbh td .cd{color:#6b7380;font-size:12px;margin-left:5px}
#cbh td .dl{color:#5d6570;font-size:11px;margin-left:4px}
#cbh .rise{border-top:1px solid #1d2229;padding:8px 14px 12px}
#cbh .rise summary{cursor:pointer;color:#8a93a0;font-size:13.5px;list-style:none;display:flex;gap:8px;align-items:baseline}
#cbh .rise summary::-webkit-details-marker{display:none}
#cbh .rise summary b{color:#b9c0c9;font-weight:600}
#cbh .rise summary::before{content:"▸";color:#5d6570;font-size:11px}
#cbh .rise[open] summary::before{content:"▾"}
#cbh .rg{display:flex;flex-wrap:wrap;gap:14px;margin-top:10px;align-items:flex-start}
#cbh .rg table{width:auto}
#cbh .rg tbody tr{cursor:default}
#cbh .rg tbody td{padding:4px 10px}
#cbh .rg thead th{cursor:default;padding:5px 10px}
#cbh .rg .lb{color:#8a93a0;text-align:left}
#cbh .rg .hi{color:#d9b660}
#cbh .rg .dm{color:#5d6570;font-size:11.5px;margin-left:3px}
#cbh .bar{display:inline-block;height:6px;border-radius:3px;background:#3b4552;vertical-align:middle;margin-left:6px}
#cbh .bar.g{background:#7d6a3a}
#cbh .rc{max-height:260px;overflow:auto;border:1px solid #1f252d;border-radius:8px}
#cbh .rc tbody tr{cursor:pointer}
`;

function shell(host){
  const st=document.createElement('style');st.textContent=CSS;document.head.appendChild(st);
  const el=document.createElement('section');el.id='cbh';if(!ST.open)el.setAttribute('data-closed','');
  el.innerHTML=`<div class="hh"><h2>CB歷史走勢查詢</h2><span class="tagd">含已下市</span>
    <div class="q"><input id="cbh-q" placeholder="輸入 CB 代號或名稱，例如 30061、晶豪科" autocomplete="off" aria-label="查詢 CB"><div class="sug" id="cbh-sug" hidden></div></div>
    <span class="sp"></span><button class="hbtn" id="cbh-tg">${ST.open?'收起走勢圖':'打開走勢圖'}</button></div>
  <div class="bd"><div class="cw">
      <div class="ti" id="cbh-ti">讀取中…</div>
      <div class="tl">
        <span class="seg" id="cbh-rng">${[[0,'全部'],[750,'近3年'],[250,'近1年'],[120,'近6月'],[60,'近3月']].map(([n,t])=>`<button data-r="${n}">${t}</button>`).join('')}</span>
        <span class="seg" id="cbh-per">${[['d','日K'],['w','週K'],['m','月K']].map(([n,t])=>`<button data-p="${n}">${t}</button>`).join('')}</span>
        <span id="cbh-sw">${[['cv','轉換價值','#4fc3d9'],['stk','母股價','#e0a458'],['prem','溢價率','#d9b44a'],['bal','轉換餘額','#9f8fd0'],['ev','事件','#8a93a0']].map(([k,t,c])=>`<button class="tg" data-s="${k}" style="--c:${c}"><i style="background:${c}"></i>${t}</button>`).join(' ')}</span>
      </div>
      <div class="ci" id="cbh-ci"></div>
      <canvas id="cbh-c" aria-label="CB 歷史K線圖"></canvas>
      <p class="nt" data-fold>K棒 = CB 自己的價格（櫃買中心每日行情，含已下市；沒有等價成交、只有議價的日子用議價收市畫一字線）。藍線 MA20、紫線 MA60、灰色虛線 = 面額 100。<br>青線「轉換價值」= 母股價 × 100 ÷ 轉換價，代表 CB 照母股算該值多少；K棒跑在青線上面越多 = 溢價越高（CB 自己被炒），貼著青線走 = 母股拉上來的。母股價可以另外打開（左邊刻度）。<br>溢價率 = CB 收盤 ÷ 轉換價值 − 1，乘 100、不加 %。轉換餘額 = 還沒轉換的比例（櫃買看板的上月底餘額 ÷ 原始發行額，一個月變一次），掉得快通常是母股大漲、大家搶著轉換。<br>上方小字：轉 = 轉換價調整、賣 = 賣回日、贖 = 提前贖回公告、停 = 停止交易、終 = 最後交易日，滑鼠停上去看說明。轉換價、賣回、贖回、餘額來自櫃買「轉換公司債資訊看板」，2009/12 起才有，更早的 CB 只有K線和母股價。</p>
    </div>
    <div class="tw2" id="cbh-tw2"><div class="th2"><h3>曾飆破200</h3><span class="n" id="cbh-n"></span>
        <span class="seg" id="cbh-flt"><button data-f="all">全部</button><button data-f="del">已下市</button><button data-f="live">掛牌中</button></span></div>
      <div class="tb"><table><thead><tr id="cbh-th"></tr></thead><tbody id="cbh-tb"></tbody></table></div></div>
  </div>
  <details class="rise" id="cbh-rise"><summary><b>起漲前長什麼樣</b><span id="cbh-rs">讀取中…</span></summary><div id="cbh-rb"></div></details>
  <div class="tip" id="cbh-tip" hidden></div>`;
  host.parentNode.insertBefore(el,host);
  return el;
}

// ---------- 表格 ----------
const COLS=[{k:'name',t:'CB'},{k:'max',t:'最高'},{k:'maxd',t:'最高日'},{k:'d2max',t:'發行→最高'},{k:'stkchg',t:'母股同期'},{k:'outcome',t:'結局'}];
function drawTable(){
  const rows=ST.idx.rows.filter(r=>r.max>=200&&(ST.flt==='all'||(ST.flt==='del'?!r.live:r.live)));
  const s=ST.sort,ok=s.k;
  rows.sort((a,b)=>{let x=a[ok],y=b[ok];if(ok==='name'){x=a.id;y=b.id;}if(x==null)return 1;if(y==null)return -1;return (x>y?1:x<y?-1:0)*s.d;});
  $('cbh-n').textContent=`${rows.length} 檔・2007 年起`;
  $('cbh-th').innerHTML=COLS.map(c=>`<th data-k="${c.k}" class="${c.k===ok?'s':''}" title="點一下排序，再點一下反過來">${c.t}</th>`).join('');
  document.querySelectorAll('#cbh-flt button').forEach(b=>b.classList.toggle('on',b.dataset.f===ST.flt));
  $('cbh-tb').innerHTML=rows.map(r=>{const sc=r.stkchg;
    return `<tr data-id="${r.id}" class="${ST.cur===r.id?'on':''}"><td><span class="nm">${esc(r.name)}</span><span class="cd">${r.id}</span>${r.live?'':'<span class="dl">已下市</span>'}</td>
    <td class="up">${f2(r.max)}</td><td>${fd(r.maxd)}</td><td>${r.d2max==null?'<span style="color:#5d6570" title="櫃買每日檔從 2007/01 起，這檔在那之前就掛牌了">2007前發行</span>':r.d2max.toLocaleString()+' 天'}</td>
    <td class="${sc==null?'':sc>0?'up':sc<0?'dn':''}">${sc==null?'–':(sc>0?'+':'')+sc.toFixed(1)}</td>
    <td><span style="color:${OUTC[r.outcome]||'#8a93a0'}"${r.outcome==='—'?' title="2009/12 前櫃買還沒有轉換公司債資訊看板，看不出怎麼下櫃的"':''}>${r.outcome}</span></td></tr>`;}).join('');
}

// ---------- 查詢 ----------
function sugg(q){
  const box=$('cbh-sug');q=q.trim();if(!q){box.hidden=true;return;}
  const lq=q.toLowerCase(),rows=ST.idx.rows.filter(r=>r.id.startsWith(q)||r.stock.startsWith(q)||(r.name||'').toLowerCase().includes(lq)).sort((a,b)=>b.last-a.last).slice(0,40);
  box.innerHTML=rows.length?rows.map((r,i)=>`<div data-id="${r.id}" class="${i?'':'on'}">${esc(r.name)} <span style="color:#6b7380">${r.id}</span><i>${r.live?'掛牌中':'已下市 '+fd(r.last).slice(0,7)}</i></div>`).join(''):'<div style="cursor:default;color:#6b7380">找不到這檔 CB</div>';
  box.hidden=false;
}

// ---------- 資料 ----------
async function load(id){
  if(!ST.byId[id])return;
  ST.cur=id;ST.hov=-1;LS.set('last',id);
  document.querySelectorAll('#cbh-tb tr').forEach(tr=>tr.classList.toggle('on',tr.dataset.id===id));
  $('cbh-ti').textContent='讀取中…';
  if(!ST.cache[id]){try{const r=await fetch(BASE+id+'.json',{cache:'no-cache'});if(!r.ok)throw r.status;ST.cache[id]=prep(await r.json());}
    catch(e){if(ST.cur===id)$('cbh-ti').textContent='這檔 CB 的資料讀不到，稍後再試';return;}}
  if(ST.cur===id){title();draw();}
}
function prep(o){
  o.bars=o.k.map(a=>({d:a[0],o:a[1],h:a[2],l:a[3],c:a[4],v:a[5],s:a[6],cp:a[7]}));
  return o;
}
function balAt(o,d){let v=null;for(const b of o.bal){if(b[0]<=d)v=b[1];else break;}return v;}
function agg(bars,per){
  if(per==='d')return bars;
  const key=per==='w'?(b=>{const t=dnum(b.d);const m=new Date(t);m.setDate(t.getDate()-((t.getDay()+6)%7));return m.getTime();}):(b=>Math.floor(b.d/100));
  const out=[];let cur=null,ck=null;
  for(const b of bars){const k=key(b);if(k!==ck){cur&&out.push(cur);ck=k;cur={d:b.d,o:b.o,h:b.h,l:b.l,c:b.c,v:b.v,s:b.s,cp:b.cp,d0:b.d};}
    else{cur.d=b.d;cur.h=Math.max(cur.h,b.h);cur.l=Math.min(cur.l,b.l);cur.c=b.c;cur.v+=b.v;if(b.s!=null)cur.s=b.s;if(b.cp!=null)cur.cp=b.cp;}}
  cur&&out.push(cur);return out;
}
function title(){
  const o=ST.cache[ST.cur],r=ST.byId[ST.cur],b=o.bars;if(!b.length)return;
  const f=b[0],l=b[b.length-1];let hi=b[0],lo=b[0],mv=b[0],tv=0;b.forEach(x=>{if(x.h>hi.h)hi=x;if(x.l<lo.l)lo=x;if(x.v>mv.v)mv=x;tv+=x.v;});
  const ch=(l.c/f.c-1)*100;
  $('cbh-ti').innerHTML=`<b>${esc(o.name)}</b><span>${o.id}・母股 ${o.stock} ${esc(o.sname||'')}</span><span class="oc" style="color:${OUTC[o.outcome]||'#8a93a0'}">${o.outcome}</span>
    <span>掛牌 ${fd(f.d)} ~ ${r.live?'今':fd(l.d)}</span><span>首日收 <span class="v">${f2(f.c)}</span></span><span>末日收 <span class="v">${f2(l.c)}</span></span>
    <span>期間 <span class="${ch>0?'up':ch<0?'dn':''}">${ch>0?'+':''}${ch.toFixed(1)}</span></span><span>最高 <span class="up">${f2(hi.h)}</span>（${fd(hi.d)}）</span>
    <span>最低 <span class="dn">${f2(lo.l)}</span>（${fd(lo.d)}）</span><span>最大量 <span class="v">${mv.v.toLocaleString()}</span> 張</span><span>總量 <span class="v">${tv.toLocaleString()}</span> 張</span>`;
}

// ---------- 畫圖 ----------
function draw(){
  const o=ST.cache[ST.cur],c=$('cbh-c');if(!o||!c)return;
  document.querySelectorAll('#cbh-rng button').forEach(b=>b.classList.toggle('on',+b.dataset.r===ST.rng));
  document.querySelectorAll('#cbh-per button').forEach(b=>b.classList.toggle('on',b.dataset.p===ST.per));
  const hasCp=o.bars.some(x=>x.cp),hasBal=o.bal.length>0;
  document.querySelectorAll('#cbh-sw .tg').forEach(b=>{const k=b.dataset.s,dis=(k==='cv'||k==='prem')&&!hasCp||k==='bal'&&!hasBal;
    b.classList.toggle('on',!!ST.show[k]&&!dis);b.disabled=dis;b.style.opacity=dis?.35:'';b.title=dis?'這檔 CB 在 2009/12 之前，櫃買還沒有轉換價／餘額資料':'';});
  const ln=ST.rng?o.bars.filter(x=>x.d>=o.bars[Math.max(0,o.bars.length-ST.rng)].d):o.bars;
  const all=agg(o.bars,ST.per);
  const s0d=ln[0].d;let s0=all.findIndex(x=>x.d>=s0d);if(s0<0)s0=0;
  const K=all.slice(s0),n=K.length;
  const ma=m=>all.map((_,i)=>{if(i<m-1)return null;let s=0;for(let j=i-m+1;j<=i;j++)s+=all[j].c;return s/m;});
  const M=[[20,'#5ab0ff'],[60,'#c77dff']].map(([m,col])=>({m,col,v:ma(m)}));
  const cv=K.map(q=>q.cp&&q.s?100/q.cp*q.s:null),prem=K.map((q,i)=>cv[i]?(q.c/cv[i]-1)*100:null);
  const shCv=ST.show.cv&&hasCp,shPrem=ST.show.prem&&hasCp,shBal=ST.show.bal&&hasBal,shStk=ST.show.stk||ST.show.cv&&K.some(q=>q.s!=null&&!q.cp),shEv=ST.show.ev;
  const W=c.clientWidth,dpr=devicePixelRatio||1;
  const hMain=360,hVol=56,hPrem=shPrem?78:0,hBal=shBal?56:0,gap=10,top=shEv?18:6,bottom=20;
  const H=top+hMain+gap+(shPrem?hPrem+gap:0)+(shBal?hBal+gap:0)+hVol+bottom;
  c.style.height=H+'px';c.width=W*dpr;c.height=H*dpr;const g=c.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,W,H);
  const padL=shStk?46:6,padR=54,x0=padL,pw=W-padR-x0,step=pw/Math.max(n,1),bw=Math.max(1,Math.min(9,step*.64));
  const X=i=>x0+step*(i+.5);
  const yM=top,yP=yM+hMain+gap,yB=yP+(shPrem?hPrem+gap:0),yV=yB+(shBal?hBal+gap:0);
  ST.g={x0,step,n,K,s0,top,yM,hMain,yP,hPrem,yB,hBal,yV,hVol,W,H,ev:[]};
  g.font='11px system-ui,"Noto Sans TC",sans-serif';
  // 主圖刻度
  let hi=-1e9,lo=1e9,vm=1;K.forEach((q,i)=>{hi=Math.max(hi,q.h);lo=Math.min(lo,q.l);vm=Math.max(vm,q.v);
    M.forEach(m=>{const v=m.v[s0+i];if(v!=null){hi=Math.max(hi,v);lo=Math.min(lo,v);}});
    if(shCv&&cv[i]!=null){hi=Math.max(hi,cv[i]);lo=Math.min(lo,cv[i]);}});
  const pd=(hi-lo)*.06||1;hi+=pd;lo-=pd;const Y=p=>yM+(hi-p)/(hi-lo)*hMain;
  const nice=r=>{const p=Math.pow(10,Math.floor(Math.log10(r))),f=r/p;return (f<1.5?1:f<3?2:f<7?5:10)*p;};
  const tk=nice((hi-lo)/5);g.textBaseline='middle';
  for(let p=Math.ceil(lo/tk)*tk;p<=hi;p+=tk){const y=Math.round(Y(p))+.5;g.strokeStyle='#1a1f26';g.beginPath();g.moveTo(x0,y);g.lineTo(x0+pw,y);g.stroke();g.fillStyle='#5d6570';g.fillText(p.toFixed(tk<1?1:0),x0+pw+6,y);}
  if(100>lo&&100<hi){const y=Math.round(Y(100))+.5;g.setLineDash([4,4]);g.strokeStyle='#454d59';g.beginPath();g.moveTo(x0,y);g.lineTo(x0+pw,y);g.stroke();g.setLineDash([]);}
  // 時間格
  g.textBaseline='alphabetic';let lm=-1,lx=-99;const span=(dnum(K[n-1].d)-dnum(K[0].d))/864e5;
  K.forEach((q,i)=>{const mo=Math.floor(q.d/100),yr=Math.floor(q.d/10000);const key=span>900?yr:mo;
    if(key!==lm){lm=key;const x=X(i);g.strokeStyle='#14181e';g.beginPath();g.moveTo(Math.round(x)+.5,yM);g.lineTo(Math.round(x)+.5,yV+hVol);g.stroke();
      if(x-lx>52){g.fillStyle='#5d6570';g.fillText(span>900?String(yr):(mo%100===1?String(yr):(mo%100)+'月'),x+3,H-5);lx=x;}}});
  // 母股價（左刻度）
  if(shStk){const sv=K.map(q=>q.s).filter(v=>v!=null);if(sv.length){let sh=Math.max(...sv),sl=Math.min(...sv);const sp=(sh-sl)*.06||1;sh+=sp;sl-=sp;const SY=p=>yM+(sh-p)/(sh-sl)*hMain;
    const st2=nice((sh-sl)/5);g.fillStyle='#8b6c45';g.textBaseline='middle';g.textAlign='right';for(let p=Math.ceil(sl/st2)*st2;p<=sh;p+=st2)g.fillText(p.toFixed(st2<1?1:0),x0-6,SY(p));g.textAlign='left';
    line(g,K.map((q,i)=>q.s==null?null:[X(i),SY(q.s)]),'#e0a458',1.1,.75);ST.g.SY=SY;}}
  // 轉換價值
  if(shCv)line(g,cv.map((v,i)=>v==null?null:[X(i),Y(v)]),'#4fc3d9',1.4,.85);
  // K棒與量
  K.forEach((q,i)=>{const pv=i>0?K[i-1]:(s0>0?all[s0-1]:null),up=q.c>q.o||q.c===q.o&&!(pv&&q.c<pv.c),col=up?'#f0443a':'#1fbf6b',x=X(i);
    g.strokeStyle=g.fillStyle=col;g.beginPath();g.moveTo(Math.round(x)+.5,Y(q.h));g.lineTo(Math.round(x)+.5,Y(q.l));g.stroke();
    const yt=Y(Math.max(q.o,q.c)),yb=Y(Math.min(q.o,q.c));g.fillRect(x-bw/2,yt,bw,Math.max(1,yb-yt));
    const vv=q.v/vm*(hVol-2);g.globalAlpha=.5;g.fillRect(x-bw/2,yV+hVol-vv,bw,vv);g.globalAlpha=1;});
  M.forEach(m=>line(g,K.map((_,i)=>{const v=m.v[s0+i];return v==null?null:[X(i),Y(v)];}),m.col,1.1,.75));
  // 最高、最低標籤
  {let hiI=0,loI=0;K.forEach((q,i)=>{if(q.h>K[hiI].h)hiI=i;if(q.l<K[loI].l)loI=i;});g.textAlign='center';
    g.fillStyle='#d0675e';g.textBaseline='bottom';g.fillText(f2(K[hiI].h),Math.min(Math.max(X(hiI),x0+20),x0+pw-20),Y(K[hiI].h)-3);
    g.fillStyle='#3fa878';g.textBaseline='top';g.fillText(f2(K[loI].l),Math.min(Math.max(X(loI),x0+20),x0+pw-20),Y(K[loI].l)+3);g.textAlign='left';}
  sepLine(g,x0,pw,yV-.5);g.fillStyle='#5d6570';g.textBaseline='top';g.fillText('量 '+Math.round(vm).toLocaleString(),x0+pw+6,yV);
  // 溢價率
  if(shPrem){const pv=prem.filter(v=>v!=null);if(pv.length){let ph=Math.max(...pv,5),pl=Math.min(...pv,0);const pp=(ph-pl)*.1||1;ph+=pp;pl-=pp;const PY=p=>yP+(ph-p)/(ph-pl)*hPrem;
    sepLine(g,x0,pw,yP-gap/2);const z=Math.round(PY(0))+.5;g.setLineDash([3,3]);g.strokeStyle='#353c46';g.beginPath();g.moveTo(x0,z);g.lineTo(x0+pw,z);g.stroke();g.setLineDash([]);
    g.globalAlpha=.12;g.fillStyle='#d9b44a';g.beginPath();let st=false;prem.forEach((v,i)=>{if(v==null)return;const x=X(i);if(!st){g.moveTo(x,z);st=true;}g.lineTo(x,PY(v));});if(st){g.lineTo(X(n-1),z);g.closePath();g.fill();}g.globalAlpha=1;
    line(g,prem.map((v,i)=>v==null?null:[X(i),PY(v)]),'#d9b44a',1.2,.85);
    g.fillStyle='#7d6a3a';g.textBaseline='top';g.fillText('溢價率',x0+pw+6,yP);g.textBaseline='bottom';g.fillText(ph.toFixed(0),x0+pw+6,yP+hPrem*.45);g.fillText(pl.toFixed(0),x0+pw+6,yP+hPrem);ST.g.PY=PY;ST.g.prem=prem;}}
  // 轉換餘額
  if(shBal){const BY=p=>yB+(100-p)/100*(hBal-4)+2;sepLine(g,x0,pw,yB-gap/2);
    const bv=K.map(q=>balAt(o,q.d));g.globalAlpha=.14;g.fillStyle='#9f8fd0';g.beginPath();let st=false;bv.forEach((v,i)=>{if(v==null)return;const x=X(i);if(!st){g.moveTo(x,BY(0));st=true;}g.lineTo(x,BY(v));});if(st){g.lineTo(X(n-1),BY(0));g.closePath();g.fill();}g.globalAlpha=1;
    g.strokeStyle='#9f8fd0';g.globalAlpha=.85;g.lineWidth=1.2;g.beginPath();st=false;let py=null;bv.forEach((v,i)=>{if(v==null)return;const x=X(i),y=BY(v);if(!st){g.moveTo(x,y);st=true;}else{g.lineTo(x,py);g.lineTo(x,y);}py=y;});g.stroke();g.globalAlpha=1;g.lineWidth=1;
    g.fillStyle='#6c6290';g.textBaseline='top';g.fillText('餘額',x0+pw+6,yB);g.textBaseline='bottom';g.fillText('100',x0+pw+6,yB+12);g.fillText('0',x0+pw+6,yB+hBal);ST.g.bv=bv;}
  // 事件
  if(shEv){const d0=K[0].d0||K[0].d,d1=K[n-1].d;const idxOf=d=>{let j=K.findIndex(q=>q.d>=d);return j<0?(d<=d1?n-1:-1):j;};
    const used=[];g.textBaseline='middle';g.textAlign='center';g.font='bold 11px system-ui,"Noto Sans TC",sans-serif';
    o.ev.forEach(e=>{if(e[0]<d0||e[0]>d1&&e[1]!=='put')return;let i=idxOf(e[0]);if(i<0){if(e[1]!=='put')return;i=n-1;}
      const [ch,col]=EVC[e[1]]||['•','#8a93a0'];let x=X(i),row=0;while(used.some(u=>u.r===row&&Math.abs(u.x-x)<13))row++;used.push({x,r:row});
      const y=top-9+(row?-0:0);if(row>1)return;const yy=row?yM+10:y;
      g.globalAlpha=.32;g.strokeStyle=col;g.setLineDash([2,3]);g.beginPath();g.moveTo(Math.round(x)+.5,yy+6);g.lineTo(Math.round(x)+.5,yV+hVol);g.stroke();g.setLineDash([]);g.globalAlpha=1;
      g.fillStyle='#14181d';g.fillRect(x-7,yy-7,14,14);g.strokeStyle=col;g.globalAlpha=.7;g.strokeRect(x-6.5,yy-6.5,13,13);g.globalAlpha=1;g.fillStyle=col;g.fillText(ch,x,yy+.5);
      ST.g.ev.push({x,y:yy,e});});
    g.textAlign='left';g.font='11px system-ui,"Noto Sans TC",sans-serif';}
  // 十字線
  const hv=ST.hov>=0&&ST.hov<n?ST.hov:n-1,q=K[hv];
  if(ST.hov>=0){const x=Math.round(X(hv))+.5;g.strokeStyle='#3a424d';g.setLineDash([3,3]);g.beginPath();g.moveTo(x,yM);g.lineTo(x,yV+hVol);g.stroke();
    const y=Math.round(Y(q.c))+.5;g.beginPath();g.moveTo(x0,y);g.lineTo(x0+pw,y);g.stroke();g.setLineDash([]);
    g.fillStyle='#232931';g.fillRect(x0+pw+1,y-8,padR-2,16);g.fillStyle='#c3c8cf';g.textBaseline='middle';g.fillText(q.c.toFixed(2),x0+pw+5,y);}
  const pv=hv>0?K[hv-1]:(s0>0?all[s0-1]:null),ch=pv?(q.c/pv.c-1)*100:null,cls=ch==null?'':ch>0?'up':ch<0?'dn':'';
  const mav=M.map(m=>{const v=m.v[s0+hv];return v==null?'':`<span style="color:${m.col}">MA${m.m} ${v.toFixed(2)}</span>`;}).join('');
  const bvv=balAt(o,q.d);
  {const cw=c.parentNode,tw=$('cbh-tw2');if(tw)tw.style.height=Math.max(420,c.offsetTop+c.offsetHeight-cw.offsetTop)+'px';}
  $('cbh-ci').innerHTML=`<span style="color:#d9b660">${ST.per!=='d'&&q.d0&&q.d0!==q.d?fd(q.d0)+'~'+fd(q.d).slice(5):fd(q.d)}</span><span>開 ${f2(q.o)}</span><span>高 <b class="up">${f2(q.h)}</b></span><span>低 <b class="dn">${f2(q.l)}</b></span><span>收 <b class="${cls}">${f2(q.c)}</b></span>`+
    (ch==null?'':`<span class="${cls}">${ch>0?'+':''}${ch.toFixed(2)}</span>`)+`<span>量 ${q.v.toLocaleString()} 張</span>${mav}`+
    (q.s!=null?`<span style="color:#c08a4e">母股 ${f2(q.s)}</span>`:'')+(q.cp?`<span>轉換價 ${(+q.cp).toFixed(2).replace(/\.?0+$/,'')}</span>`:'')+
    (cv[hv]!=null?`<span style="color:#4fc3d9">轉換價值 ${cv[hv].toFixed(2)}</span><span style="color:#d9b44a">溢價率 ${prem[hv].toFixed(1)}</span>`:'')+
    (bvv!=null?`<span style="color:#9f8fd0">餘額 ${bvv.toFixed(1)}</span>`:'');
}
function line(g,pts,col,w,a){g.strokeStyle=col;g.lineWidth=w;g.globalAlpha=a;g.beginPath();let st=false;pts.forEach(p=>{if(!p){st=false;return;}st?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1]);st=true;});g.stroke();g.globalAlpha=1;g.lineWidth=1;}
function sepLine(g,x0,pw,y){g.strokeStyle='#1d2229';g.beginPath();g.moveTo(x0,Math.round(y)+.5);g.lineTo(x0+pw,Math.round(y)+.5);g.stroke();}

// ---------- 起漲統計 ----------
const FL={cb:['CB 價格',''],prem:['溢價率',''],parity:['價內外','母股換算價值 − 100'],pos250:['母股一年位置','0 = 一年最低、100 = 一年最高'],off60:['母股離60日高',''],bias20:['母股月線乖離',''],bal:['轉換餘額',''],age:['發行幾天','']};
async function rise(){
  let d;try{const r=await fetch(BASE+'rise.json',{cache:'no-cache'});if(!r.ok)throw 0;d=await r.json();}catch(e){$('cbh-rs').textContent='統計資料讀不到';return;}
  const rn=d.run||{},g=rn.gain,dp=rn.d2peak;
  $('cbh-rs').textContent=`曾飆破200 的 ${d.n} 檔，起漲那天和平常日子比一比${dp?`；起漲到最高中位數 ${dp.med} 個交易日`:''}`;
  const q=s=>s?`${fmt(s.med)}<span class="dm">${fmt(s.p25)} ~ ${fmt(s.p75)}</span>`:'–';
  const rows=Object.keys(FL).map(k=>`<tr><td class="lb" title="${FL[k][1]}">${FL[k][0]}</td><td class="hi">${q(d.start[k])}</td><td>${q(d.base[k])}</td></tr>`).join('');
  const sh=d.share.map(s=>{const a=s.start,b=s.base,lift=a!=null&&b?a/b:null;return `<tr><td class="lb">${esc(s.cond)}</td><td class="hi">${a==null?'–':a.toFixed(0)}<span class="bar g" style="width:${(a||0)*.6}px"></span></td><td>${b==null?'–':b.toFixed(0)}<span class="bar" style="width:${(b||0)*.6}px"></span></td><td style="color:${lift>=1.5?'#d9b660':lift<=.7?'#6b7380':'#a9b1bb'}">${lift==null?'–':lift.toFixed(1)+' 倍'}</td></tr>`;}).join('');
  const cs=(d.cases||[]).map(x=>`<tr data-id="${x.id}"><td><span class="nm">${esc(x.name)}</span><span class="cd">${x.id}</span></td><td>${fd(x.d)}</td><td>${f2(x.cb)}</td><td>${x.prem==null?'–':x.prem.toFixed(1)}</td><td>${x.pos250==null?'–':x.pos250.toFixed(0)}</td><td class="up">${f2(x.peak)}</td><td>${x.d2peak}</td><td class="up">${x.gain==null?'–':'+'+x.gain.toFixed(0)}</td></tr>`).join('');
  const S=d.stage;let stg='';
  if(S){const P=(o,b)=>o&&o.pct[b]!=null?o.pct[b].toFixed(0):'–';
    const mx=b=>Math.max(...[S.start200,S.peak200].map(o=>o&&o.pct[b]||0));
    stg=`<table><thead><tr><th style="text-align:left">發行後哪個階段</th><th title="已下市 CB 一生裡，每個階段佔的時間">平常時間佔比</th><th>破200 起漲</th><th>破200 最高</th><th>破150 起漲</th><th>破150 最高</th></tr></thead><tbody>`+
      S.bands.map(b=>{const t=S.time[b],a=S.start200&&S.start200.pct[b];const hot=a!=null&&t&&a/t>=1.4;
        return `<tr><td class="lb">${b}</td><td>${t==null?'–':t.toFixed(0)}</td><td class="${hot?'hi':''}">${P(S.start200,b)}<span class="bar g" style="width:${(S.start200&&S.start200.pct[b]||0)*.6}px"></span></td><td>${P(S.peak200,b)}<span class="bar" style="width:${(S.peak200&&S.peak200.pct[b]||0)*.6}px"></span></td><td>${P(S.start150,b)}</td><td>${P(S.peak150,b)}</td></tr>`;}).join('')+
      `<tr><td class="lb" style="color:#5d6570">檔數</td><td></td><td class="dm">${S.start200?S.start200.n:0}</td><td class="dm">${S.peak200?S.peak200.n:0}</td><td class="dm">${S.start150?S.start150.n:0}</td><td class="dm">${S.peak150?S.peak150.n:0}</td></tr></tbody></table>`;
    const L=x=>x?`${fmt(x.med)}<span class="dm">${fmt(x.p25)} ~ ${fmt(x.p75)}</span>`:'–';
    stg+=`<table><thead><tr><th style="text-align:left">破200 的時間點</th><th>中位數（25~75%）</th></tr></thead><tbody>
      <tr><td class="lb">起漲在一生的位置</td><td>${L(S.life_s)}</td></tr><tr><td class="lb">最高在一生的位置</td><td>${L(S.life_p)}</td></tr>
      <tr><td class="lb">發行後第幾天起漲</td><td>${L(S.age_s)}</td></tr><tr><td class="lb">發行後第幾天到最高</td><td>${L(S.age_p)}</td></tr>
      <tr><td class="lb">離可轉換日第幾天起漲</td><td>${L(S.cs_s)}</td></tr>
      <tr><td class="lb">起漲後半年內遇到賣回日</td><td>${S.put180&&S.put180.pct!=null?S.put180.pct.toFixed(0)+'<span class="dm">（'+S.put180.n+' 檔有賣回日）</span>':'–'}</td></tr></tbody></table>`;}
  $('cbh-rb').innerHTML=`<div class="rg">${stg}</div><div class="rg">
    <table><thead><tr><th style="text-align:left">起漲那天</th><th>曾飆破200（中位數 25~75%）</th><th>所有 CB 平常日子</th></tr></thead><tbody>${rows}</tbody></table>
    <table><thead><tr><th style="text-align:left">符合的比例</th><th>起漲那天</th><th>平常日子</th><th>差幾倍</th></tr></thead><tbody>${sh}</tbody></table>
    <div class="rc"><table><thead><tr><th>CB</th><th>起漲日</th><th>起漲價</th><th>溢價率</th><th>母股位置</th><th>最高</th><th>天數</th><th>隔天買到最高</th></tr></thead><tbody>${cs}</tbody></table></div></div>
    <p class="nt" data-fold>起漲日 = 這檔最高收盤往前一年內的收盤低點當底，從底往後最後一天收盤還在底的 1.08 倍以內的那天（真的離開底部、一路漲上去的前一天）；起漲到最高的天數是交易日。「隔天買到最高」= 起漲日隔天開盤買、抱到最高收盤的漲幅；那天一價鎖漲停買不到，就順延到第一天能成交的價。平常日子 = 2009/12 以後所有 CB 每 20 個交易日取一天。階段表：數字是佔幾成（每欄加起來 100），「平常時間佔比」= 已下市 CB 一生裡每個階段佔的時間，起漲的比例明顯高過時間佔比，才代表那個階段特別容易噴；「最後一年」= 離到期一年內（三年期 CB 的第3年就算這格），一生的位置 0 = 發行日、100 = 到期日；階段表只算 2009/12 以後、知道到期日的 CB。破150 = 最高 150~200 之間、已下市的。溢價率、價內外要有轉換價，2009/12 前的 CB 沒有，所以那幾格樣本比較少。這是事後統計，看長相用，不是買賣訊號；起漲日是知道最高點之後才回頭找的，當下看不出來。</p>`;
  $('cbh-rb').querySelectorAll('.rc tr[data-id]').forEach(tr=>tr.addEventListener('click',()=>{load(tr.dataset.id);$('cbh').scrollIntoView({behavior:'smooth',block:'start'});}));
}
const fmt=v=>v==null?'–':Math.abs(v)>=1000?Math.round(v).toLocaleString():Math.abs(v)>=100?v.toFixed(0):v.toFixed(1);

// ---------- 事件與互動 ----------
function bind(el){
  const c=$('cbh-c'),tip=$('cbh-tip');
  c.addEventListener('mousemove',e=>{const R=c.getBoundingClientRect(),x=e.clientX-R.left,y=e.clientY-R.top,G=ST.g;if(!G)return;
    const i=Math.round((x-G.x0)/G.step-.5);ST.hov=i>=0&&i<G.n?i:-1;draw();
    const hit=G.ev.find(p=>Math.abs(p.x-x)<8&&Math.abs(p.y-y)<9);
    if(hit){const [ch,col,lab]=EVC[hit.e[1]]||['','#8a93a0',''];tip.innerHTML=`<em style="color:${col}">${lab}</em>　${fd(hit.e[0])}<br>${esc(hit.e[2])}`;tip.hidden=false;
      const tw=tip.offsetWidth;tip.style.left=Math.min(innerWidth-tw-8,e.clientX+12)+'px';tip.style.top=(e.clientY+14)+'px';}else tip.hidden=true;});
  c.addEventListener('mouseleave',()=>{ST.hov=-1;tip.hidden=true;draw();});
  addEventListener('resize',()=>{if(ST.cur)draw();});
  el.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if(b&&b.dataset.r!=null){ST.rng=+b.dataset.r;LS.set('rng',ST.rng);ST.hov=-1;draw();}
    else if(b&&b.dataset.p){ST.per=b.dataset.p;LS.set('per',ST.per);ST.hov=-1;draw();}
    else if(b&&b.dataset.s){ST.show[b.dataset.s]=!ST.show[b.dataset.s];LS.set('show',ST.show);draw();}
    else if(b&&b.dataset.f){ST.flt=b.dataset.f;LS.set('flt',ST.flt);drawTable();}
    else if(b&&b.id==='cbh-tg'){ST.open=!ST.open;LS.set('open',ST.open);el.toggleAttribute('data-closed',!ST.open);b.textContent=ST.open?'收起走勢圖':'打開走勢圖';if(ST.open&&ST.cur)draw();}
    const th=e.target.closest('#cbh-th th');if(th){const k=th.dataset.k;ST.sort=ST.sort.k===k?{k,d:-ST.sort.d}:{k,d:k==='name'?1:-1};LS.set('sort',ST.sort);drawTable();}
    const tr=e.target.closest('#cbh-tb tr[data-id]');if(tr)load(tr.dataset.id);
    const sg=e.target.closest('#cbh-sug div[data-id]');if(sg){$('cbh-sug').hidden=true;$('cbh-q').value='';pick(sg.dataset.id);}
  });
  const qi=$('cbh-q');
  qi.addEventListener('input',()=>sugg(qi.value));
  qi.addEventListener('keydown',e=>{const box=$('cbh-sug'),it=[...box.querySelectorAll('div[data-id]')];let k=it.findIndex(x=>x.classList.contains('on'));
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!it.length)return;k=(k+(e.key==='ArrowDown'?1:-1)+it.length)%it.length;it.forEach((x,j)=>x.classList.toggle('on',j===k));it[k].scrollIntoView({block:'nearest'});}
    else if(e.key==='Enter'){if(k>=0&&it[k]){box.hidden=true;qi.value='';pick(it[k].dataset.id);}}
    else if(e.key==='Escape'){box.hidden=true;}});
  document.addEventListener('click',e=>{if(!e.target.closest('#cbh .q'))$('cbh-sug').hidden=true;});
}
function pick(id){if(!ST.open){ST.open=true;LS.set('open',true);$('cbh').removeAttribute('data-closed');$('cbh-tg').textContent='收起走勢圖';}load(id);}
window.CBHist={open:id=>{pick(id);$('cbh').scrollIntoView({behavior:'smooth',block:'start'});}};

async function init(){
  const host=document.querySelector(window.CBH_BEFORE||'#p-st');if(!host)return;
  const el=shell(host);bind(el);
  try{const r=await fetch(BASE+'index.json',{cache:'no-cache'});if(!r.ok)throw r.status;ST.idx=await r.json();}
  catch(e){$('cbh-ti').textContent='CB 歷史資料讀不到，稍後重新整理看看';return;}
  ST.idx.rows.forEach(r=>ST.byId[r.id]=r);
  drawTable();
  const h=(location.hash.match(/cbh=(\d+)/)||[])[1],last=LS.get('last',null);
  load(h&&ST.byId[h]?h:last&&ST.byId[last]?last:'30061' in ST.byId?'30061':ST.idx.rows[0].id);
  rise();
}
document.readyState==='loading'?document.addEventListener('DOMContentLoaded',init):init();
})();
