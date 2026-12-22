"""What changed between two saves of one program (Task 73). It reads the check's own data of the two saves (report.to_dict) and
nothing else: no program and no layout is opened, and nothing is measured on the drawing again.

The case (the shop's, 2026-12-21): the CNC programmer saved a program at 3:29 pm and, with the cuts of one more piece in it, again
at 3:35. The new piece took the letter B, what had been B became C, and the second message listed the same two problems as "Fixed"
and as "New". So:

    same_pieces   a piece is the same by where it lies and by its own size, never by its letter
    compare       a finding is the same by its rule and its place, its piece or its cut, never by its step's number
    words         what changed, in one line: 'cuts added for a 48" × 36 1/2" piece (steps 12 to 15, 17)'
"""
from __future__ import annotations

import math

from cnc import limits
from cnc.words import inch, listing, plural, sent_words, size, steps_words

MOST = 200                   # characters of `words`: a line of a message
NAMED = 4                    # pieces named by their size in one part of it


# ---------------------------------------------------------------------------------------------------------------------
# the pieces of the one and of the other
# ---------------------------------------------------------------------------------------------------------------------
def _outlines(rows) -> list:
    """The outlines of a result that say where they lie: [dict(label, b (box), w, h, area, at, of)]."""
    out = []
    for p in rows or []:
        b = p.get("bounds") if isinstance(p, dict) else None
        if not (isinstance(b, (list, tuple)) and len(b) == 4 and all(isinstance(v, (int, float)) for v in b)):
            continue
        w, h = p.get("width"), p.get("height")
        w, h = (w, h) if all(isinstance(v, (int, float)) for v in (w, h)) else (b[2] - b[0], b[3] - b[1])
        out.append(dict(label=str(p.get("label") or ""), b=tuple(b), w=w, h=h, area=float(p.get("area") or w * h), at=((b[0] + b[2]) / 2, (b[1] + b[3]) / 2),
                        of=p.get("piece"), steps=list(p.get("steps") or [])))
    return out


def _one_size(p, q) -> bool:
    return (abs(p["w"] - q["w"]) <= limits.SAVED_SIZE and abs(p["h"] - q["h"]) <= limits.SAVED_SIZE
            and abs(p["area"] - q["area"]) <= limits.GONE_AREA * max(p["area"], 1.0))


def _shared(p, q) -> float:
    """How much of the two boxes is one: 1.0 the same box, 0.0 apart."""
    a, b = p["b"], q["b"]
    x, y = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if x <= 0 or y <= 0:
        return 0.0
    both = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - x * y
    return x * y / both if both > 0 else 0.0


def same_pieces(old, new) -> list:
    """The outlines that are one in both saves: [(old, new, "same" | "moved" | "changed")], each used once: first those of one size at one
    place, then those of one size, the nearest first (moved), then those that lie over each other for the most part (another size)."""
    out, left, rest = [], _outlines(old), _outlines(new)

    def take(rows, how):
        for _, i, j in sorted(rows):
            p, q = left[i], rest[j]
            if p is not None and q is not None:
                out.append((p, q, how(p, q) if callable(how) else how))
                left[i] = rest[j] = None

    def pairs(test):
        return [(math.dist(p["at"], q["at"]), i, j) for i, p in enumerate(left) if p for j, q in enumerate(rest) if q and test(p, q)]
    take(pairs(lambda p, q: _one_size(p, q) and all(abs(x - y) <= limits.SAVED_PLACE for x, y in zip(p["b"], q["b"]))), "same")
    take(pairs(_one_size), "moved")
    take(pairs(lambda p, q: _shared(p, q) >= limits.SAVED_SHARED), "changed")
    return out


def letters(old: dict, new: dict) -> tuple:
    """({a letter of the new save: the letter the same piece had in the old one}, {a new letter: how far the piece moved}): its cut-outs
    too. When neither result says where its pieces lie, a letter is the same letter: there is nothing better to go by."""
    names, moved = {}, {}
    for key in ("pieces", "cutouts"):
        a, b = ([p for p in d.get(key) or [] if isinstance(p, dict)] for d in (old, new))
        if not any(p.get("bounds") for p in a + b):
            names.update({str(q.get("label")): str(q.get("label")) for q in b})
            continue
        for p, q, _ in same_pieces(old.get(key), new.get(key)):
            names[q["label"]] = p["label"]
            moved[q["label"]] = (q["at"][0] - p["at"][0], q["at"][1] - p["at"][1])
    return names, moved


