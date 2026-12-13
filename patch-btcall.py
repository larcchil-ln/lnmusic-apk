#!/usr/bin/env python3
"""LNMusic APK: telepon chat ikut rutingan Bluetooth seperti di room.

Aturan baru (telepon suara, dan video call lewat jalur WebView):
  - Loudspeaker MATI + speaker/headphone Bluetooth (A2DP) tersambung
        -> suara lawan bicara keluar di speaker Bluetooth, mic tetap mic HP (mode audio NORMAL).
  - Loudspeaker NYALA
        -> suara keluar di speaker HP (seperti sebelumnya).
  - Headset kabel / USB tetap diprioritaskan. Tanpa speaker Bluetooth, perilaku lama tidak berubah
    (headset Bluetooth SCO / speaker telinga).
  - Selama rute Bluetooth aktif: layar tidak dimatikan sensor jarak, WebView yang memaksa mode
    komunikasi / speaker HP dikembalikan tiap 0,5 detik, dan kalau speaker dicabut otomatis kembali
    ke rute telepon biasa. Speaker tersambung/dicabut/ditukar di tengah panggilan ikut diperbarui.
  - Peredam gema software (AEC3) dipakai untuk telepon native saat ada speaker Bluetooth, karena
    peredam gema hardware tidak melihat suara yang keluar lewat Bluetooth (risiko lawan bicara
    mendengar dirinya sendiri).
  - Rutingan room tidak lagi berebut dengan telepon yang sedang berjalan.
  - (LN-BTVOICE) Suara lawan bicara di telepon native (WebRTC) dulu tetap keluar di speaker HP walau Bluetooth
    tersambung, karena AudioTrack memakai USAGE_VOICE_COMMUNICATION. Sekarang memakai USAGE_MEDIA saat ada
    speaker Bluetooth dan AudioTrack diarahkan eksplisit ke A2DP (loudspeaker nyala -> speaker HP).

Yang diubah (hanya salinan di dalam APK):
  android/.../LnCallService.java, LnCallPlugin.java, LnVoicePlugin.java

Jalankan di folder project SETELAH patch-voicenative.py dan SEBELUM minify:
    python3 ../patch-btcall.py .
Aman dijalankan berulang.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
java_dir = root / "android/app/src/main/java/com/lnmusic/app"
TAG = "// LN-BTROUTE"


def die(msg):
    print("::error::patch-btcall: " + msg)
    raise SystemExit(1)


def load(name):
    p = java_dir / name
    if not p.exists():
        die(name + " tidak ditemukan (jalankan setelah apply-call.py dan patch-voicenative.py)")
    return p, p.read_text(encoding="utf-8")


def swap(text, old, new, label, count=1):
    n = text.count(old)
    if n != count:
        die("%s: pola ditemukan %d kali (harusnya %d); kode berubah, patch dibatalkan" % (label, n, count))
    return text.replace(old, new)


# ------------------------------------------------------------------ LnCallService
svc_path, svc = load("LnCallService.java")
if TAG in svc:
    print("patch-btcall: LnCallService sudah dipatch, dilewati")
else:
    # 1) field + fungsi bantu
    FIELDS_OLD = "  private boolean spk = false, started = false;\n"
    FIELDS_NEW = FIELDS_OLD + r'''
  ''' + TAG + r''' : rutingan Bluetooth saat telepon
  // Loudspeaker mati + speaker Bluetooth (A2DP) -> suara ke Bluetooth, mic tetap mic HP (MODE_NORMAL).
  // Loudspeaker nyala -> speaker HP. Headset kabel/USB selalu didahulukan.
  static volatile boolean btA2dp = false;        // speaker A2DP terdeteksi selama panggilan (sticky, dicek saat mode NORMAL)
  private volatile boolean a2dpMode = false;     // rute Bluetooth sedang aktif
  private int a2dpMiss = 0;
  private Runnable enfRun;
  private android.media.AudioDeviceCallback devCb;

  private static boolean hasOut(AudioManager m, int type) {
    try {
      for (AudioDeviceInfo d : m.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) if (d.getType() == type) return true;
    } catch (Throwable t) { }
    return false;
  }

  /** Dipakai LnVoicePlugin: true bila ada speaker Bluetooth, supaya memakai peredam gema software. */
  static boolean wantSoftAec(Context c) {
    try {
      if (btA2dp) return true;
      AudioManager m = (AudioManager) c.getSystemService(Context.AUDIO_SERVICE);
      return m != null && hasOut(m, AudioDeviceInfo.TYPE_BLUETOOTH_A2DP);
    } catch (Throwable t) {
      return false;
    }
  }

  private boolean hasWired() {
    try {
      if (Build.VERSION.SDK_INT >= 31) {
        for (AudioDeviceInfo d : am.getAvailableCommunicationDevices()) {
          int t = d.getType();
          if (t == AudioDeviceInfo.TYPE_WIRED_HEADSET || t == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || t == AudioDeviceInfo.TYPE_USB_HEADSET) return true;
        }
        return false;
      }
    } catch (Throwable t) { }
    return hasOut(am, AudioDeviceInfo.TYPE_WIRED_HEADSET) || hasOut(am, AudioDeviceInfo.TYPE_WIRED_HEADPHONES)
        || hasOut(am, AudioDeviceInfo.TYPE_USB_HEADSET);
  }

  /** Tentukan rute audio dari: loudspeaker (spk), headset kabel, dan speaker Bluetooth. */
  @SuppressWarnings("deprecation")
  private void route() {
    routeInner();
    pushVoiceRoute();
  }

  /** Suara lawan bicara (WebRTC native) ikut rute yang dipilih: loudspeaker -> speaker HP, speaker Bluetooth -> A2DP. */
  private void pushVoiceRoute() {
    try { LnVoicePlugin.applyRoute(this, spk, a2dpMode); } catch (Throwable t) { }
  }

  @SuppressWarnings("deprecation")
  private synchronized void routeInner() {
    if (am == null) return;
    try {
      if (spk) {                                   // loudspeaker -> speaker HP
        stopEnforce();
        a2dpMode = false;
        am.setMode(AudioManager.MODE_IN_COMMUNICATION);
        if (Build.VERSION.SDK_INT >= 31) {
          for (AudioDeviceInfo d : am.getAvailableCommunicationDevices()) {
            if (d.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) { am.setCommunicationDevice(d); break; }
          }
        } else {
          am.setSpeakerphoneOn(true);
        }
        return;
      }
      if (hasOut(am, AudioDeviceInfo.TYPE_BLUETOOTH_A2DP)) btA2dp = true;
      if (btA2dp && !hasWired()) {                 // loudspeaker mati + speaker Bluetooth
        a2dpMode = true;
        a2dpMiss = 0;
        if (Build.VERSION.SDK_INT >= 31) am.clearCommunicationDevice(); else am.setSpeakerphoneOn(false);
        am.setMode(AudioManager.MODE_NORMAL);
        startEnforce();
        return;
      }
      stopEnforce();                               // cara lama: headset kabel / Bluetooth SCO / speaker telinga
      a2dpMode = false;
      am.setMode(AudioManager.MODE_IN_COMMUNICATION);
      if (Build.VERSION.SDK_INT >= 31) {
        List<AudioDeviceInfo> ds = am.getAvailableCommunicationDevices();
        int[] pref = { AudioDeviceInfo.TYPE_BLUETOOTH_SCO, AudioDeviceInfo.TYPE_WIRED_HEADSET,
                       AudioDeviceInfo.TYPE_WIRED_HEADPHONES, AudioDeviceInfo.TYPE_USB_HEADSET,
                       AudioDeviceInfo.TYPE_BUILTIN_EARPIECE };
        AudioDeviceInfo pick = null;
        for (int ty : pref) {
          for (AudioDeviceInfo d : ds) if (d.getType() == ty) { pick = d; break; }
          if (pick != null) break;
        }
        if (pick != null) am.setCommunicationDevice(pick);
      } else {
        am.setSpeakerphoneOn(false);
      }
    } catch (Throwable t) { }
  }

  /** Selama rute Bluetooth aktif: kembalikan mode NORMAL bila WebView menggantinya; deteksi speaker dicabut. */
  private void startEnforce() {
    if (enfRun != null) return;
    enfRun = new Runnable() {
      @SuppressWarnings("deprecation")
      public void run() {
        if (!started || !a2dpMode) { enfRun = null; return; }
        try {
          if (am.getMode() != AudioManager.MODE_NORMAL) am.setMode(AudioManager.MODE_NORMAL);
          pushVoiceRoute();
          if (Build.VERSION.SDK_INT >= 31) {
            AudioDeviceInfo cd = am.getCommunicationDevice();
            if (cd != null && cd.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) am.clearCommunicationDevice();
          } else if (am.isSpeakerphoneOn()) {
            am.setSpeakerphoneOn(false);
          }
          if (am.getMode() == AudioManager.MODE_NORMAL && !hasOut(am, AudioDeviceInfo.TYPE_BLUETOOTH_A2DP)) {
            if (++a2dpMiss >= 2) {                 // speaker Bluetooth benar-benar hilang -> rute telepon biasa
              a2dpMiss = 0;
              btA2dp = false;
              enfRun = null;
              route();
              updateProx();
              return;
            }
          } else {
            a2dpMiss = 0;
          }
        } catch (Throwable t) { }
        h.postDelayed(this, 500);
      }
    };
    h.postDelayed(enfRun, 500);
  }

  private void stopEnforce() {
    Runnable r = enfRun;
    enfRun = null;
    if (r != null) h.removeCallbacks(r);
  }

  /** Speaker Bluetooth / headset kabel dipasang atau dicabut di tengah panggilan -> rute ditentukan ulang. */
  private void watchDevices() {
    if (Build.VERSION.SDK_INT < 23 || am == null || devCb != null) return;
    try {
      devCb = new android.media.AudioDeviceCallback() {
        @Override public void onAudioDevicesAdded(AudioDeviceInfo[] ds) {
          boolean hit = false;
          for (AudioDeviceInfo d : ds) {
            int t = d.getType();
            if (t == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP) { btA2dp = true; hit = true; }
            else if (t == AudioDeviceInfo.TYPE_WIRED_HEADSET || t == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || t == AudioDeviceInfo.TYPE_USB_HEADSET) hit = true;
          }
          if (hit && started) { route(); updateProx(); }
        }
        @Override public void onAudioDevicesRemoved(AudioDeviceInfo[] ds) {
          boolean hit = false;
          for (AudioDeviceInfo d : ds) {
            int t = d.getType();
            if (t == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP && a2dpMode) { btA2dp = false; hit = true; }   // hanya saat mode NORMAL daftar perangkat bisa dipercaya
            else if (t == AudioDeviceInfo.TYPE_WIRED_HEADSET || t == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || t == AudioDeviceInfo.TYPE_USB_HEADSET) hit = true;
          }
          if (hit && started) { route(); updateProx(); }
        }
      };
      am.registerAudioDeviceCallback(devCb, h);
    } catch (Throwable t) { devCb = null; }
  }

  private void stopBtRoute() {
    stopEnforce();
    a2dpMode = false;
    btA2dp = false;
    try { if (devCb != null && am != null) am.unregisterAudioDeviceCallback(devCb); } catch (Throwable t) { }
    devCb = null;
  }
'''
    svc = swap(svc, FIELDS_OLD, FIELDS_NEW, "LnCallService field")

    # 2) begin(): cek speaker Bluetooth SEBELUM mode komunikasi menyala, lalu pantau perangkat
    BEGIN_OLD = ("    try {\n      requestFocus();\n      am.setMode(AudioManager.MODE_IN_COMMUNICATION);\n    } catch (Throwable t) { }\n"
                 "    setSpeaker(false);   // default: speaker telinga, seperti telepon biasa\n    return true;\n")
    BEGIN_NEW = ("    try { btA2dp = hasOut(am, AudioDeviceInfo.TYPE_BLUETOOTH_A2DP); } catch (Throwable t) { }   // cek sebelum mode komunikasi menyala\n"
                 "    try {\n      requestFocus();\n      am.setMode(AudioManager.MODE_IN_COMMUNICATION);\n    } catch (Throwable t) { }\n"
                 "    setSpeaker(false);   // default: speaker telinga / speaker Bluetooth bila tersambung\n"
                 "    watchDevices();\n    return true;\n")
    svc = swap(svc, BEGIN_OLD, BEGIN_NEW, "LnCallService.begin")

    # 3) setSpeaker(): ganti seluruh isi dengan route()
    a = svc.find("  /** on=true: speaker keras.")
    b = svc.find("  /** Layar mati otomatis saat HP ditempel ke telinga")
    if a < 0 or b < 0 or b < a or svc.count("  /** on=true: speaker keras.") != 1 or svc.count("  /** Layar mati otomatis saat HP ditempel ke telinga") != 1:
        die("LnCallService.setSpeaker: penanda blok tidak ditemukan / berubah")
    SET_NEW = ('''  /** on=true: loudspeaker (speaker HP). on=false: speaker Bluetooth bila tersambung, kalau tidak headset / speaker telinga. */
  void setSpeaker(boolean on) {
    spk = on;
    route();
    updateProx();
  }

''')
    svc = svc[:a] + SET_NEW + svc[b:]

    # 4) sensor jarak: jangan matikan layar saat suara ke speaker Bluetooth
    svc = swap(svc, "if (!spk && started && pm.isWakeLockLevelSupported(",
               "if (!spk && !a2dpMode && started && pm.isWakeLockLevelSupported(", "LnCallService.updateProx")

    # 5) cleanup(): hentikan pemantau
    svc = swap(svc, "    started = false;\n    inst = null;\n",
               "    started = false;\n    inst = null;\n    stopBtRoute();\n", "LnCallService.cleanup")

    svc_path.write_text(svc, encoding="utf-8")
    print("patch-btcall: LnCallService dipatch")

# ------------------------------------------------------------------ LnCallPlugin (rutingan room jangan berebut)
pl_path, pl = load("LnCallPlugin.java")
if "LnCallService.inst == null) am.setMode" in pl or "a2dpMode && LnCallService.inst == null" in pl:
    print("patch-btcall: LnCallPlugin sudah dipatch, dilewati")
else:
    pl = swap(pl, "if (roomOn && a2dpMode && mode != AudioManager.MODE_NORMAL) am.setMode(AudioManager.MODE_NORMAL);",
              "if (roomOn && a2dpMode && LnCallService.inst == null && mode != AudioManager.MODE_NORMAL) am.setMode(AudioManager.MODE_NORMAL);",
              "LnCallPlugin.modeLn")
    pl = swap(pl, "                  if (roomOn && a2dpMode) {\n",
              "                  if (roomOn && a2dpMode && LnCallService.inst == null) {\n", "LnCallPlugin.enforcer")
    pl = swap(pl, "try { if (roomOn) routeRoom(am); }", "try { if (roomOn && LnCallService.inst == null) routeRoom(am); }",
              "LnCallPlugin.devCb", count=2)
    pl_path.write_text(pl, encoding="utf-8")
    print("patch-btcall: LnCallPlugin dipatch (rutingan room mengalah saat telepon aktif)")

# ------------------------------------------------------------------ LnVoicePlugin (AEC software + suara ke speaker Bluetooth)
vo_path, vo = load("LnVoicePlugin.java")
if "wantSoftAec" in vo:
    print("patch-btcall: LnVoicePlugin AEC sudah dipatch, dilewati")
else:
    vo = swap(vo, ".setUseHardwareAcousticEchoCanceler(true)",
              ".setUseHardwareAcousticEchoCanceler(!LnCallService.wantSoftAec(ctx))", "LnVoicePlugin.aec")
    print("patch-btcall: LnVoicePlugin dipatch (AEC software saat ada speaker Bluetooth)")

if "LN-BTVOICE" in vo:
    print("patch-btcall: LnVoicePlugin rute suara sudah dipatch, dilewati")
else:
    # Penyebab suara lawan bicara tetap di speaker HP: AudioTrack WebRTC memakai USAGE_VOICE_COMMUNICATION,
    # dan Android tidak mengirim usage itu ke speaker Bluetooth A2DP walau mode audio sudah NORMAL.
    # Perbaikan: pakai USAGE_MEDIA bila ada speaker Bluetooth, lalu arahkan AudioTrack secara eksplisit
    # (loudspeaker -> speaker HP, selain itu -> perangkat A2DP). Mikrofon tidak disentuh (tetap mic HP).
    HELPERS = r'''  // LN-BTVOICE : suara lawan bicara ikut speaker Bluetooth, mic tetap mic HP
  static volatile JavaAudioDeviceModule curAdm;
  private static JavaAudioDeviceModule cachedFor;
  private static android.media.AudioTrack cachedTrack;

  static android.media.AudioAttributes btAttrs(Context c) {
    boolean media = false;
    try { media = LnCallService.wantSoftAec(c); } catch (Throwable t) { }
    return new android.media.AudioAttributes.Builder()
        .setUsage(media ? android.media.AudioAttributes.USAGE_MEDIA : android.media.AudioAttributes.USAGE_VOICE_COMMUNICATION)
        .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SPEECH)
        .build();
  }

  /** AudioTrack milik WebRTC dicari lewat tipe field (tahan terhadap minify). Null bila belum diputar. */
  private static synchronized android.media.AudioTrack findTrack() {
    JavaAudioDeviceModule m = curAdm;
    if (m == null) { cachedFor = null; cachedTrack = null; return null; }
    if (cachedFor == m && cachedTrack != null && cachedTrack.getState() == android.media.AudioTrack.STATE_INITIALIZED) return cachedTrack;
    cachedFor = m;
    cachedTrack = null;
    try {
      for (java.lang.reflect.Field f : m.getClass().getDeclaredFields()) {
        if (f.getType().isPrimitive() || java.lang.reflect.Modifier.isStatic(f.getModifiers())) continue;
        f.setAccessible(true);
        Object o = f.get(m);
        if (o == null) continue;
        for (java.lang.reflect.Field g : o.getClass().getDeclaredFields()) {
          if (g.getType() != android.media.AudioTrack.class) continue;
          g.setAccessible(true);
          Object t = g.get(o);
          if (t instanceof android.media.AudioTrack) { cachedTrack = (android.media.AudioTrack) t; return cachedTrack; }
        }
      }
    } catch (Throwable t) { }
    return null;
  }

  /** loud=true -> speaker HP; a2dp=true -> speaker Bluetooth; selain itu rute bawaan Android. */
  static void applyRoute(Context c, boolean loud, boolean a2dp) {
    if (android.os.Build.VERSION.SDK_INT < 23) return;
    try {
      android.media.AudioTrack at = findTrack();
      if (at == null) return;
      android.media.AudioManager am = (android.media.AudioManager) c.getSystemService(Context.AUDIO_SERVICE);
      int ty = loud ? android.media.AudioDeviceInfo.TYPE_BUILTIN_SPEAKER : (a2dp ? android.media.AudioDeviceInfo.TYPE_BLUETOOTH_A2DP : -1);
      android.media.AudioDeviceInfo want = null;
      if (ty >= 0 && am != null) {
        for (android.media.AudioDeviceInfo d : am.getDevices(android.media.AudioManager.GET_DEVICES_OUTPUTS)) {
          if (d.getType() == ty) { want = d; break; }
        }
      }
      android.media.AudioDeviceInfo cur = at.getPreferredDevice();
      boolean same = want == null ? cur == null : (cur != null && cur.getId() == want.getId());
      if (!same) at.setPreferredDevice(want);
    } catch (Throwable t) { }
  }

'''
    vo = swap(vo, "  private static synchronized void ensureInit(Context ctx) {",
              HELPERS + "  private static synchronized void ensureInit(Context ctx) {", "LnVoicePlugin.helpers")
    vo = swap(vo, ".setUseHardwareNoiseSuppressor(true)\n          .createAudioDeviceModule();",
              ".setUseHardwareNoiseSuppressor(true)\n          .setAudioAttributes(btAttrs(ctx))\n          .createAudioDeviceModule();\n      curAdm = adm;",
              "LnVoicePlugin.attrs")
    vo = swap(vo, "pc = null; track = null; src = null; factory = null; adm = null;",
              "pc = null; track = null; src = null; factory = null; adm = null; curAdm = null;", "LnVoicePlugin.close")
    print("patch-btcall: LnVoicePlugin dipatch (suara lawan bicara -> speaker Bluetooth, mic tetap HP)")
vo_path.write_text(vo, encoding="utf-8")

print("patch-btcall: selesai")
