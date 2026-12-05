#!/usr/bin/env python3
"""LNMusic — APK: keluar akun dari mana pun selalu kembali ke layar login native.

Masalah: tombol Keluar di profil LNChat (chat.html) hanya memanggil sb.auth.signOut(). Sesi native
tidak terhapus dan LoginActivity tidak dibuka, jadi yang muncul malah layar Masuk/Daftar milik LNChat.

Patch ini (hanya salinan di dalam APK):
  1. chat.html: Keluar di profil LNChat -> tutup layar dengan penutup gelap-hijau, signOut lokal,
     hapus token sb-*, lalu NativeAuth.logout() (hapus sesi native + buka layar login native).
  2. ln-auth.js: doLogout() (Keluar dari sheet akun) tidak lagi memuat ulang iframe chat di APK
     (itu yang sempat memunculkan layar login LNChat sesaat) dan memasang penutup yang sama.

Jalankan di GitHub Actions, di folder project, SETELAH patch-nativelogin.py dan SEBELUM minify:
    python3 ../patch-nativelogout.py .
Aman dijalankan berulang (ditandai id/marker)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
auth = root / "www" / "ln-auth.js"

COVER_CSS = "position:fixed;left:0;top:0;right:0;bottom:0;z-index:2147483647;background:radial-gradient(120% 70% at 50% 0%,#0f4d2a 0%,#082016 45%,#050507 100%) #050507"

# ---------- 1) chat.html ----------
CHAT_JS = r'''<script id="ln-apk-signout">window.lnApkSignOut=async function(){
  var NA = lnPlug('NativeAuth');
  if (!NA) return false;
  var cv = null;
  try { cv = document.createElement('div'); cv.style.cssText = ''' + "'" + COVER_CSS + "'" + r'''; document.documentElement.appendChild(cv); } catch (e) {}
  try { await sb.auth.signOut({ scope: 'local' }); } catch (e) {}
  try { Object.keys(localStorage).forEach(function (k) { if (/^sb-.+-auth-token(-code-verifier)?$/.test(k)) localStorage.removeItem(k); }); } catch (e) {}
  try {
    var r = NA.logout();
    if (r && r.catch) r.catch(function () { if (cv && cv.parentNode) cv.parentNode.removeChild(cv); });
  } catch (e) { if (cv && cv.parentNode) cv.parentNode.removeChild(cv); return false; }
  return true;
};</script>
'''
OLD_OUT = "try{await pushUnreg()}catch(e){}sb.auth.signOut()};"
NEW_OUT = "try{await pushUnreg()}catch(e){}if(window.lnApkSignOut&&await window.lnApkSignOut())return;sb.auth.signOut()};"

if chat.exists():
    h = chat.read_text(encoding="utf-8")
    if "ln-apk-signout" in h:
        print("patch-nativelogout: chat.html sudah dipatch")
    elif OLD_OUT not in h:
        print("::warning::patch-nativelogout: handler Keluar di chat.html berubah bentuk, dilewati")
    else:
        h = h.replace(OLD_OUT, NEW_OUT, 1)
        k = h.rfind("</body>")
        if k < 0:
            print("::warning::patch-nativelogout: </body> tidak ditemukan di chat.html")
        else:
            h = h[:k] + CHAT_JS + h[k:]
            chat.write_text(h, encoding="utf-8")
            print("patch-nativelogout: Keluar di profil LNChat kembali ke login native")
else:
    print("::warning::patch-nativelogout: www/chat.html tidak ada")

# ---------- 2) ln-auth.js ----------
if auth.exists():
    j = auth.read_text(encoding="utf-8")
    if "__lnOutCover" in j:
        print("patch-nativelogout: ln-auth.js sudah dipatch")
    else:
        head = "async function doLogout(btn) {\n"
        old_reload = ("    try { var f = $('ln-chat-frame'); if (f && f.getAttribute('src')) f.contentWindow.location.reload(); } catch (e) {}\n"
                      "    closeAcc();")
        if head in j and j.count(old_reload) == 1:
            cover = ("    var __lnApk = false; /*__lnOutCover*/\n"
                     "    try { __lnApk = !!(window.Capacitor && Capacitor.Plugins && Capacitor.Plugins.NativeAuth); } catch (e) {}\n"
                     "    if (__lnApk) { try { var oc = document.createElement('div'); oc.style.cssText = '" + COVER_CSS + "'; document.documentElement.appendChild(oc); } catch (e) {} }\n")
            j = j.replace(head, head + cover, 1)
            j = j.replace(old_reload,
                          "    if (!__lnApk) { try { var f = $('ln-chat-frame'); if (f && f.getAttribute('src')) f.contentWindow.location.reload(); } catch (e) {} }\n"
                          "    closeAcc();", 1)
            auth.write_text(j, encoding="utf-8")
            print("patch-nativelogout: ln-auth.js doLogout tanpa kilatan layar login LNChat")
        else:
            print("::warning::patch-nativelogout: doLogout di ln-auth.js berubah bentuk, dilewati")
else:
    print("::warning::patch-nativelogout: www/ln-auth.js tidak ada")
