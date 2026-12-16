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
from functools import cached_property

import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from cnc import limits

PIECE_LAYERS = {"0", "APS_GEOMETRY", "EXTERNAL"}
# the edge layers of the templater's other program (its legend in the private rulebook), which the CNC programmer's
# drawings may carry over: a closed outline on one is read only when it lies inside a piece and the waterjet cuts round
# it (Task 51: an oval sink on GREEN_EASED). Of these, only GREEN_EASED is in the layouts of Dec 16.
TEMPLATE_EDGE_LAYERS = {"RED_UNFINISHED", "GREEN_EASED", "ORANGE_FLAT_POLISHED", "YELLOW_DESIGNERS_EDGE", "ORCHID_MITER"}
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


def _fold(a: float) -> float:
    """An angle in degrees, folded to (-45, 45]: a direction and the one at right angles to it are one way of lying."""
    a = a % 90.0
    return a - 90.0 if a > 45.0 else a


def own_turn(lines) -> float:
    """How far an outline lies turned off the slab's axes, in degrees (Task 56): the direction most of its straight edges
    run in, by their length, folded to (-45, 45]. lines: [(p0, p1)]; edges under OWN_EDGE_MIN do not count, so a round
    shape is not turned. 0.0 when nothing tells, or when it lies more than TURNED_MAX off the axes (then it is not a
    piece laid a little turned, and its box is its size)."""
    weight = {}
    for p0, p1 in lines:
        length = math.dist(p0, p1)
        if length < limits.OWN_EDGE_MIN:
            continue
        k = round(_fold(math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))), 2)
        weight[k] = weight.get(k, 0.0) + length
    if not weight:
        return 0.0
    keys = sorted(weight)
    best = max(keys, key=lambda k: sum(weight[j] for j in keys if abs(j - k) <= limits.OWN_SAME_WAY))
    near = [j for j in keys if abs(j - best) <= limits.OWN_SAME_WAY]
    turn = sum(j * weight[j] for j in near) / sum(weight[j] for j in near)
    return 0.0 if round(abs(turn), 2) > limits.TURNED_MAX else turn         # read to 0.01 degree: TURNED_MAX itself counts


def own_size(poly: Polygon, turn: float) -> tuple:
    """An outline's width and height in its own frame: turned back by `turn` degrees round its centre (width along the
    slab's x, as for its box). Its box on the slab when it is not turned."""
    g = affinity.rotate(poly, -turn, origin="centroid") if turn else poly
    b = g.bounds
    return (b[2] - b[0], b[3] - b[1])


def poly_lines(poly: Polygon) -> list:
    """The sides of a polygon as [(p0, p1)]: an outline kept as points alone (a record) tells its turn by them."""
    pts = list(poly.exterior.coords)
    return list(zip(pts, pts[1:]))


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
    layer: str | None = None     # a cut-out read on a template layer (TEMPLATE_EDGE_LAYERS), its layer; else None

    @property
    def ring(self):
        return self.poly.exterior

    @property
    def solid(self) -> Polygon:
        """The stone of a piece: its outline without its cut-outs."""
        return self.poly.difference(unary_union([c.poly for c in self.cutouts])) if self.cutouts else self.poly

    @property
    def size(self) -> tuple:
        """Its box on the slab's axes: where it lies. Never its size in words: that is `own`."""
        b = self.poly.bounds
        return (b[2] - b[0], b[3] - b[1])

    @cached_property
    def turn(self) -> float:
        """How far it lies turned off the slab's axes, in degrees (Task 56), by its straight edges as drawn."""
        lines = [(e.p0, e.p1) for e in self.edges if e.kind == "line"] or poly_lines(self.poly)
        return own_turn(lines)

    @cached_property
    def own(self) -> tuple:
        """Its own width and height, turned with it (Task 56): what every line that names it by its size says. Job A's
        island lies 0.2 degrees off the slab's axes: its own size is 74 5/8" x 40 9/16", its box 74 3/4" x 40 13/16"."""
        return own_size(self.poly, self.turn)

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
    slab_id_at: tuple | None = None                      # where the slab ID is written
    slab_marks: list = field(default_factory=list)       # boxes drawn on a remnant's edge with its outline (Task 63):
                                                         # polygons, never pieces
    slab_loose: list = field(default_factory=list)       # open ends of the remnant's own drawing (Task 63): not A7's
    outlines: list = field(default_factory=list)         # the top outlines: pieces and layout-only shapes (cut-outs inside)
    loose_ends: list = field(default_factory=list)       # A7: dict(at, gap, to, on_line, n)
    loose_more: int = 0                                  # open ends beyond the first MAX_LOOSE: counted, not looked at
    dimensions: list = field(default_factory=list)       # the CNC programmer's dimensions (Task 49): dict(value, text, tips,
                                                         # at, segs); never an outline or an open end
    pierce_marks: list = field(default_factory=list)
    texts: list = field(default_factory=list)
    notes: list = field(default_factory=list)            # texts for the operator, with how often each stands
    unknown: Counter = field(default_factory=Counter)    # (entity type, layer) on the piece layers the reader does not draw
    template_segs: list = field(default_factory=list)    # lines on the template program's edge layers (Task 51)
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


