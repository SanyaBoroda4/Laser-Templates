#!/usr/bin/env python3
"""Pictures of a template check for the shop's chat: one markup sheet per drawing, and close-ups only for real problems.

    python checker/markup.py <out_dir> [--email email.txt] <dxf> [<dxf> ...]

Markup sheet, one per drawing (markup-<n>.png, 26 x 15 in at 150 dpi = 3900 x 2250 px, white):
  - every piece in its finish colours, black linework thin, the templater's dimension labels in light grey, piece labels
  - a numbered marker (F1, F2 ...) for every CRITICAL, WARNING and CHECK, at the place it is about, coloured by level,
    with the same numbers as the chat post and the report
  - the overhang past the cabinet line on every polished edge: a green arrow from the edge to the cabinet line, a third
    of the way along, and the number boxed just past the line (a range when the line is not parallel); a green
    end inside a front's overhang (R1) is labelled as the end of the overhang; where the cabinet line drops or steps
    back along part of an edge, a small green "drops to 7/16"" at that stretch
  - a raised bar (R1r): "· raised bar" after its label, no "no cabinet line" on it, its knee wall outline labelled
    "knee wall 6""; black outlines that are not pieces (R0) drawn whole in light grey with their size
  - islands: every side in large type, an arrow from the edge to the cabinet line, the seating side marked
  - every sink cabinet: width and depth, with arrows; where the sink's outer size is known, the free space from the
    sink to each side panel, and in red any part of the sink past a panel line (R3f)
  - every cut-out and empty sink box: two small arrows, to the front edge and to the wall, with the setback (R3s);
    a red cut-out is labelled as the cooktop or, under 21", the drop-in sink cut-out, and a seam drawn across a top as a seam
  - an overhang over 8" as a large dimension from the cabinet line to the edge (R1b); the range opening as three
    arrows across it, with the standard range width it is for (R7); the installation gap written along each red edge with a wall line (R4); every splash's
    height written across it
  - polish where the wall ends (orange ring), stretches drawn black (purple), corners with no radius (red ring), and a
    small `R 1/4"` just off every corner drawn with a radius, outline and cut-outs alike (R6, 2026-12-10)
  - at a customer's sink, what the fit used: "1/8" reveal · 1" lip", or "lip not given" (R3f)
  - every piece label over its own piece: left-aligned, on two lines when the piece is narrower than it
  - on a fireplace job (R8): "flat 1 1/2"" on each flat (yellow) stretch and a tick where it turns into bevel (green);
    nothing about cabinet lines, no red rings
  - a title line, and on the right the findings list and a key

Detail sheet, one per email (detail.png), made only when there is something to see up close: a corner with no radius
where one is needed (R6 WARNING), a stretch drawn black (R5 or R0 CHECK), or a sink that does not fit or barely fits
between the cabinet panels (R3f CRITICAL or WARNING; for a drop-in sink, only a cut-out wider than the space). Up to 6 zoomed panels, each titled with its F number. Never for
corners that are fine (a radius, between walls, at an appliance edge).

Prints one JSON object: {"markups": [{"dxf", "png", "error"}], "detail": <path or null>, "panels": <n>}.
A drawing that fails is reported in its entry; the others are still drawn.
"""
from __future__ import annotations

import json
import math
import os
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch
from shapely.geometry import Point

import template_check as tc

W_IN, H_IN, DPI = 26, 15, 150
EDGE = {"green": "#139a13", "red": "#d42020", "yellow": "#c9a000", "black": "#2a2a2a", "blue": "#1f4fd1"}
OTHER = "#c000c0"                    # a colour outside the legend
SEV = {"CRITICAL": "#c00000", "WARNING": "#e07000", "CHECK": "#6a3fb5"}
OH = "#0b6b0b"                       # overhang numbers
SINK = "#1f4fd1"
POL = "#d97a00"                      # polish where the wall ends
BLK = "#7a00cc"                      # drawn black
SET = "#00838f"                      # setbacks (R3s): cut-out to the front edge and to the wall
RNG = "#8a6d00"                      # range opening (R7)
FLAT = "#8a6d00"                     # flat edge on a fireplace piece (R8); never on the same sheet as a range opening
GAP = "#555555"                      # installation gap (R4), written along the red edge
TEXT = "#222222"
DIM = "#a8a8a8"                      # the templater's dimension labels
LOOSE = "#8c8c8c"                    # black outlines that are not pieces (R0), drawn light grey
NOTE = "#444444"                     # radius notes at rounded corners (R6)
MAX_PANELS = 6
SAVE = dict(dpi=DPI, metadata={"Software": None})      # the same drawing gives the same file


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def numbered(res):
    """(number, finding) in report order: F1, F2 ... as in the post and the JSON."""
    return list(enumerate(tc.ordered_findings(res), 1))


def seg_xy(s):
    pts = s.points(0.05) if s.kind in ("ARC", "CIRCLE") else [s.p0, s.p1]
    return [q[0] for q in pts], [q[1] for q in pts]


def colour(name):
    return EDGE.get(name, OTHER)


def range_text(lo, hi):
    return tc.inch((lo + hi) / 2) if hi - lo <= tc.NOT_PARALLEL else f"{tc.inch(lo)}–{tc.inch(hi)}"


def inward(sd):
    return (-sd.normal[0], -sd.normal[1])


def extent(res):
    xs, ys = [], []
    for b in [p.bbox for p in res["pieces"]] + [o["poly"].bounds for o in res["data"].get("loose", [])]:
        xs += [b[0], b[2]]
        ys += [b[1], b[3]]
    if not xs:                                       # nothing closed: frame whatever is drawn
        for s in res["data"]["segs"]:
            if s.layer not in tc.ANNOTATION_LAYERS:
                xs += [s.p0[0], s.p1[0]]
                ys += [s.p0[1], s.p1[1]]
    if not xs:
        return 0.0, 1.0, 0.0, 1.0
    return min(xs), max(xs), min(ys), max(ys)


