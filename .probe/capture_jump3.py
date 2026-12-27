#!/usr/bin/env python3
"""The app's entry in the menu of its taskbar button, on a real Windows.

Usage: python capture_jump.py PART OUT_DIR APP_EXE SEED_DB
PART is again (the program from its folder), cost (what writing the list takes),
store (the installed package, whose program APP_EXE is) or installed (the program
as Setup put it there)."""
import ctypes
import json
import os
import shutil
import subprocess
import time
import winreg
from ctypes import wintypes
from pathlib import Path

from PIL import ImageGrab

import capture_finish as f
from capture_finish import EXE, OUT, PART, SEED, c, check, find, middle, say, shot, tap, user32

RECENT = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Recent/CustomDestinations"
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.GetPackageFullName.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.UINT), wintypes.LPWSTR]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def package_of(pid):
    """The name of the package a process belongs to, or None."""
    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return f"error {ctypes.get_last_error()}"
    size = wintypes.UINT(1024)
    name = ctypes.create_unicode_buffer(1024)
    found = kernel32.GetPackageFullName(handle, ctypes.byref(size), name)
    kernel32.CloseHandle(handle)
    return name.value if found == 0 else None


def processes():
    listed = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process -Filter \"Name='flectar-mail.exe'\" | Select-Object ProcessId,CommandLine,ExecutablePath | ConvertTo-Json -Compress"],
        capture_output=True, text=True, check=False).stdout.strip()
    rows = json.loads(listed) if listed else []
    rows = rows if isinstance(rows, list) else [rows]
    return [{"pid": r["ProcessId"], "line": r["CommandLine"], "program": r["ExecutablePath"], "package": package_of(r["ProcessId"])} for r in rows]


def written_lists(since, folder=RECENT, keep=None):
    """The custom lists written since then that name the app's task, and what they say."""
    found = []
    for path in folder.glob("*.customDestinations-ms") if folder.exists() else ():
        data = path.read_bytes()
        texts = {name: name.encode("utf-16-le") in data
                 for name in ("--mailto mailto:", "New email", "Neue E-Mail", "flectar-mail.exe", "WindowsApps", "!FlectarMail", "ms-appx:///Assets/NewEmail.png")}
        if path.stat().st_mtime >= since - 1 and texts["--mailto mailto:"]:
            found.append({"name": path.name, "bytes": len(data), **texts})
            if keep:
                shutil.copy(path, OUT / f"{keep}-{path.name}")
    return found


class LUID(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.LONG)]


class DisplayHeader(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int32), ("size", ctypes.c_uint32), ("adapter", LUID), ("id", ctypes.c_uint32)]


class ScaleGet(ctypes.Structure):
    _fields_ = [("header", DisplayHeader), ("least", ctypes.c_int32), ("now", ctypes.c_int32), ("most", ctypes.c_int32)]


class ScaleSet(ctypes.Structure):
    _fields_ = [("header", DisplayHeader), ("steps", ctypes.c_int32)]


SCALES = [100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500]


def set_scale(percent):
    """The display's scale, as Settings changes it at once."""
    paths, modes = wintypes.UINT(), wintypes.UINT()
    status = user32.GetDisplayConfigBufferSizes(2, ctypes.byref(paths), ctypes.byref(modes))
    if status:
        return {"sizes": status}
    path_data = (ctypes.c_ubyte * (72 * paths.value))()
    mode_data = (ctypes.c_ubyte * (64 * modes.value))()
    status = user32.QueryDisplayConfig(2, ctypes.byref(paths), path_data, ctypes.byref(modes), mode_data, None)
    if status or not paths.value:
        return {"query": status, "paths": paths.value}
    # A path starts with its source, the adapter's id and the source's.
    adapter = LUID.from_buffer_copy(bytes(path_data[0:8]))
    source = int.from_bytes(bytes(path_data[8:12]), "little")
    got = ScaleGet(DisplayHeader(-3, ctypes.sizeof(ScaleGet), adapter, source))
    status = user32.DisplayConfigGetDeviceInfo(ctypes.byref(got))
    if status:
        return {"get": status}
    recommended = -got.least
    want = SCALES.index(percent) - recommended
    facts = {"recommended": SCALES[recommended], "now": SCALES[recommended + got.now], "most": SCALES[min(recommended + got.most, len(SCALES) - 1)]}
    if not got.least <= want <= got.most:
        return {**facts, "possible": False}
    change = ScaleSet(DisplayHeader(-4, ctypes.sizeof(ScaleSet), adapter, source), want)
    facts["set"] = user32.DisplayConfigSetDeviceInfo(ctypes.byref(change))
    time.sleep(6)
    return facts


