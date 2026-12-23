#!/usr/bin/env python3
"""Pictures of a template check: one markup sheet per drawing for the shop's chat, close-ups only for real problems,
and pictures for the email to the templater, one per group of tops.

    python checker/markup.py <out_dir> [--email email.txt] [--crm crms.json] [--email-pictures] <dxf> [<dxf> ...]
    ... <out_dir> --email-only --final final.json ...      the email's pictures again, after the AI review (Task 75)

Markup sheet, one per drawing (markup-<n>.png, 26 x 15 in at 150 dpi = 3900 x 2250 px, white):
  - every piece in its finish colours, black linework thin, the templater's dimension labels in light grey, piece labels
  - a numbered marker (F1, F2 ...) for every CRITICAL, WARNING and CHECK, at the place it is about, coloured by level,
    with the same numbers as the chat post and the report
  - the overhang past the cabinet line on every polished edge: a green arrow from the edge to the cabinet line, a third
    of the way along, and the number boxed beside it (a range when the line is not parallel); a green
    end inside a front's overhang (R1) is labelled as the end of the overhang; where the cabinet line drops or steps
    back along part of an edge, a small green "drops to 7/16"" at that stretch
  - a raised bar (R1r): "· raised bar" after its label, no "no cabinet line" on it, its knee wall outline labelled
    "knee wall 6""; black outlines that are not pieces (R0) drawn whole in light grey with their size
  - islands: every side in large type, an arrow from the edge to the cabinet line, the seating side marked
  - every sink cabinet: width and depth, with arrows; where the sink's outer size is known, the free space from the
    sink to each side panel, and in red any part of the sink past a panel line (R3f)
  - every cut-out and empty sink box: two small arrows, to the front edge and to the wall, with the setback (R3s);
    a red cut-out is labelled as the cooktop, the drop-in sink cut-out or, small, an outlet, and a seam drawn across a
    top as a seam
  - an overhang over 8" as a large dimension from the cabinet line to the edge (R1b); the range opening as three
    arrows across it, with the standard range width it is for (R7); the installation gap written along each red edge with a wall line (R4); every splash's
    height written across it
  - polish where the wall ends (orange ring), stretches drawn black (a band in the warning colour), corners with no radius (red ring), and a
    small `R 1/4"` just off every corner drawn with a radius, outline and cut-outs alike (R6, 2026-12-10)
  - at a customer's sink, what the fit used: "1/8" reveal · 1" lip", or "lip not given" (R3f)
  - every piece label over its own piece: left-aligned, on two lines when the piece is narrower than it
  - on a fireplace job (R8): "flat 1 1/2"" on each flat (yellow) stretch and a tick where it turns into bevel (green);
    nothing about cabinet lines, no red rings
  - no text on a line (the shop, 2026-12-10: "figures and text should never overlay with any lines"): every line,
    arrow, ring and band goes down first; then every text goes where its box, with MARGIN_PT round it, covers no line
    and no other text: near what it labels (either side of its own line, then along it), else further out with a thin
    leader. The templater's dimension labels go last, each only where it is free. text_clashes() checks a drawn sheet.
  - the whole drawing, never cropped (Task 22): the sheet frames every line drawn, every outline closed or not; a gap
    in an outline closed for the check (R0) dashed, with its size ("open 1 1/2"")
  - a title line, and on the right the findings list and a key

Detail sheet, one per email (detail.png), made only when there is something to see up close: a corner with no radius
where one is needed (R6 WARNING), a stretch drawn black (R5 or R0 WARNING), or a sink that does not fit or barely fits
between the cabinet panels (R3f CRITICAL or WARNING; for a drop-in sink, only a cut-out wider than the space). Up to 6 zoomed panels, each titled with its F number. Never for
corners that are fine (a radius, between walls, at an appliance edge). The same rule: no text on a line.

Email pictures (--email-pictures, email_pictures(); email-<n>-<g>.png), for the email to the templater: one per group
of tops, a top with its splashes and whatever is drawn right beside it (its knee wall, a wall outline), tops that face
each other across a range opening together. Drawn for the email, not cut from the sheet: on the left two thirds the
drawing (no title), the group's own labels and F markers, every label at least EMAIL_MIN_PT (22 pt: about 25 px when
Gmail on a computer shows the picture 1000 px wide), the same layout as the sheet; on the right its panel (2026-12-10):
"Notes", the checklist's words for each row with an F number on the picture, and "On the drawing", the key, only
what is drawn on it. PNG, 1800 px wide, landscape: a group at least TURN_MIN times as tall as wide is turned a quarter
turn first (its geometry, its wall to the top; texts upright, the same labels and numbers); the panel never turns.
Since 2026-12-11 (Task 21): what the sheet draws inside the sinks and cut-outs is drawn there too, at 16 pt, else a
close-up of each sink follows its group's picture; every text keeps a third of its size clear of every line and every
other text; a crowded picture is drawn again smaller, and a group of tops still crowded is split, one picture per top.
Since Task 22: never cropped (a group's frame takes every line it draws whole, and a line running into another group's
tops joins the two groups); a setback or the sink cabinet's size only by its arrows, else in the close-up; the
templater's own labels only where they make the picture no taller.

Close-ups for the email (Task 60, --email-pictures, focus_picture(); email-<n>-<g>-closeup-<F>.png): one per CRITICAL
and WARNING with a place, FOCUS_MAX in one email at most (CRITICAL first), right after its group's pictures: zoomed to
the finding, its own lines thick and bright, the rest faded, its label, level and the email's words on top. CHECKs and
NOTEs get none (the shop, 2026-12-16: "Notes - I dont need separated zoomed in pics in the email but for all types of
warnings I need").

Prints one JSON object: {"markups": [{"dxf", "png", "error"}], "detail": <path or null>, "panels": <n>}, and with
--email-pictures also "email": [{"dxf", "png", "pieces", "findings", "size", "turned", "group", "closeup", "inner",
"crowd", "cut", "error"}] (cut: lines past the picture's edge, 0; null on a close-up; a finding's close-up also has
"focus", its F number, and "level", and the last one "more": how many have none) and "focus_more".
A drawing that fails is reported in its entry; the others are still drawn.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import math
import os
import re
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.patches import Circle, FancyArrowPatch
from matplotlib.text import Text
from matplotlib.transforms import Bbox
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

import email_rows
import template_check as tc

W_IN, H_IN, DPI = 26, 15, 150
EDGE = {"green": "#139a13", "red": "#d42020", "yellow": "#c9a000", "black": "#2a2a2a", "blue": "#1f4fd1"}
OTHER = "#c000c0"                    # a colour outside the legend
SEV = {"CRITICAL": "#c00000", "WARNING": "#e07000", "CHECK": "#6a3fb5"}
OH = "#0b6b0b"                       # overhang numbers
SINK = "#1f4fd1"
POL = "#d97a00"                      # polish where the wall ends
BLK = SEV["WARNING"]                 # drawn black: a warning since Task 60 (the shop, 2026-12-16: "regualr warnings
                                     # (Yellow color)"); purple before
SET = "#00838f"                      # setbacks (R3s): cut-out to the front edge and to the wall
RNG = "#8a6d00"                      # range opening (R7)
FLAT = "#8a6d00"                     # flat edge on a fireplace piece (R8); never on the same sheet as a range opening
GAP = "#555555"                      # installation gap (R4), written along the red edge
SHORT_EDGE = 6.0                     # in, on an email picture a fine gap on an edge of a full-height splash shorter than this is
                                     # written only where it fits (the sheet has every one; Task 45)
NOWALL = "#8a8a8a"                   # Task 45: "no wall line" on a red edge of a full-height splash, "on the counter" under it
BLACK_SEP_PT = 3.0                   # pt of white at least between a black line and a coloured edge it lies near (Task 45)
BLACK_NEAR = 0.5                     # in, a black line this near a coloured edge is drawn just off it, on its own side
TEXT = "#222222"
DIM = "#a8a8a8"                      # the templater's dimension labels
LOOSE = "#8c8c8c"                    # black outlines that are not pieces (R0), drawn light grey
OPEN_C = "#d6006e"                   # a gap in the outline (R0, Task 22): dashed where closed for the check, with its size
NOTE = "#444444"                     # radius notes at rounded corners (R6)
# an overhang off its standard (R1). The shop (2026-12-10): "It can be just highligted in yellow. Normal ovehang greenish"
OFF_LINE, OFF_TEXT, OFF_BOX = "#e09a00", "#7a4b00", "#fff1b8"        # the arrow amber, the number dark amber on light yellow
OFF_VERDICTS = ("short", "long", "side over 1 in", "side under 3/4 in", "front or side?")   # bars and islands are not judged
MAX_PANELS = 6
SAVE = dict(dpi=DPI, metadata={"Software": None})      # the same drawing gives the same file

MARGIN_PT = 2.5                      # every text keeps this clear of every line and every other text
LEADER_PT = 8.0                      # a text further than this from what it labels gets a thin leader to it
EMAIL_DPI, EMAIL_W_PX = 150, 1800    # the email pictures: 12 in at 150 dpi, crisp at twice the size they are shown
# the drawing's labels in an email picture: at least EMAIL_MIN_PT. Since the notes panel (Task 20) the drawing has two
# thirds of the width; at a phone's size (12 px on a 380 px screen, 27.3 pt) busy kitchens had labels on lines, so the shop
# chose smaller labels (2026-12-10): 22 pt, about 25 px when Gmail on a computer shows the picture 1000 px wide, about
# 10 px on a phone, where the checklist above has the same words
EMAIL_MIN_PT = 22
COMPUTER_PX = 1000                   # how wide Gmail on a computer shows an email picture
LOOSE_NEAR = 36.0                    # in, an outline that is not a piece goes in the picture of a group this near
# landscape (the shop, 2026-12-10: "do in landscape mode so it does seem so long down below"): a group drawn taller than
# wide is turned a quarter turn before it is drawn, and no email picture is more than LANDSCAPE times as tall as wide
LANDSCAPE = 0.9
TURN_MIN = 1.25                      # a group this much taller than wide is turned; a nearly square one (an L-shaped
                                     # kitchen) stays as drawn, a little smaller: turned, it is no shorter, only on its side
ROOM_MIN = 1.5                       # in of paper left above and below a group for its labels, at least
EMAIL_FILL = 0.72                    # at most this much of the drawing's width is the group: the rest is for markers
EMAIL_FILL_LONG = 0.9                # a long group (TURN_MIN times as wide as tall, turned or not): room above and below it
# the panel on the right of an email picture (the shop, 2026-12-10: "I think we need to see all notes as well on the right
# in the email"): the drawing takes DRAW_FRAC of the width, the panel the rest. Its text is as big as fits, from 18 pt down
# to 16 (Gmail on a computer shows the picture 1000 px wide: 16 pt at 150 dpi is about 18 px there); headings bigger.
DRAW_FRAC = 2 / 3
PANEL_FS = (18, 17, 16)
PANEL_HEAD_FS = 22
PANEL_LEFT, PANEL_RIGHT, PANEL_EDGE = 26.0, 14.0, 16.0      # pt: from the drawing, to the right edge, top and bottom
PANEL_TEXT, PANEL_GREY, PANEL_LINE = "#1f2328", "#57606a", "#d0d7de"
# the key: what each kind of mark on the drawing means, in short words; a picture lists only the kinds drawn on it
EMAIL_KEY = (("overhang", OH, "overhang past the cabinet line"), ("off", OFF_LINE, "yellow: overhang off the standard"),
             ("big", OH, 'overhang over 8": a large dimension'), ("island", OH, "island: the overhang on each side"),
             ("bar", OH, "raised bar: overhang past the knee wall"), ("range", RNG, "range opening"),
             ("gap", GAP, "installation gap along the red edge: the real gap"),
             ("wall", EDGE["black"], "black: wall line, drawn just outside the edge"),
             ("nowall", NOWALL, "grey: no wall line on that red edge; a splash's bottom stands on the counter"),
             ("polished", EDGE["green"], "polish: its length, along the edge"), ("outlet", TEXT, "outlets: size, centre from the left end"),
             ("polish", POL, "polish where the wall ends"),
             ("black", BLK, "drawn black: polished or not?"), ("ring", SEV["CRITICAL"], "red ring: corner with no radius"),
             ("radius", NOTE, 'R 1/4" = corner radius'), ("flat", FLAT, "flat edge; tick: where the green edge starts"),
             ("splash", TEXT, "number across a splash: its height"), ("dw", TEXT, "DW = dishwasher"),
             ("sinkcab", SINK, "sink cabinet: width × depth"), ("free", SINK, "free space from the sink to each panel"),
             ("reveal", SINK, "sink: the reveal and lip used"), ("setback", SET, "setback: cut-out to the front edge and to the wall"),
             ("tall", LOOSE, "tall splash to come: approximate, templated later"), ("loose", LOOSE, "grey outline: not a piece"),
             ("open", OPEN_C, "dashed: the outline is open there (closed for the check)"),
             ("seam", EDGE["red"], "seam, dashed red: the piece is cut in two there"),
             ("dims", DIM, "light grey: the templater's own labels"))
TURN_POINTS = ("at", "point", "p")   # what the check stores as a point (a key or a field), a direction, or two points
TURN_VECTORS = ("normal", "dir", "rt", "n_in")
TURN_PAIRS, TURN_PAIR_LISTS = ("arrow",), ("arrows",)

# text sizes in points; k: how much bigger everything else is drawn (line widths, arrow heads, rings, gaps, margins).
# short: an email picture, whose panel has a key: a gap is written "1/16"" and a range opening "30" range" (the sheet: "1/16"
# gap", "range opening 30""). inside: what is drawn inside the sinks and the cut-outs (the sink cabinet's size, the free
# space, the reveal and lip, the setbacks, the radius notes at cut-out corners); an email picture draws them smaller
# (Task 21: "down to 16 pt"), and when one does not fit its group gets a close-up of the sinks instead (email_pictures).
# rel: on an email picture every text keeps a third of its size clear of every line and every other text (Task 21).
SHEET = dict(k=1.0, phone=False, piece=15, oh=14, end=12, step=11, nocab=13, big=17, island=18, setback=11, gap=11,
             range=14, range_text=13, splash=12, flat=13, sinkcab=14, fit=13, used=12, cutout=13, seam=12, radius=9,
             inner_radius=9, loose=12, ret=14, F=16, dim=9, outlet=10, open=12, inside=True, rel=None)
EMAIL = dict(k=1.6, phone=True, short=True, piece=22, oh=22, end=22, step=22, nocab=22, big=22, island=22, setback=16,
             gap=22, range=22, range_text=22, splash=22, flat=22, sinkcab=16, fit=16, used=16, cutout=22, seam=22,
             radius=22, inner_radius=16, loose=22, ret=22, F=22, dim=16, outlet=16, open=22, inside=True, rel=1 / 3)


# ----------------------------------------------------------------------------
# the check: no text on a line (the shop, 2026-12-10: "figures and text should never overlay with any lines")
# ----------------------------------------------------------------------------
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


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def numbered(res):
    """(number, finding) in report order: F1, F2 ... as in the report and the JSON's `id`."""
    return list(enumerate(tc.ordered_findings(res), 1))


# ----------------------------------------------------------------------------
# labels (Task 27, the shop, 2026-12-12: "F1 can be used multiple times in different drawings so it is quite confusing.
# On every picture AI makes we have to use different letters so from check list it will be very easy to pick up and
# scroll down to find the correct picture of warning"): one letter per email picture, A, B ... for the whole email; each
# finding its picture's letter and a number, A1, A2 ...; the label replaces the F number wherever a person reads it
# ----------------------------------------------------------------------------
def letter(k):
    """The k-th picture's letter: 0 -> A ... 25 -> Z, 26 -> AA."""
    out, k = "", k + 1
    while k:
        k, r = divmod(k - 1, 26)
        out = chr(65 + r) + out
    return out


def label_key(label):
    """A label's place in order: by letter, then by number ('B2' after 'A10')."""
    m = re.fullmatch(r"([A-Z]+)(\d+)", label or "")
    return (len(m[1]), m[1], int(m[2])) if m else (99, label or "", 0)


def label_order(res, rows=None):
    """The findings that get a label: every one with a marker (CRITICAL, WARNING, CHECK) and every one with a checklist
    row (an overhang off its standard, drawn yellow), in the order the checklist lists them (its rows in order, each
    row's F numbers in order), then any other: [F number]."""
    rows = checklist_rows(res) if rows is None else rows
    nf = numbered(res)
    want = {i for i, f in nf if f.severity in SEV or f.email}
    order = list(dict.fromkeys(n for r in rows for n in r.get("ids", []) if n in want))
    return order + [i for i, _ in nf if i in want and i not in order]


