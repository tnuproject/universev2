"""protontnu: ProtonTNU, Proton for FreeTNU, a fork of GloriousEggroll's
GE-Proton (https://github.com/tnuproject/protontnu). Wine and the libraries
are those of the GE-Proton release the fork stands on, without their debugging
symbols; the tool's name, the defaults and the starter are ours. Steam finds
it in /opt/protontnu (see recipes/steam/steam)."""
import hashlib, os, shutil, subprocess, tarfile, tempfile

BASE = "GE-Proton11-19"
VERSION = "11.19.1"
NAME = "ProtonTNU11-19-1"
URL = f"https://github.com/GloriousEggroll/proton-ge-custom/releases/download/{BASE}/{BASE}-x86_64.tar.gz"
SHA512 = "b50f3727df97500a25964e17325383498a9aab774851197cb08f78b3c4dd91a05b40b299b33816eb5dfbadabe8bb8ac988a1cd9890c9aef3c5c2eee596e71dc5"
STRIP = [p for p in ("/opt/homebrew/opt/llvm/bin/llvm-strip", shutil.which("llvm-strip"), shutil.which("strip") if os.uname().sysname == "Linux" else None) if p and os.path.exists(p)]

DESKTOP = b"""[Desktop Entry]
Type=Application
Name=ProtonTNU
Comment=Run a Windows program
Comment[it]=Avvia un programma Windows
Exec=/usr/bin/protontnu %f
Icon=application-x-ms-dos-executable
NoDisplay=true
Categories=System;Emulator;
MimeType=application/x-ms-dos-executable;application/x-msdownload;application/vnd.microsoft.portable-executable;application/x-msi;
"""

def archive(cache):
    p = os.path.join(cache, "src", os.path.basename(URL))
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", "-o", p + ".part", URL], check=True)
        os.replace(p + ".part", p)
    h = hashlib.sha512()
    with open(p, "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    if h.hexdigest() != SHA512: raise SystemExit("protontnu: checksum mismatch")
    return p

def edit(s, *pairs):
    for a, b in pairs:
        if a not in s: raise SystemExit(f"protontnu: not found: {a}")
        s = s.replace(a, b)
    return s

def build(ctx):
    if not STRIP: raise SystemExit("protontnu: llvm-strip is needed")
    out = [{"path": p, "type": "dir", "mode": 0o755} for p in ("opt", "opt/protontnu", "usr/bin", "usr/share/applications", "usr/share/doc/protontnu")]
    with tempfile.TemporaryDirectory(dir=ctx.cache) as tmp:
        with tarfile.open(archive(ctx.cache)) as t: t.extractall(tmp, filter="tar")
        top = os.path.join(tmp, f"{BASE}-x86_64")
        for d in ("files/lib/cmake", "files/lib/pkgconfig"): shutil.rmtree(os.path.join(top, d), ignore_errors=True)
        code = []
        for r, _, fs in os.walk(top):
            for f in fs:
                p = os.path.join(r, f)
                if os.path.islink(p): continue
                with open(p, "rb") as x: m = x.read(4)
                # ELF, and the Windows half of Wine (built by mingw, DWARF inside)
                if m == b"\x7fELF" or m[:2] == b"MZ" and "/lib/wine/" in p: code.append(p)
        for i in range(0, len(code), 64):
            # (one that cannot be stripped stays as it is)
            if subprocess.run([STRIP[0], "--strip-debug", *code[i:i + 64]], capture_output=True).returncode:
                for c in code[i:i + 64]: subprocess.run([STRIP[0], "--strip-debug", c], capture_output=True)
        rd = lambda n: open(os.path.join(top, n)).read()
        new = {"version": edit(rd("version"), (BASE, NAME)),
               "compatibilitytool.vdf": edit(rd("compatibilitytool.vdf"), (f'"{BASE}-x86_64" //', '"protontnu" //'), (f'"display_name" "{BASE}-x86_64"', f'"display_name" "{NAME.replace("TNU", "TNU ", 1)}"'))}
        for n, s in new.items(): open(os.path.join(top, n), "w").write(s)
        for r, ds, fs in os.walk(top):
            rel = os.path.relpath(r, top)
            at = "opt/protontnu" if rel == "." else f"opt/protontnu/{rel}"
            for f in sorted(ds + fs):
                p = os.path.join(r, f)
                if os.path.islink(p): out.append({"path": f"{at}/{f}", "type": "symlink", "link": os.readlink(p)})
                elif os.path.isdir(p): out.append({"path": f"{at}/{f}", "type": "dir", "mode": 0o755})
                else: out.append({"path": f"{at}/{f}", "data": open(p, "rb").read(), "mode": 0o755 if os.stat(p).st_mode & 0o100 else 0o644})
    out += [{"path": "usr/bin/protontnu", "data": open(os.path.join(ctx.dir, "protontnu"), "rb").read(), "mode": 0o755},
            {"path": "usr/share/applications/protontnu.desktop", "data": DESKTOP},
            {"path": "usr/share/doc/protontnu/README", "data": f"ProtonTNU is a fork of GE-Proton by GloriousEggroll ({BASE}), itself built on Valve's Proton.\nSource code: https://github.com/tnuproject/protontnu and https://github.com/GloriousEggroll/proton-ge-custom/tree/{BASE}\nLicences: /opt/protontnu/LICENSE and the ones it names.\n".encode()}]
    return [{"meta": {"Package": "protontnu", "Version": VERSION + "-r0", "Type": "legacy", "Architecture": "x86_64", "Section": "games", "Depends": "glibc-runtime, glibc-runtime-32",
                      "License": "BSD-3-Clause AND LGPL-2.1-or-later AND others", "Homepage": "https://github.com/tnuproject/protontnu",
                      "Description": "ProtonTNU: Windows games and programs on FreeTNU, in Steam or without it"}, "files": out}]
