"""code: Visual Studio Code as free software (VSCodium's build, MIT licence:
Microsoft's own binary may not be redistributed). A glibc program: runs with
glibc-run."""
import hashlib, os, subprocess, tarfile

VERSION = "1.143.17232"
SHA256 = "ca1895aa040bd91a09c709d79eac7862d8c1aa0237fdc25b503deeb8bcd87efd"
URL = f"https://github.com/VSCodium/vscodium/releases/download/{VERSION}/VSCodium-linux-x64-{VERSION}.tar.gz"
DESKTOP = """[Desktop Entry]
Type=Application
Name=Code
GenericName=Text Editor
Comment=Code editor (VSCodium)
Exec=/usr/bin/code %F
Icon=code
Categories=Development;IDE;TextEditor;
MimeType=text/plain;application/x-code-workspace;
StartupWMClass=VSCodium
"""

def build(ctx):
    p = os.path.join(ctx.cache, "src", f"vscodium-{VERSION}.tar.gz")
    if not os.path.exists(p):
        subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", "-o", p + ".part", URL], check=True); os.replace(p + ".part", p)
    if hashlib.sha256(open(p, "rb").read()).hexdigest() != SHA256: raise SystemExit("code: checksum mismatch")
    d = lambda *q: [{"path": x, "type": "dir", "mode": 0o755} for x in q]
    files = d("opt", "opt/code", "usr/bin", "usr/share/applications", "usr/share/pixmaps")
    with tarfile.open(p) as t:
        for m in t:
            n = m.name.lstrip("./")
            if not n or ".." in n.split("/"): continue
            if m.isdir(): files += d("opt/code/" + n)
            elif m.issym(): files.append({"path": "opt/code/" + n, "type": "symlink", "link": m.linkname})
            elif m.isfile(): files.append({"path": "opt/code/" + n, "data": t.extractfile(m).read(), "mode": m.mode & 0o777})
    icon = next(f["data"] for f in files if f["path"].endswith("resources/linux/code.png"))
    files += [{"path": "usr/bin/code", "mode": 0o755, "data": b"#!/bin/sh\nexec glibc-run /opt/code/bin/codium \"$@\"\n"},
              {"path": "usr/share/pixmaps/code.png", "data": icon}, {"path": "usr/share/applications/code.desktop", "data": DESKTOP.encode()}]
    return [{"meta": {"Package": "code", "Version": VERSION + "-r0", "Type": "legacy", "Architecture": "x86_64", "Section": "editors", "Depends": "glibc-runtime", "License": "MIT",
                      "Homepage": "https://vscodium.com", "Description": "Visual Studio Code, the free build (VSCodium)"}, "files": files}]
