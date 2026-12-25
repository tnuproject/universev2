"""steam: starts Valve's Steam client. Valve's files are not in the package:
the launcher is downloaded from Valve the first time (and checked), the client
then downloads and updates itself in ~/.local/share/Steam. Steam's own icon
comes the same way: the package has links to where `fetch` puts it."""
import os
VERSION = "1.0.0.87"

DESKTOP = b"""[Desktop Entry]
Type=Application
Name=Steam
Comment=Games from Valve's Steam store
Comment[it]=Giochi dal negozio Steam di Valve
Exec=/usr/bin/steam %U
Icon=steam
Categories=Game;
MimeType=x-scheme-handler/steam;x-scheme-handler/steamlink;
StartupWMClass=steam
PrefersNonDefaultGPU=true
"""
# our own drawing, for as long as Valve's icon is not on the computer
ICON = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#1b2838"/><path d="M20 24h24a10 10 0 0 1 9.6 12.8l-2.2 7.6a5 5 0 0 1-8.6 1.9L38 41H26l-4.800 5.300a5 5 0 0 1-8.600-1.900l-2.200-7.600A10 10 0 0 1 20 24z" fill="#c7d5e0"/><path d="M22 28v8M18 32h8" stroke="#1b2838" stroke-width="3" stroke-linecap="round"/><circle cx="41" cy="30" r="2.200" fill="#1b2838"/><circle cx="46" cy="34" r="2.200" fill="#1b2838"/></svg>
"""

def build(ctx):
    here = lambda n: open(os.path.join(ctx.dir, n), "rb").read()
    d = [{"path": p, "type": "dir", "mode": 0o755} for p in ("usr/bin", "usr/share/applications", "usr/share/icons/hicolor/scalable/apps", "usr/lib/steam-tnu", "usr/lib/glibc-runtime/usr/lib/i386-linux-gnu")]
    sizes = (16, 24, 32, 48, 256)
    d += [{"path": f"usr/share/icons/hicolor/{n}x{n}/apps", "type": "dir", "mode": 0o755} for n in sizes]
    d += [{"path": f"usr/share/icons/hicolor/{n}x{n}/apps/steam.png", "type": "symlink", "link": f"/var/lib/steam-tnu/steam-launcher/icons/{n}/steam.png"} for n in sizes]
    return [{
        "meta": {"Package": "steam", "Version": VERSION + "-r2", "Type": "legacy", "Architecture": "x86_64", "Section": "games", "Depends": "glibc-runtime, glibc-runtime-32, protontnu",
                 "License": "BSD-2-Clause (the starter); Steam itself: Steam Subscriber Agreement", "Homepage": "https://store.steampowered.com/about/",
                 "Description": "Steam, Valve's game store and library (downloaded from Valve at the first start)"},
        "files": d + [{"path": "usr/bin/steam", "data": here("steam"), "mode": 0o755}, {"path": "usr/lib/steam-tnu/proton-default", "data": here("proton-default"), "mode": 0o755}, {"path": "usr/lib/steam-tnu/fetch", "data": here("fetch"), "mode": 0o755}, {"path": "usr/share/applications/steam.desktop", "data": DESKTOP},
                      {"path": "usr/share/icons/hicolor/scalable/apps/steam.svg", "data": ICON},
                      # the window in which Steam shows how far its own update is looks for it by this name
                      {"path": "usr/lib/glibc-runtime/usr/lib/i386-linux-gnu/libGLX.so", "type": "symlink", "link": "libGLX.so.0"}],
        # (stays through new versions of the package, goes with Steam)
        "scripts": {"postinst": b"#!/bin/sh\n[ -e /var/tpkg/installed/steam/since ] || date +%s > /var/tpkg/installed/steam/since\n/usr/lib/steam-tnu/fetch system || true\n"}}]
