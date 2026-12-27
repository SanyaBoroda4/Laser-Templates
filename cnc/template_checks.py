"""The checks that need the templater's drawing: the link itself, and the shop's checks A1, A6 and A9.

  T1  the link: which outlines of the layout are in the stored templates; a piece that fits in more than one way with
      nothing to settle which; a template piece that is in this program twice
  T2  a piece that is flipped compared with its template
  T3  one area, several programs: where each area stands; a piece an earlier program already cut
  T4  a program taken as the shop's job by its file name, with no piece that fits a template
  A1  the sink cut-out against the cabinet and the back wall
  A6  tall splashes must not be cut together with the counters
  A9  a radius on every exposed corner

What the templater drew comes from the template's facts, written by the template checker (cnc/template.py). Which
corners need a radius is its rule R6, read from those facts: it is not decided here. Where no drawing stands behind a piece
its corners are read from the CNC programmer's marks (Task 74: cnc/corners.py); nothing else of it is judged by guess.
"""
from __future__ import annotations

import math
import os

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, unary_union

from cnc import areas, corners, joints, layout, limits, link, template
from cnc.checks import FREE, Finding, _day, _mid, name
from cnc.template import seg_points
from cnc.words import PROGRAMMER as P
from cnc.words import SHOP
from cnc.words import TEMPLATER as T
from cnc.words import against, both, cap, clean, dec, inch, listing, plural, point, poss, size


def fit_text(fit: float) -> str:
    """'0.001"': the fit, to a thousandth, never shown as less than one."""
    return f'{max(math.ceil(fit * 1000 - 1e-9) / 1000, 0.001):.3f}"'


def turn_text(way) -> str:
    return ("turned over and " if way.flipped else "") + f"turned {dec(way.turn)}°"


def each_way(m, fn):
    """Runs a check for every way the template piece may lie on the piece. fn(way) returns (findings, anything else).
    When every way gives the same findings, returns the first way's answer; else None: nothing is judged."""
    out = [fn(w) for w in m.ways]
    sig = [[(f.rule, f.level, f.title) for f in fs] for fs, _ in out]
    return out[0] if all(s == sig[0] for s in sig[1:]) else None


def _more_ways(m) -> str:
    turns = list(dict.fromkeys(turn_text(w) for w in m.ways))
    return f"it fits {m.piece.name} of \"{m.template.name}\" in {len(m.ways)} ways ({' or '.join(turns)}), and nothing settles which"


def _judged(r) -> bool:
    """A piece whose way round matters: found in a template, a piece of stone, and not a plain strip."""
    m = r.match
    return m is not None and not m.black and not m.piece.strip


# ---------------------------------------------------------------------------------------------------------------------
# T1, T2: the link
# ---------------------------------------------------------------------------------------------------------------------
def linked(job) -> list:
    F = []
    st, store = job.st, job.store
    if store is None:
        return [Finding("T1", "INFO", f"No stored templates were given to this check: the pieces were not looked up in {poss(T)} "
                        f"drawings. A1 did not run, the corners are read from {poss(P)} marks, and a tall splash is known only by its label.")]
    for src, why in store.problems:
        F.append(Finding("T1", "NOTE", f"A stored template could not be read and was left out: {clean(src, 60)}.", [cap(clean(why, 160)) + "."]))
    tops = [r for r in st.rings if r.kind != "cut-out"]
    found = [r for r in tops if r.match is not None]
    rest = [r for r in tops if r.match is None]
    lines = [f"{name(r, True)}: {r.match.piece.name} of \"{r.match.template.name}\", {turn_text(r.match.way)}, fits within {fit_text(r.match.fit)}."
             for r in found]
    if rest:
        lines.append(f"No template of this shape is stored: {listing(name(r) for r in rest)}.")
    if tops:
        title = (f"{len(found)} of the {plural(len(tops), 'outline')} of the layout {'is' if len(found) == 1 else 'are'} in the stored templates "
                 f"({plural(store.stored, 'template')})." if found else
                 f"No outline of the layout is in the stored templates ({plural(store.stored, 'template')}): no template of "
                 f"{'this shape' if len(tops) == 1 else 'these shapes'} is stored.")
        F.append(Finding("T1", "INFO", title, lines, numbers=dict(found=len(found), outlines=len(tops), templates=store.stored)))
    for r in found:
        m = r.match
        if not _judged(r):
            continue
        what = f"{m.piece.name} of \"{m.template.name}\""
        if m.flipped:
            lines = ([f"The outline fits both ways round. {cap(poss(T))} cut-outs land on the cut-outs of the layout only with the piece turned over."]
                     if m.settled == "cut-outs" else
                     [f"{cap(poss(T))} sink cabinet takes the cut-out of the layout only with the piece turned over."] if m.settled == "sink cabinet" else
                     [f"Turned over it fits within {fit_text(m.fit)}; the right way up "
                      + ("it does not fit." if m.direct_fit is None else
                         f"only within {fit_text(m.direct_fit)}." if m.direct_fit > m.fit + limits.SAME_FIT else
                         f"its outline is up to {both(m.direct_worst)} off the template's: a corner is on the other side.")])
            lines.append("A piece laid out as a mirror image is cut with its polished face down.")
            F.append(Finding("T2", "CRITICAL", f"{name(r, True)} is flipped compared with {poss(T)} template: it fits {what} only turned over.",
                             lines, piece=r.label, numbers=dict(fit=m.fit, direct_fit=m.direct_fit, turn=m.way.turn), at=r.outline.at))
        elif len(m.ways) > 1:
            F.append(Finding("T1", "INFO", f"{name(r, True)}: {_more_ways(m)}. Nothing that depends on the way round is judged.",
                             piece=r.label, numbers=dict(ways=len(m.ways)), at=r.outline.at))
        if m.extra:
            first = next((q for q in found if q is not r and q.match.piece is m.piece), None)
            F.append(Finding("T1", "CHECK", f"{name(r, True)} is {what} a second time: the template has one piece of this shape"
                             + (f", and {name(first)} of this program is that piece too." if first is not None else "."),
                             ["Two pieces of one shape in one program: is one of them a spare, or is one laid out by mistake?"],
                             piece=r.label, at=r.outline.at))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# T4: the shop's job by its name alone
# ---------------------------------------------------------------------------------------------------------------------
def by_name(job) -> list:
    """The caller took this program as the shop's job because its file name holds a customer's name (cnc_check:
    --named), and no outline of its layout fits a template: a piece split at a seam, or changed, no longer fits the
    templater's drawing. Said as a CHECK, so that nobody takes the silence of A1, A6 and A9 for "all is well"."""
    if not job.named or job.store is None or any(r.match is not None for r in job.st.rings if r.kind != "cut-out"):
        return []
    return [Finding("T4", "CHECK", f"No piece of this program fits {poss(T)} drawing exactly. It is taken as {poss(SHOP)} job by its name "
                    f"(customer {clean(job.named, 60)}).",
                    [f"The file name holds the name of a customer whose template {T} sent. A piece that was split at a seam or changed "
                     f"no longer fits the drawing.",
                     "The checks against the template did not run on it: the sink (A1), tall splashes (A6), the corner radius (A9), "
                     "and the checklist of the area."],
                    numbers=dict(customer=str(job.named)))]


# ---------------------------------------------------------------------------------------------------------------------
# T3: one area, several programs
# ---------------------------------------------------------------------------------------------------------------------
def _joint_rows(job) -> list | None:
    """The mitered and seam edges of this program's pieces, for its record (Task 73); None when a fault kept them (the record then
    says nothing of them, and the job's next program asks again)."""
    try:
        return joints.rows(job)
    except Exception:                    # noqa: BLE001  (never fails the check)
        if os.environ.get("CNC_DEBUG"):
            raise
        return None


def standing(job) -> list:
    F = []
    st = job.st
    job.record = areas.record(job.prog, st, _joint_rows(job))
    if job.blade:                        # Task 53: the record keeps the blade the checks used, and where it was read
        job.record["blade"] = {k: job.blade.get(k) for k in ("name", "kerf", "radius", "source")}
    job.record["slab"] = getattr(job.lay, "slab_id", None)       # Task 54: what is still to cut is kept by slab
    job.record["slab_box"] = job.lay.slab_box() if job.lay is not None else None         # Task 78: the slab may lie the other way round the next time
    job.record["used"] = job._cache.get("used", [])               # ... and the stone left for later it cut its pieces from
    if job.store is None:
        return F
    job.areas, twice, reposts = areas.stand(job.store, job.so_far, job.record)
    try:                                 # Task 58: the job block (never fails the check)
        from cnc.link import named
        job.jobs = areas.job_block(job.store, job.so_far, job.record, T, named)
    except Exception:                    # noqa: BLE001
        job.jobs = []
    by_label = {r.label: r for r in st.pieces}

    def where(e):
        r = by_label.get(e.get("label"))
        return r.outline.at if r is not None else None
    for e, h in twice:
        F.append(Finding("T3", "WARNING", f"Piece {e['label']} ({e['piece']} of \"{e['template']}\") was already cut in program "
                         f"\"{clean(h['program'], 80)}\"" + (f", sent {h['sent']}." if h.get("sent") else "."),
                         ["The template has no second piece of this shape, and the earlier program had it in another place on its slab.",
                          "If the first one broke, this is its remake. If not, one of the two programs cuts it by mistake."],
                         piece=e["label"] or "", numbers=dict(program=h["program"], sent=h.get("sent")), at=where(e)))
    for e, h in reposts:
        F.append(Finding("T3", "INFO", f"Piece {e['label']} ({e['piece']} of \"{e['template']}\") lies where program \"{clean(h['program'], 80)}\" "
                         "had it: the same layout posted again, not a second cut.", piece=e["label"] or ""))
    same = [h for h in areas.before(job.so_far, job.record) if job.record["layout"] and h.get("layout") == job.record["layout"]]
    if same and not reposts:
        F.append(Finding("T3", "INFO", f"This layout has the same pieces in the same places as program \"{clean(same[0]['program'], 80)}\""
                         + (f", sent {same[0]['sent']}" if same[0].get("sent") else "") + ": the same layout posted again."))
    for a in job.areas:
        F.append(Finding("T3", "INFO", a["line"], [f"{row['piece']}: {row['status']}." for row in a["rows"]],
                         numbers=dict(cut_here=a["cut_here"], pieces=a["pieces"], not_programmed=a["not_programmed"])))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# A1: the sink cut-out against the cabinet and the back wall
