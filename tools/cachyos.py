#!/usr/bin/env python3
"""The packages of CachyOS: index, dependencies, files.

universev2 takes its programs from CachyOS (glibc): the repositories a system
of CachyOS for any x86-64 processor has, in its order: `cachyos`, its own, and
`core` and `extra`, which it shares with Arch Linux. (Those for x86-64-v3 ask
for AVX2, which a Celeron has not.) For 64-bit ARM (UNIVERSE_ARCH=aarch64)
CachyOS has none; there it is Arch Linux ARM, the same packages by the same
names.

FreeTNU speaks Linux' system calls, so the programs run as they are.
"""
import hashlib, os, re, sys, tarfile, urllib.request

ARCH = os.environ.get("UNIVERSE_ARCH", "x86_64")
OWN = "" if ARCH == "x86_64" else "-" + ARCH
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("UNIVERSE_CACHE", os.path.join(HERE, "..", ".cache"))
ARCHLINUX = os.environ.get("ARCH_MIRROR", "https://geo.mirror.pkgbuild.com")
CACHY = os.environ.get("CACHY_MIRROR", "https://mirror.cachyos.org/repo")
ALARM = os.environ.get("ALARM_MIRROR", "http://mirror.archlinuxarm.org")
if ARCH == "x86_64":
    REPOS = [("cachyos", f"{CACHY}/x86_64/cachyos"), ("core", f"{ARCHLINUX}/core/os/x86_64"), ("extra", f"{ARCHLINUX}/extra/os/x86_64"), ("multilib", f"{ARCHLINUX}/multilib/os/x86_64")]
else:
    REPOS = [(r, f"{ALARM}/aarch64/{r}") for r in ("core", "extra", "alarm")]
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; build-script)"}


class Pkg:
    __slots__ = ("name", "version", "size", "isize", "desc", "url", "license", "origin", "depends", "provides", "conflicts", "optional", "repo", "base", "file", "sha")


def fetch(url, dst, sha=None):
    """A file of the mirror, kept; with its checksum, if that is known."""
    good = lambda: sha is None or hashlib.sha256(open(dst, "rb").read()).hexdigest() == sha
    if os.path.exists(dst) and good(): return dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for go in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=180) as r, open(dst + ".part", "wb") as f:
                while b := r.read(1 << 20): f.write(b)
            os.replace(dst + ".part", dst)
            if good(): return dst
            why = "the checksum is wrong"
        except OSError as e: why = e
    raise SystemExit(f"cachyos: {url}: {why}")


def desc(text):
    d, k = {}, None
    for l in text.splitlines():
        if re.fullmatch(r"%\w+%", l): k = l.strip("%"); d[k] = []
        elif l: d[k].append(l)
    return d


def load_index():
    """name -> package, and what is provided -> names"""
    pkgs, prov = {}, {}
    for repo, base in REPOS:
        db = fetch(f"{base}/{repo}.db", os.path.join(CACHE, "db" + OWN, repo + ".db"))
        with tarfile.open(db) as t:
            # (Arch Linux ARM has a second file, depends, for what follows from it)
            both = {}
            for m in t:
                d_, _, f_ = m.name.rpartition("/")
                if f_ in ("desc", "depends"): both.setdefault(d_, {}).update(desc(t.extractfile(m).read().decode()))
            for d in both.values():
                one = lambda k, v="": (d.get(k) or [v])[0]
                p = Pkg()
                p.name, p.version, p.size, p.isize, p.desc, p.url = one("NAME"), one("VERSION"), int(one("CSIZE", "0")), int(one("ISIZE", "0")), one("DESC"), one("URL")
                p.license, p.origin, p.depends, p.provides, p.conflicts = " AND ".join(d.get("LICENSE", [])), one("BASE") or one("NAME"), d.get("DEPENDS", []), d.get("PROVIDES", []), d.get("CONFLICTS", [])
                p.optional = {dep_name(x) for x in d.get("OPTDEPENDS", [])}
                p.repo, p.base, p.file, p.sha = repo, base, one("FILENAME"), one("SHA256SUM") or None
                # (what follows the newest of a project by the day is not for us)
                if p.name in pkgs or p.name.endswith("-git"): continue
                pkgs[p.name] = p
                # (a library also with its version, libz.so=1-64: there is one of 32 bits by the same name)
                for x in {p.name, *map(dep_name, p.provides), *(x for x in p.provides if ".so=" in x)}: prov.setdefault(x, []).append(p.name)
    if "glib2" in pkgs and not pkgs["glib2"].depends: raise SystemExit("cachyos: the archive's list has no dependencies")
    return pkgs, prov


