"""bt-firmware: what Bluetooth controllers want to be given, from linux-firmware,
for tnu-btd: the firmware of Intel's (Wireless-AC 8260 to AX211 and BE200) and
the ROM patches of Realtek's.

Every file is redistributable (see the licence files in the package) and
pinned: SHA256SUMS next to this recipe holds the checksum of each path at the
tag. `python3 recipes/bt-firmware/recipe.py --pin` downloads the files and
writes it anew after TAG or FILES changed.
"""
import concurrent.futures, hashlib, os, subprocess, sys

TAG = "20261124"
BASE = "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git/plain/{}?h=" + TAG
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
CONFIG = {"rtl8723bs": ("rtl8723b",), "rtl8821c": ("rtl8821c", "rtl8821a", "rtl8723d"), "rtl8822b": ("rtl8822b",),
          "rtl8761bu": ("rtl8761bu", "rtl8761a", "rtl8822cu", "rtl8852au", "rtl8852bu", "rtl8852cu", "rtl8851bu"), "rtl8761cu": ("rtl8761cu",)}
for f, names in CONFIG.items(): FILES[f"rtl_bt/{f}_config.bin"] = [f"rtl_bt/{x}_config.bin" for x in names]
for x in sorted(sum(CONFIG.values(), ())): FILES[f"rtl_bt/{x}_fw.bin"] = [f"rtl_bt/{x}_fw.bin"]
LICENCES = ["LICENSES/LICENCE.ibt_firmware", "LICENSES/LICENCE.rtlwifi_firmware.txt"]

def sums():
    return dict(reversed(l.split("  ", 1)) for l in open(os.path.join(HERE, "SHA256SUMS")).read().splitlines() if l)

def fetch(cache, path, sha):
    p = os.path.join(cache, "src", "linux-firmware-" + TAG, path)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "4", "-A", "curl/8 (universev2 build)", "-o", p + ".part", BASE.format(path)], check=True)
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
    files = [{"path": d, "type": "dir", "mode": 0o755} for d in ("lib", "lib/firmware", "lib/firmware/intel", "lib/firmware/rtl_bt", doc)]
    for p, names in FILES.items():
        for i, n in enumerate([names] if isinstance(names, str) else names):
            if i == 0: files.append({"path": "lib/firmware/" + n, "data": data[p]})
            else: files.append({"path": "lib/firmware/" + n, "type": "symlink", "link": os.path.basename(names[0])})
    for p in LICENCES: files.append({"path": f"{doc}/{p.removeprefix('LICENSES/').replace('/', '-')}", "data": data[p]})
    return [{
        "meta": {"Package": "bt-firmware", "Version": TAG, "Type": "legacy", "Architecture": "all", "Section": "kernel",
                 "License": "redistributable firmware licences, see " + "/" + doc,
                 "Homepage": "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git",
                 "Description": "Firmware for Intel and Realtek Bluetooth controllers"},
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
