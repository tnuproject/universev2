"""glibc-runtime: the GNU C library and the libraries desktop programs built
for glibc expect (GTK, X11, Wayland, GL, sound, NSS), from Ubuntu 24.04, in a
tree of their own: /usr/lib/glibc-runtime. `glibc-run PROGRAM` runs a program
that sees them as its system; the rest is FreeTNU's. Programs that need no
more than the libraries start by themselves. For AppImages, Visual
Studio Code and Steam; FreeTNU's own programs use musl.

LOCK pins every package. Anew: `python3 recipes/glibc-runtime/recipe.py --pin`.
For 64-bit ARM (UNIVERSE_ARCH=aarch64) it is LOCK-aarch64, without a 32-bit half.
"""
import concurrent.futures, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import ubuntu

VERSION = "24.04.4-r1"
ARM = ubuntu.ARM
LOCKS = ["LOCK-aarch64"] if ARM else ["LOCK", "LOCK32"]
LIB = "usr/lib/aarch64-linux-gnu" if ARM else "usr/lib/x86_64-linux-gnu"
LOADER = "lib/ld-linux-aarch64.so.1" if ARM else "lib64/ld-linux-x86-64.so.2"
ROOT = "usr/lib/glibc-runtime"
ROOTS = """libc6 libc-bin libstdc++6 libgcc-s1 bash coreutils grep sed gawk findutils util-linux file tar gzip xz-utils bzip2 procps which hostname
 python3 diffutils lsof pciutils xterm libcap2-bin
 zlib1g libbz2-1.0 liblzma5 libzstd1 libssl3t64 libcurl4t64 ca-certificates openssl
 libglib2.0-0t64 libglib2.0-bin libgtk-3-0t64 libgtk-3-bin libgtk2.0-0t64 libgdk-pixbuf-2.0-0 libgdk-pixbuf2.0-bin librsvg2-common libnotify4 libsecret-1-0 libdbus-1-3 dbus-bin
 libx11-6 libx11-xcb1 libxext6 libxrender1 libxrandr2 libxinerama1 libxi6 libxcursor1 libxcomposite1 libxdamage1 libxfixes3 libxtst6 libxss1 libxkbfile1 libxkbcommon0 libxkbcommon-x11-0
 libxcb1 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-cursor0 libxcb-xinerama0 libxcb-xinput0 libxcb-shape0 libxcb-xkb1 libsm6 libice6 xdg-utils xdg-user-dirs
 libwayland-client0 libwayland-cursor0 libwayland-egl1 libdecor-0-0 libgl1 libegl1 libgles2 libopengl0 libglu1-mesa libgbm1 libdrm2 libgl1-mesa-dri libglx-mesa0 libegl-mesa0 mesa-vulkan-drivers libvulkan1 libva2 libva-drm2 libva-x11-2 libvdpau1
 libasound2t64 libasound2-plugins libpulse0 libpipewire-0.3-0t64 libopenal1 libsdl2-2.0-0 libnss3 libnspr4 libcups2t64 libatk1.0-0t64 libatk-bridge2.0-0t64 libatspi2.0-0t64 libudev1 libusb-1.0-0 libfuse2t64
 libfontconfig1 fontconfig-config libfreetype6 libharfbuzz0b libpng16-16t64 libjpeg8 libtiff6 libwebp7 libncurses6 libtinfo6 libreadline8t64 libexpat1 libuuid1 libgomp1""".split()
# 32-bit programs (Steam's client, old games): libraries only
ROOTS32 = """libc6 libstdc++6 libgcc-s1 zlib1g libbz2-1.0 liblzma5 libzstd1 libssl3t64 libcurl4t64 libcrypt1 libgpg-error0
 libglib2.0-0t64 libgtk2.0-0t64 libgtk-3-0t64 libgdk-pixbuf-2.0-0 libdbus-1-3 libdbusmenu-gtk4 libnm0
 libx11-6 libx11-xcb1 libxext6 libxrender1 libxrandr2 libxinerama1 libxi6 libxcursor1 libxcomposite1 libxdamage1 libxfixes3 libxtst6 libxss1 libxkbcommon0 libxcb1 libxcb-dri3-0 libsm6 libice6 libxxf86vm1
 libwayland-client0 libwayland-cursor0 libwayland-egl1 libgl1 libegl1 libgles2 libgbm1 libdrm2 libgl1-mesa-dri libglx-mesa0 libegl-mesa0 mesa-vulkan-drivers libvulkan1 libva2 libva-drm2 libva-x11-2 libvdpau1
 libasound2t64 libasound2-plugins libpulse0 libpipewire-0.3-0t64 libopenal1 libsdl2-2.0-0 libnss3 libnspr4 libudev1 libusb-1.0-0
 libfontconfig1 libfreetype6 libpng16-16t64 libjpeg8 libtiff6 libncurses6 libtinfo6 libexpat1 libuuid1""".split()
