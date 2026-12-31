"""darling: runs macOS command line programs (and some with windows). The
project's own packages for Ubuntu 24.04, as they are: glibc programs, which
find their loader and libraries through glibc-runtime. `darling shell` needs
the process namespaces and overlay file systems of FreeTNU 0.5.1.1."""
import hashlib, io, os, subprocess, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import ubuntu

VERSION = "0.1.20260609"
URL = "https://github.com/darlinghq/darling/releases/download/v0.1.20260608/debs_20260608.zip"
SHA256 = "27469ef3932da2e91dd7fb34b70e3628a3e54b7af9fb5480051f44af35eca1fd"

def build(ctx):
    p = os.path.join(ctx.cache, "src", f"darling-{VERSION}.zip")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", "-o", p + ".part", URL], check=True); os.replace(p + ".part", p)
    if hashlib.sha256(open(p, "rb").read()).hexdigest() != SHA256: raise SystemExit("darling: checksum mismatch")
    files = {}
    with zipfile.ZipFile(p) as z, tempfile.TemporaryDirectory() as tmp:
        for n in sorted(x for x in z.namelist() if x.endswith(".deb")):
            deb = os.path.join(tmp, "x.deb")
            open(deb, "wb").write(z.read(n))
            for m, data in ubuntu.members(deb):
                q = m.name.lstrip("./").rstrip("/")
                if not q or ".." in q.split("/") or q.startswith(("usr/share/lintian", "usr/share/man")): continue
                if m.isdir(): files.setdefault(q, {"path": q, "type": "dir", "mode": 0o755})
                elif m.issym(): files[q] = {"path": q, "type": "symlink", "link": m.linkname}
                elif m.islnk(): files[q] = {**files[m.linkname.lstrip("./")], "path": q}
                elif m.isfile(): files[q] = {"path": q, "data": data, "mode": m.mode & 0o777}
    # (mounts, and starts its server as root; it drops to the user for the rest)
    files["usr/bin/darling"]["mode"] = 0o4755
    return [{"meta": {"Package": "darling", "Version": VERSION + "-r0", "Type": "legacy", "Architecture": "x86_64", "Section": "emulators", "Depends": "glibc-runtime, xdg-user-dirs",
                      "License": "GPL-3.0-only and others", "Homepage": "https://www.darlinghq.org", "Description": "Runs macOS programs: `darling shell`"},
             "files": [files[k] for k in sorted(files)]}]
