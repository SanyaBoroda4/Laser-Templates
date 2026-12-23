"""The email to the templater: a short checklist per drawing, then the drawings themselves, inside it.

The shop (2026-12-10): "We need very short beatiful note that will look like table maybe with minimalistic format and like
checklitsts. If need some remark then a note next to to it." And: "Also I want agent to send email not at attachment picture
but full size picture in the email so it is visible without clicking for attached pic".

build() makes the note from the checker's result at the final levels (after the AI review): one section per drawing, its
rows in the order of ROWS (checker/email_rows.py, which the email pictures' panel shares). A ✓ row comes from the checker's checklist and shows the values; a problem row comes from a
finding's own short form (Finding.email), grouped when the same thing is on several tops, with its F numbers. The marks:
✓ green, ! amber (a warning, or an overhang off its standard), ✕ red (critical), ? blue (a question). Other notes and
information get no row. Up to three of the review's questions for the templater follow the last drawing's rows. Then
"Drawings": every picture, in drawing order, each under a small grey caption ('Kitchen 1/3 · 110 5/16" top · F2, F5'). When a
sink's lip is asked, one blue row right under the summary says so for the whole email (Task 75, email_rows.lip_row). The
shop (2026-12-10): "Check list is a separate photo but template notes is a separate photo". Since Task 60 (2026-12-16) a
close-up of each CRITICAL and WARNING follows its group's picture ('A · Kitchen 1/3 · close-up of A2'), ten at most, and a
line says how many more there are; one whose finding the AI review lowered below a WARNING is left out. The list and the
pictures say the same (Task 75): a label in the list is on a picture, and app.py draws the pictures again without a finding
the review lowered.

message() wraps it into the complete MIME message for the Gmail API (multipart/related: the text and the HTML as
alternatives, and one inline picture per group of tops), because n8n's Gmail node cannot put a picture inside the body.
The addresses come with the request; nothing here logs them. Live it goes to the templater with the team in copy (`cc`), as a
reply in his thread; in a test to one address, with no copy, and its last line says who would get it live. The header
X-Template-Check, with the message id of the email it answers, tells the automation that an email is this check's own.
"""
from __future__ import annotations

import base64
import html
import io
import os
import re
import unicodedata
from email import policy
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

from checker.email_rows import BOTH, LEVEL_MARK, ROWS, drawing_rows, final_level, heading, lip_row, refs_text  # noqa: F401 (shared)

MAX_QUESTIONS = 3
RAW_MAX = 5 * 1024 * 1024                        # the whole message as the Gmail API takes it (base64url)
ADDRESS = re.compile(r"[^\s@<>,;:\"()\\]+@[^\s@<>,;:\"()\\]+\.[^\s@<>,;:\"()\\]+")
MESSAGE_ID = re.compile(r"<[^<>\s]+>")
MAX_CC = 20                                      # addresses in copy, at most (Task 75)
SENDER_NAME = re.compile(r"[^\W\d_](?:[^\W\d_]|[ .()-]){0,59}")            # letters, spaces, dots, hyphens and parentheses only
OUR_HEADER, OUR_ID = "X-Template-Check", re.compile(r"[A-Za-z0-9_.@<>+=-]{1,200}")     # with the id of the email it answers
AI_LINE = "This is an analysis by AI, not by a person. Reply if something looks off."   # the shop: say so from the first line
FOOTER = ("F1, F2… are the labels on each drawing.",)                       # findings with no label (no pictures drawn)
FOOTER_LABELS = ("A1, B2…: the letter is the picture below, the number the mark on it.",)   # Task 27

FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MARK = {"ok": ("✓", "#1a7f37", None), "warn": ("!", "#9a6700", "#fff8c5"),
        "crit": ("✕", "#cf222e", "#ffebe9"), "ask": ("?", "#0969da", "#ddf4ff")}
LINE = "border-bottom:1px solid #eaeef2;"


# ----------------------------------------------------------------------------
# HTML and text
# ----------------------------------------------------------------------------
def _html(text: str) -> str:
    """Escaped, with **x** bold in the dark text colour (a note is grey)."""
    return re.sub(r"\*\*(.+?)\*\*", r'<b style="color:#1f2328;">\1</b>', html.escape(text, quote=False))


def _plain(text: str) -> str:
    return text.replace("**", "")


