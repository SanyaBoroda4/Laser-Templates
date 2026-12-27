"""The pictures for the chat (Task 44; the shop, 2026-12-15: "I love to get pictures with details - not only text"): the
program's slab and a close-up of each problem, made for a phone.

    python cnc/closeups.py <check.json> <out folder> [--ask <ask.json>]

<check.json>: the CNC check's data (cnc_check.py --json; the job record keeps it as the version's result), with its
`drawing` block. The pictures are drawn from it alone: this never reads a program or a layout and never measures. Every
number on a picture is a finding's own (`numbers`), every mark stands where the check put it (`at`, `drawing`).
<ask.json>: what to draw. {"name": the program's name, "slab": true for the photo of the whole slab, "show": ["F1", ...] the
close-ups, in this order, "more": how many problems of the message get no close-up, "hd": true to save each close-up a second
time at twice the density, for WhatsApp (Task 68)}. Without it: the slab, and every CRITICAL and WARNING with a place,
CRITICAL first, ten at most.

Prints {"slab": {"file"} or null, "photos": [{"file", "caption", "id", "hd"}], "failed": [{"id", "why"}]} as JSON. A picture that
fails is left out and named under "failed"; the others are still drawn.

The slab's photo (Task 79; the shop, 2026-12-23: "first I want to see general pics of the whole area (kitchen, etc) and then zoomed in if it
is necessary"): the first thing in the chat, so the slab fills it: every piece with its letter, every cut, a mark at every CRITICAL,
WARNING and CHECK that has a place. What a mark means stands in the message's text, under the same number, so there is no column beside
it; the numbers of the steps stand on the sheet, which follows as a file. Its long side is 1,280 px as the chat shows it (twice that in the
file), and there no text is under 18 px (13 pt).

The close-ups (Task 59, the shop, 2026-12-16: "all warnings separate pics zoomed in and lines highlighted even better for
clarity"): one per CRITICAL and WARNING, ten at most (a piece not cut free in more than one place: one per place), each
caption starting with its level and number ("WARNING F2"); the finding's own cuts bright and thick with their step
numbers, everything else thin and faded. Two pieces too close (A3): two panels, the whole run measured above and a
section across the gap below. Made for a phone: 1080 px wide (7.2 in at 150 dpi), square or upright; every text 15 pt (31 px) or more.

On both every text keeps a third of its size clear of every line and every other text (cnc/placing.py: Layout(rel=1/3), put,
f_marker; text_clashes and cut_count check a drawn picture). Lines first, then texts; the tints sit on their own axes underneath,
so a text may stand on a tint but never on a line.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from matplotlib.patches import Polygon as Patch
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry import box as sbox
from shapely.ops import nearest_points, unary_union

from cnc import picture as pic                       # the sheet's colours, and its way of fitting a label inside a shape
from cnc import placing as mk                        # where its texts go: Layout, put, f_marker, off, text_clashes
from cnc.words import TEMPLATER, cap, clean, inch, size

DPI = 150
W_IN = 7.2                   # 1080 px
MIN_PT = 15.0                # 31 px at 150 dpi: no text is smaller (Task 44: "every text 30 px or more")
REL = 1 / 3                  # every text keeps a third of its size clear of every line and every other text
TITLE_PT, SUB_PT, TEXT_PT, F_PT = 22.0, 16.0, 17.0, 18.0        # Task 59: bigger, for a phone
STEP_PT = 19.0               # the step number of each of the finding's own cuts
FADE = 0.22                  # everything that is not the finding's own: this much of its colour
LETTER_PT = (34.0, 28.0, 22.0, 18.0, 15.0)
SHOWN_MAX = 10               # close-ups in one message (Task 59: every warning, ten at most; the sheet has the rest)
BUDGET_S = 45.0              # no picture is begun after this long: the service gives the drawing 60 s in all
SPAN_MIN = 12.0              # in: the least a close-up shows across
SPAN_SMALL = 6.0             # in: ... when what was measured is a fraction of an inch (a slab edge, two pieces too close)
TITLE_IN = 0.95              # in: the title over a close-up
TICK = "#2e7d32"             # a problem of the last message that is fixed; a cut-out cut as the templater wanted (A10)
TEMPLATE_CUT = "#6a3fb5"     # the templater's cut-outs as he drew them, laid on the layout (A10)
INTO = "#d62f2f"             # what a slot or a cut does inside a piece
DIM = "#222222"
GREY = "#555555"
SAVE = dict(dpi=DPI, metadata={"Software": None})   # the same drawing gives the same file
SLOT_SEE = 0.3               # Task 70: a slot is a see-through band, so what lies under it stays in sight
GAP_SEE = 0.25               # Task 70: the gap between two pieces too close, a light fill inside the gap only
INSET_MAG = 6                # Task 70: a gap too narrow to see at the run's scale gets an inset magnified this many times at least
INSET_GAP_PT = 10.0          # ... narrower than this many points across at the run's scale
HD = 2                       # Task 68: with "hd" asked, each picture is also saved at this many times the density (2160 px
                             # wide), for WhatsApp ("Must very good resolution of the photo"): the same picture, sharper
LEVEL_WORD = {"CRITICAL": "critical", "WARNING": "warning"}
# ---- Task 79: the slab's photo. 100 px to an inch as the chat shows it, so a point is 1.39 px there
SLAB_IN, SLAB_DPI = 12.8, 200                       # its long side: 1,280 px in the chat, 2,560 px in the file
SLAB_SHAPE = (0.75, 2.2)     # how wide it is for its height, at least and at most: a strip 11 times as long as it is deep gets white round it
SLAB_PAD, SLAB_TOP = 0.36, 0.5                      # in: the white round the slab; the line over it with the program's name
SLAB_MIN_PT = 13.0           # 18 px in the chat: no text of it is smaller
NAME_PT = (21.0, 18.0, 15.0, 13.0)                  # the program's name
PIECE_PT = (40.0, 34.0, 28.0, 23.0, 19.0, 16.0, 14.0)                        # a piece's letter
OWN_PT = (18.0, 15.5, 13.0)  # under its letter: its name, else its size
MARK_PT = 17.0               # a finding's mark
MARK_FAN = (tuple(range(34, 400, 9)), tuple(s * d for d in range(0, 181, 9) for s in ((1, -1) if 0 < d < 180 else (1,))))        # where it is looked for
EDGE_PT = 5.0                # the band of an edge's colour, just inside the piece


# ---------------------------------------------------------------------------------------------------------------------
# what is drawn: the check's data, as shapes
# ---------------------------------------------------------------------------------------------------------------------
def _poly(path):
    if not path or len(path) < 3:
        return None
    g = Polygon(path)
    if not g.is_valid:
        g = g.buffer(0)
    return None if g.is_empty else g


def _pt(p):
    return None if p is None else (float(p[0]), float(p[1]))


class Scene:
    """The check's data as shapes: the slab, the outlines, the cuts, and what the check found."""

    def __init__(self, data: dict):
        self.data = data
        lay = data.get("layout") or {}
        self.slab = _poly((lay.get("slab") or {}).get("outline"))
        self.pieces = [SimpleNamespace(label=p.get("label") or "", poly=g, at=_pt(p.get("at")))
                       for p in data.get("pieces") or [] if (g := _poly(p.get("outline"))) is not None]
        self.cutouts = [SimpleNamespace(label=c.get("label") or "", poly=g, piece=c.get("piece"))
                        for c in data.get("cutouts") or [] if (g := _poly(c.get("outline"))) is not None]
        self.others = [SimpleNamespace(kind=o.get("kind"), poly=g, words=o.get("words") or "", size=size(o.get("width") or 0.0, o.get("height") or 0.0))
                       for o in data.get("others") or [] if (g := _poly(o.get("outline"))) is not None]
        for p in self.pieces:                        # the stone of a piece: its outline without its cut-outs (where its letter may go)
            holes = [c.poly for c in self.cutouts if c.piece == p.label]
            p.stone = p.poly.difference(unary_union(holes)) if holes else p.poly
        self.steps = list(data.get("steps") or [])
        self.findings = list(data.get("findings") or [])
        self.drawing = data.get("drawing") or {}
        self.slots = {str(k): v for k, v in (self.drawing.get("slots") or {}).items()}

    def step(self, n):
        return next((s for s in self.steps if s.get("n") == n), None)

    def piece(self, label):
        return next((p for p in self.pieces + self.cutouts if p.label == label), None)

    def extent(self, slots: bool = True):
        """What there is to frame: the slab, every outline, every cut, and (slots) what the blade does past both ends of a cut."""
        xs, ys = [], []
        for g in [self.slab] + [p.poly for p in self.pieces + self.cutouts] + [o.poly for o in self.others]:
            if g is not None:
                b = g.bounds
                xs += [b[0], b[2]]
                ys += [b[1], b[3]]
        for s in self.steps:
            for q in (s.get("path") or []) + ((self.slots.get(str(s.get("n"))) or []) if slots else []):
                if q:
                    xs.append(q[0])
                    ys.append(q[1])
        if not xs:
            return 0.0, 1.0, 0.0, 1.0
        return min(xs), max(xs), min(ys), max(ys)


def focus_of(f: dict) -> tuple:
    """Task 59: the finding's own steps and pieces, drawn bright; the rest is faded."""
    n = f.get("numbers") or {}
    steps = set()
    for v in [f.get("step"), n.get("step")] + list(n.get("steps") or []):
        for k in (v if isinstance(v, (list, tuple)) else [v]):
            if isinstance(k, int) and not isinstance(k, bool):
                steps.add(k)
    pieces = {x.strip() for x in str(f.get("piece") or "").split(",") if x.strip()}
    return steps, pieces


def problems(data: dict) -> list:
    """The CRITICALs and WARNINGs of the check, CRITICAL first, in the report's order."""
    F = [f for f in data.get("findings") or [] if f.get("level") in LEVEL_WORD]
    return sorted(F, key=lambda f: (0 if f["level"] == "CRITICAL" else 1))


def note_lines(data: dict) -> list:
    """A10's line of each piece with the templater's notes about its cut-outs (Task 46), his own or those of the whole
    email (Task 50: a box he left out of the drawing on purpose): its picture comes first."""
    return [f for f in data.get("findings") or [] if f.get("rule") == "A10" and f.get("level") == "INFO"
            and ((f.get("numbers") or {}).get("notes") or (f.get("numbers") or {}).get("wide")) and f.get("at")]


def default_ask(data: dict) -> dict:
    """The picture of each piece with the templater's notes about its cut-outs, then every CRITICAL and WARNING with a
    place, CRITICAL first; SHOWN_MAX (10) at most (Task 59; six before)."""
    P = problems(data)
    notes = [f["id"] for f in note_lines(data)]
    placed = notes + [f["id"] for f in P if f.get("at")]
    show = placed[:SHOWN_MAX]
    return dict(name=(data.get("program") or {}).get("name") or "", slab=True, show=show, more=len(P) - len([x for x in show if x not in notes]))


# ---------------------------------------------------------------------------------------------------------------------
# drawing helpers: every line clipped to the window, so nothing runs past the picture's edge
# ---------------------------------------------------------------------------------------------------------------------
def _parts(g, kinds):
    if g is None or g.is_empty:
        return []
    if g.geom_type in kinds:
        return [g]
    return [q for q in getattr(g, "geoms", []) for q in _parts(q, kinds)]


def _clip(g, win):
    return g if win is None or g is None else g.intersection(win)


def _line(ax, g, win, **kw):
    for q in _parts(_clip(g, win), ("LineString", "LinearRing")):
        if q.length > 1e-9:
            x, y = q.xy
            ax.plot(list(x), list(y), solid_capstyle="butt", **kw)


def _ring(ax, poly, win, **kw):
    if poly is not None:
        _line(ax, LineString(poly.exterior.coords), win, **kw)


def _fill(ax, g, win, **kw):
    for q in _parts(_clip(g, win), ("Polygon",)):
        if q.area > 1e-9:
            ax.add_patch(Patch(list(q.exterior.coords), closed=True, **kw))


def _band(a, b, half):
    """The strip a blade cut takes, `half` to each side of its line from a to b."""
    if math.dist(a, b) < 1e-9:
        return None
    return LineString([a, b]).buffer(half, cap_style=2, join_style=2)


def _unit(a, b):
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d > 1e-12 else (1.0, 0.0)


