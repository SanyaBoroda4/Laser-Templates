"""Where the texts of the CNC check's pictures go (cnc/picture.py: the sheet; cnc/closeups.py: the close-ups for the chat).

Every line goes down first, then every text goes where its box covers no line and no other text, near what it labels, else
further out with a thin leader (Layout, put, f_marker); text_clashes() and cut_count() check a drawn picture. It was the template
pictures' own code until Task 76 (2026-12-23), when those got a new look and a planner of their own (checker/canvas.py). The CNC
pictures stay as the shop knows them, so it moved here word for word.
"""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import numpy as np
import shapely
from matplotlib.patches import FancyArrowPatch
from matplotlib.text import Text
from matplotlib.transforms import Bbox
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points, unary_union

W_IN, H_IN, DPI = 26, 15, 150
EDGE = {"green": "#139a13", "red": "#d42020", "yellow": "#c9a000", "black": "#2a2a2a", "blue": "#1f4fd1"}
SEV = {"CRITICAL": "#c00000", "WARNING": "#e07000", "CHECK": "#6a3fb5"}
OH = "#0b6b0b"                       # a corner drawn with its radius
SINK = "#1f4fd1"
SET = "#00838f"                      # the distance from a cut-out to the wall
SAVE = dict(dpi=DPI, metadata={"Software": None})      # the same drawing gives the same file
MARGIN_PT = 2.5                      # every text keeps this clear of every line and every other text
LEADER_PT = 8.0                      # a text further than this from what it labels gets a thin leader to it


def _shape(pts, filled):
    """A drawn path as a shape: filled (an arrow head, a band) as an area, otherwise as a line."""
    if filled and len(pts) >= 3:
        g = Polygon(pts)
        return g if g.is_valid else g.buffer(0)
    return LineString(pts) if len(pts) >= 2 else None


def text_clashes(ax, tol=0.5, rel=None):
    """The check, on a drawn sheet: every text whose box, as the renderer lays it out (its frame included),
    crosses a drawn line (an edge, a cabinet or wall line, a box, a cut-out, an arrow, a leader, a ring, a band; each
    with its own width) or another text's box, in pixels. A text's own leader does not count against it: put() tags
    both (gid t:n and l:n); on an untagged sheet, a line that starts or ends in the text's box is taken for its leader.
    rel (an email picture's drawing, Task 21): a text must also keep that share of its size clear of every line and of
    every other text (two texts: the larger of their two margins). Returns [(text, 'line' or 'text', the other artist)]."""
    fig = ax.figure
    fig.canvas.draw()                                        # lays the text frames and the arrows out
    r = fig.canvas.get_renderer()
    view = ax.get_window_extent(r)
    px = fig.dpi / 72                                        # pixels per point
    texts = []
    for t in ax.texts:
        if not t.get_visible() or not t.get_text().strip():
            continue
        bb = t.get_window_extent(r)
        frame = t.get_bbox_patch()
        if frame is not None:
            bb = Bbox.union([bb, frame.get_window_extent(r)])
        if bb.x1 < view.x0 or bb.x0 > view.x1 or bb.y1 < view.y0 or bb.y0 > view.y1:
            continue                                         # off the drawing: not shown
        rot = t.get_rotation() % 180
        if min(rot % 90, 90 - rot % 90) > 1:                 # an angled text: its own turned rectangle, not the frame round it
            t.set_rotation(0)
            w, h = t.get_window_extent(r).width, t.get_window_extent(r).height
            t.set_rotation(rot)
            cx, cy, a = (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, math.radians(rot)
            pts = [(cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a))
                   for dx, dy in ((-w / 2 + tol, -h / 2 + tol), (w / 2 - tol, -h / 2 + tol), (w / 2 - tol, h / 2 - tol), (-w / 2 + tol, h / 2 - tol))]
            texts.append((t, Polygon(pts)))
        else:
            texts.append((t, shapely.box(bb.x0 + tol, bb.y0 + tol, bb.x1 - tol, bb.y1 - tol)))
    lines = []
    for ln in ax.lines:
        xy = ln.get_transform().transform(ln.get_xydata())
        xy = xy[np.isfinite(xy).all(axis=1)]
        if ln.get_visible() and len(xy) >= 2:
            lines.append((ln, LineString(xy), ln.get_linewidth() * px / 2))
    for pa in ax.patches:
        if not pa.get_visible():
            continue
        path = pa.get_transform().transform_path(pa.get_path())
        filled = pa.get_fill() and pa.get_facecolor()[3] > 0
        for pts in path.to_polygons(closed_only=False):
            g = _shape(pts, filled)
            if g is not None:
                lines.append((pa, g, pa.get_linewidth() * px / 2))
    out = []
    margin = [t.get_fontsize() * rel * px if rel else 0.0 for t, _ in texts]
    for k, (t, poly) in enumerate(texts):
        own = poly.buffer(2.0)
        gid = t.get_gid() or ""
        for art, g, hw in lines:
            if gid.startswith("t:"):                         # tagged: its own leaders carry the same number
                if (art.get_gid() or "") == "l:" + gid[2:]:
                    continue
            elif isinstance(g, LineString) and any(own.contains(Point(q)) for q in (g.coords[0], g.coords[-1])):
                continue                                     # untagged (an older sheet): a line starting at it is its leader
            if shapely.dwithin(poly, g, hw + margin[k]):
                out.append((t, "line", art))
                break
        for j, (u, other) in enumerate(texts[k + 1:], k + 1):
            if poly.intersects(other) or (rel and shapely.dwithin(poly, other, max(margin[k], margin[j]))):
                out.append((t, "text", u))
    return out


