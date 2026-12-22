/* 內部人資料共用模組：內部人頁、籌碼K 都用這一支。
   資料：data/insider_web/<代號>.json（每天雲端算好，網頁只讀檔）
   Insider.load(code)          → Promise<doc|null>
   Insider.months(doc, n)      → 最近 n 個月的年月清單（舊→新）
   Insider.people(doc, months) → 每位內部人的戰績（已依評分排序）
   年月是民國 YYYMM 字串（例 11511）；股數單位都是「張」；報酬率是百分比的數字（6.1 代表 6.1%）。 */
(function(){
const BASE='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/insider_web/';
const cache=new Map();
function ymAdd(ym,k){const y=+ym.slice(0,-2),m=+ym.slice(-2),t=y*12+m-1+k;return String(Math.floor(t/12))+String(t%12+1).padStart(2,'0')}
function ymText(ym){return (+ym.slice(0,-2)+1911)+'/'+ym.slice(-2)}
function load(code){
  const k=String(code).trim();
  if(!cache.has(k))cache.set(k,fetch(BASE+encodeURIComponent(k)+'.json?t='+Math.floor(Date.now()/600000),{cache:'no-cache'})
    .then(r=>r.ok?r.json():null).catch(()=>null));
  return cache.get(k);
}
function index(){
  if(!cache.has('#'))cache.set('#',fetch(BASE+'index.json?t='+Math.floor(Date.now()/600000),{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null));
  return cache.get('#');
}
function months(doc,n){const out=[];for(let i=n-1;i>=0;i--)out.push(ymAdd(doc.to,-i));return out}
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
function rating(s){
  if(s.buyLots<=0)return s.sellLots>0?{t:'只賣不買',c:'s'}:{t:'—',c:'n'};
  if(s.buyLots<10)return {t:'樣本太小',c:'n'};
  const v=s.score;
  return v>=75?{t:'值得跟',c:'a'}:v>=60?{t:'不錯',c:'b'}:v>=45?{t:'普通',c:'c'}:{t:'偏弱',c:'d'};
}
/* 一位內部人在這段期間的戰績（只算自有股數「集中」的淨買賣；疑非市場買進不算） */
function stat(p,cl,mset){
  const by={};
  for(const e of p.e){
    if(!mset.has(e[0]))continue;
    const m=by[e[0]]||(by[e[0]]={ym:e[0],net:0,oth:0,pri:0,tru:0,pset:0,unp:0,excl:0,acc:new Set()});
    if(e[9])m.excl+=e[3];else m.net+=e[3];
    m.oth+=e[4];m.pri+=e[5];m.tru+=e[6];m.pset+=e[7];m.unp+=e[8];m.acc.add(e[1]);
  }
  const mon=Object.values(by).sort((a,b)=>a.ym<b.ym?-1:1);
  let buyLots=0,sellLots=0,costW=0,costN=0,sellW=0,sellN=0,lowW=0,lowN=0,buyMonths=0,hitN=0,hitY=0,dd=null;
  const R={1:[0,0],3:[0,0],6:[0,0],12:[0,0]},S6=[0,0];
  for(const m of mon){
    const c=cl[m.ym];
    if(m.net>0){
      buyLots+=m.net;buyMonths++;
      if(c){
        costW+=m.net*c;costN+=m.net;
        for(const k of [1,3,6,12]){const c2=cl[ymAdd(m.ym,k)];if(c2){R[k][0]+=m.net*(c2/c-1)*100;R[k][1]+=m.net}}
        const c6=cl[ymAdd(m.ym,6)];if(c6){hitN++;if(c6>c)hitY++}
        let lo=null;for(let k=1;k<=12;k++){const x=cl[ymAdd(m.ym,k)];if(x&&(lo===null||x<lo))lo=x}
        if(lo!==null){const d=Math.min(0,(lo/c-1)*100);if(dd===null||d<dd)dd=d}
        const prev=[];for(let k=1;k<=25;k++){const x=cl[ymAdd(m.ym,-k)];if(x)prev.push(x)}
        if(prev.length>=6){prev.sort((a,b)=>a-b);const q=prev[Math.floor((prev.length-1)*.25)];lowN+=m.net;if(c<=q)lowW+=m.net}
      }
    }else if(m.net<0){
      sellLots+=-m.net;
      if(c){sellW+=-m.net*c;sellN+=-m.net;const c6=cl[ymAdd(m.ym,6)];if(c6){S6[0]+=-m.net*(c6/c-1)*100;S6[1]+=-m.net}}
    }
  }
  const ret={};for(const k of [1,3,6,12])ret[k]=R[k][1]?R[k][0]/R[k][1]:null;
  const s={name:p.n,roles:p.r,company:!!p.co,months:mon,buyLots,sellLots,net:buyLots-sellLots,buyMonths,
    avgCost:costN?costW/costN:null,avgSell:sellN?sellW/sellN:null,ret,hit6:hitN?hitY/hitN*100:null,dd,
    low:lowN?lowW/lowN*100:null,sell6:S6[1]?S6[0]/S6[1]:null,score:null,
    accounts:[...new Set(p.e.filter(e=>mset.has(e[0])).map(e=>e[1]))]};
  if(buyLots>=10){
    const basis=ret[6]??ret[3]??ret[1];
    const buyPt=basis===null?20:clamp(20+basis,0,40);
    const ddPt=dd===null?10:clamp(20+dd*20/30,0,20);
    const lowPt=(s.low??0)/100*20;
    const sizePt=buyLots>=200?12:buyLots>=50?9:buyLots>=20?6:3;
    const perPt=buyMonths>=4?8:buyMonths===3?6:buyMonths===2?4:2;
    s.score=Math.round(buyPt+ddPt+lowPt+sizePt+perPt);
    s.parts={buyPt,ddPt,lowPt,sizePt,perPt};
  }
  s.rating=rating(s);
  return s;
}
function people(doc,ms){
  const mset=new Set(ms);
  return doc.p.map(p=>stat(p,doc.cl,mset)).filter(s=>s.months.length)
    .sort((a,b)=>(b.score??-1)-(a.score??-1)||b.buyLots-a.buyLots||b.sellLots-a.sellLots);
}
window.Insider={load,index,months,people,ymAdd,ymText};
})();
