/* LNMusic — layar sambutan (onboarding) = OPENING web.
   - Web HP/tablet saja (desktop tidak ada opening): tampil SETIAP web dibuka / di-refresh. Opening lama (#splash) sudah dihapus.
   - APK/Android: tetap SEKALI saja saat pertama kali dibuka.
   - Di web HP/tablet, tombol "Mulai"/"Lewati" sekalian masuk layar penuh.
   - Bisa digeser kiri/kanan (sentuh atau drag mouse).
   - 4 slide, ganti otomatis tiap ~3,5 dtk (berhenti kalau layar disentuh), bisa digeser manual.
   - Tombol "Lanjut" -> slide berikutnya; di slide terakhir jadi "Mulai". "Lewati" langsung menutup.
   - Buka lagi kapan saja dari console / tombol:  lnShowWelcome()
   - Reset di APK supaya muncul lagi:  localStorage.removeItem('ln_welcome_v1') */
(function () {
  'use strict';
  if (window.__lnWelcome) return;
  window.__lnWelcome = 1;

  var KEY = 'ln_welcome_v1', AUTO_MS = 3500, root = null, idx = 0, timer = 0, paused = false;

  var APK = false;
  try { APK = document.documentElement.classList.contains('ln-android'); } catch (e) {}
  // APK: sekali selamanya · web: SELALU tampil setiap dibuka / di-refresh
  function seen() { if (!APK) return false; try { return localStorage.getItem(KEY) === '1'; } catch (e) { return false; } }
  function mark() { if (!APK) return; try { localStorage.setItem(KEY, '1'); } catch (e) {} }

  var G = '#22d36a', G2 = '#17a34a';
  function svg(inner) {
    return '<svg viewBox="0 0 200 200" width="100%" height="100%" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + inner + '</svg>';
  }
  var ART = [
    // 1. Musik + nonton bareng
    svg('<circle cx="100" cy="100" r="86" fill="rgba(34,211,106,.10)"/><circle cx="100" cy="100" r="62" fill="rgba(34,211,106,.14)"/>' +
      '<rect x="48" y="62" width="104" height="70" rx="12" fill="#10281b" stroke="' + G + '" stroke-width="4"/>' +
      '<path d="M92 82l30 15-30 15z" fill="' + G + '"/>' +
      '<path d="M70 150h60" stroke="' + G2 + '" stroke-width="5"/>' +
      '<g fill="' + G + '"><circle cx="40" cy="48" r="6"/><circle cx="62" cy="42" r="6"/></g><path d="M46 48V28l22-6v20" stroke="' + G + '" stroke-width="4"/>' +
      '<g stroke="' + G + '" stroke-width="5"><path d="M164 52v22"/><path d="M174 44v38"/><path d="M184 56v14"/></g>'),
    // 2. Mini games
    svg('<circle cx="100" cy="100" r="86" fill="rgba(34,211,106,.10)"/><circle cx="100" cy="100" r="62" fill="rgba(34,211,106,.14)"/>' +
      '<path d="M58 78h84c14 0 24 12 26 28l4 26c2 14-12 22-24 14l-18-12H70l-18 12c-12 8-26 0-24-14l4-26c2-16 12-28 26-28z" fill="#10281b" stroke="' + G + '" stroke-width="4"/>' +
      '<path d="M72 96v20M62 106h20" stroke="' + G + '" stroke-width="6"/>' +
      '<circle cx="128" cy="98" r="6" fill="' + G + '"/><circle cx="144" cy="112" r="6" fill="' + G2 + '"/>' +
      '<path d="M100 44l4 10 10 4-10 4-4 10-4-10-10-4 10-4z" fill="' + G + '"/>'),
    // 3. Video call + playlist
    svg('<circle cx="100" cy="100" r="86" fill="rgba(34,211,106,.10)"/><circle cx="100" cy="100" r="62" fill="rgba(34,211,106,.14)"/>' +
      '<rect x="36" y="58" width="84" height="64" rx="12" fill="#10281b" stroke="' + G + '" stroke-width="4"/>' +
      '<path d="M120 80l36-18v62l-36-18z" fill="' + G + '"/>' +
      '<circle cx="78" cy="82" r="9" fill="' + G + '"/><path d="M60 110c2-10 10-15 18-15s16 5 18 15" stroke="' + G + '" stroke-width="4"/>' +
      '<rect x="46" y="134" width="108" height="30" rx="10" fill="#10281b" stroke="' + G2 + '" stroke-width="3"/>' +
      '<path d="M62 149h46" stroke="' + G + '" stroke-width="4"/><path d="M134 140v18M125 149h18" stroke="' + G + '" stroke-width="4"/>'),
    // 4. Offline
    svg('<circle cx="100" cy="100" r="86" fill="rgba(34,211,106,.10)"/><circle cx="100" cy="100" r="62" fill="rgba(34,211,106,.14)"/>' +
      '<path d="M100 40v78" stroke="' + G + '" stroke-width="7"/><path d="M72 92l28 28 28-28" stroke="' + G + '" stroke-width="7"/>' +
      '<path d="M54 140h92" stroke="' + G + '" stroke-width="7"/>' +
      '<circle cx="150" cy="54" r="22" fill="#10281b" stroke="' + G + '" stroke-width="4"/>' +
      '<path d="M140 64l20-20" stroke="' + G + '" stroke-width="4"/>' +
      '<path d="M141 52a14 14 0 0 1 18 0M145 57a8 8 0 0 1 10 0" stroke="' + G + '" stroke-width="3"/>')
  ];
  var SLIDES = [
    { t: 'Welcome to<br>LNMusic', d: 'Play music dan nonton bareng' },
    { t: 'Mini Games', d: 'Play mini games seru-seruan bareng orang terdekat' },
    { t: 'Video Call &amp; Playlist', d: 'Video call dan add playlist sesukamu' },
    { t: 'Lagu Offline', d: 'Play lagu offline, tanpa sinyal pun tetap jalan' }
  ];

  var CSS = '' +
    '#ln-welcome{position:fixed;inset:0;z-index:2147482000;display:flex;flex-direction:column;align-items:center;color:#f4f4f6;' +
    'font-family:"Plus Jakarta Sans",system-ui,sans-serif;background:radial-gradient(120% 70% at 50% 0%,#0f4d2a 0%,#082016 45%,#050507 100%);' +
    'padding:calc(env(safe-area-inset-top,0px) + 16px) 24px calc(env(safe-area-inset-bottom,0px) + 28px);transition:opacity .35s ease;touch-action:pan-y;overflow:hidden;user-select:none;-webkit-user-select:none}' +
    '#ln-welcome.out{opacity:0;pointer-events:none}' +
    '#ln-welcome .lw-top{width:100%;display:flex;justify-content:flex-end;min-height:36px}' +
    '#ln-welcome .lw-skip{background:rgba(255,255,255,.08);border:0;color:#d4d4d8;font:600 13px inherit;font-family:inherit;padding:8px 16px;border-radius:999px;cursor:pointer}' +
    '#ln-welcome .lw-track{flex:1;width:100%;max-width:420px;position:relative;min-height:0}' +
    '#ln-welcome .lw-slide{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:18px;opacity:0;transform:translateX(40px);transition:opacity .45s ease,transform .45s ease;pointer-events:none}' +
    '#ln-welcome .lw-slide.on{opacity:1;transform:none}' +
    '#ln-welcome .lw-slide.prev{transform:translateX(-40px)}' +
    '#ln-welcome .lw-art{width:min(62vw,240px);height:min(62vw,240px);max-height:34vh;max-width:34vh;aspect-ratio:1}' +
    '#ln-welcome .lw-logo{width:64px;height:64px;border-radius:18px;object-fit:contain;margin-bottom:-4px}' +
    '#ln-welcome h2{margin:0;font-size:28px;line-height:1.15;font-weight:800;letter-spacing:-.02em}' +
    '#ln-welcome p{margin:0;font-size:15px;line-height:1.5;color:#b5c4bb;max-width:290px}' +
    '#ln-welcome .lw-dots{display:flex;gap:8px;margin:8px 0 22px}' +
    '#ln-welcome .lw-dot{width:8px;height:8px;border-radius:999px;background:rgba(255,255,255,.25);transition:width .3s,background .3s;border:0;padding:0}' +
    '#ln-welcome .lw-dot.on{width:26px;background:' + G + '}' +
    '#ln-welcome .lw-btn{width:100%;max-width:420px;border:0;border-radius:18px;padding:16px;font:700 16px "Plus Jakarta Sans",system-ui,sans-serif;color:#04210f;background:' + G + ';' +
    'display:flex;align-items:center;justify-content:center;gap:10px;cursor:pointer;box-shadow:0 10px 30px rgba(34,211,106,.28)}' +
    '#ln-welcome .lw-btn:active{transform:scale(.98)}' +
    '#ln-welcome .lw-art svg{filter:drop-shadow(0 12px 34px rgba(34,211,106,.35));animation:lwFloat 4.2s ease-in-out infinite}' +
    '@keyframes lwFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}' +
    '#ln-welcome::before{content:"";position:absolute;width:460px;height:460px;left:50%;top:18%;transform:translateX(-50%);border-radius:50%;background:radial-gradient(closest-side,rgba(34,211,106,.22),transparent);pointer-events:none;animation:lwGlow 5s ease-in-out infinite}' +
    '@keyframes lwGlow{0%,100%{opacity:.55}50%{opacity:1}}' +
    '#ln-welcome .lw-top,#ln-welcome .lw-track,#ln-welcome .lw-dots,#ln-welcome .lw-btn{position:relative;z-index:1}' +
    '@media (min-width:768px){#ln-welcome h2{font-size:36px}#ln-welcome p{font-size:17px;max-width:360px}#ln-welcome .lw-art{width:300px;height:300px;max-width:38vh;max-height:38vh}#ln-welcome .lw-btn{max-width:360px}}' +
    '@media (prefers-reduced-motion:reduce){#ln-welcome .lw-art svg,#ln-welcome::before{animation:none}}' +
    '@media (prefers-reduced-motion:reduce){#ln-welcome .lw-slide,#ln-welcome{transition:none}}';

  function logoSrc() { return './icons/icon-192.png'; }

  function build() {
    var st = document.createElement('style'); st.id = 'ln-welcome-css'; st.textContent = CSS; document.head.appendChild(st);
    root = document.createElement('div'); root.id = 'ln-welcome'; root.setAttribute('role', 'dialog'); root.setAttribute('aria-label', 'Selamat datang di LNMusic');
    var slides = SLIDES.map(function (s, i) {
      return '<div class="lw-slide" data-i="' + i + '">' +
        (i === 0 ? '<img class="lw-logo" src="' + logoSrc() + '" alt="">' : '') +
        '<div class="lw-art">' + ART[i] + '</div><h2>' + s.t + '</h2><p>' + s.d + '</p></div>';
    }).join('');
    var dots = SLIDES.map(function (_, i) { return '<button class="lw-dot" data-d="' + i + '" aria-label="Slide ' + (i + 1) + '"></button>'; }).join('');
    root.innerHTML = '<div class="lw-top"><button class="lw-skip" type="button">Lewati</button></div>' +
      '<div class="lw-track">' + slides + '</div>' +
      '<div class="lw-dots">' + dots + '</div>' +
      '<button class="lw-btn" type="button"><span class="lw-btn-t">Lanjut</span>' +
      '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></button>';
    document.body.appendChild(root);

    root.querySelector('.lw-skip').onclick = function () { goFull(); close(); };
    root.querySelector('.lw-btn').onclick = function () { goFull(); if (idx >= SLIDES.length - 1) close(); else go(idx + 1, true); };
    root.querySelectorAll('.lw-dot').forEach(function (d) { d.onclick = function () { go(+d.getAttribute('data-d'), true); }; });

    // geser kiri/kanan (sentuh & drag mouse) + jeda saat ditekan
    var x0 = null;
    root.addEventListener('pointerdown', function (e) { if (e.button > 0) return; paused = true; x0 = e.clientX; });
    root.addEventListener('pointerup', function (e) {
      paused = false;
      if (x0 == null) return;
      var dx = e.clientX - x0; x0 = null;
      if (Math.abs(dx) > 50) go(dx < 0 ? Math.min(idx + 1, SLIDES.length - 1) : Math.max(idx - 1, 0), true);
    });
    root.addEventListener('pointercancel', function () { paused = false; x0 = null; });
    document.addEventListener('visibilitychange', onVis);
    document.addEventListener('keydown', onKey);
  }
  function onKey(e) {
    if (!root) return;
    if (e.key === 'ArrowRight' || e.key === 'Enter') { if (idx >= SLIDES.length - 1) { if (e.key === 'Enter') close(); } else go(idx + 1, true); }
    else if (e.key === 'ArrowLeft') go(Math.max(idx - 1, 0), true);
    else if (e.key === 'Escape') close();
  }
  // Layar penuh khusus web HP/tablet. Harus dipanggil langsung dari klik tombol (gestur pengguna).
  function goFull() {
    try {
      var d = document, el = d.documentElement;
      if (d.fullscreenElement || d.webkitFullscreenElement) return;
      if (!matchMedia('(pointer: coarse)').matches) return;                                   // desktop: tidak perlu
      if (matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches || navigator.standalone) return; // PWA/APK sudah penuh
      var f = el.requestFullscreen || el.webkitRequestFullscreen;
      if (f) { var p = f.call(el, { navigationUI: 'hide' }); if (p && p.catch) p.catch(function () {}); }
    } catch (e) {}
  }
  function onVis() { paused = document.hidden; }

  function go(n, manual) {
    var prev = idx; idx = n;
    root.querySelectorAll('.lw-slide').forEach(function (el) {
      var i = +el.getAttribute('data-i');
      el.classList.toggle('on', i === n);
      el.classList.toggle('prev', i < n);
    });
    root.querySelectorAll('.lw-dot').forEach(function (el) { el.classList.toggle('on', +el.getAttribute('data-d') === n); });
    root.querySelector('.lw-btn-t').textContent = n >= SLIDES.length - 1 ? 'Mulai' : 'Lanjut';
    if (manual) restart();
  }

  function restart() {
    clearInterval(timer);
    timer = setInterval(function () {
      if (paused || !root) return;
      if (idx < SLIDES.length - 1) go(idx + 1, false);   // di slide terakhir berhenti, tunggu tombol "Mulai"
      else clearInterval(timer);
    }, AUTO_MS);
  }

  function close() {
    mark(); clearInterval(timer);
    document.removeEventListener('visibilitychange', onVis); document.removeEventListener('keydown', onKey);
    if (!root) return;
    var r = root; root = null;
    r.classList.add('out');
    setTimeout(function () { if (r.parentNode) r.parentNode.removeChild(r); var s = document.getElementById('ln-welcome-css'); if (s) s.remove(); }, 400);
  }

  function show() {
    if (root) return;
    if (!document.body) return document.addEventListener('DOMContentLoaded', show);
    build(); go(0, false); restart();
  }

  window.lnShowWelcome = show;

  // Setiap refresh/buka ulang di web HP/tablet: sentuhan PERTAMA di mana saja langsung masuk layar penuh.
  // (Browser melarang fullscreen otomatis tanpa sentuhan, jadi ini cara paling dekat dengan "otomatis".)
  (function autoFull() {
    var ok = false;
    try { ok = matchMedia('(pointer: coarse)').matches && !!(document.documentElement.requestFullscreen || document.documentElement.webkitRequestFullscreen); } catch (e) {}
    if (!ok) return;
    function fire() {
      var d = document;
      if (d.fullscreenElement || d.webkitFullscreenElement) return off();
      goFull();
      // berhenti setelah benar-benar penuh; kalau ditolak browser, coba lagi di sentuhan berikutnya
      setTimeout(function () { if (d.fullscreenElement || d.webkitFullscreenElement) off(); }, 400);
    }
    function off() { ['click', 'touchend'].forEach(function (t) { document.removeEventListener(t, fire, true); }); }
    ['click', 'touchend'].forEach(function (t) { document.addEventListener(t, fire, true); });
  })();
  // Hanya HP/tablet (layar sentuh) dan APK. Desktop tidak menampilkan opening (sama seperti sebelumnya).
  // Web: setiap refresh · APK: sekali selamanya.
  var touch = false;
  try { touch = matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent); } catch (e) {}
  if (touch && !seen()) {
    // tunggu splash peluncuran APK (#ln-launch) selesai supaya tidak menumpuk
    var wait = function () { if (document.getElementById('ln-launch')) setTimeout(wait, 200); else show(); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wait); else wait();
  }
})();
