"""What the templater writes in a template's thread after its drawings (Task 86; the shop, 2026-12-26: the agent does not answer when he sends a sink's lip
or says that it sits on a base, but it goes on reading what he writes, and passes it on to the CNC check).

POST /templates/note (service/app.py: take_note) brings one message of his and all he wrote in the thread. This module finds the thread's templates in the
job record and says what changes in them. That is, and nothing else:

    said            [{at, text}]: his own words in the thread, message by message, the first one first, 2,000 characters of each at the most. The words a
                    drawing came with are kept by /check-json in the same way (service/store.py). The CNC check's agent reads them with the template
                    (service/orchestrator.py).
    facts           the three of them that his words can say: the lip of a sink and how it is held, at its cabinet's box, and what goes on the wall. The
                    CNC check counts with them when it checks a program (cnc/template_checks.py: A1).
    findings        with their counts: those of the reading with all his words, once his words change them. A question that he has answered is no
                    longer open.
    words_by, words_at      which version of the checker read his words, and when. The rest of the facts are still the reading in `by`.

The pieces, the index, the areas and state/templates.json stay as they are: so no program that was skipped is looked at again, and none that was posted
is posted once more. The same message twice changes nothing. Nothing here logs his words, a name or a file.
"""
from __future__ import annotations

import copy
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor

from cnc.words import inch

MESSAGE = "\f"            # between two messages of one thread, as the checker reads them (checker/template_check.py: MESSAGE)
SAID_MAX = 2000           # characters of one message in the job record
TEXT_MAX = 5 * SAID_MAX   # ... and of all that a drawing came with
CHAT_MAX = 300            # ... and in the chat
READERS = 8               # template records read at the same time
IN_HIS_EMAIL = "lip in the email"                                        # the checker's words for a lip and for a wall that his own words give
THE_WALL = re.compile(r'the email says "(.+)"', re.S)
HELD = {"base": ("on its base", "the sink sits on its base"), "anchors": ("on anchors", "the sink hangs on anchors"),
        "farmhouse": ("a farmhouse sink", "a farmhouse sink")}           # behind the lip, and alone
WALL = {"stone": "a stone splash on the wall", "tile": "tile on the wall"}
NOTHING = dict(boxes={}, wall=None)