def cut_count(ax, tol=1e-6):
    """How many lines drawn on the axes run past its edges (Task 22: a picture never cuts through anything drawn)."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    n = 0
    for ln in ax.lines:
        xy = np.asarray(ln.get_xydata(), float)
        if len(xy) and (xy[:, 0].min() < x0 - tol or xy[:, 0].max() > x1 + tol or xy[:, 1].min() < y0 - tol or xy[:, 1].max() > y1 + tol):
            n += 1
    return n


def neg(v):
    return (-v[0], -v[1])


class Layout:
    """Where the texts go (the shop, 2026-12-10: "figures and text should never overlay with any lines").
    Obstacles: every line drawn on the axes so far, read from the axes whenever a spot is looked for (edges, cabinet and
    wall lines, sink boxes, cut-outs, arrows, leaders, rings, bands; each with its own width), and every text placed.
    A spot is free when the text's box stays on the sheet and keeps MARGIN_PT (times k) clear of all of them."""

    def __init__(self, ppu, bounds=None, ax=None, k=1.0, rel=None):
        self.ppu = ppu                               # points per drawing inch
        self.bounds = bounds                         # (x0, x1, y0, y1): a box must stay on the sheet
        self.ax = ax                                 # the lines drawn on it are obstacles
        self.k = k                                   # how much bigger than on the sheet things are drawn
        self.gap = MARGIN_PT * k / ppu               # the margin round a text, in drawing inches
        self.rel = rel                               # or this share of the text's size, when bigger (an email picture)
        self.far = LEADER_PT * k / ppu               # a text further than this from what it labels gets a leader
        self.boxes = []                              # every text placed: its box, as a polygon
        self.box_gaps = []                           # ... and the margin it keeps (gap_for its size)
        self.keepout = []                            # no text there (inside a ring, the spot a marker points at)
        self.shapes = []                             # (shape, key): the pieces and outlines; a text sits in its own only
        self.n = 0                                   # numbers each text and its leader (gid t:n and l:n)
        self.reach = None                            # an email picture: a leader longer than this (drawing inches) ...
        self.crowd = dict(forced=0, far=0, crossed=0)  # ... counts as far; texts with no free spot; arrows across a piece
        self._geoms, self._hw, self._read, self._tree, self._sizes = [], [], (0, 0), None, {}

    def measure(self, text, fs, weight="bold", frame=None):
        """(w, h) in drawing inches of the text as the renderer lays it out, not turned; frame = (style, pad) for the
        box drawn round it (pad in font sizes, as in its bbox)."""
        key = (text, fs, weight, frame)
        if key not in self._sizes:
            fig = self.ax.figure
            t = Text(0, 0, text, fontsize=fs, weight=weight, ha="center", va="center")
            t.set_figure(fig)
            bb = t.get_window_extent(fig.canvas.get_renderer())
            w, h = bb.width * 72 / fig.dpi, bb.height * 72 / fig.dpi          # points
            if frame:
                p = frame[1] * fs
                w, h = (max(w, h) + 2 * p,) * 2 if frame[0] == "circle" else (w + 2 * p, h + 2 * p)
            self._sizes[key] = (w / self.ppu, h / self.ppu)
        return self._sizes[key]

    @staticmethod
    def rect(x, y, w, h, rot=0.0):
        """The box of a w x h text centred at (x, y), turned rot degrees."""
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        if abs(s) < 1e-9 or abs(c) < 1e-9:
            w, h = (w, h) if abs(s) < 1e-9 else (h, w)
            return shapely.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        return Polygon([(x + dx * c - dy * s, y + dx * s + dy * c)
                        for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))])

    @staticmethod
    def lead_line(here, box):
        """A leader's line: from the nearest point of what a text labels (a point or a shape) to the text's box."""
        a, b = nearest_points(here, box)
        return LineString([(a.x, a.y), (b.x, b.y)])

    def own_only(self, anchor, ok=None):
        """A test for a text's box: it sits inside no piece or outline but those at its anchor (a piece's label is not
        written inside another piece, nor inside an outline that is not a piece), and passes ok."""
        if not self.shapes:
            return ok
        at = Point(anchor)
        foreign = [g for g, _ in self.shapes if g.distance(at) > 0.05]
        if not foreign:
            return ok
        return lambda box: (ok is None or ok(box)) and not shapely.intersects(box, foreign).any()

    def _sync(self):
        """Reads the lines drawn on the axes since the last look."""
        ax = self.ax
        if ax is None or (len(ax.lines), len(ax.patches)) == self._read:
            return
        to_data = ax.transData.inverted()
        for ln in list(ax.lines)[self._read[0]:]:
            xy = np.asarray(ln.get_xydata(), float)
            xy = xy[np.isfinite(xy).all(axis=1)]
            if ln.get_visible() and len(xy) >= 2:
                self._geoms.append(LineString(xy))
                self._hw.append(ln.get_linewidth() / 2 / self.ppu)
        for pa in list(ax.patches)[self._read[1]:]:
            if not pa.get_visible():
                continue
            if hasattr(pa, "_dpi_cor"):              # an arrow: heads and shrinks in points, as when it is drawn
                pa._dpi_cor = ax.figure.dpi / 72
            path = to_data.transform_path(pa.get_transform().transform_path(pa.get_path()))
            filled = pa.get_fill() and pa.get_facecolor()[3] > 0
            for pts in path.to_polygons(closed_only=False):
                g = _shape(pts, filled)
                if g is not None:
                    self._geoms.append(g)
                    self._hw.append(pa.get_linewidth() / 2 / self.ppu)
        self._read = (len(ax.lines), len(ax.patches))
        self._tree = None

    def _lines(self):
        """The lines drawn so far, in a tree; None when there are none."""
        self._sync()
        if self._geoms and self._tree is None:
            self._tree, self._hwa = shapely.STRtree(self._geoms), np.array(self._hw)
        return self._tree

    def off_lines(self, shapes, gap=None):
        """What free_shape asks of a text's box, of many shapes at once and without the texts: True for each that stays on
        the sheet, clear of every line and of every place kept clear. The lines stay where they are, so a place can be judged
        once and then be tried with one arrangement of the texts after the other (the CNC check's step numbers, Task 73)."""
        ok = np.ones(len(shapes), bool)
        if not len(shapes):
            return ok
        gap = self.gap if gap is None else gap
        if self.bounds is not None:
            x0, x1, y0, y1 = self.bounds
            b = shapely.bounds(shapes)
            ok &= (b[:, 0] >= x0) & (b[:, 2] <= x1) & (b[:, 1] >= y0) & (b[:, 3] <= y1)
        for g in self.keepout:
            ok &= ~shapely.intersects(shapes, g)
        tree = self._lines()
        if tree is not None:
            i, j = tree.query(shapes, predicate="dwithin", distance=gap + float(self._hwa.max()))
            ok[i[shapely.dwithin(shapes[i], tree.geometries.take(j), gap + self._hwa[j])]] = False
        return ok

    def gap_for(self, fs):
        """The margin a text fs points big keeps round it, in drawing inches: MARGIN_PT (times k), or with `rel` (an
        email picture, Task 21: "Keep a clear gap of at least a third of the text's height") that share of fs if more."""
        return max(self.gap, fs * self.rel / self.ppu) if self.rel else self.gap

    def free_shape(self, g, extra=(), gap=None):
        """True when a box keeps its margin (gap: gap_for its size; the least margin by default) clear of every line,
        every text (and that text's own margin), every place kept clear, and of `extra` ((shape, half its width): an arrow
        not drawn yet), and stays on the sheet."""
        gap = self.gap if gap is None else gap
        if self.bounds is not None:
            x0, x1, y0, y1 = self.bounds
            b = g.bounds
            if b[0] < x0 or b[2] > x1 or b[1] < y0 or b[3] > y1:
                return False
        if self.boxes and shapely.dwithin(g, self.boxes, np.maximum(gap, self.box_gaps)).any():
            return False
        if self.keepout and shapely.intersects(g, self.keepout).any():
            return False
        if any(shapely.dwithin(g, e, gap + hw) for e, hw in extra):
            return False
        tree = self._lines()
        if tree is not None:
            idx = tree.query(g, predicate="dwithin", distance=gap + float(self._hwa.max()))
            if len(idx) and shapely.dwithin(g, tree.geometries.take(idx), gap + self._hwa[idx]).any():
                return False
        return True

    def free(self, x, y, w, h, rot=0.0, extra=(), gap=None):
        return self.free_shape(self.rect(x, y, w, h, rot), extra, gap)

    def add(self, x, y=None, w=None, h=None, rot=0.0, gap=None):
        """Takes a text's box (or a shape) as placed, with the margin it keeps: later texts and leaders keep clear of it."""
        self.boxes.append(x if y is None else self.rect(x, y, w, h, rot))
        self.box_gaps.append(self.gap if gap is None else gap)

    def clear(self, line, width=None):
        """A leader, or what an arrow not drawn yet will cover (arrow_area, its width included: width=0): True when it
        keeps every text placed its margin clear (an email picture: plus a leader's half width)."""
        if width is None:
            width = 1.0 * self.k / self.ppu if self.rel else 0.0
        return not self.boxes or not shapely.dwithin(line, self.boxes, np.add(self.box_gaps, width)).any()

    def find(self, anchor, w, h, near=(), rot=0.0, lead=True, rings=40, ok=None, target=None, always=False, reach=None, gap=None):
        """The first free spot for a w x h text: each of `near` in turn ((x, y) or (x, y, rot)), then rings round the
        anchor, nearest first, starting on the side of the first near spot. A spot further than `far` from the anchor
        needs a leader, and the leader must keep clear of every text. ok(box): a further test every spot must pass (a
        radius note stays off the stone); target: the shape the text labels, when not only the anchor point (an
        outline: its leader goes to the outline's nearest edge); always: the text always has a leader, so a near spot
        needs a clear way for it too; reach: no further than this from the anchor (drawing inches).
        Returns (x, y, rot, needs a leader) or None."""
        here = target if target is not None else Point(anchor) if anchor is not None else None
        for c in near:
            x, y, r = c if len(c) == 3 else (c[0], c[1], rot)
            box = self.rect(x, y, w, h, r)
            if (ok is None or ok(box)) and self.free_shape(box, gap=gap) and (not always or self.clear(self.lead_line(here, box))):
                return x, y, r, False
        if anchor is None:
            return None
        a0 = math.atan2(near[0][1] - anchor[1], near[0][0] - anchor[0]) if near else math.pi / 2
        step = max(min(w, h) / 2, self.gap)
        for i in range(1, rings + 1):
            for j in range(24):
                ang = a0 + (j + 1) // 2 * (1 if j % 2 else -1) * math.pi / 12
                x, y = anchor[0] + math.cos(ang) * i * step, anchor[1] + math.sin(ang) * i * step
                box = self.rect(x, y, w, h, rot)
                if (ok is not None and not ok(box)) or not self.free_shape(box, gap=gap):
                    continue
                d = box.distance(here)
                if reach is not None and d > reach:
                    continue
                if d <= self.far:
                    return x, y, rot, False
                if lead and self.clear(self.lead_line(here, box)):
                    return x, y, rot, True
        return None

    def anywhere(self, anchor, w, h, rot=0.0, lead=True, tries=4000, ok=None, target=None, gap=None):
        """The last resort: the free spot nearest the anchor anywhere on the sheet, on a grid a text high."""
        if self.bounds is None or anchor is None:
            return None
        x0, x1, y0, y1 = self.bounds
        step = max(h, w / 3, 2 * self.gap) / 2
        xs, ys = np.arange(x0 + w / 2, x1 - w / 2, step), np.arange(y0 + h / 2, y1 - h / 2, step)
        if not len(xs) or not len(ys):
            return None
        X, Y = np.meshgrid(xs, ys)
        here = target if target is not None else Point(anchor)
        for i in np.argsort((X - anchor[0]) ** 2 + (Y - anchor[1]) ** 2, axis=None)[:tries]:
            x, y = float(X.flat[i]), float(Y.flat[i])
            box = self.rect(x, y, w, h, rot)
            if (ok is not None and not ok(box)) or not self.free_shape(box, gap=gap):
                continue
            if box.distance(here) <= self.far:
                return x, y, rot, False
            if lead and self.clear(self.lead_line(here, box)):
                return x, y, rot, True
        return None


