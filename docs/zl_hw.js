/* 12/29 上線（備份 zl_hw_prehot2.js）：熱門族群標籤跟盤中熱度重畫（監聽移進 startFly）。12/28 上線（備份 zl_hw_preeq.js）：飆股手左右兩張表一樣寬（原本左 1.2 : 右 1），右邊熱門族群標籤放得下；庫存走勢小圖 90×30 → 126×34；標題改名「分點績效排行」「近20天飆股手布局」、顏色跟卡片數字同暗金 */
/* 12/28 上線：大額公里數膠囊南部公司顯示到 20 公里（地緣半徑一律 20），備份 zl_hw_pre20.js */
const FLYDIR='hiwin/';   // 12/30 上線：布局表至今漲跌盤中（備份 zl_hw_prechg.js）// 12/30 上線：布局表乖離改用盤中即時值（備份 zl_hw_prebias.js）// 12/28 上線：熱門族群盤中重算（備份 zl_hw_prehot.js） 12/28 上線：期望值那檔只算賣掉一半以上的布局（備份 zl_hw_preexp.js）// 12/27 上線：大額旁公里數膠囊（備份 zl_hw_prekm.js）// 12/26 第二次上線：尚未發動、柱子佔量%、調暗（預覽 zl_hw_sat.js 讀 hiwin_sat/）
/* 金翠榜上方切換：「高勝率」（分點大買後的勝率排行，data/hiwin/hiwin.json）和「飆股手」（短期布局後波段漲 30%／50%／一倍的比例，data/hiwin/fly.json），兩個都是 hiwin.yml 每晚算好。
   只要 HTML 裡有 #tabs 和 #zlSec，這支會自己加兩個按鈕和區塊（排在第一個按鈕「主力排行」後面）。網址加 #hw 或 #fly 直接打開。 */
