"""Made-up jobs for the CNC check's tests: a short description of a job, and from it the two files the saw gets, written
in the dialect of the real ones (the program as the CAM's post writes it, the layout as a minimal DXF).
None of these is a real program or a real layout.

A job is a slab, pieces with their cut-outs, and shapes that are only there for the layout. `plan()` is a small CAM. It
programs a job the way the sample programs are made:
  - one blade cut along every straight edge, half a blade outside it, ended early wherever its slot on the top face
    would come within 1/4" of a piece, or would run into a part of the slab that is to be saved (`keep_clear`)
  - a waterjet run for everything the blade leaves (corners, the ends of the blade cuts), started in a slot already cut
  - an outline with no blade cut at all (an outlet, a hole) cut by one run that starts at a pierce inside the drop
  - every blade cut first, then every pierce, then every run; a piece's cut-outs before the run that frees the piece
A test plants a mistake by changing the plan, the job or the text before the files are written.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field

from shapely.geometry import Polygon
from shapely.ops import unary_union

R_BLADE, KERF, JET, DEPTH, MARGIN = 7.4685, 0.135, 0.08, -0.125, 0.25
MIN_BLADE = 2.0              # a blade cut shorter than this is left to the waterjet
OVERLAP = 0.3                # a waterjet run starts this far back inside the slot it starts in
LEAD_OUT = 0.0625


def reach(h):
    return math.sqrt(max(0.0, 2 * R_BLADE * h - h * h))


def rect(x, y, w, h):
    """The corners of a rectangle, counter-clockwise from its lower left corner."""
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


@dataclass
class Cutout:
    x: float
    y: float
    w: float
    h: float
    r: float = 0.0               # corner radius
    round: bool = False          # a round hole, w across, in the square at (x, y)
    pierce: float = 1.2          # how far from the edge the pierce sits (an outline cut by the waterjet alone)
    turn: float = 0.0            # degrees: the rectangle turned round its centre (a sink turned with its piece, Task 56)


@dataclass
class Piece:
    pts: list                    # corners, counter-clockwise
    radius: dict = field(default_factory=dict)       # corner index -> radius of its corner
    cutouts: list = field(default_factory=list)
    jet_edges: tuple = ()        # the edges (by index of their first corner) cut by the waterjet instead of the blade
    miter_edges: tuple = ()      # the edges cut as a 45.5 degree miter
    cut: bool = True             # False: drawn in the layout, not cut by this program
    label: str | None = None     # a text inside it, such as "For Layout Only"
    part: str | None = None      # a part number text inside it
    x: bool = True               # the CAM's "X" by its lower left corner, an exposed edge (Task 74: False where a test sets its own)


@dataclass
class Job:
    name: str = "made-up job"
    slab: list = field(default_factory=lambda: scan(120, 70))            # the slab outline's corners
    slab_kind: str = "scan"      # "scan": on its own layer, with a slab ID; "drawn": on the piece layers; "none"
    pieces: list = field(default_factory=list)
    thickness: float = 1.25
    notes: list = field(default_factory=list)        # (text, x, y) written in the layout for the operator
    keep_clear: list = field(default_factory=list)   # rectangles (corner lists) of slab to save: no blade slot may run into them
    lines: list = field(default_factory=list)        # (chain, colour): other lines on the piece layers, such as a dimension's
    texts: list = field(default_factory=list)        # (layer, colour, text, x, y, height[, turn in degrees]): other texts, such as
                                                     # a dimension's number or an edge mark of the CAM's


# ---------------------------------------------------------------------------------------------------------------------
# outlines as chains of lines and arcs
# ---------------------------------------------------------------------------------------------------------------------
def unit(a, b):
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def chain(pts, radius=None):
    """A closed outline through `pts` (counter-clockwise) with rounded corners: [("line", a, b)] and
    [("arc", a, b, centre, counter-clockwise?)], in the order of travel."""
    radius = radius or {}
    n = len(pts)
    cuts = []                    # for each corner: (point where its edge in ends, point where its edge out starts, arc or None)
    for i, p in enumerate(pts):
        r = radius.get(i, 0.0)
        if r <= 0:
            cuts.append((p, p, None))
            continue
        u1, u2 = unit(pts[i - 1], p), unit(p, pts[(i + 1) % n])
        turn = u1[0] * u2[1] - u1[1] * u2[0]
        ang = math.acos(max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1])))
        t = r * math.tan(ang / 2)
        t1, t2 = (p[0] - u1[0] * t, p[1] - u1[1] * t), (p[0] + u2[0] * t, p[1] + u2[1] * t)
        nrm = (-u1[1], u1[0]) if turn > 0 else (u1[1], -u1[0])
        cuts.append((t1, t2, ("arc", t1, t2, (t1[0] + nrm[0] * r, t1[1] + nrm[1] * r), turn > 0)))
    out = []
    for i in range(n):
        a, b = cuts[i][1], cuts[(i + 1) % n][0]
        if math.dist(a, b) > 1e-9:
            out.append(("line", a, b, i))            # i: the index of the edge's first corner
        if cuts[(i + 1) % n][2]:
            out.append(cuts[(i + 1) % n][2])
    return out


def circle_chain(cx, cy, r):
    """A circle as two half arcs, counter-clockwise."""
    a, b = (cx + r, cy), (cx - r, cy)
    return [("arc", a, b, (cx, cy), True), ("arc", b, a, (cx, cy), True)]


def el_len(e):
    if e[0] == "line":
        return math.dist(e[1], e[2])
    c = e[3]
    r = math.dist(e[1], c)
    a0, a1 = math.atan2(e[1][1] - c[1], e[1][0] - c[0]), math.atan2(e[2][1] - c[1], e[2][0] - c[0])
    sweep = (a1 - a0) if e[4] else (a0 - a1)
    while sweep <= 1e-12:
        sweep += 2 * math.pi
    return r * sweep


def el_point(e, s):
    """The point `s` along an element, and the direction of travel there."""
    if e[0] == "line":
        u = unit(e[1], e[2])
        return (e[1][0] + u[0] * s, e[1][1] + u[1] * s), u
    c = e[3]
    r = math.dist(e[1], c)
    a = math.atan2(e[1][1] - c[1], e[1][0] - c[0]) + (s / r if e[4] else -s / r)
    p = (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
    return p, ((-math.sin(a), math.cos(a)) if e[4] else (math.sin(a), -math.cos(a)))


def el_part(e, s0, s1):
    """The part of an element between two distances along it."""
    a, _ = el_point(e, s0)
    b, _ = el_point(e, s1)
    return ("line", a, b) if e[0] == "line" else ("arc", a, b, e[3], e[4])


def el_points(e, step=0.05):
    n = max(2, int(el_len(e) / step) + 1)
    return [el_point(e, el_len(e) * i / n)[0] for i in range(n + 1)]


def polygon(ch):
    pts = []
    for e in ch:
        pts.extend(el_points(e)[:-1])
    return Polygon(pts)


def cutout_chain(c):
    if c.round:
        return circle_chain(c.x + c.w / 2, c.y + c.w / 2, c.w / 2)
    pts = rect(c.x, c.y, c.w, c.h)
    if c.turn:
        cx, cy, a = c.x + c.w / 2, c.y + c.h / 2, math.radians(c.turn)
        pts = [(cx + (x - cx) * math.cos(a) - (y - cy) * math.sin(a), cy + (x - cx) * math.sin(a) + (y - cy) * math.cos(a)) for x, y in pts]
    return chain(pts, {i: c.r for i in range(4)} if c.r > 0 else None)


class Ring:
    """An outline to cut: its chain, and which side of travel the waste is on (+1: on the right, a piece's outline;
    -1: on the left, a cut-out's)."""

    def __init__(self, ch, side, piece, cutout=None):
        self.ch, self.side, self.piece, self.cutout = ch, side, piece, cutout
        self.lens = [el_len(e) for e in ch]
        self.total = sum(self.lens)
        self.start = [sum(self.lens[:k]) for k in range(len(ch))]

    def at(self, s):
        """The point `s` along the outline (it wraps round), the direction of travel there, and the way to the waste."""
        s %= self.total
        for k, e in enumerate(self.ch):
            if s <= self.start[k] + self.lens[k] + 1e-9:
                p, u = el_point(e, max(0.0, s - self.start[k]))
                return p, u, (u[1] * self.side, -u[0] * self.side)
        raise AssertionError("past the end of the outline")

    def path(self, s0, s1):
        """The elements between two distances along the outline, s1 > s0; s1 may run past the start again."""
        out, s = [], s0
        while s < s1 - 1e-9:
            sm = s % self.total
            k = max(i for i in range(len(self.ch)) if self.start[i] <= sm + 1e-9)
            if sm >= self.start[k] + self.lens[k] - 1e-9:        # just at the end of this element: go on with the next
                k = (k + 1) % len(self.ch)
                sm = self.start[k]
                if k == 0:
                    s = (s // self.total + 1) * self.total
            take = min(self.start[k] + self.lens[k] - sm, s1 - s)
            out.append(el_part(self.ch[k], sm - self.start[k], sm - self.start[k] + take))
            s += take
        return out


# ---------------------------------------------------------------------------------------------------------------------
# the small CAM
# ---------------------------------------------------------------------------------------------------------------------
def solids(job):
    """Every outline of the layout as stone: the pieces without their cut-outs, and the shapes kept for later."""
    out = []
    for p in job.pieces:
        g = polygon(chain(p.pts, p.radius))
        holes = [polygon(cutout_chain(c)) for c in p.cutouts]
        out.append(g.difference(unary_union(holes)) if holes else g)
    return out


def plan(job):
    """The cuts of a job, in machine order: a list of dicts.
        blade:  kind, a, b            miter: kind, a, b, angle
        pierce: kind, at
        jet:    kind, start, comp, path [("line", a, b) or ("arc", a, b, centre, counter-clockwise?)], out
    Each also carries `piece` (index) and, for a cut-out's cuts, `cutout` (index)."""
    stone = [s.buffer(-0.005) for s in solids(job)] + [Polygon(r) for r in job.keep_clear]
    t = job.thickness
    blades, runs = [], []
    for pi, p in enumerate(job.pieces):
        if not p.cut:
            continue
        rings = [Ring(chain(p.pts, p.radius), +1, pi)] + [Ring(cutout_chain(c), -1, pi, ci) for ci, c in enumerate(p.cutouts)]
        jets = []
        for ring in rings:
            covered = []
            for k, e in enumerate(ring.ch):
                if e[0] != "line" or (ring.cutout is None and e[3] in p.jet_edges):
                    continue
                miter = ring.cutout is None and e[3] in p.miter_edges
                lean = math.cos(math.radians(45.5)) if miter else 1.0
                half, e_top, e_thr = KERF / 2 / lean, reach((t - DEPTH) / lean), reach(-DEPTH / lean)
                a, b = e[1], e[2]
                u = unit(a, b)
                nw = (u[1] * ring.side, -u[0] * ring.side)
                a2, b2 = (a[0] + nw[0] * half, a[1] + nw[1] * half), (b[0] + nw[0] * half, b[1] + nw[1] * half)
                L = math.dist(a, b)

                def blocked(q, d):               # the slot on the top face, past the end q in direction d, plus the margin
                    far = (q[0] + d[0] * (e_top + MARGIN), q[1] + d[1] * (e_top + MARGIN))
                    n = (-d[1], d[0])
                    box = Polygon([(q[0] + n[0] * half, q[1] + n[1] * half), (far[0] + n[0] * half, far[1] + n[1] * half),
                                   (far[0] - n[0] * half, far[1] - n[1] * half), (q[0] - n[0] * half, q[1] - n[1] * half)])
                    return any(box.intersects(s) for s in stone)
                t0 = t1 = 0.0
                while t0 < L and blocked((a2[0] + u[0] * t0, a2[1] + u[1] * t0), (-u[0], -u[1])):
                    t0 += 0.05
                while t1 < L - t0 and blocked((b2[0] - u[0] * t1, b2[1] - u[1] * t1), u):
                    t1 += 0.05
                if L - t0 - t1 < MIN_BLADE:
                    continue
                cut = dict(kind="miter" if miter else "blade", a=(a2[0] + u[0] * t0, a2[1] + u[1] * t0), b=(b2[0] - u[0] * t1, b2[1] - u[1] * t1),
                           piece=pi, cutout=ring.cutout, edge=e[3] if len(e) > 3 else None)
                if miter:
                    cut["angle"] = 45.5
                blades.append(cut)
                covered.append((ring.start[k] + max(0.0, t0 - e_thr), ring.start[k] + min(L, L - t1 + e_thr)))
            if not covered:                      # cut by the waterjet alone: one run all the way round, from a pierce
                q, u, nw = ring.at(ring.lens[0] / 2 if ring.ch[0][0] == "line" else 0.0)
                s0 = ring.lens[0] / 2 if ring.ch[0][0] == "line" else 0.0
                if ring.cutout is not None:
                    c = p.cutouts[ring.cutout]
                    centre = (c.x + c.w / 2, c.y + (c.w if c.round else c.h) / 2)
                    d = min(c.pierce, math.dist(q, centre))
                    v = unit(q, centre) if math.dist(q, centre) > 1e-9 else nw
                    pierce = (q[0] + v[0] * d, q[1] + v[1] * d)
                else:
                    pierce = (q[0] + nw[0] * 1.2, q[1] + nw[1] * 1.2)
                jets.append(dict(kind="jet", start=pierce, comp="G42" if ring.side > 0 else "G41",
                                 path=[("line", pierce, q)] + ring.path(s0, s0 + ring.total), out=pierce, pierce=True, piece=pi, cutout=ring.cutout))
                continue
            covered.sort()
            merged = [list(covered[0])]
            for lo, hi in covered[1:]:
                if lo <= merged[-1][1] + 1e-6:
                    merged[-1][1] = max(merged[-1][1], hi)
                else:
                    merged.append([lo, hi])
            gaps = [(merged[i][1], merged[i + 1][0]) for i in range(len(merged) - 1)]
            if merged[0][0] + ring.total - merged[-1][1] > 1e-6:
                gaps.append((merged[-1][1], merged[0][0] + ring.total))
            for lo, hi in gaps:
                if hi - lo < 1e-6:
                    continue
                s0, s1 = lo - OVERLAP, hi + OVERLAP
                q, u, nw = ring.at(s0)
                half = KERF / 2
                start = (q[0] + nw[0] * half, q[1] + nw[1] * half)
                e_pt, _, e_nw = ring.at(s1)
                jets.append(dict(kind="jet", start=start, comp="G42" if ring.side > 0 else "G41", path=[("line", start, q)] + ring.path(s0, s1),
                                 out=(e_pt[0] + e_nw[0] * LEAD_OUT, e_pt[1] + e_nw[1] * LEAD_OUT), pierce=False, piece=pi, cutout=ring.cutout))
        # a piece's cut-outs are finished before the run that frees the piece
        runs += [j for j in jets if j["cutout"] is not None] + [j for j in jets if j["cutout"] is None]
    blades = _share(blades)
    pierces = [dict(kind="pierce", at=j["start"], piece=j["piece"], cutout=j["cutout"]) for j in runs if j["pierce"]]
    return blades + pierces + runs


def _share(blades):
    """Two blade cuts on one line (two pieces exactly one blade apart) are one shared cut."""
    out = []
    for c in blades:
        for o in out:
            if o["kind"] != c["kind"] or o["kind"] == "miter":
                continue
            u = unit(o["a"], o["b"])
            off = [abs((q[0] - o["a"][0]) * -u[1] + (q[1] - o["a"][1]) * u[0]) for q in (c["a"], c["b"])]
            if max(off) > 1e-6:
                continue
            ts = sorted((q[0] - o["a"][0]) * u[0] + (q[1] - o["a"][1]) * u[1] for q in (c["a"], c["b"]))
            L = math.dist(o["a"], o["b"])
            if ts[1] < 0 or ts[0] > L:
                continue
            lo, hi = min(0.0, ts[0]), max(L, ts[1])
            a = o["a"]
            o["a"], o["b"] = (a[0] + u[0] * lo, a[1] + u[1] * lo), (a[0] + u[0] * hi, a[1] + u[1] * hi)
            o["shared"] = True
            break
        else:
            out.append(dict(c))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the two files
# ---------------------------------------------------------------------------------------------------------------------
def num(v):
    s = f"{v:.6f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


HEADER = """G4 0.2;FILE: {name}
G4 0.015;CREATED:  05 Jan 26
G4 0.015;MODEL: SaberJet
G4 0.015;; Tank:  Standard
G4 0.015;POST: C:\\CAM\\POSTS\\{post}.asb
G4 0.015;ACAM VERSION:  {cam}
G4 0.015;PI TOOLBARS VERSION: {toolbar}
G4 0.015;Park Industries Post Version: {post_version}
G4 0.015;PIQ:SQFootage = 10.0,LinFootage = 20.0,BladeLength = 0,ToolLength = 0,gCodeSentTimeStamp = {sent},ProgramPathTime=12.5
;---OPS Productivity Data Reporting---
;----OPS: SQFootage = 10.0
;----OPS: gCodeSentTimeStamp = {sent}
;-------------------------------------*"""


def program_lines(job, ops, thickness=True, post="PI-SaberJet_V2", post_version="1.0.13.3", toolbar="2023.4.2", cam="v2023.4.0.111",
                  feed_blade=110.0, feed_jet=12.0, rpm=1700, depth=DEPTH, rapid_z=3.25, sent="2026-01-05 09:30:00.000"):
    """The program's lines, without numbers: the header, then the body. `ops` in the order given.
    sent: the time the program was sent to the saw, as its header carries it."""
    head = HEADER.format(name=job.name, post=post, cam=cam, toolbar=toolbar, post_version=post_version, sent=sent).split("\n")
    body = ["EXTERN SJ1_THICKNESS(REAL)", "EXTERN SJ11_MITERCUT_BLADE(REAL, REAL, REAL, REAL, REAL, REAL, REAL, REAL, INT, REAL)", "SJ0_BR_INIT"]
    if thickness:
        body.append(f"SJ1_THICKNESS({num(job.thickness)})")
    body += [" TRAORI ", " G54 "]
    tool = None

    def blade_section():
        return [" M5 ", " M9 ", "SJ5_WATERJET_CUT_OFF", "T1 D1", "G100 JZ=0.0", "G100 JA=0.0", " M8 ", f"S{rpm} M3 "]

    def jet_section():
        return [" M5 ", " M9 ", "SJ5_WATERJET_CUT_OFF", "T2 D1", "G100 JZ=0.0", "G100 JA=0.0", "G100 JC=180"]
    for op in ops:
        if op["kind"] == "pause":    # Task 73: words on the operator's screen, then the machine waits until he presses Cycle Start
            body += ([f'MSG ("{op["said"]}")'] if op.get("said") else []) + (["SJ8_PAUSEMACHINE"] if op.get("stop", True) else [])
            continue
        want = "T1" if op["kind"] in ("blade", "miter") else "T2"
        if tool != want:
            body += blade_section() if want == "T1" else jet_section()
            tool = want
        if op["kind"] == "blade":
            a, b = op["a"], op["b"]
            c = num(round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), 2))
            z = op.get("depth", depth)
            body += [f"G90 G0 X{num(a[0])} Y{num(a[1])} Z{num(op.get('rapid_z', rapid_z))} C{c} ",
                     f"G90 G0 X{num(a[0])} Y{num(a[1])} Z{num(rapid_z)} C{c} ;Needed For BLK_ASST ", "BLK_ASST_BLADE",
                     f"G90 G0 X{num(a[0])} Y{num(a[1])} Z1.75 C{c} ", "G110 5",
                     f"G90  G40 G1 X{num(a[0])} Y{num(a[1])} Z{num(z)} F = 10.0 ",
                     f"G90  G40 G1 X{num(b[0])} Y{num(b[1])} Z{num(z)} F = {num(op.get('feed', feed_blade))} ", "G110 100",
                     f"G90 G0 X{num(b[0])} Y{num(b[1])} Z{num(rapid_z)} "]
        elif op["kind"] == "miter":
            a, b = op["a"], op["b"]
            body += [f"G90 G0 X{num(a[0])} Y{num(a[1])} Z{num(rapid_z)} A0.0 C0.0001 ",
                     f"G90 G0 X{num(a[0])} Y{num(a[1])} Z{num(rapid_z)} A0.0 C0.0001 ;Needed For BLK_ASST ",
                     f"SJ11_MITERCUT_BLADE({num(a[0])},{num(a[1])},{num(b[0])},{num(b[1])},10,45,{num(job.thickness)},{num(op['angle'])},0,{num(depth)})"]
        elif op["kind"] == "pierce":
            x, y = op["at"]
            body += ["G100 JA=0.0 JC=0.0", f"G90 G40 G0 X{num(x)} Y{num(y)} Z{num(rapid_z)} ", "BLK_ASST_PIERCE", "SJ2_PIERCE",
                     f"G90 G40 G0 X{num(x)} Y{num(y)} Z{num(rapid_z)} "]
        else:
            x, y = op["start"]
            comp = op["comp"]
            body += ["G100 JC=0.0", f"G90 G0 X{num(x)} Y{num(y)} Z{num(rapid_z)} A0.0 ",
                     f"G90 G0 X{num(x)} Y{num(y)} Z{num(rapid_z)} A0.0 ;Needed For BLK_ASST ", "BLK_ASST_WATERJET"]
            if op.get("on", True):
                body.append("SJ4_WATERJET_CUT_ON")
            for k, e in enumerate(op["path"]):
                f = num(op.get("feed", feed_jet))
                if e[0] == "line":
                    body.append(f"G90  {comp} G1 X{num(e[2][0])} Y{num(e[2][1])} F = {f} ")
                else:
                    body.append(f"G90  {comp} {'G3' if e[4] else 'G2'} X{num(e[2][0])} Y{num(e[2][1])} I = AC({num(e[3][0])}) J = AC({num(e[3][1])}) F = {f} ")
                if k == 0:
                    body.append("G110 ACC=0.1")
            ox, oy = op["out"]
            body += ["G109 100", f"G90  G40 G1 X{num(ox)} Y{num(oy)} F = {num(op.get('feed', feed_jet))} "]
            if op.get("off", True):
                body.append("SJ5_WATERJET_CUT_OFF")
            body.append(f"G90 G0 X{num(ox)} Y{num(oy)} Z{num(rapid_z)} A0.0 ")
    body += [" M5 ", " M9 ", "SJ5_WATERJET_CUT_OFF", "SJ7_PUMP_STOP", "PARKMACHINE", "M30"]
    return head, body


