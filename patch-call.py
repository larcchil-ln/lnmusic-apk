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
import androidx.core.app.NotificationCompat;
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
    if (name == null || name.length() == 0) name = "Panggilan";
    if (!begin(name)) { stopSelf(); }
    return START_NOT_STICKY;
  }

  private boolean begin(String name) {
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
        .setSmallIcon(icon).setContentTitle(name).setContentText("Panggilan suara berlangsung")
        .setOngoing(true).setOnlyAlertOnce(true).setCategory(NotificationCompat.CATEGORY_CALL)
        .setUsesChronometer(true).setWhen(System.currentTimeMillis())
        .setPriority(NotificationCompat.PRIORITY_LOW).setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
        .setContentIntent(pOpen).addAction(decl, "Akhiri", pHang);
      Notification n = nb.build();
      if (Build.VERSION.SDK_INT >= 30) startForeground(ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
      else startForeground(ID, n);
    } catch (Throwable t) {
      return false;
    }
    started = true;
    inst = this;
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
      ContextCompat.startForegroundService(c, new Intent(c, LnCallService.class).putExtra("name", name));
      call.resolve();
    } catch (Throwable t) {
      call.reject("start gagal");
    }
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
for perm in ["FOREGROUND_SERVICE", "FOREGROUND_SERVICE_MICROPHONE", "RECORD_AUDIO", "MODIFY_AUDIO_SETTINGS", "WAKE_LOCK"]:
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

