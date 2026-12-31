# tuxjail — Linux subsystems on FreeTNU

`tuxjail` installs complete Linux distribution userlands next to FreeTNU and
runs their programs **natively**: the FreeTNU kernel implements the Linux
x86_64 system-call ABI, so unmodified Linux ELF binaries
execute directly — no virtual machine and no instruction emulation.

```
sudo tuxjail install arch            # Arch Linux (pacman), a 64-bit PC only
sudo tuxjail install ubuntu          # Ubuntu 24.04 base (glibc, apt)
tuxjail shell                        # a shell inside the default subsystem
sudo tuxjail pkg arch install wine xfce4 pipewire
sudo tuxjail export arch wine        # `wine` is now a FreeTNU command
sudo tuxjail export-apps arch        # every .desktop app → /apps/.bin
tuxjail run arch -- python3 -c 'print(42)'
```

## How it is integrated

| Shared with FreeTNU | How |
|---|---|
| your user, uid/gid, groups, `$HOME` | accounts merged into the jail's `/etc/passwd`, `/home` bind-mounted |
| files | the whole FreeTNU tree is visible at `/mnt/freetnu` |
| network | same kernel TCP/IP stack (Ethernet + Wi-Fi), `/etc/resolv.conf` kept in sync |
| X11 display | `/tmp/.X11-unix` is shared, `DISPLAY` is exported: Linux GUI apps draw on the FreeTNU X server |
| devices | the host `/dev` is bind-mounted: any device the kernel exposes (framebuffer, future DRM/sound/evdev nodes) appears in every subsystem automatically |
| commands and apps | `export` / `export-apps` create launchers on the FreeTNU PATH |

## Drivers

The drivers are the kernel's own business: `/dev` is the same inside and
outside, so PipeWire, Mesa or a game inside a subsystem use the sound card and
the graphics card of FreeTNU. Kernel modules cannot be loaded from inside.