def off(at, d, w, h, gap):
    """The centre of a w x h box whose near side sits `gap` from `at`, in direction d (a unit vector)."""
    reach = abs(d[0]) * w / 2 + abs(d[1]) * h / 2 + gap
    return at[0] + d[0] * reach, at[1] + d[1] * reach


def leader(ax, lay, here, box, color, start=0.0, lw=0.8):
    """A thin line from what a text labels (a point or a shape) to the text's box, starting `start` (drawing inches) off
    it to leave a ring clear; tagged with the text's number, so that the check does not count it against its own text."""
    (x0, y0), (x1, y1) = lay.lead_line(here, box).coords
    d = math.dist((x0, y0), (x1, y1))
    if start and d > start:
        x0, y0 = x0 + (x1 - x0) * start / d, y0 + (y1 - y0) * start / d
    ax.plot([x0, x1], [y0, y1], color=color, lw=lw, zorder=6, solid_capstyle="butt", gid=f"l:{lay.n}")


def put(ax, lay, anchor, text, color, fs, near=(), weight="bold", box=False, ec=None, fc="white", z=7, rot=0.0, lead=True,
        optional=False, always_lead=False, lead_start=0.0, lead_lw=0.8, lead_color=None, ok=None, target=None, reach=None):
    """Writes a text where its box covers no line and no other text (Layout), and sits inside no piece or outline but
    its own: the first free spot of `near`, else further out with a thin leader to `anchor` (or to the nearest point of
    `target`, the shape it labels). Returns its centre; None when `optional` and no spot is free (within `reach` drawing
    inches of the anchor, when given). With nowhere free at all it goes to its first spot, and text_clashes() reports
    it."""
    frame = ("round", 0.25) if box else None
    w, h = lay.measure(text, fs, weight, frame)
    gap = lay.gap_for(fs)
    if anchor is not None:
        ok = lay.own_only(anchor, ok)
    spot = lay.find(anchor, w, h, near, rot, lead, ok=ok, target=target, always=always_lead, reach=reach, gap=gap) or (
        None if optional else lay.anywhere(anchor, w, h, rot, lead, ok=ok, target=target, gap=gap))
    if spot is None:
        if optional:
            return None
        c = near[0] if near else anchor
        spot = (c[0], c[1], c[2] if len(c) == 3 else rot, False)
        lay.crowd["forced"] += 1                     # nowhere free: the check will report it
    x, y, r, needs = spot
    shape = lay.rect(x, y, w, h, r)
    if needs and lay.reach is not None and anchor is not None:
        if shape.distance(target if target is not None else Point(anchor)) > lay.reach:
            lay.crowd["far"] += 1                    # an email picture: far from what it labels
    lay.add(shape, gap=gap)
    lay.n += 1
    kw = dict(boxstyle="round,pad=0.25", fc=fc, ec=ec or "none", lw=1.2 * lay.k, alpha=0.92) if box else None
    ax.text(x, y, text, color=color, fontsize=fs, weight=weight, rotation=r, ha="center", va="center", zorder=z, bbox=kw,
            gid=f"t:{lay.n}")
    if anchor is not None and (needs or always_lead):
        leader(ax, lay, target if target is not None else Point(anchor), shape, lead_color or color, lead_start, lead_lw * lay.k)
    return x, y