'''
    pos = ma.rfind("}")
    if pos < 0:
        raise SystemExit("MainActivity tidak memiliki penutup class")
    ma = ma[:pos] + pip_methods + ma[pos:]
ma_path.write_text(ma, encoding="utf-8")

# Patch UI panggilan di www/chat.html juga. Build APK memakai lnmusic-main-final.zip
# (snapshot), jadi perubahan pada repo web saja tidak otomatis ikut ke APK.
chat_path = root / "www" / "chat.html"
if not chat_path.exists():
    raise SystemExit("www/chat.html tidak ditemukan; patch minimize panggilan dibatalkan.")
chat = chat_path.read_text(encoding="utf-8")

mini_css = r"""
/* compact draggable call pill */
#cl.minimized{position:fixed;inset:auto;width:min(224px,calc(100vw - 24px));height:54px;min-height:54px;left:12px;right:auto;top:calc(72px + env(safe-area-inset-top,0px));padding:5px 7px;border:1px solid rgba(255,255,255,.16);border-radius:17px;display:flex;flex-direction:row;justify-content:space-between;gap:5px;background:rgba(7,25,16,.97);box-shadow:0 9px 28px rgba(0,0,0,.38);backdrop-filter:blur(18px);z-index:2147483000;box-sizing:border-box}
#cl.minimized .cl-mid,#cl.minimized .cl-bot{display:none}
#cl.minimized .cl-top{height:100%;gap:5px;min-width:0}
#cl.minimized .cl-top-state,#cl.minimized .cl-minimize{display:none}
#cl.minimized .cl-mini-meta,#cl.minimized .cl-min-actions{display:flex}
#cl.minimized .cl-mini-meta{gap:6px;cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none}
#cl.minimized .cl-mini-av{width:32px;height:32px}
#cl.minimized .cl-mini-copy b{font-size:12px}
#cl.minimized .cl-mini-copy small{font-size:10px}
#cl.minimized .cl-min-actions{gap:4px}
#cl.minimized .cl-end-mini{width:30px;height:30px}
#cl.minimized .cl-end-mini svg{width:15px;height:15px}
#cl.minimized .cl-restore{width:30px;height:30px;border-radius:10px}

"""
if True:  # override CSS lama dari snapshot ZIP
    css_anchor = "#cl .cl-top i{width:8px;height:8px;border-radius:50%;background:#22d36a;display:inline-block}"
    if css_anchor not in chat:
        raise SystemExit("CSS anchor layar panggilan tidak ditemukan pada www/chat.html")
    chat = chat.replace(css_anchor, css_anchor + "\n" + mini_css, 1)

if 'id="clMinimize"' not in chat:
    old_markup = """d.innerHTML='<div class="cl-top"><i></i><span id="clSt"></span></div><div class="cl-mid"><div class="cl-av" id="clAv"></div><div class="cl-nm" id="clNm"></div><div class="cl-sub" id="clSub"></div><div class="cl-q" id="clQ"></div></div><div class="cl-bot" id="clBot"></div><audio id="clAud" autoplay playsinline></audio>';"""
    new_markup = """d.innerHTML='<div class="cl-top"><div class="cl-top-state"><i></i><span id="clSt"></span></div><button type="button" class="cl-minimize" id="clMinimize" aria-label="Minimalkan panggilan" title="Minimalkan"><svg viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg></button><div class="cl-mini-meta" id="clMiniMeta"><div class="cl-mini-av" id="clMiniAv"></div><div class="cl-mini-copy"><b id="clMiniNm"></b><small id="clMiniSub"></small></div></div><div class="cl-min-actions"><button type="button" class="cl-end-mini" id="clEndMini" aria-label="Akhiri panggilan"><svg viewBox="0 0 24 24"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8.1 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/></svg></button><button type="button" class="cl-restore" id="clRestore" aria-label="Kembali ke panggilan" title="Kembali ke panggilan"><svg viewBox="0 0 24 24"><path d="M8 16 16 8M8 8h8v8"/></svg></button></div></div><div class="cl-mid"><div class="cl-av" id="clAv"></div><div class="cl-nm" id="clNm"></div><div class="cl-sub" id="clSub"></div><div class="cl-q" id="clQ"></div></div><div class="cl-bot" id="clBot"></div><audio id="clAud" autoplay playsinline></audio>';"""
    if old_markup not in chat:
        raise SystemExit("Markup anchor clBuild tidak ditemukan pada www/chat.html")
    chat = chat.replace(old_markup, new_markup, 1)
    clbuild_pos = chat.index("function clBuild(){")
    append_anchor = "  document.body.appendChild(d);"
    append_pos = chat.index(append_anchor, clbuild_pos)
    append_end = append_pos + len(append_anchor)
    handlers = """
  $('clMinimize').onclick=clMinimize;
  $('clRestore').onclick=clRestore;
  $('clMiniMeta').onclick=function(){if(d.dataset.clDragged==='1'){d.dataset.clDragged='0';return}clRestore()};
  $('clEndMini').onclick=function(){if(CL)endCall(CL.st==='ring'&&CL.dir==='out'?'cancel':'done')};
  // Touch-safe drag handler is installed by the Android WebView compatibility block.
"""
    chat = chat[:append_end] + handlers + chat[append_end:]


# Final Android WebView geometry override: append at the end of the style
# so any older snapshot rules cannot override these dimensions/position.
android_css = r"""
/* Restore the full-screen call layout even if legacy APK snapshot CSS leaks in. */
#cl:not(.minimized){position:fixed!important;inset:0!important;z-index:2147482000!important;width:auto!important;height:auto!important;min-height:0!important;max-width:none!important;margin:0!important;padding:calc(54px + env(safe-area-inset-top,0px)) 24px calc(46px + env(safe-area-inset-bottom,0px))!important;display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:space-between!important;overflow:hidden!important;box-sizing:border-box!important;color:#fff!important;background:radial-gradient(120% 70% at 50% 0%,#0f3a27 0%,#08170f 55%,#030806 100%)!important;border:0!important;border-radius:0!important;box-shadow:none!important}
#cl:not(.minimized) .cl-top{width:100%!important;flex:none!important;display:flex!important;align-items:center!important;justify-content:space-between!important;background:transparent!important}
#cl:not(.minimized) .cl-mid{width:100%!important;flex:1 1 auto!important;min-height:0!important;display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:center!important;gap:14px!important;text-align:center!important;background:transparent!important;background-image:none!important}
#cl:not(.minimized) .cl-av{position:relative!important;display:grid!important;place-items:center!important;flex:none!important;width:132px!important;height:132px!important;min-width:132px!important;min-height:132px!important;max-width:132px!important;max-height:132px!important;border-radius:50%!important;overflow:hidden!important;background:linear-gradient(135deg,#22d36a,#0e9f6e)!important;box-shadow:0 0 0 0 rgba(34,211,106,.5)!important}
#cl:not(.minimized) .cl-av img{position:static!important;display:block!important;width:100%!important;height:100%!important;max-width:none!important;max-height:none!important;min-width:0!important;min-height:0!important;object-fit:cover!important;border:0!important;border-radius:0!important;transform:none!important}
#cl:not(.minimized) .cl-nm{flex:none!important;max-width:80vw!important;color:#fff!important;font:800 28px/1.15 system-ui,sans-serif!important;text-align:center!important}
#cl:not(.minimized) .cl-sub{flex:none!important;color:rgba(255,255,255,.65)!important;text-align:center!important}
#cl:not(.minimized) .cl-bot{width:100%!important;flex:none!important;display:flex!important;align-items:flex-end!important;justify-content:center!important;gap:26px!important;background:transparent!important}
#cl.minimized{position:fixed!important;inset:auto;left:10px;top:calc(68px + env(safe-area-inset-top,0px));right:auto;bottom:auto;width:210px;max-width:calc(100vw - 20px);height:52px;min-height:52px;padding:5px 7px;display:flex;flex-direction:row;align-items:center;justify-content:space-between;gap:5px;box-sizing:border-box;border:1px solid rgba(255,255,255,.16);border-radius:16px;background:rgba(7,25,16,.98);box-shadow:0 8px 24px rgba(0,0,0,.4);z-index:2147483000}
#cl.minimized .cl-mid,#cl.minimized .cl-bot{display:none!important}
#cl.minimized .cl-top{height:100%;width:100%;display:flex;align-items:center;gap:5px;min-width:0}
#cl.minimized .cl-top-state,#cl.minimized .cl-minimize{display:none!important}
#cl.minimized .cl-mini-meta,#cl.minimized .cl-min-actions{display:flex;align-items:center}
#cl.minimized .cl-mini-meta{gap:6px;cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none;min-width:0}
#cl.minimized .cl-mini-av{width:30px;height:30px}
#cl.minimized .cl-mini-copy{min-width:0;max-width:86px}
#cl.minimized .cl-mini-copy b{font-size:11px;max-width:86px}
#cl.minimized .cl-mini-copy small{font-size:9px}
#cl.minimized .cl-min-actions{gap:4px;flex:none}
#cl.minimized .cl-end-mini{width:28px;height:28px}
#cl.minimized .cl-end-mini svg{width:14px;height:14px}
#cl.minimized .cl-restore{width:28px;height:28px;border-radius:9px}
"""
if "Android WebView final geometry override" not in chat:
    if "</style>" not in chat:
        raise SystemExit("Penutup style tidak ditemukan pada www/chat.html")
    chat = chat.replace("</style>", android_css + "\n/* Android WebView final geometry override */\n</style>", 1)

# Always patch the APK's bundled chat snapshot, even when the ZIP already
# contains the old markup and therefore skips the first-time handler installer.
if "Android WebView: native touch events" not in chat:
    start = chat.find("  // Drag the compact call pill")
    if start >= 0:
        end_marker = "  })();"
        end = chat.find(end_marker, start)
        if end < 0:
            raise SystemExit("Blok drag lama tidak lengkap di www/chat.html")
        end += len(end_marker)
        chat = chat[:start] + "  // Android WebView: native touch events, without pointer capture.\n  (function(){\n    var meta=$('clMiniMeta'),drag=null;\n    function place(x,y){\n      var maxX=Math.max(0,window.innerWidth-d.offsetWidth),maxY=Math.max(0,window.innerHeight-d.offsetHeight);\n      d.style.left=Math.max(0,Math.min(maxX,x))+'px';\n      d.style.top=Math.max(0,Math.min(maxY,y))+'px';\n      d.style.right='auto';d.style.bottom='auto';\n    }\n    meta.style.touchAction='none';\n    meta.onclick=function(e){e.preventDefault();e.stopPropagation()};\n    meta.addEventListener('touchstart',function(e){\n      if(!d.classList.contains('minimized')||!e.touches||!e.touches.length)return;\n      var t=e.touches[0],r=d.getBoundingClientRect();\n      drag={x:t.clientX,y:t.clientY,left:r.left,top:r.top,moved:false};\n    },{passive:true});\n    meta.addEventListener('touchmove',function(e){\n      if(!drag||!e.touches||!e.touches.length)return;\n      var t=e.touches[0],dx=t.clientX-drag.x,dy=t.clientY-drag.y;\n      if(!drag.moved&&Math.hypot(dx,dy)<6)return;\n      drag.moved=true;e.preventDefault();place(drag.left+dx,drag.top+dy);\n    },{passive:false});\n    meta.addEventListener('touchend',function(){\n      if(!drag)return;var moved=drag.moved;drag=null;\n      if(moved)d.dataset.clDragged='1';else clRestore();\n    });\n    meta.addEventListener('touchcancel',function(){drag=null});\n    meta.addEventListener('mousedown',function(e){\n      if(!d.classList.contains('minimized'))return;\n      var r=d.getBoundingClientRect();drag={x:e.clientX,y:e.clientY,left:r.left,top:r.top,moved:false};e.preventDefault();\n    });\n    window.addEventListener('mousemove',function(e){\n      if(!drag||!('buttons' in e)||!e.buttons)return;\n      var dx=e.clientX-drag.x,dy=e.clientY-drag.y;\n      if(!drag.moved&&Math.hypot(dx,dy)<4)return;\n      drag.moved=true;place(drag.left+dx,drag.top+dy);\n    });\n    window.addEventListener('mouseup',function(){\n      if(!drag)return;var moved=drag.moved;drag=null;\n      if(moved)d.dataset.clDragged='1';else clRestore();\n    });\n  })();" + chat[end:]
    else:
        append_anchor = "  document.body.appendChild(d);"
        if append_anchor not in chat:
            raise SystemExit("Titik pemasangan drag tidak ditemukan di www/chat.html")
        drag_handlers = "  // Android WebView: native touch events, without pointer capture.\n  (function(){\n    var meta=$('clMiniMeta'),drag=null;\n    function place(x,y){\n      var maxX=Math.max(0,window.innerWidth-d.offsetWidth),maxY=Math.max(0,window.innerHeight-d.offsetHeight);\n      d.style.left=Math.max(0,Math.min(maxX,x))+'px';\n      d.style.top=Math.max(0,Math.min(maxY,y))+'px';\n      d.style.right='auto';d.style.bottom='auto';\n    }\n    meta.style.touchAction='none';\n    meta.onclick=function(e){e.preventDefault();e.stopPropagation()};\n    meta.addEventListener('touchstart',function(e){\n      if(!d.classList.contains('minimized')||!e.touches||!e.touches.length)return;\n      var t=e.touches[0],r=d.getBoundingClientRect();\n      drag={x:t.clientX,y:t.clientY,left:r.left,top:r.top,moved:false};\n    },{passive:true});\n    meta.addEventListener('touchmove',function(e){\n      if(!drag||!e.touches||!e.touches.length)return;\n      var t=e.touches[0],dx=t.clientX-drag.x,dy=t.clientY-drag.y;\n      if(!drag.moved&&Math.hypot(dx,dy)<6)return;\n      drag.moved=true;e.preventDefault();place(drag.left+dx,drag.top+dy);\n    },{passive:false});\n    meta.addEventListener('touchend',function(){\n      if(!drag)return;var moved=drag.moved;drag=null;\n      if(moved)d.dataset.clDragged='1';else clRestore();\n    });\n    meta.addEventListener('touchcancel',function(){drag=null});\n    meta.addEventListener('mousedown',function(e){\n      if(!d.classList.contains('minimized'))return;\n      var r=d.getBoundingClientRect();drag={x:e.clientX,y:e.clientY,left:r.left,top:r.top,moved:false};e.preventDefault();\n    });\n    window.addEventListener('mousemove',function(e){\n      if(!drag||!('buttons' in e)||!e.buttons)return;\n      var dx=e.clientX-drag.x,dy=e.clientY-drag.y;\n      if(!drag.moved&&Math.hypot(dx,dy)<4)return;\n      drag.moved=true;place(drag.left+dx,drag.top+dy);\n    });\n    window.addEventListener('mouseup',function(){\n      if(!drag)return;var moved=drag.moved;drag=null;\n      if(moved)d.dataset.clDragged='1';else clRestore();\n    });\n  })();"
        chat = chat.replace(append_anchor, append_anchor + "\n" + drag_handlers, 1)
    chat = chat.replace("$('clMiniMeta').onclick=function(){if(d.dataset.clDragged==='1'){d.dataset.clDragged='0';return}clRestore()};",
                        "$('clMiniMeta').onclick=function(e){e.preventDefault();e.stopPropagation()};", 1)

if "$('clMiniNm').textContent" not in chat:
    paint_anchor = "  $('clSub').textContent=c.st==='live'?fmtD((Date.now()-c.t0)/1000):'';"
    if paint_anchor not in chat:
        raise SystemExit("clPaint timer anchor tidak ditemukan pada www/chat.html")
    paint_extra = """
  $('clMiniNm').textContent=c.peer.name;
  $('clMiniSub').textContent=c.st==='live'?fmtD((Date.now()-c.t0)/1000):$('clSt').textContent;
  var mav=$('clMiniAv');mav.innerHTML='';setAv(mav,c.peer.name,c.peer.av);
  d.classList.toggle('minimized',!!c.minimized);"""
    chat = chat.replace(paint_anchor, paint_anchor + paint_extra, 1)

old_show = "function clShow(v){clBuild();$('cl').hidden=!v;if(v)tell({open:true});else tellOpen()}"
new_show = "function clShow(v){clBuild();$('cl').hidden=!v;if(v){$('cl').classList.remove('minimized');if(CL)CL.minimized=false;tell({open:true})}else tellOpen()}"
if old_show in chat:
    chat = chat.replace(old_show, new_show, 1)
if "function clMinimize()" not in chat:
    show_anchor = new_show if new_show in chat else old_show
    if show_anchor not in chat:
        raise SystemExit("clShow anchor tidak ditemukan pada www/chat.html")
    helpers = """
function clMinimize(){if(!CL)return;clBuild();CL.minimized=true;$('cl').classList.add('minimized')}
function clRestore(){if(!CL)return;CL.minimized=false;$('cl').classList.remove('minimized')}
window.lnCallBack=function(){if(!CL)return false;clMinimize();return true};
"""
    chat = chat.replace(show_anchor, show_anchor + helpers, 1)
elif "window.lnCallBack" not in chat:
    restore_anchor = "function clRestore(){if(!CL)return;CL.minimized=false;$('cl').classList.remove('minimized')}"
    if restore_anchor not in chat:
        raise SystemExit("clRestore anchor tidak ditemukan untuk Back handler")
    chat = chat.replace(restore_anchor, restore_anchor + "\nwindow.lnCallBack=function(){if(!CL)return false;clMinimize();return true};", 1)

old_tick = "function clTick(){if(CL&&CL.st==='live')$('clSub').textContent=fmtD((Date.now()-CL.t0)/1000)}"
new_tick = "function clTick(){if(CL&&CL.st==='live'){var t=fmtD((Date.now()-CL.t0)/1000);$('clSub').textContent=t;$('clMiniSub').textContent=t}}"
if old_tick in chat:
    chat = chat.replace(old_tick, new_tick, 1)

chat_path.write_text(chat, encoding="utf-8")
print("patch-call: mini-call UI dipasang langsung ke www/chat.html dan Android Back diarahkan ke iframe.")

print("patch-call: file Java + apply-call.py siap.")
