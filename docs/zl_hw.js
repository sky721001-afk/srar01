/* 金翠榜「高勝率分點」切換：每個分點大買後的勝率排行（資料 data/hiwin/hiwin.json，hiwin.py 每晚算好）。
   放在金翠榜上方的切換裡（和主力排行、地緣偷吃同一排）。只要 HTML 裡有 #tabs 和 #zlSec，這支會自己加按鈕和區塊。
   網址加 #hw 直接打開這個切換。 */
(function(){
const tabs=document.getElementById('tabs');if(!tabs)return;
const st=document.createElement('style');st.textContent='#hwQ{font:inherit;font-size:14px;background:#0f1216;border:1px solid #333b45;border-radius:7px;color:var(--ink);padding:4px 10px;width:9.5em;margin-left:auto}#hwQ:focus{outline:none;border-color:var(--gold)}\n#hwSec .hbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:0 2px 12px}\n#hwSec .hbar .hl{font-size:14px;color:var(--mute)}\n#hwSec .hbar .hn{font-size:12.5px;color:var(--mute);font-variant-numeric:tabular-nums}\n#hwSec .seg.big button{font-size:14px;padding:4px 16px}\n#hwSec .seg.big button.on{background:#1d1910;color:var(--gold);box-shadow:inset 0 0 0 1px #5a4a22}\n#hwSec td.hz{text-align:left}\n#hwSec .hc{display:inline-block;min-width:2.4em;text-align:right;font-size:12px;color:#5d6672;margin-right:2px}\n#hwSec .hc.y{color:#c5ccd6}.hc.m{color:var(--gold);font-weight:700}.hc.cur{text-decoration:underline;text-underline-offset:3px;text-decoration-color:#5a4a22}\n#hwSec .cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}\n@media(max-width:900px){#hwSec .cards{grid-template-columns:repeat(2,minmax(0,1fr))}}\n#hwSec .card{background:linear-gradient(180deg,var(--pan2),var(--pan));border:1px solid var(--line);border-radius:10px;padding:10px 14px 10px}\n#hwSec .card .lb{font-size:13px;color:var(--mute)}\n#hwSec .card .num{font-size:28px;font-weight:800;line-height:1.15;color:var(--gold);font-variant-numeric:tabular-nums}\n#hwSec .card .num small{font-size:14px;font-weight:500;color:var(--mute);margin-left:6px}\n#hwSec .card .sub{font-size:12.5px;color:var(--mute);font-variant-numeric:tabular-nums;margin-top:2px}\n#hwSec .card .sub b{color:var(--ink);font-weight:600}\n#hwSec details.how{margin-top:12px;background:var(--pan);border:1px solid var(--line);border-radius:10px;padding:0 14px}\n#hwSec details.how summary{cursor:pointer;padding:9px 0;color:var(--gold);font-weight:700;font-size:14.5px}\n#hwSec details.how ol{margin:0 0 12px;padding-left:22px;font-size:13.5px;color:#c5ccd6;line-height:1.85}\n#hwSec details.how b{color:var(--ink)}\n#hwSec .grid2{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:14px;margin-top:14px;align-items:start}\n@media(max-width:1100px){#hwSec .grid2{grid-template-columns:minmax(0,1fr)}}\n#hwSec td.br b{font-weight:700}\n#hwSec td.br .fx{font-size:11px;color:#6c7684;margin-left:5px}\n#hwSec td.br .hi{font-size:11.5px;font-weight:800;color:var(--gold);margin-left:6px}\n#hwSec tbody tr.r{cursor:pointer}\n#hwSec tbody tr.r.open td{background:#191e25}\n#hwSec tr.ex td{background:#101317;padding:6px 10px 10px 3.6em;text-align:left;white-space:normal}\n#hwSec tr.ex table{width:auto;font-size:13px}\n#hwSec tr.ex th{position:static;background:none;cursor:default;font-size:12px;padding:3px 10px 3px 0;text-align:right}\n#hwSec tr.ex th.l{text-align:left}\n#hwSec tr.ex td.e{background:none;border-bottom:1px solid #1a1f26;padding:3px 10px 3px 0;text-align:right;white-space:nowrap}\n#hwSec tr.ex td.e.l{text-align:left}\n#hwSec tr.ex a{color:var(--ink);text-decoration:none}tr.ex a:hover{color:var(--gold)}\n#hwSec .tag{font-size:12px}\n#hwSec .tag.h{color:var(--up)}.tag.l{color:var(--dn)}.tag.k{color:var(--mute)}\n#hwSec .up{color:var(--up)}#hwSec .dn{color:var(--dn)}#hwSec .dim{color:var(--mute)}#hwSec .gd{color:var(--gold);font-weight:700}\n#hwSec tbody tr.r{cursor:pointer}#hwSec tbody tr.r:hover td{background:#1b2027}#hwRc tbody tr{cursor:pointer}#hwRc tbody tr:hover td{background:#1b2027}\n#hwSec .list{margin-top:0}#hwSec .tw{max-height:calc(100vh - 120px)}#hwSec .bar h2{color:var(--gold)}';document.head.appendChild(st);
const btn=document.createElement('button');btn.dataset.t='hw';btn.textContent='高勝率分點';
const first=tabs.querySelector('button');first.after(btn);
const sec=document.createElement('div');sec.id='hwSec';sec.hidden=true;sec.innerHTML='<div class="hbar"><span class="hl">週期</span><div class="seg big" id="hwSegP"></div><span class="hn" id="hwHn"></span></div>\n  <div class="cards" id="hwCards"></div>\n\n  <details class="how"><summary>怎麼算的</summary><ol id="hwHow"></ol></details>\n\n  <div class="grid2">\n    <section class="list">\n      <div class="bar">\n        <h2>分點勝率排行</h2><span class="n" id="hwRn"></span>\n        <div class="seg" id="hwSegF"><button data-f="br" class="on">只看分點</button><button data-f="all">含外資・總公司</button></div>\n        <div class="seg" id="hwSegH"><button data-h="" class="on">全部</button><button data-h="1">只看高勝率</button></div>\n        <input id="hwQ" type="search" placeholder="找分點" aria-label="找分點">\n      </div>\n      <div class="tw"><table id="hwRk"><thead></thead><tbody></tbody></table></div>\n      <button class="more" id="hwMore" hidden>再顯示 50 個</button>\n    </section>\n\n    <section class="list">\n      <div class="bar"><h2>最近 20 天高勝率分點買進</h2><span class="n" id="hwCn"></span></div>\n      <div class="tw"><table id="hwRc"><thead><tr><th class="l nos">日期</th><th class="l nos">股票</th><th class="l nos">分點</th><th class="nos">買超<small>張</small></th><th class="nos">進場價</th><th class="nos">至今<small>漲跌</small></th><th class="nos">分點勝率<small id="hwRcH">1月</small></th></tr></thead><tbody></tbody></table></div>\n    </section>\n  </div>\n  <p class="note">這裡選的週期也會用在各頁股名旁的「高」標籤（同一台裝置記得住）。分點資料還在往前補（目標 3 年），補完會重算一次，排名會變。進場價用大買當天收盤價估，不是分點真正成本。</p>\n';
document.getElementById('zlSec').after(sec);
let started=false;
function show(on){sec.hidden=!on;if(on){tabs.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b===btn));
  ['zlSec','geoSec'].forEach(id=>{const e=document.getElementById(id);if(e)e.hidden=true;});localStorage.setItem('zl_tab','hw');if(!started){started=true;start();}}}
