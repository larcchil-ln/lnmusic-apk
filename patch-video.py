#!/usr/bin/env python3
"""LNMusic: thumbnail video di bubble chat (APK).

WebView Android tidak menggambar frame pertama video yang belum diputar, jadi video biasa
(bukan catatan video) tampil sebagai ikon play bawaan WebView yang raksasa dan blur.
Patch ini memberi video biasa thumbnail frame pertama (memakai vnThumb/vnPrime yang sudah dipakai
catatan video), dengan latar gelap polos sebagai cadangan supaya ikon bawaan tidak pernah muncul.

Dijalankan setelah rsync web ke project/www. Mengubah www/chat.html.
Pemakaian: python3 patch-video.py project"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
path = root / "www" / "chat.html"
src = path.read_text(encoding="utf-8")

if "lnVidThumb" in src:
    print("patch-video: sudah terpasang, dilewati.")
    raise SystemExit(0)

OLD = """function vidEl(m){
  var v=document.createElement('video');v.className='pic vdv';v.controls=true;v.preload='metadata';v.setAttribute('playsinline','');
  v.onerror=function(){if(v.getAttribute('src'))toast('Video tidak bisa diputar')};
  fileUrl(m).then(function(u){if(u)v.src=u+'#t=0.1'});
  return v;
}"""

NEW = """/* lnVidThumb: poster gelap + frame pertama sebagai thumbnail (WebView Android tidak menggambar frame video yang belum diputar) */
var VDARK="data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='9'%3E%3Crect width='16' height='9' fill='%23111'/%3E%3C/svg%3E";
function vidEl(m){
  var v=document.createElement('video');v.className='pic vdv';v.controls=true;v.preload='auto';v.setAttribute('playsinline','');
  v.poster=VDARK;
  var retried=false,seeking=false;
  function frame(){
    if(v._done||v._pr)return;
    if(vnThumb(v)){v._done=1;return}
    vnPrime(v);
  }
  v.onloadeddata=function(){
    if(v._done||v._pr)return;
    try{if(v.currentTime<0.05){seeking=true;v.currentTime=0.1;return}}catch(e){}
    frame();
  };
  v.onseeked=function(){if(seeking){seeking=false;frame()}};
  v.onerror=function(){
    if(!retried&&v.crossOrigin){retried=true;var s=v.getAttribute('src');v.removeAttribute('crossorigin');v.crossOrigin=null;v.src=s;return}
    if(v.getAttribute('src'))toast('Video tidak bisa diputar');
  };
  fileUrl(m).then(function(u){if(u){v.crossOrigin='anonymous';v.src=u}});
  return v;
}"""

if OLD not in src:
    # jangan gagalkan build hanya karena urusan tampilan
    print("::warning::patch-video: fungsi vidEl di chat.html berubah, patch dilewati.")
    raise SystemExit(0)

path.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")
print("patch-video: thumbnail video chat terpasang.")
