"""The sheet of a CNC check: one picture per program.

    the slab, the pieces with their letters and sizes, the cut-outs
    every blade cut in blue, with its slot on the top face in a lighter blue past both ends of the cut
    every waterjet run in red, the pierces as dots
    each step's number, in machine order, small and just beside its own cut (Task 64), with an arrow: the way the tool
    runs there (Task 73); a pierce has none: its dot and the number of the run it starts show it. A number with no room
    within NEAR_CUT of its cut (on the slab's scale) is left to the report, and the key says which
    each cut-out's size inside it, else right beside it; same-size cut-outs in a row share one label (Task 64)
    a mark with its label (F1, F2 ...) at every CRITICAL, WARNING and CHECK that is about a place
    a mitered edge (a tilted cut, the CAM's own drawing of it, or the CNC programmer's word): a purple band just inside it
    (Task 65), with "Miter 45.5°" along it; a seam ("Seam"): the same in teal; his X (exposed) and # (next to an appliance)
    small and grey, one per straight edge; his other words where he wrote them, in quotes (Task 73)
    the stone that comes off the table at a pause: hatched (Task 73)
    on a piece found in one of the templater's drawings, what the template adds: the colour of each of its edges just
    inside the outline, the sink cabinet with the distances from the sink to its panels and to the wall, the radius
    (or "square") at every corner that needs one, "FLIPPED" across a flipped piece, and under its letter the template
    piece it is
    on the right: what the pieces are, those findings in words (and, in grey, a left-over that a slot runs into and that stays
    nearly whole: a NOTE, Task 74), what the operator does, and the key

The same canvas and the same care as the template sheets (26 x 15 in at 150 dpi): never cropped, the frame takes
every line drawn; no text on a line or on another text. The layout of the texts is the template sheets' own
(`Layout`, `put` and `f_marker` of checker/markup.py): every line goes down first, then every text goes where its box
covers no line and no other text, near what it labels, else further out with a thin leader. The tinted areas (slab,
pieces, cut-outs) sit on their own axes underneath, so a text may stand on a tint but never on a line.
"""
from __future__ import annotations

