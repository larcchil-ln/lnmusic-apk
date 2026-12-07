package com.lnmusic.app;

import android.content.Intent;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * LnShare: (1) terima share/link dari app lain, (2) kirim share ke app lain lewat sheet bagikan bawaan Android.
 * Teks yang masuk disimpan di `pending`; halaman (ln-share.js) mengambilnya lewat getPending().
 */
@CapacitorPlugin(name = "LnShare")
public class LnSharePlugin extends Plugin {
  private static String pending = null;

  /** Ambil teks/link dari intent (SEND, VIEW, atau extra hasil teruskan LoginActivity). True kalau ada. */
  public static synchronized boolean offer(Intent i) {
    if (i == null) return false;
    String t = null;
    try {
      CharSequence cs = i.getCharSequenceExtra(Intent.EXTRA_TEXT);
      if (cs != null) t = cs.toString();
      if ((t == null || t.trim().isEmpty()) && i.getData() != null) {
        String d = i.getDataString();
        String sc = i.getData().getScheme();
        if (d != null && ("http".equals(sc) || "https".equals(sc))) t = d;
      }
      if (t == null || t.trim().isEmpty()) return false;
      pending = t.trim();
      if (pending.length() > 2000) pending = pending.substring(0, 2000);
      // bersihkan supaya tidak diproses ulang saat layar diputar / activity dibuat ulang
      i.removeExtra(Intent.EXTRA_TEXT);
      i.removeExtra(Intent.EXTRA_SUBJECT);
      i.setData(null);
      return true;
    } catch (Throwable e) { return false; }
  }

  @PluginMethod
  public void getPending(PluginCall call) {
    JSObject r = new JSObject();
    String t;
    synchronized (LnSharePlugin.class) { t = pending; pending = null; }
    r.put("text", t == null ? "" : t);
    call.resolve(r);
  }

  /** share({ title, text }) -> sheet bagikan Android. */
  @PluginMethod
  public void share(final PluginCall call) {
    final String text = call.getString("text", "");
    final String title = call.getString("title", "Bagikan lewat");
    if (text == null || text.trim().isEmpty()) { call.reject("Tidak ada yang dibagikan"); return; }
    try {
      getActivity().runOnUiThread(new Runnable() {
        @Override public void run() {
          try {
            Intent s = new Intent(Intent.ACTION_SEND);
            s.setType("text/plain");
            s.putExtra(Intent.EXTRA_TEXT, text);
            if (title != null && !title.isEmpty()) s.putExtra(Intent.EXTRA_SUBJECT, title);
            Intent c = Intent.createChooser(s, title);
            c.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getActivity().startActivity(c);
            call.resolve();
          } catch (Throwable e) { call.reject("Gagal membuka sheet bagikan"); }
        }
      });
    } catch (Throwable e) { call.reject("Gagal membuka sheet bagikan"); }
  }

