"""sof-firmware: the Sound Open Firmware for the audio DSP of Intel laptops
(Cannon Lake to Raptor Lake), which the kernel needs for the microphones in the
lid (kernel/src/drivers/sof.rs in freetnu).

The binaries signed by Intel, interface version 3, from the project's release.
"""
import hashlib, io, os, subprocess, tarfile

VERSION = "2024.09.1"
URL = f"https://github.com/thesofproject/sof-bin/releases/download/v{VERSION}/sof-bin-{VERSION}.tar.gz"
SHA256 = "a9b94d96648ab139d8270c728522d0ad7470276bc6a30efaf3752650d21e84e6"
CHIPS = ["cnl", "cfl", "cml", "icl", "jsl", "ehl", "tgl", "tgl-h", "adl", "adl-n", "adl-s", "rpl", "rpl-s"]

def build(ctx):
    p = os.path.join(ctx.cache, "src", f"sof-bin-{VERSION}.tar.gz")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", "-o", p + ".part", URL], check=True)
        os.replace(p + ".part", p)
    data = open(p, "rb").read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        os.remove(p)
        raise SystemExit("sof-firmware: checksum mismatch")
    tar = tarfile.open(fileobj=io.BytesIO(data))
    names = {n.split("/", 1)[1]: n for n in tar.getnames() if "/" in n}
    # (the entries are links to the signed images: extractfile follows them)
    get = lambda n: tar.extractfile(names[n]).read()
    doc = "usr/share/doc/sof-firmware"
    files = [{"path": d, "type": "dir", "mode": 0o755} for d in ("lib", "lib/firmware", "lib/firmware/intel", "lib/firmware/intel/sof", doc)]
    for c in CHIPS: files.append({"path": f"lib/firmware/intel/sof/sof-{c}.ri", "data": get(f"sof/sof-{c}.ri")})
    for n in ("LICENCE.Intel", "LICENCE.NXP", "Notice.NXP"):
        if n in names and "NXP" not in n: files.append({"path": f"{doc}/{n}", "data": get(n)})
    return [{
        "meta": {"Package": "sof-firmware", "Version": VERSION, "Type": "legacy", "Architecture": "all", "Section": "kernel",
                 "License": "BSD-3-Clause and Intel's firmware licence, see /" + doc,
                 "Homepage": "https://github.com/thesofproject/sof-bin",
                 "Description": "Firmware for the digital microphones of Intel laptops"},
        "files": files,
    }]
