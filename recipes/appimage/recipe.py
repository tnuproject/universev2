"""appimage: run .AppImage files, by double click or as ./NAME.AppImage. The
file is unpacked once into the user's cache and started with glibc-run."""
import os

def build(ctx):
    f = lambda n: open(os.path.join(ctx.dir, n), "rb").read()
    d = lambda *p: [{"path": x, "type": "dir", "mode": 0o755} for x in p]
    return [{
        "meta": {"Package": "appimage", "Version": "1.0.0-r0", "Type": "legacy", "Architecture": "all", "Section": "utils", "Depends": "squashfs-tools, glibc-runtime",
                 "License": "BSD-2-Clause", "Homepage": "https://github.com/tnuproject/universev2", "Description": "Runs AppImage programs (double click, or ./NAME.AppImage)"},
        "files": d("usr/bin", "usr/lib/binfmt.d", "usr/share/applications", "usr/share/mime/packages") + [
            {"path": "usr/bin/appimage-run", "data": f("appimage-run"), "mode": 0o755},
            {"path": "usr/lib/binfmt.d/appimage.conf", "data": b"# AppImage, type 2 and 1: the kernel hands them to appimage-run\n:appimage2:M:8:AI\\x02::/usr/bin/appimage-run:\n:appimage1:M:8:AI\\x01::/usr/bin/appimage-run:\n"},
            {"path": "usr/share/applications/appimage-run.desktop", "data": f("appimage-run.desktop")}],
        "scripts": {"postinst": "/bin/tsh /etc/bootd/scripts/binfmt.sh 2>/dev/null\n"}}]
