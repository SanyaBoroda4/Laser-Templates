#!/usr/bin/env python3
"""Pictures of a template check: for the email to the templater and the shop's chat the big photo of each area and a zoomed photo of each
CRITICAL; for the chat one full-size sheet per drawing as well.

    python checker/markup.py <out_dir> [--email email.txt] [--crm crms.json] <dxf> [<dxf> ...]
    ... <out_dir> --photos-only --final final.json ...      the photos again, after the AI review (Task 75)

One look for all of them (Task 76, the shop, 2026-12-23: "I need modern visually comfortable vision"): marks.py says what is drawn on
a drawing, canvas.py finds the place of every pin and text and paints. No two lines of the check's cross, no text lies on a line, no
piece has its size on it but a splash 2" to 6" tall.

The big photo (Task 79, area_photo(); photo-<n>.png), one per drawing. The shop, 2026-12-23: "first I want to see general pics of the whole
area (kitchen, etc) and then zoomed in if it is necessary", "but general photo must be big enough to see evrything in the email". Everything
the templater drew of the area, where he drew it: never split, turned or cropped, no card beside it; its letter and name on top. PNG,
1800 px wide, shown 1000 px wide on a computer: there its numbers are 30 px and its small texts 24 px, in a full kitchen 27 and 21, then 23 and
18, never less. A small area is not blown up. One still too full is drawn taller, then its empty bands get shorter (closer()), and only then
the usual radii may go.

The zoomed photo (zoomed_photo(); photo-<n>-zoom-<F>.png), one per CRITICAL with a place, after its area's big photo: close enough to see
what is wrong, its size on an arrow, the finding's own lines thick and bright, the rest faded; on top its pin, the row's name and the
email's words. Nothing else has one (the shop, 2026-12-23: "We need only zoomed in for critical warnings from template checker").

The sheet (markup_sheet(); markup-<n>.png, 26 x 15 in at 150 dpi = 3900 x 2250 px, white), for the chat: the whole drawing, never cropped
(Task 22), with every mark; on the right a card with the notes, their pins, and the key.

Prints one JSON object: {"markups": [{"dxf", "png", "labels", "names", "error"}] (labels: each finding's, by its F number; names: what the
words call each piece, "left top A", in the order of the check's JSON), "photos": [{"dxf", "png", "size", "scale", "letter", "area", "findings",
"labels", "focus", "level", "inner", "crowd", "cut", "error"}] (focus: a zoomed photo's F number, else null; level: its finding's; scale: paper
inches per drawing inch; inner: the numbers inside the sinks and cut-outs; crowd: texts left out, and thin lines to one further out; cut: lines
past the picture's edge, 0; inner and cut are null on a zoomed photo)}.
A drawing that fails is reported in its entry; the others are still drawn.
"""
from __future__ import annotations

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
import template_check as tc
from closer import closer
from canvas import CARD, EDGE, GREY, LOOSE, NOTE, OFF_LINE, OK, OPEN, POLISH, RNG, RULE, SET, SEV, SINK, TEXT, WANTED, Canvas, font, measure, wrap
from marks import BIG, EMAIL, PHOTOS, SHEET, ZOOM, Plan, colour, seg_xy
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch
from shapely.geometry import LineString, Point, box

W_IN, H_IN, DPI = 26, 15, 150
SAVE = dict(dpi=DPI, metadata={"Software": None}, facecolor="white")      # the same drawing gives the same file
MARGIN_IN = 0.15                     # in of paper kept clear round the drawing
SMALLER = 10.0                       # what a drawing, or its text, half as big would cost: less than a missing note or a thin line
SHEETS = [(BIG, 1.0), (BIG, 0.9), (EMAIL, 1.0), (EMAIL, 0.9), (SHEET, 1.0), (SHEET, 0.9), (SHEET, 0.8)]      # the sheet's looks, the best first
SHEET_FS = (21, 19, 17, 16, 15, 14, 13, 12)      # pt: its card's notes, as big as fits
KEY_FS = 13
KEY = {"overhang": ("dot", OK, "overhang"), "big": ("dot", OK, "overhang"), "off": ("dot", OFF_LINE, "overhang off"),
       "bar": ("dot", OK, "overhang"), "gap": ("dot", GREY, "installation gap"), "wall": ("line", EDGE["black"], "wall line"),
       "asked": ("dash", SEV["WARNING"], "no black line"), "ring": ("ring", SEV["WARNING"], "no radius"), "open": ("dash", OPEN, "outline open"),
       "range": ("line", RNG, "range opening"), "radius": ("dot", NOTE, "R = radius"), "setback": ("line", SET, "setback"),
       "polish": ("ring", POLISH, "polish"), "black": ("line", SEV["WARNING"], "drawn black"),
       "seam": ("dash", EDGE["red"], "seam"), "sinkcab": ("line", SINK, "sink cabinet"), "free": ("line", SINK, "free space"),
       "reveal": ("dot", SINK, "reveal, lip"), "tall": ("line", LOOSE, "splash to come"), "loose": ("line", LOOSE, "not a piece"),
       "dw": ("dot", TEXT, "DW = dishwasher"), "flat": ("line", RNG, "flat edge"), "outlet": ("dot", TEXT, "outlets"),
       "center": ("line", SEV["WARNING"], "sink center"), "miter": ("line", EDGE["magenta"], "mitered edge")}
