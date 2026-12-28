#!/usr/bin/env python3
"""Put the pictures of finished runs of the Photographs workflow into
resources/screenshots, and draw a sheet of them to look at.

put-in.py [--some] [--sheet FILE] RUN...

RUN is a run's number, or a folder with its artifacts. Of a picture that several
runs have, the last one's counts. Nothing is written when a picture is missing that
the README and its translations, docs, the Linux stores' metainfo file or AltStore's
list name, or when one has another size than the file it replaces or the metainfo
file says. With --some the runs may have only some of them, and the others stay as
they are.

The sheet, target/photographs.png if no other is named, has every picture and its
four corners, enlarged, on white and on the ground of GitHub's dark theme.

It needs Pillow (requirements-linux.txt), oxipng and, for a run's number, gh.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "resources/screenshots"
METAINFO = ROOT / "resources/com.flectar.mail.metainfo.xml"
ALTSTORE = ROOT / "scripts/ios-release.py"
GROUNDS = ("#ffffff", "#0d1117")
# On the sheet, in pixels.
WIDTH, HEIGHT, CORNER, GAP = 528, 330, 160, 8


def named():
    """Every picture that a page or a store shows."""
    pages = [ROOT / "README.md", *(ROOT / "docs").rglob("*.md"), METAINFO]
    found = {name for page in pages for name in re.findall(r"resources/screenshots/([\w/-]+\.png)", page.read_text(encoding="utf-8"))}
    return found | set(re.findall(r'"([\w/-]+-(?:light|dark)\.png)"', ALTSTORE.read_text(encoding="utf-8")))


def sizes():
    """What the metainfo file says of its pictures."""
    entries = re.findall(r'width="(\d+)" height="(\d+)">[^<]*resources/screenshots/([\w/-]+\.png)<', METAINFO.read_text(encoding="utf-8"))
    return {name: (int(width), int(height)) for width, height, name in entries}


def fetch(run, folder):
    if Path(run).is_dir():
        return Path(run)
    subprocess.run(["gh", "run", "download", run, "--dir", folder, "--pattern", "photographs-*"], cwd=ROOT, check=True)
    return folder


def wrong(found, some):
    """What speaks against putting them in."""
    wanted, said, problems = named(), sizes(), []
    for name in sorted(wanted - found.keys()):
        if not some:
            problems.append(f"{name} is missing")
        elif not (FOLDER / name).exists():
            problems.append(f"{name} is missing, and there is none to keep")
    for name, file in sorted(found.items()):
        with Image.open(file) as picture:
            size = picture.size
        if (FOLDER / name).exists():
            with Image.open(FOLDER / name) as old:
                if old.size != size:
                    problems.append(f"{name} is {size} large, the one it replaces {old.size}")
        if said.get(name, size) != size:
            problems.append(f"{name} is {size} large, the metainfo file says {said[name]}")
    return problems


def corners(picture):
    """The four of them, each as far as it is round and a little more."""
    width, height = picture.size
    first = picture.getchannel("A").crop((0, 0, width // 2, 1)).point(lambda value: 255 if value == 255 else 0).getbbox()
    side = max(40, first[0] + 12 if first else 40)
    for left, top in ((0, 0), (width - side, 0), (0, height - side), (width - side, height - side)):
        yield picture.crop((left, top, left + side, top + side)).resize((CORNER, CORNER), Image.Resampling.NEAREST)


def sheet(names, file):
    row, wide = HEIGHT + 24, WIDTH + 4 * (CORNER + GAP) + 3 * GAP
    high = (len(names) + 1) // 2 * row
    whole = Image.new("RGB", (2 * wide, high), "#808080")
    draw = ImageDraw.Draw(whole)
    for number, name in enumerate(names):
        x, y = number % 2 * wide + GAP, number // 2 * row
        draw.text((x, y + 6), name, "#ffffff")
        with Image.open(FOLDER / name) as opened:
            picture = opened.convert("RGBA")
        small = picture.copy()
        small.thumbnail((WIDTH, HEIGHT - GAP))
        whole.paste(small, (x, y + 24), small)
        for line, ground in enumerate(GROUNDS):
            for column, corner in enumerate(corners(picture)):
                tile = Image.new("RGB", corner.size, ground)
                tile.paste(corner, (0, 0), corner)
                whole.paste(tile, (x + WIDTH + GAP + column * (CORNER + GAP), y + 24 + line * (CORNER + 2)))
    file.parent.mkdir(parents=True, exist_ok=True)
    whole.save(file)


def main():
    words = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    words.add_argument("runs", nargs="+", metavar="RUN")
    words.add_argument("--some", action="store_true")
    words.add_argument("--sheet", type=Path, default=ROOT / "target/photographs.png")
    asked = words.parse_args()
    if not shutil.which("oxipng"):
        sys.exit("oxipng isn't installed")
    with tempfile.TemporaryDirectory() as place:
        found = {}
        for number, run in enumerate(asked.runs):
            for file in sorted(fetch(run, Path(place) / f"run-{number}").rglob("pictures/**/*.png")):
                found[file.as_posix().rpartition("/pictures/")[2]] = file
        if not found:
            sys.exit("no pictures there")
        if problems := wrong(found, asked.some):
            sys.exit("nothing is put in:\n" + "\n".join(problems))
        packed = {name: Path(place) / "packed" / name for name in found}
        for name, file in packed.items():
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(found[name], file)
        with ThreadPoolExecutor(4) as several:
            list(several.map(lambda file: subprocess.run(["oxipng", "-o", "4", "--strip", "safe", "-q", file], check=True), packed.values()))
        for name, file in packed.items():
            (FOLDER / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, FOLDER / name)
    sheet(sorted(found), asked.sheet)
    print(f"{len(found)} pictures are in {FOLDER.relative_to(ROOT)}. Look at them on {asked.sheet}.")


if __name__ == "__main__":
    main()