def dep_name(d): return re.split(r"[=<>]", d.split(":")[0].strip())[0]


# What the base system of FreeTNU does itself: a dependency on it is none.
# (bootd starts services, tnu-logind and tnu-polkitd answer on the bus, tnu-btd
# speaks for BlueZ, and the usual commands are its own.)
HERE_ALREADY = {
    "filesystem", "systemd", "systemd-sysvcompat", "systemd-ukify", "bluez", "udisks2", "upower", "linux", "linux-firmware", "mkinitcpio", "pacman", "pacman-contrib", "hwdata-git",
    "coreutils", "findutils", "grep", "sed", "gawk", "awk", "util-linux", "shadow", "procps-ng", "which", "inetutils", "iputils", "tar", "gzip", "less", "man-db", "sudo", "sh", "udev", "dbus-units",
    "archlinux-keyring", "cachyos-keyring", "cachyos-mirrorlist", "cachyos-settings", "chwd", "run-parts", "logrotate-units", "cron",
}
# Of several that provide the same.
PREFER = {
    "libudev.so": "systemd-libs", "libjack.so": "pipewire-jack", "jack": "pipewire-jack", "pulseaudio": "pipewire-pulse", "pipewire-session-manager": "wireplumber", "ttf-font": "noto-fonts",
    "opengl-driver": "mesa", "libgl": "libglvnd", "vulkan-driver": "vulkan-swrast", "java-runtime": "jre-openjdk", "java-environment": "jdk-openjdk", "emoji-font": "noto-fonts-emoji",
    "phonon-qt6-backend": "phonon-qt6-vlc", "qt6-multimedia-backend": "qt6-multimedia-ffmpeg", "initramfs": "", "lib32-vulkan-driver": "lib32-vulkan-swrast", "dbus-units": "", "xdg-desktop-portal-impl": "xdg-desktop-portal-kde",
    "smtp-forwarder": "", "smtp-server": "", "tessdata": "tesseract-data-eng", "cargo": "rust", "libxtables.so": "iptables", "libblas.so": "blas", "liblapack.so": "lapack", "notification-daemon": "", "ladspa-host": "",
}


def resolve(d, pkgs, prov):
    """The package for a dependency; None: nobody has it; "": not needed."""
    n = dep_name(d)
    if n in HERE_ALREADY: return ""
    if n in PREFER: return PREFER[n]
    if n in pkgs: return n
    c = prov.get(d if ".so=" in d else n) or [x for x in prov.get(n, []) if not x.startswith("lib32-")]
    if not c: return None
    if any(x in HERE_ALREADY for x in c): return ""
    # (its own name before the others of the same project, the plain one first)
    return sorted(c, key=lambda x: (pkgs[x].repo == "cachyos", len(x), x))[0]


def direct_deps(name, pkgs, prov):
    out = []
    for d in pkgs[name].depends:
        n = resolve(d, pkgs, prov)
        if n is None: raise SystemExit(f"cachyos: nothing provides {d!r} of {name}")
        if n and n != name and n not in out: out.append(n)
    return out


def closure(names, pkgs, prov):
    out, todo, seen = [], list(names), set()
    while todo:
        n = todo.pop(0)
        if n in seen: continue
        seen.add(n)
        if n not in pkgs: raise SystemExit(f"cachyos: there is no package {n!r}")
        out.append(n); todo += direct_deps(n, pkgs, prov)
    return out


def fetch_pkg(p):
    from urllib.parse import quote
    return fetch(f"{p.base}/{quote(p.file)}", os.path.join(CACHE, "pkg" + OWN, p.file), p.sha)


CAPS = "SCHILY.xattr.security.capability"


def members(path):
    """[(TarInfo, bytes or None)] of the files, and the files about the package by name."""
    out, meta = [], {}
    raw = path
    if path.endswith(".zst"):
        from compression import zstd
        raw = zstd.open(path, "rb")
    with (tarfile.open(raw) if isinstance(raw, str) else tarfile.open(fileobj=raw, mode="r|")) as t:
        for m in t:
            data = t.extractfile(m).read() if m.isfile() else None
            if "/" not in m.name and m.name.startswith("."): meta[m.name] = data
            else: out.append((m, data))
    return out, meta


if __name__ == "__main__":
    pkgs, prov = load_index()
    names = closure(sys.argv[1:], pkgs, prov)
    for n in names: print(f"{n:32} {pkgs[n].version:26} {pkgs[n].size >> 10:>8} KiB {pkgs[n].isize >> 10:>8} KiB  {pkgs[n].repo}")
    print(len(names), "packages,", sum(pkgs[n].size for n in names) >> 20, "MiB")
