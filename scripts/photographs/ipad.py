"""An iPad for photograph.py: iphone.py with another device. It stands upright, and
its screen is wide enough for the app to show what it shows on a computer.
"""
import iphone
from iphone import active, clock, cut, finish, focus, password, place, screen, start, stop, theme, window  # noqa: F401

PICTURES = {"flectar": ["ipad", "ipad-calendar"]}
iphone.KIND = r"iPad Air 13-inch \(M(\d+)\)"


def prepare(app):
    global DATA, CACHE, SEEN
    said = iphone.prepare(app)
    DATA, CACHE, SEEN = iphone.DATA, iphone.CACHE, iphone.SEEN
    return said
