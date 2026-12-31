"""nvidia-firmware, nvidia-driver: NVIDIA's own user space for the kernel
driver of FreeTNU (nvidia.kmod, made from NVIDIA's open kernel modules), taken
unchanged from NVIDIA's release for Linux. Its licence lets it be distributed
for open source kernels; a copy is in the packages.

nvidia-kernel-closed: NVIDIA's binary resource manager from the same release,
the file as it is there. Where it is installed the kernel (0.5.6 and later)
binds it to its own layer in memory and uses it in place of the open one.

VERSION must be the one of the kernel (kernel/compat/nvidia/version.mk): the
kernel asks for /lib/firmware/nvidia/VERSION and refuses other libraries.
The libraries are glibc's, so they live in the tree of glibc-runtime:
Vulkan, OpenGL and EGL for Steam, Proton, AppImages and `glibc-run`.
"""
import compression.zstd, hashlib, io, os, struct, subprocess, tarfile

VERSION = "620.85.02"
URL = f"https://download.nvidia.com/XFree86/Linux-x86_64/{VERSION}/NVIDIA-Linux-x86_64-{VERSION}.run"
SHA256 = "7e4d8a1e690ca3d4b9bd5650d19450b864ef970eb4d0a8b3a74dfcb84395e534"
RT = "usr/lib/glibc-runtime/usr"
# what draws and what plays video; CUDA and OpenCL need nvidia-uvm, which the
# kernel does not have
LIBS = ("libGLX_nvidia", "libEGL_nvidia", "libGLESv1_CM_nvidia", "libGLESv2_nvidia", "libnvidia-glcore", "libnvidia-eglcore", "libnvidia-glsi", "libnvidia-tls",
        "libnvidia-gpucomp", "libnvidia-glvkspirv", "libnvidia-allocator", "libnvidia-egl-wayland", "libnvidia-egl-wayland2", "libnvidia-egl-gbm", "libnvidia-egl-xcb", "libnvidia-egl-xlib",
        "libnvidia-ml", "libnvidia-cfg", "libnvidia-rtcore", "libnvidia-present", "libnvidia-wayland-client", "libnvidia-ngx", "libvdpau_nvidia")

def archive(cache):
    p = os.path.join(cache, "src", os.path.basename(URL))
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", "-o", p + ".part", URL], check=True)
        os.replace(p + ".part", p)
    b = open(p, "rb").read()
    if hashlib.sha256(b).hexdigest() != SHA256: raise SystemExit("nvidia-driver: checksum mismatch")
    skip = int(b[:400].split(b"\nskip=")[1].split(b"\n")[0])
    at = 0
    for _ in range(skip - 1): at = b.index(b"\n", at) + 1
    return tarfile.open(fileobj=io.BytesIO(compression.zstd.decompress(b[at:])))

def soname(b):
    """The name a shared library calls itself by (DT_SONAME), or None."""
    if b[:4] != b"\x7fELF": return None
    wide = b[4] == 2
    phoff, = struct.unpack_from("<Q" if wide else "<I", b, 32 if wide else 28)
    size, n = struct.unpack_from("<HH", b, 54 if wide else 42)
    seg = []
    for i in range(n):
        if wide: t, _, off, va, _, fs = struct.unpack_from("<IIQQQQ", b, phoff + i * size)
        else: t, off, va, _, fs = struct.unpack_from("<IIIII", b, phoff + i * size)
        seg.append((t, off, va, fs))
    at = lambda v: next(off + v - va for t, off, va, fs in seg if t == 1 and va <= v < va + fs)
    name = table = None
    for t, off, _, fs in seg:
        if t != 2: continue
        for p in range(off, off + fs, 16 if wide else 8):
            tag, v = struct.unpack_from("<qQ" if wide else "<iI", b, p)
            if tag == 0: break
            if tag == 14: name = v
            if tag == 5: table = v
    if name is None or table is None: return None
    p = at(table) + name
    return b[p:b.index(b"\0", p)].decode()

# nvidia-smi says "No devices were found" whatever the reason; the kernel knows it
SMI = b"""#!/bin/sh
glibc-run /usr/bin/nvidia-smi "$@"
r=$?
[ $r = 0 ] && exit 0
for f in /proc/driver/nvidia/gpus/*/failure; do
    [ -s "$f" ] || continue
    g=${f%/failure}
    echo "The GPU ${g##*/} did not start. The kernel's driver says:" >&2
    sed "s/^/  /" "$f" >&2
done
exit $r
"""

