#!/usr/bin/env python3
"""LNMusic — perbaiki izin notifikasi (Android 13/14+) untuk push chat.

Jalankan di GitHub Actions SETELAH android-overlay/apply-push.py & apply-call.py,
SEBELUM `npx cap sync android` (working dir = folder project):
    python3 ../patch-notif.py .

Masalah lama: izin POST_NOTIFICATIONS diminta diam-diam di register() (ln-push.js),
flag `asked` langsung true walau belum dijawab / plugin belum siap, dan kalau izin sudah
ditolak permanen tidak ada jalan ke Pengaturan -> token FCM terdaftar tapi push diblokir.

Perbaikan:
  Native : BackgroundPlay.openNotifSettings() membuka Pengaturan Notifikasi LNMusic.
  Web    : ensureNotif() -> cek izin, minta (hanya saat app di depan, sekali per sesi,
           `asked` baru true setelah ada jawaban), kalau ditolak permanen tawarkan
           buka Pengaturan (maks 1x/hari), cek ulang tiap app kembali ke depan.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
fail = False

# ---------- Native ----------
java = root / "android/app/src/main/java/com/lnmusic/app/BackgroundPlayPlugin.java"
if java.exists():
    j = java.read_text(encoding="utf-8")
    if "openNotifSettings" not in j:
        anchor = "  @PluginMethod\n  public void requestPerm(PluginCall call) {"
        if anchor not in j:
            print("::error::patch-notif: anchor requestPerm tidak ditemukan di BackgroundPlayPlugin.java")
            fail = True
        else:
            method = '''  @PluginMethod
  public void openNotifSettings(PluginCall call) {
    try {
      Intent i = new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS)
        .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, getContext().getPackageName());
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
      getContext().startActivity(i);
      call.resolve();
    } catch (Throwable e) { call.reject("gagal membuka pengaturan"); }
  }

'''
            j = j.replace(anchor, method + anchor, 1)
            java.write_text(j, encoding="utf-8")
            print("patch-notif: openNotifSettings ditambahkan")
    else:
        print("patch-notif: Java sudah dipatch")
else:
    print("::error::patch-notif: BackgroundPlayPlugin.java tidak ditemukan (jalankan setelah apply.py)")
    fail = True

# ---------- Web ----------
push = root / "www/ln-push.js"
if push.exists():
    s = push.read_text(encoding="utf-8")
    if "ensureNotif" not in s:
        old_decl = "    var registered = '', asked = false, busy = false;\n"
        old_perm = ("      var perm = (!asked && BP && BP.requestPerm) ? BP.requestPerm().catch(function () {}) : Promise.resolve();\n"
                    "      asked = true;\n")
        if old_decl not in s or old_perm not in s:
            print("::error::patch-notif: kode register() di ln-push.js berubah, patch dibatalkan")
            fail = True
        else:
            new_decl = old_decl + r'''
    // Izin notifikasi (Android 13+): cek -> minta (sekali per sesi, saat app di depan) -> arahkan ke Pengaturan
    function notifSettingsHint() {
      try {
        var k = 'ln_notif_settings_asked', last = +localStorage.getItem(k) || 0;
        if (Date.now() - last < 86400000) return;
        localStorage.setItem(k, String(Date.now()));
      } catch (e) {}
      setTimeout(function () {
        if (window.confirm('Notifikasi LNMusic belum aktif, jadi pesan baru tidak akan muncul saat app ditutup. Buka pengaturan notifikasi sekarang?'))
          BP.openNotifSettings().catch(function () {});
      }, 600);
    }
    function ensureNotif() {
      if (!BP || !BP.checkPerm) return Promise.resolve(false);          // plugin belum siap: coba lagi nanti
      return BP.checkPerm().then(function (r) {
        if (r && r.granted) return true;
        if (asked || window.__lnBg || document.hidden) return false;    // sudah ditanya sesi ini / app tidak di depan
        var t0 = Date.now();
        return BP.requestPerm().then(function (r2) {
          asked = true;                                                 // baru true setelah ada jawaban
          if (r2 && r2.granted) return true;
          if (Date.now() - t0 < 400 && BP.openNotifSettings) notifSettingsHint();   // ditolak seketika = dialog sudah diblokir sistem
          return false;
        });
      }).catch(function () { return false; });
    }
    window.addEventListener('ln-fg', function () { setTimeout(function () { try { register(); } catch (e) {} }, 600); });
'''
            s = s.replace(old_decl, new_decl, 1)
            s = s.replace(old_perm, "      var perm = ensureNotif();\n", 1)
            push.write_text(s, encoding="utf-8")
            print("patch-notif: ln-push.js dipatch")
    else:
        print("patch-notif: ln-push.js sudah dipatch")
else:
    print("::error::patch-notif: www/ln-push.js tidak ada (jalankan setelah patch-push.py)")
    fail = True

sys.exit(1 if fail else 0)
