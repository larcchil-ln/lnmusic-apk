#!/usr/bin/env python3
"""LNMusic APK: kompres video otomatis (seperti WhatsApp) saat memilih video dari galeri.

Alur: pilih video -> (kalau > 8 MB) dikompres di HP ke H.264 + AAC, maks. 720p, bitrate disesuaikan
supaya hasil <= 45 MB -> hasil kecil diserahkan ke web -> diunggah. Sisi web tidak perlu diubah.

  - Video sumber boleh sampai 200 MB (limit server Supabase gratis 50 MB per file tetap terpenuhi
    karena yang diunggah adalah hasil kompres).
  - Video <= 8 MB tidak dikompres (hanya disalin seperti biasa).
  - Ada dialog progres + tombol Batal. Dibatalkan/gagal: video asli <= 50 MB tetap dikirim apa adanya.
  - Video terlalu panjang untuk muat di 45 MB (sekitar 13 menit) ditolak dengan pesan jelas.
  - Pakai Media3 Transformer (encoder hardware), jadi cepat dan hemat baterai.
  - TIDAK berlaku untuk pemilih video di room (nonton bareng/offline, accept '.mp4/.m4v'): tanpa kompres & tanpa batas 200 MB.
  - Hanya berlaku untuk video yang dipilih lewat galeri/pemilih file sistem (pemilih bawaan APK),
    bukan video yang direkam langsung dari kamera in-app.

Dua langkah (urutan di workflow):
  python3 patch-videocompress.py overlay project   # SETELAH patch-photopicker.py, sebelum `cap add android`
  python3 ../patch-videocompress.py gradle .        # SETELAH `npx cap add android` (cwd = project)
Aman dijalankan berulang.
"""
import pathlib
import re
import sys

if len(sys.argv) < 3 or sys.argv[1] not in ("overlay", "gradle"):
    raise SystemExit("pemakaian: patch-videocompress.py overlay|gradle <folder project>")
mode = sys.argv[1]
root = pathlib.Path(sys.argv[2])

MEDIA3 = "1.3.1"

# ------------------------------------------------------------------ GRADLE
if mode == "gradle":
    g = root / "android" / "app" / "build.gradle"
    if not g.exists():
        raise SystemExit("patch-videocompress: android/app/build.gradle tidak ada (jalankan setelah cap add android)")
    t = g.read_text(encoding="utf-8")
    if "media3-transformer" in t:
        print("patch-videocompress: gradle sudah berisi media3, dilewati")
        raise SystemExit(0)
    deps = (
        "dependencies {\n"
        "    implementation 'androidx.media3:media3-transformer:%s'\n"
        "    implementation 'androidx.media3:media3-effect:%s'\n"
        "    implementation 'androidx.media3:media3-common:%s'"
    ) % (MEDIA3, MEDIA3, MEDIA3)
    t2, n = re.subn(r"dependencies\s*\{", deps, t, count=1)
    if n != 1:
        raise SystemExit("patch-videocompress: blok dependencies di build.gradle tidak ditemukan")
    g.write_text(t2, encoding="utf-8")
    print("patch-videocompress: dependensi Media3 Transformer %s ditambahkan" % MEDIA3)
    raise SystemExit(0)

# ------------------------------------------------------------------ OVERLAY (MainActivity.java)
path = root / "android-overlay" / "MainActivity.java"
src = path.read_text(encoding="utf-8")
if "lnCompressVideo" in src:
    print("patch-videocompress: sudah terpasang, dilewati")
    raise SystemExit(0)
if "lnPickCb" not in src:
    raise SystemExit("patch-videocompress: jalankan SETELAH patch-photopicker.py (lnPickCb tidak ada)")


def swap(old, new):
    global src
    if src.count(old) != 1:
        raise SystemExit("MainActivity berubah, patch-videocompress dibatalkan: " + old.strip()[:70])
    src = src.replace(old, new, 1)