LEFTOVER = "Remove leftover - Paused - Press Cycle Start to continue"        # what the CNC programmer has on the operator's screen


def pause(said=LEFTOVER, stop=True):
    """A stop in the program (Task 73), to stand between two ops. stop=False: the words alone, with nothing that stops the machine."""
    return dict(kind="pause", said=said, stop=stop)


def program_text(job, ops, edit=None, **kw):
    """The program as text. `edit`: a function that takes the body's lines (no line numbers yet) and returns them
    changed: the place to plant a mistake in the text itself."""
    head, body = program_lines(job, ops, **kw)
    if edit:
        body = edit(body)
    return "\r\n".join(head + [f"N{k} {ln}" for k, ln in enumerate(body, 1)]) + "\r\n"


def _ent(kind, layer, color, **codes):
    out = ["  0", kind, "  8", layer]
    for code, v in codes.items():
        out += [f"{int(code[1:]):3d}", v if isinstance(v, str) else num(v)]
    return out + [" 62", str(color)]


def _chain_ents(ch, layer, color):
    out = []
    for e in ch:
        if e[0] == "line":
            out += _ent("LINE", layer, color, c10=e[1][0], c11=e[2][0], c20=e[1][1], c21=e[2][1])
        else:
            a, b = (e[1], e[2]) if e[4] else (e[2], e[1])           # a DXF arc runs counter-clockwise
            c = e[3]
            out += _ent("ARC", layer, color, c10=c[0], c20=c[1], c40=math.dist(e[1], c),
                        c50=math.degrees(math.atan2(a[1] - c[1], a[0] - c[0])) % 360, c51=math.degrees(math.atan2(b[1] - c[1], b[0] - c[0])) % 360)
    return out


