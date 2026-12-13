#!/usr/bin/env python3
"""LNMusic: app edge-to-edge sampai ke area poni; status bar (jam/sinyal/baterai) dan bilah navigasi Android
(Back / Home / Recents) tetap terlihat dan TIDAK menutupi isi app.
Dijalankan setelah patch-push.py, mengubah android-overlay/MainActivity.java."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
path = root / "android-overlay" / "MainActivity.java"
src = path.read_text(encoding="utf-8")

# ---- Notifikasi media: posisi & durasi lagu ----
# call.getLong() Capacitor hanya menerima nilai bertipe Long, padahal angka dari JS yang muat di 32-bit dibaca sebagai Integer
# -> pos/dur selalu jatuh ke default (-1 / 0) dan notifikasi tidak punya waktu. optLong() menerima Integer, Long, maupun Double.
bp = root / "android-overlay" / "BackgroundPlayPlugin.java"
if bp.exists():
    t0 = bp.read_text(encoding="utf-8")
    t1 = t0.replace('call.getLong("pos", -1L)', 'call.getData().optLong("pos", -1L)').replace('call.getLong("dur", 0L)', 'call.getData().optLong("dur", 0L)')
    if t1 != t0:
        bp.write_text(t1, encoding="utf-8")
        print("patch-edge: posisi/durasi notifikasi media dibaca dengan optLong.")
    else:
        print("patch-edge: BackgroundPlayPlugin posisi/durasi sudah beres atau berubah (dilewati).")
else:
    print("::warning::patch-edge: android-overlay/BackgroundPlayPlugin.java tidak ada")

if "private void edge()" in src:
    print("patch-edge: sudah terpasang, dilewati.")
    raise SystemExit(0)


def swap(old, new):
    global src
    if old not in src:
        raise SystemExit("MainActivity berubah, patch-edge dibatalkan: " + old.strip()[:50])
    src = src.replace(old, new, 1)


# 1) import
swap("import androidx.core.view.WindowCompat;\n",
     "import androidx.core.graphics.Insets;\nimport androidx.core.view.ViewCompat;\nimport androidx.core.view.WindowCompat;\n")

# 2) onCreate: edge-to-edge + status bar & navigasi bawah tetap tampil
swap("    cutout(true);\n    bars(false);\n    try { wv.getSettings()",
     "    edge();\n    cutout(true);\n    chrome();\n    lnBars(wv);\n    try { wv.getSettings()")

# 3) fokus kembali: bilah navigasi tetap tampil (kecuali sedang video layar penuh)
swap("if (hasFocus) bars(false); }",
     "if (hasFocus) { if (customView != null) bars(false); else chrome(); } }")

# 4) keluar dari video layar penuh
swap("    WindowCompat.setDecorFitsSystemWindows(getWindow(), true);\n    bars(false);\n  }",
     "    edge();\n    chrome();\n  }")

# 5) fungsi baru
NEW = r'''  // Warna pita status bar (atas) & area gestur (bawah) bisa diganti halaman lewat window.LNBars.set('#atas', '#bawah').
  // Dipakai tab Chat supaya pita atas menyatu dengan header seperti WhatsApp (bukan pita hitam).
  private volatile int lnTopPx = 0;   // tinggi status bar/poni terakhir (px)
  private volatile boolean lnCallFull = false;   // true saat layar telepon penuh terbuka

  private void lnBars(final WebView w) {
    try {
      w.addJavascriptInterface(new Object() {
        @android.webkit.JavascriptInterface public void set(final String top, final String bottom) {
          runOnUiThread(new Runnable() { @Override public void run() {
            try {
              int t = Color.parseColor(top), b = Color.parseColor(bottom);
              android.graphics.drawable.GradientDrawable g = new android.graphics.drawable.GradientDrawable(
                android.graphics.drawable.GradientDrawable.Orientation.TOP_BOTTOM, new int[] { t, b });
              getWindow().getDecorView().setBackground(g);
              getWindow().setNavigationBarColor(b);
            } catch (Exception e) {}
          }});
        }
        // Tinggi status bar dalam piksel CSS (dp), dipakai layar telepon supaya headernya tepat di bawah jam/sinyal.
        @android.webkit.JavascriptInterface public int sbh() {
          try { return Math.round(lnTopPx / getResources().getDisplayMetrics().density); } catch (Exception e) { return 0; }
        }
        // Layar telepon penuh: status bar tidak lagi jadi padding, jadi layar telepon sampai ke tepi atas layar.
        @android.webkit.JavascriptInterface public void full(final boolean on) {
          runOnUiThread(new Runnable() { @Override public void run() {
            try {
              if (lnCallFull == on) return;
              lnCallFull = on;
              View r = findViewById(android.R.id.content);
              if (r != null) ViewCompat.requestApplyInsets(r);
            } catch (Exception e) {}
          }});
        }
      }, "LNBars");
    } catch (Exception e) {}
  }

  // Edge-to-edge: isi app sampai ke area poni/status bar. Bilah navigasi Android tetap tampil;
  // tinggi bilah (dan keyboard) dijadikan padding bawah supaya isi app tidak tertutup.
  private void edge() {
    final android.view.Window w = getWindow();
    WindowCompat.setDecorFitsSystemWindows(w, false);
    // warna bilah & latar jendela disamakan dengan warna app (#000000) supaya tidak ada pita hitam di atas/bawah
    final int appBg = 0xFF000000;
    try { w.setStatusBarColor(Color.TRANSPARENT); w.setNavigationBarColor(appBg); } catch (Exception e) {}
    try { if (android.os.Build.VERSION.SDK_INT >= 28) w.setNavigationBarDividerColor(Color.TRANSPARENT); } catch (Exception e) {}
    try { if (android.os.Build.VERSION.SDK_INT >= 29) { w.setNavigationBarContrastEnforced(false); w.setStatusBarContrastEnforced(false); } } catch (Exception e) {}
    w.getDecorView().setBackgroundColor(appBg);
    try { WindowCompat.getInsetsController(w, w.getDecorView()).setAppearanceLightNavigationBars(false); } catch (Exception e) {}
    final View root = findViewById(android.R.id.content);
    if (root == null) return;
    ViewCompat.setOnApplyWindowInsetsListener(root, (v, insets) -> {
      Insets i = insets.getInsets(WindowInsetsCompat.Type.statusBars() | WindowInsetsCompat.Type.navigationBars() | WindowInsetsCompat.Type.ime() | WindowInsetsCompat.Type.displayCutout());
      lnTopPx = i.top;
      v.setPadding(i.left, lnCallFull ? 0 : i.top, i.right, i.bottom);   // status bar + poni jadi padding atas: isi app mulai TEPAT di bawah jam/sinyal
      // status bar, poni & bilah navigasi sudah jadi padding: jangan teruskan ke WebView (env(safe-area-inset-*) jadi 0, tidak dobel)
      return new WindowInsetsCompat.Builder(insets)
        .setInsets(WindowInsetsCompat.Type.navigationBars(), Insets.NONE)
        .setInsets(WindowInsetsCompat.Type.statusBars(), Insets.NONE)
        .setDisplayCutout(null)
        .build();
    });
    ViewCompat.requestApplyInsets(root);
  }

  // Status bar (jam, sinyal, baterai) DAN navigasi bawah tetap tampil. Status bar transparan di atas isi app,
  // ikonnya putih; tinggi bar sampai ke WebView lewat env(safe-area-inset-top) sehingga header app turun di bawahnya.
  private void chrome() {
    WindowInsetsControllerCompat c = WindowCompat.getInsetsController(getWindow(), getWindow().getDecorView());
    c.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
    try { c.setAppearanceLightStatusBars(false); } catch (Exception e) {}
    c.show(WindowInsetsCompat.Type.statusBars());
    c.show(WindowInsetsCompat.Type.navigationBars());
  }

'''
swap("  // Isi sampai ke area poni/kamera saat layar penuh\n", NEW + "  // Isi sampai ke area poni/kamera saat layar penuh\n")

# 6) fullscreen video YouTube: paksa putar ke landscape (tidak tergantung kunci rotasi HP), kembali normal saat keluar
swap("        wv.setVisibility(View.GONE);\n        bars(false);\n      }\n",
     "        wv.setVisibility(View.GONE);\n        bars(false);\n"
     "        try { setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE); } catch (Exception e) {}\n      }\n")
swap("    getBridge().getWebView().setVisibility(View.VISIBLE);\n",
     "    getBridge().getWebView().setVisibility(View.VISIBLE);\n"
     "    try { setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED); } catch (Exception e) {}\n")

path.write_text(src, encoding="utf-8")
print("patch-edge: fullscreen tanpa poni + navigasi Android tetap terlihat.")
