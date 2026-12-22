"""Every word the CNC programmer wrote in his drawing, one per place, and what his marks mean (Task 73).

The shop, 2026-12-22: "agent also needs to pick up all possible information from [the CNC programmer's] files too. ... I want agent
to reflect same text as in asd file - in particular where is the seam line and where is the miter".

His words stand in three places, and none of them has all:
  - TEXT in the layout (.dxf)
  - the texts of the CAM's own drawing (.asd): cnc/asd.py. A word he types by hand is a text there and only there
  - words that are only strokes in the layout: a word typed by hand comes into the .dxf as lines and arcs, colour 2
    (yellow), none longer than 1 1/4", on the layer TEXT. When he breaks the text up before he saves, the same strokes
    land on a piece layer and the .asd has no such text any more. The font is always the same, so each word is one fixed
    set of strokes (WORDS, from the 475 hand-typed words of 303 programs)

Yellow strokes on a piece layer that touch no longer line are writing: never an open line, a piece or a hole (`take`).

What his marks mean, compared with the templater's colours in the 65 programs that have a template: "X" is an exposed,
polished edge (333 of 342 lie on his green edges), "#" an edge next to an appliance (44 of 46 on his yellow ones), no mark
a wall; "Seam": the edge meets another piece; "Miter", "XMiter": the edge is cut at 45 degrees. All his other words are notes.
"""
from __future__ import annotations

import math
import re

import shapely
from shapely.geometry import LineString, Point

from cnc import limits

TOL = 0.04                      # in: two strokes are the same when their ends and their sagitta agree within this
MAX_STROKES = 3000              # more than this is no writing (untrusted input): not looked at
# every word he has typed by hand, as strokes ((x0, y0), (x1, y1), sagitta), letters 1" high, its lower left corner at 0,0
WORDS = {
    "X": (((0.023, 1.0), (0.778, 0.0), 0.0), ((0.0, 0.0), (0.756, 1.0), 0.0)),
    "#": (((0.42, 1.0), (0.22, 0.0), 0.0), ((0.02, 0.0), (0.22, 1.0), 0.0), ((0.44, 0.6), (0.02, 0.6), 0.0), ((0.42, 0.4), (0.0, 0.4), 0.0)),
    "S": (((0.617, 0.891), (0.095, 0.958), 0.095), ((0.095, 0.958), (0.15, 0.58), 0.122), ((0.15, 0.58), (0.484, 0.469), 0.0),
          ((0.528, 0.058), (0.484, 0.469), 0.135), ((0.095, 0.058), (0.528, 0.058), 0.058), ((0.006, 0.147), (0.095, 0.058), 0.008)),
    "SEAM": (((0.617, 0.891), (0.095, 0.958), 0.095), ((0.095, 0.958), (0.15, 0.58), 0.122), ((0.15, 0.58), (0.484, 0.469), 0.0),
             ((0.528, 0.058), (0.484, 0.469), 0.135), ((0.095, 0.058), (0.528, 0.058), 0.058), ((0.006, 0.147), (0.095, 0.058), 0.008),
             ((1.797, 1.005), (1.13, 1.005), 0.0), ((1.13, 1.005), (1.13, 0.005), 0.0), ((1.13, 0.005), (1.797, 0.005), 0.0),
             ((1.141, 0.538), (1.574, 0.538), 0.0), ((2.319, 0.307), (2.93, 0.307), 0.0), ((2.197, 0.005), (2.586, 1.005), 0.0),
             ((2.586, 1.005), (2.674, 1.005), 0.0), ((2.674, 1.005), (3.041, 0.005), 0.0), ((3.441, 0.005), (3.441, 1.005), 0.0),
             ((3.441, 1.005), (3.497, 1.005), 0.0), ((3.497, 1.005), (3.886, 0.005), 0.0), ((3.886, 0.005), (4.274, 1.005), 0.0),
             ((4.274, 1.005), (4.33, 1.005), 0.0), ((4.33, 1.005), (4.33, 0.005), 0.0)),
    "Bottom": (((5.142, 0.478), (4.742, 0.481), 0.0), ((4.742, 0.481), (4.738, 0.003), 0.239), ((4.738, 0.003), (5.138, 0.0), 0.0),
               ((5.138, 0.0), (5.146, 1.0), 0.0), ((5.146, 1.0), (4.734, 1.003), 0.0), ((4.734, 1.003), (4.731, 0.481), 0.261),
               ((4.008, 0.873), (3.588, 0.876), 0.131), ((3.588, 0.876), (3.586, 0.516), 0.043), ((3.586, 0.516), (4.006, 0.513), 0.131),
               ((4.006, 0.513), (4.008, 0.873), 0.043), ((3.045, 0.115), (3.052, 1.015), 0.0), ((3.167, 0.394), (2.917, 0.396), 0.0),
               ((2.295, 0.121), (2.302, 1.021), 0.0), ((2.417, 0.4), (2.167, 0.402), 0.0), ((1.703, 0.89), (1.283, 0.893), 0.131),
               ((1.283, 0.893), (1.281, 0.533), 0.043), ((1.281, 0.533), (1.701, 0.53), 0.131), ((1.701, 0.53), (1.703, 0.89), 0.043),
               ((0.433, 1.034), (0.43, 0.574), 0.0), ((0.43, 0.574), (0.599, 0.403), 0.05), ((0.599, 0.403), (0.86, 0.561), 0.043),
               ((0.863, 1.031), (0.859, 0.401), 0.0), ((0.003, 1.037), (0.0, 0.577), 0.0), ((0.0, 0.577), (0.169, 0.406), 0.05),
               ((0.169, 0.406), (0.43, 0.564), 0.043)),
    "Miter": (((0.0, 0.0), (0.0, 1.0), 0.0), ((0.0, 1.0), (0.056, 1.0), 0.0), ((0.056, 1.0), (0.444, 0.0), 0.0), ((0.444, 0.0), (0.833, 1.0), 0.0),
              ((0.833, 1.0), (0.889, 1.0), 0.0), ((0.889, 1.0), (0.889, 0.0), 0.0), ((1.518, 0.91), (1.518, 0.83), 0.0),
              ((1.518, 0.0), (1.518, 0.63), 0.0), ((1.389, 0.0), (1.646, 0.0), 0.0), ((2.263, 0.9), (2.263, 0.0), 0.0),
              ((2.143, 0.62), (2.393, 0.62), 0.0), ((2.799, 0.366), (3.279, 0.366), 0.0), ((3.279, 0.366), (3.239, 0.526), 0.012),
              ((3.239, 0.526), (3.049, 0.636), 0.029), ((3.049, 0.636), (2.839, 0.506), 0.035), ((2.839, 0.506), (2.839, 0.146), 0.043),
              ((2.839, 0.146), (3.049, 0.016), 0.035), ((3.049, 0.016), (3.259, 0.126), 0.029), ((4.067, 0.63), (3.807, 0.41), 0.063),
              ((3.808, 0.63), (3.808, 0.0), 0.0), ((3.679, 0.0), (3.936, 0.0), 0.0)),
}

