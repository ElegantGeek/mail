"""Lists which font files below some folders have a design for each size, the axis "opsz"."""
import os, struct, sys


def faces(path):
    with open(path, "rb") as f:
        head = f.read(12)
        if head[:4] == b"ttcf":
            f.seek(12)
            starts = struct.unpack(f">{struct.unpack('>I', head[8:12])[0]}I", f.read(4 * struct.unpack(">I", head[8:12])[0]))
        else:
            starts = [0]
        for index, start in enumerate(starts):
            f.seek(start)
            kind, count = struct.unpack(">4sH", f.read(6))
            if kind not in (b"\0\1\0\0", b"true", b"OTTO"):
                return
            f.read(6)
            tables = {}
            for _ in range(count):
                tag, _, at, length = struct.unpack(">4sIII", f.read(16))
                tables[tag.decode("latin1").strip()] = (at, length)
            axes = []
            if "fvar" in tables:
                f.seek(tables["fvar"][0])
                _, first, _, number, size, _, _ = struct.unpack(">IHHHHHH", f.read(16))
                f.seek(tables["fvar"][0] + first)
                rows = f.read(number * size)
                for i in range(number):
                    tag, least, usual, most = struct.unpack(">4siii", rows[i * size:i * size + 16])
                    axes.append((tag.decode("latin1"), least / 65536, usual / 65536, most / 65536))
            yield index, len(starts), axes, [t for t in ("trak", "STAT", "hvgl", "MVAR", "avar") if t in tables]


files = with_axis = 0
for root in sys.argv[1:]:
    for folder, _, names in os.walk(root):
        for name in sorted(names):
            if not name.lower().endswith((".ttf", ".ttc", ".otf", ".otc")):
                continue
            path = os.path.join(folder, name)
            files += 1
            try:
                for index, count, axes, tables in faces(path):
                    if any(a[0] == "opsz" for a in axes):
                        with_axis += 1
                        print(f"{path} | face {index} of {count} | {os.path.getsize(path) / 1e6:.1f} MB | {axes} | {' '.join(tables)}")
            except (OSError, struct.error, ValueError) as error:
                print(path, "can't be read:", error)
print(files, "files,", with_axis, "faces with the axis, in", *sys.argv[1:])
