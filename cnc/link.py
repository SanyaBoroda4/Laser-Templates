"""The link: which piece of which of the templater's drawings each outline of the layout is.

File names do not say it. One program can hold pieces of two customers, and two programs with the same words in their
names can hold different areas. The shapes do say it: the CNC programmer lays out the templater's geometry as it is, so
each of his pieces fits one of the templater's pieces to a thousandth of an inch.

  a match        the same area within 1%, then a rigid fit of the outer outline: a turn and a shift. The fit is the mean
                 distance between the two outlines; within 0.01" it is a match. Cut-outs are no part of the fit: the CNC
                 programmer adds sinks the templater left out, and a radius where the templater drew a square corner.
  flipped        a piece that fits only as a mirror image was turned over in the layout
  more ways      an outline that fits in more than one way (a true rectangle fits turned half round, and mirrored) is
                 settled by its cut-outs: the way in which the templater's cut-outs land on the layout's, else the way
                 that puts a cut-out the CNC programmer added inside the templater's sink cabinet. Cut-outs that agree
                 only in a mirrored fit: flipped. When nothing settles it, every way is kept, and a check that would
                 give different answers for them judges nothing
  strips         a plain rectangle up to 8" wide fits any strip of its size: it is linked only to a template another
                 piece of the same program is linked to, or whose customer's name is in the program's name
  black outlines the templater's closed black outlines (a tall splash to come) are matched the same way, as their own class
  several fit    the template another piece of this program matched, then the newest; the others are named

Nothing is guessed: an outline that fits no stored template stays unlinked, and the checks that need the template say so.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon

from cnc import limits
from cnc.template import is_strip

TRIM = 0.01                 # in: once a fit is close, a point further than this from the other outline is a changed corner
TRIM_FINE = 0.001           # ... and once it has settled, further than this: the lay then rests on what the two outlines share
NOWHERE = 0.5               # in: a first lay further off than this on average is not worked on
ALIKE_SIDE = 0.5            # in: the sides of the smallest rectangles round two outlines that could be the same piece
ALIKE_ROUND = (0.02, 1.0)   # ... and their lengths round: this share and this many inches


@dataclass(frozen=True)
class Way:
    """How a template piece lies on a piece of the layout: turned over first (x to -x) when `flipped`, then turned by
    `turn` degrees counter-clockwise, then shifted. `fit`: the mean distance between the two outlines, in inches;
    `worst`: the largest distance between them (a corner one of the two has rounded)."""
    a: float                     # the cosine and
    b: float                     # the sine of the turn
    tx: float
    ty: float
    flipped: bool = False
    fit: float = 0.0
    worst: float = 0.0
    notched: bool = False        # Task 58: a part laid on a piece that has the shop's sink cut-out taken out at the seam

    def matrix(self) -> np.ndarray:
        m = np.array([[self.a, -self.b], [self.b, self.a]])
        return m @ np.diag([-1.0, 1.0]) if self.flipped else m

    def pts(self, P) -> np.ndarray:
        return np.asarray(P, float) @ self.matrix().T + (self.tx, self.ty)

    def pt(self, p) -> tuple:
        q = self.pts([p])[0]
        return (float(q[0]), float(q[1]))

    def vec(self, v) -> tuple:
        """A direction of the template, in the layout."""
        q = np.asarray(v, float) @ self.matrix().T
        return (float(q[0]), float(q[1]))

    def geom(self, g):
        """A shape of the template, in the layout."""
        return shapely.transform(g, self.pts)

    @property
    def turn(self) -> float:
        return round(math.degrees(math.atan2(self.b, self.a)) % 360, 1) % 360


# ---------------------------------------------------------------------------------------------------------------------
# the fit of one outline on another
# ---------------------------------------------------------------------------------------------------------------------
def _line(poly) -> LineString:
    return LineString(poly.exterior.coords)


def _along(line, step, least, most) -> np.ndarray:
    n = int(min(most, max(least, line.length / step)))
    return shapely.get_coordinates(shapely.line_interpolate_point(line, np.linspace(0.0, line.length, n, endpoint=False)))


def _gap(line, P) -> float:
    return float(shapely.distance(line, shapely.points(P)).mean())


def _nearest(line, P):
    """For each point, the nearest point of the outline and the outline's normal there."""
    L = line.length
    d = shapely.line_locate_point(line, shapely.points(P))
    Q = shapely.get_coordinates(shapely.line_interpolate_point(line, d))
    e = min(1e-3, L / 1000)
    T = (shapely.get_coordinates(shapely.line_interpolate_point(line, (d + e) % L))
         - shapely.get_coordinates(shapely.line_interpolate_point(line, (d - e) % L)))
    n = np.hypot(T[:, 0], T[:, 1])
    n[n < 1e-12] = 1.0
    T = T / n[:, None]
    return Q, np.column_stack([-T[:, 1], T[:, 0]])


