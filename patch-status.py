#!/usr/bin/env python3
"""LNMusic APK: Status 24 jam ala WhatsApp (foto, video, teks) di dalam chat.html.

Yang ditambahkan (hanya salinan di dalam APK; web Vercel tidak tersentuh):
  - Baris status di atas daftar chat: "Status saya" (+) dan status teman dengan cincin hijau/abu-abu.
  - Penampil layar penuh: progress bar, ketuk kiri/kanan, tahan = jeda, geser bawah = tutup,
    jumlah & daftar yang melihat, hapus status sendiri.
  - Pembuat status: foto/video (maks 30 dtk, 40 MB) dengan keterangan, atau teks dengan warna latar.
  - Kedaluwarsa 24 jam; media status milik sendiri yang kedaluwarsa dibersihkan otomatis saat app dibuka.

Prasyarat: jalankan status/status.sql sekali di Supabase (SQL Editor).
Jalankan di folder project, SETELAH patch-chatselect.py dan SEBELUM minify:
    python3 ../patch-status.py .
Aman dijalankan berulang. Tombol lain (mis. ikon lingkaran putus-putus) bisa membuka status
dengan atribut data-ln-status, atau panggil window.lnStatus.open() / .create().
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
chat = root / "www" / "chat.html"
if not chat.exists():
    chat = root / "chat.html"
if not chat.exists():
    raise SystemExit("patch-status: chat.html tidak ditemukan")

src = pathlib.Path(__file__).resolve().parent / "status" / "ln-status.js"
js = src.read_text(encoding="utf-8")
if "</script" in js.lower():
    raise SystemExit("patch-status: ln-status.js tidak boleh berisi </script>")

h = chat.read_text(encoding="utf-8")
if "/* LN STATUS UI */" in h:
    print("patch-status: sudah terpasang, dilewati")
    sys.exit(0)

anchor = "function tellOpen(){"
n = h.count(anchor)
if n != 1:
    raise SystemExit("patch-status: anchor '%s' ditemukan %d kali (harus 1)" % (anchor, n))

h = h.replace(anchor, js + "\n" + anchor, 1)
chat.write_text(h, encoding="utf-8")
print("patch-status: OK")
