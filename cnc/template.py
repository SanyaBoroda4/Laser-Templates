"""The templater's drawings as the CNC check knows them: the facts the template checker writes for every template.

The template checker (checker/template_check.py) reads the templater's DXF and writes its facts: every piece with the
colour of each edge, every corner and whether a radius is needed there, the cut-outs, the sink cabinets, the black
outlines. This module reads those facts and nothing else. It never opens a template's DXF, and no rule of the template
checker is written here a second time: which corners need a radius is the template checker's own answer.

A template is given to the check as JSON, in one of three forms:
    the facts themselves                       {"facts_version": 1, "job": ..., "pieces": ...}
    the template checker's whole result        {"version": ..., "facts": {...}, ...}        (its --json output)
    a record of a job's store                  {"facts": {...}, "received": "2026-01-05 09:30", "source": "..."}
`received` is when the template came in: of two templates that fit a piece, the newer one is taken.
"""
from __future__ import annotations

import bisect
import json
import math
import os
from dataclasses import dataclass, field
from functools import cached_property

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points, polygonize, unary_union
from shapely.ops import split as shapely_split

from cnc import limits
from cnc.words import SAID, clean, size

FACTS_VERSIONS = (1,)       # the versions of the facts this reader knows
HANGING = ("apron", "waterfall")         # the kinds of what hangs from a top at a mitered edge (the template check's R10)
ARC_TOL = 0.0005            # in: an arc of a template is drawn with chords no further than this from it
MAX_TEMPLATES = 5000        # more than this is not a store of templates (untrusted input)
MAX_BYTES = 8_000_000       # a facts file bigger than this is not read
LEFT_OUT = "left out of the drawing"     # the templater's note about a box he did not draw: the whole email's (Task 50)
SEAM_ON = 0.01              # in: a point of the whole piece lies on a part's outline this near it (Task 58)
SEAM_PART_MIN = 4.0         # sq in: a sliver smaller than this, left by a seam drawn off the piece's corner, is no part
SEAM_PAST = 1 / 8           # in: a seam ends on an edge, or on a cut-out, this near it (the template checker's figure, Task 71)
SEAM_SHORT = 3.0            # in: an end that stops short is carried on at most this far


def seg_points(s: dict, tol: float = ARC_TOL) -> list:
    """The points of one line or arc of the facts, in its direction of travel."""
    if s["kind"] == "line":
        return [tuple(s["p0"]), tuple(s["p1"])]
    c, r = s["centre"], float(s["radius"])
    if s["kind"] == "circle":
        a0, sweep = 0.0, 2 * math.pi
    else:
        a0 = math.atan2(s["p0"][1] - c[1], s["p0"][0] - c[0])
        a1 = math.atan2(s["p1"][1] - c[1], s["p1"][0] - c[0])
        sweep = (a1 - a0) % (2 * math.pi) if s.get("ccw", True) else -((a0 - a1) % (2 * math.pi))
    step = 2 * math.acos(max(-1.0, min(1.0, 1 - tol / r))) if r > tol else abs(sweep)
    n = max(4, int(math.ceil(abs(sweep) / max(step, 1e-4))))
    pts = [(c[0] + r * math.cos(a0 + sweep * i / n), c[1] + r * math.sin(a0 + sweep * i / n)) for i in range(n + 1)]
    if s["kind"] == "arc":
        pts[0], pts[-1] = tuple(s["p0"]), tuple(s["p1"])
    return pts


def chain_points(segs: list) -> list:
    """The points round a closed outline of the facts (its first point is not repeated at the end)."""
    pts = []
    for s in segs:
        pts += seg_points(s)[:-1]
    return pts


