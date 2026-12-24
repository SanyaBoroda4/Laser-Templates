"""The report of a CNC check: as text for people and as data for the programs that read it.

The same files always give the same report, byte for byte: no clock time and no folder path in it (the time the
program was sent is the program's own header).
"""
from __future__ import annotations

from collections import Counter

from cnc import known, layout, limits
from cnc.checks import FREE, LEVELS, gone_when, in_short
from cnc.template_checks import fit_text, kept_words, marked_sides, sides_words, tall_what, turn_text
from cnc.words import PROGRAMMER, TEMPLATER, both, cap, clean, dec, inch, listing, plural, point, poss, size, turned

KIND_WORD = {"blade": "blade", "miter": "miter", "pierce": "pierce", "jet": "waterjet"}
STARTS = {"slot": "starts in a slot already cut", "pierce": "starts at its pierce", "stone": "STARTS IN SOLID STONE"}


def counts(findings) -> dict:
    return {lv: sum(1 for f in findings if f.level == lv) for lv in LEVELS}


def step_counts(st) -> dict:
    return {k: sum(1 for s in st.steps if s.kind == k) for k in ("blade", "miter", "pierce", "jet")}


def summary_line(findings) -> str:
    c = counts(findings)
    return ", ".join(f"{c[lv]} {lv}" for lv in LEVELS)


