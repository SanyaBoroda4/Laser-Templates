"""The templater's instructions about cut-outs, after the job reader (Task 46; the shop, 2026-12-15: "it mean both agents
needs to communicate it and when [the CNC programmer] sends file we need to see clearly that outlet is removed in
cutting file").

The job reader lists each instruction of the templater's about a cut-out (`cutout_notes`: leave a drawn one out, a box
left out of the drawing on purpose, one to cut that is not drawn, one to move). The gate (service/review.py) keeps a note
only with his own words from the email, a drawing and piece the reader was given, and a drawn cut-out of that piece, or
none for a box he left out of the drawing on purpose; a note that ties to no drawn cut-out became a question to him.

Here, in code: each kept note becomes a row of the email to the templater (in the drawing's checklist) and a line of the
post; the notes are kept with their template in the job record, for the CNC check (cnc/template_checks.py, A10); and a
drawn cut-out he said not to cut gets a red cross and "do not cut" on the pictures (checker/markup.py, `--cross`).
"""
from __future__ import annotations

import re

ROW = {"outlet": "Outlets", "sink": "Sink", "library": "Sink", "drop-in": "Sink", "cooktop": "Cooktop"}


def notes(review: dict | None) -> list[dict]:
    """The notes the gate kept; [] when the review did not run."""
    if not review or not review.get("ok"):
        return []
    return [n for n in review.get("cutout_notes") or [] if isinstance(n, dict)]


def _photo(p: str | None) -> str:
    m = re.fullmatch(r"P(\d+)", p or "")
    return f" in photo {m.group(1)}" if m else ""


def words(n: dict, cut: dict | None) -> str:
    """What the note asks, in words, without his quote: 'the box framed red at the far left is left out on purpose'."""
    what = f"{cut['name']} ({cut['size']})" if cut else ""
    where = (n.get("where") or "").strip().rstrip(".")
    if n["action"] == "left out of the drawing":
        return f"the box {where}{_photo(n.get('photo'))} is left out on purpose" if where else f"a box{_photo(n.get('photo'))} is left out on purpose"
    if n["action"] == "do not cut":
        return f"{what} is not to be cut"
    if n["action"] == "move":
        return f"{what} is to be moved" + (f": {where}" if where else "")
    return f"a cut-out to cut that is not drawn{': ' + where if where else ''}"


def apply(files: list[dict], review: dict | None, templater: str) -> dict:
    """Puts each kept note on its drawing (`f["cutout_notes"]`, with its words and its row) and in the drawing's
    checklist row (the email's ✓ row: "Outlets: 4 drawn; the box framed red in photo 2 is left out on purpose (your note:
    "…")"). Changes `files` in place. Returns dict(notes: how many were put on a drawing)."""
    out = dict(notes=0)
    for n in notes(review):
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


def post_lines(f: dict, templater: str) -> list[str]:
    """The post's lines for one drawing's notes (plain text; the caller escapes them): 'Outlets: the box framed red at
    the far left in photo 2 is left out on purpose (the templater's note: "Ignored red outlet in the drawing.")'."""
    return [f'{n["row"]}: {n["words"]} ({templater}\'s note: "{n["quote"]}")' for n in f.get("cutout_notes") or []]


def for_store(files: list[dict], review: dict | None) -> dict | None:
    """{file name: [note]} for the job record: each note with the template piece it is on (`piece_id`, as in the facts:
    p1) and its cut-out's id and name. None when the review did not run: then a record keeps the notes it has; a review
    that ran replaces them, also with none (a later email about the same drawing says what holds now)."""
    if not review or not review.get("ok"):
        return None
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
        out[f["name"]] = rows
    return out


def crosses(files: list[dict]) -> dict:
    """{file name: [cut-out id]}: the drawn cut-outs the templater said not to cut, for a red cross on the pictures."""
    out = {}
    for f in files:
        ids = [n["cutout"] for n in f.get("cutout_notes") or [] if n.get("action") == "do not cut" and n.get("cutout")]
        if ids:
            out[f["name"]] = ids
    return out
