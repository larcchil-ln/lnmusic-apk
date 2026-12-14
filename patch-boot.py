#!/usr/bin/env python3
"""LNMusic — APK: buka langsung di tab terakhir (tanpa lewat Beranda) + penanda waktu buka aplikasi.

Masalah: tab aktif (curTab) tidak pernah disimpan, jadi setiap halaman dimuat ulang (aplikasi dibuka dari nol,
atau Android mematikan WebView saat kamu di aplikasi lain / selesai call) selalu mulai di Beranda. Pindah ke
Chat baru terjadi belakangan lewat switchTab('chat') dari handler notifikasi / call.

Yang dilakukan (HANYA salinan www di dalam APK; web Vercel tidak tersentuh):
  1) index.html, paling awal <head>: kalau ada tab tersimpan (maks 12 jam), pasang atribut data-ln-boot dan CSS
     yang menyembunyikan Beranda + menampilkan tab itu SEBELUM tampil pertama. Jaring pengaman: atribut
     dilepas otomatis setelah 4 detik, jadi layar tidak pernah macet kosong.
  2) index.html, tepat setelah skrip utama selesai (sebelum ln-guard.js): memanggil switchTab(tab) asli untuk
     tab tersimpan (ini juga memulai pemuatan iframe Chat seketika), lalu melepas atribut. Tiap pindah tab
     disimpan lagi (ln_last_tab_v1). 'videocall' tidak pernah dipulihkan.
  3) ln-chatpush.js: pengecekan "notifikasi chat/call yang menunggu" dipercepat dari 1,2-1,3 dtk menjadi 0,15 dtk,
     supaya ketuk notifikasi langsung ke percakapan / call.
  4) Penanda waktu (ms sejak halaman mulai dimuat): head, main, tab, shelf (rak trending tampil),
     mixes (Pilihan lagu hari ini tampil), load. Disimpan di localStorage 'ln_boot_v1' dan console '[LN-BOOT]'.

Jalankan di folder project, SEBELUM minify-www.py:
    python3 ../patch-boot.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
index = root / "www" / "index.html"
push = root / "www" / "ln-chatpush.js"

MAX_AGE_MS = 12 * 3600 * 1000      # lebih lama dari ini -> buka di Beranda seperti biasa
RESTORABLE = ["chat", "offline", "playlists", "together", "game"]

# ---------------------------------------------------------------- 1) <head>
CSS_RULES = "".join('html[data-ln-boot="%s"] #tab-%s{display:block!important}' % (t, t) for t in RESTORABLE)
HEAD = (
    '<style id="ln-boot-css">html[data-ln-boot] #tab-online,html[data-ln-boot] #hero{display:none!important}'
    + CSS_RULES + '</style>\n'
    '<script id="ln-boot-js">(function(){\n'
    '  var B = window.__lnBoot = { t: {}, m: function (k) { if (!(k in B.t)) B.t[k] = Math.round(performance.now()); } };\n'
    '  B.m("head");\n'
    '  var d = document.documentElement, OK = {%s};\n'
    '  try {\n'
    '    var s = JSON.parse(localStorage.getItem("ln_last_tab_v1") || "null");\n'
    '    if (s && OK[s.tab] && Date.now() - s.t < %d) { d.setAttribute("data-ln-boot", s.tab); B.restore = s.tab; }\n'
    '  } catch (e) {}\n'
    '  if (d.hasAttribute("data-ln-boot")) setTimeout(function () { d.removeAttribute("data-ln-boot"); }, 4000);\n'
    '})();</script>\n'
) % (",".join('%s:1' % t for t in RESTORABLE), MAX_AGE_MS)

# ---------------------------------------------------------------- 2) setelah skrip utama
BODY = r'''<script id="ln-boot-restore">(function(){
  if (window.__lnRestoreTab) return; window.__lnRestoreTab = 1;
  var KEY = 'ln_last_tab_v1', SAVE = { online: 1, chat: 1, offline: 1, playlists: 1, together: 1, game: 1 };
  var d = document.documentElement, B = window.__lnBoot || { t: {}, m: function () {} };
  B.m('main');
  function save() {
    try { if (typeof curTab === 'string' && SAVE[curTab]) localStorage.setItem(KEY, JSON.stringify({ tab: curTab, t: Date.now() })); } catch (e) {}
  }
  var want = d.getAttribute('data-ln-boot');
  if (want) {
    try { switchTab(want); B.m('tab'); } catch (e) {}
    d.removeAttribute('data-ln-boot');
  }
  if (window.lnWrapOnce) window.lnWrapOnce('switchTab', 'save-tab', function (st) {
    return function () { var r = st.apply(this, arguments); save(); return r; };
  });
  document.addEventListener('visibilitychange', function () { if (document.hidden) save(); });
  window.addEventListener('pagehide', save);

  // penanda waktu: kapan rak trending & rak Pilihan lagu hari ini benar-benar tampil
  var q = 0, done = { shelf: 0, mixes: 0 };
  function dump() {
    try { localStorage.setItem('ln_boot_v1', JSON.stringify({ at: Date.now(), t: B.t, restore: B.restore || null })); } catch (e) {}
    try { console.info('[LN-BOOT]', JSON.stringify(B.t)); } catch (e) {}
  }
  function check() {
    q = 0;
    if (!done.shelf && document.querySelector('#hits-shelves img, #hits-shelves .yt-row, #hits-shelves .lnh-row')) { done.shelf = 1; B.m('shelf'); }
    if (!done.mixes && document.querySelector('#ln-mixes .mx-card:not(.mx-sk)')) { done.mixes = 1; B.m('mixes'); }
    if (done.shelf && done.mixes) { stop(); dump(); }
  }
  var mo = null;
  function stop() { if (mo) { try { mo.disconnect(); } catch (e) {} mo = null; } }
  try {
    mo = new MutationObserver(function () { if (!q) q = requestAnimationFrame(check); });
    mo.observe(document.documentElement, { childList: true, subtree: true });
  } catch (e) {}
  check();
  window.addEventListener('load', function () { B.m('load'); setTimeout(function () { stop(); dump(); }, 12000); });
})();</script>
'''

if not index.exists():
    print("::warning::patch-boot: www/index.html tidak ada, dilewati")
    raise SystemExit(0)

h = index.read_text(encoding="utf-8")
n0 = len(h)

if "ln-boot-js" not in h:
    i = h.find("<head")
    j = h.find(">", i) + 1 if i >= 0 else -1
    if j > 0:
        h = h[:j] + "\n" + HEAD + h[j:]
        print("patch-boot: penutup tab-terakhir + penanda waktu dipasang di <head>")
    else:
        print("::warning::patch-boot: <head> tidak ditemukan, patch tab terakhir dilewati")
else:
    print("patch-boot: <head> sudah dipatch")

if "ln-boot-restore" not in h and "ln-boot-js" in h:
    anchor = '<script src="./ln-guard.js"></script>'
    k = h.find(anchor)
    if k < 0:
        k = h.find('<script src="./ln-extras.js"')
    if k < 0:
        k = h.rfind("</body>")
    if k >= 0:
        h = h[:k] + BODY + h[k:]
        print("patch-boot: pemulihan tab dipasang setelah skrip utama")
    else:
        # tanpa bagian ini, atribut head akan lepas sendiri setelah 4 dtk -> aman, hanya tidak ada pemulihan
        print("::warning::patch-boot: titik sisip skrip tidak ditemukan, tab tidak dipulihkan")

if len(h) != n0:
    index.write_text(h, encoding="utf-8")

# ---------------------------------------------------------------- 3) ln-chatpush.js lebih cepat
if push.exists():
    s = push.read_text(encoding="utf-8")
    if "/*ln-fastpush*/" not in s:
        E = [("setTimeout(pendingCall, 1300);", "setTimeout(pendingCall, 150); /*ln-fastpush*/"),
             ("setTimeout(pending, 1200);", "setTimeout(pending, 150);")]
        miss = [a for a, b in E if a not in s]
        if miss:
            print("::warning::patch-boot: pola ln-chatpush.js tidak cocok, dilewati: %s" % miss)
        else:
            for a, b in E:
                s = s.replace(a, b, 1)
            push.write_text(s, encoding="utf-8")
            print("patch-boot: ln-chatpush.js memeriksa notifikasi menunggu dalam 0,15 dtk")
else:
    print("::warning::patch-boot: www/ln-chatpush.js tidak ada, dilewati")

print("patch-boot: index.html %d -> %d byte" % (n0, len(h)))
