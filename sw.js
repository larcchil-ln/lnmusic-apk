/* LNMusic service worker
 * - Shell aplikasi (HTML, ln-*.js, manifest, ikon) di-cache supaya UI tetap terbuka saat sinyal jelek/offline.
 * - Halaman & kode sendiri: network-first (deploy baru langsung terlihat), cache sebagai cadangan.
 * - CDN (Tailwind, Lucide, PeerJS, font): stale-while-revalidate.
 * - TIDAK menyentuh: /api/*, YouTube, signaling PeerJS, LRCLIB, atau request non-GET.
 * Naikkan VERSION setiap kali daftar SHELL berubah.
 */
const VERSION = 'v63-watch-plus';
const SHELL_CACHE = 'lnmusic-shell-' + VERSION;
const CDN_CACHE = 'lnmusic-cdn-' + VERSION;
const SHELL = [
  '/',
  '/index.html',
  '/ln-orient.js',
  '/ln-core.js',
  '/ln-android.css',
  '/ln-redesign.css',
  '/ln-pages.css',
  '/ln-spotnav.css',
  '/ln-bareng-app.css',
  '/ln-float.css',
  '/ln-plusnav.css',
  '/ln-plusnav.js',
  '/ln-chatpush.js',
  '/ln-guard.js',
  '/ln-extras.js',
  '/ln-nav.js',
  '/ln-paste.js',
  '/ln-rooms.js',
  '/ln-live.js',
  '/ln-apk.js',
  '/ln-playlist-io.js',
  '/ln-game.js',
  '/ln-draw.js',
  '/ln-flappy.js',
  '/ln-pernah.js',
  '/ln-tod.js',
  '/ln-ular.js',
  '/ln-hockey.js',
  '/ln-artist.js',
  '/ln-roomtop.js',
  '/ln-media.js',
  '/ln-photobooth-fx.js',
  '/ln-photobooth.js',
  '/ln-gamegrid.js',
  '/ln-desktop.js',
  '/ln-trending.js',
  '/ln-playlist-plus.js',
  '/ln-playlist-edit.js',
  '/ln-native.js',
  '/ln-roomnotif.js',
  '/ln-android.js',
  '/ln-local.js',
  '/ln-offline-ui.js',
  '/ln-offline-v2.js',
  '/ln-minilyrics.js',
  '/ln-redesign.js',
  '/ln-bareng-app.js',
  '/ln-mixes.js',
  '/ln-lyrics-id.js',
  '/ln-offline-video.js',
  '/ln-offline-stream.js',
  '/ln-sync-video.js',
  '/ln-watch-plus.js',
  '/ln-push.js',
  '/ln-welcome.js',
  '/ln-float.js',
  '/manifest.webmanifest',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-maskable-512.png',
  '/icons/apple-touch-icon.png',
  '/icons/splash-logo.png'
];
const CDN_HOSTS = [
  'cdn.tailwindcss.com',
  'unpkg.com',
  'cdn.jsdelivr.net',
  'storage.googleapis.com',
  'fonts.googleapis.com',
  'fonts.gstatic.com'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then(cache =>
      // Satu file gagal (mis. belum ada di server) tidak boleh menggagalkan seluruh install.
      Promise.all(SHELL.map(url => cache.add(new Request(url, { cache: 'reload' })).catch(() => {})))
    ).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys
        .filter(k => k.startsWith('lnmusic-') && k !== SHELL_CACHE && k !== CDN_CACHE)
        .map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('message', event => {
  if (event.data === 'SKIP_WAITING') self.skipWaiting();
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // File APK besar: langsung ke jaringan, jangan di-cache / jangan ikut logika navigasi
  if (/\.apk$/i.test(url.pathname)) return;

  // Navigasi (buka halaman): network-first, cadangan dari cache.
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then(res => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(SHELL_CACHE).then(c => c.put('/index.html', copy));
          }
          return res;
        })
        .catch(() => caches.match('/index.html').then(r => r || caches.match('/')))
    );
    return;
  }

  // File milik sendiri (ln-*.js, ikon, manifest): stale-while-revalidate.
  if (url.origin === self.location.origin) {
    if (url.pathname.startsWith('/api/')) return;
    // Kode (js/html/manifest): network-first, supaya deploy baru tidak tertahan versi lama
    // dan index.html tidak pernah berpasangan dengan ln-*.js yang usang. Ikon: stale-while-revalidate.
    const isIcon = url.pathname.startsWith('/icons/');
    event.respondWith(isIcon ? staleWhileRevalidate(req, SHELL_CACHE) : networkFirst(req, SHELL_CACHE));
    return;
  }

  // CDN yang dikenal: stale-while-revalidate.
  if (CDN_HOSTS.includes(url.hostname)) {
    event.respondWith(staleWhileRevalidate(req, CDN_CACHE));
  }
  // Selain itu (YouTube, PeerJS, LRCLIB, dll): biarkan langsung ke jaringan.
});

function staleWhileRevalidate(req, cacheName) {
  return caches.open(cacheName).then(cache =>
    cache.match(req).then(cached => {
      const network = fetch(req)
        .then(res => {
          // Simpan respons normal maupun opaque (script/font lintas origin).
          if (res && (res.ok || res.type === 'opaque')) cache.put(req, res.clone());
          return res;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
}

function networkFirst(req, cacheName) {
  return fetch(req)
    .then(res => {
      if (res && res.ok) { const copy = res.clone(); caches.open(cacheName).then(c => c.put(req, copy)); }
      return res;
    })
    .catch(() => caches.match(req, { ignoreSearch: true }));
}
