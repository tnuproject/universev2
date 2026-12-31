"""Ubuntu package index reader, dependency resolver and unpacker, for the glibc
runtime (recipes/glibc-runtime). Every .deb is checked against the SHA-256 of
the index; the recipe pins the exact set in its LOCK file."""
import hashlib, io, lzma, os, re, subprocess, sys, tarfile, threading, urllib.request

ARM = os.environ.get("UNIVERSE_ARCH") == "aarch64"   # (64-bit ARM has an archive of its own)
MIRROR = os.environ.get("UBUNTU_MIRROR", "https://ports.ubuntu.com/ubuntu-ports" if ARM else "http://archive.ubuntu.com/ubuntu").replace("http://archive.ubuntu.com", "https://archive.ubuntu.com")
SUITES = ["noble-updates", "noble-security", "noble"]
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("UNIVERSE_CACHE", os.path.join(HERE, "..", ".cache"))

def get(url, dst):
    if os.path.exists(dst): return dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    # (a name of its own: two recipes may want the same file at once)
    part = f"{dst}.{os.getpid()}-{threading.get_ident()}.part"
    # (the archive keeps the newest version only; Launchpad has every one that ever was)
    for u in [url] + (["https://launchpad.net/ubuntu/+archive/primary/+files/" + os.path.basename(url)] if url.endswith(".deb") else []):
        r = subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", "-o", part, u])
        if r.returncode == 0 and os.path.exists(part) and os.path.getsize(part): os.replace(part, dst); return dst
    sys.exit(f"{url}: not there")

def index(arch="arm64" if ARM else "amd64"):
    """(name -> fields, virtual name -> [names]); the first suite wins."""
    pk, prov = {}, {}
    for s in SUITES:
        for comp in ("main", "universe"):
            f = get(f"{MIRROR}/dists/{s}/{comp}/binary-{arch}/Packages.xz", os.path.join(CACHE, "ubuntu", f"{s}-{comp}-{arch}.xz"))
            for b in lzma.open(f, "rt", encoding="utf-8").read().split("\n\n"):
                m = dict(re.findall(r"^([A-Za-z0-9-]+): (.*)$", b, re.M))
                n = m.get("Package")
                if not n or n in pk: continue
                pk[n] = m
                for p in m.get("Provides", "").split(","):
                    if p.strip(): prov.setdefault(p.split("(")[0].strip().split(":")[0], []).append(n)
    return pk, prov

def closure(roots, pk, prov, skip=()):
    out, todo = {}, list(roots)
    while todo:
        n = todo.pop(0)
        if n not in pk:
            if n not in prov: raise SystemExit(f"ubuntu: no package {n}")
            if any(p in out for p in prov[n]): continue
            n = prov[n][0]
        if n in out or n in skip: continue
        out[n] = pk[n]
        for d in (pk[n].get("Depends", "") + "," + pk[n].get("Pre-Depends", "")).split(","):
            alts = [a.split("(")[0].strip().split(":")[0] for a in d.split("|") if a.strip()]
            if not alts or any(a in out or a in skip for a in alts): continue
            a = next((a for a in alts if a in pk), None) or next((a for a in alts if a in prov), None)
            if a: todo.append(a)
    return out

def members(deb):
    """The files of a .deb: [(TarInfo, data)]."""
    b, i = open(deb, "rb").read(), 8
    while i < len(b):
        name, size = b[i:i + 16].decode().strip().rstrip("/"), int(b[i + 48:i + 58])
        d = b[i + 60:i + 60 + size]; i += 60 + size + (size & 1)
        if not name.startswith("data.tar"): continue
        if name.endswith(".zst"): d = subprocess.run(["zstd", "-dc"], input=d, stdout=subprocess.PIPE, check=True).stdout
        elif name.endswith(".xz"): d = lzma.decompress(d)
        with tarfile.open(fileobj=io.BytesIO(d)) as t: return [(m, t.extractfile(m).read() if m.isfile() else b"") for m in t]
    raise SystemExit(f"{deb}: no data")

def fetch(filename, sha):
    p = get(f"{MIRROR}/{filename}", os.path.join(CACHE, "ubuntu", "deb", os.path.basename(filename)))
    if hashlib.sha256(open(p, "rb").read()).hexdigest() != sha: os.remove(p); raise SystemExit(f"checksum mismatch: {filename}")
    return p
