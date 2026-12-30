// 潛龍鏡「財報」面板：EPS（業內／業外同一條）、毛利率、營益率、月營收＋年增率，四排疊在一起（照使用者 Excel 版面）
// 資料：data/fin/前兩碼.csv（季：fin_stock.py 從 finance_YYYY.csv 產生）、data/fin/m前兩碼.csv（月營收，創高標籤）
// 用法：頁面放一個 id="finb" 的按鈕，setTitle 時呼叫 FinPanel.set(代號, 名稱)
(function(){
const BASE='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/fin/';
const cache=new Map();
const get=p=>{if(!cache.has(p))cache.set(p,fetch(BASE+p).then(r=>r.ok?r.text():null).catch(()=>null));return cache.get(p)};
const LS=(k,d)=>{try{return localStorage.getItem(k)||d}catch(e){return d}};
const SS=(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}};
let YTH=+LS('fin_yth','20');if(!isFinite(YTH))YTH=20;
let CODE='',NAME='',OPEN=false,Q=[],M=[],QR=LS('fin_qr','all'),MR=LS('fin_mr','48'),hovQ=-1,hovM=-1,seq=0;
const C={grid:'#171a1f',zero:'#2b2f36',axis:'#5a5f68',lab:'#8a8f97',xl:'#5d626b',
  ino:'#a98c3e',nop:'#4f8f8c',eps1:'#8d7a4a',gm:'#4f83b0',gmF:'rgba(79,131,176,.13)',om:'#58a06a',omF:'rgba(88,160,106,.13)',
  yoy:'#4fc3d9',yoyD:'#5b626c',ath:'#c4a35a',y12:'#76828e',hov:'rgba(160,170,185,.07)'};
// 營收柱子和潛龍鏡「營收」副圖同一套顏色：比上月增加暗紅、減少暗綠、創一年以上新高暗金
const RVC={up:'rgba(160,82,76,.5)',upH:'rgba(190,100,92,.72)',dn:'rgba(78,128,98,.5)',dnH:'rgba(96,156,120,.72)',hi:'rgba(176,144,84,.62)',hiH:'rgba(206,170,100,.85)'};
const MONO='"JetBrains Mono",ui-monospace,Consolas,monospace';
const css=`
#finov{position:fixed;inset:0;z-index:50;background:rgba(4,5,7,.72);overflow:auto;padding:14px 16px 20px}
#finov[hidden]{display:none}
.finbox{max-width:1560px;margin:0 auto;background:#0c0d10;border:1px solid #1d2025;border-radius:14px;padding:12px 18px 14px;color:#90949b;font:13px/1.5 "Noto Sans TC","Microsoft JhengHei",sans-serif}
.finhd{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:6px}
.finhd b{font-size:19px;font-weight:700;color:#a6aab1;letter-spacing:.03em}.finhd b em{font-style:normal;color:#6b7079;font-size:14px;font-weight:500;margin-left:8px;letter-spacing:.1em}
.finhd .fsu{color:#5d626b;font-size:11.5px;font-family:${MONO}}
.finseg{display:inline-flex;background:#121317;border:1px solid #23262c;border-radius:8px;padding:2px;gap:2px}
.finseg button{background:transparent;border:0;color:#6b7079;font:500 12px "Noto Sans TC",sans-serif;padding:3px 10px;border-radius:6px;cursor:pointer}
.finseg button:hover{color:#90949b}.finseg button.on{color:#b59c66;background:rgba(201,166,90,.07);box-shadow:inset 0 0 0 1px rgba(201,166,90,.2)}
.finx{margin-left:auto;background:transparent;border:1px solid #23262c;color:#6b7079;border-radius:8px;width:30px;height:28px;font-size:16px;cursor:pointer}.finx:hover{color:#a6aab1;border-color:#33373e}
.finp{position:relative;border:1px solid #191c21;border-radius:10px;background:linear-gradient(#111216,#0d0e11);margin-top:8px}
.finp h4{margin:0;position:absolute;left:0;right:0;top:5px;text-align:center;font:500 13px "Noto Sans TC",sans-serif;color:#8a8f97;letter-spacing:.14em;pointer-events:none}
.finp h4 i{font-style:normal;font-size:11px;letter-spacing:.04em;color:#5d626b;margin-left:10px}.finp h4 s{display:inline-block;width:9px;height:9px;border-radius:2px;margin:0 4px 0 10px;vertical-align:-1px;text-decoration:none}
.finp .fpr{position:absolute;right:10px;top:4px;z-index:1;display:flex;align-items:center;gap:10px}.finp .fyt{font-size:11.5px;color:#6b7079;display:inline-flex;align-items:center;gap:4px}.finp .fyt i{display:inline-block;width:12px;height:2px;background:#4fc3d9;opacity:.85;vertical-align:middle}.finp .fyt input{width:34px;height:22px;font:600 11.5px ${MONO};background:transparent;border:1px solid #23262c;border-radius:5px;color:#a6aab1;text-align:center;padding:0;outline:none}.finp .fyt input:focus{border-color:rgba(201,166,90,.35)}
.finp canvas{display:block;width:100%}
.finmsg{padding:40px;text-align:center;color:#5d626b}
#fintip{position:fixed;z-index:51;pointer-events:none;background:#14161a;border:1px solid #2a2d33;border-radius:8px;padding:6px 10px;font:12px/1.6 ${MONO};color:#90949b;white-space:nowrap;box-shadow:0 6px 18px rgba(0,0,0,.45)}
#fintip[hidden]{display:none}#fintip b{color:#a6aab1;font-weight:600}#fintip i{font-style:normal;color:#6b7079;font-family:"Noto Sans TC",sans-serif;margin-right:4px}#fintip .up{color:#c8665a}#fintip .dn{color:#4fa06e}
.finnote{margin-top:8px;font-size:12px;color:#474d55}.finnote summary{cursor:pointer;color:#4f555d;list-style:none;display:inline-block;border:1px solid #1f2227;border-radius:6px;padding:1px 8px}.finnote summary::-webkit-details-marker{display:none}.finnote p{margin:6px 2px 0;line-height:1.7}
#finb.on{color:#b59c66}
`;
function mk(){
  if(document.getElementById('finov'))return;
  const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  const ov=document.createElement('div');ov.id='finov';ov.hidden=true;
  ov.innerHTML=`<div class="finbox" role="dialog" aria-label="財報">
  <div class="finhd"><b id="fint"></b><span class="finseg" id="finqr" title="季資料（EPS、毛利率、營益率）顯示多長"><button data-r="20">5年</button><button data-r="40">10年</button><button data-r="all">全部</button></span><span class="fsu" id="finsu"></span><button class="finx" id="finx" aria-label="關閉" title="關閉（Esc）">×</button></div>
  <div id="finbody"></div>
  <details class="finnote"><summary>說明</summary><p>單位：EPS 元、毛利率和營益率是百分比數字（30.0 代表 30%）、營收億元。季別用民國年，例如 115.3Q；月份 115/10。<br>EPS 一條柱子分兩段：暗金＝業內（本業），暗青＝業外。拆法：把單季 EPS 按「營業利益：營業外收支」佔稅前淨利的比例分（稅和少數股權視為同比例），兩段加起來就是 EPS。業內虧、業外賺（或反過來）時，一段往上一段往下，頂上數字仍是 EPS。稅把正負翻過來時（例如虧損還繳稅），業外不打稅，稅的影響全算在業內。<br>以前只出半年報的季別（例如興櫃時期），一條柱子跨兩季寬、顏色較淡，數字是半年合計。<br>營收柱子底下那排小標籤：數字＝這個月營收創幾個月新高（13 就是比前 12 個月都高，36 個月以上淡金色），金色「歷史」＝比這檔看得到的所有月份都高（2002 年起；上市櫃前就有資料的老公司不標歷史，2012 年前後營收口徑不同的只從 2012 年比）；沒到 12 個月新高不標。月份太密時只畫小色塊，游標移上去看數字。柱子顏色和潛龍鏡「營收」副圖一樣：比上月增加暗紅、減少暗綠、創一年以上新高暗金。細線是年增率（左邊刻度），學 CB 轉換價值線：高於門檻（預設 20，右上小框可以改，記在這台電腦）畫青色、低於畫暗灰，門檻那條是很淡的虛線；年增 100 那條亮一點的青色虛線代表強力動能。<br>游標移到柱子上看完整數字。資料：季報每季公布月份每天更新，月營收每天更新。</p></details>
</div>`;
  document.body.appendChild(ov);
  const tip=document.createElement('div');tip.id='fintip';tip.hidden=true;document.body.appendChild(tip);
  ov.addEventListener('click',e=>{if(e.target===ov)close()});
  document.getElementById('finx').onclick=close;
  document.addEventListener('keydown',e=>{if(OPEN&&e.key==='Escape'){e.stopPropagation();close()}},true);
  document.getElementById('finqr').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;QR=b.dataset.r;SS('fin_qr',QR);segUI();render()});
  let rt;window.addEventListener('resize',()=>{if(!OPEN)return;clearTimeout(rt);rt=setTimeout(render,120)});
}
function segUI(){document.querySelectorAll('#finqr button').forEach(b=>b.classList.toggle('on',b.dataset.r===QR));
  document.querySelectorAll('#finmr button').forEach(b=>b.classList.toggle('on',b.dataset.r===MR))}