class Layout:
    """Keeps labels and markers apart. Every placed box (centre, width, height in drawing inches) is remembered;
    a new one moves outward in rings from where it wants to be until it overlaps nothing."""

    def __init__(self, ppu, bounds=None):
        self.ppu = ppu                               # points per drawing inch
        self.bounds = bounds                         # (x0, x1, y0, y1): a box must stay on the sheet
        self.boxes = []

    def size(self, text, fs, pad=0.35):
        lines = text.split("\n")
        return ((max(len(ln) for ln in lines) * 0.68 + 2 * pad) * fs / self.ppu,
                (len(lines) * 1.25 + 2 * pad) * fs / self.ppu)

    def free(self, x, y, w, h):
        if self.bounds is not None:
            x0, x1, y0, y1 = self.bounds
            if x - w / 2 < x0 or x + w / 2 > x1 or y - h / 2 < y0 or y + h / 2 > y1:
                return False
        return all(abs(x - bx) * 2 >= w + bw or abs(y - by) * 2 >= h + bh for bx, by, bw, bh in self.boxes)

    def add(self, x, y, w, h):
        self.boxes.append((x, y, w, h))

    def place(self, x, y, w, h, rings=30):
        step = max(h, w * 0.3) * 0.5
        for k in range(rings):
            for a in ([0] if k == 0 else range(0, 360, 20)):
                cx, cy = x + math.cos(math.radians(a)) * k * step, y + math.sin(math.radians(a)) * k * step
                if self.free(cx, cy, w, h):
                    self.add(cx, cy, w, h)
                    return cx, cy
        self.add(x, y, w, h)
        return x, y


def draw_template(ax, res, lw=2.4, thin=0.9, texts=True, fs=9.0, window=None):
    """The template as drawn: finish colours thick, black and blue linework thin, dimension labels light grey."""
    data = res["data"]

    def near(s):
        if window is None:
            return True
        x0, x1, y0, y1 = window
        return not (max(s.p0[0], s.p1[0]) < x0 or min(s.p0[0], s.p1[0]) > x1 or max(s.p0[1], s.p1[1]) < y0 or min(s.p0[1], s.p1[1]) > y1) \
            or s.kind in ("ARC", "CIRCLE")
    loose = {s.handle for o in data.get("loose", []) for s in o["segs"]}
    for s in data["segs"]:
        if s.layer in tc.ANNOTATION_LAYERS or not near(s):
            continue
        x, y = seg_xy(s)
        heavy = s.color in tc.OUTLINE_COLORS or s.color.startswith("colour#")
        if s.handle in loose:                        # a black outline that is not a piece (R0): light grey
            ax.plot(x, y, color=LOOSE, lw=thin * 1.4, zorder=2, solid_capstyle="round")
            continue
        ax.plot(x, y, color=colour(s.color), lw=lw if heavy else thin, zorder=3 if heavy else 2, solid_capstyle="round")
    out = []
    if texts:
        for t in data.get("texts", []):
            if window is not None and not (window[0] <= t["p"][0] <= window[1] and window[2] <= t["p"][1] <= window[3]):
                continue
            ax.text(t["p"][0], t["p"][1], t["text"], color=DIM, fontsize=fs, rotation=t.get("rot", 0) or 0,
                    ha="center", va="center", zorder=2, clip_on=True)
            out.append(t)
    return out


def beside(lay, at, direction, text, fs, gap_pt):
    """Where a label goes so that its near side sits gap_pt points from `at`, in `direction` (a unit vector)."""
    w, h = lay.size(text, fs)
    reach = abs(direction[0]) * w / 2 + abs(direction[1]) * h / 2 + gap_pt / lay.ppu
    return at[0] + direction[0] * reach, at[1] + direction[1] * reach


def label(ax, lay, x, y, text, color, fs, weight="bold", box=True, ec=None, z=7):
    """A text box placed where it overlaps nothing else; returns where it went."""
    w, h = lay.size(text, fs)
    px, py = lay.place(x, y, w, h)
    kw = dict(boxstyle="round,pad=0.25", fc="white", ec=ec or "none", lw=1.2, alpha=0.92) if box else None
    ax.text(px, py, text, color=color, fontsize=fs, weight=weight, ha="center", va="center", zorder=z, bbox=kw)
    return px, py


def piece_label(ax, lay, p, txt, fs):
    """The piece's label just above it, left-aligned to it, so it stays over its own piece (2026-12-10: a raised bar's
    long label had drifted over the knee wall beside it). Wider than the piece: on two lines, and centred over the piece
    when still too wide. When its spot is taken it moves up, then below the piece, never sideways."""
    b = p.bbox
    w, h = lay.size(txt, fs)
    if w > b[2] - b[0] and "  ·  " in txt:
        txt = txt.replace("  ·  ", "\n")
        w, h = lay.size(txt, fs)
    x = b[0] + w / 2 if w <= b[2] - b[0] else (b[0] + b[2]) / 2
    spots = [(x, b[3] + h / 2 + h * k / 2) for k in range(1, 9)] + [(x, b[1] - h / 2 - h * k / 2) for k in range(1, 9)]
    px, py = next((q for q in spots if lay.free(q[0], q[1], w, h)), spots[0])
    lay.add(px, py, w, h)
    ax.text(px, py, txt, color=TEXT, fontsize=fs, weight="bold", ha="center", va="center", zorder=7)
    return px, py


def radius_text(r):
    """'R 1/4"', to the nearest 1/16" (a radius under 1/32" is a square corner and gets none)."""
    return f"R {tc.inch(r) if round(r * 16) else tc.inch(r, 32)}"


