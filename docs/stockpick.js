/* 股票搜尋候選清單：全部網頁共用。
   打代號或中文名稱（打一部分也行）就跳出候選，上下鍵選、Enter 確定，滑鼠點也可以。
   用法：
     <script src="stockpick.js"></script>
     StockPick.attach(inputElement, code => 查詢(code));
     StockPick.resolve('智通')   // 打的字換成代號：代號原樣回傳，名稱完全相同或只有一個候選就給那檔
   資料：data/k/names.csv（代號,名稱）、data/disp_sector.csv（代號,市場）。
*/
(function(){
  const BASE='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/';
  const MAX=8;
  let L=[],P=null;
  const css=`
.spk-w{position:relative}
.spk{position:absolute;z-index:50;top:calc(100% + 6px);left:0;min-width:100%;width:max-content;max-width:min(360px,92vw);
  background:#14161a;border:1px solid #2c3038;border-radius:10px;padding:4px;box-shadow:0 14px 34px rgba(0,0,0,.55);list-style:none;margin:0}
.spk[hidden]{display:none}
.spk li{display:flex;align-items:center;gap:10px;padding:7px 10px;border-radius:7px;cursor:pointer;font-size:14px;color:#e8e6e1;white-space:nowrap}
.spk li.on{background:rgba(243,175,61,.14)}
.spk li .c{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:700;letter-spacing:.04em;min-width:4.4em;color:#f3af3d}
.spk li .n{flex:1}
.spk li .n mark{background:none;color:#fff;font-weight:800;text-decoration:underline;text-decoration-color:rgba(243,175,61,.7);text-underline-offset:3px}
.spk li .m{font-size:11px;line-height:16px;padding:0 6px;border-radius:4px;color:#9aa0a8;box-shadow:inset 0 0 0 1px #3a3f48}
.spk li .m.o{color:#8fb8e8;box-shadow:inset 0 0 0 1px rgba(110,160,230,.45)}
.spk .none{padding:8px 10px;font-size:13px;color:#8a8f98}`;
  const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  function csv(t){const r=t.replace(/^\ufeff/,'').trim().split(/\r?\n/).map(l=>l.split(','));const h=r.shift();return r.map(a=>Object.fromEntries(h.map((k,i)=>[k,a[i]])));}
  function load(){
    if(!P)P=Promise.all(['k/names.csv','disp_sector.csv'].map(p=>fetch(BASE+p).then(r=>r.ok?r.text():'').catch(()=>'')))
      .then(([n,s])=>{const mk={};if(s)for(const r of csv(s))mk[r['代號']]=r['市場'];
        L=n?csv(n).filter(r=>r['代號']).map(r=>({c:r['代號'],n:r['名稱']||'',m:mk[r['代號']]||''})):[];return L;});
    return P;
  }
  function find(q){
    q=q.trim().toUpperCase();if(!q)return [];
    const a=[],b=[],c=[];
    for(const s of L){
      if(s.c===q||s.n===q)a.push(s);
      else if(s.c.startsWith(q)||s.n.toUpperCase().startsWith(q))b.push(s);
      else if(s.n.toUpperCase().includes(q))c.push(s);
    }
    return a.concat(b,c).slice(0,MAX);
  }
  function resolve(v){
    v=String(v||'').trim();if(!v)return '';
    if(/^[0-9A-Za-z]+$/.test(v))return v.toUpperCase();
    const f=find(v);return f.length&&(f[0].n===v||f.length===1)?f[0].c:v;
  }
  function hi(n,q){const i=n.toUpperCase().indexOf(q.toUpperCase());return i<0||!q?esc(n):esc(n.slice(0,i))+'<mark>'+esc(n.slice(i,i+q.length))+'</mark>'+esc(n.slice(i+q.length));}
  function attach(inp,onPick){
    load();
    const host=inp.parentElement;host.classList.add('spk-w');
    const ul=document.createElement('ul');ul.className='spk';ul.hidden=true;ul.setAttribute('role','listbox');host.appendChild(ul);
    inp.setAttribute('autocomplete','off');inp.setAttribute('role','combobox');inp.setAttribute('aria-autocomplete','list');
    let items=[],k=-1;
    const close=()=>{ul.hidden=true;k=-1;inp.setAttribute('aria-expanded','false')};
    const mark=()=>[...ul.children].forEach((li,i)=>li.classList.toggle('on',i===k));
    async function show(){
      await load();
      const q=inp.value.trim();items=find(q);
      // 已經是完整代號且只有它一個，就不必跳清單
      if(!q||(items.length===1&&items[0].c===q.toUpperCase())){close();return}
      k=items.length?0:-1;
      ul.innerHTML=items.length?items.map((s,i)=>`<li role="option" data-i="${i}"><span class="c">${esc(s.c)}</span><span class="n">${hi(s.n,/^[0-9A-Za-z]+$/.test(q)?'':q)}</span>${s.m?`<span class="m${s.m==='上櫃'?' o':''}">${esc(s.m)}</span>`:''}</li>`).join(''):`<li class="none">找不到「${esc(q)}」</li>`;
      mark();ul.hidden=false;inp.setAttribute('aria-expanded','true');
    }
    function pick(i){const s=items[i];if(!s)return;inp.value=s.c;close();onPick(s.c);}
    inp.addEventListener('input',show);
    // 點進去就全選，直接打新的代號或名稱就會蓋掉舊的
    inp.addEventListener('focus',()=>{setTimeout(()=>{if(document.activeElement===inp)inp.select()},0);if(inp.value.trim()&&!/^[0-9A-Za-z]+$/.test(inp.value.trim()))show()});
    inp.addEventListener('keydown',e=>{
      if(e.isComposing)return;                // 注音、倉頡選字中，不攔
      if(ul.hidden||!items.length){if(e.key==='Escape')close();return}
      if(e.key==='ArrowDown'){e.preventDefault();k=(k+1)%items.length;mark()}
      else if(e.key==='ArrowUp'){e.preventDefault();k=(k-1+items.length)%items.length;mark()}
      else if(e.key==='Enter'&&k>=0){e.preventDefault();pick(k)}
      else if(e.key==='Escape'){close()}
    });
    ul.addEventListener('mousedown',e=>{const li=e.target.closest('li[data-i]');if(li){e.preventDefault();pick(+li.dataset.i)}});
    inp.addEventListener('blur',()=>setTimeout(close,120));
  }
  window.StockPick={attach,resolve,find,load};
})();
