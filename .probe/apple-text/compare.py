"""Compares the widths the system gives its own interface font with those of a shaper that is told the
optical size and the size for the tracking table, or isn't."""
import sys
from fontTools.ttLib import TTFont
import uharfbuzz as hb

TEXTS = ["Choose…", "picnics", "All accounts", "New email", "Search mail", "Connect account", "Ensemble des comptes", "Все учётные записи",
         "The quick brown fox jumps over the lazy dog", "0123456789:.,", "AVATAR To We", "…", "."]
path, log = sys.argv[1:3]
font = TTFont(path, fontNumber=0, lazy=True)
print("axes", [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes])
print("tables", " ".join(sorted(font.keys())))
print("units", font["head"].unitsPerEm)
def tell(what):
    # A table in a form the library doesn't know mustn't end the measuring.
    try:
        what()
    except Exception as error:
        print("not read:", repr(error))

def tracking():
    for value, entry in font["trak"].horizData.items():
        print("trak", value, dict(entry.items()))

def instances():
    names = font["name"]
    for i in font["fvar"].instances:
        print("instance", names.getDebugName(i.subfamilyNameID), i.coordinates)

if "trak" in font:
    tell(tracking)
tell(instances)
axes = {a.axisTag: a for a in font["fvar"].axes}
blob = hb.Blob.from_file_path(path)
face = hb.Face(blob)
UNITS = face.upem

def width(text, size, weight, opsz, ptem):
    shaped = hb.Font(face)
    shaped.scale = (UNITS, UNITS)
    if ptem:
        shaped.ptem = ptem
    values = {"wght": weight}
    if opsz is not None and "opsz" in axes:
        values["opsz"] = max(axes["opsz"].minValue, min(axes["opsz"].maxValue, opsz))
    shaped.set_variations(values)
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(shaped, buffer)
    return sum(p.x_advance for p in buffer.glyph_positions) * size / UNITS

# Whether a line's height hangs on the design.
print("\nascent, descent and gap in each design, in units")
for opsz in (None, 9, 13, 17, 20, 24, 28, 34, 48, 96):
    for weight in (400, 600):
        shaped = hb.Font(face)
        shaped.scale = (UNITS, UNITS)
        shaped.set_variations({"wght": weight} if opsz is None else {"wght": weight, "opsz": opsz})
        extents = shaped.get_font_extents("ltr")
        print("line", opsz, weight, extents.ascender, extents.descender, extents.line_gap)

theirs = {}
for row in open(log):
    parts = row.split()
    if parts and parts[0] == "width":
        theirs[(float(parts[1]), int(parts[2]), int(parts[3]))] = float(parts[4])
REAL = {400: 400, 500: 510, 600: 590, 700: 700}
print("\nsize weight | in all texts: today at 1x, 2x, 3x | with the optical size and the tracking of the size | also with Apple's own weights")
for size in sorted({k[0] for k in theirs}):
    for weight in (400, 500, 600, 700):
        def off(make):
            whole = sum(theirs[(size, weight, i)] for i in range(len(TEXTS)))
            return 100 * (sum(make(t) for t in TEXTS) - whole) / whole
        def worst(make):
            return max((abs(make(t) - theirs[(size, weight, i)]), t) for i, t in enumerate(TEXTS))
        today = [off(lambda t: width(t, size, weight, None, size * k)) for k in (1, 2, 3)]
        right = lambda t: width(t, size, weight, size, size)
        real = lambda t: width(t, size, REAL[weight], size, size)
        print(f"{size:5} {weight} | {today[0]:6.2f}% {today[1]:6.2f}% {today[2]:6.2f}% | {off(right):6.2f}% worst {worst(right)[0]:.3f} {worst(right)[1]!r} | {off(real):6.2f}% worst {worst(real)[0]:.3f} {worst(real)[1]!r}")
print("\none text at a time, 13 and 17 points, regular: theirs, today at 2x and 3x, right")
for size in (13.0, 17.0):
    for i, t in enumerate(TEXTS):
        print(size, repr(t), theirs[(size, 400, i)], *(round(v, 3) for v in (width(t, size, 400, None, size * 2), width(t, size, 400, None, size * 3), width(t, size, 400, size, size))))
