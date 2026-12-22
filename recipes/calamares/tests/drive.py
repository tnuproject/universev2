#!/usr/bin/env python3
"""Goes through the whole installer like a user: real Calamares, real mouse and
keyboard events (xdotool), stub engine (stubs/). Checks what the engine
received and takes a picture of every page.

SPDX-FileCopyrightText: 2026 The FreeTNU project
SPDX-License-Identifier: BSD-2-Clause

    drive.py SCENARIO PICTURES     (as root, on an X display; see run.sh)
"""
import atexit, json, os, re, shutil, socket, subprocess, sys, time

T = "/tmp/tnu-test"
PROBE = T + "/probe"
CONF = "/run/calamares-tnu/install.conf"
shots = sys.argv[2] if len(sys.argv) > 2 else "/tmp/shots"
counter = 0
problems = []

def sh(*a, **k): return subprocess.run(a, check=True, **k)

def widgets():
    s = socket.socket(socket.AF_UNIX); s.settimeout(20); s.connect(PROBE)
    b = b""
    while True:
        d = s.recv(1 << 16)
        if not d: break
        b += d
    return json.loads(b)

def plain(t): return re.sub(r"<[^>]*>", "", t or "").replace("&&", "\0").replace("&", "").replace("\0", "&")

def find(all=False, shown=True, **want):
    """Widgets whose fields are equal to `want`; text is compared without markup."""
    r = []
    for w in widgets():
        if all or not shown or (w["shown"][2] > 0 and w["shown"][3] > 0):
            if all_match(w, want): r.append(w)
    return r

def all_match(w, want):
    for k, v in want.items():
        got = plain(w.get("text")) if k in ("text", "has") else w.get("class" if k == "cls" else k)
        if k == "has":
            if v not in got: return False
        elif got != v: return False
    return True

def wait(what, cond, timeout=30):
    end = time.time() + timeout
    while True:
        try:
            r = cond()
            if r: return r
        except (OSError, ValueError): pass
        if time.time() > end:
            shot("timeout")
            raise SystemExit(f"FAIL: timeout waiting for {what}")
        time.sleep(0.2)

def one(**want):
    return wait(f"widget {want}", lambda: find(**want))[0]

def click_at(x, y):
    sh("xdotool", "mousemove", str(int(x)), str(int(y))); time.sleep(0.05)
    sh("xdotool", "click", "1"); time.sleep(0.25)

def click(w, left=False):
    x, y, ww, h = w["shown"]
    click_at(x + (12 if left else ww / 2), y + h / 2)

def key(*k): sh("xdotool", "key", "--clearmodifiers", *k); time.sleep(0.2)
def type_(t): sh("xdotool", "type", "--clearmodifiers", "--delay", "40", "--", t); time.sleep(0.4)

def fill(name, text):
    w = one(name=name); click(w); key("ctrl+a"); key("Delete"); type_(text)
    wait(f"{name} = {text!r}", lambda: find(name=name)[0]["text"] == text)

def shot(name):
    global counter
    counter += 1
    sh("xdotool", "mousemove", "1270", "790"); time.sleep(0.4)
    os.makedirs(shots, exist_ok=True)
    sh("import", "-window", "root", f"{shots}/{scenario}-{counter:02d}-{name}.png")
    try:
        for w in widgets():
            if w.get("cut") and w["shown"][2] > 0 and w["text"]:
                problems.append(f"{name}: text cut in {w['class']} {w['name']}: {plain(w['text'])[:80]!r}")
    except (OSError, ValueError): pass

def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what, flush=True)
    if not ok: shot("failed"); raise SystemExit(1)

def next_enabled(): return find(name="view-button-next")[0]["enabled"]
def next_(page):
    wait("Next enabled", next_enabled)
    click(one(name="view-button-next"))
    return one(cls=page)

def card(title): return one(name="tnuCardButton", text=title)

