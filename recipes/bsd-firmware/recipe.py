"""bsd-firmware: the firmware that OpenBSD keeps in its own source tree
(sys/dev/microcode), for the drivers FreeTNU takes from it: Ralink, Realtek
and USB Wi-Fi, Realtek 2.5G to 10G, Broadcom NetXtreme II, Alteon, Tehuti,
Myricom, 3Com and Intel 8255x Ethernet.

The images are built the way OpenBSD builds them: each directory has a
build.c that writes its headers out as files. It needs OpenBSD's sys/ at
$OPENBSD_SYS, by default ../third_party/openbsd-src/sys.
"""
import os, subprocess, tempfile

COMMIT = "31e1b984b"      # as kernel/compat/bsd/SYNC in FreeTNU
VERSION = "20261216"
DIRS = ("bnx", "fxp", "kue", "myx", "ral", "rge", "rsu", "rtwn", "rum", "tht", "tigon", "typhoon", "urtwn", "zydas")

COMPAT = """
#include <stdint.h>
#include <sys/types.h>
#include <sys/cdefs.h>
#ifdef __APPLE__
#include <libkern/OSByteOrder.h>
#define htole16 OSSwapHostToLittleInt16
#define htole32 OSSwapHostToLittleInt32
#define htole64 OSSwapHostToLittleInt64
#define htobe16 OSSwapHostToBigInt16
#define htobe32 OSSwapHostToBigInt32
#else
#include <endian.h>
#endif
#ifndef __packed
#define __packed __attribute__((__packed__))
#endif
#ifndef __aligned
#define __aligned(x) __attribute__((__aligned__(x)))
#endif
#ifndef nitems
#define nitems(a) (sizeof(a) / sizeof((a)[0]))
#endif
"""

def build(ctx):
    here = os.path.dirname(os.path.abspath(__file__))
    sys_ = os.path.abspath(os.environ.get("OPENBSD_SYS", os.path.join(here, "../../../third_party/openbsd-src/sys")))
    if not os.path.isdir(sys_): raise SystemExit("bsd-firmware: OpenBSD's sys/ not found: set OPENBSD_SYS")
    doc = "usr/share/doc/bsd-firmware"
    files = [{"path": d, "type": "dir", "mode": 0o755} for d in ("lib", "lib/firmware", doc)]
    with tempfile.TemporaryDirectory() as t:
        # only dev/ of OpenBSD: its sys/ must not hide the compiler's own headers
        os.mkdir(t + "/inc"); os.symlink(sys_ + "/dev", t + "/inc/dev")
        open(t + "/inc/compat.h", "w").write(COMPAT)
        for d in DIRS:
            src, out = f"{sys_}/dev/microcode/{d}", f"{t}/{d}"
            os.mkdir(out)
            subprocess.run([os.environ.get("CC", "cc"), "-w", "-include", t + "/inc/compat.h", "-I" + src, "-I" + t + "/inc", "-o", out + ".build", src + "/build.c"] + (["-lz"] if d == "myx" else []), check=True)
            subprocess.run([out + ".build"], cwd=out, check=True, stdout=subprocess.DEVNULL)
            made = sorted(os.listdir(out))
            if not made: raise SystemExit(f"bsd-firmware: {d} made nothing")
            for n in made: files.append({"path": "lib/firmware/" + n, "data": open(f"{out}/{n}", "rb").read()})
            for n in os.listdir(src):
                if n.endswith("-license"): files.append({"path": f"{doc}/{n}", "data": open(f"{src}/{n}", "rb").read()})
    return [{
        "meta": {"Package": "bsd-firmware", "Version": VERSION, "Type": "legacy", "Architecture": "all", "Section": "kernel",
                 "License": "redistributable firmware licences, see /" + doc,
                 "Homepage": "https://github.com/openbsd/src/tree/master/sys/dev/microcode",
                 "Description": "Firmware from OpenBSD's source tree for Ralink and Realtek Wi-Fi and many Ethernet cards"},
        "files": files,
    }]
