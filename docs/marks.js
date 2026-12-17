/* 處置／快處置標記：全部網頁共用（創新高清單、CB專區、籌碼K）。
   資料：data/disp_marks.json（disposal.py 每天收盤後產生，來源證交所、櫃買中心官方公告）。
   用法：
     <script src="marks.js"></script>
     DispMarks.load().then(()=>重畫);      // 讀一次就好
     DispMarks.html('3529')                  // 股名下面那顆標籤的 HTML，沒有就是 ''
     DispMarks.short('3529')                 // 給欄位用的短字：「12/21出關」「12/18起」「快處置 連2」
     DispMarks.get('3529')                   // {kind:'disp'|'warn', ...原始欄位}
*/
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/disp_marks.json';
  let M=null,P=null;
  const css=`
.mk{display:inline-flex;align-items:center;gap:5px;margin-top:3px;padding:1px 7px 1px 6px;border-radius:4px;font-size:10.5px;line-height:16px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums;letter-spacing:.2px;vertical-align:middle;max-width:none!important;overflow:visible!important}
.mk b{font-weight:800}
.mk em{font-style:normal;font-weight:500;opacity:.78}
.mk .dot{width:5px;height:5px;border-radius:50%;background:currentColor;flex:none}
.mk.dp{background:rgba(240,68,58,.14);color:#ff8f86;box-shadow:inset 0 0 0 1px rgba(240,68,58,.35)}
.mk.dp.last{background:rgba(240,68,58,.08);color:#f2b0aa;box-shadow:inset 0 0 0 1px rgba(240,68,58,.22)}
.mk.nx{background:transparent;color:#ff8f86;box-shadow:inset 0 0 0 1px rgba(240,68,58,.55);border-radius:4px}
.mk.wn{background:rgba(243,195,91,.10);color:#f3c35b;box-shadow:inset 0 0 0 1px rgba(243,195,91,.38)}
.mkw{display:block;line-height:1}`;
  const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  const md=s=>s?s.slice(5):'';
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  function get(c){
    if(!M||!c)return null;c=String(c).toUpperCase();
    if(M.disp[c])return Object.assign({kind:'disp'},M.disp[c]);
    if(M.warn[c])return Object.assign({kind:'warn'},M.warn[c]);
    return null;
  }
  function title(m){
    if(m.kind==='warn')return `證交所／櫃買公布：注意累計次數可能達處置標準，下一個交易日再被列注意就會公告處置。\n公告原文：${m.txt||''}`;
    return `處置期間 ${m.s} ~ ${m.e}，共 ${m.days} 個交易日`+(m.min?`，約每 ${m.min} 分鐘撮合一次`:'')+
      (m.nth?`，第 ${m.nth} 次處置`:'')+`\n${md(m.out)} 出關（恢復正常交易）`+`\n資料：證交所／櫃買中心公告，${M.ref} 為準`;
  }
  function html(c){
    const m=get(c);if(!m)return '';
    const mins=m.min?` ${m.min}分盤`:'';
    let cls,body;
    if(m.kind==='warn'){cls='wn';body=`<span class="dot"></span><b>注意</b>再1次處置${m.st?`<em>· ${esc(m.st)}</em>`:''}`;}
    else if(m.st==='將處置'){cls='nx';body=`<b>${md(m.s)}起處置</b>${mins}<em>· ${md(m.out)}出關</em>`;}
    else if(m.left<=1){cls='dp last';body=`<b>處置</b>${mins}<em>· 最後一天，${md(m.out)}出關</em>`;}
    else{cls='dp';body=`<b>處置</b>${mins}<em>· 第${m.day}/${m.days}天 · ${md(m.out)}出關</em>`;}
    return `<span class="mkw"><span class="mk ${cls}" title="${esc(title(m))}">${body}</span></span>`;
  }
  function short(c){
    const m=get(c);if(!m)return '';
    if(m.kind==='warn')return '快處置'+(m.st?' '+m.st:'');
    if(m.st==='將處置')return md(m.s)+'起';
    return md(m.out)+'出關';
  }
  function load(){
    if(!P)P=fetch(URL+'?t='+Math.floor(Date.now()/60000),{cache:'no-cache'}).then(r=>{if(!r.ok)throw r.status;return r.json()})
      .then(d=>{M=d;return d}).catch(()=>{M=null;return null});
    return P;
  }
  window.DispMarks={load,get,html,short,data:()=>M};
})();
