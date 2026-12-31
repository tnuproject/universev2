#!/usr/bin/env python3
"""universev2 repository builder.

    tools/build.py [--only pkg,...] [--no-ports] [--no-recipes] [--jobs N] [--out DIR]

* turns every package of CachyOS listed in packages.list, with all it needs,
  into a .tpkg: FreeTNU runs the programs of Linux as they are, and they bring
  the C library they were built for (glibc);
* builds the native recipes in recipes/<name>/recipe.py;
* writes the package index (Packages), signs it with Ed25519 (Packages.sig)
  and copies both to dists/glibc/ (committed to git), while the .tpkg files
  go to out-glibc/<release-tag>/ to be uploaded as GitHub Release assets.

UNIVERSE_ARCH=aarch64 does all this for 64-bit ARM: out-glibc-aarch64/,
dists/glibc-aarch64/, the releases glibc-aarch64*, and of the recipes those
that are for every computer (ARM below).

dists/stable is what FreeTNU 0.7 and older use (Alpine Linux, musl). It stays
as it is, for those who have not updated yet.
"""
import argparse, concurrent.futures, gzip, hashlib, importlib.util, io, json, os, re, shutil, sys, tarfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cachyos, ed25519

ARCH = cachyos.ARCH
RELEASE_TAG = f"glibc-{ARCH}"
# GitHub allows 1000 assets in a release: the packages are spread over the
# releases glibc-x86_64, glibc-x86_64-2, ... A package stays in the release
# the committed index names (its Filename starts with the tag, which is all
# tpkg needs); a new one goes to the first release with room. The margin is
# for the old versions that are still there while an update is uploaded.
PER_RELEASE = 960
SUITE = "glibc" + cachyos.OWN
OUT = os.path.join(ROOT, "out-glibc" + cachyos.OWN)
ARM = {"libudev-zero", "appimage", "bsd-firmware", "bt-firmware", "freetnu-samples", "glibc-runtime", "iwx-firmware", "localdns", "maketnu", "tuxjail", "wifi-firmware"}
EPOCH = int(os.environ.get("SOURCE_DATE_EPOCH", "1765065600"))
FREETNU = os.path.abspath(os.path.join(ROOT, ".."))
USERLAND_BIN = os.environ.get("FREETNU_USERLAND", os.path.join(FREETNU, f"userland/target/{ARCH}-unknown-none/release"))

# Taken over from dists/stable as they are (Builder.adopt); a recipe that makes
# a new version of one comes first
ADOPTED = {"amdgpu-firmware", "bsd-firmware", "bt-firmware", "cowsay", "doomgeneric", "fortune", "fortune-data", "freedoom", "hello", "i915-firmware", "invidio", "iwx-firmware", "localdns", "nouveau-firmware",
           "nvidia-firmware", "nvidia-kernel-closed", "radeon-firmware", "sof-firmware", "wifi-firmware", "xe-firmware", "bluez-obexd"}

# Packages port() changes: the number of our change, which goes behind the version
FIXED = {}