def radius_notes(ax, lay, res):
    """R6 on the picture (the shop, 2026-12-10: "mark all radiues in every conrner where the it is not squared. SMall
    notes next to each corner"). `R 1/4"` just off every corner drawn with a radius, on the side away from the stone:
    outside the piece for an outline corner, inside the opening for a cut-out; fireplace pieces and big arcs too.
    Square corners get none: the rules accept them, or a red ring shows the radius is missing. Returns how many."""
    n = 0
    for c in res["corners"]:
        if c["square"] or c.get("arc") is None:
            continue
        s = c["arc"]
        out = tc.unit((s.mid[0] - s.center[0], s.mid[1] - s.center[1]))     # from the arc's centre through the arc
        away = out if c["stone"] == "outside" else (-out[0], -out[1])     # a concave corner's centre is off the stone
        txt = radius_text(c["r"])
        want = beside(lay, s.mid, away, txt, 9, 3)
        w, h = lay.size(txt, 9, pad=0.2)
        x, y = lay.place(*want, w, h)
        ax.text(x, y, txt, color=NOTE, fontsize=9, ha="center", va="center", zorder=7)
        if math.dist((x, y), want) > 1.0:                                 # moved more than about 1": a hairline to it
            ax.plot([x, s.mid[0]], [y, s.mid[1]], color=NOTE, lw=0.5, zorder=6)
        n += 1
    for p, segs, opening in curved_edges(res):                            # big arcs too: an arched top, a curved front
        groups = []
        for s in segs:                                                    # one note per circle, however it is split
            g = next((g for g in groups if math.dist(g[0].center, s.center) < 0.05 and abs(g[0].r - s.r) < 0.05), None)
            g.append(s) if g else groups.append([s])
        for g in groups:
            if sum(s.sweep for s in g) < CURVE_MIN_SWEEP:
                continue
            ctr, r = g[0].center, g[0].r                                  # the middle of the whole curve
            out = tc.unit((sum(s.sweep * (s.mid[0] - ctr[0]) for s in g), sum(s.sweep * (s.mid[1] - ctr[1]) for s in g)))
            mid = (ctr[0] + r * out[0], ctr[1] + r * out[1])
            probe = Point(mid[0] + 0.5 * out[0], mid[1] + 0.5 * out[1])
            stone = opening is None and p.poly.contains(probe) or opening is not None and not opening.contains(probe)
            away = (-out[0], -out[1]) if stone else out
            txt = radius_text(r)
            want = beside(lay, mid, away, txt, 9, 3)
            w, h = lay.size(txt, 9, pad=0.2)
            x, y = lay.place(*want, w, h)
            ax.text(x, y, txt, color=NOTE, fontsize=9, ha="center", va="center", zorder=7)
            if math.dist((x, y), want) > 1.0:
                ax.plot([x, mid[0]], [y, mid[1]], color=NOTE, lw=0.5, zorder=6)
            n += 1
    return n


CURVE_MIN_SWEEP = 15.0               # deg, a curve bigger than a corner radius gets a note when it turns this much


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


def sink_used(fit):
    """What R3f used for a customer's sink, written on the picture (2026-12-10): '1/8" reveal · 1" lip', with "lip not
    given" when the agent asks for it, or "sink outline as drawn"."""
    if fit["how"] == "outline":
        return "sink outline as drawn"
    rev = fit.get("reveal") or fit.get("over") or tc.REVEAL          # the usual 1/8" when no sink line is drawn
    return f"{tc.inch(rev)} reveal · " + (f"{tc.inch(fit['lip'])} lip" if fit.get("lip") else "lip not given")


def draw_sink_fit(ax, lay, fit, fs, space=False):
    """R3f at the sink, in the cabinet box's own frame: an arrow from each side panel to the sink's outer edge with the
    free space, or a red band where the sink runs past the panel line. A rim worked out from the lip (not drawn) is
    shown dashed. With space=True, also the space between the panels, in front of the box."""
    fr = fit["_frame"]
    rt, n_in = fr["rt"], fr["n_in"]

    def P(s, t):
        return (rt[0] * s + n_in[0] * t, rt[1] * s + n_in[1] * t)
    s0, s1, o0, o1, tm = fr["s0"], fr["s1"], fr["o0"], fr["o1"], fr["tm"]
    if fit["how"] != "outline":
        rim = [P(s0, o0), P(s1, o0), P(s1, o1), P(s0, o1), P(s0, o0)]
        ax.plot([q[0] for q in rim], [q[1] for q in rim], color=SINK, lw=1.4, ls=(0, (4, 3)), zorder=5)
    for name, panel, edge, free, out in (("left", fr["sL"], s0, fit["left"], -1), ("right", fr["sR"], s1, fit["right"], 1)):
        if free < -1 / 64:                                       # the sink runs past the panel line: red band
            a, b = sorted((panel, edge))
            band = [P(a, o0), P(b, o0), P(b, o1), P(a, o1)]
            ax.fill([q[0] for q in band], [q[1] for q in band], color=SEV["CRITICAL"], alpha=0.55, zorder=7, lw=0)
            txt = f"sink {tc.inch(-free, 32)}\npast the {name} panel"
            at, col = P(b if out > 0 else a, tm), SEV["CRITICAL"]
        else:
            ax.add_patch(FancyArrowPatch(P(panel, tm), P(edge, tm), arrowstyle="<|-|>", mutation_scale=10, color=SINK, lw=1.6,
                                         zorder=8, shrinkA=0, shrinkB=0))
            txt = f"{tc.inch(max(free, 0), 32)} free"
            at, col = P((panel + edge) / 2, tm), SINK
        tx, ty = label(ax, lay, *beside(lay, at, (rt[0] * out, rt[1] * out), txt, fs, 8), txt, col, fs, ec=col, z=9)
        ax.add_patch(FancyArrowPatch((tx, ty), at, arrowstyle="-", color=col, lw=1.2, zorder=6, shrinkA=0, shrinkB=2))
    if space:
        t = min(fr["n0"], o0) - 0.15 * (fr["n1"] - fr["n0"])
        ax.add_patch(FancyArrowPatch(P(fr["sL"], t), P(fr["sR"], t), arrowstyle="<|-|>", mutation_scale=12, color=SINK, lw=1.8,
                                     zorder=8, shrinkA=0, shrinkB=0))
        txt = f"{tc.inch(fit['space'], 32)} between the panels · sink {tc.inch(fit['sink'], 32)}"
        label(ax, lay, *beside(lay, P((fr["sL"] + fr["sR"]) / 2, t), (-n_in[0], -n_in[1]), txt, fs, 6), txt, SINK, fs, ec=SINK, z=9)