(function(){
const tabs=document.getElementById('tabs');if(!tabs)return;
const st=document.createElement('style');st.textContent='.more[hidden]{display:none}#flRc tr.out td{opacity:.45}#flRc .oq{font-size:11.5px;color:#7d8794}#flRc th,#flRc td{padding-left:4px;padding-right:4px}#flCn .rco.on{color:#c5ccd6}#flRcHd th.rcs{cursor:pointer}#flRc tr.gr{cursor:pointer}#flHot{display:flex;flex-wrap:nowrap;align-items:center;flex:1 1 0;min-width:0;overflow:hidden;white-space:nowrap;margin:0 0 0 14px;padding:0;font-size:12px}#flHot .cpl.z0{opacity:.4;cursor:default}#flHot .cpl.z0.on{opacity:1;cursor:pointer}#flHot>.cpl{flex-shrink:0}#flHot .hk{flex-shrink:0}#flHot .hl{color:#7d8794;margin-right:8px;letter-spacing:.06em}#flHot .hk{color:#5d6672;font-size:11px;margin:0 6px 0 4px}#flHot .cpl.on{border-color:#e8b931;color:#ffd75e;background:rgba(232,185,49,.13);opacity:1;font-weight:600}#flHot .cpl.on .hn{color:#e8c25a}#flRc tr.gx td{background:#101317;font-size:13px;border-bottom-color:#1a1f26}#flRc a.gs{color:inherit;text-decoration:none}#flRc a.gs:hover{color:var(--gold)}#flRc a.gb{color:#9aa4b0;cursor:pointer;text-decoration:none}#flRc a.gb:hover{color:var(--gold)}#flRc tr.gx a.jd{color:inherit}#flRcHd th.rcs.on{color:#f3c35b}#flRcHd .rcf{position:absolute;right:0;top:2px;font:inherit;font-size:10px;line-height:12px;background:none;border:0;color:#7d8794;opacity:.35;margin:0;padding:0 1px;cursor:pointer}#flRcHd .ra{position:absolute;right:1px;bottom:3px;font-size:9px;font-style:normal;color:#f3c35b}#flRcHd th:hover .rcf{opacity:1}#flRcHd .rcf.on{color:#f3c35b;opacity:1}#flPop{position:absolute;z-index:50;background:#14181d;border:1px solid #333b45;border-radius:8px;padding:8px 10px;box-shadow:0 6px 18px rgba(0,0,0,.5);font-size:13px;color:#c9d1d9}#flPop .pl{color:#9aa4b0;margin-bottom:5px}#flPop input{font:inherit;font-size:13px;width:90px;background:#0f1216;border:1px solid #333b45;border-radius:6px;color:#d7dde4;padding:3px 7px}#flPop input[type=search]{width:170px}#flPop .pc{font:inherit;font-size:12px;margin-left:8px;background:none;border:1px solid #333b45;border-radius:6px;color:#9aa4b0;padding:2px 8px;cursor:pointer}#flCn .rcx{font:inherit;font-size:12px;margin-left:8px;background:none;border:1px solid #333b45;border-radius:6px;color:#9aa4b0;padding:1px 8px;cursor:pointer}#hwQ,#flQ{font:inherit;font-size:14px;background:#0f1216;border:1px solid #333b45;border-radius:7px;color:var(--ink);padding:4px 10px;width:9.5em;margin-left:auto}#hwQ:focus,#flQ:focus{outline:none;border-color:var(--gold)}\n:is(#hwSec,#flySec) .hbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:0 2px 12px}\n:is(#hwSec,#flySec) .hbar .hl{font-size:14px;color:var(--mute)}\n:is(#hwSec,#flySec) .hbar .hn{font-size:12.5px;color:var(--mute);font-variant-numeric:tabular-nums}\n:is(#hwSec,#flySec) .seg.big button{font-size:14px;padding:4px 16px}\n:is(#hwSec,#flySec) .seg.big button.on{background:#1d1910;color:var(--gold);box-shadow:inset 0 0 0 1px #5a4a22}\n:is(#hwSec,#flySec) td.hz{text-align:left}\n:is(#hwSec,#flySec) .hc{display:inline-block;min-width:2.4em;text-align:right;font-size:12px;color:#5d6672;margin-right:2px}\n:is(#hwSec,#flySec) .hc.y{color:#c5ccd6}.hc.m{color:var(--gold);font-weight:700}.hc.cur{text-decoration:underline;text-underline-offset:3px;text-decoration-color:#5a4a22}\n:is(#hwSec,#flySec) .cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}\n@media(max-width:900px){:is(#hwSec,#flySec) .cards{grid-template-columns:repeat(2,minmax(0,1fr))}}\n:is(#hwSec,#flySec) .card{background:linear-gradient(180deg,var(--pan2),var(--pan));border:1px solid var(--line);border-radius:10px;padding:10px 14px 10px}\n:is(#hwSec,#flySec) .card .lb{font-size:13px;color:var(--mute)}\n:is(#hwSec,#flySec) .card .num{font-size:28px;font-weight:800;line-height:1.15;color:var(--gold);font-variant-numeric:tabular-nums}\n:is(#hwSec,#flySec) .card .num small{font-size:14px;font-weight:500;color:var(--mute);margin-left:6px}\n:is(#hwSec,#flySec) .card .sub{font-size:12.5px;color:var(--mute);font-variant-numeric:tabular-nums;margin-top:2px}\n:is(#hwSec,#flySec) .card .sub b{color:var(--ink);font-weight:600}\n:is(#hwSec,#flySec) details.how{margin-top:12px;background:var(--pan);border:1px solid var(--line);border-radius:10px;padding:0 14px}\n:is(#hwSec,#flySec) details.how summary{cursor:pointer;padding:9px 0;color:var(--gold);font-weight:700;font-size:14.5px}\n:is(#hwSec,#flySec) details.how ol{margin:0 0 12px;padding-left:22px;font-size:13.5px;color:#c5ccd6;line-height:1.85}\n:is(#hwSec,#flySec) details.how b{color:var(--ink)}\n:is(#hwSec,#flySec) .grid2{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:14px;margin-top:14px;align-items:start}\n@media(max-width:1100px){:is(#hwSec,#flySec) .grid2{grid-template-columns:minmax(0,1fr)}}\n:is(#hwSec,#flySec) td.br b{font-weight:700}\n:is(#hwSec,#flySec) td.br .fx{font-size:11px;color:#6c7684;margin-left:5px}\n:is(#hwSec,#flySec) td.br .hi{font-size:11.5px;font-weight:800;color:var(--gold);margin-left:6px}\n:is(#hwSec,#flySec) tbody tr.r{cursor:pointer}\n:is(#hwSec,#flySec) tbody tr.r.open td{background:#191e25}\n:is(#hwSec,#flySec) tr.ex td{background:#101317;padding:6px 10px 10px 3.6em;text-align:left;white-space:normal}\n:is(#hwSec,#flySec) tr.ex table{width:auto;font-size:13px}\n:is(#hwSec,#flySec) tr.ex th{position:static;background:none;cursor:default;font-size:12px;padding:3px 10px 3px 0;text-align:right}\n:is(#hwSec,#flySec) tr.ex th.l{text-align:left}\n:is(#hwSec,#flySec) tr.ex td.e{background:none;border-bottom:1px solid #1a1f26;padding:3px 10px 3px 0;text-align:right;white-space:nowrap}\n:is(#hwSec,#flySec) tr.ex td.e.l{text-align:left}\n:is(#hwSec,#flySec) tr.ex a{color:var(--ink);text-decoration:none}tr.ex a:hover{color:var(--gold)}\n:is(#hwSec,#flySec) .tag{font-size:12px}\n:is(#hwSec,#flySec) .tag.h{color:var(--up)}.tag.l{color:var(--dn)}.tag.k{color:var(--mute)}\n:is(#hwSec,#flySec) .up{color:var(--up)}:is(#hwSec,#flySec) .dn{color:var(--dn)}:is(#hwSec,#flySec) .dim{color:var(--mute)}:is(#hwSec,#flySec) .gd{color:var(--gold);font-weight:700}\n:is(#hwSec,#flySec) tbody tr.r{cursor:pointer}:is(#hwSec,#flySec) tbody tr.r:hover td{background:#1b2027}#hwRc tbody tr,#flRc tbody tr{cursor:pointer}#hwRc tbody tr:hover td,#flRc tbody tr:hover td{background:#1b2027}\n:is(#hwSec,#flySec) .list{margin-top:0}:is(#hwSec,#flySec) .tw{max-height:calc(100vh - 120px)}:is(#hwSec,#flySec) .bar h2{color:var(--gold)}#flySec .bar h2{color:#c9a453}\n.tabs button .ti{width:20px;height:20px;vertical-align:-4px;margin-right:6px;filter:grayscale(1) brightness(.8) contrast(1.05);transition:filter .15s}\n.tabs button:hover .ti,.tabs button.on .ti{filter:drop-shadow(0 0 3px rgba(245,176,65,.55))}\n.tabs button[data-t=fly]:hover .ti,.tabs button[data-t=fly].on .ti{filter:drop-shadow(0 0 3px rgba(255,90,50,.55))}\n:is(#hwSec,#flySec) td.br .gt{font-size:11px;font-weight:600;color:#7d8794;border:1px solid #3a414b;border-radius:4px;padding:0 4px;margin-left:6px;cursor:help}\n#flySec td.br .fl{font-size:11.5px;font-weight:800;color:var(--up);margin-left:6px}\n:is(#hwSec,#flySec) .upd2{font-size:12.5px;color:var(--mute);margin:-6px 2px 10px}\n:is(#hwSec,#flySec) tr.ex a.jd{text-decoration:underline dotted;text-underline-offset:3px;text-decoration-color:#5d6672}\n#flySec .card .num{color:#c9a453;font-weight:700}#flySec .card .sub b{color:#a9b1bb;font-weight:500}\n#flRk tbody td:is(:nth-child(3),:nth-child(5),:nth-child(6),:nth-child(8),:nth-child(9)){--gold:#c9a453;--up:#c95f58;--dn:#3a9f6b;font-weight:500}\n#flRk tbody td:is(:nth-child(3),:nth-child(5),:nth-child(6),:nth-child(8),:nth-child(9)):not(.gd):not(.up):not(.dn):not(.dim){color:#aab2bc}\n#flRc tr.gr td:nth-child(4){color:#aab2bc}';document.head.appendChild(st);
{const z=document.createElement('style');z.textContent='#flRc td.iv{padding-top:3px;padding-bottom:1px;line-height:0;width:126px}#flRc .ivs{display:block}#flRc tr.gx td.iv{opacity:.85}#flRcHd th.ivh{cursor:help;color:#8b949e}#flHot .cpl .hn{font-style:normal;font-size:10px;color:#6b7480;margin-left:4px}#flHot .cpl.on .hn{color:#b89a52}#flRc td.pcc{white-space:nowrap}#flRc .pb{display:inline-block;width:18px;height:3px;border-radius:2px;background:#1f252d;margin-right:4px;vertical-align:middle;overflow:hidden}#flRc .pb i{display:block;height:100%;border-radius:2px;background:rgba(201,162,80,.55)}#flRc td.pcc.dim .pb i{background:#4a525d}';document.head.appendChild(z);
 const sv=document.createElementNS('http://www.w3.org/2000/svg','svg');sv.setAttribute('width','0');sv.setAttribute('height','0');sv.style.position='absolute';sv.innerHTML='<defs><linearGradient id="ivG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f2cf7a"/><stop offset="1" stop-color="#b8832c"/></linearGradient><linearGradient id="ivR" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2f8a66"/><stop offset="1" stop-color="#1a523d"/></linearGradient><linearGradient id="ivA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c9a250" stop-opacity=".32"/><stop offset="1" stop-color="#c9a250" stop-opacity=".04"/></linearGradient></defs>';(document.body||document.documentElement).appendChild(sv)}
const mk=(t,ic,lb)=>{const b=document.createElement('button');b.dataset.t=t;b.innerHTML=`<img class="ti" src="img/${ic}.png" alt="" width="20" height="20">${lb}`;return b};
const btn=mk('hw','ic_hiwin','高勝率'),btn2=mk('fly','ic_fly','飆股手');
const first=tabs.querySelector('button');first.after(btn);btn.after(btn2);
const NOHW=true;btn.hidden=true;   // 12-20 上線：拿掉高勝率頁籤（舊版 zl_hw_prezhan.js）
const sec=document.createElement('div');sec.id='hwSec';sec.hidden=true;sec.innerHTML='<div class="hbar"><span class="hl">週期</span><div class="seg big" id="hwSegP"></div><span class="hn" id="hwHn"></span></div>\n  <div class="hn upd2" id="hwUpd"></div>\n  <div class="cards" id="hwCards"></div>\n\n  <details class="how"><summary>怎麼算的</summary><ol id="hwHow"></ol></details>\n\n  <div class="grid2">\n    <section class="list">\n      <div class="bar">\n        <h2>分點勝率排行</h2><span class="n" id="hwRn"></span>\n        <div class="seg" id="hwSegF"><button data-f="br" class="on">只看分點</button><button data-f="all">含外資・總公司</button></div>\n        <div class="seg" id="hwSegH"><button data-h="" class="on">全部</button><button data-h="1">只看高勝率</button></div>\n        <input id="hwQ" type="search" placeholder="找分點" aria-label="找分點">\n      </div>\n      <div class="tw"><table id="hwRk"><thead></thead><tbody></tbody></table></div>\n      <button class="more" id="hwMore" hidden>再顯示 50 個</button>\n    </section>\n\n    <section class="list">\n      <div class="bar"><h2>最近 20 天高勝率分點買進</h2><span class="n" id="hwCn"></span></div>\n      <div class="tw"><table id="hwRc"><thead><tr><th class="l nos">日期</th><th class="l nos">股票</th><th class="l nos">分點</th><th class="nos">買超<small>張</small></th><th class="nos">進場價</th><th class="nos">至今<small>漲跌</small></th><th class="nos">分點勝率<small id="hwRcH">1月</small></th></tr></thead><tbody></tbody></table></div>\n    </section>\n  </div>\n  <p class="note">這裡選的週期也會用在各頁股名旁的「高」標籤（同一台裝置記得住）。分點資料還在往前補（目標 3 年），補完會重算一次，排名會變。進場價用大買當天收盤價估，不是分點真正成本。</p>\n';
const sec2=document.createElement('div');sec2.id='flySec';sec2.hidden=true;sec2.innerHTML='<div class="hbar"><span class="hl">波段</span><div class="seg big" id="flSegP"></div><span class="hn" id="flHn"></span></div>\n  <div class="hn upd2" id="flUpd"></div>\n  <div class="cards" id="flCards"></div>\n  <details class="how"><summary>怎麼算的</summary><ol id="flHow"></ol></details>\n  <div class="grid2">\n    <section class="list">\n      <div class="bar">\n        <h2>分點績效排行</h2><span class="n" id="flRn"></span>\n        <div class="seg" id="flSegF"><button data-f="br" class="on">只看分點</button><button data-f="all">含外資・總公司</button></div>\n        <div class="seg" id="flSegH"><button data-h="" class="on">全部</button><button data-h="1">只看飆股手</button></div>\n        <input id="flQ" type="search" placeholder="找分點" aria-label="找分點">\n      </div>\n      <div class="tw"><table id="flRk"><thead></thead><tbody></tbody></table></div>\n      <button class="more" id="flMore" hidden>再顯示 50 個</button>\n    </section>\n    <section class="list">\n      <div class="bar"><h2>近20天飆股手布局</h2><span class="n" id="flCn"></span></div>\n      <div class="tw"><table id="flRc"><thead id="flRcHd"><tr><th class="l nos">日期</th><th class="l nos">股票</th><th class="l nos">分點</th><th class="nos">布局<small>張</small></th><th class="nos">布局均價</th><th class="nos">至今<small>漲跌</small></th><th class="nos">大噴率<small id="flRcH">1月</small></th></tr></thead><tbody></tbody></table></div>\n    </section>\n  </div>\n  <p class="note">大噴是少數事件：就算是排第一的分點，大多數布局也不會漲到 30%，這裡看的是它比一般分點多出多少機會。分點資料還在往前補（目標 3 年），補完會重算，排名會變。布局均價用買超那幾天的收盤價估，不是分點真正成本。</p>\n';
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
   <td class="l br"><b>${esc(x.b)}</b>${x.lo>=hl&&!x.dt?'<span class="hi">高</span>':''}${x.dt&&!x.fx?(window.Badge?Badge('d','隔日衝：大部分在 6 個交易日內就賣掉一半，短進短出，不算高勝率',null,1):'<span class="gt">隔</span>'):''}${x.fx?'<span class="fx">外資/總公司</span>':''}</td>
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
let D,rows=[],shown=50,sortK='rk',asc=true,flt='br',onlyHi=false,q='',H=20,HI=0,BR=0,RMIN=+(localStorage.getItem('fl_rmin')||5);
const COLS=[
  ['rk','#','rk'],['b','分點','l'],['n','布局','','筆'],['k','檔數'],
  ['r30','漲30%','','比例'],['med','最高漲幅','','中位數'],['hs','高檔賣','','賣在 +20% 上'],['lo','信心下限','','漲30%'],['rm','實得','','期望值'],['rw','實得','','勝率']];
const f1=v=>v==null?'—':(+v).toFixed(1), f2=v=>v==null?'—':(v>0?'+':'')+(+v).toFixed(1);
const rc=v=>v==null?'dim':v>0?'up':v<0?'dn':'dim';
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const HL=h=>(D.HN||{})[h]||h+'日';
const isFly=lo=>lo!=null&&lo>=BR*D.rule.mult;
let PK=new Map();   // 預覽：飆股手＝舊排名前10 ＋ 新排名前10（重複算一個），值＝'舊'/'新'/'兩邊'
const isPick=x=>PK.has(x.b);

fetch(BASE+FLYDIR+'fly.json?t='+Date.now(),{cache:'no-cache'}).then(r=>r.json()).then(d=>{D=d;init()}).catch(e=>{document.getElementById('flUpd').textContent='讀不到資料';});

function init(){
  const saved=+localStorage.getItem('fly_h');H=D.H.includes(saved)?saved:D.H[0];
  document.getElementById('flUpd').textContent=`分點資料 ${D.range[0]} ～ ${D.range[1]}（${D.days} 天）・算好 ${D.updated}`;
  document.getElementById('flSegP').innerHTML=D.H.map(h=>`<button data-h="${h}">${HL(h)}</button>`).join('');
  seg('flSegP',b=>{H=+b.dataset.h;localStorage.setItem('fly_h',H);shown=50;setH()});
  document.querySelector('#flRk thead').onclick=e=>{const t=e.target.closest('th');if(!t||t.classList.contains('nos'))return;const k=t.dataset.k;if(k===sortK)asc=!asc;else{sortK=k;asc=(k==='b'||k==='rk'||k==='tp')}shown=50;draw()};
  seg('flSegF',b=>{flt=b.dataset.f;shown=50;draw();drawRecent()});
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
  rows.sort((a,b)=>b.lo-a.lo||b.r50-a.r50).forEach((x,i)=>x.rk=i+1);rankReal();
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
   `<b>排名</b>：用漲30% 比例的 95% 信心下限排，筆數少的會被往下拉。至少 ${ru.min_n} 筆、${ru.min_stocks} 檔不同股票才排名。信心下限 ≥ 全部布局平均（${f1(b.r30)}）× ${mult} 算<b>飆股手</b>。<br>白話：信心下限＝把運氣扣掉後，這個分點的大噴率「至少」還有多少。次數少的折很多，次數多的幾乎不折。例如 A 分點 2 次噴 2 次，表面 100，下限只剩約 34；B 分點 30 次噴 18 次，表面 60，下限約 42，所以 B 排在 A 前面（A 不到 ${ru.min_n} 筆，本來也不會上榜）。95% 的意思是：有 95% 的把握，它真正的大噴率不會低於這個數。12/23 回測過，用信心下限選的前 10 名之後表現最穩，所以拿它當主排序。`,
   !v||v.r==null?`<b>驗證</b>：${L}的前半段挑不出達標的分點，等 3 年資料補完再驗證。`:`<b>驗證</b>：只用 ${v.split} 以前的資料選出 ${v.picked} 個分點，之後沒拿來選的資料裡，它們布局 ${v.n} 筆，漲30% 的比例 ${f1(v.r)}，大噴的股票有 ${v.stocks} 檔；同期間全部布局是 ${f1(v.base_r)}。`,
   `<b>隔日衝</b>：至少 ${ru.dt_min||5} 筆、一半以上在 ${ru.dt_days||6} 個交易日內就賣掉一半的分點（隔日衝、短進短出），排名照列，但不算飆股手、不標「飆」。`,
   `<b>外資・總公司</b>：名稱沒有「-」的是很多客戶加在一起，預設不看。`
  ].map(s=>`<li>${s}</li>`).join('')+`<li><b>實得 期望值、勝率（參考）</b>：每筆布局（20 個交易日以前的）現在的總損益，有賣的用實際賣價、沒賣的用最新收盤（還原價）；只算這次布局那批張數的賣出，後來加碼的另算一筆。每筆最多算到 +100，取平均；真的賣掉賺到的部分再加 25%。至少 ${RMIN} 筆才排。<b>抱上抱下</b>只標小字，不扣分。排名照舊用<b>信心下限</b>（大噴率）；這兩欄只當參考，可以點欄名排序。驗證過：用前半段資料選人，舊排法前 10 的分點之後表現最好，用實得期望值選的前 10 反而低於平均（過去實際賺到的，不代表下一次也會賺）。</li>`;
  document.querySelector('#flRk thead').innerHTML='<tr>'+COLS.map(c=>`<th data-k="${c[0]}" class="${c[2]||''}">${c[1]}${c[3]?`<small>${c[3]}</small>`:''}</th>`).join('')+'</tr>';
  {const x=document.getElementById('flRcH');if(x)x.textContent=L+' 漲30%';}
  draw();drawRecent();
}
function card(lb,num,unit,sub){return `<div class="card"><div class="lb">${lb}</div><div class="num">${num}<small>${unit}</small></div><div class="sub">${sub}</div></div>`}
function seg(id,fn){const el=document.getElementById(id);el.onclick=e=>{const b=e.target.closest('button');if(!b)return;el.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));fn(b)}}
{const st=document.createElement('style');st.textContent='#flRk tr.ex td.e,#flRk tr.ex th{padding-left:5px!important;padding-right:5px!important;font-size:12px}#flRk tr.ex td.e.l a{white-space:nowrap}';document.head.appendChild(st);}
function drawPick(){
  let el=document.getElementById('flPick');
  if(!el){const c=document.getElementById('flCards');if(!c)return;el=document.createElement('div');el.id='flPick';el.style.cssText='margin:-4px 0 12px;padding:8px 12px;border:1px solid #232a33;border-radius:8px;font-size:12px;line-height:1.9;color:#8b949e';c.after(el)}
  const col={'兩邊':'#e3b341','舊':'#c9a86a','新':'#7fb7d9'},ord={'兩邊':0,'舊':1,'新':2},by={};rows.forEach(x=>by[x.b]=x);
  const ls=[...PK].sort((a,b)=>ord[a[1]]-ord[b[1]]||((by[a[0]].rk2||999)-(by[b[0]].rk2||999))||(by[a[0]].rk-by[b[0]].rk));
  const cnt=k=>ls.filter(e=>e[1]===k).length;
  el.innerHTML=`<span style="color:#c9d1d9">飆股手名單（預覽）</span> ${PK.size} 個：<span style="color:${col['兩邊']}">兩邊都有 ${cnt('兩邊')}</span>・<span style="color:${col['舊']}">只在舊榜 ${cnt('舊')}</span>・<span style="color:${col['新']}">只在新榜 ${cnt('新')}</span><span class="dim" style="margin-left:8px">（舊榜＝${HL(H)}大噴率，新榜＝實得報酬；火箭只標這份，右邊布局表照原本達標的 ${D.fly[H]} 個）</span><br>`+
   ls.map(([b,t])=>{const x=by[b];return `<span title="${esc(b)}：${t==='兩邊'?'兩邊都有':t==='舊'?'只在舊榜':'只在新榜'}・舊 #${x.rk}・新 #${x.rk2??'—'}" style="display:inline-block;margin-right:12px;white-space:nowrap;cursor:help"><span style="color:${col[t]}">${esc(b)}</span><small class="dim" style="margin-left:3px">${t}</small></span>`}).join('');
}
function rankReal(){   // 新排名（預覽・加分制）：每筆布局現在的實得報酬（已賣用實際賣價、沒賣用最新收盤），已實現賺的部分再加 25%，取中位數；同分看勝率；至少 RMIN 筆才排
  const R=D.real||{},B=D.back||{};
  rows.forEach(x=>{const a=R[x.b];x.rn=a?a[0]:0;x.rm=a&&a[0]>=RMIN?a[1]:null;x.rw=a&&a[0]>=RMIN?a[2]:null;x.ra=a?a[3]:null;x.rf=a?a[4]:null;x.rs=a?a[5]:null;x.bk=B[x.b]||null;x.rk2=null});
  rows.filter(x=>x.rm!=null&&!x.fx).sort((a,b)=>b.rm-a.rm||b.rw-a.rw).forEach((x,i)=>x.rk2=i+1);
  PK=new Map();const ok=x=>!x.fx&&!x.dt;
  rows.filter(x=>ok(x)).sort((a,b)=>a.rk-b.rk).slice(0,10).forEach(x=>PK.set(x.b,'舊'));
  rows.filter(x=>ok(x)&&x.rk2!=null).sort((a,b)=>a.rk2-b.rk2).slice(0,10).forEach(x=>PK.set(x.b,PK.has(x.b)?'兩邊':'新'));

}
function list(){
  let r=rows.filter(x=>(flt==='all'||!x.fx)&&(!onlyHi||(isFly(x.lo)&&!x.dt))&&(!q||x.b.includes(q)));
  r.sort((a,b)=>{let x=a[sortK],y=b[sortK];if(x==null)return 1;if(y==null)return -1;const c=typeof x==='string'?x.localeCompare(y,'zh-Hant'):x-y;return asc?c:-c});
  return r;
}
const rCls=v=>v==null?'dim':v>=BR*2?'gd':v<BR?'dim':'';
function draw(){
  const r=list(),tb=document.querySelector('#flRk tbody');
  document.getElementById('flRn').innerHTML=`${r.length} 個<span class="dim" style="font-size:12px;margin-left:8px">至少 <input id="flRmin" type="number" min="1" value="${RMIN}" style="width:3em;font:inherit;font-size:12px;background:#0f1216;border:1px solid #333b45;border-radius:5px;color:#c9d1d9;padding:0 4px"> 筆才排</span>`;{const m=document.getElementById('flRmin');m.onchange=()=>{RMIN=Math.max(1,+m.value||5);localStorage.setItem('fl_rmin',RMIN);rankReal();draw()}}
  document.querySelectorAll('#flRk th').forEach(t=>{t.classList.toggle('s',t.dataset.k===sortK);t.classList.toggle('asc',t.dataset.k===sortK&&asc)});
  tb.innerHTML=r.length?r.slice(0,shown).map(x=>`<tr class="r" data-b="${esc(x.b)}" tabindex="0">
   <td class="rk">${x.rk}</td>
   <td class="l br"><b>${esc(x.b)}</b>${isFly(x.lo)&&!x.dt?(window.Badge?Badge('f','飆股手',null,1):'<span class="fl">飆</span>'):''}${x.dt&&!x.fx?(window.Badge?Badge('d','隔日衝：大部分在 6 個交易日內就賣掉一半，短進短出，不算飆股手',null,1):'<span class="gt">隔</span>'):''}${x.fx?'<span class="fx">外資/總公司</span>':''}${x.bk&&x.bk[1]>=3&&x.bk[0]/x.bk[1]>=0.6?`<span title="抱著時漲過 30% 的 ${x.bk[1]} 趟裡，${x.bk[0]} 趟現在的總損益不到最高時的 1/4（吐回 3/4 以上）（平均最高 +${x.bk[2]}，現在平均 ${f2(x.bk[3])}）" style="margin-left:5px;font-size:10px;color:#b98a62;cursor:help">抱上抱下</span>`:''}</td>
   <td>${x.n}</td><td class="cd">${x.k}</td>
   <td class="${rCls(x.r30)}">${f1(x.r30)}</td>
   <td class="${rc(x.med)}">${f2(x.med)}</td>
   <td class="${x.hs>=30?'gd':''}">${f1(x.hs)}</td>
   <td class="${isFly(x.lo)&&!x.dt?'gd':'dim'}">${f1(x.lo)}</td><td class="${rc(x.rm)}" title="${x.rn} 筆布局（20 天以上的）・實得中位數 ${f2(x.rf)}、平均 ${f2(x.ra)}・有賣出的趟數 ${f1(x.rs)}%\n期望值 ${f2(x.rm)}＝每筆平均（單筆最多算 +100），已實現賺的部分再加 25%">${x.rm==null?(x.rn?`<span class=\"dim\" style=\"font-size:10px\">${x.rn}筆</span>`:'—'):f2(x.rm)}</td><td class="${x.rw==null?'dim':x.rw>=60?'gd':''}">${f1(x.rw)}</td></tr>`).join(''):'<tr><td colspan="10" class="empty">沒有符合的分點</td></tr>';
  document.getElementById('flMore').hidden=r.length<=shown;
}
function toggle(tr){
  const nx=tr.nextElementSibling;
  if(nx&&nx.classList.contains('ex')){nx.remove();tr.classList.remove('open');return}
  const ex=(D.examples||{})[tr.dataset.b]||[],nh=D.H.length;
  const row=document.createElement('tr');row.className='ex';
  row.innerHTML=`<td colspan="10">${ex.length?`<table><thead><tr><th class="l">布局日</th><th class="l">股票</th><th>布局張</th><th>均價</th>${D.H.map(h=>`<th>${HL(h)}最高</th>`).join('')}<th class="l">賣一半</th><th>已實現</th><th>未實現</th></tr></thead><tbody>${
    ex.map(e=>{const sd=e[6+nh],sp=e[7+nh],rq=e[8+nh],rp=e[9+nh],rm=e[10+nh],ur=e[11+nh],fin=e[12+nh],pk=e[13+nh];const rv=rq>0&&rp!=null?(rp/e[4]-1)*100:null;const sv=sd==null?'<span class="tag k">還沒</span>':`<span class="tag ${sp>e[4]?'h':'l'}" title="第一次大買後第 ${sd} 天賣掉一半，賣出均價 ${sp}">${sd}天・${sp}</span>`;
      return `<tr><td class="e l"><a class="jd" href="./#${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(tr.dataset.b)}" target="_blank" rel="noopener" title="在潛龍鏡打開，選取這天、勾選這個分點">${e[0]}</a></td><td class="e l"><a href="./#${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(tr.dataset.b)}" target="_blank" rel="noopener">${e[1]} ${esc(e[2])}</a></td><td class="e">${e[3].toLocaleString()}</td><td class="e" title="買了 ${e[5]} 天">${e[4]}</td>${D.H.map((h,i)=>`<td class="e ${rc(e[6+i])}">${f2(e[6+i])}</td>`).join('')}<td class="e l">${sv}</td><td class="e ${rc(rv)}" title="${rq>0?`已賣 ${rq.toLocaleString()} 張，賣出均價 ${rp}`:'還沒賣'}">${rv==null?'<span class="dim">未賣</span>':f2(rv)}</td><td class="e ${rc(ur)}" style="opacity:.72" title="${rm>0?`還抱著 ${rm.toLocaleString()} 張，最新收盤對均價`:'已經賣光'}${fin!=null?`\n這一趟現在總損益 ${f2(fin)}`:''}${pk!=null?`\n抱著的期間最高 ${f2(pk)}`:''}">${rm>0&&ur!=null?f2(ur):'<span class="dim">賣光</span>'}</td></tr>`}).join('')
  }</tbody></table>`:'<span class="dim">沒有範例</span>'}<div class="dim" style="font-size:12px;margin-top:4px">點日期在潛龍鏡打開那天、勾好這個分點。這個分點漲最多的 8 筆布局：布局均價到各波段內、分點賣掉一半之前的最高收盤漲幅（— 是還沒到那一天）。賣一半＝第一次大買後第幾天賣掉布局張數的一半、那時的賣出均價。已實現＝第一次大買後到賣光為止，實際賣掉的張數用賣出均價對布局均價；未實現＝還抱著的張數用最新收盤對布局均價（字比較暗）。價格都還原除權息、減資、面額變更。</div></td>`;
  tr.after(row);tr.classList.add('open');
}
// 「最近 20 天飆股手布局」：點欄名排序（再點反過來、第三次回預設），欄名旁 ▾ 篩選（記在這台裝置）
const MINPCT=50;// 庫存剩不到 50% 的布局不列（大多是幾天就出掉的短沖）
// 12/30：至今漲跌盤中用現價（zl.html 每輪報價寫 window.ZLP），沒有就用收盤值
const LC=e=>{const p=window.ZLP&&window.ZLP[e[1]];return p>0&&+e[5]>0?(p/e[5]-1)*100:e[6]};
const RC=[['d','日期','t',e=>e[0]],['s','股票','t',e=>e[1]+' '+e[2]],['b','分點','t',e=>e[3]],['lot','布局張','n',e=>e[4]],['px','布局均價','n',e=>+e[5]],['chg','至今漲跌','n',e=>LC(e)],['pct','庫存剩幾%','n',e=>e[8]==null||!e[4]?null:Math.max(0,Math.round(e[8]/e[4]*100))]];
let RS={k:null,d:-1},RF={};try{RF=JSON.parse(localStorage.getItem('fl_rc_f')||'{}')||{}}catch(e){RF={}}
const rcSave=()=>{try{localStorage.setItem('fl_rc_f',JSON.stringify(RF))}catch(e){}};
const rcOn=k=>{const f=RF[k];return !!f&&(f.v||f.min!==''&&f.min!=null||f.max!==''&&f.max!=null)};
function rcHead(){const h=document.getElementById('flRcHd');if(!h)return;const sub={lot:'張',chg:'漲跌',pct:'剩幾%'};
  h.innerHTML='<tr>'+RC.map(c=>{const on=RS.k===c[0],l=c[2]==='t'&&c[0]!=='lot';return `<th class="${l?'l ':''}nos rcs${on?' on':''}" data-rk="${c[0]}">${c[0]==='lot'?'布局':c[0]==='px'?'均價':c[0]==='pct'?'庫存':c[0]==='chg'?'至今':c[1]}${on?`<i class="ra">${RS.d<0?'▼':'▲'}</i>`:''}<button type="button" class="rcf${rcOn(c[0])?' on':''}" data-rf="${c[0]}" title="篩選${c[1]}">▾</button>${sub[c[0]]?`<small>${sub[c[0]]}</small>`:''}</th>`}).join('')+'</tr>'}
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
// 一檔一列版（預覽：網址加 ?grp）：同一檔有幾個飆股手在買排前面，同數量比合計金額；點一列展開各分點
const GRP=!/[?&]old/.test(location.search);   // 12-22 上線：預設一檔一列，網址加 ?old 看舊的逐筆版
let GBIG=1;try{const v=localStorage.getItem('fl_g_big2');if(v!==null)GBIG=v===''?0:+v}catch(e){}   // 12/26 起預設 1 億（換新的記憶鍵，舊的 5 億設定不沿用）
// 大額旁的公里數（12/27 使用者：大額搭配淺淺的公里數，只顯示 15 公里內；台北市／新北市分點不標（太密集）；做成小膠囊，顏色三段：1 公里內綠點綠字、這家公司的地緣半徑內暗綠、半徑外暗灰）
const KMC=['#4fae86','#5f8f78','#5d6672'],KMB=['rgba(79,174,134,.45)','rgba(95,143,120,.35)','rgba(93,102,114,.4)'];
const kmOf=(b,c)=>{const k=D&&D.km&&D.km[b+'|'+c];return k||null};
const KMT=k=>{if(!k||k[0]>Math.max(15,k[2]||0)||k[1])return '';const r=k[2],tr=k[0]<1?0:(r!=null&&k[0]<=r?1:2);const tip=`離公司 ${k[0]} 公里${r!=null?`；這家公司的地緣半徑 ${r} 公里`:''}：${['公司隔壁（1 公里內）','在地緣半徑內','附近，但在地緣半徑外（不算地緣）'][tr]}`;return `<span class="kmt" title="${tip}" style="display:inline-flex;align-items:center;gap:2px;margin-top:1px;padding:0 4px;height:10px;border:1px solid ${KMB[tr]};border-radius:6px;background:rgba(12,16,22,.6);font-size:8.5px;line-height:10px;color:${KMC[tr]};cursor:help;white-space:nowrap;letter-spacing:.2px">${tr===0?'<i style="display:inline-block;width:3.5px;height:3.5px;border-radius:50%;background:#4fae86"></i>':''}${k[0]}<span style="opacity:.7">km</span></span>`};
// 有公里數時「大額」和公里數疊成上下兩行，欄寬不變（12/27：不撐開頁面）
const BIGK=k=>{const t=KMT(k);return t?`<span style="display:inline-flex;flex-direction:column;align-items:flex-start;vertical-align:middle;line-height:10px;margin-left:5px;width:19px;overflow:visible"><span class="bigt" title="大額布局：不在飆股手名單，但單筆布局金額 ≥ 門檻（預設 1 億）" style="font-size:9.5px;color:#9b8f78;cursor:help">大額</span>${t}</span>`:BIGT};
const BIGT='<span class="bigt" title="大額布局：不在飆股手名單，但單筆布局金額 ≥ 門檻（預設 1 億）" style="margin-left:5px;font-size:10px;color:#9b8f78;cursor:help">大額</span>';
let EVB=15,EVN=2,EVM=20;try{const v=JSON.parse(localStorage.getItem('fl_g_ev')||'null');if(v){EVB=+v[0];EVN=+v[1];EVM=+v[2]}}catch(e){}let EVOPEN=false;
const evp=e=>{const r=D.real&&D.real[e[3]],p=D.spec&&D.spec[e[3]]&&D.spec[e[3]][e[1]];return EVB>0&&r&&r[1]!=null&&r[1]>=EVB&&p&&p[0]>=EVN&&p[1]>50&&p[2]>=EVM?p:null};
const EVT=(p,b)=>`<span class="evt" title="${p?`${b?esc(b)+'：':''}實得期望值高的分點，回來買它以前真的賣掉賺過的這一檔：這檔賣掉一半以上的布局 ${p[0]} 次、${p[1]}% 有賺、平均 +${p[2]}`:'實得期望值高的分點，回來買它以前賺過的這一檔'}" style="margin-left:5px;font-size:10px;color:#7f97a8;cursor:help">期望值</span>`;
let GS={k:'n',d:-1},GMIN=3000,GOPEN=new Set(),GLONG=false,GBIAS='',BIAS=null;const LONGD=40;try{GLONG=localStorage.getItem('fl_g_long')==='1';GBIAS=localStorage.getItem('fl_g_bias')||''}catch(e){}
// 乖離（離 20MA，和金翠榜主力排行同一份 zl_web.json，收盤值）
function loadBias(){if(BIAS)return;BIAS={};fetch('https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/zl_web.json?t='+Math.floor(Date.now()/60000),{cache:'no-cache'}).then(r=>r.json()).then(z=>{(z.rows||[]).forEach(x=>{if(x.b!=null)BIAS[x.c]=x.b});if(D)drawGroup()}).catch(()=>{})}try{const v=localStorage.getItem('fl_g_min');if(v!==null&&v!=='')GMIN=+v}catch(e){}
const wan=v=>v>=10000?(v/10000).toFixed(2)+'億':Math.round(v).toLocaleString()+'萬';
const GC=[['s','股票','t'],['inv','庫存走勢','x'],['n','飆股手','n'],['amt','合計金額','n'],['d','最近布局','t'],['px','均價','n'],['chg','至今漲跌','n'],['b','乖離','n'],['pct','庫存剩幾%','n']];
// 熱門族群速選（和在地伏龍同一份 Cls 熱度資料）：點一個只看那個族群，再點一次取消
// 熱門族群速選：今天熱度前 10 的產業／題材裡，布局表（照金額、乖離門檻篩完）至少有 2 檔的才上標，拿來快篩；小字＝表裡幾檔
const inGrp=(c,k,v)=>k==='產業'?Cls.ind(c)===v:(Cls.thAll(c).includes(v)||(Cls.nw?Cls.nw(c):[]).includes(v));
function gHot(codes){let el=document.getElementById('flHot');const cn=document.getElementById('flCn');if(!cn)return;
  if(!el){el=document.createElement('div');el.id='flHot';const h2=cn.closest('.bar').querySelector('h2');h2?h2.after(el):cn.closest('.bar').after(el)}
  if(!window.Cls||!Cls.fineHeat||!Cls.fineHeat.length||!codes){el.innerHTML='';el.hidden=true;return}
  const f=Cls.flt,on=(k,v)=>f&&f.k===k&&f.v===v?' on':'',cnt=(k,v)=>codes.filter(c=>inGrp(c,k,v)).length;
  const pick=(k,list)=>list.map(t=>[t,cnt(k,t)]).slice(0,4);   // 12/28 預覽：放在標題旁一排，和在地伏龍同樣的全市場熱門族群，布局表裡沒有的變淡
  const fiAll=Cls.fineHeat.slice(0,10).map(x=>x[1]),fi=pick('產業',fiAll),fn=fi.map(x=>x[0]);
  const th=pick('題材',(Cls.themeHeat||[]).slice(0,10).map(x=>x[1]));   // 12/28：題材順序和飛龍策一樣，產業有同名的也照列
  const chip=(k,[t,n])=>{const w=Cls.why?Cls.why(k,t):{c:k==='題材'&&Cls.HOT[t]?' hot':'',s:''};const sel=!!on(k,t);return `<span class="cpl${w.c}${on(k,t)}${n?'':' z0'}"${n||sel?` data-cf="${k}|${esc(t)}"`:''} title="今天熱門${k}${w.s?'：'+w.s:''}${n?'':'・布局表裡現在沒有這個族群的股票'}・布局表裡有 ${n} 檔・點一下只看${esc(t)}，再點一次取消">${esc(t)}<i class="hn">${n}</i></span>`};
  el.hidden=!fi.length&&!th.length;
  el.title=Cls.liveT?`熱門族群・盤中 ${Cls.liveT} 用即時報價重算（每 20 秒）：今天創 100 日新高家數 → 漲停家數 → 平均漲幅。暗紫＝創高帶頭，暗綠＝漲停比創高多；數字＝布局表裡有幾檔`:'熱門族群（收盤資料）';el.innerHTML=el.hidden?'':''+(fi.length?'<span class="hk">產業</span>'+fi.map(x=>chip('產業',x)).join(''):'')+(th.length?'<span class="hk">題材</span>'+th.map(x=>chip('題材',x)).join(''):'')}
// 「累計庫存走勢」小圖：最近 24 個交易日，金色＝買超、暗綠＝賣超、灰點＝那天沒買賣（不在前15大），金線＝從第一天累加的庫存
// 庫存走勢小圖（12/26 第二版）：柱子高度看當天買超（賣超）佔當天成交量 %，每檔同一把尺，IVCAP % 頂滿（根號放大，小量也看得到）；金線＝累計庫存（細線、不填色、自己一把尺）
const IVCAP=25;   // 佔當天成交量 25% 頂滿；用根號放大，3% 約到四成高、10% 約到六成（單一分點買超中位數約 3%）
function invVol(c){const v=D.inv&&D.inv.v;return v?v[c]||null:null}
function invSvg(ser,c){if(!ser||!ser.length)return '<span class="dim">—</span>';const n=ser.length,W=126,H=34,B=24,UP=22,DN=9,sw=W/n,bw=Math.max(1.8,Math.min(4,sw-1.2)),vol=invVol(c);
  let c0=0;const cum=ser.map(v=>c0+=v),lo=Math.min(0,...cum),hi=Math.max(1,...cum),mx=Math.max(1,...ser.map(Math.abs));
  const Y=v=>(H-2-(v-lo)/((hi-lo)||1)*(H-4)).toFixed(1),X=i=>(i*sw+sw/2).toFixed(1);let bars='';
  ser.forEach((v,i)=>{const x=(i*sw+sw/2-bw/2).toFixed(1);if(!v){bars+=`<rect x="${(i*sw+sw/2-1).toFixed(1)}" y="${B-1}" width="2" height="2" rx=".5" fill="#4a525d"/>`;return}
    const f=vol&&vol[i]>0?Math.min(1,Math.sqrt(Math.abs(v)/vol[i]*100/IVCAP)):Math.abs(v)/mx,h=Math.max(1.5,f*(v>0?UP:DN));
    bars+=v>0?`<rect x="${x}" y="${(B-h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx=".6" fill="url(#ivG)"/>`:`<rect x="${x}" y="${B+.6}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx=".6" fill="url(#ivR)"/>`});
  const line=cum.map((v,i)=>`${i?'L':'M'}${X(i)} ${Y(v)}`).join(' ');
  return `<svg class="ivs" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><line x1="0" y1="${B}" x2="${W}" y2="${B}" stroke="#3a3420" stroke-width=".6"/>${bars}<path d="${line}" fill="none" stroke="#b8913f" stroke-width="1" stroke-linejoin="round" opacity=".8"/></svg>`}
function invSer(b,c){const s=D.inv&&D.inv.s;return s?s[b+'|'+c]||null:null}
function invSum(brs,c){if(!D.inv)return null;const n=D.inv.days.length,a=new Array(n).fill(0);let any=false;brs.forEach(b=>{const x=invSer(b,c);if(x){any=true;x.forEach((v,i)=>a[i]+=v)}});return any?a:null}
function invTip(ser,who,c){if(!ser)return '';const vol=invVol(c);let pk=0;if(vol)ser.forEach((v,i)=>{if(v>0&&vol[i]>0)pk=Math.max(pk,v/vol[i]*100)});const b=ser.filter(v=>v>0).reduce((x,y)=>x+y,0),q=-ser.filter(v=>v<0).reduce((x,y)=>x+y,0),z=ser.filter(v=>!v).length,d=D.inv.days;
  return `${who}・${d[0].slice(5)}～${d[d.length-1].slice(5)}（${d.length} 個交易日，只算進前15大的日子）\n買超 ${b.toLocaleString()} 張、賣超 ${q.toLocaleString()} 張，累計 ${(b-q).toLocaleString()} 張${vol?`\n買超最多那天佔當天成交量 ${pk.toFixed(1)}%（柱子高度看佔成交量 %，${IVCAP}% 頂滿，每檔同一把尺）`:''}\n灰點＝那天沒買賣（${z} 天）`}

if(GRP){const z=document.createElement('style');z.textContent='@media(min-width:1101px){#flySec .grid2{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}';document.head.appendChild(z)}
if(GRP&&window.Cls&&Cls.load)Cls.load().then(()=>{const x=document.getElementById('flySec');if(x&&D&&rows)drawGroup()});
if(GRP&&window.Cls){const pf=Cls.onFilter;Cls.onFilter=f=>{if(pf)pf(f);const x=document.getElementById('flySec');if(x&&!x.hidden&&D)drawGroup()}}
function drawGroup(){
  const all=D.recent||[],tb=document.querySelector('#flRc tbody');
  const FS=new Set(rows.filter(x=>(flt==='all'||!x.fx)&&isFly(x.lo)&&!x.dt).map(x=>x.b));
  const isEv=e=>!FS.has(e[3])&&!!evp(e);
  const isBig=e=>!FS.has(e[3])&&(flt==='all'||e[3].includes('-'))&&GBIG>0&&e[4]*e[5]/1e5>=GBIG;
  const r0=all.filter(e=>(rows.length?(FS.has(e[3])||isBig(e)||isEv(e)):e[7].includes(H))&&!e[9]&&(e[8]==null||!e[4]||e[8]/e[4]*100>=MINPCT)&&(!GLONG||(D.hold&&D.hold[e[3]]>=LONGD)));
  loadBias();
  const m=new Map();
  for(const e of r0){let g=m.get(e[1]);if(!g){g={s:e[1],nm:e[2],ev:[],br:new Set(),fb:new Set(),bb:new Set(),gb:new Set(),eb:new Set(),lot:0,amt:0,amt0:0,inv:0,cur:window.ZLP&&window.ZLP[e[1]]>0?window.ZLP[e[1]]:e[5]*(1+e[6]/100),d:e[0],d0:e[0]};m.set(e[1],g)}
    g.ev.push(e);g.br.add(e[3]);(FS.has(e[3])?g.fb:g.bb).add(e[3]);if(isBig(e))g.gb.add(e[3]);if(isEv(e))g.eb.add(e[3]);g.lot+=e[4];g.amt0+=e[4]*e[5]/10;const iv=Math.max(0,Math.min(e[8]??e[4],e[4]*3));g.inv+=iv;g.amt+=iv*e[5]/10;if(e[0]>g.d)g.d=e[0];if(e[0]<g.d0)g.d0=e[0]}
  let gs=[...m.values()].map(g=>{g.n=g.fb.size;g.nbig=g.bb.size;g.px=g.lot?g.amt0*10/g.lot:null;g.chg=g.px?(g.cur/g.px-1)*100:null;g.pct=g.lot?Math.round(g.inv/g.lot*100):null;g.b=window.ZLB&&window.ZLB[g.s]!=null?window.ZLB[g.s]:BIAS&&BIAS[g.s]!=null?BIAS[g.s]:null;g.ev.sort((a,b)=>b[0]<a[0]?-1:b[0]>a[0]?1:b[4]*b[5]-a[4]*a[5]);return g});
  // 金融股（金控、銀行、證券期貨、保險）不列（12/26 使用者：金融我想不要出現）
  const isFin=c=>!!(window.Cls&&Cls.big&&Cls.big(c)==='金融');const nfin=gs.filter(g=>isFin(g.s)).length;gs=gs.filter(g=>!isFin(g.s));
  const bmax=GBIAS===''?null:+GBIAS,passB=g=>bmax==null||isNaN(bmax)||(g.b!=null&&g.b<=bmax);
  gHot(gs.filter(g=>g.amt>=GMIN&&passB(g)).map(g=>g.s));
  if(window.Cls&&Cls.flt)gs=gs.filter(g=>Cls.match(g.s));
  const tot=gs.length;gs=gs.filter(g=>g.amt>=GMIN);const na=tot-gs.length;
  gs=gs.filter(passB);const nb=tot-na-gs.length;
  const c=GS.k;gs.sort((x,y)=>{if(!c)return y.n-x.n||y.amt-x.amt;const u=x[c],v=y[c];if(u==null)return 1;if(v==null)return -1;const q=(u<v?-1:u>v?1:0)*GS.d;return q||y.amt-x.amt});
  document.getElementById('flCn').innerHTML=`${gs.length} 檔<span class="dim" style="font-size:12px;margin-left:10px">金額 ≥ <input id="flGMin" type="number" min="0" step="500" value="${GMIN}" style="width:5.2em;font:inherit;font-size:12px;background:#0f1216;border:1px solid #333b45;border-radius:5px;color:#c9d1d9;padding:1px 5px"> 萬<span style="margin-left:10px" title="離 20MA 的幅度（盤中用現價，和主力排行同一個值），空白＝不篩">乖離 ≤ <input id="flGBias" type="number" step="1" value="${GBIAS}" placeholder="不限" style="width:3.6em;font:inherit;font-size:12px;background:#0f1216;border:1px solid #333b45;border-radius:5px;color:#c9d1d9;padding:1px 5px"></span><span style="margin-left:10px" title="不在飆股手名單、但單筆布局金額 ≥ 這個數字的分點也列進來（標「大額」）；空白或 0＝不列，最低 1 億">大額 ≥ <input id="flGBig" type="number" min="0" step="1" value="${GBIG||''}" placeholder="不列" style="width:3.2em;font:inherit;font-size:12px;background:#0f1216;border:1px solid #333b45;border-radius:5px;color:#c9d1d9;padding:1px 5px"> 億</span><button type="button" id="flGEv" class="rcx${EVOPEN?' on':''}" title="期望值高的分點回來買它以前賣掉賺過的那一檔（只算賣掉一半以上的布局），也列進來（標「期望值」）；點開調條件" style="margin-left:8px">期望值▾</button><button type="button" id="flGLong" class="rcx${GLONG?' on':''}" title="只看平常抱 ${LONGD} 個交易日以上才賣掉一半的飆股手（每趟布局到賣一半的天數取中位數）" style="margin-left:10px${GLONG?';color:#f3c35b;border-color:#5a4a22':''}">只看長抱</button>${na||nb?`<span style="margin-left:8px;white-space:nowrap">另 ${na?na+' 檔不到金額':''}${na&&nb?'、':''}${nb?nb+' 檔乖離太高':''}</span>`:''}${nfin?`<span style="margin-left:8px;white-space:nowrap;color:#5d6672" title="金控、銀行、證券期貨、保險不列進布局表">金融 ${nfin} 檔不列</span>`:''}</span>`;
  {let ev=document.getElementById('flEvRow');const cn=document.getElementById('flCn');if(!ev){ev=document.createElement('div');ev.id='flEvRow';ev.style.cssText='font-size:12px;color:#8b949e;margin:4px 0 0;line-height:1.9';cn.after(ev)}
   const iv=(id,v,w)=>`<input id="${id}" type="number" step="1" value="${v}" style="width:${w}em;font:inherit;font-size:12px;background:#0f1216;border:1px solid #333b45;border-radius:5px;color:#c9d1d9;padding:0 4px">`;
   ev.hidden=!EVOPEN;ev.innerHTML=`分點整體實得期望值 ≥ ${iv('flEvB',EVB,3.8)}　在這一檔賣掉一半以上的布局至少 ${iv('flEvN',EVN,3.2)} 次（沒賣的帳面獲利不算）、大多有賺、平均 ≥ ${iv('flEvM',EVM,3.8)}　才在它回來買那一檔時列進來（填 0 就不列）`;
   const sv=()=>{EVB=+document.getElementById('flEvB').value||0;EVN=Math.max(1,+document.getElementById('flEvN').value||2);EVM=+document.getElementById('flEvM').value||0;try{localStorage.setItem('fl_g_ev',JSON.stringify([EVB,EVN,EVM]))}catch(e){};drawGroup()};
   ['flEvB','flEvN','flEvM'].forEach(id=>document.getElementById(id).onchange=sv);
   document.getElementById('flGEv').onclick=()=>{EVOPEN=!EVOPEN;drawGroup()}}
  const gg=document.getElementById('flGBig');gg.onchange=()=>{const v=gg.value.trim();GBIG=(v===''||!(+v>0))?0:Math.max(1,+v);try{localStorage.setItem('fl_g_big2',GBIG?String(GBIG):'')}catch(e){};drawGroup()};
  const gb=document.getElementById('flGBias');gb.onchange=()=>{GBIAS=gb.value.trim();try{localStorage.setItem('fl_g_bias',GBIAS)}catch(e){};drawGroup()};
  document.getElementById('flGLong').onclick=()=>{GLONG=!GLONG;try{localStorage.setItem('fl_g_long',GLONG?'1':'0')}catch(e){};drawGroup()};
  const gi=document.getElementById('flGMin');gi.onchange=()=>{GMIN=Math.max(0,+gi.value||0);try{localStorage.setItem('fl_g_min',GMIN)}catch(e){};drawGroup()};
  const h=document.getElementById('flRcHd'),sub={n:'幾個',amt:'布局',pct:'剩幾%',chg:'漲跌',d:'日期',b:'20MA'};
  if(h)h.innerHTML='<tr>'+GC.map(x=>{if(x[2]==='x')return `<th class="l nos ivh" title="最近 ${D.inv?D.inv.days.length:24} 個交易日，這幾個分點每天的買賣超：金色＝買超、暗綠＝賣超、灰點＝那天沒買賣；金線＝累計庫存">庫存走勢<small>近${D.inv?D.inv.days.length:24}日</small></th>`;const on=GS.k===x[0];return `<th class="${x[2]==='t'?'l ':''}nos rcs${on?' on':''}" data-gk="${x[0]}">${x[0]==='amt'?'金額':x[0]==='pct'?'庫存':x[0]==='chg'?'至今':x[0]==='d'?'最近':x[1]}${on?`<i class="ra">${GS.d<0?'▼':'▲'}</i>`:''}${sub[x[0]]?`<small>${sub[x[0]]}</small>`:''}</th>`}).join('')+'</tr>';
  if(h)h.onclick=e=>{const th=e.target.closest('th[data-gk]');if(!th)return;const k=th.dataset.gk,d0=GC.find(x=>x[0]===k)[2]==='t'?1:-1;
    if(GS.k!==k){GS.k=k;GS.d=d0}else if(GS.d===d0)GS.d=-d0;else GS.k=null;drawGroup()};
  const pc=v=>v==null?'<td class="dim">—</td>':`<td class="pcc${v<50?' dim':''}"><span class="pb"><i style="width:${Math.min(100,Math.max(0,v))}%"></i></span>${v}</td>`;
  tb.innerHTML=gs.length?gs.map(g=>{const op=GOPEN.has(g.s);
    return `<tr class="gr${op?' open':''}" data-g="${g.s}"><td class="l"><span class="dim" style="font-size:10px;margin-right:4px">${op?'▾':'▸'}</span><a class="gs" href="./#${g.s}&d=${g.d0.replace(/\//g,'-')}&brs=${encodeURIComponent([...g.br].join(','))}" target="_blank" rel="noopener" title="在潛龍鏡打開 ${g.s}，自動勾好這幾個飆股手分點"><b>${g.s}</b> ${esc(g.nm)}</a>${window.Cls&&Cls.selfTag?Cls.selfTag(g.s):''}${g.eb.size?EVT(null):''}${g.gb.size?(()=>{let m=null;for(const b of g.gb){const k=kmOf(b,g.s);if(k&&k[0]<=Math.max(15,k[2]||0)&&!k[1]&&(!m||k[0]<m[0]))m=k}return BIGK(m)})():''}${window.Z4?Z4.tag(g.s):''}${window.HiWin?HiWin.html(g.s):''}</td>${(()=>{const sr=invSum([...g.br],g.s);return `<td class="l iv" title="${esc(invTip(sr,g.s+' '+g.nm+'：這 '+g.br.size+' 個分點合計',g.s))}">${invSvg(sr,g.s)}</td>`})()}<td class="${g.n>=2?'gd':g.n?'':'dim'}">${g.n||'—'}</td><td title="現在還剩 ${Math.round(g.inv).toLocaleString()} 張 × 布局均價＝${wan(g.amt)}\n布局時買超 ${g.lot.toLocaleString()} 張＝${wan(g.amt0)}">${wan(g.amt)}</td><td class="l cd">${g.d.slice(5)}</td><td class="cd">${g.px==null?'—':g.px>=100?g.px.toFixed(1):g.px.toFixed(2)}</td><td class="${rc(g.chg)}">${f2(g.chg)}</td><td class="${g.b==null?'dim':g.b>=10?'up':'dim'}">${g.b==null?'—':f1(g.b)}</td>${pc(g.pct)}</tr>`+
     (op?g.ev.map(e=>{const v=e[8]==null||!e[4]?null:Math.max(0,Math.round(e[8]/e[4]*100));return `<tr class="gx"><td class="l" style="padding-left:22px"><a class="gb" data-b="${esc(e[3])}" title="在左邊排行找這個分點${D.hold&&D.hold[e[3]]!=null?`・平常抱 ${D.hold[e[3]]} 天`:''}">${esc(e[3])}</a>${FS.has(e[3])?'':(isEv(e)?EVT(evp(e),null):'')+(isBig(e)?BIGK(kmOf(e[3],e[1])):'')}</td>${(()=>{const sr=invSer(e[3],e[1]);return `<td class="l iv" title="${esc(invTip(sr,e[3],e[1]))}">${invSvg(sr,e[1])}</td>`})()}<td></td>${(()=>{const iv=Math.max(0,Math.min(e[8]??e[4],e[4]*3));return `<td class="dim" title="現在還剩 ${Math.round(iv).toLocaleString()} 張 × 布局均價 ${e[5]}\n布局時買超 ${e[4].toLocaleString()} 張＝${wan(e[4]*e[5]/10)}">${wan(iv*e[5]/10)}</td>`})()}<td class="l cd"><a class="jd" href="./#${e[1]}&d=${e[0].replace(/\//g,'-')}&brs=${encodeURIComponent(e[3])}" target="_blank" rel="noopener" title="在潛龍鏡打開這天、只勾這個分點">${e[0].slice(5)}</a></td><td class="cd">${e[5]}</td><td class="${rc(LC(e))}">${f2(LC(e))}</td><td></td>${pc(v)}</tr>`}).join(''):'')}).join('')
    :`<tr><td colspan="9" class="empty">${r0.length?'沒有金額到門檻的股票':'最近 20 天沒有'+HL(H)+'飆股手布局'}</td></tr>`;
  tb.onclick=e=>{const b=e.target.closest('a.gb');if(b){e.preventDefault();const q=document.getElementById('flQ');if(q){q.value=b.dataset.b;q.dispatchEvent(new Event('input',{bubbles:true}));q.scrollIntoView({block:'center',behavior:'smooth'})}return}
    if(e.target.closest('a'))return;const tr=e.target.closest('tr.gr');if(!tr)return;const s=tr.dataset.g;GOPEN.has(s)?GOPEN.delete(s):GOPEN.add(s);drawGroup()};
}
function drawRecent(keep){
  if(GRP)return drawGroup();
  const all=D.recent||[],tb=document.querySelector('#flRc tbody'),by={};
  D.br.forEach(a=>by[a[0]]=a[2+HI]);
  const FS=new Set(rows.filter(x=>(flt==='all'||!x.fx)&&isFly(x.lo)&&!x.dt).map(x=>x.b)),r0=all.filter(e=>(rows.length?FS.has(e[3]):e[7].includes(H))&&!e[9]&&(e[8]==null||!e[4]||e[8]/e[4]*100>=MINPCT)),r=r0.filter(e=>rcPass(e,by[e[3]]));
  if(RS.k){const c=RC.find(x=>x[0]===RS.k);r.sort((x,y)=>{const u=c[3](x,by[x[3]]),v=c[3](y,by[y[3]]);if(u==null&&v==null)return 0;if(u==null)return 1;if(v==null)return -1;return (u<v?-1:u>v?1:0)*RS.d})}
  const nf=Object.keys(RF).length;
  document.getElementById('flCn').innerHTML=`${r.length===r0.length?r0.length+' 筆':r.length+' / '+r0.length+' 筆'}${nf?` <button type="button" class="rcx rcc" title="清掉全部篩選">清除篩選</button>`:''}`;
  if(!keep)rcHead();else document.querySelectorAll('#flRcHd .rcf').forEach(b=>b.classList.toggle('on',rcOn(b.dataset.rf)));
  tb.innerHTML=r.length?r.map(e=>{const p=by[e[3]];return `<tr data-s="${e[1]}&d=${e[0].replace(/\//g,'-')}&br=${encodeURIComponent(e[3])}"><td class="l cd">${e[0].slice(5)}</td><td class="l"><b>${e[1]}</b> ${esc(e[2])}${window.Z4?Z4.tag(e[1]):''}${window.HiWin?HiWin.html(e[1]):''}</td><td class="l">${esc(e[3])}</td><td>${e[4].toLocaleString()}</td><td class="cd">${e[5]}</td><td class="${rc(LC(e))}">${f2(LC(e))}</td>${(()=>{const v=e[8]==null||!e[4]?null:Math.round(e[8]/e[4]*100);return v==null?'<td class="dim">—</td>':`<td class="${v<50?'dim':''}" title="${e[8]<=0?'布局的張數已經賣光':`現在庫存 ${e[8].toLocaleString()} 張／布局 ${e[4].toLocaleString()} 張`}（只算它擠進這檔前15大買賣的日子，小量賣出可能沒算到）">${v<=0?'0':v}</td>`})()}</tr>`}).join(''):(r0.length?`<tr><td colspan="7" class="empty">沒有符合篩選的布局</td></tr>`:`<tr><td colspan="7" class="empty">最近 20 天沒有${HL(H)}飆股手布局</td></tr>`);
  tb.onclick=e=>{const tr=e.target.closest('tr[data-s]');if(tr)window.open('./#'+tr.dataset.s,'_blank','noopener')};
  const hd=document.getElementById('flRcHd');if(hd)hd.onclick=e=>{const fb=e.target.closest('.rcf');if(fb){e.stopPropagation();rcPop(fb.dataset.rf,fb);return}
    const th=e.target.closest('th[data-rk]');if(!th)return;const k=th.dataset.rk,d0=RC.find(x=>x[0]===k)[2]==='t'?1:-1;
    if(RS.k!==k){RS.k=k;RS.d=d0}else if(RS.d===d0)RS.d=-d0;else RS.k=null;drawRecent()};
  const cx=document.querySelector('#flCn .rcc');if(cx)cx.onclick=()=>{RF={};rcSave();drawRecent()};
}
// 12/29：盤中熱度重算後（cls-live）重畫熱門族群標籤；原本這行放在 startFly 外面，找不到 drawGroup，標籤一直停在收盤資料
document.addEventListener('cls-live',()=>{const t=document.getElementById('flCn');if(t&&t.offsetParent&&D)try{drawGroup()}catch(e){console.warn(e)}});
// 12/30：盤中乖離、現價（zl.html 每次報價更新送 zl-live）→ 布局表的至今漲跌、乖離欄和乖離≤ 篩選跟著動；最快 5 秒重畫一次
let ZLT=0,ZLP=null;document.addEventListener('zl-live',()=>{if(ZLP)return;ZLP=setTimeout(()=>{ZLP=null;ZLT=Date.now();const t=document.getElementById('flCn');if(t&&t.offsetParent&&D)try{drawGroup()}catch(e){console.warn(e)}},Math.max(0,5000-(Date.now()-ZLT)))});
}
const want=location.hash.slice(1)||localStorage.getItem('zl_tab');if(mine[want]&&!(NOHW&&want==='hw'))show(want);
})();
