"""What a template check's pictures show, for the tests (Tasks 76 and 79).

watching() keeps every picture that is saved inside its block, as a Picture: the plan behind it (what is drawn, where each pin
and text went), its card, and its faults, read back from the painted artists (canvas.faults). sheet() and email() draw one
drawing's pictures and give them back like that. problems() is what must never be on one of them, and row_problems() what the email's
rows and its pictures say differently: the tests ask both of every made-up drawing here, and of every stored template in the private
repo. The checks under them (untouched_pins(), walls(), stray_radii(), bare_gaps(), piece_sizes()) take nothing from the code that
placed the marks: they measure on the check's own result."""
import contextlib
import math
import os
import re
from unittest import mock

import matplotlib.figure
import shapely
from shapely.geometry import LineString, Point

import canvas
import email_rows
import marks
import markup
import template_check as tc

SIZE = r'\d+(?: \d+/\d+)?(?:/\d+)?"'                     # 4", 25 1/2", 3/4"
PIECE = r"(?:top|splash|miter|waterfall|surround|hearth|mantel|island|raised bar|bar|strip|piece|left end|right end|left side|right side|middle|bottom)"
SIZED = re.compile(rf"{SIZE}(?: ?[x×] ?{SIZE})* {PIECE}\b", re.I)
LEAST_PX = 18                                            # the smallest text of a photo in the email, 1000 px wide (Task 79) ...
NOTCH_PX = 11.5                                          # ... but a farmhouse sink's words inside its notch, 10 pt (Task 85: "smaller font to it can fit inside")
CUT_PX = 15.0                                            # ... and a cut-out's radius, 13 pt (Task 86: "must be inside the sink cut out")


class Picture:
    """One saved picture."""

    def __init__(self, fig, path):
        self.name, self.size = os.path.basename(str(path)), fig.canvas.get_width_height()
        self.drawings = getattr(fig, "_drawings", [])                     # [(axes, canvas)]
        self.card = [op for ops in getattr(fig, "_cards", []) for op in ops]
        self.faults = [x for ax, _ in self.drawings for x in canvas.faults(ax)]
        self.cut = sum(markup.cut_count(ax) for ax, _ in self.drawings)
        on = {id(ax) for ax, _ in self.drawings}
        self.head = [(t.get_text(), t.get_color(), t.get_fontsize()) for ax in fig.axes if id(ax) not in on for t in ax.texts]     # its card too
        self.head += [(t.get_text(), t.get_color(), t.get_fontsize()) for t in fig.texts]
        shown = markup.COMPUTER_PX / fig.get_figwidth() / 72             # px of a point, where the email is 1000 px wide
        self.px = [(t.get_text(), round(t.get_fontsize() * shown, 1)) for t in [*fig.texts, *(t for ax in fig.axes for t in ax.texts)] if t.get_text()]
        self.gids = [a.get_gid() or "" for ax, _ in self.drawings for a in [*ax.lines, *ax.patches]]
        self.lines = [ln for ax, _ in self.drawings for ln in ax.lines]
        self.patches = [q for ax, _ in self.drawings for q in ax.patches]

    @property
    def items(self):
        """Every pin and text that found its place."""
        return [it for _, cv in self.drawings for it in cv.items if it.at is not None]

    @property
    def left(self):
        """The first wording of every text that found none."""
        return [it.forms[0] for _, cv in self.drawings for it in cv.left]

    def tagged(self, kind):
        return [it for it in self.items if it.tag and it.tag[0] == kind]

    @property
    def pins(self):
        """{label: its item} on the drawing."""
        return {it.forms[0]: it for it in self.tagged("pin")}

    @property
    def texts(self):
        """Every text on the drawing but the pins, a wording of two lines as one."""
        return [said(it) for it in self.items if not it.radius]

    def text(self, words):
        """The one item with these words."""
        (it,) = [it for it in self.items if said(it) == words]
        return it

    @property
    def notes(self):
        """The card's words, its key left out."""
        ops = self.card[:next((k for k, op in enumerate(self.card) if op[0] == "rule"), len(self.card))]
        return " ".join(op[3] for op in ops if op[0] == "text").replace("\u00a0", " ")

    @property
    def key_places(self):
        """[(words, how far in from the card's edge)] of the key."""
        ops = self.card[next((k for k, op in enumerate(self.card) if op[0] == "rule"), len(self.card)):]
        return [(op[3], op[1]) for op in ops if op[0] == "text"]

    @property
    def key(self):
        return [words for words, _ in self.key_places]

    @property
    def card_pins(self):
        """[(label, colour)] on the card."""
        return [(op[3], op[4]) for op in self.card if op[0] == "pin"]

    @property
    def leads(self):
        """The texts that stand further out, with a thin line to their place."""
        return [said(it) for it in self.items if it.spot().how == "lead"]


