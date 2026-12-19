/* CB 標籤：全部網頁共用（主力排行、CB專區、創新高、籌碼K）。
   資料：data/cb_web.json（cb_web.py 每天收盤後產生，和 CB專區同一份）。
   想法（使用者的可轉債筆記）：CB 上市滿一年後、到期前一年，平均有異常報酬；
   上市 3～6 個月內沒動通常就不會動；賣回日（常常就是到期前一年）後還沒轉換、股價離轉換價不遠，公司可能有做多表態。
   所以標籤分三個階段 + 一個加強：
     新 N月   發行未滿一年（N = 已發行幾個月）            外框青色，淡
     滿1年    發行滿一年、離到期還超過一年（第一個窗口）   實心青色
     剩N月    到期剩不到一年（第二個窗口，常常也是賣回日後） 實心紫色；N = 離到期幾個月，不到一個月寫剩N天
     （12/18 試過只用外框，使用者覺得原本的好看，改回實心；框改成真的 border，價內外那段不再有缺口）
     近轉換   股價離轉換價不遠：價內外 −20%～+15%（12/17 起標籤上不顯示，只在滑鼠提示裡）
     價內/價外 最後一段：股價比轉換價高 = 價內 x%（紅字），低 = 價外 x%（綠字）；用標籤描述的那一檔 CB
   一檔股票有好幾檔 CB 時，取階段最「熟」的那檔（剩1年 > 滿1年 > 新）；近轉換看任何一檔。
   用法：
     <script src="cbtag.js"></script>
     CBTag.load().then(()=>重畫);   // 讀一次就好
     CBTag.html('2548')              // 股名旁標籤的 HTML，沒有 CB 就是 ''
     CBTag.one(row,date)             // CB專區：一列一檔 CB，用 cb_web.json 那一列自己的資料
     CBTag.get('2548')               // {stage:'y1'|'left1'|'new', months, near, list:[...原始欄位]}
     CBTag.price('2548',px)          // 盤中用即時股價重算價內外（px = null 還原）
     CBTag.mini('2548')              // 精簡版：只有一個小「CB」，紅 = 價內、綠 = 價外，階段和 % 滑過看（12/17 創新高試做）
*/
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/cb_web.json';
  const NEAR_LO=-20,NEAR_HI=15;
  let M=null,P=null,REF='';
  // 12/18 使用者：改回原本的實心色塊（青色滿1年、紫色剩1年、新上市外框），但框要完整不能有缺口
  // 缺口原因：舊版外框用 inset 陰影，價內外那段的深色底蓋掉了陰影；現在改成真的 border，底色只填在框裡面
  const css=`
.cbt{display:inline-flex;align-items:stretch;margin-left:6px;vertical-align:1px;border:1px solid transparent;border-radius:4px;font-size:10.5px;line-height:13px;font-weight:700;white-space:nowrap;letter-spacing:.02em;overflow:hidden;font-variant-numeric:tabular-nums}
.cbt>i{font-style:normal;padding:0 4px}
.cbt>i.k{font-weight:800}
.cbt>i.s{font-weight:600}
.cbt>i.n{color:#fff;background:linear-gradient(180deg,#ff6a5f,#d8322a);font-weight:700}
.cbt.new{border-color:rgba(79,195,217,.45);color:#7fcfdf}
.cbt.new>i.s{color:#8a93a0;font-weight:500}
.cbt.y1{background:linear-gradient(180deg,#86e0ee,#3fb3c9);border-color:#3fb3c9;color:#06191d}
.cbt.y1>i.k{background:rgba(6,25,29,.16)}
.cbt.left1{background:linear-gradient(180deg,#c9a6ff,#8b63e6);border-color:#8b63e6;color:#150a2b}
.cbt.left1>i.k{background:rgba(21,10,43,.16)}
.cbt.near{box-shadow:0 0 9px rgba(240,68,58,.45)}
.cbt>i.m{background:#161b22;font-weight:700;padding:0 5px}
.cbt.new>i.m{background:transparent;padding:0 5px 0 2px}
.cbt>i.m.in{color:#ff6a5f}
.cbt>i.m.out{color:#3ecf8e}
.cbt>i.m.eq{color:#c5ccd6}
.cbm{display:inline-block;margin-left:6px;vertical-align:1px;padding:0 4px;border-radius:4px;font-size:10px;line-height:14px;font-weight:800;letter-spacing:.03em;cursor:help}
.cbm.in{color:#ff6a5f;background:rgba(255,90,95,.14);box-shadow:inset 0 0 0 1px rgba(255,90,95,.5)}
.cbm.out{color:#3ecf8e;background:rgba(62,207,142,.12);box-shadow:inset 0 0 0 1px rgba(62,207,142,.45)}
.cbm.eq{color:#c5ccd6;background:rgba(197,204,214,.1);box-shadow:inset 0 0 0 1px rgba(197,204,214,.35)}`;
  const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const RANK={left1:3,y1:2,new:1};
  function stageOf(b){return b.left1?'left1':b.y1?'y1':'new';}
  // 12/18 使用者：剩1年改成標「剩N月」，才知道哪時候到期（N = 離到期還有幾個整月；不到一個月顯示剩N天）
  function leftText(d){
    if(d==null||isNaN(d))return '剩1年';
    return d<30?`剩${Math.max(0,d)}天`:`剩${Math.floor(d/30.44)}月`;
  }
  function stageText(g){
    return g.stage==='left1'?leftText(g.list&&g.list[0]?g.list[0].days:null):g.stage==='y1'?'滿1年':`新${g.months!=null?g.months+'月':''}`;
  }
  function months(issue,ref){
    const a=new Date(issue.replace(/\//g,'-')),t=new Date((ref||'').replace(/\//g,'-'));
    if(isNaN(a)||isNaN(t))return null;
    return Math.max(0,(t.getFullYear()-a.getFullYear())*12+(t.getMonth()-a.getMonth())-(t.getDate()<a.getDate()?1:0));
  }
  function build(J){
    REF=J.date||'';const m={};
    // 12/19 使用者：準備下市的 CB（有強制贖回日）任何策略都不要標；只排除那一檔，同公司其他 CB 照常
    (J.rows||[]).forEach(b=>{if(b.call)return;(m[b.code]=m[b.code]||[]).push(b);});
    const out={};
    for(const c in m){
      const L=m[c].slice().sort((x,y)=>RANK[stageOf(y)]-RANK[stageOf(x)]||(x.days??9e9)-(y.days??9e9));
      const top=L[0],stage=stageOf(top);
      const near=L.some(b=>b.pin!=null&&b.pin>=NEAR_LO&&b.pin<=NEAR_HI);
      out[c]={stage,months:stage==='new'?months(top.issue,REF):null,near,pin:top.pin,list:L};
    }
    return out;
  }
  function load(){
    if(P)return P;
    P=fetch(URL+'?t='+Math.floor(Date.now()/60000)).then(r=>r.ok?r.json():{rows:[]}).then(J=>{M=build(J);return M;}).catch(()=>{M={};return M;});
    return P;
  }
  function get(c){return M&&c?M[String(c).toUpperCase()]||null:null;}
  function line(b){
    const s=stageOf(b),mo=months(b.issue,REF);
    const st=s==='left1'?`到期前一年（剩 ${b.days} 天）`:s==='y1'?'發行滿一年':`新上市（${mo??'?'} 個月）`;
    const pin=b.pin==null?'':`，價內外 ${b.pin>0?'+':''}${b.pin.toFixed(1)}%`;
    return `${b.name}：${st}${pin}\n  發行 ${b.issue}　賣回 ${b.put||'-'}　到期 ${b.mature}　轉換價 ${b.conv}`;
  }
  function title(g){
    const head=g.stage==='left1'?'CB 到期前一年（第二個窗口）':g.stage==='y1'?'CB 發行滿一年（第一個窗口）':'CB 新上市，還沒滿一年';
    return head+(g.near?'\n股價離轉換價不遠（價內外 −20%～+15%）':'')+'\n\n'+g.list.map(line).join('\n')+`\n\n資料：CB專區，${REF}`;
  }
  // 單一檔 CB 的標籤（CB專區一列就是一檔 CB，用這檔自己的階段和價內外）
  function one(b,ref){
    if(!b)return '';
    if(ref&&!M)REF=ref;
    const stage=stageOf(b),g={stage,months:stage==='new'?months(b.issue,REF):null,near:b.pin!=null&&b.pin>=NEAR_LO&&b.pin<=NEAR_HI,pin:b.pin,list:[b]};
    return render(g);
  }
  // 價內外一段：用標籤描述的那一檔 CB 的價內外（股價 ÷ 轉換價 − 1）
  function money(p){
    if(p==null||isNaN(p))return '';
    const a=Math.abs(p),v=a>=10?Math.round(a):a.toFixed(1);
    if(v==0)return '<i class="m eq">價平</i>';
    return p>0?`<i class="m in">價內${v}%</i>`:`<i class="m out">價外${v}%</i>`;
  }
  function html(c){return render(get(c));}
  // 精簡版標籤：一個小 CB，顏色看價內外；階段、近轉換、% 都放滑鼠提示
  function mini(c){
    const g=get(c);if(!g)return '';
    const p=g.pin,cls=p==null||Math.abs(p)<0.05?'eq':p>0?'in':'out';
    const s=stageText(g);
    const pm=p==null?'':Math.abs(p)<0.05?'　價平':`　${p>0?'價內':'價外'} ${Math.abs(p).toFixed(1)}%`;
    return `<span class="cbm ${cls}" title="${esc('CB '+s+(g.near?'　近轉換':'')+pm+'\n\n'+title(g))}">CB</span>`;
  }
  function render(g){
    if(!g)return '';
    const s=stageText(g);
    // 12/17 使用者：「近轉換」那段太長拿掉（價內外 % 已經看得出離轉換價多近）；舊版 cbtag_near.js
    return `<span class="cbt ${g.stage}" title="${esc(title(g))}"><i class="k">CB</i><i class="s">${s}</i>${money(g.pin)}</span>`;
  }
  // 盤中：用即時股價重算價內外和近轉換（px = null 還原成收盤時的值）
  function price(c,px){
    const g=get(c);if(!g)return;
    g.list.forEach(b=>{if(!('pin0' in b))b.pin0=b.pin;b.pin=px>0&&b.conv>0?Math.round((px/b.conv-1)*1000)/10:b.pin0;});
    g.pin=g.list[0].pin;g.near=g.list.some(b=>b.pin!=null&&b.pin>=NEAR_LO&&b.pin<=NEAR_HI);
  }
  window.CBTag={load,get,html,mini,one,price,NEAR_LO,NEAR_HI};
})();
