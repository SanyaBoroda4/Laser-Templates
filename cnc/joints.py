"""The joints: which edges are mitered, which meet another piece at a seam, who joins whom, and what the pieces are (Task 73).

The shop, 2026-12-22, on two programs of one island: "It is the cut under 45 degree. ... It is island with damn waterfall and
thickness of the stone is 1.25"", and "I want agent to reflect same text as in asd file - in particular where is the seam line and
where is the miter".

  a mitered edge   a tilted cut makes it (the blade, or the waterjet run at an angle), or the CAM drew its miter in the
                   layout (layers MITER and WATERJETMITERLAYER), or the CNC programmer wrote "Miter" or "XMiter" at it
  a seam           he wrote "Seam" at it
  who joins whom   two mitered edges of the same length, or two seam edges of the same length (JOINT_SAME): first in this
                   program (those that face each other across the slot before all others), then in the other programs of the
                   same job. Two possible partners: none is named
  what a piece is  A12's figures (template_checks.miter_for), and a leg: joined to a top by a miter, LEG_MIN to LEG_MAX across
                   the joint. A top with a leg and X (exposed) on both its long sides is an island with a waterfall

How the CAM draws a mitered edge on MITER: a line beside the edge where the blade comes out below (thickness x tan 45.5
degrees: 1.272" at 1 1/4"), then nine shorter lines of hatching between that line and the edge, evenly spaced. On
WATERJETMITERLAYER: three lines as short, across the edge, each with one end on it.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from shapely.geometry import LineString

from cnc import limits
from cnc.layout import edge_key, inward, side_of
from cnc.words import inch, listing, plural, size


@dataclass
class Edge:
    """One straight edge of an outline that is mitered, or a seam, or both."""
    r: object                    # sequence.Ring
    line: list                   # its two ends
    side: str                    # "left", "top" ... as the sheet shows it
    miter: bool = False
    seam: bool = False
    angle: float | None = None   # degrees of the tilted cut that makes it; None: no cut there is tilted
    steps: list = field(default_factory=list)            # the tilted steps along it
    word: str | None = None      # "Miter" or "XMiter" as he wrote it
    drawn: bool = False          # the CAM drew its miter in the layout
    mate: object = None          # the Edge it joins, in this program
    faces: bool = False          # ... and the two lie across one slot from each other: no doubt about them
    other: dict | None = None    # ... or in another program of the job: its row (`rows`) with `program` and `short`

    @property
    def length(self) -> float:
        return math.dist(self.line[0], self.line[-1])

    @property
    def mid(self) -> tuple:
        a, b = self.line[0], self.line[-1]
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)

    @property
    def words(self) -> str:
        """What the sheet writes along it: 'Miter 45.5° · Seam'."""
        out = []
        if self.miter:
            out.append(f"Miter {self.angle:g}°" if self.angle else "Miter")
        if self.seam:
            out.append("Seam")
        return " · ".join(out)


# ---------------------------------------------------------------------------------------------------------------------
# the edges
# ---------------------------------------------------------------------------------------------------------------------
def straight_edges(o) -> list:
    """The straight edges of an outline, MARK_EDGE_MIN or longer, each whole: sides that carry on in one direction (within 1
    degree) are one, as a mark's edge is (layout._side)."""
    c = [tuple(p) for p in o.poly.exterior.coords][:-1]
    c = [p for i, p in enumerate(c) if math.dist(p, c[i - 1]) > 1e-9] if len(c) > 1 else c
    n = len(c)
    if n < 3:
        return []

    def way(i):
        a, b = c[i % n], c[(i + 1) % n]
        d = math.dist(a, b)
        return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
    turns = [i for i in range(n) if not (way(i - 1)[0] * way(i)[0] + way(i - 1)[1] * way(i)[1] > 0
                                         and abs(way(i - 1)[0] * way(i)[1] - way(i - 1)[1] * way(i)[0]) < 0.0175)]
    if len(turns) < 2:
        return []
    out = []
    for i, j in zip(turns, turns[1:] + [turns[0] + n]):
        a, b = c[i], c[j % n]
        if math.dist(a, b) >= limits.MARK_EDGE_MIN and (j - i == 1 or LineString([a, b]).hausdorff_distance(LineString([c[k % n] for k in range(i, j + 1)])) < 0.02):
            out.append([a, b])
    return out