def seam_chord(poly: Polygon, p0, p1):
    """A seam the templater drew, carried on across the piece to its edges (Task 58: a seam may stop short of an edge,
    as one of 11/16" did): the stretch of the line through it, inside the piece, that holds its middle; a little longer
    than the piece at both ends, so that the piece splits cleanly. None when the seam does not lie in the piece."""
    d = (p1[0] - p0[0], p1[1] - p0[1])
    length = math.hypot(*d)
    if length < 1e-6 or poly.is_empty:
        return None
    u = (d[0] / length, d[1] / length)
    mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
    b = poly.bounds
    far = (b[2] - b[0]) + (b[3] - b[1]) + 10.0
    inside = poly.intersection(LineString([(mid[0] - u[0] * far, mid[1] - u[1] * far), (mid[0] + u[0] * far, mid[1] + u[1] * far)]))
    lines = [g for g in getattr(inside, "geoms", [inside]) if g.geom_type == "LineString" and not g.is_empty]
    best = min(lines, key=lambda g: g.distance(Point(mid)), default=None)
    if best is None or best.distance(Point(mid)) > SEAM_ON:
        return None
    a, z = best.coords[0], best.coords[-1]
    if (z[0] - a[0]) * u[0] + (z[1] - a[1]) * u[1] < 0:
        a, z = z, a
    return LineString([(a[0] - u[0] * 0.05, a[1] - u[1] * 0.05), (z[0] + u[0] * 0.05, z[1] + u[1] * 0.05)])


def _ends_on(p, holes) -> bool:
    """One end of a seam lies on a cut-out or a window of the piece."""
    return any(h.exterior.distance(Point(p)) <= SEAM_PAST for h in holes if h.geom_type == "Polygon" and not h.is_empty)


def _ring_parts(poly: Polygon, seams: list, holes) -> list:
    """Task 71: the parts of a piece some of whose seams end on a cut-out or a window (a splash cut round its windows, a
    top cut in front of and behind its cooktop): each seam cuts only where it was drawn, from edge to edge of the stone,
    a cut-out's edge too. (The template checker cuts the same way: checker/template_check.py, pieces_at_seams.)"""
    met = [h for h in holes if not h.is_empty and any(h.distance(LineString([sm["p0"], sm["p1"]])) <= SEAM_PAST for sm in seams)]
    stone = poly.difference(unary_union(met)) if met else poly
    edge, cuts = stone.boundary, []
    for sm in seams:
        ends = []
        for p, q in ((sm["p0"], sm["p1"]), (sm["p1"], sm["p0"])):
            d = math.dist(p, q)
            if d < 1e-6:
                break
            u = ((p[0] - q[0]) / d, (p[1] - q[1]) / d)
            if edge.distance(Point(p)) > SEAM_PAST and stone.contains(Point(p)):       # it stops short: carried on to the edge
                way = LineString([p, (p[0] + u[0] * SEAM_SHORT, p[1] + u[1] * SEAM_SHORT)]).intersection(edge)
                hits = [g for g in getattr(way, "geoms", [way]) if not g.is_empty]
                ends.append(min((h.coords[0] for h in hits), key=lambda h: math.dist(h, p), default=tuple(p)))
            else:
                g = nearest_points(edge, Point(p))[0]
                ends.append((g.x, g.y))
        if len(ends) == 2 and math.dist(*ends) > 1e-6:
            a, b = ends
            d = math.dist(a, b)
            u = ((b[0] - a[0]) / d * 1e-4, (b[1] - a[1]) / d * 1e-4)
            cuts.append(LineString([(a[0] - u[0], a[1] - u[1]), a, b, (b[0] + u[0], b[1] + u[1])]))
    rings = [LineString(r.coords) for g in getattr(stone, "geoms", [stone]) for r in [g.exterior, *g.interiors]]
    return [g for g in polygonize(unary_union(rings + cuts)) if g.area >= SEAM_PART_MIN and stone.contains(g.representative_point())]


