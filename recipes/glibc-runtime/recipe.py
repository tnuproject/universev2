"""glibc-runtime: the GNU C library and the libraries desktop programs built
for glibc expect (GTK, X11, Wayland, GL, sound, NSS), from Ubuntu 24.04, in a
tree of their own: /usr/lib/glibc-runtime. `glibc-run PROGRAM` runs a program
that sees them as its system; the rest is FreeTNU's. For AppImages, Visual
Studio Code and Steam; FreeTNU's own programs use musl.

LOCK pins every package. Anew: `python3 recipes/glibc-runtime/recipe.py --pin`.
"""
import concurrent.futures, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import ubuntu

VERSION = "24.04.4-r0"
ROOT = "usr/lib/glibc-runtime"
ROOTS = """libc6 libc-bin libstdc++6 libgcc-s1 bash coreutils grep sed gawk findutils util-linux file tar gzip xz-utils bzip2 procps which hostname
 zlib1g libbz2-1.0 liblzma5 libzstd1 libssl3t64 libcurl4t64 ca-certificates openssl
 libglib2.0-0t64 libglib2.0-bin libgtk-3-0t64 libgtk-3-bin libgtk2.0-0t64 libgdk-pixbuf-2.0-0 libgdk-pixbuf2.0-bin librsvg2-common libnotify4 libsecret-1-0 libdbus-1-3 dbus-bin
 libx11-6 libx11-xcb1 libxext6 libxrender1 libxrandr2 libxinerama1 libxi6 libxcursor1 libxcomposite1 libxdamage1 libxfixes3 libxtst6 libxss1 libxkbfile1 libxkbcommon0 libxkbcommon-x11-0
 libxcb1 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-cursor0 libxcb-xinerama0 libxcb-xinput0 libxcb-shape0 libxcb-xkb1 libsm6 libice6 xdg-utils xdg-user-dirs
 libwayland-client0 libwayland-cursor0 libwayland-egl1 libdecor-0-0 libgl1 libegl1 libgles2 libopengl0 libglu1-mesa libgbm1 libdrm2 libgl1-mesa-dri libglx-mesa0 libegl-mesa0 mesa-vulkan-drivers libvulkan1 libva2 libva-drm2 libva-x11-2 libvdpau1
 libasound2t64 libasound2-plugins libpulse0 libpipewire-0.3-0t64 libopenal1 libsdl2-2.0-0 libnss3 libnspr4 libcups2t64 libatk1.0-0t64 libatk-bridge2.0-0t64 libatspi2.0-0t64 libudev1 libusb-1.0-0 libfuse2t64
 libfontconfig1 fontconfig-config libfreetype6 libharfbuzz0b libpng16-16t64 libjpeg8 libtiff6 libwebp7 libncurses6 libtinfo6 libreadline8t64 libexpat1 libuuid1 libgomp1""".split()
# what only makes sense in a system of its own
SKIP = {"systemd", "systemd-sysv", "libpam-systemd", "dbus", "dbus-user-session", "dbus-daemon", "dbus-system-bus-common", "dbus-session-bus-common", "perl", "perl-base", "debconf", "dpkg", "adduser", "passwd",
        "python3", "humanity-icon-theme", "adwaita-icon-theme", "ubuntu-mono", "hicolor-icon-theme", "libllvm-doc", "init-system-helpers", "login", "sensible-utils", "netbase", "ucf"}
DROP = ("usr/share/doc/", "usr/share/man/", "usr/share/locale/", "usr/share/lintian/", "usr/share/bug/", "usr/share/info/", "usr/share/fonts/", "usr/share/icons/", "etc/", "var/", "usr/lib/systemd/", "usr/lib/udev/", "usr/games/", "usr/share/bash-completion/", "usr/share/gettext")

def lock(): return [l.split() for l in open(os.path.join(HERE, "LOCK")).read().splitlines() if l]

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
    with concurrent.futures.ThreadPoolExecutor(8) as ex: list(ex.map(lambda e: ubuntu.fetch(e[2], e[3]), lock()))
    files = tree(lock())
    out = [{"path": ROOT, "type": "dir", "mode": 0o755}] + [{**f, "path": f"{ROOT}/{f['path']}"} for f in files.values()]
    have = {f["path"] for f in out}
    link = lambda p, to: out.append({"path": f"{ROOT}/{p}", "type": "symlink", "link": to}) if f"{ROOT}/{p}" not in have else None
    link("usr/bin/sh", "bash"); link("usr/bin/awk", "gawk"); link("usr/bin/which", "which.debianutils")
    # where glibc-run shows the directories of the system
    for p in ("usr/local", "usr/share/fonts", "usr/share/icons", "usr/share/themes", "usr/share/zoneinfo", "usr/share/applications", "usr/share/mime", "usr/share/X11/xkb"):
        if f"{ROOT}/{p}" not in have: out.append({"path": f"{ROOT}/{p}", "type": "dir", "mode": 0o755})
    out += [{"path": "usr/bin/glibc-run", "data": open(os.path.join(ctx.dir, "glibc-run"), "rb").read(), "mode": 0o755}]
    return [{
        "meta": {"Package": "glibc-runtime", "Version": VERSION, "Type": "legacy", "Architecture": "x86_64", "Section": "libs", "Depends": "bubblewrap",
                 "License": "LGPL-2.1-or-later and others, see /usr/lib/glibc-runtime/usr/share/doc", "Homepage": "https://packages.ubuntu.com/noble/",
                 "Description": "GNU C library and desktop libraries for programs built for glibc distributions (glibc-run PROGRAM)"},
        "files": out, "scripts": {"postinst": open(os.path.join(ctx.dir, "postinst"), "rb").read()}}]

def pin():
    pk, prov = ubuntu.index()
    c = ubuntu.closure(ROOTS, pk, prov, SKIP)
    open(os.path.join(HERE, "LOCK"), "w").writelines(f"{n} {m['Version']} {m['Filename']} {m['SHA256']}\n" for n, m in sorted(c.items()))
    print(len(c), "packages,", sum(int(m["Size"]) for m in c.values()) >> 20, "MiB")

if __name__ == "__main__" and "--pin" in sys.argv: pin()
