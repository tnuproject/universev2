#!/usr/bin/env python3
"""Does every program of a set of packages find its libraries in that set?

  check_libs.py INDEX PACKAGE...     the packages and all they depend on

Prints the libraries (DT_NEEDED) nobody in the set has, with who wants them.
"""
import concurrent.futures, gzip, io, os, struct, sys, tarfile
from compression import zstd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def index(path):
    out = {}
    for block in open(path, encoding="utf-8").read().split("\n\n"):
        d = dict(l.split(": ", 1) for l in block.splitlines() if ": " in l)
        if "Package" in d:
            out[d["Package"]] = d
    return out


def needed(b):
    """(soname, [needed]) of an ELF file, or None."""
    if b[:4] != b"\x7fELF" or b[4] != 2:
        return None
    phoff, = struct.unpack_from("<Q", b, 32)
    phsize, phnum = struct.unpack_from("<HH", b, 54)
    load, dyn = [], None
    for i in range(phnum):
        t, _, off, va, _, fsz = struct.unpack_from("<IIQQQQ", b, phoff + i * phsize)
        if t == 1: load.append((va, off, fsz))
        if t == 2: dyn = (off, fsz)
    if not dyn:
        return None
    at = lambda v: next((v - va + off for va, off, fsz in load if va <= v < va + fsz), None)
    tags = [struct.unpack_from("<qQ", b, o) for o in range(dyn[0], dyn[0] + dyn[1], 16)]
    st = at(next((v for t, v in tags if t == 5), 0))
    if st is None:
        return None
    s = lambda v: b[st + v:b.index(b"\0", st + v)].decode()
    return next((s(v) for t, v in tags if t == 14), ""), [s(v) for t, v in tags if t == 1]


def scan(path):
    libs, wants = set(), {}
    with open(path, "rb") as f:
        raw = f.read()
    raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else zstd.decompress(raw)
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        for m in t:
            n = m.name.lstrip("./")
            if ".so" in n: libs.add(os.path.basename(n))
            if not m.isfile() or m.size < 64: continue
            f = t.extractfile(m)
            if f.read(4) != b"\x7fELF": continue
            f.seek(0)
            r = needed(f.read())
            if r:
                if r[0] and ".so" in n: libs.add(r[0])
                for w in r[1]: wants.setdefault(w, n)
    return libs, wants


def main():
    pk = index(sys.argv[1])
    old = {o: n for n, p in pk.items() for o in p.get("Replaces", "").replace(",", " ").split()}
    todo, have, gone = list(sys.argv[2:]) or list(pk), set(), set()
    while todo:
        n = todo.pop()
        n = n if n in pk else old.get(n, n)
        if n in have: continue
        if n not in pk: gone.add(n); continue
        have.add(n)
        todo += [d.split("=")[0].split(">")[0].split("<")[0].strip() for d in pk[n].get("Depends", "").replace(",", " ").split()]
    if gone: print("not in the index:", *sorted(gone))
    base = os.path.dirname(sys.argv[1])
    files = {n: os.path.join(base, pk[n]["Filename"]) for n in have}
    lost = [n for n, f in files.items() if not os.path.exists(f)]
    if lost: print(len(lost), "packages not here:", *sorted(lost)[:20])
    libs, wants = set(), []
    with concurrent.futures.ProcessPoolExecutor(8) as ex:
        for n, (l, w) in zip([n for n in files if n not in lost], ex.map(scan, [f for n, f in files.items() if n not in lost])):
            libs |= l
            wants += [(x, n, f) for x, f in w.items()]
    miss = {}
    for x, n, f in wants:
        if x not in libs: miss.setdefault(x, []).append(f"{n}:{f}")
    for x in sorted(miss): print(x, len(miss[x]), *miss[x][:3])
    print(f"{len(have)} packages, {len(libs)} libraries, {len(miss)} missing")


if __name__ == "__main__":
    main()