def number_labels(order, where):
    """{F number: label}: its picture's letter (where[i]) and its number among that letter's findings, in `order`."""
    count, out = {}, {}
    for i in order:
        count[where[i]] = count.get(where[i], 0) + 1
        out[i] = f"{where[i]}{count[where[i]]}"
    return out


def assign_labels(res, first=0):
    """The labels when the email pictures are not drawn (no email asked for, or they failed): one letter per group of
    tops (groups()), as the pictures would have them before any split. Sets res["labels"]; returns the next letter's index."""
    gs = groups(res)
    nf = dict(numbered(res))
    order = label_order(res)
    where = {}
    for i in order:
        j = group_of(gs, nf[i]) if nf[i].at is not None else None
        where[i] = letter(first + (j or 0))
    res["labels"] = number_labels(order, where)
    return first + max(len(gs), 1)


def seg_xy(s):
    pts = s.points(0.05) if s.kind in ("ARC", "CIRCLE") else [s.p0, s.p1]
    return [q[0] for q in pts], [q[1] for q in pts]


def colour(name):
    return EDGE.get(name, OTHER)


def range_text(lo, hi):
    return tc.inch((lo + hi) / 2) if hi - lo <= tc.NOT_PARALLEL else f"{tc.inch(lo)}–{tc.inch(hi)}"


def inward(sd):
    return (-sd.normal[0], -sd.normal[1])


def neg(v):
    return (-v[0], -v[1])


def turn(v, deg):
    a = math.radians(deg)
    return (v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a))


def seg_bounds(segs):
    """The x and y of every point of these lines, arcs and circles whole: ([x], [y])."""
    xs, ys = [], []
    for s in segs:
        if s.kind == "CIRCLE":
            xs += [s.center[0] - s.r, s.center[0] + s.r]
            ys += [s.center[1] - s.r, s.center[1] + s.r]
        else:
            pts = s.points(0.25) if s.kind == "ARC" else [s.p0, s.p1]
            xs += [q[0] for q in pts]
            ys += [q[1] for q in pts]
    return xs, ys


def extent(res):
    """What the sheet frames: every piece, every outline that is not a piece and every line drawn, whole (Task 22, the
    shop, 2026-12-11: "Photo is cropped and unreadable. It should never be cropped")."""
    xs, ys = [], []
    for b in [p.bbox for p in res["pieces"]] + [o["poly"].bounds for o in res["data"].get("loose", [])]:
        xs += [b[0], b[2]]
        ys += [b[1], b[3]]
    sx, sy = seg_bounds([s for s in res["data"]["segs"] if s.layer not in tc.ANNOTATION_LAYERS])
    xs, ys = xs + sx, ys + sy
    if not xs:
        return 0.0, 1.0, 0.0, 1.0
    return min(xs), max(xs), min(ys), max(ys)


def group_extent(res, g):
    """A group's frame: its tops and outlines, and every line it draws, whole (Task 22: never cropped)."""
    b = g["shape"].bounds
    sx, sy = seg_bounds([s for s in res["data"]["segs"] if id(s) in g["segs"]])
    xs, ys = [b[0], b[2]] + sx, [b[1], b[3]] + sy
    return min(xs), max(xs), min(ys), max(ys)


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


def draw_template(ax, res, lw=2.4, thin=0.9, texts=True, fs=9.0, window=None, only=None):
    """The template as drawn: finish colours thick, black and blue linework thin; with texts=True also the templater's
    dimension labels in light grey where they stand (the sheets draw them last instead, draw_dims, only where free).
    `only`: the ids of the segments to draw (one group of an email picture)."""
    data = res["data"]

    def near(s):
        if window is None:
            return True
        x0, x1, y0, y1 = window
        return not (max(s.p0[0], s.p1[0]) < x0 or min(s.p0[0], s.p1[0]) > x1 or max(s.p0[1], s.p1[1]) < y0 or min(s.p0[1], s.p1[1]) > y1) \
            or s.kind in ("ARC", "CIRCLE")
    loose = {s.handle for o in data.get("loose", []) for s in o["segs"]}
    seams = {sm["seg"].handle for sm in res.get("seams", [])}
    sep = (lw / 2 + thin / 2 + BLACK_SEP_PT) * _inch_per_pt(ax)
    edges = [(sd.line, sd, p) for p in res.get("pieces", []) for sd in p.sides if sd.color in tc.OUTLINE_COLORS]
    for s in data["segs"]:
        if s.layer in tc.ANNOTATION_LAYERS or not near(s) or (only is not None and id(s) not in only):
            continue
        x, y = seg_xy(s)
        heavy = s.color in tc.OUTLINE_COLORS or s.color.startswith("colour#")
        if s.handle in loose:                        # a black outline that is not a piece (R0): light grey
            ax.plot(x, y, color=LOOSE, lw=thin * 1.4, zorder=2, solid_capstyle="round")
            continue
        if s.handle in seams:                        # a seam (Task 71): not an edge, dashed
            ax.plot(x, y, color=colour(s.color), lw=lw * 0.85, zorder=3, ls=(0, (2.0, 1.3)), dash_capstyle="butt")
            continue
        if s.color == "black" and s.layer == tc.OUTLINE_LAYER and s.kind in ("LINE", "ARC"):
            dx, dy = black_shift(s, edges, sep)      # Task 45: the templater's wall line beside a red edge stays in sight
            x, y = [v + dx for v in x], [v + dy for v in y]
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


def _inch_per_pt(ax):
    """Drawing inches per point of paper, from the axes as they are set (their limits are set before anything is drawn)."""
    try:
        a, b = ax.transData.transform((0.0, 0.0)), ax.transData.transform((1.0, 0.0))
        return ax.figure.dpi / 72.0 / max(1e-9, abs(b[0] - a[0]))      # (pixels per point) / (pixels per drawing inch)
    except Exception:
        return 0.0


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
    n = sd.normal if not p.poly.buffer(-1e-6).contains(m) else (-sd.normal[0], -sd.normal[1])
    return n[0] * (sep - d), n[1] * (sep - d)


def draw_dims(ax, lay, res, fs, window=None, keep=None, ys=None):
    """The templater's own dimension labels, light grey, drawn last, each only where it covers no line and no other text;
    otherwise it is left out (the checker's own measurements are on the drawing already). ys: (lo, hi), an email picture
    leaves out a label that would make it taller (Task 22: the templater's labels stay near the drawing). Returns how many."""
    n = 0
    for t in res["data"].get("texts", []):
        x, y = t["p"]
        if window is not None and not (window[0] <= x <= window[1] and window[2] <= y <= window[3]):
            continue
        if keep is not None and not keep(t):
            continue
        rot = t.get("rot", 0) or 0
        w, h = lay.measure(t["text"], fs, "normal")
        if ys is not None:
            b = lay.rect(x, y, w, h, rot).bounds
            if b[1] < ys[0] or b[3] > ys[1]:
                continue
        if not lay.free(x, y, w, h, rot, gap=lay.gap_for(fs)):
            continue
        lay.add(x, y, w, h, rot, gap=lay.gap_for(fs))
        ax.text(x, y, t["text"], color=DIM, fontsize=fs, rotation=rot, ha="center", va="center", zorder=2, clip_on=True)
        n += 1
    return n


def off(at, d, w, h, gap):
    """The centre of a w x h box whose near side sits `gap` from `at`, in direction d (a unit vector)."""
    reach = abs(d[0]) * w / 2 + abs(d[1]) * h / 2 + gap
    return at[0] + d[0] * reach, at[1] + d[1] * reach


def beside(lay, at, direction, text, fs, gap_pt, box=True, weight="bold"):
    """Where a text goes so that its near side sits gap_pt points from `at` (at least the margin and a line's width),
    in `direction` (a unit vector)."""
    w, h = lay.measure(text, fs, weight, ("round", 0.25) if box else None)
    return off(at, direction, w, h, max(gap_pt * lay.k / lay.ppu, lay.gap_for(fs) + 1.5 * lay.k / lay.ppu))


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


def label(ax, lay, x, y, text, color, fs, weight="bold", box=True, ec=None, z=7, anchor=None, near=(), **kw):
    """A text at (x, y) when that spot is free, else at the first free spot of `near`, else further out with a leader
    to `anchor` (by default (x, y) itself). Returns where it went."""
    return put(ax, lay, anchor if anchor is not None else (x, y), text, color, fs, near=[(x, y), *near], weight=weight,
               box=box, ec=ec, z=z, **kw)


def piece_label(ax, lay, p, txt, fs, near_first=False):
    """The piece's label just above it, left-aligned to it, so it stays over its own piece (2026-12-10: a raised bar's
    long label had drifted over the knee wall beside it). Wider than the piece: on two lines, and centred over the piece
    when still too wide. When its spot is taken it moves up, then below the piece, never off the piece sideways (at each
    height it may slide right while it stays over the piece); with none of those free, inside the piece near its top,
    else further out with a leader. near_first (an email picture, Task 21: "Each label sits by its own piece"): above and
    below in turn, nearest first, and never with another piece or outline between the label and its piece."""
    b = p.bbox
    w, h = lay.measure(txt, fs)
    if w > b[2] - b[0] and "  ·  " in txt:
        txt = txt.replace("  ·  ", "\n")
        w, h = lay.measure(txt, fs)
    x = b[0] + w / 2 if w <= b[2] - b[0] else (b[0] + b[2]) / 2
    xs = [x, (b[0] + b[2]) / 2, b[2] - w / 2] if w <= b[2] - b[0] else [x]
    ys = [b[3] + h / 2 + h * k / 2 for k in range(1, 9)] + [b[1] - h / 2 - h * k / 2 for k in range(1, 9)] \
        + [b[3] - h / 2 - h * k / 2 for k in range(1, 4)]
    ok = None
    if near_first:
        ys = [y for k in range(8) for y in (ys[k], ys[8 + k])] + ys[16:]
        others = [g for g, key in lay.shapes if key != id(p)]

        def ok(box):                                 # nothing between the label and its piece
            a, c = nearest_points(box, p.poly)
            between = LineString([(a.x, a.y), (c.x, c.y)])
            return not any(between.intersects(o.buffer(-0.05)) for o in others if not o.buffer(-0.05).is_empty)
    spots = [(sx, sy) for sy in ys for sx in xs]
    q = nearest_points(p.poly.exterior, Point(x, b[3]))[0]
    if ok is not None:                               # nothing between it and its piece, if that can be had at all
        at = put(ax, lay, (q.x, q.y), txt, TEXT, fs, near=spots, target=p.poly, ok=ok, optional=True)
        if at is not None:
            return at
    return put(ax, lay, (q.x, q.y), txt, TEXT, fs, near=spots, target=p.poly)


def radius_text(r):
    """'R 1/4"', to the nearest 1/16" (a radius under 1/32" is a square corner and gets none)."""
    return f"R {tc.inch(r) if round(r * 16) else tc.inch(r, 32)}"


def radius_spots(res, keep=None, cutouts=True):
    """Where the radius notes go, R6 on the picture (the shop, 2026-12-10: "mark all radiues in every conrner where the it
    is not squared. SMall notes next to each corner"): every corner drawn with a radius, `R 1/4"` just off it on the side
    away from the stone (outside the piece for an outline corner, inside the opening for a cut-out; fireplace pieces
    too), and every curve bigger than a corner that turns at least CURVE_MIN_SWEEP (one per circle, at the middle of the
    curve). Square corners get none: the rules accept them, or a red ring shows the radius is missing. cutouts=False: on
    the outlines only. [(the middle of the arc, the side away from the stone, 'R 1/4"', the piece, in a cut-out)]."""
    out = []
    for c in res["corners"]:
        if c["square"] or c.get("arc") is None or (keep is not None and not keep(c["piece"])):
            continue
        if not cutouts and c.get("where") == "cut-out":
            continue
        s = c["arc"]
        o = tc.unit((s.mid[0] - s.center[0], s.mid[1] - s.center[1]))       # from the arc's centre through the arc
        out.append((s.mid, o if c["stone"] == "outside" else neg(o), radius_text(c["r"]), c["piece"],    # a concave corner's centre
                    c.get("where") == "cut-out"))                                                       # is off the stone
    for p, segs, opening in curved_edges(res):                            # big arcs too: an arched top, a curved front
        if (keep is not None and not keep(p)) or (not cutouts and opening is not None):
            continue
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


def off_stone(p):
    """A test for a box: True when it covers none of the stone of piece p (its cut-outs are not stone)."""
    stone = p.poly.difference(unary_union([lp["poly"] for lp in p.inner_loops])) if p.inner_loops else p.poly
    return lambda box: not stone.intersects(box)


def radius_note(ax, lay, at, away, txt, fs, p=None, optional=False):
    """One radius note, off the stone: just off its arc on the side away from the stone; turned a little either way,
    or a little further out, when that spot is taken; else further out with a hairline to the arc; with `optional` (a
    phone picture), left out when there is no room near the arc (a long hairline across the drawing reads worse)."""
    w, h = lay.measure(txt, fs, "normal")
    gap = max(max(3, MARGIN_PT + 1.5) * lay.k / lay.ppu, lay.gap_for(fs) + 1.5 * lay.k / lay.ppu)
    near = [off(at, turn(away, da), w, h, gap + s * h / 2) for s in (0, 1, 2) for da in (0, 30, -30, 60, -60)]
    return put(ax, lay, at, txt, NOTE, fs, near=near, weight="normal", lead_lw=0.5, lead_color=NOTE,
               ok=off_stone(p) if p is not None else None, optional=optional, reach=45 * lay.k / lay.ppu if optional else None)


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
    return f"{tc.inch(rev)} reveal · " + (fit.get("said") or "lip not given")


def sink_note(ax, lay, c, txt, fs, n_in, optional=False):
    """What R3f used, written in the sink: on one line where that fits, else on two, else beside it with a leader."""
    for t in (txt, txt.replace(" · ", "\n")):
        w, h = lay.measure(t, fs)
        spots = [c] + [(c[0] + n_in[0] * h * f, c[1] + n_in[1] * h * f) for f in (0.8, -0.8, 1.6, -1.6)]
        spot = next((s for s in spots if lay.free(s[0], s[1], w, h, gap=lay.gap_for(fs))), None)
        if spot is not None:
            return label(ax, lay, *spot, t, SINK, fs, box=False, anchor=c, optional=optional)
    return label(ax, lay, *c, txt, SINK, fs, box=False, optional=optional)


def head_size(lay, a, b, ms):
    """The size of a double arrow's heads (points): ms, smaller on a short arrow, so that it still reads as an arrow
    (two full heads on a short one meet in a diamond)."""
    return max(min(ms * lay.k, 0.75 * math.dist(a, b) * lay.ppu), 5.0)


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


def dim_arrow(ax, lay, a, b, ms, color, lw, z=8):
    """A dimension: a double arrow from a to b, its heads `ms` big (points), smaller on a short arrow (head_size)."""
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<|-|>", mutation_scale=head_size(lay, a, b, ms), color=color, lw=lw * lay.k,
                                 zorder=z, shrinkA=0, shrinkB=0))


def draw_sink_fit(ax, lay, fit, fs, space=False, defer=None):
    """R3f at the sink, in the cabinet box's own frame: an arrow from each side panel to the sink's outer edge with the
    free space, or a red band where the sink runs past the panel line. A rim worked out from the lip (not drawn) is
    shown dashed. With space=True, also the space between the panels, in front of the box. The lines go down at once;
    the texts through `defer` (the sheet writes every text after every line), or right after the lines."""
    k = lay.k
    todo = []
    defer = defer or (lambda order, fn, *a, **kw: todo.append((fn, a, kw)))
    fr = fit["_frame"]
    rt, n_in = fr["rt"], fr["n_in"]

    def P(s, t):
        return (rt[0] * s + n_in[0] * t, rt[1] * s + n_in[1] * t)
    s0, s1, o0, o1, tm = fr["s0"], fr["s1"], fr["o0"], fr["o1"], fr["tm"]
    if fit["how"] != "outline":
        rim = [P(s0, o0), P(s1, o0), P(s1, o1), P(s0, o1), P(s0, o0)]
        ax.plot([q[0] for q in rim], [q[1] for q in rim], color=SINK, lw=1.4 * k, ls=(0, (4, 3)), zorder=5)
    for name, panel, edge, free, out in (("left", fr["sL"], s0, fit["left"], -1), ("right", fr["sR"], s1, fit["right"], 1)):
        if free < -1 / 64:                                       # the sink runs past the panel line: red band
            a, b = sorted((panel, edge))
            band = [P(a, o0), P(b, o0), P(b, o1), P(a, o1)]
            ax.fill([q[0] for q in band], [q[1] for q in band], color=SEV["CRITICAL"], alpha=0.55, zorder=7, lw=0)
            txt = f"sink {tc.inch(-free, 32)}\npast the {name} panel"
            at, col = P(b if out > 0 else a, tm), SEV["CRITICAL"]
        else:
            dim_arrow(ax, lay, P(panel, tm), P(edge, tm), 10, SINK, 1.6)
            txt = f"{tc.inch(max(free, 0), 32)} free"
            at, col = P((panel + edge) / 2, tm), SINK
        d = (rt[0] * out, rt[1] * out)
        near = [beside(lay, P(panel, tm), d, txt, fs, 8), beside(lay, at, neg(n_in), txt, fs, 6), beside(lay, at, n_in, txt, fs, 6)]
        defer(55, label, ax, lay, *near[0], txt, col, fs, ec=col, z=9, anchor=at, near=near[1:], always_lead=True, lead_lw=1.2)
    if space:
        t = min(fr["n0"], o0) - 0.15 * (fr["n1"] - fr["n0"])
        dim_arrow(ax, lay, P(fr["sL"], t), P(fr["sR"], t), 12, SINK, 1.8)
        txt = f"{tc.inch(fit['space'], 32)} between the panels · sink {tc.inch(fit['sink'], 32)}"
        at = P((fr["sL"] + fr["sR"]) / 2, t)
        defer(55, label, ax, lay, *beside(lay, at, neg(n_in), txt, fs, 6), txt, SINK, fs, ec=SINK, z=9, anchor=at,
              near=[beside(lay, at, n_in, txt, fs, 6)])
    for fn, a, kw in todo:
        fn(*a, **kw)


