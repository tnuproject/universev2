"""wifi-firmware: firmware from linux-firmware for the wireless and wired
drivers FreeTNU takes from OpenBSD and Linux, under the names those drivers
ask for.

Every file is redistributable (see the licence files in the package) and
pinned: SHA256SUMS next to this recipe holds the checksum of each path at the
tag. `python3 recipes/wifi-firmware/recipe.py --pin` downloads the files and
writes it anew after TAG or FILES changed.

Not here, because nobody may redistribute it: ipw(4) and iwi(4) (Intel
2100/2200/2915), malo(4), acx(4), pgt(4), Apple's Broadcom chips.
"""
import concurrent.futures, hashlib, os, subprocess, sys

TAG = "20261124"
# (the mirror its makers work with: git.kernel.org asks for a browser now)
BASE = "https://gitlab.com/kernel-firmware/linux-firmware/-/raw/" + TAG + "/{}"
HERE = os.path.dirname(os.path.abspath(__file__))
I = "intel/iwlwifi/iwlwifi-"

# path in linux-firmware -> name below /lib/firmware
FILES = {
    # wpi, iwn: Intel 3945 to 6000
    I + "3945-2.ucode": "wpi-3945abg", I + "4965-2.ucode": "iwn-4965",
    I + "1000-5.ucode": "iwn-1000", I + "105-6.ucode": "iwn-105", I + "135-6.ucode": "iwn-135",
    I + "2000-6.ucode": "iwn-2000", I + "2030-6.ucode": "iwn-2030", I + "5000-5.ucode": "iwn-5000",
    I + "5150-2.ucode": "iwn-5150", I + "6000-4.ucode": "iwn-6000", I + "6000g2a-6.ucode": "iwn-6005",
    I + "6000g2b-6.ucode": "iwn-6030", I + "6050-5.ucode": "iwn-6050",
    # iwm: Intel 7000 to 9000
    I + "3160-17.ucode": "iwm-3160-17", I + "3168-29.ucode": "iwm-3168-29", I + "7260-17.ucode": "iwm-7260-17",
    I + "7265-17.ucode": "iwm-7265-17", I + "7265D-29.ucode": "iwm-7265D-29", I + "8000C-36.ucode": "iwm-8000C-36",
    I + "8265-36.ucode": "iwm-8265-36", I + "9000-pu-b0-jf-b0-46.ucode": "iwm-9000-46",
    I + "9260-th-b0-jf-b0-46.ucode": "iwm-9260-46",
    # iwx: what iwx-firmware does not have, Meteor Lake and later
    I + "ma-b0-hr-b0-89.ucode": "iwx-ma-b0-hr-b0-89", I + "ma-b0-gf-a0-89.ucode": "iwx-ma-b0-gf-a0-89",
    I + "ma-b0-gf-a0.pnvm": "iwx-ma-b0-gf-a0.pnvm", I + "ma-b0-gf4-a0-89.ucode": "iwx-ma-b0-gf4-a0-89",
    I + "ma-b0-gf4-a0.pnvm": "iwx-ma-b0-gf4-a0.pnvm", I + "bz-b0-gf-a0-100.ucode": "iwx-bz-b0-gf-a0-100",
    I + "bz-b0-gf-a0.pnvm": "iwx-bz-b0-gf-a0.pnvm",
    # mwx: MediaTek MT7921, MT7922, MT7925
    "mediatek/WIFI_MT7922_patch_mcu_1_1_hdr.bin": "mwx-mt7922_patch_mcu_1_1_hdr",
    "mediatek/WIFI_RAM_CODE_MT7922_1.bin": "mwx-mt7922_ram_code_1",
    "mediatek/WIFI_MT7961_patch_mcu_1_2_hdr.bin": "mwx-mt7961_patch_mcu_1_2_hdr",
    "mediatek/WIFI_RAM_CODE_MT7961_1.bin": "mwx-mt7961_ram_code_1",
    "mediatek/WIFI_MT7961_patch_mcu_1a_2_hdr.bin": "mwx-mt7961_patch_mcu_1a_2_hdr",
    "mediatek/WIFI_RAM_CODE_MT7961_1a.bin": "mwx-mt7961_ram_code_1a",
    "mediatek/mt7925/WIFI_MT7925_PATCH_MCU_1_1_hdr.bin": "mwx-mt7925_patch_mcu_1_1_hdr",
    "mediatek/mt7925/WIFI_RAM_CODE_MT7925_1_1.bin": "mwx-mt7925_ram_code_1_1",
    # bwfm: Broadcom FullMAC on PCIe
    "brcm/brcmfmac4350c2-pcie.bin": "brcmfmac4350c2-pcie.bin", "brcm/brcmfmac4350-pcie.bin": "brcmfmac4350-pcie.bin",
    "brcm/brcmfmac43602-pcie.bin": "brcmfmac43602-pcie.bin", "brcm/brcmfmac4371-pcie.bin": "brcmfmac4371-pcie.bin",
    "brcm/brcmfmac4358-pcie.bin": "brcmfmac4358-pcie.bin", "brcm/brcmfmac4366b-pcie.bin": "brcmfmac4366b-pcie.bin",
    "brcm/brcmfmac4366c-pcie.bin": "brcmfmac4366c-pcie.bin",
    "cypress/cyfmac43570-pcie.bin": "brcmfmac43570-pcie.bin", "cypress/cyfmac43570-pcie.clm_blob": "brcmfmac43570-pcie.clm_blob",
    "cypress/cyfmac54591-pcie.bin": "brcmfmac54591-pcie.bin", "cypress/cyfmac54591-pcie.clm_blob": "brcmfmac54591-pcie.clm_blob",
    "cypress/cyfmac4356-pcie.bin": "brcmfmac4356-pcie.bin", "cypress/cyfmac4356-pcie.clm_blob": "brcmfmac4356-pcie.clm_blob",
    # bwfm on USB
    "brcm/brcmfmac43143.bin": "brcmfmac43143.bin", "brcm/brcmfmac43236b.bin": "brcmfmac43236b.bin",
    "brcm/brcmfmac43242a.bin": "brcmfmac43242a.bin", "brcm/brcmfmac43569.bin": "brcmfmac43569.bin",
    # USB adapters: athn (AR9271, AR7010), otus (AR9170), uath (AR5523), mtw (MT7601U, MT7610U)
    "ath9k_htc/htc_9271-1.4.0.fw": "athn-open-ar9271", "ath9k_htc/htc_7010-1.4.0.fw": "athn-open-ar7010",
    "ar9170-2.fw": "otus-init", "ar9170-1.fw": "otus-main", "ar5523.bin": "uath-ar5523",
    "mediatek/mt7601u.bin": "mtw-mt7601u", "mediatek/mt7610u.bin": "mtw-mt7610u",
    "mediatek/mt7662u.bin": "mtw-mt7662u", "mediatek/mt7662u_rom_patch.bin": "mtw-mt7662u_rom_patch",
    # ice: Intel E800 Ethernet
    "intel/ice/ddp/ice-1.3.43.0.pkg": "ice-ddp",
}
# qwx, qwz: Qualcomm Wi-Fi 6 and 7
for d, names, dirs in (("ath11k/WCN6855/hw2.0", ("amss", "board-2", "m3", "regdb"), ("qwx-wcn6855-hw2.0", "qwx-wcn6855-hw2.1")),
                       ("ath11k/QCA6390/hw2.0", ("amss", "board-2", "m3"), ("qwx-qca6390-hw2.0",)),
                       ("ath11k/QCN9074/hw1.0", ("amss", "board-2", "m3"), ("qwx-qcn9074-hw1.0",)),
                       ("ath11k/QCA6698AQ/hw2.1", ("amss", "board-2", "m3"), ("qwx-qca6698aq-hw2.1",)),
                       ("ath11k/QCA2066/hw2.1", ("amss", "board-2", "m3"), ("qwx-qca2066-hw2.1",)),
                       ("ath12k/WCN7850/hw2.0", ("amss", "board-2", "m3"), ("qwz-wcn7850-hw2.0",))):
    for n in names: FILES[f"{d}/{n}.bin"] = [f"{x}-{n}" for x in dirs]
