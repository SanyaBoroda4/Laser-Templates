"""The template checker as a small web service, for an automation (n8n) that cannot run Python itself.

    GET  /health       {"ok": true, "version": ..., "commit": ..., "cnc_version": ..., "store": ...}; no key needed
    POST /check        multipart form: files (one or more), subject, email_text, thread_id, message_id, received_at
    POST /check-json   the same as one JSON body, files as [{"name", "content_base64"}], and "email" to get the complete
                       message for the templater back (service/email_note.py)
                       (both: header X-Api-Key must equal the CHECKER_API_KEY setting; same answer)
    POST /templates/note one message that the templater wrote later in a template's thread, as JSON, the same key: his words are kept
                       with the thread's templates in the job record, and what they say of a sink (service/later.py)
    POST /cnc/templates  the same body as /check-json, the same key: stores the drawings in the job record and does
                       nothing else (no AI review, no pictures, no email, no chat text)
    POST /cnc/files      one file from the courier on the saw's PC: the raw bytes, what it is in the headers
    POST /cnc/heartbeat  what the courier sees in its folder; starts the sweep that checks every complete program
                       (both: header X-Courier-Key must equal the COURIER_KEY setting, which opens nothing else)
    POST /cnc/watch      called on a schedule: starts the sweep and looks for a silent courier (the checker key)
    GET  /cnc/status     the courier, the last programs checked, what waits, what was not delivered (the checker key)

The four /cnc routes below /cnc/templates are the CNC inbox: service/inbox.py.

With the setting JOB_STORE, every drawing checked is also written into the job record (service/store.py): the file, its
record and the facts of the template, for the CNC check to read. That never fails or changes a check: it gets 5 seconds,
and the answer says in `store` how it went. With "store": false in the body of /check-json nothing at all is written (Task 84: an
email of last summer, checked as a test, must not take part in the matching of today's programs); the answer is the same.

Run locally, from the repo root:
    CHECKER_API_KEY=dev-only-key uvicorn service.app:app --port 8000

The request and response are described in docs/ARCHITECTURE.md. After the checks, Claude reviews the findings
with the email text and the photos (service/review.py); without ANTHROPIC_API_KEY that step is off.

Uploads are untrusted. Only the base name of each file is kept, only drawing, PDF and photo types are taken,
sizes are capped, and the checker runs in its own process with a time limit, inside a temp folder that is
removed after the request. File contents and email text are never logged.
"""
from __future__ import annotations

import base64
import binascii
import contextlib
import hashlib
import hmac
import html
import io
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Sequence
from pathlib import Path
from typing import BinaryIO
from urllib.parse import unquote

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as StoreTimeout

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from checker import email_rows
from service import cutouts
from service import email_note
from service import inbox
from service import later
from service import moraware
from service import others
from service import review as ai
from service import orchestrator
from service import sink_wall
from service import store as job_store

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "checker" / "template_check.py"
MARKUP = ROOT / "checker" / "markup.py"
CNC = ROOT / "cnc" / "cnc_check.py"

MB = 1024 * 1024
ACCEPTED = (".dxf", ".pdf", ".jpg", ".jpeg", ".png", ".heic")
MAX_FILE_BYTES = 25 * MB          # one accepted file
MAX_REQUEST_BYTES = 60 * MB       # the whole request body
MAX_PARTS = 50                    # files in one request
MAX_FIELD_BYTES = 1 * MB          # one text field (email_text ...)
TIMEOUT_S = 120                   # one checker run
MARKUP_TIMEOUT_S = 60             # the pictures for one email, plus 20 s per drawing
REQUEST_BUDGET_S = 200            # the whole answer; the automation waits 240 s, so the AI review gets what is left
FINAL_MIN_S = 10                  # with less than this left of it, the email's pictures are not drawn again (Task 75)
PARALLEL_CHECKS = 2               # checks running at once in one worker
TELEGRAM_MAX = 3500               # characters
TELEGRAM_FINDINGS = 8             # findings listed per drawing
LISTED = ("CRITICAL", "WARNING", "CHECK")
BETA_LINE = "<i>Beta: checked by code only.</i>"
AI_BETA_LINE = "<i>Beta: measured by code, reviewed by AI. Every number comes from the code.</i>"
CUT_LINE = "… message cut short: the rest is in the full report"
MORE_AI_LINE = "<i>More AI notes in the full report.</i>"
TEXT_FIELDS = ("subject", "email_text", "thread_id", "message_id", "received_at", "templater")     # templater: /cnc/templates (Task 71)
NOTE_FIELDS = ("thread_id", "message_id", "received_at", "subject", "email_text", "new_text")          # /templates/note (Task 86)
STORE_BUDGET_S = 5.0              # what writing to the job record may add to a check, at most
STORE_ONLY_BUDGET_S = 60.0        # ... and what it may take on /cnc/templates, which does nothing else
STORE_ASK_S = 60.0                # /health asks the store how it is at most this often
INBOX_BUDGET_S = 5.0              # an upload or a heartbeat is answered within this, or the courier is told to send it again

log = logging.getLogger("uvicorn.error")


def _checker_version() -> str:
    m = re.search(r'^VERSION = "([^"]+)"', CHECKER.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "unknown"


def _build_commit() -> str | None:
    """The git commit this copy was built from. build.txt is filled in by `git archive` (export-subst in
    .gitattributes), so a deployed zip knows its commit; a working copy answers None."""
    try:
        text = (ROOT / "service" / "build.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return text if re.fullmatch(r"[0-9a-f]{7,40}", text) else None


def _cnc_version() -> str:
    try:
        m = re.search(r'^CNC_VERSION = "([^"]+)"', CNC.read_text(encoding="utf-8"), re.M)
    except OSError:
        m = None
    return m.group(1) if m else "unknown"


VERSION = _checker_version()
CNC_VERSION = _cnc_version()
COMMIT = _build_commit()
_store_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="store")


@contextlib.asynccontextmanager
async def _lifespan(_app):
    """At the start the job record is opened once in the background, so the first request does not pay for the sign-in.
    At the end a sweep in hand is told to stop after the run it is on, and lets go of its lock."""
    inbox.stopping.clear()
    inbox.awake.set()
    if os.environ.get("JOB_STORE", "").strip():
        _store_pool.submit(_warm_store)
    yield
    inbox.stopping.set()


def _warm_store() -> None:
    try:
        store = job_store.open_store()
        store.ping()
    except Exception:                                # /health says how the store is
        return
    orchestrator.replay_pending(store)               # a replay of the orchestrator asked for in the job record (Task 41)
    try:
        inbox.note_scope(store)                      # Task 71: since when WhatsApp gets every manager's programs
        if inbox.late_pending(store) or inbox.work_waiting(store):    # the shop's one-off of Task 43, or something for
            inbox.kick()                                              # WhatsApp: run now, not at the next watch
    except Exception:
        pass


app = FastAPI(title="Template checker", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)
_slots = threading.BoundedSemaphore(PARALLEL_CHECKS)
_store_failed = 0                 # since the process started: counted in the log
_store_seen = dict(at=None, spec=None, state="off")


class _TooBig(Exception):
    pass


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)


# ----------------------------------------------------------------------------
# untrusted input
# ----------------------------------------------------------------------------
def safe_name(raw: str | None) -> str:
    r"""Base name only, plain characters only: '..\..\evil.dxf' -> 'evil.dxf'."""
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[^A-Za-z0-9 ._()+,&'-]", "", name)
    name = re.sub(r" +", " ", name).strip(" .")
    stem, ext = os.path.splitext(name)
    stem = stem[:120].strip(" .")
    return (stem or "file") + ext[:10]


def _ext(name: str) -> str:
    return os.path.splitext(name)[1].lower()


def _size(upload: UploadFile) -> int:
    if upload.size is not None:
        return upload.size
    upload.file.seek(0, os.SEEK_END)
    n = upload.file.tell()
    upload.file.seek(0)
    return n


def _auth_error(request: Request) -> JSONResponse | None:
    key = os.environ.get("CHECKER_API_KEY", "")
    if not key.strip():
        return _error(503, "the checker key is not configured on the server, so every check is refused")
    given = request.headers.get("x-api-key", "")
    if not hmac.compare_digest(given.encode("utf-8"), key.encode("utf-8")):
        return _error(401, "missing or wrong X-Api-Key")
    return None


async def _limited(request: Request, limit: int):
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise _TooBig()
        yield chunk


# ----------------------------------------------------------------------------
# running the checker
# ----------------------------------------------------------------------------
def _child_env() -> dict:
    """The checker needs TEMPLATER_NAME and the usual system settings, never a key."""
    return ai.child_env()


def _last_line(stderr: bytes) -> str:
    lines = [ln.strip() for ln in stderr.decode("utf-8", "replace").splitlines() if ln.strip()]
    return (lines[-1] if lines else "no error message")[:300]


def _run(cmd: list[str], cwd: Path) -> tuple[subprocess.CompletedProcess | None, str | None]:
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT_S, env=_child_env(), cwd=cwd)
    except subprocess.TimeoutExpired:
        return None, f"timed out after {TIMEOUT_S} s"
    if done.returncode != 0:
        return None, f"failed (exit {done.returncode}): {_last_line(done.stderr)}"
    return done, None