# ----------------------------------------------------------------------------
# the markup sheet
# ----------------------------------------------------------------------------
def markup_sheet(res, out_png):
    data, job = res["data"], res["job"]
    nf = numbered(res)
    marked = [(i, f) for i, f in nf if f.severity in SEV]
    minx, maxx, miny, maxy = extent(res)
    span = max(maxx - minx, maxy - miny, 1.0)
    pad = 0.09 * span

    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    ax = fig.add_axes([0.01, 0.03, 0.70, 0.86])
    side = fig.add_axes([0.725, 0.03, 0.265, 0.86])
    side.axis("off")
    ax.axis("off")
    scale =min(0.70 * W_IN / (maxx - minx + 2 * pad), 0.86 * H_IN / (maxy - miny + 2 * pad))   # inches of paper per drawing inch
    # with equal aspect the axes show more than the limits along one direction: that is all room for labels
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    hw, hh = 0.70 * W_IN / scale / 2, 0.86 * H_IN / scale / 2
    lay = Layout(72 * scale, bounds=(cx - hw, cx + hw, cy - hh, cy + hh))
    ax.set_xlim(cx - hw, cx + hw)                    # exactly the axes' shape, so equal aspect changes nothing
    ax.set_ylim(cy - hh, cy + hh)
    ax.set_aspect("equal")
    unit = 1 / (72 * scale)                          # drawing inches per point

    for t in draw_template(ax, res):                 # the templater's labels are obstacles too
        w, h = lay.size(t["text"], 9, pad=0.1)
        lay.add(t["p"][0], t["p"][1], w, h)
    for r in res["returns"]:                         # so are the rings, and the spots the markers point at
        lay.add(r["point"][0], r["point"][1], 40 * unit, 40 * unit)
    for c in res["corners"]:
        if c["verdict"] == "flag":
            lay.add(c["at"][0], c["at"][1], 52 * unit, 52 * unit)
    for _, f in marked:
        if f.at is not None:
            lay.add(f.at[0], f.at[1], 12 * unit, 12 * unit)

    # piece labels, and the black outlines that are not pieces (R0): their size, or "knee wall 6"" (R1r)
    barred = {id(b["_piece"]) for b in res.get("bars", [])}
    for p in res["pieces"]:
        txt = p.label + ("  ·  raised bar" if id(p) in barred else "  ·  island" if tc.is_island(p) else "")
        piece_label(ax, lay, p, txt, 15)
    radii = radius_notes(ax, lay, res)               # early, so each stays next to its corner
    for o in data.get("loose", []):
        c = o["poly"].representative_point()
        txt = f"knee wall {tc.inch(o['short'])}" if o["what"] and "knee wall" in o["what"] else tc.outline_text(o).replace(", not a plain rectangle", "")
        label(ax, lay, c.x, c.y, txt, LOOSE, 12, box=False)

    # sink cabinets: width and depth, with arrows
    for cab in tc.sink_cabinets(res["survey"]):
        r = cab["_row"]
        poly, front = r["cabinet"]["poly"], r["box"]["front"]
        u, n = front.direction, inward(front)
        pts = list(poly.exterior.coords)[:-1]
        if len(pts) != 4:
            pts = list(poly.minimum_rotated_rectangle.exterior.coords)[:-1]
        along = sorted(tc.dot(q, u) for q in pts)
        across = sorted(tc.dot(q, n) for q in pts)

        def P(a, b):
            return (u[0] * a + n[0] * b, u[1] * a + n[1] * b)
        u0, u1, n0, n1 = along[0], along[-1], across[0], across[-1]
        yb = n1 - 0.15 * (n1 - n0)
        xb = u0 + 0.12 * (u1 - u0)
        for a, b in ((P(u0, yb), P(u1, yb)), (P(xb, n0), P(xb, n1))):
            ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<|-|>", mutation_scale=16, color=SINK, lw=2.0, zorder=8, shrinkA=0, shrinkB=0))
        width = cab["short"].split(" wide")[0]
        txt = f"sink cabinet\n{width} wide × {tc.inch(cab['depth'])} deep"
        c = poly.centroid
        label(ax, lay, *beside(lay, P(u1, tc.dot((c.x, c.y), n)), u, txt, 14, 10), txt, SINK, 14, ec=SINK, z=9)
    for r in res["survey"]:
        if r.get("fit") and r["fit"]["sink"] is not None and (r["fit"]["how"] != "drop-in" or r["fit"]["level"]):
            draw_sink_fit(ax, lay, r["fit"], 13)
        if r.get("fit") and r.get("sink") and r["sink"]["source"] == "drawn":     # a customer's sink: what was used (R3f)
            fr = r["fit"]["_frame"]
            c = (fr["rt"][0] * (fr["c0"] + fr["c1"]) / 2 + fr["n_in"][0] * fr["tm"],
                 fr["rt"][1] * (fr["c0"] + fr["c1"]) / 2 + fr["n_in"][1] * fr["tm"])
            label(ax, lay, c[0], c[1], sink_used(r["fit"]), SINK, 12, box=False)

    # setbacks (R3s): an arrow from each cut-out to the front edge and to the wall, with the distance
    for r in res.get("setbacks", []):
        for v in (r["front"], r["back"]):
            q, h = v["arrow"]
            ax.add_patch(FancyArrowPatch(q, h, arrowstyle="<|-|>", mutation_scale=9, color=SET, lw=1.4, zorder=8, shrinkA=0, shrinkB=0))
            txt = tc.setback_short(v)
            d = tc.unit((q[0] - h[0], q[1] - h[1]))
            side_ = (-d[1], d[0])                    # the label beside the arrow, not on it
            mid = ((q[0] + h[0]) / 2, (q[1] + h[1]) / 2)
            label(ax, lay, *beside(lay, mid, side_, txt, 11, 5), txt, SET, 11)
    for p in res["pieces"]:
        for lp in p.inner_loops:
            if lp["kind"] in tc.RED_CUTOUTS:
                c = lp["poly"].centroid
                txt = "cooktop" if lp["kind"] == "cooktop" else "drop-in sink cut-out"
                label(ax, lay, c.x, c.y, txt, EDGE["red"], 13, box=False)
    for sm in res.get("seams", []):
        s0 = sm["seg"]
        label(ax, lay, *beside(lay, s0.mid, tc.unit((-(s0.p1[1] - s0.p0[1]), s0.p1[0] - s0.p0[0])), "seam", 12, 6), "seam", EDGE["red"], 12)

    # overhang past the cabinet line on every polished edge; islands in large type with an arrow; over 8" as a dimension
    bigs = {id(b["side"]): b for b in res.get("bigs", [])}
    for r in res["rows"]:
        p, sd = r["piece"], r["side"]
        m, n = sd.middle, inward(sd)
        if id(sd) in bigs:
            b = bigs[id(sd)]
            ax.add_patch(FancyArrowPatch(m, (m[0] + n[0] * b["mean"], m[1] + n[1] * b["mean"]), arrowstyle="<|-|>", mutation_scale=22,
                                         color=OH, lw=2.6, zorder=8, shrinkA=0, shrinkB=0))
            txt = f"{b['short']} overhang"
            at = (m[0] + n[0] * b["mean"] / 2, m[1] + n[1] * b["mean"] / 2)
            label(ax, lay, *beside(lay, at, (sd.direction[0], sd.direction[1]), txt, 17, 8), txt, OH, 17, ec=OH, z=9)
            continue
        if r.get("verdict") == "overhang end":               # the end of a front's overhang (R1): fine
            txt = "end of overhang"
            label(ax, lay, *beside(lay, m, n, txt, 12, 8), txt, OH, 12)
            continue
        for st in r.get("steps", []):                        # the cabinet line drops (or steps back) along part of it
            txt = f"{'drops' if st['drops'] else 'steps back'} to {tc.inch(st['mean'])}"
            label(ax, lay, *beside(lay, st["at"], n, txt, 11, 6), txt, OH, 11)
        if r.get("verdict") == "raised bar" and (r["cab"] is None or r["cab_cover"] < 0.5):
            continue                                         # a raised bar needs no cabinet line (R1r)
        if r["cab"] is None or r["cab_cover"] < 0.5:
            label(ax, lay, *beside(lay, m, n, "no cabinet line", 13, 8), "no cabinet line", SEV["CRITICAL"], 13)
            continue
        lo, hi = r["cab"][1], r["cab"][2]
        txt = range_text(lo, hi)
        if tc.is_island(p):
            mid = (lo + hi) / 2
            ln = sd.line
            q = ln.interpolate(0.3 * ln.length).coords[0]
            ax.add_patch(FancyArrowPatch(q, (q[0] + n[0] * mid, q[1] + n[1] * mid), arrowstyle="<|-|>", mutation_scale=20,
                                         color=OH, lw=2.4, zorder=6, shrinkA=0, shrinkB=0))
            big = f"{tc.sheet_side(sd)}  {txt}" + ("\nseating side" if mid >= tc.SEATING_MIN else "") \
                  + ("" if hi - lo <= tc.NOT_PARALLEL else "\nline not parallel")
            if mid >= tc.SEATING_MIN:               # in the seating overhang itself
                spot = (m[0] + n[0] * mid / 2, m[1] + n[1] * mid / 2)
            else:                                   # just inside the cabinet line
                spot = beside(lay, (m[0] + n[0] * mid, m[1] + n[1] * mid), n, big, 18, 10)
            label(ax, lay, *spot, big, OH, 18, ec=OH)
        else:                                       # an arrow from the edge to the cabinet line, the number boxed beside it
            mid = (lo + hi) / 2
            ln = sd.line
            w, h = lay.size(txt, 14)
            spots = []                              # a third of the way along; the other third or the middle if taken
            for k in (1 / 3, 2 / 3, 1 / 2):
                q = ln.interpolate(k * ln.length).coords[0]
                tip = (q[0] + n[0] * mid, q[1] + n[1] * mid)
                spots.append((q, tip, beside(lay, tip, n, txt, 14, 4)))     # just past the cabinet line, off it
            q, tip, at = next((x for x in spots if lay.free(*x[2], w, h)), spots[0])
            ax.add_patch(FancyArrowPatch(q, tip, arrowstyle="<|-|>", mutation_scale=8, color=OH, lw=1.6, zorder=6,
                                         shrinkA=0, shrinkB=0))
            label(ax, lay, *at, txt, OH, 14, ec=OH)

    # the installation gap along each red edge with a wall line (R4), written just outside it
    for g in res.get("gaps", []):
        if not g.get("gap") or g["cover"] < 0.9:
            continue
        sd = g["side"]
        txt = f"{tc.inch(g['fine'])} gap" if g.get("fine") else f"{g['gap'][1]:.3f} gap"
        ang = math.degrees(math.atan2(sd.direction[1], sd.direction[0]))
        ang = ang - 180 if ang > 90 else ang + 180 if ang <= -90 else ang
        w, h = lay.size(txt, 11)
        if abs(ang) > 45:
            w, h = h, w
        x, y = lay.place(*beside(lay, sd.middle, sd.normal, txt, 11, 10), w, h)
        ax.text(x, y, txt, color=GAP if g.get("fine") else SEV["WARNING"], fontsize=11, weight="bold", rotation=ang,
                ha="center", va="center", zorder=7)

    # range opening (R7): three arrows across it with their lengths
    for r in res.get("ranges", []):
        for (q, h), v in zip(r["arrows"], r["values"]):
            ax.add_patch(FancyArrowPatch(q, h, arrowstyle="<|-|>", mutation_scale=14, color=RNG, lw=2.0, zorder=8, shrinkA=0, shrinkB=0))
            mid = ((q[0] + h[0]) / 2, (q[1] + h[1]) / 2)
            label(ax, lay, mid[0], mid[1], tc.inch(v), RNG, 14, ec=RNG, z=9)
        a = r["arrows"][1]
        txt = f"range opening · a {r['width']}\" range" + (" · too narrow" if r["narrow"] else "")
        label(ax, lay, *beside(lay, ((a[0][0] + a[1][0]) / 2, (a[0][1] + a[1][1]) / 2), r["sides"][0].direction, txt, 13, 40),
              txt, RNG, 13, box=False)

    # every splash's height, written across it
    for x in res.get("splashes", []):
        sp = x["piece"]
        short = min(sp.sides, key=lambda sd: sd.length)
        v = inward(short)
        off = min(0.12 * x["length"], 6.0)
        q0 = (short.p0[0] + v[0] * off, short.p0[1] + v[1] * off)
        q1 = (short.p1[0] + v[0] * off, short.p1[1] + v[1] * off)
        ax.add_patch(FancyArrowPatch(q0, q1, arrowstyle="<|-|>", mutation_scale=9, color=TEXT, lw=1.2, zorder=8, shrinkA=0, shrinkB=0))
        mid = ((q0[0] + q1[0]) / 2, (q0[1] + q1[1]) / 2)
        txt = tc.inch(x["height"])
        label(ax, lay, *beside(lay, mid, v, txt, 12, 4), txt, TEXT, 12, box=False)

    # fireplace pieces (R8): the length of every flat (yellow) stretch, and a tick where it turns into bevel (green)
    for fe in res.get("fireplace", []):
        for f in fe["flats"]:
            sd = f["side"]
            txt = f"flat {tc.inch(f['length'])}"
            label(ax, lay, *beside(lay, sd.middle, sd.normal, txt, 13, 8), txt, FLAT, 13, ec=FLAT, z=9)
            for x in f["into"]:
                q, nrm = x["point"], sd.normal
                ax.plot([q[0] - nrm[0] * 14 * unit, q[0] + nrm[0] * 14 * unit], [q[1] - nrm[1] * 14 * unit, q[1] + nrm[1] * 14 * unit],
                        color=TEXT, lw=3.0, zorder=8, solid_capstyle="butt")

    # stretches drawn black (not those between two green edges, read as green), polish where the wall ends, corners
    greened = {id(path) for path in data.get("greened", [])}
    for path in data.get("bridged", []):
        if id(path) in greened:
            continue
        for s in path:
            x, y = seg_xy(s)
            ax.plot(x, y, color=BLK, lw=10, alpha=0.35, zorder=4, solid_capstyle="round")
    piece_of = {p.label: p for p in res["pieces"]}
    for r in res["returns"]:
        q, col = r["point"], (BLK if r["black"] else POL)
        ax.add_patch(Circle(q, 16 * unit, fc="none", ec=col, lw=3, zorder=8))
        txt = tc.return_short(r) if r["black"] else "polish " + tc.return_short(r).replace(", corner", ",\ncorner")
        p = piece_of.get(r["piece"])
        c = p.poly.centroid if p is not None else Point(q)
        v = tc.unit((q[0] - c.x, q[1] - c.y))
        tx, ty = label(ax, lay, q[0] + v[0] * 70 * unit, q[1] + v[1] * 70 * unit, txt, col, 14, ec=col)
        ax.add_patch(FancyArrowPatch((tx, ty), q, arrowstyle="-", color=col, lw=1.5, zorder=6, shrinkA=0, shrinkB=16))
    for c in res["corners"]:
        if c["verdict"] == "flag":
            ax.add_patch(Circle(c["at"], 22 * unit, fc="none", ec=SEV["CRITICAL"], lw=3.2, zorder=8))

    # numbered markers, away from the piece, with a leader to the spot
    for i, f in marked:
        if f.at is None:
            continue
        a = f.at
        p = piece_of.get(f.piece)
        c = p.poly.centroid if p is not None else Point((minx + maxx) / 2, (miny + maxy) / 2)
        base = math.atan2(a[1] - c.y, a[0] - c.x) if math.dist(a, (c.x, c.y)) > 1e-6 else math.pi / 2
        txt = f"F{i}"
        w, h = lay.size(txt, 16, pad=0.6)
        spot = None
        for outside in (True, False):               # off the stone if there is room, else anywhere free
            for dist_pt in (55, 85, 120, 165, 220, 280):
                for da in (0, 25, -25, 50, -50, 80, -80, 115, -115, 150, -150, 180):
                    ang = base + math.radians(da)
                    x, y = a[0] + math.cos(ang) * dist_pt * unit, a[1] + math.sin(ang) * dist_pt * unit
                    if lay.free(x, y, w, h) and (not outside or not any(q.poly.buffer(w / 2).contains(Point(x, y)) for q in res["pieces"])):
                        spot = (x, y)
                        break
                if spot:
                    break
            if spot:
                break
        if spot is None:
            spot = lay.place(a[0] + math.cos(base) * 60 * unit, a[1] + math.sin(base) * 60 * unit, w, h)
        else:
            lay.add(spot[0], spot[1], w, h)
        col = SEV[f.severity]
        ax.add_patch(FancyArrowPatch(spot, a, arrowstyle="-|>", mutation_scale=12, color=col, lw=1.8, zorder=9, shrinkA=15, shrinkB=1))
        ax.text(spot[0], spot[1], txt, fontsize=16, weight="bold", color="white", ha="center", va="center", zorder=11,
                bbox=dict(boxstyle="circle,pad=0.32", fc=col, ec="white", lw=1.5))

    # title
    counts = {s: sum(1 for _, f in nf if f.severity == s) for s in SEV}
    fireplace = job["type"] == "fireplace"
    jt = tc.type_text(job) or "not known"
    fig.text(0.01, 0.962, f"{job['name']}  —  template check {tc.VERSION}", fontsize=24, weight="bold", va="center", color=TEXT)
    fig.text(0.01, 0.927, f"type: {jt}   ·   {counts['CRITICAL']} critical   ·   {counts['WARNING']} warnings   ·   "
             f"{counts['CHECK']} checks   ·   "
             + ("yellow = flat edge, green = bevel" if fireplace else "green numbers = overhang past the cabinet line"),
             fontsize=15, va="center", color="#333")

    findings_panel(side, marked, fireplace, bool(res.get("bars")), radii > 0)
    fig.savefig(out_png, **SAVE)
    plt.close(fig)


