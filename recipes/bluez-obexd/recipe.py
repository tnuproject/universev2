"""bluez-obexd: nothing. FreeTNU's own tnu-obexd does this work since 0.5.19 and
is part of the base system; this empty package takes the place of BlueZ's, which
came with bluedevil before and cannot work with tnu-btd. (The file of the base
system that it had replaced comes back with it.)"""
VERSION = "5.79-r1"

def build(ctx):
    return [{
        "meta": {"Package": "bluez-obexd", "Version": VERSION, "Type": "legacy", "Architecture": "x86_64", "Section": "net", "License": "BSD-2-Clause",
                 "Homepage": "https://github.com/tnuproject/universev2",
                 "Description": "Empty: files over Bluetooth are part of the base system (tnu-obexd)"},
        "files": [],
    }]
