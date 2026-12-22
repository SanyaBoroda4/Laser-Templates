"""The order of the cuts: every step the machine takes, what it works on, and the step at which each outline is cut free.

A step is one blade cut, one miter cut, one pierce or one waterjet run, numbered in machine order from 1.

How the stone is cut through:
  - a blade cut goes through the stone only along its bottom slot: the programmed line and 1.36" past each end (a
    round blade 1/8" below the slab). The slot on the top face is longer: 4.32" past each end at 1.25" thick
  - a miter cut leans: its slot is 1/cos wider, and the kept piece, on the left of travel, is cut free along its top edge
  - a waterjet run goes through along its whole path; a pierce is a hole

An outline is cut free at the step after which less than FREE_LEFT of it is still not cut through.

A pause (Task 73): the operator takes stone off the table and goes on. From the pause on, every part of the slab that is
cut loose by then and that no later step cuts is off the table.

Names: the pieces this program cuts are A, B, C ... by size, the largest first; pieces of the same size (areas within
SAME_SIZE) in the order of their lower left corners. Cut-outs are A1, A2 ... by their piece, left to right.
"""
from __future__ import annotations

import math
import string
from dataclasses import dataclass, field

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge, unary_union

from cnc import limits

SAME_SIZE = 0.5             # sq in: two pieces whose areas differ by less are the same size, and are named by where they lie


@dataclass
class Ring:
    """An outline the cuts are studied against: a piece, a cut-out of a piece, or a shape there for the layout only."""
    outline: object              # layout.Outline
    kind: str                    # "piece", "cut-out" or "layout only"
    parent: "Ring" = None        # a cut-out's piece
    worked: float = 0.0          # inches of cuts that run along it
    steps: list = field(default_factory=list)            # the steps that work on it
    freed_at: int | None = None
    left: float = 0.0            # inches of it not cut through when the program ends
    stretches: list = field(default_factory=list)        # those inches: [(middle point, length)], longest first
    uncut: list = field(default_factory=list)            # ... and as lines: [[(x, y), ...]]
    match: object = None         # link.Match: the piece of the templater's drawing it is, when one fits
    tall: str | None = None      # a tall splash, and how it is known: "label" or "black outline" (link.mark_tall)
    tall_cut: bool = False       # ... and this program cuts it
    own_steps: list = field(default_factory=list)        # ... with these steps of its own
    _reach: dict = field(default_factory=dict)

    @property
    def ring(self):
        return self.outline.ring

    @property
    def poly(self):
        return self.outline.poly

    @property
    def label(self):
        return self.outline.label

    @property
    def touched(self) -> bool:
        return self.worked >= limits.WORKS_ON

    def near(self, reach):
        if reach not in self._reach:
            self._reach[reach] = self.ring.buffer(reach)
        return self._reach[reach]


