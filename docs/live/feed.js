// 盤中報價來源：RTD 為主，鉅亨為備援。各頁共用。
// RTD 尚未接上（要等雲端即時資料庫開通），目前一律走備援。
const LiveFeed = (() => {
  const CNYES = "https://ws.api.cnyes.com/ws/api/v1/quote/quotes/";
  const RTD_URL = null;          // 之後填入雲端即時資料庫的網址
  const RTD_TIMEOUT = 15;        // RTD 心跳超過幾秒沒更新就切備援
  const FREEZE = 60;             // 盤中最新成交時間落後幾秒算鉅亨卡住
  const test = new URLSearchParams(location.search).get("test");

  const latest = {};             // 每檔只留最新一筆
  let stale = 0, seen = 0;
  const st = {source: "備援", rtd: RTD_URL ? "等待中" : "尚未接上", frozen: false, last: 0, lag: null};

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

  async function cnyes(codes) {
    const t = performance.now();
    const r = await fetch(CNYES + codes.map(c => `TWS:${c}:STOCK`).join(",") + "?column=K,E,KEY,M,AI&_=" + Date.now(), {cache: "no-store"});
    const j = await r.json();
    if (j.statusCode !== 200 || !Array.isArray(j.data)) throw new Error(`${j.statusCode} ${j.message || ""}`);
    return {ms: performance.now() - t, data: j.data.map(d => keep({c: String(d["200010"]), n: d["200009"], p: d["6"], pc: d["56"],
      v: d["200013"] ?? d["800001"], t: d["200007"], y: d["21"], up: d["75"], dn: d["76"]}))};
  }

  // 每輪全市場掃完後更新狀態：最新成交時間落後太多就標成卡住
  function check() {
    let last = 0;
    for (const c in latest) if (latest[c].t > last) last = latest[c].t;
    if (test === "freeze") last -= 300;
    const now = Date.now() / 1000;
    st.last = last;
    st.lag = last ? now - last : null;
    st.frozen = inSession() && last > 0 && st.lag > FREEZE;
    return st;
  }

  return {cnyes, keep, check, inSession, status: () => st, staleRate: () => seen ? stale / seen : null, latest};
})();
