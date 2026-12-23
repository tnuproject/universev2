# text login screen for the desktops of desktop-install
test -x /usr/sbin/greetd || exit 0
# passwords are checked by FreeTNU, not by Linux's pam_unix
cp /usr/share/freetnu/pam.d/sddm /etc/pam.d/greetd
# installed a moment ago, on a system that had no desktop: no reboot since
if [ ! -S /run/dbus/system_bus_socket ]; then
    for s in dbus logind upower udisks nm; do bootctl start $s; done > /dev/null 2>&1
fi
sleep 1
# the greeting is the system's name, as os-release has it
name=$(sed -n 's/^PRETTY_NAME="*\([^"]*\)"*$/\1/p' /etc/os-release | tr -d "'\\\\|&")
sed "s|--greeting FreeTNU\"|--greeting '${name:-FreeTNU}'\"|" /etc/greetd/freetnu.toml > /run/greetd.toml
exec /usr/sbin/greetd --config /run/greetd.toml
