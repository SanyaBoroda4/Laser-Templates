"""The CNC inbox: the files the CNC programmer sends to the saw arrive here, each complete program is checked, and the
shop gets a message about every program of its own that was checked, with the sheet and the report (CNC_POST). The
first-day batch and the older files the shop asks for are summed up in one message each, but a CRITICAL is never quiet:
one saved in the last 14 days, which may not be cut yet, gets its own message, marked as late (Task 43, 2026-12-15).

A courier on the saw's PC uploads every new or changed file (POST /cnc/files) and says about once a minute what it sees
in its folder (POST /cnc/heartbeat). This module is everything behind those two routes, and behind /cnc/watch and
/cnc/status. It keeps all it knows in the job record (service/store.py), so nothing depends on one worker staying alive:

    files/<sha256>                       every file received, once
    programs/<pc>/<program>.json         one per program (the .mpf with a given name from a given PC): the arrivals of its
                                         files, its versions with their results, the claim of the run in hand, and the
                                         findings of the last message about it
    results/<pc>/<program>/<version>.json   the checker's whole answer for one version
    areas/<customer>/<area>.json         the template check's record of an area, to which this side adds `programs` (what
                                         each program holds of its templates) and `stand` (the checklist as of the last
                                         program): what has been cut so far is read from here
    courier/<pc>.json                    the courier's state; courier/<pc>.files.json: the folder as it last listed it
    requests/<pc>/<id>.json              a request of the shop for older files of that folder: each name with its size and
                                         change time, what became of it, and the results of the programs it brought
    outbox/<id>.json                     every message, for ever; state/outbox.json: the ones not delivered yet
    state/pending.json                   the programs with a version that has no result yet
    state/skipped.json                   the programs that were skipped as not the shop's job, for 30 days: they are
                                         looked at again when a template comes in; and, since Task 71, WhatsApp's queue
                                         of every manager's programs (`wa`: what became of each)
    state/whatsapp-scope.json            since when WhatsApp gets every manager's programs (Task 71)
    state/whatsapp-hour.json             when the last reports went to WhatsApp: 20 an hour at most
    state/moraware-files.json            the files of jobs in Moraware that were read (service/others.py)
    index/cut-<pc>.json                  the outlines every checked program of a PC cut (Task 49)
    index/joints-<pc>.json               the mitered and seam edges of its programs (Task 73): who joins whom in a job, and for which
                                         stone each is programmed (Task 74)
    state/recent.json                    the last programs checked, for /cnc/status
    state/sweep.json                     which worker is sweeping
    state/late-request.json              the shop's one-off of Task 43: post the quiet CRITICALs saved since a day
    test/...                             all of the above for test uploads (header X-Courier-Test: 1), which read the real
                                         templates and change no real record

Whose job a program is (the setting CNC_SCOPE, `mine` unless it says `all`): the shop's, when an outline of its layout
fits a template the templater emailed to the shop, or when its file name holds the name of a customer of such a template
of the last 90 days. Every other program is skipped: its files and its version are kept with the reason, nothing is
posted, and no checklist changes.

Every manager's programs (Task 71, 2026-12-21; the setting CNC_SCOPE_WHATSAPP, `all`): a program that is not the shop's
job is checked all the same, for WhatsApp alone, with all that can be found of its job (service/others.py). Telegram's
way is not touched by it: such a program is still skipped there, and its check (`run_other`) waits until nothing for
Telegram is left to do. Only programs that arrive after WhatsApp was switched to every program are taken; at most
WHATSAPP_PER_HOUR reports an hour go there, the rest wait in their order.

A program is ready when its .mpf is stored and either the courier has said its folder is quiet, or 30 seconds have passed
since the last file with that name arrived. The sweep (on every heartbeat and every /cnc/watch) runs the CNC checker on
every ready version that has no result, in a process of its own, and sends what is in the outbox. It gives the same
result however often it runs, and two workers never run it at once.

Older files on request: the courier sends by itself only what was saved in the 30 days before its first day. The shop
can ask for older ones (plan_request, open_request: one request per courier at a time, written into the job record by a
tool on the shop's own PC). The courier needs no change for it: it already sends again any file of its folder that a
heartbeat's answer names. The service hands the requested names out slowly, checks what arrives quietly (but for a
CRITICAL saved in the last 14 days), and posts one summary when the request is through.

Messages go to an n8n webhook (CNC_NOTIFY_URL), which holds the bot's token and posts to the chat. Since Task 68
(2026-12-18) a program's message with a CRITICAL or a WARNING, and "clean now", also go to WhatsApp, in words of their
own (service/whatsapp.py), through a second webhook (CNC_WHATSAPP_URL; not set: WhatsApp is off). Each message goes to
each chat on its own, with its own tries and its own "delivered" (CNC_CHANNELS). Nothing here logs a file name, a
customer's name or file contents: the log has counts, sizes and timings.

No test goes to WhatsApp (Task 77, 2026-12-23): the shop's people read that group. The message of a test upload and that of
a re-post (repost_request) are for Telegram alone, with "[TEST]" in front. `_queue` decides it, and `_send` looks once more.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import logging
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from cnc.words import REPORT_ONLY
from service import others
from service import store as js
from service import whatsapp
from service.review import child_env

ROOT = Path(__file__).resolve().parent.parent
CNC = ROOT / "cnc" / "cnc_check.py"
CLOSEUPS = ROOT / "cnc" / "closeups.py"
log = logging.getLogger("uvicorn.error")

SCHEMA = 1
MB = 1024 * 1024
PARTS = ("", "test/")            # the real records, and the part of the store for test uploads
EXTS = (".mpf", ".dxf", ".asd")
MAX_FILE_BYTES = 20 * MB
MAX_BEAT_BYTES = 8 * MB
MAX_LISTED = 20000               # files in one heartbeat
MAX_RESEND = 200                 # names asked for again in one answer
MAX_UPLOADS_A_DAY = 3000         # from one PC: a courier in a loop is stopped, and the shop is told once
MAX_ASKED = 2000                 # files in one request for older files
HAND_OUT = 30                    # requested names in one heartbeat's answer ...
HAND_EVERY_S = 50                # ... and one such answer a minute at most: about one file every 2 seconds
HAND_TRIES = 3                   # a name handed out this often without arriving is given up
MISS_AFTER_S = 600               # handed out and not arrived after this long is a miss, also while the courier is busy
MISS_MIN_S = 5                   # ... and a courier that says "quiet" is believed only this long after the names went out
DAY_RESERVE = 300                # uploads of the day's limit that a request leaves for the day's own work
KEPT_ASKED = 3                   # the latest requests of a PC whose names still mark an arrival as asked for
MIN_KEY = 32                     # characters of the courier key
READY_AFTER_S = 30               # a program is ready this long after its last file, when the courier has not said "quiet"
CLAIM_S = 300                    # a claim older than this can be taken over (a run, a sweep, a message being sent)
TRIES = 3                        # checks of one version
SHAPES_TIMEOUT_S = 30
CHECK_TIMEOUT_S = 120
KEPT_ARRIVALS = 50               # per file type of one program
KEPT_VERSIONS = 20               # per program
KEPT_RECENT = 50
NOTIFY_TRIES = 5
NOTIFY_WAITS = (0, 60, 300, 1800, 7200)      # seconds before try 1, 2, ... of one message
NOTIFY_TIMEOUT_S = 60           # n8n answers after its last node: the text, the photos and the files are all posted by then
PHOTOS_TIMEOUT_S = 60           # the pictures for the chat (Task 44), drawn in a process of their own
PHOTOS_MAX = 10                  # close-ups in one message (Task 59: every CRITICAL and WARNING, ten at most; the sheet has the rest)
TELEGRAM_PER_MINUTE = 18        # Telegram takes about 20 posts a minute into one group; every photo and file is a post
NOTIFY_SUFFIX = ".n8n.cloud"     # messages, and the checker key with them, go to such a host only (CNC_NOTIFY_HOSTS adds)
NO_TESTS = "a test: tests go to Telegram alone"     # why a test that is found waiting for WhatsApp is closed (Task 77)
CHANNELS = ("telegram", "whatsapp")                 # the chats, in the order a message goes to them (Task 68)
WHATSAPP_TIMEOUT_S = 150        # n8n answers after its last post: the text, the sheet and ten close-ups, 2 s apart
WHATSAPP_WAITS = (0, 300, 900, 1800, 7200)          # seconds after a try ENDED (n8n may still be posting when one is cut off)
WHATSAPP_PER_MINUTE = 20        # posts into the group from the shop's own phone: a message waits to keep under it
WHATSAPP_PER_HOUR = 20          # reports in it (Task 71: with every manager's programs): the rest wait, in their order
SCOPE_STATE = "state/whatsapp-scope.json"   # since when WhatsApp gets every program: {"since", "seen"}
SCOPE_GONE_S = 900               # seen off for longer than this: it was switched off, and a new switch begins (a restart takes two minutes)
HOUR_STATE = "state/whatsapp-hour.json"     # {"sent": [when each report of the last hour began to go]}
SILENT_MIN = 20                  # the courier was heard today and then not for this long
MORNING_MIN = 60                 # ... or not at all by this long after the working day began
NAMED_DAYS = 90                  # a program is told by its name only from the templates that came in within this long
REDECIDE_DAYS = 30               # a skipped program is looked at again, when a template comes in, for this long
LATE_DAYS = 14                   # a program of the first-day batch or asked for, with a CRITICAL, saved this recently: posted on its own
LATE_REQUEST = "state/late-request.json"    # the shop's one-off (Task 43): post every such program saved since a day
REPOST_REQUEST = "state/repost-request.json"   # the shop's one-off (Task 59): check these programs again and post them anew, as tests
TELEGRAM_MAX = 3500
LINES_MAX = 8                    # CRITICAL and WARNING lines in one message
CHECKS_MAX = 3                   # CHECK lines riding along
GROUP_OVER = 3                   # more WARNINGs of one rule than this are one line of a message (Task 73)
JOINTS_TIMEOUT_S = 20            # reading the joints of another program of a job (Task 73) ...
JOINTS_MOST = 6                  # ... of so many at most for one check, ...
JOINTS_BUDGET_S = 30             # ... and none is begun after this long; the others are read for the next check
LEVELS = ("CRITICAL", "WARNING", "CHECK")
MARK = {"CRITICAL": "✗", "WARNING": "!", "CHECK": "?"}
TITLE = "<b>CNC check (beta)</b>"
CLOSING = "<i>Beta: measured by code, no AI. Only this chat gets it.</i>"
C1_TODO = "If a top was moved after the cuts were made, delete the cuts and make them again for the whole slab."
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
HOURS = "Mon-Fri 08:00-17:00"
TZ = "America/New_York"


class Refused(Exception):
    """An upload or a heartbeat the service does not take. `status` is the HTTP answer, the text its `detail`."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


class CheckFailed(Exception):
    """A check that gave no result. Its text is a few plain words for the shop."""


# ---------------------------------------------------------------------------------------------------------------------
# small things: time, names, paths
# ---------------------------------------------------------------------------------------------------------------------
def _t(text) -> datetime | None:
    """A time of the store, to the second (Store.now) or to the microsecond (Store.stamp)."""
    for form in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ"):
        try:
            return datetime.strptime(str(text), form).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None


def _age(store, text) -> float:
    """Seconds since a time of the store; a time that is missing is for ever ago."""
    d = _t(text)
    return float("inf") if d is None else (store.utc() - d).total_seconds()


def _e(text) -> str:
    """Telegram HTML: only & < > need escaping."""
    return html.escape(str(text), quote=False)


def _short(text, n: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def _who() -> str:
    return f"{re.sub(r'[^A-Za-z0-9]', '', socket.gethostname())[:20] or 'worker'}-{os.getpid()}-{secrets.token_hex(3)}"


def pc_name(raw) -> str:
    """The PC's name as the courier gives it: a Windows computer name. Raises Refused(400) for anything else."""
    name = str(raw or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}", name):
        raise Refused(400, "the PC's name is missing or not a computer name")
    return name


def file_name(raw) -> str | None:
    r"""A file's own name from what the courier sent: '..\..\job.mpf' and 'C:\x\job.mpf' -> 'job.mpf'. Spaces, commas,
    apostrophes and letters of any language stay. None when nothing is left. The name is shown in messages and given to
    the checker as the program's name; it never becomes a path of the store (program_key)."""
    name = unicodedata.normalize("NFC", str(raw or "")).replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"^[A-Za-z]:", "", name)                       # 'C:job.mpf'
    name = "".join(ch for ch in name if ch.isprintable() and ch not in '<>:"|?*').strip(" .")
    stem, ext = os.path.splitext(name)
    stem, ext = stem.strip(" ."), ext.lower()
    while len(stem.encode("utf-8")) > 180:                       # a file name of the temp folder: 255 bytes at most
        stem = stem[:-1]
    stem = stem.strip(" .")
    return stem + ext if stem and re.fullmatch(r"\.[a-z0-9]{1,8}", ext) else None


def plain_name(text, ext: str) -> str:
    """A name for a file handed to the chat: plain characters only."""
    s = re.sub(r"[^A-Za-z0-9 ._()+,&'-]", "", unicodedata.normalize("NFKD", str(text)))
    s = re.sub(r" +", " ", s).strip(" .")[:100].strip(" .")
    return (s or "program") + ext


def program_key(stem: str) -> str:
    """The program's name as a path part of the store: readable, and the same for 'Job A' and 'JOB A' (one file on a
    Windows disk)."""
    return f"{js.slug(stem)[:48].strip('-') or 'none'}-{hashlib.sha256(stem.casefold().encode('utf-8')).hexdigest()[:10]}"


def version_id(mpf_sha: str, dxf_sha: str | None) -> str:
    """Each different pair of program and layout is a version of the program."""
    return hashlib.sha256(f"{mpf_sha}:{dxf_sha or ''}".encode("ascii")).hexdigest()[:16]


def current(rec: dict) -> tuple:
    """The newest arrival of each file of a program: (mpf, dxf, asd, the version they make, whether it is from the
    first-day batch). Without a program there is no version."""
    last = {ext: (rows[-1] if rows else None) for ext, rows in (rec.get("files") or {}).items()}
    mpf, dxf, asd = last.get(".mpf"), last.get(".dxf"), last.get(".asd")
    if mpf is None:
        return None, dxf, asd, None, False
    first_day = bool(mpf.get("initial")) and (dxf is None or bool(dxf.get("initial")))
    return mpf, dxf, asd, version_id(mpf["sha256"], dxf["sha256"] if dxf else None), first_day


def asked_by(mpf: dict | None, dxf: dict | None, first_day: bool) -> str | None:
    """The request for older files a version belongs to: its program or its layout arrived because the shop asked for
    it, and neither of the two is the day's own work. Such a version is checked quietly, as the first-day batch is.
    None for every other version."""
    parts = [a for a in (mpf, dxf) if a]
    if mpf is None or first_day or not all(a.get("initial") or a.get("asked") for a in parts):
        return None
    return max((a["asked"] for a in parts if a.get("asked")), default=None)


def area_path(part: str, customer, area) -> str:
    return f"{part}areas/{js.slug(customer)}/{js.slug(area)}.json"


def cut_path(part: str, slug_pc: str) -> str:
    """The outlines every checked program of one PC cut (Task 49), by program: dict(program, sent, version, outlines)."""
    return f"{part}index/cut-{slug_pc}.json"


CUT_KEEP_DAYS = 365          # a program sent longer ago than this leaves the cut index


def joints_path(part: str, slug_pc: str) -> str:
    """The mitered and seam edges of the programs of one PC (Task 73), by program: dict(program, sent, version, joints)."""
    return f"{part}index/joints-{slug_pc}.json"


def save_number(rec: dict, sha: str | None) -> int:
    """Which save of the program this is (Task 73: the sheet's header says "2nd save" from the second on): how many different .mpf files
    of its name had come, one after the other, by the time this one came."""
    rows = [a.get("sha256") for a in (rec.get("files") or {}).get(".mpf") or []]
    return max((k for k, s in enumerate(rows) if s == sha), default=0) + 1


def courier_path(part: str, slug_pc: str) -> str:
    return f"{part}courier/{slug_pc}.json"


def request_path(part: str, slug_pc: str, rid: str) -> str:
    return f"{part}requests/{slug_pc}/{rid}.json"


# ---------------------------------------------------------------------------------------------------------------------
# the settings
# ---------------------------------------------------------------------------------------------------------------------
def courier_key_problem() -> str | None:
    """Why the courier routes are closed, or None when the courier key is fit for use."""
    key = os.environ.get("COURIER_KEY", "")
    if not key.strip():
        return "the courier key is not configured on the server"
    if len(key) < MIN_KEY:
        return f"the courier key on the server is shorter than {MIN_KEY} characters"
    if key == os.environ.get("CHECKER_API_KEY", ""):
        return "the courier key on the server is the same as the checker key"
    return None


def post_all() -> bool:
    """CNC_POST. `all` (the default since 2026-12-15): every checked program of the shop's gets a message, a clean one and
    one saved again unchanged too, so no message a few minutes after a send means the program was not checked.
    `problems`: only a program with a CRITICAL or a WARNING, one saved again with other ones, and "clean now"."""
    return os.environ.get("CNC_POST", "").strip().lower() != "problems"


def scope(chat: str = "telegram") -> str:
    """CNC_SCOPE. `mine` (the default): only the jobs of the templater's emails to the shop are checked and posted, and
    every other program is skipped. `all`: every program is checked and posted.
    WhatsApp may have more (Task 71): CNC_SCOPE_WHATSAPP `all` sends it every manager's programs too; not set, it goes by
    CNC_SCOPE. It never has less than Telegram."""
    everywhere = os.environ.get("CNC_SCOPE", "").strip().lower() == "all"
    if chat == "whatsapp" and os.environ.get("CNC_SCOPE_WHATSAPP", "").strip().lower() == "all":
        return "all"
    return "all" if everywhere else "mine"


def others_on() -> bool:
    """WhatsApp is on and gets every manager's programs, and Telegram only the shop's own jobs."""
    return scope() == "mine" and scope("whatsapp") == "all" and on("whatsapp")


def note_scope(store) -> str | None:
    """Since when WhatsApp gets every manager's programs, as the job record keeps it: the moment a worker with the setting
    first looked. A program that arrived before is never posted there (Task 71: "nothing from the backlog"). None while
    the setting is off.

    Switched off: a worker without the setting notes when it saw that, first and last (`off`). Seen off over more than
    SCOPE_GONE_S, the next worker with the setting begins anew. A shorter stretch is the old copy, which runs on for two
    minutes after a change, and leaves the switch as it was. A quiet evening or night, with no sweep at all, is no switch
    (Dec 22: the gap alone was taken for one, three times one evening, and a program that came in the same sweep as the
    first heartbeat after such a gap would not have been posted)."""
    now = store.now()
    rec = store.get(SCOPE_STATE) or {}
    if not others_on():
        off = rec.get("off") or {}
        if rec.get("since") and (not off or _age(store, off.get("last")) >= SCOPE_GONE_S / 3):

            def seen_off(old):
                if not old or not old.get("since"):
                    return None
                old["off"] = dict(first=(old.get("off") or {}).get("first") or now, last=now)
                return old
            store.update(SCOPE_STATE, seen_off)
        return None
    if rec.get("since") and not rec.get("off") and _age(store, rec.get("seen")) < SCOPE_GONE_S / 3:
        return rec["since"]
    out = {}

    def change(old):
        rec = old or dict(schema=SCHEMA, since=None, seen=None, switches=[])
        off = rec.pop("off", None) or {}
        stretch = (_t(off.get("last")) - _t(off.get("first"))).total_seconds() if _t(off.get("first")) and _t(off.get("last")) else 0.0
        new = not rec.get("since") or stretch > SCOPE_GONE_S
        if new:
            rec["since"] = now
            rec["switches"] = ([*(rec.get("switches") or []), now])[-20:]
        rec["seen"] = now
        out.update(since=rec["since"], new=new)
        return rec
    store.update(SCOPE_STATE, change)
    if out.get("new"):
        store.events([dict(what="whatsapp gets every program", since=now)])
        log.info("cnc whatsapp: every manager's programs from now on")
    return out["since"]


def scope_since(store) -> str | None:
    """What `note_scope` last wrote down, with nothing written: for the status, which is also read on a PC without the service's settings.
    (Dec 22: read there twice, 20 minutes apart, the status itself noted "off" twice, and the service began the switch anew at its next
    start. No program was missed.)"""
    return (store.get(SCOPE_STATE) or {}).get("since") if others_on() else None


def _people() -> tuple:
    """How the deployment names the templater and the shop (the CNC checker's own words: cnc/words.py)."""
    return os.environ.get("TEMPLATER_NAME", "the templater"), os.environ.get("SHOP_NAME", "the shop")


def why_skipped(layout: bool) -> str:
    """The one line a skipped version gets."""
    templater, shop = _people()
    if not layout:
        return "no layout, so the pieces cannot be matched"
    return f"no piece fits a template {templater} sent {shop}, and the file name names none of {shop}'s customers"


def whose(row: dict) -> str:
    """One program of the status in words: the shop's (by shape or by name), skipped (with the reason), or failed."""
    if row.get("failed"):
        return "not checked (the check failed)"
    if row.get("skipped"):
        if isinstance(row.get("other"), dict):       # Task 71
            return f"another manager's: checked for WhatsApp alone ({row['other'].get('posted') or 'nothing to post'})"
        return f"skipped ({row['skipped']})"
    if row.get("mine") in ("shape", "name"):
        return f"{_people()[1]}'s (by {row['mine']})"
    return "checked (every program is: CNC_SCOPE=all)"


def working_hours() -> dict:
    """CNC_HOURS ('Mon-Fri 08:00-17:00') and CNC_TZ ('America/New_York'): dict(days, start, end in minutes of the day,
    tz, text, problem). A setting that cannot be read gives the usual hours and says so in `problem`."""
    from zoneinfo import ZoneInfo

    def read(text):
        m = re.fullmatch(r"([A-Za-z]{3})(?:\s*-\s*([A-Za-z]{3}))?\s+(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", text.strip())
        if not m or m.group(1).lower() not in DAYS or (m.group(2) or m.group(1)).lower() not in DAYS:
            return None
        a, b = DAYS.index(m.group(1).lower()), DAYS.index((m.group(2) or m.group(1)).lower())
        days = set(range(a, b + 1)) if a <= b else set(range(a, 7)) | set(range(0, b + 1))
        start, end = int(m.group(3)) * 60 + int(m.group(4)), int(m.group(5)) * 60 + int(m.group(6))
        return (days, start, end) if 0 <= start < end <= 24 * 60 else None

    problem = None
    text = os.environ.get("CNC_HOURS", "").strip() or HOURS
    got = read(text)
    if got is None:
        problem, text, got = "CNC_HOURS could not be read: the usual hours are used", HOURS, read(HOURS)
    name = os.environ.get("CNC_TZ", "").strip() or TZ
    try:
        tz = ZoneInfo(name)
    except Exception:                                # an unknown zone, or no zone data on this machine
        problem = "CNC_TZ could not be read: " + ("the usual time zone is used" if name != TZ else "the watch is off")
        try:
            tz, name = (ZoneInfo(TZ), TZ) if name != TZ else (None, name)
        except Exception:
            tz = None
    return dict(days=got[0], start=got[1], end=got[2], tz=tz, text=text, zone=name, problem=problem)


def local(store, hours: dict | None = None) -> datetime:
    """The time now where the shop is (UTC when the zone cannot be read)."""
    tz = (hours or working_hours())["tz"]
    return store.utc().astimezone(tz) if tz is not None else store.utc()