@dataclass
class Step:
    n: int
    kind: str                    # "blade", "miter", "pierce" or "jet"
    op: object                   # mpf.Op
    start: tuple
    end: tuple
    pts: list
    length: float
    on: list = field(default_factory=list)               # [(Ring, inches along it)]
    frees: list = field(default_factory=list)            # the rings this step cuts free
    starts_in: str | None = None                         # a waterjet run: "slot", "pierce" or "stone"
    start_through: bool = False                          # a waterjet run: the stone is already cut through where it starts
    pierce: int | None = None                            # a run: the step of its pierce; a pierce: the step of its run
    where: str = ""                                      # a blade cut and the slab's edge: "from the slab edge", ...
    travel: float = 0.0                                  # the rapid move to its start
    angle: float = 0.0
    depth: float | None = None
    reach_top: float = 0.0                               # a blade cut: how far its slot on the top face runs past each end
    reach_through: float = 0.0                           # ... and the part of it that is through the stone
    half: float = 0.0                                    # ... and half the slot's width on the top face

    @property
    def is_blade(self) -> bool:
        return self.kind in ("blade", "miter")

    @property
    def labels(self) -> list:
        return [r.label for r, _ in self.on if r.label]

    @property
    def dir(self) -> tuple | None:
        if len(self.pts) < 2 or math.dist(self.start, self.end) < 1e-9:
            return None
        d = math.dist(self.start, self.end)
        return ((self.end[0] - self.start[0]) / d, (self.end[1] - self.start[1]) / d)

    def slot(self):
        """A blade cut's slot on the top face, exactly: (the programmed part, [the part past the start, the part past
        the end]) as polygons; (None, []) for anything else."""
        if not self.is_blade or not self.op.moves:
            return None, []
        bodies = [rect(m.a, m.b, self.half) for m in self.op.moves if math.dist(m.a, m.b) > 0.01]
        if not bodies:
            return None, []
        first, last = self.op.moves[0], self.op.moves[-1]
        u0, u1 = unit(first.a, first.b), unit(last.a, last.b)
        e = self.reach_top
        runs = [rect((first.a[0] - u0[0] * e, first.a[1] - u0[1] * e), first.a, self.half),
                rect(last.b, (last.b[0] + u1[0] * e, last.b[1] + u1[1] * e), self.half)]
        return (bodies[0] if len(bodies) == 1 else unary_union(bodies)), runs

    def tips(self):
        """The two ends of the slot on the top face: [(point, direction it runs out in)]."""
        if not self.is_blade or not self.op.moves:
            return []
        first, last = self.op.moves[0], self.op.moves[-1]
        u0, u1 = unit(first.a, first.b), unit(last.a, last.b)
        e = self.reach_top
        return [((first.a[0] - u0[0] * e, first.a[1] - u0[1] * e), (-u0[0], -u0[1])),
                ((last.b[0] + u1[0] * e, last.b[1] + u1[1] * e), u1)]


@dataclass
class Stop:
    """A pause of the program, and the parts of the slab that are off the table from then on (Task 73)."""
    pause: object                # mpf.Pause
    parts: list = field(default_factory=list)            # [Polygon], the largest first

    @property
    def after(self) -> int:
        return self.pause.after


@dataclass
class Study:
    steps: list
    rings: list
    thickness: float
    through: object = None       # everywhere the stone is cut through when the program ends
    top: object = None           # everywhere the top face is cut
    first_jet: int | None = None # the first pierce or waterjet run
    stops: list = field(default_factory=list)            # [Stop]: the program's pauses, in order
    _gone: dict = field(default_factory=dict)

    def gone_by(self, n: int):
        """The stone that is off the table when step n runs: what the pauses before it took away, as one shape; None when
        nothing is."""
        parts = [g for s in self.stops if s.after < n for g in s.parts]
        key = len(parts)
        if key not in self._gone:
            self._gone[key] = unary_union(parts) if parts else None
        return self._gone[key]

    def place_by(self, n: int):
        """The same, with its rim: PAUSE_RIM wider, so that nothing of a slot along its edge is left standing in it."""
        key = ("place", sum(len(s.parts) for s in self.stops if s.after < n))
        if key not in self._gone:
            g = self.gone_by(n)
            self._gone[key] = None if g is None else g.buffer(limits.PAUSE_RIM)
        return self._gone[key]

    def is_gone(self, r, n: int) -> bool:
        """Whether an outline is off the table when step n runs: more than half of its stone is."""
        g = self.gone_by(n)
        return g is not None and r.poly.intersection(g).area > 0.5 * r.poly.area

    @property
    def pieces(self) -> list:
        """The pieces this program cuts, A first."""
        return sorted((r for r in self.rings if r.kind == "piece" and r.label), key=lambda r: (len(r.label), r.label))

    @property
    def cutouts(self) -> list:
        """Their cut-outs, A1 first."""
        return sorted((r for r in self.rings if r.kind == "cut-out" and r.label),
                      key=lambda r: (r.parent is None, len(r.parent.label) if r.parent else 0, r.parent.label if r.parent else "",
                                     len(r.label), r.label))

    @property
    def no_cuts(self) -> list:
        """Outlines drawn as pieces that no cut touches."""
        return [r for r in self.rings if r.kind == "piece" and not r.label]

    @property
    def layout_only(self) -> list:
        return [r for r in self.rings if r.kind == "layout only"]

    def by_label(self, label):
        return next((r for r in self.rings if r.label == label), None)


def unit(a, b):
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d > 1e-12 else (1.0, 0.0)


