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

# ---------- buka aplikasi: beranda terakhir langsung tampil ----------
# 1) gambar beranda begitu HTML siap, tidak menunggu semua gambar/iframe selesai
edit("ln-float.js", "if (document.readyState === 'complete') setTimeout(start, 0); else window.addEventListener('load', function () { setTimeout(start, 0); });",
     "if (document.readyState !== 'loading') setTimeout(start, 0); else document.addEventListener('DOMContentLoaded', function () { setTimeout(start, 0); });",
     "beranda digambar tanpa menunggu load")
# 2) salinan sementara dibuang tepat sebelum beranda asli dibuat (tanpa kedip)
edit("ln-float.js", "var home = $('lf-home');",
     "var home = $('lf-home');\n    if (home && home.hasAttribute('data-snap')) { home.remove(); home = null; }",
     "salinan beranda diganti yang asli")
# 3) simpan tampilan beranda setelah tergambar
edit("ln-float.js", "var mx = S.mx, slot = $('lf-mixslot');",
     """clearTimeout(S.snapT); S.snapT = setTimeout(function () {
      try {
        if (H.classList.contains('lf-search') || !document.querySelector('#lf-home .lf-hero img')) return;
        var css = [].filter.call(document.querySelectorAll('style'), function (x) { return x.textContent.indexOf('#ln-mixes') > -1 && x.id !== 'ln-snap-css'; }).map(function (x) { return x.textContent; }).join('');
        var v = JSON.stringify({ h: $('lf-home').innerHTML, c: css });
        if (v.length < 400000) localStorage.setItem('ln_home_snap', v);
      } catch (e) {}
    }, 3000);
    var mx = S.mx, slot = $('lf-mixslot');""", "tampilan beranda disimpan")
# 4) pajang salinan itu saat HTML baru dibaca
p = www / "index.html"
s = p.read_text(encoding="utf-8")
TAG = '<section id="tab-online" class="space-y-5">'
SNAP = r'''<script id="ln-snap">(function(){try{
  var d=document.documentElement, o=JSON.parse(localStorage.getItem('ln_home_snap')||'null');
  if(!o||!d.classList.contains('ln-android'))return;
  var t=document.getElementById('tab-online'), c=document.createElement('style'), h=document.createElement('div');
  c.id='ln-snap-css'; c.textContent=o.c; document.head.appendChild(c);
  h.id='lf-home'; h.setAttribute('data-snap',''); h.style.pointerEvents='none'; h.innerHTML=o.h;
  d.setAttribute('data-lf-tab','online'); t.insertBefore(h,t.firstChild);
}catch(e){}})();</script>'''
if 'id="ln-snap"' not in s:
    if TAG in s:
        p.write_text(s.replace(TAG, TAG + SNAP, 1), encoding="utf-8")
        print("patch-lite: salinan beranda dipasang")
    else:
        print("::warning::patch-lite: tab-online tidak ditemukan")

# ---------- mini player jadi bulatan saat scroll ----------
MINI = r'''<style id="ln-compact-css">
@media (max-width:767.98px){
html.ln-ui.ln-compact:not(.ln-nomini):not(.ln-chat-sheet):root:root:root:root body #ln-mnav{left:86px!important;right:12px!important;width:auto!important;max-width:none!important;margin-left:0!important;margin-right:0!important;transform:none!important}
html.ln-ui.ln-compact:not(.ln-nomini):not(.ln-chat-sheet):root:root:root:root body #ln-mini{position:fixed!important;box-sizing:border-box!important;left:12px!important;right:auto!important;width:64px!important;height:64px!important;bottom:var(--ln-nb,12px)!important;padding:5px!important;margin:0!important;border-radius:50%!important;overflow:hidden!important;background:#141918!important;animation:ln-pop .18s ease-out!important;animation-duration:.18s!important}
html.ln-compact:not(.ln-nomini) body #ln-mini>div>*:not(:first-child),html.ln-compact:not(.ln-nomini) body #ln-mini>div>div:first-child>*:not(:first-child){display:none!important}
html.ln-compact:not(.ln-nomini) body #ln-mini>div>div:first-child,html.ln-compact:not(.ln-nomini) body #ln-mini>div>div:first-child>div{width:52px!important;height:52px!important;flex:none!important;border-radius:50%!important;margin:0!important}
}
@keyframes ln-pop{from{transform:scale(.6);opacity:0}to{transform:none;opacity:1}}
/* pemutar penuh: ganti Cover / Bioskop / Lirik tanpa efek berat */
html.ln-lite body #fullscreen-player #fs-bg-blur{display:none!important}
html.ln-lite body :is(#fs-cover-container,#fs-video-container,#fs-lyrics-container,#btn-vis-cover,#btn-vis-video,#btn-vis-lyrics){transition:none!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
</style>
<script id="ln-compact-js">(function(){
  var H=document.documentElement, last=new WeakMap();
  function set(on){
    if(on===H.classList.contains('ln-compact'))return;
    if(on){var n=document.getElementById('ln-mnav'); if(n){var b=innerHeight-n.getBoundingClientRect().bottom; if(b>=0&&b<80)H.style.setProperty('--ln-nb',b+'px');}}
    H.classList.toggle('ln-compact',on);
  }
  document.addEventListener('scroll',function(e){
    var el=e.target===document?document.scrollingElement:e.target;
    if(!el||(el.closest&&el.closest('#fullscreen-player,#ln-more')))return;
    var y=el.scrollTop, p=last.get(el);
    if(p===undefined){last.set(el,y); if(y>40)set(true); return;}
    if(Math.abs(y-p)<12&&y>20)return;
    if(y!==p){last.set(el,y); set(y>p&&y>40);}
  },{capture:true,passive:true});
  document.addEventListener('click',function(e){ if(e.target.closest&&e.target.closest('#ln-mnav,#ln-more'))set(false); },true);
})();</script>
'''
p = www / "index.html"
s = p.read_text(encoding="utf-8")
if 'id="ln-compact-js"' not in s:
    p.write_text(s.replace("</head>", MINI + "</head>", 1), encoding="utf-8")
    print("patch-lite: mini player bulat saat scroll + ganti mode pemutar diringankan")
edit("index.html", "#fullscreen-player:has(#fs-lyrics-container:not(.hidden)) #fs-bg-blur { opacity: .6 !important; }", "/* :has dibuang */",
     "selector :has yang berat dibuang")
