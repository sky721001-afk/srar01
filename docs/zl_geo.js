/* 金翠榜的「地緣偷吃」切換（預覽）：讀 data/geo/group_rank.json、fingerprints.json、group_bt.json，雲端每晚算好 */
(function(){
const BASE='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/geo/';
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f1=v=>v==null?'':(Math.round(v*10)/10).toFixed(1);
const sg=(v,d)=>v==null?'<span class="dim">—</span>':`<span class="${v>0?'up':v<0?'dn':'dim'}">${v>0?'+':''}${d?f1(v):Math.round(v).toLocaleString()}</span>`;
const S=Object.assign({t:'zl',w:'40',quiet:false,track:false,known:false},JSON.parse(localStorage.getItem('zl_geo')||'{}'));
const save=()=>localStorage.setItem('zl_geo',JSON.stringify(S));
let R=null,FP=null,BT=null,Q='',open=null,NAMES={};
const t=Math.floor(Date.now()/60000),get=f=>fetch(BASE+f+'?t='+t,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null);

function tab(x){S.t=x;save();document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.t===x));
  $('zlSec').hidden=x!=='zl';$('geoSec').hidden=x!=='geo';if(x==='geo')load();}
document.querySelectorAll('#tabs button').forEach(b=>b.addEventListener('click',()=>tab(b.dataset.t)));
let loaded=null;
function load(){if(loaded)return loaded;$('gn').textContent='讀取中…';
  loaded=Promise.all([get('group_rank.json'),get('fingerprints.json'),get('group_bt.json'),window.GeoBr?GeoBr.load():null]).then(([a,b,c])=>{R=a;FP=b;BT=c;render();cards()});return loaded}

function rows(){
  if(!R)return [];let a=(R.rank[S.w]||[]).slice();
  if(S.quiet)a=a.filter(r=>r.chg!=null&&Math.abs(r.chg)<=10&&r.ma!=null&&Math.abs(r.ma)<=5);
  if(S.track)a=a.filter(r=>r.tn>=5);
  if(S.known)a=a.filter(r=>r.kn||r.same);
  if(Q){const q=Q.toLowerCase();a=a.filter(r=>(r.c+r.n).toLowerCase().includes(q)||r.m.some(m=>m[0].includes(Q)))}
  return a;
}
function spark(cum,px){const w=108,h=28,n=cum.length;if(n<2)return '';
  const c0=Math.min(0,...cum),c1=Math.max(1,...cum),p0=Math.min(...px),p1=Math.max(...px);
  const X=i=>(i/(n-1)*w).toFixed(1),Y=v=>(h-1-(v-c0)/(c1-c0)*(h-2)).toFixed(1),PY=v=>(h-1-(v-p0)/((p1-p0)||1)*(h-2)).toFixed(1);
  return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path d="M0 ${Y(0)} ${cum.map((v,i)=>`L${X(i)} ${Y(v)}`).join(' ')} L${w} ${Y(0)}Z" fill="rgba(243,195,91,.18)"/><path d="${cum.map((v,i)=>`${i?'L':'M'}${X(i)} ${Y(v)}`).join(' ')}" fill="none" stroke="#f3c35b" stroke-width="1.4"/><path d="${px.map((v,i)=>`${i?'L':'M'}${X(i)} ${PY(v)}`).join(' ')}" fill="none" stroke="#c5ccd6" stroke-width="1" opacity=".8"/></svg>`}
function render(){
  if(!R){$('gn').textContent='資料還沒準備好（雲端第一次計算中）';$('gtb').innerHTML='';return}
  document.querySelectorAll('#gW button').forEach(b=>b.classList.toggle('on',b.dataset.w===S.w));
  $('gQuiet').classList.toggle('on',S.quiet);$('gTrack').classList.toggle('on',S.track);$('gKnown').classList.toggle('on',S.known);
  const a=rows();
  $('gn').textContent=`${R.date} · ${a.length} 組`;
  const head=`<thead><tr><th class="nos">#</th><th class="l nos">股票</th><th class="l nos">同一組人</th><th class="nos">群組買超<small>張</small></th><th class="nos">佔量比</th><th class="nos">同步<small>天</small></th><th class="nos">離公司<small>km</small></th><th class="nos">低買高賣<small>高賣/次數</small></th><th class="nos">期間漲跌</th><th class="nos">離月線</th><th class="nos">離高點</th><th class="nos l">累計買超 vs 股價</th></tr></thead>`;
  $('gtb').innerHTML=head+'<tbody>'+a.map((r,i)=>{
    const jt=r.jt?`<small class="${r.same?'same':''}" title="${esc((r.jt[1]||[]).join('、'))}">${r.same?'同集團＋同組分點 · ':''}${esc(r.jt[0]||'相關：'+(r.jt[1]||[]).slice(0,3).join('、'))}</small>`:'';
    const kn=r.kn?`<small class="same" style="color:#c792ea">${esc(r.kn)}</small>`:'';
    const mem=r.m.map(m=>m[0]).join('、');
    return `<tr data-i="${i}" tabindex="0"><td class="rk">${i+1}</td><td class="l nm"><b>${esc(r.c)} ${esc(r.n)}</b>${kn}${jt}</td>
      <td class="gm" title="${esc(mem)}"><b style="color:#f3c35b">${esc(r.area)} ${r.m.length} 家</b>${esc(mem)}</td>
      <td class="up" style="font-weight:600">${sg(r.net)}</td><td>${f1(r.share)}</td><td>${r.sync}</td>
      <td>${r.dmin==null?'<span class="dim">—</span>':`<span style="color:${r.dmin<=10?'#f3c35b':'#c5ccd6'}">${f1(r.dmin)}</span><small class="dim" style="display:block;font-size:11px">平均 ${f1(r.davg)}</small>`}</td>
      <td class="tr">${r.tn?`<span style="color:${r.lo>=50?'#ff5d52':r.tw/r.tn>=.5?'#f3c35b':'#8a93a0'};font-weight:600">${r.tw}/${r.tn}</span><small>${f1(r.tw/r.tn*100)}</small>`:'<span class="dim">還沒有</span>'}</td>
      <td>${sg(r.chg,1)}</td><td>${sg(r.ma,1)}</td><td>${sg(r.hi,1)}</td><td class="sp">${spark(r.cum,r.px)}</td></tr>`+
      (open===r.c+S.w?detail(r):'')}).join('')+'</tbody>';
  if(!a.length)$('gtb').innerHTML=head+`<tbody><tr><td colspan="12" class="empty">這個條件下沒有群組</td></tr></tbody>`;
  if(open){const r=a.find(x=>x.c+S.w===open);if(r)drawDetail(r)}
}
function detail(r){
  return `<tr class="gx"><td colspan="12"><div class="wrapx"><div><canvas class="mp" id="gxm"></canvas><div class="lg"><span style="color:#f3c35b">★</span> 公司　<span style="color:#f0443a">●</span> 群組分點（大小＝買超張數，虛線連到公司）</div></div>
    <div><canvas class="cv2" id="gxc"></canvas><div class="lg"><span style="color:#f3c35b">━</span> 這組每天加起來的累計買超　<span style="color:#c5ccd6">━</span> 股價（${S.w} 個交易日）</div>
    <p class="ml">${r.m.map(m=>`<b>${esc(m[0])}</b> ${sg(m[1])} 張（買 ${m[2].toLocaleString()} 賣 ${m[3].toLocaleString()}）${m[4]!=null?` · 離公司 ${f1(m[4])} km`:''}${m[7]?` · 過去偷吃 ${m[8]}/${m[7]} 高賣`:''}`).join('<br>')}</p>
    <a href="index_geo.html#${esc(r.c)}${r.d0?"@"+r.d0+"-"+r.d1:""}">在潛龍鏡（預覽）打開 ${esc(r.c)} ${esc(r.n)} →</a></div></div></td></tr>`}
