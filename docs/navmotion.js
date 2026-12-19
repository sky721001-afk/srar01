/* 選單圖示小動畫：只有目前這頁（金色那個）的圖示會動，
   打開頁面先動一次，之後每 20 秒一次，其餘時間靜止。每個圖示有自己的動作；系統設定「減少動態效果」時不動；分頁在背景時暫停。 */
(function () {
  if (window.__navMotion) return; window.__navMotion = 1;
  var rm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)');
  var demo = /[?&]motion=demo/.test(location.search);
  var EVERY = demo ? 5000 : 20000;   // 一輪的間隔
  var STEP = 260;                    // 相鄰圖示錯開的毫秒
  var css = [
    '.nav a .ni{--nf:grayscale(1) brightness(.8) contrast(1.05);filter:var(--nf);will-change:transform}',
    '.nav a:hover .ni,.nav a.on .ni{--nf:drop-shadow(0 0 3px rgba(245,176,65,.55))}',
    '.nav a .ni.nm-flip{transform:rotate(180deg)}',
    /* 潛龍鏡：雷達掃一圈 */
    '@keyframes nm-lens{0%{transform:rotate(0)}100%{transform:rotate(360deg)}}',
    '.nm-go.nm-lens{animation:nm-lens 1.3s cubic-bezier(.45,0,.25,1)}',
    /* CB：鏈條輕晃 */
    '@keyframes nm-cb{0%,100%{transform:rotate(0)}25%{transform:rotate(-14deg)}55%{transform:rotate(9deg)}80%{transform:rotate(-3deg)}}',
    '.nm-go.nm-cb{animation:nm-cb .9s ease-in-out}',
    /* 飛龍策：翅膀拍一下 */
    '@keyframes nm-wing{0%,100%{transform:none}30%{transform:translateY(-2px) scaleY(.72) skewX(-6deg)}60%{transform:translateY(-1px) scaleY(1.08)}}',
    '.nm-go.nm-wing{transform-origin:20% 90%;animation:nm-wing .9s ease-in-out}',
    /* 相對強勢：箭頭往右上衝 */
    '@keyframes nm-rs{0%,100%{transform:none;opacity:1}40%{transform:translate(3px,-3px);opacity:.55}41%{transform:translate(-2px,2px);opacity:.3}75%{transform:none;opacity:1}}',
    '.nm-go.nm-rs{animation:nm-rs .9s ease-out}',
    /* 金翠榜：皇冠閃一下 */
    '@keyframes nm-zl{0%,100%{transform:none;filter:var(--nf)}40%{transform:scale(1.12);filter:var(--nf) brightness(1.75)}}',
    '.nm-go.nm-zl{animation:nm-zl 1s ease-in-out}',
    /* 題材表：格子跳一下 */
    '@keyframes nm-th{0%,100%{transform:none}35%{transform:scale(.84)}65%{transform:scale(1.08)}}',
    '.nm-go.nm-th{animation:nm-th .75s ease-in-out}',
    /* 美股：旗子飄 */
    '@keyframes nm-us{0%,100%{transform:none}25%{transform:skewY(-9deg) scaleX(.94)}55%{transform:skewY(6deg)}80%{transform:skewY(-2deg)}}',
    '.nm-go.nm-us{transform-origin:0 50%;animation:nm-us 1.1s ease-in-out}',
    /* 處置：沙漏翻面（翻完就停在新的那面） */
    '@keyframes nm-disp{0%{transform:rotate(0)}100%{transform:rotate(180deg)}}',
    '@keyframes nm-disp2{0%{transform:rotate(180deg)}100%{transform:rotate(360deg)}}',
    '.nm-go.nm-disp{animation:nm-disp .8s cubic-bezier(.5,0,.3,1.2)}',
    '.nm-go.nm-disp.nm-flip{animation-name:nm-disp2}',
    /* 或躍在淵：魚躍出水再落回 */
    '@keyframes nm-leap{0%,100%{transform:none}40%{transform:translate(1px,-5px) rotate(-16deg)}70%{transform:translate(2px,-1px) rotate(8deg)}}',
    '.nm-go.nm-leap{animation:nm-leap .95s ease-in-out}',
    /* 大人蹤：腳印踩兩步 */
    '@keyframes nm-foot{0%,100%{transform:none}20%{transform:translate(1px,-2px) rotate(-6deg)}40%{transform:translate(1.5px,0)}60%{transform:translate(2.5px,-2px) rotate(6deg)}80%{transform:translate(2px,0)}}',
    '.nm-go.nm-foot{animation:nm-foot 1s ease-in-out}'
  ].join('\n');
  var map = { lens: 'lens', cb: 'cb', wing: 'wing', fly: 'wing', rs: 'rs', zl: 'zl', crown: 'zl',
    themes: 'th', us: 'us', disp: 'disp', leap: 'leap', foot: 'foot' };
  function kind(img) {
    var m = (img.getAttribute('src') || '').match(/ic_([a-z]+)\.png/);
    return m && map[m[1]];
  }
  function icons() {
    return Array.prototype.slice.call(document.querySelectorAll('.nav a.on .ni')).filter(kind);
  }
  function play(img, k) {
    img.classList.add('nm-' + k, 'nm-go');
    img.addEventListener('animationend', function done() {
      img.removeEventListener('animationend', done);
      img.classList.remove('nm-go');
      if (k === 'disp') img.classList.toggle('nm-flip');
    });
  }
  function wave() {
    if (document.hidden || (rm && rm.matches)) return;
    icons().forEach(function (img, i) {
      setTimeout(function () { play(img, kind(img)); }, i * STEP);
    });
  }
  function start() {
    var s = document.createElement('style'); s.textContent = css; document.head.appendChild(s);
    setTimeout(wave, 700);   // 一打開頁面先動一輪
    setInterval(wave, EVERY);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
