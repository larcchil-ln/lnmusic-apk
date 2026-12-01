#!/usr/bin/env python3
"""LNMusic — hilangkan layar splash tambahan supaya app langsung masuk.

Jalankan di GitHub Actions SETELAH android-overlay/apply*.py dan SEBELUM `npx cap sync android`:
    python3 patch-splash.py project

Yang dilakukan:
  1. Web (project/www/index.html): buang overlay #ln-launch (logo + gradien putih->hijau yang
     sengaja ditahan min. 1,1 detik + menunggu window.load) dan overlay #splash.
     Hanya mengubah salinan di dalam APK; website asli tidak tersentuh.
  2. Native (styles.xml): splash sistem Android dibuat instan (tanpa animasi / tanpa jeda).
     Android 12+ selalu menampilkan splash sistem sepersekian detik; itu tidak bisa dimatikan,
     tapi durasi animasinya bisa dinolkan.
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
www = root / "www"

# ---------- 1) Web ----------
index = www / "index.html"
if index.exists():
    h = index.read_text(encoding="utf-8")
    n0 = len(h)
    # div overlay + script penahannya
    h = re.sub(r'\s*<div id="ln-launch"[^>]*>.*?</div>', "", h, count=1, flags=re.S)
    h = re.sub(r"\s*<script>\(function\(\)\{var e=document\.getElementById\('ln-launch'\).*?</script>", "", h, count=1, flags=re.S)
    # jaring pengaman: kalau markup berubah, CSS ini tetap menyembunyikannya
    css = ('<style id="ln-nosplash">#ln-launch,#splash{display:none!important}</style>')
    if "ln-nosplash" not in h:
        h = h.replace("</head>", css + "\n</head>", 1)
    index.write_text(h, encoding="utf-8")
    print("patch-splash: index.html dibersihkan (%d -> %d byte)" % (n0, len(h)))
else:
    print("::warning::patch-splash: www/index.html tidak ada")

# ---------- 2) Native ----------
styles = root / "android/app/src/main/res/values/styles.xml"
if styles.exists():
    st = styles.read_text(encoding="utf-8")
    m = re.search(r'(<style name="AppTheme\.NoActionBarLaunch"[^>]*>)(.*?)(</style>)', st, re.S)
    if m and "windowSplashScreenAnimationDuration" not in m.group(2):
        add = '\n        <item name="windowSplashScreenAnimationDuration">0</item>\n    '
        st = st[:m.end(2)] + add + st[m.end(2):]
        styles.write_text(st, encoding="utf-8")
        print("patch-splash: splash native dibuat instan")
    else:
        print("patch-splash: tema splash native tidak ditemukan / sudah diubah (dilewati)")
else:
    print("::warning::patch-splash: styles.xml tidak ditemukan")
