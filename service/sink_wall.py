"""The sink against the back wall, after the job reader (Task 37, 2026-12-14; changed by Task 45, 2026-12-15).

The template checker judges every undermount sink against the wall as drawn (rule R3w: 5 1/2" from the finished wall
with a stone splash or when nothing says what goes on the wall, 4 3/4" with tile, 5" in a vanity). The black line is the
wall the templater measured (the red edge where he drew none), and it stays the wall, bare studs or not: the shop, 2026-12-15, "when [the templater] sends
a dxf and there is not sheetrock he always assumes there will be sheetrock half inch thick so shifts wall line in
advance". So nothing is measured again here and no finding is added. When a photo that was sent clearly shows bare
studs ("we can always check with [the templater] and ask a question if on the photo clearly there is no sheetrock and we
can see studs"), the templater is asked once per email, as a confirmation, and that question goes first.

The job reader (service/reader.py) only says what the photos show (`sink_wall`); the gate keeps bare studs only with the
photo that shows them. What the reader says is kept with the templates in the job record (`site`); the CNC check reads
it but no longer moves the wall either (cnc/template_checks.py, A1).
"""
from __future__ import annotations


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
    return f"The photos show bare studs{where}: you allowed the usual 1/2\" for the sheetrock, right?"


def apply(files: list[dict], review: dict | None, max_questions: int = 3) -> dict:
    """With bare studs in a photo that was sent, and no word from the templater that he allowed for the sheetrock: the
    confirmation question, first among the review's questions (a question of the AI's about the same is left out). The
    wall stays where he drew it: `files` are not changed. Changes `review` in place. Returns what it did:
    dict(studs, sinks (the sinks judged against the wall, for the log), added (always 0), question)."""
    s = site(review)
    out = dict(studs=bool(s and s["bare_studs"] and not s["sheetrock_allowed"]), sinks=0, added=0, question=None)
    if not out["studs"]:
        return out
    out["sinks"] = sum(len(f.get("sink_walls") or []) for f in files if f.get("ok"))
    out["question"] = question(s)
    same = ("sheetrock", "sheet rock", "drywall", "wall board", "studs")     # the AI asking the same: the code's question stands
    qs = [q for q in review.get("questions") or [] if not any(w in q.lower() for w in same)]
    review["questions"] = ([out["question"]] + qs)[:max_questions]
    return out
