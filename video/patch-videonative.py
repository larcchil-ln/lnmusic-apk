#!/usr/bin/env python3
"""LNMusic APK: VIDEO CALL 1:1 memakai WebRTC native + layar panggilan native (bukan WebView).

Melanjutkan patch-voicenative.py. Sinyal tetap sama (Supabase broadcast di chat.html: offer/answer/ice/cam/mute).
Yang pindah ke native: PeerConnection, mikrofon, kamera (Camera2), encoder/decoder hardware, dan layar video call
(video lawan, kamera sendiri kecil di pojok, tombol mic / kamera / balik kamera / speaker / akhiri).

TIDAK diubah (tetap versi web): video call grup (id 'vcg'), filter mulus, emote, tombol tambah orang.
Aman bila gagal: kalau plugin tidak ada, izin kamera/mikrofon belum diberikan, atau kamera tidak bisa dibuka,
chat.html otomatis memakai jalur WebView lama (izin akan diminta lewat jalur lama, panggilan berikutnya native).

Jalankan di folder project SETELAH patch-voicenative.py (dan patch-callfix / patch-mutefx), SEBELUM minify:
    python3 ../patch-videonative.py .
Aman dijalankan berulang.
"""
import pathlib
import shutil
import sys

here = pathlib.Path(__file__).resolve().parent
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
java_dir = root / "android/app/src/main/java/com/lnmusic/app"
main_java = java_dir / "MainActivity.java"
chat = root / "www" / "chat.html"


def die(msg):
    print("::error::patch-videonative: " + msg)
    raise SystemExit(1)


# ---------- 1) plugin ----------
src = here / "video" / "LnVideoPlugin.java"
if not src.exists():
    die("video/LnVideoPlugin.java tidak ada di repo")
if not java_dir.exists():
    die("folder java app belum ada (jalankan setelah android-overlay/apply.py)")
shutil.copy(src, java_dir / "LnVideoPlugin.java")

# ---------- 2) MainActivity ----------
if not main_java.exists():
    die("MainActivity.java tidak ditemukan")
m = main_java.read_text(encoding="utf-8")
if "LnVideoPlugin" not in m:
    if "super.onCreate(savedInstanceState);" not in m:
        die("titik super.onCreate di MainActivity tidak ditemukan")
    m = m.replace("super.onCreate(savedInstanceState);",
                  "registerPlugin(LnVideoPlugin.class);\n    super.onCreate(savedInstanceState);", 1)
    main_java.write_text(m, encoding="utf-8")
    print("patch-videonative: MainActivity dipatch")
else:
    print("patch-videonative: MainActivity sudah dipatch, dilewati")

# webrtc-sdk sudah ditambahkan patch-voicenative.py; pastikan ada
gradle = root / "android/app/build.gradle"
if gradle.exists() and "webrtc-sdk" not in gradle.read_text(encoding="utf-8"):
    die("dependensi webrtc-sdk belum ada: jalankan patch-voicenative.py lebih dulu")

# ---------- 3) chat.html ----------
if not chat.exists():
    die("www/chat.html tidak ditemukan")
c = chat.read_text(encoding="utf-8")
if "nvvUpAsk(" in c:
    print("patch-videonative: chat.html sudah dipatch, dilewati")
    raise SystemExit(0)