def findings_panel(side, marked, fireplace=False, bars=False, radii=False):
    """The numbered findings, then the key; smaller type when there are many, and a cut-off line if still too many.
    A fireplace job has its own key: no cabinet lines, sinks, ranges, installation gap or corner rings there (R8).
    With a raised bar on the drawing (R1r) the key says what its green numbers are."""
    key = [(OH, "overhang past the cabinet line (over 8\": large dimension)")] + \
          ([(OH, "raised bar: overhang past the knee wall")] if bars else []) + [
           (SINK, "sink cabinet: width × depth; sink: free space to each panel"),
           (SET, "setback: cut-out to the front edge and to the wall"), (RNG, "range opening, at the back, middle and front"),
           (GAP, "installation gap, along the red edge"),
           (POL, "polish where the wall ends"), (BLK, "drawn black: polished or not?"),
           (SEV["CRITICAL"], "red ring: corner with no radius; red band: sink past a panel")]
    if fireplace:
        key = [(FLAT, "flat edge (yellow): its length; tick: where the bevel (green) starts"),
               (POL, "polish where the wall ends"), (BLK, "drawn black: polished or not?")]
    if radii:
        key.append((NOTE, 'R 1/4" = corner radius'))
    for fs, wrap in ((12.5, 50), (11, 58), (9.5, 66)):
        rows = [textwrap.fill(f.title if f.piece in ("job", "drawing") else f"{f.piece}: {f.title}", wrap) for _, f in marked]
        need = sum(r.count("\n") + 1 for r in rows) * fs * 1.32 + len(rows) * fs * 0.5
        if need <= (0.86 * H_IN * 72) * 0.72:
            break
    line = fs * 1.32 / (0.86 * H_IN * 72)                       # one text line, in panel fractions
    y = 1.0
    side.text(0, y, "Findings", fontsize=18, weight="bold", va="top", color=TEXT)
    y -= 0.045
    room = 0.33                                                # keep the key
    for k, ((i, f), body) in enumerate(zip(marked, rows)):
        h = (body.count("\n") + 1) * line + 0.5 * fs / (0.86 * H_IN * 72)
        if y - h < room:
            side.text(0, y, f"… and {len(marked) - k} more in the full report", fontsize=fs, va="top", color="#555")
            y -= 1.5 * line
            break
        side.text(0, y, f"F{i}", fontsize=fs, weight="bold", color="white", va="top",
                  bbox=dict(boxstyle="round,pad=0.25", fc=SEV[f.severity], ec="none"))
        side.text(0.1, y, body, fontsize=fs, va="top", color=TEXT)
        y -= h
    if not marked:
        side.text(0, y, "Nothing to fix: no critical, warning or check.", fontsize=13, va="top", color="#333")
        y -= 0.04
    y = min(y - 0.02, room)
    side.text(0, y, "On the drawing", fontsize=15, weight="bold", va="top", color=TEXT)
    y -= 0.036
    for col, txt in key:
        side.text(0, y, "■", color=col, fontsize=15, va="top")
        side.text(0.07, y, txt, fontsize=12, va="top", color=TEXT)
        y -= 0.032
    side.set_xlim(0, 1)
    side.set_ylim(0, 1)