def _parallel(s, t) -> bool:
    u, v = _dir(s), _dir(t)
    return u is not None and v is not None and abs(u[0] * v[1] - u[1] * v[0]) < 0.0175


def _dir(s):
    d = math.dist(s[0], s[1])
    return ((s[1][0] - s[0][0]) / d, (s[1][1] - s[0][1]) / d) if d > 1e-9 else None


def drawn_miters(lay) -> list:
    """Where the CAM's drawing says an edge is mitered: [(one end, the other end)] of the line the edge lies on. From MITER:
    a line and the hatching beside it say how far off the edge is, and on which side; from WATERJETMITERLAYER: the ends that
    three short lines have on one line."""
    out = []
    L = [(s.p0, s.p1) for s in lay.miter_lines if s.kind == "line"][:limits.MITER_LINES_MAX]
    i = 0
    while i < len(L):
        u, a = _dir(L[i]), L[i][0]
        n = (-u[1], u[0])
        group, last = [], math.dist(*L[i])
        for t in L[i + 1:i + 10]:                        # its hatching: beside it, each line shorter than the one before
            m = ((t[0][0] + t[1][0]) / 2, (t[0][1] + t[1][1]) / 2)
            off = (m[0] - a[0]) * n[0] + (m[1] - a[1]) * n[1]
            if not _parallel(L[i], t) or math.dist(*t) > last + 1e-6 or abs(off) > limits.MITER_DRAWN_MAX or (group and (abs(off) >= abs(group[-1]) or off * group[-1] <= 0)):
                break
            group.append(off)
            last = math.dist(*t)
        if len(group) >= 3:
            far = group[0] + (group[0] - group[1])       # one more step past the first line of the hatching: the edge
            out.append(tuple((p[0] + n[0] * far, p[1] + n[1] * far) for p in L[i]))
        i += 1 + len(group)
    W = [(s.p0, s.p1) for s in lay.jet_miter_lines if s.kind == "line"][:limits.MITER_LINES_MAX]
    for i in range(0, len(W) - 1):
        for j in range(i + 1, min(i + 3, len(W))):
            if not _parallel(W[i], W[j]):
                continue
            u = _dir(W[i])
            for p in W[i]:
                for q in W[j]:
                    d = math.dist(p, q)
                    if d >= limits.MARK_EDGE_MIN and abs((q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1]) < 0.0175 * d:
                        out.append((p, q))
    return out


def _on_line(line, ends, near=0.03) -> float:
    """How much of an edge lies on the line between two points: 0.0 when it lies beside it."""
    u = _dir(line)
    a = line[0]
    off = [abs((p[0] - a[0]) * -u[1] + (p[1] - a[1]) * u[0]) for p in ends]
    if max(off) > near:
        return 0.0
    at = sorted((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1] for p in ends)
    return max(0.0, min(at[1], math.dist(*line)) - max(at[0], 0.0))


