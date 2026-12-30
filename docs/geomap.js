/* 地緣分點：座標、距離、同一組人（群組）、暗色地圖、群組累計買超小圖。潛龍鏡和金翠榜共用。
   資料：data/geo/branch.csv、company.csv、branch_track.json、tw_county.json（雲端每月更新座標，每晚更新紀錄） */
(function(){
const BASE='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/geo/';
const G={br:{},est:{},co:{},track:{},skill:{},nearR:{},outline:null,ready:null,
  rule:{minLot:10,minShare:1,maxSell:10,minDays:3,radius:70,minSize:3}};
function csv(t){const L=t.replace(/^\ufeff/,'').trim().split(/\r?\n/);const h=L.shift().split(',');
  return L.map(l=>{const v=[];let cur='',q=false;for(const ch of l){if(ch==='"'){q=!q;continue}if(ch===','&&!q){v.push(cur);cur='';continue}cur+=ch}v.push(cur);const o={};h.forEach((k,i)=>o[k]=v[i]);return o})}
function get(p,json){return fetch(BASE+p,{cache:'no-cache'}).then(r=>r.ok?(json?r.json():r.text()):null).catch(()=>null)}
G.load=function(){
  if(G.ready)return G.ready;
  G.ready=Promise.all([get('branch.csv'),get('company.csv'),get('branch_track.json',1),get('tw_county.json',1),get('branch_skill.json',1),get('near_r.json',1)]).then(([b,c,t,o,sk,nr])=>{
    if(sk&&sk.br)G.skill=sk.br;if(nr){G.wide=new Set(nr._wide||[]);delete nr._wide;G.bv=nr._bv||{};delete nr._bv;G.nearR=nr}
    // 沒有門牌地址、用地名估的位置：不算地緣、不上地圖（12/30 使用者「估的不算」），只在表上給約略公里數
    if(b)for(const r of csv(b))if(r.lat)(r['對應']==='地名'?G.est:G.br)[r['分點']]={lat:+r.lat,lng:+r.lng,p:+r['精度']||3,a:r['地址']};
    if(c)for(const r of csv(c))if(r.lat)G.co[r['代號']]={lat:+r.lat,lng:+r.lng,p:+r['精度']||3,a:r['地址'],n:r['名稱']};
    if(t&&t.br)G.track=t.br;
    G.outline=o;return G;
  });
  return G.ready;
};
const R=Math.PI/180;
G.km=function(a,b){if(!a||!b)return null;const dl=(b.lat-a.lat)*R,dn=(b.lng-a.lng)*R;
  const h=Math.sin(dl/2)**2+Math.cos(a.lat*R)*Math.cos(b.lat*R)*Math.sin(dn/2)**2;return 6371*2*Math.asin(Math.sqrt(h))};
G.dist=function(code,name){return G.km(G.co[code],G.br[name])};
G.distEst=function(code,name){return G.km(G.co[code],G.est[name])};
G.kmTxt=function(d,approx){if(d==null)return '';const s=d<10?d.toFixed(1):Math.round(d)+'';return (approx?'~':'')+s+'km'};
/* 分點本事：[大買次數, 20日賺, 20日平均, 布局次數, 大噴, 高勝率排行上, 飆股手排行上] → {hw,fly,few,txt} */
G.wide=new Set();G.bv={};
// 這段期間買超金額佔這家分點平均總買進的 %（地緣分點會集中在這檔；大券商總部型分點很分散）
G.conc=function(n,net,days,px){const v=G.bv[n];return v&&days?Math.abs(net)*px/10/(v*days)*100:0};
G.skillOf=function(n){const k=G.skill[n];if(!k||G.wide.has(n))return null;const hw=!!(k[5]||(k[0]>=3&&k[1]/k[0]>=2/3)),fly=!!(k[6]||(k[3]>=2&&k[4]>=1&&k[4]/k[3]>=.5));if(!hw&&!fly)return null;
  const few=!(k[5]||k[6]);const t=[];if(hw)t.push(k[5]?'高勝率排行':'大買後 20 日 '+k[1]+'/'+k[0]+' 次賺');if(fly)t.push(k[6]?'飆股手排行':'布局後大噴 '+k[4]+'/'+k[3]+' 次');
  return {hw,fly,few,txt:t.join('、')+(few?'（筆數少）':'')}};
G.area=function(lat,lng){if(lng>121.35&&lat<24.9)return '東部';if(lat>=24.6)return '北部';if(lat>=23.5)return '中部';return '南部'};
G.wilson=function(w,n){if(!n)return 0;const z=1.96,p=w/n,d=1+z*z/n,c=p+z*z/(2*n),r=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n));return (c-r)/d*100};

