"""See the email to the templater without the service, the AI or n8n: the checks and the pictures only.

    python -m service.email_preview <dxf> [<dxf> ...] [--email email.txt] [--subject "..."] [--live] [--crm crm.json]
                                    [--lower B2=NOTE ...] --out email.html

Writes, next to each other: the email as an .html page (with its pictures as .png files beside it), its text as .txt, and
the whole message as .eml, which opens in a mail program exactly as Gmail gets it (addressed to nobody: every address is
made up). --email: the templater's email as the service writes it; a first line "Subject: ..." gives the subject when
--subject does not. Set TEMPLATER_NAME to see the templater's name in it. --live: as the live answer (Task 75), else as a
test. --crm: Moraware's answer, as the service's answer has it in `moraware` and the job record in `crm`. --lower: a
finding, by its label, as if the AI review had lowered it to that level; the pictures of its drawing are then drawn again,
as the service does. Customer names end up in these files: write them where they may be kept.

The shop's test round (Task 77: a new version is shown to the shop owner before it answers the templater) makes its emails
with `preview` too: the live answer, in an envelope of its own (block), under a line that says what to look at (first), and
with small grey lines at the end (last).
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from service import app, email_note, moraware  # noqa: E402
from service import review as ai  # noqa: E402

PREVIEW = {"from": "template-check@preview.invalid", "test_to": "templater@preview.invalid", "to": "templater@preview.invalid",
           "message_id_header": "<preview@preview.invalid>"}


def read_subject(email: Path | None) -> str | None:
    if email is None:
        return None
    first = email.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0].strip()
    return first[len("subject:"):].strip() or None if first.lower().startswith("subject:") else None


def lowered(files: list[dict], levels: dict[str, str]) -> dict:
    """A review that lowers these findings ({label or 'D1-F2': level}) and says nothing else."""
    refs = {x.get("label") or f"D{i}-{x['id']}": f"D{i}-{x['id']}" for i, f in enumerate(files, 1) for x in f["findings"]}
    missing = [k for k in levels if k not in refs and k not in refs.values()]
    if missing:
        raise SystemExit(f"no finding {', '.join(missing)}: there are {', '.join(refs)}")
    return dict(ok=True, questions=[], findings=[dict(ref=refs.get(k, k), verdict="lower", new_severity=v) for k, v in levels.items()])


def under(first: str, note: dict) -> dict:
    """The note under a line of its own: what to look at in it. Everything else stays as the templater would get it."""
    line = (f'<div style="max-width:1000px;margin:0 0 14px;padding:8px 12px;box-sizing:border-box;background:#fff8c5;border-left:4px solid #d4a72c;'
            f'font-family:{email_note.FONT};font-size:14px;line-height:1.5;color:#1f2328;">{html.escape(first)}</div>')
    start = re.search(r"<body[^>]*>", note["html"]).end()
    return dict(note, html=note["html"][:start] + line + note["html"][start:], text=first + "\n\n" + note["text"])


def preview(dxfs: list[Path], email: Path | None, subject: str | None, out: Path, live: bool = False, crm: dict | None = None,
            lower: dict[str, str] | None = None, block: dict | None = None, first: str | None = None, last: list[str] | None = None) -> dict:
    """The email of these drawings, written beside `out` as the module says. block: the `email` block of a request, for the
    envelope of the .eml (made-up addresses without it); first: a line above it all; last: small grey lines at its end."""
    out.parent.mkdir(parents=True, exist_ok=True)
    stem = out.with_suffix("")
    with tempfile.TemporaryDirectory(prefix="tcheck-preview-") as tmp:
        work = Path(tmp)
        mail = email.resolve() if email else None
        files, checked, crms = [], [], {}
        for k, dxf in enumerate(dxfs):
            (work / f"f{k}").mkdir()
            given = app.crm_file(work / f"f{k}", crm, dxf.name)
            res, err = app.check_dxf(dxf.resolve(), mail, given, [p.resolve() for p in dxfs if p != dxf])
            files.append(app.file_entry(dxf.name, res, err))
            if not err:
                checked.append((dxf.name, dxf.resolve()))
                if given:
                    crms[dxf.resolve()] = given
        _, _, photos, labels, names = app.markup_pictures(checked, mail, work / "pictures", crms=crms)
        app.give_labels(files, labels, names)
        review = lowered(files, lower) if lower else None
        levels, took = app.final_levels(files, review), time.monotonic()
        if levels:
            photos = app.final_photos(checked, mail, work / "pictures-final", photos, levels, crms, app.REQUEST_BUDGET_S)
        took = time.monotonic() - took
        numbers = [i for i, f in enumerate(files, 1) if f["ok"]]
        pictures = {numbers[k]: v for k, v in photos.items()}
        area = app.name_parts(dxfs[0].name)[1] if len(dxfs) == 1 else None
        said = moraware.short_line(crm, area) if live else moraware.line(crm, area)
        note = email_note.build(subject or read_subject(email), files, review, pictures, ai.settings()["templater"], test_line=last,
                                crm=(said, moraware.link(crm)) if said else None)
        note = under(first, note) if first else note
        page = note["html"]
        for i, k, cid in note["cids"]:                    # a page cannot show cid: pictures; a mail program can
            png = stem.parent / f"{stem.name}-d{i}-{k}.png"
            shutil.copyfile(pictures[i][k - 1]["png"], png)
            page = page.replace(f"cid:{cid}", png.name)
        out.write_text(page, encoding="utf-8", newline="\n")
        stem.with_suffix(".txt").write_text(note["text"], encoding="utf-8", newline="\n")
        send = email_note.settings(block or dict(PREVIEW, mode="live" if live else "test"))
        stem.with_suffix(".eml").write_bytes(base64.urlsafe_b64decode(email_note.raw(note, pictures, send)))
    return dict(counts=note["counts"], pictures=len(note["cids"]), eml=os.path.getsize(stem.with_suffix(".eml")), again=round(took, 1))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m service.email_preview", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf", nargs="+", type=Path)
    ap.add_argument("--email", type=Path)
    ap.add_argument("--subject")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--crm", type=Path)
    ap.add_argument("--lower", action="append", default=[], metavar="LABEL=LEVEL")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    got = preview(a.dxf, a.email, a.subject, a.out, live=a.live, crm=json.loads(a.crm.read_text(encoding="utf-8")) if a.crm else None,
                  lower=dict(x.split("=", 1) for x in a.lower))
    c = got["counts"]
    print(f"{a.out}: {c['drawings']} drawing(s), {c['look']} to look at, {c['questions']} question(s), {got['pictures']} picture(s); "
          f"{a.out.with_suffix('.eml')} {got['eml'] / 1024:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
