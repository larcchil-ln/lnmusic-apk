#!/usr/bin/env python3
"""Apply the LNMusic native integration fixes to the extracted APK project."""
import json
import pathlib
import shutil
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
overlay = root / "android-overlay"
config_path = root / "capacitor.config.json"

# The APK must load the website from its bundled www/ assets. A remote server.url
# makes the WebView origin differ from Capacitor's localhost bridge origin.
cfg = json.loads(config_path.read_text(encoding="utf-8"))
server = cfg.setdefault("server", {})
server.pop("url", None)
server["androidScheme"] = "https"
# Dipaksa (bukan setdefault): config lama di lnmusic-apk.zip masih memuat "*.vercel.app" (semua project Vercel orang lain).
server["allowNavigation"] = ["lnmusic.web.id", "*.lnmusic.web.id", "lnmusic.vercel.app"]
config_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

LOCAL_PLUGIN = r'''package com.lnmusic.app;

import android.Manifest;
import android.content.ContentUris;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.Base64;
import java.io.ByteArrayOutputStream;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
import androidx.core.content.ContextCompat;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Set;

@CapacitorPlugin(name = "LocalMusic", permissions = {
  @Permission(strings = { Manifest.permission.READ_EXTERNAL_STORAGE }, alias = "storage"),
  @Permission(strings = { "android.permission.READ_MEDIA_AUDIO" }, alias = "audio")
})
public class LocalMusicPlugin extends Plugin {
  private static final HashMap<Long, MusicService.Item> LIB = new HashMap<>();

  @Override
  public void load() {
    MusicService.listener = new MusicService.StateListener() {
      @Override public void onState(JSObject s) { notifyListeners("state", s); }
    };
  }

  private String alias() { return Build.VERSION.SDK_INT >= 33 ? "audio" : "storage"; }
  private boolean ok() { return getPermissionState(alias()) == PermissionState.GRANTED; }

  @PluginMethod
  public void checkPerm(PluginCall call) {
    JSObject r = new JSObject();
    r.put("granted", ok());
    call.resolve(r);
  }

  @PluginMethod
  public void requestPerm(PluginCall call) {
    if (ok()) { checkPerm(call); return; }
    requestPermissionForAlias(alias(), call, "afterReq");
  }

  @PermissionCallback
  private void afterReq(PluginCall call) { checkPerm(call); }

  @PluginMethod
  public void scan(PluginCall call) {
    if (!ok()) { requestPermissionForAlias(alias(), call, "afterScan"); return; }
    doScan(call);
  }

  @PermissionCallback
  private void afterScan(PluginCall call) {
    if (ok()) doScan(call);
    else call.reject("Izin akses musik ditolak. Aktifkan izin Musik dan audio di Pengaturan Android.");
  }

  // Format file per lagu (ekstensi|mime), dikirim ke JS untuk ditampilkan sebagai FLAC / MP3 / OPUS dst.
  private static final java.util.HashMap<String, String> FMT = new java.util.HashMap<>();

  private void doScan(PluginCall call) {
    FMT.clear();
    try {
      final int minDur = call.getInt("minDuration", 30000);
      final String selection = MediaStore.Audio.Media.IS_MUSIC + " != 0 AND "
        + MediaStore.Audio.Media.DURATION + " >= ?";
      final String[] selectionArgs = new String[] { String.valueOf(minDur) };
      final String[] projection = {
        MediaStore.Audio.Media._ID,
        MediaStore.Audio.Media.TITLE,
        MediaStore.Audio.Media.ARTIST,
        MediaStore.Audio.Media.ALBUM,
        MediaStore.Audio.Media.DURATION,
        MediaStore.Audio.Media.ALBUM_ID,
        MediaStore.Audio.Media.DISPLAY_NAME,
        MediaStore.Audio.Media.MIME_TYPE
      };

      List<String> volumes = new ArrayList<>();
      if (Build.VERSION.SDK_INT >= 29) {
        Set<String> names = MediaStore.getExternalVolumeNames(getContext());
        volumes.addAll(names);
        if (volumes.isEmpty()) volumes.add(MediaStore.VOLUME_EXTERNAL_PRIMARY);
        Collections.sort(volumes, new Comparator<String>() {
          @Override public int compare(String a, String b) {
            boolean ap = MediaStore.VOLUME_EXTERNAL_PRIMARY.equals(a);
            boolean bp = MediaStore.VOLUME_EXTERNAL_PRIMARY.equals(b);
            if (ap == bp) return a.compareToIgnoreCase(b);
            return ap ? -1 : 1;
          }
        });
      } else {
        volumes.add("external");
      }

      ArrayList<MusicService.Item> found = new ArrayList<>();
      int queriedVolumes = 0;
      for (String volume : volumes) {
        Uri audioBase = Build.VERSION.SDK_INT >= 29
          ? MediaStore.Audio.Media.getContentUri(volume)
          : MediaStore.Audio.Media.EXTERNAL_CONTENT_URI;
        try (Cursor cursor = getContext().getContentResolver().query(
            audioBase, projection, selection, selectionArgs,
            MediaStore.Audio.Media.TITLE + " COLLATE NOCASE ASC")) {
          if (cursor == null) continue;
          queriedVolumes++;
          while (cursor.moveToNext()) {
            MusicService.Item item = new MusicService.Item();
            long mediaId = cursor.getLong(0);
            item.id = mediaId; // diganti menjadi ID antrean unik setelah semua volume dipindai
            item.title = cursor.getString(1) == null ? "Tanpa judul" : cursor.getString(1);
            String artist = cursor.getString(2);
            item.artist = (artist == null || artist.equals("<unknown>")) ? "Artis tidak dikenal" : artist;
            item.album = cursor.getString(3) == null ? "" : cursor.getString(3);
            item.dur = cursor.getLong(4);
            item.albumId = cursor.getLong(5);
            item.volumeName = volume;
            try {
              String dn = cursor.getString(6), mt = cursor.getString(7), ex = "";
              if (dn != null && dn.lastIndexOf('.') >= 0) ex = dn.substring(dn.lastIndexOf('.') + 1).toLowerCase(java.util.Locale.ROOT);
              FMT.put(ContentUris.withAppendedId(audioBase, mediaId).toString(), ex + "|" + (mt == null ? "" : mt));
            } catch (Exception ignored) { }
            item.storage = (Build.VERSION.SDK_INT < 29 || MediaStore.VOLUME_EXTERNAL_PRIMARY.equals(volume))
              ? "Memori Internal" : "Kartu SD";
            item.uri = ContentUris.withAppendedId(audioBase, mediaId);
            if (Build.VERSION.SDK_INT >= 29) {
              Uri albumBase = MediaStore.Audio.Albums.getContentUri(volume);
              item.albumUri = ContentUris.withAppendedId(albumBase, item.albumId);
            } else {
              item.albumUri = ContentUris.withAppendedId(
                Uri.parse("content://media/external/audio/albums"), item.albumId);
            }
            found.add(item);
          }
        } catch (SecurityException volumeError) {
          // Volume yang tidak tersedia/tidak dapat dibaca tidak boleh menggagalkan volume lain.
        }
      }

      Collections.sort(found, new Comparator<MusicService.Item>() {
        @Override public int compare(MusicService.Item a, MusicService.Item b) {
          return a.title.compareToIgnoreCase(b.title);
        }
      });

      JSArray items = new JSArray();
      LIB.clear();
      long queueId = 1;
      for (MusicService.Item item : found) {
        item.id = queueId++;
        LIB.put(item.id, item);
        JSObject row = new JSObject();
        row.put("id", item.id);
        row.put("title", item.title);
        row.put("artist", item.artist);
        row.put("album", item.album);
        row.put("dur", item.dur);
        row.put("storage", item.storage);
        String ff = item.uri == null ? null : FMT.get(item.uri.toString());
        if (ff != null) { int bar = ff.indexOf('|'); row.put("ext", ff.substring(0, bar)); row.put("mime", ff.substring(bar + 1)); }
        items.put(row);
      }

      JSObject result = new JSObject();
      result.put("items", items);
      result.put("locations", queriedVolumes);
      call.resolve(result);
    } catch (Exception e) {
      call.reject("Gagal memindai musik: " + e.getMessage(), e);
    }
  }

  @PluginMethod
  public void play(PluginCall call) {
    JSArray ids = call.getArray("ids");
    if (ids == null) { call.reject("Daftar lagu kosong"); return; }
    int index = call.getInt("index", 0);
    ArrayList<MusicService.Item> list = new ArrayList<>();
    MusicService.Item start = null;
    for (int i = 0; i < ids.length(); i++) {
      try {
        MusicService.Item item = LIB.get(ids.getLong(i));
        if (item == null) continue;
        list.add(item);
        if (i == index) start = item;
      } catch (Exception ignored) {}
    }
    if (list.isEmpty()) { call.reject("Lagu tidak ditemukan. Silakan pindai ulang."); return; }
    MusicService.queueIn = list;
    MusicService.startIndexIn = start == null ? 0 : Math.max(0, list.indexOf(start));
    try {
      ContextCompat.startForegroundService(getContext(),
        new Intent(getContext(), MusicService.class).setAction(MusicService.A_START));
      call.resolve();
    } catch (Exception e) { call.reject("Gagal memulai pemutar: " + e.getMessage(), e); }
  }

  @PluginMethod public void pause(PluginCall call) { MusicService.exec(MusicService.A_PAUSE, 0); call.resolve(); }
  @PluginMethod public void resume(PluginCall call) { MusicService.exec(MusicService.A_RESUME, 0); call.resolve(); }
  @PluginMethod public void toggle(PluginCall call) { MusicService.exec(MusicService.A_TOGGLE, 0); call.resolve(); }
  @PluginMethod public void next(PluginCall call) { MusicService.exec(MusicService.A_NEXT, 0); call.resolve(); }
  @PluginMethod public void prev(PluginCall call) { MusicService.exec(MusicService.A_PREV, 0); call.resolve(); }
  @PluginMethod public void stop(PluginCall call) { MusicService.exec(MusicService.A_STOP, 0); call.resolve(); }

  @PluginMethod
  public void seek(PluginCall call) {
    MusicService.exec(MusicService.A_SEEK, call.getInt("ms", 0));
    call.resolve();
  }

  @PluginMethod
  public void setMode(PluginCall call) {
    boolean shuffle = Boolean.TRUE.equals(call.getBoolean("shuffle", false));
    int repeat = call.getInt("repeat", 0);
    MusicService.exec(MusicService.A_MODE, (shuffle ? 4 : 0) | (repeat & 3));
    call.resolve();
  }

  @PluginMethod
  public void getArtwork(PluginCall call) {
    long id = call.getData().optLong("id", -1L);
    MusicService.Item item = LIB.get(id);
    if (item == null) { call.resolve(new JSObject()); return; }
    try {
      Bitmap bitmap = loadArt(item);
      if (bitmap == null) { call.resolve(new JSObject()); return; }
      Bitmap scaled = bitmap;
      if (bitmap.getWidth() > 512 || bitmap.getHeight() > 512) {
        float scale = Math.min(512f / bitmap.getWidth(), 512f / bitmap.getHeight());
        scaled = Bitmap.createScaledBitmap(bitmap, Math.max(1, Math.round(bitmap.getWidth()*scale)), Math.max(1, Math.round(bitmap.getHeight()*scale)), true);
        if (scaled != bitmap) bitmap.recycle();
      }
      ByteArrayOutputStream out = new ByteArrayOutputStream();
      scaled.compress(Bitmap.CompressFormat.JPEG, 84, out);
      scaled.recycle();
      JSObject result = new JSObject();
      result.put("dataUrl", "data:image/jpeg;base64," + Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP));
      call.resolve(result);
    } catch (Exception e) { call.resolve(new JSObject()); }
  }

  private Bitmap decodeBytes(byte[] raw) {
    if (raw == null || raw.length == 0) return null;
    BitmapFactory.Options bounds = new BitmapFactory.Options();
    bounds.inJustDecodeBounds = true;
    BitmapFactory.decodeByteArray(raw, 0, raw.length, bounds);
    BitmapFactory.Options opts = new BitmapFactory.Options();
    opts.inSampleSize = Math.max(1, Math.min(bounds.outWidth, bounds.outHeight) / 512);
    return BitmapFactory.decodeByteArray(raw, 0, raw.length, opts);
  }

  // Urutan: sampul yang tertanam di file musik (metadata bawaan lagu) -> album art MediaStore -> thumbnail sistem (Android 10+)
  private Bitmap loadArt(MusicService.Item item) {
    if (item.uri != null) {
      android.media.MediaMetadataRetriever r = new android.media.MediaMetadataRetriever();
      try {
        r.setDataSource(getContext(), item.uri);
        Bitmap b = decodeBytes(r.getEmbeddedPicture());
        if (b != null) return b;
      } catch (Exception ignored) {
      } finally {
        try { r.release(); } catch (Exception ignored) { }
      }
    }
    if (item.albumUri != null) {
      try (java.io.InputStream in = getContext().getContentResolver().openInputStream(item.albumUri)) {
        if (in != null) { Bitmap b = decodeBytes(readAll(in)); if (b != null) return b; }
      } catch (Exception ignored) { }
    }
    if (Build.VERSION.SDK_INT >= 29 && item.uri != null) {
      try { return getContext().getContentResolver().loadThumbnail(item.uri, new android.util.Size(512, 512), null); } catch (Exception ignored) { }
    }
    return null;
  }

  private byte[] readAll(java.io.InputStream input) throws java.io.IOException {
    ByteArrayOutputStream output = new ByteArrayOutputStream();
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
    return output.toByteArray();
  }

  // Baca potongan byte file lagu (untuk disiarkan ke room). id = ID antrean hasil scan(), bukan _ID MediaStore.
  // Hasil: { data: base64, size: total byte, mime }. offset sebaiknya kelipatan 3 supaya potongan base64 bisa disambung.
  @PluginMethod
  public void readChunk(PluginCall call) {
    long id = call.getData().optLong("id", -1L);
    MusicService.Item item = LIB.get(id);
    // LIB bisa sudah diganti oleh pindai ulang, padahal pemutar masih memegang lagu lama: cari juga di antrean pemutar.
    if (item == null || item.uri == null) item = MusicService.itemById(id);
    if (item == null || item.uri == null) {
      call.reject("Lagu tidak ditemukan. Pindai ulang musik. [v3 id=" + id + " lib=" + LIB.size() + " item=" + (item == null ? "null" : "uri-null") + "]");
      return;
    }
    long offset = call.getData().optLong("offset", 0L);
    int length = call.getData().optInt("length", 0);
    if (offset < 0) offset = 0;
    if (length < 1) length = 1;
    if (length > 262144) length = 262144;
    try (android.os.ParcelFileDescriptor pfd = getContext().getContentResolver().openFileDescriptor(item.uri, "r")) {
      if (pfd == null) { call.reject("File lagu tidak bisa dibuka"); return; }
      try (java.io.FileInputStream in = new java.io.FileInputStream(pfd.getFileDescriptor())) {
        java.nio.channels.FileChannel ch = in.getChannel();
        long size = ch.size();
        if (size <= 0) size = pfd.getStatSize();
        byte[] buf = new byte[length];
        int got = 0;
        if (offset < size) {
          ch.position(offset);
          java.nio.ByteBuffer bb = java.nio.ByteBuffer.wrap(buf);
          while (got < length) {
            int n = ch.read(bb);
            if (n < 0) break;
            got += n;
          }
        }
        byte[] out = got == buf.length ? buf : java.util.Arrays.copyOf(buf, got);
        String mime = getContext().getContentResolver().getType(item.uri);
        JSObject r = new JSObject();
        r.put("data", Base64.encodeToString(out, Base64.NO_WRAP));
        r.put("size", size);
        r.put("mime", (mime != null && mime.startsWith("audio/")) ? mime : "audio/mpeg");
        call.resolve(r);
      }
    } catch (Exception e) {
      call.reject("Gagal membaca file lagu: " + e.getMessage(), e);
    }
  }

  // Simpan foto/video dari chat ke Galeri (album LNMusic). Android 10+ lewat MediaStore (tanpa izin tambahan).
  @PluginMethod
  public void saveMedia(PluginCall call) {
    String link = call.getString("url");
    if (link == null || !link.startsWith("https://")) { call.reject("Alamat file tidak valid"); return; }
    String name = call.getString("name", "LNMusic-" + System.currentTimeMillis());
    String mime = call.getString("mime", "");
    if (mime == null) mime = "";
    java.net.HttpURLConnection c = null;
    try {
      c = (java.net.HttpURLConnection) new java.net.URL(link).openConnection();
      c.setConnectTimeout(15000);
      c.setReadTimeout(60000);
      c.setInstanceFollowRedirects(true);
      int code = c.getResponseCode();
      if (code / 100 != 2) { call.reject("Server menolak (" + code + ")"); return; }
      String ct = c.getContentType();
      if (ct != null) {
        ct = ct.split(";")[0].trim().toLowerCase();
        if (ct.startsWith("image/") || ct.startsWith("video/")) mime = ct;
      }
      if (!mime.startsWith("image/") && !mime.startsWith("video/")) mime = "image/jpeg";
      boolean video = mime.startsWith("video/");
      String ext = mime.equals("image/png") ? "png" : mime.equals("image/webp") ? "webp" : mime.equals("image/gif") ? "gif"
        : video ? (mime.contains("webm") ? "webm" : "mp4") : "jpg";
      name = name.replaceAll("[\\\\/:*?\"<>|]", "_");
      if (!name.toLowerCase().matches(".*\\.(jpe?g|png|webp|gif|mp4|webm|mov)$")) name = name + "." + ext;
      try (java.io.InputStream in = c.getInputStream()) {
        if (Build.VERSION.SDK_INT >= 29) {
          android.content.ContentValues v = new android.content.ContentValues();
          v.put(MediaStore.MediaColumns.DISPLAY_NAME, name);
          v.put(MediaStore.MediaColumns.MIME_TYPE, mime);
          v.put(MediaStore.MediaColumns.RELATIVE_PATH,
            (video ? android.os.Environment.DIRECTORY_MOVIES : android.os.Environment.DIRECTORY_PICTURES) + "/LNMusic");
          v.put(MediaStore.MediaColumns.IS_PENDING, 1);
          Uri base = video ? MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
            : MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
          android.content.ContentResolver cr = getContext().getContentResolver();
          Uri uri = cr.insert(base, v);
          if (uri == null) { call.reject("Tidak bisa membuat file di Galeri"); return; }
          try (java.io.OutputStream out = cr.openOutputStream(uri)) {
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
          } catch (Exception copyErr) {
            try { cr.delete(uri, null, null); } catch (Exception ignored) { }
            throw copyErr;
          }
          v.clear();
          v.put(MediaStore.MediaColumns.IS_PENDING, 0);
          cr.update(uri, v, null, null);
        } else {
          java.io.File dir = new java.io.File(android.os.Environment.getExternalStoragePublicDirectory(
            video ? android.os.Environment.DIRECTORY_MOVIES : android.os.Environment.DIRECTORY_PICTURES), "LNMusic");
          if (!dir.exists() && !dir.mkdirs()) { call.reject("Folder Galeri tidak bisa dibuat. Cek izin penyimpanan."); return; }
          int dot = name.lastIndexOf('.');
          String stem = dot > 0 ? name.substring(0, dot) : name;
          String suffix = dot > 0 ? name.substring(dot) : "";
          java.io.File f = new java.io.File(dir, name);
          for (int i = 1; f.exists() && i < 1000; i++) f = new java.io.File(dir, stem + " (" + i + ")" + suffix);
          try (java.io.FileOutputStream out = new java.io.FileOutputStream(f)) {
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
          }
          android.media.MediaScannerConnection.scanFile(getContext(), new String[] { f.getAbsolutePath() }, new String[] { mime }, null);
        }
      }
      call.resolve();
    } catch (Exception e) {
      call.reject("Gagal menyimpan: " + e.getMessage(), e);
    } finally {
      if (c != null) { try { c.disconnect(); } catch (Exception ignored) { } }
    }
  }

  // Simpan dokumen (apk, zip, pdf, dll) dari chat ke folder Unduhan/LNMusic. Android 10+ lewat MediaStore (tanpa izin tambahan).
  @PluginMethod
  public void saveFile(PluginCall call) {
    String link = call.getString("url");
    if (link == null || !link.startsWith("https://")) { call.reject("Alamat file tidak valid"); return; }
    String name = call.getString("name", "LNMusic-" + System.currentTimeMillis());
    String mime = call.getString("mime", "");
    if (mime == null || mime.length() == 0) mime = "application/octet-stream";
    name = name.replaceAll("[\\\\/:*?\"<>|]", "_");
    if (name.length() == 0) name = "LNMusic-" + System.currentTimeMillis();
    java.net.HttpURLConnection c = null;
    try {
      c = (java.net.HttpURLConnection) new java.net.URL(link).openConnection();
      c.setConnectTimeout(15000);
      c.setReadTimeout(120000);
      c.setInstanceFollowRedirects(true);
      int code = c.getResponseCode();
      if (code / 100 != 2) { call.reject("Server menolak (" + code + ")"); return; }
      try (java.io.InputStream in = c.getInputStream()) {
        if (Build.VERSION.SDK_INT >= 29) {
          android.content.ContentValues v = new android.content.ContentValues();
          v.put(MediaStore.MediaColumns.DISPLAY_NAME, name);
          v.put(MediaStore.MediaColumns.MIME_TYPE, mime);
          v.put(MediaStore.MediaColumns.RELATIVE_PATH, android.os.Environment.DIRECTORY_DOWNLOADS + "/LNMusic");
          v.put(MediaStore.MediaColumns.IS_PENDING, 1);
          android.content.ContentResolver cr = getContext().getContentResolver();
          Uri uri = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
          if (uri == null) { call.reject("Tidak bisa membuat file di Unduhan"); return; }
          try (java.io.OutputStream out = cr.openOutputStream(uri)) {
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
          } catch (Exception copyErr) {
            try { cr.delete(uri, null, null); } catch (Exception ignored) { }
            throw copyErr;
          }
          v.clear();
          v.put(MediaStore.MediaColumns.IS_PENDING, 0);
          cr.update(uri, v, null, null);
        } else {
          java.io.File dir = new java.io.File(android.os.Environment.getExternalStoragePublicDirectory(
            android.os.Environment.DIRECTORY_DOWNLOADS), "LNMusic");
          if (!dir.exists() && !dir.mkdirs()) { call.reject("Folder Unduhan tidak bisa dibuat. Cek izin penyimpanan."); return; }
          int dot = name.lastIndexOf('.');
          String stem = dot > 0 ? name.substring(0, dot) : name;
          String suffix = dot > 0 ? name.substring(dot) : "";
          java.io.File f = new java.io.File(dir, name);
          for (int i = 1; f.exists() && i < 1000; i++) f = new java.io.File(dir, stem + " (" + i + ")" + suffix);
          try (java.io.FileOutputStream out = new java.io.FileOutputStream(f)) {
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
          }
          android.media.MediaScannerConnection.scanFile(getContext(), new String[] { f.getAbsolutePath() }, new String[] { mime }, null);
        }
      }
      call.resolve();
    } catch (Exception e) {
      call.reject("Gagal menyimpan: " + e.getMessage(), e);
    } finally {
      if (c != null) { try { c.disconnect(); } catch (Exception ignored) { } }
    }
  }

  @PluginMethod
  public void getState(PluginCall call) { call.resolve(MusicService.snapshot()); }

  @PluginMethod
  public void fxInfo(PluginCall call) { call.resolve(MusicService.fxInfo()); }

  @PluginMethod
  public void fxSet(PluginCall call) {
    boolean on = Boolean.TRUE.equals(call.getBoolean("enabled", false));
    int bass = call.getInt("bass", 0);
    int virt = call.getInt("virt", 0);
    JSArray lv = call.getArray("levels", new JSArray());
    short[] levels = new short[lv.length()];
    for (int i = 0; i < levels.length; i++) levels[i] = (short) lv.optInt(i, 0);
    MusicService.fxSet(on, levels, bass, virt);
    call.resolve();
  }
}
'''

