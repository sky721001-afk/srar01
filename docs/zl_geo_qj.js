/* 12/28 上線：南部公司地緣一律 20 公里（group_scan.py，備份 zl_geo_pre20.js、data/geo/*_pre20.json）。
   12/28 上線：熱門族群盤中重算（cls-live 事件，備份 zl_geo_prehot.js）。
   金翠榜的「在地伏龍」切換：讀 data/geo/group_rank.json、fingerprints.json、group_bt.json（group_scan.py 每晚算好）。
   只要 HTML 裡有 #tabs 和 #zlSec，這支會自己加按鈕和區塊；網址加 #geo 直接打開。地圖、累計圖用 geomap.js。 */
(function(){
const tabs=document.getElementById('tabs');if(!tabs)return;
{const st=document.createElement('style');st.textContent="/* 在地伏龍 */\n.zk{display:inline-block;margin-left:8px;padding:1px 3px;border:1px solid currentColor;border-radius:4px;font-size:.76em;line-height:1;font-weight:700;color:#7d8794;vertical-align:.14em;cursor:help}\n.tabs button .zt{display:inline-block;margin-left:6px;padding:0 3px;border:1px solid currentColor;border-radius:4px;font-size:10.5px;line-height:14px;font-weight:800;opacity:.7;vertical-align:1px;letter-spacing:0}\n#geoSec .bar h2{color:var(--gold)}\n#geoSec .hotr{flex-basis:100%;display:flex;flex-wrap:wrap;align-items:center;gap:6px 0;margin-top:-2px;font-size:12px}#geoSec .hotr .hl{color:#7d8794;margin-right:10px;letter-spacing:.06em}#geoSec .hotr .hk{color:#5d6672;font-size:11px;margin:0 6px 0 6px}#geoSec .hotr #gq{margin-left:auto}\n.wk{display:inline-block;margin-left:6px;font-size:10.5px;font-weight:700;letter-spacing:.02em;vertical-align:1px}.wk i{font-style:normal;color:#3d4550;margin-right:3px}.wk i.y{color:#c9a75a}\n.dhb{display:inline-block;margin-left:5px;padding:0 4px;border-radius:4px;font-size:11px;line-height:15px;font-weight:800;font-style:normal;vertical-align:1px;cursor:help}.dhb.zh{border:1px solid rgba(111,199,192,.45);color:#6fc7c0}.dhb.fy{border:1px solid rgba(214,150,90,.45);color:#d6965a}\n.tabs button:is([data-t=geo],[data-t=zl],[data-t=lm]) .ti{width:25px;height:25px;margin-top:-3px;margin-bottom:-3px}\n#gtb td.nm .cind[data-cf]:has(+i){border-color:#6b5524;color:#dcbb6c;background:rgba(160,120,40,.10)}#gtb td.nm .cind+i{font-style:normal;color:#e0b43c;font-weight:700;font-size:11.5px;margin:0 6px 0 -1px}\n#gtb td.nm .cind[data-cf]{display:inline-block;font-size:11.5px;line-height:1;padding:3px 7px;margin-right:4px;border:1px solid #2e5243;border-radius:5px;color:#86b89d;background:rgba(40,90,66,.12)}#gtb td.nm .cind[data-cf]:hover{border-color:#8a7232;color:#f0d488}#gtb td.nm .cind.on{border-color:#8a7232;color:#f0d488}\n.qjh{display:inline-flex;align-items:center;gap:6px;letter-spacing:.06em}.qjh img{opacity:.9;flex:none}.qjh i{font-style:normal;color:#6b7280;margin:0 -2px}\n#gtb.sp{width:auto}#gtb.sp th,#gtb.sp td{padding-left:12px;padding-right:12px}#gtb.sp td.nm{min-width:150px}\n#gtb th.srt{cursor:pointer;user-select:none}#gtb th.srt:hover{color:#e8e9ec}#gtb th.srt.on{color:var(--gold)}\ntd.gm{text-align:left;font-size:13px;color:#c5ccd6;max-width:260px;overflow:hidden;text-overflow:ellipsis}\ntd.gm b{font-weight:700;margin-right:6px}\ntd.gm small{display:block;font-size:11px;color:var(--mute);line-height:1.25;overflow:hidden;text-overflow:ellipsis}\ntd.nm small{display:block;font-size:11px;color:#a893d0;font-weight:400;line-height:1.2}\ntd.nm small.same{color:#c792ea;font-weight:700}\ntd.tr small{display:block;font-size:11px;color:var(--mute)}\ntd.kn{text-align:left;font-size:12.5px}\ntd.kn .k{color:#c792ea;font-weight:700}td.kn .s{color:#ff6b9a;font-weight:700}\ntr.gx td{background:#0f1216;cursor:default;padding:12px 14px;white-space:normal}\n.gx .wrapx{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:14px}\n@media(max-width:900px){.gx .wrapx{grid-template-columns:minmax(0,1fr)}}\n.gx canvas{display:block;width:100%;border:1px solid var(--line);border-radius:10px;background:#0c0e11}\n.gx .mp{height:300px}.gx .cv2{height:150px}\n.gx .ml{font-size:12.5px;color:#aeb4bd;margin:8px 0 0;line-height:1.75}\n.gx .ml b{color:var(--ink);font-weight:600}\n.gx .lg{font-size:11.5px;color:var(--mute);margin-top:4px}\n.gx a{color:var(--gold);font-size:13px}\n.cards2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:14px}\n@media(max-width:900px){.cards2{grid-template-columns:minmax(0,1fr)}}\n.card2{background:var(--pan);border:1px solid var(--line);border-radius:10px;padding:12px 14px}\n.card2 h3{font-size:15px;margin:0 0 6px;color:var(--gold);letter-spacing:.04em}\n.card2 h3 small{font-weight:400;color:var(--mute);font-size:12px;margin-left:8px}\n.card2 table{font-size:13px}.card2 td,.card2 th{padding:5px 6px}\n.card2 p{font-size:12.5px;color:var(--mute);margin:6px 0 0;line-height:1.7}\n.qjw{max-height:520px;overflow:auto;margin-top:6px}.qjtb{width:100%}.qjtb thead th{position:sticky;top:0;background:var(--pan);z-index:1}.qjtb td.qn{text-align:right;white-space:nowrap}.qjtb td.qn small{display:block;font-size:11px;color:#6b7380;line-height:1.2}.qjtb td.qjm{font-size:12px;color:#9aa1ab;white-space:normal;max-width:220px}.qjtb small.qjk{display:block;font-size:11px;color:#a8892e;font-weight:400}.qjtb th.qs{cursor:pointer;user-select:none}.qjtb th.qs:hover{color:#e8e9ec}.qjtb th.qs.on{color:var(--gold)}.qjtb td.rk{color:#5d6672;font-size:11.5px}.qjo{color:#8a929c}.qjtb a.qjs{color:inherit;font-weight:700;text-decoration:none}.qjtb a.qjs:hover{color:var(--gold)}.qjtb tr.on>td{background:#161a20}.qjtb tr.qjd>td{background:#0f1216;padding:8px 10px;cursor:default;white-space:normal}.qjdw{overflow-x:auto}.qjdt{width:100%;font-size:12px}.qjdt th{font-size:11.5px;color:#7d8794;font-weight:400;padding:3px 6px;text-align:right}.qjdt td{padding:3px 6px;text-align:right;white-space:nowrap}.qjdt .l{text-align:left}.qjdt td.l:first-child{color:#aeb4bd}a.qjgo{display:inline-block;margin-top:6px;font-size:12px;color:#8a7a52;text-decoration:none}a.qjgo:hover{color:var(--gold)}.qjb{display:flex;gap:8px;align-items:center;font-size:12px}.qjb .seg button{font-size:12px}p.qjn{font-size:12px}\n";st.textContent+='.tabs button:is([data-t=geo],[data-t=zl],[data-t=lm]) .ti{filter:grayscale(1) brightness(1.05);opacity:.8}.tabs button:is([data-t=geo],[data-t=zl],[data-t=lm]):hover .ti,.tabs button:is([data-t=geo],[data-t=zl],[data-t=lm]).on .ti{filter:drop-shadow(0 0 3px rgba(212,172,98,.35));opacity:1}';document.head.appendChild(st);}
const gbtn=document.createElement('button');gbtn.dataset.t='geo';gbtn.innerHTML='<img class="ti" src="img/ic_geo3.png?v=1" alt="" width="20" height="20">在地伏龍';
tabs.appendChild(gbtn);
const ZPRE=true,ZW='戰';   // 12-20 上線：百戰之師只列「戰」（hiwin/zhan.json）；舊版 zl_geo_prezhan.js
const lbtn=document.createElement('button');lbtn.dataset.t='lm';lbtn.title=ZPRE?'戰＝這家分點在這檔偷吃 3 趟以上每次都賣在成本上面、平均 ≥ 15%；或 4 趟以上最多輸 1 趟、平均 ≥ 15%、離公司 ≤ 15 公里（曾經百戰過，對這家公司很熟），這一次偷吃還抱著':'這檔做過 2 次以上、多數高賣的分點（潛龍鏡標「專」），這一次偷吃還抱著';lbtn.innerHTML='<img class="ti" src="img/ic_bz2.png?v=1" alt="" width="20" height="20">百戰之師'+(ZPRE?'':'<span class="zt">專</span>')+'';tabs.appendChild(lbtn);
if(!document.getElementById('geoSec')){const sec=document.createElement('div');sec.id='geoSec';sec.hidden=true;sec.innerHTML="<section class=\"list\">\n    <div class=\"bar\">\n      <h2 id=\"gH2\">在地伏龍排行</h2><button id=\"gSp\" hidden></button><span class=\"n\" id=\"gn\"></span>\n      <span class=\"grp\">期間 <div class=\"seg\" id=\"gW\"><button data-w=\"20\">20日</button><button data-w=\"40\" class=\"on\">40日</button><button data-w=\"60\">60日</button><button data-w=\"all\" title=\"20／40／60 日合成一張：同一檔一列，小字標在哪幾期上榜，三期都有的排前面\">共表</button></div></span>\n      <span class=\"grp\" id=\"gArG\">地區 <div class=\"seg\" id=\"gAr\"><button data-ar=\"\">全部</button><button data-ar=\"北部\">北部</button><button data-ar=\"中部\">中部</button><button data-ar=\"南部\">南部</button></div></span>\n      <button class=\"lnk\" id=\"gGrp\" title=\"同一個細產業或題材有 2 檔以上「專」在買，排前面\" hidden>同族群</button><button class=\"pill nb\" id=\"gSpCold\" title=\"尚未發動：現價比這次偷吃成本在 ±10 以內，收盤離 20MA 乖離 ≤ 10\" hidden><svg class=\"pi\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M6.5 4.5c5.5.6 11.4 6.5 12 12\"/><path d=\"M6.5 4.5 5 6M18.5 16.5 20 15\"/><path d=\"M5 6c1.4 4.6 8.4 11.6 13 13\" opacity=\".55\"/><path d=\"M4.5 19.5 18 6\"/><path d=\"M14.5 5.5H18.5V9.5\"/><path d=\"M4.5 19.5 4 16.8M4.5 19.5 7.2 20\"/></svg>尚未發動</button>\n      <span id=\"gFlt\" style=\"display:contents\"><button class=\"pill nb\" id=\"gQuiet\" title=\"尚未發動：股價期間漲跌在 ±10 以內，收盤離 20MA（月線）乖離 ≤ 10（千軍共進、全部地緣共用）\"><svg class=\"pi\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M6.5 4.5c5.5.6 11.4 6.5 12 12\"/><path d=\"M6.5 4.5 5 6M18.5 16.5 20 15\"/><path d=\"M5 6c1.4 4.6 8.4 11.6 13 13\" opacity=\".55\"/><path d=\"M4.5 19.5 18 6\"/><path d=\"M14.5 5.5H18.5V9.5\"/><path d=\"M4.5 19.5 4 16.8M4.5 19.5 7.2 20\"/></svg>尚未發動</button>\n      <span class=\"gsep\"></span><button class=\"pill geo\" id=\"gDh\" title=\"地緣高手：公司附近的分點，又在這檔是「戰」或曾經低買高賣\"><svg class=\"pi\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.6\" stroke-linejoin=\"round\"><path d=\"M12 2.8 19.5 5.6v5.6c0 4.9-3.2 8.6-7.5 10-4.3-1.4-7.5-5.1-7.5-10V5.6Z\" fill=\"currentColor\" fill-opacity=\".14\"/><path d=\"M8.2 14.6h7.6l.8-5-2.6 2-2-3.2-2 3.2-2.6-2Z\" fill=\"currentColor\" fill-opacity=\".55\" stroke-width=\"1.1\"/></svg>地緣高手</button>\n      <button class=\"pill geo2\" id=\"gAll\" title=\"全部地緣：不看戰／低買高賣，也不用成群：公司附近的分點這段期間有買超（幾乎沒賣）就列出來，照買超佔股本排\"><svg class=\"pi\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M12 21.2s-6.5-6.1-6.5-11.2a6.5 6.5 0 0 1 13 0c0 5.1-6.5 11.2-6.5 11.2Z\"/><circle cx=\"12\" cy=\"10\" r=\"2.4\"/></svg>全部地緣</button><span class=\"gpct\" id=\"gPctW\" hidden title=\"全部地緣：每家地緣分點這段期間的買超，至少要佔同期成交量幾 %（預設 0.5；輸入 0 就全部列出）\">買超佔量 ≥<input id=\"gPct\" type=\"number\" min=\"0\" step=\"0.1\" inputmode=\"decimal\" aria-label=\"買超佔量幾 %\">%</span></span>\n      <div class=\"hotr\" id=\"gHot\"><span class=\"hl\">熱門族群</span><span id=\"gHotB\"></span><input id=\"gq\" type=\"search\" placeholder=\"代號、名稱、分點\" aria-label=\"搜尋\"></div>\n    </div>\n    <div class=\"tw\"><table id=\"gtb\"></table></div>\n  </section>\n  <div class=\"cards2\"><div class=\"card2\" id=\"gKnownCard\"></div><div class=\"card2\" id=\"gBtCard\"></div></div>\n  <div class=\"cards2\"><div class=\"card2\" id=\"gFpCard\" style=\"grid-column:1/-1\"></div></div>\n  <p class=\"note\" id=\"gNote\"></p>";
if(ZPRE){const g=document.getElementById('gGrp');if(g)g.title=g.title.replace('「專」','「戰」')}
  const after=document.getElementById('flySec')||document.getElementById('hwSec')||document.getElementById('zlSec');after.after(sec);}
{const z=document.createElement('style');z.textContent='.pill{font:inherit;font-size:12.5px;display:inline-flex;align-items:center;gap:5px;background:#14181e;border:1px solid #2a3139;border-radius:999px;color:#9aa4b0;padding:2px 12px 2px 9px;cursor:pointer;transition:border-color .15s,background .15s,color .15s}.pill .pi{width:15px;height:15px;flex:none}.pill:hover{color:#c9d1d9;border-color:#3a424d}.pill.nb .pi{color:#8d96a1}.pill.nb.on{color:#f1dcb4;border-color:#c48a32;background:#21180d}.pill.nb.on .pi{color:#e0a145}.pill[hidden]{display:none}.pill.geo,.pill.geo2{background:rgba(34,78,58,.16);border-color:#244a3a;color:#9fb0a8}.pill.geo:hover,.pill.geo2:hover{border-color:#2f6450;color:#c4d4cc}.pill.geo .pi{color:#4f9f7f}.pill.geo2 .pi{color:#5c97a8}.pill.geo.on{color:#d6ebe0;border-color:#3d9f76;background:#0f241b}.pill.geo.on .pi{color:#6fcfa3}.pill.geo2.on{color:#d9e8f3;border-color:#4b8bbf;background:#0e1b29;box-shadow:inset 0 0 0 1px rgba(75,139,191,.18)}.pill.geo2.on .pi{color:#7db8e3}.gpct{display:inline-flex;align-items:center;gap:4px;font-size:12px;color:#8a949f;margin-left:2px}.gpct[hidden]{display:none}.gpct input{width:46px;background:#0f1318;border:1px solid #2a3139;border-radius:6px;color:#c9d1d9;font:inherit;font-size:12px;padding:1px 5px;text-align:right;-moz-appearance:textfield}.gpct input::-webkit-inner-spin-button,.gpct input::-webkit-outer-spin-button{-webkit-appearance:none;margin:0}.gpct input:focus{outline:none;border-color:#4b8bbf}.gsep{display:inline-block;width:1px;height:16px;background:#2a3139;margin:0 2px}';document.head.appendChild(z)}
const BASE='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/geo/';
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f1=v=>v==null?'':(Math.round(v*10)/10).toFixed(1);
const sg=(v,d)=>v==null?'<span class="dim">—</span>':`<span class="${v>0?'up':v<0?'dn':'dim'}">${v>0?'+':''}${d?f1(v):Math.round(v).toLocaleString()}</span>`;
const S=Object.assign({w:'40',quiet:false,track:false,known:false,dh:false,all:false,pct:0.5,sk:null,sd:-1,sp:false,spk:null,spd:-1,grp:false},JSON.parse(localStorage.getItem('zl_geo')||'{}'));
S.track=false;S.known=false;if(S.all)S.dh=false;   // 12/26 拿掉「有低買高賣紀錄」「已命名組合」兩顆按鈕，舊的勾選不再作用
const save=()=>localStorage.setItem('zl_geo',JSON.stringify(S));
let SP=null,R=null,FP=null,BT=null,Q='',open=null,NAMES={};
const t=Math.floor(Date.now()/60000),get=f=>fetch(BASE+f+'?t='+t,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null);

function show(m){m=m==='lm'?'lm':'geo';S.sp=m==='lm';open=null;save();const cur=m==='lm'?lbtn:gbtn;$('gH2').innerHTML=m==='lm'?(ZPRE?'百戰之師':'百戰之師<span class="zk" title="表裡的分點都是潛龍鏡標「專」的分點">專</span>'):'在地伏龍排行';
  tabs.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b===cur));
  ['zlSec','hwSec','flySec','geoSec'].forEach(id=>{const e=document.getElementById(id);if(e)e.hidden=id!=='geoSec'});
  try{localStorage.setItem('zl_tab',m)}catch(e){}if(loaded)loaded.then(()=>{render();if(!S.sp)cards()});else load();}