def _text(layer, color, text, x, y, height=1.3, turn=0.0):
    return ["  0", "TEXT", "  8", layer, " 10", num(x), " 20", num(y), " 30", "0.0", " 40", num(height), " 50", num(turn) if turn else "0.0",
            " 62", str(color), "  1", text]


def layout_lines(job, ops=None, edit=None):
    """The layout's lines. `edit`: a function that takes the list of piece-layer chains [(chain, colour)] and returns it
    changed: the place to plant a mistake in the drawing."""
    layer = "0" if job.slab_kind == "scan" else "APS_GEOMETRY"
    out = ["  0", "SECTION", "  2", "ENTITIES"]
    drawn = []
    if job.slab_kind == "drawn":
        drawn.append((chain(job.slab), 3))
    for p in job.pieces:
        drawn.append((chain(p.pts, p.radius), 3 if p.cut else 7))
        drawn += [(cutout_chain(c), 1) for c in p.cutouts]
    drawn += list(job.lines)
    if edit:
        drawn = edit(drawn)
    for ch, color in drawn:
        out += _chain_ents(ch, layer, color)
    if job.slab_kind == "scan":
        out += _chain_ents(chain(job.slab), "EDGEOFSLAB", 8)
        out += _text("TEXTSLAYER", 40, "SlabID 9000001", job.slab[0][0] + 3, job.slab[0][1] + 2, 0.98)
    for k, p in enumerate(job.pieces):
        c = polygon(chain(p.pts, p.radius)).representative_point()
        if p.label:
            out += _text("TEXTSLAYER", 40, p.label, c.x, c.y)
        if p.part:
            out += _text("TEXTSLAYER", 40, p.part, p.pts[0][0] + 4.0, p.pts[0][1] + 1.5)
        if p.cut and p.x:
            out += _text("TEXTSLAYER", 40, "X", p.pts[0][0] + 1.5, p.pts[0][1] + 1.5, 1.38)
    for text, x, y in job.notes:
        out += _text("TEXT", 2, text, x, y, 6.0)
    for layer_, color, text, x, y, height, *turn in job.texts:
        out += _text(layer_, color, text, x, y, height, turn[0] if turn else 0.0)
    for op in ops or []:
        if op["kind"] == "pierce":
            out += ["  0", "CIRCLE", "  8", "PIERCE", " 10", num(op["at"][0]), " 20", num(op["at"][1]), " 40", "0.25", " 62", "3"]
    out += _ent("LINE", "SABERJET_TABLE", 30, c10=-2.0, c11=146.0, c20=-2.0, c21=-2.0)          # the table's outline and its zones
    out += _ent("LINE", "SABERJET_TABLE", 30, c10=146.0, c11=146.0, c20=-2.0, c21=86.0)
    out += _text("SABERJET_TABLE", 30, "A", 10.0, 84.0, 2.0)
    return out + ["  0", "ENDSEC", "  0", "EOF"]


