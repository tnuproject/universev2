#!/bin/sh
# Compiles three printer drivers CachyOS has no packages of, in an
# archlinux:base-devel container, from the sources Debian keeps:
#   sh recipes/printer-drivers/build.sh OUTPUT_DIRECTORY
# Output: printer-drivers-VER-rREL-x86_64.tar.gz (NAME/usr/...), .sha256
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/version"
mkdir -p "$1"; out=$(cd "$1" && pwd)
export SOURCE_DATE_EPOCH=1767225600 LC_ALL=C TZ=UTC
pacman -Syu --noconfirm --needed cmake ninja cups jbigkit ghostscript
w=/tmp/printers; rm -rf $w; mkdir -p $w/root; cd $w
get() { # NAME VERSION SHA-256 PATH
    curl -sSfL --retry 5 "https://deb.debian.org/debian/pool/main/$4/$1/$1_$2.orig.tar.gz" -o $1.tar.gz
    echo "$3  $1.tar.gz" | sha256sum -c
    mkdir $1; tar xzf $1.tar.gz -C $1 --strip-components=1
}
get brlaser $BRLASER 16dae855aa7fff0eef0c05398fab37678243d7d610fa5f9af0d3a2cc9bf08cb0 b
get splix $SPLIX b672501f16f07f3c43543708248b789d15467eacfe18f25ab8f83f0209da1f8a s
get epson-inkjet-printer-escpr $ESCPR 05bba6cfff028b46272d8d430dd421491c0c71b9f813ba33d611e3a3dcaa138e e

cmake -S brlaser -B b1 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build b1; DESTDIR=$w/root/brlaser cmake --install b1 --strip

make -C splix DRV_ONLY=1 CUPSFILTER=/usr/lib/cups/filter
make -C splix/ppd drv
make -C splix DRV_ONLY=1 CUPSFILTER=/usr/lib/cups/filter DESTDIR=$w/root/splix install

(cd epson-inkjet-printer-escpr && autoreconf -fi
 ./configure --prefix=/usr --disable-static --with-cupsfilterdir=/usr/lib/cups/filter --with-cupsppddir=/usr/share/ppd CFLAGS="-O2 -std=gnu17 -Wno-implicit-function-declaration -Wno-implicit-int -Wno-incompatible-pointer-types"
 make; make DESTDIR=$w/root/epson-inkjet-printer-escpr install)
find root -name '*.la' -delete; find root -name '*.ppd' -exec gzip -n9 {} +
find root -type f \( -path '*/filter/*' -o -name '*.so*' \) -exec strip --strip-unneeded {} +
for p in brlaser splix epson-inkjet-printer-escpr; do
    d=root/$p/usr/share/licenses/$p; mkdir -p $d; cp $p/COPYING $d/
    for f in root/$p/usr/lib/cups/filter/*; do echo "== $f"; ldd $f; done
    find root/$p -type f | wc -l
done
f=printer-drivers-$VER-r$REL-x86_64.tar.gz
tar --sort=name --mtime=@$SOURCE_DATE_EPOCH --owner=0 --group=0 --numeric-owner -C root -cf - . | gzip -n9 > "$out/$f"
cd "$out" && sha256sum "$f" | tee "$f.sha256"