def read(path: str, name: str | None = None, cuts=None, jets=None) -> Layout:
    """cuts: the program's cuts as lines (shapely), so that an arrow along which the program cuts is not taken for a
    dimension of the CNC programmer's; None: not known."""
    with open(path, "r", encoding="latin-1", newline="") as fh:
        text = fh.read()
    return parse(text, name if name is not None else os.path.splitext(os.path.basename(path))[0], cuts, jets)


def parse(text: str, name: str = "", cuts=None, jets=None) -> Layout:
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
        if L in TEMPLATE_EDGE_LAYERS:        # kept apart: read only as a cut-out the waterjet cuts round (Task 51)
            lay.other_layers[layer] += 1
            lay.template_segs.extend(_entity_segs(kind, codes, layer, color, n) or [])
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
    _dimensions(lay, cuts)
    _shapes(lay, cuts)
    if not lay.problem:
        _template_holes(lay, jets)
    return lay


def _template_holes(lay, jets):
    """Task 51: a closed outline on a template layer (TEMPLATE_EDGE_LAYERS) that lies inside a piece, clear of its other
    cut-outs, and that the waterjet cuts round (its runs pass within TEMPLATE_HOLE_JET of it along TEMPLATE_HOLE_SHARE of
    it) is a cut-out of that piece: the oval sink of a vanity the template program drew (the shop, 2026-12-16: "a vanity
    with an oval sink which is cut by waterjet so a pierce is the must inside the cut out"). `jets`: the program's
    waterjet runs as lines; None: not known, and nothing is read."""
    segs = [s for s in lay.template_segs if s.length > 1e-9]
    if not segs or not jets or not lay.outlines:
        return
    pts_of, _, _ = _snap(segs, limits.SAME_END)
    k = max([o.id for o in lay.outlines] + [c.id for o in lay.outlines for c in o.cutouts] + [0])
    for f in _faces([LineString(p) for p in pts_of]):
        poly = Polygon(f.exterior)
        if poly.area < limits.TEMPLATE_HOLE_MIN:
            continue
        host = next((o for o in lay.outlines if o.kind == "piece" and o.poly.contains(poly)), None)
        if host is None or any(c.poly.intersects(poly) for c in host.cutouts):
            continue
        zone = poly.exterior.buffer(limits.TEMPLATE_HOLE_JET)
        run = sum(j.intersection(zone).length for j in jets if j.intersects(zone))
        if run < limits.TEMPLATE_HOLE_SHARE * poly.exterior.length:
            continue
        edges = [s for s in segs if poly.exterior.distance(Point(s.mid)) <= 2 * limits.SAME_END]
        layers = Counter(s.layer for s in edges)
        k += 1
        host.cutouts.append(Outline(poly=poly, kind="cut-out", parent=host, edges=_chain(edges), id=k,
                                    layer=(layers.most_common(1)[0][0] if layers else None)))
        host.cutouts.sort(key=lambda c: (round(c.poly.bounds[0], 3), round(c.poly.bounds[1], 3)))


def _take(lay, L, segs):
    if L == SLAB_LAYER:
        lay.slab_segs.extend(segs)
    elif L in PIECE_LAYERS:
        lay.segs.extend(segs)
    else:
        lay.other_layers[L] += len(segs)
        if L in TEMPLATE_EDGE_LAYERS:
            lay.template_segs.extend(segs)


def _texts(lay):
    notes = Counter()
    for t in lay.texts:
        s = t["text"]
        if s.upper().startswith("SLABID"):
            lay.slab_id = s[6:].strip() or None
            lay.slab_id_at = (t["x"], t["y"]) if t["x"] is not None and t["y"] is not None else None
            continue
        if (t["layer"].upper() in QUIET_TEXT_LAYERS or not s or s in ("X", "#") or re.fullmatch(r"Part\s*\d+", s, re.I)):
            continue
        notes[s] += 1
    lay.notes = sorted(notes.items(), key=lambda kv: (kv[0].lower(), kv[0]))


