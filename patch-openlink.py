#!/usr/bin/env python3
"""LNMusic APK: link yang dikirim di chat dibuka di browser bawaan HP (Chrome/Samsung Internet/dll).

Masalah: link ke domain sendiri (lnmusic.web.id, mis. lnmusic.web.id/lnmusic.apk) dianggap "internal" oleh
Capacitor (allowNavigation), jadi dibuka DI DALAM WebView dan menggantikan layar chat, bukan di browser.

Perbaikan:
  overlay : android-overlay/MainActivity.java -> jembatan kecil window.LnOpen.open(url) yang memanggil
            Intent ACTION_VIEW. Hanya skema http, https, mailto, tel yang diizinkan.
  web     : www/chat.html -> semua link di chat (isi pesan, kartu pratinjau link, daftar tautan) memakai
            lnOpenUrl(); di browser biasa (tanpa jembatan) tetap window.open seperti sebelumnya.

Pemakaian (urutan di workflow):
    python3 patch-openlink.py overlay project     # setelah patch-photopicker.py, sebelum `cap add android`
    python3 ../patch-openlink.py web .            # di folder project, setelah patch-calls.py, sebelum minify
Aman dijalankan berulang.
"""
import pathlib
import sys

if len(sys.argv) < 3 or sys.argv[1] not in ("overlay", "web"):
    raise SystemExit("pemakaian: patch-openlink.py overlay|web <folder project>")
mode, root = sys.argv[1], pathlib.Path(sys.argv[2])

if mode == "overlay":
    path = root / "android-overlay" / "MainActivity.java"
    src = path.read_text(encoding="utf-8")
    if '"LnOpen"' in src:
        print("patch-openlink(overlay): sudah terpasang, dilewati")
        sys.exit(0)
    anchor = "try { wv.getSettings().setMediaPlaybackRequiresUserGesture(false); } catch (Exception e) {}"
    if src.count(anchor) != 1:
        raise SystemExit("patch-openlink: anchor MainActivity tidak ditemukan / ganda")
    java = r'''
    // Buka link di browser bawaan HP (bukan di dalam WebView). Hanya http/https/mailto/tel.
    try {
      wv.addJavascriptInterface(new Object() {
        @android.webkit.JavascriptInterface
        public boolean open(String url) {
          try {
            if (url == null) return false;
            final android.net.Uri u = android.net.Uri.parse(url.trim());
            String sc = u.getScheme();
            if (sc == null) return false;
            sc = sc.toLowerCase(java.util.Locale.ROOT);
            if (!(sc.equals("http") || sc.equals("https") || sc.equals("mailto") || sc.equals("tel"))) return false;
            runOnUiThread(new Runnable() { @Override public void run() {
              try {
                android.content.Intent it = new android.content.Intent(android.content.Intent.ACTION_VIEW, u);
                it.addCategory(android.content.Intent.CATEGORY_BROWSABLE);
                startActivity(it);
              } catch (Throwable e) {}
            } });
            return true;
          } catch (Throwable e) { return false; }
        }
      }, "LnOpen");
    } catch (Throwable e) {}
'''
    path.write_text(src.replace(anchor, anchor + java, 1), encoding="utf-8")
    print("patch-openlink(overlay): OK")
else:
    chat = root / "www" / "chat.html"
    if not chat.exists():
        chat = root / "chat.html"
    h = chat.read_text(encoding="utf-8")
    if "function lnOpenUrl(" in h:
        print("patch-openlink(web): sudah terpasang, dilewati")
        sys.exit(0)
    swaps = [
        ("try{window.open(h,'_blank','noopener')}catch(x){location.href=h}", "lnOpenUrl(h)"),
        ("try{window.open(u,'_blank','noopener')}catch(x){location.href=u}", "lnOpenUrl(u)"),
        ("window.open(/^https?:/i.test(l)?l:'https://'+l,'_blank','noopener')", "lnOpenUrl(/^https?:/i.test(l)?l:'https://'+l)"),
    ]
    n = 0
    for old, new in swaps:
        c = h.count(old)
        n += c
        h = h.replace(old, new)
    if n == 0:
        raise SystemExit("patch-openlink: tidak ada handler link yang cocok di chat.html")
    anchor = "function tellOpen(){"
    if h.count(anchor) != 1:
        raise SystemExit("patch-openlink: anchor tellOpen harus tepat 1")
    fn = ("function lnOpenUrl(u){try{if(window.LnOpen&&window.LnOpen.open&&window.LnOpen.open(u))return}catch(e){}"
          "try{window.open(u,'_blank','noopener')}catch(e){location.href=u}}\n")
    chat.write_text(h.replace(anchor, fn + anchor, 1), encoding="utf-8")
    print("patch-openlink(web): OK (%d handler diganti)" % n)
