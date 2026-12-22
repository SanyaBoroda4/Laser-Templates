"""A program with no template of the templater's (Task 71): what can still be judged, and what cannot.

The shop, 2026-12-21: "agent does not have initial template files and maybe moraware job will be hard to find but still I
want all jobs to be analyzed to the best of agent knowledge using all possible resources".

Every check of the program alone runs as always (the order of the cuts, the blade's slots, the pierces, the slab's edge,
the left-over). What the templater's drawing would say is not known, so the caller gives what it does know of the job
(`--known`, JSON), from the job's forms in Moraware:

    {"job": true,                                        a job was found and is sure
     "wall": {"kitchen": {"behind": "tile", "said": "Kitchen - Tile"}, "vanity": {"behind": "stone", "said": "4\\""}},
     "faucet": {"kitchen": "Single", "vanity": "3 Holes 8\\" Spread"},
     "sink": "Customer's Sink (Jobsite) Undermount", "installed": "Undermount"}

Two checks need it, and run only when it is given:

  M1  the stone behind a sink. No drawing says which side of a top the wall is on, so the deeper side is taken as the
      back: when even that side has less than the faucet and what goes on the wall need (the shop's figures of A1: 4 1/2"
      and the stone's 1 1/4" or the tile's 3/8" in a kitchen, 5" for a vanity), no way round has enough: a WARNING.
  M2  three faucet holes in a row behind a sink, against the spread the form gives, or its "single": a WARNING.

`not_checked` says for every program, with a template or without, what could not be checked and why.
"""
from __future__ import annotations

import json
import math
import re

from shapely.geometry import LineString, Point

from cnc import corners, limits
from cnc.checks import Finding, name
from cnc.words import against, inch, listing

ROOMS = ("kitchen", "vanity")
FAR = 400.0                          # in: a ray this long leaves every slab
SINK_MIN = (9.0, 10.0)               # in: a cut-out smaller than this is no sink's (an outlet, a hole)
SINK_LONG = 48.0                     # in
SINK_FULL = 0.75                     # of its box: an oval fills 0.785 of it; less is no sink's shape
COOKTOP = (18.0, 26.0, 0.9995)       # in, in, of its box: as deep and as wide as this with square corners: a cooktop's ...
COOKTOP_DEEP = 19.0                  # in: ... and this deep with any corners (of 300 programs no sink's cut-out was deeper than 18")
SQUARE_ISH = 0.75                    # in: a cut-out as deep as it is wide within this lies as its piece does
HOLE = (0.9, 2.1)                    # in across: a faucet's holes
HOLES_NEAR = 6.0                     # in from the sink's cut-out
HOLES_EVEN = 0.25                    # in: the two gaps of three holes in a row are the same within this
SPREAD_SAME = 0.5                    # in: 8" and 7 3/4" are the same spread
SPREAD = re.compile(r"(\d+(?:\.\d+)?)\s*(?:\"|''|”|in\b\.?|inch(?:es)?\b)?\s*-?\s*spread", re.I)
SINGLE = re.compile(r"\bsingle\b|\b(?:1|one)\s+hole\b", re.I)
THREE = re.compile(r"\b(?:3|three)\s+holes?\b", re.I)


