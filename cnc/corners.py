"""A9 where no drawing stands behind a piece: which of its corners need a radius, read from the CNC programmer's marks (Task 74).

The shop, 2026-12-22, 13:38: "if the corner is squared and lines are green (exposed) then radiuses are must - it cant be squared - the
question is cnc checker smart enough to understand where is the wall and where are exposed sides if there are no initial dxf files with
right colors". It is, from his marks: X is the templater's green (exposed), # his yellow (next to an appliance), no mark his red (a
wall). Measured with the code below on the 46 programs that have both his marks and a template: they find 110 of the 118 corners between
two green edges, and 110 of the 118 corners they call exposed are green and green in the drawing. The rule, 14:08: "square corners stay square if 2 red lines are
connecting, or 2 yellow line, But if 2 green lines a connecting radius must be programmed either by [the templater] or by [the CNC
programmer]!"

  X and X, an outside corner or an inside one    a radius must be programmed: square, it is a WARNING
  X with a wall or an appliance, any other two   nothing (R6)
  a seam or a miter with anything                nothing: another piece goes on there

Not looked at, as in R6: splashes, fireplace pieces, a waterfall leg. A piece with a drawing behind it is judged by the drawing, the
templater's or another manager's (template_checks.a9); what is square in another manager's comes into the same one finding here.
"""
from __future__ import annotations

import re

from cnc import joints, layout, limits
from cnc.checks import Finding
from cnc.words import PROGRAMMER as P
from cnc.words import TEMPLATER as T
from cnc.words import inch, listing, plural, point, poss, size


# ---------------------------------------------------------------------------------------------------------------------
# what the marks say
# ---------------------------------------------------------------------------------------------------------------------
def edge_kinds(job, r) -> dict:
    """What each edge of a piece is by his marks: {the edge's key: "joint", "appliance" or "exposed"}; an edge that is not in it has no
    mark: a wall. A mark written at an angle to its edge names the rounded corner beside it, not the edge. An edge with an X and a #
    (one in 303 programs) counts as one next to an appliance."""
    out = {}
    rank = dict(joint=0, appliance=1, exposed=2)

    def put(key, what):
        if key not in out or rank[what] < rank[out[key]]:
            out[key] = what
    for m in r.outline.marks:
        if m["kind"] in ("seam", "miter"):
            put(m["key"], "joint")
        elif m["kind"] in ("exposed", "appliance") and not m["turned"]:
            put(m["key"], m["kind"])
    for e in joints.edges(job):              # ... and an edge that a tilted cut makes, or that the CAM drew as a miter, with no word of his
        if e.r is r:
            put(layout.edge_key(e.line), "joint")
    return out


def not_asked(job, r) -> str | None:
    """Why the corners of a piece are not looked at (as in R6): "a splash", "a fireplace piece", "a waterfall leg"; None: they are."""
    said = " ".join([job.prog.name or ""] + [str(n) for n in r.outline.notes])
    if re.search(limits.CORNER_FIREPLACE, said, re.I):
        return "a fireplace piece"
    if min(r.outline.own) <= limits.CORNER_STRIP or re.search(limits.CORNER_SPLASH, said, re.I):
        return "a splash"
    return "a waterfall leg" if (joints.role(job, r) or "").endswith("waterfall leg") else None


def has_x(r) -> bool:
    return any(m["kind"] == "exposed" for m in r.outline.marks)


def exposed(job, r) -> list | None:
    """The corners of a piece between two exposed edges, by the marks, each as layout.corners gives it. None: its lines do not chain."""
    cs = layout.corners(r.outline, limits.CORNER_TURN, limits.CORNER_ARC)
    if cs is None:
        return None
    kinds = edge_kinds(job, r)
    return [c for c in cs if all(kinds.get(layout.edge_of(r.outline, s)) == "exposed" for s in c["between"])]


def unmarked(job) -> list:
    """The tops with no drawing behind them and no X at all: nothing says which of their corners need a radius."""
    return [r for r in job.st.pieces if r.match is None and not not_asked(job, r) and not has_x(r)] if job.lay is not None else []