def arrow_area(lay, a, b, ms, lw, both=True):
    """What an arrow from a to b will cover, not drawn yet: its line and its filled head(s) (both: one at each end, else
    at b only), ms and lw in points. matplotlib's "|>" head is 0.4 ms long and 0.2 ms to each side."""
    L = math.dist(a, b)
    if L < 1e-9:
        return Point(a).buffer(lw / 2 / lay.ppu)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    hl, hw = 0.4 * ms / lay.ppu, 0.2 * ms / lay.ppu
    parts = [LineString([a, b]).buffer(lw / 2 / lay.ppu, cap_style="flat")]
    for tip, e in ((b, d), (a, neg(d))) if both else ((b, d),):
        base = (tip[0] - e[0] * hl, tip[1] - e[1] * hl)
        parts.append(Polygon([tip, (base[0] - e[1] * hw, base[1] + e[0] * hw), (base[0] + e[1] * hw, base[1] - e[0] * hw)])
                     .buffer(lw / 2 / lay.ppu))
    return unary_union(parts)


def _tail(a, spot, rad):
    """The line of a marker's arrow: from the place it points at to the marker's edge."""
    d = math.dist(a, spot)
    if d <= rad:
        return Point(a)
    t = (d - rad) / d
    return LineString([a, (a[0] + (spot[0] - a[0]) * t, a[1] + (spot[1] - a[1]) * t)])