def _row_html(r: dict) -> str:
    sym, col, bg = MARK[r["mark"]]
    back = f"background:{bg};" if bg else ""
    pad = "padding:8px 0 8px 6px;" if bg else "padding:8px 0;"
    icon = f'<td width="22" valign="top" style="{pad}{LINE}{back}color:{col};font-weight:700;">{sym}</td>'
    refs = f' <span style="color:#6e7781;font-weight:400;">{html.escape(r["refs"])}</span>' if r["refs"] else ""
    if r["mark"] == "ok":                        # one line: the item on the left, its value on the right
        return (f'<tr>{icon}<td valign="top" style="padding:8px 8px 8px 0;{LINE}">{html.escape(r["row"])}</td>'
                f'<td valign="top" align="right" style="padding:8px 0;{LINE}color:#57606a;{"white-space:nowrap;" if len(r["value"]) <= 32 else ""}">'
                f'{_html(r["value"])}</td></tr>')
    return (f'<tr>{icon}<td colspan="2" valign="top" style="padding:8px 6px 8px 0;{LINE}{back}">'
            f'<span style="font-weight:600;">{html.escape(r["row"])}</span>{refs}'
            f'<div style="color:#57606a;padding-top:2px;">{_html(r["note"])}</div></td></tr>')


def _section_html(name: str) -> str:
    return (f'<tr><td colspan="3" style="padding:18px 0 6px;font-size:11px;font-weight:700;letter-spacing:.08em;'
            f'text-transform:uppercase;color:#57606a;border-bottom:1px solid #d0d7de;">{html.escape(name)}</td></tr>')


def _table(rows: str, width: int) -> str:
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:{width}px;'
            f'font-family:{FONT};font-size:14px;line-height:1.4;color:#1f2328;">{rows}</table>')


def caption(name: str, k: int, n: int, pic: dict) -> str:
    """The small grey line over a picture: 'A · Kitchen 1/3 · 110 5/16" top · A1, A2' (its letter first, Task 27), and
    for the close-up of a group's sinks after its picture 'A · Kitchen 1/3 · sink close-up · A3'. A picture turned to lie
    across says so: the notes' left, right, top and bottom are the drawing's. With no letter (no labels): its F numbers."""
    parts = ([pic["letter"]] if pic.get("letter") else []) + [name + (f" {k}/{n}" if n > 1 else "")]
    if pic.get("closeup"):                           # 'sink close-up', 'sink close-up 2/2', 'cooktop close-up'
        parts.append(pic["closeup"] if isinstance(pic["closeup"], str) else "sink close-up")
    elif pic.get("pieces"):
        parts.append(", ".join(pic["pieces"]))
    if pic.get("letter") and pic.get("labels"):
        parts.append(refs_text(pic["labels"]))
    elif not pic.get("letter") and pic.get("findings"):
        parts.append(refs_text([f"F{x}" for x in pic["findings"]]))
    if pic.get("turned"):
        parts.append("turned sideways")
    return " · ".join(parts)


def _caption_html(text: str, letter: str | None = None) -> str:
    """The caption over a picture; its letter (Task 27) bold and larger, so the eye finds it scrolling down."""
    if letter and text.startswith(f"{letter} · "):
        body = (f'<b style="font-size:16px;color:#1f2328;">{html.escape(letter)}</b> &middot; '
                + html.escape(text[len(letter) + 3:]))
    else:
        body = html.escape(text)
    return f'<tr><td style="padding:14px 0 4px;font-size:12px;color:#6e7781;">{body}</td></tr>'


def _picture_html(cid: str, alt: str) -> str:
    """A picture at the full width of the message, up to 1000 px, under its caption."""
    return (f'<tr><td style="padding:0 0 2px;"><img src="cid:{html.escape(cid)}" alt="{html.escape(alt)}" width="1000" '
            'style="display:block;width:100%;max-width:1000px;height:auto;border:1px solid #d0d7de;border-radius:4px;"></td></tr>')


def _summary(drawings: int, look: int, asks: int, templater: str | None) -> tuple[str, str]:
    """The line under the title, as text and as HTML."""
    parts = [(f"{drawings} drawing{'s' if drawings != 1 else ''}", None)]
    if look:
        parts.append((f"{look} to look at", MARK["warn"][1]))
    if asks:
        parts.append((f"{asks} question{'s' if asks != 1 else ''}" + (f" for {templater}" if templater else ""), MARK["ask"][1]))
    if not look and not asks:
        parts.append(("All good", MARK["ok"][1]))
    text = "  ·  ".join(t for t, _ in parts)
    marked = " &nbsp;·&nbsp; ".join(html.escape(t) if c is None else f'<span style="color:{c};font-weight:600;">{html.escape(t)}</span>'
                                    for t, c in parts)
    return text, marked


