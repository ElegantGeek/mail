#!/usr/bin/env python3
"""Photograph the released app for the README, as people see it.

    python scripts/photographs/photograph.py APP OUT [SYSTEM [PICTURE...]]

The system takes every photograph, from its screen: the app as it was released,
and the system's own wallpaper behind it. Afterwards the desktop around the window
is made clear, and the window keeps the corners and the shadow its system gives it.
A phone's picture is all of its screen. No color is changed, nothing is scaled and
nothing is painted.

GitHub's machines have no screen of high resolution, so one is added. On a Mac,
where macOS leaves its wallpaper off that screen, the same file is shown in a
window under all others, and transparency, motion and scroll bars are set as on a
new Mac. Windows draws Mica without a graphics card. The clock stands at the demo
mail's day.

OUT gets `pictures`, laid out as resources/screenshots, and `screens`, the uncut
photographs. It runs only on GitHub's machines, which are thrown away: it deletes
the app's data and changes the passwords, the clock, the theme and the screen.
.github/workflows/photographs.yml starts it.

The app fetches the README's demo mailbox itself, from a small mail server on
this machine (demo_mailbox.py and demo_server.py).

What differs between systems is in one module for each, such as windows.py. SYSTEM
is the module's name, such as iphone, and the machine's own when it is left out.
PICTURE is one of its pictures, such as desktop, and all are taken when none is named.
A module has:

- `PICTURES`: the looks to photograph, each with the pictures it becomes, by
  their path in resources/screenshots without the theme and `.png`.
- `SEEN`: the size of the window, or of a phone's screen, in pixels.
- `DATA` and `CACHE`: the folders the app keeps its data and its cache in. They
  are read after `prepare`, which may set them.
- `prepare(app)`: get the screen and the desktop ready, and return a line that
  names the system's version and the app's.
- `window()`: the window's size and place, as the app keeps them in
  windows.json.
- `theme(name)`: set the system to `light` or `dark`, with the wallpaper it
  ships for that, and end the script if the system doesn't take it.
- `clock(moment)`: set the clock to a time of the demo's day, and keep the
  system from correcting it. `None` brings the right time back.
- `password(number, secret, kind)`: put a password of the account with this number
  where the app looks for it. The app has started once by then. `kind` is what it
  is for, `password` for the mail.
- `start(look)` and `stop()`: start the app in a look, and end it. `stop` does
  nothing when the app isn't running.
- `focus()`: make the app's window the active one, with nothing over it and the
  pointer beside it. Return whether it is the active one. Where the app may start
  in another look than the one asked for, end the script then.
- `active()`: whether it still is.
- `screen()`: a photograph of the whole screen.
- `place()`: where the window is in that photograph, as left, top, right and
  bottom.
- `cut(whole, place)`: the window with its shadow, clear around it, as an `RGBA`
  image, and where the window's own corner is in it. `None` stands for a picture
  without room around it, such as a phone's. No image at all stands for a window that
  didn't stand still meanwhile, and has the script begin again.
- `finish()`: take back what a machine mustn't keep. It runs after a failure too.

And if it needs them:

- `click(x, y)`: click there in the window, in points from its corner, and take the
  pointer away again.
- `SETTINGS`: settings of the app to add to the demo's.
- `tabs(kept)`: the tabs the app opens with, made from the demo's.
- `refresh()`: copy `DATA` and `CACHE` here again, where the app keeps them on a
  machine of its own. `start` then puts them there and `stop` gets them back.
"""
import contextlib
import importlib
import json
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path

from PIL import Image

import demo_mailbox as demo
import demo_more
import scenes

FIXTURE = Path(__file__).resolve().parents[2] / "resources/screenshots"
SYSTEMS = {"darwin": "mac", "win32": "windows"}
SENDER_ICONS = 7
# The room around a window, left, top, right and bottom, in pixels. It is the least
# that holds the largest shadow of these systems.
ROOM = 240, 240, 240, 240
BEGAN = time.monotonic()


def say(*words):
    print(f"{time.monotonic() - BEGAN:6.1f}", *words, flush=True)


def refresh(system):
    if hasattr(system, "refresh"):
        system.refresh()


def until(system, what, seconds, name):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        refresh(system)
        try:
            if what():
                return say(name)
        except sqlite3.Error:
            pass  # The app is still making its store.
        time.sleep(0.4)
    sys.exit(f"never happened: {name}")


