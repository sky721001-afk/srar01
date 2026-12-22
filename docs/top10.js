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
.t10s .nm{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.t10s .nm button{background:transparent;border:1px solid var(--line,#262c35);color:var(--mute,#8a93a0);border-radius:999px;padding:3px 10px;font:inherit;font-size:12px;cursor:pointer}
.t10s .nm button.on,.t10s .nm button:hover{color:var(--ink,#e8ebef);border-color:#5a4a22}
.t10s a{color:inherit;text-decoration:none}.t10s a:hover{color:var(--gold,#f3c35b)}`;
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
  function hbOf(code,name){   // 這檔對到的大股東分點（holder.js 的資料）
    const T=window.HolderBr&&HolderBr.data&&HolderBr.data();const m=T&&T.codes&&T.codes[code];if(!m)return '';
    const out=[];for(const b in m){if(!b.includes('-'))continue;for(const x of m[b]){if((x.conf==='確認'||x.conf==='高')&&name.startsWith(x.short)){out.push(b);break}}}
    return out.length?`<span class="hb" title="同期這個分點買超和他增加的張數接近">≈ ${esc(out.join('、'))}</span>`:'';
  }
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
      <span class="t10y"><button type="button" data-k="-1" ${ix>=L.length-1?'disabled':''} aria-label="前一年">◀</button><span>${R.y}年</span><button type="button" data-k="1" ${ix<=0?'disabled':''} aria-label="後一年">▶</button></span></div>
      <table class="t10t"><thead><tr><th>股東</th><th>持有張數<br>張數增減</th><th>持股比率<br>比率增減</th></tr></thead><tbody>
      ${R.r.map(x=>`<tr><td title="${esc(x[0])}">${esc(x[0])}${hbOf(cur.code,x[0])}</td><td>${fmt(x[1])}${R.f?'':chg(x[3])}</td><td>${x[2]==null?'':x[2].toFixed(2)}${R.f?'':chg(x[4],1)}</td></tr>`).join('')}
      <tr class="sum"><td>合計</td><td>${fmt(sumL)}${dL===null?'':chg(dL)}</td><td>${sumP.toFixed(2)}</td></tr></tbody></table>
      ${R.o.length?`<p class="t10o">下榜：${R.o.map(x=>`${esc(x[0])} ${fmt(x[1])} 張`).join('、')}（去年的張數）</p>`:''}
      ${R.f?'<p class="t10o">這是我們最早的一份名冊，沒有前一年可以比。</p>':''}${same?'<p class="t10o">這份和前一年一模一樣（公司沒更新名冊），當作這年沒變動。</p>':''}`;
    box.querySelectorAll('.t10y button').forEach(b=>b.onclick=()=>{ix=Math.max(0,Math.min(L.length-1,ix-(+b.dataset.k)));draw()});
  }
  async function show(code,el){
    box=el||document.getElementById('t10');if(!box)return;
    code=String(code);cur={code,list:null};ix=0;box.hidden=true;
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
    el.innerHTML=`<div class="row"><input type="search" placeholder="大股東名字，例如 陳族元" aria-label="大股東名字" autocomplete="off"><span class="tip">查他最新一年是哪些公司的前十大股東（年報名冊）</span></div><div class="nm"></div><div class="res"></div>`;
    const inp=el.querySelector('input'),nm=el.querySelector('.nm'),res=el.querySelector('.res');
    let names=null,tmr=0;
    function list(i){
      const rows=H_.h.filter(x=>x[0]===i).sort((a,b)=>b[3]-a[3]);
      const N=window.__stockNames||{};
      res.innerHTML=`<table class="t10t"><thead><tr><th>公司</th><th>股東會年</th><th>持有張數<br>張數增減</th><th>持股比率</th></tr></thead><tbody>
        ${rows.map(x=>`<tr><td><a href="./#${esc(x[1])}" title="看潛龍鏡">${esc(x[1])} ${esc(N[x[1]]||'')}</a></td><td>${x[2]}</td><td>${fmt(x[3])}${chg(x[4])}</td><td>${x[5]==null?'':x[5].toFixed(2)}</td></tr>`).join('')}
        </tbody></table><p class="t10o">只列每家最新一份年報名冊；「新上榜」＝前一年不在前十大（也可能是我們只有這一年的資料）。點公司看潛龍鏡。</p>`;
    }
    let H_=null;
    async function go(){
      const q=inp.value.trim();nm.innerHTML='';res.innerHTML='';if(q.length<2)return;
      H_=await hload();if(!H_){res.innerHTML='<p class="t10o">資料讀不到，等一下再試。</p>';return}
      const hits=[];H_.n.forEach((n,i)=>{if(n.includes(q))hits.push(i)});
      if(!hits.length){res.innerHTML='<p class="t10o">最新年報的前十大股東裡沒有這個名字。</p>';return}
      hits.sort((a,b)=>(H_.n[a]===q?-1:0)-(H_.n[b]===q?-1:0)||H_.n[a].length-H_.n[b].length);
      const top=hits.slice(0,12);
      nm.innerHTML=top.map((i,k)=>`<button type="button" data-i="${i}"${k?'':' class="on"'}>${esc(H_.n[i])}</button>`).join('')+(hits.length>12?`<span class="tip">…共 ${hits.length} 個名字</span>`:'');
      nm.querySelectorAll('button').forEach(b=>b.onclick=()=>{nm.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));list(+b.dataset.i)});
      list(top[0]);
    }
    inp.addEventListener('input',()=>{clearTimeout(tmr);tmr=setTimeout(go,300)});
    fetch('https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/k/names.csv').then(r=>r.ok?r.text():'').then(t=>{const N={};t.split('\n').slice(1).forEach(l=>{const [c,n]=l.split(',');if(c)N[c.trim()]=(n||'').trim()});window.__stockNames=N}).catch(()=>{});
  }
  window.Top10={show,searchUI};
})();
