#!/usr/bin/env python3
"""LNMusic APK: telepon SUARA 1:1 memakai WebRTC native (bukan WebView) supaya HP tidak cepat panas.

Sinyal tetap sama (Supabase broadcast di chat.html). Yang pindah ke native hanya PeerConnection,
mikrofon, dan pemutaran suara (Opus, pembatal gema/peredam bising hardware kalau HP mendukung).
Standar SDP/ICE tidak berubah, jadi tetap nyambung dengan lawan bicara di web / APK lama.

Aman bila gagal: kalau plugin tidak ada, izin mikrofon belum diberikan, atau library native tidak bisa
dimuat, chat.html otomatis memakai jalur WebView lama. Video call & panggilan grup TIDAK diubah.

Yang diubah (hanya salinan di dalam APK):
  1. android/.../LnVoicePlugin.java (plugin baru)
  2. MainActivity.java : registerPlugin(LnVoicePlugin.class)
  3. android/app/build.gradle : dependensi io.github.webrtc-sdk:android
  4. www/chat.html : micFor() mencoba native dulu; mkPeer() memakai "RTCPeerConnection tiruan" yang
     meneruskan ke plugin; tombol Bisukan ikut ke native.
  (Aturan ProGuard org.webrtc ada di build-apk.yml.)

Jalankan di folder project SETELAH `npx cap add android` dan patch-callcool.py, SEBELUM minify:
    python3 ../patch-voicenative.py .
Versi library bisa diganti lewat env LN_WEBRTC_VER (default 125.+).
Aman dijalankan berulang."""
import os
import pathlib
import re
import shutil
import sys

here = pathlib.Path(__file__).resolve().parent
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
java_dir = root / "android/app/src/main/java/com/lnmusic/app"
main_java = java_dir / "MainActivity.java"
gradle = root / "android/app/build.gradle"
chat = root / "www" / "chat.html"
WEBRTC = os.environ.get("LN_WEBRTC_VER", "125.+")


def die(msg):
    print("::error::patch-voicenative: " + msg)
    raise SystemExit(1)


# ---------- 1) plugin ----------
src = here / "voice" / "LnVoicePlugin.java"
if not src.exists():
    die("voice/LnVoicePlugin.java tidak ada di repo")
if not java_dir.exists():
    die("folder java app belum ada (jalankan setelah android-overlay/apply.py)")
shutil.copy(src, java_dir / "LnVoicePlugin.java")

# ---------- 2) MainActivity ----------
if not main_java.exists():
    die("MainActivity.java tidak ditemukan")
m = main_java.read_text(encoding="utf-8")
if "LnVoicePlugin" not in m:
    if "super.onCreate(savedInstanceState);" not in m:
        die("titik super.onCreate di MainActivity tidak ditemukan")
    m = m.replace("super.onCreate(savedInstanceState);",
                  "registerPlugin(LnVoicePlugin.class);\n    super.onCreate(savedInstanceState);", 1)
    main_java.write_text(m, encoding="utf-8")
    print("patch-voicenative: MainActivity dipatch")
else:
    print("patch-voicenative: MainActivity sudah dipatch, dilewati")

# ---------- 3) gradle ----------
if not gradle.exists():
    die("android/app/build.gradle tidak ada (jalankan setelah cap add android)")
g = gradle.read_text(encoding="utf-8")
if "webrtc-sdk" in g:
    print("patch-voicenative: gradle sudah berisi webrtc-sdk, dilewati")
else:
    dep = "dependencies {\n    implementation 'io.github.webrtc-sdk:android:%s'" % WEBRTC
    g2, n = re.subn(r"dependencies\s*\{", dep, g, count=1)
    if n != 1:
        die("blok dependencies di build.gradle tidak ditemukan")
    gradle.write_text(g2, encoding="utf-8")
    print("patch-voicenative: dependensi webrtc-sdk %s ditambahkan" % WEBRTC)

# ---------- 4) chat.html ----------
if not chat.exists():
    die("www/chat.html tidak ditemukan")
c = chat.read_text(encoding="utf-8")
if "nvNew(" in c:
    print("patch-voicenative: chat.html sudah dipatch, dilewati")
    raise SystemExit(0)

