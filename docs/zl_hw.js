/* 金翠榜上方切換：「高勝率」（分點大買後的勝率排行，data/hiwin/hiwin.json）和「飆股手」（短期布局後波段漲 30%／50%／一倍的比例，data/hiwin/fly.json），兩個都是 hiwin.yml 每晚算好。
   只要 HTML 裡有 #tabs 和 #zlSec，這支會自己加兩個按鈕和區塊（排在第一個按鈕「主力排行」後面）。網址加 #hw 或 #fly 直接打開。 */
(function(){
const tabs=document.getElementById('tabs');if(!tabs)return;
const st=document.createElement('style');st.textContent='.more[hidden]{display:none}#flRc tr.out td{opacity:.45}#flRc .oq{font-size:11.5px;color:#7d8794}#flRc th,#flRc td{padding-left:4px;padding-right:4px}#flCn .rco.on{color:#c5ccd6}#flRcHd th.rcs{cursor:pointer;position:relative}#flRcHd th.rcs.on{color:#f3c35b}#flRcHd .rcf{position:absolute;right:0;top:2px;font:inherit;font-size:10px;line-height:12px;background:none;border:0;color:#7d8794;opacity:.35;margin:0;padding:0 1px;cursor:pointer}#flRcHd .ra{position:absolute;right:1px;bottom:3px;font-size:9px;font-style:normal;color:#f3c35b}#flRcHd th:hover .rcf{opacity:1}#flRcHd .rcf.on{color:#f3c35b;opacity:1}#flPop{position:absolute;z-index:50;background:#14181d;border:1px solid #333b45;border-radius:8px;padding:8px 10px;box-shadow:0 6px 18px rgba(0,0,0,.5);font-size:13px;color:#c9d1d9}#flPop .pl{color:#9aa4b0;margin-bottom:5px}#flPop input{font:inherit;font-size:13px;width:90px;background:#0f1216;border:1px solid #333b45;border-radius:6px;color:#d7dde4;padding:3px 7px}#flPop input[type=search]{width:170px}#flPop .pc{font:inherit;font-size:12px;margin-left:8px;background:none;border:1px solid #333b45;border-radius:6px;color:#9aa4b0;padding:2px 8px;cursor:pointer}#flCn .rcx{font:inherit;font-size:12px;margin-left:8px;background:none;border:1px solid #333b45;border-radius:6px;color:#9aa4b0;padding:1px 8px;cursor:pointer}#hwQ,#flQ{font:inherit;font-size:14px;background:#0f1216;border:1px solid #333b45;border-radius:7px;color:var(--ink);padding:4px 10px;width:9.5em;margin-left:auto}#hwQ:focus,#flQ:focus{outline:none;border-color:var(--gold)}\n:is(#hwSec,#flySec) .hbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:0 2px 12px}\n:is(#hwSec,#flySec) .hbar .hl{font-size:14px;color:var(--mute)}\n:is(#hwSec,#flySec) .hbar .hn{font-size:12.5px;color:var(--mute);font-variant-numeric:tabular-nums}\n:is(#hwSec,#flySec) .seg.big button{font-size:14px;padding:4px 16px}\n:is(#hwSec,#flySec) .seg.big button.on{background:#1d1910;color:var(--gold);box-shadow:inset 0 0 0 1px #5a4a22}\n:is(#hwSec,#flySec) td.hz{text-align:left}\n:is(#hwSec,#flySec) .hc{display:inline-block;min-width:2.4em;text-align:right;font-size:12px;color:#5d6672;margin-right:2px}\n:is(#hwSec,#flySec) .hc.y{color:#c5ccd6}.hc.m{color:var(--gold);font-weight:700}.hc.cur{text-decoration:underline;text-underline-offset:3px;text-decoration-color:#5a4a22}\n:is(#hwSec,#flySec) .cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}\n@media(max-width:900px){:is(#hwSec,#flySec) .cards{grid-template-columns:repeat(2,minmax(0,1fr))}}\n:is(#hwSec,#flySec) .card{background:linear-gradient(180deg,var(--pan2),var(--pan));border:1px solid var(--line);border-radius:10px;padding:10px 14px 10px}\n:is(#hwSec,#flySec) .card .lb{font-size:13px;color:var(--mute)}\n:is(#hwSec,#flySec) .card .num{font-size:28px;font-weight:800;line-height:1.15;color:var(--gold);font-variant-numeric:tabular-nums}\n:is(#hwSec,#flySec) .card .num small{font-size:14px;font-weight:500;color:var(--mute);margin-left:6px}\n:is(#hwSec,#flySec) .card .sub{font-size:12.5px;color:var(--mute);font-variant-numeric:tabular-nums;margin-top:2px}\n:is(#hwSec,#flySec) .card .sub b{color:var(--ink);font-weight:600}\n:is(#hwSec,#flySec) details.how{margin-top:12px;background:var(--pan);border:1px solid var(--line);border-radius:10px;padding:0 14px}\n:is(#hwSec,#flySec) details.how summary{cursor:pointer;padding:9px 0;color:var(--gold);font-weight:700;font-size:14.5px}\n:is(#hwSec,#flySec) details.how ol{margin:0 0 12px;padding-left:22px;font-size:13.5px;color:#c5ccd6;line-height:1.85}\n:is(#hwSec,#flySec) details.how b{color:var(--ink)}\n:is(#hwSec,#flySec) .grid2{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:14px;margin-top:14px;align-items:start}\n@media(max-width:1100px){:is(#hwSec,#flySec) .grid2{grid-template-columns:minmax(0,1fr)}}\n:is(#hwSec,#flySec) td.br b{font-weight:700}\n:is(#hwSec,#flySec) td.br .fx{font-size:11px;color:#6c7684;margin-left:5px}\n:is(#hwSec,#flySec) td.br .hi{font-size:11.5px;font-weight:800;color:var(--gold);margin-left:6px}\n:is(#hwSec,#flySec) tbody tr.r{cursor:pointer}\n:is(#hwSec,#flySec) tbody tr.r.open td{background:#191e25}\n:is(#hwSec,#flySec) tr.ex td{background:#101317;padding:6px 10px 10px 3.6em;text-align:left;white-space:normal}\n:is(#hwSec,#flySec) tr.ex table{width:auto;font-size:13px}\n:is(#hwSec,#flySec) tr.ex th{position:static;background:none;cursor:default;font-size:12px;padding:3px 10px 3px 0;text-align:right}\n:is(#hwSec,#flySec) tr.ex th.l{text-align:left}\n:is(#hwSec,#flySec) tr.ex td.e{background:none;border-bottom:1px solid #1a1f26;padding:3px 10px 3px 0;text-align:right;white-space:nowrap}\n:is(#hwSec,#flySec) tr.ex td.e.l{text-align:left}\n:is(#hwSec,#flySec) tr.ex a{color:var(--ink);text-decoration:none}tr.ex a:hover{color:var(--gold)}\n:is(#hwSec,#flySec) .tag{font-size:12px}\n:is(#hwSec,#flySec) .tag.h{color:var(--up)}.tag.l{color:var(--dn)}.tag.k{color:var(--mute)}\n:is(#hwSec,#flySec) .up{color:var(--up)}:is(#hwSec,#flySec) .dn{color:var(--dn)}:is(#hwSec,#flySec) .dim{color:var(--mute)}:is(#hwSec,#flySec) .gd{color:var(--gold);font-weight:700}\n:is(#hwSec,#flySec) tbody tr.r{cursor:pointer}:is(#hwSec,#flySec) tbody tr.r:hover td{background:#1b2027}#hwRc tbody tr,#flRc tbody tr{cursor:pointer}#hwRc tbody tr:hover td,#flRc tbody tr:hover td{background:#1b2027}\n:is(#hwSec,#flySec) .list{margin-top:0}:is(#hwSec,#flySec) .tw{max-height:calc(100vh - 120px)}:is(#hwSec,#flySec) .bar h2{color:var(--gold)}\n.tabs button .ti{width:20px;height:20px;vertical-align:-4px;margin-right:6px;filter:grayscale(1) brightness(.8) contrast(1.05);transition:filter .15s}\n.tabs button:hover .ti,.tabs button.on .ti{filter:drop-shadow(0 0 3px rgba(245,176,65,.55))}\n.tabs button[data-t=fly]:hover .ti,.tabs button[data-t=fly].on .ti{filter:drop-shadow(0 0 3px rgba(255,90,50,.55))}\n:is(#hwSec,#flySec) td.br .gt{font-size:11px;font-weight:600;color:#7d8794;border:1px solid #3a414b;border-radius:4px;padding:0 4px;margin-left:6px;cursor:help}\n#flySec td.br .fl{font-size:11.5px;font-weight:800;color:var(--up);margin-left:6px}\n:is(#hwSec,#flySec) .upd2{font-size:12.5px;color:var(--mute);margin:-6px 2px 10px}\n:is(#hwSec,#flySec) tr.ex a.jd{text-decoration:underline dotted;text-underline-offset:3px;text-decoration-color:#5d6672}';document.head.appendChild(st);
const mk=(t,ic,lb)=>{const b=document.createElement('button');b.dataset.t=t;b.innerHTML=`<img class="ti" src="img/${ic}.png" alt="" width="20" height="20">${lb}`;return b};
const btn=mk('hw','ic_hiwin','高勝率'),btn2=mk('fly','ic_fly','飆股手');
const first=tabs.querySelector('button');first.after(btn);btn.after(btn2);
const NOHW=true;btn.hidden=true;   // 12-20 上線：拿掉高勝率頁籤（舊版 zl_hw_prezhan.js）
const sec=document.createElement('div');sec.id='hwSec';sec.hidden=true;sec.innerHTML='<div class="hbar"><span class="hl">週期</span><div class="seg big" id="hwSegP"></div><span class="hn" id="hwHn"></span></div>\n  <div class="hn upd2" id="hwUpd"></div>\n  <div class="cards" id="hwCards"></div>\n\n  <details class="how"><summary>怎麼算的</summary><ol id="hwHow"></ol></details>\n\n  <div class="grid2">\n    <section class="list">\n      <div class="bar">\n        <h2>分點勝率排行</h2><span class="n" id="hwRn"></span>\n        <div class="seg" id="hwSegF"><button data-f="br" class="on">只看分點</button><button data-f="all">含外資・總公司</button></div>\n        <div class="seg" id="hwSegH"><button data-h="" class="on">全部</button><button data-h="1">只看高勝率</button></div>\n        <input id="hwQ" type="search" placeholder="找分點" aria-label="找分點">\n      </div>\n      <div class="tw"><table id="hwRk"><thead></thead><tbody></tbody></table></div>\n      <button class="more" id="hwMore" hidden>再顯示 50 個</button>\n    </section>\n\n    <section class="list">\n      <div class="bar"><h2>最近 20 天高勝率分點買進</h2><span class="n" id="hwCn"></span></div>\n      <div class="tw"><table id="hwRc"><thead><tr><th class="l nos">日期</th><th class="l nos">股票</th><th class="l nos">分點</th><th class="nos">買超<small>張</small></th><th class="nos">進場價</th><th class="nos">至今<small>漲跌</small></th><th class="nos">分點勝率<small id="hwRcH">1月</small></th></tr></thead><tbody></tbody></table></div>\n    </section>\n  </div>\n  <p class="note">這裡選的週期也會用在各頁股名旁的「高」標籤（同一台裝置記得住）。分點資料還在往前補（目標 3 年），補完會重算一次，排名會變。進場價用大買當天收盤價估，不是分點真正成本。</p>\n';
const sec2=document.createElement('div');sec2.id='flySec';sec2.hidden=true;sec2.innerHTML='<div class="hbar"><span class="hl">波段</span><div class="seg big" id="flSegP"></div><span class="hn" id="flHn"></span></div>\n  <div class="hn upd2" id="flUpd"></div>\n  <div class="cards" id="flCards"></div>\n  <details class="how"><summary>怎麼算的</summary><ol id="flHow"></ol></details>\n  <div class="grid2">\n    <section class="list">\n      <div class="bar">\n        <h2>分點大噴率排行</h2><span class="n" id="flRn"></span>\n        <div class="seg" id="flSegF"><button data-f="br" class="on">只看分點</button><button data-f="all">含外資・總公司</button></div>\n        <div class="seg" id="flSegH"><button data-h="" class="on">全部</button><button data-h="1">只看飆股手</button></div>\n        <input id="flQ" type="search" placeholder="找分點" aria-label="找分點">\n      </div>\n      <div class="tw"><table id="flRk"><thead></thead><tbody></tbody></table></div>\n      <button class="more" id="flMore" hidden>再顯示 50 個</button>\n    </section>\n    <section class="list">\n      <div class="bar"><h2>最近 20 天飆股手布局</h2><span class="n" id="flCn"></span></div>\n      <div class="tw"><table id="flRc"><thead id="flRcHd"><tr><th class="l nos">日期</th><th class="l nos">股票</th><th class="l nos">分點</th><th class="nos">布局<small>張</small></th><th class="nos">布局均價</th><th class="nos">至今<small>漲跌</small></th><th class="nos">大噴率<small id="flRcH">1月</small></th></tr></thead><tbody></tbody></table></div>\n    </section>\n  </div>\n  <p class="note">大噴是少數事件：就算是排第一的分點，大多數布局也不會漲到 30%，這裡看的是它比一般分點多出多少機會。分點資料還在往前補（目標 3 年），補完會重算，排名會變。布局均價用買超那幾天的收盤價估，不是分點真正成本。</p>\n';
document.getElementById('zlSec').after(sec);sec.after(sec2);
const mine={hw:[btn,sec,()=>start()],fly:[btn2,sec2,()=>startFly()]},started={};
function show(t){const m=mine[t];if(!m)return;
  tabs.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b===m[0]));
  ['zlSec','geoSec','hwSec','flySec'].forEach(id=>{const e=document.getElementById(id);if(e)e.hidden=(e!==m[1]);});
  localStorage.setItem('zl_tab',t);if(!started[t]){started[t]=true;m[2]();}}