def text(res) -> str:
    """The text report."""
    prog, lay, st, m = res["prog"], res["lay"], res["st"], res["machine"]
    F = res["findings"]
    t = res["thickness"]
    out = [f"CNC check v{res['version']}", f"Program: {clean(prog.name, 120)}"]
    h = prog.header
    bits = [f"sent {prog.sent}" if prog.sent else None, f"created {clean(h['CREATED'], 20)}" if h.get("CREATED") else None,
            f"path time {clean(prog.path_time, 12)} min" if prog.path_time else None, f"{prog.lines} lines"]
    out.append("  " + " · ".join(b for b in bits if b))
    post = [clean(prog.post, 40) if prog.post else "no post named", clean(h.get("Park Industries Post Version", ""), 20),
            ("toolbar " + clean(h["PI TOOLBARS VERSION"], 20)) if h.get("PI TOOLBARS VERSION") else "",
            ("CAM " + clean(h["ACAM VERSION"], 24)) if h.get("ACAM VERSION") else ""]
    out.append("  Posted with " + ", ".join(p for p in [" ".join(x for x in post[:2] if x)] + post[2:] if p))
    if h.get("FILE") and h["FILE"].strip() != prog.name:
        out.append(f"  The program's own header names it: {clean(h['FILE'], 120)}")
    out.append(f"  Thickness: {both(t)}" + ("" if prog.thickness is not None else " (not given in the program: the usual thickness was taken)"))
    if lay is None:
        out.append("Layout: none with this program's name")
    else:
        out.append(f"Layout: {clean(res['layout_file'], 120)}")
        if lay.slab is not None:
            b = lay.slab.bounds
            how = "scanned outline" if lay.slab_source == "scan" else "drawn on the piece layers"
            marks = [size(m.bounds[2] - m.bounds[0], m.bounds[3] - m.bounds[1]) for m in lay.slab_marks]
            out.append(f"  Slab: {size(b[2] - b[0], b[3] - b[1])}, {how}" + (", by hand" if lay.drawn_by_hand() else "")
                       + (f" · slab ID {clean(lay.slab_id, 30)}" if lay.slab_id else "")
                       + (f"; with {len(marks)} box{'es' if len(marks) > 1 else ''} drawn on its edge ({', '.join(marks)}): part of its "
                          "drawing, not pieces" if marks else ""))
        else:
            out.append("  Slab: no slab outline in the layout")
        for g in getattr(lay, "frames", None) or []:      # Task 65: an outline drawn round the pieces, no stone to cut
            b = g.bounds
            out.append(f"  A frame of {size(b[2] - b[0], b[3] - b[1])} is drawn round pieces: no cut runs along it and it does not fit on the "
                       "slab, so it is not a piece")
        if lay.said:                                 # Task 73: his words that are no marks, those for the operator first
            said = Counter(n["text"] for n in lay.said)
            out.append("  Notes in the layout: " + "; ".join(f'"{clean(s, 120)}"' + (f" ×{n}" if n > 1 else "") for s, n in said.items()))
        if lay.marks_loose:                          # a mark that stands at no edge the check knows
            many = Counter(clean(m["text"], 20) for m in lay.marks_loose)
            out.append("  Marks at no edge: " + ", ".join(f'"{s}"' + (f" ×{n}" if n > 1 else "") for s, n in many.items()))
        if lay.unread:                               # Task 73: writing is never a finding; what cannot be read is said here, once
            n = len(lay.unread)
            out.append(f"  Writing in the layout that could not be read: {plural(n, 'place')}, " + ", ".join(point(u["at"]) for u in lay.unread[:4])
                       + (f" and {n - 4} more" if n > 4 else ""))
    out.append(f"Machine: blade {inch(2 * m.blade_radius)} across and {dec(m.blade_kerf)} thick; its slot runs {both(m.reach_top(t))} past each end of a "
               f"cut on the top face and {both(m.reach_through())} where it is through the stone; waterjet {dec(m.jet_kerf)} wide")
    if res["overridden"]:
        out.append("  Not the usual machine numbers: " + ", ".join(f"{k} = {getattr(m, k)}" for k in res["overridden"]))
    out += ["", f"RESULT: {summary_line(F)}", ""]
    if res["job"].what["lines"]:                     # Task 73: what the pieces are to each other
        out += ["WHAT THIS IS"] + [f"  {ln}." for ln in res["job"].what["lines"]] + [""]

    # ---- the pieces and cut-outs, and the step that frees each
    pieces, cutouts = st.pieces, st.cutouts
    out.append(f"PIECES AND CUT-OUTS ({plural(len(pieces), 'piece')}, {plural(len(cutouts), 'cut-out')})")
    if not pieces:
        out.append("  none: " + ("no layout" if lay is None else "no outline of the layout is cut by this program"))
    width = max((len(_size_text(r)) for r in pieces + cutouts), default=0)
    for r in pieces:
        out.append(_ring_line(r, width))
        for c in [c for c in cutouts if c.parent is r]:
            out.append(_ring_line(c, width))
    for c in [c for c in cutouts if c.parent is None]:      # a hole cut on its own (Task 51)
        out.append(_ring_line(c, width))
    for r in st.no_cuts:
        gone = getattr(r, "gone", None)              # stone an earlier program on this slab cut (Task 49)
        out.append(f"  not cut by this program: an outline of {_size_text(r)}, no label"
                   + (f": a {tall_what(r)}, by a black outline of a template" if r.tall else "")
                   + (f": already cut{gone_when(gone)}" if gone else _later_text(r)) + _marks_text(r))
    for r in st.layout_only:
        mk = getattr(r, "marked", None) or {}        # Task 65: his own words, and what else he wrote in it
        out.append(f"  not cut by this program: a shape of {_size_text(r)}, labelled \"{mk.get('words') or 'For Layout Only'}\""
                   + (f" ({mk['name']})" if mk.get("name") else "") + _later_text(r) + _marks_text(r))

    # ---- which piece of which template each outline is, and where each area stands
    store = res["job"].store
    if lay is not None:
        out.append("")
        if store is None:
            out += ["TEMPLATES", f"  none given to this check: the pieces were not looked up in {poss(TEMPLATER)} drawings"]
        else:
            tops = pieces + st.no_cuts + st.layout_only
            n = sum(1 for r in tops if r.match)
            out.append(f"TEMPLATES ({plural(store.stored, 'template')} stored; "
                       + (f"{n} of the {plural(len(tops), 'outline')} of this layout found in them)" if n else "no outline of this layout found in them)"))
            out += [_link_line(r) for r in tops]
            if res["job"].areas:
                out.append("AREAS")
                for a in res["job"].areas:
                    out.append(f"  {a['line']}")
                    w = max(len(row["piece"]) for row in a["rows"])
                    out += [f"      {row['piece']:<{w}}  {row['status']}" for row in a["rows"]]

    out += known.report_lines(res["job"])        # Task 71: only for a program checked with what is known of its job

    # ---- every step, in machine order
    sc = step_counts(st)
    out += ["", f"STEPS ({len(st.steps)}: {sc['blade']} blade, {sc['miter']} miter, {sc['pierce']} pierce, {sc['jet']} waterjet)"]
    wide = (max((len(_span(s)) for s in st.steps), default=0), max((len(both(s.length)) for s in st.steps if s.kind != "pierce"), default=0))
    for s in st.steps:
        out.append(_step_line(s, *wide))

    # ---- what the operator does at a pause (Task 73)
    tell = operator_lines(res["job"])
    if tell:
        out += ["", "FOR THE OPERATOR"] + [f"  {ln}" for ln in tell]

    # ---- the findings by level, then the INFO lines
    out += ["", "FINDINGS"]
    shown = [f for f in F if f.level != "INFO"]
    if not shown:
        out.append("  nothing at CRITICAL, WARNING, CHECK or NOTE")
    for lv in LEVELS[:-1]:
        mine = [f for f in F if f.level == lv]
        if not mine:
            continue
        out.append(lv)
        for f in mine:
            out.append(f"  {f.id} [{f.rule}] {f.title}")
            out += [f"       {ln}" for ln in f.lines]
    info = [f for f in F if f.level == "INFO"]
    out += ["", "INFO"]
    out += [f"  [{f.rule}] {f.title}" for f in info] or ["  none"]
    return "\n".join(out) + "\n"


