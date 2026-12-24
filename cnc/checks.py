"""The checks: what the CNC check looks for in a program, its layout and the order of its cuts.

Levels as in the template checker: CRITICAL, WARNING, CHECK, NOTE, INFO. Every finding is a measurement made by code;
it carries its rule, its level, the piece and the step it is about, its numbers, and `at`: the point on the layout it
is about.

  P1-P8   the program alone
  C1-C6   the program against the layout
  S1-S7   the order of the cuts
  A2-A8   the shop's own list (A5 is C1)
  T1-T3, A1, A6, A9   the checks that need the templater's drawing: cnc/template_checks.py (A9 without one: cnc/corners.py)

docs/CNC-RULEBOOK.md has each rule in words, with the shop's reasons and figures.
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field

import numpy as np
import shapely
import shapely.ops
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union

from cnc import limits, mpf
from cnc.sequence import band, kerf, rect, unit, zones
from cnc.words import PROGRAMMER, TEMPLATER, against, both, cap, clean, dec, inch, just_miter, listing, plural, point, poss, size, steps_words

LEVELS = ("CRITICAL", "WARNING", "CHECK", "NOTE", "INFO")
# two words for each rule, for a short message
TOPICS = {"P1": "Thickness", "P2": "Post", "P3": "Program end", "P4": "Blade depth", "P5": "Rapid move", "P6": "Waterjet on and off",
          "P7": "Feeds", "P8": "Unknown lines", "C1": "Blade slot", "C2": "Waterjet start", "C3": "Waterjet side",
          "C5": "Outside the slab", "C6": "Blade line", "S1": "Order", "S2": "Waterjet start", "S3": "Order", "S5": "Order",
          "S6": "Not cut free", "S7": "No cuts", "A2": "Waterjet start", "A3": "Pieces too close", "A4": "Left-over", "P9": "Blade", "A12": "Miters",
          "A7": "Open line", "A8": "Slab edge", "LAYOUT": "Layout", "T1": "Template", "T2": "Flipped piece", "T3": "Area", "T4": "Template",
          "A1": "Sink", "A6": "Tall splash", "A9": "Corner radius", "A10": "Cut-outs", "A11": "Stone gone",
          "A13": "Left for later", "M1": "Sink", "M2": "Faucet holes"}
KIND_TOPICS = {("S6", "strip"): "Strip left",       # Task 64: a rule's finding of its own kind (numbers["kind"]), its own words
               ("S6", "long"): "Miter end", ("S6", "switch"): "Switch", ("A12", "marked"): "Miter marks",        # Task 65
               ("S6", "seam"): "Seam",                                                                             # Task 70
               ("A2", "way out"): "Waterjet end",                                                                   # Task 73
               ("A12", "thickness"): "Stone thickness"}                                                            # Task 74


@dataclass
class Finding:
    rule: str
    level: str
    title: str                   # one plain sentence, lengths as fractions
    lines: list = field(default_factory=list)            # the details, with the exact numbers
    piece: str = ""              # the letters of what it is about: "A", "A1", "C, D"; "" for the program as a whole
    step: int | None = None
    numbers: dict = field(default_factory=dict)
    at: tuple | None = None
    id: str = ""                 # F1, F2 ...: given when the report is put in order
    advice: str = ""             # what to do, in one sentence, for the chat (C1: where the blade should stop); not in the report

    @property
    def topic(self) -> str:
        return KIND_TOPICS.get((self.rule, (self.numbers or {}).get("kind"))) or TOPICS.get(self.rule, self.rule)


FREE = "from another slab"        # Task 74: the class of an outline not cut here whose piece comes from another slab (`later`)


@dataclass
class Job:
    prog: object                 # mpf.Program
    lay: object                  # layout.Layout, or None: no layout with the program's name
    st: object                   # sequence.Study
    machine: object
    thickness: float
    store: object = None         # template.Store: the stored templates, or None when none were given to the check
    so_far: list = field(default_factory=list)           # what has been cut so far: the records of earlier programs
    named: str | None = None     # the customer whose name the caller found in the program's file name (T4)
    record: dict | None = None   # this program's own record (areas.record), made by the checks
    blade: dict | None = None    # the blade the checks use, and where it was read (Task 53: the CAM's .asd, or the usual numbers)
    areas: list = field(default_factory=list)            # where each area of this program stands (areas.stand)
    jobs: list = field(default_factory=list)             # Task 58: what it means for the templater's whole email (areas.job_block)
    sinks: list = field(default_factory=list)            # A1: what was measured at each sink, for the picture
    corner_marks: list = field(default_factory=list)     # A9: each corner that needs a radius, for the picture
    known: dict | None = None    # Task 71: what the caller knows of the job of a program with no template (cnc/known.py); None: not given
    pauses: list = field(default_factory=list)           # Task 73: what the operator does at each pause of the program (pause_lines)
    what: dict = field(default_factory=lambda: dict(lines=[], line=None))        # ... and what the pieces are (cnc/joints.py)
    _cache: dict = field(default_factory=dict)

    def stone(self, shrink: float = 0.0):
        """The pieces this program cuts, as stone: their outlines without their cut-outs, `shrink` smaller."""
        key = ("stone", shrink)
        if key not in self._cache:
            solids = [r.outline.solid for r in self.st.pieces]
            g = unary_union(solids) if solids else Polygon()
            self._cache[key] = g.buffer(-shrink) if shrink else g
        return self._cache[key]

    def not_cut(self):
        """Shapes that are in the layout and not cut by this program."""
        return self.st.no_cuts + self.st.layout_only

    def kept(self):
        """The stone of these that must stay whole: not one whose piece comes from another slab (Task 74), its place is free."""
        return [r for r in self.not_cut() if (getattr(r, "later", None) or {}).get("cls") != FREE]

    @property
    def unknown_note(self) -> str:
        return (" The program has lines the reader does not know (P8), which may be why." if self.prog.unknown else "")


def name(r, cap: bool = False) -> str:
    """'piece A (91 9/16" × 22 7/16")', 'cut-out A1 (17" × 12 1/2")', 'the 62" × 23" outline'."""
    if r.label:
        txt = f"{'cut-out' if r.kind == 'cut-out' else 'piece'} {r.label} ({size(*r.outline.own)})"
    else:
        txt = f"the {size(*r.outline.own)} outline"
    return txt[0].upper() + txt[1:] if cap else txt


def _mid(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def _at(g):
    """A point of a shape for `at`."""
    if g is None or g.is_empty:
        return None
    q = g.representative_point()
    return (q.x, q.y)


# ---------------------------------------------------------------------------------------------------------------------
# P: the program alone
# ---------------------------------------------------------------------------------------------------------------------
def program(job) -> list:
    F = []
    p, m, t, st = job.prog, job.machine, job.thickness, job.st
    # P1: the thickness
    if p.thickness is None:
        F.append(Finding("P1", "WARNING", "The program does not give the thickness: it has no SJ1_THICKNESS line.",
                         [f"The checks below take {inch(t)}, the usual thickness."], numbers=dict(taken=t)))
    given = sorted(set(p.thicknesses) | {s.op.thickness for s in st.steps if s.kind == "miter" and s.op.thickness is not None})
    if len(given) > 1:
        lines = [f"SJ1_THICKNESS: {listing(dec(v) for v in dict.fromkeys(p.thicknesses))}."] if p.thicknesses else []
        lines += [f"Step {s.n} (miter cut, line {s.op.line}): {dec(s.op.thickness)}." for s in st.steps
                  if s.kind == "miter" and s.op.thickness is not None and s.op.thickness != p.thickness]
        F.append(Finding("P1", "WARNING", f"The program gives more than one thickness: {listing(dec(v) for v in given)}.", lines,
                         numbers=dict(thicknesses=given)))
    # P2: how it was posted
    got = (("the post", p.post, m.post), ("the post's version", p.header.get("Park Industries Post Version"), m.post_version),
           ("the toolbar's version", p.header.get("PI TOOLBARS VERSION"), m.toolbar_version),
           ("the CAM's version", p.header.get("ACAM VERSION"), m.cam_version))
    odd = [f"{what}: {clean(have, 40) if have else 'not given'} (the samples: {usual})" for what, have, usual in got if (have or "").strip() != usual]
    if odd:
        F.append(Finding("P2", "NOTE", "The program was not posted the way the sample programs were: " + "; ".join(odd) + ".",
                         ["The checks were set up on programs from that post. A new version can write a program differently."]))
    # P3: the end
    if tuple(p.tail) != mpf.END:
        F.append(Finding("P3", "WARNING", "The program does not end with pump stop, park and M30.",
                         ["Its last lines: " + (" / ".join(clean(x, 40) for x in p.tail) or "none") + "."]))
    # P4: the blade's depth
    for s in st.steps:
        if not s.is_blade:
            continue
        zs = [z for z in ([s.op.depth] if s.kind == "miter" else s.op.depths) if z is not None and abs(z - m.blade_depth) > 1e-6]
        if zs:
            F.append(Finding("P4", "WARNING", f"Step {s.n}: the blade cuts at Z{dec(zs[0])}, not Z{dec(m.blade_depth)}.",
                             [f"Line {s.op.line}. The blade's lowest point is meant to be {inch(-m.blade_depth)} below the slab."],
                             piece=", ".join(s.labels), step=s.n, numbers=dict(depth=zs[0], usual=m.blade_depth), at=_mid(s.start, s.end)))
    # P5: a sideways rapid with the head low
    low = t + m.rapid_clear
    for line, a, b in p.rapids:
        zs = [z for z in (a[2], b[2]) if z is not None]
        if math.dist(a[:2], b[:2]) > 1e-6 and zs and min(zs) < low - 1e-9:
            F.append(Finding("P5", "CRITICAL",
                             f"Line {line}: the head moves sideways at rapid with Z{dec(min(zs))}: lower than the slab top plus {inch(m.rapid_clear)}.",
                             [f"From {point(a)} to {point(b)}, {both(math.dist(a[:2], b[:2]))}. The slab top is at Z{dec(t)}; "
                              f"a sideways rapid below Z{dec(low)} can hit the stone."],
                             numbers=dict(z=min(zs), safe=low, line=line), at=_mid(a, b)))
    # P6: the jet on and off
    for kind, line, more in p.jet_problems:
        if kind == "no off":
            F.append(Finding("P6", "CRITICAL", f"The waterjet is switched on at line {line} and not switched off before line {more}.",
                             ["A jet ON has no OFF of its own: the jet stays on through the move that follows."], numbers=dict(line=line)))
        else:
            F.append(Finding("P6", "CRITICAL",
                             f"Lines {more[0]} to {more[-1]} move at cutting feed with the waterjet off: a jet ON is missing before the OFF at line {line}.",
                             ["The head would trace the cut without cutting it."], numbers=dict(line=line, first=more[0], last=more[-1])))
    # P7: feeds and speed
    odd = []
    for s in st.steps:
        if s.kind == "blade":
            if s.op.feed is not None and s.op.feed != m.feed_blade:
                odd.append(f"step {s.n}: blade feed {dec(s.op.feed)} (usual {dec(m.feed_blade)})")
            if s.op.plunge_feed is not None and s.op.plunge_feed != m.feed_plunge:
                odd.append(f"step {s.n}: plunge feed {dec(s.op.plunge_feed)} (usual {dec(m.feed_plunge)})")
        elif s.kind == "miter":
            if s.op.feed != m.feed_miter:
                odd.append(f"step {s.n}: miter feed {dec(s.op.feed)} (usual {dec(m.feed_miter)})")
            if s.op.plunge_feed != m.feed_plunge:
                odd.append(f"step {s.n}: plunge feed {dec(s.op.plunge_feed)} (usual {dec(m.feed_plunge)})")
        elif s.kind == "jet":
            feeds = sorted({mv.feed for mv in s.op.moves if mv.feed is not None and mv.feed != m.feed_jet})
            if feeds:
                odd.append(f"step {s.n}: waterjet feed {listing(dec(f) for f in feeds)} (usual {dec(m.feed_jet)})")
    odd += [f"spindle speed {dec(v)} (usual {dec(m.spindle_rpm)})" for v in dict.fromkeys(p.rpm) if v != m.spindle_rpm]
    if odd:
        F.append(Finding("P7", "NOTE", f"{plural(len(odd), 'feed or speed is', 'feeds or speeds are')} not the usual: {odd[0]}"
                         + (f", and {len(odd) - 1} more." if len(odd) > 1 else "."), [x[0].upper() + x[1:] + "." for x in odd[1:13]]
                         + ([f"... and {len(odd) - 13} more."] if len(odd) > 13 else []) + ["The shop has set no limits for feeds."]))
    # P8: lines the reader does not know
    if p.unknown:
        show = [f"Line {n}: {clean(raw, 70)} ({why})." for n, raw, why in p.unknown[:12]]
        F.append(Finding("P8", "NOTE", f"The reader does not know {plural(len(p.unknown), 'line')} of the program: "
                         f"line {listing(n for n, _, _ in p.unknown[:6])}" + (" and more." if len(p.unknown) > 6 else "."),
                         show + ([f"... and {len(p.unknown) - 12} more."] if len(p.unknown) > 12 else [])
                         + ["Nothing in these lines was acted on: the checks do not know what they do."],
                         numbers=dict(lines=[n for n, _, _ in p.unknown])))
    if p.empty_plunges:
        F.append(Finding("P8", "NOTE", f"The blade goes down on line {listing(p.empty_plunges[:6])} and comes straight back up: no cut follows.",
                         ["A plunge with no cut after it. A cut may be missing."], numbers=dict(lines=list(p.empty_plunges))))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# C: the program against the layout
# ---------------------------------------------------------------------------------------------------------------------
def _extent(g, u):
    """How long a shape is along the direction u."""
    xs = [x * u[0] + y * u[1] for x, y in _coords(g)]
    return max(xs) - min(xs) if xs else 0.0


def _coords(g):
    if g.is_empty:
        return []
    if hasattr(g, "geoms"):
        return [c for part in g.geoms for c in _coords(part)]
    if hasattr(g, "exterior"):
        return list(g.exterior.coords)
    return list(g.coords)


def _to_piece(s, hit, past) -> float | None:
    """C1, for the picture (Task 44): from where the program stops (or starts) the blade to the part of the piece its
    slot runs into, along the cut. None when the cut itself runs in the piece or both ends do."""
    if past not in ("end", "start") or s.dir is None:
        return None
    u = s.dir
    pts = _coords(hit)
    if not pts:
        return None
    if past == "end":
        d = min((p[0] - s.end[0]) * u[0] + (p[1] - s.end[1]) * u[1] for p in pts)
    else:
        d = min((s.start[0] - p[0]) * u[0] + (s.start[1] - p[1]) * u[1] for p in pts)
    return max(0.0, d)


# ---------------------------------------------------------------------------------------------------------------------
# stone already cut from this slab (Task 49)
# ---------------------------------------------------------------------------------------------------------------------
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _day(sent) -> str:
    """'Dec 10' from '2026-12-10 13:45:52'; '' when there is no time."""
    m = __import__("re").match(r"\d{4}-(\d\d)-(\d\d)", str(sent or ""))
    return f"{MONTHS[int(m.group(1)) - 1]} {int(m.group(2))}" if m and 1 <= int(m.group(1)) <= 12 else ""


def gone_when(g) -> str:
    """' on Dec 10 ("Job A slab")': when and in which program that stone was cut."""
    day = _day(g["sent"])
    return (f" on {day}" if day else "") + f" (\"{clean(g['program'], 80)}\")"


def gone_words(g) -> str:
    """'where the 25 3/8" × 34 3/8" piece was cut on Dec 10 ("Job A slab")'."""
    return f"where the {g['size']} piece was cut{gone_when(g)}"


def earlier(job) -> list:
    """The records of the programs sent before this one (`areas.before`), each as its slab lies on the table now. All that asks what an
    earlier program cut or left reads them here. Task 78 (2026-12-23: a left-over lay the other way round, and the seven pieces cut from it
    two days before were taken for stone still to cut: three false CRITICALs): the slab can have been turned by 180 degrees since. So the
    layout is also looked at turned about the slab's middle, the whole of it, never a single piece. That counts when the slab has the same
    size, GONE_TURNED or more of the outlines this program does not cut lie on pieces that one program cut, and more of them than when it is
    not turned; else the record stays as it is, and a slot into such stone a CRITICAL. A program that cut one piece alone never shows it."""
    if "earlier" not in job._cache:
        from cnc import areas
        slab = job.lay.slab_box() if job.lay is not None else None
        out, turned = [], []

        def lie_on(rec) -> list:
            cut = [o for o in rec.get("outlines") or [] if o.get("bbox")]
            return [r for r in job.not_cut() if any(_same_outline(r.poly, o) for o in cut)]
        for rec in areas.before(job.so_far, dict(program=job.prog.name, sent=job.prog.sent)):
            other = areas.turned_slab(rec, slab)
            fit = lie_on(other) if other is not None else []
            if len(fit) >= limits.GONE_TURNED and len(fit) > (as_is := len(lie_on(rec))):
                turned.append((other, fit, as_is))
                rec = other
            out.append(rec)
        job._cache["earlier"], job._cache["turned"] = out, turned
    return job._cache["earlier"]


def gone(job) -> list:
    """Stone already cut from this slab: each outline of this layout that this program does not cut, and that an earlier
    program (sent before this one) had at the same place and cut: its box within GONE_SAME and its area within
    GONE_AREA (or, from a record of the older kind, its centre within GONE_AT and its size). Sets `r.gone` on it:
    dict(program, sent, label, size). Returns [(record, its outlines as polygons)] of the earlier programs that are
    proved to be on this slab (one of their outlines is one of this layout's), for A11. A layout moved as a whole
    matches nothing; one turned with its slab does (`earlier`)."""
    if "gone" in job._cache:
        return job._cache["gone"]
    out, mine = [], job.not_cut()
    for rec in earlier(job):
        cut = [o for o in rec.get("outlines") or [] if o.get("bbox")]
        hit = False
        for r in mine:
            if getattr(r, "gone", None):
                continue
            a = r.poly.area
            same = next((o for o in cut if _same_outline(r.poly, o)), None)
            if same is None:                             # a record of the older kind: its pieces' centres and sizes
                c = r.poly.centroid
                same = next((e for e in rec.get("pieces") or [] if e.get("cut") and e.get("at")
                             and math.dist(e["at"], (c.x, c.y)) <= limits.GONE_AT and _key_area(e.get("key"), a)), None)
            if same is not None:
                r.gone = dict(program=rec.get("program"), sent=rec.get("sent"), label=same.get("label"), size=size(*r.outline.own))
                hit = True
        if hit and cut:
            polys = []
            for o in cut:
                try:
                    g = Polygon(o["outline"]) if o.get("outline") else box(*o["bbox"])   # a rectangle is kept as its box
                    polys.append((o, g if g.is_valid else g.buffer(0)))
                except (ValueError, TypeError):
                    continue
            out.append((rec, polys))
    job._cache["gone"] = out
    return out


def _same_outline(poly, o) -> bool:
    """An outline of this layout is the one an earlier program cut: its box within GONE_SAME, its area within GONE_AREA."""
    b, a = poly.bounds, poly.area
    return (all(abs(x - y) <= limits.GONE_SAME for x, y in zip(b, o["bbox"]))
            and abs(a - float(o.get("area") or 0)) <= limits.GONE_AREA * max(a, 1.0))


def _key_area(key, area) -> bool:
    """A piece key of a record ("kind|area|long|short") whose area is this outline's, within 2%."""
    try:
        k = float(str(key).split("|")[1])
    except (IndexError, ValueError):
        return False
    return abs(k - area) <= 0.02 * max(area, 1.0)


def _sq_in(a: float) -> str:
    return f"{a:.0f}" if a >= 10 else f"{a:.1f}"


def a11(job) -> list:
    """A piece of this program over stone an earlier program on this slab already cut out (by more than the blade's
    width): CRITICAL (Task 49). A piece that covers nearly the same stone as a piece that program cut (GONE_AGAIN of the
    larger of the two) is that piece programmed again at the same place: taken, as T3 takes a program posted again, for
    one whose first cut was not made, and said in an INFO. And one INFO line when the slab lies the other way round than it
    did in that program (Task 78, `earlier`)."""
    F = []
    kerf = job.machine.blade_kerf
    found = gone(job)
    for rec, fit, as_is in job._cache.get("turned") or []:
        b, day, n = job.lay.slab.bounds, _day(rec.get("sent")), len(fit)
        F.append(Finding("A11", "INFO", f"The slab lies the other way round than in \"{clean(rec.get('program'), 80)}\", which cut these {n} pieces.",
                         [f"Turned by 180° about the middle of the {size(b[2] - b[0], b[3] - b[1])} slab, {n} outlines this program does not cut lie on "
                          "pieces that program cut" + (f" on {day}" if day else "") + f": {_sizes([size(*r.outline.own) for r in fit])}. Not turned, "
                          f"{plural(as_is, 'outline') if as_is else 'none'} would."],
                         numbers=dict(turned=n, not_turned=as_is, program=rec.get("program"), sent=rec.get("sent")),
                         at=((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)))
    for rec, polys in found:
        name = clean(rec.get("program"), 80)
        when = gone_when(dict(program=rec.get("program"), sent=rec.get("sent")))
        for r in job.st.pieces:
            for o, g in polys:
                if g.is_empty or not r.poly.intersects(g):
                    continue
                if r.poly.intersection(g.buffer(-kerf)).area <= 0.01:
                    continue                             # touching, or within a blade's width: the old cut's own slot
                over = r.poly.intersection(g)
                old = record_size(o)
                if over.area >= limits.GONE_AGAIN * max(r.poly.area, g.area):
                    F.append(Finding("A11", "INFO", f"Piece {r.label} is where a {old} piece was cut{when}: taken for the same piece "
                                     "programmed again, that one not cut.", piece=r.label,
                                     numbers=dict(over=over.area, program=rec.get("program"), sent=rec.get("sent")), at=_at(over)))
                    continue
                day = _day(rec.get("sent"))
                F.append(Finding("A11", "CRITICAL", f"Piece {r.label} lies over stone cut out" + (f" on {day}" if day else "")
                                 + f" in \"{name}\": {_sq_in(over.area)} sq in of it is missing.",
                                 [f"\"{name}\", sent {rec.get('sent') or 'at a time not known'}, cut a {old} piece (its {o.get('label') or '?'}) "
                                  "there; that program is on this slab: one of the outlines it cut is in this layout, not cut here."
                                  + (" The slab lies the other way round now." if rec.get("turned") else "")],
                                 piece=r.label, numbers=dict(missing=over.area, program=rec.get("program"), sent=rec.get("sent")),
                                 at=_at(over)))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# Task 54: the job's memory: what was cut, and what is still to cut (the shop, 2026-12-16: "I need agent to keep some
# kind of memory of what is cutted for the job what will be cutted"; "wherever the job is done in 2 parts (first counters
# and then backsplashes) then we cut it in 2 steps. First counters always, Then backsplashes."; "Regarding pieces that are
# not cut they were just a part of layout so no any notes at all should be given")
# ---------------------------------------------------------------------------------------------------------------------
def _own(r) -> tuple:
    """(how deep, how long) of an outline: its own size, its box turned with it when it lies a little off the slab's axes."""
    from cnc.template_checks import own_size
    w, h = own_size(r)
    return min(w, h), max(w, h)


def part_of(job, r) -> tuple:
    """Which part of a job an outline is: ('second', what) for a splash (a tall splash, a piece of the templater's splash
    template, a strip up to STRIP_WIDE deep), an apron or a waterfall (what his drawing hangs from a top at a purple edge, its template's
    name, or a piece this program miters as a waterfall or panel); ('first', what) for a counter (a top of his template, or COUNTER_DEEP
    deep or more); (None, '') when nothing tells."""
    m = getattr(r, "match", None)
    if getattr(r, "tall", False):
        return "second", "a tall splash"
    known = m is not None and not m.black
    if known:
        name, kind = str(m.template.name or "").lower(), str(getattr(m.piece, "kind", "") or "").lower()
        if "waterfall" in name or kind == "waterfall":
            return "second", "a waterfall by its template"
        if kind == "apron":
            return "second", "a miter by its template"
        if "splash" in kind or "splash" in name:
            return "second", "a splash by its template"
    deep, long_ = _own(r)
    mitered = bool(r.label) and any(job.st.steps[n - 1].kind == "miter" for n in getattr(r, "steps", []) or [])
    if mitered and deep >= limits.MITER_PANEL_MIN and long_ <= limits.MITER_PANEL_MAX:
        return "second", "a mitered waterfall or panel"
    if deep <= limits.STRIP_WIDE:
        return "second", f"a strip {inch(deep)} deep, a splash"
    if known and str(getattr(m.piece, "kind", "")) == "top":
        return "first", "a counter, a top of its template"
    if deep >= limits.COUNTER_DEEP:
        return "first", f"a counter {inch(deep)} deep"
    return None, ""


def _note_in(job, r) -> str | None:
    """The CNC programmer's note in an outline that leaves it for later ("BCK Later"), or None. Since Task 65 from his
    words as the layout reader tied them to this outline (`Outline.notes`: written in it, in a hole of it or in its notch)."""
    for s in getattr(r.outline, "notes", None) or []:
        if any(w in s.lower() for w in limits.LATER_WORDS):
            return clean(s, 60)
    return None


def from_slab(r) -> str | None:
    """Task 74 (the shop, 2026-12-22: "Yes, that stone is free"): the CNC programmer's note in an outline that says its piece is cut
    from another slab ("This splash from the blue slab", over two lines too), or None."""
    return next((clean(s, 60) for s in getattr(r.outline, "said", None) or [] if re.search(limits.OTHER_SLAB, s, re.I)), None)


MARK_WORDS = tuple(limits.MITER_MARKS) + ("seam",)      # his edge marks: never an outline's name


def marked(r) -> dict | None:
    """Task 65 (the shop, 2026-12-17, on a fireplace surround marked "Layout Only" that two slots ran along: "the left
    piece ... is not cut right now but will be programmed later. Agent should show it as warning but not critical and
    advise that there will be cuts which may affect piece to be cut later as we don't know exact measurments of that
    piece"): what the CNC programmer wrote in an outline this program does not cut that says it is not cut now: "Layout
    Only" ("For Layout Only"), or "Later" ("BCK Later": the planning side's reading), in any case. dict(words: his words
    as written; name: his other words in it, when there is one ("FPL Surround")); None when it is not marked so."""
    notes = [clean(s, 60) for s in getattr(r.outline, "notes", None) or []]
    low = [s.lower() for s in notes]
    words = next((s for s, w in zip(notes, low) if any(x in w for x in limits.LAYOUT_ONLY_WORDS)), None)
    if words is None:
        words = next((s for s, w in zip(notes, low) if any(x in w for x in limits.LATER_WORDS)), None)
    if words is None:
        return None
    rest = [s for s, w in zip(notes, low) if s != words and re.search(r"[a-z]{3}", w) and "--" not in w
            and not any(k.startswith(w) or k.endswith(w) for k in MARK_WORDS)]        # no mark, whole or cut short
    rest = list(dict.fromkeys(rest))
    return dict(words=words, name=rest[0] if len(rest) == 1 else None)


def marked_words(r) -> str:
    """'the 'Layout Only' outline (FPL Surround, 54" × 52 1/2")': an outline the CNC programmer marked as not cut now."""
    mk = getattr(r, "marked", None) or {}
    sz = (getattr(r, "later", None) or {}).get("size") or size(*r.outline.own)
    return f"the '{mk.get('words')}' outline ({(mk['name'] + ', ') if mk.get('name') else ''}{sz})"


def later(job) -> None:
    """What each outline of this layout that this program does not cut is (`r.later`): 'cut before' (an earlier program
    on this slab cut it: `gone`); 'still to cut' (a note of the CNC programmer's says later; an earlier program left it
    for later; the second part of the job while this program cuts the first; or nothing tells: the safe side); 'taken
    as cut before' (a counter, while this program cuts only the second part: "First counters always"; not proven, and
    the record says so); or 'from another slab' (FREE, Task 74: a note of his says so; nothing here has to stay whole for it)."""
    from cnc import areas
    st = job.st
    left = areas.still_to_cut(earlier(job))
    parts = [part_of(job, r)[0] for r in st.pieces]
    first = "first" in parts
    only_second = bool(parts) and all(p == "second" for p in parts)
    for r in st.no_cuts + st.layout_only:
        sz = size(*r.outline.own)
        if getattr(r, "gone", None):
            r.later = dict(cls="cut before", size=sz)
            continue
        words = from_slab(r)
        if words:
            r.later = dict(cls=FREE, how="note", note=words, size=sz, why=f"{PROGRAMMER} wrote \"{words}\" in it")
            continue
        r.marked = marked(r)                         # Task 65: "Layout Only" or "Later": a slot into it is a WARNING
        note = _note_in(job, r)
        if note:
            r.later = dict(cls="still to cut", how="note", note=note, size=sz, why=f"{PROGRAMMER} marked it \"{note}\"")
            continue
        o = next((o for o in left if _same_outline(r.poly, o)), None)
        if o is not None:
            r.later = dict(cls="still to cut", how="left before", size=sz, since=o.get("sent"),
                           why=f"left for later{gone_when(dict(program=o['from'], sent=o.get('sent')))}", **{"from": o["from"]},
                           **({"was": o["was"]} if o.get("was") else {}))          # its place in that program's layout (Task 78)
            continue
        part, what = part_of(job, r)
        if part == "second" and first:
            r.later = dict(cls="still to cut", how="second part", size=sz,
                           why=f"{what}, the second part of the job, while this program cuts the first")
        elif part == "first" and only_second:
            r.later = dict(cls="taken as cut before", how="first part", size=sz,
                           why=f"{what}, while this program cuts only the second part of the job: counters are cut first")
        else:
            r.later = dict(cls="still to cut", how="not known", size=sz, why="nothing on record says it was cut")


def later_words(r) -> str:
    """'the 56" × 16" piece left for the second part of the job' and the like: stone still to cut, for C1's title."""
    lt = getattr(r, "later", None) or {}
    sz = lt.get("size") or size(*r.outline.own)
    how = lt.get("how")
    if how == "note":
        return f"the {sz} piece {PROGRAMMER} marked \"{lt.get('note')}\""
    if how == "left before":
        return f"the {sz} piece left for later{gone_when(dict(program=lt.get('from'), sent=lt.get('since')))}"
    if how == "second part":
        return f"the {sz} piece left for the second part of the job"
    return f"the {sz} outline, still to cut as far as the record shows"


def _sizes(words: list) -> str:
    """'56" × 16", 12" × 40" twice, 32" × 4"'."""
    counts = {}
    for w in words:
        counts[w] = counts.get(w, 0) + 1
    return ", ".join(w + ("" if n == 1 else " twice" if n == 2 else f" {n} times") for w, n in counts.items())


def _left_size(o) -> str:
    return record_size(o)


def record_size(o: dict) -> str:
    """An outline of a record (areas.record) in words, by its own size (Task 56): worked out from its points when the
    record keeps them (a record made before Task 56 says its box in `size`), else the size the record says, else its
    box (a record keeps the box alone for a rectangle on the slab's axes: then the box is its size)."""
    from cnc import layout
    pts = o.get("outline")
    if pts and len(pts) >= 4:
        try:
            g = Polygon(pts)
            if g.is_valid and g.area > 0:
                return size(*layout.own_size(g, layout.own_turn(layout.poly_lines(g))))
        except (TypeError, ValueError):
            pass
    if o.get("size"):
        return o["size"]
    b = o["bbox"]
    return size(b[2] - b[0], b[3] - b[1])


def _left_poly(o):
    try:
        g = Polygon(o["outline"]) if o.get("outline") else box(*o["bbox"])
        return g if g.is_valid else g.buffer(0)
    except (ValueError, TypeError, KeyError):
        return None


def a13(job) -> list:
    """The stone earlier programs left for later (Task 54). A piece this program cuts that is such an outline (the same
    place, matched as A11 matches): one INFO line per program that left them, which the chat shows with a tick. Pieces cut
    from such stone as it was meant (each within it, LATER_WITHIN of its own area or more; or a piece of the second part
    of the job over stone left for the second part, the templater's tall splash to come cut where the programmer had
    laid its outline): an INFO line with a tick too, and the record keeps that stone as used. Any other piece over such
    stone: WARNING, was the plan changed? Only stone of a program shown to be on this slab: one of its outlines is one
    of this layout's, or the slab IDs are the same."""
    from cnc import areas
    st, F = job.st, []
    recs = earlier(job)
    left = areas.still_to_cut(recs)
    if not left:
        return F
    slab = getattr(job.lay, "slab_id", None)
    proven = {rec.get("program") for rec, _ in gone(job)} | {rec.get("program") for rec in recs if slab and rec.get("slab") == slab}
    done, matched, used = {}, set(), []
    for k, o in enumerate(left):
        r = next((r for r in st.pieces if _same_outline(r.poly, o)), None)
        if r is not None:
            done.setdefault((o["from"], o.get("sent")), []).append((o, r))
            if o.get("was"):
                used.append(o)           # Task 78: cut at another place than the one on record, with the slab the other way round
        here = [x for x in job.not_cut() if _same_outline(x.poly, o)]
        if r is not None or here:
            matched.add(k)
            proven.add(o["from"])
        if r is None and any((getattr(x, "later", None) or {}).get("cls") == FREE for x in here):
            used.append(o)               # Task 74: its piece comes from another slab now: nothing of it is left for later here
    users = {}
    kerf = job.machine.blade_kerf
    for k, o in enumerate(left):
        if k in matched or o["from"] not in proven:
            continue
        g = _left_poly(o)
        if g is None or g.is_empty:
            continue
        for r in st.pieces:
            if not r.poly.intersects(g) or r.poly.intersection(g.buffer(-kerf)).area <= 0.01:
                continue
            over = r.poly.intersection(g)
            meant = (over.area >= limits.LATER_WITHIN * r.poly.area
                     or (o.get("how") in ("second part", "note") and part_of(job, r)[0] == "second"))
            if meant:
                if not any(u is o for u in used):
                    used.append(o)
                users.setdefault((o["from"], o.get("sent")), []).append((o, r))
                continue
            F.append(Finding("A13", "WARNING", f"Piece {r.label} lies over the {_left_size(o)} piece left for later"
                             f"{gone_when(dict(program=o['from'], sent=o.get('sent')))}. Was the plan changed?",
                             [f"\"{clean(o['from'], 80)}\" left that outline uncut" + (f" ({just_miter(o['why'])})" if o.get("why") else "")
                              + f"; this program does not cut it, and piece {r.label} covers {_sq_in(over.area)} sq in of it."],
                             piece=r.label, numbers=dict(over=over.area, program=o["from"], sent=o.get("sent")), at=_at(over)))
    job._cache["used"] = [{**{k: o.get(k) for k in ("bbox", "area", "size", "from", "sent")}, "bbox": b}
                          for o in used for b in (o["bbox"], o.get("was")) if b]           # where it lies now, and where that program had it
    for (prog, sent), rows in users.items():
        labels = sorted(dict.fromkeys(r.label for _, r in rows), key=lambda x: (len(x), x))
        stones = list({id(o): o for o, _ in rows}.values())
        F.append(Finding("A13", "INFO", f"Cuts {listing(labels)} from the stone left for later{gone_when(dict(program=prog, sent=sent))}: "
                         f"{_sizes([_left_size(o) for o in stones])}.",
                         [f"Piece {r.label} lies on the {_left_size(o)} outline that \"{clean(prog, 80)}\" left uncut"
                          + (f" ({just_miter(o['why'])})" if o.get("why") else "") + ": the stone left for it, as laid out now." for o, r in rows],
                         piece=", ".join(labels), numbers=dict(ok=True, program=prog, sent=sent, pieces=labels, used=True)))
    for (prog, sent), rows in done.items():
        n = len(rows)
        F.append(Finding("A13", "INFO", f"Cuts {'the piece' if n == 1 else f'the {n} pieces'} left for later{gone_when(dict(program=prog, sent=sent))}: "
                         f"{_sizes([_left_size(o) for o, _ in rows])}.",
                         [f"{r.label}: the {_left_size(o)} outline that \"{clean(prog, 80)}\" left uncut"
                          + (f" ({just_miter(o['why'])})" if o.get("why") else "") + "." for o, r in rows],
                         piece=", ".join(r.label for _, r in rows), numbers=dict(ok=True, program=prog, sent=sent, pieces=[r.label for _, r in rows])))
    return F


def _blade_stop(reach_top: float) -> float:
    """How far before a piece the blade has to stop so that its slot on the top face ends short of the piece: the slot's
    reach, with SLOT_STOP_CLEAR to spare, rounded up to the next SLOT_STOP_STEP (a slot of 4 5/16": 4 1/2")."""
    return math.ceil((reach_top + limits.SLOT_STOP_CLEAR) / limits.SLOT_STOP_STEP - 1e-9) * limits.SLOT_STOP_STEP


LATER_TODO = ("It is not cut in this program and its real size is not known yet: when it is programmed, keep it clear of this slot, "
              "or move it.")


def _ring_side(poly, p) -> str:
    """The edge of an outline nearest a point, as the sheet shows it: 'left', 'top', 'lower right' ..."""
    c = list(poly.exterior.coords)
    pt = Point(p)
    a, b = min(zip(c, c[1:]), key=lambda e: LineString(e).distance(pt))
    u = unit(a, b)
    n = (-u[1], u[0])
    m = _mid(a, b)
    if poly.contains(Point(m[0] + n[0] * 0.01, m[1] + n[1] * 0.01)):
        n = (-n[0], -n[1])
    return _edge_side(n)


def _slot_reach(job, s, r, runs, g, hit, past) -> dict:
    """What a slot does to an outline, for the words and the picture (Task 65): how deep across the cut it lies in it
    (`deep`, on the outline as drawn), whether that is a graze along its edge (less than the slot's width: `graze`, with
    the edge's `side`), and how much of it the blade cuts right through past that end of the cut (`through`: the slot is
    through the stone only near the cut's ends). runs: the slot past the start and past the end; g: the outline as the
    check takes it (a little smaller, so that a slot along its edge does not count)."""
    u = s.dir or (1.0, 0.0)
    real = r.outline.solid if r.label else r.poly
    run = runs[0] if past == "start" else runs[1] if past == "end" else unary_union(runs)
    deep = _extent(run.intersection(real), (-u[1], u[0])) if past else _extent(hit, (-u[1], u[0]))
    graze = deep < 2 * s.half - 0.01
    c = hit.representative_point()
    cut = kerf(s.op, job.machine, job.thickness)
    part = cut.intersection(run).intersection(g) if cut is not None and past in ("start", "end") else Polygon()
    through = _extent(part, u) if part.area > limits.SLOT_INTO / 4 else 0.0
    return dict(deep=deep, graze=graze, side=_ring_side(r.poly, (c.x, c.y)), through=through,
                down=bool(s.op.plunged), up=bool(getattr(s.op, "lifted", False)))


def _slot_says(s, who: str, past: str | None, into: float, n: dict) -> str:
    """C1's sentence about a slot past an end of its cut (Task 65; the shop, 2026-12-17, on two cuts whose arrows point
    away from the piece their slots run into: "are you sure that blade is cutting towards blue piece?"): the blade goes
    straight down where the cut starts and comes straight up where it ends, and a round blade at full depth cuts the top
    of the stone its reach to both sides of that point, whichever way the cut then runs. '' when the cut itself runs in
    the piece."""
    if past is None:
        return ""
    top = inch(s.reach_top)
    if past == "start":
        head = (f"The blade goes straight down at the start of step {s.n}; its slot on top reaches {top} back from there, " if n["down"] else
                f"Step {s.n} starts at {point(s.start)}; its slot on top reaches {top} back past it, ")
    elif past == "end":
        head = (f"The blade comes straight up at the end of step {s.n}; its slot on top reaches {top} past that point, " if n["up"] else
                f"Step {s.n} runs to {point(s.end)}; its slot on top reaches {top} past it, ")
    else:
        head = (f"The blade goes straight down at the start of step {s.n} and comes straight up at its end; its slot on top reaches {top} "
                "past both, " if n["down"] and n["up"] else
                f"Step {s.n} runs from {point(s.start)} to {point(s.end)}; its slot on top reaches {top} past both ends, ")
    if n["graze"]:
        body = f"{inch(into)} along the {n['side']} edge of {who}, {'' if n['deep'] < 1 / 32 else 'up to '}{both(n['deep'])} into it"
    else:
        body = f"{inch(into)} into {who}"
        if past in ("start", "end") and n["through"] >= 1 / 32:
            body += f", its first {inch(min(n['through'], into))} cut right through"
    return head + body + "."


def _stop_advice(s, r, past: str | None, into: float, stop: float, n: dict | None = None) -> str:
    """C1 for the chat (Task 43, 2026-12-15; the sentence since Task 65): where the blade goes down or comes up, how far
    its slot reaches from there and into what, and what to do: where the blade should stop, or, for an outline the CNC
    programmer marked as not cut now, to keep it clear of the slot when it is programmed. Nothing when the cut itself runs
    in the piece (no stop helps there)."""
    if past is None:
        return ""
    mk = getattr(r, "marked", None) if not r.label else None
    who = f"piece {r.label}" if r.label else marked_words(r) if mk else f"the {size(*r.outline.own)} outline"
    short = r.label or "it"
    n = n or dict(down=False, up=False, graze=False, deep=0.0, through=0.0, side="")
    says = _slot_says(s, who, past, into, n)
    if mk:
        return f"{says} {LATER_TODO}"
    if past == "end":
        return f"{says} Stop the blade {inch(stop)} before {short} and finish with the waterjet."
    if past == "start":
        return f"{says} Start the blade {inch(stop)} away from {short} and finish that end with the waterjet."
    return f"{says} Keep both ends of the blade cut {inch(stop)} away from {short} and finish them with the waterjet."


def c1(job) -> list:
    """The blade's slot on the top face must not cut into any piece (the shop, 2026-12-12: "blade leave cuts (4 or
    5\"?) so this cut may touch next piece. This is very painful - we need to avoid that for sure."). Task 73: stone that
    is off the table since a pause of the program is not there to be cut into (`pause_lines` tells the operator)."""
    F, ahead, beside = [], [], []
    st = job.st
    solids = [(r, r.outline.solid) for r in st.pieces]
    shrunk = [(r, s.buffer(-limits.SLOT_SHRINK)) for r, s in solids]
    kept = [(r, r.poly.buffer(-limits.SLOT_SHRINK)) for r in job.kept()]
    for s in st.steps:
        body, runs = s.slot()
        if body is None:
            continue
        slot = unary_union([body] + runs)
        u = s.dir or (1.0, 0.0)
        off = st.place_by(s.n)
        for group, level in ((shrunk, "CRITICAL"), (kept, "WARNING")):
            for r, g in group:
                hit = slot.intersection(g)
                if hit.area <= limits.SLOT_INTO:
                    continue
                if off is not None:                      # Task 73: what the pause took off the table is not there any more
                    g = g.difference(off)
                    hit = slot.intersection(g)
                    if hit.area <= limits.SLOT_INTO:
                        continue
                if level == "WARNING" and getattr(r, "gone", None):          # that stone is already gone (Task 49)
                    F.append(Finding("C1", "INFO", f"Step {s.n}'s slot runs {inch(_extent(hit, u))} into {gone_words(r.gone)}: that stone is gone.",
                                     piece=r.label, step=s.n, numbers=dict(into=_extent(hit, u), gone=r.gone["program"]), at=_at(hit)))
                    continue
                lt = getattr(r, "later", None) or {}
                if level == "WARNING" and lt.get("cls") == "taken as cut before":    # Task 54: nothing in the message
                    F.append(Finding("C1", "INFO", f"Step {s.n}'s slot runs {inch(_extent(hit, u))} into the {lt['size']} outline taken as cut before: "
                                     f"{lt['why']}.", piece=r.label, step=s.n, numbers=dict(into=_extent(hit, u), later=lt["cls"]), at=_at(hit)))
                    continue
                into = {k: part.intersection(g).area > limits.SLOT_INTO for k, part in (("along", body), ("start", runs[0]), ("end", runs[1]))}
                parts = [words for k, words in (("along", "along the cut itself"), ("start", "past the start of the cut"),
                                                ("end", "past the end of the cut")) if into[k]]
                where = listing(parts) if parts else "along the cut"
                reach = _extent(hit, u)
                what = name(r) if r.label else f"{name(r)}, which this program does not cut"
                past = None if into["along"] else "both" if into["start"] and into["end"] else "end" if into["end"] else "start" if into["start"] else None
                stop = _blade_stop(s.reach_top)
                kept_one = level == "WARNING"            # stone of this layout this program does not cut: still to cut (Task 54)
                mk = getattr(r, "marked", None) if kept_one else None      # Task 65: marked "Layout Only" or "Later": a WARNING
                how = _slot_reach(job, s, r, runs, g, hit, past)
                who = name(r) if r.label else marked_words(r) if mk else f"the {size(*r.outline.own)} outline"
                says = _slot_says(s, who, past, reach, how)
                if mk:
                    title = f"Step {s.n}'s slot runs {inch(reach)} into {marked_words(r)}. {LATER_TODO}"
                    first = [f"{cap(PROGRAMMER)} marked it \"{mk['words']}\": it is in the layout, and this program does not cut it. The slot "
                             f"runs into it {where}."]
                elif kept_one:
                    title = f"Step {s.n}'s slot runs {inch(reach)} into {later_words(r)} (not cut in this program): it would be spoiled."
                    first = [f"Still to cut: {lt.get('why') or 'nothing on record says it was cut'}. The slot runs into it {where}."]
                else:
                    title, first = f"Step {s.n}: the blade's slot on the top face cuts into {what}: {inch(reach)} of it, {where}.", []
                F.append(Finding("C1", "WARNING" if mk else "CRITICAL", title,
                                 first + ([says] if says else []) +
                                 [f"The slot runs {both(s.reach_top)} past each end of the programmed cut ({dec(job.thickness)} thick"
                                  + (f", a {dec(s.angle)} degree miter" if s.kind == "miter" else "") + f"). It covers {dec(hit.area)} sq in of the piece.",
                                  f"The programmed cut: {point(s.start)} to {point(s.end)}."],
                                 piece=r.label, step=s.n, at=_at(hit),
                                 numbers=dict(into=reach, area=hit.area, reach=s.reach_top, **({"past": past, "stop": stop} if past else {}),
                                              **({"to_piece": gap} if (gap := _to_piece(s, hit, past)) is not None else {}),
                                              start=list(s.start), end=list(s.end), **how,
                                              **({"later": lt.get("how") or "not known"} if kept_one else {}),
                                              **({"marked": mk["words"]} if mk else {})),
                                 advice=_stop_advice(s, r, past, reach, stop, how)))
        on = {id(r) for r, _ in s.on} | {id(r.parent) for r, _ in s.on if r.parent is not None}
        for tip, d in s.tips():          # the room straight ahead of each end of the slot: a probe as wide as the slot
            far = (tip[0] + d[0] * limits.SLOT_PROBE, tip[1] + d[1] * limits.SLOT_PROBE)
            probe = rect(tip, far, s.half)
            for r, g in shrunk:
                if off is not None and st.is_gone(r, s.n):
                    continue
                x = probe.intersection(g)
                if x.area > 0.0005:
                    ahead.append((Point(tip).distance(x), s.n, r.label))
        for run in runs:                 # the room beside the slot, to the pieces the cut is not for
            for r, sol in solids:
                if id(r) not in on and not (off is not None and st.is_gone(r, s.n)):
                    dd = run.distance(sol)
                    if dd < limits.SLOT_PROBE:
                        beside.append((dd, s.n, r.label))
    if solids and any(s.is_blade for s in st.steps):
        a, b = min(ahead, default=None), min(beside, default=None)
        txt = ("" if any(f.level == "CRITICAL" for f in F) else                # Task 65: a slot into an outline marked for later
               "No blade slot cuts into a piece this program cuts. " if any(f.level == "WARNING" for f in F) else "No blade slot cuts into a piece. ")
        txt += ("The least room straight ahead of a slot's end: " + (f"{both(a[0])} (step {a[1]}, piece {a[2]})" if a else f"more than {inch(limits.SLOT_PROBE)}")
                + ". The least room beside a slot: "
                + (f"none: at step {b[1]} the slot runs flush along piece {b[2]}" if b and b[0] < 0.005 else
                   f"{both(b[0])} (step {b[1]}, piece {b[2]})" if b else f"more than {inch(limits.SLOT_PROBE)}") + ".")
        F.append(Finding("C1", "INFO", txt, numbers=dict(ahead=(a[0] if a else None), beside=(b[0] if b else None))))
    return F


def _blade_through(job):
    """Where the blade cuts go through the stone, exactly (no tolerance)."""
    if "blade through" not in job._cache:
        parts = []
        for s in job.st.steps:
            if s.is_blade:
                parts += [band(mv.a, mv.b, s.reach_through, s.reach_through, s.half, s.half) for mv in s.op.moves if math.dist(mv.a, mv.b) > 0.01]
        job._cache["blade through"] = unary_union(parts) if parts else Polygon()
    return job._cache["blade through"]


def _off_table(job, s) -> bool:
    """Task 73: whether a step starts where the stone is off the table since a pause of the program."""
    off = job.st.place_by(s.n)
    return off is not None and off.contains(Point(s.start))


def c2(job) -> list:
    """No waterjet start and no pierce on a piece."""
    F = []
    st = job.st
    pieces = [(r, r.outline.solid.buffer(-limits.ON_PIECE_SHRINK)) for r in st.pieces]
    kept = [(r, r.poly.buffer(-limits.ON_PIECE_SHRINK)) for r in job.kept()]
    slots = _blade_through(job).buffer(0.005)
    for s in st.steps:
        if s.kind not in ("pierce", "jet"):
            continue
        p = Point(s.start)
        if _off_table(job, s):                           # Task 73: no stone there any more
            continue
        what = "the pierce" if s.kind == "pierce" else "the waterjet run starts"
        for group, level in ((pieces, "CRITICAL"), (kept, "WARNING")):
            for r, g in group:
                if not g.contains(p) or slots.contains(p):
                    continue
                d = r.outline.solid.boundary.distance(p)
                e = nearest_points(r.outline.solid.boundary, p)[0]
                who = name(r) if r.label else f"{name(r)}, which this program does not cut"
                F.append(Finding("C2", level, f"Step {s.n}: {what} {'is ' if s.kind == 'pierce' else ''}on {who}, {inch(d)} inside its edge.",
                                 [f"At {point(s.start)}, {both(d)} from the nearest edge of the piece (line {s.op.line})."],
                                 piece=r.label, step=s.n, numbers=dict(inside=d, edge_at=[e.x, e.y]), at=s.start))
    return F


def c3(job) -> list:
    """The jet is offset to the waste side: G41 puts it on the left of its travel, G42 on the right."""
    F = []
    stone = job.stone(limits.ON_PIECE_SHRINK)
    for s in job.st.steps:
        if s.kind != "jet":
            continue
        bad, tot, first, comps = 0, 0, None, set()
        for mv in s.op.moves:
            if mv.comp not in ("G41", "G42") or mv.length < limits.JET_SIDE_MIN:
                continue
            if mv.kind == "line":
                mid, u = _mid(mv.a, mv.b), unit(mv.a, mv.b)
            else:                        # an arc: its middle point, and the way it is heading there
                pts = mv.points()
                k = len(pts) // 2
                mid, u = pts[k], unit(pts[k - 1], pts[min(k + 1, len(pts) - 1)])
            nrm = (-u[1], u[0]) if mv.comp == "G41" else (u[1], -u[0])
            probe = (mid[0] + nrm[0] * limits.JET_SIDE_PROBE, mid[1] + nrm[1] * limits.JET_SIDE_PROBE)
            tot += 1
            if stone.contains(Point(probe)):
                bad += 1
                comps.add(mv.comp)
                first = first or mid
        if bad:
            other = {"G41": "G42", "G42": "G41"}
            F.append(Finding("C3", "CRITICAL", f"Step {s.n}: the waterjet is offset onto the piece on {bad} of {plural(tot, 'stretch', 'stretches')} "
                             f"({listing(sorted(comps))} where it should be {listing(sorted(other[c] for c in comps))}).",
                             [f"The jet's centre runs {inch(job.machine.jet_line)} to one side of the programmed edge. On the piece's side it cuts "
                              f"{inch(job.machine.jet_kerf)} into the piece: the piece comes out that much too small there.",
                              f"Line {s.op.line}; first at {point(first)}."],
                             piece=", ".join(s.labels), step=s.n, numbers=dict(stretches=bad, of=tot, undersize=job.machine.jet_kerf), at=first))
    return F


def c5(job) -> list:
    """Every piece lies inside the slab outline."""
    F = []
    slab = job.lay.slab
    if slab is None:
        return F
    inside = slab.buffer(0.01)
    for r in job.st.pieces:
        out = r.poly.difference(inside)
        if out.area <= limits.OUTSIDE_SLAB:
            continue
        far = max((slab.distance(Point(c)) for c in _coords(out)), default=0.0)
        F.append(Finding("C5", "CRITICAL", f"{name(r, True)} lies partly outside the slab outline: it sticks out {inch(far)}.",
                         [f"{dec(out.area)} sq in of the piece are outside the slab outline; furthest {both(far)}."],
                         piece=r.label, numbers=dict(outside=far, area=out.area), at=_at(out)))
    return F


def _ring_edges(job):
    """The straight edges of the pieces this program cuts and of their cut-outs: (ring, a, b, unit direction, length)."""
    if "edges" not in job._cache:
        out = []
        for r in job.st.pieces + job.st.cutouts:
            c = list(r.ring.coords)
            for a, b in zip(c, c[1:]):
                L = math.dist(a, b)
                if L > 0.5:
                    out.append((r, a, b, unit(a, b), L))
        job._cache["edges"] = out
    return job._cache["edges"]


def c6(job) -> list:
    """A blade line runs half a blade outside the edge it cuts (a miter cut: half the slot's width on the top face).
    Looked at in nine places along the cut; where the cut runs on past its own edge, to the slab's edge or past a kink,
    it has no edge and is not judged. The line is off when it is off in more than half of the places judged."""
    F, stray = [], []
    stone = job.stone()
    edges = _ring_edges(job)
    for s in job.st.steps:
        if not s.is_blade:
            continue
        want = s.half
        judged, off = [], []             # (how far off, where, the outline)
        long_enough = False
        for mv in s.op.moves:
            L = math.dist(mv.a, mv.b)
            if L < limits.BLADE_LINE_MIN:
                continue
            long_enough = True
            u = unit(mv.a, mv.b)
            near = []                    # the edges that run along this cut: (outline, from, to along the cut, the edge)
            for r, e0, e1, v, _ in edges:
                if abs(u[0] * v[1] - u[1] * v[0]) > 0.02:
                    continue
                if abs((e0[0] - mv.a[0]) * -u[1] + (e0[1] - mv.a[1]) * u[0]) > limits.BLADE_LINE_LOOK + 0.5:
                    continue
                t0 = (e0[0] - mv.a[0]) * u[0] + (e0[1] - mv.a[1]) * u[1]
                t1 = (e1[0] - mv.a[0]) * u[0] + (e1[1] - mv.a[1]) * u[1]
                near.append((r, min(t0, t1), max(t0, t1), LineString([e0, e1])))
            for i in range(1, 10):
                tt = L * i / 10
                q = (mv.a[0] + u[0] * tt, mv.a[1] + u[1] * tt)
                best = None
                for r, t0, t1, seg in near:
                    if t0 <= tt <= t1:
                        d = seg.distance(Point(q))
                        if d <= limits.BLADE_LINE_LOOK and (best is None or d < best[0]):
                            best = (d, r)
                if best is None:
                    continue
                dev = (-best[0] if stone.contains(Point(q)) else best[0]) - want
                judged.append((dev, q, best[1]))
                if abs(dev) > limits.BLADE_LINE_TOL:
                    off.append((dev, q, best[1]))
        if not judged:
            if long_enough and job.st.pieces:
                stray.append(s.n)
            continue
        if 2 * len(off) <= len(judged):
            continue
        worst, where, who = max(off, key=lambda t: abs(t[0]))
        got = want + worst
        how = f"runs {inch(-got)} inside the edge of {name(who)}" if got < 0 else f"runs {inch(got)} outside the edge of {name(who)}"
        F.append(Finding("C6", "WARNING", f"Step {s.n}: the blade line {how}, not {inch(want)} outside it: the piece comes out "
                         f"{inch(abs(worst))} too {'big' if worst > 0 else 'small'} there.",
                         [f"The blade's centre is meant to run {both(want)} outside the edge; here it is {dec(got)} "
                          f"({'+' if worst > 0 else '-'}{dec(abs(worst))}), in {len(off)} of the {len(judged)} places looked at along the cut. "
                          f"Worst at {point(where)}."],
                         piece=who.label, step=s.n, numbers=dict(offset=got, usual=want, off=worst, places=len(off), of=len(judged)), at=where))
    if stray:
        F.append(Finding("C6", "INFO", f"{plural(len(stray), 'blade cut runs', 'blade cuts run')} along no edge of a piece: step {listing(stray)}.",
                         numbers=dict(steps=stray)))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# S: the order of the cuts
# ---------------------------------------------------------------------------------------------------------------------
SIDES = ("right", "upper right", "top", "upper left", "left", "lower left", "bottom", "lower right")


def _edge_side(n) -> str:
    """The edge a direction out of a piece points through, as the sheet shows it: 'left', 'top', 'lower right' ..."""
    return SIDES[int(((math.degrees(math.atan2(n[1], n[0])) % 360 + 22.5) % 360) // 45)]


def _stone_left(job) -> list:
    """The stone when the program ends, in its separate parts: the slab (with none, a frame round everything) less
    everywhere a cut went through."""
    if "stone left" not in job._cache:
        st = job.st
        slab = job.lay.slab if job.lay is not None and job.lay.slab is not None and not job.lay.slab.is_empty else None
        if slab is None:
            x0, y0, x1, y1 = unary_union([q.poly for q in st.rings] + [st.through]).bounds
            slab = box(x0 - 1.0, y0 - 1.0, x1 + 1.0, y1 + 1.0)
        left = slab.difference(st.through)
        job._cache["stone left"] = [g for g in getattr(left, "geoms", [left]) if g.geom_type == "Polygon" and g.area > 1e-6]
    return job._cache["stone left"]


def strips(job, r) -> list | None:
    """Task 64 (the shop, 2026-12-17, on a niche's piece C: "I dont understand the sense of the warning"): what holds
    piece r when the program ends, when that is only stone narrower than the waterjet along its edge, each strip of it
    cut off at both ends: the piece does come off the table, with the strips stuck to it. [one dict per strip, the
    longest first]; None when the piece is held by more than that (S6 as before: not cut free)."""
    st, m = job.st, job.machine
    if r.kind != "piece" or st.through is None or not r.uncut:
        return None
    stones = _stone_left(job)
    own = max(stones, key=lambda g: g.intersection(r.poly).area, default=None)
    if own is None or own.intersection(r.poly).area < 0.5 * r.poly.area:
        return None
    extra = own.difference(r.poly)
    parts = [g for g in getattr(extra, "geoms", [extra]) if g.geom_type == "Polygon" and g.area > 1e-4]
    if not parts:
        return None
    out = []
    for g in parts:
        if not g.buffer(-(m.jet_kerf + limits.CUT_TOL) / 2).is_empty:
            return None                              # more than a strip somewhere: the piece is held by stone
        one = _strip(job, r, g)
        if one is None:
            return None
        out.append(one)
    return sorted(out, key=lambda d: (-d["length"], d["at"]))


def _strip(job, r, g) -> dict | None:
    """One strip g of stone left on piece r's edge: where, how wide (from the piece's line to the real cut of the step
    that runs along it, `sequence.kerf`, measured away from its ends), how long, that step, the piece it cuts along, the
    steps that cut across its ends, and its shapes for the picture. None when it is no strip narrower than the
    waterjet, or no cut runs along it."""
    st, m = job.st, job.machine
    lines = [LineString(u) for u in r.uncut if len(u) > 1 and LineString(u).distance(g) < 0.01]
    if not lines:
        return None
    edge = max(lines, key=lambda e: e.length)
    near = []                                        # the steps whose cut through the stone meets the strip
    for s in st.steps:
        if s.kind == "pierce" or len(s.pts) < 2 or LineString(s.pts).distance(g) > 0.5 + s.reach_through:    # (a blade cuts through past its ends)
            continue
        z = zones(s.op, m, job.thickness)[0]
        shared = g.exterior.intersection(z.buffer(0.005)).length if z is not None else 0.0
        if shared > 1e-4:
            near.append((shared, s))
    if not near:
        return None
    shared, along = max(near, key=lambda t: (t[0], -t[1].n))
    cut = kerf(along.op, m, job.thickness)
    if shared < 0.5 * edge.length or cut is None:
        return None                                  # no one cut runs along it
    samples, normals = [], []
    for k in range(9):                               # away from its ends, where the cuts across it are
        t = (0.1 + 0.1 * k) * edge.length
        p, a, b = edge.interpolate(t), edge.interpolate(max(0.0, t - 0.05)), edge.interpolate(min(edge.length, t + 0.05))
        u = unit((a.x, a.y), (b.x, b.y))
        nv = (-u[1], u[0])
        if r.poly.contains(Point(p.x + nv[0] * 0.005, p.y + nv[1] * 0.005)):
            nv = (-nv[0], -nv[1])
        samples.append(p)
        normals.append(nv)
    widths = [p.distance(cut) for p in samples]
    width, widest = float(np.median(widths)), max(widths)
    if not 0.002 < widest < m.jet_kerf:
        return None
    across = [q for q, _ in along.on if q is not r and q.kind == "piece" and q.label and q.poly.distance(g) < m.jet_kerf + 0.03]
    q = min(across, key=lambda q: (q.poly.distance(g), q.label), default=None)
    gap = float(np.median([p.distance(q.poly) for p in samples])) if q is not None else None
    real = g.difference(cut)
    real = max((x for x in getattr(real, "geoms", [real]) if x.geom_type == "Polygon"), key=lambda x: x.area, default=g)
    seen = g.envelope.buffer(1.5, join_style=2)
    there = cut.intersection(seen)
    mid = edge.interpolate(0.5, normalized=True)
    nx, ny = sum(v[0] for v in normals), sum(v[1] for v in normals)
    return dict(at=(mid.x, mid.y), width=width, widest=widest, length=sum(e.length for e in lines), side=_edge_side((nx, ny)),
                step=along.n, step_kind=along.kind, along=q.label if q is not None else None, gap=gap,
                ends=sorted(s.n for _, s in near if s is not along),
                edge=[list(c) for c in edge.coords], strip=[list(c) for c in real.exterior.coords],
                cut=[[list(c) for c in x.exterior.coords] for x in getattr(there, "geoms", [there]) if x.geom_type == "Polygon" and x.area > 1e-6])


def seams(job) -> list:
    """Task 70 (the shop, 2026-12-18, on a strip left where two parts of one top meet: "This is tecnhical seam programmed
    when blade or waterjet just make one piece seamed. The only thing is that blade eats some thickness of the material
    so this eaten thickness must be eqaually added to 2 seamed pieces (half and half). So these 2 warnings should not
    appear at all."): the technical seams of the program. Two pieces that face each other across one straight cut, no
    wider apart than the blade's slot and SEAM_GAP_EXTRA, their facing edges parallel along the length they share, and
    either one piece in the templater's drawing they come from (`how` "template": parts of one of his seamed tops, or
    their union, with or without the gap, is one of his pieces), or a "Seam" the CNC programmer wrote by it (`how`
    "marked"). A seam may cross a cut-out (a sink across it): its stretches on either side are one seam, and `length` is
    the seam's line across the top, `stone` the stretches themselves. [dict(a, b, length, stone, gap, gap_max, segs, how)],
    `segs` each stretch's (its edge on a, its edge on b), in the program's order of the pieces."""
    if "seams" in job._cache:
        return job._cache["seams"]
    st, m = job.st, job.machine
    widest = m.blade_kerf + limits.SEAM_GAP_EXTRA
    P = [r for r in st.pieces if r.label]
    out = []
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            r1, r2 = P[i], P[j]
            if r1.poly.distance(r2.poly) > widest:
                continue
            facing = [f for e1 in _straight_edges(r1.poly) for e2 in _straight_edges(r2.poly)
                      if (f := _facing(e1, e2)) and f["gap_max"] <= widest]
            if not facing:
                continue
            main = max(facing, key=lambda f: f["side"])
            a0, u = main["seg"][0], unit(*main["seg"])
            ts = [(q[0] - a0[0]) * u[0] + (q[1] - a0[1]) * u[1] for f in facing for q in f["seg"]]
            how = _seam_proof(job, r1, r2, facing)
            if how:
                out.append(dict(a=r1.label, b=r2.label, length=max(ts) - min(ts), stone=sum(f["side"] for f in facing),
                                gap=min(f["gap"] for f in facing), gap_max=max(f["gap_max"] for f in facing),
                                segs=[[[list(q) for q in f["seg"]], [list(q) for q in f["seg2"]]] for f in facing], how=how))
    job._cache["seams"] = out
    return out


def _seam_proof(job, r1, r2, facing) -> str | None:
    """Why two close pieces are one top cut in two: "template" or "marked"; None when nothing says so. facing: the
    stretches along which they face each other (`_facing`: seg on r1, seg2 on r2)."""
    w1, w2 = getattr(getattr(r1, "match", None), "piece", None), getattr(getattr(r2, "match", None), "piece", None)
    if w1 is not None and w2 is not None and getattr(w1, "whole", None) is not None and getattr(w1, "whole", None) is getattr(w2, "whole", None):
        return "template"                            # two parts of one of the templater's tops, cut at his seam (Task 58)
    gaps, centres = [], []
    for f in facing:
        (a, b), (c, d) = f["seg"], f["seg2"]         # r1's edge along the stretch, and across from it r2's
        centres.append(LineString([((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), ((b[0] + d[0]) / 2, (b[1] + d[1]) / 2)]))
        g = Polygon([a, b, d, c])
        gaps.append(g if g.is_valid else g.buffer(0))
    centre = unary_union(centres)
    for t in (job.lay.texts if job.lay is not None else []):
        if (t.get("x") is not None and t.get("y") is not None and re.search(r"\bseam\b", str(t.get("text") or ""), re.I)
                and centre.distance(Point(t["x"], t["y"])) <= limits.SEAM_MARK_NEAR):
            return "marked"
    if job.store is None or not len(job.store):
        return None
    from cnc import link
    main = max(facing, key=lambda f: f["side"])
    m1, m2 = _mid(*main["seg"]), _mid(*main["seg2"])
    n = unit(m1, m2) if math.dist(m1, m2) > 1e-9 else (0.0, 0.0)          # from r1 across the gap to r2
    filled = unary_union([r1.poly, r2.poly] + gaps)                      # with the gap: the slot's stone is the top's
    shut = unary_union([r1.poly, affinity.translate(r2.poly, -n[0] * main["gap"], -n[1] * main["gap"])])   # without it
    for g in (filled, shut):
        g = g.buffer(0.002, join_style=2).buffer(-0.002, join_style=2)
        if g.geom_type != "Polygon":
            continue
        for piece in job.store.near(g.area):
            if link.ways(piece.poly, g):
                return "template"                    # their union is one of his pieces (he drew no seam there)
    return None


def _on_seam(job, r, x) -> bool:
    """Task 70: whether a strip x on piece r's edge lies on one of the program's technical seams: the piece across it is
    r's partner at a seam, or the strip's edge lies on the seam's line."""
    edge = LineString(x["edge"])
    for sm in seams(job):
        if r.label not in (sm["a"], sm["b"]):
            continue
        if x.get("along") in (sm["a"], sm["b"]) and x.get("along") != r.label:
            return True
        mine = 0 if r.label == sm["a"] else 1
        if any(edge.distance(LineString([tuple(q) for q in pair[mine]])) <= job.machine.blade_kerf for pair in sm["segs"]):
            return True
    return False


def _strip_says(job, r, group) -> str:
    """Task 64: the sentence after a strip's title: why it is there and what to do. group: the strips of one cause (the
    same piece across, as far away), one or more."""
    m = job.machine
    d = group[0]
    q, gap = d["along"], d["gap"]
    ns = sorted({x["step"] for x in group})
    who, verb = (f"Step {ns[0]}", "cuts") if len(ns) == 1 else (f"Steps {listing(ns)}", "cut")
    if q and gap is not None and abs(gap - m.blade_kerf) <= limits.CLOSE_SHARED_TOL:
        return (f"{who} {verb} along {q}'s edge only, and {q} and {r.label} are one blade-width apart ({gap:.3f}\"). "
                f"Cut that gap with one blade pass, or run the waterjet along {r.label}'s edge too.")
    if q and gap is not None:
        return f"{who} {verb} along {q}'s edge only, and {q} and {r.label} are {both(gap)} apart. Run the waterjet along {r.label}'s edge too."
    return (f"{who} {'runs' if len(ns) == 1 else 'run'} beside {r.label}'s edge, {d['width']:.3f}\" off it, not on it. "
            f"Run {'it' if len(ns) == 1 else 'them'} along {r.label}'s edge.")


def _strip_wide(w) -> str:
    """'a 1/16" strip (0.055")'; a thinner one: 'a strip under 1/32" (0.020")'."""
    return f'a strip under 1/32" ({w:.3f}")' if w < 1 / 32 else f'a {inch(w)} strip ({w:.3f}")'


def _strip_finding(job, r, sl) -> Finding:
    """S6 of a piece that comes off the table with thin strips of stone stuck to its edge (Task 64): a WARNING, said plainly."""
    m = job.machine
    d = sl[0]
    each = [("under 1/32\"" if x["width"] < 1 / 32 else inch(x["width"])) + f" for {inch(x['length'])}" for x in sl]
    if len(sl) == 1:
        title = f"Piece {r.label}'s {d['side']} edge is not cut on its line: {_strip_wide(d['width'])} of stone stays on it for {inch(d['length'])}."
    elif len({x["side"] for x in sl}) == 1:
        title = (f"Piece {r.label}'s {d['side']} edge is not cut on its line in {len(sl)} places: strips of stone narrower than the "
                 f"waterjet stay on it ({listing(each)}).")
    else:
        where = [f"{x['side']}: {e}" for x, e in zip(sl, each)]
        title = (f"Piece {r.label} is not cut on its line in {len(sl)} places: strips of stone narrower than the waterjet stay on its "
                 f"edges ({listing(where)}).")
    causes = {}                                      # one sentence for the strips of one cause: the same piece across, as far
    for x in sl:
        causes.setdefault((x["along"], None if x["gap"] is None else round(x["gap"], 3)), []).append(x)
    says = [_strip_says(job, r, group) for group in causes.values()]
    lines = list(says)
    for x in sl:
        ends = x["ends"]
        lines.append(f"{cap(x['side'])} edge, around {point(x['at'])}: from {r.label}'s line to the cut of step {x['step']} the stone is "
                     f"{x['width']:.3f}\" wide" + (f" ({x['widest']:.3f}\" at the most)" if x["widest"] - x["width"] > 0.002 else "")
                     + f", narrower than the waterjet ({dec(m.jet_kerf)}\"), for {both(x['length'])}; "
                     + (f"step{'s' if len(ends) > 1 else ''} {listing(ends)} cut{'' if len(ends) > 1 else 's'} across its ends" if ends else "cuts cross its ends")
                     + f", so {r.label} comes off the table with the strip on its edge: it has to be ground off, or it breaks off rough.")
    if job.unknown_note:
        lines.append(job.unknown_note.strip())
    return Finding("S6", "WARNING", title, lines, piece=r.label, step=d["step"],
                   numbers=dict(kind="strip", left=r.left, places=len(r.stretches), stretches=[[p[0], p[1], L] for p, L in r.stretches],
                                width=d["width"], length=d["length"], steps=sorted({x["step"] for x in sl}), strips=sl),
                   at=d["at"], advice=" ".join([title] + says))


def _switch_at(job, g) -> tuple | None:
    """Task 65: the switch between the blade and the waterjet at a place g (a point, a line or a shape): (blade step,
    waterjet step) when a blade cut's cut through the stone ends within SWITCH_NEAR of it and a waterjet run passes
    within SWITCH_NEAR of it: one tool stops there and the other takes over. None otherwise."""
    blade = jet = None
    for s in job.st.steps:
        if s.is_blade and s.op.moves:
            first, last = s.op.moves[0], s.op.moves[-1]
            u0, u1 = unit(first.a, first.b), unit(last.a, last.b)
            e = s.reach_through
            ends = ((first.a[0] - u0[0] * e, first.a[1] - u0[1] * e), (last.b[0] + u1[0] * e, last.b[1] + u1[1] * e))
            d = min(g.distance(Point(q)) for q in ends)
            if d <= limits.SWITCH_NEAR and (blade is None or d < blade[0]):
                blade = (d, s.n)
        elif s.kind == "jet" and len(s.pts) > 1:
            d = LineString(s.pts).distance(g)
            if d <= limits.SWITCH_NEAR and (jet is None or d < jet[0]):
                jet = (d, s.n)
    return (blade[1], jet[1]) if blade is not None and jet is not None else None


def _little(job, line, length: float) -> tuple | None:
    """Task 65 (the shop, 2026-12-17: a switch between the blade and the waterjet is "jsut normal fabrication process"):
    stone left on an edge for no more than SWITCH_LITTLE, where one tool stops and the other takes over, is the little
    stone a switch leaves: (blade step, waterjet step), or None. An edge left uncut along its length is not that."""
    return _switch_at(job, line) if length <= limits.SWITCH_LITTLE + 1e-9 else None


def _mitered_long(job, r, axis, long_: float) -> bool:
    """A strip's long edge is a miter: a tilted cut of this program (the blade, or the waterjet at an angle) runs along it,
    or the CNC programmer marked it "Miter"."""
    for n in r.steps:
        s = job.st.steps[n - 1]
        tilted = s.kind == "miter" or (s.kind == "jet" and bool(s.angle))
        if tilted and s.dir is not None and s.length >= 0.5 * long_ and abs(s.dir[0] * axis[0] + s.dir[1] * axis[1]) >= 0.98:
            return True
    for m in getattr(r.outline, "miters", None) or []:
        a, b = m["line"][0], m["line"][-1]
        if math.dist(a, b) >= 0.5 * long_ and abs(unit(a, b)[0] * axis[0] + unit(a, b)[1] * axis[1]) >= 0.98:
            return True
    return False


def long_ends(job, r) -> list | None:
    """Task 65 (the shop, 2026-12-17, on four mitered aprons whose ends the program does not cut: "I knwow we cut it that
    way and everything was ok"): an apron that comes off the table longer than drawn. It is a strip no wider than
    APRON_WIDE with a mitered long edge; what is not cut of it is its end, or both; and the stone that holds it is the
    strip itself run on past that end, as far as the cuts that cross it further on (or the slab's edge): it is free, and
    longer. [dict(side, extra, at)] for each end left long, in the order left, bottom, right, top; None when it is not
    that (S6 as before)."""
    st = job.st
    if r.kind != "piece" or st.through is None or not r.uncut:
        return None
    w, h = r.outline.own
    wide, long_ = min(w, h), max(w, h)
    if wide > limits.APRON_WIDE + 1e-6 or long_ < 2 * wide:
        return None
    turn = r.outline.turn
    c = r.poly.centroid
    ang = math.radians(turn) + (math.pi / 2 if h > w else 0.0)
    axis = (math.cos(ang), math.sin(ang))
    if not _mitered_long(job, r, axis, long_):
        return None

    def own(g):                                      # in the strip's own frame: its length along x
        return affinity.rotate(g, -math.degrees(ang), origin=(c.x, c.y))
    b = own(r.poly).bounds
    tol = limits.APRON_END
    ends = {}                                        # which end each uncut line is: -1 the low one, +1 the high one
    for line in r.uncut:
        if len(line) < 2:
            continue
        x0, _, x1, _ = own(LineString(line)).bounds
        k = -1 if max(abs(x0 - b[0]), abs(x1 - b[0])) <= tol else 1 if max(abs(x0 - b[2]), abs(x1 - b[2])) <= tol else 0
        if k == 0:
            return None                              # not cut along its length somewhere: not an end left long
        ends.setdefault(k, []).append(LineString(line))
    stones = _stone_left(job)
    held = max(stones, key=lambda g: g.intersection(r.poly).area, default=None)
    if held is None or held.intersection(r.poly).area < 0.5 * r.poly.area:
        return None
    extra = held.difference(r.poly)
    out = {}
    for g in getattr(extra, "geoms", [extra]):
        if g.geom_type != "Polygon" or g.area <= 1e-4:
            continue
        x0, y0, x1, y1 = own(g).bounds
        if y0 < b[1] - tol or y1 > b[3] + tol:
            return None                              # wider than the strip: it is held by more than its own run-on
        k = 1 if x0 >= b[2] - tol else -1 if x1 <= b[0] + tol else 0
        if k == 0:
            if g.buffer(-0.06).is_empty:
                continue                             # a sliver along its long edge, inside the cuts' own tolerance
            return None
        if k not in ends:
            return None
        out[k] = max(out.get(k, 0.0), (x1 - b[2]) if k == 1 else (b[0] - x0))
    if set(out) != set(ends) or any(v < 1 / 32 for v in out.values()):
        return None
    rows = []
    for k, extra_ in out.items():
        m = unary_union(ends[k]).centroid
        rows.append(dict(side=_edge_side((axis[0] * k, axis[1] * k)), extra=extra_, at=(m.x, m.y)))
    order_ = ("left", "lower left", "bottom", "lower right", "right", "upper right", "top", "upper left")
    return sorted(rows, key=lambda d: order_.index(d["side"]))


def _long_finding(job, r, rows) -> Finding:
    """S6 of an apron whose ends are left long (Task 65): a NOTE, in the report only."""
    each = [f"{inch(d['extra'])} long at its {d['side']} end" for d in rows]
    title = f"{r.label} comes off {listing(each)}: cut to length by hand (the shop cuts miter ends to fit)."
    lines = [f"{cap(d['side'])} end, around {point(d['at'])}: the end as drawn is not cut. The stone runs on {both(d['extra'])} past it, to the "
             f"next cut across the strip or the slab's edge, so {r.label} comes off the table that much longer than drawn." for d in rows]
    lines.append(f"{name(r, True)} is a miter: a strip no wider than {inch(limits.APRON_WIDE)} with a mitered long edge. Its ends are cut to "
                 "length by hand to fit the corner (the shop, 2026-12-17): a NOTE, a WARNING before.")
    return Finding("S6", "NOTE", title, lines, piece=r.label,
                   numbers=dict(kind="long", left=r.left, places=len(r.stretches), stretches=[[p[0], p[1], L] for p, L in r.stretches],
                                ends=[dict(side=d["side"], extra=d["extra"], at=list(d["at"])) for d in rows]),
                   at=rows[0]["at"])


def _switch_finding(job, r, rows) -> Finding:
    """S6 of a piece that keeps only the little stone a switch leaves (Task 65): INFO, in the report only, with no mark
    and no picture. rows: [(length, at, blade step, waterjet step)]."""
    each = [f"{inch(L)} around {point(at)}, where waterjet step {j} takes over from blade step {b}" for L, at, b, j in rows]
    return Finding("S6", "INFO", f"{name(r, True)}: {listing(each)}, a little stone is left on its edge. A switch between the blade and "
                   "the waterjet: normal.", piece=r.label,
                   numbers=dict(kind="switch", left=sum(L for L, _, _, _ in rows), places=len(rows),
                                switches=[dict(length=L, at=list(at), blade=b, jet=j) for L, at, b, j in rows]))


def order(job) -> list:
    F = []
    st = job.st
    # S1: a blade cut after the waterjet has started. INFO since Task 65 (the shop, 2026-12-17: "where the waterjet switches to
    # blade or vice versa - there is should not be a warning a note"; "It is jsut normal fabrication process"): a WARNING before
    late = [s.n for s in st.steps if s.is_blade and st.first_jet is not None and s.n > st.first_jet]
    if late:
        shown = listing(late) if len(late) <= 8 else f"{', '.join(str(n) for n in late[:6])} and {len(late) - 6} more"
        F.append(Finding("S1", "INFO", f"The blade and the waterjet take turns: {plural(len(late), 'blade cut comes', 'blade cuts come')} after the "
                         f"waterjet has started (step {st.first_jet}): step {shown}.", numbers=dict(steps=late, first_jet=st.first_jet)))
    # S2: a waterjet run that starts in solid stone
    by_a2 = {first.n for _, first, _, _, verdict in _jet_first(job) if verdict == "edge"}      # A2 says it (Task 51)
    for s in st.steps:
        if s.kind == "jet" and s.starts_in == "stone" and s.n not in by_a2 and not _off_table(job, s):
            F.append(Finding("S2", "CRITICAL", f"Step {s.n}: the waterjet run starts in solid stone at {point(s.start)}: not in a slot already cut and not at a pierce.",
                             [f"Line {s.op.line}. A run starts where a blade cut or an earlier run has already cut, or at its own pierce." + job.unknown_note],
                             piece=", ".join(s.labels), step=s.n, at=s.start))
    # S3: a cut-out finished after its piece is cut free
    for r in st.pieces:
        if r.freed_at is None:
            continue
        late = [c for c in st.cutouts if c.parent is r and c.freed_at is not None and c.freed_at > r.freed_at]
        if late:
            F.append(Finding("S3", "WARNING", f"{plural(len(late), 'cut-out')} of piece {r.label} {'is' if len(late) == 1 else 'are'} finished after the piece is "
                             f"already cut free: piece {r.label} is free at step {r.freed_at}, {listing(c.label for c in late)} at "
                             f"step{'' if len(late) == 1 else 's'} {listing(c.freed_at for c in late)}.",
                             ["A piece that is cut free can move while its cut-outs are still being cut: they are cut before the piece is "
                              "freed (the shop, 2026-12-16: \"This should be a rule\")."],
                             piece=r.label, step=late[0].freed_at, numbers=dict(piece_free=r.freed_at, cutouts={c.label: c.freed_at for c in late}),
                             at=late[0].outline.at))
    # S5: a piece cut free by the blade
    for r in st.pieces:
        if r.freed_at is not None and st.steps[r.freed_at - 1].is_blade:
            before = st.first_jet is None or r.freed_at < st.first_jet
            F.append(Finding("S5", "NOTE", f"{name(r, True)} is cut free by blade cut {r.freed_at}" + (", before the waterjet starts." if before else "."),
                             ["The piece lies loose on the table for the cuts that follow."], piece=r.label, step=r.freed_at, at=r.outline.at))
    # S6: an outline that is not cut free when the program ends; Task 64: or a piece that comes off the table with a strip
    # of stone narrower than the waterjet stuck to its edge, said plainly
    # Task 65: an apron's end left long is a NOTE (`long_ends`); the little stone a switch between the blade and the waterjet
    # leaves on an edge is no finding at all (`_little`: an INFO line, no mark, no picture)
    # Task 70: a strip left on the edge of a technical seam is no finding (`seams`, `_on_seam`); the seam is a fact line below
    for r in st.pieces + st.cutouts:
        if r.freed_at is None and r.touched:
            r.quiet = set()                          # the uncut lines of it that are no finding: not drawn orange
            sl = strips(job, r)
            if sl:
                at_seam = [x for x in sl if _on_seam(job, r, x)]
                for x in at_seam:
                    edge = LineString(x["edge"])
                    r.quiet |= {k for k, u in enumerate(r.uncut) if len(u) > 1 and LineString(u).distance(edge) < 0.01}
                sl = [x for x in sl if not any(x is y for y in at_seam)]
                if not sl:
                    continue                         # free but for strips on a technical seam: one top cut in two
                little = [(x, sw) for x in sl if (sw := _little(job, LineString(x["edge"]), x["length"])) is not None]
                for x, _ in little:
                    edge = LineString(x["edge"])
                    r.quiet |= {k for k, u in enumerate(r.uncut) if len(u) > 1 and LineString(u).distance(edge) < 0.01}
                real = [x for x in sl if not any(x is y for y, _ in little)]
                if little and not real:
                    F.append(_switch_finding(job, r, [(x["length"], x["at"], sw[0], sw[1]) for x, sw in little]))
                    r.switch = True
                    continue
                F.append(_strip_finding(job, r, real))
                continue
            rows = long_ends(job, r)
            if rows:
                r.long = rows
                F.append(_long_finding(job, r, rows))
                continue
            little = {k: sw for k, (p, L) in enumerate(r.stretches) if (sw := _little(job, LineString(r.uncut[k]) if len(r.uncut[k]) > 1
                                                                                     else Point(p), L)) is not None}
            if little and len(little) == len(r.stretches):
                r.quiet, r.switch = set(little), True
                F.append(_switch_finding(job, r, [(r.stretches[k][1], r.stretches[k][0], sw[0], sw[1]) for k, sw in little.items()]))
                continue
            r.quiet = set(little)
            real = [(p, L) for k, (p, L) in enumerate(r.stretches) if k not in little]
            left = sum(L for _, L in real)
            lines = [f"{both(L)} not cut through around {point(p)}." for p, L in real[:6]]
            if len(real) > 6:
                lines.append(f"... and {len(real) - 6} more stretches.")
            if little:
                lines.append(f"Not counted: {plural(len(little), 'more place')}, {both(r.left - left)} in all, where the waterjet takes over "
                             "from the blade (a switch: normal).")
            F.append(Finding("S6", "WARNING", f"{name(r, True)} is not cut free when the program ends: {inch(left)} of its outline "
                             f"{'is' if left < 1.5 else 'are'} not cut through, in {plural(len(real), 'place')}.",
                             lines + ([job.unknown_note.strip()] if job.unknown_note else []),
                             piece=r.label, numbers=dict(left=left, places=len(real), stretches=[[p[0], p[1], L] for p, L in real]),
                             at=(real[0][0] if real else r.outline.at)))
    for sm in seams(job):                            # Task 70: each technical seam, a fact line of the report (never in a message)
        a, b = sm["a"], sm["b"]
        why = {"template": f"one of {poss(TEMPLATER)} tops cut in two", "marked": f"marked \"Seam\" by {PROGRAMMER}"}.get(sm["how"], "one top cut in two")
        (p, q), (s_, t_) = max(sm["segs"], key=lambda pair: math.dist(*pair[0]))
        F.append(Finding("S6", "INFO", f"Seam: {a} | {b} (technical seam, {inch(sm['length'])}).",
                         [f"{a} and {b} face each other across one cut, {both(sm['gap'])}"
                          + (f" to {both(sm['gap_max'])}" if sm["gap_max"] - sm["gap"] > 0.002 else "") + f" apart, a line of {both(sm['length'])} "
                          + (f"across the top ({both(sm['stone'])} of it stone, the rest a cut-out the seam crosses)" if sm["length"] - sm["stone"] > 0.05
                             else "across the top")
                          + f": {why}. The stone the cut eats is shared by the two pieces, so a strip on its edges and the cut's own slot are "
                          "no finding."],
                         piece=f"{a}, {b}", numbers=dict(kind="seam", gap=sm["gap"], gap_max=sm["gap_max"], length=sm["length"], stone=sm["stone"],
                                                         how=sm["how"]),
                         at=((p[0] + q[0] + s_[0] + t_[0]) / 4, (p[1] + q[1] + s_[1] + t_[1]) / 4)))
    # S7: an outline no cut touches. INFO since Task 51 (the shop, 2026-12-16: "pieces that are not cut ... were just a part
    # of layout so no any notes at all should be given"): in the report and the record, never in a message
    for r in st.cutouts:
        if not r.touched:
            F.append(Finding("S7", "INFO", f"{name(r, True)} in piece {r.parent.label} has no cuts in this program.",
                             ["The outline is drawn inside a piece this program cuts, and no cut runs along it." + job.unknown_note],
                             piece=r.label, at=r.outline.at))
    for r in st.no_cuts:
        if r.tall:
            continue                     # a tall splash, known by a black outline of the templater's drawing: A6 speaks of it
        if getattr(r, "gone", None):     # stone an earlier program on this slab cut (Task 49)
            F.append(Finding("S7", "INFO", f"The outline of {size(*r.outline.own)} with no cuts in this program was cut{gone_when(r.gone)}: "
                             "that stone is gone.", numbers=dict(gone=r.gone["program"]), at=r.outline.at))
            continue
        lt = getattr(r, "later", None) or {}         # Task 54: still to cut, or taken as cut before
        cls = lt.get("cls") or "still to cut"
        if cls == FREE:                              # Task 74: this line is all that is said of it
            F.append(Finding("S7", "INFO", f"The piece of the {size(*r.outline.own)} outline with no cuts in this program comes from another slab: "
                             "its place here is free, and cuts may run into it.", [f"{cap(lt['why'])}."],
                             numbers=dict(width=r.outline.own[0], height=r.outline.own[1], later=cls, how="note"), at=r.outline.at))
            continue
        F.append(Finding("S7", "INFO", f"An outline of {size(*r.outline.own)} in the layout has no cuts in this program: {cls}, "
                         f"{lt.get('why') or 'nothing on record says it was cut'}.",
                         ["It has no \"For Layout Only\" label" + (", and no stored template has a black outline of its shape" if job.store is not None else "") + "."]
                         + (["Not proven: the record keeps it as taken, not as cut."] if cls == "taken as cut before" else
                            ["The record keeps it, by slab: a later program that cuts it is told so, one that covers it is asked."])
                         + ([job.unknown_note.strip()] if job.unknown_note else []),
                         numbers=dict(width=r.outline.own[0], height=r.outline.own[1], later=cls, how=lt.get("how")), at=r.outline.at))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# A: the shop's own checks that need only these two files
# ---------------------------------------------------------------------------------------------------------------------
def _jet_first(job):
    """Each outline cut by the waterjet alone, with its first run: [(ring, first step, distance of its start from the
    edge, inside the drop: True/False for a cut-out, None for a piece, the verdict)], once per check. The verdict of a
    cut-out (Task 51; the shop, 2026-12-16: "a waterjet starts with a pierce inside the cut out and then moves towards the
    edge of the cut out ... If there is no pierce and waterjet starts drilling right on the edge then it is a critical
    warning"): "edge" when its first run starts on its edge or outside it with no pierce inside the drop, "near" when the
    pierce is inside but under PIERCE_MIN from the edge, else "ok"; None for a piece. S2 leaves an "edge" run to A2."""
    if "jet first" in job._cache:
        return job._cache["jet first"]
    out = []
    st = job.st
    for r in st.pieces + st.cutouts:
        cuts = [st.steps[n - 1] for n in r.steps]
        if not cuts or any(s.is_blade for s in cuts):
            continue                     # only outlines cut by the waterjet alone
        first = cuts[0]
        p = Point(first.start)
        d = r.ring.distance(p)
        in_drop = r.poly.contains(p) if r.kind == "cut-out" else None
        verdict = None
        if r.kind == "cut-out" and not first.start_through and first.starts_in != "slot":
            pierced = first.starts_in == "pierce" and in_drop and d > limits.JET_ON_EDGE
            if not pierced and (d <= limits.JET_ON_EDGE or not in_drop):
                verdict = "edge"
            elif pierced and d < limits.PIERCE_MIN:
                verdict = "near"
            else:
                verdict = "ok"
        out.append((r, first, d, in_drop, verdict))
    job._cache["jet first"] = out
    return out


def a2(job) -> list:
    """Faucet holes, oval sinks, outlets: the waterjet starts at a pierce inside the drop and comes to the edge slowly."""
    F = []
    for r, first, d, in_drop, verdict in _jet_first(job):
        p = Point(first.start)
        across = min(r.outline.own)
        started = {"pierce": "at a pierce", "slot": "in a slot already cut", "stone": "in solid stone, with no pierce"}[first.starts_in]
        fact = (f"{name(r, True)} is cut by the waterjet alone. Its first run (step {first.n}) starts {started}, {both(d)} from its edge"
                + ("" if in_drop is None else ", inside the drop" if in_drop else ", outside the drop") + ".")
        e = nearest_points(r.ring, p)[0]
        nums = dict(distance=d, limit=limits.PIERCE_MIN, starts=first.starts_in, edge_at=[e.x, e.y])
        whose = f" on piece {r.parent.label}" if r.parent is not None and r.parent.label else ""
        if first.start_through:
            F.append(Finding("A2", "INFO", fact + " The stone is already cut through there, so nothing is pierced.", piece=r.label, step=first.n,
                             numbers=nums, at=first.start))
        elif verdict == "edge":
            where = "on its edge" if d <= limits.JET_ON_EDGE else "outside it"
            F.append(Finding("A2", "CRITICAL", f"{name(r, True)}{whose}: the waterjet starts {where}, with no pierce inside. The stone chips "
                             "there: pierce inside the cut-out and lead in.",
                             [fact, f"Step {first.n}, line {first.op.line}. A cut-out cut by the waterjet starts at a pierce inside it, "
                              f"{inch(limits.PIERCE_MIN)} or more from its edge (the shop, 2026-12-16)."],
                             piece=r.label, step=first.n, numbers=dict(nums, verdict="edge"), at=first.start))
        elif across < limits.SMALL_HOLE and r.kind == "cut-out":
            off = math.dist(first.start, (r.poly.centroid.x, r.poly.centroid.y))
            if off <= limits.SMALL_HOLE_CENTRE:
                F.append(Finding("A2", "INFO", fact + f" The hole is under {inch(limits.SMALL_HOLE)} across and the run starts at its centre: ok.",
                                 piece=r.label, step=first.n, numbers=nums, at=first.start))
            else:
                F.append(Finding("A2", "WARNING", f"Step {first.n}: the waterjet starts {inch(d)} from the edge of {name(r)}, {inch(off)} off its centre. "
                                 f"A hole under {inch(limits.SMALL_HOLE)} across is started at its centre.",
                                 [fact, "The stone can chip where the jet starts on the edge."], piece=r.label, step=first.n,
                                 numbers=dict(nums, off_centre=off), at=first.start))
        elif d < limits.PIERCE_MIN and verdict in ("near", None):
            F.append(Finding("A2", "WARNING", f"Step {first.n}: the waterjet starts {inch(d)} from the edge of {name(r)}. It should start "
                             f"at least {inch(limits.PIERCE_MIN)} away and come to the edge slowly.",
                             [fact, "The stone can chip where the jet starts on the edge."],
                             piece=r.label, step=first.n, numbers=nums, at=first.start))
        elif first.starts_in == "stone":
            F.append(Finding("A2", "INFO", fact + " S2 reports the missing pierce.", piece=r.label, step=first.n, numbers=nums, at=first.start))
        else:
            F.append(Finding("A2", "INFO", fact + f" At least {inch(limits.PIERCE_MIN)}: ok.", piece=r.label, step=first.n, numbers=nums, at=first.start))
    return F + _a2_waste(job) + _a2_way_out(job)


def _way_out(s, machine):
    """How a waterjet run ends (Task 73): (the last move that cuts, the way of the jet's middle from there to where it goes off).
    While it cuts, its middle runs half a kerf off the programmed edge (G41: left of it, G42: right); the move after it (G40)
    takes that back, and ends with the middle on its own end. One point: no move after the last cut. None for a run with no cut
    on a side."""
    moves = s.op.moves
    cut = [k for k, mv in enumerate(moves) if mv.comp in ("G41", "G42")]
    if not cut:
        return None
    last = moves[cut[-1]]
    pts = [p for k, p in enumerate(last.points()) if k == 0 or math.dist(p, last.points()[k - 1]) > 1e-9]
    if len(pts) < 2:
        return None
    u = unit(pts[-2], pts[-1])
    k = machine.jet_line if last.comp == "G41" else -machine.jet_line
    way = [(last.b[0] - u[1] * k, last.b[1] + u[0] * k)]
    for mv in moves[cut[-1] + 1:]:
        way += mv.points()[1:]
    return last, way


def _a2_way_out(job) -> list:
    """Task 73 (the shop, 2026-12-22: "it looks like waterjet always goes a little bit away after it finishes the cut - so we need to
    check it for every waterjet cut so it safely going away"): after its last cut the jet moves away from the stone, and only then
    goes off. Where it goes off, its middle is WAY_OUT or more from every finished edge, and on the way there it cuts into no
    finished piece. No move away at an edge: a WARNING. It goes off in finished stone or against it, or cuts into it on the way:
    CRITICAL. A piece that is off the table by then counts no more. A tilted cut that is one macro line of the program (SJ12) says
    nothing of its way out: the machine makes it."""
    st, m = job.st, job.machine
    F, fine, own = [], [], []
    for s in st.steps:
        if s.kind != "jet" or not s.op.moves:
            continue
        if s.op.end_line == s.op.line:
            own.append(s.n)
            continue
        got = _way_out(s, m)
        if got is None:
            continue
        last, way = got
        end = way[-1]
        stones = [(r, r.outline.solid) for r in st.pieces if not st.is_gone(r, s.n)]
        if not stones:
            continue
        d, r, solid = min(((g.boundary.distance(Point(end)), q, g) for q, g in stones), key=lambda t: (t[0], t[1].label))
        inside = next(((q, g) for q, g in stones if g.contains(Point(end))), None)
        if inside is not None:
            r, solid = inside
            d = solid.boundary.distance(Point(end))
        path = LineString(way) if len(way) > 1 and LineString(way).length > 1e-9 else None
        deep = sorted(((m.jet_line - path.distance(g), q.label, q) for q, g in stones), key=lambda t: (-t[0], t[1])) if path is not None else []
        e = nearest_points(solid.boundary, Point(end))[0]
        nums = dict(kind="way out", distance=d, limit=limits.WAY_OUT, away=round(path.length, 4) if path is not None else 0.0, edge_at=[e.x, e.y])
        where = f"The run ends at {point(end)} (line {last.line if path is None else s.op.moves[-1].line})"
        rule_ = f"After its last cut the waterjet moves away from the stone, and only then goes off: {dec(limits.WAY_OUT)}\" or more from every " \
                "finished edge (the shop, 2026-12-22)."
        if inside is not None:
            F.append(Finding("A2", "CRITICAL", f"Step {s.n}: the waterjet goes off in piece {r.label}, {inch(d)} inside its edge. It must move away "
                             "from the finished stone before it stops.", [f"{where}, {both(d)} inside piece {r.label}.", rule_],
                             piece=r.label, step=s.n, numbers=dict(nums, verdict="inside"), at=end,
                             advice="Let the jet move off into the waste before it goes off."))
        elif path is None and d < limits.WAY_OUT:
            F.append(Finding("A2", "WARNING", f"Step {s.n}: the waterjet goes off where its last cut ends, at piece {r.label}'s edge, with no move away "
                             "from the stone.", [f"{where}, {both(d)} from the edge.", rule_],
                             piece=r.label, step=s.n, numbers=dict(nums, verdict="no move"), at=end,
                             advice="Let the jet move off into the waste before it goes off."))
        elif d < limits.WAY_OUT - 1e-6:
            F.append(Finding("A2", "CRITICAL", f"Step {s.n}: the waterjet goes off against piece {r.label}'s edge, {inch(d)} from it. It must move away "
                             "from the finished stone before it stops.", [f"{where}, its middle {both(d)} from the edge; the jet is {dec(m.jet_kerf)} wide.", rule_],
                             piece=r.label, step=s.n, numbers=dict(nums, verdict="against"), at=end,
                             advice="Let the jet move further off into the waste before it goes off."))
        elif deep and deep[0][0] > limits.WAY_OUT_TOUCH:
            into, _, q = deep[0]
            g = path.intersection(q.outline.solid)
            hit = g if not g.is_empty else nearest_points(path, q.outline.solid)[0]
            hit = hit.representative_point() if hit.geom_type != "Point" else hit
            e = nearest_points(q.outline.solid.boundary, hit)[0]
            if not g.is_empty:                       # its middle runs through the stone: as deep as it gets, not the least
                into = m.jet_line + max(q.outline.solid.boundary.distance(Point(p)) for p in _coords(path.segmentize(0.02)) if q.outline.solid.covers(Point(p)))
            F.append(Finding("A2", "CRITICAL", f"Step {s.n}: on its way out, after its cut, the waterjet runs {inch(into)} into piece {q.label}. It must move "
                             "away from the finished stone before it stops.",
                             [f"{where}, {both(d)} from the nearest finished edge; on the way there it cuts {both(into)} into piece {q.label} near "
                              f"{point((hit.x, hit.y))}.", rule_],
                             piece=q.label, step=s.n, numbers=dict(nums, verdict="crosses", into=into, edge_at=[e.x, e.y]), at=(hit.x, hit.y),
                             advice="Let the jet move off to the side of the waste."))
        else:
            fine.append((d, s, r))
    if fine and not F:
        d, s, r = min(fine, key=lambda t: (round(t[0], 6), t[1].n))
        n = len(fine)
        F.append(Finding("A2", "INFO", f"Waterjet: {f'all {n} runs move' if n > 2 else 'both runs move' if n == 2 else 'its one run moves'} away before {'they stop' if n > 1 else 'it stops'}.",
                         [f"Where it goes off, the jet's middle is {dec(limits.WAY_OUT)}\" or more from every finished edge: the least {both(d)} "
                          f"(step {s.n}, piece {r.label})."]
                         + ([f"{plural(len(own), 'tilted cut')} (step{'s' if len(own) > 1 else ''} {listing(own)}) {'are' if len(own) > 1 else 'is'} one macro line "
                             "each: how the machine moves off after it is not in the program."] if own else []),
                         numbers=dict(kind="way out", runs=n, least=d, macros=own)))
    return F


def _a2_waste(job) -> list:
    """Task 61 (the shop, 2026-12-16: "when we start cutting with waterjet right away it can chip the stone as it is kind
    shooting into the stone. And with cut outs it is clear but also we need to avoid start cutting with waterjet anything
    without pierce (not cut outs), anything. it shall start with pierce and then approach the stone cut"): A2's distance
    for every pierce in the waste, not only inside a cut-out's drop: at least PIERCE_MIN from the finished edge of every
    piece this program cuts; nearer, a WARNING with the distance. A pierce on a piece or a shape kept for later is C2's,
    one inside a cut-out (its drop) is A2's own above, and one in a slot the blade already cut through pierces nothing."""
    st = job.st
    pieces = [r for r in st.pieces if r.label]
    if not pieces:
        return []
    slots = _blade_through(job).buffer(0.005)
    lines = _blade_lines(job)
    taken = [r.poly for r in st.pieces + st.cutouts + job.kept()]
    F, ok, switch = [], [], []
    for s in st.steps:
        if s.kind != "pierce":
            continue
        p = Point(s.start)
        if any(g.contains(p) for g in taken) or slots.contains(p) or _off_table(job, s):
            continue
        b = next((q for q, g in lines if g.contains(p)), None)
        if b is not None:                            # Task 65: on a blade cut's line, where the waterjet takes over from the blade
            switch.append((s, b))
            continue
        d, r = min(((q.ring.distance(p), q) for q in pieces), key=lambda t: (t[0], t[1].label))
        e = nearest_points(r.ring, p)[0]
        nums = dict(distance=d, limit=limits.PIERCE_MIN, waste=True, edge_at=[e.x, e.y])
        if d < limits.PIERCE_MIN - limits.UNDER:
            F.append(Finding("A2", "WARNING", f"Step {s.n}: the waterjet pierces {both(d)} from piece {r.label}'s edge. Pierce at least "
                             f"{inch(limits.PIERCE_MIN)} away in the waste and lead in, or the stone can chip there.",
                             [f"At {point(s.start)} (line {s.op.line}) the pierce is in the waste, {both(d)} from the nearest finished edge, "
                              f"piece {r.label}'s. A waterjet cut starts at a pierce {inch(limits.PIERCE_MIN)} or more away and comes to the "
                              "stone slowly (the shop, 2026-12-16)."],
                             piece=r.label, step=s.n, numbers=nums, at=s.start,
                             advice=f"Move the pierce {inch(limits.PIERCE_MIN)} or more into the waste and lead in to the edge."))
        else:
            ok.append((d, s, r))
    if ok and not F:
        d, s, r = min(ok, key=lambda t: (t[0], t[1].n))
        F.append(Finding("A2", "INFO", f"Every pierce in the waste is {inch(limits.PIERCE_MIN)} or more from a piece's edge: the nearest "
                         f"{both(d)} (step {s.n}, piece {r.label}).", piece=r.label, step=s.n,
                         numbers=dict(distance=d, limit=limits.PIERCE_MIN, waste=True)))
    if switch:
        ns = [s.n for s, _ in switch]
        bs = sorted({b.n for _, b in switch})
        F.append(Finding("A2", "INFO", f"{plural(len(ns), 'pierce stands', 'pierces stand')} on a blade cut's line, where the waterjet takes over from "
                         f"the blade: step {listing(ns)}, on the line of step {listing(bs)}. A switch: no distance is asked of it.",
                         numbers=dict(switch=True, steps=ns, blades=bs)))
    return F


def _blade_lines(job) -> list:
    """Task 65: where a pierce is the switch itself: [(blade step, its slot on the top face run on by SWITCH_NEAR past both
    ends, SWITCH_ON_LINE wider each side)]. A pierce in it stands on that blade cut's line, in its slot or just past the
    slot's end: the waterjet takes over from the blade there (the shop, 2026-12-17: "It is jsut normal fabrication
    process")."""
    if "blade lines" not in job._cache:
        out = []
        for s in job.st.steps:
            if not s.is_blade or not s.op.moves:
                continue
            first, last = s.op.moves[0], s.op.moves[-1]
            if math.dist(first.a, last.b) < 0.01:
                continue
            e = s.reach_top + limits.SWITCH_NEAR
            w = s.half + limits.SWITCH_ON_LINE
            parts = [band(mv.a, mv.b, e if mv is first else 0.0, e if mv is last else 0.0, w, w) for mv in s.op.moves if math.dist(mv.a, mv.b) > 0.01]
            if parts:
                out.append((s, unary_union(parts)))
        job._cache["blade lines"] = out
    return job._cache["blade lines"]


def _straight_edges(poly):
    """The straight edges of an outline that are CLOSE_EDGE_MIN long or more, neighbours in one line joined."""
    c = list(poly.exterior.coords)
    merged = []
    for a, b in zip(c, c[1:]):
        if math.dist(a, b) < limits.CLOSE_EDGE_MIN:
            continue
        if merged:
            p, q = merged[-1]
            if math.dist(q, a) < 1e-6:
                u, v = (q[0] - p[0], q[1] - p[1]), (b[0] - a[0], b[1] - a[1])
                if abs(u[0] * v[1] - u[1] * v[0]) / (math.hypot(*u) * math.hypot(*v)) < 0.003:
                    merged[-1] = (p, b)
                    continue
        merged.append((a, b))
    return merged


def _facing(e1, e2):
    """Two edges that run side by side: their gap at both ends of the stretch, and the stretch on each."""
    (a, b), (c, d) = e1, e2
    L1 = math.dist(a, b)
    u, v = unit(a, b), unit(c, d)
    if abs(u[0] * v[1] - u[1] * v[0]) > limits.CLOSE_PARALLEL:
        return None
    t0 = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
    t1 = (d[0] - a[0]) * u[0] + (d[1] - a[1]) * u[1]
    lo, hi = max(0.0, min(t0, t1)), min(L1, max(t0, t1))
    if hi - lo < limits.CLOSE_MIN_OVERLAP:
        return None
    line2 = LineString([c, d])
    p_lo, p_hi = (a[0] + u[0] * lo, a[1] + u[1] * lo), (a[0] + u[0] * hi, a[1] + u[1] * hi)
    g_lo, g_hi = line2.distance(Point(p_lo)), line2.distance(Point(p_hi))
    if min(g_lo, g_hi) > limits.CLOSE_LOOK:
        return None
    q_lo, q_hi = line2.interpolate(line2.project(Point(p_lo))), line2.interpolate(line2.project(Point(p_hi)))
    ends = sorted([(g_lo, p_lo, (q_lo.x, q_lo.y)), (g_hi, p_hi, (q_hi.x, q_hi.y))], key=lambda e: e[0])
    return dict(gap=min(g_lo, g_hi), gap_max=max(g_lo, g_hi), side=hi - lo, seg=(p_lo, p_hi), seg2=((q_lo.x, q_lo.y), (q_hi.x, q_hi.y)),
                narrow=[list(ends[0][1]), list(ends[0][2])], wide=[list(ends[1][1]), list(ends[1][2])])


def _makers(seg, blades) -> dict:
    """The blade passes that make this edge: {step: inches of the edge it makes}. A pass makes the edge where its line
    runs half the slot's width from it (within PASS_ON): the side of its slot is the edge (Task 51)."""
    a, b = seg
    L = math.dist(a, b)
    n = max(2, int(L / limits.PASS_SAMPLE) + 1)
    pts = [Point(a[0] + (b[0] - a[0]) * k / (n - 1), a[1] + (b[1] - a[1]) * k / (n - 1)) for k in range(n)]
    out = {}
    for s, line in blades:
        hits = sum(1 for q in pts if abs(line.distance(q) - s.half) <= limits.PASS_ON)
        if hits:
            out[s.n] = L * hits / n
    return out


def _pass_gap(seg, seg2, s1, l1, s2, l2) -> tuple | None:
    """How far apart two passes run where each makes its own edge: (least, most), measured at the points along the first
    edge where its pass makes it and the other pass makes the facing edge across from it."""
    a, b = seg
    other = LineString(seg2)
    n = max(2, int(math.dist(a, b) / limits.PASS_SAMPLE) + 1)
    gaps = []
    for k in range(n):
        q = Point(a[0] + (b[0] - a[0]) * k / (n - 1), a[1] + (b[1] - a[1]) * k / (n - 1))
        q2 = other.interpolate(other.project(q))
        if abs(l1.distance(q) - s1.half) <= limits.PASS_ON and abs(l2.distance(q2) - s2.half) <= limits.PASS_ON:
            gaps.append(abs(l2.distance(q) - l1.distance(q)))
    return (min(gaps), max(gaps)) if gaps else None


def _trims(r1, r2, bad, on_1, on_2, seps, side) -> str:
    """Task 73: A3's sentence for two passes whose slots overlap: what the later one does. 'Step 7 trims only 1/16" to 5/32"
    off A's left edge, for 26 11/16", right beside step 1's open slot: the blade has stone on one side only and can slide
    off.' (The shop, 2026-12-22, on a program whose first slot had been open since before a pause.)"""
    lo, hi = seps
    if hi - lo < 0.02:
        much = f"only {inch(lo)}" if lo >= 1 / 32 else inch(lo)                   # "under 1/32" says it itself
    else:
        much = f"only {inch(lo)} to {inch(hi)}" if lo >= 1 / 32 else f"up to {inch(hi)}"
    tail = "the blade has stone on one side only and can slide off."
    if max(on_1) > max(on_2):
        r, late, first, seg = r1, on_1, on_2, "seg"
    else:
        r, late, first, seg = r2, on_2, on_1, "seg2"
    edge = f"{r.label}'s {_ring_side(r.poly, _mid(*max(bad, key=lambda f: f['side'])[seg]))} edge"
    if min(late) > max(first):                           # every pass of the one edge comes after every pass of the other
        slots = f"step {first[0]}'s open slot" if len(first) == 1 else f"the open slots of steps {listing(first)}"
        who = f"Step {late[0]} trims" if len(late) == 1 else f"Steps {listing(late)} trim"
        return f"{who} {much} off {edge}, for {inch(side)}, right beside {slots}: {tail}"
    every = sorted(set(on_1) | set(on_2))
    return (f"Steps {listing(every)} run side by side along {edge}, for {inch(side)}, {much.replace('only ', '')} apart: the later one of two "
            f"passes trims {much}, right beside an open slot: {tail}")


def a3(job) -> list:
    """Pieces too close for two blade cuts. Task 51 (the shop, 2026-12-16: common cuts are "not a critical warning but
    agent can make a regular note"): one pass whose slot makes the edges of both pieces is a common cut, a NOTE; two
    passes keep their levels, and the words say which steps they are and how far apart they run. Task 73: where the passes
    of one edge run after a pause that took the other piece off the table, it is too close to nothing. Two passes whose
    slots overlap stay CRITICAL whoever is off the table: the second runs beside an open slot, with stone on one side only."""
    F = []
    st, m = job.st, job.machine
    P = st.pieces
    cuts = [(s.is_blade, LineString(s.pts).buffer(limits.CLOSE_TOOL_REACH), s.n) for s in st.steps if s.kind != "pierce" and len(s.pts) > 1]
    blades = [(s, LineString(s.pts)) for s in st.steps if s.is_blade and len(s.pts) > 1]
    lines = {s.n: line for s, line in blades}
    steps_by = {s.n: s for s, _ in blades}
    blockers = [r.poly.buffer(-0.01) for r in P]

    def blade_on(seg):
        line = LineString(seg)
        return sum(on for on in (z.intersection(line).length for is_blade, z, _ in cuts if is_blade) if on > limits.CLOSE_TOOL_MIN)

    def alone(r1, r2, f):                                # Task 73: one edge is cut only once the other piece is off the table
        for other, seg in ((r2, f["seg"]), (r1, f["seg2"])):
            line = LineString(seg)
            ns = [n for is_blade, z, n in cuts if is_blade and z.intersection(line).length > limits.CLOSE_TOOL_MIN]
            if ns and all(st.is_gone(other, n) for n in ns):
                return True
        return False
    seamed = {frozenset((sm["a"], sm["b"])) for sm in seams(job)}         # Task 70: a technical seam's own slot is no finding
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            if P[i].poly.distance(P[j].poly) > limits.CLOSE_LOOK or frozenset((P[i].label, P[j].label)) in seamed:
                continue
            rows = []
            for e1 in _straight_edges(P[i].poly):
                for e2 in _straight_edges(P[j].poly):
                    f = _facing(e1, e2)
                    if not f:
                        continue
                    between = LineString([_mid(*f["seg"]), _mid(*f["seg2"])])
                    if any(q.intersects(between) for q in blockers):
                        continue         # another piece, or the two themselves, lies between: not facing edges
                    f["blade"] = min(blade_on(f["seg"]), blade_on(f["seg2"]))
                    m1, m2 = _makers(f["seg"], blades), _makers(f["seg2"], blades)
                    f["passes"] = (sorted(k for k, v in m1.items() if v >= limits.CLOSE_MIN_BLADE),
                                   sorted(k for k, v in m2.items() if v >= limits.CLOSE_MIN_BLADE))
                    f["common"] = sorted(set(f["passes"][0]) & set(f["passes"][1]))
                    g = f["gap"]
                    if f["common"]:
                        f["verdict"] = "common"
                    elif abs(g - m.blade_kerf) < limits.CLOSE_SHARED_TOL and f["gap_max"] - g < limits.CLOSE_SHARED_EVEN:
                        f["verdict"] = "common" if f["blade"] >= limits.CLOSE_MIN_BLADE else None
                    elif f["blade"] < limits.CLOSE_MIN_BLADE:
                        f["verdict"] = None
                    elif g < 2 * m.blade_kerf - limits.CLOSE_OVERLAP_TOL:
                        f["verdict"] = "overlap"
                    elif (g < limits.CLOSE_WARNING and f["side"] >= limits.CLOSE_MIN_SIDE and f["blade"] >= limits.CLOSE_MIN_SHARE * f["side"]
                          and not (st.stops and alone(P[i], P[j], f))):
                        f["verdict"] = "tight"
                    else:
                        f["verdict"] = None
                    rows.append(f)
            bad = sorted((f for f in rows if f["verdict"] in ("overlap", "tight")), key=lambda f: (f["gap"], -f["side"]))
            a, b = P[i].label, P[j].label
            if bad:
                lo, hi = min(f["gap"] for f in bad), max(f["gap_max"] for f in bad)
                side, blade = sum(f["side"] for f in bad), sum(f["blade"] for f in bad)
                apart = (against(lo, limits.CLOSE_WARNING) if hi - lo < 0.02           # Task 59: the decimal where the fraction
                         else f"{inch(lo)} to {against(hi, limits.CLOSE_WARNING)}")    # would read as the limit itself
                overlap = any(f["verdict"] == "overlap" for f in bad)
                on_a = sorted({k for f in bad for k in f["passes"][0]})
                on_b = sorted({k for f in bad for k in f["passes"][1]})
                seps = []
                for f in bad:
                    for k1 in f["passes"][0]:
                        for k2 in f["passes"][1]:
                            got = _pass_gap(f["seg"], f["seg2"], steps_by[k1], lines[k1], steps_by[k2], lines[k2])
                            if got:
                                seps += list(got)
                if len(on_a) == 1 and len(on_b) == 1:
                    which = f"steps {listing(sorted(on_a + on_b))}"
                else:
                    which = f"step{'s' if len(on_a) > 1 else ''} {listing(on_a)} along {a}'s edge and step{'s' if len(on_b) > 1 else ''} {listing(on_b)} along {b}'s"
                lines_out = [f"{both(f['gap'])}" + (f" to {both(f['gap_max'])}" if f["gap_max"] - f["gap"] > 0.02 else "") + f" apart, side by side for "
                             f"{both(f['side'])}, the blade on both edges along {both(f['blade'])}"
                             + (f"; {a}'s edge cut by step {listing(f['passes'][0])}, {b}'s by step {listing(f['passes'][1])}"
                                if f["passes"][0] and f["passes"][1] else "")
                             + (": the two slots overlap" if f["verdict"] == "overlap" else "") + "." for f in bad]
                named = bool(on_a and on_b and seps)
                if named:
                    s_lo, s_hi = min(seps), max(seps)
                    gap_words = ((inch(s_lo) if s_lo < 1 / 32 else f"about {inch(s_lo)}") if s_hi - s_lo < 0.02
                                 else f"{inch(s_lo)} to {inch(s_hi)}")
                    lines_out.append(f"The two passes run {dec(s_lo)}" + (f" to {dec(s_hi)}" if s_hi - s_lo >= 0.0005 else "") + " apart.")
                    if not overlap:                  # Task 59: the stone left between the two slots, the point of the warning
                        k_ = m.blade_kerf
                        lines_out.append(f"So the stone left between the two slots is {both(max(0.0, s_lo - k_))}"
                                         + (f" to {both(max(0.0, s_hi - k_))}" if s_hi - s_lo >= 0.0005 else "") + ".")
                if overlap and named:
                    title = _trims(P[i], P[j], bad, on_a, on_b, (s_lo, s_hi), side)
                    lines_out.insert(0, f"Pieces {a} and {b} are {apart} apart for {inch(side)}, and {PROGRAMMER} cuts each edge with its own pass "
                                     f"({which}), {gap_words} apart: the second runs with part of the blade in the first one's slot. A common "
                                     f"cut would be one pass, with the pieces {dec(m.blade_kerf)}\" apart.")
                elif overlap:
                    title = (f"Pieces {a} and {b} are {apart} apart for {inch(side)} with a blade cut along both edges: under {inch(2 * m.blade_kerf)} "
                             f"the two slots overlap, and the blade has stone on one side only.")
                elif named:
                    title = (f"Pieces {a} and {b} are {apart} apart for {inch(side)}, each edge cut by its own pass ({which}, {gap_words} apart): "
                             f"under {inch(limits.CLOSE_WARNING)}, so little stone is left between the two slots.")
                else:
                    title = (f"Pieces {a} and {b} are {apart} apart for {inch(side)} with a blade cut along both edges: under {inch(limits.CLOSE_WARNING)}, "
                             f"so little stone is left between the two slots.")
                lines_out.append(f"One blade is {dec(m.blade_kerf)} wide; two slots need {dec(2 * m.blade_kerf)}. Limit {inch(limits.CLOSE_WARNING)} "
                                 f"along {inch(limits.CLOSE_MIN_SIDE)} or more.")
                narrow = min(bad, key=lambda f: f["gap"])["narrow"]
                wide = max(bad, key=lambda f: f["gap_max"])["wide"]
                F.append(Finding("A3", "CRITICAL" if overlap else "WARNING", title, lines_out, piece=f"{a}, {b}",
                                 numbers=dict(gap=lo, gap_max=hi, side=side, blade=blade, limit=limits.CLOSE_WARNING, narrow=narrow, wide=wide,
                                              steps=[on_a, on_b], passes_apart=([min(seps), max(seps)] if seps else None)),
                                 at=_mid(_mid(*bad[0]["seg"]), _mid(*bad[0]["seg2"]))))
            for f in rows:
                if f["verdict"] == "common":
                    k = f["common"]
                    by = f"one blade pass, step {listing(k)}" if k else "one blade pass"
                    F.append(Finding("A3", "NOTE", f"{a} and {b} are cut by {by} (a common cut).",
                                     [f"{both(f['gap'])} apart for {both(f['side'])}: one blade's width ({dec(m.blade_kerf)}), so one pass makes "
                                      "both edges."],
                                     piece=f"{a}, {b}", step=(k[0] if k else None), numbers=dict(gap=f["gap"], side=f["side"], steps=k), at=_mid(*f["seg"])))
    return F


def _grid_free(region, bounds, res):
    x0, y0, x1, y1 = bounds
    xs, ys = np.arange(x0 + res / 2, x1, res), np.arange(y0 + res / 2, y1, res)
    X, Y = np.meshgrid(xs, ys)
    return shapely.contains_xy(region, X.ravel(), Y.ravel()).reshape(Y.shape), xs, ys


def _best_rect(free, xs, ys, need, res):
    """The largest free rectangle parallel to the table with sides of at least `need`, either way round:
    (area, x, y, width, height) or None."""
    H, W = free.shape
    heights = np.zeros(W, dtype=int)
    best = None
    for r in range(H):
        heights = np.where(free[r], heights + 1, 0)
        stack = []
        for c in range(W + 1):
            h = int(heights[c]) if c < W else 0
            start = c
            while stack and stack[-1][1] >= h:
                st, hh = stack.pop()
                w_in, h_in = (c - st) * res, hh * res
                if hh and max(w_in, h_in) >= need[0] and min(w_in, h_in) >= need[1]:
                    if best is None or w_in * h_in > best[0]:
                        best = (w_in * h_in, float(xs[st]) - res / 2, float(ys[r]) + res / 2 - h_in, w_in, h_in)
                start = st
            stack.append((start, h))
    return best


def a4(job) -> list:
    """Save the left-over: a blade cut must not run into a piece of the slab that could be kept. Task 73 (the shop,
    2026-12-22: "it has so many noise and fake warnings"): one finding for a left-over, at its highest level: the step that
    spoils most of it, the others named. A slot into a part of the slab that is off the table since a pause spoils nothing. Task 74
    (the shop, the same day: "No, only a note on the sheet"): slots that only run into it, with LEFTOVER_STAYS of it or more in one
    piece after them, are a NOTE."""
    st, m, lay = job.st, job.machine, job.lay
    need, res = limits.LEFTOVER, limits.LEFTOVER_GRID
    words = f"{inch(need[0])} × {inch(need[1])}"
    if lay.slab is None:
        return [Finding("A4", "INFO", "The left-over cannot be measured: the layout has no slab outline.")]
    taken = [r.poly.buffer(m.blade_kerf) for r in st.pieces] + [r.poly.buffer(limits.LEFTOVER_KEEP) for r in job.not_cut()]
    region = lay.slab.buffer(-limits.LEFTOVER_EDGE)
    if taken:
        region = region.difference(unary_union(taken))
    free, xs, ys = _grid_free(region, lay.slab.bounds, res)
    pot = _best_rect(free, xs, ys, need, res)
    if pot is None:
        return [Finding("A4", "INFO", f"Nothing of {words} or more is left on this slab.")]
    blade, other = [], []
    for s in st.steps:
        if s.is_blade:
            body, runs = s.slot()
            if body is not None:
                z = unary_union([body] + runs).buffer(limits.LEFTOVER_CUT)
                off = st.place_by(s.n)
                blade.append((s, z if off is None else z.difference(off)))
        elif s.kind == "jet" and len(s.pts) > 1:
            other.append(LineString(s.pts).buffer(m.jet_line + limits.LEFTOVER_CUT))
        elif s.kind == "pierce":
            other.append(Point(s.start).buffer(0.15))
    cut = [z for _, z in blade] + other
    free2, _, _ = _grid_free(region.difference(unary_union(cut)) if cut else region, lay.slab.bounds, res)
    act = _best_rect(free2, xs, ys, need, res)
    _, x, y, w, h = pot
    inner = box(x, y, x + w, y + h).buffer(-limits.LEFTOVER_INSIDE)
    saved = f"{inch(w)} × {inch(h)}"
    left = f"{inch(act[3])} × {inch(act[4])}" if act else f"nothing of {words} or more"
    place = f"its lower left corner at {point((x, y))}"
    F = []
    keeps = act is not None and act[0] >= pot[0] - 0.5 * res * res      # the cuts leave a left-over of the same size: nothing lost
    hits = []                            # every blade cut that runs into it: (the cut itself crosses it, how far, step, where)
    for s, z in blade:
        g = z.intersection(inner)
        if g.area > limits.LEFTOVER_HIT and not keeps:
            b = g.bounds
            run = max(b[2] - b[0], b[3] - b[1])
            # through: the cut itself crosses the left-over, not only the blade's overrun
            hits.append((run > s.reach_top + limits.LEFTOVER_CUT, run, s, _at(g)))
    if hits:
        through, run, s, at = max(hits, key=lambda t: (t[0], round(t[1], 3), -t[2].n))         # the step that spoils most
        rest = sorted((t for t in hits if t[2] is not s), key=lambda t: t[2].n)
        what = f"cuts {inch(run)} through it" if through else f"runs {inch(run)} into it"
        lines = [f"The left-over: {dec(w)} × {dec(h)}, {place}. A left-over of {words} or more is worth saving: the blade should stop "
                 "before it and the waterjet finish the cut."]
        stays = act[0] / pot[0] if act else 0.0
        little = not through and stays >= limits.LEFTOVER_STAYS
        for t, r_, q, _ in sorted(hits, key=lambda t: t[2].n):
            lines.append(f"Step {q.n} ({_cut_words(job, q)}): {both(r_)} into it, "
                         + (f"more than the blade runs past the end of a cut ({both(q.reach_top)}): the cut itself crosses it, and a big piece "
                            "is spoiled (the shop, 2026-12-16)." if t else "the blade's slot past the end of the cut."))
        if little:
            lines.append(f"No cut goes through it, and {math.floor(100 * stays + 1e-6)}% of it stays in one piece: a note, no warning (the shop, 2026-12-22).")
        F.append(Finding("A4", "CRITICAL" if through else "NOTE" if little else "WARNING",
                         f"Left-over {saved}: step {s.n} {what}{_spoil_too(rest)}. {cap(left)} stays in one piece.", lines,
                         piece=", ".join(s.labels), step=s.n,
                         numbers=dict(width=w, height=h, x=x, y=y, into=run, left=(list(act[3:5]) if act else None),
                                      left_at=(list(act[1:3]) if act else None), stays=round(stays, 4), others=[t[2].n for t in rest],
                                      **({"overrun": s.reach_top} if through else {})),
                         at=at))
    if not F and keeps:
        F.append(Finding("A4", "INFO", f"A left-over of {saved} can be saved ({place}), and the cuts leave one of that size.",
                         numbers=dict(width=w, height=h, x=x, y=y, left=list(act[3:5]), left_at=list(act[1:3])), at=(x + w / 2, y + h / 2)))
    elif not F:
        F.append(Finding("A4", "INFO", f"A left-over of {saved} can be saved ({place}). No blade cut runs into it.",
                         numbers=dict(width=w, height=h, x=x, y=y), at=(x + w / 2, y + h / 2)))
    return F


def _spoil_too(rest) -> str:
    """Task 73: ' (steps 10 and 14 run 3 3/4" into it too)': the other steps that run into the same left-over."""
    says = []
    for through in (True, False):
        mine = [(q.n, run) for t, run, q, _ in rest if t is through]
        if not mine:
            continue
        ns, runs = [n for n, _ in mine], sorted({inch(r) for _, r in mine})
        far = max(r for _, r in mine)
        verb = ("cuts" if len(ns) == 1 else "cut") if through else ("runs" if len(ns) == 1 else "run")
        says.append(f"{steps_words(ns)} {verb} {'' if len(runs) == 1 else 'up to '}{inch(far)} {'through' if through else 'into'} it")
    return f" ({', '.join(says)} too)" if says else ""


def _cut_words(job, s) -> str:
    """'down from the slab's top edge to B': which way a blade cut runs, from where to where (Task 51, A4)."""
    d = s.dir
    way = "" if d is None else (("up" if d[1] > 0 else "down") if abs(d[1]) >= abs(d[0]) else ("right" if d[0] > 0 else "left"))
    slab = job.lay.slab
    to = listing(s.labels)
    if slab is not None and s.where in ("from the slab edge", "edge to edge"):
        a = _side(slab, s.start)
        frm = f"from the slab's {a} edge" if a != "inner" else "from the slab's edge"
        if s.where == "edge to edge":
            e = _side(slab, s.end)
            return " ".join(x for x in (way, frm, f"to its {e} edge" if e != "inner" else "to its edge") if x)
        return " ".join(x for x in (way, frm, f"to {to}" if to else "") if x)
    if slab is not None and s.where == "out to the slab edge":
        e = _side(slab, s.end)
        return " ".join(x for x in (way, f"from {to}" if to else "", f"out to the slab's {e} edge" if e != "inner" else "out to the slab's edge") if x)
    return " ".join(x for x in (way, f"along {to}" if to else "") if x) or "through the stone"


def a7(job) -> list:
    """No open lines: every end of a line on the piece layers meets another end."""
    F = []
    ends = list(job.lay.loose_ends)
    used = set()
    for i, e in enumerate(ends):
        if i in used:
            continue
        mate = next((j for j, o in enumerate(ends) if j > i and j not in used and e["to"] is not None and o["to"] is not None
                     and math.dist(e["to"], o["at"]) < 1e-9 and math.dist(o["to"], e["at"]) < 1e-9), None)
        if mate is not None:
            used.add(mate)
            F.append(Finding("A7", "WARNING", f"An outline in the layout is open: a gap of {inch(e['gap'])} between {point(e['at'])} and {point(ends[mate]['at'])}.",
                             [f"Two lines end {both(e['gap'])} apart and meet no other line. An open outline cannot be cut all the way round."
                              + (" It was closed for the checks." if e["gap"] <= 0.5 else "")],
                             numbers=dict(gap=e["gap"]), at=_mid(e["at"], ends[mate]["at"])))
        elif e["on_line"]:
            F.append(Finding("A7", "WARNING", f"A line in the layout ends on the middle of another line at {point(e['at'])}: no corner there.",
                             ["Its end meets no other end. Every outline should be one closed chain of lines and arcs."], at=e["at"]))
        else:
            gap = e["gap"]
            F.append(Finding("A7", "WARNING", f"A line in the layout has an open end at {point(e['at'])}"
                             + (f": the nearest other end is {inch(gap)} away." if gap is not None else "."),
                             ["Its end meets no other end" + (f" ({both(gap)} to the nearest)." if gap is not None else ".")],
                             numbers=dict(gap=gap), at=e["at"]))
    if job.lay.loose_more:
        F.append(Finding("A7", "WARNING", f"The layout has {job.lay.loose_more} more open ends, not listed one by one.", []))
    n = len(job.lay.segs)
    rem = len(getattr(job.lay, "slab_loose", []) or [])
    if not F and n:
        F.append(Finding("A7", "INFO", f"No open line on a piece: {plural(n, 'line or arc', 'lines and arcs')} on the piece layers; the only open "
                         f"{'end is' if rem == 1 else 'ends are'} in the remnant's own drawing ({plural(rem, 'end')} on its outline and the boxes on it)."
                         if rem else f"No open line: {plural(n, 'line or arc', 'lines and arcs')} on the piece layers, every end meets another end."))
    return F


def _side(slab, q):
    x0, y0, x1, y1 = slab.bounds
    d = {"left": abs(q[0] - x0), "right": abs(q[0] - x1), "bottom": abs(q[1] - y0), "top": abs(q[1] - y1)}
    k = min(d, key=d.get)
    return k if d[k] < limits.EDGE_SIDE else "inner"


def _side_words(side):
    return "an edge inside the slab outline" if side == "inner" else f"the {side} edge of the slab"


def _piece_gaps(job):
    """For each piece: its closest point to the slab outline, and the stretches of its outline within EDGE_NEAR of it."""
    slab = job.lay.slab
    ring = slab.exterior
    out = {}
    for r in job.st.pieces:
        ext = r.ring
        p, q = nearest_points(ext, ring)
        n = max(2, int(ext.length / limits.EDGE_STEP))
        pts = [ext.interpolate(i * ext.length / n) for i in range(n + 1)]
        dist = shapely.distance(np.array(pts, dtype=object), ring)
        runs, cur = [], None
        for i, (pt, dd) in enumerate(zip(pts, dist)):
            if dd < limits.EDGE_NEAR:
                if cur is None:
                    qq = nearest_points(ring, pt)[0]
                    cur = dict(s=i, lo=dd, side=_side(slab, (qq.x, qq.y)), lo_at=(pt.x, pt.y))
                if dd < cur["lo"]:
                    cur["lo"], cur["lo_at"] = dd, (pt.x, pt.y)
                cur["e"] = i
            elif cur is not None:
                runs.append(cur)
                cur = None
        if cur is not None:
            runs.append(cur)
        for c in runs:
            c["len"] = (c["e"] - c["s"]) * ext.length / n
            if c["e"] > c["s"]:          # the exact closest point of this stretch, not only of the points looked at
                part = shapely.ops.substring(ext, c["s"] * ext.length / n, c["e"] * ext.length / n)
                c["lo"] = part.distance(ring)
                near = nearest_points(part, ring)[0]
                c["lo_at"] = (near.x, near.y)
        out[r.label] = dict(d=p.distance(q), at=(p.x, p.y), side=_side(slab, (q.x, q.y)), runs=[c for c in runs if c["len"] >= 1.0])
    return out


def _piece_along(job, P, on):
    """Task 70: for each point P along a blade cut, the piece that lies along its slot (its outline within `on` of the
    cut's line: half the slot and EDGE_ON_PIECE), and the nearest point of that piece's edge. Returns (index of the piece
    in st.pieces or -1, the edge points)."""
    pieces = job.st.pieces
    pts = shapely.points(P)
    best = np.full(len(P), np.inf)
    who = np.full(len(P), -1)
    for i, r in enumerate(pieces):
        d = shapely.distance(pts, r.poly.exterior)
        closer = (d <= on) & (d < best)
        best[closer], who[closer] = d[closer], i
    Q = np.array(P, dtype=float)
    for i, r in enumerate(pieces):
        sel = who == i
        if sel.any():
            Q[sel] = shapely.get_coordinates(shapely.shortest_line(pts[sel], r.poly.exterior))[1::2]
    return who, Q


def a8(job) -> list:
    """A piece laid too close to the edge of the slab: the blade cuts its edge with stone on one side only. Task 70 (the
    shop, 2026-12-18: "Blade already left the actual piece and from that point we dont care if it is too close to slab
    outer edge"): only the stretch of a cut along which a piece lies (its edge within EDGE_ON_PIECE of the slot) counts,
    measured from that piece's edge to the slab's edge; the stretch over waste, before the piece or after it, counts for
    nothing. A WARNING under 3/8" (was 1/2"), a CRITICAL under 1/4", along EDGE_MIN_RUN or more."""
    st, m, lay = job.st, job.machine, job.lay
    slab = lay.slab
    if slab is None:
        return [Finding("A8", "INFO", "The distance to the slab's edge cannot be checked: the layout has no slab outline.")]
    c = np.asarray(slab.exterior.coords, dtype=float)
    A, B = c[:-1], c[1:]
    keep = np.hypot(*(B - A).T) > 1e-9
    A, B = A[keep], B[keep]
    V = B - A
    VL = np.hypot(V[:, 0], V[:, 1])
    inner = slab.buffer(1e-6)
    kerf = m.blade_kerf
    hits = []
    for s in st.steps:
        if not s.is_blade or len(s.pts) < 2:
            continue
        a, b = s.pts[0], s.pts[-1]
        L = math.dist(a, b)
        if L < 0.5:
            continue
        u = unit(a, b)
        n = int(L / limits.EDGE_STEP)
        ts = np.arange(n + 1) * L / n
        P = np.column_stack((a[0] + u[0] * ts, a[1] + u[1] * ts))
        # the nearest edge of the slab outline to every point along the cut
        W = P[:, None, :] - A[None, :, :]
        tt = np.clip((W * V[None, :, :]).sum(axis=2) / (VL ** 2)[None, :], 0.0, 1.0)
        D = np.hypot(*(np.moveaxis(W - tt[:, :, None] * V[None, :, :], 2, 0)))
        idx = D.argmin(axis=1)
        d = D[np.arange(len(P)), idx]
        cosang = np.minimum(1.0, np.abs(V[idx, 0] * u[0] + V[idx, 1] * u[1]) / VL[idx])
        along = np.degrees(np.arccos(cosang)) <= limits.EDGE_ALONG
        if not along.any():
            continue
        who, Q = _piece_along(job, P, kerf / 2 + limits.EDGE_ON_PIECE)
        cuts = along & (who >= 0)                    # along the slab's edge AND along a piece: the only stretch that counts
        if not cuts.any():
            continue
        inside = shapely.contains_xy(inner, P[:, 0], P[:, 1])
        stone = np.where(inside, d, -d) - kerf / 2          # the stone left outside the blade; under 0: part of the blade is off the slab
        q_in = shapely.contains_xy(inner, Q[:, 0], Q[:, 1])
        pd = shapely.distance(shapely.points(Q), slab.exterior) * np.where(q_in, 1.0, -1.0)    # the piece's edge to the slab's edge
        rows, gaps_, pts, qs, owners = stone[cuts], pd[cuts], P[cuts], Q[cuts], who[cuts]
        k = int(gaps_.argmin())
        if float(gaps_[k]) >= 1.0:
            continue
        step_len = L / n
        hit = dict(step=s, least=float(rows.min()), piece_gap=float(gaps_[k]), at=(float(pts[k][0]), float(pts[k][1])),
                   gap_at=(float(qs[k][0]), float(qs[k][1])), side=_side(slab, pts[k]), label=st.pieces[int(owners[k])].label,
                   off=min(L, float((rows < 0).sum()) * step_len), critical=min(L, float((gaps_ < limits.EDGE_CRITICAL).sum()) * step_len),
                   warning=min(L, float((gaps_ < limits.EDGE_WARNING).sum()) * step_len),
                   stone_at=float(rows[k]))
        hit["level"] = ("CRITICAL" if hit["critical"] >= limits.EDGE_MIN_RUN else "WARNING" if hit["warning"] >= limits.EDGE_MIN_RUN else None)
        hits.append(hit)
    gaps = _piece_gaps(job)
    F = []
    for h in hits:
        if not h["level"]:
            continue
        s = h["step"]
        label = h["label"] or None
        piece_gap, gap_at = h["piece_gap"], h["gap_at"]
        crit = h["level"] == "CRITICAL"
        limit = limits.EDGE_CRITICAL if crit else limits.EDGE_WARNING
        along = h["critical"] if crit else h["warning"]
        edge = f"{label}'s {h['side']} edge" if label and h["side"] != "inner" else f"{label}'s edge" if label else "a piece's edge"
        title = f"Step {s.n} cuts {edge} {against(max(piece_gap, 0.0), limit)} from the slab's edge"
        if crit:
            title += f", along {inch(round(along))}"
            if h["off"] >= limits.EDGE_OFF_SAY:
                title += f"; for {inch(round(h['off']))} part of the blade is off the slab"
            title += f". Limit {inch(limit)}."
        else:
            title += (f", along {inch(round(along))}, with {inch(max(h['stone_at'], 0.0))} of stone outside the blade there. "
                      f"Limit {inch(limit)}.")
        lines = [f"Along {both(along)} of this cut, where it cuts {edge}, the piece's edge is less than {inch(limit)} from the slab's edge: "
                 f"{both(piece_gap)} at the closest, at {point(gap_at)}. The least stone outside the blade there: {both(h['least'])}"
                 + (" (under 0: part of the blade is off the slab)" if h["least"] < 0 else "") + "."]
        if h["off"] >= limits.EDGE_OFF_SAY:
            lines.append(f"Part of the blade is off the slab along {both(h['off'])} of it.")
        lines.append(f"Only the stretch along a piece counts: what the blade does over waste, before the piece or after it, does not "
                     f"matter. The blade is {dec(kerf)} thick: with the piece closer than that to the slab's edge it has stone on one side only.")
        e = nearest_points(slab.exterior, Point(h["at"]))[0]
        e2 = nearest_points(slab.exterior, Point(gap_at))[0]
        F.append(Finding("A8", h["level"], title, lines, piece=label or "", step=s.n,
                         numbers=dict(along=along, least_stone=h["least"], stone_at=h["stone_at"], piece_gap=piece_gap, off_slab=h["off"],
                                      limit=limit, side=h["side"], edge_at=[e.x, e.y], gap_at=list(gap_at), gap_edge=[e2.x, e2.y]),
                         at=h["at"]))
    if F and lay.drawn_by_hand():
        F.append(Finding("A8", "NOTE", "The slab outline in this layout was drawn by hand (few points, round sizes): the real edge may be closer still.",
                         numbers=dict(points=len(slab.exterior.coords) - 1)))
    if not F:
        near = min(gaps.items(), key=lambda kv: kv[1]["d"], default=None)
        F.append(Finding("A8", "INFO", f"No blade cut along a piece runs closer than {inch(limits.EDGE_WARNING)} to the slab's edge"
                         + (f". The closest piece edge to the slab's edge: {both(near[1]['d'])} (piece {near[0]})." if near else "."),
                         numbers=dict(closest=(near[1]["d"] if near else None))))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# all of them
# ---------------------------------------------------------------------------------------------------------------------
def _part_words(slab, g) -> str:
    """Where a part of the slab lies: 'the top strip', 'the left part of the slab (58 5/16" × 73 3/8")'."""
    x0, y0, x1, y1 = slab.bounds
    b = g.bounds
    w, h = b[2] - b[0], b[3] - b[1]
    fx, fy = ((b[0] + b[2]) / 2 - x0) / (x1 - x0), ((b[1] + b[3]) / 2 - y0) / (y1 - y0)
    wide, tall = w >= 0.9 * (x1 - x0), h >= 0.9 * (y1 - y0)
    if wide and not tall:
        side = "top" if fy > 0.5 else "bottom"
    elif tall and not wide:
        side = "left" if fx < 0.5 else "right"
    else:
        up, across = ("upper" if fy > 0.55 else "lower" if fy < 0.45 else ""), ("left" if fx < 0.45 else "right" if fx > 0.55 else "")
        side = " ".join(x for x in (up, across) if x) or "middle"
    return f"the {side} strip" if _is_strip(g) else f"the {side} part of the slab ({size(w, h)})"


def _is_strip(g) -> bool:
    b = g.bounds
    w, h = b[2] - b[0], b[3] - b[1]
    return max(w, h) >= 3 * min(w, h)


def pause_lines(job) -> list:
    """Task 73: what the operator does at each pause of the program, for the report, the sheet ("For the operator") and the
    message; no level: it is no finding. A pause is a stop the CNC programmer put in ("Remove leftover - Paused - Press
    Cycle Start to continue"): stone comes off the table there, and later slots may run into its place. [dict(after, line,
    said, text, pieces: the letters taken off, parts: the stone as polygons, into: [[step, how far, letter or None]])]."""
    st, slab = job.st, job.lay.slab if job.lay is not None else None
    out, before = [], []
    for stop in st.stops:
        parts = [g for g in stop.parts if not any(g.intersection(q).area > 0.5 * g.area for q in before)]
        before += parts
        head = (f"Pause after step {stop.after}" if stop.after else "Pause before step 1") + (f" (\"{clean(stop.pause.said, 60)}\")" if stop.pause.said else "")
        row = dict(after=stop.after, line=stop.pause.line, said=clean(stop.pause.said, 60), pieces=[], parts=parts, into=[])
        out.append(row)
        if not parts:
            row["text"] = f"{head}: every part of the slab is cut again later, so nothing comes off the table there." if slab is not None else f"{head}."
            continue
        whole = unary_union(parts)
        gone_ = [r for r in st.pieces if r.poly.intersection(whole).area > 0.5 * r.poly.area]
        row["pieces"] = labels = [r.label for r in gone_]
        drops = [c.poly for c in st.cutouts]
        waste = [g for g in parts if g.area >= limits.PAUSE_SAY and not any(g.intersection(r.poly).area > 0.5 * g.area for r in gone_)
                 and not any(g.intersection(d).area > 0.5 * g.area for d in drops)]
        into = []                                        # the later slots into its place: into a piece's, else into the stone named
        for s in st.steps[stop.after:]:
            body, runs = s.slot()
            if body is None:
                continue
            slot = unary_union([body] + runs)
            for r in gone_:
                hit = slot.intersection(r.poly.buffer(-limits.SLOT_SHRINK))
                if hit.area > limits.SLOT_INTO:
                    into.append([s.n, _extent(hit, s.dir or (1.0, 0.0)), r.label])
        if labels:
            them = "it" if len(labels) == 1 else "them"
            total = sum(g.area for g in waste)
            if not waste:
                beside = ""
            elif len(waste) == 1 or waste[0].area >= 0.5 * total:
                beside = f" and the {'strip' if _is_strip(waste[0]) else 'left-over'} beside {them}"
            else:
                beside = f" and the {'strips' if all(_is_strip(g) for g in waste) else 'stone'} beside {them}"
            what = listing(labels) + beside
        else:
            big = [g for g in waste if g.area >= 0.25 * waste[0].area][:3] if waste else parts[:1]
            what = listing(_part_words(slab, g) for g in big)
            for s in st.steps[stop.after:]:
                body, runs = s.slot()
                if body is not None:
                    hit = unary_union([body] + runs).intersection(unary_union(big))
                    if hit.area > limits.SLOT_INTO:
                        far = _extent(hit, s.dir or (1.0, 0.0))
                        if far >= 1 / 32:
                            into.append([s.n, far, None])
        row["into"] = into
        text = f"{head}: take {what} off the table."
        if into:
            ns = sorted({n for n, _, _ in into})
            far = max(d for _, d, _ in into)
            whose = sorted({w for _, _, w in into if w}, key=lambda x: (len(x), x))
            place = ("its place" if len(big) == 1 else "their place") if not whose else f"{whose[0]}'s place" if len(whose) == 1 else f"the place of {listing(whose)}"
            text += (f" {cap(steps_words(ns))} {'runs' if len(ns) == 1 else 'run'} {'' if len({inch(d) for _, d, _ in into}) == 1 else 'up to '}{inch(far)} "
                     f"into {place}.")
        starts = [s.n for s in st.steps[stop.after:] if s.kind in ("jet", "pierce") and whole.buffer(limits.PAUSE_RIM).contains(Point(s.start))
                  and s.starts_in != "slot"]
        if starts:
            text += f" {cap(steps_words(starts))} {'starts' if len(starts) == 1 else 'start'} there."
        row["text"] = text
    return out


def blade_note(job) -> list:
    """Task 53: the blade the checks use. Read from the CAM's drawing (.asd): the usual one is INFO; another blade a
    NOTE, with its numbers and the usual ones, and the checks use it. No .asd, or no blade in it: the usual numbers."""
    b = job.blade or {}
    usual_r, usual_k = (b.get("usual") or [None, None])[:2]
    usual = f"{usual_k:g}\" kerf, {usual_r:g}\" radius" if usual_r else "the usual numbers"     # Task 59: the decimal (1/32 cannot tell 0.135 from 1/8)
    if b.get("source") != "asd":
        why = "no .asd" if not b.get("asd") else f"no blade in {poss(PROGRAMMER)} .asd"
        return [Finding("P9", "INFO", f"Blade: the usual numbers ({why}): {(b.get('kerf') or 0):g}\" kerf, {(b.get('radius') or 0):g}\" radius.",
                        numbers=dict(blade=b))]
    same = usual_r is not None and abs(b["radius"] - usual_r) <= 0.0005 and abs(b["kerf"] - usual_k) <= 0.0005
    words = f"{clean(b['name'], 40)}, kerf {b['kerf']:g}\", radius {b['radius']:g}\""
    if same:
        return [Finding("P9", "INFO", f"Blade in {poss(PROGRAMMER)} file: {words}, the usual one.", numbers=dict(blade=b))]
    return [Finding("P9", "NOTE", f"Blade in {poss(PROGRAMMER)} file: {words} (usual: {usual}). The checks use {poss(PROGRAMMER)}.",
                    [f"Read from the CAM's drawing (.asd), {b.get('how') or 'its record'}. The slot's reach past each cut, the "
                     "pieces too close (A3), the slab's edge (A8) and every other blade distance use it."], numbers=dict(blade=b))]


def layout_notes(job) -> list:
    """What the layout itself says that the report should carry."""
    F = []
    lay = job.lay
    if lay.problem:
        F.append(Finding("LAYOUT", "NOTE", lay.problem[0].upper() + lay.problem[1:] + ".",
                         ["The checks that need the pieces ran on what could be read of the layout, and say nothing about the rest."]))
    if lay.slab_problem:
        F.append(Finding("LAYOUT", "NOTE", lay.slab_problem[0].upper() + lay.slab_problem[1:] + ".",
                         ["The checks that need the slab's edge say so where they could not run."]))
    if lay.unknown:
        kinds = [f"{n} {clean(kind, 20)} on layer {clean(layer, 20)}" for (kind, layer), n in sorted(lay.unknown.items())]
        F.append(Finding("LAYOUT", "NOTE", f"The layout has shapes on the piece layers that the reader does not draw: {listing(kinds)}.",
                         ["They were left out of every check."]))
    from cnc.layout import TEMPLATE_EDGE_LAYERS
    for r in job.st.pieces:                  # Task 71: a piece the CNC programmer left on the template program's layer
        on = sorted({str(e.layer) for e in r.outline.edges if str(getattr(e, "layer", "")).upper() in TEMPLATE_EDGE_LAYERS})
        if on:
            F.append(Finding("LAYOUT", "INFO", f"{name(r, True)} is drawn on the layer {listing(clean(x, 30) for x in on)}, by the template program; "
                             "the program cuts round it, so it is read as a piece.", piece=r.label, at=r.outline.at))
    for r in job.st.cutouts:                 # Task 51: a hole cut on its own, and a cut-out read on the template's layer
        if r.parent is None:
            F.append(Finding("LAYOUT", "INFO", f"{name(r, True)}: a hole cut on its own.",
                             ["No piece holds it in this layout. It is cut by the waterjet alone, from a pierce inside it, with the jet "
                              "offset into it: it is the drop, not a piece."], piece=r.label, at=r.outline.at))
        elif getattr(r.outline, "layer", None):
            F.append(Finding("LAYOUT", "INFO", f"{name(r, True)} in piece {r.parent.label} is read on the layer {clean(r.outline.layer, 30)}, "
                             "drawn by the template program; the waterjet cuts round it.",
                             ["Its lines are not on the piece layers of the layout, so it is read from that layer only because it lies "
                              "inside a piece and the waterjet cuts round it."], piece=r.label, at=r.outline.at))
    for g in getattr(lay, "frames", None) or []:     # Task 65: an outline drawn round the pieces that is no stone to cut
        b = g.bounds
        F.append(Finding("LAYOUT", "NOTE", f"An outline of {size(b[2] - b[0], b[3] - b[1])} drawn round the pieces is taken for a frame, not for a "
                         "piece: no cut runs along it and it does not fit on the slab.",
                         ["What it holds are the pieces. Read as a piece, it made every piece its cut-out and every cut a slot into it."],
                         numbers=dict(frame=[b[2] - b[0], b[3] - b[1]])))
    crosses = getattr(lay, "cross_marks", None) or []        # Task 65: a mark drawn as two crossed lines is no open outline
    if crosses:
        F.append(Finding("LAYOUT", "INFO", f"{plural(len(crosses), 'mark')} drawn as two crossed lines (an X) on the piece layers "
                         f"{'is' if len(crosses) == 1 else 'are'} no outline and no open line: at {listing(point(c) for c in crosses[:6])}"
                         + (" and more." if len(crosses) > 6 else "."), numbers=dict(marks=[list(c) for c in crosses])))
    loose = getattr(lay, "miter_loose", None) or []
    if loose:
        F.append(Finding("LAYOUT", "INFO", f"{plural(len(loose), 'Miter mark is', 'Miter marks are')} tied to no edge (none within "
                         f"{inch(limits.MITER_MARK_NEAR)}): at {listing(point(m['at']) for m in loose[:6])}" + (" and more." if len(loose) > 6 else "."),
                         numbers=dict(marks=[list(m["at"]) for m in loose])))
    closed = [o for o in lay.outlines if o.closed_for_check] + [c for o in lay.outlines for c in o.cutouts if c.closed_for_check]
    if closed and not lay.loose_ends:
        F.append(Finding("LAYOUT", "NOTE", f"{plural(len(closed), 'outline was', 'outlines were')} closed for the checks.", []))
    return F


WITH_LAYOUT = (("C1", c1), ("C2", c2), ("C3", c3), ("C5", c5), ("C6", c6), ("S", order), ("A2", a2), ("A3", a3), ("A4", a4), ("A7", a7),
               ("A8", a8), ("A11", a11), ("A13", a13), ("LAYOUT", layout_notes))


def in_short(f) -> tuple | None:
    """Task 73: where a finding is and its measure in a few words, and how bad it is (the lowest is the worst): for the one line a message
    has for more than three WARNINGs of one rule ('Pieces too close: 6 places, the worst A | B, 3/8" apart'). None: its numbers give no
    measure to put them in order by."""
    n = f.numbers or {}

    def v(key):
        x = n.get(key)
        return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None
    step, piece = f"step {f.step}, " if f.step else "", f"piece {f.piece}" if f.piece else "it"
    if f.rule == "A3" and v("gap") is not None:
        return f"{f.piece.replace(', ', ' | ')}, {inch(v('gap'))} apart", v("gap")
    if f.rule == "A4" and v("into") is not None:
        return f"{step}{inch(v('into'))} into {inch(n['width'])} × {inch(n['height'])}", -v("into")
    if f.rule == "A8" and v("piece_gap") is not None:
        return f"{piece}, {inch(v('piece_gap'))} from it", v("piece_gap")
    if f.rule == "C1" and v("into") is not None:
        return f"{step}{inch(v('into'))} into {piece if f.piece else 'a shape kept for later'}", -v("into")
    if f.rule == "C2" and v("inside") is not None:
        return f"{step}{inch(v('inside'))} inside {piece if f.piece else 'a shape kept for later'}", -v("inside")
    if f.rule == "C6" and v("off") is not None:
        return f"{step}{inch(abs(v('off')))} off at {piece}", -abs(v("off"))
    if f.rule == "A2" and v("distance") is not None:
        return f"{step}{inch(v('distance'))} from {piece}", v("distance")
    if f.rule == "S6" and n.get("kind") == "strip" and v("length") is not None:
        return f"{piece}, {inch(v('length'))} long", -v("length")
    if f.rule == "S6" and v("left") is not None:
        return f"{piece}, {inch(v('left'))} not cut", -v("left")
    if f.rule == "A7" and v("gap") is not None:
        return f"a gap of {inch(v('gap'))}", -v("gap")
    return None


def run(job) -> list:
    """Every check, in order. A check that fails on a program says so in a NOTE and the others still run."""
    from cnc import known, template_checks          # they build on this module
    todo = [("P", program), ("P9", blade_note)] + (list(WITH_LAYOUT) + list(template_checks.WITH_TEMPLATES) if job.lay is not None else [("S", order)])
    if job.known is not None:
        todo.append(("M", known.checks))     # Task 71: after A1, whose measurements it completes
    F = []
    if job.lay is not None:
        try:
            gone(job)                    # stone already cut from this slab, before the checks that look at it (Task 49)
        except Exception as exc:          # noqa: BLE001
            if os.environ.get("CNC_DEBUG"):
                raise
            job._cache["gone"] = []      # A11 then finds nothing, and this NOTE says why
            F.append(Finding("A11", "NOTE", f"The check of stone already cut could not run ({type(exc).__name__}).",
                             ["The other checks ran as if no stone had been cut from this slab before. Tell the developer: this is a fault "
                              "in the checker, not in the program."]))
        try:
            later(job)                   # what each outline with no cuts is: cut before, still to cut, taken as cut before (Task 54)
        except Exception as exc:          # noqa: BLE001
            if os.environ.get("CNC_DEBUG"):
                raise
            F.append(Finding("A13", "NOTE", f"The check of what is still to cut could not run ({type(exc).__name__}).",
                             ["Every outline with no cuts was taken as still to cut. Tell the developer: this is a fault in the checker, "
                              "not in the program."]))
    for rule, fn in todo:
        try:
            F += fn(job)
        except Exception as exc:          # noqa: BLE001  (one odd file must not stop the report)
            if os.environ.get("CNC_DEBUG"):
                raise
            F.append(Finding(rule, "NOTE", f"The check {rule} could not run on these files ({type(exc).__name__}).",
                             ["The other checks ran. Tell the developer: this is a fault in the checker, not in the program."]))
    try:
        job.pauses = pause_lines(job)    # Task 73: what the operator does at each pause: no finding, a line of its own
    except Exception as exc:              # noqa: BLE001
        if os.environ.get("CNC_DEBUG"):
            raise
        F.append(Finding("P8", "NOTE", f"What comes off the table at the program's pauses could not be read ({type(exc).__name__}).",
                         ["Tell the developer: this is a fault in the checker, not in the program."]))
    try:
        from cnc import joints
        job.what = dict(lines=joints.lines(job), line=joints.one_line(job))      # Task 73: "What this is"
    except Exception as exc:              # noqa: BLE001
        if os.environ.get("CNC_DEBUG"):
            raise
        F.append(Finding("A12", "NOTE", f"What the pieces are to each other could not be worked out ({type(exc).__name__}).",
                         ["Tell the developer: this is a fault in the checker, not in the program."]))
    if job.lay is None:
        F.append(Finding("LAYOUT", "NOTE", "No layout with this program's name: only the program and the order of its cuts were checked.",
                         ["The checks that need the pieces and the slab did not run: C1 to C6, S3 to S7, A1 to A9, and the link to the templates."]))
    order_of = {lv: k for k, lv in enumerate(LEVELS)}
    F.sort(key=lambda f: order_of[f.level])
    for k, f in enumerate(F, 1):
        f.id = f"F{k}"
    return F