btn.addEventListener('click',()=>show('hw'));btn2.addEventListener('click',()=>show('fly'));
tabs.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||mine[b.dataset.t])return;sec.hidden=true;sec2.hidden=true;localStorage.setItem('zl_tab',b.dataset.t);
  const z=document.getElementById('zlSec');if(b.dataset.t==='zl'&&z){z.hidden=false;tabs.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));}});
const BASE=location.search.includes('local')?'../data/':'https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/';
function start(){



let D,rows=[],shown=50,sortK='lo',asc=false,flt='br',onlyHi=false,q='',H=20,HI=2;
const COLS=[
  ['rk','#','rk'],['b','分點','l'],['n','筆數'],['k','檔數'],
  ['w','勝率'],['r','平均報酬'],['x','超額報酬','','減大盤'],['hs','低買高賣','','期內賣在買價上'],['lo','信心下限','','勝率'],['hz','各週期勝率','l nos','5日 10日 1月 3月 半年']];
const f1=v=>v==null?'—':(+v).toFixed(1), f2=v=>v==null?'—':(v>0?'+':'')+(+v).toFixed(2);
const rc=v=>v==null?'dim':v>0?'up':v<0?'dn':'dim';
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const HL=h=>(D.HN||{})[h]||h+'日';
function winCls(v){const b=D.base[H].w;return v==null?'dim':v>=60?'gd':v<b?'dim':''}

fetch(BASE+(location.search.includes('pre')?'hiwin_pre/':'hiwin/')+'hiwin.json?t='+Date.now(),{cache:'no-cache'}).then(r=>r.json()).then(d=>{D=d;init()}).catch(e=>{document.getElementById('hwUpd').textContent='讀不到資料';});

function init(){
  const saved=+localStorage.getItem('hiwin_h');H=D.H.includes(saved)?saved:(D.H.includes(20)?20:D.H[0]);
  document.getElementById('hwUpd').textContent=`分點資料 ${D.range[0]} ～ ${D.range[1]}（${D.days} 天）・算好 ${D.updated}`;
  const sp=document.getElementById('hwSegP');
  sp.innerHTML=D.H.map(h=>`<button data-h="${h}">${HL(h)}</button>`).join('');
  seg('hwSegP',b=>{H=+b.dataset.h;localStorage.setItem('hiwin_h',H);shown=50;setH()});
  const th=document.querySelector('#hwRk thead');
  th.onclick=e=>{const t=e.target.closest('th');if(!t||t.classList.contains('nos'))return;const k=t.dataset.k;if(k===sortK)asc=!asc;else{sortK=k;asc=(k==='b'||k==='rk')}shown=50;draw()};
  seg('hwSegF',b=>{flt=b.dataset.f;shown=50;draw()});
  seg('hwSegH',b=>{onlyHi=!!b.dataset.h;shown=50;draw()});
  document.getElementById('hwQ').oninput=e=>{q=e.target.value.trim();shown=50;draw()};
  document.getElementById('hwMore').onclick=()=>{shown+=50;draw()};
  document.querySelector('#hwRk tbody').onclick=e=>{const tr=e.target.closest('tr.r');if(tr)toggle(tr)};
  setH();
}
function setH(){
  HI=D.H.indexOf(H);
  document.querySelectorAll('#hwSegP button').forEach(x=>x.classList.toggle('on',+x.dataset.h===H));
  const b=D.base[H],v=D.valid[H],ru=D.rule,L=HL(H);
  document.getElementById('hwHn').textContent=`${L}＝大買後第 ${H} 個交易日；有完整${L}結果的大買到 ${b.end||'—'}`;
  // 每個分點：這個週期的數字，排名
  rows=D.br.map(a=>{const p=a[2+HI];return p?{b:a[0],dt:(D.dt||[]).includes(a[0]),fx:a[1],n:p[0],k:p[1],w:p[2],r:p[3],x:p[4],hs:p[5],lo:p[6],all:a.slice(2)}:null}).filter(Boolean);
  rows.sort((a,b)=>b.lo-a.lo||b.r-a.r).forEach((x,i)=>x.rk=i+1);
  document.getElementById('hwCards').innerHTML=
   card(`有${L}結果的大買`,b.n.toLocaleString(),'筆',`總共 <b>${ru.events.toLocaleString()}</b> 筆大買・${D.days} 個交易日`)+
   card('全部大買的平均',f1(b.w),`${L}勝率`,`平均${L}報酬 <b class="${rc(b.r)}">${f2(b.r)}</b>`)+
   card('高勝率分點',D.high[H],'個',`排名 <b>${D.ranked[H]}</b> 個（至少 ${ru.min_n} 筆、${ru.min_stocks} 檔）・信心下限 ≥ ${ru.high_lo}`)+
   card('驗證：前半選、後半看',!v||v.w==null?'—':f1(v.w),`${L}勝率`,!v?'資料還不夠長':v.w==null?`前半段挑不出達標的分點，資料補滿 3 年後再看`:`前半選出 <b>${v.picked}</b> 個，後半 ${v.n} 筆・同期平均 <b>${f1(v.base_w)}</b>`);
  document.getElementById('hwHow').innerHTML=[
   `<b>大買</b>：某分點某天在某檔的買超張數 ≥ 該股前 20 日平均量的 ${ru.ratio*100}%，而且買超金額 ≥ ${ru.value/1e4} 萬。同一分點同一檔 ${ru.gap} 個交易日內只算第一次（連買好幾天算同一波）。`,
   `<b>報酬</b>：用大買當天收盤價當進場價，看第 ${H} 個交易日（${L}）的收盤；如果分點在這之前已經賣掉買進量的一半，改用它賣出那幾天的收盤均價，賣掉後的漲跌不算它的。<b>勝率</b>＝漲的筆數比例。<b>超額</b>＝同期間減掉加權（上櫃減櫃買）。週期可以在上面切換：5日、10日、1月（20 天）、3月（60 天）、半年（120 天）。`,
   `<b>低買高賣</b>：${L}內，這個分點在賣超前 15 裡賣掉買進量的一半，賣出那幾天的收盤均價比進場價高的比例（還沒賣到一半的算抱著）。`,
   `<b>排名</b>：每個週期各自用勝率的 95% 信心下限排，筆數少的會被往下拉，避免只買幾次剛好都漲的分點排前面。至少 ${ru.min_n} 筆、${ru.min_stocks} 檔不同股票才排名。信心下限 ≥ ${ru.high_lo} 算高勝率（全部大買平均是 ${f1(b.w)}）。`,
   !v||v.w==null?`<b>驗證</b>：${L}的資料還不夠長，前半段挑不出達標的分點，等 3 年資料補完再驗證。`:`<b>驗證</b>：只用 ${v.split} 以前的資料選出 ${v.picked} 個高勝率分點，在之後沒用來選的資料裡，它們大買 ${v.n} 筆，${L}勝率 ${f1(v.w)}、平均 ${f2(v.r)}；同期間全部大買是 ${f1(v.base_w)}、${f2(v.base_r)}。`,
   `<b>隔日衝</b>：至少 ${ru.dt_min||5} 筆、一半以上在 ${ru.dt_days||6} 個交易日內就賣掉一半的分點（隔日衝、短進短出），排名照列，但不算高勝率、不標「高」。`,
   `<b>外資・總公司</b>：名稱沒有「-」的（例如摩根大通、元大證券），是很多客戶加在一起，不是單一分點，預設不看。`
  ].map(s=>`<li>${s}</li>`).join('');
  document.querySelector('#hwRk thead').innerHTML='<tr>'+COLS.map(c=>{const sub=c[3]||(['w','r','lo'].includes(c[0])?L:'');return `<th data-k="${c[0]}" class="${c[2]||''}">${c[1]}${sub?`<small>${sub}</small>`:''}</th>`}).join('')+'</tr>';
  document.getElementById('hwRcH').textContent=L;
  draw();drawRecent();
}
function card(lb,num,unit,sub){return `<div class="card"><div class="lb">${lb}</div><div class="num">${num}<small>${unit}</small></div><div class="sub">${sub}</div></div>`}
function seg(id,fn){const el=document.getElementById(id);el.onclick=e=>{const b=e.target.closest('button');if(!b)return;el.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));fn(b)}}
function list(){
  let r=rows.filter(x=>(flt==='all'||!x.fx)&&(!onlyHi||(x.lo>=D.rule.high_lo&&!x.dt))&&(!q||x.b.includes(q)));
  r.sort((a,b)=>{let x=a[sortK],y=b[sortK];if(x==null)return 1;if(y==null)return -1;const c=typeof x==='string'?x.localeCompare(y,'zh-Hant'):x-y;return asc?c:-c});
  return r;
}
function hz(all,dt){return all.map((p,i)=>`<span class="hc${p?(p[6]>=D.rule.high_lo&&!dt?' m':' y'):''}${i===HI?' cur':''}" title="${HL(D.H[i])}${p?`：勝率 ${f1(p[2])}，${p[0]} 筆，信心下限 ${f1(p[6])}`:'：筆數不夠，沒排名'}">${p?Math.round(p[2]):'—'}</span>`).join('')}
function draw(){
  const r=list(),tb=document.querySelector('#hwRk tbody'),hl=D.rule.high_lo;
  document.getElementById('hwRn').textContent=`${r.length} 個`;
  document.querySelectorAll('#hwRk th').forEach(t=>{t.classList.toggle('s',t.dataset.k===sortK);t.classList.toggle('asc',t.dataset.k===sortK&&asc)});
  tb.innerHTML=r.length?r.slice(0,shown).map(x=>`<tr class="r" data-b="${esc(x.b)}" tabindex="0">
   <td class="rk">${x.rk}</td>
   <td class="l br"><b>${esc(x.b)}</b>${x.lo>=hl&&!x.dt?'<span class="hi">高</span>':''}${x.dt&&!x.fx?'<span class="gt" title="隔日衝：大部分在 6 個交易日內就賣掉一半，短進短出，不算高勝率">隔</span>':''}${x.fx?'<span class="fx">外資/總公司</span>':''}</td>
   <td>${x.n}</td><td class="cd">${x.k}</td>
   <td class="${winCls(x.w)}">${f1(x.w)}</td>
   <td class="${rc(x.r)}">${f2(x.r)}</td>
   <td class="${rc(x.x)}">${f2(x.x)}</td>
   <td class="${x.hs>=60?'gd':''}">${f1(x.hs)}</td>
   <td class="${x.lo>=hl&&!x.dt?'gd':'dim'}">${f1(x.lo)}</td>
   <td class="hz">${hz(x.all,x.dt)}</td></tr>`).join(''):'<tr><td colspan="10" class="empty">沒有符合的分點</td></tr>';
  document.getElementById('hwMore').hidden=r.length<=shown;
}
function toggle(tr){
  const nx=tr.nextElementSibling;
  if(nx&&nx.classList.contains('ex')){nx.remove();tr.classList.remove('open');return}
  const ex=(D.examples||{})[tr.dataset.b]||[],nh=D.H.length;
  const row=document.createElement('tr');row.className='ex';
  row.innerHTML=`<td colspan="10">${ex.length?`<table><thead><tr><th class="l">日期</th><th class="l">股票</th><th>買超張</th><th>進場價</th>${D.H.map(h=>`<th>${HL(h)}</th>`).join('')}<th class="l">賣一半</th></tr></thead><tbody>${
    ex.map(e=>{const sd=e[5+nh],sp=e[6+nh];const sv=sd==null?'<span class="tag k">還沒賣一半</span>':`<span class="tag ${sp>e[4]?'h':'l'}">第 ${sd} 天・${sp}</span>`;
      return `<tr><td class="e l"><a class="jd" href="./#${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(tr.dataset.b)}" target="_blank" rel="noopener" title="在潛龍鏡打開，選取這天、勾選這個分點">${e[0]}</a></td><td class="e l"><a href="./#${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(tr.dataset.b)}" target="_blank" rel="noopener">${e[1]} ${esc(e[2])}</a></td><td class="e">${e[3].toLocaleString()}</td><td class="e">${e[4]}</td>${D.H.map((h,i)=>`<td class="e ${rc(e[5+i])}">${f1(e[5+i])}</td>`).join('')}<td class="e l">${sv}</td></tr>`}).join('')
  }</tbody></table>`:'<span class="dim">沒有範例</span>'}<div class="dim" style="font-size:12px;margin-top:4px">點日期在潛龍鏡打開那天、勾好這個分點。最近 8 筆大買，各週期的報酬（— 是還沒到那一天；已經賣掉一半的週期，用它的賣出均價算）。賣一半＝大買後第幾天賣掉買進量的一半、那時的賣出均價，紅色＝賣在進場價以上。</div></td>`;
  tr.after(row);tr.classList.add('open');
}
function drawRecent(){
  const all=D.recent||[],tb=document.querySelector('#hwRc tbody'),by={};
  D.br.forEach(a=>by[a[0]]=a[2+HI]);
  const r=all.filter(e=>e[7].includes(H));
  document.getElementById('hwCn').textContent=`${r.length} 筆`;
  tb.innerHTML=r.length?r.map(e=>{const p=by[e[3]];return `<tr data-s="${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(e[3])}"><td class="l cd">${e[0].slice(5)}</td><td class="l"><b>${e[1]}</b> ${esc(e[2])}${window.Z4?Z4.tag(e[1]):''}</td><td class="l">${esc(e[3])}</td><td>${e[4].toLocaleString()}</td><td class="cd">${e[5]}</td><td class="${rc(e[6])}">${f1(e[6])}</td><td class="${p?winCls(p[2]):'dim'}">${p?f1(p[2]):'—'}<span class="dim" style="font-size:11.5px"> /${p?p[0]:0}筆</span></td></tr>`}).join(''):`<tr><td colspan="7" class="empty">最近 20 天沒有${HL(H)}高勝率分點大買</td></tr>`;
  tb.onclick=e=>{const tr=e.target.closest('tr[data-s]');if(tr)window.open('./#'+tr.dataset.s,'_blank','noopener')};
}

}
function startFly(){
const BASE=location.search.includes('local')?'../data/':'https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/';
let D,rows=[],shown=50,sortK='lo',asc=false,flt='br',onlyHi=false,q='',H=20,HI=0,BR=0;
const COLS=[
  ['rk','#','rk'],['b','分點','l'],['n','布局','','筆'],['k','檔數'],
  ['r30','漲30%','','比例'],['r50','漲50%','','比例'],['r100','漲一倍','','比例'],['med','最高漲幅','','中位數'],['tp','幾天到頂','','中位數'],['hs','高檔賣','','賣在 +20% 上'],['lo','信心下限','','漲30%']];
const f1=v=>v==null?'—':(+v).toFixed(1), f2=v=>v==null?'—':(v>0?'+':'')+(+v).toFixed(1);
const rc=v=>v==null?'dim':v>0?'up':v<0?'dn':'dim';
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const HL=h=>(D.HN||{})[h]||h+'日';
const isFly=lo=>lo!=null&&lo>=BR*D.rule.mult;

fetch(BASE+(location.search.includes('pre')?'hiwin_pre/':'hiwin/')+'fly.json?t='+Date.now(),{cache:'no-cache'}).then(r=>r.json()).then(d=>{D=d;init()}).catch(e=>{document.getElementById('flUpd').textContent='讀不到資料';});

function init(){
  const saved=+localStorage.getItem('fly_h');H=D.H.includes(saved)?saved:D.H[0];
  document.getElementById('flUpd').textContent=`分點資料 ${D.range[0]} ～ ${D.range[1]}（${D.days} 天）・算好 ${D.updated}`;
  document.getElementById('flSegP').innerHTML=D.H.map(h=>`<button data-h="${h}">${HL(h)}</button>`).join('');
  seg('flSegP',b=>{H=+b.dataset.h;localStorage.setItem('fly_h',H);shown=50;setH()});
  document.querySelector('#flRk thead').onclick=e=>{const t=e.target.closest('th');if(!t||t.classList.contains('nos'))return;const k=t.dataset.k;if(k===sortK)asc=!asc;else{sortK=k;asc=(k==='b'||k==='rk'||k==='tp')}shown=50;draw()};
  seg('flSegF',b=>{flt=b.dataset.f;shown=50;draw()});
  seg('flSegH',b=>{onlyHi=!!b.dataset.h;shown=50;draw()});
  document.getElementById('flQ').oninput=e=>{q=e.target.value.trim();shown=50;draw()};
  document.getElementById('flMore').onclick=()=>{shown+=50;draw()};
  document.querySelector('#flRk tbody').onclick=e=>{const tr=e.target.closest('tr.r');if(tr)toggle(tr)};
  setH();
}
function setH(){
  HI=D.H.indexOf(H);
  document.querySelectorAll('#flSegP button').forEach(x=>x.classList.toggle('on',+x.dataset.h===H));
  const b=D.base[H],v=D.valid[H],ru=D.rule,L=HL(H);BR=b.r30;
  document.getElementById('flHn').textContent=`${L}＝第一次大買後 ${H} 個交易日內、分點還抱著時的最高收盤；有完整${L}結果的布局到 ${b.end||'—'}`;
  rows=D.br.map(a=>{const p=a[2+HI];return p?{b:a[0],dt:(D.dt||[]).includes(a[0]),fx:a[1],n:p[0],k:p[1],r30:p[2],r50:p[3],r100:p[4],med:p[5],tp:p[6],hs:p[7],lo:p[8]}:null}).filter(Boolean);
  rows.sort((a,b)=>b.lo-a.lo||b.r50-a.r50).forEach((x,i)=>x.rk=i+1);
  const mult=ru.mult;
  document.getElementById('flCards').innerHTML=
   card(`有${L}結果的布局`,b.n.toLocaleString(),'筆',`總共 <b>${ru.events.toLocaleString()}</b> 筆布局・${D.days} 個交易日`)+
   card('全部布局的大噴率',f1(b.r30),`漲30%`,`漲50% <b>${f1(b.r50)}</b>・漲一倍 <b>${f1(b.r100)}</b>`)+
   card('飆股手',D.fly[H],'個',`排名 <b>${D.ranked[H]}</b> 個（至少 ${ru.min_n} 筆、${ru.min_stocks} 檔）・信心下限 ≥ 平均 × ${mult}`)+
   card('驗證：前半選、後半看',!v||v.r==null?'—':f1(v.r),'漲30%',!v||v.r==null?'前半段挑不出達標的分點':`前半選出 <b>${v.picked}</b> 個，後半 ${v.n} 筆・同期平均 <b>${f1(v.base_r)}</b>`);
  document.getElementById('flHow').innerHTML=[
   `<b>布局</b>：某分點在某檔第一次「大買」（買超 ≥ 前 20 日均量 ${ru.ratio*100}% 而且 ≥ ${ru.value/1e4} 萬）起算 ${ru.w} 個交易日，這段裡它在前 15 大的買超合計＝布局張數，買超那幾天收盤價依張數加權＝布局均價。同一分點同一檔，布局結束前不再算新的一筆。`,
   `<b>最高漲幅</b>：布局均價到第一次大買後 ${H} 個交易日（${L}）內的最高收盤價，而且只算到這個分點賣掉布局張數一半那天為止，賣掉之後的漲幅不算它的。<b>大噴率</b>＝最高漲幅 ≥ 30 的比例，也列出 ≥ 50、≥ 100（漲一倍）的比例。<b>幾天到頂</b>＝第幾天出現那個最高收盤。`,
   `<b>高檔賣</b>：${L}內，這個分點賣掉布局張數的一半，賣出那幾天的收盤均價 ≥ 布局均價 × 1.2 的比例。`,
   `<b>排名</b>：用漲30% 比例的 95% 信心下限排，筆數少的會被往下拉。至少 ${ru.min_n} 筆、${ru.min_stocks} 檔不同股票才排名。信心下限 ≥ 全部布局平均（${f1(b.r30)}）× ${mult} 算<b>飆股手</b>。`,
   !v||v.r==null?`<b>驗證</b>：${L}的前半段挑不出達標的分點，等 3 年資料補完再驗證。`:`<b>驗證</b>：只用 ${v.split} 以前的資料選出 ${v.picked} 個分點，之後沒拿來選的資料裡，它們布局 ${v.n} 筆，漲30% 的比例 ${f1(v.r)}，大噴的股票有 ${v.stocks} 檔；同期間全部布局是 ${f1(v.base_r)}。`,
   `<b>隔日衝</b>：至少 ${ru.dt_min||5} 筆、一半以上在 ${ru.dt_days||6} 個交易日內就賣掉一半的分點（隔日衝、短進短出），排名照列，但不算飆股手、不標「飆」。`,
   `<b>外資・總公司</b>：名稱沒有「-」的是很多客戶加在一起，預設不看。`
  ].map(s=>`<li>${s}</li>`).join('');
  document.querySelector('#flRk thead').innerHTML='<tr>'+COLS.map(c=>`<th data-k="${c[0]}" class="${c[2]||''}">${c[1]}${c[3]?`<small>${c[3]}</small>`:''}</th>`).join('')+'</tr>';
  document.getElementById('flRcH').textContent=L+' 漲30%';
  draw();drawRecent();
}
function card(lb,num,unit,sub){return `<div class="card"><div class="lb">${lb}</div><div class="num">${num}<small>${unit}</small></div><div class="sub">${sub}</div></div>`}
function seg(id,fn){const el=document.getElementById(id);el.onclick=e=>{const b=e.target.closest('button');if(!b)return;el.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));fn(b)}}
function list(){
  let r=rows.filter(x=>(flt==='all'||!x.fx)&&(!onlyHi||(isFly(x.lo)&&!x.dt))&&(!q||x.b.includes(q)));
  r.sort((a,b)=>{let x=a[sortK],y=b[sortK];if(x==null)return 1;if(y==null)return -1;const c=typeof x==='string'?x.localeCompare(y,'zh-Hant'):x-y;return asc?c:-c});
  return r;
}
const rCls=v=>v==null?'dim':v>=BR*2?'gd':v<BR?'dim':'';
function draw(){
  const r=list(),tb=document.querySelector('#flRk tbody');
  document.getElementById('flRn').textContent=`${r.length} 個`;
  document.querySelectorAll('#flRk th').forEach(t=>{t.classList.toggle('s',t.dataset.k===sortK);t.classList.toggle('asc',t.dataset.k===sortK&&asc)});
  tb.innerHTML=r.length?r.slice(0,shown).map(x=>`<tr class="r" data-b="${esc(x.b)}" tabindex="0">
   <td class="rk">${x.rk}</td>
   <td class="l br"><b>${esc(x.b)}</b>${isFly(x.lo)&&!x.dt?'<span class="fl">飆</span>':''}${x.dt&&!x.fx?'<span class="gt" title="隔日衝：大部分在 6 個交易日內就賣掉一半，短進短出，不算飆股手">隔</span>':''}${x.fx?'<span class="fx">外資/總公司</span>':''}</td>
   <td>${x.n}</td><td class="cd">${x.k}</td>
   <td class="${rCls(x.r30)}">${f1(x.r30)}</td><td class="${x.r50?'':'dim'}">${f1(x.r50)}</td><td class="${x.r100?'':'dim'}">${f1(x.r100)}</td>
   <td class="${rc(x.med)}">${f2(x.med)}</td><td class="cd">${x.tp??'—'}</td>
   <td class="${x.hs>=30?'gd':''}">${f1(x.hs)}</td>
   <td class="${isFly(x.lo)&&!x.dt?'gd':'dim'}">${f1(x.lo)}</td></tr>`).join(''):'<tr><td colspan="11" class="empty">沒有符合的分點</td></tr>';
  document.getElementById('flMore').hidden=r.length<=shown;
}
function toggle(tr){
  const nx=tr.nextElementSibling;
  if(nx&&nx.classList.contains('ex')){nx.remove();tr.classList.remove('open');return}
  const ex=(D.examples||{})[tr.dataset.b]||[],nh=D.H.length;
  const row=document.createElement('tr');row.className='ex';
  row.innerHTML=`<td colspan="11">${ex.length?`<table><thead><tr><th class="l">布局日</th><th class="l">股票</th><th>布局張</th><th>均價</th><th>買幾天</th>${D.H.map(h=>`<th>${HL(h)}最高</th>`).join('')}<th class="l">賣一半</th></tr></thead><tbody>${
    ex.map(e=>{const sd=e[6+nh],sp=e[7+nh];const sv=sd==null?'<span class="tag k">還沒賣一半</span>':`<span class="tag ${sp>e[4]?'h':'l'}">第 ${sd} 天・${sp}</span>`;
      return `<tr><td class="e l"><a class="jd" href="./#${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(tr.dataset.b)}" target="_blank" rel="noopener" title="在潛龍鏡打開，選取這天、勾選這個分點">${e[0]}</a></td><td class="e l"><a href="./#${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(tr.dataset.b)}" target="_blank" rel="noopener">${e[1]} ${esc(e[2])}</a></td><td class="e">${e[3].toLocaleString()}</td><td class="e">${e[4]}</td><td class="e cd">${e[5]}</td>${D.H.map((h,i)=>`<td class="e ${rc(e[6+i])}">${f2(e[6+i])}</td>`).join('')}<td class="e l">${sv}</td></tr>`}).join('')
  }</tbody></table>`:'<span class="dim">沒有範例</span>'}<div class="dim" style="font-size:12px;margin-top:4px">點日期在潛龍鏡打開那天、勾好這個分點。這個分點漲最多的 8 筆布局：布局均價到各波段內、分點賣掉一半之前的最高收盤漲幅（— 是還沒到那一天）。賣一半＝第一次大買後第幾天賣掉布局張數的一半、那時的賣出均價。</div></td>`;
  tr.after(row);tr.classList.add('open');
}
// 「最近 20 天飆股手布局」：點欄名排序（再點反過來、第三次回預設），欄名旁 ▾ 篩選（記在這台裝置）
const RC=[['d','日期','t',e=>e[0]],['s','股票','t',e=>e[1]+' '+e[2]],['b','分點','t',e=>e[3]],['lot','布局張','n',e=>e[4]],['px','布局均價','n',e=>+e[5]],['inv','現在庫存','n',e=>e[8]??null],['chg','至今漲跌','n',e=>e[6]],['hit','大噴率','n',(e,p)=>p?p[2]:null]];
let RS={k:null,d:-1},RF={},SO=localStorage.getItem('fl_rc_out')==='1';try{RF=JSON.parse(localStorage.getItem('fl_rc_f')||'{}')||{}}catch(e){RF={}}
const rcSave=()=>{try{localStorage.setItem('fl_rc_f',JSON.stringify(RF))}catch(e){}};
const rcOn=k=>{const f=RF[k];return !!f&&(f.v||f.min!==''&&f.min!=null||f.max!==''&&f.max!=null)};
function rcHead(){const h=document.getElementById('flRcHd');if(!h)return;const sub={lot:'張',inv:'張',chg:'漲跌',hit:document.getElementById('flRcH')?document.getElementById('flRcH').textContent:''};
  h.innerHTML='<tr>'+RC.map(c=>{const on=RS.k===c[0],l=c[2]==='t'&&c[0]!=='lot';return `<th class="${l?'l ':''}nos rcs${on?' on':''}" data-rk="${c[0]}">${c[0]==='lot'?'布局':c[0]==='px'?'均價':c[0]==='inv'?'庫存':c[0]==='chg'?'至今':c[1]}${on?`<i class="ra">${RS.d<0?'▼':'▲'}</i>`:''}<button type="button" class="rcf${rcOn(c[0])?' on':''}" data-rf="${c[0]}" title="篩選${c[1]}">▾</button>${sub[c[0]]?`<small${c[0]==='hit'?' id="flRcH"':''}>${sub[c[0]]}</small>`:''}</th>`}).join('')+'</tr>'}
