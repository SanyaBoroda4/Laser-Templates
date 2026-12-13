"""The sheet of a CNC check: one picture per program.

    the slab, the pieces with their letters and sizes, the cut-outs
    every blade cut in blue, with its slot on the top face in a lighter blue past both ends of the cut
    every waterjet run in red, the pierces as dots
    each step with its number, in machine order
    a mark with its label (F1, F2 ...) at every CRITICAL, WARNING and CHECK that is about a place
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
from matplotlib.patches import Circle
from matplotlib.patches import Polygon as Patch
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points

import markup as mk                                  # the template sheets: Layout, put, f_marker, text_clashes, cut_count

from cnc.report import step_counts
from cnc.words import clean, inch, size

W_IN, H_IN, DPI = mk.W_IN, mk.H_IN, mk.DPI
SEV = mk.SEV
BLADE, SLOT, MITER, JET = "#1668c7", "#9cc7f0", "#1a2f9c", "#d62f2f"
PIECE_EDGE, PIECE_FILL = "#30475e", "#eef3f9"
SLAB_EDGE, SLAB_FILL, DROP_FILL = "#8c7b5a", "#f6f1e6", "#e4ddcd"
KEPT, UNCUT, LEFTOVER, TEXT = "#7a7a7a", "#e07000", "#2e7d32", "#222222"
STEP_FS, PIECE_FS, CUTOUT_FS, F_FS = 9.5, 15, 11, 16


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


def _beside(s, lay, w, h):
    """Where a step's number may stand: beside its cut, on either side, the side of what it works on first."""
    pts = s.pts
    if len(pts) < 2:
        return []
    home = None
    if s.on:
        c = s.on[0][0].poly.centroid
        home = (c.x, c.y)
    total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    out = []
    for share in (0.5, 0.36, 0.64, 0.22, 0.78):
        need, at, u = total * share, pts[0], (1.0, 0.0)
        for a, b in zip(pts, pts[1:]):
            d = math.dist(a, b)
            if d >= need and d > 1e-9:
                at, u = (a[0] + (b[0] - a[0]) * need / d, a[1] + (b[1] - a[1]) * need / d), ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
                break
            need -= d
        n = (-u[1], u[0])
        if home is not None and (home[0] - at[0]) * n[0] + (home[1] - at[1]) * n[1] < 0:
            n = (-n[0], -n[1])
        gap = lay.gap_for(STEP_FS) + 2.0 / lay.ppu
        for side in (1, -1):
            out.append(mk.off(at, (n[0] * side, n[1] * side), w, h, gap))
    return out


