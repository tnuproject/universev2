"""i915-firmware, xe-firmware, radeon-firmware, amdgpu-firmware,
nouveau-firmware: what the graphics drivers of FreeTNU's kernel (OpenBSD's port
of Linux's, and xe and nouveau from Linux) load into the GPU, from
linux-firmware, under the same names.

Every file is redistributable (the licence files are in the packages) and
pinned: SHA256SUMS holds the checksum of each path at the tag. After TAG or
i915.names changed: `python3 recipes/gpu-firmware/recipe.py --pin` (reads
linux-firmware's index, WHENCE, downloads the files, writes SHA256SUMS and
LINKS anew).

i915.names: the names in the drivers (strings i915.kmod xe.kmod); Intel's
directories have every version ever released, a driver asks for one or two of
each.
nouveau.names: the names of MODULE_FIRMWARE in the driver, without the chips
of Tegra and of data centres and the older of the two versions for the GSP.
AMD's names are made at run time from the chip: all files are taken.
"""
import hashlib, os, re, subprocess, sys, tarfile

TAG = "20261124"
ARCHIVE = f"https://cdn.kernel.org/pub/linux/kernel/firmware/linux-firmware-{TAG}.tar.xz"
KEEP = ("WHENCE", "LICENSES/LICENSE.", "LICENSES/LICENCE.nvidia", "LICENSE.", "i915/", "xe/", "radeon/", "amdgpu/", "nvidia/")
HERE = os.path.dirname(os.path.abspath(__file__))
LICENCES = {"i915": ["LICENSES/LICENSE.i915"], "xe": ["LICENSES/LICENSE.xe"], "radeon": ["LICENSES/LICENSE.radeon", "WHENCE"], "amdgpu": ["LICENSES/LICENSE.amdgpu"],
            "nouveau": ["LICENSES/LICENCE.nvidia"]}
WHERE = {"nouveau": "nvidia"}     # the directory, where it has another name
ABOUT = {"i915": "Firmware for Intel graphics (display power saving, GuC and HuC)",
         "xe": "Firmware for Intel graphics from Lunar Lake and Battlemage on (xe driver)",
         "radeon": "Firmware for AMD Radeon graphics up to 2013 (radeon driver)",
         "amdgpu": "Firmware for AMD Radeon graphics from 2013 on (amdgpu driver)",
         "nouveau": "Firmware for NVIDIA graphics from 2014 on (nouveau driver); the kernel uses nouveau where this is installed"}

def table(name, order=1):
    return dict(l.split("  ", 1)[::order] for l in open(os.path.join(HERE, name)).read().splitlines() if l)

def fetch(cache, paths):
    """The files, from the cache or from the release's archive (kernel.org
    does not like a request per file): one download, only these kept."""
    root = os.path.join(cache, "src", "linux-firmware-" + TAG)
    lost = [p for p in paths if not os.path.exists(os.path.join(root, p))]
    if lost:
        os.makedirs(root, exist_ok=True)
        curl = subprocess.Popen(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", ARCHIVE], stdout=subprocess.PIPE)
        with tarfile.open(fileobj=curl.stdout, mode="r|xz") as t:
            for m in t:
                name = m.name.split("/", 1)[-1]
                if not m.isfile() or not name.startswith(KEEP) or ".." in name.split("/"): continue
                p = os.path.join(root, name)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p + ".part", "wb") as f: f.write(t.extractfile(m).read())
                os.replace(p + ".part", p)
        curl.stdout.close(); curl.wait()
    return {p: open(os.path.join(root, p), "rb").read() for p in paths}

def build(ctx):
    want, links = table("SHA256SUMS", -1), table("LINKS")
    data = fetch(ctx.cache, list(want))
    for p, d in data.items():
        if hashlib.sha256(d).hexdigest() != want[p]: raise SystemExit(f"gpu-firmware: checksum mismatch for {p}")
    out = []
    for drv, lic in LICENCES.items():
        doc = f"usr/share/doc/{drv}-firmware"
        at = WHERE.get(drv, drv)
        files = [{"path": d, "type": "dir", "mode": 0o755} for d in ("lib", "lib/firmware", "lib/firmware/" + drv, doc)]
        files += [{"path": "lib/firmware/" + p, "data": d} for p, d in data.items() if p.startswith(at + "/")]
        files += [{"path": "lib/firmware/" + p, "type": "symlink", "link": to} for p, to in links.items() if p.startswith(at + "/")]
        files += [{"path": f"{doc}/{os.path.basename(p)}", "data": data[p]} for p in lic]
        out.append({
            "meta": {"Package": drv + "-firmware", "Version": TAG + "-r0", "Type": "legacy", "Architecture": "all", "Section": "kernel",
                     "License": f"redistributable firmware licence, see /{doc}",
                     "Homepage": "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git",
                     "Description": ABOUT[drv]},
            "files": files,
        })
        # the firmware of the display, which the two drivers share
        if drv == "xe": out[-1]["meta"]["Depends"] = "i915-firmware"
    return out

def pin():
    cache = os.path.join(HERE, "..", "..", ".cache")
    whence = fetch(cache, ["WHENCE"])["WHENCE"].decode()
    un = lambda s: s.strip().strip('"').replace("\\ ", " ")
    files = {un(f) for f in re.findall(r"^(?:Raw)?File: (.*)$", whence, re.M)}
    links = {un(a): un(b) for a, b in re.findall(r"^Link: (.*?) -> (.*)$", whence, re.M)}
    names = {n for f in ("i915.names", "nouveau.names") for n in open(os.path.join(HERE, f)).read().split()}
    want, ln = {f for f in files if f.startswith(("radeon/", "amdgpu/"))}, {}
    def need(n):
        """The file, and the links on the way to it (of files or of directories)."""
        if n in files: want.add(n); return
        at = next((p for p in [n[:i] for i in range(len(n), 0, -1) if i == len(n) or n[i] == "/"] if p in links), None)
        if not at: print("not in linux-firmware:", n); return
        ln[at] = links[at]
        need(os.path.normpath(os.path.join(os.path.dirname(at), links[at])) + n[len(at):])
    for n in names: need(n)
    for n, to in links.items():
        if n.startswith(("radeon/", "amdgpu/")): ln[n] = to
    paths = sorted(want) + [l for ls in LICENCES.values() for l in ls]
    got = fetch(cache, paths)
    data = [got[p] for p in paths]
    open(os.path.join(HERE, "SHA256SUMS"), "w").writelines(f"{hashlib.sha256(d).hexdigest()}  {p}\n" for p, d in zip(paths, data))
    open(os.path.join(HERE, "LINKS"), "w").writelines(f"{a}  {b}\n" for a, b in sorted(ln.items()))
    print(len(paths), "files,", sum(map(len, data)) >> 20, "MiB")

if __name__ == "__main__" and "--pin" in sys.argv: pin()
