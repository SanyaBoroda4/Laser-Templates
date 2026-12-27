"""The email to the templater: area by area its photo, what is critical up close, and its checklist.

The shop (2026-12-10): "We need very short beatiful note that will look like table maybe with minimalistic format and like
checklitsts. If need some remark then a note next to to it." And: "Also I want agent to send email not at attachment picture
but full size picture in the email so it is visible without clicking for attached pic". And (2026-12-23, Task 79): "under each
general photo there should be a checkkist with qeustuons if any. So general photo, zoomed in photos if any and then checklists
with questions if any in email".

build() makes the note from the checker's result at the final levels (after the AI review). The head is short: the job, the
counts, the Moraware line, and what is about the whole email (a box left out of the drawing, Task 50; a question that names no
area). Then one area per drawing: its big photo, which has its letter and name; a zoomed photo of each CRITICAL, ten in one
email at most; its rows in the order of ROWS (checker/email_rows.py, which the sheet's card shares), then the review's questions
about it, three in one email at most. A ✓ row comes from the checker's checklist and shows the values; a problem row comes from a
finding's own short form (Finding.email), grouped when the same thing is at several places, with the labels of the pins on
the photo. The marks: ✓ green, ! amber (a warning, or an overhang off its standard), ✕ red (critical), ? blue (a question).
Other notes and information get no row. The list and the photos say the same (Task 75): a label in the list is on its area's
photo, and app.py draws the photo again without a finding the review lowered. An area with no photo has its name as a heading.

message() wraps it into the complete MIME message for the Gmail API (multipart/related: the text and the HTML as
alternatives, and the photos inline), because n8n's Gmail node cannot put a picture inside the body.
The addresses come with the request; nothing here logs them. Live it goes to the templater with the team in copy (`cc`), as a
reply in his thread; in a test to one address, with no copy, and its last line says who would get it live. The header
X-Template-Check, with the message id of the email it answers, tells the automation that an email is this check's own.
"""
from __future__ import annotations

import base64
import html
import io
import re
import unicodedata
from email import policy
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

from checker.email_rows import BOTH, LEVEL_MARK, ROWS, drawing_rows, final_level, heading, on_a_picture, refs_text  # noqa: F401 (shared)

MAX_QUESTIONS = 3
RAW_MAX = 5 * 1024 * 1024                        # the whole message as the Gmail API takes it (base64url)
ADDRESS = re.compile(r"[^\s@<>,;:\"()\\]+@[^\s@<>,;:\"()\\]+\.[^\s@<>,;:\"()\\]+")
MESSAGE_ID = re.compile(r"<[^<>\s]+>")
MAX_CC = 20                                      # addresses in copy, at most (Task 75)
SENDER_NAME = re.compile(r"[^\W\d_](?:[^\W\d_]|[ .()-]){0,59}")            # letters, spaces, dots, hyphens and parentheses only
OUR_HEADER, OUR_ID = "X-Template-Check", re.compile(r"[A-Za-z0-9_.@<>+=-]{1,200}")     # with the id of the email it answers
AI_LINE = "This is an analysis by AI, not by a person. Reply if something looks off."   # the shop: say so from the first line
FOOTER = ("F1, F2… are the labels on each drawing.",)                       # findings with no label (no pictures drawn)
FOOTER_LABELS = ("A1, B2…: the letter is the area, the number the mark on its photo.",)     # Tasks 27, 79

FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MARK = {"ok": ("✓", "#1a7f37", None), "warn": ("!", "#9a6700", "#fff8c5"),
        "crit": ("✕", "#cf222e", "#ffebe9"), "ask": ("?", "#0969da", "#ddf4ff")}
LINE = "border-bottom:1px solid #eaeef2;"
WIDE, LIST_PX = 1000, 16                         # how wide the photos and the lists are on a computer, and the lists' letters (Task 79)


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
    if not r["row"]:                             # a question of the AI review: its words alone
        return f'<tr>{icon}<td colspan="2" valign="top" style="padding:8px 6px 8px 0;{LINE}{back}">{_html(r["note"])}</td></tr>'
    if r["mark"] == "ok":                        # one line: the item on the left, its value on the right
        return (f'<tr>{icon}<td valign="top" style="padding:8px 8px 8px 0;{LINE}white-space:nowrap;">{html.escape(r["row"])}</td>'
                f'<td valign="top" align="right" style="padding:8px 0;{LINE}color:#57606a;{"white-space:nowrap;" if len(r["value"]) <= 32 else ""}">'
                f'{_html(r["value"])}</td></tr>')
    return (f'<tr>{icon}<td colspan="2" valign="top" style="padding:8px 6px 8px 0;{LINE}{back}">'
            f'<span style="font-weight:600;">{html.escape(r["row"])}</span>{refs}'
            f'<div style="color:#57606a;padding-top:2px;">{_html(r["note"])}</div></td></tr>')