def _say(ctx, anchor, text, color, near=(), target=None, fs=TEXT_PT, weight="bold", box=False, ec=None, always=False, optional=False, ok=None):
    """A text where it covers no line and no other text, near what it is about (markup.put). What it is about is taken
    within the window, so its leader never runs past the picture's edge. ok: a test its box has to pass."""
    if ctx.win is not None:
        inner = ctx.win.buffer(-2.0 / ctx.lay.ppu)
        if not inner.contains(Point(anchor)):
            q = nearest_points(inner, Point(anchor))[0]
            anchor = (q.x, q.y)
        if target is not None:
            target = target.intersection(inner)
            target = None if target.is_empty else target
    kw = dict(near=list(near), weight=weight, box=box, ec=ec, lead_color=color, target=target, always_lead=always, ok=ok)
    if not optional and "\n" not in text and len(text) > 12 and " " in text:
        got = mk.put(ctx.ax, ctx.lay, anchor, text, color, fs, optional=True, **kw)
        if got is not None:
            return got
        text = _two_lines(text)                      # Task 59's big letters: a long text with no room on one line, on two
    return mk.put(ctx.ax, ctx.lay, anchor, text, color, fs, optional=optional, **kw)


def _fd(v: float) -> str:
    """A fraction and its decimal, on the A3 section: '9/32" (0.285")', 'under 1/32" (0.022")'."""
    return f'under 1/32" ({v:.3f}")' if 0 < abs(v) < 1 / 32 else f'{inch(v)} ({v:.3f}")'


def _two_lines(text: str) -> str:
    """The text broken at the space nearest its middle."""
    spaces = [k for k, ch in enumerate(text) if ch == " "]
    k = min(spaces, key=lambda i: abs(i - len(text) / 2))
    return text[:k] + "\n" + text[k + 1:]


def _beside(ctx, a, b, text, fs=TEXT_PT, weight="bold"):
    """Spots for a text beside the line from a to b, on either side of its middle, then of its ends."""
    lay = ctx.lay
    w, h = lay.measure(text, fs, weight)
    gap = lay.gap_for(fs) + 3.0 / lay.ppu
    u = _unit(a, b)
    n = (-u[1], u[0])
    out = []
    for t in (0.5, 0.25, 0.75, 0.0, 1.0, 0.125, 0.875, 0.375, 0.625):
        m = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        for k in (1, -1):
            out.append(mk.off(m, (n[0] * k, n[1] * k), w, h, gap))
    return out


def _round(ctx, at, text, fs=TEXT_PT, weight="bold", d=None):
    """Spots for a text round a point, the nearest first."""
    lay = ctx.lay
    w, h = lay.measure(text, fs, weight)
    d = (lay.gap_for(fs) + 4.0 / lay.ppu) if d is None else d
    return [mk.off(at, v, w, h, d) for v in ((0.71, 0.71), (-0.71, 0.71), (0.71, -0.71), (-0.71, -0.71), (1, 0), (-1, 0), (0, 1), (0, -1))]


def _dim(ctx, a, b, color=DIM, lw=1.8):
    """A measured distance: a line from a to b with a short tick across each end (no heads: a short one would vanish
    under them)."""
    if math.dist(a, b) < 1e-9:
        return
    u = _unit(a, b)
    n = (-u[1], u[0])
    t = 6.0 / ctx.lay.ppu
    _line(ctx.ax, LineString([a, b]), ctx.win, color=color, lw=lw, zorder=8)
    for p in (a, b):
        _line(ctx.ax, LineString([(p[0] - n[0] * t, p[1] - n[1] * t), (p[0] + n[0] * t, p[1] + n[1] * t)]), ctx.win, color=color, lw=lw, zorder=8)


def _dim_text(ctx, a, b, text, color=DIM):
    """A measurement's words beside its line: on one line, else on two (each with spots of its own size), else as any
    text is put (further out with a leader)."""
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    target = LineString([a, b]) if math.dist(a, b) > 1e-9 else None
    got = _say(ctx, mid, text, color, near=_beside(ctx, a, b, text), target=target, optional=True)
    if got is None and " " in text and "\n" not in text:
        two = _two_lines(text)
        got = _say(ctx, mid, two, color, near=_beside(ctx, a, b, two), target=target, optional=True)
    if got is None:
        _say(ctx, mid, text, color, near=_beside(ctx, a, b, text), target=target)
    ctx.said.append(text)


def _fit(ctx, a, b, variants, color) -> str | None:
    """Task 65: a text beside the line from a to b only where it has a free place: the first of `variants` that fits, on
    one line or on two. Returns the one written, or None (then the caption under the picture still says it)."""
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    target = LineString([a, b]) if math.dist(a, b) > 1e-9 else None
    for t in variants:
        for form in [t] + ([_two_lines(t)] if " " in t and len(t) > 12 else []):
            if _say(ctx, mid, form, color, near=_beside(ctx, a, b, form), target=target, optional=True) is not None:
                ctx.said.append(t)
                return t
    return None


def _dot(ctx, at, color=DIM, r_pt=5.5):
    if ctx.win is None or ctx.win.contains(Point(at)):
        ctx.ax.add_patch(Circle(at, r_pt / ctx.lay.ppu, fc=color, ec="white", lw=1.2, zorder=9))


def _hoop(ctx, at, color, r_pt=16.0):
    """A ring round a place (a corner, a pierce): drawn whole inside the window."""
    r = r_pt / ctx.lay.ppu
    c = Point(at).buffer(r, quad_segs=24).exterior
    _line(ctx.ax, c, ctx.win, color=color, lw=2.2, zorder=8)


# ---------------------------------------------------------------------------------------------------------------------
# what every picture has: the slab, the outlines, the cuts
# ---------------------------------------------------------------------------------------------------------------------
def _base(ctx, thin: bool):
    """The slab and the outlines (tints underneath), the templater's edges on the pieces found in his drawings, the cuts: thin on the
    slab's photo; on a close-up each blade cut as wide as its slot, with the slot on the top face past both ends, the waterjet
    runs, the pierces, and what is left uncut."""
    sc, bg, ax, win = ctx.sc, ctx.bg, ctx.ax, ctx.win
    steps_in, pieces_in = getattr(ctx, "focus", None) or (None, None)
    fade = (lambda n: steps_in is not None and n not in steps_in) if not thin else (lambda n: False)
    if sc.slab is not None:
        _fill(bg, sc.slab, win, fc=pic.SLAB_FILL, ec="none", zorder=0)
    for p in sc.pieces:
        _fill(bg, p.poly, win, fc=pic.PIECE_FILL, ec="none", zorder=1)
    for c in sc.cutouts:
        _fill(bg, c.poly, win, fc=pic.DROP_FILL, ec="none", zorder=2)
    if sc.slab is not None:
        _ring(ax, sc.slab, win, color=pic.SLAB_EDGE, lw=1.4 if thin else 2.4, zorder=2)
    for d in ((sc.data.get("layout") or {}).get("dimensions") or []) if not thin else ():        # the CNC programmer's dimensions, thin grey (Task 49)
        for a, b in d.get("segs") or []:
            if a and b:
                _line(ax, LineString([a, b]), win, color=pic.DIMENSION, lw=1.2, zorder=2)
    for o in sc.others:
        _ring(ax, o.poly, win, color=pic.KEPT, lw=1.3, ls=(0, (5, 3)), zorder=2, alpha=0.5 if steps_in is not None else 1.0)
    for t in sc.drawing.get("templates") or []:      # the templater's edges, laid on the pieces found in his drawings: on a close-up
        on = sc.piece(t.get("label"))                # on the edge itself, on the slab's photo a band just inside it, as on the sheet
        for s in t.get("laid") or []:
            col = s.get("color")
            if col not in pic.EDGE_BAND or len(s.get("path") or []) < 2:
                continue
            if not thin:
                _line(ax, LineString(s["path"]), win, color=mk.EDGE[col], lw=4.5, alpha=0.55, zorder=2)
            elif on is not None:
                _fill(bg, LineString(s["path"]).buffer(EDGE_PT / ctx.lay.ppu, cap_style="flat").intersection(on.poly), win, fc=mk.EDGE[col],
                      ec="none", alpha=0.5, zorder=3)
    for mt in sc.drawing.get("miters") or []:        # Task 65: an edge the CNC programmer marked "Miter": purple, just inside it
        path, n = mt.get("path") or [], mt.get("inward") or [0.0, 0.0]
        if len(path) >= 2:
            k = (2.0 if thin else 3.5) / ctx.lay.ppu
            _line(ax, LineString([(q[0] + n[0] * k, q[1] + n[1] * k) for q in path]), win, color=pic.MITER_EDGE, lw=2.6 if thin else 5.5,
                  alpha=0.8, zorder=2)
    for p in sc.pieces + sc.cutouts:                 # Task 70: on a close-up over the slots, so both pieces' edges stay in sight
        mine = pieces_in is None or p.label in pieces_in or getattr(p, "piece", None) in pieces_in
        _ring(ax, p.poly, win, color=pic.PIECE_EDGE, lw=(1.2 if thin else 1.8 if pieces_in and p.label in pieces_in else 1.2),
              alpha=1.0 if mine or thin else 0.55, zorder=3 if thin else 5)
    for s in sc.steps:
        path = [tuple(q) for q in s.get("path") or []]
        kind = s.get("kind")
        faded = fade(s.get("n"))
        if kind == "pierce":
            at = _pt(s.get("start"))
            if at is not None and (win is None or win.contains(Point(at))):
                ax.add_patch(Circle(at, (3.2 if thin else 3.0 if faded else 4.5) / ctx.lay.ppu, fc=pic.JET, ec="white", lw=0.6,
                                    alpha=FADE * 2 if faded else 1.0, zorder=6))
            continue
        if len(path) < 2:
            continue
        if kind == "jet":                            # on a close-up dashed: solid red is what a cut does inside a piece
            _line(ax, LineString(path), win, color=pic.JET, lw=2.0 if thin else 1.2 if faded else 2.6, zorder=5,
                  alpha=FADE if faded else 1.0, **({} if thin else {"ls": (0, (4, 2.5))}))
            continue
        col = pic.MITER if kind == "miter" else pic.BLADE
        if thin or faded:                            # Task 59: what is not the finding's own is a thin, faded line
            _line(ax, LineString(path), win, color=col, lw=1.2 if faded else 2.0, zorder=4, alpha=FADE if faded else 1.0)
            continue
        half = float(s.get("half_slot") or 0.07)
        tips = sc.slots.get(str(s.get("n"))) or []
        wide = 2 * half * ctx.lay.ppu >= 3.0         # as wide as it is; else a line 3 pt wide
        if len(tips) == 2:                           # the slot on the top face, past both ends of the cut
            for a, b in ((tips[0], path[0]), (path[-1], tips[1])):
                g = _band(tuple(a), tuple(b), half) if wide else None
                if g is not None:
                    _fill(ax, g, win, fc=pic.SLOT, ec="none", alpha=SLOT_SEE, zorder=4)
                elif not wide and math.dist(a, b) > 1e-9:
                    _line(ax, LineString([tuple(a), tuple(b)]), win, color=pic.SLOT, lw=3.0, zorder=4)
        if not wide:
            _line(ax, LineString(path), win, color=col, lw=3.0, alpha=0.8, zorder=4)
            continue
        # Task 70 (the shop, 2026-12-18: "draw more elegantly so everything can be seen in details"): the slot a light,
        # see-through band as wide as it is, with a thin line down its middle; the edges under it stay in sight
        for a, b in zip(path, path[1:]):
            g = _band(a, b, half)
            if g is not None:
                _fill(ax, g, win, fc=col, ec="none", alpha=SLOT_SEE, zorder=4)
        _line(ax, LineString(path), win, color=col, lw=1.0, zorder=4.5)
    for u in sc.drawing.get("uncut") or []:          # what is left uncut when the program ends
        for line in u.get("lines") or []:
            if len(line) >= 2:
                _line(ax, LineString(line), win, color=pic.UNCUT, lw=3.0, zorder=6)