def overhang_mark(ax, lay, sd, n, depth, txt, fs, off_std=False):
    """R1 on the picture (2026-12-10), green at the standard, yellow when off it: an arrow from the edge to the cabinet line, and the number boxed beside it, on
    no line: just past the cabinet line, else just outside the edge; a third of the way along the edge, else the other
    third, the middle, a quarter ... (the first place where both are free). Else a third of the way along, the number
    further out with a leader."""
    k = lay.k
    w, h = lay.measure(txt, fs, "bold", ("round", 0.25))
    gap = max(max(4, MARGIN_PT + 1.5) * k / lay.ppu, lay.gap_for(fs) + 1.5 * k / lay.ppu)
    ln = sd.line
    arrows = []
    for f in (1 / 3, 2 / 3, 1 / 2, 1 / 4, 3 / 4, 1 / 6, 5 / 6):
        q = ln.interpolate(f * ln.length).coords[0]
        tip = (q[0] + n[0] * depth, q[1] + n[1] * depth)
        area = arrow_area(lay, q, tip, head_size(lay, q, tip, 8), 1.6 * k)
        if lay.clear(area, width=0.0):
            arrows.append((q, tip, area))
    if not arrows:
        q = ln.interpolate(ln.length / 3).coords[0]
        arrows = [(q, (q[0] + n[0] * depth, q[1] + n[1] * depth), None)]
        lay.crowd["forced"] += 1                     # its arrow crosses a text
    pick = None
    for inside in (True, False):
        for q, tip, area in arrows:
            at = off(tip, n, w, h, gap) if inside else off(q, neg(n), w, h, gap)
            if lay.free(at[0], at[1], w, h, extra=[(area, 0.0)] if area is not None else (), gap=lay.gap_for(fs)):
                pick = (q, tip, at)
                break
        if pick:
            break
    q, tip, at = pick or (arrows[0][0], arrows[0][1], off(arrows[0][1], n, w, h, gap))
    line, text, fill = (OFF_LINE, OFF_TEXT, OFF_BOX) if off_std else (OH, OH, "white")
    dim_arrow(ax, lay, q, tip, 8, line, 1.6, z=6)
    return label(ax, lay, at[0], at[1], txt, text, fs, ec=line, fc=fill, anchor=((q[0] + tip[0]) / 2, (q[1] + tip[1]) / 2))


def gap_label(ax, lay, sd, txt, col, fs, flat=False, optional=False):
    """R4 on the picture: the installation gap written along its red edge, turned with it, just outside the wall line
    (never on it): at the middle, else further along, else further out, else with a leader to the edge. flat (an email
    picture, where the drawing is small): with no room along the edge it may lie flat, its leader to the nearest point of
    the edge."""
    ang = math.degrees(math.atan2(sd.direction[1], sd.direction[0]))
    ang = ang - 180 if ang > 90 else ang + 180 if ang <= -90 else ang
    w, h = lay.measure(txt, fs)
    nrm, ln = sd.normal, sd.line
    near = []
    for out_pt in (10, 10 + 1.5 * h * lay.ppu / lay.k):
        d = h / 2 + max(out_pt * lay.k / lay.ppu, lay.gap_for(fs) + 1.5 * lay.k / lay.ppu + (out_pt - 10) * lay.k / lay.ppu)
        for f in (0.5, 0.35, 0.65, 0.2, 0.8):
            q = ln.interpolate(f * ln.length).coords[0]
            near.append((q[0] + nrm[0] * d, q[1] + nrm[1] * d, ang))
    return put(ax, lay, sd.middle, txt, col, fs, near=near, rot=0.0 if flat else ang, target=sd.line if flat else None,
               optional=optional)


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


def f_marker(ax, lay, i, f, fs, pieces, home, loose=(), cross=False, txt=None):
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
            for dist_pt in (55, 85, 120, 165, 220) if straight else (55, 85, 120, 165, 220, 280, 350):   # near, either way
                for da in (0, 25, -25, 50, -50, 80, -80, 115, -115, 150, -150, 180):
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