def band(a, b, e0, e1, left, right):
    """A straight cut from a to b as a polygon: e0 past the start, e1 past the end, `left` and `right` of its line."""
    u = unit(a, b)
    n = (-u[1], u[0])
    p0, p1 = (a[0] - u[0] * e0, a[1] - u[1] * e0), (b[0] + u[0] * e1, b[1] + u[1] * e1)
    return Polygon([(p0[0] + n[0] * left, p0[1] + n[1] * left), (p1[0] + n[0] * left, p1[1] + n[1] * left),
                    (p1[0] - n[0] * right, p1[1] - n[1] * right), (p0[0] - n[0] * right, p0[1] - n[1] * right)])


def rect(p, q, half):
    return band(p, q, 0.0, 0.0, half, half)


def zones(op, machine, thickness, tol=None):
    """Where one step removes stone: (cut all the way through, the mark on the top face), each a little wider than
    the tool (CUT_TOL, or `tol`) so that the marks of neighbouring cuts join up."""
    tol = limits.CUT_TOL if tol is None else tol
    if op.kind == "pierce":
        g = Point(op.start).buffer(machine.jet_line + tol)
        return g, g
    if op.kind == "jet":
        pts = op.points()
        g = LineString(pts).buffer(machine.jet_line + tol) if len(pts) > 1 else None
        return g, g
    depth = machine.blade_depth if op.depth is None else op.depth
    lean = machine.lean(op.angle)
    half = machine.blade_kerf / lean / 2
    e_through, e_top = machine.reach(max(0.0, -depth) / lean), machine.reach((thickness - depth) / lean)
    through, top = [], []
    for m in op.moves:
        if math.dist(m.a, m.b) < 0.01:
            continue
        # a leaning blade cuts under the kept piece, on its left: the piece's top edge is free only on that side of the line
        through.append(band(m.a, m.b, e_through, e_through, half + tol, (0.0 if op.kind == "miter" else half + tol)))
        top.append(band(m.a, m.b, e_top, e_top, half + tol, half + tol))
    return (unary_union(through) if through else None), (unary_union(top) if top else None)


def kerf(op, machine, thickness):
    """Where one step really cuts through the stone (Task 64), to measure what it leaves: as `zones` without CUT_TOL, and
    a waterjet run on the side its compensation puts it, as wide as the jet (G41: left of its path, G42: right of it;
    G40: on it). None when it cuts nothing."""
    if op.kind == "jet":
        parts = []
        for mv in op.moves:
            pts = mv.points()
            g = LineString(pts) if len(pts) > 1 else None
            if g is None or g.length < 1e-9:
                continue
            if mv.comp in ("G41", "G42"):
                parts.append(g.buffer(machine.jet_kerf if mv.comp == "G41" else -machine.jet_kerf, single_sided=True))
            else:
                parts.append(g.buffer(machine.jet_line))
        return unary_union(parts) if parts else None
    if op.kind == "pierce":
        return Point(op.start).buffer(machine.jet_line)
    return zones(op, machine, thickness, tol=0.0)[0]


def off_table(slab, steps, after, through) -> list:
    """The parts of the slab that are off the table after a pause (Task 73): cut loose by the steps up to `after`
    (`through`: everywhere they cut through the stone), and cut by no later step: none of its lines runs more than
    PAUSE_CUT in the part. The largest first."""
    if slab is None or through is None:
        return []
    later = [LineString(s.pts) for s in steps if s.n > after and s.kind != "pierce" and len(s.pts) > 1]
    rest = slab.difference(through)
    out = []
    for g in getattr(rest, "geoms", [rest]):
        if g.geom_type != "Polygon" or g.area < limits.PAUSE_PART:
            continue
        core = g.buffer(-limits.CUT_TOL)
        if not any(line.intersection(core).length > limits.PAUSE_CUT for line in later):
            out.append(g)
    return sorted(out, key=lambda g: (-round(g.area, 2), g.bounds))


