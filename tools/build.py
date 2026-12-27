#!/usr/bin/env python3
"""universev2 repository builder.

    tools/build.py [--only pkg,...] [--no-alpine] [--out DIR]

* ports every Alpine Linux package listed in packages.list (plus its whole
  dependency closure) to .tpkg: FreeTNU runs unmodified musl/Linux
  binaries through its Linux-compatible syscall ABI;
* builds the native recipes in recipes/<name>/recipe.py;
* writes the package index (Packages), signs it with Ed25519 (Packages.sig)
  and copies both to dists/stable/ (committed to git), while the .tpkg files
  go to out/<release-tag>/ to be uploaded as GitHub Release assets.

UNIVERSE_ARCH=aarch64 does all this for 64-bit ARM: packages-aarch64.list,
out-aarch64/, dists/stable-aarch64/, the releases stable-aarch64*, and of the
recipes those that are for every computer (ARM below).
"""
import argparse, gzip, hashlib, importlib.util, io, os, re, shutil, sys, tarfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import alpine, ed25519

ARCH = alpine.ARCH
RELEASE_TAG = f"stable-{ARCH}"
# GitHub allows 1000 assets in a release: the packages are spread over the
# releases stable-x86_64, stable-x86_64-2, ... A package stays in the release
# the committed index names (its Filename starts with the tag, which is all
# tpkg needs); a new one goes to the first release with room. The margin is
# for the old versions that are still there while an update is uploaded.
PER_RELEASE = 960
SUITE = "stable" + alpine.OWN
OUT = os.path.join(ROOT, "out" + alpine.OWN)
ARM = {"appimage", "bsd-firmware", "bt-firmware", "freetnu-samples", "glibc-runtime", "iwx-firmware", "localdns", "maketnu", "tuxjail", "wifi-firmware"}
EPOCH = int(os.environ.get("SOURCE_DATE_EPOCH", "1765065600"))
FREETNU = os.path.abspath(os.path.join(ROOT, ".."))
USERLAND_BIN = os.environ.get("FREETNU_USERLAND", os.path.join(FREETNU, f"userland/target/{ARCH}-unknown-none/release"))

# Alpine packages changed by port_alpine: number of our change
FIXED = {"linux-pam": 1, "nginx": 1, "plasma-pa": 1, "wireplumber": 1, "cups": 1, "avahi": 1, "sane-backend-gphoto2": 1, "bluedevil": 1, **{n: 1 for n in alpine.PARTS}}