/* 同一組人：days=[{d,v,br:[[分點,買,賣]...]|null}]（選取區間每天），回傳群組（大到小） */
G.groups=function(days){
  const ru=G.rule,m=new Map();let vol=0;
  days.forEach((d,i)=>{vol+=d.v;if(!d.br)return;for(const[n,x,y]of d.br){let t=m.get(n);if(!t){t={n,b:0,s:0,bd:0,day:new Array(days.length).fill(0)};m.set(n,t)}t.b+=x;t.s+=y;if(x-y>0)t.bd++;t.day[i]+=x-y}});
  const cand=[...m.values()].filter(t=>{const net=t.b-t.s;return net>=Math.max(ru.minLot,vol*ru.minShare/100)&&t.s<=t.b*ru.maxSell/100&&t.bd>=ru.minDays&&G.br[t.n]});
  const par=cand.map((_,i)=>i),f=i=>{while(par[i]!==i){par[i]=par[par[i]];i=par[i]}return i};
  for(let i=0;i<cand.length;i++)for(let j=i+1;j<cand.length;j++)if(G.km(G.br[cand[i].n],G.br[cand[j].n])<=ru.radius)par[f(i)]=f(j);
  const gm=new Map();cand.forEach((t,i)=>{const k=f(i);if(!gm.has(k))gm.set(k,[]);gm.get(k).push(t)});
  const out=[];
  for(const mem of gm.values()){
    if(mem.length<ru.minSize)continue;
    mem.sort((p,q)=>(q.b-q.s)-(p.b-p.s));
    const net=mem.reduce((s,t)=>s+t.b-t.s,0);
    const daily=days.map((_,i)=>mem.reduce((s,t)=>s+t.day[i],0));
    let cum=0;const cumA=daily.map(x=>cum+=x);
    const sync=days.filter((_,i)=>mem.filter(t=>t.day[i]>0).length>=2).length;
    let tn=0,tw=0;for(const t of mem){const r=G.track[t.n];if(r){tn+=r[0];tw+=r[1]}}
    const la=mem.reduce((s,t)=>s+G.br[t.n].lat,0)/mem.length,lo=mem.reduce((s,t)=>s+G.br[t.n].lng,0)/mem.length;
    out.push({mem,net,share:vol?net/vol*100:0,sync,cum:cumA,tn,tw,lo:G.wilson(tw,tn),area:G.area(la,lo)});
  }
  out.sort((p,q)=>q.net-p.net);
  return out;
};

