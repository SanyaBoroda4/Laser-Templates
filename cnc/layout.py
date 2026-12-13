"""Reads the layout saved beside a program (.dxf): where each piece lies on the slab.

The file is a minimal DXF (one ENTITIES section, group codes in any order) that strict readers refuse, so this is a
tolerant reader of code and value pairs. It only ever treats the file as text.

What a layout holds:
  - the pieces: lines, arcs, circles and polylines on the layers 0, APS_GEOMETRY and EXTERNAL. A piece is a closed
    outline; a cut-out is a closed outline lying inside a piece
  - the slab: on the layer EDGEOFSLAB in a slab job (the scanned outline, with a "SlabID ..." text). In a remnant job
    the CNC programmer draws the slab on the piece layers: it is the one outline that holds all the others, with its
    lower left corner at 0,0
  - pierce markers on the layer PIERCE; texts for part numbers, X and # marks, and notes for the operator such as
    "Move Slab 2\" --->", "Seam" and "For Layout Only"; the table outline and the machine's zones on their own layers
  - a shape with the text "For Layout Only" inside it is not a piece of this program
"""
from __future__ import annotations

import math
import os
import re
from collections import Counter
from dataclasses import dataclass, field

import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from cnc import limits

PIECE_LAYERS = {"0", "APS_GEOMETRY", "EXTERNAL"}
SLAB_LAYER = "EDGEOFSLAB"
PIERCE_LAYER = "PIERCE"
QUIET_TEXT_LAYERS = {"SABERJET_TABLE", "LEGEND", "DIMENSIONS"}        # the table's zones, the legend, dimension labels
CLOSE_GAP = 0.5             # in: an outline open by no more than this is closed for the check (A7 still reports it)
ARC_TOL = 0.002             # in: an arc is drawn with chords no further than this from it
# The layout is untrusted input. A real one has a few hundred lines that do not cross and a few dozen closed outlines;
# one far outside that is not worked out (the report says why), so that a broken or hostile file cannot keep the check busy.
MAX_LINES = 5000            # lines and arcs on the piece layers and the slab layer together
MAX_OUTLINES = 400          # closed outlines
MAX_LOOSE = 200             # open ends looked at one by one; the rest are only counted
MAX_CROSSINGS = 5           # crossings per line, on average over a sample of the lines


@dataclass
class Seg:
    """One drawn line, arc or circle. An arc runs counter-clockwise from angle a0 to a1 (radians) round `centre`."""
    kind: str                    # "line", "arc" or "circle"
    layer: str
    color: int | None
    n: int                       # which entity of the file it is (from 1)
    p0: tuple = None
    p1: tuple = None
    centre: tuple = None
    r: float = 0.0
    a0: float = 0.0
    a1: float = 0.0

    def points(self, tol: float = ARC_TOL) -> list:
        if self.kind == "line":
            return [self.p0, self.p1]
        sweep = 2 * math.pi if self.kind == "circle" else self.a1 - self.a0
        step = 2 * math.acos(max(-1.0, min(1.0, 1 - tol / max(self.r, 1e-6)))) if self.r > tol else sweep
        k = max(4 if self.kind == "arc" else 32, int(math.ceil(sweep / max(step, 1e-4))))
        pts = [(self.centre[0] + self.r * math.cos(self.a0 + sweep * i / k),
                self.centre[1] + self.r * math.sin(self.a0 + sweep * i / k)) for i in range(k + 1)]
        if self.kind == "arc":
            pts[0], pts[-1] = self.p0, self.p1
        else:
            pts[-1] = pts[0]
        return pts

    @property
    def length(self) -> float:
        if self.kind == "line":
            return math.dist(self.p0, self.p1)
        return self.r * (2 * math.pi if self.kind == "circle" else self.a1 - self.a0)

    @property
    def mid(self) -> tuple:
        if self.kind == "line":
            return ((self.p0[0] + self.p1[0]) / 2, (self.p0[1] + self.p1[1]) / 2)
        a = self.a0 + (math.pi if self.kind == "circle" else (self.a1 - self.a0) / 2)
        return (self.centre[0] + self.r * math.cos(a), self.centre[1] + self.r * math.sin(a))

    def as_dict(self) -> dict:
        d = dict(kind=self.kind, layer=self.layer, color=self.color)
        if self.kind != "circle":
            d.update(p0=_r6(self.p0), p1=_r6(self.p1))
        if self.kind != "line":
            d.update(centre=_r6(self.centre), radius=round(self.r, 6))
        return d