function open(){mk();OPEN=true;document.getElementById('finov').hidden=false;const b=document.getElementById('finb');if(b)b.classList.add('on');document.body.style.overflow='hidden';load()}
function close(){OPEN=false;const o=document.getElementById('finov');if(o)o.hidden=true;document.getElementById('fintip').hidden=true;const b=document.getElementById('finb');if(b)b.classList.remove('on');document.body.style.overflow=''}
const num=s=>s===''||s==null?null:+s;
const qLab=q=>`${Math.floor(q/10)}.${q%10}Q`;
const mLab=m=>`${Math.floor(m/100)}/${String(m%100).padStart(2,'0')}`;
async function load(){
  const c=CODE,my=++seq;if(!c)return;
  document.getElementById('fint').innerHTML=`${esc(c)} ${esc(NAME)}<em>財報</em>`;
  const body=document.getElementById('finbody');body.innerHTML='<div class="finmsg">讀取中…</div>';
  const [tq,tm]=await Promise.all([get(c.slice(0,2)+'.csv'),get('m'+c.slice(0,2)+'.csv')]);
  if(my!==seq||c!==CODE)return;
  const rows=t=>t?t.split('\n').slice(1).filter(l=>l.startsWith(c+',')).map(l=>l.split(',')):[];
  const rq=rows(tq),rm=rows(tm);
  // 季：連續排好，缺的季留空；前一季缺、本季是 Q2/Q4 → 半年報（跨兩格）
  const mp=new Map(rq.map(r=>[+r[1],{eps:num(r[2]),ino:num(r[3]),nop:num(r[4]),gm:num(r[5]),om:num(r[6]),rev:num(r[7]),net:num(r[8])}]));
  Q=[];if(rq.length){let q=+rq[0][1];const last=+rq[rq.length-1][1];
    while(q<=last){const v=mp.get(q)||null;Q.push({q,v});q=q%10===4?(Math.floor(q/10)+1)*10+1:q+1}
    for(let i=0;i<Q.length;i++){const x=Q[i];if(x.v&&(x.q%10===2||x.q%10===4)&&i>0&&!Q[i-1].v&&(i===1||Q[i-2].v||x.q%10===2)){x.half=true;Q[i-1].hof=true}}
    while(Q.length&&!Q[0].v&&!Q[0].hof)Q.shift();
    if(Q.length>2&&Q[0].q%10===2&&Q[0].v&&Q[2].half&&!Q[0].half){Q[0].half=true;Q.unshift({q:Q[0].q-1,v:null,hof:true})}}
  M=rm.map(r=>({m:+r[1],rev:num(r[2]),yoy:num(r[3]),hi:r[4]||''}));
  M.forEach((x,i)=>{const p=M[i-1];x.up=!(p&&p.rev!=null&&x.rev!=null&&x.rev<p.rev)});   // 比上月增加（或持平）
  document.getElementById('finsu').textContent=(Q.length?`季報到 ${qLab(Q[Q.length-1].q)}`:'')+(M.length?`　月營收到 ${mLab(M[M.length-1].m)}`:'');
  if(!Q.length&&!M.length){body.innerHTML='<div class="finmsg">這檔沒有財報資料</div>';return}
  body.innerHTML=`<div class="finp" id="fpe"><h4>EPS(元)<s style="background:${C.ino}"></s><i style="margin-left:0">業內</i><s style="background:${C.nop}"></s><i style="margin-left:0">業外</i></h4><canvas id="fce"></canvas></div>
<div class="finp" id="fpg"><h4>毛利率</h4><canvas id="fcg"></canvas></div>
<div class="finp" id="fpo"><h4>營益率</h4><canvas id="fco"></canvas></div>
<div class="finp" id="fpr"><h4>營收<i>億元　柱子：比上月增暗紅、減暗綠、創一年以上新高暗金</i></h4><div class="fpr"><label class="fyt" title="年增率線：高於這個數字畫青色，低於畫暗灰（記在這台電腦）"><i></i>年增 ≥<input id="finyth" inputmode="decimal" maxlength="5" aria-label="年增率亮色門檻">亮</label><span class="finseg" id="finmr" title="月營收顯示多長"><button data-r="24">2年</button><button data-r="48">4年</button><button data-r="120">10年</button><button data-r="all">全部</button></span></div><canvas id="fcr"></canvas></div>`;
  {const yi=document.getElementById('finyth');yi.value=YTH;let tm;yi.addEventListener('input',()=>{clearTimeout(tm);tm=setTimeout(()=>{const v=parseFloat(yi.value);if(isFinite(v)&&v>-100&&v<1000){YTH=v;SS('fin_yth',String(v));render()}},250)})}
  document.getElementById('finmr').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;MR=b.dataset.r;SS('fin_mr',MR);segUI();render()});
  ['fce','fcg','fco'].forEach(id=>hookQ(document.getElementById(id)));hookM(document.getElementById('fcr'));
  segUI();render();
}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c])}
function vQ(){const n=QR==='all'?Q.length:+QR;let s=Math.max(0,Q.length-n);if(s>0&&Q[s].half)s--;return Q.slice(s)}
function vM(){const n=MR==='all'?M.length:+MR;return M.slice(Math.max(0,M.length-n))}
function setup(cv,h){const dpr=window.devicePixelRatio||1,w=cv.clientWidth||cv.parentNode.clientWidth;cv.style.height=h+'px';cv.width=Math.round(w*dpr);cv.height=Math.round(h*dpr);const g=cv.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);return[g,w,h]}
function ticks(lo,hi,n){if(hi===lo){hi+=1;lo-=1}const raw=(hi-lo)/n,p=Math.pow(10,Math.floor(Math.log10(raw))),f=raw/p,st=(f<1.5?1:f<3?2:f<7?5:10)*p;const a=Math.floor(lo/st)*st,b=Math.ceil(hi/st)*st,out=[];for(let v=a;v<=b+st/2;v+=st)out.push(+v.toFixed(10));return{lo:a,hi:b,t:out,st}}
const fmtT=(v,st)=>st>=1?v.toFixed(0):st>=0.1?v.toFixed(1):v.toFixed(2);
const PAD={l:46,r:16,t:30,b:48};
function frame(g,w,h,yt,y,padR){g.font=`10.5px ${MONO}`;g.textBaseline='middle';
  for(const v of yt.t){const yy=Math.round(y(v))+.5;g.strokeStyle=v===0?C.zero:C.grid;g.lineWidth=1;g.beginPath();g.moveTo(PAD.l,yy);g.lineTo(w-(padR||PAD.r),yy);g.stroke();g.fillStyle=C.axis;g.textAlign='right';g.fillText(fmtT(v,yt.st),PAD.l-6,yy)}}