def _rot(th) -> np.ndarray:
    return np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])


def _refine(P0, line, M, t, rounds):
    """Turns and shifts the points P0 (laid by M, t) onto the outline: least squares on the distance of each point from
    the outline, along the outline's normal, so a point is free to slide along a straight edge. Once the lay is close,
    points that stay off (a corner one of the two has rounded) no longer pull on it."""
    span = float(np.ptp(P0, axis=0).max()) or 1.0
    fine = False
    for k in range(rounds):
        P = P0 @ M.T + t
        Q, N = _nearest(line, P)
        r = np.einsum("ij,ij->i", P - Q, N)
        w = np.abs(r) <= max(TRIM_FINE if fine else TRIM, 3.0 * float(np.median(np.abs(r)))) if k >= 2 or fine else np.ones(len(r), bool)
        if int(w.sum()) < 8:
            w = np.ones(len(r), bool)
        c = P[w].mean(0)
        D = P - c
        A = np.column_stack([D[:, 0] * N[:, 1] - D[:, 1] * N[:, 0], N[:, 0], N[:, 1]])[w]
        try:
            x = np.linalg.lstsq(A, -r[w], rcond=None)[0]
        except np.linalg.LinAlgError:
            break
        th = float(np.clip(x[0], -0.2, 0.2))
        dt = np.clip(x[1:], -span / 4, span / 4)
        R = _rot(th)
        M, t = R @ M, R @ (t - c) + c + dt
        if abs(th) * span + float(np.hypot(dt[0], dt[1])) < 1e-10:
            if fine:
                break
            fine = True                  # settled: once more, resting only on the points that lie on the outline
    return M, t


def _mrr_angle(poly) -> float:
    """The direction of the long side of the smallest rectangle round a shape."""
    mrr = poly.minimum_rotated_rectangle
    if mrr.geom_type != "Polygon":
        return 0.0
    q = list(mrr.exterior.coords)
    a, b = max(((q[i], q[i + 1]) for i in range(4)), key=lambda e: math.dist(*e))
    return math.atan2(b[1] - a[1], b[0] - a[0])


def _profile(P, c) -> np.ndarray:
    """The furthest point of an outline from its middle in each degree of direction: it turns with the outline."""
    ang = np.degrees(np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0])) % 360
    prof = np.zeros(360)
    np.maximum.at(prof, ang.astype(int) % 360, np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]))
    empty = prof == 0
    if empty.any() and not empty.all():
        idx = np.arange(360)
        prof[empty] = np.interp(idx[empty], idx[~empty], prof[~empty], period=360)
    return prof


def _turns(src_prof, dst_prof, most=3) -> list:
    """The turns (degrees) that bring one profile onto the other best."""
    err = np.array([float(np.mean((np.roll(src_prof, s) - dst_prof) ** 2)) for s in range(360)])
    out = []
    for s in np.argsort(err):
        if all(min((s - o) % 360, (o - s) % 360) >= 10 for o in out):
            out.append(int(s))
        if len(out) == most:
            break
    return out


