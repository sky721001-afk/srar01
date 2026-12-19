/* 說明收合：每頁下面的說明文字（p.note），和任何加了 data-fold 屬性的長說明（例如策略說明）前面加一顆小「說明」按鈕，預設收起，點開才看；字調成暗灰。
   開或關存在 localStorage 的 notefold（'1' = 打開），全站共用一個設定。
   之後 JS 動態加進來的說明（例如金翠榜的切換區）也會自動套上。處置頁有自己的「欄位說明」按鈕，不用這支。 */
(function () {
  if (window.__noteFold) return; window.__noteFold = 1;
  var KEY = 'notefold', open = false;
  try { open = localStorage.getItem(KEY) === '1'; } catch (e) {}
  var css = document.createElement('style');
  css.textContent =
    '.nfb{display:inline-flex;align-items:center;gap:5px;margin:18px 2px 0;padding:2px 11px 2px 10px;font:inherit;font-size:12px;' +
    'letter-spacing:.08em;color:#6b727c;background:transparent;border:1px solid #23282f;border-radius:12px;cursor:pointer;' +
    'transition:color .15s,border-color .15s,background .15s}' +
    '.nfb:focus{outline:none}.nfb:focus-visible{outline:1px solid #4a3f22;outline-offset:2px}' +
    '.nfb:hover{color:#c9a54e;border-color:#4a3f22}' +
    '.nfb i{display:inline-block;width:0;height:0;border-left:3.5px solid transparent;border-right:3.5px solid transparent;' +
    'border-top:4.5px solid currentColor;transition:transform .18s;opacity:.85}' +
    '.nfb.on{color:#6b727c}.nfb.on:hover{color:#c9a54e}.nfb.on i{transform:rotate(180deg)}' +
    '.nfb:has(+ .nfd:empty){display:none}' +
    '.nfd{color:#474d55!important;margin-top:8px!important}' +
    '.nfd b,.nfd span,.nfd a,.nfd i{filter:brightness(.55)}' +
    '.nfd.nfx{display:none!important}' +
    '.nfb.nfs{margin-top:8px}';
  document.head.appendChild(css);
  function paint() {
    var bs = document.querySelectorAll('.nfb');
    for (var i = 0; i < bs.length; i++) bs[i].classList.toggle('on', open);
    var ns = document.querySelectorAll('.nfd');
    for (var j = 0; j < ns.length; j++) ns[j].classList.toggle('nfx', !open);
  }
  function wrap() {
    var ns = document.querySelectorAll('p.note:not(.nfd),[data-fold]:not(.nfd)');
    for (var i = 0; i < ns.length; i++) {
      var n = ns[i], b = document.createElement('button');
      b.type = 'button'; b.className = n.hasAttribute('data-fold') ? 'nfb nfs' : 'nfb'; b.innerHTML = '說明<i></i>';
      b.onclick = function () { open = !open; try { localStorage.setItem(KEY, open ? '1' : '0'); } catch (e) {} paint(); };
      n.parentNode.insertBefore(b, n); n.classList.add('nfd');
    }
    if (ns.length) paint();
  }
  function start() {
    wrap();
    var t = 0;
    new MutationObserver(function () { if (!t) t = setTimeout(function () { t = 0; wrap(); }, 60); })
      .observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