def asset_name(name, version):
    """GitHub rewrites unusual characters in asset names: keep them safe."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", f"{name}_{version}_{ARCH}.tpkg")

def tag_name(n):
    return RELEASE_TAG if n == 1 else f"{RELEASE_TAG}-{n}"

def section_of(p):
    o = (p.origin or p.name).lower()
    if p.name.endswith("-doc"): return "doc"
    if p.name.endswith("-dev"): return "devel"
    if o.startswith(("xorg", "xf86", "lib x", "mesa", "libx", "xcb", "font-", "xkeyboard", "pixman")): return "x11"
    if o.startswith(("python", "py3-")): return "python"
    if o in ("gcc", "binutils", "musl", "make", "cmake", "clang", "llvm", "git", "pkgconf"): return "devel"
    if p.name.endswith("-libs") or p.name.startswith("lib"): return "libs"
    return "universe/" + p.repo

def stanza(m):
    return "".join(f"{k}: {v}\n" for k, v in m.items() if v not in (None, ""))

# Server daemons: a bootd unit (disabled until `bootctl enable NAME`) and a
# start script that keeps the daemon in the foreground, plus the system user
# Alpine's pre-install would create (uids 130+: 101/102 are messagebus and
# sddm in the base system). name: (unit, user, uid, home, script)
SERVICES = {
    # (who is in the group `docker` can do what root can)
    "docker-engine": ("docker", None, 0, None,
                      "grep -q '^docker:' /etc/group || echo 'docker:x:149:' >> /etc/group\nmkdir -p /var/lib/docker /run/docker\nexec /usr/bin/dockerd\n"),
    "nginx": ("nginx", "nginx", 130, "/var/lib/nginx",
              "mkdir -p /run/nginx /var/lib/nginx/tmp /var/log/nginx\nchown nginx /var/lib/nginx/tmp\nexec /usr/sbin/nginx -g 'daemon off;'\n"),
    "apache2": ("apache2", "apache", 131, "/var/www",
                "mkdir -p /run/apache2 /var/log/apache2\nexec /usr/sbin/httpd -DFOREGROUND\n"),
    "lighttpd": ("lighttpd", "lighttpd", 132, "/var/www/localhost",
                 "mkdir -p /run/lighttpd /var/log/lighttpd\nchown lighttpd /var/log/lighttpd\nexec /usr/sbin/lighttpd -D -f /etc/lighttpd/lighttpd.conf\n"),
    "caddy": ("caddy", "caddy", 133, "/var/lib/caddy",
              "mkdir -p /var/lib/caddy\nexec /usr/sbin/caddy run --config /etc/caddy/Caddyfile --adapter caddyfile\n"),
    "haproxy": ("haproxy", "haproxy", 134, "/var/lib/haproxy",
                "mkdir -p /run/haproxy /var/lib/haproxy\nexec /usr/sbin/haproxy -W -db -f /etc/haproxy/haproxy.cfg\n"),
    "php83-fpm": ("php-fpm83", "nobody", 0, "",
                  "mkdir -p /run/php-fpm83 /var/log/php83\nexec /usr/sbin/php-fpm83 -F\n"),
    "openssh-server": ("sshd", "sshd", 22, "/var/empty",
                       "mkdir -p /var/empty /run/sshd\ntest -e /etc/ssh/ssh_host_ed25519_key || /usr/bin/ssh-keygen -A\nexec /usr/sbin/sshd -D -e\n"),
    "mariadb": ("mariadb", "mysql", 135, "/var/lib/mysql",
                "mkdir -p /run/mysqld /var/lib/mysql\nchown mysql /run/mysqld /var/lib/mysql\n"
                "test -d /var/lib/mysql/mysql || /usr/bin/mariadb-install-db --user=mysql --datadir=/var/lib/mysql --skip-test-db\n"
                "exec /usr/bin/mariadbd --user=mysql --datadir=/var/lib/mysql\n"),
    "postgresql17": ("postgresql", "postgres", 70, "/var/lib/postgresql",
                     "mkdir -p /run/postgresql /var/lib/postgresql/17\nchown postgres /run/postgresql /var/lib/postgresql /var/lib/postgresql/17\n"
                     "test -f /var/lib/postgresql/17/data/PG_VERSION || su postgres -c '/usr/bin/initdb -D /var/lib/postgresql/17/data'\n"
                     "exec su postgres -c '/usr/bin/postgres -D /var/lib/postgresql/17/data'\n"),
    "redis": ("redis", "redis", 136, "/var/lib/redis",
              "mkdir -p /var/lib/redis /run/redis\nchown redis /var/lib/redis /run/redis\nexec /usr/bin/redis-server /etc/redis.conf --daemonize no --dir /var/lib/redis\n"),
    "memcached": ("memcached", "memcached", 137, "/dev/null", "exec /usr/bin/memcached -u memcached\n"),
    "dnsmasq": ("dnsmasq", "dnsmasq", 138, "/dev/null", "exec /usr/sbin/dnsmasq -k\n"),
    "unbound": ("unbound", "unbound", 139, "/etc/unbound", "exec /usr/sbin/unbound -d\n"),
    "vsftpd": ("vsftpd", "ftp", 140, "/var/lib/ftp", "mkdir -p /var/lib/ftp /var/empty\nexec /usr/sbin/vsftpd /etc/vsftpd/vsftpd.conf\n"),
    "samba-server": ("smbd", "nobody", 0, "", "mkdir -p /run/samba /var/log/samba\nexec /usr/sbin/smbd -F --no-process-group\n"),
    "mosquitto": ("mosquitto", "mosquitto", 141, "/var/empty", "exec /usr/sbin/mosquitto -c /etc/mosquitto/mosquitto.conf\n"),
    "squid": ("squid", "squid", 142, "/var/cache/squid",
              "mkdir -p /var/cache/squid /var/log/squid /run/squid\nchown squid /var/cache/squid /var/log/squid /run/squid\nexec /usr/sbin/squid -N -f /etc/squid/squid.conf\n"),
    # (150 also for scans over the network; who may set up printers: SystemGroup below)
    "cups": ("cupsd", "lp", 150, "/var/spool/cups",
             "mkdir -p /run/cups/certs /var/spool/cups/tmp /var/cache/cups /var/log/cups\nchown root:lp /run/cups /var/spool/cups /var/spool/cups/tmp /var/cache/cups /var/log/cups\n"
             "chmod 1770 /var/spool/cups/tmp\nexec /usr/sbin/cupsd -f\n"),
    "avahi": ("avahi", "avahi", 152, "/run/avahi-daemon", "mkdir -p /run/avahi-daemon\nchown avahi:avahi /run/avahi-daemon\nexec /usr/sbin/avahi-daemon\n"),
    "cronie": ("crond", "", 0, "", "exec /usr/sbin/crond -n\n"),
    "prometheus-node-exporter": ("node-exporter", "prometheus", 143, "/var/lib/prometheus",
                                 "exec /usr/bin/node_exporter\n"),
}

NGINX_DEFAULT = """# FreeTNU: the default site serves /var/www/localhost/htdocs
server {
	listen 80 default_server;
	listen [::]:80 default_server;
	root /var/www/localhost/htdocs;
	index index.html index.htm;
	location / {
		try_files $uri $uri/ =404;
	}
}
"""
WELCOME = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Welcome to FreeTNU</title></head>
<body style="font-family: sans-serif; max-width: 40em; margin: 4em auto">
<h1>It works!</h1>
<p>This web server runs on <b>FreeTNU</b>. Its pages are in <code>/var/www/localhost/htdocs</code>;
the configuration is in <code>/etc/nginx</code> (nginx) or <code>/etc/apache2</code> (Apache).</p>
</body></html>
"""