# Linux's drivers ask for the names of linux-firmware
for p in list(FILES):
    if p.startswith("mediatek/") and "WIFI_" in p: FILES[p] = [FILES[p], p]
# rtw88, rtw89: Realtek Wi-Fi 5 to 7 (of each the newest format that the driver knows)
for n in ("8703b", "8723b", "8723d", "8812a", "8814a", "8821a", "8821c", "8822b", "8822c"): FILES[f"rtw88/rtw{n}_fw.bin"] = f"rtw88/rtw{n}_fw.bin"
for n in ("8851b_fw", "8852a_fw", "8852b_fw-1", "8852bt_fw", "8852c_fw-2", "8922a_fw-4"): FILES[f"rtw89/rtw{n}.bin"] = f"rtw89/rtw{n}.bin"
# mt76: MT7612, MT7615, MT7663 (MT7603's is not in linux-firmware)
for n in ("mt7662", "mt7662_rom_patch"): FILES[f"mediatek/{n}.bin"] = f"{n}.bin"
for n in ("mt7615_n9", "mt7615_cr4", "mt7615_rom_patch", "mt7663pr2h", "mt7663_n9_v3", "mt7663pr2h_rebb", "mt7663_n9_rebb"): FILES[f"mediatek/{n}.bin"] = f"mediatek/{n}.bin"
# MT7610, MT7630, MT7650
for n in ("mt7610e", "mt7650e"): FILES[f"mediatek/{n}.bin"] = f"mediatek/{n}.bin"
FILES["mediatek/mt7610u.bin"] = [FILES["mediatek/mt7610u.bin"], "mediatek/mt7610u.bin"]
# MT7902 (Wi-Fi 6E) and MT7927 (Wi-Fi 7; its firmware has the name of another chip)
for n in ("WIFI_MT7902_patch_mcu_1_1_hdr", "WIFI_RAM_CODE_MT7902_1", "mt7927/WIFI_MT6639_PATCH_MCU_2_1_hdr", "mt7927/WIFI_RAM_CODE_MT6639_2_1"): FILES[f"mediatek/{n}.bin"] = f"mediatek/{n}.bin"
# iwlwifi: Intel Wi-Fi 7 (BE200 and the ones in Lunar, Arrow and Panther Lake)
for n in ("gl-c0-fm-c0-c101.ucode", "gl-c0-fm-c0.pnvm", "bz-b0-fm-c0-c101.ucode", "bz-b0-fm-c0.pnvm", "bz-b0-hr-b0-100.ucode", "bz-b0-hr-b0.pnvm",
          "sc-a0-wh-b0-c101.ucode", "sc-a0-fm-c0-c101.ucode", "sc-a0-gf-a0-100.ucode"): FILES[I + n] = "iwlwifi-" + n
