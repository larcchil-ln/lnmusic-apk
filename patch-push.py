#!/usr/bin/env python3
"""Tambah push FCM (panggilan + chat) ke proyek APK LNMusic.
Dipanggil dari build-apk.yml:  python3 patch-push.py project
Menulis file Java ke android-overlay/ dan apply-push.py (dijalankan setelah apply.py)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
overlay = root / "android-overlay"

FCM_SERVICE = r'''package com.lnmusic.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import androidx.core.app.NotificationCompat;
import androidx.core.app.Person;
import androidx.core.app.RemoteInput;
import androidx.core.graphics.drawable.IconCompat;
import com.getcapacitor.JSObject;
import com.google.firebase.messaging.FirebaseMessagingService;
import com.google.firebase.messaging.RemoteMessage;
import java.util.Map;

/** Menerima push dari server (data-only, prioritas tinggi): call / cancel / chat. Jalan walau app ditutup. */
public class LnFcmService extends FirebaseMessagingService {
  static final String CH_CALL = "lnmusic_call_v1", CH_CHAT = "lnmusic_chat_v1";
  static final int ID_CALL = 7001, ID_CHAT = 7002;
  static final long RING_MS = 45000;
  static volatile long callTs = 0;
  static volatile String callName = "", callFrom = "";
  static volatile boolean answered = false;
  static volatile long answeredAt = 0;
  static volatile String answeredFrom = "";

  @Override
  public void onNewToken(String token) {
    JSObject o = new JSObject();
    o.put("token", token);
    LnPushPlugin.emit("token", o);
  }

  @Override
  public void onMessageReceived(RemoteMessage m) {
    Map<String, String> d = m.getData();
    if (d == null) return;
    String type = d.get("type");
    if (type == null) return;
    Context c = getApplicationContext();
    long ts = 0;
    try { ts = Long.parseLong(String.valueOf(d.get("ts"))); } catch (Exception e) { ts = System.currentTimeMillis(); }
    String name = d.get("name") == null ? "Pasanganmu" : d.get("name");
    String from = d.get("who") != null ? d.get("who") : (d.get("from") == null ? "" : d.get("from"));
    if ("call".equals(type)) {
      if (System.currentTimeMillis() - ts > RING_MS) return;   // terlambat sampai: jangan berdering lagi
      showCall(c, name, from);
    } else if ("cancel".equals(type)) {
      clearCall(c);
    } else if ("chat".equals(type)) {
      boolean fgNow = LnPushPlugin.fg;
      if (fgNow) {                                              // app sedang dibuka: minta app menyegarkan chat, notifikasi tetap muncul
        JSObject co = new JSObject(); co.put("name", name);
        LnPushPlugin.emit("chat", co);
      }
      showChat(c, name, from, d.get("body") == null ? "" : d.get("body"), fgNow);
    } else if ("sbchat".equals(type)) {                         // pesan chat (Supabase): tampil hanya kalau app tidak sedang dibuka
      if (!LnPushPlugin.fg) {
        String scid = d.get("cid") == null ? "" : d.get("cid");
        showSbChat(c, name, d.get("body") == null ? "" : d.get("body"), scid, d.get("mt"), d.get("img"));
        if (scid.length() > 0) LnSbApi.call(c, "ack", scid, "");   // centang dua (terkirim) langsung, walau app tertutup
      }
    } else if ("sbcall".equals(type)) {                         // telepon suara chat Supabase: dering layar penuh hanya kalau app tidak sedang dibuka
      if (System.currentTimeMillis() - ts > RING_MS) return;
      if (!LnPushPlugin.fg) showSbCall(c, name, d.get("cid") == null ? "" : d.get("cid"), d.get("id") == null ? "" : d.get("id"), ts);
    } else if ("sbcancel".equals(type)) {                       // penelepon membatalkan / tidak dijawab
      clearSbCall(c);
      if (!LnPushPlugin.fg) showSbMissed(c, name, d.get("cid") == null ? "" : d.get("cid"));
    } else if ("answered".equals(type)) {                       // pasangan menjawab panggilanmu
      if (!LnPushPlugin.fg) showAnswered(c, name);
    }
  }

  private static NotificationManager nm(Context c) { return (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE); }

  private static PendingIntent open(Context c, int code, String extra) {
    Intent i = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
    if (extra != null) i.putExtra(extra, true);
    return PendingIntent.getActivity(c, code, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
  }

  static void showCall(Context c, String name, String from) {
    callTs = System.currentTimeMillis(); callName = name; callFrom = from;
    NotificationManager nm = nm(c);
    Uri ring = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE);
    long[] vib = new long[] { 0, 800, 600, 800, 600, 800, 600, 800 };
    if (Build.VERSION.SDK_INT >= 26) {
      NotificationChannel ch = new NotificationChannel(CH_CALL, "Panggilan LNMusic", NotificationManager.IMPORTANCE_HIGH);
      AudioAttributes aa = new AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
      ch.setSound(ring, aa);
      ch.enableVibration(true); ch.setVibrationPattern(vib);
      ch.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
      nm.createNotificationChannel(ch);
    }
    PendingIntent full = open(c, 11, "ln_ring");
    PendingIntent answer = open(c, 12, "ln_answer");
    Intent dec = new Intent(c, LnCallReceiver.class).setAction("com.lnmusic.app.CALL_DECLINE");
    PendingIntent decline = PendingIntent.getBroadcast(c, 13, dec, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);

    NotificationCompat.Builder b = new NotificationCompat.Builder(c, CH_CALL)
      .setSmallIcon(ic(c, "ln_stat_call"))
      .setColor(GREEN).setColorized(false)
      .setLargeIcon(avatar(name))
      .setContentTitle(name)
      .setContentText("Panggilan masuk di LNMusic")
      .setCategory(NotificationCompat.CATEGORY_CALL)
      .setPriority(NotificationCompat.PRIORITY_MAX)
      .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
      .setOngoing(true).setAutoCancel(false)
      .setTimeoutAfter(RING_MS)
      .setSound(ring).setVibrate(vib)
      .setFullScreenIntent(full, true)
      .setContentIntent(full);
    // Tombol pakai teks sendiri (Tolak / Jawab), bukan CallStyle bawaan sistem yang labelnya tidak bisa diubah
    b.addAction(ic(c, "ln_ic_decline"), "Tolak", decline).addAction(ic(c, "ln_stat_call"), "Jawab", answer);
    Notification n = b.build();
    n.flags |= Notification.FLAG_INSISTENT;   // nada dering diulang sampai diangkat / ditolak / habis waktu
    try { nm.notify(ID_CALL, n); } catch (Throwable t) { }
    JSObject o = new JSObject();
    o.put("name", name); o.put("from", from);
    LnPushPlugin.emit("call", o);
  }

  static void clearCall(Context c) {
    callTs = 0;
    try { nm(c).cancel(ID_CALL); } catch (Throwable t) { }
    LnPushPlugin.emit("callEnded", new JSObject());
  }

  static final int GREEN = 0xFF22D36A;
  static final java.util.HashMap<String, java.util.ArrayList<Object[]>> THREAD = new java.util.HashMap<String, java.util.ArrayList<Object[]>>();
  static final java.util.HashMap<String, String> NAMES = new java.util.HashMap<String, String>();

  // Ikon status bar buatan sendiri (res/drawable); kalau belum ada, jatuh ke ikon bawaan sistem
  static int ic(Context c, String n) {
    int id = 0;
    try { id = c.getResources().getIdentifier(n, "drawable", c.getPackageName()); } catch (Throwable t) { }
    return id != 0 ? id : android.R.drawable.stat_notify_chat;
  }

  // Foto bulat berisi inisial nama (gradasi warna), dipakai sebagai ikon besar notifikasi
  static Bitmap avatar(String name) {
    int s = 192;
    Bitmap bm = Bitmap.createBitmap(s, s, Bitmap.Config.ARGB_8888);
    Canvas cv = new Canvas(bm);
    Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    int[] c1 = { 0xFF22D36A, 0xFFEC4899, 0xFF8B5CF6, 0xFF0EA5E9, 0xFFF59E0B };
    int[] c2 = { 0xFF0E9F6E, 0xFFBE185D, 0xFF6D28D9, 0xFF0369A1, 0xFFEA580C };
    String n = (name == null || name.trim().length() == 0) ? "?" : name.trim();
    int k = Math.abs(n.toLowerCase().hashCode() % c1.length);
    p.setShader(new LinearGradient(0, 0, s, s, c1[k], c2[k], Shader.TileMode.CLAMP));
    cv.drawCircle(s / 2f, s / 2f, s / 2f, p);
    p.setShader(null);
    p.setColor(0xFFFFFFFF);
    p.setTextSize(s * 0.46f);
    p.setTextAlign(Paint.Align.CENTER);
    p.setTypeface(Typeface.DEFAULT_BOLD);
    Paint.FontMetrics fm = p.getFontMetrics();
    String ch = n.substring(0, n.offsetByCodePoints(0, 1)).toUpperCase();
    cv.drawText(ch, s / 2f, s / 2f - (fm.ascent + fm.descent) / 2f, p);
    return bm;
  }

  // Foto profil pengirim: URL avatar dititipkan app lewat setSbAvatars (per cid). Gagal / belum ada -> inisial.
  static final java.util.HashMap<String, Bitmap> AVB = new java.util.HashMap<String, Bitmap>();
  static final java.util.HashMap<String, String> AVU = new java.util.HashMap<String, String>();

  static Bitmap sbAv(String cid, String name) {
    Bitmap b = null;
    synchronized (AVB) {
      String u = cid == null ? null : AVU.get(cid);
      if (u != null) b = AVB.get(u);
    }
    return b != null ? b : avatar(name);
  }

  static void sbAvLoad(Context c, String cid) {
    try {
      if (cid == null || cid.length() == 0) return;
      String u = c.getSharedPreferences("ln_sbav", Context.MODE_PRIVATE).getString(cid, "");
      if (u == null || u.length() == 0) return;
      synchronized (AVB) {
        AVU.put(cid, u);
        if (AVB.containsKey(u)) return;
      }
      Bitmap src = null;
      java.net.HttpURLConnection h = (java.net.HttpURLConnection) new java.net.URL(u).openConnection();
      try {
        h.setConnectTimeout(4000); h.setReadTimeout(6000);
        if (h.getResponseCode() == 200) src = android.graphics.BitmapFactory.decodeStream(h.getInputStream());
      } finally { h.disconnect(); }
      if (src == null) return;
      int s = 192, w = src.getWidth(), hh = src.getHeight(), m = Math.min(w, hh);
      Bitmap out = Bitmap.createBitmap(s, s, Bitmap.Config.ARGB_8888);
      Canvas cv = new Canvas(out);
      Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
      cv.drawCircle(s / 2f, s / 2f, s / 2f, p);
      p.setXfermode(new android.graphics.PorterDuffXfermode(android.graphics.PorterDuff.Mode.SRC_IN));
      cv.drawBitmap(src, new android.graphics.Rect((w - m) / 2, (hh - m) / 2, (w - m) / 2 + m, (hh - m) / 2 + m), new android.graphics.Rect(0, 0, s, s), p);
      synchronized (AVB) { AVB.put(u, out); }
    } catch (Throwable t) { }
  }

  // Percakapan ala aplikasi chat modern: beberapa pesan terakhir bertumpuk dalam satu notifikasi
  static synchronized NotificationCompat.MessagingStyle convo(String key, String name, String text, boolean mine) {
    long now = System.currentTimeMillis();
    java.util.ArrayList<Object[]> l = THREAD.get(key);
    if (l == null || l.isEmpty() || now - ((Long) l.get(l.size() - 1)[1]).longValue() > 10 * 60 * 1000L) {
      l = new java.util.ArrayList<Object[]>();
      THREAD.put(key, l);
    }
    if (name != null && name.length() > 0) NAMES.put(key, name);
    l.add(new Object[] { text, Long.valueOf(now), Boolean.valueOf(mine) });
    while (l.size() > 3) l.remove(0);   // maksimal 3 pesan terakhir bertumpuk
    String nm = NAMES.get(key);
    if (nm == null) nm = "Pasanganmu";
    Person me = new Person.Builder().setName("Kamu").build();
    Person other = new Person.Builder().setName(nm).setKey("ln-" + key).setIcon(IconCompat.createWithBitmap(sbAv(key.startsWith("sb-") ? key.substring(3) : null, nm))).build();
    NotificationCompat.MessagingStyle ms = new NotificationCompat.MessagingStyle(me);
    for (Object[] e : l) {
      ms.addMessage((String) e[0], ((Long) e[1]).longValue(), ((Boolean) e[2]).booleanValue() ? me : other);
    }
    return ms;
  }

  static void showAnswered(Context c, String name) {
    NotificationManager nm = nm(c);
    if (Build.VERSION.SDK_INT >= 26) {
      nm.createNotificationChannel(new NotificationChannel(CH_CHAT, "Pesan LNMusic", NotificationManager.IMPORTANCE_HIGH));
    }
    Notification n = new NotificationCompat.Builder(c, CH_CHAT)
      .setSmallIcon(ic(c, "ln_stat_call"))
      .setColor(GREEN).setColorized(false)
      .setLargeIcon(avatar(name))
      .setContentTitle("Panggilan terjawab")
      .setContentText(name + " menjawab panggilanmu")
      .setCategory(NotificationCompat.CATEGORY_STATUS)
      .setPriority(NotificationCompat.PRIORITY_HIGH)
      .setAutoCancel(true)
      .setTimeoutAfter(10000)
      .setContentIntent(open(c, 16, null))
      .build();
    try { nm.notify("answered", ID_CHAT + 1, n); } catch (Throwable t) { }
  }

  static void showChat(Context c, String name, String from, String body, boolean fgNow) {
    NotificationManager nm = nm(c);
    if (Build.VERSION.SDK_INT >= 26) {
      nm.createNotificationChannel(new NotificationChannel(CH_CHAT, "Pesan LNMusic", NotificationManager.IMPORTANCE_HIGH));
    }
    NotificationCompat.Builder nb = new NotificationCompat.Builder(c, CH_CHAT)
      .setSmallIcon(ic(c, "ln_stat_chat"))
      .setColor(GREEN).setColorized(false)
      .setLargeIcon(avatar(name))
      .setContentTitle(name)
      .setContentText(body)
      .setStyle(convo(from, name, body, false))
      .setCategory(NotificationCompat.CATEGORY_MESSAGE)
      .setPriority(NotificationCompat.PRIORITY_HIGH)
      .setDefaults(NotificationCompat.DEFAULT_ALL)
      .setAutoCancel(true)
      .setContentIntent(open(c, 14, null))
      .addAction(replyAction(c, from));
    if (fgNow) nb.setTimeoutAfter(10000);   // app terbuka: banner hilang sendiri setelah 10 detik, tidak menumpuk
    Notification n = nb.build();
    try { nm.notify("chat-" + from, ID_CHAT, n); } catch (Throwable t) { }
  }

  // ---- Telepon suara chat Supabase: dering layar penuh + Jawab / Tolak ----
  static PendingIntent sbCallOpen(Context c, int code, String cid, String id, String name, long ts, boolean ans) {
    Intent i = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
    i.putExtra("ln_sbcall_cid", cid);
    i.putExtra("ln_sbcall_id", id);
    i.putExtra("ln_sbcall_name", name);
    i.putExtra("ln_sbcall_ts", ts);
    i.putExtra("ln_sbcall_ans", ans);
    return PendingIntent.getActivity(c, code, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
  }

  static void showSbCall(Context c, String name, String cid, String id, long ts) {
    NotificationManager nm = nm(c);
    Uri ring = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE);
    long[] vib = new long[] { 0, 800, 600, 800, 600, 800, 600, 800 };
    if (Build.VERSION.SDK_INT >= 26) {
      NotificationChannel ch = new NotificationChannel(CH_CALL, "Panggilan LNMusic", NotificationManager.IMPORTANCE_HIGH);
      AudioAttributes aa = new AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
      ch.setSound(ring, aa);
      ch.enableVibration(true); ch.setVibrationPattern(vib);
      ch.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
      nm.createNotificationChannel(ch);
    }
    PendingIntent full = sbCallOpen(c, 31, cid, id, name, ts, false);
    PendingIntent answer = sbCallOpen(c, 32, cid, id, name, ts, true);
    Intent dec = new Intent(c, LnSbReplyReceiver.class).setAction("com.lnmusic.app.SB_CALL_DECLINE").putExtra("cid", cid).putExtra("id", id);
    PendingIntent decline = PendingIntent.getBroadcast(c, 33, dec, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    NotificationCompat.Builder b = new NotificationCompat.Builder(c, CH_CALL)
      .setSmallIcon(ic(c, "ln_stat_call"))
      .setColor(GREEN).setColorized(false)
      .setLargeIcon(avatar(name))
      .setContentTitle(name)
      .setContentText(id != null && id.startsWith("vc") ? "Panggilan video masuk" : "Panggilan suara masuk")
      .setCategory(NotificationCompat.CATEGORY_CALL)
      .setPriority(NotificationCompat.PRIORITY_MAX)
      .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
      .setOngoing(true).setAutoCancel(false)
      .setTimeoutAfter(RING_MS)
      .setSound(ring).setVibrate(vib)
      .setFullScreenIntent(full, true)
      .setContentIntent(full);
    b.addAction(ic(c, "ln_ic_decline"), "Tolak", decline).addAction(ic(c, "ln_stat_call"), "Jawab", answer);
    Notification n = b.build();
    n.flags |= Notification.FLAG_INSISTENT;
    try { nm.notify(ID_CALL, n); } catch (Throwable t) { }
  }

  static void clearSbCall(Context c) {
    try { nm(c).cancel(ID_CALL); } catch (Throwable t) { }
  }

  static void showSbMissed(Context c, String name, String cid) {
    sbAvLoad(c, cid);
    NotificationManager nm = nm(c);
    sbChannel(nm);
    NotificationCompat.Builder nb = new NotificationCompat.Builder(c, CH_CHAT)
      .setSmallIcon(ic(c, "ln_stat_call")).setColor(GREEN).setColorized(false)
      .setLargeIcon(sbAv(cid, name))
      .setContentTitle(name)
      .setContentText("Panggilan tak terjawab")
      .setCategory(NotificationCompat.CATEGORY_MESSAGE)
      .setPriority(NotificationCompat.PRIORITY_HIGH)
      .setDefaults(NotificationCompat.DEFAULT_ALL)
      .setAutoCancel(true)
      .setContentIntent(sbOpen(c, cid));
    try { nm.notify("sbmiss-" + cid, ID_CHAT + 3, nb.build()); } catch (Throwable t) { }
  }

  // ---- Chat Supabase: notifikasi ala aplikasi chat modern (percakapan bertumpuk + Balas + Tandai dibaca) ----
  static String sbKey(String cid) { return "sb-" + cid; }

  static void sbChannel(NotificationManager nm) {
    if (Build.VERSION.SDK_INT >= 26) {
      nm.createNotificationChannel(new NotificationChannel(CH_CHAT, "Pesan LNMusic", NotificationManager.IMPORTANCE_HIGH));
    }
  }

  static PendingIntent sbOpen(Context c, String cid) {
    Intent i = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
    i.putExtra("ln_chat_cid", cid);
    return PendingIntent.getActivity(c, 100 + (cid.hashCode() & 0xffff), i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
  }

  static NotificationCompat.Action sbReplyAction(Context c, String cid) {
    RemoteInput ri = new RemoteInput.Builder(LnSbReplyReceiver.KEY).setLabel("Balas pesan…").build();
    Intent in = new Intent(c, LnSbReplyReceiver.class).setAction("com.lnmusic.app.SB_REPLY").putExtra("cid", cid);
    int fl = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
    PendingIntent pi = PendingIntent.getBroadcast(c, 20000 + (cid.hashCode() & 0xffff), in, fl);
    return new NotificationCompat.Action.Builder(ic(c, "ln_ic_reply"), "Balas", pi)
      .addRemoteInput(ri)
      .setSemanticAction(NotificationCompat.Action.SEMANTIC_ACTION_REPLY)
      .setShowsUserInterface(false)
      .build();
  }

  static NotificationCompat.Action sbReadAction(Context c, String cid) {
    Intent in = new Intent(c, LnSbReplyReceiver.class).setAction("com.lnmusic.app.SB_READ").putExtra("cid", cid);
    PendingIntent pi = PendingIntent.getBroadcast(c, 40000 + (cid.hashCode() & 0xffff), in, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    return new NotificationCompat.Action.Builder(ic(c, "ln_stat_chat"), "Tandai dibaca", pi)
      .setSemanticAction(NotificationCompat.Action.SEMANTIC_ACTION_MARK_AS_READ)
      .setShowsUserInterface(false)
      .build();
  }

  // Jenis pesan -> nama ikon status bar (vektor modern, monokrom). Tak dikenal -> ikon chat biasa.
  static String mediaIcon(String mt) {
    if ("photo".equals(mt)) return "ln_stat_photo";
    if ("sticker".equals(mt)) return "ln_stat_sticker";
    if ("video".equals(mt) || "vnote".equals(mt)) return "ln_stat_video";
    if ("voice".equals(mt)) return "ln_stat_mic";
    if ("audio".equals(mt)) return "ln_stat_audio";
    if ("file".equals(mt)) return "ln_stat_file";
    return "ln_stat_chat";
  }

  // Cadangan kalau server belum mengirim jenis pesan: kenali dari teksnya.
  // Catatan: gambar biasa & stiker sama-sama '📷 Foto' dari trigger lama, jadi stiker hanya pasti dikenali kalau server mengirim mt=sticker.
  static String mediaOf(String body, String mt) {
    if (mt != null && mt.length() > 0) return mt;
    String t = body == null ? "" : body.toLowerCase();
    if (t.contains("stiker")) return "sticker";
    if (t.contains("foto")) return "photo";
    if (t.contains("catatan video")) return "vnote";
    if (t.contains("video")) return "video";
    if (t.contains("pesan suara")) return "voice";
    if (t.contains("audio")) return "audio";
    return "text";
  }

  static NotificationCompat.Builder sbBuilder(Context c, String name, String cid, NotificationCompat.Style style, String mt) {
    return new NotificationCompat.Builder(c, CH_CHAT)
      .setSmallIcon(ic(c, mediaIcon(mt)))
      .setColor(GREEN).setColorized(false)
      .setLargeIcon(sbAv(cid, name))
      .setStyle(style)
      .setCategory(NotificationCompat.CATEGORY_MESSAGE)
      .setPriority(NotificationCompat.PRIORITY_HIGH)
      .setAutoCancel(true)
      .setContentIntent(sbOpen(c, cid))
      .addAction(sbReplyAction(c, cid))
      .addAction(sbReadAction(c, cid));
  }

  static NotificationCompat.Builder sbBuilder(Context c, String name, String cid, NotificationCompat.MessagingStyle style) {
    return sbBuilder(c, name, cid, style, "text");
  }

  // Unduh gambar pratinjau (foto / stiker) dari tautan sementara yang dikirim server. Gagal -> null (notifikasi teks biasa).
  static Bitmap fetchPreview(String u) {
    if (u == null || !u.startsWith("https://")) return null;
    java.net.HttpURLConnection h = null;
    try {
      h = (java.net.HttpURLConnection) new java.net.URL(u).openConnection();
      h.setConnectTimeout(4000); h.setReadTimeout(6000);
      if (h.getResponseCode() != 200) return null;
      java.io.InputStream in = h.getInputStream();
      java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
      byte[] buf = new byte[16384]; int n, tot = 0;
      while ((n = in.read(buf)) > 0) { tot += n; if (tot > 6 * 1024 * 1024) return null; bo.write(buf, 0, n); }
      byte[] raw = bo.toByteArray();
      android.graphics.BitmapFactory.Options o = new android.graphics.BitmapFactory.Options();
      o.inJustDecodeBounds = true;
      android.graphics.BitmapFactory.decodeByteArray(raw, 0, raw.length, o);
      int big = Math.max(o.outWidth, o.outHeight), sample = 1;
      while (big / sample > 1400) sample *= 2;      // jaga memori notifikasi
      o = new android.graphics.BitmapFactory.Options();
      o.inSampleSize = sample;
      return android.graphics.BitmapFactory.decodeByteArray(raw, 0, raw.length, o);
    } catch (Throwable t) { return null; }
    finally { try { if (h != null) h.disconnect(); } catch (Throwable t2) { } }
  }

  static void showSbChat(Context c, String name, String body, String cid, String mt, String img) {
    sbAvLoad(c, cid);
    NotificationManager nm = nm(c);
    sbChannel(nm);
    String kind = mediaOf(body, mt);
    NotificationCompat.MessagingStyle thread = convo(sbKey(cid), name, body, false);   // tetap dicatat di riwayat percakapan
    NotificationCompat.Style style = thread;
    if (img != null && img.length() > 0 && ("photo".equals(kind) || "sticker".equals(kind))) {
      Bitmap pic = fetchPreview(img);
      if (pic != null) {
        style = new NotificationCompat.BigPictureStyle()
          .bigPicture(pic)
          .bigLargeIcon((Bitmap) null)
          .setBigContentTitle(name)
          .setSummaryText(body);
      }
    }
    NotificationCompat.Builder nb = sbBuilder(c, name, cid, style, kind)
      .setContentTitle(name).setContentText(body)
      .setDefaults(NotificationCompat.DEFAULT_ALL);
    try { nm.notify("sbchat-" + cid, ID_CHAT, nb.build()); } catch (Throwable t) { }
  }

  // Setelah membalas dari notifikasi: balasanmu ikut tampil di percakapan (spinner di tombol Balas berhenti)
  static void sbReplyDone(Context c, String cid, String text, boolean ok) {
    sbAvLoad(c, cid);
    NotificationManager nm = nm(c);
    sbChannel(nm);
    String name = NAMES.get(sbKey(cid));
    NotificationCompat.Builder nb;
    if (ok) {
      nb = sbBuilder(c, name, cid, convo(sbKey(cid), null, text == null ? "" : text, true))
        .setOnlyAlertOnce(true).setTimeoutAfter(2500);   // balasan terkirim: hilang sendiri
    } else {
      nb = new NotificationCompat.Builder(c, CH_CHAT)
        .setSmallIcon(ic(c, "ln_stat_chat")).setColor(GREEN).setColorized(false)
        .setLargeIcon(sbAv(cid, name))
        .setContentTitle("Gagal terkirim")
        .setContentText("Ketuk untuk membuka chat dan coba lagi")
        .setOnlyAlertOnce(true).setAutoCancel(true).setTimeoutAfter(30000)
        .setContentIntent(sbOpen(c, cid));
    }
    try { nm.notify("sbchat-" + cid, ID_CHAT, nb.build()); } catch (Throwable t) { }
    if (ok) dropThread(sbKey(cid));   // pesan berikutnya mulai dari nol, pesan lama tidak muncul lagi
  }

  static synchronized void dropThread(String key) { THREAD.remove(key); }

  // Semua notifikasi chat dibersihkan saat app dibuka ke depan, supaya tidak menumpuk setelah dibaca.
  static synchronized void sbClearAll(Context c) {
    try {
      THREAD.clear();
      NotificationManager nm = nm(c);
      if (Build.VERSION.SDK_INT >= 23) {
        for (android.service.notification.StatusBarNotification sn : nm.getActiveNotifications()) {
          String tg = sn.getTag();
          if (tg != null && (tg.startsWith("sbchat-") || tg.startsWith("chat-") || tg.startsWith("sbmiss-"))) nm.cancel(tg, sn.getId());
        }
      }
    } catch (Throwable t) { }
  }

  static synchronized void sbClear(Context c, String cid) {
    THREAD.remove(sbKey(cid));
    try { nm(c).cancel("sbchat-" + cid, ID_CHAT); } catch (Throwable t) { }
  }

  // Tombol "Balas" dengan kolom ketik langsung di notifikasi
  static NotificationCompat.Action replyAction(Context c, String from) {
    RemoteInput ri = new RemoteInput.Builder(LnReplyReceiver.KEY).setLabel("Balas pesan…").build();
    Intent in = new Intent(c, LnReplyReceiver.class).setAction("com.lnmusic.app.CHAT_REPLY").putExtra("who", from);
    int fl = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
    PendingIntent pi = PendingIntent.getBroadcast(c, 15, in, fl);
    return new NotificationCompat.Action.Builder(ic(c, "ln_ic_reply"), "Balas", pi)
      .addRemoteInput(ri)
      .setSemanticAction(NotificationCompat.Action.SEMANTIC_ACTION_REPLY)
      .setShowsUserInterface(false)
      .build();
  }

  // Hasil balasan: berhasil = balasanmu ikut tampil di percakapan; gagal = pemberitahuan singkat
  // (notifikasi harus diganti agar indikator loading di tombol balas hilang)
  static void replyDone(Context c, String who, String text, boolean ok) {
    NotificationManager nm = nm(c);
    if (Build.VERSION.SDK_INT >= 26) {
      nm.createNotificationChannel(new NotificationChannel(CH_CHAT, "Pesan LNMusic", NotificationManager.IMPORTANCE_HIGH));
    }
    NotificationCompat.Builder nb = new NotificationCompat.Builder(c, CH_CHAT)
      .setSmallIcon(ic(c, "ln_stat_chat"))
      .setColor(GREEN).setColorized(false)
      .setLargeIcon(avatar(NAMES.get(who)))
      .setOnlyAlertOnce(true)
      .setAutoCancel(true)
      .setContentIntent(open(c, 14, null));
    if (ok) {
      nb.setStyle(convo(who, null, text == null ? "" : text, true)).setCategory(NotificationCompat.CATEGORY_MESSAGE).setTimeoutAfter(2500);
    } else {
      nb.setContentTitle("Gagal terkirim").setContentText("Buka LNMusic untuk membalas").setTimeoutAfter(20000);
    }
    try { nm.notify("chat-" + who, ID_CHAT, nb.build()); } catch (Throwable t) { }
    if (ok) dropThread(who);
  }
}
'''

RECEIVER = r'''package com.lnmusic.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Tombol "Tolak" di notifikasi panggilan. */
public class LnCallReceiver extends BroadcastReceiver {
  @Override
  public void onReceive(Context context, Intent intent) {
    LnFcmService.clearCall(context);
  }
}
'''

REPLY_RECEIVER = r'''package com.lnmusic.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import androidx.core.app.RemoteInput;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import org.json.JSONObject;

/** Balas chat langsung dari notifikasi: kirim ke server (/api/push, action "reply"). */
public class LnReplyReceiver extends BroadcastReceiver {
  static final String KEY = "ln_reply";
  static final String BASE = "https://lnmusic.web.id";

  @Override
  public void onReceive(final Context context, Intent intent) {
    Bundle r = RemoteInput.getResultsFromIntent(intent);
    String w = intent.getStringExtra("who");
    final String who = w == null ? "" : w;
    CharSequence cs = r == null ? null : r.getCharSequence(KEY);
    final String text = cs == null ? "" : cs.toString().trim();
    if (text.length() == 0) { LnFcmService.replyDone(context, who, null, false); return; }
    final PendingResult pr = goAsync();
    new Thread(new Runnable() {
      @Override public void run() {
        boolean ok = false;
        try {
          SharedPreferences sp = context.getSharedPreferences("ln_push", Context.MODE_PRIVATE);
          String tok = sp.getString("tok", "");
          if (tok != null && tok.length() > 0) {
            JSONObject o = new JSONObject();
            o.put("token", tok); o.put("action", "reply"); o.put("text", text);
            HttpURLConnection h = (HttpURLConnection) new URL(BASE + "/api/push").openConnection();
            h.setRequestMethod("POST");
            h.setConnectTimeout(10000); h.setReadTimeout(15000);
            h.setRequestProperty("Content-Type", "application/json");
            h.setDoOutput(true);
            OutputStream os = h.getOutputStream();
            os.write(o.toString().getBytes("UTF-8"));
            os.close();
            ok = h.getResponseCode() == 200;
            h.disconnect();
          }
        } catch (Throwable t) { ok = false; }
        LnFcmService.replyDone(context, who, text, ok);
        pr.finish();
      }
    }).start();
  }
}
'''

SB_API = r'''package com.lnmusic.app;

import android.content.Context;
import android.content.SharedPreferences;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import org.json.JSONObject;

/** Memanggil Edge Function chat-reply di Supabase: reply / ack / read. Dipakai saat app tertutup. */
public class LnSbApi {
  static boolean call(Context c, String action, String cid, String text) {
    try {
      SharedPreferences sp = c.getSharedPreferences("ln_sb", Context.MODE_PRIVATE);
      String url = sp.getString("url", ""), key = sp.getString("key", ""), tok = sp.getString("tok", ""), rk = sp.getString("rk", "");
      if (url == null || url.length() == 0 || key == null || key.length() == 0) return false;
      if (tok == null || tok.length() == 0 || rk == null || rk.length() == 0) return false;
      JSONObject o = new JSONObject();
      o.put("action", action); o.put("token", tok); o.put("key", rk); o.put("cid", cid);
      if (text != null) o.put("text", text);
      HttpURLConnection h = (HttpURLConnection) new URL(url + "/functions/v1/chat-reply").openConnection();
      h.setRequestMethod("POST");
      h.setConnectTimeout(10000); h.setReadTimeout(15000);
      h.setRequestProperty("Content-Type", "application/json");
      h.setRequestProperty("apikey", key);
      h.setRequestProperty("Authorization", "Bearer " + key);
      h.setDoOutput(true);
      OutputStream os = h.getOutputStream();
      os.write(o.toString().getBytes("UTF-8"));
      os.close();
      int code = h.getResponseCode();
      h.disconnect();
      return code == 200;
    } catch (Throwable t) { return false; }
  }
}
'''

SB_REPLY_RECEIVER = r'''package com.lnmusic.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;
import androidx.core.app.RemoteInput;

/** Tombol di notifikasi chat Supabase: Balas (ketik langsung) dan Tandai dibaca. */
public class LnSbReplyReceiver extends BroadcastReceiver {
  static final String KEY = "ln_sb_reply";

  @Override
  public void onReceive(final Context context, Intent intent) {
    String ci = intent.getStringExtra("cid");
    final String cid = ci == null ? "" : ci;
    String act = intent.getAction();
    final PendingResult pr = goAsync();
    if ("com.lnmusic.app.SB_CALL_DECLINE".equals(act)) {
      String ci2 = intent.getStringExtra("id");
      final String callId = ci2 == null ? "" : ci2;
      LnFcmService.clearSbCall(context);
      new Thread(new Runnable() {
        @Override public void run() {
          try { LnSbApi.call(context, "cdecline", cid, callId); } catch (Throwable t) { }
          pr.finish();
        }
      }).start();
      return;
    }
    if ("com.lnmusic.app.SB_READ".equals(act)) {
      LnFcmService.sbClear(context, cid);
      new Thread(new Runnable() {
        @Override public void run() {
          try { LnSbApi.call(context, "read", cid, ""); } catch (Throwable t) { }
          pr.finish();
        }
      }).start();
      return;
    }
    Bundle r = RemoteInput.getResultsFromIntent(intent);
    CharSequence cs = r == null ? null : r.getCharSequence(KEY);
    final String text = cs == null ? "" : cs.toString().trim();
    if (text.length() == 0) { LnFcmService.sbReplyDone(context, cid, null, false); pr.finish(); return; }
    new Thread(new Runnable() {
      @Override public void run() {
        boolean ok = false;
        try { ok = LnSbApi.call(context, "reply", cid, text); } catch (Throwable t) { ok = false; }
        LnFcmService.sbReplyDone(context, cid, text, ok);
        pr.finish();
      }
    }).start();
  }
}
'''

PLUGIN = r'''package com.lnmusic.app;

import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PermissionState;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import com.google.android.gms.tasks.OnCompleteListener;
import com.google.android.gms.tasks.Task;
import com.google.firebase.messaging.FirebaseMessaging;

@CapacitorPlugin(name = "LnPush", permissions = {
  @Permission(strings = { "android.permission.READ_MEDIA_IMAGES", "android.permission.READ_MEDIA_VIDEO" }, alias = "media")
})
public class LnPushPlugin extends Plugin {
  static volatile boolean fg = false;
  static LnPushPlugin inst;
  static volatile String pendingChat = "";
  static volatile JSObject pendingSbCall = null;

  static void emit(String ev, JSObject data) {
    try { if (inst != null) inst.notifyListeners(ev, data); } catch (Throwable t) { }
  }

  @Override
  public void load() {
    inst = this;
    try { if (getActivity() != null) consume(getActivity().getIntent()); } catch (Throwable t) { }
  }

  @Override
  protected void handleOnNewIntent(Intent intent) {
    super.handleOnNewIntent(intent);
    consume(intent);
  }

  // Tombol "Jawab" di notifikasi membuka app dengan extra ln_answer: hentikan dering.
  private void consume(Intent i) {
    if (i == null) return;
    String ccid = i.getStringExtra("ln_chat_cid");
    if (ccid != null && ccid.length() > 0) {
      i.removeExtra("ln_chat_cid");
      pendingChat = ccid;
      JSObject co = new JSObject(); co.put("cid", ccid);
      emit("chatOpen", co);
    }
    String sbId = i.getStringExtra("ln_sbcall_id");
    if (sbId != null && sbId.length() > 0) {
      JSObject so = new JSObject();
      so.put("id", sbId);
      so.put("cid", i.getStringExtra("ln_sbcall_cid"));
      so.put("name", i.getStringExtra("ln_sbcall_name"));
      so.put("ts", i.getLongExtra("ln_sbcall_ts", 0L));
      so.put("answer", i.getBooleanExtra("ln_sbcall_ans", false));
      i.removeExtra("ln_sbcall_id"); i.removeExtra("ln_sbcall_cid"); i.removeExtra("ln_sbcall_name");
      i.removeExtra("ln_sbcall_ts"); i.removeExtra("ln_sbcall_ans");
      pendingSbCall = so;
      LnFcmService.clearSbCall(getContext());
      emit("sbCall", so);
    }
    if (i.getBooleanExtra("ln_answer", false)) {
      i.removeExtra("ln_answer");
      LnFcmService.answered = true;
      LnFcmService.answeredAt = System.currentTimeMillis();
      LnFcmService.answeredFrom = LnFcmService.callFrom;
      LnFcmService.clearCall(getContext());
      emit("callAnswered", new JSObject());
    }
  }

  // cid percakapan dari notifikasi yang diketuk (dibaca JS saat app baru terbuka / kembali ke depan)
  @PluginMethod
  public void getChatOpen(PluginCall call) {
    JSObject o = new JSObject();
    o.put("cid", pendingChat);
    pendingChat = "";
    call.resolve(o);
  }

  @PluginMethod
  public void getToken(final PluginCall call) {
    try {
      FirebaseMessaging.getInstance().getToken().addOnCompleteListener(new OnCompleteListener<String>() {
        @Override public void onComplete(Task<String> t) {
          if (t.isSuccessful() && t.getResult() != null) {
            JSObject o = new JSObject();
            o.put("token", t.getResult());
            call.resolve(o);
          } else call.reject("token gagal");
        }
      });
    } catch (Throwable e) { call.reject("firebase belum aktif: " + e.getMessage()); }
  }

  // Panggilan suara yang menunggu dibaca JS (app baru dibuka lewat notifikasi dering)
  @PluginMethod
  public void getSbCall(PluginCall call) {
    JSObject o = new JSObject();
    JSObject p = pendingSbCall;
    pendingSbCall = null;
    if (p != null) o.put("call", p);
    call.resolve(o);
  }

  // JS menitipkan konfigurasi Supabase + token FCM; native membuat kunci balas acak per perangkat (dikembalikan ke JS)
  @PluginMethod
  public void setSb(PluginCall call) {
    android.content.SharedPreferences sp = getContext().getSharedPreferences("ln_sb", Context.MODE_PRIVATE);
    String rk = sp.getString("rk", "");
    if (rk == null || rk.length() < 32) {
      byte[] b = new byte[24];
      new java.security.SecureRandom().nextBytes(b);
      rk = android.util.Base64.encodeToString(b, android.util.Base64.URL_SAFE | android.util.Base64.NO_WRAP | android.util.Base64.NO_PADDING);
    }
    String u = call.getString("url", ""), k = call.getString("key", ""), t = call.getString("token", "");
    sp.edit().putString("url", u == null ? "" : u).putString("key", k == null ? "" : k).putString("tok", t == null ? "" : t).putString("rk", rk).apply();
    JSObject o = new JSObject();
    o.put("rk", rk);
    call.resolve(o);
  }

  // Android 13+: izin Foto & video, supaya file dari Galeri (content://) bisa dibaca saat mengirim foto/video
  @PluginMethod
  public void requestMedia(PluginCall call) {
    if (Build.VERSION.SDK_INT < 33 || getPermissionState("media") == PermissionState.GRANTED) {
      JSObject r = new JSObject(); r.put("granted", true); call.resolve(r); return;
    }
    requestPermissionForAlias("media", call, "afterMedia");
  }

  @PermissionCallback
  private void afterMedia(PluginCall call) {
    JSObject r = new JSObject();
    r.put("granted", getPermissionState("media") == PermissionState.GRANTED);
    call.resolve(r);
  }

  // JS menitipkan URL foto profil lawan bicara per percakapan ({cid: url}) untuk ikon notifikasi chat
  @PluginMethod
  public void setSbAvatars(PluginCall call) {
    try {
      org.json.JSONObject o = new org.json.JSONObject(call.getString("map", "{}"));
      android.content.SharedPreferences.Editor e = getContext().getSharedPreferences("ln_sbav", Context.MODE_PRIVATE).edit().clear();
      java.util.Iterator<String> it = o.keys();
      while (it.hasNext()) {
        String k = it.next(), v = o.optString(k, "");
        if (v.startsWith("http")) e.putString(k, v);
      }
      e.apply();
    } catch (Throwable t) { }
    call.resolve();
  }

  // JS menitipkan token database ke native supaya balasan dari notifikasi bisa dikirim saat app tertutup
  @PluginMethod
  public void setAuth(PluginCall call) {
    String t = call.getString("token", "");
    getContext().getSharedPreferences("ln_push", Context.MODE_PRIVATE).edit().putString("tok", t == null ? "" : t).apply();
    call.resolve();
  }

  @PluginMethod
  public void getPending(PluginCall call) {
    JSObject o = new JSObject();
    boolean active = LnFcmService.callTs > 0 && System.currentTimeMillis() - LnFcmService.callTs < LnFcmService.RING_MS;
    o.put("active", active);
    o.put("name", LnFcmService.callName);
    o.put("from", LnFcmService.callFrom);
    call.resolve(o);
  }

  // JS menanyakan: apakah tombol "Jawab" di notifikasi baru saja ditekan? (sekali ambil)
  @PluginMethod
  public void takeAnswered(PluginCall call) {
    JSObject o = new JSObject();
    boolean a = LnFcmService.answered && System.currentTimeMillis() - LnFcmService.answeredAt < 60000;
    o.put("answered", a);
    o.put("from", LnFcmService.answeredFrom);
    LnFcmService.answered = false;
    call.resolve(o);
  }

  @PluginMethod
  public void stopRing(PluginCall call) {
    LnFcmService.clearCall(getContext());
    call.resolve();
  }

  @PluginMethod
  public void fullScreenOk(PluginCall call) {
    boolean ok = true;
    try {
      if (Build.VERSION.SDK_INT >= 34) {
        NotificationManager nm = (NotificationManager) getContext().getSystemService(Context.NOTIFICATION_SERVICE);
        ok = nm.canUseFullScreenIntent();
      }
    } catch (Throwable t) { }
    JSObject o = new JSObject();
    o.put("ok", ok);
    call.resolve(o);
  }

  @PluginMethod
  public void fullScreenSettings(PluginCall call) {
    try {
      Intent i;
      if (Build.VERSION.SDK_INT >= 34) {
        i = new Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.parse("package:" + getContext().getPackageName()));
      } else {
        i = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getContext().getPackageName());
      }
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
      getContext().startActivity(i);
      call.resolve();
    } catch (Throwable e) { call.reject("gagal membuka pengaturan"); }
  }
}
'''

APPLY_PUSH = r'''import pathlib
import re
import shutil

base = pathlib.Path("android/app/src/main")
dst = base / "java/com/lnmusic/app"
dst.mkdir(parents=True, exist_ok=True)
for name in ["LnFcmService.java", "LnPushPlugin.java", "LnCallReceiver.java", "LnReplyReceiver.java", "LnSbReplyReceiver.java", "LnSbApi.java", "MainActivity.java"]:
    shutil.copy("android-overlay/" + name, dst / name)

# ---- Ikon notifikasi (vektor, monokrom) ----
dr = base / "res/drawable"
dr.mkdir(parents=True, exist_ok=True)
for name in ["ln_stat_chat.xml", "ln_stat_call.xml", "ln_ic_reply.xml", "ln_ic_decline.xml",
             "ln_stat_photo.xml", "ln_stat_sticker.xml", "ln_stat_video.xml", "ln_stat_mic.xml", "ln_stat_audio.xml", "ln_stat_file.xml"]:
    shutil.copy("android-overlay/" + name, dr / name)

# ---- AndroidManifest ----
manifest = base / "AndroidManifest.xml"
text = manifest.read_text(encoding="utf-8")
for perm in ["USE_FULL_SCREEN_INTENT", "POST_NOTIFICATIONS", "VIBRATE", "WAKE_LOCK", "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS"]:
    full = "android.permission." + perm
    if full not in text:
        text = text.replace("<application", '<uses-permission android:name="' + full + '" />\n    <application', 1)
if ".LnFcmService" not in text:
    svc = ('        <service android:name=".LnFcmService" android:exported="false">\n'
           '            <intent-filter><action android:name="com.google.firebase.MESSAGING_EVENT" /></intent-filter>\n'
           '        </service>\n'
           '        <receiver android:name=".LnCallReceiver" android:exported="false" />\n')
    text = text.replace("</application>", svc + "    </application>", 1)
if ".LnSbReplyReceiver" not in text:
    text = text.replace("</application>", '        <receiver android:name=".LnSbReplyReceiver" android:exported="false" />\n    </application>', 1)
if ".LnReplyReceiver" not in text:
    text = text.replace("</application>", '        <receiver android:name=".LnReplyReceiver" android:exported="false" />\n    </application>', 1)
m = re.search(r"<activity\b[^>]*MainActivity[^>]*>", text)
if m:
    tag = m.group(0)
    add = ""
    if "android:showWhenLocked" not in tag:
        add += ' android:showWhenLocked="true"'
    if "android:turnScreenOn" not in tag:
        add += ' android:turnScreenOn="true"'
    if add:
        text = text.replace(tag, tag[:-1] + add + ">", 1)
manifest.write_text(text, encoding="utf-8")

# ---- Gradle: Firebase Messaging (+ plugin google-services kalau google-services.json ada) ----
root_gradle = pathlib.Path("android/build.gradle")
rg = root_gradle.read_text(encoding="utf-8")
if "com.google.gms:google-services" not in rg:
    rg = re.sub(r"(classpath\s+['\"]com\.android\.tools\.build:gradle[^'\"]*['\"])",
                r"\1\n        classpath 'com.google.gms:google-services:4.4.2'", rg, 1)
    root_gradle.write_text(rg, encoding="utf-8")

app_gradle = pathlib.Path("android/app/build.gradle")
ag = app_gradle.read_text(encoding="utf-8")
if "firebase-messaging" not in ag:
    ag = re.sub(r"dependencies\s*\{", "dependencies {\n    implementation 'com.google.firebase:firebase-messaging:24.0.1'", ag, 1)
gs = pathlib.Path("google-services.json")
if gs.exists() and gs.read_text(encoding="utf-8").strip():
    shutil.copy(gs, pathlib.Path("android/app/google-services.json"))
    if "com.google.gms.google-services" not in ag:
        ag += "\napply plugin: 'com.google.gms.google-services'\n"
    print("LNMusic push: google-services.json dipasang, FCM aktif.")
else:
    print("PERINGATAN: google-services.json tidak ada. APK tetap jadi, tapi notifikasi push TIDAK aktif.")
app_gradle.write_text(ag, encoding="utf-8")
print("LNMusic push (panggilan + chat) diterapkan.")
'''

LN_PUSH_JS = r'''/* LNMusic: panggilan & notifikasi chat Nuki <-> Nana lewat push (FCM).
   - Tombol "Panggil" muncul di room Nuki & Nana (web maupun APK). Menerima notif hanya di APK Android.
   - Di APK: daftarkan token FCM ke server setelah login, tampilkan layar panggilan masuk di dalam app. */
(function () {
  var NAMES = { nuki: 'Nuki', nana: 'Nana' }, PARTNER = { nuki: 'nana', nana: 'nuki' };

  function who() {   // akun Nuki/Nana yang sedang masuk (tombol tampil walau token database belum ada)
    try { if (session === 'nuki' || session === 'nana') return session; } catch (e) {}
    return '';
  }
  function tokOk() {   // token database ada, milik akun yang sedang masuk, dan belum kedaluwarsa
    try {
      var p = String(DBX.tok || '').split('.');
      return p.length === 3 && p[0] === session && +p[1] > Date.now() + 60000;
    } catch (e) { return false; }
  }
  function me() {    // sama, tapi hanya kalau token database valid (dibutuhkan untuk memanggil server)
    try { if (who() && tokOk()) return session; } catch (e) {}
    return '';
  }
  function apiUrl(p) { try { return typeof lnApiUrl === 'function' ? lnApiUrl(p) : p; } catch (e) { return p; } }
  function toast(m) { try { if (typeof showToast === 'function') showToast(m); } catch (e) {} }
  function post(body) {
    return fetch(apiUrl('/api/push'), {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.assign({ token: DBX.tok }, body))
    }).then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { j.status = r.status; return j; }); });
  }
  window.lnPushApi = post;

  /* ===== Sambung ulang sesi database (token habis / hilang) tanpa harus logout ===== */
  var dlg = null;
  function closeDlg() { if (dlg) { dlg.remove(); dlg = null; } }
  function askLogin() {
    var u = who(); if (!u || dlg) return;
    dlg = document.createElement('div'); dlg.id = 'ln-reauth';
    dlg.style.cssText = 'position:fixed;inset:0;z-index:2147483100;background:rgba(0,0,0,.72);display:flex;align-items:center;justify-content:center;padding:20px;font-family:system-ui,sans-serif';
    var f = document.createElement('form');
    f.style.cssText = 'width:100%;max-width:340px;background:#18181b;border:1px solid #27272a;border-radius:20px;padding:20px;color:#fff;display:flex;flex-direction:column;gap:12px';
    var t = document.createElement('div'); t.style.cssText = 'font-size:17px;font-weight:800'; t.textContent = 'Sambungkan ulang sesi';
    var d = document.createElement('div'); d.style.cssText = 'font-size:13px;color:#a1a1aa;line-height:1.5';
    d.textContent = 'Sesi database ' + NAMES[u] + ' sudah habis. Masukkan password sekali lagi supaya bisa memanggil dan kirim notifikasi chat.';
    var inp = document.createElement('input'); inp.type = 'password'; inp.autocomplete = 'current-password'; inp.placeholder = 'Password';
    inp.style.cssText = 'height:46px;border-radius:12px;border:1px solid #3f3f46;background:#09090b;color:#fff;padding:0 14px;font-size:15px;outline:none';
    var err = document.createElement('div'); err.style.cssText = 'font-size:12px;color:#f87171;min-height:16px';
    var row = document.createElement('div'); row.style.cssText = 'display:flex;gap:10px';
    var no = document.createElement('button'); no.type = 'button'; no.textContent = 'Nanti';
    no.style.cssText = 'flex:1;height:44px;border-radius:999px;border:0;background:#3f3f46;color:#fff;font-weight:700;font-size:14px';
    var ok = document.createElement('button'); ok.type = 'submit'; ok.textContent = 'Sambungkan';
    ok.style.cssText = 'flex:1;height:44px;border-radius:999px;border:0;background:#16a34a;color:#fff;font-weight:700;font-size:14px';
    no.onclick = closeDlg;
    f.onsubmit = function (e) {
      e.preventDefault();
      var pw = inp.value; if (!pw) return;
      ok.disabled = true; err.textContent = '';
      fetch(apiUrl('/api/store'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'auth', user: u, pass: pw })
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { j.status = r.status; return j; });
      }).then(function (j) {
        ok.disabled = false;
        if (j.token) {
          DBX.tok = j.token; DBX.warned = false;
          try { localStorage.setItem('ln_dbtoken', j.token); } catch (x) {}
          closeDlg(); toast('Sesi tersambung. Silakan panggil lagi 💚');
          try { if (typeof dbHydrate === 'function') dbHydrate(); } catch (x) {}
          return;
        }
        if (j.status === 401) err.textContent = 'Password salah';
        else if (j.status === 429) err.textContent = 'Terlalu banyak percobaan, tunggu sekitar 10 menit';
        else err.textContent = 'Server database bermasalah (' + j.status + '). Cek env di Vercel.';
      }).catch(function () { ok.disabled = false; err.textContent = 'Tidak bisa menghubungi server. Cek internet.'; });
    };
    row.appendChild(no); row.appendChild(ok);
    [t, d, inp, err, row].forEach(function (x) { f.appendChild(x); });
    dlg.appendChild(f); document.body.appendChild(dlg);
    setTimeout(function () { try { inp.focus(); } catch (x) {} }, 100);
  }

  /* ===== Tombol "Panggil" ===== */
  var calling = false, callTimer = 0, btn = null, answeredUntil = 0, pollTimer = 0;
  function label() {
    var u = who(); if (!btn || !u) return;
    var ans = Date.now() < answeredUntil;
    btn.textContent = ans ? '✅ Terjawab' : calling ? '📵 Memanggil… (batalkan)' : '📞 Panggil ' + NAMES[PARTNER[u]];
    btn.style.background = ans ? '#15803d' : calling ? '#52525b' : '#16a34a';
  }
  function endCalling() { calling = false; clearTimeout(callTimer); clearInterval(pollTimer); label(); }
  // Penelepon: tanya server tiap 2 detik apakah panggilan sudah dijawab
  function startPoll() {
    clearInterval(pollTimer);
    pollTimer = setInterval(function () {
      if (!calling) { clearInterval(pollTimer); return; }
      post({ action: 'status' }).then(function (j) { if (j && j.state === 'answered') callAnswered(); }).catch(function () {});
    }, 2000);
  }
  function callAnswered() {
    var u = who(); endCalling();
    answeredUntil = Date.now() + 6000; label(); setTimeout(label, 6100);
    toast('✅ ' + (u ? NAMES[PARTNER[u]] : 'Pasanganmu') + ' menjawab panggilan');
  }
  function onCallClick() {
    var u = who(); if (!u) return;
    if (!me()) return askLogin();
    if (calling) {
      post({ action: 'cancel' }).catch(function () {});
      endCalling(); toast('Panggilan dibatalkan');
      return;
    }
    btn.disabled = true;
    post({ action: 'call' }).then(function (j) {
      btn.disabled = false;
      if (j.status === 401) { DBX.tok = ''; try { localStorage.removeItem('ln_dbtoken'); } catch (x) {} return askLogin(); }
      if (j.status === 501) return toast('Server push belum diatur (FIREBASE_SERVICE_ACCOUNT)');
      if (j.status === 429) return toast(j.error || 'Terlalu sering memanggil');
      if (!j.ok) return toast(j.error || 'Gagal memanggil');
      if (!j.devices) return toast(NAMES[PARTNER[u]] + ' belum mengaktifkan notifikasi di aplikasi Android-nya');
      if (!j.sent) return toast('Panggilan gagal terkirim' + (j.why ? ': ' + j.why : ', coba lagi'));
      calling = true; label(); toast('Memanggil ' + NAMES[PARTNER[u]] + '…');
      callTimer = setTimeout(endCalling, 45000);
      startPoll();
    }).catch(function () { btn.disabled = false; toast('Tidak bisa menghubungi server'); });
  }
  function place() {
    var u = who();
    if (!u) { if (btn && btn.isConnected) btn.remove(); btn = null; calling = false; return; }
    if (btn && btn.isConnected) { label(); return; }
    var ref = document.querySelector('#room-active-area button[onclick^="copyInviteLink"]');
    var host = ref && ref.parentNode;
    if (!host) host = document.querySelector('#room-active-area > div:first-child');   // cadangan kalau tata letak header berubah
    if (!host) return;
    btn = document.createElement('button');
    btn.type = 'button'; btn.id = 'ln-call-btn';
    btn.style.cssText = 'height:44px;padding:0 16px;border-radius:999px;border:0;color:#fff;font-size:13px;font-weight:700;cursor:pointer;white-space:nowrap;box-shadow:0 4px 14px rgba(22,163,74,.25)';
    btn.onclick = onCallClick;
    if (ref) host.insertBefore(btn, ref.nextSibling); else host.appendChild(btn);   // tepat di sebelah "Undang Teman"
    label();
  }

  /* ===== Notifikasi chat: bungkus sendRoomChat ===== */
  function hookChat() {
    if (typeof window.sendRoomChat !== 'function' || window.sendRoomChat.__lnPush) return;
    var orig = window.sendRoomChat;
    var w = function (e, p) {
      var inp = document.getElementById((p || '') + 'room-chat-input');
      var txt = inp ? String(inp.value || '').trim() : '';
      var r = orig.apply(this, arguments);
      try { if (txt && inp && !inp.value && me()) post({ action: 'chat', text: txt }).catch(function () {}); } catch (x) {}
      return r;
    };
    w.__lnPush = true;
    window.sendRoomChat = w;
  }

  function init() {
    hookChat(); setTimeout(hookChat, 1500); setTimeout(hookChat, 4000);
    if (window.lnPoll) window.lnPoll(place, 2000); else setInterval(place, 2000);
    setTimeout(function () { if (who() && !me()) askLogin(); }, 2500);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();

  /* ===== Khusus APK: daftar token + layar panggilan masuk ===== */
  function startNative() {
    var C = window.Capacitor;
    var native = !!(C && ((C.isNativePlatform && C.isNativePlatform()) || (C.getPlatform && C.getPlatform() !== 'web')));
    if (!native) return;
    var LP = null, BP = null;
    try { LP = (C.Plugins && C.Plugins.LnPush) || C.registerPlugin('LnPush'); } catch (e) {}
    try { BP = (C.Plugins && C.Plugins.BackgroundPlay) || C.registerPlugin('BackgroundPlay'); } catch (e) {}
    if (!LP) return;

    var registered = '', asked = false, busy = false;
    function register() {
      var u = me(); if (!u || busy) return;
      busy = true;
      var perm = (!asked && BP && BP.requestPerm) ? BP.requestPerm().catch(function () {}) : Promise.resolve();
      asked = true;
      perm.then(function () { return LP.getToken(); }).then(function (r) {
        if (!r || !r.token) return;
        var k = u + '|' + r.token;
        if (k === registered) return;
        return post({ action: 'register', fcm: r.token }).then(function (j) { if (j && j.ok) registered = k; });
      }).catch(function () {}).then(function () { busy = false; });
    }
    function askFullScreen() {
      try {
        if (localStorage.getItem('ln_fs_asked')) return;
        LP.fullScreenOk().then(function (r) {
          if (r && r.ok) return;
          localStorage.setItem('ln_fs_asked', '1');
          if (window.confirm('Agar panggilan muncul di layar kunci, aktifkan izin "Notifikasi layar penuh" untuk LNMusic. Buka pengaturannya sekarang?')) LP.fullScreenSettings().catch(function () {});
        }).catch(function () {});
      } catch (e) {}
    }
    try { LP.addListener('token', function () { registered = ''; register(); }); } catch (e) {}
    var sentTok = null;
    function syncAuth() {   // titip token database ke native (untuk balasan dari notifikasi)
      var t = me() ? String(DBX.tok) : '';
      if (t === sentTok) return;
      sentTok = t;
      try { LP.setAuth({ token: t }).catch(function () { sentTok = null; }); } catch (e) { sentTok = null; }
    }
    function refreshChat() {   // ambil balasan yang masuk lewat server saat app tertutup / di latar belakang
      try {
        if (!me() || typeof mergeChat !== 'function') return;
        DBX.get('chat').then(function (c) { if (Array.isArray(c)) mergeChat(c); }).catch(function () {});
      } catch (e) {}
    }
    try { LP.addListener('chat', function () { setTimeout(refreshChat, 800); }); } catch (e) {}
    window.addEventListener('ln-fg', function () { setTimeout(refreshChat, 800); });
    function tick() { register(); syncAuth(); }
    if (window.lnPoll) window.lnPoll(tick, 15000); else setInterval(tick, 15000);
    setTimeout(syncAuth, 1500);
    setTimeout(function () { if (me()) askFullScreen(); }, 8000);

    // Dijawab: langsung ke room yang ada (bukan Beranda) + kabari penelepon bahwa panggilan terjawab
    function goRoom(onlyIfHome) {
      if (!onlyIfHome) { try { if (typeof closeFullscreenPlayer === 'function') closeFullscreenPlayer(); } catch (e) {} }
      try {
        var t = typeof curTab === 'undefined' ? '' : curTab;
        if (t !== 'together' && (!onlyIfHome || t === 'online')) switchTab('together');
      } catch (e) {}
    }
    function answered() {
      goRoom();
      setTimeout(function () { goRoom(true); }, 800); setTimeout(function () { goRoom(true); }, 2200);   // jaga-jaga kalau app masih memuat dan kembali ke Beranda
      toast('Tersambung. Ayo ngobrol di room 💚');
      if (me()) post({ action: 'answer' }).catch(function () {});
    }
    function takeAnswered() {   // tombol "Jawab" di notifikasi sistem
      try { LP.takeAnswered().then(function (r) { if (r && r.answered) { hideUI(); answered(); } }).catch(function () {}); } catch (e) {}
    }
    try { LP.addListener('callAnswered', function () { setTimeout(takeAnswered, 150); }); } catch (e) {}
    window.addEventListener('ln-fg', function () { setTimeout(takeAnswered, 300); });
    setTimeout(takeAnswered, 900);

    // Layar panggilan masuk di dalam app (nada dering tetap dari notifikasi sistem)
    var ui = null, uiTimer = 0;
    function hideUI() { clearTimeout(uiTimer); if (ui) { ui.remove(); ui = null; } }
    function showUI(name) {
      hideUI();
      ui = document.createElement('div'); ui.id = 'ln-call-ui';
      ui.style.cssText = 'position:fixed;inset:0;z-index:2147483000;background:linear-gradient(160deg,#0b1f14,#000);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;color:#fff;font-family:system-ui,sans-serif;text-align:center;padding:24px';
      var a = document.createElement('div'); a.style.cssText = 'width:96px;height:96px;border-radius:50%;background:#16a34a;display:flex;align-items:center;justify-content:center;font-size:44px;margin-bottom:8px';
      a.textContent = '📞';
      var t = document.createElement('div'); t.style.cssText = 'font-size:26px;font-weight:800'; t.textContent = name || 'Pasanganmu';
      var s = document.createElement('div'); s.style.cssText = 'font-size:14px;color:#a1a1aa;margin-bottom:36px'; s.textContent = 'Panggilan masuk di LNMusic';
      var row = document.createElement('div'); row.style.cssText = 'display:flex;gap:44px';
      function mk(bg, txt, cap) {
        var w = document.createElement('div'); w.style.cssText = 'display:flex;flex-direction:column;align-items:center;gap:8px;font-size:12px;color:#d4d4d8';
        var b = document.createElement('button'); b.type = 'button';
        b.style.cssText = 'width:72px;height:72px;border-radius:50%;border:0;color:#fff;font-size:30px;cursor:pointer;background:' + bg;
        b.textContent = txt; w.appendChild(b); w.appendChild(document.createTextNode(cap)); row.appendChild(w); return b;
      }
      mk('#dc2626', '✖', 'Tolak').onclick = function () { LP.stopRing().catch(function () {}); hideUI(); };
      mk('#16a34a', '✔', 'Jawab').onclick = function () { LP.stopRing().catch(function () {}); hideUI(); answered(); };
      [a, t, s, row].forEach(function (x) { ui.appendChild(x); });
      document.body.appendChild(ui);
      uiTimer = setTimeout(hideUI, 45000);
    }
    try { LP.addListener('call', function (e) { showUI(e && e.name); }); } catch (e) {}
    try { LP.addListener('callEnded', hideUI); } catch (e) {}
    function pending() { LP.getPending().then(function (r) { if (r && r.active) showUI(r.name); }).catch(function () {}); }
    window.addEventListener('ln-fg', pending);
    setTimeout(pending, 1200);
  }
  var ready = window.__lnCapacitorBridgeReady;
  if (ready && typeof ready.then === 'function') ready.then(startNative).catch(function () {});
  else startNative();
})();
'''

# ---- Web: pasang ln-push.js langsung ke www/ (tidak bergantung isi lnmusic-main-final.zip) ----
www = root / "www"
if www.is_dir() and (www / "index.html").exists():
    (www / "ln-push.js").write_text(LN_PUSH_JS, encoding="utf-8")
    idx = www / "index.html"
    html = idx.read_text(encoding="utf-8")
    if "ln-push.js" not in html:
        tag = '<script src="./ln-push.js"></script>\n'
        html = html.replace("</body>", tag + "</body>", 1) if "</body>" in html else html + "\n" + tag
        idx.write_text(html, encoding="utf-8")
    print("patch-push: ln-push.js dipasang ke www/")
else:
    print("PERINGATAN: folder www/ tidak ditemukan, ln-push.js tidak dipasang")

(overlay / "LnFcmService.java").write_text(FCM_SERVICE, encoding="utf-8")
(overlay / "LnCallReceiver.java").write_text(RECEIVER, encoding="utf-8")
(overlay / "LnReplyReceiver.java").write_text(REPLY_RECEIVER, encoding="utf-8")
(overlay / "LnSbReplyReceiver.java").write_text(SB_REPLY_RECEIVER, encoding="utf-8")
(overlay / "LnSbApi.java").write_text(SB_API, encoding="utf-8")
(overlay / "LnPushPlugin.java").write_text(PLUGIN, encoding="utf-8")
(overlay / "apply-push.py").write_text(APPLY_PUSH, encoding="utf-8")

# ---- Ikon notifikasi (vektor modern, monokrom) ----
ICONS = {
    "ln_stat_chat.xml": "M5,3 H19 A3,3 0 0 1 22,6 V15 A3,3 0 0 1 19,18 H12.8 L8.5,21.6 A0.6,0.6 0 0 1 7.5,21.14 V18 H5 A3,3 0 0 1 2,15 V6 A3,3 0 0 1 5,3 Z M8,9.3 A1.2,1.2 0 1 0 8.01,9.3 Z M12,9.3 A1.2,1.2 0 1 0 12.01,9.3 Z M16,9.3 A1.2,1.2 0 1 0 16.01,9.3 Z",
    "ln_stat_call.xml": "M20.01,15.38c-1.23,0 -2.42,-0.2 -3.53,-0.56c-0.35,-0.12 -0.74,-0.03 -1.01,0.24l-1.57,1.97c-2.83,-1.35 -5.48,-3.9 -6.92,-6.83l1.95,-1.66c0.27,-0.28 0.35,-0.67 0.24,-1.02c-0.37,-1.11 -0.56,-2.3 -0.56,-3.53c0,-0.54 -0.45,-0.99 -0.99,-0.99H4.19C3.65,3 3,3.24 3,3.99C3,13.28 10.73,21 20.01,21c0.71,0 0.99,-0.63 0.99,-1.18v-3.45c0,-0.54 -0.45,-0.99 -0.99,-0.99z",
    "ln_ic_reply.xml": "M3.4,20.4l17.45,-7.48a1,1 0 0 0 0,-1.84L3.4,3.6a0.993,0.993 0 0 0 -1.39,0.91L2,9.12c0,0.5 0.37,0.93 0.87,0.99L17,12L2.87,13.88c-0.5,0.07 -0.87,0.5 -0.87,1l0.01,4.61c0,0.71 0.73,1.2 1.39,0.91z",
    "ln_ic_decline.xml": "M19,6.41L17.59,5 12,10.59 6.41,5 5,6.41 10.59,12 5,17.59 6.41,19 12,13.41 17.59,19 19,17.59 13.41,12z",
    # --- ikon jenis pesan (sudut membulat, gaya Material You) ---
    # foto: bingkai + matahari + gunung
    "ln_stat_photo.xml": "M6,3 H18 A3,3 0 0 1 21,6 V18 A3,3 0 0 1 18,21 H6 A3,3 0 0 1 3,18 V6 A3,3 0 0 1 6,3 Z M8.5,6.8 A1.7,1.7 0 1 0 8.51,6.8 Z M4.8,18 L9.5,12.6 L12.5,15.6 L15,13.1 L19.2,18 Z",
    # stiker: kotak dengan sudut kanan-bawah terkelupas + wajah senyum
    "ln_stat_sticker.xml": "M6,3 H18 A3,3 0 0 1 21,6 V13 A8,8 0 0 1 13,21 H6 A3,3 0 0 1 3,18 V6 A3,3 0 0 1 6,3 Z M9,8.8 A1.2,1.2 0 1 0 9.01,8.8 Z M15,8.8 A1.2,1.2 0 1 0 15.01,8.8 Z M8.2,12.6 H15.8 A3.8,3.8 0 0 1 8.2,12.6 Z",
    # video: kamera
    "ln_stat_video.xml": "M5,5 H14 A3,3 0 0 1 17,8 V16 A3,3 0 0 1 14,19 H5 A3,3 0 0 1 2,16 V8 A3,3 0 0 1 5,5 Z M18.5,10 L21.4,8.2 A0.8,0.8 0 0 1 22.6,8.9 V15.1 A0.8,0.8 0 0 1 21.4,15.8 L18.5,14 Z",
    # pesan suara: mikrofon
    "ln_stat_mic.xml": "M12,2 A3.5,3.5 0 0 1 15.5,5.5 V11.5 A3.5,3.5 0 0 1 8.5,11.5 V5.5 A3.5,3.5 0 0 1 12,2 Z M5,11 H7 A5,5 0 0 0 17,11 H19 A7,7 0 0 1 13,17.92 V21 H11 V17.92 A7,7 0 0 1 5,11 Z",
    # audio: nada musik
    "ln_stat_audio.xml": "M12,3 V13.55 C11.41,13.21 10.73,13 10,13 C7.79,13 6,14.79 6,17 C6,19.21 7.79,21 10,21 C12.21,21 14,19.21 14,17 V7 H18 V3 Z",
    # file: dokumen sudut terlipat + garis teks
    "ln_stat_file.xml": "M6,2 H13.2 A2,2 0 0 1 14.6,2.6 L19.4,7.4 A2,2 0 0 1 20,8.8 V20 A2,2 0 0 1 18,22 H6 A2,2 0 0 1 4,20 V4 A2,2 0 0 1 6,2 Z M8,13 H16 V14.6 H8 Z M8,16.4 H13 V18 H8 Z",
}
for _n, _d in ICONS.items():
    (overlay / _n).write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" '
        'android:viewportWidth="24" android:viewportHeight="24">\n'
        '  <path android:fillColor="#FFFFFFFF" android:fillType="evenOdd" android:pathData="' + _d + '"/>\n'
        '</vector>\n', encoding="utf-8")

# ---- MainActivity (overlay): daftarkan plugin + tandai app di depan / belakang ----
ma_path = overlay / "MainActivity.java"
ma = ma_path.read_text(encoding="utf-8")
if "LnPushPlugin" not in ma:
    reg_old = "    registerPlugin(LocalMusicPlugin.class);\n"
    pause_old = "    super.onPause();\n    inBg = true;"
    resume_old = "@Override public void onResume() { super.onResume(); inBg = false;"
    for s in (reg_old, pause_old, resume_old):
        if s not in ma:
            raise SystemExit("MainActivity berubah, patch push dibatalkan: " + s.strip()[:40])
    ma = ma.replace(reg_old, reg_old + "    registerPlugin(LnPushPlugin.class);\n", 1)
    ma = ma.replace(pause_old, "    super.onPause();\n    LnPushPlugin.fg = false;\n    inBg = true;", 1)
    ma = ma.replace(resume_old, "@Override public void onResume() { super.onResume(); LnPushPlugin.fg = true; inBg = false; LnFcmService.sbClearAll(this); lnBattery();", 1)
    # Minta (sekali saja) agar LNMusic tidak "ditidurkan" penghemat baterai, supaya chat & telepon tetap masuk.
    battery = (
        "\n  private void lnBattery() {\n"
        "    if (android.os.Build.VERSION.SDK_INT < 23) return;\n"
        "    try {\n"
        "      final android.content.SharedPreferences sp = getSharedPreferences(\"ln_push\", MODE_PRIVATE);\n"
        "      if (sp.getBoolean(\"asked_battery\", false)) return;\n"
        "      if (!androidx.core.app.NotificationManagerCompat.from(this).areNotificationsEnabled()) return;\n"
        "      android.os.PowerManager pm = (android.os.PowerManager) getSystemService(POWER_SERVICE);\n"
        "      if (pm.isIgnoringBatteryOptimizations(getPackageName())) return;\n"
        "      sp.edit().putBoolean(\"asked_battery\", true).apply();\n"
        "      startActivity(new android.content.Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,\n"
        "          android.net.Uri.parse(\"package:\" + getPackageName())));\n"
        "    } catch (Throwable ignored) { }\n"
        "  }\n"
    )
    end = ma.rfind("}")
    ma = ma[:end] + battery + ma[end:]
    ma_path.write_text(ma, encoding="utf-8")
print("patch-push: file Java + apply-push.py siap.")
