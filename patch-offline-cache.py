#!/usr/bin/env python3
"""LNMusic — simpan hasil Pindai Musik supaya tidak minta scan lagi tiap aplikasi dibuka.

Masalah: ln-local.js menyimpan daftar lagu hanya di memori (lib=[], scanned=false). Setiap aplikasi
ditutup lalu dibuka, daftar kosong dan tab Offline memicu scan ulang.

Perbaikan (hanya salinan www/ln-local.js di dalam APK):
  - hasil scan disimpan ke localStorage (lnv2_libcache_v1)
  - saat aplikasi dibuka, daftar langsung dimuat dari cache (tanpa scan, tanpa izin)
  - kalau cache ada, scan senyap berjalan di belakang layar untuk menangkap lagu baru/terhapus
  - tombol "Pindai Musik" tetap bekerja seperti biasa

Jalankan SEBELUM minify-www.py:   python3 ../patch-offline-cache.py .
Aman dijalankan berulang."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
p = root / "www" / "ln-local.js"
if not p.exists():
    print("::warning::patch-offline-cache: www/ln-local.js tidak ada, dilewati")
    raise SystemExit(0)
s = p.read_text(encoding="utf-8")
if "lnv2_libcache_v1" in s:
    print("patch-offline-cache: sudah terpasang")
    raise SystemExit(0)

EDITS = [
    ("var btn = $('ln-offline-scan'); if (btn) { btn.disabled = true; btn.textContent = 'Memindai…'; }",
     "var btn = $('ln-offline-scan'); if (btn && !silent) { btn.disabled = true; btn.textContent = 'Memindai…'; }"),
    ("setStatus('Memindai penyimpanan internal dan SD Card…', 'loading');",
     "if (!silent) setStatus('Memindai penyimpanan internal dan SD Card…', 'loading');"),
    ("renderEmpty('Sedang mencari musik di perangkat…');",
     "if (!silent) renderEmpty('Sedang mencari musik di perangkat…');"),
    ("      scanned = true;\n      filter();",
     "      scanned = true;\n      cacheSave();\n      filter();"),
    ("      setStatus('Tidak dapat memindai: ' + ((err && err.message) || err), 'error');\n"
     "      renderEmpty('Periksa izin akses musik, lalu coba pindai lagi.');",
     "      if (silent && lib.length) return;   // scan senyap gagal: tetap pakai daftar tersimpan\n"
     "      setStatus('Tidak dapat memindai: ' + ((err && err.message) || err), 'error');\n"
     "      renderEmpty('Periksa izin akses musik, lalu coba pindai lagi.');"),
    ("    if (!LM) { setStatus('Capacitor aktif, tetapi plugin LocalMusic belum terdaftar di APK. Build APK perlu diperiksa.', 'error'); return; }",
     "    if (!LM) { setStatus('Capacitor aktif, tetapi plugin LocalMusic belum terdaftar di APK. Build APK perlu diperiksa.', 'error'); return; }\n"
     "    var hadCache = cacheLoad();"),
    ("    else { LM.getState().then(updatePlayer).catch(function () {}); }\n  }",
     "    else { LM.getState().then(updatePlayer).catch(function () {}); }\n"
     "    if (hadCache) setTimeout(function () { scan(true); }, 4000);   // segarkan daftar diam-diam\n  }"),
    ("  function scan() {\n    if (busy) return;",
     "  var CACHE_KEY = 'lnv2_libcache_v1';\n"
     "  function cacheSave() {\n"
     "    try { localStorage.setItem(CACHE_KEY, JSON.stringify({ t: Date.now(), items: lib })); } catch (e) {}\n"
     "  }\n"
     "  function cacheLoad() {\n"
     "    try {\n"
     "      var c = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null');\n"
     "      if (!c || !c.items || !c.items.length) return false;\n"
     "      lib = c.items; scanned = true; filter();\n"
     "      var push = function () { try { if (window.lnOfflineUI && window.lnOfflineUI.setLib) window.lnOfflineUI.setLib(lib); } catch (e) {} };\n"
     "      push(); setTimeout(push, 1500);\n"
     "      setStatus('Daftar lagu dimuat · ' + lib.length + ' lagu', 'success');\n"
     "      return true;\n"
     "    } catch (e) { return false; }\n"
     "  }\n"
     "  function scan(silent) {\n    silent = silent === true;   // listener click mengirim Event, bukan true\n    if (busy) return;"),
]
miss = [a[:60] for a, b in EDITS if a not in s]
if miss:
    print("::warning::patch-offline-cache: pola tidak cocok, dilewati (ln-local.js berubah?): %s" % miss)
    raise SystemExit(0)
for a, b in EDITS:
    s = s.replace(a, b, 1)
p.write_text(s, encoding="utf-8")
print("patch-offline-cache: cache daftar lagu dipasang di ln-local.js")