# ---------------------------------------------------------------------------------------------------------------------
# the CNC programmer's dimensions (Task 49; the planning chat on his splash program of 2026-12-15: two dimensions, 1.514
# and 11.382, were read as eight open ends, four cut-outs with no cuts and two outlines with no cuts)
# ---------------------------------------------------------------------------------------------------------------------
def _key(p) -> tuple:
    return (round(p[0], 3), round(p[1], 3))


def _far(s, p) -> tuple:
    """The other end of a line that ends at p."""
    return s.p1 if math.dist(s.p0, p) < 1e-3 else s.p0


def _ends(lines) -> dict:
    ends = {}
    for s in lines:
        for p in (s.p0, s.p1):
            ends.setdefault(_key(p), []).append(s)
    return ends


def _arrows(lines, ends) -> list:
    """Every arrowhead: two equal sides from its tip, and its base between their other ends, drawn as one line or as two
    halves that meet at its middle. Returns [dict(tip, axis (unit vector from the base to the tip), long, wide, segs)]."""
    def between(a, b, skip):
        return next((s for s in ends.get(_key(a), []) if id(s) not in skip and math.dist(_far(s, a), b) < 1e-3), None)
    out, seen = [], set()
    for here in ends.values():
        for i in range(len(here)):
            for j in range(i + 1, len(here)):
                s1, s2 = here[i], here[j]
                if abs(s1.length - s2.length) > 0.01:
                    continue
                tip = s1.p0 if any(math.dist(s1.p0, q) < 1e-3 for q in (s2.p0, s2.p1)) else s1.p1
                a, b = _far(s1, tip), _far(s2, tip)
                if math.dist(a, b) < 1e-6:
                    continue
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                skip = {id(s1), id(s2)}
                base = between(a, b, skip)
                parts = [base] if base is not None else [between(a, m, skip), between(b, m, skip)]
                if any(x is None for x in parts):
                    continue
                key = frozenset(id(x) for x in [s1, s2] + parts)
                L = math.dist(m, tip)
                if key in seen or L < 1e-6:
                    continue
                seen.add(key)
                out.append(dict(tip=tip, axis=((tip[0] - m[0]) / L, (tip[1] - m[1]) / L), long=L, wide=math.dist(a, b), segs=[s1, s2] + parts))
    return out


def _on_line(s, p, u) -> bool:
    """A line lies on the line through p along u."""
    return all(abs((q[0] - p[0]) * u[1] - (q[1] - p[1]) * u[0]) <= limits.DIM_ON_LINE for q in (s.p0, s.p1))


def _along(s, u, across: bool = False) -> bool:
    d = math.dist(s.p0, s.p1)
    if d < 1e-9:
        return False
    v = ((s.p1[0] - s.p0[0]) / d, (s.p1[1] - s.p0[1]) / d)
    c = abs(v[0] * u[0] + v[1] * u[1])
    return (c <= math.sin(math.radians(limits.DIM_ANGLE))) if across else (c >= math.cos(math.radians(limits.DIM_ANGLE)))


def _passes(s, p) -> bool:
    return LineString([s.p0, s.p1]).distance(Point(p)) <= limits.DIM_ON_LINE


def _leaders(shafts, tips, color, ends, skip) -> list:
    """The leaders that go on from the far end of a shaft toward the number (a short elbow): each a chain of lines of the
    arrows' colour, one line at each joint, that ends free within DIM_LEADER lines and DIM_LEADER_LONG inches. An
    outline is closed and never ends free, so none of its lines is taken."""
    out = []
    for s in shafts:
        for p in (s.p0, s.p1):
            if min(math.dist(p, t) for t in tips) <= limits.DIM_ON_LINE:
                continue                                 # the end at a tip
            chain, at, prev, long = [], p, s, 0.0
            while len(chain) < limits.DIM_LEADER:
                nxt = [o for o in ends.get(_key(at), []) if o is not prev and id(o) not in skip]
                if len(nxt) != 1 or nxt[0].color != color or nxt[0] in chain:
                    break
                o = nxt[0]
                long += o.length
                if long > limits.DIM_LEADER_LONG:
                    break
                chain.append(o)
                prev, at = o, _far(o, at)
                if not [x for x in ends.get(_key(at), []) if x is not o]:
                    out += chain                         # it ends free: a leader
                    break
    return out


