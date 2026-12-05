#!/usr/bin/env python3
"""LNMusic — login NATIVE Android (menggantikan gerbang login web di dalam APK).

Jalankan di GitHub Actions, di folder project, SETELAH `npx cap add android` + android-overlay/apply.py
dan SEBELUM `minify-www.py` / `npx cap sync android`:
    python3 ../patch-nativelogin.py .

Yang dilakukan:
  1. Menyalin native-login/LoginActivity.java dan NativeAuthPlugin.java ke project Android.
  2. MainActivity: mendaftarkan plugin NativeAuth.
  3. AndroidManifest: LoginActivity menjadi activity peluncur (MainActivity tidak lagi LAUNCHER).
     Kalau sesi sudah ada, LoginActivity langsung meneruskan ke MainActivity tanpa tampil.
  4. www/ln-auth.js (hanya salinan di dalam APK): di APK, gerbang web diganti login native.
     - sesi dari login native dipasang ke localStorage (hanya bila belum ada, supaya token yang sudah
       diperbarui LNChat tidak tertimpa)
     - tombol Keluar / sesi hilang -> kembali ke layar login native
     Kalau plugin tidak tersedia, gerbang web lama tetap dipakai sebagai cadangan.

Aman dijalankan berulang (ditandai marker).
"""
import pathlib
import re
import shutil
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
here = pathlib.Path(__file__).resolve().parent
src = here / "native-login"
java_dir = root / "android/app/src/main/java/com/lnmusic/app"
manifest = root / "android/app/src/main/AndroidManifest.xml"
main_java = java_dir / "MainActivity.java"
auth_js = root / "www/ln-auth.js"


def die(msg):
    print("::error::patch-nativelogin: " + msg)
    raise SystemExit(1)


# ---------- 1) file Java ----------
for name in ("LoginActivity.java", "NativeAuthPlugin.java"):
    if not (src / name).exists():
        die(f"native-login/{name} tidak ditemukan di repo")
if not java_dir.exists():
    die("folder Java project Android belum ada (jalankan setelah `npx cap add android`)")
for name in ("LoginActivity.java", "NativeAuthPlugin.java"):
    shutil.copy(src / name, java_dir / name)
print("patch-nativelogin: LoginActivity + NativeAuthPlugin disalin")

# logo LNMusic asli untuk layar login native (cadangan: tanda equalizer bila file tidak ada)
logo_src = root / "www/icons/splash-logo.png"
res_dir = root / "android/app/src/main/res/drawable-nodpi"
if logo_src.exists():
    res_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(logo_src, res_dir / "ln_login_logo.png")
    print("patch-nativelogin: logo ln_login_logo.png disalin")
else:
    print("::warning::patch-nativelogin: www/icons/splash-logo.png tidak ada, login memakai tanda cadangan")

# ---------- 2) MainActivity ----------
if not main_java.exists():
    die("MainActivity.java tidak ditemukan (jalankan setelah android-overlay/apply.py)")
m = main_java.read_text(encoding="utf-8")
if "NativeAuthPlugin.class" not in m:
    if "registerPlugin(LocalMusicPlugin.class);" in m:
        m = m.replace("registerPlugin(LocalMusicPlugin.class);",
                      "registerPlugin(LocalMusicPlugin.class);\n    registerPlugin(NativeAuthPlugin.class);", 1)
    elif "super.onCreate(savedInstanceState);" in m:
        m = m.replace("super.onCreate(savedInstanceState);",
                      "registerPlugin(NativeAuthPlugin.class);\n    super.onCreate(savedInstanceState);", 1)
    else:
        die("titik pasang registerPlugin di MainActivity tidak ditemukan")
    main_java.write_text(m, encoding="utf-8")
    print("patch-nativelogin: plugin NativeAuth didaftarkan di MainActivity")

# ---------- 3) Manifest ----------
if not manifest.exists():
    die("AndroidManifest.xml tidak ditemukan")
