"""Who gets the keyboard when an app started by launchd closes its window and gives up its Dock icon."""
import os, plistlib, re, shutil, subprocess, sys, time
from pathlib import Path

OUT = Path(sys.argv[1]).resolve(); OUT.mkdir(parents=True, exist_ok=True)
HOME = Path.home() / "dock"; HOME.mkdir(exist_ok=True)
NOTES, TOOL = HOME / "notes.txt", HOME / "tool"
ID, NAME = "org.example.docktrial", "Dock trial"
APP, EDIT = Path(f"/Applications/{NAME}.app"), "com.apple.TextEdit"
DOMAIN = f"gui/{os.getuid()}"
PLIST = Path.home() / f"Library/LaunchAgents/{ID}.plist"
WAYS = {"a": "policy", "b": "policy+yield+activate", "c": "yield+activate+policy", "d": "deactivate+policy", "e": "handoff+policy", "f": "quiet+policy"}
TIMES = int(os.environ.get("TIMES", "5"))


def run(*command, limit=60):
    try:
        r = subprocess.run([str(c) for c in command], capture_output=True, text=True, errors="replace", timeout=limit)
        return (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return "TIMED OUT"


def say(*words):
    print(*words, flush=True)
    with (OUT / "result.txt").open("a") as file:
        print(*words, file=file)


def until(wanted, seconds=15):
    for _ in range(seconds * 4):
        if run(TOOL, "front") == wanted:
            return True
        time.sleep(0.25)
    return False


def clean():
    run("launchctl", "bootout", f"{DOMAIN}/{ID}"); run("pkill", "-x", NAME); run("pkill", "-x", "TextEdit"); time.sleep(1)


def one(way, how, scene, number):
    """One start, one close."""
    clean(); NOTES.write_text("")
    file = HOME / "letter.txt"; file.write_text("")
    run("open", "-a", "TextEdit", file)
    ready = until("TextEdit"); time.sleep(1)
    if scene == "full":
        run(TOOL, "full", EDIT, "on"); time.sleep(3)
    if how == "launchd":
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        PLIST.write_bytes(plistlib.dumps({"Label": ID, "Program": f"{APP}/Contents/MacOS/{NAME}", "ProgramArguments": [NAME, WAYS[way]],
                                          "RunAtLoad": True, "ProcessType": "Interactive", "LimitLoadToSessionType": "Aqua"}))
        run("launchctl", "bootstrap", DOMAIN, PLIST)
    else:
        run("open", APP, "--args", WAYS[way])
    came = until(NAME); time.sleep(1.5)
    if scene == "ended":
        run("pkill", "-x", "TextEdit"); time.sleep(1)
    if scene == "hidden":
        run(TOOL, "hide", EDIT); time.sleep(1)
    icon = NAME in run(TOOL, "dock")
    at = run(TOOL, "front")
    run("pkill", "-USR1", "-x", NAME); time.sleep(3)
    front = run(TOOL, "front"); run(TOOL, "type"); text = run(TOOL, "text", EDIT)
    gone = NAME not in run(TOOL, "dock")
    if number == 1:
        run("screencapture", "-x", OUT / f"{how}-{scene}-{way}.png")
    good = ready and came and at == NAME and icon and front != NAME and (scene in ("ended", "hidden") or text == "[x]") and gone
    say(f"{way} {how} {scene} {number}: {'RIGHT' if good else 'WRONG'} | TextEdit was in front {ready}, app came to the front {came}, in front before the close {at}, icon {icon}"
        f" | in front afterwards {front}, TextEdit has {text}, icon gone {gone}")
    say(NOTES.read_text().rstrip())
    return good


contents = APP / "Contents"
shutil.rmtree(APP, ignore_errors=True); (contents / "MacOS").mkdir(parents=True)
print(run("swiftc", "-O", "-swift-version", "5", "probe.swift", "-o", contents / "MacOS" / NAME, limit=400))
print(run("swiftc", "-O", "-swift-version", "5", "tool.swift", "-o", TOOL, limit=400))
(contents / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": ID, "CFBundleExecutable": NAME, "CFBundleName": NAME, "CFBundlePackageType": "APPL",
                                                     "CFBundleVersion": "1", "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "13.0"}))
print(run("codesign", "--force", "--sign", "-", APP))
say(run("sw_vers"))
say("Dock:", run(TOOL, "dock"))
total = {}
plan = [(w, "launchd", "plain") for w in "abcdef"] + [(w, "open", "plain") for w in "ab"] + [(w, "launchd", s) for s in ("ended", "hidden", "full") for w in "bcef"]
for way, how, scene in plan:
    times = TIMES if scene == "plain" else min(TIMES, 2)
    total[way, how, scene] = f"{sum(one(way, how, scene, n + 1) for n in range(times))} of {times}"
clean()
say("\nSUMMARY")
for key, value in total.items():
    say(*key, "right", value)