def write(folder, job, ops=None, name=None, edit_program=None, edit_layout=None, layout=True, edit_text=None, **kw):
    """Writes the job's program and layout into `folder`. Returns (program path, layout path or None). edit_text: a function that
    takes the layout's whole text and returns it changed (`on_layer`)."""
    ops = plan(job) if ops is None else ops
    stem = name or job.name
    mpf = os.path.join(folder, stem + ".mpf")
    with open(mpf, "w", encoding="latin-1", newline="") as fh:
        fh.write(program_text(job, ops, edit=edit_program, **kw))
    if not layout:
        return mpf, None
    dxf = os.path.join(folder, stem + ".dxf")
    text = "\r\n".join(layout_lines(job, ops, edit=edit_layout)) + "\r\n"
    with open(dxf, "w", encoding="latin-1", newline="") as fh:
        fh.write(edit_text(text) if edit_text else text)
    return mpf, dxf


# ---------------------------------------------------------------------------------------------------------------------
# the CNC programmer's dimensions, as his CAM draws them in a layout (Task 49)
# ---------------------------------------------------------------------------------------------------------------------
def arrow(tip, axis, long=4.0, wide=1.334, halves=False):
    """An arrowhead: its tip at `tip`, pointing along `axis` (a unit vector), `long` from its base to its tip; its base
    drawn as one line, or in two halves that meet at its middle."""
    ux, uy = axis
    m = (tip[0] - long * ux, tip[1] - long * uy)
    a, b = (m[0] - uy * wide / 2, m[1] + ux * wide / 2), (m[0] + uy * wide / 2, m[1] - ux * wide / 2)
    base = [("line", a, m, 0), ("line", m, b, 0)] if halves else [("line", a, b, 0)]
    return [("line", tip, a, 0), ("line", b, tip, 0)] + base


