"""calamares: the graphical installer of FreeTNU's live desktop.

CachyOS has a Calamares of its own; this one is compiled from the upstream release,
together with FreeTNU's modules (modules/), by build.sh in an Arch
Linux container on GitHub Actions (.github/workflows/calamares.yml). The result is
an asset of this repository's release `calamares-VER-rREL`, pinned here by its
SHA-256. This recipe adds the configuration, the branding and the launcher.

To publish a new build: raise REL in `version`, push, and put the SHA-256 that
the workflow prints below.

    python3 recipe.py install TARBALL ROOT     what CI tests: the same files as
                                               in the package, written to ROOT
"""
import hashlib, io, os, struct, sys, tarfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SHA256 = "5e66646d132685ba969f8fee8e478552bbf9279023945b0183b63fdd1c1df814"
RELEASES = "https://github.com/tnuproject/universev2/releases/download"

# where the libraries it is linked with are
LIBS = {
    "libc": "glibc", "libm": "glibc", "ld-linux-x86-64": "glibc", "libstdc++": "libstdc++", "libgcc_s": "libgcc", "libyaml-cpp": "yaml-cpp", "libKF6CoreAddons": "kcoreaddons",
    "libxkbcommon": "libxkbcommon", "libicuuc": "icu", "libicui18n": "icu", "libQt6Svg": "qt6-svg", "libQt6SvgWidgets": "qt6-svg", "libcrypt": "libxcrypt",
    **{f"libQt6{x}": "qt6-base" for x in ("Core", "Gui", "Widgets", "Network", "DBus", "Xml", "Concurrent")}, **{f"libQt6{x}": "qt6-declarative" for x in ("Qml", "Quick", "QuickWidgets", "QmlModels")},
}

# used, but not linked: found by reading the package's files or started by it
RUNTIME = [
    "qt6-wayland",         # Qt's Wayland platform plugin
    "qt6-svg",             # reads the pictures of the branding
    "qt6-declarative",     # the QtQuick modules of the slideshow
    "xkeyboard-config",    # the lists of keyboard layouts
    "kconfig",             # kwriteconfig6: keyboard layout of the live session
    "dbus",                # dbus-send, for the same
    "ttf-dejavu",
]

# the program, and the parts with other terms (NOTICE)
LICENSE = "GPL-3.0-or-later AND LGPL-2.1-only AND LGPL-3.0-or-later AND MIT AND BSD-2-Clause AND CC-BY-4.0 AND CC0-1.0"

def version():
    v = dict(l.strip().split("=", 1) for l in open(os.path.join(HERE, "version")) if "=" in l and not l.startswith("#"))
    return v["VER"], v["REL"]

def fetch(ctx):
    """The compiled files, from the cache or from the release."""
    ver, rel = version()
    name = f"calamares-{ver}-r{rel}-x86_64.tar.gz"
    p = os.path.join(ctx.cache, "src", "calamares", name)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        req = urllib.request.Request(f"{RELEASES}/calamares-{ver}-r{rel}/{name}", headers={"User-Agent": "Mozilla/5.0 (compatible; build-script)"})
        with urllib.request.urlopen(req, timeout=120) as r, open(p + ".part", "wb") as f:
            f.write(r.read())
        os.replace(p + ".part", p)
    data = open(p, "rb").read()
    got = hashlib.sha256(data).hexdigest()
    if got != SHA256:
        os.remove(p)
        raise SystemExit(f"calamares: checksum mismatch for {name}: {got}")
    return data

