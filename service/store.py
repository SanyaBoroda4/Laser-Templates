"""The job record: one store that every agent writes what it measured into, and reads what the others wrote.

The template check and the CNC check do not send each other messages. Each writes its facts here; the other reads
them. This module is the store itself and what the template check writes into it. The CNC side follows.

Two backends behind one interface, chosen by the setting JOB_STORE:

    dir:<folder>                      plain files: for the tests, and for work on one PC
    blob:<account url>/<container>    Azure Blob Storage, signed in with the app's own identity (DefaultAzureCredential):
                                      no account key and no connection string anywhere

Not set: the store is off, and the service behaves as it did before there was one.

The rules of the store:
  - Files are kept for ever and never changed. A file is stored under its SHA-256, so the same file sent twice is one
    file, and every version of a template stays.
  - Records are JSON with a `schema` number. A record is written only if it has not changed since it was read (its
    ETag); on a conflict it is read again and the change is made again. Two writers at once both end up in the record.
  - Facts carry where they come from: who wrote them (`by`: "template-check 0.32"), from which file (its SHA-256 and
    the names it arrived under), and when.
  - Every handler gives the same result when it runs twice. Storing the same template again changes nothing.
  - An event log: one line per thing that happened, appended and never changed, so a message can be traced to the files
    it came from.

What is stored:

    files/<sha256>                    the bytes of every DXF received (the names it arrived under are in its record,
                                      and in the event of its first storing)
    templates/<sha256>.json           one per DXF: the names it arrived under, the job, the emails it came in, when it
                                      was received, the checker's version, the counts and the CRITICAL, WARNING and
                                      CHECK findings, and the facts of the template (checker/template_check.py: facts).
                                      `mine`: it came in an email the templater sent the shop, so the CNC check counts
                                      it (set by the route that stored it, never taken away). `said`: his own words in
                                      its thread, those he wrote later too (service/later.py)
    areas/<customer>/<area>.json      the templates of that area, newest first; the newest is the current one. An
                                      older one is kept
    index/pieces.json                 one line per template piece and black outline: its area in square inches, its
                                      size, its template. The link reads it first and opens only the templates that
                                      can fit. Also one line per template (`templates`: its job, its customer, when it
                                      came in, `mine`). It can be made again from the records at any time (rebuild_index)
    state/templates.json              when a template record was last written: the CNC inbox then looks again at the
                                      programs it skipped
    events/<date>.jsonl               the event log
    programs/, courier/, outbox/, state/    the CNC side (service/cnc.py), which also adds `programs` and `stand` to
                                      the area records: the checklist of each area
    test/...                          the same for test uploads: a part of the store that can be wiped (wipe)

Nothing here logs a file name, a customer name or file contents. An error is said in a few plain words.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from service import later

SCHEMA = 1
FLAGGED = ("CRITICAL", "WARNING", "CHECK")
TRIES = 8                    # times a record is read again and changed again when another writer got there first
LOCK_WAIT_S = 10.0           # dir backend: how long one writer waits for another
BLOB_TIMEOUTS = dict(connection_timeout=4, read_timeout=8, retry_total=2)


class StoreError(Exception):
    """The store could not be read or written. Its text is a few plain words: never a file name or file contents."""


class Conflict(StoreError):
    """A record changed between reading it and writing it (or a file that must be new is already there)."""


# ---------------------------------------------------------------------------------------------------------------------
# the two backends: read, write (always, only if unchanged, or only if new), append, names
# ---------------------------------------------------------------------------------------------------------------------
class DirBackend:
    """Plain files in a folder. A write is one rename; a lock file makes "read, compare, write" one step for the writers
    of one PC, in one process or several."""

    def __init__(self, folder):
        self.root = Path(folder)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, path: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*", path) or ".." in path:
            raise StoreError("not a path of the store")
        return self.root / path

    class _Locked:
        def __init__(self, backend):
            self.b, self.file = backend, backend.root / ".lock"

        def __enter__(self):
            self.b._lock.acquire()
            end = time.monotonic() + LOCK_WAIT_S
            while True:
                try:
                    os.close(os.open(self.file, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                    return self
                except FileExistsError:
                    if time.monotonic() > end:       # a writer that died left it: take it over
                        return self
                    time.sleep(0.01)
                except OSError:
                    self.b._lock.release()
                    raise

        def __exit__(self, *exc):
            try:
                os.unlink(self.file)
            except OSError:
                pass
            self.b._lock.release()

    def read(self, path: str):
        try:
            data = self._path(path).read_bytes()
        except FileNotFoundError:
            return None
        return data, hashlib.sha256(data).hexdigest()

    def write(self, path: str, data: bytes, etag: str | None = None, new: bool = False) -> None:
        target = self._path(path)
        with self._Locked(self):
            have = self.read(path)
            if new and have is not None:
                raise Conflict("already there")
            if etag is not None and (have is None or have[1] != etag):
                raise Conflict("changed since it was read")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".part")
            tmp.write_bytes(data)
            os.replace(tmp, target)

    def append(self, path: str, data: bytes) -> None:
        target = self._path(path)
        with self._Locked(self):
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "ab") as fh:
                fh.write(data)

    def exists(self, path: str) -> bool:
        return self._path(path).is_file()

    def delete(self, path: str) -> None:
        with self._Locked(self):
            try:
                self._path(path).unlink()
            except FileNotFoundError:
                pass

    def names(self, prefix: str) -> list:
        out = []
        for p in self.root.rglob("*"):
            rel = p.relative_to(self.root).as_posix()
            if p.is_file() and rel.startswith(prefix) and not rel.endswith(".part") and rel != ".lock":
                out.append(rel)
        return sorted(out)


class BlobBackend:
    """One container of Azure Blob Storage. `container` is an azure.storage.blob ContainerClient (the tests hand in a
    stand-in with the same few methods)."""

    def __init__(self, container):
        self.container = container

    @staticmethod
    def _errors():
        from azure.core import exceptions as ex
        return ex

    def read(self, path: str):
        ex = self._errors()
        try:
            got = self.container.get_blob_client(path).download_blob()
            return got.readall(), got.properties.etag
        except ex.ResourceNotFoundError:
            return None
        except ex.AzureError as exc:
            raise StoreError(f"the store could not be read ({type(exc).__name__})") from None

    def write(self, path: str, data: bytes, etag: str | None = None, new: bool = False) -> None:
        from azure.core import MatchConditions
        ex = self._errors()
        blob = self.container.get_blob_client(path)
        try:
            if new:
                blob.upload_blob(data, overwrite=False)
            elif etag is not None:
                blob.upload_blob(data, overwrite=True, etag=etag, match_condition=MatchConditions.IfNotModified)
            else:
                blob.upload_blob(data, overwrite=True)
        except (ex.ResourceExistsError, ex.ResourceModifiedError):
            raise Conflict("changed since it was read") from None
        except ex.AzureError as exc:
            raise StoreError(f"the store could not be written ({type(exc).__name__})") from None

    def append(self, path: str, data: bytes) -> None:
        from azure.core import MatchConditions
        ex = self._errors()
        blob = self.container.get_blob_client(path)
        try:
            try:
                blob.append_block(data)
            except ex.ResourceNotFoundError:
                try:                                 # the day's first line: make the log, unless another writer just did
                    blob.create_append_blob(match_condition=MatchConditions.IfMissing)
                except (ex.ResourceExistsError, ex.ResourceModifiedError):
                    pass
                blob.append_block(data)
        except ex.AzureError as exc:
            raise StoreError(f"the event log could not be written ({type(exc).__name__})") from None

    def exists(self, path: str) -> bool:
        ex = self._errors()
        try:
            return bool(self.container.get_blob_client(path).exists())
        except ex.AzureError as exc:
            raise StoreError(f"the store could not be read ({type(exc).__name__})") from None

    def delete(self, path: str) -> None:
        ex = self._errors()
        try:
            self.container.get_blob_client(path).delete_blob()
        except ex.ResourceNotFoundError:
            pass
        except ex.AzureError as exc:
            raise StoreError(f"the store could not be changed ({type(exc).__name__})") from None

    def names(self, prefix: str) -> list:
        ex = self._errors()
        try:
            return sorted(self.container.list_blob_names(name_starts_with=prefix))
        except ex.AzureError as exc:
            raise StoreError(f"the store could not be listed ({type(exc).__name__})") from None


# ---------------------------------------------------------------------------------------------------------------------
# small things
# ---------------------------------------------------------------------------------------------------------------------
def slug(text) -> str:
    """A customer or an area as a path part: 'Jane Doe' -> 'jane-doe'; nothing -> 'none'."""
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return s[:80] or "none"


def reading(res: dict, by: str) -> dict:
    """What a template's record keeps of one run of the checker: who read it, the job, the counts, the facts and the findings that ask for something."""
    return dict(by=by, job=res.get("job"), counts=res.get("counts"), facts=res["facts"],
                findings=[{k: x.get(k) for k in ("id", "rule", "severity", "piece", "title", "lines")}
                          for x in res.get("findings") or [] if x.get("severity") in FLAGGED])