# what only makes sense in a system of its own
SKIP = {"systemd", "systemd-sysv", "libpam-systemd", "dbus", "dbus-user-session", "dbus-daemon", "dbus-system-bus-common", "dbus-session-bus-common", "perl", "perl-base", "debconf", "dpkg", "adduser", "passwd",
        "humanity-icon-theme", "adwaita-icon-theme", "ubuntu-mono", "hicolor-icon-theme", "libllvm-doc", "init-system-helpers", "login", "sensible-utils", "netbase", "ucf"}
DROP = ("usr/share/doc/", "usr/share/man/", "usr/share/locale/", "usr/share/lintian/", "usr/share/bug/", "usr/share/info/", "usr/share/fonts/", "usr/share/icons/", "etc/", "var/", "usr/lib/systemd/", "usr/lib/udev/", "usr/games/", "usr/share/bash-completion/", "usr/share/gettext")

def lock(name="LOCK"): return [l.split() for l in open(os.path.join(HERE, name)).read().splitlines() if l]

def tree(entries):
    """Merge packages into one /usr: {path: file dict}"""
    out = {}
    for name, version, filename, sha in entries:
        for m, data in ubuntu.members(ubuntu.fetch(filename, sha)):
            p = m.name.lstrip("./")
            for top in ("bin", "sbin", "lib", "lib64", "lib32", "libx32"):
                if p == top or p.startswith(top + "/"): p = "usr/" + p
            if not p.startswith("usr"): continue
            # (the licence of each package stays)
            if p.startswith(DROP) and not p.endswith("/copyright"): continue
            if m.isdir():
                out.setdefault(p, {"path": p, "type": "dir", "mode": 0o755})
            elif m.issym(): out[p] = {"path": p, "type": "symlink", "link": m.linkname}
            elif m.islnk():
                t = m.linkname.lstrip("./"); t = t if t.startswith("usr") else "usr/" + t
                if t in out: out[p] = {**out[t], "path": p}
            elif m.isfile(): out[p] = {"path": p, "data": data, "mode": m.mode & 0o777}
    # symlinks to another path of the merged /usr that lost their directory
    dirs = {p for p, f in out.items() if f.get("type") == "dir"}
    for p in list(out):
        d = os.path.dirname(p)
        while d and d not in dirs: dirs.add(d); out[d] = {"path": d, "type": "dir", "mode": 0o755}; d = os.path.dirname(d)
    return dict(sorted(out.items()))