def read(path) -> dict:
    """The caller's file, as data: only the keys above, each text cut to a line."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict):
        raise ValueError("the file of what is known of the job is not an object")

    def words(v):
        return " ".join(str(v or "").split())[:120]
    wall, faucet = raw.get("wall") or {}, raw.get("faucet") or {}
    out = dict(job=bool(raw.get("job")), wall={}, faucet={}, sink=words(raw.get("sink")), installed=words(raw.get("installed")))
    for room in ROOMS:
        w = wall.get(room) if isinstance(wall, dict) else None
        if isinstance(w, dict) and words(w.get("said")):
            out["wall"][room] = dict(behind=w["behind"] if w.get("behind") in ("stone", "tile") else None, said=words(w.get("said")))
        if isinstance(faucet, dict) and words(faucet.get(room)):
            out["faucet"][room] = words(faucet[room])
    return out


# ---------------------------------------------------------------------------------------------------------------------
# what a cut-out is, with no drawing
# ---------------------------------------------------------------------------------------------------------------------
def _full(c) -> float:
    box = c.poly.minimum_rotated_rectangle.area
    return c.poly.area / box if box else 0.0


def is_sink(c) -> bool:
    """A cut-out of a sink's size and shape, and not a cooktop's (as deep as one)."""
    lo, hi = sorted(c.outline.own)
    full = _full(c)
    if lo < SINK_MIN[0] or hi < SINK_MIN[1] or hi > SINK_LONG or full < SINK_FULL:
        return False
    return not (hi >= COOKTOP[1] and (lo >= COOKTOP_DEEP or (lo >= COOKTOP[0] and full >= COOKTOP[2])))


def is_cooktop(c) -> bool:
    """A cut-out as deep and as wide as a cooktop's."""
    lo, hi = sorted(c.outline.own)
    full = _full(c)
    return hi >= COOKTOP[1] and hi <= SINK_LONG and full >= SINK_FULL and (lo >= COOKTOP_DEEP or (lo >= COOKTOP[0] and full >= COOKTOP[2]))


def _is_hole(c) -> bool:
    w, h = c.outline.own
    return HOLE[0] <= w <= HOLE[1] and abs(w - h) <= 0.05 and abs(_full(c) - math.pi / 4) <= 0.04


def room_of(piece) -> str:
    """As A1 tells a piece with no job type: a top no deeper than a vanity's is a vanity, a deeper one a kitchen."""
    deep = min(piece.outline.own)
    return "vanity" if deep <= limits.VANITY_DEEP else "kitchen"


def beside(cut, piece) -> list | None:
    """The stone on the two sides of a sink's cut-out, across its long way: [(inches, a point of the cut-out, the point of
    the piece's edge straight out from it)], the deeper side first. None when a side has no edge to measure to."""
    def longest(g):
        c = list(g.minimum_rotated_rectangle.exterior.coords)[:4]
        return sorted(((math.dist(c[k], c[(k + 1) % 4]), c[k], c[(k + 1) % 4]) for k in range(2)), key=lambda s: s[0])
    short, long = longest(cut.poly)
    way = longest(piece.poly)[1] if long[0] - short[0] < SQUARE_ISH else long
    d = math.dist(way[1], way[2])
    if d < 1e-9:
        return None
    u = ((way[2][0] - way[1][0]) / d, (way[2][1] - way[1][1]) / d)
    mid, out = cut.poly.centroid, []
    for n in ((-u[1], u[0]), (u[1], -u[0])):
        best = None
        for off in (-long[0] / 4, 0.0, long[0] / 4):
            q = (mid.x + u[0] * off, mid.y + u[1] * off)
            ray = LineString([q, (q[0] + n[0] * FAR, q[1] + n[1] * FAR)])

            def hits(ring):
                got = ray.intersection(ring)
                return sorted((Point(q).distance(g), g.coords[0]) for g in getattr(got, "geoms", [got]) if not g.is_empty)
            own, edge = hits(cut.poly.exterior), hits(piece.poly.exterior)
            edge = [h for h in edge if own and h[0] > own[-1][0]]
            if not own or not edge:
                continue
            row = (edge[0][0] - own[-1][0], tuple(own[-1][1]), tuple(edge[0][1]))
            best = row if best is None or row[0] < best[0] else best
        if best is None:
            return None
        out.append(best)
    return sorted(out, key=lambda r: -r[0])