# ---------------------------------------------------------------------------------------------------------------------
def room_of(template, piece) -> tuple:
    """('kitchen' or 'vanity', how it was told)."""
    room = limits.ROOM_OF.get(template.type)
    if room:
        return room, f"the template is a {template.type}"
    deep = piece.long_short[1]
    room = "vanity" if deep <= limits.VANITY_DEEP + 1e-9 else "kitchen"
    kind = f"a {template.type} job" if template.type else "no kind of room"
    return room, f"the template names {kind}; the piece is {inch(deep)} deep, so it is judged as a {room}"


def _unit(v):
    d = math.hypot(v[0], v[1])
    return (v[0] / d, v[1] / d) if d > 1e-12 else None


def _seen(C, n, edges) -> list:
    """The edges of the piece that lie in the direction `n` from the cut-out C: each one a straight line from the
    cut-out's outline, along n, meets first. edges: [(colour, line)]."""
    ring = LineString(C.exterior.coords)
    k = int(min(240, max(24, ring.length / 0.5)))
    pts = shapely.get_coordinates(shapely.line_interpolate_point(ring, np.linspace(0.0, ring.length, k, endpoint=False)))
    rays = shapely.linestrings(np.stack([pts, pts + 5000.0 * np.array(n)], axis=1))
    starts = shapely.points(pts)
    D = np.full((len(edges), k), np.inf)
    for j, (_, g) in enumerate(edges):
        d = shapely.distance(starts, shapely.intersection(rays, g))
        D[j] = np.where(np.isnan(d), np.inf, d)
    first = D.argmin(axis=0)
    hit = sorted({int(j) for j, col in zip(first, range(k)) if np.isfinite(D[j, col])})
    return [edges[j] for j in hit]


def _back_edge(outline, n):
    """The two ends of the straight edge of a cut-out that faces the direction n, the outermost one; None: it has none."""
    c = outline.poly.centroid
    best = None
    for e in outline.edges:
        if e.kind != "line" or e.length < 0.25:
            continue
        d = _unit((e.p1[0] - e.p0[0], e.p1[1] - e.p0[1]))
        out = (-d[1], d[0])
        mid = e.mid
        if (mid[0] - c.x) * out[0] + (mid[1] - c.y) * out[1] < 0:
            out = (-out[0], -out[1])
        if out[0] * n[0] + out[1] * n[1] < math.cos(math.radians(45)):
            continue
        reach = mid[0] * n[0] + mid[1] * n[1]
        if best is None or reach > best[0] + 1e-9:
            best = (reach, e)
    return (best[1].p0, best[1].p1) if best else None


def _span(a, b) -> str:
    """'5 3/8" to 5 1/2"', or one value when both read the same."""
    lo, hi = sorted((a, b))
    return inch(lo) if inch(lo) == inch(hi) else f"{inch(lo)} to {inch(hi)}"


def _black_behind(C, n, walls, blacks):
    """The templater's black wall lines right behind these red edges, seen from the cut-out along n; None when he drew none there, or only
    behind less than half of it (the template check measures the same way, R3w)."""
    ring = LineString(C.exterior.coords)
    hits, seen, W = 0, {}, unary_union(walls)
    for q in np.linspace(0.0, ring.length, 60, endpoint=False):
        p = ring.interpolate(q)
        far = LineString([p, (p.x + n[0] * 5000.0, p.y + n[1] * 5000.0)]).intersection(W)
        if far.is_empty:
            continue
        hits, d = hits + 1, p.distance(far)
        past = LineString([(p.x + n[0] * (d + s), p.y + n[1] * (d + s)) for s in (0.0, limits.WALL_BLACK)])
        for j, g in enumerate(blacks):
            if past.intersects(g):
                seen.setdefault(j, set()).add(q)
    if not seen or len(set().union(*seen.values())) < 0.5 * hits:
        return None
    return unary_union([blacks[j] for j in seen])


def measure_sink(m, way, cut) -> dict:
    """One sink cut-out of the layout, measured inside the templater's drawing laid on the piece: to the two panels of
    the sink cabinet as drawn, to the wall behind it (his black line, else the red edge), to the polished edge in front of it."""
    tp, C = m.piece, cut.ring.poly
    box = cut.box
    into = (box or {}).get("into") or (cut.drawn.fact.get("into") if cut.drawn is not None else None)
    n = _unit(way.vec(into)) if into else None
    out = dict(label=cut.ring.label, panels=None, width=None, wall=None, ends=None, front=None, into=n, lines=[], box=None)
    edges = [(s.get("color"), LineString(way.pts(seg_points(s)))) for s in tp.segs if s.get("kind") != "circle"]
    if box is not None:
        out["box"] = [[way.pt(a), way.pt(b)] for a, b in box.get("lines") or []]
    if box is not None and box.get("panels"):
        panels = [LineString(way.pts(p)) for p in box["panels"]]
        out["panels"] = sorted(C.distance(g) for g in panels)
        out["panel_sides"] = list(zip(("left", "right"), (C.distance(g) for g in panels)))       # seen from the cabinet's front
        out["width"] = sorted((float(box["width_front"]), float(box["width_back"])))
        for g in panels:
            a, b = nearest_points(C, g)
            out["lines"].append(("panel", (a.x, a.y), (b.x, b.y), C.distance(g)))
    if n is not None:
        walls = [g for col, g in _seen(C, n, edges) if col == "red"]
        if walls:
            W = unary_union(walls)
            black = _black_behind(C, n, walls, [LineString(way.pts(seg_points(s))) for s in tp.fact.get("wall_lines") or [] if s.get("kind") != "circle"])
            out["wall_line"], W = ("red", W) if black is None else ("black", black)
            out["wall"] = C.distance(W)
            ends = _back_edge(cut.ring.outline, n)
            if ends:
                out["ends"] = sorted(Point(q).distance(W) for q in ends)
            a, b = nearest_points(C, W)
            out["lines"].append(("wall", (a.x, a.y), (b.x, b.y), out["wall"]))
        fronts = [g for col, g in _seen(C, (-n[0], -n[1]), edges) if col in ("green", "yellow")]
        if fronts:
            out["front"] = C.distance(unary_union(fronts))
    return out


def shown(d) -> float:
    """A distance at a sink as it is written, to 1/16": that number decides, as in the template check (R3f, R3w; Task 85)."""
    return round(d * 16) / 16


def sink_wall_limit(room, behind) -> float:
    """From the finished wall to the back of the cut-out at the least, so that the faucet fits: a vanity 5"; a kitchen by what is on the
    wall, a stone splash when that is not known."""
    if room == "vanity":
        return limits.SINK_WALL_VANITY
    return limits.SINK_WALL["tile" if behind == "tile" else "stone"]


def on_the_wall(job, t) -> tuple:
    """What goes on the wall behind the sinks of template t: ("stone", how), ("tile", how) or (None, how). Stone wins:
    the template's drawing or its email (its facts), its splash pieces or the tall splash to come behind a run, or
    splash strips this program cuts that are no template's piece. Tile: the drawing or the email says so. Then, when the
    template says nothing, the job's backsplash in Moraware (Task 52, `t.crm_wall`, which the CNC inbox asked for):
    its "how" starts "from Moraware"."""
    wall = t.facts.get("wall") if isinstance(t.facts.get("wall"), dict) else {}
    if wall.get("behind") == "stone":
        return "stone", f"from {poss(T)} template: {clean(wall.get('how') or '', 80)}"
    if any(p.kind in ("splash strip", "full-height splash") for p in t.pieces):
        return "stone", f"{poss(T)} drawing has splash pieces"
    if any(b.fact.get("what") == "tall splash to come" for b in t.blacks):
        return "stone", f"{poss(T)} drawing shows the tall splash to come"
    own = [r for r in job.st.pieces if r.match is None and template.is_strip(r.poly)]
    if own:
        return "stone", f"this program cuts {plural(len(own), 'splash strip')} that {'is' if len(own) == 1 else 'are'} in no template ({listing(r.label for r in own)})"
    if wall.get("behind") == "tile":
        return "tile", f"from {poss(T)} template: {clean(wall.get('how') or '', 80)}"
    crm = t.crm_wall or {}
    if crm.get("behind") in ("stone", "tile"):
        return crm["behind"], f"from Moraware: {clean(crm.get('how') or '', 80)}"
    if crm.get("how"):
        return None, f"nothing says what goes on the wall ({clean(crm['how'], 80)})"
    return None, "nothing says what goes on the wall"


