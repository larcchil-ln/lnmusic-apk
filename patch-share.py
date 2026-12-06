#!/usr/bin/env python3
"""LNMusic APK: terima & kirim share dari/ke app lain.

TERIMA : LNMusic muncul di menu "Bagikan" Android untuk teks/link (YouTube, YT Music, TikTok, Instagram, dll.)
         dan sebagai pilihan saat membuka link youtube.com / youtu.be / music.youtube.com / lnmusic.web.id.
         Link YouTube langsung dicari/diputar lewat pencarian LNMusic, link undangan room membuka form gabung room,
         teks biasa dicari sebagai judul lagu.
KIRIM  : tombol Bagikan di penampil foto chat (sebelah Simpan), tombol Bagikan di pemutar layar penuh (judul + link YouTube), dan tombol "Undang Teman" di room
         memakai sheet bagikan Android dengan link domain asli (bukan https://localhost).

Yang diubah (hanya salinan di dalam APK):
  1. android/.../LnSharePlugin.java  (plugin baru)
  2. MainActivity.java : daftar plugin, baca intent saat dibuka, onNewIntent saat app sudah berjalan
  3. AndroidManifest.xml : intent-filter di LoginActivity (peluncur; teks/link diteruskan ke MainActivity oleh forward())
  4. www/ln-share.js + tag <script> di www/index.html
  5. www/chat.html : tombol Bagikan di sebelah tombol Simpan (unduh) pada penampil foto chat; foto dibagikan
     sebagai FILE lewat FileProvider (foto "sekali lihat" tidak ikut punya tombol).
  6. www/chat.html : penampil foto bisa geser ke foto sebelumnya/berikutnya (swipe kiri/kanan, tombol panah di
     desktop, tombol keyboard, penanda "3 / 12"), jadi tidak perlu keluar-masuk tiap foto.

Jalankan di folder project SETELAH patch-nativelogin.py dan SEBELUM minify:
    python3 ../patch-share.py .
Aman dijalankan berulang."""
import pathlib
import re
import shutil
import sys

here = pathlib.Path(__file__).resolve().parent
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
java_dir = root / "android/app/src/main/java/com/lnmusic/app"
main_java = java_dir / "MainActivity.java"
manifest = root / "android/app/src/main/AndroidManifest.xml"
www = root / "www"


def die(msg):
    print("::error::patch-share: " + msg)
    raise SystemExit(1)


# ---------- 1) plugin ----------
src_plugin = here / "share" / "LnSharePlugin.java"
if not src_plugin.exists():
    die("share/LnSharePlugin.java tidak ada di repo")
if not java_dir.exists():
    die("folder java app belum ada (jalankan setelah android-overlay/apply.py)")
shutil.copy(src_plugin, java_dir / "LnSharePlugin.java")

# ---------- 2) MainActivity ----------
if not main_java.exists():
    die("MainActivity.java tidak ditemukan")
m = main_java.read_text(encoding="utf-8")
if "LnSharePlugin" not in m:
    if "super.onCreate(savedInstanceState);" not in m:
        die("titik super.onCreate di MainActivity tidak ditemukan")
    m = m.replace("super.onCreate(savedInstanceState);",
                  "registerPlugin(LnSharePlugin.class);\n    super.onCreate(savedInstanceState);\n"
                  "    LnSharePlugin.offer(getIntent());   // dibuka lewat Bagikan / link saat app mati", 1)
    anchor = "  @Override public void onWindowFocusChanged"
    if anchor not in m:
        die("titik onWindowFocusChanged di MainActivity tidak ditemukan")
    hook = '''  // App sudah berjalan lalu menerima Bagikan / link baru: simpan, lalu kabari halaman (ln-share.js)
  @Override protected void onNewIntent(android.content.Intent intent) {
    super.onNewIntent(intent);
    setIntent(intent);
    if (LnSharePlugin.offer(intent)) {
      try { getBridge().getWebView().evaluateJavascript("window.dispatchEvent(new Event('ln-share'));", null); } catch (Exception e) {}
    }
  }

'''
    m = m.replace(anchor, hook + anchor, 1)
    main_java.write_text(m, encoding="utf-8")
    print("patch-share: MainActivity dipatch")
else:
    print("patch-share: MainActivity sudah dipatch, dilewati")