t = manifest.read_text(encoding="utf-8")
if ".LoginActivity" not in t:
    # buang filter MAIN/LAUNCHER dari MainActivity
    am = re.search(r'(<activity\b[^>]*android:name="[^"]*MainActivity"[^>]*>)(.*?)(</activity>)', t, re.S)
    if not am:
        die("blok <activity> MainActivity tidak ditemukan di manifest")
    inner = am.group(2)
    inner2 = re.sub(r'<intent-filter>(?:(?!</intent-filter>).)*?android\.intent\.action\.MAIN(?:(?!</intent-filter>).)*?</intent-filter>\s*',
                    "", inner, count=1, flags=re.S)
    if inner2 == inner:
        die("filter MAIN/LAUNCHER di MainActivity tidak ditemukan")
    t = t[:am.start(2)] + inner2 + t[am.end(2):]
    login = (
        '        <activity android:name=".LoginActivity"\n'
        '            android:exported="true"\n'
        '            android:theme="@style/AppTheme.NoActionBar"\n'
        '            android:screenOrientation="portrait"\n'
        '            android:windowSoftInputMode="adjustResize"\n'
        '            android:configChanges="orientation|screenSize|smallestScreenSize|screenLayout|keyboard|keyboardHidden|uiMode">\n'
        '            <intent-filter>\n'
        '                <action android:name="android.intent.action.MAIN" />\n'
        '                <category android:name="android.intent.category.LAUNCHER" />\n'
        '            </intent-filter>\n'
        '        </activity>\n'
    )
    t = t.replace("</application>", login + "    </application>", 1)
    manifest.write_text(t, encoding="utf-8")
    print("patch-nativelogin: LoginActivity dijadikan peluncur di manifest")

# ---------- 4) ln-auth.js (salinan di APK) ----------
if not auth_js.exists():
    print("::warning::patch-nativelogin: www/ln-auth.js tidak ada, bagian web dilewati")
    raise SystemExit(0)
j = auth_js.read_text(encoding="utf-8")
if "__lnNativeAuth" in j:
    print("patch-nativelogin: ln-auth.js sudah dipatch")
    raise SystemExit(0)

HELPERS = r'''  // ---- login native (APK): sesi dari LoginActivity, gerbang web hanya cadangan ----  /*__lnNativeAuth*/
  var webGate = false;
  function nativeAuth() { try { return (window.Capacitor && Capacitor.Plugins && Capacitor.Plugins.NativeAuth) || null; } catch (e) { return null; } }
  function nativeInject(r) {
    try {
      if (!r || !r.session || !r.cfg || !r.cfg.url) return;
      var ref = new URL(r.cfg.url).hostname.split('.')[0], k = 'sb-' + ref + '-auth-token';
      localStorage.setItem('ln_chat_cfg', JSON.stringify({ url: r.cfg.url, key: r.cfg.key }));
      if (!localStorage.getItem(k)) localStorage.setItem(k, JSON.stringify(r.session));   // jangan timpa token yang sudah diperbarui
    } catch (e) {}
  }
  function openChatOnce() {
    var tries = 0;
    (function go() {
      try {
        if (window.__userNav) return;   // pengguna sudah memilih tab sendiri
        var t = document.getElementById('tab-chat');
        if (typeof window.switchTab === 'function' && t) { if (t.classList.contains('hidden')) window.switchTab('chat'); if (++tries >= 3) return; }
        else if (++tries >= 8) return;
      } catch (e) { return; }
      setTimeout(go, tries < 3 ? 700 : 400);
    })();
  }
  function nativeArm(NA) {
    var q = new URLSearchParams(location.search);
    if (q.get('room') || q.get('join') === '1') return;   // tamu dari link undangan room tidak perlu akun
    NA.getSession().then(function (r) {
      nativeInject(r);
      if (!hasSession()) { NA.logout(); return; }
      if (r && r.fresh) openChatOnce();   // baru login: langsung ke tab Chat
    }).catch(function () {
      if (hasSession()) return;
      webGate = true; build(); show(true);               // plugin bermasalah: pakai gerbang web lama
    });
  }
'''

n_show = len(re.findall(r"function show\(instant\) \{", j))
n_arm = len(re.findall(r"function arm\(\) \{", j))
if n_show != 1 or n_arm != 1:
    print(f"::warning::patch-nativelogin: ln-auth.js berubah bentuk (show={n_show}, arm={n_arm}); "
          "bagian web dilewati, gerbang web lama tetap dipakai")
    raise SystemExit(0)

j = j.replace("function show(instant) {",
              "function show(instant) {\n    var NA = webGate ? null : nativeAuth(); if (NA) { NA.logout(); return; }", 1)
j = j.replace("function arm() {",
              HELPERS + "  function arm() {\n    var NA = nativeAuth(); if (NA) { nativeArm(NA); return; }", 1)
auth_js.write_text(j, encoding="utf-8")
print("patch-nativelogin: ln-auth.js diarahkan ke login native")