import math
import os
import re
import sys
import textwrap
from dataclasses import dataclass
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (ROOT, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.patches import Circle, PathPatch
from matplotlib.patches import Polygon as Patch
from matplotlib.path import Path
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

import markup as mk                                  # the template sheets: Layout, put, f_marker, text_clashes, cut_count

from cnc import joints, layout, limits, link
from cnc.checks import FREE, _day
from cnc.report import operator_lines, step_counts
from cnc.template import seg_points
from cnc.template_checks import tall_what
from cnc.words import PROGRAMMER, TEMPLATER, cap, clean, dec, inch, listing, plural, poss, size, sent_words, steps_words

W_IN, H_IN, DPI = mk.W_IN, mk.H_IN, mk.DPI
SEV = mk.SEV
BLADE, SLOT, MITER, JET = "#1668c7", "#9cc7f0", "#1a2f9c", "#d62f2f"
PIECE_EDGE, PIECE_FILL = "#30475e", "#eef3f9"
SLAB_EDGE, SLAB_FILL, DROP_FILL = "#8c7b5a", "#f6f1e6", "#e4ddcd"
KEPT, UNCUT, LEFTOVER, TEXT = "#7a7a7a", "#e07000", "#2e7d32", "#222222"
DIMENSION = "#9a9a9a"                            # the CNC programmer's dimensions (Task 49)
MITER_EDGE = "#c218c2"                           # an edge the CNC programmer marked "Miter" (Task 65; the shop, 2026-12-17: "pain
#                                                  those stone edges into pink or purple as it is 45 degree cut")
MITER_PT, MITER_IN_PT = 5.0, 4.0                 # its band: this wide, its middle this far inside the outline
STEP_FS, PIECE_FS, CUTOUT_FS, F_FS = 6.7, 15, 11, 16   # Task 64: the step numbers 70% of their 9.5 pt of before (the shop,
#                                                  2026-12-17: "number of cut can be close to actual cuts with smaller font")
NEAR_CUT = 1.0                                   # in on the slab: a step's number, or a cut-out's size beside it, stands no
#                                                  further from what it names (Task 64: "no leader line longer than about 1"")
SHARES = tuple(sorted((k / 20 for k in range(1, 20)), key=lambda t: (abs(t - 0.5), t)))   # where along its cut a number is
#                                                  looked for: its middle first, then every 5% of its length outwards
RADIUS_NEAR = 2.0                                # in on the slab: a corner's radius stands no further from it (Task 64; kept
#                                                  on the sheet, so a little more room than a step's number)
KEEP_PT = 6.0                                    # pt round the place a finding's mark points at: no text there (10 before
#                                                  Task 64; the close-ups' own)
EDGE_BAND = ("green", "red", "yellow")           # the templater's edge colours, as on the template sheets (mk.EDGE)
BAND_PT, BAND_IN_PT = 4.4, 3.6                   # the band of an edge's colour: this wide, its middle this far inside the outline
OK_C, TPL_C = mk.OH, "#4a5a6a"                   # a corner with its radius; the template piece under a letter
TPL_FS, DIM_FS, MARK_FS = (11.5, 10, 9), 10, 9.5
# ---- Task 73 (the shop, 2026-12-22: "So small arrows next to each cut number is a must"; "I want agent to reflect same text as in
#      asd file - in particular where is the seam line and where is the miter")
ARROWS = (13.0, 9.0)                             # pt long: the arrow beside a step's number, the first try and the second
ARROW_GAP_PT = 1.5                               # between a number's frame and its arrow
ARROW_SHAFT_PT, ARROW_HEAD_PT = 1.5, (5.6, 5.6)  # how thick its line is; its head: long, wide
HEAD_PT = (7.0, 6.4)                             # a head alone, on the cut itself: long, wide
SHORT_RUN = 4.0                                  # in: the label of a cut shorter than this may stand a little past its end
ROUNDS = 6                                       # tries at one arrangement, the numbers that found no place first in the next
SEAM = "#00838f"                                 # an edge he marked "Seam"
MARKS_C, OFF_C, NOTE_C = "#8f8f8f", "#8a8a8a", "#7a5c00"             # his X and #; what is off the table at a pause; his notes
ASIDE_C = "#8a8a8a"                                # the label of a NOTE under the findings (Task 74)
NBSP = chr(160)                                     # a space no line ends at
EDGE_WORD_FS, XMARK_FS, NOTE_FS, OFF_FS = (12, 10.5, 9, 8), 10, (11, 9.5), (11, 10, 9)
NOTE_NEAR = 5.0                                  # in on the slab: a note stands no further from where he wrote it, else on the right


def _extent(res):
    """What the sheet frames: the slab, every outline, every cut and every slot on the top face, whole."""
    lay, st = res["lay"], res["st"]
    xs, ys = [], []

    def take(pts):
        xs.extend(p[0] for p in pts)
        ys.extend(p[1] for p in pts)
    if lay is not None:
        if lay.slab is not None:
            take(lay.slab.exterior.coords)
        for r in st.rings:
            take(r.poly.exterior.coords)
    for s in st.steps:
        take(s.pts)
        take([t for t, _ in s.tips()])
    if not xs:
        return 0.0, 1.0, 0.0, 1.0
    return min(xs), max(xs), min(ys), max(ys)


def sent_line(res) -> str:
    """'sent Dec 21, 3:35 pm · 2nd save' (Task 73): when the program was sent, and that it was sent before."""
    n = res.get("save") or 1
    nth = f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
    said = sent_words(res["prog"].sent)
    return " · ".join(x for x in (f"sent {said}" if said else "", f"{nth} save" if n > 1 else "") if x)


@dataclass
class _Spot:
    """A place for a step's number: the number's middle; the shape of its whole label, its frame with the arrow beside it; the
    arrow, as it is at (0, 0); its short leader, when it stands further than LEADER_PT from its cut."""
    x: float
    y: float
    shape: object = None
    arrow: object = None
    lead: object = None


def _arrow(tail, u, length, lay, head=ARROW_HEAD_PT, shaft=ARROW_SHAFT_PT):
    """An arrow `length` points long from `tail` the way u, its line and its head as one polygon."""
    k = lay.k / lay.ppu
    a, b, w, s = length * k, (length - head[0]) * k, head[1] / 2 * k, shaft / 2 * k
    n = (-u[1], u[0])
    pts = [(0.0, s), (b, s), (b, w), (a, 0.0), (b, -w), (b, -s), (0.0, -s)]
    return Polygon([(tail[0] + u[0] * p + n[0] * q, tail[1] + u[1] * p + n[1] * q) for p, q in pts])


def _with_arrow(w, h, u, length, lay) -> tuple:
    """A number's label, the number's middle at (0, 0) and its arrow ahead of it the way u: (the whole label, the arrow)."""
    out = min(w / 2 / abs(u[0]) if abs(u[0]) > 1e-9 else math.inf, h / 2 / abs(u[1]) if abs(u[1]) > 1e-9 else math.inf)
    out += ARROW_GAP_PT * lay.k / lay.ppu
    arrow = _arrow((u[0] * out, u[1] * out), u, length, lay)
    return unary_union([lay.rect(0.0, 0.0, w, h), arrow]).convex_hull, arrow


def _number_spots(s, lay, w, h, reach, length=0.0, past=False) -> list:
    """Where a step's number may stand (Task 64): just beside its cut, on either side (first the side of what it works
    on), at the middle of the cut first and then further along it; then a little further out each time, never further
    from the cut than `reach`. length: with an arrow this many points long beside it, the two one label (Task 73); 0: the
    number alone. A cut shorter than SHORT_RUN may have its label a little past one of its ends (with an arrow, or `past`).
    [_Spot], the nearest first."""
    line = LineString(s.pts) if len(s.pts) > 1 else None
    if line is None or line.length < 1e-9:
        return []
    home = None
    if s.on:
        c = s.on[0][0].poly.centroid
        home = (c.x, c.y)
    first = lay.gap_for(STEP_FS) + ((1.9 if s.kind == "jet" else 2.3) / 2 + 1.0) / lay.ppu      # past the cut's own line
    ds = [first]
    while ds[-1] + h / 2 <= reach:
        ds.append(ds[-1] + h / 2)
    look = min(0.05, line.length / 4)                # the cut's direction there, from a short stretch of it
    out, made = [], {}                               # the places; the labels, by the way their arrow points

    def add(q, u, n, d):
        """The label whose nearest side stands d from q, on the side n; its middle along the cut is level with q."""
        key = (round(u[0], 4), round(u[1], 4)) if length else None
        if key not in made:
            shape, arrow = _with_arrow(w, h, u, length, lay) if length else (lay.rect(0.0, 0.0, w, h), None)
            corners = list(shape.exterior.coords)
            along = [c[0] * u[0] + c[1] * u[1] for c in corners] if length else [0.0]
            made[key] = arrow, corners, (max(along) + min(along)) / 2, []
        arrow, corners, mid, where = made[key]
        low = min(c[0] * n[0] + c[1] * n[1] for c in corners)
        where.append(len(out))
        out.append(_Spot(q[0] + n[0] * (d - low) - u[0] * mid, q[1] + n[1] * (d - low) - u[1] * mid, arrow=arrow))
    if line.length < SHORT_RUN and (length or past):  # its longest stretch (not its little run in and out), and a little past its ends
        a, b = max(zip(s.pts, s.pts[1:]), key=lambda e: math.dist(*e))
        L = math.dist(a, b)
        u, m = ((b[0] - a[0]) / L, (b[1] - a[1]) / L), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        n = (-u[1], u[0])
        if home is not None and (home[0] - m[0]) * n[0] + (home[1] - m[1]) * n[1] < 0:
            n = (-n[0], -n[1])
        far = L / 2 + (w * abs(u[0]) + h * abs(u[1]) + (length + ARROW_GAP_PT) * lay.k / lay.ppu) / 2 + 0.3
        for d in ds:
            for i in range(int(far / 0.2) + 1):
                for way in (1, -1) if i else (1,):
                    q = (m[0] + u[0] * 0.2 * i * way, m[1] + u[1] * 0.2 * i * way)
                    for k in (1, -1):
                        add(q, u, (n[0] * k, n[1] * k), d)
    else:
        for d in ds:
            for share in SHARES:
                t = share * line.length
                q, a, b = line.interpolate(t), line.interpolate(max(0.0, t - look)), line.interpolate(min(line.length, t + look))
                L = math.dist((a.x, a.y), (b.x, b.y))
                if L < 1e-12:
                    continue
                u = ((b.x - a.x) / L, (b.y - a.y) / L)
                n = (-u[1], u[0])
                if home is not None and (home[0] - q.x) * n[0] + (home[1] - q.y) * n[1] < 0:
                    n = (-n[0], -n[1])
                for k in (1, -1):
                    add((q.x, q.y), u, (n[0] * k, n[1] * k), d)
    for _, corners, _, where in made.values():       # every label's shape, all of one kind at once
        at = np.array([(out[i].x, out[i].y) for i in where])
        for i, g in zip(where, shapely.polygons(np.array(corners)[None] + at[:, None])):
            out[i].shape = g
    near = shapely.distance(np.array([p.shape for p in out], object), line) <= reach + 1e-9 if out else []
    return [p for p, ok in zip(out, near) if ok]     # past a short cut's end and to its side at once can be too far


def _fits(lay, x, y, w, h, fs, near, others, lead=True) -> bool:
    """A label's box at (x, y): on no line and no other text (Layout), in no shape of `others` (a piece or a cut-out it does not
    name), and, when it stands further than LEADER_PT from what it names (`near`), with a clear way for its short leader
    that crosses none of `others` either (lead=False: no leader, so not that far)."""
    box = lay.rect(x, y, w, h)
    if others and shapely.intersects(box, others).any():
        return False
    if not lay.free_shape(box, gap=lay.gap_for(fs)):
        return False
    if box.distance(near) > lay.far:
        if not lead:
            return False
        line = lay.lead_line(near, box)
        return lay.clear(line) and not (others and shapely.intersects(line, others).any())
    return True


def _write(ax, lay, x, y, text, color, fs, near, box=False, weight="bold"):
    """Writes a label at a spot `_fits` found, with its short leader to `near` when it stands further than LEADER_PT."""
    frame = ("round", 0.25) if box else None
    w, h = lay.measure(text, fs, weight, frame)
    mk.put(ax, lay, None, text, color, fs, near=[(x, y)], weight=weight, box=box, ec=color if box else None)
    shape = lay.rect(x, y, w, h)
    if shape.distance(near) > lay.far:
        mk.leader(ax, lay, near, shape, color, 0.0, 0.6 * lay.k)


class _Numbers:
    """Where the steps' numbers go. Task 64 (the shop, 2026-12-17: "this is way too oversaturated pic. You decided to outline
    each cut with arrows and now I cant see anything. Maybe number of cut can be close to actual cuts with smaller font"):
    each small, just beside its own cut, never on a line or another text, never in a piece or cut-out the step does not work
    on (unless nothing else is free: then in the piece across the cut, right beside it, with no leader), and never further
    than NEAR_CUT from its cut on the slab's scale. A pierce has no number: its dot shows it, and the run it starts has the
    number.
    Task 73: each with the arrow of its cut. The lines, the pieces and the cut-outs stay where they are, so every place is
    judged against them once (`spots`); one arrangement after the other is then tried against the texts alone (`plan`)."""

    def __init__(self, lay, st):
        self.lay, self.gap, self.known = lay, lay.gap_for(STEP_FS), {}
        self.steps = [s for s in st.steps if s.kind != "pierce" and len(s.pts) > 1]
        self.shapes = st.pieces + st.cutouts + st.no_cuts + st.layout_only
        self.tree = shapely.STRtree([r.poly for r in self.shapes]) if self.shapes else None

    def _across(self, geoms, foreign):
        """True for each that touches one of the pieces and cut-outs marked in `foreign`."""
        out = np.zeros(len(geoms), bool)
        if self.tree is not None and len(geoms):
            i, j = self.tree.query(geoms, predicate="intersects")
            out[i[foreign[j]]] = True
        return out

    def spots(self, s, length, past=False) -> list:
        """The places of a step's label that are on no line, the best first (_number_spots): those in the stone it works on, or in
        the waste, then those right beside its cut in the stone across it."""
        key = (s.n, length, past)
        if key in self.known:
            return self.known[key]
        lay, cut = self.lay, LineString(s.pts)
        every = _number_spots(s, lay, *lay.measure(str(s.n), STEP_FS, "bold", ("round", 0.25)), max(NEAR_CUT, lay.far), length, past)
        shapes = np.array([p.shape for p in every], object)
        keep = np.flatnonzero(lay.off_lines(shapes, self.gap))
        every, shapes = [every[i] for i in keep], shapes[keep]
        mine = {id(r) for r, _ in s.on} | {id(r.parent) for r, _ in s.on if r.parent is not None}
        foreign = np.array([id(r) not in mine for r in self.shapes], bool)
        far, leads = shapely.distance(shapes, cut) > lay.far, shapely.shortest_line(cut, shapes)
        out = self._across(shapes, foreign) | (far & self._across(leads, foreign))
        for p, away, lead in zip(every, far, leads):
            p.lead = lead if away else None
        self.known[key] = [p for p, x in zip(every, out) if not x] + [p for p, x, away in zip(every, out, far) if x and not away]
        return self.known[key]

    def free(self, p, lines) -> bool:
        """No text, and none of `lines` (the leaders planned so far), in the way of a place."""
        lay = self.lay
        return not (lay.boxes and shapely.dwithin(p.shape, lay.boxes, np.maximum(self.gap, lay.box_gaps)).any()) \
            and not any(shapely.dwithin(p.shape, e, self.gap + hw) for e, hw in lines) and (p.lead is None or lay.clear(p.lead))

    def plan(self, tries, todo=None, lines=(), past=False) -> tuple:
        """Gives each step of `todo` (all, when None) a place, those with the fewest places first. tries: the arrow's length
        beside the number, one try after the other for the steps still without a place (0: the number alone). Nothing is
        drawn: the places are taken in `lay` (`back` frees them). Returns ([(step, _Spot, the arrow's length)], the steps left
        without a place, every leader as (line, half its width))."""
        lay, todo = self.lay, list(self.steps if todo is None else todo)
        placed, lines = [], list(lines)
        for length in tries:
            if not todo:
                break
            boxes, gaps = np.array(lay.boxes, object), np.maximum(self.gap, lay.box_gaps)
            tree = shapely.STRtree(boxes) if len(boxes) else None
            order, left = [], []
            for s in todo:
                spots = self.spots(s, length, past)
                shapes = np.array([p.shape for p in spots], object)
                ok = np.ones(len(spots), bool)
                if tree is not None and len(spots):
                    i, j = tree.query(shapes, predicate="dwithin", distance=float(gaps.max()))
                    ok[i[shapely.dwithin(shapes[i], boxes[j], gaps[j])]] = False
                order.append((int(ok.sum()), s.n, s, [p for p, x in zip(spots, ok) if x]))
            for _, _, s, spots in sorted(order, key=lambda o: o[:2]):
                p = next((p for p in spots if self.free(p, lines)), None)
                if p is None:
                    left.append(s)
                    continue
                lay.add(p.shape, gap=self.gap)
                if p.lead is not None:
                    lines.append((p.lead, 0.3 * lay.k / lay.ppu))
                placed.append((s, p, length))
            todo = left
        return placed, todo, lines

    def back(self, mark: int) -> None:
        """Frees every place taken since `mark` (how many there were then)."""
        del self.lay.boxes[mark:], self.lay.box_gaps[mark:]

    def arrange(self, today) -> tuple | None:
        """Every number with its arrow, and none lost that has room alone (all but the steps of `today`): a step that found no
        place chooses before the others the next time. (placed, left), or None when that does not come out."""
        mark, first = len(self.lay.boxes), []
        for _ in range(ROUNDS):
            ahead = {s.n for s in first}
            placed, left, lines = self.plan(ARROWS + (0.0,), first)
            for todo, tries, past in (([s for s in self.steps if s.n not in ahead], ARROWS + (0.0,), False), (None, (0.0,), True)):
                more, gone, lines = self.plan(tries, left if todo is None else todo, lines, past)
                placed, left = placed + more, gone if todo is None else left + gone
            lost = [s for s in left if s.n not in today]
            if not lost:
                return placed, left
            self.back(mark)
            if all(s.n in ahead for s in lost):
                break
            first += [s for s in lost if s.n not in ahead]
        return None


def _heads(lay, placed) -> dict:
    """Task 73: a number that stands alone has its arrow on the cut itself, a small head beside the number, clear of every
    text: {step: the head}."""
    out, k = {}, lay.k / lay.ppu
    for s, p, length in placed:
        if length:
            continue
        cut = LineString(s.pts)
        half = min(HEAD_PT[0] * k / 2, cut.length / 2)
        t0, step = cut.project(Point(p.x, p.y)), 2.0 * k
        for i in range(int(cut.length / step) + 2):
            for way in (1, -1) if i else (1,):
                t = min(max(t0 + way * i * step, half), cut.length - half)
                a, b = cut.interpolate(max(0.0, t - half)), cut.interpolate(min(cut.length, t + half))
                if a.distance(b) < 1e-9:
                    continue
                u = ((b.x - a.x) / a.distance(b), (b.y - a.y) / a.distance(b))
                q = cut.interpolate(t)
                tail = (q.x - u[0] * HEAD_PT[0] * k / 2, q.y - u[1] * HEAD_PT[0] * k / 2)
                g = _arrow(tail, u, HEAD_PT[0], lay, head=HEAD_PT, shaft=0.0).buffer(0)
                if not (lay.boxes and shapely.dwithin(g, lay.boxes, k).any()) and not any(g.intersects(o) for o in out.values()):
                    out[s.n] = g
                    break
            if s.n in out:
                break
        if s.n not in out:                           # another text or head is on the cut there: right beside the number
            a, b = max(zip(s.pts, s.pts[1:]), key=lambda e: math.dist(*e))
            u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
            x0, y0, x1, y1 = p.shape.bounds
            w, h, size_ = x1 - x0, y1 - y0, ARROW_HEAD_PT[0]
            for v in (u, (-u[0], -u[1]), (-u[1], u[0]), (u[1], -u[0])):
                d = min(w / 2 / abs(v[0]) if abs(v[0]) > 1e-9 else math.inf, h / 2 / abs(v[1]) if abs(v[1]) > 1e-9 else math.inf) + (1.0 + size_ / 2) * k
                g = _arrow((p.x + v[0] * d - u[0] * size_ / 2 * k, p.y + v[1] * d - u[1] * size_ / 2 * k), u, size_, lay, shaft=0.0).buffer(0)
                others = [q for q in lay.boxes if q is not p.shape]
                if lay.off_lines(np.array([g], object), 0.5 * k)[0] and not (others and shapely.dwithin(g, others, k).any()) \
                        and not any(g.intersects(o) for o in out.values()):
                    out[s.n] = g
                    break
    return out


def _draw_numbers(ax, lay, placed) -> None:
    """Draws the numbers where `_numbers_plan` put them, each with its arrow: beside it, else a head on its cut."""
    heads = _heads(lay, placed)
    lay.step_labels = {s.n: p.shape for s, p, _ in placed}
    lay.step_arrows = {s.n: affinity.translate(p.arrow, p.x, p.y) if length else heads.get(s.n) for s, p, length in placed}
    for s, p, length in placed:
        col = JET if s.kind == "jet" else MITER if s.kind == "miter" else BLADE
        lay.n += 1
        ax.text(p.x, p.y, str(s.n), color=col, fontsize=STEP_FS, weight="bold", ha="center", va="center", zorder=7, gid=f"t:{lay.n}",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, lw=1.2 * lay.k, alpha=0.92))
        g = lay.step_arrows[s.n]
        if g is not None:                            # a head on its cut has a thin white rim, so that it shows on the line
            ax.add_patch(Patch(list(g.exterior.coords), closed=True, fc=col, ec="none" if length else "white", lw=0.0 if length else 0.7,
                               zorder=7, gid=f"l:{lay.n}"))
        if p.lead is not None:
            mk.leader(ax, lay, LineString(s.pts), p.shape, col, 0.0, 0.6 * lay.k)


