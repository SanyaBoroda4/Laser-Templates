#!/usr/bin/env python3
"""Pictures of a template check: one markup sheet per drawing for the shop's chat, close-ups only for real problems,
and pictures for the email to the templater, one per group of tops.

    python checker/markup.py <out_dir> [--email email.txt] [--crm crms.json] [--email-pictures] <dxf> [<dxf> ...]
    ... <out_dir> --email-only --final final.json ...      the email's pictures again, after the AI review (Task 75)

One look for all of them (Task 76, the shop, 2026-12-23: "I need modern visually comfortable vision"): marks.py says what is drawn on
a drawing, canvas.py finds the place of every pin and text and paints. No two lines of the check's cross, no text lies on a line, no
piece has its size on it but a splash 2" to 6" tall.

Markup sheet, one per drawing (markup-<n>.png, 26 x 15 in at 150 dpi = 3900 x 2250 px, white): the whole drawing, never cropped
(Task 22), with every mark; on the right the same card as in the email: the notes with their pins, and the key.

Detail sheet, one per email (detail.png), made only when there is something to see up close: a corner with no radius
where one is needed (R6 WARNING), a stretch drawn black (R5 or R0 WARNING), or a sink that does not fit or barely fits
between the cabinet panels (R3f CRITICAL or WARNING; for a drop-in sink, only a cut-out wider than the space). Up to 6 zoomed
panels. Never for corners that are fine (a radius, between walls, at an appliance edge).

Email pictures (--email-pictures, email_pictures(); email-<n>-<g>.png), for the email to the templater: one per group
of tops, a top with its splashes and whatever is drawn right beside it (its knee wall, a wall outline), tops that face
each other across a range opening together. On the left two thirds the drawing, on the right its card: the letter and the area, the
notes of the pins on it (one for each wall that asks for its installation gap), and a short key, only what is drawn on it. PNG,
1800 px wide, landscape: a group at least TURN_MIN times as tall as wide is turned a quarter turn first (its geometry, its wall to
the top; texts upright, the same labels and numbers). What is drawn inside the sinks and cut-outs is there too, else a close-up of
each sink follows its group's picture. A crowded picture is planned again smaller, and a group of tops still crowded is split,
one picture per top. Never cropped: a group's frame takes every line it draws whole, and a line running into another
group's tops joins the two groups.

Close-ups for the email (Task 60, --email-pictures, focus_picture(); email-<n>-<g>-closeup-<F>.png): one per CRITICAL
and WARNING with a place, FOCUS_MAX in one email at most (CRITICAL first), right after its group's pictures: zoomed to
the finding, its own lines thick and bright, the rest faded; on top its pin, the row's name and the email's words. CHECKs and
NOTEs get none (the shop, 2026-12-16: "Notes - I dont need separated zoomed in pics in the email but for all types of
warnings I need"), and a wall with only a red line neither (Task 76): a zoom shows a plain red line.

Prints one JSON object: {"markups": [{"dxf", "png", "labels", "names", "error"}], "detail": <path or null>, "panels": <n>} (labels: each
finding's, by its F number; names: what the words call each piece, "left top A", in the order of the check's JSON), and with
--email-pictures also "email": [{"dxf", "png", "pieces", "findings", "size", "turned", "group", "closeup", "inner",
"crowd", "cut", "error"}] (crowd: texts left out, and thin lines to one further out; cut: lines past the picture's edge, 0; null on a
close-up; a finding's close-up also has "focus", its F number, and "level", and the last one "more": how many have none) and
"focus_more". A drawing that fails is reported in its entry; the others are still drawn.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import email_rows
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
import template_check as tc
from canvas import CARD, EDGE, GREY, LOOSE, NOTE, OFF_LINE, OK, OPEN, POLISH, RNG, RULE, SET, SEV, SINK, TEXT, WANTED, Canvas, font, measure, neg, turn, wrap
from marks import BIG, EMAIL, SHEET, Plan, colour, seg_xy
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch
from shapely import affinity
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

W_IN, H_IN, DPI = 26, 15, 150
SAVE = dict(dpi=DPI, metadata={"Software": None}, facecolor="white")      # the same drawing gives the same file
MAX_PANELS = 6
EMAIL_W_PX = 1800                    # the email pictures: 12 in at 150 dpi, crisp at twice the size they are shown
COMPUTER_PX = 1000                   # how wide Gmail on a computer shows an email picture
LOOSE_NEAR = 36.0                    # in, an outline that is not a piece goes in the picture of a group this near
# landscape (the shop, 2026-12-10: "do in landscape mode so it does seem so long down below"): a group drawn taller than
# wide is turned a quarter turn before it is drawn, and no email picture is more than LANDSCAPE times as tall as wide
LANDSCAPE = 0.9
TURN_MIN = 1.25                      # a group this much taller than wide is turned; a nearly square one (an L-shaped
                                     # kitchen) stays as drawn, a little smaller: turned, it is no shorter, only on its side
ROOM_MIN = 1.5                       # in of paper left above and below a group for its labels, at least
FILL, FILL_LONG = 0.72, 0.9          # at most this much of the drawing's width is the group; a long one (TURN_MIN times as wide as tall)
MARGIN_IN = 0.15                     # in of paper kept clear round the drawing
SHRINK = (1.0, 0.92, 0.85, 0.78, 0.72)      # a crowded picture is planned again this much smaller, and the best plan is painted
SMALLER = 10.0                       # what a drawing, or its text, half as big would cost: less than a missing note or a thin line
SHEETS = [(BIG, 1.0), (BIG, 0.9), (EMAIL, 1.0), (EMAIL, 0.9), (SHEET, 1.0), (SHEET, 0.9), (SHEET, 0.8)]      # the sheet's looks, the best first
# the card on the right (the shop, 2026-12-10: "I think we need to see all notes as well on the right in the email")
DRAW_FRAC = 2 / 3
CARD_FS = (16.5, 16, 15, 14, 13)     # pt: as big as fits
SHEET_FS = (21, 19, 17, 16, 15, 14, 13, 12)
KEY_FS = 13
KEY = {"overhang": ("dot", OK, "overhang"), "big": ("dot", OK, "overhang"), "off": ("dot", OFF_LINE, "overhang off"),
       "bar": ("dot", OK, "overhang"), "gap": ("dot", GREY, "installation gap"), "wall": ("line", EDGE["black"], "wall line"),
       "asked": ("dash", SEV["WARNING"], "no black line"), "ring": ("ring", SEV["CRITICAL"], "no radius"), "open": ("dash", OPEN, "outline open"),
       "range": ("line", RNG, "range opening"), "radius": ("dot", NOTE, "R = radius"), "setback": ("line", SET, "setback"),
       "polish": ("ring", POLISH, "polish"), "polished": ("dot", OK, "polished edge"), "black": ("line", SEV["WARNING"], "drawn black"),
       "seam": ("dash", EDGE["red"], "seam"), "sinkcab": ("line", SINK, "sink cabinet"), "free": ("line", SINK, "free space"),
       "reveal": ("dot", SINK, "reveal, lip"), "tall": ("line", LOOSE, "splash to come"), "loose": ("line", LOOSE, "not a piece"),
       "dw": ("dot", TEXT, "DW = dishwasher"), "flat": ("line", RNG, "flat edge"), "outlet": ("dot", TEXT, "outlets")}
WALLS_APART = 4                      # walls with no black line on one picture: up to this many, a note each; more: one note
CLOSEUP = [(dict(EMAIL, small=20, name=20), 1.0)] + [(EMAIL, s) for s in SHRINK]      # a close-up of the sinks: bigger, where it fits
TURN_POINTS = ("at", "point", "p")   # what the check stores as a point (a key or a field), a direction, or two points
TURN_VECTORS = ("normal", "dir", "rt", "n_in")
TURN_PAIRS, TURN_PAIR_LISTS = ("arrow",), ("arrows",)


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
    row (an overhang off its standard, drawn amber): [F number]. First those with a pin, so that the numbers on a picture run from 1
    with no hole (Task 76), each part in the order the checklist lists them (its rows in order, each row's F numbers in order), then
    any other."""
    rows = checklist_rows(res) if rows is None else rows
    nf = dict(numbered(res))
    want = {i for i, f in nf.items() if f.severity in SEV or f.email}
    order = list(dict.fromkeys(n for r in rows for n in r.get("ids", []) if n in want))
    order += [i for i in nf if i in want and i not in order]
    return sorted(order, key=lambda i: not (nf[i].severity in SEV and nf[i].at is not None))


