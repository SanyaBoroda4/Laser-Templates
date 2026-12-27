"""The canvas of a template check's picture (Task 76): what it will show, where each pin and text goes, then the painting.

The shop, 2026-12-23, to a picture full of arrows: "I see 2 lines are intersecting - I dont like it ... I need modern visually
comfortable vision". So a picture is planned before it is painted:

  - line(), area(), arrow() and ring() take what has one place only;
  - pin() and text() take what may stand in several places: every spot with what it costs, the best one for the least;
  - settle() gives every pin and text its spot: off every line, every other text and the picture's edge, a third of its size
    kept clear. What stands in the way may move to another spot of its own. A thin line to what a text labels is the last
    resort: short, and never across another line of the check's, a pin, an arrow or a cut-out. What finds no spot is left out
    and counted (`left`), never written over something;
  - paint() draws it, once. Sizes are tried on the plan, not on the paper: a plan takes hundredths of a second.

faults() looks at a painted picture again, with the renderer's own measures, and lists what the rules forbid: the tests' check.

Units: drawing inches; `pt` is a point of paper in them. The look is here too: the font (Inter, SIL Open Font License, in
fonts/), the colours, the pins and the pills.
"""
from __future__ import annotations

import functools
import itertools
import math
import os
from dataclasses import dataclass, field

import matplotlib

matplotlib.use("Agg")
import numpy as np
import shapely
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties, get_font
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyArrowPatch, Polygon as Patch
from matplotlib.text import Text
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

DPI = 150
EDGE = {"green": "#2f9e60", "red": "#e5484d", "yellow": "#d9a514", "black": "#2b2f36", "blue": "#7c9cf0", "magenta": "#c000c0"}     # the templater's lines
OTHER = "#c000c0"                    # a colour outside the legend
SOFT = "#9aa1ab"                     # cabinet and centre lines, calmer than a wall line
LOOSE = "#8c8c8c"                    # black outlines that are not pieces (R0)
STONE, CARD = "#f4f5f7", "#f7f8fa"   # a piece; the card with the notes
SEV = {"CRITICAL": "#cd2b31", "WARNING": "#ea6a0f", "CHECK": "#6e56cf"}
TEXT, GREY, RULE = "#1c2024", "#5b626d", "#e3e6ea"
OK, OFF = "#1d7a46", "#a35200"       # an overhang's number: at its standard, off it
OK_LINE, OFF_LINE = OK, "#d98200"    # ... and its line
SINK, SET, RNG, POLISH, OPEN = "#1f4fd1", "#00838f", "#94700a", "#d97a00", "#d6006e"
NOTE = "#444444"                     # radius notes
PILL = {OK: "#e7f6ec", OFF: "#fff0d9", "#7a5c00": "#fbf3d9", "#b0246f": "#fde8f4", SET: "#ffffff", SINK: "#ffffff",
        SEV["CRITICAL"]: "#fdecec", SEV["WARNING"]: "#fff0e4"}         # the soft pill behind a number of this colour

NEAR = 14.0                          # pt: a text this near to what it labels needs no line to it
LEAD_MAX = 72.0                      # pt: the longest such line
LEAD = 5.0                           # what a line costs, beside its length: more than any spot right at the place
MUST, WANTED, HELPS = 100.0, 12.0, 2.0          # what leaving a text out costs: a value the picture needs, one the shop
                                     # asked for, words the card has as well
SAYS = 5.0                           # the words of a pin on a wall ("installation gap ?"): without them it says nothing (the shop, 2026-12-26: "Just
                                     # make it visible so we understand what these alarms are about"). Also what a meek text costs, once it is left out
WORDLESS = 3.0                       # what a pin's place may cost more so that its words stand beside it
MARK_GAP = 2.0                       # pt between a line of the check's and another, or a pin ...
HEAD_GAP = 7.0                       # ... and between an arrow that goes with its text and another line: room for the heads
ALONG = 2.0, 9.0                     # pt: a thin line this near an edge of the drawing for longer than that runs along it: never
STARTS, TIP = 6.0, 1.3               # pt: so near to its start a thin line may touch the arrow it starts on; a painted head ends this far before its arrow
TRIES, MOVES, PIN_MOVES = 48, 3, 8   # a crowded text tries this many of its spots, moving this many others at most; a pin more
GAIN = 0.3                           # what a move must make better at least
BLOCK = 64                           # the spots of an item are looked at this many at a time, the cheapest first
BESIDE = 8.0                         # pt (times k): words that go with a pin stand this near to it


# ----------------------------------------------------------------------------
# the font
# ----------------------------------------------------------------------------
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
FILES = {"normal": "Inter-Regular.otf", "semibold": "Inter-SemiBold.otf", "bold": "Inter-Bold.otf"}


@functools.lru_cache(maxsize=None)
def _covers(char, weight):
    """Whether the font has this character (a job's name can hold any)."""
    path = os.path.join(FONTS, FILES[weight])
    return char.isspace() or os.path.exists(path) and get_font(path).get_char_index(ord(char)) != 0


@functools.lru_cache(maxsize=None)
def font(fs, weight="normal", words=""):
    """The font at `fs` points. Read from its own file: nothing global changes, so the CNC check's pictures keep theirs. A text
    with a character the font does not have (or a copy with no fonts/) falls back to matplotlib's own."""
    if all(_covers(c, weight) for c in words or "a"):
        return FontProperties(fname=os.path.join(FONTS, FILES[weight]), size=fs)
    return FontProperties(size=fs, weight="normal" if weight == "normal" else "bold")


_RULER = Figure(figsize=(1, 1), dpi=DPI)
FigureCanvasAgg(_RULER)


@functools.lru_cache(maxsize=20000)
def measure(words, fs, weight="normal"):
    """(w, h) in points of a text as the renderer lays it out."""
    t = Text(0, 0, words, fontproperties=font(fs, weight, words))
    t.set_figure(_RULER)
    bb = t.get_window_extent(_RULER.canvas.get_renderer())
    return bb.width * 72 / DPI, bb.height * 72 / DPI