plugin_path = overlay / "LocalMusicPlugin.java"
plugin_path.write_text(LOCAL_PLUGIN, encoding="utf-8")

music_path = overlay / "MusicService.java"
music = music_path.read_text(encoding="utf-8")
old_item = "    public String title, artist, album;\n    public Uri uri;"
new_item = "    public String title, artist, album, volumeName, storage;\n    public Uri uri, albumUri;"
if old_item not in music:
    raise SystemExit("MusicService.Item declaration changed; refusing unsafe patch")
music = music.replace(old_item, new_item, 1)
old_art = '          Uri a = ContentUris.withAppendedId(Uri.parse("content://media/external/audio/albums"), it.albumId);'
new_art = '          Uri a = it.albumUri != null ? it.albumUri : ContentUris.withAppendedId(Uri.parse("content://media/external/audio/albums"), it.albumId);'
if old_art not in music:
    raise SystemExit("MusicService album-art URI changed; refusing unsafe patch")
music = music.replace(old_art, new_art, 1)
old_state = "  JSObject state() {"
new_state = """  public static Item itemById(long id) {
    MusicService s = inst;
    if (s == null) return null;
    try {
      for (Item it : new ArrayList<>(s.q)) if (it != null && it.id == id) return it;
    } catch (Exception ignored) { }
    return null;
  }

  JSObject state() {"""
