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
  private androidx.activity.result.ActivityResultLauncher<String[]> lnPickDoc;
  // true = pemilih video dari room nonton bareng/offline: JANGAN dikompres & tanpa batas 200 MB
  private boolean lnPickNoCompress = false;

  // Callback WebView WAJIB dipanggil tepat sekali (null = batal), kalau tidak input file macet.
  // Foto disalin dulu ke cache app oleh sisi native: WebView sering gagal membaca content:// dari
  // galeri (NotReadableError). Salinan file:// selalu bisa dibaca.
  private void lnPickDone(final java.util.List<android.net.Uri> list) {
    final android.webkit.ValueCallback<android.net.Uri[]> cb = lnPickCb;
    lnPickCb = null;
    if (cb == null) return;
    final boolean lnNoComp = lnPickNoCompress;
    if (list == null || list.isEmpty()) { cb.onReceiveValue(null); return; }
    new Thread(new Runnable() {
      @Override public void run() {
        final android.net.Uri[] out = new android.net.Uri[list.size()];
        try {
          String m0 = getContentResolver().getType(list.get(0));
          if (m0 != null && m0.startsWith("video/")) runOnUiThread(new Runnable() { @Override public void run() {
            android.widget.Toast.makeText(MainActivity.this, "Menyiapkan video...", android.widget.Toast.LENGTH_SHORT).show(); } });
        } catch (Throwable ignored) {}
        java.io.File dir = new java.io.File(getCacheDir(), "lnpick");
        dir.mkdirs();
        long now = System.currentTimeMillis();
        java.io.File[] old = dir.listFiles();
        if (old != null) for (java.io.File o : old) if (now - o.lastModified() > 21600000L) lnRm(o);
        for (int i = 0; i < out.length; i++) {
          String mi = null; try { mi = getContentResolver().getType(list.get(i)); } catch (Throwable ignored) {}
          // Video juga disalin ke cache (kecuali >50 MB, itu ditolak web): WebView sering gagal membaca content:// video
          // dari galeri sehingga upload gagal diam-diam. Salinan file:// selalu terbaca.
          long sz = -1;
          try { android.database.Cursor sc = getContentResolver().query(list.get(i), new String[]{android.provider.OpenableColumns.SIZE}, null, null, null);
                if (sc != null) { try { if (sc.moveToFirst() && !sc.isNull(0)) sz = sc.getLong(0); } finally { sc.close(); } } } catch (Throwable ignored) {}
          boolean big = mi != null && mi.startsWith("video/") && sz > 52428800L;
          out[i] = big ? list.get(i) : lnCopy(list.get(i), new java.io.File(dir, now + "_" + i));
        }
        runOnUiThread(new Runnable() { @Override public void run() { cb.onReceiveValue(out); } });
      }
    }).start();
  }

  private void lnRm(java.io.File f) {
    java.io.File[] k = f.listFiles();
    if (k != null) for (java.io.File c : k) lnRm(c);
    f.delete();
  }

  private android.net.Uri lnCopy(android.net.Uri u, java.io.File sub) {
    try {
      String name = null;
      android.database.Cursor c = null;
      try {
        c = getContentResolver().query(u, new String[]{android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null);
        if (c != null && c.moveToFirst()) name = c.getString(0);
      } catch (Throwable ignored) {} finally { if (c != null) c.close(); }
      String mime = getContentResolver().getType(u);
      if (name == null || name.isEmpty()) name = "foto";
      name = name.replaceAll("[^A-Za-z0-9._-]", "_");
      if (name.indexOf('.') < 0 && mime != null) {
        String ext = android.webkit.MimeTypeMap.getSingleton().getExtensionFromMimeType(mime);
        if (ext != null) name += "." + ext;
      }
      sub.mkdirs();
      java.io.File f = new java.io.File(sub, name);
      java.io.InputStream in = getContentResolver().openInputStream(u);
      if (in == null) return u;
      java.io.OutputStream o = new java.io.FileOutputStream(f);
      try {
        byte[] buf = new byte[65536]; int n;
        while ((n = in.read(buf)) > 0) o.write(buf, 0, n);
      } finally { try { in.close(); } catch (Throwable ignored) {} o.close(); }
      return android.net.Uri.fromFile(f);
    } catch (Throwable e) { return u; }   // gagal salin: pakai alamat asli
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
    lnPickDoc = registerForActivityResult(
      new androidx.activity.result.contract.ActivityResultContracts.OpenDocument(),
      uri -> {
        lnPickDone(uri == null ? null : java.util.Collections.singletonList(uri));
      });
'''
swap("    super.onCreate(savedInstanceState);\n", "    super.onCreate(savedInstanceState);\n" + REG)

# 3) override onShowFileChooser di WebChromeClient yang sudah ada
CHOOSER = r'''
      @Override
      public boolean onShowFileChooser(WebView w, android.webkit.ValueCallback<android.net.Uri[]> cb, WebChromeClient.FileChooserParams p) {
        boolean img = false, vid = false, other = false, wild = false, ext = false;
        String[] types = p.getAcceptTypes();
        if (types != null) {
          for (String s : types) {
            if (s == null) continue;
            s = s.trim().toLowerCase();
            if (s.isEmpty()) continue;
            if (s.startsWith("image/")) img = true;
            else if (s.startsWith("video/")) { vid = true; if (s.equals("video/*")) wild = true; }
            else if (s.startsWith(".")) {   // mis. ".mkv" di samping "video/*"
              String e = s.substring(1);
              if ("|mp4|m4v|mkv|mov|webm|3gp|avi|".indexOf("|" + e + "|") >= 0) { vid = true; if (e.equals("mp4") || e.equals("m4v")) ext = true; }
              else if ("|jpg|jpeg|png|gif|webp|heic|heif|".indexOf("|" + e + "|") >= 0) img = true;
              else other = true;
            }
            else other = true;   // audio/*, .pdf, dll -> pemilih file biasa
          }
        }
        // Kamera langsung (capture), dokumen, atau audio: biarkan Capacitor yang menangani
        if (p.isCaptureEnabled() || other || (!img && !vid)) return super.onShowFileChooser(w, cb, p);
        // Room nonton bareng/offline memakai accept 'video/mp4,.mp4,.m4v' (tanpa 'video/*'); chat memakai 'video/*'.
        lnPickNoCompress = vid && !img && ext && !wild;
        // Video-saja: pemilih file sistem (OpenDocument), alamat file dikembalikan LANGSUNG ke WebView
        // lalu disalin ke cache oleh lnPickDone (dibersihkan otomatis setelah 6 jam).
        if (vid && !img) {
          if (lnPickCb != null) lnPickDone(null);
          lnPickCb = cb;
          try { lnPickDoc.launch(new String[]{"video/*", "video/x-matroska"}); return true; }
          catch (Throwable e) { lnPickCb = null; return super.onShowFileChooser(w, cb, p); }
        }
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

      // Poster bawaan WebView (kotak abu-abu + segitiga play yang melar) diganti bitmap hitam polos,
      // supaya video / kamera tidak menampilkan gambar aneh sebelum frame pertama siap.
      @Override
      public android.graphics.Bitmap getDefaultVideoPoster() {
        try {
          android.graphics.Bitmap b = android.graphics.Bitmap.createBitmap(1, 1, android.graphics.Bitmap.Config.ARGB_8888);
          b.eraseColor(android.graphics.Color.BLACK);
          return b;
        } catch (Throwable e) { return super.getDefaultVideoPoster(); }
      }
'''
swap("      public void onHideCustomView() { exitCustom(); }\n",
     "      public void onHideCustomView() { exitCustom(); }\n" + CHOOSER)

path.write_text(src, encoding="utf-8")
print("patch-photopicker: terpasang di MainActivity.java")
