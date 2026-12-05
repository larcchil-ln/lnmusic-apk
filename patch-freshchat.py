#!/usr/bin/env python3
"""LNMusic — APK: setelah login native langsung tampil di tab Chat TANPA kedip Beranda.

Masalah sebelumnya: web baru membuka tab Chat ~0,7 dtk setelah halaman tampil, jadi Beranda sempat kelihatan.
Sekarang:
  - NativeAuthPlugin.load() memasang jembatan sinkron `LnFresh.take()` (true sekali sesudah login/daftar).
  - Script ini (paling awal di <head> salinan index.html di APK) membaca jembatan itu SEBELUM halaman digambar.
    Kalau true: layar penutup gelap-hijau dipasang seketika, tab Chat dibuka di belakangnya (menunggu sesi
    login terpasang dulu), lalu penutup memudar halus begitu chat selesai dimuat (maks 3,5 dtk).
  - Kalau jembatan tidak ada, jalur lama di ln-auth.js (patch-nativelogin.py) tetap membuka tab Chat.

Jalankan di GitHub Actions, di folder project, SETELAH patch-nativelogin.py dan SEBELUM minify:
    python3 ../patch-freshchat.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
index = root / "www" / "index.html"
if not index.exists():
    print("::warning::patch-freshchat: www/index.html tidak ada, dilewati")
    raise SystemExit(0)

BG = "radial-gradient(120% 70% at 50% 0%,#0f4d2a 0%,#082016 45%,#050507 100%) #050507"
SNIP = r'''<style id="ln-fresh-css">html.ln-fresh::before,html.ln-fresh-out::before{content:"";position:fixed;inset:0;z-index:2147483600;background:''' + BG + r''';pointer-events:all}
html.ln-fresh-out::before{opacity:0;transition:opacity .45s ease;pointer-events:none}
@media(prefers-reduced-motion:reduce){html.ln-fresh-out::before{transition:none}}</style>
<script id="ln-fresh-js">(function(){
  var fresh = false;
  try { fresh = !!(window.LnFresh && window.LnFresh.take()); } catch (e) {}
  if (!fresh) return;
  window.__lnFresh = 1;
  var d = document.documentElement, t0 = Date.now(), shownAt = 0, loaded = false, iv = 0;
  d.classList.add('ln-fresh');
  function hasTok() { try { for (var i = 0; i < localStorage.length; i++) { if (/^sb-.+-auth-token$/.test(localStorage.key(i))) return true; } } catch (e) {} return false; }
  function end() {
    clearInterval(iv);
    d.classList.remove('ln-fresh'); d.classList.add('ln-fresh-out');
    setTimeout(function () { d.classList.remove('ln-fresh-out'); }, 600);
  }
  iv = setInterval(function () {
    var age = Date.now() - t0;
    if (age > 3500) { end(); return; }
    var tab = document.getElementById('tab-chat');
    if (typeof window.switchTab !== 'function' || !tab) return;
    if (!hasTok() && age < 1500) return;                // tunggu sesi login native terpasang dulu
    if (tab.classList.contains('hidden')) { try { window.switchTab('chat'); shownAt = shownAt || Date.now(); } catch (e) {} }
    var f = document.getElementById('ln-chat-frame');
    if (f) {
      if (!f.getAttribute('src') && f.dataset && f.dataset.src) f.setAttribute('src', f.dataset.src);
      if (!f.__lnw) { f.__lnw = 1; f.addEventListener('load', function () { loaded = true; }); }
    }
    if (shownAt && Date.now() - shownAt > 350 && (loaded || Date.now() - shownAt > 2000)) end();
  }, 60);
})();</script>
'''

h = index.read_text(encoding="utf-8")
if "ln-fresh-js" in h:
    print("patch-freshchat: sudah dipatch")
    raise SystemExit(0)
i = h.find("<head")
j = h.find(">", i) + 1 if i >= 0 else -1
if j <= 0:
    print("::warning::patch-freshchat: <head> tidak ditemukan")
    raise SystemExit(0)
index.write_text(h[:j] + "\n" + SNIP + h[j:], encoding="utf-8")
print("patch-freshchat: buka tab Chat tanpa kedip Beranda dipasang")