def show_card(title):
    """Scrolls the page until the card can be clicked."""
    for _ in range(20):
        c = [w for w in find(shown=False, name="tnuCardButton", text=title)]
        if c and c[0]["shown"][3] >= c[0]["rect"][3] - 1 and c[0]["shown"][2] > 0: return c[0]
        l = one(name="tnuCardList"); x, y, w, h = l["shown"]
        sh("xdotool", "mousemove", str(x + w // 2), str(y + h // 2))
        down = not c or c[0]["rect"][1] > y + h / 2
        sh("xdotool", "click", "5" if down else "4"); time.sleep(0.2)
    raise SystemExit(f"FAIL: cannot scroll to {title!r}")

def start(mode="ok", tools=True, live=True):
    for f in ("received", "received.conf", "reboot", "no-tools", "mode", "probe"):
        if os.path.lexists(f"{T}/{f}"): os.remove(f"{T}/{f}")
    os.makedirs(T, exist_ok=True); os.chmod(T, 0o755)
    open(T + "/mode", "w").write(mode)
    if not tools: open(T + "/no-tools", "w").close()
    # a file left behind by a run that was killed must not matter
    os.makedirs("/run/calamares-tnu", mode=0o755, exist_ok=True)
    open(CONF, "w").write("user_password=old\n")
    env = dict(os.environ, TNU_TEST=T, TNU_PROBE=PROBE, QT_QPA_GENERIC_PLUGINS="tnuprobe", QT_PLUGIN_PATH="/tmp/tnu-plugins", LANG="en_US.UTF-8")
    log = open(f"{shots}/{scenario}.log", "wb")
    p = subprocess.Popen(["/usr/libexec/freetnu-installer"], env=env, stdout=log, stderr=log)
    atexit.register(p.kill)
    one(cls="WelcomePage")
    wait("requirements", next_enabled)
    return p

def users(full, login, host, password, autologin):
    fill("textBoxFullName", full)
    fill("textBoxLoginName", login)
    fill("textBoxHostname", host)
    for n in ("textBoxUserPassword", "textBoxUserVerifiedPassword"): fill(n, password)
    if autologin: click(one(name="checkBoxDoAutoLogin"), left=True)
    wait("autologin", lambda: find(name="checkBoxDoAutoLogin")[0]["checked"] == autologin)

def install(question):
    """The last question before the disk is erased."""
    click(one(name="view-button-next"))
    b = wait("confirmation", lambda: [w for w in find(cls="QPushButton") if w["window"] == "QMessageBox"])
    shot("confirm")
    yes = [w for w in b if question in plain(w["text"])]
    check(len(yes) == 1, f"the confirmation has a button {question!r}: {[plain(w['text']) for w in b]}")
    click(yes[0])
    one(name="exec-progress")

def received():
    path, fmode, fuid, dmode, duid, uid = open(T + "/received").read().split()
    check(path == CONF, f"configuration file {path}")
    check(fmode == "-rw-------" and fuid == "0", f"it is only for root: {fmode} {fuid}")
    check(dmode == "drwx------" and duid == "0", f"in a private directory: {dmode} {duid}")
    raw = open(T + "/received.conf", "rb").read().decode()
    check(raw.endswith("\n"), "the last line is complete")
    pairs = [l.split("=", 1) for l in raw[:-1].split("\n")]
    check(len({k for k, _ in pairs}) == len(pairs), "no key is repeated")
    return dict(pairs)

def compare(want):
    got = received()
    for k in sorted(set(want) | set(got)):
        hide = "password" in k
        check(want.get(k) == got.get(k), f"{k} = {'(as typed)' if hide and got.get(k) == want.get(k) else repr(got.get(k))}")
    check(not os.path.exists(CONF) and not os.path.exists(os.path.dirname(CONF)), "the configuration file is gone")

def no_secrets(password):
    for f in (f"{shots}/{scenario}.log", "/root/.cache/calamares/session.log"):
        if os.path.exists(f): check(password not in open(f, errors="replace").read(), f"the password is not in {os.path.basename(f)}")

# ------------------------------------------------------------------ scenarios
def italian():
    p = start("slow")
    shot("welcome-en")
    click(one(name="languageWidget")); type_("Italiano"); key("Return")
    one(name="view-button-next", text="Avanti")
    shot("welcome")
    for t in ("Disco", "Grafica", "Applicazioni"):
        check(any(t == i["text"] for v in find(name="sidebarMenuApp") for i in v["items"]), f"the sidebar has the step {t!r}")
    next_("LocalePage"); shot("locale")
    check(not find(has="I numeri e le date"), "no separate setting for numbers and dates")
    next_("KeyboardPage"); time.sleep(1); shot("keyboard")
    next_("TnuDiskPage"); shot("disk-loading")
    card("Samsung SSD 870 EVO 500GB"); shot("disk")
    check(not next_enabled(), "Next is disabled without a disk")
    small = card("Transcend TS1GSSD")
    check(not small["enabled"], "the small disk is disabled")
    check(find(name="tnuCardReason", text="Troppo piccolo: FreeTNU ha bisogno di almeno 2 GiB"), "with its reason, in Italian")
    click(small); check(not card("Transcend TS1GSSD")["checked"], "and cannot be selected")
    check(not one(name="tnuDiskUnderstand")["enabled"], "nothing to understand yet")
    click(card("WD_BLACK SN850X 1000GB")); check(not next_enabled(), "a disk is not enough")
    click(one(name="tnuDiskUnderstand"), left=True); check(next_enabled(), "a disk and the consent are")
    click(card("Samsung SSD 870 EVO 500GB"))
    check(not one(name="tnuDiskUnderstand")["checked"] and not next_enabled(), "another disk needs a new consent")
    check(find(name="tnuWarningText", has="TUTTI I DATI su Samsung SSD 870 EVO 500GB"), "the warning names the disk")
    click(one(name="tnuDiskAdvanced")); click(one(name="tnuBootUefi"), left=True)
    click(one(name="tnuDiskUnderstand"), left=True); shot("disk-selected")
    click(one(name="tnuDiskRefresh")); time.sleep(3)
    check(card("Samsung SSD 870 EVO 500GB")["checked"] and next_enabled(), "refreshing keeps the choice")
    soft = "Rendering software (Mesa llvmpipe e lavapipe)"
    next_("TnuGpuPage"); card(soft); shot("graphics")
    check(len(find(shown=False, name="tnuCardButton", text=soft)) == 1, "software rendering is one choice for the two GPUs")
    check(card(soft)["checked"], "the recommended driver is preselected")
    for t in ("Intel i915 (open source, kernel Linux)", "nouveau (open source, kernel Linux)", "Moduli del kernel aperti di NVIDIA", "Driver proprietario NVIDIA"):
        c = show_card(t); check(not c["enabled"], f"{t} is disabled"); click(c)
    check(find(shown=False, name="tnuCardReason", text="Il driver di NVIDIA (versione 580 o successiva) è un modulo binario per il kernel Linux; FreeTNU ha un kernel suo e non può caricarlo."), "the reason is shown in Italian")
    check(find(shown=False, name="tnuGpuPowerOff", text="Spegni NVIDIA Ampere GA107 (GeForce RTX 3050)")[0]["checked"], "powering the NVIDIA GPU off is preselected")
    show_card("Driver proprietario NVIDIA")
    shot("graphics-nvidia")
    next_("TnuAppsPage"); card("LibreOffice"); shot("apps")
    f = show_card("Firefox"); check(f["checked"] and not f["enabled"], "Firefox is included"); shot("apps-included")
    click(show_card("VLC")); click(show_card("GIMP & Inkscape"))
    check(find(name="tnuTotal", text="Da scaricare: circa 600 MiB") or find(name="tnuTotal", text="Da scaricare: circa 600 MB"), "the size is added up")
    shot("apps-chosen")
    next_("UsersPage"); shot("users-empty")
    pw = " P#s=w\"o'r,d\\ $x;è% "
    users("Ada Lovelace", "ada", "analitica", pw, True); shot("users")
    next_("SummaryPage"); shot("summary")
    install("Installa ora" if find(has="Installa ora") else "Installa")
    time.sleep(1); shot("install-1")
    wait("progress", lambda: find(name="exec-message", has="Copia del sistema"), 60)
    v = one(name="exec-progress"); check(0 < v["value"] < v["maximum"], "the progress bar moves"); shot("install-2")
    x, y, w, h = one(name="exec-progress")["shown"]
    for i in range(2, 8):  # the other slides: a click shows the next one
        click_at(x + w / 2, y - 200); shot(f"slide-{i}")
    wait("the end", lambda: find(cls="FinishedPage"), 90); shot("finished")
    compare({"disk": "/dev/sda0", "boot": "uefi", "keymap": "it", "xkb_layout": "it", "xkb_variant": "", "lang": "it_IT.UTF-8",
             "timezone": "Europe/Rome", "hostname": "analitica", "user": "ada", "fullname": "Ada Lovelace", "user_password": pw,
             "admin": "yes", "root_password": "", "autologin": "yes", "profile": "desktop", "apps": "office,graphics",
             "firewall": "yes", "gpu_driver": "software", "dgpu": "off"})
    no_secrets(pw)
    check(one(name="restartCheckBox")["checked"], "restarting is preselected")
    click(one(name="view-button-cancel"))
    p.wait(30)
    check(open(T + "/reboot").read() == "reboot\n", "Done restarts with /sbin/reboot")

def failure():
    # here the NVIDIA GPU drives the display: it cannot be turned off
    os.makedirs("/etc/calamares/modules", exist_ok=True)
    conf = open("/usr/share/calamares/modules/tnugpu.conf").read()
    open("/etc/calamares/modules/tnugpu.conf", "w").write(conf.replace("/proc/driver/gpu", "/tmp/tnu-gpu"))
    open("/tmp/tnu-gpu", "w").write("drivers: simpledrm\ngpu: 00:02.0 vendor=intel boot_display=0 power=D0\ngpu: 01:00.0 vendor=nvidia boot_display=1 power=D0\n")
    p = start("fail")
    next_("LocalePage"); next_("KeyboardPage"); next_("TnuDiskPage")
    click(card("WD_BLACK SN850X 1000GB")); click(one(name="tnuDiskUnderstand"), left=True); shot("disk")
    next_("TnuGpuPage"); card("Software rendering (Mesa llvmpipe and lavapipe)"); shot("graphics")
    h = [plain(w["text"]) for w in sorted(find(name="tnuHeading"), key=lambda w: w["rect"][1])]
    check(h[0].startswith("NVIDIA Ampere GA107"), f"the GPU of the display is first: {h}")
    check(not find(shown=False, name="tnuGpuPowerOff"), "it cannot be turned off")
    next_("TnuAppsPage"); card("LibreOffice"); shot("apps")
    next_("UsersPage"); users("Alan Turing", "alan", "bombe", "enigma#=\"1", False); shot("users")
    next_("SummaryPage"); shot("summary")
    install("Install Now" if find(has="Install Now") else "Install")
    d = wait("the error", lambda: [w for w in widgets() if w["window"] not in ("CalamaresWindow",) and "cannot be written" in w.get("text", "")], 60)
    shot("error")
    texts = " | ".join(plain(w["text"]) for w in widgets() if w["window"] == d[0]["window"] and w.get("text"))
    check("The disk /dev/sda0 cannot be written: input/output error" in texts, "the error of the engine is shown")
    check("at sector 204800" in texts, "with its last messages")
    got = received()
    check(got["user_password"] == "enigma#=\"1" and got["disk"] == "/dev/nvme0" and got["boot"] == "both", "the engine got the answers")
    check(got["keymap"] == "us" and got["lang"] == "en_US.UTF-8" and got["autologin"] == "no", "in the language of the session")
    check(got["apps"] == "office,media", "with the preselected applications")
    check(got["gpu_driver"] == "software" and "dgpu" not in got, "and the driver, without dgpu=")
    os.remove("/etc/calamares/modules/tnugpu.conf")
    check(not os.path.exists(CONF), "the configuration file is gone")
    no_secrets("enigma#=\"1")
    b = [w for w in find(cls="QPushButton") if w["window"] == d[0]["window"]]
    click(b[0]); p.wait(30)
    check(not os.path.exists(T + "/reboot"), "no restart after a failure")

def notools():
    """invidio and tnu-setup fail: the pages must not block."""
    p = start("ok", tools=False)
    next_("LocalePage"); next_("KeyboardPage")
    # another layout, by typing its name in the list
    l = one(name="layoutSelector"); click(l); type_("German"); time.sleep(1); shot("keyboard-german")
    next_("TnuDiskPage"); click(card("WD_BLACK SN850X 1000GB")); click(one(name="tnuDiskUnderstand"), left=True)
    next_("TnuGpuPage"); shot("graphics-none")
    next_("TnuAppsPage"); shot("apps-none")
    next_("UsersPage"); users("Grace Hopper", "grace", "cobol", "nanosecond9", False)
    next_("SummaryPage"); shot("summary")
    install("Install Now" if find(has="Install Now") else "Install")
    wait("the end", lambda: find(cls="FinishedPage"), 90); shot("finished")
    compare({"disk": "/dev/nvme0", "boot": "both", "keymap": "de", "xkb_layout": "de", "xkb_variant": "", "lang": "en_US.UTF-8",
             "timezone": "Europe/Rome", "hostname": "cobol", "user": "grace", "fullname": "Grace Hopper", "user_password": "nanosecond9",
             "admin": "yes", "root_password": "", "autologin": "no", "profile": "desktop", "apps": "", "firewall": "yes"})
    click(one(name="restartCheckBox"), left=True); click(one(name="view-button-cancel")); p.wait(30)
    check(not os.path.exists(T + "/reboot"), "no restart when it is not wanted")

scenario = sys.argv[1]
os.makedirs(shots, exist_ok=True)
{"italian": italian, "failure": failure, "notools": notools}[scenario]()
for m in sorted(set(problems)): print("LAYOUT " + m)
print(f"scenario {scenario}: passed")