# ----------------------------------------------------------------------------
# what the check adds to the drawing: the sheet and the email pictures share it
# ----------------------------------------------------------------------------
def draw_marks(ax, lay, res, sty, marked=(), keep=None, seg_ok=None, loose_ok=None, pieces=None):
    """Everything the check adds to the drawing, for the pieces `keep` takes (every piece on the sheet; one group's in
    an email picture). First every arrow, ring and band, whose place the drawing fixes; then every text, the most
    important first (the piece labels, then the F markers and the ring labels, whose arrows and leaders need a way
    through, then the measurements), each where it covers no line and no other text (Layout).
    seg_ok and loose_ok: which stretches drawn black and which outlines that are not pieces belong in the picture;
    pieces: the pieces drawn (the markers keep off them). Returns {"radii": how many radius notes, "off": an overhang off its
    standard, "kinds": what kinds of marks were drawn (for the key of an email picture's panel)}."""
    data = res["data"]
    keep = keep or (lambda p: True)
    seg_ok = seg_ok or (lambda s: True)
    loose_ok = loose_ok or (lambda o: True)
    pieces = res["pieces"] if pieces is None else pieces
    calm = [(c["rule"], c["at"]) for c in res.get("calm") or []]     # Task 75: findings the AI review lowered to a note: on

    def calmed(rule, at):                            # the email's pictures no red ring, no "!", no yellow number for them
        return any(rule == r and math.dist(at, q) < 1e-6 for r, q in calm)
    k, phone = sty["k"], sty["phone"]
    outer = (lambda p: False) if sty.get("closeup") else keep      # a close-up of the sinks: what is inside them only
    crossed = crossed_cutouts(res, keep)             # Task 46: a drawn cut-out the templater said not to cut: a red cross
    for poly in crossed:
        b = poly.bounds
        for a, z in (((b[0], b[1]), (b[2], b[3])), ((b[0], b[3]), (b[2], b[1]))):
            ax.plot([a[0], z[0]], [a[1], z[1]], color=SEV["CRITICAL"], lw=2.6 * k, zorder=8, solid_capstyle="round")
    win = sty.get("window")

    def here(pt):                                    # in the close-up's window (anywhere, when not a close-up)
        return win is None or pt is None or (win[0] <= pt[0] <= win[1] and win[2] <= pt[1] <= win[3])
    pt = k / lay.ppu                                 # drawing inches per point of the sheet's own sizes
    todo, kinds, inner, missed = [], set(), [], []
    lay.shapes += [(p.poly, id(p)) for p in pieces] + [(o["poly"], id(o)) for o in data.get("loose", []) if loose_ok(o)]

    def later(order, fn, *a, **kw):                 # a text, written once every line is down
        todo.append((order, len(todo), fn, a, kw))

    def keyed(kind, fn, *a, **kw):                  # a text whose kind goes in the key only when it was written (Task 45)
        out = fn(*a, **kw)
        if out is not None:
            kinds.add(kind)
        return out

    def within(order, kind, text, fn, *a, **kw):    # a value inside a sink or a cut-out: on an email picture only where it
        def run(*a2, **kw2):                         # fits (the picture is drawn again without them, and a close-up has them)
            out = fn(*a2, **kw2)
            (missed if out is None else inner).append(text)
            if out is not None:
                kinds.add(kind)
            return out
        if phone and not sty.get("force_inside"):
            kw["optional"] = True
        later(order, run, *a, **kw)

    def noted(kind, fn):                             # a text that may be left out: its kind counts only when written
        def run(*a, **kw):
            out = fn(*a, **kw)
            if out is not None:
                kinds.add(kind)
            return out
        return run

    # ---- the lines whose place the drawing fixes, and what each will be labelled
    inside = sty["inside"]                           # what is drawn inside the sinks and cut-outs (not on a phone)
    for cab in tc.sink_cabinets(res["survey"]) if inside else []:   # sink cabinets: width and depth, with arrows
        r = cab["_row"]
        if not keep(r["piece"]) or not here(r["cabinet"]["poly"].centroid.coords[0]):
            continue
        poly, front = r["cabinet"]["poly"], r["box"]["front"]
        u, n = front.direction, inward(front)
        pts = list(poly.exterior.coords)[:-1]
        if len(pts) != 4:
            pts = list(poly.minimum_rotated_rectangle.exterior.coords)[:-1]
        along = sorted(tc.dot(q, u) for q in pts)
        across = sorted(tc.dot(q, n) for q in pts)

        def P(a, b, u=u, n=n):
            return (u[0] * a + n[0] * b, u[1] * a + n[1] * b)
        u0, u1, n0, n1 = along[0], along[-1], across[0], across[-1]
        yb = n1 - 0.15 * (n1 - n0)
        xb = u0 + 0.12 * (u1 - u0)
        for a, b in ((P(u0, yb), P(u1, yb)), (P(xb, n0), P(xb, n1))):
            dim_arrow(ax, lay, a, b, 16, SINK, 2.0)
        width = cab["short"].split(" wide")[0]
        name = "sink cabinet?" if cab["_row"]["cabinet"]["color"] == "green" else "sink cabinet"     # a green box: asked (Task 75)
        txt = (f"{name}\n{width} wide\n× {tc.inch(cab['depth'])} deep" if phone
               else f"{name}\n{width} wide × {tc.inch(cab['depth'])} deep")
        c = poly.centroid
        cn, cu, fs = tc.dot((c.x, c.y), n), (u0 + u1) / 2, sty["sinkcab"]
        spots = [beside(lay, P(u1, cn), u, txt, fs, 10), beside(lay, P(u0, cn), neg(u), txt, fs, 10),
                 beside(lay, P(cu, n0), neg(n), txt, fs, 10), beside(lay, P(cu, n1), n, txt, fs, 10)]
        within(56, "sinkcab", txt, label, ax, lay, *spots[0], txt, SINK, fs, ec=SINK, z=9, anchor=P(u1, cn), near=spots[1:],
               reach=lay.reach)
    for r in res["survey"] if inside else []:
        if not keep(r["piece"]) or not here(survey_at(r)):
            continue
        if r.get("fit") and r["fit"]["sink"] is not None and (r["fit"]["how"] != "drop-in" or r["fit"]["level"]):
            draw_sink_fit(ax, lay, r["fit"], sty["fit"], defer=lambda order, fn, *a, **kw: within(order, "free", a[4], fn, *a, **kw))
        if r.get("fit") and r.get("sink") and r["sink"]["source"] == "drawn":     # a customer's sink: what was used (R3f)
            fr = r["fit"]["_frame"]
            c = (fr["rt"][0] * (fr["c0"] + fr["c1"]) / 2 + fr["n_in"][0] * fr["tm"],
                 fr["rt"][1] * (fr["c0"] + fr["c1"]) / 2 + fr["n_in"][1] * fr["tm"])
            txt = sink_used(r["fit"])
            within(57, "reveal", txt, sink_note, ax, lay, c, txt, sty["used"], fr["n_in"])

    # setbacks (R3s): an arrow from each cut-out to the front edge and to the wall; the distance beside it
    for r in res.get("setbacks", []) if inside else []:
        if not keep(r["piece"]) or not here(r["at"]):
            continue
        for v in (r["front"], r["back"]):
            q, h = v["arrow"]
            over = bool(v.get("overhang"))           # a sink box's side with a cabinet line in front: the overhang (Task 25)
            col = OH if over else SET
            dim_arrow(ax, lay, q, h, 9, col, 1.4)
            txt, fs = tc.setback_short(v), sty["setback"]
            d = tc.unit((q[0] - h[0], q[1] - h[1]))
            side_ = (-d[1], d[0])                    # beside the arrow, not on it; then along it; then past its ends
            spots = []
            for f in (0.5, 0.3, 0.7):
                at = (h[0] + (q[0] - h[0]) * f, h[1] + (q[1] - h[1]) * f)
                spots += [beside(lay, at, side_, txt, fs, 5), beside(lay, at, neg(side_), txt, fs, 5)]
            spots += [beside(lay, q, d, txt, fs, 5), beside(lay, h, neg(d), txt, fs, 5)]
            within(30, "overhang" if over else "setback", txt, label, ax, lay, *spots[0], txt, col, fs, ec=OH if over else None,
                   anchor=((q[0] + h[0]) / 2, (q[1] + h[1]) / 2), near=spots[1:],
                   reach=lay.reach)                # an email picture: by its arrow, else in the close-up (Task 22)
    for p in res["pieces"]:
        if not keep(p):
            continue
        for lp in p.inner_loops:
            if lp["kind"] in tc.RED_CUTOUTS and here(lp["poly"].centroid.coords[0]):
                c = lp["poly"].centroid
                txt = {"cooktop": "cooktop", "outlet": "outlet"}.get(lp["kind"], "drop-in sink cut-out")
                fs = sty["outlet"] if lp["kind"] == "outlet" else sty["cutout"]     # an outlet: small (Task 22)
                later(60, label, ax, lay, c.x, c.y, txt, EDGE["red"], fs, box=False, target=lp["poly"],
                      optional=phone)            # an email picture: left out where it finds no room (the checklist says it)
    for sm in res.get("seams", []):
        if not outer(sm["piece"]) and not any(q.whole is sm["piece"] and outer(q) for q in pieces):    # (a splash's: on the
            continue                                                                                  # pieces it makes)
        kinds.add("seam")
        s0, fs = sm["seg"], sty["seam"]
        e = tc.unit((s0.p1[0] - s0.p0[0], s0.p1[1] - s0.p0[1]))
        nrm = (-e[1], e[0])
        # beside it, else past one of its ends (a short seam in a low strip, Task 71); on a phone right after the piece names
        later(11 if phone else 61, label, ax, lay, *beside(lay, s0.mid, nrm, "seam", fs, 6), "seam", EDGE["red"], fs, anchor=s0.mid,
              near=[beside(lay, s0.mid, neg(nrm), "seam", fs, 6), beside(lay, s0.p1, e, "seam", fs, 8), beside(lay, s0.p0, neg(e), "seam", fs, 8)])

    # overhang past the cabinet line on every polished edge; islands in large type with an arrow; over 8" as a dimension
    bigs = {id(b["side"]): b for b in res.get("bigs", [])}
    offs = 0                                         # how many overhangs are off their standard (yellow)
    for r in sorted(res["rows"], key=lambda r: -r["side"].length):   # the longest edges first: they get the near spots
        p, sd = r["piece"], r["side"]
        if not outer(p):
            continue
        m, n = sd.middle, inward(sd)
        off_std = r.get("verdict") in OFF_VERDICTS and not calmed("R1", m)
        offs += off_std
        line, text_, fill = (OFF_LINE, OFF_TEXT, OFF_BOX) if off_std else (OH, OH, "white")
        if id(sd) in bigs:
            kinds.update(("big", "off") if off_std else ("big",))
            b = bigs[id(sd)]
            dim_arrow(ax, lay, m, (m[0] + n[0] * b["mean"], m[1] + n[1] * b["mean"]), 22, line, 2.6)
            txt, fs = f"{b['short']} {'seating overhang' if b['verdict'] == 'seating' else 'overhang'}", sty["big"]
            at = (m[0] + n[0] * b["mean"] / 2, m[1] + n[1] * b["mean"] / 2)
            later(20, label, ax, lay, *beside(lay, at, sd.direction, txt, fs, 8), txt, text_, fs, ec=line, fc=fill, z=9, anchor=at,
                  near=[beside(lay, at, neg(sd.direction), txt, fs, 8)])
            continue
        if r.get("verdict") == "overhang end":               # the end of a front's overhang (R1): fine
            txt, fs = "end of overhang", sty["end"]
            later(20, label, ax, lay, *beside(lay, m, n, txt, fs, 8), txt, OH, fs, anchor=m, near=[beside(lay, m, neg(n), txt, fs, 8)])
            continue
        for st in r.get("steps", []):                        # the cabinet line drops (or steps back) along part of it
            txt, fs = f"{'drops' if st['drops'] else 'steps back'} to {tc.inch(st['mean'])}", sty["step"]
            later(20, label, ax, lay, *beside(lay, st["at"], n, txt, fs, 6), txt, OH, fs, anchor=st["at"],
                  near=[beside(lay, st["at"], neg(n), txt, fs, 6)])
        for dw in r.get("dws", []):                          # the dishwasher's line (R1, the shop, 2026-12-11): "DW"
            q = (dw["at"][0] + n[0] * dw["mean"], dw["at"][1] + n[1] * dw["mean"])
            past = (dw["at"][0] + n[0] * dw["cab"], dw["at"][1] + n[1] * dw["cab"])
            fs = sty["step"]
            kinds.add("dw")
            later(20, label, ax, lay, *beside(lay, past, n, "DW", fs, 6), "DW", TEXT, fs, box=False, anchor=q,
                  near=[beside(lay, dw["at"], neg(n), "DW", fs, 6)])
        if r.get("verdict") in ("raised bar", "bar, no cabinet line") and (r["cab"] is None or r["cab_cover"] < 0.5):
            continue                                         # a raised bar needs no cabinet line (R1r), and a bar has no set rule (R1)
        if r["cab"] is None or r["cab_cover"] < 0.5:
            if calmed("R1", m):
                continue
            txt, fs = "no cabinet line", sty["nocab"]
            later(20, label, ax, lay, *beside(lay, m, n, txt, fs, 8), txt, SEV["CRITICAL"], fs, anchor=m,
                  near=[beside(lay, m, neg(n), txt, fs, 8)])
            continue
        lo, hi = r["cab"][1], r["cab"][2]
        txt, mid = range_text(lo, hi), (lo + hi) / 2
        if tc.is_island(p):
            kinds.add("island")
            q = sd.line.interpolate(0.3 * sd.line.length).coords[0]
            dim_arrow(ax, lay, q, (q[0] + n[0] * mid, q[1] + n[1] * mid), 20, OH, 2.4, z=6)
            side_word = "" if sty.get("turned") else f"{tc.sheet_side(sd)}  "     # turned: "left" would no longer be left
            big = f"{side_word}{txt}" + ("\nseating side" if mid >= tc.SEATING_MIN else "") \
                + ("" if hi - lo <= tc.NOT_PARALLEL else "\nline not parallel")
            fs = sty["island"]
            if mid >= tc.SEATING_MIN:               # in the seating overhang itself
                spot = (m[0] + n[0] * mid / 2, m[1] + n[1] * mid / 2)
            else:                                   # just inside the cabinet line
                spot = beside(lay, (m[0] + n[0] * mid, m[1] + n[1] * mid), n, big, fs, 10)
            later(20, label, ax, lay, *spot, big, OH, fs, ec=OH, anchor=(q[0] + n[0] * mid / 2, q[1] + n[1] * mid / 2),
                  near=[beside(lay, m, neg(n), big, fs, 10)])          # moved away: its leader goes to the arrow
        else:                                       # an arrow from the edge to the cabinet line, the number boxed beside it
            kinds.add("off" if off_std else "bar" if r.get("verdict") == "raised bar" else "overhang")
            later(20, overhang_mark, ax, lay, sd, n, mid, txt, sty["oh"], off_std)

    # the installation gap along each red edge with a wall line (R4), written just outside it
    # Task 45: the real gap; any other size in orange with "!"; on a full-height splash a red edge with no wall line says so
    # in grey, and its bottom stands "on the counter"
    for g in sorted(res.get("gaps", []), key=lambda g: -g["side"].length):
        if not outer(g["piece"]) or g.get("step"):
            continue
        if not g.get("gap"):                         # along part of the edge too (Task 28)
            if g["piece"].tall:
                later(40, keyed, "nowall", gap_label, ax, lay, g["side"], "no wall line", NOWALL, sty["gap"], flat=phone, optional=phone)
            continue
        fine = g.get("fine") or (g["gap"][1] if g["gap"][1] >= tc.NO_GAP and calmed("R4", g["side"].middle) else None)
        txt = f"{tc.inch(fine)} gap" if fine else "no gap !" if g["gap"][1] < tc.NO_GAP else f"{tc.inch(g['gap'][1])} !"
        if sty.get("short"):                         # an email picture: its key says what a grey number along a red edge is
            txt = txt.removesuffix(" gap")
        kinds.add("gap")
        later(40, gap_label, ax, lay, g["side"], txt, GAP if fine else SEV["WARNING"], sty["gap"], flat=phone,
              optional=phone and bool(fine) and g["piece"].tall and g["side"].chord < SHORT_EDGE)    # a phone: where it fits
    if any(p.wall_lines for p in pieces if outer(p)) or any(g.get("far") and outer(g["piece"]) for g in res.get("gaps", [])):
        kinds.add("wall")
    returned = {h for r in res["returns"] for h in r["_handles"]}
    for p in (q for q in res["pieces"] if q.tall and outer(q)):
        for sd in p.sides:
            if sd.sits:
                later(41, keyed, "nowall", gap_label, ax, lay, sd, "on the counter", NOWALL, sty["gap"], flat=phone, optional=phone)
            elif sd.color in tc.POLISHED and sd.chord >= 1.0 and not any(x.handle in returned for x in sd.segs):
                # every polished stretch (a return has its own label, below); on a phone, on the pieces of a splash cut at
                # seams (Task 71: more edges in the same room), where it fits: the checklist says each piece's polish
                later(41, keyed, "polished", gap_label, ax, lay, sd, f"polish {tc.inch(sd.length)}", EDGE["green"], sty["gap"], flat=phone,
                      optional=phone and bool(p.part))
        places = tc.outlet_places(p)
        if places:
            sizes = [o["size"] for o in places]
            txt = ", ".join(f"{sizes.count(z)} outlet{'s' if sizes.count(z) > 1 else ''} {z}" for z in dict.fromkeys(sizes))
            b = p.bbox
            later(42, keyed, "outlet", put, ax, lay, places[0]["at"], txt, TEXT, sty["gap"], near=[(b[0] + (b[2] - b[0]) / 2, b[1] - 40 * pt),
                                                                               (b[0] + (b[2] - b[0]) / 2, b[1] - 70 * pt)],
                  optional=phone)
            for o in places:                         # its centre from the left end, where it fits
                q = o["at"]
                top = o["lp"]["poly"].bounds[3]
                later(43, keyed, "outlet", put, ax, lay, q, f"↔ {tc.inch(o['centre'])}", TEXT, max(sty["gap"] - 2, 8),
                      near=[(q[0], top + 14 * pt), (q[0], o["lp"]["poly"].bounds[1] - 14 * pt)], optional=True, lead=False)

    # range opening (R7): three arrows across it, each length beside its arrow
    for r in res.get("ranges", []):
        if not (outer(r["a"]) and outer(r["b"])):
            continue
        fs = sty["range"]
        kinds.add("range")
        mids = []
        one = phone and len({tc.inch(v) for v in r["values"]}) == 1      # on a phone: the same at all three, written once
        for (q, h), v in zip(r["arrows"], r["values"]):
            dim_arrow(ax, lay, q, h, 14, RNG, 2.0)
            mid = ((q[0] + h[0]) / 2, (q[1] + h[1]) / 2)
            mids.append(mid)
            d = tc.unit((h[0] - q[0], h[1] - q[1]))
            sd_, txt = (-d[1], d[0]), tc.inch(v)
            spots = []
            for f in (0.5, 0.25, 0.75):
                at = (q[0] + (h[0] - q[0]) * f, q[1] + (h[1] - q[1]) * f)
                spots += [beside(lay, at, sd_, txt, fs, 4), beside(lay, at, neg(sd_), txt, fs, 4)]
            if not one:
                later(35, label, ax, lay, *spots[0], txt, RNG, fs, ec=RNG, z=9, anchor=mid, near=spots[1:])
        txt = f"range opening · a {r['width']}\" range" + (" · too narrow" if r["narrow"] else "")
        if one:
            txt = txt.replace("range opening", f"range opening {tc.inch(r['values'][0])}", 1)
        if sty.get("short"):                         # an email picture: its key says what the arrows are
            txt = f"{tc.inch(r['values'][0]) + ' · ' if one else ''}a {r['width']}\" range" + (" · too narrow" if r["narrow"] else "")
        if phone:
            txt = txt.replace(" · ", "\n")
        fs = sty["range_text"]
        e = tc.unit((mids[-1][0] - mids[1][0], mids[-1][1] - mids[1][1])) if math.dist(mids[-1], mids[1]) > 1e-6 else r["sides"][0].direction
        spots = [beside(lay, mids[-1], e, txt, fs, 40, box=False), beside(lay, mids[0], neg(e), txt, fs, 40, box=False)]   # the front first
        opening = shapely.MultiPoint([q for ends in r["arrows"] for q in ends]).convex_hull
        later(36, label, ax, lay, *spots[0], txt, RNG, fs, box=False, anchor=mids[1], near=spots[1:], target=opening)

    # every splash's height, written across it
    for x in res.get("splashes", []):
        sp = x["piece"]
        if not outer(sp):
            continue
        short = min(sp.sides, key=lambda sd: sd.length)
        v = inward(short)
        o = min(0.12 * x["length"], 6.0)
        q0 = (short.p0[0] + v[0] * o, short.p0[1] + v[1] * o)
        q1 = (short.p1[0] + v[0] * o, short.p1[1] + v[1] * o)
        dim_arrow(ax, lay, q0, q1, 9, TEXT, 1.2)
        mid = ((q0[0] + q1[0]) / 2, (q0[1] + q1[1]) / 2)
        txt, fs = tc.inch(x["height"]), sty["splash"]
        kinds.add("splash")
        e = tc.unit((q1[0] - q0[0], q1[1] - q0[1]))
        spots = [beside(lay, mid, v, txt, fs, 4, box=False), beside(lay, q1, e, txt, fs, 4, box=False),
                 beside(lay, q0, neg(e), txt, fs, 4, box=False), beside(lay, mid, neg(v), txt, fs, 4, box=False)]
        later(45, label, ax, lay, *spots[0], txt, TEXT, fs, box=False, anchor=mid, near=spots[1:])

    # fireplace pieces (R8): a tick where a flat (yellow) stretch turns into bevel (green); its length beside it
    for fe in res.get("fireplace", []):
        if not outer(fe["_piece"]):
            continue
        for f in fe["flats"]:
            sd = f["side"]
            for x in f["into"]:
                q, nrm = x["point"], sd.normal
                ax.plot([q[0] - nrm[0] * 14 * pt, q[0] + nrm[0] * 14 * pt], [q[1] - nrm[1] * 14 * pt, q[1] + nrm[1] * 14 * pt],
                        color=TEXT, lw=3.0 * k, zorder=8, solid_capstyle="butt")
            txt, fs = f"flat {tc.inch(f['length'])}", sty["flat"]
            kinds.add("flat")
            spots = [beside(lay, sd.middle, sd.normal, txt, fs, 8), beside(lay, sd.middle, neg(sd.normal), txt, fs, 8)]
            for frac in (0.25, 0.75):
                at = sd.line.interpolate(frac * sd.line.length).coords[0]
                spots += [beside(lay, at, sd.normal, txt, fs, 8), beside(lay, at, neg(sd.normal), txt, fs, 8)]
            later(50, label, ax, lay, *spots[0], txt, FLAT, fs, ec=FLAT, z=9, anchor=sd.middle, near=spots[1:])

    # stretches drawn black (not those between two green edges, read as green), polish where the wall ends, corners
    greened = {id(path) for path in data.get("greened", [])}
    for path in data.get("bridged", []):
        if id(path) in greened or not path or not seg_ok(path[0]) or sty.get("closeup"):
            continue
        kinds.add("black")
        for s in path:
            x, y = seg_xy(s)
            ax.plot(x, y, color=BLK, lw=10 * k, alpha=0.35, zorder=4, solid_capstyle="round")
    for g in data.get("gaps", []):                  # a gap closed for the check (R0, Task 22): dashed, with its size
        if g["piece"] is None or not outer(g["piece"]):
            continue
        s = g["seg"]
        ax.plot([s.p0[0], s.p1[0]], [s.p0[1], s.p1[1]], color=OPEN_C, lw=2.4 * k, ls=(0, (2, 1.5)), zorder=4)
        kinds.add("open")
        txt = f"open {tc.inch(g['length'], 32)}" + (": polished?" if g.get("end") else "")   # the end of an overhang (2026-12-12)
        c = g["piece"].poly.centroid
        v = tc.unit((s.mid[0] - c.x, s.mid[1] - c.y))      # away from the piece
        later(13, label, ax, lay, *beside(lay, s.mid, v, txt, sty["open"], 14), txt, OPEN_C, sty["open"], ec=OPEN_C, anchor=s.mid,
              always_lead=True)
    for o in data.get("opens", []):                 # a gap too wide to close: its size, between its two ends
        a, b = o["ends"]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if sty.get("closeup") or not any(seg_ok(s) for s in data["segs"] if s.layer == tc.OUTLINE_LAYER and min(
                math.dist(s.p0, a), math.dist(s.p1, a)) <= tc.JOIN_TOL):
            continue
        kinds.add("open")
        txt = f"open {tc.inch(o['length'], 32)}"
        later(13, label, ax, lay, mid[0], mid[1], txt, OPEN_C, sty["open"], ec=OPEN_C, anchor=mid)
    for r in res["returns"]:
        p = r.get("_piece")
        if (p is not None and not outer(p)) or sty.get("closeup"):
            continue
        q, col = r["point"], (BLK if r["black"] else POL)
        kinds.add("black" if r["black"] else "polish")
        ax.add_patch(Circle(q, 16 * pt, fc="none", ec=col, lw=3 * k, zorder=8))
        lay.keepout.append(Point(q).buffer(16 * pt))
        txt = tc.return_short(r) if r["black"] else "polish " + tc.return_short(r).replace(", corner", ",\ncorner")
        c = p.poly.centroid if p is not None else Point(q)
        v = tc.unit((q[0] - c.x, q[1] - c.y))
        if phone:                                    # on two lines: a phone's text size makes it wide
            txt = txt.replace(", ", ",\n")
        later(14, label, ax, lay, q[0] + v[0] * 70 * pt, q[1] + v[1] * 70 * pt, txt, col, sty["ret"], ec=col, anchor=q,
              always_lead=True, lead_start=16 * pt, lead_lw=1.5)
    for c in res["corners"]:
        if c["verdict"] == "flag" and keep(c["piece"]) and not calmed("R6", c["at"]):
            kinds.add("ring")
            ax.add_patch(Circle(c["at"], 22 * pt, fc="none", ec=SEV["CRITICAL"], lw=3.2 * k, zorder=8))
            lay.keepout.append(Point(c["at"]).buffer(22 * pt))
    for _, f in marked:                              # the spots the markers point at stay clear (an email picture: room
        if f.at is not None:                         # for the arrow's head and the texts' margins)
            lay.keepout.append(Point(f.at).buffer((16 if phone else 6) * pt))

    # ---- the texts
    barred = {id(b["_piece"]) for b in res.get("bars", [])}
    for p in res["pieces"]:
        if outer(p):
            txt = p.label + ("  ·  raised bar" if id(p) in barred else "  ·  island" if tc.is_island(p) else "")
            tall = next((t for t in res.get("talls", []) if t["piece"] is p), None)
            if tall is not None and tall["top_words"]:           # Task 45: its tallest point too
                txt = p.label + "  ·  " + tall["top_words"]
            later(10, piece_label, ax, lay, p, txt, sty["piece"], near_first=phone)
    spots = radius_spots(res, keep, cutouts=inside)
    once = set()
    for at, away, txt, p, cut in spots:
        if cut and phone:                            # an email picture: one note per cut-out and radius, not one per corner
            lp = min(p.inner_loops, key=lambda lp: lp["poly"].exterior.distance(Point(at))) if p.inner_loops else None
            if not here(at) or (id(lp), txt) in once:
                continue
            once.add((id(lp), txt))
        if cut:
            within(70, "radius", txt, radius_note, ax, lay, at, away, txt, sty["inner_radius"], p)
        elif outer(p):
            later(70, noted("radius", radius_note), ax, lay, at, away, txt, sty["radius"], p, optional=phone)
    for o in data.get("loose", []):                 # black outlines that are not pieces (R0): their size, or the knee wall
        if not loose_ok(o) or sty.get("closeup"):
            continue
        c = o["poly"].representative_point()
        txt = f"knee wall {tc.inch(o['short'])}" if o["what"] and "knee wall" in o["what"] else \
            "tall splash to come" if o.get("tall") else tc.outline_text(o).replace(", not a plain rectangle", "")
        ang = math.degrees(math.atan2(o["dir"][1], o["dir"][0]))
        ang = ang - 180 if ang > 90 else ang + 180 if ang <= -90 else ang
        kinds.add("tall" if o.get("tall") else "loose")
        later(80, label, ax, lay, c.x, c.y, txt, LOOSE, sty["loose"], box=False, near=[(c.x, c.y, ang)], target=o["poly"])
    minx, maxx, miny, maxy = extent(res)
    home = ((minx + maxx) / 2, (miny + maxy) / 2)
    for i, f in marked:          # numbered markers, away from the piece, with an arrow to the spot: early on the sheet, so
        if f.at is not None:     # that their arrows find a way through; on an email picture, where the drawing is small,
            # just after the overhang numbers, which have only the spots by their edges (a marker goes anywhere)
            later(21 if phone else 12, f_marker, ax, lay, i, f, sty["F"], pieces, home,
                  loose=[o for o in data.get("loose", []) if loose_ok(o)], cross=not phone, txt=(sty.get("labels") or {}).get(i))
    for poly in crossed:                             # its words, early: they say what the cross means
        c = poly.centroid
        b = poly.bounds
        later(14, label, ax, lay, c.x, b[3], f"do not cut ({tc.TEMPLATER})", SEV["CRITICAL"], sty["cutout"], box=False,
              near=[(c.x, b[3] + 14 * k / lay.ppu), (c.x, b[1] - 14 * k / lay.ppu)], target=poly)
    for _, _, fn, a, kw in sorted(todo, key=lambda t: t[:2]):
        fn(*a, **kw)
    return dict(radii=len(spots), off=offs > 0, kinds=kinds, inner=inner, missed=missed)