if old_state not in music:
    raise SystemExit("MusicService.state() declaration changed; refusing unsafe patch")
music = music.replace(old_state, new_state, 1)
music_path.write_text(music, encoding="utf-8")

# Make manifest permissions/services idempotent and independent of one another.
apply_py = r'''import pathlib
import shutil

base = pathlib.Path("android/app/src/main")
dst = base / "java/com/lnmusic/app"
dst.mkdir(parents=True, exist_ok=True)

for name in ["MainActivity.java", "PlayService.java", "BackgroundPlayPlugin.java", "MusicService.java", "LocalMusicPlugin.java", "RoomService.java"]:
    shutil.copy("android-overlay/" + name, dst / name)

manifest = base / "AndroidManifest.xml"
text = manifest.read_text(encoding="utf-8")
permissions = [
    ('INTERNET', None),
    ('ACCESS_NETWORK_STATE', None),
    ('CAMERA', None),
    ('RECORD_AUDIO', None),
    ('MODIFY_AUDIO_SETTINGS', None),
    ('POST_NOTIFICATIONS', None),
    ('WAKE_LOCK', None),
    ('VIBRATE', None),
    ('FOREGROUND_SERVICE', None),
    ('FOREGROUND_SERVICE_MEDIA_PLAYBACK', None),
    ('READ_EXTERNAL_STORAGE', '32'),
    ('READ_MEDIA_AUDIO', None),
    ('READ_MEDIA_IMAGES', None),
    ('READ_MEDIA_VIDEO', None),
    ('WRITE_EXTERNAL_STORAGE', '28'),
]
additions = []
for permission, max_sdk in permissions:
    full = "android.permission." + permission
    if full not in text:
        suffix = ' android:maxSdkVersion="' + max_sdk + '"' if max_sdk else ''
        additions.append('    <uses-permission android:name="' + full + '"' + suffix + ' />')
for feature in ["android.hardware.camera", "android.hardware.microphone"]:
    if feature not in text:
        additions.append('    <uses-feature android:name="' + feature + '" android:required="false" />')
if additions:
    marker = "<application"
    if marker not in text:
        raise SystemExit("AndroidManifest.xml has no application element")
    text = text.replace(marker, "\n".join(additions) + "\n    " + marker, 1)

services = [
    (".PlayService", '        <service android:name=".PlayService" android:exported="false" android:foregroundServiceType="mediaPlayback" />'),
    (".MusicService", '        <service android:name=".MusicService" android:exported="false" android:foregroundServiceType="mediaPlayback" />'),
    (".RoomService", '        <service android:name=".RoomService" android:exported="false" android:foregroundServiceType="mediaPlayback" />'),
]
for name, declaration in services:
    if 'android:name="' + name + '"' not in text:
        text = text.replace("</application>", declaration + "\n    </application>", 1)
manifest.write_text(text, encoding="utf-8")

shutil.copytree("android-overlay/res", base / "res", dirs_exist_ok=True)

# --- Splash peluncuran: logo di atas latar gradien putih -> hijau ---
import re
styles = base / "res/values/styles.xml"
if styles.exists():
    st = styles.read_text(encoding="utf-8")
    m = re.search(r'<style name="AppTheme\.NoActionBarLaunch"\s+parent="([^"]+)"\s*>.*?</style>', st, re.S)
    parent = m.group(1) if m else "Theme.SplashScreen"
    items = ['        <item name="android:background">@drawable/ln_splash</item>']
    if "SplashScreen" in parent:
        items += [
            '        <item name="windowSplashScreenBackground">#FFFFFF</item>',
            '        <item name="windowSplashScreenAnimatedIcon">@drawable/ln_splash_icon</item>',
            '        <item name="postSplashScreenTheme">@style/AppTheme.NoActionBar</item>',
        ]
    blk = '<style name="AppTheme.NoActionBarLaunch" parent="' + parent + '">\n' + "\n".join(items) + '\n    </style>'
    if m:
        st = st[:m.start()] + blk + st[m.end():]
    else:
        st = st.replace("</resources>", "    " + blk + "\n</resources>", 1)
    styles.write_text(st, encoding="utf-8")
    print("LNMusic splash theme applied (parent=" + parent + ")")
else:
    print("styles.xml tidak ditemukan; splash native dilewati")
print("LNMusic Android overlay, media permissions, and services applied.")
'''
(overlay / "apply.py").write_text(apply_py, encoding="utf-8")

print("Patched local Capacitor asset mode and multi-volume MediaStore scanner.")