gbtn.addEventListener('click',()=>show('geo'));lbtn.addEventListener('click',()=>show('lm'));
tabs.addEventListener('click',e=>{const b=e.target.closest('button');if(b&&b!==gbtn&&b!==lbtn){$('geoSec').hidden=true;
  if(b.dataset.t==='zl'){const z=document.getElementById('zlSec');if(z)z.hidden=false;tabs.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b))}}});
let loaded=null,RN=null,rnL=null;
function loadN(){return rnL||(rnL=get('group_near.json').then(x=>{RN=x;render()}))}
function load(){if(loaded)return loaded;$('gn').textContent='讀取中…';
  loaded=Promise.all([(location.search.includes('pre')?fetch(BASE.replace('/geo/','/geo_pre/')+'group_rank.json?t='+t,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null).then(x=>x||get('group_rank.json')):get('group_rank.json')),get('fingerprints.json'),get('group_bt.json'),(ZPRE?fetch(BASE.replace('/geo/',location.search.includes('pre')?'/hiwin_pre/':'/hiwin/')+'zhan.json?t='+t,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null):get('spec_now.json')),window.GeoBr?GeoBr.load():null,window.Cls?Cls.load():null]).then(([a,b,c,d])=>{R=a;FP=b;BT=c;SP=d;render();cards()});return loaded}

