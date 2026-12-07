#!/usr/bin/env python3
"""Tambah hapus lokal dan hapus massal di chat APK, tanpa menyentuh fitur lain.
Jalankan setelah source web disalin ke project/www dan sebelum minify:
    python3 ../patch-chatdelete.py .
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    raise SystemExit("patch-chatdelete: www/chat.html tidak ditemukan")

h = chat.read_text(encoding="utf-8")
needle = "  if(m.sender_id===me.id)it.push(['Tarik pesan',function(){confirmRetract(m)},IUN,true]);"
replacement = (
    "  it.push(['Hapus untuk saya',function(){lnDeleteForMe([m.id])},IUN,true]);\n"
    "  it.push(['Pilih pesan',function(){lnStartSelect(m.id)},IBK]);\n" + needle
)
if 'id="ln-chat-local-delete"' not in h:
    if h.count(needle) != 1:
        raise SystemExit("patch-chatdelete: menu chat tidak cocok; APK build dihentikan agar tidak menghasilkan fitur setengah jadi")
    h = h.replace(needle, replacement, 1)

JS = r'''<script id="ln-chat-local-delete">(function(){
'use strict';
if(window.__lnChatLocalDelete)return;window.__lnChatLocalDelete=true;
var selected={},selecting=false,bar=null,uidCache='',hiddenCache=null,suppressClickId='',suppressClickAt=0;
function userKey(){try{return me&&me.id?'lnchat:hidden:v1:'+me.id:''}catch(e){return ''}}
function hidden(){var k=userKey();if(!k)return {};if(k!==uidCache){uidCache=k;try{hiddenCache=JSON.parse(localStorage.getItem(k)||'{}')}catch(e){hiddenCache={}}}return hiddenCache||{}}
function saveHidden(){var k=userKey();if(!k)return;try{localStorage.setItem(k,JSON.stringify(hiddenCache||{}))}catch(e){toast('Penyimpanan lokal tidak tersedia')}}
function removeBubble(id){var d=ids&&ids[id];if(d&&d.parentNode)d.parentNode.removeChild(d);if(ids)delete ids[id]}
function refreshSelection(){if(!bar)return;var n=Object.keys(selected).length;bar.querySelector('[data-count]').textContent=n+' dipilih';bar.querySelector('[data-delete]').disabled=!n;document.querySelectorAll('#msgs .b').forEach(function(d){d.classList.toggle('ln-del-selected',!!selected[d.dataset.id])})}
function closeSelect(){selecting=false;selected={};if(bar)bar.hidden=true;document.querySelectorAll('#msgs .b.ln-del-selected').forEach(function(d){d.classList.remove('ln-del-selected')})}
function startSelect(id){selecting=true;selected={};if(id)selected[id]=1;ensureBar();bar.hidden=false;refreshSelection()}
function toggle(id){if(!id)return;if(selected[id])delete selected[id];else selected[id]=1;refreshSelection()}
function ensureBar(){if(bar)return;bar=document.createElement('div');bar.id='ln-chat-delete-bar';bar.innerHTML='<span data-count>0 dipilih</span><button type="button" data-all>Pilih semua</button><button type="button" data-delete disabled>Hapus</button><button type="button" data-cancel aria-label="Batal">Batal</button>';document.body.appendChild(bar);
bar.querySelector('[data-all]').onclick=function(){var c=cur&&cur.id;Object.keys(mm||{}).forEach(function(id){var m=mm[id];if(m&&m.conversation_id===c&&!m.deleted&&!m.pending&&!hidden()[id])selected[id]=1});refreshSelection()};
bar.querySelector('[data-delete]').onclick=function(){var a=Object.keys(selected);if(!a.length)return;if(typeof sheet==='function')sheet([['Hapus untuk saya',function(){lnDeleteForMe(a);closeSelect()},IUN,true]],null,'Hapus '+a.length+' pesan untuk kamu?');else if(window.confirm('Hapus '+a.length+' pesan dari perangkat ini?')){lnDeleteForMe(a);closeSelect()}};
bar.querySelector('[data-cancel]').onclick=closeSelect}
window.lnStartSelect=startSelect;
window.lnDeleteForMe=function(list){var h=hidden();(list||[]).forEach(function(id){if(id)h[id]=1});hiddenCache=h;saveHidden();(list||[]).forEach(removeBubble);if(selecting)refreshSelection();toast((list||[]).length===1?'Pesan dihapus untuk kamu':(list||[]).length+' pesan dihapus untuk kamu')};
var originalAdd=window.addMsg;
if(typeof originalAdd==='function')window.addMsg=function(m){if(m&&m.id&&hidden()[m.id]){try{mm[m.id]=m}catch(e){}removeBubble(m.id);return}return originalAdd.apply(this,arguments)};
var originalMenu=window.openMenu;
if(typeof originalMenu==='function')window.openMenu=function(d){if(selecting){var id=d&&d.dataset&&d.dataset.id;if(id){toggle(id);suppressClickId=id;suppressClickAt=Date.now()}return}return originalMenu.apply(this,arguments)};
document.addEventListener('click',function(e){if(!selecting)return;var d=e.target&&e.target.closest&&e.target.closest('#msgs .b');if(!d)return;e.preventDefault();e.stopImmediatePropagation();var id=d.dataset.id;if(id===suppressClickId&&Date.now()-suppressClickAt<900){suppressClickId='';return}toggle(id)},true);
document.addEventListener('contextmenu',function(e){if(selecting&&e.target.closest&&e.target.closest('#msgs .b')){e.preventDefault();e.stopImmediatePropagation()}},true);
var style=document.createElement('style');style.textContent='#msgs .b.ln-del-selected{outline:2px solid var(--accent,#36d17c);outline-offset:3px;filter:brightness(1.12)}#ln-chat-delete-bar{position:fixed;z-index:99999;left:50%;bottom:calc(22px + env(safe-area-inset-bottom));transform:translateX(-50%);display:flex;align-items:center;gap:8px;padding:10px 12px;border:1px solid rgba(255,255,255,.12);border-radius:16px;background:rgba(24,27,29,.97);box-shadow:0 8px 30px rgba(0,0,0,.35);color:#fff;font:600 13px system-ui;white-space:nowrap}#ln-chat-delete-bar[hidden]{display:none}#ln-chat-delete-bar button{border:0;border-radius:10px;padding:9px 12px;background:rgba(255,255,255,.1);color:inherit;font:inherit}#ln-chat-delete-bar button[data-delete]{background:#c93d45;color:#fff}#ln-chat-delete-bar button:disabled{opacity:.4}@media(max-width:600px){#ln-chat-delete-bar{bottom:calc(88px + env(safe-area-inset-bottom));max-width:calc(100vw - 20px);gap:5px;padding:8px}#ln-chat-delete-bar button{padding:8px 9px}}';
document.head.appendChild(style);
})();</script>
'''
if 'id="ln-chat-local-delete"' not in h:
    end = h.rfind("</body>")
    if end < 0:
        raise SystemExit("patch-chatdelete: </body> tidak ditemukan")
    h = h[:end] + JS + h[end:]
chat.write_text(h, encoding="utf-8")
print("patch-chatdelete: hapus untuk saya + pilih banyak pesan dipasang")
