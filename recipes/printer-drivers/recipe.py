"""brlaser, splix and epson-inkjet-printer-escpr: drivers for printers of Brother,
Samsung (Xerox, Dell, Lexmark, Toshiba) and Epson that CachyOS has no packages of.

Compiled by build.sh in an Arch Linux container on GitHub Actions
(.github/workflows/printers.yml) from the sources Debian keeps; the result is an
asset of the release `printer-drivers-VER-rREL`, pinned here by its SHA-256.
"""
import hashlib, io, os, tarfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SHA256 = "fed05f39771ace6038d1a2964ab7b197a7152836105b52e377d3f2e6dca9f87d"
V = dict(l.strip().split("=", 1) for l in open(os.path.join(HERE, "version")) if "=" in l)
PACKAGES = [
    ("brlaser", V["BRLASER"], "cups, cups-filters, libcups, glibc, libgcc, libstdc++", "GPL-2.0-or-later", "https://github.com/Owl-Maintain/brlaser", "Driver for laser printers of Brother (DCP, HL, MFC) and some of Lenovo, Fuji Xerox and Dell"),
    ("splix", V["SPLIX"], "cups, cups-filters, ghostscript, jbigkit, libcups, glibc, libgcc, libstdc++", "GPL-2.0-only", "https://gitlab.com/ScumCoder/splix", "Driver for laser printers that speak SPL (Samsung, Xerox, Dell, Lexmark, Toshiba)"),
    ("epson-inkjet-printer-escpr", V["ESCPR"], "cups, cups-filters, libcups, glibc", "GPL-2.0-or-later AND LGPL-2.1-or-later", "https://download.ebz.epson.net/dsc/search/01/search/?OSC=LX", "Driver of Epson for its inkjet printers (ESC/P-R)"),
]

def fetch(ctx):
    name = f"printer-drivers-{V['VER']}-r{V['REL']}-x86_64.tar.gz"
    p = os.path.join(ctx.cache, "src", "printer-drivers", name)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        url = f"https://github.com/tnuproject/universev2/releases/download/{name.removesuffix('-x86_64.tar.gz')}/{name}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; build-script)"}), timeout=120) as r, open(p + ".part", "wb") as f: f.write(r.read())
        os.replace(p + ".part", p)
    data = open(p, "rb").read()
    got = hashlib.sha256(data).hexdigest()
    if got != SHA256:
        os.remove(p)
        raise SystemExit(f"{name}: SHA-256 is {got}, not the one in recipe.py")
    return data

def build(ctx):
    files = {n: [] for n, *_ in PACKAGES}
    with tarfile.open(fileobj=io.BytesIO(fetch(ctx))) as t:
        for m in t:
            n, _, path = m.name.removeprefix("./").partition("/")
            if not path: continue
            f = {"path": path, "mode": m.mode & 0o7777}
            if m.isdir(): f["type"] = "dir"
            elif m.issym(): f |= {"type": "symlink", "link": m.linkname}
            else: f["data"] = t.extractfile(m).read()
            files[n].append(f)
    return [{"meta": {"Package": n, "Version": v + "-r1", "Type": "legacy", "Architecture": "x86_64", "Section": "print", "Depends": d, "License": l, "Homepage": h, "Description": s}, "files": files[n]}
            for n, v, d, l, h, s in PACKAGES]