def build(ctx):
    t = archive(ctx.cache)
    data = {m.name.removeprefix("./"): m for m in t.getmembers()}
    get = lambda n: t.extractfile(data[n]).read()
    lic, dirs = get("LICENSE"), lambda *d: [{"path": p, "type": "dir", "mode": 0o755} for p in d]
    fw = dirs("lib", "lib/firmware", "lib/firmware/nvidia", f"lib/firmware/nvidia/{VERSION}", "usr/share/doc/nvidia-firmware")
    fw += [{"path": f"lib/firmware/nvidia/{VERSION}/{os.path.basename(n)}", "data": get(n)} for n in sorted(data) if n.startswith("firmware/") and n.endswith(".bin")]
    fw.append({"path": "usr/share/doc/nvidia-firmware/LICENSE", "data": lic})
    out = dirs("usr/share/doc/nvidia-driver", f"{RT}/share/nvidia", f"{RT}/share/vulkan", f"{RT}/share/vulkan/icd.d", f"{RT}/share/vulkan/implicit_layer.d", f"{RT}/share/glvnd", f"{RT}/share/glvnd/egl_vendor.d",
               f"{RT}/share/egl", f"{RT}/share/egl/egl_external_platform.d", f"{RT}/bin", "usr/bin")
    # the installer's own list says which links a library gets
    man = [l.split() for l in get(".manifest").decode().splitlines()[8:]]
    for arch, pre, native in (("x86_64-linux-gnu", "", "NATIVE"), ("i386-linux-gnu", "32/", "COMPAT32")):
        d = f"{RT}/lib/{arch}"
        out += dirs(d, d + "/gbm")
        have = set()
        for n in sorted(data):
            b = n[len(pre):]
            if not n.startswith(pre) or "/" in b or ".so." not in b or b.split(".so.")[0] not in LIBS: continue
            out.append({"path": f"{d}/{b}", "data": get(n), "mode": 0o755}); have.add(b)
        for f in man:
            if len(f) < 5 or not f[2].endswith("_SYMLINK") or f[3] != native or f[4] not in have or f[0] in have: continue
            out.append({"path": f"{d}/{f[0]}", "type": "symlink", "link": f[4]}); have.add(f[0])
        # what ldconfig would do: the name a library calls itself by (DT_SONAME)
        # is the one programs ask the loader for
        for f in [f for f in out if f["path"].startswith(d + "/") and "data" in f]:
            s = soname(f["data"])
            if s and s not in have: out.append({"path": f"{d}/{s}", "type": "symlink", "link": f["path"].rsplit("/", 1)[1]}); have.add(s)
        out.append({"path": f"{d}/gbm/nvidia-drm_gbm.so", "type": "symlink", "link": "../libnvidia-allocator.so.1"})
    for n, p in (("nvidia_icd.json", "vulkan/icd.d"), ("nvidia_layers.json", "vulkan/implicit_layer.d"), ("10_nvidia.json", "glvnd/egl_vendor.d"), ("10_nvidia_wayland.json", "egl/egl_external_platform.d"),
                 ("15_nvidia_gbm.json", "egl/egl_external_platform.d"), ("20_nvidia_xcb.json", "egl/egl_external_platform.d"), ("20_nvidia_xlib.json", "egl/egl_external_platform.d"),
                 (f"nvidia-application-profiles-{VERSION}-rc", "nvidia"), ("nvoptix.bin", "nvidia")):
        if n in data and n != "nvoptix.bin": out.append({"path": f"{RT}/share/{p}/{n}", "data": get(n)})
    # programs of the system itself (the desktop!) find them where they look
    mine = [f["path"] for f in out if f["path"].startswith(RT + "/") and f.get("type") != "dir"]
    seen = set()
    for p in mine:
        to = p.replace(f"{RT}/lib/x86_64-linux-gnu", "usr/lib").replace(f"{RT}/lib/i386-linux-gnu", "usr/lib32").replace(f"{RT}/share", "usr/share")
        d = os.path.dirname(to)
        if d not in seen: seen.add(d); out += dirs(d)
        out.append({"path": to, "type": "symlink", "link": os.path.relpath(p, d)})
    out += [{"path": f"{RT}/bin/nvidia-smi", "data": get("nvidia-smi"), "mode": 0o755},
            {"path": "usr/bin/nvidia-smi", "data": SMI, "mode": 0o755},
            # the second GPU of a laptop runs a program: nvidia-run glibc-run ./game
            {"path": "usr/bin/nvidia-run", "data": b"#!/bin/sh\n# nvidia-run PROGRAM: draw with the NVIDIA GPU of a laptop that has two (PRIME)\nexport __NV_PRIME_RENDER_OFFLOAD=1 __VK_LAYER_NV_optimus=NVIDIA_only __GLX_VENDOR_LIBRARY_NAME=nvidia\nexec \"$@\"\n", "mode": 0o755},
            {"path": "usr/share/doc/nvidia-driver/LICENSE", "data": lic}]
    base = {"Version": VERSION + "-r1", "Type": "legacy", "License": "NVIDIA Driver License Agreement, see /usr/share/doc", "Homepage": "https://www.nvidia.com/drivers/"}
    # the driver starts without a restart
    post = b"#!/bin/sh\n[ -z \"$ROOT\" ] && [ -w /proc/sys/kernel/kmod_load ] && [ -e /lib/modules/freetnu/nvidia.kmod ] && echo @gfx > /proc/sys/kernel/kmod_load 2>/dev/null\nexit 0\n"
    closed = dirs("lib", "lib/firmware", "lib/firmware/nvidia", f"lib/firmware/nvidia/{VERSION}", "usr/share/doc/nvidia-kernel-closed") + [
        {"path": f"lib/firmware/nvidia/{VERSION}/nv-kernel.o_binary", "data": get("kernel/nvidia/nv-kernel.o_binary")},
        {"path": "usr/share/doc/nvidia-kernel-closed/LICENSE", "data": lic}]
    return [{"meta": {**base, "Package": "nvidia-kernel-closed", "Architecture": "x86_64", "Section": "kernel", "Depends": "nvidia-firmware", "Description": "NVIDIA's proprietary kernel driver core (invidio setup --driver nvidia); used after a restart"}, "files": closed},
            {"meta": {**base, "Package": "nvidia-firmware", "Architecture": "all", "Section": "kernel", "Description": "Firmware for NVIDIA GeForce, RTX and GTX 16 GPUs (Turing and later)"}, "files": fw},
            {"meta": {**base, "Version": VERSION + "-r3", "Package": "nvidia-driver", "Architecture": "x86_64", "Section": "libs", "Depends": "nvidia-firmware, glibc-runtime", "Description": "NVIDIA's OpenGL, Vulkan and EGL libraries and nvidia-smi (GTX 16, RTX 20 and later)"}, "files": out, "scripts": {"postinst": post}}]