def edges(job) -> list:
    """Every mitered edge and every seam of the layout's outlines: [Edge], the pieces cut here first, A before B, then by
    where they lie. Worked out once per check."""
    if "joint edges" in job._cache:
        return job._cache["joint edges"]
    out = job._cache["joint edges"] = []
    if job.lay is None:
        return out
    st = job.st
    tilted = [s for s in st.steps if s.kind == "miter" or (s.kind == "jet" and s.angle)]
    through = {}
    drawn = drawn_miters(job.lay)
    for r in st.pieces + st.no_cuts + st.layout_only:
        o = r.outline
        marks = {}
        for m in o.marks:
            if m["kind"] in ("miter", "seam"):
                marks.setdefault(m["key"], {}).setdefault(m["kind"], m)
        lines = straight_edges(o)
        keys = {edge_key(line) for line in lines}
        lines += [[tuple(m["line"][0]), tuple(m["line"][-1])] for key, ms in marks.items() if key not in keys for m in list(ms.values())[:1]
                  if len(m["line"]) == 2 and math.dist(m["line"][0], m["line"][-1]) > 1e-6]
        for line in lines:
            mine = marks.get(edge_key(line), {})
            L = math.dist(*line)
            e = Edge(r, line, side_of(o.poly, line), seam="seam" in mine, word=(mine.get("miter") or {}).get("text"))
            g = LineString(line)
            cut = 0.0
            for s in tilted if r.label else []:
                if s.n not in through:
                    from cnc.sequence import zones
                    through[s.n] = zones(s.op, job.machine, job.thickness)[0]
                z = through[s.n]
                k = g.intersection(z).length if z is not None and g.distance(z) < 1e-9 else 0.0
                if k >= min(limits.MITER_MIN, 0.5 * L):
                    e.steps.append(s.n)
                    e.angle = e.angle or round(float(s.angle or 0.0), 1) or None
                    cut += k
            if cut < limits.MITER_MARK_CUT * L:
                e.steps, e.angle = [], None
            e.drawn = L > 0 and sum(_on_line(line, d) for d in drawn) >= 0.5 * L
            e.miter = bool(e.steps or e.word or e.drawn)
            if e.miter or e.seam:
                out.append(e)
    return out


def thickness_of(job, e) -> float | None:
    """The thickness of the stone an edge is cut for (Task 74): its tilted blade cut's own value, else the program's; None: the program
    does not say."""
    own = [s.op.thickness for s in job.st.steps if s.n in e.steps and s.kind == "miter" and s.op.thickness is not None]
    return own[0] if own else job.prog.thickness


# ---------------------------------------------------------------------------------------------------------------------
# who joins whom
# ---------------------------------------------------------------------------------------------------------------------
def across(r, line) -> float:
    """How far a piece reaches from one of its edges, straight across it."""
    u = _dir(line)
    if u is None:
        return 0.0
    a = line[0]
    return max(abs((x - a[0]) * -u[1] + (y - a[1]) * u[0]) for x, y in r.poly.exterior.coords)


def _kind(e) -> str:
    """A joint's kind: an edge that is both is a miter joint."""
    return "miter" if e.miter else "seam"


def _facing(e, f) -> float | None:
    """How far apart two edges lie when they are the two sides of one slot: side by side, their stone on either side of it,
    along nine tenths of their length; None when they are not."""
    if not _parallel(e.line, f.line):
        return None
    n = inward(e.r.poly, e.line)
    off = -((f.mid[0] - e.mid[0]) * n[0] + (f.mid[1] - e.mid[1]) * n[1])
    m = inward(f.r.poly, f.line)
    if not 0 <= off <= limits.JOINT_FACING or n[0] * m[0] + n[1] * m[1] > -0.9:
        return None
    u = _dir(e.line)
    s = sorted((p[0] - e.line[0][0]) * u[0] + (p[1] - e.line[0][1]) * u[1] for p in f.line)
    return off if min(s[1], e.length) - max(s[0], 0.0) >= 0.9 * min(e.length, f.length) else None


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= limits.JOINT_SAME


