// 盤中報價來源：RTD 為主，鉅亨為備援。各頁共用。
// RTD：使用者電腦上的 Excel 每 1～3 秒把元大 RTD 報價送到雲端即時資料庫 /live，網頁用串流即時收。
// Excel 沒開（心跳超過 RTD_TIMEOUT 秒沒更新）就自動改用鉅亨。
const LiveFeed = (() => {
  const CNYES = "https://ws.api.cnyes.com/ws/api/v1/quote/quotes/";
  const RTD_URL = "https://srar01-live-default-rtdb.asia-southeast1.firebasedatabase.app/live";
  const RTD_TIMEOUT = 15;        // RTD 心跳超過幾秒沒更新就切備援
  const FREEZE = 60;             // 盤中最新成交時間落後幾秒算鉅亨卡住
  const test = new URLSearchParams(location.search).get("test");   // freeze：模擬鉅亨卡住；nortd：不連 RTD

  const latest = {};             // 鉅亨：每檔只留最新一筆
  let stale = 0, seen = 0;
  const st = {source: "備援", rtd: "連線中", frozen: false, last: 0, lag: null, rtdAge: null, rtdRows: 0};

  function keep(d) {
    seen++;
    const o = latest[d.c];
    if (o && (d.t < o.t || (d.t === o.t && (d.v ?? 0) < (o.v ?? 0)))) { stale++; return o; }
    latest[d.c] = d; return d;
  }

  // 台北時間的盤中判斷（平日 09:00–13:30）
  function tpe() {
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-US", {timeZone: "Asia/Taipei", hour12: false,
      weekday: "short", hour: "2-digit", minute: "2-digit"}).formatToParts(new Date()).map(x => [x.type, x.value]));
    return {wd: p.weekday, m: (+p.hour % 24) * 60 + +p.minute};
  }
  function inSession() {
    const {wd, m} = tpe();
    return !["Sat", "Sun"].includes(wd) && m >= 9 * 60 + 1 && m <= 13 * 60 + 30;
  }

  // ---------- RTD（雲端即時資料庫串流） ----------
  const rtd = {hb: {}, stk: {}, idx: {}, cb: {}};
  let hbSeen = 0;                // 本機收到心跳變動的時間（ms），避免電腦時鐘不準
  let es = null, retry = 0;
  const subs = [];               // 有新報價寫進來就通知頁面（不用等下一輪計時器）
  function onChange(fn) { subs.push(fn); }

  function setAt(parts, val) {
    if (!parts.length) { rtd.hb = val?.hb || {}; rtd.stk = val?.stk || {}; rtd.idx = val?.idx || {}; rtd.cb = val?.cb || {}; return; }   // 12/22 cb：CB 盤中報價（cb_relay.py，Yahoo 約 20 秒一輪）
    let o = rtd;
    for (let i = 0; i < parts.length - 1; i++) {
      if (o[parts[i]] == null || typeof o[parts[i]] !== "object") o[parts[i]] = {};
      o = o[parts[i]];
    }
    const k = parts[parts.length - 1];
    if (val == null) delete o[k]; else o[k] = val;
  }
  function onData(ev, patch) {
    let m; try { m = JSON.parse(ev.data); } catch { return; }
    if (!m || typeof m.path !== "string") return;
    const base = m.path.split("/").filter(Boolean);
    const before = rtd.hb.rtd;
    if (patch && m.data && typeof m.data === "object") {
      for (const k in m.data) setAt(base.concat(k.split("/").filter(Boolean)), m.data[k]);
    } else setAt(base, m.data);
    if (rtd.hb.rtd && rtd.hb.rtd !== before) {
      // 第一次載入用伺服器時間判斷（Excel 沒開時心跳很舊）；之後用本機收到的時間，避免電腦時鐘不準
      hbSeen = before == null ? Math.min(Date.now(), rtd.hb.rtd) : Date.now();
    }
    for (const f of subs) { try { f(); } catch {} }
  }
  function connect() {
    if (test === "nortd" || typeof EventSource === "undefined") { st.rtd = "未啟用"; return; }
    es = new EventSource(RTD_URL + ".json");
    es.addEventListener("put", e => { retry = 0; onData(e, false); });
    es.addEventListener("patch", e => onData(e, true));
    es.addEventListener("cancel", () => { st.rtd = "讀取被拒"; es.close(); });
    es.onerror = () => {
      st.rtd = "連線中斷";
      if (es.readyState === 2) { es.close(); setTimeout(connect, Math.min(30000, 2000 * ++retry)); }
    };
  }
  connect();

  function rtdAlive() {
    if (!rtd.hb.rtd || !hbSeen) return false;
    st.rtdAge = (Date.now() - hbSeen) / 1000;
    return st.rtdAge <= RTD_TIMEOUT;
  }

  // RTD 一筆轉成和鉅亨一樣的格式；名稱、昨收、漲跌停沿用鉅亨抓過的那筆
  function fromRtd(c) {
    const r = rtd.stk[c]; if (!r) return null;
    const o = latest[c] || {};
    return {c, n: o.n, p: r.p ?? null, pc: r.c ?? null, v: r.tv ?? null, sv: r.v ?? null,
      t: Math.round((rtd.hb.rtd || 0) / 1000), y: o.y, up: o.up, dn: o.dn, src: "RTD"};
  }

  async function cnyes(codes) {
    const t = performance.now();
    const r = await fetch(CNYES + codes.map(c => `TWS:${c}:STOCK`).join(",") + "?column=K,E,KEY,M,AI&_=" + Date.now(), {cache: "no-store"});
    const j = await r.json();
    if (j.statusCode !== 200 || !Array.isArray(j.data)) throw new Error(`${j.statusCode} ${j.message || ""}`);
    return {ms: performance.now() - t, data: j.data.map(d => keep({c: String(d["200010"]), n: d["200009"], p: d["6"], pc: d["56"],
      v: d["200013"] ?? d["800001"], t: d["200007"], y: d["21"], up: d["75"], dn: d["76"], src: "鉅亨"}))};
  }

  // 取報價：RTD 有在送就用 RTD（RTD 沒有的代號才補鉅亨），否則全部走鉅亨
  let warm = false, missAt = 0;               // 鉅亨至少抓過一輪（拿名稱、漲跌停）
  async function quotes(codes) {
    if (rtdAlive()) {
      const t = performance.now(), got = [], miss = [];
      for (const c of codes) { const d = fromRtd(c); d && d.p != null ? got.push(d) : miss.push(c); }
      // RTD 沒有的少數代號：鉅亨每 15 秒補一次就好，其餘時間用上次抓到的，避免每次更新都等網路
      const now = Date.now();
      const need = !warm ? codes : (now - missAt > 15000 ? miss : []);
      if (need.length) { try { const r = await cnyes(need); if (!warm) warm = true; if (warm && need === miss) missAt = now; } catch {} }
      for (const c of miss) if (latest[c]) got.push(latest[c]);
      return {ms: performance.now() - t, data: got, src: "RTD"};
    }
    const r = await cnyes(codes); warm = true; r.src = "鉅亨"; return r;
  }

  // 每輪更新狀態：RTD 是否在送、鉅亨最新成交時間落後多少
  function check() {
    const alive = rtdAlive();
    st.source = alive ? "RTD" : "備援";
    st.rtdRows = rtd.hb.rtdRows || 0;
    if (alive) st.rtd = "送報價中";
    else if (st.rtd === "送報價中" || (rtd.hb.rtd && st.rtd === "連線中")) st.rtd = "Excel 沒在送";
    let last = 0;
    for (const c in latest) if (latest[c].t > last) last = latest[c].t;
    if (test === "freeze") last -= 300;
    const now = Date.now() / 1000;
    st.last = last;
    st.lag = last ? now - last : null;
    st.frozen = !alive && inSession() && last > 0 && st.lag > FREEZE;
    return st;
  }

  return {cnyes, quotes, onChange, keep, check, inSession, rtdAlive, status: () => st,
    staleRate: () => seen ? stale / seen : null, latest, rtd};
})();
