// 全站：請搜尋引擎不要收錄（每頁 head 也有這行；這裡補給之後新做、忘了加的頁面）
(function(){try{if(!document.querySelector('meta[name="robots"]')){const m=document.createElement('meta');m.name='robots';m.content='noindex, nofollow';document.head.appendChild(m);}}catch(e){}})();
// 或躍在淵：每一頁共用的盤中提示（聲音、頁面右下角小卡、桌面通知）
// 設定跟或躍在淵頁同一份（localStorage 的 leap_state：notify 盤中通知、weak 弱訊號也通知、vol 音量），一個開關管全站。
// 同一台電腦開好幾個分頁也只響一次：已通知過的存在 leap_sent_日期，用 Web Locks 排隊讀寫；
// 聲音只在「最後點過、正在看的那個分頁」響，其他分頁只跳小卡；全部分頁都在背景就由背景那頁響，並送桌面通知。
// 只在平日 09:00–13:35、收盤資料還是前一天、而且盤中通知有開的時候才抓資料。或躍在淵頁自己會算，交給它。
const LeapAlert = (() => {
  const BASE = "https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/";
  const LEAP = "leap.html";
  const ID = Math.random().toString(36).slice(2);
  const FORCE = new URLSearchParams(location.search).has("live");
  const DBG = new URLSearchParams(location.search).has("alertdebug");
  function dbg(t) { if (!DBG) return; let e = document.getElementById("la-dbg");
    if (!e) { e = document.createElement("div"); e.id = "la-dbg"; e.style.cssText = "position:fixed;left:10px;bottom:10px;z-index:9999;background:#111;color:#9f9;font:12px monospace;padding:6px 9px;border-radius:8px;max-width:60vw;white-space:pre-wrap"; document.body.appendChild(e); }
    e.textContent = (e.textContent.split("\n").slice(-7).join("\n") + "\n" + new Date().toISOString().slice(11, 19) + " " + t).trim(); }
  const CURVE = [[0,0],[5,.07],[15,.15],[30,.24],[60,.37],[90,.47],[120,.56],[150,.64],[180,.72],[210,.80],[240,.87],[265,.91],[270,1]];
  const PRE_FROM = 13 * 60 + 20, PRE_TO = 13 * 60 + 30;
  const ch = "BroadcastChannel" in window ? new BroadcastChannel("leap_alert") : null;
  let external = false, D = null, loading = null, bgLock = false, busy = false, lastRun = 0;

  const st = () => { try { return JSON.parse(localStorage.getItem("leap_state") || "{}"); } catch { return {}; } };
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  const f1 = v => v == null || isNaN(v) ? "" : Number(v).toFixed(1);
  function tpe() {
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hour12: false, weekday: "short"}).formatToParts(new Date()).map(x => [x.type, x.value]));
    return {d: `${p.year}/${p.month}/${p.day}`, m: (+p.hour % 24) * 60 + +p.minute, wd: p.weekday};
  }
  const dayOf = s => new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit"}).format(new Date(s * 1000)).replace(/-/g, "/");
  const frac = m => { if (m <= 0) return 0; if (m >= 270) return 1;
    for (let i = 1; i < CURVE.length; i++) { const [a, x] = CURVE[i - 1], [b, y] = CURVE[i]; if (m <= b) return x + (y - x) * (m - a) / (b - a); } return 1; };
  const lock = (name, fn) => navigator.locks ? navigator.locks.request(name, fn) : Promise.resolve().then(fn);

  // ---------- 聲音（自己合成，不用音檔） ----------
  let AC = null, MASTER = null;
  const vol = () => (st().vol ?? 70) / 100;
  function audio() {
    if (AC) return AC;
    AC = new (window.AudioContext || window.webkitAudioContext)();
    const comp = AC.createDynamicsCompressor(); comp.threshold.value = -14; comp.ratio.value = 4;
    MASTER = AC.createGain(); MASTER.gain.value = vol();
    const verb = AC.createConvolver(), len = AC.sampleRate * 2.2, ir = AC.createBuffer(2, len, AC.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3.2); }
    verb.buffer = ir; const wet = AC.createGain(); wet.gain.value = 0.22;
    MASTER.connect(comp); MASTER.connect(verb); verb.connect(wet).connect(comp); comp.connect(AC.destination);
    return AC;
  }
  function strike(t, f, parts, amp, opt = {}) {
    for (const [r, a, dec] of parts) {
      const o = AC.createOscillator(), g = AC.createGain(); o.type = opt.type || "sine";
      o.frequency.setValueAtTime(f * r, t);
      if (opt.bend) o.frequency.exponentialRampToValueAtTime(f * r * opt.bend, t + dec);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(amp * a, t + (opt.att || 0.004));
      g.gain.exponentialRampToValueAtTime(0.0001, t + dec);
      o.connect(g).connect(MASTER); o.start(t); o.stop(t + dec + 0.05);
    }
  }
  const BELL = [[1,1,1.2],[2.01,.42,.8],[2.76,.28,.55],[5.4,.12,.25],[8.93,.05,.12]];
  const SOUNDS = {
    // 強訊號：明亮上行的四音（D–F♯–A–D），最後一音拉長
    strong(t) { [1175, 1480, 1760, 2349].forEach((f, i) => strike(t + i * 0.095, f, i < 3 ? BELL.map(([r, a, d]) => [r, a, d * 0.6]) : BELL.map(([r, a, d]) => [r, a, d * 1.5]), 0.22)); },
    // 收盤前：雙響鐘「叮叮、叮叮」
    pre(t) { for (const [dt, f] of [[0, 784], [0.22, 784], [0.75, 988], [0.97, 988]]) strike(t + dt, f, [[1,1,1.6],[2,.5,1.1],[2.76,.32,.7],[3.0,.22,.6],[4.07,.12,.35],[6.2,.05,.18]], 0.26); },
    // 恐慌開始：低沉的鑼加一點低頻風聲
    panic(t) {
      strike(t, 92, [[1,1,3.6],[1.48,.55,3.0],[2.1,.42,2.4],[2.9,.3,1.8],[4.1,.18,1.2],[5.6,.08,.7]], 0.42, {att: 0.03, bend: 0.96});
      const n = AC.createBufferSource(), b = AC.createBuffer(1, AC.sampleRate * 2, AC.sampleRate), d = b.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
      const lp = AC.createBiquadFilter(), g = AC.createGain(); lp.type = "lowpass"; lp.frequency.value = 220; n.buffer = b;
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.18, t + 0.25); g.gain.exponentialRampToValueAtTime(0.0001, t + 1.9);
      n.connect(lp).connect(g).connect(MASTER); n.start(t); n.stop(t + 2);
    },
    // 弱訊號：輕輕一聲「咚」
    surge(t) { [587, 740, 988].forEach((f, i) => strike(t + i * 0.11, f, [[1,1,.5],[2.01,.3,.2],[3.9,.08,.07]], 0.2, {type: "triangle", att: 0.003})); },
    lag(t) { strike(t, 660, [[1,1,.45],[2.01,.3,.18],[3.9,.08,.06]], 0.2, {type: "triangle", att: 0.003}); strike(t + 0.16, 880, [[1,1,.6],[2.01,.3,.22],[3.9,.08,.08]], 0.2, {type: "triangle", att: 0.003}); },
    weak(t) { strike(t, 520, [[1,1,.32],[2.02,.25,.12],[3.9,.08,.05]], 0.2, {type: "triangle", att: 0.002}); },
  };
  // 回傳 true = 聲音有放出來；false = 瀏覽器擋住（這頁還沒點過）
  function play(kind) {
    try {
      audio(); if (AC.state === "suspended") AC.resume();
      MASTER.gain.setValueAtTime(vol(), AC.currentTime);
      (SOUNDS[kind] || SOUNDS.weak)(AC.currentTime + 0.03);
      return AC.state === "running";
    } catch (e) { console.warn(e); return false; }
  }
  // 點過頁面一次就先把聲音打開，之後通知才響得出來
  function unlock() { if (!st().notify) return; try { audio(); if (AC.state === "suspended") AC.resume(); } catch {} }
  addEventListener("pointerdown", unlock, {capture: true});
  addEventListener("keydown", unlock, {capture: true});

  // ---------- 右下角小卡 ----------
  function box() {
    let b = document.getElementById("la-toast");
    if (b) return b;
    const css = document.createElement("style");
    css.textContent = `
#la-toast{position:fixed;right:18px;bottom:18px;z-index:9999;display:flex;flex-direction:column;gap:8px;width:330px;max-width:calc(100vw - 36px);font-family:inherit}
#la-toast .la{position:relative;text-align:left;font-weight:400;background:#1b1414;border:1px solid #5a2a27;border-left:4px solid #e5484d;border-radius:12px;padding:10px 30px 10px 14px;
  color:#e6e8eb;font-size:13px;line-height:1.55;box-shadow:0 10px 28px rgba(0,0,0,.55);cursor:pointer;animation:la-in .25s ease-out}
#la-toast .la.pre{border-left-color:#d4a74a;border-color:#4d4128;background:#19170f}
#la-toast .la.lag{border-left-color:#4f8fb3;border-color:#2b3f4d;background:#131a20}
#la-toast .la.surge{border-left-color:#c27a3c;border-color:#4a3524;background:#1a1510}
#la-toast .la.weak{border-left-color:#5d6672;border-color:#333b45;background:#15191f}
#la-toast .la .la-h{display:block;font-weight:600;font-size:14px;margin-bottom:3px;color:#f2f3f5}
#la-toast .la .la-tg{font-size:11.5px;color:#9aa3ad;margin-bottom:2px;letter-spacing:.5px}
#la-toast .la .la-b{white-space:pre-line;color:#c9ced4}
#la-toast .la .la-mute{margin-top:5px;font-size:12px;color:#d4a74a}
#la-toast .la .la-x{position:absolute;right:8px;top:6px;color:#7d8690;font-size:16px;line-height:1;padding:2px 4px;border-radius:6px}
#la-toast .la .la-x:hover{color:#e6e8eb;background:#2a3038}
@keyframes la-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}`;
    document.head.appendChild(css);
    b = document.createElement("div"); b.id = "la-toast"; document.body.appendChild(b);
    return b;
  }
  function toast(msg, muted) {
    dbg("toast " + msg.title);
    const b = box(), d = document.createElement("div");
    d.className = "la" + (msg.kind === "weak" ? " weak" : msg.kind === "pre" ? " pre" : msg.kind === "lag" ? " lag" : msg.kind === "surge" ? " surge" : "");
    d.innerHTML = `<span class="la-x" title="關掉">×</span><div class="la-tg">${msg.kind === "lag" ? "或躍在淵・族群補漲" : msg.kind === "surge" ? "或躍在淵・產業急拉" : "或躍在淵"}</div><div class="la-h">${esc(msg.title)}</div><div class="la-b">${esc(msg.body)}</div>` +
      (muted ? `<div class="la-mute">這頁還沒點過，瀏覽器先擋了聲音；在頁面上點一下，之後就會響</div>` : "");
    d.querySelector(".la-x").addEventListener("click", e => { e.stopPropagation(); d.remove(); });
    d.addEventListener("click", () => { const to = msg.href || LEAP; if (!location.pathname.endsWith(to)) location.href = to; else d.remove(); });
    b.prepend(d);
    setTimeout(() => d.remove(), msg.kind === "weak" ? 15000 : msg.kind === "lag" || msg.kind === "surge" ? 60000 : msg.kind === "pre" ? 90000 : 45000);
    while (b.children.length > 4) b.lastChild.remove();
  }
  function desk(msg) {
    if (!("Notification" in window) || Notification.permission !== "granted") return;
    try {
      const n = new Notification(msg.title, {body: msg.body, tag: "leap-" + msg.key, requireInteraction: msg.kind !== "weak"});
      n.onclick = () => { window.focus(); n.close(); };
    } catch {}
  }

  // ---------- 誰來響：最後點過、正在看的分頁 ----------
  function beat() {
    if (document.visibilityState === "visible" && document.hasFocus())
      localStorage.setItem("leap_alert_front", JSON.stringify({id: ID, ts: Date.now()}));
  }
  function front() { try { const v = JSON.parse(localStorage.getItem("leap_alert_front") || "null"); return v && Date.now() - v.ts < 7000 ? v.id : null; } catch { return null; } }
  setInterval(beat, 3000); addEventListener("focus", beat); addEventListener("pointerdown", beat);
  document.addEventListener("visibilitychange", () => { beat(); if (document.visibilityState === "visible") kick(); });

  function show(msg, sound) {
    const ok = sound ? play(msg.kind) : true;
    if (document.visibilityState === "visible") toast(msg, sound && !ok);
    if (sound && (!ok || document.visibilityState !== "visible" || !document.hasFocus())) desk(msg);
  }
  // 自己算到的新通知：送給其他分頁，再決定自己要不要響
  function deliver(msg) {
    if (ch) ch.postMessage(msg);
    const f = front();
    dbg(`deliver ${msg.kind} front=${f === ID ? "me" : f || "none"} vis=${document.visibilityState} focus=${document.hasFocus()}`);
    if (!f || f === ID) show(msg, true);          // 沒有人在看（全在背景）或就是這頁：這頁響
    else if (document.visibilityState === "visible") toast(msg, false);   // 別頁在響，這頁只跳卡
  }
  if (ch) ch.onmessage = e => {
    const msg = e.data; if (!msg || !msg.title) return;
    if (front() === ID) show(msg, true);
    else if (document.visibilityState === "visible") toast(msg, false);
  };

  // ---------- 判斷要不要通知 ----------
  const dayKey = () => "leap_sent_" + tpe().d.replace(/\//g, "");
  function sent() { try { return new Set(JSON.parse(localStorage.getItem(dayKey()) || "[]")); } catch { return new Set(); } }
  function markSent(s) {
    localStorage.setItem(dayKey(), JSON.stringify([...s]));
    for (let i = localStorage.length - 1; i >= 0; i--) { const k = localStorage.key(i); if (k && k.startsWith("leap_sent_") && k !== dayKey()) localStorage.removeItem(k); }
  }
  // res = {params, panic, nl, nlp?, rule?, hits:[{c, px, bias, vr}], pre, nm(c)}；或躍在淵頁每輪也呼叫這個
  async function evaluate(res) {
    const S0 = st(); if (!S0.notify || !res || !res.params) return;
    const P = res.params, nm = res.nm || (c => c);
    // 創低看家數（rule "count"）或占比（rule "pct"：創低 ÷ 分母 den，分母＝有滿 100 日資料的普通股）
    const nlp = res.nlp != null ? res.nlp : (res.nl != null && P.den ? res.nl / P.den * 100 : null);
    const pct = P.rule === "pct" || res.rule === "pct";
    const nlOk = pct ? nlp != null && nlp >= P.nlp : res.nl != null && res.nl >= P.nl;
    const nlTxt = pct ? `新低占比 ${f1(nlp)}%（${res.nl} 家）` : `創低 ${res.nl} 家`;
    const strong = res.panic != null && res.panic >= P.panic && nlOk;
    const score = h => (h.bias <= P.deep) + (h.vr >= 3 && h.vr < 5);
    const line = (h, px) => `${score(h) ? "★ " : ""}${h.c} ${nm(h.c)}${px ? " " + Number(h.px).toFixed(2) : ""} 乖離 ${f1(h.bias)}% 量 ${f1(h.vr)}×`;
    const out = [];
    await lock("leap_alert_sent", () => {
      const S = sent();
      if (strong && !S.has("panic")) { S.add("panic");
        out.push({key: "panic", kind: "panic", title: `恐慌度 ${f1(res.panic)}%、${nlTxt}，兩個都到了`, body: "從現在起成立的訊號算強訊號"}); }
      const fresh = res.hits.filter(h => !S.has(h.c) && (strong || S0.weak));
      if (fresh.length) {
        fresh.forEach(h => S.add(h.c));
        fresh.sort((a, b) => score(b) - score(a) || a.bias - b.bias);
        out.push({key: "hit" + Date.now(), kind: strong ? "strong" : "weak", title: `${strong ? "強訊號" : "弱訊號"}：${fresh.length} 檔盤中成立`,
          body: fresh.slice(0, 6).map(h => line(h)).join("\n") + (fresh.length > 6 ? `\n…還有 ${fresh.length - 6} 檔` : "")});
      }
      if (res.pre && !S.has("pre")) {
        const list = res.hits.filter(() => strong || S0.weak).sort((a, b) => score(b) - score(a) || a.bias - b.bias);
        if (list.length) { S.add("pre");
          out.push({key: "pre", kind: "pre", title: `收盤前成立 ${list.length} 檔（${strong ? "強訊號" : "弱訊號"}）`,
            body: `恐慌度 ${f1(res.panic)}%・${nlTxt}\n` + list.slice(0, 8).map(h => line(h, true)).join("\n") + (list.length > 8 ? `\n…還有 ${list.length - 8} 檔` : "")}); }
      }
      if (out.length) markSent(S);
    });
    dbg(`evaluate out=${out.length}`);
    out.forEach((m, i) => setTimeout(() => { try { deliver(m); } catch (e) { console.warn(e); dbg("deliver error " + e.message); } }, i * 1800));
  }

  // ---------- 其他頁自己抓報價算 ----------
  function inWindow() {
    const t = tpe();
    return FORCE || (!["Sat", "Sun"].includes(t.wd) && t.m >= 9 * 60 && t.m <= 13 * 60 + 35);
  }
  function loadFeed() {
    if (typeof LiveFeed !== "undefined") return Promise.resolve();
    return loading || (loading = new Promise((ok, no) => {
      const s = document.createElement("script"); s.src = "live/feed.js"; s.onload = ok; s.onerror = no; document.head.appendChild(s);
    }));
  }
  async function data() {
    if (D) return D;
    const r = await fetch(BASE + "leap_live.json?t=" + Math.floor(Date.now() / 1800000), {cache: "no-cache"});
    if (!r.ok) throw r.status;
    return (D = await r.json());
  }
  async function tick() {
    dbg(`tick vis=${document.visibilityState} focus=${document.hasFocus()} ext=${external} busy=${busy} notify=${!!st().notify} win=${inWindow()} vis=${document.visibilityState} lock=${bgLock}`);
    if (external || busy || !st().notify || !inWindow()) return;
    if (document.visibilityState !== "visible" && !bgLock) return;   // 背景分頁只留一個在算
    busy = true;
    try {
      const d = await data(), t = tpe();
      if (!FORCE && d.date >= t.d) return;          // 今天收盤資料已經出來了
      dbg("data " + d.date); await loadFeed(); dbg("feed ok");
      const codes = Object.keys(d.live), all = [...new Set(codes.concat(Object.keys(d.lo || {})))], Q = {}, bs = [];
      for (let i = 0; i < all.length; i += 200) bs.push(all.slice(i, i + 200));
      await Promise.all(bs.map(b => LiveFeed.quotes(b).then(r => { for (const q of r.data) if (q && q.p != null) Q[q.c] = q; }).catch(() => {})));
      let newest = 0; for (const c in Q) if (Q[c].t > newest) newest = Q[c].t;
      dbg(`quotes ${Object.keys(Q).length} newest ${newest ? dayOf(newest) : "-"}`);
      if (!(Object.keys(Q).length > 100 && (FORCE || (newest && dayOf(newest) === t.d)))) return;
      let m = Math.max(0, Math.min(270, t.m - 9 * 60)); if (FORCE && (t.m < 9 * 60 || t.m > 13 * 60 + 30)) m = 270;   // ?live 測試：盤外當收盤算
      const f = frac(m), P = d.params;
      let n = 0, low = 0, nl = 0; const hits = [];
      for (const c of codes) {
        const q = Q[c]; if (!q || !(q.p > 0)) continue;
        const [pc, s19, v20] = d.live[c];
        if (pc && Math.abs(q.p / pc - 1) > 0.105) continue;
        const ma = (s19 + q.p) / 20, bias = (q.p / ma - 1) * 100, evr = f > 0 && v20 > 0 && q.v != null ? q.v / f / v20 : null;
        n++; if (bias <= P.panic_bias) low++;
        if (bias <= P.bias && evr != null && evr >= P.vr && (m >= 10 || FORCE)) hits.push({c, px: q.p, bias, vr: evr});
      }
      for (const c in d.lo) { const q = Q[c]; if (q && q.v > 0 && q.p > 0 && q.p <= d.lo[c] + 1e-9) nl++; }
      dbg(`n=${n} panic=${f1(n ? low / n * 100 : null)} nl=${nl} hits=${hits.length} sent=${[...sent()].length}`);
      if (!n) return;
      await evaluate({params: P, panic: low / n * 100, nl, hits, pre: t.m >= PRE_FROM && t.m < PRE_TO, nm: c => d.names[c] || c});
    } catch (e) { console.warn("LeapAlert", e); dbg("error " + (e && e.message || e)); }
    finally { busy = false; lastRun = Date.now(); }
  }

  // ---------- 族群補漲（12/22）：條件存在這台裝置的 lag_cond，或躍在淵頁和全站通知用同一份 ----------
  // 只有使用者在族群補漲頁打開過（lag_cond.alert 為 true）才算；跟「盤中通知」同一個總開關和音量。
  const LAG_DEF = {z: [0.5, null, null, null], bias: 0, vol: 500, top: 3, nolu: 1, alert: 1};
  function lagCond() {
    let c = null; try { c = JSON.parse(localStorage.getItem("lag_cond") || "null"); } catch {}
    return c ? Object.assign({}, LAG_DEF, c, {z: Array.isArray(c.z) && c.z.length === 4 ? c.z : LAG_DEF.z}) : null;
  }
  // recs[c] = {p, ch, hi, lu, bias, z:[5,10,20,60], vol}；分類用 lag_web.json 的 s[c][10]（細產業）、s[c][11]（題材）
  function lagCalc(LGD, recs, C) {
    const S = LGD.s, G = {};
    for (const c in recs) { const a = S[c], r = recs[c]; if (!a) continue;
      const ks = (a[10] ? [["產業", a[10]]] : []).concat((a[11] || []).map(t => ["題材", t]));
      for (const [k, n] of ks) { const g = G[k + "|" + n] || (G[k + "|" + n] = {k, n, hi: 0, lu: 0, s: 0, m: 0});
        if (r.hi) g.hi++; if (r.lu) g.lu++; if (r.ch != null) { g.s += r.ch; g.m++; } } }
    const top = [];
    for (const k of ["產業", "題材"]) Object.values(G).filter(g => g.k === k && g.hi > 0).map(g => Object.assign(g, {avg: g.m ? g.s / g.m : 0}))
      .sort((a, b) => b.hi - a.hi || b.lu - a.lu || b.avg - a.avg).slice(0, Math.max(1, Math.min(10, +C.top || 3))).forEach((g, i) => top.push(Object.assign(g, {rk: i + 1})));
    const hits = [];
    for (const c in recs) { const r = recs[c], a = S[c]; if (!a || r.bias == null) continue;
      if (C.nolu && r.lu) continue;
      if (C.bias != null && r.bias > C.bias) continue;
      if (C.vol != null && (a[8] || 0) < C.vol) continue;
      let ok = true; for (let i = 0; i < 4; i++) if (C.z[i] != null && !(r.z[i] != null && r.z[i] >= C.z[i])) { ok = false; break; }
      if (!ok) continue;
      const mine = top.filter(g => g.k === "產業" ? a[10] === g.n : (a[11] || []).includes(g.n)); if (!mine.length) continue;
      hits.push({c, n: a[0], px: r.p, chg: r.ch, bias: r.bias, z: r.z, g: mine.map(g => g.n).join("、")}); }
    hits.sort((x, y) => (y.z[0] ?? -1e9) - (x.z[0] ?? -1e9));
    return {top, hits};
  }
  // 盤中即時價 → recs（20MA = 前19日收盤合計＋現價）
  function lagRecs(LGD, Q) {
    const R = {};
    for (const c in LGD.s) { const a = LGD.s[c], q = Q[c]; if (!q || !(q.p > 0) || !(q.v > 0) || !a[1]) continue;
      const p = q.p, tk = x => x < 10 ? .01 : x < 50 ? .05 : x < 100 ? .1 : x < 500 ? .5 : x < 1000 ? 1 : 5, lim = Math.floor(a[1] * 1.1 / tk(a[1] * 1.1) + 1e-6) * tk(a[1] * 1.1);
      R[c] = {p, ch: q.pc != null ? q.pc : (p / a[1] - 1) * 100, hi: a[3] != null && p >= a[3] - 1e-9, lu: p >= lim - 1e-9,
        bias: a[2] != null ? (p / ((a[2] + p) / 20) - 1) * 100 : null, z: [a[4], a[5], a[6], a[7]]}; }
    return R;
  }
  const lagKey = () => "lag_sent_" + tpe().d;
  // 新成立：每檔每天一次，多個分頁只通知一次；或躍在淵頁每輪也呼叫這個
  async function lagEval(hits) {
    const C = lagCond(); if (!st().notify || !C || !C.alert || !hits || !hits.length) return;
    let fresh = [];
    await lock("leap_alert_sent", () => {
      let S; try { S = new Set(JSON.parse(localStorage.getItem(lagKey()) || "[]")); } catch { S = new Set(); }
      fresh = hits.filter(h => !S.has(h.c));
      if (fresh.length) { fresh.forEach(h => S.add(h.c)); localStorage.setItem(lagKey(), JSON.stringify([...S]));
        for (let i = localStorage.length - 1; i >= 0; i--) { const k = localStorage.key(i); if (k && k.startsWith("lag_sent_") && k !== lagKey()) localStorage.removeItem(k); } }
    });
    if (!fresh.length) return;
    const z = v => v == null ? "" : Number(v).toFixed(2);
    deliver({key: "lag" + Date.now(), kind: "lag", href: C.page || LEAP, title: `族群補漲：${fresh.length} 檔盤中成立`,
      body: fresh.slice(0, 6).map(h => `${h.c} ${h.n} ${Number(h.px).toFixed(2)} 乖離 ${f1(h.bias)}% 主5 ${z(h.z[0])}\n　${h.g}`).join("\n") + (fresh.length > 6 ? `\n…還有 ${fresh.length - 6} 檔` : "")});
  }
  let LGD = null, lagBusy = false, lagLoaded = 0;
  async function lagTick() {
    const C = lagCond(), t = tpe();
    if (external || lagBusy || !C || !C.alert || !st().notify || !inWindow()) return;
    if (document.visibilityState !== "visible" && !bgLock) return;
    const m = t.m - 9 * 60; if (m < 10 && !FORCE) return;   // 開盤 10 分鐘內不判斷（跟或躍在淵頁一樣）
    lagBusy = true;
    try {
      if (!LGD || Date.now() - lagLoaded > 1800000) { const r = await fetch(BASE + "lag_web.json?t=" + Math.floor(Date.now() / 1800000), {cache: "no-cache"}); if (!r.ok) throw r.status; LGD = await r.json(); lagLoaded = Date.now(); }
      if (!FORCE && LGD.date >= t.d) return;
      await loadFeed();
      const codes = Object.keys(LGD.s), Q = {}, bs = [];
      for (let i = 0; i < codes.length; i += 200) bs.push(codes.slice(i, i + 200));
      await Promise.all(bs.map(b => LiveFeed.quotes(b).then(r => { for (const q of r.data) if (q && q.p != null) Q[q.c] = q; }).catch(() => {})));
      let newest = 0; for (const c in Q) if (Q[c].t > newest) newest = Q[c].t;
      if (!(Object.keys(Q).length > 100 && (FORCE || (newest && dayOf(newest) === t.d)))) return;
      const r = lagCalc(LGD, lagRecs(LGD, Q), C);
      dbg(`lag top=${r.top.length} hits=${r.hits.length}`);
      await lagEval(r.hits);
    } catch (e) { console.warn("LeapAlert lag", e); dbg("lag error " + (e && e.message || e)); }
    finally { lagBusy = false; }
  }

  // ---------- 產業急拉（12/22 預覽）：細產業平均漲幅，X 分鐘內拉超過 Y%；條件存在 surge_cond ----------
  // 產業 = lag_web.json 的細產業（s[c][10]）；產業平均 = 有成交成分股漲幅的簡單平均。
  // 走勢記錄放 localStorage 的 surge_hist_日期（每 60 秒一筆每檔漲幅、留 65 分鐘），站上每一頁、每個分頁共用；
  // 開盤後或第一次打開，要記滿 X 分鐘才比得出來。同一產業一天只通知一次。
  const SURGE_DEF = {pct: 2, min: 10, n: 3, up: 50, alert: 1};
  function surgeCond() {
    let c = null; try { c = JSON.parse(localStorage.getItem("surge_cond") || "null"); } catch {}
    return c ? Object.assign({}, SURGE_DEF, c) : null;
  }
  let surgeBusy = false, surgeLast = null;
  async function lgdLoad() {
    if (!LGD || Date.now() - lagLoaded > 1800000) { const r = await fetch(BASE + "lag_web.json?t=" + Math.floor(Date.now() / 1800000), {cache: "no-cache"}); if (!r.ok) throw r.status; LGD = await r.json(); lagLoaded = Date.now(); }
    return LGD;
  }
  async function surgeRun(view) {
    const C = surgeCond(), t = tpe();
    if (!C || (!view && (!C.alert || !st().notify))) return null;
    if (!FORCE && !inWindow()) return null;
    if (!view && document.visibilityState !== "visible" && !bgLock) return null;
    if (surgeBusy) return surgeLast;
    surgeBusy = true;
    try {
      const L = await lgdLoad();
      if (!FORCE && L.date >= t.d) return null;
      await loadFeed();
      const Q = await quotesAll(L);
      let newest = 0; for (const c in Q) if (Q[c].t > newest) newest = Q[c].t;
      if (!(Object.keys(Q).length > 100 && (FORCE || (newest && dayOf(newest) === t.d)))) return null;
      const G = {};
      for (const c in L.s) { const a = L.s[c], q = Q[c], ind = a[10]; if (!ind || !q || !(q.p > 0) || !(q.v > 0) || !a[1]) continue;
        const ch = q.pc != null ? q.pc : (q.p / a[1] - 1) * 100; (G[ind] || (G[ind] = [])).push({c, n: a[0], p: q.p, ch}); }
      // 走勢記錄：每 60 秒存一次每檔漲幅（×100 整數，對齊 surge_codes 的順序），留 65 分鐘，全站共用
      const now = Date.now(), key = "surge_hist_" + t.d, ckey = "surge_codes_" + t.d;
      let CO = null; try { CO = JSON.parse(localStorage.getItem(ckey) || "null"); } catch {}
      if (!CO) { CO = Object.keys(L.s); try { localStorage.setItem(ckey, JSON.stringify(CO)); } catch {} }
      const chNow = {}; for (const k in G) for (const m of G[k]) chNow[m.c] = m.ch;
      let H = []; try { H = JSON.parse(localStorage.getItem(key) || "[]"); } catch {}
      if (!H.length || now - H[H.length - 1][0] >= 60000) {
        H.push([now, CO.map(c => chNow[c] == null ? null : Math.round(chNow[c] * 100))]); H = H.filter(h => now - h[0] <= 65 * 60000);
        try { localStorage.setItem(key, JSON.stringify(H)); } catch {}
        for (let i = localStorage.length - 1; i >= 0; i--) { const k = localStorage.key(i); if (k && (k.startsWith("surge_hist_") || k.startsWith("surge_codes_")) && k !== key && k !== ckey) localStorage.removeItem(k); }
      }
      const W = Math.max(1, +C.min || 10) * 60000;
      let base = null; for (const h of H) if (now - h[0] >= W) base = h;
      const have = H.length ? (now - H[0][0]) / 60000 : 0, idx = {}; CO.forEach((c, i) => idx[c] = i);
      // 產業這段拉了 = 成分股（兩個時間都有價）各自這段漲幅的平均（等權）；一起 = 這段有漲的檔數比例
      const list = Object.keys(G).filter(k => G[k].length >= (+C.n || 1)).map(k => {
        const now_ = G[k].reduce((x, y) => x + y.ch, 0) / G[k].length;
        let s = 0, m = 0, up = 0;
        if (base) for (const x of G[k]) { const v = base[1][idx[x.c]]; if (v == null) continue; const dd = x.ch - v / 100; s += dd; m++; if (dd > 0) up++; x.dd = dd; }
        return {k, m: G[k].length, now: now_, d: m ? s / m : null, up: m ? up / m * 100 : null}; });
      list.sort((a, b) => (b.d ?? -1e9) - (a.d ?? -1e9) || b.now - a.now);
      const hits = list.filter(x => x.d != null && x.d >= (+C.pct || 2) && x.up != null && x.up >= (+C.up || 0));
      if (C.alert && (t.m - 9 * 60 >= 1 || FORCE)) await surgeEval(hits, C);
      surgeLast = {t: now, have, ready: !!base, list, G, hits};
      return surgeLast;
    } catch (e) { console.warn("LeapAlert surge", e); dbg("surge error " + (e && e.message || e)); return surgeLast; }
    finally { surgeBusy = false; }
  }
  async function surgeEval(hits, C) {
    if (!st().notify || !hits || !hits.length) return;
    let fresh = [];
    const key = "surge_sent_" + tpe().d;
    await lock("leap_alert_sent", () => {
      let S; try { S = new Set(JSON.parse(localStorage.getItem(key) || "[]")); } catch { S = new Set(); }
      fresh = hits.filter(h => !S.has(h.k));
      if (fresh.length) { fresh.forEach(h => S.add(h.k)); localStorage.setItem(key, JSON.stringify([...S]));
        for (let i = localStorage.length - 1; i >= 0; i--) { const k = localStorage.key(i); if (k && k.startsWith("surge_sent_") && k !== key) localStorage.removeItem(k); } }
    });
    if (!fresh.length) return;
    const sg = v => (v > 0 ? "+" : "") + Number(v).toFixed(1);
    deliver({key: "surge" + Date.now(), kind: "surge", href: C.page || LEAP, title: `產業急拉：${fresh.map(h => h.k).join("、")}`,
      body: fresh.slice(0, 6).map(h => `${h.k}（${h.m} 檔）${C.min} 分鐘內平均拉 ${sg(h.d)}%，${Math.round(h.up)}% 的股票一起漲；今天平均 ${sg(h.now)}%`).join("\n")});
  }
  function testSurge() { deliver({key: "surgetest" + Date.now(), kind: "surge", href: (surgeCond() || {}).page || LEAP, title: "測試：產業急拉：散熱",
    body: "散熱（14 檔）10 分鐘內平均拉 +2.3%，79% 的股票一起漲；今天平均 +3.6%\n（這是測試，開著站上任何一頁都會像這樣跳出來）"}); }
  // 報價：族群補漲和產業急拉共用，4 秒內不重抓
  let QC = null;
  async function quotesAll(L) {
    if (QC && Date.now() - QC.ts < 4000) return QC.Q;
    const codes = Object.keys(L.s), Q = {}, bs = [];
    for (let i = 0; i < codes.length; i += 200) bs.push(codes.slice(i, i + 200));
    await Promise.all(bs.map(b => LiveFeed.quotes(b).then(r => { for (const q of r.data) if (q && q.p != null) Q[q.c] = q; }).catch(() => {})));
    QC = {ts: Date.now(), Q}; return Q;
  }
  function kick() { if (Date.now() - lastRun > 4000) tick(); }
  function start() {
    if (DBG && new URLSearchParams(location.search).has("alertreset")) { localStorage.removeItem(dayKey()); localStorage.removeItem(lagKey()); }
    if (external) return;
    if (navigator.locks) navigator.locks.request("leap_alert_bg", () => new Promise(() => { bgLock = true; }));
    else bgLock = true;
    let hooked = false;
    (function go() {
      tick().then(lagTick).then(() => surgeRun(false)).finally(() => {
        // 有 RTD 串流就跟著報價更新（背景分頁計時器會被瀏覽器放慢，串流事件不會）
        if (!hooked && typeof LiveFeed !== "undefined") { hooked = true; LiveFeed.onChange(() => { if (LiveFeed.rtdAlive() && Date.now() - lastRun > 5000) tick(); }); }
        const rtd = typeof LiveFeed !== "undefined" && LiveFeed.rtdAlive();
        setTimeout(go, !st().notify || !inWindow() ? 60000 : rtd ? 5000 : 15000);
      });
    })();
  }
  // 或躍在淵頁：它自己算，這裡不抓
  function own() { external = true; }
  function test() {
    deliver({key: "test" + Date.now(), kind: "strong", title: "測試：強訊號 2 檔盤中成立", body: "★ 8932 智通 乖離 -30.9% 量 3.2×\n6715 嘉基 乖離 -19.9% 量 2.6×\n（這是測試，開著站上任何一頁都會像這樣跳出來）"});
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => setTimeout(start, 1500));
  else setTimeout(start, 1500);
  function testLag() { deliver({key: "lagtest" + Date.now(), kind: "lag", href: (lagCond() || {}).page || LEAP, title: "測試：族群補漲 2 檔盤中成立", body: "2464 盟立 195.00 乖離 -0.4% 主5 7.04\n　自動化設備、機器人\n（這是測試，開著站上任何一頁都會像這樣跳出來）"}); }
  return {play, evaluate, own, test, unlock, lagCond, lagCalc, lagRecs, lagEval, testLag, LAG_DEF, surgeCond, surgeRun, testSurge, SURGE_DEF};
})();

// 選單圖示小動畫（只有目前這頁的圖示會動；打開先動一次，之後每 20 秒）
(function () {
  if (window.__navMotionLoad) return; window.__navMotionLoad = 1;
  var s = document.createElement("script"); s.src = "navmotion.js?v=3"; s.defer = true;
  (document.head || document.documentElement).appendChild(s);
})();
