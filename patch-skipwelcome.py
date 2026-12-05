#!/usr/bin/env python3
"""LNMusic — APK: layar Welcome (web) tidak dipakai lagi.

Di APK, layar sambutan sudah diganti login native (LoginActivity), jadi Welcome web yang muncul
setelah login itu dobel. Patch ini (hanya salinan di dalam APK):
  1. index.html: di paling awal <head> menandai ln_welcome_v1 = '1' (sebelum penutup layar
     Welcome dari patch-startup.py membaca flag itu, jadi tidak ada layar hijau kosong juga).
  2. ln-welcome.js: tidak menampilkan Welcome otomatis (lnShowWelcome() manual tetap ada).

Jalankan di GitHub Actions, di folder project, SETELAH patch-startup.py:
    python3 ../patch-skipwelcome.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
index = root / "www" / "index.html"
wjs = root / "www" / "ln-welcome.js"

SNIP = ('<script id="ln-skipwelcome">try{localStorage.setItem("ln_welcome_v1","1")}catch(e){}</script>\n')

if index.exists():
    h = index.read_text(encoding="utf-8")
    if "ln-skipwelcome" not in h:
        i = h.find("<head")
        j = h.find(">", i) + 1 if i >= 0 else -1
        if j > 0:
            index.write_text(h[:j] + "\n" + SNIP + h[j:], encoding="utf-8")
            print("patch-skipwelcome: flag Welcome ditandai sudah dilihat")
        else:
            print("::warning::patch-skipwelcome: <head> tidak ditemukan di index.html")
else:
    print("::warning::patch-skipwelcome: www/index.html tidak ada")

if wjs.exists():
    s = wjs.read_text(encoding="utf-8")
    old = "  if (!seen()) {\n    // tunggu splash"
    if old in s and "__lnSkipWelcome" not in s:
        s = s.replace(old, "  if (!seen() && !window.__lnSkipWelcome) {\n    // tunggu splash", 1)
        s = s.replace("window.__lnWelcome = 1;", "window.__lnWelcome = 1;\n  window.__lnSkipWelcome = 1;   // APK: login native menggantikan sambutan", 1)
        wjs.write_text(s, encoding="utf-8")
        print("patch-skipwelcome: ln-welcome.js tidak auto-tampil")
    elif "__lnSkipWelcome" not in s:
        print("::warning::patch-skipwelcome: ln-welcome.js berubah bentuk, hanya flag localStorage yang dipakai")
