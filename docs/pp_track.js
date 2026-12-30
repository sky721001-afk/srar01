/* 大人蹤「私募」切換：即將繳款＋近 3 年自家人私募追蹤名單。
   資料：data/pp/pp_track.json（pp_track.py 算好）。用法：PPTrack.show(document.getElementById('pps')) */
(function () {
  const RAW = 'https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/pp/pp_track.json';
  const css = `.pp{margin-top:4px}
.pp h3{font-size:15px;font-weight:700;letter-spacing:.06em;color:#c9a54e;margin:18px 2px 8px;display:flex;align-items:baseline;gap:10px}
.pp h3 small{font-size:12px;font-weight:400;color:#6f7782;letter-spacing:0}
.pp .bar{display:flex;flex-wrap:wrap;gap:6px;margin:0 2px 8px}
.pp .bar button{font:inherit;font-size:12.5px;background:transparent;border:1px solid var(--line,#262c35);border-radius:14px;color:var(--mute,#8a93a0);padding:2px 11px;cursor:pointer}
.pp .bar button:hover{color:#c5ccd6;border-color:#3a424d}
.pp .bar button.on{color:#c9a54e;border-color:#4a3f22;background:#16130c}
.pp table{width:100%;border-collapse:collapse;font-size:13.5px}
.pp th{color:#7a828d;font-weight:500;text-align:right;padding:6px 8px;border-bottom:1px solid #262c35;white-space:nowrap}
.pp th.l,.pp td.l{text-align:left}
.pp th[data-k]{cursor:pointer;user-select:none}.pp th[data-k]:hover{color:#a8afb8}
.pp th.s{color:#a8935a}.pp th.s::after{content:"▼";font-size:8px;margin-left:3px;opacity:.6}.pp th.s.asc::after{content:"▲"}
.pp td{padding:7px 8px;border-bottom:1px solid #1b2027;text-align:right;font-variant-numeric:tabular-nums;color:#cfd4da;vertical-align:top}
.pp tbody tr{cursor:pointer}.pp tbody tr:hover td{background:#141920}
.pp td .cd{color:#7a828d;margin-right:6px;font-size:12.5px}
.pp td .nm{color:#d8dce1}
.pp .u{color:#e0574e}.pp .d{color:#2fae6b}.pp .z{color:#6f7782}.pp .g{color:#c9a54e;font-weight:600}
.pp .who{max-width:300px;white-space:normal;line-height:1.45}
.pp .who span{display:inline-block;margin-right:8px}
.pp .who i{font-style:normal;color:#7a828d;font-size:12px;margin-left:3px}
.pp .tg{display:inline-block;font-size:11.5px;line-height:1;padding:3px 7px;border-radius:9px;border:1px solid #2d333b;color:#8a929c;margin:0 4px 2px 0;white-space:nowrap}
.pp .tg.fresh{border-color:#4a3f22;color:#c9a54e}
.pp .tg.low{border-color:#3b3344;color:#a497b8}
.pp .tg.sell{border-color:#2d333b;color:#6f7782}
.pp .tg.ch{border-color:#3d3422;color:#b39a5e}
.pp .tg.grp{border-color:#2b3a44;color:#7f9bab}
.pp td.an{color:#7d93ab}.pp td.an0{color:#8a7aa3}
.pp .tg.new{border-color:#30353c;color:#8a929c}
.pp .who .gi{color:#7f9bab;font-size:11.5px;font-weight:400;margin:0 4px}
.pp .em{color:#6f7782;font-size:13px;padding:10px 2px}
.pp .sm{font-size:12px;color:#6f7782}
.pp .st{font-size:12px;white-space:nowrap}.pp .st0{color:#8a929c}.pp .st1{color:#c9a54e}.pp .st2{color:#b8a46a}.pp .st3{color:#5d646d}
.pp tr.gone td{color:#5d646d;text-decoration:line-through}
.pp tr.dim td,.pp tr.dim td .nm{color:#68707a}.pp tr.dim .tg{opacity:.7}
.pp .tg.rare{border-color:#2a2f36;color:#6f7782}
.pp .more{font:inherit;font-size:12.5px;background:transparent;border:1px solid #23282f;border-radius:12px;color:#6b727c;padding:2px 11px;cursor:pointer;margin:8px 2px 4px}
.pp .more:hover{color:#c9a54e;border-color:#4a3f22}`;
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const cls = v => v == null ? 'z' : v > 0 ? 'u' : v < 0 ? 'd' : 'z';
  const sg = v => v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(1) + '%';
  const md = d => d ? d.slice(2).replace(/\//g, '/') : '';
  let D = null, F = localStorage.getItem('pp_f') || 'all';
  // 排序：點標題 降冪 → 升冪 → 還原；存在本機
  const SS = { u: JSON.parse(localStorage.getItem('pp_su') || 'null'), t: JSON.parse(localStorage.getItem('pp_st') || 'null') };
  const STO = { '已訂價': 0, '已繳款': 1, '已通過': 2, '訂價後未繳': 3, '逾期未辦': 4 };
  const KU = { c: u => u.c, st: u => STO[u.st], hist: u => u.hist && u.hist[0] ? u.hist[1] / u.hist[0] : null, ann: u => u.ann, pd: u => u.price_day || u.dl, price: u => u.price ? +u.price : null, now: u => u.now, sh: u => u.sh };
  const KT = { c: t => t.c, pay: t => t.pay, ppx: t => t.ppx, now: t => t.now, vs: t => t.vs, sp: t => t.sp, ann: t => t.ann_d, sa: t => t.sa, ratio: t => t.ratio, fam: t => t.fam };
  function sorted(L, st, K) {
    if (!st || !K[st.k]) return L;
    const f = K[st.k];
    return L.slice().sort((a, b) => { const x = f(a), y = f(b); if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
      return (typeof x === 'string' ? x.localeCompare(y, 'zh-Hant') : x - y) * (st.asc ? 1 : -1) });
  }
  const th = (w, k, label, cls = '') => { const st = SS[w], on = st && st.k === k; return `<th data-w="${w}" data-k="${k}" class="${cls}${on ? ' s' + (st.asc ? ' asc' : '') : ''}">${label}</th>` };
  function bindSort(el) {
    el.querySelectorAll('th[data-k]').forEach(h => h.onclick = () => {
      const w = h.dataset.w, k = h.dataset.k, st = SS[w];
      SS[w] = !st || st.k !== k ? { k, asc: false } : !st.asc ? { k, asc: true } : null;
      try { localStorage.setItem(w === 'u' ? 'pp_su' : 'pp_st', JSON.stringify(SS[w])) } catch (e) { }
      render(el.closest('.pp') || el);
    });
  }

  // 12/30 上線（備份 pp_track_prelive.js）：盤中現價、離私募價、宣布日至今、繳款日至今跟著即時報價（雲端給的是昨收：now），最快 15 秒重畫一次
  let LP = {}, lpAt = 0, lpSig = '';
  const lvp = c => { const p = LP[c]; return p > 0 ? p : null };
  const sc = (v, k) => v == null ? v : Math.round(((1 + v / 100) * k - 1) * 1000) / 10;
  const lvU = u => { const p = lvp(u.c); return p && u.now > 0 ? Object.assign({}, u, { now: p }) : u };
  const lvT = t => { const p = lvp(t.c); if (!p || !(t.now > 0)) return t; const k = p / t.now; return Object.assign({}, t, { now: p, vs: sc(t.vs, k), sa: sc(t.sa, k), sp: sc(t.sp, k) }) };
  const tpe = () => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false, weekday: 'short' }).formatToParts(new Date()).map(x => [x.type, x.value])); return { d: `${p.year}-${p.month}-${p.day}`, m: (+p.hour % 24) * 60 + +p.minute, wd: p.weekday } };
  const dayOf = s => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(s * 1000));
  function liveLoop(el) {
    (async function go() {
      let gap = 60000;
      try {
        const t = tpe();
        if (typeof LiveFeed !== 'undefined' && D && !['Sat', 'Sun'].includes(t.wd) && t.m >= 9 * 60 && el.offsetParent) {
          gap = 15000;
          const codes = [...new Set([...(D.upcoming || []), ...(D.tracked || [])].map(x => x.c))], P = {};
          for (let i = 0; i < codes.length; i += 200) { try { const r = await LiveFeed.quotes(codes.slice(i, i + 200)); for (const q of r.data) if (q && q.p > 0 && q.t && dayOf(q.t) === t.d && (q.v || 0) > 0) P[q.c] = q.p } catch (e) { } }
          const sig = Object.keys(P).sort().map(c => c + ':' + P[c]).join('|');
          if (sig !== lpSig) { lpSig = sig; LP = P; render(el) }
        }
      } catch (e) { console.warn(e); gap = 20000 }
      setTimeout(go, gap);
    })();
  }
  function upcoming(el) {
    const U = (D.upcoming || []).map(lvU);
    const recent = u => (Date.now() - new Date(u.ann)) / 864e5 <= 90;
    const isHot = u => u.st !== '已通過' || (u.grp && u.grp.length && recent(u));
    const hot = U.filter(isHot), wait = U.filter(u => !isHot(u));
    let h = `<h3>即將繳款<small>自家人或集團（上市櫃公司）要認購、還沒繳款的；真的繳款後自家人案才進下面名單</small></h3>`;
    const row = u => `<tr data-c="${esc(u.c)}" data-a="${esc(u.ann || '')}" class="${u.st === '逾期未辦' ? 'gone' : (u.rare || u.st === '訂價後未繳') ? 'dim' : ''}"><td class="l"><span class="cd">${esc(u.c)}</span><span class="nm">${esc(u.n)}</span>${u.chair ? ' <span class="tg ch">董事長</span>' : ''}${u.grp && u.grp.length ? ' <span class="tg grp" title="應募人裡有上市櫃公司（全名對上）">集團 ' + esc(u.grp.join('、')) + '</span>' : ''}${u.new && u.grp && u.grp.length ? '<span class="tg new" title="董事會公告 14 天內">剛公告</span>' : ''}${u.rare ? '<span class="tg rare" title="以前通過私募的年份裡，真的繳款不到三分之一">常喊不辦</span>' : ''}</td>
<td class="l"><span class="st st${{'已訂價': 1, '已繳款': 2, '已通過': 0, '訂價後未繳': 3, '逾期未辦': 3}[u.st]}">${esc(u.st)}</span></td>
<td class="sm" title="以前有幾年通過私募、其中幾年真的繳款（2006 起，不含這次）">${u.hist && u.hist[0] ? '喊' + u.hist[0] + '辦' + u.hist[1] : '第一次'}</td>
<td class="${u.st === '已繳款' ? 'an' : 'an0'}" title="${u.st === '已繳款' ? '這次有繳款' : '這次還沒繳款'}">${esc(md(u.ann))}</td><td>${u.price_day ? esc(md(u.price_day)) : u.st === '已繳款' ? '繳款 ' + esc(md(u.pay)) : '<span class="z">期限約 ' + esc(u.dl) + '</span>'}</td>
<td>${u.price ? esc(u.price) : '—'}</td><td>${u.now ?? '—'}</td><td>${u.sh ? u.sh.toLocaleString() + '張' : '—'}</td>
<td class="l who"><span class="sm" title="${esc(u.who)}">${esc(u.who.length > 70 ? u.who.slice(0, 70) + '…' : u.who)}</span></td></tr>`;
    const head = `<table><thead><tr>${th('u', 'c', '股票', 'l')}${th('u', 'st', '狀態', 'l')}${th('u', 'hist', '過去')}${th('u', 'ann', '董事會')}${th('u', 'pd', '訂價／期限')}${th('u', 'price', '私募價')}${th('u', 'now', '現價')}${th('u', 'sh', '股數')}<th class="l">應募人（申報暫定）</th></tr></thead><tbody>`;
    h += hot.length ? head + sorted(hot, SS.u, KU).map(row).join('') + '</tbody></table>' : '<div class="em">目前沒有已訂價、還沒繳款的</div>';
    if (wait.length) {
      const open = localStorage.getItem('pp_wait') === '1';
      h += `<button class="more" id="ppw">${open ? '收起' : '看'}已通過、還沒訂價的 ${wait.length} 筆</button>`;
      if (open) h += head + sorted(wait, SS.u, KU).map(row).join('') + '</tbody></table>';
    }
    h += `<p class="sm" style="margin:6px 2px 0">「過去」＝以前有幾年通過私募、其中幾年真的繳款（喊 3 辦 0＝三年通過、一次都沒辦）；辦成不到三分之一的整列調暗、標「常喊不辦」。訂價超過 21 天還沒繳款的標「訂價後未繳」（過去 8 成在訂價後 14 天內繳款），排在最後。集團案（應募人是上市櫃公司）公告 3 個月內都放上面，因為集團案在宣布日買比繳款日好。已訂價的通常在訂價後 5～14 天繳款（過去 1,747 筆，中位數 11 天），公告沒寫確切繳款日。董事會通過後要在股東會決議一年內辦完，期限約為董事會日加 15 個月；過了還沒辦標「逾期未辦」，留一個月。公司另外公告停止辦理的還抓不到。</p>`;
    el.insertAdjacentHTML('beforeend', h);
    const b = el.querySelector('#ppw'); if (b) b.onclick = () => { try { localStorage.setItem('pp_wait', localStorage.getItem('pp_wait') === '1' ? '0' : '1') } catch (e) { } render(el) };
  }

  function tracked(el) {
    const T = (D.tracked || []).map(lvT);
    const want = t => F === 'fam' ? t.fam >= 50 : F === 'low' ? t.low : F === 'chair' ? t.chair : true;
    const L = T.filter(want);
    let h = `<h3>近 3 年自家人私募<small>${T.length} 筆，繳款日新的在上面；點一列看潛龍鏡</small></h3>
<div class="bar">${[['all', '全部'], ['fam', '家族有在市場買'], ['chair', '董事長自己認購'], ['low', '銅板重注']].map(([k, v]) => `<button data-f="${k}" class="${F === k ? 'on' : ''}">${v}</button>`).join('')}</div>`;
    h += `<table><thead><tr>${th('t', 'c', '股票', 'l')}${th('t', 'ann', '宣布日')}${th('t', 'pay', '繳款日')}${th('t', 'ppx', '私募價')}${th('t', 'now', '現價')}${th('t', 'vs', '離私募價')}${th('t', 'sa', '宣布日至今')}${th('t', 'sp', '繳款日至今')}<th class="l">誰認購（億）</th>${th('t', 'ratio', '佔市值')}${th('t', 'fam', '家族淨買')}<th class="l">標記</th></tr></thead><tbody>`;
    for (const t of sorted(L, SS.t, KT)) {
      const who = t.subs.map(s => `<span>${esc(s.k)}${s.g ? '<b class="gi">集團 ' + esc(s.g) + '</b>' : ''}<i>${esc(s.n)} ${s.a}</i></span>`).join('');
      const tags = (t.fresh ? '<span class="tg fresh">剛繳款</span>' : '') + (t.low ? '<span class="tg low" title="繳款時股價 20 元以下、市值 20 億以下，私募金額超過市值 3 成">銅板重注</span>' : '') + (t.selling ? '<span class="tg sell" title="最近 3 個申報月家族合計淨賣">家族在賣</span>' : '');
      h += `<tr data-c="${esc(t.c)}" data-a="${esc(t.ann_d || '')}" data-b="${esc(t.pay || '')}"><td class="l"><span class="cd">${esc(t.c)}</span><span class="nm">${esc(t.n)}</span></td>
<td class="an">${esc(md(t.ann_d))}</td><td>${esc(md(t.pay))}</td><td title="原始私募價 ${t.ppx_raw}">${t.ppx}</td><td>${t.now}</td><td class="${cls(t.vs)}">${sg(t.vs)}</td><td class="${cls(t.sa)}" title="${t.sa_day && t.sa_day !== t.ann_d ? '宣布日買不到，從 ' + esc(t.sa_day) + ' 收盤算' : '從宣布日（董事會通過日）收盤算'}（還原價）">${sg(t.sa)}</td><td class="${cls(t.sp)}" title="${t.sp_day && t.sp_day !== t.pay ? '繳款日買不到，從 ' + esc(t.sp_day) + ' 收盤算' : '從繳款日收盤算'}（還原價）">${sg(t.sp)}</td>
<td class="l who">${who}</td><td>${t.ratio == null ? '—' : t.ratio.toFixed(0) + '%'}</td>
<td class="${t.fam >= 50 ? 'g' : t.fam < 0 ? 'd' : 'z'}" title="繳款前 6 個月到 ${D.ins_month} 申報，家族在集中市場淨買">${t.fam ? (t.fam > 0 ? '+' : '') + t.fam.toLocaleString() + '張' : '—'}</td>
<td class="l">${tags}</td></tr>`;
    }
    if (!L.length) h += `<tr><td colspan="12" class="l z">這個篩選沒有符合的</td></tr>`;
    h += '</tbody></table>';
    el.insertAdjacentHTML('beforeend', h);
    el.querySelectorAll('.bar button').forEach(b => b.onclick = () => { F = b.dataset.f; try { localStorage.setItem('pp_f', F) } catch (e) { } render(el) });
  }

  function render(el) {
    el.innerHTML = `<div class="sm" style="margin:2px 2px 0">資料日 ${esc(D.updated)}｜內部人申報到 ${String(D.ins_month).slice(0, 4)}/${String(D.ins_month).slice(4)}</div>`;
    upcoming(el); tracked(el);
    el.insertAdjacentHTML('beforeend', `<p class="note" data-fold>
<b>怎麼用：</b>自家人案（董事長、家人、自家公司認購）在繳款日附近進場，看「剛繳款」暗金標；集團案（上市櫃公司認購或入主）在宣布日進場，看「剛公告」，繳款後常常已經漲完。已經漲 50% 的不追。都是小部位、抱 1～3 年，家族淨買暗金色的優先，出現「家族在賣」就留意。
<b>名單：</b>公開資訊觀測站私募資料查詢的普通股私募，近 3 年繳款、認購人有自家人才列：申報表關係欄寫董事長、董監、經理人、大股東、法人股東、關係人；或法人應募人在經濟部商工登記的負責人、董監，名字對上這檔的內部人（申報表寫「無關係」也算，例如 4979 華星光 2021 年的誼虹科技＝董事長簡惠敏的公司）。外人認購的不列。商工登記是現在的登記，不是當年。
<b>家族淨買：</b>內部人申報裡這些自家人（含配偶、未成年子女、利用他人名義）加上自家公司，從繳款前 6 個月到最新申報月，在集中市場的淨買張數；≥50 張顯示暗金色。最近 3 個申報月合計淨賣就標「家族在賣」。內部人申報是每月一次、次月 15 日前公布，會晚一個多月。
<b>盤中：</b>現價、離私募價、宣布日至今、繳款日至今跟著即時報價（約 15 秒一次），家族淨買、申報還是盤後的。<b>私募價：</b>換成還原價（除權息、減資、變更面額），滑鼠停在數字上看原始私募價。<b>宣布日、宣布日至今：</b>宣布日是董事會通過私募的日子，暗藍是有繳款的、暗紫是還沒繳款的，和潛龍鏡 K 線上的標記同色；宣布日至今是從那天收盤買到現在的報酬（還原價），和繳款日至今並排對照。<b>繳款日至今：</b>從繳款日收盤買到現在的報酬（還原價）；繳款日一字鎖漲停買不到，就從第一個買得到的日子算。
<b>回測（2017 起、一字漲停買不到就順延、還原價）：</b>自家人認購＋家族在市場淨買 50 張以上，申報公布後買進：3 年內曾翻倍 66%、抱 3 年中位 +40%、勝率 69%（42 筆），但抱 1 年勝率不到五成；自家人認購不管家族有沒有買，抱 3 年勝率 61%；外人認購 49%。對照：2017 年後隨便一檔 20 元以下的股票，抱 3 年勝率 75%。銅板重注（繳款時股價 <20、市值 <20 億、金額 > 市值 30%，再加董事長認購）繳款日買：一年內翻倍 30%、抱 3 年勝率 69%；等創 100 日新高才買、漲 50% 才追都比較差。集團案（2017 起 176 筆）：宣布日買一年內翻倍 21%、抱 1 年勝率 56%；等到繳款日才買只剩 12%、41%。這是長線小部位，常常要等，成交量也小。
</p>`);
    el.querySelectorAll('tbody tr[data-c]').forEach(tr => tr.onclick = () => { location.href = tr.dataset.a ? './#' + tr.dataset.c + '@' + tr.dataset.a + '-' + (tr.dataset.b || D.run) : './#' + tr.dataset.c });
    bindSort(el);
  }

  async function show(el) {
    if (!document.getElementById('ppcss')) { const s = document.createElement('style'); s.id = 'ppcss'; s.textContent = css; document.head.appendChild(s) }
    el.innerHTML = '<div class="em">讀取私募資料中…</div>';
    let step = '讀取';
    try { const r = await fetch(RAW + '?t=' + Math.floor(Date.now() / 60000)); step = '解析 ' + r.status; D = await r.json(); step = '顯示'; el.classList.add('pp'); render(el); if (!el._lv) { el._lv = 1; liveLoop(el) } }
    catch (e) { el.innerHTML = '<div class="em">私募資料讀不到（' + esc(step) + '：' + esc(e && e.message) + '）</div>'; console.error(e) }
  }
  window.PPTrack = { show };
})();