def join(job) -> list:
    """The edges (`edges`), each with the one it joins: `mate`, an Edge of this program, or `other`, one of another program of
    the same job (from the records the caller gave, sent earlier or later). First the two sides of one slot, then two edges of
    one kind and one length when neither could be another's; two possible partners: none."""
    E = edges(job)
    if job._cache.get("joints joined"):
        return E
    job._cache["joints joined"] = True
    mine = [e for e in E if e.r.label]
    near = sorted((d, i, j) for i, e in enumerate(mine) for j, f in enumerate(mine) if i < j and e.r is not f.r and _kind(e) == _kind(f)
                  and _same(e.length, f.length) for d in [_facing(e, f)] if d is not None)
    for _, i, j in near:
        if mine[i].mate is None and mine[j].mate is None:
            mine[i].mate, mine[j].mate = mine[j], mine[i]
            mine[i].faces = mine[j].faces = True
    free = [e for e in mine if e.mate is None]

    def could(e, rest):
        return [f for f in rest if f.r is not e.r and _kind(f) == _kind(e) and _same(e.length, f.length)]
    one = {id(e): could(e, free) for e in free}
    for e in free:
        if e.mate is None and len(one[id(e)]) == 1:
            f = one[id(e)][0]
            if one[id(f)] == [e]:
                e.mate, f.mate = f, e
    pool = others(job)
    found = []
    for e in free:
        if e.mate is not None or one[id(e)]:
            continue
        there = [x for x in pool if x["kind"] == _kind(e) and _same(x["length"], e.length)]
        if len(there) == 1 and not any(g is not e and g.mate is None and _kind(g) == _kind(e) and _same(g.length, e.length) for g in free):
            if not _copies([g for g in mine if g.r is e.r], there[0]):
                found.append((e, there[0]))
    for e, x in found:
        if e.length >= limits.JOINT_AWAY or sum(g.r is e.r and (y["program"], y["label"]) == (x["program"], x["label"]) for g, y in found) > 1:
            e.other = x
    return E


def _copies(marked, x) -> bool:
    """Whether the piece of another program that a row is of is this piece once more: the same marked edges on the same sides."""
    theirs = x["piece"]
    return (len(marked) > 1 and len(theirs) == len(marked)
            and all(any(y.get("side") == e.side and y.get("kind") == _kind(e) and abs(float(y.get("length") or 0) - e.length) <= limits.COPY_SAME
                        for y in theirs) for e in marked))


def others(job) -> list:
    """The mitered and seam edges of the other programs of this job that may join one of this program: their records' rows (`rows`)
    without those that face their partner across a slot, each with `program`, `short` and `piece` (every row of its piece). A
    program is of the same job by its name (areas.same_job); of two programs with one name and number the later one counts."""
    from cnc import areas
    last = {}
    for h in job.so_far or []:
        if isinstance(h, dict) and h.get("joints") and areas.same_job(h, dict(program=job.prog.name, sent=job.prog.sent)):
            key = areas.short_program(h["program"])
            if key == areas.short_program(job.prog.name):
                continue                                 # this program, sent before under another slab's number
            if key not in last or str(h.get("sent") or "") > str(last[key].get("sent") or ""):
                last[key] = h
    out = []
    for key, h in sorted(last.items()):
        rows_ = [x for x in h["joints"] if isinstance(x, dict) and isinstance(x.get("length"), (int, float)) and x.get("kind") in ("miter", "seam")]
        for x in rows_:
            if not (x.get("mate") and x.get("faces")):
                out.append(dict(x, program=h["program"], short=key, piece=[y for y in rows_ if y.get("label") == x.get("label")]))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# what the pieces are
# ---------------------------------------------------------------------------------------------------------------------
def _is_leg(far: float, other_far: float, length: float) -> bool:
    """A piece that reaches LEG_MIN to LEG_MAX from the joint, joined to one that reaches further."""
    return limits.LEG_MIN <= far <= limits.LEG_MAX and other_far > far and length >= limits.MITER_COUNTER


def exposed_both(r, joint) -> bool:
    """Whether a top has X (exposed, polished) on both sides that run away from this joint, its long sides: along half of each or
    more (a side may be broken by a notch)."""
    u = _dir(joint)
    long = {True: 0.0, False: 0.0}
    c = r.poly.centroid
    for m in r.outline.marks:
        if m["kind"] != "exposed" or m["corner"] or len(m["line"]) != 2:
            continue
        v = _dir(m["line"])
        if v is None or abs(u[0] * v[0] + u[1] * v[1]) > 0.1:
            continue
        q = ((m["line"][0][0] + m["line"][1][0]) / 2, (m["line"][0][1] + m["line"][1][1]) / 2)
        long[(q[0] - c.x) * u[0] + (q[1] - c.y) * u[1] > 0] += math.dist(*m["line"])
    return min(long.values()) >= 0.5 * across(r, joint)