def asset_name(name, version):
    """GitHub rewrites unusual characters in asset names: keep them safe."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", f"{name}_{version}_{ARCH}.tpkg")

def tag_name(n):
    return RELEASE_TAG if n == 1 else f"{RELEASE_TAG}-{n}"

def section_of(p):
    o = p.origin.lower()
    if p.name.startswith("lib32-"): return "lib32"
    if o.startswith(("xorg", "xf86", "mesa", "libx", "xcb", "xkeyboard", "pixman", "ttf-", "otf-")): return "x11"
    if o.startswith("python"): return "python"
    if o in ("gcc", "binutils", "glibc", "make", "cmake", "clang", "llvm", "git", "pkgconf"): return "devel"
    if p.name.startswith("lib") or p.name.endswith("-libs"): return "libs"
    return "universe/" + p.repo

def stanza(m):
    return "".join(f"{k}: {v}\n" for k, v in m.items() if v not in (None, ""))

# What services of packages need that their units do not say: a part that is
# added to the unit (NAME.service.d/freetnu.conf, systemd.unit(5)). FreeTNU's
# bootd starts the units of systemd as they are.
MARIADB = """# the first start makes the tables of the system
[Service]
ExecStartPre=/bin/sh -c "test -d /var/lib/mysql/mysql || /usr/bin/mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql --skip-test-db"
TimeoutStopSec=60
"""
POSTGRESQL = """# the first start makes the cluster; SIGINT disconnects the clients and writes everything
[Service]
ExecStartPre=
ExecStartPre=/bin/sh -c "test -f /var/lib/postgres/data/PG_VERSION || /usr/bin/initdb -D /var/lib/postgres/data --locale=C.UTF-8 --encoding=UTF8 --auth-local=peer --auth-host=scram-sha-256"
KillSignal=SIGINT
TimeoutStopSec=60
"""
DROPINS = {"mariadb": ("mariadb", MARIADB), "postgresql": ("postgresql", POSTGRESQL)}

NGINX_SITE = """# the site that answers when no other one is asked for
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    root /usr/share/nginx/html;
    index index.html index.htm;
    location / { try_files $uri $uri/ =404; }
}
"""
WELCOME = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Welcome to FreeTNU</title></head>
<body style="font-family: sans-serif; max-width: 40em; margin: 4em auto">
<h1>It works!</h1>
<p>This web server runs on <b>FreeTNU</b>. Its pages are in <code>/usr/share/nginx/html</code> until you name
another place; the configuration is in <code>/etc/nginx</code>.</p>
</body></html>
"""

# What only somebody who builds programs needs goes into a package of its own,
# NAME-dev, unless it is little: headers, static libraries, descriptions for
# build systems, the manual of functions.
DEV = re.compile(r"usr/(lib(32)?/([^/]+\.a$|[^/]+\.o$|pkgconfig/|cmake/|qt6/(mkspecs|metatypes|modules)/|python3[^/]*/(test|idlelib)/)|include/|share/(pkgconfig|gir-1\.0|vala|aclocal|man/man3|qt6/(mkspecs|metatypes|modules))/)")
DEV_LEAST = 200 << 10
# these are for building programs as a whole
WHOLE = {"linux-api-headers", "xorgproto", "gcc", "clang", "llvm", "rust", "go", "cmake", "make", "binutils", "meson", "ninja", "perl", "ruby", "nodejs", "npm", "boost", "wayland-protocols", "vulkan-headers", "jdk-openjdk"}
# never wanted: manuals that are web pages, and what only pacman or systemd read
DROP = re.compile(r"usr/share/(doc|gtk-doc|info|devhelp|libalpm|bash-completion/completions/pacman|help/(?!C/|it/|de/|fr/|es/)|icons/HighContrast)/|usr/lib/(systemd/(user-generators|system-generators|system-sleep|system-shutdown|catalog|user-preset|system-preset)|initcpio|dracut|debug|sysctl\.d/50-default|kernel/install\.d)/|usr/lib/libexec/installed-tests/|usr/share/installed-tests/")
# needed besides what the package says
MORE = {"mariadb": ["sed"], "gcc": ["glibc-dev", "linux-api-headers"], "clang": ["glibc-dev", "gcc"], "rust": ["gcc"], "sddm": ["pambase"], "curl": ["ca-certificates"], "systemd-libs": ["libudev-zero"], "networkmanager": ["libnm"]}
# libraries a program is linked with and its package does not name (check_libs.py --each)
try:
    for _n, _v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"more-{ARCH}.json"))).items(): MORE[_n] = MORE.get(_n, []) + [x for x in _v if x not in MORE.get(_n, [])]