for n in ("bz-b0-gf-a0-100.ucode", "bz-b0-gf-a0.pnvm"): FILES[I + n] = [FILES[I + n], "iwlwifi-" + n]
# brcmsmac: Broadcom BCM4313, 43224, 43225
for n in ("bcm43xx-0", "bcm43xx_hdr-0"): FILES[f"brcm/{n}.fw"] = f"brcm/{n}.fw"
# Realtek RTL8723BE, 8812AE, 8821AE, 8192EE; 8192FU, 8188GU (8710BU, from two makers)
for n in ("rtl8723befw_36", "rtl8812aefw", "rtl8821aefw_29", "rtl8192eu_nic", "rtl8192fufw", "rtl8710bufw_SMIC", "rtl8710bufw_UMC"): FILES[f"rtlwifi/{n}.bin"] = f"rtlwifi/{n}.bin"
# ath10k: Qualcomm Atheros Wi-Fi 5
ATH10K = {"QCA988X/hw2.0": ("board", "firmware-5"), "QCA9887/hw1.0": ("board", "firmware-5"), "QCA6174/hw2.1": ("board", "board-2", "firmware-5"),
          "QCA6174/hw3.0": ("board", "board-2", "firmware-6"), "QCA9377/hw1.0": ("board", "board-2", "firmware-5", "firmware-6")}
