#!/usr/bin/env python3
"""LNMusic APK: telepon (suara & video) lebih adem.

Video call sudah dihemat oleh patch-perf.py (480p24, H.264, bitrate turun, filter 8 sampel).
Patch ini menutup sisanya, terutama untuk telepon SUARA:

  1. Selama layar telepon penuh terbuka, SEMUA animasi di halaman belakang (halaman induk + chat)
     dijeda dan backdrop-filter (blur) dimatikan. Layar belakang tidak terlihat, tapi tanpa ini
     WebView tetap menggambar ulang animasi & blur di bawahnya terus-menerus.
     Saat telepon diperkecil jadi pil / ditutup, semuanya hidup lagi otomatis.
  2. Animasi cincin "berdering" memakai box-shadow (mahal digambar) -> dibuat bertahap (steps),
     jauh lebih sedikit repaint, tampilan tetap mirip.
  3. Cek kualitas jaringan (getStats) 4 detik sekali -> 10 detik sekali.
  4. Layar telepon penuh sampai ke tepi atas (di balik status bar Android): padding atas MainActivity dilepas
     lewat window.LNBars.full(true) selama telepon penuh, dikembalikan saat diperkecil / ditutup (lihat patch-edge.py).

Yang diubah (hanya salinan di dalam APK): www/chat.html.
Jalankan di folder project SETELAH patch-perf.py dan SEBELUM minify:
    python3 ../patch-callcool.py .
Aman dijalankan berulang."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    print("::error::patch-callcool: www/chat.html tidak ditemukan")
    raise SystemExit(1)

c = chat.read_text(encoding="utf-8")
if 'id="ln-callcool"' in c:
    print("patch-callcool: sudah dipatch, dilewati")
    raise SystemExit(0)

SWAPS = [
    ("#cl.ring .cl-av{animation:clp 1.7s ease-out infinite}",
     "#cl.ring .cl-av{animation:clp 1.7s steps(8,end) infinite}"),
    ("clearInterval(CL.qi);CL.qi=setInterval(clQual,4000);",
     "clearInterval(CL.qi);CL.qi=setInterval(clQual,10000);"),
]
for a, b in SWAPS:
    if c.count(a) == 1:
        c = c.replace(a, b, 1)
    else:
        print("::warning::patch-callcool: pola tidak ketemu / tidak unik: " + a[:50])

JS = r'''<script id="ln-callcool">(function(){
var X=':not(#cl):not(#cl *)',
CSS='html.ln-callfull *'+X+',html.ln-callfull *'+X+'::before,html.ln-callfull *'+X+'::after{animation-play-state:paused!important;'
 +'-webkit-backdrop-filter:none!important;backdrop-filter:none!important}';
var P=null;try{if(window.parent!==window)P=window.parent.document}catch(e){}
function inj(d){try{if(d.getElementById('ln-callcool-css'))return;var s=d.createElement('style');s.id='ln-callcool-css';s.textContent=CSS;(d.head||d.documentElement).appendChild(s)}catch(e){}}
function set(on){[document,P].forEach(function(d){if(!d)return;try{inj(d);d.documentElement.classList.toggle('ln-callfull',!!on)}catch(e){}});try{var B=window.LNBars||(P&&P.LNBars);if(B&&B.full){if(on&&B.sbh){var h=B.sbh();[document,P].forEach(function(d){try{d&&d.documentElement.style.setProperty('--ln-sbt',h+'px')}catch(e){}})}B.full(!!on)}}catch(e){}}
var cur=null,mo=new MutationObserver(chk);
function chk(){var c=document.getElementById('cl');set(!!c&&!c.hidden&&!c.classList.contains('minimized'))}
function attach(){var c=document.getElementById('cl');if(c===cur)return;mo.disconnect();cur=c;if(c)mo.observe(c,{attributes:true,attributeFilter:['hidden','class']});chk()}
new MutationObserver(attach).observe(document.body,{childList:true});
attach();
addEventListener('pagehide',function(){set(false)});
})();</script>
'''
k = c.rfind("</body>")
if k < 0:
    print("::error::patch-callcool: </body> tidak ditemukan")
    raise SystemExit(1)
c = c[:k] + JS + c[k:]
chat.write_text(c, encoding="utf-8")
print("patch-callcool: animasi/blur halaman belakang dijeda saat telepon layar penuh")