function rcPass(e,p){for(const c of RC){const f=RF[c[0]];if(!f)continue;const v=c[3](e,p);
  if(c[2]==='t'){if(f.v&&!String(v).toLowerCase().includes(String(f.v).toLowerCase()))return false}
  else{if(f.min!==''&&f.min!=null&&!(v!=null&&v>=+f.min))return false;if(f.max!==''&&f.max!=null&&!(v!=null&&v<=+f.max))return false}}return true}
function rcPop(k,btn){let pp=document.getElementById('flPop');if(pp&&pp.dataset.k===k){pp.remove();return}if(pp)pp.remove();
  const c=RC.find(x=>x[0]===k),f=RF[k]||{};pp=document.createElement('div');pp.id='flPop';pp.dataset.k=k;
  pp.innerHTML=c[2]==='t'?`<div class="pl">${c[1]}包含</div><input data-v="v" type="search" value="${esc(f.v||'')}" placeholder="${k==='d'?'例如 12/21':k==='s'?'代號或名稱':'分點名稱'}">`
    :`<div class="pl">${c[1]}</div><input data-v="min" type="number" step="any" value="${f.min??''}" placeholder="最小"><span class="dim"> ～ </span><input data-v="max" type="number" step="any" value="${f.max??''}" placeholder="最大">`;
  pp.innerHTML+=`<button type="button" class="pc">清除</button>`;document.body.appendChild(pp);
  const r=btn.getBoundingClientRect();pp.style.left=Math.min(r.left+scrollX,innerWidth-230)+'px';pp.style.top=(r.bottom+scrollY+4)+'px';
  pp.oninput=ev=>{const t=ev.target;if(!t.dataset.v)return;RF[k]=Object.assign(RF[k]||{},{[t.dataset.v]:t.value});if(!rcOn(k))delete RF[k];rcSave();drawRecent(1)};
  pp.querySelector('.pc').onclick=()=>{delete RF[k];rcSave();pp.remove();drawRecent()};
  const i=pp.querySelector('input');if(i)i.focus()}