def dimension(p, q, number, text_at, ext=(6.0, 1.0), shaft=2.5, halves=False):
    """A dimension from `p` to `q`: an arrow at each end pointing out to its tip, a short shaft from each tip toward the
    other, an extension line across each tip (reaching ext[0] to one side and ext[1] to the other), and its number on
    the layer DIMENSIONS at `text_at`. Returns (lines, text) for Job.lines and Job.texts."""
    L = math.dist(p, q)
    u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
    n = (-u[1], u[0])
    lines = arrow(p, (-u[0], -u[1]), halves=halves) + arrow(q, u, halves=halves)
    lines += [("line", p, (p[0] + u[0] * shaft, p[1] + u[1] * shaft), 0), ("line", q, (q[0] - u[0] * shaft, q[1] - u[1] * shaft), 0)]
    for t in (p, q):
        lines.append(("line", (t[0] - n[0] * ext[0], t[1] - n[1] * ext[0]), (t[0] + n[0] * ext[1], t[1] + n[1] * ext[1]), 0))
    return lines, ("DIMENSIONS", 7, number, text_at[0], text_at[1], 4.0)


# ---------------------------------------------------------------------------------------------------------------------
# the CAM's edge marks (Task 65): a word written at the middle of an edge, inside the piece, towards the edge
# ---------------------------------------------------------------------------------------------------------------------
def edge_marks(pts, edges, text="Miter", inside=0.984, height=1.378):
    """The CAM's marks on the edges of an outline (corners `pts`, counter-clockwise; `edges`: the indexes of their first
    corners): each written at the middle of its edge, `inside` in from it, turned so that its letters stand up towards
    the edge and cross it. Returns the texts for Job.texts."""
    out = []
    n = len(pts)
    for i in edges:
        a, b = pts[i], pts[(i + 1) % n]
        u = unit(a, b)
        out_ = (u[1], -u[0])                         # out of a counter-clockwise outline, across this edge
        m = ((a[0] + b[0]) / 2 - out_[0] * inside, (a[1] + b[1]) / 2 - out_[1] * inside)
        out.append(("TEXTSLAYER", 40, text, m[0], m[1], height, math.degrees(math.atan2(-out_[0], out_[1])) % 360))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# words typed by hand, and the CAM's own drawing (.asd) (Task 73)