def crossed_cutouts(res, keep=None) -> list:
    """The drawn cut-outs the templater said not to cut (Task 46: res["do_not_cut"], their ids as in the facts, p1c3), as
    polygons, on the pieces `keep` takes."""
    ids = set(res.get("do_not_cut") or [])
    out = []
    if not ids:
        return out
    for k, p in enumerate(res.get("wholes") or res["pieces"], 1):
        if keep is not None and not keep(p) and not any(q.whole is p and keep(q) for q in res["pieces"]):
            continue
        for j, loop in enumerate(tc.cutout_loops(res["data"], p), 1):
            if f"p{k}c{j}" in ids and not loop[3].is_empty:
                out.append(loop[3])
    return out


# ----------------------------------------------------------------------------
# the markup sheet
# ----------------------------------------------------------------------------
def markup_sheet(res, out_png):
    job = res["job"]
    nf = numbered(res)
    marked = [(i, f) for i, f in nf if f.severity in SEV]
    if res.get("labels") is None:                    # the email pictures set them; without them, as they would have
        assign_labels(res)
    labels = res["labels"]
    minx, maxx, miny, maxy = extent(res)
    span = max(maxx - minx, maxy - miny, 1.0)
    pad = 0.09 * span

    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    ax = fig.add_axes([0.01, 0.03, 0.70, 0.86])
    side = fig.add_axes([0.725, 0.03, 0.265, 0.86])
    side.axis("off")
    ax.axis("off")
    scale = min(0.70 * W_IN / (maxx - minx + 2 * pad), 0.86 * H_IN / (maxy - miny + 2 * pad))   # inches of paper per drawing inch
    # with equal aspect the axes show more than the limits along one direction: that is all room for labels
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    hw, hh = 0.70 * W_IN / scale / 2, 0.86 * H_IN / scale / 2
    ax.set_xlim(cx - hw, cx + hw)                    # exactly the axes' shape, so equal aspect changes nothing
    ax.set_ylim(cy - hh, cy + hh)
    ax.set_aspect("equal")
    lay = Layout(72 * scale, bounds=(cx - hw, cx + hw, cy - hh, cy + hh), ax=ax)

    draw_template(ax, res, texts=False)
    drawn = draw_marks(ax, lay, res, dict(SHEET, labels=labels), marked=marked)
    draw_dims(ax, lay, res, SHEET["dim"])            # the templater's labels last, only where they are free

    # title
    counts = {s: sum(1 for _, f in nf if f.severity == s) for s in SEV}
    fireplace = job["type"] == "fireplace"
    hearths = [fe for fe in res.get("fireplace", []) if fe.get("hearth")]
    others = [fe for fe in res.get("fireplace", []) if not fe.get("hearth")]
    edges = ("green = polish" if others and not hearths else "hearth: yellow = flat edge, green = eased polish; surround: green = polish"
             if others else "yellow = flat edge, green = eased polish")   # a profile only where the templater names one (Task 47)
    jt = tc.type_text(job) or "not known"
    fig.text(0.01, 0.962, f"{job['name']}  —  template check {tc.VERSION}", fontsize=24, weight="bold", va="center", color=TEXT)
    fig.text(0.01, 0.927, f"type: {jt}   ·   {counts['CRITICAL']} critical   ·   {counts['WARNING']} warnings   ·   "
             f"{counts['CHECK']} checks   ·   "
             + (edges if fireplace else "green numbers = overhang past the cabinet line"),
             fontsize=15, va="center", color="#333")

    findings_panel(side, marked, fireplace, bool(res.get("bars")), drawn["radii"] > 0, drawn["off"], flats=not others or bool(hearths),
                   labels=labels, seams="seam" in drawn["kinds"])
    fig.savefig(out_png, **SAVE)
    cut = cut_count(ax)
    plt.close(fig)
    return dict(cut=cut)


def findings_panel(side, marked, fireplace=False, bars=False, radii=False, off=False, flats=True, labels=None, seams=False):
    """The numbered findings, then the key; smaller type when there are many, and a cut-off line if still too many.
    A fireplace job has its own key: no cabinet lines, sinks, ranges, installation gap or corner rings there (R8).
    With a raised bar on the drawing (R1r) the key says what its green numbers are, and with an overhang off its standard
    (R1) what the yellow ones are."""
    key = [(OH, "overhang past the cabinet line (over 8\": large dimension)")] + \
          ([(OFF_LINE, "yellow: off the standard (front 1 1/2\", side 3/4\"–1\")")] if off else []) + \
          ([(OH, "raised bar: overhang past the knee wall")] if bars else []) + [
           (SINK, "sink cabinet: width × depth; sink: free space to each panel"),
           (SET, "setback: cut-out to the front edge and to the wall"), (RNG, "range opening, at the back, middle and front"),
           (GAP, "installation gap along the red edge: the real gap"),
           (EDGE["black"], "black: wall line, drawn just outside the edge"),
           (POL, "polish where the wall ends"), (BLK, "drawn black: polished or not?"),
           (SEV["CRITICAL"], "red ring: corner with no radius; red band: sink past a panel")]
    if fireplace:                                    # flats=False: no hearth, so no flat edge and no bevel (R8)
        key = [(FLAT, "flat edge (yellow): its length; tick: where the green edge starts")] if flats else []
        key += [(POL, "polish where the wall ends"), (BLK, "drawn black: polished or not?")]
    if radii:
        key.append((NOTE, 'R 1/4" = corner radius'))
    if seams:
        key.append((EDGE["red"], "seam, dashed red: the piece is cut in two there"))
    for fs, wrap in ((12.5, 50), (11, 58), (9.5, 66)):
        rows = [textwrap.fill(f.title if f.piece in ("job", "drawing") else f"{f.piece}: {f.title}", wrap) for _, f in marked]
        need = sum(r.count("\n") + 1 for r in rows) * fs * 1.32 + len(rows) * fs * 0.5
        if need <= (0.86 * H_IN * 72) * 0.72:
            break
    line = fs * 1.32 / (0.86 * H_IN * 72)                       # one text line, in panel fractions
    y = 1.0
    side.text(0, y, "Findings", fontsize=18, weight="bold", va="top", color=TEXT)
    y -= 0.045
    room = max(0.33, 0.042 + 0.032 * (len(key) - 1))           # keep the key, all of it on the sheet (Task 22)
    for k, ((i, f), body) in enumerate(zip(marked, rows)):
        h = (body.count("\n") + 1) * line + 0.5 * fs / (0.86 * H_IN * 72)
        if y - h < room:
            side.text(0, y, f"… and {len(marked) - k} more in the full report", fontsize=fs, va="top", color="#555")
            y -= 1.5 * line
            break
        side.text(0, y, (labels or {}).get(i) or f"F{i}", fontsize=fs, weight="bold", color="white", va="top",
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
# the email pictures: one per group of tops, its notes on the right (2026-12-10)
# ----------------------------------------------------------------------------
def groups(res, pairs=True):
    """The groups of tops for the email pictures: each top with its splashes and whatever is drawn right beside it (its
    knee wall, an outline within LOOSE_NEAR); tops that face each other across a range opening stay together. In
    reading order, top to bottom, then left to right. Every line drawn and every dimension label goes to one group: its
    own piece's or outline's, else the nearest. A drawing with no piece is one group, everything drawn on it.
    Returns [dict(pieces, loose, extent, shape, segs (ids), texts (ids))]."""
    data = res["data"]
    tops = [p for p in res["pieces"] if p.kind == "top"]
    if not tops:                                     # no piece to group (R0: nothing closed): one picture of it all
        x0, x1, y0, y1 = extent(res)
        return [dict(pieces=list(res["pieces"]), loose=list(data.get("loose", [])), extent=(x0, x1, y0, y1),
                     shape=shapely.box(x0, y0, x1, y1), texts={id(t) for t in data.get("texts", [])},
                     segs={id(s) for s in data["segs"] if s.layer not in tc.ANNOTATION_LAYERS})]
    root = {id(p): id(p) for p in tops}

    def find(x):
        while root[x] != x:
            x = root[x]
        return x
    for p in tops:                                   # the pieces of one splash, cut at its seams: always together (Task 71)
        first = next((q for q in tops if p.whole is not None and q.whole is p.whole), p)
        root[find(id(p))] = find(id(first))
    for r in res.get("ranges", []) if pairs else []:  # the two tops of a range opening
        if id(r["a"]) in root and id(r["b"]) in root:
            root[find(id(r["a"]))] = find(id(r["b"]))
    by_root = {}
    for p in tops:
        by_root.setdefault(find(id(p)), dict(pieces=[], loose=[]))["pieces"].append(p)
    gs = list(by_root.values())

    def nearest(geom):                               # (how far, which group) for the group of tops nearest a shape
        return min((min(q.poly.distance(geom) for q in g["pieces"] if q.kind == "top"), i) for i, g in enumerate(gs))
    for p in res["pieces"]:                          # splashes go with their top
        if p.kind != "top":
            top = getattr(p, "belongs_to", None)
            i = next((i for i, g in enumerate(gs) if any(q is top for q in g["pieces"])), None)
            gs[nearest(p.poly)[1] if i is None else i]["pieces"].append(p)
    knee = {id(b["_outline"]): b["_piece"] for b in res.get("bars", []) if b.get("_outline") is not None}
    alone = []
    for o in data.get("loose", []):                  # a knee wall with its bar; another outline with the nearest tops
        bar = knee.get(id(o))
        i = next((i for i, g in enumerate(gs) if any(q is bar for q in g["pieces"])), None) if bar is not None else None
        if i is None:
            d, i = nearest(o["poly"])
            if d > LOOSE_NEAR:
                alone.append(dict(pieces=[], loose=[o]))
                continue
        gs[i]["loose"].append(o)
    gs += alone
    for g in gs:
        g["shape"] = unary_union([q.poly for q in g["pieces"]] + [o["poly"] for o in g["loose"]])
        b = g["shape"].bounds
        g["extent"] = (b[0], b[2], b[1], b[3])
        g["segs"], g["texts"] = set(), set()
    gs.sort(key=lambda g: (-round(g["extent"][3], 1), g["extent"][0]))
    own = {}
    for i, g in enumerate(gs):
        for q in g["pieces"]:
            for s in list(q.segs) + [s for lp in q.inner_loops for s in lp["segs"]]:
                own[id(s)] = i
        for o in g["loose"]:
            for s in o["segs"]:
                own[id(s)] = i

    def home(pt):
        return min(range(len(gs)), key=lambda j: gs[j]["shape"].distance(pt))
    for s in data["segs"]:
        if s.layer not in tc.ANNOTATION_LAYERS:
            gs[own[id(s)] if id(s) in own else home(Point(s.mid))]["segs"].add(id(s))
    for t in data.get("texts", []):
        gs[home(Point(t["p"]))]["texts"].add(id(t))
    # never cropped (Task 22): a group's frame takes every line it draws whole; a line that runs into another group's
    # tops brings the two groups together, so that it is not drawn half over an empty space
    segs = {id(s): s for s in data["segs"]}

    def runs_into(g, h):                             # a line of g's that crosses into one of h's pieces
        inner = unary_union([q.poly for q in h["pieces"]]).buffer(-0.05)
        return not inner.is_empty and any(LineString(segs[k].points(0.25)).intersects(inner) for k in g["segs"]
                                          if segs[k].kind != "CIRCLE")
    while len(gs) > 1:
        hit = next(((i, j) for i, g in enumerate(gs) for j, h in enumerate(gs) if i != j and h["pieces"] and runs_into(g, h)), None)
        if hit is None:
            break
        a, b = gs[hit[0]], gs[hit[1]]
        a["pieces"] += b["pieces"]
        a["loose"] += b["loose"]
        a["segs"] |= b["segs"]
        a["texts"] |= b["texts"]
        a["shape"] = unary_union([q.poly for q in a["pieces"]] + [o["poly"] for o in a["loose"]])
        del gs[hit[1]]
    for g in gs:
        g["extent"] = group_extent(res, g)
    gs.sort(key=lambda g: (-round(g["extent"][3], 1), g["extent"][0]))
    return gs


def group_of(gs, f):
    """The group a finding is about: the one with its piece (the nearest of them to its place, when labels repeat),
    else the one nearest its place."""
    if f.at is None:
        return None
    pt = Point(f.at)
    cands = [j for j, g in enumerate(gs) if any(q.label == f.piece for q in g["pieces"])] or list(range(len(gs)))
    return min(cands, key=lambda j: gs[j]["shape"].distance(pt)) if cands else None


def quarter_turn(g):
    """0 for a group drawn less than TURN_MIN times as tall as it is wide; else the quarter turn that lays it across
    (degrees, counter-clockwise): the one that puts the most wall (red edge) at the top (the shop's drawings have the
    wall at the back), else counter-clockwise, so that what was its top end is read first, at the left. The bottom edge
    of a full-height splash stands on the counter: no wall."""
    x0, x1, y0, y1 = g["extent"]
    if y1 - y0 < TURN_MIN * (x1 - x0):
        return 0

    def up(deg):
        return sum(sd.length * max(0.0, turn(sd.normal, deg)[1])
                   for p in g["pieces"] for sd in p.sides if sd.color == "red" and not sd.sits)
    return -90 if up(-90) > up(90) + 1e-6 else 90


def _is_xy(v):
    return isinstance(v, tuple) and len(v) == 2 and all(isinstance(c, (int, float)) for c in v)


def _turned(obj, deg, memo, name=None):
    """A copy of obj, whatever the check stores, with every shape, point and direction in it turned `deg` about the
    origin. Turning about the origin keeps what is stored as a distance along a direction right (a sink's frame).
    memo maps id(original) -> its copy, as copy.deepcopy's does."""
    if name in TURN_POINTS and _is_xy(obj):
        return turn(obj, deg)
    if name in TURN_VECTORS and _is_xy(obj):
        return turn(obj, deg)
    if name in TURN_PAIRS and isinstance(obj, tuple) and len(obj) == 2 and all(_is_xy(q) for q in obj):
        return tuple(turn(q, deg) for q in obj)
    if name in TURN_PAIR_LISTS and isinstance(obj, list):
        return [tuple(turn(q, deg) for q in pair) for pair in obj]
    if obj is None or isinstance(obj, (str, bytes, int, float, bool)):
        return obj
    if id(obj) in memo:
        return memo[id(obj)]
    if isinstance(obj, BaseGeometry):
        out = memo[id(obj)] = affinity.rotate(obj, deg, origin=(0, 0))
    elif isinstance(obj, tc.Seg):
        out = memo[id(obj)] = copy.copy(obj)
        out.p0, out.p1, out.center = (turn(q, deg) if q is not None else None for q in (obj.p0, obj.p1, obj.center))
        if obj.a0 is not None:
            out.a0, out.a1 = (obj.a0 + deg) % 360, (obj.a1 + deg) % 360
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):          # a side, a piece, a finding ...
        out = memo[id(obj)] = copy.copy(obj)
        for f in dataclasses.fields(obj):
            setattr(out, f.name, _turned(getattr(obj, f.name), deg, memo, f.name))
    elif isinstance(obj, dict):
        out = memo[id(obj)] = {}
        for k, v in obj.items():
            out[k] = _turned(v, deg, memo, k)
    elif isinstance(obj, list):
        out = memo[id(obj)] = []
        out.extend(_turned(v, deg, memo) for v in obj)
    elif isinstance(obj, tuple):
        out = tuple(_turned(v, deg, memo) for v in obj)
    else:                                            # sets of handles and the like: nothing to turn
        out = obj
    return out