def shows_more(system):
    """Whether a picture shows more than the mail."""
    return any(path in scenes.SCENES for paths in system.PICTURES.values() for path in paths)


def fetch_mail(system, count):
    """The app's own first start, then both accounts, then all their mail."""
    store = system.DATA / "flectar-mail.db"
    system.stop()
    shutil.rmtree(system.DATA, ignore_errors=True)
    look = next(iter(system.PICTURES))
    system.start(look)
    before = []

    def made():
        """All of its tables are there once nothing has changed them for a while."""
        now = demo.ask(store, "PRAGMA schema_version") if store.exists() and demo.ask(store, "SELECT 1 FROM labels") else None
        before.append(now)
        return now and before[-8:] == [now] * 8
    until(system, made, 60, "the app made its store")
    time.sleep(2)
    system.stop()
    demo.add_accounts(store)
    more = shows_more(system)
    if more:
        demo_more.connect(system.DATA)
    con = sqlite3.connect(store)
    settings = demo.SETTINGS | getattr(system, "SETTINGS", {})
    con.execute("INSERT OR REPLACE INTO app_settings VALUES ('settings', ?)", (json.dumps(settings),))
    con.commit()
    con.close()
    for number in range(1, len(demo.ACCOUNTS) + 1):
        system.password(number, demo.PASSWORD, "password")
    for number, kind in demo_more.PASSWORDS if more else []:
        system.password(number, demo.PASSWORD, kind)
    system.start(look)
    until(system, lambda: demo.fetched(store, count), 90, "the app fetched its mail")
    if more:
        until(system, lambda: demo_more.fetched(system.DATA), 90, "the app fetched the calendars and the contacts")
    time.sleep(5)
    refresh(system)
    for name, state, error in demo.ask(store, "SELECT name, sync_state, sync_error FROM accounts"):
        if state != "idle" or error:
            sys.exit(f"the account {name} isn't well: {state}, {error}")


def still(system):
    """Wait until the window stands still, so that the scroll bars it shows at
    the start have faded. Return its last photograph, or None if it moves on or
    is no longer the active one."""
    before, same = None, 0
    end = time.monotonic() + 45
    while time.monotonic() < end and system.active():
        whole = system.screen()
        now = whole.crop(system.place()).tobytes()
        same = same + 1 if now == before else 0
        if same == 4:
            return whole if system.active() else None
        before = now
        time.sleep(1.2)
    return None


def framed(picture, corner, size):
    """The window at its place in the one canvas all windows have."""
    left, top, right, bottom = ROOM
    box = picture.getchannel("A").getbbox()
    reach = (corner[0] - box[0], corner[1] - box[1], box[2] - corner[0] - size[0], box[3] - corner[1] - size[1])
    say("the shadow reaches", *reach, "pixels to the left, up, to the right and down")
    if min(reach) < 0:
        sys.exit("the window's photograph is smaller than the window")
    if any(one > room for one, room in zip(reach, ROOM)):
        sys.exit("the shadow is larger than the room around the window")
    canvas = Image.new("RGBA", (left + size[0] + right, top + size[1] + bottom))
    canvas.paste(picture, (left - corner[0], top - corner[1]))
    return canvas


def set_up(system, scene, box):
    """What the app opens with. It has ended by then."""
    store = system.DATA / "flectar-mail.db"
    if scene.get("thread") and box.count == demo.ask(store, "SELECT count(*) FROM messages")[0][0]:
        box.answer()
        system.start(next(iter(system.PICTURES)))
        until(system, lambda: demo.fetched(store, box.count), 90, "the conversation is there")
        time.sleep(5)
        system.stop()
    con = sqlite3.connect(store)
    kept = json.loads(con.execute("SELECT value FROM app_settings WHERE key = 'settings'").fetchone()[0])
    # Those of another scene go back to what a new app has.
    for name in {name for one in scenes.SCENES.values() for name in one.get("settings", {})}:
        kept.pop(name, None)
    con.execute("UPDATE app_settings SET value = ? WHERE key = 'settings'", (json.dumps(kept | scene.get("settings", {})),))
    con.commit()
    con.close()
    tabs = demo.tabs(store)
    if hasattr(system, "tabs"):
        tabs = system.tabs(tabs)
    if "tabs" in scene:
        tabs = scene["tabs"](tabs)
    (system.DATA / "tabs.json").write_text(json.dumps(tabs))
    (system.DATA / "windows.json").write_text(json.dumps({"main": system.window()}))


