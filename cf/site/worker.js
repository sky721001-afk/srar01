// 新網站：網頁從這個 Worker 的靜態檔出去；/data/* 帶金鑰去私人資料倉庫拿，放 Cloudflare 暫存。
// 門口由 Cloudflare Access 擋（只放使用者的信箱）。LOCK=1 時資料一律不給（門鎖還沒加上時用）。
const REPO = 'newstar721021-spec/srar-data';
const FRESH = 60;            // 一般檔：60 秒內直接用暫存；超過就問 GitHub 有沒有改（沒改不算次數）
const OLD_DAY = /^data\/branch\/\d{4}\/\d{4}\//;   // 過去日期的分點檔，不會再改，放久一點
const TYPES = { json: 'application/json; charset=utf-8', csv: 'text/csv; charset=utf-8', txt: 'text/plain; charset=utf-8' };

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (!url.pathname.startsWith('/data/')) return env.ASSETS.fetch(req);
    if (env.LOCK === '1') return new Response('資料還沒開放', { status: 403 });
    const path = decodeURIComponent(url.pathname.slice(1));
    if (path.includes('..')) return new Response('not found', { status: 404 });
    const cache = caches.default;
    const key = new Request(url.origin + '/' + encodeURI(path));
    const hit = await cache.match(key);
    const now = Date.now();
    const age = hit ? (now - Number(hit.headers.get('x-got') || 0)) / 1000 : Infinity;
    const today = new Date(now + 8 * 3600e3).toISOString().slice(0, 10).replace(/-/g, '');
    const m = path.match(/^data\/branch\/(\d{4})\/(\d{4})\//);
    const fresh = m && m[1] + m[2] < today ? 6 * 3600 : FRESH;
    if (hit && age < fresh) return out(hit, 'HIT');
    const h = { Authorization: `Bearer ${env.DATA_TOKEN}`, Accept: 'application/vnd.github.raw', 'User-Agent': 'srar-site' };
    if (hit && hit.headers.get('x-etag')) h['If-None-Match'] = hit.headers.get('x-etag');
    let gh;
    try { gh = await fetch(`https://api.github.com/repos/${REPO}/contents/${encodeURI(path)}`, { headers: h }); }
    catch (e) { return hit ? out(hit, 'STALE') : new Response('讀不到', { status: 502 }); }
    if (gh.status === 304 && hit) {
      const r = new Response(hit.body, hit);
      r.headers.set('x-got', String(now));
      ctx.waitUntil(cache.put(key, r.clone()));
      return out(r, 'REVALIDATED');
    }
    if (!gh.ok) {
      if (hit) return out(hit, 'STALE');
      return new Response(gh.status === 404 ? 'not found' : '讀不到', { status: gh.status === 404 ? 404 : 502 });
    }
    const ext = path.split('.').pop().toLowerCase();
    const r = new Response(gh.body, { status: 200, headers: {
      'content-type': TYPES[ext] || 'application/octet-stream',
      'cache-control': 'public, max-age=31536000',   // 給 Cloudflare 暫存用；瀏覽器那端在 out() 另外設
      'x-got': String(now), 'x-etag': gh.headers.get('etag') || '' } });
    ctx.waitUntil(cache.put(key, r.clone()));
    return out(r, 'MISS');
  },
};

function out(res, tag) {
  const r = new Response(res.body, res);
  r.headers.set('cache-control', 'private, no-cache');
  r.headers.set('x-srar-cache', tag);
  r.headers.delete('x-etag');
  return r;
}