NVV = r'''/* ---- video call native (LnVideo): hanya 1:1 (id vc0). Grup (vcg) tetap WebView ---- */
var nvFace='user',nvvH=[];
function nvvOk(id){if(!native||!/^vc0/.test(String(id)))return false;var P=lnPlug('LnVideo');return !!(P&&P.prepare&&P.create&&P.update)}
function nvvCall(m,a){var P=lnPlug('LnVideo');if(!P||!P[m])return Promise.reject(new Error('nvv:'+m));try{return Promise.resolve(P[m](a||{}))}catch(e){return Promise.reject(e)}}
function nvvQ(m,a){nvvCall(m,a).catch(function(){})}
function nvvStream(){var s=new MediaStream(),ft={kind:'video',enabled:true,stop:function(){}};s.getVideoTracks=function(){return[ft]};s.getTracks=function(){return[ft]};return s}
function nvvWeb(id){return typeof micWeb==='function'?micWeb(id):getMic().then(function(s){if(CL&&CL.id===id)CL.stream=s;else{try{s.getTracks().forEach(function(x){x.stop()})}catch(e){}}return s})}
function nvvMic(id){
  var c=CL;
  return Promise.resolve(c&&c.pvP).catch(function(){}).then(function(){
    if(CL&&CL.id===id&&CL.pv){CL.pv.getTracks().forEach(function(x){x.stop()});CL.pv=null}   // kamera pratinjau web dilepas dulu
    return nvvCall('prepare',{name:(CL&&CL.peer&&CL.peer.name)||''});
  }).then(function(r){
    if(!r||!r.ok)throw new Error('nvv');
    if(!CL||CL.id!==id){nvvQ('close');return new MediaStream()}
    var s=nvvStream();nvFace='user';CL.nvv=1;CL.stream=s;CL.camOff=false;
    nvvListen(CL);
    try{clPaint()}catch(e){}
    return s;
  }).catch(function(){
    nvvQ('close');
    if(CL&&CL.id===id){CL.nvv=0;var d=$('cl');if(d)d.style.removeProperty('display')}
    return nvvWeb(id);
  });
}
function nvvListen(c){
  nvvUnlisten();var P=lnPlug('LnVideo');if(!P)return;
  function onAct(d){if(CL!==c||!c.nvv||!d)return;nvvAct(c,d.a)}
  try{var r=P.addListener('vvact',onAct);if(r&&r.then)r.then(function(h){nvvH.push(h)}).catch(function(){});else if(r)nvvH.push(r)}catch(e){}
}
function nvvUnlisten(){nvvH.splice(0).forEach(function(h){try{h.remove()}catch(e){}})}
function nvvAct(c,a){
  if(a==='mic'){c.muted=!c.muted;sigSend('mute',{m:c.muted});clPaint()}
  else if(a==='cam'){c.camOff=!c.camOff;sigSend('cam',{off:!!c.camOff,f:nvFace});clPaint()}
  else if(a==='flip'){nvvCall('flip').then(function(r){if(r&&r.face)nvFace=r.face;if(CL===c)sigSend('cam',{off:!!c.camOff,f:nvFace})}).catch(function(){toast('Tidak bisa ganti kamera')})}
  else if(a==='spk')toggleSpk();
  else if(a==='end')endCall(c.st==='ring'?'cancel':'done');
}
function nvvSub(c){return c.st==='ring'?(c.dir==='in'?'Panggilan video masuk':c.rg?'Berdering…':'Memanggil…'):c.rc?'Menyambungkan ulang…':c.st==='live'?'':'Menyambungkan…'}
function nvvPush(c){
  nvvQ('update',{nm:c.peer.name,sub:nvvSub(c),t0:c.st==='live'?c.t0:0,muted:!!c.muted,camOff:!!c.camOff,peerOff:!!c.peerOff,pm:!!c.pm,spk:!!c.spk});
  if(c.nvm!==!!c.muted){c.nvm=!!c.muted;nvvQ('setMute',{on:c.nvm})}
  if(c.nvc!==!!c.camOff){c.nvc=!!c.camOff;nvvQ('setCam',{off:c.nvc})}
}
/* RTCPeerConnection tiruan untuk video: meneruskan semuanya ke plugin LnVideo */
function nvvNew(ice){
  var P=lnPlug('LnVideo'),s={connectionState:'new',localDescription:null,onicecandidate:null,onconnectionstatechange:null,ontrack:null,_hs:[],_dead:false};
  function reg(ev,fn){try{var r=P.addListener(ev,fn);if(r&&r.then)r.then(function(h){if(s._dead){try{h.remove()}catch(e){}}else s._hs.push(h)}).catch(function(){})}catch(e){}}
  reg('vvice',function(d){if(s._dead||!d||!d.candidate)return;if(s.onicecandidate)s.onicecandidate({candidate:{candidate:d.candidate,sdpMid:d.sdpMid,sdpMLineIndex:d.sdpMLineIndex}})});
  reg('vvstate',function(d){if(s._dead||!d||!d.state)return;s.connectionState=d.state;if(s.onconnectionstatechange)s.onconnectionstatechange()});
  s._rdy=nvvCall('create',{ice:ice||[]});
  s._rdy.catch(function(){if(!s._dead){s.connectionState='failed';if(s.onconnectionstatechange)s.onconnectionstatechange()}});
  s.createOffer=function(o){return s._rdy.then(function(){return nvvCall('createOffer',{iceRestart:!!(o&&o.iceRestart)})})};
  s.createAnswer=function(){return s._rdy.then(function(){return nvvCall('createAnswer')})};
  s.setLocalDescription=function(d){return s._rdy.then(function(){return nvvCall('setLocal',{type:d.type,sdp:d.sdp})}).then(function(){s.localDescription={type:d.type,sdp:d.sdp}})};
  s.setRemoteDescription=function(d){return s._rdy.then(function(){return nvvCall('setRemote',{type:d.type,sdp:d.sdp})}).then(function(){})};
  s.addIceCandidate=function(x){return s._rdy.then(function(){return nvvCall('addIce',{candidate:(x&&x.candidate)||'',sdpMid:(x&&x.sdpMid)==null?'':x.sdpMid,sdpMLineIndex:(x&&x.sdpMLineIndex)==null?-1:x.sdpMLineIndex})}).then(function(){})};
  s.getStats=function(){return s._rdy.then(function(){return nvvCall('getStats')}).then(function(r){var L=(r&&r.stats)||[];return {forEach:function(f){L.forEach(function(x){f(x)})}}})};
  s.close=function(){if(s._dead)return;s._dead=true;s.connectionState='closed';s._hs.forEach(function(h){try{h.remove()}catch(e){}});s._hs=[];s._rdy.catch(function(){}).then(function(){return nvvCall('close')}).catch(function(){})};
  s.getSenders=function(){return[]};s.getReceivers=function(){return[]};s.getTransceivers=function(){return[]};
  s.addTransceiver=function(){};s.addTrack=function(){};s.addEventListener=function(){};s.removeEventListener=function(){};
  return s;
}
/* ---- beralih dari telepon suara ke video call (ala WhatsApp): ajakan -> kartu + notifikasi di lawan -> pindah ke layar video native ---- */
var nvUp=null,nvUpExp=null,nvUpBox=null,nvUpT=0;
var IVC='<svg viewBox="0 0 24 24"><rect x="2" y="6" width="13" height="12" rx="3.5"/><path d="M15 10.5l5.2-3a.8.8 0 0 1 1.2.7v9.6a.8.8 0 0 1-1.2.7L15 13.5z"/></svg>';
function nvvStatus(c){try{lnCall('setStatus',{text:'Panggilan suara berlangsung',chrono:true,when:c.t0})}catch(e){}}
function nvvUpAsk(){
  var c=CL;if(!c||c.st!=='live'||/^vc/.test(c.id)||c.vreq)return;
  c.vreq=Date.now();sigSend('vreq',{});toast('Mengajak '+c.peer.name+' video call…');
  setTimeout(function(){if(CL===c&&c.vreq)sigSend('vreq',{})},1500);   // broadcast tanpa ack: kirim sekali lagi
  c.vrt=setTimeout(function(){if(CL===c&&c.vreq){c.vreq=0;toast(c.peer.name+' tidak merespons');clPaint()}},30000);
  clPaint();
}
function nvvUpHide(){
  clearTimeout(nvUpT);
  if(nvUpBox){var b=nvUpBox;nvUpBox=null;b.classList.remove('show');setTimeout(function(){try{b.remove()}catch(e){}},400)}
  nvvQ('reqCancel');
}
function nvvUpPrompt(c){
  if(nvUpBox||(c.vdec&&Date.now()-c.vdec<5000))return;
  if(!document.getElementById('nvUpCss')){
    var st=document.createElement('style');st.id='nvUpCss';
    st.textContent='#nvUp{position:fixed;left:12px;right:12px;top:calc(12px + env(safe-area-inset-top,0px));z-index:2147483600;display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:22px;background:rgba(24,30,27,.93);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px);color:#fff;font-family:system-ui,sans-serif;box-shadow:0 12px 40px rgba(0,0,0,.45);transform:translateY(-150%);transition:transform .38s cubic-bezier(.2,.9,.3,1.1)}'+
      '#nvUp.show{transform:none}#nvUp .t{flex:1;min-width:0}#nvUp b{display:block;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#nvUp small{opacity:.75;font-size:12.5px}'+
      '#nvUp button{border:0;padding:0;width:46px;height:46px;flex:none;border-radius:50%;display:grid;place-items:center;color:#fff;cursor:pointer}#nvUp button:active{transform:scale(.92)}'+
      '#nvUp .no{background:#ef4444}#nvUp .no svg{transform:rotate(135deg)}#nvUp .ok{background:#22c55e}#nvUp svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}';
    document.head.appendChild(st);
  }
  var b=document.createElement('div');b.id='nvUp';
  b.innerHTML='<div class="t"><b></b><small>Mengajak beralih ke video call</small></div><button type="button" class="no" aria-label="Tolak">'+IPH+'</button><button type="button" class="ok" aria-label="Terima">'+IVC+'</button>';
  b.querySelector('b').textContent=c.peer.name;
  b.querySelector('.no').onclick=function(){nvvUpHide();c.vdec=Date.now();sigSend('vdec',{});if(CL===c)nvvStatus(c)};
  b.querySelector('.ok').onclick=function(){nvvUpHide();nvvUpAccept(c)};
  document.body.appendChild(b);nvUpBox=b;
  requestAnimationFrame(function(){requestAnimationFrame(function(){b.classList.add('show')})});
  try{navigator.vibrate&&navigator.vibrate([120,80,120])}catch(e){}
  try{lnCall('setStatus',{text:c.peer.name+' mengajak video call',chrono:false})}catch(e){}
  if(document.hidden)nvvQ('reqNotify',{name:c.peer.name});   // app di latar: notifikasi di atas layar
  nvUpT=setTimeout(function(){if(nvUpBox===b){nvvUpHide();c.vdec=Date.now();sigSend('vdec',{});if(CL===c)nvvStatus(c)}},30000);
}
function nvvUpAccept(c){
  if(CL!==c)return;
  nvUpExp={cid:String(c.cid),exp:Date.now()+30000};   // panggilan video berikutnya dari orang ini dijawab otomatis
  sigSend('vacc',{});c.upg=1;
  endCall('done',true);                               // telepon suara ditutup tanpa log; video call menyusul dari pengaju
}
function nvvUpGo(c){
  if(CL!==c||!c.vreq)return;
  var cid=c.cid,nm=c.peer.name,av=c.peer.av;
  c.upg=1;nvUp={cid:cid,name:nm,av:av,rid:'vc0'+rid()};
  endCall('done',true);
  startCall();
}
/* pembungkus paling luar (dipasang setelah semua pembungkus video call web): layar web disembunyikan, layar native yang tampil */
(function(){
  var oPaint=clPaint,oEnd=endCall,oSig=onSig,oInc=incoming,oLog=callLog;
  clPaint=function(){
    var c=CL;
    if(c&&c.nvv){var d=$('cl');if(d)d.style.setProperty('display','none','important');try{nvvPush(c)}catch(e){}return}
    oPaint();
    // telepon suara yang sudah tersambung: baris tombol  Video | Mic | Speaker | Akhiri
    if(c&&c.st==='live'&&!/^vc/.test(c.id)&&!c.grp){
      var bot=$('clBot');
      if(bot)bot.insertBefore(clBtn(c.vreq?'on':'',c.vreq?'Menunggu…':'Video',IVC,nvvUpAsk),bot.firstChild);
    }
  };
  onSig=function(id,ev,p){
    var c=CL;
    if(ev==='vreq'){if(c&&c.id===id&&c.st==='live'&&!/^vc/.test(id)&&!c.vreq)nvvUpPrompt(c);return}
    if(ev==='vacc'){if(c&&c.id===id)nvvUpGo(c);return}
    if(ev==='vdec'){if(c&&c.id===id&&c.vreq){clearTimeout(c.vrt);c.vreq=0;toast(c.peer.name+' menolak video call');clPaint()}return}
    var r=oSig(id,ev,p);
    if((ev==='cam'||ev==='mute')&&CL&&CL.id===id&&CL.nvv){try{nvvPush(CL)}catch(e){}}
    return r;
  };
  incoming=function(id,cid,name,auto){
    if(nvUpExp&&/^vc0/.test(String(id))&&String(cid)===nvUpExp.cid&&Date.now()<nvUpExp.exp){nvUpExp=null;auto=true}
    return oInc(id,cid,name,auto);
  };
  callLog=function(c,reason,dur){if(c&&c.upg)return;return oLog(c,reason,dur)};   // peralihan ke video bukan "panggilan suara selesai"
  endCall=function(reason,remote){
    var c=CL;if(c)clearTimeout(c.vrt);
    nvvUpHide();
    oEnd(reason,remote);
    if(c&&c.nvv){
      nvvUnlisten();nvvQ('end',{text:CM[reason]||'Panggilan berakhir'});
      setTimeout(function(){if(!CL){var d=$('cl');if(d)d.style.removeProperty('display')}},1800);
    }
  };
})();
'''

