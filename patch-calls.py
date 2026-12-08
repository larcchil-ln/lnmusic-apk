#!/usr/bin/env python3
"""LNMusic APK: tab atas "Chat | Status | Telepon" + riwayat panggilan di dalam chat.html.

  - Header jadi 3 tab bulat (tab aktif hijau + label), tombol profil tetap di kanan.
  - Tab Status  : daftar status (milik sendiri + teman), titik hijau bila ada yang belum dilihat.
  - Tab Telepon : riwayat panggilan suara dibaca dari pesan "📞 ..." yang sudah dicatat aplikasi
                  (masuk / keluar / tak terjawab merah / ditolak, durasi, panggilan beruntun digabung "(3)"),
                  tombol telepon untuk menelepon balik, badge merah = jumlah panggilan tak terjawab baru.
  - Tidak butuh tabel baru.

Jalankan SETELAH patch-status.py dan SEBELUM minify:
    python3 ../patch-calls.py .
Aman dijalankan berulang.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
chat = root / "www" / "chat.html"
if not chat.exists():
    chat = root / "chat.html"
if not chat.exists():
    raise SystemExit("patch-calls: chat.html tidak ditemukan")

js = (pathlib.Path(__file__).resolve().parent / "status" / "ln-calls.js").read_text(encoding="utf-8")
if "</script" in js.lower():
    raise SystemExit("patch-calls: ln-calls.js tidak boleh berisi </script>")

h = chat.read_text(encoding="utf-8")
if "/* LN STATUS UI */" not in h:
    raise SystemExit("patch-calls: jalankan patch-status.py dulu")
if "/* LN TABS & CALLS UI */" in h:
    print("patch-calls: sudah terpasang, dilewati")
    sys.exit(0)

anchor = "function tellOpen(){"
if h.count(anchor) != 1:
    raise SystemExit("patch-calls: anchor '%s' harus tepat 1" % anchor)

chat.write_text(h.replace(anchor, js + "\n" + anchor, 1), encoding="utf-8")
print("patch-calls: OK")