def outlines_of(pieces, loose=()):
    """The lines an F marker's arrow should not cross: every piece's outline and cut-outs, and every outline that is not
    a piece (R0)."""
    rings = [r for q in pieces for r in [q.poly.exterior, *q.poly.interiors]]
    rings += [lp["poly"].exterior for q in pieces for lp in q.inner_loops]
    return rings + [o["poly"].exterior for o in loose]


def crossings(a, spot, rad, rings, tip=0.0):
    """How many outlines the arrow from a marker at `spot` (radius rad) to `a` crosses, the last `tip` before `a` left
    out (where it reaches the edge it points at)."""
    d = math.dist(a, spot)
    if d <= rad + tip:
        return 0
    t0, t1 = tip / d, (d - rad) / d
    seg = LineString([(a[0] + (spot[0] - a[0]) * t0, a[1] + (spot[1] - a[1]) * t0),
                      (a[0] + (spot[0] - a[0]) * t1, a[1] + (spot[1] - a[1]) * t1)])
    return sum(1 for r in rings if seg.intersects(r))


NEAR = (55, 85, 120, 165, 220, 280, 350)               # pt: how far from its place a marker is looked for, and in which directions (degrees off the
TURNS = (0, 25, -25, 50, -50, 80, -80, 115, -115, 150, -150, 180)           # way out of its piece); the slab's photo has a finer fan (cnc/closeups.py)


