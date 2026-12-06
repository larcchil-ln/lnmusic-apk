/* LNMusic share: TERIMA link/teks dari app lain, dan KIRIM (bagikan) lagu & undangan room ke app lain.
   Di APK memakai plugin native LnShare; di browser jatuh ke navigator.share / salin ke clipboard. */
(function () {
  if (window.__lnShareLoaded) return; window.__lnShareLoaded = true;
  var APP = 'https://lnmusic.web.id/';

  function cap() { try { return window.Capacitor || null; } catch (e) { return null; } }
  function isNative() { var c = cap(); try { return !!(c && typeof c.isNativePlatform === 'function' && c.isNativePlatform()); } catch (e) { return false; } }
  function plug() {
    var c = cap(); if (!c) return null;
    try { return (c.Plugins && c.Plugins.LnShare) || c.registerPlugin('LnShare'); } catch (e) { return null; }
  }
  function toast(m) { try { if (typeof showToast === 'function') showToast(m); } catch (e) {} }

  // ---------- KIRIM ----------
  function lnShare(o) {
    o = o || {};
    var title = String(o.title || 'LNMusic'), text = String(o.text || '').trim();
    if (!text) return Promise.resolve(false);
    var P = isNative() ? plug() : null;
    if (P && P.share) return Promise.resolve(P.share({ title: title, text: text })).then(function () { return true; }, function () { return copy(text); });
    if (navigator.share) return navigator.share({ title: title, text: text }).then(function () { return true; }, function (e) { return (e && e.name === 'AbortError') ? true : copy(text); });
    return copy(text);
  }
  function copy(text) {
    try {
      if (navigator.clipboard) return navigator.clipboard.writeText(text).then(function () { toast('Disalin ke clipboard'); return true; }, function () { return false; });
    } catch (e) {}
    return Promise.resolve(false);
  }
  window.lnShare = lnShare;

  function trackText(t) {
    if (!t) return '';
    var base = (t.title || 'Lagu') + (t.artist ? ' — ' + t.artist : '');
    if (t.type === 'youtube' && /^[\w-]{11}$/.test(String(t.id || ''))) return base + '\nhttps://youtu.be/' + t.id;
    return base;
  }
  window.lnShareTrack = function (t) {
    try { t = t || currentTrack; } catch (e) {}
    var s = trackText(t);
    if (!s) { toast('Belum ada lagu yang diputar'); return; }
    lnShare({ title: 'Dengerin ini di LNMusic', text: s + '\n\nDibagikan dari LNMusic' });
  };

  // Undang Teman: di APK location.origin = https://localhost (tidak bisa dibuka orang lain), jadi pakai domain asli.
  function inviteUrl() {
    var code = null;
    try { if (session === 'custom' && customRoom) code = customRoom.code; } catch (e) {}
    var base = isNative() ? APP : (location.origin + location.pathname);
    return { url: code ? base + '?room=' + encodeURIComponent(code) : base + '?join=1', code: code };
  }
  function hookInvite() {
    if (window.__lnInviteHooked || typeof window.copyInviteLink !== 'function') return;
    window.__lnInviteHooked = true;
    var orig = window.copyInviteLink;
    // Dicek saat diklik (bukan saat dimuat): jembatan Capacitor kadang baru siap belakangan.
    window.copyInviteLink = function () {
      if (!isNative()) return orig.apply(this, arguments);
      var o = inviteUrl();
      var text = o.code ? ('Gabung room LNMusic-ku yuk! Kode: ' + o.code + '\n' + o.url) : ('Gabung LNMusic yuk!\n' + o.url);
      lnShare({ title: 'Undangan LNMusic', text: text });
    };
  }

  // Tombol Bagikan di header pemutar layar penuh
  function addPlayerBtn() {
    var h = document.getElementById('fs-drag-header');
    if (!h || h.querySelector('#ln-share-fs')) return !!h;
    var heart = h.querySelector('button[onclick^="openAddToPlaylistModal"]');
    if (!heart) return false;
    var wrap = document.createElement('div');
    wrap.style.cssText = 'display:flex;align-items:center;gap:8px';
    var b = document.createElement('button');
    b.id = 'ln-share-fs'; b.type = 'button'; b.title = 'Bagikan'; b.setAttribute('aria-label', 'Bagikan');
    b.className = 'p-2.5 rounded-full bg-white/10 hover:bg-white/20 text-white transition';
    b.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/></svg>';
    b.onclick = function () { window.lnShareTrack(); };
    heart.parentNode.insertBefore(wrap, heart);
    wrap.appendChild(b); wrap.appendChild(heart);
    return true;
  }

  // ---------- TERIMA ----------
  function firstUrl(s) { var m = String(s || '').match(/https?:\/\/[^\s<>"']+/i); return m ? m[0].replace(/[).,;]+$/, '') : ''; }

  function handleIncoming(raw) {
    raw = String(raw || '').trim(); if (!raw) return;
    var url = firstUrl(raw);
    // 1) Link undangan room LNMusic -> langsung ke form gabung room
    if (url) {
      try {
        var u = new URL(url);
        if (/(^|\.)lnmusic\.(web\.id|vercel\.app)$/i.test(u.hostname) && u.searchParams.get('room')) {
          var code = u.searchParams.get('room').toUpperCase();
          if (typeof switchTab === 'function') switchTab('together');
          try { if (typeof switchCustomRoomTab === 'function') switchCustomRoomTab('join'); } catch (e) {}
          var ci = document.getElementById('jroom-code'); if (ci) ci.value = code;
          toast('Masukkan namamu untuk gabung Room ' + code + '!');
          return;
        }
      } catch (e) {}
    }
    // 2) Selain itu: tempel ke pencarian (link YouTube / YT Music langsung dikenali, teks biasa dicari sebagai judul lagu)
    var q = url || raw.replace(/\s+/g, ' ').slice(0, 120);
    try { if (typeof switchTab === 'function') switchTab('online'); } catch (e) {}
    var inp = document.getElementById('yt-search-input');
    if (!inp) return;
    inp.value = q;
    try { if (typeof handleRealtimeSearch === 'function') handleRealtimeSearch(q); } catch (e) {}
    try { inp.dispatchEvent(new Event('input', { bubbles: true })); } catch (e) {}
    toast(url ? 'Link dari app lain dibuka' : 'Mencari: ' + q.slice(0, 40));
  }

  var busy = false;
  function pull() {
    var P = plug(); if (!P || !P.getPending || busy) return;
    busy = true;
    Promise.resolve(P.getPending()).then(function (r) { if (r && r.text) handleIncoming(r.text); }, function () {}).then(function () { busy = false; });
  }

  function boot() {
    hookInvite();
    var n = 0, iv = setInterval(function () { if (addPlayerBtn() || ++n > 40) clearInterval(iv); }, 500);
    window.addEventListener('ln-share', pull);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) pull(); });
    // share yang membuka app dari kondisi mati: tunggu app selesai menyiapkan diri, lalu ambil (pull() diam kalau bukan APK)
    setTimeout(pull, 1200); setTimeout(pull, 3500);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
