#!/usr/bin/env python3
"""LNMusic — perbaikan alur buka APK (hanya salinan index.html di dalam APK).

1) Welcome tanpa kedip beranda
   ln-welcome.js dimuat di akhir <body>, jadi baru tampil setelah seluruh halaman diproses.
   Selama jeda itu beranda sempat kelihatan. Patch ini memasang penutup layar (warna sama dengan
   latar Welcome) dari awal <head>, HANYA kalau Welcome belum pernah dilihat (ln_welcome_v1 != '1').
   Penutup dilepas begitu #ln-welcome muncul; jaring pengaman: otomatis lepas setelah 8 detik.

2) Chat siap sebelum dibuka
   Iframe chat (chat.html) baru mulai dimuat saat tab Chat ditekan pertama kali. Patch ini memuatnya
   di belakang layar setelah beranda selesai dan idle (dan setelah Welcome ditutup), sehingga tap
   pertama ke Chat tidak menunggu unduh/parse halaman.

Dijalankan di GitHub Actions, di folder project, SEBELUM `npx cap sync android`:
    python3 ../patch-startup.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
index = root / "www" / "index.html"
if not index.exists():
    print("::warning::patch-startup: www/index.html tidak ada, dilewati")
    raise SystemExit(0)

h = index.read_text(encoding="utf-8")
n0 = len(h)

COVER = r'''<style id="ln-wcover-css">html.ln-wc{background:radial-gradient(120% 70% at 50% 0%,#0f4d2a 0%,#082016 45%,#050507 100%) fixed #050507}html.ln-wc body>*:not(#ln-welcome){visibility:hidden!important}</style>
<script id="ln-wcover-js">(function(){
  try { if (localStorage.getItem('ln_welcome_v1') === '1') return; } catch (e) {}
  var d = document.documentElement, mo = null;
  d.classList.add('ln-wc');
  function done() { d.classList.remove('ln-wc'); if (mo) { try { mo.disconnect(); } catch (e) {} mo = null; } }
  try {
    mo = new MutationObserver(function () { if (document.getElementById('ln-welcome')) done(); });
    mo.observe(d, { childList: true, subtree: true });
  } catch (e) {}
  setTimeout(done, 8000);
})();</script>
'''

PRELOAD = r'''<script id="ln-chat-preload">(function(){
  function go() {
    if (document.getElementById('ln-welcome')) return setTimeout(go, 1000);   // tunggu Welcome selesai
    var f = document.getElementById('ln-chat-frame');
    if (f && !f.getAttribute('src') && f.dataset && f.dataset.src) f.setAttribute('src', f.dataset.src);
  }
  function idle() { if (window.requestIdleCallback) requestIdleCallback(go, { timeout: 5000 }); else setTimeout(go, 3000); }
  function start() { setTimeout(idle, 2500); }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();</script>
'''

done_any = False

if "ln-wcover-js" not in h:
    i = h.find("<head")
    j = h.find(">", i) + 1 if i >= 0 else -1
    if j > 0:
        h = h[:j] + "\n" + COVER + h[j:]
        done_any = True
        print("patch-startup: penutup layar Welcome dipasang")
    else:
        print("::warning::patch-startup: <head> tidak ditemukan, penutup Welcome dilewati")

if "ln-chat-preload" not in h:
    k = h.rfind("</body>")
    if k >= 0 and 'id="ln-chat-frame"' in h:
        h = h[:k] + PRELOAD + h[k:]
        done_any = True
        print("patch-startup: preload chat dipasang")
    else:
        print("::warning::patch-startup: </body> / ln-chat-frame tidak ditemukan, preload chat dilewati")

if done_any:
    index.write_text(h, encoding="utf-8")
print("patch-startup: index.html %d -> %d byte" % (n0, len(h)))