def _stretches(ring, zone):
    """The parts of an outline that are not cut through: [(middle point, length)], longest first, and their total."""
    rest = ring if zone is None else ring.difference(zone)
    if rest.is_empty:
        return [], 0.0, []
    parts = [g for g in getattr(rest, "geoms", [rest]) if g.length > 0]
    merged = linemerge(parts) if len(parts) > 1 else parts[0]
    parts = [g for g in getattr(merged, "geoms", [merged]) if g.length > 1e-6]
    out = []
    for g in parts:
        mid = g.interpolate(0.5, normalized=True)
        out.append(((mid.x, mid.y), g.length, list(g.coords)))
    out.sort(key=lambda t: (-round(t[1], 4), round(t[0][0], 3), round(t[0][1], 3)))
    return [(p, L) for p, L, _ in out], sum(L for _, L, _ in out), [c for _, _, c in out]


def study(prog, lay, machine, thickness, names: bool = True) -> Study:
    """Walks through the program's steps in machine order. `lay` is the layout, or None when there is none.
    names=False: the letters are given later, by name(), once the tall splashes are known."""
    rings = []
    if lay is not None:
        for o in lay.outlines:
            r = Ring(o, o.kind)
            rings.append(r)
            if o.kind == "piece":
                rings.extend(Ring(c, "cut-out", parent=r) for c in o.cutouts)
    slab = lay.slab if lay is not None else None
    steps, through, top, cut_top, cut_through, prev_end = [], None, None, None, None, None
    pauses, cut_by = list(getattr(prog, "pauses", None) or []), {}
    for n, op in enumerate(prog.ops, 1):
        pts = op.points()
        s = Step(n=n, kind=op.kind, op=op, start=op.start, end=op.end if op.end is not None else op.start, pts=pts,
                 length=op.length, angle=op.angle, depth=op.depth, travel=(math.dist(prev_end, op.start) if prev_end else 0.0))
        line = LineString(pts) if len(pts) > 1 else None
        if s.is_blade:
            depth = machine.blade_depth if op.depth is None else op.depth
            s.half = machine.half_slot(op.angle)
            s.reach_top = machine.reach_top(thickness, depth, op.angle)
            s.reach_through = machine.reach_through(depth, op.angle)
            if slab is not None:
                at_s = slab.exterior.distance(Point(s.start)) < limits.ON_SLAB_EDGE
                at_e = slab.exterior.distance(Point(s.end)) < limits.ON_SLAB_EDGE
                s.where = ("edge to edge" if at_s and at_e else "from the slab edge" if at_s else
                           "out to the slab edge" if at_e else "inside the slab")
        if line is not None:
            reach = (s.half if s.is_blade else machine.jet_line) + limits.WORKS_REACH
            for r in rings:
                on = line.intersection(r.near(reach)).length
                if on > limits.WORKS_ON:
                    s.on.append((r, on))
                    r.worked += on
                    r.steps.append(n)
        if s.kind == "jet":
            p = Point(s.start)
            hole = next((q for q in steps if q.kind == "pierce" and math.dist(q.start, s.start) <= limits.AT_PIERCE), None)
            in_slot = cut_top is not None and cut_top.buffer(limits.IN_SLOT).contains(p)
            s.start_through = cut_through is not None and cut_through.buffer(limits.IN_SLOT).contains(p)
            if hole is not None:
                s.starts_in, s.pierce = "pierce", hole.n
                if hole.pierce is None:
                    hole.pierce = n
            else:
                s.starts_in = "slot" if in_slot else "stone"
        z_through, z_top = zones(op, machine, thickness)
        if z_through is not None:
            through = z_through if through is None else through.union(z_through)
            if s.kind != "pierce":
                cut_through = z_through if cut_through is None else cut_through.union(z_through)
        if z_top is not None:
            top = z_top if top is None else top.union(z_top)
            if s.kind != "pierce":
                cut_top = z_top if cut_top is None else cut_top.union(z_top)
        if through is not None:
            for r in rings:
                if r.freed_at is None and r.kind != "layout only" and r.ring.difference(through).length < limits.FREE_LEFT:
                    r.freed_at = n
                    s.frees.append(r)
        if any(p.after == n for p in pauses):
            cut_by[n] = through          # what is cut through when the machine stops there
        steps.append(s)
        prev_end = s.end
    for r in rings:                      # a hole cut on its own: the drop, not a piece (Task 51)
        if r.kind == "piece" and _lone_hole(r, steps):
            r.kind = r.outline.kind = "cut-out"
    for r in rings:
        if r.freed_at is None:
            r.stretches, r.left, r.uncut = _stretches(r.ring, through)
    st = Study(steps=steps, rings=rings, thickness=thickness, through=through, top=top,
               first_jet=next((s.n for s in steps if s.kind in ("pierce", "jet")), None),
               stops=[Stop(p, off_table(slab, steps, p.after, cut_by.get(p.after))) for p in pauses])
    if names:
        name(st)
    return st