def notify_address() -> tuple:
    """(the address messages are posted to, None) or (None, why not): not set, or not an https address on an allowed
    host. The checker key travels with every message, so a typing mistake must not send it somewhere else."""
    return _address("CNC_NOTIFY_URL", "not set: messages wait in the outbox")


def whatsapp_address() -> tuple:
    """CNC_WHATSAPP_URL (Task 68): the webhook of the automation's WhatsApp workflow, by the same rule as CNC_NOTIFY_URL
    and with the same key. (url, None), or (None, why not); not set, WhatsApp is off and nothing waits for it."""
    return _address("CNC_WHATSAPP_URL", "not set: WhatsApp is off")


def channels() -> tuple:
    """CNC_CHANNELS (Task 68): the chats the messages go to, `telegram,whatsapp` by default, so that either can be turned
    off. Returns (the chats, a problem or None). A setting that names no chat this service knows gives the default."""
    raw = os.environ.get("CNC_CHANNELS", "").strip().lower()
    if not raw:
        return list(CHANNELS), None
    words = [w for w in re.split(r"[\s,;]+", raw) if w]
    got = [c for c in CHANNELS if c in words]
    bad = [w for w in words if w not in CHANNELS]
    if not got:
        return list(CHANNELS), f"CNC_CHANNELS names no chat this service knows ({_short(raw, 60)}): both are on"
    return got, (f"CNC_CHANNELS: {_short(', '.join(bad), 60)} not known" if bad else None)


def on(channel: str) -> bool:
    """Whether a chat takes messages now: named in CNC_CHANNELS, and for WhatsApp its address set and allowed.
    (Telegram with no address is on: its messages wait in the outbox, as they always did.)"""
    if channel not in channels()[0]:
        return False
    return channel != "whatsapp" or whatsapp_address()[0] is not None


def _address(setting: str, unset: str) -> tuple:
    url = os.environ.get(setting, "").strip()
    if not url:
        return None, unset
    try:
        parts = urlsplit(url)
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError:
        return None, "refused: the address cannot be read"
    if parts.scheme.lower() != "https":
        return None, "refused: the address is not https"
    if parts.username or parts.password or port not in (None, 443) or not host:
        return None, "refused: the address has a user name, a port or no host"
    extra = [h.strip().lower() for h in os.environ.get("CNC_NOTIFY_HOSTS", "").split(",") if h.strip()]
    if not (host.endswith(NOTIFY_SUFFIX) or host in extra):
        return None, "refused: the host is not an allowed one"
    return url, None


# ---------------------------------------------------------------------------------------------------------------------
# the outbox
# ---------------------------------------------------------------------------------------------------------------------
def queue(store, part: str, mid: str, kind: str, text: str, files=(), event: dict | None = None, wa: dict | None = None,
          only=None, test: bool = False) -> bool:
    """The way every message goes out: through the orchestrator (service/orchestrator.py), which may add its lines to a
    program's message (event: what it needs for that) and then puts it in the outbox. wa: the parts of its WhatsApp
    message (whatsapp.spec), when it has one; only: the chats it may go to; test: a test, as every message of a test
    upload is: "[TEST]" in front, and never for WhatsApp (`_queue`)."""
    from service import orchestrator
    return orchestrator.post(store, part, mid, kind, text, files, event, wa=wa, only=only, test=test)


def _chats(msg: dict) -> list:
    """The chats a message is for. A message from before Task 68 went to Telegram alone."""
    return list(msg.get("channels", ["telegram"]))


def _chat_part(msg: dict, channel: str) -> dict:
    """A chat's part of a message: its tries, last try and error, `delivered`, `gave_up` and claim. Telegram's are the
    message's own fields (as before Task 68); WhatsApp's are under `whatsapp`, with its text, its pictures and `posted`."""
    return msg if channel == "telegram" else (msg.get(channel) or {})


def _done(msg: dict) -> bool:
    """Delivered to every chat it is for."""
    return all(_chat_part(msg, c).get("delivered") for c in _chats(msg))


def is_test(part: str, msg: dict) -> bool:
    """A message that is a test (Task 77): a test upload's, or one marked as a test, in its record or in front of either text."""
    words = (msg.get("text"), (msg.get("whatsapp") or {}).get("text"))
    return bool(part or msg.get("test")) or any(str(t or "").lstrip().startswith("[TEST]") for t in words)


def _queue(store, part: str, mid: str, kind: str, text: str, files=(), wa: dict | None = None, ask: tuple | None = None,
           only=None, test: bool = False) -> bool:
    """Puts a message in the outbox, once: a second call with the same id adds nothing. Returns whether it was new.
    files: dict(kind: "slab", "photo", "picture" or "report", sha256, name, caption) each, the bytes already in the store.
    Task 68: the chats it goes to are decided here, once (`channels`): Telegram when CNC_CHANNELS names it; WhatsApp
    when the message has WhatsApp parts (wa), CNC_CHANNELS names it and its address is set; `only` narrows them. Its
    WhatsApp text is written here (ask: the orchestrator's question, when it has one) and kept with its pictures.
    Task 77: a test (test, and everything in the test part) is for Telegram alone, whatever else is asked for."""
    path = f"{part}outbox/{mid}.json"
    test = bool(part) or bool(test)
    chats = [c for c in CHANNELS if on(c) and (only is None or c in only) and (c != "whatsapp" or (wa is not None and not test))]
    msg = dict(schema=SCHEMA, id=mid, kind=kind, test=test, created=store.now(), text=("[TEST] " if test else "") + text,
               files=list(files), tries=0, last_try=None, last_error=None, delivered=None, gave_up=False, claim=None, channels=chats)
    if "whatsapp" in chats:
        words, media = whatsapp.message(wa, ask)             # the close-ups of the lines the text has room for (Task 73)
        msg["whatsapp"] = dict(text=words, media=media, tries=0, last_try=None,
                               last_error=None, delivered=None, gave_up=False, claim=None, posted=0)
    new = store.put_new(path, msg)
    if not new:
        msg = store.get(path) or msg
        if _done(msg):
            return False
    if not _chats(msg):                              # no chat takes it (one turned off): kept, waits for nothing
        return new

    def add(old):
        rec = old or dict(schema=SCHEMA, waiting=[])
        if mid in rec["waiting"]:
            return None
        rec["waiting"].append(mid)
        return rec
    store.update(f"{part}state/outbox.json", add)
    return new


def send_to_n8n(url: str, payload: dict) -> tuple:
    """Posts one message to the n8n webhook, with the checker key n8n already holds. Returns (delivered, a few words
    when not). Delivered means n8n answered 200 after its last node. A redirect is never followed."""
    import httpx
    key = os.environ.get("CHECKER_API_KEY", "")
    if not key.strip():
        return False, "no checker key on the server"
    try:
        r = httpx.post(url, json=payload, headers={"X-Api-Key": key}, timeout=NOTIFY_TIMEOUT_S, follow_redirects=False)
    except httpx.HTTPError as exc:
        return False, f"no answer from n8n ({type(exc).__name__})"
    return (True, None) if r.status_code == 200 else (False, f"n8n answered {r.status_code}")


NOTIFY = send_to_n8n             # the tests put a stand-in here


def send_to_whatsapp(url: str, payload: dict) -> tuple:
    """Posts one message to the automation's WhatsApp webhook (Task 68), with the checker key. Returns (delivered, a few
    words when not, how many of its posts have gone in all, or None when the answer does not say). The automation
    answers after its last post: {"ok", "sent", "total"}; it stops at the first post that fails, and begins a try again
    at the first that did not go (`from`), so the group never gets the same picture twice. A redirect is never followed."""
    import httpx
    key = os.environ.get("CHECKER_API_KEY", "")
    if not key.strip():
        return False, "no checker key on the server", None
    try:
        r = httpx.post(url, json=payload, headers={"X-Api-Key": key}, timeout=WHATSAPP_TIMEOUT_S, follow_redirects=False)
    except httpx.HTTPError as exc:
        return False, f"no answer from n8n ({type(exc).__name__})", None
    if r.status_code != 200:
        return False, f"n8n answered {r.status_code}", None
    try:
        got = r.json()
        sent, total = int(got.get("sent")), int(got.get("total") or payload.get("total"))
    except (ValueError, TypeError, AttributeError):
        return False, "n8n's answer could not be read", None
    if got.get("ok") is True and sent >= total:
        return True, None, sent
    return False, _short(f"{sent} of {total} posts went" + (f": {got.get('error')}" if got.get("error") else ""), 200), sent


WA_NOTIFY = send_to_whatsapp     # the tests put a stand-in here


def _payload(store, part: str, msg: dict) -> dict:
    """What n8n gets, in the order the chat gets it (Task 79): `slab`, the photo of the whole slab, with the text as its caption when it fits, else
    the text right after it; `photos`, the close-ups (Task 44); then the sheet (`pictures`) and the full report as files. A workflow that knows
    no `slab` posts the rest as before, and so does the new one for a message without it."""
    slab, photos, pictures, report = None, [], [], None
    for f in msg.get("files") or []:
        data = store.file(f["sha256"], part)
        if data is None:
            continue
        item = dict(name=f["name"], caption=f.get("caption") or f["name"], content_base64=base64.b64encode(data).decode("ascii"))
        if f["kind"] == "slab":                      # the first thing in the chat, so a test says so here too
            slab = dict(item, caption=("[TEST] " if msg.get("test") else "") + item["caption"])
        elif f["kind"] == "photo":
            photos.append(item)
        elif f["kind"] == "picture":
            pictures.append(item)
        else:
            report = item
    return dict(id=msg["id"], kind=msg["kind"], test=bool(msg.get("test")), text=msg["text"], **({"slab": slab} if slab else {}), photos=photos,
                pictures=pictures, report=report)


SLEEP = time.sleep               # the tests put stand-ins here
CLOCK = time.monotonic


def _posts(msg: dict) -> int:
    """How many posts a message makes in the chat: its text, and each of its photos and files."""
    return 1 + len(msg.get("files") or [])


def _wa_posts(msg: dict) -> int:
    """The WhatsApp posts of a message still to go (Task 68): its text and each picture, less those that went before."""
    wa = msg.get("whatsapp") or {}
    return max(1, 1 + len(wa.get("media") or []) - int(wa.get("posted") or 0))


def _pace(recent: list, msg: dict, beat=None, n: int | None = None, limit: int = TELEGRAM_PER_MINUTE, busy=None) -> bool:
    """A message waits until it keeps the posts of the last minute under `limit` (recent: (when, how many) of the
    messages sent so far in this round). For Telegram only a message with photos waits: Telegram refuses more than
    about 20 a minute, and a message refused half way is sent again whole. For WhatsApp (Task 68) every message, n its
    posts, under WHATSAPP_PER_MINUTE: they come from the shop's own phone. busy (Task 71): asked while it waits; it stops
    waiting when that says yes. Returns whether the message may go now."""
    if n is None:
        if not any(f.get("kind") in ("slab", "photo") for f in msg.get("files") or []):
            return True
        n = _posts(msg)
    while True:
        now = CLOCK()
        recent[:] = [(t, k) for t, k in recent if now - t < 60.0]
        if not recent or sum(k for _, k in recent) + n <= limit:
            return True
        if busy is not None and busy():
            return False
        if beat is not None:
            beat()
        SLEEP(min(10.0, max(0.5, 60.0 - (now - recent[0][0]))))


def _due(store, s: dict, who: str, waits: tuple) -> bool:
    """Whether a chat's part of a message may be tried now: not delivered or given up, not claimed by another worker,
    and the wait after its last try is over (a part with all its tries used is taken, to be marked as given up)."""
    if s.get("delivered") or s.get("gave_up"):
        return False
    c = s.get("claim") or {}
    if c.get("by") not in (None, who) and _age(store, c.get("at")) < CLAIM_S:
        return False
    return not s.get("tries") or s["tries"] >= NOTIFY_TRIES or _age(store, s.get("last_try")) >= waits[min(s["tries"], len(waits) - 1)]


def _send(store, part: str, path: str, chat: str, url: str, who: str, done: dict, beat=None) -> tuple:
    """One try of one message in one chat: claim it there, send it, note what came of it. Returns (the message as it
    is now, whether it went). Telegram gets the message (_payload); WhatsApp its own text and pictures
    (whatsapp.payload), from the first post that has not gone. A test that waits for WhatsApp all the same (a service from
    before Task 77 put it there) is closed with the reason, and not sent."""
    waits = NOTIFY_WAITS if chat == "telegram" else WHATSAPP_WAITS
    st = {}

    def claim(old):
        st.clear()
        s = _chat_part(old, chat) if old else {}
        if s and chat == "whatsapp" and is_test(part, old):
            if s.get("delivered") or s.get("gave_up"):
                return None
            s.update(gave_up=True, claim=None, last_error=NO_TESTS)
            st["closed"] = True
            return old
        if not s or not _due(store, s, who, waits):
            return None
        if s["tries"] >= NOTIFY_TRIES:
            s["gave_up"] = True
            return old
        s["tries"] += 1
        s["last_try"] = store.now()
        s["claim"] = dict(by=who, at=store.now())
        st["go"] = True
        return old
    msg, _ = store.update(path, claim)
    if st.get("closed"):
        log.warning("cnc message to whatsapp: a test, closed and not sent")
        store.events([dict(what="message not sent to whatsapp", message=msg.get("id") or path, why=NO_TESTS)], part)
    if not st.get("go"):
        return msg or {}, False
    if beat is not None:
        beat()
    t0 = time.monotonic()
    sent = None
    try:
        if chat == "telegram":
            ok, why = NOTIFY(url, _payload(store, part, msg))
        else:
            ok, why, sent = WA_NOTIFY(url, whatsapp.payload(store, part, msg))
    except Exception as exc:                         # a message that cannot be sent stays in the outbox
        ok, why = False, f"the message could not be sent ({type(exc).__name__})"

    def close(old):
        if old is None:
            return None
        s = _chat_part(old, chat)
        s["claim"] = None
        if chat == "whatsapp":
            total = 1 + len(s.get("media") or [])
            if sent is not None:
                s["posted"] = max(int(s.get("posted") or 0), min(int(sent), total))
            s["last_try"] = store.now()              # its waits count from the end of a try (n8n may post on after a cut)
        if ok:
            s["delivered"], s["last_error"] = store.now(), None
        else:
            s["last_error"] = _short(why, 200)
            s["gave_up"] = s["tries"] >= NOTIFY_TRIES
        return old
    msg, _ = store.update(path, close)
    msg = msg or {}
    s = _chat_part(msg, chat)
    done["sent" if ok else "not_sent"] += 1
    if chat == "telegram":
        log.info("cnc message: %s, try %d, %.1f s", "delivered" if ok else "not delivered", s.get("tries") or 0, time.monotonic() - t0)
        extra = {}
    else:
        log.info("cnc message to whatsapp: %s, try %d, %d of %d posts, %.1f s", "delivered" if ok else "not delivered", s.get("tries") or 0,
                 int(s.get("posted") or 0), 1 + len(s.get("media") or []), time.monotonic() - t0)
        extra = dict(channel=chat, posted=int(s.get("posted") or 0))
    store.events([dict(what="message delivered" if ok else "message not delivered", message=msg.get("id") or path, tries=s.get("tries"),
                       **extra, **({} if ok else {"why": _short(why, 200)}))], part)
    return msg, ok


def _hour_wait(store) -> float:
    """Seconds until WhatsApp may get another report: 0 while fewer than WHATSAPP_PER_HOUR went in the last hour."""
    ages = sorted(_age(store, t) for t in (store.get(HOUR_STATE) or {}).get("sent") or [])
    ages = [a for a in ages if a < 3600.0]
    return 0.0 if len(ages) < WHATSAPP_PER_HOUR else max(1.0, 3600.0 - ages[WHATSAPP_PER_HOUR - 1])


def _hour_count(store) -> None:
    now = store.now()
    store.update(HOUR_STATE, lambda old: dict(schema=SCHEMA, sent=[t for t in (old or {}).get("sent") or [] if _age(store, t) < 3600.0] + [now]))


def deliver(store, part: str, who: str, done: dict, beat=None, chats=CHANNELS, busy=None) -> bool:
    """Sends every message of the outbox that has not been delivered, to each chat it is for on its own (Task 68): five
    tries at most in each, further and further apart, and a chat that fails never makes another one post it again. A
    message is claimed in a chat before it is sent there, so two workers never send the same one. beat: called before
    each message, so a sweep that is waiting for n8n is not taken for dead. A chat turned off since (CNC_CHANNELS, or
    WhatsApp's address taken away) is waited for no more; Telegram with no address set waits, as it always did.

    Task 71: all of Telegram's messages first, then WhatsApp's. chats: only these now. busy: asked before each WhatsApp
    message; when it says yes (something for Telegram came in) the rest wait, and this returns True. No more than
    WHATSAPP_PER_HOUR reports an hour begin to go to WhatsApp; the rest wait, in their order, for `later`. A test never
    waits for WhatsApp (Task 77): `_send` closes it at once, before the hour and the minute are looked at."""
    waiting = list((store.get(f"{part}state/outbox.json") or {}).get("waiting") or [])
    if not waiting:
        return False
    urls = dict(telegram=notify_address()[0], whatsapp=whatsapp_address()[0])
    live = {c: on(c) for c in CHANNELS}
    gone, cut, soon = [], False, []
    # the minute's posts: Telegram's of this round, WhatsApp's of every round of this worker (its messages are many now)
    recent = dict(telegram=[], whatsapp=store.__dict__.setdefault("_whatsapp_posts", []))
    last = {}
    for chat in (c for c in CHANNELS if c in chats):
        for mid in waiting:
            if mid in gone:
                continue
            path = f"{part}outbox/{mid}.json"
            msg = last[mid] = store.get(path)
            if msg is None or _done(msg):
                gone.append(mid)
                continue
            if chat not in _chats(msg) or not live.get(chat) or urls.get(chat) is None:
                continue
            s = _chat_part(msg, chat)
            if chat == "whatsapp" and is_test(part, msg):
                last[mid], _ = _send(store, part, path, chat, urls[chat], who, done, beat)
                continue
            waits = NOTIFY_WAITS if chat == "telegram" else WHATSAPP_WAITS
            if not s or not _due(store, s, who, waits):
                if chat == "whatsapp" and s and not s.get("delivered") and not s.get("gave_up"):
                    soon.append(max(1.0, waits[min(int(s.get("tries") or 0), len(waits) - 1)] - _age(store, s.get("last_try"))))
                continue
            fresh = chat == "whatsapp" and not int(s.get("posted") or 0)
            if chat == "telegram":
                _pace(recent[chat], msg, beat)
            else:
                hold = _hour_wait(store) if fresh else 0.0
                if hold:                             # the hour is full: this one and all behind it wait
                    soon.append(hold)
                    break
                if (busy is not None and busy()) or not _pace(recent[chat], msg, beat, n=_wa_posts(msg), limit=WHATSAPP_PER_MINUTE, busy=busy):
                    cut = True
                    break
            before = _wa_posts(msg) if chat == "whatsapp" else _posts(msg)
            msg, ok = _send(store, part, path, chat, urls[chat], who, done, beat)
            last[mid] = msg
            if ok:
                recent[chat].append((CLOCK(), before))
            if chat == "whatsapp":
                s = _chat_part(msg, chat)
                if fresh and (ok or int(s.get("posted") or 0)):
                    _hour_count(store)
                if not ok and not s.get("gave_up"):
                    soon.append(float(waits[min(int(s.get("tries") or 0), len(waits) - 1)]))

    def over(msg: dict, c: str) -> bool:
        """Nothing is left to do in this chat: it has the message, it is turned off, or the message was a test and is closed there."""
        s = _chat_part(msg, c)
        return bool(s.get("delivered")) or not live.get(c) or (c == "whatsapp" and bool(s.get("gave_up")) and is_test(part, msg))
    for mid, msg in last.items():
        if msg and mid not in gone and all(over(msg, c) for c in _chats(msg)):
            gone.append(mid)
    if soon:
        later(min(soon))
    if gone:
        def drop(old):
            if old is None:
                return None
            old["waiting"] = [m for m in old["waiting"] if m not in gone]
            return old
        store.update(f"{part}state/outbox.json", drop)
    return cut


# ---------------------------------------------------------------------------------------------------------------------
# an upload
# ---------------------------------------------------------------------------------------------------------------------
def _new_courier(pc: str, slug_pc: str) -> dict:
    return dict(schema=SCHEMA, pc=pc, slug=slug_pc, first_heard=None, heard=None, version=None, folder=None, files=0, sent=0,
                waiting=0, last_error=None, settled=False, settled_at=None, initial_done=False, initial_results={},
                initial_summary=None, uploads=dict(date=None, count=0, told=None), listing=dict(digest=None, date=None, missing=0),
                alert=None, request=None, asked=[], summaries_due=[])


_ASKED = {}                      # (part, pc, request) -> {name: (size, change time)}: what a request asked for never changes
_ASKED_LOCK = threading.Lock()


def _asked(store, part: str, slug_pc: str, rids, name: str, size: int, mtime: str | None) -> str | None:
    """The request this upload answers: the PC's latest requests for older files are looked through for a file of this
    name that is still as it was when it was asked for (the same size and change time). Anything else is the day's own
    work: None."""
    if mtime is None:
        return None
    for rid in rids or []:
        key = (part, slug_pc, rid)
        with _ASKED_LOCK:
            names = _ASKED.get(key)
        if names is None:
            req = store.get(request_path(part, slug_pc, rid))
            if req is None:
                continue
            names = {n: (f.get("size"), f.get("mtime")) for n, f in (req.get("files") or {}).items()}
            with _ASKED_LOCK:
                if len(_ASKED) >= 16:
                    _ASKED.clear()
                _ASKED[key] = names
        if names.get(name) == (size, mtime):
            return rid
    return None