def _inside(lay, solid, text, sizes, weight, tall):
    """Where a label fits inside its own shape: (x, y, rotation, font size), the first size that fits, as near the
    middle of the shape as it can be, turned along a tall shape; None when it fits nowhere."""
    c = solid.centroid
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
    piece)."""
    spot = _inside(lay, shape, text, sizes, weight, tall)
    if spot is not None:
        x, y, rot, fs = spot
        return mk.put(ax, lay, (x, y), text, color, fs, near=[(x, y, rot)], weight=weight, rot=rot, lead_color=color)
    c = shape.centroid
    return mk.put(ax, lay, at, text, color, sizes[-1], near=[(c.x, shape.bounds[3] + 16.0 / lay.ppu), (c.x, shape.bounds[1] - 16.0 / lay.ppu)],
                  weight=weight, lead_color=color, target=shape)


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

    # ---- every line, before any text
    def ring(g, **kw):
        x, y = g.exterior.xy
        ax.plot(list(x), list(y), solid_capstyle="round", **kw)
    if slab is not None:
        ring(slab, color=SLAB_EDGE, lw=1.1, zorder=2)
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
    for r in st.pieces + st.cutouts:                 # what is left uncut when the program ends
        for line in r.uncut:
            ax.plot([p[0] for p in line], [p[1] for p in line], color=UNCUT, lw=4.0, zorder=6, solid_capstyle="butt")
    leftover = next((f for f in F if f.rule == "A4" and "width" in f.numbers), None)
    if leftover is not None:
        n = leftover.numbers
        x, y, w, h = n["x"], n["y"], n["width"], n["height"]
        ax.plot([x, x + w, x + w, x, x], [y, y, y + h, y + h, y], color=LEFTOVER, lw=1.3, ls=(0, (6, 4)), zorder=2)

    # ---- the texts: letters first, then the marks of the findings, then the steps' numbers
    for f in marked:                                 # no label on the very spot a mark will point at
        if f.at is not None:
            lay.keepout.append(Point(f.at).buffer(10.0 / lay.ppu))
    lay.shapes = [(r.poly, r.label or f"kept {k}") for k, r in enumerate(st.pieces + st.no_cuts + st.layout_only)]
    for r in st.pieces:
        w, h = r.outline.size
        _label(ax, lay, r.outline.solid, r.outline.at, f"{r.label}  ·  {size(w, h)}", PIECE_EDGE, (PIECE_FS, 12.5, 10.5, 9), tall=h > 1.4 * w)
    for r in st.cutouts:
        w, h = r.outline.size
        _label(ax, lay, r.poly, r.outline.at, f"{r.label}  {size(w, h)}", PIECE_EDGE, (CUTOUT_FS, 9.5), weight="normal", tall=h > 1.4 * w)
    for r in st.no_cuts + st.layout_only:
        w, h = r.outline.size
        what = "For Layout Only" if r.kind == "layout only" else "no cuts"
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
    lay.shapes = shapes
    for s in st.steps:
        col = JET if s.kind in ("jet", "pierce") else MITER if s.kind == "miter" else BLADE
        w, h = lay.measure(str(s.n), STEP_FS, "bold", ("round", 0.25))
        if s.kind == "pierce":
            d = 2.6 / lay.ppu + lay.gap_for(STEP_FS) + 1.5 / lay.ppu
            near = [mk.off(s.start, v, w, h, d) for v in ((0.71, 0.71), (-0.71, 0.71), (0.71, -0.71), (-0.71, -0.71), (1, 0), (-1, 0), (0, 1), (0, -1))]
            anchor = s.start
            target = None
        else:
            near = _beside(s, lay, w, h)
            k = len(s.pts) // 2
            anchor = s.pts[k] if len(s.pts) > 2 else ((s.pts[0][0] + s.pts[-1][0]) / 2, (s.pts[0][1] + s.pts[-1][1]) / 2)
            target = LineString(s.pts)
            if s.on:                                 # its own piece is the one it works on: the number may stand in it
                own = s.on[0][0].parent or s.on[0][0]
                q = nearest_points(own.poly.buffer(-0.12), Point(anchor))[0] if not own.poly.buffer(-0.12).is_empty else None
                if q is not None and q.distance(Point(anchor)) < 1.0:
                    anchor = (q.x, q.y)
        mk.put(ax, lay, anchor, str(s.n), col, STEP_FS, near=near, box=True, ec=col, lead_color=col, lead_lw=0.6, target=target)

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
    _panel(side, res, marked, bool(st.no_cuts or st.layout_only), any(r.uncut for r in st.pieces + st.cutouts), leftover is not None,
           sc["miter"] > 0)
    return fig, ax, lay


def _panel(side, res, marked, kept, uncut, leftover, miter):
    """The findings in words, then the key of what is on the sheet, then the notes written in the layout."""
    key = [(BLADE, "blade cut"), (SLOT, "its slot on the top face, past both ends of the cut")]
    key += [(MITER, "miter cut")] if miter else []
    key += [(JET, "waterjet run; dot: a pierce"), (TEXT, "the numbers: the order of the cuts")]
    key += [(UNCUT, "orange: outline not cut through at the end")] if uncut else []
    key += [(KEPT, "dashed grey: in the layout, not cut by this program")] if kept else []
    key += [(LEFTOVER, "dashed green: a left-over that can be saved")] if leftover else []
    lay_ = res["lay"]
    notes = [f'"{clean(s, 60)}"' + (f" ×{n}" if n > 1 else "") for s, n in (lay_.notes if lay_ is not None else [])]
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
    room = 0.07 + 0.032 * len(key) + (0.06 + 0.026 * min(len(notes), 4) if notes else 0.0)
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
        side.text(0, y, "Notes in the layout", fontsize=15, weight="bold", va="top", color=TEXT)
        y -= 0.036
        for txt in notes[:4]:
            side.text(0, y, txt, fontsize=12, va="top", color=TEXT)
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