def _a1_way(r, m, way, job):
    F, sinks = [], []
    t, tp = m.template, m.piece
    pl = link.placed(m, way)
    room, how = room_of(t, tp)
    behind, behind_how = on_the_wall(job, t)
    allow = 0.0          # the wall is where the templater drew it, bare studs or not (Task 45, the shop, 2026-12-15: he always
                         # allows the 1/2" of the sheetrock); the question is the template check's, once per email
    thick = limits.ON_WALL["tile" if behind == "tile" else "stone"]
    what = {"stone": "a stone splash", "tile": "tile"}.get(behind, "a stone splash assumed")
    if behind and behind_how.startswith("from Moraware"):
        what += ", from Moraware"        # the line says where it came from (Task 52)
    for cut in pl.cuts:
        c = cut.ring
        if cut.kind == "unknown":
            continue                     # added outside every sink cabinet: A10 says so (Task 46)
        if cut.kind != "sink":
            what = {"cooktop": "the cooktop's cut-out", "drop-in": "a drop-in sink's cut-out", "outlet": "an outlet",
                    "hole": "a round hole"}[cut.kind]
            F.append(Finding("A1", "INFO", f"{name(c, True)} is {what} ({'drawn red' if cut.drawn is not None else 'in the cabinet of the cooktop'}): "
                             "not checked against the cabinet or the wall.", piece=c.label, at=c.outline.at))
            continue
        s = measure_sink(m, way, cut)
        s["room"] = room
        sinks.append(s)
        who = (f"drawn by {T}" if cut.drawn is not None else f"added by {P} in the sink cabinet {T} drew")
        bits, lines, nums = [], [], dict(room=room, panels=s["panels"], wall=s["wall"], ends=s["ends"], front=s["front"], width=s["width"])
        anchors = _anchor_room(cut.box or {}, s["panels"][0]) if s["panels"] and room in limits.SINK_PANEL_ROOMS else None
        lim_p, lim_w = anchors["need"] if anchors else None, sink_wall_limit(room, behind)
        s.update(wall_limit=lim_w, allowance=allow, panel_limit=lim_p)
        if s["panels"]:
            a, b = s["panels"]
            asked = f"limit {inch(lim_p)}" if lim_p else "a vanity's are not judged" if room not in limits.SINK_PANEL_ROOMS else \
                "a farmhouse sink stands on its base: not judged"
            bits.append((f"{against(a, lim_p)} and {against(b, lim_p)}" if lim_p else f"{inch(a)} and {inch(b)}") + f" to the cabinet panels ({asked})")
            width = _span(*s["width"])
            lines.append(f"To the two panels of the sink cabinet as {T} drew them: {both(a)} and {both(b)}. The cabinet is {width} between the panels.")
            if anchors is not None:
                nums.update(lip=anchors["lip"], lip_given=anchors["given"], over=anchors["over"], over_given=anchors["seen"], anchors=anchors["room"],
                            held=anchors["held"], need=lim_p)
                lines.append(anchors["how"])
            if lim_p and shown(a) < shown(lim_p):
                side = min(s.get("panel_sides") or [("", a)], key=lambda x: x[1])[0]
                on_base = anchors["held"] == "base"
                F.append(Finding("A1", "CRITICAL", f"Sink {c.label} is {inch(a)} from the {side + ' ' if side else ''}panel of the sink cabinet: it needs "
                                 f"{inch(lim_p)}{' on its base' if on_base else ''}: {anchors['takes']}"
                                 f"{'' if on_base else f' + {inch(limits.ANCHOR_ROOM)} for the anchors'}. {anchors['lip_words']}: the lip "
                                 + (f"ends {inch(anchors['room'])} from the panel" if anchors["room"] >= 0
                                    else f"reaches {inch(-anchors['room'])} past the panel")
                                 + (f". If it sits on its base, {inch(anchors['base'])} is enough" if anchors["held"] is None else "")
                                 + ". Check the sink and the cabinet before cutting.",
                                 lines[-2:], piece=c.label, numbers=dict(nums, limit=0.0 if on_base else limits.ANCHOR_ROOM, side=side), at=c.outline.at))
        else:
            bits.append(f"no sink cabinet is drawn round it, so the panels are not judged")
        if s["wall"] is not None:
            lo, hi = s["ends"] or (s["wall"], s["wall"])
            apart = hi - lo > limits.SINK_ENDS
            fin = s["wall"] - allow                  # from the finished wall
            bits.append(f"{_span(lo, hi) if apart else inch(s['wall']) if allow else against(s['wall'], lim_w)} to the back wall"
                        + (f", {against(fin, lim_w)} to the finished wall" if allow else "") + f" (limit {inch(lim_w)}, {room}"
                        + ("" if room == "vanity" else f", {what}") + ")")
            line = "black wall line" if s.get("wall_line") == "black" else "red edge"
            wall_lines = [f"To the {line} behind it in {poss(T)} drawing: {both(s['wall'])} at the closest point"
                          + (f"; the two ends of its back edge are {both(lo)} and {both(hi)} from it." if apart else ".")]
            if room == "vanity":
                wall_lines.append(f"A vanity: at least {inch(lim_w)} from the finished wall, whatever is on it.")
            elif behind is None:
                wall_lines.append(f"{cap(behind_how)}: a stone splash {inch(thick)} thick is assumed, so {inch(lim_w)}. "
                                  f"With tile {inch(sink_wall_limit('kitchen', 'tile'))} would do.")
            else:
                wall_lines.append(f"On the wall: {what}, {inch(thick)} thick ({behind_how}), so {inch(lim_w)}.")
            if room != "vanity":
                wall_lines.append(f"With {what} on the wall, {inch(fin - thick)} is left for the faucet.")
            lines += wall_lines
            nums.update(behind=behind, allowance=allow)
            if shown(fin) < lim_w - limits.UNDER:
                F.append(Finding("A1", "WARNING", f"{name(c, True)} is {inch(s['wall']) if allow else against(s['wall'], lim_w)} from the back wall"
                                 + (f" as drawn, {against(fin, lim_w)} from the finished wall" if allow else "")
                                 + f": under {inch(lim_w)} ({room}" + ("" if room == "vanity" else f", {what}") + ").",
                                 wall_lines + ["The faucet and its handle need room behind the sink."],
                                 piece=c.label, numbers=dict(nums, limit=lim_w), at=c.outline.at))
        else:
            bits.append("no wall behind it (no red edge), so the back is not judged")
        if s["front"] is not None:
            bits.append(f"{inch(s['front'])} to the front edge")
        if s["width"]:
            bits.append(f"cabinet {_span(*s['width'])} between the panels")
        F.append(Finding("A1", "INFO", f"{name(c, True)}, a sink {who}, {room}: {'; '.join(bits)}.",
                         lines + [f"Piece {r.label} is {tp.name} of \"{t.name}\"; {how}."], piece=c.label, numbers=nums, at=c.outline.at))
    empty = [b for b, g in pl.boxes if not b.get("cooktop") and not any(c.box is b for c in pl.cuts)
             and not any(not g.is_empty and g.contains(mg.representative_point()) for _, mg in pl.missing)]
    if empty:
        F.append(Finding("A1", "INFO", f"Piece {r.label}: {plural(len(empty), 'sink cabinet')} of {poss(T)} drawing "
                         f"{'has' if len(empty) == 1 else 'have'} no cut-out in the layout.", piece=r.label))
    return F, sinks


def _anchor_room(box: dict, to_panel: float) -> dict | None:
    """The room for the sink's anchors between its lip and the nearer panel (Task 52): the distance from the cut-out to
    the panel, less the stone's overhang over the sink (the templater's sink line, else 1/8"), less the lip (his, else 1").
    need: what the cut-out needs to the panel, 1" more for the anchors than the sink itself (`base`), unless his words say that it sits on
    its base (Task 85). None: a farmhouse sink stands on its base, and nothing is judged."""
    if box.get("held") == "farmhouse":
        return None
    lip, over = box.get("lip"), box.get("over_sink")
    how = {"outline": "the outline he drew round the cut-out", "lip line": "his lip line"}.get(box.get("lip_how"), box.get("lip_how") or "")
    if lip is not None:
        lip_words = f"{cap(poss(T))} lip is {inch(lip)}" + (f" ({how})" if how else "")
    elif box.get("lip_known"):
        lip_words = f"{cap(T)} gave no lip, so the usual {inch(limits.SINK_LIP_USUAL)} is taken"
    else:
        lip_words = f"No lip of {poss(T)} is known (the template was stored before lips were kept), so the usual {inch(limits.SINK_LIP_USUAL)} is taken"
    lip_v = lip if lip is not None else limits.SINK_LIP_USUAL
    ring = over is None and box.get("lip_how") == "outline"      # the outline is the sink's rim itself: nothing comes on top (as the template check, R3f)
    over_v = over if over is not None else 0.0 if ring else limits.SINK_OVER_USUAL
    # in the template check's own words (rim_words there; the shop, 2026-12-26: "keep that in mind always as well as CNC checker")
    reveal, usual = f"{inch(over_v)} reveal", " (assumed)"
    if ring:
        takes = f"{inch(lip_v)} to the sink's outline"
    elif over is None and lip is None:
        takes = f"{reveal} + {inch(lip_v)} lip (both assumed)"
    else:
        takes = f"{reveal}{usual if over is None else ''} + {inch(lip_v)} lip{usual if lip is None else ''}"
    base, held = over_v + lip_v, box.get("held")
    need = base if held == "base" else base + limits.ANCHOR_ROOM
    how = (f"The sink's room to the panel: {takes}"
           + (f"; it sits on its base ({clean(box.get('held_how') or '', 80)}), so no anchors: {inch(need)}." if held == "base" else
              f" and {inch(limits.ANCHOR_ROOM)} for the anchors: {inch(need)}."))
    return dict(lip=lip_v, given=lip is not None, over=over_v, seen=over is not None, room=to_panel - over_v - lip_v, lip_words=lip_words, takes=takes,
                base=base, need=need, held=held, how=how)