def check_dxf(dxf: Path, email: Path | None, crm: Path | None = None, beside: Sequence[Path] = ()) -> tuple[dict | None, str | None]:
    """The template check of one drawing. beside: the other drawings of its email; the other side of a mitered edge can be in one of them (R10)."""
    cmd = [sys.executable, "-I", str(CHECKER), str(dxf)] + ([str(email)] if email else []) + ["--json"] + (["--crm", str(crm)] if crm else [])
    cmd += [word for path in beside for word in ("--beside", str(path))]
    done, err = _run(cmd, dxf.parent)
    if err:
        return None, "checker " + err
    try:
        return json.loads(done.stdout), None
    except ValueError:
        return None, "checker output could not be read"


LISTS = ("polish_returns", "islands", "sink_cabinets", "notes", "seams", "seam_groups", "setbacks", "splashes", "range_openings", "install_gaps",
         "big_overhangs", "fireplace_edges", "raised_bars", "tall_splashes", "pieces", "checklist", "sink_walls",
         "cutout_list", "outline_gaps", "farm_sinks", "unchecked")         # from the checker's JSON; the last three for the AI's job reader (Task 83)


def file_entry(name: str, res: dict | None, err: str | None) -> dict:
    """One drawing in the answer: the checker's result, or why it was not checked."""
    if err:
        return dict(name=name, ok=False, error=err, job=None, counts=None, findings=[], report=None, **{k: [] for k in LISTS})
    return dict(name=name, ok=True, error=None, job=res["job"], counts=res["counts"], findings=res["findings"],
                report=res["report"], **{k: res.get(k, []) for k in LISTS})


def _markup(dxfs: list[tuple[str, Path]], email: Path | None, out_dir: Path, options: list[str], crms: dict | None,
            limit: float) -> dict | None:
    """checker/markup.py in its own process (it reads the untrusted DXFs again), with a time limit: its answer, or None.
    crms: {drawing: the checker's --crm file}, so that its findings, and their numbers, are the check's own (Task 75)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if crms:
        path = out_dir.parent / f"{out_dir.name}-crm.json"
        path.write_text(json.dumps({str(k): str(v) for k, v in crms.items()}), encoding="utf-8")
        options = ["--crm", str(path)] + options
    cmd = [sys.executable, "-I", str(MARKUP), str(out_dir)] + (["--email", str(email)] if email else []) + options + [str(p) for _, p in dxfs]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=limit, env=_child_env(), cwd=out_dir.parent)
    except subprocess.TimeoutExpired:
        log.warning("markup timed out")
        return None
    try:
        return json.loads(done.stdout)
    except ValueError:
        log.warning("markup failed (exit %s)", done.returncode)
        return None


def _photos(result: dict, dxfs: list[tuple[str, Path]]) -> dict[int, list[dict]]:
    """The photos in the markup's answer, per index in dxfs (see markup_pictures)."""
    photos: dict[int, list[dict]] = {}
    index = {str(p): k for k, (_, p) in enumerate(dxfs)}
    for e in result.get("photos") or []:
        if e.get("png") and e.get("dxf") in index:
            photos.setdefault(index[e["dxf"]], []).append({k: e.get(k) for k in ("png", "letter", "area", "findings", "labels", "focus", "level")})
        elif e.get("error"):
            log.warning("photo not drawn: %s", e["error"][:120])
    return photos


def _final_file(out_dir: Path, dxfs: list[tuple[str, Path]], levels: dict[int, dict]) -> list[str]:
    """The markup's option for the photos after the AI review (Task 75): the levels it lowered."""
    path = out_dir.parent / f"{out_dir.name}-final.json"
    path.write_text(json.dumps({str(dxfs[k][1]): v for k, v in levels.items()}), encoding="utf-8")
    return ["--final", str(path)]


def markup_pictures(dxfs: list[tuple[str, Path]], email: Path | None, out_dir: Path, crosses: dict | None = None, crms: dict | None = None,
                    levels: dict[int, dict] | None = None
                    ) -> tuple[list[dict], list[tuple[int, str, Path]], dict[int, list[dict]], dict[int, dict], dict[int, list]]:
    """Of each checked drawing its markup sheet and its photos (_markup). Returns the sheets as the answer has them; (index in dxfs,
    name, png) for each sheet drawn: the AI review reads them; the photos, for the email and the chat (Task 79), per index in dxfs:
    [{png (path), letter, area, findings, labels}], the area's big photo first, then a zoomed photo of each CRITICAL, which has its F
    number as `focus` and its level; the labels of each drawing's findings (Task 27), per index in dxfs: {"F1": "C1", ...}; and what the
    words call its pieces, in the order of the check's JSON: ["left top A", ...] (Task 76).
    crosses: {file name: [cut-out id]}, the drawn cut-outs the templater said not to cut (Task 46): a red cross on them. levels: the
    photos at the levels after the AI review, as in final_photos (Task 75); the sheets, which the chat gets, keep every mark."""
    drawn, labels, names, options = [], {}, {}, []
    if not dxfs:
        return [], drawn, {}, labels, names
    out_dir.mkdir(parents=True, exist_ok=True)
    if crosses:
        (out_dir.parent / "crosses.json").write_text(json.dumps({str(p): crosses[n] for n, p in dxfs if n in crosses}), encoding="utf-8")
        options += ["--cross", str(out_dir.parent / "crosses.json")]
    if levels:
        options += _final_file(out_dir, dxfs, levels)
    result = _markup(dxfs, email, out_dir, options, crms, MARKUP_TIMEOUT_S + 35 * len(dxfs))
    if result is None:
        return [], drawn, {}, labels, names
    out = []
    for k, ((name, _), m) in enumerate(zip(dxfs, result.get("markups", []))):
        if isinstance(m.get("labels"), dict):
            labels[k] = {str(a): str(b) for a, b in m["labels"].items()}
        if isinstance(m.get("names"), list):
            names[k] = [str(n) if n else None for n in m["names"]]
        if not m.get("png"):
            log.warning("markup not drawn: %s", (m.get("error") or "")[:120])
            continue
        drawn.append((k, name, Path(m["png"])))
        out.append(dict(name=safe_name(f"{os.path.splitext(name)[0]} markup") + ".png", for_file=name, kind="markup",
                        caption=_short(f"{name}: markup, tap to open full size", 1000),
                        png_base64=base64.b64encode(Path(m["png"]).read_bytes()).decode("ascii")))
    return out, drawn, _photos(result, dxfs), labels, names


def final_levels(files: list[dict], review: dict | None) -> dict[int, dict]:
    """The marks the AI review lowered, per index among the checked drawings: {"F3": "NOTE"} (Task 75)."""
    if not review or not review.get("ok"):
        return {}
    notes, out = {n["ref"]: n for n in review["findings"]}, {}
    for k, (i, f) in enumerate((i, f) for i, f in enumerate(files, 1) if f.get("ok")):
        for x in f["findings"]:
            level = email_rows.final_level(x, notes, i)
            if email_rows.on_a_picture(x) and level != x["severity"]:
                out.setdefault(k, {})[x["id"]] = level
    return out


def final_photos(dxfs: list[tuple[str, Path]], email: Path | None, out_dir: Path, photos: dict[int, list[dict]], levels: dict[int, dict],
                 crms: dict | None, left: float) -> dict[int, list[dict]]:
    """The photos again, at the levels after the AI review (Task 75): the list has no row for a finding the review lowered to a
    note, so the photo has no mark for it either. Only the drawings that change are drawn again; the other marks keep their
    labels, and the sheets stay as they are. When it fails, or fewer than FINAL_MIN_S seconds are left, the first photos stay."""
    if left < FINAL_MIN_S:
        log.warning("photos not drawn again after the review: %.0f s left", left)
        return photos
    out_dir.mkdir(parents=True, exist_ok=True)
    result = _markup(dxfs, email, out_dir, ["--photos-only"] + _final_file(out_dir, dxfs, levels), crms,
                     min(left, MARKUP_TIMEOUT_S + 35 * len(dxfs)))
    again = _photos(result, dxfs) if result else {}
    log.info("photos drawn again after the review: %d of %d drawing(s)", len(again), len(photos))
    return photos | again