@dataclass
class Outline:
    """A closed outline of the layout: a piece, a cut-out in a piece, or a shape that is only there for the layout."""
    poly: Polygon                # the outline, filled
    kind: str = "piece"          # "piece", "cut-out" or "layout only"
    parent: "Outline" = None
    cutouts: list = field(default_factory=list)
    edges: list = field(default_factory=list)           # its lines and arcs as drawn, in order where they chain
    part: str | None = None      # the layout's own part number inside it ("Part58")
    closed_for_check: bool = False                      # the outline was open by a small gap
    label: str = ""              # A, B, C ...; A1, A2 ...: given once the cuts are known
    id: int = 0

    @property
    def ring(self):
        return self.poly.exterior

    @property
    def solid(self) -> Polygon:
        """The stone of a piece: its outline without its cut-outs."""
        return self.poly.difference(unary_union([c.poly for c in self.cutouts])) if self.cutouts else self.poly

    @property
    def size(self) -> tuple:
        b = self.poly.bounds
        return (b[2] - b[0], b[3] - b[1])

    @property
    def at(self) -> tuple:
        """A point inside it, for a finding about it as a whole."""
        g = self.solid if self.kind != "cut-out" else self.poly
        c = g.centroid
        q = c if g.contains(c) else g.representative_point()
        return (q.x, q.y)


@dataclass
class Layout:
    name: str = ""
    segs: list = field(default_factory=list)             # on the piece layers
    slab_segs: list = field(default_factory=list)
    slab: Polygon = None
    slab_source: str | None = None                       # "scan" (its own layer), "drawn" (on the piece layers) or None
    slab_problem: str | None = None                      # why there is no slab outline, when there should be one
    slab_id: str | None = None
    outlines: list = field(default_factory=list)         # the top outlines: pieces and layout-only shapes (cut-outs inside)
    loose_ends: list = field(default_factory=list)       # A7: dict(at, gap, to, on_line, n)
    loose_more: int = 0                                  # open ends beyond the first MAX_LOOSE: counted, not looked at
    pierce_marks: list = field(default_factory=list)
    texts: list = field(default_factory=list)
    notes: list = field(default_factory=list)            # texts for the operator, with how often each stands
    unknown: Counter = field(default_factory=Counter)    # (entity type, layer) on the piece layers the reader does not draw
    other_layers: Counter = field(default_factory=Counter)
    problem: str | None = None                           # the file could not be read to its end

    @property
    def pieces(self) -> list:
        return [o for o in self.outlines if o.kind == "piece"]

    @property
    def layout_only(self) -> list:
        return [o for o in self.outlines if o.kind == "layout only"]

    def drawn_by_hand(self) -> bool:
        """A slab outline with few points and its size on a 1/4" grid was drawn by hand, not scanned."""
        if self.slab is None:
            return False
        return (len(self.slab.exterior.coords) <= limits.HAND_DRAWN_POINTS
                and all(abs(v - round(v * 4) / 4) < 1e-6 for v in self.slab.bounds))


def _r6(p):
    return [round(p[0], 6), round(p[1], 6)]


# ---------------------------------------------------------------------------------------------------------------------
# the file
# ---------------------------------------------------------------------------------------------------------------------
def read_pairs(text: str):
    """The (group code, value) pairs of a DXF, and the line where reading had to stop (None: read to the end)."""
    lines = text.splitlines()
    pairs = []
    for i in range(0, len(lines) - 1, 2):
        code = lines[i].strip()
        if not re.fullmatch(r"-?\d+", code):
            return pairs, i + 1
        pairs.append((int(code), lines[i + 1]))
    return pairs, None