def ways(src: Polygon, dst: Polygon) -> list:
    """Every way the outline `src` (a template's) fits on `dst` (the layout's) by turning it, shifting it and turning it
    over: the ways with a mean distance between the two outlines of FIT_MAX or less, the best first."""
    if src.is_empty or dst.is_empty or src.area <= 0 or dst.area <= 0:
        return []
    s_line, d_line = _line(src), _line(dst)
    P0 = _along(s_line, 0.5, 96, 480)
    # the points the two outlines are compared at: every 1/4" along them, and each of their own corners
    fine_s = np.vstack([_along(s_line, 0.25, 200, 1600), np.array(s_line.coords)])
    fine_d = np.vstack([_along(d_line, 0.25, 200, 1600), np.array(d_line.coords)])
    cd = np.array(dst.centroid.coords[0])
    corners = np.array(src.envelope.exterior.coords[:4])
    found = []

    def attempt(M, t, rounds):
        M, t = _refine(P0, d_line, M, t, rounds)
        there = shapely.distance(d_line, shapely.points(fine_s @ M.T + t))
        if float(there.mean()) > limits.FIT_MAX:
            return
        back = shapely.distance(shapely.transform(s_line, lambda X: X @ M.T + t), shapely.points(fine_d))
        fit = max(float(there.mean()), float(back.mean()))
        if fit > limits.FIT_MAX:
            return
        at = corners @ M.T + t
        if all(float(np.abs(at - other).max()) > 1e-3 for other, _, _, _, _ in found):
            found.append((at, M, t, fit, max(float(there.max()), float(back.max()))))

    lays = []
    for flipped in (False, True):
        F = np.diag([-1.0, 1.0]) if flipped else np.eye(2)
        S = shapely.transform(src, lambda X: X @ F.T)
        cs = np.array(S.centroid.coords[0])
        lays.append((flipped, F, cs))
        a_s, a_d = _mrr_angle(S), _mrr_angle(dst)
        for k in range(4):
            R = _rot(a_d - a_s + k * math.pi / 2)
            M, t = R @ F, cd - R @ cs
            if _gap(d_line, P0[::4] @ M.T + t) <= NOWHERE:
                attempt(M, t, 12)
    if not found:
        # no lay from the smallest rectangles (a shape with more than one of them, a regular one): try the turns that
        # bring the two outlines' distances from their middles onto each other
        dense_d = _along(d_line, 0.1, 360, 4000)
        d_prof = _profile(dense_d, cd)
        for flipped, F, cs in lays:
            dense_s = _along(s_line, 0.1, 360, 4000) @ F.T
            for deg in _turns(_profile(dense_s, cs), d_prof):
                R = _rot(math.radians(deg))
                attempt(R @ F, cd - R @ cs, 40)
    out = []
    for _, M, t, fit, worst in found:
        flipped = float(np.linalg.det(M)) < 0
        R = M @ np.diag([-1.0, 1.0]) if flipped else M
        out.append(Way(a=float(R[0, 0]), b=float(R[1, 0]), tx=float(t[0]), ty=float(t[1]), flipped=flipped, fit=fit, worst=worst))
    return sorted(out, key=lambda w: (round(w.fit, 5), round(w.worst, 4), w.flipped, w.turn))


def _mrr(g):
    """The middle and the angle (degrees) of the smallest rectangle round a shape."""
    m = g.minimum_rotated_rectangle
    q = list(m.exterior.coords)
    return np.array(m.centroid.coords[0]), math.degrees(math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]))


def notched_ways(part, dst: Polygon) -> list:
    """Task 58: the ways a part of a seamed top fits a piece of the layout whose stone is the part's, less the sink
    cut-out the shop added at the seam. Laid by their smallest rectangles (eight ways): no stone of the piece may lie
    outside the part (NOTCH_EXTRA), what is missing must lie inside the sink cabinet the seam runs through, and the two
    outlines away from that cabinet are as close as for any match (FIT_MAX)."""
    src = part.poly
    if src.is_empty or dst.is_empty or not part.notch_boxes:
        return []
    from shapely.ops import unary_union
    boxes = unary_union(part.notch_boxes)
    cd, ad = _mrr(dst)
    d_line = _line(dst)
    found = []
    for flipped in (False, True):
        F = np.diag([-1.0, 1.0]) if flipped else np.eye(2)
        S = shapely.transform(src, lambda X: X @ F.T)
        cs, as_ = _mrr(S)
        for k in range(4):
            R = _rot(math.radians(ad - as_ + 90 * k))
            M, t = R @ F, cd - R @ cs
            P = shapely.transform(src, lambda X: X @ M.T + t)
            B = shapely.transform(boxes, lambda X: X @ M.T + t)
            if dst.difference(P).area > limits.NOTCH_EXTRA:
                continue
            if P.difference(dst).difference(B.buffer(0.05)).area > limits.NOTCH_EXTRA:
                continue
            away = B.buffer(0.25)
            pd = [q for q in _along(d_line, 0.25, 200, 1600) if not away.contains(shapely.points(q))]
            ps = [q for q in _along(_line(P), 0.25, 200, 1600) if not away.contains(shapely.points(q))]
            if not pd or not ps:
                continue
            there = shapely.distance(_line(P), shapely.points(np.array(pd)))
            back = shapely.distance(d_line, shapely.points(np.array(ps)))
            fit = max(float(there.mean()), float(back.mean()))
            if fit > limits.FIT_MAX:
                continue
            flipped_m = float(np.linalg.det(M)) < 0
            Rm = M @ np.diag([-1.0, 1.0]) if flipped_m else M
            found.append(Way(a=float(Rm[0, 0]), b=float(Rm[1, 0]), tx=float(t[0]), ty=float(t[1]), flipped=flipped_m, fit=fit,
                             worst=max(float(there.max()), float(back.max())), notched=True))
    return sorted(found, key=lambda w: (round(w.fit, 5), round(w.worst, 4), w.flipped, w.turn))


