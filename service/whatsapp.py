"""WhatsApp: the second chat of the CNC check, beside Telegram (Task 68, 2026-12-18).

The shop: "Text report must be very short and direct. Then overall pics with analysis and then critical warning zoomed
in. Must very good resolution of the photo. ... Report must be very short but with useful info. Job name, moraware link
and then short report in text followed by pics." The way there only sends: nothing reads or answers WhatsApp messages.

What goes there (`KINDS`): a program's message with a CRITICAL or a WARNING (a new one, one saved again, one that came
late), and "clean now" (its text only). Never a clean program's message, a summary or the courier's own messages; and never
a test (Task 77: the shop's people read that group, and tests go to Telegram alone: service/inbox.py, `_queue` and `_send`).

    🔴 *Jane Roe Kitchen* (Pat): 1 CRITICAL, 7 WARNINGS      whose job: the salesperson of a sure Moraware job (Task 71)
    Saved again at 3:35 pm: cuts added for a …     a program that was saved again: what changed (Task 73, cnc/changes.py)
    Moraware: <the job's link>                     "(by the house number)" after it when nothing else names the job (Task
                                                   73); "Moraware: job not sure" (no link) when the match is not sure
    Program: 1234567 Jane Roe Kitchen_2
    *What this is*: A | B: mitered seam, 48" …     the pieces to each other, when the check can say it (Task 73)
    ✅ Fixed: Blade slot (was step 6)              saved again: what is gone, and "(new)" or "(still there)" on each line
    1. 🔴 *Blade slot* (new): Step 14's slot runs 3 1/2" into the 18 1/2" × 61 1/8" outline…
    2. 🟠 *Pieces too close* (still there): 6 places, the worst A | B, 3/8" apart      more than three WARNINGs of one rule
    *For the operator*: Pause after step 5 …       what comes off the table at the program's pause (Task 73)
    Checked with the templater's template          what the check had (Task 71)
    Not checked: sink fit (no cabinet size)        what it could not check, and why; no line when nothing was left out. For
                                                   another manager's job the two are one line (Task 74): "No template:
                                                   sizes and sink fit not checked"
    *Ask the CNC programmer:* “…”                  the orchestrator's question, when it has one

Then the sheet (caption: the job and the counts), then the close-ups of the lines in the text, and of no others (Task 73),
CRITICAL first, six at most (caption: "1/3 🔴 *Blade slot*: …"). No report file. The text is in WhatsApp's own formatting
(*bold*, no HTML), 700 characters at most and the lines of Tasks 71 and 73 on top of them. `test` is for the test round on
the shop's own PC, which shows this very message in Telegram before a new build goes live: "[TEST] " in front, and a clean
program's with its sheet.

`spec` gathers the parts when the message is put in the outbox, `message` writes the text within the limit (the
orchestrator's question may be added then) and picks its pictures, and `payload` is the body for the automation's webhook
when the message is sent. The
pictures go at full size: the sheet as drawn, the close-ups drawn at twice the density for WhatsApp (cnc/closeups.py,
`HD`), never over 4,096 px on the long side. `CNC_WHATSAPP_FORMAT=jpeg` sends them as JPEG (quality 95, no chroma
subsampling); `CNC_WHATSAPP_SHEET_FILE=yes` also sends the sheet as a file, right after it. The automation holds the
WhatsApp gateway's address, its key and the group; this service never does.
"""
from __future__ import annotations

import base64
import io
import os
import re

KINDS = ("problems", "again", "same", "clean now")
MAX = 700                        # characters of the text (Task 68: "very short and direct")
LINES = 6                        # CRITICAL and WARNING lines in it
CLOSEUPS = 6                     # close-ups after the sheet: of the lines in the text alone (Task 73; ten of any finding before)
WHAT, PAUSE = 230, 260           # characters of "What this is" and of the pause, which have room of their own (Task 73)
GONE = 4                         # topics named on the line of what is fixed
SIDE = 4096                      # px on a picture's long side at most: WhatsApp's largest
CAPTION = 200                    # characters of a close-up's sentence in its caption
JOBS = 2                         # Moraware jobs named in one message
EMOJI = {"CRITICAL": "🔴", "WARNING": "🟠"}
CLEAN = "✅"
DANGLING = {"a", "an", "the", "of", "to", "into", "from", "for", "by", "at", "with", "and", "or", "so", "but", "is", "are", "its",
            "own", "each", "both", "on", "in", "than", "under", "over", "about", "along", "through", "past"}   # no cut ends on these
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


