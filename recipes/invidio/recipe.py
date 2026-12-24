"""invidio, FreeTNU's graphics manager: part of the desktop edition, a package
for the others (https://github.com/tnuproject/invidio)."""

UNIT = """[Service]
Description=Graphics hardware settings (invidio: driver, discrete GPU power, panel brightness)
Type=oneshot
Exec=/usr/bin/invidio boot
"""

def build(ctx):
    d = lambda *p: [{"path": x, "type": "dir", "mode": 0o755} for x in p]
    return [{
        "meta": {"Package": "invidio", "Version": "0.4.0-r0", "Type": "legacy", "Architecture": "x86_64", "Section": "admin", "License": "BSD-2-Clause",
                 "Homepage": "https://github.com/tnuproject/invidio", "Description": "Graphics hardware manager: finds GPUs, chooses drivers, backlight, discrete GPU power"},
        "files": d("usr/bin", "etc/bootd/services") + [
            {"path": "usr/bin/invidio", "data": ctx.userland_bin("invidio"), "mode": 0o755},
            {"path": "etc/bootd/services/35-invidio.service", "data": UNIT.encode()}],
    }]