# 1) metode kompresi (disisipkan sebelum lnRm)
COMPRESS = r'''  // ===== Kompres video seperti WhatsApp (Media3 Transformer) =====
  private static final long LN_VID_SKIP = 8388608L;      // <= 8 MB: tidak dikompres
  private static final long LN_VID_SRC_MAX = 209715200L; // sumber maks. 200 MB
  private static final long LN_VID_OUT_BUDGET = 47185920L; // target hasil <= 45 MB (limit server 50 MB)
  private static final long LN_VID_HARD = 52428800L;     // batas keras server 50 MB

  private void lnToast(final String s) {
    runOnUiThread(new Runnable() { @Override public void run() {
      android.widget.Toast.makeText(MainActivity.this, s, android.widget.Toast.LENGTH_LONG).show(); } });
  }

  /**
   * Dipanggil dari thread latar. Mengembalikan:
   *  - Uri file hasil kompres (sukses),
   *  - src sendiri (tidak perlu / gagal kompres: pemanggil memakai file asli),
   *  - null (dibatalkan pengguna, atau video ditolak: pesan sudah ditampilkan).
   */
  private android.net.Uri lnCompressVideo(final android.net.Uri src, final java.io.File outFile, long srcSize) {
    try {
      if (srcSize > LN_VID_SRC_MAX) { lnToast("Video terlalu besar (maks. 200 MB)"); return null; }

      // --- baca durasi & ukuran gambar ---
      long durMs = 0; int vw = 0, vh = 0, rot = 0;
      android.media.MediaMetadataRetriever mmr = new android.media.MediaMetadataRetriever();
      try {
        mmr.setDataSource(MainActivity.this, src);
        String s;
        s = mmr.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_DURATION);
        if (s != null) durMs = Long.parseLong(s);
        s = mmr.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH);
        if (s != null) vw = Integer.parseInt(s);
        s = mmr.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT);
        if (s != null) vh = Integer.parseInt(s);
        s = mmr.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION);
        if (s != null) rot = Integer.parseInt(s);
      } finally { try { mmr.release(); } catch (Throwable ignored) {} }
      if (durMs <= 0 || vw <= 0 || vh <= 0) return src;   // tidak bisa dibaca: kirim apa adanya
      final boolean small = srcSize <= LN_VID_HARD;

      // --- hitung bitrate agar hasil muat di target ---
      double durSec = durMs / 1000.0;
      long audioBps = 128000L;
      long vbps = (long) (LN_VID_OUT_BUDGET * 8 * 0.92 / durSec) - audioBps;
      long srcBps = (long) (srcSize * 8 / durSec);
      if (srcBps > 0 && vbps > (long) (srcBps * 0.85)) vbps = (long) (srcBps * 0.85);
      if (vbps > 2500000L) vbps = 2500000L;
      if (vbps < 300000L) {
        if (small) return src;   // sudah kecil: kirim apa adanya
        int maxMin = (int) (LN_VID_OUT_BUDGET * 8 * 0.92 / (300000L + audioBps) / 60);
        lnToast("Video terlalu panjang (maks. sekitar " + maxMin + " menit)");
        return null;
      }

      // --- ukuran keluaran: sisi pendek maks. 720 (480 kalau bitrate sempit) ---
      int dw = (rot == 90 || rot == 270) ? vh : vw, dh = (rot == 90 || rot == 270) ? vw : vh;
      int shortSide = Math.min(dw, dh);
      int target = vbps < 900000L ? 480 : 720;
      final java.util.ArrayList<androidx.media3.common.Effect> fx = new java.util.ArrayList<androidx.media3.common.Effect>();
      if (shortSide > target) {
        int th = (int) Math.round((double) dh * target / shortSide);
        th -= th % 2;
        fx.add(androidx.media3.effect.Presentation.createForHeight(th));
      }

      final java.io.File parent = outFile.getParentFile();
      if (parent != null) parent.mkdirs();
      try { outFile.delete(); } catch (Throwable ignored) {}

      final java.util.concurrent.CountDownLatch latch = new java.util.concurrent.CountDownLatch(1);
      final String[] status = new String[]{"fail"};
      final androidx.media3.transformer.Transformer[] tr = new androidx.media3.transformer.Transformer[1];
      final android.app.AlertDialog[] dlg = new android.app.AlertDialog[1];
      final int fvbps = (int) vbps;

      runOnUiThread(new Runnable() { @Override public void run() {
        try {
          float dn = getResources().getDisplayMetrics().density;
          android.widget.LinearLayout box = new android.widget.LinearLayout(MainActivity.this);
          box.setOrientation(android.widget.LinearLayout.VERTICAL);
          box.setPadding((int) (24 * dn), (int) (16 * dn), (int) (24 * dn), (int) (4 * dn));
          final android.widget.TextView tv = new android.widget.TextView(MainActivity.this);
          tv.setText("Mengompres video... 0%");
          tv.setTextSize(15);
          final android.widget.ProgressBar pb = new android.widget.ProgressBar(MainActivity.this, null, android.R.attr.progressBarStyleHorizontal);
          pb.setMax(100);
          box.addView(tv);
          box.addView(pb);
          dlg[0] = new android.app.AlertDialog.Builder(MainActivity.this)
            .setTitle("Menyiapkan video")
            .setView(box)
            .setCancelable(false)
            .setNegativeButton("Batal", new android.content.DialogInterface.OnClickListener() {
              @Override public void onClick(android.content.DialogInterface di, int w) {
                status[0] = "cancel";
                try { if (tr[0] != null) tr[0].cancel(); } catch (Throwable ignored) {}
                latch.countDown();
              } })
            .create();
          dlg[0].show();

          androidx.media3.transformer.VideoEncoderSettings ves =
            new androidx.media3.transformer.VideoEncoderSettings.Builder().setBitrate(fvbps).build();
          androidx.media3.transformer.DefaultEncoderFactory ef =
            new androidx.media3.transformer.DefaultEncoderFactory.Builder(MainActivity.this)
              .setRequestedVideoEncoderSettings(ves).build();
          tr[0] = new androidx.media3.transformer.Transformer.Builder(MainActivity.this)
            .setVideoMimeType(androidx.media3.common.MimeTypes.VIDEO_H264)
            .setAudioMimeType(androidx.media3.common.MimeTypes.AUDIO_AAC)
            .setEncoderFactory(ef)
            .addListener(new androidx.media3.transformer.Transformer.Listener() {
              @Override public void onCompleted(androidx.media3.transformer.Composition c, androidx.media3.transformer.ExportResult r) {
                if (!"cancel".equals(status[0])) status[0] = "ok";
                latch.countDown();
              }
              @Override public void onError(androidx.media3.transformer.Composition c, androidx.media3.transformer.ExportResult r,
                                            androidx.media3.transformer.ExportException e) {
                if (!"cancel".equals(status[0])) status[0] = "fail";
                latch.countDown();
              }
            }).build();
          androidx.media3.transformer.EditedMediaItem item =
            new androidx.media3.transformer.EditedMediaItem.Builder(androidx.media3.common.MediaItem.fromUri(src))
              .setEffects(new androidx.media3.transformer.Effects(
                java.util.Collections.<androidx.media3.common.audio.AudioProcessor>emptyList(), fx))
              .build();
          tr[0].start(item, outFile.getAbsolutePath());

          final android.os.Handler h = new android.os.Handler(android.os.Looper.getMainLooper());
          final androidx.media3.transformer.ProgressHolder ph = new androidx.media3.transformer.ProgressHolder();
          h.postDelayed(new Runnable() { @Override public void run() {
            if (latch.getCount() == 0 || tr[0] == null) return;
            try {
              int st = tr[0].getProgress(ph);
              if (st == androidx.media3.transformer.Transformer.PROGRESS_STATE_AVAILABLE) {
                pb.setProgress(ph.progress);
                tv.setText("Mengompres video... " + ph.progress + "%");
              }
            } catch (Throwable ignored) {}
            h.postDelayed(this, 350);
          } }, 350);
        } catch (Throwable e) {
          status[0] = "fail";
          latch.countDown();
        }
      } });

      try { latch.await(40, java.util.concurrent.TimeUnit.MINUTES); } catch (Throwable ignored) {}
      runOnUiThread(new Runnable() { @Override public void run() {
        try { if (tr[0] != null && !"ok".equals(status[0])) tr[0].cancel(); } catch (Throwable ignored) {}
        try { if (dlg[0] != null) dlg[0].dismiss(); } catch (Throwable ignored) {}
      } });

      if ("cancel".equals(status[0])) { try { outFile.delete(); } catch (Throwable ignored) {} return null; }
      if (!"ok".equals(status[0]) || !outFile.exists() || outFile.length() <= 0) {
        try { outFile.delete(); } catch (Throwable ignored) {}
        if (!small) lnToast("Gagal mengompres video, dan file aslinya terlalu besar (maks. 50 MB)");
        return src;
      }
      // hasil bukan lebih kecil dari aslinya (sudah hemat): pakai asli kalau muat
      if (small && outFile.length() >= srcSize) { try { outFile.delete(); } catch (Throwable ignored) {} return src; }
      if (outFile.length() > LN_VID_HARD) {
        try { outFile.delete(); } catch (Throwable ignored) {}
        lnToast("Hasil kompres masih terlalu besar (maks. 50 MB). Coba video yang lebih pendek.");
        return null;
      }
      return android.net.Uri.fromFile(outFile);
    } catch (Throwable e) {
      return src;   // apa pun yang gagal: jatuh ke perilaku lama
    }
  }

'''
swap("  private void lnRm(java.io.File f) {\n", COMPRESS + "  private void lnRm(java.io.File f) {\n")