def chat_photos(subject: str | None, files: list[dict], photos: dict[int, list[dict]]) -> list[dict]:
    """The email's photos for the chat, in the email's order (Task 79; the shop, 2026-12-23: "first I want to see general pics of the whole
    area (kitchen, etc) and then zoomed in if it is necessary"): [{name, for_file, caption, closeup, png_base64}]. photos: by the
    drawing's number. The caption is the area, of the first one also the job; of a zoomed photo what is wrong there."""
    out = []
    for i, f in enumerate(files, 1):
        for p in photos.get(i, []):
            x = next((x for x in f["findings"] if p["focus"] and x["id"] == f"F{p['focus']}"), None)
            said, name = f"{p['letter']} · {p['area']}", "photo"
            if x:                                    # one for all the edges with the same number: said as the list says it
                xs = [y for y in f["findings"] if y["id"] in {f"F{n}" for n in p.get("findings") or [p["focus"]]}]
                name = email_rows.refs_text([y.get("label") or y["id"] for y in xs])
                said = f"{name} · " + ("; ".join(f"{row}: {text}" for row, _, text, _ in email_rows.grouped([(y, "crit") for y in xs])).replace("**", "")
                                       if all(y.get("email") for y in xs) else x["title"])
            if not out:
                said = " · ".join(t for t in ("Template check", _short(subject or "", 200)) if t) + "\n" + said
            out.append(dict(name=safe_name(f"{os.path.splitext(f['name'])[0]} {name}") + ".png", for_file=f["name"], caption=said, closeup=bool(x),
                            png_base64=base64.b64encode(Path(p["png"]).read_bytes()).decode("ascii")))
    return out


def give_labels(files: list[dict], labels: dict[int, dict], names: dict[int, list] | None = None) -> None:
    """Each finding's label (Task 27: the letter of its email picture and its number there, "C1"), from the markup, as
    `label` beside its `id` (the F number per drawing stays), and each piece's `name` beside its `label`, which has its size:
    "left top A", the only one the post and the AI's words use (Task 76). labels, names: per index among the checked drawings."""
    checked = [f for f in files if f.get("ok")]
    for k, f in enumerate(checked):
        mine = labels.get(k) or {}
        for x in f.get("findings") or []:
            x["label"] = mine.get(x["id"])
        pieces, called = f.get("pieces") or [], (names or {}).get(k) or []
        for p, name in zip(pieces, called if len(called) == len(pieces) else [None] * len(pieces)):
            p["name"] = name


def templater_email(subject: str | None, files: list[dict], review: dict, pictures: dict[int, list[dict]], block,
                    crm: dict | None = None, answers: str | None = None) -> dict:
    """The email to the templater (service/email_note.py): subject, html, text and counts; with the request's `email`
    block also `raw`, the complete message for the Gmail API, its mode and, live, the thread it answers. It never fails
    the request: a problem is in `error`, and without `raw` the automation sends nothing. answers: the request's
    `message_id`, for the header the automation knows our emails by. A live email has the Moraware line only for a sure
    match, and short (Task 75)."""
    out = dict(subject=None, html=None, text=None, counts=None, mode=None, thread_id=None, raw=None, error=None)
    try:
        mail = None
        if block is not None:
            try:
                mail = email_note.settings(block)
            except email_note.EmailSettings as exc:      # the note is still built and returned, without `raw`
                out["error"] = str(exc)
        mode = mail["mode"] if mail is not None else None
        area = name_parts(files[0]["name"])[1] if len(files) == 1 else None
        said = moraware.short_line(crm, area) if mode == "live" else moraware.line(crm, area)
        note = email_note.build(subject, files, review, pictures if mail is not None else {}, ai.settings()["templater"],      # they are in `raw`
                                # a test email ends with what the AI's calls took (Task 26), and who would get it live
                                test_line=[ai.footer_line(review), mail["would"]] if mode == "test" else None,
                                crm=(said, moraware.link(crm)) if crm and said else None,
                                top=cutouts.top_rows(review))       # a box left out of the drawing: the whole email's (Task 50)
        out.update(subject=note["subject"], html=note["html"], text=note["text"], counts=note["counts"])
        if mail is not None:
            out.update(mode=mode, thread_id=mail["thread_id"], raw=email_note.raw(note, pictures, dict(mail, answers=answers)))
    except Exception as exc:                           # the check and the chat message go out whatever happens here
        log.warning("email not built: %s", type(exc).__name__)
        out["error"] = f"the email could not be built ({type(exc).__name__})"
    return out


def _email_file(tmp: Path, fields: dict) -> Path | None:
    """The email as the checker reads it, in the request's temp folder; None when the request has neither text nor subject."""
    subj = " ".join((fields["subject"] or "").split())
    if fields["email_text"] is None and not subj:
        return None
    # the subject on the first line: the checker reads the job type from it when the file name has none (R8)
    email = tmp / "email.txt"
    email.write_text(f"Subject: {subj}\n\n" + (fields["email_text"] or ""), encoding="utf-8", newline="")
    return email


# ----------------------------------------------------------------------------
# Moraware (service/moraware.py, Task 38): the job of the email, read only
# ----------------------------------------------------------------------------
def name_parts(name: str) -> tuple[str, str]:
    """(customer, area) of a drawing's file name, as the templater names them: 'customer - area_Exploded View.dxf'."""
    stem = re.sub(r"[_\s]*exploded\s*view\s*$", "", os.path.splitext(name)[0], flags=re.I)
    customer, _, area = stem.partition(" - ")
    return customer.strip(), area.strip()


def email_day(fields: dict):
    """The day of the email (received_at, in any form the job record takes) at the shop, or None (today). The shop's
    day, not UTC's: Moraware dates a template by it, and the job is found by that date (Task 67)."""
    return moraware.shop_day(job_store.when(fields.get("received_at")))


def moraware_lookup(items, fields: dict) -> dict | None:
    """The email's job in Moraware, or None when the bridge is not set (off) or there is no drawing. Never raises."""
    names = [name for name, _, _ in items if _ext(name) == ".dxf"]
    if not names:
        return None
    try:
        parts = [name_parts(n) for n in names]
        return moraware.lookup(fields.get("subject"), fields.get("email_text"), [p[0] for p in parts], when=email_day(fields),
                               areas=[p[1] for p in parts])
    except Exception as exc:                          # never fails a check
        log.warning("moraware: lookup failed (%s)", type(exc).__name__)
        return dict(status="not reached", why=type(exc).__name__)


def crm_file(folder: Path, crm: dict | None, name: str) -> Path | None:
    """What the checker is given of Moraware for one drawing (--crm): the Backsplash of its Details form, the sink with the form's room
    ("Farmhouse" there: it stands on its base, Task 85) and the line. A job that is not sure (Task 67: no template date near the email) gives
    none of the form, and `unsure` says why."""
    if crm is None:
        return None
    area = name_parts(name)[1]
    form = moraware.form_for(crm, area) if crm.get("status") == "match" and not moraware.unsure(crm) else None
    path = folder / "crm.json"
    path.write_text(json.dumps(dict(backsplash=(form or {}).get("backsplash") or "", line=moraware.line(crm, area) or "",
                                    sink=" ".join(str(form[k]) for k in ("sink_type", "sink_installed") if form.get(k)) if form else "",
                                    sink_room=(form or {}).get("room") or "",
                                    unsure=moraware.unsure(crm) or "")), encoding="utf-8")
    return path


