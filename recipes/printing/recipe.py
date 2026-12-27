"""printing: everything for printers and scanners in one package. Installing it
starts CUPS, avahi (which finds them on the network) and tnu-printd (which sets
up those on USB)."""
import os

VERSION = "1.0.0-r0"

def build(ctx):
    f = lambda n: open(os.path.join(ctx.dir, "files", n), "rb").read()
    d = lambda *p: [{"path": x, "type": "dir", "mode": 0o755} for x in p]
    return [{
        "meta": {"Package": "printing", "Version": VERSION, "Type": "legacy", "Architecture": "x86_64", "Section": "admin", "License": "BSD-2-Clause",
                 "Depends": "cups, cups-client, cups-filters, ghostscript, avahi, localdns, brlaser, splix, epson-inkjet-printer-escpr, sane-backends, sane-utils, curl",
                 "Homepage": "https://github.com/tnuproject/universev2",
                 "Description": "Printers and scanners: CUPS, SANE and drivers; those on USB and on the network set themselves up"},
        "files": d("usr/libexec", "usr/libexec/freetnu", "usr/libexec/freetnu/svc", "etc/bootd/services", "usr/share/man/man8") + [
            {"path": "usr/libexec/tnu-printd", "data": ctx.userland_bin("tnu-printd"), "mode": 0o755},
            {"path": "usr/libexec/tnu-print-add", "data": f("tnu-print-add"), "mode": 0o755},
            {"path": "etc/bootd/services/66-printd.service", "data": f("printd.service")},
            {"path": "usr/share/man/man8/tnu-printd.8", "data": f("tnu-printd.8")},
        ],
        "scripts": {"postinst": f("postinst")},
    }]