def best_ways(ws: list) -> list:
    """Of the ways an outline fits, the ones that fit equally well: the mean distance within SAME_FIT of the best, and of
    those the largest distance within SAME_WORST of the least."""
    if not ws:
        return []
    best = min(w.fit for w in ws)
    good = [w for w in ws if w.fit <= best + limits.SAME_FIT]
    least = min(w.worst for w in good)
    return [w for w in good if w.worst <= least + limits.SAME_WORST]


# ---------------------------------------------------------------------------------------------------------------------
# a template piece laid on a piece of the layout: what each cut-out is
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class Cut:
    """One cut-out of a piece of the layout, with the template laid on the piece."""
    ring: object                 # sequence.Ring
    drawn: object = None         # the template's cut-out it lands on (template.Shape), or None: the CNC programmer added it
    exact: bool = False          # ... and it lands on it exactly: the same cut-out in the same place
    box: dict | None = None      # the templater's sink cabinet it lies in (the facts of the box), or None
    box_poly: object = None      # ... as a polygon in the layout

    @property
    def kind(self) -> str:
        """'sink' (drawn polished, or added inside a sink cabinet), 'cooktop', 'drop-in', 'outlet', 'hole' (a round hole
        the templater drew, Task 63), or 'unknown': added outside every sink cabinet."""
        if self.drawn is not None:
            k = self.drawn.fact.get("kind")
            return k if k in ("cooktop", "drop-in", "outlet", "hole") else "sink"
        if self.box is not None:
            return "cooktop" if self.box.get("cooktop") else "sink"
        return "unknown"


@dataclass
class Placed:
    way: Way
    cuts: list                   # a Cut for every cut-out of the layout piece
    missing: list                # the template's cut-outs no cut-out of the layout lands on: [(Shape, its polygon in the layout)]
    boxes: list                  # every sink cabinet of the template piece: [(facts, polygon in the layout)]

    @property
    def score(self) -> tuple:
        """How well this way agrees with the cut-outs: the templater's cut-outs that land exactly on the layout's, those
        that land on them roughly, and the cut-outs the CNC programmer added that lie in a sink cabinet."""
        return (sum(1 for c in self.cuts if c.exact), sum(1 for c in self.cuts if c.drawn is not None),
                sum(1 for c in self.cuts if c.drawn is None and c.box is not None))


def lands(a, b) -> bool:
    """Two cut-outs in the same coordinates are the same cut-out when they share most of the smaller one."""
    if a.is_empty or b.is_empty:
        return False
    return a.intersection(b).area >= limits.LANDS_ON * min(a.area, b.area)


def box_polygon(box: dict):
    pts = [tuple(ln[0]) for ln in box.get("lines") or []]
    if len(pts) < 3:
        return Polygon()
    g = Polygon(pts)
    return g if g.is_valid else g.buffer(0)


def place(piece, way: Way, cutouts) -> Placed:
    """Lays a template piece on a piece of the layout this way and says what each of the layout piece's cut-outs is."""
    drawn = [(c, way.geom(c.poly)) for c in piece.cutouts if not c.poly.is_empty]
    boxes = [(b, way.geom(box_polygon(b))) for b in piece.boxes]
    cuts, used = [], set()
    for r in cutouts:
        cut = Cut(ring=r)
        k = next((k for k, (_, g) in enumerate(drawn) if k not in used and lands(g, r.poly)), None)
        if k is not None:
            used.add(k)
            cut.drawn = drawn[k][0]
            cut.exact = drawn[k][1].intersection(r.poly).area >= limits.EXACT * drawn[k][1].union(r.poly).area
        mid = (drawn[k][1] if k is not None else r.poly).representative_point()
        hit = next(((b, g) for b, g in boxes if not g.is_empty and (g.contains(mid) or g.intersection(r.poly).area >= 0.5 * r.poly.area)), None)
        if hit is not None:
            cut.box, cut.box_poly = hit
        cuts.append(cut)
    return Placed(way=way, cuts=cuts, missing=[d for k, d in enumerate(drawn) if k not in used], boxes=boxes)


