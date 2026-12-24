"""The rows of the email to the templater: what each drawing's checklist says, in words.

Shared by the email (service/email_note.py, which lays the rows out as HTML and text) and the email pictures
(checker/markup.py, whose panel repeats the rows with an F number on the picture), so both say the same. Plain Python
only: the service imports it as checker.email_rows, the markup process (which runs in checker/) as email_rows.

drawing_rows() takes one drawing as the service has it: the checker's JSON (findings with their id, severity, piece and
`email` form; pieces; tall_splashes; checklist). A ✓ row comes from the checklist and shows the values; a problem row
comes from a finding's own short form (Finding.email), grouped when the same thing is on several tops or at several
walls, with its F numbers, or its labels (A1 ..., Task 27) when the service has given the findings theirs: only those
whose mark is on a picture (Task 75). No row names a piece: the number on the picture shows it (Task 76). Levels are the
final ones: the AI review may lower a finding (a note gets no row), never raise one.
"""
from __future__ import annotations

import os
import re

ROWS = ("Seams", "Front overhang", "Exposed end", "Seating", "Island overhang", "Raised bar", "Corners", "Wall", "Sink",
        "Cooktop", "Outlets", "Range opening", "Installation gap", "Polish", "Splashes", "Flat edge", "Edge profile", "Mitered edges",
        "Drawing")                                # the checker's EMAIL_ROWS
BOTH = ("Front overhang", "Exposed end", "Installation gap")    # these show the good values beside a problem; other rows one or the other
TALL_BOTH = ("Polish",)                           # ... and on a full-height splash (Task 45): every polish
WALLS_MAX = 26                                    # letters: more names of walls than this are counted (a row of 90 letters at most)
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


def on_a_picture(x: dict) -> bool:
    """Whether the email's pictures have a mark for this finding (markup.draw_marks): a CRITICAL, a WARNING or a CHECK with a
    place. A finding with no place ("job type not known") and an overhang off its standard (a yellow number on the edge)
    have none, so the list names no label for them (Task 75: what the list says is on the pictures, and the other way)."""
    return x["severity"] in LEVEL_MARK and x.get("at", True) is not None


def say(x: dict, upper: bool = True) -> str:
    """One finding's note, with its edge: 'Right end: **2"** · max 1 1/8"'; its first letter a capital (a row's note), or as
    written (upper=False: after the row's name on a close-up, Task 60)."""
    e = x["email"]
    text = (f"{e['edge']}: " if e.get("edge") else "") + e["note"]
    return text[:1].upper() + text[1:] if upper else text


def tops_of(xs: list[dict]) -> int:
    """How many tops these findings are on; two of one size are two."""
    return len({x["piece"] if x.get("piece_no") is None else x["piece_no"] for x in xs})


def walls_text(xs: list[dict]) -> str:
    """The walls these findings are about, one each: 'the back and right end', 'both ends', 'the left and top edges'; '3 walls',
    '4 walls of 3 tops' where that is shorter ('pieces' when one is a splash)."""
    tops, names = tops_of(xs), [x["email"].get("edge") or "" for x in xs]
    if tops > 1:
        return f"{len(xs)} walls of {tops} {'tops' if all(x['piece'].endswith('top') for x in xs) else 'pieces'}"
    if set(names) == {"left end", "right end"} and len(names) == 2:
        return "both ends"
    said = "the " + (" and ".join(n.removesuffix(" edge") for n in names) + " edges" if len(names) > 1 and all(n.endswith(" edge") for n in names)
                     else " and ".join(names))
    return said if len(set(names)) == len(names) <= 2 and len(said) <= WALLS_MAX else f"{len(names)} walls"


def grouped(marked: list[tuple[dict, object]]) -> list[tuple[str, object, str, list[dict]]]:
    """[(finding, mark)] as the email's list has them, each with its short form (`email`): [(row, mark, note, its findings)].
    The same thing on several tops, or at several walls, with one mark is one entry. The post groups with it too (Task 76)."""
    groups: dict = {}
    for x, mark in marked:
        e = x["email"]
        key = (e["row"], mark, "many", e["many"]) if e.get("many") else (e["row"], mark, "one", say(x))
        groups.setdefault(key, []).append(x)
    out = []
    for (row, mark, how, text), xs in groups.items():
        if how == "many" and (len(xs) > 1 or "{walls}" in text):
            text = text.format(n=len(xs), tops=tops_of(xs), walls=walls_text(xs))
            text = text[:1].upper() + text[1:]
        elif how == "many":
            text = say(xs[0])
        out.append((row, mark, text, xs))
    return out


def refs_of(xs: list[dict]) -> str:
    """The labels of these findings, of those on a picture (on_a_picture); an F number where there is no label."""
    return refs_text([x.get("label") or x["id"] for x in xs if on_a_picture(x)])