function xlab(g,x,h,s,on){g.save();g.translate(x,h-PAD.b+6);g.rotate(-Math.PI/2);g.textAlign='right';g.textBaseline='middle';g.fillStyle=on?'#a6aab1':C.xl;g.font=`10px ${MONO}`;g.fillText(s,0,0);g.restore()}
// 數字標籤：放不下時上下錯開兩排
function labs(g,items,slot,fs){g.font=`${fs}px ${MONO}`;g.textAlign='center';const need=Math.max(...items.map(it=>g.measureText(it.s).width),1)+3,stag=slot<need,skip=slot*2<need;
  items.forEach((it,k)=>{if(skip&&k%2)return;const off=stag&&!skip&&k%2?fs+2:0;g.fillStyle=it.c||C.lab;g.textBaseline=it.up?'bottom':'top';g.fillText(it.s,it.x,it.up?it.y-2-off:it.y+2+off)})}
function geoQ(w,n){const W=w-PAD.l-PAD.r,slot=W/Math.max(n,1);return{slot,x:i=>PAD.l+slot*(i+.5)}}
function render(){if(!OPEN)return;const qs=vQ();
  // ===== EPS =====
  let cv=document.getElementById('fce');if(!cv)return;
  {const[g,w,h]=setup(cv,220),G=geoQ(w,qs.length);let lo=0,hi=0;
    const segs=qs.map(x=>{const v=x.v;if(!v||v.eps==null)return null;const a=v.ino,b=v.nop;
      if(a==null||b==null)return{one:v.eps,top:Math.max(0,v.eps),bot:Math.min(0,v.eps)};
      let pos=0,neg=0;const s=[];for(const[val,col]of[[a,C.ino],[b,C.nop]]){if(val>=0){s.push([pos,pos+val,col]);pos+=val}else{s.push([neg,neg+val,col]);neg+=val}}return{s,top:pos,bot:neg}});
    segs.forEach(s=>{if(s){lo=Math.min(lo,s.bot);hi=Math.max(hi,s.top)}});
    const sp=(hi-lo)||1;const yt=ticks(lo-sp*.12,hi+sp*.16,5),y=v=>PAD.t+(yt.hi-v)/(yt.hi-yt.lo)*(h-PAD.t-PAD.b);frame(g,w,h,yt,y);
    const items=[];
    qs.forEach((x,i)=>{const s=segs[i];if(hovQ===i){g.fillStyle=C.hov;g.fillRect(G.x(i)-G.slot/2,PAD.t,G.slot,h-PAD.t-PAD.b)}
      if(x.hof)return;let cx=G.x(i),bw=Math.max(2,G.slot*.62);if(x.half){cx=G.x(i)-G.slot/2;bw=Math.max(3,G.slot*1.5)}
      if(s){g.globalAlpha=x.half?.55:1;if(s.one!=null){g.fillStyle=C.eps1;const y0=y(Math.max(0,s.one)),y1=y(Math.min(0,s.one));g.fillRect(cx-bw/2,y0,bw,Math.max(1,y1-y0))}
        else for(const[a,b,col]of s.s){if(a===b)continue;const y0=y(Math.max(a,b)),y1=y(Math.min(a,b));g.fillStyle=col;g.fillRect(cx-bw/2,y0,bw,Math.max(1,y1-y0))}
        g.globalAlpha=1;const e=x.v.eps;items.push({x:cx,y:e>=0?y(s.top):y(s.bot),up:e>=0,s:e.toFixed(2),c:hovQ===i?'#b9bdc4':null})}});
    labs(g,items,G.slot,10);
    qs.forEach((x,i)=>{if(!x.hof)xlab(g,x.half?G.x(i)-G.slot/2:G.x(i),h,x.half?`${Math.floor(x.q/10)}.H${x.q%10===2?1:2}`:qLab(x.q),hovQ===i)})}
  // ===== 毛利率、營益率 =====
  for(const[id,key,stroke,fill]of[['fcg','gm',C.gm,C.gmF],['fco','om',C.om,C.omF]]){cv=document.getElementById(id);const[g,w,h]=setup(cv,170),G=geoQ(w,qs.length);
    const vals=qs.map(x=>x.v?x.v[key]:null),ok=vals.filter(v=>v!=null);let lo=Math.min(0,...ok),hi=Math.max(0,...ok);const sp=(hi-lo)||1;
    const yt=ticks(lo-sp*.1,hi+sp*.16,4),y=v=>PAD.t+(yt.hi-v)/(yt.hi-yt.lo)*(h-PAD.t-PAD.b);frame(g,w,h,yt,y);const items=[];
    qs.forEach((x,i)=>{if(hovQ===i){g.fillStyle=C.hov;g.fillRect(G.x(i)-G.slot/2,PAD.t,G.slot,h-PAD.t-PAD.b)}const v=vals[i];if(x.hof||v==null)return;
      let cx=G.x(i),bw=Math.max(2,G.slot*.56);if(x.half){cx=G.x(i)-G.slot/2;bw=Math.max(3,G.slot*1.4)}
      const y0=y(Math.max(0,v)),y1=y(Math.min(0,v)),hh=Math.max(1,y1-y0);g.globalAlpha=x.half?.55:1;g.fillStyle=fill;g.fillRect(cx-bw/2,y0,bw,hh);g.strokeStyle=stroke;g.lineWidth=1;g.strokeRect(Math.round(cx-bw/2)+.5,Math.round(y0)+.5,Math.max(1,Math.round(bw)-1),Math.max(0,Math.round(hh)-1));g.globalAlpha=1;
      items.push({x:cx,y:v>=0?y0:y1,up:v>=0,s:v.toFixed(1),c:hovQ===i?'#b9bdc4':null})});
    labs(g,items,G.slot,10);qs.forEach((x,i)=>{if(!x.hof)xlab(g,x.half?G.x(i)-G.slot/2:G.x(i),h,x.half?`${Math.floor(x.q/10)}.H${x.q%10===2?1:2}`:qLab(x.q),hovQ===i)})}
  // ===== 營收 =====
  cv=document.getElementById('fcr');{const ms=vM(),PR=54,LN=18;const[g,w,h]=setup(cv,244),W=w-PAD.l-PR,slot=W/Math.max(ms.length,1),X=i=>PAD.l+slot*(i+.5),PB=PAD.b+LN,PT=PAD.t+12,PH=h-PT-PB;
    const rv=ms.map(m=>m.rev==null?null:m.rev/1e5),okr=rv.filter(v=>v!=null),rmax=Math.max(...okr,0)||1;const rt=ticks(0,rmax*1.3,4),yr=v=>PT+(rt.hi-v)/(rt.hi-rt.lo)*PH;
    const yo=ms.map(m=>m.yoy),oky=yo.filter(v=>v!=null);let ylo=Math.min(0,...oky),yhi=Math.max(0,...oky);const ysp=(yhi-ylo)||1;const yt=ticks(ylo-ysp*.08,yhi+ysp*.25,4),yy=v=>PT+(yt.hi-v)/(yt.hi-yt.lo)*PH;
    frame(g,w,h,yt,yy,PR);g.font='10.5px "Noto Sans TC",sans-serif';g.fillStyle='#5d626b';g.textBaseline='bottom';g.textAlign='right';g.fillText('年增',PAD.l-6,PT-6);g.textAlign='left';g.fillText('億',w-PR+6,PT-6);g.font=`10.5px ${MONO}`;g.textBaseline='middle';g.textAlign='left';g.fillStyle=C.axis;g.font=`10.5px ${MONO}`;for(const v of rt.t)g.fillText(fmtT(v,rt.st),w-PR+6,yr(v));
    const fr=v=>v>=100?v.toFixed(0):v>=10?v.toFixed(1):v.toFixed(2);const bw=Math.max(2,slot*.62),items=[];
    ms.forEach((m,i)=>{if(hovM===i){g.fillStyle=C.hov;g.fillRect(X(i)-slot/2,PT,slot,PH+LN)}const v=rv[i];if(v==null)return;const y0=yr(v),y1=yr(0);
      const on=hovM===i,c=m.hi?(on?RVC.hiH:RVC.hi):m.up?(on?RVC.upH:RVC.up):(on?RVC.dnH:RVC.dn);g.fillStyle=c;g.fillRect(X(i)-bw/2,y0,bw,Math.max(1,y1-y0));
      items.push({x:X(i),y:y0,up:true,s:fr(v),c:hovM===i?'#b9bdc4':null})});
    // 年增率線
    // 年增率線學 CB 轉換價值線：門檻以上青色、以下暗灰（在門檻那條線上切開）；門檻畫一條很淡的虛線
    const yth=yy(YTH);if(yth>PT&&yth<PT+PH){g.save();g.strokeStyle='rgba(79,195,217,.18)';g.setLineDash([3,4]);g.lineWidth=1;g.beginPath();g.moveTo(PAD.l,Math.round(yth)+.5);g.lineTo(w-PR,Math.round(yth)+.5);g.stroke();g.restore()}
    // 年增 100 = 強力動能：比門檻虛線亮一點的虛線，不寫字（使用者：不要上字；刻度到不了 100 就不畫）
    const y100=yy(100);if(y100>PT&&y100<PT+PH){g.save();g.strokeStyle='rgba(120,214,232,.42)';g.setLineDash([5,4]);g.lineWidth=1;g.beginPath();g.moveTo(PAD.l,Math.round(y100)+.5);g.lineTo(w-PR,Math.round(y100)+.5);g.stroke();g.restore()}
    for(const[a,b,col,al]of[[-1e4,yth,C.yoy,.85],[yth,1e4,C.yoyD,.9]]){g.save();g.beginPath();g.rect(0,a,w,b-a);g.clip();g.globalAlpha=al;g.strokeStyle=col;g.lineWidth=1.4;g.beginPath();let pen=false;ms.forEach((m,i)=>{if(m.yoy==null){pen=false;return}const px=X(i),py=yy(m.yoy);if(pen)g.lineTo(px,py);else{g.moveTo(px,py);pen=true}});g.stroke();g.restore()}
    if(slot>=7){ms.forEach((m,i)=>{if(m.yoy==null)return;g.globalAlpha=m.yoy>=YTH?.85:.9;g.fillStyle=m.yoy>=YTH?C.yoy:C.yoyD;g.beginPath();g.arc(X(i),yy(m.yoy),slot>=14?2:1.4,0,7);g.fill()});g.globalAlpha=1}
    g.font=`10px ${MONO}`;const need=g.measureText('00.00').width+4;if(slot*2>=need)labs(g,items,slot,10);
    if(slot>=30){g.font=`10px ${MONO}`;g.textAlign='left';g.textBaseline='bottom';ms.forEach((m,i)=>{g.fillStyle=m.yoy>=YTH?'rgba(79,195,217,.7)':'#5d636c';if(m.yoy!=null&&i%2===0)g.fillText(m.yoy.toFixed(1),X(i)+3,yy(m.yoy)-3)})}
    // 創高標籤：柱子底下自己一排（不碰年增率線和數字），小膠囊寫「創幾個月新高」的數字，歷史＝金色「歷史」；太擠時只畫小色塊，滑過看數字
    const ly=h-PB+LN/2+1;g.textBaseline='middle';g.textAlign='center';
    const pill=(x,txt,st)=>{g.font=`10px ${txt==='歷史'?'"Noto Sans TC",sans-serif':MONO}`;const tw=g.measureText(txt).width,pw=Math.max(tw+(slot>=tw+10?9:5),15),ph=13;
      if(pw>slot+1){const mw=Math.max(2,Math.min(slot*.6,6));g.fillStyle=st.b2;g.fillRect(x-mw/2,ly-3,mw,6);return}
      g.beginPath();const r=ph/2,x0=x-pw/2,y0=ly-ph/2;g.moveTo(x0+r,y0);g.arcTo(x0+pw,y0,x0+pw,y0+ph,r);g.arcTo(x0+pw,y0+ph,x0,y0+ph,r);g.arcTo(x0,y0+ph,x0,y0,r);g.arcTo(x0,y0,x0+pw,y0,r);g.closePath();
      g.fillStyle=st.bg;g.fill();g.strokeStyle=st.bd;g.lineWidth=1;g.stroke();g.fillStyle=st.c;g.fillText(txt,x,ly+.5)};
    const ST={ath:{c:'#d6b46a',bg:'rgba(201,167,90,.13)',bd:'rgba(201,167,90,.35)',b2:'rgba(201,167,90,.55)'},hi:{c:'#b9a988',bg:'rgba(201,167,90,.08)',bd:'rgba(201,167,90,.22)',b2:'rgba(201,167,90,.38)'},n:{c:'#9fb0c2',bg:'rgba(120,150,180,.10)',bd:'rgba(120,150,180,.22)',b2:'rgba(120,150,180,.45)'}};
    ms.forEach((m,i)=>{if(!m.hi)return;if(m.hi==='A')pill(X(i),'歷史',ST.ath);else{const n=+m.hi;if(n>=12)pill(X(i),String(n),n>=36?ST.hi:ST.n)}});
    const lstep=slot>=13?1:Math.ceil(13/slot);ms.forEach((m,i)=>{if((ms.length-1-i)%lstep===0)xlab(g,X(i),h,mLab(m.m),hovM===i)})}
}
function tipAt(e,html){const t=document.getElementById('fintip');t.innerHTML=html;t.hidden=false;const r=t.getBoundingClientRect();let x=e.clientX+16,y=e.clientY+14;if(x+r.width>innerWidth-8)x=e.clientX-r.width-14;if(y+r.height>innerHeight-8)y=e.clientY-r.height-12;t.style.left=x+'px';t.style.top=y+'px'}
const sg=(v,d)=>v==null?'—':`<b class="${v>0?'up':v<0?'dn':''}">${v.toFixed(d)}</b>`;
function hookQ(cv){cv.addEventListener('mousemove',e=>{const qs=vQ(),r=cv.getBoundingClientRect(),G=geoQ(r.width,qs.length);let i=Math.floor((e.clientX-r.left-PAD.l)/G.slot);
    if(i<0||i>=qs.length){if(hovQ!==-1){hovQ=-1;render()}document.getElementById('fintip').hidden=true;return}
    if(qs[i].hof&&qs[i+1])i++;if(i!==hovQ){hovQ=i;render()}const x=qs[i],v=x.v;
    if(!v){tipAt(e,`<b>${qLab(x.q)}</b>　沒有資料`);return}
    const lab=x.half?`${Math.floor(x.q/10)} 年${x.q%10===2?'上':'下'}半年（半年合計）`:qLab(x.q);
    tipAt(e,`<b>${lab}</b><br><i>EPS</i>${sg(v.eps,2)}　<i>業內</i>${sg(v.ino,2)}　<i>業外</i>${sg(v.nop,2)}<br><i>毛利率</i>${sg(v.gm,1)}　<i>營益率</i>${sg(v.om,1)}<br><i>營收</i><b>${v.rev==null?'—':(v.rev/100).toFixed(2)}</b> 億　<i>稅後淨利</i>${v.net==null?'—':sg(v.net/100,2)} 億`)});
  cv.addEventListener('mouseleave',()=>{hovQ=-1;document.getElementById('fintip').hidden=true;render()})}