  /**
   * shareFile({ url, name, mime, title }) -> unduh foto/video (https) ke cache app, lalu bagikan sebagai FILE
   * lewat FileProvider (penerima menerima gambarnya, bukan link Supabase yang sementara).
   */
  @PluginMethod
  public void shareFile(final PluginCall call) {
    final String link = call.getString("url");
    if (link == null || !link.startsWith("https://")) { call.reject("Alamat file tidak valid"); return; }
    final String name0 = call.getString("name", "LNMusic-" + System.currentTimeMillis());
    final String mime0 = call.getString("mime", "");
    final String title = call.getString("title", "Bagikan lewat");
    new Thread(new Runnable() {
      @Override public void run() {
        java.net.HttpURLConnection c = null;
        try {
          c = (java.net.HttpURLConnection) new java.net.URL(link).openConnection();
          c.setConnectTimeout(15000); c.setReadTimeout(60000); c.setInstanceFollowRedirects(true);
          int code = c.getResponseCode();
          if (code / 100 != 2) { call.reject("Server menolak (" + code + ")"); return; }
          String mime = mime0 == null ? "" : mime0;
          String ct = c.getContentType();
          if (ct != null) { ct = ct.split(";")[0].trim().toLowerCase(); if (ct.startsWith("image/") || ct.startsWith("video/")) mime = ct; }
          if (!mime.startsWith("image/") && !mime.startsWith("video/")) mime = "image/jpeg";
          boolean video = mime.startsWith("video/");
          String ext = mime.equals("image/png") ? "png" : mime.equals("image/webp") ? "webp" : mime.equals("image/gif") ? "gif"
            : video ? (mime.contains("webm") ? "webm" : "mp4") : "jpg";
          String name = name0.replaceAll("[\\\\/:*?\"<>|]", "_");
          if (!name.toLowerCase().matches(".*\\.(jpe?g|png|webp|gif|mp4|webm|mov)$")) name = name + "." + ext;

          java.io.File dir = new java.io.File(getContext().getCacheDir(), "lnshare");
          dir.mkdirs();
          long now = System.currentTimeMillis();
          java.io.File[] old = dir.listFiles();
          if (old != null) for (java.io.File o : old) if (now - o.lastModified() > 21600000L) o.delete();
          java.io.File f = new java.io.File(dir, name);
          try (java.io.InputStream in = c.getInputStream(); java.io.FileOutputStream out = new java.io.FileOutputStream(f)) {
            byte[] buf = new byte[16384]; int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
          }
          final android.net.Uri uri = androidx.core.content.FileProvider.getUriForFile(
            getContext(), getContext().getPackageName() + ".fileprovider", f);
          final String fm = mime;
          getActivity().runOnUiThread(new Runnable() {
            @Override public void run() {
              try {
                Intent s = new Intent(Intent.ACTION_SEND);
                s.setType(fm);
                s.putExtra(Intent.EXTRA_STREAM, uri);
                s.setClipData(android.content.ClipData.newRawUri("", uri));
                s.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                Intent ch = Intent.createChooser(s, title);
                ch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                getActivity().startActivity(ch);
                call.resolve();
              } catch (Throwable e) { call.reject("Gagal membuka sheet bagikan"); }
            }
          });
        } catch (Throwable e) {
          call.reject("Gagal menyiapkan file: " + e.getMessage());
        } finally {
          if (c != null) { try { c.disconnect(); } catch (Exception ignored) { } }
        }
      }
    }, "ln-share-file").start();
  }

