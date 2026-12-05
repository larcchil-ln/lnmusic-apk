#!/usr/bin/env python3
"""LNMusic — APK: ketik di LNChat tanpa delay (hanya salinan chat.html di dalam APK).

Penyebab ketikan terasa tertinggal:
  1. grow() dipanggil di SETIAP ketukan huruf: style.height='auto' lalu baca scrollHeight memaksa
     browser menghitung ulang layout seluruh layar chat (daftar pesan ikut) tiap huruf.
  2. syncBtn() menulis atribut tombol kirim tiap ketukan walau isinya tidak berubah.
  3. Header chat dan bar sematan memakai backdrop-filter blur yang digambar ulang di atas daftar pesan.

Yang dilakukan:
  - Kolom ketik memakai CSS field-sizing:content (WebView Chromium 123+): tinggi menyesuaikan sendiri
    tanpa JS dan tanpa paksa-layout. WebView lama tetap memakai cara lama (cadangan).
  - syncBtn() hanya menyentuh DOM kalau statusnya (kirim/mikrofon) benar-benar berubah.
  - Blur di header chat dan bar sematan dimatikan (latarnya sudah hampir pekat).

Jalankan di GitHub Actions, di folder project, SEBELUM minify:
    python3 ../patch-chatperf.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    print("::warning::patch-chatperf: www/chat.html tidak ada, dilewati")
    raise SystemExit(0)

h = chat.read_text(encoding="utf-8")
if "ln-chatperf-css" in h:
    print("patch-chatperf: sudah dipatch")
    raise SystemExit(0)

CSS = ('<style id="ln-chatperf-css">'
       '@supports (field-sizing:content){.pill textarea{field-sizing:content;min-height:calc(1.4em + 26px);max-height:130px}}'
       '.ch,.pbn{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}'
       '.ch{background:rgba(10,14,12,.97)!important}.pbn{background:rgba(16,22,18,.98)!important}'
       '</style>\n')

OLD_GROW = "function grow(){var t=$('txt');t.style.height='auto';t.style.height=Math.min(t.scrollHeight,130)+'px';syncBtn()}"
NEW_GROW = ("var LNFS=!!(window.CSS&&CSS.supports&&CSS.supports('field-sizing','content'));\n"
            "function grow(){var t=$('txt');"
            "if(LNFS){if(t.style.height)t.style.height='';syncBtn();return}"
            "t.style.height='auto';t.style.height=Math.min(t.scrollHeight,130)+'px';syncBtn()}")

OLD_SYNC = ("  var b=$('snd'),has=!!rc||!!$('txt').value.trim();\n"
            "  b.dataset.m=has?'send':'mic';\n"
            "  b.setAttribute('aria-label',rc?'Kirim pesan suara':has?'Kirim':'Rekam pesan suara');")
NEW_SYNC = ("  var b=$('snd'),has=!!rc||/\\S/.test($('txt').value);\n"
            "  var m=has?'send':'mic',lb=rc?'Kirim pesan suara':has?'Kirim':'Rekam pesan suara';\n"
            "  if(b.dataset.m===m&&b.__lb===lb)return;\n"
            "  b.dataset.m=m;b.__lb=lb;\n"
            "  b.setAttribute('aria-label',lb);")

changed = []
if OLD_GROW in h:
    h = h.replace(OLD_GROW, NEW_GROW, 1); changed.append("grow")
else:
    print("::warning::patch-chatperf: grow() berubah bentuk, dilewati")
if OLD_SYNC in h:
    h = h.replace(OLD_SYNC, NEW_SYNC, 1); changed.append("syncBtn")
else:
    print("::warning::patch-chatperf: syncBtn() berubah bentuk, dilewati")
i = h.find("</head>")
if i < 0:
    print("::warning::patch-chatperf: </head> tidak ditemukan"); raise SystemExit(0)
h = h[:i] + CSS + h[i:]
chat.write_text(h, encoding="utf-8")
print("patch-chatperf: ketik chat dipercepat (" + ", ".join(changed) + ", css)")