WALLS_APART = 4                      # walls with no black line on one sheet: up to this many, a note each; more: one note
PHOTO_IN = 12.0                      # in: how wide a big photo is: 1800 px, crisp at almost twice the size it is shown ...
COMPUTER_PX = 1000                   # ... which is this wide in Gmail on a computer
PHOTO_HEAD = 0.62                    # in: the band on top with the area's letter and name
PHOTO_FILL, PHOTO_ROOM = 0.86, 1.6   # the drawing is at most this much of the width, and leaves this many inches of the height to the texts round it
PHOTO_SCALE = 0.11                   # paper inches per drawing inch, at most, where the texts have room (a 60" top: half the width) ...
PHOTO_STEP, PHOTO_DEAR = 1.25, 0.5   # ... else bigger by this much at a time, each time a little dearer
PHOTO_LOOKS = [(0, 1.0, 0.0), (0, 0.9, 2.0), (1, 1.0, 3.0), (1, 0.9, 5.0), (2, 1.0, 8.0), (2, 0.9, 10.0)]     # which of PHOTOS, how much of the
                                     # full size, what it costs: a thin line or one number inside a sink is worth the second text size, not the third
PHOTO_LEAST = 2                      # the last of them have the smallest texts
PHOTO_TALL = 1.0, 1.5                # how tall it may be, by its width: the second only for what finds no room in the first
TOO_FULL = 4                         # more texts than this with no room at the first size: only the smallest texts can help


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def numbered(res):
    """(number, finding) in report order: F1, F2 ... as in the report and the JSON's `id`."""
    return list(enumerate(tc.ordered_findings(res), 1))


# ----------------------------------------------------------------------------
# labels (Task 27, the shop, 2026-12-12: "F1 can be used multiple times in different drawings so it is quite confusing.
# On every picture AI makes we have to use different letters so from check list it will be very easy to pick up and
# scroll down to find the correct picture of warning"): one letter per area, so per drawing, A, B ... for the whole email (Task 79);
# each finding its area's letter and a number, A1, A2 ...; the label replaces the F number wherever a person reads it
# ----------------------------------------------------------------------------
def letter(k):
    """The k-th drawing's letter: 0 -> A ... 25 -> Z, 26 -> AA."""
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


places = tc.places                   # where each piece lies among its kind, as drawn: 'left', 'upper right' ...


def piece_names(pieces, letter_):
    """What the words call each piece (Task 76; the shop, 2026-12-23: "we dont need to write all dimensions like length and width of
    each piece"): its place among its kind on the drawing, its kind and the area's letter: 'top A', 'left top B', 'left end C' (a
    part of a full-height splash). In the order of `pieces`, which is the order of the JSON's."""
    kinds, out = [p.label.rsplit('" ', 1)[-1] for p in pieces], [None] * len(pieces)
    for kind in dict.fromkeys(kinds):
        same = [k for k, other in enumerate(kinds) if other == kind]
        for k, place in zip(same, places([pieces[k].bbox for k in same])):
            out[k] = f"{place} {kind} {letter_}".strip()
    return out


def assign_labels(res, first=0):
    """Gives every finding its label before anything is drawn: the letter of its drawing, the first-th of the email, and its number
    (label_order()). Sets res["letter"], res["labels"] ({F number: label}) and res["names"], what the words call each piece."""
    L = letter(first)
    res.update(letter=L, labels={i: f"{L}{n}" for n, i in enumerate(label_order(res), 1)}, names=piece_names(res["pieces"], L))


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
    """The notes of the sheet's card: each checklist row with a pin on the drawing, once, with its pins, coloured as they are:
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


def title_of(res):
    """The heading of a drawing's pictures: its letter and its area, 'B · Kitchen'."""
    return f"{res['letter']} · {area_of(res)}"


def card(title, notes, kinds, width, tallest, sty):
    """The sheet's card, planned: the title, each note with its pins (round, as on the drawing), a bold name and grey words,
    then the key: short samples of the marks on this drawing, in two columns where they fit. notes: the ways to say them (panel_notes),
    the best first. As big as fits in `tallest` points: SHEET_FS down to the least, then the next way, and only then the last notes give
    way to "… and N more in the full report". Returns ([what to draw, in points from the card's inner top-left corner], the height it needs)."""
    key = sorted(dict.fromkeys(KEY[k] for k in KEY if k in kinds), key=lambda q: -measure(q[2], KEY_FS)[0])
    last = notes[-1]
    for some, more, fs in [(way, 0, fs) for way in notes for fs in SHEET_FS] + [(last[:n], len(last) - n, SHEET_FS[-1]) for n in range(len(last) - 1, -1, -1)]:
        ops, height = _card(title, some, more, key, width, fs, sty["pin"], sty["pin_fs"])
        if height <= tallest:
            break
    return ops, height


