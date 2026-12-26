#!/usr/bin/env python3
"""steady.py DENSITY PICTURE...   whether the text cursor shows in each picture, as a line above the tip of its round handle.
It has to stand where no letter is. Ends with 1 unless it shows in all of them, and with 2 when one has no handle."""
import os
import subprocess
import sys
from PIL import Image

dp = float(sys.argv[1]) / 160
here = os.path.dirname(os.path.abspath(__file__))
seen, unclear = [], 0
for name in sys.argv[2:]:
    found = subprocess.run([sys.executable, here + "/find_handle.py", name, sys.argv[1]], capture_output=True, text=True).stdout.split("\n")[0].split()
    if not found:
        print(f"     {os.path.basename(name)}: no handle")
        unclear += 1
        continue
    x, y = map(int, found)
    picture = Image.open(name).convert("RGB")
    # The handle's middle is some 11 dp below its tip, and the cursor ends there.
    rows, inked = range(round(y - 27 * dp), round(y - 17 * dp)), 0
    for row in rows:
        ground = picture.getpixel((round(x + 5 * dp), row))
        line = [picture.getpixel((at, row)) for at in range(round(x - 2.5 * dp), round(x + 2.5 * dp) + 1)]
        inked += max(max(abs(a - b) for a, b in zip(pixel, ground)) for pixel in line) > 60
    seen.append(inked >= 0.9 * len(rows))
    print(f"     {os.path.basename(name)}: handle at {x} {y}, {inked} of {len(rows)} rows, the cursor {'shows' if seen[-1] else 'is hidden'}")
print(f"     the cursor shows in {sum(seen)} of {len(seen)} pictures")
sys.exit(2 if unclear else not all(seen))
