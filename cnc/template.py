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

from shapely.geometry import Polygon

from cnc import limits
from cnc.words import clean, size

FACTS_VERSIONS = (1,)       # the versions of the facts this reader knows
ARC_TOL = 0.0005            # in: an arc of a template is drawn with chords no further than this from it
MAX_TEMPLATES = 5000        # more than this is not a store of templates (untrusted input)
MAX_BYTES = 8_000_000       # a facts file bigger than this is not read
LEFT_OUT = "left out of the drawing"     # the templater's note about a box he did not draw: the whole email's (Task 50)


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
    def name(self) -> str:
        """'top 110 5/8" × 65 5/8"', 'black outline 65 3/8" × 6" (knee wall)'."""
        what = self.fact.get("what")
        return f"{self.kind} {size(*self.long_short)}" + (f" ({clean(what, 40)})" if what and (self.black or self.kind == "fireplace piece") else "")

    @property
    def key(self) -> str:
        """What a piece is in the history of what has been cut: its kind and its shape, not its number in one file, so
        that a corrected template keeps the pieces that did not change."""
        a, b = self.long_short
        return f"{self.kind}|{self.area:.1f}|{a:.2f}|{b:.2f}"

    @property
    def never_asked(self) -> str | None:
        """Why no corner of this piece is asked for a radius, or None: a top's corners are judged one by one."""
        return {"splash strip": "a splash strip is drawn as a plain rectangle",
                "full-height splash": "a full-height splash needs no radius",
                "fireplace piece": "a fireplace piece has no radius checks"}.get(self.kind)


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
    pieces: list = field(default_factory=list)
    blacks: list = field(default_factory=list)

    def __post_init__(self):
        self.pieces = [Piece(p, self) for p in self.facts.get("pieces") or []]
        self.blacks = [Piece(b, self, black=True) for b in self.facts.get("black_outlines") or []]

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
            rows = [(p.area, k, p) for k, p in enumerate(q for t in self.templates for q in (t.blacks if black else t.pieces)) if p.area > 0]
            self._index[black] = sorted(rows, key=lambda r: (r[0], r[1]))
        return self._index[black]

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
    return Template(facts=facts, source=source, received=received, site=site, cutout_notes=notes, crm_wall=crm_wall)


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
