#!/usr/bin/env python3
"""LNMusic APK: foto "sekali lihat" tidak bisa di-screenshot / direkam layar.

Cara kerja: selama penampil foto "sekali lihat" terbuka, jendela app diberi FLAG_SECURE
(Android memblokir screenshot, rekam layar, dan pratinjau recent-apps). Begitu ditutup, flag dilepas
supaya screenshot di bagian lain app tetap normal.

Yang diubah (hanya salinan di dalam APK):
  1. android/.../LnSecurePlugin.java (plugin baru)
  2. MainActivity.java : registerPlugin(LnSecurePlugin.class)
  3. www/chat.html : zoom(u, once, ...) menyalakan flag kalau once=true; zoomClose() mematikannya
     (Capacitor dicari juga di window.parent karena chat.html hidup di dalam iframe)

Jalankan di folder project SETELAH patch-share.py dan SEBELUM minify:
    python3 ../patch-secure.py .
Aman dijalankan berulang."""
import pathlib
import re
import shutil
import sys

here = pathlib.Path(__file__).resolve().parent
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
java_dir = root / "android/app/src/main/java/com/lnmusic/app"
main_java = java_dir / "MainActivity.java"
chat = root / "www" / "chat.html"


def die(msg):
    print("::error::patch-secure: " + msg)
    raise SystemExit(1)


# ---------- 1) plugin ----------
src = here / "secure" / "LnSecurePlugin.java"
if not src.exists():
    die("secure/LnSecurePlugin.java tidak ada di repo")
if not java_dir.exists():
    die("folder java app belum ada (jalankan setelah android-overlay/apply.py)")
shutil.copy(src, java_dir / "LnSecurePlugin.java")

# ---------- 2) MainActivity ----------
if not main_java.exists():
    die("MainActivity.java tidak ditemukan")
m = main_java.read_text(encoding="utf-8")
if "LnSecurePlugin" not in m:
    if "super.onCreate(savedInstanceState);" not in m:
        die("titik super.onCreate di MainActivity tidak ditemukan")
    m = m.replace("super.onCreate(savedInstanceState);",
                  "registerPlugin(LnSecurePlugin.class);\n    super.onCreate(savedInstanceState);", 1)
    main_java.write_text(m, encoding="utf-8")
    print("patch-secure: MainActivity dipatch")
else:
    print("patch-secure: MainActivity sudah dipatch, dilewati")

# ---------- 3) chat.html ----------
if not chat.exists():
    die("www/chat.html tidak ditemukan")
c = chat.read_text(encoding="utf-8")
if "lnSecure(" in c:
    print("patch-secure: chat.html sudah dipatch, dilewati")
else:
    zm = re.search(r"function zoom\(u,once([^)]*)\)\{", c)
    if not zm or c.count("function zoomClose(){") != 1:
        die("fungsi zoom()/zoomClose() di chat.html tidak ditemukan / berubah")
    # chat.html berjalan di dalam <iframe id="ln-chat-frame"> milik index.html; objek Capacitor ada di
    # window.parent, bukan di iframe. Tanpa fallback ke parent, FLAG_SECURE tidak pernah menyala.
    HELPER = ("function lnSecure(on){try{var C=window.Capacitor||(window.parent!==window&&window.parent.Capacitor);"
              "var P=C&&((C.Plugins&&C.Plugins.LnSecure)||(C.registerPlugin&&C.registerPlugin('LnSecure')));"
              "if(P&&P.setSecure){var r=P.setSecure({on:!!on});if(r&&r.catch)r.catch(function(){})}}catch(e){}}\n")
    c = c.replace(zm.group(0), HELPER + zm.group(0) + "lnSecure(!!once);", 1)
    c = c.replace("function zoomClose(){", "function zoomClose(){lnSecure(false);", 1)
    chat.write_text(c, encoding="utf-8")
    print("patch-secure: chat.html dipatch (flag aman hanya untuk foto sekali lihat)")

print("patch-secure: selesai")
