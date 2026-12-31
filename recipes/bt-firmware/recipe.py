"""bt-firmware: what Bluetooth controllers want to be given, from linux-firmware,
for tnu-btd: the firmware of Intel's (from the Wireless 7260 to the BE211),
MediaTek's (that of the MT7663 is in wifi-firmware), and Atheros' AR3011, the
patches for the ROM of Realtek's, Qualcomm's and Atheros' AR3012. Broadcom's
may not be passed on.

Every file is redistributable (see the licence files in the package) and
pinned: SHA256SUMS next to this recipe holds the checksum of each path at the
tag. `python3 recipes/bt-firmware/recipe.py --pin` downloads the files and
writes it anew after TAG or FILES changed.
"""
import concurrent.futures, hashlib, os, subprocess, sys

TAG = "20261124"
# (the mirror its makers work with: git.kernel.org asks for a browser now)
BASE = "https://gitlab.com/kernel-firmware/linux-firmware/-/raw/" + TAG + "/{}"
HERE = os.path.dirname(os.path.abspath(__file__))

# name below intel/ -> other names of it
INTEL = {"11-5": (), "12-16": (), "17-16-1": ("17-2",), "18-16-1": ("18-2",), "17-0-1": ("17-1",), "18-0-1": ("18-1",),
         "20-0-3": (), "20-1-3": (), "20-1-4": (),
         "19-0-4": ("19-0-0", "19-0-1", "19-0-3", "19-16-4", "19-32-1", "19-32-0", "19-32-4", "19-240-1", "19-240-4"),
         "0041-0041": (), "0040-0041": ("0040-4150", "0040-1050"), "1040-0041": ("1040-4150", "1040-1050"),
         "0040-1020": ("0040-2120",), "1040-1020": ("1040-2120",),
         "0093-0041": (), "0093-4150": (), "0093-1050": (), "0291-0291": (), "0093-0291": (),
         "0180-0041": (), "0180-4150": (), "0180-1050": ()}
# path in linux-firmware -> names below /lib/firmware
FILES = {f"intel/ibt-{n}.{e}": [f"intel/ibt-{x}.{e}" for x in (n, *o)] for n, o in INTEL.items() for e in ("sfi", "ddc")}
# the ones that load in two steps, and the patches for those with a ROM
TWICE = {"00a0-0041": ("pci",), "00a0-01a1": ("pci",), "00a0-0291": ("pci",), "0190-0041": ("pci", "usb"), "0190-0291": ("", "pci", "usb"), "02a2-01a1": ("",), "1190-0041": ("pci", "usb"), "1190-01a1": ("pci",)}
for n, kinds in TWICE.items():
    for f in [f"ibt-{n}-iml.sfi"] + [f"ibt-{n}{k and '-' + k}.{e}" for k in kinds for e in ("sfi", "ddc")]: FILES["intel/" + f] = ["intel/" + f]
for n in ("7", "7.10-fw-1.0.1.2d.d", "7.10-fw-1.0.2.3.d", "7.10-fw-1.80.1.2d.d", "7.10-fw-1.80.2.3.d", "8", "8.10-fw-1.10.2.27.d", "8.10-fw-1.10.3.11.e", "8.10-fw-22.50.19.14.f"): FILES[f"intel/ibt-hw-37.{n}.bseq"] = [f"intel/ibt-hw-37.{n}.bseq"]
CONFIG = {"rtl8723bs": ("rtl8723b",), "rtl8821c": ("rtl8821c", "rtl8821a", "rtl8723d"), "rtl8822b": ("rtl8822b",),
          "rtl8761bu": ("rtl8761bu", "rtl8761a", "rtl8822cu", "rtl8852au", "rtl8852bu", "rtl8852cu", "rtl8851bu", "rtl8852btu"), "rtl8761cu": ("rtl8761cu",), "rtl8922au": ("rtl8922au",)}
for f, names in CONFIG.items(): FILES[f"rtl_bt/{f}_config.bin"] = [f"rtl_bt/{x}_config.bin" for x in names]
for x in sorted(sum(CONFIG.values(), ())): FILES[f"rtl_bt/{x}_fw.bin"] = [f"rtl_bt/{x}_fw.bin"]
FILES["rtl_bt/rtl8852cu_fw_v2.bin"] = ["rtl_bt/rtl8852cu_fw_v2.bin"]
for n in ("BT_RAM_CODE_MT7902_1_1_hdr", "BT_RAM_CODE_MT7922_1_1_hdr", "BT_RAM_CODE_MT7961_1_2_hdr", "BT_RAM_CODE_MT7961_1a_2_hdr", "mt7925/BT_RAM_CODE_MT7925_1_1_hdr", "mt7668pr2h"): FILES[f"mediatek/{n}.bin"] = [f"mediatek/{n}.bin"]
# Qualcomm: a patch for each ROM; the settings, and the boards that have the same ones
for rom, more in {"00000200": ("00000201",), "00000300": (), "00000302": (), "00130200": (), "00130201": (), "00190200": ()}.items(): FILES[f"qca/rampatch_usb_{rom}.bin"] = [f"qca/rampatch_usb_{r}.bin" for r in (rom, *more)]
SETTINGS = {"00000200": (), "00000300": (), "00000302": (), "00130200": ("0106", "0109"), "00130200_0104": ("0105", "0110"), "00130200_0107": (), "00130201": ("010a", "010b", "0303"),
            "00130201_gf": ("010a", "010b", "0303"), "00190200": ("010e", "0110", "0112"), "00190200_0104": ("0106", "0109", "010a", "010c"), "00190200_0108": (), "00190200_0111": ()}
