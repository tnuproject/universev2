#!/usr/bin/env python3
"""Make the GitHub releases equal to out/: upload what is new or different,
then delete the files the index no longer names (old versions). Those that the
public index (origin/main) still names stay until the next time: somebody may be
downloading by it.

    tools/publish.py [--dry-run] [--repo OWNER/NAME]     (UNIVERSE_ARCH as in build.py)

Run it after tools/build.py and before pushing dists/: a pushed index must
never name a file that is not there. One file at a time: `gh release upload`
with several files and --clobber loses some. Needs the gh command, logged in.
"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWN = "" if os.environ.get("UNIVERSE_ARCH", "x86_64") == "x86_64" else "-" + os.environ["UNIVERSE_ARCH"]
OUT = os.path.join(ROOT, "out-glibc" + OWN)
REPO = sys.argv[sys.argv.index("--repo") + 1] if "--repo" in sys.argv else "tnuproject/universev2"
DRY = "--dry-run" in sys.argv
HERE = "--unsigned" in sys.argv

# (what is not known does nothing: this program changes what everybody downloads)
rest = [x for i, x in enumerate(sys.argv[1:], 1) if x not in ("--dry-run", "--unsigned", "--repo") and sys.argv[i - 1] != "--repo"]
if rest or sys.argv[-1] == "--repo": sys.exit(__doc__)

def gh(*a, check=True):
    r = subprocess.run(["gh", *a], capture_output=True, text=True)
    if check and r.returncode: sys.exit(f"gh {' '.join(a[:3])}: {r.stderr.strip()[-300:]}")
    return r

def assets(tag):
    r = gh("api", f"repos/{REPO}/releases/tags/{tag}", "-q", ".id", check=False)
    if r.returncode: return None
    out = gh("api", "--paginate", f"repos/{REPO}/releases/{r.stdout.strip()}/assets?per_page=100",
             "-q", '.[] | [.name, .size, (.digest // ""), .state, .id] | @tsv').stdout
    return {l.split("\t")[0]: l.split("\t") for l in out.splitlines()}

def public():
    """TAG/FILE of everything in the index people have now"""
    r = subprocess.run(["git", "-C", ROOT, "show", f"origin/main:dists/glibc{OWN}/Packages"], capture_output=True, text=True)
    return {l[10:].strip() for l in r.stdout.splitlines() if l.startswith("Filename: ")}

def main():
    index, still = {}, public()
    for block in open(os.path.join(OUT, "Packages")).read().split("\n\n"):
        m = dict(l.split(": ", 1) for l in block.splitlines() if ": " in l)
        if "Filename" in m: index.setdefault(m["Filename"].split("/")[0], {})[m["Filename"].split("/", 1)[1]] = m
    # (GitHub makes the packages itself, .github/workflows/convert.yml, and has not the key to the index)
    signed = os.path.join(ROOT, f"dists/glibc{OWN}/Packages")
    if not HERE and open(os.path.join(OUT, "Packages"), "rb").read() != open(signed, "rb").read():
        sys.exit(f"out-glibc{OWN}/Packages and dists/glibc{OWN}/Packages differ: run tools/build.py first")
    # the releases of dists/stable serve FreeTNU 0.7 as well: nothing of theirs is touched
    index = {t: w for t, w in index.items() if t.startswith("glibc-")}
    bad = 0
    for tag, want in sorted(index.items()):
        have = assets(tag)
        if have is None:
            print(f"{tag}: new release")
            if not DRY: gh("release", "create", tag, "--repo", REPO, "--title", tag, "--notes",
                           "Packages of universev2 (the index is dists/glibc" + OWN + "/Packages; install with tpkg).")
            have = {}
        def ok(f):
            a = have.get(f)
            return bool(a) and a[3] == "uploaded" and int(a[1]) == int(want[f]["Size"]) and a[2] in ("", "sha256:" + want[f]["SHA256"])
        todo = [f for f in sorted(want) if not ok(f)]
        gone = [] if HERE else [f for f in sorted(have) if f not in want]
        # (a release holds 1000 files)
        if len(have) + len(todo) <= 990: gone = [f for f in gone if f"{tag}/{f}" not in still]
        print(f"{tag}: {len(want)} packages, {len(todo)} to upload, {len(gone)} to delete")
        if DRY:
            for f in gone: print("  delete", f)
            continue
        for i, f in enumerate(todo, 1):
            p = os.path.join(OUT, tag, f)
            if not os.path.exists(p): sys.exit(f"{tag}/{f}: neither here nor in the release")
            if hashlib.sha256(open(p, "rb").read()).hexdigest() != want[f]["SHA256"]: sys.exit(f"{p} is not the file of the index")
            for _ in range(3):
                if gh("release", "upload", tag, "--repo", REPO, "--clobber", p, check=False).returncode == 0: break
            else: print("  failed:", f)
            if i % 20 == 0: print(f"  {i}/{len(todo)}", flush=True)
        have = assets(tag) or {}
        left = [f for f in want if not ok(f)]
        if left:
            bad += len(left); print(f"  NOT uploaded: {len(left)}: {' '.join(left[:8])}")
            continue  # the old versions stay until the new ones are there
        for f in gone:
            # by id: `gh release delete-asset` does not find a file whose upload broke off
            gh("api", "-X", "DELETE", f"repos/{REPO}/releases/assets/{have[f][4]}")
            print("  deleted", f)
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
