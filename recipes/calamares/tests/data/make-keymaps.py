#!/usr/bin/env python3
"""Writes keymaps.json, what tests/keymaps.py has to know of FreeTNU's console
keymaps, from rootfs/usr/share/vt/keymaps of the FreeTNU repository:

    python3 make-keymaps.py DIRECTORY > keymaps.json

For every keymap: the characters of the keys that write (scan codes 2-13, 16-27,
30-41, 43-53, 86) in four strings: plain, Shift, AltGr, Shift+AltGr. A space
stands for a dead key and for nothing.

SPDX-FileCopyrightText: 2026 The FreeTNU project
SPDX-License-Identifier: BSD-2-Clause
"""
import json, os, sys

CODES = [*range(2, 14), *range(16, 28), *range(30, 42), *range(43, 54), 86]

def tokens(line):
    out, i = [], 0
    while i < len(line) and line[i] != "#":
        if line[i].isspace(): i += 1; continue
        if line[i] == "'" and line[i + 2:i + 3] == "'": out.append(line[i:i + 3]); i += 3; continue
        s = i
        while i < len(line) and not line[i].isspace(): i += 1
        out.append(line[s:i])
    return out

def character(t):
    if t[0] == "'" and len(t) == 3: return t[1]
    try: n = int(t, 0)
    except ValueError: return " "
    return chr(n) if n > 32 and n != 127 else " "

maps = {}
for f in sorted(os.listdir(sys.argv[1])):
    if not f.endswith(".kbd"): continue
    keys = {}
    for line in open(os.path.join(sys.argv[1], f), encoding="utf-8", errors="replace"):
        t = tokens(line)
        if len(t) >= 10 and t[0].isdigit(): keys[int(t[0])] = t[1:9]
    # columns: base shift cntrl cntrl+shift alt alt+shift alt+cntrl alt+cntrl+shift
    maps[f[:-4]] = ["".join(character(keys[c][n]) if c in keys else " " for c in CODES) for n in (0, 1, 4, 5)]
print("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in maps.items()) + "\n}")
