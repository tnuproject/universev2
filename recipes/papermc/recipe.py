"""PaperMC: high-performance Minecraft: Java Edition server (GPL-3.0 / MIT).

The jar comes from PaperMC's Fill API; `papermc` runs it with Java 25 in a
server directory (default ~/papermc). Mojang's EULA has to be accepted by the
person running the server: the launcher asks, it never accepts it for them.
"""
import hashlib, json, os, urllib.request

MC = "26.3"
API = f"https://fill.papermc.io/v3/projects/paper/versions/{MC}/builds"
UA = {"User-Agent": "universev2-builder/1.0 (FreeTNU package build)"}

LAUNCHER = r'''#!/bin/sh
# papermc [DIR] [-- extra server arguments]: run the PaperMC server in DIR
# (default ~/papermc). Memory: PAPER_MEM (default 2G).
DIR="${1:-$HOME/papermc}"
[ "$#" -gt 0 ] && shift
[ "$1" = "--" ] && shift
mkdir -p "$DIR" || exit 1
cd "$DIR" || exit 1
if ! grep -q '^eula=true' eula.txt 2>/dev/null; then
    echo "Minecraft servers require accepting the Minecraft EULA:"
    echo "  https://aka.ms/MinecraftEULA"
    printf "Do you accept it? [y/N] "
    read ans
    case "$ans" in
        y|Y|yes|YES) echo "eula=true" > eula.txt ;;
        *) echo "Not accepted: the server will not start."; exit 1 ;;
    esac
fi
MEM="${PAPER_MEM:-2G}"
exec /usr/lib/jvm/java-25-openjdk/bin/java -Xms"$MEM" -Xmx"$MEM" -XX:+UseG1GC -jar /usr/share/papermc/paper.jar --nogui "$@"
'''

def build(ctx):
    builds = json.load(urllib.request.urlopen(urllib.request.Request(API, headers=UA), timeout=60))
    b = next(x for x in builds if x.get("channel") == "STABLE")
    dl = b["downloads"]["server:default"]
    jar = os.path.join(ctx.cache, "src", dl["name"])
    if not os.path.exists(jar):
        os.makedirs(os.path.dirname(jar), exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(dl["url"], headers=UA), timeout=300) as r, open(jar + ".part", "wb") as f:
            f.write(r.read())
        os.replace(jar + ".part", jar)
    data = open(jar, "rb").read()
    if hashlib.sha256(data).hexdigest() != dl["checksums"]["sha256"]:
        raise SystemExit("papermc: checksum mismatch")
    d = lambda p: {"path": p, "type": "dir", "mode": 0o755}
    files = [d("usr"), d("usr/bin"), d("usr/share"), d("usr/share/papermc"),
             {"path": "usr/share/papermc/paper.jar", "data": data, "mode": 0o644},
             {"path": "usr/bin/papermc", "data": LAUNCHER.encode(), "mode": 0o755}]
    return [{"meta": {"Package": "papermc", "Version": f"{MC}.{b['id']}", "Type": "legacy", "Architecture": "all", "Section": "games",
                      "Depends": "openjdk25-jre-headless", "Homepage": "https://papermc.io", "License": "GPL-3.0-only AND MIT",
                      "Description": f"PaperMC {MC} (build {b['id']}): Minecraft: Java Edition server (run: papermc [dir])"},
             "files": files}]
