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
import re
from datetime import datetime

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


def record(prog, st, joints=None) -> dict:
    """What one program holds of which template: the entry this program adds to "what has been cut so far". Since Task 49
    also every outline it cuts, template or not (`outlines`: label, box, area, its points; since Task 56 its own size in
    words and, past TURN_SHOWN, its turn), so that a later program on
    the same slab knows that stone is gone (service/inbox.py keeps them in the PC's cut index). joints (Task 73): the mitered
    and seam edges of its pieces (joints.rows), for the job's other programs."""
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
        if lt.get("cls") not in ("still to cut", "taken as cut before") or lt.get("was"):
            continue                                 # (`was`, Task 78: on record at its old place, with the program that left it)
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
    return dict(program=prog.name, sent=prog.sent, layout=signature(st), pieces=pieces, outlines=outlines, later=later, assumed=assumed,
                **({"joints": joints} if joints is not None else {}))


def same_box(a: dict, b: dict) -> bool:
    """Two outlines of records are one: the box within GONE_SAME each side, the area within GONE_AREA (as A11 matches)."""
    try:
        aa, ab = float(a.get("area") or 0), float(b.get("area") or 0)
        return all(abs(x - y) <= limits.GONE_SAME for x, y in zip(a["bbox"], b["bbox"])) and abs(aa - ab) <= limits.GONE_AREA * max(aa, 1.0)
    except (KeyError, TypeError, ValueError):
        return False


def turned_slab(rec: dict, slab) -> dict | None:
    """Task 78: an earlier program's record as its slab lies when it was turned by 180 degrees on the table since: every outline the record
    keeps (cut, left for later, used), turned about the slab's middle, the whole layout and never a single piece; `was` is its box as that
    program had it. slab: the box of the slab in the layout that is checked. None when that program's slab has another size, or its record
    does not say what size it has."""
    try:
        (a0, b0, a1, b1), (c0, d0, c1, d1) = rec["slab_box"], slab
        if max(abs((a1 - a0) - (c1 - c0)), abs((b1 - b0) - (d1 - d0))) > limits.GONE_SAME:
            return None
        sx, sy = (a0 + a1 + c0 + c1) / 2, (b0 + b1 + d0 + d1) / 2          # what lay at (x, y) lies at (sx - x, sy - y) now

        def lies(o):
            x0, y0, x1, y1 = o["bbox"]
            new = dict(o, bbox=[round(sx - x1, 3), round(sy - y1, 3), round(sx - x0, 3), round(sy - y0, 3)], was=o["bbox"])
            if o.get("outline"):
                new["outline"] = [[round(sx - x, 3), round(sy - y, 3)] for x, y in o["outline"]]
            return new
        return dict(rec, turned=True, pieces=[], **{k: [lies(o) for o in rec.get(k) or []] for k in ("outlines", "later", "used")})
    except (KeyError, TypeError, ValueError):
        return None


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


def joints_only(rec: dict) -> bool:
    """A record that says only which edges of its program are mitered or seams (Task 73, cnc/joints.py): nothing of what it cut."""
    return bool(rec.get("joints")) and not any(rec.get(k) for k in ("pieces", "outlines", "later", "used"))