# ---------------------------------------------------------------------------------------------------------------------
# the findings
# ---------------------------------------------------------------------------------------------------------------------
def _near(p, q) -> float | None:
    try:
        return math.dist((float(p[0]), float(p[1])), (float(q[0]), float(q[1])))
    except (TypeError, ValueError, IndexError):
        return None


def _of(piece) -> list:
    return [x.strip() for x in str(piece or "").split(",") if x.strip()]


def _leftover(f) -> tuple | None:
    """The left-over a finding of A4 is about: its box."""
    n = f.get("numbers") or {}
    v = [n.get(k) for k in ("x", "y", "width", "height")]
    return tuple(float(x) for x in v) if f.get("rule") == "A4" and all(isinstance(x, (int, float)) for x in v) else None


def compare(last: list, now: list, old: dict, new: dict) -> tuple:
    """The findings of a program that was saved again: (fixed, still there, new), as rows of `last` (its last message's) and of `now`.
    old, new: the check's data of the two saves. One is still there when the new save has one of the same rule at the same place
    (moved as far as its piece moved), about the same left-over, on the same piece, or, where it names no piece, at the end of the same
    cut that begins or stops elsewhere on its line now; its level, its step and its numbers may be others by now. One of the whole
    program (no piece, no place): by its sentence, else by its rule. The square corners of a program are one finding (A9, Task 74):
    with a corner less or a piece more it is the same one."""
    names, moved = letters(old, new)
    cuts = [{s.get("n"): s for s in d.get("steps") or [] if isinstance(s, dict)} for d in (old, new)]
    whole = [{f.get("id"): f for f in d.get("findings") or [] if isinstance(f, dict) and f.get("id")} for d in (old, new)]

    def full(r, k):
        f = whole[k].get(r.get("id")) or {}
        return dict(r, numbers=f.get("numbers")) if f.get("rule") == r.get("rule") else r
    A, B = [full(r, 0) for r in last], [full(r, 1) for r in now]

    def shift(b):
        s = next((moved[x] for x in _of(b.get("piece")) if x in moved), None)
        return s or (0.0, 0.0)

    def by_place(a, b):
        d = _near(a.get("at"), b.get("at"))
        if d is None:
            return None
        s = shift(b)
        d = min(d, _near((a["at"][0] + s[0], a["at"][1] + s[1]), b["at"]))
        return d if d <= limits.SAVED_NEAR else None

    def by_leftover(a, b):
        p, q = _leftover(a), _leftover(b)
        if p is None or q is None:
            return None
        d = max(abs(x - y) for x, y in zip(p, q))
        return d if d <= limits.SAVED_NEAR else None

    def by_piece(a, b):
        p, q = _of(a.get("piece")), [names.get(x) for x in _of(b.get("piece"))]
        if not p or None in q or sorted(p) != sorted(q):
            return None
        return _near(a.get("at"), b.get("at")) or 0.0

    def by_cut(a, b):
        """Dec 22: a cut was begun 4 1/2" further on, so its slot ran 8 13/16" into an outline kept for later, it had been 4 5/16"; that
        was told as one problem fixed and another new."""
        if a.get("piece") or b.get("piece") or (a.get("numbers") or {}).get("marked") != (b.get("numbers") or {}).get("marked"):
            return None
        far, d = _ends_moved(cuts[0].get(a.get("step")), cuts[1].get(b.get("step"))), _near(a.get("at"), b.get("at"))
        return d if far is not None and d is not None and d <= far + limits.SAVED_NEAR else None

    def by_kind(a, b):
        return 0.0 if all(r.get("rule") == "A9" and (r.get("numbers") or {}).get("kind") == "marks" for r in (a, b)) else None

    def by_words(a, b):
        if a.get("piece") or b.get("piece") or (a.get("at") and b.get("at")):
            return None
        return 0.0 if a.get("title") == b.get("title") else 1.0
    mate = {}
    for test in (by_kind, by_leftover, by_place, by_piece, by_cut, by_words):
        rows = [(d, i, j) for i, a in enumerate(A) if i not in mate.values() for j, b in enumerate(B) if j not in mate and a.get("rule") == b.get("rule")
                for d in [test(a, b)] if d is not None]
        for _, i, j in sorted(rows):
            if i not in mate.values() and j not in mate:
                mate[j] = i
    return ([a for i, a in enumerate(last) if i not in mate.values()], [b for j, b in enumerate(now) if j in mate],
            [b for j, b in enumerate(now) if j not in mate])