NV = r'''/* ---- telepon suara native (LnVoice): RTCPeerConnection tiruan yang meneruskan ke plugin ---- */
var NVS={active:true,getTracks:function(){return[]},getAudioTracks:function(){return[]},getVideoTracks:function(){return[]}};
function nvPlug(id){if(!native||/^vc[0g]/.test(String(id)))return null;var P=lnPlug('LnVoice');return P&&P.prepare&&P.create?P:null}
function nvCall(m,a){var P=lnPlug('LnVoice');if(!P||!P[m])return Promise.reject(new Error('nv:'+m));try{return Promise.resolve(P[m](a||{}))}catch(e){return Promise.reject(e)}}
function nvNew(ice){
  var P=lnPlug('LnVoice'),s={connectionState:'new',localDescription:null,onicecandidate:null,onconnectionstatechange:null,ontrack:null,_hs:[],_dead:false};
  function reg(ev,fn){try{var r=P.addListener(ev,fn);if(r&&r.then)r.then(function(h){if(s._dead){try{h.remove()}catch(e){}}else s._hs.push(h)}).catch(function(){})}catch(e){}}
  reg('nvice',function(d){if(s._dead||!d||!d.candidate)return;if(s.onicecandidate)s.onicecandidate({candidate:{candidate:d.candidate,sdpMid:d.sdpMid,sdpMLineIndex:d.sdpMLineIndex}})});
  reg('nvstate',function(d){if(s._dead||!d||!d.state)return;s.connectionState=d.state;if(s.onconnectionstatechange)s.onconnectionstatechange()});
  s._rdy=nvCall('create',{ice:ice||[]});
  s._rdy.catch(function(){if(!s._dead){s.connectionState='failed';if(s.onconnectionstatechange)s.onconnectionstatechange()}});
  s.createOffer=function(o){return s._rdy.then(function(){return nvCall('createOffer',{iceRestart:!!(o&&o.iceRestart)})})};
  s.createAnswer=function(){return s._rdy.then(function(){return nvCall('createAnswer')})};
  s.setLocalDescription=function(d){return s._rdy.then(function(){return nvCall('setLocal',{type:d.type,sdp:d.sdp})}).then(function(){s.localDescription={type:d.type,sdp:d.sdp}})};
  s.setRemoteDescription=function(d){return s._rdy.then(function(){return nvCall('setRemote',{type:d.type,sdp:d.sdp})}).then(function(){})};
  s.addIceCandidate=function(c){return s._rdy.then(function(){return nvCall('addIce',{candidate:(c&&c.candidate)||'',sdpMid:(c&&c.sdpMid)==null?'':c.sdpMid,sdpMLineIndex:(c&&c.sdpMLineIndex)==null?-1:c.sdpMLineIndex})}).then(function(){})};
  s.getStats=function(){return s._rdy.then(function(){return nvCall('getStats')}).then(function(r){var L=(r&&r.stats)||[];return {forEach:function(f){L.forEach(function(x){f(x)})}}})};
  s.close=function(){if(s._dead)return;s._dead=true;s.connectionState='closed';s._hs.forEach(function(h){try{h.remove()}catch(e){}});s._hs=[];s._rdy.catch(function(){}).then(function(){return nvCall('close')}).catch(function(){})};
  s.getSenders=function(){return[]};s.getTransceivers=function(){return[]};s.addTransceiver=function(){};s.addTrack=function(){};
  return s;
}
'''

MIC_OLD = "function micFor(id){\n  return getMic().then(function(s){"
MIC_NEW = ("function micFor(id){\n"
           "  var P=nvPlug(id);if(!P)return micWeb(id);\n"
           "  return Promise.resolve().then(function(){return P.prepare()}).then(function(r){\n"
           "    if(!r||!r.ok)throw new Error('nv');\n"
           "    if(CL&&CL.id===id){CL.nv=1;CL.stream=NVS}\n"
           "    return NVS;\n"
           "  }).catch(function(){return micWeb(id)});\n"
           "}\n"
           "function micWeb(id){\n  return getMic().then(function(s){")
PC_OLD = "var pc=new RTCPeerConnection({iceServers:ice,bundlePolicy:'max-bundle',iceCandidatePoolSize:2});CL.pc=pc;"
PC_NEW = "var pc=CL.nv?nvNew(ice):new RTCPeerConnection({iceServers:ice,bundlePolicy:'max-bundle',iceCandidatePoolSize:2});CL.pc=pc;"
MUTE_OLD = "CL.muted=!CL.muted;try{CL.stream&&CL.stream.getAudioTracks().forEach(function(x){x.enabled=!CL.muted})}catch(e){}clPaint()"
MUTE_NEW = "CL.muted=!CL.muted;try{CL.stream&&CL.stream.getAudioTracks().forEach(function(x){x.enabled=!CL.muted})}catch(e){}if(CL.nv)nvCall('setMute',{on:CL.muted}).catch(function(){});clPaint()"
ANCHOR = "async function mkPeer(offerer){"

for old in (MIC_OLD, PC_OLD, MUTE_OLD, ANCHOR):
    if c.count(old) != 1:
        die("kode telepon di chat.html berubah, patch dibatalkan (pola tidak unik / hilang): " + old[:60])
c = (c.replace(MIC_OLD, MIC_NEW, 1).replace(PC_OLD, PC_NEW, 1)
      .replace(MUTE_OLD, MUTE_NEW, 1).replace(ANCHOR, NV + ANCHOR, 1))
chat.write_text(c, encoding="utf-8")
print("patch-voicenative: chat.html dipatch (telepon suara -> native, cadangan WebView tetap ada)")