def a1(job) -> list:
    F, unjudged = [], []
    st = job.st
    if job.store is None:
        return F
    for r in st.pieces:
        cuts = [c for c in st.cutouts if c.parent is r]
        m = r.match
        if m is None or m.black:
            unjudged += cuts
            continue
        if m.piece.by_shape != "top":
            continue                     # a splash strip, a full-height splash or a fireplace piece has no sink
        got = each_way(m, lambda w: _a1_way(r, m, w, job))
        if got is None:
            if cuts or m.piece.cutouts or m.piece.boxes:
                F.append(Finding("A1", "INFO", f"The cut-outs of piece {r.label} are not judged against the cabinet and the wall: {_more_ways(m)}.",
                                 piece=r.label, at=r.outline.at))
            continue
        F += got[0]
        job.sinks += got[1]
    if unjudged:
        one = len(unjudged) == 1
        F.append(Finding("A1", "INFO", f"Cut-out{'' if one else 's'} {listing(c.label for c in unjudged)} {'is' if one else 'are'} not judged against "
                         f"a cabinet or a wall: no template of {'its' if one else 'their'} piece's shape is stored.",
                         piece=", ".join(c.label for c in unjudged), numbers=dict(cutouts=len(unjudged))))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# A10: the cut-outs as the templater drew them, and his notes about them (Task 46)
# ---------------------------------------------------------------------------------------------------------------------
CUTOUT_WORD = {"outlet": "outlet", "sink": "sink cut-out", "cooktop": "cooktop cut-out", "drop-in": "drop-in sink cut-out", "hole": "hole",
               "cut-out": "cut-out", "library": "sink cut-out"}     # as the template check names them (its cutout_number)


def cutout_names(tp) -> dict:
    """{cut-out id: 'outlet 1' ...}: each cut-out of a template piece numbered per kind, left to right as drawn: the
    template check's own numbering (checker/template_check.py: cutout_number), so that both say "outlet 3"."""
    rows = sorted(((float(c.fact["at"][0]), c.id, CUTOUT_WORD.get(c.fact.get("kind"), "cut-out")) for c in tp.cutouts if c.fact.get("at")))
    out, counts = {}, {}
    for _, cid, w in rows:
        counts[w] = counts.get(w, 0) + 1
        out[cid] = f"{w} {counts[w]}"
    return out


def _drawn_words(tp, c) -> str:
    """'4 5/16" × 4", centre 92 1/4" from the left end': a drawn cut-out's size as it stands and where it is on its piece."""
    b, bb = c.poly.bounds, tp.fact.get("bbox") or tp.poly.bounds
    return f"{size(b[2] - b[0], b[3] - b[1])}, centre {inch((b[0] + b[2]) / 2 - bb[0])} from the left end"


def _said(n) -> str:
    """The templater's words, for a sentence that ends after them: without his last full stop."""
    return clean(n.get("quote"), 200).rstrip(" .")


def _quoted(n) -> str:
    """'"Ignored red outlet in the drawing."': his words in quotes, closing a sentence (a full stop after them when they
    end with none)."""
    q = clean(n.get("quote"), 200)
    return f'"{q}"' + ("" if q.endswith((".", "!", "?")) else ".")


def _or(items) -> str:
    """'A', 'A or B', 'A, B or C'."""
    items = [str(i) for i in items]
    return ", ".join(items[:-1]) + " or " + items[-1] if len(items) > 1 else "".join(items)


def _sides(g) -> list:
    q = list(g.minimum_rotated_rectangle.exterior.coords)[:4]
    return sorted((math.dist(q[0], q[1]), math.dist(q[1], q[2])))


def _a10_way(r, m, way):
    """A10 for one linked piece laid one way: (findings, the piece's line or None)."""
    t, tp = m.template, m.piece
    pl = link.placed(m, way)
    names = cutout_names(tp)
    notes = t.piece_notes(tp.id)
    every = t.email_notes            # the whole email's (Task 50): a box he left out of the drawing on purpose, on no piece
    said = {n.get("cutout"): n for n in notes if n.get("cutout")}
    moved = [n for n in notes if n.get("action") == "move"]
    on = {cut.drawn.id: cut for cut in pl.cuts if cut.drawn is not None}
    F, rows, problems = [], [], 0
    to_cut = as_drawn = 0
    for c in sorted(tp.cutouts, key=lambda c: names.get(c.id, "")):
        nm, cut, note = names.get(c.id, "cut-out"), on.get(c.id), said.get(c.id)
        g = way.geom(c.poly)
        if g.is_empty:
            continue
        q = g.representative_point()
        at = (q.x, q.y)
        cut_here = cut is not None and cut.ring.touched
        words = _drawn_words(tp, c)
        if note and note.get("action") == "do not cut":
            if not cut_here:
                rows.append(dict(name=nm, at=at, state=f"not cut, as {T} wrote", ok=True))
            else:
                problems += 1
                rows.append(dict(name=nm, at=at, state=f"cut, and {T} wrote not to", ok=False))
                F.append(Finding("A10", "CRITICAL", f"Piece {r.label}: {nm} ({words}) is cut, and {T} wrote not to cut it: \"{_said(note)}\".",
                                 [f"Piece {r.label} is {tp.name} of \"{t.name}\". Cut-out {cut.ring.label} of the layout lands on it."],
                                 piece=cut.ring.label or r.label, numbers=dict(cutout=nm, state="against note"), at=at))
            continue
        to_cut += 1
        if not cut_here:
            if note and note.get("action") == "move":
                rows.append(dict(name=nm, at=at, state=f"moved, as {T} wrote?", ok=True))
                continue
            problems += 1
            rows.append(dict(name=nm, at=at, state="not in the program", ok=False))
            there = (f"; the layout has cut-out {cut.ring.label} there, and no cut runs along it" if cut is not None else
                     "; the program has no cut-out there")
            F.append(Finding("A10", "WARNING", f"{cap(T)} drew {nm} ({words}) on piece {r.label}{there}: will it be cut on site?",
                             [f"Piece {r.label} is {tp.name} of \"{t.name}\"."], piece=r.label, numbers=dict(cutout=nm, state="missing"), at=at))
            continue
        if c.fact.get("kind") in ("sink", "library"):
            as_drawn += 1                # a sink is judged against its cabinet and the wall (A1), not against its drawn size
            rows.append(dict(name=nm, at=at, state="cut", ok=True))
            continue
        h = cut.ring.poly
        off = math.dist((g.centroid.x, g.centroid.y), (h.centroid.x, h.centroid.y))
        grow = max(abs(a - b) for a, b in zip(_sides(g), _sides(h)))
        if off <= limits.CUTOUT_SAME and grow <= limits.CUTOUT_SAME:
            if note and note.get("action") == "move":
                problems += 1
                rows.append(dict(name=nm, at=at, state=f"where it is drawn; {T} wrote to move it", ok=False))
                F.append(Finding("A10", "WARNING", f"Piece {r.label}: {T} wrote to move {nm} (\"{_said(note)}\"), and the program "
                                 f"cuts it where it is drawn ({words}).", [f"Piece {r.label} is {tp.name} of \"{t.name}\"."],
                                 piece=cut.ring.label or r.label, numbers=dict(cutout=nm, state="not moved"), at=at))
                continue
            as_drawn += 1
            rows.append(dict(name=nm, at=at, state="as drawn", ok=True))
            continue
        problems += 1
        what = (f"{inch(off)} from where {T} drew it" if off > limits.CUTOUT_SAME else "") + \
               ((" and " if off > limits.CUTOUT_SAME else "") + f"{inch(grow)} {'bigger' if sum(_sides(h)) > sum(_sides(g)) else 'smaller'}"
                if grow > limits.CUTOUT_SAME else "")
        rows.append(dict(name=nm, at=at, state=what, ok=False))
        F.append(Finding("A10", "WARNING", f"Piece {r.label}: {nm} is cut {what} ({T} drew it {words}).",
                         [f"Cut-out {cut.ring.label} of the layout is {size(*cut.ring.outline.own)}; {T}'s is {size(*_sides(g)[::-1])}. "
                          f"The same within {inch(limits.CUTOUT_SAME)} is taken as cut as drawn."],
                         piece=cut.ring.label or r.label, numbers=dict(cutout=nm, state="off", off=off, grow=grow), at=at))
    added = [cut for cut in pl.cuts if cut.drawn is None and cut.ring.touched and cut.box is None]
    for cut in added:
        c = cut.ring
        problems += 1
        rows.append(dict(name=f"cut-out {c.label}", at=tuple(c.outline.at), state=f"not in {poss(T)} drawing", ok=False))
        if every:                        # he left a box out of the drawing on purpose: a cut-out he did not draw may be that box
            F.append(Finding("A10", "CRITICAL", f"{name(c, True)} on piece {r.label} is not in {poss(T)} drawing, and {T} left a box out "
                             f"of the drawing on purpose: {_quoted(every[0])} Don't cut it until {T} says so.",
                             [f"Piece {r.label} is {tp.name} of \"{t.name}\". {cap(T)} drew no cut-out there, and it lies in none of his "
                              f"sink cabinets."] + [_email_line(n) for n in every],
                             piece=c.label, numbers=dict(cutout=f"cut-out {c.label}", state="added"), at=c.outline.at))
            continue
        if moved:
            level, why = "CHECK", f" {cap(T)} wrote to move one: \"{_said(moved[0])}\". Is this it, where he wants it?"
        else:
            level, why = "WARNING", ""
        F.append(Finding("A10", level, f"{name(c, True)} on piece {r.label} is not in {poss(T)} drawing: {T} drew no cut-out there, and it lies in "
                         f"none of his sink cabinets.{why}", [f"Piece {r.label} is {tp.name} of \"{t.name}\"."],
                         piece=c.label, numbers=dict(cutout=f"cut-out {c.label}", state="added"), at=c.outline.at))
    if not (tp.cutouts or added or notes):
        return F, None
    kinds = {c.fact.get("kind") for c in tp.cutouts} | ({"outlet"} if added and not tp.cutouts else set())
    what = "Outlets" if kinds <= {"outlet"} else "Cut-outs"
    parts = [f"{as_drawn} of {to_cut} as {T} drew {'it' if to_cut == 1 else 'them'}"] if to_cut else []
    parts += [f"{x['name']} not cut, as {T} wrote" for x in rows if x["state"] == f"not cut, as {T} wrote"]
    parts.append("nothing added" if not added else f"{plural(len(added), 'cut-out')} added")
    title = f"{what} on piece {r.label} ({tp.name}): " + ", ".join(parts) + "."
    lines = [f"{cap(poss(T))} note: \"{clean(n.get('quote'), 300)}\" ({n.get('action')}" + (f", {n['name']}" if n.get("name") else "")
             + (f", {clean(n.get('where'), 120)}" if n.get("where") else "") + ")." for n in notes]
    lines += [f"{x['name']}: {x['state']}." for x in rows]
    line = Finding("A10", "INFO", title, lines, piece=r.label,
                   numbers=dict(notes=len(notes), wide=len(every), ok=problems == 0, drawn=len(tp.cutouts), to_cut=to_cut, as_drawn=as_drawn,
                                added=len(added), cutouts=[dict(name=x["name"], at=list(x["at"]), state=x["state"], ok=x["ok"]) for x in rows]),
                   at=r.outline.at)
    return F, line


