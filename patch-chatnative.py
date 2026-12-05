#!/usr/bin/env python3
"""LNMusic — APK: chat web dibuat terasa seperti aplikasi asli (fitur tidak berubah).

Hanya mengubah salinan di dalam APK (www/chat.html dan www/index.html); web Vercel tidak tersentuh.
Jalankan di GitHub Actions, di folder project, SEBELUM minify:
    python3 ../patch-chatnative.py .

Yang dilakukan (HP / layar <= 820px):
  - Daftar chat <-> percakapan berpindah dengan geser halus + daftar bergeser sedikit di belakang (paralaks),
    termasuk saat tombol Back Android / panah kembali ditekan.
  - Pesan baru masuk dengan animasi muncul kecil (hanya pesan baru di bawah, bukan saat memuat riwayat).
  - Tidak ada tarik-untuk-refresh / pantulan overscroll, scrollbar disembunyikan, teks UI tidak bisa
    terpilih tanpa sengaja (kolom ketik tetap bisa), tidak ada jeda ketuk dua kali.
  - Umpan balik tekan: baris chat dan tombol ikon mengecil/menyala saat ditekan, plus getar halus.
  - Tab Chat di app utama muncul dengan fade-slide singkat.
Aman dijalankan berulang (ditandai id elemen). Mengikuti prefers-reduced-motion."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
index = root / "www" / "index.html"

CSS = r'''<style id="ln-chat-native-css">
html,body{overscroll-behavior:none;touch-action:manipulation}
body{-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}
input,textarea,[contenteditable="true"]{-webkit-user-select:text;user-select:text}
::-webkit-scrollbar{display:none;width:0;height:0}
#msgs,#chats,#found,#emo{overscroll-behavior:contain;-webkit-overflow-scrolling:touch}
.ib,.hb,.back,#meBtn,.px{transition:scale .14s cubic-bezier(.3,.7,.4,1),opacity .14s}
.ib:active,.hb:active,.back:active,#meBtn:active,.px:active{scale:.88;opacity:.8}
.row,.mrow{transition:background .18s}
.row:active,.mrow:active{background:rgba(255,255,255,.07)}
@keyframes lnPop{from{opacity:0;translate:0 12px;scale:.94}to{opacity:1;translate:0 0;scale:1}}
.ln-pop{animation:lnPop .32s cubic-bezier(.2,.9,.3,1.15) backwards}
@media(max-width:820px){
  #app.open #list{display:flex!important;translate:-16% 0;transition:translate .32s cubic-bezier(.2,.8,.2,1);pointer-events:none}
  #app.open.ln-out #list{translate:0 0}
  #conv:not([hidden]){animation:lnIn .34s cubic-bezier(.2,.8,.2,1) backwards}
  #conv.ln-out{animation:lnOut .24s cubic-bezier(.4,0,1,1) both}
}
@keyframes lnIn{from{translate:100% 0;opacity:.7}to{translate:0 0;opacity:1}}
@keyframes lnOut{from{translate:0 0}to{translate:100% 0}}
@media(prefers-reduced-motion:reduce){.ln-pop,#conv:not([hidden]),#conv.ln-out{animation:none}#app.open #list{transition:none}}
</style>
'''

JS = r'''<script id="ln-chat-native-js">(function(){
  if (window.__lnChatNative) return; window.__lnChatNative = 1;
  var $ = function (i) { return document.getElementById(i); };
  var mq = function (q) { try { return matchMedia(q).matches; } catch (e) { return false; } };
  var reduced = mq('(prefers-reduced-motion:reduce)');
  function mobile() { return mq('(max-width:820px)'); }
  function tick(ms) {
    try {
      var H = window.Capacitor && Capacitor.Plugins && Capacitor.Plugins.Haptics;
      if (H && H.impact) H.impact({ style: 'LIGHT' }); else if (navigator.vibrate) navigator.vibrate(ms || 8);
    } catch (e) {}
  }
  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest && e.target.closest('.row,.mrow,.ib,.hb,.back');
    if (t) tick(8);
  }, true);

  function init() {
    var bk = $('bk'), app = $('app'), cv = $('conv'), msgs = $('msgs');
    if (!bk || !app || !cv || !msgs) return;

    // keluar percakapan: geser keluar dulu, baru jalankan handler asli
    if (bk.onclick && !bk.__ln) {
      var orig = bk.onclick, busy = false;
      bk.__ln = 1;
      bk.onclick = function (e) {
        if (busy) return;
        if (reduced || !mobile() || cv.hidden) return orig.call(bk, e);
        busy = true;
        app.classList.add('ln-out'); cv.classList.add('ln-out');
        setTimeout(function () {
          try { orig.call(bk, e); } finally {
            app.classList.remove('ln-out'); cv.classList.remove('ln-out'); busy = false;
          }
        }, 240);
      };
    }

    // pesan baru di bawah muncul dengan animasi; riwayat / pesan lama tidak
    var openedAt = 0;
    new MutationObserver(function () { if (!cv.hidden) openedAt = Date.now(); }).observe(cv, { attributes: true, attributeFilter: ['hidden'] });
    new MutationObserver(function (rs) {
      if (reduced || Date.now() - openedAt < 900) return;
      var n = 0; rs.forEach(function (r) { n += r.addedNodes.length; });
      if (n > 3) return;
      rs.forEach(function (r) {
        if (r.nextSibling) return;   // sisipan di atas (riwayat lama) tidak dianimasikan
        for (var i = 0; i < r.addedNodes.length; i++) {
          var x = r.addedNodes[i];
          if (x.nodeType !== 1) continue;
          x.classList.add('ln-pop');
          (function (el) { setTimeout(function () { el.classList.remove('ln-pop'); }, 420); })(x);
        }
      });
    }).observe(msgs, { childList: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();</script>
'''

TAB_CSS = ('<style id="ln-chat-tab-css">@keyframes lnTabIn{from{opacity:0;translate:0 8px}to{opacity:1;translate:0 0}}'
           '#tab-chat:not(.hidden){animation:lnTabIn .24s ease-out backwards}'
           '@media(prefers-reduced-motion:reduce){#tab-chat:not(.hidden){animation:none}}</style>\n')

if chat.exists():
    h = chat.read_text(encoding="utf-8")
    changed = False
    if "ln-chat-native-css" not in h:
        i = h.find("</head>")
        if i >= 0:
            h = h[:i] + CSS + h[i:]; changed = True
        else:
            print("::warning::patch-chatnative: </head> tidak ditemukan di chat.html")
    if "ln-chat-native-js" not in h:
        k = h.rfind("</body>")
        if k >= 0:
            h = h[:k] + JS + h[k:]; changed = True
        else:
            print("::warning::patch-chatnative: </body> tidak ditemukan di chat.html")
    if changed:
        chat.write_text(h, encoding="utf-8")
        print("patch-chatnative: chat.html dipoles (transisi, animasi pesan, umpan balik tekan)")
    else:
        print("patch-chatnative: chat.html sudah dipatch")
else:
    print("::warning::patch-chatnative: www/chat.html tidak ada, dilewati")

if index.exists():
    t = index.read_text(encoding="utf-8")
    if "ln-chat-tab-css" not in t:
        i = t.find("</head>")
        if i >= 0:
            index.write_text(t[:i] + TAB_CSS + t[i:], encoding="utf-8")
            print("patch-chatnative: transisi tab Chat dipasang")
else:
    print("::warning::patch-chatnative: www/index.html tidak ada")
