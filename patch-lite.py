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
html.ln-low:root:root:root :is(#room-active-area,.pg-detail-h)::before,html.ln-low:root:root:root :is(.np-bg,.ar-bg,.lnh-art .bgi){filter:brightness(.55)!important}
</style>
<script id="ln-lite-js">(function(){
  var d=document.documentElement, n=navigator;
  d.classList.add('ln-lite');
  if((n.deviceMemory||8)<=4||(n.hardwareConcurrency||8)<=4) d.classList.add('ln-low');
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
html.ln-ui:not(.ln-nomini):not(.ln-chat-sheet):root:root:root:root body #ln-mnav.ln-c{left:86px!important;right:12px!important;width:auto!important;max-width:none!important;margin-left:0!important;margin-right:0!important;transform:none!important;transition:none!important}
html.ln-ui:not(.ln-nomini):not(.ln-chat-sheet):root:root:root:root body #ln-mini.ln-c{position:fixed!important;box-sizing:border-box!important;left:12px!important;right:auto!important;width:64px!important;height:64px!important;bottom:var(--ln-nb,12px)!important;padding:0!important;margin:0!important;border-radius:50%!important;border:3px solid #3ee6bc!important;overflow:hidden!important;background:#000!important;transition:none!important}
html body #ln-mini.ln-c>div>*:not(:first-child),html body #ln-mini.ln-c>div>div:first-child>*:not(:first-child){display:none!important}
html body #ln-mini.ln-c>div>div:first-child,html body #ln-mini.ln-c>div>div:first-child>div{width:60px!important;height:60px!important;flex:none!important;margin:0!important;border:0!important;border-radius:50%!important;gap:0!important}
html body #ln-mini.ln-c #player-thumb{border-radius:50%!important;object-fit:cover!important}
/* alur piringan + lubang tengah */
html body #ln-mini.ln-c>div>div:first-child>div::after{content:"";position:absolute;inset:0;border-radius:50%;pointer-events:none;background:radial-gradient(circle,#0b0b0f 0 5px,#d4d4d8 5px 7px,transparent 7px 17px,rgba(0,0,0,.45) 17px 18px,transparent 18px 23px,rgba(0,0,0,.45) 23px 24px,transparent 24px)}
html body #ln-mini.ln-c.ln-spin>div>div:first-child>div{animation:ln-putar 4s linear infinite!important}
}
@keyframes ln-putar{to{transform:rotate(360deg)}}
/* pemutar penuh: ganti Cover / Bioskop / Lirik tanpa efek berat */
html.ln-lite body #fullscreen-player #fs-bg-blur{display:none!important}
html.ln-lite body :is(#fs-cover-container,#fs-video-container,#fs-lyrics-container,#btn-vis-cover,#btn-vis-video,#btn-vis-lyrics){transition:none!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
</style>
<script id="ln-compact-js">(function(){
  var H=document.documentElement, last=new WeakMap();
  var on=false;
  function set(v){
    if(v===on)return;
    var m=document.getElementById('ln-mini'), n=document.getElementById('ln-mnav'); if(!m||!n)return;
    if(v&&!H.style.getPropertyValue('--ln-nb')){var b=innerHeight-n.getBoundingClientRect().bottom; if(b>=0&&b<80)H.style.setProperty('--ln-nb',b+'px');}
    on=v; m.classList.toggle('ln-c',v); n.classList.toggle('ln-c',v);
  }
  document.addEventListener('scroll',function(e){
    var el=e.target===document?document.scrollingElement:e.target;
    if(!el||(el.closest&&el.closest('#fullscreen-player,#ln-more')))return;
    var y=el.scrollTop, p=last.get(el);
    if(p===undefined){last.set(el,y); if(y>40)set(true); return;}
    if(Math.abs(y-p)<24&&y>20)return;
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

# piringan berputar hanya saat lagu jalan
edit("index.html", "isPlaying = playing;", "isPlaying = playing; var lm = document.getElementById('ln-mini'); if (lm) lm.classList.toggle('ln-spin', !!playing);", "piringan berputar saat diputar")
# HP lemah: chat.html tidak dimuat diam-diam di belakang (baru saat tab Chat dibuka)
edit("index.html", "function go() {\n    if (document.getElementById('ln-welcome'))", "function go() {\n    if (document.documentElement.classList.contains('ln-low')) return;\n    if (document.getElementById('ln-welcome'))", "preload chat dimatikan di HP lemah")

# ---------- klik responsif + playlist langsung gulir ke isi lagu ----------
TAP = r'''<style id="ln-tap-css">
html.ln-lite :is(button,[onclick],[role=button]){touch-action:manipulation;-webkit-tap-highlight-color:transparent}
html.ln-lite body :is(.pg-card,.pg-track-m,.pg-icon-btn):active{transform:scale(.97)!important;opacity:.75!important;transition:none!important}
#playlist-detail-box{scroll-margin-top:100px}
#detail-playlist-tracks .pg-track{content-visibility:auto;contain-intrinsic-size:auto 68px}
</style>
<script id="ln-tap-js">
function lnToDetail(){ requestAnimationFrame(function(){ var b=document.getElementById('playlist-detail-box'); if(b&&!b.classList.contains('hidden')) b.scrollIntoView({behavior:'smooth',block:'start'}); }); }
/* tandai kartu dulu (langsung terlihat), baru gambar daftar lagunya */
function lnPl(el,id){ el.classList.add('on'); requestAnimationFrame(function(){ setTimeout(function(){ selectPlaylist(id); lnToDetail(); },0); }); }
</script>
'''
p = www / "index.html"
s = p.read_text(encoding="utf-8")
if 'id="ln-tap-js"' not in s:
    p.write_text(s.replace("</head>", TAP + "</head>", 1), encoding="utf-8")
    print("patch-lite: respons sentuh dipasang")
edit("index.html", """<button type="button" onclick="selectPlaylist('${jsq(pl.id)}')" class="pg-card""",
     """<button type="button" onclick="lnPl(this,'${jsq(pl.id)}')" class="pg-card""", "klik playlist menggulir ke isi lagu")
edit("index.html", 'class="pg-track-img" />', 'class="pg-track-img" loading="lazy" decoding="async" />', "gambar lagu playlist dimuat seperlunya")
edit("ln-float.js", "selectPlaylist(pls()[i].id); switchTab('playlists'); }); }", "selectPlaylist(pls()[i].id); switchTab('playlists'); setTimeout(lnToDetail, 60); }); }", "buka playlist dari beranda ikut menggulir")

# ---------- lagu tidak putus saat Home / kunci layar ----------
# Dulu WebView sempat ditandai "tidak terlihat" (YouTube menjeda), baru 300-500 ms kemudian dipulihkan.
# Sekarang tanda itu dicegat langsung di WebView selama layanan putar/room aktif.
app = www.parent / "android/app/src/main"
pkg = app / "java/com/lnmusic/app"
if (pkg / "PlayService.java").exists() and (pkg / "RoomService.java").exists():
    (pkg / "LnWebView.java").write_text("""package com.lnmusic.app;

import android.content.Context;
import android.util.AttributeSet;
import android.view.View;
import com.getcapacitor.CapacitorWebView;

public class LnWebView extends CapacitorWebView {
  public LnWebView(Context context, AttributeSet attrs) { super(context, attrs); }

  @Override protected void onWindowVisibilityChanged(int visibility) {
    super.onWindowVisibilityChanged(PlayService.running || RoomService.running ? View.VISIBLE : visibility);
  }
}
""", encoding="utf-8")
    (app / "res/layout").mkdir(parents=True, exist_ok=True)
    (app / "res/layout/capacitor_bridge_layout_main.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<androidx.coordinatorlayout.widget.CoordinatorLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent">
    <com.lnmusic.app.LnWebView
        android:id="@+id/webview"
        android:layout_width="match_parent"
        android:layout_height="match_parent" />
</androidx.coordinatorlayout.widget.CoordinatorLayout>
""", encoding="utf-8")
    print("patch-lite: WebView anti-jeda dipasang")
else:
    print("::warning::patch-lite: PlayService/RoomService tidak ada, anti-jeda dilewati")

# ---------- pemutar: bioskop tinggi, cubit zoom 2.5x, header naik, antrean dari lagu terkait ----------
edit("index.html", '<div class="md:hidden w-10 h-1.5 rounded-full bg-white/25 mx-auto mb-2.5"></div>', '<!--ln-grip-->', "garis pegangan dihapus")
edit("index.html", 'style="padding-top:max(14px,env(safe-area-inset-top))"', 'style="padding-top:max(4px,env(safe-area-inset-top))"', "header pemutar naik")
CINE = r'''<style id="ln-cine-css">
@media (max-width:767.98px){html body #fs-video-container{aspect-ratio:16/9!important;height:auto!important;flex-shrink:0}
html body #fs-video-container :is(#youtube-player,iframe){width:100%!important;height:100%!important}}
.ln-pinch{display:none;position:absolute;left:0;right:0;top:0;bottom:60px;z-index:5;touch-action:pan-y}
#fs-video-container.ln-has-vid .ln-pinch{display:block}
</style>
<script id="ln-cine-js">document.addEventListener('DOMContentLoaded',function(){
  var box=document.getElementById('fs-video-container'); if(!box)return;
  var o=document.createElement('div'); o.className='ln-pinch'; box.appendChild(o);
  var z=1,d0=0,z0=1,multi=false;
  function dist(t){return Math.hypot(t[0].clientX-t[1].clientX,t[0].clientY-t[1].clientY);}
  function apply(){[].forEach.call(box.children,function(c){if(c!==o)c.style.transform=z>1?'scale('+z+')':'';});}
  o.addEventListener('touchstart',function(e){if(e.touches.length===2){multi=true;d0=dist(e.touches);z0=z;}},{passive:true});
  o.addEventListener('touchmove',function(e){if(e.touches.length!==2||!d0)return;e.preventDefault();z=Math.min(2.5,Math.max(1,z0*dist(e.touches)/d0));apply();},{passive:false});
  o.addEventListener('touchend',function(e){if(!e.touches.length)setTimeout(function(){multi=false;d0=0;},50);},{passive:true});
  o.addEventListener('click',function(){if(!multi&&typeof togglePlay==='function')togglePlay();});
});
/* lagu terkait dari Mix YouTube (lewat HTTP native, tanpa CORS) */
async function lnRelated(id){
  var H=window.Capacitor&&Capacitor.Plugins&&Capacitor.Plugins.CapacitorHttp; if(!H)return [];
  var r=await H.post({url:'https://www.youtube.com/youtubei/v1/next?prettyPrint=false',headers:{'Content-Type':'application/json'},connectTimeout:6000,readTimeout:6000,
    data:{context:{client:{clientName:'WEB',clientVersion:'2.20250101.00.00',hl:'id',gl:'ID'}},videoId:id,playlistId:'RD'+id}});
  var out=[];
  (function walk(x){ if(!x||typeof x!=='object')return; var v=x.playlistPanelVideoRenderer;
    if(v&&v.videoId){out.push({id:v.videoId,title:(v.title&&(v.title.simpleText||v.title.runs[0].text))||'',artist:((v.longBylineText&&v.longBylineText.runs[0].text)||'YouTube').replace(/ - Topic$/,''),thumb:'https://i.ytimg.com/vi/'+v.videoId+'/hqdefault.jpg',type:'youtube',isVideo:false});return;}
    for(var k in x)walk(x[k]); })(typeof r.data==='string'?JSON.parse(r.data):r.data);
  return out;
}
</script>
'''
p = www / "index.html"
s = p.read_text(encoding="utf-8")
if 'id="ln-cine-js"' not in s:
    p.write_text(s.replace("</head>", CINE + "</head>", 1), encoding="utf-8")
    print("patch-lite: bioskop 16:9 + sentuhan YouTube langsung")
edit("index.html", "if ((t.type && t.type !== 'youtube') || t.isVideo || !t.artist) return;", "if (t.type && t.type !== 'youtube') return;", "rekomendasi juga untuk video")
edit("index.html", "try { items = await fetchSearchResults(String(t.artist)", "try { items = await lnRelated(t.id); } catch (e) {}\n      if (!items.length) try { items = await fetchSearchResults(String(t.artist)", "antrean dari lagu terkait")
edit("index.html", 'onclick="playTrackFromList(onlineTracks, ${idx}, true)"', 'onclick="playTrackFromList([onlineTracks[${idx}]], 0, true)"', "klik hasil cari tidak mengantre hasil pencarian")

main = pkg / "MainActivity.java"
if main.exists():
    j = main.read_text(encoding="utf-8")
    if "dispatchTouchEvent" not in j and "  private void exitCustom() {" in j:
        ZOOM = """  // Cubit untuk zoom video layar penuh (1x - 2.5x)
  private float zoom = 1f;
  private boolean pinching = false;
  private android.view.ScaleGestureDetector scaler;

  @Override public boolean dispatchTouchEvent(android.view.MotionEvent ev) {
    if (customView == null) { zoom = 1f; pinching = false; return super.dispatchTouchEvent(ev); }
    if (scaler == null) scaler = new android.view.ScaleGestureDetector(this, new android.view.ScaleGestureDetector.SimpleOnScaleGestureListener() {
      @Override public boolean onScale(android.view.ScaleGestureDetector d) {
        if (customView == null) return true;
        zoom = Math.max(1f, Math.min(2.5f, zoom * d.getScaleFactor()));
        customView.setScaleX(zoom); customView.setScaleY(zoom);
        return true;
      }
    });
    scaler.onTouchEvent(ev);
    int act = ev.getActionMasked();
    if (ev.getPointerCount() > 1 && !pinching) {
      pinching = true;
      android.view.MotionEvent c = android.view.MotionEvent.obtain(ev);
      c.setAction(android.view.MotionEvent.ACTION_CANCEL);
      super.dispatchTouchEvent(c); c.recycle();
    }
    if (pinching) {
      if (act == android.view.MotionEvent.ACTION_UP || act == android.view.MotionEvent.ACTION_CANCEL) pinching = false;
      return true;
    }
    return super.dispatchTouchEvent(ev);
  }

"""
        main.write_text(j.replace("  private void exitCustom() {", ZOOM + "  private void exitCustom() {", 1), encoding="utf-8")
        print("patch-lite: cubit zoom layar penuh")
    else:
        print("::warning::patch-lite: MainActivity tidak cocok, zoom layar penuh dilewati")

# ---------- navbar & mini player disembunyikan saat pemutar penuh terbuka ----------
FS = r'''<style id="ln-fsnav-css">html body :is(#ln-mnav,#ln-mini).ln-fs{visibility:hidden!important;pointer-events:none!important}</style>
<script id="ln-fsnav-js">document.addEventListener('DOMContentLoaded',function(){
  var p=document.getElementById('fullscreen-player'); if(!p)return;
  function sync(){ var buka=!p.classList.contains('translate-y-full');
    ['ln-mnav','ln-mini'].forEach(function(i){var e=document.getElementById(i); if(e)e.classList.toggle('ln-fs',buka);}); }
  new MutationObserver(sync).observe(p,{attributes:true,attributeFilter:['class']}); sync();
});</script>
'''
p = www / "index.html"
s = p.read_text(encoding="utf-8")
if 'id="ln-fsnav-js"' not in s:
    p.write_text(s.replace("</head>", FS + "</head>", 1), encoding="utf-8")
    print("patch-lite: navbar disembunyikan di pemutar penuh")

# ---------- hemat daya: WebView hanya ditahan aktif saat ada lagu / room / panggilan ----------
if main.exists():
    j = main.read_text(encoding="utf-8")
    head = "private void keepAlive() {\n"
    aktif = [c for f, c in (("PlayService", "PlayService.running"), ("RoomService", "RoomService.running"),
                            ("LnCallService", "LnCallService.inst != null")) if (pkg / (f + ".java")).exists()]
    if head in j and aktif and "ln-hemat" not in j:
        main.write_text(j.replace(head, head + "    if (!(" + " || ".join(aktif) + ")) return; // ln-hemat\n", 1), encoding="utf-8")
        print("patch-lite: WebView boleh tidur saat tidak memutar apa pun")
    elif "ln-hemat" not in j:
        print("::warning::patch-lite: keepAlive tidak ditemukan, hemat daya dilewati")