# ---------------------------------------------------------------------------------------------------------------------
def typed(word, x, y, quarter=0):
    """A word typed by hand, as the layout has it: its strokes, letters 1" high, its lower left corner at (x, y), turned by quarter
    turns to the left round that corner. A chain for Job.lines (on a piece layer) or `on_layer("TEXT", ...)`."""
    from cnc import writing
    out = []
    for a, b, sag in writing.WORDS[word]:
        a, b = (writing._turn(p, quarter) for p in (a, b))
        a, b = (x + a[0], y + a[1]), (x + b[0], y + b[1])
        if not sag:
            out.append(("line", a, b, 0))
            continue
        c = math.dist(a, b)                          # an arc over this chord that rises by `sag`: its centre lies r - sag off the chord
        r = (c * c / 4 + sag * sag) / (2 * sag)
        u = unit(a, b)
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        out.append(("arc", a, b, (m[0] - u[1] * (r - sag), m[1] + u[0] * (r - sag)), True))
    return out


def on_layer(layer, *chains, color=2):
    """An edit for `write(edit_text=...)`: these chains on a layer of their own: "TEXT", where the CAM puts the strokes of a word typed
    by hand, "MITER" and "WATERJETMITERLAYER", where it draws the edges it miters."""
    ents = "\r\n".join(ln for ch in chains for ln in _chain_ents(ch, layer, color))
    return lambda text: text.replace("  0\r\nENDSEC", ents + "\r\n  0\r\nENDSEC", 1)