# what a mark is, by its whole text in any case. "S" is a seam in short (Task 74, the planning side's reading: he wrote it on the two ends
# of splash strips that meet, and at the end of long polished edges): it is shown as "Seam"
KINDS = {"x": "exposed", "#": "appliance", "seam": "seam", "s": "seam", **{w: "miter" for w in limits.MITER_MARKS}}
QUIET_LAYERS = {"SABERJET_TABLE", "LEGEND", "DIMENSIONS"}             # the table's zones, the legend, dimension labels
# words in the files that are not his: the machine's legend on the table (the .asd keeps no layer), and the header the template
# program writes below the slab ("Project ID ...", "Thickness  30")
NOT_HIS = re.compile(r"(\d+\S?\s*Water ?jet (Physical|Safety) Limit|Blade Miter Toward Center"
                     r"|Project ID\b.*|Stone Type\b.*|Class Templates|Thickness\s+\d+|Reference)\Z", re.I)
ARROW = re.compile(r"[-<>\s]+\Z")                                     # "---->": an arrow drawn with letters, no word


def kind_of(text) -> str | None:
    """What a mark says of its edge: "exposed", "appliance", "seam" or "miter"; None: a word that is no mark."""
    return KINDS.get(str(text or "").strip().lower())


def is_note(t: dict) -> bool:
    """A word for people: no mark, no part number, no slab ID, no number alone, and nothing of the table's or of the
    template program's."""
    s = str(t.get("text") or "").strip()
    return (bool(re.search(r"[A-Za-z]", s)) and kind_of(s) is None and str(t.get("layer") or "").upper() not in QUIET_LAYERS
            and not s.upper().startswith("SLABID") and not re.fullmatch(r"Part\s*\d+", s, re.I) and not NOT_HIS.match(s)
            and not (len(s) == 1 and str(t.get("layer") or "").upper() != "TEXTSLAYER" and not t.get("hand")))


def for_operator(text: str) -> bool:
    """A note that tells the operator what to do ("Move Slab 6\\" --->", "Keep cutoff for miters", "USE BLOCKS 3 AND 5")."""
    return bool(re.search(r"-{2,}\s*>", text) or re.search(limits.OPERATOR_WORDS, text, re.I))


