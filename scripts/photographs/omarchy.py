"""Omarchy for photograph.py: Hyprland on a screen it makes itself, with the
settings, the themes and the fonts of Omarchy's newest release.

OMARCHY_PATH is a copy of Omarchy's repository. Its settings for Hyprland are used
as they are, without the programs they start with the desktop. Hyprland tiles a
window over the whole screen, so the screen is as large as leaves the window the
size it has in every picture.
"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from linux import (CACHE, DATA, HOME, SCALE, SEEN, State, clock, finish, keep, keyring, password, picture, run, start,  # noqa: F401
                   stop, wait)

PICTURES = {"omarchy": ["looks/omarchy"]}
# The first is the theme a new Omarchy shows.
THEMES = {"dark": "tokyo-night", "light": "catppuccin-latte"}
OMARCHY = Path(os.environ.get("OMARCHY_PATH", "/usr/share/omarchy"))
CURRENT = HOME / ".local/state/omarchy/current/theme"
# Omarchy's gap at the edge of the screen and its border around the window, in points.
GAP, BORDER = 10, 2
SCREEN = tuple(size + 2 * SCALE * (GAP + BORDER) for size in SEEN)


def ask(*words):
    said = run("hyprctl", "-j", *words, must=False)
    try:
        return json.loads(said)
    except ValueError:
        return None


def mine():
    return next((one for one in ask("clients") or [] if "flectar" in one["class"]), None)


def prepare(app):
    State.app = app
    keyring()
    theme("dark")
    settings = HOME / ".config/hypr"
    shutil.copytree(OMARCHY / "config/hypr", settings)
    first = settings / "hyprland.lua"
    lines = first.read_text().splitlines()
    ready = next(number for number, line in enumerate(lines) if line.startswith("dofile("))
    # The desktop's own programs, such as its bar, aren't in the picture.
    lines.insert(ready + 1, 'package.loaded["default.hypr.autostart"] = true')
    first.write_text("\n".join(lines) + "\n")
    with (settings / "monitors.lua").open("a") as monitors:
        monitors.write(f'\nhl.monitor({{ output = "", mode = "{SCREEN[0]}x{SCREEN[1]}@60", position = "0x0", scale = {SCALE} }})\n')
    os.environ |= {"HYPRLAND_HEADLESS_ONLY": "1", "XDG_CURRENT_DESKTOP": "Hyprland", "XDG_SESSION_TYPE": "wayland"}
    keep("hyprland.log", "Hyprland")
    folder = Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr"
    wait(lambda: folder.is_dir() and any(folder.iterdir()), 30, "Hyprland has started")
    os.environ["HYPRLAND_INSTANCE_SIGNATURE"] = next(folder.iterdir()).name
    wait(lambda: ask("version"), 20, "Hyprland answers")
    if not ask("monitors"):
        run("hyprctl", "output", "create", "headless")
    wait(lambda: ask("monitors"), 20, "Hyprland has a screen")
    os.environ["WAYLAND_DISPLAY"] = next(one["wl_socket"] for one in ask("instances"))
    run("dbus-update-activation-environment", "--all")
    wait(lambda: screen().size == SCREEN, 20, "the screen has its size")
    wrong = run("hyprctl", "configerrors")
    if wrong and "no errors" not in wrong:
        raise SystemExit(f"Hyprland doesn't take Omarchy's settings: {wrong}")
    return f"Omarchy {run('git', '-C', OMARCHY, 'describe', '--tags')}, Hyprland {ask('version')['tag']}, {run('fc-match', 'sans-serif')}, {app}"


def window():
    return {"width": SEEN[0] // SCALE, "height": SEEN[1] // SCALE}


def theme(name):
    """Omarchy's own switch, as it runs without a desktop, then Hyprland's reload."""
    result = subprocess.run([OMARCHY / "bin/omarchy-theme-set", THEMES[name]], capture_output=True, text=True, timeout=60,
                            env=os.environ | {"OMARCHY_THEME_HEADLESS": "1", "OMARCHY_PATH": str(OMARCHY),
                                              "PATH": f"{OMARCHY / 'bin'}:{os.environ['PATH']}"})
    if (CURRENT / "colors.toml").read_bytes() != (OMARCHY / "themes" / THEMES[name] / "colors.toml").read_bytes():
        raise SystemExit(f"Omarchy's theme isn't {THEMES[name]}: {result.stdout}{result.stderr}")
    if "HYPRLAND_INSTANCE_SIGNATURE" in os.environ:
        run("hyprctl", "reload")
        time.sleep(2)


def focus():
    return active()


def active():
    now, own = ask("activewindow"), mine()
    return bool(own and now) and now.get("address") == own["address"]


def screen():
    file = State.work / "screen.png"
    run("grim", file)
    return picture(file, "RGB")


def place():
    own = mine()
    (x, y), (width, height) = own["at"], own["size"]
    return tuple(round(SCALE * value) for value in (x, y, x + width, y + height))


def cut(whole, place):
    """The window and the border Hyprland draws around it. It has no shadow and no
    round corners in Omarchy, and nothing in it is clear."""
    left, top, right, bottom = place
    edge = SCALE * ask("getoption", "general:border_size")["int"]
    return whole.crop((left - edge, top - edge, right + edge, bottom + edge)).convert("RGBA"), (edge, edge)