def _strip(r) -> bool:
    return min(r.outline.own) < limits.MITER_STRIP


def build(job) -> dict:
    """What the pieces cut here are to each other: dict(legs: {label: dict(top (label or None), end (which end of it, or None),
    other (the row of the edge in another program it joins, or None))}, strips: {label: dict(top, end)}, tops: {label:
    dict(island, legs: [labels here], away: [Edge joined to a leg in another program])})."""
    if "joints built" in job._cache:
        return job._cache["joints built"]
    E = [e for e in join(job) if e.r.label]
    legs, strips, tops = {}, {}, {}

    def top(r):
        return tops.setdefault(r.label, dict(island=False, legs=[], away=[]))
    for e in E:
        if not e.miter:
            continue
        far = across(e.r, e.line)
        if e.mate is not None:
            f = e.mate
            if _strip(e.r) and not _strip(f.r) and far < limits.MITER_STRIP:
                strips.setdefault(e.r.label, dict(top=f.r.label, end=f.side))
                top(f.r)
            elif _is_leg(far, across(f.r, f.line), e.length) and not _strip(f.r):
                legs[e.r.label] = dict(top=f.r.label, end=f.side, other=None)
                t = top(f.r)
                t["legs"].append(e.r.label)
                t["island"] = t["island"] or exposed_both(f.r, f.line)
        elif e.other is not None:
            x = e.other
            if _is_leg(far, float(x.get("across") or 0.0), e.length):
                legs[e.r.label] = dict(top=None, end=x.get("side"), other=x)
            elif _is_leg(float(x.get("across") or 0.0), far, e.length):
                t = top(e.r)
                t["away"].append(e)
                t["island"] = t["island"] or exposed_both(e.r, e.line)
    free = [e for e in E if e.miter and e.mate is None and e.other is None]       # a top with both ends mitered and two legs of one
    for t in {id(e.r): e.r for e in free}.values():                                # size: which leg goes to which end nothing says
        mine = [e for e in free if e.r is t]
        L = mine[0].length
        rest = [e for e in free if e.r is not t and _same(e.length, L)]
        if (len(mine) > 1 and all(_same(e.length, L) for e in mine) and len(rest) == len(mine) == len({id(e.r) for e in rest})
                and all(_is_leg(across(e.r, e.line), across(t, mine[0].line), L) for e in rest)):
            for e in rest:
                legs[e.r.label] = dict(top=t.label, end=None, other=None)
                top(t)["legs"].append(e.r.label)
            top(t)["island"] = top(t)["island"] or exposed_both(t, mine[0].line)
    out = job._cache["joints built"] = dict(legs=legs, strips=strips, tops=tops)
    return out


def role(job, r) -> str | None:
    """What a piece is, from what it joins: "the island's waterfall leg", "the top of an island with a waterfall", "a mitered edge
    strip"; None when its joints do not say."""
    b = build(job)
    if r.label in b["legs"]:
        g = b["legs"][r.label]
        island = b["tops"][g["top"]]["island"] if g["top"] else bool((g["other"] or {}).get("island"))
        return f"the {'island' if island else 'counter'}'s waterfall leg"
    if r.label in b["strips"]:
        return "a mitered edge strip"
    t = b["tops"].get(r.label)
    if t and (t["legs"] or t["away"]):
        return f"the top of {'an island' if t['island'] else 'a counter'} with a waterfall"
    return None


