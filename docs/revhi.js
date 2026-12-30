// 題材表「營收創高」：各產業（官方產業別或題材）最新月營收創 N 個月新高的家數、佔比排名。
// 資料 data/rev_high.json（rev_high.py，每天 18:37 跟月營收一起更新，1~15 號公布期一天多次）。
// 使用者自己填 N 個月（預設 12）或按「歷史新高」，和「產業至少幾家」；設定存在 localStorage revhi。
// 連續前十 = 從最新月往回數，同樣條件下排進前 10 名連續幾個月；走勢 = 近 12 個月佔比。
(function(){
  const RAW='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/rev_high.json';
  const $=id=>document.getElementById(id);
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  let D=null,OPEN={},CFG={g:'fine',n:12,ath:false,mins:{fine:5,ind:10,th:10}};
  try{const o=JSON.parse(localStorage.getItem('revhi2')||'{}');Object.assign(CFG,o);CFG.mins=Object.assign({fine:5,ind:10,th:10},o.mins||{});}catch(e){}
  const save=()=>{try{localStorage.setItem('revhi2',JSON.stringify(CFG))}catch(e){}};
  const MIN=()=>CFG.mins[CFG.g]||5;
  const GN={fine:'細產業',ind:'產業',th:'題材'};
  const ym=m=>`${Math.floor(m/100)+1911}/${String(m%100).padStart(2,'0')}`;
  const back=(m,k)=>{let y=Math.floor(m/100),mo=m%100,t=y*12+mo-1-k;return Math.floor(t/12)*100+t%12+1};
  const hit=v=>v!=null&&(CFG.ath?v<0:Math.abs(v)>=CFG.n);
  const nm=c=>(window.Cls&&Cls.S&&Cls.S[c])?Cls.S[c][0]:'';
  function groups(){
    const G={};
    Object.entries(D.s).forEach(([c,v])=>{
      const s=(window.Cls&&Cls.S&&Cls.S[c])||null;
      const ks=CFG.g==='ind'?[D.ind[v[0]]||v[0]]:CFG.g==='fine'?(s&&s[1]?[s[1]]:[]):(s?(s[2]||[]):[]);
      ks.forEach(k=>(G[k]=G[k]||[]).push(c));});
    return G;
  }
  // 某個月（位置 k）各組的 [佔比, 創高, 已公布]，和夠家數的排名
  function month(G,k){
    const R={};
    Object.entries(G).forEach(([g,cs])=>{let r=0,h=0;cs.forEach(c=>{const v=D.s[c][1][k];if(v!=null){r++;if(hit(v))h++;}});
      R[g]={r,h,p:r?h/r*100:0,ok:r>=MIN()};});
    const rk=Object.keys(R).filter(g=>R[g].ok&&R[g].h>0).sort((a,b)=>R[b].p-R[a].p||R[b].h-R[a].h);
    rk.forEach((g,i)=>R[g].rank=i+1);
    return R;
  }
  function spark(ps,ms){
    const W=78,H=18,mx=Math.max(10,...ps.filter(p=>p!=null));
    const pts=ps.map((p,i)=>p==null?null:[i*(W-4)/(ps.length-1)+2,H-2-(p/mx)*(H-4)]);
    let d='',on=false;pts.forEach(q=>{if(!q){on=false;return}d+=(on?'L':'M')+q[0].toFixed(1)+' '+q[1].toFixed(1);on=true;});
    const L=pts[pts.length-1];
    const tt=ps.map((p,i)=>`${ms[i]%100}月 ${p==null?'—':p.toFixed(1)}`).join('　');
    return `<svg class="rsp" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><title>${tt}</title><path d="${d}" fill="none" stroke="#a08548" stroke-opacity=".55" stroke-width="1.3"/>${L?`<circle cx="${L[0].toFixed(1)}" cy="${L[1].toFixed(1)}" r="1.8" fill="#c9a75a" fill-opacity=".8"/>`:''}</svg>`;
  }
  function tag(c,v){
    const L=D.months.length-1;
    if(v<0&&(D.s[c][2]||[]).includes(L))return '<span class="rtg ath" title="上市櫃以來最高">歷史</span>';
    const n=Math.abs(v);
    return `<span class="rtg${n>=36?' hi':''}" title="${v<0?`資料裡全部 ${n} 個月最高（資料從 ${Math.floor(back(D.months[L],n-1)/100)+1911} 年起）`:`創 ${n} 個月新高`}">${n}</span>`;
  }
  const pc=x=>x==null?'<i>—</i>':`<b class="${x>0?'u':x<0?'d':''}">${x>0?'+':''}${x.toFixed(1)}</b>`;
  function render(){
    if(!D)return;
    const G=groups(),L=D.months.length-1,M=D.months.map((_,k)=>month(G,k)),cur=M[L];
    // 已公布家數
    const act=Object.values(D.s).filter(v=>v[1][L]!=null||v[1][L-1]!=null).length,rep=Object.values(D.s).filter(v=>v[1][L]!=null).length;
    const nh=Object.values(D.s).filter(v=>hit(v[1][L])).length;
    $('rinfo').innerHTML=`${ym(D.months[L])} 月營收 · 已公布 ${rep}／${act} 家${rep<act*0.97?'<span class="rwarn">（公布期還沒結束，數字會變）</span>':''} · 全市場 ${nh} 家創${CFG.ath?'歷史':CFG.n+'個月'}新高 · 更新 ${esc(D.upd.slice(5))}`;
    $('rn').disabled=CFG.ath;$('rn').closest('.rnw').classList.toggle('off',CFG.ath);$('rath').classList.toggle('on',CFG.ath);
    document.querySelectorAll('#rseg button').forEach(b=>b.classList.toggle('on',b.dataset.g===CFG.g));
    const rows=Object.keys(cur).filter(g=>cur[g].rank).sort((a,b)=>cur[a].rank-cur[b].rank);
    const small=Object.keys(cur).filter(g=>!cur[g].ok&&cur[g].h>0).length;
    $('rth').textContent=GN[CFG.g];$('rmin').value=MIN();
    $('rtb').innerHTML=rows.length?rows.map(g=>{
      const o=cur[g],cs=G[g].filter(c=>hit(D.s[c][1][L])),ath=cs.filter(c=>(D.s[c][2]||[]).includes(L)).length;
      let st=0;for(let k=L;k>=0;k--){if(M[k][g]&&M[k][g].rank&&M[k][g].rank<=10)st++;else break;}
      const ps=M.slice(1).map(m=>m[g]&&m[g].ok?m[g].p:null);
      cs.sort((a,b)=>{const va=D.s[a][1][L],vb=D.s[b][1][L];return (vb<0)-(va<0)||Math.abs(vb)-Math.abs(va)||(D.s[b][5]||0)-(D.s[a][5]||0)});
      const tot=G[g].filter(c=>D.s[c][1][L]!=null||D.s[c][1][L-1]!=null).length;
      const op=OPEN[CFG.g+'|'+g];
      return `<tr class="rr${op?' op':''}" data-g="${esc(g)}"><td class="rk">${o.rank}</td><td class="rg"><span class="ar">${op?'▾':'▸'}</span>${esc(g)}</td>`+
        `<td class="rp">${o.p.toFixed(1)}<span class="rbar"><i style="width:${Math.min(100,o.p).toFixed(0)}%"></i></span></td>`+
        `<td class="rc">${o.h}<i>／${o.r}</i>${tot>o.r?`<i class="rt">（共${tot}）</i>`:''}</td>`+
        `<td class="ra">${ath?ath:''}</td><td class="rs">${spark(ps,D.months.slice(1))}</td>`+
        `<td class="rst">${st>=2?`連 ${st>=D.months.length?st+'+':st} 月`:st===1?'<i>1 月</i>':''}</td>`+
        `<td class="rn2">${cs.slice(0,3).map(c=>`<span class="rpn">${esc(nm(c)||c)}${tag(c,D.s[c][1][L])}</span>`).join('')}${cs.length>3?'<i class="rmore">…</i>':''}</td></tr>`+
        (op?`<tr class="rx"><td></td><td colspan="7"><div class="rlist">${cs.map(c=>{const v=D.s[c];
          return `<div><a href="./#${c}"><span>${c}</span>${esc(nm(c))}</a>${tag(c,v[1][L])}<em>${v[3]!=null?v[3].toFixed(v[3]>=100?0:1)+'億':''}</em><em>月 ${pc(v[4])}</em><em>年 ${pc(v[5])}</em></div>`}).join('')}</div></td></tr>`:'');
    }).join(''):`<tr><td colspan="8" class="empty">這個條件下沒有產業有創高公司</td></tr>`;
    $('rsmall').textContent=small?`另有 ${small} 個${GN[CFG.g]}已公布不到 ${MIN()} 家，沒列進排名`:'';
  }
  function bind(){
    $('rseg').onclick=e=>{const b=e.target.closest('button');if(!b)return;CFG.g=b.dataset.g;save();render();};
    $('rn').oninput=()=>{const v=parseInt($('rn').value,10);if(v>=2&&v<=400){CFG.n=v;save();render();}};
    $('rmin').oninput=()=>{const v=parseInt($('rmin').value,10);if(v>=1&&v<=200){CFG.mins[CFG.g]=v;save();render();}};
    $('rath').onclick=()=>{CFG.ath=!CFG.ath;save();render();};
    $('rtb').onclick=e=>{if(e.target.closest('a'))return;const tr=e.target.closest('tr.rr');if(!tr)return;const k=CFG.g+'|'+tr.dataset.g;OPEN[k]=!OPEN[k];render();};
    $('rn').value=CFG.n;$('rmin').value=MIN();
  }
  let started=false;
  window.RevHi={start(){if(started){render();return}started=true;bind();
    Promise.all([fetch(RAW+'?t='+Math.floor(Date.now()/300000)).then(r=>r.ok?r.json():null).catch(()=>null),window.Cls?Cls.load():null]).then(([d])=>{
      if(!d){$('rinfo').textContent='讀不到營收資料';return}D=d;render();});}};
})();
