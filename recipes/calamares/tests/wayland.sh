#!/bin/sh
# The launcher as FreeTNU's live user, on a Wayland compositor without a
# screen: the installer must come up as root on the user's display.
#
# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
set -eu
shots=$1
id liveuser >/dev/null 2>&1 || adduser -D -u 1000 -h /home/liveuser liveuser
echo "liveuser ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/liveuser
install -D -m 755 "$(dirname "$0")/stubs/id" /usr/local/bin/id
run=/run/user/liveuser
mkdir -p "$run"; chown liveuser "$run"; chmod 700 "$run"
cat > /tmp/session.sh <<'S'
#!/bin/sh
# runs inside the compositor, as liveuser
id -u >/dev/null 2>&1 && touch /tmp/wayland.realid  # the stub must be in use
/usr/libexec/freetnu-installer > /tmp/wayland.log 2>&1 &
sleep 10
grim /tmp/wayland-1.png
ps -o user,args | grep '[/]usr/bin/calamares' > /tmp/wayland.ps
# Alt+W (Weiter): welcome -> location -> keyboard
for i in 1 2 3 4 5 6; do
	grep -q '^LayoutList=de$' ~/.config/kxkbrc 2>/dev/null && break
	wtype -M alt -k w -m alt; sleep 3
done
grim /tmp/wayland-2.png
cp ~/.config/kxkbrc /tmp/wayland.kxkbrc 2>/dev/null
sudo pkill -x calamares
sleep 1
S
rm -f /tmp/wayland-*.png /tmp/wayland.*
rm -rf /home/liveuser/.config
chmod 755 /tmp/session.sh
su liveuser -s /bin/sh -c "
	export XDG_RUNTIME_DIR=$run HOME=/home/liveuser LANG=de_DE.UTF-8
	export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
	export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1
	cd; timeout 120 dbus-run-session cage -- /tmp/session.sh" || true
cp /tmp/wayland-*.png "$shots/" || { cat /tmp/wayland.log; echo "FAIL: no picture"; exit 1; }
cp /tmp/wayland.log "$shots/wayland.log"
[ ! -e /tmp/wayland.realid ] || { echo "FAIL: not FreeTNU's id"; exit 1; }
cat /tmp/wayland.ps
grep -q '^root' /tmp/wayland.ps || { tail -n 40 /tmp/wayland.log; echo "FAIL: not running as root"; exit 1; }
grep -q 'eglfs\|xcb' /tmp/wayland.log && { echo "FAIL: not on Wayland"; exit 1; }
echo "kxkbrc of the live user:"; cat /tmp/wayland.kxkbrc || { echo "FAIL: the layout was not set"; exit 1; }
grep -q '^LayoutList=de$' /tmp/wayland.kxkbrc || { echo "FAIL: wrong layout"; exit 1; }
[ "$(stat -c %U /home/liveuser/.config/kxkbrc)" = liveuser ] || { echo "FAIL: wrong owner"; exit 1; }
echo "ok"
