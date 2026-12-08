#!/usr/bin/env python3
"""LNMusic APK: telepon suara chat (Supabase) dimaksimalkan di Android.
Menambah:
  - LnCallService : foreground service tipe microphone -> panggilan TETAP HIDUP saat layar mati / app di latar,
                    mode audio telepon (MODE_IN_COMMUNICATION), audio focus, wake lock CPU, sensor jarak
                    (layar mati saat HP ditempel ke telinga), notifikasi "Panggilan berlangsung" + timer + tombol Akhiri.
  - LnCallPlugin  : plugin Capacitor "LnCall" (start / stop / setSpeaker, event 'hangup') dipakai chat.html.
Dijalankan dari build-apk.yml SETELAH patch-push.py dan patch-edge.py:  python3 patch-call.py project
Menulis file Java + apply-call.py ke android-overlay/ (apply-call.py dijalankan setelah apply-push.py).
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
overlay = root / "android-overlay"

SERVICE = r'''package com.lnmusic.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.Rect;
import androidx.core.app.NotificationCompat;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import com.getcapacitor.JSObject;
import java.util.List;

/** Menjaga telepon suara tetap hidup (mikrofon + audio) walau layar mati atau app di latar belakang. */
public class LnCallService extends Service {
  static final String CH = "lnmusic_incall_v1";
  static final int ID = 7010;
  static final String ACT_HANG = "com.lnmusic.app.CALL_HANGUP";
  static volatile LnCallService inst = null;

  private AudioManager am;
  private PowerManager.WakeLock cpu, prox;
  private AudioFocusRequest focusReq;
  private boolean spk = false, started = false;
  private NotificationCompat.Builder nbRef;
  private String initText = "Panggilan suara berlangsung";
  private boolean initChrono = true;
  private final Handler h = new Handler(Looper.getMainLooper());

  @Override public IBinder onBind(Intent i) { return null; }

  @Override
  public int onStartCommand(Intent i, int flags, int startId) {
    String act = i == null ? null : i.getAction();
    if (ACT_HANG.equals(act)) {
      // tombol "Akhiri" di notifikasi: minta halaman chat mengakhiri panggilan; kalau halaman sudah mati, tutup layanan sendiri
      LnCallPlugin.emit("hangup", new JSObject());
      h.postDelayed(new Runnable() { public void run() { shutdown(); } }, 2500);
      return START_NOT_STICKY;
    }
    if (started) return START_NOT_STICKY;
    String name = i == null ? null : i.getStringExtra("name");
    String avatar = i == null ? null : i.getStringExtra("avatar");
    if (name == null || name.length() == 0) name = "Panggilan";
    String stt = i == null ? null : i.getStringExtra("status");
    if (stt != null && stt.length() > 0) { initText = stt; initChrono = i.getBooleanExtra("chrono", false); }
    if (!begin(name, avatar)) { stopSelf(); }
    return START_NOT_STICKY;
  }

  private boolean begin(String name, final String avatar) {
    Context c = getApplicationContext();
    try {
      NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
      if (Build.VERSION.SDK_INT >= 26 && nm != null && nm.getNotificationChannel(CH) == null) {
        NotificationChannel ch = new NotificationChannel(CH, "Panggilan berlangsung", NotificationManager.IMPORTANCE_LOW);
        ch.setSound(null, null);
        ch.setShowBadge(false);
        nm.createNotificationChannel(ch);
      }
      int icon = c.getResources().getIdentifier("ln_stat_call", "drawable", c.getPackageName());
      if (icon == 0) icon = android.R.drawable.sym_action_call;
      int decl = c.getResources().getIdentifier("ln_ic_decline", "drawable", c.getPackageName());
      int imm = Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0;
      Intent open = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
      PendingIntent pOpen = PendingIntent.getActivity(c, 7011, open, imm | PendingIntent.FLAG_UPDATE_CURRENT);
      Intent hang = new Intent(c, LnCallService.class).setAction(ACT_HANG);
      PendingIntent pHang = PendingIntent.getService(c, 7012, hang, imm | PendingIntent.FLAG_UPDATE_CURRENT);
      NotificationCompat.Builder nb = new NotificationCompat.Builder(c, CH)
        .setSmallIcon(icon).setContentTitle(name).setContentText(initText)
        .setOngoing(true).setOnlyAlertOnce(true).setCategory(NotificationCompat.CATEGORY_CALL)
        .setUsesChronometer(initChrono).setShowWhen(initChrono).setWhen(System.currentTimeMillis())
        .setPriority(NotificationCompat.PRIORITY_LOW).setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
        .setContentIntent(pOpen).addAction(decl, "Akhiri", pHang);
      Notification n = nb.build();
      if (Build.VERSION.SDK_INT >= 30) startForeground(ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
      else startForeground(ID, n);
      nbRef = nb;
    } catch (Throwable t) {
      return false;
    }
    started = true;
    inst = this;
    loadAvatar(avatar);   // foto penelepon menyusul (notifikasi muncul dulu tanpa foto)
    am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
    try {
      PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
      cpu = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "lnmusic:call");
      cpu.setReferenceCounted(false);
      cpu.acquire(4L * 60 * 60 * 1000);
    } catch (Throwable t) { }
    try {
      requestFocus();
      am.setMode(AudioManager.MODE_IN_COMMUNICATION);
    } catch (Throwable t) { }
    setSpeaker(false);   // default: speaker telinga, seperti telepon biasa
    return true;
  }

  /** Unduh foto profil (https saja) di thread terpisah, bulatkan, lalu pasang sebagai ikon besar notifikasi. */
  private void loadAvatar(final String url) {
    if (url == null || url.length() > 1000 || !url.startsWith("https://")) return;
    new Thread(new Runnable() {
      public void run() {
        final Bitmap b = fetchCircle(url);
        if (b == null) return;
        h.post(new Runnable() {
          public void run() {
            if (!started || nbRef == null) return;
            try {
              nbRef.setLargeIcon(b);
              NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
              if (nm != null) nm.notify(ID, nbRef.build());
            } catch (Throwable t) { }
          }
        });
      }
    }).start();
  }

  /** Ubah teks notifikasi panggilan (Memanggil / Berdering / berlangsung). chrono=true: timer mulai dari saat ini. */
  void setStatus(final String text, final boolean chrono) {
    h.post(new Runnable() {
      public void run() {
        if (!started || nbRef == null) return;
        try {
          nbRef.setContentText(text).setUsesChronometer(chrono).setShowWhen(chrono).setWhen(System.currentTimeMillis());
          NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
          if (nm != null) nm.notify(ID, nbRef.build());
        } catch (Throwable t) { }
      }
    });
  }

  private Bitmap fetchCircle(String u) {
    HttpURLConnection cn = null;
    InputStream in = null;
    try {
      cn = (HttpURLConnection) new URL(u).openConnection();
      cn.setConnectTimeout(6000);
      cn.setReadTimeout(8000);
      cn.setInstanceFollowRedirects(true);
      if (cn.getResponseCode() != 200) return null;
      in = cn.getInputStream();
      ByteArrayOutputStream bo = new ByteArrayOutputStream();
      byte[] buf = new byte[8192];
      int n, tot = 0;
      while ((n = in.read(buf)) > 0) {
        tot += n;
        if (tot > 4 * 1024 * 1024) return null;   // batas 4 MB
        bo.write(buf, 0, n);
      }
      byte[] data = bo.toByteArray();
      BitmapFactory.Options o = new BitmapFactory.Options();
      o.inJustDecodeBounds = true;
      BitmapFactory.decodeByteArray(data, 0, data.length, o);
      if (o.outWidth <= 0 || o.outHeight <= 0) return null;
      int ss = 1;
      while (Math.min(o.outWidth, o.outHeight) / (ss * 2) >= 256) ss *= 2;
      o = new BitmapFactory.Options();
      o.inSampleSize = ss;
      Bitmap src = BitmapFactory.decodeByteArray(data, 0, data.length, o);
      if (src == null) return null;
      final int S = 192;
      int w = src.getWidth(), hh = src.getHeight(), m = Math.min(w, hh);
      Rect sr = new Rect((w - m) / 2, (hh - m) / 2, (w - m) / 2 + m, (hh - m) / 2 + m);
      Bitmap out = Bitmap.createBitmap(S, S, Bitmap.Config.ARGB_8888);
      Canvas cv = new Canvas(out);
      Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
      cv.drawCircle(S / 2f, S / 2f, S / 2f, p);
      p.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.SRC_IN));
      cv.drawBitmap(src, sr, new Rect(0, 0, S, S), p);
      return out;
    } catch (Throwable t) {
      return null;
    } finally {
      try { if (in != null) in.close(); } catch (Throwable t) { }
      if (cn != null) cn.disconnect();
    }
  }

  @SuppressWarnings("deprecation")
  private void requestFocus() {
    if (Build.VERSION.SDK_INT >= 26) {
      AudioAttributes aa = new AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build();
      focusReq = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
        .setAudioAttributes(aa)
        .setOnAudioFocusChangeListener(new AudioManager.OnAudioFocusChangeListener() { public void onAudioFocusChange(int f) { } })
        .build();
      am.requestAudioFocus(focusReq);
    } else {
      am.requestAudioFocus(null, AudioManager.STREAM_VOICE_CALL, AudioManager.AUDIOFOCUS_GAIN);
    }
  }

  /** on=true: speaker keras. on=false: headset (kabel / Bluetooth bila tersedia) atau speaker telinga. */
  @SuppressWarnings("deprecation")
  void setSpeaker(boolean on) {
    spk = on;
    try {
      if (am != null) {
        if (Build.VERSION.SDK_INT >= 31) {
          List<AudioDeviceInfo> ds = am.getAvailableCommunicationDevices();
          AudioDeviceInfo pick = null;
          if (on) {
            for (AudioDeviceInfo d : ds) if (d.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) { pick = d; break; }
          } else {
            int[] pref = { AudioDeviceInfo.TYPE_BLUETOOTH_SCO, AudioDeviceInfo.TYPE_WIRED_HEADSET,
                           AudioDeviceInfo.TYPE_WIRED_HEADPHONES, AudioDeviceInfo.TYPE_USB_HEADSET,
                           AudioDeviceInfo.TYPE_BUILTIN_EARPIECE };
            for (int ty : pref) {
              for (AudioDeviceInfo d : ds) if (d.getType() == ty) { pick = d; break; }
              if (pick != null) break;
            }
          }
          if (pick != null) am.setCommunicationDevice(pick);
        } else {
          am.setSpeakerphoneOn(on);
        }
      }
    } catch (Throwable t) { }
    updateProx();
  }

  /** Layar mati otomatis saat HP ditempel ke telinga (hanya kalau bukan mode speaker). */
  private void updateProx() {
    try {
      PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
      if (!spk && started && pm.isWakeLockLevelSupported(PowerManager.PROXIMITY_SCREEN_OFF_WAKE_LOCK)) {
        if (prox == null) {
          prox = pm.newWakeLock(PowerManager.PROXIMITY_SCREEN_OFF_WAKE_LOCK, "lnmusic:prox");
          prox.setReferenceCounted(false);
        }
        if (!prox.isHeld()) prox.acquire();
      } else if (prox != null && prox.isHeld()) {
        prox.release();
      }
    } catch (Throwable t) { }
  }

  @SuppressWarnings("deprecation")
  private void cleanup() {
    if (!started) return;
    started = false;
    inst = null;
    try { if (prox != null && prox.isHeld()) prox.release(); } catch (Throwable t) { }
    try { if (cpu != null && cpu.isHeld()) cpu.release(); } catch (Throwable t) { }
    try {
      if (am != null) {
        if (Build.VERSION.SDK_INT >= 31) am.clearCommunicationDevice(); else am.setSpeakerphoneOn(false);
        am.setMode(AudioManager.MODE_NORMAL);
        if (Build.VERSION.SDK_INT >= 26) { if (focusReq != null) am.abandonAudioFocusRequest(focusReq); }
        else am.abandonAudioFocus(null);
      }
    } catch (Throwable t) { }
  }

  @SuppressWarnings("deprecation")
  private void shutdown() {
    cleanup();
    try { stopForeground(true); } catch (Throwable t) { }
    stopSelf();
  }

  @Override public void onTaskRemoved(Intent rootIntent) { shutdown(); super.onTaskRemoved(rootIntent); }
  @Override public void onDestroy() { cleanup(); super.onDestroy(); }
}
'''

PLUGIN = r'''package com.lnmusic.app;

import android.content.Context;
import android.content.Intent;
import android.media.AudioDeviceCallback;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import java.util.List;
import androidx.core.content.ContextCompat;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Jembatan chat.html -> LnCallService.  JS: Capacitor.registerPlugin('LnCall').start / stop / setSpeaker / addListener('hangup'). */
@CapacitorPlugin(name = "LnCall")
public class LnCallPlugin extends Plugin {
  static volatile LnCallPlugin inst;

  @Override public void load() { inst = this; }

  static void emit(String ev, JSObject d) {
    LnCallPlugin p = inst;
    if (p != null) p.notifyListeners(ev, d == null ? new JSObject() : d);
  }

  @PluginMethod
  public void start(PluginCall call) {
    try {
      Context c = getContext();
      String name = call.getString("name", "Panggilan");
      String avatar = call.getString("avatar", "");
      String status = call.getString("status", "");
      Boolean chrono = call.getBoolean("chrono", false);
      Intent it = new Intent(c, LnCallService.class).putExtra("name", name).putExtra("avatar", avatar == null ? "" : avatar);
      if (status != null && status.length() > 0) it.putExtra("status", status).putExtra("chrono", chrono != null && chrono);
      ContextCompat.startForegroundService(c, it);
      call.resolve();
    } catch (Throwable t) {
      call.reject("start gagal");
    }
  }

  @PluginMethod
  public void setStatus(PluginCall call) {
    LnCallService s = LnCallService.inst;
    String text = call.getString("text", "");
    Boolean chrono = call.getBoolean("chrono", false);
    if (s != null && text != null && text.length() > 0) s.setStatus(text, chrono != null && chrono);
    call.resolve();
  }

  @PluginMethod
  public void stop(PluginCall call) {
    try { getContext().stopService(new Intent(getContext(), LnCallService.class)); } catch (Throwable t) { }
    call.resolve();
  }

  @PluginMethod
  public void setSpeaker(PluginCall call) {
    Boolean on = call.getBoolean("on", false);
    LnCallService s = LnCallService.inst;
    if (s != null) s.setSpeaker(on != null && on);
    call.resolve();
  }

  // ---- Audio untuk VOICE DI ROOM MUSIK (WebView getUserMedia) ----
  // Prioritas rute (Android 12+):
  //   1. headset kabel / USB
  //   2. speaker Bluetooth/headphone A2DP -> mode NORMAL: suara ke Bluetooth (kualitas stereo), mic tetap mic HP
  //   3. speaker luar HP (MODE_IN_COMMUNICATION), mic tetap mic HP
  private static boolean roomOn = false;
  private static boolean a2dpMode = false;
  private static boolean a2dpSeen = false;   // A2DP terdeteksi (dicek SEBELUM mic menyala, saat daftar perangkat masih utuh); sticky sampai room audio dimatikan
  private static Handler enf;
  private static Runnable enfRun;
  private static AudioManager.OnModeChangedListener modeLn;
  private static AudioDeviceCallback devCb;

  private static boolean hasOut(AudioManager am, int type) {
    for (AudioDeviceInfo d : am.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) if (d.getType() == type) return true;
    return false;
  }

  @SuppressWarnings("deprecation")
  private static void routeRoom(AudioManager am) {
    if (hasOut(am, AudioDeviceInfo.TYPE_BLUETOOTH_A2DP)) a2dpSeen = true;
    if (Build.VERSION.SDK_INT >= 31) {
      List<AudioDeviceInfo> ds = am.getAvailableCommunicationDevices();
      int[] wired = { AudioDeviceInfo.TYPE_WIRED_HEADSET, AudioDeviceInfo.TYPE_WIRED_HEADPHONES, AudioDeviceInfo.TYPE_USB_HEADSET };
      AudioDeviceInfo pick = null;
      for (int ty : wired) {
        for (AudioDeviceInfo d : ds) if (d.getType() == ty) { pick = d; break; }
        if (pick != null) break;
      }
      if (pick != null) {
        a2dpMode = false;
        am.setMode(AudioManager.MODE_IN_COMMUNICATION);
        am.setCommunicationDevice(pick);
        return;
      }
      if (a2dpSeen) {
        a2dpMode = true;                       // jalur media biasa -> ke speaker Bluetooth
        am.clearCommunicationDevice();
        am.setMode(AudioManager.MODE_NORMAL);
        return;
      }
      a2dpMode = false;
      am.setMode(AudioManager.MODE_IN_COMMUNICATION);
      for (AudioDeviceInfo d : ds) if (d.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) { am.setCommunicationDevice(d); break; }
    } else {
      boolean headset = false;
      for (AudioDeviceInfo d : am.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) {
        int t = d.getType();
        if (t == AudioDeviceInfo.TYPE_WIRED_HEADSET || t == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || t == AudioDeviceInfo.TYPE_USB_HEADSET) headset = true;
      }
      a2dpMode = a2dpSeen && !headset;
      am.setMode(a2dpMode ? AudioManager.MODE_NORMAL : AudioManager.MODE_IN_COMMUNICATION);
      am.setSpeakerphoneOn(!headset && !a2dpSeen);
    }
  }

  /** Diagnostik sementara: keadaan audio saat ini (dibaca JS lalu ditampilkan sebagai toast). */
  @SuppressWarnings("deprecation")
  @PluginMethod
  public void roomDiag(PluginCall call) {
    JSObject r = new JSObject();
    try {
      AudioManager am = (AudioManager) getContext().getSystemService(Context.AUDIO_SERVICE);
      r.put("mode", am.getMode());            // 0 normal, 3 komunikasi
      r.put("a2dpSeen", a2dpSeen);
      r.put("a2dpMode", a2dpMode);
      r.put("spk", am.isSpeakerphoneOn());
      r.put("svc", LnCallService.inst != null);
      if (Build.VERSION.SDK_INT >= 31) {
        AudioDeviceInfo c = am.getCommunicationDevice();
        r.put("comm", c == null ? -1 : c.getType());   // 2 = speaker HP, 7 = BT SCO
      }
    } catch (Throwable t) { }
    call.resolve(r);
  }

  @SuppressWarnings("deprecation")
  @PluginMethod
  public void roomAudio(PluginCall call) {
    Boolean on = call.getBoolean("on", false);
    try {
      if (LnCallService.inst == null) {   // jangan ganggu telepon chat yang sedang berjalan
        final Context ctx = getContext();
        final AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
        if (on != null && on) {
          roomOn = true;
          routeRoom(am);
          if (Build.VERSION.SDK_INT >= 31 && modeLn == null) {
            // Chromium/WebView suka memaksa MODE_IN_COMMUNICATION lagi saat mic menyala; kembalikan bila rute A2DP aktif.
            modeLn = new AudioManager.OnModeChangedListener() {
              public void onModeChanged(int mode) {
                try { if (roomOn && a2dpMode && mode != AudioManager.MODE_NORMAL) am.setMode(AudioManager.MODE_NORMAL); } catch (Throwable t) { }
              }
            };
            am.addOnModeChangedListener(ContextCompat.getMainExecutor(ctx), modeLn);
          }
          if (enf == null) {
            // Cadangan (semua versi Android): selama rute A2DP aktif, paksa MODE_NORMAL lagi bila WebView menggantinya.
            enf = new Handler(Looper.getMainLooper());
            enfRun = new Runnable() {
              public void run() {
                try {
                  if (roomOn && a2dpMode) {
                    if (am.getMode() != AudioManager.MODE_NORMAL) am.setMode(AudioManager.MODE_NORMAL);
                    // WebView/Chromium juga memanggil setSpeakerphoneOn(true) -> di Android 12 itu = setCommunicationDevice(speaker HP). Cabut lagi.
                    if (Build.VERSION.SDK_INT >= 31) {
                      AudioDeviceInfo c = am.getCommunicationDevice();
                      if (c != null && c.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) am.clearCommunicationDevice();
                    } else if (am.isSpeakerphoneOn()) am.setSpeakerphoneOn(false);
                  }
                } catch (Throwable t) { }
                if (roomOn && enf != null) enf.postDelayed(this, 500);
              }
            };
            enf.postDelayed(enfRun, 500);
          }
          if (devCb == null) {
            devCb = new AudioDeviceCallback() {
              public void onAudioDevicesAdded(AudioDeviceInfo[] d) { try { if (roomOn) routeRoom(am); } catch (Throwable t) { } }
              public void onAudioDevicesRemoved(AudioDeviceInfo[] d) { try { if (roomOn) routeRoom(am); } catch (Throwable t) { } }
            };
            am.registerAudioDeviceCallback(devCb, new Handler(Looper.getMainLooper()));
          }
        } else if (roomOn) {
          roomOn = false; a2dpMode = false; a2dpSeen = false;
          try { if (enf != null && enfRun != null) enf.removeCallbacks(enfRun); } catch (Throwable t) { }
          enf = null; enfRun = null;
          try { if (modeLn != null && Build.VERSION.SDK_INT >= 31) am.removeOnModeChangedListener(modeLn); } catch (Throwable t) { }
          modeLn = null;
          try { if (devCb != null) am.unregisterAudioDeviceCallback(devCb); } catch (Throwable t) { }
          devCb = null;
          if (Build.VERSION.SDK_INT >= 31) am.clearCommunicationDevice(); else am.setSpeakerphoneOn(false);
          am.setMode(AudioManager.MODE_NORMAL);
        }
      }
    } catch (Throwable t) { }
    call.resolve();
  }
}
'''

APPLY = r'''import pathlib
import re
import shutil

base = pathlib.Path("android/app/src/main")
dst = base / "java/com/lnmusic/app"
dst.mkdir(parents=True, exist_ok=True)
for name in ["LnCallService.java", "LnCallPlugin.java"]:
    shutil.copy("android-overlay/" + name, dst / name)

manifest = base / "AndroidManifest.xml"
text = manifest.read_text(encoding="utf-8")
for perm in ["FOREGROUND_SERVICE", "FOREGROUND_SERVICE_MICROPHONE", "RECORD_AUDIO", "MODIFY_AUDIO_SETTINGS", "BLUETOOTH_CONNECT", "WAKE_LOCK"]:
    full = "android.permission." + perm
    if full not in text:
        text = text.replace("<application", '<uses-permission android:name="' + full + '" />\n    <application', 1)
if ".LnCallService" not in text:
    text = text.replace("</application>",
        '        <service android:name=".LnCallService" android:exported="false" android:foregroundServiceType="microphone" />\n    </application>', 1)

# Izinkan Activity masuk mode Picture-in-Picture ketika panggilan diminimalkan.
m = re.search(r"<activity\b[^>]*MainActivity[^>]*>", text)
if m:
    tag = m.group(0)
    if "android:supportsPictureInPicture" not in tag:
        tag = tag[:-1] + ' android:supportsPictureInPicture="true">'
    if "android:configChanges" not in tag:
        tag = tag[:-1] + ' android:configChanges="screenSize|smallestScreenSize|screenLayout|orientation">'
    text = text[:m.start()] + tag + text[m.end():]
else:
    raise SystemExit("MainActivity tidak ditemukan di AndroidManifest; PiP dibatalkan.")

manifest.write_text(text, encoding="utf-8")
print("LNMusic telepon suara + Picture-in-Picture diterapkan.")
'''

if not overlay.is_dir():
    raise SystemExit("android-overlay tidak ditemukan di " + str(root))

(overlay / "LnCallService.java").write_text(SERVICE, encoding="utf-8")
(overlay / "LnCallPlugin.java").write_text(PLUGIN, encoding="utf-8")
(overlay / "apply-call.py").write_text(APPLY, encoding="utf-8")

# daftarkan plugin di MainActivity (overlay) tepat setelah LnPushPlugin
ma_path = overlay / "MainActivity.java"
ma = ma_path.read_text(encoding="utf-8")
if "LnCallPlugin" not in ma:
    anchor = "    registerPlugin(LnPushPlugin.class);\n"
    if anchor not in ma:
        raise SystemExit("MainActivity berubah (registerPlugin(LnPushPlugin) tidak ada), patch-call dibatalkan. Jalankan setelah patch-push.py.")
    ma = ma.replace(anchor, anchor + "    registerPlugin(LnCallPlugin.class);\n", 1)
    ma_path.write_text(ma, encoding="utf-8")

# Saat panggilan aktif, Back mengecilkan Activity menjadi jendela PiP.
# Service panggilan tidak dihentikan sehingga WebRTC/audio tetap berjalan.
if "lnEnterCallPip" not in ma:
    pip_methods = r'''
  private boolean lnCallIsActive() { return LnCallService.inst != null; }

  // Android 12+: auto-enter PiP harus didaftarkan SEBELUM pengguna keluar app (gestur Home).
  private final android.os.Handler lnPipH = new android.os.Handler(android.os.Looper.getMainLooper());
  private boolean lnPipAuto = false;
  private final Runnable lnPipSync = new Runnable() {
    @Override public void run() {
      boolean on = lnCallIsActive();
      if (on != lnPipAuto && android.os.Build.VERSION.SDK_INT >= 31) {
        try {
          setPictureInPictureParams(new android.app.PictureInPictureParams.Builder()
            .setAspectRatio(new android.util.Rational(9, 16)).setAutoEnterEnabled(on).build());
          lnPipAuto = on;
        } catch (Throwable ignored) { }
      }
      lnPipH.postDelayed(this, 1000);
    }
  };

  @Override public void onPostCreate(android.os.Bundle state) {
    super.onPostCreate(state);
    lnPipH.post(lnPipSync);
  }

  private void lnEnterCallPip() {
    if (!lnCallIsActive()) return;
    if (android.os.Build.VERSION.SDK_INT >= 26) {
      try {
        android.app.PictureInPictureParams.Builder b =
          new android.app.PictureInPictureParams.Builder()
            .setAspectRatio(new android.util.Rational(9, 16));
        if (android.os.Build.VERSION.SDK_INT >= 31) b.setAutoEnterEnabled(true);
        enterPictureInPictureMode(b.build());
      } catch (Throwable ignored) { moveTaskToBack(true); }
    } else {
      moveTaskToBack(true);
    }
  }

  private void lnDefaultBack() { super.onBackPressed(); }

  @Override
  public void onBackPressed() {
    // Layar panggilan berada di iframe #ln-chat-frame, bukan dokumen utama.
    // Minta iframe mengecilkan panggilan; bila tidak ada panggilan, teruskan Back normal.
    try {
      if (getBridge() != null && getBridge().getWebView() != null) {
        getBridge().getWebView().evaluateJavascript(
          "(function(){var f=document.getElementById('ln-chat-frame');var w=f&&f.contentWindow;return !!(w&&typeof w.lnCallBack==='function'&&w.lnCallBack());})()",
          new android.webkit.ValueCallback<String>() {
            @Override public void onReceiveValue(String value) {
              if (!"true".equals(value)) {
                runOnUiThread(new Runnable() {
                  @Override public void run() { lnDefaultBack(); }
                });
              }
            }
          });
        return;
      }
    } catch (Throwable ignored) { }
    super.onBackPressed();
  }

  @Override
  public void onUserLeaveHint() {
    super.onUserLeaveHint();
    if (lnCallIsActive()) lnEnterCallPip();
  }

  // Beri tahu WebView saat masuk/keluar PiP: web menampilkan HANYA video panggilan memenuhi jendela PiP
  // (class html.ln-pip, dipakai ln-redesign.css/js).
  @Override
  public void onPictureInPictureModeChanged(boolean inPip, android.content.res.Configuration cfg) {
    super.onPictureInPictureModeChanged(inPip, cfg);
    try {
      if (getBridge() != null && getBridge().getWebView() != null) {
        getBridge().getWebView().evaluateJavascript(
          "(function(){document.documentElement.classList.toggle('ln-pip'," + inPip + ");"
          + "try{window.dispatchEvent(new Event('ln-pip'))}catch(e){}})()", null);
      }
    } catch (Throwable ignored) { }
  }

'''
    pos = ma.rfind("}")
    if pos < 0:
        raise SystemExit("MainActivity tidak memiliki penutup class")
    ma = ma[:pos] + pip_methods + ma[pos:]
ma_path.write_text(ma, encoding="utf-8")

# UI minimize panggilan (tombol kecilkan, bubble mengambang yang bisa digeser, tombol Back)
# kini ada langsung di chat.html + ln-redesign.js (lnmusic-main-final.zip).
# Dulu UI ini disuntikkan ke www/chat.html lewat patch di sini, tapi CSS-nya tidak lengkap sehingga
# layar panggilan penuh jadi rusak (avatar raksasa). Jadi di sini TIDAK ada lagi patch ke chat.html.
chat_path = root / "www" / "chat.html"
if chat_path.exists() and "window.lnCallBack" in chat_path.read_text(encoding="utf-8"):
    print("patch-call: UI minimize panggilan sudah ada di chat.html; tidak ada patch tambahan.")
else:
    print("PERINGATAN patch-call: www/chat.html belum memuat window.lnCallBack (UI minimize terbaru). "
          "Pakai lnmusic-main-final.zip yang terbaru, kalau tidak tombol Back tidak mengecilkan panggilan.")

print("patch-call: file Java + apply-call.py siap.")