def number_labels(order, where):
    """{F number: label}: its picture's letter (where[i]) and its number among that letter's findings, in `order`."""
    count, out = {}, {}
    for i in order:
        count[where[i]] = count.get(where[i], 0) + 1
        out[i] = f"{where[i]}{count[where[i]]}"
    return out


def places(boxes):
    """Where each of these boxes (x0, y0, x1, y1) lies among them, as drawn: 'left', 'middle', 'right' where they stand side by side,
    'upper', 'middle', 'lower' where one lies above the other, else 'upper left' ...; 'first', 'second' ... from the left or from the
    top when that does not tell them apart. [''] for one alone."""
    n = len(boxes)
    if n < 2:
        return [""] * n

    def in_line(lo, hi):                             # one after the other this way, each clear of the next
        order = sorted(range(n), key=lambda k: boxes[k][lo] + boxes[k][hi])
        least = min(b[hi] - b[lo] for b in boxes)
        return order if all(boxes[b][lo] >= boxes[a][hi] - 0.1 * least for a, b in zip(order, order[1:])) else None
    across, down = in_line(0, 2), (in_line(1, 3) or [])[::-1]
    order, words = (across, ("left", "middle", "right")) if across else (down, ("upper", "middle", "lower"))
    if order and n <= 3:
        said = dict(zip(order, words if n == 3 else (words[0], words[2])))
    else:
        cx, cy = [(b[0] + b[2]) / 2 for b in boxes], [(b[1] + b[3]) / 2 for b in boxes]
        mx, my = (min(cx) + max(cx)) / 2, (min(cy) + max(cy)) / 2
        said = {k: ("upper " if cy[k] > my else "lower ") + ("left" if cx[k] < mx else "right") for k in range(n)}
        if order or len(set(said.values())) < n:
            order = order or sorted(range(n), key=lambda k: (-round(cy[k]), cx[k]))
            nth = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth")
            said = {k: nth[i] if i < len(nth) else f"{i + 1}th" for i, k in enumerate(order)}
    return [said[k] for k in range(n)]


def piece_names(pieces, letters):
    """What the words call each piece (Task 76; the shop, 2026-12-23: "we dont need to write all dimensions like length and width of
    each piece"): its place among its kind on its picture, its kind and its picture's letter: 'top A', 'left top B', 'left end C' (a
    part of a full-height splash). letters: {id(piece): letter}. In the order of `pieces`, which is the order of the JSON's; None for
    one on no picture."""
    kind = {id(p): p.label.rsplit('" ', 1)[-1] for p in pieces}
    out = {}
    for p in pieces:
        if id(p) in out or id(p) not in letters:
            continue
        same = [q for q in pieces if letters.get(id(q)) == letters[id(p)] and kind[id(q)] == kind[id(p)]]
        for q, place in zip(same, places([q.bbox for q in same])):
            out[id(q)] = f"{place} {kind[id(q)]} {letters[id(q)]}".strip()
    return [out.get(id(p)) for p in pieces]