def _loose(cands, arrow_segs, ends) -> list:
    """Of the lines that could be a dimension's shafts and extension lines, those whose ends meet no other line: an
    outline's edge that runs through a tip has its corners, and stays."""
    keep = list(cands)
    while True:
        mine = {id(s) for s in keep} | {id(s) for s in arrow_segs}
        nxt = [s for s in keep if all(id(o) in mine for p in (s.p0, s.p1) for o in ends.get(_key(p), []))]
        if len(nxt) == len(keep):
            return keep
        keep = nxt


def _cut_along(s, cuts) -> bool:
    """A cut of the program runs along this line, over half its length or more."""
    zone = LineString([s.p0, s.p1]).buffer(limits.DIM_CUT_NEAR)
    return any(c.intersection(zone).length >= 0.5 * s.length for c in cuts if c.intersects(zone))


def _dimensions(lay, cuts=None):
    """Takes the CNC programmer's dimensions out of the lines of the layout (`lay.dimensions`): its number (TEXT on a
    layer named like DIMENSIONS) with the two arrows whose tips are that number apart, their shafts and the extension
    lines at the tips; and, with no number, an arrowhead of his CAM's style on a shaft of its own along which no cut of
    the program runs (`cuts`: the program's cuts as lines; None: not known). All their lines have the arrows' colour,
    and a shaft or an extension line meets no other line. They are never an outline, a cut-out or an open end."""
    lines = [s for s in lay.segs if s.kind == "line" and s.length > 1e-9]
    if not lines:
        return
    numbers = []
    for t in lay.texts:
        if t["layer"].upper().startswith("DIM") and t["x"] is not None and re.fullmatch(r"\d+(\.\d+)?|\.\d+", t["text"].strip()):
            numbers.append((float(t["text"]), t["text"].strip(), (t["x"], t["y"])))
    ends = _ends(lines)
    arrows = _arrows(lines, ends)
    lo, hi, r0, r1 = limits.ARROW_SHAPE
    shaped = [k for k, a in enumerate(arrows) if lo <= a["long"] <= hi and r0 <= a["wide"] / a["long"] <= r1]
    taken, used = set(), set()
    for value, text, at in numbers:
        best = None
        for x, i in enumerate(shaped):
            for j in shaped[x + 1:]:
                a, b = arrows[i], arrows[j]
                if i in used or j in used or a["segs"][0].color != b["segs"][0].color:
                    continue
                d = math.dist(a["tip"], b["tip"])
                if abs(d - value) > limits.DIM_TIPS or d < 1e-6:
                    continue
                u = ((b["tip"][0] - a["tip"][0]) / d, (b["tip"][1] - a["tip"][1]) / d)
                if abs(a["axis"][0] * u[0] + a["axis"][1] * u[1]) < 0.999 or abs(b["axis"][0] * u[0] + b["axis"][1] * u[1]) < 0.999:
                    continue                             # both arrows lie along the line between their tips
                far = LineString([a["tip"], b["tip"]]).distance(Point(at))
                if far <= limits.DIM_NUMBER_NEAR and (best is None or far < best[0]):
                    best = (far, i, j, u)
        if best is None:
            continue
        _, i, j, u = best
        used.update((i, j))
        a, b = arrows[i], arrows[j]
        color = a["segs"][0].color
        heads = list(a["segs"]) + list(b["segs"])
        own = {id(s) for s in heads}
        span = LineString([a["tip"], b["tip"]])
        cands = []
        for s in lines:
            if id(s) in own or id(s) in taken or s.color != color:
                continue
            on_axis = _along(s, u) and _on_line(s, a["tip"], u)
            shaft = on_axis and (any(min(math.dist(q, a["tip"]), math.dist(q, b["tip"])) <= limits.DIM_ON_LINE for q in (s.p0, s.p1))
                                 or LineString([s.p0, s.p1]).distance(span) <= limits.DIM_ON_LINE)
            ext = _along(s, u, across=True) and (_passes(s, a["tip"]) or _passes(s, b["tip"]))
            if shaft or ext:
                cands.append(s)
        cands += _leaders([s for s in cands if _along(s, u)], [a["tip"], b["tip"]], color, ends, own | {id(s) for s in cands} | taken)
        segs = heads + _loose(cands, heads, ends)
        lay.dimensions.append(dict(value=value, text=text, tips=[list(a["tip"]), list(b["tip"])], at=list(at), segs=segs))
        taken.update(id(s) for s in segs)
    L0, W0 = limits.ARROW_STYLE                          # an arrow of his CAM's style with no number: on a shaft of its own
    for k, a in enumerate(arrows):
        if k in used or any(id(s) in taken for s in a["segs"]):
            continue
        if abs(a["long"] - L0) > limits.ARROW_STYLE_TOL or abs(a["wide"] - W0) > limits.ARROW_STYLE_TOL:
            continue
        own = {id(s) for s in a["segs"]}
        cands = [s for s in lines if id(s) not in taken and id(s) not in own and s.color == a["segs"][0].color and _along(s, a["axis"])
                 and _on_line(s, a["tip"], a["axis"]) and min(math.dist(s.p0, a["tip"]), math.dist(s.p1, a["tip"])) <= limits.DIM_ON_LINE]
        cands += _leaders(cands, [a["tip"]], a["segs"][0].color, ends, own | {id(s) for s in cands} | taken)
        shafts = _loose(cands, a["segs"], ends)
        if not shafts or (cuts and any(_cut_along(s, cuts) for s in shafts)):
            continue                                     # no shaft, or a cut runs along it: an open line, for A7
        segs = list(a["segs"]) + shafts
        lay.dimensions.append(dict(value=None, text=None, tips=[list(a["tip"])], at=None, segs=segs))
        taken.update(id(s) for s in segs)
    if taken:
        lay.segs = [s for s in lay.segs if id(s) not in taken]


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


