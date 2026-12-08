#!/usr/bin/env python3
"""LNMusic APK: jendela PiP video call HANYA menampilkan video lawan bicara, penuh & jelas (seperti WhatsApp).
Dijalankan SETELAH patch-call.py:  python3 patch-pip-ui.py project
Yang dilakukan:
  1. www/chat.html : CSS html.ln-pip (sembunyikan semua UI selain video lawan, video penuh tanpa bar hitam)
                     + listener 'ln-pip' (kalau panggilan sedang diminimalkan, otomatis dibuka dulu).
  2. android-overlay/MainActivity.java : kelas 'ln-pip' juga dikirim ke iframe #ln-chat-frame
                     (sebelumnya hanya ke dokumen utama, padahal layar panggilan ada di iframe -> CSS tidak pernah kena).
"""
import pathlib, sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")

# ---------- 1. chat.html ----------
chat = root / "www" / "chat.html"
html = chat.read_text(encoding="utf-8")
if "ln-pip-css" not in html:
    block = r'''<style id="ln-pip-css">
/* Mode PiP: hanya video lawan bicara, memenuhi jendela */
html.ln-pip,html.ln-pip body{background:#000!important;overflow:hidden!important}
html.ln-pip body>*:not(#cl){display:none!important}
html.ln-pip #cl{position:fixed!important;inset:0!important;width:100%!important;height:100%!important;
  display:block!important;padding:0!important;margin:0!important;border-radius:0!important;background:#000!important;transform:none!important}
html.ln-pip #cl>:not(#vc){display:none!important}
html.ln-pip #cl #vc{display:block!important;position:absolute!important;inset:0!important}
html.ln-pip #vc .vh,html.ln-pip #vc .vb,html.ln-pip #vc #vcX,html.ln-pip #vc #vcE,
html.ln-pip #vc #vcS,html.ln-pip #vc .vn,html.ln-pip #vc .fl{display:none!important}
/* video lawan selalu penuh (walau user sempat menukar tampilan), video sendiri disembunyikan */
html.ln-pip #vcR{position:absolute!important;inset:0!important;left:0!important;top:0!important;right:auto!important;
  width:100%!important;height:100%!important;aspect-ratio:auto!important;border-radius:0!important;
  box-shadow:none!important;object-fit:cover!important;z-index:1!important}
html.ln-pip #vcL{display:none!important}
</style>
<script id="ln-pip-js">
window.addEventListener('ln-pip',function(){
  try{
    var inPip=document.documentElement.classList.contains('ln-pip');
    if(inPip&&typeof CL!=='undefined'&&CL&&CL.min&&typeof clRestore==='function')clRestore();
    ['vcR','vcL'].forEach(function(i){var v=document.getElementById(i);if(v){v.style.cssText='';if(v.paused)v.play&&v.play().catch(function(){})}});
  }catch(e){}
});
</script>
'''
    if "</head>" not in html:
        raise SystemExit("chat.html: </head> tidak ditemukan")
    html = html.replace("</head>", block + "</head>", 1)
    chat.write_text(html, encoding="utf-8")
    print("patch-pip-ui: CSS + listener PiP ditambahkan ke chat.html")
else:
    print("patch-pip-ui: chat.html sudah dipatch")

# ---------- 2. MainActivity.java ----------
ma_path = root / "android-overlay" / "MainActivity.java"
ma = ma_path.read_text(encoding="utf-8")
old = '''"(function(){document.documentElement.classList.toggle('ln-pip'," + inPip + ");"
          + "try{window.dispatchEvent(new Event('ln-pip'))}catch(e){}})()"'''
new = '''"(function(on){function ap(w){try{w.document.documentElement.classList.toggle('ln-pip',on);"
          + "w.dispatchEvent(new Event('ln-pip'))}catch(e){}}"
          + "ap(window);var f=document.getElementById('ln-chat-frame');if(f&&f.contentWindow)ap(f.contentWindow);})(" + inPip + ")"'''
if "ap(f.contentWindow)" in ma or "ap(window)" in ma:
    print("patch-pip-ui: MainActivity sudah dipatch")
elif old in ma:
    ma_path.write_text(ma.replace(old, new, 1), encoding="utf-8")
    print("patch-pip-ui: MainActivity meneruskan ln-pip ke iframe chat")
else:
    raise SystemExit("patch-pip-ui: potongan onPictureInPictureModeChanged tidak cocok; jalankan setelah patch-call.py")
