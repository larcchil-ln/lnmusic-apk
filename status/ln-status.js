/* LN STATUS UI */
(function(){
if(window.lnStatus)return;
var BUCKET='status-media',DUR=5000,MAXSEC=30,MAXMB=40;
var BG=['#18b45c','#0ea5e9','#8b5cf6','#ec4899','#f59e0b','#ef4444','#14b8a6','#334155'];
var groups=[],seenIds={},urlc={},busy=false,strip=null,V=null,C=null;
function el(t,c,h){var e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e}
function p2(n){return n<10?'0'+n:''+n}
function when(s){var d=new Date(s),t=p2(d.getHours())+'.'+p2(d.getMinutes());return d.toDateString()===new Date().toDateString()?'Hari ini '+t:'Kemarin '+t}
function note(t){var x=$('toast');if(!x)return;x.textContent=t;x.hidden=false;clearTimeout(note.t);note.t=setTimeout(function(){x.hidden=true},2800)}
function nm(u){return u?(u.display_name||u.username||'Pengguna'):'Pengguna'}

var css=el('style');css.id='ln-st-css';
css.textContent=
'#ln-sts{flex:none;display:flex;gap:14px;overflow-x:auto;padding:10px 16px 8px;scrollbar-width:none}#ln-sts::-webkit-scrollbar{display:none}'+
'.lns{flex:none;width:64px;text-align:center;cursor:pointer;background:none;border:0;color:var(--tx,#eee);padding:0;font:inherit}'+
'.lns .rg{width:62px;height:62px;border-radius:50%;padding:3px;box-sizing:border-box;border:2.5px solid var(--g,#2ee07a);position:relative}'+
'.lns.sn .rg{border-color:rgba(255,255,255,.22)}.lns.me .rg{border:2px dashed rgba(255,255,255,.35)}.lns.me.has .rg{border:2.5px solid var(--g,#2ee07a)}'+
'.lns .sa{width:100%;height:100%;border-radius:50%;overflow:hidden;display:grid;place-items:center;background:linear-gradient(145deg,#1f8f55,#0d3d24);font-weight:800;color:#fff}'+
'.lns .sa img{width:100%;height:100%;object-fit:cover}'+
'.lns .pl{position:absolute;right:-2px;bottom:-2px;width:20px;height:20px;border-radius:50%;background:var(--g,#2ee07a);color:#04130a;font-weight:900;font-size:15px;line-height:20px}'+
'.lns small{display:block;margin-top:5px;font-size:11px;color:var(--mu,#8b9a91);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#ln-sv,#ln-sc{position:fixed;inset:0;z-index:95;background:#000;color:#fff;display:flex;flex-direction:column;touch-action:none;user-select:none;-webkit-user-select:none}'+
'#ln-sv[hidden],#ln-sc[hidden]{display:none}'+
'#ln-sv .bars{display:flex;gap:4px;padding:calc(env(safe-area-inset-top,0px) + 8px) 10px 0}#ln-sv .bars i{flex:1;height:3px;border-radius:2px;background:rgba(255,255,255,.3);overflow:hidden}#ln-sv .bars b{display:block;height:100%;width:0;background:#fff}'+
'#ln-sv .hd{display:flex;align-items:center;gap:10px;padding:10px 8px;z-index:2}#ln-sv .hd .sa{width:38px;height:38px;border-radius:50%;overflow:hidden;display:grid;place-items:center;background:#1a5c3a;font-weight:800}#ln-sv .hd img{width:100%;height:100%;object-fit:cover}'+
'#ln-sv .hd div.t{flex:1;min-width:0}#ln-sv .hd b{display:block;font-size:15px}#ln-sv .hd span{font-size:12px;opacity:.75}'+
'.lnb{background:none;border:0;color:#fff;font-size:22px;padding:8px 10px;cursor:pointer}'+
'#ln-sv .st{flex:1;position:relative;display:grid;place-items:center;overflow:hidden}#ln-sv .st img,#ln-sv .st video{max-width:100%;max-height:100%;object-fit:contain}'+
'#ln-sv .tx{position:absolute;inset:0;display:grid;place-items:center;padding:28px;text-align:center;font-weight:700;line-height:1.3;word-break:break-word;white-space:pre-wrap}'+
'#ln-sv .cp{position:absolute;left:0;right:0;bottom:0;padding:40px 20px calc(env(safe-area-inset-bottom,0px) + 18px);text-align:center;font-size:15px;background:linear-gradient(transparent,rgba(0,0,0,.7));white-space:pre-wrap}'+
'#ln-sv .ft{display:flex;justify-content:center;padding:10px 0 calc(env(safe-area-inset-bottom,0px) + 10px);background:#000}#ln-sv .ft .lnb{font-size:14px}'+
'#ln-sv .vl{position:absolute;left:0;right:0;bottom:0;max-height:60%;overflow:auto;background:#101612;padding:14px 18px calc(env(safe-area-inset-bottom,0px) + 14px);border-radius:18px 18px 0 0;z-index:3}'+
'#ln-sv .vl div{padding:8px 0;border-bottom:1px solid rgba(255,255,255,.07);font-size:14px}'+
'#ln-sc .tp{display:flex;align-items:center;gap:6px;padding:calc(env(safe-area-inset-top,0px) + 6px) 6px 6px}#ln-sc .tp b{flex:1}'+
'#ln-sc .bd{flex:1;display:grid;place-items:center;position:relative;overflow:hidden}#ln-sc .bd img,#ln-sc .bd video{max-width:100%;max-height:100%}'+
'#ln-sc textarea{position:absolute;inset:0;width:100%;height:100%;box-sizing:border-box;padding:70px 26px;background:transparent;border:0;outline:0;color:#fff;text-align:center;font-family:inherit;font-weight:700;font-size:26px;line-height:1.3;resize:none}'+
'#ln-sc .ch{display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:24px;width:100%;box-sizing:border-box}#ln-sc .ch button{padding:26px 10px;border-radius:18px;border:1px solid rgba(255,255,255,.12);background:#101612;color:#fff;font-size:15px;font-weight:700;cursor:pointer}'+
'#ln-sc .bt{display:flex;align-items:center;gap:10px;padding:10px 12px calc(env(safe-area-inset-bottom,0px) + 12px);background:#0a0e0c}#ln-sc .bt input{flex:1;min-width:0;padding:12px 14px;border-radius:22px;border:1px solid rgba(255,255,255,.12);background:#101612;color:#fff;font-size:15px;outline:0}'+
'#ln-sc .bt .go{width:46px;height:46px;border-radius:50%;border:0;background:var(--g,#2ee07a);color:#04130a;font-size:20px;font-weight:900;cursor:pointer}'+
'#ln-sc .dots{display:flex;gap:10px;flex:1;overflow-x:auto}#ln-sc .dots i{flex:none;width:28px;height:28px;border-radius:50%;border:2px solid rgba(255,255,255,.4)}#ln-sc .dots i.on{border-color:#fff;transform:scale(1.15)}';
css.textContent+='#ln-stp{flex:1;min-height:0;overflow:auto;padding-bottom:12px}#ln-stp[hidden]{display:none}'+
'.avw.ring .av{box-shadow:0 0 0 2px var(--p1,#0a0e0c),0 0 0 4.5px var(--g,#2ee07a)}.avw.ring.sn .av{box-shadow:0 0 0 2px var(--p1,#0a0e0c),0 0 0 4.5px rgba(255,255,255,.25)}'+
'.lnp{position:absolute;right:-3px;bottom:-3px;width:20px;height:20px;border-radius:50%;background:var(--g,#2ee07a);color:#04130a;font-weight:900;font-size:15px;line-height:20px;text-align:center;border:2px solid var(--p1,#0a0e0c);box-sizing:border-box}'+
'.lnh{padding:14px 20px 4px;font-size:12px;font-weight:700;letter-spacing:.3px;color:var(--mu,#8b9a91)}'+
'.lnadd{flex:none;width:36px;height:36px;border-radius:50%;border:0;background:var(--p3,#161d19);color:var(--g,#2ee07a);font-size:22px;font-weight:700;cursor:pointer}';
document.head.appendChild(css);

function avatar(box,u){setAv(box,nm(u),u&&u.avatar_url)}
function sign(path){
  if(urlc[path])return Promise.resolve(urlc[path]);
  return sb.storage.from(BUCKET).createSignedUrl(path,3600).then(function(r){var u=r&&r.data&&r.data.signedUrl;if(u)urlc[path]=u;return u})
}

/* ---------- muat & tampilkan strip ---------- */
async function load(){
  if(busy||!me||!sb)return;busy=true;
  try{
    var r=await sb.from('statuses').select('id,user_id,kind,media_path,body,bg,created_at,expires_at').order('created_at',{ascending:true}).limit(300);
    if(r.error)throw r.error;
    var now=Date.now(),live=[],old=[];
    (r.data||[]).forEach(function(s){(new Date(s.expires_at).getTime()>now?live:old).push(s)});
    var mine=old.filter(function(s){return s.user_id===me.id});
    if(mine.length){   /* bersihkan status milik sendiri yang sudah kedaluwarsa */
      var paths=mine.map(function(s){return s.media_path}).filter(Boolean);
      try{if(paths.length)await sb.storage.from(BUCKET).remove(paths)}catch(e){}
      try{await sb.from('statuses').delete().in('id',mine.map(function(s){return s.id}))}catch(e){}
    }
    var sv=await sb.from('status_views').select('status_id').eq('viewer_id',me.id).limit(1000);
    seenIds={};(sv.data||[]).forEach(function(x){seenIds[x.status_id]=1});
    var uids={};uids[me.id]=1;live.forEach(function(s){uids[s.user_id]=1});
    var pr=await sb.from('profiles').select('id,username,display_name,avatar_url').in('id',Object.keys(uids));
    var pm={};(pr.data||[]).forEach(function(u){pm[u.id]=u});
    var by={};live.forEach(function(s){(by[s.user_id]=by[s.user_id]||{uid:s.user_id,u:pm[s.user_id],items:[]}).items.push(s)});
    var arr=Object.keys(by).map(function(k){var g=by[k];g.unseen=g.items.some(function(s){return !seenIds[s.id]});g.last=g.items[g.items.length-1].created_at;return g});
    var mineG=by[me.id]||{uid:me.id,u:pm[me.id],items:[],unseen:false};
    groups=[mineG].concat(arr.filter(function(g){return g.uid!==me.id}).sort(function(a,b){return (b.unseen-a.unseen)||(new Date(b.last)-new Date(a.last))}));
    render();
  }catch(e){/* tabel belum dibuat / offline: strip tetap tampil dengan tombol tambah */ if(!groups.length){groups=[{uid:me.id,u:null,items:[]}];render()}}
  busy=false;
}
function rowFor(g,i){
  var isMe=g.uid===me.id,has=g.items.length>0;
  var r=el('div','row'),w=el('div','avw'+(has?(isMe||g.unseen?' ring':' ring sn'):''),'<div class="av"></div>'+(isMe&&!has?'<span class="lnp">+</span>':''));
  avatar(w.firstChild,g.u);
  var inf=el('div','inf','<b></b><span></span>');
  inf.firstChild.textContent=isMe?'Status saya':nm(g.u);
  inf.lastChild.textContent=isMe?(has?when(g.items[g.items.length-1].created_at):'Ketuk untuk menambahkan status'):when(g.last);
  r.appendChild(w);r.appendChild(inf);
  if(isMe&&has){var pl=el('button','lnadd','+');pl.type='button';pl.setAttribute('aria-label','Tambah status');pl.onclick=function(e){e.stopPropagation();openCreate()};r.appendChild(pl)}
  r.onclick=function(){if(isMe&&!has)openCreate();else openView(i)};
  return r;
}
function render(){
  var l=$('list');if(!l)return;
  if(!strip){strip=el('div');strip.id='ln-stp';strip.hidden=!(window.lnTabs&&window.lnTabs.tab()==='st');l.insertBefore(strip,$('chats'))}
  strip.innerHTML='';strip.appendChild(rowFor(groups[0],0));
  var un=[],sn=[];groups.forEach(function(g,i){if(i)(g.unseen?un:sn).push([g,i])});
  function sec(t,a){if(!a.length)return;strip.appendChild(el('div','lnh',t));a.forEach(function(x){strip.appendChild(rowFor(x[0],x[1]))})}
  sec('Pembaruan terbaru',un);sec('Sudah dilihat',sn);
  if(!un.length&&!sn.length)strip.appendChild(el('div','empty','Belum ada pembaruan status dari teman.'));
  if(window.lnTabs)window.lnTabs.dot(un.length>0);
}

/* ---------- penampil ---------- */
function openView(gi){
  var g=groups[gi];if(!g||!g.items.length)return;
  var i=0;if(g.uid!==me.id){var f=g.items.findIndex(function(s){return !seenIds[s.id]});i=f<0?0:f}
  if(!V){V=el('div');V.id='ln-sv';document.body.appendChild(V)}
  V.hidden=false;V.g=g;V.gi=gi;showItem(i);
}
function closeView(){if(!V)return;cancelAnimationFrame(V.raf);V.hidden=true;V.innerHTML='';V.idx=-1;load()}
function showItem(i){
  var g=V.g,s=g.items[i];
  if(!s){/* habis: lanjut ke teman berikutnya yang belum dilihat, atau tutup */
    var nx=null;for(var k=V.gi+1;k<groups.length;k++){if(groups[k].items.length&&groups[k].uid!==me.id){nx=k;break}}
    if(nx!=null){cancelAnimationFrame(V.raf);V.g=groups[nx];V.gi=nx;return showItem(0)}
    return closeView();
  }
  cancelAnimationFrame(V.raf);V.idx=i;V.paused=false;V.ready=false;V.el=0;V.dur=DUR;V.vid=null;
  var own=g.uid===me.id;
  V.innerHTML='<div class="bars"></div><div class="hd"><button class="lnb" data-a="x" type="button" aria-label="Tutup">←</button><div class="sa"></div><div class="t"><b></b><span></span></div>'+(own?'<button class="lnb" data-a="del" type="button" aria-label="Hapus">🗑</button>':'')+'</div><div class="st"></div>'+(own?'<div class="ft"><button class="lnb" data-a="vw" type="button">👁 <span id="lnVc">…</span></button></div>':'');
  var bars=V.querySelector('.bars');g.items.forEach(function(x,k){var b=el('i','','<b></b>');b.firstChild.style.width=k<i?'100%':'0';bars.appendChild(b)});
  V.fill=bars.children[i].firstChild;
  avatar(V.querySelector('.hd .sa'),g.u);V.querySelector('.hd b').textContent=own?'Status saya':nm(g.u);V.querySelector('.hd span').textContent=when(s.created_at);
  var st=V.querySelector('.st');
  if(s.kind==='text'){
    var t=el('div','tx');t.textContent=s.body||'';t.style.background=s.bg||BG[0];var L=(s.body||'').length;t.style.fontSize=(L>180?18:L>80?23:30)+'px';st.appendChild(t);V.ready=true;
  }else{
    sign(s.media_path).then(function(u){
      if(V.idx!==i||V.g!==g||!u)return;
      if(s.kind==='image'){var im=el('img');im.onload=function(){V.ready=true};im.onerror=function(){V.ready=true};im.src=u;st.appendChild(im)}
      else{var v=el('video');v.playsInline=true;v.autoplay=true;v.src=u;V.vid=v;
        v.onloadedmetadata=function(){V.ready=true};v.onended=function(){showItem(i+1)};
        v.play&&v.play().catch(function(){v.muted=true;v.play().catch(function(){})});st.appendChild(v)}
      if(s.body){var c=el('div','cp');c.textContent=s.body;st.appendChild(c)}
    });
  }
  if(!own&&!seenIds[s.id]){seenIds[s.id]=1;sb.from('status_views').upsert({status_id:s.id,viewer_id:me.id},{onConflict:'status_id,viewer_id',ignoreDuplicates:true}).then(function(){},function(){})}
  if(own)sb.from('status_views').select('viewer_id',{count:'exact',head:true}).eq('status_id',s.id).then(function(r){var c=$('lnVc');if(c)c.textContent=(r&&r.count)||0});
  V.last=performance.now();V.raf=requestAnimationFrame(tick);
}
function tick(ts){
  if(!V||V.hidden)return;
  var dt=ts-V.last;V.last=ts;
  if(V.vid){if(V.vid.duration)V.fill.style.width=Math.min(100,V.vid.currentTime/V.vid.duration*100)+'%'}
  else if(V.ready&&!V.paused){V.el+=dt;V.fill.style.width=Math.min(100,V.el/V.dur*100)+'%';if(V.el>=V.dur)return showItem(V.idx+1)}
  V.raf=requestAnimationFrame(tick);
}
function pause(f){if(!V)return;V.paused=f;if(V.vid){f?V.vid.pause():V.vid.play().catch(function(){})}}
function viewers(){
  var s=V.g.items[V.idx];pause(true);
  sb.from('status_views').select('viewer_id,viewed_at').eq('status_id',s.id).order('viewed_at',{ascending:false}).then(async function(r){
    var rows=r.data||[],ids=rows.map(function(x){return x.viewer_id}),pm={};
    if(ids.length){var pr=await sb.from('profiles').select('id,username,display_name').in('id',ids);(pr.data||[]).forEach(function(u){pm[u.id]=u})}
    var box=el('div','vl');box.appendChild(el('b','','Dilihat oleh '+rows.length));
    if(!rows.length)box.appendChild(el('div','','Belum ada yang melihat.'));
    rows.forEach(function(x){var d=el('div');d.textContent=nm(pm[x.viewer_id])+' · '+when(x.viewed_at);box.appendChild(d)});
    box.onclick=function(){box.remove();pause(false)};V.appendChild(box);
  });
}
function delItem(btn){
  if(!btn.dataset.ok){btn.dataset.ok=1;btn.textContent='Yakin?';setTimeout(function(){btn.dataset.ok='';btn.textContent='🗑'},3000);return}
  var s=V.g.items[V.idx];pause(true);
  (async function(){
    try{if(s.media_path)await sb.storage.from(BUCKET).remove([s.media_path])}catch(e){}
    var r=await sb.from('statuses').delete().eq('id',s.id);
    if(r.error){note('Gagal menghapus status');pause(false);return}
    V.g.items.splice(V.idx,1);note('Status dihapus');
    if(V.g.items.length)showItem(Math.min(V.idx,V.g.items.length-1));else closeView();
  })();
}
document.addEventListener('click',function(e){
  if(!V||V.hidden)return;var b=e.target.closest('#ln-sv [data-a]');if(!b)return;e.stopPropagation();
  var a=b.dataset.a;if(a==='x')closeView();else if(a==='del')delItem(b);else if(a==='vw')viewers();
},true);
(function(){ /* ketuk kiri/kanan, tahan = jeda, geser bawah = tutup */
  var d=null;
  document.addEventListener('pointerdown',function(e){var st=e.target.closest('#ln-sv .st');if(!st||!V||V.hidden)return;d={x:e.clientX,y:e.clientY,t:Date.now(),w:st.clientWidth};setTimeout(function(){if(d)pause(true)},220)});
  function up(e){
    if(!d||!V)return;var q=d;d=null;var dy=e.clientY-q.y,held=Date.now()-q.t>220;
    if(dy>90)return closeView();
    pause(false);if(held||Math.abs(e.clientX-q.x)>20)return;
    if(e.clientX<q.w*0.3)showItem(Math.max(0,V.idx-1));else showItem(V.idx+1);
  }
  document.addEventListener('pointerup',up);document.addEventListener('pointercancel',function(){d=null;pause(false)});
})();

/* ---------- pembuat status ---------- */
function openCreate(){
  if(!C){C=el('div');C.id='ln-sc';document.body.appendChild(C)}
  C.hidden=false;C.mode='';C.file=null;C.bg=BG[0];
  C.innerHTML='<div class="tp"><button class="lnb" data-a="x" type="button">←</button><b>Status baru</b></div><div class="bd"><div class="ch"><button data-a="media" type="button">📷<br>Foto / Video</button><button data-a="text" type="button">✏️<br>Teks</button></div></div>';
  C.onclick=function(e){var b=e.target.closest('[data-a]');if(!b)return;var a=b.dataset.a;
    if(a==='x')closeCreate();else if(a==='media')pick();else if(a==='text')textMode();else if(a==='go')send();
    else if(a==='bg'){C.bg=b.dataset.c;var ta=C.querySelector('textarea');if(ta)ta.parentNode.style.background=C.bg;[].forEach.call(C.querySelectorAll('.dots i'),function(x){x.classList.toggle('on',x===b)})}};
}
function closeCreate(){if(!C)return;C.hidden=true;C.innerHTML='';if(C.obj){URL.revokeObjectURL(C.obj);C.obj=null}}
function bottom(withDots){return '<div class="bt">'+(withDots?'<div class="dots">'+BG.map(function(c,k){return '<i data-a="bg" data-c="'+c+'" style="background:'+c+'" class="'+(k?'':'on')+'"></i>'}).join('')+'</div>':'<input id="lnCap" maxlength="700" placeholder="Tambahkan keterangan…" autocomplete="off">')+'<button class="go" data-a="go" type="button" aria-label="Kirim">➤</button></div>'}
function textMode(){
  C.mode='text';
  C.innerHTML='<div class="tp"><button class="lnb" data-a="x" type="button">←</button><b>Status teks</b></div><div class="bd" style="background:'+C.bg+'"><textarea id="lnTx" maxlength="700" placeholder="Ketik status…"></textarea></div>'+bottom(true);
  setTimeout(function(){var t=$('lnTx');if(t)t.focus()},50);
}
function pick(){
  var f=el('input');f.type='file';f.accept='image/*,video/*';
  f.onchange=function(){var file=f.files&&f.files[0];if(!file)return;
    var vid=/^video\//.test(file.type);
    if(file.size>MAXMB*1048576){note('Ukuran maksimal '+MAXMB+' MB');return}
    var u=URL.createObjectURL(file);
    var go=function(){C.mode=vid?'video':'image';C.file=file;C.obj=u;
      C.innerHTML='<div class="tp"><button class="lnb" data-a="x" type="button">←</button><b>Pratinjau</b></div><div class="bd">'+(vid?'<video src="'+u+'" playsinline autoplay muted loop></video>':'<img src="'+u+'">')+'</div>'+bottom(false)};
    if(vid){var v=el('video');v.preload='metadata';v.onloadedmetadata=function(){if(v.duration>MAXSEC+0.5){URL.revokeObjectURL(u);note('Video maksimal '+MAXSEC+' detik')}else go()};v.onerror=function(){note('Video tidak bisa dibaca')};v.src=u}
    else go();
  };f.click();
}
function shrink(file){
  return new Promise(function(res,rej){
    var u=URL.createObjectURL(file),im=new Image();
    im.onload=function(){var m=1280,k=Math.min(1,m/Math.max(im.width,im.height)),c=document.createElement('canvas');c.width=Math.round(im.width*k);c.height=Math.round(im.height*k);c.getContext('2d').drawImage(im,0,0,c.width,c.height);URL.revokeObjectURL(u);c.toBlob(function(b){b?res(b):rej(1)},'image/jpeg',0.82)};
    im.onerror=function(){URL.revokeObjectURL(u);rej(1)};im.src=u;
  });
}
async function send(){
  var go=C.querySelector('[data-a="go"]');if(go.disabled)return;
  var row;
  if(C.mode==='text'){var tx=($('lnTx').value||'').trim();if(!tx){note('Tulis sesuatu dulu');return}row={kind:'text',body:tx,bg:C.bg}}
  else if(C.mode==='image'||C.mode==='video'){row={kind:C.mode,body:(($('lnCap')||{}).value||'').trim()||null}}
  else return;
  go.disabled=true;go.textContent='…';
  try{
    if(row.kind!=='text'){
      var blob=C.file,ext,ct;
      if(row.kind==='image'){blob=await shrink(C.file);ext='jpg';ct='image/jpeg'}
      else{ct=C.file.type||'video/mp4';ext=(C.file.name.split('.').pop()||'mp4').toLowerCase().replace(/[^a-z0-9]/g,'').slice(0,5)||'mp4'}
      var path=me.id+'/'+Date.now()+'-'+Math.random().toString(36).slice(2,8)+'.'+ext;
      var up=await sb.storage.from(BUCKET).upload(path,blob,{contentType:ct});
      if(up.error)throw up.error;row.media_path=path;
    }
    var r=await sb.from('statuses').insert(row);if(r.error)throw r.error;
    closeCreate();note('Status terkirim');load();
  }catch(e){go.disabled=false;go.textContent='➤';note('Gagal mengirim status. Coba lagi.')}
}

/* ---------- start ---------- */
window.lnStatus={open:function(){if(groups.length)openView(0)},create:openCreate,refresh:load,unseen:function(){return groups.some(function(g,i){return i&&g.unseen})}};
document.addEventListener('click',function(e){var t=e.target.closest('[data-ln-status]');if(t){e.preventDefault();var m=groups[0];if(m&&m.items.length)openView(0);else openCreate()}});
var wait=setInterval(function(){if(me&&sb&&$('list')){clearInterval(wait);load()}},400);
setInterval(function(){if(!document.hidden&&me&&sb)load()},60000);
document.addEventListener('visibilitychange',function(){if(!document.hidden)load()});
})();
