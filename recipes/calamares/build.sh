#!/bin/sh
# Compiles Calamares and FreeTNU's modules for it in an Alpine container.
#
# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
#
#   docker run --rm -v "$PWD":/src -w /src alpine:3.21 \
#       sh recipes/calamares/build.sh [OUTPUT DIRECTORY]
#
# Output: calamares-VER-rREL-x86_64.tar.gz (what `make install` gives, without
# development files, stripped; paths relative to /), its .sha256, a .buildinfo
# with the packages it was built with, and the upstream source it was built
# from. The configuration, the branding, the scripts and the launcher are not in
# it: recipe.py adds them.
#
# The same container packages give the same archive, byte for byte. They are
# listed in builder-packages.txt; the build stops when Alpine has others. Then
# look at the differences, copy the list the build prints there, and raise REL.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
. "$here/version"
out=${1:-$here/../../out/calamares}
work=${WORK:-/tmp/calamares-build}

URL=https://codeberg.org/Calamares/calamares/releases/download/v$VER/calamares-$VER.tar.gz
SHA256=144cbbf6bdcebfb21685950db4f0777218519df095f62f4aa392f28348110d18

# 2026-01-01, for everything that wants a date
export SOURCE_DATE_EPOCH=1767225600 LC_ALL=C TZ=UTC
umask 022

# git and tar: also used by the workflow, and so on the list
apk add --no-cache \
	git tar \
	build-base cmake samurai extra-cmake-modules gettext-dev \
	qt6-qtbase-dev qt6-qtsvg-dev qt6-qtdeclarative-dev qt6-qttools-dev \
	yaml-cpp-dev kcoreaddons-dev icu-dev libxkbcommon-dev patch

LC_ALL=C apk info -v 2>/dev/null | sort > /tmp/builder-packages.txt
if ! diff -u "$here/builder-packages.txt" /tmp/builder-packages.txt; then
	echo "The packages of the container are not those of builder-packages.txt. The new list:"
	cat /tmp/builder-packages.txt
	[ "${OTHER_PACKAGES:-no}" = yes ] || exit 1
fi

mkdir -p "$out" "$work"
out=$(cd "$out" && pwd)

# ------------------------------------------------------------------- sources
tarball=$work/calamares-$VER.tar.gz
if [ ! -f "$tarball" ]; then
	wget -O "$tarball.part" "$URL"
	mv "$tarball.part" "$tarball"
fi
echo "$SHA256  $tarball" | sha256sum -c -

rm -rf "$work/src" "$work/build" "$work/root"
mkdir -p "$work/src"
tar -xzf "$tarball" -C "$work/src" --strip-components=1

for p in "$here"/patches/*.patch; do
	patch -d "$work/src" -p1 < "$p"
done

# Two mistakes in the Italian texts: a broken tag makes the whole last page a
# heading, and "Avanti" and "Annulla" have the same shortcut, Alt+A.
sed -i -e 's|&lt;/ h1&gt;|\&lt;/h1\&gt;|' \
	-e 's|<translation>&amp;Annulla</translation>|<translation>A\&amp;nnulla</translation>|' \
	-e 's|<translation>&amp;Installa</translation>|<translation>In\&amp;stalla</translation>|' \
	-e 's|Live di %2 \.</translation>|Live di %2.</translation>|' \
	"$work/src/lang/calamares_it_IT.ts"

# FreeTNU's modules are built in the tree, like the upstream ones
cp -R "$here"/modules/* "$work/src/src/modules/"

# Only these are used (config/settings.conf); all the others are skipped.
keep=" welcome locale keyboard users summary finished tnudisk tnugpu tnuapps tnuinstall "
skip=
for d in "$work"/src/src/modules/*/; do
	m=$(basename "$d")
	case "$keep" in *" $m "*) ;; *) skip="$skip $m" ;; esac
done

