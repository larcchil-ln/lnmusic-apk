#!/usr/bin/env python3
"""LNMusic APK: penampil VIDEO di chat dibuat seperti penampil FOTO.

Sebelumnya video di bubble chat memakai kontrol bawaan WebView (jelek, tanpa Simpan/Bagikan).
Sekarang:
  1. Video di bubble tampil sebagai thumbnail + tombol play + durasi. Ketuk -> buka penampil layar penuh.
  2. Penampil layar penuh punya bilah atas seperti foto: Tutup (kiri), Simpan ke galeri & Bagikan (kanan).
  3. Pemutar modern: tombol play/pause besar di tengah, bilah geser (seek) dengan indikator buffer,
     waktu berjalan / durasi, mute, kecepatan 1x/1.25x/1.5x/2x, ketuk 2x kiri/kanan = mundur/maju 10 detik,
     kontrol hilang sendiri saat memutar, ketuk layar untuk memunculkan lagi.
  4. Video dari panel "Media, tautan & dokumen" ikut memakai penampil baru ini.

Hanya mengubah www/chat.html (sisi web). Plugin native saveMedia & shareFile sudah mendukung video.
Jalankan di folder project SETELAH patch-share.py dan SEBELUM minify:
    python3 ../patch-videoviewer.py .
Aman dijalankan berulang.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    # dukung juga dijalankan langsung di folder web (chat.html di akar)
    chat = root / "chat.html"
if not chat.exists():
    print("::warning::patch-videoviewer: chat.html tidak ditemukan, dilewati")
    sys.exit(0)

c = chat.read_text(encoding="utf-8")
if "function vvT(" in c:
    print("patch-videoviewer: sudah dipatch, dilewati")
    sys.exit(0)

# ---------------------------------------------------------------- JS: penampil video
OLD_ZV_START = "function zoomVid(u){"
OLD_ZV_END = "v.oncontextmenu=null;v.hidden=false;v.onclick=function(e){if(e.target===v)zoomClose()};\n}\n"
i0 = c.find(OLD_ZV_START)
i1 = c.find(OLD_ZV_END, i0)
if i0 < 0 or i1 < 0:
    print("::warning::patch-videoviewer: zoomVid() di chat.html berubah, dilewati")
    sys.exit(0)
i1 += len(OLD_ZV_END)

NEW_ZV = r"""function vvT(s){s=Math.max(0,s|0);var h=(s/3600)|0,m=((s%3600)/60)|0,x=s%60;return (h?h+':'+(m<10?'0':''):'')+m+':'+(x<10?'0':'')+x}
var VV_I={
  x:'<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  sv:'<svg viewBox="0 0 24 24"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>',
  sh:'<svg viewBox="0 0 24 24"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/></svg>',
  pl:'<svg viewBox="0 0 24 24" class="f"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.5-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/></svg>',
  pa:'<svg viewBox="0 0 24 24" class="f"><rect x="6" y="5" width="4.2" height="14" rx="1.2"/><rect x="13.8" y="5" width="4.2" height="14" rx="1.2"/></svg>',
  re:'<svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.6-5.9M4 4v5h5"/></svg>',
  vo:'<svg viewBox="0 0 24 24"><path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5H4z" class="f"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/></svg>',
  mu:'<svg viewBox="0 0 24 24"><path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5H4z" class="f"/><path d="M16 9.5l5 5M21 9.5l-5 5"/></svg>'
};
function zoomVid(u,name,mime){
  var v=$('vw');v.innerHTML='';v.oncontextmenu=null;v.onclick=null;
  var el=document.createElement('video');el.src=u;el.autoplay=true;el.preload='auto';el.setAttribute('playsinline','');el.setAttribute('webkit-playsinline','');el.controls=false;
  v.appendChild(el);
  function btn(cls,lbl,ic){var b=document.createElement('button');b.type='button';b.className=cls;b.setAttribute('aria-label',lbl);b.innerHTML=ic;return b}
  /* bilah atas: sama seperti penampil foto (Tutup | Simpan, Bagikan) */
  var tp=document.createElement('div');tp.className='vt';
  var x=btn('vx','Tutup',VV_I.x);x.onclick=function(e){e.stopPropagation();zoomClose()};tp.appendChild(x);
  var sv=btn('vsv','Simpan ke galeri',VV_I.sv);sv.onclick=function(e){e.stopPropagation();saveMedia(u,name,mime||'video/mp4')};tp.appendChild(sv);
  if(typeof shareMedia==='function'&&(native||navigator.share)){
    var sh=btn('vsv','Bagikan',VV_I.sh);sh.style.marginLeft='10px';sh.onclick=function(e){e.stopPropagation();shareMedia(u,name,mime||'video/mp4')};tp.appendChild(sh)}
  v.appendChild(tp);
  /* tombol play/pause besar di tengah + efek lompat 10 detik */
  var big=btn('vvbig','Putar / jeda',VV_I.pl);v.appendChild(big);
  var sk=document.createElement('div');sk.className='vvsk';v.appendChild(sk);
  /* bilah bawah: seek, waktu, mute, kecepatan */
  var bar=document.createElement('div');bar.className='vvbar';
  var rg=document.createElement('input');rg.type='range';rg.className='vvrg';rg.min=0;rg.max=1000;rg.value=0;rg.step=1;rg.setAttribute('aria-label','Posisi video');
  var row=document.createElement('div');row.className='vvrow';
  var pp=btn('vvb','Putar / jeda',VV_I.pl);
  var tm=document.createElement('span');tm.className='vvtm';tm.textContent='0:00 / 0:00';
  var sp=document.createElement('span');sp.className='vvgap';
  var spd=document.createElement('button');spd.type='button';spd.className='vvsp';spd.textContent='1x';spd.setAttribute('aria-label','Kecepatan');
  var mt=btn('vvb','Suara',VV_I.vo);
  row.appendChild(pp);row.appendChild(tm);row.appendChild(sp);row.appendChild(spd);row.appendChild(mt);
  bar.appendChild(rg);bar.appendChild(row);v.appendChild(bar);
  v.classList.add('vvon');

  var drag=0,hideT=0,SP=[1,1.25,1.5,2],si=0,lastTap=0,lastX=0;
  function dur(){return isFinite(el.duration)?el.duration:0}
  function paint(){
    var d=dur(),p=d?el.currentTime/d:0,b=0;
    try{if(el.buffered.length)b=el.buffered.end(el.buffered.length-1)/(d||1)}catch(e){}
    if(!drag)rg.value=Math.round(p*1000);
    rg.style.setProperty('--p',(drag?rg.value/10:p*100)+'%');rg.style.setProperty('--b',(b*100)+'%');
    tm.textContent=vvT(drag?rg.value/1000*d:el.currentTime)+' / '+vvT(d);
  }
  function ico(){
    var ended=el.ended,pl=!el.paused&&!ended;
    var h=ended?VV_I.re:pl?VV_I.pa:VV_I.pl;
    big.innerHTML=h;pp.innerHTML=h;v.classList.toggle('vvpl',pl);
  }
  function show(keep){
    v.classList.remove('vvh');clearTimeout(hideT);
    if(!keep&&!el.paused&&!drag)hideT=setTimeout(function(){v.classList.add('vvh')},2800);
  }
  function toggle(){
    if(el.ended){try{el.currentTime=0}catch(e){}}
    if(el.paused||el.ended){var p=el.play();if(p&&p.catch)p.catch(function(){})}else el.pause();
  }
  function jump(s,side){
    var d=dur();if(!d)return;
    try{el.currentTime=Math.max(0,Math.min(d,el.currentTime+s))}catch(e){}
    sk.textContent=(s>0?'+':'−')+'10 dtk';sk.className='vvsk '+(side||'')+' on';
    clearTimeout(sk._t);sk._t=setTimeout(function(){sk.className='vvsk '+(side||'')},520);paint();
  }
  el.addEventListener('timeupdate',paint);el.addEventListener('progress',paint);
  el.addEventListener('loadedmetadata',paint);el.addEventListener('durationchange',paint);
  el.addEventListener('play',function(){ico();show()});
  el.addEventListener('pause',function(){ico();show(true)});
  el.addEventListener('ended',function(){ico();show(true)});
  el.addEventListener('waiting',function(){v.classList.add('vvwt')});
  el.addEventListener('playing',function(){v.classList.remove('vvwt')});
  el.addEventListener('canplay',function(){v.classList.remove('vvwt')});
  el.addEventListener('error',function(){v.classList.remove('vvwt');toast('Video tidak bisa diputar')});
  big.onclick=function(e){e.stopPropagation();toggle();show()};
  pp.onclick=function(e){e.stopPropagation();toggle();show()};
  mt.onclick=function(e){e.stopPropagation();el.muted=!el.muted;mt.innerHTML=el.muted?VV_I.mu:VV_I.vo;show()};
  spd.onclick=function(e){e.stopPropagation();si=(si+1)%SP.length;el.playbackRate=SP[si];spd.textContent=(SP[si]===1?'1':String(SP[si]))+'x';show()};
  rg.addEventListener('input',function(){drag=1;paint();show(true)});
  rg.addEventListener('change',function(){var d=dur();if(d){try{el.currentTime=rg.value/1000*d}catch(e){}}drag=0;paint();show()});
  ['pointerdown','touchstart','click'].forEach(function(t){bar.addEventListener(t,function(e){e.stopPropagation()})});
  /* ketuk layar: munculkan/sembunyikan kontrol; ketuk 2x kiri/kanan: mundur/maju 10 detik */
  v.onclick=function(e){
    var t=e.target;if(t.closest&&t.closest('.vt,.vvbar,.vvbig'))return;
    var now=Date.now(),w=v.clientWidth,xx=e.clientX;
    if(now-lastTap<300&&Math.abs(xx-lastX)<80){
      clearTimeout(v._tapT);lastTap=0;
      if(xx<w*.38)jump(-10,'l');else if(xx>w*.62)jump(10,'r');else toggle();
      show();return;
    }
    lastTap=now;lastX=xx;
    clearTimeout(v._tapT);
    v._tapT=setTimeout(function(){
      if(v.classList.contains('vvh'))show();
      else if(!el.paused&&!el.ended){clearTimeout(hideT);v.classList.add('vvh')}
      else show(true);
    },260);
  };
  v._vk=function(e){
    if(e.key===' '||e.key==='k'){e.preventDefault();toggle();show()}
    else if(e.key==='ArrowRight'){jump(10,'r');show()}
    else if(e.key==='ArrowLeft'){jump(-10,'l');show()}
    else if(e.key==='m'){mt.onclick(e)}
  };
  document.addEventListener('keydown',v._vk);
  ico();paint();v.hidden=false;show(true);
  var p0=el.play();if(p0&&p0.catch)p0.catch(function(){ico()});
}
"""
c = c[:i0] + NEW_ZV + c[i1:]

# zoomClose: bersihkan pendengar & kelas pemutar video
OLD_ZC = "function zoomClose(){var v=$('vw'),vd=v.querySelector('video');if(vd){try{vd.pause()}catch(e){}}"
NEW_ZC = ("function zoomClose(){var v=$('vw'),vd=v.querySelector('video');if(vd){try{vd.pause();vd.removeAttribute('src');vd.load()}catch(e){}}"
          "if(v._vk){document.removeEventListener('keydown',v._vk);v._vk=null}clearTimeout(v._tapT);v.onclick=null;v.classList.remove('vvon','vvh','vvpl','vvwt');")
if c.count(OLD_ZC) == 1:
    c = c.replace(OLD_ZC, NEW_ZC, 1)
else:
    print("::warning::patch-videoviewer: zoomClose() berubah, pembersihan pemutar dilewati")

# ---------------------------------------------------------------- bubble chat: thumbnail + play
i2 = c.find("function vidEl(m){")
i3 = c.find("\n}\n", i2)
if i2 < 0 or i3 < 0:
    print("::warning::patch-videoviewer: vidEl() berubah, thumbnail bubble dilewati")
else:
    i3 += 3
    NEW_VE = r"""function vidEl(m){
  var w=document.createElement('div');w.className='vdw';
  var v=document.createElement('video');v.className='vdv';v.controls=false;v.preload='metadata';v.muted=true;v.setAttribute('playsinline','');
  v.onerror=function(){if(v.getAttribute('src'))toast('Video tidak bisa diputar')};
  var pb=document.createElement('span');pb.className='vdp';pb.innerHTML='<svg viewBox="0 0 24 24"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.5-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/></svg>';
  var dl=document.createElement('span');dl.className='vdd';dl.hidden=true;
  v.addEventListener('loadedmetadata',function(){if(isFinite(v.duration)&&v.duration>0){dl.textContent=vvT(v.duration);dl.hidden=false}});
  var cu='';
  fileUrl(m).then(function(u){if(u){cu=u;v.src=u+'#t=0.1'}});
  w.onclick=function(){
    if(cu)return zoomVid(cu,m.file_name,m.mime);
    fileUrl(m).then(function(u){if(u){cu=u;zoomVid(u,m.file_name,m.mime)}else toast('Video tidak tersedia')});
  };
  w.appendChild(v);w.appendChild(pb);w.appendChild(dl);return w;
}
"""
    c = c[:i2] + NEW_VE + c[i3:]

# panel "Media, tautan & dokumen"
OLD_MV = "mv.onclick=function(){zoomVid(url)};"
if c.count(OLD_MV) == 1:
    c = c.replace(OLD_MV, "mv.onclick=function(){zoomVid(url,m.file_name,m.mime)};", 1)
else:
    print("::warning::patch-videoviewer: klik video di panel media berubah, dilewati")

# ---------------------------------------------------------------- CSS
CSS = r"""
/* ===== penampil video ===== */
.vdw{position:relative;display:block;width:260px;max-width:100%;max-height:340px;border-radius:12px;overflow:hidden;margin-bottom:4px;background:var(--p2);cursor:pointer;-webkit-tap-highlight-color:transparent}
.vdw .vdv{display:block;width:100%;max-height:340px;min-height:120px;object-fit:cover;background:#000;pointer-events:none}
.vdw .vdp{position:absolute;left:50%;top:50%;width:54px;height:54px;margin:-27px 0 0 -27px;border-radius:50%;display:grid;place-items:center;color:#fff;background:rgba(0,0,0,.45);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);border:1px solid rgba(255,255,255,.22);transition:transform .15s}
.vdw:active .vdp{transform:scale(.92)}
.vdw .vdp svg{width:26px;height:26px;fill:currentColor;margin-left:3px}
.vdw .vdd{position:absolute;right:8px;bottom:8px;padding:3px 8px;border-radius:99px;font-size:11.5px;font-weight:700;color:#fff;background:rgba(0,0,0,.55);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);letter-spacing:.2px}
.vdw .vdd[hidden]{display:none}
#vw video{max-width:100%;max-height:100%;width:100%;height:100%;object-fit:contain;background:#000;touch-action:none}
#vw .vvbig{position:absolute;left:50%;top:50%;width:76px;height:76px;margin:-38px 0 0 -38px;border-radius:50%;border:1px solid rgba(255,255,255,.2);display:grid;place-items:center;color:#fff;padding:0;z-index:2;background:rgba(20,24,22,.55);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);transition:opacity .22s,transform .22s}
#vw .vvbig svg{width:34px;height:34px;stroke:currentColor;stroke-width:2;fill:none;stroke-linecap:round;stroke-linejoin:round}
#vw .vvbig svg.f,#vw .vvb svg.f{fill:currentColor;stroke:none}
#vw .vvbig:active{transform:scale(.93)}
#vw .vvsk{position:absolute;top:50%;z-index:2;margin-top:-26px;padding:12px 18px;border-radius:99px;font-weight:800;font-size:15px;color:#fff;background:rgba(0,0,0,.55);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);opacity:0;pointer-events:none;transition:opacity .2s;left:50%;transform:translateX(-50%)}
#vw .vvsk.l{left:16%}#vw .vvsk.r{left:84%}#vw .vvsk.on{opacity:1}
#vw .vvbar{position:absolute;left:0;right:0;bottom:0;z-index:2;padding:34px 14px calc(14px + env(safe-area-inset-bottom,0px));background:linear-gradient(transparent,rgba(0,0,0,.78));transition:opacity .22s,transform .22s}
#vw .vvrow{display:flex;align-items:center;gap:6px;margin-top:2px}
#vw .vvb{width:40px;height:40px;border-radius:50%;border:0;padding:0;display:grid;place-items:center;color:#fff;background:transparent}
#vw .vvb:active{background:rgba(255,255,255,.14)}
#vw .vvb svg{width:22px;height:22px;stroke:currentColor;stroke-width:2;fill:none;stroke-linecap:round;stroke-linejoin:round}
#vw .vvtm{font-size:12.5px;font-weight:600;color:rgba(255,255,255,.88);font-variant-numeric:tabular-nums;letter-spacing:.2px;margin-left:2px}
#vw .vvgap{flex:1}
#vw .vvsp{min-width:46px;height:30px;border-radius:99px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.12);color:#fff;font-weight:800;font-size:12.5px;padding:0 10px}
#vw .vvrg{-webkit-appearance:none;appearance:none;display:block;width:100%;height:28px;margin:0;padding:0;border:0;outline:0;background:transparent;touch-action:none;--p:0%;--b:0%}
#vw .vvrg:focus{outline:0}
#vw .vvrg::-webkit-slider-runnable-track{height:5px;border-radius:99px;background:linear-gradient(90deg,var(--g) 0,var(--g) var(--p),rgba(255,255,255,.42) var(--p),rgba(255,255,255,.42) var(--b),rgba(255,255,255,.18) var(--b),rgba(255,255,255,.18) 100%)}
#vw .vvrg::-webkit-slider-thumb{-webkit-appearance:none;width:16px;height:16px;margin-top:-5.5px;border-radius:50%;background:#fff;box-shadow:0 1px 6px rgba(0,0,0,.5);transition:transform .12s}
#vw .vvrg:active::-webkit-slider-thumb{transform:scale(1.35)}
#vw .vvrg::-moz-range-track{height:5px;border-radius:99px;background:rgba(255,255,255,.18)}
#vw .vvrg::-moz-range-progress{height:5px;border-radius:99px;background:var(--g)}
#vw .vvrg::-moz-range-thumb{width:16px;height:16px;border:0;border-radius:50%;background:#fff}
#vw.vvh .vt,#vw.vvh .vvbar{opacity:0;pointer-events:none}
#vw.vvh .vvbar{transform:translateY(8px)}
#vw.vvh .vvbig,#vw.vvpl .vvbig{opacity:0;pointer-events:none;transform:scale(.85)}
#vw.vvon .vt{transition:opacity .22s}
#vw.vvwt .vvbig{opacity:1}
#vw.vvwt .vvbig svg{animation:vvsp 1s linear infinite;opacity:.35}
@keyframes vvsp{50%{opacity:.9}}
"""
if "</style>" not in c:
    print("::warning::patch-videoviewer: tidak ada </style> di chat.html, CSS tidak dipasang")
    sys.exit(1)
c = c.replace("</style>", CSS + "</style>", 1)

chat.write_text(c, encoding="utf-8")
print("patch-videoviewer: penampil video baru terpasang di chat.html")