# ----------------------------------------------------------------------------
# the detail sheet
# ----------------------------------------------------------------------------
def detail_items(res):
    """What deserves a close-up: corners with no radius where one is needed, and stretches drawn black."""
    out = []
    for i, f in numbered(res):
        if f.at is None:
            continue
        if f.rule == "R6" and f.severity == "WARNING":
            out.append(dict(n=i, finding=f, kind="corner"))
        elif f.severity == "CHECK" and (f.rule == "R5" or (f.rule == "R0" and "no finish colour" in f.title)):
            out.append(dict(n=i, finding=f, kind="black"))
        elif f.rule == "R3" and f.severity in ("CRITICAL", "WARNING") and f.title.startswith("sink "):
            fit = next((r["fit"] for r in res["survey"] if r.get("fit") and r["fit"]["sink"] is not None
                        and r["fit"]["level"] == f.severity and math.dist(r["fit"]["at"], f.at) < 1e-6), None)
            if fit is not None:
                out.append(dict(n=i, finding=f, kind="sink", fit=fit))
    return out


def _window(res, item):
    a = item["finding"].at
    half = 7.0
    if item["kind"] == "sink":                       # the whole sink cabinet, with room round it
        fr = item["fit"]["_frame"]
        half = max(fr["sR"] - fr["sL"], fr["s1"] - fr["s0"], fr["o1"] - fr["o0"]) / 2 + 8
    if item["kind"] == "black":
        pts = [q for path in res["data"].get("bridged", []) for s in path for q in s.points(0.1)]
        near = [q for q in pts if math.dist(q, a) < 15]
        if near:
            ext = max(math.dist(q, a) for q in near)
            half = max(half, ext + 4)
    return a[0] - half, a[0] + half, a[1] - half, a[1] + half