def _section_html(name: str) -> str:
    return (f'<tr><td colspan="3" style="padding:18px 0 6px;font-size:11px;font-weight:700;letter-spacing:.08em;'
            f'text-transform:uppercase;color:#57606a;border-bottom:1px solid #d0d7de;">{html.escape(name)}</td></tr>')


def _table(rows: str, width: int, size: int = 14) -> str:
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:{width}px;'
            f'font-family:{FONT};font-size:{size}px;line-height:1.4;color:#1f2328;">{rows}</table>')


def _photo_html(cid: str, alt: str) -> str:
    """A photo at the full width of the message, up to WIDE."""
    return (f'<img src="cid:{html.escape(cid)}" alt="{html.escape(alt)}" width="{WIDE}" style="display:block;box-sizing:border-box;width:100%;'
            f'max-width:{WIDE}px;height:auto;margin:0 0 14px;border:1px solid #d0d7de;border-radius:6px;">')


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


def _critical(f: dict, i: int, notes: dict) -> list[str]:
    """The findings of drawing i that get a zoomed photo (Task 79): each CRITICAL with a place, by its level after the AI review."""
    return [x["id"] for x in f.get("findings") or [] if on_a_picture(x) and final_level(x, notes, i) == "CRITICAL"]


def more_line(n: int) -> str:
    """Under an area's photos when not every CRITICAL of it has a zoomed one."""
    return f"{n} more {'is' if n == 1 else 'are'} marked in red on the photo, without a photo up close."


def asked_of(q: str, files: list[dict]) -> tuple[int, str]:
    """Which drawing a question of the AI review is about (its number), and its words in that area's list. The review writes the area's
    name in front ("Guest: is ...", review.py), and there it is not needed; else it is the only drawing that was checked, or the one
    whose top ("left top B") or area it names. (0, the question) when that is not one drawing: it is about the whole email."""
    areas = {i: heading(f) for i, f in enumerate(files, 1) if f.get("ok")}
    for i, name in areas.items():
        words = re.sub(rf"^\s*{re.escape(name)}\s*[:–—-]\s*(?=\S)", "", q, flags=re.I)
        if words != q and [n.lower() for n in areas.values()].count(name.lower()) == 1:
            return i, words[0].upper() + words[1:]
    if len(areas) == 1:
        return next(iter(areas)), q
    tops = {i for i in areas for p in files[i - 1].get("pieces") or [] if p.get("name") and re.search(rf"\b{re.escape(p['name'])}\b", q)}
    said, left = set(), q
    for name in sorted({n.lower() for n in areas.values()}, key=len, reverse=True):       # "Bath 2" before "Bath"
        left, n = re.subn(rf"\b{re.escape(name)}\b", " ", left, flags=re.I)
        said |= {i for i, a in areas.items() if n and a.lower() == name}
    return next((min(s) for s in (tops, said) if len(s) == 1), 0), q


def _letter(f: dict, pics: list[dict]) -> str | None:
    """The letter of an area: of its photos, or of its findings' labels when they could not be drawn."""
    labels = [re.sub(r"\d", "", x.get("label") or "") for x in f.get("findings") or []]
    return next((x for x in [p.get("letter") for p in pics] + labels if x), None)