def when(text) -> str | None:
    """An email's date as the store keeps it, '2026-01-05T14:03:00Z', from an ISO date, an email header's date, or
    seconds or milliseconds since 1970. None when it is none of these."""
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    try:
        if re.fullmatch(r"\d{9,13}", s):
            n = int(s)
            d = datetime.fromtimestamp(n / 1000 if n > 10 ** 11 else n, timezone.utc)
        else:
            try:
                d = datetime.fromisoformat(s)
            except ValueError:
                d = parsedate_to_datetime(s)
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, OverflowError, OSError):
        return None
    if not 2000 <= d.year <= 2100:
        return None
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dump(record) -> bytes:
    return (json.dumps(record, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


def index_rows(record: dict) -> list:
    """The lines of the index for one template record: one per piece and per black outline, and since Task 58 one per
    part of a top cut at the templater's seams (`part_of`; `notch`: how much smaller the CNC programmer's piece may be,
    with the shop's sink cut-out at the seam), so that the CNC check picks the template for the pieces cut at his seams."""
    facts, job = record.get("facts") or {}, record.get("job") or {}
    rows = []
    for black, shapes in ((False, facts.get("pieces") or []), (True, facts.get("black_outlines") or [])):
        for s in shapes:
            size = s.get("size") or [0.0, 0.0]
            rows.append(dict(template=record["sha256"], job=job.get("name"), customer=job.get("customer"), received=record.get("received"),
                             piece=s.get("id"), kind="black outline" if black else s.get("kind"), black=black, mine=bool(record.get("mine")),
                             sq_in=round(float(s.get("area") or 0.0), 3), size=[round(float(size[0]), 4), round(float(size[1]), 4)]))
    if any(isinstance(s, dict) and s.get("seams") for s in facts.get("pieces") or []):
        try:
            from cnc import template as ct
            for whole in ct.Template(facts=facts).pieces:
                for q in whole.parts:
                    rows.append(dict(template=record["sha256"], job=job.get("name"), customer=job.get("customer"), received=record.get("received"),
                                     piece=q.id, kind=q.kind, black=False, mine=bool(record.get("mine")), part_of=whole.id,
                                     sq_in=round(float(q.area), 3), size=[round(float(v), 4) for v in q.long_short],
                                     notch=round(float(q.notch_area), 3)))
        except Exception:                # noqa: BLE001  (a template whose seams cannot be worked out keeps its pieces' lines)
            pass
    return rows


def mail_key(record: dict) -> str | None:
    """Task 58: what the templates of one email share: its Gmail id, else its subject."""
    mails = [e for e in record.get("emails") or [] if isinstance(e, dict)]
    ids = [str(e["message_id"]) for e in mails if e.get("message_id")]
    if ids:
        return ids[0]
    subjects = [str(e["subject"]).strip() for e in mails if e.get("subject")]
    return f"subject: {subjects[0]}" if subjects else None


def crm_name(record: dict) -> str | None:
    """Task 63: the customer's name in Moraware when the template's email was matched to one job there (`crm`, status
    "match"): the shop's customer goes by it too ("Jane Roesmith" for the templater's "jane r")."""
    crm = record.get("crm") if isinstance(record.get("crm"), dict) else {}
    name = " ".join(str(crm.get("name") or "").split())
    return name if crm.get("status") == "match" and name else None


def template_row(record: dict) -> dict:
    """The line of the index for the template itself: also a template with no piece has one. `mail` (Task 58): the
    email it came in, so that the CNC check gets every drawing of that email. `crm` (Task 63): the customer's name in
    Moraware, when there is one."""
    job = record.get("job") or {}
    return dict(template=record["sha256"], job=job.get("name"), customer=job.get("customer"), received=record.get("received"),
                mine=bool(record.get("mine")), mail=mail_key(record), crm=crm_name(record))


def _put_in_index(idx: dict | None, records: list) -> dict:
    """The index with the lines of these template records put in place of their old ones."""
    rec = idx or dict(schema=SCHEMA, pieces=[])
    shas = {r["sha256"] for r in records}
    rows = [x for x in rec.get("pieces") or [] if x["template"] not in shas]
    for r in records:
        rows += index_rows(r)
    rec["pieces"] = sorted(rows, key=_index_order)
    if "templates" in rec or idx is None:            # an index from before these lines existed gets them when it is rebuilt
        lines = [x for x in rec.get("templates") or [] if x["template"] not in shas] + [template_row(r) for r in records]
        rec["templates"] = sorted(lines, key=lambda x: (str(x.get("customer") or ""), str(x.get("job") or ""), x["template"]))
    return rec


def _index_order(row) -> tuple:
    return (str(row.get("customer") or ""), str(row.get("job") or ""), row["template"], row["black"], str(row.get("piece") or ""))


# ---------------------------------------------------------------------------------------------------------------------
# the store
# ---------------------------------------------------------------------------------------------------------------------
class Store:
    def __init__(self, backend, clock=None):
        self.b = backend
        self._clock = clock

    def utc(self) -> datetime:
        """The time now, in UTC (the tests hand in a clock of their own)."""
        d = self._clock() if self._clock else datetime.now(timezone.utc)
        return d.astimezone(timezone.utc)

    def now(self) -> str:
        return self.utc().strftime("%Y-%m-%dT%H:%M:%SZ")

    def stamp(self) -> str:
        """The time now to the microsecond, for telling which of two things in one second came first."""
        return self.utc().strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    # ---- records
    def get(self, path: str) -> dict | None:
        got = self.b.read(path)
        if got is None:
            return None
        try:
            rec = json.loads(got[0])
        except ValueError:
            raise StoreError("a record of the store is not JSON") from None
        return rec if isinstance(rec, dict) else None

    def update(self, path: str, change) -> tuple:
        """Reads a record, lets `change` make the new one from it (None: there is none yet), and writes it only if it
        was not changed meanwhile; otherwise once more from the start. Returns (the record, whether it was written)."""
        for _ in range(TRIES):
            got = self.b.read(path)
            try:
                old = json.loads(got[0]) if got else None
            except ValueError:
                raise StoreError("a record of the store is not JSON") from None
            new = change(copy.deepcopy(old))
            if new is None or new == old:
                return old, False
            try:
                self.b.write(path, _dump(new), etag=got[1] if got else None, new=got is None)
            except Conflict:
                continue
            return new, True
        raise StoreError("a record kept changing while it was written")

    # ---- files
    def put_file(self, data: bytes, part: str = "") -> tuple:
        """Stores a file under its SHA-256 (part: "" or "test/", the part of the store for test uploads). Returns (the
        hash, whether it is new)."""
        sha = hashlib.sha256(data).hexdigest()
        try:
            self.b.write(f"{part}files/{sha}", data, new=True)
        except Conflict:
            return sha, False
        return sha, True

    def file(self, sha: str, part: str = "") -> bytes | None:
        got = self.b.read(f"{part}files/{sha}")
        return got[0] if got else None

    def have(self, shas, part: str = "") -> set:
        """Which of these files the store holds. A few are asked for one by one; many with one listing."""
        shas = {s for s in shas if re.fullmatch(r"[0-9a-f]{64}", str(s))}
        if len(shas) > 20:
            return shas & {n.rsplit("/", 1)[-1] for n in self.b.names(f"{part}files/")}
        return {s for s in shas if self.b.exists(f"{part}files/{s}")}

    def put_new(self, path: str, record: dict) -> bool:
        """Writes a record only if there is none at that path yet. Returns whether it was written."""
        try:
            self.b.write(path, _dump(record), new=True)
        except Conflict:
            return False
        return True

    def wipe(self, part: str) -> int:
        """Deletes the test part of the store, and nothing else. Returns how many records and files it deleted."""
        if part != "test/":
            raise StoreError("only the test part of the store can be wiped")
        names = self.b.names(part)
        for name in names:
            self.b.delete(name)
        return len(names)

    # ---- the event log
    def events(self, lines: list, part: str = "") -> None:
        if not lines:
            return
        at = self.now()
        text = "".join(json.dumps(dict(at=at, **ln), ensure_ascii=False, sort_keys=True) + "\n" for ln in lines)
        self.b.append(f"{part}events/{at[:10]}.jsonl", text.encode("utf-8"))

    def ping(self) -> None:
        """Reads the index: raises StoreError when the store cannot be reached."""
        self.b.read("index/pieces.json")

    # ---- what the template check writes
    def store_templates(self, items: list, email: dict | None, by: str, route: str = "", mark: bool = False, drawn_by: str | None = None) -> dict:
        """Stores the drawings of one request. items: dict(name, data, result) per DXF, `result` the checker's own data
        for it (with its `facts`), or None when the checker could not read it: then only the file is kept.
        email: subject, thread_id, message_id, received_at, and `text` (Task 86): the templater's own words in its thread, kept as the record's
        `said` (service/later.py), but never with another manager's drawing. by: who made the reading ("template-check 0.32").
        mark: these drawings came in an email the templater sent the shop: their records get `mine`, and the CNC check
        counts them. A route that cannot say so leaves it out, and a mark once set stays. An item's `site` (what the job
        reader saw of the site: bare studs behind a sink, the sheetrock allowed for) is kept as the record's `site`; an
        item without one leaves the record's as it is. An item's `cutout_notes` (Task 46: the templater's instructions
        about its cut-outs, service/cutouts.py) replace the record's, also when there are none; an item without the key
        (no review ran) leaves them as they are. drawn_by (Task 71): whose drawing it is when it is not the templater's:
        another manager's name, or where it was found; never beside the mark.
        Returns the counts. Running it again with the same input changes nothing."""
        t0 = time.monotonic()
        now = self.now()
        mail = None
        if email and any(email.get(k) for k in ("thread_id", "message_id", "subject")):
            mail = dict(subject=email.get("subject"), thread_id=email.get("thread_id"), message_id=email.get("message_id"),
                        received_at=when(email.get("received_at")))
        words = (email or {}).get("text") if not drawn_by else None
        out = dict(files=0, new_files=0, templates=0, new=0, changed=0, bytes=0)
        events, records = [], []
        for item in items:
            data, name, res = item["data"], item["name"], item.get("result")
            sha, fresh = self.put_file(data)
            out["files"] += 1
            out["bytes"] += len(data)
            if fresh:
                out["new_files"] += 1
                events.append(dict(what="file stored", sha256=sha, size=len(data), name=name, route=route))
            if not res or not isinstance(res.get("facts"), dict):
                continue
            read = reading(res, by)
            first = {}
            site = item.get("site") if isinstance(item.get("site"), dict) else None
            crm = item.get("crm") if isinstance(item.get("crm"), dict) else None
            notes = [n for n in item["cutout_notes"] if isinstance(n, dict)] if isinstance(item.get("cutout_notes"), list) else None

            def change(old, sha=sha, name=name, size=len(data), read=read, first=first, site=site, crm=crm, notes=notes):
                first["time"] = old is None
                rec = old or dict(schema=SCHEMA, sha256=sha, size=size, names=[], emails=[], stored=now, received=None, received_from=None)
                if name not in rec["names"]:
                    rec["names"].append(name)
                if mail is not None:
                    ids = (mail["thread_id"], mail["message_id"])
                    same = next((e for e in rec["emails"] if (e.get("thread_id"), e.get("message_id")) == ids
                                 and (any(ids) or e.get("subject") == mail["subject"])), None)
                    if same is None and any(ids):    # known so far by its subject alone (stored from a PC): the same email
                        same = next((e for e in rec["emails"] if not e.get("thread_id") and not e.get("message_id")
                                     and e.get("subject") == mail["subject"]), None)
                        if same is not None:
                            same.update(thread_id=mail["thread_id"], message_id=mail["message_id"])
                    if same is None:
                        rec["emails"].append(dict(mail))
                    elif mail["received_at"] and not same.get("received_at"):
                        same["received_at"] = mail["received_at"]
                dates = [e["received_at"] for e in rec["emails"] if e.get("received_at")]
                if dates:                            # the email's own date; without one, the time of the first storing
                    rec["received"], rec["received_from"] = min(dates), "email"
                elif not rec.get("received"):
                    rec["received"], rec["received_from"] = now, "stored"
                if any(rec.get(k) != v for k, v in read.items()):
                    rec.update(copy.deepcopy(read))
                    rec["checked"] = now
                    for k in ("words_by", "words_at"):              # all of it is one reading again (service/later.py)
                        rec.pop(k, None)
                said = later.with_text(rec.get("said"), words, (mail or {}).get("received_at") or now)
                if said != rec.get("said", []):                     # what the templater wrote with it (Task 86)
                    rec["said"] = said
                if mark and not rec.get("mine"):
                    rec.update(mine=True, mine_by=route or by, mine_since=now)
                    rec.pop("drawn_by", None)
                if drawn_by and not rec.get("mine") and rec.get("drawn_by") != drawn_by:
                    rec["drawn_by"] = drawn_by
                if site is not None and rec.get("site") != site:
                    rec.update(site=copy.deepcopy(site), site_at=now)
                if notes is not None and rec.get("cutout_notes", []) != notes:     # the templater's cut-out notes (Task 46)
                    rec.update(cutout_notes=copy.deepcopy(notes), cutout_notes_at=now)
                told = {k: v for k, v in crm.items() if k != "read_at"} if crm is not None else None
                if told is not None and rec.get("crm") != told:     # Moraware, read at this check (Task 38)
                    rec.update(crm=copy.deepcopy(told), crm_at=crm.get("read_at") or now)
                return rec
            rec, written = self.update(f"templates/{sha}.json", change)
            out["templates"] += 1
            if written:
                out["new" if first["time"] else "changed"] += 1
                events.append(dict(what="template stored" if first["time"] else "template record changed", sha256=sha, by=by, route=route))
            records.append(rec)
        # ---- the areas and the index: once for the whole request
        for key in sorted({(slug((r.get("job") or {}).get("customer")), slug((r.get("job") or {}).get("area"))) for r in records}):
            mine = [r for r in records if (slug((r.get("job") or {}).get("customer")), slug((r.get("job") or {}).get("area"))) == key]

            def change(old, mine=mine):
                job = mine[0].get("job") or {}
                rec = old or dict(schema=SCHEMA, customer=job.get("customer"), area=job.get("area"), templates=[])
                rows = [t for t in rec["templates"] if t["sha256"] not in {r["sha256"] for r in mine}]
                rows += [dict(sha256=r["sha256"], name=r["names"][0], job=(r.get("job") or {}).get("name"), type=(r.get("job") or {}).get("type"),
                              received=r["received"], stored=r["stored"]) for r in mine]
                rows.sort(key=lambda t: (t["received"] or "", t["stored"] or "", t["sha256"]), reverse=True)
                rec["templates"] = [dict(t, current=k == 0) for k, t in enumerate(rows)]
                return rec
            _, written = self.update(f"areas/{key[0]}/{key[1]}.json", change)
            if written:
                events.append(dict(what="area record changed", area=f"{key[0]}/{key[1]}", templates=len(mine)))
        if records:
            idx, written = self.update("index/pieces.json", lambda old: _put_in_index(old, records))
            if written:
                events.append(dict(what="index changed", pieces=len(idx["pieces"])))
        if out["new"] or out["changed"]:             # the CNC inbox looks again at the programs it skipped
            self.b.write("state/templates.json", _dump(dict(schema=SCHEMA, changed=self.stamp())))
        self.events(events)
        out["seconds"] = round(time.monotonic() - t0, 2)
        return out

    def templates(self) -> list:
        """Every template record, by its path."""
        out = []
        for path in self.b.names("templates/"):
            rec = self.get(path)
            if rec is not None:
                out.append(rec)
        return out

    def rebuild_index(self) -> dict:
        """Makes the index again from the template records. Returns it."""
        new = _put_in_index(None, self.templates())
        idx, written = self.update("index/pieces.json", lambda old: new)
        if written:
            self.events([dict(what="index rebuilt", pieces=len(new["pieces"]), templates=len(new["templates"]))])
            self.b.write("state/templates.json", _dump(dict(schema=SCHEMA, changed=self.stamp())))
        return idx

    def mark_all(self, note: str) -> int:
        """Marks every stored template as one the CNC check counts (`mine`), and makes the index again. For the
        templates that were stored before the mark existed, when every way into the store carried only the templater's
        emails to the shop. Returns how many it marked; a second run marks none and changes nothing."""
        n = 0
        for path in self.b.names("templates/"):
            def change(old):
                if old is None or old.get("mine"):
                    return None
                old.update(mine=True, mine_by=note, mine_since=self.now())
                return old
            _, written = self.update(path, change)
            n += 1 if written else 0
        if n:
            self.events([dict(what="templates marked", templates=n, by=note)])
        self.rebuild_index()
        return n

    def index(self) -> dict:
        return self.get("index/pieces.json") or {}

    def customers(self, idx: dict, days: int, mine: bool = True) -> list:
        """The customers of the templates that came in within the last `days` (of those the CNC check counts, with
        `mine`): for telling a program by its name. From the index's line per template."""
        since = (self.utc() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return sorted({str(t["customer"]) for t in idx.get("templates") or []
                       if t.get("customer") and (t.get("mine") or not mine) and str(t.get("received") or "") >= since})

    def crm_names(self, idx: dict, days: int, mine: bool = True) -> list:
        """Task 63: the Moraware names of the same templates as customers(): a program whose file name holds every word
        of one is the shop's too (cnc/link.py: crm_in)."""
        since = (self.utc() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return sorted({str(t["crm"]) for t in idx.get("templates") or []
                       if t.get("crm") and (t.get("mine") or not mine) and str(t.get("received") or "") >= since})

    def picked(self, idx: dict, shapes: list, program: str, mine: bool = False, others: bool = False) -> list:
        """Which templates the index picks for a layout's outlines (their SHA-256, in order); with `mine` only among
        the templates the CNC check counts, with `others` (Task 71) only among the rest: the other managers' drawings."""
        from cnc import link
        rows = [r for r in idx.get("pieces") or [] if isinstance(r, dict) and r.get("template") and (r.get("mine") or not mine)
                and not (others and r.get("mine"))]
        return sorted(link.pick(rows, shapes, program))

    def candidates(self, shapes: list, program: str, mine: bool = False, idx: dict | None = None, others: bool = False) -> tuple:
        """The stored templates a layout's outlines could be pieces of, for the link: it reads the index and opens only
        those. shapes: (square inches, long side, short side, a plain strip?) per outline. mine: only the templates
        the CNC check counts; others: only the rest (Task 71), each with `drawn_by`. Returns (what cnc_check.check takes
        as `templates`: dict(facts, received, source) each, by the name of their job; how many templates are stored in all,
        or how many of them count)."""
        idx = self.index() if idx is None else idx
        out = []
        picked = self.picked(idx, shapes, program, mine, others)
        lines = {t["template"]: t for t in idx.get("templates") or [] if isinstance(t, dict) and t.get("template")}
        keys = {lines[sha].get("mail") for sha in picked if sha in lines and lines[sha].get("mail")}
        siblings = sorted(sha for sha, t in lines.items() if t.get("mail") in keys and sha not in picked and (t.get("mine") or not mine)
                          and not (others and t.get("mine")))
        for sha in picked + siblings:            # Task 58: also every other drawing of the same email, for the job block
            rec = self.get(f"templates/{sha}.json")
            if rec is not None and isinstance(rec.get("facts"), dict):
                name = str((rec["facts"].get("job") or {}).get("name") or "")
                mails = [e for e in rec.get("emails") or [] if isinstance(e, dict) and e.get("subject")]
                key = mail_key(rec)
                out.append(((name.lower(), rec.get("received") or "", sha), dict(facts=rec["facts"], received=rec.get("received"), source=sha[:12],
                                                                                  **({"mail": key} if key else {}),
                                                                                  **({"site": rec["site"]} if isinstance(rec.get("site"), dict) else {}),
                                                                                  **({"cutout_notes": rec["cutout_notes"]} if isinstance(rec.get("cutout_notes"), list) else {}),
                                                                                  **({"crm": rec["crm"]} if isinstance(rec.get("crm"), dict) else {}),
                                                                                  **({"drawn_by": rec["drawn_by"]} if rec.get("drawn_by") else {}),
                                                                                  **({"subject": mails[0]["subject"]} if mails else {}))))
        if mine:
            total = sum(1 for t in idx.get("templates") or [] if t.get("mine"))
        else:
            total = len(self.b.names("templates/"))
        return [t for _, t in sorted(out, key=lambda x: x[0])], total

    def templates_for(self, shapes: list, program: str) -> list:
        """The first half of candidates(): the templates alone."""
        return self.candidates(shapes, program)[0]


# ---------------------------------------------------------------------------------------------------------------------
# the setting
# ---------------------------------------------------------------------------------------------------------------------
_opened: dict = {}
_opening = threading.Lock()


def open_store(spec: str | None = None) -> Store | None:
    """The store the setting JOB_STORE names (or `spec`); None when it is not set. Raises StoreError when the setting is
    not one of the two forms. One store per setting is kept for the life of the process."""
    spec = (spec if spec is not None else os.environ.get("JOB_STORE", "")).strip()
    if not spec:
        return None
    with _opening:
        if spec not in _opened:
            if spec.startswith("dir:") and spec[4:].strip():
                _opened[spec] = Store(DirBackend(spec[4:].strip()))
            elif spec.startswith("blob:") and "/" in spec[5:].rstrip("/").removeprefix("https://"):
                url, _, container = spec[5:].rstrip("/").rpartition("/")
                import logging
                from azure.identity import DefaultAzureCredential
                from azure.storage.blob import ContainerClient
                logging.getLogger("azure").setLevel(logging.WARNING)     # its INFO lines carry the paths it reads: not for the log
                cred = DefaultAzureCredential(exclude_interactive_browser_credential=True)
                _opened[spec] = Store(BlobBackend(ContainerClient(url, container, credential=cred, **BLOB_TIMEOUTS)))
            else:
                raise StoreError("the setting JOB_STORE is neither dir:<folder> nor blob:<account url>/<container>")
        return _opened[spec]
