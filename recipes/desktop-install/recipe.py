"""desktop-install, and one package desktop-NAME for every desktop it offers.

desktop-NAME holds the entry for the login screen and depends on everything
that desktop needs, so installing or removing a desktop is one package and
`tpkg autoremove`. KDE Plasma is FreeTNU's own desktop profile: tnu-setup
installs it, desktop-install only calls it.
"""
import os

VERSION = "1.0.0-r0"
HOME = "https://github.com/tnuproject/universev2"
# fonts, sound, the buses, pointer theme: what every one of them needs
COMMON = "desktop-session dbus dbus-x11 font-dejavu font-jetbrains-mono-nerd font-awesome adwaita-icon-theme shared-mime-info mesa-dri-gallium mesa-egl mesa-gbm xdg-desktop-portal-gtk pipewire wireplumber pipewire-pulse pavucontrol"
WL = "xwayland wl-clipboard grim slurp foot"
X11 = "xorg-server xinit xf86-video-fbdev xf86-input-evdev xf86-input-libinput xterm feh xsetroot"
# id: (name, kind, command, packages, description)
DESKTOPS = {
    "hyprland": ("Hyprland", "wayland", "Hyprland", f"hyprland hyprland-wallpapers waybar wofi kitty mako swww {WL}", "Tiling Wayland compositor with animations; Super+Q opens a terminal"),
    "sway": ("Sway", "wayland", "sway", f"sway swaybg swaynag swaylock swayidle waybar wofi mako xdg-desktop-portal-wlr {WL}", "Tiling Wayland compositor that reads i3's configuration"),
    "i3": ("i3", "x11", "i3", f"i3wm i3status dmenu dunst alacritty {X11}", "Tiling window manager for X11"),
    "bspwm": ("bspwm", "x11", "bspwm", f"bspwm sxhkd polybar rofi picom dunst alacritty {X11}", "Window manager for X11 that keeps windows as the leaves of a tree"),
    "xfce": ("Xfce", "x11", "startxfce4", f"xfce4 xfce4-terminal xfce4-notifyd xfce4-pulseaudio-plugin xfce4-whiskermenu-plugin xfce4-screenshooter xfce4-taskmanager thunar-archive-plugin thunar-volman mousepad ristretto papirus-icon-theme {X11}", "Light classic desktop with a panel and a menu"),
    "lxqt": ("LXQt", "x11", "startlxqt", f"lxqt-desktop openbox qterminal pcmanfm-qt papirus-icon-theme {X11}", "Light Qt desktop"),
}

def build(ctx):
    f = lambda n: open(os.path.join(ctx.dir, "files", n), "rb").read()
    d = lambda *p: [{"path": x, "type": "dir", "mode": 0o755} for x in p]
    meta = lambda n, deps, desc: {"Package": n, "Version": VERSION, "Type": "legacy", "Architecture": "all", "Section": "admin", "Depends": ", ".join(deps),
                                  "License": "BSD-2-Clause", "Homepage": HOME, "Description": desc}
    out = [{
        "meta": meta("desktop-install", [], "Guided installation and removal of desktop environments (KDE Plasma, Hyprland, Sway, i3, bspwm, Xfce, LXQt)"),
        "files": d("usr/sbin", "usr/share/desktop-install", "usr/share/man/man8") + [
            {"path": "usr/sbin/desktop-install", "data": f("desktop-install"), "mode": 0o755},
            {"path": "usr/share/desktop-install/desktops", "data": "".join(f"{i}|{n}|{k}|{t}\n" for i, (n, k, _, _, t) in DESKTOPS.items()).encode()},
            {"path": "usr/share/man/man8/desktop-install.8", "data": f("desktop-install.8")},
        ],
    }, {
        "meta": meta("desktop-session", ["greetd", "greetd-tuigreet", "dbus"], "Login screen and session start for the desktops of desktop-install"),
        "files": d("usr/libexec", "usr/share/desktop-install/skel", "usr/share/backgrounds", "etc/bootd/services", "etc/bootd/scripts", "etc/greetd") + [
            {"path": "usr/libexec/desktop-session", "data": f("desktop-session"), "mode": 0o755},
            {"path": "etc/bootd/services/80-greetd.service", "data": f("greetd.service")},
            {"path": "etc/bootd/scripts/greetd.sh", "data": f("greetd.sh")},
            {"path": "usr/share/backgrounds/freetnu.png", "data": f("wallpaper.png")},
            {"path": "usr/share/desktop-install/greetd.toml", "data": f("greetd.toml")},
        ] + ctx.tree(os.path.join(ctx.dir, "files", "skel"), "usr/share/desktop-install/skel"),
        "scripts": {"postinst": f("postinst")},
    }]
    for i, (name, kind, cmd, pkgs, text) in DESKTOPS.items():
        entry = f"[Desktop Entry]\nName={name}\nComment={text}\nExec=/usr/libexec/desktop-session {kind} {i} {cmd}\nType=Application\n"
        out.append({"meta": meta(f"desktop-{i}", (COMMON + " " + pkgs).split(), f"{name} desktop: {text}"),
                    "files": d("usr/share/desktop-install/sessions") + [{"path": f"usr/share/desktop-install/sessions/{i}.desktop", "data": entry.encode()}]})
    return out