# ---------------------------------------------------------------------------------------------------------------------
# the settings
# ---------------------------------------------------------------------------------------------------------------------
def picture_format() -> str:
    """CNC_WHATSAPP_FORMAT: `png` (the default: the pictures as drawn) or `jpeg` (quality 95, no chroma subsampling),
    for a phone that shows PNG soft or refuses it."""
    return "jpeg" if os.environ.get("CNC_WHATSAPP_FORMAT", "").strip().lower() in ("jpeg", "jpg") else "png"


def sheet_file() -> bool:
    """CNC_WHATSAPP_SHEET_FILE: `yes` sends the sheet a second time as a file, right after it, so that the phone keeps
    every pixel of it."""
    return os.environ.get("CNC_WHATSAPP_SHEET_FILE", "").strip().lower() in ("1", "yes", "true", "on")


# ---------------------------------------------------------------------------------------------------------------------
# words
# ---------------------------------------------------------------------------------------------------------------------
def safe(text) -> str:
    """Text on one line that WhatsApp cannot take for its formatting: no '*', '~' or '`' (each becomes a look-alike),
    and no '_' at the edge of a word (it becomes a space; one inside a word, as in a layer's name, stays)."""
    s = " ".join(str(text or "").split())
    s = s.replace("*", "∗").replace("~", "∼").replace("`", "'")
    return re.sub(r"(?<![^\W_])_|_(?![^\W_])", " ", s).strip()


