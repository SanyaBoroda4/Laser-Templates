"""The templater's instructions about cut-outs, after the job reader (Task 46; the shop, 2026-12-15: "it mean both agents
needs to communicate it and when [the CNC programmer] sends file we need to see clearly that outlet is removed in
cutting file").

The job reader lists each instruction of the templater's about a cut-out (`cutout_notes`: leave a drawn one out, a box
left out of the drawing on purpose, one to cut that is not drawn, one to move). The gate (service/review.py) keeps a note
only with his own words from the email, a drawing and piece the reader was given, and a drawn cut-out of that piece; a
note that ties to no drawn cut-out became a question to him.

A box he left out of the drawing on purpose is not drawn, so it is on no piece (Task 50; the shop, 2026-12-15: his note
covers the whole email): the gate keeps it with no drawing, piece or cut-out (`scope` "email"), and here it is one row
at the top of the email, one line of the post and of the report, and a note on every template of the email in the job
record, so that the CNC check finds it from any of their pieces.

Here, in code: each kept note about a drawn cut-out becomes a row of the email to the templater (in the drawing's
checklist) and a line of the post; the notes are kept with their template in the job record, for the CNC check
(cnc/template_checks.py, A10); and a drawn cut-out he said not to cut gets a red cross and "do not cut" on the pictures
(checker/markup.py, `--cross`).
"""
from __future__ import annotations

import re

ROW = {"outlet": "Outlets", "sink": "Sink", "library": "Sink", "drop-in": "Sink", "cooktop": "Cooktop"}
LEFT_OUT = "left out of the drawing"
TOP_ROW = "Left out on purpose"                  # the email's row, and the post's and the report's line (Task 50)
IN_THE_PHOTO = re.compile(r",?\s*\bin (?:the|this) photo\b,?", re.I)
ARTICLE = re.compile(r"(?:the|a|an)\s+", re.I)
NAMES_BOX = re.compile(r"(?:[\w-]+\s+){0,2}box\b", re.I)     # the reader's words name the box already: "blue box framed red"


def notes(review: dict | None) -> list[dict]:
    """The notes the gate kept; [] when the review did not run."""
    if not review or not review.get("ok"):
        return []
    return [n for n in review.get("cutout_notes") or [] if isinstance(n, dict)]


def wide(n: dict) -> bool:
    """A note of the whole email, on no piece: a box left out of the drawing (Task 50)."""
    return n.get("scope") == "email" or n.get("action") == LEFT_OUT


def email_wide(review: dict | None) -> list[dict]:
    """The kept notes of the whole email (Task 50)."""
    return [n for n in notes(review) if wide(n)]


def _photo(p: str | None) -> str:
    m = re.fullmatch(r"P(\d+)", p or "")
    return f" in photo {m.group(1)}" if m else ""


def box_words(n: dict) -> str:
    """'the box framed red high at the far left next to the corner in photo 2': where the box he left out is, in the
    reader's words (an "in the photo" of theirs taken out when the photo is named), and the photo that frames it. Words
    that name the box themselves ("blue box framed red …", "the outlet box …") get no "the box" of their own (the 03c
    run of 2026-12-16 wrote "the box blue box framed red")."""
    where = (n.get("where") or "").strip().rstrip(".")
    shown = _photo(n.get("photo"))
    if shown:
        where = " ".join(IN_THE_PHOTO.sub("", where).split()).strip(" ,")
    lead = ARTICLE.match(where)
    bare = where[lead.end():] if lead else where
    if bare and (lead or NAMES_BOX.match(bare)):
        return f"the {bare}{shown}"
    return f"the box {where}{shown}" if where else f"a box{shown}"


def words(n: dict, cut: dict | None) -> str:
    """What the note asks, in words, without his quote: 'outlet 1 (2 1/2" × 4") is not to be cut'."""
    what = f"{cut['name']} ({cut['size']})" if cut else ""
    where = (n.get("where") or "").strip().rstrip(".")
    if n["action"] == LEFT_OUT:
        return f"{box_words(n)} is left out on purpose"
    if n["action"] == "do not cut":
        return f"{what} is not to be cut"
    if n["action"] == "move":
        return f"{what} is to be moved" + (f": {where}" if where else "")
    return f"a cut-out to cut that is not drawn{': ' + where if where else ''}"


