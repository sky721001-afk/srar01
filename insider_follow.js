/* 飛龍策「內部人」欄的金色：大人蹤評分「值得跟」（3 年、還原價，和大人蹤頁同一支 docs/insider_v3.js 算）
   而且近一年（最近 12 個申報月）淨買 10 張以上、還沒賣光（先買先賣配對後還有剩）的內部人。
   輸出 data/insider_follow.json：{"to":"11511","s":{代號:[[姓名, 分數, 近一年淨買張, 未實現%, 還抱著%], ...]}}
   用法：node insider_follow.js   （在 repo 根目錄跑；insider_web.py 之後） */
const fs = require('fs'), vm = require('vm'), path = require('path');
const SRC = 'data/insider_web', OUT = 'data/insider_follow.json', PER = 36;
const ctx = { window: {}, fetch: () => Promise.resolve(null), Map, Set, Math, Object, String, Number, Promise, encodeURIComponent, Date };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('docs/insider_v3.js', 'utf8'), ctx);
const Ins = ctx.window.Insider;
const idx = JSON.parse(fs.readFileSync(path.join(SRC, 'index.json'), 'utf8'));
const out = {}; let n = 0, ppl = 0;
for (const f of fs.readdirSync(SRC)) {
  if (!/^\w+\.json$/.test(f) || f === 'index.json') continue;
  const doc = JSON.parse(fs.readFileSync(path.join(SRC, f), 'utf8'));
  if (!doc.p || !doc.to) continue;
  const ms = Ins.months(doc, PER), y1 = new Set(Ins.months(doc, 12));
  const res = [];
  for (const s of Ins.people(doc, ms)) {
    if (!s.rating || s.rating.t !== '值得跟') continue;
    const net1 = s.months.filter(m => y1.has(m.ym)).reduce((t, m) => t + m.net, 0);
    if (!(net1 >= 10) || !(s.openPct > 0)) continue;   // 近一年至少淨買 10 張（和大人蹤「樣本太小」同一條線）
    res.push([s.name, s.score, Math.round(net1), s.unreal == null ? null : Math.round(s.unreal * 10) / 10, Math.round(s.openPct)]);
  }
  if (res.length) { out[doc.c] = res.sort((a, b) => b[1] - a[1]); n++; ppl += res.length; }
}
fs.writeFileSync(OUT, JSON.stringify({ to: idx.months[idx.months.length - 1], per: PER, s: out }));
console.log(`值得跟（近一年淨買、還抱著）：${n} 檔、${ppl} 人 → ${OUT}`);