# ---------------------------------------------------------------------------------------------------------------------
# what changed, in one line
# ---------------------------------------------------------------------------------------------------------------------
def _same_step(o, s, slack=0.0) -> bool:
    """The same tool on the same way, in the same direction. Where the waterjet pierces, and where it goes off in the waste, may lie a
    little elsewhere: its cut is the same. slack: in stone of another thickness, how much earlier or later on the same line the blade
    may stop and the waterjet take over (limits.SAVED_THICKNESS)."""
    if o.get("kind") != s.get("kind") or abs(float(o.get("angle") or 0) - float(s.get("angle") or 0)) >= 0.05:
        return False
    jet = s.get("kind") in ("jet", "pierce")
    lead = limits.SAVED_LEAD if jet else limits.SAVED_STEP
    if any((_near(o.get(e), s.get(e)) or 0.0) > lead + slack for e in ("start", "end")):
        return False
    a, b = (list(x.get("path") or []) for x in (o, s))
    if slack:
        a, b = (a[1:-1], b[1:-1]) if jet else (a, b)
        return _along(a, b, slack) and _along(b, a, slack)
    a, b = a[1:-1], b[1:-1]
    return len(a) == len(b) and all((_near(p, q) or 0.0) <= limits.SAVED_STEP for p, q in zip(a, b))


def _ends_moved(o, s) -> float | None:
    """One cut in both saves, on one line and in one direction, that begins or stops elsewhere: how far its ends moved. None: two cuts, or
    a result that does not tell."""
    if not o or not s or o.get("kind") != s.get("kind") or abs(float(o.get("angle") or 0) - float(s.get("angle") or 0)) >= 0.05:
        return None
    a, b = (list(x.get("path") or []) for x in (o, s))
    ends = [_near(o.get(e), s.get(e)) for e in ("start", "end")]
    if None in ends or min(len(a), len(b)) < 2:
        return None
    far, short = max(ends), min(sum(math.dist(p, q) for p, q in zip(w, w[1:])) for w in (a, b))
    return far if far <= limits.SAVED_SHARED * short and _along(a, b, far) and _along(b, a, far) else None


def _along(points, way, slack) -> bool:
    """Whether every point lies on a way, or on the line of its first or its last stretch, `slack` past its end."""
    if len(way) < 2:
        return len(points) == len(way)

    def further(a, b):                               # b, moved on by slack, away from a
        d = math.dist(a, b)
        return b if d < 1e-9 else (b[0] + (b[0] - a[0]) / d * slack, b[1] + (b[1] - a[1]) / d * slack)

    def off(p, a, b):
        d = math.dist(a, b) ** 2
        t = 0.0 if d < 1e-12 else min(1.0, max(0.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / d))
        return math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    line = [further(way[1], way[0]), *way[1:-1], further(way[-2], way[-1])]
    return all(min(off(p, a, b) for a, b in zip(line, line[1:])) <= limits.SAVED_STEP for p in points)


def _steps(old, new, slack=0.0) -> tuple:
    """(the steps of the new save the old one does not have, those of the old one that are gone, whether those of both come in the same
    order). slack: as in _same_step."""
    left = [s for s in old if isinstance(s, dict)]
    fresh, order = [], []
    for s in new:
        hit = next((k for k, o in enumerate(left) if o is not None and _same_step(o, s, slack)), None)
        if hit is None:
            fresh.append(s)
        else:
            order.append(hit)
            left[hit] = None
    return fresh, [o for o in left if o is not None], order == sorted(order)


def _said(ps) -> str:
    """'a 48" × 36 1/2" piece', '3 pieces, 20" × 30", 10" × 12" and 8" × 8"'."""
    sizes = [size(p["w"], p["h"]) for p in ps]
    if len(ps) == 1:
        return f"a {sizes[0]} piece"
    more = f" and {len(sizes) - NAMED} more" if len(sizes) > NAMED else ""
    return f"{len(ps)} pieces, {', '.join(sizes[:NAMED]) + more if more else listing(sizes)}"


