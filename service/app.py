"""The template checker as a small web service, for an automation (n8n) that cannot run Python itself.

    GET  /health   {"ok": true, "version": ...}; no key needed
    POST /check    multipart form: files (one or more), subject, email_text, thread_id, message_id;
                   header X-Api-Key must equal the CHECKER_API_KEY setting

Run locally, from the repo root:
    CHECKER_API_KEY=dev-only-key uvicorn service.app:app --port 8000

The request and response are described in docs/ARCHITECTURE.md.

Uploads are untrusted. Only the base name of each file is kept, only drawing, PDF and photo types are taken,
sizes are capped, and the checker runs in its own process with a time limit, inside a temp folder that is
removed after the request. File contents and email text are never logged.
"""
from __future__ import annotations

import base64
import hmac
import html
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
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "checker" / "template_check.py"
EVIDENCE = ROOT / "checker" / "evidence_corners.py"

MB = 1024 * 1024
ACCEPTED = (".dxf", ".pdf", ".jpg", ".jpeg", ".png", ".heic")
MAX_FILE_BYTES = 25 * MB          # one accepted file
MAX_REQUEST_BYTES = 60 * MB       # the whole request body
MAX_PARTS = 50                    # files in one request
MAX_FIELD_BYTES = 1 * MB          # one text field (email_text ...)
TIMEOUT_S = 120                   # one checker or picture run
PARALLEL_CHECKS = 2               # checks running at once in one worker
TELEGRAM_MAX = 3500               # characters
TELEGRAM_FINDINGS = 8             # findings listed per drawing
LISTED = ("CRITICAL", "WARNING", "CHECK")
BETA_LINE = "<i>Beta: checked by code only, no AI review yet.</i>"
CUT_LINE = "… message cut short: the rest is in the full report"
TEXT_FIELDS = ("subject", "email_text", "thread_id", "message_id")

log = logging.getLogger("uvicorn.error")