# 2) pakai kompresi di loop penyalinan lnPickDone
OLD_LOOP = "          out[i] = big ? list.get(i) : lnCopy(list.get(i), new java.io.File(dir, now + \"_\" + i));\n"
NEW_LOOP = r'''          if (!lnNoComp && mi != null && mi.startsWith("video/") && sz > LN_VID_SKIP) {
            android.net.Uri cv = lnCompressVideo(list.get(i), new java.io.File(new java.io.File(dir, now + "_" + i), "video_" + now + "_" + i + ".mp4"), sz);
            if (cv == null) { abort = true; break; }   // dibatalkan / ditolak
            if (cv == list.get(i)) out[i] = big ? list.get(i) : lnCopy(list.get(i), new java.io.File(dir, now + "_" + i));
            else out[i] = cv;
          } else {
            out[i] = big ? list.get(i) : lnCopy(list.get(i), new java.io.File(dir, now + "_" + i));
          }
'''
swap(OLD_LOOP, NEW_LOOP)

# variabel abort + penanganan setelah loop
swap("        final android.net.Uri[] out = new android.net.Uri[list.size()];\n",
     "        final android.net.Uri[] out = new android.net.Uri[list.size()];\n        boolean abort = false;\n")
swap("        runOnUiThread(new Runnable() { @Override public void run() { cb.onReceiveValue(out); } });\n",
     "        final boolean fAbort = abort;\n"
     "        runOnUiThread(new Runnable() { @Override public void run() { cb.onReceiveValue(fAbort ? null : out); } });\n")

# 3) toast "Menyiapkan video..." tetap; pesan kompres ditangani dialog

path.write_text(src, encoding="utf-8")
print("patch-videocompress: kompresi video terpasang di MainActivity.java")