# ---------- 3) Manifest ----------
if not manifest.exists():
    die("AndroidManifest.xml tidak ditemukan")
t = manifest.read_text(encoding="utf-8")
if "LnShareFilter" not in t:
    FILTERS = '''            <!-- LnShareFilter -->
            <intent-filter>
                <action android:name="android.intent.action.SEND" />
                <category android:name="android.intent.category.DEFAULT" />
                <data android:mimeType="text/plain" />
            </intent-filter>
            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data android:scheme="https" />
                <data android:host="youtu.be" />
                <data android:host="youtube.com" />
                <data android:host="www.youtube.com" />
                <data android:host="m.youtube.com" />
                <data android:host="music.youtube.com" />
                <data android:host="lnmusic.web.id" />
            </intent-filter>
'''
    am = re.search(r'(<activity\b[^>]*android:name="[^"]*LoginActivity"[^>]*>)(.*?)(</activity>)', t, re.S) \
        or re.search(r'(<activity\b[^>]*android:name="[^"]*MainActivity"[^>]*>)(.*?)(</activity>)', t, re.S)
    if not am:
        die("blok <activity> LoginActivity/MainActivity tidak ditemukan di manifest")
    t = t[:am.end(2)] + FILTERS + "        " + t[am.start(3):]
    manifest.write_text(t, encoding="utf-8")
    print("patch-share: intent-filter dipasang")
else:
    print("patch-share: manifest sudah dipatch, dilewati")

# ---------- 4) web ----------
js_src = here / "share" / "ln-share.js"
if not js_src.exists():
    die("share/ln-share.js tidak ada di repo")
if not www.exists():
    die("folder www tidak ada")
shutil.copy(js_src, www / "ln-share.js")
idx = www / "index.html"
h = idx.read_text(encoding="utf-8")
if "ln-share.js" not in h:
    tag = '  <script src="./ln-share.js"></script>\n'
    mm = re.search(r'[ \t]*<script src="\./ln-native\.js"[^>]*></script>\s*\n', h)
    if mm:
        h = h[:mm.end()] + tag + h[mm.end():]
    elif "</body>" in h:
        h = h.replace("</body>", tag + "</body>", 1)
    else:
        die("tidak ada titik untuk memasang <script> ln-share.js di index.html")
    idx.write_text(h, encoding="utf-8")
    print("patch-share: ln-share.js dipasang di index.html")

# ---------- 5) chat.html: tombol Bagikan di sebelah Simpan ----------
if "fileprovider" not in manifest.read_text(encoding="utf-8"):
    print("::warning::patch-share: provider FileProvider tidak ada di manifest, Bagikan foto bisa gagal")
chat = www / "chat.html"
if not chat.exists():
    print("::warning::patch-share: www/chat.html tidak ada, tombol Bagikan foto dilewati")
else:
    c = chat.read_text(encoding="utf-8")
    if "shareMedia" in c:
        print("patch-share: chat.html sudah dipatch, dilewati")
    else:
        OLD_SV = "sv.onclick=function(e){e.stopPropagation();saveMedia(u,name,mime)};tp.appendChild(sv)}"
        ANCHOR = "function zoomClose(){"
        if OLD_SV not in c or ANCHOR not in c:
            print("::warning::patch-share: kode penampil foto di chat.html berubah, tombol Bagikan foto dilewati")
        else:
            SHARE_FN = r"""function shareMedia(u,name,mime){
  if(!u)return;
  var nm=String(name||'').replace(/[^\w.\- ]+/g,'_').slice(0,80)||('LNMusic-'+Date.now()),mt=mime||saveMime(nm)||'';
  var P=native&&lnPlug('LnShare');
  if(P&&P.shareFile){
    toast('Menyiapkan…');
    P.shareFile({url:u,name:nm,mime:mt,title:'Bagikan foto'}).catch(function(e){var m=String((e&&e.message)||e);toast(/not implemented|unimplemented/i.test(m)?'Bagikan butuh APK versi terbaru':'Gagal membagikan: '+m.slice(0,70))});
    return;
  }
  if(native)return toast('Bagikan butuh APK versi terbaru');
  if(!/\.[a-z0-9]{2,5}$/i.test(nm))nm+='.jpg';
  fetch(u).then(function(r){if(!r.ok)throw 0;return r.blob()}).then(function(b){
    var f=new File([b],nm,{type:b.type||mt||'image/jpeg'});
    if(navigator.canShare&&navigator.canShare({files:[f]}))return navigator.share({files:[f]});
    toast('Bagikan tidak didukung di browser ini');
  }).catch(function(e){if(e&&e.name==='AbortError')return;toast('Gagal membagikan foto')});
}
"""
            NEW_SV = OLD_SV[:-1] + (
                ";if(native||navigator.share){var sh=document.createElement('button');sh.type='button';sh.className='vsv';"
                "sh.style.marginLeft='10px';sh.setAttribute('aria-label','Bagikan');"
                "sh.innerHTML='<svg viewBox=\"0 0 24 24\"><circle cx=\"18\" cy=\"5\" r=\"3\"/><circle cx=\"6\" cy=\"12\" r=\"3\"/><circle cx=\"18\" cy=\"19\" r=\"3\"/><path d=\"M8.6 13.5l6.8 4M15.4 6.5l-6.8 4\"/></svg>';"
                "sh.onclick=function(e){e.stopPropagation();shareMedia(u,name,mime)};tp.appendChild(sh)}}")
            c = c.replace(OLD_SV, NEW_SV, 1).replace(ANCHOR, SHARE_FN + ANCHOR, 1)
            chat.write_text(c, encoding="utf-8")
            print("patch-share: tombol Bagikan ditambah di penampil foto chat")