def _step_numbers(ctx):
    """Task 59: the step number of each of the finding's own cuts, big, by the middle of the part of it in the picture."""
    steps_in, _ = getattr(ctx, "focus", None) or (None, None)
    for s in ctx.sc.steps:
        if not steps_in or s.get("n") not in steps_in or s.get("kind") == "pierce":
            continue
        if any(t == f"step {s['n']}" or t.startswith(f"step {s['n']}:") for t in ctx.said):
            continue                                 # the picture's own words name it already (Task 64: "step 28: waterjet along E")
        path = [tuple(q) for q in s.get("path") or []]
        if len(path) < 2:
            continue
        g = LineString(path).intersection(ctx.win.buffer(-12.0 / ctx.lay.ppu)) if ctx.win is not None else LineString(path)
        parts = _parts(g, ("LineString",))
        seg = max(parts, key=lambda q: q.length, default=None)
        if seg is None or seg.length <= 0:
            continue
        m = seg.interpolate(0.5, normalized=True)
        a, b = seg.coords[0], seg.coords[-1]
        t = f"step {s['n']}"
        col = pic.JET if s.get("kind") == "jet" else pic.MITER if s.get("kind") == "miter" else pic.BLADE
        if _say(ctx, (m.x, m.y), t, col, near=_beside(ctx, a, b, t, fs=STEP_PT), fs=STEP_PT, target=seg, optional=True) is not None:
            ctx.said.append(t)


def _miter_word(ctx):
    """Task 65: what purple means, once, beside the longest marked edge in the picture, where there is room for it."""
    best = None
    for mt in ctx.sc.drawing.get("miters") or []:
        path = [tuple(q) for q in mt.get("path") or []]
        if len(path) < 2:
            continue
        g = LineString(path).intersection(ctx.win.buffer(-14.0 / ctx.lay.ppu)) if ctx.win is not None else LineString(path)
        seg = max(_parts(g, ("LineString",)), key=lambda q: q.length, default=None)
        if seg is not None and seg.length > 0 and (best is None or seg.length > best[0].length):
            best = (seg, mt)
    if best is None:
        return
    seg, mt = best
    t = f'marked "{clean(mt.get("text") or "Miter", 12)}"'
    m = seg.interpolate(0.5, normalized=True)
    if _say(ctx, (m.x, m.y), t, pic.MITER_EDGE, near=_beside(ctx, seg.coords[0], seg.coords[-1], t), target=seg, optional=True) is not None:
        ctx.said.append(t)


def _letters(ctx, sizes=LETTER_PT, only_inside=False) -> dict:
    """Each piece's letter inside it (the part of it in the window), as big as fits; else beside it with a leader. Returns where those inside
    stand: {letter: (x, y, rotation, font size, the stone it stands on)}."""
    lay, win, inside = ctx.lay, ctx.win, {}
    for p in ctx.sc.pieces:
        if not p.label:
            continue
        g = p.stone if win is None else p.stone.intersection(win)
        g = max(_parts(g, ("Polygon",)), key=lambda q: q.area, default=None)
        if g is None:
            continue
        b = g.bounds
        spot = pic._inside(lay, g, p.label, sizes, "bold", (b[3] - b[1]) > 1.4 * (b[2] - b[0]))
        if spot is not None:
            x, y, rot, fs = spot
            mk.put(ctx.ax, lay, (x, y), p.label, pic.PIECE_EDGE, fs, near=[(x, y, rot)], weight="bold", rot=rot)
            inside[p.label] = (x, y, rot, fs, g)
        elif not only_inside:
            c = g.representative_point()
            mk.put(ctx.ax, lay, (c.x, c.y), p.label, pic.PIECE_EDGE, sizes[-1], weight="bold", target=g, lead_color=pic.PIECE_EDGE,
                   near=[(c.x, b[3] + 14.0 / lay.ppu), (c.x, b[1] - 14.0 / lay.ppu)], optional=win is not None)
    return inside


def _who(sc, label) -> str:
    """'A' for a piece, 'the kept stone' when the finding names no piece."""
    return label if label else "the kept stone"


def _toward_slab(sc, g, margin: float = 1.0):
    """Task 65: the square window round a shape, moved so that no more than `margin` of it lies off the slab (a cut along
    the slab's edge: the picture's room is on the slab, where the texts can stand, not past its edge)."""
    b = g.bounds
    side = max(b[2] - b[0], b[3] - b[1], SPAN_MIN)
    c = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]
    if sc.slab is not None:
        sb = sc.slab.bounds
        for k in (0, 1):
            lo, hi = sb[k] - margin, sb[k + 2] + margin
            if hi - lo >= side:
                c[k] = min(max(c[k], lo + side / 2), hi - side / 2)
    return sbox(c[0] - side / 2, c[1] - side / 2, c[0] + side / 2, c[1] + side / 2)


# ---------------------------------------------------------------------------------------------------------------------
# the close-ups, by rule: where to look (the window), the lines that show what was measured, and their texts
# ---------------------------------------------------------------------------------------------------------------------
def _n(f, key):
    v = (f.get("numbers") or {}).get(key)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _c1(sc, f):
    """The cut and its slot past one end, the part inside the piece in red. Task 65 (the shop, 2026-12-17, on two cuts
    whose arrows in the CAM point away from the piece: "are you sure that blade is cutting towards blue piece?"): a dot
    where the blade goes straight down (the cut's start) or comes straight up (its end); an arrow for the way the cut
    runs, as the CAM draws it; and the slot on the top face drawn its reach both ways from the dot, because a round blade
    at full depth cuts the top that far to both sides of where it stands, whichever way it then moves. From the dot to
    the piece, how far the slot reaches past it, how far it runs in."""
    n = f.get("numbers") or {}
    start, end = _pt(n.get("start")), _pt(n.get("end"))
    reach, into, gap = _n(f, "reach"), _n(f, "into"), _n(f, "to_piece")
    past = n.get("past")
    who = f.get("piece") or "the outline"           # a piece by its letter; an outline this program does not cut
    s = sc.step(f.get("step")) or {}
    half = float(s.get("half_slot") or 0.07)
    if past in ("end", "start") and start and end and reach is not None and gap is not None:
        stop = end if past == "end" else start
        u = _unit(start, end) if past == "end" else _unit(end, start)        # from the cut out past its end
        tip = (stop[0] + u[0] * reach, stop[1] + u[1] * reach)
        edge = (stop[0] + u[0] * gap, stop[1] + u[1] * gap)
        back = (stop[0] - u[0] * reach, stop[1] - u[1] * reach)
        focus = _toward_slab(sc, LineString([back, tip]).buffer(max(reach, 2.0)))
        n_ = (-u[1], u[0])
        run = _unit(start, end)                      # the way the cut runs
        down = past == "start" and n.get("down")
        up = past == "end" and n.get("up")
        dot = "blade goes down here" if down else "blade comes up here" if up else "the cut starts here" if past == "start" else "blade stops"
        length = math.dist(start, end)

        def lines(ctx):
            g = _band(back, tip, half)               # the slot on the top face, its reach both ways from the dot
            if g is not None and 2 * half * ctx.lay.ppu >= 3.0:            # Task 70: see-through, the piece's edge in sight
                _fill(ctx.ax, g, ctx.win, fc=pic.SLOT, ec=pic.BLADE, lw=0.8, alpha=0.55, zorder=4.6)
            elif g is not None:
                _line(ctx.ax, LineString([back, tip]), ctx.win, color=pic.SLOT, lw=3.4, zorder=5)
            g = _band(edge, tip, half)
            if g is not None:
                _fill(ctx.ax, g, ctx.win, fc=INTO, ec=INTO, lw=0.8, alpha=0.75, zorder=4.7)
            k = (half + 16.0 / ctx.lay.ppu)          # the distance to the piece, drawn beside the slot
            a, b = (stop[0] + n_[0] * k, stop[1] + n_[1] * k), (edge[0] + n_[0] * k, edge[1] + n_[1] * k)
            ctx.dims = [(a, b)] if gap >= 1 / 16 else []     # (the blade goes down right at the piece: nothing to measure)
            if ctx.dims:
                _dim(ctx, a, b)
            # the way the cut runs: an arrow beside the cut itself, on the other side of it
            k2 = half + 22.0 / ctx.lay.ppu
            L = max(1.0, min(0.7 * reach, 0.45 * length))
            far = min(0.55 * reach, max(0.0, length - L))                                               # clear of the dot's own words
            m0 = (stop[0] - u[0] * (far + L / 2), stop[1] - u[1] * (far + L / 2))                        # on the cut's own part
            c = (m0[0] - n_[0] * k2, m0[1] - n_[1] * k2)
            tail, head = (c[0] - run[0] * L / 2, c[1] - run[1] * L / 2), (c[0] + run[0] * L / 2, c[1] + run[1] * L / 2)
            h = 9.0 / ctx.lay.ppu
            _line(ctx.ax, LineString([tail, head]), ctx.win, color=pic.BLADE, lw=2.4, zorder=8)
            for sgn in (1, -1):
                q = (head[0] - run[0] * h + n_[0] * sgn * h * 0.55, head[1] - run[1] * h + n_[1] * sgn * h * 0.55)
                _line(ctx.ax, LineString([q, head]), ctx.win, color=pic.BLADE, lw=2.4, zorder=8)
            ctx.arrow = (tail, head)
            _dot(ctx, stop)

        def texts(ctx):
            # the two the picture is for go first and are always written; the rest where there is room, shorter if need be
            _say(ctx, stop, dot, DIM, near=_round(ctx, stop, dot, d=10.0 / ctx.lay.ppu), always=True)
            ctx.said.append(dot)
            t = f"slot reaches back {inch(reach)}" if past == "start" else f"slot reaches {inch(reach)} past the end"
            if _fit(ctx, stop, tip, [t], pic.BLADE) is None:
                _say(ctx, ((stop[0] + tip[0]) / 2, (stop[1] + tip[1]) / 2), t, pic.BLADE, near=_beside(ctx, stop, tip, t), target=LineString([stop, tip]))
                ctx.said.append(t)
            if into is not None:
                _fit(ctx, edge, tip, [f"{inch(into)} along the edge of {who}", f"{inch(into)} along its edge"] if n.get("graze") else
                     [f"slot runs {inch(into)} into {who}", f"{inch(into)} into {who}"], INTO)
            for a, b in ctx.dims:
                _fit(ctx, a, b, [f"{inch(gap)} to {who}", inch(gap)], DIM)
            tail, head = ctx.arrow                   # the arrow carries the step's number: one text for both
            if _fit(ctx, tail, head, [f"step {f.get('step')} runs this way"], pic.BLADE) is not None:
                ctx.said.append(f"step {f.get('step')}")
            if n.get("marked") and not f.get("piece"):       # what the outline is, in the CNC programmer's own words
                o = min((q for q in sc.others if q.poly.buffer(0.3).contains(Point(_pt(f["at"])))), key=lambda q: q.poly.area, default=None)
                g = o.poly.intersection(ctx.win.buffer(-10.0 / ctx.lay.ppu)) if o is not None else None
                g = max(_parts(g, ("Polygon",)), key=lambda q: q.area, default=None) if g is not None else None
                if g is not None:
                    t = f"'{clean(n['marked'], 24)}': not cut here"
                    spot = pic._inside(ctx.lay, g, t, (TEXT_PT, MIN_PT), "bold", False)
                    if spot is not None:
                        mk.put(ctx.ax, ctx.lay, spot[:2], t, pic.KEPT, spot[3], near=[spot[:3]], weight="bold", rot=spot[2])
                        ctx.said.append(t)
        return SimpleNamespace(focus=focus, lines=lines, texts=texts)
    # the cut itself runs in the piece, or both ends of its slot do: the place, and how far
    at = _pt(f.get("at"))
    path = [tuple(q) for q in s.get("path") or []] or ([start, end] if start and end else [])
    focus = (LineString(path).buffer(reach or 4.0) if len(path) >= 2 and LineString(path).length < 40 else Point(at).buffer(6.0))

    def lines(ctx):
        _hoop(ctx, at, INTO)

    def texts(ctx):
        t = (f"the slot runs {inch(into)} into {who}" if into is not None else f"the slot runs into {who}")
        _say(ctx, at, t, INTO, near=_round(ctx, at, t, d=20.0 / ctx.lay.ppu), always=True)
        ctx.said.append(t)
        if reach is not None:
            t = f"slot {inch(reach)} past each end"
            q = _pt(n.get("end")) or at
            _say(ctx, q, t, pic.BLADE, near=_round(ctx, q, t), optional=True)
            ctx.said.append(t)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def _a8(sc, f):
    """The slab edge, the cut, the piece's edge, the limit. Task 70 (the shop, 2026-12-18: only where the blade cuts the
    piece counts): measured along the piece, from its edge to the slab's edge at the closest point the blade cuts it."""
    n = f.get("numbers") or {}
    at, edge = _pt(f.get("at")), _pt(n.get("edge_at"))
    gat, gedge = _pt(n.get("gap_at")), _pt(n.get("gap_edge"))
    least, pgap, limit = _n(f, "stone_at"), _n(f, "piece_gap"), _n(f, "limit")
    least = least if least is not None else _n(f, "least_stone")
    main = [p for p in ([gat, gedge] if gat and gedge else [at, edge]) if p] or [at]
    if len(main) == 2 and math.dist(main[0], main[1]) > 1e-9:  # a point 2" into the slab: the edge sits low in the picture
        u = _unit(main[1], main[0])
        main.append((main[0][0] + u[0] * 2.0, main[0][1] + u[1] * 2.0))
    focus = (LineString(main) if len(main) > 1 else Point(main[0])).buffer(1.2)

    def lines(ctx):
        ctx.dims = []
        if gat and gedge and pgap is not None and math.dist(gat, gedge) > 1e-9 and ctx.win.contains(Point(gat)):
            ctx.dims.append(("piece", gat, gedge))
            _dim(ctx, gat, gedge, color=mk.SEV[f["level"]], lw=1.4)

    def texts(ctx):
        who = f.get("piece") or "the piece"
        for what, a, b in ctx.dims:
            _dim_text(ctx, a, b, f"{inch(pgap)} from {who} to the slab's edge", color=mk.SEV[f["level"]])
        if least is not None and at is not None:     # the stone outside the blade there, beside the cut
            t = f"{inch(least)} of stone outside the blade" if least >= 0 else f"the blade is {inch(-least)} off the slab"
            if _say(ctx, at, t, DIM, near=_round(ctx, at, t, d=30.0 / ctx.lay.ppu), optional=True) is not None:
                ctx.said.append(t)
        if limit is not None:
            t = f"limit {inch(limit)}"
            q = ctx.dims[0][2] if ctx.dims else (edge or at)
            _say(ctx, q, t, GREY, near=_round(ctx, q, t, d=30.0 / ctx.lay.ppu), optional=False)
            ctx.said.append(t)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts, span=SPAN_SMALL)