def take_file(store, part: str, pc: str, name: str, data: bytes, mtime: str | None, initial: bool) -> dict:
    """Stores one file from the courier and notes its arrival in its program's record. The same bytes twice are one file
    and one arrival. Returns the receipt. Raises Refused(429) past the day's limit for one PC."""
    t0 = time.monotonic()
    stem, ext = os.path.splitext(name)
    slug_pc, key = js.slug(pc), program_key(stem)
    pk = f"{slug_pc}/{key}"
    now, stamp, today = store.now(), store.stamp(), local(store).date().isoformat()
    seen = {}

    def count(old):
        rec = old or _new_courier(pc, slug_pc)
        up = dict(rec.get("uploads") or {})
        if up.get("date") != today:
            up = dict(date=today, count=0, told=None)
        seen.update(over=up["count"] >= MAX_UPLOADS_A_DAY, told=up.get("told") == today, asked=list(rec.get("asked") or []))
        if not seen["over"]:
            up["count"] += 1
        rec["uploads"] = up
        return rec
    store.update(courier_path(part, slug_pc), count)
    if seen["over"]:
        if not seen["told"]:
            queue(store, part, f"courier-{slug_pc}-flood-{today}", "courier",
                  f"<b>The courier on {_e(pc)} sent more than {MAX_UPLOADS_A_DAY:,} files today.</b> The rest are refused until tomorrow.")

            def told(old):
                if old is None or (old.get("uploads") or {}).get("date") != today:
                    return None
                old["uploads"]["told"] = today
                return old
            store.update(courier_path(part, slug_pc), told)
        raise Refused(429, f"more than {MAX_UPLOADS_A_DAY} uploads from this PC today")
    sha, new = store.put_file(data, part)
    try:
        asked = _asked(store, part, slug_pc, seen.get("asked"), name, len(data), mtime)  # an older file the shop asked for
    except js.StoreError:
        raise                                        # the job record cannot be read: the courier sends the file again
    except Exception as exc:                         # a fault in a request must never cost an upload
        log.warning("cnc file: not looked up among the requested ones (%s)", type(exc).__name__)
        asked = None
    note = {}

    def arrive(old):
        note.clear()
        rec = old or dict(schema=SCHEMA, pc=pc, name=stem, key=key, files={}, versions={}, last_arrival=None, decided=None,
                          decisions=0, posted=None, claim=None, areas=[])
        rows = rec["files"].setdefault(ext, [])
        note["arrival"] = not (rows and rows[-1]["sha256"] == sha)
        if note["arrival"]:
            rows.append(dict(sha256=sha, size=len(data), name=name, mtime=mtime, at=now, initial=bool(initial),
                             **({"asked": asked} if asked else {})))
            del rows[:-KEPT_ARRIVALS]
            rec["last_arrival"] = stamp
        note["rec"] = rec
        return rec
    store.update(f"{part}programs/{pk}.json", arrive)
    rec = note["rec"]
    mpf, dxf, _, v, first_day = current(rec)
    if mpf is not None and rec.get("decided") != v:      # a version with no result: it waits for its check
        rid = asked_by(mpf, dxf, first_day)
        entry = dict(pc=slug_pc, key=key, version=v, last_arrival=rec["last_arrival"], mtime=mpf.get("mtime") or mpf["at"], initial=first_day,
                     **({"asked": rid} if rid else {}))

        def wait(old):
            pend = old or dict(schema=SCHEMA, programs={})
            if pend["programs"].get(pk) == entry:
                return None
            pend["programs"][pk] = entry
            return pend
        store.update(f"{part}state/pending.json", wait)
    if note["arrival"]:
        store.events([dict(what="cnc file arrived", sha256=sha, size=len(data), ext=ext, name=name, pc=slug_pc, program=key,
                           new_file=new, initial=bool(initial))], part)
    return dict(sha256=sha, new=new, arrival=note["arrival"], size=len(data), ext=ext, seconds=round(time.monotonic() - t0, 2))


# ---------------------------------------------------------------------------------------------------------------------
# a heartbeat
# ---------------------------------------------------------------------------------------------------------------------
def _listing(body: dict) -> tuple:
    """The files of a heartbeat as the store keeps them, and the name each was sent under (asked for again by it)."""
    files = body.get("files")
    if files is None:
        files = []
    if not isinstance(files, list) or len(files) > MAX_LISTED:
        raise Refused(400, f"'files' must be a list of at most {MAX_LISTED} files")
    rows, raw = [], {}
    for f in files:
        if not isinstance(f, dict) or not isinstance(f.get("name"), str):
            raise Refused(400, "each of 'files' needs a 'name'")
        name = file_name(f["name"])
        if name is None or os.path.splitext(name)[1] not in EXTS:
            continue
        sha = str(f.get("sha256") or "").lower()
        sha = sha if re.fullmatch(r"[0-9a-f]{64}", sha) else None
        size = f.get("size")
        rows.append(dict(name=name, size=int(size) if isinstance(size, (int, float)) and not isinstance(size, bool) and size >= 0 else None,
                         mtime=js.when(f.get("mtime")), sha256=sha, sent=bool(f.get("sent")) and sha is not None))
        raw.setdefault(name, f["name"])
    rows.sort(key=lambda r: (r["name"].casefold(), r["name"]))
    return rows, raw


def heartbeat(store, part: str, body: dict) -> dict:
    """Stores what the courier says about itself and its folder. Returns the names of the files it lists as sent that the
    store does not hold: the courier sends those again, so the two sides cannot drift apart. The first heartbeat ever
    from a PC, and the first after the shop was told that the courier is silent, each put one message in the outbox."""
    t0 = time.monotonic()
    if not isinstance(body, dict):
        raise Refused(400, "the body must be a JSON object")
    pc = pc_name(body.get("pc"))
    slug_pc = js.slug(pc)
    rows, raw = _listing(body)
    now, stamp, today = store.now(), store.stamp(), local(store).date().isoformat()
    digest = hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    path = courier_path(part, slug_pc)
    old = store.get(path) or {}
    was = old.get("listing") or {}
    resend, missing, have = [], int(was.get("missing") or 0), None
    if was.get("digest") != digest or was.get("date") != today or missing:
        # which of the files it calls sent does the store hold? Those found before are asked for again once a day only.
        files_path = f"{part}courier/{slug_pc}.files.json"
        before = store.get(files_path) or {}
        known = set(before.get("verified") or []) if was.get("date") == today else set()
        sent = {r["sha256"] for r in rows if r["sent"]}
        have = (known & sent) | store.have(sent - known, part)
        lost = sent - have
        resend = [raw[r["name"]] for r in rows if r["sent"] and r["sha256"] in lost][:MAX_RESEND]
        missing = len(lost)
        store.b.write(files_path, js._dump(dict(schema=SCHEMA, at=now, digest=digest, files=rows, verified=sorted(have))))
    older = []
    if old.get("request"):                           # the shop asked for older files: the next names, after the lost ones
        try:
            older = [n for n in _hand_out(store, part, slug_pc, old, rows, raw, body, have, today) if n not in resend]
        except Exception as exc:                     # a fault in a request must never cost the day's own work its heartbeat
            log.warning("cnc heartbeat: the request for older files was left alone (%s)", type(exc).__name__)
        resend = resend + older
    said = {}

    def change(old):
        said.clear()
        rec = old or _new_courier(pc, slug_pc)
        said["first"] = not rec.get("heard")
        rec.update(pc=pc, heard=now, first_heard=rec.get("first_heard") or now, version=_short(body.get("version") or "", 40) or None,
                   folder=_short(body.get("folder") or "", 300) or None, files=len(rows), sent=sum(1 for r in rows if r["sent"]),
                   waiting=int(body["waiting"]) if isinstance(body.get("waiting"), int) and not isinstance(body.get("waiting"), bool) else 0,
                   last_error=_short(body.get("last_error") or "", 300) or None, settled=body.get("settled") is True,
                   initial_done=bool(rec.get("initial_done")) or body.get("initial_done") is True,
                   listing=dict(digest=digest, date=today, missing=missing))
        if rec["settled"]:
            rec["settled_at"] = stamp                # to the microsecond: a file that comes right after is not covered by it
        alert = rec.get("alert")
        if alert and not alert.get("back"):
            alert["back"] = now
            said["back"] = alert["date"]
        return rec
    rec, _ = store.update(path, change)
    events = []
    if said.get("first"):
        queue(store, part, f"courier-{slug_pc}-online", "courier",
              f"<b>Courier online</b> on {_e(pc)}: watching {_e(rec.get('folder') or 'a folder it did not name')}, "
              f"{len(rows)} file{'' if len(rows) == 1 else 's'}.")
        events.append(dict(what="courier online", pc=slug_pc, files=len(rows)))
    if said.get("back") and not part:
        queue(store, part, f"courier-{slug_pc}-back-{said['back']}", "courier", f"The courier on {_e(pc)} is back.")
        events.append(dict(what="courier back", pc=slug_pc))
    if len(resend) > len(older):
        events.append(dict(what="files asked for again", pc=slug_pc, files=len(resend) - len(older)))
    if older:
        events.append(dict(what="older files handed out", pc=slug_pc, request=old["request"], files=len(older)))
    store.events(events, part)
    return dict(resend=resend, older=len(older), files=len(rows), settled=rec["settled"], seconds=round(time.monotonic() - t0, 2))


# ---------------------------------------------------------------------------------------------------------------------
# older files on request
# ---------------------------------------------------------------------------------------------------------------------
def _stem(name: str) -> str:
    return os.path.splitext(name)[0].casefold()


def _pick_courier(store, part: str, pc: str | None) -> dict:
    """The courier a request is for: the one named, or the only one there is."""
    couriers = _couriers(store, part)
    if pc:
        found = [c for c in couriers if c.get("slug") == js.slug(pc)]
        if not found:
            raise Refused(404, f"no courier on a PC named {pc} has been heard from")
        return found[0]
    if not couriers:
        raise Refused(404, "no courier has been heard from yet")
    if len(couriers) > 1:
        raise Refused(400, "more than one courier is known: name the PC (" + ", ".join(sorted(str(c.get("pc")) for c in couriers)) + ")")
    return couriers[0]


def plan_request(store, part: str, pc: str | None, first: str, last: str | None = None, text: str | None = None) -> dict:
    """What a request for older files would ask a courier for. Writes nothing.

    From the courier's last listing of its folder: every program with a file last changed from the day `first` to the
    day `last` (both in the shop's time zone, `last` today when not given) and, when `text` is given, with it in the
    name; of each such program all its files (.mpf, .dxf, .asd). Left out: what the job record holds already (the same
    SHA-256, or the same name, size and change time), what was saved since the courier's first heartbeat (the courier
    sends that by itself), and what it can never send (empty, or over 20 MB).

    Returns a dict: `files` (name, size, mtime: the oldest first), `programs`, `bytes`, `oldest`, `newest`, the counts
    of what was left out, and `problem`: None, or in plain words why this cannot be opened as a request."""
    from datetime import date as _date, time as _time
    rec = _pick_courier(store, part, pc)
    slug_pc = rec["slug"]
    hours = working_hours()
    tz = hours["tz"] or timezone.utc
    try:
        d0 = _date.fromisoformat(str(first))
        d1 = _date.fromisoformat(str(last)) if last else local(store, hours).date()
    except ValueError:
        raise Refused(400, "a day is written as YYYY-MM-DD") from None
    if d1 < d0:
        raise Refused(400, "the last day is before the first")
    iso = lambda d: datetime.combine(d, _time.min, tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")     # noqa: E731
    start, end = iso(d0), iso(d1 + timedelta(days=1))
    listing = store.get(f"{part}courier/{slug_pc}.files.json") or {}
    rows = [r for r in listing.get("files") or [] if isinstance(r, dict) and isinstance(r.get("name"), str)]
    needle = " ".join(str(text or "").casefold().split())
    by_stem = {}
    for r in rows:
        by_stem.setdefault(_stem(r["name"]), []).append(r)
    wanted = [r for stem, group in by_stem.items()
              if any(r.get("mtime") and start <= r["mtime"] < end and (not needle or needle in " ".join(r["name"].casefold().split())) for r in group)
              for r in group]
    first_heard = rec.get("first_heard") or ""
    shas = {r["sha256"] for r in wanted if r.get("sent") and r.get("sha256")}
    have = store.have(shas, part) if shas else set()
    there = set(store.b.names(f"{part}programs/{slug_pc}/"))
    arrived = {}                                     # by program: the (name, size, change time) of every arrival it has
    files, held, later, unknown, cannot = [], 0, 0, 0, []
    for r in sorted(wanted, key=lambda r: (r.get("mtime") or "", r["name"].casefold(), r["name"])):
        name, size, mtime = r["name"], r.get("size"), r.get("mtime")
        if not isinstance(size, int) or not mtime:
            unknown += 1
            continue
        key = program_key(os.path.splitext(name)[0])
        if key not in arrived:
            path = f"{part}programs/{slug_pc}/{key}.json"
            prog = store.get(path) if path in there else None
            arrived[key] = {(a.get("name"), a.get("size"), a.get("mtime")) for group in ((prog or {}).get("files") or {}).values() for a in group}
        if (r.get("sent") and r.get("sha256") in have) or (name, size, mtime) in arrived[key]:
            held += 1
        elif first_heard and mtime >= first_heard:
            later += 1
        elif size == 0 or size > MAX_FILE_BYTES:
            cannot.append(name)
        else:
            files.append(dict(name=name, size=size, mtime=mtime))
    up = rec.get("uploads") or {}
    today = local(store, hours).date().isoformat()
    plan = dict(pc=rec.get("pc"), slug=slug_pc, part=part, first=d0.isoformat(), last=d1.isoformat(), name=needle or None, zone=hours["zone"],
                listed=len(rows), listing_at=listing.get("at"), heard=rec.get("heard"), first_heard=rec.get("first_heard"),
                initial_done=bool(rec.get("initial_done")), open=rec.get("request"), files=files,
                programs=len({_stem(f["name"]) for f in files}), bytes=sum(f["size"] for f in files),
                oldest=files[0]["mtime"] if files else None, newest=files[-1]["mtime"] if files else None,
                held=held, later=later, unknown=unknown, cannot=cannot,
                uploads_today=int(up.get("count") or 0) if up.get("date") == today else 0, problem=None)
    if not rows:
        plan["problem"] = "the courier has not listed its folder yet"
    elif plan["open"]:
        plan["problem"] = "a request for this courier is open already: wait until it is through, or cancel it"
    elif not plan["initial_done"]:
        plan["problem"] = "the courier is still sending its first-day files: ask again when they are through"
    elif not files:
        plan["problem"] = "there is nothing to ask for: no file of that range is missing in the job record"
    elif len(files) > MAX_ASKED:
        plan["problem"] = f"{len(files):,} files are more than the {MAX_ASKED:,} one request may hold: ask for a shorter range"
    return plan


def open_request(store, part: str, plan: dict, by: str) -> dict:
    """Writes a plan (plan_request) into the job record as the courier's one open request. Raises Refused(409) when the
    plan has a problem, or when another request was opened meanwhile. Returns the request's record."""
    if plan.get("problem"):
        raise Refused(409, plan["problem"])
    now = store.now()
    rid = f"{now.replace('-', '').replace(':', '')}-{secrets.token_hex(3)}"
    slug_pc = plan["slug"]
    req = dict(schema=SCHEMA, id=rid, pc=plan["pc"], slug=slug_pc, by=_short(by, 100), asked=now, name=plan["name"], zone=plan["zone"],
               files={f["name"]: dict(size=f["size"], mtime=f["mtime"], state="waiting", handed=0, missed=0, last=None) for f in plan["files"]},
               handed_at=None, held=None, closed=None, how=None, results={}, summary=None, **{"from": plan["first"], "to": plan["last"]})
    path = request_path(part, slug_pc, rid)
    if not store.put_new(path, req):
        raise js.StoreError("a request with this id is there already")
    took = {}

    def claim(old):
        took.clear()
        if old is None or old.get("request"):
            return None
        old["request"] = rid
        old["asked"] = ([rid] + [r for r in old.get("asked") or [] if r != rid])[:KEPT_ASKED]
        took["it"] = True
        return old
    store.update(courier_path(part, slug_pc), claim)
    if not took:
        def void(old):
            if old is None or old.get("closed"):
                return None
            old.update(closed=now, how="not opened")
            return old
        store.update(path, void)
        raise Refused(409, "a request for this courier is open already: wait until it is through, or cancel it")
    store.events([dict(what="older files asked for", pc=slug_pc, request=rid, files=len(req["files"]))], part)
    return req


def _request_closed(store, part: str, slug_pc: str, rid: str) -> None:
    """A request is through: the courier is free for the next one, and the sweep owes the shop its summary."""
    def change(old):
        if old is None:
            return None
        if old.get("request") == rid:
            old["request"] = None
        due = old.setdefault("summaries_due", [])
        if rid not in due:
            due.append(rid)
        return old
    store.update(courier_path(part, slug_pc), change)


def cancel_request(store, part: str, pc: str | None, by: str) -> dict | None:
    """Closes the courier's open request: no further name is handed out. What is on its way still arrives and is still
    checked quietly. Returns the request's record, or None when none was open."""
    rec = _pick_courier(store, part, pc)
    rid = rec.get("request")
    if not rid:
        return None
    now = store.now()

    def change(old):
        if old is None or old.get("closed"):
            return None
        for f in old["files"].values():
            if f["state"] == "waiting":
                f.update(state="cancelled", at=now)
        old.update(closed=now, how="cancelled", cancelled_by=_short(by, 100), held=None)
        return old
    req, _ = store.update(request_path(part, rec["slug"], rid), change)
    _request_closed(store, part, rec["slug"], rid)
    store.events([dict(what="request for older files cancelled", pc=rec["slug"], request=rid)], part)
    return req


def _hand_out(store, part: str, slug_pc: str, courier: dict, rows: list, raw: dict, body: dict, have: set | None, today: str) -> list:
    """A heartbeat of a courier with an open request for older files. Looks at each name that is still waiting:
    arrived (the courier lists it as sent and the store holds it), dropped (no longer in the folder, or its size or
    change time is not what it was: a changed file is a new file and goes the normal way), still on its way, or missed
    (it was handed out, and the courier has said since that it is through, or ten minutes have passed). A name missed
    three times is given up. Then hands out the next names, the oldest program first and a program's
    files together: 30 at most, one such answer a minute at most, never before the courier's first-day files are
    through, and never so many that the day's own work could run into the day's limit of uploads. When no name is
    waiting any more the request is closed. Returns the names for this answer, as the courier listed them."""
    rid = courier["request"]
    path = request_path(part, slug_pc, rid)
    req = store.get(path)
    if req is None or req.get("closed"):
        _request_closed(store, part, slug_pc, rid)
        return []
    by_name = {r["name"]: r for r in rows}
    if have is None:                                 # the folder is as it was at the last heartbeat: asked for the few that matter
        shas = {by_name[n]["sha256"] for n, f in req["files"].items() if f["state"] == "waiting" and n in by_name and by_name[n]["sent"]}
        have = store.have(shas, part) if shas else set()
    first_done, settled, now = body.get("initial_done") is True, body.get("settled") is True, store.now()
    up = courier.get("uploads") or {}
    left_today = MAX_UPLOADS_A_DAY - DAY_RESERVE - (int(up.get("count") or 0) if up.get("date") == today else 0)
    out = {}

    def change(old):
        out.clear()
        out.update(names=[], closed=False)
        if old is None or old.get("closed"):
            out["closed"] = True
            return None
        flying, ready = 0, {}
        for name, f in old["files"].items():
            if f["state"] != "waiting":
                continue
            row = by_name.get(name)
            if row is None:
                f.update(state="dropped", why="gone", at=now)
            elif (row["size"], row["mtime"]) != (f["size"], f["mtime"]):
                f.update(state="dropped", why="changed", at=now)
            elif row["sent"] and row["sha256"] in have:
                f.update(state="arrived", at=now)
            else:
                out_since = _age(store, f["last"]) if f["handed"] > f["missed"] else 0.0
                if out_since >= MISS_AFTER_S or (settled and out_since >= MISS_MIN_S):
                    f["missed"] = f["handed"]        # handed out, the courier is through (or ten minutes passed), and it did not come
                if f["handed"] > f["missed"]:
                    flying += 1                      # handed out, and the courier may still be sending it
                elif f["handed"] >= HAND_TRIES:
                    f.update(state="gave up", at=now)
                else:
                    ready.setdefault(_stem(name), []).append(name)
        if not any(f["state"] == "waiting" for f in old["files"].values()):
            old.update(closed=now, how="done", held=None)
            out["closed"] = True
            return old
        room = min(HAND_OUT, left_today) - flying
        old["held"] = (None if not ready else "the courier's first-day files are not through yet" if not first_done
                       else "the day's limit of uploads is near: it goes on tomorrow" if left_today - flying <= 0 else None)
        if ready and first_done and room > 0 and (old.get("handed_at") is None or _age(store, old["handed_at"]) >= HAND_EVERY_S):
            for stem in sorted(ready, key=lambda s: (min(old["files"][n]["mtime"] for n in ready[s]), s)):
                names = sorted(ready[stem])
                if len(out["names"]) + len(names) > room:
                    break
                for n in names:
                    old["files"][n].update(handed=old["files"][n]["handed"] + 1, last=now)
                out["names"] += names
            if out["names"]:
                old["handed_at"] = now
        return old
    store.update(path, change)
    if out["closed"]:
        _request_closed(store, part, slug_pc, rid)
    return [raw[n] for n in out["names"] if n in raw]


def _asked_result(store, part: str, slug_pc: str, rid: str, key: str, counts: dict | None, skipped: bool = False,
                  posted: bool = False) -> None:
    """Notes the result of a program that an asked-for file brought in the request's record, for the one summary."""
    def change(old):
        if old is None or old.get("summary"):
            return None
        c = counts or {}
        old.setdefault("results", {})[key] = dict(critical=int(c.get("CRITICAL", 0)), warning=int(c.get("WARNING", 0)),
                                                  failed=counts is None and not skipped, skipped=skipped, posted=posted)
        return old
    store.update(request_path(part, slug_pc, rid), change)


def _note_asked(store, part: str, slug_pc: str, rid: str, key: str, counts: dict | None, skipped: bool = False,
                posted: bool = False) -> None:
    """_asked_result, for the run: a result that cannot be noted is missing in the summary's counts, and costs nothing
    else."""
    try:
        _asked_result(store, part, slug_pc, rid, key, counts, skipped, posted)
    except Exception as exc:
        log.warning("cnc check: its result was not noted in the request for older files (%s)", type(exc).__name__)


def request_state(req: dict) -> dict:
    """A request in numbers, for the status: asked, arrived, waiting (and how many of those are on their way), dropped,
    given up."""
    files = list((req.get("files") or {}).values())
    count = lambda state: sum(1 for f in files if f.get("state") == state)      # noqa: E731
    return dict(id=req.get("id"), asked=req.get("asked"), by=req.get("by"), first=req.get("from"), last=req.get("to"), name=req.get("name"),
                files=len(files), arrived=count("arrived"), waiting=count("waiting"),
                handed=sum(1 for f in files if f.get("state") == "waiting" and f.get("handed")), dropped=count("dropped"),
                gave_up=count("gave up"), cancelled=count("cancelled"), handed_at=req.get("handed_at"), held=req.get("held"),
                closed=req.get("closed"), how=req.get("how"), summary=req.get("summary"), programs=len(req.get("results") or {}))


def request_text(req: dict) -> str:
    """The one message about a request that is through, as Telegram HTML."""
    s = lambda n: "" if n == 1 else "s"                                         # noqa: E731
    files = req.get("files") or {}
    got = sum(1 for f in files.values() if f["state"] == "arrived")
    every = list((req.get("results") or {}).values())
    res = [r for r in every if not r.get("skipped")]
    others = len(every) - len(res)
    failed = sum(1 for r in res if r.get("failed"))
    critical = sum(1 for r in res if r.get("critical"))
    warning = sum(1 for r in res if r.get("warning") and not r.get("critical"))
    checked = len(res) - failed
    lost = sorted((n for n, f in files.items() if f["state"] == "gave up" or (f["state"] == "dropped" and f.get("why") == "gone")),
                  key=lambda n: (n.casefold(), n))
    changed = sum(1 for f in files.values() if f["state"] == "dropped" and f.get("why") == "changed")
    cancelled = req.get("how") == "cancelled"
    text = (f"{TITLE} · older files from {_e(req.get('pc'))}" + (" (the request was cancelled)" if cancelled else "") + "\n"
            f"{got} file{s(got)} changed {_e(req.get('from'))} to {_e(req.get('to'))}"
            + (f" with “{_e(_short(req['name'], 60))}” in the name" if req.get("name") else "")
            + (f" received, of {len(files)} asked for." if cancelled else " received.")
            + f" {checked} program{s(checked)} checked: {critical} with a CRITICAL, {warning} with a WARNING and no CRITICAL, "
            f"{checked - critical - warning} with neither." + (f" {failed} could not be checked." if failed else "") + _posted_words(res))
    if others:
        text += f"\n{others} program{' of other jobs was' if others == 1 else 's of other jobs were'} skipped."
    if changed:
        text += f"\n{changed} file{s(changed)} changed meanwhile and came the usual way."
    if lost:
        text += (f"\n{len(lost)} file{s(len(lost))} could not be sent: " + ", ".join(_e(_short(n, 80)) for n in lost[:5])
                 + (f" and {len(lost) - 5} more" if len(lost) > 5 else ""))
    return text


# ---------------------------------------------------------------------------------------------------------------------
# the check of one version (step 2 of the run): the CNC checker in a process of its own
# ---------------------------------------------------------------------------------------------------------------------
def _child(args: list, timeout: float, cwd: Path, env: dict | None = None) -> bytes:
    cmd = [sys.executable, "-I", str(CNC), *args]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=timeout, env=dict(child_env(), **(env or {})), cwd=cwd)
    except subprocess.TimeoutExpired:
        raise CheckFailed(f"the checker took more than {timeout:g} s") from None
    if done.returncode != 0:
        lines = [ln.strip() for ln in done.stderr.decode("utf-8", "replace").splitlines() if ln.strip()]
        raise CheckFailed(f"the checker stopped (exit {done.returncode}): {_short(lines[-1] if lines else 'no error message', 200)}")
    return done.stdout