def turned(res, g, marked, deg):
    """The check's result with the drawing turned `deg` (a copy: res is not touched), with the group and its markers in
    that copy. Only where things are changes: every label, measurement and F number stays the same, and every text is
    still written upright."""
    memo = {}
    r2 = _turned(res, deg, memo)
    for t in r2["data"].get("texts", []):
        a = ((t.get("rot", 0) or 0) + deg) % 180
        t["rot"] = a - 180 if a > 90 else a
    g2 = dict(pieces=[memo[id(p)] for p in g["pieces"]], loose=[memo[id(o)] for o in g["loose"]],
              segs={id(memo[i]) for i in g["segs"] if i in memo}, texts={id(memo[i]) for i in g["texts"] if i in memo})
    g2["shape"] = unary_union([q.poly for q in g2["pieces"]] + [o["poly"] for o in g2["loose"]])
    g2["extent"] = group_extent(r2, g2)
    return r2, g2, [(i, _turned(f, deg, memo)) for i, f in marked]     # (one at its final level is not in the result itself)


def email_pictures(res, out_dir, stem="email", first=0, focus=None, levels=None, split=None):
    """The drawing for the email to the templater (2026-12-10): one picture per group of tops (groups()), drawn for a
    phone rather than cut from the sheet. The drawing only (no title, findings or key), the group's own labels and F
    markers (the same numbers as the sheet and the report), every label at least EMAIL_MIN_PT (about 25 px when shown
    COMPUTER_PX wide), no text on a line. Landscape: a group drawn taller than wide is turned a quarter turn first
    (quarter_turn()), its texts upright; no picture is more than LANDSCAPE times as tall as it is wide. On the right a
    panel (email_panel()): the notes of the checklist rows with an F number on the picture, and the key. PNG, EMAIL_W_PX
    wide. What the sheet draws inside the sinks and cut-outs is drawn too, smaller (EMAIL); when it does not all fit, the
    group is drawn without it and a close-up of its sinks follows its picture (sink_window(), CLOSEUP), with its own
    panel. Returns [dict(png, pieces (the tops), findings (F numbers), size (w, h in px), turned (degrees, 0 when not),
    group (its number), closeup (True for a close-up of the sinks), inner (the values drawn inside the sinks), letter
    (Task 27: the picture's letter, A, B ..., from `first`, the index of the drawing's first letter in the email; a
    close-up takes its group's), labels (the labels on it))], in reading order, as drawn: a close-up right after its group.
    Every finding with a marker or a checklist row gets a label (label_order, number_labels): its picture's letter and its
    number among that letter's findings, in the checklist's order; one on no picture takes the first picture's letter. A
    group split into one picture per top gives each its own letter. Sets res["labels"] ({F number: label}), which the
    sheet then uses. focus (Task 60): the F numbers whose finding gets a close-up of its own (pick_focus), each right
    after its group's pictures (focus_picture(); its entry has `focus`, its F number, and `level`).
    levels (Task 75): {F number: level}, the findings the AI review lowered, for the pictures drawn again after it: one
    lowered to a note has no mark and no row in the panel, one lowered to a CHECK has a CHECK's colour. Every other label
    stays: they are given before the review's levels count (a gap in the numbers is fine), and split (the groups the first
    pictures were split in, res["split"]) keeps the letters."""
    os.makedirs(out_dir, exist_ok=True)
    whole, gs = res, groups(res)
    rows = checklist_rows(res)
    nf = dict(numbered(res))
    order = label_order(res, rows)
    home = {i: group_of(gs, nf[i]) if nf[i].at is not None else None for i in order}
    lost = [i for i in order if home[i] is None]     # on no picture: the letter of the drawing's first picture
    if levels:
        res = dict(res, calm=[dict(rule=nf[i].rule, at=nf[i].at) for i, lv in levels.items() if i in nf and lv not in SEV and nf[i].at is not None])
        rows = checklist_rows(res, levels)
        nf = {i: dataclasses.replace(f, severity=levels[i]) if levels.get(i, f.severity) != f.severity else f for i, f in nf.items()}
    was_split = []
    mine = {j: [(i, f) for i, f in nf.items() if f.severity in SEV and f.at is not None and home.get(i) == j]
            for j in range(len(gs))}
    out, labels, k = [], {}, first
    words = focus_words(res, focus) if focus else {}
    for j, g in enumerate(gs):
        ids = [i for i in order if home[i] == j or (j == 0 and i in lost)]
        labs = number_labels(ids, {i: letter(k) for i in ids})
        again = split is not None and j in split                  # split before the review: the same letters now
        pics = [] if again else _group_pictures(res, g, mine[j], rows, out_dir, f"{stem}-{j + 1}", labs, letter(k))
        top_count = sum(1 for p in g["pieces"] if p.kind == "top")
        if again or split is None and pics[0]["crowd"]["forced"] and top_count > 1:    # still no room: one picture per top
            was_split.append(j)                                   # (Task 21: "split the group. Never crowd it."), a letter each
            parts = [h for h in groups(res, pairs=False)
                     if h["pieces"] and all(any(q is p for p in g["pieces"]) for q in h["pieces"])]
            part = {i: (group_of(parts, nf[i]) if nf[i].at is not None and home[i] == j else None) for i in ids}
            pics, labs = [], {}
            for n, h in enumerate(parts):
                mine_n = [i for i in ids if (part[i] if part[i] is not None else 0) == n]
                labs_n = number_labels(mine_n, {i: letter(k + n) for i in mine_n})
                labs.update(labs_n)
                pics += _group_pictures(res, h, [(i, f) for i, f in mine[j] if part.get(i) == n], rows, out_dir,
                                        f"{stem}-{j + 1}-{n + 1}", labs_n, letter(k + n))
            k += len(parts)
        else:
            k += 1
        labels.update(labs)
        if focus:                                    # Task 60: a close-up of each CRITICAL and WARNING, after its group
            pics = _with_focus(res, pics, [i for i in ids if i in focus], labs, words, nf, out_dir, f"{stem}-{j + 1}")
        out += pics
    if not gs:                                       # nothing grouped: every label on the drawing's one letter
        labels = number_labels(order, {i: letter(first) for i in order})
    whole.update(labels=labels, split=was_split)
    k = 0
    for p in out:                                    # numbered in order; a close-up takes its group's number
        k += not p["closeup"]
        p["group"] = k
    return out


def _group_pictures(res, g, mine, rows, out_dir, stem, labels=None, letter_=None):
    """One group's email picture, and the close-ups of its sinks when what is inside them does not fit in it. labels:
    {F number: label} of the findings on it; letter_: its letter (Task 27)."""
    png = os.path.join(out_dir, f"{stem}.png")
    deg = quarter_turn(g)
    r2, g2, marked = turned(res, g, mine, deg) if deg else (res, g, mine)
    sty = dict(EMAIL, turned=True) if deg else dict(EMAIL)
    sty.update(labels=labels or {}, letter=letter_)
    tops = [p.label for p in g["pieces"] if p.kind == "top"]

    def on_it(ids):                              # the labels on a picture, in their order
        return sorted((labels[i] for i in ids if labels and i in labels), key=label_key)
    pic = email_picture(r2, g2, marked, png, sty=sty, notes=panel_notes(rows, mine, labels))
    closes = []
    if pic["missed"]:                            # the values inside the sinks do not all fit: drawn apart, close up
        pic = email_picture(r2, g2, marked, png, sty=dict(sty, inside=False), notes=panel_notes(rows, mine, labels))
        wins = sink_windows(r2, g2)
        for c, (kind, win) in enumerate(wins, 1):
            cpng = os.path.join(out_dir, f"{stem}-{kind}-{c}.png")
            inwin = [(i, f) for i, f in marked if f.at is not None and win[0] <= f.at[0] <= win[1] and win[2] <= f.at[1] <= win[3]]
            for extra in (CLOSEUP, CLOSEUP_SMALL, dict(CLOSEUP_SMALL, force_inside=True)):   # 22 pt, else 16, else all
                close = email_picture(r2, dict(g2, extent=win), inwin, cpng, sty=dict(sty, window=win, **extra),
                                      notes=panel_notes(rows, inwin, labels))
                if not close["missed"]:
                    break
            same = sum(1 for kd, _ in wins if kd == kind)
            closes.append(dict(png=cpng, pieces=tops, findings=[i for i, _ in inwin], size=close["size"], turned=deg,
                               closeup=f"{kind} close-up" + (f" {sum(1 for kd, _ in wins[:c] if kd == kind)}/{same}"
                                                             if same > 1 else ""), inner=close["inner"], crowd=close["crowd"],
                               cut=None, letter=letter_, labels=on_it([i for i, _ in inwin])))   # a close-up shows part of a top
    return [dict(png=png, pieces=tops, findings=[i for i, _ in mine], size=pic["size"], turned=deg, closeup=False,
                 inner=pic["inner"], crowd=pic["crowd"], cut=pic["cut"], letter=letter_, labels=on_it([i for i, _ in mine]))] + closes


CLOSEUP = dict(closeup=True, setback=22, sinkcab=22, fit=22, used=22, inner_radius=22)     # a close-up of the sinks
CLOSEUP_SMALL = dict(CLOSEUP, setback=16, sinkcab=16, fit=16, used=16, inner_radius=16)


def sink_windows(res, g):
    """What the close-ups of a group show (Task 21): one per sink cabinet box on its tops, with the loops drawn inside it
    (the sink, a cut-out) and their setback arrows; one per loop outside every box (a cut-out, a cooktop) with its
    setback arrows; each with room round it. [(kind: 'sink', 'cooktop' or 'cut-out', (x0, x1, y0, y1))], left to right."""
    ids = {id(p) for p in g["pieces"]}
    backs = [(Point(r["at"]), [LineString(v["arrow"]) for v in (r["front"], r["back"])])
             for r in res.get("setbacks", []) if id(r["piece"]) in ids]
    loops = [lp for p in g["pieces"] for lp in p.inner_loops if lp["kind"] != "outlet"]
    items, used = [], set()
    for c in tc.sink_cabinets(res["survey"]):
        if id(c["_row"]["piece"]) not in ids:
            continue
        box = c["_row"]["cabinet"]["poly"]
        near = box.buffer(1.0)
        mine = [lp for lp in loops if near.contains(lp["poly"].representative_point())]
        used.update(id(lp) for lp in mine)
        items.append(("sink", [box] + [lp["poly"] for lp in mine] + [a for pt, arrows in backs if near.contains(pt) for a in arrows]))
    for lp in loops:
        if id(lp) in used:
            continue
        near = lp["poly"].buffer(1.0)
        kind = "cooktop" if lp["kind"] == "cooktop" else "sink" if lp["kind"] in ("sink", "drop-in") else "cut-out"
        items.append((kind, [lp["poly"]] + [a for pt, arrows in backs if near.contains(pt) for a in arrows]))
    out = []
    for kind, shapes in items:
        b = unary_union(shapes).bounds
        m = max(4.0, 0.15 * max(b[2] - b[0], b[3] - b[1]))
        out.append((kind, (b[0] - m, b[2] + m, b[1] - m, b[3] + m)))
    return sorted(out, key=lambda t: (t[1][0], -t[1][3]))


def _ybounds(ax, art):
    """The lowest and highest point of a line or a patch, in drawing inches."""
    if hasattr(art, "get_xydata"):
        xy = np.asarray(art.get_xydata(), float)
    else:
        if hasattr(art, "_dpi_cor"):
            art._dpi_cor = ax.figure.dpi / 72
        polys = art.get_transform().transform_path(art.get_path()).to_polygons(closed_only=False)   # not the close codes' (0, 0)
        if not polys:
            return None
        xy = ax.transData.inverted().transform(np.concatenate(polys))
    xy = xy[np.isfinite(xy).all(axis=1)]
    return (float(xy[:, 1].min()), float(xy[:, 1].max())) if len(xy) else None


def checklist_rows(res, levels=None):
    """The email's checklist rows for this drawing (email_rows.drawing_rows), before the AI review; with levels ({F
    number: the review's level}), as the email shows them after it (Task 75)."""
    notes = {f"D1-F{i}": dict(verdict="lower", new_severity=lv) for i, lv in (levels or {}).items()}
    return email_rows.drawing_rows(tc.to_dict(res), 1, notes)


def panel_notes(rows, marked, labels=None):
    """The notes of one picture: each checklist row with a marker on it, once, with only this picture's markers,
    coloured as they are: [([(label, colour)], row, note)], in the checklist's order; label: the finding's label (A1 ...,
    Task 27), else its F number. A marker with no row (none should be) gets its finding's title, so that every marker on
    the picture is in the panel."""
    colour = {i: SEV[f.severity] for i, f in marked}
    name = {i: (labels or {}).get(i) or i for i in colour}
    out, seen = [], set()
    for r in rows:
        hit = [n for n in r.get("ids", []) if n in colour]
        if hit:
            hit.sort(key=lambda n: label_key(name[n]) if isinstance(name[n], str) else ("", n))
            out.append(([(name[n], colour[n]) for n in hit], r["row"], r["note"].replace("**", "")))
            seen.update(hit)
    out += [([(name[i], colour[i])], f.piece if f.piece not in ("job", "drawing") else "Drawing", f.title)
            for i, f in marked if i not in seen]
    return out


def _tsize(fig, text, fs, weight="normal"):
    """(w, h) in points of a text as the renderer lays it out."""
    t = Text(0, 0, text, fontsize=fs, weight=weight)
    t.set_figure(fig)
    bb = t.get_window_extent(fig.canvas.get_renderer())
    return bb.width * 72 / fig.dpi, bb.height * 72 / fig.dpi


def _wrap(fig, text, fs, weight, width, first=None):
    """The lines of a text no wider than `width` points (its first line no wider than `first`, when given)."""
    lines, cur, limit = [], "", width if first is None else first
    for w in text.split():
        trial = f"{cur} {w}" if cur else w
        if cur and _tsize(fig, trial, fs, weight)[0] > limit:
            lines.append(cur)
            cur, limit = w, width
        else:
            cur = trial
    return lines + [cur] if cur else lines


def _panel_blocks(fig, notes, key, fs, width, letter=None):
    """The panel at type size fs, as blocks from the top: (kind, height, [(dx, dy, text, size, weight, colour, badge)]),
    in points from the block's top-left corner; badge: the fill of the box round an F number, else None."""
    lh = _tsize(fig, "Ag|()", fs)[1] * 1.2                 # one line of text
    hh = _tsize(fig, "Ag|()", PANEL_HEAD_FS, "bold")[1] * 1.2
    pad, gap = 0.25 * fs, 0.4 * fs                        # the F box's padding (as the round box draws it), between boxes
    blocks = [("head", hh + 0.25 * fs, [(0, 0, f"{letter} · Notes" if letter else "Notes", PANEL_HEAD_FS, "bold", PANEL_TEXT, None)])]
    for badges, row, note in notes:
        ops, x, top = [], 0.0, 0.0
        for n, col in badges:
            mark = n if isinstance(n, str) else f"F{n}"     # a label (A1 ...), else an F number
            w, h = _tsize(fig, mark, fs, "bold")
            ops.append((x + pad, pad, mark, fs, "bold", "white", col))
            x += w + 2 * pad + gap
            top = max(top, h + 2 * pad)
        name = _wrap(fig, row, fs, "bold", width, first=width - x)
        if name and _tsize(fig, name[0], fs, "bold")[0] > width - x:      # not even its first word fits beside the boxes
            name = _wrap(fig, row, fs, "bold", width)
            y = top + 0.15 * fs
        else:
            ops.append((x, pad, name[0], fs, "bold", PANEL_TEXT, None))
            name, y = name[1:], max(top, pad + lh) + 0.1 * fs
        for line in name:
            ops.append((0, y, line, fs, "bold", PANEL_TEXT, None))
            y += lh
        for line in _wrap(fig, note, fs, "normal", width):
            ops.append((0, y, line, fs, "normal", PANEL_GREY, None))
            y += lh
        blocks.append(("note", y + 0.55 * fs, ops))
    if not notes:
        blocks.append(("none", lh + 0.55 * fs, [(0, 0, "Nothing to fix here", fs, "normal", PANEL_GREY, None)]))
    if key:
        blocks.append(("head", hh + 0.25 * fs + 0.3 * fs, [(0, 0.3 * fs, "On the drawing", PANEL_HEAD_FS, "bold", PANEL_TEXT, None)]))
        sw = _tsize(fig, "■", fs)[0] + 0.5 * fs
        for col, words in key:
            lines = _wrap(fig, words, fs, "normal", width - sw)
            ops = [(0, 0, "■", fs, "normal", col, None)] + [(sw, k * lh, ln, fs, "normal", PANEL_TEXT, None) for k, ln in enumerate(lines)]
            blocks.append(("key", len(lines) * lh + 0.25 * fs, ops))
    return blocks