def rows(job) -> list:
    """The mitered and seam edges of the pieces cut here, for the program's record (areas.record): what the job's other programs
    are told of them. [dict(label, size, side, length, across, kind, seam, angle, steps, word, thickness (the stone it is cut for),
    mate (its partner's letter here), faces (they lie across one slot), island, legs (the letters of the legs its piece has here))]."""
    b = build(job)
    out = []
    for e in join(job):
        if not e.r.label:
            continue
        t, thick = b["tops"].get(e.r.label) or {}, thickness_of(job, e)
        out.append(dict(label=e.r.label, size=size(*e.r.outline.own), side=e.side, length=round(e.length, 3), across=round(across(e.r, e.line), 3),
                        kind=_kind(e), seam=e.seam, angle=e.angle, steps=list(e.steps), word=e.word, mate=e.mate.r.label if e.mate is not None else None,
                        faces=e.faces, thickness=round(thick, 4) if thick is not None else None,
                        island=bool(t.get("island")), legs=list(t.get("legs") or [])))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# in words
# ---------------------------------------------------------------------------------------------------------------------
def _cutouts(job, r) -> str:
    """', sink cut-out', ', 2 sink cut-outs and a cooktop cut-out': the big cut-outs of a top, by their size and shape."""
    from cnc import known
    mine = [c for c in job.st.cutouts if c.parent is r]
    sinks, tops = sum(known.is_sink(c) for c in mine), sum(known.is_cooktop(c) for c in mine)
    said = [w if n == 1 else f"{n} {w}s" for n, w in ((sinks, "sink cut-out"), (tops, "cooktop cut-out")) if n]
    return ", " + " and ".join(said) if said else ""


def _steps(ns) -> str:
    from cnc.words import steps_words
    return steps_words(ns)


