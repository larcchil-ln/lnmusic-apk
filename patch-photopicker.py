#!/usr/bin/env python3
"""LNMusic: pemilih foto bawaan Android (Photo Picker) untuk semua <input type="file" accept="image/*">.

Tampilan: grid galeri sistem (foto terbaru di atas, pilih banyak sekaligus, tanpa izin storage),
mirip pemilih foto di WhatsApp. Tanpa perubahan di sisi web: input file yang sudah ada otomatis
memakainya. Input audio / dokumen / kamera (capture) tetap memakai pemilih bawaan Capacitor.

Dijalankan setelah patch-call.py, mengubah android-overlay/MainActivity.java.
Pemakaian: python3 patch-photopicker.py project"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
path = root / "android-overlay" / "MainActivity.java"
src = path.read_text(encoding="utf-8")

if "lnPickCb" in src:
    print("patch-photopicker: sudah terpasang, dilewati.")
    raise SystemExit(0)


def swap(old, new):
    global src
    if old not in src:
        raise SystemExit("MainActivity berubah, patch-photopicker dibatalkan: " + old.strip()[:60])
    src = src.replace(old, new, 1)


# 1) field + helper (tepat sebelum field customView)
FIELDS = r'''  // ===== Pemilih foto bawaan Android (Photo Picker) =====
  private android.webkit.ValueCallback<android.net.Uri[]> lnPickCb;
  private androidx.activity.result.ActivityResultLauncher<androidx.activity.result.PickVisualMediaRequest> lnPickOne;
  private androidx.activity.result.ActivityResultLauncher<androidx.activity.result.PickVisualMediaRequest> lnPickMany;

  // Callback WebView WAJIB dipanggil tepat sekali (null = batal), kalau tidak input file macet.
  private void lnPickDone(java.util.List<android.net.Uri> list) {
    android.webkit.ValueCallback<android.net.Uri[]> cb = lnPickCb;
    lnPickCb = null;
    if (cb == null) return;
    if (list == null || list.isEmpty()) cb.onReceiveValue(null);
    else cb.onReceiveValue(list.toArray(new android.net.Uri[0]));
  }

'''
swap("  private View customView;\n", FIELDS + "  private View customView;\n")

# 2) daftarkan launcher setelah super.onCreate (masih sebelum STARTED)
REG = r'''    lnPickOne = registerForActivityResult(
      new androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia(),
      uri -> lnPickDone(uri == null ? null : java.util.Collections.singletonList(uri)));
    lnPickMany = registerForActivityResult(
      new androidx.activity.result.contract.ActivityResultContracts.PickMultipleVisualMedia(),
      uris -> lnPickDone(uris));
'''
swap("    super.onCreate(savedInstanceState);\n", "    super.onCreate(savedInstanceState);\n" + REG)

# 3) override onShowFileChooser di WebChromeClient yang sudah ada
CHOOSER = r'''
      @Override
      public boolean onShowFileChooser(WebView w, android.webkit.ValueCallback<android.net.Uri[]> cb, WebChromeClient.FileChooserParams p) {
        boolean img = false, vid = false, other = false;
        String[] types = p.getAcceptTypes();
        if (types != null) {
          for (String s : types) {
            if (s == null) continue;
            s = s.trim().toLowerCase();
            if (s.isEmpty()) continue;
            if (s.startsWith("image/")) img = true;
            else if (s.startsWith("video/")) vid = true;
            else other = true;   // audio/*, .pdf, dll -> pemilih file biasa
          }
        }
        // Kamera langsung (capture), dokumen, atau audio: biarkan Capacitor yang menangani
        if (p.isCaptureEnabled() || other || (!img && !vid)) return super.onShowFileChooser(w, cb, p);
        if (lnPickCb != null) lnPickDone(null);   // permintaan lama yang menggantung
        lnPickCb = cb;
        try {
          androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia.VisualMediaType type =
            (img && vid) ? androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia.ImageAndVideo.INSTANCE
            : img ? androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia.ImageOnly.INSTANCE
            : androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia.VideoOnly.INSTANCE;
          androidx.activity.result.PickVisualMediaRequest req =
            new androidx.activity.result.PickVisualMediaRequest.Builder().setMediaType(type).build();
          if (p.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) lnPickMany.launch(req);
          else lnPickOne.launch(req);
          return true;
        } catch (Throwable e) {
          lnPickCb = null;                         // gagal: jatuh ke pemilih bawaan
          return super.onShowFileChooser(w, cb, p);
        }
      }
'''
swap("      public void onHideCustomView() { exitCustom(); }\n",
     "      public void onHideCustomView() { exitCustom(); }\n" + CHOOSER)

path.write_text(src, encoding="utf-8")
print("patch-photopicker: terpasang di MainActivity.java")
