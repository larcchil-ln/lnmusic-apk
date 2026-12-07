#!/usr/bin/env python3
"""Install local-only chat deletion inside the chat module's own scope for APK builds."""
import pathlib, sys
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
if not chat.exists():
    raise SystemExit("patch-chatdelete: www/chat.html tidak ditemukan")
h = chat.read_text(encoding="utf-8")
marker = "/* LN CHAT LOCAL DELETE INTEGRATION */"
# Remove the previous broken out-of-scope patch, if the packaged source contains it.
old = '<script id="ln-chat-local-delete">'
if old in h:
    a = h.index(old); b = h.find("</script>", a)
    if b < 0: raise SystemExit("patch-chatdelete: script lama tidak lengkap")
    h = h[:a] + h[b+9:]
add_anchor = "function addMsg(m){\n  mm[m.id]=m;"
if marker not in h:
    if add_anchor not in h: raise SystemExit("patch-chatdelete: addMsg anchor tidak ditemukan")
    h = h.replace(add_anchor, "function addMsg(m){\n  mm[m.id]=m;\n  if(lnIsHidden(m.id)){var hiddenNode=ids[m.id];if(hiddenNode&&hiddenNode.parentNode)hiddenNode.parentNode.removeChild(hiddenNode);delete ids[m.id];return;}", 1)
    menu_anchor = "function openMenu(d){\n  var m=mm[d.dataset.id];"
    if menu_anchor not in h: raise SystemExit("patch-chatdelete: openMenu anchor tidak ditemukan")
    h = h.replace(menu_anchor, "function openMenu(d){\n  if(lnSelecting){var sid=d&&d.dataset&&d.dataset.id;if(sid){lnToggleSelect(sid);lnSuppressClickId=sid;lnSuppressClickAt=Date.now()}return;}\n  var m=mm[d.dataset.id];", 1)
    # Cari akhir script UTAMA chat (yang berisi addMsg), bukan script tambahan patch lain
    # (ln-chat-native-js, ln-chatrt-js, dst. ditambahkan di bawahnya dan punya scope sendiri).
    am = h.find("function addMsg(m){")
    if am < 0: raise SystemExit("patch-chatdelete: addMsg tidak ditemukan")
    prior_close = h.find("</script>", am)
    module_close = h.rfind("})();", 0, prior_close)
    if prior_close < 0 or module_close < 0: raise SystemExit("patch-chatdelete: batas modul chat tidak ditemukan")
    if h[module_close+5:prior_close].strip(): raise SystemExit("patch-chatdelete: akhir modul chat tidak sesuai harapan")
    integration = "\n/* LN CHAT LOCAL DELETE INTEGRATION */\nvar lnSelected={},lnSelecting=false,lnDeleteBar=null,lnHiddenUid='',lnHiddenCache={},lnSuppressClickId='',lnSuppressClickAt=0;\nfunction lnHiddenKey(){return me&&me.id?'lnchat:hidden:v1:'+me.id:''}\nfunction lnHiddenMap(){var k=lnHiddenKey();if(!k)return {};if(k!==lnHiddenUid){lnHiddenUid=k;try{lnHiddenCache=JSON.parse(localStorage.getItem(k)||'{}')}catch(e){lnHiddenCache={}}}return lnHiddenCache||{}}\nfunction lnIsHidden(id){return !!(id&&lnHiddenMap()[id])}\nfunction lnSaveHidden(){var k=lnHiddenKey();if(!k)return;try{localStorage.setItem(k,JSON.stringify(lnHiddenCache||{}))}catch(e){toast('Penyimpanan lokal tidak tersedia')}}\nfunction lnRefreshSelection(){if(!lnDeleteBar)return;var n=Object.keys(lnSelected).length;lnDeleteBar.querySelector('[data-count]').textContent=n+' dipilih';lnDeleteBar.querySelector('[data-delete]').disabled=!n;document.querySelectorAll('#msgs .b').forEach(function(d){d.classList.toggle('ln-del-selected',!!lnSelected[d.dataset.id])})}\nfunction lnCloseSelection(){lnSelecting=false;lnSelected={};if(lnDeleteBar)lnDeleteBar.hidden=true;document.querySelectorAll('#msgs .b.ln-del-selected').forEach(function(d){d.classList.remove('ln-del-selected')})}\nfunction lnToggleSelect(id){if(!id)return;if(lnSelected[id])delete lnSelected[id];else lnSelected[id]=1;lnRefreshSelection()}\nfunction lnEnsureDeleteBar(){if(lnDeleteBar)return;lnDeleteBar=document.createElement('div');lnDeleteBar.id='ln-chat-delete-bar';lnDeleteBar.innerHTML='<span data-count>0 dipilih</span><button type=\"button\" data-all>Pilih semua</button><button type=\"button\" data-delete disabled>Hapus</button><button type=\"button\" data-cancel>Batal</button>';document.body.appendChild(lnDeleteBar);\nlnDeleteBar.querySelector('[data-all]').onclick=function(){var cid=cur&&String(cur.id);Object.keys(mm||{}).forEach(function(id){var m=mm[id];if(m&&String(m.conversation_id)===cid&&!m.deleted&&!m.pending&&!lnIsHidden(id))lnSelected[id]=1});lnRefreshSelection()};\nlnDeleteBar.querySelector('[data-delete]').onclick=function(){var list=Object.keys(lnSelected);if(!list.length)return;sheet([['Hapus untuk saya',function(){lnDeleteForMe(list);lnCloseSelection()},IUN,true]],null,'Hapus '+list.length+' pesan dari perangkat ini saja?')};\nlnDeleteBar.querySelector('[data-cancel]').onclick=lnCloseSelection}\nfunction lnStartSelect(id){lnSelecting=true;lnSelected={};if(id)lnSelected[id]=1;lnEnsureDeleteBar();lnDeleteBar.hidden=false;lnRefreshSelection()}\nfunction lnDeleteForMe(list){var map=lnHiddenMap();(list||[]).forEach(function(id){if(id)map[id]=1});lnHiddenCache=map;lnSaveHidden();(list||[]).forEach(function(id){var node=ids&&ids[id];if(node&&node.parentNode)node.parentNode.removeChild(node);if(ids)delete ids[id]});if(lnSelecting)lnRefreshSelection();toast((list||[]).length===1?'Pesan dihapus untuk kamu':(list||[]).length+' pesan dihapus untuk kamu')}\ndocument.addEventListener('click',function(e){if(!lnSelecting)return;var node=e.target&&e.target.closest&&e.target.closest('#msgs .b');if(!node)return;e.preventDefault();e.stopImmediatePropagation();var id=node.dataset.id;if(id===lnSuppressClickId&&Date.now()-lnSuppressClickAt<900){lnSuppressClickId='';return}lnToggleSelect(id)},true);\ndocument.addEventListener('contextmenu',function(e){if(lnSelecting&&e.target&&e.target.closest&&e.target.closest('#msgs .b')){e.preventDefault();e.stopImmediatePropagation()}},true);\nvar lnDeleteStyle=document.createElement('style');lnDeleteStyle.textContent='#msgs .b.ln-del-selected{outline:2px solid var(--accent,#36d17c);outline-offset:3px;filter:brightness(1.12)}#ln-chat-delete-bar{position:fixed;z-index:99999;left:50%;bottom:calc(22px + env(safe-area-inset-bottom));transform:translateX(-50%);display:flex;align-items:center;gap:8px;padding:10px 12px;border:1px solid rgba(255,255,255,.12);border-radius:16px;background:rgba(24,27,29,.97);box-shadow:0 8px 30px rgba(0,0,0,.35);color:#fff;font:600 13px system-ui;white-space:nowrap}#ln-chat-delete-bar[hidden]{display:none}#ln-chat-delete-bar button{border:0;border-radius:10px;padding:9px 12px;background:rgba(255,255,255,.1);color:inherit;font:inherit}#ln-chat-delete-bar button[data-delete]{background:#c93d45;color:#fff}#ln-chat-delete-bar button:disabled{opacity:.4}@media(max-width:600px){#ln-chat-delete-bar{bottom:calc(88px + env(safe-area-inset-bottom));max-width:calc(100vw - 20px);gap:5px;padding:8px}#ln-chat-delete-bar button{padding:8px 9px}}';document.head.appendChild(lnDeleteStyle);\n"
    h = h[:module_close] + integration + "\n" + h[module_close:]
needle = "  if(m.sender_id===me.id)it.push(['Tarik pesan',function(){confirmRetract(m)},IUN,true]);"
replacement = "  it.push(['Hapus untuk saya',function(){lnDeleteForMe([m.id])},IUN,true]);\n  it.push(['Pilih pesan',function(){lnStartSelect(m.id)},IBK]);\n" + needle
if replacement not in h:
    if h.count(needle) != 1: raise SystemExit("patch-chatdelete: menu chat tidak cocok")
    h = h.replace(needle, replacement, 1)
if marker not in h or 'id="ln-chat-local-delete"' in h:
    raise SystemExit("patch-chatdelete: verifikasi integrasi gagal")
chat.write_text(h, encoding="utf-8")
print("patch-chatdelete: local delete integration installed")