def letters_of(f: dict, xs: list[dict]) -> str:
    """Where to look for these findings when none has a pin: the letter of their picture, 'B'. It is an overhang off its standard (a NOTE; its
    yellow number stands on its edge), and with no size of a piece the words don't say which one it is on (Task 76). The letter ends
    the piece's name, 'left top B'; "" where the names are not known."""
    pieces = f.get("pieces") or []
    names = [pieces[x["piece_no"]].get("name") for x in xs if x.get("piece_no") is not None and x.get("at") is not None]
    return ", ".join(sorted({name.split()[-1] for name in names if name}))


def drawing_rows(f: dict, i: int, notes: dict) -> list[dict]:
    """The rows of drawing i, in the order of ROWS: {row, mark, refs, value (a ✓ row) or note (a problem row)}; a problem
    row also has ids, its F numbers. refs: the labels of those on a picture (on_a_picture), else its letter (letters_of)."""
    marked = []
    for x in (x for x in f["findings"] if x.get("email")):
        # an overhang off its standard (a NOTE or INFO) is a yellow row; a finding the review lowered to a note has none
        mark = LEVEL_MARK.get(final_level(x, notes, i)) if x["severity"] in LEVEL_MARK else "warn"
        if mark is not None:
            marked.append((x, mark))
    bad = []
    for row, mark, text, xs in grouped(marked):
        ids = sorted(int(x["id"][1:]) for x in xs)
        bad.append(dict(row=row, mark=mark, refs=refs_of(xs) or letters_of(f, xs), note=text, first=ids[0], ids=ids))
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


def lip_row(files: list[dict], notes: dict, name: str) -> dict | None:
    """The one blue row on top of the email when a sink's lip is asked (Task 75; the shop, 2026-12-23: "Agent must always
    question [the templater] what are sink lips"): '<name>, please advise the sink lip (A3)', or with more drawings
    '<name>, please advise the sink lips: Bath 2 (A1), Bath 3 (B1), Powder (C1)'. None when nothing asks for a lip. The
    drawing's own row stays, and the summary counts only that one. name: the templater's, or "" (then "Please advise ...").
    The automation reads "please advise the sink lip" in the email's text: it knows by it that the lip was asked."""
    asked = []
    for i, f in enumerate(files, 1):
        xs = [x for x in f.get("findings") or [] if (x.get("email") or {}).get("asks") == "lip" and final_level(x, notes, i) in LEVEL_MARK]
        if f.get("ok") and xs:
            asked.append((heading(f), refs_text([x.get("label") or x["id"] for x in xs if on_a_picture(x)]), len(xs)))
    if not asked:
        return None
    many = sum(n for *_, n in asked) > 1
    where = ": " + ", ".join(head + (f" ({refs})" if refs else "") for head, refs, _ in asked) if len(files) > 1 \
        else f" ({asked[0][1]})" if asked[0][1] else ""
    note = "Customer's sinks: the cut-outs are in the DXF, the lips are not in your email." if many \
        else "Customer's sink: the cut-out is in the DXF, the lip is not in your email."
    return dict(row=f"{name + ', please' if name else 'Please'} advise the sink lip{'s' if many else ''}{where}", mark="ask", refs="", note=note)


def named(files: dict | list[dict], text: str) -> str:
    """A text of the check's or of the AI's with every piece called as on the pictures, 'left top A' (the JSON's `pieces`, each
    with its `name` from the markup: markup.piece_names), where it has its size, '102 1/2" top' (Task 76; the shop, 2026-12-23:
    "we dont need to write all dimensions like length and width of each piece"). files: the drawing it is about, or all of an
    email's. Two pieces of one size: 'left top A or right top A'; 'the 60" top' is 'top A', with no "the". Without pictures the names
    are not known and the text stays: then only the size tells the pieces apart."""
    names: dict = {}
    for p in (p for f in ([files] if isinstance(files, dict) else files) for p in f.get("pieces") or []):
        if isinstance(p, dict) and p.get("label") and p.get("name"):
            names.setdefault(p["label"], []).append(p["name"])
    for label in sorted(names, key=len, reverse=True):
        rx = re.escape(label).replace('"', "(?:[\"″”“]|''|[ -]?in(?:ch)?(?:es)?\\b)").replace("\\ ", r"\s+")
        rx = re.sub(r"\\s\+[x×]\\s\+", lambda m: r"\s*[x×]\s*", rx)
        said = " or ".join(names[label])
        text = re.sub(rf"(?:\b([Tt])he\s+)?(?<![\w/.]){rx}(?!\w)", lambda m: said[0].upper() + said[1:] if m[1] == "T" else said, text)
    return text


def heading(f: dict) -> str:
    """The section's name: the area from the file name ('jack and jill' -> 'Jack and Jill'), else the file's name."""
    job = f.get("job") or {}
    name = job.get("area") or job.get("name") or os.path.splitext(f["name"])[0]
    words = re.split(r"(\s+)", name.strip())
    return "".join(w if k and w.lower() in ("and", "of", "the", "for", "with") else w[:1].upper() + w[1:] for k, w in enumerate(words))
