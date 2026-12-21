// 主力四週期都買超的小標示（全站共用）：主力 5、10、20、60 日都是買超，名字旁一個暗紅小階梯（四格由低到高）。
// 用法：Z4.ok([z5,z10,z20,z60]) 判斷；Z4.html() 回傳標示；不亮底、不搶眼（站規：長久看不刺眼）
(function(){
  const st=document.createElement('style');
  st.textContent='.z4{display:inline-flex;align-items:flex-end;gap:1.5px;height:11px;margin-left:6px;vertical-align:-1px;opacity:.8}'+
    '.z4 i{display:block;width:3px;border-radius:1px;background:#b9483f}.z4 i:nth-child(1){height:4px}.z4 i:nth-child(2){height:6px}.z4 i:nth-child(3){height:8.5px}.z4 i:nth-child(4){height:11px}';
  document.head.appendChild(st);
  window.Z4={
    ok:a=>Array.isArray(a)&&a.length===4&&a.every(v=>v!=null&&v>0),
    html:()=>'<span class="z4" title="主力 5、10、20、60 日都買超"><i></i><i></i><i></i><i></i></span>',
    map:{},   // 代號 → [主5,主10,主20,主60]（金翠榜讀到 zl_web.json 後填）
    tag:c=>window.Z4.ok(window.Z4.map[c])?window.Z4.html():''
  };
})();