def _card(title, notes, more, key, width, fs, rad, pin_fs):
    lh, ops, y = fs * 1.42, [], 4.0
    head, kfs = 21 * max(fs / 16.5, 1) if fs > 13 else 18, max(fs - 4, KEY_FS)      # the title's size and the key's
    for ln in wrap(title, head, "bold", width):
        ops.append(("text", 0, y, ln, head, "bold", TEXT))
        y += head * 1.34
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
        words = f"… and {more} more in the full report" if more else "Nothing to fix here"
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
def best_plan(res, frame, paper, looks, least=WANTED, last=None, **shows):
    """The drawing with its marks at the size where they stand best: planned in one look after the other, until every text of it has its
    place, none only on the stone or at the end of a thin line. looks: [(style, paper inches per drawing inch, what it costs)], the best
    first; frame: what the picture shows in any case; paper: (width, height) in inches it may take; least: a text worth less may be left
    out; last: how many of the last looks are left to try when the first is TOO_FULL; shows: what is drawn (Plan). Returns (the canvas,
    settled, its scale, its style)."""
    best, looks = None, list(looks)
    while looks:
        sty, scale, dear = looks.pop(0)
        cv = Canvas(72 * scale, frame, room=(paper[0] / scale, paper[1] / scale), k=sty["k"])
        Plan(cv, res, sty, **shows).build()
        score = cv.settle() + dear
        if best is None and last and crowd(cv)["forced"] > TOO_FULL:
            looks = looks[-last:]
        if best is None or score < best[0]:
            best = (score, cv, scale, sty)
        if not crowded(cv, least):                   # as it should be
            break
    best[1].polish()
    return best[1:]


def crowded(cv, least=WANTED):
    """Whether a text the picture needs found no room (or one that yields to every other, or the words of a pin: another look may have it), or
    stands on the stone, or in its cut-out but smaller or away from its corner (a radius), outside its piece (a sink's), in front of its notch (a
    farmhouse sink's) or further out with a thin line."""
    return any(it.worth >= least or it.meek or it.tag and it.tag[0] == "ask" for it in cv.left) or any(
        it.at is not None and it.spot().how in ("lead", "on", "inner", "out", "front") for it in cv.items)


def crowd(cv):
    """How crowded a plan is: the texts left out that the picture needs, and the thin lines to one further out."""
    return dict(forced=sum(it.worth >= WANTED for it in cv.left), far=sum(it.at is not None and it.spot().how == "lead" for it in cv.items))


def lost(cv):
    """What the texts and pins left out that the picture needs are worth together, and the walls whose dashes a ring covers; a pin that stands away
    from its line counts a little, and so does a text about a sink that stands outside its piece."""
    away = [it.spot().how for it in cv.items if it.at is not None and (it.radius or it.spot().how == "out")]
    return sum(it.worth for it in cv.left if it.worth >= WANTED) + WANTED * (away.count("lead") + cv.hidden) + WANTED / 2 * away.count("out")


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
    if res.get("labels") is None:
        assign_labels(res)
    labels = res["labels"]
    x0, x1, y0, y1 = extent(res)
    w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    left, top, aw, ah = 0.3, 1.25, 18.2, H_IN - 1.55       # the drawing's part of the sheet, in inches
    base = min(aw * 0.86 / w, ah * 0.84 / h)
    looks = [(sty, base * share, SMALLER * (2 * (1 - share) + 1 - sty["num"] / BIG["num"])) for sty, share in SHEETS]
    cv, scale, sty = best_plan(res, (x0, x1, y0, y1), (aw - 2 * MARGIN_IN, ah - 2 * MARGIN_IN), looks, marked=marked, labels=labels)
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
    ops, _ = card(title_of(res), [way + loose for way in notes], cv.drawn_kinds(), cw * 72 - 44, ch * 72 - 44, sty)
    draw_card(fig, ops, cx * 72, 0.3 * 72, cw * 72, ch * 72, pad=22)
    fig.savefig(out_png, **SAVE)
    cut = cut_count(ax)
    plt.close(fig)
    return dict(cut=cut, crowd=crowd(cv))


# ----------------------------------------------------------------------------
# the big photo of an area (Task 79)
# ----------------------------------------------------------------------------
def photo_looks(full):
    """The sizes to try for a drawing that fills its picture at `full` paper inches per drawing inch: [(style, scale, what it costs)]. The
    biggest text first; a small area drawn small, and bigger only where its texts find no room."""
    out, scale = [], min(full, PHOTO_SCALE)
    while scale < 0.999 * full:
        out.append((PHOTOS[0], scale, PHOTO_DEAR * len(out)))
        scale *= PHOTO_STEP
    return out + [(PHOTOS[n], full * share, PHOTO_DEAR * len(out) + dear) for n, share, dear in PHOTO_LOOKS]


def photo_scale(res, share):
    """The paper inches per drawing inch of a drawing that fills a big photo `share` times as tall as wide."""
    x0, x1, y0, y1 = extent(res)
    return min(PHOTO_IN * PHOTO_FILL / max(x1 - x0, 1.0), (PHOTO_IN * share - PHOTO_HEAD - PHOTO_ROOM) / max(y1 - y0, 1.0))