def detail_sheet(entries, out_png):
    """entries: [(label or None, res, item)] in report order. Up to MAX_PANELS zoomed panels on one sheet; stretches
    drawn black get a panel first (there are few, and each is a question), then corners, shown in report order."""
    total = len(entries)
    pick = sorted(range(total), key=lambda k: (entries[k][2]["kind"] not in ("black", "sink"), k))[:MAX_PANELS]
    entries = [entries[k] for k in sorted(pick)]
    cols = min(3, len(entries))
    rows = math.ceil(len(entries) / cols)
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    fig.text(0.01, 0.965, "Close-ups: only what needs a look", fontsize=24, weight="bold", va="center", color=TEXT)
    more = f"   {len(entries)} of {total} shown; all are on the markup and in the report." if total > len(entries) else ""
    fig.text(0.01, 0.93, "Red ring: a corner with no radius where one is needed.   Purple: drawn black, polished or not?   "
             "Red band: sink past a panel line.   F numbers as in the post and on the markup." + more,
             fontsize=15, va="center", color="#333")
    gw, gh = 0.98 / cols, 0.86 / rows
    for k, (name, res, item) in enumerate(entries):
        r_, c_ = divmod(k, cols)
        ax = fig.add_axes([0.01 + c_ * gw + 0.01, 0.03 + (rows - 1 - r_) * gh + 0.01, gw - 0.02, gh - 0.07])
        x0, x1, y0, y1 = _window(res, item)
        draw_template(ax, res, lw=4.5, thin=1.6, fs=11, window=(x0 - 2, x1 + 2, y0 - 2, y1 + 2))
        f, a = item["finding"], item["finding"].at
        if item["kind"] == "corner":
            ax.add_patch(Circle(a, (x1 - x0) * 0.08, fc="none", ec=SEV["CRITICAL"], lw=3.5, zorder=8))
            c = next((c for c in res["corners"] if c["verdict"] == "flag" and math.dist(c["at"], a) < 1e-6), None)
            if c is not None:
                ax.text(a[0], a[1] - (y1 - y0) * 0.16, f"{c['angle']:.1f}°, no radius\n{c['colors'][0]} / {c['colors'][1]}",
                        color=SEV["CRITICAL"], fontsize=15, weight="bold", ha="center", va="top", zorder=9,
                        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=SEV["CRITICAL"], lw=1.2))
        elif item["kind"] == "sink":
            w_pt = min((gw - 0.02) * W_IN, (gh - 0.07) * H_IN) * 72    # a square window: the shorter side sets the scale
            draw_sink_fit(ax, Layout(w_pt / (x1 - x0), bounds=(x0, x1, y0, y1)), item["fit"], 14, space=True)
        else:
            greened = {id(path) for path in res["data"].get("greened", [])}
            for path in res["data"].get("bridged", []):
                if id(path) in greened:
                    continue
                for s in path:
                    x, y = seg_xy(s)
                    ax.plot(x, y, color=BLK, lw=14, alpha=0.35, zorder=4, solid_capstyle="round")
            ret = next((r for r in res["returns"] if r["black"] and math.dist(r["point"], a) < 1e-6), None)
            txt = f"drawn black\n{tc.inch(ret['depth'])} if polished" if ret and ret["depth"] is not None else "drawn black"
            ax.text(a[0], a[1] - (y1 - y0) * 0.18, txt, color=BLK, fontsize=15, weight="bold", ha="center", va="top", zorder=9,
                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=BLK, lw=1.2))
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        for spn in ax.spines.values():
            spn.set_color("#bbbbbb")
        title = f"F{item['n']}  ·  {f.piece}: {f.title}" if f.piece not in ("job", "drawing") else f"F{item['n']}  ·  {f.title}"
        if name:
            title = f"{name}  ·  " + title
        ax.set_title(textwrap.fill(title, 62), fontsize=15, weight="bold", color=SEV[f.severity], loc="left")
    fig.savefig(out_png, **SAVE)
    plt.close(fig)