def _by_steps(ns) -> str:
    return f" ({steps_words(ns, NAMED).replace(' and ', ', ')})" if ns else ""


def _way(d) -> str:
    """'2 1/4" to the left', '3" up and 1/2" to the right'."""
    x, y = d
    said = [w for v, w in ((abs(x), f"{inch(abs(x))} to the {'right' if x > 0 else 'left'}"), (abs(y), f"{inch(abs(y))} {'up' if y > 0 else 'down'}"))
            if v > limits.SAVED_SIZE]
    return " and ".join(said)


def _pauses(data) -> list:
    """The pauses of a save: the step before each, None when the result does not say which. A result of the check from before it knew a
    pause has no list of them, but it names the pause's line among those it did not know (P8)."""
    if "pauses" in data:
        return [p.get("after") for p in data["pauses"] or []]
    return [None for f in data.get("findings") or [] if isinstance(f, dict) and f.get("rule") == "P8"
            for x in f.get("lines") or [] if "PAUSEMACHINE" in str(x).upper()]


def _tells(data) -> bool:
    """Whether a result says how its steps run: what cuts, and from where to where."""
    steps = data.get("steps") if isinstance(data, dict) else None
    return bool(steps) and all(isinstance(s, dict) and s.get("kind") and s.get("start") for s in steps)


def words(old: dict, new: dict) -> str | None:
    """What the new save changed, in one line; None when the data of the two do not say. Pieces have the letters of the new save, as on
    its sheet; one that is new, or gone, is named by its size."""
    if not (_tells(old) and _tells(new)):
        return None
    P, Q = _outlines(old.get("pieces")), _outlines(new.get("pieces"))
    same = same_pieces(old.get("pieces"), new.get("pieces"))
    t0, t1 = ((d.get("program") or {}).get("thickness") for d in (old, new))
    other_stone = isinstance(t0, (int, float)) and isinstance(t1, (int, float)) and abs(t0 - t1) > 1e-6
    fresh, gone, in_order = _steps(old["steps"], new["steps"], limits.SAVED_THICKNESS * abs(t0 - t1) if other_stone else 0.0)
    had, have = {p["label"] for p, _, _ in same}, {q["label"] for _, q, _ in same}
    added, dropped = [q for q in Q if q["label"] not in have], [p for p in P if p["label"] not in had]
    told, told_old = set(), set()                    # the steps that belong to a change that is told: of the new save, and of the old
    out = []
    a, b = _pauses(old), _pauses(new)                # first: what the operator has to do there changed with it
    if len(b) > len(a):
        out.append(f"a pause added after step {next((x for x in b if x not in a), b[-1])}")
    elif len(a) > len(b):
        was_ = next((x for x in a if x not in b), None)
        out.append(f"{'the' if len(a) == 1 else 'a'} pause{f' after step {was_}' if was_ and len(a) == 1 else ''} taken out")
    if other_stone:
        out.append(f"{inch(t1)} stone, it was {inch(t0)}")

    def on(s, labels):
        return any(x in labels for x in s.get("on") or [])

    def tell(labels, olds):
        """The steps along these pieces, their pierces with them, are told with the change of the piece."""
        mine = {s["n"] for s in fresh if on(s, labels)}
        mine |= {s["n"] for s in fresh if s.get("kind") == "pierce" and s.get("run") in mine}
        told.update(mine)
        theirs = {s["n"] for s in gone if on(s, olds)}
        told_old.update(theirs | {s["n"] for s in gone if s.get("kind") == "pierce" and s.get("run") in theirs})
        return sorted(mine)
    cuts = {k: _outlines(d.get("cutouts")) for k, d in (("old", old), ("new", new))}

    def within(k, labels):
        return {c["label"] for c in cuts[k] if c["of"] in labels}
    if added:
        mine = {q["label"] for q in added}
        out.append(f"cuts added for {_said(added)}{_by_steps(tell(mine | within('new', mine), set()))}")
    if dropped:
        mine = {p["label"] for p in dropped}
        tell(set(), mine | within("old", mine))
        out.append(f"no cuts any more for {_said(dropped)}")
    moved = [(p, q) for p, q, how in same if how == "moved"]
    by_way = {}
    for p, q in moved:
        way = _way((q["at"][0] - p["at"][0], q["at"][1] - p["at"][1]))
        by_way.setdefault(way, []).append((p, q))
    for way, ps in by_way.items():
        mine = {q["label"] for _, q in ps}
        tell(mine | within("new", mine), {p["label"] for p, _ in ps} | within("old", {p["label"] for p, _ in ps}))
        if way:
            every = len(ps) == len(Q) > 1
            out.append(f"{'all ' + str(len(ps)) + ' pieces' if every else listing(sorted(mine, key=lambda x: (len(x), x)))} moved {way}")
    for p, q, how in same:
        if how == "changed":
            tell({q["label"]}, {p["label"]})
            a, b = size(p["w"], p["h"]), size(q["w"], q["h"])
            out.append(f"{q['label']} is {b} now, it was {a}" if a != b else f"{q['label']}'s outline changed")
    # the cut-outs of the pieces that stayed
    shift = {q["label"]: (q["at"][0] - p["at"][0], q["at"][1] - p["at"][1]) for p, q, _ in same}
    was = {q["label"]: p["label"] for p, q, _ in same}
    for lb in sorted(have, key=lambda x: (len(x), x)):
        a, b = [c for c in cuts["old"] if c["of"] == was[lb]], [c for c in cuts["new"] if c["of"] == lb]
        ones = _cut_pairs(a, b, shift[lb])
        for c in b:
            if not any(c is y for _, y, _ in ones):
                out.append(f"a {size(c['w'], c['h'])} cut-out added in {lb}{_by_steps(tell({c['label']}, set()))}")
        for c in a:
            if not any(c is x for x, _, _ in ones):
                tell(set(), {c["label"]})
                out.append(f"{lb}'s {size(c['w'], c['h'])} cut-out is gone")
        for x, y, how in ones:
            if how == "same":
                continue
            tell({y["label"]}, {x["label"]})
            way = _way((y["at"][0] - x["at"][0] - shift[lb][0], y["at"][1] - x["at"][1] - shift[lb][1]))
            if how == "changed":
                out.append(f"cut-out {y['label']} is {size(y['w'], y['h'])} now, it was {size(x['w'], x['h'])}")
            elif way:
                out.append(f"cut-out {y['label']} moved {way}")
    rest, lost = [s["n"] for s in fresh if s["n"] not in told], [s for s in gone if s["n"] not in told_old]
    if rest and lost:
        out.append(f"{steps_words(rest, NAMED)} cut{'s' if len(rest) == 1 else ''} differently")
    elif rest:
        out.append(f"{plural(len(rest), 'cut')} added{_by_steps(rest)}")
    elif lost:
        out.append(f"{plural(len(lost), 'cut')} taken out")
    if not in_order:
        out.append("the cuts in another order")
    if not out:
        return "the cuts are the same"
    line = out[0]
    for k, x in enumerate(out[1:], 1):
        if len(line) + 2 + len(x) > MOST:
            return f"{line}; and {plural(len(out) - k, 'more change')}"
        line += "; " + x
    return line