def photo_plan(res, marked, labels):
    """The big photo planned: (the canvas, settled, its scale, its style), as tall as wide at most. When a text it needs finds no room there, with
    the smallest texts and one after the other: a taller picture, if the height kept the drawing small; the drawing with its empty bands
    shortened (closer()); small rings, and the usual radii only where they have room."""
    def plan(drawing, share, looks, tight=False):
        paper = PHOTO_IN - 2 * MARGIN_IN, PHOTO_IN * share - PHOTO_HEAD - 2 * MARGIN_IN
        return best_plan(drawing, extent(drawing), paper, looks, WANTED / 2, PHOTO_LEAST, marked=drawing["marked"], labels=labels, photo=True, tight=tight)
    res, (low, high) = dict(res, marked=marked), PHOTO_TALL
    best = plan(res, low, photo_looks(photo_scale(res, low)))
    if lost(best[0]):
        near = closer(res)
        for drawing, tight in ((res if photo_scale(res, high) > photo_scale(res, low) else None, False), (near, False), (near or res, True)):
            if drawing is not None and lost(best[0]):
                got = plan(drawing, high, photo_looks(photo_scale(drawing, high))[-PHOTO_LEAST:], tight)
                if lost(got[0]) < lost(best[0]):
                    best = got
    return best


def area_photo(res, marked, labels, png):
    """The big photo of one area: everything drawn, with its marks, as tall as it needs. Returns dict(size (width, height in pixels), scale (paper
    inches per drawing inch), inner (the values inside the sinks and cut-outs), crowd, cut)."""
    cv, scale, _ = photo_plan(res, marked, labels)
    x0, x1, y0, y1 = cv.extent()
    tall = (y1 - y0) * scale + 2 * MARGIN_IN + PHOTO_HEAD
    fig = plt.figure(figsize=(PHOTO_IN, tall), dpi=DPI, facecolor="white")
    ax = paint(fig, cv, scale, 0, PHOTO_HEAD, PHOTO_IN, tall - PHOTO_HEAD)
    words = title_of(res)
    while measure(words, 26, "bold")[0] > 72 * PHOTO_IN - 40:      # a long name of a file with no area in it
        words = words[:-2].rstrip() + "…"
    fig.text(0.28 / PHOTO_IN, 1 - 0.47 / tall, words, fontproperties=font(26, "bold", words), color=TEXT, ha="left", va="baseline")
    fig.savefig(png, **SAVE)
    size, cut = fig.canvas.get_width_height(), cut_count(ax)
    plt.close(fig)
    inner = [it.forms[0] for it in cv.items if it.at is not None and it.tag and it.tag[0] == "inside"]
    return dict(size=size, scale=round(scale, 4), inner=inner, crowd=crowd(cv), cut=cut)


def email_pictures(res, out_dir, stem="photo", first=0, focus=(), levels=None):
    """The pictures of one drawing for the email and the chat, in their order: its big photo, then the zoomed photo of each CRITICAL in
    `focus` (F numbers: pick_focus). Returns [dict(png, size (w, h in px), letter (the area's), area, findings (F numbers), labels (those of the pins
    on it), focus, level (a zoomed photo's F number and its level, else None), scale, inner, crowd, cut)]. first: the drawing's place in the email, so
    its letter; every label is given before anything is drawn (assign_labels()).
    levels (Task 75): {F number: level}, the findings the AI review lowered, for the pictures drawn again after it: one lowered to a note has
    no mark, one lowered to a CHECK a CHECK's colour. The labels stay as they were: a hole in the numbers is fine then."""
    os.makedirs(out_dir, exist_ok=True)
    assign_labels(res, first)
    nf, labels, L = dict(numbered(res)), res["labels"], res["letter"]
    if levels:
        res = dict(res, calm=[dict(rule=nf[i].rule, at=nf[i].at) for i, lv in levels.items() if i in nf and lv not in SEV and nf[i].at is not None])
        nf = {i: dataclasses.replace(f, severity=levels[i]) if levels.get(i, f.severity) != f.severity else f for i, f in nf.items()}
    marked = [(i, f) for i, f in nf.items() if f.severity in SEV and f.at is not None]
    png = os.path.join(out_dir, f"{stem}.png")
    out = [dict(png=png, letter=L, area=area_of(res), findings=[i for i, _ in marked], labels=sorted((labels[i] for i, _ in marked), key=label_key),
                focus=None, level=None, **area_photo(res, marked, labels, png))]
    words, same = focus_words(res, focus), same_number(res, [i for i, f in nf.items() if f.severity in FOCUS_LEVELS and f.at is not None])
    for i in sorted(focus, key=lambda i: label_key(labels[i])):
        png, (said, ids) = os.path.join(out_dir, f"{stem}-zoom-{i}.png"), same.get(i, (words[i], [i]))
        named = sorted((labels[n] for n in ids), key=label_key)
        out.append(dict(png=png, letter=L, area=area_of(res), findings=ids, labels=named, focus=i, level=nf[i].severity, inner=None, cut=None,
                        **zoomed_photo(res, i, nf[i], png, labels[i], said, out[0]["scale"], email_rows.refs_text(named))))
    return out