def pin(aumid):
    """The app on the taskbar, by Windows' own policy for its layout."""
    layout = Path("C:/taskbar-layout.xml")
    layout.write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<LayoutModificationTemplate xmlns="http://schemas.microsoft.com/Start/2014/LayoutModification"
    xmlns:defaultlayout="http://schemas.microsoft.com/Start/2014/FullDefaultLayout"
    xmlns:start="http://schemas.microsoft.com/Start/2014/StartLayout"
    xmlns:taskbar="http://schemas.microsoft.com/Start/2014/TaskbarLayout" Version="1">
  <CustomTaskbarLayoutCollection PinListPlacement="Replace">
    <defaultlayout:TaskbarLayout>
      <taskbar:TaskbarPinList>
        <taskbar:DesktopApp DesktopApplicationID="Microsoft.Windows.Explorer"/>
        <taskbar:UWA AppUserModelID="{aumid}"/>
      </taskbar:TaskbarPinList>
    </defaultlayout:TaskbarLayout>
  </CustomTaskbarLayoutCollection>
</LayoutModificationTemplate>
""", encoding="utf-8")
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        with winreg.CreateKey(root, r"SOFTWARE\Policies\Microsoft\Windows\Explorer") as handle:
            winreg.SetValueEx(handle, "LockedStartLayout", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(handle, "StartLayoutFile", 0, winreg.REG_EXPAND_SZ, str(layout))
    subprocess.run(["taskkill", "/IM", "explorer.exe", "/F"], check=False, capture_output=True)
    time.sleep(6)
    if not subprocess.run(["tasklist", "/FI", "IMAGENAME eq explorer.exe", "/NH"], capture_output=True, text=True, check=False).stdout.count("explorer.exe"):
        subprocess.Popen(["explorer.exe"])
    time.sleep(14)
    f.close_notices()
    return taskbar_button()


def entry_from_start(title):
    """The entry in the pane that Start's search shows beside the app."""
    import uiautomation as auto
    user32.keybd_event(0x5B, 0, 0, None)
    user32.keybd_event(0x5B, 0, 2, None)
    time.sleep(3)
    auto.SendKeys("Flectar Mail", interval=0.05)
    time.sleep(6)
    screen("start-search")
    items, windows = menu_items()
    say("what Start's search says", items=[(i["kind"], i["name"], i["box"], i["window"]) for i in items if i["window"] != "Shell_TrayWnd"][:60], windows=windows)
    return entry_of(items, title)


def screen(name):
    ImageGrab.grab(all_screens=True).save(OUT / f"{name}.png")


