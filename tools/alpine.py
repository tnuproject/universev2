#!/usr/bin/env python3
"""Alpine Linux package index reader, dependency resolver and fetcher.

universev2 builds its "legacy" packages from Alpine Linux (musl) binaries for
x86_64 or, with UNIVERSE_ARCH=aarch64, for 64-bit ARM: FreeTNU speaks Linux'
syscall ABI, so unmodified musl programs run natively. This module resolves an
Alpine package closure and downloads the .apk files into a local cache.
"""
import copy, hashlib, io, os, re, sys, tarfile, urllib.request

ALPINE = "v3.21"
MIRROR = os.environ.get("ALPINE_MIRROR", "https://dl-cdn.alpinelinux.org/alpine")
REPOS = ["main", "community"]
ARCH = os.environ.get("UNIVERSE_ARCH", "x86_64")
# (the cache of x86_64 has no name of its own: it was there first)
OWN = "" if ARCH == "x86_64" else "-" + ARCH
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("UNIVERSE_CACHE", os.path.join(HERE, "..", ".cache"))

class Pkg:
    __slots__ = ("name", "version", "arch", "size", "isize", "desc", "url", "license", "origin", "depends", "provides", "repo", "csum", "branch", "file")
    def __init__(self): self.depends = []; self.provides = []; self.desc = ""; self.url = ""; self.license = ""; self.origin = ""; self.csum = ""; self.branch = ALPINE; self.file = ""
    @property
    def filename(self): return self.file or f"{self.name}-{self.version}.apk"