except OSError: pass
# or not at all: programs without which it works, large and wanted by few
LESS = {
    "glibc": {"linux-api-headers", "tzdata"}, "plasma-workspace": {"gettext", "xorg-xrdb-git"}, "ntfs-3g": set(), "sddm": {"xorg-server", "xorg-xauth"}, "glib2": {"libsysprof-capture"},
    "purpose": {"kaccounts-integration"}, "bash": set(), "krb5": {"lmdb"}, "gdbm": {"bash"}, "gmp": {"bash"}, "kinfocenter": {"clinfo", "dmidecode", "aha", "vulkan-tools", "mesa-utils", "wayland-utils", "xorg-xdpyinfo", "libva-utils"},
}

# FreeTNU has programs of its own for these, and only their libraries are used
LIBS_ONLY = {"polkit", "kmod"}

def fits(name): return name not in WHOLE and not name.startswith(("lib32-", "python-", "perl-", "xorg-font"))

# Built here (recipes/), though CachyOS may have one by the name
OWN_ONES = {"libudev-zero", "brlaser", "splix", "epson-inkjet-printer-escpr"}

class Port:
    """One package of CachyOS turned into one or two of ours."""
    def __init__(self, p, deps, old): self.p, self.deps, self.old = p, deps, old

    def files(self):
        out = []
        members, self.about = cachyos.members(cachyos.fetch_pkg(self.p))
        for m, data in members:
            name = re.sub(r"^\./", "", m.name).rstrip("/")
            if not name or DROP.match(name + "/" if m.isdir() else name): continue
            own = (m.uid, m.gid)
            f = {"path": name, "mode": m.mode & 0o7777, "own": own}
            if m.isdir(): f["type"] = "dir"
            elif m.issym(): f |= {"type": "symlink", "link": m.linkname, "mode": 0o777}
            elif m.islnk(): f |= {"type": "hardlink", "link": re.sub(r"^\./", "", m.linkname)}
            elif m.isfile(): f |= {"type": "file", "data": data, "caps": m.pax_headers.get(cachyos.CAPS, "")}
            else: continue
            out.append(f)
        return change(self.p.name, out)

def edit(files, path, *swaps):
    """Replace text in a file; what is not there any more must not go unnoticed."""
    for f in files:
        if f["path"] == path:
            for a, b in swaps:
                assert a in f["data"], f"{path}: {a!r} has moved"
                f["data"] = f["data"].replace(a, b)
            return
    raise SystemExit(f"{path} is no longer there")