/* ---------- 地圖 ---------- */
const GROUP_COLORS=['#f3c35b','#4fc3d9','#c792ea','#ff9e64'];
G.colors=GROUP_COLORS;
function fitBox(pts,minSpan){
  let a=Infinity,b=-Infinity,c=Infinity,d=-Infinity;
  for(const p of pts){a=Math.min(a,p.lat);b=Math.max(b,p.lat);c=Math.min(c,p.lng);d=Math.max(d,p.lng)}
  if(!isFinite(a))return {la0:21.85,la1:25.35,lo0:119.95,lo1:122.05};
  const cy=(a+b)/2,cx=(c+d)/2;let sy=Math.max(b-a,minSpan)*1.45,sx=Math.max(d-c,minSpan)*1.45;
  return {la0:cy-sy/2,la1:cy+sy/2,lo0:cx-sx/2,lo1:cx+sx/2};
}
/* opt：{code, buy:[{n,net}], sell:[{n,net}], groups, near(km), full(bool)} */
G.drawMap=function(cv,opt){
  const dpr=window.devicePixelRatio||1,W=cv.clientWidth,H=cv.clientHeight;
  cv.width=W*dpr;cv.height=H*dpr;const x=cv.getContext('2d');x.setTransform(dpr,0,0,dpr,0,0);x.clearRect(0,0,W,H);
  const co=G.co[opt.code];
  const inG=new Map();(opt.groups||[]).forEach((g,gi)=>g.mem.forEach(t=>inG.set(t.n,gi)));
  const pts=[];if(co)pts.push(co);
  const focus=(opt.groups&&opt.groups.length)?[...inG.keys()]:(opt.buy||[]).slice(0,8).map(r=>r.n);
  for(const n of focus)if(G.br[n])pts.push(G.br[n]);
  const picks=[...(opt.picks||[])].filter(n=>G.br[n]);for(const n of picks)pts.push(G.br[n]);   // 勾選的分點一定要在畫面裡
  // 預設一律放大到公司附近（地緣範圍的 1.5 倍），勾選的分點在外面就把它也框進來；滾輪縮放用 opt.box
  let bx;
  if(opt.box)bx={...opt.box};
  else if(opt.full||!co||!opt.zoomNear)bx=opt.full?{la0:21.85,la1:25.35,lo0:119.95,lo1:122.05}:fitBox(pts,0.25);
  else{const r=Math.max(2,(opt.near||5)*1.5),dy=r/111,dx=r/(111.32*Math.cos(co.lat*R));
    bx={la0:co.lat-dy,la1:co.lat+dy,lo0:co.lng-dx,lo1:co.lng+dx};
    for(const n of picks){const b=G.br[n];if(b.lat<bx.la0||b.lat>bx.la1||b.lng<bx.lo0||b.lng>bx.lo1){
      const f=fitBox([co,...picks.map(m=>G.br[m])],0.05);bx={la0:Math.min(bx.la0,f.la0),la1:Math.max(bx.la1,f.la1),lo0:Math.min(bx.lo0,f.lo0),lo1:Math.max(bx.lo1,f.lo1)};break}}}
  // 保持比例：經度一度比緯度短
  const k=Math.cos((bx.la0+bx.la1)/2*R);
  let sx=(bx.lo1-bx.lo0)*k,sy=bx.la1-bx.la0;
  if(sx/sy>W/H){const ny=sx*H/W,c=(bx.la0+bx.la1)/2;bx.la0=c-ny/2;bx.la1=c+ny/2;sy=ny}
  else{const nx=sy*W/H/k,c=(bx.lo0+bx.lo1)/2;bx.lo0=c-nx/2;bx.lo1=c+nx/2}
  const px=p=>[(p.lng-bx.lo0)/(bx.lo1-bx.lo0)*W,(bx.la1-p.lat)/(bx.la1-bx.la0)*H];
  G._bx={...bx};
  const kmPx=W/((bx.lo1-bx.lo0)*111.32*k);
  // 縣市輪廓
  if(G.outline){
    x.lineJoin='round';
    for(const c of G.outline){
      x.beginPath();
      for(const r of c.r){r.forEach((q,i)=>{const[u,v]=px({lng:q[0],lat:q[1]});i?x.lineTo(u,v):x.moveTo(u,v)});x.closePath()}
      x.fillStyle='#141920';x.fill();x.strokeStyle='#2b333d';x.lineWidth=1;x.stroke();
    }
    if(!opt.full){x.font='11px "Noto Sans TC",sans-serif';x.fillStyle='#3d4652';x.textAlign='center';
      for(const c of G.outline){let s0=0,s1=0,n=0;const r=c.r.reduce((a,b)=>b.length>a.length?b:a,[]);for(const q of r){s0+=q[0];s1+=q[1];n++}
        if(!n)continue;const[u,v]=px({lng:s0/n,lat:s1/n});if(u>10&&u<W-10&&v>10&&v<H-10)x.fillText(c.n.replace('台','臺'),u,v)}}
  }
  // 地緣半徑
  if(co&&opt.near){const[u,v]=px(co);x.setLineDash([4,4]);x.strokeStyle='rgba(243,195,91,.45)';x.lineWidth=1;x.beginPath();x.arc(u,v,opt.near*kmPx,0,7);x.stroke();x.setLineDash([])}
  const maxNet=Math.max(1,...(opt.buy||[]).map(r=>Math.abs(r.net)),...(opt.sell||[]).map(r=>Math.abs(r.net)));
  const rad=n=>3+Math.sqrt(Math.abs(n)/maxNet)*8;
  G._hit=[];
  // 群組連線到公司
  if(co)for(const[n,gi]of inG){const b=G.br[n];if(!b)continue;const[u,v]=px(b),[a,c]=px(co);
    x.strokeStyle=GROUP_COLORS[gi%4]+'66';x.lineWidth=1;x.setLineDash([3,3]);x.beginPath();x.moveTo(u,v);x.lineTo(a,c);x.stroke();x.setLineDash([])}
  const dot=(r,col,ring)=>{const b=G.br[r.n];if(!b)return;const[u,v]=px(b);if(u<-20||u>W+20||v<-20||v>H+20)return;const s=rad(r.net);
    x.beginPath();x.arc(u,v,s,0,7);x.fillStyle=col;x.fill();
    if(ring){x.lineWidth=2;x.strokeStyle=ring;x.stroke()}
    G._hit.push({u,v,s:Math.max(s,6),r})};
  for(const r of (opt.sell||[]))if(!inG.has(r.n))dot(r,'rgba(31,191,107,.55)');
  for(const r of (opt.buy||[]))if(!inG.has(r.n))dot(r,'rgba(240,68,58,.6)');
  for(const r of (opt.buy||[]))if(inG.has(r.n))dot(r,'rgba(240,68,58,.85)',GROUP_COLORS[inG.get(r.n)%4]);
  // 群組成員不在前15（理論上都在）也畫
  // 公司
  if(co){const[u,v]=px(co);const g=x.createRadialGradient(u,v,0,u,v,16);g.addColorStop(0,'rgba(243,195,91,.55)');g.addColorStop(1,'rgba(243,195,91,0)');
    x.fillStyle=g;x.beginPath();x.arc(u,v,16,0,7);x.fill();
    x.fillStyle='#f3c35b';x.beginPath();for(let i=0;i<10;i++){const a=-Math.PI/2+i*Math.PI/5,rr=i%2?3.2:7.5;x.lineTo(u+rr*Math.cos(a),v+rr*Math.sin(a))}x.closePath();x.fill();
    x.font='600 12px "Noto Sans TC",sans-serif';x.textAlign='left';x.fillStyle='#f3c35b';x.fillText(co.n||opt.code,u+10,v-8);
    G._coBox=[u-11,v-23,u+14+x.measureText(co.n||opt.code).width,v+11]}else G._coBox=null;
  // 群組成員名字
  x.font='11.5px "Noto Sans TC",sans-serif';x.textAlign='left';
  const placed=[];
  for(const h of G._hit){if(!inG.has(h.r.n))continue;let ty=h.v+4;for(const p of placed)if(Math.abs(p[0]-h.u)<70&&Math.abs(p[1]-ty)<13)ty=p[1]+13;placed.push([h.u,ty]);
    x.fillStyle=GROUP_COLORS[inG.get(h.r.n)%4];x.fillText(h.r.n,h.u+h.s+4,ty)}
  // 勾選的分點：金色圈＋名字（不在這段前15也畫）
  if(picks.length){const all=[...(opt.buy||[]),...(opt.sell||[])],lbl=[];
    for(const n of picks){const b=G.br[n];const[u,v]=px(b);if(u<-20||u>W+20||v<-20||v>H+20)continue;
      const r=all.find(t=>t.n===n),s=r?rad(r.net):4;
      if(!r){x.beginPath();x.arc(u,v,s,0,7);x.fillStyle='rgba(197,204,214,.5)';x.fill();G._hit.push({u,v,s:6,r:{n,net:0}})}
      x.beginPath();x.arc(u,v,s+5,0,7);x.lineWidth=2;x.strokeStyle='#f3c35b';x.stroke();
      x.font='600 12px "Noto Sans TC",sans-serif';x.textAlign='left';
      // 名字不要蓋到公司的星星和名稱（使用者 12/19）：右、左、下、上，挑第一個不重疊的位置
      const tw=x.measureText(n).width,cb=G._coBox,hit=(l,t,r_,b_)=>(cb&&l<cb[2]&&r_>cb[0]&&t<cb[3]&&b_>cb[1])||lbl.some(q=>l<q[2]&&r_>q[0]&&t<q[3]&&b_>q[1]);
      const cand=[[u+s+8,v-4],[u-s-8-tw,v-4],[u-tw/2,v+s+20],[u-tw/2,v-s-9],[u+s+8,v+s+14],[u-s-8-tw,v+s+14],[u+s+8,v-s-6],[u-s-8-tw,v-s-6]];
      let [tx,ty]=cand.find(([cx,cy])=>cx-3>=2&&cx+tw+3<=W-2&&cy-12>=2&&cy+4<=H-14&&!hit(cx-3,cy-12,cx+tw+3,cy+4))||cand[0];
      lbl.push([tx-3,ty-12,tx+tw+3,ty+4]);
      x.fillStyle='rgba(13,16,20,.75)';x.fillRect(tx-3,ty-12,tw+6,16);x.fillStyle='#f3c35b';x.fillText(n,tx,ty)}}
  // 比例尺
  const sk=[1,2,5,10,20,50,100].find(v=>v*kmPx>50)||100;x.strokeStyle='#5d6672';x.lineWidth=1;x.beginPath();x.moveTo(10,H-12);x.lineTo(10+sk*kmPx,H-12);x.stroke();
  x.fillStyle='#5d6672';x.font='10.5px sans-serif';x.fillText(sk+' km',14+sk*kmPx,H-8);
  if(!co){x.fillStyle='#8a93a0';x.font='12px sans-serif';x.fillText('這家公司還沒有座標',10,18)}
};
G.hitTest=function(cv,e){const r=cv.getBoundingClientRect(),u=e.clientX-r.left,v=e.clientY-r.top;
  let best=null,bd=1e9;for(const h of (G._hit||[])){const d=Math.hypot(h.u-u,h.v-v);if(d<=h.s+3&&d<bd){bd=d;best=h}}return best};

