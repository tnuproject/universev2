#!/bin/sh
# Compiles the System Settings page in an alpine:3.21 container:
#   sh recipes/kcm-freetnu-update/build.sh OUTPUT_DIRECTORY
# Output: kcm-freetnu-update-VER-rREL-x86_64.tar.gz (paths relative to /), .sha256
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/version"
mkdir -p "$1"; out=$(cd "$1" && pwd)
export SOURCE_DATE_EPOCH=1767225600 LC_ALL=C TZ=UTC
apk add --no-cache build-base cmake samurai extra-cmake-modules qt6-qtbase-dev qt6-qtdeclarative-dev kcmutils-dev kcoreaddons-dev ki18n-dev
cmake -S "$here/src" -B /tmp/kcm -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DBUILD_TESTING=OFF
cmake --build /tmp/kcm
rm -rf /tmp/kcm-root; DESTDIR=/tmp/kcm-root cmake --install /tmp/kcm --strip
f=kcm-freetnu-update-$VER-r$REL-x86_64.tar.gz
(cd /tmp/kcm-root && find . ! -type d | sort)
tar --sort=name --mtime=@$SOURCE_DATE_EPOCH --owner=0 --group=0 --numeric-owner -C /tmp/kcm-root -cf - . | gzip -n9 > "$out/$f"
cd "$out" && sha256sum "$f" | tee "$f.sha256"
