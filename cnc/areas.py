"""One area, several programs: the checklist of each of the templater's drawings.

The templater sends one drawing for an area. Its pieces often do not fit on one slab, so the CNC programmer sends two or
more programs for it. The checklist of an area is every piece of its template and the program that cuts it:

    cut in one program             done, with the program's name and the time it was sent
    in no program yet              "not programmed yet": a status, never a warning (the shop has not said when, if
                                   ever, it should become one)
    cut in two different programs  a warning on the later one
    not a second cut               a program sent again under its own name, and a program under another name that has
                                   the piece in the same place on the slab (the same layout posted again)

The logic takes "what has been cut so far" as its input: the records of the programs checked before, each one made by
record(). Whoever runs the check keeps them: the replay tool for the stored files, the job record in the service.
A piece is known in the records by its template's name and its shape, not by its number in one file, so a corrected
template keeps the pieces that did not change.
"""
from __future__ import annotations

import hashlib
import json
import math

from cnc import limits
from cnc.words import size


def signature(st) -> str:
    """The same pieces in the same places on the slab give the same signature."""
    rows = sorted([round(v, 2) for v in r.poly.bounds] for r in st.pieces)
    return hashlib.sha1(json.dumps(rows).encode()).hexdigest()[:12] if rows else ""


def _outline(poly) -> list:
    """An outline for the record: its points, a little simplified, to a thousandth of an inch."""
    g = poly.simplify(0.002, preserve_topology=True)
    return [[round(x, 3), round(y, 3)] for x, y in g.exterior.coords]


def _turn(r) -> dict:
    """An outline's turn for its record (Task 56), when it lies more than TURN_SHOWN off the slab's axes."""
    t = r.outline.turn
    return dict(turn=round(t, 2)) if abs(t) > limits.TURN_SHOWN else {}


def record(prog, st) -> dict:
    """What one program holds of which template: the entry this program adds to "what has been cut so far". Since Task 49
    also every outline it cuts, template or not (`outlines`: label, box, area, its points; since Task 56 its own size in
    words and, past TURN_SHOWN, its turn), so that a later program on
    the same slab knows that stone is gone (service/inbox.py keeps them in the PC's cut index)."""
    pieces = []
    for r in st.rings:
        m = r.match
        if m is None:
            continue
        c = r.poly.centroid
        pieces.append(dict(template=m.template.name, key=m.piece.key, piece=m.piece.name, black=m.black, cut=bool(r.label),
                           label=r.label or None, at=[round(c.x, 3), round(c.y, 3)], turn=m.way.turn, flipped=m.flipped))
    pieces.sort(key=lambda p: (p["template"], not p["cut"], len(p["label"] or ""), p["label"] or "", p["key"]))
    outlines = []
    for r in st.pieces:
        b = r.poly.bounds
        o = dict(label=r.label, bbox=[round(v, 3) for v in b], area=round(r.poly.area, 2), size=size(*r.outline.own), **_turn(r))
        if r.poly.area < 0.999 * (b[2] - b[0]) * (b[3] - b[1]):
            o["outline"] = _outline(r.poly)          # a rectangle is kept as its box alone
        outlines.append(o)
    later, assumed = [], []                          # Task 54: what this program leaves still to cut, and takes as cut before
    for r in st.no_cuts + st.layout_only:
        lt = getattr(r, "later", None) or {}
        if lt.get("cls") not in ("still to cut", "taken as cut before"):
            continue
        b = r.poly.bounds
        o = dict(bbox=[round(v, 3) for v in b], area=round(r.poly.area, 2), size=lt.get("size"), how=lt.get("how"), why=lt.get("why"),
                 **_turn(r))
        if r.poly.area < 0.999 * (b[2] - b[0]) * (b[3] - b[1]):
            o["outline"] = _outline(r.poly)
        if lt.get("note"):
            o["note"] = lt["note"]
        if lt.get("from"):                           # left for later by an earlier program: it keeps that program's name
            o.update({"from": lt["from"], "since": lt.get("since")})
        (later if lt["cls"] == "still to cut" else assumed).append(o)
    return dict(program=prog.name, sent=prog.sent, layout=signature(st), pieces=pieces, outlines=outlines, later=later, assumed=assumed)