def _a3(sc, f):
    """Both pieces, both cuts, the gap at its narrowest and its widest, the limit."""
    n = f.get("numbers") or {}
    narrow, wide = n.get("narrow"), n.get("wide")
    gap, gmax, limit = _n(f, "gap"), _n(f, "gap_max"), _n(f, "limit")
    at = _pt(f.get("at"))
    a0 = [_pt(q) for q in narrow] if narrow else None
    a1 = [_pt(q) for q in wide] if wide else None
    centre = Point(((a0[0][0] + a0[1][0]) / 2, (a0[0][1] + a0[1][1]) / 2)) if a0 else Point(at)
    focus = centre.buffer(1.5)
    if a1 and Point(a1[0]).distance(centre) < 4.0:   # the widest place too, when it is near
        focus = focus.union(Point(a1[0]).buffer(1.0))

    def lines(ctx):
        ctx.dims = []
        if a0:
            ctx.dims.append(("narrow", a0[0], a0[1]))
            _dim(ctx, a0[0], a0[1], color=mk.SEV[f["level"]])
        if a1 and gmax is not None and gmax - (gap or 0) > 0.02 and ctx.win.contains(Point(a1[0])) and ctx.win.contains(Point(a1[1])):
            ctx.dims.append(("wide", a1[0], a1[1]))
            _dim(ctx, a1[0], a1[1])

    def texts(ctx):
        same = gmax is None or gap is None or gmax - gap <= 0.02
        for what, a, b in ctx.dims:
            if what == "narrow":
                _dim_text(ctx, a, b, f"{inch(gap)} apart" if same else f"{inch(gap)} at the narrowest", color=mk.SEV[f["level"]])
            else:
                _dim_text(ctx, a, b, f"{inch(gmax)} at the widest")
        if not same and not any(w == "wide" for w, _, _ in ctx.dims):     # the widest place is out of the picture
            t = f"widest {inch(gmax)}"
            q = a0[0] if a0 else at
            if _say(ctx, q, t, DIM, near=_round(ctx, q, t, d=40.0 / ctx.lay.ppu), optional=True) is not None:
                ctx.said.append(t)
        if limit is not None:
            t = f"limit {inch(limit)}"
            q = a0[1] if a0 else at
            _say(ctx, q, t, GREY, near=_round(ctx, q, t, d=40.0 / ctx.lay.ppu))
            ctx.said.append(t)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts, span=SPAN_SMALL)


def _a4(sc, f):
    """The rectangle that could be saved, the slot that runs into it, both sizes."""
    n = f.get("numbers") or {}
    x, y, w, h = (_n(f, k) for k in ("x", "y", "width", "height"))
    left, left_at = n.get("left"), n.get("left_at")
    into = _n(f, "into")
    at = _pt(f.get("at"))
    rect = Polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)]) if None not in (x, y, w, h) else Point(at).buffer(6.0)
    kept = (Polygon([(left_at[0], left_at[1]), (left_at[0] + left[0], left_at[1]), (left_at[0] + left[0], left_at[1] + left[1]),
                     (left_at[0], left_at[1] + left[1])]) if left and left_at else None)
    if kept is not None and kept.symmetric_difference(rect).area < 1.0:
        kept = None                                  # what is left is the same rectangle: drawn once
    focus = rect.union(Point(at).buffer(2.0)) if at else rect
    s = sc.step(f.get("step")) or {}
    run = [tuple(q) for q in (sc.slots.get(str(f.get("step"))) or [])]
    path = [tuple(q) for q in s.get("path") or []]

    def lines(ctx):
        _line(ctx.ax, LineString(rect.exterior.coords), ctx.win, color=pic.LEFTOVER, lw=2.4, ls=(0, (7, 4)), zorder=7)
        if kept is not None:
            _line(ctx.ax, LineString(kept.exterior.coords), ctx.win, color=pic.UNCUT, lw=2.0, ls=(0, (2, 3)), zorder=7)
        if len(run) == 2 and len(path) >= 2:         # the end of the slot on the top face that runs into the left-over
            ends = [LineString([run[0], path[0]]), LineString([path[-1], run[1]])]
            g = min(ends, key=lambda e: e.distance(Point(at))) if at else ends[1]
            _line(ctx.ax, g, ctx.win, color=INTO, lw=3.2, zorder=7)
        if at:
            _hoop(ctx, at, INTO, r_pt=13.0)

    def texts(ctx):
        t = f"could be saved:\n{inch(w)} × {inch(h)}"
        c = rect.centroid
        _say(ctx, (c.x, c.y), t, pic.LEFTOVER, near=[(c.x, c.y)] + _round(ctx, (c.x, c.y), t), target=rect)
        ctx.said.append(t)
        if at and into is not None:
            t = f"slot runs {inch(into)}\ninto it"
            _say(ctx, at, t, INTO, near=_round(ctx, at, t, d=22.0 / ctx.lay.ppu), always=True)
            ctx.said.append(t)
        if left:
            t = f"left with these cuts:\n{inch(left[0])} × {inch(left[1])}"
            q = (kept.centroid.x, kept.centroid.y) if kept is not None else (c.x, c.y)
            _say(ctx, q, t, pic.UNCUT, near=_round(ctx, q, t, d=30.0 / ctx.lay.ppu), target=kept)
            ctx.said.append(t)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def _takes(n) -> str:
    """The first two parts of a sink's room to its panel (the shop, 2026-12-26: the lip does not begin at the cut-out): '1/8" reveal + 1" lip,'; ""
    where the outline round the cut-out is the rim itself, or for a finding stored before the reveal was."""
    return f"{inch(n['over'])} reveal + {inch(n['lip'])} lip,\n" if n.get("over") and n.get("lip") is not None else ""


def _a1(sc, f):
    """The cut-out, the wall edge and the cabinet panels, each distance with its limit."""
    n = f.get("numbers") or {}
    c = sc.piece(f.get("piece"))
    sink = next((s for s in sc.drawing.get("sinks") or [] if s.get("label") == f.get("piece")), None)
    at = _pt(f.get("at"))
    geoms = [c.poly] if c is not None else [Point(at).buffer(8.0)]
    for ln in (sink or {}).get("lines") or []:
        geoms.append(LineString([ln["a"], ln["b"]]) if math.dist(ln["a"], ln["b"]) > 1e-9 else Point(ln["a"]))
    focus = geoms[0]
    for g in geoms[1:]:
        focus = focus.union(g)
    focus = focus.buffer(3.0)
    panels = sorted(n.get("panels") or [])
    wall = _n(f, "wall")
    lim_w = (sink or {}).get("wall_limit")
    lim_p = (sink or {}).get("panel_limit")

    def lines(ctx):
        for cab in sc.drawing.get("cabinets") or []:
            if len(cab.get("outline") or []) >= 3:
                _line(ctx.ax, LineString(cab["outline"]), ctx.win, color=mk.SINK, lw=1.8, ls=(0, (5, 3)), zorder=3)
        if c is not None:
            _ring(ctx.ax, c.poly, ctx.win, color=mk.SEV[f["level"]] if f["level"] in mk.SEV else DIM, lw=2.6, zorder=6)
        ctx.dims = []
        for ln in (sink or {}).get("lines") or []:
            a, b = _pt(ln["a"]), _pt(ln["b"])
            if math.dist(a, b) > 1e-9:
                ctx.dims.append((ln["what"], a, b, float(ln["d"])))
                _dim(ctx, a, b, color=mk.SET)

    def texts(ctx):
        for what, a, b, d in ctx.dims:
            if what == "panel":
                v = min(panels, key=lambda p: abs(p - d)) if panels else d         # the finding's own number
                room = n.get("anchors") if f.get("level") == "CRITICAL" else None   # Task 52: what is left for the anchors
                if room is not None and abs(v - min(panels or [v])) < 1e-6:
                    t = f"{inch(v)} to the panel:\n" + (f"on its base it needs {inch(n['need'])}" if n.get("held") == "base" and n.get("need") else
                                                        _takes(n) + f"{inch(max(room, 0.0))} for the anchors (need {inch(n.get('limit') or 0.75)})")
                else:
                    t = f"{inch(v)} to the panel" + (f" (limit {inch(lim_p)})" if lim_p else "")
            elif what == "behind":                   # Task 71 (M1): no drawing says where the wall is
                t = f"{inch(d)} behind it" + (f" (limit {inch(lim_w)})" if lim_w else "")
            else:
                v = wall if wall is not None else d
                t = f"{inch(v)} to the wall" + (f" (limit {inch(lim_w)})" if lim_w else "")
            _dim_text(ctx, a, b, t, color=mk.SET)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def _jet(sc, f):
    """The pierce or the run, the piece edge, the distance inside the piece (C2, A2), or where the run is wrong (C3, S2)."""
    n = f.get("numbers") or {}
    at, edge = _pt(f.get("at")), _pt(n.get("edge_at"))
    rule = f.get("rule")
    focus = (LineString([at, edge]) if edge and math.dist(at, edge) > 1e-9 else Point(at)).buffer(4.5)
    s = sc.step(f.get("step")) or {}

    def lines(ctx):
        path = [tuple(q) for q in s.get("path") or []]
        if len(path) >= 2:
            _line(ctx.ax, LineString(path), ctx.win, color=pic.JET, lw=3.2, zorder=7)
        ctx.dims = []
        if edge and math.dist(at, edge) > 1e-9:
            ctx.dims.append((at, edge))
            _dim(ctx, at, edge, color=mk.SEV[f["level"]])
        _hoop(ctx, at, mk.SEV[f["level"]], r_pt=12.0)
        _dot(ctx, at, color=pic.JET)

    def texts(ctx):
        who = _who(sc, f.get("piece"))
        if rule == "C2":
            d = _n(f, "inside")
            t = f"{inch(d)} inside the edge of {who}"
        elif rule == "A2" and n.get("kind") == "way out":            # Task 73: how the run ends
            v = n.get("verdict")
            t = (f"{inch(_n(f, 'into'))} into {who}" if v == "crosses" else f"{inch(_n(f, 'distance'))} inside {who}" if v == "inside" else
                 "no move away from the edge" if v == "no move" else f"{inch(_n(f, 'distance'))} from the edge of {who}")
        elif rule == "A2":
            d, lim = _n(f, "distance"), _n(f, "limit")
            t = f"{inch(d)} from the edge" + (f" of piece {who}" if n.get("waste") else "") + (f" (at least {inch(lim)})" if lim is not None else "")
        elif rule == "C3":
            t = f"offset onto {who}: {inch(_n(f, 'undersize'))} too small" if _n(f, "undersize") is not None else f"offset onto {who}"
        else:
            t = "the run starts in solid stone"
        if ctx.dims:
            a, b = ctx.dims[0]
            _dim_text(ctx, a, b, t, color=mk.SEV[f["level"]])
        else:
            _say(ctx, at, t, mk.SEV[f["level"]], near=_round(ctx, at, t, d=22.0 / ctx.lay.ppu), always=True)
            ctx.said.append(t)
        start = "pierce" if s.get("kind") == "pierce" else "the run starts here"
        if n.get("kind") == "way out":
            start = "on its way out" if n.get("verdict") == "crosses" else "the jet goes off here"
        _say(ctx, at, start, pic.JET, near=_round(ctx, at, start, d=18.0 / ctx.lay.ppu), optional=True)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def stretches(f: dict) -> list:
    """S6: the places left uncut, each (x, y, inches)."""
    return [(float(r[0]), float(r[1]), float(r[2])) for r in (f.get("numbers") or {}).get("stretches") or [] if len(r) == 3]