def _angle(u) -> float:
    """How a text that runs along u is turned: -90 to 90 degrees, straight along the sheet when the edge nearly is."""
    a = math.degrees(math.atan2(u[1], u[0]))
    a = a - 180 if a > 90 else a + 180 if a <= -90 else a
    return 0.0 if abs(a) < 1.5 else 90.0 if abs(abs(a) - 90) < 1.5 else a


def _edge_words(job) -> list:
    """Task 73: what is written along the edges: [(Edge, the words, the fullest first, colour)]: "Miter 45.5° · Seam" and the like
    in purple, "Seam" in teal."""
    out = []
    for e in joints.edges(job):
        full = e.words
        out.append((e, [full] + ([full.split(" · ")[0]] if " · " in full else []), MITER_EDGE if e.miter else SEAM))
    return out


def _words_plan(lay, words) -> tuple:
    """Where the words of `_edge_words` go: along their edge, inside the piece, past the edge's band, where the CNC programmer
    wrote them, else further along it; smaller, or less of them, when there is no room. Nothing is drawn, as in _numbers_plan:
    ([(text, x, y, how it is turned, font size, colour)], the edges with no room: their band still shows them)."""
    out, left = [], []
    band, k = (MITER_IN_PT + MITER_PT / 2) * lay.k / lay.ppu, lay.k / lay.ppu
    for e, texts, col in words:
        L, a = e.length, e.line[0]
        if L < 1e-9:
            continue
        u = ((e.line[-1][0] - a[0]) / L, (e.line[-1][1] - a[1]) / L)
        n = layout.inward(e.r.poly, e.line)
        solid, rot = e.r.outline.solid, _angle(u)
        his = next((m["at"] for m in e.r.outline.marks if m["key"] == layout.edge_key(e.line) and m["kind"] in ("miter", "seam")), None)
        t0 = L / 2 if his is None else (his[0] - a[0]) * u[0] + (his[1] - a[1]) * u[1]
        done = None
        for text, fs in ((t, f) for t in texts for f in EDGE_WORD_FS):
            w, h = lay.measure(text, fs, "bold")
            gap = lay.gap_for(fs)
            if w > L:
                continue
            lo, hi, step = w / 2, L - w / 2, max(h, 1.0)
            start = min(max(t0, lo), hi)
            ts = [start] + [t for i in range(1, int(L / step) + 1) for t in (start + i * step, start - i * step) if lo <= t <= hi]
            for d in (band + gap + 2.0 * k + h / 2, band + gap + 2.0 * k + h, band + gap + 2.0 * k + 1.7 * h, band + 0.8 * k + h / 2):
                for t in ts:
                    x, y = a[0] + u[0] * t + n[0] * d, a[1] + u[1] * t + n[1] * d
                    box = lay.rect(x, y, w, h, rot)
                    if solid.contains(box) and lay.free_shape(box, gap=gap):
                        done = (text, x, y, rot, fs, col)
                        lay.add(box, gap=gap)
                        break
                if done:
                    break
            if done:
                break
        if done:
            out.append(done)
        else:
            left.append(e)
    return out, left