def same_box(a: dict, b: dict) -> bool:
    """Two outlines of records are one: the box within GONE_SAME each side, the area within GONE_AREA (as A11 matches)."""
    try:
        aa, ab = float(a.get("area") or 0), float(b.get("area") or 0)
        return all(abs(x - y) <= limits.GONE_SAME for x, y in zip(a["bbox"], b["bbox"])) and abs(aa - ab) <= limits.GONE_AREA * max(aa, 1.0)
    except (KeyError, TypeError, ValueError):
        return False


def still_to_cut(records) -> list:
    """Task 54: the outlines the programs left for later and no program cut since, from their records in the order they
    were sent: each as its record keeps it (bbox, area, outline, size, how, why, note), with `from` and `sent` (the
    program that first left it, and when) and `slab` (that program's slab ID, when its layout has one)."""
    open_ = []
    for h in in_order(records):
        cut = [o for o in (h.get("outlines") or []) + (h.get("used") or []) if isinstance(o, dict) and o.get("bbox")]
        open_ = [x for x in open_ if not any(same_box(x, o) for o in cut)]          # cut, or its pieces cut from it
        for o in h.get("later") or []:
            if not isinstance(o, dict) or not o.get("bbox") or any(same_box(x, o) for x in open_):
                continue
            open_.append(dict(o, **{"from": o.get("from") or h["program"], "sent": o.get("since") if o.get("from") else h.get("sent"),
                                    "slab": h.get("slab")}))
    return open_


def in_order(records) -> list:
    """Records by the time their program was sent; of two with one name the later one (a program sent again)."""
    last = {}
    for k, h in enumerate(records):
        if isinstance(h, dict) and h.get("program"):
            last[h["program"]] = (h.get("sent") or "", k, h)
    return [h for _, _, h in sorted(last.values(), key=lambda t: (t[0], t[1]))]


def before(so_far, rec) -> list:
    """The records that count as earlier than `rec`: another name, and not sent after it."""
    out = []
    for h in in_order(so_far):
        if h["program"] == rec["program"]:
            continue
        if h.get("sent") and rec.get("sent") and h["sent"] > rec["sent"]:
            continue
        out.append(h)
    return out


def same_place(a, b) -> bool:
    turn = abs(a.get("turn", 0.0) - b.get("turn", 0.0)) % 360
    return (math.dist(a["at"], b["at"]) <= limits.SAME_PLACE and min(turn, 360 - turn) <= limits.SAME_TURN
            and bool(a.get("flipped")) == bool(b.get("flipped")))


def checklist(template, records) -> list:
    """The pieces of one template, each with the programs that hold it. `records` in the order they were sent.
    Returns one row per piece and per black outline: dict(piece, cuts, again, shown), each a list of
    (record, entry): the cuts; the same cut posted again; in a layout but not cut."""
    rows = [dict(piece=p, cuts=[], again=[], shown=[]) for p in template.pieces + template.blacks]
    for h in records:
        for e in h.get("pieces") or []:
            if e.get("template") != template.name:
                continue
            mine = [row for row in rows if row["piece"].key == e.get("key") and row["piece"].black == bool(e.get("black"))]
            if not mine:
                continue
            if not e.get("cut"):
                mine[0]["shown"].append((h, e))
                continue
            repost = next((row for row in mine if any(same_place(e, old) and h is not hh for hh, old in row["cuts"])), None)
            if repost is not None:
                repost["again"].append((h, e))
                continue
            free = next((row for row in mine if not row["cuts"]), None)
            (free or mine[0])["cuts"].append((h, e))
    return rows


def _named(h) -> str:
    return f'"{h["program"]}"' + (f" (sent {h['sent']})" if h.get("sent") else "")