def _email_line(n) -> str:
    """A detail line of the templater's note of the whole email: 'The templater's note of the whole email: "…" (left out
    of the drawing, framed red, high at the far left, P2).'"""
    return (f"{cap(poss(T))} note of the whole email: \"{clean(n.get('quote'), 300)}\" ({n.get('action')}"
            + (f", {clean(n.get('where'), 120)}" if n.get("where") else "") + (f", {n['photo']}" if n.get("photo") else "") + ").")


def _same_note(a, b) -> bool:
    return all(clean(a.get(k) or "", 300).lower() == clean(b.get(k) or "", 300).lower() for k in ("action", "quote", "where"))


def _email_wide(job, judged: dict) -> list:
    """The program's one line about the templater's notes of the whole email (Task 50): every piece found in a template
    of that email is covered by them; was anything he did not draw added on any of them? judged: {piece label: the
    labels of the cut-outs added on it}, or None for a piece not judged (it fits more than one way)."""
    every, covered = [], []
    for r in job.st.pieces:
        m = r.match
        if m is None or m.black or not m.template.email_notes:
            continue
        covered.append(r.label)
        every += [n for n in m.template.email_notes if not any(_same_note(n, x) for x in every)]
    if not every:
        return []
    added = {p: judged[p] for p in covered if judged.get(p)}
    unjudged = [p for p in covered if p in judged and judged[p] is None]
    clear = [p for p in covered if p not in added and p not in unjudged]
    parts = [f"{'cut-out' if len(cs) == 1 else 'cut-outs'} {listing(cs)} added on {p}" for p, cs in added.items()]
    parts += [f"nothing added on {_or(clear)}"] if clear else []
    parts += [f"{'piece' if len(unjudged) == 1 else 'pieces'} {listing(unjudged)} not judged"] if unjudged else []
    quotes = list(dict.fromkeys(clean(n.get("quote"), 200) for n in every))
    boxes = "one box" if len(every) == 1 else plural(len(every), "box", "boxes")
    title = f"{cap(T)} left {boxes} out of the drawing on purpose (" + "; ".join(f'"{q}"' for q in quotes) + "): " + ", ".join(parts) + "."
    lines = [_email_line(n) for n in every]
    lines.append(f"It covers every piece of the program found in a template of that email: {listing(covered)}. A cut-out "
                 f"{T} did not draw on {'it' if len(covered) == 1 else 'any of them'} is CRITICAL until he says it is not that box.")
    return [Finding("A10", "INFO", title, lines, piece="",
                    numbers=dict(notes=len(every), scope="email", ok=not added and not unjudged, pieces=covered,
                                 added=[c for cs in added.values() for c in cs], unjudged=unjudged))]


def _twin(m):
    """Task 71: the other part of the same top, cut at its seam, as big as this one within limits.TWIN and with other cut-outs;
    None: there is none. The CNC programmer adds half the blade at a seam, so the outline cannot tell the two apart (half of
    an island fitted the half without the sink, and its sink was "not in the drawing")."""
    whole = getattr(m.piece, "whole", None)
    return next((q for q in (whole.parts if whole is not None else []) if q.id != m.piece.id and len(q.cutouts) != len(m.piece.cutouts)
                 and all(abs(a - b) <= limits.TWIN for a, b in zip(q.long_short, m.piece.long_short))), None)


def a10(job) -> list:
    """Every piece of the program found in a template: is each cut-out the templater drew cut, as he drew it (the same
    size and place within CUTOUT_SAME), is one he said not to cut left out, and is anything cut that he did not draw? A
    piece with his notes about its cut-outs always gets a line (INFO, with the count): the chat shows it, also when the
    program is clean (service/inbox.py). A box he left out of the drawing on purpose covers his whole email (Task 50):
    every piece found in a template that carries the note, with one line for the program first (`_email_wide`)."""
    F, judged = [], {}
    if job.store is None:
        return F
    for r in job.st.pieces:
        m = r.match
        if m is None or m.black:
            continue
        if _twin(m) is not None:
            judged[r.label] = None
            F.append(Finding("A10", "INFO", f"The cut-outs of piece {r.label} are not judged against {poss(T)} drawing: {m.piece.whole.name} is cut at "
                             "its seam into two parts of the same size, and only one of them has a cut-out.", piece=r.label, at=r.outline.at))
            continue
        got = each_way(m, lambda w: _a10_way(r, m, w))
        if got is None:
            judged[r.label] = None
            if m.piece.cutouts:
                F.append(Finding("A10", "INFO", f"The cut-outs of piece {r.label} are not judged against {poss(T)} drawing: {_more_ways(m)}.",
                                 piece=r.label, at=r.outline.at))
            continue
        judged[r.label] = [f.piece for f in got[0] if f.numbers.get("state") == "added"]
        F += got[0]
        if got[1] is not None:
            F.append(got[1])
    return _email_wide(job, judged) + F


# ---------------------------------------------------------------------------------------------------------------------
# A6: tall splashes must not be cut together with the counters
# ---------------------------------------------------------------------------------------------------------------------
def tall_what(r) -> str:
    """'tall splash', or what the template checker takes the black outline for when it is not one: 'knee wall'."""
    what = r.match.piece.fact.get("what") if r.tall == "black outline" else None
    return what if what and "splash" not in what else "tall splash"


def kept_words(r) -> str:
    """What a shape of the layout that is not cut here is, in a few words, for the sheet and for the slab's photo: 'later' (Task 58), 'cut Dec 15'
    (stone an earlier program on this slab cut, Task 49), 'taken as cut', the CNC programmer's own words for it (Task 65), else 'no cuts'."""
    if r.kind == "layout only":
        return clean((getattr(r, "marked", None) or {}).get("words") or "For Layout Only", 24)
    if r.tall:
        return f"{tall_what(r)}, not cut"
    if getattr(r, "gone", None):
        return f"cut {_day(r.gone['sent'])}".strip()
    cls = (getattr(r, "later", None) or {}).get("cls")
    return {"still to cut": "later", "taken as cut before": "taken as cut", FREE: FREE}.get(cls, "no cuts")