def lines(job) -> list:
    """The block "What this is": WHAT_LINES short lines at most, [] when no piece here is mitered or has a seam."""
    from cnc.template_checks import miter_for
    if job.lay is None:
        return []
    E = [e for e in join(job) if e.r.label]
    if not E:
        return []
    b = build(job)
    by = {r.label: r for r in job.st.pieces}
    out, told, named = [], set(), set()                  # told: edges, by id; named: pieces

    def own(lb):
        return size(*by[lb].outline.own)
    for lb, t in sorted(b["tops"].items(), key=lambda kv: (not (kv[1]["legs"] or kv[1]["away"]), len(kv[0]), kv[0])):
        if t["legs"] or t["away"]:
            out.append(f"{'Island' if t['island'] else 'Counter'} with a waterfall, {inch(job.thickness)} stone")
        elif min(by[lb].outline.own) < limits.MITER_COUNTER:
            continue                                     # too narrow for a top: its strips are told, and it with them
        out.append(f"{lb}: the top, {own(lb)}{_cutouts(job, by[lb])}")
        named.add(lb)
        ends = [x for x in t["legs"] if b["legs"][x]["end"]]
        for x in ends:
            out.append(f"{x}: the waterfall leg at {lb}'s {b['legs'][x]['end']} end, {own(x)}")
        rest = [x for x in t["legs"] if x not in ends]
        if rest:
            sizes = list(dict.fromkeys(own(x) for x in rest))
            out.append(f"{listing(rest)}: its waterfall legs, {' and '.join(sizes)}{' each' if len(sizes) == 1 else ''}")
        named |= set(t["legs"])
        for x in ends:
            e = next(e for e in E if e.r.label == x and e.mate is not None and e.mate.r.label == lb and e.miter)
            out.append(_joint([e.mate], [e]))
            told |= {id(e), id(e.mate)}
        for e in t["away"]:
            out.append(f"{lb}'s {e.side} edge is mitered{' too' if t['legs'] else ''}{f' ({_steps(e.steps)})' if e.steps else ''}: "
                       f"its leg is {e.other['label']} of {e.other['short']}")
            told.add(id(e))
    for lb in sorted({s["top"] for s in b["strips"].values()}, key=lambda x: (len(x), x)):
        mine = sorted(x for x, s in b["strips"].items() if s["top"] == lb)
        sides = [b["strips"][x]["end"] for x in mine]
        high = list(dict.fromkeys(inch(min(by[x].outline.own)) for x in mine))
        many = len(mine) > 1
        out.append(f"{listing(mine)}: {'' if many else 'a '}{' and '.join(high)} edge strip{'s' if many else ''}, mitered to {lb}'s {listing(sides)} "
                   f"edge{'s' if many else ''}")
        named |= {lb, *mine}
        told |= {i for e in E if e.r.label in mine and e.mate is not None and e.mate.r.label == lb for i in (id(e), id(e.mate))}
    more = []
    for lb, g in b["legs"].items():
        x = g["other"]
        if x is None:
            continue
        whose = "island" if x.get("island") else "counter"
        more.append((lb, f"{lb}: the {whose}'s {'other ' if x.get('legs') else ''}waterfall leg, {own(lb)} (the top is {x['label']} of {x['short']})"))
        named.add(lb)
        told |= {id(e) for e in E if e.other is x}
    pairs = {}                                           # one line for two pieces, however many edges they share
    for e in E:
        if id(e) in told or e.mate is None:
            continue
        told |= {id(e), id(e.mate)}
        pairs.setdefault((e.r.label, e.mate.r.label, _kind(e)), []).append((e, e.mate))
    for (a, _, _), es in pairs.items():
        more.append((a, _joint([e for e, _ in es], [f for _, f in es])))
    away = {}
    for e in E:
        if id(e) not in told and e.other is not None:
            away.setdefault((e.r.label, e.other["label"], e.other["short"], _kind(e)), []).append(e)
    for (a, their, short, kind), es in away.items():
        many = len({e.side for e in es}) > 1
        more.append((a, f"{a}'s {listing(dict.fromkeys(e.side for e in es))} edge{'s' if many else ''}, {listing(inch(e.length) for e in es)}: "
                        f"{'mitered joint' if kind == 'miter' else 'seam'} with {their} of {short}"))
    named |= {e.r.label for e in E if e.mate is not None or e.other is not None}
    for lb in sorted({e.r.label for e in E if e.steps and e.r.label not in named}, key=lambda x: (len(x), x)):
        mine = [e for e in E if e.r.label == lb and e.steps]             # cut at 45 degrees, and nothing says to what it goes
        what = miter_for(by[lb], [e.side for e in mine])
        more.append((lb, f"{lb}: {what or 'mitered at its ' + listing(e.side for e in mine) + (' edges' if len(mine) > 1 else ' edge')}, {own(lb)}"))
    out += [w for _, w in sorted(more, key=lambda t: (len(t[0]), t[0]))]
    if len(out) > limits.WHAT_LINES:
        left = len(out) - limits.WHAT_LINES + 1
        out = out[:limits.WHAT_LINES - 1] + [f"and {plural(left, 'more joint')}: the purple and teal edges"]
    return out


def _joint(es, fs) -> str:
    """'A | B: mitered seam, 48" (steps 4 and 3)', 'A | C: seam, 4" and 6 5/16"': one line for two pieces. es, fs: the edges of
    the one, and those of the other they join, in the same order."""
    e, f = es[0], fs[0]
    what = ("mitered seam" if e.seam or f.seam else "mitered joint") if e.miter else "seam"
    said = ""
    if e.miter and len(es) == 1 and (e.steps or f.steps):
        said = f" (steps {e.steps[0]} and {f.steps[0]})" if e.steps and f.steps and e.steps[0] != f.steps[0] else f" ({_steps(e.steps or f.steps)})"
    return f"{e.r.label} | {f.r.label}: {what}, {listing(inch(x.length) for x in es)}{said}"


def one_line(job) -> str | None:
    """The block in one line, for the message: what the thing is, with its top."""
    ls = lines(job)
    if not ls:
        return None
    first = next((k for k, w in enumerate(ls) if "waterfall" in w), 0)
    if re.match(r"(Island|Counter) with|[A-Z]+: the top", ls[first]) and len(ls) > first + 1:
        return f"{ls[first]}. {ls[first + 1]}."
    return ls[first] + "."
