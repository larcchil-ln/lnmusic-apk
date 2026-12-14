#!/usr/bin/env python3
"""LNMusic — APK: tab Chat tidak lagi hitam beberapa detik saat dibuka.

Penyebab (chat.html):
  - #auth dan #app sama-sama `hidden` dari awal, jadi layar hitam sampai boot() selesai.
  - boot() menunggu `await cfgGet()`: permintaan jaringan ke /api/chat-config (batas 4 dtk, dicoba ke 2 alamat
    dan 2 jalur fetch, lalu diulang). Konfigurasi tersimpan (ln_chat_cfg) baru dipakai SETELAH semua gagal.
    Di sinyal lemah, itu 4 sampai belasan detik layar hitam.
  - Daftar chat: my_chats lewat jaringan dulu; cache lokal (IndexedDB) hanya dipakai kalau jaringan gagal.

Yang dilakukan (HANYA salinan www/chat.html di dalam APK):
  1) Konfigurasi: kalau ln_chat_cfg ada, langsung dipakai; /api/chat-config diambil di belakang layar untuk
     memperbarui simpanan (berlaku mulai pembukaan berikutnya). Kalau belum ada, perilaku lama.
  2) Daftar chat: pembukaan pertama menggambar dari cache IndexedDB dulu, lalu menyegarkan dari jaringan.
  3) Indikator putar kecil selama kedua panel masih tersembunyi (hilang otomatis setelah 12 dtk).

Jalankan SEBELUM minify-www.py:
    python3 ../patch-chatboot.py .
Aman dijalankan berulang (ditandai komentar)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    print("::warning::patch-chatboot: www/chat.html tidak ada, dilewati")
    raise SystemExit(0)

h = chat.read_text(encoding="utf-8")
n0 = len(h)
done = False

# ---------------------------------------------------------------- 1) konfigurasi: cache dulu
if "/*ln-cfgfast*/" in h:
    print("patch-chatboot: konfigurasi sudah dipatch")
else:
    OLD = "    var c=null;\n    c=await cfgGet();if(!c&&!/^server:/.test(werr))why='net'\n"
    NEW = (
        "    var c=null;\n"
        "    try{c=JSON.parse(localStorage.getItem('ln_chat_cfg')||'null')}catch(e){c=null}\n"
        "    if(c&&c.url&&c.key){/*ln-cfgfast*/\n"
        "      cfgGet().then(function(j){if(j&&j.url&&j.key){try{localStorage.setItem('ln_chat_cfg',JSON.stringify({url:j.url,key:j.key,fb:j.fb||null,vapid:j.vapid||''}))}catch(e){}}}).catch(function(){});\n"
        "    }else{\n"
        "      c=await cfgGet();if(!c&&!/^server:/.test(werr))why='net'\n"
        "    }\n"
    )
    if OLD in h:
        h = h.replace(OLD, NEW, 1)
        done = True
        print("patch-chatboot: konfigurasi chat memakai simpanan dulu")
    else:
        print("::warning::patch-chatboot: pola konfigurasi tidak cocok, dilewati")

# ---------------------------------------------------------------- 2) daftar chat: cache dulu
if "/*ln-listfast*/" in h:
    print("patch-chatboot: daftar chat sudah dipatch")
else:
    OLD = ("  var r;try{r=await sb.rpc('my_chats')}catch(e){r={error:e}}\n"
           "  var box=$('chats');\n"
           "  if(!r.error&&r.data){cset(uk('list'),r.data);netUp()}\n"
           "  else{var cl=await cget(uk('list'));if(cl&&cl.length){netDown(r.error);r={data:cl,error:null}}}\n")
    NEW = ("  var r,fromC=false;\n"
           "  if(!loadListNow.warm&&!$('chats').children.length){/*ln-listfast*/\n"
           "    loadListNow.warm=1;var c0=await cget(uk('list'));\n"
           "    if(c0&&c0.length){r={data:c0,error:null};fromC=true;setTimeout(loadList,0)}\n"
           "  }\n"
           "  if(!r){try{r=await sb.rpc('my_chats')}catch(e){r={error:e}}}\n"
           "  var box=$('chats');\n"
           "  if(fromC){}\n"
           "  else if(!r.error&&r.data){cset(uk('list'),r.data);netUp()}\n"
           "  else{var cl=await cget(uk('list'));if(cl&&cl.length){netDown(r.error);r={data:cl,error:null}}}\n")
    if OLD in h:
        h = h.replace(OLD, NEW, 1)
        done = True
        print("patch-chatboot: daftar chat digambar dari cache dulu")
    else:
        print("::warning::patch-chatboot: pola daftar chat tidak cocok, dilewati")

# ---------------------------------------------------------------- 3) indikator putar
if 'id="ln-bootspin-css"' in h:
    print("patch-chatboot: indikator sudah ada")
else:
    CSS = ('<style id="ln-bootspin-css">'
           '@keyframes lnBs{to{transform:rotate(360deg)}}@keyframes lnBg{to{opacity:0;visibility:hidden}}'
           'body:has(#auth[hidden]):has(#app[hidden])::before{content:"";position:fixed;left:50%;top:42%;width:30px;height:30px;'
           'margin:-15px 0 0 -15px;border:3px solid rgba(255,255,255,.14);border-top-color:#2ee07a;border-radius:50%;'
           'animation:lnBs .8s linear infinite,lnBg .01s 12s forwards;pointer-events:none;z-index:1}'
           '</style>\n')
    i = h.find("</head>")
    if i >= 0:
        h = h[:i] + CSS + h[i:]
        done = True
        print("patch-chatboot: indikator putar dipasang")
    else:
        print("::warning::patch-chatboot: </head> tidak ditemukan, indikator dilewati")

if done:
    chat.write_text(h, encoding="utf-8")
print("patch-chatboot: chat.html %d -> %d byte" % (n0, len(h)))