def tall_name(r, capital: bool = True) -> str:
    what = tall_what(r)
    txt = f"{what} {r.label} ({size(*r.outline.own)})" if r.label else f"the {what} of {size(*r.outline.own)}"
    return cap(txt) if capital else txt


def a6(job) -> list:
    F = []
    st = job.st
    counters = [r for r in st.pieces if not r.tall]
    for r in (q for q in st.rings if q.tall):
        m = r.match
        if r.tall == "label":
            how = 'It is labelled "For Layout Only".'
        else:
            what = m.piece.fact.get("what")
            how = (f"It fits a black outline of {poss(T)} drawing \"{m.template.name}\" within {fit_text(m.fit)}"
                   + (f": {clean(m.piece.fact.get('text') or what, 120)}." if what else "."))
        if r.tall_cut and counters:
            cuts = (f"It is cut free at step {r.freed_at}." if r.freed_at is not None else
                    f"{plural(len(r.own_steps), 'cut')} of its own: step {listing(r.own_steps)}.")
            later = ("A tall splash may be in the layout to show where it will come from. It is templated and cut later."
                     if tall_what(r) == "tall splash" else f"{cap(T)} drew this outline black: it is not a piece of the template.")
            F.append(Finding("A6", "WARNING", f"{tall_name(r)} is cut together with the counters.",
                             [how, cuts, f"This program also cuts {listing(name(q) for q in counters[:6])}" + (" and more." if len(counters) > 6 else "."), later],
                             piece=r.label, step=(r.own_steps[0] if r.own_steps else r.freed_at), numbers=dict(steps=list(r.own_steps)), at=r.outline.at))
        elif r.tall_cut:
            F.append(Finding("A6", "INFO", f"{tall_name(r)} is cut by this program, which cuts no counter with it.", [how], piece=r.label, at=r.outline.at))
        else:
            along = f" Cuts of the pieces beside it run along it: step {listing(r.steps)}." if r.steps else ""
            F.append(Finding("A6", "INFO", f"{tall_name(r)} is in the layout and is not cut.", [how + along], piece=r.label,
                             numbers=dict(steps=list(r.steps)), at=r.outline.at))
    return F


# ---------------------------------------------------------------------------------------------------------------------
# A9: a radius on every exposed corner
# ---------------------------------------------------------------------------------------------------------------------
WHY = {"outside": "an outside corner between two polished edges", "inside": "an inside corner"}


def _pair(V, corners):
    best = min(corners, key=lambda c: math.dist(c["vertex"], V), default=None)
    return best if best is not None and math.dist(best["vertex"], V) <= limits.CORNER_NEAR else None


def _estimate(V, turn, poly) -> dict:
    """With an outline whose lines do not chain: the radius at a corner from how far the outline stays off the point
    where the two edges would meet."""
    k = 1 / math.cos(math.radians(min(float(turn), 170.0) / 2)) - 1
    d = Point(V).distance(poly.exterior)
    return dict(vertex=V, at=V, radius=(d / k if k > 1e-6 else 0.0), turn=turn)


def _radius(v: float) -> str:
    return f"R {inch(v)}"


def _a9_way(r, m, way):
    F, marks = [], []
    t, tp = m.template, m.piece
    rule, rmin = t.corner_rule, t.min_radius
    turn, rmax = float(rule.get("min_turn", 20.0)), float(rule.get("max_radius", 12.0))
    mine = layout.corners(r.outline, turn, rmax)
    need = [c for c in tp.corners if c.get("needs_radius")]
    good = []
    for c in need:
        V = way.pt(c["vertex"])
        got = _pair(V, mine) if mine is not None else _estimate(V, c.get("turn", 90.0), r.poly)
        drew = 0.0 if c.get("square") else float(c.get("radius") or 0.0)
        why = WHY.get(c.get("stone"), "a corner that needs a radius")
        if got is None:
            F.append(Finding("A9", "CHECK", f"Piece {r.label}: the {c.get('stone')} corner {T} drew at {point(V)} is not there in the layout.",
                             [f"It is {why}, and it needs a radius. The outline of the layout is different at this place."],
                             piece=r.label, at=V))
            marks.append(dict(at=V, text="?", ok=False))
        elif got["radius"] < rmin:
            F.append(Finding("A9", "WARNING", f"Piece {r.label}: the {c.get('stone')} corner at {point(V)} is square, and it needs a radius.",
                             [(f"{cap(T)} drew {_radius(drew)}, it is gone in {poss(P)} file." if drew >= rmin else
                               f"{cap(T)} drew it square and {P} did not add one."),
                              f"It is {why} of {tp.name} of \"{t.name}\"."],
                             piece=r.label, numbers=dict(drawn=drew, radius=got["radius"], stone=c.get("stone"), least=rmin), at=V))
            marks.append(dict(at=V, text="square", ok=False))
        else:
            good.append(f"{_radius(got['radius'])} {c.get('stone')}" + ("" if drew >= rmin else f", added by {P}"))
            marks.append(dict(at=tuple(got["at"]), text=_radius(got["radius"]), ok=True))
    parts = []
    if need:
        each = [(f"{good.count(g)} × " if good.count(g) > 1 else "") + g for g in dict.fromkeys(good)]
        parts.append(f"{plural(len(need), 'corner needs', 'corners need')} a radius and "
                     + ("it has one" if len(need) == 1 and len(good) == 1 else "all have one" if len(good) == len(need) else f"{len(good)} of them have one")
                     + (f": {', '.join(each)}" if each else ""))
    else:
        parts.append(f"none of its {plural(len(tp.corners), 'corner')} needs a radius")
    for cut in link.placed(m, way).cuts:
        c = cut.ring
        if cut.kind != "sink" or (cut.drawn is not None and not cut.drawn.fact.get("polished", True)):
            continue
        cs = layout.corners(c.outline, turn, rmax)
        if cs is None:
            parts.append(f"the corners of cut-out {c.label} could not be read: its lines do not chain")
            continue
        theirs = [(way.pt(x["vertex"]), x) for x in (cut.drawn.corners if cut.drawn is not None else [])]
        square = []
        for x in cs:
            near = min(theirs, key=lambda vx: math.dist(vx[0], x["vertex"]), default=None)
            drawn = near[1] if near is not None and math.dist(near[0], x["vertex"]) <= limits.CORNER_NEAR else None
            if drawn is not None and not drawn.get("needs_radius"):
                continue                 # the template checker asks no radius at this corner (an appliance edge)
            if x["radius"] < rmin:
                square.append((x, drawn))
        if square:
            lines = []
            for x, drawn in square:
                had = None if drawn is None else (0.0 if drawn.get("square") else float(drawn.get("radius") or 0.0))
                lines.append(f"At {point(x['vertex'])}: " + (f"{P} added this cut-out and left the corner square." if had is None else
                                                             f"{T} drew {_radius(had)}, it is gone in {poss(P)} file." if had >= rmin else
                                                             f"{T} drew it square and {P} did not add one."))
                marks.append(dict(at=tuple(x["vertex"]), text="square", ok=False))
            F.append(Finding("A9", "WARNING", f"{name(c, True)}: {plural(len(square), 'corner is', 'corners are')} square. "
                             "A polished sink cut-out needs a radius at every corner.", lines, piece=c.label,
                             numbers=dict(square=len(square), corners=len(cs)), at=tuple(square[0][0]["vertex"])))
        radii = list(dict.fromkeys(_radius(x["radius"]) for x in cs if x["radius"] >= rmin))
        parts.append(f"cut-out {c.label}: {plural(len(cs), 'corner')}" + (f", {' and '.join(radii)}" if radii else "")
                     + (f", {len(square)} square" if square else ""))
        if cs and not square:
            q = c.outline.at
            marks.append(dict(at=q, text=f"{len(cs)} × {radii[0]}" if len(radii) == 1 else "all round", ok=True, inside=c))
    F.append(Finding("A9", "INFO", f"Piece {r.label}: " + "; ".join(parts) + ".", [f"Piece {r.label} is {tp.name} of \"{t.name}\"."],
                     piece=r.label, numbers=dict(need=len(need), have=len(good)), at=r.outline.at))
    return F, marks


def _as_drawn(rows: list) -> tuple:
    """Task 71, a drawing of another templater's: the corners he drew square himself are not one line each (his drawings have a radius
    where he wants one, 10 of 29 corners in the ones at hand; a top of his can have eight square ones): (the other rows, these corners).
    Since Task 74 they go into the program's one line (corners.finding). A radius he drew that is gone in the program stays a line of
    its own."""
    own = [f for f in rows if f.rule == "A9" and f.level == "WARNING" and (f.numbers or {}).get("drawn", 1.0) < (f.numbers or {}).get("least", 0.0)]
    return [f for f in rows if f not in own], [dict(at=tuple(f.at), inside=f.numbers.get("stone") == "inside") for f in own]