def assign_labels(res, first=0):
    """The labels when the email pictures are not drawn (no email asked for, or they failed): one letter per group of
    tops (groups()), as the pictures would have them before any split. Sets res["labels"] and res["names"] (piece_names());
    returns the next letter's index."""
    gs = groups(res)
    nf = dict(numbered(res))
    order = label_order(res)
    where = {}
    for i in order:
        j = group_of(gs, nf[i]) if nf[i].at is not None else None
        where[i] = letter(first + (j or 0))
    res["labels"] = number_labels(order, where)
    res["names"] = piece_names(res["pieces"], {id(p): letter(first + j) for j, g in enumerate(gs) for p in g["pieces"]})
    return first + max(len(gs), 1)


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
    """How many of the templater's lines run past the axes' edges (Task 22: a picture never cuts through anything drawn)."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    n = 0
    for ln in ax.lines:
        xy = np.asarray(ln.get_xydata(), float)
        if len(xy) and (xy[:, 0].min() < x0 - tol or xy[:, 0].max() > x1 + tol or xy[:, 1].min() < y0 - tol or xy[:, 1].max() > y1 + tol):
            n += 1
    return n


# ----------------------------------------------------------------------------
# the card: the notes with their pins, and the key
# ----------------------------------------------------------------------------
def checklist_rows(res, levels=None):
    """The email's checklist rows for this drawing (email_rows.drawing_rows), before the AI review; with levels ({F
    number: the review's level}), as the email shows them after it (Task 75)."""
    notes = {f"D1-F{i}": dict(verdict="lower", new_severity=lv) for i, lv in (levels or {}).items()}
    return email_rows.drawing_rows(tc.to_dict(res), 1, notes)


def panel_notes(rows, marked, labels=None, apart=WALLS_APART):
    """The notes of one picture: each checklist row with a pin on it, once, with only this picture's pins, coloured as they are:
    [([(label, colour)], row, note)], in the checklist's order; label: the finding's label (A1 ..., Task 27), else its F number.
    A wall with only a red line has a note of its own (the shop, 2026-12-23: "should be a separate note about installation gap for right
    wall"); more than `apart` of them have one note with all their numbers. A pin with no row (none should be) gets its finding's title, so
    that every pin on the picture is in the card."""
    colours = {i: SEV[f.severity] for i, f in marked}
    name = {i: (labels or {}).get(i) or f"F{i}" for i in colours}
    asks = {i: f for i, f in marked if (f.email or {}).get("asks") == "gap"}
    out, seen = [], set()
    for r in rows:
        hit = sorted((n for n in r.get("ids", []) if n in colours), key=lambda n: label_key(name[n]) + (n,))
        if not hit:
            continue
        seen.update(hit)
        pins = [(name[n], colours[n]) for n in hit]
        if all(n in asks for n in hit):
            if len(hit) > apart:
                out.append((pins, r["row"], f"No black line on {len(hit)} walls. " + tc.ASK_GAP))
            else:
                out += [([pin], r["row"], email_rows.say(dict(email=asks[n].email))) for n, pin in zip(hit, pins)]
        else:
            out.append((pins, r["row"], r["note"].replace("**", "")))
    out += [([(name[i], colours[i])], f.piece if f.piece not in ("job", "drawing") else "Drawing", f.title) for i, f in marked if i not in seen]
    return out


def all_notes(rows, marked, labels=None):
    """The ways to say a picture's notes, for card(): each wall with only a red line by itself, or all of them in one note."""
    return [panel_notes(rows, marked, labels), panel_notes(rows, marked, labels, apart=1)]


def area_of(res):
    """What a card is headed with: the area from the file name ('Master'), else the drawing's name."""
    return email_rows.heading(dict(job=res["job"], name=res["job"].get("name") or ""))


def card(title, notes, kinds, width, tallest, sizes=CARD_FS, sty=EMAIL, sub=None, rest="the list above"):
    """The card beside a drawing, planned: the title, each note with its pins (round, as on the drawing), a bold name and grey words,
    then the key: short samples of the marks on this drawing, in two columns where they fit. notes: the ways to say them (panel_notes),
    the best first. As big as fits in `tallest` points: `sizes` down to the least, then the next way, and only then the last notes give
    way to "… and N more in the list above". Returns ([what to draw, in points from the card's inner top-left corner], the height it needs)."""
    key = sorted(dict.fromkeys(KEY[k] for k in KEY if k in kinds), key=lambda q: -measure(q[2], KEY_FS)[0])
    last = notes[-1]
    for some, more, fs in [(way, 0, fs) for way in notes for fs in sizes] + [(last[:n], len(last) - n, sizes[-1]) for n in range(len(last) - 1, -1, -1)]:
        ops, height = _card(title, some, more, key, width, fs, sty["pin"], sty["pin_fs"], sub, rest)
        if height <= tallest:
            break
    return ops, height


