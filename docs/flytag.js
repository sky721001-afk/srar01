/* 「飆」標籤（預覽）：飆股手分點最近布局、而且還抱著的股票，在股名旁加一個小小的「飆」。
   資料：data/hiwin/fly_tags.json（fly.py 每晚算好）。
   門檻（可調，存在這台裝置 localStorage fly_tag_cfg）：
     n＝只算大噴率信心下限前幾名的飆股手（預設 10）
     d＝布局在最近幾個交易日內（預設 10）
     v＝布局金額至少幾萬（預設 3000）
   還抱著＝還沒賣到庫存剩一半以下；賣掉就不亮。大買後 3 個交易日內不亮（排除隔日衝）。週期跟著飆股手切換選的（localStorage fly_h，沒選過＝1月）。
   放在 hiwin.js 後面載入就好：會接在「高」標籤後面一起畫，不用改各頁程式。
     FlyTag.load() / FlyTag.html('3617') / FlyTag.list() / FlyTag.cfg() / FlyTag.setCfg({n,d,v}) */
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/'+(location.search.includes('pre')?'hiwin_pre/':'hiwin/')+'fly_tags.json';
  const DEF={n:10,d:10,v:3000};
  const OUT=3;   // 排除隔日衝：第一次大買後撐過 3 個交易日、庫存還沒掉到一半才亮（12-22 回測：1月漲30% 14.4→15.1、3月 32.6→34.3）
  let T=null,P=null;
  const st=document.createElement('style');
  st.textContent=`.flt{text-decoration:none;display:inline-block;margin-left:6px;padding:0 4px;border:1px solid rgba(255,106,61,.5);border-radius:4px;color:#ff7a4d;font-size:11px;line-height:15px;font-weight:800;font-style:normal;vertical-align:1px;cursor:help;white-space:nowrap}
.flt:hover{border-color:#ff7a4d;box-shadow:0 0 6px -1px rgba(255,106,61,.45)}`;
  document.head.appendChild(st);
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  function cfg(){let c={};try{c=JSON.parse(localStorage.getItem('fly_tag_cfg'))||{}}catch(e){}return {n:+c.n||DEF.n,d:+c.d||DEF.d,v:c.v===0||c.v?+c.v:DEF.v}}
  function setCfg(c){try{localStorage.setItem('fly_tag_cfg',JSON.stringify(Object.assign(cfg(),c)))}catch(e){}}
  function h(){const v=localStorage.getItem('fly_h');return T&&T.top[v]?v:'20'}
  function list(){
    if(!T)return [];const c=cfg(),rk={};
    for(const [b,r,lo,w,n] of T.top[h()]||[])if(r<=c.n)rk[b]=[r,lo,w,n];
    return T.ev.filter(e=>rk[e[3]]&&e[6]>=OUT&&e[6]<c.d&&e[7]===1&&e[5]>=c.v).map(e=>e.concat([rk[e[3]]]));
  }
  let cache=null,ck='';
  function byCode(){const k=JSON.stringify([cfg(),h(),T&&T.updated]);if(k!==ck){ck=k;cache={};for(const e of list())(cache[e[1]]=cache[e[1]]||[]).push(e)}return cache}
  function html(code){
    if(!T||!code)return '';const a=byCode()[String(code)];if(!a)return '';
    const L=(T.HN||{})[h()]||h()+'日';
    const tip=`飆股手最近布局、還抱著（${L}大噴率排名）\n`+a.slice(0,5).map(e=>`${e[0].slice(5)} ${e[3]}（第 ${e[9][0]} 名，漲30% 比例 ${e[9][2]}）布局 ${e[4].toLocaleString()} 張，約 ${e[5].toLocaleString()} 萬`).join('\n')+(a.length>5?`\n…共 ${a.length} 筆`:'')+'\n點開飆股手排行';
    return window.Badge?Badge('f',tip,'zl.html#fly'):`<a class="flt" href="zl.html#fly" target="_blank" rel="noopener" title="${esc(tip)}" onclick="event.stopPropagation()">飆</a>`;
  }
  function load(){if(!P)P=fetch(URL+'?t='+Math.floor(Date.now()/6e5),{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(d=>{T=d;return d}).catch(()=>null);return P}
  function brHtml(b,code){   // 潛龍鏡前15大：讓這檔上「最近 20 天飆股手布局」榜的飆股手分點，名稱後面標火箭（和布局表同一份名單、同週期）
    if(!T||!T.lay||!b||!code)return '';const a=(T.lay[h()]||{})[String(code)];if(!a||!a.includes(b))return '';
    const L=(T.HN||{})[h()]||h()+'日';
    return window.Badge?Badge('f',`飆股手（${L}）：最近 20 天在這檔布局、還抱著\n點開飆股手布局榜`,'zl.html#fly',1):'';
  }
  window.FlyTag={load,html,brHtml,list,cfg,setCfg,data:()=>T};
  // 接在「高」標籤後面：各頁原本畫「高」的地方會一起畫「飆」，重畫時機也跟著「高」
  if(window.HiWin){const H=window.HiWin,oh=H.html,ol=H.load;
    H.html=c=>oh(c)+html(c);
    H.load=()=>Promise.all([ol(),load()]).then(r=>r[0]);}
})();