def seam_parts(poly: Polygon, seams: list, holes=()) -> list:
    """The parts the seams cut a piece into, largest first (ties by place), each a polygon; [] when they cut it into
    fewer than two. holes: the cut-outs of the piece. One a seam runs through is a notch in the parts on both sides of
    the seam (half the cooktop opening on each, as the CNC programmer cuts them), so it is taken out of the stone first;
    the seams are carried across the whole outline. When a seam ends on a cut-out or a window, each cuts only where it
    was drawn (Task 71, _ring_parts)."""
    if any(_ends_on(sm["p0"], holes) or _ends_on(sm["p1"], holes) for sm in seams):
        parts = _ring_parts(poly, seams, holes)
        if len(parts) >= 2:
            return sorted(parts, key=lambda g: (-round(g.area, 1), round(g.bounds[0], 2), round(g.bounds[1], 2)))
    chords = [c for c in (seam_chord(poly, sm["p0"], sm["p1"]) for sm in seams) if c is not None]
    crossed = [h for h in holes if not h.is_empty and any(c.intersects(h) for c in chords)]
    stone = poly
    for h in crossed:
        stone = stone.difference(h)
    if stone.geom_type != "Polygon":
        return []
    parts = [stone]
    for chord in chords:
        nxt = []
        for g in parts:
            if not g.intersects(chord):
                nxt.append(g)
                continue
            got = [q for q in shapely_split(g, chord).geoms if q.geom_type == "Polygon" and q.area >= SEAM_PART_MIN]
            nxt += got if len(got) > 1 else [g]
        parts = nxt
    if len(parts) < 2:
        return []
    return sorted(parts, key=lambda g: (-round(g.area, 1), round(g.bounds[0], 2), round(g.bounds[1], 2)))


def rect_size(poly: Polygon) -> list:
    """The two sides of the smallest rectangle round a shape, the longer first (as the facts give a piece's size)."""
    mrr = poly.minimum_rotated_rectangle
    if mrr.geom_type != "Polygon":
        b = poly.bounds
        return sorted([b[2] - b[0], b[3] - b[1]], reverse=True)
    q = list(mrr.exterior.coords)
    return sorted([math.dist(q[0], q[1]), math.dist(q[1], q[2])], reverse=True)


def is_strip(poly) -> bool:
    """A plain rectangle no wider than a splash strip."""
    mrr = poly.minimum_rotated_rectangle
    if mrr.geom_type != "Polygon" or poly.area < 0.995 * mrr.area:
        return False
    q = list(mrr.exterior.coords)
    return min(math.dist(q[0], q[1]), math.dist(q[1], q[2])) <= limits.STRIP_WIDE


class Shape:
    """A closed outline of a template, in the drawing's own coordinates: a piece, a cut-out or a black outline."""

    def __init__(self, fact: dict):
        self.fact = fact
        self.id = str(fact.get("id", ""))
        self.segs = list(fact.get("outline") or [])

    @cached_property
    def poly(self) -> Polygon:
        pts = chain_points(self.segs)
        if len(pts) < 3:
            return Polygon()
        g = Polygon(pts)
        if not g.is_valid:
            g = g.buffer(0)
            if g.geom_type == "MultiPolygon":
                g = max(g.geoms, key=lambda q: q.area)
        return Polygon(g.exterior) if not g.is_empty else Polygon()

    @property
    def area(self) -> float:
        return float(self.fact.get("area") or self.poly.area)

    @property
    def long_short(self) -> tuple:
        s = self.fact.get("size") or (0.0, 0.0)
        return float(s[0]), float(s[1])

    @cached_property
    def strip(self) -> bool:
        return not self.poly.is_empty and is_strip(self.poly)

    @property
    def corners(self) -> list:
        return list(self.fact.get("corners") or [])