FOCUS_LEVELS = ("CRITICAL", "WARNING")           # the findings with a close-up of their own (Task 60)


def _still_shown(f: dict, pic: dict, notes: dict, i: int) -> bool:
    """A finding's close-up (Task 60) stays only while its finding is a CRITICAL or WARNING after the AI review (the
    picture says its level)."""
    x = next((x for x in f.get("findings") or [] if x.get("id") == f"F{pic['focus']}"), None)
    return x is not None and final_level(x, notes, i) in FOCUS_LEVELS


def more_line(n: int) -> str:
    """Under the pictures when not every CRITICAL and WARNING has its close-up (Task 60: ten at most)."""
    return (f"{n} more {'warning is' if n == 1 else 'warnings are'} marked on the drawings above, without a close-up "
            "(ten close-ups at most).")


def build(subject: str | None, files: list[dict], review: dict | None = None, pictures: dict[int, list[dict]] | None = None,
          templater: str | None = None, test_line: str | None = None, crm: tuple | None = None, top: list[dict] | None = None) -> dict:
    """The note: {subject, title, html, text, counts: {drawings, look, questions}, cids: [...]}. In this order: the top,
    the checklist (every drawing's rows, then the questions), the drawings, the footer.
    files: the checked drawings, in order (D1, D2 ...); pictures: for each drawing number, its email pictures
    ({png, pieces, findings, turned}; a finding's close-up, Task 60, also focus, level and more: one whose finding the
    review lowered below a WARNING is left out); templater: the name for the questions ('for <name>'), or None; test_line: one
    small grey line at the very bottom, only in a test email (Task 26: the AI's calls, review.footer_line; Task 75: a second
    one, who would get it live: a list then); crm: (the Moraware line, its link or None) under the summary (Task 38); top:
    rows of the whole email ({row, mark, refs, value}), after the Moraware line and before the first drawing (Task 50: a box
    the templater left out of the drawing on purpose, service/cutouts.py `top_rows`). The sink lips asked come first of
    them (Task 75, lip_row)."""
    title = re.sub(r"^\s*re:\s*", "", " ".join((subject or "").split()), flags=re.I) or "your templates"
    ok = bool(review and review.get("ok"))
    notes = {n["ref"]: n for n in review["findings"]} if ok else {}
    templater = templater if templater and templater != "the templater" else None
    lips = lip_row(files, notes, templater or "")
    top = ([lips] if lips else []) + list(top or [])
    sections, cids, shots = [], [], []
    look = asks = more = 0
    for i, f in enumerate(files, 1):
        if f.get("ok"):
            rows = drawing_rows(f, i, notes)
        else:
            rows = [dict(row="Drawing", mark="crit", refs="", note="not checked: the file could not be read")]
        look += sum(1 for r in rows if r["mark"] in ("crit", "warn"))
        asks += sum(1 for r in rows if r["mark"] == "ask")
        name, pics = heading(f), (pictures or {}).get(i, [])
        groups = sum(1 for p in pics if not p.get("closeup"))           # a close-up of the sinks takes its group's number
        for k, pic in enumerate(pics, 1):
            more += pic.get("more") or 0
            if pic.get("focus") and not _still_shown(f, pic, notes, i):
                continue                             # Task 60: the review lowered its finding below a warning
            cid = f"d{i}-{k}@template-check"
            cids.append((i, k, cid))
            shots.append((cid, caption(name, pic.get("group") or k, groups, pic), pic.get("letter")))
        sections.append((name, rows))
    questions = [" ".join(str(q).split()) for q in (review["questions"] if ok else [])][:MAX_QUESTIONS]
    if questions:
        asks += len(questions)
        sections.append(("Questions", [dict(row="", mark="ask", refs="", note=q) for q in questions]))
    text_sum, html_sum = _summary(len(files), look, asks, templater)

    head = "".join((
        '<tr><td colspan="3" style="font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#6e7781;">AI template check</td></tr>',
        f'<tr><td colspan="3" style="font-size:20px;font-weight:700;padding:2px 0 4px;">{html.escape(title)}</td></tr>',
        f'<tr><td colspan="3" style="font-size:13px;color:#6e7781;padding-bottom:6px;">{html.escape(AI_LINE)}</td></tr>',
        f'<tr><td colspan="3" style="color:#57606a;padding-bottom:4px;">{html_sum}</td></tr>'))
    said, url = crm if crm else (None, None)
    if said:
        shown = (f'<a href="{html.escape(url, quote=True)}" style="color:#0969da;">{html.escape(said)}</a>' if url
                 else html.escape(said))
        head += f'<tr><td colspan="3" style="font-size:13px;color:#57606a;padding-bottom:4px;">{shown}</td></tr>'
    body = [f"<tr><td>{_table(head, 560)}</td></tr>"]
    text = [f"AI template check — {title}", AI_LINE, text_sum] + ([said + (f" {url}" if url else "")] if said else []) + [""]
    if top:                                          # the whole email's rows, before the first drawing (Tasks 50, 75)
        body.append(f"<tr><td>{_table(''.join(_row_html(r) for r in top), 560)}</td></tr>")
        for r in top:
            sym = MARK[r["mark"]][0]
            text += [f"{sym} {r['row']}: {_plain(r['value'])}"] if r.get("value") else [f"{sym} {r['row']}", f"  {_plain(r['note'])}"]
        text.append("")
    for name, rows in sections:                      # the checklist: every drawing's rows, then the questions
        inner = _section_html(name)
        text.append(name.upper())
        for r in rows:
            if name == "Questions":
                sym, col, bg = MARK["ask"]
                inner += (f'<tr><td width="22" valign="top" style="padding:8px 0 8px 6px;{LINE}background:{bg};color:{col};font-weight:700;">{sym}</td>'
                          f'<td colspan="2" valign="top" style="padding:8px 6px 8px 0;{LINE}background:{bg};">{_html(r["note"])}</td></tr>')
                text.append(f"{sym} {_plain(r['note'])}")
                continue
            inner += _row_html(r)
            text.append(f"{MARK[r['mark']][0]} {r['row']}" + (f" ({r['refs']})" if r["refs"] else "") + f": {_plain(r.get('value') or r['note'])}")
        body.append(f"<tr><td>{_table(inner, 560)}</td></tr>")
        text.append("")
    if shots:                                        # then the drawings, each under its caption
        body.append(f"<tr><td>{_table(_section_html('Drawings'), 560)}</td></tr>")
        text.append("DRAWINGS")
        for cid, cap, letter in shots:
            body += [_caption_html(cap, letter), _picture_html(cid, cap)]
            text.append(f"[{cap}]")
        if more:                                     # Task 60: past FOCUS_MAX close-ups, how many more there are
            line = more_line(more)
            body.append(f'<tr><td style="padding:10px 0 0;font-size:13px;color:#57606a;">{html.escape(line)}</td></tr>')
            text.append(line)
        text.append("")
    lettered = any(letter for _, _, letter in shots) or any(x.get("label") for f in files for x in f.get("findings") or [])
    footer = FOOTER_LABELS if lettered else FOOTER
    foot = "<br>".join(html.escape(x) for x in footer)
    body.append(f'<tr><td style="padding-top:16px;font-size:12px;color:#6e7781;line-height:1.5;">{foot}</td></tr>')
    grey = [test_line] if isinstance(test_line, str) else [x for x in test_line or [] if x]
    for line in grey:                                # a test email only: what the AI's calls took; who would get it live
        body.append(f'<tr><td style="padding-top:10px;font-size:11px;color:#8c959f;line-height:1.4;">{html.escape(line)}</td></tr>')
    page = ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '</head><body style="margin:0;padding:16px 12px;background:#ffffff;">' + _table("".join(body), 1000) + "</body></html>")
    text += list(footer) + grey
    return dict(subject=f"Re: {title}", title=title, html=page, text="\n".join(text) + "\n",
                counts=dict(drawings=len(files), look=look, questions=asks), cids=cids)


