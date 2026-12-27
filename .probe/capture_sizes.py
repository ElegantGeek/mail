#!/usr/bin/env python3
"""The texts of the Windows-style look in the real app at 150 %, to compare two builds.

Usage: python capture_sizes.py sizes OUT_DIR APP_EXE SEED_DB (the arguments of capture_finish.py)"""
import json
import os
import shutil
import time

from PIL import ImageGrab

import capture_app as c
import capture_finish as f

SCALE = 1.5
# The rows of Settings, in the window's own units.
PAGES = {"general": 154, "accounts": 194, "sync": 234, "ai": 394, "notifications": 434, "about": 634}


def click(app, hwnd, x, y, wait=1.5):
    left, top, width, height = c.client_on_screen(hwnd)
    x, y = int(x * SCALE), int(y * SCALE)
    c.click(left + (x if x >= 0 else width + x), top + (y if y >= 0 else height + y))
    app.drain(wait)
    c.park_cursor()
    app.drain(0.6)


def pages(language, names):
    f.seed(theme="light", language=language)
    app = c.App(f.EXE, {"SLINT_SCALE_FACTOR": str(SCALE)})
    app.wait_for(c.METRIC_PREFIX, c.READY_EVENT, 90)
    hwnd = app.window()
    f.user32.SetWindowPos(hwnd, None, 0, 0, 1900, 1030, 0x0004)
    app.drain(3.0)
    c.activate(hwnd)
    app.drain(1.0)
    c.park_cursor()
    app.drain(1.0)
    f.shot(hwnd, f"{language}-1-mail")
    click(app, hwnd, 450, 134, 2.5)
    f.shot(hwnd, f"{language}-2-message")
    click(app, hwnd, 24, -24, 2.5)
    for name in names:
        click(app, hwnd, 124, PAGES[name], 1.5)
        f.shot(hwnd, f"{language}-3-{name}")
    # The calendar, whose small texts are the smallest.
    click(app, hwnd, 24, 108, 2.5)
    f.shot(hwnd, f"{language}-4-calendar")
    print(app.close(), flush=True)


def main():
    print(json.dumps({"before": c.system_facts(), "resolution": c.set_resolution(1920, 1080), "notices": f.close_notices(),
                      "minimized": c.clear_desktop()}), flush=True)
    c.set_transparency(False)
    c.set_system_light(True)
    for path in c.profile_dirs():
        shutil.rmtree(path, ignore_errors=True)
    pages("en", PAGES)
    pages("fr", ("general", "accounts", "sync", "ai"))
    pages("de", ("general", "accounts", "notifications"))
    # Windows' own, for its titles.
    os.startfile("ms-settings:personalization")
    time.sleep(12)
    ImageGrab.grab(all_screens=True).save(f.OUT / "9-windows-settings.png")
    f.end_settings()


if __name__ == "__main__":
    main()