def change(name, files):
    """What is different on FreeTNU."""
    if name in DROPINS:
        unit, text = DROPINS[name]
        files += [{"path": f"usr/lib/systemd/system/{unit}.service.d", "type": "dir", "mode": 0o755},
                  {"path": f"usr/lib/systemd/system/{unit}.service.d/freetnu.conf", "type": "file", "data": text.encode(), "mode": 0o644}]
    if name in LIBS_ONLY:
        files = [f for f in files if re.match(r"usr(/lib(/(lib[^/]+|pkgconfig(/.*)?|girepository-1.0(/.*)?))?|/include(/.*)?|/share(/(licenses|gir-1.0)(/.*)?)?)?$", f["path"])]
    if name == "glibc":
        # (/lib and /lib64 are /usr/lib on FreeTNU 0.8 as they are there)
        files = [f for f in files if not f["path"].startswith(("usr/lib/getconf", "usr/lib/audit"))]
    if name == "systemd-libs":
        # FreeTNU has no udevd: the libudev of systemd reports devices as
        # uninitialized then, and libinput would ignore every one of them.
        # libudev-zero does the same straight from sysfs
        files = [f for f in files if not f["path"].startswith("usr/lib/libudev.")]
    if name == "ca-certificates-utils":
        # the list is made here (ca-certificates-mozilla): no program has to run first
        files = [f for f in files if not f["path"].startswith("etc/ca-certificates/extracted/")]
    if name == "ca-certificates-mozilla":
        anchors = next(f["data"] for f in files if f["path"].endswith("mozilla.trust.p11-kit")).decode()
        pem = "".join(b.split("-----BEGIN CERTIFICATE-----")[1].join(["-----BEGIN CERTIFICATE-----", ""]).split("-----END CERTIFICATE-----")[0] + "-----END CERTIFICATE-----\n"
                      for b in anchors.split("[p11-kit-object-v1]") if "-----BEGIN CERTIFICATE-----" in b and "trusted: true" in b)
        assert pem.count("BEGIN") > 100, "the list of certificates looks different"
        files += [{"path": "etc/ca-certificates/extracted", "type": "dir", "mode": 0o755}, {"path": "etc/ca-certificates/extracted/tls-ca-bundle.pem", "type": "file", "data": pem.encode(), "mode": 0o644}]
    if name == "nginx":
        for f in files:
            if f["path"] == "usr/share/nginx/html/index.html": f["data"] = WELCOME.encode()
        # sites are files of their own, /etc/nginx/http.d/NAME.conf, as before 0.8
        conf = next(f for f in files if f["path"] == "etc/nginx/nginx.conf")
        text = conf["data"].decode()
        at = text.index("\n    server {")
        conf["data"] = (text[:at] + "\n    # one file for every site\n    include /etc/nginx/http.d/*.conf;\n}\n").encode()
        files += [{"path": "etc/nginx/http.d", "type": "dir", "mode": 0o755}, {"path": "etc/nginx/http.d/default.conf", "type": "file", "mode": 0o644, "data": NGINX_SITE.encode()}]
    if name == "cups":
        # administrators are the group wheel here
        for f in files:
            if f["path"] == "etc/cups/cups-files.conf": f["data"] = re.sub(rb"(?m)^SystemGroup .*$", b"SystemGroup wheel root", f["data"])
    if name == "avahi":
        # nothing is announced that has not been asked for
        files = [f for f in files if not f["path"].startswith("etc/avahi/services/")]
    if name == "pambase":
        # the passwords of /etc/shadow are in FreeTNU's own form: its program
        # compares them, and every other file in /etc/pam.d includes these
        check = ("auth     required pam_exec.so expose_authtok quiet /usr/libexec/tnu-checkpass\n"
                 "auth     optional pam_permit.so\n")
        rest = "account  required pam_permit.so\npassword required pam_deny.so\nsession  required pam_permit.so\n"
        login = ("account  required pam_permit.so\npassword required pam_deny.so\nsession  required pam_exec.so quiet /usr/libexec/tnu-session-dirs\n"
                 "session  required pam_env.so readenv=0 conffile=/etc/security/freetnu-session.conf\n")
        for f in files:
            n = f["path"].removeprefix("etc/pam.d/")
            if f["type"] == "file" and n in ("system-auth", "system-login", "system-local-login", "system-remote-login", "system-services"):
                f["data"] = ("#%PAM-1.0\n" + ("" if n == "system-services" else check) + (rest if n in ("system-auth", "system-services") else login)).encode()
    if name == "wireplumber":
        # with the voice of a Bluetooth headset at 16 kHz PipeWire does not name
        # the profile in use: the script stopped there with an error, and music
        # stayed in the quality of a call
        for f in files:
            if f["path"].endswith("scripts/device/autoswitch-bluetooth-profile.lua"): f["data"] = f["data"].replace(b'from: " .. cur_profile_name', b'from: " .. tostring (cur_profile_name)')
    return files

def port_one(job):
    try: return port_one_(job)
    finally:
        # (on a computer with little room)
        f = os.path.join(cachyos.CACHE, "pkg" + cachyos.OWN, job[0].file)
        if os.environ.get("UNIVERSE_DROP") and os.path.exists(f): os.remove(f)