# ----------------------------------------------------------------------------
# the whole message, as the Gmail API takes it
# ----------------------------------------------------------------------------
class EmailSettings(ValueError):
    """The request's email settings cannot be used; the note is still returned, without `raw`."""


def _cc(value) -> list[str]:
    """The addresses in copy: a list, each checked like `to`, MAX_CC at most, none twice."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise EmailSettings("email.cc must be a list of addresses")
    if len(value) > MAX_CC:
        raise EmailSettings(f"email.cc has more than {MAX_CC} addresses")
    out = []
    for v in value:
        v = v.strip() if isinstance(v, str) else ""
        if not ADDRESS.fullmatch(v):
            raise EmailSettings("email.cc has something that is not an email address")
        if v.lower() not in (x.lower() for x in out):
            out.append(v)
    return out


def sender(block: dict, address: str) -> str:
    """The `From` header: '<name> <address>' when from_name is a plain name (letters, spaces, dots, hyphens and
    parentheses only), else the bare address."""
    name = " ".join(unicodedata.normalize("NFC", block["from_name"]).split()) if isinstance(block.get("from_name"), str) else ""
    return formataddr((name, address)) if SENDER_NAME.fullmatch(name) else address


def settings(block: dict) -> dict:
    """The request's `email` block, checked: mode test (to test_to, '[TEST]' in the subject, no thread, no copy) or live
    (to the templater, the team in copy, as a reply in their thread). Nothing from it goes into a header without passing
    these checks. A test's `would`: who it would go to live, for its last line, when the caller sends `cc` (Task 75)."""
    if not isinstance(block, dict):
        raise EmailSettings("'email' must be an object")
    mode = str(block.get("mode") or "").strip().lower()
    if mode not in ("test", "live"):
        raise EmailSettings("email.mode must be 'test' or 'live'")
    address = str(block.get("from") or "").strip()
    to = str(block.get("test_to" if mode == "test" else "to") or "").strip()
    for name, v in (("from", address), ("test_to" if mode == "test" else "to", to)):
        if not ADDRESS.fullmatch(v):
            raise EmailSettings(f"email.{name} is not an email address")
    cc = _cc(block.get("cc"))
    out = dict(mode=mode, sender=sender(block, address), to=to, cc=cc if mode == "live" else [], would=None, message_id=None, thread_id=None)
    if mode == "test" and block.get("cc") is not None:
        live = str(block.get("to") or "").strip()
        if not ADDRESS.fullmatch(live):
            raise EmailSettings("email.to is not an email address")
        out["would"] = f"Live, this goes to: {live}; copy: {', '.join(cc) or 'nobody'}"
    if mode == "live":
        mid = str(block.get("message_id_header") or "").strip()
        if not MESSAGE_ID.fullmatch(mid):
            raise EmailSettings("email.message_id_header is not a Message-ID: the reply would not join the thread")
        out.update(message_id=mid, thread_id=str(block.get("thread_id") or "").strip() or None)
    return out