def _slab_marks(big, others, cuts) -> list:
    """Task 63: the boxes drawn on a remnant's edge with its outline (a job of the CNC programmer's of 2026-12-16: a 132" x
    38 1/2" remnant on the piece layer with five boxes on its edge, which the outline of the biggest face goes round): every
    other top outline that lies outside the biggest one, shares SLAB_MARK_SHARED of its outline with it, and along which
    the program cuts less than SLAB_MARK_CUT of its own. With the program's cuts not known (None): none."""
    if cuts is None:
        return []
    cands = []
    for o in others:
        if o.poly.intersection(big.poly).area >= 0.5 * o.poly.area:
            continue                                 # inside it: a piece on the remnant
        zone = o.ring.buffer(limits.DIM_CUT_NEAR)
        along = sum(c.intersection(zone).length for c in cuts if c.intersects(zone))
        if along >= limits.SLAB_MARK_CUT * o.ring.length:
            continue                                 # the program cuts it: a piece
        cands.append(o)
    out, edges = [], [big.poly.exterior.buffer(limits.SAME_END * 2)]
    while True:                                      # on the remnant's outline, or on a box already found (boxes side by side)
        more = [o for o in cands if o not in out and any(o.ring.intersection(e).length >= limits.SLAB_MARK_SHARED for e in edges)]
        if not more:
            return out
        out += more
        edges += [o.ring.buffer(limits.SAME_END * 2) for o in more]


def _shapes(lay, cuts=None):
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
        lay.loose_ends.append(dict(at=p, gap=(math.dist(p, to) if to else None), to=to, on_line=on, n=segs[i].n, seg=i, corner=k,
                                   line=(segs[i].p0, segs[i].p1)))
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
        marks = _slab_marks(big, [o for o in top if o is not big], cuts)        # Task 63: boxes on a remnant's edge
        rest = [o for o in outs if o is not big and o not in marks]
        mostly_in = all(o.poly.intersection(big.poly).area >= 0.5 * o.poly.area for o in rest)
        at_origin = abs(big.poly.bounds[0]) <= 0.05 and abs(big.poly.bounds[1]) <= 0.05
        deep = max(depth(o) for o in outs) >= 2 and len(top) - len(marks) == 1
        # its slab ID written inside it, and in none of the outlines it holds (Task 49: a slab drawn 0.17" left of 0,0,
        # with pieces that have no cut-outs, was known only by the CNC programmer's dimension marks inside its pieces)
        named = (len(top) == 1 and lay.slab_id_at is not None and big.poly.contains(Point(lay.slab_id_at))
                 and not any(o.poly.contains(Point(lay.slab_id_at)) for o in rest))
        if mostly_in and (at_origin or deep or named):
            lay.slab, lay.slab_source = big.poly, "drawn"
            if marks:                                # the stone is the remnant's outline without the boxes on its edge
                lay.slab_marks = [m.poly for m in sorted(marks, key=lambda m: (round(m.poly.bounds[0], 3), round(m.poly.bounds[1], 3)))]
                # an open line of the remnant's own drawing (an end on its outline or on a box marked on it) is no open piece
                drawing = unary_union([lay.slab.exterior] + [m.exterior for m in lay.slab_marks]).buffer(2 * tol)
                lay.slab_loose = [e for e in lay.loose_ends if any(drawing.contains(Point(q)) for q in e["line"])]
                lay.loose_ends = [e for e in lay.loose_ends if e not in lay.slab_loose]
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
