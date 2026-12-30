/* v3 預覽（大人蹤已實現／未實現）：在 v2 上多算 avgSellAdj、unreal、openPct；其他不變。
   內部人資料共用模組：內部人頁、籌碼K 都用這一支。（v2 預覽：評分加入整趟實現報酬、賣點；報酬一律用還原價）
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
/* 還原：doc.fp / doc.fs 只存變動點 {年月: 因子}，從那個月起都用它；沒有就是 1 */
function stepF(map,ym){let f=1,k0='';if(map)for(const k in map)if(k<=ym&&k>k0){k0=k;f=map[k]}return f}
function adjDoc(doc){
  if(doc._ca)return doc;
  const ca={},fs={};for(const ym in doc.cl){ca[ym]=doc.cl[ym]*stepF(doc.fp,ym);fs[ym]=stepF(doc.fs,ym)}
  doc._ca=ca;doc._fs=fs;doc._last=Object.keys(doc.cl).sort().pop();return doc;
}
function rating(s){
  if(s.buyLots<=0)return s.sellLots>0?{t:'只賣不買',c:'s'}:{t:'—',c:'n'};
  if(s.buyLots<10)return {t:'樣本太小',c:'n'};
  const v=s.score;
  return v>=75?{t:'值得跟',c:'a'}:v>=60?{t:'不錯',c:'b'}:v>=45?{t:'普通',c:'c'}:{t:'偏弱',c:'d'};
}
/* 一位內部人在這段期間的戰績（只算自有股數「集中」的淨買賣；疑非市場買進不算） */
function statOld(p,cl,mset){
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
/* 一位內部人在這段期間的戰績（只算自有股數「集中」的淨買賣；疑非市場買進不算）
   v2：報酬都用還原價（除權息、減資、變更面額）；評分 100 分＋周轉加分（最多 100）：
     整趟報酬 50：買進成本 vs（已賣出的實際賣價＋還沒賣的最新價），先買先賣配對；−30% 以下 0、打平 15 分、+100% 以上滿分。只買不賣照帳面算，不打折。
     買後短期 15：買後 6 月報酬 7.5＋一年內最大跌幅 7.5（短期回檔扣得輕）。
     低檔買 15、張數 12、買進月數 8（同舊版）。
     周轉加分 20：有「先買後賣」而且賣出有賺才加；賣後 6 月下跌越多越好 12、賣在前 25 個月的高檔 8，再乘上賣掉的比例。 */
function stat(p,doc,mset){
  const cl=doc.cl,ca=doc._ca,fsm=doc._fs,last=doc._last;
  const by={};
  for(const e of p.e){
    if(!mset.has(e[0]))continue;
    const m=by[e[0]]||(by[e[0]]={ym:e[0],net:0,oth:0,pri:0,tru:0,pset:0,unp:0,excl:0,acc:new Set()});
    if(e[9])m.excl+=e[3];else m.net+=e[3];
    m.oth+=e[4];m.pri+=e[5];m.tru+=e[6];m.pset+=e[7];m.unp+=e[8];m.acc.add(e[1]);
  }
  const mon=Object.values(by).sort((a,b)=>a.ym<b.ym?-1:1);
  let buyLots=0,sellLots=0,costW=0,costN=0,sellW=0,sellN=0,lowW=0,lowN=0,buyMonths=0,hitN=0,hitY=0,dd=null,costA=0,sellA=0;
  const R={1:[0,0],3:[0,0],6:[0,0],12:[0,0]},S6=[0,0];
  const Q=[];let tCost=0,tProc=0,bSh=0,mSh=0,mCost=0,mLots=0;const M6=[0,0],HI=[0,0];
  for(const m of mon){
    const c=ca[m.ym],raw=cl[m.ym],f=fsm[m.ym]||1;
    if(m.net>0){
      buyLots+=m.net;buyMonths++;
      if(c){
        costW+=m.net*raw;costN+=m.net;costA+=m.net*c;
        for(const k of [1,3,6,12]){const c2=ca[ymAdd(m.ym,k)];if(c2){R[k][0]+=m.net*(c2/c-1)*100;R[k][1]+=m.net}}
        const c6=ca[ymAdd(m.ym,6)];if(c6){hitN++;if(c6>c)hitY++}
        let lo=null;for(let k=1;k<=12;k++){const x=ca[ymAdd(m.ym,k)];if(x&&(lo===null||x<lo))lo=x}
        if(lo!==null){const d=Math.min(0,(lo/c-1)*100);if(dd===null||d<dd)dd=d}
        const prev=[];for(let k=1;k<=25;k++){const x=ca[ymAdd(m.ym,-k)];if(x)prev.push(x)}
        if(prev.length>=6){prev.sort((a,b)=>a-b);const q=prev[Math.floor((prev.length-1)*.25)];lowN+=m.net;if(c<=q)lowW+=m.net}
        const sh=m.net*f;Q.push([sh,c]);tCost+=sh*c;bSh+=sh;
      }
    }else if(m.net<0){
      sellLots+=-m.net;
      if(c){
        sellW+=-m.net*raw;sellN+=-m.net;sellA+=-m.net*c;const c6=ca[ymAdd(m.ym,6)];if(c6){S6[0]+=-m.net*(c6/c-1)*100;S6[1]+=-m.net}
        let left=-m.net*f,got=0,gc=0;
        while(left>1e-9&&Q.length){const a=Math.min(left,Q[0][0]);got+=a;gc+=a*Q[0][1];Q[0][0]-=a;left-=a;if(Q[0][0]<=1e-9)Q.shift()}
        if(got>0){
          mSh+=got;mCost+=gc;tProc+=got*c;mLots+=got/f;
          let c6b=null;for(const k of [6,5,4,3]){const y=ymAdd(m.ym,k);if(y<=last&&ca[y]){c6b=ca[y];break}}
          if(c6b){M6[0]+=got*(c6b/c-1)*100;M6[1]+=got}
          const prev=[];for(let k=1;k<=25;k++){const x=ca[ymAdd(m.ym,-k)];if(x)prev.push(x)}
          if(prev.length>=6){prev.sort((a,b)=>a-b);const q=prev[Math.floor((prev.length-1)*.75)];HI[1]+=got;if(c>=q)HI[0]+=got}
        }
      }
    }
  }
  const ret={};for(const k of [1,3,6,12])ret[k]=R[k][1]?R[k][0]/R[k][1]:null;
  const openSh=Q.reduce((t,x)=>t+x[0],0),lastP=ca[last],openCost=Q.reduce((t,x)=>t+x[0]*x[1],0);
  const unreal=openSh>1e-6&&lastP?(lastP/(openCost/openSh)-1)*100:null;   // 還沒賣掉的部分（先買先賣配對後剩下的）用還原成本對最新價
  const trip=tCost>0&&lastP?(tProc+openSh*lastP-tCost)/tCost*100:null;
  const real=mCost>0?(tProc-mCost)/mCost*100:null;
  const s={name:p.n,roles:p.r,company:!!p.co,months:mon,buyLots,sellLots,net:buyLots-sellLots,buyMonths,
    avgCost:costN?costW/costN:null,avgSell:sellN?sellW/sellN:null,ret,hit6:hitN?hitY/hitN*100:null,dd,
    low:lowN?lowW/lowN*100:null,sell6:S6[1]?S6[0]/S6[1]:null,score:null,
    avgCostAdj:costN?costA/costN:null,avgSellAdj:sellN?sellA/sellN:null,unreal,openPct:bSh?Math.max(0,Math.min(100,openSh/bSh*100)):0,trip,real,realCost:mSh?mCost/mSh:null,realSell:mSh?tProc/mSh:null,realLots:mLots,_op:[openSh,openCost,tCost,tProc],preLots:Math.max(0,Math.round(sellLots-mLots)),soldPct:bSh?Math.min(100,mSh/bSh*100):0,sellAfter:M6[1]?M6[0]/M6[1]:null,sellHigh:HI[1]?HI[0]/HI[1]*100:null,
    accounts:[...new Set(p.e.filter(e=>mset.has(e[0])).map(e=>e[1]))]};
  if(buyLots>=10){
    const tripPt=trip===null?25:trip<0?clamp(15*(1+trip/30),0,15):15+35*Math.min(trip,100)/100;
    const r6=ret[6]??ret[3]??ret[1];
    const shortPt=(r6===null?3.75:clamp(3.75+r6*3.75/20,0,7.5))+(dd===null?3.75:clamp(7.5+dd*7.5/30,0,7.5));
    const lowPt=(s.low??0)/100*15;
    const sizePt=buyLots>=200?12:buyLots>=50?9:buyLots>=20?6:3;
    const perPt=buyMonths>=4?8:buyMonths===3?6:buyMonths===2?4:2;
    let turnPt=0;
    if(mSh>0&&real!==null&&real>0){
      const a=s.sellAfter===null?.5:clamp((10-s.sellAfter)/30,0,1),b=(s.sellHigh??0)/100;
      turnPt=Math.min(1,mSh/bSh)*(12*a+8*b);
    }
    s.score=Math.round(Math.min(100,tripPt+shortPt+lowPt+sizePt+perPt+turnPt));
    s.parts={tripPt,shortPt,lowPt,sizePt,perPt,turnPt};
  }
  const o=statOld(p,cl,mset);s.oldScore=o.score;
  s.rating=rating(s);
  return s;
}
function people(doc,ms){
  const mset=new Set(ms);
  adjDoc(doc);
  return doc.p.map(p=>stat(p,doc,mset)).filter(s=>s.months.length)
    .sort((a,b)=>(b.score??-1)-(a.score??-1)||b.buyLots-a.buyLots||b.sellLots-a.sellLots);
}
// 12/30：盤中用現價重算未實現、整趟（評分還是照收盤算，不跟著盤中跳）；px 是今天的現價（還原基準＝最新價，所以直接比）
function live(s,px){if(!s||!s._op||!(px>0))return s;const [oSh,oC,tC,tP]=s._op;
  s.unreal=oSh>1e-6?(px/(oC/oSh)-1)*100:s.unreal;s.trip=tC>0?(tP+oSh*px-tC)/tC*100:s.trip;return s}
window.Insider={load,index,months,people,ymAdd,ymText,adjDoc,live,v:4};
})();
