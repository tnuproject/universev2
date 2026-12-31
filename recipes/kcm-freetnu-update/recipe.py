"""System Settings' "System Update" page (KCM): src/ compiled by
.github/workflows/kcm.yml and published as a release of this repository; here
it is pinned by SHA-256. The service behind it is tnu-updated of the base
system. For a new build: raise REL in `version`, push to the branch kcm, and
put the SHA-256 of the release here."""
import hashlib, io, os, re, tarfile, urllib.request

SHA256 = "7f16e40a1a2a1b40650e34b144f1363f1e44e5d8c0eb83f287c28f23af33e483"


def build(ctx):
    v = dict(re.findall(r"(\w+)=(\S+)", open(os.path.join(os.path.dirname(__file__), "version")).read()))
    tag = f"kcm-freetnu-update-{v['VER']}-r{v['REL']}"
    cache = os.path.join(os.path.dirname(__file__), "../../.cache/kcm", tag + ".tar.gz")
    data = open(cache, "rb").read() if os.path.exists(cache) else b""
    if hashlib.sha256(data).hexdigest() != SHA256:
        req = urllib.request.Request(f"https://github.com/tnuproject/universev2/releases/download/{tag}/{tag}-x86_64.tar.gz", headers={"User-Agent": "Mozilla/5.0 (compatible; build-script)"})
        data = urllib.request.urlopen(req, timeout=120).read()
        if hashlib.sha256(data).hexdigest() != SHA256: raise SystemExit("kcm-freetnu-update: the SHA-256 does not match")
        os.makedirs(os.path.dirname(cache), exist_ok=True); open(cache, "wb").write(data)
    files = []
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t:
            p = m.name.removeprefix("./").rstrip("/")
            if not p or p == ".": continue
            if m.isdir(): files.append({"path": p, "type": "dir", "mode": 0o755})
            elif m.isreg(): files.append({"path": p, "data": t.extractfile(m).read(), "mode": m.mode & 0o755})
    return [{"meta": {"Package": "kcm-freetnu-update", "Version": f"{v['VER']}-{v['REL']}", "Type": "legacy", "Architecture": "x86_64", "Section": "kde", "License": "BSD-2-Clause",
                      "Homepage": "https://github.com/tnuproject/universev2", "Depends": "kcmutils, systemsettings", "Description": "FreeTNU system updates in KDE's System Settings"}, "files": files}]