def _read(out: bytes) -> dict:
    try:
        data = json.loads(out)
    except ValueError:
        raise CheckFailed("the checker's answer could not be read") from None
    if not isinstance(data, dict):
        raise CheckFailed("the checker's answer could not be read")
    return data


def so_far(store, part: str, templates: list, own: str) -> list:
    """What has been cut so far, for the check of one program: the records of the other programs that hold a piece of
    the templates this one could be cut from (each area's record keeps them, tick), and every outline the other
    programs of its PC cut, template or not (the PC's cut index, Task 49: the check finds stone already cut from this
    slab by its place)."""
    seen, recs = set(), {}
    for t in templates:
        job = t["facts"].get("job") or {}
        path = area_path(part, job.get("customer"), job.get("area"))
        if path in seen:
            continue
        seen.add(path)
        for pk, e in ((store.get(path) or {}).get("programs") or {}).items():
            if pk == own or not isinstance(e, dict) or not e.get("program"):
                continue
            r = recs.setdefault(pk, dict(program=e["program"], sent=e.get("sent"), layout=e.get("layout"), pieces=[]))
            r["pieces"] += e.get("pieces") or []
    for pk, e in ((store.get(cut_path(part, own.split("/", 1)[0])) or {}).get("programs") or {}).items():
        if pk == own or not isinstance(e, dict) or not e.get("program") or not (e.get("outlines") or e.get("later") or e.get("used")):
            continue                                     # every outline the other programs of this PC cut (Task 49)
        r = recs.setdefault(pk, dict(program=e["program"], sent=e.get("sent"), layout=None, pieces=[]))
        r["outlines"] = e.get("outlines") or []
        for k in ("later", "used", "slab", "slab_box"):  # what they left still to cut and used, by slab (Task 54), and its box (Task 78)
            if e.get(k):
                r[k] = e[k]
        if "slab_box" not in e:
            r.update(_old_slab_box(store, part, pk, e.get("version")))
    return [recs[k] for k in sorted(recs)]


def _old_slab_box(store, part: str, pk: str, version) -> dict:
    """Task 78: dict(slab_box) of a program whose entry in the cut index was written before the index kept that box, from its stored result (the
    shop's own job, or one checked for WhatsApp alone); an empty dict when there is none. Never fails a check."""
    try:
        for tail in ("", "-w"):
            data = store.get(f"{part}results/{pk}/{version}{tail}.json")
            if data is not None:
                box = ((data.get("layout") or {}).get("slab") or {}).get("bounds")
                return dict(slab_box=box) if box else {}
    except Exception as exc:             # noqa: BLE001  (the check goes on: that slab is then looked at as it lay)
        log.warning("cnc cut index: a slab's size was not read (%s)", type(exc).__name__)
    return {}


def _read_joints(store, part: str, name: str, mpf: dict, dxf: dict | None, asd: dict | None) -> dict | None:
    """The mitered and seam edges of a program as the checker reads them (`--joints`: no check runs): dict(program, sent, joints)."""
    with tempfile.TemporaryDirectory(prefix="cnc-", ignore_cleanup_errors=True) as tmp:
        files = []
        for a, ext in ((mpf, ".mpf"), (dxf, ".dxf"), (asd, ".asd")):
            data = store.file(a["sha256"], part) if a else None
            if data is None:
                if ext == ".mpf":
                    return None
                continue
            path = Path(tmp) / (name + ext)
            path.write_bytes(data)
            if ext != ".asd":
                files.append(str(path))
        return _read(_child([*files, "--joints"], JOINTS_TIMEOUT_S, Path(tmp)))


def job_joints(store, part: str, own: str, name: str, sent=None) -> list:
    """Task 73: the mitered and seam edges of the other programs of this program's job (cnc/joints.py joins them: a waterfall's leg may be
    cut from another slab): [dict(program, sent, layout, pieces, joints)]. A program is of the job by its name (areas.same_job). Each
    check keeps its own (`_note_cuts`); those of a program that was not checked since are read here, JOINTS_MOST at most, and kept.
    Never fails a check."""
    from cnc import areas
    t0 = time.monotonic()
    try:
        slug_pc = own.split("/", 1)[0]
        family = js.slug(areas.family(name))
        if not family or family == "none":
            return []
        me = dict(program=name, sent=sent or (store.get(f"{part}programs/{own}.json") or {}).get("last_arrival"))
        kept = (store.get(joints_path(part, slug_pc)) or {}).get("programs") or {}
        out, new = [], {}
        for path in store.b.names(f"{part}programs/{slug_pc}/"):
            pk = path[len(f"{part}programs/"):-len(".json")]
            bare = re.sub(r"^(\d+-)+(?=[a-z])", "", pk.split("/", 1)[1].rsplit("-", 1)[0])       # (a long name is cut in its key)
            if pk == own or not path.endswith(".json") or not (bare.startswith(family) or (len(bare) >= 12 and family.startswith(bare))):
                continue
            rec = store.get(path) or {}
            mpf, dxf, asd, v, _ = current(rec)
            other = str(rec.get("name") or "")
            if mpf is None or not areas.same_job(me, dict(program=other, sent=mpf.get("mtime") or mpf.get("at"))):
                continue
            e = kept.get(pk)
            old = any(isinstance(x, dict) and "thickness" not in x for x in (e or {}).get("joints") or [])      # kept before Task 74
            if not e or e.get("version") != v or old:
                if len(new) >= JOINTS_MOST or time.monotonic() - t0 > JOINTS_BUDGET_S:
                    continue
                try:
                    got = _read_joints(store, part, other, mpf, dxf, asd) or {}
                except CheckFailed:              # one that the checker cannot read has none to tell
                    got = {}
                e = new[pk] = dict(program=got.get("program") or other, sent=got.get("sent"), version=v, joints=got.get("joints") or [])
            if e.get("joints"):
                out.append(dict(program=e.get("program"), sent=e.get("sent"), layout=None, pieces=[], joints=e["joints"]))
        for pk, e in new.items():
            _keep_joints(store, part, pk, e)
        return out
    except Exception as exc:             # noqa: BLE001  (the check goes on without them)
        log.warning("cnc joints: the job's other programs were not read (%s)", type(exc).__name__)
        return []


def _keep_joints(store, part: str, pk: str, entry: dict) -> None:
    """Writes the joints of one program into its PC's index, and takes out the programs sent longer ago than CUT_KEEP_DAYS."""
    oldest = (store.utc() - timedelta(days=CUT_KEEP_DAYS)).strftime("%Y-%m-%d")

    def change(old):
        rec = old or dict(schema=SCHEMA, programs={})
        progs = rec.setdefault("programs", {})
        stale = [k for k, e in progs.items() if k != pk and str((e or {}).get("sent") or "9999")[:10] < oldest]
        if progs.get(pk) == entry and not stale:
            return None
        for k in stale:
            del progs[k]
        progs[pk] = entry
        return rec
    store.update(joints_path(part, pk.split("/", 1)[0]), change)


def _save_of(store, part: str, own: str, mpf: dict) -> int:
    """`save_number` of the program that is being checked. Never fails a check."""
    try:
        return save_number(store.get(f"{part}programs/{own}.json") or {}, mpf.get("sha256"))
    except Exception:                    # noqa: BLE001
        return 1


def _cam_drawing(store, part: str, own: str) -> bytes | None:
    """The newest .asd of a program (the CAM's own drawing, sent with it), or None. Never fails a check."""
    try:
        rec = store.get(f"{part}programs/{own}.json") or {}
        asd = current(rec)[2]
        return store.file(asd["sha256"], part) if asd else None
    except Exception:                    # noqa: BLE001
        return None


def moraware_walls(templates: list) -> int:
    """Task 52 (the shop, 2026-12-16: "agent must check the moraware and see that backsplash will be tile"): for each
    template that says nothing of what goes on its wall and keeps no Moraware answer of its own (stored before Moraware
    was on), the job's backsplash in Moraware, read only through the bridge, one lookup per email: `crm_wall` = {behind:
    "tile", "stone" or None, how}. Off when Moraware is off. Never fails a check; logs no name. Returns the lookups made."""
    from service import moraware
    cfg = moraware.settings()
    if not cfg["url"]:
        return 0
    try:
        from checker.template_check import crm_backsplash
    except Exception:                    # noqa: BLE001  (never fails a check)
        return 0
    asked, n = {}, 0
    for t in templates:
        facts = t.get("facts") or {}
        if (facts.get("wall") or {}).get("behind") or isinstance(t.get("crm"), dict) or not t.get("subject"):
            continue
        job = facts.get("job") or {}
        if t["subject"] not in asked:
            n += 1
            try:                         # by the day the template came: the job is found by its template date (Task 67)
                got = moraware.lookup(t["subject"], None, [job.get("customer")] if job.get("customer") else [],
                                      when=moraware.shop_day(t.get("received")), areas=[job.get("area")] if job.get("area") else [])
            except Exception:            # noqa: BLE001
                got = dict(status="not reached", why="the lookup failed")
            asked[t["subject"]] = got or {}
        got = asked[t["subject"]]
        if got.get("status") == "not reached":
            t["crm_wall"] = dict(behind=None, how="Moraware not reached")
        elif moraware.unsure(got):       # a job that is not sure gives nothing (Task 67)
            t["crm_wall"] = dict(behind=None, how="the Moraware job is not sure")
        elif got.get("status") == "match":
            said = " ".join(str((moraware.form_for(got, job.get("area")) or {}).get("backsplash") or "").split())
            kind = crm_backsplash(said)
            t["crm_wall"] = (dict(behind=kind, how=f'its Details form says "{said[:60]}"') if kind
                             else dict(behind=None, how="Moraware gives no backsplash"))
    if n:
        log.info("cnc moraware: %d lookup(s) for the wall behind the sinks", n)
    return n


def program_crm(store, part: str, pk: str, name: str, data: dict, mpf: dict | None = None, dxf: dict | None = None,
                patient: bool = False) -> dict | None:
    """Task 70 (the shop, 2026-12-18: "Job name, moraware link"; only 3 of its 62 programs with a problem had a Moraware
    job through their templates): the job in Moraware of a program whose job block names none, looked up by the
    service itself through the bridge, read only, with Task 67's match, once per program: by the templater's email of a
    template it cuts (its subject, customer, rooms and day, as the template check looks an email up), else by the
    program's own name (`moraware.lookup_program`): by the customer and the house number in it (Task 71), or by the whole
    name with a template dated on the day the program was saved or in the `moraware.PROGRAM_DAYS` before. Kept on the
    program's record (`crm`, with `by`: "email" or "program"); one that did not reach Moraware is asked again with the
    program's next message. patient (Task 71, a program checked for WhatsApp alone): nothing waits for the answer, and a
    job that was not sure is asked for again with each new version. None when Moraware is off or the job block has a
    match. Never fails a message; logs no name."""
    from service import moraware
    if not moraware.settings()["url"]:
        return None
    if any((j.get("crm") or {}).get("status") == "match" for j in data.get("jobs") or [] if isinstance(j, dict)):
        return None
    path = f"{part}programs/{pk}.json"
    kept = (store.get(path) or {}).get("crm")
    if isinstance(kept, dict) and kept.get("status") != "not reached" and (not patient or kept.get("strength") == "sure"):
        return kept
    job = next((j for j in data.get("jobs") or [] if isinstance(j, dict) and j.get("subject")), None)
    try:
        if job is not None:
            how = "email"
            got = moraware.lookup(job["subject"], None, [job["customer"]] if job.get("customer") else [],
                                  when=moraware.shop_day(job.get("received")), areas=job.get("areas") or [])
        else:
            how = "program"
            saved, _ = saved_at(data, mpf, dxf)
            got = moraware.lookup_program(name, when=moraware.shop_day(saved.isoformat()) if saved else None, patient=patient)
    except Exception:                    # noqa: BLE001  (never fails a message)
        got = dict(status="not reached", why="the lookup failed")
    if not got:
        return None
    keep = dict(moraware.stored(got), by=how)

    def note(old):
        if old is None:
            return None
        old["crm"] = keep
        return old
    try:
        store.update(path, note)
    except Exception as exc:             # noqa: BLE001  (the message goes all the same; the next one asks again)
        log.warning("cnc moraware: the program's lookup was not kept (%s)", type(exc).__name__)
    log.info("cnc moraware: a program looked up by its %s: %s%s", how, keep.get("status"),
             f" ({keep['strength']})" if keep.get("strength") else "")
    return keep