def _numbers_and_words(ax, lay, st, words) -> list:
    """Task 73: the words along the edges and the numbers with their arrows, on one sheet. No number that has room alone is
    lost for an arrow or a word: first the words, then the numbers; else the numbers first; else every number as it stands
    without an arrow beside it, with a head on its cut, and the words where room is left. Returns the steps whose numbers
    found no place."""
    numbers, mark = _Numbers(lay, st), len(lay.boxes)
    today = {s.n for s in numbers.plan((0.0,))[1]}   # the numbers alone: these have no room in any case
    numbers.back(mark)
    for words_first in (True, False) if words else (False,):
        if words_first:
            told, lay.left_words = _words_plan(lay, words)
        got = numbers.arrange(today)
        if got is not None:
            break
        numbers.back(mark)
    else:
        words_first = False
        placed, left, lines = numbers.plan((0.0,))
        more, left, _ = numbers.plan((ARROWS[-1], 0.0), left, lines, past=True)
        got = placed + more, left
    if not words_first:
        told, lay.left_words = _words_plan(lay, words)
    for text, x, y, rot, fs, col in told:
        lay.n += 1
        ax.text(x, y, text, color=col, fontsize=fs, weight="bold", rotation=rot, ha="center", va="center", zorder=7, gid=f"t:{lay.n}")
    _draw_numbers(ax, lay, got[0])
    return sorted(s.n for s in got[1])


def _x_marks(ax, lay, st) -> set:
    """Task 73: his X (an exposed, polished edge) and # (an edge next to an appliance), small and grey, one per straight edge and
    none at a rounded corner, where he wrote it or a little further along the edge; left out where there is no room. Returns
    which of the two are on the sheet."""
    shown = set()
    for r in st.pieces + st.cutouts + st.no_cuts + st.layout_only:
        for m in r.outline.marks:
            if m["kind"] not in ("exposed", "appliance") or m["corner"] or len(m["line"]) != 2:
                continue
            a, b = m["line"]
            L = math.dist(a, b)
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            n = (-u[1], u[0])
            t, d = ((m["at"][0] - a[0]) * v[0] + (m["at"][1] - a[1]) * v[1] for v in (u, n))
            side = 1.0 if d >= 0 else -1.0           # his side of the line: the stone of a piece, the drop of a cut-out
            h = lay.measure(m["text"], XMARK_FS, "bold")[1]
            near = [(a[0] + u[0] * q + n[0] * side * e, a[1] + u[1] * q + n[1] * side * e)
                    for i in range(0, 13) for q in ((t,) if i == 0 else (t + i, t - i)) if 0.0 <= q <= L
                    for e in (max(min(abs(d), 1.5), 0.6 * h), 0.6 * h + 1.0)]
            if near and mk.put(ax, lay, None, m["text"], MARKS_C, XMARK_FS, near=near, weight="bold", optional=True) is not None:
                shown.add(m["text"])
    return shown


def _notes_there(ax, lay, lay_, st) -> list:
    """Task 73: his other words, in quotes, where he wrote them; those for the operator stand on the right only. Returns the
    notes with no room there: they are listed on the right."""
    left = []
    labels = " ".join(str(v) for r in st.layout_only for v in (getattr(r, "marked", None) or {}).values()).lower()
    for t in lay_.said:
        if t["operator"] or (labels and clean(t["text"], 60).lower() in labels):
            continue                                 # said on the right, or in the label of the shape he wrote it for
        text = "\n".join(textwrap.wrap(f'"{clean(t["text"], 60)}"', 32))
        x, y = t["at"]
        done = None
        for fs in NOTE_FS:
            near = [(x, y)] + [(x + dx, y + dy) for i in range(1, 9) for dx, dy in ((0, 0.6 * i), (0, -0.6 * i), (0.6 * i, 0), (-0.6 * i, 0))
                               if 0.6 * i <= NOTE_NEAR]
            done = mk.put(ax, lay, None, text, NOTE_C, fs, near=near, weight="normal", optional=True)
            if done is not None:
                break
        if done is None:
            left.append(t["text"])
    return left


def _off_table(ax, lay, job) -> None:
    """Task 73: on the hatched stone, that it is off the table, and after which step: on the largest part with room for it, a
    strip before a piece."""
    whole = [r.poly for r in job.st.pieces]
    for p in job.pauses:
        parts = sorted(p["parts"], key=lambda g: (any(g.intersection(q).area > 0.5 * g.area for q in whole), -g.area))
        texts = [f"off the table at the pause, after step {p['after']}", f"off the table at the pause,\nafter step {p['after']}",
                 f"off the table\nat the pause,\nafter step {p['after']}"]

        def aside(g):                                # in a wide strip a quarter along it: its middle has the words for what lies there
            x0, y0, x1, y1 = g.bounds
            return (x0 + (x1 - x0) / 4, y0 + (y1 - y0) / 4) if x1 - x0 > 2.5 * (y1 - y0) else None
        spot = next(((t, s) for g in parts for t in texts for s in [_inside(lay, g, t, OFF_FS, "normal", False, by=aside(g))] if s is not None and s[2] == 0.0), None) \
            or next(((t, s) for g in parts for t in texts for s in [_inside(lay, g, t, OFF_FS, "normal", True)] if s is not None), None)
        if spot is not None:
            t, (x, y, rot, fs) = spot
            mk.put(ax, lay, None, t, OFF_C, fs, near=[(x, y, rot)], weight="normal", rot=rot, optional=True)


def _hatch(bg, g, **kw) -> None:
    """A shape with its holes, hatched on the axes of the tints."""
    rings = [list(g.exterior.coords)] + [list(q.coords) for q in g.interiors]
    path = Path.make_compound_path(*[Path(q, closed=True) for q in rings])
    bg.add_patch(PathPatch(path, fc="none", lw=0, **kw))


def _round_hole(r) -> bool:
    """A cut-out drawn as one circle, or as arcs round one centre: a round hole."""
    es = list(getattr(r.outline, "edges", None) or [])
    if not es or any(e.kind not in ("arc", "circle") or e.centre is None for e in es):
        return False
    c, rad = es[0].centre, es[0].r
    return all(math.dist(e.centre, c) < 0.01 and abs(e.r - rad) < 0.01 for e in es)


def _in_a_row(rings) -> bool:
    """Cut-outs whose middles lie on one line, each within half its size of it."""
    cs = [r.poly.centroid for r in rings]
    a, b = max(((p, q) for p in cs for q in cs), key=lambda t: t[0].distance(t[1]))
    if a.distance(b) < 1e-6:
        return False
    line = LineString([(a.x, a.y), (b.x, b.y)])
    return all(line.distance(c) <= 0.5 * min(r.outline.own) for c, r in zip(cs, rings))


def _cutout_groups(st) -> list:
    """Task 64: the cut-outs to label, [[Ring, ...]]: those of one piece and one size that lie in a row (a niche's four
    outlets) together, every other one alone; in the order of their names."""
    out, seen = [], set()
    for r in st.cutouts:
        if id(r) in seen:
            continue
        same = [c for c in st.cutouts if id(c) not in seen and c.parent is r.parent and size(*c.outline.own) == size(*r.outline.own)]
        group = same if len(same) > 1 and _in_a_row(same) else [r]
        out.append(group)
        seen.update(id(c) for c in group)
    return out


def _cutout_text(group) -> str:
    """'B1  1 3/8" × 1 3/8"'; four in a row: 'B1–B4: 4 holes 1 3/8" × 1 3/8"'."""
    r = group[0]
    wh = size(*r.outline.own)
    if len(group) == 1:
        return f"{r.label}  {wh}"
    labels = [c.label for c in group]
    ends = [re.fullmatch(r"(.*?)(\d+)", lb) for lb in labels]
    run = all(ends) and len({m.group(1) for m in ends}) == 1 and \
        [int(m.group(2)) for m in ends] == list(range(int(ends[0].group(2)), int(ends[0].group(2)) + len(ends)))
    what = "holes" if all(_round_hole(c) for c in group) else "cut-outs"
    return f"{f'{labels[0]}–{labels[-1]}' if run else listing(labels)}: {len(group)} {what} {wh}"