# ---------------------------------------------------------------------------------------------------------------------
# M1, M2
# ---------------------------------------------------------------------------------------------------------------------
def _no_wall_drawn(job, c) -> bool:
    """No drawing gave the wall behind this cut-out: its piece is in none, or the drawing shows no wall at it. (A piece
    drawn with every edge finished is an island: it has no wall.)"""
    if any(s.get("label") == c.label and s.get("wall") is not None for s in job.sinks):
        return False
    m = c.parent.match if c.parent is not None else None
    return m is None or m.black or any(s.get("color") == "red" for s in m.piece.segs)


def m1(job) -> list:
    F = []
    if str(job.known.get("installed") or "").lower().startswith("drop"):
        return F                         # a drop-in's rim covers the stone: the figures are for an undermount
    for c in job.st.cutouts:
        if c.parent is None or not is_sink(c) or not _no_wall_drawn(job, c):
            continue
        got = beside(c, c.parent)
        if got is None:
            continue
        (deep, a, b), (other, _, _) = got
        room = room_of(c.parent)
        said = (job.known.get("wall") or {}).get(room) or {}
        behind = said.get("behind")
        limit = limits.SINK_WALL_VANITY if room == "vanity" else limits.FAUCET_CLEAR + limits.ON_WALL["tile" if behind == "tile" else "stone"]
        if room == "vanity":
            need, how = f"a vanity needs {inch(limit)}", f"The limit from the wall to a vanity's sink is {inch(limit)}, whatever goes on the wall."
        else:
            need = f"a faucet and {'tile' if behind == 'tile' else 'a stone splash'} need {inch(limit)}"
            how = (f"{inch(limits.FAUCET_CLEAR)} for the faucet and {inch(limits.ON_WALL['tile' if behind == 'tile' else 'stone'])} for the "
                   f"{'tile' if behind == 'tile' else 'stone'}. "
                   + (f"Moraware's form says: Backsplash \"{said['said']}\"." if behind else "Nothing says what goes on the wall: a stone splash is assumed."))
        lines = ["No drawing says which side the wall is on: the deeper side is taken as the back.", how, f"The other side has {inch(other)}."]
        job.sinks.append(dict(label=c.label, room=room, wall_limit=limit, panels=None, wall=None, ends=None, front=other, lines=[("behind", a, b, deep)]))
        nums = dict(room=room, behind=deep, front=other, limit=limit, wall_is=behind)
        if deep < limit - limits.UNDER:
            F.append(Finding("M1", "WARNING", f"{name(c, True)} has {against(deep, limit)} of stone behind it at the most: {need}.", lines,
                             piece=c.label, numbers=nums, at=c.outline.at))
        else:
            F.append(Finding("M1", "INFO", f"{name(c, True)}: {inch(deep)} of stone on its deeper side; {need}.", lines, piece=c.label, numbers=nums,
                             at=c.outline.at))
    return F


def rows_of_three(st) -> list:
    """Three round holes in a row beside a sink, as a faucet with two handles has: [(piece, sink, holes, the inches between
    the outer two)]."""
    out = []
    for r in st.pieces:
        mine = [c for c in st.cutouts if c.parent is r]
        holes = [c for c in mine if _is_hole(c)]
        for s in (c for c in mine if is_sink(c)):
            near = [h for h in holes if h.poly.distance(s.poly) <= HOLES_NEAR]
            if len(near) != 3:
                continue
            pts = [(h.poly.centroid.x, h.poly.centroid.y) for h in near]
            i, j = max(((i, j) for i in range(3) for j in range(i + 1, 3)), key=lambda ij: math.dist(pts[ij[0]], pts[ij[1]]))
            k = 3 - i - j
            wide = math.dist(pts[i], pts[j])
            if abs(math.dist(pts[i], pts[k]) - math.dist(pts[k], pts[j])) <= HOLES_EVEN and LineString([pts[i], pts[j]]).distance(Point(pts[k])) <= HOLES_EVEN:
                out.append((r, s, near, wide))
    return out