def in_order(records) -> list:
    """Records by the time their program was sent; of two with one name the later one (a program sent again). One that holds joints alone
    says nothing of what was cut, and is left out."""
    last = {}
    for k, h in enumerate(records):
        if isinstance(h, dict) and h.get("program") and not joints_only(h):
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
    (record, entry): the cuts; the same cut posted again; in a layout but not cut. A top cut at the templater's seams
    (Task 58) has `parts`: {part number: [(record, entry)]}, the programs that cut each part."""
    rows = [dict(piece=p, cuts=[], again=[], shown=[], parts={}) for p in template.pieces + template.blacks]
    part_of = {q.key: (row, q.i) for row in rows for q in getattr(row["piece"], "parts", [])}
    for h in records:
        for e in h.get("pieces") or []:
            if e.get("template") != template.name:
                continue
            if e.get("key") in part_of:          # a part of a top cut at the templater's seams (Task 58)
                if e.get("cut"):
                    row, i = part_of[e["key"]]
                    row["parts"].setdefault(i, []).append((h, e))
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
            if getattr(p, "parts", None) and row["parts"]:          # a top cut at the templater's seams (Task 58)
                st_ = seamed(p, row, rec)
                here += 1 if st_["here"] else 0
                todo += 0 if st_["done"] else 1
                for h in st_["before"]:
                    done.setdefault(h["program"], [h, 0])[1] += 1 if not st_["here"] and st_["done"] else 0
                out.append(dict(piece=p.name, black=False, status=st_["status"]))
                continue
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


def seamed(p, row, rec) -> dict:
    """Task 58: where a top cut at the templater's seams stands: its parts cut here (their labels), the other programs
    that cut parts of it, whether every part is in a program, and the words for the checklist."""
    n = len(p.parts)
    here = sorted({e["label"] for i, cuts in row["parts"].items() for h, e in cuts if h is rec and e.get("label")}, key=lambda x: (len(x), x))
    before = []
    for i in sorted(row["parts"]):
        for h, e in row["parts"][i]:
            if h is not rec and all(h is not b for b in before):
                before.append(h)
    done = len(row["parts"]) == n
    left = [i for i in range(1, n + 1) if i not in row["parts"]]
    mine = sorted(i for i, cuts in row["parts"].items() if any(h is rec for h, _ in cuts))      # the parts cut here
    nums = [sorted(i for i, cuts in row["parts"].items() if any(hh is h for hh, _ in cuts)) for h in before]
    bits = []
    if here:
        bits.append("this program: " + ("piece " if len(here) == 1 else "pieces ") + _and(here))
    for h in before:
        k = sum(1 for cuts in row["parts"].values() if any(hh is h for hh, _ in cuts))
        bits.append(f"{k} cut in {_named(h)}")
    status = f"in {n} pieces at the templater's seams: " + "; ".join(bits)
    if left:
        status += f"; part{'' if len(left) == 1 else 's'} {_and([str(i) for i in left])} not programmed yet"
    return dict(here=here, before=before, done=done, left=left, mine=mine, nums=nums, status=status)


def _grouped(items) -> list:
    """The same piece named twice once, counted: '2 × kitchen miter 40 9/16" × 2 7/8"'."""
    seen = {}
    for x in items:
        seen[x] = seen.get(x, 0) + 1
    return [x if n == 1 else f"{n} × {x}" for x, n in seen.items()]


def _parts(nums, n) -> str:
    """'part 2 of 3', 'parts 1 and 3 of 3'"""
    return f"part{'' if len(nums) == 1 else 's'} {_and([str(i) for i in nums])} of {n}"


def _and(xs) -> str:
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def shape_word(p) -> str:
    """'L-top' for a top shaped like an L (one inside corner between two long edges), else its kind. The turn from one
    long edge to the next is the sum of the turns between them: a rounded inside corner turns in several short steps,
    and a step of the wall (a turn in and one back out) is no corner at all."""
    if p.kind != "top" or p.poly.is_empty:
        return p.shown
    g = p.poly.simplify(0.25)
    pts = list(g.exterior.coords)[:-1]
    n = len(pts)
    if n < 6:
        return "top"
    ccw = g.exterior.is_ccw
    vec = [(pts[(k + 1) % n][0] - pts[k][0], pts[(k + 1) % n][1] - pts[k][1]) for k in range(n)]
    long_ = [k for k, v in enumerate(vec) if math.hypot(*v) >= limits.L_LEG_MIN]
    if len(long_) < 2:
        return "top"

    def inward(k):                       # the turn from edge k to edge k + 1, in degrees; above 0: toward the stone's outside
        u, v = vec[k], vec[(k + 1) % n]
        t = math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))
        return -t if ccw else t
    reflex = 0
    for i, k in enumerate(long_):
        nxt, total, j = long_[(i + 1) % len(long_)], 0.0, k
        while True:
            total += inward(j)
            j = (j + 1) % n
            if j == nxt:
                break
        if total > 45.0:
            reflex += 1
    return "L-top" if reflex == 1 else "top"


def job_name(t, p, several: bool) -> str:
    """A piece of the templater's email in the job block: 'kitchen bar 87 11/16" × 15"', 'kitchen L-top 119 7/16" ×
    110 3/4"', 'kitchen 39 3/16" × 25 3/4"' (the drawing's area, its shape when that tells it, its size)."""
    area = (t.area or t.name).strip()
    word = shape_word(p)
    lead = area if not several or word == "top" else f"{area} {word}"
    if p.kind not in ("top",) and word != "L-top":
        bare = lambda s: "".join(ch for ch in s.lower() if ch.isalnum())          # noqa: E731
        lead = p.shown if bare(area) and bare(area) in bare(p.shown) else f"{area} {p.shown}"     # "full height": the kind says it
    return f"{lead} {size(*p.long_short)}"