btn.addEventListener('click',()=>show(true));
tabs.addEventListener('click',e=>{const b=e.target.closest('button');if(b&&b!==btn){sec.hidden=true;localStorage.setItem('zl_tab',b.dataset.t);
  const z=document.getElementById('zlSec');if(b.dataset.t==='zl'&&z){z.hidden=false;tabs.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));}}});
function start(){

const BASE=location.search.includes('local')?'../data/':'https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/';
let D,rows=[],shown=50,sortK='lo',asc=false,flt='br',onlyHi=false,q='',H=20,HI=2;
const COLS=[
  ['rk','#','rk'],['b','分點','l'],['n','筆數'],['k','檔數'],
  ['w','勝率'],['r','平均報酬'],['x','超額報酬','','減大盤'],['hs','低買高賣','','期內賣在買價上'],['lo','信心下限','','勝率'],['hz','各週期勝率','l nos','5日 10日 1月 3月 半年']];
const f1=v=>v==null?'—':(+v).toFixed(1), f2=v=>v==null?'—':(v>0?'+':'')+(+v).toFixed(2);
const rc=v=>v==null?'dim':v>0?'up':v<0?'dn':'dim';
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const HL=h=>(D.HN||{})[h]||h+'日';
function winCls(v){const b=D.base[H].w;return v==null?'dim':v>=60?'gd':v<b?'dim':''}

fetch(BASE+'hiwin/hiwin.json?t='+Date.now(),{cache:'no-cache'}).then(r=>r.json()).then(d=>{D=d;init()}).catch(e=>{document.getElementById('upd').textContent='讀不到資料';});

function init(){
  const saved=+localStorage.getItem('hiwin_h');H=D.H.includes(saved)?saved:(D.H.includes(20)?20:D.H[0]);
  document.getElementById('upd').textContent=`分點資料 ${D.range[0]} ～ ${D.range[1]}（${D.days} 天）・算好 ${D.updated}`;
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
  rows=D.br.map(a=>{const p=a[2+HI];return p?{b:a[0],fx:a[1],n:p[0],k:p[1],w:p[2],r:p[3],x:p[4],hs:p[5],lo:p[6],all:a.slice(2)}:null}).filter(Boolean);
  rows.sort((a,b)=>b.lo-a.lo||b.r-a.r).forEach((x,i)=>x.rk=i+1);
  document.getElementById('hwCards').innerHTML=
   card(`有${L}結果的大買`,b.n.toLocaleString(),'筆',`總共 <b>${ru.events.toLocaleString()}</b> 筆大買・${D.days} 個交易日`)+
   card('全部大買的平均',f1(b.w),`${L}勝率`,`平均${L}報酬 <b class="${rc(b.r)}">${f2(b.r)}</b>`)+
   card('高勝率分點',D.high[H],'個',`排名 <b>${D.ranked[H]}</b> 個（至少 ${ru.min_n} 筆、${ru.min_stocks} 檔）・信心下限 ≥ ${ru.high_lo}`)+
   card('驗證：前半選、後半看',!v||v.w==null?'—':f1(v.w),`${L}勝率`,!v?'資料還不夠長':v.w==null?`前半段挑不出達標的分點，資料補滿 3 年後再看`:`前半選出 <b>${v.picked}</b> 個，後半 ${v.n} 筆・同期平均 <b>${f1(v.base_w)}</b>`);
  document.getElementById('hwHow').innerHTML=[
   `<b>大買</b>：某分點某天在某檔的買超張數 ≥ 該股前 20 日平均量的 ${ru.ratio*100}%，而且買超金額 ≥ ${ru.value/1e4} 萬。同一分點同一檔 ${ru.gap} 個交易日內只算第一次（連買好幾天算同一波）。`,
   `<b>報酬</b>：用大買當天收盤價當進場價，看第 ${H} 個交易日（${L}）的收盤。<b>勝率</b>＝漲的筆數比例。<b>超額</b>＝同期間減掉加權（上櫃減櫃買）。週期可以在上面切換：5日、10日、1月（20 天）、3月（60 天）、半年（120 天）。`,
   `<b>低買高賣</b>：${L}內，這個分點在賣超前 15 裡賣掉買進量的一半，賣出那幾天的收盤均價比進場價高的比例（還沒賣到一半的算抱著）。`,
   `<b>排名</b>：每個週期各自用勝率的 95% 信心下限排，筆數少的會被往下拉，避免只買幾次剛好都漲的分點排前面。至少 ${ru.min_n} 筆、${ru.min_stocks} 檔不同股票才排名。信心下限 ≥ ${ru.high_lo} 算高勝率（全部大買平均是 ${f1(b.w)}）。`,
   !v||v.w==null?`<b>驗證</b>：${L}的資料還不夠長，前半段挑不出達標的分點，等 3 年資料補完再驗證。`:`<b>驗證</b>：只用 ${v.split} 以前的資料選出 ${v.picked} 個高勝率分點，在之後沒用來選的資料裡，它們大買 ${v.n} 筆，${L}勝率 ${f1(v.w)}、平均 ${f2(v.r)}；同期間全部大買是 ${f1(v.base_w)}、${f2(v.base_r)}。`,
   `<b>外資・總公司</b>：名稱沒有「-」的（例如摩根大通、元大證券），是很多客戶加在一起，不是單一分點，預設不看。`
  ].map(s=>`<li>${s}</li>`).join('');
  document.querySelector('#hwRk thead').innerHTML='<tr>'+COLS.map(c=>{const sub=c[3]||(['w','r','lo'].includes(c[0])?L:'');return `<th data-k="${c[0]}" class="${c[2]||''}">${c[1]}${sub?`<small>${sub}</small>`:''}</th>`}).join('')+'</tr>';
  document.getElementById('hwRcH').textContent=L;
  draw();drawRecent();
}
function card(lb,num,unit,sub){return `<div class="card"><div class="lb">${lb}</div><div class="num">${num}<small>${unit}</small></div><div class="sub">${sub}</div></div>`}
function seg(id,fn){const el=document.getElementById(id);el.onclick=e=>{const b=e.target.closest('button');if(!b)return;el.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));fn(b)}}
function list(){
  let r=rows.filter(x=>(flt==='all'||!x.fx)&&(!onlyHi||x.lo>=D.rule.high_lo)&&(!q||x.b.includes(q)));
  r.sort((a,b)=>{let x=a[sortK],y=b[sortK];if(x==null)return 1;if(y==null)return -1;const c=typeof x==='string'?x.localeCompare(y,'zh-Hant'):x-y;return asc?c:-c});
  return r;
}
function hz(all){return all.map((p,i)=>`<span class="hc${p?(p[6]>=D.rule.high_lo?' m':' y'):''}${i===HI?' cur':''}" title="${HL(D.H[i])}${p?`：勝率 ${f1(p[2])}，${p[0]} 筆，信心下限 ${f1(p[6])}`:'：筆數不夠，沒排名'}">${p?Math.round(p[2]):'—'}</span>`).join('')}
function draw(){
  const r=list(),tb=document.querySelector('#hwRk tbody'),hl=D.rule.high_lo;
  document.getElementById('hwRn').textContent=`${r.length} 個`;
  document.querySelectorAll('#hwRk th').forEach(t=>{t.classList.toggle('s',t.dataset.k===sortK);t.classList.toggle('asc',t.dataset.k===sortK&&asc)});
  tb.innerHTML=r.length?r.slice(0,shown).map(x=>`<tr class="r" data-b="${esc(x.b)}" tabindex="0">
   <td class="rk">${x.rk}</td>
   <td class="l br"><b>${esc(x.b)}</b>${x.lo>=hl?'<span class="hi">高</span>':''}${x.fx?'<span class="fx">外資/總公司</span>':''}</td>
   <td>${x.n}</td><td class="cd">${x.k}</td>
   <td class="${winCls(x.w)}">${f1(x.w)}</td>
   <td class="${rc(x.r)}">${f2(x.r)}</td>
   <td class="${rc(x.x)}">${f2(x.x)}</td>
   <td class="${x.hs>=60?'gd':''}">${f1(x.hs)}</td>
   <td class="${x.lo>=hl?'gd':'dim'}">${f1(x.lo)}</td>
   <td class="hz">${hz(x.all)}</td></tr>`).join(''):'<tr><td colspan="10" class="empty">沒有符合的分點</td></tr>';
  document.getElementById('hwMore').hidden=r.length<=shown;
}
function toggle(tr){
  const nx=tr.nextElementSibling;
  if(nx&&nx.classList.contains('ex')){nx.remove();tr.classList.remove('open');return}
  const ex=(D.examples||{})[tr.dataset.b]||[],nh=D.H.length;
  const row=document.createElement('tr');row.className='ex';
  row.innerHTML=`<td colspan="10">${ex.length?`<table><thead><tr><th class="l">日期</th><th class="l">股票</th><th>買超張</th><th>進場價</th>${D.H.map(h=>`<th>${HL(h)}</th>`).join('')}<th class="l">賣一半</th></tr></thead><tbody>${
    ex.map(e=>{const sd=e[5+nh],sp=e[6+nh];const sv=sd==null?'<span class="tag k">還沒賣一半</span>':`<span class="tag ${sp>e[4]?'h':'l'}">第 ${sd} 天・${sp}</span>`;
      return `<tr><td class="e l">${e[0]}</td><td class="e l"><a href="./#${e[1]}" target="_blank" rel="noopener">${e[1]} ${esc(e[2])}</a></td><td class="e">${e[3].toLocaleString()}</td><td class="e">${e[4]}</td>${D.H.map((h,i)=>`<td class="e ${rc(e[5+i])}">${f1(e[5+i])}</td>`).join('')}<td class="e l">${sv}</td></tr>`}).join('')
  }</tbody></table>`:'<span class="dim">沒有範例</span>'}<div class="dim" style="font-size:12px;margin-top:4px">最近 8 筆大買，各週期的漲跌（— 是還沒到那一天）。賣一半＝大買後第幾天賣掉買進量的一半、那時的賣出均價，紅色＝賣在進場價以上。</div></td>`;
  tr.after(row);tr.classList.add('open');
}
function drawRecent(){
  const all=D.recent||[],tb=document.querySelector('#hwRc tbody'),by={};
  D.br.forEach(a=>by[a[0]]=a[2+HI]);
  const r=all.filter(e=>e[7].includes(H));
  document.getElementById('hwCn').textContent=`${r.length} 筆`;
  tb.innerHTML=r.length?r.map(e=>{const p=by[e[3]];return `<tr data-s="${e[1]}"><td class="l cd">${e[0].slice(5)}</td><td class="l"><b>${e[1]}</b> ${esc(e[2])}</td><td class="l">${esc(e[3])}</td><td>${e[4].toLocaleString()}</td><td class="cd">${e[5]}</td><td class="${rc(e[6])}">${f1(e[6])}</td><td class="${p?winCls(p[2]):'dim'}">${p?f1(p[2]):'—'}<span class="dim" style="font-size:11.5px"> /${p?p[0]:0}筆</span></td></tr>`}).join(''):`<tr><td colspan="7" class="empty">最近 20 天沒有${HL(H)}高勝率分點大買</td></tr>`;
  tb.onclick=e=>{const tr=e.target.closest('tr[data-s]');if(tr)window.open('./#'+tr.dataset.s,'_blank','noopener')};
}

}
if(location.hash==='#hw'||localStorage.getItem('zl_tab')==='hw')show(true);
})();