def _cutout_labels(ax, lay, st) -> list:
    """Task 64: each cut-out's size inside it; where one of a group does not fit, the group's label right beside it (one
    for same-size cut-outs in a row), in its own piece or the waste, never on another cut-out or piece, never further
    than NEAR_CUT from it. Returns the cut-outs whose size found no place: they are left to the report."""
    shapes = st.pieces + st.cutouts + st.no_cuts + st.layout_only
    reach = max(NEAR_CUT, lay.far)
    left = []
    for group in _cutout_groups(st):
        texts = [f"{r.label}  {size(*r.outline.own)}" for r in group]
        inside = [_inside(lay, r.poly, t, (CUTOUT_FS, 9.5), "normal", r.outline.own[1] > 1.4 * r.outline.own[0]) for r, t in zip(group, texts)]
        if all(sp is not None for sp in inside):
            for r, t, (x, y, rot, fs) in zip(group, texts, inside):
                if mk.put(ax, lay, None, t, PIECE_EDGE, fs, near=[(x, y, rot)], weight="normal", rot=rot, optional=True) is None:
                    left.append(r.label)
            continue
        text = _cutout_text(group)
        body = unary_union([r.poly for r in group])
        others = [r.poly for r in shapes if r is not group[0].parent]
        b = body.bounds
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        done = False
        for fs in (CUTOUT_FS, 9.5, 8.5):
            w, h = lay.measure(text, fs, "normal")
            first = lay.gap_for(fs) + 1.5 / lay.ppu
            ds = [first]
            while ds[-1] + h / 2 <= reach:
                ds.append(ds[-1] + h / 2)
            spots = []
            for d in ds:
                spots += [(cx, b[3] + d + h / 2), (cx, b[1] - d - h / 2), (b[0] - d - w / 2, cy), (b[2] + d + w / 2, cy)]
                spots += [(r.poly.centroid.x, y) for r in group for y in (b[3] + d + h / 2, b[1] - d - h / 2)]
            near = body
            spot = next((p for p in spots if _fits(lay, p[0], p[1], w, h, fs, body, others)), None)
            parent = group[0].parent
            if spot is None and parent is not None:  # no room in its piece: just outside the piece, level with the row
                near = parent.poly
                spot = next((p for d in (first, first + 2.0 / lay.ppu, first + 4.0 / lay.ppu) for p in _outside(parent.poly, (cx, cy), w, h, d)
                             if _fits(lay, p[0], p[1], w, h, fs, near, others + [near], lead=False)), None)
            if spot is not None:
                _write(ax, lay, spot[0], spot[1], text, PIECE_EDGE, fs, near, weight="normal")
                done = True
                break
        if not done:
            left += [r.label for r in group]
    return left


def _outside(poly, at, w, h, gap) -> list:
    """Spots for a w x h label just outside a piece, straight above, below, left and right of the point `at` in it, each
    where that line first leaves the piece."""
    out = []
    for v in ((0.0, 1.0), (0.0, -1.0), (-1.0, 0.0), (1.0, 0.0)):
        ray = LineString([at, (at[0] + v[0] * 1e4, at[1] + v[1] * 1e4)])
        hit = ray.intersection(poly.exterior)
        pts = [q for g in getattr(hit, "geoms", [hit]) if not g.is_empty
               for q in ([g] if g.geom_type == "Point" else [Point(c) for c in g.coords])]
        if pts:
            q = min(pts, key=lambda p: p.distance(Point(at)))
            out.append(mk.off((q.x, q.y), v, w, h, gap))
    return out


def _inside(lay, solid, text, sizes, weight, tall, by=None, off=None):
    """Where a label fits inside its own shape: (x, y, rotation, font size), the first size that fits, as near the
    middle of the shape (or the point `by`) as it can be, turned along a tall shape; None when it fits nowhere. off: the
    bands of colour in it, which the label keeps clear of (Task 73)."""
    c = solid.centroid if by is None else Point(by)
    b = solid.bounds
    for fs in sizes:
        w, h = lay.measure(text, fs, weight)
        gap = lay.gap_for(fs)
        room = solid.buffer(-(gap + 1.5 / lay.ppu))
        if off is not None:
            room = room.difference(off)
        if room.is_empty:
            continue
        for rot in ((90.0, 0.0) if tall else (0.0, 90.0)):
            bw, bh = (h, w) if rot else (w, h)
            if bw > b[2] - b[0] or bh > b[3] - b[1]:
                continue
            step = max(min(bw, bh) / 2, 0.25)
            nx, ny = max(1, min(40, int((b[2] - b[0] - bw) / step) + 1)), max(1, min(40, int((b[3] - b[1] - bh) / step) + 1))
            spots = [(b[0] + bw / 2 + (b[2] - b[0] - bw) * (i + 0.5) / nx, b[1] + bh / 2 + (b[3] - b[1] - bh) * (j + 0.5) / ny)
                     for i in range(nx) for j in range(ny)]
            spots.sort(key=lambda q: (round(math.hypot(q[0] - c.x, q[1] - c.y), 3), q))
            for x, y in spots:
                box = lay.rect(x, y, w, h, rot)
                if room.contains(box) and lay.free_shape(box, gap=gap):
                    return x, y, rot, fs
    return None


def _label(ax, lay, shape, at, text, color, sizes, weight="bold", tall=False):
    """Writes a shape's label inside it when it fits, else just outside it with a thin leader (never inside another
    piece). Returns (x, y, rotation, font size) when it stands inside, else None."""
    spot = _inside(lay, shape, text, sizes, weight, tall)
    if spot is not None:
        x, y, rot, fs = spot
        mk.put(ax, lay, (x, y), text, color, fs, near=[(x, y, rot)], weight=weight, rot=rot, lead_color=color)
        return spot
    c = shape.centroid
    mk.put(ax, lay, at, text, color, sizes[-1], near=[(c.x, shape.bounds[3] + 16.0 / lay.ppu), (c.x, shape.bounds[1] - 16.0 / lay.ppu)],
           weight=weight, lead_color=color, target=shape)
    return None


def _by_piece(ax, lay, r, title, st) -> bool:
    """Task 64: a piece's name that has no room inside it, right above or below it (in no other piece or cut-out), with
    no leader. False when there is no such room."""
    b = r.poly.bounds
    cx = (b[0] + b[2]) / 2
    others = [q.poly for q in st.pieces + st.cutouts + st.no_cuts + st.layout_only if q is not r]
    for fs in (12.5, 10.5, 9):
        w, h = lay.measure(title, fs, "bold")
        d = h / 2 + lay.gap_for(fs) + 3.0 / lay.ppu
        for x, y in ((cx, b[3] + d), (cx, b[1] - d)):
            if _fits(lay, x, y, w, h, fs, r.poly, others + [r.poly], lead=False):
                _write(ax, lay, x, y, title, PIECE_EDGE, fs, r.poly)
                return True
    return False


def _one_way(r) -> bool:
    """A piece found in a template, lying one known way round: what the template says of its edges can be drawn on it."""
    m = r.match
    return m is not None and not m.black and len(m.ways) == 1


def _bands(r, inset) -> list:
    """The edges of the template piece laid on a piece of the layout, each moved `inset` into the piece:
    [(colour, [(x, y), ...])]."""
    m, out = r.match, []
    for s in m.piece.segs:
        if s.get("color") not in EDGE_BAND or s.get("kind") == "circle":
            continue
        line = LineString(m.way.pts(seg_points(s)))
        if line.length < 1e-6:
            continue
        for side in (1.0, -1.0):
            g = line.offset_curve(side * inset)
            parts = [q for q in getattr(g, "geoms", [g]) if not q.is_empty and q.length > 1e-6]
            if parts and r.poly.contains(parts[0].interpolate(0.5, normalized=True)):
                out += [(s["color"], list(q.coords)) for q in parts]
                break
    return out


def _moved(line, n, by) -> list:
    """A line's points, each moved `by` the way n."""
    return [(x + n[0] * by, y + n[1] * by) for x, y in line]


def _template_line(r, many) -> str:
    """'The templater: kitchen, top 110 5/8" x 65 5/8"': the template piece a piece is. many: the pieces of this program
    come from more than one template, so each is named in full."""
    t = r.match.template
    return f"{cap(TEMPLATER)}: {clean(t.name if many or not t.area else t.area, 40)}, {r.match.piece.name}"


