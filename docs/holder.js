/* 大股東分點標籤：年報十大股東張數變化 × 同期分點累計買超對出來的「這個分點 ≈ 某大股東」。
   潛龍鏡分點表：分點名稱後面加「（元太）」這樣的淡紫色文字，滑過去看依據（哪檔、哪年年報、增加幾張、分點同期買幾張）。
   資料：data/top10/holder_branch.json（top10_match.py 算好）。只標信心 確認／高 的（確認＝較亮、高＝較淡），名稱太長截成 4 個字。
   用法：
     <script src="holder.js"></script>
     HolderBr.load().then(()=>重畫);
     HolderBr.brHtml('兆豐-南京','8039')   // → '<span class="hbt" title="...">（元太）</span>'，沒有就是 ''
   只在那位大股東真的有買（十大股東名冊增加）的那檔股票標；別檔同一個分點不標（分點還有很多別的客戶）。
*/
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/top10/holder_branch.json';
  let T=null,P=null;
  const css=`.hbt{margin-left:3px;color:#b9a7ff;font-size:12px;font-weight:600;cursor:help;white-space:nowrap}
.hbt.mid{color:#8f84b8;font-weight:500}
.hbt:hover{color:#d6ccff;text-shadow:0 0 6px rgba(185,167,255,.45)}`;
  const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const RANK={'確認':0,'高':1,'中':2};
  const fmt=n=>Number(n).toLocaleString();
  function list(b,c){const a=c?(T&&T.codes&&T.codes[String(c)]&&T.codes[String(c)][b]):(T&&T.branches&&T.branches[b]);if(!a||!a.length)return null;return a.slice().sort((x,y)=>RANK[x.conf]-RANK[y.conf]||Math.abs(1-x.ratio)-Math.abs(1-y.ratio));}
  const cut=s=>s.length>4?s.slice(0,4)+'…':s;
  function brHtml(b,c){
    if(!c)return '';
    // 只標夠有把握的（確認：兩檔以上對到同一位；高：單檔但數字很接近），中等的不標
    // 總公司、外資（名稱沒有「-」）客戶太多，不標
    if(!String(b).includes('-'))return '';
    const a=(list(b,c)||[]).filter(x=>window.HB_STRICT?x.s:(x.conf==='確認'||x.conf==='高'));if(!a.length)return '';   // HB_STRICT：只標很確定的（s=1，hb_strict.py 算）
    const top=a[0],names=[...new Set(a.map(x=>x.short))];
    const lab=cut(names[0])+(names.length>1?'等':'');
    const ev=a.slice(0,6).map(x=>{
      const yr=x.to.slice(0,4),inc=x.inc>0?`多 ${fmt(x.inc)} 張`:`少 ${fmt(-x.inc)} 張`,net=x.net>0?`買超 ${fmt(x.net)}`:`賣超 ${fmt(-x.net)}`;
      return `${x.code} ${yr} 年報：${x.holder.split(/負責人|代表人/)[0]} ${x.from.slice(2).replace(/-/g,'/')}→${x.to.slice(2).replace(/-/g,'/')} ${inc}，這個分點同期${net} 張（${x.ratio} 倍，分點資料涵蓋 ${Math.round(x.cov*100)}%${x.est?'，年報沒印基準日、用股東會前60天推估':''}，${x.conf}）`;
    }).join('\n');
    const tip=`${names.join('、')} 在這檔的十大股東名冊有增加，同期這個分點買超和增加的張數接近，可能是他在用的分點\n${ev}${a.length>6?`\n…共 ${a.length} 筆`:''}\n依據：年報前十大股東張數變化 × 同期分點累計買超（分點只有每天前 15 名，張數是估計）`;
    return `<span class="hbt${top.conf==='高'?' mid':''}" title="${esc(tip)}">（${esc(lab)}）</span>`;
  }
  function load(){
    if(!P)P=fetch(URL+'?t='+Math.floor(Date.now()/6e5),{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(d=>{T=d;return d}).catch(()=>null);
    return P;
  }
  window.HolderBr={load,brHtml,list,data:()=>T};
})();