def _s6(sc, f, part=None):
    """The stretch left uncut, marked, with its length. Task 59: `part` (from 1): one place of several, alone in its
    picture, its uncut line thick and bright."""
    n = f.get("numbers") or {}
    at = _pt(f.get("at"))
    rows = stretches(f)
    if part is not None and 1 <= part <= len(rows):
        rows = [rows[part - 1]]
        at = (rows[0][0], rows[0][1])
    focus = Point(at).buffer(5.0)
    own = []                                         # the uncut lines of this place
    for u in sc.drawing.get("uncut") or []:
        for line in u.get("lines") or []:
            if len(line) >= 2 and LineString(line).distance(Point(at)) <= (rows[0][2] if rows else 3.0):
                own.append(LineString(line))

    def lines(ctx):
        for g in own:                                # Task 70: thin enough to show what lies under it
            _line(ctx.ax, g, ctx.win, color=pic.UNCUT, lw=4.0, zorder=9)
        _hoop(ctx, at, pic.UNCUT, r_pt=22.0 if own else 18.0)

    def texts(ctx):
        for x, y, L in rows:
            if ctx.win.contains(Point(x, y)):
                t = f"{inch(L)} not cut through"
                _say(ctx, (x, y), t, pic.UNCUT, near=_round(ctx, (x, y), t, d=24.0 / ctx.lay.ppu), always=True)
                ctx.said.append(t)
        if not rows:
            t = f"{inch(_n(f, 'left'))} not cut through" if _n(f, "left") is not None else "not cut through"
            _say(ctx, at, t, pic.UNCUT, near=_round(ctx, at, t, d=24.0 / ctx.lay.ppu), always=True)
            ctx.said.append(t)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def places(f: dict) -> int:
    """How many pictures a finding gets: an S6 one per place left uncut (Task 59), one per strip (Task 64); else one."""
    if f is None or f.get("rule") != "S6":
        return 1
    n = f.get("numbers") or {}
    if n.get("kind") == "strip":
        return max(1, len(n.get("strips") or []))
    return max(1, len(stretches(f)))


def _strip_shot(sc, f, part=None):
    """Task 64 (the shop, 2026-12-17: "I dont understand the sense of the warning"): a piece that comes off the table
    with a strip of stone stuck to its edge. The strip in orange with its width; the cut that runs beside it, at its real
    width, with its step and the piece it cuts along; the piece's edge line; zoomed in so that the strip shows."""
    n = f.get("numbers") or {}
    rows = [d for d in n.get("strips") or [] if len(d.get("edge") or []) >= 2 and len(d.get("strip") or []) >= 3]
    if not rows:
        return _s6(sc, f, part)
    d = rows[part - 1] if part is not None and 1 <= part <= len(rows) else rows[0]
    edge = LineString([tuple(q) for q in d["edge"]])
    strip = _poly([tuple(q) for q in d["strip"]])
    cuts = [g for g in (_poly([tuple(q) for q in c]) for c in d.get("cut") or []) if g is not None]
    who = f.get("piece") or ""
    focus = edge.buffer(0.6)
    span = max(edge.length + 1.4, 3.0)
    s = sc.step(d.get("step")) or {}
    jet = (d.get("step_kind") or s.get("kind")) == "jet"

    def lines(ctx):
        for g in cuts:                               # the cut beside the strip, as wide as it really is: see-through (Task 70)
            _fill(ctx.ax, g, ctx.win, fc=pic.JET if jet else pic.BLADE, ec=pic.JET if jet else pic.BLADE, lw=0.8, alpha=SLOT_SEE, zorder=7)
        if strip is not None:                        # the strip itself: a light fill with a thin outline
            _fill(ctx.ax, strip, ctx.win, fc=pic.UNCUT, ec="none", alpha=0.45, zorder=8)
            _ring(ctx.ax, strip, ctx.win, color=pic.UNCUT, lw=1.0, zorder=8.5)
        _line(ctx.ax, edge, ctx.win, color=pic.PIECE_EDGE, lw=1.8, zorder=9)

    def side(ctx, text, out, far, shares):
        """Spots for a text beside the edge, on one side of it (out: the strip's side; else the piece's), `far` past it."""
        lay = ctx.lay
        w, h = lay.measure(text, TEXT_PT, "bold")
        gap = lay.gap_for(TEXT_PT) + 3.0 / lay.ppu
        v = nrm if out else (-nrm[0], -nrm[1])
        spots = []
        for t in shares:
            p = edge.interpolate(t, normalized=True)
            spots.append(mk.off((p.x + v[0] * far, p.y + v[1] * far), v, w, h, gap))
        return spots

    a, b = edge.coords[0], edge.coords[-1]
    u = _unit(a, b)
    nrm = (-u[1], u[0])                              # from the piece's edge into the strip, away from the piece
    m0 = edge.interpolate(0.5, normalized=True)
    if strip is not None and (strip.centroid.x - m0.x) * nrm[0] + (strip.centroid.y - m0.y) * nrm[1] < 0:
        nrm = (-nrm[0], -nrm[1])
    w = float(d.get("width") or 0.0)
    wide = float((sc.data.get("machine") or {}).get("jet_kerf" if jet else "blade_kerf") or (0.08 if jet else 0.135))

    def put(ctx, text, color, out, far, shares, target, optional=False):
        """The text on its own side of the edge, on one line or else on two; else wherever `_say` finds room."""
        lay = ctx.lay
        for tx in (text, _two_lines(text)):
            w_, h_ = lay.measure(tx, TEXT_PT, "bold")
            for x, y in side(ctx, tx, out, far, shares):
                if lay.free(x, y, w_, h_, gap=lay.gap_for(TEXT_PT)) and lay.clear(lay.lead_line(target, lay.rect(x, y, w_, h_))):
                    mk.put(ctx.ax, lay, (m0.x, m0.y), tx, color, TEXT_PT, near=[(x, y)], lead_color=color, target=target, always_lead=True)
                    ctx.said.append(text)
                    return
        if _say(ctx, (m0.x, m0.y), text, color, near=side(ctx, text, out, far, shares), target=target, always=True, optional=optional) is not None:
            ctx.said.append(text)

    def texts(ctx):
        t = f"step {d.get('step')}: {'waterjet' if jet else 'blade'}" + (f" along {d['along']}" if d.get("along") else "")
        cut = unary_union(cuts) if cuts else edge    # on the far side of its own cut, in the piece it runs along
        put(ctx, t, pic.JET if jet else pic.BLADE, True, w + wide, (0.3, 0.2, 0.4, 0.5, 0.1, 0.6, 0.7), cut)
        t = (f'strip under 1/32" left ({w:.3f}")' if w < 1 / 32 else f'{inch(w)} strip left ({w:.3f}")')
        put(ctx, t, pic.UNCUT, False, 0.0, (0.5, 0.4, 0.6, 0.3, 0.7), strip if strip is not None else edge)
        if who:
            put(ctx, f"{who}'s {d.get('side') or ''} edge".replace("  ", " "), pic.PIECE_EDGE, False, 0.0, (0.75, 0.85, 0.2, 0.15), edge,
                optional=True)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts, span=span)


def _a9(sc, f):
    """The corner, with the radius asked for; of a program's square corners in one finding (Task 74) those of the piece with the most."""
    at = _pt(f.get("at"))
    c = sc.piece(str(f.get("piece") or "").split(",")[0].strip()) if (f.get("numbers") or {}).get("square") is not None else None
    marks = [_pt(m["at"]) for m in sc.drawing.get("corners") or [] if not m.get("ok") and m.get("text") == "square"
             and c is not None and c.poly.buffer(0.3).contains(Point(m["at"]))]
    focus = (c.poly.buffer(2.0) if c is not None else Point(at).buffer(4.0))

    def lines(ctx):
        for q in marks or [at]:
            _hoop(ctx, q, mk.SEV["WARNING"], r_pt=14.0)

    def texts(ctx):
        drawn, least = _n(f, "drawn"), _n(f, "least")
        if c is not None:
            t = "square: it needs a radius"
            for q in marks or [at]:
                _say(ctx, q, "square", mk.SEV["WARNING"], near=_round(ctx, q, "square", d=20.0 / ctx.lay.ppu), always=True)
            ctx.said.append("square")
            m = c.poly.centroid
            _say(ctx, (m.x, m.y), t, DIM, near=[(m.x, m.y)], optional=True)
            return
        if drawn is not None and least is not None and drawn >= least:
            t = f"square: {TEMPLATER} drew R {inch(drawn)}"
        elif least is not None:
            t = f"square: it needs R {inch(least)} at least"
        else:
            t = "square: it needs a radius"
        _say(ctx, at, t, mk.SEV["WARNING"], near=_round(ctx, at, t, d=22.0 / ctx.lay.ppu), always=True)
        ctx.said.append(t)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def _a12(sc, f):
    """Task 74: a mitered edge whose partner is cut for another thickness of stone: the whole edge with its tilted cut, what this program
    is set for on the piece itself, the partner and what that is set for on the other side of the edge. Any other line of the rule:
    its place."""
    n = f.get("numbers") or {}
    if n.get("kind") != "thickness" or len(n.get("line") or []) != 2:
        return _other(sc, f)
    line = LineString([_pt(q) for q in n["line"]])
    who = str(f.get("piece") or "").split(",")[0].strip()
    p = sc.piece(who)

    def lines(ctx):
        _line(ctx.ax, line, ctx.win, color=mk.SEV["WARNING"], lw=4.0, alpha=0.6, zorder=4.2)

    def texts(ctx):
        a, b = line.coords[0], line.coords[-1]
        u = _unit(a, b)
        into = (-u[1], u[0])
        m = line.interpolate(0.5, normalized=True)
        if p is not None and not p.poly.contains(Point(m.x + into[0] * 0.1, m.y + into[1] * 0.1)):
            into = (-into[0], -into[1])
        for name, v, inner in ((who, n["mine"], True), (str(n.get("to") or ""), n["theirs"], False)):
            way, gap = (into if inner else (-into[0], -into[1])), ctx.lay.gap_for(TEXT_PT) + 3.0 / ctx.lay.ppu
            ok = None if p is None else (lambda box, inner=inner: p.poly.contains(box) if inner else not p.poly.intersects(box))
            for t, last in ((f"{name}:\ncut for {inch(v)} stone", False), (f"{name}:\ncut for\n{inch(v)} stone", True)):
                w, h = ctx.lay.measure(t, TEXT_PT)
                near = [mk.off((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k), way, w, h, gap + d * 8.0 / ctx.lay.ppu)
                        for d in range(24) for k in (0.5, 0.35, 0.65, 0.2, 0.8)]
                if _say(ctx, (m.x, m.y), t, mk.SEV["WARNING"], near=near, target=line, always=True, ok=ok, optional=not last) is not None:
                    break
            ctx.said.append(" ".join(t.split()))
    return SimpleNamespace(focus=line.buffer(5.0), lines=lines, texts=texts)