def drawn_miter(a, b, thickness=1.25):
    """A mitered edge from a to b (the piece on its left) as the CAM draws it on the layer MITER: one line beside the edge where the
    blade comes out below, then nine lines of hatching between the two, each a little shorter."""
    u = unit(a, b)
    n, deep, L = (-u[1], u[0]), thickness * math.tan(math.radians(45.5)), math.dist(a, b)

    def line(off, short):
        return [("line", *((a[0] + u[0] * s + n[0] * off, a[1] + u[1] * s + n[1] * off) for s in (short, L - short)), 0)]
    return [line(deep, 0.0)] + [line(deep * k / 10, 0.2 * k) for k in range(1, 10)]


def asd_file(path, tools=(("TERMINATOR", 0.135, 7.4685),), texts=()):
    """A made-up .asd: for each (name, width, radius) a tool record as the CAM writes it (the name twice, 260 bytes apart; the width
    556 bytes after the first, the radius 564), and for each (text, box[, its insertion point, its angle]) a text's record: with no
    insertion point it is one typed by hand, at (0, 0) whatever its place."""
    import struct
    data = bytearray(b"\x01\x02" * 500)
    for name, width, radius in tools:
        rec = bytearray(600)
        nm = name.encode("ascii")
        rec[0:len(nm)] = nm
        rec[260:260 + len(nm)] = nm
        struct.pack_into("<f", rec, 556, width)
        struct.pack_into("<f", rec, 564, radius)
        data += b"\x00" * 8 + rec
    for text, box, *more in texts:
        ins, angle = (more + [(0.0, 0.0), 0.0][len(more):])[:2]
        four = struct.pack("<4d", *box)
        rec = bytearray(80) + four + bytearray(14)   # its letters start 46 bytes after its first box
        struct.pack_into("<2d", rec, 0, *ins)
        struct.pack_into("<d", rec, 48, angle)
        struct.pack_into("<i", rec, 122, len(text) + 1)
        data += rec + (text + "\0").encode("utf-16-le") + four + b"\0\0\0\0" + struct.pack("<i", 9) + "AStencil".encode("utf-16-le") + b"\0" * 40
    with open(path, "wb") as fh:
        fh.write(bytes(data))


# ---------------------------------------------------------------------------------------------------------------------
# the made-up jobs
# ---------------------------------------------------------------------------------------------------------------------
def scan(w, h):
    """A slab outline as a scanner gives it: many points, no round numbers. Its bottom edge is the straight line y = 0
    from 0 to w, so a test can lay a piece a known distance from it; the other edges bulge out a little."""
    return [(0.0, 0.0), (w / 2, 0.0), (w, 0.0), (w + 0.07, h / 3), (w + 0.03, 2 * h / 3), (w + 0.05, h + 0.02), (2 * w / 3, h + 0.11),
            (w / 3, h + 0.06), (-0.04, h + 0.03), (-0.09, 2 * h / 3), (-0.05, h / 3)]


def vanity(sink=True, splash=True, gap=1.0, at=(13.0, 8.0), slab=None, slab_kind="scan", jet_ends=False, name="made-up vanity"):
    """A 60" x 22" vanity top with a 17" x 12 1/2" sink (1 3/4" corners), 1/4" radius on its two front corners, and a
    4" splash strip above it, `gap` away, on a slab with nothing worth saving left over.
    jet_ends: the ends of the splash strip are cut by the waterjet, not the blade."""
    x, y = at
    top = Piece(rect(x, y, 60, 22), radius={0: 0.25, 1: 0.25}, cutouts=[Cutout(x + 21.5, y + 4.5, 17, 12.5, r=1.75)] if sink else [], part="Part1")
    pieces = [top] + ([Piece(rect(x, y + 22 + gap, 60, 4), jet_edges=(1, 3) if jet_ends else (), part="Part2")] if splash else [])
    return Job(name=name, slab=slab or scan(86, 40), slab_kind=slab_kind, pieces=pieces)


def backsplash(pierce=1.2, corner=0.25, name="made-up backsplash"):
    """A 100" x 18" backsplash with two outlets (2 1/2" x 4") and a 1" round hole: each cut by the waterjet alone, from
    a pierce inside its drop. One corner has a radius, so the waterjet frees the piece after its cut-outs are done
    (corner=0: all four corners square, and the blade frees the piece before the cut-outs are cut)."""
    piece = Piece(rect(10, 10, 100, 18), radius={0: corner} if corner else {},
                  cutouts=[Cutout(30, 16, 2.5, 4, pierce=pierce), Cutout(70, 16, 2.5, 4, pierce=pierce), Cutout(50, 18, 1.0, 1.0, round=True)])
    return Job(name=name, slab=scan(125, 40), pieces=[piece])