def draw(res):
    """Draws the sheet. Returns (figure, the drawing's axes, its Layout): the tests look at the axes before it is saved."""
    lay_, st, m, prog = res["lay"], res["st"], res["machine"], res["prog"]
    F = res["findings"]
    marked = [f for f in F if f.level in SEV]
    minx, maxx, miny, maxy = _extent(res)
    span = max(maxx - minx, maxy - miny, 1.0)
    pad = 0.07 * span
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    box = [0.01, 0.03, 0.70, 0.86]
    bg = fig.add_axes(box)                           # the tints: the slab, the pieces, the cut-outs
    ax = fig.add_axes(box)                           # every line and every text
    side = fig.add_axes([0.725, 0.03, 0.265, 0.86])
    for a in (bg, ax, side):
        a.axis("off")
    ax.patch.set_alpha(0.0)
    scale = min(box[2] * W_IN / (maxx - minx + 2 * pad), box[3] * H_IN / (maxy - miny + 2 * pad))   # inches of paper per inch
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    hw, hh = box[2] * W_IN / scale / 2, box[3] * H_IN / scale / 2
    for a in (bg, ax):
        a.set_xlim(cx - hw, cx + hw)
        a.set_ylim(cy - hh, cy + hh)
        a.set_aspect("equal")
    lay = mk.Layout(72 * scale, bounds=(cx - hw, cx + hw, cy - hh, cy + hh), ax=ax)

    # ---- the tints, underneath
    slab = lay_.slab if lay_ is not None else None
    if slab is not None:
        bg.add_patch(Patch(list(slab.exterior.coords), closed=True, fc=SLAB_FILL, ec="none", zorder=0))
    for r in st.pieces:
        bg.add_patch(Patch(list(r.poly.exterior.coords), closed=True, fc=PIECE_FILL, ec="none", zorder=1))
    for r in st.cutouts:
        bg.add_patch(Patch(list(r.poly.exterior.coords), closed=True, fc=DROP_FILL, ec="none", zorder=2))
    told = [r for r in st.rings if r.kind != "cut-out" and _one_way(r)]
    for r in told:                                   # the colour of each edge in the templater's drawing, just inside the outline
        for col, pts in _bands(r, BAND_IN_PT / lay.ppu):
            bg.plot([p[0] for p in pts], [p[1] for p in pts], color=mk.EDGE[col], lw=BAND_PT, alpha=0.5, solid_capstyle="butt", zorder=3)

    joined, band = joints.edges(res["job"]), {}      # Task 73: every mitered edge purple (Task 65: the marked ones), every seam teal,
    for e in joined:                                 # just inside the outline (on an outline not cut here a seam has its word only)
        if not (e.miter or e.r.label):
            continue
        pts = _moved(e.line, layout.inward(e.r.poly, e.line), MITER_IN_PT / lay.ppu)
        bg.plot([p[0] for p in pts], [p[1] for p in pts], color=MITER_EDGE if e.miter else SEAM, lw=MITER_PT, alpha=0.8, solid_capstyle="butt", zorder=4)
        band.setdefault(id(e.r), []).append(LineString(pts).buffer((MITER_PT / 2 + 0.5) / lay.ppu, cap_style="flat"))
    for p in res["job"].pauses:                      # Task 73: what is off the table from a pause on, lightly hatched
        for g in p["parts"]:
            _hatch(bg, g, ec=OFF_C, hatch="////", alpha=0.35, zorder=5)

    # ---- every line, before any text
    def ring(g, **kw):
        x, y = g.exterior.xy
        ax.plot(list(x), list(y), solid_capstyle="round", **kw)
    if slab is not None:
        ring(slab, color=SLAB_EDGE, lw=1.1, zorder=2)
    for d in (lay_.dimensions if lay_ is not None else []):      # the CNC programmer's dimensions, thin grey, as he drew them
        for s in d["segs"]:
            ax.plot([s.p0[0], s.p1[0]], [s.p0[1], s.p1[1]], color=DIMENSION, lw=0.7, zorder=2, solid_capstyle="butt")
    for r in st.no_cuts + st.layout_only:
        ring(r.poly, color=KEPT, lw=1.2, ls=(0, (5, 3)), zorder=2)
    for r in st.pieces + st.cutouts:
        ring(r.poly, color=PIECE_EDGE, lw=1.0, zorder=3)
    for s in st.steps:                               # the slots on the top face, past both ends of each blade cut
        if s.is_blade and s.op.moves:
            (t0, _), (t1, _) = s.tips()
            first, last = s.op.moves[0], s.op.moves[-1]
            ax.plot([t0[0], first.a[0]], [t0[1], first.a[1]], color=SLOT, lw=1.6, zorder=3, solid_capstyle="butt")
            ax.plot([last.b[0], t1[0]], [last.b[1], t1[1]], color=SLOT, lw=1.6, zorder=3, solid_capstyle="butt")
    for s in st.steps:
        if s.kind == "pierce":
            ax.add_patch(Circle(s.start, 2.6 / lay.ppu, fc=JET, ec="white", lw=0.6, zorder=6))
        elif len(s.pts) > 1:
            col, lw = (JET, 1.9) if s.kind == "jet" else (MITER, 2.3) if s.kind == "miter" else (BLADE, 2.3)
            ax.plot([p[0] for p in s.pts], [p[1] for p in s.pts], color=col, lw=lw, zorder=5 if s.kind == "jet" else 4, solid_capstyle="butt")
    for r in st.pieces + st.cutouts:                 # what is left uncut when the program ends (Task 65: but for the little
        for k, line in enumerate(r.uncut):           # stone a switch between the blade and the waterjet leaves)
            if k in getattr(r, "quiet", ()):
                continue
            ax.plot([p[0] for p in line], [p[1] for p in line], color=UNCUT, lw=4.0, zorder=6, solid_capstyle="butt")
    leftovers = [f for f in F if f.rule == "A4" and "width" in f.numbers]                 # Task 73: one finding per left-over
    for f in leftovers:
        n = f.numbers
        x, y, w, h = n["x"], n["y"], n["width"], n["height"]
        ax.plot([x, x + w, x + w, x, x], [y, y, y + h, y + h, y], color=LEFTOVER, lw=1.3, ls=(0, (6, 4)), zorder=2)
    for r in told:                                   # the templater's sink cabinets
        for _, g in link.placed(r.match).boxes:
            if not g.is_empty and g.geom_type == "Polygon":
                ring(g, color=mk.SINK, lw=0.9, ls=(0, (4, 3)), zorder=3)
    dims = []                                        # A1: from each sink to the panels of its cabinet and to the wall behind it
    for s in res["job"].sinks:
        room = s.get("room")
        for what, a, b, d in s["lines"]:
            if math.dist(a, b) < 1e-6:
                continue
            least = limits.SINK_PANEL.get(room) if what == "panel" else s.get("wall_limit")
            short = d - (s.get("allowance") or 0.0) if what == "wall" else d          # from the finished wall (bare studs)
            col = SEV["WARNING"] if least is not None and short < least - limits.UNDER else mk.SET
            ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=1.0, zorder=5, solid_capstyle="butt")
            dims.append((a, b, d, col))

    # ---- the texts: letters first, then the marks of the findings, then the radii, then the steps' numbers (Task 64: each beside
    #      its own cut; a mark's place keeps KEEP_PT clear, so that a number may stand near it)
    for f in marked:                                 # no label on the very spot a mark will point at
        if f.at is not None:
            lay.keepout.append(Point(f.at).buffer(KEEP_PT / lay.ppu))
    lay.shapes = [(r.poly, r.label or f"kept {k}") for k, r in enumerate(st.pieces + st.no_cuts + st.layout_only)]
    many = len({r.match.template.name for r in st.rings if r.match is not None}) > 1
    listed = []                                      # template pieces with no room under their letter: named on the right
    named = {lb: nm for j in getattr(res["job"], "jobs", None) or [] for lb, nm in (j.get("labels") or {}).items()}
    for r in st.pieces:
        w, h = r.outline.own                    # its own size (Task 56), never its box on the slab
        tall = h > 1.4 * w
        title = f"{r.label}  ·  {named[r.label]}" if r.label in named else f"{r.label}  ·  {size(w, h)}"   # Task 58: its name
        rest = named[r.label] if r.label in named else size(w, h)
        off = unary_union(band[id(r)]) if id(r) in band else None
        spot = (_inside(lay, r.outline.solid, title, (PIECE_FS, 12.5, 10.5), "bold", tall, off=off) if off is not None else None) \
            or _inside(lay, r.outline.solid, title, (PIECE_FS, 12.5, 10.5, 9), "bold", tall)
        alone = None                                 # Task 64: no room for its name in it or right by it: its letter there, its name on the right
        if spot is not None:
            mk.put(ax, lay, spot[:2], title, PIECE_EDGE, spot[3], near=[spot[:3]], weight="bold", rot=spot[2], lead_color=PIECE_EDGE)
        elif _by_piece(ax, lay, r, title, st):
            pass                                     # right above or below it, with no leader
        elif (alone := _inside(lay, r.outline.solid, r.label, (PIECE_FS, 12.5, 10.5, 9), "bold", tall)) is not None:
            mk.put(ax, lay, alone[:2], r.label, PIECE_EDGE, alone[3], near=[alone[:3]], weight="bold", rot=alone[2])
        else:                                        # not even its letter: beside it, with a leader, as before
            _label(ax, lay, r.outline.solid, r.outline.at, title, PIECE_EDGE, (PIECE_FS, 12.5, 10.5, 9), tall=tall)
        m = r.match
        line, under = None, None
        if m is not None and not m.black and r.label not in named:
            line = _template_line(r, many)
            if spot is not None:                     # under the letter: the template piece it is, on two lines when one is too long
                x, y, rot, fs = spot
                for text in (line, line.replace(", ", chr(10), 1)):
                    drop = (1.25 + 0.5 * text.count(chr(10))) * fs / lay.ppu
                    under = _inside(lay, r.outline.solid, text, TPL_FS, "normal", tall, by=((x + drop, y) if rot else (x, y - drop)))
                    if under is not None:
                        mk.put(ax, lay, under[:2], text, TPL_C, under[3], near=[under[:3]], weight="normal", rot=under[2])
                        break
        if alone is not None:
            listed.append(f"{r.label} = {rest}" + (f"; {line}" if line else ""))
        elif line and under is None:
            listed.append(f"{r.label} = {line}")
        if m is not None and not m.black and m.flipped and not m.piece.strip:
            _label(ax, lay, r.outline.solid, r.outline.at, "FLIPPED", SEV["CRITICAL"], (40, 30, 22, 16), tall=tall)
    lay.left_cutouts, lay.left_corners = _cutout_labels(ax, lay, st), []  # Task 64: inside, else right beside; a row of the same size, one label
    for r in st.no_cuts + st.layout_only:
        w, h = r.outline.own
        gone = getattr(r, "gone", None)              # stone an earlier program on this slab cut (Task 49)
        cls = (getattr(r, "later", None) or {}).get("cls")             # Task 54's class; Task 58: "later" and its size
        words = (getattr(r, "marked", None) or {}).get("words")        # Task 65: the CNC programmer's own words for it
        what = (clean(words or "For Layout Only", 24) if r.kind == "layout only" else f"{tall_what(r)}, not cut" if r.tall else
                f"cut {_day(gone['sent'])}".strip() if gone else "later" if cls == "still to cut" else
                "taken as cut" if cls == "taken as cut before" else cls if cls == FREE else "no cuts")
        _label(ax, lay, r.poly, r.outline.at, f"{what}  ·  {size(w, h)}", KEPT, (12, 10), weight="normal", tall=h > 1.4 * w)
    for f in leftovers:
        n = f.numbers
        at = (n["x"] + n["width"] / 2, n["y"] + n["height"] / 2)
        mk.put(ax, lay, at, f"left-over  {inch(n['width'])} × {inch(n['height'])}", LEFTOVER, 13, near=[at], weight="normal", lead_color=LEFTOVER)
    if slab is not None:                             # the slab's size, just above the left end of its top edge
        b = slab.bounds
        top = [c for c in slab.exterior.coords if c[1] >= b[3] - 0.5]
        x0 = min(c[0] for c in top)
        txt = f"slab  {size(b[2] - b[0], b[3] - b[1])}" + ("  (drawn by hand)" if lay_.drawn_by_hand() else "")
        w, h = lay.measure(txt, 12, "normal")
        up = h / 2 + lay.gap_for(12) + 3.0 / lay.ppu
        mk.put(ax, lay, (x0, b[3]), txt, SLAB_EDGE, 12, near=[(x0 + w / 2 + k * w / 2, b[3] + up) for k in range(0, 6)], weight="normal",
               lead=False, optional=True)
    shapes, lay.shapes = lay.shapes, []              # a mark may stand on a piece: the nearest free spot, off every line
    for f in marked:
        if f.at is not None:
            mk.f_marker(ax, lay, 0, SimpleNamespace(at=tuple(f.at), piece="", severity=f.level), F_FS, [], (cx, cy), cross=True, txt=f.id)
    for a, b, d, col in dims:                        # A1's distances, each beside its line
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        w, h = lay.measure(inch(d), DIM_FS, "bold")
        u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
        gap = lay.gap_for(DIM_FS) + 2.0 / lay.ppu
        near = [mk.off(mid, (-u[1] * k, u[0] * k), w, h, gap) for k in (1, -1)]
        mk.put(ax, lay, mid, inch(d), col, DIM_FS, near=near, lead_color=col, lead_lw=0.6, target=LineString([a, b]))
    for c in res["job"].corner_marks:                # A9: the radius, or "square", at every corner that needs one
        col = OK_C if c["ok"] else SEV["WARNING"]
        w, h = lay.measure(c["text"], MARK_FS, "bold")
        d = lay.gap_for(MARK_FS) + 3.0 / lay.ppu
        if c.get("inside") is not None:              # all the corners of a cut-out at once: written inside it
            ring_ = c["inside"]
            spot = _inside(lay, ring_.poly, c["text"], (MARK_FS, 8.5), "bold", False, by=(c["at"][0], ring_.poly.bounds[1] + h))
            if spot is not None:
                mk.put(ax, lay, spot[:2], c["text"], col, spot[3], near=[spot[:3]], rot=spot[2])
                continue
        near = [mk.off(c["at"], v, w, h, d) for v in ((0.71, 0.71), (-0.71, 0.71), (0.71, -0.71), (-0.71, -0.71), (1, 0), (-1, 0), (0, 1), (0, -1))]
        if mk.put(ax, lay, tuple(c["at"]), c["text"], col, MARK_FS, near=near, lead_color=col, lead_lw=0.6, always_lead=True,
                  optional=True, reach=RADIUS_NEAR) is None:      # Task 64: never far off on a long leader
            lay.left_corners.append(c["text"])
    lay.left_steps = _numbers_and_words(ax, lay, st, _edge_words(res["job"]))       # Task 64: each beside its own cut, or left to the report
    left_notes = _notes_there(ax, lay, lay_, st) if lay_ is not None else []           # Task 73: his words, the hatched stone's, his X and #
    _off_table(ax, lay, res["job"])
    xmarks = _x_marks(ax, lay, st)
    lay.shapes = shapes

    # ---- the title, and on the right the findings and the key
    c = {lv: sum(1 for f in F if f.level == lv) for lv in SEV}
    sc = step_counts(st)
    fig.text(0.01, 0.962, f"{clean(prog.name, 90)}  —  CNC check {res['version']}", fontsize=24, weight="bold", va="center", color=TEXT)
    kinds = ", ".join(f"{sc[k]} {word}" for k, word in (("blade", "blade"), ("miter", "miter"), ("pierce", "pierce"), ("jet", "waterjet")) if sc[k])
    facts = [sent_line(res),
             (f"{len(st.pieces)} piece{'' if len(st.pieces) == 1 else 's'}, {len(st.cutouts)} cut-out{'' if len(st.cutouts) == 1 else 's'}"
              if lay_ is not None else "no layout with this name"),
             f"{len(st.steps)} step{'' if len(st.steps) == 1 else 's'}" + (f": {kinds}" if kinds else ""),
             f"{inch(res['thickness'])} thick", f"{c['CRITICAL']} critical", f"{c['WARNING']} warning{'' if c['WARNING'] == 1 else 's'}",
             f"{c['CHECK']} check{'' if c['CHECK'] == 1 else 's'}"]
    fig.text(0.01, 0.927, "   ·   ".join(x for x in facts if x), fontsize=15, va="center", color="#333")
    uncut = any(k not in getattr(r, "quiet", ()) for r in st.pieces + st.cutouts for k in range(len(r.uncut)))
    _panel(side, res, marked, bool(st.no_cuts or st.layout_only), uncut, bool(leftovers),
           sc["miter"] > 0, told=bool(told), boxes=any(link.placed(r.match).boxes for r in told), dims=bool(dims),
           corners={bool(c["ok"]) for c in res["job"].corner_marks}, listed=listed, left_steps=lay.left_steps, left_cutouts=lay.left_cutouts,
           left_corners=lay.left_corners, mitered=[e for e in joined if e.miter], seamed=any(not e.miter and e.r.label for e in joined),
           xmarks=xmarks, notes=left_notes)
    return fig, ax, lay


