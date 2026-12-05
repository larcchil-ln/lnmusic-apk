#!/usr/bin/env python3
"""LNMusic — percepat buka pertama APK.

Dijalankan di GitHub Actions SETELAH web disalin ke project/www (dan setelah patch-push.py).
Mengganti sumber dari internet (CDN) menjadi file lokal di dalam APK:

  1. Tailwind CDN (kompilasi CSS di HP tiap dibuka)  ->  www/tailwind.css hasil build (statis, minify)
  2. Lucide + PeerJS dari unpkg/jsdelivr             ->  www/vendor/*.js
  3. Google Fonts (7 keluarga)                        ->  www/fonts/*.woff2 + www/fonts.css
  4. supabase-js (chat.html)                          ->  www/vendor/supabase.js  (chat bisa dibuka saat offline)

Pemakaian:  python3 optimize-web.py project/www

Kalau satu langkah gagal, langkah itu DILEWATI dan CDN lama tetap dipakai (APK tetap jalan,
hanya tidak secepat itu). Peringatan muncul di log sebagai ::warning::.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

WWW = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project/www").resolve()
INDEX = WWW / "index.html"

TAILWIND = "3.4.17"
LUCIDE = "0.469.0"
PEERJS = "1.5.4"
SUPABASE = "2.45.4"   # harus sama dengan versi di chat.html

# (nama paket fontsource, family di CSS, bobot yang dipakai)
FONTS = [
    ("plus-jakarta-sans", "Plus Jakarta Sans", [400, 500, 600, 700, 800]),
    ("pacifico", "Pacifico", [400]),
    ("bangers", "Bangers", [400]),
    ("permanent-marker", "Permanent Marker", [400]),
    ("lobster", "Lobster", [400]),
    ("press-start-2p", "Press Start 2P", [400]),
    ("chewy", "Chewy", [400]),
]


def warn(msg):
    print("::warning::optimize-web: " + msg)


def run(cmd, cwd, tries=1):
    """Jalankan perintah; ulangi sampai `tries` kali (jeda 5/10 dtk) bila gagal, mis. npm putus sesaat."""
    import time
    for i in range(1, tries + 1):
        print("$ " + " ".join(cmd) + ("   (percobaan %d/%d)" % (i, tries) if tries > 1 else ""))
        try:
            subprocess.run(cmd, cwd=str(cwd), check=True)
            return
        except subprocess.CalledProcessError:
            if i == tries:
                raise
            time.sleep(5 * i)


def sub_once(html, pattern, repl, label):
    new, n = re.subn(pattern, repl, html, count=1, flags=re.S)
    if n == 0:
        print("  - %s: tidak ditemukan (dilewati)" % label)
    else:
        print("  + %s: diganti" % label)
    return new


def build_assets(tmp):
    """Unduh paket npm lalu hasilkan file lokal. Mengembalikan set langkah yang berhasil."""
    ok = set()
    pkgs = ["tailwindcss@" + TAILWIND, "lucide@" + LUCIDE, "peerjs@" + PEERJS, "@supabase/supabase-js@" + SUPABASE] + \
           ["@fontsource/" + f[0] for f in FONTS]
    run(["npm", "init", "-y"], tmp)
    run(["npm", "install", "--no-audit", "--no-fund", "--silent"] + pkgs, tmp, tries=3)
    nm = tmp / "node_modules"

    # --- Tailwind: scan semua .html/.js di www, termasuk class yang ditulis di string JS ---
    try:
        (tmp / "tailwind.config.js").write_text(
            "module.exports = { content: [%r, %r], theme: { extend: {} }, plugins: [] };\n"
            % (str(WWW / "**" / "*.html"), str(WWW / "**" / "*.js")),
            encoding="utf-8",
        )
        (tmp / "in.css").write_text("@tailwind base;\n@tailwind components;\n@tailwind utilities;\n", encoding="utf-8")
        run(["npx", "--no-install", "tailwindcss", "-c", "tailwind.config.js", "-i", "in.css",
             "-o", str(WWW / "tailwind.css"), "--minify"], tmp)
        size = (WWW / "tailwind.css").stat().st_size
        if size < 5000:
            raise RuntimeError("tailwind.css terlalu kecil (%d byte)" % size)
        print("tailwind.css: %d KB" % (size // 1024))
        ok.add("tailwind")
    except Exception as e:  # noqa: BLE001
        warn("Tailwind gagal dibuild, CDN tetap dipakai: %s" % e)

    # --- supabase-js untuk chat.html (supaya chat tetap terbuka tanpa internet) ---
    try:
        (WWW / "vendor").mkdir(exist_ok=True)
        shutil.copy(nm / "@supabase" / "supabase-js" / "dist" / "umd" / "supabase.js", WWW / "vendor" / "supabase.js")
        ok.add("supabase")
    except Exception as e:  # noqa: BLE001
        warn("supabase-js lokal gagal, CDN tetap dipakai: %s" % e)

    # --- Lucide + PeerJS ---
    try:
        (WWW / "vendor").mkdir(exist_ok=True)
        shutil.copy(nm / "lucide" / "dist" / "umd" / "lucide.min.js", WWW / "vendor" / "lucide.min.js")
        ok.add("lucide")
    except Exception as e:  # noqa: BLE001
        warn("Lucide lokal gagal: %s" % e)
    try:
        (WWW / "vendor").mkdir(exist_ok=True)
        shutil.copy(nm / "peerjs" / "dist" / "peerjs.min.js", WWW / "vendor" / "peerjs.min.js")
        ok.add("peerjs")
    except Exception as e:  # noqa: BLE001
        warn("PeerJS lokal gagal: %s" % e)

    # --- Font lokal (hanya subset latin; cukup untuk bahasa Indonesia) ---
    try:
        (WWW / "fonts").mkdir(exist_ok=True)
        css = []
        for pkg, family, weights in FONTS:
            for w in weights:
                src = nm / "@fontsource" / pkg / "files" / ("%s-latin-%d-normal.woff2" % (pkg, w))
                if not src.exists():
                    warn("font %s %d tidak ada, dilewati" % (family, w))
                    continue
                shutil.copy(src, WWW / "fonts" / src.name)
                css.append("@font-face{font-family:'%s';font-style:normal;font-weight:%d;font-display:swap;"
                           "src:url(./fonts/%s) format('woff2')}" % (family, w, src.name))
        if not css:
            raise RuntimeError("tidak ada file font")
        (WWW / "fonts.css").write_text("\n".join(css) + "\n", encoding="utf-8")
        ok.add("fonts")
    except Exception as e:  # noqa: BLE001
        warn("Font lokal gagal, Google Fonts tetap dipakai: %s" % e)
    return ok


def patch_html(ok):
    html = INDEX.read_text(encoding="utf-8")
    orig = html
    print("Patch index.html:")

    if "tailwind" in ok:
        html = re.sub(r'[ \t]*<link[^>]*href="https://cdn\.tailwindcss\.com/?"[^>]*>\s*?\n', "", html)
        html = sub_once(html, r'[ \t]*<script src="https://cdn\.tailwindcss\.com[^"]*"></script>\s*?\n', "", "hapus Tailwind CDN")
        # Taruh di akhir <head> supaya urutan cascade sama seperti CDN (CDN menyisipkan <style> paling akhir).
        html = sub_once(html, r"</head>", '  <link rel="stylesheet" href="./tailwind.css" />\n</head>', "pasang tailwind.css")
    if "lucide" in ok:
        html = re.sub(r'[ \t]*<link[^>]*href="https://unpkg\.com/?"[^>]*>\s*?\n', "", html)
        html = sub_once(html, r'<script src="https://unpkg\.com/lucide@[^"]*"></script>',
                        '<script src="./vendor/lucide.min.js"></script>', "Lucide lokal")
    if "peerjs" in ok:
        html = sub_once(html, r'<script src="https://cdn\.jsdelivr\.net/npm/peerjs@[^"]*"></script>',
                        '<script src="./vendor/peerjs.min.js"></script>', "PeerJS lokal")
        html = sub_once(html, r"[ \t]*<script>window\.Peer \|\| document\.write\(.*?</script>\s*?\n", "", "hapus fallback PeerJS")
    if "fonts" in ok:
        html = sub_once(html, r'<link[^>]*href="https://fonts\.googleapis\.com/css2[^"]*"[^>]*>',
                        '<link rel="stylesheet" href="./fonts.css" />', "font lokal")
        html = re.sub(r'[ \t]*<link[^>]*rel="preconnect"[^>]*fonts\.g[^>]*>\s*?\n', "", html)
        html = re.sub(r'[ \t]*<noscript>\s*<link[^>]*fonts\.googleapis\.com[^>]*>\s*</noscript>\s*?\n', "", html)

    if html != orig:
        INDEX.write_text(html, encoding="utf-8")
    left = re.findall(r'(?:src|href)="(https?://(?:cdn\.tailwindcss\.com|unpkg\.com|cdn\.jsdelivr\.net/npm/peerjs|fonts\.googleapis\.com)[^"]*)"', html)
    print("Sisa referensi CDN di index.html: %s" % (left or "tidak ada"))
    return left


def patch_chat(ok):
    chat = WWW / "chat.html"
    if not chat.exists():
        return []
    html = chat.read_text(encoding="utf-8")
    if "fonts" in ok:
        # Stylesheet Google Fonts di <head> memblokir render chat sampai selesai/gagal -> layar kosong saat internet lambat
        html = sub_once(html, r'<link[^>]*href="https://fonts\.googleapis\.com/css2[^"]*"[^>]*>',
                        '<link rel="stylesheet" href="./fonts.css">', "font lokal (chat.html)")
        html = re.sub(r'<link[^>]*rel="preconnect"[^>]*fonts\.g[^>]*>', "", html)
    if "supabase" in ok:
        html = sub_once(html, r'<script src="https://cdn\.jsdelivr\.net/npm/@supabase/supabase-js@[^"]*"></script>',
                        '<script src="./vendor/supabase.js"></script>', "supabase-js lokal (chat.html)")
    chat.write_text(html, encoding="utf-8")
    return re.findall(r'src="(https://cdn\.jsdelivr\.net/npm/@supabase[^"]*)"', html)


def main():
    strict = "--strict" in sys.argv
    if not INDEX.exists():
        print("index.html tidak ada di %s" % WWW)
        sys.exit(1)
    if "--html-only" in sys.argv:  # untuk tes lokal tanpa npm
        patch_html({"tailwind", "lucide", "peerjs", "fonts"})
        patch_chat({"supabase", "fonts"})
        return
    with tempfile.TemporaryDirectory() as t:
        try:
            ok = build_assets(pathlib.Path(t))
        except Exception as e:  # noqa: BLE001
            warn("npm gagal total, semua tetap pakai CDN: %s" % e)
            ok = set()
    left = (patch_html(ok) or []) + (patch_chat(ok) or [])
    if left:
        msg = "masih ada %d referensi CDN (APK akan tampil rusak saat internet buruk): %s" % (len(left), left)
        if strict:
            print("::error::optimize-web: " + msg)
            print("::error::optimize-web: build dihentikan (--strict). Jalankan ulang workflow; kalau terus gagal, "
                  "lihat log langkah npm di atas.")
            sys.exit(1)
        warn(msg)
    else:
        print("optimize-web: OK, semua dependensi sudah lokal (tanpa CDN).")


if __name__ == "__main__":
    main()