# ---------------------------------------------------------------------------------------------------------------------
# the link
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class Match:
    ring: object                 # sequence.Ring: the outline of the layout
    piece: object                # template.Piece: the piece, or the black outline, of the template it is
    ways: list                   # every way it fits that nothing rules out, the one taken first
    flipped: bool = False        # it fits only as a mirror image
    settled: str = ""            # what told the ways apart: "cut-outs", "sink cabinet" or ""
    also: list = field(default_factory=list)             # other templates this shape fits as well (their names)
    extra: bool = False          # the template has one piece of this shape, and another piece of this program is it
    direct_fit: float | None = None                      # the best fit the right way up, when there is one within FIT_MAX
    direct_worst: float | None = None                    # ... and the least of the largest distances the right way up
    placed: dict = field(default_factory=dict)           # way -> Placed

    @property
    def template(self):
        return self.piece.template

    @property
    def black(self) -> bool:
        return self.piece.black

    @property
    def way(self) -> Way:
        return self.ways[0]

    @property
    def fit(self) -> float:
        return self.ways[0].fit


def named(customer: str, program: str) -> bool:
    """The customer's name is in the program's name: every word of it, and one of them of three letters or more."""
    words = re.findall(r"[a-z0-9]+", customer.lower())
    have = set(re.findall(r"[a-z0-9]+", program.lower()))
    return bool(words) and all(w in have for w in words) and any(len(w) >= 3 and not w.isdigit() for w in words)


def _words(text) -> list:
    return re.findall(r"[^\W_]+", str(text).casefold())


def in_name(customer: str, program: str) -> bool:
    """A program's file name holds the customer's name: its words in the same order and next to each other. Case,
    punctuation and underscores do not count ("jane roe" is in "3012 Jane_Roe kitchen 2", and not in "Jane and Roe").
    A name with no word of three letters or more names nobody."""
    want, have = _words(customer), _words(program)
    if not want or not any(len(w) >= 3 and not w.isdigit() for w in want):
        return False
    return any(have[k:k + len(want)] == want for k in range(len(have) - len(want) + 1))


def customer_in(customers, program: str) -> str | None:
    """The customer, of these, whose name a program's file name holds; of several the longest name."""
    found = [c for c in customers if in_name(c, program)]
    return max(found, key=lambda c: (len(_words(c)), len(c), c)) if found else None


def every_word(name: str, program: str) -> bool:
    """Task 63: a program's file name holds every word of a name, in any order ("Jane Roesmith" in "Jane Roesmith", and
    in "Roesmith Jane kitchen_2"). A name with no word of three letters or more names nobody."""
    want, have = _words(name), set(_words(program))
    return bool(want) and any(len(w) >= 3 and not w.isdigit() for w in want) and all(w in have for w in want)


def crm_in(names, program: str) -> str | None:
    """Task 63: the Moraware name, of these (the shop's customers by their name in Moraware, store.crm_names), every word
    of which a program's file name holds; of several the longest. The templater writes a customer as he likes ("jane
    r"); the CNC programmer's file name may have the name in Moraware ("Jane Roesmith")."""
    found = [n for n in names if every_word(n, program)]
    return max(found, key=lambda n: (len(_words(n)), len(n), n)) if found else None


def _alike(ring, piece, notch: bool = False) -> bool:
    """A quick look before the fit: the two smallest rectangles and the two lengths round are about the same (with
    `notch`, Task 58, the rectangles alone: the shop's sink cut-out makes the way round longer)."""
    mrr = ring.poly.minimum_rotated_rectangle
    if mrr.geom_type != "Polygon":
        return False
    q = list(mrr.exterior.coords)
    e1, e2 = math.dist(q[0], q[1]), math.dist(q[1], q[2])
    a, b = piece.long_short
    if abs(max(e1, e2) - a) > ALIKE_SIDE or abs(min(e1, e2) - b) > ALIKE_SIDE:
        return False
    if notch:
        return True
    L = ring.poly.exterior.length
    return abs(piece.poly.exterior.length - L) <= ALIKE_ROUND[0] * L + ALIKE_ROUND[1]


