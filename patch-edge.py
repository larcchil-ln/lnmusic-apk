#!/usr/bin/env python3
"""LNMusic: app fullscreen sampai ke area poni/status bar, tapi bilah navigasi Android
(Back / Home / Recents) tetap terlihat dan TIDAK menutupi isi app.
Dijalankan setelah patch-push.py, mengubah android-overlay/MainActivity.java."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
path = root / "android-overlay" / "MainActivity.java"
src = path.read_text(encoding="utf-8")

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

# 2) onCreate: edge-to-edge + hanya status bar yang disembunyikan
swap("    cutout(true);\n    bars(false);\n    try { wv.getSettings()",
     "    edge();\n    cutout(true);\n    chrome();\n    try { wv.getSettings()")

# 3) fokus kembali: bilah navigasi tetap tampil (kecuali sedang video layar penuh)
swap("if (hasFocus) bars(false); }",
     "if (hasFocus) { if (customView != null) bars(false); else chrome(); } }")

# 4) keluar dari video layar penuh
swap("    WindowCompat.setDecorFitsSystemWindows(getWindow(), true);\n    bars(false);\n  }",
     "    edge();\n    chrome();\n  }")

# 5) fungsi baru
NEW = r'''  // Edge-to-edge: isi app sampai ke area poni/status bar. Bilah navigasi Android tetap tampil;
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
      Insets i = insets.getInsets(WindowInsetsCompat.Type.navigationBars() | WindowInsetsCompat.Type.ime() | WindowInsetsCompat.Type.displayCutout());
      v.setPadding(i.left, 0, i.right, i.bottom);
      // bilah navigasi sudah jadi padding: jangan teruskan ke WebView (env(safe-area-inset-bottom) jadi 0, tidak dobel)
      return new WindowInsetsCompat.Builder(insets).setInsets(WindowInsetsCompat.Type.navigationBars(), Insets.NONE).build();
    });
    ViewCompat.requestApplyInsets(root);
  }

  // Sembunyikan status bar saja (swipe dari atas untuk memunculkan sementara); navigasi bawah tetap ada
  private void chrome() {
    WindowInsetsControllerCompat c = WindowCompat.getInsetsController(getWindow(), getWindow().getDecorView());
    c.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
    c.hide(WindowInsetsCompat.Type.statusBars());
    c.show(WindowInsetsCompat.Type.navigationBars());
  }

'''
swap("  // Isi sampai ke area poni/kamera saat layar penuh\n", NEW + "  // Isi sampai ke area poni/kamera saat layar penuh\n")

path.write_text(src, encoding="utf-8")
print("patch-edge: fullscreen tanpa poni + navigasi Android tetap terlihat.")