def kitchen_l(name="made-up kitchen L"):
    """An L-shaped top (96" x 60", 25 1/2" deep) with a 30" x 16" sink (1" corners), a 1/2" radius at its inside corner
    and a 1/4" radius at two of its outside corners. The slab left in the corner of the L (78" x 42") is saved: the
    blade cuts that would run into it stop early and the waterjet finishes them."""
    pts = [(8, 8), (104, 8), (104, 68), (78.5, 68), (78.5, 33.5), (8, 33.5)]
    piece = Piece(pts, radius={0: 0.25, 3: 0.25, 4: 0.5}, cutouts=[Cutout(30, 12.5, 30, 16, r=1.0)])
    return Job(name=name, slab=scan(112, 76), pieces=[piece], keep_clear=[rect(0.0, 33.7, 78.3, 42.4)])


def strips(gap=0.7, length=40.0, jet_edge=False, name="made-up strips"):
    """Two 6" strips side by side, `gap` apart along `length`. jet_edge: the second strip's facing edge is cut by the
    waterjet instead of the blade."""
    a = Piece(rect(20, 15, 6, length))
    b = Piece(rect(26 + gap, 15, 6, length), jet_edges=(3,) if jet_edge else ())
    return Job(name=name, slab=scan(48, 30 + length), pieces=[a, b])


def with_kept(label="For Layout Only", name="made-up layout with a kept shape"):
    """The vanity, and beside it a 40" x 20" shape that this program does not cut, with or without its label."""
    job = vanity(name=name, slab=scan(126, 40))
    job.pieces.append(Piece(rect(82, 4, 40, 20), cut=False, label=label))
    return job


def mitered(name="made-up mitered top"):
    """A 30" x 12" top whose front edge is cut as a 45.5 degree miter."""
    return Job(name=name, slab=scan(70, 50), pieces=[Piece(rect(20, 18, 30, 12), miter_edges=(0,))])


def remnant(name="made-up remnant"):
    """A remnant drawn by hand on the piece layers (86" x 37" from 0,0) with the vanity top on it."""
    return vanity(splash=False, at=(13.0, 7.5), slab=rect(0, 0, 86, 37), slab_kind="drawn", name=name)


def big_slab(name="made-up vanity on a big slab"):
    """The vanity low on a 140" x 80" slab: a left-over of far more than 36" x 23" above it. The ends of the splash
    strip are cut by the waterjet, so no blade slot runs into the left-over."""
    return vanity(at=(12.0, 6.0), slab=scan(140, 80), jet_ends=True, name=name)


def low_left_over(x=70.0, name="made-up tops under a low left-over"):
    """Task 74: two 27" deep tops side by side, the first one's right end at `x`, on a slab 57 1/2" high. The left-over above them is only 24"
    high and is saved (every blade cut stops before it), so a slot that runs 2 1/4" into it leaves no 23" there: what stays is the part
    beside the slot, half of the left-over with x = 70, nine tenths with x = 122."""
    return Job(name=name, slab=scan(140, 57.5), pieces=[Piece(rect(6, 6, x - 6, 27)), Piece(rect(x + 1, 6, 134 - x - 1, 27))],
               keep_clear=[rect(0.0, 33.25, 140.0, 24.25)])


def niches(gap=0.135, holes=4, name="made-up niches"):
    """Three niche pieces (Task 64): a 30 3/8" x 6 3/16" one (a 1/4" radius at one corner, so that the waterjet frees it
    after its holes) with `holes` round 1 3/8" holes in a row, each cut by the
    waterjet from a pierce in its middle, and two 4" deep ones side by side, `gap` apart (one blade's width: 0.135),
    whose facing edges the waterjet cuts, one run along each (a test takes one away: a strip of stone is left on the
    other piece's edge)."""
    row = Piece(rect(5, 20, 30.375, 6.1875), radius={0: 0.25}, cutouts=[Cutout(9 + 7 * k, 22.5, 1.375, 1.375, round=True) for k in range(holes)])
    left = Piece(rect(40, 10, 10.625, 4), jet_edges=(1,))
    right = Piece(rect(50.625 + gap, 10, 11.5625, 4), jet_edges=(3,))
    return Job(name=name, slab=scan(80, 34), pieces=[row, left, right])


def surround(words=("FPL Surround", "Layout Only"), name="made-up surround"):
    """Task 65: a 30" x 22" top, and left of it, half an inch away, a 40" x 30" fireplace surround (an opening of 24" x 18"
    in it) that this program does not cut, with the CNC programmer's words written in its opening. The top's front and
    back cuts stop short of the surround, as the small CAM plans them; a test runs one on."""
    top = Piece(rect(50, 6, 30, 22), part="Part2")
    kept = Piece(rect(9.5, 5.95, 40, 30), cutouts=[Cutout(17.5, 12, 24, 18)], cut=False)       # its front edge 0.05" below the top's
    job = Job(name=name, slab=scan(90, 44), pieces=[top, kept])
    job.texts = [("TEXTSLAYER", 40, w, 24.0 + 3.0 * k, 16.0, 0.7087, 90.0) for k, w in enumerate(words)]
    return job


def apron(wide=2.875, mitered=True, name="made-up mitered strip"):
    """Task 65: a strip `wide` deep and 47" long whose top edge is a miter (or, mitered=False, a plain blade cut), laid 3"
    from the slab's right edge. A test leaves its right end uncut and runs its two long cuts out to the slab's edge."""
    return Job(name=name, slab=scan(60, 30), pieces=[Piece(rect(10, 10, 47, wide), miter_edges=(2,) if mitered else ())])


JOBS = dict(vanity=vanity, backsplash=backsplash, kitchen_l=kitchen_l, strips=strips, with_kept=with_kept, mitered=mitered, remnant=remnant,
            big_slab=big_slab, niches=niches, surround=surround, apron=apron)