def operator_lines(job) -> list:
    """Task 73: what the sheet and the report say to the operator, with no level: what to do at each pause of the program, and
    the CNC programmer's notes that are meant for him ("Move Slab 6\" --->")."""
    out = [p["text"] for p in job.pauses]
    for t in dict.fromkeys(n["text"] for n in (job.lay.said if job.lay is not None else []) if n["operator"]):
        out.append(f'{poss(cap(PROGRAMMER))} note: "{clean(t, 120)}"')
    return out


def _size_text(r) -> str:
    """An outline's own size for the piece list, and its turn when it lies more than TURN_SHOWN off the slab's axes
    (Task 56): '74 5/8" × 40 9/16" (turned 0.2°)'. The report and the record only: a message never says the turn."""
    return size(*r.outline.own) + turned(r.outline.turn, limits.TURN_SHOWN)


def _ring_line(r, width) -> str:
    what = f"{r.label:<4}{_size_text(r):<{width}}"
    if r.kind == "cut-out":
        what += f"  cut-out of {r.parent.label}" if r.parent is not None else "  a hole cut on its own"
    if r.outline.part:
        what += f"  ({clean(r.outline.part, 16)} in the layout)"
    if r.freed_at is not None:
        free = f"cut free at step {r.freed_at}"
    elif getattr(r, "long", None):                   # Task 65: an apron's end left long
        rows = r.long
        free = ("comes off " + listing(f"{inch(d['extra'])} long at its {d['side']} end" for d in rows)
                + f" ({'that end is' if len(rows) == 1 else 'those ends are'} not cut)")
    elif getattr(r, "switch", False):                # Task 65: only the little stone a switch leaves
        free = f"cut free, but for {both(r.left)} where the waterjet takes over from the blade"
    elif r.touched:
        free = f"NOT cut free: {both(r.left)} of its outline not cut through"
    else:
        free = "no cuts"
    return f"  {what}  {free}" + _marks_text(r)


def _marks_text(r) -> str:
    """'  · marked "Miter" on its top edge, "Seam" on its left edge, X on its left and right edges': what the CNC programmer
    wrote at the straight edges of an outline (Task 65: "Miter"; Task 73: all of it)."""
    o, said = r.outline, []
    if o.miters:
        said.append(" and ".join(f'"{t}"' for t in dict.fromkeys(m["text"] for m in o.miters)) + f" on {marked_sides(o)}")
    for kind, word in (("seam", '"Seam"'), ("exposed", "X"), ("appliance", "#")):
        sides = [m["side"] for m in o.marks if m["kind"] == kind and not m["corner"]]
        if sides:
            said.append(f"{word} on {sides_words(o, sides)}")
    return "  · marked " + ", ".join(said) if said else ""