def m2(job) -> list:
    F = []
    for r, s, holes, wide in rows_of_three(job.st):
        said = (job.known.get("faucet") or {}).get(room_of(r))
        if not said:
            continue
        spreads = [float(x) for x in SPREAD.findall(said)]
        nums = dict(spread=wide, said=spreads, holes=len(holes))
        at = (holes[0].poly.centroid.x, holes[0].poly.centroid.y)
        labels = ", ".join(h.label for h in holes)
        if spreads and min(abs(wide - x) for x in spreads) > SPREAD_SAME:
            F.append(Finding("M2", "WARNING", f"The 3 faucet holes at {s.label} are {inch(wide)} apart, the outer two; Moraware's form says {inch(min(spreads, key=lambda x: abs(wide - x)))}.",
                             [f"Holes {labels}. The form's Faucet info: \"{said}\"."], piece=labels, numbers=nums, at=at))
        elif SINGLE.search(said) and not spreads and not THREE.search(said):
            F.append(Finding("M2", "WARNING", f"3 faucet holes at {s.label}; Moraware's form says a single one.",
                             [f"Holes {labels}. The form's Faucet info: \"{said}\"."], piece=labels, numbers=nums, at=at))
        elif spreads:
            F.append(Finding("M2", "INFO", f"The 3 faucet holes at {s.label} are {inch(wide)} apart, the outer two, as Moraware's form says.",
                             [f"Holes {labels}. The form's Faucet info: \"{said}\"."], piece=labels, numbers=nums, at=at))
    return F


def checks(job) -> list:
    """M1 and M2; nothing when the caller gave nothing about the job (the shop's own programs, with the templater's
    drawing: their checks stay as they are)."""
    if job.known is None or job.lay is None:
        return []
    return m1(job) + m2(job)


# ---------------------------------------------------------------------------------------------------------------------
# what could not be checked
# ---------------------------------------------------------------------------------------------------------------------
def not_checked(job) -> list:
    """What this check could not check, and why: [{"what": "sink fit", "why": "no cabinet size"}], the most useful first."""
    st = job.st
    if job.lay is None:
        return [dict(what="the pieces and the slab", why="no layout came with the program")]
    out = []
    bare = [r for r in st.pieces if r.match is None or r.match.black]
    fit = {s.get("label") for s in job.sinks if s.get("panels")}
    seen = {s.get("label") for s in job.sinks}
    sinks = [c for c in st.cutouts if c.label not in fit and (c.label in seen or (c.parent in bare and is_sink(c)))]
    if sinks:
        out.append(dict(what="sink fit", why="no cabinet size", of=[c.label for c in sinks]))
    if bare:
        some = len(bare) < len(st.pieces)
        out.append(dict(what="sizes" + (f" of {listing(r.label for r in bare)}" if some else ""), why="no template", of=[r.label for r in bare]))
    dull = corners.unmarked(job)                     # Task 74: without a drawing the CNC programmer's X marks say which corners are exposed
    if dull:
        some = len(dull) < len(st.pieces)
        out.append(dict(what="corners" + (f" of {listing(r.label for r in dull)}" if some else ""), why="no X marks", of=[r.label for r in dull]))
    return out


def report_lines(job) -> list:
    """The block of the text report, only when the caller gave what it knows."""
    k = job.known
    if k is None:
        return []
    said = [f"Backsplash \"{w['said']}\" ({room})" for room, w in (k.get("wall") or {}).items()]
    said += [f"Faucet info \"{w}\" ({room})" for room, w in (k.get("faucet") or {}).items()]
    if k.get("sink"):
        said.append(f"Sink \"{k['sink']}\"")
    out = ["", "WHAT IS KNOWN OF THE JOB",
           "  Moraware's forms: " + ("; ".join(said) if said else "nothing these checks use" if k.get("job") else "none, no sure job was found there")]
    left = not_checked(job)
    if left:
        out.append("  Not checked: " + "; ".join(f"{x['what']} ({x['why']})" for x in left))
    return out