def said(it):
    """An item's words, the wording it got, on one line."""
    return " ".join(it.forms[it.spot().form].split())


def shape(it):
    """Where an item stands: a disc for a pin, a box for a text with its pill."""
    s = it.spot()
    if it.radius:
        return Point(s.x, s.y).buffer(it.radius)
    return it._box[it.at]


@contextlib.contextmanager
def watching(files=True):
    """The pictures saved inside the block, a list of Picture. files=False: painted and checked, but no file is written (a fifth faster)."""
    out, paint, draw_card, save = [], markup.paint, markup.draw_card, matplotlib.figure.Figure.savefig

    class Plan(marks.Plan):
        def __init__(self, cv, *a, **k):
            super().__init__(cv, *a, **k)
            cv.plan = self

    def painting(fig, cv, *a, **k):
        ax = paint(fig, cv, *a, **k)
        fig._drawings = getattr(fig, "_drawings", []) + [(ax, cv)]
        return ax

    def card(fig, ops, *a, **k):
        fig._cards = getattr(fig, "_cards", []) + [ops]
        return draw_card(fig, ops, *a, **k)

    def saving(self, path, *a, **k):
        done = save(self, path, *a, **k) if files else None
        out.append(Picture(self, path))
        return done
    with mock.patch.object(markup, "Plan", Plan), mock.patch.object(markup, "paint", painting), mock.patch.object(markup, "draw_card", card), \
            mock.patch.object(matplotlib.figure.Figure, "savefig", saving):
        yield out


def sheet(res, folder, name="m.png", files=True):
    """The markup sheet of a drawing."""
    os.makedirs(str(folder), exist_ok=True)
    with watching(files) as seen:
        markup.markup_sheet(res, os.path.join(str(folder), name))
    return seen[-1]


def email(res, folder, files=True, **kw):
    """(what email_pictures returns, its pictures in that order): the area's big photo, then the zoomed ones in `focus`."""
    with watching(files) as seen:
        out = markup.email_pictures(res, str(folder), **kw)
    last = {p.name: p for p in seen}
    return out, [last[os.path.basename(e["png"])] for e in out]


# ---------------------------------------------------------------------------- the checks, on the check's own result
def place(plan, f):
    """What a finding is about, measured on the drawing: the ring round its corner, the edge whose middle it is at (the dashes of a
    missing wall line with it), the cut-out it lies in, else every line through or near its place, else the piece it lies in. With its place in
    another finding's ring, that ring too: the pin stands right outside it, so that the ring stays in sight (Task 83)."""
    at = Point(f.at)
    ring = next((Point(c).buffer(r).exterior for q, c, r, _ in plan.rings if math.dist(q, f.at) < 1e-6), None)
    if ring is not None:
        return ring
    round_it = [Point(c).buffer(r) for _, c, r, _ in plan.rings if math.dist(c, f.at) < r]
    if round_it:
        return shapely.union_all([own_place(plan, f, at), *round_it])
    return own_place(plan, f, at)