def apply(files: list[dict], review: dict | None, templater: str) -> dict:
    """Puts each kept note about a drawn cut-out on its drawing (`f["cutout_notes"]`, with its words and its row) and in
    the drawing's checklist row (the email's ✓ row: "Outlets: 4 drawn; outlet 1 (2 1/2" × 4") is not to be cut (your
    note: "…")"). A note of the whole email goes on no drawing (`top_rows`, `email_lines`). Changes `files` in place.
    Returns dict(notes: how many were put on a drawing, email: how many are the whole email's)."""
    out = dict(notes=0, email=0)
    for n in notes(review):
        if wide(n):
            out["email"] += 1
            continue
        m = re.fullmatch(r"D(\d+)", n.get("drawing") or "")
        if not m or not 0 < int(m.group(1)) <= len(files):
            continue
        f = files[int(m.group(1)) - 1]
        if not f.get("ok"):
            continue
        cut = next((c for c in f.get("cutout_list") or [] if c.get("id") == n.get("cutout")), None)
        row = ROW.get((cut or {}).get("kind") or "outlet", "Outlets")
        said = words(n, cut)
        f.setdefault("cutout_notes", []).append(dict(n, row=row, words=said, name=(cut or {}).get("name")))
        out["notes"] += 1
        drawn = sum(1 for c in f.get("cutout_list") or [] if c.get("piece") == n["piece"] and ROW.get(c.get("kind"), "Outlets") == row)
        text = f'{said} (your note: "{n["quote"]}")'
        rows = f.setdefault("checklist", [])
        have = next((c for c in rows if c.get("row") == row), None)
        if have is not None:
            have["value"] = f"{have['value']}; {text}"
        else:
            rows.append(dict(row=row, value=(f"{drawn} drawn; " if drawn else "") + text))
    return out


def top_rows(review: dict | None) -> list[dict]:
    """The email's rows over the first drawing (Task 50), one per box left out of the drawing on purpose: '✓ Left out on
    purpose: the box framed red high at the far left in photo 2 (your note: "Ignored red outlet in the drawing.")'."""
    return [dict(row=TOP_ROW, mark="ok", refs="", value=f'{box_words(n)} (your note: "{n["quote"]}")') for n in email_wide(review)]


def email_lines(review: dict | None, templater: str) -> list[str]:
    """The post's and the report's line for each (plain text; the caller escapes it): 'Left out on purpose: the box …
    in photo 2 (the templater's note: "Ignored red outlet in the drawing.")'."""
    return [f'{TOP_ROW}: {box_words(n)} ({templater}\'s note: "{n["quote"]}")' for n in email_wide(review)]


def post_lines(f: dict, templater: str) -> list[str]:
    """The post's lines for one drawing's notes (plain text; the caller escapes them): 'Outlets: outlet 1 (2 1/2" × 4")
    is not to be cut (the templater's note: "Leave the left outlet out.")'."""
    return [f'{n["row"]}: {n["words"]} ({templater}\'s note: "{n["quote"]}")' for n in f.get("cutout_notes") or []]


def for_store(files: list[dict], review: dict | None) -> dict | None:
    """{file name: [note]} for the job record: each note about a drawn cut-out with the template piece it is on
    (`piece_id`, as in the facts: p1) and its cut-out's id and name; and on every drawing of the email each note of the
    whole email, with no piece (`piece` and `piece_id` None, `scope` "email": Task 50), so that the CNC check finds it
    from any piece of these templates. None when the review did not run: then a record keeps the notes it has; a review
    that ran replaces them, also with none (a later email about the same drawing says what holds now)."""
    if not review or not review.get("ok"):
        return None
    every = [dict(piece=None, piece_id=None, cutout=None, name=None, action=n["action"], where=n.get("where") or "", quote=n["quote"],
                  photo=n.get("photo"), scope="email") for n in email_wide(review)]
    out = {}
    for f in files:
        if not f.get("ok"):
            continue
        labels = [p.get("label") for p in f.get("pieces") or [] if isinstance(p, dict)]
        rows = []
        for n in f.get("cutout_notes") or []:
            k = labels.index(n["piece"]) + 1 if n["piece"] in labels else None
            rows.append(dict(piece=n["piece"], piece_id=f"p{k}" if k else None, cutout=n.get("cutout"), name=n.get("name"),
                             action=n["action"], where=n.get("where") or "", quote=n["quote"], photo=n.get("photo")))
        out[f["name"]] = rows + [dict(n) for n in every]
    return out


def crosses(files: list[dict]) -> dict:
    """{file name: [cut-out id]}: the drawn cut-outs the templater said not to cut, for a red cross on the pictures."""
    out = {}
    for f in files:
        ids = [n["cutout"] for n in f.get("cutout_notes") or [] if n.get("action") == "do not cut" and n.get("cutout")]
        if ids:
            out[f["name"]] = ids
    return out