def _checker_version() -> str:
    m = re.search(r'^VERSION = "([^"]+)"', CHECKER.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "unknown"


VERSION = _checker_version()
app = FastAPI(title="Template checker", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
_slots = threading.BoundedSemaphore(PARALLEL_CHECKS)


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
    """The checker needs TEMPLATER_NAME and the usual system settings, never the service key."""
    return {k: v for k, v in os.environ.items() if k != "CHECKER_API_KEY"}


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


def check_dxf(dxf: Path, email: Path | None) -> tuple[dict | None, str | None]:
    cmd = [sys.executable, "-I", str(CHECKER), str(dxf)] + ([str(email)] if email else []) + ["--json"]
    done, err = _run(cmd, dxf.parent)
    if err:
        return None, "checker " + err
    try:
        return json.loads(done.stdout), None
    except ValueError:
        return None, "checker output could not be read"


def corner_pictures(name: str, dxf: Path, result: dict) -> list[dict]:
    """One corner picture for every piece that has an R6 WARNING."""
    pieces = []
    for f in result["findings"]:
        if f["rule"] == "R6" and f["severity"] == "WARNING" and f["piece"] not in pieces:
            pieces.append(f["piece"])
    stem = os.path.splitext(name)[0]
    out = []
    for k, piece in enumerate(pieces):
        png = dxf.parent / f"corners-{k}.png"
        done, err = _run([sys.executable, "-I", str(EVIDENCE), str(dxf), str(png), piece], dxf.parent)
        if err or not png.exists():
            log.warning("corner picture %s", err or "not written")
            continue
        label = stem if len(pieces) == 1 else f"{stem} - {piece}"
        out.append(dict(name=safe_name(f"{label} corners") + ".png", for_file=name,
                        png_base64=base64.b64encode(png.read_bytes()).decode("ascii")))
    return out


def run_all(uploads: list[UploadFile], fields: dict) -> dict:
    files, ignored, pictures = [], [], []
    with _slots, tempfile.TemporaryDirectory(prefix="tcheck-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        email = None
        if fields["email_text"] is not None:
            email = tmp / "email.txt"
            email.write_text(fields["email_text"], encoding="utf-8", newline="")
        dxfs = []
        for i, up in enumerate(uploads):
            name = safe_name(up.filename)
            if _ext(name) not in ACCEPTED:
                ignored.append(name)
                continue
            path = tmp / f"f{i}" / name          # a folder per file: two uploads with the same name do not clash
            path.parent.mkdir()
            up.file.seek(0)
            with open(path, "wb") as fh:
                shutil.copyfileobj(up.file, fh)
            if _ext(name) == ".dxf":
                dxfs.append((name, path))
        for name, path in dxfs:
            res, err = check_dxf(path, email)
            if err:
                files.append(dict(name=name, ok=False, error=err, job=None, counts=None, findings=[], report=None))
                continue
            files.append(dict(name=name, ok=True, error=None, job=res["job"], counts=res["counts"],
                              findings=res["findings"], report=res["report"]))
            pictures += corner_pictures(name, path, res)
    subject = fields["subject"]
    return dict(version=VERSION, subject=subject, thread_id=fields["thread_id"], message_id=fields["message_id"],
                files=files, ignored=ignored, pictures=pictures,
                telegram_html=telegram_html(subject, files), report_txt=report_txt(subject, files))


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


def telegram_html(subject: str | None, files: list[dict]) -> str:
    head = ["<b>Template check</b>", _e(_short(subject, 200)) if subject and subject.strip() else "<i>(no subject)</i>"]
    body = []
    if not files:
        body.append("No DXF drawing in this email, so nothing was checked.")
    for f in files:
        title = f"<b>{_e(_short(f['name'], 150))}</b>"
        if not f["ok"]:
            body.append(f"{title}: not checked, {_e(_short(f['error'], 200))}")
            continue
        c = f["counts"]
        body.append(f"{title}: " + ", ".join(_plural(c.get(s, 0), s.lower()) for s in LISTED))
        listed = [x for x in f["findings"] if x["severity"] in LISTED]      # already CRITICAL, WARNING, CHECK
        for x in listed[:TELEGRAM_FINDINGS]:
            body.append(_e(_short(f"• [{x['rule']} {x['severity']}] {x['piece']}: {x['title']}", 250)))
        if len(listed) > TELEGRAM_FINDINGS:
            body.append(f"… and {len(listed) - TELEGRAM_FINDINGS} more in the full report")
    # whole lines only, so a tag or an escape is never cut in half
    room = TELEGRAM_MAX - len("\n".join(head + [BETA_LINE])) - len(CUT_LINE) - 2
    out, used = list(head), 0
    for line in body:
        if used + len(line) + 1 > room:
            out.append(CUT_LINE)
            break
        out.append(line)
        used += len(line) + 1
    return "\n".join(out + [BETA_LINE])


def report_txt(subject: str | None, files: list[dict]) -> str:
    bar = "=" * 78
    parts = [f"Template check, checker v{VERSION}" + (f"\nSubject: {subject}" if subject else "")]
    if not files:
        parts.append("No DXF drawing in this email, so nothing was checked.")
    for f in files:
        parts.append(f"{bar}\n{f['name']}\n{bar}\n" + (f["report"] if f["ok"] else f"NOT CHECKED: {f['error']}"))
    return "\n\n".join(parts) + "\n"


# ----------------------------------------------------------------------------
# routes
# ----------------------------------------------------------------------------
@app.get("/health")
def health():
    return {"ok": True, "version": VERSION}


@app.post("/check")
async def check(request: Request):
    err = _auth_error(request)              # before reading the body: no key, no upload
    if err:
        return err
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        return _error(400, "send the files as multipart/form-data")
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_REQUEST_BYTES:
        return _error(413, f"request over {MAX_REQUEST_BYTES // MB} MB")
    t0 = time.monotonic()
    try:
        form = await MultiPartParser(request.headers, _limited(request, MAX_REQUEST_BYTES), max_files=MAX_PARTS,
                                     max_fields=len(TEXT_FIELDS) + 10, max_part_size=MAX_FIELD_BYTES).parse()
    except _TooBig:
        return _error(413, f"request over {MAX_REQUEST_BYTES // MB} MB")
    except MultiPartException as exc:
        return _error(400, f"form could not be read: {exc.message}")
    try:
        uploads = [u for u in form.getlist("files") if isinstance(u, UploadFile)]
        if not uploads:
            return _error(400, "no files: send one or more files in the 'files' field")
        for up in uploads:
            name = safe_name(up.filename)
            if _ext(name) in ACCEPTED and _size(up) > MAX_FILE_BYTES:
                return _error(413, f"{name} is over {MAX_FILE_BYTES // MB} MB")
        fields = {}
        for k in TEXT_FIELDS:
            v = form.get(k)
            fields[k] = v if isinstance(v, str) else None
        body = await run_in_threadpool(run_all, uploads, fields)
    finally:
        await form.close()
    log.info("check: %d file(s), %d DXF, %d ignored, %d picture(s), %.1f s", len(uploads), len(body["files"]),
             len(body["ignored"]), len(body["pictures"]), time.monotonic() - t0)
    return body