# ---------- 6) chat.html: geser foto sebelumnya / berikutnya ----------
if chat.exists():
    c = chat.read_text(encoding="utf-8")
    if "zoomGo" in c:
        print("patch-share: galeri foto sudah dipatch, dilewati")
    else:
        SWAPS = [
            # zoom() menerima daftar galeri (opsional)
            ("function zoom(u,once,name,mime){", "function zoom(u,once,name,mime,gal){"),
            ("var v=$('vw');v.innerHTML='';var i=document.createElement('img');i.src=u;i.draggable=false;v.appendChild(i);",
             "ZG=once?{n:0}:zoomList(u,gal);var v=$('vw');v.innerHTML='';var i=document.createElement('img');i.src=u;i.draggable=false;v.appendChild(i);"),
            ("  v.hidden=false;zoomify(v,i);\n}", "  zoomNavUI(v,i);v.hidden=false;zoomify(v,i);\n}"),
            # geser satu jari saat belum diperbesar
            ("var S=1,X=0,Y=0,MAX=6,pts={},n=0,d0=0,s0=1,lm=null,mv=0,t0=0,lastTap=0;",
             "var S=1,X=0,Y=0,MAX=6,pts={},n=0,d0=0,s0=1,lm=null,mv=0,t0=0,lastTap=0,sx=0;"),
            ("if(n===2){d0=dist();s0=S;lm=mid();mv+=99}", "if(n===2){d0=dist();s0=S;lm=mid();mv+=99;sx=0}"),
            ("}else if(S>1){X+=dx;Y+=dy;clamp();apply(false)}",
             "}else if(S>1){X+=dx;Y+=dy;clamp();apply(false)}else if(ZG.n>1&&n===1){sx+=dx;i.style.transition='none';i.style.transform='translate3d('+sx+'px,0,0)'}"),
            ("    if(left>0)return;\n    if(S<1.05&&S!==1){S=1;X=0;Y=0;apply(true)}",
             "    if(left>0)return;\n    if(e.type==='pointerup'&&sx!==0){var go=sx<-60?1:sx>60?-1:0;sx=0;if(go&&zoomGo(go))return;apply(true)}\n    if(S<1.05&&S!==1){S=1;X=0;Y=0;apply(true)}"),
            # foto di bubble chat & panel media: simpan nama/mime untuk galeri
            ("im.onclick=function(){if(im.src)zoom(im.src,false,m.file_name,m.mime)};return im;",
             "im._lm={name:m.file_name,mime:m.mime};im.onclick=function(){if(im.src)zoom(im.src,false,m.file_name,m.mime)};return im;"),
            ("var g=document.createElement('div');g.className='mg';b.appendChild(g);",
             "var g=document.createElement('div');g.className='mg';b.appendChild(g);var gal=[];"),
            ("im.onclick=function(){zoom(url)};g.appendChild(im);",
             "gal.push({u:url,name:m.file_name,mime:m.mime});im.onclick=function(){zoom(url,false,m.file_name,m.mime,gal)};g.appendChild(im);"),
        ]
        miss = [o[:50] for o, _ in SWAPS if c.count(o) != 1]
        if miss or "</head>" not in c:
            print("::warning::patch-share: kode penampil foto chat.html berubah, galeri geser dilewati: " + "; ".join(miss))
        else:
            for o, nw in SWAPS:
                c = c.replace(o, nw, 1)
            GALLERY_JS = r"""var ZG={n:0},zoomDirNext=0;
function zoomList(u,gal){
  var L=gal;
  if(!L){
    L=[].slice.call(document.querySelectorAll('img.pic')).filter(function(el){return el.src&&el.offsetParent!==null}).map(function(el){
      var r=el.getBoundingClientRect(),lm=el._lm||{};return {u:el.src,name:lm.name,mime:lm.mime,t:Math.round(r.top/8),l:r.left};
    }).sort(function(a,b){return (a.t-b.t)||(a.l-b.l)});
  }
  var k=-1;for(var j=0;j<L.length;j++){if(L[j].u===u){k=j;break}}
  return k<0||L.length<2?{n:0}:{n:L.length,i:k,L:L};
}
function zoomGo(d){
  if(!ZG||ZG.n<2)return false;
  var k=ZG.i+d;if(k<0||k>=ZG.n)return false;
  var it=ZG.L[k];zoomDirNext=d;zoom(it.u,false,it.name,it.mime,ZG.L);return true;
}
function zoomNavUI(v,i){
  var d=zoomDirNext;zoomDirNext=0;
  if(!ZG||ZG.n<2)return;
  if(d&&i.animate){try{i.animate([{transform:'translate3d('+(d>0?'48px':'-48px')+',0,0)',opacity:.25},{transform:'none',opacity:1}],{duration:200,easing:'ease-out'})}catch(e){}}
  var c=document.createElement('div');c.className='vc';c.textContent=(ZG.i+1)+' / '+ZG.n;v.appendChild(c);
  function arrow(dir,svg){
    var b=document.createElement('button');b.type='button';b.className='vn '+(dir<0?'vl':'vr');b.setAttribute('aria-label',dir<0?'Foto sebelumnya':'Foto berikutnya');
    b.innerHTML='<svg viewBox="0 0 24 24"><path d="'+svg+'"/></svg>';
    b.onclick=function(e){e.stopPropagation();zoomGo(dir)};
    if((dir<0&&ZG.i===0)||(dir>0&&ZG.i===ZG.n-1))b.style.visibility='hidden';
    v.appendChild(b);
  }
  arrow(-1,'M15 5l-7 7 7 7');arrow(1,'M9 5l7 7-7 7');
  [ZG.i-1,ZG.i+1].forEach(function(k){var it=ZG.L[k];if(it){var p=new Image();p.src=it.u}});
}
(function(){document.addEventListener('keydown',function(e){var v=document.getElementById('vw');if(!v||v.hidden)return;if(e.key==='ArrowRight')zoomGo(1);else if(e.key==='ArrowLeft')zoomGo(-1)})})();
"""
            c = c.replace("function zoomClose(){", GALLERY_JS + "function zoomClose(){", 1)
            CSS = ('<style id="ln-gallery-css">#vw .vc{position:absolute;top:calc(22px + env(safe-area-inset-top,0px));left:50%;transform:translateX(-50%);z-index:2;'
                   'color:#fff;font-size:13px;font-weight:700;background:rgba(0,0,0,.4);padding:4px 12px;border-radius:999px;pointer-events:none}'
                   '#vw .vn{position:absolute;top:50%;transform:translateY(-50%);z-index:2;width:44px;height:44px;border-radius:50%;border:0;display:grid;place-items:center;'
                   'color:#fff;background:rgba(255,255,255,.14);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);padding:0}'
                   '#vw .vn svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}'
                   '#vw .vl{left:10px}#vw .vr{right:10px}@media (hover:none){#vw .vn{display:none}}</style>')
            c = c.replace("</head>", CSS + "</head>", 1)
            chat.write_text(c, encoding="utf-8")
            print("patch-share: galeri geser foto ditambah di chat.html")

print("patch-share: selesai")