def wrap(words, fs, weight, width):
    """The lines of a text no wider than `width` points. A size stays on one line: 1 1/2\"."""
    out, cur = [], ""
    for w in _unbroken(words):
        trial = f"{cur} {w}" if cur else w
        if cur and measure(trial, fs, weight)[0] > width:
            out.append(cur)
            cur = w
        else:
            cur = trial
    return out + [cur] if cur else out


def _unbroken(words):
    """The words of a text, a mixed size as one: 'max 1 1/8"' -> ['max', '1 1/8"']."""
    out = []
    for w in words.split():
        if out and "/" in w and w[0].isdigit() and out[-1].lstrip("(~").isdigit():
            out[-1] += "\u00a0" + w
        else:
            out.append(w)
    return out


# ----------------------------------------------------------------------------
# small geometry
# ----------------------------------------------------------------------------
def unit(v):
    d = math.hypot(*v)
    return (v[0] / d, v[1] / d) if d else (0.0, 0.0)


def neg(v):
    return (-v[0], -v[1])


def turn(v, deg):
    a = math.radians(deg)
    return (v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a))


def upright(d):
    """The turn (degrees) that writes a text along a direction and still reads from the left or from the bottom; level or
    straight up when the direction is within 3 degrees of it."""
    a = math.degrees(math.atan2(d[1], d[0])) % 180
    a = a - 180 if a > 90.5 else a
    return 0.0 if abs(a) < 3 else 90.0 if abs(abs(a) - 90) < 3 else a


def off(at, d, w, h, gap):
    """The centre of a w x h box in direction d (a unit vector) whose nearest point is `gap` from `at`."""
    a, b, w, h = abs(d[0]), abs(d[1]), w / 2, h / 2
    if a and b * (w + gap) <= h * a:             # its left or right side is the nearest
        reach = (w + gap) / a
    elif b and a * (h + gap) <= w * b:           # its top or bottom
        reach = (h + gap) / b
    else:                                        # a corner of it
        c = a * w + b * h
        reach = c + math.sqrt(max(c * c - (w * w + h * h - gap * gap), 0.0))
    return at[0] + d[0] * reach, at[1] + d[1] * reach


def lines_of(spots):
    """The spots' own lines as shapes, None where there is none: made at once, a line of several spots only once."""
    out, same = np.full(len(spots), None, dtype=object), {}
    for n, s in enumerate(spots):
        if s.wire is not None:
            same.setdefault(s.wire, []).append(n)
    for size in {len(w) for w in same}:
        wires = [w for w in same if len(w) == size]
        for w, g in zip(wires, shapely.linestrings(np.array(wires))):
            out[same[w]] = g
    return out