def stand(store, so_far, rec) -> tuple:
    """Where each area of this program stands once it is cut. Returns (areas, twice, reposts):
        areas    one per template this program holds a piece of: dict(template, line, rows)
        twice    the pieces this program cuts that an earlier program already cut: [(entry, earlier record)]
        reposts  the pieces that lie where an earlier program had them: [(entry, earlier record)]"""
    earlier = before(so_far, rec)
    mine = {p["template"] for p in rec["pieces"]}
    areas, twice, reposts, seen = [], [], [], set()
    for t in store.templates:
        if t.name not in mine or t.name in seen:
            continue
        seen.add(t.name)
        rows = checklist(t, earlier + [rec])
        out, here, done, todo = [], 0, {}, 0
        for row in rows:
            p = row["piece"]
            cuts_here = [e for h, e in row["cuts"] if h is rec]
            cuts_before = [(h, e) for h, e in row["cuts"] if h is not rec]
            again_here = [(h, e) for h, e in row["again"] if h is rec]
            if again_here:                       # the same cut, posted again: the first program has it
                first = row["cuts"][0][0]
                reposts += [(e, first) for _, e in again_here]
            if cuts_here and cuts_before:
                twice += [(e, cuts_before[0][0]) for e in cuts_here]
            if p.black:
                shown = [h for h, _ in row["shown"]]
                cut = [h for h, _ in row["cuts"] + row["again"]]
                status = ("cut in " + ", ".join(_named(h) if h is not rec else "this program" for h in cut) if cut
                          else "in the layout of " + ", ".join(_named(h) if h is not rec else "this program" for h in shown) + ", not cut" if shown
                          else "in no layout")
                out.append(dict(piece=p.name, black=True, status=status))
                continue
            if cuts_here or again_here:
                here += 1
                labels = [e["label"] for e in cuts_here + [e for _, e in again_here] if e.get("label")]
                status = "this program" + (f": piece {' and '.join(labels)}" if labels else "")
                if cuts_here and cuts_before:
                    status += f"; already cut in {_named(cuts_before[0][0])}"
                elif again_here:
                    status += f"; the same cut as in {_named(row['cuts'][0][0])}, posted again"
            elif cuts_before:
                h = cuts_before[0][0]
                done.setdefault(h["program"], [h, 0])[1] += 1
                status = f"cut in {_named(h)}"
            else:
                todo += 1
                shown = [h for h, _ in row["shown"]]
                status = "not programmed yet" + (f" (in the layout of {', '.join(_named(h) if h is not rec else 'this program' for h in shown)}, not cut)" if shown else "")
            out.append(dict(piece=p.name, black=False, status=status))
        n = len(t.pieces)
        noun = "top" if all(p.kind == "top" for p in t.pieces) else "piece"
        line = f"{t.name}: this program cuts {here} of the {n} {noun}{'' if n == 1 else 's'}."
        for h, k in done.values():
            line += f" {k} {'was' if k == 1 else 'were'} cut in {_named(h)}."
        line += f" {todo} {'is' if todo == 1 else 'are'} not programmed yet." if todo else " Every piece of this template is now in a program."
        areas.append(dict(template=t.name, line=line, rows=out, cut_here=here, pieces=n, not_programmed=todo))
    return areas, twice, reposts


def coverage(store, records) -> list:
    """The checklist of every template that has a piece in any of the programs: the table of the replay.
    Returns [dict(template, rows=[dict(piece, black, status)])] and leaves out templates no program holds a piece of."""
    recs = in_order(records)
    held = {e.get("template") for h in recs for e in h.get("pieces") or []}
    out, seen = [], set()
    for t in store.templates:
        if t.name not in held or t.name in seen:
            continue
        seen.add(t.name)
        rows = []
        for row in checklist(t, recs):
            p = row["piece"]
            cut = [h for h, _ in row["cuts"]]
            again = [h for h, _ in row["again"]]
            shown = [h for h, _ in row["shown"]]
            if cut:
                status = "; ".join(_named(h) for h in cut) + (f"   <-- CUT IN {len(cut)} PROGRAMS" if len(cut) > 1 and not p.black else "")
                if again:
                    status += "; posted again in " + ", ".join(_named(h) for h in again)
                if p.black:
                    status = "CUT in " + status
            elif shown:
                status = ", ".join(_named(h) for h in shown) + " (in the layout, not cut)"
            else:
                status = "in no layout" if p.black else "NOT PROGRAMMED YET"
            rows.append(dict(piece=p.name, black=p.black, status=status))
        out.append(dict(template=t.name, rows=rows))
    return out