# ----------------------------------------------------------------------------
# a zoomed photo of every CRITICAL (Task 60, Task 79)
# ----------------------------------------------------------------------------
FOCUS_LEVELS = ("CRITICAL",)         # the shop (2026-12-23): "for warnings ( orange) i dont need zoomed in photos below. We need only zoomed in
                                     # for critical warnings from template checker"
FOCUS_MAX = 10                       # zoomed photos in one email at most; the email says so under an area's photo that has more
FOCUS_W, FOCUS_H = 8.0, 6.0          # in at DPI: 1200 x 900 px. Gmail shows it 1000 px wide on a computer and the whole width on a phone
SINK_H = 7.6                         # in: a sink too close to its panel: its whole cabinet and the numbers beside it are in sight, as big as they can be
FOCUS_LINES = 4                      # the lines its words may have at most; a fourth makes the picture taller
FOCUS_FADE = 0.22                    # the rest of the drawing, faded (as on the chat's close-ups of the CNC check)
FOCUS_LW = 5.0                       # the finding's own lines, thick
FOCUS_SPAN = (12.0, 50.0)            # in of drawing across the picture: at least, and at most (a longer edge runs off it)
FOCUS_CLOSER = 1.25                  # several edges with one finding are all in sight as long as the photo is this much closer than the big one
FOCUS_MARGIN = 6.0                   # in round the finding's own lines (a sink's wall behind it, at 5 1/2", is in sight)
FOCUS_RIM = 9.0                      # pt between the frame of the zoomed drawing and the texts in it
FOCUS_WORDS = 48.0                   # pt outside the edges with no cabinet line: room for the words at each
BARE_SPAN, OUTLET_SPAN = 11.0, 13.0  # in of drawing across: a corner past the upper cabinet; an outlet near the end of its splash
SIZE_PT, SIZE_SPAN = 28.0, 4.0       # pt: an overhang is at least this deep on its zoomed photo, down to this many inches across


def pick_focus(results, levels=None):
    """Which findings of the whole email get a zoomed photo: every CRITICAL with a place, in drawing and report order, FOCUS_MAX at most.
    results: the checker's result of each drawing, None where it failed; levels: per drawing index, {F number: level}, those the AI review
    lowered (Task 75). The same number at several edges has one, of the first of them (the shop, 2026-12-26: "Agree, that makes a lot of sense").
    Returns {drawing index: {F numbers}}."""
    every = []
    for k, res in ((k, res) for k, res in enumerate(results) if res is not None):
        level = {i: (levels or {}).get(k, {}).get(i, f.severity) for i, f in numbered(res) if f.at is not None}
        ids = [i for i, lv in level.items() if lv in FOCUS_LEVELS]
        rest = {i for group in same_number(res, ids).values() for i in group[1][1:]}
        every += [(k, i) for i in ids if i not in rest]
    out = {}
    for k, i in every[:FOCUS_MAX]:
        out.setdefault(k, set()).add(i)
    return out


def same_number(res, ids):
    """Of these findings those that are one row of the list, one number at several edges (email_rows.SAME_NUMBER): {the first one's F number: (the row's
    words, the F numbers)}."""
    xs = [dict(id=f"F{i}", piece=f.piece, email=f.email) for i, f in numbered(res)
          if i in ids and getattr(f, "email", None) and f.email["row"] in email_rows.SAME_NUMBER]
    groups = [(row, text, sorted(int(x["id"][1:]) for x in group)) for row, _, text, group in email_rows.grouped([(x, "crit") for x in xs])]
    return {g[0]: (f"{row}: {text.replace('**', '')}", g) for row, text, g in groups if len(g) > 1}


def focus_words(res, ids):
    """{F number: the email's words for that one finding}: its checklist row and its note, as the checklist says it
    ('Splashes: length 24" → 25 1/2"'); the finding's title when it has no email form."""
    out = {}
    for x in tc.to_dict(res)["findings"] if ids else []:
        i = int(x["id"][1:])
        if i in ids:
            e = x.get("email")
            out[i] = f"{e['row']}: " + email_rows.say(x, upper=False).replace("**", "") if e else x["title"]
    return out


def zoom_kind(res, f):
    """What a zoomed photo shows of its finding beside its lines, and from what: 'overhang', one too short (its row of the check); 'none',
    no overhang added (the edges); 'splash', one that must grow with a corrected edge (as the check keeps it); 'sink', one that does not fit
    (its fit); 'open', an outline that does not close (its free ends); else 'line'."""
    def here(q):
        return math.dist(q, f.at) < 1e-6
    if f.rule == "R1":
        row = next((r for x in res["rows"] for r in [x, *(x.get("parts") or [])] if here(r["side"].middle)), None)
        if row and tc.on_cabinet(row):
            return "overhang", row
        if row and row.get("verdict") == "no cabinet line":
            return "none", [r["side"] for r in res["rows"] if r["piece"] is row["piece"] and r.get("verdict") == row["verdict"]]
        grown = next((g for fx in res["fixes"] for g in fx["splashes"] if here(tc.centre(g["piece"]))), None)
        if grown:
            return "splash", grown
    if f.rule == "R3":
        fit = next((r["fit"] for r in res["survey"] if r.get("fit") and r["fit"]["level"] == "CRITICAL" and here(tc.fit_at(r["fit"]))), None)
        if fit:
            return "sink", fit
    for rule, kind, key in (("R5", "bare", "bare"), ("R9", "outlet", "outlet_ends")):          # red past the upper cabinet; an outlet too near to the end
        got = next((r for r in res.get(key) or [] if here(r["at"])), None) if f.rule == rule else None
        if got:
            return kind, got
    if f.rule == "R0":                               # of a top that was not checked its own openings, or where its lines meet (Task 83)
        t = next((t for t in res["data"].get("unchecked", []) if here(t["at"])), None)
        return "open", (t["ends"] if t else [q for o in res["data"].get("opens", []) for q in o["ends"]]) or [f.at]
    return "line", None


