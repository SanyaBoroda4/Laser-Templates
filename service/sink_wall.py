"""The sink against the back wall, after the job reader (Task 37, the shop, 2026-12-14).

The template checker judges every undermount sink against the wall as drawn (rule R3w: 5 3/4" from the finished wall
with a stone splash or when nothing says what goes on the wall, 4 7/8" with tile, 5" in a vanity). The red edge is the
wall the templater measured. When his photos show the wall behind a sink with no sheetrock yet (bare studs), that wall
is not the finished one: until he says he allowed for the sheetrock, the finished wall is taken 1/2" closer, and he is
asked. The job reader (service/reader.py) only says what the photos show (`sink_wall`); this module, code and not the AI,
measures nothing new: it takes the checker's own distance less 1/2" against the checker's own limit, and adds the
warning the checker would give, the line that says why, and the question for the templater.

What the reader says is kept with the templates in the job record (`site`), so the CNC check of a later program of the
same job takes the same 1/2" (cnc/template_checks.py, A1).
"""
from __future__ import annotations

SHEETROCK = 0.5             # in: standard sheetrock, between the studs in the photo and the finished wall
UNDER = 0.0005              # as the checker: under its limit when it is this much under


def inch(x: float, den: int = 16) -> str:
    """Inches to the nearest 1/16, as the checker writes them: 4 5/8"."""
    n = round(x * den)
    whole, rest = divmod(abs(n), den)
    if rest:
        from math import gcd
        g = gcd(rest, den)
        frac = f"{rest // g}/{den // g}"
        text = f"{whole} {frac}" if whole else frac
    else:
        text = str(whole)
    return ("-" if n < 0 else "") + text + '"'


def site(review: dict | None) -> dict | None:
    """What the job reader saw of the site, as the job record keeps it: on_wall ("stone splash", "tile" or "not known"),
    bare_studs, sheetrock_allowed, photo. None when the review did not run or the reader gave nothing."""
    if not review or not review.get("ok"):
        return None
    w = review.get("sink_wall")
    if not isinstance(w, dict):
        return None
    return dict(on_wall=w.get("on_wall") or "not known", bare_studs=bool(w.get("bare_studs")),
                sheetrock_allowed=bool(w.get("sheetrock_allowed")), photo=w.get("photo"))


def question(s: dict) -> str:
    where = f" ({s['photo']})" if s.get("photo") else ""
    return (f"The photos show the wall behind the sink with no sheetrock yet{where}. Did you allow for the sheetrock in the "
            "template? Until you say so, the sink is checked as if the finished wall were 1/2\" closer.")


def apply(files: list[dict], review: dict | None, max_questions: int = 3) -> dict:
    """With bare studs in the photos and no word that the sheetrock was allowed for: every sink the checker judged
    against the wall (its `sink_walls`) is judged again from the finished wall, 1/2" closer. A sink that was fine and
    is not any more gets a WARNING of its own; one the checker already warned about gets the line that says how much
    less it is. The question goes first among the review's questions. Changes `files` and `review` in place.
    Returns what it did: dict(studs, sinks, added, question)."""
    s = site(review)
    out = dict(studs=bool(s and s["bare_studs"] and not s["sheetrock_allowed"]), sinks=0, added=0, question=None)
    if not out["studs"]:
        return out
    why = ("the photos show bare studs behind the sink" + (f" ({s['photo']})" if s.get("photo") else "")
           + ": until the templater says he allowed for the sheetrock, the finished wall is taken 1/2\" closer")
    for f in files:
        if not f.get("ok"):
            continue
        for w in f.get("sink_walls") or []:
            back, limit = float(w["back"]), float(w["limit"])
            fin = back - SHEETROCK
            out["sinks"] += 1
            if fin >= limit - UNDER:
                continue
            line = f"From the finished wall: {inch(fin)} ({why})."
            if not w.get("ok"):                 # the checker warned already: the line that says how much less it is
                for x in f["findings"]:
                    if (x.get("rule") == "R3" and x.get("severity") == "WARNING" and x.get("piece") == w["piece"]
                            and "(R3w)" in x.get("title", "") and x.get("at") == w.get("at")):     # the same sink: the same place
                        if line not in x["lines"]:
                            x["lines"].append(line)
                            if x.get("email"):
                                x["email"] = dict(x["email"], note=x["email"]["note"] + f", {inch(fin)} with the sheetrock")
                        break
                continue
            room = w["room"] if w["room"] == "vanity" else "kitchen, " + ("tile" if w.get("behind") == "tile" else
                                                                         "a stone splash" if w.get("behind") == "stone" else "a stone splash assumed")
            n = len(f["findings"]) + 1
            f["findings"].append(dict(
                id=f"F{n}", rule="R3", severity="WARNING", piece=w["piece"], label=None,
                title=f"{inch(fin)} from the finished wall to the back of the {w['cutout']} ({inch(back)} from the wall as drawn): under "
                      f"{inch(limit)} ({room}) (R3w, bare studs)",
                lines=[f"From the wall as drawn (the red edge) to the back of the cut-out: {inch(back)} ({back:.3f}) at the closest point.",
                       line, f"At least {inch(limit)} is needed: the faucet needs 4 1/2\" clear between what is on the wall and the back of "
                       "the cut-out." if w["room"] != "vanity" else f"A vanity: at least {inch(limit)} from the finished wall."],
                at=w.get("at"), email=dict(row="Sink", note=f"**{inch(fin)}** from the finished wall (bare studs): under **{inch(limit)}**",
                                           edge=None, many=None, label=True), added_by="service: bare studs in the photos (Task 37)"))
            if isinstance(f.get("counts"), dict):
                f["counts"]["WARNING"] = f["counts"].get("WARNING", 0) + 1
            out["added"] += 1
    out["question"] = question(s)
    same = ("sheetrock", "sheet rock", "drywall", "wall board", "studs")     # the AI asking the same: the code's question stands
    qs = [q for q in review.get("questions") or [] if not any(w in q.lower() for w in same)]
    review["questions"] = ([out["question"]] + qs)[:max_questions]
    return out