def f_marker(ax, lay, i, f, fs, pieces, home, loose=(), cross=False, txt=None, fan=(NEAR, TURNS)):
    """The numbered marker (F1 ...) of a finding: off the stone if there is room, else anywhere free, never on a line,
    with an arrow from it to the place the finding is about; the arrow keeps clear of every text. With cross=False (an
    email picture, Task 21: "Its arrow crosses no other piece when a free spot exists") a spot whose arrow crosses no
    outline (a piece's, a cut-out's or one that is not a piece, `loose`) comes first, near or far, then the rest."""
    pt = lay.k / lay.ppu
    a = f.at
    p = next((q for q in pieces if q.label == f.piece), None)
    c = p.poly.centroid if p is not None else Point(home)
    base = math.atan2(a[1] - c.y, a[0] - c.x) if math.dist(a, (c.x, c.y)) > 1e-6 else math.pi / 2
    txt = txt or f"F{i}"                            # its label (A1 ..., Task 27), else its F number
    w, h = lay.measure(txt, fs, "bold", ("circle", 0.32))
    rad = w / 2
    gap = lay.gap_for(fs)
    stone = [q.poly.buffer(rad) for q in pieces]
    mine = lay.own_only(a) or (lambda box: True)
    rings = [] if cross else outlines_of(pieces, loose)
    tip = 3 * pt

    def way(x, y):                                  # its arrow, from the marker's edge to the place, keeps clear of every text
        t = _tail(a, (x, y), rad)
        return t.geom_type == "Point" or lay.clear(arrow_area(lay, t.coords[1], a, 12 * lay.k, 1.8 * lay.k, both=False), width=0.0)
    spot = None
    for straight in ((True, False) if rings else (False,)):      # an arrow that crosses no outline first
        for outside in (True, False):               # off the stone if there is room, else anywhere free
            for dist_pt in [d for d in fan[0] if d <= 220 or not straight]:      # near, either way
                for da in fan[1]:
                    ang = base + math.radians(da)
                    x, y = a[0] + math.cos(ang) * dist_pt * pt, a[1] + math.sin(ang) * dist_pt * pt
                    if outside and any(s.contains(Point(x, y)) for s in stone):
                        continue
                    if straight and crossings(a, (x, y), rad, rings, tip):
                        continue
                    if mine(lay.rect(x, y, w, h)) and lay.free(x, y, w, h, gap=gap) and way(x, y):
                        spot = (x, y)
                        break
                if spot:
                    break
            if spot:
                break
        if spot:
            break
    if spot is None and lay.bounds is not None:     # anywhere on the sheet, nearest first, with the same tests
        x0, x1, y0, y1 = lay.bounds
        X, Y = np.meshgrid(np.arange(x0 + w / 2, x1 - w / 2, w / 2), np.arange(y0 + h / 2, y1 - h / 2, h / 2))
        order = np.argsort((X - a[0]) ** 2 + (Y - a[1]) ** 2, axis=None)[:6000]
        for straight in (False,):                   # far off: the nearest free spot, crossing or not
            for i in order:
                x, y = float(X.flat[i]), float(Y.flat[i])
                if straight and crossings(a, (x, y), rad, rings, tip):
                    continue
                if mine(lay.rect(x, y, w, h)) and lay.free(x, y, w, h, gap=gap) and way(x, y):
                    spot = (x, y)
                    break
            if spot:
                break
    if spot is None:                                # nowhere: the check reports it
        spot = (a[0] + math.cos(base) * 60 * pt, a[1] + math.sin(base) * 60 * pt)
        lay.crowd["forced"] += 1
    elif rings and crossings(a, spot, rad, rings, tip):
        lay.crowd["crossed"] += 1
    lay.add(spot[0], spot[1], w, h, gap=gap)
    lay.n += 1
    col = SEV[f.severity]
    ax.add_patch(FancyArrowPatch(spot, a, arrowstyle="-|>", mutation_scale=12 * lay.k, color=col, lw=1.8 * lay.k, zorder=9,
                                 shrinkA=rad * lay.ppu + 1, shrinkB=1, gid=f"l:{lay.n}"))
    ax.text(spot[0], spot[1], txt, fontsize=fs, weight="bold", color="white", ha="center", va="center", zorder=11,
            bbox=dict(boxstyle="circle,pad=0.32", fc=col, ec="white", lw=1.5 * lay.k), gid=f"t:{lay.n}")