// 全部地緣：每家地緣分點的買超要佔同期成交量 ≥ S.pct %（12-26 起網頁上自己輸入，預設 0.5，0＝全部列出）
let nrK=null,nrV=null;
function nearR(){if(!RN)return null;const p=+S.pct||0,k=RN.updated+'|'+p;if(nrK===k)return nrV;
  const f=a=>{if(!(p>0))return a;const o=[];for(const r of a){if(!r.vol){o.push(r);continue}const dh=r.dh.filter(x=>x[2]/r.vol*100>=p);if(!dh.length)continue;
    if(dh.length===r.dh.length){o.push(r);continue}const net=dh.reduce((s,x)=>s+x[2],0);
    o.push(Object.assign({},r,{dh,net,share:Math.round(net/r.vol*1000)/10,dmin:dh[0][1],cap:r.cap!=null&&r.net?Math.round(net/r.net*r.cap*100)/100:r.cap}))}
    return o.sort((x,y)=>(y.cap||0)-(x.cap||0))};
  const rank={};for(const w in RN.rank)rank[w]=f(RN.rank[w]);nrK=k;nrV=Object.assign({},RN,{rank});return nrV}
function rows(){
  if(!R)return [];const RR=S.all?nearR():R;if(!RR)return [];let a;
  if(S.w==='all'){const M=new Map();['20','40','60'].forEach(w=>(RR.rank[w]||[]).forEach(r=>{let m=M.get(r.c);if(!m){m={};M.set(r.c,m)}if(!m[w])m[w]=r;}));
    a=[...M.values()].map(m=>{const ws=['20','40','60'].filter(w=>m[w]),top=Math.max(...ws.map(w=>m[w].tier||0)),W=['40','60','20'].find(w=>m[w]&&(m[w].tier||0)===top);return Object.assign({},m[W],{W,ws})});
    a.sort((x,y)=>y.ws.length-x.ws.length||(y.tier||0)-(x.tier||0)||((y.cap||0)-(x.cap||0)));}
  else a=(RR.rank[S.w]||[]).slice();
  if(window.Cls&&Cls.flt)a=a.filter(r=>Cls.match(r.c));
  if(S.quiet)a=a.filter(r=>r.chg!=null&&Math.abs(r.chg)<=10&&r.ma!=null&&r.ma<=10);
  if(S.dh)a=a.filter(r=>r.dh&&r.dh.length);
  if(S.ar)a=a.filter(r=>r.area===S.ar);
  if(Q){const q=Q.toLowerCase();a=a.filter(r=>(r.c+r.n).toLowerCase().includes(q)||r.m.some(m=>m[0].includes(Q)))}
  if(S.sk&&SK[S.sk]){const f=SK[S.sk];a.sort((x,y)=>{const u=f(x),v=f(y);if(u==null&&v==null)return 0;if(u==null)return 1;if(v==null)return -1;return (u-v)*S.sd})}
  if(S.w==='all')a.sort((x,y)=>y.ws.length-x.ws.length);   // 共表：三期都有的永遠排前面，欄位排序只在同一層裡
  return a;
}
// 排序：點欄位標題，第一次大到小（離公司小到大），再點反過來，第三次回到原本的排名
const SK={net:r=>r.cap!=null?r.cap:-1e9,share:r=>r.share,sync:r=>r.sync,dmin:r=>r.dmin,trk:r=>r.tn?r.tw/r.tn:null,chg:r=>r.chg,gr:r=>r.gr,ma:r=>r.ma,hi:r=>r.hi};
const SK0={dmin:1};
function th(k,label,sub){const on=S.sk===k;return `<th class="nos srt${on?' on':''}" data-k="${k}">${label}${on?(S.sd<0?' ▼':' ▲'):''}${sub?`<small>${sub}</small>`:''}</th>`}
// 12/26 預覽：累計買超淡底＋暗金線、股價線改暗灰（不用亮白）
function spark(cum,px){const w=108,h=28,n=cum.length;if(n<2)return '';
  const c0=Math.min(0,...cum),c1=Math.max(1,...cum),p0=Math.min(...px),p1=Math.max(...px);
  const X=i=>(i/(n-1)*w).toFixed(1),Y=v=>(h-1-(v-c0)/(c1-c0)*(h-2)).toFixed(1),PY=v=>(h-1-(v-p0)/((p1-p0)||1)*(h-2)).toFixed(1);
  return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path d="M0 ${Y(0)} ${cum.map((v,i)=>`L${X(i)} ${Y(v)}`).join(' ')} L${w} ${Y(0)}Z" fill="rgba(201,164,83,.07)"/><path d="${cum.map((v,i)=>`${i?'L':'M'}${X(i)} ${Y(v)}`).join(' ')}" fill="none" stroke="#c9a453" stroke-width="1.4" stroke-linejoin="round"/><path d="${px.map((v,i)=>`${i?'L':'M'}${X(i)} ${PY(v)}`).join(' ')}" fill="none" stroke="#7d8692" stroke-width="1" stroke-linejoin="round"/></svg>`}
// 12/27 上線（使用者設計稿，備份 zl_geo_prekm.js）：地緣分點欄降噪——分點名鈦銀灰、公里數三段（1 公里內翠綠＋小點、地緣半徑內暗綠、半徑外暗灰；這欄的分點都在半徑內，所以只會出現前兩段）、
// 低買高賣戰績改香檳金細框小膠囊（含小盾）、地緣高手名字前加翠綠小皇冠，戰金盾照舊
const GCROWN='<svg class="gcr" viewBox="0 0 24 22" width="13" height="12" aria-hidden="true"><path d="M2.5 6.5l5.2 4.6L12 3.5l4.3 7.6 5.2-4.6-1.9 10H4.4z" fill="#3aa57f"/><rect x="4.4" y="18.3" width="15.2" height="2.7" rx="1.2" fill="#3aa57f"/></svg>';
const GSHD='<svg viewBox="0 0 20 22" width="9" height="10" aria-hidden="true"><path d="M10 1l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V4z" fill="#d4ad57"/><path d="M10 6.2l3.8 1.4v2.9c0 2.4-1.6 4.3-3.8 5.3-2.2-1-3.8-2.9-3.8-5.3V7.6z" fill="#2a2213"/></svg>';
{const z=document.createElement('style');z.textContent='#gtb td.dh .gcr{vertical-align:-1px;margin-right:4px}#gtb td.dh .gsp{display:inline-block;width:17px}#gtb td.dh .gbn{color:#cbd5e1;font-weight:600}#gtb td.dh .gkm{display:inline;margin-left:5px;font-size:11.5px;color:#5f8f78}#gtb td.dh .gkm.fr{color:#64748b}#gtb td.dh .gkm.nr{color:#4fae86}#gtb td.dh .gkm.nr::before{content:"";display:inline-block;width:5px;height:5px;border-radius:50%;background:#4fae86;margin-right:4px;vertical-align:2px}#gtb td.dh .dhb.fy2{display:inline-flex;align-items:center;gap:3px;border:1px solid rgba(190,150,70,.5);background:rgba(28,22,12,.75);color:#d9b45f;font-weight:700;padding:0 5px;border-radius:5px}';document.head.appendChild(z)}
function dhCell(r){if(!r.dh||!r.dh.length)return '<span class="dim">—</span>';
  const anyHi=r.dh.slice(0,3).some(x=>x[10]||x[11]);
  return r.dh.slice(0,3).map(x=>{const t=[];if(x[10])t.push(window.Badge?Badge('z',`戰：在這檔偷吃 ${x[10][0]} 次有結果、${x[10][1]} 次賣在成本上面${x[10][2]!=null?'，平均 +'+x[10][2]+'%':''}`,null,1):`<i class="dhb zh">戰</i>`);if(x[11])t.push(`<i class="dhb fy2" title="在這檔低買高賣：${x[11][0]} 趟有結果、${x[11][1]} 趟賣在成本上面，平均 ${x[11][2]>0?'+':''}${x[11][2]}%">${GSHD}${x[11][0]}趟 ${x[11][2]>0?'+':''}${Math.round(x[11][2])}%</i>`);
    const hi=!!(x[10]||x[11]),near=x[1]!=null&&x[1]<1;
    return `${hi?`<span title="地緣高手：離公司近，又是「戰」或在這檔低買高賣">${GCROWN}</span>`:(anyHi?'<i class="gsp"></i>':'')}<span class="gbn" title="${esc(x[0])} 離公司 ${f1(x[1])} km，期間買超 ${x[2]} 張${x[9]!=null?'（約佔它總買進 '+f1(x[9])+'%）':''}">${esc(x[0])}</span><small class="gkm${near?' nr':''}">${f1(x[1])}km</small>${t.join('')}`}).join('<br>')}
function hotBtns(){const el=$('gHotB');if(!el||!window.Cls||!Cls.fineHeat)return;const f=Cls.flt,on=(k,v)=>f&&f.k===k&&f.v===v?' on':'';
  const fi=Cls.fineHeat.slice(0,6).map(x=>x[1]),th=Cls.themeHeat.map(x=>x[1]).slice(0,6);   // 12/28：題材和飛龍策題材熱度同順序，產業有同名的也照列
  el.innerHTML=(Cls.liveT?`<span title="盤中用即時報價重算的熱度（每 20 秒）：今天創 100 日新高家數 → 漲停家數 → 平均漲幅" style="font-size:10.5px;color:#5d6672;margin-right:8px;cursor:help">盤中 ${Cls.liveT}</span>`:'')+(fi.length?`<span class="hk">產業</span>`+fi.map(t=>{const w=Cls.why?Cls.why('產業',t):{c:'',s:''};return `<span class="cpl${w.c}${on('產業',t)}" data-cf="產業|${esc(t)}" title="熱門產業${w.s?'：'+w.s:''}・點一下只看${esc(t)}，再點一次取消">${esc(t)}</span>`}).join(''):'')+(th.length?`<span class="hk">題材</span>`+th.map(t=>{const w=Cls.why?Cls.why('題材',t):{c:Cls.HOT[t]?' hot':'',s:''};return `<span class="cpl${w.c}${on('題材',t)}" data-cf="題材|${esc(t)}" title="熱門題材${w.s?'：'+w.s:''}・點一下只看${esc(t)}，再點一次取消">${esc(t)}</span>`}).join(''):'');}
function render(){
  $('gSp').classList.toggle('on',S.sp);$('gGrp').hidden=!S.sp;$('gSpCold').hidden=!S.sp;$('gSpCold').classList.toggle('on',!!S.spCold);$('gGrp').classList.toggle('on',S.grp);$('gFlt').style.display=S.sp?'none':'contents';$('gW').parentNode.style.display=S.sp?'none':'';$('gArG').style.display=S.sp?'none':'';
  document.querySelectorAll('#geoSec .cards2').forEach(x=>x.style.display=S.sp?'none':'');
  $('gtb').classList.toggle('sp',!!S.sp);if(S.sp)return renderSp();
  if(!R){$('gn').textContent='資料還沒準備好（雲端第一次計算中）';$('gtb').innerHTML='';return}
  document.querySelectorAll('#gW button').forEach(b=>b.classList.toggle('on',b.dataset.w===S.w));
  $('gQuiet').classList.toggle('on',S.quiet);$('gDh').classList.toggle('on',S.dh);$('gAll').classList.toggle('on',S.all);$('gPctW').hidden=!S.all;if(document.activeElement!==$('gPct'))$('gPct').value=S.pct;if(S.all&&!RN)loadN();document.querySelectorAll('#gAr [data-ar]').forEach(b=>b.classList.toggle('on',b.dataset.ar===(S.ar||'')));
  hotBtns();
  const a=rows();
  $('gn').textContent=S.all?(RN?`${RN.date} · 全部地緣 ${a.length} 檔`:'讀取中…'):`${R.date} · ${a.length} 組`;
  const head=`<thead><tr><th class="nos">#</th><th class="l nos">股票</th><th class="l nos"><span class="qjh"><img src="img/ic_qj.png?v=2" alt="" width="18" height="18">千軍共進<i>・</i>節奏同步</span></th><th class="l nos">${S.all?'地緣分點<small>公司附近、這段期間買超</small>':'地緣高手<small>公司附近＋戰／在這檔低買高賣</small>'}</th>${th('net','群組買超','佔股本 %')}${th('share','佔量比')}${th('sync','同步','天')}${th('dmin','離公司','km')}${th('trk','低買高賣','高賣/次數')}${th('gr','這組人報酬','現價比他們買進均價')}${th('ma','離月線')}${th('hi','離高點')}<th class="nos l">累計買超 vs 股價</th></tr></thead>`;
  $('gtb').innerHTML=head+'<tbody>'+a.map((r,i)=>{
    const jt=r.jt?`<small class="${r.same?'same':''}" title="${esc((r.jt[1]||[]).join('、'))}">${r.same?'同集團＋同組分點 · ':''}${esc(r.jt[0]||'相關：'+(r.jt[1]||[]).slice(0,3).join('、'))}</small>`:'';
    const tier=r.tier===3?'<small class="same" style="color:#ff5d52">最強：群組裡有地緣高手</small>':'';
    const kn=r.kn?`<small class="same" style="color:#c792ea">${esc(r.kn)}</small>`:'';
    const mem=r.m.map(m=>m[0]).join('、');
    return `<tr data-i="${i}" tabindex="0"><td class="rk">${i+1}</td><td class="l nm"><b>${esc(r.c)} ${esc(r.n)}</b>${window.Cls&&Cls.selfTag?Cls.selfTag(r.c):''}${r.ws?`<span class="wk" title="在 ${r.ws.join('、')} 日上榜；這列的數字用 ${r.W} 日">${['20','40','60'].map(w=>`<i class="${r.ws.includes(w)?'y':''}">${w}</i>`).join('')}</span>`:''}${window.Z4?Z4.tag(r.c):''}${window.HiWin?HiWin.html(r.c):''}${tier}${kn}${jt}${window.Cls?`<div style="font-size:12px;color:#b4bcc7;margin-top:2px;white-space:nowrap">${Cls.indHtml(r.c)} ${Cls.pills(r.c,1)}</div>`:''}</td>
      <td class="gm" title="${esc(mem)}">${r.m.length?`<b style="color:#a8894a;font-weight:500">${esc(r.area)} ${r.m.length} 家</b>${esc(mem)}`:'<span class="dim">沒有群組</span>'}</td>
      <td class="gm dh">${dhCell(r)}</td>
      <td class="up" style="font-weight:600">${r.cap!=null?`<span class="${r.cap>0?'up':r.cap<0?'dn':'dim'}">${r.cap>0?'+':''}${r.cap.toFixed(2)}</span>`:'<span class="dim">—</span>'}<small style="display:block;color:#8a929c;font-weight:400">${r.net.toLocaleString()} 張</small></td><td>${f1(r.share)}</td><td>${r.sync}</td>
      <td>${r.dmin==null?'<span class="dim">—</span>':`<span style="color:${r.dmin<=10?'#f3c35b':'#c5ccd6'}">${f1(r.dmin)}</span><small class="dim" style="display:block;font-size:11px">平均 ${f1(r.davg)}</small>`}</td>
      <td class="tr">${r.tn?`<span style="color:${r.lo>=50?'#ff5d52':r.tw/r.tn>=.5?'#f3c35b':'#8a93a0'};font-weight:600">${r.tw}/${r.tn}</span><small>${f1(r.tw/r.tn*100)}${r.tr!=null?` · 平均 ${r.tr>0?'+':''}${f1(r.tr)}`:''}</small>`:'<span class="dim">還沒有</span>'}</td>
      <td title="同期間股價 ${r.chg!=null?(r.chg>0?'+':'')+r.chg+'%':'—'}">${sg(r.gr,1)}</td><td>${sg(r.ma,1)}</td><td>${sg(r.hi,1)}</td><td class="sp">${spark(r.cum,r.px)}</td></tr>`+
      (open===r.c+S.w?detail(r):'')}).join('')+'</tbody>';
  if(!a.length)$('gtb').innerHTML=head+`<tbody><tr><td colspan="13" class="empty">這個條件下沒有群組</td></tr></tbody>`;
  if(open){const r=a.find(x=>x.c+S.w===open);if(r)drawDetail(r)}
}
// 專在買：全市場「這檔的低買高賣老手」這一次偷吃還抱著
const SPK={g:r=>r.g,rec:r=>r.w/r.t+r.t/1000,avg:r=>r.avg,d:r=>+r.d.replace(/\D/g,''),now:r=>r.now,n20:r=>r.n20,km:r=>r.km};
const SPK0={km:1};
function th2(k,label,sub){const on=S.spk===k;return `<th class="nos srt${on?' on':''}" data-sk="${k}">${label}${on?(S.spd<0?' ▼':' ▲'):''}${sub?`<small>${sub}</small>`:''}</th>`}
function spFrom(d){const t=new Date(d.replace(/\//g,'-')+'T00:00:00');t.setDate(t.getDate()-58);return `${t.getFullYear()}/${String(t.getMonth()+1).padStart(2,'0')}/${String(t.getDate()).padStart(2,'0')}`}
// 族群：同一個細產業或題材，有幾檔不同股票有「專」在買
function spGroups(){if(SP._g||!window.Cls||!Cls.S)return;const cnt={};
  const labs=c=>{const a=[];const i=Cls.ind(c);if(i)a.push(i);Cls.thAll(c).forEach(t=>{if(!a.includes(t))a.push(t)});return a};
  const seen={};SP.rows.forEach(r=>{labs(r.c).forEach(l=>{const k=l+'|'+r.c;if(!seen[k]){seen[k]=1;cnt[l]=(cnt[l]||0)+1}})});
  SP.rows.forEach(r=>{let best=null,bn=0;labs(r.c).forEach(l=>{if(cnt[l]>bn){bn=cnt[l];best=l}});r.g=bn;r.gl=best});SP._g=1}
// 還沒漲用的 20MA 乖離：讀主力排行同一份 zl_web.json（只在按下還沒漲時讀）
let ZB=null,zbP=null;
function loadZB(){if(zbP)return;zbP=fetch('https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/zl_web.json?t='+t).then(r=>r.json()).then(j=>{ZB={};(j.rows||[]).forEach(z=>ZB[z.c]=z.b);render()}).catch(()=>{ZB={};render()})}
function spRows(){spGroups();let a=(SP&&SP.rows||[]).slice();
  if(window.Cls&&Cls.flt)a=a.filter(r=>Cls.match(r.c));
  if(S.grp){a=a.filter(r=>r.g>=2);if(!S.spk)a.sort((x,y)=>(y.g-x.g)||(x.gl<y.gl?-1:x.gl>y.gl?1:0)||(+y.d.replace(/\D/g,'')-+x.d.replace(/\D/g,'')))}
  if(S.spCold){if(!ZB){loadZB();return []}
    a=a.filter(r=>r.now!=null&&Math.abs(r.now)<=10&&ZB[r.c]!=null&&ZB[r.c]<=10)}
  if(Q){const q=Q.toLowerCase();a=a.filter(r=>(r.c+r.n+r.b).toLowerCase().includes(q))}
  if(ZPRE&&!S.spk&&!S.grp)a.sort((x,y)=>(y.avg||0)-(x.avg||0));   // 預覽：最強的在最上面
  if(S.spk&&SPK[S.spk]){const f=SPK[S.spk];a.sort((x,y)=>{const u=f(x),v=f(y);if(u==null&&v==null)return 0;if(u==null)return 1;if(v==null)return -1;return (u-v)*S.spd})}
  return a}
function renderSp(){
  if(!SP){$('gn').textContent='百戰之師：雲端計算中，等一下再看';$('gtb').innerHTML='';$('gNote').innerHTML='';return}
  const a=spRows();$('gn').textContent=`${SP.date} · ${a.length} 組`;
  const head=`<thead><tr><th class="nos">#</th><th class="l nos">股票</th>${th2('g','同族群','幾檔有'+ZW+'在買').replace('class="nos','class="l nos')}<th class="l nos">分點<small>這檔的低買高賣老手</small></th>${th2('rec','這檔紀錄','高賣/次數')}${th2('avg','平均報酬')}${th2('d','這次偷吃','成立日')}<th class="nos">張<small>成本</small></th>${th2('now','現價比成本')}${th2('n20','近20日','買賣超 張')}${th2('km','離公司','km')}</tr></thead>`;
  $('gtb').innerHTML=head+'<tbody>'+(a.length?a.map((r,i)=>`<tr data-sp="${i}" tabindex="0" title="在潛龍鏡打開，選取這次偷吃的 40 天到今天，分點表裡 ${esc(r.b)} 會標「${ZW}」">
    <td class="rk">${i+1}</td><td class="l nm"><b>${esc(r.c)} ${esc(r.n)}</b>${window.Cls&&Cls.selfTag?Cls.selfTag(r.c):''}${window.Z4?Z4.tag(r.c):''}${window.Cls?`<div style="font-size:12px;color:#b4bcc7;margin-top:2px;white-space:nowrap">${Cls.indHtml(r.c)} ${Cls.pills(r.c,1)}</div>`:''}</td><td class="l">${r.g>=2?`<span style="color:#f3c35b;font-weight:600" title="${esc(r.gl)} 有 ${r.g} 檔有「${ZW}」在買">${r.g}</span><small class="dim" style="display:block;font-size:11px">${esc(r.gl)}</small>`:'<span class="dim">—</span>'}</td>
    <td class="l" style="color:#6fc7c0;font-weight:600">${esc(r.b)}</td>
    <td><span style="color:${r.w===r.t?'#ff5d52':'#f3c35b'};font-weight:600">${r.w}/${r.t}</span></td>
    <td>${sg(r.avg,1)}</td><td>${esc(r.d)}</td>
    <td>${r.lot.toLocaleString()}<small class="dim" style="display:block;font-size:11px">${r.cost}</small></td>
    <td>${sg(r.now,1)}</td><td>${r.n20==null?'<span class="dim">—</span>':sg(r.n20)}</td>
    <td>${r.km==null?'<span class="dim">—</span>':`<span style="color:${r.km<=10?'#f3c35b':'#c5ccd6'}"${r.via?` title="離大股東 ${r.via} 登記地址"`:''}>${f1(r.km)}${r.via?'<small class="dim">股</small>':''}</span>`}</td></tr>`).join(''):'<tr><td colspan="11" class="empty">沒有符合的</td></tr>')+'</tbody>';
  $('gNote').innerHTML=(ZPRE?`百戰之師 = 潛龍鏡標「戰」的分點：在這檔偷吃 3 趟以上每次都賣在成本上面、平均 ≥ 15%；或 4 趟以上最多輸 1 趟、平均 ≥ 15%，分點離公司 ≤ 15 公里（外資、總公司不算），價格已還原除權息、減資`:`百戰之師 = 某家分點在這檔「偷吃」過 2 次以上、多數高賣（潛龍鏡分點名字旁標「專」）`)+`，而它在這檔最新一次偷吃還沒有結果，也就是還抱著、還沒賣掉一半。偷吃 = 40 個交易日內買超 ≥ 10 張且 ≥ 成交量 1%、幾乎不賣、買 3 天以上；120 天內賣掉一半就算結束。隔日衝分點不列。<br>同族群 = 這檔的細產業或題材裡，有幾檔不同股票有老手在買（取最多的那個）；按「同族群」只看 2 檔以上、同族群的排在一起。點細產業或題材小圓標只看那一群。<br>尚未發動 = 現價比這次偷吃的成本在 ±10 以內，而且收盤離 20MA 乖離 ≤ 10（乖離和飛龍策一樣）。<br>平均報酬 = 它在這檔過去每次偷吃的報酬（只算抱著的期間）。現價比成本 = 最新收盤比這次偷吃的成本。近20日 = 它最近 20 個交易日在這檔的買賣超（只算進前 15 大的日子）。這次偷吃成立日 = 條件剛好成立的那天，成本是它前 40 個交易日的買進均價。${ZPRE?'預設照平均報酬高到低排':'預設照成立日新到舊排'}，點欄位標題可以排序。點一列到潛龍鏡，選取這次偷吃的 40 個交易日到今天，分點表裡這家分點會標「${ZW}」。`;
}
function detail(r){
  return `<tr class="gx"><td colspan="13"><div class="wrapx"><div><canvas class="mp" id="gxm"></canvas><div class="lg"><span style="color:#f3c35b">★</span> 公司　<span style="color:#f0443a">●</span> 群組分點（大小＝買超張數，虛線連到公司）</div></div>
    <div><canvas class="cv2" id="gxc"></canvas><div class="lg"><span style="color:#f3c35b">━</span> 這組每天加起來的累計買超　<span style="color:#c5ccd6">━</span> 股價（${r.W||S.w} 個交易日）</div>
    <p class="ml">${r.m.map(m=>`<b>${esc(m[0])}</b> ${sg(m[1])} 張（買 ${m[2].toLocaleString()} 賣 ${m[3].toLocaleString()}）${m[4]!=null?` · 離公司 ${f1(m[4])} km`:''}${m[7]?` · 過去偷吃 ${m[8]}/${m[7]} 次高賣`:''}`).join('<br>')}</p>
    <a href="./#${esc(r.c)}${r.d0?"@"+r.d0+"-"+r.d1:""}">在潛龍鏡打開 ${esc(r.c)} ${esc(r.n)} →</a></div></div></td></tr>`}
function drawDetail(r){
  const mp=$('gxm'),cv=$('gxc');if(!mp||!window.GeoBr)return;
  const buy=r.m.map(m=>({n:m[0],net:m[1]}));
  r.m.forEach(m=>{if(!GeoBr.br[m[0]])GeoBr.br[m[0]]={lat:m[5],lng:m[6],p:2}});
  GeoBr.drawMap(mp,{code:r.c,buy,sell:[],groups:[{mem:buy}],near:10});
  GeoBr.drawCurve(cv,r.cum,r.px,null,'#f3c35b');
}
$('gtb').addEventListener('click',e=>{if(S.sp){const h2=e.target.closest('th[data-sk]');if(h2){const k=h2.dataset.sk,d0=SPK0[k]?1:-1;if(S.spk!==k){S.spk=k;S.spd=d0}else if(S.spd===d0)S.spd=-d0;else S.spk=null;save();render();return}const tr=e.target.closest('tr[data-sp]');if(tr){const r=spRows()[+tr.dataset.sp];location.href=`./#${r.c}@${spFrom(r.d)}-${SP.date}`}return}const h=e.target.closest('th[data-k]');if(h){const k=h.dataset.k,d0=SK0[k]?1:-1;if(S.sk!==k){S.sk=k;S.sd=d0}else if(S.sd===d0)S.sd=-d0;else S.sk=null;open=null;save();render();return}const tr=e.target.closest('tr[data-i]');if(!tr||e.target.closest('a'))return;const r=rows()[+tr.dataset.i];const k=r.c+S.w;open=open===k?null:k;render()});
$('gtb').addEventListener('keydown',e=>{if(e.key==='Enter'){const tr=e.target.closest('tr[data-i],tr[data-sp]');if(tr)tr.click()}});
document.querySelectorAll('#gW button').forEach(b=>b.addEventListener('click',()=>{S.w=b.dataset.w;save();open=null;render()}));
$('gQuiet').addEventListener('click',()=>{S.quiet=!S.quiet;save();render()});
$('gDh').addEventListener('click',()=>{S.dh=!S.dh;if(S.dh)S.all=false;save();render()});   // 地緣高手、全部地緣二選一
$('gAll').addEventListener('click',()=>{S.all=!S.all;if(S.all)S.dh=false;save();render()});
$('gPct').addEventListener('input',e=>{const v=parseFloat(e.target.value);S.pct=isFinite(v)&&v>=0?v:0;save();render()});
document.querySelectorAll('#gAr [data-ar]').forEach(b=>b.addEventListener('click',()=>{S.ar=b.dataset.ar;save();render()}));
$('gGrp').addEventListener('click',()=>{S.grp=!S.grp;save();render()});
$('gSpCold').addEventListener('click',()=>{S.spCold=!S.spCold;save();render()});
if(window.Cls){const pf=Cls.onFilter;Cls.onFilter=f=>{if(pf)pf(f);if(!$('geoSec').hidden)render()}}
$('gSp').addEventListener('click',()=>{S.sp=!S.sp;open=null;save();render();if(!S.sp)cards()});
$('gq').addEventListener('input',e=>{Q=e.target.value.trim();render()});
addEventListener('resize',()=>{if(open&&R){const r=rows().find(x=>x.c+S.w===open);if(r)drawDetail(r)}});


let QJ=null,qjL=null,QO=null;const QS=Object.assign({k:'r',d:-1,f:'win'},JSON.parse(localStorage.getItem('zl_qj2')||'{}'));
function qjCard(){const el=$('gKnownCard');if(!el)return;
  if(!QJ){el.innerHTML='<h3 class="qjt">千軍績效排行</h3><p>讀取中…</p>';if(!qjL)qjL=get(location.pathname.includes('zl_qj')?'qj_perf_pre.json':'qj_perf.json').then(x=>{QJ=x||{rows:[]};qjCard()});return}
  const rows=QJ.rows||[],st=x=>x[9]==='出清'||x[9]==='換段';
  const win=x=>{const m=x[17]||[];return m.length>=2&&m.every(a=>a[8]!=null&&a[8]>0)};   // 每家分點自己的已實現都賺，才算戰績
  let L=rows.filter(x=>QS.f==='win'?win(x):QS.f==='done'?st(x):QS.f==='hold'?!st(x):true);
  const key=x=>QS.k==='u'?(st(x)?null:x[7]):x[5];
  L=L.slice().sort((a,b)=>{const va=key(a),vb=key(b);if(va==null&&vb==null)return (b[7]??-1e9)-(a[7]??-1e9);if(va==null)return 1;if(vb==null)return -1;return QS.d*(va-vb)});
  const nDone=rows.filter(st).length,nWin=rows.filter(win).length;
  const fb=(f,t)=>`<button data-qf="${f}" class="${QS.f===f?'on':''}">${t}</button>`;
  const th=(k,t,tip)=>`<th class="nos qs${QS.k===k?' on':''}" data-qk="${k}" title="${tip}">${t}${QS.k===k?(QS.d<0?' ▼':' ▲'):''}</th>`;
  const realC=x=>x[5]==null?'<span class="dim">還沒賣</span>':`${sg(x[5],1)}<small>賣 ${x[6]}%</small>`;
  const unC=x=>x[9]==='出清'?`<span class="dim">出清</span><small>${esc((x[10]||'').slice(2))}</small>`:x[9]==='換段'?`<span class="qjo" title="下一段又開始了，這段停在 ${esc(x[10]||'')}">${x[7]==null?'—':(x[7]>0?'+':'')+f1(x[7])}</span><small>停 ${esc((x[10]||'').slice(5))}</small>`:x[7]==null?'<span class="dim">—</span>':`${sg(x[7],1)}<small>抱 ${x[8]}%</small>`;
  const kx=x=>x[0]+'|'+x[2];
  const link=x=>'./#'+encodeURIComponent(`${x[0]}@${x[16]||x[2]}-${x[10]||QJ.date||''}&brs=${x[4].join(',')}`);
  const det=x=>{const m=x[17]||[];if(!m.length)return '<tr class="qjd"><td colspan="6" class="dim">還沒有明細</td></tr>';
    const half=a=>a[6]==null?'<span class="dim">還沒</span>':`<span class="${a[7]>a[2]?'up':a[7]<a[2]?'dn':'dim'}">${a[6]}天・${a[7]}</span>`;
    const un=a=>a[9]!=null?`<span style="opacity:.75">${sg(a[9],1)}</span>`:(a[8]!=null?'<span class="dim">賣光</span>':'<span class="dim">—</span>');
    return `<tr class="qjd"><td colspan="6"><div class="qjdw"><table class="qjdt"><thead><tr><th class="l">分點</th><th title="這段期間這家買進的張數">布局張</th><th title="買進成本（還原）">均價</th><th title="最後一次出現後 20 個交易日內最高價比均價">1月最高</th><th title="60 個交易日內">3月最高</th><th title="120 個交易日內">半年最高</th><th class="l" title="從起算日起，賣到最多部位的一半花幾天、那時的賣出均價（還原）">賣一半</th><th>已實現</th><th>未實現</th></tr></thead><tbody>${
      m.map(a=>`<tr><td class="l">${esc(a[0])}</td><td>${a[1].toLocaleString()}</td><td>${a[2]}</td><td>${sg(a[3],1)}</td><td>${sg(a[4],1)}</td><td>${sg(a[5],1)}</td><td class="l">${half(a)}</td><td>${a[8]==null?'<span class="dim">還沒賣</span>':sg(a[8],1)}</td><td>${un(a)}</td></tr>`).join('')}</tbody></table></div>
      <a class="qjgo" href="${link(x)}">在潛龍鏡打開這段，這組分點自動勾好 →</a></td></tr>`};
  el.innerHTML=`<h3 class="qjt">千軍績效排行<small>同一組人一起偷吃後，實際賣掉賺多少、還抱著的帳面多少；每晚更新，只加不刪（${esc(QJ.date||'')}，共 ${rows.length} 段、每家都賺 ${nWin}、已定案 ${nDone}）</small></h3>
    <div class="qjb"><div class="seg" id="qjF">${fb('win','每家都賺')}${fb('','全部')}${fb('hold','還抱著')}${fb('done','已定案')}</div></div>
    <div class="qjw"><table class="qjtb"><thead><tr><th class="nos">#</th><th class="l nos">股票</th><th class="nos">期間</th><th class="l nos">出現的分點</th>${th('r','已實現','賣掉那些張：賣價（當天還原收盤）比成本；小字＝賣掉的佔這段買進的幾 %')}${th('u','未實現','還抱著的張數：最新還原收盤比成本；小字＝還抱的佔買進幾 %。出清＝剩不到最多時的一成，這段就定案')}</tr></thead><tbody>${
    L.slice(0,200).map((x,i)=>`<tr data-qo="${esc(kx(x))}" class="${QO===kx(x)?'on':''}" title="點一下看每家分點的明細"><td class="rk">${i+1}</td><td class="l"><a class="qjs" href="${link(x)}" title="在潛龍鏡打開這段，這組分點自動勾好">${esc(x[0])} ${esc(x[1])}</a>${x[15]?`<small class="qjk">${esc(x[15])}</small>`:''}</td><td>${esc(x[2].slice(2))}～${esc(x[3].slice(5))}</td><td class="l qjm" title="${esc(x[4].join('、'))}">${x[4].map(esc).join('、')}</td><td class="qn">${realC(x)}</td><td class="qn">${unC(x)}</td></tr>${QO===kx(x)?det(x):''}`).join('')}</tbody></table></div>
    <p data-fold class="qjn">算法：這組人第一次出現往前 40 個交易日起，每家分點每天買超就用當天收盤價（還原）加進成本，賣超就先扣這段買的部位、用當天收盤價當賣價；這段以前就有的舊部位賣掉不算。分點資料只有張數、沒有成交價，價格都用收盤估。同一檔下一段又開始的，這段停在前一天（「停」）。總公司分點、法人專戶、隔日衝、大眾分點不算在組裡。同步：每家分點在買進期間要有 3 天以上、而且佔它自己買超天數 3 成以上，是和組裡另一家同一天都買超的，才算這組人；同步太少的不硬湊，剩不到 2 家的就不列。每家都賺＝組裡每一家自己的已實現都是賺的（還沒賣的不算）。點一列看每家分點的明細，點股票名稱到潛龍鏡。</p>`;
  el.querySelectorAll('[data-qk]').forEach(b=>b.addEventListener('click',()=>{const k=b.dataset.qk;if(QS.k===k)QS.d=-QS.d;else{QS.k=k;QS.d=-1}qsave();qjCard()}));
  el.querySelectorAll('[data-qf]').forEach(b=>b.addEventListener('click',()=>{QS.f=b.dataset.qf;qsave();qjCard()}));
  el.querySelectorAll('tr[data-qo]').forEach(tr=>tr.addEventListener('click',e=>{if(e.target.closest('a'))return;QO=QO===tr.dataset.qo?null:tr.dataset.qo;const sc=el.querySelector('.qjw').scrollTop;qjCard();el.querySelector('.qjw').scrollTop=sc}));
}
function qsave(){try{localStorage.setItem('zl_qj2',JSON.stringify(QS))}catch(e){}}
function cards(){
  // 千軍績效排行：每一段千軍共進的已實現／未實現（data/geo/qj_perf.json，只加不刪）
  qjCard();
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
    `<table><thead><tr><th class="nos">#</th><th class="l nos">核心分點</th><th class="nos">地區</th><th class="nos">股票數</th><th class="l nos">出現過的股票（新到舊）</th></tr></thead><tbody>${fam.slice(0,20).map((f,i)=>`<tr style="cursor:default"><td class="rk">${i+1}</td><td class="l" style="white-space:normal;font-size:12.5px;color:#f3c35b">${f.core.slice(0,7).map(esc).join('、')}${f.core.length>7?` 等 ${f.core.length} 家`:''}</td><td>${esc(f.area)}</td><td>${f.n}</td><td class="l" style="white-space:normal;font-size:12.5px">${f.eps.slice(0,8).map(e=>`<a href="./#${esc(e[0])}" style="color:#c5ccd6;text-decoration:none">${esc(e[0])} ${esc(e[1])}</a> <small class="dim">${esc(e[2].slice(2,7))}</small>`).join('、')}</td></tr>`).join('')}</tbody></table>`:'<p>還沒有找到。</p>');
  if(!S.sp)$('gNote').innerHTML=R?`千軍共進・節奏同步 = 3 家以上分點，彼此 ${R.rule.radius} 公里內，同一段期間各自買超 ≥ ${R.rule.min_lot} 張且 ≥ 成交量 ${R.rule.min_share}%、賣出 ≤ 買進的 ${R.rule.max_sell}%、買超 ≥ ${R.rule.min_days} 天。同步 = 群組裡 2 家以上同一天都買超的天數。群組買超 = 這組人期間合計買超佔公司發行張數的 %，大股本的股票不會因為張數多就排前面。總公司分點（名字沒有「-」的，像國泰證券、富邦證券、凱基）、法人專戶和隔日衝分點不算在組合裡。這組人報酬 = 最新收盤比這組人在期間內的買進均價（每天收盤 × 買進張數加權，價格已還原），看他們自己賺多少，不是股價期間漲跌；滑過數字看同期間股價漲跌。離公司 = 群組分點到公司登記地址最近的距離（金字 = 10 公里內），地址轉座標用 OpenStreetMap，大多準到同一條路。<br>
    低買高賣 = 群組分點過去每次「偷吃」（只算它還抱著的期間，賣到一半就用它的賣出均價，之後的漲跌不算）（40 日、同樣條件）之後 ${R.rule.ep_h} 個交易日內，賣超累計到一半時賣出均價比偷吃成本高 = 高賣；和高勝率分點同一套「賣一半、比價格」的規則，起點換成偷吃，因為地方分點單日很少到 1,000 萬大買門檻。紅字 = 信心下限 ≥ 50、金字 = 高賣過半。<br>
    集團：手動清單（data/geo/conglomerates.csv，每檔寫出處）優先，其他用公司互動的直接投資關係。紫字「同集團＋同組分點」= 你命名過的分點組合，出現在同集團的另一檔。點一列打開地圖和累計買超圖。<br>地緣高手 = 公司附近（最近 10 家分點那個距離，3～15 公里；南部公司一律 20 公里，台南高雄住來住去也算）的分點，期間買超、幾乎不賣，又在這檔是「戰」（偷吃 3 趟以上都賣在成本上面、平均 ≥ 15%），或在這檔低買高賣過（2 趟以上有結果、賣在成本上面的趟數比較多、平均報酬 ≥ 10%，香檳金框寫趟數和平均報酬；名字前的綠皇冠＝地緣高手，1 公里內的距離用綠字加小點）。排序：群組裡有地緣高手的（最強）→ 有地緣高手 → 其他群組。`:'';
}
document.addEventListener('cls-live',()=>{const s=$('geoSec');if(!s||s.hidden)return;try{if(open==null)render();else hotBtns()}catch(e){console.warn(e)}});
{const h=location.hash.slice(1),t0=localStorage.getItem('zl_tab');if(h==='lm'||h==='geo')show(h);else if(!h&&(t0==='lm'||t0==='geo'))show(t0);}
})();