# ---------------------------------------------------------------------------------------------------------------------
# his words, as the record keeps them
# ---------------------------------------------------------------------------------------------------------------------
def plain(text) -> str:
    lines = [ln.rstrip() for ln in str(text or "").splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def cut(text) -> str:
    """One message as the record keeps it."""
    return plain(text)[:SAID_MAX].rstrip()


def _find(text: str, words: str) -> int | None:
    """The line of `text` where the lines of `words` begin, all of them together; None. "Sink lip 1" does not stand in "Sink lip 1 1/8"."""
    a, b = text.split("\n"), words.split("\n")
    return next((i for i in range(len(a) - len(b) + 1) if a[i:i + len(b)] == b), None)


def _without(text: str, messages: list) -> str:
    """The text with these messages taken out of it."""
    for words in messages:
        i, lines = _find(text, words), text.split("\n")
        if i is not None:
            text = plain("\n".join(lines[:i] + lines[i + len(words.split("\n")):]))
        elif cut(text) == words:                                        # a long one, cut short in the record
            text = text[len(words):].strip()
    return text


def _kept(said) -> list:
    return [dict(e) for e in said or [] if isinstance(e, dict) and e.get("text") and e.get("at")]


def with_text(said, text, at: str) -> list:
    """The record's words with those that a drawing came with. The automation sends all he wrote in the thread as one text, the newest at its end: only
    what is not kept yet is added, a text over SAID_MAX in pieces of whole paragraphs."""
    kept = _kept(said)
    rest = _without(plain(plain(text)[-TEXT_MAX:]), [e["text"] for e in kept])
    while rest:
        piece = cut(rest)
        if piece != rest and "\n\n" in piece:
            piece = piece[:piece.rindex("\n\n")].rstrip()
        kept.append(dict(at=at, text=piece))
        rest = rest[len(piece):].strip()
    return kept


def with_message(said, words, new, at: str, first: str | None, now: str) -> tuple:
    """(the record's words with this message, its own entry among them). words: all he wrote in the thread, MESSAGE between two, the first email's words
    first, empty or not. new: this message; at: its time; first: when the drawing came. What the record has not got of the rest is kept as well: what he
    wrote before this message as no later than it, what came after it with the time now, until its own turn. The entry is None when the
    record has this message in a longer text, and the thread could not be read to take that apart."""
    new, out = cut(new), []
    thread = [cut(t) for t in str(words or "").split(MESSAGE)]
    for e in _kept(said):                                                # the text of a check: all he had written by then
        parts = [t for t in thread if t and _find(e["text"], t) is not None]
        out += [dict(at=e["at"], text=t) for t in parts] if len(parts) > 1 and not _without(e["text"], parts) else [e]
    k = max((i for i, t in enumerate(thread) if t == new), default=len(thread))
    mine = next((e for e in out if e["text"] == new and e["at"] >= at), None)
    if mine is None and any(e["at"] >= at and _find(e["text"], new) is not None for e in out):
        return out, None
    for i, t in enumerate(thread):
        if not t or i == k:
            continue
        e = next((e for e in out if e is not mine and _find(e["text"], t) is not None), None)
        if e is None:
            out.append(dict(at=now if i > k else min(first or at, at) if i == 0 else at, text=t))
        elif i < k:
            e["at"] = min(e["at"], at)                                   # kept with the time of its check, some minutes after it came
    own = dict(at=at, text=new)
    out = [own if e is mine else e for e in out] + ([own] if mine is None else [])       # in its place: two of one second keep their order
    return sorted(out, key=lambda e: e["at"]), own


def as_read(said: list, words, leave_out: dict | None = None) -> str:
    """The record's words as the checker reads them, MESSAGE on a line of its own between two: a message that the record cuts short in full, where
    `words` has it."""
    full = {cut(t): plain(t) for t in str(words or "").split(MESSAGE)}
    return f"\n{MESSAGE}\n".join(full.get(e["text"], e["text"]) for e in said if e is not leave_out)


# ---------------------------------------------------------------------------------------------------------------------
# the thread's templates
# ---------------------------------------------------------------------------------------------------------------------
def _mails(rec: dict, thread: str) -> list:
    return [e for e in rec.get("emails") or [] if isinstance(e, dict) and e.get("thread_id") == thread]


def of_thread(store, thread: str) -> list:
    """The records of his drawings that came in this thread, the oldest first. The index does not know the threads, so every record is read."""
    paths = [p for p in store.b.names("templates/") if p.endswith(".json")]
    with ThreadPoolExecutor(max_workers=READERS, thread_name_prefix="note") as pool:
        recs = [r for r in pool.map(store.get, paths) if r and isinstance(r.get("facts"), dict) and not r.get("drawn_by")]
    return sorted((r for r in recs if _mails(r, thread)), key=lambda r: (str(r.get("received") or ""), str(r.get("stored") or ""), r["sha256"]))


def subject(rec: dict, thread: str) -> str:
    return next((str(e["subject"]) for e in _mails(rec, thread) if e.get("subject")), "")


def beside(rec: dict, recs: list, thread: str) -> list:
    """The other drawings of its email, as at its first check: one that he corrected and sent again in the thread is not beside the old one."""
    mails = {e.get("message_id") for e in _mails(rec, thread)}
    return [r for r in recs if r["sha256"] != rec["sha256"] and mails & {e.get("message_id") for e in _mails(r, thread)}]


# ---------------------------------------------------------------------------------------------------------------------
# what his words say
# ---------------------------------------------------------------------------------------------------------------------
def _boxes(facts: dict) -> list:
    return [b for p in facts.get("pieces") or [] for b in p.get("sink_boxes") or []]


def _box(b: dict) -> str:
    return json.dumps(b.get("lines"))                                    # a box is told by its lines, which every version of the checker reads alike


def by_words(facts: dict, words: str) -> dict:
    """What the facts of a reading have from these words of his, not from the drawing and not from Moraware:
    {"boxes": {the box: {lip, lip_how, lip_known, held, held_how}}, "wall": {behind, how} or None}."""
    from checker.template_check import lip_statements                    # words only: the drawings are read in a process of their own
    lines, sizes = {ln.strip() for ln in words.splitlines()}, {round(x, 4) for s in lip_statements(words) for x in s["sizes"]}
    out, wall = {}, facts.get("wall") or {}
    for b in _boxes(facts):
        got = {}
        if b.get("lip") is not None and b.get("lip_how") == IN_HIS_EMAIL and round(b["lip"], 4) in sizes:
            got.update(lip=b["lip"], lip_how=b["lip_how"], lip_known=True)
        if b.get("held") and str(b.get("held_how"))[1:-1] in lines:
            got.update(held=b["held"], held_how=b["held_how"])
        if got:
            out[_box(b)] = got
    said = THE_WALL.fullmatch(str(wall.get("how") or ""))
    return dict(boxes=out, wall=dict(wall) if wall.get("behind") and said and said.group(1) in " ".join(words.split()) else None)


def changed(rec: dict, said: list, by: str, now: str, got: dict | None = None, read: dict | None = None, before: dict | None = None) -> dict:
    """The record with his words. got: what they say (by_words) in `read`, the reading with all of them (service/store.py: reading); without it the words
    alone are kept. before: the reading without this message, for a record that another version of the checker made; None: the record's own findings
    are that."""
    rec = dict(copy.deepcopy(rec), said=said)
    if read is None:
        return rec
    facts = copy.deepcopy(rec["facts"])
    for b in _boxes(facts):
        b.update(got["boxes"].get(_box(b)) or {})
    if got["wall"]:
        facts["wall"] = dict(got["wall"])
    new = {k: read[k] for k in ("findings", "counts")}
    by_him = facts != rec["facts"] or any((before or rec).get(k) != v for k, v in new.items())
    if by_him and any(rec.get(k) != v for k, v in dict(new, facts=facts).items()):
        rec.update(new, facts=facts, words_by=by, words_at=now)
    return rec


# ---------------------------------------------------------------------------------------------------------------------
# the line for the chat
# ---------------------------------------------------------------------------------------------------------------------
def _sink(got: dict) -> str:
    lip, held = got.get("lip"), HELD.get(got.get("held"))
    if lip is None:
        return held[1] if held else ""
    return (f"sink lip {inch(lip)}" if lip else "no sink lip") + (f", {held[0]}" if held else "")


def in_words(rows: list) -> str:
    """What this message says of the thread's sinks: 'sink lip 1 1/8", on its base'; with the areas when it is not the same for all of them:
    'kitchen: sink lip 1"; bar: sink lip 3/4", on its base'. "" when it says nothing of them. rows: (the area, the record's facts, by_words of this
    message) for each drawing."""
    sinks, walls = {}, []
    for area, facts, got in rows:
        boxes = [b for b in _boxes(facts) if not b.get("cooktop")]
        sinks.setdefault(area or "the drawing", []).extend(_sink(got["boxes"].get(_box(b)) or {}) for b in boxes)
        if got["wall"] and (boxes or any(p.get("cutouts") for p in facts.get("pieces") or [])):
            walls.append(WALL.get(got["wall"]["behind"], ""))
    every = {s for said in sinks.values() for s in said}
    out = list(every) if len(every) == 1 else [f"{area}: " + " and ".join(dict.fromkeys(s for s in said if s)) for area, said in sinks.items() if any(said)]
    return "; ".join(w for w in dict.fromkeys(out + walls) if w)


def chat_line(who: str, job: str, new: str, read: str) -> str:
    """'<his name> wrote again · <job>: "<his words>"', and under it what was read of them: Telegram's HTML."""
    words = " ".join(new.split())
    words = words if len(words) <= CHAT_MAX else words[:CHAT_MAX - 1].rstrip() + "…"
    said = f"Read: {read}. The CNC check counts with it." if read else "Kept for the CNC check."
    return html.escape(f'{who[:1].upper()}{who[1:]} wrote again · {job}: "{words}"\n{said}', quote=False)
