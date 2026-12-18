"""The sheet of a CNC check: one picture per program.

    the slab, the pieces with their letters and sizes, the cut-outs
    every blade cut in blue, with its slot on the top face in a lighter blue past both ends of the cut
    every waterjet run in red, the pierces as dots
    each step's number, in machine order, small and just beside its own cut (Task 64); a pierce has none: its dot and
    the number of the run it starts show it. A number with no room within NEAR_CUT of its cut (on the slab's scale) is
    left to the report, and the key says which
    each cut-out's size inside it, else right beside it; same-size cut-outs in a row share one label (Task 64)
    a mark with its label (F1, F2 ...) at every CRITICAL, WARNING and CHECK that is about a place
    an edge the CNC programmer marked "Miter" in the layout: a purple band just inside it (Task 65), on a piece this
    program cuts and on an outline it does not
    on a piece found in one of the templater's drawings, what the template adds: the colour of each of its edges just
    inside the outline, the sink cabinet with the distances from the sink to its panels and to the wall, the radius
    (or "square") at every corner that needs one, "FLIPPED" across a flipped piece, and under its letter the template
    piece it is
    on the right: those findings in words, and the key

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
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (ROOT, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import shapely
from matplotlib.patches import Circle
from matplotlib.patches import Polygon as Patch
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

import markup as mk                                  # the template sheets: Layout, put, f_marker, text_clashes, cut_count

from cnc import layout, limits, link
from cnc.checks import _day
from cnc.report import step_counts
from cnc.template import seg_points
from cnc.template_checks import tall_what
from cnc.words import PROGRAMMER, TEMPLATER, cap, clean, dec, inch, listing, plural, size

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


def _number_spots(s, lay, w, h, reach):
    """Where a step's number may stand (Task 64): just beside its cut, on either side (first the side of what it works
    on), at the middle of the cut first and then further along it; then a little further out each time, never further
    from the cut than `reach`. [(x, y)], the nearest first."""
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
    out = []
    for d in ds:
        for share in SHARES:
            t = share * line.length
            q, a, b = line.interpolate(t), line.interpolate(max(0.0, t - look)), line.interpolate(min(line.length, t + look))
            L = math.dist((a.x, a.y), (b.x, b.y))
            if L < 1e-12:
                continue
            n = (-(b.y - a.y) / L, (b.x - a.x) / L)
            if home is not None and (home[0] - q.x) * n[0] + (home[1] - q.y) * n[1] < 0:
                n = (-n[0], -n[1])
            for k in (1, -1):
                out.append(mk.off((q.x, q.y), (n[0] * k, n[1] * k), w, h, d))
    return out


def _fits(lay, x, y, w, h, fs, near, others, lead=True) -> bool:
    """A label's box at (x, y): on no line and no other text (Layout), in no shape of `others` (a piece or a cut-out it
    does not name), and, when it stands further than LEADER_PT from what it names (`near`), with a clear way for its
    short leader that crosses none of `others` either (lead=False: no leader, so not that far)."""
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


def _numbers(ax, lay, st) -> list:
    """Task 64 (the shop, 2026-12-17: "this is way too oversaturated pic. You decided to outline each cut with arrows and
    now I cant see anything. Maybe number of cut can be close to actual cuts with smaller font"): each step's number,
    small, just beside its own cut, never on a line or another text, never in a piece or cut-out the step does not work
    on (unless nothing else is free: then in the piece across the cut, right beside it, with no leader), and never
    further than NEAR_CUT from its cut on the slab's scale. A pierce has no number: its dot shows it, and the run it
    starts has the number. The steps with the fewest places go first. Returns the steps whose numbers found no place:
    they are left to the report."""
    reach = max(NEAR_CUT, lay.far)
    shapes = st.pieces + st.cutouts + st.no_cuts + st.layout_only
    plans = []
    for s in st.steps:
        if s.kind == "pierce" or len(s.pts) < 2:
            continue
        w, h = lay.measure(str(s.n), STEP_FS, "bold", ("round", 0.25))
        mine = {id(r) for r, _ in s.on} | {id(r.parent) for r, _ in s.on if r.parent is not None}
        others = [r.poly for r in shapes if id(r) not in mine]
        cut = LineString(s.pts)
        every = _number_spots(s, lay, w, h, reach)
        own = [p for p in every if _fits(lay, p[0], p[1], w, h, STEP_FS, cut, others)]
        spots = [(p, others, True) for p in own] + [(p, [], False) for p in every if p not in own
                                                    and _fits(lay, p[0], p[1], w, h, STEP_FS, cut, [], lead=False)]
        plans.append((len(spots), s.n, s, w, h, cut, spots))
    left = []
    for _, n, s, w, h, cut, spots in sorted(plans, key=lambda p: (p[0], p[1])):
        spot = next((p for p, others, lead in spots if _fits(lay, p[0], p[1], w, h, STEP_FS, cut, others, lead=lead)), None)
        if spot is None:
            left.append(n)
            continue
        col = JET if s.kind == "jet" else MITER if s.kind == "miter" else BLADE
        _write(ax, lay, spot[0], spot[1], str(n), col, STEP_FS, cut, box=True)
    return sorted(left)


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


def _inside(lay, solid, text, sizes, weight, tall, by=None):
    """Where a label fits inside its own shape: (x, y, rotation, font size), the first size that fits, as near the
    middle of the shape (or the point `by`) as it can be, turned along a tall shape; None when it fits nowhere."""
    c = solid.centroid if by is None else Point(by)
    b = solid.bounds
    for fs in sizes:
        w, h = lay.measure(text, fs, weight)
        gap = lay.gap_for(fs)
        room = solid.buffer(-(gap + 1.5 / lay.ppu))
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


def miter_bands(r, inset) -> list:
    """Task 65: the edges of an outline the CNC programmer marked "Miter", each moved `inset` into the outline:
    [[(x, y), ...]]."""
    out = []
    for m in getattr(r.outline, "miters", None) or []:
        n = layout.inward(r.poly, m["line"])
        out.append([(x + n[0] * inset, y + n[1] * inset) for x, y in m["line"]])
    return out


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

    mitered = [r for r in st.pieces + st.no_cuts + st.layout_only if getattr(r.outline, "miters", None)]
    for r in mitered:                                # Task 65: the edges marked "Miter" in the layout, purple, just inside the outline
        for pts in miter_bands(r, MITER_IN_PT / lay.ppu):
            bg.plot([p[0] for p in pts], [p[1] for p in pts], color=MITER_EDGE, lw=MITER_PT, alpha=0.8, solid_capstyle="butt", zorder=4)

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
    leftover = next((f for f in F if f.rule == "A4" and "width" in f.numbers), None)
    if leftover is not None:
        n = leftover.numbers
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
        spot = _inside(lay, r.outline.solid, title, (PIECE_FS, 12.5, 10.5, 9), "bold", tall)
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
                "taken as cut" if cls == "taken as cut before" else "no cuts")
        _label(ax, lay, r.poly, r.outline.at, f"{what}  ·  {size(w, h)}", KEPT, (12, 10), weight="normal", tall=h > 1.4 * w)
    if leftover is not None:
        n = leftover.numbers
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
    lay.left_steps = _numbers(ax, lay, st)           # Task 64: each beside its own cut, or left to the report
    lay.shapes = shapes

    # ---- the title, and on the right the findings and the key
    c = {lv: sum(1 for f in F if f.level == lv) for lv in SEV}
    sc = step_counts(st)
    fig.text(0.01, 0.962, f"{clean(prog.name, 90)}  —  CNC check {res['version']}", fontsize=24, weight="bold", va="center", color=TEXT)
    kinds = ", ".join(f"{sc[k]} {word}" for k, word in (("blade", "blade"), ("miter", "miter"), ("pierce", "pierce"), ("jet", "waterjet")) if sc[k])
    facts = [f"sent {prog.sent}" if prog.sent else None,
             (f"{len(st.pieces)} piece{'' if len(st.pieces) == 1 else 's'}, {len(st.cutouts)} cut-out{'' if len(st.cutouts) == 1 else 's'}"
              if lay_ is not None else "no layout with this name"),
             f"{len(st.steps)} step{'' if len(st.steps) == 1 else 's'}" + (f": {kinds}" if kinds else ""),
             f"{inch(res['thickness'])} thick", f"{c['CRITICAL']} critical", f"{c['WARNING']} warning{'' if c['WARNING'] == 1 else 's'}",
             f"{c['CHECK']} check{'' if c['CHECK'] == 1 else 's'}"]
    fig.text(0.01, 0.927, "   ·   ".join(x for x in facts if x), fontsize=15, va="center", color="#333")
    uncut = any(k not in getattr(r, "quiet", ()) for r in st.pieces + st.cutouts for k in range(len(r.uncut)))
    _panel(side, res, marked, bool(st.no_cuts or st.layout_only), uncut, leftover is not None,
           sc["miter"] > 0, told=bool(told), boxes=any(link.placed(r.match).boxes for r in told), dims=bool(dims),
           corners=bool(res["job"].corner_marks), listed=listed, left_steps=lay.left_steps, left_cutouts=lay.left_cutouts,
           left_corners=lay.left_corners, mitered=bool(mitered))
    return fig, ax, lay


def _few(items, most=10) -> str:
    """'3, 7 and 12'; past `most`, the first ones and how many more."""
    items = list(items)
    return listing(items) if len(items) <= most else f"{', '.join(str(x) for x in items[:most - 2])} and {len(items) - most + 2} more"


def _panel(side, res, marked, kept, uncut, leftover, miter, told=False, boxes=False, dims=False, corners=False, listed=(),
           left_steps=(), left_cutouts=(), left_corners=(), mitered=False):
    """The findings in words, then the key of what is on the sheet, then the notes written in the layout (and the template
    pieces that had no room under their letters)."""
    key = [(BLADE, "blade cut"), (SLOT, "its slot on the top face, past both ends of the cut")]
    key += [(MITER, "miter cut")] if miter else []
    key += [(JET, "waterjet run; dot: a pierce (its run has the number)"), (TEXT, "the numbers: the order of the cuts, each beside its cut")]
    if left_steps:                                   # Task 64: no room beside the cut: in the report, never far off on a line
        key += [(TEXT, f"step{'s' if len(left_steps) > 1 else ''} {_few(left_steps)}: no room beside the cut, see the report")]
    if left_cutouts:
        key += [(PIECE_EDGE, f"cut-out{'s' if len(left_cutouts) > 1 else ''} {_few(left_cutouts, 8)}: no room for the size, see the report")]
    tilted = [s for s in res["st"].steps if s.kind == "jet" and s.angle]
    for a in sorted({s.angle for s in tilted}):     # Task 62: the waterjet tilted to finish a mitered corner
        ns = [s.n for s in tilted if s.angle == a]
        key += [(JET, f"waterjet at {dec(a)}°: step{'s' if len(ns) > 1 else ''} {listing(ns)}, tilted to finish a mitered corner")]
    key += [(MITER_EDGE, f'purple, inside an edge: {PROGRAMMER} marked it "Miter" (45°)')] if mitered else []     # Task 65
    key += [(UNCUT, "orange: outline not cut through at the end")] if uncut else []
    key += [(KEPT, "dashed grey: in the layout, not cut by this program")] if kept else []
    key += [(LEFTOVER, "dashed green: a left-over that can be saved")] if leftover else []
    key += [(mk.EDGE["green"], f"inside a piece: {TEMPLATER}'s edges (green polished, red wall, yellow appliance)")] if told else []
    key += [(mk.SINK, f"dashed blue: {TEMPLATER}'s sink cabinet" + ("; the sink's distances to it and the wall" if dims else ""))] if boxes else []
    key += [(OK_C, 'R ...: a corner that needs a radius has it ("square": it has none)')] if corners else []
    key += [(OK_C, f"the radius at {plural(len(left_corners), 'more corner')}: no room by it, see the report")] if left_corners else []
    lay_ = res["lay"]
    notes = [f'"{clean(s, 60)}"' + (f" ×{n}" if n > 1 else "") for s, n in (lay_.notes if lay_ is not None else [])]
    notes = [clean(s, 84) for s in listed[:6]] + ([f"… and {len(listed) - 6} more pieces"] if len(listed) > 6 else []) + notes
    full = 0.86 * H_IN * 72                          # the panel's height in points
    for fs, wrap in ((12.5, 50), (11, 58), (9.5, 66)):
        rows = [textwrap.fill(f.title, wrap) for f in marked]
        need = sum(r.count("\n") + 1 for r in rows) * fs * 1.32 + len(rows) * fs * 0.5
        if need <= full * 0.66:
            break
    line = fs * 1.32 / full
    y = 1.0
    side.text(0, y, "Findings", fontsize=18, weight="bold", va="top", color=TEXT)
    y -= 0.045
    shown = notes[:9 if listed else 4]
    room = 0.07 + 0.032 * len(key) + (0.06 + 0.026 * len(shown) if notes else 0.0)
    for k, (f, body) in enumerate(zip(marked, rows)):
        h = (body.count("\n") + 1) * line + 0.5 * fs / full
        if y - h < room:
            side.text(0, y, f"… and {len(marked) - k} more in the full report", fontsize=fs, va="top", color="#555")
            y -= 1.5 * line
            break
        side.text(0, y, f.id, fontsize=fs, weight="bold", color="white", va="top", bbox=dict(boxstyle="round,pad=0.25", fc=SEV[f.level], ec="none"))
        side.text(0.1, y, body, fontsize=fs, va="top", color=TEXT)
        y -= h
    if not marked:
        side.text(0, y, "Nothing at critical, warning or check.", fontsize=13, va="top", color="#333")
        y -= 0.04
    if lay_ is None:
        side.text(0, y, textwrap.fill("No layout with this program's name: only the program and the order of its cuts were checked.", 52),
                  fontsize=12.5, va="top", color="#555")
        y -= 0.06
    y = min(y - 0.02, room)
    side.text(0, y, "On the sheet", fontsize=15, weight="bold", va="top", color=TEXT)
    y -= 0.036
    for col, txt in key:
        side.text(0, y, "■", color=col, fontsize=15, va="top")
        side.text(0.07, y, txt, fontsize=12, va="top", color=TEXT)
        y -= 0.032
    if notes:
        y -= 0.012
        side.text(0, y, "Pieces, and notes in the layout" if listed else "Notes in the layout", fontsize=15, weight="bold", va="top", color=TEXT)
        y -= 0.036
        for txt in shown:
            side.text(0, y, txt, fontsize=11 if listed else 12, va="top", color=TEXT)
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