def corners(x, y, w, h, rot):
    """The four corners of a box, or of many at once."""
    c, s = np.cos(np.radians(rot)), np.sin(np.radians(rot))
    return [(x + dx * c - dy * s, y + dx * s + dy * c) for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


# ----------------------------------------------------------------------------
# a pin or a text
# ----------------------------------------------------------------------------
@dataclass
class Spot:
    """One place a pin or a text may take: its centre, its turn, what it costs, the line that goes with it (an overhang's tick
    or arrow, a thin line to the place) and which of its wordings stands there."""
    x: float
    y: float
    rot: float = 0.0
    cost: float = 0.0
    wire: tuple = None                           # the points of a line of the check's, drawn with it
    how: str = ""                                # tick, arrow or lead; on: it stands on what its item keeps off; out: outside its piece
    form: int = 0


@dataclass
class Item:
    order: float                                 # who chooses first
    worth: float                                 # what leaving it out costs
    forms: list                                  # its wordings, or a pin's label
    fs: float
    color: str
    weight: str = "semibold"
    pill: str = None                             # the colour behind it
    ring: str = None                             # the outline of its pill
    radius: float = 0.0                          # a pin's
    gap: float = 0.0                             # kept clear round it
    own: frozenset = frozenset()                 # the check's lines it may stand on: its own
    home: object = None                          # the piece it may stand in (None: in none)
    in_cut: bool = False                         # it may stand in a cut-out
    keep_off: object = None                      # a shape it never covers (a radius note: the stone)
    kind: str = None                             # its line in the key
    tag: object = None                           # what it is about, for the tests
    line: str = None                             # the colour of its own line
    lw: float = 1.6
    spots: list = field(default_factory=list)
    more: object = None                          # further spots, asked for only when none of these is free
    follow: object = None                        # the pin these words go with: they stand right beside it, wherever it is
    about: list = field(default_factory=list)    # the pins of what they say at a ring: they stand at the ring, wherever its pin is
    sizes: dict = field(default_factory=dict)    # {wording: its text size}, where that is another than fs (Canvas.also)
    plain: set = field(default_factory=set)      # the wordings that stand without the pill, where it has no room (Canvas.also)
    meek: bool = False                           # it yields to every other text: what stands in its way may move for it, never go, and leaving
                                                 # it out costs little (SAYS)
    at: int = None                               # the spot it got

    def spot(self):
        return self.spots[self.at]


# ----------------------------------------------------------------------------
# the canvas
# ----------------------------------------------------------------------------
class Canvas:
    def __init__(self, ppu, frame, room=None, k=1.0, rel=1 / 3, crop=False):
        self.ppu, self.pt, self.k, self.rel = ppu, 1 / ppu, k, rel
        self.frame = tuple(frame)                # (x0, x1, y0, y1): what the picture shows in any case, and every mark of the check's
        self.crop = crop                         # ... but not on a close-up
        self.room = room or (frame[1] - frame[0], frame[3] - frame[2])       # (w, h): the most it may show
        self.art = []                            # what is painted, in order: functions of the axes
        self.solid, self.half, self.keys = [], [], []       # what no text stands on, half its width, whose it is
        self.marks, self.mark_keys = [], []      # the check's own lines: nothing of the check's crosses them
        self.outlines = []                       # the pieces' outlines: a thin line crosses one only when it must
        self.cuts, self.stones = [], []          # the cut-outs; [(shape, whose)]: a text stands in its own piece only
        self.discs = []                          # inside the rings: no text
        self.items = []
        self.kinds = set()                       # the kinds of marks on it, for the key
        self.left = []                           # what found no spot
        self.hidden = 0                          # walls whose dashes a ring covers whole
        self.score = 0.0
        self._turns = itertools.count()          # a number for each list of spots, so that what is remembered of an old one is not used

    # ---- what has one place only
    def line(self, pts, color, lw, z=2.0, dash=None, alpha=1.0, key=None, solid=True, cap="round"):
        """A line; with `key` one of the check's own."""
        xy = np.asarray(pts, float)
        gid = None if key is None else f"m:{key}"
        self.art.append(lambda ax: ax.add_line(Line2D(xy[:, 0], xy[:, 1], color=color, lw=lw, zorder=z, alpha=alpha, gid=gid, ls=(0, dash) if dash
                                                      else "-", solid_capstyle=cap, dash_capstyle="butt")))
        if solid and len(xy) >= 2:
            self._solid(LineString(xy), lw / 2 * self.pt, key)

    def area(self, pts, color, z=0.0, alpha=1.0, key=None, solid=False, part="ground"):
        """A filled shape: a part of the drawing ('ground': the stone; 'cut': a cut-out), or with `key` one of the check's own."""
        xy = np.asarray(pts, float)
        gid = part if key is None else f"m:{key}"
        self.art.append(lambda ax: ax.add_patch(Patch(xy, closed=True, fc=color, ec="none", zorder=z, alpha=alpha, gid=gid)))
        if solid:
            g = Polygon(xy)
            self._solid(g if g.is_valid else g.buffer(0), 0.0, key)

    def ring(self, at, r, color, lw, key):
        """A circle round a place, r in drawing inches; no text inside it."""
        self.art.append(lambda ax: ax.add_patch(Circle(at, r, fc="none", ec=color, lw=lw, zorder=8, gid=f"m:{key}")))
        self._solid(LineString(Point(at).buffer(r, 24).exterior.coords), lw / 2 * self.pt, key)
        self.discs.append((Point(at).buffer(r), key))

    def cross(self, b, color, lw, key, stops):
        """A cross over a box (x0, y0, x1, y1). It is no line that others keep clear of: it is cut at `stops` (shapes) and where a pin or a
        text stands in the box."""
        def draw(ax):
            free = unary_union([*stops, *(it._box[it.at].buffer(it.gap + (lw / 2 + 0.6) * self.pt) for it in self.placed())])
            for ends in (((b[0], b[1]), (b[2], b[3])), ((b[0], b[3]), (b[2], b[1]))):
                left = LineString(ends).difference(free)
                for arm in getattr(left, "geoms", [left]):
                    if arm.geom_type == "LineString" and arm.length > lw * self.pt:
                        x, y = arm.xy
                        ax.add_line(Line2D(x, y, color=color, lw=lw, zorder=8, gid=f"m:{key}", solid_capstyle="round"))
        self.art.append(draw)

    def rim(self, pts, color, lw, key, dash, items):
        """A dashed line that belongs to some items: it is there when one of them has found its place, and open wherever a pin, a text or
        another line of the check's stands. No line that others keep clear of."""
        def draw(ax):
            if all(it.at is None for it in items):
                return
            placed = self.placed()
            taken = [it._box[it.at].buffer(it.gap + (lw / 2 + 0.6) * self.pt) for it in placed]
            taken += [it._wire[it.at].buffer(5 * self.pt) for it in placed if it._wire[it.at] is not None]
            taken += [g.buffer(5 * self.pt) for g in self.marks] + [disc for disc, _ in self.discs]
            left = LineString(pts).difference(unary_union(taken))
            for part in getattr(left, "geoms", [left]):
                if part.geom_type == "LineString" and part.length > 3 * self.pt:
                    x, y = part.xy
                    ax.add_line(Line2D(x, y, color=color, lw=lw, zorder=5, gid=f"m:{key}", ls=(0, dash), dash_capstyle="butt"))
        self.art.append(draw)

    def arrow(self, a, b, color, lw, key, head=9.0):
        """A dimension from a to b, a head at each end."""
        self.art.append(lambda ax: self._arrow(ax, a, b, color, lw, head, f"m:{key}"))
        self._solid(LineString([a, b]), (lw / 2 + 0.2 * self._head(a, b, lw, head)) * self.pt, key)

    def _solid(self, g, half, key):
        self.solid.append(g)
        self.half.append(half)
        self.keys.append(key)
        if key is not None:
            self.marks.append(g)
            self.mark_keys.append(key)

    def _head(self, a, b, lw, head):
        """An arrow's heads in points: smaller on a short one, so that it still reads as an arrow. A head is 0.4 of it long, and its own
        line makes it longer; the two of them leave a third of the arrow as its line."""
        return max(min(head * self.k, (math.dist(a, b) * self.ppu / 3 - 1.2 * lw) / 0.4), 4.0)

    def _arrow(self, ax, a, b, color, lw, head, gid):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<|-|>", mutation_scale=self._head(a, b, lw, head), color=color, lw=lw, zorder=6,
                                     shrinkA=0, shrinkB=0, gid=gid))

    # ---- what may stand in several places
    def size(self, words, fs, weight="semibold", pill=None):
        """(w, h) of a text in drawing inches, its pill included."""
        w, h = measure(words, fs, weight)
        pad = 0.5 * fs if pill else 0.0
        return (w + pad) * self.pt, (h + pad) * self.pt

    def gap_for(self, fs):
        """What a text keeps clear round it: a third of its size (the shop, 2026-12-11)."""
        return max(fs * self.rel, 2.5) * self.pt

    def text(self, forms, spots, fs, color, *, order=50.0, worth=MUST, pill=False, more=None, **kw):
        """A text: `forms`, its wordings (one, or several, each with spots of its own: Spot.form); `spots`, or a function of (words, w, h,
        gap) that gives them. pill: on its soft pill."""
        forms = [forms] if isinstance(forms, str) else list(forms)
        fill = PILL.get(color, "#ffffff") if pill is True else pill or None
        gap = kw.pop("gap", None)
        gap = self.gap_for(fs) if gap is None else gap
        it = Item(order=order, worth=worth, forms=forms, fs=fs, color=color, pill=fill, gap=gap, more=more, **kw)
        for n, words in enumerate(forms):
            w, h = self.size(words, fs, it.weight, fill)
            got = spots(words, w, h, gap) if callable(spots) else spots
            for s in got:
                s.form = n
            it.spots += got
        self.items.append(it)
        return it

    def also(self, it, forms, spots, fs, plain=False):
        """More wordings of a text it has already, in a size of their own, with spots of their own. plain: without its pill."""
        for words in forms:
            w, h = self.size(words, fs, it.weight, None if plain else it.pill)
            got = spots(words, w, h, self.gap_for(fs))
            for s in got:
                s.form = len(it.forms)
            it.sizes[len(it.forms)] = fs
            it.plain |= {len(it.forms)} if plain else set()
            it.forms.append(words)
            it.spots += got

    def pin(self, label, color, spots, fs, radius, **kw):
        """A finding's number, on the very line it is about."""
        it = Item(order=0.0, worth=10 * MUST, forms=[label], fs=fs, color="white", weight="bold", pill=color, radius=radius * self.pt,
                  gap=3 * self.pt, spots=spots, in_cut=True, **kw)
        self.items.append(it)
        return it

    def lead_spots(self, at, w, h, gap, toward=None, start=0.0, form=0, base=LEAD, wide=180):
        """Spots further out, each with a thin line back to `at`: the last resort. toward: the way that comes first, wide: how many degrees
        to each side of it; start: how far from `at` the line begins (a ring's edge)."""
        a0 = math.degrees(math.atan2(toward[1], toward[0])) if toward else 90.0
        out = []
        for d in (12, 19, 27, 36, 46, 58, LEAD_MAX):
            for n in range(24):
                turned = (n + 1) // 2 * (15 if n % 2 else -15)
                if abs(turned) > wide:
                    break
                u = turn((1.0, 0.0), a0 + turned)
                x, y = off(at, u, w, h, start + d * self.pt)
                q = (min(max(at[0], x - w / 2), x + w / 2), min(max(at[1], y - h / 2), y + h / 2))      # the box's nearest point
                far = math.dist(at, q)
                if far <= start or far > start + LEAD_MAX * self.pt:
                    continue
                v = unit((q[0] - at[0], q[1] - at[1]))
                out.append(Spot(x, y, 0.0, base + (far - start) * self.ppu / 18 + abs(turned) / 90, form=form, how="lead",
                                wire=((at[0] + v[0] * start, at[1] + v[1] * start), q)))
        return out

    # ---- where each one goes
    def _boxes(self, it):
        """The shapes of an item at all its spots, with their bounds and the lines that go with them."""
        if it.radius:
            xy = np.array([(s.x, s.y) for s in it.spots])
            it._box = shapely.buffer(shapely.points(xy), it.radius, quad_segs=8)
        else:
            sizes = np.array([self.size(words, it.sizes.get(n, it.fs), it.weight, None if n in it.plain else it.pill) for n, words in enumerate(it.forms)])
            x, y, rot = np.array([(s.x, s.y, s.rot) for s in it.spots]).T
            it._box = shapely.polygons(np.moveaxis(np.array(corners(x, y, *sizes[[s.form for s in it.spots]].T, rot)), 2, 0))
        it._level = np.array([not it.radius and s.rot % 90 == 0 for s in it.spots])
        it._wire = lines_of(it.spots)
        it._cost = np.array([s.cost for s in it.spots])
        it._b = shapely.bounds(it._box)
        it._wb = shapely.bounds(it._wire)
        it._full = np.column_stack([np.fmin(it._b[:, :2], it._wb[:, :2]), np.fmax(it._b[:, 2:], it._wb[:, 2:])])

    def _trim(self, it):
        """Leaves an item only the spots that are free whatever the others do, the cheapest first. Each test looks only at the spots the
        one before it left."""
        it.spots = [s for s in it.spots if s is not None]
        if not it.spots:
            it._cost = np.empty(0)
            return
        self._boxes(it)
        it._met, it._turn = {}, next(self._turns)
        x0, x1, y0, y1 = self.frame
        b, (rw, rh) = it._full, self.room
        keep = np.flatnonzero((np.maximum(b[:, 2], x1) - np.minimum(b[:, 0], x0) <= rw + 1e-9)
                              & (np.maximum(b[:, 3], y1) - np.minimum(b[:, 1], y0) <= rh + 1e-9))
        for taken in (self._by_shapes, self._by_marks, self._by_lines, self._by_edges):
            if len(keep):
                keep = keep[~taken(it, keep, it._box[keep], it._wire[keep])]
        if self._edges is not None and any(s.how == "lead" for s in it.spots):
            np.add.at(it._cost, keep[self._edges.query(it._wire[keep], predicate="crosses")[0]], 1.5)
        keep = keep[np.argsort(it._cost[keep], kind="stable")]
        it.spots = [it.spots[n] for n in keep]
        for name in ("_box", "_level", "_wire", "_cost", "_b", "_wb", "_full"):
            setattr(it, name, getattr(it, name)[keep])

    def _by_shapes(self, it, keep, box, wire):
        """Which of its spots `keep` are taken by a ring, a cut-out, a piece that is not its own or what it keeps off."""
        out = np.zeros(len(keep), bool)
        for disc, key in self.discs:
            if key not in it.own:
                out |= shapely.intersects(box, disc) | shapely.intersects(wire, disc)
        for cut in self.cuts:
            if not it.in_cut:
                out |= shapely.dwithin(box, cut, 1.5 * self.pt)
            out |= shapely.crosses(wire, cut.buffer(-0.5 * self.pt))      # an arrow may begin right on its edge
        for g, whose in self.stones:
            if not it.radius and whose != it.home:
                out |= shapely.intersects(box, g)
        if it.keep_off is not None:
            out |= shapely.intersects(box, it.keep_off) & np.array([it.spots[n].how != "on" for n in keep])
        return out

    def _by_marks(self, it, keep, box, wire):
        """... by a line of the check's that a pin or the item's own line would cross. On its own arrow a thin line may start, but not run on along it or
        come back over it (Task 85): nobody could tell the two apart."""
        out = np.zeros(len(keep), bool)
        if self._marks is not None:
            mine = np.array([key in it.own for key in self.mark_keys], bool)
            for shapes in (box, wire) if it.radius else (wire,):
                i, j = self._marks.query(shapes, predicate="dwithin", distance=self._wire_gap(it) if shapes is wire else MARK_GAP * self.pt)
                out[i[~mine[j]]] = True
            lead = np.array([it.spots[n].how == "lead" for n in keep], bool)
            if mine.any() and lead.any():                # a head is half as wide on its way to the tip, and painted TIP short of the arrow's end
                start = shapely.buffer(shapely.points([it.spots[n].wire[0] for n in keep[lead]]), (STARTS + TIP) * self.pt, quad_segs=6)
                for g, half, key in zip(self.solid, self.half, self.keys):
                    if key in it.own:
                        out[lead] |= shapely.dwithin(wire[lead], shapely.difference(g, start), half / 2)
        return out

    def _wire_gap(self, it):
        """What an item's own line keeps clear of the check's other lines: an arrow, room for its heads."""
        return (HEAD_GAP if any(s.how == "arrow" for s in it.spots[:1]) else MARK_GAP) * self.pt

    def _by_lines(self, it, keep, box, wire):
        """... by any line a text would lie on."""
        out = np.zeros(len(keep), bool)
        if not it.radius and self._tree is not None:
            own = np.array([key in it.own for key in self.keys], bool)
            i, j = self._tree.query(box, predicate="dwithin", distance=it.gap + self._most)
            i, j = i[~own[j]], j[~own[j]]
            out[i[shapely.dwithin(box[i], self._solids[j], it.gap + self._halves[j])]] = True
        return out

    def _by_edges(self, it, keep, box, wire):
        """... by its thin line, where that runs along an edge of the drawing: nobody can tell what it leads to. Across one it may."""
        out, lead = np.zeros(len(keep), bool), np.array([it.spots[n].how == "lead" for n in keep], bool)
        if self.outlines and lead.any():
            if self._bands is None:
                self._bands = unary_union([g.buffer(ALONG[0] * self.pt) for g in self.outlines])
            longest = np.zeros(len(keep))                # its longest stretch in one: a line that crosses three edges runs along none
            parts, whose = shapely.get_parts(shapely.intersection(wire[lead], self._bands), return_index=True)
            np.maximum.at(longest, np.flatnonzero(lead)[whose], shapely.length(parts))
            out = longest > ALONG[1] * self.pt
        return out

    def _hits(self, it, pick, others):
        """Which of an item's spots `pick` (numbers, going up) stand in the way of which of the others placed: (spots, others) True where
        they do. The same is asked over and over while room is made, so each block of spots remembers what it met."""
        out = np.zeros((len(pick), len(others)), bool)
        if not others or not len(pick):
            return out
        for block in range(pick[0] // BLOCK, pick[-1] // BLOCK + 1):
            keys = [(block, o._turn, o.at) for o in others]
            new = [j for j, key in enumerate(keys) if key not in it._met]
            if new:
                spots = np.arange(block * BLOCK, min((block + 1) * BLOCK, len(it.spots)))
                for j, met in zip(new, self._meet(it, spots, [others[j] for j in new]).T):
                    it._met[keys[j]] = met
            mine = pick // BLOCK == block
            out[mine] = np.array([it._met[key] for key in keys]).T[pick[mine] - block * BLOCK]
        return out

    def _meet(self, it, pick, others):
        """_hits, measured."""
        out = np.zeros((len(pick), len(others)), bool)
        at = [o.at for o in others]
        gap = np.maximum(it.gap, [o.gap for o in others])
        ob, ow = np.array([o._b[n] for o, n in zip(others, at)]), np.array([o._wb[n] for o, n in zip(others, at)])
        obox, owire = [np.array([getattr(o, name)[n] for o, n in zip(others, at)], dtype=object) for name in ("_box", "_wire")]
        level = np.array([o._level[n] for o, n in zip(others, at)])
        a, aw = it._b[pick], it._wb[pick]

        def near(p, q, g):                       # the boxes round two shapes come nearer than g
            with np.errstate(invalid="ignore"):
                return ((p[:, None, 0] - g < q[None, :, 2]) & (p[:, None, 2] + g > q[None, :, 0])
                        & (p[:, None, 1] - g < q[None, :, 3]) & (p[:, None, 3] + g > q[None, :, 1]))
        hit = near(a, ob, gap)
        both = it._level[pick][:, None] & level[None, :]                      # two level boxes: that is the answer
        i, j = np.nonzero(hit & ~both)
        if len(i):
            hit[i, j] = shapely.dwithin(it._box[pick][i], obox[j], gap[j])
        out |= hit
        some = np.array([max(self._wire_gap(it), self._wire_gap(o)) for o in others])
        for p, shapes, q, theirs, g in ((a, it._box[pick], ow, owire, np.full(len(others), (MARK_GAP * self.pt if it.radius else it.gap) + 1.3 * self.pt)),
                                        (aw, it._wire[pick], ob, obox, np.array([(MARK_GAP * self.pt if o.radius else o.gap) for o in others]) + 1.3 * self.pt),
                                        (aw, it._wire[pick], ow, owire, some)):
            i, j = np.nonzero(near(p, q, g) & ~out)
            if len(i):
                out[i, j] = shapely.dwithin(shapes[i], theirs[j], g[j])
        return out

    def _fits(self, it, pick, others):
        """Which of its spots `pick` leave the picture within its room, with the others where they are."""
        x0, x1, y0, y1 = self.frame
        lo, hi = np.array([x0, y0]), np.array([x1, y1])
        if others:
            b = np.array([o._full[o.at] for o in others])
            lo, hi = np.minimum(lo, b[:, :2].min(axis=0)), np.maximum(hi, b[:, 2:].max(axis=0))
        b = it._full[pick]
        return (np.maximum(b[:, 2:], hi) - np.minimum(b[:, :2], lo) <= np.array(self.room) + 1e-9).all(axis=1)

    def placed(self, but=None):
        """The pins and texts that have a spot, without one of them."""
        return [o for o in self.items if o.at is not None and o is not but]

    def drawn_kinds(self):
        """The kinds of marks that are on the picture, for its key."""
        return self.kinds | {it.kind for it in self.placed() if it.kind}

    def _best(self, it):
        """The cheapest free spot of an item now (its number), or None."""
        others = self.placed(it)
        for start in range(0, len(it.spots), BLOCK):
            pick = np.arange(start, min(start + BLOCK, len(it.spots)))
            free = self._beside(it, pick) & self._fits(it, pick, others) & ~self._hits(it, pick, others).any(axis=1)
            if free.any():
                return int(pick[np.argmax(free)])
        return None

    def _beside(self, it, pick):
        """Which of its spots `pick` are right beside the pin the item goes with; all of them when it goes with none."""
        pin = it.follow
        if pin is None or pin.at is None:
            return np.full(len(pick), pin is None)
        return shapely.distance(it._box[pick], pin._box[pin.at]) <= BESIDE * self.k * self.pt

    def _pays(self, it):
        return float(it._cost[it.at]) if it.at is not None else SAYS if it.meek else it.worth

    def _too_wide(self, it, n, far):
        """Which of the others (far: their bounds) hold the picture so wide or so tall that spot n of an item does not fit in its room."""
        x0, x1, y0, y1 = self.frame
        b, (w, h), out = it._full[n], self.room, np.zeros(len(far), bool)
        for lo, hi, a, c, size in ((min(x0, b[0]), max(x1, b[2]), 0, 2, w), (min(y0, b[1]), max(y1, b[3]), 1, 3, h)):
            if hi - lo <= size:                  # the two ends of what is left free of it
                out |= (far[:, c] > lo + size + 1e-9) | (far[:, a] < hi - size - 1e-9)
        return out

    def _make_room(self, it):
        """Tries the better spots of an item, moving what stands there to other spots of its own; True when the picture gets better
        by it."""
        now = it.worth if it.at is None else self._pays(it)
        others = self.placed(it)
        pick = np.flatnonzero(it._cost < min(now, it.worth) - GAIN)[:TRIES]
        pick = pick[self._beside(it, pick)]
        if not len(pick):
            return False
        hits, far = self._hits(it, pick, others), np.array([o._full[o.at] for o in others]).reshape(-1, 4)
        for n, row in zip(pick, hits):
            foes = [others[j] for j in np.flatnonzero(row | self._too_wide(it, n, far))]
            if len(foes) > (PIN_MOVES if it.radius else MOVES):
                continue
            goal = now + sum(self._pays(o) for o in foes) - GAIN
            least = {id(o): min(o.worth, float(o._cost[0])) for o in foes}           # none of them can cost less
            total = float(it._cost[n]) + sum(least.values())
            if total >= goal:
                continue
            was = [(o, o.at) for o in [it, *foes]]
            for o in foes:
                o.at = None
            it.at = int(n)
            if not self._fits(it, np.array([n]), self.placed(it))[0]:
                total = math.inf
            for o in sorted(foes, key=lambda o: (-o.worth, len(o.spots))):
                if total >= goal:
                    break
                o.at = self._best(o)
                total += self._pays(o) - least[id(o)]
            if total < goal and not (it.meek and any(o.at is None for o in foes)):
                apart = self._apart()            # the words of a pin that moved: beside it again, or it moves only for a value the picture needs
                was = [(o, o.at) for o in apart] + was
                if not apart or total + self._rejoin(apart) < goal:
                    return True
            for o, n0 in was:                    # everything as it was, the words too
                o.at = n0
        return False

    def _apart(self):
        """The words that stand, but no longer beside the pin they go with."""
        return [o for o in self.items if o.follow is not None and o.at is not None and not self._beside(o, np.array([o.at]))[0]]

    def _rejoin(self, apart):
        """Puts such words beside their pin again. Returns what that costs: more than a WANTED text is worth where one finds no room there."""
        now = sum(self._pays(o) for o in apart)
        for o in apart:
            o.at = None
        for o in apart:
            o.at = self._best(o)
        return sum(self._pays(o) + WANTED * (o.at is None) for o in apart) - now

    def settle(self):
        """Gives every pin and text its spot (see the module's text). Returns the picture's score: the less, the better."""
        self._solids, self._halves = np.array(self.solid, dtype=object), np.array(self.half)
        self._tree = shapely.STRtree(self.solid) if self.solid else None
        self._most = float(self._halves.max()) if self.solid else 0.0
        self._marks = shapely.STRtree(self.marks) if self.marks else None
        self._edges, self._bands = shapely.STRtree(self.outlines) if self.outlines else None, None
        if self.marks and not self.crop:         # every mark whole
            b = shapely.bounds(np.array(self.marks, dtype=object))
            d = 3 * self.pt
            x0, x1, y0, y1 = self.frame
            self.frame = (min(x0, b[:, 0].min() - d), max(x1, b[:, 2].max() + d), min(y0, b[:, 1].min() - d), max(y1, b[:, 3].max() + d))
        for it in self.items:
            self._trim(it)
        turnwise = sorted(self.items, key=lambda it: (it.order, min(len(it.spots), 40)))
        helps = [it for it in turnwise if it.worth < WANTED]
        turnwise = [it for it in turnwise if it.worth >= WANTED]
        for it in turnwise:                      # everybody the best spot still free
            it.at = self._best(it)
        self._improve(turnwise, LEAD)
        far = [it for it in turnwise if it.at is None and it.more is not None]
        for it in far:                           # nothing free right at the place: further out, with a thin line to it
            self._further(it)
            it.at = self._best(it)
        if far:
            self._improve(turnwise, LEAD)
        stuck = [it for it in turnwise if it.at is None and it.spots]
        if stuck:                                # still nothing: its neighbours may go further out instead
            for o in {id(o): o for it in stuck for o in self._foes(it)}.values():
                now = o.spot()
                self._further(o)
                o.at = next(n for n, s in enumerate(o.spots) if s is now)
            self._improve(turnwise, LEAD)
        for it in helps:                         # then the words the card has as well, where there is room left
            it.at = self._best(it)
        self._with_its_words()
        return self._count(self.items)

    def _with_its_words(self, push=False):
        """A pin whose words have no room beside it goes to another free place of its own where they have, if that costs less than WORDLESS (the
        shop, 2026-12-26: "Just make it visible so we understand what these alarms are about"). push: what stands there may move for them as well,
        so once more for the pins before it, which may have room now."""
        for _ in range(3 if push else 1):
            if not any([self._to_its_words(it, push) for it in self.items if it.at is None and it.spots and it.follow is not None and it.follow.at is not None]):
                return

    def _to_its_words(self, it, push):
        """_with_its_words for one pin and its words `it`: whether they stand now."""
        pin = it.follow
        was = pin.at
        for n in self._free(pin, self.placed(pin), pin._cost[was] + WORDLESS):
            pin.at = int(n)
            if push:
                self._make_room(it)
            else:
                it.at = self._best(it)
            if it.at is not None:
                return True
        pin.at = was
        return False

    def _free(self, it, others, most):
        """The numbers of an item's free spots that cost less than `most`, the cheapest first."""
        pick = np.flatnonzero(it._cost < most)[:TRIES]
        return pick[self._fits(it, pick, others) & ~self._hits(it, pick, others).any(axis=1)]

    def _by_their_own(self):
        """Words right beside another finding's pin and further from their own would name the wrong one: they, or their own pin, go to another free
        place where that is not so, if it costs less than WORDLESS."""
        for it in [o for o in self.items if o.at is not None and not o.radius]:
            own = [p for p in it.about or [it.follow] if p is not None and p.at is not None]
            pins = [o for o in self.placed(it) if o.radius and all(o is not p for p in own)]
            for pin in own:
                if not self._by_another(it, own, pins):
                    break
                rest, now = [o for o in self.placed(it) if o is not pin], self._pays(it) + self._pays(pin)
                best, words = (now + WORDLESS, it.at, pin.at), self._free(it, rest, self._pays(it) + WORDLESS)
                for m in self._free(pin, rest, self._pays(pin) + WORDLESS):
                    pin.at = int(m)
                    for n in words[self._beside(it, words) & self._fits(it, words, rest + [pin]) & ~self._hits(it, words, [pin])[:, 0]] if len(words) else ():
                        it.at, cost = int(n), float(it._cost[n] + pin._cost[m])
                        if cost >= best[0]:
                            break
                        if not self._by_another(it, own, pins):
                            best = cost, int(n), int(m)
                            break
                _, it.at, pin.at = best

    def _by_another(self, it, own, pins):
        """Whether one of these pins stands right beside an item, nearer than its own."""
        far = [min((float(shapely.distance(it._box[it.at], p._box[p.at])) for p in some), default=math.inf) for some in (pins, own)]
        return far[0] <= BESIDE * self.k * self.pt and far[0] < far[1]

    def _further(self, it):
        """Gives an item its spots further out as well."""
        if it.more is not None:
            it.spots, it.at, it.more = it.spots + it.more(), None, None
            self._trim(it)

    def _foes(self, it):
        """What stands at an item's spots now, and could go further out; a pin only for another pin."""
        others = [o for o in self.placed(it) if o.more is not None and (it.radius or not o.radius)]
        hits = self._hits(it, np.arange(min(len(it.spots), TRIES)), others)
        return [others[j] for j in np.flatnonzero(hits.any(axis=0))]

    def polish(self):
        """Once more on the plan that will be painted: whatever stands at one of its dearer spots tries to do better."""
        self._improve(self.items, 1.0)
        self._with_its_words(push=True)
        self._by_their_own()
        return self._count(self.items)

    def _count(self, items):
        for it in items:                         # its pin may have moved on
            if it.follow is not None and (it.at is None or not self._beside(it, np.array([it.at]))[0]):
                it.at = self._best(it)
        self.left = [it for it in items if it.at is None]
        self.score = sum(self._pays(it) for it in items)
        return self.score

    def _improve(self, items, least):
        """Makes room for whatever costs `least` or more now, three times at most."""
        for _ in range(3):
            moved = False
            for it in sorted(items, key=lambda it: -self._pays(it)):
                if self._pays(it) < least:
                    break
                moved |= self._make_room(it)
            if not moved:
                return

    def extent(self):
        """(x0, x1, y0, y1): the frame with every pin and text in it."""
        x0, x1, y0, y1 = self.frame
        for it in self.placed():
            b = it._full[it.at]
            x0, y0, x1, y1 = min(x0, b[0]), min(y0, b[1]), max(x1, b[2]), max(y1, b[3])
        return x0, x1, y0, y1

    # ---- the painting
    def paint(self, ax):
        """Paints everything on the axes, once. The axes keep what each pin and text may touch, for faults()."""
        for draw in self.art:
            draw(ax)
        ax.owns = {str(n): it.own for n, it in enumerate(self.placed(), 1)}
        ax.gaps = {str(n): it.gap / self.pt * ax.figure.dpi / 72 for n, it in enumerate(self.placed(), 1)}
        for n, it in enumerate(self.placed(), 1):
            s = it.spot()
            if s.wire is not None:
                self._paint_wire(ax, it, s, n)
            if it.radius:
                ax.add_patch(Circle((s.x, s.y), it.radius, fc=it.pill, ec="white", lw=2.6, zorder=10, gid=f"p:{n}"))
                ax.text(s.x, s.y - 0.364 * it.fs * self.pt, it.forms[0], fontproperties=font(it.fs, "bold", it.forms[0]), color="white",
                        ha="center", va="baseline", zorder=11, gid=f"p:{n}")
                continue
            words, fs = it.forms[s.form], it.sizes.get(s.form, it.fs)
            pill = None
            if it.pill and s.form not in it.plain:
                pill = dict(boxstyle="round,pad=0.25,rounding_size=0.45", fc=it.pill, ec=it.ring or "none", lw=2.4 if it.ring else 0)
            ax.text(s.x, s.y, words, fontproperties=font(fs, it.weight, words), color=it.color, rotation=s.rot, ha="center", va="center",
                    zorder=9, bbox=pill, gid=f"t:{n}")

    def _paint_wire(self, ax, it, s, n):
        xy, color = np.array(s.wire), it.line or it.color
        if s.how == "arrow":
            self._arrow(ax, tuple(xy[0]), tuple(xy[-1]), color, it.lw, 9.0, f"w:{n}")
        else:
            ax.add_line(Line2D(xy[:, 0], xy[:, 1], color=color, lw=2.6 if s.how == "tick" else 1.4, zorder=6, gid=f"w:{n}",
                               solid_capstyle="round" if s.how == "tick" else "butt", solid_joinstyle="round"))


# ----------------------------------------------------------------------------
# the check of a painted picture
# ----------------------------------------------------------------------------
def _drawn(artist):
    """A painted line or patch in pixels: [(shape, half its width)]."""
    px = artist.figure.dpi / 72
    if isinstance(artist, Line2D):
        xy = artist.get_transform().transform(artist.get_xydata())
        return [(LineString(xy), artist.get_linewidth() * px / 2)] if len(xy) >= 2 else []
    filled = artist.get_fill() and artist.get_facecolor()[3] > 0
    out = []
    for pts in artist.get_transform().transform_path(artist.get_path()).to_polygons(closed_only=False):
        if len(pts) >= 3 and filled:
            out.append((Polygon(pts).buffer(0), artist.get_linewidth() * px / 2))
        elif len(pts) >= 2:
            out.append((LineString(pts), artist.get_linewidth() * px / 2))
    return out


def faults(ax, rel=1 / 3, tol=0.6):
    """What a painted picture must not have, read from its artists: a text on a line, on another text or past the picture's edge; a
    line of the check's across another one, a pin or a cut-out (a sink's own center and its cabinet's middle run through it); two pins on
    each other. Every artist carries its part in its gid:
    t: a text, p: a pin, w: a text's own line, m: a line of the check's, cut: a cut-out. Returns [(what, the text, the other)]."""
    fig = ax.figure
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    px = fig.dpi / 72
    view = shapely.box(*ax.get_window_extent(r).extents)
    texts, pins, wires, marks, lines, cuts = [], [], [], [], [], []
    for t in ax.texts:
        gid = t.get_gid() or ""
        if gid.startswith("t:"):
            rot = t.get_rotation()
            t.set_rotation(0)
            b, pill = t.get_window_extent(r), t.get_bbox_patch()
            pad = pill.get_boxstyle().pad * t.get_fontsize() * px if pill is not None else 0.0
            t.set_rotation(rot)
            c = ax.transData.transform(t.get_position())
            box = Polygon(corners(c[0], c[1], b.width + 2 * pad - 2 * tol, b.height + 2 * pad - 2 * tol, rot))
            texts.append((t, box, gid[2:], t.get_fontsize() * rel * px))
    for art in [*ax.lines, *ax.patches]:
        gid = art.get_gid() or ""
        for g, half in _drawn(art) if art.get_visible() else []:
            if gid.startswith("p:"):
                pins.append((g, gid[2:]))
            elif gid.startswith("cut"):
                cuts.append(g)
            elif gid.startswith("w:"):
                wires.append((g, half, gid[2:]))
            elif gid.startswith("m:"):
                marks.append((g, half, gid[2:]))
            elif not gid.startswith("ground"):
                lines.append((g, half, ""))
    out = []
    owns = getattr(ax, "owns", {})               # which marks a text or pin may touch: its own
    for k, (t, box, n, gap) in enumerate(texts):
        said = t.get_text().replace("\n", " ")
        near = min(gap, getattr(ax, "gaps", {}).get(n, gap)) - tol
        if not view.contains(box):
            out.append(("past the edge", said, ""))
        for g, half, key in [*lines, *marks, *[(g, half, "w" + m) for g, half, m in wires]]:
            if key == "w" + n or key in owns.get(n, ()):
                continue
            if shapely.dwithin(box, g, half + max(near, 0.0)):
                out.append(("on a line", said, key))
                break
        for u, other, m, gap2 in texts[k + 1:]:
            near2 = min(gap2, getattr(ax, "gaps", {}).get(m, gap2)) - tol
            if shapely.dwithin(box, other, max(near, near2, 0.0)):
                out.append(("on a text", said, u.get_text().replace("\n", " ")))
        for g, m in pins:
            if box.intersects(g):
                out.append(("on a pin", said, m))
    for k, (g, n) in enumerate(pins):
        if not view.contains(g):
            out.append(("past the edge", f"pin {n}", ""))
        out += [("on a pin", f"pin {n}", f"pin {m}") for h, m in pins[k + 1:] if g.buffer(-tol).intersects(h)]
        out += [("across a pin", key, f"pin {n}") for h, _, key in [*marks, *wires] if key not in owns.get(n, ()) and key != n
                and g.buffer(-tol).intersects(h)]
    every = [(g, half, "m" + key) for g, half, key in marks] + [(g, half, "w" + n) for g, half, n in wires]
    for k, (g, half, a) in enumerate(every):
        for h, _, b in every[k + 1:]:
            own = b[0] == "w" and a[1:] in owns.get(b[1:], ())           # a thin line may start on its own arrow, but not run along it or come back over it
            if a != b and (shapely.dwithin(g.difference(Point(h.coords[0]).buffer(STARTS * px)), h, half) if own else _cross(g, h)):
                out.append(("across a line", a, b))
        out += [("across a cut-out", a, "") for c in cuts if g.geom_type == "LineString" and c.buffer(-2 * tol).intersects(g)
                and not a.startswith(("mcross", "mring", "mcenter", "mmiddle"))]
    return out


def _cross(g, h):
    """Two drawn lines cross: they meet anywhere but at an end of one of them."""
    if not g.intersects(h):
        return False
    if g.geom_type != "LineString" or h.geom_type != "LineString":
        return g.intersection(h).area > 1.0 if g.area and h.area else True
    ends = shapely.MultiPoint([g.coords[0], g.coords[-1], h.coords[0], h.coords[-1]])
    return not g.intersection(h).difference(ends.buffer(2.5)).is_empty
