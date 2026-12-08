#!/usr/bin/env python3
"""Mode pilih pesan ala WhatsApp. Jalankan SETELAH patch-chatdelete.py."""
import pathlib, sys
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
chat = root / "www" / "chat.html"
if not chat.exists():
    chat = root / "chat.html"
h = chat.read_text(encoding="utf-8")
if "/* LN CHAT SELECT UI */" not in h:
    a = h.find("/* LN CHAT LOCAL DELETE INTEGRATION */")
    end = h.find("</script>", a)
    close = h.rfind("})();", a, end)
    if a < 0 or close < 0:
        raise SystemExit("patch-chatselect: anchor tidak ditemukan")
    js = r'''/* LN CHAT SELECT UI */
var lnBaseMenu=openMenu,lnBaseOpen=openChat,lnBar=null,lnDlg=null;
var lnCss=document.createElement('style');
lnCss.textContent='#ln-sel{position:fixed;z-index:60;display:flex;align-items:center;gap:2px;box-sizing:border-box;padding:env(safe-area-inset-top,0px) 4px 0;background:var(--p2,#101612);color:var(--tx,#fff)}#ln-sel[hidden],#ln-dlg[hidden]{display:none}#ln-sel button{width:40px;height:40px;flex:none;border:0;border-radius:50%;background:none;color:inherit;font-size:24px;line-height:1;padding:0;display:grid;place-items:center;-webkit-tap-highlight-color:transparent;transition:background .15s,color .15s}#ln-sel button:active{background:rgba(255,255,255,.14)}#ln-sel button[hidden]{display:none}#ln-sel button.on{color:var(--g,#2ee07a)}#ln-sel button.on[data-a=star] svg{fill:currentColor}#ln-sel b{flex:1;font-size:20px;font-weight:500;padding-left:10px}#ln-sel svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}#msgs .b.ln-del-selected{outline:2px solid var(--g,#2ee07a);outline-offset:3px;filter:brightness(.8)}#ln-dlg{position:fixed;inset:0;z-index:70;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.55);padding:30px}#ln-dlg>div{width:100%;max-width:340px;background:#fff;color:#555;border-radius:28px;padding:26px 22px 14px;font:16px system-ui,sans-serif}#ln-dlg nav{display:flex;justify-content:flex-end;gap:8px;margin-top:30px}#ln-dlg button{border:0;background:none;color:#2f5d3a;font:600 15px system-ui,sans-serif;padding:12px}#ln-dlg nav.st{flex-direction:column;align-items:flex-end;gap:0;margin-top:18px}#ln-dlg nav.st button{padding:14px 12px;font:600 16px system-ui,sans-serif}';
document.head.appendChild(lnCss);
function lnPicked(){return Object.keys(lnSelected).map(function(id){return mm[id]}).filter(Boolean)}
function lnPlaceBar(){var r=$('conv').getBoundingClientRect(),s=lnBar.style;s.left=r.left+'px';s.width=r.width+'px';s.top=r.top+'px';s.minHeight='60px'}
function lnMakeBar(){
  if(lnBar)return;lnBar=document.createElement('div');lnBar.id='ln-sel';lnBar.hidden=true;
  lnBar.innerHTML='<button type="button" data-a="x" aria-label="Batal">←</button><b></b><button type="button" data-a="copy" aria-label="Salin" hidden>'+ICPY+'</button><button type="button" data-a="pin" aria-label="Sematkan" hidden>'+IPIN+'</button><button type="button" data-a="edit" aria-label="Edit pesan" hidden>'+IED+'</button><button type="button" data-a="star" aria-label="Bintang"><svg viewBox="0 0 24 24"><path d="m12 3 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z"/></svg></button><button type="button" data-a="del" aria-label="Hapus"><svg viewBox="0 0 24 24"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/></svg></button><button type="button" data-a="more" aria-label="Lainnya">⋮</button>';
  lnBar.onclick=function(e){
    var b=e.target.closest('button');if(!b)return;var a=b.dataset.a,list=lnPicked();
    if(a==='x')lnCloseSelection();
    else if(a==='del')lnAskDelete();
    else if(a==='copy'&&list.length===1){var cm=list[0];lnCloseSelection();if(cm.body)copyTxt(cm.body)}
    else if(a==='pin'&&list.length===1){var pm=list[0];lnCloseSelection();togglePin(pm)}
    else if(a==='edit'&&list.length===1){var em=list[0];lnCloseSelection();if(canEdit(em))startEdit(em)}
    else if(a==='star'){var all=list.every(function(m){return stars[m.id]});lnCloseSelection();list.forEach(function(m){if(all||!stars[m.id])toggleStar(m)})}
    else if(list.length===1){var d=ids[list[0].id];lnCloseSelection();if(d)lnBaseMenu(d)}
  };
  document.body.appendChild(lnBar);window.addEventListener('resize',function(){if(lnSelecting)lnPlaceBar()});
}
function lnAskDelete(){
  var list=Object.keys(lnSelected);if(!list.length)return;
  /* satu pesan milik sendiri: ada pilihan "untuk semua orang"; lebih dari satu: hanya "untuk saya" */
  var m=list.length===1?mm[list[0]]:null,all=!!(m&&me&&m.sender_id===me.id&&!m.deleted&&!m.pending);
  if(!lnDlg){lnDlg=document.createElement('div');lnDlg.id='ln-dlg';document.body.appendChild(lnDlg)}
  lnDlg.innerHTML='<div role="dialog"><span></span><nav class="st">'+(all?'<button type="button" data-all>Hapus untuk semua orang</button>':'')+'<button type="button" data-yes>Hapus untuk saya</button><button type="button" data-no>Batal</button></nav></div>';
  lnDlg.querySelector('span').textContent=list.length>1?'Hapus '+list.length+' pesan?':'Hapus pesan?';lnDlg.hidden=false;
  lnDlg.onclick=function(e){
    if(e.target===lnDlg||e.target.closest('[data-no]'))lnDlg.hidden=true;
    else if(e.target.closest('[data-all]')){lnCloseSelection();retract(m)}
    else if(e.target.closest('[data-yes]')){lnCloseSelection();lnDeleteForMe(list)}
  };
}
lnRefreshSelection=function(){
  if(!lnSelecting)return;var n=Object.keys(lnSelected).length;
  if(!n)return lnCloseSelection();
  lnBar.querySelector('b').textContent=n;
  lnBar.querySelector('[data-a="more"]').style.visibility=n===1?'':'hidden';
  var one=n===1?lnPicked()[0]:null;
  function lnSh(a,v){var x=lnBar.querySelector('[data-a="'+a+'"]');if(x)x.hidden=!v;return x}
  lnSh('copy',!!(one&&one.body));
  var pbn=lnSh('pin',!!one);if(pbn&&one){var pp=isPinned(one.id);pbn.classList.toggle('on',!!pp);pbn.setAttribute('aria-label',pp?'Lepas sematan':'Sematkan')}
  lnSh('edit',!!(one&&canEdit(one)));
  var sbn=lnBar.querySelector('[data-a="star"]');if(sbn)sbn.classList.toggle('on',lnPicked().every(function(m){return stars[m.id]}));
  document.querySelectorAll('#msgs .b').forEach(function(d){d.classList.toggle('ln-del-selected',!!lnSelected[d.dataset.id])});
};
lnCloseSelection=function(){
  lnSelecting=false;lnSelected={};if(lnBar)lnBar.hidden=true;if(lnDlg)lnDlg.hidden=true;
  document.querySelectorAll('#msgs .b.ln-del-selected').forEach(function(d){d.classList.remove('ln-del-selected')});
};
lnStartSelect=function(id){lnMakeBar();lnSelecting=true;lnSelected={};lnSelected[id]=1;lnBar.hidden=false;lnPlaceBar();lnRefreshSelection()};
openMenu=function(d){
  var id=d&&d.dataset&&d.dataset.id,m=mm[id];if(!m||m.pending)return;
  if(id===lnSuppressClickId&&Date.now()-lnSuppressClickAt<400)return;
  lnSuppressClickId=id;lnSuppressClickAt=Date.now();
  if(lnSelecting)lnToggleSelect(id);else lnStartSelect(id);
};
openChat=function(){lnCloseSelection();return lnBaseOpen.apply(this,arguments)};
var lnBk=$('bk').onclick;$('bk').onclick=function(){lnCloseSelection();return lnBk.apply(this,arguments)};
var lnBack=window.lnChatBack;window.lnChatBack=function(){
  if(lnDlg&&!lnDlg.hidden){lnDlg.hidden=true;return true}
  if(lnSelecting&&$('sh').hidden){lnCloseSelection();return true}
  return lnBack?lnBack.apply(this,arguments):false;
};
/* saat memilih, geser untuk balas dimatikan */
$('msgs').addEventListener('touchmove',function(){if(lnSelecting)tel=null},{capture:true,passive:true});
'''
    h = h[:close] + js + "\n" + h[close:]
    chat.write_text(h, encoding="utf-8")
print("patch-chatselect: OK")
