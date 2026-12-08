/* LN TABS & CALLS UI */
(function(){
if(window.lnTabs)return;
var top=document.querySelector('#list .top');if(!top||!$('chats'))return;
var RX=/^📞 (Panggilan (?:suara|video)(?: · ([\d:]+))?|Tidak dijawab|Panggilan ditolak|Panggilan dibatalkan)$/;
var SK='ln-calls-seen',tab='chat',panel=null,calls=[],busy=false,loaded=false;
function el(t,c,h){var e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e}
function p2(n){return n<10?'0'+n:''+n}
function when(s){
  var d=new Date(s),n=new Date(),y=new Date(n.getTime()-864e5),t=p2(d.getHours())+'.'+p2(d.getMinutes());
  if(d.toDateString()===n.toDateString())return 'Hari ini '+t;
  if(d.toDateString()===y.toDateString())return 'Kemarin '+t;
  return p2(d.getDate())+'/'+p2(d.getMonth()+1)+' '+t;
}
function seenAt(){try{var v=localStorage.getItem(SK);if(v===null){localStorage.setItem(SK,String(Date.now()));return Date.now()}return +v||0}catch(e){return Date.now()}}
function markSeen(){try{localStorage.setItem(SK,String(Date.now()))}catch(e){}badge(0)}

var ICO={
  chat:'<path d="M21 11.5a8.4 8.4 0 0 1-12.3 7.4L3 20.5l1.7-5.3A8.5 8.5 0 1 1 21 11.5z"/>',
  st:'<circle cx="12" cy="12" r="9" stroke-dasharray="3 3"/><circle cx="12" cy="12" r="3.5"/>',
  cl:'<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8.1 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>'
};
function svg(k){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+ICO[k]+'</svg>'}

var css=el('style');
css.textContent=
'#list .top h1{display:none}#list .top{gap:12px}#ln-tabs{display:flex;gap:10px;flex:1;min-width:0}'+
'#ln-tabs button{position:relative;display:flex;align-items:center;justify-content:center;gap:8px;height:46px;min-width:46px;padding:0 12px;border:0;border-radius:99px;background:rgba(255,255,255,.07);color:var(--tx,#eef4f0);cursor:pointer;font-family:inherit;font-weight:700;font-size:17px;transition:background .15s}'+
'#ln-tabs button svg{width:23px;height:23px;flex:none}#ln-tabs button span{display:none}'+
'#ln-tabs button.on{padding:0 20px 0 16px;background:linear-gradient(135deg,#2ee07a,#18b45c);color:#04180c;box-shadow:0 6px 22px rgba(46,224,122,.35)}#ln-tabs button.on span{display:inline}'+
'#ln-tabs .bd{position:absolute;top:-3px;right:-3px;min-width:20px;height:20px;box-sizing:border-box;padding:0 5px;border-radius:10px;background:#e5383b;color:#fff;font-size:11.5px;font-weight:800;line-height:20px;text-align:center;font-style:normal;border:2px solid var(--p1,#0a0e0c)}#ln-tabs .bd:empty{display:none}'+
'#ln-tabs .dt{position:absolute;top:2px;right:2px;width:11px;height:11px;border-radius:50%;background:var(--g,#2ee07a);border:2px solid var(--p1,#0a0e0c);display:none}#ln-tabs button.nw .dt{display:block}#ln-tabs button.on .dt{display:none}'+
'#ln-clp{flex:1;min-height:0;overflow:auto;padding-bottom:12px}#ln-clp[hidden]{display:none}'+
'#ln-clp .ar{display:inline-block;width:1.1em;font-weight:800}#ln-clp .ar.o{color:var(--g,#2ee07a)}#ln-clp .ar.m,#ln-clp .miss b{color:#ff6b6b}'+
'.lncb{flex:none;width:42px;height:42px;border-radius:50%;border:0;background:var(--p3,#161d19);color:var(--g,#2ee07a);display:grid;place-items:center;cursor:pointer}.lncb svg{width:20px;height:20px}';
document.head.appendChild(css);

var bar=el('div');bar.id='ln-tabs';
bar.innerHTML=[['chat','Chat'],['st','Status'],['cl','Telepon']].map(function(t){return '<button type="button" data-t="'+t[0]+'" aria-label="'+t[1]+'">'+svg(t[0])+'<span>'+t[1]+'</span><i class="bd"></i><i class="dt"></i></button>'}).join('');
top.insertBefore(bar,$('meBtn'));
bar.onclick=function(e){var b=e.target.closest('button');if(b)go(b.dataset.t)};

panel=el('div');panel.id='ln-clp';panel.hidden=true;$('list').insertBefore(panel,$('chats'));

function badge(n){var i=bar.querySelector('[data-t="cl"] .bd');i.textContent=n>0?(n>99?'99+':n):''}
function dot(on){bar.querySelector('[data-t="st"]').classList.toggle('nw',!!on)}

function go(t){
  tab=t;
  [].forEach.call(bar.children,function(b){b.classList.toggle('on',b.dataset.t===t)});
  var sr=document.querySelector('#list .search'),sp=$('ln-stp');
  if(sr)sr.style.display=t==='chat'?'':'none';
  $('chats').style.display=t==='chat'?'':'none';
  if(sp)sp.hidden=t!=='st';
  panel.hidden=t!=='cl';
  if(t==='st'&&window.lnStatus)window.lnStatus.refresh();
  if(t==='cl'){markSeen();load()}
}

/* ---------- riwayat panggilan ---------- */
function parse(rows){
  var out=[];
  rows.forEach(function(m){
    var x=RX.exec(m.body||'');if(!x)return;
    var k=null;try{k=clr[String(m.conversation_id)]}catch(e){}
    if(k&&k.at&&new Date(m.created_at)<=new Date(k.at))return;
    var mine=m.sender_id===me.id,vid=/^Panggilan video/.test(x[1]),c={id:m.id,cid:String(m.conversation_id),t:m.created_at,vid:vid,dur:x[2]||''};
    if(x[2]){c.type=mine?'out':'in';c.label=''}
    else if(/^Tidak dijawab/.test(x[1])){if(mine){c.type='out';c.label='Tidak dijawab'}else{c.type='miss';c.label='Tak terjawab'}}
    else if(/dibatalkan/.test(x[1])){if(mine){c.type='out';c.label='Dibatalkan'}else{c.type='miss';c.label='Tak terjawab'}}
    else{if(mine){c.type='out';c.label='Ditolak'}else{c.type='in';c.label='Kamu menolak'}}
    out.push(c);
  });
  return out;
}
function groupCalls(list){
  var g=[];
  list.forEach(function(c){
    var p=g[g.length-1];
    if(p&&p.cid===c.cid&&p.type===c.type&&p.label===c.label&&!c.dur&&!p.dur&&new Date(p.t).toDateString()===new Date(c.t).toDateString())p.n++;
    else{c.n=1;g.push(c)}
  });
  return g;
}
async function load(){
  if(!me||!sb||busy)return;busy=true;
  try{
    var r=await sb.from('messages').select('id,conversation_id,sender_id,body,created_at').like('body','📞 %').order('created_at',{ascending:false}).limit(200);
    if(r.error)throw r.error;
    var rows=r.data||[];
    if(rows.some(function(m){return !cmap[String(m.conversation_id)]})){
      var cr=await sb.rpc('my_chats');
      (cr.data||[]).forEach(function(c){cmap[String(c.id)]={id:c.id,name:c.other_name,user:c.other_username,av:c.other_avatar,bio:c.other_bio}});
    }
    calls=parse(rows).filter(function(c){return cmap[c.cid]});
    var sa=seenAt();
    if(tab==='cl')markSeen();else badge(calls.filter(function(c){return c.type==='miss'&&new Date(c.t).getTime()>sa}).length);
    loaded=true;draw();
  }catch(e){if(!loaded){panel.innerHTML='';panel.appendChild(el('div','empty','Gagal memuat riwayat panggilan.'))}}
  busy=false;
}
function callBack(c){
  (async function(){
    try{await openChat(c)}catch(e){}
    var n=0;(function w(){if(cur&&cur.id===c.id){startCall();return}if(++n<25)setTimeout(w,120)})();
  })();
}
function draw(){
  panel.innerHTML='';
  var list=groupCalls(calls);
  if(!list.length){panel.appendChild(el('div','empty','Belum ada riwayat panggilan.<br>Panggilan suara kamu akan muncul di sini.'));return}
  list.forEach(function(c){
    var p=cmap[c.cid];
    var r=el('div','row'+(c.type==='miss'?' miss':'')),w=el('div','avw','<div class="av"></div>');
    setAv(w.firstChild,p.name,p.av);
    var inf=el('div','inf','<b></b><span></span>');
    inf.firstChild.textContent=(p.name||'Pengguna')+(c.n>1?' ('+c.n+')':'');
    var ar=el('i','ar '+(c.type==='out'?'o':c.type==='miss'?'m':''));ar.style.fontStyle='normal';ar.textContent=c.type==='out'?'↗':'↙';
    var sp=inf.lastChild;sp.appendChild(ar);
    sp.appendChild(document.createTextNode(when(c.t)+(c.dur?' · '+c.dur:c.label?' · '+c.label:'')+(c.vid?' · Video':'')));
    var b=el('button','lncb',svg('cl'));b.type='button';b.setAttribute('aria-label','Telepon');
    b.onclick=function(e){e.stopPropagation();callBack(p)};
    r.appendChild(w);r.appendChild(inf);r.appendChild(b);
    r.onclick=function(){openChat(p)};
    panel.appendChild(r);
  });
}

window.lnTabs={go:go,dot:dot,tab:function(){return tab},refresh:load};
try{if(typeof callLog==='function'){var cb=callLog;callLog=function(){var v=cb.apply(this,arguments);setTimeout(load,1500);return v}}}catch(e){}
var wait=setInterval(function(){if(me&&sb){clearInterval(wait);load();if(window.lnStatus&&window.lnStatus.unseen())dot(true)}},400);
setInterval(function(){if(!document.hidden&&me&&sb)load()},45000);
document.addEventListener('visibilitychange',function(){if(!document.hidden)load()});
go('chat');
})();