# ---------------------------------------------------------------------------------------------------------------------
# the finding, and what the report says of the rest
# ---------------------------------------------------------------------------------------------------------------------
def by_marks(job) -> tuple:
    """Every piece with no drawing behind it: (its square corners: [(piece, [dict(at, inside)])], the report's lines as INFO)."""
    square, F, read, aside, broken = [], [], [], {}, []
    for r in job.st.pieces:
        if r.match is not None:
            continue
        why = not_asked(job, r)
        if why:
            aside.setdefault(why, []).append(r)
            continue
        if not has_x(r):
            continue                         # `unmarked`, below
        cs = exposed(job, r)
        if cs is None:
            broken.append(r)
            continue
        bad = sorted((c for c in cs if c["radius"] < limits.CORNER_SQUARE), key=lambda c: (round(c["at"][0], 1), c["at"][1]))     # left to right
        if bad:
            square.append((r, [dict(at=tuple(c["at"]), inside=c["inside"]) for c in bad]))
        read.append((r, cs, len(bad)))
    if read:
        F.append(Finding("A9", "INFO", f"Corners by {poss(P)} marks, X an exposed edge: " + "; ".join(_read(*x) for x in read) + ".",
                         [f"No drawing stands behind {'this piece' if len(read) == 1 else 'these pieces'}."],
                         piece=", ".join(r.label for r, _, _ in read), numbers=dict(kind="read", corners=sum(len(cs) for _, cs, _ in read))))
    bare = unmarked(job)
    if bare:
        F.append(Finding("A9", "INFO", f"{_pieces(bare)}: no X marks: corners not checked.", piece=", ".join(r.label for r in bare),
                         numbers=dict(kind="no marks", pieces=len(bare))))
    if broken:
        F.append(Finding("A9", "INFO", f"{_pieces(broken)}: corners not checked: the outline's lines do not chain.",
                         piece=", ".join(r.label for r in broken), numbers=dict(kind="broken", pieces=len(broken))))
    if aside:
        rs = [r for x in aside.values() for r in x]
        F.append(Finding("A9", "INFO", "Corners not looked at: " + ", ".join(f"{listing(r.label for r in x)} ({why})" for why, x in aside.items()) + ".",
                         piece=", ".join(r.label for r in rs), numbers=dict(kind="aside", pieces=len(rs))))
    return square, F


def _pieces(rs) -> str:
    return f"Piece{'' if len(rs) == 1 else 's'} {listing(r.label for r in rs)}"


def _read(r, cs, bad) -> str:
    """'A 4 with a radius (3 × R 1/4", R 1/2") and 1 square', 'B no corner between two exposed edges'."""
    if not cs:
        return f"{r.label} no corner between two exposed edges"
    radii = [f"R {inch(x)}" for x in sorted(c["radius"] for c in cs) if x >= limits.CORNER_SQUARE]
    each = ", ".join((f"{radii.count(x)} × " if radii.count(x) > 1 else "") + x for x in dict.fromkeys(radii))
    return f"{r.label} " + " and ".join(([f"{len(radii)} with a radius ({each})"] if radii else []) + ([f"{bad} square"] if bad else []))


def finding(square: list) -> Finding | None:
    """The square corners of all pieces that no drawing of the templater's stands behind, in one finding: [(piece, [dict(at, inside)],
    the other manager's drawing they are square in, or None)], the piece with the most first."""
    if not square:
        return None
    rows = sorted(square, key=lambda x: (-len(x[1]), len(x[0].label), x[0].label))
    n = sum(len(cs) for _, cs, _ in rows)
    who = rows[0][0].label if len(rows) == 1 else ", ".join(f"{r.label} ({len(cs)})" for r, cs, _ in rows)
    lines = [f"{r.label} ({size(*r.outline.own)}): {_where(cs)}" + (f", square in {poss(T)} drawing \"{t}\" too." if t else ".") for r, cs, t in rows]
    marks = [r for r, _, t in rows if not t]
    if marks:
        lines.append(f"{'Both edges at each of these corners' if len(marks) == len(rows) else f'Both edges at each corner of {listing(r.label for r in marks)}'} "
                     f"are marked X (exposed) by {P}: a radius must be programmed.")
    return Finding("A9", "WARNING", f"{plural(n, 'exposed corner is', 'exposed corners are')} square and {'needs' if n == 1 else 'need'} a radius: {who}.",
                   lines, piece=", ".join(r.label for r, _, _ in rows), at=rows[0][1][0]["at"],
                   numbers=dict(kind="marks", square=n, inside=sum(bool(c["inside"]) for _, cs, _ in rows for c in cs),
                                each={r.label: len(cs) for r, cs, _ in rows}, least=limits.CORNER_SQUARE))


def _where(cs) -> str:
    """'at (12.3, 4.5) and (60, 4.5), inside corner at (30, 20)'."""
    out, inner = ([point(c["at"]) for c in cs if bool(c["inside"]) == k] for k in (False, True))
    return ", ".join(([f"at {listing(out)}"] if out else []) + ([f"inside corner{'' if len(inner) == 1 else 's'} at {listing(inner)}"] if inner else []))