def entities(pairs) -> list:
    """The entities of the ENTITIES section (of the whole file when it has no sections): [(type, [(code, value)])]."""
    out, cur, section, sections = [], None, None, False
    for k, (code, value) in enumerate(pairs):
        if code != 0:
            if cur is not None:
                cur[1].append((code, value))
            continue
        cur = None
        v = value.strip().upper()
        if v == "SECTION":
            sections = True
            section = pairs[k + 1][1].strip().upper() if k + 1 < len(pairs) and pairs[k + 1][0] == 2 else "?"
        elif v in ("ENDSEC", "EOF"):
            section = None
        elif section == "ENTITIES" or (section is None and not sections):
            cur = (v, [])
            out.append(cur)
    return out


def _num(codes, code, default=None):
    for c, v in codes:
        if c == code:
            try:
                return float(v)
            except ValueError:
                return default
    return default


def _bulge_arc(p0, p1, bulge, layer, color, n):
    """The arc between two polyline points with a bulge (the tangent of a quarter of its angle; + = counter-clockwise)."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    k = (1 - bulge * bulge) / (4 * bulge)
    c = ((p0[0] + p1[0]) / 2 - dy * k, (p0[1] + p1[1]) / 2 + dx * k)
    a, b = (p0, p1) if bulge > 0 else (p1, p0)
    a0, a1 = math.atan2(a[1] - c[1], a[0] - c[0]), math.atan2(b[1] - c[1], b[0] - c[0])
    while a1 <= a0:
        a1 += 2 * math.pi
    return Seg("arc", layer, color, n, p0=a, p1=b, centre=c, r=math.dist(p0, c), a0=a0, a1=a1)


def _poly_segs(verts, closed, layer, color, n):
    out = []
    pts = verts + ([verts[0]] if closed and len(verts) > 1 else [])
    for (x0, y0, b), (x1, y1, _) in zip(pts, pts[1:]):
        p0, p1 = (x0, y0), (x1, y1)
        if math.dist(p0, p1) < 1e-9:
            continue
        out.append(_bulge_arc(p0, p1, b, layer, color, n) if abs(b) > 1e-9 else Seg("line", layer, color, n, p0=p0, p1=p1))
    return out


def _entity_segs(kind, codes, layer, color, n):
    """The lines and arcs of one entity, or None when the reader does not draw this kind."""
    flip = (_num(codes, 230, 1.0) or 1.0) < 0           # drawn on the mirrored plane: x runs the other way
    if kind == "LINE":
        p0, p1 = (_num(codes, 10), _num(codes, 20)), (_num(codes, 11), _num(codes, 21))
        if None in p0 or None in p1:
            return []
        return [Seg("line", layer, color, n, p0=p0, p1=p1)] if math.dist(p0, p1) > 1e-9 else []
    if kind in ("ARC", "CIRCLE"):
        cx, cy, r = _num(codes, 10), _num(codes, 20), _num(codes, 40)
        if None in (cx, cy, r) or r <= 0:
            return []
        if flip:
            cx = -cx
        if kind == "CIRCLE":
            return [Seg("circle", layer, color, n, centre=(cx, cy), r=r, a0=0.0, a1=2 * math.pi)]
        d0, d1 = _num(codes, 50), _num(codes, 51)
        if d0 is None or d1 is None:
            return []
        if flip:
            d0, d1 = 180 - d1, 180 - d0
        a0, a1 = math.radians(d0), math.radians(d1)
        while a1 <= a0:
            a1 += 2 * math.pi
        if a1 - a0 >= 2 * math.pi - 1e-9:
            return [Seg("circle", layer, color, n, centre=(cx, cy), r=r, a0=0.0, a1=2 * math.pi)]
        return [Seg("arc", layer, color, n, p0=(cx + r * math.cos(a0), cy + r * math.sin(a0)),
                    p1=(cx + r * math.cos(a1), cy + r * math.sin(a1)), centre=(cx, cy), r=r, a0=a0, a1=a1)]
    if kind == "LWPOLYLINE":
        verts = []
        for c, v in codes:
            try:
                f = float(v)
            except ValueError:
                continue
            if c == 10:
                verts.append([f, None, 0.0])
            elif c == 20 and verts:
                verts[-1][1] = f
            elif c == 42 and verts:
                verts[-1][2] = f
        verts = [tuple(v) for v in verts if v[1] is not None]
        closed = int(_num(codes, 70, 0) or 0) & 1 == 1
        return _poly_segs(verts, closed, layer, color, n)
    return None


def read(path: str, name: str | None = None) -> Layout:
    with open(path, "r", encoding="latin-1", newline="") as fh:
        text = fh.read()
    return parse(text, name if name is not None else os.path.splitext(os.path.basename(path))[0])


def parse(text: str, name: str = "") -> Layout:
    lay = Layout(name=name)
    pairs, stopped = read_pairs(text)
    if stopped is not None:
        lay.problem = f"the layout could not be read past line {stopped}: not a pair of a group code and a value"
    ents = entities(pairs)
    poly = None                          # an old-style POLYLINE being read: its points follow as VERTEX entities
    for n, (kind, codes) in enumerate(ents, 1):
        layer = next((v.strip() for c, v in codes if c == 8), "0")
        L = layer.upper()
        color = _num(codes, 62)
        color = int(color) if color is not None else None
        if kind == "VERTEX" and poly is not None:
            x, y = _num(codes, 10), _num(codes, 20)
            if x is not None and y is not None:
                poly["verts"].append((x, y, _num(codes, 42, 0.0) or 0.0))
            continue
        if kind == "SEQEND" and poly is not None:
            segs = _poly_segs(poly["verts"], poly["closed"], poly["layer"], poly["color"], poly["n"])
            _take(lay, poly["layer"].upper(), segs)
            poly = None
            continue
        poly = None
        if kind == "POLYLINE":
            poly = dict(verts=[], closed=int(_num(codes, 70, 0) or 0) & 1 == 1, layer=layer, color=color, n=n)
            continue
        if kind in ("TEXT", "MTEXT"):
            txt = "".join(v for c, v in codes if c in (1, 3)).strip()
            lay.texts.append(dict(text=txt, x=_num(codes, 10), y=_num(codes, 20), height=_num(codes, 40), rot=_num(codes, 50, 0.0),
                                  layer=layer))
            continue
        if L == PIERCE_LAYER and kind == "CIRCLE":
            x, y = _num(codes, 10), _num(codes, 20)
            if x is not None and y is not None:
                lay.pierce_marks.append(dict(x=x, y=y, r=_num(codes, 40), color=color))
            continue
        if L not in PIECE_LAYERS and L != SLAB_LAYER:
            lay.other_layers[layer] += 1
            continue
        segs = _entity_segs(kind, codes, layer, color, n)
        if segs is None:
            lay.unknown[(kind, layer)] += 1
            continue
        _take(lay, L, segs)
    _texts(lay)
    if len(lay.segs) + len(lay.slab_segs) > MAX_LINES:
        lay.problem = f"the layout has more than {MAX_LINES:,} lines and arcs, too many to work out its outlines"
        return lay
    _shapes(lay)
    return lay


def _take(lay, L, segs):
    if L == SLAB_LAYER:
        lay.slab_segs.extend(segs)
    elif L in PIECE_LAYERS:
        lay.segs.extend(segs)
    else:
        lay.other_layers[L] += len(segs)


def _texts(lay):
    notes = Counter()
    for t in lay.texts:
        s = t["text"]
        if s.upper().startswith("SLABID"):
            lay.slab_id = s[6:].strip() or None
            continue
        if (t["layer"].upper() in QUIET_TEXT_LAYERS or not s or s in ("X", "#") or re.fullmatch(r"Part\s*\d+", s, re.I)):
            continue
        notes[s] += 1
    lay.notes = sorted(notes.items(), key=lambda kv: (kv[0].lower(), kv[0]))


# ---------------------------------------------------------------------------------------------------------------------
# from lines to outlines
# ---------------------------------------------------------------------------------------------------------------------
def _snap(segs, tol):
    """Ends of lines within `tol` of each other are one corner: every seg's points with its ends moved to the first
    such end read. Returns the point lists and, for each end, (seg index, which end, corner index)."""
    corners, ends, pts_of = [], [], []
    cells = {}                           # a grid `tol` wide: the corners in each cell, to find a near one without looking at all
    for i, s in enumerate(segs):
        pts = list(s.points())
        if s.kind != "circle":
            for which in (0, -1):
                p = pts[which]
                cx, cy = math.floor(p[0] / tol), math.floor(p[1] / tol)
                near = [k for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k in cells.get((cx + dx, cy + dy), ()) if math.dist(corners[k], p) <= tol]
                if near:
                    k = min(near)
                else:
                    corners.append(p)
                    k = len(corners) - 1
                    cells.setdefault((cx, cy), []).append(k)
                pts[which] = corners[k]
                ends.append((i, which, k))
        pts_of.append(pts)
    return pts_of, ends, corners


def _faces(lines):
    return [f for f in polygonize(unary_union(lines)) if f.area > 1e-6] if lines else []


def _groups(geoms, tol):
    """Which lines hang together (touch or cross within `tol`): a list of lists of indices."""
    parent = list(range(len(geoms)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    if geoms:
        tree = shapely.STRtree(geoms)
        a, b = tree.query(geoms, predicate="dwithin", distance=tol)
        for i, j in zip(a.tolist(), b.tolist()):
            if i < j:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(len(geoms)):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values(), key=lambda g: g[0])


def _chain(edges):
    """The edges in order round their outline, as far as they chain end to end."""
    left, out = list(edges), []
    if not left:
        return out
    out.append(left.pop(0))
    here = out[0].p1 if out[0].kind != "circle" else None
    while left and here is not None:
        k = next((i for i, e in enumerate(left) if e.kind != "circle" and min(math.dist(e.p0, here), math.dist(e.p1, here)) <= limits.SAME_END), None)
        if k is None:
            break
        e = left.pop(k)
        here = e.p1 if math.dist(e.p0, here) <= math.dist(e.p1, here) else e.p0
        out.append(e)
    return out + left


def _shapes(lay):
    tol = limits.SAME_END
    segs = [s for s in lay.segs if s.length > 1e-9]
    pts_of, ends, corners = _snap(segs, tol)
    geoms = [LineString(p) for p in pts_of]
    tree = shapely.STRtree(geoms) if geoms else None
    if geoms:                            # lines that cross each other all over are not a layout of pieces: stop before the heavy work
        sample = geoms[::max(1, len(geoms) // 200)]
        if len(tree.query(sample, predicate="crosses")[0]) > MAX_CROSSINGS * len(sample) + 50:
            lay.problem = "the lines of the layout cross each other all over: it is not a layout of pieces, and its outlines were not worked out"
            return
    # ---- A7: an end that meets no other end
    count = Counter(k for _, _, k in ends)
    loose = [(i, which, k) for i, which, k in ends if count[k] == 1]
    lay.loose_more = max(0, len(loose) - MAX_LOOSE)
    spots = shapely.STRtree([Point(c) for c in corners]) if corners else None
    for i, which, k in loose[:MAX_LOOSE]:
        p = corners[k]
        to = None
        if len(corners) > 1:             # the nearest other corner
            order = sorted((int(j) for j in spots.query(Point(p).buffer(1.0)) if int(j) != k), key=lambda j: (math.dist(p, corners[j]), j))
            j = order[0] if order else min((j for j in range(len(corners)) if j != k), key=lambda j: (math.dist(p, corners[j]), j))
            to = corners[j]
        on = any(int(j) != i for j in tree.query(Point(p), predicate="dwithin", distance=tol))
        lay.loose_ends.append(dict(at=p, gap=(math.dist(p, to) if to else None), to=to, on_line=on, n=segs[i].n, seg=i, corner=k))
    # ---- outlines: each group of lines that hang together, closed where a small gap leaves it open
    faces = []                           # (polygon, the group's seg indices, closed for the check)
    for g in _groups(geoms, tol):
        lines = [geoms[i] for i in g]
        mine = [e for e in lay.loose_ends if e["seg"] in g and not e["on_line"]]
        bridged = False
        if len(mine) == 2 and 0 < math.dist(mine[0]["at"], mine[1]["at"]) <= CLOSE_GAP:
            lines = lines + [LineString([mine[0]["at"], mine[1]["at"]])]
            bridged = True
        for f in _faces(lines):
            faces.append((Polygon(f.exterior), g, bridged))
        if len(faces) > 2 * MAX_OUTLINES:
            break
    # two faces of one group can be the same outline seen twice (a ring and the face inside its hole): keep one of each
    uniq, seen = [], {}
    for poly, g, bridged in sorted(faces, key=lambda t: -t[0].area):
        same = seen.setdefault(round(poly.area, 4), [])
        if not any(poly.symmetric_difference(q).area < 1e-6 for q in same):
            same.append(poly)
            uniq.append((poly, g, bridged))
    if len(uniq) > MAX_OUTLINES:
        lay.problem = f"the layout has more than {MAX_OUTLINES} closed outlines, too many to check"
        return
    outs = []
    for k, (poly, g, bridged) in enumerate(uniq, 1):
        ring = poly.exterior
        edges = [segs[i] for i in g if ring.distance(Point(segs[i].mid)) <= 2 * tol]
        outs.append(Outline(poly=poly, edges=_chain(edges), closed_for_check=bridged, id=k))
    # ---- which outline lies in which: the smallest one that holds it
    if outs:
        wider = shapely.STRtree([o.poly.buffer(0.01) for o in outs])
        for k, o in enumerate(outs):
            inside = [outs[int(j)] for j in wider.query(o.poly, predicate="within") if int(j) != k and outs[int(j)].poly.area > o.poly.area]
            o.parent = min(inside, key=lambda q: q.poly.area) if inside else None

    def depth(o):
        return 0 if o.parent is None else 1 + depth(o.parent)
    # ---- the slab
    slab_faces = []
    if lay.slab_segs:
        sp, _, _ = _snap([s for s in lay.slab_segs if s.length > 1e-9], tol)
        slab_faces = _faces([LineString(p) for p in sp])
        if slab_faces:
            lay.slab = Polygon(max(slab_faces, key=lambda f: f.area).exterior)
            lay.slab_source = "scan"
        else:
            lay.slab_problem = "the slab outline on its layer is not closed"
    if lay.slab is None and not lay.slab_segs and len(outs) > 1:
        top = [o for o in outs if o.parent is None]
        big = max(top, key=lambda o: o.poly.area)
        rest = [o for o in outs if o is not big]
        mostly_in = all(o.poly.intersection(big.poly).area >= 0.5 * o.poly.area for o in rest)
        at_origin = abs(big.poly.bounds[0]) <= 0.05 and abs(big.poly.bounds[1]) <= 0.05
        deep = max(depth(o) for o in outs) >= 2 and len(top) == 1
        if mostly_in and (at_origin or deep):
            lay.slab, lay.slab_source = big.poly, "drawn"
            outs = rest
            for o in outs:
                if o.parent is big:
                    o.parent = None
        elif mostly_in and len(top) == 1:
            lay.slab_problem = ("one outline holds all the others but does not start at 0,0, so it was taken for a piece "
                                "and not for the slab")
    # ---- pieces, their cut-outs, and shapes that are only there for the layout
    for o in outs:
        d = depth(o)
        if d % 2 == 1:
            o.kind = "cut-out"
            o.parent.cutouts.append(o)
    top = [o for o in outs if o.kind != "cut-out"]
    for o in top:
        o.parent = None if depth(o) == 0 else o.parent
        o.cutouts.sort(key=lambda c: (round(c.poly.bounds[0], 3), round(c.poly.bounds[1], 3)))
        inside = [t for t in lay.texts if t["x"] is not None and t["y"] is not None and o.solid.contains(Point(t["x"], t["y"]))]
        if any("layout only" in t["text"].lower() for t in inside):
            o.kind = "layout only"
        o.part = next((t["text"] for t in inside if re.fullmatch(r"Part\s*\d+", t["text"], re.I)), None)
    lay.outlines = sorted(top, key=lambda o: (-round(o.poly.area, 3), round(o.poly.bounds[0], 3), round(o.poly.bounds[1], 3)))
    for k, o in enumerate(lay.outlines, 1):
        o.id = k


# ---------------------------------------------------------------------------------------------------------------------
# the corners of an outline (A9)
# ---------------------------------------------------------------------------------------------------------------------
def loop(edges) -> list | None:
    """The lines and arcs of a closed outline in order of travel: [(seg, forward?)], or None when they do not chain
    into one closed loop. A circle alone is a loop."""
    edges = [e for e in edges if e.length > 1e-9]
    if not edges:
        return None
    if len(edges) == 1:
        return [(edges[0], True)] if edges[0].kind == "circle" else None
    if any(e.kind == "circle" for e in edges):
        return None
    tol = 2 * limits.SAME_END
    left, out = list(edges[1:]), [(edges[0], True)]
    here = edges[0].p1
    while left:
        k = next((i for i, e in enumerate(left) if min(math.dist(e.p0, here), math.dist(e.p1, here)) <= tol), None)
        if k is None:
            return None
        e = left.pop(k)
        fwd = math.dist(e.p0, here) <= math.dist(e.p1, here)
        out.append((e, fwd))
        here = e.p1 if fwd else e.p0
    return out if math.dist(here, edges[0].p0) <= tol else None


def _tangent(seg, fwd: bool, at_end: bool) -> tuple:
    """The direction of travel at the start or the end of a line or arc travelled forward (as drawn) or backward."""
    if seg.kind == "line":
        a, b = (seg.p0, seg.p1) if fwd else (seg.p1, seg.p0)
        d = math.dist(a, b)
        return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
    ang = (seg.a1 if at_end else seg.a0) if fwd else (seg.a0 if at_end else seg.a1)
    return (-math.sin(ang), math.cos(ang)) if fwd else (math.sin(ang), -math.cos(ang))


def corners(outline, min_turn: float = 20.0, max_radius: float = 12.0) -> list | None:
    """The corners of an outline as drawn: a corner is an arc that turns the edge (a radius), or a spot where the edge
    changes direction at a point (square, radius 0). `min_turn` (degrees) and `max_radius` are the template checker's
    own figures for what a corner is, handed in with the template. Each corner: dict(vertex, at, radius, turn):
    vertex is where its two edges meet, or would meet without the radius. None when the outline's lines do not chain."""
    ch = loop(outline.edges)
    if ch is None:
        return None
    out, n = [], len(ch)
    if n == 1:
        return out
    for i, (s, fwd) in enumerate(ch):
        nxt, nfwd = ch[(i + 1) % n]
        end = s.p1 if fwd else s.p0
        sweep = math.degrees(s.a1 - s.a0) if s.kind == "arc" else 0.0
        if s.kind == "arc" and sweep >= min_turn and s.r <= max_radius:
            p, q = (s.p0, s.p1) if fwd else (s.p1, s.p0)
            u, v = _tangent(s, fwd, False), _tangent(s, fwd, True)
            den = u[0] * v[1] - u[1] * v[0]
            if abs(den) < 1e-9:
                vertex = s.mid
            else:
                t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
                vertex = (p[0] + u[0] * t, p[1] + u[1] * t)
            out.append(dict(vertex=vertex, at=s.mid, radius=s.r, turn=sweep))
        u, v = _tangent(s, fwd, True), _tangent(nxt, nfwd, False)
        turn = abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))
        if turn >= min_turn:
            out.append(dict(vertex=end, at=end, radius=0.0, turn=turn))
    return out
