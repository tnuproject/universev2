#!/bin/sh
# Installs the package's files in this container (archlinux:base-devel, as root) and
# tests the real installer with stub tools.
#
# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
#
#   tests/run.sh TARBALL DIRECTORY FOR THE PICTURES
#
# The libraries are installed from the names in the package's Depends, so the
# test also shows that they are complete.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
recipe=$(dirname "$here")
tarball=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shots=$2
mkdir -p "$shots"; shots=$(cd "$shots" && pwd)
T=/tmp/tnu-test
export PYTHONDONTWRITEBYTECODE=1

pacman -Syu --noconfirm --needed python >/dev/null
echo "== dependencies"
deps=$(cd "$recipe/../../tools" && python3 - "$recipe" "$tarball" <<'P'
import sys
sys.path[:0] = [".", sys.argv[1]]
import cachyos, recipe
files = recipe.assemble(open(sys.argv[2], "rb").read())
deps = recipe.depends(files)
# every library is in the closure of what universev2 ports?
pkgs, prov = cachyos.load_index()
roots = [l.split("#")[0].split(":")[0].strip() for l in open("../packages.list")]
have = set(cachyos.closure([r for r in roots if r in pkgs], pkgs, prov))
missing = [d for d in deps if d in pkgs and d not in have]
deps = [d for d in deps if d in pkgs]
print(" ".join(deps))
print("not ported by packages.list:", missing or "nothing", file=sys.stderr)
sys.exit(1 if missing else 0)
P
)
echo "Depends: $deps"
# shellcheck disable=SC2086
pacman -S --noconfirm --needed $deps >/dev/null
python3 "$recipe/recipe.py" install "$tarball" /
echo "== libraries"
for f in /usr/bin/calamares /usr/lib/libcalamares*.so.* /usr/lib/calamares/modules/*/*.so /usr/lib/calamares/freetnu/ckbcomp; do
	if ldd "$f" 2>&1 | grep -i "error\|not found"; then echo "FAIL: $f"; exit 1; fi
done
echo "all resolved"

echo "== tools for the test"
pacman -S --noconfirm --needed cmake ninja qt6-base qt6-tools xorg-server-xvfb xdotool \
	openbox imagemagick xorg-setxkbmap xorg-xprop dbus sudo cage grim wtype kconfig desktop-file-utils tzdata >/dev/null
cmake -S "$here/probe" -B /tmp/probe-build -G Ninja >/dev/null
cmake --build /tmp/probe-build
mkdir -p /tmp/tnu-plugins/generic
cp /tmp/probe-build/libtnuprobe.so /tmp/tnu-plugins/generic/

echo "== desktop entries"
desktop-file-validate /usr/share/applications/freetnu-installer.desktop
desktop-file-validate /usr/share/applications/io.calamares.calamares.desktop

echo "== translations"
# every string of the sources is in the .ts file, translated
mkdir -p /tmp/ts
cp "$recipe/config/branding/freetnu/lang/calamares-freetnu_it.ts" /tmp/ts/it.ts
/usr/lib/qt6/bin/lupdate -silent -locations none "$recipe/modules" "$recipe/config/branding/freetnu/show.qml" -ts /tmp/ts/it.ts
if grep -n 'type="unfinished"' -B3 /tmp/ts/it.ts; then echo "FAIL: untranslated strings"; exit 1; fi
if grep -n 'type="vanished"\|type="obsolete"' -B3 /tmp/ts/it.ts; then echo "FAIL: strings that are not used"; exit 1; fi
echo "complete"

echo "== configuration file, keymaps"
/tmp/probe-build/configtest check
keymap() { r=$(/tmp/probe-build/configtest keymap "$1" "$2"); echo "$1($2) -> $r"; [ "$r" = "$3" ] || { echo "FAIL: expected $3"; exit 1; }; }
keymap it "" it; keymap it winkeys it; keymap us "" us; keymap us intl us.intl.acc; keymap gb "" uk
keymap de nodeadkeys de.noacc; keymap fr bepo fr.bepo; keymap us colemak_dh_iso colemak-dh.acc
keymap ch fr ch-fr.acc; keymap latam "" latinamerican.acc; keymap xx yy us; keymap us dvorak us.dvorak
keymap ru phonetic_dvorak ru.win; keymap cz "" centraleuropean; keymap sk qwerty sk; keymap hu "" hu.102
keymap hu 101_qwerty_comma_dead hu.101; keymap de qwerty us.intl.acc; keymap pl qwertz hr
# every layout: tests/keymaps.py, in its own job

echo "== keyboard helpers"
/usr/lib/calamares/freetnu/ckbcomp -model pc106 -layout it -compact | sed -n '16,20p;40p'
[ "$(/usr/lib/calamares/freetnu/ckbcomp -layout it | sed -n 26p | cut -d' ' -f1-5)" = "keycode 26 = U+00e8 U+00e9" ]
if /usr/lib/calamares/freetnu/ckbcomp -layout nonsense 2>/dev/null; then echo "FAIL"; exit 1; fi

# what Calamares reads when the installer starts again: one layout, the user's
mkdir -p /tmp/kbd
layout() { r=$(TNU_LIVE_USER=x TNU_RUNTIME=/tmp/kbd TNU_LIVE_LAYOUT="$2" /usr/lib/calamares/freetnu/setxkbmap -print | cut -d'"' -f2); echo "'$2' -> $r"; [ "$r" = "pc+$1+inet(evdev)" ] || { echo "FAIL: expected $1"; exit 1; }; }
layout ru "us,ru ,"; layout "ru(phonetic)" "us,ru ,phonetic"; layout it "it"; layout "de(nodeadkeys)" "de nodeadkeys"
layout it "it,us"; layout us "us"; layout us ""
echo "us,ru ,phonetic" > /tmp/kbd/keyboard; layout "ru(phonetic)" "it"; rm -r /tmp/kbd

# ---------------------------------------------------------- a FreeTNU to test
install -D -m 755 "$here/stubs/sysinstall" /usr/sbin/sysinstall
install -D -m 755 "$here/stubs/invidio" /usr/bin/invidio
install -D -m 644 "$here/stubs/optimus.tsv" /usr/share/tnu-test/optimus.tsv
install -D -m 755 "$here/stubs/tnu-setup" /usr/bin/tnu-setup
rm -f /sbin/reboot; install -m 755 "$here/stubs/reboot" /sbin/reboot
# GitHub's runner looks at it to choose its programs: put it back at the end
[ -e /tmp/os-release ] || cp -L /etc/os-release /tmp/os-release
trap 'rm -f /etc/os-release; cp /tmp/os-release /etc/os-release' EXIT
rm -f /etc/os-release
cat > /etc/os-release <<'O'
NAME="FreeTNU"
VERSION="0.6.0 (Genesis)"
ID=freetnu
VERSION_ID=0.6.0
PRETTY_NAME="FreeTNU 0.6.0 Genesis"
O
mkdir -p "$T"

echo "== not on a live system"
rm -rf /etc/freetnu
if DISPLAY=:9 LANG=it_IT.UTF-8 /usr/libexec/freetnu-installer; then echo "FAIL: it started"; exit 1; fi
[ ! -e /run/freetnu-installer ] || { echo "FAIL: it did something"; exit 1; }
mkdir -p /etc/freetnu; touch /etc/freetnu/live

mkdir -p /run/dbus; dbus-uuidgen --ensure
dbus-daemon --system --fork --nopidfile

result=0
Xvfb :9 -screen 0 1280x800x24 >/dev/null 2>&1 &
xvfb=$!
export DISPLAY=:9
sleep 2
openbox >/dev/null 2>&1 &
wm=$!
sleep 1
xdotool --version
for s in ${SCENARIOS:-italian failure notools changed russian killed}; do
	echo "== scenario: $s"
	setxkbmap us
	if ! python3 "$here/drive.py" "$s" "$shots"; then
		result=1
		tail -n 60 "$shots/$s.log" || true
		pkill -x calamares || true
	fi
	rm -rf /root/.config/calamares* /root/.cache/calamares
done
kill $wm $xvfb
unset DISPLAY

echo "== launcher on Wayland, started by the live user"
sh "$here/wayland.sh" "$shots" || result=1
exit $result