def build(ctx):
    with concurrent.futures.ThreadPoolExecutor(8) as ex: list(ex.map(lambda e: ubuntu.fetch(e[2], e[3]), [e for l in LOCKS for e in lock(l)]))
    files = tree(lock(LOCKS[0]))
    out = [{"path": ROOT, "type": "dir", "mode": 0o755}] + [{**f, "path": f"{ROOT}/{f['path']}"} for f in files.values()]
    have = {f["path"] for f in out}
    link = lambda p, to: out.append({"path": f"{ROOT}/{p}", "type": "symlink", "link": to}) if f"{ROOT}/{p}" not in have else None
    # (programs that insist on this locale: its rules are those of C.UTF-8 here)
    link("usr/lib/locale/en_US.utf8", "C.utf8")
    link("usr/bin/sh", "bash"); link("usr/bin/awk", "gawk"); link("usr/bin/which", "which.debianutils")
    # where glibc-run shows the directories of the system
    for p in ("usr/local", "usr/share/fonts", "usr/share/icons", "usr/share/themes", "usr/share/zoneinfo", "usr/share/applications", "usr/share/mime", "usr/share/X11/xkb"):
        if f"{ROOT}/{p}" not in have: out.append({"path": f"{ROOT}/{p}", "type": "dir", "mode": 0o755})
    # the loader and the library directory where glibc programs look for them:
    # most start without glibc-run too (musl's programs look elsewhere)
    out += [{"path": os.path.dirname(LOADER), "type": "dir", "mode": 0o755}, {"path": LOADER, "type": "symlink", "link": f"/{ROOT}/{LIB}/{os.path.basename(LOADER)}"},
            {"path": LIB, "type": "symlink", "link": "glibc-runtime/" + LIB}]
    # (musl's loader does not read these; postinst writes ld.so.cache, which
    # Steam's containers look libraries up in)
    out += [{"path": "etc", "type": "dir", "mode": 0o755}, {"path": "etc/ld.so.conf", "data": b"/usr/lib/aarch64-linux-gnu\n" if ARM else b"/usr/lib/x86_64-linux-gnu\n/usr/lib/i386-linux-gnu\n"}]
    out += [{"path": "usr/bin/glibc-run", "data": open(os.path.join(ctx.dir, "glibc-run"), "rb").read(), "mode": 0o755}]
    main = {
        "meta": {"Package": "glibc-runtime", "Version": VERSION, "Type": "legacy", "Architecture": "x86_64", "Section": "libs", "Depends": "bubblewrap",
                 "License": "LGPL-2.1-or-later and others, see /usr/lib/glibc-runtime/usr/share/doc", "Homepage": "https://packages.ubuntu.com/noble/",
                 "Description": "GNU C library and desktop libraries for programs built for glibc distributions (glibc-run PROGRAM)"},
        "files": out, "scripts": {"postinst": open(os.path.join(ctx.dir, "postinst"), "rb").read()}}
    if ARM: return [main]
    # the 32-bit half: what is not in the other package
    small = [{**f, "path": f"{ROOT}/{f['path']}"} for f in tree(lock("LOCK32")).values() if f"{ROOT}/{f['path']}" not in have
             and (f["path"].startswith(("usr/lib/i386-linux-gnu", "usr/lib/ld-linux", "usr/share/vulkan")) or f["path"].endswith("/copyright") or f.get("type") == "dir" and f["path"].startswith("usr/share/doc/"))]
    small += [{"path": "lib/ld-linux.so.2", "type": "symlink", "link": f"/{ROOT}/usr/lib/i386-linux-gnu/ld-linux.so.2"}, {"path": "usr/lib/i386-linux-gnu", "type": "symlink", "link": "glibc-runtime/usr/lib/i386-linux-gnu"}]
    return [{
        "meta": {"Package": "glibc-runtime-32", "Version": VERSION, "Type": "legacy", "Architecture": "x86_64", "Section": "libs", "Depends": "glibc-runtime",
                 "License": "LGPL-2.1-or-later and others, see /usr/lib/glibc-runtime/usr/share/doc", "Homepage": "https://packages.ubuntu.com/noble/",
                 "Description": "32-bit half of glibc-runtime, for Steam and other 32-bit programs"},
        "files": small, "scripts": {"postinst": b"#!/bin/sh\nexec glibc-run /usr/sbin/ldconfig\n"}}, main]

def pin():
    pk, prov = ubuntu.index()
    c = ubuntu.closure(ROOTS, pk, prov, SKIP)
    open(os.path.join(HERE, LOCKS[0]), "w").writelines(f"{n} {m['Version']} {m['Filename']} {m['SHA256']}\n" for n, m in sorted(c.items()))
    print(len(c), "packages,", sum(int(m["Size"]) for m in c.values()) >> 20, "MiB")
    if ARM: return
    pk, prov = ubuntu.index("i386")
    c = ubuntu.closure([r for r in ROOTS32 if r in pk or r in prov or print("not for i386:", r)], pk, prov, SKIP | {n for n, m in pk.items() if m.get("Architecture") == "all" and not n.startswith("lib")})
    open(os.path.join(HERE, "LOCK32"), "w").writelines(f"{n} {m['Version']} {m['Filename']} {m['SHA256']}\n" for n, m in sorted(c.items()))
    print(len(c), "32-bit packages,", sum(int(m["Size"]) for m in c.values()) >> 20, "MiB")

if __name__ == "__main__" and "--pin" in sys.argv: pin()