def service_files(name):
    """bootd unit + start script for a server package (see SERVICES)"""
    sv = SERVICES.get(name)
    if not sv: return []
    unit, user, uid, home, script = sv
    extra = []
    if name == "nginx":
        extra = [{"path": "var/www/localhost/htdocs", "type": "dir", "mode": 0o755},
                 {"path": "var/www/localhost/htdocs/index.html", "type": "file", "data": WELCOME.encode(), "mode": 0o644}]
    text = (f"[Service]\nDescription={unit} ({name})\nType=simple\nRestart=on-failure\n"
            f"Exec=/bin/tsh /usr/libexec/freetnu/svc/{unit}\n"
            # a server installed from the repository starts only when asked:
            # sudo bootctl enable {unit}; sudo bootctl start {unit}
            "Enabled=no\n")
    return [
        {"path": "etc/bootd/services", "type": "dir", "mode": 0o755},
        {"path": f"etc/bootd/services/65-{unit}.service", "type": "file", "data": text.encode(), "mode": 0o644},
        {"path": "usr/libexec/freetnu/svc", "type": "dir", "mode": 0o755},
        {"path": f"usr/libexec/freetnu/svc/{unit}", "type": "file", "mode": 0o755,
         "data": f"#!/bin/tsh\n# bootd start script for {unit} (FreeTNU): stays in the foreground\n{script}".encode()},
    ] + extra

def adduser_script(name):
    """the daemon's system user and group, if the package needs one"""
    sv = SERVICES.get(name)
    if not sv or not sv[2]: return ""
    _, user, uid, home, _ = sv
    # postgres runs its commands through su -c, which needs a real shell
    shell = "/bin/sh" if user == "postgres" else "/bin/false"
    return (f"grep -q '^{user}:' /etc/group || echo '{user}:x:{uid}:' >> /etc/group\n"
            f"grep -q '^{user}:' /etc/passwd || echo '{user}:x:{uid}:{uid}:{user}:{home}:{shell}' >> /etc/passwd\n"
            f"grep -q '^{user}:' /etc/shadow || echo '{user}:!:0:0:99999:7:::' >> /etc/shadow\n")