# micFor(): coba native dulu untuk video call 1:1
MIC_OLD = "function micFor(id){\n"
MIC_NEW = "function micFor(id){\n  if(nvvOk(id))return nvvMic(id);\n"
# mkPeer(): pakai RTCPeerConnection tiruan bila call ini native-video
PC_V = "var pc=CL.nv?nvNew(ice):new RTCPeerConnection({iceServers:ice,bundlePolicy:'max-bundle',iceCandidatePoolSize:2});CL.pc=pc;"
PC_V_NEW = "var pc=CL.nvv?nvvNew(ice):CL.nv?nvNew(ice):new RTCPeerConnection({iceServers:ice,bundlePolicy:'max-bundle',iceCandidatePoolSize:2});CL.pc=pc;"
PC_0 = "var pc=new RTCPeerConnection({iceServers:ice,bundlePolicy:'max-bundle',iceCandidatePoolSize:2});CL.pc=pc;"
PC_0_NEW = "var pc=CL.nvv?nvvNew(ice):new RTCPeerConnection({iceServers:ice,bundlePolicy:'max-bundle',iceCandidatePoolSize:2});CL.pc=pc;"
ANCHOR = "/* ---------- notifikasi push ke HP (khusus APK) ---------- */"

# startCall(): bisa dipakai tanpa chat terbuka (untuk beralih suara -> video ke lawan yang sama)
SC = [("if(!cur||!me)return;\n  if(CL)return toast('Sedang dalam panggilan');",
       "if((!cur&&!nvUp)||!me)return;\n  if(CL)return toast('Sedang dalam panggilan');"),
      ("var cid=cur.id,id=rid();\n  CL={id:id,cid:cid,dir:'out',st:'ring',peer:{name:cur.name,av:cur.av},",
       "var UP=nvUp;nvUp=null;var cid=UP?UP.cid:cur.id,id=UP?UP.rid:rid();\n  CL={id:id,cid:cid,dir:'out',st:'ring',peer:UP?{name:UP.name,av:UP.av}:{name:cur.name,av:cur.av},")]
