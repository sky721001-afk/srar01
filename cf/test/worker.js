// 試搬測試用：只轉出私人資料倉庫裡 data/_test/ 的假檔，測暫存（cache）有沒有效
const REPO = 'newstar721021-spec/srar-data';
const ALLOW = 'data/_test/';
export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const path = url.pathname.replace(/^\/+/, '');
    if (!path.startsWith(ALLOW) || path.includes('..')) return new Response('not found', { status: 404 });
    const cache = caches.default;
    const key = new Request(url.origin + '/' + path);
    let hit = await cache.match(key);
    if (hit) { const r = new Response(hit.body, hit); r.headers.set('x-srar-cache', 'HIT'); return r; }
    const gh = await fetch(`https://api.github.com/repos/${REPO}/contents/${path}`, {
      headers: { Authorization: `Bearer ${env.DATA_TOKEN}`, Accept: 'application/vnd.github.raw', 'User-Agent': 'srar-worker' },
    });
    const body = await gh.arrayBuffer();
    const res = new Response(body, { status: gh.status, headers: { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'public, max-age=600' } });
    res.headers.set('x-srar-cache', 'MISS');
    res.headers.set('x-srar-gh-status', String(gh.status));
    res.headers.set('x-srar-gh-remaining', gh.headers.get('x-ratelimit-remaining') || '');
    res.headers.set('x-srar-gh-limit', gh.headers.get('x-ratelimit-limit') || '');
    if (gh.ok) ctx.waitUntil(cache.put(key, res.clone()));
    return res;
  },
};
