"""iwx-firmware: Intel Wi-Fi 6/6E firmware for FreeTNU's native iwx driver.

The images are Intel's iwlwifi firmware (API 77) from linux-firmware,
installed under the names OpenBSD's iwx(4) uses. Redistribution is allowed
by Intel's licence (LICENCE.iwlwifi_firmware, shipped with the package).
Downloads are pinned to a linux-firmware tag and checked against SHA-256.
"""
import hashlib, os, urllib.request

TAG = "20241210"
# (the mirror its makers work with: git.kernel.org asks for a browser now)
BASE = "https://gitlab.com/kernel-firmware/linux-firmware/-/raw/" + TAG + "/{}"
FILES = [
    ("LICENCE.iwlwifi_firmware", "16d5040c7cf851fc693b7542e20870935b99802533ea1bfd231c377a2305e5c5"),
    ("iwlwifi-Qu-b0-hr-b0-77.ucode", "fb35f94c8c5622af02928203a0113c13db1b9a5608c2d50c04437dd66b0df64c"),
    ("iwlwifi-Qu-b0-jf-b0-77.ucode", "8e4543e684fd0b954e3f5bf47cfbbd022a50ca05a0699ef3c71e975e1465db24"),
    ("iwlwifi-Qu-c0-hr-b0-77.ucode", "243c7fa6c0c4ff379d2d715d872efd5115ca6cc9cfb82c41238646a781d9e536"),
    ("iwlwifi-Qu-c0-jf-b0-77.ucode", "f369671ca0727c002f521dccb05bad1754ce9b5d0079326ed18fc561474b223f"),
    ("iwlwifi-QuZ-a0-hr-b0-77.ucode", "c02fea12eb420a15541f8f3bd0e6c75ce4e3656f3ae55efff00580992c41a307"),
    ("iwlwifi-QuZ-a0-jf-b0-77.ucode", "1cf6d9036b9d946406737551114701ce29287a79e4142c23df2f0e382685270b"),
    ("iwlwifi-cc-a0-77.ucode", "945babfcd3cc55ab453445ad1ae6ab15808c567d7ec265ac595eae6936ada003"),
    ("iwlwifi-so-a0-gf-a0-77.ucode", "87590ea9535a8939fddb296bc7622f3a900f28f47b45cb4e435a2a1d5f496ccd"),
    ("iwlwifi-so-a0-gf-a0.pnvm", "0ea5aeac107c88ff7371188d922fe5337c5060e7e1b4c65053398db798d9c0fd"),
    ("iwlwifi-so-a0-gf4-a0-77.ucode", "d945bce539ee78033a85c288da9b988b2651a1623c5f6081b7db510d3967df76"),
    ("iwlwifi-so-a0-gf4-a0.pnvm", "f0b9bfd93a17b03133129b49ac6871d47a51d4d281bf7ecb67b332f6e317fdc2"),
    ("iwlwifi-so-a0-hr-b0-77.ucode", "bed4958236366c3c451b3ec994a56b2ad83c08d70e0a1eae42fb00f2eaabbcc8"),
    ("iwlwifi-so-a0-jf-b0-77.ucode", "9dccba0a8ba98483cb8385398d013b693b5b37cbff9402763ba215cc4921386c"),
    ("iwlwifi-ty-a0-gf-a0-77.ucode", "fd8977dbfacfe50b8a6601479aa9ffd21d01e274e4a9efd13935dd9d667fd45b"),
    ("iwlwifi-ty-a0-gf-a0.pnvm", "6ec769bb51449c1f1cbb0d528d8d5f3dc89de7546274913460e11a4b0da19e6c"),
]

def iwx_name(f):
    # iwlwifi-cc-a0-77.ucode -> iwx-cc-a0-77 ; iwlwifi-ty-a0-gf-a0.pnvm -> iwx-ty-a0-gf-a0.pnvm
    if f.startswith("iwlwifi-"):
        f = "iwx-" + f[len("iwlwifi-"):]
    return f[:-len(".ucode")] if f.endswith(".ucode") else f

def fetch(ctx, name, sha):
    p = os.path.join(ctx.cache, "src", "linux-firmware-" + TAG, name)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        req = urllib.request.Request(BASE.format(name), headers={"User-Agent": "Mozilla/5.0 (compatible; build-script)"})
        with urllib.request.urlopen(req) as r, open(p + ".part", "wb") as o:
            o.write(r.read())
        os.replace(p + ".part", p)
    data = open(p, "rb").read()
    if hashlib.sha256(data).hexdigest() != sha:
        os.remove(p)
        raise SystemExit(f"iwx-firmware: checksum mismatch for {name}")
    return data

def build(ctx):
    files = [{"path": d, "type": "dir", "mode": 0o755} for d in ("lib", "lib/firmware", "lib/firmware/iwx", "usr/share/doc/iwx-firmware")]
    for name, sha in FILES:
        data = fetch(ctx, name, sha)
        if name.startswith("LICENCE"):
            files.append({"path": "usr/share/doc/iwx-firmware/" + name, "data": data})
        else:
            files.append({"path": "lib/firmware/iwx/" + iwx_name(name), "data": data})
    return [{
        "meta": {"Package": "iwx-firmware", "Version": TAG, "Type": "legacy", "Architecture": "all", "Section": "kernel",
                 "License": "Intel firmware licence (redistributable, see LICENCE.iwlwifi_firmware)",
                 "Homepage": "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git",
                 "Description": "Firmware for Intel Wi-Fi 6/6E AX200, AX201, AX210, AX211 and 9560 adapters (iwx driver)"},
        "files": files,
        "scripts": {"postinst": "#!/bin/tsh\necho '  iwx-firmware: the Intel adapter starts within a few seconds; check with: wifi'\n"},
    }]
