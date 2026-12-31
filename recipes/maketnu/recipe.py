"""maketnu, the image builder (https://github.com/tnuproject/maketnu), from its
release archive."""
import hashlib, io, os, tarfile, urllib.request

VERSION = "1.0.1"
SHA256 = "65b12120d4243bdf033a98939dcfac962a743eb26173c21114a20cdc8c5f8f23"
URL = f"https://github.com/tnuproject/maketnu/archive/refs/tags/v{VERSION}.tar.gz"

def build(ctx):
    path = os.path.join(ctx.cache, "src", f"maketnu-{VERSION}.tar.gz")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; build-script)"}), timeout=60).read()
        open(path, "wb").write(data)
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != SHA256: os.remove(path); raise SystemExit("maketnu: checksum mismatch")
    files, dirs = [], {"usr/bin", "usr/share/maketnu", "usr/share/man/man8", "usr/share/doc/maketnu"}
    where = {"maketnu": "usr/bin/maketnu", "maketnu.8": "usr/share/man/man8/maketnu.8", "README.md": "usr/share/doc/maketnu/README.md", "LICENSE": "usr/share/doc/maketnu/LICENSE"}
    for t in tarfile.open(fileobj=io.BytesIO(raw)):
        rel = t.name.split("/", 1)[1] if "/" in t.name else ""
        if rel in where: files.append({"path": where[rel], "data": t_data(raw, t), "mode": 0o755 if rel == "maketnu" else 0o644})
        elif rel == "profiles" or rel.startswith("profiles/"):
            if t.isdir(): dirs.add("usr/share/maketnu/" + rel)
            else: files.append({"path": "usr/share/maketnu/" + rel, "data": t_data(raw, t), "mode": 0o644})
    return [{
        "meta": {"Package": "maketnu", "Version": VERSION + "-r0", "Type": "legacy", "Architecture": "all", "Section": "admin", "Depends": "libisoburn", "License": "BSD-2-Clause",
                 "Homepage": "https://github.com/tnuproject/maketnu", "Description": "Build your own bootable distribution (ISO image) from FreeTNU"},
        "files": [{"path": d, "type": "dir", "mode": 0o755} for d in sorted(dirs)] + files,
    }]

def t_data(raw, t):
    with tarfile.open(fileobj=io.BytesIO(raw)) as a: return a.extractfile(t).read()