def a9(job) -> list:
    """A radius on every exposed corner: by the drawing behind the piece, the templater's (a line for each square corner) or another
    manager's; with none, by the CNC programmer's marks (Task 74, cnc/corners.py). The square corners where the templater's drawing does
    not stand behind the piece are one finding for the whole program."""
    F, never, square = [], {}, []
    for r in job.st.pieces:
        m = r.match
        if m is None:
            continue                     # by the marks, below
        if m.black:
            continue                     # a tall splash: A6 speaks of it
        if m.piece.never_asked:
            never.setdefault(m.piece.never_asked, []).append(r)
            continue
        got = each_way(m, lambda w: _a9_way(r, m, w))
        if got is None:
            F.append(Finding("A9", "INFO", f"The corners of piece {r.label} are not judged: {_more_ways(m)}.", piece=r.label, at=r.outline.at))
            continue
        rows, own = (got[0], []) if job.known is None else _as_drawn(got[0])
        F += rows
        if own:
            square.append((r, own, m.template.name))
        job.corner_marks += got[1]
    for why, rs in never.items():        # one line for the pieces whose corners are never asked for a radius, and why
        F.append(Finding("A9", "INFO", f"Piece{'' if len(rs) == 1 else 's'} {listing(r.label for r in rs)}: corners not checked: {why}.",
                         [f"Piece {r.label} is {r.match.piece.name} of \"{r.match.template.name}\"." for r in rs],
                         piece=", ".join(r.label for r in rs), numbers=dict(pieces=len(rs))))
    marked, said = corners.by_marks(job)
    job.corner_marks += [dict(at=c["at"], text="square", ok=False) for _, cs in marked for c in cs]
    one = corners.finding(square + [(r, cs, None) for r, cs in marked])
    return ([one] if one else []) + F + said


# ---------------------------------------------------------------------------------------------------------------------
# A12: every mitered edge, named in every message (Task 53; the shop, 2026-12-16: "I need agent to distinguis cuts under 45
# degree either it is miter or waterfalls ... In the report nothing says that it is 45 degree")
# ---------------------------------------------------------------------------------------------------------------------
PURPLE = ("magenta", "colour#6")        # the templater's purple edge; "colour#6" in facts stored before Task 53


def _miter_side(r, s) -> str:
    """Which edge of piece r (as it lies on the table) a tilted cut runs along: left, right, bottom or top."""
    b = r.poly.bounds
    (x0, y0), (x1, y1) = s.start, s.end
    if abs(x1 - x0) <= abs(y1 - y0):
        x = (x0 + x1) / 2
        return "left" if abs(x - b[0]) <= abs(x - b[2]) else "right"
    y = (y0 + y1) / 2
    return "bottom" if abs(y - b[1]) <= abs(y - b[3]) else "top"


def own_size(r) -> tuple:
    """A piece's own width and height, turned with it (Task 53; since Task 56 the outline's own, `Outline.own`, which
    every line that names a piece by its size says): Job A's island, 74 5/8" x 40 9/16" as the templater drew it, lies
    0.2 degrees off the slab's axes, and its box on them is 74 3/4" x 40 13/16". Width along the slab's x."""
    return r.outline.own


def drawn_purple(r) -> str:
    """'mitered where the templater drew it purple', for a piece found in a template with a purple edge; else ''."""
    m = r.match
    if m is not None and not m.black and any(s.get("color") in PURPLE for s in m.piece.segs):
        return f"mitered where {T} drew it purple"
    return ""


def miter_for(r, sides: list) -> str | None:
    """What a mitered piece is for, from what is known: the templater's template it is (a waterfall by his drawing or by its
    name; he drew the edge purple), else its shape."""
    m = r.match
    if m is not None and not m.black and (m.piece.kind == "waterfall" or "waterfall" in m.template.name.lower()):
        return "a waterfall"
    if drawn_purple(r):
        return drawn_purple(r)
    own = own_size(r)
    w, h = sorted(own, reverse=True)
    along_long = [sd for sd in sides if (sd in ("left", "right")) == (own[1] >= own[0])]
    if h < limits.MITER_STRIP and along_long:
        return "a mitered edge strip"
    if len(set(sides)) >= 4:
        return "mitered all round (to its miters)"
    if h >= limits.MITER_PANEL_MIN and w <= limits.MITER_PANEL_MAX and len(set(sides)) == 1:
        return "a waterfall or panel"
    if h >= limits.MITER_COUNTER and len(along_long) < len(sides):
        return "the counter's end of a miter joint"
    return None


def _along(line, edge, near: float) -> float:
    """How much of `edge` a cut's line runs beside, within `near` of it."""
    return edge.intersection(line.buffer(near)).length


def _miters_way(r, m, way, job):
    """A12's comparison with the templater's drawing, one way the template piece may lie (Task 53): a 45° cut along an
    edge he did not draw purple is CRITICAL (that edge cannot be made square again); a purple edge the program cuts square,
    with no tilted cut along it, a WARNING (it can still be mitered)."""
    st, tp = job.st, m.piece
    purple = [LineString(way.pts(seg_points(s))) for s in tp.segs if s.get("color") in PURPLE and s.get("kind") != "circle"]
    edges = [LineString(way.pts(seg_points(s))) for s in tp.segs if s.get("kind") != "circle"]
    near = limits.MITER_NEAR
    F = []
    mine = [st.steps[n - 1] for n in r.steps if st.steps[n - 1].is_blade and len(st.steps[n - 1].pts) > 1]
    for s in mine:
        line = LineString(s.pts)
        if s.kind != "miter":
            continue
        along = max((_along(line, e, near) for e in edges), default=0.0)
        if along < limits.MITER_MIN:
            continue
        if not any(_along(line, g, near) >= limits.MITER_MIN for g in purple):
            side = _miter_side(r, s)
            F.append(Finding("A12", "CRITICAL", f"Step {s.n} cuts {r.label}'s {side} edge at {float(s.angle or 0):g}°, and {T} did not draw it "
                             "purple (mitered): that edge cannot be made square again.",
                             [f"Piece {r.label} is {tp.name} of \"{m.template.name}\". {cap(T)} draws a mitered edge purple; this one is not."],
                             piece=r.label, step=s.n, numbers=dict(side=side, length=round(along, 3), angle=s.angle), at=_mid(s.start, s.end)))
    for g in purple:
        tilted = [s for s in mine if s.kind == "miter" and _along(LineString(s.pts), g, near) >= limits.MITER_MIN]
        square = [s for s in mine if s.kind != "miter" and _along(LineString(s.pts), g, near) >= limits.MITER_MIN]
        if square and not tilted:
            s = square[0]
            side = _miter_side(r, s)
            F.append(Finding("A12", "WARNING", f"{cap(T)} drew {r.label}'s {side} edge purple (mitered, 45°), and step {s.n} cuts it square: "
                             "it can still be mitered.", [f"Piece {r.label} is {tp.name} of \"{m.template.name}\"."],
                             piece=r.label, step=s.n, numbers=dict(side=side, length=round(g.length, 3)), at=_mid(s.start, s.end)))
    return F, None


def a12(job) -> list:
    """One INFO line per piece with a mitered edge (a cut with the blade tilted): which edge, how long, which step, at
    what angle, and what the piece is for. The chat shows it in every message (service/inbox.py). For a piece found in
    a template: a 45° cut where the templater drew no purple edge is CRITICAL, a purple edge cut square a WARNING. Then his marks
    (`miter_marks`) and the joints whose two sides are programmed for different stone (`thicknesses`, Task 74)."""
    F = []
    st = job.st
    if job.store is not None:
        for r in st.pieces:
            m = r.match
            if m is None or m.black:
                continue
            per = [_miters_way(r, m, w, job)[0] for w in m.ways]      # a finding stands only when every way gives it:
            if per:                                                    # a way that explains the cut leaves it unsaid
                keys = [{(f.level, f.step, f.numbers.get("side")) for f in fs} for fs in per]
                both = set.intersection(*keys)
                F += [f for f in per[0] if (f.level, f.step, f.numbers.get("side")) in both]
    for r in st.pieces:
        cuts = [st.steps[n - 1] for n in r.steps if st.steps[n - 1].kind == "miter"]
        if not cuts:
            continue
        rows = [(_miter_side(r, s), s) for s in cuts]
        angles = sorted({round(float(s.angle or 0.0), 1) for _, s in rows})
        parts = [f"{r.label}'s {side} edge, {inch(s.length)}, step {s.n}" for side, s in rows]
        role = joints.role(job, r)                   # Task 73: what it joins says more than its shape; the template's word stays beside it
        what = ", ".join(w for w in (role, drawn_purple(r)) if w) if role else miter_for(r, [side for side, _ in rows])
        title = (f"Miters: {'; '.join(parts)} ({', '.join(f'{a:g}' for a in angles)}°)."
                 + (f" {r.label} ({size(*r.outline.own)}) is {what}." if what else ""))      # its own size, as every line of the report
        F.append(Finding("A12", "INFO", title, [f"Step {s.n}: the blade tilted {float(s.angle or 0):g}°, along {r.label}'s {side} edge." for side, s in rows],
                         piece=r.label, numbers=dict(miters=[dict(side=side, step=s.n, length=round(s.length, 4), angle=s.angle) for side, s in rows],
                                                     purpose=what)))
    return F + miter_marks(job) + thicknesses(job)


def marked_sides(o) -> str:
    """'all 4 edges', 'its top edge', 'its left, top and right edges': the edges of an outline the CNC programmer marked "Miter"."""
    return sides_words(o, [m["side"] for m in o.miters])