# ----------------------------------------------------------------------------
# the job record (service/store.py)
# ----------------------------------------------------------------------------
def store_drawings(drawings: list[tuple[str, bytes, dict | None]], fields: dict, route: str, budget: float = STORE_BUDGET_S,
                   site: dict | None = None, crm: dict | None = None, notes: dict | None = None, drawn_by: str | None = None) -> dict | None:
    """Writes the drawings of one request into the job record: each file, its record and the facts of the template, from
    the checker run that has already happened. drawings: (name, bytes, the checker's own result, or None when it could not
    read the drawing). Returns None when the store is off; else how it went: {"ok": true, the counts} or {"ok": false,
    "error": a few words}. It never raises, and never keeps the request waiting longer than `budget` seconds.
    site: what the job reader saw of the site (service/sink_wall.py), kept with each template for the CNC check.
    crm: what was read in Moraware for this email (service/moraware.py: `stored`), kept with each template.
    notes: {file name: [the templater's cut-out notes]} (service/cutouts.py: `for_store`), each kept with its template;
    None (no review): the records keep the notes they have. drawn_by (Task 71): another manager's drawings, stored without
    the templater's mark."""
    global _store_failed
    if not os.environ.get("JOB_STORE", "").strip():
        return None
    email = dict({k: fields.get(k) for k in ("subject", "thread_id", "message_id", "received_at")}, text=fields.get("email_text"))
    items = [dict(name=name, data=data, result=res, site=site, crm=crm, **({"cutout_notes": notes.get(name) or []} if notes is not None else {}))
             for name, data, res in drawings]

    def work():
        # every route of this service carries the templater's emails to the shop: the templates are marked as such,
        # and the CNC check counts them (service/inbox.py: whose job a program is); all but the drawings another manager
        # sent, which /cnc/templates is told of (Task 71)
        return job_store.open_store().store_templates(items, email, by=f"template-check {VERSION}", route=route, mark=not drawn_by, drawn_by=drawn_by)
    try:
        done = _store_pool.submit(work).result(timeout=budget)
    except StoreTimeout:
        problem, kind = f"the job record took more than {budget:g} s", "timeout"
    except job_store.StoreError as exc:
        problem, kind = str(exc), "StoreError"
    except Exception as exc:                         # the check goes out whatever happens here
        problem, kind = f"the job record could not be written ({type(exc).__name__})", type(exc).__name__
    else:
        log.info("store: %d file(s), %d new, %d template record(s), %d new, %d changed, %d kB, %.2f s", done["files"], done["new_files"],
                 done["templates"], done["new"], done["changed"], done["bytes"] // 1024, done["seconds"])
        return dict(ok=True, **{k: done[k] for k in ("files", "new_files", "templates", "new", "changed")})
    _store_failed += 1
    log.warning("store: failed, %d time(s) since the start (%s)", _store_failed, kind)
    return dict(ok=False, error=problem[:200])


def store_state() -> str:
    """For /health: "off" (no JOB_STORE setting), "ok" or "error". The store is asked at most once a minute."""
    spec = os.environ.get("JOB_STORE", "").strip()
    if not spec:
        return "off"
    now = time.monotonic()
    if _store_seen["spec"] == spec and _store_seen["at"] is not None and now - _store_seen["at"] < STORE_ASK_S:
        return _store_seen["state"]
    try:
        _store_pool.submit(lambda: job_store.open_store().ping()).result(timeout=4)
        state = "ok"
    except Exception:                                # a wrong setting, no rights, no answer: all "error"
        state = "error"
    _store_seen.update(at=now, spec=spec, state=state)
    return state


def store_only(items: list[tuple[str, BinaryIO, int]], fields: dict):
    """/cnc/templates: runs the checker on each DXF for its job and its facts, and stores them. Nothing else. With
    `templater` (Task 71: a first name) they are another manager's drawings: stored without the templater's mark, so that
    no program becomes the shop's job by them, and read through checker/legend.py when another program made them."""
    drawn_by = " ".join(re.sub(r"[^\w .'-]", " ", fields.get("templater") or "").split())[:40] or None
    if not os.environ.get("JOB_STORE", "").strip():
        return _error(503, "the job record is not configured on the server (no JOB_STORE setting)")
    files, ignored, drawings = [], [], []
    with tempfile.TemporaryDirectory(prefix="tstore-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        with _slots:
            email, dxfs = _email_file(tmp, fields), []
            for i, (name, src, _) in enumerate(items):
                if _ext(name) != ".dxf":
                    ignored.append(name)
                    continue
                path = tmp / f"f{i}" / name
                path.parent.mkdir()
                src.seek(0)
                with open(path, "wb") as fh:
                    shutil.copyfileobj(src, fh)
                dxfs.append((name, path, others.in_our_legend(path) if drawn_by else path))
            for name, path, read in dxfs:
                res, err = check_dxf(read, email, None, [p for *_, p in dxfs if p != read])
                files.append(dict(name=name, ok=not err, error=err, job=None if err else res["job"], counts=None if err else res["counts"]))
                drawings.append((name, path.read_bytes(), None if err else res))
    stored = store_drawings(drawings, fields, "cnc/templates", budget=STORE_ONLY_BUDGET_S, drawn_by=drawn_by)
    if not stored["ok"]:
        return _error(502, "the job record could not be written: " + stored["error"])
    return dict(version=VERSION, cnc_version=CNC_VERSION, files=files, ignored=ignored, store=stored)


def take_note(fields: dict):
    """/templates/note (Task 86): what the templater wrote later, into the records of his thread's templates (service/later.py). Their stored
    drawings are read again with all his words, as at their first check: with the other drawings of their email and with what Moraware said then. Code
    only: no AI, no picture, no email. The answer has the line for the chat; none when the job record has no template of this thread."""
    by, thread, words, new = f"template-check {VERSION}", fields["thread_id"], fields["email_text"] or fields["new_text"], later.plain(fields["new_text"])
    out = dict(version=VERSION, thread_id=thread, message_id=fields["message_id"], templates=0, changed=0, read="", telegram_html="")
    try:
        store = job_store.open_store()
        recs = later.of_thread(store, thread)
        if not recs:
            return out
        now, rows = store.now(), []

        def said(rec: dict) -> tuple:
            return later.with_message(rec.get("said"), words, new, fields["received_at"], rec.get("received"), now)
        with tempfile.TemporaryDirectory(prefix="tnote-", ignore_cleanup_errors=True) as tmp:
            paths = {}
            for k, rec in enumerate(recs):
                data = store.file(rec["sha256"])
                if data is not None:
                    paths[rec["sha256"]] = path = Path(tmp) / f"f{k}" / safe_name((rec.get("names") or ["template.dxf"])[0])
                    path.parent.mkdir()
                    path.write_bytes(data)

            def read(rec: dict, text: str) -> dict | None:
                folder, path = Path(tempfile.mkdtemp(dir=tmp)), paths.get(rec["sha256"])
                if path is None:
                    return None
                email = _email_file(folder, dict(subject=later.subject(rec, thread), email_text=text))
                with _slots:
                    res, err = check_dxf(path, email, crm_file(folder, rec.get("crm"), path.name),
                                         [paths[r["sha256"]] for r in later.beside(rec, recs, thread) if r["sha256"] in paths])
                return None if err or not isinstance(res.get("facts"), dict) else job_store.reading(res, by)
            for rec in recs:
                kept, mine = said(rec)
                text = later.as_read(kept, words)
                res = read(rec, text)
                before = read(rec, later.as_read(kept, words, mine)) if res and mine and rec.get("by") != by else None
                got = later.by_words(res["facts"], text) if res and mine else None          # not mine: its check had these words, and nothing changes

                def change(old: dict | None, got=got, res=res if got else None, before=before) -> dict | None:
                    return later.changed(old, said(old)[0], by, now, got, res, before) if old else None
                _, written = store.update(f"templates/{rec['sha256']}.json", change)
                out["changed"] += int(written)
                rows.append((((rec["facts"].get("job") or {}).get("area") or ""), rec["facts"],
                             later.by_words(res["facts"], new) if res else later.NOTHING))
        out.update(templates=len(recs), read=later.in_words(rows))
        if out["changed"]:
            store.events([dict(what="the templater wrote later", message_id=fields["message_id"], templates=len(recs), changed=out["changed"],
                               read=bool(out["read"]), by=by, route="templates/note")])
    except job_store.StoreError as exc:                  # the automation asks again, and what was done already is not done twice
        return _error(503, "the job record could not be reached: " + str(exc))
    job = later.subject(recs[0], thread) or (recs[0]["facts"].get("job") or {}).get("name") or "a template"
    out["telegram_html"] = later.chat_line(ai.settings()["templater"], job, new, out["read"])
    return out


def run_all(items: list[tuple[str, BinaryIO, int]], fields: dict, route: str = "check") -> dict:
    """items: (safe name, file object, size) for every file sent. The same for /check and /check-json."""
    t0 = time.monotonic()
    files, ignored, pictures, photos, kept = [], [], [], [], []
    crm = moraware_lookup(items, fields)              # before the checks: the backsplash is an input of R3w (Task 38)
    with tempfile.TemporaryDirectory(prefix="tcheck-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        with _slots:                              # the checks use the CPU; the review below only waits
            email = _email_file(tmp, fields)
            dxfs = []
            for i, (name, src, _) in enumerate(items):
                if _ext(name) not in ACCEPTED:
                    ignored.append(name)
                    continue
                path = tmp / f"f{i}" / name          # a folder per file: two uploads with the same name do not clash
                path.parent.mkdir()
                src.seek(0)
                with open(path, "wb") as fh:
                    shutil.copyfileobj(src, fh)
                if _ext(name) == ".dxf":
                    dxfs.append((name, path))
                elif _ext(name) in ai.PHOTO_EXT:
                    photos.append((name, path))
            checked, crms = [], {}
            for name, path in dxfs:
                given = crm_file(path.parent, crm, name)
                if given:
                    crms[path] = given
                res, err = check_dxf(path, email, given, [p for _, p in dxfs if p != path])
                files.append(file_entry(name, res, err))
                kept.append((name, path, None if err else res))      # for the job record, once the answer is built
                if err:
                    continue
                checked.append((name, path))
            pictures, drawn, shots, labels, names = markup_pictures(checked, email, tmp / "pictures", crms=crms)
            give_labels(files, labels, names)
        numbers = [i for i, f in enumerate(files, 1) if f["ok"]]      # the D number of each checked drawing
        review = ai.run(files, fields["email_text"], photos, tmp / "review",
                        time_left=REQUEST_BUDGET_S - (time.monotonic() - t0),
                        drawings=[(f"D{numbers[k]}", name, png) for k, name, png in drawn])
        try:                                      # bare studs behind a sink: the 1/2" and the question, in code (Task 37)
            walls = sink_wall.apply(files, review, ai.MAX_QUESTIONS)
            if walls["studs"]:
                log.info("sink wall: bare studs in the photos, %d sink(s) judged again, %d warning(s) added", walls["sinks"], walls["added"])
        except Exception as exc:                  # never fails the request
            log.warning("sink wall: not applied (%s)", type(exc).__name__)
        site = sink_wall.site(review)
        lowered = final_levels(files, review) if shots else {}       # Task 75: the photos say what the email's list says
        try:                                      # the templater's words about cut-outs (Task 46), in code
            said = cutouts.apply(files, review, ai.settings()["templater"])
            marked = cutouts.crosses(files)
            if marked:                            # a drawn cut-out he said not to cut: the pictures again, with its cross
                again = markup_pictures(checked, email, tmp / "pictures-crossed", crosses=marked, crms=crms, levels=lowered)
                if again[0]:
                    pictures, drawn, shots, lowered = again[0], again[1], again[2], {}
            if said["notes"] or said["email"]:
                log.info("cut-out notes: %d on the drawings, %d crossed out, %d of the whole email", said["notes"],
                         sum(len(v) for v in marked.values()), said["email"])
        except Exception as exc:                  # never fails the request
            log.warning("cut-out notes: not applied (%s)", type(exc).__name__)
        if lowered:
            try:
                shots = final_photos(checked, email, tmp / "pictures-final", shots, lowered, crms, REQUEST_BUDGET_S - (time.monotonic() - t0))
            except Exception as exc:              # never fails the request: the first photos stay
                log.warning("photos not drawn again after the review (%s)", type(exc).__name__)
        notes = cutouts.for_store(files, review)
        subject, shots, shown = fields["subject"], {numbers[k]: v for k, v in shots.items()}, []
        mail = templater_email(subject, files, review, shots, fields.get("email"), crm, fields["message_id"])
        try:
            shown = chat_photos(subject, files, shots)
        except Exception as exc:                  # never fails the request: the chat gets the sheets
            log.warning("no photos for the chat (%s)", type(exc).__name__)
        keep = fields.get("store", True)          # false: nothing of this request goes into the job record (Task 84)
        drawings = [(name, path.read_bytes(), res) for name, path, res in kept] if keep and os.environ.get("JOB_STORE", "").strip() else []
    out = dict(version=VERSION, subject=subject, thread_id=fields["thread_id"], message_id=fields["message_id"],
               files=files, ignored=ignored, photos=shown, pictures=pictures, review=review,
               telegram_html=telegram_html(subject, files, review, crm), report_txt=report_txt(subject, files, review), email=mail,
               moraware=moraware.stored(crm))
    # the answer is built: the job record cannot change it
    stored = store_drawings(drawings, fields, route, site=site, crm=moraware.stored(crm), notes=notes) if keep else None
    if stored is not None:
        out["store"] = stored
        try:                                      # through the orchestrator: a plain event (its review drafts the questions)
            orchestrator.note(job_store.open_store(), "", "template checked", drawings=len(files),
                              warnings=sum((f.get("counts") or {}).get("WARNING", 0) + (f.get("counts") or {}).get("CRITICAL", 0)
                                           for f in files if f.get("ok")))
        except Exception:
            pass
    return out


# ----------------------------------------------------------------------------
# what goes back to the chat
# ----------------------------------------------------------------------------
def _e(text: str) -> str:
    """Telegram HTML: only & < > need escaping."""
    return html.escape(text, quote=False)


def _short(text: str, n: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 or word == "critical" else "s")


def _lowered(note: dict | None) -> bool:
    return bool(note) and note["verdict"] == "lower"


def _note(notes: dict, i: int, x: dict) -> dict | None:
    """The AI note on finding x of drawing i, if any."""
    return notes.get(f"D{i}-{x.get('id')}") if notes else None


class _Keep(str):
    """A line of the post that stays when the post is cut to length: drawing names, notes written on the drawing, the flat
    edge and bevel of a fireplace piece, full-height splashes, raised bars, island overhang, sink cabinets, the installers' line, seams,
    setbacks, overhangs over 8", the range opening, the installation gap, the splashes and 'polish where the wall ends'."""


INSTALLERS = "<b>Installers:</b> put the sink in the cabinet before the countertop goes on."


def _return_line(f: dict, r: dict) -> str:
    where = f"{r['side']}, at the {r['onto']}" if r.get("onto") else r["side"]
    return _e(_short(f"• {email_rows.named(f, r['piece'])}, {where}: {r['short']}{', from where the yellow ends' * (r.get('after') == 'yellow')}", 200))


def _finding_lines(f: dict, i: int, notes: dict) -> list[tuple[list[str], int]]:
    """The findings of drawing i as the post lists them (its CRITICALs, WARNINGs and CHECKs), worst first, in the words of the
    email and of the pictures' card (Task 76): '• A2, A3 [R4 WARNING] Installation gap: No black line on ...', the same thing at
    several places in one line, each AI note under it. The label says which piece it is; with no pictures its size does.
    [(lines, how many findings they are)]."""
    marked, plain = [], []
    for x in (x for x in f["findings"] if x["severity"] in LISTED):
        note = _note(notes, i, x)
        mark = (x["rule"], x["severity"] + (f"→{note['new_severity']}" if _lowered(note) else ""))
        (marked if x.get("email") else plain).append((x, mark))
    rows = [(mark, f"{row}: {text.replace('**', '')}", xs) for row, mark, text, xs in email_rows.grouped(marked)]
    rows += [(mark, email_rows.named(f, x["title"]), [x]) for x, mark in plain]
    first = {id(x): k for k, x in enumerate(f["findings"])}
    out = []
    for (rule, lv), text, xs in sorted(rows, key=lambda r: first[id(r[2][0])]):
        refs = email_rows.refs_of(xs)
        size = "" if any(x.get("label") for x in xs) or xs[0]["piece"] in ("drawing", "job") else f"{', '.join(dict.fromkeys(x['piece'] for x in xs))}, "
        lines = [_e(_short(f"• {refs + ' ' if refs else ''}[{rule} {lv}] {size}{text}", 250))]
        lines += [f"   ↳ AI{' on ' + _e(x['label'] or x['id']) if len(xs) > 1 else ''}: " + _e(_note(notes, i, x)["note"]) for x in xs if _note(notes, i, x)]
        out.append((lines, len(xs)))
    return out


def _post_body(files: list[dict], notes: dict, review: dict | None, level: int) -> list[str]:
    """The drawings, findings and AI blocks. The higher the level, the less is shown: 1 drops the AI photo notes,
    2 also the AI reading of the note, 3 lists only the first findings across the whole message. The seam, setback,
    overhang over 8", range opening, installation gap, splash and polish-where-the-wall-ends lines are always shown
    and do not count as findings. No line has the length or width of a piece (Task 76): it is called as on the pictures,
    'left top A' (email_rows.named), and of a splash only its height is told, from 2" to 6"."""
    body = []
    jr = (review or {}).get("job_reading") if review and review.get("ok") else None
    if jr and jr.get("layout") and level < 2:                # the AI's reading of the whole job first (2026-12-10)
        body.append("<b>AI read the job:</b> " + _e(jr["layout"]))
    for p in (jr or {}).get("pieces") or [] if level < 1 else []:
        name = email_rows.named(files[int(p["drawing"][1:]) - 1], p["piece"])
        body.append(_e(_short(f"• {p['drawing'] + ' ' if len(files) > 1 and name == p['piece'] else ''}{name}: {p['is']}"
                              + (f" ({p['photo']})" if p.get("photo") else ""), 250)))
    if not files:
        body.append("No DXF drawing in this email, so nothing was checked.")
    budget = TELEGRAM_FINDINGS if level >= 3 else None
    shown = 0
    for i, f in enumerate(files, 1):
        title = f"<b>{_e(_short(f['name'], 150))}</b>"
        if not f["ok"]:
            body.append(_Keep(f"{title}: not checked, {_e(_short(f['error'], 200))}"))
            continue
        c = f["counts"]
        lowered = sum(1 for x in f["findings"] if _lowered(_note(notes, i, x)))
        body.append(_Keep(f"{title}: " + ", ".join(_plural(c.get(s, 0), s.lower()) for s in LISTED)
                          + (f" (AI lowered {lowered})" if lowered else "")))
        for n in f.get("notes") or []:                      # word for word, whatever the numbers say
            body.append(_Keep(f'<b>Note on the drawing:</b> "{_e(_short(n, 300))}"'))
        for line in cutouts.post_lines(f, ai.settings()["templater"]):     # his words about a cut-out (Task 46)
            row, _, rest = line.partition(": ")
            body.append(_Keep(f"<b>{_e(row)}:</b> {_e(_short(rest, 400))}"))
        fine = {c["row"]: c["value"] for c in f.get("checklist") or []}      # the email's ✓ rows

        def say(text, n):
            return _e(_short(email_rows.named(f, text), n))
        for fe in f.get("fireplace_edges") or []:           # R8: one line per fireplace piece; a profile only where the
            what = fe.get("heading") or "Polish"             # templater names one (Task 47)
            body.append(_Keep(f"<b>{what}:</b> {say(fe['piece'] + ': ' + fe['post'], 300)}"))
        groups = f.get("seam_groups") or []                 # Task 71: the seams, and the pieces they make ("left end | strip")
        for g in groups:
            of = f", {say(g['piece'], 100)}" if len(groups) > 1 or not f.get("tall_splashes") else ""
            body.append(_Keep(f"<b>Seams{of}:</b> {_e(_short(g['words'], 300))}"))
            if not f.get("tall_splashes"):                  # (each piece of a full-height splash has its own block, next)
                body += [_Keep(_e(_short(f"• {q['name']}{q['short'].removeprefix(q['label'])}", 300))) for q in g["pieces"]]
        for t in f.get("tall_splashes") or []:              # R9: one block per full-height splash (Task 45): the installation
            name = say(t["piece"], 200)                     # gaps, the polish, its outlets; 'splash A', or 'left end A' of one
            body.append(_Keep(f"<b>Full-height {'' if ' splash' in f' {name}' else 'splash, '}{name}</b>"))
            body += [_Keep(_e(_short(f"• {line}", 300))) for line in t["block"][1:]]
        for b in f.get("raised_bars") or []:                # R1r: one line per raised bar (a shape-only one is a CHECK)
            if b.get("how") != "shape only":
                body.append(_Keep(f"<b>Raised bar:</b> {say(b['short'], 300)}"))
        islands = [isl for isl in f.get("islands") or [] if isl["sides"]]
        for isl in islands:
            label = f", {say(isl['piece'], 100)}" if len(islands) > 1 else ""
            body.append(_Keep(f"<b>Island overhang{label}:</b> " + " · ".join(_e(s["short"]) for s in isl["sides"])))
        for cab in f.get("sink_cabinets") or []:
            body.append(_Keep(f"<b>Sink cabinet:</b> {say(cab['short'], 200)}"))
            if (cab.get("fit") or {}).get("installers"):
                body.append(_Keep(INSTALLERS))
        for sm in f.get("seams") or []:
            if not sm.get("between"):                       # (told above, with the pieces it makes)
                body.append(_Keep(f"<b>Seam:</b> {say(sm['post'], 200)}"))
        if f.get("setbacks"):
            body.append(_Keep("<b>Setbacks</b> (cut-out to the front edge and to the wall):"))
            body += [_Keep(say(f"• {r['short']}", 200)) for r in f["setbacks"]]
        if f.get("polish_returns"):
            body.append(_Keep("<b>Polish where the wall ends:</b>"))
            body += [_Keep(_return_line(f, r)) for r in f["polish_returns"]]
        if f.get("big_overhangs"):
            body.append(_Keep("<b>Overhang over 8\":</b> " + say("; ".join(b["short"] for b in f["big_overhangs"]), 300)))
        for r in f.get("range_openings") or []:
            body.append(_Keep(f"<b>Range opening:</b> {say(r['short'], 200)}"))
        if fine.get("Installation gap") and not f.get("tall_splashes"):      # each size once, as in the email's list
            body.append(_Keep(f"<b>Installation gap:</b> {_e(_short(fine['Installation gap'], 300))}"))
        if fine.get("Splashes"):                            # '2 × 4"': how tall, from 2" to 6"; of a taller one nothing
            body.append(_Keep(f"<b>Splashes:</b> {_e(_short(fine['Splashes'], 300))}"))
        elif not f.get("splashes") and (f.get("job") or {}).get("type") not in ("fireplace", "splash"):     # (R8 and R9 jobs have none)
            body.append(_Keep("<b>Splashes:</b> none in the drawing"))
        listed = _finding_lines(f, i, notes)
        cap = TELEGRAM_FINDINGS if budget is None else max(0, min(TELEGRAM_FINDINGS, budget - shown))
        body += [line for lines, _ in listed[:cap] for line in lines]
        shown += min(cap, len(listed))
        if len(listed) > cap:
            body.append(f"… and {sum(n for _, n in listed[cap:])} more in the full report")
    if review and review.get("ok"):
        if review["photo_notes"] and level < 1:
            body.append("<b>AI read the photos:</b>")
            body += [_e(f"• {p['photo']}: {p['note']}") for p in review["photo_notes"]]
        if review["email_points"] and level < 2:
            body.append("<b>AI read the note:</b>")
            body += [_e(f"• {t}") for t in review["email_points"]]
        if ((review["photo_notes"] or (jr and jr.get("pieces"))) and level >= 1) or \
                ((review["email_points"] or (jr and jr.get("layout"))) and level >= 2):
            body.append(MORE_AI_LINE)
    return body


def telegram_html(subject: str | None, files: list[dict], review: dict | None = None, crm: dict | None = None) -> str:
    """The chat message. Without a review (None) it is the code-only message. A review that was off or failed adds
    one line saying so; one that ran puts Claude's words under the checker's own lines. crm: the email's job in
    Moraware (service/moraware.py), one line with its link."""
    ok = bool(review and review.get("ok"))
    head = ["<b>Template check</b>", _e(_short(subject, 200)) if subject and subject.strip() else "<i>(no subject)</i>"]
    said, url = moraware.line(crm), moraware.link(crm)
    if said:
        head.append(f'<a href="{html.escape(url, quote=True)}">{_e(_short(said, 300))}</a>' if url else _e(_short(said, 300)))
    for line in cutouts.email_lines(review, ai.settings()["templater"]):     # a box left out of the drawing (Task 50)
        row, _, rest = line.partition(": ")
        head.append(f"<b>{_e(row)}:</b> {_e(_short(rest, 400))}")
    status = ai.status_line(review)
    if status:
        head.append(f"<i>{_e(status)}</i>")
    if ok and review["summary"]:
        head.append("<b>AI:</b> " + _e(review["summary"]))
    tail = []
    if ok and review["questions"]:
        tail.append(f"<b>Questions for {_e(ai.settings()['templater'])}:</b>")
        tail += [_e(f"{k}. {q}") for k, q in enumerate(review["questions"], 1)]
    tail.append(AI_BETA_LINE if ok else BETA_LINE)
    notes = {n["ref"]: n for n in review["findings"]} if ok else {}
    for level in range(4):
        body = _post_body(files, notes, review, level)
        msg = "\n".join(head + body + tail)
        if len(msg) <= TELEGRAM_MAX:
            return msg
    # still too long: whole lines only, so a tag or an escape is never cut in half. The questions, the drawing names
    # and the polish-where-the-wall-ends lines stay; findings and notes go from the end of the first cut on.
    room = TELEGRAM_MAX - len("\n".join(head + tail)) - len(CUT_LINE) - 2
    used = sum(len(line) + 1 for line in body if isinstance(line, _Keep))
    protect = used <= room
    if not protect:
        used = 0
    out, cut = [], False
    for line in body:
        if protect and isinstance(line, _Keep):
            out.append(line)
        elif not cut and used + len(line) + 1 <= room:
            out.append(line)
            used += len(line) + 1
        elif not cut:
            out.append(CUT_LINE)
            cut = True
    return "\n".join(head + out + tail)


def _review_txt(review: dict, files: list[dict]) -> str:
    bar = "=" * 78
    out = [f"{bar}\nAI REVIEW (beta)\n{bar}"]
    if not review.get("ok"):
        out.append(ai.status_line(review) or "")
        return "\n".join(out)
    u = review.get("usage") or {}
    calls = ai.calls_text(u)
    out.append(f"Model: {review['model']}. {u.get('input_tokens')} tokens in, {u.get('output_tokens')} out, "
               f"{u.get('seconds')} s" + (f" ({review.get('mode') or 'single'}: {calls})" if calls else "") + ".")
    if (u.get("reader") or {}).get("model") not in (None, review["model"]):
        out.append(f"Job reader model: {u['reader']['model']}.")
    err = review.get("reader_error")
    if err:
        out.append(f"The job reader was not tried ({err.removeprefix('not tried: ')}): the single review ran instead."
                   if err.startswith("not tried")
                   else f"The job reader failed ({err}): the single review ran instead.")
    out.append("Every number in this file comes from the checker. The AI may explain a finding, or lower a warning, "
               "check or note with its reason; it may not lower a critical one. What it says about the photos and "
               "the note is its own reading.")
    out.append("Drawings: " + "; ".join(f"D{i} = {f['name']}" for i, f in enumerate(files, 1)))
    called = [f"{p['name']} = {p['label']}" for f in files for p in f.get("pieces") or [] if p.get("name")]
    if called:                                       # the AI calls a piece as the pictures do, this file by its size (Task 76)
        out.append("Pieces on the pictures: " + "; ".join(called) + ".")
    out.append("Summary: " + (review["summary"] or "(none)"))
    jr = review.get("job_reading")
    if jr:
        out.append("The job (the AI's own reading): " + (jr.get("layout") or "(no layout)"))
        out += [f"  {p['drawing']} {p['piece']}: {p['is']}" + (f" ({p['photo']}, {p['photo_name']})" if p.get("photo") else "")
                for p in jr.get("pieces") or []]
    if review.get("drawings"):
        out.append("Drawing pictures sent: " + ", ".join(review["drawings"]) + ".")
    if review["findings"]:
        out.append("Findings:")
        for n in review["findings"]:
            level_txt = n["severity"] + (f" -> {n['new_severity']}" if n["verdict"] == "lower" else "")
            out.append(f"  {n['ref']} [{n['rule']} {level_txt}] {n['piece']}: {n['title']}")
            out.append(f"      {n['verdict']}: {n['note']}")
    if review["photo_notes"]:
        out.append("Photos (the AI's own reading):")
        out += [f"  {p['photo']}: {p['note']}" for p in review["photo_notes"]]
    photos = review.get("photos") or {}
    if photos.get("used") or photos.get("skipped"):
        out.append("Photos sent: " + (", ".join(photos.get("used") or []) or "none") + ".")
        out += [f"  not sent: {p['name']} ({p['reason']})" for p in photos.get("skipped") or []]
    if review["email_points"]:
        out.append("From the note (the AI's own reading):")
        out += [f"  - {t}" for t in review["email_points"]]
    if review.get("unclear"):
        out.append("Not settled by the photos and the note (the job reader):")
        out += [f"  - {t}" for t in review["unclear"]]
    if review.get("instructions_seen"):
        out.append("The job reader saw instructions in the email: not followed.")
    if review["questions"]:
        out.append(f"Questions for {ai.settings()['templater']}:")
        out += [f"  {k}. {q}" for k, q in enumerate(review["questions"], 1)]
    drops = review.get("questions_dropped") or {}
    if drops:
        out.append("Questions dropped by the code check: " + ", ".join(f"{v} {k}" for k, v in drops.items()) + ".")
    if review["rejected"]:
        out.append("Rejected by the code check:")
        for r in review["rejected"]:
            out.append(f"  - {r['item']}: {r['reason']}" + (f'\n      "{r["text"]}"' if r.get("text") else ""))
    return "\n".join(out)


def report_txt(subject: str | None, files: list[dict], review: dict | None = None) -> str:
    bar = "=" * 78
    parts = [f"Template check, checker v{VERSION}" + (f"\nSubject: {subject}" if subject else "")
             + "".join(f"\nCut-out note of the whole email ({line})" for line in cutouts.email_lines(review, ai.settings()["templater"]))]
    if not files:
        parts.append("No DXF drawing in this email, so nothing was checked.")
    for f in files:
        parts.append(f"{bar}\n{f['name']}\n{bar}\n" + (f["report"] if f["ok"] else f"NOT CHECKED: {f['error']}")
                     + "".join(f"\nCut-out note ({line})" for line in cutouts.post_lines(f, ai.settings()["templater"])))
    if review:
        parts.append(_review_txt(review, files))
    return "\n\n".join(parts) + "\n"


# ----------------------------------------------------------------------------
# routes
# ----------------------------------------------------------------------------
@app.get("/health")
def health():
    return {"ok": True, "version": VERSION, "commit": COMMIT, "cnc_version": CNC_VERSION, "store": store_state(),
            "orchestrator": orchestrator.state(), "moraware": moraware.state()}


def _gate(request: Request) -> JSONResponse | None:
    """Key first, before any of the body is read: no key, no upload. Then the declared size."""
    err = _auth_error(request)
    if err:
        return err
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_REQUEST_BYTES:
        return _too_big_request()
    return None


def _too_big_request() -> JSONResponse:
    return _error(413, f"request over {MAX_REQUEST_BYTES // MB} MB")


async def _answer(route: str, items: list[tuple[str, BinaryIO, int]], fields: dict, t0: float):
    """What both check routes do once the files are in hand."""
    for name, _, size in items:
        if _ext(name) in ACCEPTED and size > MAX_FILE_BYTES:
            return _error(413, f"{name} is over {MAX_FILE_BYTES // MB} MB")
    body = await run_in_threadpool(run_all, items, fields, route)
    raw = (body["email"] or {}).get("raw")
    log.info("%s: %d file(s), %d DXF, %d ignored, %d picture(s), AI review %s, email %s, %.1f s", route, len(items),
             len(body["files"]), len(body["ignored"]), len(body["pictures"]), body["review"]["status"],
             f"{body['email']['mode']} {len(raw) // 1024} kB" if raw else "not asked for" if fields.get("email") is None else "not built",
             time.monotonic() - t0)
    return body


@app.post("/check")
async def check(request: Request):
    err = _gate(request)
    if err:
        return err
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        return _error(400, "send the files as multipart/form-data")
    t0 = time.monotonic()
    try:
        form = await MultiPartParser(request.headers, _limited(request, MAX_REQUEST_BYTES), max_files=MAX_PARTS,
                                     max_fields=len(TEXT_FIELDS) + 10, max_part_size=MAX_FIELD_BYTES).parse()
    except _TooBig:
        return _too_big_request()
    except MultiPartException as exc:
        return _error(400, f"form could not be read: {exc.message}")
    try:
        uploads = [u for u in form.getlist("files") if isinstance(u, UploadFile)]
        if not uploads:
            return _error(400, "no files: send one or more files in the 'files' field")
        items = [(safe_name(u.filename), u.file, _size(u)) for u in uploads]
        fields = dict(email=None)
        for k in TEXT_FIELDS:
            v = form.get(k)
            fields[k] = v if isinstance(v, str) else None
        return await _answer("check", items, fields, t0)
    finally:
        await form.close()


async def _json_request(request: Request):
    """The body of /check-json (and of /cnc/templates) as (items, fields), or the error to answer with."""
    try:
        raw = b"".join([chunk async for chunk in _limited(request, MAX_REQUEST_BYTES)])
    except _TooBig:
        return _too_big_request()
    try:
        body = json.loads(raw)
    except ValueError:
        return _error(400, "the body is not valid JSON")
    del raw
    if not isinstance(body, dict):
        return _error(400, "the body must be a JSON object")
    fields = {}
    for k in TEXT_FIELDS:
        v = body.get(k)
        if k == "received_at" and not isinstance(v, str):    # a date as a number is taken; anything else is left out: it
            v = str(int(v)) if isinstance(v, (int, float)) and not isinstance(v, bool) else None     # never fails a check
        if v is not None and not isinstance(v, str):
            return _error(400, f"'{k}' must be a string")
        fields[k] = v
    fields["email"] = body.get("email")              # checked when the message is built: it never fails the check
    fields["store"] = body.get("store", True)        # Task 84: a test that must not be stored is never stored by a slip of the pen
    if not isinstance(fields["store"], bool):
        return _error(400, "'store' must be true or false")
    files = body.get("files")
    if not isinstance(files, list) or not files:
        return _error(400, "no files: send one or more files in 'files'")
    if len(files) > MAX_PARTS:
        return _error(400, f"too many files: at most {MAX_PARTS}")
    items = []
    for i, f in enumerate(files):
        if not (isinstance(f, dict) and isinstance(f.get("name"), str) and isinstance(f.get("content_base64"), str)):
            return _error(400, f"files[{i}] needs 'name' and 'content_base64', both strings")
        name = safe_name(f["name"])
        try:
            data = base64.b64decode(f["content_base64"], validate=True)
        except (binascii.Error, ValueError):
            return _error(400, f"{name}: content_base64 is not valid base64")
        items.append((name, io.BytesIO(data), len(data)))
    return items, fields


@app.post("/check-json")
async def check_json(request: Request):
    """{"subject", "email_text", "thread_id", "message_id", "received_at", "files": [{"name", "content_base64"}],
    "email": {"mode", "from", "test_to", "to", "message_id_header", "thread_id"}, "store"} (email, received_at, store: optional;
    "store": false leaves the job record as it is)"""
    err = _gate(request)
    if err:
        return err
    t0 = time.monotonic()
    got = await _json_request(request)
    if isinstance(got, JSONResponse):
        return got
    return await _answer("check-json", got[0], got[1], t0)


@app.post("/templates/note")
async def templates_note(request: Request):
    """{"thread_id", "message_id", "received_at" (the message's time), "subject", "email_text" (all his own words in the thread, a form feed between two
    messages), "new_text" (this message)}. Answers {"version", "thread_id", "message_id", "templates" (how many of the thread are stored), "changed" (how
    many records), "read" (what its words say of the sinks, "" for nothing), "telegram_html" (the line for the chat, "" with no template)}. 503 when the
    server has no job record, or it cannot be reached."""
    err = _auth_error(request) or _no_store()
    if err:
        return err
    t0 = time.monotonic()
    try:
        body = json.loads(b"".join([chunk async for chunk in _limited(request, MAX_FIELD_BYTES)]))
    except _TooBig:
        return _error(413, f"the message is over {MAX_FIELD_BYTES // MB} MB")
    except ValueError:
        return _error(400, "the body is not valid JSON")
    if not isinstance(body, dict):
        return _error(400, "the body must be a JSON object")
    fields = {k: body.get(k) for k in NOTE_FIELDS}
    fields["received_at"] = job_store.when(fields["received_at"])
    wrong = next((k for k, v in fields.items() if v is not None and not isinstance(v, str)), None)
    if wrong:
        return _error(400, f"'{wrong}' must be a string")
    missing = next((k for k in ("thread_id", "received_at", "new_text") if not later.plain(fields[k])), None)
    if missing:
        return _error(400, f"'{missing}' is missing" + (", or is not a time" if missing == "received_at" else ""))
    got = await run_in_threadpool(take_note, fields)
    if isinstance(got, dict):
        log.info("templates/note: %d template(s) of the thread, %d changed, %s, %.1f s", got["templates"], got["changed"],
                 "read" if got["read"] else "kept" if got["templates"] else "nothing stored", time.monotonic() - t0)
    return got


@app.post("/cnc/templates")
async def cnc_templates(request: Request):
    """The same body as /check-json and the same key. Stores each DXF, its record and the facts of the template in the
    job record, and does nothing else: no AI review, no pictures, no email, no chat text. For the templates that came
    before there was a job record. 503 when the server has no job record; 502 when it could not be written."""
    err = _gate(request)
    if err:
        return err
    t0 = time.monotonic()
    got = await _json_request(request)
    if isinstance(got, JSONResponse):
        return got
    items, fields = got
    if not fields["store"]:
        return _error(400, "'store' is false, and this route does nothing but store")
    for name, _, size in items:
        if _ext(name) in ACCEPTED and size > MAX_FILE_BYTES:
            return _error(413, f"{name} is over {MAX_FILE_BYTES // MB} MB")
    body = await run_in_threadpool(store_only, items, fields)
    if isinstance(body, dict):
        log.info("cnc/templates: %d file(s), %d DXF, %d ignored, %.1f s", len(items), len(body["files"]), len(body["ignored"]),
                 time.monotonic() - t0)
    return body


# ----------------------------------------------------------------------------
# the CNC inbox (service/inbox.py): two routes for the courier, two for the automation and the shop
# ----------------------------------------------------------------------------
def _no_store() -> JSONResponse | None:
    if not os.environ.get("JOB_STORE", "").strip():
        return _error(503, "the job record is not configured on the server (no JOB_STORE setting)")
    return None


def _courier_gate(request: Request) -> JSONResponse | None:
    """The courier key, before any of the body is read. It opens the two courier routes and nothing else, and the
    checker key does not open them."""
    problem = inbox.courier_key_problem()
    if problem:
        return _error(503, problem + ", so the courier is refused")
    given = request.headers.get("x-courier-key", "")
    if not hmac.compare_digest(given.encode("utf-8"), os.environ.get("COURIER_KEY", "").encode("utf-8")):
        return _error(401, "missing or wrong X-Courier-Key")
    return _no_store()


def _part(request: Request) -> str:
    """A test upload (X-Courier-Test: 1) goes into its own part of the job record."""
    return "test/" if request.headers.get("x-courier-test", "").strip() == "1" else ""


def _inbox(work):
    """Runs one piece of inbox work on the job record, with 5 seconds at most. Returns its result, or the error to answer
    with: the courier sends again on 429 and 503, and the work gives the same result when it runs twice."""
    try:
        return _store_pool.submit(lambda: work(job_store.open_store())).result(timeout=INBOX_BUDGET_S)
    except StoreTimeout:
        return _error(503, f"the job record took more than {INBOX_BUDGET_S:g} s: send it again")
    except inbox.Refused as exc:
        return _error(exc.status, str(exc))
    except job_store.StoreError as exc:
        return _error(503, "the job record could not be reached: " + str(exc))


@app.post("/cnc/files")
async def cnc_files(request: Request):
    """One file from the courier: the raw bytes as the body. Headers: X-Courier-Key; X-Courier-PC (the PC's name);
    X-File-Name (the name as it is in the folder, UTF-8, percent-encoded); X-File-Sha256 (as the courier worked it out);
    X-File-Mtime (the file's change time); X-File-Initial: 1 for a file that was in the folder on install day;
    X-Courier-Test: 1 for a test upload. Takes .mpf, .dxf and .asd up to 20 MB. Answers with a receipt:
    {"ok": true, "sha256": ..., "new": whether the store did not hold these bytes yet}.
    400 a name or a header it does not take, 401 no key, 413 too big, 422 the bytes are not the ones the SHA-256 was
    made from (nothing is stored), 429 too many uploads from this PC today, 503 no courier key, no job record, or the
    job record cannot be reached."""
    err = _courier_gate(request)
    if err:
        return err
    t0 = time.monotonic()
    h = request.headers
    try:
        pc = inbox.pc_name(h.get("x-courier-pc"))
        name = inbox.file_name(unquote(h.get("x-file-name", ""), errors="strict"))
    except inbox.Refused as exc:
        return _error(exc.status, str(exc))
    except UnicodeDecodeError:
        return _error(400, "X-File-Name is not UTF-8, percent-encoded")
    if name is None or _ext(name) not in inbox.EXTS:
        return _error(400, "the file's name is missing, or it is not a .mpf, .dxf or .asd")
    claimed = h.get("x-file-sha256", "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", claimed):
        return _error(400, "X-File-Sha256 is missing or not a SHA-256")
    mtime = None
    if h.get("x-file-mtime", "").strip():
        mtime = job_store.when(h["x-file-mtime"])
        if mtime is None:
            return _error(400, "X-File-Mtime is not a time")
    length = h.get("content-length", "")
    if length.isdigit() and int(length) > inbox.MAX_FILE_BYTES:
        return _error(413, f"the file is over {inbox.MAX_FILE_BYTES // MB} MB")
    try:
        data = b"".join([chunk async for chunk in _limited(request, inbox.MAX_FILE_BYTES)])
    except _TooBig:
        return _error(413, f"the file is over {inbox.MAX_FILE_BYTES // MB} MB")
    if not data:
        return _error(400, "the file is empty")
    if hashlib.sha256(data).hexdigest() != claimed:
        return _error(422, "the bytes are not the ones the SHA-256 was made from: damaged on the way, send it again")
    initial, part = h.get("x-file-initial", "").strip() == "1", _part(request)
    got = await run_in_threadpool(_inbox, lambda store: inbox.take_file(store, part, pc, name, data, mtime, initial))
    if isinstance(got, JSONResponse):
        return got
    log.info("cnc/files: %s, %d kB, %s%s, %.2f s", got["ext"], len(data) // 1024, "new" if got["new"] else "held already",
             ", test" if part else "", time.monotonic() - t0)
    return {"ok": True, "sha256": got["sha256"], "new": got["new"], "test": bool(part)}


@app.post("/cnc/heartbeat")
async def cnc_heartbeat(request: Request):
    """What the courier sees, about once a minute and right after every batch of uploads. JSON: {"pc", "version",
    "folder", "files": [{"name", "size", "mtime", "sha256", "sent"}], "waiting", "last_error", "settled",
    "initial_done"}. Answers at once with {"ok": true, "resend": [names]}: the files it lists as sent that the job
    record does not hold and, while the shop has a request for older files open, the next 30 names of that request at
    most. The sweep starts right after the answer, in this worker."""
    err = _courier_gate(request)
    if err:
        return err
    t0 = time.monotonic()
    try:
        raw = b"".join([chunk async for chunk in _limited(request, inbox.MAX_BEAT_BYTES)])
    except _TooBig:
        return _error(413, f"the heartbeat is over {inbox.MAX_BEAT_BYTES // MB} MB")
    try:
        body = json.loads(raw)
    except ValueError:
        return _error(400, "the body is not valid JSON")
    part = _part(request)
    got = await run_in_threadpool(_inbox, lambda store: inbox.heartbeat(store, part, body))
    if isinstance(got, JSONResponse):
        return got
    inbox.kick()
    log.info("cnc/heartbeat: %d file(s) listed, %d to send again, %s%s, %.2f s", got["files"], len(got["resend"]),
             "settled" if got["settled"] else "not settled", ", test" if part else "", time.monotonic() - t0)
    return {"ok": True, "resend": got["resend"], "test": bool(part)}


@app.post("/cnc/watch")
async def cnc_watch(request: Request):
    """Called by the automation on a schedule: starts the sweep and the courier watch, and answers at once."""
    err = _auth_error(request) or _no_store()
    if err:
        return err
    inbox.kick(watching=True)
    return {"ok": True, "started": True}


@app.get("/cnc/status")
async def cnc_status(request: Request):
    """The courier's state, the last 20 programs with their counts by level, what is waiting, and the messages that
    could not be delivered; the same for the test uploads under "test"."""
    err = _auth_error(request) or _no_store()
    if err:
        return err
    try:
        return await run_in_threadpool(lambda: inbox.status(job_store.open_store()))
    except job_store.StoreError as exc:
        return _error(503, "the job record could not be reached: " + str(exc))
