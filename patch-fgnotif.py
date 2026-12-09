#!/usr/bin/env python3
"""LNMusic — notifikasi chat native tetap muncul walau app sedang dibuka; notifikasi di dalam app dihapus.

Jalankan di GitHub Actions SETELAH android-overlay/apply-push.py (dan patch-notif.py),
SEBELUM minify-www.py / `npx cap sync android` (working dir = folder project):
    python3 ../patch-fgnotif.py .

Sebelumnya:
  Native : pesan 'sbchat' hanya ditampilkan kalau LnPushPlugin.fg == false (app di latar belakang).
  Web    : app terbuka -> toast di chat.html + banner 'ln-ctoast' di ln-redesign.js.

Sekarang:
  Native : notifikasi sistem (heads-up, tombol Balas / Tandai dibaca) selalu muncul.
  Web    : di APK, toast & banner dalam app untuk pesan masuk dimatikan (browser biasa tidak berubah).
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
fail = False


def patch(path, pairs, label):
    """pairs = [(lama, baru)]; semua anchor harus ada, kalau tidak patch dibatalkan."""
    global fail
    if not path.exists():
        print(f"::error::patch-fgnotif: {label} tidak ditemukan ({path})")
        fail = True
        return
    s = path.read_text(encoding="utf-8")
    changed = False
    for old, new in pairs:
        if new in s:
            continue                      # sudah dipatch
        if old not in s:
            print(f"::error::patch-fgnotif: anchor tidak ditemukan di {label}: {old[:70]!r}")
            fail = True
            return
        s = s.replace(old, new, 1)
        changed = True
    if changed:
        path.write_text(s, encoding="utf-8")
        print(f"patch-fgnotif: {label} dipatch")
    else:
        print(f"patch-fgnotif: {label} sudah dipatch")


# ---------- Native: jangan tahan notifikasi saat app di depan ----------
patch(
    root / "android/app/src/main/java/com/lnmusic/app/LnFcmService.java",
    [(
        '    } else if ("sbchat".equals(type)) {                         // pesan chat (Supabase): tampil hanya kalau app tidak sedang dibuka\n'
        '      if (!LnPushPlugin.fg) {\n',
        '    } else if ("sbchat".equals(type)) {                         // pesan chat (Supabase): notifikasi sistem SELALU tampil, termasuk saat app dibuka\n'
        '      {\n',
    )],
    "LnFcmService.java",
)

# ---------- Web: matikan notifikasi di dalam app (khusus APK) ----------
patch(
    root / "www/chat.html",
    [(
        "  if(seen()&&cur&&cur.id===m.conversation_id)return;      // sedang dibaca langsung\n",
        "  if(seen()&&cur&&cur.id===m.conversation_id)return;      // sedang dibaca langsung\n"
        "  if(native)return;                                       // APK: notifikasi cukup dari notifikasi native (tanpa toast / banner dalam app)\n",
    )],
    "www/chat.html",
)

patch(
    root / "www/ln-redesign.js",
    [(
        "if (d.msg) { if (document.hidden) chatSys(d.msg); else chatToast(d.msg); }",
        "if (d.msg && !APK) { if (document.hidden) chatSys(d.msg); else chatToast(d.msg); }",
    )],
    "www/ln-redesign.js",
)

sys.exit(1 if fail else 0)