document.addEventListener('click',e=>{const pp=document.getElementById('flPop');if(pp&&!e.target.closest('#flPop')&&!e.target.closest('.rcf'))pp.remove()});
function drawRecent(keep){
  const all=D.recent||[],tb=document.querySelector('#flRc tbody'),by={};
  D.br.forEach(a=>by[a[0]]=a[2+HI]);
  const rh=all.filter(e=>e[7].includes(H)),no=rh.filter(e=>e[9]).length,r0=SO?rh:rh.filter(e=>!e[9]),r=r0.filter(e=>rcPass(e,by[e[3]]));
  if(RS.k){const c=RC.find(x=>x[0]===RS.k);r.sort((x,y)=>{const u=c[3](x,by[x[3]]),v=c[3](y,by[y[3]]);if(u==null&&v==null)return 0;if(u==null)return 1;if(v==null)return -1;return (u<v?-1:u>v?1:0)*RS.d})}
  const nf=Object.keys(RF).length;
  document.getElementById('flCn').innerHTML=`${r.length===r0.length?r0.length+' 筆':r.length+' / '+r0.length+' 筆'}${no?` <button type="button" class="rcx rco${SO?' on':''}" title="布局後 3 個交易日內就賣掉一半以上的（多半是隔日衝），預設藏起來">${SO?'藏起':'顯示'}已出 ${no}</button>`:''}${nf?` <button type="button" class="rcx rcc" title="清掉全部篩選">清除篩選</button>`:''}`;
  if(!keep)rcHead();else document.querySelectorAll('#flRcHd .rcf').forEach(b=>b.classList.toggle('on',rcOn(b.dataset.rf)));
  tb.innerHTML=r.length?r.map(e=>{const p=by[e[3]];return `<tr${e[9]?' class="out"':''} data-s="${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(e[3])}"><td class="l cd">${e[0].slice(5)}</td><td class="l"><b>${e[1]}</b> ${esc(e[2])}${window.Z4?Z4.tag(e[1]):''}${window.HiWin?HiWin.html(e[1]):''}</td><td class="l">${esc(e[3])}</td><td>${e[4].toLocaleString()}</td><td class="cd">${e[5]}</td><td${e[8]==null?' class="dim"':e[9]?` class="dim" title="布局後 3 個交易日內就賣掉一半以上，現在庫存 ${e[8].toLocaleString()} 張"`:e[8]<=0?' class="dim"':''}>${e[8]==null?'—':e[9]?'<span class="oq">已出</span>':e[8].toLocaleString()}</td><td class="${rc(e[6])}">${f2(e[6])}</td><td class="${p?rCls(p[2]):'dim'}" title="${p?'這個分點 '+p[0]+' 筆布局':''}">${p?f1(p[2]):'—'}</td></tr>`}).join(''):(r0.length?`<tr><td colspan="8" class="empty">沒有符合篩選的布局</td></tr>`:`<tr><td colspan="8" class="empty">最近 20 天沒有${HL(H)}飆股手布局</td></tr>`);
  tb.onclick=e=>{const tr=e.target.closest('tr[data-s]');if(tr)window.open('./#'+tr.dataset.s,'_blank','noopener')};
  const hd=document.getElementById('flRcHd');if(hd)hd.onclick=e=>{const fb=e.target.closest('.rcf');if(fb){e.stopPropagation();rcPop(fb.dataset.rf,fb);return}
    const th=e.target.closest('th[data-rk]');if(!th)return;const k=th.dataset.rk,d0=RC.find(x=>x[0]===k)[2]==='t'?1:-1;
    if(RS.k!==k){RS.k=k;RS.d=d0}else if(RS.d===d0)RS.d=-d0;else RS.k=null;drawRecent()};
  const cx=document.querySelector('#flCn .rcc');if(cx)cx.onclick=()=>{RF={};rcSave();drawRecent()};
  const co=document.querySelector('#flCn .rco');if(co)co.onclick=()=>{SO=!SO;try{localStorage.setItem('fl_rc_out',SO?'1':'0')}catch(e){}drawRecent(1)};
}

}
const want=location.hash.slice(1)||localStorage.getItem('zl_tab');if(mine[want]&&!(NOHW&&want==='hw'))show(want);
})();
