#!/usr/bin/env python3
"""LNMusic — optimasi performa APK (hanya salinan www di dalam APK; repo web tidak tersentuh).

1) Game & fitur sekunder TIDAK lagi memblokir tampilan awal.
   Sepuluh skrip game (~350 KB) dulunya dimuat berurutan sebelum layar siap. Sekarang dimuat di belakang
   layar beberapa detik setelah beranda tampil (dan setelah Welcome ditutup), dengan URUTAN yang sama.
   Pesan game dari teman yang masuk lebih awal (GAME/DRAW/FLAPPY/PERNAH/TOD/ULAR/HOCKEY/PHOTO) ditahan
   di antrean lalu diputar ulang begitu skripnya siap, jadi undangan tidak hilang.

2) Kurangi efek blur yang mahal di GPU.
   - Nav bawah, app bar & mini player (tampilan APK "melayang") dibuat SOLID tanpa blur sama sekali.
     Blur pada bar yang menempel di atas konten yang di-scroll dihitung ulang tiap frame di WebView,
     itu yang membuat ketuk tab & scroll terasa tertunda / tidak seperti native.
   - Animasi fade pindah tab (.ln-tab-in) dimatikan di APK: tab langsung tampil.
   - Beranda (ln-float.js) tidak lagi dibangun ulang total tiap kali kembali ke tab Beranda.
   - Panel/dock panggilan: 24px -> 10px.
   - Gambar latar sampul yang di-blur besar (64/38/30/26/22px): radius dipangkas sekitar setengah.
   Kartu .glass di tampilan baru sudah tanpa blur dari CSS aslinya, jadi tidak disentuh.

4) Pindah tab terasa instan: ikon nav aktif seketika (tanpa transisi 200 ms), tanpa paksa-reflow & fade,
   nav/mini player diberi layer sendiri.
5) Mini player (#ln-mini) disembunyikan otomatis selama belum ada lagu yang dipilih; ruang bawah konten ikut mengecil.
6) Wallpaper layar Video Call = call-bg.jpg (di samping skrip ini) -> www/ln-call-bg.jpg.

Dijalankan di folder project, SEBELUM `npx cap sync android` dan sebelum minify:
    python3 ../patch-perf.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
index = root / "www" / "index.html"
if not index.exists():
    print("::warning::patch-perf: www/index.html tidak ada, dilewati")
    raise SystemExit(0)

h = index.read_text(encoding="utf-8")
n0 = len(h)

# Urutan ASLI di index.html (gamegrid harus paling akhir karena menata kartu game yang dibuat game lain)
GAMES = ["ln-game.js", "ln-draw.js", "ln-flappy.js", "ln-pernah.js", "ln-tod.js", "ln-ular.js",
         "ln-hockey.js", "ln-blockbuster.js", "ln-pesawat.js", "ln-juleha.js", "ln-ludow.js", "ln-photobooth-fx.js", "ln-photobooth.js", "ln-gamegrid.js"]
RECV = ["lnGameRecv", "lnDrawRecv", "lnFlappyRecv", "lnPernahRecv", "lnTodRecv", "lnUlarRecv",
        "lnHockeyRecv", "lnLudowRecv", "lnPhotoRecv"]

# ---------------------------------------------------------------- 1) tunda game
LOADER = r'''<script id="ln-lazy-games">(function(){
  var L = %s;
  var R = %s;
  var q = [], started = false, done = false;
  // Stub penerima pesan: tahan pesan game yang datang sebelum skripnya siap, lalu putar ulang.
  R.forEach(function (n) {
    window[n] = function () { if (done) return; q.push([n, [].slice.call(arguments)]); start(); };
  });
  function flush() {
    done = true;
    q.splice(0).forEach(function (it) {
      try { var f = window[it[0]]; if (typeof f === 'function') f.apply(window, it[1]); } catch (e) {}
    });
  }
  function start() {
    if (started) return; started = true;
    var i = 0;
    (function next() {
      if (i >= L.length) return flush();
      var s = document.createElement('script');
      s.src = './' + L[i++];
      s.onload = s.onerror = next;      // berurutan, seperti urutan asli di halaman
      document.body.appendChild(s);
    })();
  }
  function arm() {
    if (document.getElementById('ln-welcome')) return setTimeout(arm, 800);   // tunggu Welcome ditutup
    if (window.requestIdleCallback) requestIdleCallback(start, { timeout: 6000 }); else setTimeout(start, 3000);
  }
  function boot() { setTimeout(arm, 4000); }      // setelah preload chat (2,5 dtk) supaya tidak berebut CPU
  if (document.readyState === 'complete') boot(); else window.addEventListener('load', boot);
})();</script>
''' % (str(GAMES).replace('"', "'"), str(RECV).replace('"', "'"))

if "ln-lazy-games" not in h:
    removed = []
    for name in GAMES:
        pat = r'[ \t]*<script\s+src="\./%s(?:\?[^"]*)?"\s*>\s*</script>[ \t]*\n?' % re.escape(name)
        h, n = re.subn(pat, "", h, count=1)
        if n:
            removed.append(name)
    if len(removed) == len(GAMES):
        k = h.rfind("</body>")
        if k >= 0:
            h = h[:k] + LOADER + h[k:]
            print("patch-perf: %d skrip game ditunda (%s)" % (len(removed), ", ".join(removed)))
        else:
            print("::warning::patch-perf: </body> tidak ditemukan, penundaan game dilewati")
            h = None
    else:
        # Jangan setengah-setengah: kalau ada yang tidak ditemukan, batalkan agar fitur tidak rusak.
        print("::warning::patch-perf: hanya %d/%d skrip game ditemukan, penundaan dibatalkan "
              "(markup index.html berubah?)" % (len(removed), len(GAMES)))
        h = None
    if h is None:
        h = index.read_text(encoding="utf-8")

# ---------------------------------------------------------------- 2) kurangi blur
# :root:root:root menaikkan spesifisitas supaya menang atas aturan !important milik CSS asli.
CSS = r'''<style id="ln-perf-css">
/* bar yang selalu terlihat di atas konten yang di-scroll: TANPA blur di APK (solid), supaya ketuk & scroll mulus */
:root:root:root #ln-top,
:root:root:root .ln-offline-player{-webkit-backdrop-filter:blur(8px)!important;backdrop-filter:blur(8px)!important}
:root:root:root.ln-android #ln-mnav,
:root:root:root.ln-android #ln-appbar,
:root:root:root.ln-android #ln-mini,
:root:root:root.ln-android .ln-offline-player,
:root:root:root.ln-android .lf-pill.ghost,
:root:root:root.ln-android .lf-count{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
:root:root:root.ln-android #ln-mnav{background:rgba(14,26,19,.66)!important;border-top-color:rgba(110,255,170,.14)!important}
:root:root:root.ln-android #ln-appbar{background:#0b130e!important}
:root:root:root.ln-android #ln-mini{background:#0e1812!important}
:root:root:root.ln-android .lf-pill.ghost{background:rgba(40,52,45,.95)!important}
:root:root:root.ln-android .lf-count{background:rgba(0,0,0,.7)!important}
/* pindah tab: tampil seketika (fade 140ms terasa seperti jeda) */
:root:root:root.ln-android .ln-tab-in{animation:none!important}
/* ketuk nav: respons langsung, tanpa sorotan/tunda bawaan WebView */
:root:root:root.ln-android #ln-mnav .mnav{-webkit-tap-highlight-color:transparent;touch-action:manipulation}
/* panel/dock panggilan: hanya tampil saat dipakai */
:root:root:root .vc-dock,
:root:root:root #vc-emote-bar,
:root:root:root #vc-fx,
:root:root:root .ln-qd-panel{-webkit-backdrop-filter:blur(10px)!important;backdrop-filter:blur(10px)!important}
/* gambar sampul yang di-blur besar: radius dipangkas (biaya naik sebanding radius) */
:root:root:root #room-active-area::before{filter:blur(28px) saturate(1.5)!important}
:root:root:root .pg-detail .pg-detail-h::before{filter:blur(18px) saturate(1.35)!important}
:root:root:root .np-bg{filter:blur(16px) saturate(1.35) brightness(.62)!important}
:root:root:root .ar-bg{filter:blur(14px) saturate(1.3) brightness(.7)!important}
:root:root:root .lnh-art .bgi{filter:blur(14px) brightness(.75)!important}
/* nav: status aktif langsung, tanpa transisi; layer sendiri supaya tidak ikut dilukis ulang saat scroll */
:root:root:root.ln-android #ln-mnav .mnav,
:root:root:root.ln-android #ln-mnav .mnav .ic{transition:none!important;animation:none!important}
:root:root:root.ln-android #ln-mnav .mnav:active .ic{transform:scale(.9)!important}
:root:root:root.ln-android #ln-mnav,
:root:root:root.ln-android #ln-mini{will-change:transform}
/* mini player: sembunyi selama belum ada lagu; ruang bawah konten menyesuaikan */
:root:root:root.ln-nomini #ln-mini{display:none!important}
:root:root:root.ln-android.ln-nomini main{padding-bottom:calc(var(--a-nav-h,64px) + 28px + env(safe-area-inset-bottom))!important}
/* wallpaper Video Call: halaman tab Video Call & layar panggilan */
:root:root:root #tab-videocall{position:relative;isolation:isolate}
:root:root:root #tab-videocall::before{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;background:#000 url(./ln-call-bg.jpg) center/cover no-repeat}
:root:root:root #vc{background:#000 url(./ln-call-bg.jpg) center/cover no-repeat!important}
:root:root:root #vc-grid{background:transparent!important}
</style>
<script id="ln-mini-pre">document.documentElement.classList.add('ln-nomini')</script>
'''

if "ln-perf-css" not in h:
    k = h.rfind("</head>")
    if k >= 0:
        h = h[:k] + CSS + h[k:]
        print("patch-perf: CSS pengurang blur dipasang")
    else:
        print("::warning::patch-perf: </head> tidak ditemukan, CSS blur dilewati")


# ---------------------------------------------------------------- 3) beranda tidak dibangun ulang tiap pindah tab
# ln-float.js memanggil render(true) 30 ms setelah SETIAP kembali ke Beranda: seluruh innerHTML beranda
# (hero, rak Mix, daftar library + puluhan gambar) dibuang & dibuat ulang tepat saat animasi pindah tab.
# render(false) sudah punya 'sig' (hanya render ulang kalau data berubah); status mode-cari ditambahkan ke sig.
fl = root / "www" / "ln-float.js"
if fl.exists():
    f = fl.read_text(encoding="utf-8")
    A = "if (tab === 'online') setTimeout(function () { render(true); }, 30);"
    B = "var sig = [hl.map("
    if "/*ln-perf*/" in f:
        print("patch-perf: ln-float.js sudah dipatch")
    elif A in f and B in f:
        f = f.replace(A, "if (tab === 'online') setTimeout(function () { render(false); }, 0); /*ln-perf*/")
        f = f.replace(B, "var sig = [H.classList.contains('lf-search') ? 's' : '', hl.map(", 1)
        fl.write_text(f, encoding="utf-8")
        print("patch-perf: ln-float.js -> render ulang beranda hanya jika data berubah")
    else:
        print("::warning::patch-perf: pola ln-float.js tidak ditemukan, dilewati (markup berubah?)")
else:
    print("::warning::patch-perf: www/ln-float.js tidak ada, dilewati")


if h != index.read_text(encoding="utf-8"):
    index.write_text(h, encoding="utf-8")   # simpan langkah 1-2 sebelum langkah berikutnya membaca ulang

# ---------------------------------------------------------------- 4) ln-nav.js: tanpa paksa-reflow + fade tiap pindah tab
nv = root / "www" / "ln-nav.js"
if nv.exists():
    f = nv.read_text(encoding="utf-8")
    A = "el.classList.remove('ln-tab-in'); void el.offsetWidth; el.classList.add('ln-tab-in');"
    if "/*ln-perf*/" in f:
        pass
    elif A in f:
        nv.write_text(f.replace(A, "/*ln-perf*/"), encoding="utf-8")
        print("patch-perf: ln-nav.js tanpa paksa-reflow saat pindah tab")
    else:
        print("::warning::patch-perf: pola ln-nav.js tidak ditemukan, dilewati")

# ---------------------------------------------------------------- 5) mini player auto-hide
h = index.read_text(encoding="utf-8")
if "ln-mini-auto" not in h:
    MINI = r"""<script id="ln-mini-auto">(function(){
  var H = document.documentElement, last = null;
  function has(){ try { return !!currentTrack; } catch (e) { return false; } }
  function sync(){ var v = !has(); if (v === last) return; last = v; H.classList.toggle('ln-nomini', v); }
  function hook(){ return window.lnWrapOnce && window.lnWrapOnce('playTrack', 'mini-auto', function(o){
    return function(){ var r = o.apply(this, arguments); sync(); return r; }; }); }
  function start(){
    if (!hook()) { var n = 0, t = setInterval(function(){ if (hook() || ++n > 40) clearInterval(t); }, 250); }
    sync();
    if (window.lnPoll) window.lnPoll(sync, 500); else setInterval(sync, 800);
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();</script>
"""
    k = h.rfind("</body>")
    if k >= 0:
        h = h[:k] + MINI + h[k:]
        index.write_text(h, encoding="utf-8")
        print("patch-perf: mini player auto-hide dipasang")
    else:
        print("::warning::patch-perf: </body> tidak ditemukan, auto-hide mini dilewati")

# ---------------------------------------------------------------- 6) wallpaper Video Call
import shutil
bg = pathlib.Path(__file__).resolve().parent / "call-bg.jpg"
if bg.exists():
    shutil.copyfile(bg, root / "www" / "ln-call-bg.jpg")
    print("patch-perf: wallpaper call disalin (%d KB)" % (bg.stat().st_size // 1024))
else:
    print("::warning::patch-perf: call-bg.jpg tidak ada di repo, wallpaper call dilewati")

h = index.read_text(encoding="utf-8")
if h != index.read_text(encoding="utf-8"):
    index.write_text(h, encoding="utf-8")
print("patch-perf: index.html %d -> %d byte" % (n0, len(h)))
