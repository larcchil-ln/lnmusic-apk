#!/usr/bin/env python3
"""LNMusic APK: ikon mikrofon muncul di layar telepon saat kamu atau lawan bicara mute / unmute (tanpa teks).

  - Kamu menekan Bisukan  -> ikon mic (merah = mati, hijau = hidup) muncul sebentar di atas tombol.
  - Lawan bicara mute      -> ikon yang sama muncul sebentar di bagian atas layar; untuk telepon suara,
                              ikon mic-mati kecil tetap terlihat di bawah nama selama dia masih mute.
  - Telepon suara kini ikut mengirim sinyal 'mute' (sebelumnya hanya video call). Lawan yang memakai APK /
    web lama tidak menampilkan apa-apa (sinyalnya diabaikan), tidak ada yang rusak.
  Berlaku untuk telepon suara dan video call. Animasi hanya transisi 0,18 detik, tidak ada yang berputar terus.

Yang diubah (hanya salinan di dalam APK): www/chat.html.
Jalankan di folder project SETELAH patch-voicenative.py dan SEBELUM minify:
    python3 ../patch-mutefx.py .
Aman dijalankan berulang."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    print("::error::patch-mutefx: www/chat.html tidak ditemukan")
    raise SystemExit(1)
c = chat.read_text(encoding="utf-8")
if "function muteFx(" in c:
    print("patch-mutefx: sudah dipatch, dilewati")
    raise SystemExit(0)

FX = r'''var mfxT={};
function muteFx(who,m){
  try{
    var d=$('cl');if(!d)return;
    var k=who==='me'?'me':'pe',e=d.querySelector('.mfx.'+k);
    if(!e){e=document.createElement('div');d.appendChild(e)}
    e.className='mfx '+k+(m?' off':'');e.innerHTML=m?IMOF:IMIC;
    void e.offsetWidth;e.classList.add('on');
    clearTimeout(mfxT[k]);mfxT[k]=setTimeout(function(){e.classList.remove('on')},1300);
    if(k==='pe'){
      if(!d.querySelector('.cl-pm')){var mid=d.querySelector('.cl-mid');if(mid){var pm=document.createElement('div');pm.className='cl-pm';pm.innerHTML=IMOF;mid.appendChild(pm)}}
      d.classList.toggle('pmute',!!m);
    }
  }catch(x){}
}
'''

CSS = ('<style id="ln-mfx-css">'
       '#cl .mfx{position:absolute;left:50%;z-index:60;width:64px;height:64px;margin-left:-32px;border-radius:50%;display:grid;place-items:center;'
       'pointer-events:none;opacity:0;transform:scale(.7);transition:opacity .18s,transform .18s;background:rgba(14,20,17,.85);color:#2ee07a;'
       'border:1px solid rgba(255,255,255,.14)}'
       '#cl .mfx.off{color:#ff5a5a}#cl .mfx.on{opacity:1;transform:none}'
       '#cl .mfx svg{width:30px;height:30px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}'
       '#cl .mfx.me{bottom:calc(150px + env(safe-area-inset-bottom,0px))}'
       '#cl .mfx.pe{top:calc(120px + env(safe-area-inset-top,0px))}'
       '#cl.minimized .mfx{display:none}'
       '#cl .cl-mid{position:relative}'
       '#cl .cl-pm{position:absolute;left:50%;top:100%;margin:10px 0 0 -18px;width:36px;height:36px;border-radius:50%;display:none;place-items:center;'
       'background:rgba(255,90,90,.18);color:#ff5a5a}'
       '#cl .cl-pm svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}'
       '#cl.pmute .cl-pm{display:grid}#cl.vid .cl-pm,#cl.minimized .cl-pm{display:none}'
       '</style>\n')

M1 = "CL.muted=!CL.muted;try{CL.stream&&CL.stream.getAudioTracks().forEach(function(x){x.enabled=!CL.muted})}catch(e){}"
SWAPS = [
    # telepon suara: kirim sinyal mute + ikon untuk diri sendiri
    (M1, M1 + "sigSend('mute',{m:CL.muted});muteFx('me',CL.muted);"),
    # video call: ikon untuk diri sendiri
    ("sigSend('mute',{m:c.muted});clPaint()", "sigSend('mute',{m:c.muted});muteFx('me',c.muted);clPaint()"),
    # video call: lawan mute
    ("if(ev==='mute'&&CL&&CL.id===id&&isV(CL)){CL.pm=!!(p&&p.m);layout();return}",
     "if(ev==='mute'&&CL&&CL.id===id&&isV(CL)){CL.pm=!!(p&&p.m);muteFx('pe',CL.pm);layout();return}"),
    # telepon suara: lawan mute
    ("function onSig(id,ev,p){\n  if(!CL||CL.id!==id)return;\n",
     "function onSig(id,ev,p){\n  if(!CL||CL.id!==id)return;\n  if(ev==='mute'){CL.pm=!!(p&&p.m);muteFx('pe',CL.pm);return}\n"),
    # panggilan selesai: bersihkan penanda mute lawan
    ("var d=$('cl');if(d){d.classList.remove('ring');$('clSt').textContent=CM[reason]",
     "var d=$('cl');if(d){d.classList.remove('ring','pmute');$('clSt').textContent=CM[reason]"),
    # fungsi + sisipan sebelum clTick
    ("function clTick(){", FX + "function clTick(){"),
]
for a, _ in SWAPS:
    if c.count(a) != 1:
        print("::error::patch-mutefx: kode telepon di chat.html berubah, patch dibatalkan: " + a[:70])
        raise SystemExit(1)
if "</head>" not in c:
    print("::error::patch-mutefx: </head> tidak ditemukan")
    raise SystemExit(1)
for a, b in SWAPS:
    c = c.replace(a, b, 1)
c = c.replace("</head>", CSS + "</head>", 1)
chat.write_text(c, encoding="utf-8")
print("patch-mutefx: ikon mute/unmute ditambahkan (telepon suara + video call)")
