#!/usr/bin/env python3
"""LNMusic APK: (1) timer notifikasi telepon sama dengan timer di layar call, (2) call lebih tahan putus
saat aplikasi dibuka ke aplikasi lain.

1) Timer notifikasi
   Sebelumnya notifikasi native memulai stopwatch saat layanan telepon dinyalakan (penelepon: saat mulai
   menelepon, jadi ikut menghitung waktu berdering), sedangkan timer di layar call mulai saat suara benar-benar
   tersambung. Sekarang:
     - sebelum tersambung notifikasi berbunyi "Memanggil..." / "Menyambungkan..." tanpa stopwatch,
     - begitu tersambung stopwatch notifikasi dimulai tepat dari detik yang sama dengan timer di layar call.

2) Call sering putus saat di background
   Penyebab di kode lama: kalau jaringan berkedip (Wi-Fi <-> data, layar mati, app lain di depan) hanya PENELEPON
   yang boleh menyambung ulang ICE, hanya satu kali, dan call langsung diakhiri paksa setelah 15-20 detik;
   sambung ulang itu lewat JavaScript + Supabase yang diperlambat Android saat app di latar.
   Perubahan:
     - penerima call juga bisa meminta penelepon menyambung ulang (sinyal 'rst'),
     - sambung ulang dicoba berulang tiap 8 detik (sampai 4 kali 'failed') dan dipicu juga saat internet kembali
       online / app kembali ke depan,
     - batas waktu sebelum call diakhiri paksa diperpanjang jadi 45 detik (disconnected) / 40 detik (failed),
     - LnCallService memegang Wi-Fi lock selama call supaya Wi-Fi tidak tidur saat layar mati.

3) Notifikasi call "nyangkut" padahal layar call di app sudah hilang
   Layanan telepon (notifikasi + mikrofon native) hidup terpisah dari halaman chat. Kalau halaman chat ter-reset
   (WebView dimuat ulang / dimatikan sistem) tanpa sempat mengakhiri call, notifikasi tetap berjalan dan suara
   native bisa tetap hidup tanpa ada layar yang mengendalikannya. Sekarang:
     - begitu halaman chat muncul / app kembali ke depan dan tidak ada call, layanan yatim dimatikan otomatis,
     - saat LnCallService berhenti (termasuk tombol Akhiri di notifikasi) telepon suara native ikut ditutup.

Yang diubah (hanya salinan di dalam APK):
  android/.../LnCallService.java, LnCallPlugin.java, LnVoicePlugin.java (bila ada), www/chat.html
Jalankan di folder project SETELAH patch-mutefx.py dan SEBELUM minify:
    python3 ../patch-callfix.py .
Aman dijalankan berulang.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
java_dir = root / "android/app/src/main/java/com/lnmusic/app"
chat = root / "www" / "chat.html"
TAG = "// LN-CALLFIX"


def die(msg):
    print("::error::patch-callfix: " + msg)
    raise SystemExit(1)


def swap(text, old, new, label, count=1):
    n = text.count(old)
    if n != count:
        die("%s: pola ditemukan %d kali (harusnya %d); kode berubah, patch dibatalkan" % (label, n, count))
    return text.replace(old, new)


# ============================================================ Java
svc_p = java_dir / "LnCallService.java"
pl_p = java_dir / "LnCallPlugin.java"
if not svc_p.exists() or not pl_p.exists():
    die("LnCallService/LnCallPlugin.java tidak ditemukan (jalankan setelah apply-call.py)")

svc = svc_p.read_text(encoding="utf-8")
if TAG in svc:
    print("patch-callfix: LnCallService sudah dipatch, dilewati")
else:
    # stopwatch notifikasi bisa diberi waktu mulai ('when') dari JS
    svc = swap(svc, "  void setStatus(final String text, final boolean chrono) {\n",
               "  void setStatus(final String text, final boolean chrono) { setStatus(text, chrono, 0L); }\n\n"
               "  " + TAG + ": 'when' = waktu mulai stopwatch (ms epoch), 0 = sekarang\n"
               "  void setStatus(final String text, final boolean chrono, final long when) {\n", "LnCallService.setStatus")
    svc = swap(svc, ".setUsesChronometer(chrono).setShowWhen(chrono).setWhen(System.currentTimeMillis());",
               ".setUsesChronometer(chrono).setShowWhen(chrono).setWhen(when > 0 ? when : System.currentTimeMillis());",
               "LnCallService.setWhen")
    # Wi-Fi lock selama call
    svc = swap(svc, "  private boolean spk = false, started = false;\n",
               "  private boolean spk = false, started = false;\n"
               "  private android.net.wifi.WifiManager.WifiLock wifi;\n", "LnCallService.field")
    svc = swap(svc, "      cpu.acquire(4L * 60 * 60 * 1000);\n    } catch (Throwable t) { }\n",
               "      cpu.acquire(4L * 60 * 60 * 1000);\n    } catch (Throwable t) { }\n"
               "    try {   // Wi-Fi tetap aktif saat layar mati / app di latar\n"
               "      android.net.wifi.WifiManager wm = (android.net.wifi.WifiManager) c.getSystemService(Context.WIFI_SERVICE);\n"
               "      if (wm != null) {\n"
               "        wifi = wm.createWifiLock(Build.VERSION.SDK_INT >= 29\n"
               "            ? android.net.wifi.WifiManager.WIFI_MODE_FULL_LOW_LATENCY\n"
               "            : android.net.wifi.WifiManager.WIFI_MODE_FULL_HIGH_PERF, \"lnmusic:callwifi\");\n"
               "        wifi.setReferenceCounted(false);\n"
               "        wifi.acquire();\n"
               "      }\n"
               "    } catch (Throwable t) { }\n", "LnCallService.begin")
    svc = swap(svc, "    try { if (cpu != null && cpu.isHeld()) cpu.release(); } catch (Throwable t) { }\n",
               "    try { if (cpu != null && cpu.isHeld()) cpu.release(); } catch (Throwable t) { }\n"
               "    try { if (wifi != null && wifi.isHeld()) wifi.release(); } catch (Throwable t) { }\n", "LnCallService.cleanup")
    if (java_dir / "LnVoicePlugin.java").exists():
        svc = swap(svc, "    started = false;\n    inst = null;\n",
                   "    started = false;\n    inst = null;\n"
                   "    try { LnVoicePlugin.killAll(); } catch (Throwable t) { }   // telepon native jangan jadi 'zombie' tanpa layar call\n",
                   "LnCallService.killAll")
    svc_p.write_text(svc, encoding="utf-8")
    print("patch-callfix: LnCallService dipatch")

vo_p = java_dir / "LnVoicePlugin.java"
if vo_p.exists():
    vo = vo_p.read_text(encoding="utf-8")
    if "static void killAll()" in vo:
        print("patch-callfix: LnVoicePlugin sudah dipatch, dilewati")
    else:
        vo = swap(vo, "public class LnVoicePlugin extends Plugin {\n",
                  "public class LnVoicePlugin extends Plugin {\n"
                  "  static volatile LnVoicePlugin inst;\n"
                  "  @Override public void load() { inst = this; }\n"
                  "  /** Dipanggil LnCallService saat berhenti: tutup PeerConnection + mikrofon native bila masih ada. */\n"
                  "  static void killAll() { LnVoicePlugin p = inst; if (p != null) p.closeInternal(); }\n",
                  "LnVoicePlugin.hook")
        vo_p.write_text(vo, encoding="utf-8")
        print("patch-callfix: LnVoicePlugin dipatch")

pl = pl_p.read_text(encoding="utf-8")
if "call.getDouble(\"when\")" in pl:
    print("patch-callfix: LnCallPlugin sudah dipatch, dilewati")
else:
    pl = swap(pl, "    if (s != null && text != null && text.length() > 0) s.setStatus(text, chrono != null && chrono);\n",
              "    Double w = call.getDouble(\"when\");\n"
              "    if (s != null && text != null && text.length() > 0) s.setStatus(text, chrono != null && chrono, w == null ? 0L : (long) w.doubleValue());\n",
              "LnCallPlugin.setStatus")
    pl_p.write_text(pl, encoding="utf-8")
    print("patch-callfix: LnCallPlugin dipatch")

# ============================================================ chat.html
if not chat.exists():
    die("www/chat.html tidak ditemukan")
c = chat.read_text(encoding="utf-8")
if "/*LN-CALLFIX*/" in c:
    print("patch-callfix: chat.html sudah dipatch, dilewati")
    raise SystemExit(0)

KICK = ("/*LN-CALLFIX*/function lnKick(){var k=CL;if(!k||k.st!=='live'||!k.pc)return;var s=k.pc.connectionState;"
        "if(s==='connected'||s==='closed'||s==='new')return;if(k.dir==='out')reOffer(k.pc);else sigSend('rst',{})}\n"
        "function lnOrphan(){if(!native||CL)return;lnCall('stop')}   /* layanan call yatim: tidak ada call di halaman ini */\n"
        "setTimeout(lnOrphan,2500);\n"
        "addEventListener('online',function(){setTimeout(lnKick,300)});\n"
        "document.addEventListener('visibilitychange',function(){if(!document.hidden){setTimeout(lnKick,300);setTimeout(lnOrphan,500)}});\n")

SWAPS = [
    # --- notifikasi: sebelum tersambung tanpa stopwatch
    ("lnCall('start',{name:CL.peer.name,avatar:CL.peer.av||''})",
     "lnCall('start',{name:CL.peer.name,avatar:CL.peer.av||'',status:(CL.dir==='out'?'Memanggil…':'Menyambungkan…'),chrono:false})"),
    # --- notifikasi: stopwatch mulai tepat saat timer di layar call mulai
    ("CL.st='live';CL.t0=Date.now();clearTimeout(CL.tm);ringOff();",
     "CL.st='live';CL.t0=Date.now();clearTimeout(CL.tm);ringOff();"
     "try{lnCall('setStatus',{text:(String(CL.id).indexOf('vc')===0?'Video call berlangsung':'Panggilan suara berlangsung'),chrono:true,when:CL.t0})}catch(e){}"),
    # --- sambung ulang: berhasil tersambung -> hentikan percobaan & reset hitungan
    ("var was=CL.rc;CL.rc=false;CL.rn=0;clLive();",
     "var was=CL.rc;CL.rc=false;CL.rn=0;CL.rf=0;clearInterval(CL.ki);clLive();"),
    # --- sambung ulang: boleh gagal sampai 4 kali, bukan 1 kali
    ("      if(s==='failed'&&CL.rf)return endCall('fail');   // sudah pernah dicoba menyambung ulang\n      if(s==='failed')CL.rf=1;\n",
     "      CL.rf=CL.rf||0;if(s==='failed'&&CL.rf>=4)return endCall('fail');   // sudah 4x dicoba menyambung ulang\n      if(s==='failed')CL.rf++;\n"),
    # --- sambung ulang: penerima ikut meminta, dicoba berulang tiap 8 detik; batas akhir diperpanjang
    ("      clearTimeout(CL.dt);CL.dt=setTimeout(function(){if(CL&&CL.pc===pc&&pc.connectionState!=='connected')endCall('fail')},s==='failed'?15000:20000);\n",
     "      else setTimeout(function(){if(CL&&CL.pc===pc&&pc.connectionState!=='connected')sigSend('rst',{})},s==='failed'?0:2500);\n"
     "      clearInterval(CL.ki);CL.ki=setInterval(function(){var k=CL;if(!k||k.pc!==pc||pc.connectionState==='connected'||pc.connectionState==='closed'){clearInterval(k&&k.ki);return}"
     "if(k.dir==='out')reOffer(pc);else sigSend('rst',{})},8000);\n"
     "      clearTimeout(CL.dt);CL.dt=setTimeout(function(){if(CL&&CL.pc===pc&&pc.connectionState!=='connected')endCall('fail')},s==='failed'?40000:45000);\n"),
    # --- sinyal 'rst' (minta penelepon menyambung ulang)
    ("['ready','offer','answer','ice','end','decline','cam','mute'].forEach(",
     "['ready','offer','answer','ice','end','decline','cam','mute','rst'].forEach("),
    ("  else if(ev==='end')endCall(CL.st==='ring'&&CL.dir==='in'?'missed':'remote',true);\n}\n",
     "  else if(ev==='end')endCall(CL.st==='ring'&&CL.dir==='in'?'missed':'remote',true);\n"
     "  else if(ev==='rst'&&CL.dir==='out'&&CL.pc)reOffer(CL.pc);\n}\n"),
    # --- pemicu: internet kembali / app kembali ke depan
    ("function clTick(){", KICK + "function clTick(){"),
]

done = 0
for a, b in SWAPS:
    if c.count(a) == 1:
        c = c.replace(a, b, 1)
        done += 1
    else:
        print("::warning::patch-callfix: pola tidak ketemu / tidak unik (%d), dilewati: %s" % (c.count(a), a[:70].replace("\n", " ")))
if done == 0:
    die("tidak ada satu pun pola chat.html yang cocok; kode telepon di chat.html berubah")
chat.write_text(c, encoding="utf-8")
print("patch-callfix: chat.html dipatch (%d dari %d perubahan)" % (done, len(SWAPS)))
