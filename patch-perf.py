#!/usr/bin/env python3
"""LNMusic — optimasi performa APK (hanya salinan www di dalam APK; repo web tidak tersentuh).

1) Game & fitur sekunder TIDAK lagi memblokir tampilan awal.
   Sepuluh skrip game (~350 KB) dulunya dimuat berurutan sebelum layar siap. Sekarang dimuat di belakang
   layar beberapa detik setelah beranda tampil (dan setelah Welcome ditutup), dengan URUTAN yang sama.
   Pesan game dari teman yang masuk lebih awal (GAME/DRAW/FLAPPY/PERNAH/TOD/ULAR/HOCKEY/PHOTO) ditahan
   di antrean lalu diputar ulang begitu skripnya siap, jadi undangan tidak hilang.

2) Kurangi efek blur yang mahal di GPU.
   - Bar yang selalu terlihat dan menutupi konten yang di-scroll (nav bawah, app bar, mini player):
     blur 18-22px -> 8px.
   - Panel/dock panggilan: 24px -> 10px.
   - Gambar latar sampul yang di-blur besar (64/38/30/26/22px): radius dipangkas sekitar setengah.
   Kartu .glass di tampilan baru sudah tanpa blur dari CSS aslinya, jadi tidak disentuh.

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
/* bar yang selalu terlihat di atas konten yang di-scroll: blur ringan */
:root:root:root #ln-mnav,
:root:root:root #ln-appbar,
:root:root:root #ln-mini,
:root:root:root #ln-top,
:root:root:root .ln-offline-player,
:root:root:root .lf-pill.ghost{-webkit-backdrop-filter:blur(8px)!important;backdrop-filter:blur(8px)!important}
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
</style>
'''

if "ln-perf-css" not in h:
    k = h.rfind("</head>")
    if k >= 0:
        h = h[:k] + CSS + h[k:]
        print("patch-perf: CSS pengurang blur dipasang")
    else:
        print("::warning::patch-perf: </head> tidak ditemukan, CSS blur dilewati")

if h != index.read_text(encoding="utf-8"):
    index.write_text(h, encoding="utf-8")
print("patch-perf: index.html %d -> %d byte" % (n0, len(h)))