def _later_text(r) -> str:
    """Task 54: ': still to cut, the second part of the job' and the like, for the list of outlines with no cuts."""
    lt = getattr(r, "later", None) or {}
    if lt.get("cls") == "taken as cut before":
        return ": taken as cut before (not proven)"
    if lt.get("cls") == FREE:                        # Task 74
        return f": its piece comes from another slab (\"{lt.get('note')}\"), its place here is free"
    if lt.get("cls") != "still to cut":
        return ""
    return ": still to cut" + {"note": f", marked \"{lt.get('note')}\"", "second part": ", the second part of the job",
                               "left before": f", {lt.get('why')}"}.get(lt.get("how"), "")


def _link_line(r) -> str:
    """One outline of the layout and the template piece it is: 'A    top 110 5/8" × 65 5/8" of "customer - kitchen" ...'."""
    if r.label:
        who = f"{r.label:<4}"
    elif r.kind == "layout only":
        who = f"a shape of {size(*r.outline.own)} (\"{(getattr(r, 'marked', None) or {}).get('words') or 'For Layout Only'}\"): "
    else:
        who = f"an outline of {size(*r.outline.own)} (no cuts): "
    m = r.match
    if m is None:
        return f"  {who}no template of this shape is stored"
    plain = m.black or m.piece.strip                     # a strip or a black outline: which way round it lies changes nothing
    bits = [f"{m.piece.name} of \"{clean(m.template.name, 80)}\"", turn_text(m.way), f"fits within {fit_text(m.fit)}"]
    if m.flipped and not plain:
        bits.append("FLIPPED")
    elif len(m.ways) > 1 and not plain:
        bits.append(f"fits in {len(m.ways)} ways, nothing settles which")
    if m.settled and not plain:
        bits.append(f"the way round is told by the {m.settled}")
    if m.also:
        bits.append("also fits " + listing(f'"{clean(n, 80)}"' for n in m.also))
    if m.extra and not plain:
        bits.append("a second piece of this shape")
    return f"  {who}" + "  ·  ".join(bits)


def _span(s) -> str:
    return point(s.start) if s.kind == "pierce" else f"{point(s.start)} -> {point(s.end)}"


def _step_line(s, w_span=0, w_len=0) -> str:
    kind = KIND_WORD[s.kind] + (f" {dec(s.angle)}°" if s.kind == "miter" or (s.kind == "jet" and s.angle) else "")   # Task 62: tilted
    txt = f"  {s.n:>3}  {kind:<12} {_span(s):<{w_span}}"
    if s.kind == "pierce":
        return f"{txt}  {'':<{w_len}}  " + (f"for step {s.pierce}" if s.pierce else "for no run")
    txt += f"  {both(s.length):<{w_len}}  on " + (", ".join(s.labels) if s.labels else "no outline")
    if s.is_blade and s.where:
        txt += f"  · {s.where}"
    if s.kind == "jet":
        txt += f"  · {STARTS[s.starts_in]}"
    if s.frees:
        txt += "  · frees " + listing(r.label for r in s.frees if r.label)
    return txt


# ---------------------------------------------------------------------------------------------------------------------
# as data
# ---------------------------------------------------------------------------------------------------------------------
def _pt(p, nd=4):
    return None if p is None else [round(float(p[0]), nd), round(float(p[1]), nd)]


def _path(pts, nd=4):
    return [[round(float(x), nd), round(float(y), nd)] for x, y in pts]