def own_place(plan, f, at):
    side = next((sd for p in plan.pieces for sd in p.sides if math.dist(sd.middle, f.at) < 1e-6), None)
    if side is not None:
        return side.line
    cut = next((lp["poly"] for p in plan.pieces for lp in p.inner_loops if lp["poly"].contains(at)), None)
    if cut is not None:
        return cut
    lines = [LineString(s.points(0.1)) for s in plan.data["segs"] if s.kind != "CIRCLE" and s.layer not in tc.ANNOTATION_LAYERS]
    lines += [LineString([g["seg"].p0, g["seg"].p1]) for g in plan.data.get("gaps", [])] + [LineString(o["ends"]) for o in plan.data.get("opens", [])]
    lines += [LineString(a) for r in plan.res.get("ranges", []) for a in r["arrows"] if f.rule == "R7"]
    near = [ln for ln in lines if ln.distance(at) < (6 if f.rule == "R7" else 0.05)]
    return shapely.union_all(near) if near else next((p.poly for p in plan.pieces if p.poly.contains(at)), at)


def untouched_pins(pic):
    """The pins that do not touch the line, the ring or the cut-out they are about: [(label, the finding's title, how far in points)]. A
    finding with no line of its own (a whole piece) has its pin in or right at it."""
    out = []
    for _, cv in pic.drawings:
        plan = cv.plan
        found = dict(plan.marked)
        for it in (it for it in cv.items if it.radius and it.at is not None):
            f = found[it.tag[1]]
            far, asks, dash = shape(it).distance(place(plan, f)) * cv.ppu, (f.email or {}).get("asks"), marks.DASH_PT * cv.k
            free = dash if asks == "gap" else marks.CLEAR_PT if asks in ("outlets", "outlet end") else 0       # on the dashes, a few points outside; beside
            if asks == "outlet end" and any(ln.distance(Point(f.at)) * cv.ppu < 2 * dash for ln in plan.dashes.values()):      # an outlet or past the end of
                free += dash                                                                                   # its splash, whose lines stay in sight (Task 86)
            if far > 0.75 + free:
                out.append((it.forms[0], f.title, round(far, 1)))
    return out


def walls(pic):
    """What a picture shows at each wall: [(its gap in the drawing's result, the number written there or None, whether it is dashed, whether
    it is a step under 6" with a longer wall of its piece beside it)]. The drawing's: a photo of one with empty bands has a shortened copy."""
    out = []
    for _, cv in pic.drawings:
        plan = cv.plan
        if plan.window is not None:                              # a zoomed photo shows a part
            continue
        said_at, gaps = {id(it.tag[1]): said(it) for it in cv.items if it.at is not None and it.tag and it.tag[0] == "gap"}, plan.res.get("gaps", [])
        every = [one for g in gaps if not g.get("step") for one in g.get("parts") or [g]]
        out += [(g, said_at.get(id(g["side"])), id(g["side"]) in plan.dashes,
                 g["length"] < 5.97 and any(o["piece"] is g["piece"] and o["length"] >= 5.97 for o in gaps)) for g in every]
    return out


def stray_radii(pic):
    """The radius notes without a line that read as another corner's: a cut-out's that is not in its opening or on its piece, and any whose
    straight way to its corner leads over the stone, or off it for one that stands on it."""
    out = []
    for _, cv in pic.drawings:
        spots = marks.radius_spots(cv.plan.res)
        for it in (it for it in cv.items if it.at is not None and it.kind == "radius" and it.spot().how != "lead"):
            box, cut = shape(it), it.tag[0] == "inside"
            at, p = min(((Point(at), p) for at, _, words, p, hole in spots if words == said(it) and hole == cut), key=lambda x: box.distance(x[0]))
            stone = p.poly.difference(shapely.union_all(cv.plan.holes[id(p)]))
            way, on = shapely.shortest_line(at, box), stone.intersects(box)
            over = way.intersection(stone.buffer(0.06 if on else -0.06)).length
            if on and not stone.contains(box) or cut and not p.poly.contains(box) or (way.length - over if on else over) > 0.1:
                out.append(said(it))
    return out


