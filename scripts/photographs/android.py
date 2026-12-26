"""An Android phone for photograph.py: Google's emulator on a Linux machine.

APP is the released package. Android runs its arm64 program on this machine by
translating it, so nothing is built and nothing in it is changed.

The phone's display has the size of the iPhone's in the README, and its corners are
a Pixel's. The clock, the battery and the signal are shown as Android's own demo
mode sets them, which is made for pictures like these.
"""
import base64
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

import demo_mailbox as demo
from iphone import tabs

PICTURES = {"flectar": ["mobile"], "material": ["looks/material-mobile"]}
# 402 x 874 points, at three pixels each.
SEEN = 1206, 2622
DENSITY = 480
SYSTEM = "system-images;android-36;google_apis;x86_64"
NAME = "Photographs"
ID = "com.flectar.mail"
HOME = f"/data/user/0/{ID}"
# The app's folders on the phone, and copies of them here (`refresh`).
COPY = Path(tempfile.mkdtemp())
# Where the emulator keeps its phones. Its tools don't agree on a folder by themselves.
PHONES = Path.home() / ".android/avd"
DATA, CACHE = COPY / "files/data", COPY / "cache"
KEPT = "files/data", "cache/sender-icons"

# The shape of a Pixel 10's display, as Android Studio puts it over a screenshot. It
# is Google's, so it is fetched and not part of this repository. Its pixels are
# smaller than here, 420 to the inch in Android's own count.
SHAPE = ("https://android.googlesource.com/platform/tools/adt/idea/+/5d24345ed171fc96b128153a9eab80f4ef7013d9/artwork/resources/"
         "device-art-resources/pixel_10/mask.webp?format=TEXT")
SHAPE_SHA256 = "c707fc9497744c9d3b3a3d255821eb8321606f24e120ce9b554934567ad7df41"
SHAPE_DENSITY = 420


class State:
    """What this module keeps from one call to the next."""
    emulator = user = look = shape = None
    running = False


def run(*command, must=True, text=True, given=None):
    result = subprocess.run([str(word) for word in command], capture_output=True, text=text, input=given, timeout=300)
    if must and result.returncode:
        sys.exit(f"{' '.join(map(str, command))}: {result.stdout[-400:]!r} {result.stderr[-800:]!r}")
    return result.stdout.strip() if text else result.stdout


def phone(command, **how):
    return run("adb", "shell", command, **how)


def tool(name):
    return Path(os.environ["ANDROID_HOME"]) / name


