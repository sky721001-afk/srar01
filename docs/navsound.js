/* 切頁音效：選單換頁、頁內切換鈕（.tabs）會響一聲。選單列最右邊有小喇叭，點開可選聲音、靜音、調音量，
   設定存在 localStorage 的 navsnd（{s:聲音代號或 off, v:音量 0~100}），全站共用。聲音都是 Web Audio 即時合成，沒有音檔。
   以後要加新聲音：在下面 SOUNDS 多一行（代號、名字、合成函式），選單會自己多一項。盤中訊號的提示音在 leapalert.js，跟這支無關。 */
(function () {
  if (window.__navSound) return; window.__navSound = 1;
  var KEY = 'navsnd', AC = null, cfg = { s: 'bell', v: 40 };
  try { var o = JSON.parse(localStorage.getItem(KEY) || '{}'); if (o.s) cfg.s = o.s; if (o.v != null) cfg.v = +o.v; } catch (e) {}
  function save() { try { localStorage.setItem(KEY, JSON.stringify(cfg)); } catch (e) {} }
  function ac() { if (!AC) AC = new (window.AudioContext || window.webkitAudioContext)(); if (AC.state === 'suspended') AC.resume(); return AC; }
  function out(c, g) { var m = c.createGain(); m.gain.value = g * cfg.v / 100; m.connect(c.destination); return m; }
  function noise(c, sec) { var n = Math.floor(c.sampleRate * sec), b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0); for (var i = 0; i < n; i++) d[i] = Math.random() * 2 - 1; return b; }
  // 小金鈴：小鈴鐺的不諧和泛音，各自衰減，只響一下
  function bell(c) {
    var t = c.currentTime, o = out(c, .22), f = 1760, P = [[1, 1, .42], [2.32, .45, .24], [4.25, .22, .14], [6.8, .1, .08]];
    P.forEach(function (q) { var os = c.createOscillator(), g = c.createGain(); os.type = 'sine'; os.frequency.value = f * q[0];
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(q[1], t + .003); g.gain.exponentialRampToValueAtTime(.0005, t + q[2] * 1.15);
      os.connect(g); g.connect(o); os.start(t); os.stop(t + .5); });
    var cl = c.createBufferSource(); cl.buffer = noise(c, .02); var bp = c.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 6000; bp.Q.value = 2;
    var cg = c.createGain(); cg.gain.setValueAtTime(.12, t); cg.gain.exponentialRampToValueAtTime(.001, t + .015); cl.connect(bp); bp.connect(cg); cg.connect(o); cl.start(t);
  }
  // 翻竹簡：一陣輕輕的沙聲＋兩下竹片相碰
  function slip(c) {
    var t = c.currentTime, o = out(c, .5);
    var n = c.createBufferSource(); n.buffer = noise(c, .3); var bp = c.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = .9;
    bp.frequency.setValueAtTime(2200, t); bp.frequency.linearRampToValueAtTime(4200, t + .22);
    var g = c.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.7, t + .05); g.gain.exponentialRampToValueAtTime(.001, t + .26);
    n.connect(bp); bp.connect(g); g.connect(o); n.start(t);
    [[.035, 1500, 4], [.105, 1900, 3]].forEach(function (k) { var tt = t + k[0]; var s = c.createBufferSource(); s.buffer = noise(c, .04);
      var f = c.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = k[1]; f.Q.value = 6; var kg = c.createGain();
      kg.gain.setValueAtTime(k[2], tt); kg.gain.exponentialRampToValueAtTime(.001, tt + .035); s.connect(f); f.connect(kg); kg.connect(o); s.start(tt); });
  }
  var SOUNDS = [
    { k: 'bell', name: '小金鈴', fn: bell },
    { k: 'slip', name: '翻竹簡', fn: slip }
  ];
  function snd(k) { for (var i = 0; i < SOUNDS.length; i++) if (SOUNDS[i].k === k) return SOUNDS[i]; return null; }
  if (cfg.s !== 'off' && !snd(cfg.s)) cfg.s = SOUNDS[0].k;
  var cur = cfg.s === 'off' ? SOUNDS[0].k : cfg.s;
  function play(k) { if (!k && cfg.s === 'off') return; try { snd(k || cur).fn(ac()); } catch (e) {} }

  function init() {
    var nav = document.querySelector('.nav'); if (!nav || document.getElementById('nsSpk')) return;
    var st = document.createElement('style');
    st.textContent = '.nsw{position:relative;align-self:center;display:inline-flex;margin-left:2px}' +
      '.nsw .nsb{width:30px;height:30px;border-radius:50%;border:1px solid var(--line,#262c35);background:transparent;color:var(--mute,#8a93a0);display:grid;place-items:center;cursor:pointer;padding:0}' +
      '.nsw .nsb:hover{color:var(--ink,#e8ebef);border-color:#3a424d}.nsw .nsb svg{width:17px;height:17px}' +
      '.nsw .nsb .x{opacity:0}.nsw .nsb.off .w{opacity:0}.nsw .nsb.off .x{opacity:1}.nsw .nsb.off{color:#5d6672}' +
      '.nsm{position:absolute;right:0;top:36px;z-index:60;width:168px;background:#12161b;border:1px solid #333b45;border-radius:10px;padding:6px;box-shadow:0 8px 24px rgba(0,0,0,.5);font:14px/1.5 "Noto Sans TC","Microsoft JhengHei",system-ui,sans-serif}' +
      '.nsm .t{font-size:12px;color:#5d6672;padding:2px 8px 4px;letter-spacing:.06em}' +
      '.nsm button{display:flex;align-items:center;gap:6px;width:100%;font:inherit;text-align:left;background:transparent;border:0;border-radius:7px;color:var(--mute,#8a93a0);padding:5px 8px;cursor:pointer}' +
      '.nsm button:hover{color:var(--ink,#e8ebef);background:#1b2027}.nsm button i{font-style:normal;width:1em;color:var(--gold,#f3c35b);visibility:hidden}' +
      '.nsm button.on{color:var(--gold,#f3c35b)}.nsm button.on i{visibility:visible}' +
      '.nsm .v{display:flex;align-items:center;gap:6px;border-top:1px solid var(--line,#262c35);margin-top:4px;padding:8px 8px 3px;font-size:12.5px;color:var(--mute,#8a93a0)}' +
      '.nav.nsTight{gap:3px}.nav.nsTight a{padding-left:7px;padding-right:7px}' +
      '.nsm .v span{flex:none;white-space:nowrap}.nsm .v input{width:84px;flex:1;accent-color:#b8913c}.nsm .v b{font-weight:400;font-variant-numeric:tabular-nums;width:2em;text-align:right}';
    document.head.appendChild(st);
    var w = document.createElement('span'); w.className = 'nsw';
    w.innerHTML = '<button class="nsb" id="nsSpk" aria-label="切頁音效設定" aria-haspopup="true" aria-expanded="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path class="w" d="M15.5 9a4 4 0 0 1 0 6"/><path class="w" d="M18 6.5a7.5 7.5 0 0 1 0 11"/><path class="x" d="M16 9.5l5 5M21 9.5l-5 5"/></svg></button>' +
      '<div class="nsm" hidden><div class="t">切頁音效</div>' + SOUNDS.map(function (x) { return '<button data-s="' + x.k + '"><i>✓</i>' + x.name + '</button>'; }).join('') +
      '<button data-s="off"><i>✓</i>靜音</button><div class="v"><span>音量</span><input type="range" min="0" max="100" aria-label="音量"><b></b></div></div>';
    nav.appendChild(w);
    var spk = w.querySelector('.nsb'), m = w.querySelector('.nsm'), vr = m.querySelector('input'), vb = m.querySelector('.v b');
    function sync() {
      [].forEach.call(m.querySelectorAll('button'), function (b) { b.classList.toggle('on', b.dataset.s === cfg.s); });
      spk.classList.toggle('off', cfg.s === 'off'); spk.title = cfg.s === 'off' ? '切頁音效：靜音' : '切頁音效：' + snd(cur).name;
      vr.value = cfg.v; vb.textContent = cfg.v;
    }
    function menu(op) { m.hidden = !op; spk.setAttribute('aria-expanded', op ? 'true' : 'false'); }
    spk.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); menu(m.hidden); });
    m.addEventListener('click', function (e) { e.stopPropagation(); var b = e.target.closest('button'); if (!b) return;
      cfg.s = b.dataset.s; if (cfg.s !== 'off') { cur = cfg.s; play(cur); } save(); sync(); });
    vr.addEventListener('input', function () { cfg.v = +vr.value; vb.textContent = cfg.v; save(); });
    vr.addEventListener('change', function () { if (cfg.s !== 'off') play(cur); });
    document.addEventListener('click', function () { menu(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') menu(false); });
    sync();
    // 選單列剛好塞滿的頁（例如潛龍鏡）：加了小喇叭會擠歪，就先把每個選單鈕左右各縮 1px；還是擠不下，就把小喇叭移到選單列前面那格（潛龍鏡是最上面那排的最右邊）
    function off() {
      var a = nav.querySelectorAll('a'), last = a[a.length - 1]; if (!last) return false;
      var r = spk.getBoundingClientRect(), l = last.getBoundingClientRect();
      return Math.abs((r.top + r.bottom) / 2 - (l.top + l.bottom) / 2) > 6 || r.right > document.documentElement.clientWidth;
    }
    function fit() {
      if (w.parentNode !== nav) return;
      nav.classList.remove('nsTight');
      if (!off()) return;
      nav.classList.add('nsTight');
      if (!off()) return;
      nav.classList.remove('nsTight'); nav.parentNode.insertBefore(w, nav);
    }
    var ft; function later() { clearTimeout(ft); ft = setTimeout(fit, 120); }
    fit(); addEventListener('resize', later); addEventListener('load', later);
    // 有些頁的上方列會等資料載入後才排好（潛龍鏡的最近查詢），排版變了就再檢查一次
    if (window.ResizeObserver) { var ro = new ResizeObserver(later); ro.observe(nav); if (nav.parentNode) ro.observe(nav.parentNode); }
  }

  // 換頁：先響一聲，稍等一下再走（舊頁一關聲音就斷）；頁內切換鈕：直接響
  document.addEventListener('click', function (e) {
    if (cfg.s === 'off' || e.defaultPrevented || e.button !== 0) return;
    var a = e.target.closest && e.target.closest('.nav a[href], .tabs a[href]');
    if (a) {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || (a.target && a.target !== '_self')) return;
      var u = new URL(a.getAttribute('href'), location.href);
      if (u.origin !== location.origin || (u.pathname === location.pathname && u.search === location.search)) return;
      e.preventDefault(); play(); setTimeout(function () { location.href = u.href; }, 110);
      return;
    }
    var b = e.target.closest && e.target.closest('.tabs button');
    if (b && !b.classList.contains('on')) play();
  }, true);

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();

/* 中文輸入法（注音、倉頡…）組字中不要觸發搜尋：組字時的 input 事件全站擋掉，選字完成（compositionend）再補一次 input。
   12-29：績效王分點搜尋打「ㄨㄛˇ」時整張表被清空、輸入框被重畫，字打不出來。所有頁都有載這支，所以放這裡。 */
(function () {
  if (window.__imeGuard) return; window.__imeGuard = 1;
  var isText = function (t) { return t && t.tagName === 'INPUT' && /^(search|text|)$/i.test(t.type || '') || (t && t.tagName === 'TEXTAREA'); };
  window.addEventListener('input', function (e) {
    if (e.isComposing && isText(e.target)) e.stopImmediatePropagation();
  }, true);
  window.addEventListener('compositionend', function (e) {
    var t = e.target; if (!isText(t)) return;
    setTimeout(function () { if (document.body.contains(t)) t.dispatchEvent(new Event('input', { bubbles: true })); }, 0);
  }, true);
})();