def email_panel(fig, notes, kinds, tallest, letter=None):
    """The panel on the right of an email picture (the shop, 2026-12-10: "I think we need to see all notes as well on
    the right in the email"): "Notes", one entry per checklist row with an F number on the picture (its F boxes in the
    markers' colours, the row, its note), or "Nothing to fix here"; then "On the drawing", the key, only the kinds drawn
    on it. As big as fits in `tallest` inches: PANEL_FS from 18 pt down to 16; then the last notes give way to
    "... and N more in the checklist above". Returns (blocks, height in inches) for draw_panel()."""
    width = (1 - DRAW_FRAC) * fig.get_figwidth() * 72 - PANEL_LEFT - PANEL_RIGHT
    key = [(col, words) for kind, col, words in EMAIL_KEY if kind in kinds]
    room = tallest * 72 - 2 * PANEL_EDGE
    for fs in PANEL_FS:
        blocks = _panel_blocks(fig, notes, key, fs, width, letter)
        if sum(b[1] for b in blocks) <= room:
            return blocks, (sum(b[1] for b in blocks) + 2 * PANEL_EDGE) / 72
    for keep in range(len(notes) - 1, -1, -1):            # at the smallest size: as many notes as fit, then the line
        blocks = _panel_blocks(fig, notes[:keep], key, fs, width, letter)
        more = f"… and {len(notes) - keep} more in the checklist above"
        lh = _tsize(fig, "Ag|()", fs)[1] * 1.2
        lines = _wrap(fig, more, fs, "normal", width)
        line = ("more", len(lines) * lh + 0.55 * fs, [(0, k * lh, ln, fs, "normal", PANEL_GREY, None) for k, ln in enumerate(lines)])
        at = 1 + keep if keep else 1                       # after the notes kept ("Nothing to fix here" is not shown then)
        blocks = [b for b in blocks if b[0] != "none"]
        blocks.insert(at, line)
        if sum(b[1] for b in blocks) <= room or keep == 0:
            return blocks, (sum(b[1] for b in blocks) + 2 * PANEL_EDGE) / 72
    return blocks, tallest


def draw_panel(fig, blocks):
    """Draws the panel's blocks in their own axes, right of the drawing, with a thin line between the two."""
    W, H = fig.get_figwidth() * 72, fig.get_figheight() * 72
    side = fig.add_axes([DRAW_FRAC, 0, 1 - DRAW_FRAC, 1])
    side.axis("off")
    side.set_xlim(0, (1 - DRAW_FRAC) * W)
    side.set_ylim(0, H)
    side.plot([1, 1], [PANEL_EDGE / 2, H - PANEL_EDGE / 2], color=PANEL_LINE, lw=1.0)
    y = H - PANEL_EDGE
    for _, height, ops in blocks:
        for dx, dy, text, fs, weight, colour, badge in ops:
            box = dict(boxstyle="round,pad=0.25", fc=badge, ec="none") if badge else None
            side.text(PANEL_LEFT + dx, y - dy, text, fontsize=fs, weight=weight, color=colour, ha="left", va="top", bbox=box)
        y -= height
    return side


def email_picture(res, g, marked, png, sty=EMAIL, notes=None):
    """One group of tops, drawn for the email (see email_pictures): the drawing on the left, DRAW_FRAC of the width, and
    its panel on the right (email_panel; notes: panel_notes(), else worked out here). The picture is as tall as the
    drawing or the panel, whichever is taller, never more than LANDSCAPE times its width. The templater's own labels
    last, only where they fit. Never crowded (Task 21): when a text finds no free spot, a label ends up far from what it
    labels (a leader over LEAD_MAX_PT) or a marker's arrow crosses an outline, the group is drawn again smaller
    (EMAIL_SHRINK), with more room round it, and the least crowded drawing is kept. Returns dict(size (width, height in
    pixels), inner (the values drawn inside the sinks), missed (those that did not fit), kinds (what was drawn), crowd
    (what still did not find room near its place))."""
    x0, x1, y0, y1 = g["extent"]
    gw, gh = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    W = EMAIL_W_PX / EMAIL_DPI                       # 12 in
    Wd = W * DRAW_FRAC                               # the drawing's part, on the left
    top = W * LANDSCAPE                              # the tallest a picture may be: landscape
    fill = EMAIL_FILL_LONG if gw >= TURN_MIN * gh else EMAIL_FILL
    base = min(Wd * fill / gw, (top - 2 * ROOM_MIN) / gh)          # paper inches per drawing inch
    best = None
    for shrink in EMAIL_SHRINK:
        trial = _email_drawing(res, g, marked, sty, base * shrink, W, Wd, top)
        if best is None or trial["score"] < best["score"]:
            if best is not None:
                plt.close(best["fig"])
            best = trial
        else:
            plt.close(trial["fig"])
        if best["score"] == 0 or trial["drawn"]["missed"]:          # fine; or the values inside a sink do not fit,
            break                                                   # and smaller will not help them
    fig, ax, drawn, scale, lo, hi = (best[key] for key in ("fig", "ax", "drawn", "scale", "lo", "hi"))
    if notes is None:
        notes = panel_notes(checklist_rows(res), marked, sty.get("labels"))
    blocks, need = email_panel(fig, notes, drawn["kinds"], top, sty.get("letter"))
    tall = min(max((hi - lo) * scale, need), top)    # the drawing or the panel, whichever is taller; blank round the drawing
    extra = (tall / scale - (hi - lo)) / 2
    fig.set_size_inches(W, tall)
    ax.set_ylim(lo - extra, hi + extra)
    draw_panel(fig, blocks)
    fig.savefig(png, dpi=EMAIL_DPI, metadata={"Software": None}, facecolor="white")
    size = fig.canvas.get_width_height()
    cut = cut_count(ax)
    plt.close(fig)
    return dict(size=size, inner=drawn["inner"], missed=drawn["missed"], kinds=drawn["kinds"], crowd=best["crowd"], cut=cut)


EMAIL_SHRINK = (1.0, 0.85, 0.72)    # an email picture drawn again this much smaller while crowded (Task 21: "Never crowd it")
LEAD_MAX_PT = 72.0                   # a label further than this (points of paper) from what it labels is far off


def _email_drawing(res, g, marked, sty, scale, W, Wd, top):
    """One try at an email picture's drawing at `scale` (paper inches per drawing inch): the figure, its drawing's axes,
    what draw_marks drew, the height it needs (lo, hi in drawing inches), how crowded it is (crowd; score: weighted)."""
    k = sty["k"]
    x0, x1, y0, y1 = g["extent"]
    gh = max(y1 - y0, 1.0)
    room = 4.0                                       # in of paper above and below, for the labels; cut off after
    H = min(gh * scale + 2 * room, top)
    fig = plt.figure(figsize=(W, H), dpi=EMAIL_DPI, facecolor="white")
    ax = fig.add_axes([0, 0, DRAW_FRAC, 1])
    ax.axis("off")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = Wd / scale / 2, H / scale / 2
    ax.set_xlim(cx - hw, cx + hw)
    ax.set_ylim(cy - hh, cy + hh)
    ax.set_aspect("equal")
    edge = 0.15 / scale                              # 0.15 in of paper kept clear round the drawing
    lay = Layout(72 * scale, bounds=(cx - hw + edge, cx + hw - edge, cy - hh + edge, cy + hh - edge), ax=ax, k=k,
                 rel=sty.get("rel"))
    lay.reach = LEAD_MAX_PT / lay.ppu
    ids, loose = {id(p) for p in g["pieces"]}, {id(o) for o in g["loose"]}
    draw_template(ax, res, lw=2.4 * k, thin=0.9 * k, texts=False, only=g["segs"])
    n0 = len(ax.lines)
    drawn = draw_marks(ax, lay, res, sty, marked=marked, keep=lambda p: id(p) in ids, seg_ok=lambda s: id(s) in g["segs"],
                       loose_ok=lambda o: id(o) in loose, pieces=g["pieces"])
    lo, hi = y0, y1                                  # cut the height to what is drawn: the group, its texts and marks
    for b in lay.boxes:
        lo, hi = min(lo, b.bounds[1]), max(hi, b.bounds[3])
    for art in list(ax.lines)[n0:] + list(ax.patches):
        yb = _ybounds(ax, art)
        if yb:
            lo, hi = min(lo, yb[0]), max(hi, yb[1])
    if sty.get("inside") and not sty.get("closeup") and draw_dims(ax, lay, res, sty["dim"], keep=lambda t: id(t) in g["texts"],
                                                                  ys=(lo, hi)):
        drawn["kinds"].add("dims")                   # the templater's own labels, light grey, only where they fit
    lo, hi = max(lo - edge, cy - hh), min(hi + edge, cy + hh)
    crowd = dict(lay.crowd)
    score = 100 * len(drawn["missed"]) + 10 * crowd["forced"] + crowd["far"] + crowd["crossed"]
    return dict(fig=fig, ax=ax, drawn=drawn, scale=scale, lo=lo, hi=hi, crowd=crowd, score=score)


# ----------------------------------------------------------------------------
# a close-up of every CRITICAL and WARNING, for the email (Task 60)
# ----------------------------------------------------------------------------
FOCUS_LEVELS = ("CRITICAL", "WARNING")   # the shop (2026-12-16): "Notes - I dont need separated zoomed in pics in the
                                         # email but for all types of warnings I need"
FOCUS_MAX = 10                       # close-ups in one email at most, CRITICAL first; the email says how many more
FOCUS_W, FOCUS_H = 8.0, 6.0          # in at EMAIL_DPI: 1200 x 900 px. Gmail shows it 1000 px wide on a computer and the
                                     # whole width on a phone: a 24 pt text is about 42 px there, about 16 px on a phone
FOCUS_FS = 24                        # its labels and its marker
FOCUS_HEAD_FS = 24                   # its title: "A1 · WARNING · Polish: part of the outline is drawn black: polished?"
FOCUS_DIM_FS = 17                    # the templater's own labels, grey, only where they are free
FOCUS_K = 1.6                        # line widths, arrow heads and margins, as on the email's group pictures
FOCUS_FADE = 0.22                    # the rest of the drawing, faded (as on the chat's close-ups of the CNC check)
FOCUS_LW = 7.0                       # the finding's own lines, thick
FOCUS_SPAN = (12.0, 50.0)            # in of drawing across the picture: at least, and at most (a longer edge runs off it)
FOCUS_MARGIN = 6.0                   # in round the finding's own lines (a sink's wall behind it, at 5 3/4", is in sight)


def focus_items(res, levels=None):
    """The findings that get a close-up in the email (Task 60): every CRITICAL and WARNING with a place, in report order:
    [(F number, finding)]. levels: {F number: level}, those the AI review lowered (Task 75)."""
    return [(i, f) for i, f in numbered(res) if (levels or {}).get(i, f.severity) in FOCUS_LEVELS and f.at is not None]


def pick_focus(results, levels=None):
    """Which findings of the whole email get a close-up: CRITICAL first, then in drawing and report order, FOCUS_MAX at
    most. results: the checker's result of each drawing, None where it failed; levels: per drawing index, the levels after
    the AI review (Task 75). Returns ({drawing index: {F numbers}}, how many more CRITICALs and WARNINGs have none)."""
    rank = {lvl: n for n, lvl in enumerate(FOCUS_LEVELS)}
    every = sorted((rank[f.severity], k, i) for k, res in enumerate(results) if res is not None
                   for i, f in focus_items(res, (levels or {}).get(k)))
    out = {}
    for _, k, i in every[:FOCUS_MAX]:
        out.setdefault(k, set()).add(i)
    return out, max(0, len(every) - FOCUS_MAX)


def focus_words(res, ids):
    """{F number: the email's words for that one finding}: its checklist row and its note, as the checklist says it
    ('Polish: part of the outline is drawn black: polished?'); the finding's title when it has no email form."""
    d = tc.to_dict(res)
    tops = sum(1 for p in d.get("pieces") or [] if p["kind"] == "top") + len(d.get("tall_splashes") or [])
    out = {}
    for x in d["findings"]:
        i = int(x["id"][1:])
        if i in ids:
            e = x.get("email")
            out[i] = f"{e['row']}: " + email_rows.say(x, tops, upper=False).replace("**", "") if e else x["title"]
    return out


def _focus_kind(res, f):
    """What a close-up draws for this finding beyond its lines, as the chat's detail sheet does (detail_items): a corner
    with no radius, a stretch drawn black, a sink and its fit; else nothing ('line'). Returns (kind, item)."""
    item = next((it for it in detail_items(res) if it["finding"] is f), None)
    return (item["kind"], item) if item else ("line", dict(finding=f, kind="line"))


def focus_segs(res, f, kind):
    """The finding's own lines, thick and bright on its close-up: the stretch drawn black nearest its place, the edges
    that meet at its corner (a cut-out's too), the edge (side) whose middle it is at, else every outline line through its
    place (a cut-out's too), else the cut-out it lies in (a sink and its wall), else the outline of the piece it lies in."""
    a, data = f.at, res["data"]
    pieces = res.get("pieces", [])
    here = Point(a)
    if kind == "black":
        greened = {id(path) for path in data.get("greened", [])}
        paths = [path for path in data.get("bridged", []) if path and id(path) not in greened]
        if not paths:
            return []
        return list(min(paths, key=lambda path: min(LineString(s.points(0.1)).distance(here) for s in path)))
    loops = [lp for p in pieces for lp in p.inner_loops]
    lines = [s for p in pieces for sd in p.sides for s in sd.segs] + [s for lp in loops for s in lp["segs"]]
    if kind == "corner":                             # an outline's corner or a cut-out's
        return [s for s in lines if s.kind != "CIRCLE" and min(math.dist(s.p0, a), math.dist(s.p1, a)) < 0.02]
    for p in pieces:
        for sd in p.sides:
            if math.dist(sd.middle, a) < 1e-6:
                return list(sd.segs)
    near = [s for s in lines if LineString(s.points(0.1)).distance(here) <= 0.05]
    if near or kind == "sink":
        return near
    lp = next((lp for lp in loops if lp["poly"].contains(here)), None)
    if lp is not None:                               # a finding about a cut-out (a sink and its wall): its outline
        return list(lp["segs"])
    p = next((p for p in pieces if p.poly.buffer(0.05).contains(here)), None)
    return [s for sd in p.sides for s in sd.segs] if p is not None else []


def focus_window(res, f, kind, item, segs, aspect):
    """The close-up's frame (x0, x1, y0, y1) in drawing inches, `aspect` (width / height) as the picture's drawing:
    the finding's own lines with FOCUS_MARGIN round them (a sink: its cabinet; a corner: FOCUS_SPAN[0] round it), at
    least FOCUS_SPAN[0] wide; one wider than FOCUS_SPAN[1] (a long edge) is the part round the finding's place."""
    a = f.at
    if kind == "sink":
        x0, x1, y0, y1 = _window(res, item)
    elif kind == "corner" or not segs:
        x0, x1, y0, y1 = a[0] - FOCUS_SPAN[0] / 2, a[0] + FOCUS_SPAN[0] / 2, a[1] - FOCUS_SPAN[0] / 2, a[1] + FOCUS_SPAN[0] / 2
    else:
        xs, ys = seg_bounds(segs)
        xs, ys = xs + [a[0]], ys + [a[1]]
        x0, x1, y0, y1 = min(xs) - FOCUS_MARGIN, max(xs) + FOCUS_MARGIN, min(ys) - FOCUS_MARGIN, max(ys) + FOCUS_MARGIN
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = x1 - x0, y1 - y0
    w, h = max(w, h * aspect), max(h, w / aspect)            # the picture's shape
    if w > FOCUS_SPAN[1]:                                    # too far: the part round the finding's place
        w, h, (cx, cy) = FOCUS_SPAN[1], FOCUS_SPAN[1] / aspect, a
    elif w < FOCUS_SPAN[0]:
        w, h = FOCUS_SPAN[0], FOCUS_SPAN[0] / aspect
    return cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2