def _jpeg(png: bytes) -> bytes:
    from PIL import Image
    with Image.open(io.BytesIO(png)) as img:
        out = io.BytesIO()
        img.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()


def message(note: dict, pictures: dict[int, list[dict]], mail: dict, jpeg: bool = False) -> MIMEMultipart:
    """multipart/related: the text and the HTML as multipart/alternative, then one inline picture per cid."""
    msg = MIMEMultipart("related", policy=policy.SMTP)
    msg["From"] = mail["sender"]
    msg["To"] = mail["to"]
    if mail.get("cc"):
        msg["Cc"] = ", ".join(mail["cc"])
    msg["Subject"] = ("[TEST] " if mail["mode"] == "test" else "") + note["subject"]
    if OUR_ID.fullmatch(str(mail.get("answers") or "")):       # the email this answers: the automation knows our own by it
        msg[OUR_HEADER] = str(mail["answers"])
    if mail["mode"] == "live":
        msg["In-Reply-To"] = mail["message_id"]
        msg["References"] = mail["message_id"]
    alt = MIMEMultipart("alternative", policy=policy.SMTP)
    alt.attach(MIMEText(note["text"], "plain", "utf-8", policy=policy.SMTP))
    alt.attach(MIMEText(note["html"], "html", "utf-8", policy=policy.SMTP))
    msg.attach(alt)
    for i, k, cid in note["cids"]:
        data = pictures[i][k - 1]["png"]
        data = data if isinstance(data, (bytes, bytearray)) else open(data, "rb").read()
        sub = "png"
        if jpeg:
            data, sub = _jpeg(bytes(data)), "jpeg"
        part = MIMEImage(bytes(data), sub, policy=policy.SMTP)
        part.add_header("Content-ID", f"<{cid}>")
        part.add_header("Content-Disposition", "inline", filename=f"drawing-{i}-{k}.{'jpg' if jpeg else 'png'}")
        msg.attach(part)
    return msg


def raw(note: dict, pictures: dict[int, list[dict]], mail: dict) -> str:
    """The message in base64url, as the Gmail API's `raw` wants it; over RAW_MAX the pictures go as JPEG (quality 85)."""
    for jpeg in (False, True):
        out = base64.urlsafe_b64encode(message(note, pictures, mail, jpeg).as_bytes()).decode("ascii")
        if len(out) <= RAW_MAX:
            break
    return out