function hookM(cv){cv.addEventListener('mousemove',e=>{const ms=vM(),r=cv.getBoundingClientRect(),slot=(r.width-PAD.l-54)/Math.max(ms.length,1),i=Math.floor((e.clientX-r.left-PAD.l)/slot);
    if(i<0||i>=ms.length){if(hovM!==-1){hovM=-1;render()}document.getElementById('fintip').hidden=true;return}
    if(i!==hovM){hovM=i;render()}const m=ms[i];
    tipAt(e,`<b>${mLab(m.m)}</b>${m.hi?`　<span style="color:${m.hi==='A'?C.ath:C.y12};font-family:'Noto Sans TC',sans-serif">${m.hi==='A'?'創歷史新高':`創 ${m.hi} 個月新高`}</span>`:''}<br><i>營收</i><b>${m.rev==null?'—':(m.rev/1e5).toFixed(2)}</b> 億　<i>年增率</i>${sg(m.yoy,1)}`)});
  cv.addEventListener('mouseleave',()=>{hovM=-1;document.getElementById('fintip').hidden=true;render()})}
window.FinPanel={set(c,n){const ch=c!==CODE;CODE=c;NAME=n||'';if(OPEN&&ch)load();else if(OPEN)document.getElementById('fint').innerHTML=`${esc(CODE)} ${esc(NAME)}<em>財報</em>`},open,close};
function bind(){const b=document.getElementById('finb');if(b&&!b.dataset.fin){b.dataset.fin=1;b.addEventListener('click',()=>OPEN?close():open())}}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',bind);else bind();
})();
