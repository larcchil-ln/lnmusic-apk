#!/usr/bin/env python3
"""LNMusic: PESAN TERJADWAL. Tahan tombol kirim (saat ada teks) -> sheet "Jadwalkan pesan" (tanggal / jam / menit).
Pakai:  python3 patch-schedule.py chat.html        (web)   |   python3 patch-schedule.py .   (APK build, mencari www/chat.html)
Butuh sql/chat-schedule.sql dijalankan sekali di Supabase (pengiriman dilakukan server, jadi tetap terkirim walau app ditutup).
"""
import pathlib, sys

arg = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "chat.html")
if arg.is_dir():
    arg = arg / "www" / "chat.html" if (arg / "www" / "chat.html").exists() else arg / "chat.html"
h = arg.read_text(encoding="utf-8")
if "/* LN SCHEDULE */" in h:
    print("patch-schedule: sudah dipatch"); raise SystemExit(0)

ANCHOR = "$('txt').onkeydown=function(e){if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();send()}};"
if h.count(ANCHOR) != 1:
    raise SystemExit("patch-schedule: anchor onkeydown tidak ditemukan")

JS = r'''
/* LN SCHEDULE */
(function(){
  var DAY=['Min','Sen','Sel','Rab','Kam','Jum','Sab'],MON=['Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des'],IH=44,ND=60;
  var css=document.createElement('style');
  css.textContent=[
   '#snd{-webkit-touch-callout:none;-webkit-user-select:none;user-select:none}',
   '.lns-ov{position:fixed;inset:0;z-index:80;display:flex;align-items:flex-end;justify-content:center}',
   '.lns-bd{position:absolute;inset:0;background:rgba(0,0,0,.55);opacity:0;transition:opacity .22s}',
   '.lns-sh{position:relative;width:100%;max-width:520px;box-sizing:border-box;background:var(--p2,#0e0e0e);color:var(--tx,#eef4f0);border-radius:26px 26px 0 0;padding:10px 16px calc(16px + env(safe-area-inset-bottom,0px));transform:translateY(100%);transition:transform .26s cubic-bezier(.2,.8,.2,1);font-family:system-ui,sans-serif}',
   '.lns-ov.on .lns-bd{opacity:1}.lns-ov.on .lns-sh{transform:none}',
   '.lns-gr{width:44px;height:5px;border-radius:3px;background:rgba(255,255,255,.22);margin:0 auto 14px}',
   '.lns-hd{display:flex;align-items:center;justify-content:center;position:relative;min-height:36px}.lns-hd b{font-size:20px;font-weight:600}',
   '.lns-ls{position:absolute;right:0;top:50%;transform:translateY(-50%);border:0;background:rgba(46,224,122,.14);color:var(--g,#2ee07a);font:600 13px system-ui,sans-serif;padding:7px 12px;border-radius:999px}.lns-ls[hidden]{display:none}',
   '.lns-pv{margin:10px auto 0;max-width:92%;padding:8px 14px;border-radius:14px;background:rgba(255,255,255,.06);color:var(--mu,#8b9a91);font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
   '.lns-wh{position:relative;display:flex;height:220px;margin:10px 0 14px}',
   '.lns-bar{position:absolute;left:0;right:0;top:88px;height:44px;border-radius:12px;background:rgba(255,255,255,.08);pointer-events:none}',
   '.lns-w{position:relative;z-index:1;height:220px;overflow-y:auto;scroll-snap-type:y mandatory;padding:88px 0;box-sizing:border-box;scrollbar-width:none;overscroll-behavior:contain;touch-action:pan-y}',
   '.lns-w::-webkit-scrollbar{display:none}.lns-w.d{flex:1.7}.lns-w.h,.lns-w.m{flex:1}',
   '.lns-w div{height:44px;display:flex;align-items:center;justify-content:center;scroll-snap-align:center;font-size:19px;color:var(--mu,#8b9a91);opacity:.3;cursor:pointer}',
   '.lns-w div[data-k="0"]{opacity:1;color:var(--tx,#eef4f0);font-weight:700}.lns-w div[data-k="1"]{opacity:.65}.lns-w div[data-k="2"]{opacity:.4}',
   '.lns-ok{display:block;width:100%;height:50px;border:0;border-radius:26px;background:var(--g,#2ee07a);color:#04180d;font:700 16px system-ui,sans-serif}.lns-ok:disabled{opacity:.45}.lns-ok:active:not(:disabled){filter:brightness(.92)}',
   '.lns-bk{background:rgba(255,255,255,.1);color:var(--tx,#eef4f0)}',
   '.lns-li{max-height:46vh;overflow:auto;margin:12px 0}.lns-r{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:14px;background:rgba(255,255,255,.05);margin-bottom:8px}',
   '.lns-r>div{flex:1;min-width:0}.lns-r small{display:block;color:var(--g,#2ee07a);font-weight:600;font-size:12px;margin-bottom:2px}',
   '.lns-r span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:15px}',
   '.lns-r button{width:36px;height:36px;border:0;border-radius:50%;background:rgba(255,255,255,.08);color:var(--tx,#eef4f0);font-size:15px}',
   '.lns-em{text-align:center;color:var(--mu,#8b9a91);padding:24px 0;margin:0}',
   '.lns-chip{display:flex;align-items:center;gap:8px;padding:8px 14px;background:var(--p1);border-top:1px solid var(--ln);color:var(--g,#2ee07a);font:600 13px system-ui,sans-serif;cursor:pointer}.lns-chip[hidden]{display:none}',
   '.lns-chip svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}.lns-chip span{flex:1}.lns-chip em{font-style:normal;opacity:.8}'
  ].join('');
  document.head.appendChild(css);

  var ov=null,st={d:0,h:0,m:0},lpT=null,lpDone=false,sx=0,sy=0,cnt=0,fails=0,lastCid=null;
  function p2(n){return(n<10?'0':'')+n}
  function sod(d){var x=new Date(d);x.setHours(0,0,0,0);return x}
  function dayLab(d,i){return i===0?'Hari Ini':i===1?'Besok':DAY[d.getDay()]+', '+d.getDate()+' '+MON[d.getMonth()]}
  function tLab(d){return d.getDate()+' '+MON[d.getMonth()]+' pukul '+p2(d.getHours())+'.'+p2(d.getMinutes())}
  function when(iso){var d=new Date(iso),n=Math.round((sod(d)-sod(new Date()))/864e5);return(n===0?'Hari Ini':n===1?'Besok':d.getDate()+' '+MON[d.getMonth()])+' · '+p2(d.getHours())+'.'+p2(d.getMinutes())}
  function pick(){var b=sod(new Date());b.setDate(b.getDate()+st.d);b.setHours(st.h,st.m,0,0);return b}

  function close(){var o=ov;if(!o)return;ov=null;o.classList.remove('on');setTimeout(function(){if(o.parentNode)o.parentNode.removeChild(o)},260)}
  function sheet(){
    if(!ov){
      var o=document.createElement('div');o.className='lns-ov';
      o.innerHTML='<div class="lns-bd"></div><div class="lns-sh" role="dialog" aria-label="Jadwalkan pesan"><div class="lns-gr"></div></div>';
      o.querySelector('.lns-bd').onclick=close;
      document.body.appendChild(o);ov=o;
      requestAnimationFrame(function(){requestAnimationFrame(function(){o.classList.add('on')})});
    }
    var s=ov.querySelector('.lns-sh');s.innerHTML='<div class="lns-gr"></div>';return s;
  }
  function wheel(cls,n,label,idx,on){
    var w=document.createElement('div'),at=idx;w.className='lns-w '+cls;
    for(var i=0;i<n;i++){var e=document.createElement('div');e.textContent=label(i);(function(j){e.onclick=function(){w.scrollTo({top:j*IH,behavior:'smooth'})}})(i);w.appendChild(e)}
    function paint(k){var c=w.children;for(var j=0;j<n;j++)c[j].dataset.k=Math.min(3,Math.abs(j-k))}
    w.addEventListener('scroll',function(){var k=Math.max(0,Math.min(n-1,Math.round(w.scrollTop/IH)));if(k!==at){at=k;paint(k);on(k)}},{passive:true});
    paint(idx);w.__go=function(){w.scrollTop=idx*IH};return w;
  }
  async function pending(cid){
    try{var r=await sb.from('scheduled_messages').select('id,body,send_at').eq('conversation_id',cid).eq('status','pending').order('send_at');return r.error?null:(r.data||[])}catch(e){return null}
  }
  function openPicker(){
    var v=$('txt').value.trim();if(!v||!cur||editing)return;
    var t=new Date(Date.now()+10*60000);t.setMinutes(0,0,0);t.setHours(t.getHours()+1);
    st.d=Math.round((sod(t)-sod(new Date()))/864e5);st.h=t.getHours();st.m=0;
    var s=sheet();
    s.insertAdjacentHTML('beforeend','<div class="lns-hd"><b>Jadwalkan pesan</b><button type="button" class="lns-ls" hidden></button></div><div class="lns-pv"></div><div class="lns-wh"><div class="lns-bar"></div></div><button type="button" class="lns-ok"></button>');
    s.querySelector('.lns-pv').textContent=v;
    var box=s.querySelector('.lns-wh'),ok=s.querySelector('.lns-ok'),b0=sod(new Date());
    function upd(){var d=pick(),g=d.getTime()>Date.now()+30000;ok.disabled=!g;ok.textContent=g?'Kirim '+tLab(d):'Pilih waktu yang akan datang'}
    var wd=wheel('d',ND,function(i){var d=new Date(b0);d.setDate(d.getDate()+i);return dayLab(d,i)},st.d,function(i){st.d=i;upd()});
    var wH=wheel('h',24,p2,st.h,function(i){st.h=i;upd()});
    var wM=wheel('m',60,p2,st.m,function(i){st.m=i;upd()});
    box.appendChild(wd);box.appendChild(wH);box.appendChild(wM);[wd,wH,wM].forEach(function(w){w.__go()});
    upd();ok.onclick=submit;
    var ls=s.querySelector('.lns-ls');ls.onclick=openList;if(cnt){ls.hidden=false;ls.textContent='Terjadwal ('+cnt+')'}
  }
  async function submit(){
    var d=pick(),v=$('txt').value.trim();
    if(!v||!cur||!me)return close();
    if(d.getTime()<=Date.now()+30000)return toast('Pilih waktu yang akan datang');
    if(navigator.onLine===false)return toast('Butuh internet untuk menjadwalkan');
    var cv=cur,rpm=reply,lab=tLab(d),row={conversation_id:cv.id,sender_id:me.id,body:v,send_at:d.toISOString()};
    if(rpm&&rpm.id&&!/^t/.test(String(rpm.id)))row.reply_to=rpm.id;
    var r;try{r=await sb.from('scheduled_messages').insert(row)}catch(e){r={error:e}}
    if(r.error){var m=String(r.error.message||'');return toast(r.error.code==='42P01'||/scheduled_messages/.test(m)&&/exist|find|cache/i.test(m)?'Fitur belum aktif: jalankan SQL jadwal di Supabase':'Gagal menjadwalkan')}
    close();$('txt').value='';grow();clearTimeout(tIdle);typSend('');clearReply();$('emo').hidden=true;
    toast('Terjadwal · '+lab);refresh();
  }
  async function openList(){
    var cid=cur&&cur.id;if(!cid)return;
    var s=sheet();
    s.insertAdjacentHTML('beforeend','<div class="lns-hd"><b>Pesan terjadwal</b></div><div class="lns-li"></div><button type="button" class="lns-ok lns-bk">Tutup</button>');
    s.querySelector('.lns-bk').onclick=close;
    var box=s.querySelector('.lns-li');box.innerHTML='<p class="lns-em">Memuat…</p>';
    var rows=await pending(cid);if(!ov)return;
    if(!rows||!rows.length){box.innerHTML='<p class="lns-em"></p>';box.firstChild.textContent=rows?'Belum ada pesan terjadwal.':'Gagal memuat.';return}
    box.textContent='';
    rows.forEach(function(r){
      var e=document.createElement('div');e.className='lns-r';
      e.innerHTML='<div><small></small><span></span></div><button type="button" aria-label="Batalkan">✕</button>';
      e.querySelector('small').textContent=when(r.send_at);e.querySelector('span').textContent=r.body;
      e.querySelector('button').onclick=async function(){
        var x;try{x=await sb.from('scheduled_messages').delete().eq('id',r.id).eq('status','pending')}catch(er){x={error:er}}
        if(x.error)return toast('Gagal membatalkan');
        if(e.parentNode)e.parentNode.removeChild(e);toast('Jadwal dibatalkan');refresh();
        if(!box.children.length)box.innerHTML='<p class="lns-em">Belum ada pesan terjadwal.</p>';
      };
      box.appendChild(e);
    });
  }

  /* chip "N pesan terjadwal" di atas kolom ketik */
  var chip=document.createElement('div');chip.className='lns-chip';chip.hidden=true;
  chip.innerHTML='<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg><span></span><em>Lihat</em>';
  var rpEl=$('rp');if(rpEl&&rpEl.parentNode)rpEl.parentNode.insertBefore(chip,rpEl);
  chip.onclick=openList;
  async function refresh(){
    var cid=cur&&cur.id;if(!cid||!me||fails>=3){chip.hidden=true;cnt=0;return}
    var rows=await pending(cid);if(!cur||cur.id!==cid)return;
    if(rows===null){fails++;chip.hidden=true;cnt=0;return}
    fails=0;cnt=rows.length;chip.hidden=!cnt;chip.querySelector('span').textContent=cnt+' pesan terjadwal';
  }
  setInterval(function(){var cid=cur&&cur.id||null;if(cid!==lastCid){lastCid=cid;refresh()}},1500);
  setInterval(function(){if(cur&&!document.hidden)refresh()},30000);

  /* tahan tombol kirim (ada teks) -> sheet jadwal */
  var b=$('snd');
  function cancel(){if(lpT){clearTimeout(lpT);lpT=null}}
  b.addEventListener('pointerdown',function(e){
    lpDone=false;if(e.button>0||b.dataset.m!=='send'||editing||rc)return;
    sx=e.clientX;sy=e.clientY;cancel();
    lpT=setTimeout(function(){lpT=null;if(b.dataset.m!=='send'||editing||rc)return;lpDone=true;try{navigator.vibrate&&navigator.vibrate(15)}catch(x){}openPicker()},450);
  });
  ['pointerup','pointercancel','pointerleave'].forEach(function(ev){b.addEventListener(ev,cancel)});
  b.addEventListener('pointermove',function(e){if(lpT&&Math.hypot(e.clientX-sx,e.clientY-sy)>12)cancel()});
  window.addEventListener('pointerdown',function(e){if(!(e.target.closest&&e.target.closest('#snd')))lpDone=false},true);
  window.addEventListener('click',function(e){if(lpDone&&e.target.closest&&e.target.closest('#snd')){e.stopPropagation();e.preventDefault();lpDone=false}},true);
  b.addEventListener('contextmenu',function(e){if(b.dataset.m==='send'){e.preventDefault();if(!lpDone&&!ov){lpDone=true;openPicker()}}});

  /* tombol Back / Esc menutup sheet */
  var ob=window.lnChatBack;window.lnChatBack=function(){if(ov){close();return true}return ob?ob.apply(this,arguments):false};
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&ov)close()});
})();
'''
h = h.replace(ANCHOR, ANCHOR + "\n" + JS, 1)
arg.write_text(h, encoding="utf-8")
print("patch-schedule: selesai ->", arg)