# ----------------------------------------------------------------------------
def main(argv):
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    out_dir, rest = argv[0], argv[1:]
    subject = email = None
    if rest[:1] == ["--email"]:
        subject, email = tc.read_email(rest[1])          # the first line may be the subject (the service writes it)
        rest = rest[2:]
    os.makedirs(out_dir, exist_ok=True)
    result, panels = dict(markups=[], detail=None, panels=0), []
    for k, dxf in enumerate(rest):
        png = os.path.join(out_dir, f"markup-{k}.png")
        try:
            res = tc.run(dxf, email, subject)
            markup_sheet(res, png)
            name = (res["job"]["area"] or res["job"]["name"]) if len(rest) > 1 else None
            panels += [(name, res, it) for it in detail_items(res)]
            result["markups"].append(dict(dxf=dxf, png=png, error=None))
        except Exception as exc:                     # one bad drawing does not stop the others
            plt.close("all")
            result["markups"].append(dict(dxf=dxf, png=None, error=f"{type(exc).__name__}: {str(exc)[:200]}"))
    if panels:
        path = os.path.join(out_dir, "detail.png")
        try:
            detail_sheet(panels, path)
            result.update(detail=path, panels=min(len(panels), MAX_PANELS))
        except Exception as exc:
            plt.close("all")
            result["detail_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
