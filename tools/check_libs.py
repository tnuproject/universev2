#!/usr/bin/env python3
"""Does every program of a set of packages find its libraries in that set?

  check_libs.py INDEX PACKAGE...     the packages and all they depend on
  check_libs.py --each INDEX         each package with what it depends on itself;
                                     what it lacks and another package has goes
                                     into tools/more-<arch>.json (tools/build.py)

Prints the libraries (DT_NEEDED) nobody in the set has, with who wants them.
"""
import concurrent.futures, gzip, io, json, os, re, struct, sys, tarfile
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
                wants[n] = r[1]
    return libs, wants


def each(path):
    """Dependencies the packages do not name: a library a program is linked
    with, that none of the packages it brings along has."""
    pk = index(path)
    old = {o: n for n, p in pk.items() for o in p.get("Replaces", "").replace(",", " ").split()}
    base = os.path.dirname(path)
    files = {n: os.path.join(base, p["Filename"]) for n, p in pk.items()}
    here = [n for n in pk if os.path.exists(files[n])]
    with concurrent.futures.ProcessPoolExecutor(int(os.environ.get("JOBS", "4"))) as ex:
        seen = dict(zip(here, ex.map(scan, [files[n] for n in here], chunksize=4)))
    deps = {n: [old.get(d, d) for d in (x.split("=")[0].split(">")[0].split("<")[0].strip() for x in p.get("Depends", "").replace(",", " ").split()) if d] for n, p in pk.items()}
    arch = next((p["Architecture"] for p in pk.values() if p.get("Architecture", "all") != "all"), "x86_64")
    out = os.path.join(HERE, "tools", f"more-{arch}.json")
    more = json.load(open(out)) if os.path.exists(out) else {}
    has = {}
    for n in sorted(here):
        for l in seen[n][0]: has.setdefault(l, []).append(n)
    # what they call optional is left out on purpose
    sys.path.insert(0, os.path.join(HERE, "tools"))
    import cachyos
    arch_pk = cachyos.load_index()[0]
    lost, optional = {}, {}
    for n in sorted(here):
        have, todo = set(), [n]
        while todo:
            x = todo.pop()
            if x in have or x not in pk: continue
            have.add(x); todo += deps[x]
        if any(x not in seen for x in have): continue  # (not all of it is here to look at)
        libs, skip = set().union(*(seen[x][0] for x in have)), set()
        opt = arch_pk[n].optional if n in arch_pk else set()
        for who, l in sorted((who, l) for who, w in seen[n][1].items() for l in w):
            if l in libs or who in skip: continue
            # (a plugin for a program that is not there is not run either)
            if "/bin/" not in "/" + who and not re.search(r"(^|/)usr/lib/[^/]*\.so[^/]*$", who): lost.setdefault(n, []).append(f"({l})"); continue
            # all this one file wants; if some of it is optional or nowhere, the file is
            add, all_there = [], n in arch_pk
            for w in seen[n][1][who]:
                if w in libs: continue
                c = [x for x in has.get(w, []) if not x.startswith(("lib32-", "glibc"))]
                if not c: lost.setdefault(n, []).append(w); all_there = False; continue
                if any(x in opt or x in arch_pk and opt & {cachyos.dep_name(v) for v in arch_pk[x].provides} for x in c): optional.setdefault(n, []).append(c[0]); all_there = False; continue
                add.append(sorted(c, key=lambda x: (len(x), x))[0])
            if not all_there: skip.add(who); continue
            for best in add:
                if best not in more.setdefault(n, []): more[n].append(best)
                libs |= seen[best][0]
        if n in more and not more[n]: del more[n]
    json.dump({n: sorted(v) for n, v in sorted(more.items())}, open(out, "w"), indent=0); print(len(more), "packages with more dependencies ->", out)
    print("optional:", {n: sorted(set(v)) for n, v in optional.items()})
    for n, v in sorted(lost.items()):
        w = [l for l in v if l[0] != "("]
        if w: print(f"{n}: nobody has {' '.join(w[:12])}")


def main():
    if sys.argv[1] == "--each": return each(sys.argv[2])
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
            wants += [(x, n, f) for f, v in w.items() for x in v]
    miss = {}
    for x, n, f in wants:
        if x not in libs: miss.setdefault(x, []).append(f"{n}:{f}")
    for x in sorted(miss): print(x, len(miss[x]), *miss[x][:3])
    print(f"{len(have)} packages, {len(libs)} libraries, {len(miss)} missing")


if __name__ == "__main__":
    main()