def _card(title, notes, more, key, width, fs, rad, pin_fs, sub, rest):
    lh, ops, y = fs * 1.42, [], 4.0
    head, kfs = 21 * max(fs / CARD_FS[0], 1) if fs > 13 else 18, max(fs - 4, KEY_FS)      # the title's size and the key's
    for ln in wrap(title, head, "bold", width):
        ops.append(("text", 0, y, ln, head, "bold", TEXT))
        y += head * 1.34
    for ln in wrap(sub, fs, "normal", width) if sub else []:
        ops.append(("text", 0, y, ln, fs, "normal", GREY))
        y += lh
    y += 14
    for pins, row, note in notes:
        step, top = 2 * rad + 4, y
        in_row = max(1, int((width + 4) // step))
        if len(pins) <= 2:                           # one or two pins: the words beside them; none: the finding has no place on the drawing
            left, lines = len(pins) * step + 4 * bool(pins), min(len(pins), 1)
            yy = y + 1
        else:                                        # more: in rows over them
            left, lines = 0.0, -(-len(pins) // in_row)
            yy = y + lines * (2 * rad + 5) + 4
        for k, (label, col) in enumerate(pins):
            ops.append(("pin", rad + k % in_row * step, y + rad + k // in_row * (2 * rad + 5), label, col, rad, pin_fs))
        for words, weight, col in ((row, "semibold", TEXT), (note, "normal", GREY)):
            for ln in wrap(words, fs, weight, width - left):
                ops.append(("text", left, yy, ln, fs, weight, col))
                yy += lh
        y = max(yy, top + lines * (2 * rad + 5)) + 13
    if more or not notes:
        words = f"… and {more} more in {rest}" if more else "Nothing to fix here"
        for ln in wrap(words, fs, "normal", width):
            ops.append(("text", 0, y, ln, fs, "normal", GREY))
            y += lh
        y += 12
    if key:
        ops.append(("rule", 0, y + 2, width))
        y += 20
        wide = [measure(words, kfs)[0] + 30 for _, _, words in key]                            # the widest first: they are the left column
        half = next((n for n in range((len(key) + 1) // 2, len(key)) if len(key) > 2 and wide[0] + 10 + wide[n] <= width), len(key))
        for n, (how, col, words) in enumerate(key):
            x, line = (wide[0] + 10, n - half) if n >= half else (0, n)
            ops.append((how, x, y + line * kfs * 1.8 + kfs * 0.66, col))
            ops.append(("text", x + 28, y + line * kfs * 1.8, words, kfs, "normal", GREY))
        y += half * kfs * 1.8
    return ops, y


def draw_card(fig, ops, x, y, w, h, pad=20.0):
    """Paints a planned card: its place in points from the picture's top-left corner."""
    W, H = fig.get_figwidth() * 72, fig.get_figheight() * 72
    side = fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
    side.axis("off")
    side.set_xlim(0, w)
    side.set_ylim(h, 0)
    side.add_patch(FancyBboxPatch((0, 0), w, h, boxstyle="round,pad=0,rounding_size=12", fc=CARD, ec="none"))
    for op in ops:
        _card_op(side, op, pad)
    return side


def _card_op(side, op, pad):
    how, x, y = op[0], op[1] + pad, op[2] + pad
    if how == "text":
        side.text(x, y, op[3], fontproperties=font(op[4], op[5], op[3]), color=op[6], ha="left", va="top")
    elif how == "pin":
        side.add_patch(Circle((x, y), op[5], fc=op[4], ec="none"))
        side.text(x, y + 0.364 * op[6], op[3], fontproperties=font(op[6], "bold", op[3]), color="white", ha="center", va="baseline")
    elif how == "rule":
        side.add_line(Line2D([x, x + op[3]], [y, y], color=RULE, lw=1.4))
    elif how == "dot":
        side.add_patch(Circle((x + 10, y), 5, fc=op[3], ec="none"))
    elif how == "ring":
        side.add_patch(Circle((x + 10, y), 6, fc="none", ec=op[3], lw=2.4))
    else:
        side.add_line(Line2D([x, x + 20], [y, y], color=op[3], lw=2.6, ls=(0, (2.4, 1.6)) if how == "dash" else "-", solid_capstyle="round",
                             dash_capstyle="butt"))


# ----------------------------------------------------------------------------
# a drawing with its marks, planned at several sizes
# ----------------------------------------------------------------------------
def best_plan(res, frame, base, paper, looks=None, **shows):
    """The drawing with its marks at the size where they stand best: planned at `base` paper inches per drawing inch, and smaller while a text
    finds no room, or only on the stone or at the end of a thin line. looks: the text sizes and scales to try, [(style, share of base)], the best first (an
    email picture's by itself); frame: what the picture shows in any case; paper: (width, height) in inches it may take; shows: what is
    drawn (Plan). Returns (the canvas, settled, its scale, its style)."""
    best, looks = None, looks or [(EMAIL, s) for s in SHRINK]
    for sty, share in looks:
        scale = base * share
        cv = Canvas(72 * scale, frame, room=(paper[0] / scale, paper[1] / scale), k=sty["k"], crop=shows.get("window") is not None)
        Plan(cv, res, sty, **shows).build()
        score = cv.settle() + SMALLER * (2 * (1 - share) + 1 - sty["num"] / looks[0][0]["num"])
        if best is None or score < best[0]:
            best = (score, cv, scale, sty)
        if not crowded(cv) or shows.get("part") == "all" and left_inside(cv):      # as it should be; or it takes a close-up in any case
            break
    best[1].polish()
    return best[1:]


def crowded(cv):
    """Whether a text the picture needs found no room, or stands on the stone (a radius) or further out with a thin line."""
    return any(it.worth >= WANTED for it in cv.left) or any(it.at is not None and it.spot().how in ("lead", "on") for it in cv.items)


def left_inside(cv):
    """Whether a value inside a sink or a cut-out found no room."""
    return any(it.tag and it.tag[0] == "inside" for it in cv.left)


def crowd(cv):
    """How crowded a plan is: the texts left out that the picture needs, and the thin lines to one further out."""
    return dict(forced=sum(it.worth >= WANTED for it in cv.left), far=sum(it.at is not None and it.spot().how == "lead" for it in cv.items), crossed=0)


def paint(fig, cv, scale, x, y, w, h):
    """Paints a settled canvas on a part of a figure (inches from its top-left corner), what is drawn in the middle. Returns the axes."""
    W, H = fig.get_figwidth(), fig.get_figheight()
    ax = fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
    ax.axis("off")
    x0, x1, y0, y1 = cv.extent()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ax.set_xlim(cx - w / scale / 2, cx + w / scale / 2)
    ax.set_ylim(cy - h / scale / 2, cy + h / scale / 2)
    ax.set_aspect("equal")
    cv.paint(ax)
    return ax


# ----------------------------------------------------------------------------
# the markup sheet
# ----------------------------------------------------------------------------
def markup_sheet(res, out_png):
    """The whole drawing with every mark, for the shop's chat, and its card."""
    job = res["job"]
    nf = numbered(res)
    marked = [(i, f) for i, f in nf if f.severity in SEV]
    if res.get("labels") is None:                    # the email pictures set them; without them, as they would have
        assign_labels(res)
    labels = res["labels"]
    x0, x1, y0, y1 = extent(res)
    w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    left, top, aw, ah = 0.3, 1.25, 18.2, H_IN - 1.55       # the drawing's part of the sheet, in inches
    base = min(aw * 0.86 / w, ah * 0.84 / h)
    cv, scale, sty = best_plan(res, (x0, x1, y0, y1), base, (aw - 2 * MARGIN_IN, ah - 2 * MARGIN_IN), SHEETS, marked=marked, labels=labels)
    ax = paint(fig, cv, scale, left, top, aw, ah)
    count = {s: sum(1 for _, f in nf if f.severity == s) for s in SEV}
    head = fig.add_axes([0, 0, 1, 1], zorder=-1)
    head.axis("off")
    head.set_xlim(0, W_IN)
    head.set_ylim(H_IN, 0)
    head.text(0.42, 0.3, job["name"], fontproperties=font(24, "bold", job["name"]), color=TEXT, ha="left", va="top")
    words = "  ·  ".join([f"template check {tc.VERSION}", f"type: {tc.type_text(job) or 'not known'}", f"{count['CRITICAL']} critical",
                          f"{count['WARNING']} warning{'s' * (count['WARNING'] != 1)}", f"{count['CHECK']} check{'s' * (count['CHECK'] != 1)}"])
    head.text(0.42, 0.83, words, fontproperties=font(15, "normal", words), color=GREY, ha="left", va="top")
    cx, cw, ch = left + aw + 0.2, W_IN - left - aw - 0.5, H_IN - 0.6
    notes = all_notes(checklist_rows(res), [(i, f) for i, f in marked if f.at is not None], labels)
    loose = [([], (f.email or {}).get("row") or "Drawing", email_rows.say(dict(email=f.email)).replace("**", "") if f.email else f.title)
             for _, f in marked if f.at is None]           # with no place on the drawing: in the card, with no pin (none is on the drawing)
    ops, _ = card(area_of(res), [way + loose for way in notes], cv.drawn_kinds(), cw * 72 - 44, ch * 72 - 44, sizes=SHEET_FS, sty=sty, rest="the full report")
    draw_card(fig, ops, cx * 72, 0.3 * 72, cw * 72, ch * 72, pad=22)
    fig.savefig(out_png, **SAVE)
    cut = cut_count(ax)
    plt.close(fig)
    return dict(cut=cut, crowd=crowd(cv))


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
    """The drawing for the email to the templater (2026-12-10): one picture per group of tops (groups()), its pins and notes on it, the
    same labels as the sheet and the report. Landscape: a group drawn taller than wide is turned a quarter turn first (quarter_turn()), its
    texts upright. What is drawn inside the sinks and cut-outs is on it when it all fits, else a close-up of its sinks follows its
    picture (sink_windows()), with its own card. Returns [dict(png, pieces (the tops), findings (F numbers), size (w, h in px), turned
    (degrees, 0 when not), group (its number), closeup (True for a close-up of the sinks), inner (the values drawn inside the sinks),
    letter (Task 27: the picture's letter, A, B ..., from `first`, the index of the drawing's first letter in the email; a close-up takes its
    group's), labels (the labels on it))], in reading order, as drawn: a close-up right after its group.
    Every finding with a pin or a checklist row gets a label (label_order, number_labels): its picture's letter and its
    number among that letter's findings; one on no picture takes the first picture's letter. A group split into one picture per top
    gives each its own letter. Sets res["labels"] ({F number: label}), which the sheet then uses, and res["names"], what the words call
    each piece (piece_names()). focus (Task 60): the F numbers
    whose finding gets a close-up of its own (pick_focus), each right after its group's pictures (focus_picture(); its entry has
    `focus`, its F number, and `level`).
    levels (Task 75): {F number: level}, the findings the AI review lowered, for the pictures drawn again after it: one
    lowered to a note has no mark and no note on the card, one lowered to a CHECK has a CHECK's colour. Every other label
    stays: they are given before the review's levels count (a hole in the numbers is fine then), and split (the groups the first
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
    out, labels, k, on = [], {}, first, {}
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
                on.update({id(p): letter(k + n) for p in h["pieces"]})
                pics += _group_pictures(res, h, [(i, f) for i, f in mine[j] if part.get(i) == n], rows, out_dir,
                                        f"{stem}-{j + 1}-{n + 1}", labs_n, letter(k + n))
            k += len(parts)
        else:
            on.update({id(p): letter(k) for p in g["pieces"]})
            k += 1
        labels.update(labs)
        if focus:                                    # Task 60: a close-up of each CRITICAL and WARNING, after its group
            pics = _with_focus(res, pics, [i for i in ids if i in focus], labs, words, nf, out_dir, f"{stem}-{j + 1}")
        out += pics
    if not gs:                                       # nothing grouped: every label on the drawing's one letter
        labels = number_labels(order, {i: letter(first) for i in order})
    whole.update(labels=labels, names=piece_names(whole["pieces"], on), split=was_split)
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
    tops = [p.label for p in g["pieces"] if p.kind == "top"]

    def entry(path, pic, on, closeup=False):
        labs = sorted((labels[i] for i, _ in on if labels and i in labels), key=label_key)
        return dict(png=path, pieces=tops, findings=[i for i, _ in on], size=pic["size"], turned=deg, closeup=closeup, inner=pic["inner"], crowd=pic["crowd"],
                    cut=pic["cut"], letter=letter_, labels=labs)
    pic = email_picture(r2, g2, marked, png, labels, letter_, all_notes(rows, mine, labels))
    out = [entry(png, pic, mine)]
    if pic["part"] == "tops":                        # the values inside the sinks do not all fit: drawn apart, close up
        wins = sink_windows(r2, g2)
        for c, (kind, win) in enumerate(wins, 1):
            path = os.path.join(out_dir, f"{stem}-{kind}-{c}.png")
            on = [(i, f) for i, f in marked if about_sink(r2, f, win)]
            same = sum(1 for kd, _ in wins if kd == kind)
            name = f"{kind} close-up" + (f" {sum(1 for kd, _ in wins[:c] if kd == kind)}/{same}" if same > 1 else "")
            close = email_picture(r2, g2, on, path, labels, letter_, all_notes(rows, on, labels), window=win, sub=f"Close-up of the {kind}")
            out.append(entry(path, dict(close, cut=None), on, name))      # it shows part of a top
    return out


def about_sink(res, f, win):
    """Whether a finding's pin belongs on a close-up of the sinks: it is about the sink or lies in its window at a cut-out or a sink cabinet. The
    others are on the group's picture."""
    if not (win[0] <= f.at[0] <= win[1] and win[2] <= f.at[1] <= win[3]):
        return False
    if (f.email or {}).get("row") in ("Sink", "Cooktop"):
        return True
    return any(lp["poly"].distance(Point(f.at)) < 0.05 for p in res["pieces"] for lp in p.inner_loops)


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


def email_picture(res, g, marked, png, labels=None, letter_=None, notes=None, window=None, sub=None):
    """One group of tops, drawn for the email (see email_pictures): the drawing on the left, DRAW_FRAC of the width, and its card on the
    right. window: a close-up of a sink, (x0, x1, y0, y1). The picture is as tall as the drawing or the card, whichever is taller, never more
    than LANDSCAPE times its width. Returns dict(size (width, height in pixels), inner (the values drawn inside the sinks), part ('all', or 'tops':
    those did not all fit), kinds (what was drawn), crowd, cut)."""
    frame = window or g["extent"]
    gw, gh = max(frame[1] - frame[0], 1.0), max(frame[3] - frame[2], 1.0)
    W = EMAIL_W_PX / DPI                             # 12 in
    Wd, top = W * DRAW_FRAC, W * LANDSCAPE           # the drawing's part; the tallest a picture may be: landscape
    base = min(Wd * (FILL_LONG if gw >= TURN_MIN * gh else FILL) / gw, (top - 2 * ROOM_MIN) / gh)      # paper inches per drawing inch
    paper = (Wd - 2 * MARGIN_IN, top - 2 * MARGIN_IN)
    shows = dict(pieces=g["pieces"], loose=g["loose"], segs=g["segs"], marked=marked, labels=labels)
    part = "sinks" if window else "all"
    cv, scale, sty = best_plan(res, frame, base, paper, CLOSEUP if window else None, part=part, window=window, **shows)
    if part == "all" and left_inside(cv):            # what is inside the sinks does not all fit: without it, and a close-up
        part = "tops"
        cv, scale, sty = best_plan(res, frame, base, paper, part=part, **shows)
    if notes is None:
        notes = all_notes(checklist_rows(res), marked, labels)
    title = f"{letter_} · {area_of(res)}" if letter_ else area_of(res)
    cw = (1 - DRAW_FRAC) * W * 72 - 20
    ops, need = card(title, notes, cv.drawn_kinds(), cw - 40, top * 72 - 60, sub=sub)
    x0, x1, y0, y1 = cv.extent()
    tall = min(max((y1 - y0) * scale + 2 * MARGIN_IN, (need + 60) / 72), top)
    fig = plt.figure(figsize=(W, tall), dpi=DPI, facecolor="white")
    ax = paint(fig, cv, scale, 0, 0, Wd, tall)
    draw_card(fig, ops, Wd * 72 + 10, 10, cw, tall * 72 - 20)
    fig.savefig(png, **SAVE)
    size = fig.canvas.get_width_height()
    cut = cut_count(ax)
    plt.close(fig)
    inner = [it.forms[0] for it in cv.items if it.at is not None and it.tag and it.tag[0] == "inside"]
    return dict(size=size, inner=inner, part=part, kinds=cv.drawn_kinds(), crowd=crowd(cv), cut=cut)


# ----------------------------------------------------------------------------
# a close-up of every CRITICAL and WARNING, for the email (Task 60)
# ----------------------------------------------------------------------------
FOCUS_LEVELS = ("CRITICAL", "WARNING")   # the shop (2026-12-16): "Notes - I dont need separated zoomed in pics in the
                                         # email but for all types of warnings I need"
FOCUS_MAX = 10                       # close-ups in one email at most, CRITICAL first; the email says how many more
FOCUS_W, FOCUS_H = 8.0, 6.0          # in at DPI: 1200 x 900 px. Gmail shows it 1000 px wide on a computer and the whole width on a phone
FOCUS = dict(EMAIL, num=20, small=18, lw=3.2, thin=1.3)      # its sizes
FOCUS_FADE = 0.22                    # the rest of the drawing, faded (as on the chat's close-ups of the CNC check)
FOCUS_LW = 5.0                       # the finding's own lines, thick
FOCUS_SPAN = (12.0, 50.0)            # in of drawing across the picture: at least, and at most (a longer edge runs off it)
FOCUS_MARGIN = 6.0                   # in round the finding's own lines (a sink's wall behind it, at 5 3/4", is in sight)


def focus_items(res, levels=None):
    """The findings that get a close-up in the email (Task 60): every CRITICAL and WARNING with a place, in report order: [(F number,
    finding)]; not a wall with only a red line (Task 76): a zoom shows a plain red line. levels: {F number: level}, those the AI
    review lowered (Task 75)."""
    return [(i, f) for i, f in numbered(res) if (levels or {}).get(i, f.severity) in FOCUS_LEVELS and f.at is not None and (f.email or {}).get("asks") != "gap"]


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
    out = {}
    for x in tc.to_dict(res)["findings"]:
        i = int(x["id"][1:])
        if i in ids:
            e = x.get("email")
            out[i] = f"{e['row']}: " + email_rows.say(x, upper=False).replace("**", "") if e else x["title"]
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
    the finding's own lines with FOCUS_MARGIN round them (a corner: FOCUS_SPAN[0] round it; a sink: its whole cabinet, with room
    for the numbers beside it and for the space between its panels before it), at least FOCUS_SPAN[0] wide; one wider than
    FOCUS_SPAN[1] (a long edge) is the part round the finding's place."""
    a = f.at
    if kind == "sink":
        fr = item["fit"]["_frame"]
        u, v = fr["rt"], fr["n_in"]
        room = FOCUS_MARGIN * (1.0 if min(abs(u[0]), abs(u[1])) < 0.17 else 2.0)      # a slanted one: its words run along it, their corners stick out
        box = [(u[0] * e + v[0] * t, u[1] * e + v[1] * t) for e in (min(fr["sL"], fr["s0"]) - room, max(fr["sR"], fr["s1"]) + room)
               for t in (min(fr["b0"], fr["o0"]) - 1.2 * room, max(fr["b1"], fr["o1"]) + 0.5 * FOCUS_MARGIN)]
        x0, x1, y0, y1 = min(q[0] for q in box), max(q[0] for q in box), min(q[1] for q in box), max(q[1] for q in box)
    elif kind == "corner" or not segs:
        x0, x1, y0, y1 = a[0] - FOCUS_SPAN[0] / 2, a[0] + FOCUS_SPAN[0] / 2, a[1] - FOCUS_SPAN[0] / 2, a[1] + FOCUS_SPAN[0] / 2
    else:
        xs, ys = seg_bounds(segs)
        xs, ys = xs + [a[0]], ys + [a[1]]
        x0, x1, y0, y1 = min(xs) - FOCUS_MARGIN, max(xs) + FOCUS_MARGIN, min(ys) - FOCUS_MARGIN, max(ys) + FOCUS_MARGIN
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = x1 - x0, y1 - y0
    w, h = max(w, h * aspect), max(h, w / aspect)            # the picture's shape
    if w > FOCUS_SPAN[1] and kind != "sink":                 # too far: the part round the finding's place
        w, h, (cx, cy) = FOCUS_SPAN[1], FOCUS_SPAN[1] / aspect, a
    elif w < FOCUS_SPAN[0]:
        w, h = FOCUS_SPAN[0], FOCUS_SPAN[0] / aspect
    return cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2


def closeup(fig, x, y, w, h, res, i, f, label_=None, words=None):
    """One finding, close up, on a part of a figure (points from its top-left corner): its pin, the row's name in bold and the email's words in grey;
    under them the drawing, zoomed to it: its own lines thick and bright (focus_segs), the rest faded, the pin on the line, and what belongs
    there: a corner's ring and angle, the length of a stretch drawn black if it is polished, a sink's fit, a wall line further out.
    Returns the canvas."""
    kind, item = _focus_kind(res, f)
    segs, col = focus_segs(res, f, kind), SEV[f.severity]
    W, H, pad, r = fig.get_figwidth() * 72, fig.get_figheight() * 72, 18.0, 19.0
    name, _, note = (words or f.title).partition(": ")
    head = fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H], zorder=-1)
    head.axis("off")
    head.set_xlim(0, w)
    head.set_ylim(h, 0)
    left, label_ = pad + 2 * r + 12, label_ or f"F{i}"
    head.add_patch(Circle((pad + r, pad + r), r, fc=col, ec="none"))
    head.text(pad + r, pad + r + 0.364 * 18, label_, fontproperties=font(18, "bold", label_), color="white", ha="center", va="baseline")
    head.text(left, pad - 2, name[:1].upper() + name[1:], fontproperties=font(22, "bold", name), color=TEXT, ha="left", va="top")
    lines = wrap(note[:1].upper() + note[1:], 18, "normal", w - left - pad)[:3]
    for n, ln in enumerate(lines):
        head.text(left, pad + 28 + n * 25, ln, fontproperties=font(18, "normal", ln), color=GREY, ha="left", va="top")
    top = pad + max(2 * r, 28 + 25 * len(lines)) + 0.7 * pad      # the drawing's frame, under the words
    aw, ah = w - 2 * pad, h - top - pad
    win = focus_window(res, f, kind, item, segs, aw / ah)
    ppu = aw / (win[1] - win[0])
    cv = Canvas(ppu, win, k=FOCUS["k"], crop=True)
    here = {id(s) for s in res["data"]["segs"] if s.kind in ("ARC", "CIRCLE") or near_window(s, win)}
    plan = Plan(cv, res, FOCUS, segs=here, marked=[(i, f)], labels={i: label_}, window=win)
    plan.ground(FOCUS_FADE)
    if kind == "black":                              # the stretch drawn black, in its band, the warning's colour
        for s in segs:
            cv.line(seg_xy(s), SEV["WARNING"], 11 * FOCUS["k"], z=4, alpha=0.4)
    for s in segs:
        cv.line(seg_xy(s), colour(s.color), FOCUS_LW * (0.6 if s.color == "black" else 1.0), z=5)
    _closeup_marks(cv, plan, res, f, kind, item, segs, win, col)
    plan.pins()
    cv.settle()
    cv.polish()
    ax = paint(fig, cv, ppu / 72, (x + pad) / 72, (y + top) / 72, aw / 72, ah / 72)
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, fc="none", ec=RULE, lw=2, zorder=20, gid="ground"))
    return cv


def near_window(s, win):
    """Whether a line comes into the window, or near it."""
    xs, ys = sorted((s.p0[0], s.p1[0])), sorted((s.p0[1], s.p1[1]))
    return xs[1] >= win[0] - 2 and xs[0] <= win[1] + 2 and ys[1] >= win[2] - 2 and ys[0] <= win[3] + 2


def _closeup_marks(cv, plan, res, f, kind, item, segs, win, col):
    """What a close-up shows beside its finding's lines and pin."""
    a, wide = f.at, win[1] - win[0]
    piece = plan.any_home(a)
    if kind == "corner":
        rad = wide * 0.05
        cv.ring(a, rad, SEV["CRITICAL"], 2.6 * 1.3, "ring0")
        plan.rings.append((a, a, rad, "ring0"))
        c = next((c for c in res["corners"] if c["verdict"] == "flag" and math.dist(c["at"], a) < 1e-6), None)
        if c is not None:
            words = f"{c['angle']:.0f}°, no radius"
            cv.text(words, lambda _, w, h, gap: plan.near_spots(a, w, h, gap, (0, -1), start=rad, steps=14), FOCUS["num"], SEV["CRITICAL"],
                    home=piece, own=frozenset(["ring0"]), in_cut=True)
    elif kind == "black":
        ret = next((r for r in res["returns"] if r["black"] and math.dist(r["point"], a) < 1e-6), None)
        words = f"drawn black\n{tc.inch(ret['depth'])} if polished" if ret and ret["depth"] is not None else "drawn black"
        at = segs[0].mid if segs else a
        cv.text(words, lambda _, w, h, gap: plan.near_spots(at, w, h, gap, (0, -1), start=8 * cv.pt, steps=8), FOCUS["num"], SEV["WARNING"], home=piece,
                more=lambda: plan.leads(at, words, FOCUS["num"], (0, -1)))
    elif kind == "sink":
        plan.sink_fit(item["fit"], 0, FOCUS["small"], piece, space=True)
    elif f.rule == "R0":                             # an outline that is open: where, and how much
        plan.openings()
    g = next((g for g in res.get("gaps", []) if g.get("far") and f.rule == "R4" and math.dist(g["side"].middle, a) < 1e-6), None)
    if g is not None:                                # Task 71: a wall line further out than an installation gap: bright, with the distance
        for s in g["far"]:
            cv.line(seg_xy(s), EDGE["black"], FOCUS_LW * 0.6, z=5)
        n = g["side"].normal
        q = g["side"].line.interpolate(0.3 * g["side"].line.length).coords[0]
        w1 = nearest_points(unary_union([LineString(s.points(0.1)) for s in g["far"]]), Point(q))[0].coords[0]
        cv.arrow(q, w1, col, 2.4, "far", head=9)
        cv.text(tc.inch(g["gap"][1]), lambda _, w, h, gap: plan.near_spots(w1, w, h, gap, n, steps=6) + plan.near_spots(q, w, h, gap, neg(n), steps=6),
                FOCUS["num"], col, home=piece, own=frozenset(["far"]))


def focus_picture(res, i, f, png, label_=None, words=None):
    """Task 60: the close-up of one CRITICAL or WARNING for the email to the templater (the shop, 2026-12-16: "In
    email it send just one general pic and I think it is better to send detailed pics in email as well ... for all
    types of warnings I need"). FOCUS_W x FOCUS_H at DPI. Returns dict(size (px), crowd)."""
    fig = plt.figure(figsize=(FOCUS_W, FOCUS_H), dpi=DPI, facecolor="white")
    cv = closeup(fig, 0, 0, FOCUS_W * 72, FOCUS_H * 72, res, i, f, label_, words)
    fig.savefig(png, **SAVE)
    size = fig.canvas.get_width_height()
    plt.close(fig)
    return dict(size=size, crowd=crowd(cv))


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


def detail_sheet(entries, out_png):
    """entries: [(label or None, res, item)] in report order. Up to MAX_PANELS close-ups on one sheet, as in the email; stretches
    drawn black get one first (there are few, and each is a question), then corners, shown in report order."""
    total = len(entries)
    pick = sorted(range(total), key=lambda k: (entries[k][2]["kind"] not in ("black", "sink"), k))[:MAX_PANELS]
    entries = [entries[k] for k in sorted(pick)]
    cols = min(3, len(entries))
    rows = math.ceil(len(entries) / cols)
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    head = fig.add_axes([0, 0, 1, 1], zorder=-2)
    head.axis("off")
    head.set_xlim(0, W_IN)
    head.set_ylim(H_IN, 0)
    title = "Close-ups: only what needs a look" + (f"  ·  {len(entries)} of {total}, all are on the markup and in the report" if total > len(entries) else "")
    head.text(0.42, 0.3, title, fontproperties=font(24, "bold", title), color=TEXT, ha="left", va="top")
    w, h = (W_IN * 72 - 40) / cols, (H_IN * 72 - 80) / rows
    for k, (name, res, item) in enumerate(entries):
        r, c = divmod(k, cols)
        i, f = item["n"], item["finding"]
        words = (f"{name} · " if name else "") + focus_words(res, {i})[i]
        closeup(fig, 20 + c * w, 66 + r * h, w, h, res, i, f, (res.get("labels") or {}).get(i), words)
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
            result["markups"].append(dict(dxf=dxf, png=png, labels=labels, names=res["names"], error=None))
        except Exception as exc:
            plt.close("all")
            result["markups"].append(dict(dxf=dxf, png=None, labels=labels, names=res["names"], error=f"{type(exc).__name__}: {str(exc)[:200]}"))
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
