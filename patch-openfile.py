#!/usr/bin/env python3
"""LNMusic APK: file/dokumen di chat (mis. .apk, .zip, .pdf) bisa diunduh & dibuka di APK.

Masalah: WebView Android tidak bisa mengunduh lewat <a download>, jadi mengetuk file yang tidak punya
pratinjau (APK, ZIP, dll.) tidak melakukan apa-apa.
Perbaikan (hanya di APK): getFile() memanggil plugin native LnShare.openFile -> file diunduh, disalin ke
folder Unduhan/LNMusic, lalu (kalau diketuk dari kartu file) dibuka: APK membuka installer Android.
Tombol panah unduh di kartu dokumen hanya menyimpan ke Unduhan.
Juga menambah izin REQUEST_INSTALL_PACKAGES di AndroidManifest agar APK bisa diinstal dari chat.

Jalankan di folder project SETELAH patch-share.py (butuh LnSharePlugin.openFile) dan sebelum minify:
    python3 ../patch-openfile.py .
Aman dijalankan berulang."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
chat = root / "www" / "chat.html"
manifest = root / "android/app/src/main/AndroidManifest.xml"

# ---- manifest: izin pasang APK ----
if manifest.exists():
    t = manifest.read_text(encoding="utf-8")
    if "REQUEST_INSTALL_PACKAGES" not in t:
        t = t.replace("<application", '<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />\n    <application', 1)
        manifest.write_text(t, encoding="utf-8")
        print("patch-openfile: izin REQUEST_INSTALL_PACKAGES ditambahkan")
else:
    print("::warning::patch-openfile: AndroidManifest.xml tidak ada, izin install APK dilewati")

# ---- chat.html ----
if not chat.exists():
    print("::warning::patch-openfile: www/chat.html tidak ada, dilewati")
    raise SystemExit(0)
c = chat.read_text(encoding="utf-8")
if "P.openFile" in c:
    print("patch-openfile: chat.html sudah dipatch, dilewati")
    raise SystemExit(0)

SWAPS = [
    ("async function getFile(m){\n  var r=await sb.storage.from('chat').createSignedUrl(m.file_path,60,{download:m.file_name||true});\n  if(r.error||!r.data)return toast('File tidak tersedia');\n",
     "async function getFile(m,open){\n  var r=await sb.storage.from('chat').createSignedUrl(m.file_path,60,{download:m.file_name||true});\n  if(r.error||!r.data)return toast('File tidak tersedia');\n"
     "  if(native){\n"
     "    var P=lnPlug('LnShare');\n"
     "    if(P&&P.openFile){\n"
     "      toast('Mengunduh...');\n"
     "      P.openFile({url:r.data.signedUrl,name:m.file_name||'file',mime:m.mime||'',open:!!open}).then(function(){toast(open?'Tersimpan di Unduhan':'Tersimpan di folder Unduhan/LNMusic')}).catch(function(e){\n"
     "        var s=String((e&&e.message)||e);toast(/not implemented|unimplemented/i.test(s)?'Unduh file butuh APK versi terbaru':s.slice(0,90))});\n"
     "      return;\n"
     "    }\n"
     "    return toast('Unduh file butuh APK versi terbaru');\n"
     "  }\n"),
    # ketuk kartu file yang tak punya pratinjau: simpan + buka
    ("  if(isImgFile(m))return fileUrl(m).then(function(u){if(u)zoom(u,false,m.file_name,m.mime);else getFile(m)});\n  getFile(m);\n}",
     "  if(isImgFile(m))return fileUrl(m).then(function(u){if(u)zoom(u,false,m.file_name,m.mime);else getFile(m)});\n  getFile(m,true);\n}"),
]
miss = [o[:60] for o, _ in SWAPS if c.count(o) != 1]
if miss:
    print("::warning::patch-openfile: kode getFile/openFileMsg di chat.html berubah, dilewati: " + "; ".join(miss))
    raise SystemExit(0)
for o, n in SWAPS:
    c = c.replace(o, n, 1)
chat.write_text(c, encoding="utf-8")
print("patch-openfile: getFile memakai plugin native di APK")