def postinst_of(name):
    """Install scripts for ported packages whose Alpine .post-install does
    something tpkg must repeat (run by /bin/tsh after unpacking)."""
    # the default site, unless there is any (Alpine's own post-install does this)
    site = "ls /etc/nginx/http.d/*.conf >/dev/null 2>&1 || cp /usr/share/nginx/http-default_server.conf /etc/nginx/http.d/default.conf\n" if name == "nginx" else ""
    if adduser_script(name):
        return {"postinst": adduser_script(name) + site + f"echo 'To start it: sudo bootctl enable {SERVICES[name][0]} && sudo bootctl start {SERVICES[name][0]}'\n"}
    if name in SERVICES:
        return {"postinst": f"echo 'To start it: sudo bootctl enable {SERVICES[name][0]} && sudo bootctl start {SERVICES[name][0]}'\n"}
    m = re.fullmatch(r"openjdk(\d+)-jre-headless", name)
    if m:
        v = m.group(1)
        # /usr/bin/java (java-common) points into /usr/lib/jvm/default-jvm:
        # the newest JDK installed becomes the default
        # (newest wins: 25 replaces an older default, older ones only fill a gap)
        if int(v) >= 25:
            return {"postinst": f"rm -f /usr/lib/jvm/default-jvm\nln -s java-{v}-openjdk /usr/lib/jvm/default-jvm\n"}
        return {"postinst": f"test -e /usr/lib/jvm/default-jvm || ln -s java-{v}-openjdk /usr/lib/jvm/default-jvm\n"}
    return None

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
        """files: list of dicts {path, type: file|dir|symlink|hardlink, data, mode, link}"""
        buf = io.BytesIO()
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as t:
            def add(name, ty, data=b"", mode=0o644, link="", caps=""):
                ti = tarfile.TarInfo(name); ti.mtime = EPOCH; ti.uid = ti.gid = 0; ti.uname = ti.gname = "root"; ti.mode = mode
                # (names that do not fit are written the GNU way; tpkg reads both)
                t.format = tarfile.USTAR_FORMAT
                ti.linkname = link if ty in ("symlink", "hardlink") else ""
                try: ti.tobuf(t.format)
                except ValueError: t.format = tarfile.GNU_FORMAT
                # (what the file may do whoever runs it: security.capability)
                if caps: t.format = tarfile.PAX_FORMAT; ti.pax_headers = {alpine.CAPS: caps}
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
                    add(path + ("/" if ty == "dir" else ""), ty, f.get("data", b""), f.get("mode", 0o644), f.get("link", ""), f.get("caps", ""))
                    if ty == "file": data_of[path] = (f.get("data", b""), f.get("mode", 0o644))
                except ValueError as e:
                    print(f"  warning: {meta['Package']}: skipping {path}: {e}")
        with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=6, mtime=EPOCH) as g:
            g.write(raw.getvalue())
        data = buf.getvalue()
        fn = asset_name(meta["Package"], meta["Version"])
        assets = self.assets_of(meta["Package"])
        with open(os.path.join(assets, fn), "wb") as f: f.write(data)
        isize = sum(len(f.get("data", b"")) for f in files)
        meta = dict(meta)
        meta.setdefault("Installed-Size", str(isize // 1024 + 1))
        meta.update({"Size": str(len(data)), "SHA256": hashlib.sha256(data).hexdigest(), "Filename": f"{os.path.basename(assets)}/{fn}"})
        self.index[meta["Package"]] = meta
        with open(os.path.join(assets, fn + ".meta"), "w") as f: f.write(repr(meta))
        return meta

    # --------------------------------------------------------------- Alpine
    def port_alpine(self, roots, only=None):
        pkgs, prov = alpine.load_index()
        roots = alpine.backport(roots, pkgs, prov)
        names = alpine.closure(roots, pkgs, prov)
        if only: names = [n for n in names if n in only]
        total = len(names)
        for i, n in enumerate(names, 1):
            p = pkgs[n]
            # our own change to an Alpine package needs a version of its own, or
            # systems that have it never see it
            version = p.version + (f".{FIXED[n]}" if n in FIXED else "")
            fn = asset_name(n, version)
            deps = [d for d in alpine.direct_deps(n, pkgs, prov)]
            assets = self.assets_of(n)
            if os.path.exists(os.path.join(assets, fn)) and os.path.exists(os.path.join(assets, fn + ".meta")):
                m = eval(open(os.path.join(assets, fn + ".meta")).read())
                # rebuilt when the dependency mapping changed (alpine.REPLACE)
                if m.get("Depends", "") == ", ".join(deps):
                    self.index[n] = m
                    continue
            print(f"[{i}/{total}] {n} {p.version}", flush=True)
            apk = alpine.fetch_apk(p)
            members, ctrl = alpine.apk_members(apk)
            files = []
            for m, data in members:
                name = m.name.lstrip("./")
                if not name: continue
                if m.isdir(): files.append({"path": name, "type": "dir", "mode": m.mode & 0o7777})
                elif m.issym(): files.append({"path": name, "type": "symlink", "link": m.linkname, "mode": 0o777})
                elif m.islnk(): files.append({"path": name, "type": "hardlink", "link": m.linkname.lstrip("./")})
                elif m.isfile(): files.append({"path": name, "type": "file", "data": data, "mode": m.mode & 0o7777, "caps": m.pax_headers.get(alpine.CAPS, "")})
            meta = {
                "Package": n, "Version": version, "Type": "legacy", "Architecture": ARCH, "Section": section_of(p),
                "Depends": ", ".join(deps), "Description": p.desc, "Homepage": p.url, "License": p.license,
                "Origin": f"alpine/{p.branch}/{p.repo}/{p.origin or n}",
            }
            if n == "linux-pam":
                # Alpine: setgid shadow, and /etc/shadow readable by that group. Here
                # /etc/shadow is root's alone. Without this no program of an
                # ordinary user can check a password (the KDE screen locker)
                for f in files:
                    if f["path"] == "sbin/unix_chkpwd": f["mode"] = 0o4755
            if n == "nginx":
                # Alpine's default site answers 404 to everything: serve a welcome page
                for f in files:
                    if f["path"] == "usr/share/nginx/http-default_server.conf": f["data"] = NGINX_DEFAULT.encode(); break
                else: raise SystemExit("nginx: the default site has moved")
            if n == "wireplumber":
                # with the voice of a Bluetooth headset at 16 kHz PipeWire does not
                # name the profile in use: the script stopped there with an error,
                # and music stayed in the quality of a call
                for f in files:
                    if f["path"].endswith("scripts/device/autoswitch-bluetooth-profile.lua"):
                        was, now = b'from: " .. cur_profile_name', b'from: " .. tostring (cur_profile_name)'
                        assert f["data"].count(was) == 2; f["data"] = f["data"].replace(was, now)
            if n == "cups":
                # administrators are the group wheel here
                for f in files:
                    if f["path"] == "etc/cups/cups-files.conf": f["data"] = re.sub(rb"(?m)^SystemGroup .*$", b"SystemGroup wheel root", f["data"])
                    if f["path"] == "etc/cups/cupsd.conf": f["data"] = re.sub(rb"(?m)^IdleExitTimeout.*\n", b"", f["data"])
            if n == "sane-backend-gphoto2":
                # digital cameras of old on a serial port, off until wanted: every search for scanners complained
                for f in files:
                    if f["path"] == "etc/sane.d/dll.d/gphoto2": f["data"] = b"# gphoto2\n"
            if n == "avahi":
                # nothing is announced that has not been asked for (Alpine: ssh)
                files = [f for f in files if not f["path"].endswith("ssh.service")]
            files += service_files(n)
            self.write_tpkg(meta, files, postinst_of(n))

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
        text = "\n".join(stanza(self.index[k]) for k in sorted(self.index)).encode()
        open(os.path.join(self.out, "Packages"), "wb").write(text)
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

ALPINE_TAG = alpine.ALPINE

class Ctx:
    """Helpers handed to recipes."""
    def __init__(self, recipe_dir):
        self.dir = recipe_dir
        self.cache = os.path.join(ROOT, ".cache")
        self.freetnu = FREETNU
        self.userland = USERLAND_BIN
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
    ap.add_argument("--no-alpine", action="store_true")
    ap.add_argument("--no-recipes", action="store_true")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--key", default=os.environ.get("UNIVERSE_KEY", os.path.join(ROOT, "keys", "universev2.key")))
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    b = Builder(a.out)
    # keep packages built earlier in the index
    for t in b.tags():
        d = os.path.join(b.out, t)
        # (of two versions the one built last counts, not the last by name)
        for f in sorted(os.listdir(d), key=lambda f: (os.path.getmtime(os.path.join(d, f)), f)):
            if f.endswith(".meta"):
                m = eval(open(os.path.join(b.out, t, f)).read())
                # (a file left in another release's directory is not this package's)
                if b.tag.setdefault(m["Package"], t) == t: b.index[m["Package"]] = m
    if not a.no_alpine:
        roots = [l.split("#")[0].strip() for l in open(os.path.join(ROOT, f"packages{alpine.OWN}.list"))]
        b.port_alpine([r for r in roots if r], only)
    if not a.no_recipes: b.recipes(only)
    b.finish(a.key)

if __name__ == "__main__":
    main()