function drawDetail(r){
  const mp=$('gxm'),cv=$('gxc');if(!mp||!window.GeoBr)return;
  const buy=r.m.map(m=>({n:m[0],net:m[1]}));
  r.m.forEach(m=>{if(!GeoBr.br[m[0]])GeoBr.br[m[0]]={lat:m[5],lng:m[6],p:2}});
  GeoBr.drawMap(mp,{code:r.c,buy,sell:[],groups:[{mem:buy}],near:10});
  GeoBr.drawCurve(cv,r.cum,r.px,null,'#f3c35b');
}
$('gtb').addEventListener('click',e=>{const tr=e.target.closest('tr[data-i]');if(!tr||e.target.closest('a'))return;const r=rows()[+tr.dataset.i];const k=r.c+S.w;open=open===k?null:k;render()});
$('gtb').addEventListener('keydown',e=>{if(e.key==='Enter'){const tr=e.target.closest('tr[data-i]');if(tr)tr.click()}});
document.querySelectorAll('#gW button').forEach(b=>b.addEventListener('click',()=>{S.w=b.dataset.w;save();open=null;render()}));
$('gQuiet').addEventListener('click',()=>{S.quiet=!S.quiet;save();render()});
$('gTrack').addEventListener('click',()=>{S.track=!S.track;save();render()});
$('gKnown').addEventListener('click',()=>{S.known=!S.known;save();render()});
$('gq').addEventListener('input',e=>{Q=e.target.value.trim();render()});
addEventListener('resize',()=>{if(open&&R){const r=rows().find(x=>x.c+S.w===open);if(r)drawDetail(r)}});