def family(name) -> str:
    """The words that all the programs of one job share (Task 73): a program's name without the slab's number in front, and
    without the program's own number at its end and what follows it: '1234567 Job B 45 Kitchen_2_Kitchen' is 'job b 45 kitchen'."""
    s = re.sub(r"_\d+(_.*)?$", "", " ".join(str(name or "").split()))
    s = re.sub(r"^(\d+\s+)+(?=\D)", "", s)
    return " ".join(s.lower().split())


def short_program(name) -> str:
    """A program's name within its job, as the shop says it: 'Kitchen_2': the last word before its number, and its number."""
    s = " ".join(str(name or "").split())
    m = re.search(r"([^\s_]+_\d+)(?:_.*)?$", s)
    return m.group(1) if m else re.sub(r"^(\d{5,}\s+)", "", s)[:40]


def same_job(a: dict, b: dict) -> bool:
    """Whether two records are of programs of one job (Task 73): their names have the same words (`family`), and they were sent
    within JOB_DAYS of each other (not known: they count)."""
    fa = family(a.get("program"))
    if not fa or fa != family(b.get("program")):
        return False
    try:
        d = [datetime.strptime(str(x.get("sent"))[:10], "%Y-%m-%d") for x in (a, b)]
    except ValueError:
        return True
    return abs((d[0] - d[1]).days) <= limits.JOB_DAYS


def short_names(names) -> dict:
    """The programs of one job by what tells them apart: '1234567 Jane Roe 12 Demo Lane_2' and '..._4' are '_2' and
    '_4'. A name with nothing to tell keeps its own words (less the slab number it starts with)."""
    import re
    bare = {n: re.sub(r"^\d{7}\s+", "", n).strip() for n in names}
    vals = list(dict.fromkeys(bare.values()))
    if len(vals) >= 2:
        pre = vals[0]
        for v in vals[1:]:
            k = 0
            while k < min(len(pre), len(v)) and pre[k] == v[k]:
                k += 1
            pre = pre[:k]
        cut = pre.rfind("_")
        if cut >= 0 and all(len(v) - cut <= 24 for v in vals):
            return {n: bare[n][cut:] for n in names}
    out = {}
    for n in names:
        m = re.search(r"(_\d+)$", bare[n])
        out[n] = m.group(1) if m and len(vals) == 1 else bare[n]
    return out


def _when(h) -> str:
    """'Dec 16 10:03' of a record's send time."""
    import re
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)", str(h.get("sent") or ""))
    if not m:
        return ""
    mon = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[int(m.group(2)) - 1]
    return f"{mon} {int(m.group(3))} {m.group(4)}:{m.group(5)}"