def rings_over_cuts(pic):
    """The rings that run over a cut-out they are not about: [how far over its line, in points]. One nearer than the smallest ring (marks.RING_MIN) is left out:
    no ring can stay off it."""
    out = []
    for _, cv in pic.drawings:
        own = {key: [Point(q) for q, *_, k in cv.plan.rings if k == key] for *_, key in cv.plan.rings}
        for c, r, key in {(c, r, key) for _, c, r, key in cv.plan.rings}:
            for hole in cv.plan.every_hole():
                far = hole.distance(Point(c))
                if marks.RING_MIN < far * cv.ppu < r * cv.ppu and all(hole.exterior.distance(q) > 0.1 for q in own[key]):
                    out.append(round((r - far) * cv.ppu, 1))
    return out


def bare_gaps(words):
    """Where a text says "gap" without "installation" before it. Two other things keep the word: a straight cut that leaves a gap (R2) and a
    gap in an outline (R0)."""
    return [m.group(0) for m in re.finditer(r"(?:\S+ ){0,4}\bgaps?\b", words, re.I)
            if not re.search(r"installation gaps?$|\bleaves (?:an? )?(?:about )?\S*(?: \S+)? ?gaps?$|\boutline\b.*gaps?$", m.group(0), re.I)]


def piece_sizes(words, pieces=()):
    """The sizes of pieces a text has: '102 1/2" top', '34" × 25" splash'. A splash's or a miter's height is no size when it is 2" to 6":
    '4" splash', '2 15/16" miter'."""
    found = [m.group(0) for m in SIZED.finditer(words)] + [label for label in pieces if label in words]
    fine = re.compile(rf"(?:[2-5]|1 (?:7/8|15/16)|[2-5] \d+/\d+|6(?: 1/(?:8|16))?)\" (?:splash|miter)", re.I)
    return [t for t in found if not fine.fullmatch(t)]


def not_our_words(words):
    """Words the shop does not use (Task 81; 2026-12-24: "dont call it apron. Just Miter"), nor their British spelling."""
    return re.findall(r"\baprons?\b|\bmitr(?:e|es|ed|ing)\b", words, re.I)


def written(mid):
    """An installation gap as every picture and row writes it: to the nearest 1/32", orange with "!" when it is not 1/16" to 1/8"."""
    n = round(mid * 32)
    if mid < 1 / 32:
        return "none !"
    return tc.inch(n / 32, 32) + ("" if 2 <= n <= 4 else " !")