def _outline(o) -> dict:
    b = o.poly.bounds
    w, h = o.own                                    # its own size (Task 56); `bounds` is its box on the slab, where it lies
    return dict(width=round(w, 4), height=round(h, 4), turn=round(o.turn, 3), area=round(o.poly.area, 3), bounds=[round(v, 4) for v in b],
                at=_pt(o.at), outline=_path(o.poly.exterior.coords), edges=[e.as_dict() for e in o.edges], closed_for_check=o.closed_for_check,
                part=o.part, notes=list(getattr(o, "notes", None) or []),
                miters=[dict(text=m["text"], side=m["side"], line=_path(m["line"])) for m in getattr(o, "miters", None) or []])


def _num(v):
    """A number for JSON: a plain float or int, rounded, never NaN."""
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)):
        return [_num(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _num(x) for k, x in v.items()}
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return int(f) if f == int(f) and abs(f) < 1e9 and isinstance(v, int) else round(f, 5)


def _short(f) -> dict:
    """A WARNING's place in a few words and its rank, for a message with many of one rule (checks.in_short)."""
    got = in_short(f) if f.level == "WARNING" else None
    return dict(short=got[0], rank=round(got[1], 5)) if got else {}


def to_dict(res) -> dict:
    """The same report as data: what the service and the link to the templates read."""
    prog, lay, st, m = res["prog"], res["lay"], res["st"], res["machine"]
    F = res["findings"]
    h = prog.header
    program = dict(name=prog.name, file=res["program_file"], header_name=h.get("FILE"), sent=prog.sent, created=h.get("CREATED"),
                   path_time=prog.path_time, post=prog.post, post_version=h.get("Park Industries Post Version"),
                   toolbar_version=h.get("PI TOOLBARS VERSION"), cam_version=h.get("ACAM VERSION"), model=h.get("MODEL"),
                   thickness=res["thickness"], thickness_given=prog.thickness is not None, lines=prog.lines,
                   unknown_lines=[dict(line=n, text=clean(raw, 120), why=why) for n, raw, why in prog.unknown])
    layout = None
    if lay is not None:
        slab = None
        if lay.slab is not None:
            b = lay.slab.bounds
            slab = dict(source=lay.slab_source, width=round(b[2] - b[0], 4), height=round(b[3] - b[1], 4), bounds=[round(v, 4) for v in b],
                        outline=_path(lay.slab.exterior.coords), drawn_by_hand=lay.drawn_by_hand(), id=lay.slab_id,
                        marks=[_path(m.exterior.coords) for m in lay.slab_marks])         # Task 63: boxes drawn on a remnant's edge
        layout = dict(file=res["layout_file"], slab=slab, slab_problem=lay.slab_problem, notes=[dict(text=s, count=n) for s, n in lay.notes],
                      pierce_marks=len(lay.pierce_marks), lines=len(lay.segs), problem=lay.problem,
                      frames=[_path(g.exterior.coords) for g in getattr(lay, "frames", None) or []],
                      miter_marks_loose=[dict(text=m["text"], at=_pt(m["at"])) for m in getattr(lay, "miter_loose", None) or []],
                      cross_marks=[_pt(c) for c in getattr(lay, "cross_marks", None) or []],
                      dimensions=[dict(value=d["value"], text=d["text"], tips=[_pt(t) for t in d["tips"]],
                                       segs=[[_pt(s.p0), _pt(s.p1)] for s in d["segs"]]) for d in lay.dimensions])
    from dataclasses import fields
    machine = {f.name: getattr(m, f.name) for f in fields(m)}
    machine.update(overridden=list(res["overridden"]), reach_top=round(m.reach_top(res["thickness"]), 4), reach_through=round(m.reach_through(), 4))
    pieces = [dict(label=r.label, freed_at=r.freed_at, left=round(r.left, 4), steps=list(r.steps),
                   cutouts=[c.label for c in st.cutouts if c.parent is r], template=_link(r), tall=r.tall,
                   long=_num(getattr(r, "long", None)), switch=bool(getattr(r, "switch", False)),      # Task 65: an apron's end left long;
                   **_outline(r.outline))                                                                # only a switch's little stone left
              for r in st.pieces]
    cutouts = [dict(label=r.label, piece=(r.parent.label if r.parent is not None else None), freed_at=r.freed_at, left=round(r.left, 4), steps=list(r.steps), **_outline(r.outline))
               for r in st.cutouts]
    others = [dict(kind=("layout only" if r.kind == "layout only" else "no cuts"), steps=list(r.steps), template=_link(r), tall=r.tall,
                   gone=getattr(r, "gone", None), later=getattr(r, "later", None), marked=getattr(r, "marked", None), words=kept_words(r),
                   **_outline(r.outline))
              for r in st.no_cuts + st.layout_only]
    job = res["job"]
    templates = None if job.store is None else dict(stored=job.store.stored, given=len(job.store), not_read=[dict(source=s, why=w) for s, w in job.store.problems])
    steps = []
    for s in st.steps:
        d = dict(n=s.n, kind=s.kind, line=s.op.line, start=_pt(s.start), end=_pt(s.end), length=round(s.length, 4), on=s.labels,
                 frees=[r.label for r in s.frees if r.label], path=_path(s.pts))
        if s.is_blade:
            d.update(where=s.where, depth=s.depth, feed=s.op.feed, angle=s.angle, half_slot=round(s.half, 4), reach_top=round(s.reach_top, 4),
                     reach_through=round(s.reach_through, 4))
        elif s.kind == "jet":
            d.update(starts_in=s.starts_in, pierce=s.pierce, comp=sorted({mv.comp for mv in s.op.moves}))
            if s.angle:                  # Task 62: the waterjet tilted (a mitered corner finished by the jet)
                d.update(angle=s.angle)
        else:
            d.update(run=s.pierce)
        steps.append(d)
    findings = [dict(id=f.id, rule=f.rule, topic=f.topic, level=f.level, piece=f.piece, step=f.step, title=f.title, lines=list(f.lines),
                     numbers=_num(f.numbers), at=_pt(f.at), **({"advice": f.advice} if getattr(f, "advice", "") else {}), **_short(f)) for f in F]
    return dict(version=res["version"], program=program, layout=layout, machine=machine, pieces=pieces, cutouts=cutouts, others=others,
                steps=steps, step_counts=step_counts(st), counts=counts(F), findings=findings, templates=templates, areas=job.areas, jobs=job.jobs,
                record=job.record, drawing=drawing(res), report=text(res), known=job.known, not_checked=known.not_checked(job),
                pauses=[dict(after=p["after"], line=p["line"], said=p["said"], text=p["text"], pieces=list(p["pieces"]), into=_num(p["into"]),
                             stone=[_path(g.exterior.coords, 2) for g in p["parts"]]) for p in job.pauses],
                what=dict(lines=list(job.what["lines"]), line=job.what["line"]),
                said=[dict(text=clean(n["text"], 120), operator=n["operator"], at=_pt(n["at"])) for n in (lay.said if lay is not None else [])],
                unread=[dict(at=_pt(u["at"]), strokes=u["strokes"]) for u in (lay.unread if lay is not None else [])])


def drawing(res) -> dict | None:
    """What the pictures for the chat draw besides the rest of the data (Task 44, cnc/closeups.py), as the check found
    it: the two ends of each blade cut's slot on the top face; what is not cut through at the end; the templater's
    pieces as they lie on the layout, each line with its colour (a piece that fits only turned over also the right way
    up, laid over it); the sink cabinets; A1's distances at each sink; A9's corners. The pictures never measure: they
    draw this and the findings' own numbers. A fault here never fails the check (None; with CNC_DEBUG it is raised)."""
    try:
        return _drawing(res)
    except Exception:
        import os
        if os.environ.get("CNC_DEBUG"):
            raise
        return None


def _drawing(res) -> dict:
    import numpy as np

    from cnc import link
    from cnc.link import Way
    from cnc.template import seg_points
    st, job = res["st"], res["job"]
    slots = {str(s.n): [_pt(t) for t, _ in s.tips()] for s in st.steps if s.is_blade and s.tips()}
    uncut = [dict(label=r.label, kind=r.kind, lines=[_path(line) for k, line in enumerate(r.uncut) if k not in getattr(r, "quiet", ())])
             for r in st.pieces + st.cutouts if r.uncut]
    uncut = [u for u in uncut if u["lines"]]         # Task 65: the little stone a switch leaves is not drawn
    miters = [dict(label=r.label, kind=r.kind, text=m["text"], side=m["side"], path=_path(m["line"]),
                   inward=[round(v, 4) for v in layout.inward(r.poly, m["line"])])
              for r in st.rings if r.kind != "cut-out" for m in getattr(r.outline, "miters", None) or []]       # Task 65: purple
    pieces, cabinets = [], []
    for r in st.rings:
        m = r.match
        if m is None or m.black or r.kind == "cut-out":
            continue                     # a piece found in no template: nothing to lay on it
        one = len(m.ways) == 1           # lying more than one way round: its edges' colours are not drawn (its cut-outs are,
        segs = [s for s in m.piece.segs if s.get("kind") in ("line", "arc", "circle")]          # the first way: A10 judges a
        laid = [dict(color=s.get("color"), path=_path(m.way.pts(seg_points(s)))) for s in segs] if one else []   # piece only
        right = None                                                                            # when every way agrees)
        if m.flipped and one:            # the templater's piece the right way up: turned as laid, not turned over, on the same spot
            w = m.way
            plain = Way(a=w.a, b=w.b, tx=w.tx, ty=w.ty, flipped=False)
            pts = [np.asarray(plain.pts(seg_points(s)), float) for s in segs]
            if pts:
                every = np.vstack(pts)
                b = r.poly.bounds
                shift = ((b[0] + b[2]) / 2 - (every[:, 0].min() + every[:, 0].max()) / 2,
                         (b[1] + b[3]) / 2 - (every[:, 1].min() + every[:, 1].max()) / 2)
                right = [dict(color=s.get("color"), path=_path(q + shift)) for s, q in zip(segs, pts)]
        cuts = []                        # the templater's cut-outs as they lie on the layout (Task 46: A10's picture)
        for c in m.piece.cutouts:
            pts = [q for s in c.segs if s.get("kind") in ("line", "arc", "circle") for q in m.way.pts(seg_points(s))]
            if len(pts) >= 2:
                cuts.append(dict(id=c.id, path=_path(pts)))
        pieces.append(dict(label=r.label, kind=r.kind, template=m.template.name, piece=m.piece.name, flipped=m.flipped, laid=laid,
                           right_way_up=right, cutouts=cuts))
        for _, g in (link.placed(m).boxes if one else []):
            if not g.is_empty and g.geom_type == "Polygon":
                cabinets.append(dict(label=r.label, outline=_path(g.exterior.coords)))
    from cnc import limits
    sinks = [dict(label=s.get("label"), room=s.get("room"), wall_limit=s.get("wall_limit"), panel_limit=limits.SINK_PANEL.get(s.get("room")),
                  allowance=s.get("allowance"),
                  lines=[dict(what=what, a=_pt(a), b=_pt(b), d=round(float(d), 5)) for what, a, b, d in s.get("lines") or []])
             for s in job.sinks]
    corners = [dict(at=_pt(c["at"]), text=c["text"], ok=bool(c["ok"]), inside=(c["inside"].label if c.get("inside") is not None else None))
               for c in job.corner_marks]
    return dict(slots=slots, uncut=uncut, templates=pieces, cabinets=cabinets, sinks=sinks, corners=corners, miters=miters)


def _link(r) -> dict | None:
    """The template piece an outline is, as data; None: no template of its shape is stored (or none were given)."""
    m = r.match
    if m is None:
        return None
    t = m.template
    return dict(template=t.name, source=t.source or None, customer=t.customer, area=t.area, type=t.type, received=t.received,
                piece=m.piece.name, piece_id=m.piece.id,
                kind=m.piece.kind, black=m.black, strip=m.piece.strip, turn=m.way.turn, flipped=m.flipped, fit=round(m.fit, 5),
                ways=len(m.ways), settled=m.settled or None, also=list(m.also), extra=m.extra)