def zoom_segs(res, f, kind, item):
    """The finding's own lines, thick and bright on its zoomed photo: the edges it is about, the splash, else the edge (side) whose middle it
    is at, every outline line through its place, the cut-out it lies in or the outline of the piece it lies in."""
    if kind == "overhang":
        return list(item["side"].segs)
    if kind == "none":
        return [s for sd in item for s in sd.segs]
    if kind == "splash":
        return [s for sd in item["piece"].sides for s in sd.segs]
    if kind == "bare":                               # Plan.zoomed_bare has them
        return []
    if kind == "outlet":
        return list(item["lp"]["segs"])
    if kind == "open":                               # the lines that end there, or meet there
        return [s for s in res["data"]["segs"] if s.layer == tc.OUTLINE_LAYER and s.kind != "CIRCLE" and s.color in tc.OUTLINE_COLORS
                and any(LineString(seg_xy(s)).distance(Point(e)) <= 2 * tc.JOIN_TOL for e in item)]
    here, pieces = Point(item["at"] if kind == "sink" and tc.too_close(item) else f.at), res["pieces"]
    loops = [lp for p in pieces for lp in p.inner_loops]
    edge = next((sd for p in pieces for sd in p.sides if math.dist(sd.middle, f.at) < 1e-6), None)
    if edge is not None:
        return list(edge.segs)
    near = [s for segs in [sd.segs for p in pieces for sd in p.sides] + [lp["segs"] for lp in loops] for s in segs
            if LineString(s.points(0.1)).distance(here) <= 0.05]
    inside = next((lp["segs"] for lp in loops if lp["poly"].contains(here)), None)
    if near or inside is not None:
        return near or list(inside)
    p = next((p for p in pieces if p.poly.buffer(0.05).contains(here)), None)
    return [s for sd in p.sides for s in sd.segs] if p is not None else []


def zoom_window(f, kind, item, segs, w, h, far=math.inf):
    """The zoomed photo's frame (x0, x1, y0, y1) in drawing inches, for a picture of w x h points: an overhang from its edge to the cabinet line
    with a little beyond both; the end of a splash that must grow; a sink's whole cabinet, with room for the numbers beside it and for the
    space between its panels before it; else the finding's own lines with FOCUS_MARGIN round them, at least FOCUS_SPAN[0] wide. One wider
    than FOCUS_SPAN[1] (a long edge; several edges: than `far`, which is as far away as it may be) is the part round the finding's place."""
    aspect, most, words = w / h, min(far, FOCUS_SPAN[1]), 0.0
    if kind == "overhang":
        depth, n = item["cab"][0], item["side"].normal
        wide = max(min(FOCUS_SPAN[0], w * depth / SIZE_PT), SIZE_SPAN, 4 * depth)
        cx, cy = f.at[0] - n[0] * 0.1 * wide, f.at[1] - n[1] * 0.1 * wide / aspect
        return cx - wide / 2, cx + wide / 2, cy - wide / aspect / 2, cy + wide / aspect / 2
    if kind in ("bare", "outlet"):                   # the corner, with some of the cabinet and of the polished end; the outlet and the end beside it
        if kind == "bare":
            at, wide, (dx, dy) = item["ends"][1], max(BARE_SPAN, 5 * item["length"]), (-0.14 * item["way"], -0.08)
        else:
            at, wide, (dx, dy) = item["arrow"][1], OUTLET_SPAN, (-0.12 * v for v in item["out"])
        cx, cy = at[0] + dx * wide, at[1] + dy * wide / aspect
        return cx - wide / 2, cx + wide / 2, cy - wide / aspect / 2, cy + wide / aspect / 2
    if kind == "sink" and tc.too_close(item):        # the cabinet with its numbers beside it, from the front edge to the wall
        fr = item["_frame"]
        u, v = fr["rt"], fr["n_in"]
        ends, sides = (min(fr["sL"], fr["s0"]) - 7.5, max(fr["sR"], fr["s1"]) + 7.5), (fr["b0"] - 7.5, fr["b1"] + 1.5)
        pts = [(u[0] * e + v[0] * t, u[1] * e + v[1] * t) for e in ends for t in sides]
        margin, most = 0.0, math.inf
    elif kind == "sink":
        fr = item["_frame"]
        u, v = fr["rt"], fr["n_in"]
        room = FOCUS_MARGIN * (1.0 if min(abs(u[0]), abs(u[1])) < 0.17 else 2.0)      # a slanted one: its words run along it, their corners stick out
        pts = [(u[0] * e + v[0] * t, u[1] * e + v[1] * t) for e in (min(fr["sL"], fr["s0"]) - room, max(fr["sR"], fr["s1"]) + room)
               for t in (min(fr["b0"], fr["o0"]) - 1.2 * room, max(fr["b1"], fr["o1"]) + 0.5 * FOCUS_MARGIN)]
        margin, most = 0.0, math.inf
    elif kind == "splash":
        pts, margin = [q for a, b, _ in splash_ends(item) for q in (a, b)], FOCUS_MARGIN
    elif kind == "open":
        pts, margin, most = item, FOCUS_MARGIN, far if len(item) > 2 else most
    else:
        xs, ys = seg_bounds(segs)
        pts, margin = list(zip(xs, ys)) + [f.at], FOCUS_MARGIN if segs else FOCUS_SPAN[0] / 2
        if kind == "none":
            most, words = far if len(item) > 1 else most, FOCUS_WORDS
    lo, hi = [min(q[i] for q in pts) for i in (0, 1)], [max(q[i] for q in pts) for i in (0, 1)]
    wide = max(FOCUS_SPAN[0], *((b - a + 2 * margin) * by for a, b, by in zip(lo, hi, (1.0, aspect))),
               *((b - a) * by / (1 - 2 * words / size) for a, b, by, size in zip(lo, hi, (1.0, aspect), (w, h))))
    mid, wide = [(a + b) / 2 for a, b in zip(lo, hi)], min(wide, most)
    for i, half in enumerate((wide / 2, wide / aspect / 2)):           # what does not fit: the part round the finding's place
        if hi[i] - lo[i] + 2 * margin > 2 * half:
            mid[i] = min(max(f.at[i], lo[i] - margin + half), hi[i] + margin - half)
    return mid[0] - wide / 2, mid[0] + wide / 2, mid[1] - wide / aspect / 2, mid[1] + wide / aspect / 2