def _t(sc, f):
    """The program's piece drawn over the templater's piece (T2: his the right way up)."""
    label = f.get("piece")
    p = sc.piece(label)
    tpl = next((t for t in sc.drawing.get("templates") or [] if t.get("label") == label), None)
    at = _pt(f.get("at"))
    focus = p.poly.buffer(3.0) if p is not None else Point(at).buffer(8.0)
    right = (tpl or {}).get("right_way_up") if f.get("rule") == "T2" else None

    def lines(ctx):
        for s in (right or (tpl or {}).get("laid") or []):
            if len(s.get("path") or []) >= 2:
                col = mk.EDGE.get(s.get("color"), GREY)
                _line(ctx.ax, LineString(s["path"]), ctx.win, color=col, lw=5.0 if right else 3.0, alpha=0.75, zorder=5)
        if p is not None:
            _ring(ctx.ax, p.poly, ctx.win, color=pic.PIECE_EDGE, lw=2.4, zorder=6)

    def texts(ctx):
        if p is None:
            return
        b = p.poly.bounds
        t = "this program's piece"
        _say(ctx, (b[0], b[3]), t, pic.PIECE_EDGE, near=[(b[0] + ctx.lay.measure(t, TEXT_PT)[0] / 2, b[3] + 20.0 / ctx.lay.ppu)], target=p.poly)
        if tpl is not None:
            t = f"{cap(TEMPLATER)}'s piece" + (", the right way up" if right else "")
            _say(ctx, (b[2], b[1]), t, mk.EDGE["red"] if right else GREY,
                 near=[(b[2] - ctx.lay.measure(t, TEXT_PT)[0] / 2, b[1] - 20.0 / ctx.lay.ppu)], optional=False)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def _a10(sc, f):
    """A10 (Task 46): a piece's line shows the piece with every cut-out the templater drew on it, as it lies on the
    layout, each marked ✓ (cut as he drew it, or not cut as he wrote) or ✗ (not in the program, off, cut against his
    note, or added); a single finding shows its cut-out with ✗ and what is wrong."""
    n = f.get("numbers") or {}
    rows = [r for r in n.get("cutouts") or [] if r.get("at")]
    at = _pt(f.get("at"))
    p = sc.piece((f.get("piece") or "").split(",")[0].strip())
    if rows:
        focus = Point(rows[0]["at"]).buffer(3.0)
        for r in rows[1:]:
            focus = focus.union(Point(r["at"]).buffer(3.0))
        if p is not None and p.poly.area < 6 * focus.envelope.area:
            focus = focus.union(p.poly)
    else:
        state = {"added": f"not in {TEMPLATER}'s drawing", "missing": "not in the program", "against note": f"cut, and {TEMPLATER} wrote not to",
                 "off": f"not where {TEMPLATER} drew it", "not moved": f"where it is drawn; {TEMPLATER} wrote to move it"}.get(n.get("state"), n.get("state") or "")
        rows = [dict(name=n.get("cutout") or "cut-out", at=list(at), state=state, ok=False)]
        focus = Point(at).buffer(5.0)
    outlines = [c["path"] for t in sc.drawing.get("templates") or [] for c in t.get("cutouts") or [] if len(c.get("path") or []) >= 2]

    def lines(ctx):
        for path in outlines:            # the templater's cut-outs, dashed, under the program's
            _line(ctx.ax, LineString(path), ctx.win, color=TEMPLATE_CUT, lw=2.0, ls=(0, (3, 2)), zorder=6)
        for r in rows:
            _hoop(ctx, tuple(r["at"]), TICK if r.get("ok") else mk.SEV["CRITICAL"], r_pt=13.0)

    def texts(ctx):
        for r in rows:
            q = tuple(r["at"])
            if not ctx.win.contains(Point(q)):
                continue
            mark = "✓" if r.get("ok") else "✗"
            t = f"{mark} {r['name']}" + ("" if r.get("ok") and r.get("state") in ("as drawn", "cut") else f":\n{r.get('state')}")
            _say(ctx, q, t, TICK if r.get("ok") else mk.SEV["CRITICAL"], near=_round(ctx, q, t, d=20.0 / ctx.lay.ppu), always=True)
            ctx.said.append(t)
    return SimpleNamespace(focus=focus, lines=lines, texts=texts)


def _other(sc, f):
    """Any other finding: its place, with its mark."""
    at = _pt(f.get("at"))
    return SimpleNamespace(focus=Point(at).buffer(6.0), lines=lambda ctx: None,
                           texts=lambda ctx: mk.f_marker(ctx.ax, ctx.lay, 0, SimpleNamespace(at=at, piece="", severity=f["level"]), F_PT, [],
                                                         at, cross=True, txt=f["id"]))


SHOTS = {"C1": _c1, "A8": _a8, "A3": _a3, "A4": _a4, "A1": _a1, "C2": _jet, "C3": _jet, "S2": _jet, "A2": _jet, "S6": _s6, "A9": _a9,
         "T2": _t, "T3": _t, "A10": _a10, "M1": _a1, "A12": _a12}


# ---------------------------------------------------------------------------------------------------------------------
# the pictures
# ---------------------------------------------------------------------------------------------------------------------
def _title(fig, lines, top_in, height_in):
    """The title over the drawing: (text, size, colour, bold) each, one under the other, from the top."""
    y = top_in
    for text, fs, col, bold in lines:
        fig.text(0.03, 1 - y / height_in, text, fontsize=fs, color=col, weight="bold" if bold else "normal", va="top", ha="left")
        y += fs * 1.45 / 72


def closeup(data: dict, f: dict, part: int | None = None, of: int | None = None):
    """One close-up: (figure, axes, Layout, the texts with numbers it shows). Raises when the finding has no place.
    Task 59: two pieces too close (A3) get the two-panel picture; `part` of `of`: one place of a piece not cut free."""
    if not f.get("at"):
        raise ValueError("the finding has no place")
    if f.get("rule") == "A3" and (f.get("numbers") or {}).get("narrow"):
        return a3_picture(data, f)
    sc = Scene(data)
    if f.get("rule") == "S6" and (f.get("numbers") or {}).get("kind") == "strip":
        shot = _strip_shot(sc, f, part)              # Task 64: a strip of stone left on a piece's edge
    elif f.get("rule") == "S6" and part:
        shot = _s6(sc, f, part)
    else:
        shot = SHOTS.get(f.get("rule"), _other)(sc, f)
    b = shot.focus.bounds
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    span = max(b[2] - b[0], b[3] - b[1], getattr(shot, "span", SPAN_MIN))
    fig = plt.figure(figsize=(W_IN, W_IN), dpi=DPI, facecolor="white")
    aw, ah = W_IN - 0.3, W_IN - TITLE_IN - 0.15
    rect = [0.15 / W_IN, 0.15 / W_IN, aw / W_IN, ah / W_IN]
    bg, ax = fig.add_axes(rect), fig.add_axes(rect)
    for a in (bg, ax):
        a.axis("off")
    ax.patch.set_alpha(0.0)
    scale = min(aw / span, ah / span)
    hw, hh = aw / scale / 2, ah / scale / 2
    for a in (bg, ax):
        a.set_xlim(cx - hw, cx + hw)
        a.set_ylim(cy - hh, cy + hh)
        a.set_aspect("equal")
    win = sbox(cx - hw, cy - hh, cx + hw, cy + hh)
    lay = mk.Layout(72 * scale, bounds=(cx - hw, cx + hw, cy - hh, cy + hh), ax=ax, rel=REL)
    ctx = SimpleNamespace(fig=fig, bg=bg, ax=ax, lay=lay, win=win, sc=sc, f=f, said=[], dims=[], focus=focus_of(f))
    _base(ctx, thin=False)
    shot.lines(ctx)
    lay.keepout.append(Point(_pt(f["at"])).buffer(6.0 / lay.ppu))
    shot.texts(ctx)
    _step_numbers(ctx)
    _miter_word(ctx)
    _letters(ctx, only_inside=True)
    col = mk.SEV.get(f["level"], DIM)
    holes = {c.label for c in sc.cutouts}
    what = ("cut-out" if f.get("piece") in holes else "piece") if f.get("piece") and "," not in f["piece"] else "pieces"
    where = [LEVEL_WORD.get(f["level"], f["level"].lower())] + ([f"step {f['step']}"] if f.get("step") else []) + \
            ([f"{what} {f['piece']}"] if f.get("piece") else [])
    if f.get("rule") == "A10" and f["level"] == "INFO":          # a piece's line (Task 46): as the templater wanted, or not
        ok = bool((f.get("numbers") or {}).get("ok"))
        col = TICK if ok else mk.SEV["CRITICAL"]
        where = [("✓ as " if ok else "✗ not as ") + f"{TEMPLATER} wanted"] + ([f"piece {f['piece']}"] if f.get("piece") else [])
    head = f"{f['level']} {f['id']}" + (f" ({part} of {of})" if part and of else "") + f" · {f.get('topic') or f.get('rule')}"
    if f.get("rule") == "A10" and f["level"] == "INFO":
        head = f"{f['id']} · {f.get('topic') or f.get('rule')}"
    _title(fig, [(head, TITLE_PT, col, True), (" · ".join(where), SUB_PT, GREY, False)], 0.12, W_IN)
    return fig, ax, lay, ctx.said