def examine(store, part: str, name: str, mpf: dict, dxf: dict | None, own: str) -> dict:
    """Runs the CNC checker on one version: first only for the sizes of the layout's outlines, then, with the few stored
    templates that can fit and what the other programs of those areas cut, for the check itself and its picture.
    The two files are untrusted: they are only ever read by the checker, in its own process, with a time limit.

    With CNC_SCOPE `mine` it also says whose job the program is. Only the templates the templater emailed to the shop are
    asked for, and the program is the shop's by shape (an outline fits one of them) or by name (its file name holds the
    name of a customer of such a template of the last 90 days, or every word of that customer's name in Moraware, Task
    63). A program that can be neither stops after the first pass.

    Returns dict(data: the checker's answer, or None when it stopped after the first pass; picture: PNG bytes or None;
    seconds; templates: how many were given; mine: "shape", "name" or None; skipped: the reason, or None; named: the
    customer found in the name; shapes and tried: what the index was asked with and what it picked)."""
    from cnc import link
    t0 = time.monotonic()
    program = store.file(mpf["sha256"], part)
    layout = store.file(dxf["sha256"], part) if dxf else None
    if program is None or (dxf and layout is None):
        raise CheckFailed("a file of this program is not in the store")
    sorting = scope() == "mine"
    with tempfile.TemporaryDirectory(prefix="cnc-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        (tmp / "in").mkdir()
        (tmp / "templates").mkdir()
        files = [str(tmp / "in" / (name + ".mpf"))]
        Path(files[0]).write_bytes(program)
        if layout is not None:
            files.append(str(tmp / "in" / (name + ".dxf")))
            Path(files[1]).write_bytes(layout)
        drawing = _cam_drawing(store, part, own)
        if drawing is not None:                      # the CAM's drawing beside the program: the check reads its blade (Task 53)
            (tmp / "in" / (name + ".asd")).write_bytes(drawing)
        asked = _read(_child([*files, "--shapes"], SHAPES_TIMEOUT_S, tmp))
        t1 = time.monotonic()
        idx = store.index()
        shapes = asked.get("shapes") or []
        named = ((link.customer_in(store.customers(idx, NAMED_DAYS), name) or link.crm_in(store.crm_names(idx, NAMED_DAYS), name))
                 if sorting else None)       # Task 63: the customer's name in Moraware counts too
        templates, total = store.candidates(shapes, str(asked.get("program") or name), mine=sorting, idx=idx)
        out = dict(templates=len(templates), named=named, shapes=shapes, tried=[t["source"] for t in templates], mine=None, skipped=None)
        if sorting and not named and (layout is None or not templates):      # it can be neither: no check
            t2 = time.monotonic()
            return dict(out, data=None, picture=None, skipped=why_skipped(layout is not None),
                        seconds=dict(shapes=round(t1 - t0, 2), templates=round(t2 - t1, 2), check=0.0, total=round(t2 - t0, 2)))
        moraware_walls(templates)                    # Task 52: Moraware's backsplash for a template that says nothing of its wall
        for k, t in enumerate(templates):
            (tmp / "templates" / f"{k:03d}-{t['source']}.json").write_text(json.dumps(t), encoding="utf-8")
        joined = job_joints(store, part, own, name, asked.get("sent"))
        (tmp / "so-far.json").write_text(json.dumps(joined + so_far(store, part, templates, own)), encoding="utf-8")
        t2 = time.monotonic()
        args = [*files, "--json", "--picture", str(tmp / "sheet.png"), "--templates", str(tmp / "templates"), "--stored", str(total),
                "--so-far", str(tmp / "so-far.json"), "--save", str(_save_of(store, part, own, mpf))]
        if named and layout is not None:
            args += ["--named", named]
        data = _read(_child(args, CHECK_TIMEOUT_S, tmp))
        picture = (tmp / "sheet.png").read_bytes() if (tmp / "sheet.png").is_file() else None
    t3 = time.monotonic()
    if sorting:
        fits = any(isinstance(p.get("template"), dict) for p in (data.get("pieces") or []) + (data.get("others") or []))
        out["mine"] = "shape" if fits else "name" if named else None
        if out["mine"] is None:
            out["skipped"] = why_skipped(True)
    return dict(out, data=data, picture=picture,
                seconds=dict(shapes=round(t1 - t0, 2), templates=round(t2 - t1, 2), check=round(t3 - t2, 2), total=round(t3 - t0, 2)))


def learn(store, part: str, pk: str, name: str, sent, mpf: dict | None, dxf: dict | None) -> dict:
    """What can be known of the job of a program that is not the shop's (Task 71, service/others.py): dict(crm: the job in
    Moraware; files: how many it has there; known: what the CNC check is told; forms: whether its forms say anything)."""
    crm = program_crm(store, part, pk, name, dict(program=dict(sent=sent)), mpf, dxf, patient=True)
    files = others.from_moraware(store, crm)
    return dict(crm=crm, files=files, known=others.known(crm), forms=others.has_forms(crm))


def examine_other(store, part: str, name: str, mpf: dict, dxf: dict | None, own: str, learned) -> dict:
    """The whole check of a program that is not the shop's job, for WhatsApp alone (Task 71): with every stored drawing that
    is not the templater's (another manager's, or one of the job's files in Moraware), what the other programs cut, and
    what is known of its job. learned(the program's send time) finds that out, before the drawings are picked: it may
    bring one. The checker names the person whose drawings these are, not the templater. Returns dict(data, picture,
    seconds, templates, drawn_by: whose drawings its pieces were found in; and what `learned` gave)."""
    t0 = time.monotonic()
    program = store.file(mpf["sha256"], part)
    layout = store.file(dxf["sha256"], part) if dxf else None
    if program is None or (dxf and layout is None):
        raise CheckFailed("a file of this program is not in the store")
    with tempfile.TemporaryDirectory(prefix="cnc-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        (tmp / "in").mkdir()
        (tmp / "templates").mkdir()
        files = [str(tmp / "in" / (name + ".mpf"))]
        Path(files[0]).write_bytes(program)
        if layout is not None:
            files.append(str(tmp / "in" / (name + ".dxf")))
            Path(files[1]).write_bytes(layout)
        drawing = _cam_drawing(store, part, own)
        if drawing is not None:
            (tmp / "in" / (name + ".asd")).write_bytes(drawing)
        asked = _read(_child([*files, "--shapes"], SHAPES_TIMEOUT_S, tmp))
        t1 = time.monotonic()
        info = learned(asked.get("sent"))
        t2 = time.monotonic()
        templates, total = store.candidates(asked.get("shapes") or [], str(asked.get("program") or name), others=True)
        wall = next((w for w in (info["known"].get("wall") or {}).values() if w.get("behind")), None)
        for k, t in enumerate(templates):
            if wall and not isinstance(t.get("crm"), dict):
                t["crm_wall"] = dict(behind=wall["behind"], how=f'its Details form says "{wall["said"][:60]}"')
            (tmp / "templates" / f"{k:03d}-{t['source']}.json").write_text(json.dumps(t), encoding="utf-8")
        joined = job_joints(store, part, own, name, asked.get("sent"))
        (tmp / "so-far.json").write_text(json.dumps(joined + so_far(store, part, templates, own)), encoding="utf-8")
        (tmp / "known.json").write_text(json.dumps(info["known"]), encoding="utf-8")
        drawers = {t["source"]: str(t.get("drawn_by") or "") for t in templates}
        who = set(drawers.values())
        env = {"TEMPLATER_NAME": (who.pop() if len(who) == 1 else "") or "another templater"} if templates else None
        data = _read(_child([*files, "--json", "--picture", str(tmp / "sheet.png"), "--templates", str(tmp / "templates"), "--stored", str(total),
                             "--so-far", str(tmp / "so-far.json"), "--known", str(tmp / "known.json"),
                             "--save", str(_save_of(store, part, own, mpf))], CHECK_TIMEOUT_S, tmp, env))
        picture = (tmp / "sheet.png").read_bytes() if (tmp / "sheet.png").is_file() else None
    t3 = time.monotonic()
    if env:
        data["templater"] = env["TEMPLATER_NAME"]    # the pictures for the chat name them too
    linked = [p["template"] for p in (data.get("pieces") or []) + (data.get("others") or []) if isinstance(p.get("template"), dict)]
    drawn = sorted({drawers.get(str(t.get("source"))) or "" for t in linked})
    return dict(info, data=data, picture=picture, templates=len(templates), drawn_by=drawn,
                seconds=dict(shapes=round(t1 - t0, 2), learned=round(t2 - t1, 2), check=round(t3 - t2, 2), total=round(t3 - t0, 2)))


# ---------------------------------------------------------------------------------------------------------------------
# what the shop gets
# ---------------------------------------------------------------------------------------------------------------------
def _row(f: dict) -> dict:
    return dict(level=f.get("level"), rule=f.get("rule"), topic=f.get("topic") or f.get("rule"), piece=f.get("piece") or "",
                step=f.get("step"), title=str(f.get("title") or ""), advice=str(f.get("advice") or ""), id=f.get("id"), at=f.get("at"),
                **({"short": str(f["short"]), "rank": f.get("rank")} if f.get("short") else {}))


def gathered(rows: list) -> list:
    """Task 73: the lines of a message: more than GROUP_OVER WARNINGs of one rule are one, with their count and the worst place, in the
    first one's place ('Pieces too close: 6 places, the worst A | B, 3/8" apart'); its close-up is the worst place's. Each CRITICAL keeps
    its own line. The sheet and the report show every place."""
    many = {}
    for r in rows:
        if r.get("level") == "WARNING":
            many.setdefault((r.get("rule"), r.get("topic")), []).append(r)
    many = {k: rs for k, rs in many.items() if len(rs) > GROUP_OVER}
    out, told = [], set()
    for r in rows:
        key = (r.get("rule"), r.get("topic")) if r.get("level") == "WARNING" else None
        if key not in many:
            out.append(r)
        elif key not in told:
            told.add(key)
            rs = many[key]
            ranked = [x for x in rs if x.get("short") and isinstance(x.get("rank"), (int, float))]
            worst = min(ranked, key=lambda x: x["rank"]) if len(ranked) == len(rs) else rs[0]
            where = worst["short"] if worst.get("short") else f"step {worst['step']}" if worst.get("step") else f"piece {worst['piece']}" if worst.get("piece") else ""
            title = f"{len(rs)} places" + (f", {'the worst' if ranked else 'the first'} {where}" if where else "")
            out.append(dict(worst, title=title, advice="", places=len(rs)))
    return out


def _same(a: list, b: list) -> bool:
    key = lambda r: (r["level"], r["rule"], r["title"])      # noqa: E731
    return sorted(map(key, a)) == sorted(map(key, b))


def _says(r: dict) -> tuple:
    """A finding without the numbers of its steps and the letters of its pieces, which every save deals out anew: what is left is the problem
    and how big it is."""
    words = re.sub(r"\b[Ss]teps? \d+(?:(?:, | and | to )\d+(?![\d/\"]|\s\d+/\d))*", "step", str(r.get("title") or ""))
    return str(r.get("level")), str(r.get("rule")), re.sub(r"\b[A-Z]{1,2}\d{0,2}\b", "#", words)


def compare(last: list, now: list, saves: tuple | None = None) -> tuple:
    """A program saved again: (fixed, still there, new). saves: the check's data of the two saves; then a finding is the same by its
    rule and its place or its piece, and a piece by where it lies and its size, never by its letter (Task 73, cnc/changes.py: between two
    saves a piece B had become C, and its problem was listed as fixed and as new). Without them: a finding is still there when the same
    sentence is there, or one of the same rule on the same piece (its step, its numbers or its level may have changed)."""
    if saves:
        try:
            from cnc import changes
            return changes.compare(last, now, *saves)
        except Exception as exc:         # noqa: BLE001  (an odd result: by the words, as below)
            log.warning("cnc saves: two results were not compared (%s)", type(exc).__name__)
    old, cur, still = list(last), list(now), []
    for key in (lambda r: (r["level"], r["rule"], r["title"]), lambda r: (r["level"], r["rule"], r["piece"], r["step"]),
                lambda r: (r["rule"], r["piece"])):
        rest = []
        for r in cur:
            hit = next((o for o in old if key(o) == key(r)), None)
            if hit is None:
                rest.append(r)
            else:
                old.remove(hit)
                still.append(r)
        cur = rest
    still.sort(key=lambda r: next(k for k, x in enumerate(now) if x is r))
    return old, still, cur


def what_to_post(posted: dict | None, rows: list, quiet: bool, late: bool = False, saves: tuple | None = None) -> tuple | None:
    """What a checked program of the shop's gets (Task 43, 2026-12-15: every one gets a message, CNC_POST): its CRITICALs
    and WARNINGs; "clean" when it has none; saved again, what is fixed, still there and new ("same" when nothing
    changed, also not how big a problem is); "clean now" when they are gone. `quiet`: a file of the first day or an older one the shop asked for, which
    the summary counts: nothing of its own, unless `late` (it has a CRITICAL and was saved in the last LATE_DAYS days, so
    it may not be cut yet: a CRITICAL is never quiet). saves: the check's data of the last message's save and of this one (`compare`)."""
    problems = [r for r in rows if r["level"] in ("CRITICAL", "WARNING")]
    last = [r for r in (posted or {}).get("findings") or [] if r.get("rule") not in REPORT_ONLY]      # no longer told (Task 87): not "gone" now either
    if quiet and not late:
        return None
    if not last:                                     # no message about it so far, or the last one said it was clean
        return ("problems", problems) if problems else (("clean", []) if post_all() else None)
    if not problems:
        return "clean now", []
    fixed, still, new = compare(last, problems, saves)
    if _same(problems, last) or (saves and not fixed and not new and sorted(map(_says, last)) == sorted(map(_says, problems))):
        return ("same", problems, [], problems, []) if post_all() else None
    return "again", problems, fixed, still, new


def save_before(store, rec: dict, v: str, last: dict | None, chat: str = "telegram") -> dict | None:
    """The check's data of the save a chat's last message was about (Task 73): `last`, that message as the program's record keeps it. None
    there (a re-post compares with no message): the newest earlier version that chat had a message about. None when there is none, when
    that message was about these same files, or when its result is gone. Never fails a message."""
    try:
        vers = rec.get("versions") or {}

        def told(ver):
            if (ver.get("other") or {}).get("message"):              # checked for WhatsApp alone
                return chat == "whatsapp"
            return bool(ver.get("message")) and (chat == "telegram" or any(f.get("level") in ("CRITICAL", "WARNING") for f in ver.get("findings") or []))
        if last:
            was = last.get("version")
        else:
            now = str((vers.get(v) or {}).get("arrived") or "")
            was = max(((str(x.get("arrived") or ""), k) for k, x in vers.items() if k != v and told(x) and str(x.get("arrived") or "") < now), default=(None, None))[1]
        if was is None or was == v:
            return None
        ver = vers.get(was) or {}
        for path in ((last or {}).get("result"), ver.get("result"), (ver.get("other") or {}).get("result")):
            data = store.get(path) if path else None
            if data:
                return data
    except Exception as exc:             # noqa: BLE001
        log.warning("cnc saves: the save before was not read (%s)", type(exc).__name__)
    return None


def saved_line(before: dict | None, data: dict) -> str | None:
    """The second line of a message about a program that was saved again (Task 73, cnc/changes.py): 'Saved again at 3:35 pm: cuts added for
    a 48" × 36 1/2" piece (steps 12 to 15, 17)'. None for a first save, and when the two results do not say. Never fails a message."""
    if not before:
        return None
    try:
        from cnc import changes
        return changes.saved_again(before, data)
    except Exception as exc:             # noqa: BLE001
        log.warning("cnc saves: what changed was not worked out (%s)", type(exc).__name__)
        return None


def fixed_word(before: dict | None, data: dict) -> str:
    """How a message names the findings that are gone: "Fixed" when both saves were read by one version of the check; else the check itself
    may have changed its mind, and "No longer found" is all that is sure."""
    return "Fixed" if not before or before.get("version") == data.get("version") else "No longer found"


def pause_line(data: dict) -> str | None:
    """Task 73: what the operator does at the program's pauses, in one line: 'Pause after step 5 ("Remove leftover"): take C and the strip
    beside it off the table. Step 6 runs 4 5/16" into C's place.' None: the program has none."""
    return " ".join(str(p.get("text") or "") for p in data.get("pauses") or [] if p.get("text")) or None


def what_line(data: dict) -> str | None:
    """Task 73: what the pieces are to each other, in one line ('Island with a waterfall, 1 1/4" stone. A: the top, …'), or None."""
    return (data.get("what") or {}).get("line") or None


def _local_words(d: datetime) -> str:
    """'Dec 14, 2:45 pm'"""
    return f"{d:%b} {d.day}, {d.hour % 12 or 12}:{d:%M} {'am' if d.hour < 12 else 'pm'}"


def saved_at(data: dict, mpf: dict | None, dxf: dict | None) -> tuple:
    """When the program was saved: (the newest of the program's own send time and its two files' change times, in UTC,
    for LATE_DAYS; the words for the message, 'Dec 14, 2:45 pm' where the shop is, from the program's send time, else
    from its file). (None, None) when nothing says."""
    tz = working_hours()["tz"]
    times, words = [], None
    m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d(?::\d\d)?)", str((data.get("program") or {}).get("sent") or ""))
    if m:
        try:
            sent = datetime.strptime(m.group(1)[:16], "%Y-%m-%d %H:%M").replace(tzinfo=tz or timezone.utc)
            times.append(sent.astimezone(timezone.utc))
            words = _local_words(sent)
        except ValueError:
            pass
    for a in (mpf, dxf):
        d = _t((a or {}).get("mtime"))
        if d is not None:
            times.append(d)
            if words is None and a is mpf:
                words = _local_words(d.astimezone(tz) if tz else d)
    return (max(times) if times else None), words


def late_words(store, data: dict, mpf: dict | None, dxf: dict | None) -> str | None:
    """For a quiet program (first day, or asked for): the words of its "came late" line when it has a CRITICAL and was
    saved in the last LATE_DAYS days, or when nothing says when it was saved; None when it stays in the summary."""
    if not int((data.get("counts") or {}).get("CRITICAL", 0)):
        return None
    when, words = saved_at(data, mpf, dxf)
    if when is not None and (store.utc() - when).total_seconds() > LATE_DAYS * 86400:
        return None
    return words or ""


def late_line(words: str) -> str:
    return (f"<b>Saved {_e(words)}, before the checker was watching: check it before it is cut.</b>" if words else
            "<b>Saved before the checker was watching: check it before it is cut.</b>")


def _sent(data: dict) -> str | None:
    m = re.match(r"\d{4}-(\d\d-\d\d) (\d\d:\d\d)", str((data.get("program") or {}).get("sent") or ""))
    return f"{m.group(1)} {m.group(2)}" if m else None


def headline(data: dict, rows: list) -> str:
    """Task 58 (the shop, 2026-12-16: "WHat the hell is this. Absolutely no info"): the message's first words, what
    happened: 'No problems in the cuts. Cuts 2 tops; 5 shapes kept for later.' Never "nothing to look at"."""
    from cnc.words import plural, size
    crit = sum(1 for r in rows if r["level"] == "CRITICAL")
    warn = sum(1 for r in rows if r["level"] == "WARNING")
    found = " and ".join(b for b in ((f"{crit} CRITICAL" if crit else ""), (plural(warn, "WARNING") if warn else "")) if b)
    first = f"{found} in the cuts." if found else "No problems in the cuts."
    jobs = data.get("jobs") or []
    pieces = data.get("pieces") or []
    named = {lb for j in jobs for lb in (j.get("labels") or {})}
    kinds = {}                                       # the kinds of the templater's pieces cut here (a seamed top once)
    for j in jobs:
        for k, n in (j.get("here_kinds") or {}).items():
            kinds[k] = kinds.get(k, 0) + n
    theirs = sum(kinds.values()) or sum(len(j.get("here") or []) for j in jobs)
    more = [q for q in pieces if q.get("label") not in named]
    seamed = [x for j in jobs for x in j.get("seamed") or []]
    if theirs:
        what = plural(theirs, "top" if set(kinds) == {"top"} else "piece")
        if seamed:
            what += " (" + ", ".join(f"the {x.get('word') or 'top'} in {x.get('of')} pieces" if x.get("pieces") == x.get("of")
                                     else f"{x.get('pieces')} of the {x.get('word') or 'top'}'s {x.get('of')} pieces" for x in seamed) + ")"
        if more:                                     # the pieces of no drawing of his email, by their own size
            sizes = [size(q.get("width") or 0, q.get("height") or 0) for q in more]
            what += f" and {plural(len(more), 'more piece')} (" + ", ".join(sizes[:6]) + (f" and {len(sizes) - 6} more" if len(sizes) > 6 else "") + ")"
    else:
        what = plural(len(pieces), "piece")
    kept = []
    later = [o for o in data.get("others") or [] if (o.get("later") or {}).get("cls") == "still to cut"]
    taken = [o for o in data.get("others") or [] if (o.get("later") or {}).get("cls") == "taken as cut before"]
    gone = [o for o in data.get("others") or [] if o.get("gone")]
    if later:
        kept.append(f"{plural(len(later), 'shape')} kept for later")
    if taken:
        kept.append(f"{plural(len(taken), 'shape')} taken as cut before")
    free = [o for o in data.get("others") or [] if (o.get("later") or {}).get("cls") == "from another slab"]
    if free:                                         # Task 74
        kept.append(f"{plural(len(free), 'shape')} from another slab")
    if gone:
        kept.append(f"{plural(len(gone), 'shape')} already cut")
    if data.get("layout") is None:
        return _e(f"{first} No layout came with the program.")
    return _e(f"{first} Cuts {what}" + ("; " + "; ".join(kept) if kept else "") + ".")


def slab_lines(data: dict) -> list:
    """Task 58: one plain line per class of the shapes this program does not cut (Task 54's classes), with their sizes:
    'Kept for later on this slab: 5 shapes (119 9/16" × 40 1/4", …); no cut runs into them.' Never a warning (the shop,
    2026-12-16, 10:05: the fact stays, no warning or question about such shapes). Splash-sized shapes on a job whose
    Moraware backsplash is Tall: '(the tall splashes? Moraware: backsplash Tall)'."""
    from cnc.words import size
    others = data.get("others") or []
    slots = {(f.get("numbers") or {}).get("later") for f in data.get("findings") or []       # Task 65: a slot into a shape marked
             if f.get("rule") == "C1" and f.get("level") in ("CRITICAL", "WARNING")}          # "Layout Only" or "Later" is a WARNING
    tall = any("tall" in str(b).lower() for j in data.get("jobs") or [] for b in j.get("backsplash") or [])

    def sizes(group):
        words = [size(o.get("width") or 0, o.get("height") or 0) for o in group]
        return ", ".join(words[:8]) + (f" and {len(words) - 8} more" if len(words) > 8 else "")
    out = []
    later = [o for o in others if (o.get("later") or {}).get("cls") == "still to cut"]
    if later:
        n = len(later)
        hit = any(slots)
        line = (f"<b>Kept for later on this slab:</b> {n} shape{'' if n == 1 else 's'} ({_e(sizes(later))})"
                + ("; a slot runs into one: see above." if hit else f"; no cut runs into {'it' if n == 1 else 'them'}."))
        if (tall and all(min(o.get("width") or 0, o.get("height") or 0) <= 48.0 for o in later)
                and any(max(o.get("width") or 0, o.get("height") or 0) >= 24.0 for o in later)):
            line = line[:-1] + " (the tall splashes? Moraware: backsplash Tall)."
        out.append(line)
    taken = [o for o in others if (o.get("later") or {}).get("cls") == "taken as cut before"]
    if taken:
        out.append(f"<b>Taken as cut before on this slab:</b> {len(taken)} shape{'' if len(taken) == 1 else 's'} ({_e(sizes(taken))}): "
                   "this program cuts only the second part of the job.")
    free = [o for o in others if (o.get("later") or {}).get("cls") == "from another slab"]
    if free:                                         # Task 74: with the CNC programmer's words
        said = list(dict.fromkeys(str(o["later"].get("note") or "") for o in free))
        out.append(f"<b>From another slab:</b> {len(free)} shape{'' if len(free) == 1 else 's'} ({_e(sizes(free))}), "
                   + ", ".join(f'"{_e(s)}"' for s in said) + f": {'its' if len(free) == 1 else 'their'} place on this slab is free.")
    by_prog = {}
    for o in others:
        g = o.get("gone") or {}
        if g:
            by_prog.setdefault((g.get("program"), g.get("sent")), []).append(o)
    for (prog, sent), group in sorted(by_prog.items(), key=lambda kv: (str(kv[0][1] or ""), str(kv[0][0] or ""))):
        day = _sent(dict(program=dict(sent=sent))) or ""
        out.append(f"<b>Already cut</b> {('on ' + _e(day) + ' ') if day else ''}({_e(_short(prog or 'an earlier program', 80))}): "
                   f"{len(group)} shape{'' if len(group) == 1 else 's'} ({_e(sizes(group))}).")
    return out


def job_lines(data: dict) -> list:
    """Task 58: the job block, in every message of a program linked to the templater's templates: his whole email, what
    is cut here, in the job's other programs, still to program; the job's programs (cnc/areas.py: job_block)."""
    out = []
    for j in data.get("jobs") or []:
        lines = [str(x) for x in j.get("lines") or []]
        if not lines:
            continue
        head, _, rest = lines[0].partition(": ")
        out.append(f"<b>{_e(head)}:</b> {_e(rest)}" if rest else f"<b>{_e(lines[0])}</b>")
        out += [_e(_short(x, 500)) for x in lines[1:]]
    return out


def facts_line(data: dict) -> str:
    """'Sent 12-10 10:39 · 1 piece, 1 cut-out · 25 steps · 1 1/4"'"""
    from cnc.words import inch, plural
    prog = data.get("program") or {}
    bits = [f"Sent {_sent(data)}" if _sent(data) else "No send time in the program"]
    if data.get("layout") is None:
        bits.append("no layout")
    else:
        bits.append(f"{plural(len(data.get('pieces') or []), 'piece')}, {plural(len(data.get('cutouts') or []), 'cut-out')}")
    bits.append(plural(len(data.get("steps") or []), "step"))
    if isinstance(prog.get("thickness"), (int, float)):
        bits.append(inch(prog["thickness"]))
    return _e(" · ".join(bits))


def _line(r: dict, mark: str | None = None, limit: int = 600) -> str:
    """One finding: its mark, its number (Task 79: the slab's photo has no words beside it, so the text says what its F1, F2 ... mean), its topic
    and the report's sentence; a finding that says what to do (C1: where the blade should stop) shows that sentence instead. One that is fixed
    has no number: it is on no picture any more."""
    words = r.get("advice") if r.get("advice") and mark != "✓" else bare_title(r)
    number = f"{r['id']} " if r.get("id") and mark != "✓" else ""
    return f"{mark or MARK.get(r['level'], '•')} <b>{_e(number + r['topic'])}</b> · {_e(_short(words, limit))}"


def bare_title(r: dict) -> str:
    """A finding's sentence without its topic, when it begins with it: after "Left-over" the words 'Left-over 25 1/4" × 44 1/4": …' say it
    twice."""
    topic, title = str(r.get("topic") or ""), str(r.get("title") or "")
    return title[len(topic) + 1:] if topic and title.startswith(topic + " ") else title


def program_files(name: str, data: dict, kept: dict, report: str | None = None) -> list:
    """What goes with every message about a program (the shop, 2026-12-15: the report and the picture every time, "not
    only text"): the sheet and the full report, as files the store already holds. report: the full report with a note
    added (a picture for the chat that could not be drawn), in place of the version's own."""
    files = []
    if kept.get("picture"):
        files.append(dict(kind="picture", sha256=kept["picture"], name=plain_name(f"{name} - CNC check", ".png"),
                          caption=_short(f"{name}: the sheet, tap to open full size", 900)))
    if report or kept.get("report"):
        files.append(dict(kind="report", sha256=report or kept["report"], name=plain_name(f"{name} - CNC report", ".txt"),
                          caption=f"Full report (CNC check {_short(data.get('version') or '', 12)})"))
    return files


def photo_ask(name: str, post: tuple, data: dict | None = None) -> dict:
    """The close-ups of one message (Task 44): one of each CRITICAL and WARNING of the message that has a
    place, CRITICAL first, PHOTOS_MAX at most (saved again: of those still there and new); those of WhatsApp's lines (Task 73:
    `gathered`) are among them however many there are. First of all, the picture of
    each piece with the templater's notes about its cut-outs (Task 46: each cut-out marked ✓ or ✗). What is fixed is told in the text alone."""
    kind, rows = post[0], []
    if kind == "problems":
        rows = list(post[1])
    elif kind in ("again", "same"):
        rows = list(post[3]) + list(post[4])
    rows.sort(key=lambda r: 0 if r.get("level") == "CRITICAL" else 1)
    notes = note_ids(data or {})
    placed = [r["id"] for r in rows if r.get("id") and r.get("at")]
    lines = [r["id"] for r in gathered(rows) if r.get("id") in placed]
    keep = set((lines + [x for x in placed if x not in lines])[:max(PHOTOS_MAX - len(notes), 0)])
    show = (notes + [x for x in placed if x in keep])[:PHOTOS_MAX]
    return dict(name=name, show=show, more=len(rows) - len([x for x in show if x not in notes]))


def draw_photos(data: dict, ask: dict) -> dict:
    """The pictures for the chat (cnc/closeups.py), drawn from the check's data in a process of their own, with a time
    limit. Returns {"slab": the slab's photo or None, "photos": [{"id", "caption", "png"}], "failed": [{"id", "why"}]}; never raises:
    pictures that cannot be drawn are named under "failed", and the message goes out without them."""
    try:
        with tempfile.TemporaryDirectory(prefix="cnc-photos-", ignore_cleanup_errors=True) as tmp:
            tmp = Path(tmp)
            (tmp / "check.json").write_text(json.dumps(data), encoding="utf-8")
            (tmp / "ask.json").write_text(json.dumps(ask), encoding="utf-8")
            cmd = [sys.executable, "-I", str(CLOSEUPS), str(tmp / "check.json"), str(tmp / "out"), "--ask", str(tmp / "ask.json")]
            env = dict(child_env(), **({"TEMPLATER_NAME": str(data["templater"])} if data.get("templater") else {}))     # Task 71
            try:
                done = subprocess.run(cmd, capture_output=True, timeout=PHOTOS_TIMEOUT_S, env=env, cwd=tmp)
            except subprocess.TimeoutExpired:
                return dict(photos=[], failed=[dict(id="all", why=f"took more than {PHOTOS_TIMEOUT_S} s")])
            if done.returncode != 0:
                lines = [ln.strip() for ln in done.stderr.decode("utf-8", "replace").splitlines() if ln.strip()]
                return dict(photos=[], failed=[dict(id="all", why=_short(lines[-1] if lines else f"exit {done.returncode}", 200))])
            got = json.loads(done.stdout)
            slab = tmp / "out" / os.path.basename(str((got.get("slab") or {}).get("file") or "none"))
            photos = []
            for p in got.get("photos") or []:
                f = tmp / "out" / os.path.basename(str(p.get("file") or ""))
                hd = tmp / "out" / os.path.basename(str(p.get("hd") or "")) if p.get("hd") else None
                if f.is_file():
                    photos.append(dict(id=p.get("id"), part=p.get("part"), caption=str(p.get("caption") or ""), png=f.read_bytes(),
                                       **({"hd": hd.read_bytes()} if hd is not None and hd.is_file() else {})))
            return dict(slab=slab.read_bytes() if slab.is_file() else None, photos=photos, failed=list(got.get("failed") or []))
    except Exception as exc:                         # nothing here holds a message back
        return dict(photos=[], failed=[dict(id="all", why=type(exc).__name__)])


PHOTOS = draw_photos             # the tests put a stand-in here


def program_photos(store, part: str, mid: str, name: str, data: dict, post: tuple, hd: bool = False, lines_only: bool = False,
                   slab: bool = True) -> tuple:
    """The pictures of one message, put in the store: ([file], [the words for each picture that failed]). Nothing when
    the message is already in the outbox (a run done again). First the photo of the whole slab (kind "slab", Task 79), for every message to
    Telegram, a clean program's too; slab=False: for WhatsApp alone, which has the sheet as its big picture. Then the close-ups; each one's file
    names its finding (`id`, `level`, and `part` of `of` for a finding with a picture per place). hd (Task 68: the message goes to WhatsApp too):
    each close-up is also drawn at twice the density, kept as `hd`, for WhatsApp; Telegram's stay as they were. lines_only (Task 73: for WhatsApp
    alone): those of the lines its text can have, whatsapp.CLOSEUPS at most."""
    if store.get(f"{part}outbox/{mid}.json") is not None:
        return [], []
    t0 = time.monotonic()
    ask = dict(photo_ask(name, post, data), slab=slab)
    if lines_only and post[0] in ("problems", "again", "same"):
        rows = sorted((r for r in post[1] if r.get("level") in whatsapp.EMOJI), key=lambda r: 0 if r["level"] == "CRITICAL" else 1)
        mine = [r.get("id") for r in gathered(rows)[:whatsapp.LINES] if r.get("at")][:whatsapp.CLOSEUPS]
        ask["show"] = [x for x in mine if x]
    if not slab and not ask["show"]:                 # nothing to draw
        return [], []
    if hd:
        ask["hd"] = True
    try:
        got = PHOTOS(data, ask)
    except Exception as exc:                         # the message goes out without them
        got = dict(photos=[], failed=[dict(id="all", why=type(exc).__name__)])
    levels = {f.get("id"): f.get("level") for f in data.get("findings") or [] if f.get("id")}
    places = {}
    for p in got.get("photos") or []:
        if p.get("png") and p.get("part"):
            places[p.get("id")] = places.get(p.get("id"), 0) + 1
    files = []
    if got.get("slab"):
        files.append(dict(kind="slab", sha256=store.put_file(got["slab"], part)[0], name=plain_name(f"{name} - the slab", ".png"),
                          caption=_short(f"CNC check · {name}: the whole slab", 900)))
    for p in got.get("photos") or []:
        if not p.get("png"):
            continue
        what = str(p.get("id")) + (f"-{p['part']}" if p.get("part") else "")
        files.append(dict(kind="photo", sha256=store.put_file(p["png"], part)[0], name=plain_name(f"{name} - {what}", ".png"),
                          caption=_short(p.get("caption") or what, 1000), id=p.get("id"), level=levels.get(p.get("id")),
                          **({"part": p["part"], "of": places.get(p.get("id"))} if p.get("part") else {}),
                          **({"hd": store.put_file(p["hd"], part)[0]} if p.get("hd") else {})))
    missed = [f"{'the pictures' if x.get('id') == 'all' else 'the whole slab' if x.get('id') == 'slab' else 'the close-up of ' + str(x.get('id'))}"
              f" ({_short(x.get('why') or 'failed', 120)})" for x in got.get("failed") or []]
    log.info("cnc photos: %d drawn, %d failed, %.1f s", len(files), len(missed), time.monotonic() - t0)
    return files, missed


def noted_report(store, part: str, kept: dict, missed: list) -> str | None:
    """The full report with a last line naming the pictures for the chat that could not be drawn; None when none failed
    or there is no report."""
    old = store.file(kept["report"], part) if missed and kept.get("report") else None
    if old is None:
        return None
    note = "\n\nPictures for the chat not drawn: " + "; ".join(missed) + ". The sheet shows every finding.\n"
    return store.put_file(old.rstrip(b"\n") + note.encode("utf-8"), part)[0]


def _noted(f: dict) -> bool:
    """An A10 line about the templater's notes: a piece's with notes of its own or of the whole email, or the program's
    one line about those of the whole email (Task 50)."""
    n = f.get("numbers") or {}
    return f.get("rule") == "A10" and f.get("level") == "INFO" and bool(n.get("notes") or n.get("wide"))


def miter_lines(data: dict) -> list[str]:
    """Task 53: one line per mitered piece (A12), in every message about the program, clean or not: '<b>Miters</b> ·
    A's right edge, 45 1/16", step 1 (45.5°). A (36 7/8" × 31 9/16") is a waterfall or panel.' (its own size, Task 56)"""
    return [f"<b>{_e(f.get('topic') or 'Miters')}</b> · {_e(_short((f.get('title') or '').removeprefix('Miters: '), 400))}"
            for f in data.get("findings") or [] if f.get("rule") == "A12" and f.get("level") == "INFO"]


def later_lines(data: dict) -> list[str]:
    """Task 54: the stone earlier programs left for later that this program cuts, one line per program that left it, in
    every message about the program: '✓ <b>Left for later</b> · Cuts the 4 pieces left for later on Nov 17 ("…"): 56" ×
    16", 12" × 40" twice, 32" × 4".'"""
    return [f"✓ <b>{_e(f.get('topic') or 'Left for later')}</b> · {_e(_short(f.get('title') or '', 400))}"
            for f in data.get("findings") or [] if f.get("rule") == "A13" and f.get("level") == "INFO" and (f.get("numbers") or {}).get("ok")]


def note_lines(data: dict) -> list[str]:
    """Task 46: one line per piece with the templater's notes about its cut-outs (A10), in every message about the
    program, clean or not: '✓ <b>Cut-outs</b> · Outlets on piece A (…): 4 of 4 as the templater drew them, nothing added.'
    Task 50: first the program's one line about his notes of the whole email (a box he left out of the drawing on
    purpose): '✓ <b>Cut-outs</b> · The templater left one box out of the drawing on purpose ("…"): nothing added on A, B
    or C.', then the line of each piece it covers."""
    rows = sorted((f for f in data.get("findings") or [] if _noted(f)), key=lambda f: (f.get("numbers") or {}).get("scope") != "email")
    return [f"{'✓' if (f.get('numbers') or {}).get('ok') else '✗'} <b>{_e(f.get('topic') or 'Cut-outs')}</b> · {_e(_short(f.get('title') or '', 400))}"
            for f in rows]


def note_ids(data: dict) -> list[str]:
    """The ids of the pieces' lines, for their pictures (Task 44's close-ups); the program's line has no place."""
    return [f["id"] for f in data.get("findings") or [] if _noted(f) and f.get("at") and f.get("id")]


def program_text(name: str, data: dict, post: tuple, rows: list, late: str | None = None, saved: str | None = None, fixed_as: str = "Fixed") -> str:
    """The message about one program, as Telegram HTML (<b> and <i> only, everything else escaped), 3,500 characters at
    most. The words of every line are the checker's own. `late`: a program of the first day or asked for, posted on its
    own because it has a CRITICAL and may not be cut yet: the words of when it was saved ("" when nothing says).
    saved (Task 73): the second line of a program that was saved again (`saved_line`); fixed_as: the word over what is gone. In every
    message: what the pieces are to each other (`what_line`) and what the operator does at a pause (`pause_line`), one line each."""
    kind = post[0]
    head = f"{TITLE} · {_e(_short(name, 150))}"
    changed = [_e(_short(saved, 300))] if saved else []
    pause, joined = pause_line(data), what_line(data)
    both = ([f"<b>What this is</b> · {_e(_short(joined, 300))}"] if joined else []) + ([f"<b>For the operator</b> · {_e(_short(pause, 400))}"] if pause else [])
    job = job_lines(data) + slab_lines(data)     # Task 58: the templater's whole email, the job's programs, the shapes kept
    areas = [] if data.get("jobs") else [_e(_short(a.get("line") or "", 400)) for a in data.get("areas") or [] if a.get("line")]
    notes = both + note_lines(data) + miter_lines(data) + later_lines(data)     # the templater's notes about cut-outs (Task 46), the miters
    #                                                  (Task 53) and the stone left for later that it cuts (Task 54): always
    what = headline(data, [_row(f) for f in data.get("findings") or [] if f.get("level") in LEVELS])
    if kind == "clean now":
        return "\n".join([f"{head} is clean now" + (f" (sent {_sent(data)})." if _sent(data) else ".")] + changed + [what] + notes + job)
    if kind == "clean":
        return "\n".join([head] + changed + [what, facts_line(data)] + notes + job + areas)
    checks = [r for r in rows if r["level"] == "CHECK"][:CHECKS_MAX]
    first = [head + " · came late", late_line(late)] if late is not None else [head]
    for cap, limit in ((LINES_MAX, 600), (LINES_MAX, 300), (LINES_MAX, 240), (5, 200), (3, 150)):
        if kind in ("again", "same"):
            _, problems, fixed, still, new = post
            body, left, shown = [], cap, []
            for title, group, mark in ((fixed_as, fixed, "✓"), ("Still there", still, None), ("New", new, None)):
                if not group:
                    continue
                group = gathered(group)
                show = group[:4] if mark else group[:max(left, 0)]
                if not mark:
                    left -= len(show)
                    shown += show
                if show:
                    body.append(f"<b>{title}:</b>")
                    body += [_line(r, mark, limit if not mark else min(limit, 200)) for r in show]
                if len(group) > len(show):
                    body.append(f"… and {len(group) - len(show)} more in the full report")
            again = " · the same problems as before" if kind == "same" else ""
            top = [first[0] + (again if changed else " · saved again" + (", nothing changed" if kind == "same" else ""))] + changed + first[1:] + [what, facts_line(data)]
        else:
            problems = gathered(post[1])
            shown = problems[:cap]
            body = [_line(r, limit=limit) for r in shown]
            if len(problems) > cap:
                body.append(f"… and {len(problems) - cap} more in the full report")
            top = first[:1] + changed + first[1:] + [what, facts_line(data)]
        todo = [C1_TODO] if any(r["rule"] == "C1" and r["level"] == "CRITICAL" for r in shown) else []     # (not for a shape marked for later)
        text = "\n".join(top + notes + body + [_line(r, limit=limit) for r in checks] + job + areas + todo + [CLOSING])
        if len(text) <= TELEGRAM_MAX:
            return text
        checks, areas = checks[:1], areas[:3]
    # still too long (names and sentences of a length no real program has): whole lines only, so no tag is cut in half
    kept = text[:TELEGRAM_MAX - len(CLOSING) - 40].rsplit("\n", 1)[0]
    return kept + "\n… cut short: the rest is in the full report\n" + CLOSING


# ---------------------------------------------------------------------------------------------------------------------
# the run: one ready version
# ---------------------------------------------------------------------------------------------------------------------
def _unpend(store, part: str, pk: str, version: str | None) -> None:
    """Takes a program off the list of those waiting for a check, unless a newer version of it is waiting by now."""
    def change(old):
        if old is None or pk not in old.get("programs", {}):
            return None
        if version is not None and old["programs"][pk].get("version") != version:
            return None
        del old["programs"][pk]
        return old
    store.update(f"{part}state/pending.json", change)


def _recent(store, part: str, row: dict) -> None:
    def change(old):
        rec = old or dict(schema=SCHEMA, programs=[])
        rows = [r for r in rec["programs"] if (r.get("pc"), r.get("key"), r.get("version"), r.get("n")) !=
                (row["pc"], row["key"], row["version"], row["n"])]
        rec["programs"] = ([row] + rows)[:KEPT_RECENT]
        return rec
    store.update(f"{part}state/recent.json", change)


def _first_day(store, part: str, slug_pc: str, key: str, counts: dict | None, skipped: bool = False, posted: bool = False) -> None:
    """Notes the result of a program of the first-day batch in the courier's record, for the one summary (`posted`: it
    had its own message, a CRITICAL saved in the last LATE_DAYS days)."""
    def change(old):
        if old is None or old.get("initial_summary"):
            return None
        c = counts or {}
        old.setdefault("initial_results", {})[key] = dict(critical=int(c.get("CRITICAL", 0)), warning=int(c.get("WARNING", 0)),
                                                          failed=counts is None and not skipped, skipped=skipped, posted=posted)
        return old
    store.update(courier_path(part, slug_pc), change)


def _note_skipped(store, part: str, pk: str, entry: dict | None) -> None:
    """Keeps a skipped program on the list of those to look at again when a template comes in (entry: its version, when,
    why, its name, the sizes of its outlines and the templates that were tried); None takes it off the list."""
    def change(old):
        rec = old or dict(schema=SCHEMA, redecided=None, programs={})
        if entry is None:
            if pk not in rec["programs"]:
                return None
            del rec["programs"][pk]
        else:
            rec["programs"][pk] = entry
        return rec
    store.update(f"{part}state/skipped.json", change)


def redecide(store, part: str) -> int:
    """A template came in after the program: the programs skipped in the last 30 days are looked at again. One whose
    name now names a customer, or for whose outlines the index now picks a template that was not tried, goes back among
    the programs waiting for a check, and is then handled as a new program. Once per template change: the list keeps
    the change it has seen. Returns how many went back."""
    from cnc import link
    changed = (store.get("state/templates.json") or {}).get("changed") or ""
    path = f"{part}state/skipped.json"
    listed = store.get(path)
    if not listed or not listed.get("programs") or (listed.get("redecided") or "") >= changed:
        return 0
    idx = store.index()
    customers = store.customers(idx, NAMED_DAYS)
    crm_names = store.crm_names(idx, NAMED_DAYS)     # Task 63: the customers' names in Moraware
    since = (store.utc() - timedelta(days=REDECIDE_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    back = []
    for pk, e in sorted(listed["programs"].items()):
        if str(e.get("at") or "") < since:
            continue
        name = str(e.get("name") or "")
        picked = store.picked(idx, e.get("shapes") or [], name, mine=True) if e.get("layout") else []
        if not (link.customer_in(customers, name) or link.crm_in(crm_names, name) or {sha[:12] for sha in picked} - set(e.get("tried") or [])):
            continue
        hold = {}

        def again(old, e=e, hold=hold):
            hold.clear()
            if old is None:
                return None
            mpf, _, _, v, _ = current(old)
            ver = (old.get("versions") or {}).get(v) or {}
            if mpf is None or v != e.get("version") or not ver.get("skipped"):
                return None                          # a newer version is there, or it is being decided already
            hold["entry"] = dict(pc=pk.split("/", 1)[0], key=pk.split("/", 1)[1], version=v, last_arrival=old["last_arrival"],
                                 mtime=mpf.get("mtime") or mpf["at"], initial=False)
            if old.get("decided") is None and ver.get("late"):
                return None                          # put back before: only the waiting list may still lack it
            old["decided"] = None
            ver["late"] = True                       # not of the first-day batch any more
            return old
        store.update(f"{part}programs/{pk}.json", again)
        if hold.get("entry"):
            def wait(old, entry=hold["entry"]):
                pend = old or dict(schema=SCHEMA, programs={})
                if pend["programs"].get(pk) == entry:
                    return None
                pend["programs"][pk] = entry
                return pend
            store.update(f"{part}state/pending.json", wait)
            back.append(pk)

    def seen(old):
        if old is None:
            return None
        old["redecided"] = max(str(old.get("redecided") or ""), changed)
        old["programs"] = {pk: e for pk, e in old["programs"].items() if str(e.get("at") or "") >= since}
        return old
    store.update(path, seen)
    if back:
        store.events([dict(what="skipped programs looked at again", programs=len(back))], part)
        from service import orchestrator
        orchestrator.note(store, part, "a template came in after its program", programs=len(back))
        log.info("cnc sweep: %d skipped program(s) looked at again after a template came in", len(back))
    return len(back)


def tick(store, part: str, pk: str, version: str, data: dict, before: set) -> list:
    """Step 4: writes what this program holds of each template into that area's record (`programs`), with the checklist
    as the check wrote it (`stand`), and takes the program out of the areas it no longer holds a piece of. What has been
    cut so far is read from these records by the next check (so_far). Returns the paths of the records it is in now."""
    record = data.get("record") or {}
    where = {}
    for p in (data.get("pieces") or []) + (data.get("others") or []):
        t = p.get("template")
        if isinstance(t, dict) and t.get("template"):
            where[t["template"]] = (t.get("customer"), t.get("area"))
    by_path = {}
    for name in sorted({e.get("template") for e in record.get("pieces") or []} & set(where)):
        by_path.setdefault(area_path(part, *where[name]), []).append(name)
    now = store.now()
    for path, names in by_path.items():
        entry = dict(program=record.get("program"), sent=record.get("sent"), layout=record.get("layout"), version=version, checked=now,
                     pieces=[e for e in record["pieces"] if e.get("template") in names])
        stand = dict(program=record.get("program"), sent=record.get("sent"), version=version, at=now,
                     areas=[{k: a.get(k) for k in ("template", "line", "rows", "cut_here", "pieces", "not_programmed")}
                            for a in data.get("areas") or [] if a.get("template") in names])
        customer, area = where[names[0]]

        def change(old, entry=entry, stand=stand, customer=customer, area=area):
            rec = old or dict(schema=SCHEMA, customer=customer, area=area, templates=[])
            have = (rec.get("programs") or {}).get(pk)
            if have is not None and {k: v for k, v in have.items() if k != "checked"} == {k: v for k, v in entry.items() if k != "checked"}:
                return None                          # the same again: nothing changes
            rec.setdefault("programs", {})[pk] = entry
            rec["stand"] = stand
            return rec
        store.update(path, change)
    _note_cuts(store, part, pk, version, record)
    for path in sorted(set(before) - set(by_path)):
        def drop(old):
            if old is None or pk not in (old.get("programs") or {}):
                return None
            del old["programs"][pk]
            return old
        store.update(path, drop)
    return sorted(by_path)


def _note_cuts(store, part: str, pk: str, version: str, record: dict):
    """Writes the outlines this program cuts into its PC's cut index (Task 49), and takes out the programs sent longer
    ago than CUT_KEEP_DAYS. A program that cuts no outline, or was sent that long ago, is taken out."""
    oldest = (store.utc() - timedelta(days=CUT_KEEP_DAYS)).strftime("%Y-%m-%d")

    def old_one(e) -> bool:
        return str((e or {}).get("sent") or "9999")[:10] < oldest
    outlines = [o for o in record.get("outlines") or [] if isinstance(o, dict) and o.get("bbox")]
    later = [o for o in record.get("later") or [] if isinstance(o, dict) and o.get("bbox")]           # Task 54: still to cut
    assumed = [o for o in record.get("assumed") or [] if isinstance(o, dict) and o.get("bbox")]       # taken as cut before
    used = [o for o in record.get("used") or [] if isinstance(o, dict) and o.get("bbox")]             # stone left for later it used
    entry = dict(program=record.get("program"), sent=record.get("sent"), version=version, outlines=outlines, later=later,
                 assumed=assumed, used=used, slab=record.get("slab"), slab_box=record.get("slab_box"))     # (its box: Task 78)
    if old_one(entry):
        outlines = later = []
    keep = bool(outlines or later or used)

    def change(old):
        rec = old or dict(schema=SCHEMA, programs={})
        progs = rec.setdefault("programs", {})
        stale = [k for k, e in progs.items() if k != pk and old_one(e)]
        if (progs.get(pk) == entry if keep else pk not in progs) and not stale:
            return None                              # nothing changes
        for k in stale:
            del progs[k]
        if keep:
            progs[pk] = entry
        else:
            progs.pop(pk, None)
        return rec
    store.update(cut_path(part, pk.split("/", 1)[0]), change)
    if isinstance(record.get("joints"), list):       # Task 73: its mitered and seam edges, for the job's other programs
        _keep_joints(store, part, pk, dict(program=record.get("program"), sent=record.get("sent"), version=version, joints=record["joints"]))


def run_one(store, part: str, pk: str, who: str, done: dict) -> str:
    """The run for one program that is waiting: claim its newest version, check it (unless it was checked before), keep
    the result, tick off its pieces, decide what to post, and note it all. A program that is not the shop's job
    (CNC_SCOPE `mine`) is skipped: its version gets the reason, nothing is posted and no checklist changes. A failure is
    kept on the version; after three the shop gets one message. Returns what happened: "checked", "skipped", "failed",
    "claimed" or "nothing"."""
    path = f"{part}programs/{pk}.json"
    slug_pc, key = pk.split("/", 1)
    st = {}
    now = store.now()
    everything = scope() == "all"

    def claim(old):
        st.clear()
        st["go"] = "nothing"
        if old is None:
            return None
        mpf, dxf, asd, v, first_day = current(old)
        asked = asked_by(mpf, dxf, first_day)        # an older file the shop asked for: quiet, whatever comes later
        st["version"] = v
        if mpf is None or old.get("decided") == v:
            return None
        c = old.get("claim") or {}
        if c.get("by") not in (None, who) and _age(store, c.get("at")) < CLAIM_S:
            st["go"] = "claimed"
            return None
        arrived = max(a["at"] for a in (mpf, dxf) if a)
        ver = old["versions"].setdefault(v, dict(mpf=mpf["sha256"], dxf=dxf["sha256"] if dxf else None, asd=asd["sha256"] if asd else None,
                                                 arrived=arrived, mtime=mpf.get("mtime"), initial=first_day, tries=0, error=None, result=None))
        first_day = first_day and not ver.get("late")    # looked at again after a template came in: as a new program
        ver.update(arrived=arrived, initial=first_day, started=now, **({"asked": asked} if asked else {}))
        if ver.get("failed") or ver.get("skipped") or (ver.get("result") and not (everything or ver.get("mine"))):
            # it failed or was skipped before and is decided again, or it was checked when nothing was sorted: from the start
            ver.update(tries=0, failed=False, error=None, skipped=None, result=None)
        if ver.get("result"):
            st["go"] = "decide"                      # these two files were checked before: only what to post is decided
        elif ver["tries"] >= TRIES:
            st["go"] = "give up"                     # three runs began and none ended: a worker died each time
        else:
            ver["tries"] += 1
            st["go"] = "check"
        old["claim"] = dict(version=v, by=who, at=now)
        st.update(mpf=mpf, dxf=dxf, first_day=first_day, asked=asked,
                  only=ver.get("repost_to") or None,     # the only chats its message may go to: that of the smoke test is for none
                  test=bool(part or ver.get("repost_test")))     # a test (Task 77); a re-post that a service from before it put back is one
        return old
    rec, _ = store.update(path, claim)
    go, v = st["go"], st.get("version")
    if go == "nothing":
        _unpend(store, part, pk, v)
        return go
    if go == "claimed":
        return go
    ver, name, first_day, asked = rec["versions"][v], rec["name"], st["first_day"], st.get("asked")
    quiet = first_day or bool(asked)                 # of the first-day batch or asked for: no message of its own
    n = int(rec.get("decisions") or 0) + 1
    mid = f"p-{slug_pc}-{key}-{v}-{n}"
    t0 = time.monotonic()
    note = None                                      # what the list of skipped programs keeps of this one
    try:
        if go == "give up":
            raise CheckFailed("the check stopped three times before it gave a result")
        if go == "check":
            got = examine(store, part, name, st["mpf"], st["dxf"], pk)
            data = got.get("data")
            verdict = dict(mine=got.get("mine"), skipped=got.get("skipped"), named=got.get("named"))
            kept = dict(result=None, report=None, picture=None, seconds=got.get("seconds"), templates=got.get("templates"))
            if data is not None:
                kept.update(result=f"{part}results/{pk}/{v}.json", report=store.put_file(str(data.get("report") or "").encode("utf-8"), part)[0],
                            picture=store.put_file(got["picture"], part)[0] if got.get("picture") else None)
                store.b.write(kept["result"], js._dump(data))
            if verdict["skipped"]:                       # `arrived` ...: for WhatsApp, which may take it (Task 71: run_other)
                note = dict(version=v, reason=verdict["skipped"], name=name, layout=st["dxf"] is not None,
                            shapes=got.get("shapes") or [], tried=got.get("tried") or [], arrived=ver.get("arrived"), mtime=ver.get("mtime"),
                            quiet=quiet, **({"repost": True} if st["test"] and not part else {}))    # an older service's test: not for WhatsApp
        else:
            data = store.get(ver["result"])
            if data is None:
                raise CheckFailed("the result of this version is not in the store")
            kept = {k: ver.get(k) for k in ("result", "report", "picture", "seconds", "templates")}
            verdict = {k: ver.get(k) for k in ("mine", "skipped", "named")}
        data = data or {}
        skipped = verdict["skipped"]
        rows = [_row(f) for f in data.get("findings") or [] if f.get("level") in LEVELS]
        late = late_words(store, data, st["mpf"], st["dxf"]) if quiet and not skipped else None    # a CRITICAL is never quiet
        before = save_before(store, rec, v, rec.get("posted")) if not skipped else None            # Task 73: what its last message was about
        post = None if skipped else what_to_post(rec.get("posted"), rows, quiet, late is not None, (before, data) if before else None)
        wpost, wbefore, again = post, before, None
        if post is not None and rec.get("posted_whatsapp"):     # Task 71: it was taken for another manager's so far, and WhatsApp
            wbefore = save_before(store, rec, v, rec["posted_whatsapp"], "whatsapp")                     # had its own report of it
            wpost = what_to_post(rec["posted_whatsapp"], rows, quiet, late is not None, (wbefore, data) if wbefore else None)
            if wpost and rec["posted_whatsapp"].get("version") == v:                                 # the same files, a new drawing
                wpost, again = (None, None) if wpost[0] == "same" else (wpost, "checked again with a new template")
        elif (rec.get("posted") or {}).get("kind") not in whatsapp.KINDS and rec.get("posted"):
            wbefore = None                                   # WhatsApp heard nothing of the save before: it was clean
        if post is not None:
            wa = wpost is not None and wpost[0] in whatsapp.KINDS and on("whatsapp") and not st["test"]    # Task 68; never a test (Task 77)
            shots, missed = program_photos(store, part, mid, name, data, post, hd=wa)
            files = shots + program_files(name, data, kept, noted_report(store, part, kept, missed))
            crm = program_crm(store, part, pk, name, data, st["mpf"], st["dxf"]) if wa else None    # Task 70
            queue(store, part, mid, "program", program_text(name, data, post, rows, late if quiet else None, saved_line(before, data),
                                                            fixed_word(before, data)), files,
                  event=dict(pk=pk, version=v, name=name, data=data, post=post[0]),
                  wa=whatsapp.spec(name, data, wpost, late if quiet else None, files, crm, again=again, saved=saved_line(wbefore, data),
                                   fixed_as=fixed_word(wbefore, data)) if wa else None, only=st["only"], test=st["test"])
        # a skipped program is in no checklist: it is taken out of any it was in
        paths = tick(store, part, pk, v, {} if skipped else data, set(rec.get("areas") or []))
        counts = ({lv: int((data.get("counts") or {}).get(lv, 0)) for lv in ("CRITICAL", "WARNING", "CHECK", "NOTE", "INFO")}
                  if data.get("counts") else None)
        lost = {}

        def close(old):
            lost.clear()
            c = (old or {}).get("claim") or {}
            if old is None or c.get("by") != who or c.get("version") != v:
                lost["it"] = True                    # another worker took this run over: its result stands
                return None
            checked = store.now()
            ver = old["versions"][v]
            ver.update(checked=checked, by=f"cnc-check {_short(data.get('version') or '', 12)}" if data else None,
                       sent=(data.get("program") or {}).get("sent"), counts=counts, findings=rows,
                       areas=[a.get("line") for a in data.get("areas") or []], record=data.get("record"),
                       links=[dict(label=p.get("label"), **{k: p["template"].get(k) for k in ("template", "piece", "kind", "turn", "flipped", "fit")})
                              for p in data.get("pieces") or [] if isinstance(p.get("template"), dict)],
                       error=None, failed=False, message=mid if post else None, **verdict, **kept,
                       **({"posted_late": True} if post is not None and quiet else {}))
            ver.pop("repost_to", None)                   # they were for this one message
            ver.pop("repost_test", None)
            old.update(decided=v, decisions=n, claim=None, areas=paths)
            if post is not None:
                old["posted"] = dict(version=v, at=checked, message=mid, kind=post[0], findings=post[1], **({"late": True} if quiet else {}))
                old.pop("posted_whatsapp", None)         # from here on both chats have had the same (Task 71)
            for gone in sorted((k for k in old["versions"] if k != v), key=lambda k: old["versions"][k].get("started") or "")[:-KEPT_VERSIONS + 1]:
                del old["versions"][gone]
            return old
        rec, _ = store.update(path, close)
        if lost:
            return "claimed"
    except Exception as exc:                         # steps 2 to 5: kept on the version, tried again by the next sweep
        words = str(exc) if isinstance(exc, (CheckFailed, js.StoreError)) else f"the check failed ({type(exc).__name__})"
        return _failed(store, part, pk, who, v, name, n, mid, first_day, _short(words, 300), done, type(exc).__name__, asked)
    ver = rec["versions"][v]
    _unpend(store, part, pk, v)
    _note_skipped(store, part, pk, dict(note, at=ver["checked"]) if note else None)
    waited = (_t(ver["checked"]) - _t(ver["arrived"])).total_seconds() if _t(ver.get("arrived")) else None
    _recent(store, part, dict(at=ver["checked"], pc=slug_pc, key=key, program=name, version=v, n=n, counts=counts, first_day=first_day,
                              failed=False, message=mid if post else None, posted=post[0] if post else None, arrived=ver.get("arrived"),
                              started=ver.get("started"), seconds=kept.get("seconds"), templates=kept.get("templates"), **verdict,
                              **({"asked": asked} if asked else {}), **({"late": True} if post is not None and quiet else {})))
    if first_day:
        _first_day(store, part, slug_pc, key, counts, bool(skipped), post is not None)
    elif asked:
        _note_asked(store, part, slug_pc, asked, key, counts, bool(skipped), post is not None)
    store.events([dict(what="program skipped" if skipped else "program checked", pc=slug_pc, program=key, version=v, by=ver["by"], counts=counts,
                       mpf=ver["mpf"], dxf=ver["dxf"], again=go == "decide", message=mid if post else None, seconds=kept.get("seconds"),
                       **verdict)], part)
    done["skipped" if skipped else "checked"] += 1
    done["queued"] += 1 if post else 0
    secs = kept.get("seconds") or {}
    how = (" (checked before)" if go == "decide" else f" (check {secs.get('check')} s)" if data else " (after the first pass)")
    c = counts or {}
    log.info("cnc check: %s%.1f s%s, %d template(s) given, %d CRITICAL %d WARNING %d CHECK, %s%s", "skipped, " if skipped else "",
             time.monotonic() - t0, how, kept.get("templates") or 0, c.get("CRITICAL", 0), c.get("WARNING", 0), c.get("CHECK", 0),
             f"message: {post[0]}" if post else "no message", f", {waited:.0f} s after its last file" if waited is not None else "")
    return "skipped" if skipped else "checked"


def waiting_others(store, part: str, look: bool = False) -> list:
    """WhatsApp's queue of every manager's programs (Task 71), in the order they were saved: [(key, entry)] of the list of
    skipped programs: those that arrived after WhatsApp was switched to every program, and whose check for WhatsApp has not
    been made. Never one of the first day, or of older files asked for; nor one that a service from before Task 77 put back
    to post again (`repost`). look: only look, and write nothing (`scope_since`)."""
    since = scope_since(store) if look else note_scope(store)
    listed = ((store.get(f"{part}state/skipped.json") or {}).get("programs") or {}) if on("whatsapp") and since else {}
    out = [(pk, e) for pk, e in listed.items() if isinstance(e, dict) and not e.get("wa") and not e.get("repost") and not e.get("quiet")
           and _t(e.get("arrived")) is not None and str(e["arrived"]) >= since]
    return sorted(out, key=lambda x: (str(x[1].get("mtime") or x[1].get("arrived") or ""), x[0]))


def _other_done(store, part: str, pk: str, version: str, what: str) -> None:
    """Marks a program of the list of skipped ones as through for WhatsApp, unless a newer version of it is there by now."""
    def change(old):
        e = ((old or {}).get("programs") or {}).get(pk)
        if e is None or e.get("version") != version or e.get("wa") == what:
            return None
        e["wa"] = what
        return old
    store.update(f"{part}state/skipped.json", change)


def _recent_other(store, part: str, row: dict, info: dict) -> None:
    """Adds what came of the check for WhatsApp to the program's line of the last programs (/cnc/status)."""
    def change(old):
        for r in (old or {}).get("programs") or []:
            if all(r.get(k) == row[k] for k in ("pc", "key", "version", "n")):
                r["other"] = info
                return old
        return None
    store.update(f"{part}state/recent.json", change)


def _sources(got: dict) -> dict:
    """What the check of another manager's program was made with (examine_other), for its message."""
    return dict(drawn_by=list(got.get("drawn_by") or []), forms=bool(got.get("forms")), files=got.get("files") or {})


def run_other(store, part: str, pk: str, entry: dict, who: str, done: dict) -> str:
    """The run for one program that is not the shop's job, for WhatsApp alone (Task 71): claim it, find out what can be
    known of its job, check it with that, and post what the shop's own jobs get there: a report with a CRITICAL or a
    WARNING, or "clean now". Telegram gets nothing: for it the program stays skipped. (A test upload's report goes to
    Telegram instead, Task 77.) Kept on the version (`other`) and, for the next one, as WhatsApp's own last message
    (`posted_whatsapp`). A failure is tried again by the next sweeps, three times in all (twice when it took too long:
    Telegram may wait behind it), and told in the status, not in a chat. Returns what happened."""
    path = f"{part}programs/{pk}.json"
    slug_pc, key = pk.split("/", 1)
    v, st, now = entry["version"], {}, store.now()

    def claim(old):
        st.clear()
        st["go"] = "nothing"
        if old is None:
            return None
        mpf, dxf, _, newest, _ = current(old)
        ver = (old.get("versions") or {}).get(v)
        if ver is None or newest != v or old.get("decided") != v or not ver.get("skipped"):
            return None                              # a newer version is there, or it is the shop's own job by now
        o = ver.get("other") or dict(tries=0)
        if o.get("done"):
            return None
        c = o.get("claim") or {}
        if c.get("by") not in (None, who) and _age(store, c.get("at")) < CLAIM_S:
            st["go"] = "claimed"
            return None
        if o["tries"] >= TRIES:
            st["go"] = "give up"
            o.update(done=now, claim=None, failed=True)
        else:
            st["go"] = "check"
            o.update(tries=o["tries"] + 1, claim=dict(by=who, at=now))
        ver["other"] = o
        st.update(mpf=mpf, dxf=dxf)
        return old
    rec, _ = store.update(path, claim)
    if st["go"] == "claimed":
        return "claimed"
    if st["go"] == "nothing":
        _other_done(store, part, pk, v, "not needed")
        return "nothing"
    name, n = rec["name"], int(rec.get("decisions") or 0)
    row = dict(pc=slug_pc, key=key, version=v, n=n)
    if st["go"] == "give up":
        _other_done(store, part, pk, v, "failed")
        _recent_other(store, part, row, dict(failed=True, posted="the check failed"))
        log.warning("cnc others: a check given up after %d tries", TRIES)
        return "failed"
    mid = f"p-{slug_pc}-{key}-{v}-{n}-w"
    t0 = time.monotonic()
    try:
        got = examine_other(store, part, name, st["mpf"], st["dxf"], pk, lambda sent: learn(store, part, pk, name, sent, st["mpf"], st["dxf"]))
        data = got["data"]
        kept = dict(result=f"{part}results/{pk}/{v}-w.json", report=store.put_file(str(data.get("report") or "").encode("utf-8"), part)[0],
                    picture=store.put_file(got["picture"], part)[0] if got.get("picture") else None, seconds=got.get("seconds"),
                    templates=got.get("templates"))
        store.b.write(kept["result"], js._dump(data))
        rows = [_row(f) for f in data.get("findings") or [] if f.get("level") in LEVELS]
        last = rec.get("posted_whatsapp") or rec.get("posted")
        before = save_before(store, rec, v, last, "whatsapp")        # Task 73
        post = what_to_post(last, rows, False, saves=(before, data) if before else None)
        if post is not None and (post[0] not in whatsapp.KINDS or not on("whatsapp")):
            post = None                              # a clean program stays silent
        other = _sources(got)
        if post is not None:
            shots, missed = program_photos(store, part, mid, name, data, post, hd=not part, lines_only=True, slab=bool(part))
            files = shots + program_files(name, data, kept, noted_report(store, part, kept, missed))
            line, word = saved_line(before, data), fixed_word(before, data)
            queue(store, part, mid, "program", program_text(name, data, post, rows, None, line, word), files,
                  event=dict(pk=pk, version=v, name=name, data=data, post=post[0], result=kept["result"], other=other),
                  wa=None if part else whatsapp.spec(name, data, post, None, files, got.get("crm"), other=other, saved=line, fixed_as=word),
                  only=["telegram" if part else "whatsapp"])
        paths = tick(store, part, pk, v, data, set(rec.get("areas") or []))      # its cuts: stone already cut from a slab is told by them
        counts = {lv: int((data.get("counts") or {}).get(lv, 0)) for lv in ("CRITICAL", "WARNING", "CHECK", "NOTE", "INFO")}
        lost = {}

        def close(old):
            lost.clear()
            ver = ((old or {}).get("versions") or {}).get(v) or {}
            o = ver.get("other") or {}
            if (o.get("claim") or {}).get("by") != who:
                lost["it"] = True                    # another worker took this run over: its result stands
                return None
            at = store.now()
            o.update(done=at, claim=None, error=None, by=f"cnc-check {_short(data.get('version') or '', 12)}", counts=counts, findings=rows,
                     message=mid if post else None, posted=post[0] if post else None, sources=other, **kept)
            ver["other"] = o
            old["areas"] = paths
            if post is not None:
                old["posted_whatsapp"] = dict(version=v, at=at, message=mid, kind=post[0], findings=post[1])
            return old
        store.update(path, close)
        if lost:
            return "claimed"
    except Exception as exc:                         # noqa: BLE001  (kept on the version, tried again by the next sweep)
        words = str(exc) if isinstance(exc, (CheckFailed, js.StoreError)) else f"the check failed ({type(exc).__name__})"

        def note(old):
            o = (((old or {}).get("versions") or {}).get(v) or {}).get("other")
            if not o or (o.get("claim") or {}).get("by") != who:
                return None
            o.update(claim=None, error=_short(words, 300))
            if "took more than" in words:                # the same files take as long the next time: once more, and no third time
                o["tries"] = max(int(o.get("tries") or 0), TRIES - 1)
            return old
        store.update(path, note)
        done["failed"] += 1
        log.warning("cnc others: a check failed (%s)", type(exc).__name__)
        store.events([dict(what="program check for whatsapp failed", pc=slug_pc, program=key, version=v, why=_short(words, 300))], part)
        later(60.0)
        return "failed"
    _other_done(store, part, pk, v, post[0] if post else "clean")
    _recent_other(store, part, row, dict(counts=counts, posted=post[0] if post else None, message=mid if post else None, seconds=kept["seconds"]))
    store.events([dict(what="program checked for whatsapp", pc=slug_pc, program=key, version=v, counts=counts, message=mid if post else None,
                       moraware=(got.get("crm") or {}).get("strength") or (got.get("crm") or {}).get("status"), drawings=len(other["drawn_by"]),
                       seconds=kept["seconds"])], part)
    done["others"] = done.get("others", 0) + 1
    done["queued"] += 1 if post else 0
    log.info("cnc others: checked in %.1f s, %d drawing(s) given, %d CRITICAL %d WARNING %d CHECK, %s", time.monotonic() - t0, kept["templates"] or 0,
             counts["CRITICAL"], counts["WARNING"], counts["CHECK"], f"message: {post[0]}" if post else "no message")
    return "checked"


def _failed(store, part, pk, who, v, name, n, mid, first_day, words, done, kind, asked=None) -> str:
    """A run that gave no result: the reason is kept on the version. After three, the shop gets one message and the
    version is closed, so the next sweep leaves it alone. (A program of the first-day batch, or one the shop asked for,
    gets no message of its own: it is counted in that batch's summary.)"""
    quiet = first_day or bool(asked)
    path = f"{part}programs/{pk}.json"
    slug_pc, key = pk.split("/", 1)
    final = {}

    def note(old):
        final.clear()
        c = (old or {}).get("claim") or {}
        if old is None or c.get("by") != who or c.get("version") != v:
            return None
        ver = old["versions"][v]
        ver["error"] = words
        old["claim"] = None
        final.update(it=ver["tries"] >= TRIES, tries=ver["tries"])
        return old
    store.update(path, note)
    done["failed"] += 1
    log.warning("cnc check: failed (%s), try %s", kind, final.get("tries", "?"))
    events = [dict(what="program check failed", pc=slug_pc, program=key, version=v, why=words, tries=final.get("tries"))]
    if final.get("it"):
        if not quiet:
            queue(store, part, f"{mid}-failed", "failed",
                  f"{TITLE} · {_e(_short(name, 150))}\n✗ <b>The check of this program failed</b> ({final['tries']} tries): {_e(words)} "
                  "It was not checked.")

        def close(old):
            if old is None or v not in old.get("versions", {}):
                return None
            old["versions"][v]["failed"] = True
            old.update(decided=v, decisions=n)
            return old
        store.update(path, close)
        _unpend(store, part, pk, v)
        _recent(store, part, dict(at=store.now(), pc=slug_pc, key=key, program=name, version=v, n=n, counts=None, first_day=first_day,
                                  failed=True, error=words, message=None if quiet else f"{mid}-failed", posted=None if quiet else "failed",
                                  **({"asked": asked} if asked else {})))
        if first_day:
            _first_day(store, part, slug_pc, key, None)
        elif asked:
            _note_asked(store, part, slug_pc, asked, key, None)
        events.append(dict(what="program check given up", pc=slug_pc, program=key, version=v))
    store.events(events, part)
    return "failed"


# ---------------------------------------------------------------------------------------------------------------------
# the sweep
# ---------------------------------------------------------------------------------------------------------------------
def is_ready(store, entry: dict, courier: dict) -> bool:
    """The courier has said the folder is quiet since this program's last file, or that file came 30 seconds ago.
    Both times are to the microsecond, so a file that arrives in the second of an earlier "quiet" does not count as covered."""
    return (courier.get("settled_at") or "") >= entry["last_arrival"] or _age(store, entry["last_arrival"]) >= READY_AFTER_S


def _couriers(store, part: str) -> list:
    return [rec for path in store.b.names(f"{part}courier/") if not path.endswith(".files.json") for rec in [store.get(path)] if rec]


def summaries(store, part: str) -> None:
    """The first-day batch: when the courier has said it is through and none of its programs waits for a check, one
    summary instead of a message per program. It counts the shop's programs, and says in one line how many programs of
    other jobs were skipped."""
    pending = list(((store.get(f"{part}state/pending.json") or {}).get("programs") or {}).values())
    waiting = {e["pc"] for e in pending if e.get("initial")}
    couriers = _couriers(store, part)
    for rec in couriers:
        for rid in list(rec.get("summaries_due") or []):     # a request for older files that is through
            try:
                _request_summary(store, part, rec, rid, pending)
            except Exception as exc:                 # tried again by the next sweep; the other messages go out all the same
                log.warning("cnc sweep: the summary of a request for older files was not made (%s)", type(exc).__name__)
    for rec in couriers:
        if not rec.get("initial_done") or rec.get("initial_summary") or rec["slug"] in waiting:
            continue
        every = list((rec.get("initial_results") or {}).values())
        res = [r for r in every if not r.get("skipped")]
        others = len(every) - len(res)
        if every:
            failed = sum(1 for r in res if r.get("failed"))
            critical = sum(1 for r in res if r.get("critical"))
            warning = sum(1 for r in res if r.get("warning") and not r.get("critical"))
            checked = len(res) - failed
            queue(store, part, f"courier-{rec['slug']}-initial", "summary",
                  f"{TITLE} · the first day on {_e(rec['pc'])}\n{checked} program{'' if checked == 1 else 's'} of the last 30 days "
                  f"checked: {critical} with a CRITICAL, {warning} with a WARNING and no CRITICAL, {checked - critical - warning} with neither."
                  + (f" {failed} could not be checked." if failed else "") + _posted_words(res, " None was posted one by one.")
                  + (f"\n{others} program{' of other jobs was' if others == 1 else 's of other jobs were'} skipped." if others else ""))

        def change(old):
            if old is None or old.get("initial_summary"):
                return None
            old["initial_summary"] = store.now()
            return old
        store.update(courier_path(part, rec["slug"]), change)


def _posted_words(res: list, none: str = "") -> str:
    """A summary's words on the programs of its batch that had their own message (a CRITICAL saved in the last
    LATE_DAYS days); `none` when there were none."""
    n = sum(1 for r in res if r.get("posted"))
    if not n:
        return none
    return (f" {n} with a CRITICAL, saved in the last {LATE_DAYS} days, {'was' if n == 1 else 'were'} posted on "
            f"{'its' if n == 1 else 'their'} own; none of the others.")


def _request_summary(store, part: str, courier: dict, rid: str, pending: list) -> None:
    """One message for a request for older files that is closed, once none of the programs it brought waits for its
    check. A request that was cancelled before anything arrived gets none."""
    slug_pc = courier["slug"]
    if any(e.get("asked") == rid and e.get("pc") == slug_pc for e in pending):
        return
    path = request_path(part, slug_pc, rid)
    req = store.get(path)
    if req is not None and not req.get("closed"):
        return
    if req is not None and not req.get("summary"):
        if req.get("how") != "not opened" and (req.get("how") != "cancelled" or any(f["state"] == "arrived" for f in req["files"].values())):
            queue(store, part, f"request-{slug_pc}-{rid}", "summary", request_text(req))

        def mark(old):
            if old is None or old.get("summary"):
                return None
            old["summary"] = store.now()
            return old
        store.update(path, mark)
        state = request_state(req)
        store.events([dict(what="request for older files through", pc=slug_pc, request=rid, how=req.get("how"),
                           **{k: state[k] for k in ("files", "arrived", "dropped", "gave_up", "cancelled", "programs")})], part)

    def clear(old):
        if old is None or rid not in (old.get("summaries_due") or []):
            return None
        old["summaries_due"] = [r for r in old["summaries_due"] if r != rid]
        return old
    store.update(courier_path(part, slug_pc), clear)


# ---------------------------------------------------------------------------------------------------------------------
# the shop's one-off of Task 43: the quiet CRITICALs of the days before the rule
# ---------------------------------------------------------------------------------------------------------------------
def _arrival(rec: dict, ext: str, sha: str | None) -> dict | None:
    """The newest arrival of a program's file with these bytes."""
    rows = (rec.get("files") or {}).get(ext) or []
    return next((a for a in reversed(rows) if a.get("sha256") == sha), None) if sha else None


def late_candidates(store, part: str, since: str) -> list:
    """The programs that came quietly (the first-day batch, or asked for), are the shop's job, had a CRITICAL at their
    last check, were saved on or after `since` (YYYY-MM-DD, where the shop is) and never had a message with their
    problems: what the one-off posts. Each: dict(pk, version, name, saved (UTC), words). Oldest first."""
    tz = working_hours()["tz"] or timezone.utc
    first = datetime.strptime(since, "%Y-%m-%d").replace(tzinfo=tz).astimezone(timezone.utc)
    out = []
    for path in store.b.names(f"{part}programs/"):
        if not path.endswith(".json"):
            continue
        rec = store.get(path) or {}
        v = rec.get("decided")
        ver = (rec.get("versions") or {}).get(v) or {}
        if not ver.get("result") or ver.get("skipped") or ver.get("failed") or not (ver.get("initial") or ver.get("asked")):
            continue
        if scope() != "all" and ver.get("mine") not in ("shape", "name"):
            continue
        if not int((ver.get("counts") or {}).get("CRITICAL", 0)) or ((rec.get("posted") or {}).get("findings")):
            continue
        when, words = saved_at(dict(program=dict(sent=ver.get("sent"))), _arrival(rec, ".mpf", ver.get("mpf")), _arrival(rec, ".dxf", ver.get("dxf")))
        if when is not None and when < first:
            continue
        out.append(dict(pk=path[len(f"{part}programs/"):-len(".json")], version=v, name=rec.get("name"),
                        saved=when.strftime("%Y-%m-%dT%H:%M:%SZ") if when else None, words=words or ""))
    return sorted(out, key=lambda r: (r["saved"] or "", r["pk"]))


def post_late(store, part: str, row: dict, rid: str) -> str | None:
    """Posts one program of late_candidates on its own, marked as late (the orchestrator's turn as for any program with
    a CRITICAL), and notes it on the program. Returns the message's id; None when it had its message meanwhile."""
    path = f"{part}programs/{row['pk']}.json"
    rec = store.get(path) or {}
    v = row["version"]
    ver = (rec.get("versions") or {}).get(v) or {}
    if rec.get("decided") != v or ((rec.get("posted") or {}).get("findings")) or not ver.get("result"):
        return None
    data = store.get(ver["result"]) or {}
    rows = [_row(f) for f in data.get("findings") or [] if f.get("level") in LEVELS]
    post = ("problems", [r for r in rows if r["level"] in ("CRITICAL", "WARNING")])
    slug_pc, key = row["pk"].split("/", 1)
    mid = f"p-{slug_pc}-{key}-{v}-late"
    name = rec.get("name") or key
    wa = on("whatsapp") and not part                 # Task 68: a CRITICAL that came late goes to WhatsApp too
    shots, missed = program_photos(store, part, mid, name, data, post, hd=wa)
    files = shots + program_files(name, data, ver, noted_report(store, part, ver, missed))
    crm = program_crm(store, part, row["pk"], name, data) if wa else None                         # Task 70
    queue(store, part, mid, "program", program_text(name, data, post, rows, row["words"]), files,
          event=dict(pk=row["pk"], version=v, name=name, data=data, post="problems"),
          wa=whatsapp.spec(name, data, post, row["words"], files, crm) if wa else None)

    def note(old):
        if old is None or old.get("decided") != v or ((old.get("posted") or {}).get("findings")):
            return None
        old["posted"] = dict(version=v, at=store.now(), message=mid, kind="problems", findings=post[1], late=True, request=rid)
        old["versions"][v].update(message=mid, posted_late=True)
        return old
    store.update(path, note)
    store.events([dict(what="program posted late", pc=slug_pc, program=key, version=v, message=mid, request=rid)], part)
    return mid


def late_request(store, part: str) -> dict | None:
    """The one-off the shop asks for from its own PC (`job_store.py late`; Task 43, 2026-12-15): every program of
    late_candidates since the request's day gets its own message, marked as late. The sweep that finds the request
    open runs it once and writes into the request what it posted."""
    path = f"{part}{LATE_REQUEST}"
    st = {}

    def take(old):
        st.clear()
        if not old or old.get("done") or (old.get("taken") and _age(store, old["taken"]) < CLAIM_S):
            return None
        old["taken"] = store.now()
        st["req"] = dict(old)
        return old
    store.update(path, take)
    if not st:
        return None
    req, posted = st["req"], []
    rid = str(req.get("id") or "late")
    try:
        rows = late_candidates(store, part, str(req.get("since")))
    except ValueError:                               # a day that cannot be read: nothing is posted, and the request says so
        rows = None
    for row in rows or []:
        mid = post_late(store, part, row, rid)
        if mid:
            posted.append(dict(program=row["name"], saved=row["saved"], message=mid))

    def finish(old):
        if old is None:
            return None
        old.update(done=store.now(), posted=posted, problem=None if rows is not None else "the day could not be read")
        return old
    store.update(path, finish)
    store.events([dict(what="late posts through", request=rid, posted=len(posted))], part)
    log.info("cnc late posts: %d program(s) posted", len(posted))
    return dict(req, posted=posted)


def late_pending(store, part: str = "") -> bool:
    """A one-off asked for and not run yet (the service looks at the start, so it need not wait for a watch): the late
    posts of Task 43, or the re-post of Task 59."""
    req = store.get(f"{part}{LATE_REQUEST}")
    again = store.get(f"{part}{REPOST_REQUEST}")
    return (bool(req) and not req.get("done")) or (bool(again) and not again.get("done"))


def look_again(store, part: str, pk: str, tag: str, group: bool = False, test: bool = False) -> dict:
    """A program's newest files, checked by this build and put into words as a first message about them, another manager's
    program too: what a re-post posts (repost_one), and what the test round on the shop's own PC shows before a new build
    goes live. It leaves the program's record as it is: its results, and what each chat was told last. tag: ends the
    message's id; group: also what WhatsApp gets (`wa`), with its larger pictures; test: a clean program too (whatsapp.spec), and the
    slab's photo, because a test goes to Telegram.
    Returns dict(program, name, version, message: its id) and post, data, rows, files, text, wa, result, other; or, when
    there is no such message, the `problem`; or `queued` when it is in the outbox already."""
    rec = store.get(f"{part}programs/{pk}.json") or {}
    mpf, dxf, _, v, _ = current(rec)
    if mpf is None:
        return dict(program=pk, problem="it is not in the job record")
    name, mid = rec["name"], f"p-{pk.replace('/', '-')}-{v}-{tag}"
    out = dict(program=pk, name=name, version=v)
    if store.get(f"{part}outbox/{mid}.json") is not None:
        return dict(out, message=mid, queued=True)
    got, other = examine(store, part, name, mpf, dxf, pk), None
    if got.get("skipped"):                           # another manager's: checked as for WhatsApp (run_other)
        got = examine_other(store, part, name, mpf, dxf, pk, lambda sent: learn(store, part, pk, name, sent, mpf, dxf))
        other = _sources(got)
    data = got["data"]
    rows = [_row(f) for f in data.get("findings") or [] if f.get("level") in LEVELS]
    problems = [r for r in rows if r["level"] in ("CRITICAL", "WARNING")]
    if group and not problems and not test:
        return dict(out, problem="it is clean, and the group gets nothing about a clean program")
    kept = dict(result=f"{part}results/{pk}/{v}-again.json", report=store.put_file(str(data.get("report") or "").encode("utf-8"), part)[0],
                picture=store.put_file(got["picture"], part)[0] if got.get("picture") else None)
    store.b.write(kept["result"], js._dump(data))
    post = ("problems", problems) if problems else ("clean", [])
    before = save_before(store, rec, v, None, "whatsapp" if group or other is not None else "telegram")
    line, word = saved_line(before, data), fixed_word(before, data)
    shots, missed = program_photos(store, part, mid, name, data, post, hd=group, lines_only=group, slab=test or not group)
    files, wa = shots + program_files(name, data, kept, noted_report(store, part, kept, missed)), None
    if group:
        crm = got.get("crm") if other is not None else program_crm(store, part, pk, name, data, mpf, dxf)
        wa = whatsapp.spec(name, data, post, None, files, crm, other=other, saved=line, fixed_as=word, test=test)
    return dict(out, message=mid, post=post, data=data, rows=rows, files=files, text=program_text(name, data, post, rows, None, line, word), wa=wa,
                result=kept["result"], other=other)


def repost_one(store, part: str, pk: str, rid: str, group: bool) -> dict:
    """One program of a re-post: as a test in Telegram, or (group) as a real report in WhatsApp. The program's next message
    goes on from what each chat was told before: `posted` and `posted_whatsapp` stay. (Before Task 77 a re-post forgot both,
    and a test left the group's next "Saved again …" speaking of a message it never got.) A report that the group does get
    is noted as its last one. The message's id is the request's: a request that is run twice posts once. Returns
    dict(program, name, version) with the `message`, or with the `problem`."""
    if not on("whatsapp" if group else "telegram"):
        return dict(program=pk, problem="WhatsApp is off" if group else "Telegram is off")
    got = look_again(store, part, pk, js.slug(rid), group=group)
    out = {k: got[k] for k in ("program", "name", "version", "message", "problem") if k in got}
    if "message" not in out or got.get("queued"):
        return out
    v, mid, post = got["version"], got["message"], got["post"]
    queue(store, part, mid, "program", got["text"], got["files"],
          event=dict(pk=pk, version=v, name=got["name"], data=got["data"], post=post[0], result=got["result"],
                     **({"other": got["other"]} if got["other"] is not None else {})),
          wa=got["wa"], only=["whatsapp" if group else "telegram"], test=not group)
    if group:
        def told(old):
            if old is None:
                return None
            old["posted_whatsapp"] = dict(version=v, at=store.now(), message=mid, kind=post[0], findings=post[1], result=got["result"], request=rid)
            return old
        store.update(f"{part}programs/{pk}.json", told)
    return out


def repost_request(store, part: str, beat=None) -> dict | None:
    """The shop's one-off of Task 59 (`job_store.py repost`): the programs it names are checked again by the service as it is
    now and posted as new messages, once (repost_one). Since Task 77 that is a test: in Telegram alone, with "[TEST]" in
    front, whichever chats an older tool wrote into the request; also a clean program, and one that came quietly. The shop,
    2026-12-23: "all tests must be coming to telegram group only (CNC checker) not the group where I added all people
    already". One way on purpose: `for_the_group` in the request sends the real report to WhatsApp, and there alone.
    The sweep that finds the request open takes it, after the day's own programs; one that stopped half way is taken again
    after five minutes. beat: called before each program, so that a sweep at work is not taken for dead."""
    path = f"{part}{REPOST_REQUEST}"
    st = {}

    def take(old):
        st.clear()
        if not old or old.get("done") or (old.get("taken") and _age(store, old["taken"]) < CLAIM_S):
            return None
        old["taken"] = store.now()
        st["req"] = dict(old)
        return old
    store.update(path, take)
    if not st:
        return None
    req, rows = st["req"], []
    rid, group = str(req.get("id") or "repost"), req.get("for_the_group") is True and not part
    for pk in [str(x) for x in req.get("programs") or [] if isinstance(x, str) and "/" in x]:
        if stopping.is_set() or (beat is not None and not beat()):
            return None
        try:
            rows.append(repost_one(store, part, pk, rid, group))
        except Exception as exc:                     # said in the request; the other programs go on
            words = str(exc) if isinstance(exc, (CheckFailed, js.StoreError)) else f"the check failed ({type(exc).__name__})"
            rows.append(dict(program=pk, problem=_short(words, 300)))

    def finish(old):
        if old is None:
            return None
        old.update(done=store.now(), posted=rows)
        return old
    store.update(path, finish)
    ok = sum(1 for r in rows if r.get("message"))
    store.events([dict(what="programs posted again", request=rid, test=not group, posted=ok, problems=len(rows) - ok)], part)
    log.info("cnc repost: %d program(s) checked and posted again %s, %d not", ok, "for the group" if group else "as tests", len(rows) - ok)
    return dict(req, posted=rows)


def watch(store) -> None:
    """The courier watch: inside working hours, a courier not heard from today by an hour after the day began, or heard
    today and then not for 20 minutes, gives one message, once a day at most. (Its first heartbeat after that says it is
    back: heartbeat.)"""
    hours = working_hours()
    if hours["tz"] is None:
        return
    here = local(store, hours)
    minute = here.hour * 60 + here.minute
    if here.weekday() not in hours["days"] or not hours["start"] <= minute < hours["end"]:
        return
    today = here.date().isoformat()
    for rec in _couriers(store, ""):
        heard = _t(rec.get("heard"))
        if heard is None or rec.get("retired"):
            continue
        heard = heard.astimezone(hours["tz"])
        if heard.date() == here.date():
            silent = here - heard >= timedelta(minutes=SILENT_MIN)
        else:
            silent = minute >= hours["start"] + MORNING_MIN
        if not silent or (rec.get("alert") or {}).get("date") == today:
            continue
        queue(store, "", f"courier-{rec['slug']}-silent-{today}", "courier",
              f"<b>The courier on {_e(rec['pc'])} has not been heard from since {heard.strftime('%a %m-%d %H:%M')}.</b> "
              "Programs sent to the saw are not being checked.")

        def change(old):
            if old is None or (old.get("alert") or {}).get("date") == today:
                return None
            old["alert"] = dict(date=today, at=store.now(), since=rec.get("heard"), back=None)
            return old
        store.update(courier_path("", rec["slug"]), change)
        store.events([dict(what="courier silent", pc=rec["slug"], since=rec.get("heard"))])


def _sweep_lock(store, who: str, how: str, watching: bool = False) -> tuple:
    """One sweep at a time for the whole store. Returns (yes, watch).
    take: yes when this worker has it now; else the worker that has it is told to go round once more before it stops
    (and to look for a silent courier too, when `watching`). beat: yes while it is still mine. done: let go, unless
    another sweep was asked for meanwhile: then yes, go round again, and `watch` says whether that one wanted the watch."""
    out = {}

    def change(old):
        out.clear()
        rec = old or dict(schema=SCHEMA, by=None, at=None, beat=None, wanted=False, watch=False)
        mine = rec.get("by") == who
        out["watch"] = False
        if how == "take":
            if rec.get("by") and not mine and _age(store, rec.get("beat")) < CLAIM_S:
                out["yes"] = False
                if rec.get("wanted") and (rec.get("watch") or not watching):
                    return None
                rec.update(wanted=True, watch=bool(rec.get("watch")) or watching)
                return rec
            out["yes"] = True
            rec.update(by=who, at=store.now(), beat=store.now(), wanted=False, watch=False)
            return rec
        if not mine:
            out["yes"] = False
            return None
        if how == "beat":
            out["yes"] = True
            rec["beat"] = store.now()
            return rec
        out.update(yes=bool(rec.get("wanted")), watch=bool(rec.get("watch")))     # done
        if out["yes"]:
            rec.update(wanted=False, watch=False, beat=store.now())
        else:
            rec.update(by=None, beat=None)
        return rec
    store.update("state/sweep.json", change)
    return out["yes"], out["watch"]


def _for_whatsapp(store, who: str, done: dict, beat, busy, looked: set) -> bool:
    """What a sweep does when nothing for Telegram is left (Task 71): WhatsApp's waiting messages, then every manager's
    programs, each checked and its message sent. Stops as soon as a program comes in, and returns True: that is looked
    at first, so Telegram never waits for this."""
    for part in PARTS:
        chats = CHANNELS if part else ("whatsapp",)  # a test upload of another manager's program: its report goes to Telegram (Task 77)
        if deliver(store, part, who, done, beat, chats=chats, busy=busy):
            return not stopping.is_set()
        for pk, e in waiting_others(store, part):
            if (part, pk, e["version"]) in looked:
                continue
            if busy():
                return not stopping.is_set()
            if not beat():
                return False
            looked.add((part, pk, e["version"]))
            run_other(store, part, pk, e, who, done)
            if deliver(store, part, who, done, beat, chats=chats, busy=busy):
                return not stopping.is_set()
    return False


stopping = threading.Event()     # set when the worker shuts down: the sweep stops after the run in hand


def sweep(store, who: str | None = None, watching: bool = False) -> dict:
    """Checks every ready version that has no result, oldest first, and sends what waits in the outbox; with `watching`
    also looks for a silent courier. Running it twice, or in two workers at once, gives the same result as once."""
    who = who or _who()
    done = dict(ran=False, checked=0, skipped=0, failed=0, queued=0, sent=0, not_sent=0)     # and `others`, when one was checked
    t0 = time.monotonic()
    if not _sweep_lock(store, who, "take", watching)[0]:
        return done
    done["ran"] = True
    tried, looked = set(), set()
    beat = lambda: _sweep_lock(store, who, "beat")[0]        # noqa: E731

    def busy() -> bool:
        """A program came in that this sweep has not looked at: it goes before anything for WhatsApp (Task 71)."""
        for part in PARTS:
            for pk, e in ((store.get(f"{part}state/pending.json") or {}).get("programs") or {}).items():
                if (part, pk) not in tried and is_ready(store, e, store.get(courier_path(part, e["pc"])) or {}):
                    return True
        return stopping.is_set()
    try:
        while True:
            ran = 0
            for part in PARTS:
                if scope() == "mine":
                    redecide(store, part)            # a template came in: the skipped programs it could belong to wait again
                entries = (store.get(f"{part}state/pending.json") or {}).get("programs") or {}
                couriers, ready = {}, []
                for pk, e in entries.items():
                    if (part, pk) in tried:
                        continue
                    if e["pc"] not in couriers:
                        couriers[e["pc"]] = store.get(courier_path(part, e["pc"])) or {}
                    if is_ready(store, e, couriers[e["pc"]]):
                        ready.append((e.get("mtime") or e["last_arrival"], e["last_arrival"], pk))
                for _, _, pk in sorted(ready):       # in the order the files were saved: each check knows the ones before it
                    if stopping.is_set() or not beat():
                        return done
                    tried.add((part, pk))
                    run_one(store, part, pk, who, done)
                    ran += 1
                    deliver(store, part, who, done, beat, chats=("telegram",))
                try:
                    late_request(store, part)            # the shop's one-off of Task 43, when it is asked for
                except Exception as exc:                 # taken again after five minutes; the other messages go out all the same
                    log.warning("cnc sweep: the late posts were not made (%s)", type(exc).__name__)
                try:
                    repost_request(store, part, beat)    # the shop's one-off of Task 59: these programs, checked and posted anew
                except Exception as exc:
                    log.warning("cnc sweep: the repost was not made (%s)", type(exc).__name__)
                summaries(store, part)
                if watching and not part:
                    watch(store)
                deliver(store, part, who, done, beat, chats=("telegram",))
            if stopping.is_set():
                break
            if not ran:
                if _for_whatsapp(store, who, done, beat, busy, looked):
                    watching = False                     # something for Telegram came in meanwhile: that first
                    continue
                if stopping.is_set():
                    break
                again, watching = _sweep_lock(store, who, "done")
                if not again:
                    break
            else:
                watching = False                         # looked once; a later round looks again only when asked to
    finally:
        if stopping.is_set() or sys.exc_info()[0] is not None:
            _sweep_lock(store, who, "done")
            _sweep_lock(store, who, "done")              # twice: once may only have taken the "once more" away
        if done["checked"] or done["skipped"] or done.get("others") or done["failed"] or done["sent"] or done["not_sent"]:
            log.info("cnc sweep: %d checked, %d skipped, %d checked for WhatsApp alone, %d failed, %d message(s) queued, %d sent, %d not sent, %.1f s",
                     done["checked"], done["skipped"], done.get("others", 0), done["failed"], done["queued"], done["sent"], done["not_sent"], time.monotonic() - t0)
    return done


# ---- started by a route, in this worker, without waiting for it
_kick = threading.Lock()
_state = dict(running=False, again=False, watching=False)
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cnc-sweep")


def kick(watching: bool = False) -> None:
    """Starts the sweep in this worker and returns at once. While one runs here, a second call makes it go round again."""
    with _kick:
        _state["watching"] = _state["watching"] or watching
        if _state["running"]:
            _state["again"] = True
            return
        _state["running"] = True
    _pool.submit(_loop)


awake = threading.Event()        # set when the service starts: only there may a timer start a sweep
_timer = dict(it=None, at=0.0)


def later(seconds: float) -> None:
    """A sweep after so many seconds, for what waits for WhatsApp (the hour is full, a try to come): in the evening and on
    a weekend no courier's heartbeat and no watch would start one (Task 71). One timer at a time, the sooner one."""
    if not awake.is_set() or stopping.is_set():
        return
    seconds = min(max(float(seconds), 5.0), 3600.0) + 1.0
    with _kick:
        old, at = _timer["it"], time.monotonic() + seconds
        if old is not None and old.is_alive():
            if _timer["at"] <= at + 1.0:
                return
            old.cancel()
        t = threading.Timer(seconds, kick)
        t.daemon = True
        _timer.update(it=t, at=at)
        t.start()


def work_waiting(store) -> bool:
    """Something for WhatsApp waits in the job record: a message, or another manager's program. The service looks when it
    starts, so that a restart in the evening does not leave it until the morning."""
    for part in PARTS:
        if waiting_others(store, part):
            return True
        for mid in (store.get(f"{part}state/outbox.json") or {}).get("waiting") or []:
            msg = store.get(f"{part}outbox/{mid}.json") or {}
            s = _chat_part(msg, "whatsapp") if "whatsapp" in _chats(msg) else {}
            if s and not s.get("delivered") and not s.get("gave_up"):
                return True
    return False


def _loop() -> None:
    while True:
        with _kick:
            watching, _state["watching"], _state["again"] = _state["watching"], False, False
        try:
            store = js.open_store()
            if store is not None:
                sweep(store, watching=watching)
        except Exception as exc:                     # the next heartbeat starts the next sweep
            log.warning("cnc sweep: stopped (%s)", type(exc).__name__)
        with _kick:
            if not _state["again"] or stopping.is_set():
                _state["running"] = False
                return


# ---------------------------------------------------------------------------------------------------------------------
# /cnc/status
# ---------------------------------------------------------------------------------------------------------------------
def status(store) -> dict:
    """The courier's state (with its open or last request for older files: asked, arrived, waiting, dropped, given
    up), the last 20 programs with whose job each is and its counts by level, how many were skipped today, what is
    waiting for its check, and the messages not delivered: for the shop, and for finding faults. The test part of the
    store is under "test". It writes nothing: it is read on the shop's PC too, straight from the live record."""
    url, why = notify_address()
    wa_url, wa_why = whatsapp_address()
    chats, chats_problem = channels()
    hours = working_hours()
    today = local(store, hours).date()
    out = dict(settings=dict(courier_key=courier_key_problem() or "set", notify="set" if url else why, post="all" if post_all() else "problems",
                             scope=scope(), hours=hours["text"], time_zone=hours["zone"], problem=hours["problem"] or chats_problem,
                             channels=chats, whatsapp="set" if wa_url else wa_why, scope_whatsapp=scope("whatsapp"),
                             whatsapp_every_program_since=scope_since(store),
                             whatsapp_reports_last_hour=sum(1 for t in (store.get(HOUR_STATE) or {}).get("sent") or [] if _age(store, t) < 3600.0),
                             whatsapp_pictures=whatsapp.picture_format() + (" and the sheet as a file" if whatsapp.sheet_file() else "")),
               sweep={k: v for k, v in (store.get("state/sweep.json") or {}).items() if k in ("by", "at", "beat", "wanted")}, now=store.now())
    for part in PARTS:
        couriers = []
        for rec in _couriers(store, part):
            first = rec.get("initial_results") or {}
            rid = rec.get("request") or next(iter(rec.get("asked") or []), None)      # the open request, or the last one
            try:
                req = store.get(request_path(part, rec["slug"], rid)) if rid else None
                state = request_state(req) if req else None
            except Exception:                        # a request that cannot be read is not shown; the rest of the status is
                state = None
            couriers.append({**{k: rec.get(k) for k in ("pc", "version", "folder", "first_heard", "heard", "files", "sent", "waiting", "last_error",
                                                        "settled", "settled_at", "initial_done", "initial_summary", "uploads", "alert")},
                             "missing": (rec.get("listing") or {}).get("missing", 0), "first_day_programs": len(first),
                             "request": state})
        pend = (store.get(f"{part}state/pending.json") or {}).get("programs") or {}
        waiting = [dict(program=pk, last_arrival=e.get("last_arrival"), first_day=bool(e.get("initial"))) for pk, e in sorted(pend.items())]
        outbox = []
        for mid in (store.get(f"{part}state/outbox.json") or {}).get("waiting") or []:
            msg = store.get(f"{part}outbox/{mid}.json")
            if msg is not None and not _done(msg):
                row = {k: msg.get(k) for k in ("id", "kind", "created", "tries", "last_try", "last_error", "gave_up")}
                row.update(channels=_chats(msg), delivered=msg.get("delivered"))     # (tries ... delivered: Telegram's)
                if msg.get("whatsapp"):
                    wa = msg["whatsapp"]
                    row["whatsapp"] = dict({k: wa.get(k) for k in ("tries", "last_try", "last_error", "gave_up", "delivered", "posted")},
                                           posts=1 + len(wa.get("media") or []))
                outbox.append(row)
        skipped = ((store.get(f"{part}state/skipped.json") or {}).get("programs") or {}).values()
        here = lambda text: _t(text).astimezone(hours["tz"]).date() if _t(text) and hours["tz"] is not None else None      # noqa: E731
        block = dict(couriers=couriers,
                     programs=[dict(p, whose=whose(p)) for p in ((store.get(f"{part}state/recent.json") or {}).get("programs") or [])[:20]],
                     skipped_today=sum(1 for e in skipped if here(e.get("at")) == today), waiting=waiting, outbox=outbox,
                     whatsapp_waiting=len(waiting_others(store, part, look=True)))
        if part:
            out["test"] = block
        else:
            out.update(block)
    return out
