/* 「高」標籤：最近 20 個交易日有高勝率分點大買的股票，在股名旁加一個小小的「高」。全部網頁共用。
   資料：data/hiwin/tags.json（hiwin.py 每晚算好）。週期跟著高勝率分點頁選的（localStorage hiwin_h，沒選過＝1月）。
   用法：
     <script src="hiwin.js"></script>
     HiWin.load().then(()=>重畫);   // 讀一次就好
     HiWin.html('3617')              // 股名旁那顆「高」的 HTML，沒有就是 ''
     HiWin.get('3617')               // [[日期, 分點, 買超張, 分點勝率, 筆數], ...]
     HiWin.brHtml('康和-嘉義')       // 潛龍鏡分點表：高勝率分點名稱旁的「高」，不是就是 ''（window.HiWinDT 時隔日衝分點標灰色「隔」）
*/
(function(){
  const URL='https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/'+(location.search.includes('pre')?'hiwin_pre/':'hiwin/')+'tags.json';
  let T=null,P=null;
  const NOHI=true;   // 12-20 上線：拿掉「高」，股名旁改標「戰」（只留灰色「隔」）；舊版 hiwin_prezhan.js
  const css=`.hwt{text-decoration:none;display:inline-block;margin-left:6px;padding:0 4px;border:1px solid rgba(243,195,91,.5);border-radius:4px;color:#f3c35b;font-size:11px;line-height:15px;font-weight:800;font-style:normal;vertical-align:1px;cursor:help;white-space:nowrap}
.hwt:hover{border-color:#f3c35b;box-shadow:0 0 6px -1px rgba(243,195,91,.45)}
.hwt.hwz{border-color:rgba(111,199,192,.45);color:#6fc7c0}.hwt.hwz:hover{border-color:#6fc7c0;box-shadow:0 0 6px -1px rgba(111,199,192,.4)}
.hwt.hwg{border-color:#3a414b;color:#7d8794;font-weight:600}.hwt.hwg:hover{border-color:#5d6672;box-shadow:none}`;
  const st=document.createElement('style');st.textContent=css+`
.bdg{display:inline-block;position:relative;height:20px;margin-left:5px;vertical-align:-5px;line-height:0;text-decoration:none;cursor:help;flex:none}
.bdg img{height:20px;width:auto;display:block;opacity:.92}.bdg:hover img{opacity:1;filter:drop-shadow(0 0 3px rgba(0,0,0,.6)) brightness(1.08)}
a.bdg>b{position:absolute!important;left:0!important;right:0!important;top:4px;width:auto!important;margin:0!important;padding:0!important;border:0!important;transform:none!important;text-align:center!important;font:800 10px/11px "Noto Sans TC","Microsoft JhengHei",sans-serif!important;color:#e2bf62!important;letter-spacing:0!important;font-style:normal!important;text-indent:0!important;white-space:nowrap!important;text-shadow:0 1px 1px rgba(0,0,0,.7)}
.bdg.sm{height:17px;vertical-align:-4px}.bdg.sm img{height:17px}a.bdg.sm>b{top:3px;font-size:8.5px!important;line-height:10px!important}`;document.head.appendChild(st);
  // 12-29 戰字一律對準盾牌正中：別頁的 td b{margin…} 之類規則不准再推歪它（在地伏龍分點旁那顆就是被 td.gm b 的 margin-right 推歪）
  // 全系統標章（12-22）：戰＝金盾、飆＝粉紅火箭盾、地緣高手＝綠皇冠盾、隔日衝＝紫閃電盾。戰字用真的文字畫在盾上，不會糊
  const BL={z:'戰',f:'飆股手',g:'地緣高手',d:'隔日衝'};
  window.Badge=function(k,title,href,sm){return `<a class="bdg${sm?' sm':''} bdg-${k}"${href?` href="${href}" target="_blank" rel="noopener"`:''} title="${esc(title||BL[k])}" onclick="event.stopPropagation()"><img src="img/badges/${k}.png?v=3" alt="${BL[k]}">${k==='z'?'<b>戰</b>':''}</a>`};
  const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  function h(){const v=localStorage.getItem('hiwin_h');return T&&T.tags[v]?v:'20';}
  function get(c){if(!T||!c||NOHI)return null;const t=T.tags[h()];return t&&t[String(c)]||null;}
  let Z=null;const LENS=/\/(index\.html)?$/.test(location.pathname);   // 預覽：股名旁改標「戰」（戰分點這一次偷吃還抱著），潛龍鏡股名不標
  function zhan(c){if(!Z||LENS)return '';const a=(Z.rows||[]).filter(r=>r.c===String(c));if(!a.length)return '';
    const tip='戰分點這一次偷吃還抱著（曾經百戰過的分點）\n'+a.map(r=>`${r.b} 這檔 ${r.w}/${r.t} 次高賣、平均 +${r.avg}%，這次 ${r.d.slice(5)} 起買 ${r.lot} 張、成本 ${r.cost}`).join('\n')+'\n點開看百戰之師';
    return Badge('z',tip,'zl.html#lm');}
  function html(c){
    if(NOHI)return zhan(c);
    const a=get(c);if(!a)return '';
    const L=(T.HN||{})[h()]||h()+'日';
    const tip=`高勝率分點最近 ${T.recent} 天有大買（${L}週期）\n`+a.slice(0,6).map(x=>`${x[0].slice(5)} ${x[1]} 買超 ${x[2].toLocaleString()} 張（${L}勝率 ${x[3]}，${x[4]} 筆）`).join('\n')+(a.length>6?`\n…共 ${a.length} 筆`:'')+`\n點開高勝率分點頁看排行`;
    return `<a class="hwt" href="zl.html#hw" target="_blank" rel="noopener" title="${esc(tip)}" onclick="event.stopPropagation()">高</a>`;
  }
  function brHtml(b){   // 潛龍鏡分點表：高勝率分點名稱旁的「高」（跟著選的週期）
    const x=T&&T.br&&T.br[b];
    if((NOHI||!x||!x[h()])&&T&&b.includes('-')&&(T.dt||[]).includes(b))   // 隔日衝／短沖分點：灰色小「隔」，不標「高」
      return Badge('d','隔日衝：這個分點大部分大買在 6 個交易日內就賣掉一半，短進短出',null,1);
    if(NOHI||!x||!x[h()])return '';
    const N=T.HN||{},p=x[h()],L=N[h()]||h()+'日';
    const tip=`高勝率分點（${L}）：大買後${L}勝率 ${p[0]}，${p[1]} 筆，信心下限 ${p[2]}`+`\n達標的週期：`+Object.keys(x).sort((a,b)=>a-b).map(k=>`${N[k]||k+'日'} ${x[k][0]}`).join('、')+`\n點開看高勝率分點排行`;
    return `<a class="hwt" href="zl.html#hw" target="_blank" rel="noopener" title="${esc(tip)}" onclick="event.stopPropagation()">高</a>`;
  }
  function load(){
    if(!P)P=Promise.all([fetch(URL+'?t='+Math.floor(Date.now()/6e5),{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null),
      NOHI?fetch('https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/'+(location.search.includes('pre')?'hiwin_pre/':'hiwin/')+'zhan.json'+'?t='+Math.floor(Date.now()/6e5),{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null):null]).then(([d,z])=>{T=d;Z=z;return d});
    return P;
  }
  window.HiWin={load,html,get,brHtml,data:()=>T};
})();