class Piece(Shape):
    """A piece of a template, or one of its black outlines (`black`): not stone, a tall splash to come or a knee wall."""

    def __init__(self, fact: dict, template: "Template", black: bool = False):
        super().__init__(fact)
        self.template = template
        self.black = black
        self.kind = "black outline" if black else str(fact.get("kind") or "top")
        self.cutouts = [Shape(c) for c in fact.get("cutouts") or []]
        self.boxes = list(fact.get("sink_boxes") or [])

    @property
    def shown(self) -> str:
        """Its kind as people read it: 'miter' where the facts say "apron" (Task 81)."""
        return SAID.get(self.kind, self.kind)

    @property
    def name(self) -> str:
        """'top 110 5/8" × 65 5/8"', 'miter 40 9/16" × 2 7/8"', 'black outline 65 3/8" × 6" (knee wall)'."""
        what = self.fact.get("what")
        return f"{self.shown} {size(*self.long_short)}" + (f" ({clean(what, 40)})" if what and (self.black or self.kind == "fireplace piece") else "")

    @property
    def by_shape(self) -> str:
        """The kind a piece had in the facts before Task 80, by its shape alone: a plain strip with a purple edge was an "apron" (Task 53),
        anything else that hangs from a top at one a "top". The history of what has been cut goes on with those words."""
        return self.kind if self.kind not in HANGING else "apron" if self.fact.get("strip", True) else "top"

    @property
    def key(self) -> str:
        """What a piece is in the history of what has been cut: its kind and its shape, not its number in one file, so
        that a corrected template keeps the pieces that did not change."""
        a, b = self.long_short
        return f"{self.by_shape}|{self.area:.1f}|{a:.2f}|{b:.2f}"

    @cached_property
    def seams(self) -> list:
        """The seams the templater drew across this piece (Task 58): [{p0, p1, length, crosses}]."""
        return [sm for sm in self.fact.get("seams") or [] if isinstance(sm, dict) and sm.get("p0") and sm.get("p1")]

    @cached_property
    def parts(self) -> list:
        """The parts his seams cut this piece into (Task 58): the pieces the CNC programmer cuts it in. [] for a piece
        with no seam (or one whose seams cut nothing off)."""
        if self.black or not self.seams or self.poly.is_empty:
            return []
        holes = [c.poly for c in self.cutouts]
        polys = seam_parts(self.poly, self.seams, holes)
        chords = [c for c in (seam_chord(self.poly, sm["p0"], sm["p1"]) for sm in self.seams) if c is not None]
        open_boxes = []                  # sink cabinets a seam runs through with no cut-out drawn: the shop adds the sink
        for b in self.boxes:             # cut-out there, half in each part ("cut-out added by the shop")
            pts = [tuple(ln[0]) for ln in b.get("lines") or [] if ln]
            g = Polygon(pts).buffer(0) if len(pts) >= 3 else Polygon()
            if not g.is_empty and any(c.intersects(g) for c in chords) and not any(g.buffer(0.05).contains(h) for h in holes if not h.is_empty):
                open_boxes.append(g)
        return [Part(self, g, i, len(polys), open_boxes) for i, g in enumerate(polys, 1)]

    @property
    def never_asked(self) -> str | None:
        """Why no corner of this piece is asked for a radius, or None: a top's corners are judged one by one."""
        return {"splash strip": "a splash strip is drawn as a plain rectangle",
                "full-height splash": "a full-height splash needs no radius",
                "fireplace piece": "a fireplace piece has no radius checks"}.get(self.kind)


class Part(Piece):
    """A part of one of the templater's pieces, cut at his seams (Task 58; "Seam on sink and cooktop"): the CNC programmer
    cuts a seamed top in these pieces, so each of his outlines is found in the top through its part. A part keeps what
    of the whole lies on it: the edges of its outline, with their colours; the corners; the cut-outs and sink cabinets
    whole inside it (one a seam runs through belongs to neither part)."""

    def __init__(self, whole: Piece, poly: Polygon, i: int, n: int, open_boxes=()):
        ring = poly.exterior

        def on(q) -> bool:
            return q is not None and ring.distance(Point(q)) <= SEAM_ON

        def inside(g) -> bool:
            return not g.is_empty and g.area > 0 and poly.intersection(g).area >= 0.99 * g.area
        segs = [sg for sg in whole.segs if on(sg.get("p0")) and on(sg.get("p1"))]
        corners = [c for c in whole.corners if on(c.get("vertex"))]
        cuts = [c for c, shape in zip(whole.fact.get("cutouts") or [], whole.cutouts) if inside(shape.poly)]
        boxes = []
        for b in whole.boxes:
            pts = [tuple(ln[0]) for ln in b.get("lines") or [] if ln]
            if len(pts) >= 3 and inside(Polygon(pts).buffer(0)):
                boxes.append(b)
        fact = dict(id=f"{whole.id}-{i}", kind=whole.kind, area=round(poly.area, 3), size=[round(v, 4) for v in rect_size(poly)],
                    outline=segs, corners=corners, cutouts=cuts, sink_boxes=boxes, what=whole.fact.get("what"),
                    island=whole.fact.get("island"))
        super().__init__(fact, whole.template)
        self.whole, self.i, self.n = whole, i, n
        self._poly = poly
        # where the shop's own sink cut-out may take stone out of this part: the sink cabinets across its seam
        self.notch_boxes = [q for q in (poly.intersection(g) for g in open_boxes) if not q.is_empty and q.area > 1.0]
        self.notch_area = sum(q.area for q in self.notch_boxes)

    @property
    def poly(self) -> Polygon:
        return self._poly

    @property
    def name(self) -> str:
        """'top 119 7/16" × 110 3/4" (part 1 of 3, at the seams)'."""
        return f"{self.whole.name} (part {self.i} of {self.n}, at the seams)"

    @property
    def key(self) -> str:
        return f"{self.whole.key}|{self.i}/{self.n}"