def sides_words(o, sides) -> str:
    """The marked edges of an outline in words; two or more on one side of it are counted ('its left and 2 top edges')."""
    if set(sides) == {"left", "right", "top", "bottom"} and len(sides) == 4 and o.poly.area >= 0.98 * o.own[0] * o.own[1]:
        return "all 4 edges"                         # a rectangle, marked all round
    said = [sd if sides.count(sd) == 1 else f"{sides.count(sd)} {sd}" for sd in dict.fromkeys(sides)]
    return f"its {listing(said)} edge{'s' if len(sides) > 1 else ''}"


def _marked_cut(job, line) -> tuple:
    """How a marked edge is cut: (inches of it cut by plain cuts, inches cut by tilted cuts, the plain steps). A cut makes
    the edge where its cut through the stone covers it (sequence.zones, as for "cut free")."""
    from cnc.sequence import zones
    edge = LineString(line)
    plain, tilted, steps = [], [], []
    for s in job.st.steps:
        if s.kind == "pierce":
            continue
        z = zones(s.op, job.machine, job.thickness)[0]
        g = edge.intersection(z) if z is not None else None
        if g is None or g.length <= 1e-6:
            continue
        if s.kind == "miter" or (s.kind == "jet" and s.angle):
            tilted.append(g)
        else:
            plain.append(g)
            if g.length >= limits.MITER_MARK_CUT * edge.length:
                steps.append(s.n)
    return (unary_union(plain).length if plain else 0.0), (unary_union(tilted).length if tilted else 0.0), steps


def miter_marks(job) -> list:
    """Task 65 (the shop, 2026-12-17: "all 4 edges are cut under 45 degree and it is clearly stated as text "MIter" on each
    edge if I open alfacam. I want agent to read such kind of thinga and pull that info"): the edges the CNC programmer
    marked "Miter" or "XMiter" in the layout (cnc/layout.py: `Outline.miters`). One INFO line for the program, in every
    message, naming them per outline, cut here or not. And for a piece this program cuts: a marked edge that plain cuts
    make (MITER_MARK_CUT of it or more) with no tilted cut along it (the blade or the waterjet at an angle) is a WARNING, one per
    piece (Task 73; a CHECK before, which never reached WhatsApp)."""
    st, F = job.st, []
    tops = [r for r in st.pieces + st.no_cuts + st.layout_only if getattr(r.outline, "miters", None)]
    if not tops:
        return F
    texts = list(dict.fromkeys(m["text"] for r in tops for m in r.outline.miters))
    one = len(texts) == 1
    parts, rows = [], []
    for r in tops:
        who = r.label if r.label else f"the {size(*r.outline.own)} outline (not cut here)"
        mine = list(dict.fromkeys(m["text"] for m in r.outline.miters))
        parts.append(f"{who} {marked_sides(r.outline)}" + ("" if one else " " + " and ".join(f'"{t}"' for t in mine)))
        rows.append(dict(piece=r.label or None, size=size(*r.outline.own), cut=bool(r.label), text=mine,
                         sides=[m["side"] for m in r.outline.miters], lengths=[round(LineString(m["line"]).length, 3) for m in r.outline.miters]))
    n = sum(len(r.outline.miters) for r in tops)
    F.append(Finding("A12", "INFO", f"{cap(P)} marked {plural(n, 'edge')} " + (f'"{texts[0]}"' if one else "as mitered") + f": {'; '.join(parts)}.",
                     piece=", ".join(r.label for r in tops if r.label), numbers=dict(kind="marked", marks=rows)))
    for r in tops:
        if not r.label:
            continue
        square = []
        for m in r.outline.miters:
            plain, tilted, steps = _marked_cut(job, m["line"])
            L = LineString(m["line"]).length
            if plain >= limits.MITER_MARK_CUT * L and tilted < limits.MITER_MARK_CUT * L:
                square.append((m, steps))
        if not square:
            continue
        sides = [m["side"] for m, _ in square]
        steps = sorted({k for _, ks in square for k in ks})
        text = " and ".join(f'"{t}"' for t in dict.fromkeys(m["text"] for m, _ in square))
        several = len(sides) > 1
        lengths = [inch(LineString(m["line"]).length) for m, _ in square]
        joins = _joins_tilted(job, r, [m for m, _ in square])
        F.append(Finding("A12", "WARNING", f"{r.label}'s {listing(sides)} edge{'s' if several else ''}, {listing(lengths)}, {'are' if several else 'is'} marked "
                         f"{text}, but " + (f"step{'s' if len(steps) > 1 else ''} {listing(steps)} cut{'' if len(steps) > 1 else 's'} " if steps else "the program cuts ")
                         + f"{'them' if several else 'it'} straight, at 90°." + joins,
                         [f"{cap(m['side'])} edge, {inch(LineString(m['line']).length)}: no cut with the blade or the waterjet tilted runs along it"
                          + (f"; step {listing(ks)} cuts it with the tool upright." if ks else ".") for m, ks in square],
                         piece=r.label, step=(steps[0] if steps else None),
                         numbers=dict(kind="marked", sides=sides, steps=steps, lengths=[round(LineString(m["line"]).length, 3) for m, _ in square]),
                         at=_mid(square[0][0]["line"][0], square[0][0]["line"][-1])))
    return F


def _joins_tilted(job, r, marks) -> str:
    """Task 73: ' The edge it joins is mitered (Kitchen_4, step 5).': what a marked edge that is cut straight goes to, when that is
    known and cut at an angle, here or in another program of the job; '' when it is not."""
    from cnc.layout import edge_key
    keys = {edge_key(m["line"]) for m in marks}
    for e in joints.join(job):
        if e.r is not r or edge_key(e.line) not in keys:
            continue
        if e.mate is not None and e.mate.steps:
            return f" The edge it joins is mitered ({e.mate.r.label}, step {e.mate.steps[0]})."
        if e.other is not None and e.other.get("steps"):
            return f" The edge it joins is mitered ({e.other['short']}, step {e.other['steps'][0]})."
    return ""


def thicknesses(job) -> list:
    """Task 74 (the shop, 2026-12-22: "Yes, a warning"): two mitered edges that join (joints.join), here or in another program of the job
    (its newest save, which the caller gives), cut for stone of two thicknesses more than MITER_THICK apart: a WARNING, one per other
    program. A real case: an island's top set to 1 3/8", its waterfall leg to 1 1/4"."""
    F, away = [], {}
    for e in joints.join(job):
        mine = joints.thickness_of(job, e) if e.miter and e.r.label else None
        if mine is None:
            continue
        if e.mate is not None:
            theirs, f = joints.thickness_of(job, e.mate), e.mate
            if theirs is not None and mine - theirs > limits.MITER_THICK:            # each pair once: from its thicker side
                F.append(_two_thick(job, [e], mine, theirs, f"{f.r.label}'s {f.side} edge{_step_of(f.steps)}",
                                    f"The first is cut for {inch(mine)} stone, the second for {inch(theirs)}.", f.r.label, []))
        elif e.other is not None and isinstance(e.other.get("thickness"), (int, float)) and abs(mine - e.other["thickness"]) > limits.MITER_THICK:
            away.setdefault((e.other["program"], mine, e.other["thickness"]), []).append(e)
    for (program, mine, theirs), es in away.items():
        short = es[0].other["short"]
        to = f"{listing(dict.fromkeys(e.other['label'] for e in es))} of {short}"
        F.append(_two_thick(job, es, mine, theirs, to, f"This program is set for {inch(mine)} stone, {short} for {inch(theirs)}.", to, [program]))
    return F


def _step_of(steps) -> str:
    return f" (step {steps[0]})" if steps else ""


def _two_thick(job, es, mine, theirs, joins, sets, to, programs) -> Finding:
    """One WARNING for mitered edges of this program (es) whose partners are cut for another thickness."""
    e, d = es[0], abs(mine - theirs)
    angle = e.angle or job.machine.miter_angle
    off = d * math.tan(math.radians(angle))
    who = listing(f"{x.r.label}'s {x.side} edge{_step_of(x.steps)}" for x in es)
    steps = sorted({n for x in es for n in x.steps})
    return Finding("A12", "WARNING", f"{who} {'joins' if len(es) == 1 else 'join'} {joins}. {sets} A 45° cut lands about {inch(off)} off when the "
                   f"thickness is {inch(d)} off.",
                   [f"The line of a cut tilted {angle:g}° moves on the top face by the difference of the thicknesses × tan {angle:g}°: {dec(d)} × "
                    f"{math.tan(math.radians(angle)):.3f} = {dec(off)}\"."] + [f"The other program: \"{clean(p, 80)}\", its newest save." for p in programs],
                   piece=", ".join(dict.fromkeys(x.r.label for x in es)), step=(steps[0] if steps else None),
                   numbers=dict(kind="thickness", mine=mine, theirs=theirs, off=round(off, 4), steps=steps, to=to, line=[list(e.line[0]), list(e.line[-1])]),
                   at=e.mid)


WITH_TEMPLATES = (("T1", linked), ("T4", by_name), ("T3", standing), ("A1", a1), ("A10", a10), ("A6", a6), ("A9", a9), ("A12", a12))