for n, boards in SETTINGS.items(): FILES[f"qca/nvm_usb_{n}.bin"] = [f"qca/nvm_usb_{x}.bin" for x in (n, *(n.removesuffix("_0104") + "_" + b for b in boards))]
FILES["qca/nvm_usb_00000200.bin"].append("qca/nvm_usb_00000201.bin")
for n in ("rampatch_usb_00130201", "nvm_usb_00130201_030a", "nvm_usb_00130201_gf_030a"): FILES[f"qca/QCA2066/{n}.bin"] = [f"qca/QCA2066/{n}.bin"]
for rom, clocks in {"01020001": (26,), "01020200": (26, 40), "01020201": (26, 40), "11020000": (40,), "11020100": (40,), "31010000": (40,), "31010100": (40,), "41020000": (40,)}.items():
    for f in [f"ar3k/AthrBT_0x{rom}.dfu"] + [f"ar3k/ramps_0x{rom}_{c}.dfu" for c in clocks]: FILES[f] = [f]
FILES["ath3k-1.fw"] = ["ath3k-1.fw"]
LICENCES = ["LICENSES/" + n for n in ("LICENCE.ibt_firmware", "LICENCE.rtlwifi_firmware.txt", "LICENCE.mediatek", "LICENCE.atheros_firmware", "LICENSE.QualcommAtheros_ath10k", "NOTICE.qca")] 

def sums():
    return dict(reversed(l.split("  ", 1)) for l in open(os.path.join(HERE, "SHA256SUMS")).read().splitlines() if l)

def fetch(cache, path, sha):
    p = os.path.join(cache, "src", "linux-firmware-" + TAG, path)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "Mozilla/5.0 (compatible; build-script)", "-o", p + ".part", BASE.format(path)], check=True)
        os.replace(p + ".part", p)
    data = open(p, "rb").read()
    if sha is not None and hashlib.sha256(data).hexdigest() != sha:
        os.remove(p)
        raise SystemExit(f"bt-firmware: checksum mismatch for {path}")
    return data

def build(ctx):
    want = sums()
    paths = list(FILES) + LICENCES
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        data = dict(zip(paths, ex.map(lambda p: fetch(ctx.cache, p, want[p]), paths)))
    doc = "usr/share/doc/bt-firmware"
    files = [{"path": d, "type": "dir", "mode": 0o755} for d in ("lib", "lib/firmware", *("lib/firmware/" + d for d in ("intel", "rtl_bt", "mediatek", "mediatek/mt7925", "qca", "qca/QCA2066", "ar3k")), doc)]
    for p, names in FILES.items():
        for i, n in enumerate([names] if isinstance(names, str) else names):
            if i == 0: files.append({"path": "lib/firmware/" + n, "data": data[p]})
            else: files.append({"path": "lib/firmware/" + n, "type": "symlink", "link": os.path.basename(names[0])})
    for p in LICENCES: files.append({"path": f"{doc}/{p.removeprefix('LICENSES/').replace('/', '-')}", "data": data[p]})
    return [{
        "meta": {"Package": "bt-firmware", "Version": TAG + "-r1", "Type": "legacy", "Architecture": "all", "Section": "kernel",
                 "License": "redistributable firmware licences, see " + "/" + doc,
                 "Homepage": "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git",
                 "Description": "Firmware for the Bluetooth controllers of Intel, Realtek, MediaTek, Qualcomm and Atheros"},
        "files": files,
    }]

if __name__ == "__main__" and "--pin" in sys.argv:
    cache = os.path.join(HERE, "..", "..", ".cache")
    paths = list(FILES) + LICENCES
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        data = list(ex.map(lambda p: fetch(cache, p, None), paths))
    with open(os.path.join(HERE, "SHA256SUMS"), "w") as f:
        for p, d in zip(paths, data): f.write(f"{hashlib.sha256(d).hexdigest()}  {p}\n")
    print(len(paths), "files,", sum(map(len, data)) >> 20, "MiB")