def taskbar_button():
    import uiautomation as auto
    bar = auto.PaneControl(searchDepth=1, ClassName="Shell_TrayWnd")
    seen = []
    for control, _ in auto.WalkControl(bar, maxDepth=12):
        try:
            if control.ControlTypeName == "ButtonControl":
                seen.append(control.Name)
                if control.Name.startswith(("Flectar Mail", "flectar-mail")):
                    r = control.BoundingRectangle
                    return ((r.left + r.right) // 2, (r.top + r.bottom) // 2), seen
        except Exception:  # noqa: BLE001 (it went away while the bar was read)
            continue
    return None, seen


def menu_items():
    """What the menu above the taskbar says, wherever Windows puts it."""
    import uiautomation as auto
    root = auto.GetRootControl()
    items, windows = [], []
    for window in root.GetChildren():
        try:
            windows.append(f"{window.Name} [{window.ClassName}]")
            if window.ClassName == "Shell_TrayWnd" or window.Name.startswith("Flectar Mail ") and "Jump" not in window.Name:
                pass
            for control, _ in auto.WalkControl(window, maxDepth=14):
                if control.ControlTypeName in ("MenuItemControl", "ListItemControl", "ButtonControl", "TextControl") and control.Name:
                    r = control.BoundingRectangle
                    items.append({"kind": control.ControlTypeName[:-7], "name": control.Name, "box": (r.left, r.top, r.right, r.bottom),
                                  "window": window.ClassName})
        except Exception:  # noqa: BLE001 (it went away while it was read)
            continue
    return items, windows


def open_menu(name):
    """Right clicks the app's button on the taskbar and gives back the entry."""
    place, seen = taskbar_button()
    check(f"{name}: the button has the app's name", any(n.startswith("Flectar Mail") for n in seen), buttons=[n for n in seen if "lectar" in n])
    if not check(f"{name}: the taskbar has the app's button", bool(place), buttons=seen[-12:]):
        screen(f"{name}-no-button")
        return None
    f.right_click(*place)
    time.sleep(2.0)
    screen(f"{name}-menu")
    items, windows = menu_items()
    near = [i for i in items if i["box"][1] > place[1] - 420 and abs((i["box"][0] + i["box"][2]) // 2 - place[0]) < 260 and i["box"][3] < place[1] + 10]
    say(f"{name}: what the menu says", items=[(i["kind"], i["name"], i["box"]) for i in near][:20], windows=windows)
    return near


def entry_of(near, title):
    rows = [i for i in near or () if i["name"] == title]
    rows.sort(key=lambda i: i["kind"] not in ("ListItem", "MenuItem"))
    return rows[0] if rows else None


def set_system_mode(light):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, c.PERSONALIZE) as handle:
        for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            winreg.SetValueEx(handle, name, 0, winreg.REG_DWORD, int(light))
    c.announce_colors()
    time.sleep(2)


def composer_of(hwnd):
    nodes = f.tree(hwnd)
    names = [n["name"] for n in nodes if n["kind"] in ("Edit", "Button") and n["name"]]
    return "Send" in names or any(n.startswith("Send") for n in names), names[-30:]


def window_of(pid, seconds=40):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        found = c.app_windows(pid)
        if found:
            return found[0]
        time.sleep(0.4)
    return None


def plain():
    began = time.time()
    app, hwnd = f.start(theme="light", keepRunningOnClose=False)
    app.drain(9)
    lists = written_lists(began)
    check("the list is written once the app has started", len(lists) == 1 and lists[0]["--mailto mailto:"] and lists[0]["New email"], lists=lists)
    for light in (True, False):
        set_system_mode(light)
        near = open_menu("light" if light else "dark")
        entry = entry_of(near, "New email")
        check(f"{'light' if light else 'dark'}: the menu offers New email", bool(entry))
        if entry and not light:
            c.click(*middle(entry))
            app.drain(4)
            opened, names = composer_of(hwnd)
            shot(hwnd, "opened-from-the-menu")
            check("New email opens a new message in the running app", opened, names=names)
            running = processes()
            check("without a second app", len(running) == 1, running=running)
        else:
            tap(app, "escape")
            tap(app, "escape")
    set_system_mode(True)
    app.close()
    left = processes()
    check("the app has ended", not left, left=left)
    # What Explorer does with the entry while the app isn't running.
    began = time.time()
    app = c.App(EXE)
    app.close()
    link = OUT / "entry.lnk"
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{link.resolve()}'); $s.TargetPath='{EXE}'; $s.Arguments='--mailto mailto:'; $s.Save()"], check=True)
    os.startfile(str(link.resolve()))
    time.sleep(14)
    running = processes()
    hwnd = window_of(running[0]["pid"]) if running else None
    if check("the entry starts the app", len(running) == 1 and bool(hwnd), running=running):
        opened, names = composer_of(hwnd)
        shot(hwnd, "started-from-the-entry")
        check("and opens a new message in it", opened, names=names)
    for row in running:
        subprocess.run(["taskkill", "/PID", str(row["pid"]), "/F"], check=False)
    time.sleep(2)
    # Another language.
    began = time.time()
    app, hwnd = f.start(theme="light", keepRunningOnClose=False, language="de")
    app.drain(9)
    lists = written_lists(began)
    check("in German it says so", len(lists) == 1 and lists[0]["Neue E-Mail"] and not lists[0]["New email"], lists=lists)
    near = open_menu("german")
    check("german: the menu offers Neue E-Mail", bool(entry_of(near, "Neue E-Mail")))
    tap(app, "escape")
    app.close()


def launch():
    aumid = f"{os.environ['PACKAGE_FAMILY']}!FlectarMail"
    subprocess.run(["explorer.exe", f"shell:AppsFolder\\{aumid}"], check=False)
    until = time.monotonic() + 60
    while time.monotonic() < until:
        rows = processes()
        if rows and window_of(rows[0]["pid"], 1):
            return rows
        time.sleep(0.5)
    return processes()


def end():
    for row in processes():
        subprocess.run(["taskkill", "/PID", str(row["pid"]), "/F"], check=False, capture_output=True)
    time.sleep(3)


def escape():
    user32.keybd_event(0x1B, 0, 0, None)
    user32.keybd_event(0x1B, 0, 2, None)
    time.sleep(1)


def store():
    family = os.environ["PACKAGE_FAMILY"]
    private = Path(os.environ["LOCALAPPDATA"]) / "Packages" / family
    database = private / "LocalCache/Roaming/flectar-mail/flectar-mail.db"

    rows = launch()
    say("the package runs", rows=rows, database=database.exists())
    time.sleep(6)
    end()
    if database.exists():
        for old in database.parent.glob("flectar-mail.db*"):
            old.unlink()
        shutil.copy(SEED, database)
    began = time.time()
    rows = launch()
    time.sleep(12)
    real, inside = written_lists(began, keep="store"), written_lists(began, private / "LocalCache/Roaming/Microsoft/Windows/Recent/CustomDestinations")
    say("where the list went", for_windows=real, private=inside,
        every_new_file=[str(p) for p in private.rglob("*.customDestinations-ms")])
    for light in (True, False):
        set_system_mode(light)
        near = open_menu("store-light" if light else "store-dark")
        entry = entry_of(near, "New email")
        check(f"store, {'light' if light else 'dark'}: the menu offers New email", bool(entry))
        if entry and not light:
            before = processes()
            c.click(*middle(entry))
            time.sleep(5)
            after = processes()
            hwnd = window_of(after[0]["pid"]) if after else None
            opened, names = composer_of(hwnd) if hwnd else (False, [])
            if hwnd:
                shot(hwnd, "store-opened-from-the-menu")
            check("store: New email opens a new message in the running app", opened, names=names)
            check("store: without a second app", [r["pid"] for r in before] == [r["pid"] for r in after], before=before, after=after)
        else:
            escape()
    set_system_mode(True)
    # At a larger scale, whose pictures are larger.
    for percent in (150, 200):
        say(f"store: at {percent}%", scale=set_scale(percent))
        near = open_menu(f"store-{percent}")
        check(f"store, {percent}%: the menu offers New email", bool(entry_of(near, "New email")))
        escape()
    say("store: at 100% again", scale=set_scale(100))
    end()


def click_the_entry(name):
    """Clicks the entry of the app, which doesn't run, and says what starts."""
    before = processes()
    near = open_menu(name)
    entry = entry_of(near, "New email") if near else None
    if not entry:
        escape()
        entry = entry_from_start("New email")
    if not check(f"{name}: the entry is there while the app is closed", bool(entry) and not before, before=before):
        return
    c.click(*middle(entry))
    time.sleep(18)
    screen(f"{name}-started")
    rows = processes()
    check(f"{name}: the entry starts the package's own app", len(rows) == 1 and bool(rows[0]["package"]), rows=rows)
    unpackaged = Path(os.environ["APPDATA"]) / "flectar-mail"
    check(f"{name}: with the package's mail, not a second profile", not unpackaged.exists(), second=unpackaged.exists())
    hwnd = window_of(rows[0]["pid"]) if rows else None
    if check(f"{name}: with a window", bool(hwnd)):
        opened, names = composer_of(hwnd)
        shot(hwnd, f"{name}-window")
        check(f"{name}: and opens a new message in it", opened, names=names)


def install(package):
    done = subprocess.run(["powershell", "-NoProfile", "-Command",
                           f"Add-AppxPackage -Path '{package}'; (Get-AppxPackage -Name 'Flectar.FlectarMail').PackageFullName"],
                          capture_output=True, text=True, check=False)
    return {"now": done.stdout.strip(), "error": done.stderr.strip()[-600:]}


def update():
    aumid = f"{os.environ['PACKAGE_FAMILY']}!FlectarMail"
    place, seen = pin(aumid)
    say("the app is on the taskbar", place=place, buttons=seen[-12:])
    began = time.time()
    launch()
    time.sleep(12)
    say("the list of the first version", lists=written_lists(began, keep="first"))
    end()
    click_the_entry("first-version")
    end()
    say("the next version", **install(os.environ["NEXT"]))
    time.sleep(8)
    check("the next version hasn't run yet", not processes())
    click_the_entry("next-version")
    end()


def marks():
    say("scales", first=set_scale(100))
    for name in os.environ["MARKS"].split(";"):
        short = Path(name).stem
        end()
        say(f"{short}: installed", **install(name))
        time.sleep(3)
        launch()
        time.sleep(12)
        for percent in (100, 150, 200):
            facts = set_scale(percent)
            for light in (True, False):
                set_system_mode(light)
                near = open_menu(f"{short}-{percent}-{'light' if light else 'dark'}")
                entry = entry_of(near, "New email")
                check(f"{short}, {percent}%, {'light' if light else 'dark'}: the menu offers New email", bool(entry), entry=entry, scale=facts)
                escape()
    set_system_mode(True)
    set_scale(100)
    end()


PORTABLE = r"Software\Classes\AppUserModelId\Flectar.FlectarMail.Portable"
INSTALLED = r"Software\Classes\AppUserModelId\Flectar.FlectarMail"
PACKAGED = r"Software\Flectar Mail"


def lists_now():
    """Each custom list with the app's task, when it was written and what it says."""
    found = {}
    for path in RECENT.glob("*.customDestinations-ms") if RECENT.exists() else ():
        data = path.read_bytes()
        if "--mailto mailto:".encode("utf-16-le") in data:
            title = next((t for t in ("New email", "Neue E-Mail") if t.encode("utf-16-le") in data), None)
            found[path.name] = {"at": path.stat().st_mtime_ns, "title": title}
    return found


def names(path):
    """Whether a custom list names this program."""
    return any(str(path).encode("utf-16-le") in p.read_bytes() for p in RECENT.glob("*.customDestinations-ms"))


def remembered(key):
    """What the app says it last wrote, or None."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            return winreg.QueryValueEx(handle, "JumpList")[0]
    except OSError:
        return None


def forget(key):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as handle:
        winreg.DeleteValue(handle, "JumpList")


def once_more(seconds=9):
    """A further start of the app with the settings it has."""
    app = c.App(f.EXE)
    app.wait_for(c.METRIC_PREFIX, c.READY_EVENT, 90)
    hwnd = app.window()
    app.drain(seconds)
    return app, hwnd


def offers(name, title):
    near = open_menu(name)
    found = bool(entry_of(near, title))
    escape()
    return found


def switch(name_part):
    """Turns a switch of the open Settings page off and on again, as a person does."""
    import uiautomation as auto
    window = auto.WindowControl(searchDepth=1, Name="Settings")
    if not window.Exists(15):
        return {"settings": False}
    seen = []
    for control, _ in auto.WalkControl(window, maxDepth=24):
        try:
            if control.ControlTypeName == "ButtonControl" and control.Name:
                seen.append(control.Name)
                if name_part in control.Name:
                    toggle = control.GetTogglePattern()
                    states = [toggle.ToggleState]
                    toggle.Toggle()
                    time.sleep(4)
                    states.append(toggle.ToggleState)
                    return {"name": control.Name, "states": states}
        except Exception as error:  # noqa: BLE001 (it went away while it was read)
            seen.append(repr(error))
    return {"seen": seen[-40:]}


def press_clear():
    """Clear in the options of File Explorer, which empties its history."""
    import uiautomation as auto
    subprocess.Popen(["rundll32.exe", "shell32.dll,Options_RunDLL", "0"])
    time.sleep(5)
    for window in auto.GetRootControl().GetChildren():
        try:
            if window.Name in ("Folder Options", "File Explorer Options"):
                for control, _ in auto.WalkControl(window, maxDepth=10):
                    if control.ControlTypeName == "ButtonControl" and control.Name == "Clear":
                        screen("clear")
                        control.GetInvokePattern().Invoke()
                        time.sleep(4)
                        window.GetWindowPattern().Close()
                        return True
        except Exception as error:  # noqa: BLE001 (it went away while it was read)
            say("while looking for Clear", error=repr(error))
    return False


def again():
    """A copy from its folder: it writes the list once, and again when something changed."""
    app, _ = f.start(theme="light", keepRunningOnClose=False)
    app.drain(9)
    first = lists_now()
    said = remembered(PORTABLE)
    check("the first start writes the list", len(first) == 1 and next(iter(first.values()))["title"] == "New email", lists=first)
    check("and remembers what it says", bool(said) and str(EXE) in said and said.endswith("|New email"), said=said)
    app.close()

    app, _ = once_more()
    second = lists_now()
    check("a second start leaves the list alone", second == first, first=first, second=second)
    check("and the menu still offers New email", offers("second-start", "New email"))
    app.close()

    app, _ = f.start(theme="light", keepRunningOnClose=False, language="de")
    app.drain(9)
    german = lists_now()
    check("in German it writes the list again", len(german) == 1 and next(iter(german.values()))["title"] == "Neue E-Mail" and german != second, lists=german)
    check("and the menu offers Neue E-Mail", offers("german", "Neue E-Mail"))
    app.close()
    app, _ = once_more()
    check("a second start in German leaves it alone", lists_now() == german, lists=lists_now())
    app.close()

    # A copy that moved.
    moved = Path("C:/elsewhere/Flectar Mail")
    shutil.copytree(Path(EXE).parent, moved)
    f.EXE = str(moved / "flectar-mail.exe")
    app, _ = once_more()
    check("a copy that moved names its new place", names(f.EXE) and not names(EXE) and lists_now() != german, lists=lists_now(), said=remembered(PORTABLE))
    app.close()
    f.EXE = EXE

    # A start that ended while the list changed.
    app, _ = once_more()
    app.close()
    before = lists_now()
    forget(PORTABLE)
    app, _ = once_more()
    check("one that is forgotten is written again", lists_now() != before and bool(remembered(PORTABLE)), before=before, after=lists_now())
    app.close()

    # What Windows itself does to the list.
    before = lists_now()
    ctypes.windll.shell32.SHAddToRecentDocs(1, None)
    time.sleep(4)
    say("after SHAddToRecentDocs without a document", kept=lists_now() == before, lists=lists_now())
    say("Clear in the options of File Explorer", pressed=press_clear())
    say("after Clear", kept=lists_now() == before, lists=lists_now())
    os.startfile("ms-settings:personalization-start")
    time.sleep(12)
    screen("settings-start")
    say("the switch for jump lists", **switch("Jump Lists"))
    time.sleep(3)
    say("after the switch", kept=lists_now() == before, lists=lists_now())
    app, _ = once_more()
    say("the menu with the switch off", offers=offers("switch-off", "Neue E-Mail"), lists=lists_now())
    app.close()
    say("the switch again", **switch("Jump Lists"))
    time.sleep(3)
    say("after the switch is back", kept=lists_now() == before, lists=lists_now())
    f.end_settings()
    app, _ = once_more()
    say("a start after all that", offers=offers("switch-on", "Neue E-Mail"), lists=lists_now())
    app.close()


def cost():
    """What writing the list costs a start, beside one that leaves it alone."""
    import psutil
    app, _ = f.start(theme="light", keepRunningOnClose=False)
    app.drain(9)
    app.close()
    rows = {"writes": [], "leaves": []}
    for turn in range(16):
        kind = "writes" if turn % 2 == 0 else "leaves"
        if kind == "writes":
            forget(PORTABLE)
        before = lists_now()
        app, _ = once_more(12)
        process = psutil.Process(app.process.pid)
        times, memory = process.cpu_times(), process.memory_info()
        libraries = sorted({Path(m.path).name.lower() for m in process.memory_maps() if m.path.lower().endswith(".dll")})
        rows[kind].append({"private": memory.private, "set": memory.wset, "cpu": times.user + times.system, "libraries": libraries,
                           "wrote": lists_now() != before})
        app.close()
    # The first of each kind also warms Windows' own caches.
    for kind, found in rows.items():
        kept = found[1:]
        check(f"cost, {kind}: the list was {'written' if kind == 'writes' else 'left alone'}", all(r["wrote"] == (kind == "writes") for r in found))
        say(f"cost, {kind}", private_mb=[round(r["private"] / 1e6, 2) for r in kept], set_mb=[round(r["set"] / 1e6, 2) for r in kept],
            cpu_ms=[round(r["cpu"] * 1000) for r in kept], libraries=[len(r["libraries"]) for r in kept])
    more = set.intersection(*(set(r["libraries"]) for r in rows["writes"])) - set.union(*(set(r["libraries"]) for r in rows["leaves"]))
    say("libraries that only writing loads", names=sorted(more), count=len(more))


def store_again():
    """The Store package: its own registry remembers, and goes with it."""
    launch()
    time.sleep(12)
    first = lists_now()
    everywhere = [str(p) for p in Path(os.environ["LOCALAPPDATA"], "Packages", os.environ["PACKAGE_FAMILY"]).rglob("*.customDestinations-ms")]
    check("store: the first start writes the list", len(first) == 1, lists=first, private=everywhere)
    check("store: what it remembers stays in the package", remembered(PACKAGED) is None and remembered(PORTABLE) is None)
    check("store: the menu offers New email", offers("store-first", "New email"))
    end()
    launch()
    time.sleep(12)
    second = lists_now()
    check("store: a second start leaves the list alone", second == first, first=first, second=second)
    check("store: and the menu still offers New email", offers("store-second", "New email"))
    end()
    gone = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-AppxPackage -Name 'Flectar.FlectarMail' | Remove-AppxPackage; (Get-AppxPackage -Name 'Flectar.FlectarMail').PackageFullName"],
                          capture_output=True, text=True, check=False)
    time.sleep(6)
    say("store: the package is removed", left=gone.stdout.strip(), error=gone.stderr.strip()[-400:], lists=lists_now())
    say("store: the same package again", **install(os.environ["PACKAGE"]))
    launch()
    time.sleep(12)
    third = lists_now()
    check("store: installed again it writes the list", len(third) == 1 and third != first, lists=third)
    check("store: and the menu offers New email", offers("store-again", "New email"))
    end()


def installed_again():
    """Uninstalling takes the list and what the app remembers of it along."""
    app, _ = f.start(theme="light", keepRunningOnClose=False)
    app.drain(9)
    first = lists_now()
    check("the installed app writes the list", len(first) == 1, lists=first, said=remembered(INSTALLED))
    app.close()
    app, _ = once_more()
    check("a second start leaves the list alone", lists_now() == first, lists=lists_now())
    app.close()
    log = (OUT / "uninstall.log").resolve()
    ended = subprocess.run([str(Path(EXE).parent / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                            f"/LOG={log}"], check=False, timeout=240).returncode
    until = time.monotonic() + 60
    while Path(EXE).exists() and time.monotonic() < until:
        time.sleep(1)
    time.sleep(4)
    check("uninstalling removes the app", ended == 0 and not Path(EXE).exists(), code=ended)
    check("the list went with the app", not lists_now(), lists=lists_now())
    check("and what it remembered of it", remembered(INSTALLED) is None, said=remembered(INSTALLED))
    done = subprocess.run([os.environ["SETUP"], "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=False, timeout=240).returncode
    check("the same version installs again", done == 0 and Path(EXE).exists(), code=done)
    app, _ = once_more()
    check("and writes the list again", len(lists_now()) == 1 and bool(remembered(INSTALLED)), lists=lists_now(), said=remembered(INSTALLED))
    check("so the menu offers New email", offers("installed-again", "New email"))
    app.close()


def said_in(window, words=("lectar",)):
    """Every text of a window that names the app, with the row it stands in."""
    import uiautomation as auto
    found = []
    for control, depth in auto.WalkControl(window, maxDepth=24):
        try:
            name = control.Name or ""
            if any(word in name for word in words):
                r = control.BoundingRectangle
                found.append((control.ControlTypeName[:-7], name[:160], (r.left, r.top, r.right, r.bottom)))
        except Exception:  # noqa: BLE001 (it went away while it was read)
            continue
    return found


def window_called(*names, seconds=20):
    import uiautomation as auto
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        for window in auto.GetRootControl().GetChildren():
            try:
                if any(name in (window.Name or "") for name in names):
                    return window
            except Exception:  # noqa: BLE001
                continue
        time.sleep(0.5)
    return None


def names():
    """What Windows calls the app wherever it takes the name from the program."""
    asked = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"(Get-Item '{EXE}').VersionInfo | Select-Object FileDescription,ProductName,CompanyName,FileVersion,ProductVersion,InternalName,OriginalFilename | ConvertTo-Json -Compress"],
                           capture_output=True, text=True, check=False).stdout.strip()
    say("the program's own details", details=json.loads(asked) if asked else None)
    # As src/autostart.rs writes it.
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
        winreg.SetValueEx(key, "Flectar Mail", 0, winreg.REG_SZ, f'"{EXE}" --background')
    app, _ = f.start(theme="light", keepRunningOnClose=True)
    app.drain(6)
    for tag, line in (("task-manager", ["taskmgr.exe"]), ("task-manager-startup", ["taskmgr.exe", "/7", "/startup"])):
        subprocess.Popen(line)
        window = window_called("Task Manager")
        time.sleep(6)
        screen(tag)
        say(tag, there=bool(window), names=said_in(window) if window else None)
        subprocess.run(["taskkill", "/F", "/IM", "Taskmgr.exe"], capture_output=True, check=False)
        time.sleep(2)
    for tag, page in (("settings-startup", "ms-settings:startupapps"), ("settings-taskbar", "ms-settings:taskbar")):
        os.startfile(page)
        window = window_called("Settings")
        time.sleep(6)
        if window and tag == "settings-taskbar":
            import uiautomation as auto
            for control, _ in auto.WalkControl(window, maxDepth=24):
                try:
                    if "system tray icons" in (control.Name or "").lower() and control.ControlTypeName in ("GroupControl", "ButtonControl", "ListItemControl"):
                        r = control.BoundingRectangle
                        c.click((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                        time.sleep(3)
                        break
                except Exception:  # noqa: BLE001
                    continue
        screen(tag)
        said = said_in(window) if window else None
        say(tag, there=bool(window), names=said, texts=[t[1] for t in said_in(window, words=("",))][:120] if window and not said else None)
        f.end_settings()
        time.sleep(2)
    app.close()
    for row in processes():
        subprocess.run(["taskkill", "/PID", str(row["pid"]), "/F"], check=False)


def main():
    facts = {"before": c.system_facts(), "resolution": c.set_resolution(1920, 1080), "notices": f.close_notices(), "minimized": c.clear_desktop()}
    c.set_transparency(True)
    facts["wallpaper"] = c.set_scenic_wallpaper(OUT)
    time.sleep(2)
    print(json.dumps(facts, default=str), flush=True)
    for path in c.profile_dirs():
        shutil.rmtree(path, ignore_errors=True)
    try:
        {"again": again, "cost": cost, "store": store_again, "installed": installed_again, "names": names}[PART]()
    except Exception as error:  # noqa: BLE001 - what was found so far is worth keeping
        check("the steps came to their end", False, error=repr(error))
        raise
    finally:
        screen("screen-at-the-end")
        (OUT / "facts.json").write_text(json.dumps(f.FACTS, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


main()
