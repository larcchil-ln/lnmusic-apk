#!/usr/bin/env python3
"""LNMusic — perkecil (minify) JS dan CSS di www APK, termasuk <script>/<style> inline di index.html & chat.html.

Pakai esbuild dengan mode AMAN: hanya buang spasi/komentar dan sederhanakan sintaks. Nama variabel TIDAK
diubah, jadi onclick="..." dan fungsi global antar-skrip tetap jalan. Target chrome80 (WebView Android modern).

Pengaman: tiap file/blok dicek (esbuild sukses, hasil tidak kosong, lebih kecil, dan lolos `node --check`
untuk JS). Kalau salah satu gagal, file/blok ASLI dipakai dan muncul ::warning:: — build tidak ikut gagal.

Pakai:  python3 ../minify-www.py <folder project> [path-esbuild]
Jalankan PALING AKHIR (setelah semua patch lain), sebelum `npx cap sync android`."""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "project")
www = root / "www"
ESB = (sys.argv[2] if len(sys.argv) > 2 else None) or os.environ.get("ESBUILD") or shutil.which("esbuild")
NODE = shutil.which("node")

if not www.exists():
    print("::warning::minify: folder www tidak ada, dilewati")
    raise SystemExit(0)
if not ESB or not pathlib.Path(ESB).exists() and not shutil.which(str(ESB)):
    print("::warning::minify: esbuild tidak ditemukan, minify dilewati (APK tetap jalan, hanya tidak diperkecil)")
    raise SystemExit(0)

SKIP_DIRS = {"vendor", "node_modules", ".git"}
stats = {"js": [0, 0, 0], "css": [0, 0, 0], "inline-js": [0, 0, 0], "inline-css": [0, 0, 0]}  # file, sebelum, sesudah
fails = []


def esbuild(src, loader):
    r = subprocess.run(
        [str(ESB), "--loader=" + loader, "--minify-whitespace", "--minify-syntax",
         "--legal-comments=none", "--charset=utf8", "--target=chrome80"],
        input=src.encode("utf-8"), capture_output=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip()[:300] or "esbuild gagal")
    return r.stdout.decode("utf-8")


def node_ok(js):
    if not NODE:
        return True
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
        p = f.name
    try:
        return subprocess.run([NODE, "--check", p], capture_output=True, timeout=60).returncode == 0
    finally:
        os.unlink(p)


def shrink(src, kind, label):
    """Kembalikan teks yang sudah diperkecil, atau None kalau gagal / tidak menguntungkan."""
    try:
        out = esbuild(src, "css" if kind == "css" else "js")
    except Exception as e:  # noqa: BLE001
        fails.append(label)
        print("::warning::minify: %s dilewati (%s)" % (label, e))
        return None
    out = out.strip()
    if not out or len(out) >= len(src):
        return None
    if kind == "js" and not node_ok(out):
        fails.append(label)
        print("::warning::minify: %s dilewati (hasil gagal node --check)" % label)
        return None
    return out


# ---- 1) file .js / .css terpisah ----
for dp, dn, fn in os.walk(www):
    dn[:] = [d for d in dn if d not in SKIP_DIRS]
    for name in fn:
        p = pathlib.Path(dp) / name
        low = name.lower()
        if low.endswith((".min.js", ".min.css")) or name == "sw.js":
            continue
        if low.endswith(".js"):
            kind = "js"
        elif low.endswith(".css"):
            kind = "css"
        else:
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        out = shrink(src, kind, str(p.relative_to(www)))
        if out is not None:
            p.write_text(out + "\n", encoding="utf-8")
            s = stats[kind]
            s[0] += 1; s[1] += len(src.encode("utf-8")); s[2] += len(out.encode("utf-8"))

# ---- 2) blok inline di HTML ----
SCRIPT = re.compile(r"<script(?P<a>[^>]*)>(?P<b>.*?)</script>", re.S | re.I)
STYLE = re.compile(r"<style(?P<a>[^>]*)>(?P<b>.*?)</style>", re.S | re.I)


def js_sub(m):
    a, b = m.group("a"), m.group("b")
    if re.search(r"\bsrc\s*=", a, re.I) or len(b) < 200:
        return m.group(0)
    t = re.search(r"\btype\s*=\s*[\"']?([^\"' >]+)", a, re.I)
    if t and t.group(1).lower() not in ("text/javascript", "application/javascript"):
        return m.group(0)                      # module / json / importmap dibiarkan
    out = shrink(b, "js", "inline <script> di %s" % cur)
    if out is None:
        return m.group(0)
    s = stats["inline-js"]; s[0] += 1; s[1] += len(b.encode("utf-8")); s[2] += len(out.encode("utf-8"))
    return "<script%s>%s</script>" % (a, out)


def css_sub(m):
    a, b = m.group("a"), m.group("b")
    if len(b) < 200:
        return m.group(0)
    out = shrink(b, "css", "inline <style> di %s" % cur)
    if out is None:
        return m.group(0)
    s = stats["inline-css"]; s[0] += 1; s[1] += len(b.encode("utf-8")); s[2] += len(out.encode("utf-8"))
    return "<style%s>%s</style>" % (a, out)


for hp in sorted(www.glob("*.html")):
    cur = hp.name
    h = hp.read_text(encoding="utf-8")
    h2 = STYLE.sub(css_sub, SCRIPT.sub(js_sub, h))
    if h2 != h:
        hp.write_text(h2, encoding="utf-8")

tot0 = sum(v[1] for v in stats.values())
tot1 = sum(v[2] for v in stats.values())
for k, (n, a, b) in stats.items():
    if n:
        print("minify %-10s %3d berkas/blok  %7.0f KB -> %7.0f KB" % (k, n, a / 1024, b / 1024))
if tot0:
    print("minify TOTAL: %.0f KB -> %.0f KB (hemat %d%%)%s" % (
        tot0 / 1024, tot1 / 1024, 100 - tot1 * 100 // tot0,
        ", %d dilewati" % len(fails) if fails else ""))
else:
    print("minify: tidak ada yang diperkecil")