def splash_ends(grown):
    """The ends of a splash that must grow: [(the middle of its end, where that end has to be, how much further)]."""
    out = []
    for v, more in grown["ends"]:
        a = max(grown["piece"].sides, key=lambda sd: tc.dot(sd.normal, v)).middle
        out.append((a, (a[0] + v[0] * more, a[1] + v[1] * more), more))
    return out


def zoomed_photo(res, i, f, png, label, words, scale, refs=None):
    """The zoomed photo of one CRITICAL: its pin, the row's name in bold and the email's words in grey; under them the drawing, close up: its
    own lines thick and bright (zoom_segs), the rest faded, the pin on the line, and its size on an arrow (_zoom_marks). FOCUS_W x FOCUS_H
    at DPI. scale: the big photo's, which it must be closer than. refs: the labels of all the edges with that number, 'B1–B4', where it stands for
    several. Returns dict(size (px), scale, crowd)."""
    kind, item = zoom_kind(res, f)
    segs, col = zoom_segs(res, f, kind, item), SEV[f.severity]
    W, pad, r = FOCUS_W * 72, 18.0, 19.0
    name, _, note = words.partition(": ")
    refs = refs or label
    wide = max(measure(refs, 18, "bold")[0] + 1.1 * r, 2 * r) if refs != label else 2 * r            # a pin, longer for several labels
    left = pad + wide + 12
    lines = wrap(note[:1].upper() + note[1:], 18, "normal", W - left - pad)[:FOCUS_LINES]
    high = (SINK_H if kind == "sink" and tc.too_close(item) else FOCUS_H) + 25 / 72 * max(0, len(lines) - 3)      # taller for a fourth line
    fig = plt.figure(figsize=(FOCUS_W, high), dpi=DPI, facecolor="white")
    H = high * 72
    head = fig.add_axes([0, 0, 1, 1], zorder=-1)
    head.axis("off")
    head.set_xlim(0, W)
    head.set_ylim(H, 0)
    if wide > 2 * r:
        head.add_line(Line2D([pad + r, pad + wide - r], [pad + r, pad + r], color=col, lw=2 * r, solid_capstyle="round"))
    else:
        head.add_patch(Circle((pad + r, pad + r), r, fc=col, ec="none"))
    head.text(pad + wide / 2, pad + r + 0.364 * 18, refs, fontproperties=font(18, "bold", refs), color="white", ha="center", va="baseline")
    head.text(left, pad - 2, name[:1].upper() + name[1:], fontproperties=font(22, "bold", name), color=TEXT, ha="left", va="top")
    for n, ln in enumerate(lines):
        head.text(left, pad + 28 + n * 25, ln, fontproperties=font(18, "normal", ln), color=GREY, ha="left", va="top")
    top = pad + max(2 * r, 28 + 25 * len(lines)) + 0.7 * pad      # the drawing's frame, under the words
    aw, ah = W - 2 * pad, H - top - pad
    win = zoom_window(f, kind, item, segs, aw, ah, aw / 72 * (PHOTO_IN / FOCUS_W) / (FOCUS_CLOSER * scale))      # both are shown as wide
    ppu = aw / (win[1] - win[0])
    rim = FOCUS_RIM / ppu                            # no text touches the picture's frame
    cv = Canvas(ppu, (win[0] + rim, win[1] - rim, win[2] + rim, win[3] - rim), k=ZOOM["k"], crop=True)
    here = {id(s) for s in res["data"]["segs"] if s.kind in ("ARC", "CIRCLE") or near_window(s, win)}
    plan = Plan(cv, res, ZOOM, marked=[(i, f)], labels={i: label}, segs=here, window=win)
    plan.ground(FOCUS_FADE)
    for s in segs:
        cv.line(seg_xy(s), colour(s.color), FOCUS_LW * (0.6 if s.color == "black" else 1.0), z=5)
    if kind == "overhang":
        plan.zoomed_overhang(item)
    elif kind == "none":
        for sd in (sd for sd in item if sd.line.intersection(box(win[0], win[2], win[1], win[3])).length * ppu > FOCUS_WORDS):      # in sight
            plan.beside_edge(next(p for p in res["pieces"] if any(s is sd for s in p.sides)), sd, "no cabinet line", col, ZOOM["num"], WANTED)
    elif kind == "splash":
        plan.zoomed_splash(splash_ends(item), item["piece"])
    elif kind == "bare":
        plan.zoomed_bare(item)
    elif kind == "outlet":
        plan.zoomed_outlet(item)
    elif kind == "sink" and tc.too_close(item):
        plan.panel_room(item, 0, plan.any_home(f.at), zoom=True)
        plan.centers(named=True)                     # how far it is off the middle of its cabinet, when that is asked too
    elif kind == "sink":
        plan.sink_fit(item, 0, ZOOM["small"], plan.any_home(f.at), space=True)
    elif kind == "open":
        plan.unchecked()
        plan.openings()
    plan.pins()
    cv.settle()
    cv.polish()
    ax = paint(fig, cv, ppu / 72, pad / 72, top / 72, aw / 72, ah / 72)
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, fc="none", ec=RULE, lw=2, zorder=20, gid="ground"))
    fig.savefig(png, **SAVE)
    size = fig.canvas.get_width_height()
    plt.close(fig)
    return dict(size=size, scale=round(ppu / 72, 4), crowd=crowd(cv))


