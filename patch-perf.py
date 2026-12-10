#!/usr/bin/env python3
"""LNMusic — optimasi performa APK (hanya salinan www di dalam APK; repo web tidak tersentuh).

1) Game & fitur sekunder TIDAK lagi memblokir tampilan awal.
   Sepuluh skrip game (~350 KB) dulunya dimuat berurutan sebelum layar siap. Sekarang dimuat di belakang
   layar beberapa detik setelah beranda tampil (dan setelah Welcome ditutup), dengan URUTAN yang sama.
   Pesan game dari teman yang masuk lebih awal (GAME/DRAW/FLAPPY/PERNAH/TOD/ULAR/HOCKEY/PHOTO) ditahan
   di antrean lalu diputar ulang begitu skripnya siap, jadi undangan tidak hilang.

2) Kurangi efek blur yang mahal di GPU.
   - Nav bawah, app bar & mini player (tampilan APK "melayang") dibuat SOLID tanpa blur sama sekali.
     Blur pada bar yang menempel di atas konten yang di-scroll dihitung ulang tiap frame di WebView,
     itu yang membuat ketuk tab & scroll terasa tertunda / tidak seperti native.
   - Animasi fade pindah tab (.ln-tab-in) dimatikan di APK: tab langsung tampil.
   - Beranda (ln-float.js) tidak lagi dibangun ulang total tiap kali kembali ke tab Beranda.
   - Panel/dock panggilan: 24px -> 10px.
   - Gambar latar sampul yang di-blur besar (64/38/30/26/22px): radius dipangkas sekitar setengah.
   Kartu .glass di tampilan baru sudah tanpa blur dari CSS aslinya, jadi tidak disentuh.

4) Pindah tab terasa instan: ikon nav aktif seketika (tanpa transisi 200 ms), tanpa paksa-reflow & fade,
   nav/mini player diberi layer sendiri.
5) Mini player (#ln-mini) disembunyikan otomatis selama belum ada lagu yang dipilih; ruang bawah konten ikut mengecil.
6) Wallpaper layar call di Chat (#cl) = call-bg.jpg (di samping skrip ini) -> www/icons/wp-call.jpg.

7) Kartu "Pasang di layar utama" (Pengaturan) disembunyikan di APK.
8) Beranda: data trending & rak lagu pakai cache dulu (tampil seketika) lalu disegarkan di belakang layar,
   tidak lagi kosong "Memuat..." tiap cache lewat 10 menit / 6 jam.
9) Cari di Beranda: menutup pencarian (tombol X di atas) ikut mengosongkan kolom cari & hasilnya.

10) Room: kartu game tidak lagi tampil menumpuk ke bawah dulu sebelum jadi grid (disembunyikan sampai
    ln-gamegrid.js menatanya; penataan dipicu seketika saat kartu muncul, bukan menunggu polling 1 dtk).

11) Video call: tanpa border merah di layar kecil; mulai di 720p dan pemrosesan 75% (naik sendiri kalau HP kuat),
    efek "Beauty" (cerah + haluskan lembut, murni kanvas, tanpa model ML) aktif sejak awal, pratinjau tidak dicermin.

Dijalankan di folder project, SEBELUM `npx cap sync android` dan sebelum minify:
    python3 ../patch-perf.py .
Aman dijalankan berulang (ditandai id elemen)."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
index = root / "www" / "index.html"
if not index.exists():
    print("::warning::patch-perf: www/index.html tidak ada, dilewati")
    raise SystemExit(0)

h = index.read_text(encoding="utf-8")
n0 = len(h)

# Urutan ASLI di index.html (gamegrid harus paling akhir karena menata kartu game yang dibuat game lain)
GAMES = ["ln-game.js", "ln-draw.js", "ln-flappy.js", "ln-pernah.js", "ln-tod.js", "ln-ular.js",
         "ln-hockey.js", "ln-blockbuster.js", "ln-zfruit.js", "ln-pesawat.js", "ln-juleha.js", "ln-ludow.js", "ln-photobooth-fx.js", "ln-photobooth.js", "ln-gamegrid.js"]
RECV = ["lnGameRecv", "lnDrawRecv", "lnFlappyRecv", "lnPernahRecv", "lnTodRecv", "lnUlarRecv",
        "lnHockeyRecv", "lnLudowRecv", "lnPhotoRecv"]

# ---------------------------------------------------------------- 1) tunda game
LOADER = r'''<script id="ln-lazy-games">(function(){
  var L = %s;
  var R = %s;
  var q = [], started = false, done = false;
  // Stub penerima pesan: tahan pesan game yang datang sebelum skripnya siap, lalu putar ulang.
  R.forEach(function (n) {
    window[n] = function () { if (done) return; q.push([n, [].slice.call(arguments)]); start(); };
  });
  function flush() {
    done = true;
    if (!window.__lnGameGrid) document.documentElement.classList.add('ln-gg-off');
    q.splice(0).forEach(function (it) {
      try { var f = window[it[0]]; if (typeof f === 'function') f.apply(window, it[1]); } catch (e) {}
    });
  }
  function start() {
    if (started) return; started = true;
    var i = 0;
    (function next() {
      if (i >= L.length) return flush();
      var s = document.createElement('script');
      s.src = './' + L[i++];
      s.onload = s.onerror = next;      // berurutan, seperti urutan asli di halaman
      document.body.appendChild(s);
    })();
  }
  function arm() {
    if (document.getElementById('ln-welcome')) return setTimeout(arm, 800);   // tunggu Welcome ditutup
    if (window.requestIdleCallback) requestIdleCallback(start, { timeout: 6000 }); else setTimeout(start, 3000);
  }
  function boot() { setTimeout(arm, 4000); }      // setelah preload chat (2,5 dtk) supaya tidak berebut CPU
  if (document.readyState === 'complete') boot(); else window.addEventListener('load', boot);
})();</script>
''' % (str(GAMES).replace('"', "'"), str(RECV).replace('"', "'"))

if "ln-lazy-games" not in h:
    removed = []
    for name in GAMES:
        pat = r'[ \t]*<script\s+src="\./%s(?:\?[^"]*)?"\s*>\s*</script>[ \t]*\n?' % re.escape(name)
        h, n = re.subn(pat, "", h, count=1)
        if n:
            removed.append(name)
    if len(removed) == len(GAMES):
        k = h.rfind("</body>")
        if k >= 0:
            h = h[:k] + LOADER + h[k:]
            print("patch-perf: %d skrip game ditunda (%s)" % (len(removed), ", ".join(removed)))
        else:
            print("::warning::patch-perf: </body> tidak ditemukan, penundaan game dilewati")
            h = None
    else:
        # Jangan setengah-setengah: kalau ada yang tidak ditemukan, batalkan agar fitur tidak rusak.
        print("::warning::patch-perf: hanya %d/%d skrip game ditemukan, penundaan dibatalkan "
              "(markup index.html berubah?)" % (len(removed), len(GAMES)))
        h = None
    if h is None:
        h = index.read_text(encoding="utf-8")

# ---------------------------------------------------------------- 2) kurangi blur
# :root:root:root menaikkan spesifisitas supaya menang atas aturan !important milik CSS asli.
CSS = r'''<style id="ln-perf-css">
/* bar yang selalu terlihat di atas konten yang di-scroll: TANPA blur di APK (solid), supaya ketuk & scroll mulus */
:root:root:root #ln-top,
:root:root:root .ln-offline-player{-webkit-backdrop-filter:blur(8px)!important;backdrop-filter:blur(8px)!important}
:root:root:root.ln-android #ln-mnav,
:root:root:root.ln-android #ln-appbar,
:root:root:root.ln-android #ln-mini,
:root:root:root.ln-android .ln-offline-player,
:root:root:root.ln-android .lf-pill.ghost,
:root:root:root.ln-android .lf-count{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
:root:root:root.ln-android{--a-nav-h:58px}
:root:root:root.ln-android{--ln-bar:rgba(18,18,18,.9)}
:root:root:root.ln-android #ln-mnav{background:var(--ln-bar)!important;border:0!important;box-shadow:none!important;contain:layout paint style}
:root:root:root.ln-android.ln-nomini #ln-mnav{border-top:1px solid rgba(255,255,255,.07)!important}
/* penanda tab aktif: garis hijau tipis di tepi atas (kotak, tanpa sudut membulat) */
:root:root:root.ln-android #ln-mnav .mnav{position:relative}
:root:root:root.ln-android #ln-mnav .mnav:is(.on,.text-rose-400,.text-rose-300)::after{content:""!important;display:block!important;position:absolute;top:0;left:50%;width:28px;height:3px;margin-left:-14px;background:#22d36a;border-radius:0}
/* mini player: kartu melayang sendiri, ada jarak & garis tepi supaya tidak menyatu dengan nav */
:root:root:root.ln-android #ln-mini{background:var(--ln-bar)!important;bottom:calc(var(--a-nav-h) + env(safe-area-inset-bottom))!important;left:0!important;right:0!important;border:0!important;border-top:1px solid rgba(110,255,170,.18)!important;border-bottom:1px solid rgba(255,255,255,.06)!important;border-radius:0!important;box-shadow:none!important;contain:layout style}
:root:root:root.ln-android #ln-mini #player-thumb,
:root:root:root.ln-android #ln-mini div[onclick="openFullscreenPlayer()"]{border-radius:0!important}
/* mini player tab Offline: sama seperti mini player utama (kotak, penuh lebar, menempel di atas nav) */
:root:root:root.ln-android #ln-offline-player,
:root:root:root.ln-android .ln-offline-player{background:var(--ln-bar)!important;bottom:calc(var(--a-nav-h) + env(safe-area-inset-bottom))!important;left:0!important;right:0!important;width:auto!important;max-width:none!important;margin:0!important;border:0!important;border-top:1px solid rgba(110,255,170,.18)!important;border-bottom:1px solid rgba(255,255,255,.06)!important;border-radius:0!important;box-shadow:none!important;contain:layout style}
:root:root:root.ln-android .ln-offline-player .ln-player-art,
:root:root:root.ln-android .ln-offline-player .ln-player-top>button,
:root:root:root.ln-android .ln-offline-player .ln-player-top .ln-player-expand{border-radius:0!important}
:root:root:root.ln-android .ln-offline-player .ln-player-meta{pointer-events:none!important;-webkit-user-select:none!important;user-select:none!important;-webkit-touch-callout:none!important}
/* mini player tab Offline (ln-offline-v2.js, #ln-v2-mini): sama persis dengan mini player utama, warna mood cover dimatikan */
:root:root:root.ln-android #ln-v2-mini{background:var(--ln-bar)!important;background-image:none!important;bottom:calc(var(--a-nav-h) + env(safe-area-inset-bottom))!important;left:0!important;right:0!important;border:0!important;border-top:1px solid rgba(110,255,170,.18)!important;border-bottom:1px solid rgba(255,255,255,.06)!important;border-radius:0!important;box-shadow:none!important;transition:none!important;contain:layout style}
:root:root:root.ln-android #ln-v2-mini .v2-art,
:root:root:root.ln-android #ln-v2-mini .v2-art *{border-radius:0!important}
:root:root:root.ln-android #ln-v2-mini #ln-v2-mp{background:#22d36a!important;color:#04210f!important}
:root:root:root.ln-android #ln-v2-mini .v2-bar u{background:#22d36a!important}
:root:root:root.ln-android #ln-v2-mini .v2-ri small{color:#93a59a!important}
:root:root:root.ln-android #ln-v2-mini .v2-ri{pointer-events:none!important;-webkit-user-select:none!important;user-select:none!important;-webkit-touch-callout:none!important}
/* tab Room: kartu header "Koneksi Realtime / Dengerin Musik & Nonton Film Bareng" disembunyikan; "Room Aktif" dipindah ke bawah tile "Room Kita" */
:root:root:root.ln-android #ln-together-head{display:none!important}
:root:root:root.ln-android #lr-start.lb > #ln-live{order:6!important;margin:0!important}
/* dalam room: tombol ubah nama = ikon edit modern (square-pen), tombol keluar room = tampil langsung di header (di luar menu titik tiga), gaya modern + ikon */
:root:root:root.ln-android #btn-rename-room{width:34px;height:34px;padding:0!important;border-radius:11px!important;background:rgba(255,255,255,.07)!important;border:1px solid rgba(255,255,255,.12)!important;color:#e8f5ee!important;transition:background .15s,color .15s,transform .12s;-webkit-tap-highlight-color:transparent}
:root:root:root.ln-android #btn-rename-room:not(.hidden){display:inline-grid;place-items:center}
:root:root:root.ln-android #btn-rename-room svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
:root:root:root.ln-android #btn-rename-room:active{transform:scale(.92);background:rgba(34,211,106,.16)!important;color:#22d36a!important;border-color:rgba(34,211,106,.4)!important}
:root:root:root.ln-android #btn-leave-room{display:inline-flex!important;align-items:center;gap:8px;height:44px;margin:0;padding:0 14px!important;border-radius:14px!important;font-size:.82rem!important;font-weight:700!important;white-space:nowrap;color:#ff7b8c!important;background:rgba(255,77,100,.12)!important;border:1px solid rgba(255,77,100,.3)!important;-webkit-tap-highlight-color:transparent;transition:background .15s,transform .12s}
:root:root:root.ln-android .lr-actions{flex-wrap:wrap!important}
:root:root:root.ln-android #btn-leave-room::before{content:"";flex:none;width:18px;height:18px;background:currentColor;-webkit-mask:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4'/><path d='m16 17 5-5-5-5'/><path d='M21 12H9'/></svg>") center/contain no-repeat;mask:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4'/><path d='m16 17 5-5-5-5'/><path d='M21 12H9'/></svg>") center/contain no-repeat}
:root:root:root.ln-android #btn-leave-room:active{background:rgba(255,77,100,.24)!important;transform:scale(.98)}
/* judul & artis di mini player hanya teks: tidak bisa diketuk / diseleksi */
:root:root:root.ln-android #ln-mini #player-title,
:root:root:root.ln-android #ln-mini #player-artist,
:root:root:root.ln-android #ln-mini #player-source-badge{pointer-events:none!important;-webkit-user-select:none!important;user-select:none!important;-webkit-touch-callout:none!important}
:root:root:root.ln-android #ln-mnav .mnav{padding:0!important;align-items:center!important;justify-content:center!important}
:root:root:root.ln-android #ln-mnav .mnav .ic{width:31px!important;height:31px!important;stroke-width:1.9!important}
/* badge Chat: di sudut kanan-atas ikon, di bawah garis penanda tab aktif */
:root:root:root.ln-android #mob-nav-chat .ln-cb{top:7px!important;left:calc(50% + 7px)!important;right:auto!important}
:root:root:root.ln-android #ln-appbar{background:#0b130e!important}
:root:root:root.ln-android .lf-pill.ghost{background:rgba(40,52,45,.95)!important}
:root:root:root.ln-android .lf-count{background:rgba(0,0,0,.7)!important}
/* pindah tab: tampil seketika (fade 140ms terasa seperti jeda) */
:root:root:root.ln-android .ln-tab-in{animation:none!important}
/* ketuk nav: respons langsung, tanpa sorotan/tunda bawaan WebView */
:root:root:root.ln-android #ln-mnav .mnav{-webkit-tap-highlight-color:transparent;touch-action:manipulation}
/* panel/dock panggilan: hanya tampil saat dipakai */
:root:root:root .vc-dock,
:root:root:root #vc-emote-bar,
:root:root:root #vc-fx,
:root:root:root .ln-qd-panel{-webkit-backdrop-filter:blur(10px)!important;backdrop-filter:blur(10px)!important}
/* gambar sampul yang di-blur besar: radius dipangkas (biaya naik sebanding radius) */
:root:root:root #room-active-area::before{filter:blur(28px) saturate(1.5)!important}
:root:root:root .pg-detail .pg-detail-h::before{filter:blur(18px) saturate(1.35)!important}
:root:root:root .np-bg{filter:blur(16px) saturate(1.35) brightness(.62)!important}
:root:root:root .ar-bg{filter:blur(14px) saturate(1.3) brightness(.7)!important}
:root:root:root .lnh-art .bgi{filter:blur(14px) brightness(.75)!important}
/* nav: status aktif langsung, tanpa transisi; layer sendiri supaya tidak ikut dilukis ulang saat scroll */
:root:root:root.ln-android #ln-mnav .mnav,
:root:root:root.ln-android #ln-mnav .mnav .ic{transition:none!important;animation:none!important}
:root:root:root.ln-android #ln-mnav .mnav:active .ic{transform:scale(.9)!important}
:root:root:root.ln-android #ln-mnav,
:root:root:root.ln-android #ln-mini{will-change:transform}
/* ruang bawah konten: nav + kartu mini player melayang */
:root:root:root.ln-android main{padding-bottom:calc(var(--a-nav-h) + 84px + env(safe-area-inset-bottom))!important}
/* mini player: sembunyi selama belum ada lagu; ruang bawah konten menyesuaikan */
:root:root:root.ln-android #ln-install-card{display:none!important}
/* video call: layar kecil bersih, tanpa border merah */
:root:root:root #vc.mini,:root:root:root #vc.swapped #vc-grid{border:0!important}
/* kartu game yang belum ditata ke grid "Semua game": sembunyikan (cadangan: html.ln-gg-off bila ln-gamegrid.js tak termuat) */
:root:root:root:not(.ln-gg-off) #room-active-area > :is(#ld-card,#fl-card,#pn-card,#td-card,#ut-card,#pb-card,#hk-card,#bb-card,#zf-card,#pw-card,#jy-card,#lw-card){display:none!important}
:root:root:root.ln-nomini #ln-mini{display:none!important}
:root:root:root.ln-android.ln-nomini main{padding-bottom:calc(var(--a-nav-h,64px) + 28px + env(safe-area-inset-bottom))!important}
</style>
<script id="ln-mini-pre">document.documentElement.classList.add('ln-nomini')</script>
'''

if "ln-perf-css" not in h:
    k = h.rfind("</head>")
    if k >= 0:
        h = h[:k] + CSS + h[k:]
        print("patch-perf: CSS pengurang blur dipasang")
    else:
        print("::warning::patch-perf: </head> tidak ditemukan, CSS blur dilewati")


# ---------------------------------------------------------------- 2b) mini player: teks judul/artis tidak bisa diketuk
# Aslinya seluruh blok (cover + judul + artis) punya onclick=openFullscreenPlayer(). Di APK hanya cover yang membuka layar penuh.
TI_OLD = '<div onclick="openFullscreenPlayer()" class="flex items-center gap-3 flex-1 md:w-1/3 min-w-0 cursor-pointer group">'
TI_NEW = '<div class="flex items-center gap-3 flex-1 md:w-1/3 min-w-0 group">'
TH_OLD = '<div class="relative w-11 h-11 md:w-12 md:h-12 rounded-xl overflow-hidden bg-zinc-900 border border-white/15 shrink-0 shadow-lg">'
TH_NEW = '<div onclick="openFullscreenPlayer()" class="relative w-11 h-11 md:w-12 md:h-12 rounded-xl overflow-hidden bg-zinc-900 border border-white/15 shrink-0 shadow-lg cursor-pointer">'
if TI_NEW in h:
    print("patch-perf: mini player teks sudah non-klik")
elif h.count(TI_OLD) == 1 and h.count(TH_OLD) == 1:
    h = h.replace(TI_OLD, TI_NEW).replace(TH_OLD, TH_NEW)
    print("patch-perf: judul/artis mini player tidak bisa diketuk (hanya cover -> layar penuh)")
else:
    print("::warning::patch-perf: markup mini player tidak cocok, penguncian klik teks dilewati")

# ---------------------------------------------------------------- 2c) dalam room: tombol "Ubah nama" -> ikon edit modern
RN_OLD = 'text-[11px] font-bold text-white">\u270f\ufe0f Ubah nama</button>'
RN_NEW = ('text-[11px] font-bold text-white" aria-label="Ubah nama room"><svg viewBox="0 0 24 24" aria-hidden="true">'
          '<path d="M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>'
          '<path d="M18.4 2.6a2.1 2.1 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg></button>')
if 'aria-label="Ubah nama room"><svg' in h:
    print("patch-perf: ikon ubah nama room sudah dipasang")
elif h.count(RN_OLD) == 1:
    h = h.replace(RN_OLD, RN_NEW)
    print("patch-perf: tombol Ubah nama room -> ikon edit modern")
else:
    print("::warning::patch-perf: tombol Ubah nama room tidak cocok, dilewati")

# ---------------------------------------------------------------- 3) beranda tidak dibangun ulang tiap pindah tab
# ln-float.js memanggil render(true) 30 ms setelah SETIAP kembali ke Beranda: seluruh innerHTML beranda
# (hero, rak Mix, daftar library + puluhan gambar) dibuang & dibuat ulang tepat saat animasi pindah tab.
# render(false) sudah punya 'sig' (hanya render ulang kalau data berubah); status mode-cari ditambahkan ke sig.
fl = root / "www" / "ln-float.js"
if fl.exists():
    f = fl.read_text(encoding="utf-8")
    A = "if (tab === 'online') setTimeout(function () { render(true); }, 30);"
    B = "var sig = [hl.map("
    if "/*ln-perf*/" in f:
        print("patch-perf: ln-float.js sudah dipatch")
    elif A in f and B in f:
        f = f.replace(A, "if (tab === 'online') setTimeout(function () { render(false); }, 0); /*ln-perf*/")
        f = f.replace(B, "var sig = [H.classList.contains('lf-search') ? 's' : '', hl.map(", 1)
        fl.write_text(f, encoding="utf-8")
        print("patch-perf: ln-float.js -> render ulang beranda hanya jika data berubah")
    else:
        print("::warning::patch-perf: pola ln-float.js tidak ditemukan, dilewati (markup berubah?)")
else:
    print("::warning::patch-perf: www/ln-float.js tidak ada, dilewati")


if h != index.read_text(encoding="utf-8"):
    index.write_text(h, encoding="utf-8")   # simpan langkah 1-2 sebelum langkah berikutnya membaca ulang

# ---------------------------------------------------------------- 3b) ln-offline-ui.js: hanya cover membuka layar penuh
ou = root / "www" / "ln-offline-ui.js"
if ou.exists():
    f = ou.read_text(encoding="utf-8")
    A = "if (e.target.closest('button')) return; open();"
    if "/*ln-perf-off*/" in f:
        print("patch-perf: ln-offline-ui.js sudah dipatch")
    elif A in f:
        ou.write_text(f.replace(A, "if (!e.target.closest('.ln-player-art')) return; open(); /*ln-perf-off*/"), encoding="utf-8")
        print("patch-perf: mini player Offline -> hanya cover membuka layar penuh")
    else:
        print("::warning::patch-perf: pola ln-offline-ui.js tidak ditemukan, dilewati")

# ---------------------------------------------------------------- 3c) ln-offline-v2.js: mini player Offline, hanya cover membuka layar penuh
o2 = root / "www" / "ln-offline-v2.js"
if o2.exists():
    f = o2.read_text(encoding="utf-8")
    A = '<div class="v2-mini-main" data-act="np"><span class="v2-art" id="ln-v2-mart">'
    B = '<div class="v2-mini-main"><span class="v2-art" id="ln-v2-mart" data-act="np">'
    if B in f:
        print("patch-perf: ln-offline-v2.js sudah dipatch")
    elif A in f:
        o2.write_text(f.replace(A, B), encoding="utf-8")
        print("patch-perf: mini player Offline (v2) -> hanya cover membuka layar penuh")
    else:
        print("::warning::patch-perf: markup mini player ln-offline-v2.js tidak cocok, dilewati")

# ---------------------------------------------------------------- 4) ln-nav.js: tanpa paksa-reflow + fade tiap pindah tab
nv = root / "www" / "ln-nav.js"
if nv.exists():
    f = nv.read_text(encoding="utf-8")
    A = "el.classList.remove('ln-tab-in'); void el.offsetWidth; el.classList.add('ln-tab-in');"
    FIT = "setInterval(fit, 1000);"
    if "/*ln-perf*/" in f:
        pass
    elif A in f:
        f = f.replace(A, "/*ln-perf*/")
        if FIT in f:   # timer 1 dtk: lewati saat layar mati / tidak ada video call (hemat CPU & baterai)
            f = f.replace(FIT, "setInterval(function () { if (!document.hidden && document.querySelector('#vc video, #vc-self')) fit(); }, 1000);")
        nv.write_text(f, encoding="utf-8")
        print("patch-perf: ln-nav.js tanpa paksa-reflow saat pindah tab")
    else:
        print("::warning::patch-perf: pola ln-nav.js tidak ditemukan, dilewati")

# ---------------------------------------------------------------- 5) mini player auto-hide
h = index.read_text(encoding="utf-8")
if "ln-mini-auto" not in h:
    MINI = r"""<script id="ln-mini-auto">(function(){
  var H = document.documentElement, last = null;
  function has(){ try { return !!currentTrack || !!(window.lnLastTrack && window.lnLastTrack.hasPending && window.lnLastTrack.hasPending()); } catch (e) { return false; } }
  function sync(){ var v = !has(); if (v === last) return; last = v; H.classList.toggle('ln-nomini', v); }
  function hook(){ return window.lnWrapOnce && window.lnWrapOnce('playTrack', 'mini-auto', function(o){
    return function(){ var r = o.apply(this, arguments); sync(); return r; }; }); }
  function start(){
    if (!hook()) { var n = 0, t = setInterval(function(){ if (hook() || ++n > 40) clearInterval(t); }, 250); }
    sync();
    if (window.lnPoll) window.lnPoll(sync, 500); else setInterval(sync, 800);
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();</script>
"""
    k = h.rfind("</body>")
    if k >= 0:
        h = h[:k] + MINI + h[k:]
        index.write_text(h, encoding="utf-8")
        print("patch-perf: mini player auto-hide dipasang")
    else:
        print("::warning::patch-perf: </body> tidak ditemukan, auto-hide mini dilewati")

# ---------------------------------------------------------------- 5b) geser ke atas pada mini player = buka layar penuh
h = index.read_text(encoding="utf-8")
if "ln-mini-swipe" not in h:
    SWIPE = r"""<script id="ln-mini-swipe">(function(){
  var css = document.createElement('style');
  css.textContent = ':root:root:root.ln-android #ln-mini,:root:root:root.ln-android #ln-v2-mini{touch-action:none}';
  document.head.appendChild(css);
  var x0 = 0, y0 = 0, t0 = 0, bar = null;
  function barOf(t){ return t && t.closest ? t.closest('#ln-mini, #ln-v2-mini') : null; }
  document.addEventListener('touchstart', function(e){
    var t = e.target; bar = barOf(t);
    if (!bar || e.touches.length !== 1 || (t.closest && t.closest('input[type=range]'))) { bar = null; return; }
    x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; t0 = Date.now();
  }, { passive: true });
  document.addEventListener('touchend', function(e){
    if (!bar) return; var b = bar; bar = null;
    var c = e.changedTouches[0], dx = c.clientX - x0, dy = c.clientY - y0;
    if (dy > -36 || Math.abs(dx) > Math.abs(dy) * .8 || Date.now() - t0 > 700) return;
    try { navigator.vibrate && navigator.vibrate(6); } catch (x) {}
    if (b.id === 'ln-v2-mini') { var a = document.getElementById('ln-v2-mart'); if (a) a.click(); }   // Offline: sama dengan mengetuk cover
    else { try { openFullscreenPlayer(); } catch (x) {} }                                              // Online
  }, { passive: true });
  document.addEventListener('touchcancel', function(){ bar = null; }, { passive: true });
})();</script>
"""
    k = h.rfind("</body>")
    if k >= 0:
        h = h[:k] + SWIPE + h[k:]
        index.write_text(h, encoding="utf-8")
        print("patch-perf: geser ke atas mini player (Online & Offline) -> layar penuh")
    else:
        print("::warning::patch-perf: </body> tidak ditemukan, gestur geser mini player dilewati")

# ---------------------------------------------------------------- 5c) tab Room: "Room Aktif" dipindah ke bawah tile "Room Kita"
h = index.read_text(encoding="utf-8")
if "ln-room-order" not in h:
    ROOM = r"""<script id="ln-room-order">(function(){
  // Room Aktif (#ln-live) dibuat ln-live.js di atas area masuk room; pindahkan tepat di bawah tile "Room Kita" (.lb-tile)
  function place() {
    var lb = document.getElementById('lr-start'), live = document.getElementById('ln-live'), tile = lb && lb.querySelector('.lb-tile');
    if (!lb || !live || !tile) return false;
    if (live.previousElementSibling !== tile) tile.insertAdjacentElement('afterend', live);
    return true;
  }
  var n = 0, t = setInterval(function () { if ((place() && n > 3) || ++n > 60) clearInterval(t); }, 400);
  // dalam room: tombol Keluar dikeluarkan dari menu titik tiga, tampil langsung di header (sebelum ln-redesign memindahkannya ke menu, lalu dikembalikan)
  function leaveOut() {
    var b = document.getElementById('btn-leave-room'), area = document.getElementById('room-active-area');
    if (!b || !area) return;
    var head = area.firstElementChild, acts = head && head.lastElementChild;
    if (!acts || !b.closest('.lr-menu')) return;
    acts.appendChild(b);
  }
  var ra = document.getElementById('room-active-area');
  if (ra) {
    new MutationObserver(leaveOut).observe(ra, { attributes: true, attributeFilter: ['data-lr', 'class'] });
    leaveOut();
  }
  // buka tab Room: selalu tampil di teks "Bareng" (bukan melanjutkan posisi scroll lama)
  function toTop() {
    var a = document.getElementById('room-setup-area'); if (!a || a.classList.contains('hidden')) return;   // sedang di dalam room: jangan digeser
    var e = document.querySelector('#lr-start .lb-top'); if (!e) return;
    var ab = document.getElementById('ln-appbar'), off = 8;
    if (ab && getComputedStyle(ab).display !== 'none') off += ab.getBoundingClientRect().bottom;
    var y = Math.max(0, e.getBoundingClientRect().top + (window.pageYOffset || 0) - off);
    try { window.scrollTo({ top: y, behavior: 'instant' }); } catch (x) { window.scrollTo(0, y); }
  }
  function hook() {
    return window.lnWrapOnce && window.lnWrapOnce('switchTab', 'room-top', function (orig) {
      return function (tab) {
        var r = orig.apply(this, arguments);
        if (tab === 'together') { place(); setTimeout(toTop, 30); setTimeout(toTop, 120); }
        return r;
      };
    });
  }
  if (!hook()) { var k = 0, w = setInterval(function () { if (hook() || ++k > 40) clearInterval(w); }, 250); }
})();</script>
"""
    k = h.rfind("</body>")
    if k >= 0:
        h = h[:k] + ROOM + h[k:]
        index.write_text(h, encoding="utf-8")
        print("patch-perf: tab Room -> kartu header disembunyikan, Room Aktif di bawah tile Room Kita, buka tab = ke teks Bareng")
    else:
        print("::warning::patch-perf: </body> tidak ditemukan, penataan tab Room dilewati")

# ---------------------------------------------------------------- 6) wallpaper layar panggilan di Chat
# chat.html: #cl (layar call) memakai icons/wp-default.jpg. Nama baru dipakai supaya tidak tertahan cache lama.
import shutil
bg = pathlib.Path(__file__).resolve().parent / "call-bg.jpg"
chat = root / "www" / "chat.html"
if bg.exists() and chat.exists():
    (root / "www" / "icons").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(bg, root / "www" / "icons" / "wp-call.jpg")
    c = chat.read_text(encoding="utf-8")
    if "icons/wp-default.jpg" in c:
        chat.write_text(c.replace("icons/wp-default.jpg", "icons/wp-call.jpg"), encoding="utf-8")
        print("patch-perf: wallpaper call Chat diganti (%d KB)" % (bg.stat().st_size // 1024))
    elif "icons/wp-call.jpg" in c:
        print("patch-perf: wallpaper call Chat sudah terpasang")
    else:
        print("::warning::patch-perf: rujukan wp-default.jpg tidak ada di chat.html, wallpaper call dilewati")
else:
    print("::warning::patch-perf: call-bg.jpg atau www/chat.html tidak ada, wallpaper call dilewati")

# ---------------------------------------------------------------- 6b) background call + bubble minimize, dan ketikan Chat lebih ringan
# Suntik CSS langsung (tidak bergantung pada teks "wp-default.jpg" yang sudah tidak ada di chat.html).
def add_css(path, sid, css):
    if not path.exists():
        print("::warning::patch-perf: %s tidak ada" % path.name); return
    t = path.read_text(encoding="utf-8")
    if 'id="%s"' % sid in t:
        return
    k = t.rfind("</body>")
    if k < 0:
        print("::warning::patch-perf: </body> tidak ada di %s" % path.name); return
    path.write_text(t[:k] + '<style id="%s">%s</style>\n' % (sid, css) + t[k:], encoding="utf-8")
    print("patch-perf: %s dipasang di %s" % (sid, path.name))

# wallpaper call: 3 versi (HP, tablet tegak, landscape) supaya penuh tanpa gepeng
CW = ["call-wp.webp", "call-wp-tab.webp", "call-wp-land.webp"]
here = pathlib.Path(__file__).resolve().parent
if all((here / n).exists() for n in CW):
    (root / "www" / "icons").mkdir(parents=True, exist_ok=True)
    for n in CW:
        shutil.copyfile(here / n, root / "www" / "icons" / n)
    def wp(n):
        return ("linear-gradient(rgba(3,8,6,.18),rgba(3,8,6,.08) 55%%,rgba(3,8,6,.5)),"
                "url('icons/%s') right bottom/cover no-repeat #020705" % n)
    def rules(sel):
        return (sel + "{background:" + wp(CW[0]) + "!important}"
                "@media (min-aspect-ratio:13/25){" + sel + "{background:" + wp(CW[1]) + "!important}}"
                "@media (min-aspect-ratio:1/1){" + sel + "{background:" + wp(CW[2]) + "!important}}")
    add_css(chat, "ln-callbg-css", rules(":root:root #cl:not(.vid):not(.minimized)")
            + ":root:root #cl.minimized{background:" + wp(CW[0]) + "!important}")
    add_css(index, "ln-callpillbg-css", ":root:root #ln-callpill:not(.end){background:" + wp(CW[0]) + "!important}")
else:
    print("::warning::patch-perf: file call-wp*.webp belum lengkap, wallpaper call dilewati")
# wallpaper di dalam room: satu layer diam (tanpa blur/animasi), hanya ada saat room tampil
rbg = pathlib.Path(__file__).resolve().parent / "room-bg.webp"
if rbg.exists():
    (root / "www" / "icons").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(rbg, root / "www" / "icons" / "wp-room.webp")
    add_css(index, "ln-roombg-css",
            "html:root:not([data-theme=light]) #room-active-area#room-active-area:not(.hidden)::before{"
            "content:''!important;display:block!important;position:fixed!important;inset:0!important;z-index:-1!important;"
            "border-radius:0!important;margin:0!important;opacity:1!important;filter:none!important;transition:none!important;"
            "pointer-events:none!important;background:#030806 url('icons/wp-room.webp') center/cover no-repeat!important}"
            "html:root #room-active-area:not(.hidden){isolation:isolate}"
            "@media (min-aspect-ratio:1/1){html:root:not([data-theme=light]) #room-active-area#room-active-area:not(.hidden)::before{"
            "background-image:url('icons/wp-room-land.webp')!important}}")
    shutil.copyfile(rbg.with_name("room-bg-land.webp"), root / "www" / "icons" / "wp-room-land.webp")
else:
    print("::warning::patch-perf: room-bg.webp tidak ada, wallpaper room dilewati")
# ketik: perubahan tinggi/isi kotak ketik tidak lagi memaksa daftar pesan dihitung & dilukis ulang
add_css(chat, "ln-typing-css", "#msgs{contain:layout paint style}")

# ---------------------------------------------------------------- 7-8) Beranda: cache-dulu (stale-while-revalidate)
h = index.read_text(encoding="utf-8")
if "/*ln-swr*/" not in h:
    E = [
     ("try { const c = JSON.parse(localStorage.getItem('lnmusic_top50v3') || 'null'); if (c && Date.now() - c.t < 10 * 60e3 && c.d.id.length) { top50 = c.d; return renderShelves(); } } catch (e) {}",
      "let hit = false; /*ln-swr*/ try { const c = JSON.parse(localStorage.getItem('lnmusic_top50v3') || 'null'); if (c && c.d && c.d.id.length && Date.now() - c.t < 3 * 864e5) { top50 = c.d; hit = true; renderShelves(); if (Date.now() - c.t < 10 * 60e3) return; } } catch (e) {}"),
     ("top50 = { id: a, west: b }; renderShelves();",
      "if (!a.length && hit) return; top50 = { id: a, west: b }; renderShelves();"),
     ("try { const c = JSON.parse(localStorage.getItem('lnmusic_shelves3') || 'null'); if (c && Date.now() - c.t < 6 * 3600e3) { shelves = c.d; return renderShelves(); } } catch (e) {}\n      renderShelves();\n      const out = [];",
      "let hit = false; try { const c = JSON.parse(localStorage.getItem('lnmusic_shelves3') || 'null'); if (c && c.d && c.d.length && Date.now() - c.t < 3 * 864e5) { shelves = c.d; hit = true; renderShelves(); if (Date.now() - c.t < 6 * 3600e3) return; } } catch (e) {}\n      if (!hit) renderShelves();\n      const out = [];"),
     ("if (tracks.length) { out[idx] = { title, icon, tracks }; shelves = [...out]; renderShelves(); }",
      "if (tracks.length) { out[idx] = { title, icon, tracks }; if (!hit) { shelves = [...out]; renderShelves(); } }"),
     ("if (out.filter(Boolean).length) { try { localStorage.setItem('lnmusic_shelves3',",
      "if (hit && out.filter(Boolean).length) { shelves = [...out]; renderShelves(); }\n      if (out.filter(Boolean).length) { try { localStorage.setItem('lnmusic_shelves3',"),
    ]
    miss = [a[:70] for a, b in E if a not in h]
    if miss:
        print("::warning::patch-perf: pola cache Beranda tidak cocok, dilewati: %s" % miss)
    else:
        for a, b in E:
            h = h.replace(a, b, 1)
        index.write_text(h, encoding="utf-8")
        print("patch-perf: Beranda memakai cache dulu lalu menyegarkan di belakang layar")

# ---------------------------------------------------------------- 9) tutup pencarian Beranda = kosongkan kolom cari
fl = root / "www" / "ln-float.js"
if fl.exists():
    f = fl.read_text(encoding="utf-8")
    if "/*ln-clr*/" not in f:
        E = [
         ("var on = H.classList.toggle('lf-search');",
          "var on = H.classList.toggle('lf-search'); if (!on) g(function () { clearSearch(); }); /*ln-clr*/"),
         ("if (e.key === 'Escape' && H.classList.contains('lf-search')) { H.classList.remove('lf-search'); render(true); }",
          "if (e.key === 'Escape' && H.classList.contains('lf-search')) { H.classList.remove('lf-search'); g(function () { clearSearch(); }); render(true); }"),
        ]
        miss = [a[:60] for a, b in E if a not in f]
        if miss:
            print("::warning::patch-perf: pola tutup-cari ln-float.js tidak cocok, dilewati: %s" % miss)
        else:
            for a, b in E:
                f = f.replace(a, b, 1)
            fl.write_text(f, encoding="utf-8")
            print("patch-perf: menutup pencarian Beranda mengosongkan kolom & hasil")

# ---------------------------------------------------------------- 10) grid game: tata seketika saat kartu muncul
gg = root / "www" / "ln-gamegrid.js"
if gg.exists():
    f = gg.read_text(encoding="utf-8")
    A = "lnPoll(tick, 1000); tick();"
    if "/*ln-gg*/" in f:
        pass
    elif A in f:
        B = ("lnPoll(tick, 1000); tick(); /*ln-gg*/\n"
             "  (function () { var ra = $('room-active-area'); if (!ra || !window.MutationObserver) return; var q = 0;\n"
             "    new MutationObserver(function () { if (q) return; q = requestAnimationFrame(function () { q = 0; tick(); }); }).observe(ra, { childList: true }); })();")
        gg.write_text(f.replace(A, B, 1), encoding="utf-8")
        print("patch-perf: ln-gamegrid.js menata grid seketika saat kartu muncul")
    else:
        print("::warning::patch-perf: pola ln-gamegrid.js tidak ditemukan, dilewati")

# ---------------------------------------------------------------- 11) Video call: ringan, beauty langsung aktif, tanpa mirror
h = index.read_text(encoding="utf-8")
if "/*ln-vcbeauty*/" not in h:
    E = [
     # default: beauty ON, pratinjau tidak dicermin
     ("let fx = { e: 'none', b: 'none', f: 'none', mir: true, flip: false, img: null }",
      "let fx = { e: 'none', b: 'none', f: 'beauty', mir: false, flip: false, img: null } /*ln-vcbeauty*/"),
     ("const FLT = {\n      none: ['aperture', 'Normal'],",
      "const FLT = {\n      beauty: ['wand-2', 'Beauty'],\n      none: ['aperture', 'Normal'],"),
     ("const FLTCSS = { none: 'none',",
      "const FLTCSS = { beauty: 'brightness(1.06) contrast(.96) saturate(1.08)', none: 'none',"),
     # haluskan lembut: salinan kecil (1/6) dicampur 22% di atas gambar
     ("        ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';\n        if (needSeg && P.hasMask) {",
      "        const beauty = fx.f === 'beauty'; if (beauty) P.sm.getContext('2d').drawImage(v, 0, 0, P.sm.width, P.sm.height);\n"
      "        ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';\n        if (needSeg && P.hasMask) {"),
     ("px.filter = css; px.drawImage(v, 0, 0, W, H); px.filter = 'none';",
      "px.filter = css; px.drawImage(v, 0, 0, W, H); px.filter = 'none'; if (beauty) { px.globalAlpha = .22; px.drawImage(P.sm, 0, 0, W, H); px.globalAlpha = 1; }"),
     ("} else { ctx.filter = css; ctx.drawImage(v, 0, 0, W, H); ctx.filter = 'none'; }",
      "} else { ctx.filter = css; ctx.drawImage(v, 0, 0, W, H); ctx.filter = 'none'; if (beauty) { ctx.globalAlpha = .22; ctx.drawImage(P.sm, 0, 0, W, H); ctx.globalAlpha = 1; } }"),
     # awal ringan: kamera 720p (bukan 1080p), pemrosesan 75% dulu (naik otomatis bila HP kuat)
     ("        { facingMode: 'user', width: { ideal: 1920 }, height: { ideal: 1080 }, frameRate: { ideal: 30, max: 30 } },\n", ""),
     ("vcPipe = P; vcPipeSize(P, 1);", "vcPipe = P; vcPipeSize(P, .75);"),
     ("lvl <= 1 ? 'Full HD 1080p' : (lvl <= 3 ? 'HD 720p'", "lvl <= 3 ? 'HD 720p' : (lvl <= 3 ? 'HD 720p'"),
    ]
    miss = [a[:64] for a, b in E if a not in h]
    if miss:
        print("::warning::patch-perf: pola video call tidak cocok, SELURUH patch video call dilewati: %s" % miss)
    else:
        for a, b in E:
            h = h.replace(a, b, 1)
        index.write_text(h, encoding="utf-8")
        print("patch-perf: video call -> beauty aktif, tanpa mirror, mulai 720p")

h = index.read_text(encoding="utf-8")
if h != index.read_text(encoding="utf-8"):
    index.write_text(h, encoding="utf-8")
print("patch-perf: index.html %d -> %d byte" % (n0, len(h)))

# ---------------------------------------------------------------- 12) video call di Chat: lebih mulus & tidak cepat panas
c = chat.read_text(encoding="utf-8")
if 'id="ln-vcsmooth"' not in c:
    E12 = [
     # kamera 480p 24fps: jauh lebih ringan dikodekan dan tahan sinyal naik-turun
     ("function vopt(f){return {facingMode:f,width:{ideal:960},height:{ideal:720},frameRate:{ideal:30,max:30}}}",
      "function vopt(f){return {facingMode:f,width:{ideal:640},height:{ideal:480},frameRate:{ideal:24,max:24}}}"),
     # 1:1 -> batas 1,5 Mbps; kalau jaringan turun, resolusi & fps turun seimbang (tidak jadi mozaik)
     ("p.encodings[0].maxBitrate=2500000;s.setParameters(p)",
      "p.encodings[0].maxBitrate=1500000;p.degradationPreference='balanced';s.setParameters(p)"),
     # grup (sampai 4 orang): tiap kiriman diperkecil
     ("p.encodings[0].maxBitrate=bps;s.setParameters(p)",
      "p.encodings[0].maxBitrate=Math.min(bps,600000);p.encodings[0].scaleResolutionDownBy=1.5;p.degradationPreference='balanced';s.setParameters(p)"),
     # filter mulus: 16 sampel -> 8 sampel (beban GPU kira-kira setengah)
     ("for(int i=0;i<16;i++){float a=float(i)*2.399,r=2.+float(i)*.55;",
      "for(int i=0;i<8;i++){float a=float(i)*2.399,r=2.+float(i)*1.1;"),
    ]
    for a, b in E12:
        if a in c:
            c = c.replace(a, b)
        else:
            print("::warning::patch-perf: video chat, pola tidak ketemu: %s" % a[:50])
    # H.264 didahulukan (umumnya dikodekan chip HP, bukan CPU); VP8 tetap jadi cadangan
    JS = ('<script id="ln-vcsmooth">(function(){var P=window.RTCPeerConnection,R=window.RTCRtpReceiver;'
          'if(!P||!R||!R.getCapabilities)return;'
          'function pref(pc){try{var all=R.getCapabilities("video").codecs,h=[],o=[];'
          'all.forEach(function(x){(/h264/i.test(x.mimeType)?h:o).push(x)});if(!h.length)return;'
          'pc.getTransceivers().forEach(function(t){if(t.receiver&&t.receiver.track&&t.receiver.track.kind==="video"&&t.setCodecPreferences)'
          'try{t.setCodecPreferences(h.concat(o))}catch(e){}})}catch(e){}}'
          '["createOffer","createAnswer"].forEach(function(n){var f=P.prototype[n];P.prototype[n]=function(){pref(this);return f.apply(this,arguments)}});'
          # mulai di 800 kbps supaya detik-detik awal tidak kotak-kotak
          'var sr=P.prototype.setRemoteDescription;P.prototype.setRemoteDescription=function(d){var a=[].slice.call(arguments);'
          'try{if(d&&d.sdp)a[0]={type:d.type,sdp:d.sdp.replace(/(a=fmtp:[0-9]+ [^\\r\\n]*profile-level-id=[0-9a-fA-F]+)/g,"$1;x-google-start-bitrate=800")}}catch(e){}'
          'return sr.apply(this,a)}})();</script>\n'
          # blur di atas video yang bergerak dihitung ulang tiap frame
          '<style id="ln-vcsmooth-css">#cl.vid #vc *{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}</style>\n')
    k = c.rfind("</body>")
    if k >= 0:
        c = c[:k] + JS + c[k:]
        chat.write_text(c, encoding="utf-8")
        print("patch-perf: video call chat -> H.264, 480p24, tanpa blur di atas video")