def port_one_(job):
    """(in a process of its own) Fetch a package and write what becomes of it."""
    p, deps, old, dirs, names = job
    port = Port(p, deps, old)
    files = port.files()
    version = p.version + (f".{FIXED[p.name]}" if p.name in FIXED else "")
    meta = {"Package": p.name, "Version": version, "Type": "legacy", "Architecture": ARCH, "Section": section_of(p), "Depends": ", ".join(deps), "Replaces": ", ".join(old),
            "Description": p.desc, "Homepage": p.url, "License": p.license, "Origin": f"cachyos/{p.repo}/{p.origin}"}
    out = []
    size = lambda fs: sum(len(f.get("data", b"")) for f in fs)
    dev = [f for f in files if DEV.match(f["path"]) and f["type"] != "dir"] if fits(p.name) else []
    if p.name == "glibc" or dev and size(dev) >= DEV_LEAST and len(dev) < sum(f["type"] != "dir" for f in files):
        gone = {id(f) for f in dev}
        files = [f for f in files if id(f) not in gone and not (f["type"] == "dir" and DEV.match(f["path"] + "/"))]
        out.append((dict(meta, Package=p.name + "-dev", Section="devel", Depends=p.name + (", linux-api-headers" if p.name == "glibc" else ""), Replaces="musl-dev" if p.name == "glibc" else "", Description=p.desc + " (for building programs)"), dev))
    out.append((meta, files))
    r = []
    w = Writer()
    for m, fs in out: r.append((w.write(m, fs, dirs[m["Package"]]), port.about.get(".INSTALL", b"").decode(errors="replace")))
    return p.name, r

def wanted():
    """packages.list: name -> the names it had before"""
    out = {}
    for l in open(os.path.join(ROOT, "packages.list")):
        l = l.split("#")[0].strip()
        if not l: continue
        n, _, old = l.partition(":")
        if ARCH != "x86_64" and n.startswith("lib32-"): continue
        out[n.strip()] = old.split()
    return out

def also():
    """names.list: name -> old names only the index knows"""
    out = {}
    for l in open(os.path.join(ROOT, "names.list")):
        n, _, old = l.split("#")[0].partition(":")
        if old.strip(): out[n.strip()] = old.split()
    return out