def problems(res, pic):
    """What is wrong with one picture of a drawing, in words; [] when it is as it must be (the shop, 2026-12-23: "I see 2 lines are
    intersecting - I dont like it"; "we dont need to write all dimensions like length and width of each piece"; "installation gap"):
    no line of the check's across another one, a pin or a cut-out, and no ring over a cut-out it is not about; no text on a line, on another text or
    off the picture; no line of the drawing cut off; every pin on what it is about, with no line to it, numbered from 1 with no hole and, on the
    sheet, in the card with the same colour; every radius note at its own corner; every wall with its number or its dashes; no size of a piece but a
    splash's height; "installation gap", never just "gap", and no "apron"; no text left out that the picture cannot do without (canvas.MUST); on a
    photo of the email no text under LEAST_PX where the email is 1000 px wide, but a farmhouse sink's words inside its notch (NOTCH_PX) and a
    cut-out's radius in it (CUT_PX)."""
    out = [": ".join(x) for x in pic.faults]
    out += [f"pin {label} is {far} pt off: {title}" for label, title, far in untouched_pins(pic)]
    out += [f"pin {label} has a line" for label, it in pic.pins.items() if it.spot().wire is not None]
    out += [f"{words} reads as another corner's" for words in stray_radii(pic)]
    out += [f"a ring runs {far} pt over a cut-out it is not about" for far in rings_over_cuts(pic)]
    out += [f"no room for: {it.forms[0]}" for _, cv in pic.drawings for it in cv.left if it.worth >= canvas.MUST]
    out += [f"not the shop's word: {text}" for text, _ in pic.px if not_our_words(text)]
    if pic.drawings and pic.card:
        shown, carded = {(label, it.pill) for label, it in pic.pins.items()}, set(pic.card_pins)
        if shown != carded:
            out.append(f"on the drawing or on its card only: {sorted(shown ^ carded)}")
    if pic.drawings and pic.drawings[0][1].plan.window is None:                          # not a zoomed photo, which shows one finding
        nums = sorted(int(re.sub(r"\D", "", label)) for label in pic.pins)
        if nums != list(range(1, len(nums) + 1)) and len(nums) == len(pic.drawings[0][1].plan.marked):      # else: "no room for", above
            out.append(f"the numbers have a hole: {nums}")
        if len({re.sub(r"\d", "", label) for label in pic.pins}) > 1:
            out.append(f"more than one letter: {sorted(pic.pins)}")
        if pic.cut:
            out.append(f"{pic.cut} lines cut off")
    if not pic.card:
        notched = {it.forms[it.spot().form] for it in pic.tagged("farm") if it.spot().how != "front"}
        inside = {said(it) for it in pic.tagged("inside") if it.kind == "radius"}
        out += [f"only {px} px where the email is 1000 px wide: {words}" for words, px in pic.px
                if px < (NOTCH_PX if words in notched else CUT_PX if words in inside else LEAST_PX)]
    labels, name = [p.label for p in res["pieces"]], res["job"].get("name") or "-"
    every = [*pic.texts, pic.notes, *pic.key]                    # but the job's own name, whatever it says
    for words in {t.replace("\u00a0", " ").replace(name, "").replace(markup.area_of(res), "") for t in every}:
        out += [f"says '{g}'" for g in bare_gaps(words)] + [f"the size of a piece: {t}" for t in piece_sizes(words, labels)]
    for g, number, dashed, step in walls(pic):
        if g["cover"] == 0 and not dashed and not step:
            out.append(f"no dashes at the {g['side'].name}, {g['length']:.1f} in")
        if g.get("gap") and number is None and not (written(g["gap"][1])[-1] != "!" and step):
            out.append(f"no number at the {g['side'].name}, {g['length']:.1f} in")
        if number is not None and number != written(g["gap"][1]):
            out.append(f"{number} at the {g['side'].name}, measured {g['gap'][1]:.3f}")
    return out


def row_problems(res, pics):
    """Where the email's rows and its pictures say different things. Installation gap: every size in a row is on its own wall, and every
    size on a wall is in the row. An overhang that is fine: as the row writes it, it is on a picture."""
    every = email_rows.drawing_rows(tc.to_dict(res), 1, {})
    shown = {re.sub(" (?:seating|overhang)$", "", words) for pic in pics for words in [*map(said, pic.tagged("overhang")), *pic.left]}
    out = [f"{r['row']} {v} is on no picture" for r in every if r["row"] in ("Front overhang", "Exposed end") and r["mark"] == "ok"
           for v in r["value"].split(", ") if v not in shown]
    rows = [r for r in every if r["row"] == "Installation gap"]
    fine, off, seen = set(), {}, 0
    for pic in pics:
        for g, number, *_ in walls(pic):
            if number and number.endswith(" !"):
                off[g["side"].middle] = number
            elif number:
                fine.add(number)
    found = dict(next((cv.plan.marked for pic in pics for _, cv in pic.drawings), ()))      # as the picture has them: where its drawing has them
    listed = {s for r in rows if r["mark"] == "ok" for s in re.findall(SIZE, r["value"])}
    if listed != fine and not (fine < listed and any(g.get("fine") and g["length"] < 5.97 for g in res["gaps"])):
        out.append(f"the row says {sorted(listed)}, the walls {sorted(fine)}")
    for r in rows:
        for f in [found[i] for i in r.get("ids", []) if i in found]:
            if f.email.get("asks") == "gap":
                continue
            seen += 1
            number = off.get(f.at)
            if number is None or f"**{number.removesuffix(' !')}**" not in r["note"]:
                out.append(f"the row says {r['note']}, the wall {number}")
    if seen != len(off):
        out.append(f"{len(off)} walls have a size with !, {seen} are in the rows")
    return out