def _strip(ax, x0, x1, y0, y1, fc, ec="none", hatch=None, z=2):
    ax.add_patch(Patch([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True, fc=fc, ec=ec, hatch=hatch, lw=1.4, zorder=z))


INSET_ROW_IN = 2.3           # Task 70: the row under the run that holds the inset (its words, then the inset itself)
INSET_WORDS_IN = 0.62        # ... of it, the two lines of words above the inset


def _a3_inset_draw(fig, sc, inset, narrow, wide, gap, groups, kerf, apart, col) -> list:
    """Task 70 (the shop, 2026-12-18: "draw more elegantly so everything can be seen in details"): the inset of a gap too
    narrow to see at the run's scale, INSET_MAG times or more: both pieces' edges, both passes' slots as see-through bands
    with a thin line down their middle, the stone left between the two slots hatched with its width across it, at the
    narrowest point. Above it, in words: how much it is magnified, and that width. Returns the words it wrote."""
    x0, y0, iw, ih = inset["rect"]
    W, H = fig.get_size_inches()
    ix = fig.add_axes([x0 / W, y0 / H, iw / W, ih / H])
    ix.set_xticks([])
    ix.set_yticks([])
    for sp in ix.spines.values():
        sp.set_color(GREY)
        sp.set_linewidth(1.0)
    c, k = inset["centre"], inset["scale"]
    hw, hh = iw / k / 2, ih / k / 2
    ix.set_xlim(c[0] - hw, c[0] + hw)
    ix.set_ylim(c[1] - hh, c[1] + hh)
    ix.set_aspect("equal")
    win = sbox(c[0] - hw, c[1] - hh, c[0] + hw, c[1] + hh)
    ictx = SimpleNamespace(fig=fig, bg=ix, ax=ix, win=win, sc=sc, f=None, said=[], dims=[], focus=(
        {n_ for grp in groups for n_ in grp}, None), lay=mk.Layout(72 * k, bounds=(c[0] - hw, c[0] + hw, c[1] - hh, c[1] + hh),
                                                                    ax=ix, rel=REL))
    _base(ictx, thin=False)                          # every cut in the window, as on the run: the A3's own bright
    slots, steps = [], []
    for grp in groups:
        for n_ in grp:
            s = sc.step(n_) or {}
            path = [tuple(q) for q in s.get("path") or []]
            half = float(s.get("half_slot") or kerf / 2)
            slots += [g for a, b in zip(path, path[1:]) for g in [_band(a, b, half)] if g is not None]
            if len(path) >= 2:
                steps.append(n_)
    gap_poly = _poly([narrow[0], wide[0], wide[1], narrow[1]])
    stone = gap_poly.difference(unary_union(slots)) if gap_poly is not None and slots else None
    for q in _parts(stone, ("Polygon",)) if stone is not None else []:
        if q.area > 1e-6:                            # the stone left between the two slots
            ix.add_patch(Patch(list(q.exterior.coords), closed=True, fc="#f3d9b1", ec=col, lw=0.8, hatch="///", zorder=4.2))
    lo = (apart[0] - kerf) if apart else gap - 2 * kerf          # at the narrow end, as the section below says it
    across = None
    if stone is not None and lo > 1e-4:              # its width across it, a little way into the run from the narrow end
        u = _unit(narrow[0], wide[0]) if math.dist(narrow[0], wide[0]) > 1e-9 else (1.0, 0.0)
        d = min(0.15, math.dist(narrow[0], wide[0]) / 2)
        a = (narrow[0][0] + u[0] * d, narrow[0][1] + u[1] * d)
        b = (narrow[1][0] + u[0] * d, narrow[1][1] + u[1] * d)
        seg = LineString([a, b]).intersection(stone)
        segs = [g for g in _parts(seg, ("LineString",)) if g.length > 1e-6]
        across = max(segs, key=lambda g: g.length) if segs else None
    if across is not None:
        (ax_, ay_), (bx_, by_) = across.coords[0], across.coords[-1]
        n = _unit((ax_, ay_), (bx_, by_))
        m, t = (-n[1], n[0]), 5.0 / 72 / k
        for px, py in ((ax_, ay_), (bx_, by_)):
            ix.plot([px - m[0] * t, px + m[0] * t], [py - m[1] * t, py + m[1] * t], color=col, lw=1.2, zorder=5)
        ix.plot([ax_, bx_], [ay_, by_], color=col, lw=1.2, zorder=5)
    if len(steps) == 2:
        what = f"×{inset['mag']:.0f} at the narrowest point: the slots of steps {steps[0]} and {steps[1]}"
    else:
        what = f"×{inset['mag']:.0f} at the narrowest point: the two slots"
    words = [what, (f"stone left between them: {_fd(lo)}" if lo > 1e-4 else "the two slots overlap here")]
    y = y0 + ih + INSET_WORDS_IN - 0.04
    for text, colour in zip(words, (GREY, col)):
        fig.text(x0 / W, y / H, text, fontsize=MIN_PT, color=colour, weight="bold", va="top", ha="left")
        y -= MIN_PT * 1.4 / 72
    return words


def a3_picture(data: dict, f: dict):
    """Task 59 (the shop, 2026-12-16: "in case piece are too close I want to see more clearly it, like the whole run where
    blade passed to close with measurements on the photo"): two pieces too close, in two panels. Above, the whole run:
    both pieces' facing edges along the close stretch, bright; both passes with their step numbers; the stretch's
    length; the gap at its narrow end and at its wide end. Below, a section across the gap at its narrow end, magnified:
    each piece's edge, each pass's slot (the blade's width) and the strip of stone left between the two slots, each
    width written on it: that strip is the point of the warning. Returns (figure, the upper axes, its Layout, texts)."""
    n = f.get("numbers") or {}
    sc = Scene(data)
    narrow = [_pt(q) for q in n.get("narrow") or []]
    wide = [_pt(q) for q in n.get("wide") or []] or narrow
    gap, gmax, side, limit = _n(f, "gap"), _n(f, "gap_max"), _n(f, "side"), _n(f, "limit")
    gmax = gmax if gmax is not None else gap
    apart = [float(v) for v in n.get("passes_apart") or [] if isinstance(v, (int, float))]
    kerf = float((data.get("machine") or {}).get("blade_kerf") or 0.135)
    pieces = [x.strip() for x in str(f.get("piece") or "").split(",") if x.strip()]
    groups = [g if isinstance(g, list) else [g] for g in n.get("steps") or []]
    col = mk.SEV.get(f["level"], DIM)
    base_h = round(W_IN * 1.3, 2)
    top_h = (base_h - TITLE_IN - 0.3) * 0.56
    aw = W_IN - 0.3
    a0, b0 = narrow[0], wide[0]
    u = _unit(a0, b0)
    nv = (-u[1], u[0])
    first = next((p.poly for p in sc.pieces if pieces and p.label == pieces[0]), None)
    mx, my = (a0[0] + b0[0]) / 2, (a0[1] + b0[1]) / 2
    away, off = 1, 2.6                               # the run's length, drawn along it, clear of the two edges
    if first is not None:                            # on the first piece's side of the run
        c = first.centroid
        away = 1 if (c.x - mx) * nv[0] + (c.y - my) * nv[1] >= 0 else -1
        depth = max(((x - a0[0]) * nv[0] + (y - a0[1]) * nv[1]) * away for x, y in first.exterior.coords)
        if depth < 9.0:                              # a narrow piece (a strip): the line goes just beyond it, its letter in it
            off = depth + 1.5
    d0 = (a0[0] + nv[0] * off * away, a0[1] + nv[1] * off * away)
    d1 = (b0[0] + nv[0] * off * away, b0[1] + nv[1] * off * away)
    ends = [a0, b0, d0, d1] + narrow[1:2] + wide[1:2]          # the stretch on both pieces' edges, and its length line
    xs, ys = [q[0] for q in ends], [q[1] for q in ends]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    # the whole stretch in the panel, whichever way it runs, 3" to spare all round; never closer than 10" across
    scale = min(aw / (max(xs) - min(xs) + 6.0), top_h / (max(ys) - min(ys) + 6.0), aw / 10.0)
    hw, hh = aw / scale / 2, top_h / scale / 2
    # Task 70: a gap too narrow to see at the run's scale gets a row of its own under the run, magnified at its narrowest
    needs = len(narrow) == 2 and gap is not None and gap * 72 * scale < INSET_GAP_PT
    H_IN = base_h + (INSET_ROW_IN if needs else 0.0)
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    _title(fig, [(f"{f['level']} {f['id']} · {f.get('topic') or 'Pieces too close'}", TITLE_PT, col, True),
                 (f"pieces {' and '.join(pieces)}: " + ("the run, its narrowest point, a section across" if needs else
                                                        "the whole run, then a section across the gap"), SUB_PT, GREY, False)], 0.12, H_IN)
    # ---- above: the run
    rect = [0.15 / W_IN, (H_IN - TITLE_IN - top_h) / H_IN, aw / W_IN, top_h / H_IN]
    bg, ax = fig.add_axes(rect), fig.add_axes(rect)
    for a in (bg, ax):
        a.axis("off")
    ax.patch.set_alpha(0.0)
    for a in (bg, ax):
        a.set_xlim(cx - hw, cx + hw)
        a.set_ylim(cy - hh, cy + hh)
        a.set_aspect("equal")
    win = sbox(cx - hw, cy - hh, cx + hw, cy + hh)
    lay = mk.Layout(72 * scale, bounds=(cx - hw, cx + hw, cy - hh, cy + hh), ax=ax, rel=REL)
    ctx = SimpleNamespace(fig=fig, bg=bg, ax=ax, lay=lay, win=win, sc=sc, f=f, said=[], dims=[], focus=focus_of(f))
    _base(ctx, thin=False)
    edges = []
    if len(narrow) == 2 and len(wide) == 2:          # Task 70 (the shop, 2026-12-18: "a fat orange line which overlaps literally
        gap_poly = _poly([narrow[0], wide[0], wide[1], narrow[1]])     # everything"): a light fill inside the gap only, and its
        if gap_poly is not None:                                       # two edges thin; everything else drawn on top
            _fill(ax, gap_poly, win, fc=col, ec="none", alpha=GAP_SEE, zorder=3.5)
        edges = [LineString([narrow[0], wide[0]]), LineString([narrow[1], wide[1]])]
        for g in edges:
            _line(ax, g, win, color=col, lw=1.2, zorder=6)
    _dim(ctx, d0, d1, color=DIM, lw=1.0)
    inset = None
    if needs:                                        # the row under the run, and on the run a thin box where it looks
        ih = INSET_ROW_IN - INSET_WORDS_IN - 0.2
        nn = _unit(narrow[0], narrow[1])             # the gap fills about half the inset across, whichever way it runs
        k = max(INSET_MAG * scale, min(0.5 * ih / max(gap * abs(nn[1]), 1e-6), 0.5 * aw / max(gap * abs(nn[0]), 1e-6)))
        c = ((narrow[0][0] + narrow[1][0]) / 2, (narrow[0][1] + narrow[1][1]) / 2)
        if math.dist(narrow[0], wide[0]) > 1e-9:     # the narrowest point a quarter in: most of the inset shows the run
            ru = _unit(narrow[0], wide[0])
            d = min(aw / k / 4, math.dist(narrow[0], wide[0]) / 2)
            c = (c[0] + ru[0] * d, c[1] + ru[1] * d)
        inset = dict(rect=(0.15, H_IN - TITLE_IN - top_h - INSET_WORDS_IN - 0.1 - ih, aw, ih), centre=c, scale=k, mag=k / scale)
        mark = sbox(c[0] - aw / k / 2, c[1] - ih / k / 2, c[0] + aw / k / 2, c[1] + ih / k / 2)
        _ring(ax, mark, win, color=GREY, lw=1.0, zorder=7)
    if gap is not None and len(narrow) == 2:         # Task 70: short leaders
        t = f"{inch(gap)} apart"
        _say(ctx, narrow[0], t, col, near=_round(ctx, narrow[0], t, d=16.0 / lay.ppu), always=True)
        ctx.said.append(t)
    if gmax is not None and len(wide) == 2 and (gap is None or abs(gmax - gap) > 1e-4):
        t = f"{inch(gmax)} apart"
        _say(ctx, wide[0], t, col, near=_round(ctx, wide[0], t, d=16.0 / lay.ppu), always=True)
        ctx.said.append(t)
    if side is not None:                             # the length after the gaps: they are the point of the warning
        _dim_text(ctx, d0, d1, f"side by side {inch(side)}")
    _step_numbers(ctx)
    _letters(ctx, only_inside=True)
    if inset is not None:                            # Task 70: the gap, too narrow to see at the run's scale, magnified
        ctx.said += _a3_inset_draw(fig, sc, inset, narrow, wide, gap, groups, kerf, apart, col)
    # ---- below: the section across the gap at its narrow end, magnified
    low_h = base_h - TITLE_IN - top_h - 0.45
    sx = fig.add_axes([0.15 / W_IN, 0.15 / H_IN, aw / W_IN, low_h / H_IN])
    sx.axis("off")
    g0 = gap if gap is not None else kerf * 2
    gw = gmax if gmax is not None else g0
    # each pass cuts along its piece's edge: its slot is flush with that edge; what lies between the two slots is stone
    lo = (apart[0] - kerf) if apart else g0 - 2 * kerf            # at the narrow end (below 0: the two slots overlap)
    hi = (apart[-1] - kerf) if apart else gw - 2 * kerf           # at the wide end
    pad = max(0.12, g0 * 0.45)
    sx.set_xlim(-pad, g0 + pad)
    sx.set_ylim(-0.86, 1.0)
    top_, bot = 0.62, 0.0                             # the stone's top face and its bottom, not to scale
    ink = mk.SEV.get(f["level"], DIM)
    s1, s2 = (0.0, min(kerf, g0)), (max(g0 - kerf, 0.0), g0)
    _strip(sx, -pad, 0.0, bot, top_, pic.PIECE_FILL, ec=pic.PIECE_EDGE)
    _strip(sx, g0, g0 + pad, bot, top_, pic.PIECE_FILL, ec=pic.PIECE_EDGE)
    _strip(sx, s1[0], s1[1], bot, top_, "#d9e3f5", ec=pic.BLADE)
    _strip(sx, s2[0], s2[1], bot, top_, "#d9e3f5", ec=pic.BLADE)
    if lo > 1e-4:                                     # the strip of stone left between the two slots
        _strip(sx, s1[1], s2[0], bot, top_, "#f3d9b1", ec=ink, hatch="///", z=3)
    elif s2[0] < s1[1]:                               # the two slots overlap: no stone between them
        _strip(sx, s2[0], s1[1], bot, top_, "#f2b8b5", ec=ink, hatch="xx", z=3)
    fs = SUB_PT
    first, second = (groups + [[], []])[:2]
    sx.text(-pad / 2, top_ / 2, pieces[0] if pieces else "", ha="center", va="center", fontsize=28, weight="bold", color=pic.PIECE_EDGE)
    sx.text(g0 + pad / 2, top_ / 2, pieces[1] if len(pieces) > 1 else "", ha="center", va="center", fontsize=28, weight="bold", color=pic.PIECE_EDGE)
    for (x0, x1), grp, y in ((s1, first, top_ + 0.06), (s2, second, top_ + 0.20)):      # each slot, its step and width
        sx.text((x0 + x1) / 2, y, "slot" + (f" · step {grp[0]}" if grp else "") + f" · {kerf:g}\"", ha="center", va="bottom",
                fontsize=fs, color=pic.BLADE, weight="bold")
    mid = (s1[1] + s2[0]) / 2
    sx.annotate("", xy=(mid, bot - 0.02), xytext=(mid, -0.24), arrowprops=dict(arrowstyle="->", color=ink, lw=1.8))
    if lo > 1e-4:
        head = "stone left between the two slots:"
        values = _fd(lo) + (f" to {_fd(hi)}" if abs(hi - lo) > 1e-4 else "")
    else:                                            # -lo: the most they overlap; -hi: the least (below 0: stone there)
        head = "the two slots overlap" + (": no stone left between them" if hi <= 1e-4 else " at the narrow end")
        x, y = -hi, -lo
        if x > 1e-4 and y - x > 1e-4:
            values = f"by {inch(x)} ({x:.3f}\" to {y:.3f}\")" if inch(x) == inch(y) else f"by {_fd(x)} to {_fd(y)}"
        else:
            values = f"by {_fd(y)}"
    sx.text(g0 / 2, -0.27, head, ha="center", va="top", fontsize=fs + 1, color=ink, weight="bold")
    sx.text(g0 / 2, -0.41, values, ha="center", va="top", fontsize=fs + 1, color=ink, weight="bold")
    sx.text(g0 / 2, -0.55, f"at the narrow end {_fd(g0)} apart" + (f", limit {inch(limit)}" if limit else ""),
            ha="center", va="top", fontsize=fs, color=GREY)
    if lo <= 1e-4:                                   # the two slots overlap: what two slots need; stone at the wide end
        last = f"at the wide end {_fd(hi)} of stone" if hi > 1e-4 else f"two slots need {2 * kerf:g}\""
        sx.text(g0 / 2, -0.69, last, ha="center", va="top", fontsize=fs, color=GREY)
    ctx.said += [head, values]
    return fig, ax, lay, ctx.said


def _names(data: dict) -> dict:
    """What stands under a piece's letter on the slab's photo, as on the sheet: its name in the job (Task 58), else its own size."""
    named = {lb: str(nm) for j in data.get("jobs") or [] for lb, nm in (j.get("labels") or {}).items()}
    return {p["label"]: named.get(p["label"]) or size(p["width"], p["height"]) for p in data.get("pieces") or [] if p.get("label")}


def slab_photo(data: dict, name: str = ""):
    """The whole slab as one big photo for the chat (Task 79): the slab, its pieces with their letters, every cut, what is left uncut, and a mark
    at every finding that has a place: red for a CRITICAL, orange for a WARNING, purple for a CHECK. Returns (figure, axes, Layout)."""
    sc = Scene(data)
    minx, maxx, miny, maxy = sc.extent(slots=False)
    w, h = max(maxx - minx, 1.0), max(maxy - miny, 1.0)
    room = SLAB_IN - 2 * SLAB_PAD                    # in of paper along its long side
    k = min(room / w, (room - SLAB_TOP) / h)
    W, H = w * k + 2 * SLAB_PAD, h * k + 2 * SLAB_PAD + SLAB_TOP
    W, H = max(W, SLAB_SHAPE[0] * H), max(H, W / SLAB_SHAPE[1])
    fig = plt.figure(figsize=(W, H), dpi=SLAB_DPI, facecolor="white")
    rect = [0.0, 0.0, 1.0, 1.0 - SLAB_TOP / H]
    bg, ax = fig.add_axes(rect), fig.add_axes(rect)
    for a in (bg, ax):
        a.axis("off")
    ax.patch.set_alpha(0.0)
    cx, cy, hw, hh = (minx + maxx) / 2, (miny + maxy) / 2, W / k / 2, (H - SLAB_TOP) / k / 2
    for a in (bg, ax):
        a.set_xlim(cx - hw, cx + hw)
        a.set_ylim(cy - hh, cy + hh)
        a.set_aspect("equal")
    lay = mk.Layout(72 * k, bounds=(cx - hw + 0.04 / k, cx + hw - 0.04 / k, cy - hh + 0.04 / k, cy + hh), ax=ax, rel=REL)
    ctx = SimpleNamespace(fig=fig, bg=bg, ax=ax, lay=lay, win=None, sc=sc, said=[], dims=[])
    _base(ctx, thin=True)
    marked = [f for f in data.get("findings") or [] if f.get("level") in mk.SEV and f.get("at")]
    lay.keepout = [Point(_pt(f["at"])).buffer(15.0 / lay.ppu) for f in marked]          # the letters leave room for the marks' arrows
    lay.shapes = [(p.poly, p.label) for p in sc.pieces]
    stands = _letters(ctx, PIECE_PT)
    lay.keepout, lay.shapes = [], []                 # a mark may stand on a piece: the nearest place that is free, off every line
    for f in marked:
        mk.f_marker(ax, lay, 0, SimpleNamespace(at=_pt(f["at"]), piece="", severity=f["level"]), MARK_PT, [], (cx, cy), cross=True, txt=f["id"],
                    fan=MARK_FAN)
    names = _names(data)
    for label, (x, y, rot, fs, g) in stands.items():             # below a letter: its name or its size, where there is room for it now
        drop = (0.62 * fs + OWN_PT[0]) / lay.ppu
        spot = pic._inside(lay, g, names[label], OWN_PT, "normal", bool(rot), by=(x + drop, y) if rot else (x, y - drop))
        if spot is not None:
            mk.put(ax, lay, spot[:2], names[label], pic.TPL_C, spot[3], near=[spot[:3]], weight="normal", rot=spot[2])
    for o in sc.others:                              # what is not cut here: why, and its size, where there is room for it
        b = o.poly.bounds
        for words in (f"{o.words}  ·  {o.size}", o.words) if o.words else ():
            spot = pic._inside(lay, o.poly, words, OWN_PT, "normal", b[3] - b[1] > 1.4 * (b[2] - b[0]))
            if spot is not None:
                mk.put(ax, lay, spot[:2], words, pic.KEPT, spot[3], near=[spot[:3]], weight="normal", rot=spot[2])
                break
    title = clean(name or (data.get("program") or {}).get("name") or "", 90)
    t = fig.text(SLAB_PAD / W, 1 - SLAB_TOP / 2 / H, title, fontsize=NAME_PT[0], weight="bold", color=pic.TEXT, va="center", ha="left")
    for fs in NAME_PT:                               # a long name smaller, so that all of it is there
        t.set_fontsize(fs)
        if t.get_window_extent(fig.canvas.get_renderer()).x1 <= (W - SLAB_PAD) * SLAB_DPI:
            break
    return fig, ax, lay


def faults(fig, ax, lay, slab: bool = False) -> list:
    """What a drawn picture must not have (Task 44), in words: a text on a line or on another text, or nearer to one than a
    third of its size; a text that found no free place; a line past the picture's edge; a text under MIN_PT; a picture
    that is not 1080 px wide, or is wider than tall. slab: the slab's photo, with its own least size and shape. [] when it is right."""
    out = [f"{kind}: {t.get_text()!r}" for t, kind, _ in mk.text_clashes(ax, rel=REL)]
    if lay.crowd["forced"]:
        out.append(f"{lay.crowd['forced']} text(s) with no free place")
    if mk.cut_count(ax):
        out.append(f"{mk.cut_count(ax)} line(s) past the edge")
    out += [f"small text: {t.get_text()!r} {t.get_fontsize()} pt" for t in list(ax.texts) + list(fig.texts)
            if t.get_text().strip() and t.get_fontsize() < (SLAB_MIN_PT if slab else MIN_PT) - 1e-9]
    out += [f"text past the edge: {t.get_text()!r}" for t in _past_edge(fig)]
    w, h = fig.get_size_inches() * (SLAB_DPI if slab else DPI)
    if slab and (max(w, h) > SLAB_IN * SLAB_DPI + 0.5 or not SLAB_SHAPE[0] - 1e-6 <= w / h <= SLAB_SHAPE[1] + 1e-6) \
            or not slab and (round(w) != 1080 or h < w - 0.5):
        out.append(f"size {round(w)} x {round(h)} px")
    return out


def _past_edge(fig) -> list:
    """Every text of the picture, in any of its panels, that runs past the picture's edge (Task 59: the A3 section's
    lines are written by hand, not by the layout)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    out = []
    for t in [t for a in fig.axes for t in a.texts] + list(fig.texts):
        if not t.get_text().strip() or not t.get_visible():
            continue
        b = t.get_window_extent(renderer=r)
        if b.x0 < -0.5 or b.y0 < -0.5 or b.x1 > W + 0.5 or b.y1 > H + 0.5:
            out.append(t)
    return out


def _caption(f, part=None, of=None) -> str:
    """'WARNING F2 · Pieces too close: Pieces B and E are …' (Task 59: the level and the number first)."""
    head = f"{f['level']} {f['id']}" if f.get("level") in LEVEL_WORD else f["id"]
    return clean(f"{head}" + (f" ({part} of {of})" if part and of else "") + f" · {f.get('topic') or f['rule']}: {f.get('title') or ''}", 1000)


def pictures(data: dict, out_dir: str, ask: dict | None = None, clock=time.monotonic) -> dict:
    """Draws the slab's photo when it is asked for (Task 79), then the close-ups, one per finding and one per place of an S6,
    SHOWN_MAX at most, into out_dir. Returns {"slab": {"file"} or None, "photos": [{"file", "caption", "id", "part"}],
    "failed": [{"id", "why"}]}: a picture that fails, or that there is no time left for, is named there and left out."""
    t0 = clock()
    ask = dict(default_ask(data), **(ask or {}))
    by_id = {f.get("id"): f for f in data.get("findings") or []}
    os.makedirs(out_dir, exist_ok=True)
    slab, photos, failed = None, [], []
    if ask.get("slab"):
        fig = None
        try:
            fig, _, _ = slab_photo(data, ask.get("name") or "")
            fig.savefig(os.path.join(out_dir, "slab.png"), **dict(SAVE, dpi=SLAB_DPI))
            slab = dict(file="slab.png")
        except Exception as exc:                     # the close-ups are still drawn
            failed.append(dict(id="slab", why=f"{type(exc).__name__}: {clean(str(exc), 120)}"))
        finally:
            if fig is not None:
                plt.close(fig)
    plans = []                                       # (id, finding, place, of): a piece not cut free in more than one place: one each
    for pid in ask.get("show") or []:
        f = by_id.get(pid)
        k = places(f)
        plans += [(pid, f, i, k) for i in range(1, k + 1)] if k > 1 else [(pid, f, None, None)]
    left_out = {pid for pid, _, _, _ in plans[SHOWN_MAX:]} - {pid for pid, _, _, _ in plans[:SHOWN_MAX]}
    plans = plans[:SHOWN_MAX]
    more = int(ask.get("more") or 0) + len(left_out)
    for k, (pid, f, part, of) in enumerate(plans):
        if clock() - t0 > BUDGET_S:
            failed += [dict(id=p, why="no time left") for p, _, _, _ in plans[k:]]
            break
        fig = None
        try:
            if f is None:
                raise ValueError("no such finding")
            fig, ax, lay, _ = closeup(data, f, part, of)
            name = f"{k:02d}-{pid}" + (f"-{part}" if part else "") + ".png"
            fig.savefig(os.path.join(out_dir, name), **SAVE)
            hd = None
            if ask.get("hd"):                        # Task 68: the same picture at twice the density, for WhatsApp
                hd = name[:-4] + "-hd.png"
                fig.savefig(os.path.join(out_dir, hd), **dict(SAVE, dpi=DPI * HD))
            photos.append(dict(file=name, id=pid, part=part, caption=_caption(f, part, of), **({"hd": hd} if hd else {})))
        except Exception as exc:                     # the others are still drawn
            failed.append(dict(id=pid, why=f"{type(exc).__name__}: {clean(str(exc), 120)}"))
        finally:
            if fig is not None:
                plt.close(fig)
    if photos and more:
        photos[-1]["caption"] = clean(photos[-1]["caption"], 940) + f" … and {more} more on the sheet."
    return dict(slab=slab, photos=photos, failed=failed)


def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("check", help="the CNC check's data (--json)")
    ap.add_argument("out", help="the folder for the pictures")
    ap.add_argument("--ask", help="what to draw (JSON)")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")
    with open(args.check, encoding="utf-8") as fh:
        data = json.load(fh)
    ask = None
    if args.ask:
        with open(args.ask, encoding="utf-8") as fh:
            ask = json.load(fh)
    print(json.dumps(pictures(data, args.out, ask), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