def boot():
    """Start a new phone."""
    tools = tool("cmdline-tools/latest/bin")
    PHONES.mkdir(parents=True, exist_ok=True)
    os.environ["ANDROID_AVD_HOME"] = str(PHONES)
    run(tools / "avdmanager", "create", "avd", "--force", "--name", NAME, "--package", SYSTEM, given="no\n")
    width, height = SEEN
    config = PHONES / f"{NAME}.avd/config.ini"
    mine = {"hw.lcd.width": width, "hw.lcd.height": height, "hw.lcd.density": DENSITY, "skin.name": f"{width}x{height}",
            "skin.path": "_no_skin", "hw.ramSize": 4096, "hw.cpu.ncore": 4, "hw.keyboard": "yes",
            "disk.dataPartition.size": "6G"}
    lines = [line for line in config.read_text().splitlines() if line.split("=")[0].strip() not in mine]
    config.write_text("\n".join([*lines, *(f"{key}={value}" for key, value in mine.items())]) + "\n")
    State.emulator = subprocess.Popen(
        [tool("emulator/emulator"), "-avd", NAME, "-no-window", "-no-audio", "-no-boot-anim", "-no-snapshot",
         "-gpu", "swiftshader_indirect", "-timezone", "UTC"], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    run("adb", "wait-for-device")
    end = time.monotonic() + 280
    while phone("getprop sys.boot_completed", must=False) != "1":
        if time.monotonic() > end or State.emulator.poll() is not None:
            sys.exit("the emulator doesn't start")
        time.sleep(2)
    # Google's image without the store lets its owner in everywhere.
    run("adb", "root")
    time.sleep(3)
    run("adb", "wait-for-device")
    phone("setenforce 0")
    # The bar at the bottom as on a new phone, for gestures.
    phone("cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.gestural")
    time.sleep(10)


def prepare(app):
    State.shape = shape()
    boot()
    if screen().size != SEEN:
        sys.exit(f"the display is {screen().size}")
    for setting in ("global sysui_demo_allowed 1", "global auto_time 0", "global heads_up_notifications_enabled 0", "global hide_error_dialogs 1"):
        phone(f"settings put {setting}")
    phone("svc power stayon true; locksettings set-disabled true; wm dismiss-keyguard")
    run("adb", "install", "--abi", "arm64-v8a", app)
    # The app would otherwise ask for it in front of the list.
    phone(f"pm grant {ID} android.permission.POST_NOTIFICATIONS")
    run("adb", "reverse", f"tcp:{demo.PORT}", f"tcp:{demo.PORT}")
    State.user = phone(f"stat -c %u {HOME}")
    passwords()
    version = re.search(r"versionName=(\S+)", phone(f"dumpsys package {ID}"))[1]
    system = phone("getprop ro.build.version.release; getprop ro.build.id; getprop ro.product.cpu.abilist").split()
    return f"Android {' '.join(system)}, {SEEN}, Flectar Mail {version}"


def passwords():
    """Leave the demo accounts' made-up password where the app keeps its own:
    locked with a key of Android's that only the app's user can use
    (android-helper.java)."""
    platform = max(tool("platforms").glob("android-*/android.jar"))
    dexer = max(tool("build-tools").glob("*/d8"))
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "Helper.java"
        shutil.copy(Path(__file__).with_name("android-helper.java"), source)
        run("javac", "--release", "11", "-cp", platform, "-d", folder, source)
        run(dexer, "--min-api", "30", "--lib", platform, "--output", f"{folder}/helper.jar", *Path(folder).glob("*.class"))
        run("adb", "push", f"{folder}/helper.jar", "/data/local/tmp/helper.jar")
    words = f"env CLASSPATH=/data/local/tmp/helper.jar app_process / Helper {demo.PASSWORD} {len(demo.ACCOUNTS)}"
    said = ""
    for who in (f"su {State.user}", f"su {State.user},{State.user},3003,9997,{50000 + int(State.user) % 100000}", f"su {State.user} env ANDROID_DATA=/data/local/tmp", "su 2000", ""):
        phone("logcat -c", must=False)
        found = subprocess.run(["adb", "shell", f"cd / && {who} {words}"], capture_output=True, text=True, timeout=120)
        print("TRY", who, found.returncode, found.stdout[:300], found.stderr[-1500:], flush=True)
        if found.returncode:
            print(phone("logcat -d -b all -t 400 | grep -i -E 'abort|fatal|DEBUG|AndroidRuntime|app_process|keystore' | head -40", must=False), flush=True)
        elif not said and str(State.user) in who:
            said = found.stdout.strip()
    if not said.startswith("{"):
        sys.exit(f"the helper said: {said}")
    folder = f"{HOME}/files/credentials"
    phone(f"mkdir -p {folder} && cat > {folder}/credentials-v1.json && chmod 600 {folder}/credentials-v1.json"
          f" && chown -R {State.user}:{State.user} {HOME}/files", given=said)


def refresh():
    """Copy the app's folders here."""
    packed = run("adb", "exec-out", f"cd {HOME} && tar -c {' '.join(KEPT)} 2>/dev/null", must=False, text=False)
    for name in KEPT:
        shutil.rmtree(COPY / name, ignore_errors=True)
    try:
        with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
            archive.extractall(COPY, filter="data")
    except tarfile.TarError:
        pass  # The app was still writing, or has no folders yet.


def replace():
    """Put the copies in the place of the app's folders."""
    here = [name for name in KEPT if (COPY / name).exists()]
    with tempfile.TemporaryDirectory() as folder:
        packed = Path(folder) / "kept.tar"
        with tarfile.open(packed, "w") as archive:
            for name in here:
                archive.add(COPY / name, name)
        run("adb", "push", packed, "/data/local/tmp/kept.tar")
    phone(f"cd {HOME} && rm -rf {KEPT[0]} {' '.join(here)} && tar -xpf /data/local/tmp/kept.tar"
          f" && chown -R {State.user}:{State.user} files cache")


def window():
    return {}


def theme(name):
    phone(f"cmd uimode night {'yes' if name == 'dark' else 'no'}")
    now = phone("cmd uimode night")
    if not now.endswith("yes" if name == "dark" else "no"):
        sys.exit(f"Android isn't {name}: {now}")


def clock(moment):
    """The phone's own. The machine's stays as it is."""
    if moment:
        phone(f"date {moment:%m%d%H%M%Y.%S}")


def password(number, secret):
    """The phone has them all since `prepare`."""


def start(look):
    DATA.mkdir(parents=True, exist_ok=True)
    # What Settings writes when somebody chooses a look.
    (DATA / "look.json").write_text(f'{{"look":"{look}"}}\n')
    (DATA / "look.guard").unlink(missing_ok=True)
    replace()
    phone("logcat -c", must=False)
    State.look, State.running = look, True
    # The name of the app's entry among the phone's apps.
    phone(f"am start -W -n {ID}/.IconOrange")


def stop():
    if State.running:
        phone(f"am force-stop {ID}", must=False)
        State.running = False
        time.sleep(1)
        refresh()


def focus():
    """Without the Material-style look the app starts in its own instead."""
    if f'"{State.look}"' not in phone(f"cat {HOME}/files/data/look.json") or "didn't load" in phone("logcat -d -s flectar-mail"):
        sys.exit(f"the app started without the look {State.look}")
    phone("cmd statusbar collapse")
    for words in ("enter", "clock -e hhmm 0941", "battery -e level 100 -e plugged false",
                  "network -e wifi show -e level 4 -e fully true", "network -e mobile show -e datatype none -e level 4",
                  "notifications -e visible false"):
        phone(f"am broadcast -a com.android.systemui.demo -e command {words}")
    return active()


def active():
    return any(ID in line for line in phone("dumpsys window").splitlines() if "mCurrentFocus=" in line)


def screen():
    with Image.open(io.BytesIO(run("adb", "exec-out", "screencap -p", text=False))) as picture:
        return picture.convert("RGB")


def place():
    return 0, 0, *SEEN


def shape():
    """How opaque each pixel of the display is: clear outside of its corners."""
    with urllib.request.urlopen(SHAPE, timeout=60) as answer:
        packed = base64.b64decode(answer.read())
    if hashlib.sha256(packed).hexdigest() != SHAPE_SHA256:
        sys.exit("the shape of the display isn't the one this script names")
    with Image.open(io.BytesIO(packed)) as mask:
        mask = mask.convert("RGBA").getchannel("A")
    opaque, edge = Image.new("L", SEEN, 255), 200
    large = round(edge * DENSITY / SHAPE_DENSITY)
    for right in (False, True):
        for low in (False, True):
            corner = mask.crop((mask.width - edge if right else 0, mask.height - edge if low else 0,
                                mask.width if right else edge, mask.height if low else edge))
            corner = ImageOps.mirror(corner) if right else corner
            rows = []
            for y in range(edge):
                row, outside = [], False
                # From the middle outwards. What the frame covers whole ends the
                # display, and past the frame the mask is clear again.
                for x in reversed(range(edge)):
                    covered = corner.getpixel((x, y))
                    outside = outside or covered == 255
                    row.append(0 if outside else 255 - covered)
                rows += reversed(row)
            corner = Image.new("L", (edge, edge))
            corner.putdata(rows)
            corner = (ImageOps.mirror(corner) if right else corner).resize((large, large), Image.Resampling.LANCZOS)
            opaque.paste(corner, (SEEN[0] - large if right else 0, SEEN[1] - large if low else 0))
    return opaque


def cut(whole, place):
    """All of the screen, with the corners of a phone's."""
    whole = whole.convert("RGBA")
    whole.putalpha(State.shape)
    return whole, None


def finish():
    if State.emulator:
        run("adb", "emu", "kill", must=False)
    shutil.rmtree(COPY, ignore_errors=True)
