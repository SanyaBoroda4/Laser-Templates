"""See the email to the templater without the service, the AI or n8n: the checks and the pictures only.

    python -m service.email_preview <dxf> [<dxf> ...] [--email email.txt] [--subject "..."] --out email.html

Writes, next to each other: the email as an .html page (with its pictures as .png files beside it), its text as .txt, and
the whole message as .eml, which opens in a mail program exactly as Gmail gets it (addressed to nobody: both addresses are
made up). --email: the templater's email as the service writes it; a first line "Subject: ..." gives the subject when
--subject does not. Set TEMPLATER_NAME to see the templater's name in it. Customer names end up in these files: write them
where they may be kept.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from service import app, email_note  # noqa: E402
from service import review as ai  # noqa: E402

PREVIEW = dict(mode="test", sender="template-check@preview.invalid", to="templater@preview.invalid", message_id=None, thread_id=None)


def read_subject(email: Path | None) -> str | None:
    if email is None:
        return None
    first = email.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0].strip()
    return first[len("subject:"):].strip() or None if first.lower().startswith("subject:") else None


def preview(dxfs: list[Path], email: Path | None, subject: str | None, out: Path) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    stem = out.with_suffix("")
    with tempfile.TemporaryDirectory(prefix="tcheck-preview-") as tmp:
        work = Path(tmp)
        files, checked = [], []
        for dxf in dxfs:
            res, err = app.check_dxf(dxf.resolve(), email.resolve() if email else None)
            files.append(app.file_entry(dxf.name, res, err))
            if not err:
                checked.append((dxf.name, dxf.resolve()))
        _, _, phones, labels = app.markup_pictures(checked, email.resolve() if email else None, work / "pictures", phone=True)
        app.give_labels(files, labels)
        numbers = [i for i, f in enumerate(files, 1) if f["ok"]]
        pictures = {numbers[k]: v for k, v in phones.items()}
        note = email_note.build(subject or read_subject(email), files, None, pictures, ai.settings()["templater"])
        page = note["html"]
        for i, k, cid in note["cids"]:                    # a page cannot show cid: pictures; a mail program can
            png = stem.parent / f"{stem.name}-d{i}-{k}.png"
            shutil.copyfile(pictures[i][k - 1]["png"], png)
            page = page.replace(f"cid:{cid}", png.name)
        out.write_text(page, encoding="utf-8", newline="\n")
        stem.with_suffix(".txt").write_text(note["text"], encoding="utf-8", newline="\n")
        stem.with_suffix(".eml").write_bytes(email_note.message(note, pictures, PREVIEW).as_bytes())
    return dict(counts=note["counts"], pictures=len(note["cids"]), eml=os.path.getsize(stem.with_suffix(".eml")))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m service.email_preview", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf", nargs="+", type=Path)
    ap.add_argument("--email", type=Path)
    ap.add_argument("--subject")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    got = preview(a.dxf, a.email, a.subject, a.out)
    c = got["counts"]
    print(f"{a.out}: {c['drawings']} drawing(s), {c['look']} to look at, {c['questions']} question(s), {got['pictures']} picture(s); "
          f"{a.out.with_suffix('.eml')} {got['eml'] / 1024:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