  /**
   * openFile({ url, name, mime, open }) -> unduh file APA SAJA (https) ke cache app, simpan salinannya ke folder
   * Unduhan (Download/LNMusic), lalu kalau open=true buka dengan aplikasi yang cocok (APK -> installer Android).
   * Dipakai tombol file/dokumen di chat, karena WebView tidak bisa mengunduh lewat <a download>.
   */
  @PluginMethod
  public void openFile(final PluginCall call) {
    final String link = call.getString("url");
    if (link == null || !link.startsWith("https://")) { call.reject("Alamat file tidak valid"); return; }
    final String name0 = call.getString("name", "file");
    final String mime0 = call.getString("mime", "");
    final Boolean ob = call.getBoolean("open", false);
    final boolean open = ob != null && ob.booleanValue();
    new Thread(new Runnable() {
      @Override public void run() {
        java.net.HttpURLConnection c = null;
        try {
          String name = (name0 == null ? "" : name0).replaceAll("[\\\\/:*?\"<>|]", "_").trim();
          if (name.isEmpty()) name = "file-" + System.currentTimeMillis();
          if (name.length() > 120) name = name.substring(name.length() - 120);

          c = (java.net.HttpURLConnection) new java.net.URL(link).openConnection();
          c.setConnectTimeout(15000); c.setReadTimeout(60000); c.setInstanceFollowRedirects(true);
          int code = c.getResponseCode();
          if (code / 100 != 2) { call.reject("Server menolak (" + code + ")"); return; }

          // tentukan mime dari ekstensi (server sering memberi octet-stream)
          String mime = mime0 == null ? "" : mime0.trim().toLowerCase();
          String ext = "";
          int dot = name.lastIndexOf('.');
          if (dot >= 0 && dot < name.length() - 1) ext = name.substring(dot + 1).toLowerCase();
          if (ext.equals("apk")) mime = "application/vnd.android.package-archive";
          else if (mime.isEmpty() || mime.equals("application/octet-stream")) {
            String g = ext.isEmpty() ? null : android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
            if (g != null) mime = g;
            else {
              String ct = c.getContentType();
              if (ct != null) mime = ct.split(";")[0].trim().toLowerCase();
            }
          }
          if (mime.isEmpty()) mime = "application/octet-stream";

          java.io.File dir = new java.io.File(getContext().getCacheDir(), "lnshare");
          dir.mkdirs();
          long now = System.currentTimeMillis();
          java.io.File[] old = dir.listFiles();
          if (old != null) for (java.io.File o : old) if (now - o.lastModified() > 21600000L) o.delete();
          final java.io.File f = new java.io.File(dir, name);
          try (java.io.InputStream in = c.getInputStream(); java.io.FileOutputStream out = new java.io.FileOutputStream(f)) {
            byte[] buf = new byte[16384]; int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
          }

          // salin ke folder Unduhan (Android 10+ lewat MediaStore, tanpa izin tambahan)
          boolean saved = false;
          try {
            if (android.os.Build.VERSION.SDK_INT >= 29) {
              android.content.ContentValues v = new android.content.ContentValues();
              v.put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, name);
              v.put(android.provider.MediaStore.MediaColumns.MIME_TYPE, mime);
              v.put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH, android.os.Environment.DIRECTORY_DOWNLOADS + "/LNMusic");
              v.put(android.provider.MediaStore.MediaColumns.IS_PENDING, 1);
              android.content.ContentResolver cr = getContext().getContentResolver();
              android.net.Uri du = cr.insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
              if (du != null) {
                try (java.io.InputStream in2 = new java.io.FileInputStream(f); java.io.OutputStream o2 = cr.openOutputStream(du)) {
                  byte[] b2 = new byte[16384]; int n2;
                  while ((n2 = in2.read(b2)) != -1) o2.write(b2, 0, n2);
                } catch (Exception copyErr) {
                  try { cr.delete(du, null, null); } catch (Exception ignored) { }
                  throw copyErr;
                }
                v.clear();
                v.put(android.provider.MediaStore.MediaColumns.IS_PENDING, 0);
                cr.update(du, v, null, null);
                saved = true;
              }
            } else {
              java.io.File pub = new java.io.File(android.os.Environment.getExternalStoragePublicDirectory(
                android.os.Environment.DIRECTORY_DOWNLOADS), "LNMusic");
              pub.mkdirs();
              java.io.File df = new java.io.File(pub, name);
              try (java.io.InputStream in2 = new java.io.FileInputStream(f); java.io.FileOutputStream o2 = new java.io.FileOutputStream(df)) {
                byte[] b2 = new byte[16384]; int n2;
                while ((n2 = in2.read(b2)) != -1) o2.write(b2, 0, n2);
              }
              saved = true;
            }
          } catch (Throwable se) { saved = false; }
          final boolean fSaved = saved;

          if (!open) {
            if (!fSaved) { call.reject("Gagal menyimpan ke folder Unduhan"); return; }
            JSObject r = new JSObject(); r.put("saved", true); call.resolve(r);
            return;
          }

          final android.net.Uri uri = androidx.core.content.FileProvider.getUriForFile(
            getContext(), getContext().getPackageName() + ".fileprovider", f);
          final String fm = mime;
          getActivity().runOnUiThread(new Runnable() {
            @Override public void run() {
              try {
                Intent s = new Intent(Intent.ACTION_VIEW);
                s.setDataAndType(uri, fm);
                s.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                getActivity().startActivity(s);
                JSObject r = new JSObject(); r.put("saved", fSaved); call.resolve(r);
              } catch (android.content.ActivityNotFoundException nf) {
                if (fSaved) call.reject("Tersimpan di Unduhan, tapi tidak ada aplikasi untuk membuka file ini");
                else call.reject("Tidak ada aplikasi untuk membuka file ini");
              } catch (Throwable e) { call.reject("Gagal membuka file"); }
            }
          });
        } catch (Throwable e) {
          call.reject("Gagal mengunduh file: " + e.getMessage());
        } finally {
          if (c != null) { try { c.disconnect(); } catch (Exception ignored) { } }
        }
      }
    }, "ln-open-file").start();
  }
}
