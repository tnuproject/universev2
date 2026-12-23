"""FreeTNU's wallpaper for the tiling desktops: ridges fading into the night.
Drawn here, so the package needs no picture of anybody else's."""
import math, struct, zlib

def noise(seed):
    def h(i): # a hash in 0..1
        x = (i * 374761393 + seed * 668265263) & 0xffffffff
        x = ((x ^ (x >> 13)) * 1274126177) & 0xffffffff
        return ((x ^ (x >> 16)) & 0xffff) / 65535
    def f(x):
        i = math.floor(x); t = x - i; t = t * t * (3 - 2 * t)
        return h(i) * (1 - t) + h(i + 1) * t
    return f

def png(w=1920, h=1080):
    mix = lambda a, b, t: [a[k] + (b[k] - a[k]) * t for k in range(3)]
    top, low = (22, 22, 30), (58, 62, 96)
    ridges = []
    for n, (base, amp, col) in enumerate([(.52, .10, (52, 58, 92)), (.62, .12, (42, 46, 74)), (.73, .12, (32, 35, 56)), (.86, .12, (22, 23, 34))]):
        f = noise(n + 7)
        ridges.append(([int(h * (base - amp * (sum(f(x / w * 3 * (1 + n * .4) * 2 ** o + o * 17) / 2 ** o for o in range(6)) - .9))) for x in range(w)], col))
    moon = (w * .72, h * .27, h * .045)
    dither = [(((x * 7 + x // 3 * 5) % 16) / 16) for x in range(w)]
    rows = bytearray()
    for y in range(h):
        sky = mix(top, low, min(1, y / (h * .7)) ** 1.6); rows.append(0)
        for x in range(w):
            c = sky
            for line, col in reversed(ridges):
                if y >= line[x]: c = mix(col, low, max(0, .22 - (y - line[x]) / h * .8)); break
            else:
                d = math.hypot(x - moon[0], y - moon[1]) - moon[2]
                c = mix(c, (192, 202, 245), .16 * math.exp(-max(d, 0) / (h * .07)))
                c = mix(c, (192, 202, 245), min(1, max(0, .5 - d)))
            q = dither[(x + y * 5) % w]
            rows += bytes(int(v + q) for v in c)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")

if __name__ == "__main__":
    import sys; open(sys.argv[1], "wb").write(png())