def _day(stamp) -> str:
    """'Sep 19' of a template's received time."""
    import re
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", str(stamp or ""))
    if not m:
        return ""
    return f"{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(m.group(2)) - 1]} {int(m.group(3))}"


def job_block(store, so_far, rec, templater: str = "the templater", customer_in=None) -> list:
    """Task 58 (the shop, 2026-12-16: "Absolutely no info. And I know there must be 2 slabs and more pieces to cut."):
    what this program means for the templater's whole email, once per email it holds a piece of: every piece of every
    drawing of the email (also a drawing with no piece in this program), cut here, in another program of the job
    (before or after this one, with its slab and when it was sent), or still to program; a top cut at his seams counts
    once all its parts are in programs. And the job's programs: this one and those that hold pieces of the email, or
    whose name names its customer. Returns [dict(email, date, subject, count, here, others, todo, done, programs,
    lines, crm, customer, received, areas)]; customer, received and areas (Task 70): the email's customer, when it came
    and its drawings' areas, for the service's own Moraware lookup; crm (Task 68): the email's job in Moraware as the
    template check matched it (status, strength, job_id, name, url), or None."""
    mine = {e["template"] for e in rec.get("pieces") or []}
    held = [t for t in store.templates if t.name in mine]
    if not held:
        return []

    def mail_of(t):
        return t.mail or t.subject or f"{t.customer}|{t.received}"
    others = [h for h in in_order(so_far) if h.get("program") and h["program"] != rec["program"]]
    recs = others + [rec]
    out, seen = [], set()
    for t0 in held:
        key = mail_of(t0)
        if key in seen:
            continue
        seen.add(key)
        ts, names = [], set()
        for t in store.templates:
            if mail_of(t) == key and t.name not in names:
                names.add(t.name)
                ts.append(t)
        here, elsewhere, todo, count, here_kinds = [], {}, [], {}, {}
        progs, labels, seamed_here = {}, {}, []
        for t in ts:
            pieces = [p for p in t.pieces]
            for row in checklist(t, recs):
                p = row["piece"]
                if p.black:
                    continue
                count[p.shown] = count.get(p.shown, 0) + 1
                name = job_name(t, p, len(pieces) > 1)
                if p.parts and row["parts"]:
                    st_ = seamed(p, row, rec)
                    for i, cuts in row["parts"].items():
                        for h, e in cuts:
                            if h is rec and e.get("label"):
                                labels[e["label"]] = f"{name}, part {i} of {len(p.parts)}"
                    n = len(p.parts)
                    if st_["here"]:
                        seamed_here.append(dict(word=shape_word(p), pieces=len(st_["mine"]), of=n))
                        here_kinds[p.shown] = here_kinds.get(p.shown, 0) + 1
                        whole = len(st_["mine"]) == n
                        here.append((min(st_["here"], key=lambda x: (len(x), x)),
                                     f"{name} in {n} pieces, {_and(st_['here'])} (at {templater}'s seams)" if whole
                                     else f"{_and(st_['here'])} {name}, {_parts(st_['mine'], n)} (at {templater}'s seams)"))
                        progs[rec["program"]] = rec
                    for h, nums in zip(st_["before"], st_["nums"]):
                        elsewhere.setdefault(h["program"], [h, []])[1].append(name + (f" (in {n} pieces)" if len(nums) == n else f", {_parts(nums, n)}"))
                        progs[h["program"]] = h
                    if not st_["done"]:
                        todo.append(f"{name}, {_parts(st_['left'], n)}")
                    continue
                cut = [(h, e) for h, e in row["cuts"] + row["again"]]
                mine_ = [e for h, e in cut if h is rec]
                if mine_:
                    here_kinds[p.shown] = here_kinds.get(p.shown, 0) + 1
                    here.append((mine_[0].get("label") or "", f"{mine_[0].get('label') or ''} {name}".strip()))
                    for e in mine_:
                        if e.get("label"):
                            labels[e["label"]] = name
                    progs[rec["program"]] = rec
                firsts = [h for h, _ in cut if h is not rec]
                for h in firsts[:1]:
                    elsewhere.setdefault(h["program"], [h, []])[1].append(name)
                    progs[h["program"]] = h
                if not cut:
                    todo.append(name)
        if customer_in is not None:          # the programs of the job by their names (the customer's words)
            for h in others:
                if customer_in(t0.customer, h["program"]):
                    progs.setdefault(h["program"], h)
        progs.setdefault(rec["program"], rec)
        order = sorted(progs.values(), key=lambda h: (str(h.get("sent") or ""), h["program"]))
        short = short_names([h["program"] for h in order])
        words = ", ".join(f"{n} {k if n == 1 else (k + 'es' if k.endswith('h') else k + 's')}" for k, n in sorted(count.items(), key=lambda kv: (-kv[1], kv[0])))
        day = _day(t0.received)
        subject = t0.subject or ""
        first = f"{templater}'s email" + (f" of {day}" if day else "") + (f" ({subject})" if subject else "") + f": {words}."
        lines = [first[:1].upper() + first[1:]]          # "The templater's email ..." where no name is set
        if here:
            lines.append("✓ Cut here: " + "; ".join(n for _, n in sorted(here, key=lambda x: (len(x[0]), x[0]))) + ".")
        for prog, (h, items) in sorted(elsewhere.items(), key=lambda kv: (str(kv[1][0].get("sent") or ""), kv[0])):
            slab = f"slab {h['slab']}" if h.get("slab") else ""
            when = _when(h)
            tag = ", ".join(x for x in (slab, when) if x)
            later = str(h.get("sent") or "") > str(rec.get("sent") or "")
            lines.append(("In " if later else "Programmed before in ") + f"{short.get(prog, prog)}" + (f" ({tag})" if tag else "") + ": " + "; ".join(_grouped(items)) + ".")
        if todo:
            lines.append("Still to program: " + "; ".join(_grouped(todo)) + ".")
        else:
            lines.append(f"Every {('top' if set(count) == {'top'} else 'piece')} of {templater}'s email is now in a program.")
        plist = []
        for h in order:
            slab = h.get("slab")
            mark = "this one" if h is rec or h["program"] == rec["program"] else _when(h)
            plist.append(f"{short.get(h['program'], h['program'])} (" + ", ".join(x for x in (f"slab {slab}" if slab else "", mark) if x) + ")")
        lines.append("Programs for this job so far: " + ", ".join(plist) + ".")
        splash = sorted({str(f.get("backsplash")).strip() for t in ts for f in ((t.crm or {}).get("forms") or [])
                         if isinstance(f, dict) and f.get("backsplash")})
        crm = next((t.crm for t in ts if isinstance(t.crm, dict) and t.crm.get("status") == "match"), None)     # Task 68: the
        crm = {k: crm.get(k) for k in ("status", "strength", "job_id", "name", "url", "salesperson")} if crm else None      # job, for the chats
        out.append(dict(email=key, date=day, subject=subject, count=count, here=[n for _, n in here], here_kinds=here_kinds, labels=labels,
                        backsplash=splash, seamed=seamed_here, crm=crm, customer=t0.customer or None, received=t0.received,
                        areas=sorted({t.area for t in ts if t.area}),       # Task 70: what the service looks the job up by
                        others=[dict(program=prog, slab=h.get("slab"), sent=h.get("sent"), pieces=items) for prog, (h, items) in elsewhere.items()],
                        todo=todo, done=not todo, programs=[dict(program=h["program"], short=short.get(h["program"]), slab=h.get("slab"),
                                                                  sent=h.get("sent"), this=h["program"] == rec["program"]) for h in order],
                        lines=lines))
    return out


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
