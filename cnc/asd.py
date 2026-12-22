"""What the CNC programmer's CAM drawing (the .asd he sends with the program) says: the blade it used, and its texts.

Task 53 (the shop, 2026-12-16: "[the CNC programmer] changes all the settings in case we change the blade. ... Agent must take that into
account when he is doing its judgements."). The program itself only says `T1 D1`, the saw's own tool table; the CAM's
drawing keeps each operation's tool. Its records, as found in the real files and checked against the CAM's own dumps
(the `OP` lines: tool name and width): a tool's name stands twice, 260 bytes apart, null-padded; its width (the blade's
kerf, the jet's) is a 4-byte float 556 bytes after the first name, and a blade's radius a 4-byte float 564 bytes after it
(the waterjet's record has 3.0 there, not a radius).

Task 73 (the shop, 2026-12-22: "I want agent to reflect same text as in asd file"): its texts, each with its place. Found
in 302 real files and checked against their layouts: 4,797 of 4,804 texts of the .dxf files stand in the .asd at the same
place with the same angle. A word typed by hand has its insertion point at (0, 0), whatever it looks like; its place is its
box, and the layout has it only as strokes (cnc/writing.py).

The file is untrusted: it is only read as bytes, never run, and nothing in it is trusted beyond these numbers and words,
each checked against a plausible range. Not found, or not plausible: None, and the check takes the usual numbers.
"""
from __future__ import annotations

import math
import os
import struct
from collections import Counter

MITER_ANGLE = 45.5              # degrees: the CAM's miter tool cuts at this tilt (its width is the kerf on the top face)

NAME_MIN, NAME_MAX = 3, 40      # a tool's name: this many printable characters, then a zero byte
SECOND = 260                    # bytes from the first copy of the name to the second
WIDTH_AT = 556                  # bytes from the first copy to the tool's width (float, little-endian)
RADIUS_AT = 564                 # ... and to a blade's radius
BLADE_RADIUS = (4.0, 12.0)      # in: a saw blade's radius lies in this range (the waterjet's record has 3.0 there)
BLADE_KERF = (0.05, 0.5)        # in: a saw blade's kerf
MAX_BYTES = 50_000_000          # a bigger file is not read
# a text's record, from B, where its first box starts: its insertion point at B-80 and B-72 (doubles), its angle at B-32, its
# box at B (4 doubles), its length with the closing zero at B+42 (int32), its letters from B+46 (UTF-16), then the same box again,
# four zero bytes, a length and the font's name, from which the search starts
FONT = "AStencil".encode("utf-16-le")
MAX_CHARS = 300                 # a text's letters
MAX_TEXTS = 5000                # texts of one file: a real one has a few dozen


def _name_at(data: bytes, o: int) -> str | None:
    end = data.find(b"\x00", o, o + NAME_MAX + 1)
    if end < 0 or end - o < NAME_MIN:
        return None
    raw = data[o:end]
    if not all(32 <= b < 127 for b in raw):
        return None
    return raw.decode("ascii")


def tools(data: bytes) -> list:
    """Every tool record of the file: [(name, width, radius)], in the order they stand."""
    out = []
    n = len(data)
    o = 0
    while True:
        o = data.find(b"\x00", o)                    # a name ends at a zero byte; look at what comes before each run
        if o < 0 or o >= n:
            break
        start = o
        while start > 0 and 32 <= data[start - 1] < 127 and o - start < NAME_MAX:
            start -= 1
        name = _name_at(data, start) if o - start >= NAME_MIN else None
        if name and start + RADIUS_AT + 4 <= n and data[start + SECOND:start + SECOND + len(name) + 1] == name.encode("ascii") + b"\x00" \
                and (start == 0 or data[start - 1] == 0):
            width = struct.unpack_from("<f", data, start + WIDTH_AT)[0]
            radius = struct.unpack_from("<f", data, start + RADIUS_AT)[0]
            out.append((name, round(width, 4), round(radius, 4)))
            o = start + SECOND + len(name) + 1
            continue
        o += 1
    return out


def blade(path: str | None) -> dict | None:
    """The saw blade of the drawing next to a program: {name, kerf, radius, records} (the most frequent of its blade
    records), or None when there is no such file or no plausible blade record in it."""
    if not path or not os.path.isfile(path) or os.path.getsize(path) > MAX_BYTES:
        return None
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    rows = [(nm, w, r) for nm, w, r in tools(data)
            if BLADE_RADIUS[0] <= r <= BLADE_RADIUS[1] and BLADE_KERF[0] <= w <= BLADE_KERF[1]]
    if not rows:
        return None
    straight = [x for x in rows if "MITER" not in x[0].upper()]
    (name, kerf, radius), k = Counter(straight or rows).most_common(1)[0]
    how = "its record"
    if not straight:                     # only the tilted blade's record: its width is the kerf on the top face at 45.5 degrees
        kerf, how = round(kerf * math.cos(math.radians(MITER_ANGLE)), 4), f"its {name} record (the kerf at {MITER_ANGLE} degrees, set upright)"
    return dict(name=name, kerf=kerf, radius=radius, how=how, records=len(rows), others=sorted({x for x in rows if x != (name, kerf, radius)}))


def texts(path: str | None) -> list | None:
    """The texts of the CAM's drawing: [dict(text, ins (its insertion point), box (x0, y0, x1, y1), rot (degrees; None: typed
    by hand, not known), hand)], in the file's order; None when there is no such file or it is not read."""
    if not path or not os.path.isfile(path) or os.path.getsize(path) > MAX_BYTES:
        return None
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    out, i = [], data.find(FONT)
    while i >= 0 and len(out) < MAX_TEXTS:
        t = _text_before(data, i - 40)
        if t is not None:
            out.append(t)
        i = data.find(FONT, i + 2)
    return out


def _text_before(data: bytes, end: int) -> dict | None:
    """The text whose letters (the closing zero included) end at `end`, or None: its length, its box twice and every number of
    its record have to fit."""
    if end <= 128 or data[end - 2:end] != b"\0\0":
        return None
    box2 = data[end:end + 32]
    for n in range(1, MAX_CHARS):
        s = end - 2 * n
        b = s - 46
        if b < 80:
            return None
        if struct.unpack_from("<i", data, s - 4)[0] != n or data[b:b + 32] != box2:
            continue
        x, y = struct.unpack_from("<2d", data, b - 80)
        angle = struct.unpack_from("<d", data, b - 32)[0]
        box = struct.unpack("<4d", box2)
        if not all(math.isfinite(v) and abs(v) < 1e4 for v in (x, y, angle, *box)) or box[2] < box[0] or box[3] < box[1]:
            return None
        hand = x == 0 and y == 0
        return dict(text=data[s:end - 2].decode("utf-16-le", "replace"), ins=(x, y), box=box, rot=None if hand else angle % 360.0, hand=hand)
    return None


def beside(program_path: str) -> str | None:
    """The CAM drawing beside a program: the same name with .asd (any case), or None."""
    stem = os.path.splitext(program_path)[0]
    folder = os.path.dirname(program_path) or "."
    want = os.path.basename(stem).lower() + ".asd"
    try:
        for f in os.listdir(folder):
            if f.lower() == want:
                return os.path.join(folder, f)
    except OSError:
        return None
    return None