/* 群組累計買超（金色面積）對股價（灰線） */
G.drawCurve=function(cv,cum,px,labels,color){
  const dpr=window.devicePixelRatio||1,W=cv.clientWidth,H=cv.clientHeight;cv.width=W*dpr;cv.height=H*dpr;
  const x=cv.getContext('2d');x.setTransform(dpr,0,0,dpr,0,0);x.clearRect(0,0,W,H);
  const n=Math.max(cum.length,px.length);if(n<2)return;
  const pl=4,pr=40,pt=8,pb=labels?16:6,w=W-pl-pr,h=H-pt-pb;const X=i=>pl+i/(n-1)*w;
  const c0=Math.min(0,...cum),c1=Math.max(1,...cum),Y=v=>pt+(1-(v-c0)/(c1-c0))*h;
  const col=color||'#f3c35b';
  const g=x.createLinearGradient(0,pt,0,pt+h);g.addColorStop(0,col+'55');g.addColorStop(1,col+'05');
  x.beginPath();x.moveTo(X(0),Y(0));cum.forEach((v,i)=>x.lineTo(X(i),Y(v)));x.lineTo(X(cum.length-1),Y(0));x.closePath();x.fillStyle=g;x.fill();
  x.beginPath();cum.forEach((v,i)=>i?x.lineTo(X(i),Y(v)):x.moveTo(X(i),Y(v)));x.strokeStyle=col;x.lineWidth=1.6;x.stroke();
  const p0=Math.min(...px),p1=Math.max(...px),PY=v=>pt+(1-(v-p0)/((p1-p0)||1))*h;
  x.beginPath();px.forEach((v,i)=>i?x.lineTo(X(i),PY(v)):x.moveTo(X(i),PY(v)));x.strokeStyle='#c5ccd6';x.lineWidth=1.2;x.stroke();
  x.font='10.5px sans-serif';x.fillStyle='#8a93a0';x.textAlign='left';
  x.fillText(String(+p1.toFixed(2)),W-pr+4,pt+8);x.fillText(String(+p0.toFixed(2)),W-pr+4,pt+h);
  {let ly=Y(cum.at(-1))+4;if(Math.abs(ly-(pt+8))<12)ly=pt+21;if(Math.abs(ly-(pt+h))<12)ly=pt+h-13;x.fillStyle=col;x.fillText((cum.at(-1)>0?'+':'')+cum.at(-1).toLocaleString(),W-pr+4,ly)}
  if(labels){x.fillStyle='#5d6672';x.textAlign='left';x.fillText(labels[0],pl,H-3);x.textAlign='right';x.fillText(labels[1],W-pr,H-3)}
};
window.GeoBr=G;
})();
