"""localdns: names in .local (multicast DNS) for every program: tnu-localdns
stands between the C library and the name servers of the network."""
import os

VERSION = "1.0.0-r0"

def build(ctx):
    f = lambda n: open(os.path.join(ctx.dir, "files", n), "rb").read()
    d = lambda *p: [{"path": x, "type": "dir", "mode": 0o755} for x in p]
    return [{
        "meta": {"Package": "localdns", "Version": VERSION, "Type": "legacy", "Architecture": "x86_64", "Section": "net", "License": "BSD-2-Clause",
                 "Homepage": "https://github.com/tnuproject/universev2",
                 "Description": "Names in .local (printers, small computers) for every program, by multicast DNS"},
        "files": d("usr/libexec", "etc/bootd/services", "usr/share/man/man8") + [
            {"path": "usr/libexec/tnu-localdns", "data": ctx.userland_bin("tnu-localdns"), "mode": 0o755},
            {"path": "etc/bootd/services/64-localdns.service", "data": f("localdns.service")},
            {"path": "usr/share/man/man8/tnu-localdns.8", "data": f("tnu-localdns.8")},
        ],
        "scripts": {"postinst": b"#!/bin/tsh\nbootctl enable --now localdns >/dev/null 2>&1\ntrue\n"},
    }]