# ---------------------------------------------------------------------------------------------------------------------
# strokes
# ---------------------------------------------------------------------------------------------------------------------
def stroke(seg) -> tuple:
    """A line or an arc of the layout as a stroke: (one end, the other, its sagitta)."""
    return seg.p0, seg.p1, (0.0 if seg.kind == "line" else seg.r * (1 - math.cos((seg.a1 - seg.a0) / 2)))


def _turn(p, k):
    x, y = p
    return ((x, y), (-y, x), (-x, -y), (y, -x))[k]


def read(strokes) -> tuple:
    """Which words the strokes are: ([(word, its box, quarter turns)], the indices of the strokes that belong to none).
    The word with the most strokes first: "Miter" before "X". Each stroke counts once."""
    n = len(strokes)
    if n > MAX_STROKES:
        return [], list(range(n))
    used, out, cells = [False] * n, [], {}
    cell = 2 * TOL
    for i, (a, b, _) in enumerate(strokes):
        for q in (a, b):
            cells.setdefault((math.floor(q[0] / cell), math.floor(q[1] / cell)), []).append(i)

    def find(a, b, sag, taken):
        cx, cy = math.floor(a[0] / cell), math.floor(a[1] / cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in cells.get((cx + dx, cy + dy), ()):
                    if used[i] or i in taken:
                        continue
                    p, q, s = strokes[i]
                    if abs(s - sag) < TOL and ((math.dist(p, a) < TOL and math.dist(q, b) < TOL) or (math.dist(p, b) < TOL and math.dist(q, a) < TOL)):
                        return i
        return None
    for word, shape in sorted(WORDS.items(), key=lambda kv: -len(kv[1])):
        for k in range(4):
            w = [(_turn(a, k), _turn(b, k), s) for a, b, s in shape]
            for i in range(n):
                for end in (0, 1):
                    if used[i]:
                        break
                    p = strokes[i]
                    d = (p[end][0] - w[0][0][0], p[end][1] - w[0][0][1])
                    if abs(p[2] - w[0][2]) >= TOL or math.dist(p[1 - end], (w[0][1][0] + d[0], w[0][1][1] + d[1])) >= TOL:
                        continue
                    got = [i]
                    for a, b, s in w[1:]:
                        j = find((a[0] + d[0], a[1] + d[1]), (b[0] + d[0], b[1] + d[1]), s, got)
                        if j is None:
                            break
                        got.append(j)
                    if len(got) == len(w):
                        P = [q for j in got for q in strokes[j][:2]]
                        out.append((word, (min(q[0] for q in P), min(q[1] for q in P), max(q[0] for q in P), max(q[1] for q in P)), k))
                        for j in got:
                            used[j] = True
    return out, [i for i in range(n) if not used[i]]


def take(segs, groups, cuts=None) -> list:
    """The lines on the piece layers that are writing: yellow lines and arcs up to WRITE_LONG that hang together with no
    longer line and no line of another colour (`groups`: which lines hang together, as indices). A closed shape along which
    the program cuts is a hole, never writing. Returns their indices."""
    out = []
    for g in groups:
        mine = [segs[i] for i in g]
        if any(s.color != limits.WRITE_COLOR or s.kind == "circle" or s.length > limits.WRITE_LONG for s in mine):
            continue
        if cuts and len(mine) > 1:
            lines = [LineString(s.points()) for s in mine]
            shut = [f for f in shapely.polygonize(lines).geoms if f.area > 1e-6]
            if any(sum(c.intersection(f.exterior.buffer(0.1)).length for c in cuts if c.distance(f) < 0.1) >= 0.5 * f.exterior.length for f in shut):
                continue
        out += g
    return sorted(out)


# ---------------------------------------------------------------------------------------------------------------------
# one word per place
# ---------------------------------------------------------------------------------------------------------------------
def _mid(box) -> tuple:
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def merge(texts, said, words) -> list:
    """All his words, one per place. texts: the TEXT of the layout (its dicts, each given its box by the .asd, `box`); said:
    the texts of the .asd (asd.texts) or None; words: the words read from strokes (read). Returns the list of texts with
    what the layout's own TEXT does not have: a word typed by hand is known by the middle of its box, with no angle."""
    out, pool = list(texts), list(said or [])
    for t in out:                                        # a text of the layout: the same one of the .asd gives its box
        if t.get("x") is None or t.get("y") is None:
            continue
        s = str(t.get("text") or "").strip()
        k = next((k for k, a in enumerate(pool) if not a["hand"] and a["text"].strip() == s and math.dist(a["ins"], (t["x"], t["y"])) <= limits.WORD_SAME), None)
        if k is not None:
            t["box"] = pool.pop(k)["box"]
    for a in pool:
        s = a["text"].strip()
        if not s or NOT_HIS.match(s) or (not a["hand"] and (ARROW.match(s) or re.fullmatch(r"[A-C]|\d+(\.\d+)?", s))):
            continue
        b, (x, y) = a["box"], _mid(a["box"])
        if not a["hand"]:                                # one word there, two in the layout ("Sea" and "m"): the whole word counts
            near = limits.WORD_NEAR if kind_of(s) in ("seam", "miter") else limits.WORD_SAME
            out = [t for t in out if not (t.get("x") is not None and t["text"].strip() and t["text"].strip() in s and t["text"].strip() != s
                                          and Point(t["x"], t["y"]).distance(shapely.box(*b)) <= near)]
        out.append(dict(text=s, x=x, y=y, height=1.0, rot=None if a["hand"] else a["rot"], layer="TEXT", box=b, hand=True, source="asd"))
    for word, b, _ in words:
        x, y = _mid(b)
        if any(t.get("box") and t["text"].strip().lower() == word.lower() and math.dist(_mid(t["box"]), (x, y)) <= limits.WORD_NEAR for t in out):
            continue
        out.append(dict(text=word, x=x, y=y, height=1.0, rot=None, layer="TEXT", box=b, hand=True, source="strokes"))
    return _whole(out)


def _whole(texts) -> list:
    """A word written as two texts, side by side with no room between them, is one ("Mit" and "er")."""
    out = []
    for t in texts:
        p = out[-1] if out else None
        if (p is not None and p.get("box") and t.get("box") and not p.get("hand") and not t.get("hand") and p["layer"] == t["layer"]
                and p.get("height") == t.get("height") and _same_way(p, t) and kind_of(p["text"] + t["text"]) in ("seam", "miter")):
            _, n = _way(p)
            across = abs((t["x"] - p["x"]) * n[0] + (t["y"] - p["y"]) * n[1])
            apart = shapely.box(*p["box"]).distance(shapely.box(*t["box"]))
            if across <= 0.1 * float(p["height"] or 1.0) and apart <= 0.5 * float(p["height"] or 1.0):
                b, c = p["box"], t["box"]
                p.update(text=p["text"] + t["text"], box=(min(b[0], c[0]), min(b[1], c[1]), max(b[2], c[2]), max(b[3], c[3])))
                continue
        out.append(dict(t))
    return out


def _way(t) -> tuple:
    """The direction a text runs in, and the one its letters stand up in."""
    a = math.radians(float(t.get("rot") or 0.0))
    return (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))