def _lone_hole(r, steps) -> bool:
    """Task 51 (the shop, 2026-12-16, on a program that cuts only a sink hole: "Pierce is inside as basically the cut out
    is the garbage"): an outline that lies in no piece, has no cut-outs, is cut by the waterjet alone, whose first run
    starts at a pierce inside it, and whose runs are offset into it, is a hole cut on its own."""
    if r.parent is not None or r.outline.cutouts or not r.steps:
        return False
    mine = [steps[n - 1] for n in r.steps]
    if any(s.kind not in ("jet", "pierce") for s in mine):
        return False
    first = next((s for s in mine if s.kind == "jet"), None)
    if first is None or first.starts_in != "pierce" or not r.poly.contains(Point(first.start)):
        return False
    inside = total = 0
    for s in mine:
        for mv in s.op.moves:
            if mv.comp not in ("G41", "G42") or mv.length < limits.JET_SIDE_MIN:
                continue
            pts = mv.points() if mv.kind != "line" else [mv.a, mv.b]
            k = len(pts) // 2
            a, b = (pts[k - 1], pts[min(k + 1, len(pts) - 1)]) if len(pts) > 2 else (pts[0], pts[-1])
            u = unit(a, b)
            mid = pts[k] if len(pts) > 2 else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            nrm = (-u[1], u[0]) if mv.comp == "G41" else (u[1], -u[0])
            probe = (mid[0] + nrm[0] * limits.JET_SIDE_PROBE, mid[1] + nrm[1] * limits.JET_SIDE_PROBE)
            total += 1
            inside += r.poly.contains(Point(probe))
    return total > 0 and inside >= 0.8 * total


def letter(k: int) -> str:
    """0 -> A ... 25 -> Z, 26 -> AA ..."""
    s = ""
    k += 1
    while k:
        k, rem = divmod(k - 1, 26)
        s = string.ascii_uppercase[rem] + s
    return s


def name(st: Study):
    """Letters for the pieces this program cuts, and A1, A2 ... for their cut-outs. A tall splash that is in the layout
    and not cut gets none, though its neighbour's cut may run along it."""
    def cut(r):
        if r.tall and not r.tall_cut:
            return False
        return r.touched or any(c.touched for c in st.rings if c.parent is r)
    pieces = sorted((r for r in st.rings if r.kind == "piece" and cut(r)), key=lambda r: -r.poly.area)
    ordered, k = [], 0
    while k < len(pieces):
        tie = [pieces[k]]
        while k + len(tie) < len(pieces) and tie[0].poly.area - pieces[k + len(tie)].poly.area < SAME_SIZE:
            tie.append(pieces[k + len(tie)])
        tie.sort(key=lambda r: (round(r.poly.bounds[0] + r.poly.bounds[1], 2), round(r.poly.bounds[0], 2)))
        ordered += tie
        k += len(tie)
    for i, r in enumerate(ordered):
        r.outline.label = letter(i)
        mine = sorted((c for c in st.rings if c.parent is r), key=lambda c: (round(c.poly.bounds[0], 2), round(c.poly.bounds[1], 2)))
        for j, c in enumerate(mine, 1):
            c.outline.label = f"{r.outline.label}{j}"
    holes = sorted((r for r in st.rings if r.kind == "cut-out" and r.parent is None and r.touched),
                   key=lambda r: (round(r.poly.bounds[0], 2), round(r.poly.bounds[1], 2)))
    for j, r in enumerate(holes, 1):     # a hole cut on its own (Task 51): a number, no piece's letter
        r.outline.label = str(j)
