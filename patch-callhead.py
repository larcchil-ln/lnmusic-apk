#!/usr/bin/env python3
"""LNMusic APK: header layar telepon dirapikan.

  - Tulisan "Panggilan suara" (titik hijau + status) ada di TENGAH.
  - Tombol kembali / minimalkan pindah ke KIRI, ikonnya diganti panah-kiri (chevron) yang lebih modern,
    bentuk bulat kaca.
  - Seluruh header dinaikkan: jaraknya sekarang tepat di bawah status bar (tinggi status bar dikirim
    dari MainActivity lewat variabel CSS --ln-sbt, lihat patch-edge.py + patch-callcool.py).
  Hanya berlaku untuk layar telepon penuh; mode pil (minimized) dan video call tidak berubah.

Yang diubah (hanya salinan di dalam APK): www/chat.html.
Jalankan di folder project SETELAH patch-callcool.py dan SEBELUM minify:
    python3 ../patch-callhead.py .
Aman dijalankan berulang.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    print("::error::patch-callhead: www/chat.html tidak ditemukan")
    raise SystemExit(1)

c = chat.read_text(encoding="utf-8")
if 'id="ln-callhead"' in c:
    print("patch-callhead: sudah dipatch, dilewati")
    raise SystemExit(0)

# 1) ikon tombol kembali: panah kanan -> chevron kiri
OLD_ICON = '<svg viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg></button>'
NEW_ICON = '<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button>'
if c.count(OLD_ICON) != 1:
    print("::error::patch-callhead: ikon tombol minimalkan tidak ditemukan / tidak unik; kode berubah, patch dibatalkan")
    raise SystemExit(1)
c = c.replace(OLD_ICON, NEW_ICON, 1)

# 2) CSS: hanya layar telepon penuh (bukan pil / video)
CSS = ('<style id="ln-callhead">'
       '#cl:not(.minimized):not(.vid){padding-top:calc(env(safe-area-inset-top,0px) + var(--ln-sbt,0px) + 12px)}'
       '#cl:not(.minimized) .cl-top{position:relative;justify-content:center;min-height:44px}'
       '#cl:not(.minimized) .cl-top-state{justify-content:center;text-align:center;font-size:15px}'
       '#cl:not(.minimized) .cl-minimize{position:absolute;left:0;top:50%;transform:translateY(-50%);width:44px;height:44px;border-radius:50%;'
       'background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.16);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}'
       '#cl:not(.minimized) .cl-minimize svg{width:24px;height:24px;stroke-width:2.4}'
       '#cl:not(.minimized) .cl-minimize:active{background:rgba(255,255,255,.2)}'
       '</style>\n')
k = c.find("</head>")
if k < 0:
    print("::error::patch-callhead: </head> tidak ditemukan")
    raise SystemExit(1)
c = c[:k] + CSS + c[k:]
chat.write_text(c, encoding="utf-8")
print("patch-callhead: header telepon: label tengah, tombol kembali kiri (chevron), posisi dinaikkan")