def _newest_first(t):
    """Sort key: the newest template first, one with no date last, then by name."""
    stamp = t.received or ""
    return (0 if stamp else 1, tuple(-ord(ch) for ch in stamp), t.name.lower(), t.source.lower())


def link(st, store, program: str) -> list:
    """Finds each top outline of the layout among the stored templates. Sets `match` on the rings it finds and returns
    the matches."""
    rings = [r for r in st.rings if r.kind in ("piece", "layout only")]
    rings.sort(key=lambda r: (not r.touched, -round(r.poly.area, 3), round(r.poly.bounds[0], 2), round(r.poly.bounds[1], 2)))
    if not len(store):
        return []
    fits = {}

    def hits(r, allowed=None):
        """The pieces and black outlines this outline fits: [(piece, ways)]."""
        out = []
        for piece in store.near(r.poly.area) + store.near(r.poly.area, black=True):
            if allowed is not None and id(piece.template) not in allowed:
                continue
            key = (id(r), id(piece))
            if key not in fits:
                fits[key] = ways(piece.poly, r.poly) if _alike(r, piece) else []
            if fits[key]:
                out.append((piece, fits[key]))
        for piece in store.notched(r.poly.area):          # a part with the shop's sink cut-out at its seam (Task 58)
            if (allowed is not None and id(piece.template) not in allowed) or any(p is piece for p, _ in out):
                continue
            key = (id(r), id(piece))
            if key not in fits:
                fits[key] = notched_ways(piece, r.poly) if _alike(r, piece, notch=True) else []
            if fits[key]:
                out.append((piece, fits[key]))
        if not out:
            return out
        keep = {id(w) for w in best_ways([w[0] for _, w in out])}    # a piece that fits clearly worse than another is not the same geometry
        return [(piece, w) for piece, w in out if id(w[0]) in keep]

    def holes_off(r, piece, ws) -> int:
        """How many cut-outs, drawn or in the layout, have no partner when this piece lies on the outline the best way it can:
        of two pieces of one drawing with the same outline (an island cut in half by a seam, Task 71) the one with this
        outline's cut-outs is it."""
        cuts = [c for c in st.rings if c.kind == "cut-out" and c.parent is r]
        off = []
        for w in ws:
            met = sum(1 for c in place(piece, w, cuts).cuts if c.drawn is not None)
            off.append(len(cuts) + len(piece.cutouts) - 2 * met)
        return min(off, default=0)

    matches, taken, linked = [], set(), {}       # linked: id(template) -> how many pieces of this program are its pieces

    def take(r, found, order):
        """Links one outline: the template first in `order`, then a piece of it that no other piece of the program is."""
        if not found:
            return
        by_template = {}
        for piece, w in found:
            by_template.setdefault(id(piece.template), []).append((piece, w))
        groups = sorted(by_template.values(), key=lambda g: order(g[0][0].template))
        free = [g for g in groups if any(id(p) not in taken for p, _ in g)]
        group = (free or groups)[0]
        group.sort(key=lambda pw: (id(pw[0]) in taken, pw[0].black, holes_off(r, *pw) if len(group) > 1 else 0, round(pw[1][0].fit, 5)))
        piece, w = group[0]
        m = Match(ring=r, piece=piece, ways=list(w), extra=id(piece) in taken,
                  also=[g[0][0].template.name for g in groups if g is not group])
        taken.add(id(piece))
        linked[id(piece.template)] = linked.get(id(piece.template), 0) + 1
        r.match = m
        matches.append(m)

    plain = [r for r in rings if is_strip(r.poly)]
    others = [r for r in rings if not is_strip(r.poly)]
    found = {id(r): hits(r) for r in others}
    alone = {}                                   # templates that are the only one some piece fits
    for r in others:
        ts = {id(p.template) for p, _ in found[id(r)]}
        if len(ts) == 1:
            alone[next(iter(ts))] = alone.get(next(iter(ts)), 0) + 1
    for r in others:                             # the template another piece of this program matched, then the newest
        take(r, found[id(r)], lambda t: (-alone.get(id(t), 0),) + _newest_first(t))
    allowed = set(linked) | {id(t) for t in store.templates if named(t.customer, program)}
    for r in plain:                              # strips: only templates already linked, or named in the program's name
        take(r, hits(r, allowed), lambda t: (-linked.get(id(t), 0),) + _newest_first(t))
    for m in matches:
        _settle(m, st)
    return matches


