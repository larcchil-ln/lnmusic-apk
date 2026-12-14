#!/usr/bin/env python3
"""LNMusic — APK: rak Beranda tampil dari cache lebih lama (tidak kosong / skeleton menunggu jaringan).

Sudah ada (patch-perf.py): rak trending dan rak lagu memakai cache dulu, tapi cache hanya dipakai maksimal 3 hari.
Belum ada: rak "Pilihan lagu hari ini" (ln-mixes.js) hanya memakai cache maksimal 12 jam; lewat itu tampil
kerangka (skeleton) sampai /api/mixes selesai.

Yang dilakukan (HANYA salinan www di dalam APK):
  1) ln-mixes.js: cache dipakai sampai 7 hari (sebelumnya 12 jam). Tetap disegarkan di belakang layar bila
     lebih dari 30 menit. Hasil segar yang isinya sama tidak menggambar ulang rak (tidak berkedip).
  2) index.html: cache rak trending & rak lagu dipakai sampai 30 hari (sebelumnya 3 hari). Selama cache masih
     ada, tampilan lama langsung muncul lalu diganti hasil baru begitu jaringan selesai.

Jalankan SETELAH patch-perf.py dan SEBELUM minify-www.py:
    python3 ../patch-homecache.py .
Aman dijalankan berulang."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
www = root / "www"

# ---------------------------------------------------------------- 1) ln-mixes.js
mx = www / "ln-mixes.js"
if mx.exists():
    s = mx.read_text(encoding="utf-8")
    if "/*ln-hc*/" in s:
        print("patch-homecache: ln-mixes.js sudah dipatch")
    else:
        E = [
            ("STALE = 12 * 3600 * 1000;", "STALE = 7 * 24 * 3600 * 1000; /*ln-hc*/"),
            ("mixes = j.mixes; ready = true; render();",
             "var same = ready && JSON.stringify(mixes) === JSON.stringify(j.mixes); mixes = j.mixes; ready = true; if (!same) render();"),
        ]
        miss = [a for a, b in E if a not in s]
        if miss:
            print("::warning::patch-homecache: pola ln-mixes.js tidak cocok, dilewati: %s" % miss)
        else:
            for a, b in E:
                s = s.replace(a, b, 1)
            mx.write_text(s, encoding="utf-8")
            print("patch-homecache: ln-mixes.js memakai cache sampai 7 hari, tanpa gambar ulang bila isi sama")
else:
    print("::warning::patch-homecache: www/ln-mixes.js tidak ada, dilewati")

# ---------------------------------------------------------------- 2) index.html (setelah patch-perf)
index = www / "index.html"
if index.exists():
    h = index.read_text(encoding="utf-8")
    if "/*ln-swr*/" not in h:
        print("::warning::patch-homecache: patch-perf belum dijalankan (penanda ln-swr tidak ada), TTL 30 hari dilewati")
    elif "/*ln-hc2*/" in h:
        print("patch-homecache: index.html sudah dipatch")
    else:
        E = [
            ("c.d.id.length && Date.now() - c.t < 3 * 864e5) { top50 = c.d; hit = true;",
             "c.d.id.length && Date.now() - c.t < 30 * 864e5) { /*ln-hc2*/ top50 = c.d; hit = true;"),
            ("c.d.length && Date.now() - c.t < 3 * 864e5) { shelves = c.d; hit = true;",
             "c.d.length && Date.now() - c.t < 30 * 864e5) { shelves = c.d; hit = true;"),
        ]
        miss = [a[:60] for a, b in E if a not in h]
        if miss:
            print("::warning::patch-homecache: pola cache index.html tidak cocok, dilewati: %s" % miss)
        else:
            for a, b in E:
                h = h.replace(a, b, 1)
            index.write_text(h, encoding="utf-8")
            print("patch-homecache: cache rak trending & rak lagu dipakai sampai 30 hari")
else:
    print("::warning::patch-homecache: www/index.html tidak ada")