@dataclass
class Template:
    facts: dict
    source: str = ""             # the file it was read from
    received: str | None = None  # when it came in, as text that sorts by time
    site: dict | None = None     # what the job reader saw of the site (the job record keeps it beside the facts): bare
                                 # studs behind a sink, whether the templater said he allowed for the sheetrock
    crm_wall: dict | None = None                         # what Moraware's Details form says goes on the wall, when the template
                                                         # itself says nothing: {behind, how} (Task 52; the CNC inbox asks)
    cutout_notes: list = field(default_factory=list)     # the templater's instructions about cut-outs (Task 46), as kept
                                                         # beside the facts: piece_id, cutout, name, action, where, quote, photo;
                                                         # scope "email" for a note of his whole email (Task 50)
    subject: str | None = None   # the subject of the templater's email it came in (Task 58: the job block names it)
    mail: str | None = None      # that email's id, which the templates of one email share (Task 58)
    crm: dict | None = None      # what Moraware said of the job when it was checked (Task 38), as kept beside the facts
    pieces: list = field(default_factory=list)
    blacks: list = field(default_factory=list)

    def __post_init__(self):
        self.pieces = [Piece(p, self) for p in self.facts.get("pieces") or []]
        self.blacks = [Piece(b, self, black=True) for b in self.facts.get("black_outlines") or []]

    @property
    def parts(self) -> list:
        """Every part of its pieces cut at the seams (Task 58)."""
        return [q for p in self.pieces for q in p.parts]

    @property
    def email_notes(self) -> list:
        """The templater's notes of the whole email this template came in (Task 50): a box he left out of the drawing on
        purpose is on no piece, so its note covers every piece of the template (`scope` "email"; a note of that kind
        kept before, with a piece, is read the same way)."""
        return [n for n in self.cutout_notes if n.get("scope") == "email" or n.get("action") == LEFT_OUT]

    def piece_notes(self, piece_id: str) -> list:
        """The templater's notes about the cut-outs of one piece (Task 46), without those of the whole email."""
        return [n for n in self.cutout_notes if n.get("piece_id") == piece_id and n not in self.email_notes]

    @property
    def job(self) -> dict:
        return self.facts.get("job") or {}

    @property
    def name(self) -> str:
        """'customer - area', as the templater named the drawing."""
        return clean(self.job.get("name") or os.path.splitext(os.path.basename(self.source))[0] or "a template", 80)

    @property
    def customer(self) -> str:
        return str(self.job.get("customer") or "")

    @property
    def area(self) -> str:
        return str(self.job.get("area") or "")

    @property
    def type(self) -> str | None:
        return self.job.get("type")

    @property
    def corner_rule(self) -> dict:
        return self.facts.get("corner_rule") or {}

    @property
    def min_radius(self) -> float:
        """R6's own figure: an arc smaller than this is a square corner."""
        return float(self.corner_rule.get("min_radius", 1 / 32))