for old, new in SC:
    if c.count(old) != 1:
        die("startCall di chat.html berubah, patch dibatalkan: " + old[:60])
    c = c.replace(old, new, 1)
# daftar sinyal channel call: tambah vreq / vacc / vdec
EV_A = "'cam','mute','rst'].forEach("
EV_B = "'cam','mute'].forEach("
if c.count(EV_A) == 1:
    c = c.replace(EV_A, "'cam','mute','rst','vreq','vacc','vdec'].forEach(", 1)
elif c.count(EV_B) == 1:
    c = c.replace(EV_B, "'cam','mute','vreq','vacc','vdec'].forEach(", 1)
else:
    die("daftar sinyal callCh tidak ditemukan / tidak unik")
for old in (MIC_OLD, ANCHOR):
    if c.count(old) != 1:
        die("kode telepon di chat.html berubah, patch dibatalkan (pola tidak unik / hilang): " + old[:60])
if c.count(PC_V) == 1:
    c = c.replace(PC_V, PC_V_NEW, 1)
elif c.count(PC_0) == 1:
    c = c.replace(PC_0, PC_0_NEW, 1)
else:
    die("baris RTCPeerConnection di mkPeer tidak ditemukan / tidak unik")
for need in ("clPaint=function(){", "endCall=function(reason,remote){", "onSig=function(id,ev,p){", "incoming=function(id,cid,name,auto){", "callLog=function(c,reason,dur){"):
    if need not in c:
        die("pembungkus video call web tidak ditemukan: " + need)
c = c.replace(MIC_OLD, MIC_NEW, 1).replace(ANCHOR, NVV + ANCHOR, 1)
chat.write_text(c, encoding="utf-8")
print("patch-videonative: chat.html dipatch (video call 1:1 -> native, cadangan WebView tetap ada)")