def brief(text, limit: int) -> str:
    """A finding's sentence in `limit` characters at most, for a phone: the whole of it when it fits; else without what
    stands in brackets; else its first sentence, with or without them; else cut at the last clause that fits, or at a
    word, with '…'. The words are the checker's own: nothing is added."""
    s = " ".join(str(text or "").split())
    if len(s) <= limit:
        return s

    def bare(t):
        t = re.sub(r"\s*\([^()]*\)", "", t)
        return re.sub(r"\s+([,;:.])", r"\1", t).strip()
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z\d])", s, maxsplit=1)[0]      # (the next one may begin with a measurement)
    for t in (bare(s), first, bare(first)):
        if len(t) <= limit:
            return t
    t = bare(first)
    cut = t[:limit - 1]
    clause = max(cut.rfind(", "), cut.rfind("; "), cut.rfind(": "))
    whole = cut.rsplit(" ", 1)[0] if " " in cut else ""      # the whole words within the limit
    words = whole.split(" ") if whole else []
    after = (t[len(whole):].split() or [""])[0]               # the word after them, whole
    number = re.compile(r"[\d/.\"'×-]+")
    while len(words) > 1 and (words[-1].lower() in DANGLING or (number.fullmatch(words[-1]) and number.match(after))):
        after = words.pop()                          # never "for the…", never a measurement cut in two ("135…" of 135 1/2")
    word = len(" ".join(words)) if words else -1
    # at the end of a clause, unless a measurement would be left out that a cut at a word keeps
    at = clause if clause >= limit // 3 and (clause >= word or not re.search(r"\d", cut[clause:word])) else word
    return (cut[:at] if at >= limit // 3 else cut).rstrip(" ,;:.") + "…"


def counts(rows) -> str:
    """'1 CRITICAL, 2 WARNINGS'"""
    c = sum(1 for r in rows if r.get("level") == "CRITICAL")
    w = sum(1 for r in rows if r.get("level") == "WARNING")
    return ", ".join(x for x in ((f"{c} CRITICAL" if c else ""), (f"{w} WARNING{'' if w == 1 else 'S'}" if w else "")) if x)


def program_job(name: str) -> str:
    """The job as the program's name says it, for a program with no sure Moraware job: the slab number in front and
    the program's number left out ('1234567 Jane Roe Kitchen_2' -> 'Jane Roe Kitchen'; '… Kitchen_4_Unit C' -> '…
    Kitchen Unit C')."""
    s = re.sub(r"^\d{5,}\s+", "", str(name or "").strip())
    s = re.sub(r"_\d{1,3}(?=_|$)", "", s).replace("_", " ")
    return " ".join(s.split()) or str(name or "")


def people() -> tuple:
    """How the deployment names the templater and the CNC programmer."""
    return (os.environ.get("TEMPLATER_NAME", "").strip() or "the templater", os.environ.get("CNC_PROGRAMMER_NAME", "").strip() or "the CNC programmer")


def first_name(text) -> str:
    words = re.findall(r"[^\W\d_][\w'’-]*", str(text or ""))
    return words[0][:20] if words else ""


def managers(data: dict, crm: dict | None = None) -> str:
    """Whose job it is (Task 71): the first name of the salesperson of each sure Moraware job, for the first line; ""
    with no sure job (one found by the house number alone is none, Task 73), or when Moraware names nobody."""
    found = [j.get("crm") or {} for j in data.get("jobs") or []]
    if not any(c.get("status") == "match" for c in found):
        found = [crm] if isinstance(crm, dict) else []
    names = [first_name(c.get("salesperson")) for c in found if c.get("status") == "match" and c.get("strength") not in ("weak", "number")]
    return ", ".join(list(dict.fromkeys(n for n in names if n))[:JOBS])


def _and(items: list) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def had(data: dict, other: dict | None = None) -> str:
    """The line that says what the check had (Task 71). other: for a program that is not the shop's job, dict(drawn_by:
    whose drawings its pieces were found in, "" for one not known): then the line also says what could not be checked, and only what is
    true for that program (Task 74): "No template: sizes and sink fit not checked"; "Checked with Robin's template; sink fit not
    checked"."""
    templater, programmer = people()
    linked = {t.get("template") for p in (data.get("pieces") or []) + (data.get("others") or []) for t in [p.get("template")] if isinstance(t, dict)}
    if other is None:
        if not linked:
            return f"No template of {templater}'s fits: checked from {programmer}'s program"
        return f"Checked with {templater}'s template" + ("s" if len(linked) > 1 else "") + ("; every check ran" if data.get("not_checked") == [] else "")
    src = [("a drawing from Moraware" if d == "Moraware" else f"{d}'s template" if d else "another manager's template") for d in other.get("drawn_by") or []]
    left = [str(x["what"]) for x in data.get("not_checked") or [] if isinstance(x, dict) and x.get("what")]
    left.sort(key=lambda w: next((k for k, x in enumerate(("sizes", "corners")) if w.startswith(x)), 2))
    if any(w.startswith("the pieces") for w in left):
        return f"No layout: {_and(left)} not checked"
    first = f"Checked with {_and(src)}" if src else "No template"
    if left:
        return f"{first}{';' if src else ':'} {_and(left)} not checked"
    return first if src else f"{first}: checked from {programmer}'s program"


def missing(data: dict) -> str | None:
    """The line that says what the check could not check, and why (cnc/known.py: not_checked); None when nothing was left
    out, or when the result is from before the check said it."""
    rows = [x for x in data.get("not_checked") or [] if isinstance(x, dict) and x.get("what")]
    return "Not checked: " + "; ".join(f"{x['what']} ({x.get('why')})" for x in rows) if rows else None


def jobs(data: dict, name: str, crm: dict | None = None) -> tuple:
    """(the job's name for the first line, the Moraware lines). The job of the templater's email in Moraware, as the
    template check matched it (Task 67) and the job block of the check carries it (`jobs[].crm`): its name and its link
    when the match is sure; "job not sure", with no link, when it is not; "no job found" when there is none. Two jobs at
    most; with no sure one, the job is the program's own name. crm (Task 70): the service's own lookup of a program whose
    job block has no match (`inbox.program_crm`): a sure job, its name and link; the one job with the program's house number
    (`strength` "number", Task 73), its link and how it was found, under the program's own name; anything else, "job not sure"."""
    seen, sure, lines = set(), [], []
    found = [j.get("crm") or {} for j in data.get("jobs") or []]
    if not any(c.get("status") == "match" for c in found) and isinstance(crm, dict):
        found = [crm if crm.get("status") == "match" else dict(status="match", strength="weak")]
    for c in found:
        if c.get("status") != "match":
            continue
        key = c.get("job_id") or c.get("url") or c.get("name")
        if key in seen:
            continue
        seen.add(key)
        url = str(c.get("url") or "")
        link = url if re.fullmatch(r"https://\S+", url) else safe(str(c.get("name") or "").replace("_", " "))
        if c.get("strength") == "weak":
            line = "Moraware: job not sure"
        elif c.get("strength") == "number":
            line = f"Moraware: {link} (by the house number)"
        else:
            sure.append(c)
            line = f"Moraware: {link}"
        if line not in lines:
            lines.append(line)
    if not lines:
        lines = ["Moraware: no job found"]
    names = [str(c.get("name") or "").replace("_", " ") for c in sure if c.get("name")]
    job = " + ".join(dict.fromkeys(" ".join(n.split()) for n in names[:JOBS])) if names else program_job(name)
    return job, lines[:JOBS]


def gone(fixed: list, word: str = "Fixed") -> str | None:
    """What a program that was saved again no longer has (Task 73), on one line: 'Fixed: Blade slot (was step 6); Open line (12
    places)'. None when nothing is gone."""
    by = {}
    for r in sorted(fixed or [], key=lambda r: 0 if r.get("level") == "CRITICAL" else 1):
        by.setdefault(str(r.get("topic") or r.get("rule") or ""), []).append(r)
    if not by:
        return None
    says = [t + (f" ({len(rs)} places)" if len(rs) > 1 else f" (was step {rs[0]['step']})" if rs[0].get("step") else "") for t, rs in by.items()]
    return f"{word}: " + "; ".join(says[:GONE]) + (f"; {len(says) - GONE} more" if len(says) > GONE else "")


def _since(r: dict, rows: list, new: list) -> str:
    """The word on a line of a program that was saved again: "new", "still there", or for a line of several places how many of them are
    new."""
    fresh = {id(x) for x in new}
    mine = [x for x in rows if (x.get("rule"), x.get("topic"), x.get("level")) == (r.get("rule"), r.get("topic"), r.get("level"))] if r.get("places") else [r]
    n = sum(1 for x in mine if id(x) in fresh)
    return "new" if n == len(mine) else "still there" if n == 0 else f"{n} new"


# ---------------------------------------------------------------------------------------------------------------------
# the message
# ---------------------------------------------------------------------------------------------------------------------
def _numbered(shots: list) -> list:
    """The close-ups of a message as the outbox keeps them: "1/3 " before each caption."""
    return [dict({k: v for k, v in m.items() if k != "words"}, caption=f"{n}/{len(shots)} {m['words']}") for n, m in enumerate(shots, 1)]


def _close_ups(media: list, lines: int) -> list:
    """The close-ups of the first `lines` lines of the text, CLOSEUPS at most, in the text's order: with more, the first picture of each
    line before the second of any."""
    shots = [m for m in media if m.get("role") == "close-up" and m["line"] < lines]
    nth, order = {}, []
    for m in shots:
        nth[m["line"]] = nth.get(m["line"], 0) + 1
        order.append((nth[m["line"]], m["line"]))
    keep = sorted(range(len(shots)), key=lambda k: order[k])[:CLOSEUPS]
    return [shots[k] for k in sorted(keep, key=lambda k: (shots[k]["line"], order[k][0]))]


def spec(name: str, data: dict, post: tuple, late: str | None, files: list, crm: dict | None = None, other: dict | None = None,
         again: str | None = None, saved: str | None = None, fixed_as: str = "Fixed", test: bool = False) -> dict | None:
    """The parts of the WhatsApp message about one program, when the outbox gets it: None when WhatsApp gets none.
    post: what_to_post's answer (its first item the kind, its second the CRITICAL and WARNING rows of now); late: the
    words of when a program that came late was saved ("" when nothing says); files: the message's files (the sheet,
    kind "picture"; the close-ups, kind "photo", with their finding's `id` and, when drawn, `hd`); crm: the service's own
    Moraware lookup of the program (Task 70), when its job block names no job; other (Task 71): what a program that is
    not the shop's job was checked with (`had`); again: in place of "saved again", for a program looked at once more; saved, fixed_as
    (Task 73): the second line of one that was saved again (inbox.saved_line), and the word before what is gone; test: for the test
    round, which shows a clean program's message too."""
    from service.inbox import bare_title, gathered, pause_line, what_line
    kind = post[0]
    if kind not in KINDS and not (kind == "clean" and test):
        return None
    rows = sorted((r for r in post[1] if r.get("level") in EMOJI), key=lambda r: 0 if r["level"] == "CRITICAL" else 1)
    job, links = jobs(data, name, crm)
    whose = managers(data, crm)
    whose = f" ({safe(whose)})" if whose else ""
    said = counts(rows) or "no CRITICAL or WARNING"
    tail = []
    if kind == "clean now":
        first = f"{CLEAN} *{safe(job)}*{whose}: clean now"
        tail = ["No CRITICAL or WARNING left in the cuts."]
    else:
        first = f"{EMOJI[rows[0]['level']] if rows else CLEAN} *{safe(job)}*{whose}: {said}"
        if again and kind == "again":
            first += f" · {again}"
        elif saved:                                  # its second line says that it was saved again
            first += " · the same problems as before" if kind == "same" else ""
        else:
            first += {"again": " · saved again", "same": " · saved again, nothing changed"}.get(kind, "")
        if late is not None:
            first += " · came late" + (f" (saved {safe(late)})" if late else "")
    lines = gathered(rows)                           # more than three WARNINGs of one rule are one line (Task 73)
    shown = lines[:LINES]
    told = {}                                        # the word on each line of a program that was saved again
    if kind == "again" and len(post) > 4 and (post[2] or post[4] or saved):
        told = {id(r): _since(r, rows, post[4]) for r in shown}
    above = [safe(saved)] if saved else []
    what, pause = what_line(data), pause_line(data)
    below = [f"*What this is*: {safe(brief(what, WHAT))}"] if what else []
    lost = gone(post[2], fixed_as) if kind == "again" and len(post) > 2 else None
    below += [f"{CLEAN} {safe(lost)}"] if lost else []
    operator = [f"*For the operator*: {safe(brief(pause, PAUSE))}"] if pause else []
    media = []
    sheet = next((f for f in files if f.get("kind") == "picture"), None) if kind != "clean now" else None
    fmt = picture_format()
    if sheet:
        media.append(dict(role="sheet", sha256=sheet["sha256"], name=sheet.get("name") or "sheet.png", caption=f"{safe(job)}{whose}: {said}",
                          format=fmt, **{"as": "image"}))
        if sheet_file():
            media.append(dict(role="sheet file", sha256=sheet["sha256"], name=sheet.get("name") or "sheet.png", caption="", format="png",
                              **{"as": "document"}))
    by_id = {r.get("id"): (k, r) for k, r in enumerate(shown) if r.get("id")}
    for f in files if kind != "clean now" else []:
        if f.get("kind") != "photo" or f.get("id") not in by_id:
            continue
        k, r = by_id[f["id"]]
        part = f" ({f['part']} of {f['of']})" if f.get("part") and f.get("of") else ""
        media.append(dict(role="close-up", sha256=f.get("hd") or f["sha256"], name=f.get("name") or f"close-up {k + 1}.png", line=k,
                          words=f"{EMOJI[r['level']]} *{safe(r.get('topic') or r.get('rule'))}*{part}: {safe(brief(bare_title(r), CAPTION))}",
                          format=fmt, **{"as": "image"}))
    return dict(head=[first] + above + links + [f"Program: {safe(name)}"] + below,
                rows=[(r["level"], r.get("topic") or r.get("rule") or "", bare_title(r), told.get(id(r)) or "") for r in shown],
                more=len(lines) - len(shown), tail=tail, notes=operator + [safe(x) for x in (had(data, other), missing(data) if other is None else None) if x],
                own=sum(len(x) + 1 for x in above + below), media=media)


def message(sp: dict, ask: tuple | None = None, test: bool = False) -> tuple:
    """(the text, its pictures): the sheet, then the close-ups of the lines the text has room for (Task 73). `ask`: as in `text`."""
    out, lines = _written(sp, ask, test)
    media = [m for m in sp.get("media") or [] if m.get("role") != "close-up"]
    return out, media + [{k: v for k, v in m.items() if k != "line"} for m in _numbered(_close_ups(sp.get("media") or [], lines))]


def text(sp: dict, ask: tuple | None = None, test: bool = False) -> str:
    """The message's text within MAX characters. ask: (the words before the question, the question), the
    orchestrator's, when it has one ("Ask the CNC programmer:", "…"). What gives way, in this order: each finding's
    sentence (whole while it fits, down to 80 characters), the question's length, the last lines down to three ("+N more
    on the picture": a line too short to say anything helps no one), the question, then shorter lines still. What room is left
    then goes to the sentences that were cut, the first line's first. The two lines
    of Task 71 (`notes`) and those of Task 73 (`own`: what changed, what the pieces are to each other, what is fixed; the
    pause) have their own room, so that they take nothing from the findings."""
    return _written(sp, ask, test)[0]


def _written(sp: dict, ask: tuple | None, test: bool) -> tuple:
    """(the text, how many lines of findings it shows)."""
    head = [("[TEST] " if test else "") + sp["head"][0]] + list(sp["head"][1:])
    rows, notes = list(sp.get("rows") or []), list(sp.get("notes") or [])
    room = MAX + int(sp.get("own") or 0) + sum(len(x) + 1 for x in notes)

    def build(limits, n, q):
        lines = [f"{k}. {EMOJI.get(lv, '•')} *{safe(topic)}*{f' ({told[0]})' if told and told[0] else ''}: {safe(brief(title, limits[k - 1]))}"
                 for k, (lv, topic, title, *told) in enumerate(rows[:n], 1)]
        more = int(sp.get("more") or 0) + len(rows) - n
        if more:
            lines.append(f"+{more} more on the picture")
        extra = [f"*{safe(ask[0])}* “{safe(q)}”"] if q else []
        return "\n".join(head + lines + list(sp.get("tail") or []) + notes + extra)
    n = len(rows)
    whole, short = (ask[1], brief(ask[1], 140)) if ask else (None, None)
    fewer, wide = range(n - 1, 2, -1), (MAX, 160, 130, 110, 95, 80)
    tries = [(lim, n, whole) for lim in wide]                                   # whole sentences when they fit
    tries += [(lim, k, short) for k in [n, *fewer] for lim in (95, 80)] if ask else [(lim, k, None) for k in fewer for lim in (95, 80)]
    if ask:
        tries += [(lim, k, None) for k in [n, *fewer] for lim in (95, 80)]
    tries += [(lim, n, None) for lim in (70, 60, 50)] + [(50, k, None) for k in range(n - 1, 0, -1)]
    for lim, k, q in tries:
        limits = [lim] * k
        out = build(limits, k, q)
        if len(out) > room:
            continue
        for i in range(k):                           # the room that is left, for the sentences that were cut, the first line's first
            for more in (x for x in wide if x > lim and brief(rows[i][2], lim).endswith("…")):
                longer = build([*limits[:i], more, *limits[i + 1:]], k, q)
                if len(longer) <= room:
                    limits[i], out = more, longer
                    break
        return out, k
    out = build([50], min(n, 1), None)               # names of a length no job has: whole lines, then a cut
    while len(out) > room and "\n" in out:
        out = out.rsplit("\n", 1)[0]
    return (out if len(out) <= room else out[:room - 1] + "…"), min(n, 1)


# ---------------------------------------------------------------------------------------------------------------------
# what is sent
# ---------------------------------------------------------------------------------------------------------------------
def png_size(data: bytes) -> tuple:
    """(width, height) from a PNG's header, without opening it; (None, None) for anything else."""
    if data[:8] != PNG_SIGNATURE or data[12:16] != b"IHDR":
        return None, None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def image(data: bytes, fmt: str = "png") -> tuple:
    """(bytes, mime type, file extension) of a picture as WhatsApp gets it: the PNG as drawn, unless its long side is
    over SIDE (then smaller, its shape kept); `jpeg`: JPEG at quality 95 with no chroma subsampling. Bytes that are no
    picture go as they are."""
    w, h = png_size(data)
    if fmt != "jpeg" and (w is None or max(w, h) <= SIDE):
        return data, "image/png", ".png"
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            pic = im
            if max(im.size) > SIDE:
                k = SIDE / max(im.size)
                pic = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
            out = io.BytesIO()
            if fmt == "jpeg":
                pic.convert("RGB").save(out, "JPEG", quality=95, subsampling=0, optimize=True)
                return out.getvalue(), "image/jpeg", ".jpg"
            pic.save(out, "PNG")
            return out.getvalue(), "image/png", ".png"
    except Exception:                                # not a picture Pillow reads: as it is
        return data, "image/png", ".png"


def payload(store, part: str, msg: dict) -> dict:
    """The body for the automation's WhatsApp webhook: the text, then each picture in its order, as base64; `from`:
    how many of the posts (the text first) went in an earlier try, so a try again begins at the first that did not."""
    wa = msg["whatsapp"]
    media = []
    for m in wa.get("media") or []:
        data = store.file(m["sha256"], part)
        if data is None:
            raise LookupError("a picture of the message is not in the job record")
        if m.get("as") == "document":
            body, mime, ext = data, "image/png", os.path.splitext(m["name"])[1] or ".png"
        else:
            body, mime, ext = image(data, m.get("format") or "png")
        caption = ("[TEST] " if msg.get("test") and m.get("role") == "sheet" else "") + (m.get("caption") or "")
        media.append({"name": os.path.splitext(m["name"])[0] + ext, "caption": caption, "as": m.get("as") or "image", "mimetype": mime,
                      "content_base64": base64.b64encode(body).decode("ascii")})
    return {"id": msg["id"], "kind": msg.get("kind"), "test": bool(msg.get("test")), "text": wa["text"], "media": media,
            "from": int(wa.get("posted") or 0), "total": 1 + len(media)}