def build(subject: str | None, files: list[dict], review: dict | None = None, pictures: dict[int, list[dict]] | None = None,
          templater: str | None = None, test_line: str | None = None, crm: tuple | None = None, top: list[dict] | None = None) -> dict:
    """The note: {subject, title, html, text, counts: {drawings, look, questions}, cids: [...]}. In this order: the head, what is about
    the whole email, area by area its photos and its list, the footer.
    files: the checked drawings, in order (D1, D2 ...); pictures: for each drawing number its photos (app.markup_pictures: the big one,
    then the zoomed ones, each with its `focus`; one whose finding is no CRITICAL after the review is left out); templater: the name
    for the questions ('for <name>'), or None; test_line: one small grey line at the very bottom, only in a test email (Task 26: the
    AI's calls, review.footer_line; Task 75: a second one, who would get it live: a list then); crm: (the Moraware line, its link or
    None) under the summary (Task 38); top: rows of the whole email ({row, mark, refs, value}), after the Moraware line (Task 50: a box
    the templater left out of the drawing on purpose, service/cutouts.py `top_rows`)."""
    title = re.sub(r"^\s*re:\s*", "", " ".join((subject or "").split()), flags=re.I) or "your templates"
    ok = bool(review and review.get("ok"))
    notes = {n["ref"]: n for n in review["findings"]} if ok else {}
    templater = templater if templater and templater != "the templater" else None
    top, asked = list(top or []), {}
    for q in [" ".join(str(q).split()) for q in (review["questions"] if ok else [])][:MAX_QUESTIONS]:
        i, words = asked_of(q, files)
        (asked.setdefault(i, []) if i else top).append(dict(row="", mark="ask", refs="", note=words))
    areas, cids = [], []                             # [(its name with its letter, its photos as HTML, how many CRITICALs have none, its rows)]
    look, asks = 0, sum(len(v) for v in asked.values()) + sum(1 for r in top if r["mark"] == "ask")
    for i, f in enumerate(files, 1):
        if f.get("ok"):
            rows = drawing_rows(f, i, notes)
        else:
            rows = [dict(row="Drawing", mark="crit", refs="", note="not checked: the file could not be read")]
        look += sum(1 for r in rows if r["mark"] in ("crit", "warn"))
        asks += sum(1 for r in rows if r["mark"] == "ask")
        pics, critical, photos, zoomed = (pictures or {}).get(i, []), _critical(f, i, notes), [], 0
        name = " · ".join(x for x in (_letter(f, pics), heading(f)) if x)
        for k, pic in enumerate(pics, 1):
            shown = {f"F{n}" for n in pic.get("findings") or [pic["focus"]]} & set(critical) if pic.get("focus") else set()
            if pic.get("focus") and not shown:
                continue                             # the review lowered it, and the photos could not be drawn again
            zoomed += len(shown)
            cids.append((i, k, f"d{i}-{k}@template-check"))
            photos.append(_photo_html(cids[-1][2], name + (f", {refs_text(pic.get("labels") or [])} up close" if pic.get("focus") else "")))
        areas.append((name, photos, len(critical) - zoomed if photos else 0, rows + asked.get(i, [])))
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

    def listed(rows):
        """These rows as HTML, and into the text."""
        text.extend(f"{MARK[r['mark']][0]} " + r["row"] + (f" ({r['refs']})" if r["refs"] else "") + (": " if r["row"] else "")
                    + _plain(r.get("value") or r["note"]) for r in rows)
        return "".join(_row_html(r) for r in rows)
    if top:                                          # what is about the whole email, before the first area
        body.append(f'<tr><td style="padding-top:8px;">{_table(listed(top), WIDE, LIST_PX)}</td></tr>')
        text.append("")
    for name, photos, more, rows in areas:           # each area: its photos, then its list
        text.append(name.upper())
        if more:
            photos.append(f'<div style="margin:0 0 8px;font-size:{LIST_PX}px;color:#57606a;">{html.escape(more_line(more))}</div>')
            text.append(more_line(more))
        body.append(f'<tr><td style="padding-top:{34 if photos else 16}px;">{"".join(photos)}'
                    + _table(("" if photos else _section_html(name)) + listed(rows), WIDE, LIST_PX) + "</td></tr>")
        text.append("")
    lettered = bool(cids) or any(x.get("label") for f in files for x in f.get("findings") or [])
    footer = FOOTER_LABELS if lettered else FOOTER
    foot = "<br>".join(html.escape(x) for x in footer)
    body.append(f'<tr><td style="padding-top:16px;font-size:12px;color:#6e7781;line-height:1.5;">{foot}</td></tr>')
    grey = [test_line] if isinstance(test_line, str) else [x for x in test_line or [] if x]
    for line in grey:                                # a test email only: what the AI's calls took; who would get it live
        body.append(f'<tr><td style="padding-top:10px;font-size:11px;color:#8c959f;line-height:1.4;">{html.escape(line)}</td></tr>')
    page = ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '</head><body style="margin:0;padding:16px 12px;background:#ffffff;">' + _table("".join(body), WIDE) + "</body></html>")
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