def _cut_pairs(a, b, shift) -> list:
    """The cut-outs of one piece in both saves, as same_pieces gives them, measured from the piece: it may have moved."""
    home = [dict(c, b=(c["b"][0] + shift[0], c["b"][1] + shift[1], c["b"][2] + shift[0], c["b"][3] + shift[1])) for c in a]
    out = []
    for p, q, how in same_pieces([_row(c, k) for k, c in enumerate(home)], [_row(c, k) for k, c in enumerate(b)]):
        out.append((a[int(p["label"])], b[int(q["label"])], how))
    return out


def _row(c, k) -> dict:
    return dict(label=str(k), bounds=c["b"], width=c["w"], height=c["h"], area=c["area"])


def saved_again(old: dict, new: dict) -> str | None:
    """The message's second line: 'Saved again at 3:35 pm: cuts added for …', with the day when the save before it was sent on another
    one ("on Dec 22 at 7:10 am"). None when the data do not say what changed."""
    what = words(old, new)
    if what is None:
        return None
    was, now = (str((d.get("program") or {}).get("sent") or "") for d in (old, new))
    same_day = was[:10] == now[:10]
    day, _, hour = sent_words(now).partition(", ")
    at = f" at {hour}" if same_day and hour else f" on {day}" + (f" at {hour}" if hour else "") if day else ""
    return f"Saved again{at}: {what}"