class Store:
    """The stored templates, with their pieces in order of area so that the few a shape could be are found at once."""

    def __init__(self, templates=(), problems=()):
        self.templates = list(templates)
        self.problems = list(problems)           # templates that could not be read: (source, why)
        self.total = None                        # how many templates the whole store holds, when only the few that can
        self._index = {}                         # fit were given to the check (a store with an index: --stored)

    @property
    def stored(self) -> int:
        """How many templates are stored: what the report says. Never fewer than were given."""
        return max(int(self.total or 0), len(self.templates))

    def __len__(self):
        return len(self.templates)

    def shapes(self, black: bool) -> list:
        """(area, running number, piece) of every piece, or of every black outline, by area."""
        if black not in self._index:
            rows = [(p.area, k, p) for k, p in enumerate(q for t in self.templates for q in (t.blacks if black else t.pieces + t.parts)) if p.area > 0]
            self._index[black] = sorted(rows, key=lambda r: (r[0], r[1]))
        return self._index[black]

    def notched(self, area: float) -> list:
        """Task 58: the parts cut at a seam through a sink cabinet with no cut-out drawn, whose stone less the shop's sink
        cut-out could be `area`: the CNC programmer's piece is the part with half the sink opening taken out of it."""
        return [q for t in self.templates for q in t.parts
                if q.notch_area > 0 and q.area - q.notch_area - 1.0 <= area <= q.area * (1 + limits.FIT_AREA)]

    def near(self, area: float, black: bool = False) -> list:
        """The pieces whose area is within FIT_AREA of `area`."""
        rows = self.shapes(black)
        lo = bisect.bisect_left(rows, (area / (1 + limits.FIT_AREA),))
        out = []
        for a, _, p in rows[lo:]:
            if a > area * (1 + limits.FIT_AREA):
                break
            if abs(a - area) <= limits.FIT_AREA * area:
                out.append(p)
        return out


def from_data(data, source: str = "") -> Template:
    """A template from JSON data in any of the three forms. Raises ValueError when it is not a template's facts."""
    if not isinstance(data, dict):
        raise ValueError("not a template's facts")
    received = data.get("received") if isinstance(data.get("received"), str) else None
    source = str(data.get("source") or source)
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else data
    if facts.get("error"):
        raise ValueError(f"the template checker could not make its facts ({clean(facts['error'], 80)})")
    if facts.get("facts_version") not in FACTS_VERSIONS:
        raise ValueError(f"facts version {clean(facts.get('facts_version'), 12)}: this check reads {', '.join(str(v) for v in FACTS_VERSIONS)}")
    if not isinstance(facts.get("pieces"), list):
        raise ValueError("the facts have no pieces")
    site = data.get("site") if isinstance(data.get("site"), dict) and facts is not data else None
    notes = [n for n in data.get("cutout_notes") or [] if isinstance(n, dict)] if facts is not data and isinstance(data.get("cutout_notes"), list) else []
    crm_wall = data.get("crm_wall") if isinstance(data.get("crm_wall"), dict) and facts is not data else None
    subject = clean(data["subject"], 200) if isinstance(data.get("subject"), str) and facts is not data else None
    mail = clean(data["mail"], 200) if isinstance(data.get("mail"), str) and facts is not data else None
    crm = data.get("crm") if isinstance(data.get("crm"), dict) and facts is not data else None
    return Template(facts=facts, source=source, received=received, site=site, cutout_notes=notes, crm_wall=crm_wall,
                    subject=subject, mail=mail, crm=crm)


def store(items) -> Store:
    """A store from a list of JSON data (each in one of the three forms) or of templates already read."""
    good, bad = [], []
    for k, item in enumerate(items or []):
        if isinstance(item, Template):
            good.append(item)
            continue
        try:
            good.append(from_data(item, source=f"template {k + 1}"))
        except (ValueError, KeyError, TypeError) as exc:
            bad.append((f"template {k + 1}", str(exc)))
    return Store(good, bad)


def load(paths) -> Store:
    """The templates of the given files and folders (every .json in a folder), in the order of their names."""
    files = []
    for p in paths or []:
        if os.path.isdir(p):
            files += [os.path.join(p, n) for n in sorted(os.listdir(p), key=lambda n: (n.lower(), n)) if n.lower().endswith(".json")]
        else:
            files.append(p)
    good, bad = [], []
    for path in files[:MAX_TEMPLATES]:
        name = os.path.basename(path)
        try:
            if os.path.getsize(path) > MAX_BYTES:
                raise ValueError("the file is too big to be a template's facts")
            with open(path, encoding="utf-8") as fh:
                good.append(from_data(json.load(fh), source=name))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            bad.append((name, str(exc) or type(exc).__name__))
    if len(files) > MAX_TEMPLATES:
        bad.append((f"{len(files) - MAX_TEMPLATES} more files", "more templates than the check takes"))
    return Store(good, bad)
