"""libudev-zero: libudev for systems without udevd (illiliti/libudev-zero, ISC).

FreeTNU's kernel names and describes its devices in /sys itself, and no udevd
keeps a database beside it. The libudev of systemd takes every device for
uninitialized then. This one reads /sys and listens to the kernel."""
import hashlib, os, subprocess, tarfile, urllib.request

VERSION = "1.0.3"
URL = f"https://github.com/illiliti/libudev-zero/archive/refs/tags/{VERSION}.tar.gz"
SHA = "0bd89b657d62d019598e6c7ed726ff8fed80e8ba092a83b484d66afb80b77da5"

def build(ctx):
    src = os.path.join(ctx.cache, "src", f"libudev-zero-{VERSION}")
    if not os.path.isdir(src):
        data = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; build-script)"}), timeout=60).read()
        assert hashlib.sha256(data).hexdigest() == SHA, "libudev-zero: the checksum is wrong"
        os.makedirs(os.path.dirname(src), exist_ok=True)
        import io
        with tarfile.open(fileobj=io.BytesIO(data)) as t: t.extractall(os.path.dirname(src), filter="data")
    out = []
    for target, lib in [(f"{ctx.arch}-linux-gnu.2.36", "usr/lib")] + ([("x86-linux-gnu.2.36", "usr/lib32")] if ctx.arch == "x86_64" else []):
        so = os.path.join(ctx.cache, "build", f"libudev-{target}.so"); os.makedirs(os.path.dirname(so), exist_ok=True)
        # programs ask for the versions systemd gives its functions
        subprocess.check_call(["zig", "cc", "-target", target, "-shared", "-fPIC", "-O2", "-s", "-D_XOPEN_SOURCE=700", "-D_GNU_SOURCE", "-Wno-everything", "-fno-sanitize=all",
                               "-Wl,-soname,libudev.so.1", f"-Wl,--version-script={ctx.dir}/libudev.map", "-Wl,--undefined-version", os.path.join(ctx.dir, "more.c"),
                               *(os.path.join(src, f) for f in ("udev.c", "udev_list.c", "udev_device.c", "udev_monitor.c", "udev_enumerate.c")), "-lpthread", "-o", so])
        out.append((so, lib))
    def package(name, so, lib, dep):
        return {"meta": {"Package": name, "Version": f"{VERSION}-1", "Type": "legacy", "Architecture": "x86_64", "Section": "libs", "Depends": dep, "Homepage": "https://github.com/illiliti/libudev-zero",
                         "License": "ISC", "Description": "libudev without udevd: devices as the kernel describes them"},
                "files": [{"path": lib, "type": "dir", "mode": 0o755}, {"path": f"{lib}/libudev.so.1", "data": ctx.read(so), "mode": 0o755}, {"path": f"{lib}/libudev.so", "type": "symlink", "link": "libudev.so.1"},
                          {"path": f"usr/share/licenses/{name}", "type": "dir", "mode": 0o755}, {"path": f"usr/share/licenses/{name}/LICENSE", "data": ctx.read(os.path.join(src, "LICENSE"))}]}
    r = [package("libudev-zero", *out[0], "glibc")]
    if len(out) > 1: r.append(package("lib32-libudev-zero", *out[1], "lib32-glibc"))
    return r