def near_window(s, win):
    """Whether a line comes into the window, or near it."""
    xs, ys = sorted((s.p0[0], s.p1[0])), sorted((s.p0[1], s.p1[1]))
    return xs[1] >= win[0] - 2 and xs[0] <= win[1] + 2 and ys[1] >= win[2] - 2 and ys[0] <= win[3] + 2


# ----------------------------------------------------------------------------
def main(argv):
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    out_dir, rest = argv[0], argv[1:]
    subject = email = None
    only, crosses, crms, final = False, {}, {}, {}
    while rest[:1] in (["--email"], ["--cross"], ["--crm"], ["--final"], ["--photos-only"]):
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
        elif rest[0] == "--final":                       # Task 75: after the AI review: {dxf: {"F3": "NOTE"}}
            with open(rest[1], encoding="utf-8") as fh:
                final = json.load(fh)
            rest = rest[2:]
        else:                                            # the photos again, only of the drawings the review changed; no sheet
            only, rest = True, rest[1:]
    os.makedirs(out_dir, exist_ok=True)
    result, checked = dict(markups=[], photos=[]), []
    for dxf in rest:
        try:
            res = tc.run(dxf, email, subject, tc.read_crm(crms[dxf]) if crms.get(dxf) else None, [d for d in rest if d != dxf])
            res["do_not_cut"] = [str(x) for x in crosses.get(dxf) or []]
            checked.append((res, None))
        except Exception as exc:                     # one bad drawing does not stop the others
            checked.append((None, exc))
    levels = {k: {int(i[1:]): lv for i, lv in (final.get(dxf) or {}).items()} for k, dxf in enumerate(rest)}
    was, focus = pick_focus([r for r, _ in checked]), pick_focus([r for r, _ in checked], levels)
    for k, (dxf, (res, exc)) in enumerate(zip(rest, checked)):      # the k-th drawing has the k-th letter, whatever became of the others
        if only and (exc is not None or not levels[k] and focus.get(k) == was.get(k)):
            continue
        if exc is not None:
            result["markups"].append(dict(dxf=dxf, png=None, labels={}, error=_why(exc)))
            continue
        assign_labels(res, k)
        labels = {f"F{i}": lab for i, lab in sorted(res["labels"].items())}
        try:
            result["photos"] += [dict(dxf=dxf, error=None, **e) for e in email_pictures(res, out_dir, f"photo-{k}", k, focus.get(k, ()), levels[k])]
        except Exception as exc:
            plt.close("all")
            result["photos"].append(dict(dxf=dxf, png=None, error=_why(exc)))
        if only:
            continue
        png = os.path.join(out_dir, f"markup-{k}.png")
        try:
            markup_sheet(res, png)
            result["markups"].append(dict(dxf=dxf, png=png, labels=labels, names=res["names"], error=None))
        except Exception as exc:
            plt.close("all")
            result["markups"].append(dict(dxf=dxf, png=None, labels=labels, names=res["names"], error=_why(exc)))
    print(json.dumps(result))
    return 0


def _why(exc):
    return f"{type(exc).__name__}: {str(exc)[:200]}"


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
