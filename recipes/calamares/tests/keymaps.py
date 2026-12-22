#!/usr/bin/env python3
"""Compares FreeTNU's console keymap for every XKB layout (consoleKeymap() of
the tnuinstall module) with what libxkbcommon says of the layout: a password
typed on the desktop must be the same on the console.

SPDX-FileCopyrightText: 2026 The FreeTNU project
SPDX-License-Identifier: BSD-2-Clause

    keymaps.py CONFIGTEST          CONFIGTEST: the program built from probe/

It fails for a layout when another keymap has nearly all of its letters in the
right place and ours has fewer, or when a layout has no Latin letters and is not used with "us". Digits
and signs are only reported: often no keymap has them all.
"""
import ctypes as C, json, os, string, subprocess, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
# the keys of data/keymaps.json (data/make-keymaps.py)
CODES = [*range(2, 14), *range(16, 28), *range(30, 42), *range(43, 54), 86]

# Calamares' table of layouts that need another one for Latin letters
# (src/modules/keyboard/non-ascii-layouts and patches/keyboard-second-layout.patch)
WITH_US = set("""ru ua gr he ar ir iq np af am ara bd bg bt by eg et ge gn id il in jp jv kg kh kr kz la lk ma me mk mm mn mv
my pk rs sy th tj tz uz""".split())
# layouts for which another keymap has more letters, but is not better
KNOWN = {
    ("brai", ""): "Braille has no letters to type a password with",
    ("fr", "bre"): "es.acc has other letters and digits in the wrong place",
    ("it", "mac"): "QZERTY exists for the console only with French signs",
    ("no", "smi"): "x and y are on AltGr", ("no", "smi_nodeadkeys"): "x and y are on AltGr",
    ("tr", "ku"): "is.acc has fewer signs in the right place",
}

lib = C.CDLL("libxkbcommon.so.0")
class Names(C.Structure): _fields_ = [(n, C.c_char_p) for n in ("rules", "model", "layout", "variant", "options")]
for f, r, a in (("xkb_context_new", C.c_void_p, [C.c_int]), ("xkb_keymap_new_from_names", C.c_void_p, [C.c_void_p, C.POINTER(Names), C.c_int]),
                ("xkb_keymap_key_get_syms_by_level", C.c_int, [C.c_void_p, C.c_uint32, C.c_uint32, C.c_uint32, C.POINTER(C.POINTER(C.c_uint32))]),
                ("xkb_keysym_to_utf32", C.c_uint32, [C.c_uint32]), ("xkb_keymap_unref", None, [C.c_void_p])):
    getattr(lib, f).restype = r; getattr(lib, f).argtypes = a
context = lib.xkb_context_new(0)

def xkb(layout, variant):
    """{character: [(index of the key, level)...]}"""
    m = lib.xkb_keymap_new_from_names(context, C.byref(Names(b"evdev", b"pc105", layout.encode(), variant.encode(), b"")), 0)
    if not m: raise SystemExit(f"FAIL: libxkbcommon does not know {layout}({variant})")
    places = {}
    for level in range(4):
        for i, code in enumerate(CODES):
            syms = C.POINTER(C.c_uint32)()
            if lib.xkb_keymap_key_get_syms_by_level(m, code + 8, 0, level, C.byref(syms)) != 1: continue
            u = lib.xkb_keysym_to_utf32(syms[0])
            if 32 < u < 127: places.setdefault(chr(u), []).append((i, level))
    lib.xkb_keymap_unref(m)
    return places

keymaps = json.load(open(HERE + "/data/keymaps.json", encoding="utf-8"))
def wrong(places, keymap, characters):
    return "".join(c for c in characters if c in places and not any(keymaps[keymap][level][key] == c for key, level in places[c]))

layouts = []
for l in ET.parse("/usr/share/X11/xkb/rules/evdev.xml").getroot().iter("layout"):
    name = l.find("configItem/name").text
    if name == "custom": continue
    layouts += [(name, "")] + [(name, v.text) for v in l.iterfind("variantList/variant/configItem/name")]
names = subprocess.run([sys.argv[1], "keymaps"], input="".join(f"{l}\t{v}\n" for l, v in layouts), stdout=subprocess.PIPE, text=True, check=True).stdout.split()
assert len(names) == len(layouts)

failures = exact = 0
for (l, v), name in zip(layouts, names):
    what = f"{l}({v})"
    if name not in keymaps: print(f"FAIL  {what}: there is no keymap {name}"); failures += 1; continue
    own = xkb(l, v)
    missing = [c for c in string.ascii_letters if c not in own]
    if l not in WITH_US and not v and len(missing) > 26 and (l, v) not in KNOWN:
        print(f"FAIL  {what} has no Latin letters and is not used with us"); failures += 1; continue
    places = xkb("us", "") if l in WITH_US else own
    letters = wrong(places, name, string.ascii_letters)
    digits, signs = wrong(places, name, string.digits), wrong(places, name, string.punctuation)
    if not letters + digits + signs: exact += 1; continue
    best = min(keymaps, key=lambda k: [len(wrong(places, k, s)) for s in (string.ascii_letters, string.digits, string.punctuation)])
    few = len(wrong(places, best, string.ascii_letters))
    better = len(letters) > few and few <= 4  # else there is none for this layout
    known = KNOWN.get((l, v))
    if better and not known: failures += 1
    print(f"{'known' if better and known else 'FAIL ' if better else 'note '} {what} -> {name}: other places for "
          f"{letters or '-'} {digits or '-'} {signs or '-'}" + (f"; {known}" if better and known else f"; {best} would have {[len(wrong(places, best, s)) for s in (string.ascii_letters, string.digits, string.punctuation)]}"))
print(f"{len(layouts)} layouts and variants: {exact} exact for all of ASCII, {failures} failures")
sys.exit(1 if failures else 0)