def _settle(m: Match, st):
    """Which way round the template piece lies, when it fits in more than one way."""
    m.direct_fit = min((w.fit for w in m.ways if not w.flipped), default=None)
    m.direct_worst = min((w.worst for w in m.ways if not w.flipped), default=None)
    good = best_ways(m.ways)
    cutouts = [c for c in st.rings if c.parent is m.ring]
    if not m.black:
        for w in good:
            m.placed[w] = place(m.piece, w, cutouts)
        if len(good) > 1:
            top = max(m.placed[w].score for w in good)
            if top > min(m.placed[w].score for w in good):
                good = [w for w in good if m.placed[w].score == top]
                m.settled = "cut-outs" if top[0] or top[1] else "sink cabinet"
    direct = [w for w in good if not w.flipped]
    m.flipped = not direct
    m.ways = direct + [w for w in good if w.flipped]


def placed(m: Match, way: Way | None = None) -> Placed:
    way = way or m.way
    if way not in m.placed:
        m.placed[way] = place(m.piece, way, [])
    return m.placed[way]


# ---------------------------------------------------------------------------------------------------------------------
# tall splashes (A6): which outlines are one, and whether this program cuts them
# ---------------------------------------------------------------------------------------------------------------------
def mark_tall(st):
    """A tall splash is a shape labelled "For Layout Only", or one that fits a black outline of the templater's. It is
    cut by this program when it is cut free, or when a cut runs along it that runs along no piece being cut: a cut of
    its own, not its neighbour's."""
    for r in st.rings:
        if r.kind == "layout only":
            r.tall = "label"
        elif r.kind == "piece" and r.match is not None and r.match.black:
            r.tall = "black outline"
    for r in st.rings:
        if not r.tall:
            continue
        r.own_steps = [s.n for s in st.steps
                       if any(q is r for q, _ in s.on)
                       and not any(q is not r and not (q.parent or q).tall and q.kind != "layout only" for q, _ in s.on)]
        r.tall_cut = r.freed_at is not None or bool(r.own_steps)


# ---------------------------------------------------------------------------------------------------------------------
# with a store of many templates: which of them to open at all
# ---------------------------------------------------------------------------------------------------------------------
def shapes_of(lay) -> list:
    """What an index of template pieces is asked with: (square inches, long side, short side, a plain strip?) for each
    top outline of a layout."""
    out = []
    for o in lay.outlines:
        mrr = o.poly.minimum_rotated_rectangle
        if mrr.geom_type != "Polygon":
            continue
        q = list(mrr.exterior.coords)
        e1, e2 = math.dist(q[0], q[1]), math.dist(q[1], q[2])
        out.append((o.poly.area, max(e1, e2), min(e1, e2), is_strip(o.poly)))
    return out


def pick(rows: list, shapes: list, program: str) -> set:
    """The templates that the outlines of a layout could be pieces of, from an index with one row per template piece
    (dict: template, customer, sq_in, size): a row within FIT_AREA of an outline's area and ALIKE_SIDE of its two sides.
    A plain strip picks no template by itself, as in the link: it is looked up in the templates the other outlines
    picked, and in those whose customer's name is in the program's name. Everything link() can match is in the pick."""
    def alike(row, s):
        try:
            a, notch = float(row["sq_in"]), float(row.get("notch") or 0.0)
            near = (abs(a - s[0]) <= limits.FIT_AREA * s[0]
                    or (notch > 0 and a - notch - 1.0 <= s[0] <= a * (1 + limits.FIT_AREA)))      # Task 58: a part with the shop's sink
            return near and abs(float(row["size"][0]) - s[1]) <= ALIKE_SIDE and abs(float(row["size"][1]) - s[2]) <= ALIKE_SIDE
        except (KeyError, TypeError, ValueError, IndexError):
            return False
    picked = {row["template"] for row in rows for s in shapes if not s[3] and alike(row, s)}
    strips = [s for s in shapes if s[3]]
    if strips:
        picked |= {row["template"] for row in rows if named(str(row.get("customer") or ""), program) and any(alike(row, s) for s in strips)}
    return picked
