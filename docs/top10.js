/* 前十大股東（年報名冊）：潛龍鏡下半部的表，和大人蹤的「大股東名字搜尋」。
   資料：data/top10/web/NN.json（每檔每年的前十大＋張數增減、新上榜、下榜）、data/top10/holders.json（名字搜尋用，每檔最新一份）。
   都是 top10_web.py 每次重對時算好的。
   用法：
     潛龍鏡：<div id="t10"></div> ＋ Top10.show('8358')
     大人蹤：<div id="t10s"></div> ＋ Top10.searchUI(document.getElementById('t10s'))
*/
(function(){
  const RAW='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/top10/';
  const css=`.t10{margin-top:18px;padding-top:14px;border-top:1px solid var(--line2,#2a2d33)}
.t10h{display:flex;flex-wrap:wrap;align-items:baseline;gap:10px}.t10h b{font-size:15px;letter-spacing:.06em;color:var(--amb,#ffb020)}.t10h small{color:var(--mute,#7d828c);font-size:12px}
.t10y{margin-left:auto;display:inline-flex;align-items:center;gap:2px}
.t10y button{background:transparent;border:1px solid var(--line2,#2a2d33);color:var(--mute,#7d828c);border-radius:6px;min-width:28px;height:26px;font:inherit;font-size:13px;cursor:pointer}
.t10y button:hover:not(:disabled){color:var(--ink,#ecebe6)}.t10y button:disabled{opacity:.3;cursor:default}
.t10y span{font-family:var(--mono,monospace);font-size:14px;color:var(--ink,#ecebe6);padding:0 8px}
.t10r{background:transparent;border:1px solid var(--line2,#2a2d33);color:#9a8f6e;border-radius:6px;height:26px;padding:0 10px;font:inherit;font-size:12px;cursor:pointer}.t10r:hover{color:var(--gold,#f3c35b);border-color:#5a4a22}
.t10t{width:100%;border-collapse:collapse;margin-top:8px;font-size:13px}
.t10t th{color:var(--mute,#7d828c);font-weight:500;text-align:right;padding:6px 6px;border-bottom:1px solid var(--line2,#2a2d33);white-space:nowrap}
.t10t th:first-child{text-align:left}
.t10t td{padding:6px 6px;border-bottom:1px solid var(--line,#1f2126);text-align:right;vertical-align:top;font-family:var(--mono,monospace)}
.t10t td:first-child{text-align:left;font-family:inherit;max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#d6d4cf}
.t10t td i{display:block;font-style:normal;font-size:12px;margin-top:2px}
.t10t .u{color:var(--up,#ff4d3d)}.t10t .d{color:var(--dn,#23c26b)}.t10t .z{color:#5d626b}.t10t .n{color:#d9a441;font-family:inherit}
.t10t tr.sum td{color:var(--mute,#7d828c);border-bottom:0}
.t10t .hb{margin-left:6px;color:#b9a7ff;font-size:12px}
.t10o{font-size:12px;color:#6f747d;margin:8px 0 0;line-height:1.7}
.t10s{margin:14px 0}.t10s .row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.t10s input{background:var(--pan2,#1c2128);border:1px solid var(--line,#262c35);color:var(--ink,#e8ebef);border-radius:8px;padding:8px 12px;font:inherit;font-size:14px;width:240px;outline:none}
.t10s input:focus{border-color:#5a4a22}
.t10s .tip{font-size:12px;color:var(--mute,#8a93a0)}
.t10s .box{position:relative}
.t10s .sg{position:absolute;left:0;top:calc(100% + 4px);z-index:30;min-width:240px;max-width:420px;max-height:340px;overflow:auto;background:#151a20;border:1px solid #2a313b;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.45);padding:4px 0}
.t10s .sg div{padding:6px 12px;font-size:13px;color:#c9ccd1;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.t10s .sg div b{color:var(--gold,#f3c35b);font-weight:500}
.t10s .sg div.on,.t10s .sg div:hover{background:#1f2630;color:var(--ink,#e8ebef)}
.t10s .sg .more{color:#6f747d;font-size:12px;cursor:default}.t10s .sg .more:hover{background:none;color:#6f747d}
.t10s .nm{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.t10s .nm button{background:transparent;border:1px solid var(--line,#262c35);color:var(--mute,#8a93a0);border-radius:999px;padding:3px 10px;font:inherit;font-size:12px;cursor:pointer}
.t10s .nm button.on,.t10s .nm button:hover{color:var(--ink,#e8ebef);border-color:#5a4a22}
.t10s a{color:inherit;text-decoration:none}.t10s a:hover{color:var(--gold,#f3c35b)}
.t10f{margin:22px 0 8px;padding-top:14px;border-top:1px solid var(--line2,#2a2d33)}
.t10f .hd{display:flex;flex-wrap:wrap;align-items:baseline;gap:10px}.t10f .hd b{font-size:15px;letter-spacing:.06em;color:var(--amb,#ffb020)}.t10f .hd small{color:var(--mute,#7d828c);font-size:12px}
.t10f details.g{border-bottom:1px solid var(--line,#1f2126)}
.t10f details.g>summary{list-style:none;cursor:pointer;padding:8px 2px;display:flex;flex-wrap:wrap;gap:8px;align-items:baseline;font-size:14px;color:#d6d4cf}
.t10f details.g>summary::-webkit-details-marker{display:none}
.t10f details.g>summary::before{content:'▸';color:#5d626b;font-size:11px}.t10f details.g[open]>summary::before{content:'▾'}
.t10f .br{color:#d6d4cf}.t10f .who{color:#b9a7ff}.t10f .cnt{color:var(--amb,#ffb020);font-family:var(--mono,monospace);font-size:13px}
.t10f .fl{color:#6f747d;font-size:12px}.t10f .wr{font-family:var(--mono,monospace);font-size:12px;color:#8a8f98}.t10f .wr b{font-weight:500}.t10f .wr .u{color:var(--up,#ff4d3d)}.t10f .wr .d{color:var(--dn,#23c26b)}.t10f .cs{color:#8a8f98;font-size:12px}
.t10f .t10t{margin:0 0 10px}.t10f a{color:inherit;text-decoration:none}.t10f a:hover{color:var(--gold,#f3c35b)}
.t10f .note{margin-top:8px}.t10f .note summary{font-size:12px;color:#6f747d;cursor:pointer}.t10f .note p{font-size:12px;color:#6f747d;line-height:1.7;margin:6px 0 0}`;
  const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const fmt=n=>Number(n).toLocaleString();
  const tm=()=>Math.floor(Date.now()/6e5);
  const G={};   // 前兩碼 → Promise
  function grp(c){const g=String(c).slice(0,2);if(!G[g])G[g]=fetch(RAW+'web/'+g+'.json?t='+tm(),{cache:'no-cache'}).then(r=>r.ok?r.json():{}).catch(()=>({}));return G[g];}
  function chg(v,p){   // 張數增減 or 比率增減
    if(v===null||v===undefined)return '<i class="n">新上榜</i>';
    if(!v)return `<i class="z">0</i>`;
    return `<i class="${v>0?'u':'d'}">${v>0?'+':''}${p?v.toFixed(2):fmt(v)}</i>`;
  }
  function hbOf(code,name,d){   // d＝這份名冊基準日：只在對到的那一年標   // 這檔對到的大股東分點（holder.js 的資料）
    const T=window.HolderBr&&HolderBr.data&&HolderBr.data();const m=T&&T.codes&&T.codes[code];if(!m)return '';
    const out=[];for(const b in m){if(!b.includes('-'))continue;for(const x of m[b]){if((window.HB_STRICT?x.s:(x.conf==='確認'||x.conf==='高'))&&name.startsWith(x.short)&&(!d||!x.to||x.to===d)){out.push(b);break}}}
    return out.length?`<span class="hb" title="同期這個分點買超和他增加的張數接近">≈ ${esc(out.join('、'))}</span>`:'';
  }
  // 這份名冊對應的區間：前一份名冊基準日 → 這份基準日；沒有前一份就往前推一年
  function rng(L,i){const R=L[i],b=R.d.replace(/-/g,'/');const P=L[i+1];
    let a=P&&P.d?P.d.replace(/-/g,'/'):(+b.slice(0,4)-1)+b.slice(4);return [a,b,!P]}
  function frame(code,L,i){const [a,b]=rng(L,i);if(window.QLrange)QLrange(code,a,b);else location.href='./#'+code+'@'+a+'-'+b}
  let box=null,cur=null,ix=0;
  function draw(){
    if(!box)return;
    const L=cur&&cur.list;
    if(!L||!L.length){box.hidden=false;box.innerHTML=`<div class="t10h"><b>前十大股東</b><small>這檔還沒有年報前十大股東資料</small></div>`;return}
    const R=L[ix];
    const dt=R.d.replace(/-/g,'/');
    const same=!R.f&&R.r.every(x=>x[3]===0);
    const sumL=R.r.reduce((a,x)=>a+x[1],0),sumP=R.r.reduce((a,x)=>a+(x[2]||0),0);
    const dL=R.f?null:R.r.reduce((a,x)=>a+(x[3]===null?x[1]:x[3]),0)-R.o.reduce((a,x)=>a+x[1],0);
    box.hidden=false;
    box.innerHTML=`<div class="t10h"><b>前十大股東</b><small>${R.y} 年股東會年報 · 名冊基準日 ${dt}${R.e?'（年報沒印，用股東會前 60 天推估）':''}</small>
      <span class="t10y"><button type="button" data-k="-1" ${ix>=L.length-1?'disabled':''} aria-label="前一年">◀</button><span>${R.y}年</span><button type="button" data-k="1" ${ix<=0?'disabled':''} aria-label="後一年">▶</button></span>
      ${window.QLrange?`<button type="button" class="t10r" title="K線選取這份名冊和前一份名冊之間，右邊前15大分點就是這段">框選 ${rng(L,ix)[0]}–${rng(L,ix)[1]}${rng(L,ix)[2]?'（往前推一年）':''}</button>`:''}</div>
      <table class="t10t"><thead><tr><th>股東</th><th>持有張數<br>張數增減</th><th>持股比率<br>比率增減</th></tr></thead><tbody>
      ${R.r.map(x=>`<tr><td title="${esc(x[0])}">${esc(x[0])}${hbOf(cur.code,x[0],R.d)}</td><td>${fmt(x[1])}${R.f?'':chg(x[3])}</td><td>${x[2]==null?'':x[2].toFixed(2)}${R.f?'':chg(x[4],1)}</td></tr>`).join('')}
      <tr class="sum"><td>合計</td><td>${fmt(sumL)}${dL===null?'':chg(dL)}</td><td>${sumP.toFixed(2)}</td></tr></tbody></table>
      ${R.o.length?`<p class="t10o">下榜：${R.o.map(x=>`${esc(x[0])} ${fmt(x[1])} 張`).join('、')}（去年的張數）</p>`:''}
      ${R.f?'<p class="t10o">這是我們最早的一份名冊，沒有前一年可以比。</p>':''}${same?'<p class="t10o">這份和前一年一模一樣（公司沒更新名冊），當作這年沒變動。</p>':''}`;
    box.querySelectorAll('.t10y button').forEach(b=>b.onclick=()=>{ix=Math.max(0,Math.min(L.length-1,ix-(+b.dataset.k)));draw();frame(cur.code,L,ix)});
    const fr=box.querySelector('.t10r');if(fr)fr.onclick=()=>frame(cur.code,L,ix);
  }
  async function show(code,el){
    box=el||document.getElementById('t10');if(!box)return;
    code=String(code);if(cur&&cur.code===code&&cur.list){draw();return}   // 同一檔重讀（框選區間時）不要跳回最新一年
    cur={code,list:null};ix=0;box.hidden=true;
    const g=await grp(code);if(!cur||cur.code!==code)return;
    cur.list=g[code]||[];draw();
    if(window.HolderBr&&HolderBr.load)HolderBr.load().then(()=>{if(cur&&cur.code===code)draw()});
  }
  // ---------- 大人蹤：大股東名字搜尋 ----------
  let H=null;
  function hload(){if(!H)H=fetch(RAW+'holders.json?t='+tm(),{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null);return H}
  function searchUI(el){
    if(!el)return;
    el.classList.add('t10s');
    el.innerHTML=`<div class="row"><div class="box"><input type="search" placeholder="大股東名字，例如 陳族元" aria-label="大股東名字" autocomplete="off"><div class="sg" hidden></div></div><span class="tip">打一個字就會提示；查他最新一年是哪些公司的前十大股東（年報名冊）</span></div><div class="nm"></div><div class="res"></div>`;
    const inp=el.querySelector('input'),sg=el.querySelector('.sg'),nm=el.querySelector('.nm'),res=el.querySelector('.res');
    let tmr=0,H_=null,cand=[],cur=-1;
    // 同一家公司年報寫法不同（「(股)公司」「股份有限公司」），合成一個
    const nk=n=>n.replace(/股份有限公司|\(股\)公司|（股）公司|有限公司/g,'').replace(/\s/g,'');
    function list(i){
      const k=nk(H_.n[i]),ids=new Set();H_.n.forEach((n,j)=>{if(nk(n)===k)ids.add(j)});
      const seen=new Set(),rows=H_.h.filter(x=>ids.has(x[0])).sort((a,b)=>b[3]-a[3]).filter(x=>!seen.has(x[1])&&seen.add(x[1]));
      const N=window.__stockNames||{};
      res.innerHTML=`<table class="t10t"><thead><tr><th>公司</th><th>股東會年</th><th>持有張數<br>張數增減</th><th>持股比率</th></tr></thead><tbody>
        ${rows.map(x=>`<tr><td><a href="./#${esc(x[1])}" data-c="${esc(x[1])}" data-y="${x[2]}" title="看潛龍鏡（自動框選這份名冊和前一份之間）">${esc(x[1])} ${esc(N[x[1]]||'')}</a></td><td>${x[2]}</td><td>${fmt(x[3])}${chg(x[4])}</td><td>${x[5]==null?'':x[5].toFixed(2)}</td></tr>`).join('')}
        </tbody></table><p class="t10o">只列每家最新一份年報名冊；「新上榜」＝前一年不在前十大（也可能是我們只有這一年的資料）。點公司看潛龍鏡，K線會自動框選前一份名冊到這份名冊之間。</p>`;
      res.querySelectorAll('a[data-c]').forEach(a=>a.onclick=async e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.button)return;e.preventDefault();
        const c=a.dataset.c,y=+a.dataset.y,g=await grp(c),L=g[c]||[];let i=L.findIndex(r=>r.y===y);if(i<0)i=0;
        if(!L.length){location.href='./#'+c;return}const [p,q]=rng(L,i);location.href='./#'+c+'@'+p+'-'+q});
    }
    const hl=(n,q)=>{const k=n.indexOf(q);return k<0?esc(n):esc(n.slice(0,k))+'<b>'+esc(q)+'</b>'+esc(n.slice(k+q.length))};
    function pick(i){sg.hidden=true;inp.value=H_.n[i];nm.innerHTML='';list(i)}
    function mark(){[...sg.querySelectorAll('div[data-i]')].forEach((d,k)=>d.classList.toggle('on',k===cur))}
    async function go(){
      const q=inp.value.trim();res.innerHTML='';nm.innerHTML='';cand=[];cur=-1;
      if(!q){sg.hidden=true;return}
      H_=await hload();if(!H_){sg.hidden=true;res.innerHTML='<p class="t10o">資料讀不到，等一下再試。</p>';return}
      const hits=[];H_.n.forEach((n,i)=>{if(n.includes(q))hits.push(i)});
      if(!hits.length){sg.hidden=true;res.innerHTML='<p class="t10o">最新年報的前十大股東裡沒有這個名字。</p>';return}
      hits.sort((a,b)=>{const A=H_.n[a],B=H_.n[b];return (A===q?-1:0)-(B===q?-1:0)||(A.startsWith(q)?-1:0)-(B.startsWith(q)?-1:0)||A.length-B.length});
      {const sk=new Set(),keep=[];hits.forEach(i=>{const k=nk(H_.n[i]);if(!sk.has(k)){sk.add(k);keep.push(i)}});hits.length=0;hits.push(...keep);}
      cand=hits.slice(0,30);
      sg.innerHTML=cand.map(i=>`<div data-i="${i}">${hl(H_.n[i],q)}</div>`).join('')+(hits.length>30?`<div class="more">還有 ${hits.length-30} 個，再多打幾個字</div>`:'');
      sg.querySelectorAll('div[data-i]').forEach(d=>d.onmousedown=e=>{e.preventDefault();pick(+d.dataset.i)});
      sg.hidden=false;
    }
    inp.addEventListener('keydown',e=>{
      if(sg.hidden||!cand.length)return;
      if(e.key==='ArrowDown'){cur=Math.min(cand.length-1,cur+1);mark();e.preventDefault()}
      else if(e.key==='ArrowUp'){cur=Math.max(0,cur-1);mark();e.preventDefault()}
      else if(e.key==='Enter'){pick(cand[cur<0?0:cur]);e.preventDefault()}
      else if(e.key==='Escape'){sg.hidden=true}
    });
    inp.addEventListener('blur',()=>setTimeout(()=>{sg.hidden=true},150));
    inp.addEventListener('focus',()=>{if(cand.length&&!res.innerHTML)sg.hidden=false});
    inp.addEventListener('input',()=>{clearTimeout(tmr);tmr=setTimeout(go,150)});
    fetch('https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/k/names.csv').then(r=>r.ok?r.text():'').then(t=>{const N={};t.split('\n').slice(1).forEach(l=>{const [c,n]=l.split(',');if(c)N[c.trim()]=(n||'').trim()});window.__stockNames=N}).catch(()=>{});
  }
  // 大人蹤「十大股東」頁：飆股手前30的分點，背後跨 2 檔以上都對得上同一位大股東（fly_reverse.py 算好）
  function flyUI(el){
    if(!el)return;
    el.classList.add('t10f');
    fetch(RAW+'fly_reverse.json?t='+tm(),{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null).then(d=>{
      if(!d||!d.groups||!d.groups.length){el.innerHTML='';return}
      const yd=s=>s.slice(2).replace(/-/g,'/');
      const pc=v=>v==null?'—':(v>0?'+':'')+v+'%';
      const wr=(t,lab)=>t?`<span class="wr">${lab} ${t.n} 趟 勝率 <b class="${t.win>=60?'u':''}">${t.win}%</b> 平均 <b class="${t.avg>0?'u':t.avg<0?'d':''}">${pc(t.avg)}</b></span>`:'';
      el.innerHTML=`<div class="hd"><b>飆股手背後是誰</b><small>飆股手前 30 的分點，跨 2 檔以上買超都對得上同一位大股東的名冊增加｜${esc(d.updated)}</small></div>`+
        d.groups.map(g=>`<details class="g"><summary><span class="br">${esc(g.br)}</span><span class="who">≈ ${esc(g.short||g.holder)}</span><span class="cnt">${g.n} 檔</span>${wr(g.trip,'這幾檔')}<span class="fl">飆股手 ${esc(g.fly.join('、'))}</span><span class="cs">${esc(g.items.map(x=>x.name||x.code).filter((v,i,a)=>a.indexOf(v)===i).slice(0,6).join('、'))}${g.n>6?'…':''}</span></summary>
          <table class="t10t"><thead><tr><th>公司</th><th>名冊期間</th><th>名冊增加</th><th>分點同期買超</th></tr></thead><tbody>
          ${g.items.map(x=>`<tr><td><a href="./#${esc(x.code)}" title="看潛龍鏡">${esc(x.code)} ${esc(x.name)}</a></td><td>${yd(x.from)}→${yd(x.to)}${x.est?'<i class="z">基準日推估</i>':''}</td><td>${x.new?`<span class="n">新上榜</span> 至少 ${fmt(x.inc)}<i class="z">今年持股 ${fmt(x.hold)}</i>`:'+'+fmt(x.inc)}</td><td><span class="u">+${fmt(x.net)}</span><i class="z">第 ${x.rank} 名</i></td></tr>`).join('')}
          </tbody></table>${g.all?`<p class="t10o">這個分點全部股票：${g.all.n} 趟，高賣 ${g.all.w}、抱著 ${g.all.hold??0}，勝率 ${g.all.win}%，平均 ${pc(g.all.avg)}，最差 ${pc(g.all.worst)}、最好 ${pc(g.all.best)}</p>`:''}</details>`).join('')+
        `<details class="note"><summary>說明</summary><p>拿飆股手前 30 名（1月、3月、半年）的分點，對全市場年報前十大股東：某位股東名冊增加的那段期間，這個分點在那檔一路買、買超排前 5 名，張數也大致對得上（增減的 0.7～1.3 倍；新上榜的介於「至少增加」和「今年持股」之間）。只列同一個分點對到同一位股東 2 檔以上的；只對到 1 檔的分不出是誰，不列。勝率用「戰」同一套算法算整趟：偷吃之後 120 天內賣掉一半，賣價高於成本＝高賣（勝）；沒賣到一半＝抱著（不算勝）；價格已還原除權息、減資。這是推估，不是證明。點公司看潛龍鏡。</p></details>`;
    });
  }
  window.Top10={show,searchUI,flyUI};
})();
