"""The rows of the email to the templater: what each drawing's checklist says, in words.

Shared by the email (service/email_note.py, which lays the rows out as HTML and text) and the email pictures
(checker/markup.py, whose panel repeats the rows with an F number on the picture), so both say the same. Plain Python
only: the service imports it as checker.email_rows, the markup process (which runs in checker/) as email_rows.

drawing_rows() takes one drawing as the service has it: the checker's JSON (findings with their id, severity, piece and
`email` form; pieces; tall_splashes; checklist). A ✓ row comes from the checklist and shows the values; a problem row
comes from a finding's own short form (Finding.email), grouped when the same thing is on several tops, with its F
numbers, or its labels (A1 ..., Task 27) when the service has given the findings theirs. Levels are the final ones: the AI review may lower a finding (a note gets no row), never raise one.
"""
from __future__ import annotations

import os
import re

ROWS = ("Size", "Seams", "Front overhang", "Exposed end", "Seating", "Island overhang", "Raised bar", "Corners", "Wall", "Sink",
        "Cooktop", "Outlets", "Range opening", "Wall gap", "Polish", "Splashes", "Flat edge", "Edge profile", "Mitered edges", "Drawing")   # the checker's EMAIL_ROWS
BOTH = ("Front overhang", "Exposed end")          # these show the good values beside a problem; other rows one or the other
TALL_BOTH = ("Wall gap", "Polish")                # ... and on a full-height splash (Task 45): every gap and every polish shown
LEVEL_MARK = {"CRITICAL": "crit", "WARNING": "warn", "CHECK": "ask"}


def refs_text(ids: list[str]) -> str:
    """['F3', 'F4', 'F5', 'F6'] -> 'F3–F6'; ['F1', 'F4'] -> 'F1, F4'. Labels (Task 27) the same within each letter, the
    letters in order: ['C3', 'A2', 'C2', 'B1'] -> 'A2, B1, C2, C3'; ['C1', 'C2', 'C3'] -> 'C1–C3'."""
    parts = sorted((m[1], int(m[2])) for m in (re.fullmatch(r"([A-Z]+)(\d+)", x) for x in ids) if m)
    out = []
    for letter in sorted({p[0] for p in parts}, key=lambda t: (len(t), t)):
        runs = []
        for n in sorted(n for t, n in parts if t == letter):
            if runs and n == runs[-1][1] + 1:
                runs[-1][1] = n
            else:
                runs.append([n, n])
        for a, b in runs:
            out.append(f"{letter}{a}" if a == b else f"{letter}{a}–{letter}{b}" if b > a + 1 else f"{letter}{a}, {letter}{b}")
    return ", ".join(out)


def final_level(x: dict, notes: dict, i: int) -> str:
    """The finding's level after the AI review (it may lower one, never raise it)."""
    note = notes.get(f"D{i}-{x.get('id')}") or {}
    return note["new_severity"] if note.get("verdict") == "lower" and note.get("new_severity") else x["severity"]


def say(x: dict, tops: int, upper: bool = True) -> str:
    """One finding's note, with its piece when the drawing has several tops: '41 7/16" top, right end: **2"** · max 1"';
    its first letter a capital (a row's note), or as written (upper=False: after the row's name on a close-up, Task 60)."""
    e = x["email"]
    text = (f"{e['edge']}: " if e.get("edge") else "") + e["note"]
    if e.get("label", True) and tops > 1 and x["piece"] not in ("job", "drawing"):
        text = f"{x['piece']}{', ' if e.get('edge') else ': '}{text}"
    return text[:1].upper() + text[1:] if upper else text


_say = say


def drawing_rows(f: dict, i: int, notes: dict) -> list[dict]:
    """The rows of drawing i, in the order of ROWS: {row, mark, refs, value (a ✓ row) or note (a problem row)}; a problem
    row also has ids, its F numbers."""
    tops = sum(1 for p in f.get("pieces") or [] if p["kind"] == "top") + len(f.get("tall_splashes") or [])
    groups: dict = {}
    for x in f["findings"]:
        if not x.get("email"):
            continue
        if x["severity"] in LEVEL_MARK:
            mark = LEVEL_MARK.get(final_level(x, notes, i))
            if mark is None:                     # lowered to a note by the review: no row
                continue
        else:
            mark = "warn"                        # an overhang off its standard (a NOTE or INFO): a yellow row
        e = x["email"]
        key = (e["row"], mark, "many", e["many"]) if e.get("many") else (e["row"], mark, "one", _say(x, tops))
        groups.setdefault(key, []).append(x)
    bad = []
    for (row, mark, how, text), xs in groups.items():
        if how == "many" and len(xs) > 1:
            text = text.format(n=len(xs), tops=len({x["piece"] for x in xs}))
            text = text[:1].upper() + text[1:]
        elif how == "many":
            text = _say(xs[0], tops)
        ids = sorted(int(x["id"][1:]) for x in xs)
        bad.append(dict(row=row, mark=mark, refs=refs_text([x.get("label") or x["id"] for x in xs]), note=text, first=ids[0], ids=ids))
    has = {r["row"] for r in bad}
    both = BOTH + (TALL_BOTH if (f.get("job") or {}).get("type") == "splash" else ())
    out = []
    for row in ROWS:
        good = next((c for c in f.get("checklist") or [] if c["row"] == row), None)
        if good and (row not in has or row in both):
            name = "Sinks" if row == "Sink" and re.match(r"\d+ · ", good["value"]) else row
            out.append(dict(row=name, mark="ok", refs="", value=good["value"]))
        out += sorted((r for r in bad if r["row"] == row), key=lambda r: r["first"])
    return out


def heading(f: dict) -> str:
    """The section's name: the area from the file name ('jack and jill' -> 'Jack and Jill'), else the file's name."""
    job = f.get("job") or {}
    name = job.get("area") or job.get("name") or os.path.splitext(f["name"])[0]
    words = re.split(r"(\s+)", name.strip())
    return "".join(w if k and w.lower() in ("and", "of", "the", "for", "with") else w[:1].upper() + w[1:] for k, w in enumerate(words))