def assemble(tarball):
    """Every file of the package: the compiled ones and those of this directory."""
    files, dirs = {}, set()
    def put(path, data=None, mode=0o644, link=None):
        d = os.path.dirname(path)
        while d: dirs.add(d); d = os.path.dirname(d)
        files[path] = {"path": path, "type": "symlink", "link": link, "mode": 0o777} if link is not None else {"path": path, "data": data, "mode": mode}
    def add(src, dest, mode=0o644):
        put(dest, open(os.path.join(HERE, src), "rb").read(), mode)
    with tarfile.open(fileobj=io.BytesIO(tarball)) as t:
        for m in t:
            path = os.path.normpath(m.name)
            if path.startswith(("/", "..")): raise SystemExit(f"calamares: unexpected path {m.name}")
            if m.isdir(): dirs.add(path)
            elif m.issym(): put(path, link=m.linkname)
            elif m.isfile(): put(path, t.extractfile(m).read(), 0o755 if m.mode & 0o100 else 0o644)
            else: raise SystemExit(f"calamares: unexpected member {m.name}")
    share = "usr/share/calamares"
    for base, _, names in sorted(os.walk(os.path.join(HERE, "config"))):
        rel = os.path.relpath(base, HERE)
        for n in sorted(names):
            if n.startswith(".") or n.endswith(".ts"): continue  # .ts: compiled by build.sh
            dest = os.path.normpath(os.path.join(share, os.path.relpath(rel, "config"), n))
            if n == "locale.gen": dest = f"{share}/freetnu/locale.gen"
            add(os.path.join(rel, n), dest)
    for n in ("setxkbmap", "live-keyboard"): add("helpers/" + n, "usr/lib/calamares/freetnu/" + n, 0o755)
    add("launcher/freetnu-installer", "usr/libexec/freetnu-installer", 0o755)
    for n in ("freetnu-installer.desktop", "io.calamares.calamares.desktop"): add("launcher/" + n, "usr/share/applications/" + n)
    add("launcher/freetnu-installer.svg", "usr/share/icons/hicolor/scalable/apps/freetnu-installer.svg")
    return [{"path": d, "type": "dir", "mode": 0o755} for d in sorted(dirs)] + [files[p] for p in sorted(files)]

def needed(elf):
    """The DT_NEEDED and DT_SONAME entries of a 64-bit little-endian ELF file."""
    shoff, = struct.unpack_from("<Q", elf, 0x28)
    shentsize, shnum = struct.unpack_from("<HH", elf, 0x3A)
    need, soname = [], None
    for i in range(shnum):
        _, ty, _, _, off, size, link = struct.unpack_from("<IIQQQQI", elf, shoff + i * shentsize)
        if ty != 6: continue  # SHT_DYNAMIC
        stroff, = struct.unpack_from("<Q", elf, shoff + link * shentsize + 0x18)
        for p in range(off, off + size, 16):
            tag, val = struct.unpack_from("<QQ", elf, p)
            if tag == 0: break
            if tag in (1, 14):
                s = elf[stroff + val:elf.index(b"\0", stroff + val)].decode()
                if tag == 1: need.append(s)
                else: soname = s
    return need, soname

def libraries(files):
    """Shared libraries the package needs and does not contain."""
    need, own = set(), set()
    for f in files:
        if f.get("data", b"")[:4] != b"\x7fELF": continue
        n, soname = needed(f["data"])
        need.update(n); own.add(os.path.basename(f["path"]))
        if soname: own.add(soname)
    own.update(os.path.basename(f["path"]) for f in files if f.get("type") == "symlink")
    return sorted(need - own)

def depends(files):
    deps = []
    for lib in libraries(files):
        n = LIBS.get(lib.split(".so")[0])
        if n is None: raise SystemExit(f"calamares: which package has {lib}?")
        if n not in deps: deps.append(n)
    for n in RUNTIME:
        if n not in deps: deps.append(n)
    return sorted(deps)

def build(ctx):
    ver, rel = version()
    files = assemble(fetch(ctx))
    return [{
        "meta": {"Package": "calamares", "Version": f"{ver}-{rel}", "Type": "legacy", "Architecture": "x86_64", "Section": "admin",
                 "Depends": ", ".join(depends(files)), "Homepage": "https://calamares.io", "License": LICENSE,
                 "Description": "Graphical installer for the FreeTNU live desktop (Calamares with FreeTNU's pages and branding)"},
        "files": files,
    }]

def install(tarball, root):
    files = assemble(open(tarball, "rb").read())
    for f in files:
        p = os.path.join(root, f["path"])
        if f.get("type") == "dir": os.makedirs(p, exist_ok=True); continue
        if os.path.lexists(p): os.remove(p)
        if f.get("type") == "symlink": os.symlink(f["link"], p); continue
        with open(p, "wb") as o: o.write(f["data"])
        os.chmod(p, f["mode"])
    print(f"installed {len(files)} files; needs: {' '.join(libraries(files))}")

if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "install": raise SystemExit(__doc__)
    install(sys.argv[2], sys.argv[3])
