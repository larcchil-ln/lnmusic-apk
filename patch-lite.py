#!/usr/bin/env python3
"""LNMusic — mode ringan untuk APK. Jalankan SETELAH patch lain, SEBELUM minify:
    python3 ../patch-lite.py .
Semua HP : nav bawah & menu More solid dan ringan, gambar di-decode di latar, observer & sinkron cloud dihemat.
HP lemah (RAM <= 4 GB atau <= 4 core): tanpa animasi/bayangan/blur besar, hero tidak geser sendiri,
game baru dimuat saat tab Room/Game dibuka."""
import pathlib, sys

www = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project") / "www"

HEAD = r'''<style id="ln-lite-css">
/* hanya nav bawah & menu More yang dibuat solid tanpa blur; panel lain dibiarkan seperti aslinya */
html.ln-lite:root:root:root:root body :is(#ln-mnav,#ln-more,#ln-more-scrim){-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
html.ln-lite:root:root:root:root body #ln-more{background:#0e1011!important}
html.ln-lite:root:root:root:root body #ln-more-scrim{background:rgba(0,0,0,.72)!important}
html.ln-lite:root:root:root:root body #ln-mnav{background:#141918!important;box-shadow:none!important}
/* lebar tombol & label pindah seketika (animasi lebar = hitung ulang layout tiap frame); yang dianimasikan hanya transform/opacity */
html.ln-lite:root:root:root:root body #ln-mnav .mnav,html.ln-lite:root:root:root:root body #ln-mnav .mnav span{transition:none!important}
html.ln-lite:root:root:root:root body #ln-mnav .mnav::before{box-shadow:none!important;transition:transform .18s ease-out,opacity .18s ease-out!important;transition-duration:.18s!important}
html.ln-lite:root:root:root:root body #ln-mnav .mnav::after{display:none!important}
html.ln-low:root:root:root *:not(.animate-spin),html.ln-low:root:root:root *::before,html.ln-low:root:root:root *::after{animation-iteration-count:1!important;animation-duration:.01s!important;transition-duration:0s!important;box-shadow:none!important;text-shadow:none!important}
html.ln-low:root:root:root :is(#room-active-area,.pg-detail-h)::before,html.ln-low:root:root:root :is(.np-bg,.ar-bg,.lnh-art .bgi){filter:brightness(.55)!important}
</style>
<script id="ln-lite-js">(function(){
  var d=document.documentElement, n=navigator;
  d.classList.add('ln-lite');
  if((n.deviceMemory||8)<=4||(n.hardwareConcurrency||8)<=4) d.classList.add('ln-low');
  function img(e){ e.decoding='async'; if(!e.complete) e.loading='lazy'; }
  new MutationObserver(function(m){
    for(var i=0;i<m.length;i++) for(var j=0;j<m[i].addedNodes.length;j++){
      var x=m[i].addedNodes[j]; if(x.nodeType!==1) continue;
      if(x.tagName==='IMG') img(x); else if(x.firstElementChild) x.querySelectorAll('img').forEach(img);
    }
  }).observe(d,{childList:true,subtree:true});
})();</script>
'''

def edit(name, old, new, label):
    p = www / name
    if not p.exists():
        return print("::warning::patch-lite: %s tidak ada" % name)
    s = p.read_text(encoding="utf-8")
    if new in s:
        return
    if old not in s:
        return print("::warning::patch-lite: %s dilewati (teks tidak ditemukan)" % label)
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("patch-lite: " + label)

# CSS+JS di akhir <head> supaya menang atas gaya sebelumnya
for f in ("index.html", "chat.html"):
    p = www / f
    if p.exists():
        s = p.read_text(encoding="utf-8")
        if 'id="ln-lite-css"' not in s and "</head>" in s:
            p.write_text(s.replace("</head>", HEAD + "</head>", 1), encoding="utf-8")
            print("patch-lite: mode ringan dipasang di " + f)

# observer body: hanya bereaksi kalau ada elemen baru (bukan tiap angka durasi berubah)
edit("index.html", "new MutationObserver(later).observe(document.body,",
     "new MutationObserver(function (m) { if (m.some(function (r) { return [].some.call(r.addedNodes, function (x) { return x.nodeType === 1; }); })) later(); }).observe(document.body,",
     "observer tombol chat dihemat")
edit("ln-extras.js", "setInterval(pullFromCloud, 12000);",
     "setInterval(function () { if (!document.hidden) pullFromCloud(); }, 30000);",
     "sinkron cloud 12 dtk -> 30 dtk, berhenti di latar")
edit("ln-float.js", "if (!t || document.hidden ||",
     "if (!t || document.hidden || document.documentElement.classList.contains('ln-low') ||",
     "hero diam di HP lemah")
edit("index.html", "function boot() { setTimeout(arm, 4000); }",
     """function boot() {
    if (!document.documentElement.classList.contains('ln-low')) return setTimeout(arm, 4000);
    if (window.lnWrapOnce) lnWrapOnce('switchTab', 'lite-games', function (o) {
      return function (t) { var r = o.apply(this, arguments); if (t === 'together' || t === 'game') start(); return r; };
    });
  }""", "game dimuat saat dibutuhkan di HP lemah")
