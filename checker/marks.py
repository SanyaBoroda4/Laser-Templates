"""What the check adds to a template's drawing: the marks and words on every picture of it (Task 76). markup.py makes the pictures of
them; canvas.py finds the place of every pin and text, and paints.

The shop, 2026-12-23: "I see 2 lines are intersecting - I dont like it", "I need modern visually comfortable vision", "we dont need
to write all dimensions like length and width of each piece. I only need to see how tall are splashes ( incase it is betwee 2-6
inches). If it is taller then omit." So:

  - the drawing is calm: the stone light grey, cut-outs white with no lines in them, cabinet and centre lines thin grey, the wall
    line black, the templater's finish colours thick; his own labels are not drawn;
  - a finding is a round pin on the very line it is about: in the middle of its edge or further along, on the dashes, on a
    corner's ring, in the middle of a cut-out; at a short edge just outside it. No arrow, so nothing to cross;
  - a number is a soft pill right at its place, outside the edge first: the overhang green (outlined from 1 1/16" to 1 1/8" on an
    exposed side), off its standard amber, with the number its note says; a large overhang and a range opening on their arrow;
  - the installation gap (R4) stands in grey at its own wall; with no black line, orange dashes where that line would be, the
    pin on them, and "installation gap ?" where the words fit;
  - no size of a piece, but a splash's height from 2" to 6", inside it, and a miter's (R10; `Piece.hangs` calls it an apron);
  - a sink off the middle of its cabinet (R3c): its center line lit up, the middle dashed beside it, how far apart they are;
  - a farmhouse sink (R3, Task 83) by its name with its reveal, in the notch it stands in, and that reveal at its sides, on a tick each (Task 86);
  - in two or three words what a mark is about, where a number alone left the shop asking (2026-12-24): "no radius" at a corner's
    ring, "wall not straight 7/16\"" beside a wall's pin, "not drawn 1 1/2\"" where an edge stops short, "not checked" on a top whose
    outline does not close.

On the photo of an area in the email (Task 79) a value inside a sink stands where it has room, with its own arrow; without room neither is
there. The full-size sheet has every one of them.

A Plan is one drawing at one size, or what a zoomed photo shows of it.
"""
from __future__ import annotations

import bisect
import math
import os
import sys
from functools import partial

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapely
import template_check as tc
from canvas import (EDGE, GREY, HELPS, LOOSE, MUST, NOTE, OFF, OFF_LINE, OK, OK_LINE, OPEN, OTHER, POLISH, RNG, SAYS, SET, SEV, SINK, SOFT, STONE, TEXT,
                    WANTED, Spot, lines_of, neg, off, turn, unit, upright)
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union

# text sizes in points: an email picture; the sheet (26 in wide, read on a phone too) when it has room, and when it is crowded.
# k: how much the distances and the thin lines of the marks grow with them
EMAIL = dict(k=1.6, lw=2.8, thin=1.2, pin=16.5, pin_fs=16, num=20, gap=18, ask=15, small=16, name=20, splash=16)
BIG = dict(k=2.1, lw=3.6, thin=1.5, pin=21.5, pin_fs=21, num=26, gap=23.5, ask=19.5, small=21, name=26, splash=21)
# an area's big photo in the email (Task 79), the biggest first: 1000 px wide its numbers are 30, 27 and 23 px, its small texts 24, 21 and 18
PHOTOS = [dict(BIG, ask=21), dict(k=1.8, lw=3.1, thin=1.35, pin=19, pin_fs=18.5, num=23, gap=20.5, ask=18.5, small=18.5, name=23, splash=18.5),
          dict(EMAIL, ask=16)]
ZOOM = dict(EMAIL, num=22, small=18, lw=3.2, thin=1.3)      # a zoomed photo of a finding, 8 in wide
SHEET = dict(k=1.3, lw=2.6, thin=1.1, pin=15.0, pin_fs=14.5, num=18, gap=16, ask=13.5, small=14.5, name=18, splash=14.5)
OFF_VERDICTS = ("short", "long", "side too wide", "side under 3/4 in", "front or side?")   # off the standard; bars and islands are not judged
BLACK_SEP_PT = 3.0                   # pt of white at least between a black line and a coloured edge it lies near (Task 45)
BLACK_NEAR = 0.5                     # in, a black line this near a coloured edge is drawn just off it, on its own side
DASH_PT, DASH_MIN, DASH_LEAST = 5.0, 10.0, 2.5       # pt (times k): how far off its wall the dashes of a missing black line run; the
                                     # shortest bit of them; the shortest where a wall has no longer one
RING_PT = {"ring": 13.0, "polish": 16.0, "black": 16.0, "bit": 13.0}     # pt (times k): the rings' radius
BIT_WORDS = 3 * WANTED               # what its words are worth: more than a radius or a wall's words, less than a number that is itself a warning's
CLEAR_PT = 3.0                       # pt: a pin beside an outlet, or past the end of a splash, stands this far off its line, which stays in sight (R9)
BIT_MOST = 3.0                       # in: a bit of the outline drawn black that is shorter gets a ring, and its pin stands beside it
RING_MIN = 9.0                       # pt: the smallest ring; two corners nearer than that get one ring round both
ARROW_PT = 20.0                      # pt: a shorter overhang is a tick across it, not an arrow with two heads
SHORT_EDGE = 3.0                     # in: the overhang of a shorter edge, at its standard, is written only where there is room
ON_STONE = 4.0                       # what a radius on the stone costs: more than off it, less than a thin line (canvas.LEAD)
OUT_OF_CUT = 9.0                     # ... and a cut-out's there: only when there is no room in the cut-out at all (the shop, 2026-12-26: "must be inside")
CUT_SMALLER = (1.5, 3.0)             # pt: so much smaller it may be for that
TURNS = (0, 30, -30, 60, -60, 90, -90, 130, -130, 180)     # deg: where a text is tried round a point, first the way it should go ...
BETWEEN = (15, -15, 45, -45, 75, -75, 110, -110, 155, -155)     # ... and for "no radius" that found no room, between them (Task 83)
PIN_LEAD = 20.0                      # what a pin away from its line costs, beside the length of the thin line back to it
OFF_WALL = (0.0, 2.0, 5.0)           # pt: how much further off a wall its words may stand: one that is not straight comes nearer to them than at its pin
FAR_BACK = 5.5                       # in: no wall behind a sink, and this much stone or more to the edge there: no number (a faucet has its room)
OUT_OF_NOTCH = 6.0                   # what it costs when a farmhouse sink's words stand in front of its notch: a look in which they fit inside is the better one
ON_NOTES = 3.0                       # ... and when they take the room of the radius notes at its corners
NOTCH_LEAST = 10.0                   # pt: the smallest text of a farmhouse sink inside its notch (12 px where the photo is 1000 px wide)
RANGE_LEAST = 16.0                   # pt: the smallest numbers of a range's opening, as the smallest look has them (18 px where the photo is 1000 px wide)
REVEAL_CLEAR = 0.45                  # in: a note beside a farmhouse sink's notch stands this far in the stone, past the sink's black edge
REVEAL_PILL = "#e8effd"              # the pill of a farmhouse sink's reveal, as soft as an overhang's
TWINS = 30.0                         # pt: two corners of one radius nearer than this (a small jog) share their note
USUAL_RADII = (0.25, 0.5)            # in: nearly every corner of an outline has one of these: the first notes to go when a drawing is too full
CURVE_MIN_SWEEP = 15.0               # deg, a curve bigger than a corner radius gets a note when it turns this much
RNG_TEXT, OPEN_TEXT = "#7a5c00", "#b0246f"


def colour(name):
    return EDGE.get(name, OTHER)


def seg_xy(s):
    return s.points(0.05) if s.kind in ("ARC", "CIRCLE") else [s.p0, s.p1]


def inward(sd):
    return neg(sd.normal)


def within(shape, spots, w, h):
    """The spots whose level w x h box lies in a shape; all of them when there is none."""
    return [s for s in spots if shape is None or shape.contains(shapely.box(s.x - w / 2, s.y - h / 2, s.x + w / 2, s.y + h / 2))]


def radius_text(r):
    """'R 1/4"', to the nearest 1/16" (a radius under 1/32" is a square corner and gets none)."""
    return f"R {tc.inch(r) if round(r * 16) else tc.inch(r, 32)}"


def black_shift(s, edges, sep):
    """Task 45 (the shop: "I see black lines in original [the templater's] files but I cant see them in agents pics"): a black line
    within BLACK_NEAR of a coloured edge is drawn `sep` off that edge, away from it on its own side (outside the piece, or
    inside it), not to scale, so the thick coloured line never covers it. Returns (dx, dy) in drawing inches."""
    if not sep:
        return 0.0, 0.0
    m = Point(s.mid)
    best = None
    for line, sd, p in edges:
        d = line.distance(m)
        if d <= BLACK_NEAR and (best is None or d < best[0]):
            best = (d, sd, p)
    if best is None or best[0] >= sep:
        return 0.0, 0.0
    d, sd, p = best
    n = sd.normal if not p.poly.buffer(-1e-6).contains(m) else neg(sd.normal)
    return n[0] * (sep - d), n[1] * (sep - d)


def curved_edges(res):
    """Arcs bigger than a corner radius (over CORNER_MAX_RADIUS: an arched top, a curved front) on the outline and in
    the loops drawn inside every top: (piece, arcs, None for the outline or the opening's polygon for a loop)."""
    out = []
    for p in res["pieces"]:
        if p.kind != "top":
            continue
        loops = [(p.segs, None)] + [(lp["segs"], lp["poly"]) for lp in p.inner_loops]
        for segs, opening in loops:
            big = [s for s in segs if s.kind == "ARC" and s.r > tc.CORNER_MAX_RADIUS]
            if big:
                out.append((p, big, opening))
    return out


def radius_spots(res):
    """Where the radius notes go, R6 on the picture (the shop, 2026-12-10: "mark all radiues in every conrner where the it
    is not squared. SMall notes next to each corner"): every corner drawn with a radius, `R 1/4"` just off it on the side
    away from the stone (outside the piece for an outline corner, inside the opening for a cut-out; fireplace pieces
    too), and every curve bigger than a corner that turns at least CURVE_MIN_SWEEP (one per circle, at the middle of the
    curve). Square corners get none: the rules accept them, or a red ring shows the radius is missing.
    [(the middle of the arc, the side away from the stone, 'R 1/4"', the piece, in a cut-out)]."""
    out = []
    for c in res["corners"]:
        if c["square"] or c.get("arc") is None:
            continue
        s = c["arc"]
        o = tc.unit((s.mid[0] - s.center[0], s.mid[1] - s.center[1]))       # from the arc's centre through the arc
        out.append((s.mid, o if c["stone"] == "outside" else neg(o), radius_text(c["r"]), c["piece"],    # a concave corner's centre
                    c.get("where") == "cut-out"))                                                       # is off the stone
    for p, segs, opening in curved_edges(res):                            # big arcs too: an arched top, a curved front
        groups = []
        for s in segs:                                                    # one note per circle, however it is split
            g = next((g for g in groups if math.dist(g[0].center, s.center) < 0.05 and abs(g[0].r - s.r) < 0.05), None)
            g.append(s) if g else groups.append([s])
        for g in groups:
            if sum(s.sweep for s in g) < CURVE_MIN_SWEEP:
                continue
            ctr, r = g[0].center, g[0].r                                  # the middle of the whole curve
            o = tc.unit((sum(s.sweep * (s.mid[0] - ctr[0]) for s in g), sum(s.sweep * (s.mid[1] - ctr[1]) for s in g)))
            mid = (ctr[0] + r * o[0], ctr[1] + r * o[1])
            probe = Point(mid[0] + 0.5 * o[0], mid[1] + 0.5 * o[1])
            stone = opening is None and p.poly.contains(probe) or opening is not None and not opening.contains(probe)
            out.append((mid, neg(o) if stone else o, radius_text(r), p, opening is not None))
    return out


def sink_used(fit):
    """What R3f used for a customer's sink, written on the picture (2026-12-10): '1/8" reveal · 1" lip', with "lip not
    given" when the agent asks for it, or "sink outline as drawn"."""
    if fit["how"] == "outline":
        return "sink outline as drawn"
    rev = fit.get("reveal") or fit.get("over") or tc.REVEAL          # the usual 1/8" when no sink line is drawn
    return f"{tc.inch(rev)} reveal · " + (fit.get("said") or "lip not given")


def crossed_cutouts(res) -> list:
    """The drawn cut-outs the templater said not to cut (Task 46: res["do_not_cut"], their ids as in the facts, p1c3), as
    polygons."""
    ids = set(res.get("do_not_cut") or [])
    out = []
    if not ids:
        return out
    for k, p in enumerate(res.get("wholes") or res["pieces"], 1):
        for j, loop in enumerate(tc.cutout_loops(res["data"], p), 1):
            if f"p{k}c{j}" in ids and not loop[3].is_empty:
                out.append(loop[3])
    return out


def among(at, places):
    """The one of these places that this one is, or None. In a photo with its empty bands shortened (closer.py) both have moved, and their last digits
    differ: compared to the last one, whole pieces had pins without their words (until Task 85)."""
    return next((q for q in places if q is not None and at is not None and math.dist(at, q) < 1e-6), None)


def survey_at(r):
    """Where a sink of the survey is: the middle of its fit's frame, else of its cabinet box, else of the sink."""
    if r.get("fit") and r["fit"].get("_frame"):
        fr = r["fit"]["_frame"]
        return (fr["rt"][0] * (fr["c0"] + fr["c1"]) / 2 + fr["n_in"][0] * fr["tm"],
                fr["rt"][1] * (fr["c0"] + fr["c1"]) / 2 + fr["n_in"][1] * fr["tm"])
    for key in ("cabinet", "sink"):
        if r.get(key) and r[key].get("poly") is not None:
            return r[key]["poly"].centroid.coords[0]
    return None


def spread(n, step, most=0.5):
    """0, +step, -step, +2 step ...: n of them, none further than `most`."""
    out = [0.0]
    for i in range(1, n):
        out += [v for v in (i * step, -i * step) if abs(v) <= most + 1e-9]
    return out


class Edge:
    """An edge of a piece as a line, for places along it."""

    def __init__(self, sd):
        self.pts, self.out = sd.path(), sd.normal
        self.far = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.far.append(self.far[-1] + math.dist(a, b))
        self.length = self.far[-1]

    def point(self, s):
        """The point this far along it."""
        s = min(max(s, 0.0), self.length)
        k = min(max(bisect.bisect_right(self.far, s), 1), len(self.pts) - 1)
        a, b, step = self.pts[k - 1], self.pts[k], self.far[k] - self.far[k - 1]
        t = (s - self.far[k - 1]) / step if step else 0.0
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t

    def at(self, f):
        """(the point at this share of its length, the way out of the stone there)."""
        s = f * self.length
        a, b = self.point(s - 0.2), self.point(s + 0.2)
        t = unit((b[0] - a[0], b[1] - a[1]))
        n = (-t[1], t[0])
        side = tc.dot(n, self.out)
        return self.point(s), n if side > 0 else neg(n) if side < 0 else self.out