function cards(){
  // 已命名組合出現在哪些股票
  const kh=FP&&FP.known||{};
  $('gKnownCard').innerHTML=Object.keys(kh).length?Object.entries(kh).map(([nm,list])=>`<h3>${esc(nm)}<small>這組分點有 3 家以上一起偷吃過的股票（${FP.range[0]}～${FP.range[1]}）</small></h3>
    <table><thead><tr><th class="l nos">股票</th><th class="nos">期間</th><th class="l nos">出現的分點</th><th class="nos">之後60日最高</th></tr></thead><tbody>${list.slice(0,12).map(x=>`<tr onclick="location.href='index_geo.html#${esc(x[0])}'"><td class="l"><b>${esc(x[0])} ${esc(x[1])}</b>${x[6]?'<small style="display:block;color:#c792ea;font-weight:700">同集團＋同組分點</small>':''}</td><td>${esc(x[2].slice(2))}～${esc(x[3].slice(5))}</td><td class="l" style="font-size:12px;color:#aeb4bd;white-space:normal">${x[4].map(esc).join('、')}</td><td>${x[5]==null?'<span class="dim">還沒到</span>':sg(x[5],1)}</td></tr>`).join('')}</tbody></table>`).join('')
    :'<h3>已命名組合</h3><p>還沒有命名的分點組合。</p>';
  // 回測
  if(BT&&BT.cases){const c=BT.cases;
    $('gBtCard').innerHTML=`<h3>回測<small>${esc(BT.range[0])}～${esc(BT.range[1])}，每 ${BT.step} 個交易日看一次，期間 ${BT.window} 日</small></h3>
      <table><thead><tr><th class="l nos">情況</th><th class="nos">次數</th><th class="nos">20日勝率</th><th class="nos">20日平均</th><th class="nos">20日內突破<small>60日高</small></th><th class="nos">60日平均</th></tr></thead><tbody>${
      Object.entries(c).map(([k,v])=>`<tr><td class="l" style="white-space:normal;font-size:12.5px">${esc(k)}</td><td>${(v.n||0).toLocaleString()}</td><td>${f1(v.w20)}</td><td>${sg(v.r20,1)}</td><td>${f1(v.brk)}</td><td>${v.n60?sg(v.r60,1):'<span class="dim">—</span>'}</td></tr>`).join('')}</tbody></table>
      <p>勝率、報酬用當天收盤進場算；低買高賣紀錄只用當天以前已經有結果的，不偷看未來。分點資料還在回補，更早的日子補進來會重算。</p>`}
  else $('gBtCard').innerHTML='<h3>回測</h3><p>雲端計算中。</p>';
  // 重複出現的分點組合
  const fam=FP&&FP.families||[];
  $('gFpCard').innerHTML=`<h3>重複出現的分點組合<small>同一組分點（3 家以上）在不同股票都一起偷吃過，像是同一批人換股操作；共 ${fam.length} 組</small></h3>`+(fam.length?
    `<table><thead><tr><th class="nos">#</th><th class="l nos">核心分點</th><th class="nos">地區</th><th class="nos">股票數</th><th class="l nos">出現過的股票（新到舊）</th></tr></thead><tbody>${fam.slice(0,20).map((f,i)=>`<tr style="cursor:default"><td class="rk">${i+1}</td><td class="l" style="white-space:normal;font-size:12.5px;color:#f3c35b">${f.core.slice(0,7).map(esc).join('、')}${f.core.length>7?` 等 ${f.core.length} 家`:''}</td><td>${esc(f.area)}</td><td>${f.n}</td><td class="l" style="white-space:normal;font-size:12.5px">${f.eps.slice(0,8).map(e=>`<a href="index_geo.html#${esc(e[0])}" style="color:#c5ccd6;text-decoration:none">${esc(e[0])} ${esc(e[1])}</a> <small class="dim">${esc(e[2].slice(2,7))}</small>`).join('、')}</td></tr>`).join('')}</tbody></table>`:'<p>還沒有找到。</p>');
  $('gNote').innerHTML=R?`同一組人 = 3 家以上分點，彼此 ${R.rule.radius} 公里內，同一段期間各自買超 ≥ ${R.rule.min_lot} 張且 ≥ 成交量 ${R.rule.min_share}%、賣出 ≤ 買進的 ${R.rule.max_sell}%、買超 ≥ ${R.rule.min_days} 天。同步 = 群組裡 2 家以上同一天都買超的天數。離公司 = 群組分點到公司登記地址最近的距離（金字 = 10 公里內），地址轉座標用 OpenStreetMap，大多準到同一條路。<br>
    低買高賣 = 群組分點過去每次「偷吃」（40 日、同樣條件）之後 ${R.rule.ep_h} 個交易日內，賣超累計到一半時賣出均價比偷吃成本高 = 高賣；和高勝率分點同一套「賣一半、比價格」的規則，起點換成偷吃，因為地方分點單日很少到 1,000 萬大買門檻。紅字 = 信心下限 ≥ 50、金字 = 高賣過半。<br>
    集團：手動清單（data/geo/conglomerates.csv，每檔寫出處）優先，其他用公司互動的直接投資關係。紫字「同集團＋同組分點」= 你命名過的分點組合，出現在同集團的另一檔。點一列打開地圖和累計買超圖。`:'';
}
if(S.t==='geo'||location.hash==='#geo')tab('geo');
})();