# --------------------------------------------------------------------- build
flags="-O2 -ffile-prefix-map=$work=/usr/src/calamares -fstack-protector-strong -D_FORTIFY_SOURCE=2"
cmake -S "$work/src" -B "$work/build" -G Ninja \
	-DCMAKE_BUILD_TYPE=Release \
	-DCMAKE_INSTALL_PREFIX=/usr \
	-DCMAKE_INSTALL_LIBDIR=lib \
	-DCMAKE_C_FLAGS="$flags" -DCMAKE_CXX_FLAGS="$flags" \
	-DCMAKE_SHARED_LINKER_FLAGS="-Wl,--as-needed" \
	-DCMAKE_MODULE_LINKER_FLAGS="-Wl,--as-needed" \
	-DCMAKE_EXE_LINKER_FLAGS="-Wl,--as-needed" \
	-DWITH_QT6=ON -DWITH_QML=ON \
	-DWITH_PYTHON=OFF -DWITH_PYBIND11=OFF -DWITH_BOOST_PYTHON=OFF \
	-DINSTALL_POLKIT=OFF -DINSTALL_CONFIG=OFF \
	-DBUILD_TESTING=OFF -DBUILD_SCHEMA_TESTING=OFF \
	-DBUILD_CRASH_REPORTING=OFF \
	-DCMAKE_DISABLE_FIND_PACKAGE_LIBPARTED=ON \
	-DCMAKE_DISABLE_FIND_PACKAGE_LibPWQuality=ON \
	-DSKIP_MODULES="${skip# }"
cmake --build "$work/build"
root=$work/root
DESTDIR=$root cmake --install "$work/build" >/dev/null

# ------------------------------------------------------------------- helpers
private=$root/usr/lib/calamares/freetnu
mkdir -p "$private"
gcc $flags -Wall -Wextra -Wl,--as-needed -o "$private/ckbcomp" "$here/helpers/ckbcomp.c" -lxkbcommon

# translations of the modules and of the slideshow
lang=$root/usr/share/calamares/branding/freetnu/lang
mkdir -p "$lang"
for ts in "$here"/config/branding/freetnu/lang/*.ts; do
	/usr/lib/qt6/bin/lrelease -silent "$ts" -qm "$lang/$(basename "$ts" .ts).qm"
done

# ------------------------------------------------- only what runs, stripped
rm -rf "$root/usr/include" "$root/usr/lib/cmake" \
	"$root/usr/share/calamares/branding/default" \
	"$root/usr/share/applications" "$root/usr/share/man" \
	"$root/usr/share/bash-completion" "$root/usr/share/icons"
# messages of the Python modules, which are not built
rm -rf "$root/usr/share/locale"
# the development links (libcalamares.so -> libcalamares.so.3.4.3 stays only
# as the name in NEEDED)
find "$root/usr/lib" -maxdepth 1 -name 'libcalamares*.so' -type l -exec rm {} +
find "$root/usr" -type f \( -perm -100 -o -name '*.so*' \) | while read -r f; do
	case "$(head -c 4 "$f" | tail -c 3)" in ELF) strip --strip-unneeded "$f" ;; esac
done
mkdir -p "$root/usr/share/licenses/calamares"
cp "$work"/src/LICENSES/*.txt "$root/usr/share/licenses/calamares/"
chmod 644 "$root"/usr/share/licenses/calamares/*
tag=calamares-$VER-r$REL
sed -e "s|@VERSION@|$VER-r$REL|" -e "s|@VER@|$VER|" -e "s|@URL@|$URL|" -e "s|@SHA256@|$SHA256|" -e "s|@TAG@|$tag|g" \
	"$here/NOTICE" > "$root/usr/share/licenses/calamares/NOTICE"
if grep -n '@[A-Z0-9]*@' "$root/usr/share/licenses/calamares/NOTICE"; then exit 1; fi

name=calamares-$VER-r$REL-x86_64
tar --sort=name --format=ustar --owner=0 --group=0 --numeric-owner \
	--mtime="@$SOURCE_DATE_EPOCH" -C "$root" -cf - usr | gzip -9n > "$out/$name.tar.gz"
(cd "$out" && sha256sum "$name.tar.gz" > "$name.tar.gz.sha256")
{
	echo "Source: $URL"
	echo "Source-SHA256: $SHA256"
	echo "Skipped-Modules:$skip"
	echo "Packages:"
	sed 's/^/ /' /tmp/builder-packages.txt
} > "$out/$name.buildinfo"
cp "$tarball" "$out/"

tar -tzvf "$out/$name.tar.gz"
cat "$out/$name.tar.gz.sha256"