# ----------------------------------------------------------------------------
# the plan of one picture
# ----------------------------------------------------------------------------
class Plan:
    """The marks of one drawing on a canvas. marked: [(F number, finding)] that get a pin; labels: {F number: 'A1'}. photo: an area's big photo
    in the email (Task 79): a value inside a sink stands on it where it has room, else every one is on it. tight: a photo too full for all of
    it: the rings as small as they may be, and a radius of USUAL_RADII, too, only where it has room. A zoomed photo: segs, the ids of the
    lines it draws, and window (x0, x1, y0, y1)."""

    def __init__(self, cv, res, sty=EMAIL, marked=(), labels=None, photo=False, tight=False, segs=None, window=None):
        self.cv, self.res, self.sty, self.data = cv, res, sty, res["data"]
        self.k, self.pt = sty["k"], cv.pt
        self.pieces, self.loose = list(res["pieces"]), list(self.data.get("loose", []))
        self.segs, self.labels, self.window = segs, labels or {}, window
        self.marked = [(i, f) for i, f in marked if f.at is not None]
        self.photo, self.tight = photo, tight
        self.holes = {id(p): [lp["poly"] for lp in p.inner_loops] for p in self.pieces}      # what is cut out of each piece
        for r in res["survey"]:                          # a sink of the shop's library: its outline is its cut-out, no closed loop of the piece
            sink, holes = r.get("sink"), self.holes.get(id(r["piece"]))
            if sink and sink["source"] == "library" and holes is not None and not any(h.intersects(sink["poly"]) for h in holes):
                holes.append(sink["poly"])
        self.calm = [(c["rule"], c["at"]) for c in res.get("calm") or []]     # Task 75: findings the AI review lowered to a note: no
        self.rings, self.dashes, self.lines, self.words, self.at_ring = [], {}, {}, {}, {}      # red ring, no "!", no amber number for them
        self.crossed = crossed_cutouts(res)
        self.edges = {}

    def calmed(self, rule, at):
        return any(rule == r and math.dist(at, q) < 1e-6 for r, q in self.calm)

    def moot(self, at):
        """Whether a place is in a cut-out that is not to be cut: no size, setback, radius or polish of it is written."""
        return any(c.buffer(0.1).contains(Point(at)) for c in self.crossed)

    def here(self, at):
        w = self.window
        return w is None or at is None or (w[0] <= at[0] <= w[1] and w[2] <= at[1] <= w[3])

    def drawn(self, s):
        return self.segs is None or id(s) in self.segs

    def every_hole(self):
        return [h for holes in self.holes.values() for h in holes]

    def build(self):
        """Every line and mark, then every pin and text with the spots it may take. The canvas settles them."""
        self.ground()
        self.corner_rings()
        self.do_not_cut()
        self.install_gaps()
        self.beside_pins()
        self.unchecked()
        self.openings()
        self.drawn_black()
        self.sinks()
        self.setbacks()
        self.centers()
        self.overhangs()
        self.ranges()
        self.waterfalls()
        self.returns()
        self.full_height()
        self.outlet_ends()
        self.flats()
        self.names()
        self.miters()
        self.miter_rooms()
        self.cutout_names()
        self.radii()
        self.pins()
        return self

    # ---- the drawing
    def ground(self, fade=1.0):
        """The template as drawn, calm: the stone, the cut-outs, the finish colours, the black and blue linework thin."""
        cv, res, lw, thin = self.cv, self.res, self.sty["lw"], self.sty["thin"]
        holes = self.every_hole()
        for p in self.pieces:
            cv.area(p.poly.exterior.coords, STONE)
            cv.outlines.append(p.poly.exterior)
        for h in holes:
            cv.area(h.exterior.coords, "white", z=0.5, part="cut")
        cv.cuts += holes
        cv.stones += [(p.poly.buffer(-0.02), id(p)) for p in self.pieces] + [(o["poly"].buffer(-0.02), id(o)) for o in self.loose]
        inside = unary_union(holes) if holes else None
        loose = {s.handle for o in self.data.get("loose", []) for s in o["segs"]}
        seams = {sm["seg"].handle for sm in res.get("seams", [])}
        walls = {s.handle for p in res.get("pieces", []) for s in p.wall_lines} | {s.handle for g in res.get("gaps", []) for s in g.get("far") or []}
        edges = [(sd.line, sd, p) for p in res.get("pieces", []) for sd in p.sides if sd.color in tc.OUTLINE_COLORS]
        sep = (lw / 2 + thin / 2 + BLACK_SEP_PT) * self.pt
        for s in self.data["segs"]:
            if s.layer in tc.ANNOTATION_LAYERS or not self.drawn(s):
                continue
            pts = seg_xy(s)
            if s.handle in loose:                    # a black outline that is not a piece (R0): grey
                cv.line(pts, LOOSE, thin * 1.5, alpha=fade)
            elif s.handle in seams:                  # a seam (Task 71): not an edge, dashed
                cv.line(pts, colour(s.color), lw * 0.85, z=3, dash=(2.0, 1.3), alpha=fade)
            elif s.color in tc.OUTLINE_COLORS or s.color.startswith("colour#"):
                cv.line(pts, colour(s.color), lw, z=3, alpha=fade)
            else:
                if s.color == "black" and s.layer == tc.OUTLINE_LAYER and s.kind in ("LINE", "ARC"):
                    dx, dy = black_shift(s, edges, sep)      # Task 45: the wall line beside a red edge stays in sight
                    pts = [(x + dx, y + dy) for x, y in pts]
                whole = LineString(pts)
                rest = whole.difference(inside) if inside is not None and whole.intersects(inside) else whole
                for part in getattr(rest, "geoms", [rest]):          # none of them in a cut-out
                    if part.geom_type == "LineString" and part.length > 0.2:
                        cv.line(part.coords, SOFT if s.color == "black" and s.handle not in walls else colour(s.color), thin, alpha=fade)
        if any(p.wall_lines for p in self.pieces):
            cv.kinds.add("wall")
        if self.loose:
            cv.kinds |= {"tall" if o.get("tall") else "loose" for o in self.loose}
        if res.get("seams"):
            cv.kinds.add("seam")

    def do_not_cut(self):
        """Task 46: a drawn cut-out the templater said not to cut: a red cross and its words, nothing else about it but its finding's number.
        The words stand in it when that leaves the cross in sight, else over or under it, along it, or further out with a thin line: they
        always find a spot. The cross gives way to whatever stands in the cut-out."""
        cv, fs, words = self.cv, self.sty["name"], [f"do not cut ({tc.TEMPLATER})", f"do not cut\n({tc.TEMPLATER})", f"do not\ncut ({tc.TEMPLATER})"]
        rings, holes = [Point(c).buffer(r + 2 * self.pt) for _, c, r, _ in self.rings], self.every_hole()
        for n, poly in enumerate(self.crossed):
            b, others = poly.bounds, unary_union([h for h in holes if not h.equals(poly)])
            cv.cross(b, SEV["CRITICAL"], 2.0 * self.k, f"cross{n}", rings)

            def spots(_, w, h, gap, b=b, poly=poly, others=others):
                inside = self.in_shape(poly, w, h, gap) if w < 0.8 * (b[2] - b[0]) and h < 0.5 * (b[3] - b[1]) else []
                along = [Spot(x, y, cost=1.0) for x in (b[0] + w / 2, b[2] - w / 2) for y in (b[3] + gap + h / 2, b[1] - gap - h / 2)]
                return inside + [dearer(q, 2.0) for q in self.round_box(b, w, h, gap) + along
                                 if not others.intersects(shapely.box(q.x - w / 2, q.y - h / 2, q.x + w / 2, q.y + h / 2))]

            cv.text(words, spots, fs, SEV["CRITICAL"], order=5, in_cut=True, home=self.top_at(poly),
                    more=lambda poly=poly: self.leads_round(poly, words, fs))

    def top_at(self, poly):
        """The piece a cut-out or a box is in (its id)."""
        c = poly.representative_point()
        return next((id(p) for p in self.pieces if p.poly.buffer(0.05).contains(c)), None)

    def corner_rings(self):
        """A ring at every corner with no radius where one is needed (R6), in the color of its finding and with "no radius" beside it (the shop,
        2026-12-24: "it should laso mention that there is no radius"), another where the polish starts at the end of a wall (R5). Two near each
        other are drawn smaller, so that they don't cross; two very near ones as one ring round both. An edge that has a pin of its own is not
        swallowed by a ring."""
        res, out = self.res, []
        for c in res["corners"]:
            if c["verdict"] == "flag" and not self.calmed("R6", c["at"]):
                sev = next((f.severity for _, f in self.marked if f.rule == "R6" and math.dist(f.at, c["at"]) < 1e-6), "WARNING")
                out.append([c["at"], "ring", SEV[sev], 2.4])
        for r in res["returns"]:
            out.append([r["point"], "black", SEV["WARNING"], 2.4] if r["black"] else [r["point"], "polish", POLISH, 2.4])
        bits = {f.at: f for f in self.black_bits()}  # the shop, 2026-12-26: a pin "right on that corners so we can[not] really see anything"
        out += [[at, "bit", SEV[f.severity], 2.4] for at, f in bits.items()]
        least, groups = RING_MIN * self.pt, []
        for ring in out:
            near = next((g for g in groups if any(math.dist(q[0], ring[0]) < 2 * least + 4 * self.pt for q in g)), None)
            near.append(ring) if near else groups.append([ring])
        at = [(sum(q[0][0] for q in g) / len(g), sum(q[0][1] for q in g) / len(g)) for g in groups]
        size = [least + max(math.dist(q[0], c) for q in g) if len(g) > 1 else least if self.tight else RING_PT[g[0][1]] * self.k * self.pt
                for g, c in zip(groups, at)]
        for i, g in enumerate(groups):               # a corner with no radius and a black bit in it: one ring round both, as big as each alone
            if len(g) > 1 and not self.tight and any(q[1] == "bit" for q in g):
                size[i] = max(size[i], RING_PT["bit"] * self.k * self.pt)
        mine = {q[0] for q in out}
        for i, g in enumerate(groups):
            for _, f in self.marked if len(g) == 1 else []:
                if f.at not in mine and math.dist(f.at, at[i]) > least:      # a wall's dashes are longer than its pin; one in it: beside it
                    room = 2.0 if (f.email or {}).get("asks") != "gap" else 4.0 + 0.5 * DASH_MIN * self.k
                    size[i] = min(size[i], max(math.dist(f.at, at[i]) - room * self.pt, least))
            for far in (h.distance(Point(at[i])) for h in self.every_hole() if len(g) == 1):
                if far > least:                      # an outlet, or another cut-out it is not about: the ring stays off its line (Task 86)
                    size[i] = min(size[i], max(far - (0.5 * g[0][3] * self.k + 0.5 * self.sty["lw"] + CLEAR_PT) * self.pt, least))
            for j in range(i):
                d = math.dist(at[i], at[j]) - 4 * self.pt
                if d < size[i] + size[j]:
                    size[i], size[j] = (min(size[i], d / 2), min(size[j], d / 2)) if min(size[i], size[j]) > d / 2 else \
                        (min(size[i], d - size[j]), size[j]) if size[i] > size[j] else (size[i], min(size[j], d - size[i]))
        for n, (g, c, r) in enumerate(zip(groups, at, size)):
            _, kind, col, lw = g[0]
            self.cv.ring(c, r, col, lw * self.k, f"ring{n}")
            self.cv.kinds.add(kind)
            if any(q[1] == "ring" for q in g) and not self.moot(c):
                self.no_radius(c, r, col, f"ring{n}")
            for q in g:
                if q[1] == "bit":
                    self.beside_ring(c, r, bits[q[0]], q[2], f"ring{n}")
            self.rings += [(q[0], c, r, f"ring{n}") for q in g]

    def black_bits(self):
        """The findings on a short bit of the outline, those with a pin: one drawn black (R0), a red one past the upper cabinet (R5, `tc.bare_tops`)."""
        short = [tc.path_middle(path) for path in self.data.get("bridged", []) if path and sum(s.length for s in path) < BIT_MOST]
        return [f for _, f in self.marked if f.beside and (f.rule == "R0" and among(f.at, short) is not None or (f.email or {}).get("asks") == "bare")]

    def beside_ring(self, c, r, f, col, key):
        """What a ring is about, in words right beside it (Finding.beside), off the stone first."""
        forms = f.beside
        p = min(self.pieces, key=lambda q: q.poly.distance(Point(c)))
        mid = p.poly.representative_point().coords[0]
        out = unit((c[0] - mid[0], c[1] - mid[1])) if math.dist(c, mid) > 1e-6 else (0.0, 1.0)
        fs, stone = self.sty["ask"], p.poly

        def spots(_, w, h, gap):
            got = self.near_spots(c, w, h, gap, out, TURNS + BETWEEN, 6, r + 1.5 * self.pt)
            on = [stone.intersects(box(s.x - w / 2, s.y - h / 2, s.x + w / 2, s.y + h / 2)) for s in got]
            return [dearer(s, 1.5 * o) for s, o in zip(got, on)]
        self.at_ring[f.rule, c] = self.cv.text(list(forms), spots, fs, col, order=13, worth=BIT_WORDS, tag=("bit", c), own=frozenset([key]), home=id(p),
                                             more=lambda: [q for k, words in enumerate(forms) for q in self.leads(c, words, fs, out, r, form=k)])

    def no_radius(self, c, r, col, key):
        """"no radius" right at a corner's ring (c, r): off the stone; at a cut-out's corner in the opening or on the stone beside it, outside the piece,
        where a wall's words and the setbacks stand, only when all else is full. An outline's corner with no room off the stone has it on the stone."""
        p = min(self.pieces, key=lambda q: q.poly.distance(Point(c)))
        hole = next((h for h in self.holes[id(p)] if h.exterior.distance(Point(c)) <= r), None)
        mid = (p.poly if hole is None else hole).representative_point().coords[0]
        way = unit((mid[0] - c[0], mid[1] - c[1])) if math.dist(c, mid) > 1e-6 else (0.0, -1.0)       # into the opening, or into the stone
        stone, forms, fs = p.poly.difference(unary_union(self.holes[id(p)])), ["no radius", "no\nradius"], self.sty["ask"]

        whole = Polygon(p.poly.exterior)

        def spots(w, h, gap, way, turns=TURNS):
            got = self.near_spots(c, w, h, gap, way, turns, 6, r + 1.5 * self.pt)
            if hole is not None:
                inside = {id(s) for s in within(whole, got, w, h)}
                for s in got:
                    if id(s) not in inside:
                        s.cost, s.how = s.cost + 2 * ON_STONE, "out"
            return got

        def more():                                  # no room there: between the usual turns, and at an outline's corner on the stone
            out = []
            for n, words in enumerate(forms):
                w, h, gap = *self.cv.size(words, fs), self.cv.gap_for(fs)
                got = spots(w, h, gap, way if hole is not None else neg(way), BETWEEN)
                for s in within(stone, spots(w, h, gap, way), w, h) if hole is None else []:
                    s.how, s.cost = "on", ON_STONE + s.cost / 4
                    got.append(s)
                for s in got:
                    s.form = n
                out += got
            return out
        self.at_ring["R6", c] = self.cv.text(forms, lambda _, w, h, gap: spots(w, h, gap, way if hole is not None else neg(way)), fs, col, order=11,
                                             tag=("noradius", c), own=frozenset([key]), home=id(p), in_cut=hole is not None,
                                             keep_off=None if hole is not None else stone, more=more)

    def ring_at(self, at):
        """(centre, radius, key) of the ring that marks a place; (the place, 0, None) with none."""
        return next(((c, r, key) for q, c, r, key in self.rings if math.dist(q, at) < 1e-6), (at, 0.0, None))

    # ---- the installation gap (R4)
    def install_gaps(self):
        """Every wall shows it: its number right at the wall, grey, or orange with "!" when it is no installation gap of 1/16" to
        1/8"; with no black line, orange dashes where that line would be, trimmed where another edge or a ring begins."""
        cv, sty, asked = self.cv, self.sty, [f.at for _, f in self.marked if (f.email or {}).get("asks") == "gap"]
        every = [(g["piece"], one) for g in self.res.get("gaps", []) for one in g.get("parts") or [g]]      # another one on each side of a seam
        for p, g in sorted(every, key=lambda t: -t[1]["side"].length):
            sd = g["side"]
            if g.get("step"):
                continue
            if g.get("gap"):
                fine = g.get("fine") or (g["gap"][1] if g["gap"][1] >= tc.NO_GAP and self.calmed("R4", sd.middle) else None)
                size = tc.inch(g["gap"][1]) if g.get("far") else tc.gap_text(g["gap"][1])      # as its finding has it: a wall further out to 1/16"
                words = tc.gap_text(fine) if fine else "none !" if g["gap"][1] < tc.NO_GAP else f"{size} !"
                cv.kinds.add("gap")
                ring = next(((c, r) for _, c, r, _ in self.rings if math.dist(c, sd.middle) < r), None)      # a short wall in a ring: beside it
                step = fine and tc.short_wall(sd.length) and any(o["piece"] is p and not tc.short_wall(o["side"].length) for o in self.res["gaps"])
                cv.text(words, lambda _, w, h, gap, sd=sd, ring=ring: self.near_spots(ring[0], w, h, gap, sd.normal, start=ring[1] + 2 * self.pt) if ring
                        else self.by_wall(sd, w, h, gap), sty["gap"], GREY if fine else SEV["WARNING"], order=30, worth=HELPS if step else MUST, home=id(p),
                        tag=("gap", sd, words),      # a step under 6" beside a longer wall: where there is room
                        more=None if ring or step else lambda sd=sd, words=words: self.leads(sd.middle, words, sty["gap"], sd.normal))
                continue
            mine = [o for o in self.res["gaps"] if o["piece"] is p and not o.get("gap") and not o.get("step")]
            mine = [o for o in mine if not tc.short_wall(o["length"])] or [max(mine, key=lambda o: o["length"])]      # those that are asked about
            if self.calmed("R4", sd.middle) or all(self.calmed("R4", o["side"].middle) for o in mine):
                continue                             # the review took the question back: the templater's note says it
            line = self.dashed(p, sd)
            for n, part in enumerate(line):
                cv.line(part.coords, SEV["WARNING"], 1.5 * self.k, z=4, dash=(3.0, 2.0), key=f"dash{id(sd)}")
            if line:
                self.dashes[id(sd)] = shapely.MultiLineString(line)
                cv.kinds.add("asked")
            else:
                cv.hidden += 1                       # a ring covers all of it: another plan, with smaller rings, may show it
            at = among(sd.middle, asked)
            if at is not None:
                self.words[at] = cv.text(["installation gap ?", "installation\ngap ?"], lambda words, w, h, gap, sd=sd: self.by_pin(
                    sd, w, h, gap, "\n" in words), sty["ask"], SEV["WARNING"], order=60, worth=SAYS, home=id(p), tag=("ask", sd))

    def beside_pins(self):
        """What the pin on an edge is about, right beside it (Finding.beside): a cabinet in the way of a miter, or further out with a thin line; a
        wall that is not straight. The wall's words stand where there is room: no other text goes for them. A bit drawn black has its words at its ring."""
        ringed = {id(f) for f in self.black_bits()}
        for _, f in self.marked:
            p, sd = next(((q, s) for q in self.pieces for s in q.sides if math.dist(s.middle, f.at) < 1e-6), (None, None))
            if sd is not None and f.beside and id(f) not in ringed:
                firm = f.rule == "R10"               # a wall's words choose before the question on a gap, which often stands at several walls
                far = lambda f=f, sd=sd: [q for k, words in enumerate(f.beside) for q in self.leads(                                    # noqa: E731
                    sd.middle, words, self.sty["ask"], sd.normal, self.sty["pin"] * self.pt, form=k)]
                self.words[(f.rule, f.at)] = self.cv.text(
                    list(f.beside), lambda said, w, h, gap, sd=sd: self.by_pin(sd, w, h, gap, said.count("\n")), self.sty["ask"], SEV[f.severity],
                    order=59, worth=WANTED if firm else WANTED / 2, meek=not firm, home=id(p), tag=("ask", sd, f.rule), more=far if firm else None)

    def dashed(self, p, sd):
        """The missing black line of a wall: along it, DASH_PT outside, stopping short of the next edge and of every ring."""
        d = DASH_PT * self.k * self.pt
        got = [sd.line.offset_curve(v) for v in (d, -d)]
        got = [g for g in got if not g.is_empty]
        if not got:
            return []
        line = max(got, key=lambda g: tc.dot((g.centroid.x - sd.line.centroid.x, g.centroid.y - sd.line.centroid.y), sd.normal))
        stop = [o.line.buffer(d + 2 * self.pt, cap_style="flat") for o in p.sides if o is not sd]
        stop += [Point(c).buffer(r + 3 * self.pt) for _, c, r, _ in self.rings]
        line = line.difference(unary_union(stop))
        parts = sorted((g for g in getattr(line, "geoms", [line]) if g.geom_type == "LineString"), key=lambda g: -g.length)
        long = [g for g in parts if g.length > DASH_MIN * self.k * self.pt]
        return long or [g for g in parts[:1] if g.length > DASH_LEAST * self.k * self.pt]      # a short wall with a ring at its end: what is left of it

    def by_wall(self, sd, w, h, gap):
        """Spots right at an edge, outside it: level where the wall reads level or stands straight up, else along it; then inside."""
        way = upright(sd.direction)
        slant = way not in (0.0, 90.0)
        out = []
        for dt in spread(9, 0.055, 0.45):
            q, n = self.normal_at(sd, 0.5 + dt)
            for step in range(9):
                d = gap + (1.5 + 3.0 * step) * self.pt
                far = abs(dt) * 3 + step * 0.12
                if not slant:
                    out.append(Spot(*off(q, n, w, h, d), cost=far))
                if way:
                    out.append(Spot(q[0] + n[0] * (d + h / 2), q[1] + n[1] * (d + h / 2), way, cost=far + (0.0 if slant else 0.6)))
                if step < 4:
                    out.append(Spot(*off(q, neg(n), w, h, d), cost=far + 1.6))
                    if way:
                        out.append(Spot(q[0] - n[0] * (d + h / 2), q[1] - n[1] * (d + h / 2), way, cost=far + 1.9))
        return out

    def normal_at(self, sd, f):
        """(the point at this share of an edge's length, the way out of the stone there)."""
        if id(sd) not in self.edges:
            self.edges[id(sd)] = Edge(sd)
        return self.edges[id(sd)].at(f)

    def by_pin(self, sd, w, h, gap, two):
        """Spots for the words beside a pin on an edge, wherever along the edge it is: level, right or left of it, outside the dashes, a little further
        out where the wall is not straight, then inside the stone; at a range, whose three sizes keep the pins beside its opening, also right over or
        under it; along a wall that stands up, no further than its end. two: how many more lines than one they have, each costs a little."""
        rad, half, out, at_range = self.sty["pin"] * self.pt, 0.5 * DASH_PT * self.k * self.pt, [], self.openings_of_ranges().distance(sd.line) < 4.0
        flat, L = abs(sd.normal[1]) >= abs(sd.normal[0]), sd.length
        for dt in spread(24, 0.02 if L > 12 * rad else 0.05, max(0.0, 0.5 - 1.25 * rad / L)):
            q, n = self.normal_at(sd, 0.5 + dt)
            for way, d in ((1, 2 * half + gap + 1.6 * self.pt), (-1, gap + 1.6 * self.pt)):
                cost = 0.6 * two + (0.0 if way > 0 else 0.3)
                side = rad + gap + 1.6 * self.pt + (half if way > 0 else -half)
                if flat:
                    out += [Spot(q[0] + s * (rad + gap + 2 * self.pt + w / 2), q[1] + way * n[1] * (d + up * self.pt + h / 2), cost=cost + 0.03 * up)
                            for up in OFF_WALL for s in (-1, 1)]
                    if way > 0 and at_range:
                        out += [Spot(q[0] + s * 0.3 * w, q[1] + n[1] * (side + h / 2), cost=cost + 0.5 + 0.2 * abs(s)) for s in (0, -1, 1)]
                else:
                    out += [Spot(q[0] + way * n[0] * (side + w / 2), q[1] + v * rad, cost=cost + 0.2 * abs(v)) for v in (0, 0.7, -0.7)]
                    if not two:
                        out += [Spot(q[0] + way * n[0] * (d + up * self.pt + h / 2), q[1] + s * (rad + gap + 2 * self.pt + w / 2), 90.0, cost=cost + 0.5 + 0.03 * up)
                                for up in OFF_WALL for s in (-1, 1) if abs(dt + s * (rad + gap + 0.85 * w) / L) <= 0.5]
        return out

    def leads(self, at, words, fs, toward=None, start=0.0, pill=None, form=0, base=5.0, wide=180):
        """Spots further out, with a thin line back to the place (Canvas.lead_spots)."""
        w, h = self.cv.size(words, fs, "semibold", pill)
        return self.cv.lead_spots(at, w, h, self.cv.gap_for(fs), toward, start, form, base, wide)

    def leads_round(self, poly, forms, fs, start=0.0):
        """The same for the wordings of a cut-out: the lines start at the middle of its sides, or nearer its corners where the middle is full of
        arrows (a sink off the middle of its cabinet, Task 80); none runs through a cut-out. start: as for `leads`."""
        (x0, y0, x1, y1), out = poly.bounds, []
        for share, base in ((0.5, 5.0), (0.25, 6.0), (0.75, 6.0)):
            x, y = x0 + share * (x1 - x0), y0 + share * (y1 - y0)
            up, over = (LineString(ln).intersection(poly).bounds for ln in (((x, y0), (x, y1)), ((x0, y), (x1, y))))     # on a round one's own line
            for at, v in ((up[:2], (0, -1)), (up[2:], (0, 1)), (over[:2], (-1, 0)), (over[2:], (1, 0))):
                out += [q for k, words in enumerate(forms) for q in self.leads(at, words, fs, v, start, form=k, base=base, wide=90)]
        through = shapely.intersects(lines_of(out), unary_union([poly, *self.every_hole()]).buffer(-0.5 * self.pt))
        return [q for q, cut in zip(out, through) if not cut]

    def round_box(self, b, w, h, gap, away=2.0):
        """Spots round a shape's box: over it, under it, beside it."""
        cx, cy, d, out = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, gap + away * self.pt, []
        for s in spread(5, 0.12, 0.45):
            dx, dy, cost = s * (b[2] - b[0]), s * (b[3] - b[1]), abs(s) * 2
            out += [Spot(cx + dx, b[3] + d + h / 2, cost=cost), Spot(cx + dx, b[1] - d - h / 2, cost=cost + 0.1),
                    Spot(b[2] + d + w / 2, cy + dy, cost=cost + 0.2), Spot(b[0] - d - w / 2, cy + dy, cost=cost + 0.3)]
        return out

    def in_shape(self, poly, w, h, gap, cost=0.0, n=9):
        """Spots inside a shape, its middle first."""
        b = poly.bounds
        x0, x1, y0, y1 = b[0] + w / 2 + gap, b[2] - w / 2 - gap, b[1] + h / 2 + gap, b[3] - h / 2 - gap
        if x1 < x0 or y1 < y0:
            return []
        c = poly.representative_point() if not poly.contains(poly.centroid) else poly.centroid
        cx, cy = min(max(c.x, x0), x1), min(max(c.y, y0), y1)
        xs = [cx] + [x0 + (x1 - x0) * i / (n - 1) for i in range(n)] if x1 - x0 > self.pt else [cx]
        ys = [cy] + [y0 + (y1 - y0) * i / (n - 1) for i in range(n)] if y1 - y0 > self.pt else [cy]
        size = max(b[2] - b[0], b[3] - b[1])
        return [Spot(x, y, cost=cost + 2 * math.dist((x, y), (cx, cy)) / size) for x in xs for y in ys]

    # ---- the overhang (R1)
    def overhangs(self):
        """The overhang of every edge past its cabinet line: its number in a pill with a short tick across it; over 8" on its own arrow;
        an island's sides like every other. A raised bar, a bar, a bench, a shelf and a strip need no cabinet line; where one is missing it says so, in
        red or, when it is only asked about (Task 84), in orange."""
        res, sty, asked = self.res, self.sty, {}
        for r in res["rows"]:                                # a question on several edges of a top stands at the first of them
            asked.setdefault((id(r["piece"]), r.get("verdict")), r["side"].middle)
        bigs = {id(b["side"]): b for b in res.get("bigs", [])}
        pinned = [f.at for _, f in self.marked]
        every = [(r["piece"], one) for r in res["rows"] for one in r.get("parts") or [r]]      # another one on each side of a seam
        for p, r in sorted(every, key=lambda t: -t[1]["side"].length):
            sd = r["side"]
            verdict, m = r.get("verdict"), sd.middle
            off_std = verdict in OFF_VERDICTS and not self.calmed("R1", m)
            if id(sd) in bigs:
                b = bigs[id(sd)]
                self.overhang(p, sd, b["mean"], b["short"], off_std, kind="big", big="seating" if b["verdict"] == "seating" else "overhang")
                continue
            if verdict == "round a wall":                    # flush with a wall that ends here (R1): its thickness is no overhang
                continue
            if verdict == "overhang end":                    # the end of a front's overhang (R1): fine
                self.beside_edge(p, sd, "end of overhang", OK, sty["small"], HELPS)
                continue
            none = not tc.on_cabinet(r)
            for st in r.get("steps", []):                    # the cabinet line drops (or steps back) along part of it
                words = f"{'drops' if st['drops'] else 'steps back'} to {tc.inch(st['mean'])}"
                self.cv.text(words, lambda _, w, h, gap, at=st["at"], n=sd.normal: self.near_spots(at, w, h, gap, n), sty["small"], OK, order=45,
                             worth=WANTED, home=id(p))
            for dw in r.get("dws", []):                      # the dishwasher's line (R1, the shop, 2026-12-11): "DW"
                n = inward(sd)
                at = (dw["at"][0] + n[0] * dw["cab"], dw["at"][1] + n[1] * dw["cab"])
                self.cv.text("DW", lambda _, w, h, gap, at=at, n=n: self.near_spots(at, w, h, gap, n, turns=(0,), steps=6), sty["name"], TEXT, order=46,
                             worth=WANTED / 2, home=id(p), kind="dw")
            if none:
                if verdict != "raised bar" and not str(verdict).endswith(", no cabinet line") and not self.calmed("R1", asked.get((id(p), verdict), m)):
                    self.beside_edge(p, sd, "no cabinet line", SEV["WARNING" if verdict == "cabinet line not drawn" else "CRITICAL"], sty["ask"],
                                     HELPS if among(m, pinned) is not None else WANTED / 2)
                continue
            lo, hi = r["cab"][1], r["cab"][2]
            mid, outlined = (lo + hi) / 2, tc.side_outlined(r)
            words = tc.inch(r["cab"][0]) if off_std else tc.overhang_shown(r)      # off its standard: the number its note says
            if tc.is_island(p) and mid >= tc.SEATING_MIN:
                self.overhang(p, sd, mid, words, False, kind="big", big="seating")
            else:
                self.overhang(p, sd, mid, words, off_std, kind="off" if off_std else "bar" if verdict == "raised bar" else "overhang", outlined=outlined)

    def overhang(self, p, sd, depth, words, off_std, kind, outlined=False, big="", start=0.5, still=False):
        """One overhang: a tick (an arrow where there is room for its heads) from the edge to the cabinet line, its pill just outside the
        edge, else just inside the cabinet line; a big one's on its arrow, with what it is ("seating"). Along the edge from its
        middle, or from `start` (a share of its length); the last resort: further out, the line drawn on to the pill. still: the tick stays at
        `start`, and only its pill moves along the edge, never off the tick, as long as there is room for that."""
        cv, sty = self.cv, self.sty
        forms = [f"{words} {big}", f"{words}\n{big}"] if big else [words]
        short = sd.length < SHORT_EDGE and not off_std
        col, line = (OFF, OFF_LINE) if off_std else (OK, OK_LINE)
        how = "arrow" if big or depth * cv.ppu >= ARROW_PT else "tick"
        way = inward(sd)

        def ends(dt):
            q, n = self.normal_at(sd, min(max(start + dt, 0.025), 0.975))
            n = neg(n)
            return q, n, (q[0] + n[0] * depth, q[1] + n[1] * depth)

        def beside(said, w, h, gap):                 # the pill moved along the edge, the tick where it is
            (q, n, t), out = ends(0.0), []
            half = 0.5 * (abs(n[1]) * w + abs(n[0]) * h)
            for k in spread(8, 0.12, 0.96):
                a = (-n[1] * half * k, n[0] * half * k)
                for step in (0, 6, 12):
                    for at, way, dear in ((q, neg(n), 0.0), (t, n, 0.5)):
                        out.append(Spot(*off((at[0] + a[0], at[1] + a[1]), way, w, h, gap + (2.4 + step) * self.pt), wire=(q, t), how=how,
                                        cost=0.5 * abs(k) + dear + step / 15 + 0.4 * ("\n" in said)))
            return out

        def spots(said, w, h, gap):
            out = beside(said, w, h, gap) if still else []
            for dt in spread(20, 0.025, 0.475):
                q, n, t = ends(dt)
                wire, cost = (q, t), abs(dt) * 2.5 + 0.4 * ("\n" in said) + 2.0 * still
                across = abs(n[0]) * w + abs(n[1]) * h
                if big and across <= depth - 40 * self.pt:
                    out.append(Spot((q[0] + t[0]) / 2, (q[1] + t[1]) / 2, cost=cost, wire=wire, how=how))
                for step in (0, 6, 12):
                    d = gap + (2.4 + step) * self.pt
                    out.append(Spot(*off(q, neg(n), w, h, d), cost=cost + 0.6 * bool(big) + step / 15, wire=wire, how=how))
                    out.append(Spot(*off(t, n, w, h, d), cost=cost + (0.5 if big else 1.0) + step / 15, wire=wire, how=how))
            return out

        def more():
            w, h = cv.size(forms[0], sty["num"], "semibold", True)
            out = []
            for dt in (0.0, 0.2, -0.2, 0.4, -0.4):
                q, n, t = ends(dt)
                for s in cv.lead_spots(q, w, h, cv.gap_for(sty["num"]), neg(n)):
                    s.wire, s.cost = (t, q, s.wire[-1]), s.cost + abs(dt)
                    out.append(s)
            return out
        cv.text(forms, spots, sty["num"], col, pill=True, order=20, worth=HELPS if short else MUST, home=id(p), kind=kind, ring=OK_LINE if outlined else None,
                line=line, lw=1.3 * self.k, more=None if short else more, tag=("overhang", sd, way))

    def beside_edge(self, p, sd, words, col, fs, worth, order=62):
        """A few words at an edge: beside its pin, right at it, or along it; left out where there is no room."""
        self.cv.text(words, lambda _, w, h, gap: self.by_wall(sd, w, h, gap) + self.by_pin(sd, w, h, gap, False), fs, col, order=order, worth=worth, home=id(p),
                     tag=("words", sd))

    def near_spots(self, at, w, h, gap, toward, turns=TURNS, steps=4, start=0.0):
        """Spots right at a point, `toward` first."""
        out = []
        for step in range(steps):
            for a in turns:
                out.append(Spot(*off(at, turn(toward, a), w, h, start + gap + (1.5 + 4 * step) * self.pt), cost=abs(a) / 90 + step * 0.4))
        return out

    # ---- the range opening (R7)
    def ranges(self):
        """The opening between two tops, measured at the front, in the middle and at the rear (the shop, 2026-12-26: "should be measure in 3 spots"): an
        arrow with its size at each, the middle one also with the range it is for, where that fits. That one may lie over all three arrows (a range between two
        tops one above the other), but no thin line crosses another arrow."""
        cv = self.cv
        for n, r in enumerate(self.res.get("ranges", [])):
            cv.kinds.add("range")
            sizes, keys = [tc.inch(v) for v in r["values"]], frozenset(f"range{n}.{j}" for j in range(3))
            wide, alike = f"{r['width']}\" range", len(set(sizes)) == 1
            said = [wide, wide.replace(" ", "\n")] if sizes[1] == f"{r['width']}\"" else [f"{sizes[1]} · {wide}", f"{sizes[1]}\n{wide}"]
            arrows, said, fonts = self.three_numbers(r["arrows"], sizes, said + [sizes[1]])
            for j, ((a, b), size, fs) in enumerate(zip(arrows, sizes, fonts)):
                key, forms = f"range{n}.{j}", said if j == 1 else [size]
                cv.arrow(a, b, RNG, 1.6 * self.k, key, head=11)
                self.lines[key] = LineString([a, b])

                def further(a=a, b=b, size=size, fs=fs, form=forms.index(size), others=MultiLineString([q for k, q in enumerate(arrows) if k != j])):
                    way = unit((b[0] - a[0], b[1] - a[1]))   # from its middle; else from its ends, on the stone beside it
                    out = self.leads(midway(a, b), size, fs, (-way[1], way[0]), pill=True, form=form)
                    out += [s for q, d in ((a, neg(way)), (b, way)) for s in self.leads(q, size, fs, d, pill=True, form=form, base=6.0, wide=75)]
                    return [s for s, over in zip(out, shapely.intersects(lines_of(out), others)) if not over]
                cv.text(forms, lambda words, w, h, gap, a=a, b=b, size=size, j=j: [
                            dearer(s, 0.8 * (j == 1 and words == size)) for s in self.on_arrow(a, b, w, h, gap, "\n" in words)], fs, RNG_TEXT, pill=True,
                        order=8 + (0 if j == 1 else 1 + j), own=keys if j == 1 else frozenset([key]), line=RNG, tag=("range", key),
                        more=None if alike else further, home=id(r["a"]), worth=WANTED if alike and j != 1 else MUST)

    def waterfalls(self):
        """How tall a waterfall is at its very left, in its middle and at its very right (R10; the shop, 2026-12-26: "So 3 heighs (2 from corners and one from
        the middle)", "heights must very left and very right side"): an arrow right along each of its sides, just outside it, the number beside it; inside it
        only where something else is drawn there. The middle one's number is on its arrow."""
        cv, sty = self.cv, self.sty
        for n, w in enumerate(self.res.get("waterfalls", [])):
            p, fs, arrows = w["piece"], sty["small"], w["arrows"]
            u, sizes = unit((arrows[2][0][0] - arrows[0][0][0], arrows[2][0][1] - arrows[0][0][1])), [tc.inch(v) for v in w["values"]]
            d = (0.5 * sty["lw"] + 5.0 * self.k) * self.pt
            for j, (arrow, out) in enumerate(zip(arrows, (neg(u), None, u))):
                key, home = f"fall{n}.{j}", id(p)
                if out is not None:
                    room = d + 2 * self.across(arrow, sizes[j], fs)[0] + 2 * cv.gap_for(fs)
                    beside = Polygon([*arrow, *(off(q, out, 0, 0, room) for q in reversed(arrow))])
                    clear = not any(o.poly.intersection(beside).area > 0.5 for o in self.pieces if o is not p)
                    arrow, home = tuple(off(q, out if clear else neg(out), 0, 0, d) for q in arrow), home if not clear else None
                    side = out if clear else neg(out)
                cv.arrow(*arrow, SET, 1.3 * self.k, key, head=9)
                self.lines[key] = LineString(arrow)

                def spots(_, w, h, gap, arrow=arrow, side=None if out is None else side):
                    a, b = arrow
                    at = [(a[0] + (b[0] - a[0]) * (0.5 + dt), a[1] + (b[1] - a[1]) * (0.5 + dt), 6 * abs(dt)) for dt in spread(12, 0.03, 0.36)]
                    if side is None:
                        return [Spot(x, y, cost=c) for x, y, c in at] + [dearer(s, 1.5) for s in self.on_arrow(a, b, w, h, gap)]
                    return [Spot(*off((x, y), side, w, h, gap), cost=c) for x, y, c in at] + [Spot(x, y, cost=2.5 + c) for x, y, c in at]
                cv.text(sizes[j], spots, fs, SET, pill=True, order=8 + (j != 1), own=frozenset([key]), line=SET, home=home, tag=("fall", key))

    def three_numbers(self, arrows, sizes, forms):
        """(the three arrows as they are drawn, the wordings of the middle number, the three text sizes): each number has its room on its own arrow, clear of
        the pins, of the lines of the drawing (the strip of stone behind the range) and of the next number. For that an outer arrow moves a little further in,
        the middle one stays halfway between the two, and a small opening has smaller numbers, before one is left out; the word "range" goes first."""
        small, num, lines = self.sty["small"], self.sty["num"], unary_union([
            LineString(s.points(0.1)) for s in self.data["segs"] if s.kind != "CIRCLE" and s.layer not in tc.ANNOTATION_LAYERS and self.drawn(s)])
        plain, fs = None, small
        while plain is None or fs >= RANGE_LEAST:    # a style with smaller texts than that: only as they are
            drawn, fits = self.moved_in(arrows, sizes, fs, lines)
            plain = plain or (drawn, forms, (small, num, small))
            free, got = min(math.dist(midway(*drawn[1]), midway(*drawn[j])) - self.across(drawn[j], sizes[j], fs)[0] for j in (0, 2)), []
            for f in dict.fromkeys((num, fs)) if fits else ():
                ok = [x for x in forms for a, b in [self.across(drawn[1], x, f)] if a + self.cv.gap_for(f) <= free and b <= math.dist(*drawn[1]) / 2 - 13 * self.pt]
                got += [(drawn, ok, (fs, f, fs))] if ok else []
            if got:                                  # smaller with the word "range" rather than bigger without it
                return next((g for g in got if g[1] != [sizes[1]]), got[0])
            fs -= 1
        return plain

    def openings_of_ranges(self):
        """The openings of the ranges, as an area; empty with none."""
        return unary_union([unary_union([LineString(a) for a in r["arrows"]]).convex_hull for r in self.res.get("ranges", [])])

    def moved_in(self, arrows, sizes, fs, lines):
        """(a range's three arrows, an outer one as far in as its number needs; whether that is enough), never more than halfway to the middle one."""
        pins, rad = [f.at for _, f in self.marked if f.rule != "R7" and f.at is not None], (self.sty["pin"] + 3) * self.pt
        rings = {key: (c, r + 5 * self.pt) for _, c, r, key in self.rings}.values()          # round a black bit at the opening's corner
        mid, out, fits = midway(*arrows[1]), list(arrows), True
        for j in (0, 2):
            (a, b), m = arrows[j], midway(*arrows[j])
            far = math.dist(m, mid)
            if far < 1e-6:
                continue
            way, room = unit((mid[0] - m[0], mid[1] - m[1])), self.across(arrows[j], sizes[j], fs)[0] + self.cv.gap_for(fs) + (0.5 * self.sty["lw"] + 0.2) * self.pt
            near, end = [((3 * p[0] + q[0]) / 4, (3 * p[1] + q[1]) / 4) for p, q in ((a, b), (b, a))], LineString([a, b])
            behind = lines.intersection(Polygon(near + [(q[0] - room * way[0], q[1] - room * way[1]) for q in reversed(near)]))
            need = [max(2.5, rad - end.distance(Point(q))) for q in pins if min(math.dist(q, a), math.dist(q, b)) < 3.0]
            need += [r + tc.dot((c[0] - m[0], c[1] - m[1]), way) for c, r in rings if end.distance(Point(c)) < r]
            need += [room - behind.distance(end)] if not behind.is_empty else []
            if max(need, default=0) > 0:
                k, fits = min(max(need), 0.5 * far), fits and max(need) <= 0.5 * far
                out[j] = tuple((q[0] + k * way[0], q[1] + k * way[1]) for q in (a, b))
        if out[0] is not arrows[0] or out[2] is not arrows[2]:
            out[1] = tuple(midway(p, q) for p, q in zip(out[0], out[2]))
        return out, fits

    def across(self, arrow, words, fs):
        """Half of what a text on this arrow takes across it, and along it."""
        (a, b), (w, h) = arrow, self.cv.size(words, fs, pill=True)
        d = unit((b[0] - a[0], b[1] - a[1]))
        return (abs(d[1]) * w + abs(d[0]) * h) / 2, (abs(d[0]) * w + abs(d[1]) * h) / 2

    def on_arrow(self, a, b, w, h, gap, two=False):
        """Spots for a pill on an arrow, both heads in sight; else beside it."""
        d, L = unit((b[0] - a[0], b[1] - a[1])), math.dist(a, b)
        along, side = abs(d[0]) * w + abs(d[1]) * h, (-d[1], d[0])
        out = []
        for dt in spread(6, 0.07, 0.35):
            q = (a[0] + (b[0] - a[0]) * (0.5 + dt), a[1] + (b[1] - a[1]) * (0.5 + dt))
            if along <= L * (1 - 2 * abs(dt)) - 26 * self.pt:
                out.append(Spot(*q, cost=abs(dt) * 3 + 0.5 * two))
            for v in (side, neg(side)):
                out.append(Spot(*off(q, v, w, h, gap + 2 * self.pt), cost=abs(dt) * 3 + 1.2 + 0.5 * two))
        return out

    # ---- the outline: open, drawn black, polished where the wall ends
    def unchecked(self):
        """R0 (Task 83): a top whose outline does not close is not checked, and it says so in red, in it."""
        w = self.window
        for t in self.data.get("unchecked", []):
            shape = t["poly"] if w is None else t["poly"].intersection(box(w[0], w[2], w[1], w[3]))
            if shape.is_empty:
                continue
            self.cv.area(t["poly"].exterior.coords, SEV["CRITICAL"], z=0.4, alpha=0.06)
            self.cv.stones.append((t["poly"].buffer(-0.02), id(t)))
            self.cv.text(["not checked", "not\nchecked"], lambda _, w, h, gap, shape=shape: within(shape, self.in_shape(shape, w, h, 2 * gap), w, h)
                         + [dearer(s, 2.0) for s in self.round_box(shape.bounds, w, h, gap)], self.sty["name"], SEV["CRITICAL"], weight="bold", order=7,
                         home=id(t), tag=("unchecked", t["name"]),
                         more=lambda t=t: self.leads(t["poly"].representative_point().coords[0], "not checked", self.sty["name"], (0.0, -1.0)))

    def openings(self):
        """A gap in the outline (R0, Task 22): dashed where it was closed for the check, with its size, or as the rest of an edge that is "not
        drawn" (Task 83); one too wide to close: its size between its two ends."""
        cv, sty, n = self.cv, self.sty, 0
        pins = [f.at for _, f in self.marked]
        for g in self.data.get("gaps", []):
            if g["piece"] is None or not self.here(g["seg"].mid):
                continue
            s, key, n = g["seg"], f"open{n}", n + 1
            cv.line([s.p0, s.p1], OPEN, 1.9 * self.k, z=4, dash=(2, 1.5), key=key)
            cv.kinds.add("open")
            self.lines[key] = LineString([s.p0, s.p1])
            c, size, short = g["piece"].poly.centroid, tc.inch(g["length"], 32), tc.inch(g["length"])
            self.open_size([f"not drawn {short}", f"not drawn\n{short}"] if g.get("stops") else
                           [f"open {size}: polished?", f"open {size}\npolished?"] if g.get("end") else [f"open {size}"], s.mid,
                           unit((s.mid[0] - c.x, s.mid[1] - c.y)), key, any(math.dist(q, s.mid) < 1.0 for q in pins))
        for o in self.data.get("opens", []):
            a, b = o["ends"]
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            ours = any(self.drawn(s) for s in self.data["segs"] if s.layer == tc.OUTLINE_LAYER and min(math.dist(s.p0, a), math.dist(s.p1, a)) <= tc.JOIN_TOL)
            if not ours or not self.here(mid):
                continue
            cv.kinds.add("open")
            self.lines[f"wide{n}"], n = LineString([a, b]), n + 1      # its pin stands between the two ends
            self.open_size([f"open {tc.inch(o['length'], 32)}"], mid, unit((-(b[1] - a[1]), b[0] - a[0])), None,
                           any(math.dist(q, mid) < 1.0 for q in pins), on=True)

    def open_size(self, forms, at, out, key, pinned, on=False):
        fs, rad = self.sty["num"], self.sty["pin"] * self.pt
        self.cv.text(forms, lambda words, w, h, gap: ([Spot(*at)] if on else []) + self.near_spots(at, w, h, gap, out)
                     + ([dearer(s, 0.5) for s in self.near_spots(at, w, h, gap, out, start=rad)] if pinned else []), fs, OPEN_TEXT, pill=True, order=12,
                     worth=3 * WANTED if pinned else MUST, line=OPEN, tag=("open", at), more=lambda: self.leads(at, forms[0], fs, out, pill=True))

    def drawn_black(self):
        """A stretch drawn black (not one between two green edges, read as green), and a whole side drawn black or blue (Task 83): a band in the
        warning's colour."""
        greened, wrong = {id(path) for path in self.data.get("greened", [])}, {w["handle"] for w in self.data.get("wrong_sides", [])}
        for path in [*self.data.get("bridged", []), [s for s in self.data["segs"] if s.handle in wrong]]:
            if id(path) in greened or not path:
                continue
            self.cv.kinds.add("black")
            for s in path:
                self.cv.line(seg_xy(s), SEV["WARNING"], 7 * self.k, z=2.5, alpha=0.35)

    def returns(self):
        """Polish where the wall ends (R5): how deep it goes, right at its ring."""
        cv, sty = self.cv, self.sty
        for r in self.res["returns"]:
            p, short = r.get("_piece"), tc.return_short(r)
            at, rad, key = self.ring_at(r["point"])
            c = p.poly.centroid if p is not None else Point(at)
            out = unit((at[0] - c.x, at[1] - c.y))
            forms = [short, short.replace(", ", ",\n", 1)] if r["black"] else [f"polish {short}", "polish " + short.replace(", ", ",\n", 1)]
            cv.text(forms, lambda words, w, h, gap, at=at, out=out, rad=rad: self.near_spots(at, w, h, 0.0, out, start=rad + 3 * self.pt), sty["num"], OFF,
                    pill=True, order=14, own=frozenset([key]), line=POLISH, tag=("return", at),
                    more=lambda at=at, forms=forms, out=out, rad=rad: self.leads(at, forms[-1], sty["num"], out, start=rad, pill=True, form=len(forms) - 1))

    # ---- names, corners, a full-height splash, a fireplace
    def names(self):
        """What each piece is, with no size: a splash by its height inside it ("4\" splash"), an apron too (R10), a waterfall, an island, a raised
        bar, a part of a splash ("left side"); an outline that is no piece by what it is."""
        cv, sty = self.cv, self.sty
        barred = {id(b["_piece"]) for b in self.res.get("bars", [])}
        tall = {id(x["piece"]): x["height"] for x in self.res.get("splashes", [])}
        for p in self.pieces:
            if p.hangs == "apron":
                cv.text(f"{tc.inch(p.drop)} {p.shown}" if tc.splash_shown(p.drop) else p.shown, lambda _, w, h, gap, p=p: self.in_strip(p, w, h, self.strip(p)),
                        sty["splash"], TEXT, order=10, gap=2.0 * self.pt, worth=2 * WANTED, home=id(p), tag=("splash", p))
                continue
            if p.kind == "splash":
                if id(p) in tall and tc.splash_shown(tall[id(p)]):
                    cv.kinds.add("splash")
                    cv.text(f"{tc.inch(tall[id(p)])} splash", lambda _, w, h, gap, p=p: self.in_strip(p, w, h), sty["splash"], TEXT, order=10,
                            gap=2.0 * self.pt, worth=2 * WANTED, home=id(p), tag=("splash", p))
                continue
            words = "raised bar" if id(p) in barred else "island" if tc.is_island(p) else p.part or p.hangs
            if words:
                cv.text(words, lambda _, w, h, gap, p=p: self.over_piece(p, w, h, gap), sty["name"], TEXT, weight="bold", order=40, worth=WANTED, home=id(p),
                        tag=("name", p))
        for o in self.loose:
            words = "knee wall" if o["what"] and "knee wall" in o["what"] else "tall splash to come" if o.get("tall") else None
            if words:
                cv.text([words, words.replace("knee ", "knee\n").replace(" to ", "\nto ")], lambda _, w, h, gap, o=o: self.in_shape(o["poly"], w, h, gap)
                        + [dearer(s, 1.0) for s in self.round_box(o["poly"].bounds, w, h, gap)], sty["name"], LOOSE, order=41, worth=WANTED, home=id(o))
        for sm in self.res.get("seams", []):
            s, e = sm["seg"], unit((sm["seg"].p1[0] - sm["seg"].p0[0], sm["seg"].p1[1] - sm["seg"].p0[1]))
            cv.text("seam", lambda _, w, h, gap, s=s, e=e: self.by_line(s.p0, s.p1, w, h, gap)
                    + [Spot(*off(q, v, w, h, gap + 3 * self.pt), cost=1.0) for q, v in ((s.p1, e), (s.p0, neg(e)))], sty["ask"], EDGE["red"],
                    order=61, worth=HELPS, home=self.any_home(s.mid))

    def any_home(self, at):
        return next((id(p) for p in self.pieces if p.poly.buffer(0.05).contains(Point(at))), None)

    def by_line(self, a, b, w, h, gap):
        """Spots beside a line, on either side, its middle first."""
        d = unit((b[0] - a[0], b[1] - a[1]))
        side, out = (-d[1], d[0]), []
        for dt in spread(6, 0.08, 0.4):
            q = (a[0] + (b[0] - a[0]) * (0.5 + dt), a[1] + (b[1] - a[1]) * (0.5 + dt))
            out += [Spot(*off(q, v, w, h, gap + 2 * self.pt), cost=abs(dt) * 3 + 0.1 * j) for j, v in enumerate((side, neg(side)))]
        return out

    def strip(self, p):
        """The box of an apron along its mitered edge, as tall as at its ends: a deeper part in its middle is left out."""
        n, ends = inward(p.hung), [p.hung.p0, p.hung.p1]
        xy = ends + [(q[0] + n[0] * p.drop, q[1] + n[1] * p.drop) for q in ends]
        return min(q[0] for q in xy), min(q[1] for q in xy), max(q[0] for q in xy), max(q[1] for q in xy)

    def miters(self):
        """R10: "45°" between the two sides of a mitered joint that are drawn facing each other, where there is room."""
        for j in self.res.get("joints", []):
            if not self.here(j["a"].side.middle):
                continue
            self.cv.kinds.add("miter")
            if j["how"] == "facing":
                a, b = j["b"].side, j["a"].side      # the shorter one first: one long edge may have two pieces along it
                m, e = b.line.interpolate(b.line.project(Point(a.middle))), a.direction
                m = ((a.middle[0] + m.x) / 2, (a.middle[1] + m.y) / 2)
                self.cv.text("45°", lambda _, w, h, gap, m=m, e=e, L=a.length: [Spot(m[0] + e[0] * t * L, m[1] + e[1] * t * L, cost=abs(t) * 3)
                                                                              for t in spread(12, 0.04, 0.45)], self.sty["small"], EDGE["magenta"],
                             order=63, worth=HELPS, home=self.any_home(a.middle))

    def miter_rooms(self):
        """R10: how far the cabinet is behind a mitered edge where that is too little for the miter: as an overhang off its standard, at the place where the
        cabinet is nearest."""
        for r in self.res.get("miter_rooms", []):
            if r.get("tight") and not self.calmed("R10", r["side"].middle):
                sd = r["side"]
                self.overhang(r["piece"], sd, max(r["room"], 0.02), tc.inch(max(r["room"], 0.0)), True, kind="off", still=True,
                              start=min(max(math.dist(sd.p0, r["arrow"][0]) / sd.length, 0.05), 0.95))

    def in_strip(self, p, w, h, b=None):
        """Spots for a splash's or an apron's words: inside it along its length, its middle first; where the strip is too low, right beside it.
        b: its box, where that is not the whole piece's."""
        b = b or p.bbox
        wide = b[2] - b[0] >= b[3] - b[1]
        cx, cy, L = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, max(b[2] - b[0], b[3] - b[1])
        out = []
        for dt in spread(14, 0.035, 0.45):
            x, y = (cx + dt * L, cy) if wide else (cx, cy + dt * L)
            out.append(Spot(x, y, 0.0 if wide else 90.0, cost=abs(dt) * 3))
            if not wide:
                out.append(Spot(x, y, 0.0, cost=abs(dt) * 3 + 0.4))
            for step in range(3):
                d, cost = (5 + 4 * step) * self.pt, 1.2 + abs(dt) * 3 + 0.3 * step
                if wide:
                    out += [Spot(x, b[3] + d + h / 2, cost=cost), Spot(x, b[1] - d - h / 2, cost=cost + 0.2)]
                else:
                    out += [Spot(b[2] + d + h / 2, y, 90.0, cost=cost), Spot(b[0] - d - h / 2, y, 90.0, cost=cost + 0.1)]
        return out + [Spot(x, y, cost=2.2 + 0.2 * j) for j, (x, y) in enumerate(((cx, b[3] + 5 * self.pt + h / 2), (cx, b[1] - 5 * self.pt - h / 2)))]

    def over_piece(self, p, w, h, gap):
        """Spots for a piece's name: just over it at its left, in its middle or at its right, then under it, then inside it; a strip that
        stands (between two windows): upright in it as well."""
        b, out = p.bbox, []
        xs = [b[0] + w / 2, (b[0] + b[2]) / 2, b[2] - w / 2]
        if b[3] - b[1] > 2.5 * (b[2] - b[0]):
            out = [Spot(xs[1], (b[1] + b[3]) / 2 + dt * (b[3] - b[1]), 90.0, cost=2.0 + abs(dt) * 3) for dt in spread(10, 0.04, 0.4)]
        for step in range(5):
            d = gap + (2 + 5 * step) * self.pt
            for j, x in enumerate(xs):
                out += [Spot(x, b[3] + d + h / 2, cost=0.3 * j + 0.5 * step), Spot(x, b[1] - d - h / 2, cost=0.6 + 0.3 * j + 0.5 * step)]
        return out + self.in_shape(p.poly, w, h, 2 * gap, cost=1.0, n=7)

    def farmhouse(self, p, f):
        """A farmhouse sink (R3, Task 83; the shop, 2026-12-24: "it woukd be nice if you determine overhang"): what it is and its reveal, in its notch or
        right in front of it; and the reveal at each of its sides, where it is (reveal())."""
        a, b, c = f["sides"]
        hole, reveal = Polygon([a.p0, a.p1, b.p0, b.p1, c.p0, c.p1]).buffer(0), tc.farm_reveal(f)
        forms = [f"farmhouse sink\nreveal {reveal}", f"farmhouse\nsink\nreveal {reveal}"] if reveal else ["farmhouse sink", "farmhouse\nsink"]
        front = (b.middle[0] + b.normal[0] * f["deep"], b.middle[1] + b.normal[1] * f["deep"])      # the middle of its opening
        apart = len({tc.least_most(*r) for r in f["reveal"] if r}) > 1     # its sides' own numbers may need the notch
        notes, note = self.notch_notes(hole), self.cv.size('R 1/2"', self.sty["small"], "normal")
        fs = self.notch_font(hole, forms, f, notes)

        def inside(_, w, h, gap):                    # clear of the radius notes in its two back corners, where there is room for that
            return [dearer(s, ON_NOTES * around(s, w, h).intersects(notes)) for s in self.in_shape(hole, w, h, 0.5 * gap)]

        def before(_, w, h, gap):                    # in front of it, in the usual size, clear of those at its two front corners: beside or below them
            turns, row = (0, 12, -12, 25, -25), abs(b.normal[0]) * note[0] + abs(b.normal[1]) * note[1] + gap
            got = self.near_spots(front, w, h, gap, b.normal, turns, 14) + [dearer(s, 0.3) for s in self.near_spots(front, w, h, gap, b.normal, turns, 3, row)]
            for s in got:
                s.how = "front"
            return [dearer(s, OUT_OF_NOTCH / (2 if apart else 1) + ON_NOTES * around(s, w, h).intersects(notes)) for s in got]
        self.cv.also(self.cv.text(forms, inside, fs, SINK, order=9, home=id(p), in_cut=True, tag=("farm", b)), forms, before, self.sty["small"])
        for sd, r in zip(f["sides"], f["reveal"]):
            if r:
                self.reveal(p, sd, r, apart, sd is b, notes)

    def reveal(self, p, sd, r, apart, back, notes):
        """The reveal at one side of a farmhouse sink, drawn like an overhang, in the sink's blue (the shop, 2026-12-24: "distance between black and green
        line. It is called reveal"; 2026-12-26, with one reveal for all three sides in words alone: "I still cant see reveal at the farmhouse sink"): a tick
        from the edge to the sink's black line as that is drawn, the number on the stone right past it, clear of the corners' radius notes: smaller for that,
        and without its pill. Where the sides differ (apart), without any room there on the tick's other side, in the notch, where the sink's words stand
        too. Where they do not, those words have the reveal as well, and the back's number goes when it has no room."""
        cv, sty = self.cv, self.sty
        words, seen = tc.least_most(*r), (sty["lw"] / 2 + sty["thin"] / 2 + BLACK_SEP_PT) * self.pt          # ground() keeps the black line so far off
        forms, deep = list(dict.fromkeys([words, words.replace("–", "–\n")])), sum(r) / 2 if sum(r) / 2 > BLACK_NEAR else max(sum(r) / 2, seen)

        def spots(said, w, h, gap, dear=0.0, notch=False):
            out = []
            for dt in spread(12, 0.04, 0.44):
                q, n = self.normal_at(sd, 0.5 + dt)
                t = (q[0] - n[0] * deep, q[1] - n[1] * deep)
                (at, way), more = ((q, n), 0.5 * sty["lw"] * self.pt) if notch else ((t, neg(n)), 0.0)
                for step in (0, 5, 10):
                    s = Spot(*off(at, way, w, h, gap + more + (1.5 + step) * self.pt), cost=dear + 2 * abs(dt) + 0.6 * ("\n" in said) + step / 12,
                             wire=(q, t), how="tick")
                    out.append(dearer(s, ON_NOTES * around(s, w, h).intersects(notes)))
            return out

        def in_notch():                              # no room on the stone at all: on the tick's other side
            out = []
            for k, said in enumerate(forms, 2 * len(forms)):
                got = spots(said, *cv.size(said, sty["small"]), cv.gap_for(sty["small"]), 2.5, True)
                for s in got:
                    s.form = k
                out += got
            return out
        it = cv.text(forms, partial(spots, dear=0.5), sty["small"], SINK, pill=REVEAL_PILL, order=21, worth=HELPS if back and not apart else 2 * WANTED,
                     home=id(p), line=SINK, lw=1.3 * self.k, tag=("reveal", sd), more=in_notch if apart else None)
        cv.also(it, forms, spots, sty["num"])        # what it keeps clear is measured by the smaller size, which stands where there is little room
        cv.also(it, forms, partial(spots, dear=1.0), sty["small"], plain=True)

    def notch_font(self, hole, forms, f, notes):
        """The biggest text a farmhouse sink's words may have inside its notch, beside the radius notes in its two back corners (the shop, 2026-12-26: "smaller
        font to it can fit inside the sink cutout"); with no room at NOTCH_LEAST either, the usual size, in front of it."""
        cv, small, half = self.cv, self.sty["small"], 0.5 * self.sty["lw"] * self.pt
        fs = small
        while fs >= NOTCH_LEAST:
            edges = unary_union([sd.line for sd in f["sides"]]).buffer(cv.gap_for(fs) + half - 1e-6)
            for words in forms:
                w, h = cv.size(words, fs)
                if any(not g.intersects(notes) and not g.intersects(edges) for g in (around(s, w, h) for s in self.in_shape(hole, w, h, 0.5 * cv.gap_for(fs)))):
                    return fs
            fs -= 0.5
        return small

    def notch_notes(self, hole):
        """Where the radius notes of the four corners of a farmhouse sink's notch stand, with what they keep clear, as one area: in the notch at its back,
        beside it at the front; empty without them."""
        small, out = self.sty["small"], []
        for at, away, words, _, cut in radius_spots(self.res):
            if not cut and hole.distance(Point(at)) < 1.0:
                (w, h), gap = self.cv.size(words, small, "normal"), self.cv.gap_for(small)
                back, _ = self.nook(at, w, h, gap)
                out += [around(s, w, h) for s in (back or (self.at_corners([(at, away)], w, h, gap) if self.notch_corner(at) else []))[:1]]
        return unary_union(out).buffer(self.cv.gap_for(small) + 1e-6)

    def nook(self, at, w, h, gap):
        """(spots for the radius note of a back corner of a farmhouse sink's notch, whether they are on the stone): right in that corner, just as the
        other corner's note stands in its own (the shop, 2026-12-26: "r 1/2 can fit symetrically"); where the notch has no room for both side by side,
        both on the stone beside it, past the sink's black edge. None for any other corner, nor where the stone has no room for both either."""
        edge = gap + (0.5 * self.sty["lw"] + 0.3) * self.pt
        for p in self.pieces:
            for f in p.farm:
                a, b, c = f["sides"]
                u, n = unit((b.p1[0] - b.p0[0], b.p1[1] - b.p0[1])), b.normal            # along its back, and out of it
                wide, deep = abs(u[0]) * w + abs(u[1]) * h, abs(n[0]) * w + abs(n[1]) * h
                ends = []
                for q, side, way in ((b.p0, a.p1, u), (b.p1, c.p0, neg(u))):
                    k = tc.dot((side[0] - q[0], side[1] - q[1]), u)                       # the corner itself: where its two sides meet
                    ends.append(((q[0] + k * u[0], q[1] + k * u[1]), way))
                mine = next((k for k, (q, _) in enumerate(ends) if math.dist(q, at) < 1.5), None)
                if mine is None:
                    continue
                if 2 * (wide + edge) + gap <= f["wide"] and deep + 2 * edge <= f["deep"]:
                    q, way = ends[mine]
                    return [Spot(*(q[i] + way[i] * (edge + wide / 2 + d * self.pt) + n[i] * (edge + deep / 2 + d * self.pt) for i in (0, 1)), cost=0.05 * d)
                            for d in (0, 2, 4)], False
                out = [within(p.poly, [Spot(*(q[i] - way[i] * (edge + REVEAL_CLEAR + d * self.pt + wide / 2) - n[i] * t * deep for i in (0, 1)),
                                            cost=0.2 * k + 0.1 * d, how="on") for k, t in enumerate((0.0, 0.3, 0.6, -0.4, 0.9)) for d in (0, 2, 4, 6)], w, h)
                       for q, way in ends]
                return (out[mine], True) if all(out) else ([], False)
        return [], False

    def notch_corner(self, at):
        """(the way out of a farmhouse sink's notch, the way along the front away from it) for the corner at its mouth that `at` is; None for any other."""
        for p in self.pieces:
            for f in p.farm:
                a, b, c = f["sides"]
                for q in (a.p0, a.p1, c.p0, c.p1):
                    if b.line.distance(Point(q)) > 0.6 * f["deep"] and math.dist(q, at) < 1.5:
                        d = unit((b.p1[0] - b.p0[0], b.p1[1] - b.p0[1]))
                        side = 1 if tc.dot((q[0] - b.middle[0], q[1] - b.middle[1]), d) > 0 else -1
                        return b.normal, (d[0] * side, d[1] * side)
        return None

    def cutout_names(self):
        """A farmhouse sink's notch, and a red cut-out by what it is: the cooktop, the drop-in sink's cut-out, an outlet (small, R9: its size
        below)."""
        for p in self.pieces:
            for f in p.farm:
                self.farmhouse(p, f)
            for lp in p.inner_loops:
                c = lp["poly"].centroid.coords[0]
                if lp["kind"] not in tc.RED_CUTOUTS or self.moot(c) or lp["kind"] == "outlet" and p.tall:
                    continue
                forms = {"cooktop": ["cooktop"], "outlet": ["outlet"]}.get(lp["kind"], ["drop-in sink cut-out", "drop-in sink\ncut-out"])
                fs = self.sty["small" if lp["kind"] == "outlet" else "name"]
                self.cv.text(forms, lambda words, w, h, gap, lp=lp: self.in_shape(lp["poly"], w, h, gap)
                             + [dearer(s, 1.0) for s in self.round_box(lp["poly"].bounds, w, h, gap)], fs, EDGE["red"], order=58, worth=HELPS, home=id(p),
                             in_cut=True)

    def radii(self):
        """`R 1/4"` just off every corner drawn with a radius (R6), off the stone; a cut-out's radius once, at the corner that has room. At
        a corner in a ring it stands beside the ring. With no room there it stands on the stone, right at its corner all the same, and
        only then further out with a thin line. On a drawing too full for all of them the usual ones stand only where they have room."""
        stone, places, usual = {}, {}, {radius_text(r) for r in USUAL_RADII} if self.tight else ()
        for p in self.pieces:
            stone[id(p)] = p.poly.difference(unary_union(self.holes[id(p)])) if self.holes[id(p)] else p.poly
        for at, away, words, p, cut in radius_spots(self.res):
            hole = min(self.holes[id(p)], key=lambda h: h.exterior.distance(Point(at)), default=None) if cut else None
            if hole is not None and self.moot(hole.centroid.coords[0]):
                continue
            twin = None if cut else next((k for k, (said, q, c, _, ats) in places.items() if said == words and q is p and not c
                                          and math.dist(ats[0][0], at) < TWINS * self.pt), None)
            places.setdefault((id(hole), words) if cut else twin or at, (words, p, cut, hole, []))[4].append((at, away))
        for words, p, cut, hole, ats in places.values():
            at, away = ats[0]
            ringed = any(math.dist(at, c) < r for _, c, r, _ in self.rings)
            it = self.cv.text(words, lambda _, w, h, gap, ats=ats, hole=hole: within(hole, self.at_corners(ats, w, h, gap), w, h), self.sty["small"], NOTE,
                              weight="normal", order=50, worth=HELPS if words in usual else WANTED, home=id(p), in_cut=cut, keep_off=stone[id(p)],
                              kind="radius", line=NOTE, tag=("inside", words) if cut else ("radius", at),
                              more=None if words in usual else partial(self.no_corner_free, words, ats, stone[id(p)], hole, not cut and not ringed))
            for less in CUT_SMALLER if cut else ():
                self.cv.also(it, [words], lambda *_: [], self.sty["small"] - less)

    def no_corner_free(self, words, ats, stone, hole, far):
        """Where a radius note goes with no room off its corner: an outline's on the stone, right at the corner, then (far) further out with a thin line; a
        cut-out's stays in the cut-out (the shop, 2026-12-26: "R 1 3/4" must be inside the sink cut out so 1 5/8" must be close to cabinet panel"), wherever
        it has room there, a little smaller if need be, and only without that on the stone."""
        fs = self.sty["small"]
        if hole is None:
            return self.on_stone(ats, words, stone) + (self.leads(ats[0][0], words, fs, ats[0][1]) if far else [])
        out, gap = [], self.cv.gap_for(fs)
        for n, less in enumerate((0.0, *CUT_SMALLER)):
            w, h = self.cv.size(words, fs - less, "normal")
            for s in within(hole, (self.at_corners(ats, w, h, gap) if n else []) + self.in_shape(hole, w, h, gap), w, h):
                s.how, s.form, s.cost = "inner", n, ON_STONE + 0.3 * n + s.cost / 4
                out.append(s)
        return out + self.on_stone(ats, words, stone, OUT_OF_CUT if out else ON_STONE)           # (a cut-out smaller than its note: as an outline's)

    def at_corners(self, ats, w, h, gap):
        """Spots off any of these corners, [(the place, the way off the stone)]; round the ring where one is drawn there."""
        out, beside = self.nook(ats[0][0], w, h, gap) if len(ats) == 1 else ([], False)
        for at, away in ats:
            mouth = self.notch_corner(at) if len(ats) == 1 else None
            if mouth:                                # both corners alike: just past the front, beside the notch (the shop, 2026-12-26: "can fit symetrically")
                (n, d), half = mouth, abs(mouth[1][0]) * w / 2 + abs(mouth[1][1]) * h / 2
                for step in range(6):
                    for aside in (0.0, 1.0):
                        q = (at[0] + d[0] * (half + (2 + 12 * aside) * self.pt), at[1] + d[1] * (half + (2 + 12 * aside) * self.pt))
                        out.append(Spot(*off(q, n, w, h, gap + (1 + 5 * step) * self.pt), cost=0.15 * step + 0.3 * aside))
            c, r = next(((c, r) for _, c, r, _ in self.rings if math.dist(at, c) < r), (at, 0.0))
            out += [dearer(s, 1.5 * bool(mouth or beside)) for s in self.near_spots(c, w, h, gap, away, steps=5, start=r + 2 * self.pt if r else 0.0)]
        return out

    def on_stone(self, ats, words, stone, cost=ON_STONE):
        """The same on the stone, all of the note on it (past the other edge it would read as that edge's radius): dearer than any spot off
        the stone and cheaper than a thin line."""
        fs = self.sty["small"]
        w, h = self.cv.size(words, fs, "normal")
        out = within(stone, self.at_corners([(at, neg(away)) for at, away in ats], w, h, self.cv.gap_for(fs)), w, h)
        for s in out:
            s.how, s.cost = "on", cost + s.cost / 4
        return out

    def full_height(self):
        """A full-height splash (R9, Task 45): the bottom that stands on the counter, its outlets. How long an edge is polished is written only where the color
        changes along it (returns(), at its ring), not of one that is polished from corner to corner (the shop, 2026-12-26: "agent should not state how long
        are polished sides. Only when red line turns green")."""
        cv, sty = self.cv, self.sty
        for p in (q for q in self.pieces if q.tall):
            for sd in p.sides:
                if sd.sits and not self.moot(sd.middle):
                    self.beside_edge(p, sd, "on the counter", GREY, sty["ask"], HELPS)
            places = tc.outlet_places(p)
            sizes = [o["size"] for o in places]
            self.outlet_heights(p, places)
            for size in dict.fromkeys(sizes):
                at = [o["lp"]["poly"] for o in places if o["size"] == size]
                n = sizes.count(size)
                forms = [f"{n} outlet{'s' if n > 1 else ''} {size}", f"{n} outlet{'s' if n > 1 else ''}\n{size}"]

                def outlet_leads(at=at, words=forms[0]):
                    out = []
                    for b in (g.bounds for g in at):
                        for y, v in ((b[1], (0, -1)), (b[3], (0, 1))):
                            out += self.leads(((b[0] + b[2]) / 2, y), words, sty["small"], v)
                    return out
                cv.text(forms, lambda words, w, h, gap, at=at: [s for g in at for s in self.round_box(g.bounds, w, h, gap)], sty["small"], TEXT, order=44,
                        worth=WANTED, home=id(p), kind="outlet", more=outlet_leads)
            for o in places:                         # its centre from the left end, where it fits
                cv.text(f"↔ {tc.inch(o['centre'])}", lambda _, w, h, gap, o=o: self.round_box(o["lp"]["poly"].bounds, w, h, gap)[:2], sty["ask"], TEXT,
                        weight="normal", order=63, worth=HELPS, home=id(p), kind="outlet")

    def outlet_heights(self, p, places):
        """Each outlet's height over the counter (R9; the shop, 2026-12-26: "draw heights from the below line of cutout of outlet (middle) to the down line of the
        tall splash", "agent must always input on general pics these heights"): an upright arrow, its size under the counter line, so that all of them stand in one
        row; beside the arrow where two outlets are too near for that. Amber where the outlets are not at the same height."""
        apart = next((t.get("apart") for t in self.res.get("talls", []) if t["piece"] is p), False) and not self.calmed_asks("outlets", p)
        fs, col, line = self.sty["num"] if apart else self.sty["small"], OFF if apart else SET, OFF_LINE if apart else SET
        for n, o in enumerate(places):
            (a, b), key = o["drop"], f"up{self.pieces.index(p)}.{n}"
            self.cv.arrow(a, b, line, 1.3 * self.k, key, head=8)
            self.lines[key] = LineString([a, b])

            def spots(_, w, h, gap, a=a, b=b):
                out, near = [], gap + 4 * self.pt
                for k in range(4):
                    x, y = off(b, (0.0, -1.0), w, h, near + 3 * k * self.pt)
                    out += [Spot(x + dx * w, y, cost=0.5 * k + 1.5 * abs(dx)) for dx in (0.0, 0.15, -0.15, 0.3, -0.3)]
                for j, side in enumerate(((1.0, 0.0), (-1.0, 0.0))):
                    out += [Spot(*off((a[0], a[1] + (b[1] - a[1]) * (0.5 + dt)), side, w, h, near), cost=2.0 + 0.6 * j + 3 * abs(dt)) for dt in spread(6, 0.05, 0.3)]
                return out
            self.cv.text(tc.inch(o["above"]), spots, fs, col, order=11, gap=4.5 * self.pt, own=frozenset([key]), line=line, home=id(p), tag=("up", key),
                         more=lambda b=b, size=tc.inch(o["above"]), fs=fs: self.leads(b, size, fs, (0.0, -1.0)))

    def calmed_asks(self, asks, p):
        """Whether the AI review lowered the finding that asks this about a piece."""
        return any(self.calmed(f.rule, f.at) for f in self.res["findings"] if (f.email or {}).get("asks") == asks and f.at is not None
                   and p.poly.buffer(0.1).contains(Point(f.at)))

    def outlet_ends(self):
        """The stone between an outlet and the end of its splash where it is under 2" (R9; the shop, 2026-12-26: "The problem is that stone may crack in that
        area"): an arrow across it, its size past that end, beside the pin."""
        cv, sty = self.cv, self.sty
        for n, r in enumerate(self.res.get("outlet_ends", [])):
            (a, b), key, way = r["arrow"], f"end{n}", r["out"]
            size, to = tc.inch(r["room"]), "seam" if r["seam"] else "end" if r["end"] else "edge"
            cv.arrow(a, b, OFF_LINE, 1.3 * self.k, key, head=6)
            self.lines[key] = LineString([a, b])
            forms, rad, top = [f"{size} to the {to}", f"{size}\nto the {to}", size], sty["pin"] * self.pt, r["piece"].poly.bounds[3]

            def spots(said, w, h, gap, b=b, way=way, forms=forms, top=top):
                out = [Spot(b[0] - way[0] * (w / 2 - s * w), top + gap + (3 + 5 * k) * self.pt + h / 2, cost=0.9 + 0.3 * k + abs(s) + 0.4 * forms.index(said))
                       for k in range(6) for s in (0.0, 0.25, 0.5)] if way[0] else []           # over the splash, at that end
                for d in spread(14, 0.5 * rad, 7 * rad):
                    for k in range(5):               # past the end, beside the pin, else over or under it
                        x, y = off((b[0] + abs(way[1]) * d, b[1] + abs(way[0]) * d), way, w, h, gap + 3 * self.pt + k * 0.6 * rad)
                        out.append(Spot(x, y, cost=0.25 * abs(d) / rad + 0.2 * k + 0.4 * forms.index(said)))
                return out
            cv.text(forms, spots, sty["num"], OFF, pill=True, order=9, in_cut=True, own=frozenset([key]), line=OFF_LINE, tag=("end", key), home=self.past_seam(r),
                    more=lambda b=b, way=way, forms=forms: [s for k, said in enumerate(forms) for s in self.leads(b, said, sty["num"], way, pill=True, form=k)])

    def flats(self):
        """Fireplace pieces (R8): a tick where a flat (yellow) stretch turns into bevel (green); its length beside it."""
        cv, sty, n = self.cv, self.sty, 0
        for fe in self.res.get("fireplace", []):
            for f in fe["flats"]:
                sd = f["side"]
                for x in f["into"]:
                    q, v, d = x["point"], sd.normal, 9 * self.k * self.pt
                    cv.line([(q[0] - v[0] * d, q[1] - v[1] * d), (q[0] + v[0] * d, q[1] + v[1] * d)], TEXT, 1.8 * self.k, z=8, key=f"flat{n}", cap="butt")
                    n += 1
                words = f"flat {tc.inch(f['length'])}"
                cv.text(words, lambda _, w, h, gap, sd=sd: self.by_wall(sd, w, h, gap), sty["num"], RNG_TEXT, pill=True, order=32, home=id(fe["_piece"]),
                        kind="flat", line=RNG, tag=("flat", sd),
                        more=lambda sd=sd, words=words: self.leads(sd.middle, words, sty["num"], sd.normal, pill=True))

    # ---- inside the sinks and cut-outs (R3, R3f, R3s)
    def dimension(self, a, b, key, lw, words, spots, fs, color, room, more, **kw):
        """An arrow from a to b with its number beside it. On the photo the two go together: a number with no room leaves no arrow (`room`: what
        leaving it out costs there); else the arrow is always there, and the number may stand further out (`more`)."""
        if not self.photo:
            self.cv.arrow(a, b, color, lw * self.k, key, head=9)
            return self.cv.text(words, spots, fs, color, own=frozenset([key]), more=more, **kw)

        def with_arrow(said, w, h, gap):
            out = spots(said, w, h, gap)
            for s in out:
                s.wire, s.how = (a, b), "arrow"
            return out
        return self.cv.text(words, with_arrow, fs, color, worth=room, lw=lw * self.k, **kw)

    def sinks(self):
        """Every sink cabinet: its size in one blue line under the top. Every sink that was measured: the free space to each side panel over
        its arrow, a rim worked out from the lip dashed, a red band where the sink runs past a panel; at a customer's sink the reveal
        and the lip that were used."""
        cv, sty, rows, worth = self.cv, self.sty, self.res["survey"], HELPS if self.photo else MUST
        for cab in tc.sink_cabinets(rows):
            r = cab["_row"]
            poly, front = r["cabinet"]["poly"], r["box"]["front"]
            name = "sink cabinet?" if r["cabinet"]["color"] == "green" else "sink cabinet"     # a green box: asked (Task 75)
            size = f"{cab['short'].split(' wide')[0]} × {tc.inch(cab['depth'])}"
            forms = [f"{name} {size}", f"{name}\n{size}", f"{name}\n{size}".replace(" × ", "\n× ")]
            cv.text(forms, lambda said, w, h, gap, poly=poly, v=front.normal: [
                dearer(s, 0.8 * (said.count("\n") > 1)) for s in self.by_cabinet(poly, v, w, h, gap)],
                    sty["small"], SINK, order=36, worth=worth, home=id(r["piece"]), kind="sinkcab", tag=("inside", "sink cabinet"))
        for n, r in enumerate(rows):
            if survey_at(r) is not None and self.moot(survey_at(r)):
                continue
            fit = r.get("fit")
            if tc.too_close(fit) and not self.calmed("R3", tc.fit_at(fit)):
                self.panel_room(fit, n, id(r["piece"]))
            elif fit and fit["sink"] is not None and (fit["how"] != "drop-in" or fit["level"]):
                self.sink_fit(fit, n, sty["small"], id(r["piece"]))
            if fit and r.get("sink") and r["sink"]["source"] == "drawn":     # a customer's sink: what was used (R3f)
                said, poly, rim = sink_used(fit), r["sink"]["poly"], self.rim_of(fit)
                forms = [said, said.replace(" · ", "\n") if " · " in said else said.replace(" as ", "\nas ")]
                cv.text(forms, lambda _, w, h, gap, poly=poly: self.in_shape(poly, w, h, gap)
                        + [dearer(s, 1.5) for s in self.round_box(poly.bounds, w, h, gap)], sty["small"], SINK, order=37, worth=worth, in_cut=True,
                        home=id(r["piece"]), kind="reveal", tag=("inside", forms[0]),   # beside a small sink full of pins
                        more=None if self.photo else lambda poly=poly, forms=forms, rim=rim: self.leads_round(poly, forms, sty["small"]) + (
                            self.leads_round(rim, forms, sty["small"], 4 * self.pt) if rim is not None else []))

    def by_cabinet(self, poly, front, w, h, gap):
        """Spots for a sink cabinet's words: just under the top, before the cabinet; else on another side of it, or in the cabinet."""
        b, out = poly.bounds, []
        ways = sorted(((0, -1), (0, 1), (1, 0), (-1, 0)), key=lambda v: (-tc.dot(v, front), v[1]))
        for j, v in enumerate(ways):
            for step in range(24):
                d = gap + (3 + 6 * step) * self.pt
                cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                at = (cx + v[0] * (b[2] - b[0]) / 2, cy + v[1] * (b[3] - b[1]) / 2)
                x, y = off(at, v, w, h, d)
                for s in (0.0, -0.3, 0.3):
                    out.append(Spot(x + (s * (b[2] - b[0]) if v[1] else 0), y + (s * (b[3] - b[1]) if v[0] else 0), cost=0.7 * j + 0.08 * step + abs(s)))
        return out + self.in_shape(poly, w, h, gap, cost=1.5, n=7)

    @staticmethod
    def rim_of(fit):
        """The sink's outer edge as worked out from its lip, or None: one that is drawn, or a drop-in's cut-out, is on the drawing itself."""
        if fit["sink"] is None or fit["how"] in ("outline", "drop-in"):
            return None
        fr = fit["_frame"]
        rt, n_in = fr["rt"], fr["n_in"]
        return Polygon([(rt[0] * s + n_in[0] * t, rt[1] * s + n_in[1] * t)
                        for s, t in ((fr["s0"], fr["o0"]), (fr["s1"], fr["o0"]), (fr["s1"], fr["o1"]), (fr["s0"], fr["o1"]))])

    def sink_fit(self, fit, n, fs, home, space=False):
        """R3f at the sink, in the cabinet box's own frame: an arrow from each side panel to the sink's outer edge with the free space
        over it, or a red band where the sink runs past the panel line. space: also the space between the panels (a finding's zoomed photo).
        Of a drop-in sink only the cut-out goes between the panels, and its own line is on the drawing: no rim."""
        cv, fr, thing = self.cv, fit["_frame"], "cut-out" if fit["how"] == "drop-in" else "sink"
        rt, n_in = fr["rt"], fr["n_in"]

        def P(s, t):
            return (rt[0] * s + n_in[0] * t, rt[1] * s + n_in[1] * t)
        s0, s1, o0, o1, tm, slanted = fr["s0"], fr["s1"], fr["o0"], fr["o1"], fr["tm"], min(abs(rt[0]), abs(rt[1])) > 0.17
        rim, numbers = self.rim_of(fit), []
        rim = LineString(rim.exterior.coords) if rim is not None else None
        ways = (("left", fr["sL"], s0, fit["left"], -1), ("right", fr["sR"], s1, fit["right"], 1))
        breaks = [LineString([P(a, tm), P(b, tm)]) for _, a, b, free, _ in ways if free >= -1 / 64]
        breaks += [LineString(v["arrow"]) for r in self.res.get("setbacks", []) for v in (r["front"], r["back"]) if not space]
        breaks += [Point(c).buffer(r) for _, c, r, _ in self.rings]
        breaks += [LineString(c[k]) for c in self.off_center() for k in ("pts", "ends")]
        if rim is not None and not self.photo:       # the rim, open where a dimension or a ring is: no two lines of the check's cross
            left = rim.difference(unary_union(breaks).buffer(5 * self.pt)) if breaks else rim
            for part in getattr(left, "geoms", [left]):
                if part.length > 3 * self.pt:
                    cv.line(part.coords, SINK, 1.1 * self.k, z=5, dash=(4, 3), key=f"rim{n}")
        for name, panel, edge, free, out in ways:
            side = (rt[0] * out, rt[1] * out)
            if free < -1 / 64:                       # the sink runs past the panel line: a red band
                a, b = sorted((panel, edge))
                cv.area([P(a, o0), P(b, o0), P(b, o1), P(a, o1)], SEV["CRITICAL"], z=5, alpha=0.55, key=f"past{n}{name}", solid=True)
                at = P(b if out > 0 else a, tm)
                forms = [f"{thing} {tc.inch(-free, 32)}\npast the {t}{name} panel" for t in ("", "\n")]
                forms[1] = forms[1].replace(" \n", "\n")
                from_ = ((at, side), (P(b if out > 0 else a, o0), neg(n_in)), (P(b if out > 0 else a, o1), n_in))
                cv.text(forms, lambda _, w, h, gap, at=at, side=side: self.near_spots(at, w, h, gap, side, steps=8) + (
                    self.along(at, n_in, h, gap, (side,), cost=1.5) if slanted else []), fs, SEV["CRITICAL"], pill=True, order=35, home=home,
                        in_cut=True, kind="free", tag=("inside", "past"), more=lambda forms=forms, from_=from_: [
                            s for q, way in from_ for k, words in enumerate(forms) for s in self.leads(q, words, fs, way, 4 * self.pt, True, k)])
                continue
            a, b, words = P(panel, tm), P(edge, tm), tc.inch(max(free, 0), 32)
            numbers.append(self.dimension(
                a, b, f"free{n}{name}", 1.2, words, lambda _, w, h, gap, a=a, b=b, side=side: self.by_dim(a, b, w, h, gap, n_in, side), fs, SINK, HELPS,
                lambda a=a, b=b, words=words: self.leads(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), words, fs, n_in), order=34, home=home, in_cut=True,
                kind="free", tag=("inside", "free")))
        if rim is not None and self.photo:           # on the photo with one of its numbers, open where anything stands
            cv.rim(rim.coords, SINK, 1.1 * self.k, f"rim{n}", (4, 3), numbers)
        if space:                                    # over or under its own arrow, where there is room for both: before the cabinet,
            front, back = min(fr["b0"], o0), max(fr["b1"], o1)                # else behind it
            words = f"{tc.inch(fit['space'], 32)} between the panels · {thing} {tc.inch(fit['sink'], 32)}"

            def spots(_, w, h, gap):
                out = []
                for t, cost in [(front - d, 0.3 * abs(d - 3.0)) for d in (3.0, 3.8, 1.0, 4.8, 6.0)] + [(back + d, 1.5 + 0.3 * d) for d in (1.0, 2.0, 3.0)]:
                    a, b = P(fr["sL"], t), P(fr["sR"], t)
                    if abs(rt[1]) > 0.17:            # a slanted or upright arrow: along it
                        got = self.along(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), rt, h, gap, (neg(n_in), n_in), steps=1)
                    else:
                        got = self.by_dim(a, b, w, h, gap, neg(n_in), rt)
                    for s in got:
                        s.wire, s.how, s.cost = (a, b), "arrow", s.cost + cost
                    out += got
                return out
            cv.text([words, words.replace(" · ", "\n")], spots, fs, SINK, order=1, home=home, lw=1.4 * self.k)

    def panel_room(self, fit, n, home, zoom=False):
        """A customer's sink too close to a side panel (R3f; the shop, 2026-12-26: "the distance from both sides of sink cut out to panels"): how far its
        cut-out is from each panel, the side with too little in the warning's color. zoom: on its own photo, with the panels and the sink's rim."""
        cv, sty, fr, room = self.cv, self.sty, fit["_frame"], fit["room"]
        rt, n_in, tm = fr["rt"], fr["n_in"], fr["tm"]
        if zoom:
            tm = fr["n0"] + 0.72 * (fr["n1"] - fr["n0"])            # the numbers over the pin and the sink's center
            self.zoomed_panels(fit, n, home, tm)
        for name, panel, edge, out in (("left", fr["sL"], fr["c0"], -1), ("right", fr["sR"], fr["c1"], 1)):
            tight, side = tc.round16(room[name]) < tc.round16(room["need"]), (rt[0] * out, rt[1] * out)
            a, b, (size, where) = in_frame(fr, panel, tm), in_frame(fr, edge, tm), tc.panel_gap(room[name])
            forms = [f"{size} past the panel", f"{size}\npast the panel", f"{size} past"] if where == "past" else \
                [size] if zoom or name != room["near"] else [f"{size} to the panel", f"{size}\nto the panel", size]
            fs, col, key = sty["num"] if zoom or tight else sty["small"], OFF if tight else SINK, f"room{n}{name}"

            def spots(_, w, h, gap, a=a, b=b, side=side):            # past the panel, on the arrow's line; else over or under the arrow
                past = [Spot(*off(a, side, w, h, gap + (3 + 6 * step) * self.pt), cost=0.3 * step) for step in range(8)]
                for turn_ in (12, -12, 25, -25, 50, -50):
                    v = turn(side, turn_)
                    past += [Spot(*off(a, v, w, h, gap + (3 + 6 * step) * self.pt), cost=0.4 + abs(turn_) / 60 + 0.3 * step) for step in range(6)]
                return past + [dearer(s, 1.0) for s in self.by_dim(a, b, w, h, gap, n_in, side)]

            def further(mid=midway(a, b), forms=forms, fs=fs, side=side, tight=tight):
                return [s for k, words in enumerate(forms) for s in self.leads(mid, words, fs, side, 2 * self.pt, tight, k)]
            if where == "from":                      # past the panel there is no room to measure across
                cv.arrow(a, b, OFF_LINE if tight else SINK, 1.3 * self.k, key, head=9 if zoom else 6)
            self.lines[key] = LineString([a, b])
            cv.text(forms, spots, fs, col, pill=tight, order=9 if tight else 34, worth=MUST if tight else WANTED, home=home, in_cut=True,
                    own=frozenset([key]), line=OFF_LINE if tight else SINK, tag=("room", key), more=further)

    def zoomed_panels(self, fit, n, home, level):
        """On the zoomed photo of such a sink: its two side panels by name, the space between them before the cabinet, and the sink's rim, dashed, with
        the lip that was counted. What of the rim runs past a panel is red. The rim is open where the two distances run through it (at `level`) and at
        the center lines: no line crosses another."""
        cv, sty, fr, room, wide, thin = self.cv, self.sty, fit["_frame"], fit["room"], 1.6 * self.k, 1.1 * self.k
        rt, n_in, panels = fr["rt"], fr["n_in"], (("left", fr["sL"], fr["s0"], -1), ("right", fr["sR"], fr["s1"], 1))
        between = box(fr["sL"], -1e4, fr["sR"], 1e4)                # along the cabinet, and from its front to the wall: the sink's own frame
        clear = [LineString([(e, -1e4), (e, 1e4)]).buffer(1 / 64) for _, e, _, _ in panels]
        clear += [LineString([(tc.dot(q, rt), tc.dot(q, n_in)) for q in c[k]]).buffer(4 * self.pt) for c in self.off_center() for k in ("pts", "ends")]
        for m, (way, end) in enumerate(((-1, fr["o0"]), (1, fr["o1"]))):
            at = level + way * 9 * self.pt
            half = LineString([(fr["s0"], at), (fr["s0"], end), (fr["s1"], end), (fr["s1"], at)]).difference(unary_union(clear))
            for part, color, lw, dash in ((half.intersection(between), SINK, thin, (4, 3)), (half.difference(between), SEV["CRITICAL"], 1.2 * thin, None)):
                for g in (g for g in getattr(part, "geoms", [part]) if g.geom_type == "LineString" and not g.is_empty):
                    cv.line([in_frame(fr, *q) for q in g.coords], color, lw, z=5, dash=dash, key=f"rim{n}.{m}")
        for name, panel, rim, out in panels:
            under = fr["c0"] < panel < fr["c1"]      # a cut-out past the panel: the line stops at the opening
            for t0, t1 in ((fr["b0"], fr["n0"]), (fr["n1"], fr["b1"])) if under else ((fr["b0"], fr["b1"]),):
                if t1 - t0 > 0.1:
                    cv.line([in_frame(fr, panel, t0), in_frame(fr, panel, t1)], SINK, wide, z=5, key=f"panel{n}{name}")
            lo, hi = panel + out * (wide / 2 + 0.2) * self.pt, rim - out * (0.6 * thin + 0.2) * self.pt
            if (hi - lo) * out > 0.3 * self.pt:      # between the panel and the rim that runs past it: a red band
                front, back = fr["o0"] + thin * self.pt, fr["o1"] - thin * self.pt
                cv.area([in_frame(fr, *q) for q in ((lo, front), (hi, front), (hi, back), (lo, back))], SEV["CRITICAL"], z=4.5, alpha=0.35,
                        key=f"past{n}{name}", solid=True)
            at, side = in_frame(fr, panel, fr["b0"] + 0.2 * (fr["b1"] - fr["b0"])), (rt[0] * out, rt[1] * out)
            cv.text(f"{name}\npanel", lambda _, w, h, gap, at=at, side=side: self.near_spots(at, w, h, gap, side, steps=6), sty["ask"], GREY, weight="normal",
                    order=39, worth=WANTED, home=home, in_cut=True)
        if fit["how"] != "outline":
            # what the rim is made of: the lip begins under the stone (the shop, 2026-12-26: "agent thinks that sink lip starts right from the green line")
            says = f"{tc.inch(room['over'])} reveal + {tc.inch(room['lip'])} lip"
            slanted = min(abs(rt[0]), abs(rt[1])) > 0.17                    # in a corner: the words turned along its front, level ones would lie on it

            def in_cut(_, w, h, gap):                # a tick from the rim to the cut-out's front, else to its back; the words beside it, in the cut-out
                out = []
                for j, (cut, rim, v) in enumerate(((fr["n0"], fr["o0"], n_in), (fr["n1"], fr["o1"], neg(n_in)))):
                    for k, step, d in ((k, step, d) for k in range(9) for step in range(4) for d in (0.0, 2.0, -2.0, 4.0, -4.0)):
                        s, far = fr["c0"] + (0.12 + 0.09 * k) * (fr["c1"] - fr["c0"]), gap + (3 + 5 * step) * self.pt
                        q, deep = in_frame(fr, s + d, cut), h / 2 + far
                        x, y = (q[0] + v[0] * deep, q[1] + v[1] * deep) if slanted else off(q, v, w, h, far)
                        out.append(Spot(x, y, upright(rt) if slanted else 0.0, j + 0.1 * k + 0.2 * abs(d) + 0.3 * step, how="tick",
                                        wire=(in_frame(fr, s, rim), in_frame(fr, s, cut))))
                return out
            cv.text([says, says.replace(" + ", "\n+ ")], in_cut, sty["small"], SINK, order=38, worth=WANTED if slanted else MUST, home=home, in_cut=True,
                    line=SINK, lw=1.3 * self.k, own=frozenset(f"rim{n}.{m}" for m in (0, 1)), tag=("rim", n))
        lip = "as drawn" if fit["how"] == "outline" else "" if room["seen"] and room["given"] else ", " + (
            "reveal and lip" if not room["seen"] and not room["given"] else "reveal" if not room["seen"] else "lip") + " assumed"
        words = f"{tc.inch(room['left'] + fit['cut'] + room['right'])} between the panels · sink {tc.inch(fr['s1'] - fr['s0'])}{' ' * (lip == 'as drawn')}{lip}"
        front = min(fr["b0"], fr["o0"]) - 2.6                       # just before the top's front edge
        a, b, key = in_frame(fr, fr["sL"], front), in_frame(fr, fr["sR"], front), f"space{n}"
        cv.arrow(a, b, SINK, 1.2 * self.k, key, head=10)
        mid = midway(a, b)

        def under(said, w, h, gap):
            dear = float(said == brief)              # no more than the sizes only where that has no room: the heading says what is assumed
            if abs(rt[1]) > 0.17:                    # a slanted or upright arrow: along it
                return self.along(mid, rt, h, gap, (neg(n_in),), steps=5, cost=dear)
            return [Spot(*off((mid[0] + s * rt[0], mid[1] + s * rt[1]), neg(n_in), w, h, gap + (2 + 4 * k) * self.pt), cost=dear + 0.3 * k + 0.1 * abs(s))
                    for k in range(5) for s in (0.0, 2.0, -2.0, 4.0, -4.0)]
        two = words.replace(" · ", "\n")
        brief = two.split(",")[0]
        cv.text(list(dict.fromkeys([words, two, brief])), under, sty["small"], SINK, order=40, worth=WANTED, home=home, own=frozenset([key]))

    def by_dim(self, a, b, w, h, gap, over, side):
        """Spots for a dimension's number: over its arrow, under it, then past its ends."""
        out = []
        for dt in spread(6, 0.08, 0.4):
            q = (a[0] + (b[0] - a[0]) * (0.5 + dt), a[1] + (b[1] - a[1]) * (0.5 + dt))
            for j, v in enumerate((over, neg(over))):
                out += [Spot(*off(q, v, w, h, gap + (2 + 5 * step) * self.pt), cost=abs(dt) * 3 + 0.2 * j + 0.3 * step) for step in range(3)]
        for q, v, cost in ((a, side, 1.0), (b, neg(side), 1.2)):
            out += [Spot(*off(q, v, w, h, gap + (3 + 5 * step) * self.pt), cost=cost + 0.3 * step) for step in range(3)]
        return out

    def along(self, at, d, h, gap, ways, steps=4, cost=0.0):
        """Spots beside a slanted line, the text turned to run along it (direction d), on each side of `ways`."""
        return [Spot(at[0] + v[0] * out, at[1] + v[1] * out, upright(d), cost + 0.2 * j + 0.4 * step) for j, v in enumerate(ways)
                for step in range(steps) for out in [h / 2 + gap + (2 + 4 * step) * self.pt]]

    def setbacks(self):
        """R3s: an arrow from every cut-out and empty sink box to the front edge and to the wall, the distance beside it. Not in front of an
        empty box with a cabinet line: that is the overhang (Task 25), and the edge has it."""
        fs = self.sty["small"]
        for n, r in enumerate(self.res.get("setbacks", [])):
            for name in ("front", "back"):
                v = r[name]
                if v.get("overhang") or self.moot(r["at"]):
                    continue
                if name == "back" and v["edge"].color != "red" and v["min"] >= FAR_BACK:      # the shop, 2026-12-26, on an island: "useless here"
                    continue
                (q, h0), words = v["arrow"], self.setback_words(v)
                d = unit((q[0] - h0[0], q[1] - h0[1]))
                if name == "back" and self.near_wall(r):
                    self.to_the_wall(r, f"wall{n}", q, h0, words)
                    continue
                side, mid = (-d[1], d[0]), ((q[0] + h0[0]) / 2, (q[1] + h0[1]) / 2)
                self.dimension(q, h0, f"set{n}{name}", 1.1, words, lambda _, w, h, gap, q=q, h0=h0, side=side, d=d: self.by_dim(q, h0, w, h, gap, side, d),
                               fs, SET, WANTED / 2, lambda mid=mid, side=side, words=words: self.leads(mid, words, fs, side, pill=True), pill=True,
                               order=33, home=id(r["piece"]), in_cut=True, kind="setback", tag=("inside", "setback"))

    def to_the_wall(self, r, key, q, h0, words):
        """A cut-out too close to the wall behind it (R3w): the distance in the warning's color, "to the wall" with it, so that its pin needs no reading
        (the shop, 2026-12-26). q, h0: its arrow, from the wall to the cut-out. Beside the arrow or past its ends, else along the wall outside."""
        d, fs, forms = unit((q[0] - h0[0], q[1] - h0[1])), self.sty["num"], [f"{words} to the wall", f"{words}\nto the wall", words]
        wall, dear = (-d[1], d[0]), {said: 0.3 * said.count("\n") + 1.0 * (said == words) for said in forms}

        def spots(said, w, h, gap):
            out = self.by_dim(q, h0, w, h, gap, wall, d)
            for s in (0.0, 0.3, -0.3, 0.6, -0.6) if "\n" not in said else ():
                out += self.along((q[0] + s * w * wall[0], q[1] + s * w * wall[1]), wall, h, gap, (d,), steps=5, cost=1.6 + abs(s))
            return [dearer(s, dear[said]) for s in out]
        self.cv.arrow(q, h0, OFF_LINE, 1.3 * self.k, key, head=8)
        self.lines[key] = LineString([q, h0])
        self.cv.text(forms, spots, fs, OFF, pill=True, order=11, home=id(r["piece"]), in_cut=True, own=frozenset([key]), line=OFF_LINE, tag=("wall", key),
                     more=lambda: [s for k, said in enumerate(forms) for s in self.leads(midway(q, h0), said, fs, wall, pill=True, form=k)])

    def near_wall(self, r):
        """Whether the back of this cut-out is too close to the wall behind it (R3w), and the review did not take that back."""
        return bool(r.get("wall")) and not r["wall"]["ok"] and not self.calmed("R3", r["at"])

    @staticmethod
    def setback_words(v):
        """'5 3/4" (left) to 5 13/16" (right)' -> 5 3/4"–5 13/16"."""
        words = tc.setback_short(v)
        for t in (" (left)", " (right)"):
            words = words.replace(t, "")
        return words.replace(" to ", "–")

    def past_setbacks(self):
        """Where a sink's distances to the front edge and to the wall stand when they stand past the ends of their arrows, one shape for all."""
        out, fs, gap = [], self.sty["small"], self.cv.gap_for(self.sty["small"])
        for v in (r[k] for r in self.res.get("setbacks", []) for k in ("front", "back")):
            if not v.get("overhang"):
                (q, h0), (w, h) = v["arrow"], self.cv.size(self.setback_words(v), fs)
                d = unit((q[0] - h0[0], q[1] - h0[1]))
                for x, y in (off(q, d, w, h, gap + 3 * self.pt), off(h0, neg(d), w, h, gap + 3 * self.pt)):
                    out.append(box(x - w / 2, y - h / 2, x + w / 2, y + h / 2).buffer(gap))
        return unary_union(out)

    def off_center(self):
        """R3c: the sinks that stand off the middle of their cabinet, but those the review took back."""
        return [c for c in self.res.get("centers", []) if c["asked"] and self.here(c["at"]) and not self.moot(c["at"])
                and not self.calmed("R3", c["at"])]

    def centers(self, named=False):
        """R3c (Task 80): the center line of such a sink lit up, the middle of its cabinet dashed beside it, and how far apart they are: beside
        the dashed line, away from the other one; in a small sink with no room for it, outside the top with a thin line back, and there beside
        the sink's own distances to the edges, not in their place. named: the two lines have their names (on a zoomed photo)."""
        cv, num, taken = self.cv, self.sty["small" if named else "num"], self.past_setbacks()
        for n, c in enumerate(self.off_center()):
            key, mid, (a, b) = f"center{n}", f"middle{n}", c["ends"]
            line = SEV["WARNING"]                    # thin, so that two lines 3/8" apart are two lines (the shop, 2026-12-26)
            cv.line(c["pts"], line, 0.9 * self.k, z=5, key=key)
            cv.line([a, b], GREY, 0.7 * self.k, z=5, dash=(5, 4), key=mid)
            self.lines[key], back = LineString(c["pts"]), unit((b[0] - a[0], b[1] - a[1]))
            side = (back[1] * (-1 if c["off"] > 0 else 1), -back[0] * (-1 if c["off"] > 0 else 1))      # from the center to the middle, and on
            words = f"{tc.inch(abs(c['off']))} off center"
            forms = [words, words.replace(" off", "\noff"), words.replace(" off ", "\noff\n")]

            def spots(said, w, h, gap, a=a, b=b, side=side, c=c):
                out, tall = [], (0.0, 0.1, 1.0)[said.count("\n")]
                for dt in spread(10, 0.045, 0.45):
                    q = (a[0] + (b[0] - a[0]) * (0.5 + dt), a[1] + (b[1] - a[1]) * (0.5 + dt))
                    t = (q[0] - side[0] * abs(c["off"]), q[1] - side[1] * abs(c["off"]))
                    out += [Spot(*off(q, side, w, h, gap + 3 * self.pt), cost=tall + abs(dt)),
                            Spot(*off(t, neg(side), w, h, gap + 3 * self.pt), cost=tall + 0.6 + abs(dt))]
                return out

            def outside(a=a, b=b, forms=forms, back=back, c=c):
                own, out = min(c["pts"], key=lambda q: tc.dot(q, back)), []          # the front end of the sink's own center line
                for k, said in enumerate(forms[:2]):
                    w, h = cv.size(said, num, pill=True)
                    found = [s for q, v in ((a, neg(back)), (own, neg(back)), (b, back)) for s in self.leads(q, said, num, v, 4 * self.pt, True, k)]
                    boxes = shapely.box(*([getattr(s, i) + d for s in found] for d, i in ((-w / 2, "x"), (-h / 2, "y"), (w / 2, "x"), (h / 2, "y"))))
                    there = shapely.intersects(boxes, taken) | shapely.intersects(lines_of(found), taken)
                    out += [dearer(s, 0.5 * k + 2.0 * t) for s, t in zip(found, there)]
                return out
            if named:                                # each on its own side of the two lines, at one height: behind the cut-out, before it, or in it
                own, slanted = c["pts"][0], min(abs(back[0]), abs(back[1])) > 0.17
                for q, v, words, col in ((a, side, "middle of the cabinet", GREY), (own, neg(side), "center of the sink", OFF)):
                    def names(_, w, h, gap, a=a, b=b, q=q, v=v, back=back, slanted=slanted):
                        out = []
                        for end, way, more in ((b, -1, 0.0), (a, 1, 0.5)):
                            for k, d in enumerate((1.0, 1.6, 2.2, 2.8, -0.8, -1.4, -2.0, 3.4, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0)):
                                up = tc.dot((end[0] - q[0], end[1] - q[1]), back) + way * d
                                at = q[0] + back[0] * up, q[1] + back[1] * up
                                out += self.along(at, back, h, gap, (v,), steps=1, cost=0.1 * k + more) if slanted else \
                                    [Spot(*off(at, v, w, h, gap + 2 * self.pt), cost=0.1 * k + more)]
                        return out
                    cv.text([words, words.replace(" of the ", " of\nthe ")], names, self.sty["ask"], col, weight="normal", order=16, worth=WANTED,
                            home=id(c["piece"]), in_cut=True)
            cv.text(forms, spots, num, OFF, pill=True, order=15, home=id(c["piece"]), in_cut=True, kind="center",
                    line=line, tag=("inside", "center"), more=outside)

    # ---- on a zoomed photo (Task 79)
    def zoomed_overhang(self, r):
        """An overhang that is too short, close up: its cabinet line in sight and named, the edge named, and between the two an arrow with the
        size, beside the finding's pin."""
        cv, sty, sd, depth = self.cv, self.sty, r["side"], r["cab"][0]
        x0, x1, y0, y1 = self.window
        piece = next(p for p in self.pieces if any(s is sd for s in p.sides))
        span = abs(sd.direction[0]) * (x1 - x0) + abs(sd.direction[1]) * (y1 - y0)      # how much of the edge is in sight

        def at(share):                               # on the edge, this share of the picture from its middle; the way out; on the cabinet line
            q, n = self.normal_at(sd, 0.5 + share * span / sd.length)
            return q, n, (q[0] - n[0] * depth, q[1] - n[1] * depth)

        def named(edge):                             # near the picture's end, over the cabinet line or under the edge; level, else along it
            def spots(_, w, h, gap):
                way, d, out = upright(sd.direction), gap + 3 * self.pt, []
                for turned in (0.0, way) if way else (0.0,):
                    along = w if turned else abs(sd.direction[0]) * w + abs(sd.direction[1]) * h
                    for j, share in enumerate(0.5 - (0.5 * along + 3 * gap) / span - 0.05 * k for k in range(8)):
                        for side in (1, -1):
                            q, n, t = at(side * share)
                            q, n = (q, n) if edge else (t, neg(n))
                            x, y = (q[0] + n[0] * (d + h / 2), q[1] + n[1] * (d + h / 2)) if turned else off(q, n, w, h, d)
                            out.append(Spot(x, y, turned, cost=0.3 * j + 0.2 * (side < 0) + 0.5 * bool(turned)))
                return out
            return spots
        for s in piece.cabinet_lines:
            if abs(sd.line.distance(Point(s.mid)) - depth) < 0.3 and abs(tc.dot(s.tangent(False), sd.normal)) < 0.2:
                cv.line(seg_xy(s), SOFT, 2.4, z=4)
        q, n, t = at(0.13)
        cv.arrow(q, t, OFF_LINE, 1.4 * self.k, "size", head=12)
        cv.text(tc.inch(depth), lambda _, w, h, gap: self.by_dim(t, q, w, h, gap, sd.direction, neg(n))[-3:] + self.near_spots(q, w, h, gap, n, steps=8), 30,
                OFF, pill=True, order=1, home=id(piece), own=frozenset(["size"]), tag=("overhang", sd, neg(n)))
        name = sd.name if " " in sd.name else f"{sd.name} edge"
        cv.text("cabinet", named(False), sty["ask"], GREY, weight="normal", order=40, worth=WANTED, home=id(piece), tag=("words", sd))
        cv.text(name, named(True), sty["ask"], OK if sd.color == "green" else GREY, weight="normal", order=41, worth=WANTED, home=id(piece), tag=("words", sd))

    def zoomed_bare(self, r):
        """The top edge past the upper cabinet, red where nothing covers it (R5), close up: the cabinet's line black and named, that bit thick with its
        size over it, the polished end named."""
        cv, sty, p = self.cv, self.sty, r["piece"]
        (q, c), up = r["ends"], r["side"].normal         # where the cabinet ends; the corner
        out = unit((c[0] - q[0], c[1] - q[1]))
        for s in [r["cabinet"]] + [s for s in self.data["segs"] if s.color == "black" and s.kind == "LINE" and s is not r["cabinet"]
                                   and min(math.dist(a, b) for a in (s.p0, s.p1) for b in (r["cabinet"].p0, r["cabinet"].p1)) < 0.05]:
            cv.line(seg_xy(s), EDGE["black"], 2.6, z=5)
        for s in r["down"].segs:
            cv.line(seg_xy(s), colour(s.color), 5.0, z=5)
        cv.line([q, c], EDGE["red"], 6.5, z=6, cap="butt")
        d = 0.5 / 1.0
        a, b = [(e[0] + up[0] * d, e[1] + up[1] * d) for e in (q, c)]
        cv.arrow(a, b, SEV["CRITICAL"], 1.5 * self.k, "size", head=11)
        mid = midway(a, b)
        cv.text(tc.inch(r["length"]), lambda _, w, h, gap: [Spot(*off(mid, up, w, h, gap + (4 + 4 * k) * self.pt), cost=0.3 * k) for k in range(6)]
                + self.near_spots(b, w, h, gap, out, steps=6), 30, SEV["CRITICAL"], pill=True, order=1, own=frozenset(["size"]), tag=("bare", "size"))
        far = (q[0] - out[0] * 3.0, q[1] - out[1] * 3.0)
        cv.text(["upper cabinet", "upper\ncabinet"], lambda _, w, h, gap: [
            Spot(*off((far[0] - out[0] * s, far[1] + 0.13), up, w, h, gap + 3 * self.pt), cost=0.2 * abs(s)) for s in (0.0, 0.7, -0.7, 1.4, -1.4)],
                sty["num"], EDGE["black"], order=3)
        cv.text(["not polished", "not\npolished"], lambda _, w, h, gap: [
            Spot(*off((q[0] + out[0] * s, q[1]), neg(up), w, h, gap + 5 * self.pt), cost=0.2 * abs(s)) for s in (0.0, -0.7, -1.4, -2.1)],
                sty["small"], EDGE["red"], order=4, home=id(p))
        side, what = r["down"], "end" if r["end"].endswith("end") else "side"
        cv.text([f"polished {what}", f"polished\n{what}"], lambda _, w, h, gap: [
            Spot(*off((c[0], c[1] - s), out, w, h, gap + 4 * self.pt), cost=0.1 * s) for s in (1.6, 2.2, 2.8, 3.4)] + self.by_wall(side, w, h, gap),
                sty["small"], OK, order=5)

    def past_seam(self, r):
        """Of an outlet too near to a seam the next piece: what is said right past the seam stands on that one's stone. None at an end: nothing is there."""
        return self.any_home((r["arrow"][1][0] + 0.5 * r["out"][0], r["arrow"][1][1] + 0.5 * r["out"][1])) if r["seam"] else None

    def zoomed_outlet(self, r):
        """An outlet too near to the end of its splash (R9), close up: both thick, the stone between them on an arrow with its size."""
        cv, sty, p, way, past = self.cv, self.sty, r["piece"], r["out"], self.past_seam(r)
        a, b = r["arrow"]

        def along(s):                                # a place on that edge, s inches from the arrow
            return b[0] + abs(way[1]) * s, b[1] + abs(way[0]) * s
        side = min(p.sides, key=lambda s: s.line.distance(Point(b)))
        for s in side.segs:
            if r["seam"]:                            # dashed, as on the big photo, over the faint one
                cv.line(seg_xy(s), STONE, 5.5, z=4.9, solid=False)
                cv.line(seg_xy(s), EDGE["red"], 5.0, z=5, dash=(2.0, 1.3))
            else:
                cv.line(seg_xy(s), colour(s.color), 5.0, z=5)
        cv.arrow(a, b, SEV["CRITICAL"], 1.6 * self.k, "size", head=11)
        mid = midway(a, b)
        cv.text(tc.inch(r["room"]), lambda _, w, h, gap: [
            Spot(*off(along(s), way, w, h, gap + 5 * self.pt), cost=0.2 * abs(s)) for s in (0.0, 0.8, -0.8, 1.6, -1.6)]
                + self.near_spots(mid, w, h, gap, (abs(way[1]), abs(way[0])), steps=8), 30, SEV["CRITICAL"], pill=True, order=1, own=frozenset(["size"]),
                tag=("end", "size"), home=past)
        cv.text("outlet", lambda _, w, h, gap: self.in_shape(r["lp"]["poly"], w, h, gap), sty["num"], TEXT, order=4, home=id(p), in_cut=True)
        name = r["what"].removeprefix("the ") if r["seam"] or r["end"] else "edge"
        cv.text(name, lambda _, w, h, gap: [Spot(*off(along(s), way, w, h, gap + 5 * self.pt), cost=0.1 * abs(s)) for s in (2.0, -2.0, 2.6, -2.6, 3.2)],
                sty["num"], GREY, order=5, home=past)

    def zoomed_splash(self, ends, p):
        """A splash that must grow with a corrected edge, close up: where its end has to be, dashed, and how much further on an arrow."""
        cv, sty = self.cv, self.sty
        for n, (a, b, more) in enumerate(ends):
            sd = min(p.sides, key=lambda s: math.dist(s.middle, a))
            c, e = [(q[0] + b[0] - a[0], q[1] + b[1] - a[1]) for q in (sd.p0, sd.p1)]
            cv.line([sd.p0, c, e, sd.p1], OFF_LINE, 1.2 * self.k, z=5, dash=(3, 2), key=f"grow{n}")
            cv.arrow(a, b, OFF_LINE, 1.4 * self.k, f"more{n}", head=11)
            out = unit((b[0] - a[0], b[1] - a[1]))
            cv.text(f"+{tc.inch(more)}", lambda _, w, h, gap, b=b, out=out: self.near_spots(b, w, h, gap, out, steps=6), sty["num"], OFF, pill=True, order=1,
                    home=id(p), own=frozenset([f"more{n}"]), tag=("splash", p))

    # ---- the pins
    def pins(self):
        """Every finding's number on the very line it is about."""
        rad = self.sty["pin"] * self.pt
        openings = self.openings_of_ranges()
        for i, f in self.marked:
            spots, own, about = self.pin_spots(f, rad)
            for s in spots if f.rule != "R7" and not openings.is_empty else ():
                s.cost += 2.0 * (openings.distance(Point(s.x, s.y)) < rad)      # beside a range's opening rather than in it: its three sizes stand there
            for _, c, r, key in {q[3]: q for q in self.rings}.values():      # beside another finding's ring: on its line rather than nowhere
                inside = math.dist(f.at, c) < r
                if key not in own and (inside or about.distance(Point(c)) < r + 2 * rad and about.length < 4.4 * rad):
                    own.append(key)
                    for s in spots:
                        s.cost += 2.5 * (math.dist((s.x, s.y), c) < r + rad)
                    if inside:                       # its very place is in that ring: right outside it, so that the ring stays in sight
                        spots, about = spots + self.round_ring(f.at, c, r, rad, ((1.0, 0.3),)), unary_union([about, Point(c).buffer(r)])
            pin = self.cv.pin(self.labels.get(i) or f"F{i}", SEV[f.severity], spots, self.sty["pin_fs"], self.sty["pin"], own=frozenset(own),
                              tag=("pin", i, about), line=SEV[f.severity], more=lambda at=f.at, rad=rad: self.pin_leads(at, rad))
            said = self.words.get((f.rule, f.at)) or (self.words.get(f.at) if (f.email or {}).get("asks") == "gap" else None)
            if said is not None:
                said.follow = pin                    # "installation gap ?" stands right beside its own number
            said = self.at_ring.get((f.rule, self.ring_at(f.at)[0]))
            if said is not None:
                said.about.append(pin)

    def pin_leads(self, at, rad):
        """No room at its line at all (Task 83: a small piece with a question at every wall): further out, with a thin line rather than nowhere."""
        out = self.cv.lead_spots(at, 2 * rad, 2 * rad, 3 * self.pt, base=PIN_LEAD)
        for s in out:
            v = unit((s.x - at[0], s.y - at[1]))
            s.wire = (at, (s.x - v[0] * rad, s.y - v[1] * rad))
        return out

    def pin_spots(self, f, rad):
        """(the spots of a finding's pin, the check's lines it may stand on, what it is about: it touches that)."""
        at, here = f.at, Point(f.at)
        near = next((r for r in self.res.get("outlet_ends", []) if math.dist(r["at"], at) < 1e-6), None) if f.rule == "R9" else None
        if near is not None:                         # an outlet too near to the end of its splash: right past that end, the outlet, its arrow and the dashes
            (x, y), dash = near["out"], DASH_PT * self.k * self.pt                                               # of a missing wall line in sight
            d = rad + CLEAR_PT * self.pt + dash * any(ln.distance(here) < 2 * dash for ln in self.dashes.values())
            return [Spot(at[0] + x * d + abs(y) * s, at[1] + y * d + abs(x) * s, cost=0.4 * abs(s) / rad) for s in spread(12, 0.4 * rad, 4 * rad)], [], \
                Point(at).buffer(d)
        p, sd = next(((q, s) for q in self.pieces for s in q.sides if math.dist(s.middle, at) < 1e-6), (None, None))
        ctr, r, key = self.ring_at(at)
        if key:                                      # on its corner's ring; right outside one that it would cover
            return self.round_ring(at, ctr, r, rad, ((0.35, 0.0), (0.8, 0.5)) if r > rad else ((1.0, 0.0),)), [key], Point(ctr).buffer(r).exterior
        if sd is not None:
            return self.pin_on_edge(p, sd, rad, (f.email or {}).get("asks") == "gap")
        key, line = next(((k, ln) for k, ln in self.lines.items() if k.startswith("center") and ln.distance(here) < 0.05), (None, None))
        if line is not None and f.title.startswith(tc.CENTER_TITLE):      # R3c: the center line of a sink, also in its cut-out; on the
            middle = LineString(self.off_center()[int(key[6:])]["ends"])      # middle's too only where the two lie close
            out = self.pin_on_line(line, at, rad)
            return [dearer(s, 2.0 * (middle.distance(Point(s.x, s.y)) < rad)) for s in out], [key, key.replace("center", "middle")], line
        cut = next((h for h in self.every_hole() if h.contains(here)), None)
        if cut is not None and (f.email or {}).get("asks") == "outlets":     # over the outlet that is not at the height of the others, which stays in sight
            b, d = cut.bounds, rad + CLEAR_PT * self.pt
            return [Spot((b[0] + b[2]) / 2, b[3] + d), Spot(b[2] + d, b[3], cost=0.5), Spot(b[0] - d, b[3], cost=0.5), Spot(b[2] + d, (b[1] + b[3]) / 2, cost=0.6),
                    Spot(b[0] - d, (b[1] + b[3]) / 2, cost=0.6)], [], cut
        row = next((r for r in self.res["survey"] if tc.too_close(r.get("fit")) and math.dist(tc.fit_at(r["fit"]), at) < 1e-6), None) if f.rule == "R3" else None
        if row is not None:                          # too close to a panel: in the cut-out, at that side
            fit, cut = row["fit"], row["sink"]["poly"]
            fr, near = fit["_frame"], fit["room"]["near"]
            rt, n_in, out = fr["rt"], fr["n_in"], -1 if near == "left" else 1
            s0, spots = fr["c0" if near == "left" else "c1"] - out * (rad + 3 * self.pt), []
            for t in spread(12, 0.06, 0.4):
                for k in range(4):
                    s, u = s0 - out * k * 0.5 * rad, (fr["n0"] + fr["n1"]) / 2 + (t - 0.12) * (fr["n1"] - fr["n0"])
                    spots.append(Spot(rt[0] * s + n_in[0] * u, rt[1] * s + n_in[1] * u, cost=2 * abs(t) + 0.5 * k))
            return spots, [], cut
        wall = next((r for r in self.res.get("setbacks", []) if self.near_wall(r) and math.dist(r["at"], at) < 1e-6), None) if f.rule == "R3" else None
        if wall is not None and cut is not None:     # too close to the wall: in the cut-out, beside the arrow to it
            q, h0 = wall["back"]["arrow"]
            q, h0 = (q, h0) if cut.distance(Point(q)) <= cut.distance(Point(h0)) else (h0, q)
            v = unit((q[0] - h0[0], q[1] - h0[1]))
            out = [Spot(q[0] + v[0] * d - v[1] * k * 0.5 * rad, q[1] + v[1] * d + v[0] * k * 0.5 * rad, cost=0.12 * abs(k) + 0.5 * j)
                   for j in range(3) for d in [(1 + 0.6 * j) * rad + 3 * self.pt] for k in range(-10, 11)]
            return [s for s in out if cut.contains(Point(s.x, s.y).buffer(rad))] or self.in_shape(cut, 2 * rad, 2 * rad, 2 * self.pt) or [Spot(*at)], [], cut
        if cut is not None:                          # in the middle of its cut-out; one smaller than the pin: right at it
            out = self.in_shape(cut, 2 * rad, 2 * rad, 2 * self.pt)
            b = cut.bounds
            return out or [Spot(*q) for q in (((b[0] + b[2]) / 2, b[3] + rad), ((b[0] + b[2]) / 2, b[1] - rad), (b[2] + rad, (b[1] + b[3]) / 2),
                                              (b[0] - rad, (b[1] + b[3]) / 2), at)], [], cut
        key, line = next(((k, ln) for k, ln in self.lines.items() if ln.distance(here) < 0.05 and (f.rule == "R7" or not k.startswith("range"))),
                         (None, None))               # an open stretch
        rng = next((n for n, x in enumerate(self.res.get("ranges", [])) if f.rule == "R7" and any(LineString(a).distance(here) < 6 for a in x["arrows"])), None)
        if line is None and rng is not None:
            key, line = min(((k, ln) for k, ln in self.lines.items() if k.startswith(f"range{rng}.")), key=lambda t: t[1].distance(here), default=(None, None))
        if line is None:
            near = [LineString(s.points(0.1)) for s in self.data["segs"] if s.kind != "CIRCLE" and s.layer not in tc.ANNOTATION_LAYERS and self.drawn(s)]
            line = next((ln for ln in near if ln.distance(here) < 0.05), None)
        if line is not None:
            return self.pin_on_line(line, at, rad), [key] if key else [], line
        q = next((q for q in self.pieces if q.poly.contains(here)), None)
        shape = q.poly if q is not None else here
        if q is not None and q.kind == "splash":     # a splash that must grow: in it, along its length
            b = q.bbox
            wide, L = b[2] - b[0] >= b[3] - b[1], max(b[2] - b[0], b[3] - b[1])
            return [Spot(at[0] + (t * L if wide else 0), at[1] + (0 if wide else t * L), cost=abs(t) * 3) for t in spread(10, 0.05, 0.45)], [], shape
        out = [Spot(*at)]
        for j in (1, 2, 3):
            out += [Spot(at[0] + v[0] * j * rad, at[1] + v[1] * j * rad, cost=j) for v in (turn((0, 1), a) for a in range(0, 360, 30))]
        return out, [], shape

    def round_ring(self, at, ctr, r, rad, fars):
        """Spots for a pin round a ring, off the stone first: this share of the pin outside its line, at this cost."""
        stone = unary_union([q.poly for q in self.pieces])
        c = min(self.pieces, key=lambda q: q.poly.distance(Point(at))).poly.centroid
        base, out = unit((at[0] - c.x, at[1] - c.y)) if math.dist(at, (c.x, c.y)) > 1e-6 else (0.0, 1.0), []
        for far, more in fars:
            for a in range(0, 360, 15):
                v = turn(base, a)
                x, y = ctr[0] + v[0] * (r + far * rad), ctr[1] + v[1] * (r + far * rad)
                out.append(Spot(x, y, cost=min(a, 360 - a) / 120 + more + (0.7 if stone.intersects(Point(x, y).buffer(rad)) else 0.0)))
        return out

    def pin_on_edge(self, p, sd, rad, asked):
        """On its edge (between the edge and its dashes, touching both), from the middle outwards; at a short one just outside it."""
        dash, L, out = self.dashes.get(id(sd)) if asked else None, sd.length, []
        half = 0.5 * DASH_PT * self.k * self.pt if dash is not None else 0.0
        long = L > 4.4 * rad
        most = max(0.0, 0.5 - 1.25 * rad / L)
        for dt in spread(24, 0.02 if L > 12 * rad else 0.05, most) if long else []:
            q, n = self.normal_at(sd, 0.5 + dt)
            out.append(Spot(q[0] + n[0] * half, q[1] + n[1] * half, cost=abs(dt) * 3))
        d = rad + (2 * half if dash is not None else 0.0)
        for dt in spread(6, 0.1, 0.5):
            q, n = self.normal_at(sd, 0.5 + dt)
            cost = abs(dt) * 2 + (2.0 if long else 0.0)
            out += [Spot(q[0] + n[0] * d, q[1] + n[1] * d, cost=cost), Spot(q[0] - n[0] * rad, q[1] - n[1] * rad, cost=cost + 1.0)]
        for q, e in ((sd.p0, neg(sd.direction)), (sd.p1, sd.direction)) if not long else []:       # past its ends, touching them
            for a in (0, 35, 70):
                v = unit((e[0] * math.cos(math.radians(a)) + sd.normal[0] * math.sin(math.radians(a)),
                          e[1] * math.cos(math.radians(a)) + sd.normal[1] * math.sin(math.radians(a))))
                out.append(Spot(q[0] + v[0] * rad, q[1] + v[1] * rad, cost=1.2 + a / 200))
        if p.outlets:                                # rather not over an outlet beside that edge
            out = [dearer(s, 1.5 * any(lp["poly"].distance(Point(s.x, s.y)) < rad for lp in p.outlets)) for s in out]
        own = [f"dash{id(sd)}"] + [k for k, ln in self.lines.items() if k.startswith("open") and ln.distance(Point(sd.middle)) < 0.05]
        return out, own, unary_union([sd.line, dash]) if dash is not None else sd.line

    def pin_on_line(self, line, at, rad):
        """On a line, at its place first, then along it; a short one: touching it."""
        L, s0, out = line.length, line.project(Point(at)), []
        for j, t in enumerate(spread(12, 1.0, 12)):
            s = s0 + t * rad * 0.7
            if 0 <= s <= L and (L > 3 * rad or not j):
                q = line.interpolate(s).coords[0]
                out.append(Spot(*q, cost=0.25 * abs(t) + (1.5 if L <= 3 * rad else 0.0)))
        a, b = line.coords[0], line.coords[-1]
        d = unit((b[0] - a[0], b[1] - a[1]))
        side = (-d[1], d[0])
        q = line.interpolate(s0).coords[0]
        for a in range(0, 360, 15):                  # touching its place, all round it: beside the line first
            v, cost = turn(side, a), (1.0 if L > 3 * rad else 0.2) + abs(math.sin(math.radians(a))) * 0.5 + (a in range(91, 270)) * 0.1
            out.append(Spot(q[0] + v[0] * rad, q[1] + v[1] * rad, cost=cost))
        return out


def in_frame(fr, s, t):
    """The place on the drawing that is s along a sink's cabinet and t from its front to the wall (the fit's `_frame`)."""
    return fr["rt"][0] * s + fr["n_in"][0] * t, fr["rt"][1] * s + fr["n_in"][1] * t


def midway(p, q):
    return (p[0] + q[0]) / 2, (p[1] + q[1]) / 2


def around(spot, w, h):
    """The box of a level text at a spot."""
    return box(spot.x - w / 2, spot.y - h / 2, spot.x + w / 2, spot.y + h / 2)


def dearer(spot, more):
    """The same spot, dearer."""
    spot.cost += more
    return spot
