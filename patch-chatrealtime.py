#!/usr/bin/env python3
"""LNMusic — APK: centang pesan dan "typing…" di daftar chat ikut realtime (hanya salinan chat.html di APK).

Masalah yang dilaporkan:
  1. Pesan lama masih centang 1 padahal lawan bicara sudah membalas.
     Status terkirim/dibaca hanya datang lewat event realtime UPDATE; kalau event itu telat atau hilang
     (koneksi websocket sempat putus di WebView) tampilan tidak pernah dikoreksi sampai chat dibuka ulang.
  2. "typing…" hanya muncul di dalam percakapan yang sedang dibuka, tidak di baris daftar chat.
     Saluran typing hanya dibuat untuk percakapan yang dibuka.

Yang dilakukan:
  - Centang: begitu ada pesan baru dari lawan di percakapan yang terbuka, pesan-pesan kita sebelumnya
    langsung dianggap terkirim (centang 2), dan kalau lawan membalas dengan mengutip pesan kita maka
    dianggap sudah dibaca (biru). Selain itu, selama percakapan terbuka dan masih ada pesan kita yang
    belum dibaca, status dicek ke server tiap 3 detik, saat aplikasi kembali aktif, dan saat internet pulih.
  - Daftar chat: tiap baris mendengarkan saluran typing percakapannya (saluran yang sama dengan yang sudah
    dipakai pengirim, jadi lawan bicara tidak perlu update). Saat lawan mengetik, teks pesan terakhir
    diganti "typing…" (atau "merekam suara…") berwarna hijau, lalu kembali normal.

Jalankan di GitHub Actions, di folder project, SEBELUM minify:
    python3 ../patch-chatrealtime.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    print("::warning::patch-chatrealtime: www/chat.html tidak ada, dilewati")
    raise SystemExit(0)
h = chat.read_text(encoding="utf-8")
if "ln-chatrt-js" in h:
    print("patch-chatrealtime: sudah dipatch")
    raise SystemExit(0)

# ---- 1) penanda baris + kait setelah daftar digambar ----
A_OLD = "var d=document.createElement('div');d.className='row'+(cur&&cur.id===c.id?' on':'');"
A_NEW = A_OLD + "d.dataset.cid=c.id;"
B_OLD = "    box.appendChild(d);\n  });\n  tell({unread:tot});"
B_NEW = "    box.appendChild(d);\n  });\n  try{window.lnLtApply&&window.lnLtApply()}catch(e){}\n  tell({unread:tot});"
# ---- 2) umpan event typing dari saluran percakapan ke daftar (juga saat percakapan sudah ditutup) ----
C_OLD = "if(!cur||cur.id!==c.id||d.uid===me.id)return;"
C_NEW = "if(d.uid!==me.id)try{window.lnLtEvent&&window.lnLtEvent(c.id,d)}catch(e){}\n      " + C_OLD

miss = [n for n, o in (("baris daftar", A_OLD), ("akhir daftar", B_OLD), ("handler typing", C_OLD)) if h.count(o) != 1]
if miss:
    print("::warning::patch-chatrealtime: bentuk kode berubah (" + ", ".join(miss) + "), dilewati")
    raise SystemExit(0)
h = h.replace(A_OLD, A_NEW, 1).replace(B_OLD, B_NEW, 1).replace(C_OLD, C_NEW, 1)

JS = r'''<script id="ln-chatrt-js">(function(){
  if (window.__lnRT) return; window.__lnRT = 1;
  var lts = {}, lty = {}, ltMe = null, syncBusy = false, syncT = 0;

  /* ---------- typing di daftar chat ---------- */
  function paintLt(cid) {
    var r = document.querySelector('#chats .row[data-cid="' + cid + '"]'); if (!r) return;
    var sp = r.querySelector('.inf span'); if (!sp) return;
    var t = lty[cid];
    if (t && t.until > Date.now()) {
      if (sp.dataset.lnOrig === undefined) sp.dataset.lnOrig = sp.innerHTML;
      sp.innerHTML = '';
      var s = document.createElement('span');
      s.textContent = t.st === 'r' ? 'merekam suara…' : 'typing…';
      s.style.cssText = 'color:#2ee07a;font-weight:600';
      sp.appendChild(s);
    } else if (sp.dataset.lnOrig !== undefined) {
      sp.innerHTML = sp.dataset.lnOrig; delete sp.dataset.lnOrig;
    }
  }
  function onLt(cid, d) {
    cid = String(cid);
    if (!d || (window.me && d.uid === window.me.id)) return;
    if (lty[cid]) clearTimeout(lty[cid].tm);
    if (!d.st) { delete lty[cid]; paintLt(cid); return; }
    var o = lty[cid] = { st: d.st, until: Date.now() + 5000 };
    o.tm = setTimeout(function () { delete lty[cid]; paintLt(cid); }, 5000);
    paintLt(cid);
  }
  window.lnLtEvent = function (cid, d) { onLt(cid, d); };
  function ltSub() {
    if (typeof sb === 'undefined' || !sb || typeof me === 'undefined' || !me) return;
    if (ltMe !== me.id) { lts = {}; lty = {}; ltMe = me.id; }
    Object.keys(cmap).forEach(function (cid) {
      if (lts[cid] || Object.keys(lts).length >= 60) return;
      try { if (tch && tch.topic === 'realtime:typing:' + cid) return; } catch (e) {}   // saluran percakapan terbuka dipakai bersama
      try {
        var ch = sb.channel('typing:' + cid, { config: { broadcast: { self: false } } });
        ch.on('broadcast', { event: 'typing' }, function (p) { onLt(cid, p && p.payload); }).subscribe();
        lts[cid] = ch;
      } catch (e) {}
    });
  }
  window.lnLtApply = function () { ltSub(); Object.keys(lty).forEach(paintLt); };
  // buka percakapan: saluran typing miliknya diambil alih oleh typChan; lepas saluran daftar supaya tidak dobel
  var oTC = window.typChan;
  if (oTC) window.typChan = function (c) {
    try { if (c && lts[c.id]) { sb.removeChannel(lts[c.id]); delete lts[c.id]; } } catch (e) {}
    return oTC.apply(this, arguments);
  };
  var oL = window.listen;
  if (oL) window.listen = function () { lts = {}; lty = {}; var r = oL.apply(this, arguments); try { ltSub(); } catch (e) {} return r; };

  /* ---------- centang pesan ---------- */
  function ts(x) { var v = x ? new Date(x).getTime() : 0; return isNaN(v) ? 0 : v; }
  function infer(m) {
    if (!cur || !me || m.sender_id === me.id || m.conversation_id !== cur.id) return;
    var t = m.created_at, tm = ts(t);
    Object.keys(mm).forEach(function (k) {
      var x = mm[k];
      if (!x || x.sender_id !== me.id || x.pending || x.deleted) return;
      if (tm && ts(x.created_at) > tm) return;                  // hanya pesan kita yang lebih lama
      var c = 0;
      if (!x.delivered_at && !x.read_at) { x.delivered_at = t; c = 1; }
      if (!x.read_at && m.reply_to && String(m.reply_to) === String(x.id)) { x.read_at = t; c = 1; }   // dibalas dengan kutipan = sudah dibaca
      if (c) addMsg(x);
    });
    later(500);
  }
  var oAM = window.addMsg;
  if (oAM) window.addMsg = function (m) {
    var r = oAM.apply(this, arguments);
    try { if (m && typeof me !== 'undefined' && me && m.sender_id !== me.id) infer(m); } catch (e) {}
    return r;
  };
  function later(ms) { clearTimeout(syncT); syncT = setTimeout(sync, ms); }
  async function sync() {
    if (syncBusy || typeof sb === 'undefined' || !sb || typeof me === 'undefined' || !me || !cur || document.hidden) return;
    var ids = [];
    Object.keys(mm).forEach(function (k) { var x = mm[k]; if (x && x.sender_id === me.id && !x.pending && !x.deleted && !x.read_at) ids.push(x.id); });
    if (!ids.length) return;
    ids = ids.slice(-40); syncBusy = true;
    var cv = cur.id;
    try {
      var r = await sb.from('messages').select('id,delivered_at,read_at').in('id', ids);
      if (r && r.data && cur && cur.id === cv) r.data.forEach(function (row) {
        var x = mm[row.id]; if (!x) return;
        var vis = (!x.read_at && row.read_at) || (!x.delivered_at && !x.read_at && row.delivered_at);
        if (row.delivered_at) x.delivered_at = row.delivered_at;
        if (row.read_at) x.read_at = row.read_at;
        if (vis) addMsg(x);
      });
    } catch (e) {}
    syncBusy = false;
  }
  setInterval(sync, 3000);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) later(200); });
  window.addEventListener('online', function () { later(300); try { loadList(); } catch (e) {} });
})();</script>
'''
k = h.rfind("</body>")
if k < 0:
    print("::warning::patch-chatrealtime: </body> tidak ditemukan"); raise SystemExit(0)
chat.write_text(h[:k] + JS + h[k:], encoding="utf-8")
print("patch-chatrealtime: centang realtime + typing di daftar chat dipasang")