for d, names in ATH10K.items():
    for n in names: FILES[f"ath10k/{d}/{n}.bin"] = f"ath10k/{d}/{n}.bin"
# cxgbe: Chelsio T4, T5, T6 (asked for only by a card whose own is too old); rtl8192se: Realtek RTL8191SE, 8192SE
for n in "456": FILES[f"cxgb4/t{n}fw-1.27.5.0.bin"] = f"cxgb4/t{n}fw.bin"
FILES["rtlwifi/rtl8192sefw.bin"] = "rtlwifi/rtl8192sefw.bin"
LICENCES = ["LICENSES/" + x for x in ("LICENCE.chelsio_firmware", "LICENCE.iwlwifi_firmware", "LICENCE.mediatek", "LICENSE.QualcommAtheros_ath10k",
            "LICENCE.broadcom_bcm43xx", "LICENCE.cypress", "LICENSE.ice",
            "LICENCE.atheros_firmware", "LICENCE.ralink_a_mediatek_company_firmware", "LICENCE.open-ath9k-htc-firmware")] + ["ath11k/WCN6855/hw2.0/Notice.txt", "ath11k/QCA6390/hw2.0/Notice.txt", "ath11k/QCN9074/hw1.0/Notice.txt", "ath11k/QCA6698AQ/hw2.1/Notice.txt",
            "ath11k/QCA2066/hw2.1/Notice.txt", "ath12k/WCN7850/hw2.0/Notice.txt", "LICENSES/LICENCE.rtlwifi_firmware.txt"] + [
            f"ath10k/{d}/notice_ath10k_{n}.txt" for d, names in ATH10K.items() for n in names if n.startswith("firmware")]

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
        raise SystemExit(f"wifi-firmware: checksum mismatch for {path}")
    return data

def build(ctx):
    want = sums()
    paths = list(FILES) + LICENCES
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        data = dict(zip(paths, ex.map(lambda p: fetch(ctx.cache, p, want[p]), paths)))
    doc = "usr/share/doc/wifi-firmware"
    every = [n for x in FILES.values() for n in ([x] if isinstance(x, str) else x)]
    dirs = {"lib/firmware/" + "/".join(n.split("/")[:i]) for n in every for i in range(1, n.count("/") + 1)}
    files = [{"path": d, "type": "dir", "mode": 0o755} for d in ("lib", "lib/firmware", *sorted(dirs), doc)]
    for p, names in FILES.items():
        for i, n in enumerate([names] if isinstance(names, str) else names):
            if i == 0: files.append({"path": "lib/firmware/" + n, "data": data[p]})
            else: files.append({"path": "lib/firmware/" + n, "type": "symlink", "link": os.path.relpath(names[0], os.path.dirname(n) or ".")})
    for p in LICENCES: files.append({"path": f"{doc}/{p.removeprefix('LICENSES/').replace('/', '-')}", "data": data[p]})
    return [{
        "meta": {"Package": "wifi-firmware", "Version": TAG + "-r4", "Type": "legacy", "Architecture": "all", "Section": "kernel",
                 "License": "redistributable firmware licences, see " + "/" + doc,
                 "Homepage": "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git",
                 "Description": "Firmware for Intel, Realtek, MediaTek, Qualcomm and Broadcom Wi-Fi cards and Intel E800 Ethernet"},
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