class Writer:
    """Writes a .tpkg and says what the index has to know of it."""
    def write(self, meta, files, assets, scripts=None):
        """files: list of dicts {path, type: file|dir|symlink|hardlink, data, mode, link}"""
        buf = io.BytesIO()
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as t:
            def add(name, ty, data=b"", mode=0o644, link="", caps="", own=(0, 0)):
                ti = tarfile.TarInfo(name); ti.mtime = EPOCH; ti.uid, ti.gid = own; ti.uname = ti.gname = "" if any(own) else "root"; ti.mode = mode
                # (names that do not fit are written the GNU way; tpkg reads both)
                t.format = tarfile.USTAR_FORMAT
                ti.linkname = link if ty in ("symlink", "hardlink") else ""
                try: ti.tobuf(t.format)
                except ValueError: t.format = tarfile.GNU_FORMAT
                # (what the file may do whoever runs it: security.capability)
                if caps: t.format = tarfile.PAX_FORMAT; ti.pax_headers = {cachyos.CAPS: caps}
                if ty == "dir": ti.type = tarfile.DIRTYPE; t.addfile(ti); return
                if ty == "symlink": ti.type = tarfile.SYMTYPE; ti.linkname = link; t.addfile(ti); return
                if ty == "hardlink": ti.type = tarfile.LNKTYPE; ti.linkname = link; t.addfile(ti); return
                ti.size = len(data); t.addfile(ti, io.BytesIO(data))
            add("TPKG/", "dir", mode=0o755)
            add("TPKG/manifest", "file", stanza(meta).encode())
            for k, v in (scripts or {}).items(): add(f"TPKG/{k}", "file", v.encode() if isinstance(v, str) else v, 0o755)
            data_of = {}
            for f in files:
                path = "files/" + f["path"].lstrip("/")
                ty = f.get("type", "file")
                try:
                    if ty == "hardlink":
                        target = "files/" + f["link"].lstrip("/")
                        if target in data_of: add(path, "file", data_of[target][0], data_of[target][1])
                        continue
                    add(path + ("/" if ty == "dir" else ""), ty, f.get("data", b""), f.get("mode", 0o644), f.get("link", ""), f.get("caps", ""), f.get("own", (0, 0)))
                    if ty == "file": data_of[path] = (f.get("data", b""), f.get("mode", 0o644))
                except ValueError as e:
                    print(f"  warning: {meta['Package']}: skipping {path}: {e}")
        with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=6, mtime=EPOCH) as g:
            g.write(raw.getvalue())
        data = buf.getvalue()
        fn = asset_name(meta["Package"], meta["Version"])
        with open(os.path.join(assets, fn), "wb") as f: f.write(data)
        isize = sum(len(f.get("data", b"")) for f in files)
        meta = dict(meta)
        meta.setdefault("Installed-Size", str(isize // 1024 + 1))
        meta.update({"Size": str(len(data)), "SHA256": hashlib.sha256(data).hexdigest(), "Filename": f"{os.path.basename(assets)}/{fn}"})
        with open(os.path.join(assets, fn + ".meta"), "w") as f: f.write(repr(meta))
        return meta


class Builder:
    def __init__(self, out):
        self.out = out
        os.makedirs(os.path.join(out, RELEASE_TAG), exist_ok=True)
        self.index = {}
        # package -> release tag: the committed index first, then what was built here
        self.tag = {}
        dist = os.path.join(ROOT, "dists", SUITE, "Packages")
        if os.path.exists(dist):
            for block in open(dist).read().split("\n\n"):
                m = dict(l.split(": ", 1) for l in block.splitlines() if ": " in l)
                if "Package" in m and "/" in m.get("Filename", ""): self.tag[m["Package"]] = m["Filename"].split("/")[0]

    def tags(self):
        """The release directories that exist in out/, in order."""
        n, out = 1, []
        while os.path.isdir(os.path.join(self.out, tag_name(n))): out.append(tag_name(n)); n += 1
        return out

    def assets_of(self, name):
        """The directory of a package's release, chosen once."""
        if name not in self.tag:
            n = 1
            while sum(1 for t in self.tag.values() if t == tag_name(n)) >= PER_RELEASE: n += 1
            self.tag[name] = tag_name(n)
        d = os.path.join(self.out, self.tag[name])
        os.makedirs(d, exist_ok=True)
        return d

    def write_tpkg(self, meta, files, scripts=None):
        m = Writer().write(meta, files, self.assets_of(meta["Package"]), scripts)
        self.index[m["Package"]] = m
        return m

    # --------------------------------------------------------------- CachyOS
    def port(self, want, only=None, jobs=4):
        pkgs, prov = cachyos.load_index()
        deps = {}
        def needs(n):
            if n not in deps: deps[n] = [d for d in cachyos.direct_deps(n, pkgs, prov) if d not in LESS.get(n, ())] + [m for m in MORE.get(n, []) if m not in LESS.get(n, ())]
            return deps[n]
        todo, names = [n for n in want], []
        while todo:
            n = todo.pop(0)
            if n in names or n in OWN_ONES or n == "glibc-dev": continue
            if n not in pkgs:
                # (Arch Linux ARM has fewer; a name that is wrong on x86-64 is a mistake)
                if ARCH == "x86_64": sys.exit(f"{n}: CachyOS has no such package")
                print(f"{n}: not for {ARCH}"); continue
            names.append(n); todo += needs(n)
        if only: names = [n for n in names if n in only]
        work, more = [], also()
        for n in names:
            p = pkgs[n]
            version = p.version + (f".{FIXED[n]}" if n in FIXED else "")
            # made already, from the same package with the same needs?
            f = os.path.join(self.assets_of(n), asset_name(n, version) + ".meta")
            m = eval(open(f).read()) if os.path.exists(f) else self.known.get(n)
            # (or published already)
            if m is self.known.get(n) and m and m["Version"] == version and n + "-dev" in self.known: self.index[n + "-dev"] = self.known[n + "-dev"]
            if m and m["Version"] == version and m.get("Depends", "") == ", ".join(needs(n)) and [x for x in m.get("Replaces", "").split(", ") if x and x not in more.get(n, [])] == want.get(n, []): self.index[n] = m; continue
            work.append((p, needs(n), want.get(n, []), {x: self.assets_of(x) for x in (n, n + "-dev")}, None))
        # large ones first, or the last one is waited for alone
        work.sort(key=lambda w: -w[0].isize)
        print(f"{len(names)} packages of CachyOS, {len(work)} to do", flush=True)
        notes = {}
        with concurrent.futures.ProcessPoolExecutor(jobs) as ex:
            for i, (n, made) in enumerate(ex.map(port_one, work), 1):
                for m, script in made:
                    self.index[m["Package"]] = m
                    if "post_install" in script: notes[n] = script
                if i % 25 == 0 or i == len(work): print(f"[{i}/{len(work)}] {n}", flush=True)
        # -dev packages: those of the libraries a library is built on
        for n in names:
            d = self.index.get(n + "-dev")
            if d:
                more = [x + "-dev" for x in needs(n) if x + "-dev" in self.index]
                d["Depends"] = ", ".join(dict.fromkeys(d["Depends"].split(", ") + more))
        if notes: open(os.path.join(self.out, "scripts.txt"), "w").write("\n".join(f"=== {n}\n{s}" for n, s in sorted(notes.items())))

    def published(self):
        """The index people have: what did not change since is neither made nor
        uploaded again, and stays in its release."""
        p = os.path.join(ROOT, "dists", "glibc" + cachyos.OWN, "Packages")
        self.known = {}
        for block in open(p).read().split("\n\n") if os.path.exists(p) else []:
            m = dict(l.split(": ", 1) for l in block.splitlines() if ": " in l)
            if m: self.known[m["Package"]] = m; self.tag.setdefault(m["Package"], m["Filename"].split("/")[0])

    def adopt(self):
        """Packages made before that need no C library: firmware, static programs.
        Their files stay in the releases of dists/stable, the index names them there."""
        dist = os.path.join(ROOT, "dists", "stable" + cachyos.OWN, "Packages")
        for block in open(dist).read().split("\n\n"):
            m = dict(l.split(": ", 1) for l in block.splitlines() if ": " in l)
            if m.get("Package") in ADOPTED and m["Package"] not in self.index: self.index[m["Package"]] = m

    def merge(self, path):
        for block in open(path).read().split("\n\n"):
            m = dict(l.split(": ", 1) for l in block.splitlines() if ": " in l)
            if m.get("Origin", "").startswith("cachyos/"): self.index[m["Package"]] = m; self.tag[m["Package"]] = m["Filename"].split("/")[0]

    # --------------------------------------------------------------- recipes
    def recipes(self, only=None):
        rdir = os.path.join(ROOT, "recipes")
        for name in sorted(os.listdir(rdir)):
            path = os.path.join(rdir, name, "recipe.py")
            if not os.path.exists(path) or (only and name not in only): continue
            if ARCH != "x86_64" and name not in ARM: continue
            spec = importlib.util.spec_from_file_location(f"recipe_{name}", path)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            print(f"[recipe] {name}", flush=True)
            for pkg in mod.build(Ctx(os.path.join(rdir, name))):
                if pkg["meta"]["Architecture"] == "x86_64": pkg["meta"]["Architecture"] = ARCH
                self.write_tpkg(pkg["meta"], pkg["files"], pkg.get("scripts"))

    # --------------------------------------------------------------- index
    def finish(self, key_path):
        for n, old in also().items():
            if n in self.index:
                m = self.index[n] = dict(self.index[n])
                m["Replaces"] = ", ".join(dict.fromkeys([x for x in m.get("Replaces", "").split(", ") if x] + [x for x in old if x not in self.index]))
        text = "\n".join(stanza(self.index[k]) for k in sorted(self.index)).encode()
        open(os.path.join(self.out, "Packages"), "wb").write(text)
        if key_path is None:  # on a computer that has not the key (GitHub's): signed later
            print(f"index: {len(self.index)} packages, not signed")
            return
        if not os.path.exists(key_path):
            os.makedirs(os.path.dirname(key_path), exist_ok=True)
            seed, pub = ed25519.keypair()
            open(key_path, "w").write(seed.hex() + "\n"); os.chmod(key_path, 0o600)
            open(os.path.join(ROOT, "keys", "universev2.pub"), "w").write(pub.hex() + "\n")
            print(f"generated a new signing key: {key_path} (keep it secret, never commit it)")
        seed = bytes.fromhex(open(key_path).read().strip())
        sig = ed25519.sign(seed, text)
        assert ed25519.verify(ed25519.public(seed), text, sig)
        open(os.path.join(self.out, "Packages.sig"), "w").write(sig.hex() + "\n")
        dist = os.path.join(ROOT, "dists", SUITE)
        os.makedirs(dist, exist_ok=True)
        for f in ("Packages", "Packages.sig"): shutil.copyfile(os.path.join(self.out, f), os.path.join(dist, f))
        total = sum(int(m["Size"]) for m in self.index.values())
        print(f"index: {len(self.index)} packages, {total / 1048576:.1f} MiB of release assets, signed with {ed25519.public(seed).hex()[:16]}…")

class Ctx:
    """Helpers handed to recipes."""
    def __init__(self, recipe_dir):
        self.dir = recipe_dir
        self.cache = cachyos.CACHE
        self.freetnu = FREETNU
        self.userland = USERLAND_BIN
        self.arch = ARCH
    def read(self, p): return open(p, "rb").read()
    def userland_bin(self, name): return open(os.path.join(self.userland, name), "rb").read()
    def tree(self, src, dest):
        """All files below src, installed under dest."""
        out = []
        for base, dirs, files in os.walk(src):
            rel = os.path.relpath(base, src)
            d = dest if rel == "." else f"{dest}/{rel}"
            out.append({"path": d, "type": "dir", "mode": 0o755})
            for f in files:
                full = os.path.join(base, f); st = os.lstat(full)
                if os.path.islink(full): out.append({"path": f"{d}/{f}", "type": "symlink", "link": os.readlink(full)})
                else: out.append({"path": f"{d}/{f}", "data": open(full, "rb").read(), "mode": st.st_mode & 0o7777})
        return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma separated package/recipe names")
    ap.add_argument("--no-ports", action="store_true")
    ap.add_argument("--no-sign", action="store_true", help="write the index into out only")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--no-recipes", action="store_true")
    ap.add_argument("--merge", metavar="FILE", help="an index GitHub made (.github/workflows/convert.yml): its packages are in the releases")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--key", default=os.environ.get("UNIVERSE_KEY", os.path.join(ROOT, "keys", "universev2.key")))
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    if only and any(o.startswith("+") for o in only):
        # +NAME: with everything it needs
        pkgs, prov = cachyos.load_index()
        only = {n for o in only for n in (cachyos.closure([o[1:]], pkgs, prov) if o.startswith("+") else [o])}
    b = Builder(a.out)
    b.published()
    # keep packages built earlier in the index
    for t in b.tags():
        d = os.path.join(b.out, t)
        # (of two versions the one built last counts, not the last by name)
        for f in sorted(os.listdir(d), key=lambda f: (os.path.getmtime(os.path.join(d, f)), f)):
            if f.endswith(".meta"):
                m = eval(open(os.path.join(b.out, t, f)).read())
                # (a file left in another release's directory is not this package's)
                if b.tag.setdefault(m["Package"], t) == t: b.index[m["Package"]] = m
    if not a.no_ports: b.port(wanted(), only, a.jobs)
    if a.merge: b.merge(a.merge)
    if not a.no_recipes: b.recipes(only)
    b.adopt()
    b.finish(None if a.no_sign else a.key)

if __name__ == "__main__":
    main()