def photograph(system, look, paths, scene, theme, out, box):
    """A start of its own, in the theme the system has by then."""
    system.stop()
    set_up(system, scene, box)
    system.clock(demo.TODAY)
    system.start(look)
    time.sleep(12)
    clicks = list(scene.get("clicks", []))
    for _ in range(6):
        system.clock(demo.TODAY)
        whole = None
        if system.focus():
            while clicks:
                system.click(*clicks.pop(0))
                time.sleep(4)
            whole = still(system)
        picture = None
        if whole:
            whole.save(out / "screens" / f"{look}-{paths[0].replace('/', '-')}-{theme}.png")
            place = system.place()
            if (place[2] - place[0], place[3] - place[1]) != system.SEEN:
                sys.exit(f"the window of {look}, {theme} is at {place}, not {system.SEEN} large")
            picture, corner = system.cut(whole, place)
        if picture:
            break
        say("once more: the window wasn't the active one, or didn't stand still")
    else:
        sys.exit(f"no photograph of {look}, {theme}")
    if corner:
        picture = framed(picture, corner, system.SEEN)
    for path in paths:
        file = out / "pictures" / f"{path}-{theme}.png"
        file.parent.mkdir(parents=True, exist_ok=True)
        picture.save(file, optimize=True)
        say(file.relative_to(out), picture.size)


def main():
    # A runner of our own has the first of them too, and isn't thrown away.
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        sys.exit("This would delete Flectar Mail's data on this computer, with all accounts and mail in it, and change"
                 " the clock, the theme and the screen. It runs only on GitHub's machines (.github/workflows/photographs.yml).")
    name = sys.argv[3] if len(sys.argv) > 3 else SYSTEMS.get(sys.platform)
    if len(sys.argv) < 3 or not name:
        sys.exit(__doc__.split("\n\n")[1].strip() + f"\non one of: {', '.join(SYSTEMS)}")
    app, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    system = importlib.import_module(name)
    if asked := sys.argv[4:]:
        unknown = set(asked) - {path for paths in system.PICTURES.values() for path in paths}
        if unknown:
            sys.exit(f"{name} has no picture {', '.join(sorted(unknown))}")
        some = {look: [path for path in paths if path in asked] for look, paths in system.PICTURES.items()}
        system.PICTURES = {look: paths for look, paths in some.items() if paths}
    (out / "screens").mkdir(parents=True, exist_ok=True)
    box = demo.Mailbox(FIXTURE, out / "server.log")
    more = None
    try:
        say(system.prepare(app))
        box.start()
        if shows_more(system):
            more = demo_more.serve(FIXTURE, out / "more.log")
        # First at the right time: the senders' icons come over the network,
        # from sites whose certificates are newer than the demo's day.
        fetch_mail(system, box.count)
        icons = system.CACHE / "sender-icons"
        until(system, lambda: icons.is_dir() and len(list(icons.glob("*.icon"))) >= SENDER_ICONS, 40, "the senders' icons are there")
        time.sleep(3)
        system.stop()
        # Then on the demo's day, whose mail the app calls today's.
        system.clock(demo.TODAY)
        # The app takes no icon from its cache that is newer than the clock, and
        # every photograph sets the clock back to the same minute.
        earlier = demo.TODAY.timestamp() - 3600
        for icon in icons.iterdir():
            os.utime(icon, (earlier, earlier))
        fetch_mail(system, box.count)
        system.stop()
        demo.snooze(system.DATA / "flectar-mail.db")
        shots = [(look, paths, scene) for look in system.PICTURES for scene, paths in scenes.groups(system.PICTURES[look])]
        # A conversation comes last in both themes, since its messages stay.
        for thread in (False, True):
            some = [shot for shot in shots if bool(shot[2].get("thread")) == thread]
            for theme in ("light", "dark") if some else ():
                system.theme(theme)
                for shot in some:
                    photograph(system, *shot, theme, out, box)
    except BaseException as failure:
        say("failed:", repr(failure))
        try:
            system.screen().save(out / "screens/failed.png")
        except (Exception, SystemExit) as error:
            say("no photograph of the failure:", error)
        raise
    finally:
        # From the last to the first, each of them even if one before it failed.
        with contextlib.ExitStack() as after:
            after.callback(box.stop)
            if more:
                after.callback(more.shutdown)
            after.callback(system.finish)
            after.callback(system.clock, None)
            after.callback(system.stop)


if __name__ == "__main__":
    main()