def focus_picture(res, i, f, png, label_=None, words=None):
    """Task 60: the close-up of one CRITICAL or WARNING for the email to the templater (the shop, 2026-12-16: "In
    email it send just one general pic and I think it is better to send detailed pics in email as well ... for all
    types of warnings I need"). Zoomed to the finding like the chat's close-ups: its own lines thick and bright
    (focus_segs), the rest of the drawing faded, what the chat's detail sheet draws there (the red ring and angle at a
    corner, the stretch drawn black with its length if polished, the sink's fit), its marker, and the templater's own
    labels where they are free; on top its label, level and the email's words ("A1 · WARNING · Polish: part of the
    outline is drawn black: polished?") in the level's colour. FOCUS_W x FOCUS_H at EMAIL_DPI, every text FOCUS_FS
    (the templater's labels FOCUS_DIM_FS), no text on a line. Returns dict(size (px), crowd)."""
    kind, item = _focus_kind(res, f)
    segs = focus_segs(res, f, kind)
    col = SEV[f.severity]
    fig = plt.figure(figsize=(FOCUS_W, FOCUS_H), dpi=EMAIL_DPI, facecolor="white")
    pad = 14.0                                       # pt round the edge of the picture
    title = " · ".join(x for x in (label_ or f"F{i}", f.severity, words or f.title) if x)
    lines = _wrap(fig, title, FOCUS_HEAD_FS, "bold", FOCUS_W * 72 - 2 * pad)[:3]
    lh = _tsize(fig, "Ag|()", FOCUS_HEAD_FS, "bold")[1] * 1.18
    for n, ln in enumerate(lines):
        fig.text(pad / 72 / FOCUS_W, 1 - (pad + n * lh) / 72 / FOCUS_H, ln, fontsize=FOCUS_HEAD_FS, weight="bold", color=col,
                 ha="left", va="top")
    top = (2 * pad + len(lines) * lh) / 72 / FOCUS_H           # the title's share of the height
    side = pad / 72 / FOCUS_W
    ax = fig.add_axes([side, pad / 72 / FOCUS_H, 1 - 2 * side, 1 - top - pad / 72 / FOCUS_H])
    aw, ah = (1 - 2 * side) * FOCUS_W, (1 - top - pad / 72 / FOCUS_H) * FOCUS_H
    x0, x1, y0, y1 = focus_window(res, f, kind, item, segs, aw / ah)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.apply_aspect()                                # the axes' final shape, before any text is measured
    ax.set_xticks([])
    ax.set_yticks([])
    for spn in ax.spines.values():
        spn.set_color(PANEL_LINE)
    tr = ax.transData
    ppu = abs(tr.transform((1, 0))[0] - tr.transform((0, 0))[0]) * 72 / fig.dpi
    lay = Layout(ppu, bounds=(x0, x1, y0, y1), ax=ax, k=FOCUS_K, rel=1 / 3)
    lay.reach = LEAD_MAX_PT / lay.ppu
    win = (x0 - 2, x1 + 2, y0 - 2, y1 + 2)
    n0 = len(ax.lines)
    draw_template(ax, res, lw=2.4 * FOCUS_K, thin=0.9 * FOCUS_K, texts=False, window=win)
    for ln in list(ax.lines)[n0:]:                   # the rest of the drawing, faded
        ln.set_alpha(FOCUS_FADE)
    a = f.at
    if kind == "black":                              # the stretch drawn black, in its band, the warning's colour
        for s in segs:
            x, y = seg_xy(s)
            ax.plot(x, y, color=BLK, lw=11 * FOCUS_K, alpha=0.45, zorder=4, solid_capstyle="round")
    for s in segs:                                   # the finding's own lines, thick and bright
        x, y = seg_xy(s)
        ax.plot(x, y, color=colour(s.color), lw=FOCUS_LW * (0.6 if s.color == "black" else 1.0), zorder=5,
                solid_capstyle="round")
    near = [(a[0], a[1] - (y1 - y0) * 0.25), (a[0], a[1] + (y1 - y0) * 0.25), (a[0] - (x1 - x0) * 0.25, a[1]),
            (a[0] + (x1 - x0) * 0.25, a[1])]
    if kind == "corner":
        rad = (x1 - x0) * 0.05
        ax.add_patch(Circle(a, rad, fc="none", ec=SEV["CRITICAL"], lw=2.6 * FOCUS_K, zorder=8))
        lay.keepout.append(Point(a).buffer(rad))
        c = next((c for c in res["corners"] if c["verdict"] == "flag" and math.dist(c["at"], a) < 1e-6), None)
        if c is not None:
            label(ax, lay, *near[0], f"{c['angle']:.0f}°, no radius\n{c['colors'][0]} / {c['colors'][1]}", SEV["CRITICAL"],
                  FOCUS_FS, ec=SEV["CRITICAL"], z=9, anchor=a, near=near[1:])
    elif kind == "black":
        ret = next((r for r in res["returns"] if r["black"] and math.dist(r["point"], a) < 1e-6), None)
        txt = f"drawn black\n{tc.inch(ret['depth'])} if polished" if ret and ret["depth"] is not None else "drawn black"
        label(ax, lay, *near[0], txt, BLK, FOCUS_FS, ec=BLK, z=9, anchor=segs[0].mid if segs else a, near=near[1:],
              always_lead=True)
    elif kind == "sink":
        draw_sink_fit(ax, lay, item["fit"], FOCUS_FS - 4, space=True)
    g = next((g for g in res.get("gaps", []) if g.get("far") and f.rule == "R4" and math.dist(g["side"].middle, a) < 1e-6), None)
    if g is not None:                                # Task 71: a wall line further out than a gap: bright, with the distance
        for s in g["far"]:
            x, y = seg_xy(s)
            ax.plot(x, y, color=EDGE["black"], lw=FOCUS_LW * 0.6, zorder=5, solid_capstyle="round")
        n = g["side"].normal
        q = g["side"].line.interpolate(0.3 * g["side"].line.length).coords[0]
        w = nearest_points(unary_union([LineString(s.points(0.1)) for s in g["far"]]), Point(q))[0].coords[0]
        dim_arrow(ax, lay, q, w, 12, col, 2.0)
        txt = tc.inch(g["gap"][1])
        at = beside(lay, w, n, txt, FOCUS_FS, 10)
        label(ax, lay, *at, txt, col, FOCUS_FS, ec=col, z=9, anchor=((q[0] + w[0]) / 2, (q[1] + w[1]) / 2),
              near=[beside(lay, q, neg(n), txt, FOCUS_FS, 10)])
    f_marker(ax, lay, i, f, FOCUS_FS, res.get("pieces", []), a, txt=label_)
    draw_dims(ax, lay, res, FOCUS_DIM_FS, window=(x0, x1, y0, y1))
    fig.savefig(png, dpi=EMAIL_DPI, metadata={"Software": None}, facecolor="white")
    size = fig.canvas.get_width_height()
    plt.close(fig)
    return dict(size=size, crowd=dict(lay.crowd))


def _with_focus(res, pics, ids, labels, words, nf, out_dir, stem):
    """A group's pictures with the close-up of each of its CRITICALs and WARNINGs (`ids`, Task 60) right after the last
    picture of its letter (a group's picture, or the close-up of its sinks), in label order."""
    if not ids:
        return pics
    ids = sorted(ids, key=lambda n: label_key(labels.get(n)))
    last = {p.get("letter"): k for k, p in enumerate(pics)}
    out = []

    def add(n, after):
        lab = labels.get(n)
        png = os.path.join(out_dir, f"{stem}-closeup-{n}.png")
        pic = focus_picture(res, n, nf[n], png, lab, words.get(n))
        out.append(dict(png=png, pieces=list(after["pieces"]) if after else [], findings=[n], size=pic["size"], turned=0,
                        closeup=f"close-up of {lab or f'F{n}'}", inner=None, crowd=pic["crowd"], cut=None,
                        letter=after.get("letter") if after else None, labels=[], focus=n, level=nf[n].severity))
    done = set()
    for k, p in enumerate(pics):
        out.append(p)
        if last.get(p.get("letter")) == k:
            for n in ids:
                lab = labels.get(n) or ""
                if n not in done and re.sub(r"\d+$", "", lab) == (p.get("letter") or ""):
                    add(n, p)
                    done.add(n)
    for n in ids:                                    # a label with no picture of its letter (none should be): at the end
        if n not in done:
            add(n, pics[-1] if pics else None)
    return out


# ----------------------------------------------------------------------------
# the detail sheet
# ----------------------------------------------------------------------------
def detail_items(res):
    """What deserves a close-up: corners with no radius where one is needed, and stretches drawn black (a WARNING since
    Task 60)."""
    out = []
    for i, f in numbered(res):
        if f.at is None:
            continue
        if f.rule == "R6" and f.severity == "WARNING":
            out.append(dict(n=i, finding=f, kind="corner"))
        elif f.severity == "WARNING" and (f.rule == "R5" or (f.rule == "R0" and "no finish colour" in f.title)):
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
    drawn black get a panel first (there are few, and each is a question), then corners, shown in report order.
    No text on a line here either: the lines first, then the texts, then the templater's labels where they are free."""
    total = len(entries)
    pick = sorted(range(total), key=lambda k: (entries[k][2]["kind"] not in ("black", "sink"), k))[:MAX_PANELS]
    entries = [entries[k] for k in sorted(pick)]
    cols = min(3, len(entries))
    rows = math.ceil(len(entries) / cols)
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    fig.text(0.01, 0.965, "Close-ups: only what needs a look", fontsize=24, weight="bold", va="center", color=TEXT)
    more = f"   {len(entries)} of {total} shown; all are on the markup and in the report." if total > len(entries) else ""
    fig.text(0.01, 0.93, "Red ring: a corner with no radius where one is needed.   Orange band: drawn black, polished or not?   "
             "Red band: sink past a panel line.   Labels (A1 …) as in the post, the email and on the markup." + more,
             fontsize=15, va="center", color="#333")
    gw, gh = 0.98 / cols, 0.86 / rows
    for k, (name, res, item) in enumerate(entries):
        r_, c_ = divmod(k, cols)
        ax = fig.add_axes([0.01 + c_ * gw + 0.01, 0.03 + (rows - 1 - r_) * gh + 0.01, gw - 0.02, gh - 0.07])
        x0, x1, y0, y1 = _window(res, item)
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal")
        ax.apply_aspect()                            # the panel's final shape, before any text is measured
        ax.set_xticks([])
        ax.set_yticks([])
        for spn in ax.spines.values():
            spn.set_color("#bbbbbb")
        tr = ax.transData
        lay = Layout(abs(tr.transform((1, 0))[0] - tr.transform((0, 0))[0]) * 72 / fig.dpi, bounds=(x0, x1, y0, y1), ax=ax)
        win = (x0 - 2, x1 + 2, y0 - 2, y1 + 2)
        draw_template(ax, res, lw=4.5, thin=1.6, texts=False, window=win)
        f, a = item["finding"], item["finding"].at
        below, above = (a[0], a[1] - (y1 - y0) * 0.22), (a[0], a[1] + (y1 - y0) * 0.22)
        if item["kind"] == "corner":
            ax.add_patch(Circle(a, (x1 - x0) * 0.08, fc="none", ec=SEV["CRITICAL"], lw=3.5, zorder=8))
            lay.keepout.append(Point(a).buffer((x1 - x0) * 0.08))
            c = next((c for c in res["corners"] if c["verdict"] == "flag" and math.dist(c["at"], a) < 1e-6), None)
            if c is not None:
                label(ax, lay, *below, f"{c['angle']:.1f}°, no radius\n{c['colors'][0]} / {c['colors'][1]}", SEV["CRITICAL"],
                      15, ec=SEV["CRITICAL"], z=9, anchor=a, near=[above])
        elif item["kind"] == "sink":
            draw_sink_fit(ax, lay, item["fit"], 14, space=True)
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
            label(ax, lay, *below, txt, BLK, 15, ec=BLK, z=9, anchor=a, near=[above])
        draw_dims(ax, lay, res, 11, window=win)
        tag = (res.get("labels") or {}).get(item["n"]) or f"F{item['n']}"
        title = f"{tag}  ·  {f.piece}: {f.title}" if f.piece not in ("job", "drawing") else f"{tag}  ·  {f.title}"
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
    pictures = only = False
    crosses, crms, final = {}, {}, {}
    while rest[:1] in (["--email"], ["--email-pictures"], ["--cross"], ["--crm"], ["--final"], ["--email-only"]):
        if rest[0] == "--email":
            subject, email = tc.read_email(rest[1])      # the first line may be the subject (the service writes it)
            rest = rest[2:]
        elif rest[0] == "--cross":                       # Task 46: {dxf: [cut-out id]} the templater said not to cut
            with open(rest[1], encoding="utf-8") as fh:
                crosses = json.load(fh)
            rest = rest[2:]
        elif rest[0] == "--crm":                         # Task 75: {dxf: the checker's --crm file}: the same findings as the
            with open(rest[1], encoding="utf-8") as fh:  # check's own, so the marks have the list's numbers
                crms = json.load(fh)
            rest = rest[2:]
        elif rest[0] == "--final":                       # Task 75: after the AI review: {"levels": {dxf: {"F3": "NOTE"}},
            with open(rest[1], encoding="utf-8") as fh:  # "layout": the first pictures' layout.json}
                final = json.load(fh)
            rest = rest[2:]
        else:                                            # --email-only: the email's pictures again, only of the drawings
            pictures, only, rest = True, only or rest[0] == "--email-only", rest[1:]     # the review changed; no sheet
    os.makedirs(out_dir, exist_ok=True)
    result, panels = dict(markups=[], detail=None, panels=0), []
    if pictures:
        result["email"] = []
    first = 0                                        # the next picture's letter, one sequence for the email (Task 27)
    checked = []
    for dxf in rest:
        try:
            res = tc.run(dxf, email, subject, tc.read_crm(crms[dxf]) if crms.get(dxf) else None)
            res["do_not_cut"] = [str(x) for x in crosses.get(dxf) or []]
            checked.append((res, None))
        except Exception as exc:                     # one bad drawing does not stop the others
            checked.append((None, exc))
    # Task 60: which CRITICALs and WARNINGs of the whole email get a close-up of their own in it
    levels = {k: {int(i[1:]): lv for i, lv in ((final.get("levels") or {}).get(dxf) or {}).items()} for k, dxf in enumerate(rest)}
    before, layout, kept = final.get("layout") or {}, {}, []
    focus, more = pick_focus([r for r, _ in checked], levels) if pictures else ({}, 0)
    if only:                                         # the others stay as they are: no level changed, the same close-ups
        was, _ = pick_focus([r for r, _ in checked])
        kept = [k for k, dxf in enumerate(rest) if checked[k][0] is None or dxf not in before or not levels[k] and focus.get(k) == was.get(k)]
    for k, (dxf, (res, exc)) in enumerate(zip(rest, checked)):
        if k in kept:
            continue
        png = os.path.join(out_dir, f"markup-{k}.png")
        if exc is not None:
            result["markups"].append(dict(dxf=dxf, png=None, labels={}, error=f"{type(exc).__name__}: {str(exc)[:200]}"))
            continue
        drawn = False
        if pictures:                                 # first: the pictures give the letters, so the labels
            try:
                was = before.get(dxf) or {}          # Task 75: again after the review: the same letters
                at = was.get("first", first)
                pics = email_pictures(res, out_dir, f"email-{k}", at, focus=focus.get(k), levels=levels[k], split=was.get("split"))
                result["email"] += [dict(dxf=dxf, error=None, **e) for e in pics]
                layout[dxf] = dict(first=at, split=res["split"])
                first = at + (len({e["letter"] for e in pics}) or 1)
                drawn = True
            except Exception as exc:
                plt.close("all")
                res.pop("labels", None)
                result["email"].append(dict(dxf=dxf, png=None, pieces=[], findings=[], size=None,
                                            error=f"{type(exc).__name__}: {str(exc)[:200]}"))
        if only:
            continue
        if not drawn:                                # no email pictures: the labels as they would be
            first = assign_labels(res, first)
        labels = {f"F{i}": lab for i, lab in sorted(res["labels"].items())}
        try:
            markup_sheet(res, png)
            name = (res["job"]["area"] or res["job"]["name"]) if len(rest) > 1 else None
            panels += [(name, res, it) for it in detail_items(res)]
            result["markups"].append(dict(dxf=dxf, png=png, labels=labels, error=None))
        except Exception as exc:
            plt.close("all")
            result["markups"].append(dict(dxf=dxf, png=None, labels=labels, error=f"{type(exc).__name__}: {str(exc)[:200]}"))
    if pictures:                                     # how many CRITICALs and WARNINGs have no close-up (Task 60)
        result["focus_more"] = more
        shown = [e for e in result["email"] if e.get("focus")]
        if shown and more:
            shown[-1]["more"] = more
        with open(os.path.join(out_dir, "layout.json"), "w", encoding="utf-8") as fh:     # for the pictures after the review
            json.dump(layout, fh)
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