def _fill_text(text: str, wide: int) -> str:
    """The text on lines of `wide` letters; a length and a letter with its count stay on one line: '3 15/16"', 'A (4)'."""
    keep = re.sub(r'(?<=\d) (?=\d+/\d+")|(?<=\b[A-Z]) (?=\(\d+\))', NBSP, text)
    return textwrap.fill(keep, wide).replace(NBSP, " ")


def _few(items, most=10) -> str:
    """'3, 7 and 12'; past `most`, the first ones and how many more."""
    items = list(items)
    return listing(items) if len(items) <= most else f"{', '.join(str(x) for x in items[:most - 2])} and {len(items) - most + 2} more"


def _panel(side, res, marked, kept, uncut, leftover, miter, told=False, boxes=False, dims=False, corners=(), listed=(),
           left_steps=(), left_cutouts=(), left_corners=(), mitered=(), seamed=False, xmarks=(), notes=()):
    """What the pieces are, the findings in words, what the operator does (Task 73), then the key of what is on the sheet, then
    the notes of the layout with no room on the drawing (and the template pieces that had no room under their letters)."""
    st, lay_, F = res["st"], res["lay"], res["findings"]
    tilts = " or ".join(f"{a:g}°" for a in sorted({round(float(s.angle), 1) for s in st.steps if s.kind == "miter" and s.angle}))
    key = [(BLADE, "blade cut; number: its order, arrow: the way the blade runs"), (SLOT, "its slot on the top face, past both ends of the cut")]
    key += [(MITER, f"blade tilted {tilts} (a miter)" if tilts else "miter cut")] if miter else []
    key += [(JET, "waterjet; arrow: the way it runs; dot: a pierce (its run has the number)")]
    if left_steps:                                   # Task 64: no room beside the cut: in the report, never far off on a line
        key += [(TEXT, f"{steps_words(left_steps, 8)}: no room beside the cut, see the report")]
    if left_cutouts:
        key += [(PIECE_EDGE, f"cut-out{'s' if len(left_cutouts) > 1 else ''} {_few(left_cutouts, 8)}: no room for the size, see the report")]
    tilted = [s for s in st.steps if s.kind == "jet" and s.angle]
    for a in sorted({s.angle for s in tilted}):     # Task 62: the waterjet tilted to finish a mitered corner
        ns = [s.n for s in tilted if s.angle == a]
        key += [(JET, f"waterjet at {dec(a)}°: {steps_words(ns)}, tilted to finish a mitered corner")]
    if mitered:                                      # Task 65; Task 73: every mitered edge, not only the marked ones
        at = " or ".join(f"{a:g}°" for a in sorted({e.angle for e in mitered if e.angle}))
        by = f'{PROGRAMMER} marked it "{next((e.word for e in mitered if e.word), "Miter")}"'
        key += [(MITER_EDGE, "purple, inside an edge: mitered (" + " or ".join(x for x in (f"cut at {at}" if at else "", by if any(
            e.word and not e.angle for e in mitered) else "" if at else "the CAM drew it so") if x) + ")")]
    key += [(SEAM, f'teal, inside an edge: a seam ({PROGRAMMER} marked it "Seam")')] if seamed else []
    if xmarks:
        key += [(MARKS_C, " · ".join(w for m, w in (("X", "X: an exposed edge"), ("#", "#: next to an appliance")) if m in xmarks) + f" ({poss(PROGRAMMER)} marks)")]
    key += [(OFF_C, "hatched: off the table at the pause")] if any(p["parts"] for p in res["job"].pauses) else []
    key += [(UNCUT, "orange: outline not cut through at the end")] if uncut else []
    key += [(KEPT, "dashed grey: in the layout, not cut by this program")] if kept else []
    key += [(LEFTOVER, "dashed green: a left-over that can be saved")] if leftover else []
    key += [(mk.EDGE["green"], f"inside a piece: {TEMPLATER}'s edges (green polished, red wall, yellow appliance)")] if told else []
    key += [(mk.SINK, f"dashed blue: {TEMPLATER}'s sink cabinet" + ("; the sink's distances to it and the wall" if dims else ""))] if boxes else []
    if corners:                                      # Task 74: from his marks only the square ones are on the sheet
        key += [(OK_C, 'R ...: a corner that needs a radius has it ("square": it has none)') if True in corners else
                (SEV["WARNING"], '"square": an exposed corner with no radius')]
    bare = sum(t == "square" for t in left_corners)
    key += [(SEV["WARNING"], f'{plural(bare, "more corner is", "more corners are")} "square": no room by it, see the report')] if bare else []
    key += [(OK_C, f"the radius at {plural(len(left_corners) - bare, 'more corner')}: no room by it, see the report")] if len(left_corners) > bare else []
    rest = [clean(s, 84) for s in listed[:6]] + ([f"… and {len(listed) - 6} more pieces"] if len(listed) > 6 else []) + \
           [f'"{clean(s, 60)}"' for s in dict.fromkeys(notes)]
    rest = rest[:9 if listed else 4]
    what, tell = res["job"].what["lines"], operator_lines(res["job"])
    aside = [f for f in F if f.rule == "A4" and f.level == "NOTE"]
    told_ = marked + aside
    jet = next((f.title for f in F if f.rule == "A2" and f.level == "INFO" and (f.numbers or {}).get("kind") == "way out"), None)
    if lay_ is None:
        jet = "No layout with this program's name: only the program and the order of its cuts were checked."
    full = 0.86 * H_IN * 72                          # the panel's height in points
    head = 0.041
    for fs, wrap, row in ((12.5, 50, 0.032), (11.5, 55, 0.030), (10.5, 60, 0.0275), (9.5, 66, 0.025)):
        line, gap = fs * 1.32 / full, 0.5 * fs / full

        def tall(rows, wide):
            """The rows wrapped, and how high they stand together."""
            body = [_fill_text(t, wide) for t in rows]
            return body, sum((b.count("\n") + 1) * line + gap for b in body)
        rows, high = tall([f.title for f in marked], wrap)
        notes_, h_notes = tall([f"Note: {f.title}" for f in aside], wrap)          # Task 74: grey, under the findings
        rows, high = rows + notes_, high + h_notes + (line + gap if aside and not marked else 0.0)
        said, h_said = tall(what, wrap + 5)
        tells, h_tell = tall(tell, wrap + 5)
        jets, h_jet = tall([jet] if jet else [], wrap + 5)
        above = (head + h_said + 0.012 if what else 0.0) + head + h_jet + 0.012
        room = (head + h_tell + 0.012 if tell else 0.0)                          # what stands below the findings: the operator's lines ...
        foot = 0.038 + row * len(key) + (0.05 + 0.026 * len(rest) if rest else 0.0)      # ... the key, and the notes left over
        if above + max(high, line) + room + foot <= 1.0:
            break
    y = 1.0

    def title(t, size=17):
        nonlocal y
        side.text(0, y, t, fontsize=size, weight="bold", va="top", color=TEXT)
        y -= head

    def para(body, color=TEXT, x=0.0):
        nonlocal y
        side.text(x, y, body, fontsize=fs, va="top", color=color)
        y -= (body.count("\n") + 1) * line + gap
    if what:
        title("What this is")
        for b in said:
            para(b + ".")
        y -= 0.012
    title("Findings")
    if not marked:
        para("Nothing critical, no warning.")
    for k, (f, body) in enumerate(zip(told_, rows)):
        if y - (body.count("\n") + 1) * line - gap < h_jet + room + foot + (line if k < len(told_) - 1 else 0.0) - 1e-9:
            para(f"… and {len(told_) - k} more in the full report", "#555")
            break
        note = f.level not in SEV
        side.text(0, y, f.id, fontsize=fs, weight="bold", color="white", va="top", bbox=dict(boxstyle="round,pad=0.25", fc=SEV.get(f.level, ASIDE_C), ec="none"))
        para(body, "#555" if note else TEXT, x=0.1)
    for b in jets:
        para(b, "#555")
    y -= 0.012
    if tell:
        title("For the operator")
        for b in tells:
            para(b)
        y -= 0.012
    y = min(y, foot)
    title("On the sheet", 15)
    y += head - 0.036
    small = min(12, fs + 0.5)
    wide = side.get_window_extent().width
    for col, txt in key:
        side.text(0, y, "■", color=col, fontsize=15 if row > 0.03 else 13, va="top")
        t = side.text(0.07, y, txt, fontsize=small, va="top", color=TEXT)
        long = t.get_window_extent(side.figure.canvas.get_renderer()).width / (0.93 * wide)
        if long > 1.0:                               # a long row a little smaller, never past the sheet's edge
            t.set_fontsize(small / long)
        y -= row
    if rest:
        y -= 0.008
        title("Pieces, and notes in the layout" if listed else "Notes in the layout", 15)
        y += head - 0.034
        for txt in rest:
            side.text(0, y, txt, fontsize=min(11 if listed else 12, small), va="top", color=TEXT)
            y -= 0.026
    side.set_xlim(0, 1)
    side.set_ylim(0, 1)


def sheet(res, out_png) -> dict:
    """Draws the sheet and saves it. Returns what the caller may want to know: the file, and how many lines run past
    the picture's edge (0: nothing is cropped) and how many texts found no free place (0)."""
    fig, ax, lay = draw(res)
    fig.savefig(out_png, **mk.SAVE)
    cut = mk.cut_count(ax)
    forced = lay.crowd["forced"]
    plt.close(fig)
    return dict(png=os.path.basename(out_png), cut=cut, forced=forced)