def _fetch(url, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "universev2-builder/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b: break
            f.write(b)
    os.replace(tmp, dst)

def load_index(branch=ALPINE):
    pkgs, prov = {}, {}
    sub = ("index" if branch == ALPINE else "index-" + branch) + OWN
    for repo in REPOS:
        idx = os.path.join(CACHE, sub, repo, "APKINDEX")
        if not os.path.exists(idx):
            tgz = os.path.join(CACHE, sub, repo + ".tar.gz")
            _fetch(f"{MIRROR}/{branch}/{repo}/{ARCH}/APKINDEX.tar.gz", tgz)
            with tarfile.open(tgz) as t: t.extractall(os.path.join(CACHE, sub, repo), filter="data")
        cur = Pkg()
        for line in open(idx, encoding="utf-8", errors="replace").read().split("\n") + [""]:
            if not line:
                if getattr(cur, "name", None) and cur.name not in pkgs:
                    cur.repo = repo; cur.branch = branch; pkgs[cur.name] = cur
                    for p in cur.provides + [cur.name]:
                        prov.setdefault(re.split(r"[=<>~]", p)[0], []).append(cur.name)
                cur = Pkg(); continue
            k, _, v = line.partition(":")
            if k == "P": cur.name = v
            elif k == "V": cur.version = v
            elif k == "A": cur.arch = v
            elif k == "S": cur.size = int(v)
            elif k == "I": cur.isize = int(v)
            elif k == "T": cur.desc = v
            elif k == "U": cur.url = v
            elif k == "L": cur.license = v
            elif k == "o": cur.origin = v
            elif k == "C": cur.csum = v
            elif k == "D": cur.depends = v.split()
            elif k == "p": cur.provides = v.split()
    return pkgs, prov

def dep_name(d):
    return re.split(r"[=<>~]", d.lstrip("!"))[0]

# FreeTNU has no udevd: eudev's libudev reports devices as uninitialized
# (no /run/udev/data), so libinput would ignore every input device.
# libudev-zero implements the same ABI straight from sysfs.
# plasma-pa asks for pulseaudio, which then starts in place of PipeWire.
REPLACE = {"eudev-libs": "libudev-zero", "pulseaudio": "pipewire-pulse"}

# Packages whose work the base system does: a dependency on them is no dependency.
# (tnu-btd is Bluetooth and speaks BlueZ's D-Bus interface, tnu-obexd the one of its obexd)
HERE_ALREADY = {"bluez", "bluez-obexd", "polkit", "polkit-common", "polkit-elogind"}

# Parts Alpine splits off and installs by itself where their conditions hold
# (install_if), which tpkg does not have: plain dependencies here.
PARTS = {
    "kitty": ["kitty-wayland", "kitty-x11"],
    "sway": ["swaybar", "swaynag", "sway-wallpapers", "sway-portalsconf"],
    "dbus": ["dbus-daemon-launch-helper"],
    "git": ["git-init-template"],
    "inkscape": ["inkscape-icon-theme-hicolor", "inkscape-minwaita"],
    "enchant2-libs": ["enchant2-hunspell"],
    "libcanberra": ["libcanberra-pulse"],
    "qt6-qtmultimedia": ["qt6-qtmultimedia-ffmpeg"],
    "xdg-desktop-portal": ["xdg-document-portal"],
}

def resolve_one(d, pkgs, prov):
    n = _resolve(d, pkgs, prov)
    return REPLACE.get(n, n)

def _resolve(d, pkgs, prov):
    n = dep_name(d)
    if n in pkgs: return n
    c = prov.get(n)
    if not c: return None
    # prefer a provider whose name looks canonical (shortest), main repo first
    return sorted(c, key=lambda x: (pkgs[x].repo != "main", len(x)))[0]

def backport(roots, pkgs, prov):
    """Roots written NAME@BRANCH (e.g. openjdk25-jre@v3.25) come from a newer
    Alpine branch. Their dependencies are taken from the base branch when it
    provides them (shared libraries keep their sonames), otherwise from the
    newer branch too; dependencies pinned to an exact version of the newer
    package (rust -> rust-stdlib=1.x) are backported with it. Returns the
    plain root names."""
    plain, newer = [], {}
    for r in roots:
        name, _, br = r.partition("@")
        plain.append(name)
        if not br: continue
        if br not in newer: newer[br] = load_index(br)
        npk, nprov = newer[br]
        todo = [name]
        while todo:
            n = todo.pop()
            if n not in npk: raise SystemExit(f"alpine: {n} not in {br}")
            if pkgs.get(n) is npk[n]: continue
            # a library whose name inside has changed (libdisplay-info.so.2 -> .so.3) comes beside the
            # old one, for the programs that want that: libdisplay-info3
            so = lambda p: {re.split(r"[=<>~]", x)[0] for x in p.provides if x.startswith("so:")}
            if n in pkgs and not so(pkgs[n]) <= so(npk[n]) and "-libs" not in n and len(so(npk[n])) == 1:
                m = re.search(r"\.so\.(\d+)", min(so(npk[n])))
                if m:
                    q = copy.copy(npk[n]); q.file = npk[n].filename; q.name = n + m[1]; q.origin = q.origin or n
                    q.provides = [x for x in q.provides if x.startswith("so:")]
                    npk[q.name] = q; todo.append(q.name)
                    for l in nprov.values(): l[:] = [q.name if x == n else x for x in l]
                    continue
            pkgs[n] = npk[n]
            for p in npk[n].provides + [n]:
                k = re.split(r"[=<>~]", p)[0]
                lst = prov.setdefault(k, [])
                if n not in lst: lst.append(n)
            for d in npk[n].depends:
                if d.startswith("!"): continue
                dn = dep_name(d)
                exact = "=" in d and not any(c in d for c in "<>~")
                if exact:
                    want = d.split("=", 1)[1]
                    tgt = dn if dn in npk else (nprov.get(dn) or [None])[0]
                    if tgt and npk[tgt].version == want and (tgt not in pkgs or pkgs[tgt].version != want): todo.append(tgt)
                    continue
                if _resolve(d, pkgs, prov) is None:
                    tgt = dn if dn in npk else (sorted(nprov.get(dn, []), key=len) or [None])[0]
                    if tgt is None: raise SystemExit(f"alpine: cannot resolve '{d}' for {n} in {br}")
                    todo.append(tgt)
    return plain

def closure(names, pkgs, prov, skip=()):
    out, todo = [], list(names)
    seen = set()
    while todo:
        d = todo.pop(0)
        if d.startswith("!") or dep_name(d) in HERE_ALREADY: continue
        n = resolve_one(d, pkgs, prov)
        if n is None: raise SystemExit(f"alpine: cannot resolve '{d}'")
        if n in seen or n in skip: continue
        seen.add(n); out.append(n)
        todo += pkgs[n].depends + PARTS.get(n, [])
    return out

def direct_deps(name, pkgs, prov):
    res = []
    for d in pkgs[name].depends + PARTS.get(name, []):
        if d.startswith("!") or dep_name(d) in HERE_ALREADY: continue
        n = resolve_one(d, pkgs, prov)
        if n and n != name and n not in res: res.append(n)
    return res

def fetch_apk(p):
    dst = os.path.join(CACHE, "apk" + OWN, p.filename)
    if not os.path.exists(dst):
        _fetch(f"{MIRROR}/{p.branch}/{p.repo}/{ARCH}/{p.filename}", dst)
    return dst

CAPS = "SCHILY.xattr.security.capability"

def apk_members(path):
    """Yield (TarInfo, bytes|None) for the data part of an .apk (concatenated gzip streams)."""
    import gzip, zlib
    raw = open(path, "rb").read()
    streams, pos = [], 0
    while pos < len(raw):
        d = zlib.decompressobj(31)
        streams.append(d.decompress(raw[pos:]) + d.flush())
        used = len(raw) - pos - len(d.unused_data)
        pos += used
        if used == 0: break
    data = streams[-1]  # signature, control, data
    meta = {}
    if len(streams) >= 2:
        with tarfile.open(fileobj=io.BytesIO(streams[-2])) as t:
            for m in t.getmembers():
                if m.isfile(): meta[m.name] = t.extractfile(m).read()
    out = []
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t.getmembers():
            if m.name.startswith(".") and "/" not in m.name.strip("./"): continue  # .PKGINFO etc. (old format)
            out.append((m, t.extractfile(m).read() if m.isfile() else None))
    return out, meta

if __name__ == "__main__":
    pkgs, prov = load_index()
    for n in closure(sys.argv[1:], pkgs, prov):
        p = pkgs[n]; print(f"{n:32} {p.version:16} {p.size // 1024:>8} KiB  {p.repo}")