def _same_way(p, t) -> bool:
    d = (float(p.get("rot") or 0.0) - float(t.get("rot") or 0.0)) % 360
    return min(d, 360 - d) <= 1.0


def place(t) -> tuple | None:
    """Where a text stands: the middle of its box, else where it is written."""
    if t.get("box"):
        return _mid(t["box"])
    return (t["x"], t["y"]) if t.get("x") is not None and t.get("y") is not None else None


def notes(texts) -> list:
    """His notes, as he reads them: two lines of one note joined ("Move Slab" and '2" ----->'). [dict(text, at, box, rot,
    operator, parts: where each of its lines is written)], those for the operator first, the others in the file's order."""
    rows = []
    prev = None                                          # the text before this one in the file, when it is a line of a note
    for t in texts:
        s = " ".join(str(t.get("text") or "").split())
        at = place(t)
        if at is None or not s or not (is_note(t) or (prev is not None and re.search(r"-{2,}\s*>", s))):
            prev = None
            continue
        box = tuple(t["box"]) if t.get("box") else (at[0], at[1], at[0], at[1])
        if prev is not None and prev[0]["layer"] == t["layer"] and prev[0].get("height") == t.get("height") and _same_way(prev[0], t) and not t.get("hand"):
            u, n = _way(t)
            dx, dy = t["x"] - prev[0]["x"], t["y"] - prev[0]["y"]
            down = -(dx * n[0] + dy * n[1])
            if abs(dx * u[0] + dy * u[1]) <= limits.NOTE_LINE_ALONG and 0 < down <= limits.NOTE_LINE_DOWN * float(t.get("height") or 1.0):
                row = prev[1]
                row["text"] += " " + s
                b = row["box"]
                row["box"] = (min(b[0], box[0]), min(b[1], box[1]), max(b[2], box[2]), max(b[3], box[3]))
                row["at"] = _mid(row["box"])
                row["parts"].append((t["x"], t["y"]))
                prev = (t, row)
                continue
        if not is_note(t):
            prev = None
            continue
        row = dict(text=s, at=at, box=box, rot=t.get("rot"), parts=[(t["x"], t["y"]) if t.get("x") is not None and t.get("y") is not None else at])
        rows.append(row)
        prev = (t, row)
    for r in rows:
        r["operator"] = for_operator(r["text"])
    return [r for r in rows if r["operator"]] + [r for r in rows if not r["operator"]]
