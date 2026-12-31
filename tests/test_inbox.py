"""Tests of the CNC inbox (service/inbox.py) and its four routes: the courier's uploads and heartbeats, when a program is
ready, the run, what is posted, the way to the chat, and the courier watch.

The job record is a folder, n8n a stand-in, the clock one the test sets. For most tests the CNC checker is a stand-in
too (its answer is made up from what the test says the program holds); the last tests send made-up jobs through the real
one. Nothing here touches Azure, n8n or Telegram.
"""
import base64
import hashlib
import json
import logging
import os
import re
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc.cnc_check import CNC_VERSION  # noqa: E402
from service import app as svc  # noqa: E402
from service import inbox  # noqa: E402
from service import store as js  # noqa: E402
from test_cnc_templates import END, L_TOP, RUN, SINK, VANITY, laid  # noqa: E402

KEY = "test-key-not-a-secret"
COURIER = "courier-key-made-up-for-the-tests-0123456789"
PC = "SAW-PC"
PNG = b"\x89PNG\r\n\x1a\n made up"
REAL_EXAMINE = inbox.examine
MONDAY_10 = datetime(2026, 3, 2, 15, 0, 0, tzinfo=timezone.utc)      # 10:00 in New York, a Monday


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def F(level, title, rule="A8", topic="Slab edge", piece="A", step=None):
    return dict(rule=rule, topic=topic, level=level, piece=piece, step=step, title=title, lines=[], numbers={}, at=None)


def answer(name, findings, layout=True, sent="2026-03-02 09:41:07"):
    """The CNC checker's answer, as far as the inbox reads it."""
    fs = [dict(f, id=f"F{k}") for k, f in enumerate(findings, 1)]
    counts = {lv: sum(1 for f in fs if f["level"] == lv) for lv in ("CRITICAL", "WARNING", "CHECK", "NOTE", "INFO")}
    return dict(version="0.2", program=dict(name=name, sent=sent, thickness=1.25), layout=dict(file=name + ".dxf") if layout else None,
                pieces=[dict(label="A", template=None), dict(label="B", template=None)] if layout else [], cutouts=[dict(label="A1")] if layout else [],
                others=[], steps=[dict(n=k) for k in range(1, 13)], counts=counts, findings=fs, areas=[],
                record=dict(program=name, sent=sent, layout="", pieces=[]), report=f"CNC check v0.2\nProgram: {name}\n")


class World:
    """The service with a job record in a folder, a clock, a stand-in for n8n and a stand-in for the checker."""

    def __init__(self, client, store):
        self.client, self.store = client, store
        self.now = MONDAY_10
        self.sent, self.down, self.kicks = [], False, []
        self.findings, self.crash, self.calls, self.slow = {}, set(), [], 0.0
        self.verdicts = {}                           # by the program's bytes: what the stand-in checker says of whose job it is
        self.asked_photos, self.photos_back = [], None   # what the pictures for the chat were asked for; what the stand-in draws
        self.sent_times = {}                         # by the program's bytes: the send time in its header, when not today's

    def tick(self, seconds=0, minutes=0):
        self.now += timedelta(seconds=seconds, minutes=minutes)

    def known(self):
        """The courier's first heartbeat ever is behind it, and its "Courier online" message is out."""
        self.beat(settled=False)
        self.sweep()
        self.sent.clear()
        self.kicks.clear()
        return self

    def notify(self, url, payload):
        if self.down:
            return False, "n8n answered 500"
        self.sent.append(payload)
        return True, None

    def examine(self, store, part, name, mpf, dxf, own):
        self.calls.append((part, name, mpf["sha256"], dxf["sha256"] if dxf else None))
        if self.slow:
            time.sleep(self.slow)
        if mpf["sha256"] in self.crash:
            raise inbox.CheckFailed("the checker stopped (exit 1): made up")
        seconds = dict(shapes=0.0, templates=0.0, check=0.0, total=0.0)
        verdict = self.verdicts.get(mpf["sha256"])
        if verdict == "skipped":                     # not the shop's job: stopped after the first pass
            return dict(data=None, picture=None, templates=0, seconds=seconds, mine=None, skipped=inbox.why_skipped(dxf is not None),
                        named=None, shapes=[], tried=[])
        sent = self.sent_times.get(mpf["sha256"])
        return dict(data=answer(name, self.findings.get(mpf["sha256"], []), layout=dxf is not None, **({"sent": sent} if sent else {})),
                    picture=PNG, templates=0,
                    seconds=seconds, **(dict(mine=verdict, skipped=None, named=None) if verdict else {}))

    def photos(self, data, ask):
        """A stand-in for the drawing of the pictures for the chat (Task 44): nothing, unless a test says what."""
        self.asked_photos.append(ask)
        return self.photos_back(data, ask) if self.photos_back else dict(photos=[], failed=[])

    def upload(self, name, data, pc=PC, key=COURIER, test=False, initial=False, mtime=None, claimed=None, headers=None, content=None):
        h = {"X-Courier-PC": pc, "X-File-Name": quote(name), "X-File-Sha256": claimed or sha(data),
             "X-File-Mtime": mtime or self.store.now()}
        if key is not None:
            h["X-Courier-Key"] = key
        if test:
            h["X-Courier-Test"] = "1"
        if initial:
            h["X-File-Initial"] = "1"
        h.update(headers or {})
        return self.client.post("/cnc/files", content=data if content is None else content, headers={k: v for k, v in h.items() if v is not None})

    def beat(self, files=(), pc=PC, settled=True, test=False, key=COURIER, **more):
        body = dict(pc=pc, version="1.0", folder="D:\\CNC programs", files=list(files), waiting=0, last_error=None, settled=settled, **more)
        h = {"X-Courier-Key": key} if key is not None else {}
        if test:
            h["X-Courier-Test"] = "1"
        return self.client.post("/cnc/heartbeat", json=body, headers=h)

    def sweep(self, **kw):
        return inbox.sweep(self.store, **kw)

    def program(self, stem, pc=PC, part=""):
        return self.store.get(f"{part}programs/{js.slug(pc)}/{inbox.program_key(stem)}.json")

    def messages(self, part=""):
        return [self.store.get(p) for p in self.store.b.names(f"{part}outbox/")]

    def texts(self):
        return [m["text"] for m in self.sent]


@pytest.fixture
def world(tmp_path, monkeypatch):
    for name in ("CNC_POST", "CNC_HOURS", "CNC_TZ", "CNC_NOTIFY_HOSTS", "TEMPLATER_NAME", "CNC_PROGRAMMER_NAME", "ANTHROPIC_API_KEY", "CNC_MACHINE",
                 "CNC_WHATSAPP_URL", "CNC_CHANNELS", "CNC_WHATSAPP_FORMAT", "CNC_WHATSAPP_SHEET_FILE", "CNC_SCOPE_WHATSAPP",     # WhatsApp off (Task 68)
                 "MORAWARE_BRIDGE_URL"):                                                                     # Moraware off (Task 70)
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    monkeypatch.setenv("COURIER_KEY", COURIER)
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    monkeypatch.setenv("CNC_NOTIFY_URL", "https://made-up.n8n.cloud/webhook/cnc-check")
    monkeypatch.setenv("CNC_SCOPE", "all")           # every program is checked and posted; the tests at the end sort them
    monkeypatch.setenv("CNC_POST", "problems")       # most tests are about the run, not about a clean program's message: the
                                                     # tests of what is posted (Task 43: every program, by default) unset it
    monkeypatch.delenv("SHOP_NAME", raising=False)
    w = World(TestClient(svc.app), js.open_store())
    w.store._clock = lambda: w.now
    monkeypatch.setattr(inbox, "NOTIFY", w.notify)
    monkeypatch.setattr(inbox, "examine", w.examine)
    monkeypatch.setattr(inbox, "PHOTOS", w.photos)
    monkeypatch.setattr(inbox, "kick", lambda watching=False: w.kicks.append(watching))
    inbox.stopping.clear()
    return w


def tags(text):
    return set(re.findall(r"</?[^>]*>", text))


def unnumbered(text):
    """A message without the numbers of its findings (F1, F2 ...), where the real checker dealt them out."""
    return re.sub(r"<b>F\d+ ", "<b>", text)


# ---------------------------------------------------------------------------------------------------------------------
# an upload: every answer of the route
# ---------------------------------------------------------------------------------------------------------------------
def test_an_upload_is_stored_and_answered_with_a_receipt(world):
    data = b"a made-up program"
    r = world.upload("Demo kitchen.mpf", data, mtime="2026-03-02T09:41:10-05:00")
    assert r.status_code == 200 and r.json() == dict(ok=True, sha256=sha(data), new=True, test=False)
    assert world.store.file(sha(data)) == data
    rec = world.program("Demo kitchen")
    assert rec["name"] == "Demo kitchen" and rec["pc"] == PC and rec["decided"] is None
    assert rec["files"][".mpf"] == [dict(sha256=sha(data), size=len(data), name="Demo kitchen.mpf", mtime="2026-03-02T14:41:10Z",
                                        at="2026-03-02T15:00:00Z", initial=False)]
    # the same file twice is one file and one arrival, whenever it comes
    world.tick(minutes=5)
    assert world.upload("Demo kitchen.mpf", data).json() == dict(ok=True, sha256=sha(data), new=False, test=False)
    assert len(world.program("Demo kitchen")["files"][".mpf"]) == 1 and world.program("Demo kitchen")["last_arrival"] == "2026-03-02T15:00:00.000000Z"
    # its layout and the CAM's own drawing are kept with it; other bytes under the same name are a second arrival
    assert world.upload("Demo kitchen.dxf", b"a layout").status_code == 200 and world.upload("DEMO KITCHEN.ASD", b"a drawing").status_code == 200
    assert world.upload("Demo kitchen.mpf", b"saved again").json()["new"] is True
    rec = world.program("Demo kitchen")
    assert [len(rec["files"][e]) for e in (".mpf", ".dxf", ".asd")] == [2, 1, 1] and rec["files"][".asd"][0]["name"] == "DEMO KITCHEN.asd"
    events = [json.loads(ln) for ln in world.store.b.read("events/2026-03-02.jsonl")[0].decode().splitlines()]
    assert [e["what"] for e in events] == ["file stored" if False else "cnc file arrived"] * 4 and events[0]["ext"] == ".mpf"
    assert world.kicks == []                                                 # an upload starts no check: the heartbeat does


def test_what_an_upload_is_refused_for(world, monkeypatch):
    data = b"a made-up program"
    for name in ("notes.txt", "program.mpf.exe", "", "..", ".mpf"):
        assert world.upload(name, data).status_code == 400, name
    assert world.upload("a.mpf", data, pc="").status_code == 400 and world.upload("a.mpf", data, pc="two words").status_code == 400
    assert world.upload("a.mpf", data, claimed="abc").status_code == 400
    assert world.upload("a.mpf", data, headers={"X-File-Sha256": None}, claimed="x").status_code == 400
    assert world.upload("a.mpf", data, mtime="yesterday").status_code == 400
    assert world.upload("a.mpf", data, headers={"X-File-Name": "%ff%fe.mpf"}).status_code == 400     # not UTF-8
    assert world.upload("a.mpf", b"").status_code == 400
    # no key, a wrong key
    assert world.upload("a.mpf", data, key=None).status_code == 401 and world.upload("a.mpf", data, key="wrong").status_code == 401
    # too big: said by the request, or found while reading it
    monkeypatch.setattr(inbox, "MAX_FILE_BYTES", 1000)
    assert world.upload("a.mpf", b"x" * 1001).status_code == 413
    big = b"x" * 1500
    assert world.upload("a.mpf", big, content=iter([big[:800], big[800:]])).status_code == 413
    assert world.upload("a.mpf", b"x" * 1000).status_code == 200
    assert world.store.b.names("programs/") == [f"programs/saw-pc/{inbox.program_key('a')}.json"]     # nothing of the refused ones


def test_a_damaged_body_is_422_and_nothing_is_stored(world):
    r = world.upload("Demo kitchen.mpf", b"a made-up progrbm", claimed=sha(b"a made-up program"))
    assert r.status_code == 422 and "send it again" in r.json()["detail"]
    assert world.store.b.names("files/") == [] and world.store.b.names("programs/") == []
    assert world.upload("Demo kitchen.mpf", b"a made-up program").status_code == 200                   # sent again, whole


def test_more_than_the_days_uploads_from_one_pc(world, monkeypatch):
    monkeypatch.setattr(inbox, "MAX_UPLOADS_A_DAY", 3)
    assert [world.upload(f"p{k}.mpf", b"program %d" % k).status_code for k in range(5)] == [200, 200, 200, 429, 429]
    assert world.upload("q.mpf", b"another", pc="OTHER-PC").status_code == 200                        # counted per PC
    (msg,) = [m for m in world.messages() if "flood" in m["id"]]                                      # the shop is told once
    assert msg["text"] == "<b>The courier on SAW-PC sent more than 3 files today.</b> The rest are refused until tomorrow."
    assert world.program("p3") is None
    world.tick(minutes=24 * 60)
    assert world.upload("p3.mpf", b"program 3").status_code == 200                                    # a new day


def test_the_courier_routes_without_a_usable_key_or_a_job_record(world, monkeypatch):
    both = "one-key-made-up-for-both-settings-0123456789"
    for value, checker, word in (("", KEY, "not configured"), ("short", KEY, "shorter than 32"), (both, both, "same as the checker key")):
        monkeypatch.setenv("COURIER_KEY", value)
        monkeypatch.setenv("CHECKER_API_KEY", checker)
        for r in (world.upload("a.mpf", b"x", key=value or "x"), world.beat(key=value or "x")):
            assert r.status_code == 503 and word in r.json()["detail"], value
    monkeypatch.setenv("COURIER_KEY", COURIER)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    monkeypatch.delenv("JOB_STORE")
    assert world.upload("a.mpf", b"x").status_code == 503 and world.beat().status_code == 503
    h = {"X-Api-Key": KEY}
    assert world.client.post("/cnc/watch", headers=h).status_code == 503 and world.client.get("/cnc/status", headers=h).status_code == 503
    # a job record that cannot be reached: the courier is told to send again
    monkeypatch.setenv("JOB_STORE", "blob:https://account.example/records")
    monkeypatch.setattr(js, "open_store", lambda spec=None: (_ for _ in ()).throw(js.StoreError("the store could not be read (made up)")))
    r = world.upload("a.mpf", b"x")
    assert r.status_code == 503 and "could not be reached" in r.json()["detail"]
    assert world.beat().status_code == 503 and world.client.get("/cnc/status", headers=h).status_code == 503


def test_a_slow_job_record_is_answered_within_five_seconds(world, monkeypatch):
    monkeypatch.setattr(svc, "INBOX_BUDGET_S", 0.2)
    real = inbox.take_file
    monkeypatch.setattr(inbox, "take_file", lambda *a: (time.sleep(0.6), real(*a))[1])
    t0 = time.monotonic()
    r = world.upload("a.mpf", b"x")
    assert r.status_code == 503 and "send it again" in r.json()["detail"] and time.monotonic() - t0 < 0.5
    time.sleep(0.6)                                                          # the work went on: sending again changes nothing
    monkeypatch.setattr(inbox, "take_file", real)
    assert world.upload("a.mpf", b"x").json()["new"] is False and len(world.program("a")["files"][".mpf"]) == 1


# ---------------------------------------------------------------------------------------------------------------------
# names
# ---------------------------------------------------------------------------------------------------------------------
def test_a_name_with_spaces_commas_an_apostrophe_and_other_letters_survives(world):
    name = "3012 Jörg & Zoë O'Neil, Kitchen, Master Bath 2 – küche"
    data = b"a made-up program"
    world.known()
    world.findings[sha(data)] = [F("WARNING", "Pieces A and B are 3/16\" apart. Limit 1/4\".", rule="A3", topic="Pieces too close")]
    assert world.upload(name + ".mpf", data).status_code == 200
    world.beat()
    world.sweep()
    assert world.program(name)["name"] == name and world.calls[0][1] == name
    (msg,) = world.sent
    assert msg["text"].splitlines()[0] == "<b>CNC check (beta)</b> · 3012 Jörg &amp; Zoë O'Neil, Kitchen, Master Bath 2 – küche"
    assert tags(msg["text"]) <= {"<b>", "</b>", "<i>", "</i>"}
    assert [p["name"] for p in msg["pictures"]] == ["3012 Jorg & Zoe O'Neil, Kitchen, Master Bath 2 kuche - CNC check.png"]
    for path in world.store.b.names(""):                                     # the store's own paths are plain
        assert re.fullmatch(r"[a-z0-9._/-]+", path), path


@pytest.mark.parametrize("sent, kept", [("..\\..\\evil.mpf", "evil"), ("../../etc/evil.mpf", "evil"), ("C:\\Windows\\evil.mpf", "evil"),
                                         ("C:evil.mpf", "evil"), ("\\\\server\\share\\evil.MPF", "evil"), ("a<b>:c|d?.mpf", "abcd")])
def test_a_name_never_becomes_a_path(world, tmp_path, sent, kept):
    assert world.upload(sent, b"a made-up program").status_code == 200
    assert world.program(kept)["name"] == kept
    assert world.store.b.names("programs/") == [f"programs/saw-pc/{inbox.program_key(kept)}.json"]
    root = tmp_path / "record"
    inside = {p.relative_to(root).as_posix().split("/")[0] for p in root.rglob("*") if p.is_file()}
    assert inside == {"files", "programs", "courier", "state", "events"}
    assert [p for p in tmp_path.rglob("*") if p.is_file() and root not in p.parents] == []      # and nothing beside the record,
    assert list(tmp_path.parent.glob("evil*")) + list(tmp_path.parent.parent.glob("evil*")) == []   # or above it


def test_the_names_the_inbox_takes():
    assert inbox.file_name("Job A.mpf") == "Job A.mpf" and inbox.file_name(" Job A .MPF ") == "Job A.mpf"
    assert inbox.file_name("a\x00b\n.dxf") == "ab.dxf" and inbox.file_name("x" * 400 + ".mpf") == "x" * 180 + ".mpf"
    assert inbox.file_name("no extension") is None and inbox.file_name(None) is None and inbox.file_name("...") is None
    assert inbox.program_key("Job A") == inbox.program_key("JOB a") != inbox.program_key("Job B")       # one file on a Windows disk
    assert re.fullmatch(r"[a-z0-9-]+", inbox.program_key("Jörg, O'Neil ../ 2")) and inbox.program_key("—").startswith("none-")
    assert inbox.plain_name("Jörg / küche: 2", ".png") == "Jorg kuche 2.png" and inbox.plain_name("—", ".txt") == "program.txt"
    with pytest.raises(inbox.Refused):
        inbox.pc_name("../other")
    assert inbox.pc_name("CNC-PC.shop.local") == "CNC-PC.shop.local"


# ---------------------------------------------------------------------------------------------------------------------
# the keys: each opens its own routes only
# ---------------------------------------------------------------------------------------------------------------------
def test_each_key_opens_its_own_routes_only(world, tmp_path):
    courier_as_checker = {"X-Api-Key": COURIER}
    assert world.client.post("/cnc/watch", headers=courier_as_checker).status_code == 401
    assert world.client.get("/cnc/status", headers=courier_as_checker).status_code == 401
    path = synthetic.vanity(str(tmp_path))
    files = [("files", (os.path.basename(path), open(path, "rb").read(), "application/octet-stream"))]
    assert world.client.post("/check", files=files, headers=courier_as_checker).status_code == 401
    assert world.client.post("/check-json", json=dict(files=[]), headers=courier_as_checker).status_code == 401
    assert world.client.post("/cnc/templates", json=dict(files=[]), headers=courier_as_checker).status_code == 401
    assert world.client.post("/cnc/watch", headers={"X-Courier-Key": COURIER}).status_code == 401
    # the checker key on the courier's routes, under either header
    for h in ({"X-Courier-Key": KEY}, {"X-Api-Key": KEY}):
        assert world.upload("a.mpf", b"x", key=None, headers=h).status_code == 401
        assert world.client.post("/cnc/heartbeat", json=dict(pc=PC), headers=h).status_code == 401
    assert world.client.get("/cnc/status").status_code == 401 and world.client.post("/cnc/watch").status_code == 401
    assert world.store.b.names("") == []                                     # and nothing was written


# ---------------------------------------------------------------------------------------------------------------------
# when a program is ready
# ---------------------------------------------------------------------------------------------------------------------
def test_program_and_layout_then_quiet_is_one_check(world):
    world.upload("Demo kitchen.mpf", b"program")
    world.upload("Demo kitchen.dxf", b"layout")
    world.upload("Demo kitchen.asd", b"drawing")
    assert world.sweep()["checked"] == 0 and world.calls == []               # the courier has not said the folder is quiet
    r = world.beat()
    assert r.status_code == 200 and r.json() == dict(ok=True, resend=[], test=False) and world.kicks == [False]
    assert world.sweep()["checked"] == 1
    assert world.calls == [("", "Demo kitchen", sha(b"program"), sha(b"layout"))]
    rec = world.program("Demo kitchen")
    v = inbox.version_id(sha(b"program"), sha(b"layout"))
    assert rec["decided"] == v and rec["claim"] is None and rec["decisions"] == 1
    ver = rec["versions"][v]
    assert (ver["mpf"], ver["dxf"], ver["asd"]) == (sha(b"program"), sha(b"layout"), sha(b"drawing"))
    assert ver["sent"] == "2026-03-02 09:41:07" and ver["by"] == "cnc-check 0.2" and ver["tries"] == 1 and ver["failed"] is False
    assert world.store.get(ver["result"])["program"]["name"] == "Demo kitchen" and world.store.file(ver["picture"]) == PNG
    assert world.store.file(ver["report"]).decode().startswith("CNC check v0.2")
    assert world.store.get("state/pending.json")["programs"] == {}
    # however often the sweep runs, and whatever the courier says again: one check
    world.beat()
    assert world.sweep()["checked"] == 0 and world.sweep()["checked"] == 0 and len(world.calls) == 1


def test_a_program_alone_is_checked_after_thirty_seconds_and_its_layout_makes_a_second_version(world):
    world.upload("Demo kitchen.mpf", b"program")
    world.beat(settled=False)
    world.tick(seconds=29)
    assert world.sweep()["checked"] == 0
    world.tick(seconds=1)
    assert world.sweep()["checked"] == 1 and world.calls == [("", "Demo kitchen", sha(b"program"), None)]
    # the layout afterwards: a new version, checked again
    world.upload("Demo kitchen.dxf", b"layout")
    world.beat()
    assert world.sweep()["checked"] == 1 and world.calls[1] == ("", "Demo kitchen", sha(b"program"), sha(b"layout"))
    rec = world.program("Demo kitchen")
    assert len(rec["versions"]) == 2 and rec["decided"] == inbox.version_id(sha(b"program"), sha(b"layout")) and rec["decisions"] == 2
    # the CAM's drawing afterwards changes nothing
    world.upload("Demo kitchen.asd", b"drawing")
    world.beat()
    assert world.sweep()["checked"] == 0 and len(world.calls) == 2


def test_a_layout_with_no_program_is_stored_and_not_checked(world):
    world.upload("Only a layout.dxf", b"layout")
    world.upload("Only a layout.asd", b"drawing")
    world.beat()
    world.tick(minutes=10)
    assert world.sweep()["checked"] == 0 and world.calls == [] and world.store.get("state/pending.json") is None
    assert world.store.file(sha(b"layout")) == b"layout" and world.program("Only a layout")["decided"] is None


def test_programs_are_checked_in_the_order_they_were_saved(world):
    world.upload("Second.mpf", b"two", mtime="2026-03-02T09:50:00-05:00")
    world.upload("First.mpf", b"one", mtime="2026-03-02T09:40:00-05:00")
    world.upload("Third.mpf", b"three", mtime="2026-03-02T09:55:00-05:00")
    world.beat()
    assert world.sweep()["checked"] == 3 and [c[1] for c in world.calls] == ["First", "Second", "Third"]


# ---------------------------------------------------------------------------------------------------------------------
# the run
# ---------------------------------------------------------------------------------------------------------------------
def test_two_sweeps_at_once_are_one_check_and_one_message(world):
    data = b"program"
    world.known()
    world.findings[sha(data)] = [F("WARNING", "Step 4: the blade runs 3/8\" from the slab's edge. Limit 1/2\".", step=4)]
    world.upload("Demo kitchen.mpf", data)
    world.beat()
    world.slow = 0.4
    out = []
    threads = [threading.Thread(target=lambda: out.append(world.sweep())) for _ in range(2)]
    threads[0].start()
    time.sleep(0.1)
    threads[1].start()
    for t in threads:
        t.join()
    assert sorted(o["ran"] for o in out) == [False, True] and len(world.calls) == 1 and len(world.sent) == 1
    assert len([m for m in world.messages() if m["kind"] == "program"]) == 1
    assert world.store.get("state/sweep.json")["by"] is None                 # let go of


def test_a_sweep_asked_for_while_one_runs_is_not_lost(world):
    world.upload("First.mpf", b"one")
    world.beat()
    world.slow = 1.0
    t = threading.Thread(target=world.sweep)
    t.start()
    time.sleep(0.1)
    world.upload("Second.mpf", b"two")                                       # arrives while the first is being checked
    world.beat()
    assert world.sweep() == dict(ran=False, checked=0, skipped=0, failed=0, queued=0, sent=0, not_sent=0)
    t.join()
    assert [c[1] for c in world.calls] == ["First", "Second"]                # the running sweep went round once more


def test_a_watch_asked_for_while_another_worker_sweeps_is_carried_over(world):
    lock = lambda who, how, watching=False: inbox._sweep_lock(world.store, who, how, watching)      # noqa: E731
    assert lock("a", "take") == (True, False)
    assert lock("b", "take", True) == (False, False) and lock("c", "take") == (False, False)
    assert lock("a", "beat") == (True, False) and lock("b", "beat") == (False, False)
    assert lock("a", "done") == (True, True)                                 # once more, and with the watch
    assert lock("a", "done") == (False, False) and world.store.get("state/sweep.json")["by"] is None
    # through the sweep itself: the courier is silent, one worker sweeps, the watch comes in at the other
    at_local(world, 2, "10:00")
    world.known()
    at_local(world, 2, "10:30")
    world.upload("Demo kitchen.mpf", b"program")
    world.tick(seconds=31)
    world.slow = 0.4
    t = threading.Thread(target=world.sweep)
    t.start()
    time.sleep(0.1)
    assert world.sweep(watching=True)["ran"] is False
    t.join()
    assert len(world.calls) == 1 and ["has not been heard from" in x for x in world.texts()] == [True]


def test_two_workers_never_check_the_same_version(world):
    world.upload("Demo kitchen.mpf", b"program")
    world.beat()
    world.slow = 0.3
    pk = f"saw-pc/{inbox.program_key('Demo kitchen')}"
    out = []
    count = lambda: dict(checked=0, skipped=0, failed=0, queued=0, sent=0, not_sent=0)      # noqa: E731
    threads = [threading.Thread(target=lambda k=k: out.append(inbox.run_one(world.store, "", pk, f"worker-{k}", count()))) for k in range(2)]
    for t in threads:
        t.start()
        time.sleep(0.05)
    for t in threads:
        t.join()
    assert sorted(out) == ["checked", "claimed"] and len(world.calls) == 1


def test_a_run_whose_worker_died_is_taken_over_after_five_minutes(world):
    world.upload("Demo kitchen.mpf", b"program")
    world.beat()
    pk = f"saw-pc/{inbox.program_key('Demo kitchen')}"
    path = f"programs/{pk}.json"
    rec = world.program("Demo kitchen")
    v = inbox.current(rec)[3]
    rec["claim"] = dict(version=v, by="a-worker-that-died", at=world.store.now())
    rec["versions"][v] = dict(mpf=sha(b"program"), dxf=None, asd=None, arrived=world.store.now(), mtime=None, initial=False, tries=1, error=None, result=None)
    world.store.b.write(path, js._dump(rec))
    world.tick(minutes=4)
    assert world.sweep()["checked"] == 0 and world.calls == []
    world.tick(minutes=1, seconds=1)
    assert world.sweep()["checked"] == 1 and world.program("Demo kitchen")["versions"][v]["tries"] == 2
    # a sweep whose worker died is taken over the same way
    world.store.b.write("state/sweep.json", js._dump(dict(schema=1, by="a-worker-that-died", at=world.store.now(), beat=world.store.now(), wanted=False)))
    world.upload("Demo kitchen.mpf", b"saved again")
    world.beat()
    assert world.sweep()["ran"] is False
    world.tick(minutes=5, seconds=1)
    assert world.sweep()["checked"] == 1


def test_a_checker_that_fails_three_times_is_one_message(world):
    data = b"a program the checker cannot take"
    world.known().crash.add(sha(data))
    world.upload("Demo kitchen.mpf", data)
    world.beat()
    assert world.sweep()["failed"] == 1 and world.sent == []                 # kept on the version, tried again by the next sweep
    rec = world.program("Demo kitchen")
    v = inbox.current(rec)[3]
    assert rec["versions"][v]["tries"] == 1 and rec["versions"][v]["error"] == "the checker stopped (exit 1): made up" and rec["decided"] is None
    assert world.sweep()["failed"] == 1 and world.sent == []
    assert world.sweep()["failed"] == 1
    (msg,) = world.sent
    assert msg["kind"] == "failed" and msg["pictures"] == [] and msg["report"] is None
    assert msg["text"] == ("<b>CNC check (beta)</b> · Demo kitchen\n✗ <b>The check of this program failed</b> (3 tries): "
                           "the checker stopped (exit 1): made up It was not checked.")
    assert world.sweep() == dict(ran=True, checked=0, skipped=0, failed=0, queued=0, sent=0, not_sent=0) and len(world.calls) == 3
    rec = world.program("Demo kitchen")
    assert rec["decided"] == v and rec["versions"][v]["failed"] is True and world.store.get("state/pending.json")["programs"] == {}
    # saved again in a form the checker takes: checked as any other
    world.upload("Demo kitchen.mpf", b"a better program")
    world.beat()
    assert world.sweep()["checked"] == 1 and len(world.sent) == 1
    # the bytes that failed, once more: tried from the start, not given up at once
    world.tick(minutes=1)
    world.upload("Demo kitchen.mpf", data)
    world.beat()
    assert world.sweep()["failed"] == 1 and len(world.calls) == 5 and len(world.sent) == 1
    assert world.program("Demo kitchen")["versions"][v]["tries"] == 1


def test_a_fault_nobody_foresaw_is_a_failure_too_and_names_nothing(world, monkeypatch, caplog):
    monkeypatch.setattr(inbox, "examine", lambda *a: (_ for _ in ()).throw(RuntimeError("Demo kitchen.mpf at C:\\secret")))
    world.known().upload("Demo kitchen.mpf", b"program")
    world.beat()
    with caplog.at_level(logging.DEBUG):
        for _ in range(3):
            world.sweep()
    assert "the check failed (RuntimeError) It was not checked." in world.sent[0]["text"]
    assert "cnc check: failed (RuntimeError), try 3" in caplog.messages and "secret" not in "\n".join(caplog.messages)


def test_a_message_is_never_sent_twice(world):
    data = b"program"
    world.known()
    world.findings[sha(data)] = [F("CRITICAL", "Step 1: part of the blade is off the slab.", step=1)]
    world.upload("Demo kitchen.mpf", data)
    world.beat()
    world.sweep()
    assert len(world.sent) == 1
    (msg,) = [m for m in world.messages() if m["kind"] == "program"]
    assert msg["delivered"] == "2026-03-02T15:00:00Z" and msg["tries"] == 1 and world.store.get("state/outbox.json")["waiting"] == []
    for _ in range(3):
        world.tick(minutes=30)
        world.beat()
        world.sweep()
    assert inbox.queue(world.store, "", msg["id"], "program", "the same again") is False       # the same id: nothing is added
    world.sweep()
    assert len(world.sent) == 1 and world.store.get(f"outbox/{msg['id']}.json")["text"] == msg["text"]


# ---------------------------------------------------------------------------------------------------------------------
# what is posted
# ---------------------------------------------------------------------------------------------------------------------
EDGE_1 = F("CRITICAL", "Step 1: the blade runs along the right edge of the slab for 43\". Piece A is 5/64\" from the slab's edge there; "
           "for 18\" part of the blade is off the slab. Limit 1/4\".", step=1)
EDGE_2 = F("CRITICAL", "Step 2: the blade runs along the left edge of the slab for 22\". Piece A is 1/16\" from the slab's edge there. Limit 1/4\".", step=2)
SINK_W = F("WARNING", "Cut-out A1 (28 7/8\" × 15 3/4\") is 5 3/8\" from the back wall: under 5 1/2\" (kitchen, a stone splash).", rule="A1", topic="Sink", piece="A1")
OPEN_C = F("CHECK", "Piece B: one corner where a radius is needed was not found.", rule="A9", topic="Corner radius", piece="B")
NOTE_N = F("NOTE", "The slab outline in this layout was drawn by hand.")


OLD_DAYS = 20                    # saved this long ago: more than inbox.LATE_DAYS, so a CRITICAL of the first day stays in the summary


def first_day(world, name, data, findings, days=OLD_DAYS, layout=None, **kw):
    """A program of the courier's first day, saved `days` ago: its files' change time and the send time in its header."""
    from zoneinfo import ZoneInfo
    when = world.now - timedelta(days=days)
    world.findings[sha(data)] = findings
    world.sent_times[sha(data)] = when.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M:%S")
    assert world.upload(name + ".mpf", data, initial=True, mtime=when.strftime("%Y-%m-%dT%H:%M:%SZ"), **kw).status_code == 200
    if layout:
        world.upload(name + ".dxf", layout, initial=True, mtime=when.strftime("%Y-%m-%dT%H:%M:%SZ"), **kw)


def saved(world, data, findings, name="Demo kitchen", layout=b"layout"):
    """Saves a program (again) with these findings, lets the courier say so, and sweeps."""
    world.tick(minutes=3)
    world.findings[sha(data)] = findings
    assert world.upload(name + ".mpf", data).status_code == 200
    if layout:
        world.upload(name + ".dxf", layout)
    world.beat()
    return world.sweep()


def test_with_cnc_post_problems_a_clean_program_posts_nothing(world):
    assert saved(world.known(), b"v1", [OPEN_C, NOTE_N, F("INFO", "No open line.")]) == dict(ran=True, checked=1, skipped=0, failed=0, queued=0, sent=0, not_sent=0)
    assert [m for m in world.messages() if m["kind"] == "program"] == [] and world.program("Demo kitchen")["posted"] is None
    (row,) = world.store.get("state/recent.json")["programs"]
    assert row["counts"] == dict(CRITICAL=0, WARNING=0, CHECK=1, NOTE=1, INFO=1) and row["message"] is None and row["program"] == "Demo kitchen"


def test_a_program_with_a_mistake_is_one_message_with_its_picture_and_report(world):
    saved(world.known(), b"v1", [EDGE_1, EDGE_2, SINK_W, OPEN_C, NOTE_N])
    (msg,) = world.sent
    assert msg["text"].splitlines() == [
        "<b>CNC check (beta)</b> · Demo kitchen",
        "2 CRITICAL and 1 WARNING in the cuts. Cuts 2 pieces.",          # Task 58: the headline says what happened
        "Sent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"",
        "✗ <b>F1 Slab edge</b> · " + EDGE_1["title"],                        # Task 79: its number on the slab's photo, the sheet and the close-ups
        "✗ <b>F2 Slab edge</b> · " + EDGE_2["title"],
        "! <b>F3 Sink</b> · " + SINK_W["title"],
        "? <b>F4 Corner radius</b> · " + OPEN_C["title"],
        "<i>Beta: measured by code, no AI. Only this chat gets it.</i>"]
    assert msg["kind"] == "program" and msg["test"] is False and re.fullmatch(r"p-saw-pc-demo-kitchen-[0-9a-f]{10}-[0-9a-f]{16}-1", msg["id"])
    (pic,) = msg["pictures"]
    assert pic["name"] == "Demo kitchen - CNC check.png" and __import__("base64").b64decode(pic["content_base64"]) == PNG
    assert msg["report"]["name"] == "Demo kitchen - CNC report.txt" and msg["report"]["caption"] == "Full report (CNC check 0.2)"
    assert __import__("base64").b64decode(msg["report"]["content_base64"]).decode().startswith("CNC check v0.2\nProgram: Demo kitchen")
    posted = world.program("Demo kitchen")["posted"]
    assert [r["title"] for r in posted["findings"]] == [EDGE_1["title"], EDGE_2["title"], SINK_W["title"]] and posted["message"] == msg["id"]


def test_a_program_saved_again(world):
    saved(world.known(), b"v1", [EDGE_1, EDGE_2, SINK_W])
    # the same findings again: nothing (a CHECK more or less is not a reason either)
    saved(world, b"v2", [EDGE_1, EDGE_2, SINK_W, OPEN_C])
    assert len(world.sent) == 1 and len(world.calls) == 2
    # one fixed, one still there with another number and one step later, one new
    edge_moved = F("CRITICAL", "Step 3: the blade runs along the left edge of the slab for 22\". Piece A is 3/32\" from the slab's edge there. Limit 1/4\".", step=3)
    close = F("WARNING", "Pieces A and B are 3/16\" apart. Limit 1/4\".", rule="A3", topic="Pieces too close", piece="A, B")
    saved(world, b"v3", [edge_moved, SINK_W, close])
    assert world.sent[1]["text"].splitlines() == [
        "<b>CNC check (beta)</b> · Demo kitchen · saved again",
        "1 CRITICAL and 2 WARNINGs in the cuts. Cuts 2 pieces.",
        "Sent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"",
        "<b>Fixed:</b>",
        "✓ <b>Slab edge</b> · " + inbox._short(EDGE_2["title"], 200),       # no number: it is on no picture any more
        "<b>Still there:</b>",
        "✗ <b>F1 Slab edge</b> · " + edge_moved["title"],
        "! <b>F2 Sink</b> · " + SINK_W["title"],
        "<b>New:</b>",
        "! <b>F3 Pieces too close</b> · " + close["title"],
        "<i>Beta: measured by code, no AI. Only this chat gets it.</i>"]
    assert len(world.sent[1]["pictures"]) == 1 and world.sent[1]["id"].endswith("-3")
    # clean: one short line, with the sheet and the report (Task 43: the report and the picture every time)
    saved(world, b"v4", [OPEN_C])
    assert world.sent[2]["text"] == "<b>CNC check (beta)</b> · Demo kitchen is clean now (sent 03-02 09:41).\nNo problems in the cuts. Cuts 2 pieces."
    assert len(world.sent[2]["pictures"]) == 1 and world.sent[2]["report"]["name"] == "Demo kitchen - CNC report.txt"
    # clean again: nothing. With a mistake again: a message as for a new program
    saved(world, b"v5", [])
    assert len(world.sent) == 3
    saved(world, b"v6", [SINK_W])
    assert world.sent[3]["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Demo kitchen" and "saved again" not in world.sent[3]["text"]
    # the very first bytes again: checked before, so only what to post is decided, against the last message
    saved(world, b"v1", [EDGE_1, EDGE_2, SINK_W])
    assert len(world.calls) == 6 and world.sent[4]["text"].splitlines()[3:6] == ["<b>Still there:</b>", "! <b>F3 Sink</b> · " + SINK_W["title"], "<b>New:</b>"]


def test_what_is_fixed_what_is_still_there_and_what_is_new(monkeypatch):
    monkeypatch.setenv("CNC_POST", "problems")
    row = lambda f: inbox._row(f)                                            # noqa: E731
    a, b, c = row(EDGE_1), row(EDGE_2), row(SINK_W)
    assert inbox.compare([a, b, c], [a, b, c]) == ([], [a, b, c], [])
    lower = dict(c, level="CRITICAL", title="Cut-out A1 is 1 1/2\" from the back wall.")           # the same rule on the same piece
    assert inbox.compare([a, c], [lower, a]) == ([], [lower, a], [])
    other = row(F("WARNING", "Step 9: the blade runs 3/8\" from the slab's edge.", piece="C", step=9))
    assert inbox.compare([a, b], [other]) == ([a, b], [], [other])
    assert inbox.what_to_post(None, [row(OPEN_C)], False) is None and inbox.what_to_post(None, [a], True) is None
    assert inbox.what_to_post(dict(findings=[a]), [a, row(OPEN_C)], False) is None
    assert inbox.what_to_post(dict(findings=[a]), [], False) == ("clean now", [])
    assert inbox.what_to_post(dict(findings=[]), [], False) is None and inbox.what_to_post(dict(findings=[]), [a], False) == ("problems", [a])
    # by default (Task 43) every checked program gets a message: a clean one, and one saved again with nothing changed
    monkeypatch.delenv("CNC_POST")
    assert inbox.what_to_post(None, [row(OPEN_C)], False) == ("clean", [])
    assert inbox.what_to_post(dict(findings=[a]), [a, row(OPEN_C)], False) == ("same", [a], [], [a], [])
    # what the check no longer tells (the order of the cuts, Task 87) is neither "fixed" nor "no longer found" in the next message
    s3 = row(F("WARNING", "2 cut-outs of piece A are finished after the piece is already cut free: piece A is free at step 4.", rule="S3", topic="Order", step=7))
    assert inbox.what_to_post(dict(findings=[s3, a]), [a], False) == ("same", [a], [], [a], [])
    assert inbox.what_to_post(dict(findings=[s3, a]), [a, b], False) == ("again", [a, b], [], [a], [b])
    assert inbox.what_to_post(dict(findings=[s3]), [], False) == ("clean", [])
    # the first day, or asked for: nothing of its own, unless it is late (a CRITICAL saved in the last 14 days)
    assert inbox.what_to_post(None, [a], True) is None and inbox.what_to_post(None, [row(OPEN_C)], True) is None
    assert inbox.what_to_post(None, [a, c], True, late=True) == ("problems", [a, c])


def test_by_default_every_checked_program_gets_a_message_with_its_sheet_and_report(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    saved(world.known(), b"v1", [NOTE_N])
    assert world.sent[0]["text"] == ("<b>CNC check (beta)</b> · Demo kitchen\nNo problems in the cuts. Cuts 2 pieces.\n"     # Task 58: the headline
                                     "Sent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"")
    assert [p["name"] for p in world.sent[0]["pictures"]] == ["Demo kitchen - CNC check.png"]
    assert world.sent[0]["report"]["name"] == "Demo kitchen - CNC report.txt"
    saved(world, b"v2", [SINK_W])
    saved(world, b"v3", [])
    saved(world, b"v4", [OPEN_C])                                            # clean again: a message all the same
    saved(world, b"v5", [SINK_W])
    saved(world, b"v6", [SINK_W, OPEN_C])                                    # saved again, nothing changed: a message all the same
    assert [t.splitlines()[0] for t in world.texts()[1:]] == [
        "<b>CNC check (beta)</b> · Demo kitchen",
        "<b>CNC check (beta)</b> · Demo kitchen is clean now (sent 03-02 09:41).",
        "<b>CNC check (beta)</b> · Demo kitchen",
        "<b>CNC check (beta)</b> · Demo kitchen",
        "<b>CNC check (beta)</b> · Demo kitchen · saved again, nothing changed"]
    assert world.texts()[5].splitlines()[1:6] == [
        "1 WARNING in the cuts. Cuts 2 pieces.", "Sent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"", "<b>Still there:</b>",
        "! <b>F1 Sink</b> · " + SINK_W["title"], "? <b>F2 Corner radius</b> · " + OPEN_C["title"]]
    assert all(len(m["pictures"]) == 1 and m["report"] for m in world.sent)
    # the areas line rides along on a clean message too
    data = answer("Demo kitchen", [])
    data["areas"] = [dict(line="demo - kitchen: this program cuts 1 of the 4 tops. 3 are not programmed yet.")]
    assert inbox.program_text("Demo kitchen", data, ("clean", []), []).splitlines()[3] == data["areas"][0]["line"]


def test_a_long_message_is_cut_to_whole_lines(world):
    many = [F("CRITICAL", f"Step {k}: " + "the blade is <off> the slab & more. " * 12, step=k) for k in range(1, 15)]      # each its own line
    saved(world.known(), b"v1", many + [dict(OPEN_C, title=f"{OPEN_C['title']} ({k})") for k in range(5)])
    text = world.sent[0]["text"]
    assert len(text) <= inbox.TELEGRAM_MAX and tags(text) <= {"<b>", "</b>", "<i>", "</i>"} and text.endswith(inbox.CLOSING)
    lines = text.splitlines()
    assert sum(ln.startswith(("✗", "!")) for ln in lines) == 8 and "… and 6 more in the full report" in lines
    assert "&lt;off&gt; the slab &amp; more" in text and sum(ln.startswith("?") for ln in lines) <= 3
    # the areas the program is cut from each get their line
    data = answer("Demo kitchen", [SINK_W])
    data["areas"] = [dict(line="demo - kitchen: this program cuts 1 of the 4 tops. 3 are not programmed yet.")]
    text = inbox.program_text("Demo kitchen", data, ("problems", [inbox._row(SINK_W)]), [inbox._row(SINK_W)])
    assert text.splitlines()[-2] == "demo - kitchen: this program cuts 1 of the 4 tops. 3 are not programmed yet."
    assert inbox.facts_line(answer("x", [], layout=False, sent=None)) == "No send time in the program · no layout · 12 steps · 1 1/4\""


def test_the_files_of_the_first_day_are_checked_and_summed_up_in_one_message(world):
    for k, findings in enumerate(([EDGE_1, SINK_W], [SINK_W], [], [OPEN_C])):
        first_day(world, f"Old {k}", b"old program %d" % k, findings)        # saved 20 days ago: the CRITICAL stays in the summary
    world.crash.add(sha(b"broken"))
    first_day(world, "Old broken", b"broken", [])
    world.beat(settled=False)
    world.tick(seconds=40)
    assert world.sweep()["checked"] == 4 and world.sent == [world.sent[0]] and "Courier online" in world.sent[0]["text"]
    world.beat(initial_done=True)                                            # the batch is through, one check still fails
    world.sweep()
    assert len(world.sent) == 1
    world.sweep()
    assert world.sent[1]["kind"] == "summary" and world.sent[1]["text"] == (
        "<b>CNC check (beta)</b> · the first day on SAW-PC\n4 programs of the last 30 days checked: 1 with a CRITICAL, "
        "1 with a WARNING and no CRITICAL, 2 with neither. 1 could not be checked. None was posted one by one.")
    world.beat()
    world.sweep()
    assert len(world.sent) == 2                                              # once
    # one of them saved again later: no message was ever sent about it, so its mistake is posted in full
    saved(world, b"old program 1 moved", [SINK_W], name="Old 1", layout=None)
    assert world.sent[2]["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Old 1" and "saved again" not in world.sent[2]["text"]
    # and a file of the first day saved again on that day is not of the batch any more
    assert world.program("Old 1")["versions"][world.program("Old 1")["decided"]]["initial"] is False


def test_a_test_upload_goes_into_its_own_part_and_says_test(world):
    data = b"program"
    world.findings[sha(data)] = [SINK_W]
    assert world.upload("Demo kitchen.mpf", data, test=True).json() == dict(ok=True, sha256=sha(data), new=True, test=True)
    assert world.beat(test=True).json() == dict(ok=True, resend=[], test=True)
    world.sweep()
    assert world.calls == [("test/", "Demo kitchen", sha(data), None)]
    assert [t.split(" · ")[0] for t in world.texts()] == ["[TEST] <b>Courier online</b> on SAW-PC: watching D:\\CNC programs, 0 files.",
                                                         "[TEST] <b>CNC check (beta)</b>"]
    assert all(m["test"] for m in world.sent) and world.sent[1]["pictures"] and world.sent[1]["report"]
    # no real program, no real courier, no real file: everything is under test/, but for the sweep's own lock
    assert [p for p in world.store.b.names("") if not p.startswith("test/")] == ["state/sweep.json"]
    assert world.program("Demo kitchen") is None and world.program("Demo kitchen", part="test/")["decided"]
    # the watch never looks at a test courier
    world.tick(minutes=120)
    world.sweep(watching=True)
    assert len(world.sent) == 2
    assert world.store.wipe("test/") > 0 and world.store.b.names("test/") == []
    # after a wipe the courier's list no longer matches: it is asked for the file again
    r = world.beat(files=[dict(name="Demo kitchen.mpf", size=7, mtime="2026-03-02T15:00:00Z", sha256=sha(data), sent=True)], test=True)
    assert r.json()["resend"] == ["Demo kitchen.mpf"]


# ---------------------------------------------------------------------------------------------------------------------
# the way to the chat
# ---------------------------------------------------------------------------------------------------------------------
def test_n8n_down_the_message_stays_and_goes_out_later(world):
    world.down = True
    assert saved(world, b"v1", [SINK_W])["not_sent"] == 2                    # the courier's first heartbeat, and the program
    msg = next(m for m in world.messages() if m["kind"] == "program")
    assert msg["delivered"] is None and msg["tries"] == 1 and msg["last_error"] == "n8n answered 500"
    assert world.store.get("state/outbox.json")["waiting"] == [f"courier-saw-pc-online", msg["id"]]
    world.tick(seconds=30)
    assert world.sweep()["not_sent"] == 0                                    # too soon for the second try
    world.tick(seconds=31)
    world.down = False
    assert world.sweep()["sent"] == 2 and [m["kind"] for m in world.sent] == ["courier", "program"]
    assert world.store.get(f"outbox/{msg['id']}.json")["tries"] == 2 and world.store.get("state/outbox.json")["waiting"] == []


def test_five_tries_at_most_then_the_status_shows_it(world):
    world.down = True
    saved(world, b"v1", [SINK_W])
    for _ in range(8):
        world.tick(minutes=121)
        world.sweep()
    msg = next(m for m in world.messages() if m["kind"] == "program")
    assert msg["tries"] == 5 and msg["gave_up"] is True and msg["delivered"] is None
    world.down = False
    world.tick(minutes=121)
    assert world.sweep()["sent"] == 0 and world.sent == []
    out = world.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()["outbox"]
    assert [(m["kind"], m["tries"], m["gave_up"], m["last_error"]) for m in out] == [("courier", 5, True, "n8n answered 500"),
                                                                                    ("program", 5, True, "n8n answered 500")]


@pytest.mark.parametrize("url, why", [
    ("", "not set: messages wait in the outbox"),
    ("http://made-up.n8n.cloud/webhook/x", "refused: the address is not https"),
    ("https://made-up.n8n.cloud.example.com/webhook/x", "refused: the host is not an allowed one"),
    ("https://n8n.cloud.example.com/webhook/x", "refused: the host is not an allowed one"),
    ("https://evil-n8n.cloud/webhook/x", "refused: the host is not an allowed one"),
    ("https://user:pw@made-up.n8n.cloud/webhook/x", "refused: the address has a user name, a port or no host"),
    ("https://made-up.n8n.cloud:8443/webhook/x", "refused: the address has a user name, a port or no host"),
    ("https://[bad/webhook", "refused: the address cannot be read"),
])
def test_an_address_that_is_not_https_on_an_allowed_host_gets_nothing(world, monkeypatch, url, why):
    monkeypatch.setenv("CNC_NOTIFY_URL", url)
    called = []
    monkeypatch.setattr(inbox, "NOTIFY", lambda *a: called.append(a) or (True, None))
    saved(world, b"v1", [SINK_W])
    assert called == [] and inbox.notify_address() == (None, why)
    status = world.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()
    assert status["settings"]["notify"] == why and [m["tries"] for m in status["outbox"]] == [0, 0]     # they wait, no try is used up
    # set right, they go out
    monkeypatch.setenv("CNC_NOTIFY_URL", "https://made-up.n8n.cloud/webhook/x")
    world.sweep()
    assert len(called) == 2 and called[0][0] == "https://made-up.n8n.cloud/webhook/x"


def test_a_setting_can_add_a_host(monkeypatch):
    monkeypatch.setenv("CNC_NOTIFY_URL", "https://n8n.shop.example/webhook/x")
    assert inbox.notify_address()[0] is None
    monkeypatch.setenv("CNC_NOTIFY_HOSTS", "other.example, N8N.shop.example")
    assert inbox.notify_address() == ("https://n8n.shop.example/webhook/x", None)


def test_the_message_goes_to_n8n_with_the_checker_key_and_follows_no_redirect(monkeypatch):
    import httpx
    seen = {}

    def post(url, **kw):
        seen.update(url=url, **kw)
        return httpx.Response(seen.get("answer", 200))
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    assert inbox.send_to_n8n("https://made-up.n8n.cloud/webhook/x", dict(id="m-1", text="hello")) == (True, None)
    assert seen["headers"] == {"X-Api-Key": KEY} and seen["follow_redirects"] is False and seen["json"] == dict(id="m-1", text="hello")
    for code in (302, 404, 500):
        seen["answer"] = code
        assert inbox.send_to_n8n("https://made-up.n8n.cloud/webhook/x", {}) == (False, f"n8n answered {code}")
    monkeypatch.setattr(httpx, "post", lambda url, **kw: (_ for _ in ()).throw(httpx.ConnectTimeout("made-up.n8n.cloud/webhook/x")))
    assert inbox.send_to_n8n("https://made-up.n8n.cloud/webhook/x", {}) == (False, "no answer from n8n (ConnectTimeout)")
    monkeypatch.delenv("CHECKER_API_KEY")
    assert inbox.send_to_n8n("https://made-up.n8n.cloud/webhook/x", {}) == (False, "no checker key on the server")


# ---------------------------------------------------------------------------------------------------------------------
# the courier: its heartbeat, the files to send again, and the watch
# ---------------------------------------------------------------------------------------------------------------------
def test_the_first_heartbeat_ever_says_the_courier_is_online(world):
    listed = [dict(name=f"Job {k}.mpf", size=10, mtime="2026-03-02T14:00:00Z", sha256=None, sent=False) for k in range(3)]
    assert world.beat(files=listed, settled=False).json() == dict(ok=True, resend=[], test=False)
    world.sweep()
    assert world.texts() == ["<b>Courier online</b> on SAW-PC: watching D:\\CNC programs, 3 files."]
    world.tick(minutes=1)
    world.beat(files=listed)
    world.sweep()
    assert len(world.sent) == 1                                              # once, ever
    rec = world.store.get("courier/saw-pc.json")
    assert (rec["pc"], rec["version"], rec["folder"], rec["files"], rec["sent"]) == ("SAW-PC", "1.0", "D:\\CNC programs", 3, 0)
    assert rec["first_heard"] == "2026-03-02T15:00:00Z" and rec["heard"] == "2026-03-02T15:01:00Z"
    assert rec["settled_at"] == "2026-03-02T15:01:00.000000Z"               # to the microsecond: see is_ready
    assert [f["name"] for f in world.store.get("courier/saw-pc.files.json")["files"]] == ["Job 0.mpf", "Job 1.mpf", "Job 2.mpf"]


def test_a_heartbeat_the_service_does_not_take(world):
    h = {"X-Courier-Key": COURIER}
    assert world.client.post("/cnc/heartbeat", content=b"not json", headers=h).status_code == 400
    assert world.client.post("/cnc/heartbeat", json=[1], headers=h).status_code == 400
    assert world.client.post("/cnc/heartbeat", json=dict(pc="two words"), headers=h).status_code == 400
    assert world.client.post("/cnc/heartbeat", json=dict(pc=PC, files="all of them"), headers=h).status_code == 400
    assert world.client.post("/cnc/heartbeat", json=dict(pc=PC, files=[dict(size=1)]), headers=h).status_code == 400
    assert world.beat(key=None).status_code == 401 and world.kicks == []
    # what it does not know is left out, never an error
    r = world.client.post("/cnc/heartbeat", json=dict(pc=PC, files=[dict(name="x.txt"), dict(name="a.mpf", size="big", sha256="?", sent=True)],
                                                     waiting="many", something="new"), headers=h)
    assert r.status_code == 200 and world.store.get("courier/saw-pc.json")["files"] == 1 and world.kicks == [False]


def test_a_file_the_courier_calls_sent_and_the_store_lacks_is_asked_for_again(world):
    world.upload("Have.mpf", b"have")
    listed = [dict(name="Have.mpf", size=4, mtime="2026-03-02T14:00:00Z", sha256=sha(b"have"), sent=True),
              dict(name="Lost.mpf", size=4, mtime="2026-03-02T14:01:00Z", sha256=sha(b"lost"), sent=True),
              dict(name="Old, only seen.mpf", size=4, mtime="2025-01-02T14:01:00Z", sha256=sha(b"old"), sent=False),
              dict(name="Waiting.dxf", size=4, mtime="2026-03-02T14:02:00Z", sha256=None, sent=False)]
    assert world.beat(files=listed).json()["resend"] == ["Lost.mpf"]
    assert world.store.get("courier/saw-pc.json")["listing"]["missing"] == 1
    world.tick(minutes=1)
    assert world.beat(files=listed).json()["resend"] == ["Lost.mpf"]         # until it is there
    world.upload("Lost.mpf", b"lost")
    assert world.beat(files=listed).json()["resend"] == []
    # nothing changed in the folder: the store is not asked again today ...
    asked = []
    real = world.store.have
    world.store.have = lambda shas, part="": asked.append(len(shas)) or real(shas, part)
    world.tick(minutes=1)
    assert world.beat(files=listed).json()["resend"] == [] and asked == []
    # ... but once on the next day, so a file lost from the store later is found out
    world.store.b.delete(f"files/{sha(b'have')}")
    world.tick(minutes=24 * 60)
    assert world.beat(files=listed).json()["resend"] == ["Have.mpf"] and asked == [2]
    del world.store.have
    # the name comes back as the courier sent it, and a name it never listed is never asked for
    odd = [dict(name="D:\\CNC programs\\Lost 2.MPF", size=1, mtime=1772463600, sha256=sha(b"lost 2").upper(), sent=True)]
    assert world.beat(files=odd).json()["resend"] == ["D:\\CNC programs\\Lost 2.MPF"]


def at_local(world, day, hhmm, month=3):
    """Sets the clock to a time of day in New York, in the weeks round March 1, 2026 (UTC-5)."""
    h, m = map(int, hhmm.split(":"))
    world.now = datetime(2026, month, day, h + 5, m, 0, tzinfo=timezone.utc)


def test_no_heartbeat_by_nine_on_a_working_day(world):
    at_local(world, 27, "16:00", month=2)                                    # a Friday
    world.beat()
    world.sweep()
    assert len(world.sent) == 1                                              # "Courier online"
    at_local(world, 28, "10:00", month=2)                                    # Saturday and Sunday: not working days
    world.sweep(watching=True)
    at_local(world, 1, "10:00")
    world.sweep(watching=True)
    at_local(world, 2, "07:59")
    world.sweep(watching=True)
    at_local(world, 2, "08:59")                                              # the PC is switched on in the morning: an hour's grace
    world.sweep(watching=True)
    assert len(world.sent) == 1
    at_local(world, 2, "09:00")
    world.sweep(watching=True)
    assert world.texts()[1] == ("<b>The courier on SAW-PC has not been heard from since Fri 02-27 16:00.</b> "
                                "Programs sent to the saw are not being checked.")
    for hhmm in ("09:30", "12:00", "16:59"):                                 # once a day at most
        at_local(world, 2, hhmm)
        world.sweep(watching=True)
    assert len(world.sent) == 2
    at_local(world, 3, "09:00")                                              # the next day: again
    world.sweep(watching=True)
    assert len(world.sent) == 3 and "since Fri 02-27 16:00" in world.texts()[2]
    at_local(world, 3, "09:20")
    world.beat()
    world.sweep()
    assert world.texts()[3] == "The courier on SAW-PC is back."
    world.tick(minutes=1)
    world.beat()
    world.sweep()
    assert len(world.sent) == 4                                              # said once


def test_silent_for_twenty_minutes_after_being_heard(world):
    at_local(world, 2, "10:00")
    world.beat()
    world.sweep()
    at_local(world, 2, "10:19")
    world.sweep(watching=True)
    assert len(world.sent) == 1
    world.sweep()                                                            # a sweep that is not the watch never looks
    at_local(world, 2, "10:20")
    world.sweep()
    assert len(world.sent) == 1
    world.sweep(watching=True)
    assert "has not been heard from since Mon 03-02 10:00" in world.texts()[1]
    at_local(world, 2, "10:40")
    world.beat()
    world.sweep()
    assert world.texts()[2] == "The courier on SAW-PC is back."
    at_local(world, 2, "13:00")                                              # silent again the same day: no second message
    world.sweep(watching=True)
    assert len(world.sent) == 3


def test_nothing_outside_working_hours(world, monkeypatch):
    at_local(world, 2, "16:30")
    world.beat()
    world.sweep()
    for day, hhmm in ((2, "17:00"), (2, "17:30"), (2, "18:59"), (3, "07:00"), (3, "08:30")):
        at_local(world, day, hhmm)
        world.sweep(watching=True)
    assert len(world.sent) == 1
    # the hours and the time zone are settings
    monkeypatch.setenv("CNC_HOURS", "Mon-Sat 06:00-14:30")
    monkeypatch.setenv("CNC_TZ", "America/Chicago")
    h = inbox.working_hours()
    assert (h["days"], h["start"], h["end"], h["zone"], h["problem"]) == ({0, 1, 2, 3, 4, 5}, 360, 870, "America/Chicago", None)
    at_local(world, 3, "08:10")                                              # 07:10 in Chicago: past six plus the hour's grace
    world.sweep(watching=True)
    assert len(world.sent) == 2
    monkeypatch.setenv("CNC_HOURS", "whenever")
    monkeypatch.setenv("CNC_TZ", "Mars/Olympus")
    h = inbox.working_hours()
    assert (h["text"], h["zone"]) == ("Mon-Fri 08:00-17:00", "America/New_York") and "could not be read" in h["problem"]


def test_the_watch_route_starts_the_sweep_and_the_watch(world):
    r = world.client.post("/cnc/watch", headers={"X-Api-Key": KEY})
    assert r.status_code == 200 and r.json() == dict(ok=True, started=True) and world.kicks == [True]


def test_the_sweep_is_started_in_the_background_and_asked_again_while_it_runs(world, monkeypatch):
    monkeypatch.undo()                                                       # the real kick
    ran, gate = [], threading.Event()

    def slow_sweep(store, watching=False):
        ran.append(watching)
        gate.wait(2)
    monkeypatch.setattr(inbox, "sweep", slow_sweep)
    monkeypatch.setenv("JOB_STORE", f"dir:{world.store.b.root}")
    inbox.kick()
    time.sleep(0.1)
    inbox.kick(watching=True)                                                # while the first runs: once more, with the watch
    inbox.kick()
    gate.set()
    for _ in range(50):
        if len(ran) == 2 and not inbox._state["running"]:
            break
        time.sleep(0.05)
    assert ran == [False, True] and inbox._state == dict(running=False, again=False, watching=False)


# ---------------------------------------------------------------------------------------------------------------------
# /cnc/status
# ---------------------------------------------------------------------------------------------------------------------
def test_the_status_shows_the_courier_the_programs_what_waits_and_the_outbox(world):
    saved(world.known(), b"v1", [EDGE_1, SINK_W])
    saved(world, b"clean", [], name="Demo vanity")
    world.tick(seconds=5)
    world.upload("Waiting.mpf", b"waiting")
    world.findings[sha(b"t")] = [SINK_W]
    world.upload("Test job.mpf", b"t", test=True)
    world.beat(test=True)
    world.sweep()
    s = world.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()
    assert s["settings"] == dict(courier_key="set", notify="set", post="problems", scope="all", hours="Mon-Fri 08:00-17:00",
                                 time_zone="America/New_York", problem=None, channels=["telegram", "whatsapp"],
                                 whatsapp="not set: WhatsApp is off", whatsapp_pictures="png", scope_whatsapp="all",
                                 whatsapp_every_program_since=None, whatsapp_reports_last_hour=0)
    (c,) = s["couriers"]
    assert (c["pc"], c["version"], c["settled"], c["waiting"], c["missing"], c["uploads"]["count"]) == ("SAW-PC", "1.0", True, 0, 0, 5)
    assert [(p["program"], p["counts"]["CRITICAL"], p["counts"]["WARNING"], p["posted"]) for p in s["programs"]] == [
        ("Demo vanity", 0, 0, None), ("Demo kitchen", 1, 1, "problems")]
    assert s["waiting"] == [dict(program=f"saw-pc/{inbox.program_key('Waiting')}", last_arrival=world.store.stamp(), first_day=False)]
    assert s["outbox"] == [] and s["sweep"]["by"] is None
    assert [p["program"] for p in s["test"]["programs"]] == ["Test job"] and s["test"]["outbox"] == [] and s["test"]["waiting"] == []
    assert s["test"]["couriers"][0]["pc"] == "SAW-PC"


# ---------------------------------------------------------------------------------------------------------------------
# made-up jobs through the whole chain, with the real checker: upload -> message text, picture and report
# ---------------------------------------------------------------------------------------------------------------------
def template(world, folder, pieces, name="demo - kitchen", mark=False, received=None):
    """Stores a made-up template in the job record, the way the template check does. mark: it came in an email the
    templater sent the shop (the service's own routes always say so). received: the date of that email."""
    os.makedirs(str(folder), exist_ok=True)
    path = synthetic.shaped(str(folder), pieces, (), name)
    item = dict(name=os.path.basename(path), data=open(path, "rb").read(), result=tc.to_dict(tc.run(path)))
    world.store.store_templates([item], dict(subject=name, received_at=received), by="template-check " + tc.VERSION, route="check-json", mark=mark)


def program(world, folder, name, pieces, sent, slab=(150, 90), test=False, **kw):
    """Writes a made-up program and its layout and uploads both, as the courier does."""
    os.makedirs(str(folder), exist_ok=True)
    prog, lay = syn.write(str(folder), syn.Job(name=name, slab=syn.scan(*slab), pieces=pieces), sent=sent, **kw)
    for path in (prog, lay):
        if path:
            assert world.upload(os.path.basename(path), open(path, "rb").read(), test=test).status_code == 200


def test_a_made_up_job_through_the_whole_chain(world, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    monkeypatch.setenv("TEMPLATER_NAME", "Chris")
    template(world, tmp_path / "t", [L_TOP, RUN, END])
    # the first program cuts the L with a sink 4.9" from the back wall; the second cuts the run, and the L a second time
    close = (SINK[0], 4.9) + SINK[2:]
    with caplog.at_level(logging.DEBUG):
        program(world, tmp_path / "p1", "Demo slab 1", [laid(L_TOP, at=(10.0, 10.0), sinks=[close])], "2026-03-02 09:41:07.000")
        world.beat()
        assert world.sweep()["checked"] == 1
        world.tick(minutes=20)
        # (the run lies 0.3" from the slab's edge: the warning that is still there when the program is saved again, below)
        program(world, tmp_path / "p2", "Demo slab 2", [laid(RUN, at=(10.0, 0.3)), laid(L_TOP, turn=180, at=(10.0, 40.0), sinks=[SINK])],
                "2026-03-02 10:02:00.000", slab=(160, 110))
        world.beat()
        assert world.sweep()["checked"] == 1
    first, second = world.sent[1], world.sent[2]
    lines = first["text"].splitlines()
    assert lines[:2] == ["<b>CNC check (beta)</b> · Demo slab 1", "1 WARNING in the cuts. Cuts 1 top."]           # Task 58: the headline
    assert lines[2] == "Sent 03-02 09:41 · 1 piece, 1 cut-out · " + lines[2].split(" · ", 2)[2] and lines[2].endswith("steps · 1 1/4\"")
    assert "! <b>F1 Sink</b> · Cut-out A1 (30\" × 16\") is 4 7/8\" from the back wall: under 5 1/2\" (kitchen, a stone splash assumed)." in lines
    k = lines.index("<b>Chris's email of Mar 2 (demo - kitchen):</b> 3 tops.")                 # Task 58: the job block
    # the slab is far bigger than the job, and nearly all of the left-over stays: a note in the report, no line in the message (Task 74)
    assert [ln for ln in lines[3:k] if "Sink" not in ln] == [] and "Left-over" not in first["text"]
    assert lines[k + 1:] == ["✓ Cut here: A kitchen L-top 96\" × 60\".",
                             "Still to program: kitchen 40\" × 25 1/2\"; kitchen 36\" × 25 1/2\".",
                             "Programs for this job so far: Demo slab 1 (slab 9000001, this one).", inbox.CLOSING]
    assert tags(first["text"]) <= {"<b>", "</b>", "<i>", "</i>"}
    png = __import__("base64").b64decode(first["pictures"][0]["content_base64"])
    assert png.startswith(b"\x89PNG") and len(png) > 20000 and first["pictures"][0]["name"] == "Demo slab 1 - CNC check.png"
    report = __import__("base64").b64decode(first["report"]["content_base64"]).decode("utf-8")
    assert report.startswith(f"CNC check v{CNC_VERSION}\nProgram: Demo slab 1\n") and "Layout: Demo slab 1.dxf" in report
    assert "TEMPLATES (1 template stored; 1 of the 1 outline of this layout found in them)" in report
    assert "To the red edge behind it in Chris's drawing" in report         # the names come from the deployment
    (over,) = [ln.strip() for ln in report.splitlines() if "Left-over 80 1/4" in ln]
    assert over.endswith("[A4] Left-over 80 1/4\" × 54\": step 3 runs 3 1/2\" into it (step 6 runs 3 3/8\" into it too). 76 1/4\" × 54\" stays in one piece.")
    # the second program knows what the first one cut: read from the area's record
    assert "! <b>Area</b> · Piece A (top 96\" × 60\" of \"demo - kitchen\") was already cut in program \"Demo slab 1\", sent 2026-03-02 09:41:07." \
        in unnumbered(second["text"]).splitlines()
    assert second["text"].splitlines()[-5:-1] == [
        "✓ Cut here: A kitchen L-top 96\" × 60\"; B kitchen 40\" × 25 1/2\".",
        "Programmed before in Demo slab 1 (slab 9000001, Mar 2 09:41): kitchen L-top 96\" × 60\".",
        "Still to program: kitchen 36\" × 25 1/2\".",
        "Programs for this job so far: Demo slab 1 (slab 9000001, Mar 2 09:41), Demo slab 2 (slab 9000001, this one)."]
    area = world.store.get("areas/demo/kitchen.json")
    keys = [f"saw-pc/{inbox.program_key(n)}" for n in ("Demo slab 1", "Demo slab 2")]
    assert sorted(area["programs"]) == sorted(keys) and len(area["templates"]) == 1
    assert [e["cut"] for e in area["programs"][keys[1]]["pieces"]] == [True, True] and area["stand"]["program"] == "Demo slab 2"
    assert area["stand"]["areas"][0]["not_programmed"] == 1
    rec = world.program("Demo slab 2")
    ver = rec["versions"][rec["decided"]]
    assert ver["counts"]["WARNING"] >= 1 and [k["template"] for k in ver["links"]] == ["demo - kitchen"] * 2 and rec["areas"] == ["areas/demo/kitchen.json"]
    assert ver["seconds"]["total"] < 20 and ver["templates"] == 1
    # the second program saved again without the L: the warning is gone, and the area no longer counts it there
    world.tick(minutes=10)
    program(world, tmp_path / "p3", "Demo slab 2", [laid(RUN, at=(10.0, 0.3))], "2026-03-02 10:30:00.000", slab=(160, 110))
    world.beat()
    world.sweep()
    again = world.texts()[3].splitlines()
    # the second line says what the new save changed (Task 73)
    assert again[0] == "<b>CNC check (beta)</b> · Demo slab 2" and again[1].startswith("Saved again at 10:30 am: no cuts any more for a 96\" × 60\" piece")
    assert again[3].startswith("Sent 03-02 10:30 · 1 piece, 0 cut-outs · ") and again[4] == "<b>Fixed:</b>" and any(ln.startswith("✓ <b>Area</b> · Piece A (top 96\" × 60\" of \"demo - kitchen\") was already cut")
                                               for ln in again[5:again.index("<b>Still there:</b>")])
    assert again[-5:-1] == ["✓ Cut here: A kitchen 40\" × 25 1/2\".", "Programmed before in Demo slab 1 (slab 9000001, Mar 2 09:41): kitchen L-top 96\" × 60\".",
                            "Still to program: kitchen 36\" × 25 1/2\".",
                            "Programs for this job so far: Demo slab 1 (slab 9000001, Mar 2 09:41), Demo slab 2 (slab 9000001, this one)."]
    assert [e["piece"] for e in world.store.get("areas/demo/kitchen.json")["programs"][keys[1]]["pieces"]] == ['top 40" × 25 1/2"']
    # every outline each program cut, in the PC's cut index (Task 49): the second one saved again holds the run alone
    cut = world.store.get("index/cut-saw-pc.json")["programs"]
    assert sorted(cut) == sorted(keys) and [o["label"] for o in cut[keys[0]]["outlines"]] == ["A"] and "outline" in cut[keys[0]]["outlines"][0]
    assert cut[keys[1]]["program"] == "Demo slab 2" and [(o["label"], o["area"]) for o in cut[keys[1]]["outlines"]] == [("A", 1019.95)]
    assert "outline" not in cut[keys[1]]["outlines"][0] and "outlines" not in area["programs"][keys[1]]     # a rectangle: its box
    # no file name and no customer's name in the log
    text = "\n".join(caplog.messages).lower()
    assert "cnc check:" in text and "cnc/files: .mpf" in text and "cnc sweep: 1 checked" in text and "cnc message: delivered" in text
    for word in ("demo", "slab 1", "kitchen", ".dxf\"", "chris"):
        assert word not in text, word


def test_a_test_upload_reads_the_real_templates_and_changes_no_real_record(world, tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    template(world, tmp_path / "t", [L_TOP, RUN, END])
    before = {p: world.store.b.read(p)[0] for p in world.store.b.names("") if not p.startswith("events/")}
    program(world, tmp_path / "p1", "Demo slab 1", [laid(L_TOP, at=(10.0, 10.0), sinks=[SINK])], "2026-03-02 09:41:07.000", test=True)
    world.beat(test=True)
    assert world.sweep()["checked"] == 1
    rec = world.program("Demo slab 1", part="test/")
    ver = rec["versions"][rec["decided"]]
    assert [k["template"] for k in ver["links"]] == ["demo - kitchen"] and rec["areas"] == ["test/areas/demo/kitchen.json"]
    assert sorted(world.store.get("test/areas/demo/kitchen.json")["programs"]) == [f"saw-pc/{inbox.program_key('Demo slab 1')}"]
    after = {p: world.store.b.read(p)[0] for p in world.store.b.names("") if not p.startswith(("events/", "test/")) and p != "state/sweep.json"}
    assert after == before and "programs" not in world.store.get("areas/demo/kitchen.json")
    assert sorted(world.store.get("test/index/cut-saw-pc.json")["programs"]) == [f"saw-pc/{inbox.program_key('Demo slab 1')}"]


def test_a_program_with_no_layout_and_one_the_checker_cannot_read(world, tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    monkeypatch.setenv("CNC_POST", "all")
    os.makedirs(str(tmp_path / "p"))
    prog, _ = syn.write(str(tmp_path / "p"), syn.vanity(name="Demo vanity"), layout=False)
    world.upload("Demo vanity.mpf", open(prog, "rb").read())
    world.upload("Not a program.mpf", b"\x00\x01 nothing a saw could run")
    world.beat()
    out = world.sweep()
    assert out["checked"] + out["failed"] == 2 and out["checked"] >= 1
    rec = world.program("Demo vanity")
    assert rec["versions"][rec["decided"]]["dxf"] is None
    text = next(t for t in world.texts() if "Demo vanity" in t)
    assert text.splitlines()[1] == "No problems in the cuts. No layout came with the program." and "no layout" in text.splitlines()[2]


# ---------------------------------------------------------------------------------------------------------------------
# whose job a program is (CNC_SCOPE=mine, the default): only the jobs of the templater's emails to the shop
# ---------------------------------------------------------------------------------------------------------------------
NOT_MINE = "no piece fits a template the templater sent the shop, and the file name names none of the shop's customers"
NO_LAYOUT = "no layout, so the pieces cannot be matched"
CLOSE_SINK = (SINK[0], 4.9) + SINK[2:]              # 4.9" from the back wall: a WARNING


@pytest.fixture
def sorting(world, monkeypatch):
    """The world with the default scope: the shop's jobs only, checked by the real checker."""
    monkeypatch.delenv("CNC_SCOPE")
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    return world.known()


def decided(world, stem, part=""):
    rec = world.program(stem, part=part)
    return rec["versions"][rec["decided"]]


def status_of(world, key="programs"):
    s = world.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()
    return {p["program"]: p["whose"] for p in s[key]}, s


def test_a_program_is_the_shops_when_a_piece_fits_a_template_that_counts(sorting, tmp_path):
    world = sorting
    template(world, tmp_path / "t1", [L_TOP, RUN, END], "demo - kitchen", mark=True)
    template(world, tmp_path / "t2", [VANITY], "other - bath")                # stored some other way: it does not count
    program(world, tmp_path / "p1", "Slab 7", [laid(L_TOP, at=(10.0, 10.0), sinks=[CLOSE_SINK])], "2026-03-02 09:41:07.000")
    program(world, tmp_path / "p2", "Slab 8", [laid(VANITY, at=(10.0, 10.0))], "2026-03-02 09:50:00.000", slab=(160, 110))
    world.beat()
    assert world.sweep() == dict(ran=True, checked=1, skipped=1, failed=0, queued=1, sent=1, not_sent=0)
    (msg,) = world.sent
    assert msg["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Slab 7"
    said = '! <b>F1 Sink</b> · Cut-out A1 (30" × 16") is 4 7/8" from the back wall: under 5 1/2" (kitchen, a stone splash assumed).'
    assert said in msg["text"].splitlines()
    mine, other = decided(world, "Slab 7"), decided(world, "Slab 8")
    assert (mine["mine"], mine["skipped"], mine["named"]) == ("shape", None, None) and mine["counts"]["WARNING"] >= 1
    # the skipped one: its files and its version are kept, with the reason; stopped after the first pass, so no result
    assert (other["mine"], other["skipped"]) == (None, NOT_MINE) and other["result"] is None and other["counts"] is None
    assert world.store.file(other["mpf"]) is not None and other["seconds"]["check"] == 0.0 and other["templates"] == 0
    # it never reaches the outbox or a checklist
    assert [m["kind"] for m in world.messages()] == ["courier", "program"]
    assert "programs" not in world.store.get("areas/other/bath.json") and world.program("Slab 8")["areas"] == []
    assert sorted(world.store.get("areas/demo/kitchen.json")["programs"]) == [f"saw-pc/{inbox.program_key('Slab 7')}"]
    whose, s = status_of(world)
    assert whose == {"Slab 7": "the shop's (by shape)", "Slab 8": f"skipped ({NOT_MINE})"}
    assert s["skipped_today"] == 1 and s["settings"]["scope"] == "mine" and s["waiting"] == []
    # however often the sweep runs: decided once
    world.beat()
    assert world.sweep() == dict(ran=True, checked=0, skipped=0, failed=0, queued=0, sent=0, not_sent=0)
    # the report counts the templates that count
    report = world.store.file(mine["report"]).decode("utf-8")
    assert "TEMPLATES (1 template stored; 1 of the 1 outline of this layout found in them)" in report


def test_a_piece_that_no_longer_fits_is_taken_by_the_customers_name(sorting, tmp_path):
    world = sorting
    template(world, tmp_path / "t", [L_TOP, RUN, END], "jane roe - kitchen", mark=True)
    # the long leg of the L cut as two pieces with a seam: neither fits the drawing. The two lie 0.4" apart: a WARNING
    halves = [syn.Piece(syn.rect(10, 10, 48, 25.5)), syn.Piece(syn.rect(58.4, 10, 48, 25.5))]
    program(world, tmp_path / "p1", "3012 Jane_Roe kitchen 2", halves, "2026-03-02 09:41:07.000")
    program(world, tmp_path / "p2", "Jane and Roe kitchen", halves, "2026-03-02 09:45:00.000")     # the words are not next to each other
    world.beat()
    out = world.sweep()
    assert (out["checked"], out["skipped"], out["queued"]) == (1, 1, 1)
    (msg,) = world.sent
    lines = unnumbered(msg["text"]).splitlines()
    assert lines[0] == "<b>CNC check (beta)</b> · 3012 Jane_Roe kitchen 2"
    assert ("? <b>Template</b> · No piece of this program fits the templater's drawing exactly. It is taken as the shop's job by its name "
            "(customer jane roe).") in lines
    assert any(ln.startswith("! <b>Pieces too close</b> · Pieces A and B are ") for ln in lines)
    ver = decided(world, "3012 Jane_Roe kitchen 2")
    assert (ver["mine"], ver["named"], ver["skipped"], ver["links"]) == ("name", "jane roe", None, [])
    report = world.store.file(ver["report"]).decode("utf-8")
    assert "[T4] No piece of this program fits the templater's drawing exactly." in report and ver["counts"]["CHECK"] >= 1
    assert decided(world, "Jane and Roe kitchen")["skipped"] == NOT_MINE
    assert status_of(world)[0]["3012 Jane_Roe kitchen 2"] == "the shop's (by name)"
    # a program with no layout yet whose name names the customer: the shop's, and it gets the program-only check
    os.makedirs(str(tmp_path / "p3"))
    prog, _ = syn.write(str(tmp_path / "p3"), syn.vanity(name="Jane Roe vanity"), layout=False)
    world.upload("Jane Roe vanity.mpf", open(prog, "rb").read())
    world.beat()
    assert world.sweep()["checked"] == 1
    ver = decided(world, "Jane Roe vanity")
    assert (ver["mine"], ver["named"], ver["dxf"]) == ("name", "jane roe", None)
    assert "[T4]" not in world.store.file(ver["report"]).decode("utf-8")      # nothing is said of pieces nobody has seen


def test_a_name_counts_for_ninety_days_and_a_shape_for_ever(sorting, tmp_path):
    world = sorting
    long_ago = (world.now - timedelta(days=100)).strftime("%Y-%m-%dT%H:%M:%SZ")
    template(world, tmp_path / "t", [L_TOP, RUN, END], "jane roe - kitchen", mark=True, received=long_ago)
    assert world.store.customers(world.store.index(), 90) == [] and world.store.customers(world.store.index(), 101) == ["jane roe"]
    halves = [syn.Piece(syn.rect(10, 10, 48, 25.5)), syn.Piece(syn.rect(58.4, 10, 48, 25.5))]
    program(world, tmp_path / "p1", "Jane Roe kitchen 2", halves, "2026-03-02 09:41:07.000")
    program(world, tmp_path / "p2", "Jane Roe kitchen 3", [laid(RUN, at=(10.0, 10.0))], "2026-03-02 09:45:00.000")
    world.beat()
    out = world.sweep()
    assert (out["checked"], out["skipped"]) == (1, 1)
    assert decided(world, "Jane Roe kitchen 2")["skipped"] == NOT_MINE          # its customer's template came in 100 days ago
    assert decided(world, "Jane Roe kitchen 3")["mine"] == "shape"              # a piece that fits is the shop's whenever it came


def test_two_jobs_on_one_slab_one_of_them_the_shops(sorting, tmp_path):
    world = sorting
    template(world, tmp_path / "t1", [L_TOP, RUN, END], "demo - kitchen", mark=True)
    template(world, tmp_path / "t2", [VANITY], "other - bath")
    # the run of the shop's kitchen and the other job's vanity, 0.4" apart on one slab
    program(world, tmp_path / "p", "Slab 9", [laid(RUN, at=(10.0, 10.0)), laid(VANITY, at=(10.0, 35.9))], "2026-03-02 09:41:07.000")
    world.beat()
    assert world.sweep()["checked"] == 1
    lines = world.sent[0]["text"].splitlines()
    assert any("Pieces too close</b>" in ln for ln in lines)                     # the whole program is checked: one slab, one cut
    assert lines[1] == "1 WARNING in the cuts. Cuts 1 top and 1 more piece (60\" × 22\")."  # Task 58: the job block, the shop's job only
    k = next(i for i, ln in enumerate(lines) if ln.endswith("(demo - kitchen):</b> 3 tops."))
    assert lines[k + 1:k + 3] == ["✓ Cut here: B kitchen 40\" × 25 1/2\".", "Still to program: kitchen L-top 96\" × 60\"; kitchen 36\" × 25 1/2\"."]
    assert "other - bath" not in world.sent[0]["text"]
    ver = decided(world, "Slab 9")
    assert ver["mine"] == "shape" and [k["template"] for k in ver["links"]] == ["demo - kitchen"]
    assert world.program("Slab 9")["areas"] == ["areas/demo/kitchen.json"] and "programs" not in world.store.get("areas/other/bath.json")


def test_a_template_that_comes_in_after_the_program(sorting, tmp_path):
    world = sorting
    template(world, tmp_path / "t0", [VANITY], "someone - bath", mark=True)
    prog, lay = syn.write(str(tmp_path), syn.Job(name="Slab 10", slab=syn.scan(150, 90), pieces=[laid(L_TOP, at=(10.0, 10.0), sinks=[CLOSE_SINK])]),
                          sent="2026-03-02 09:41:07.000")
    for path in (prog, lay):                                                  # a file of the first-day batch
        world.upload(os.path.basename(path), open(path, "rb").read(), initial=True)
    program(world, tmp_path / "p2", "Slab 11", [syn.Piece(syn.rect(10, 10, 33, 21))], "2026-03-02 09:50:00.000")
    world.beat()
    assert world.sweep()["skipped"] == 2 and world.sent == []
    listed = world.store.get("state/skipped.json")["programs"]
    assert sorted(e["name"] for e in listed.values()) == ["Slab 10", "Slab 11"] and all(e["reason"] == NOT_MINE and e["tried"] == [] for e in listed.values())
    # a template is stored that has nothing to do with either: both are looked at, neither goes back
    world.tick(minutes=5)
    template(world, tmp_path / "t1", [dict(VANITY, pts=syn.rect(0, 0, 50, 22), boxes=[], sinks=[])], "someone else - bath", mark=True)
    assert world.sweep() == dict(ran=True, checked=0, skipped=0, failed=0, queued=0, sent=0, not_sent=0) and len(world.calls) == 0
    # the templater's email for the first one comes in late: it is the shop's now, and is handled as a new program
    world.tick(minutes=5)
    template(world, tmp_path / "t2", [L_TOP, RUN, END], "demo - kitchen", mark=True)
    out = world.sweep()
    assert (out["checked"], out["skipped"], out["queued"], out["sent"]) == (1, 0, 1, 1)
    assert world.sent[0]["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Slab 10"      # also from the first-day batch: it is posted
    ver = decided(world, "Slab 10")
    assert (ver["mine"], ver["skipped"], ver["late"], ver["initial"]) == ("shape", None, True, False) and world.program("Slab 10")["decisions"] == 2
    assert sorted(e["name"] for e in world.store.get("state/skipped.json")["programs"].values()) == ["Slab 11"]
    # no second message on the next sweep, nor when another template comes in
    world.beat()
    world.sweep()
    world.tick(minutes=5)
    template(world, tmp_path / "t3", [dict(VANITY, pts=syn.rect(0, 0, 44, 22), boxes=[], sinks=[])], "a third - bath", mark=True)
    world.sweep()
    assert len(world.sent) == 1 and world.program("Slab 10")["decisions"] == 2
    # after 30 days a skipped program is not looked at again
    world.tick(minutes=31 * 24 * 60)
    template(world, tmp_path / "t4", [dict(VANITY, pts=syn.rect(0, 0, 33, 21), boxes=[], sinks=[])], "late - bath", mark=True)
    assert world.sweep()["checked"] == 0 and world.store.get("state/skipped.json")["programs"] == {}


def test_a_program_named_with_the_customers_name_in_moraware_is_the_shops(sorting, tmp_path):
    """Task 63 (the shop, 2026-12-16: "[the CNC programmer] dropp [a job] to CNC folder but agents never worked on this one"): the
    templater wrote the customer as "jane r"; Moraware matched his email to "Jane Roesmith"; the CNC programmer's file
    name has that name. A file name with every word of it is the shop's, also when the program came before the template."""
    world = sorting
    nothing = [syn.Piece(syn.rect(10, 10, 40, 20))]          # fits no template: only the name can make it the shop's
    program(world, tmp_path / "p0", "Roesmith Jane bath", nothing, "2026-03-02 09:30:00.000")
    world.beat()
    assert world.sweep()["skipped"] == 1 and decided(world, "Roesmith Jane bath")["skipped"] == NOT_MINE
    os.makedirs(str(tmp_path / "t"))
    path = synthetic.shaped(str(tmp_path / "t"), [L_TOP, RUN, END], (), "jane r - kitchen")
    item = dict(name=os.path.basename(path), data=open(path, "rb").read(), result=tc.to_dict(tc.run(path)),
                crm=dict(status="match", name="Jane Roesmith", job_id=7))
    world.store.store_templates([item], dict(subject="Jane r - kitchen"), by="template-check " + tc.VERSION, route="check-json", mark=True)
    program(world, tmp_path / "p1", "3012 Jane Roesmith kitchen 2", nothing, "2026-03-02 09:41:07.000")
    program(world, tmp_path / "p2", "Jane Doe kitchen", nothing, "2026-03-02 09:45:00.000")
    world.beat()
    out = world.sweep()
    assert (out["checked"], out["skipped"]) == (2, 1)                            # the first again, by its name now, and the new one
    for stem in ("Roesmith Jane bath", "3012 Jane Roesmith kitchen 2"):
        ver = decided(world, stem)
        assert (ver["mine"], ver["named"], ver["skipped"]) == ("name", "Jane Roesmith", None), stem
    assert decided(world, "Jane Doe kitchen")["skipped"] == NOT_MINE
    assert status_of(world)[0]["3012 Jane Roesmith kitchen 2"] == "the shop's (by name)"


def test_a_program_alone_with_no_layout_is_skipped_until_its_layout_comes(sorting, tmp_path):
    world = sorting
    template(world, tmp_path / "t", [L_TOP, RUN, END], "demo - kitchen", mark=True)
    prog, lay = syn.write(str(tmp_path), syn.Job(name="Slab 12", slab=syn.scan(150, 90), pieces=[laid(RUN, at=(10.0, 10.0))]),
                          sent="2026-03-02 09:41:07.000")
    world.upload("Slab 12.mpf", open(prog, "rb").read())
    world.beat()
    assert world.sweep()["skipped"] == 1
    first = decided(world, "Slab 12")
    assert (first["skipped"], first["dxf"], first["result"]) == (NO_LAYOUT, None, None)
    world.tick(minutes=1)
    world.upload("Slab 12.dxf", open(lay, "rb").read())                       # its layout arrives: the new version is decided again
    world.beat()
    assert world.sweep()["checked"] == 1
    assert decided(world, "Slab 12")["mine"] == "shape" and len(world.program("Slab 12")["versions"]) == 2
    assert world.store.get("state/skipped.json")["programs"] == {}


def test_a_skipped_program_of_the_first_day_is_only_in_the_summarys_last_line(world, monkeypatch):
    monkeypatch.delenv("CNC_SCOPE")
    for k, (verdict, findings) in enumerate((("shape", [EDGE_1, SINK_W]), ("name", [SINK_W]), ("shape", []), ("skipped", []), ("skipped", []))):
        data = b"old program %d" % k
        world.verdicts[sha(data)] = verdict
        first_day(world, f"Old {k}", data, findings, layout=b"layout %d" % k)
    world.beat(initial_done=True)
    out = world.sweep()
    assert (out["checked"], out["skipped"]) == (3, 2)
    assert [m["kind"] for m in world.sent] == ["courier", "summary"]
    assert world.sent[1]["text"] == ("<b>CNC check (beta)</b> · the first day on SAW-PC\n3 programs of the last 30 days checked: 1 with a CRITICAL, "
                                     "1 with a WARNING and no CRITICAL, 1 with neither. None was posted one by one.\n"
                                     "2 programs of other jobs were skipped.")
    whose, s = status_of(world)
    assert sorted(whose.values()) == ["skipped (" + NOT_MINE + ")"] * 2 + ["the shop's (by name)"] + ["the shop's (by shape)"] * 2
    assert s["skipped_today"] == 2


def test_with_scope_all_an_unmarked_template_counts_and_nothing_is_skipped(world, tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    assert inbox.scope() == "all"
    template(world.known(), tmp_path / "t", [L_TOP, RUN, END], "demo - kitchen")                  # not marked
    program(world, tmp_path / "p1", "Slab 7", [laid(L_TOP, at=(10.0, 10.0), sinks=[CLOSE_SINK])], "2026-03-02 09:41:07.000")
    program(world, tmp_path / "p2", "Slab 8", [syn.Piece(syn.rect(10, 10, 33, 21))], "2026-03-02 09:50:00.000")
    world.beat()
    out = world.sweep()
    assert (out["checked"], out["skipped"]) == (2, 0) and world.store.get("state/skipped.json") is None
    ver = decided(world, "Slab 7")
    assert [k["template"] for k in ver["links"]] == ["demo - kitchen"] and (ver["mine"], ver["skipped"]) == (None, None)
    assert status_of(world)[0]["Slab 7"] == "checked (every program is: CNC_SCOPE=all)"
    monkeypatch.setenv("CNC_SCOPE", "anything else")
    assert inbox.scope() == "mine"


def test_the_people_are_named_as_the_deployment_names_them(monkeypatch):
    monkeypatch.setenv("TEMPLATER_NAME", "Chris")
    monkeypatch.setenv("SHOP_NAME", "Sam")
    assert inbox.why_skipped(True) == "no piece fits a template Chris sent Sam, and the file name names none of Sam's customers"
    assert inbox.why_skipped(False) == NO_LAYOUT
    assert inbox.whose(dict(mine="name")) == "Sam's (by name)" and inbox.whose(dict(failed=True)) == "not checked (the check failed)"


# ---------------------------------------------------------------------------------------------------------------------
# older files on request: the shop asks, the service hands the names out slowly, what arrives is checked quietly
# ---------------------------------------------------------------------------------------------------------------------
ISO = "%Y-%m-%dT%H:%M:%SZ"
OCT_1 = datetime(2025, 10, 1, 14, 0, 0, tzinfo=timezone.utc)


class Shelf:
    """The courier's folder and its ledger, as far as the service sees them: what is in the folder (name -> bytes and
    change time) and what the courier has sent. `beat` lists it all, as the courier does; `send` uploads names."""

    def __init__(self, world):
        self.w, self.files, self.sent, self.sizes = world, {}, {}, {}

    def put(self, name, data, mtime, size=None):
        self.files[name] = (data, mtime if isinstance(mtime, str) else mtime.strftime(ISO))
        if name.lower().endswith(".mpf"):            # a program's header says when it was sent: when it was saved
            self.w.sent_times[sha(data)] = self.files[name][1][:19].replace("T", " ")
        if size is not None:
            self.sizes[name] = size                  # a size the listing claims (a file too big to make up)
        return self

    def old(self, count, exts=(".mpf", ".dxf"), first=OCT_1, stem="Old"):
        """`count` programs, one saved a day from the first of October 2025: long before the courier's first day."""
        for k in range(count):
            for ext in exts:
                self.put(f"{stem} {k:02d}{ext}", f"{stem} {k} {ext}".encode(), first + timedelta(days=k))
        return self

    def rows(self):
        return [dict(name=n, size=self.sizes.get(n, len(d)), mtime=m, sha256=self.sent.get(n), sent=self.sent.get(n) == sha(d))
                for n, (d, m) in sorted(self.files.items())]

    def send(self, names, **kw):
        for n in names:
            d, m = self.files[n]
            assert self.w.upload(n, d, mtime=m, **kw).status_code == 200, n
            self.sent[n] = sha(d)

    def beat(self, **kw):
        kw.setdefault("initial_done", True)
        r = self.w.beat(files=self.rows(), **kw)
        assert r.status_code == 200, r.text
        return r.json()["resend"]


def request_of(world, pc=PC, part=""):
    rec = world.store.get(f"{part}courier/{js.slug(pc)}.json")
    rid = rec.get("request") or (rec.get("asked") or [None])[0]
    return world.store.get(inbox.request_path(part, js.slug(pc), rid)) if rid else None


def states(world):
    out = {}
    for name, f in request_of(world)["files"].items():
        out.setdefault(f["state"], []).append(name)
    return {k: sorted(v) for k, v in out.items()}


def ask(world, first="2025-10-01", last="2025-12-31", **kw):
    plan = inbox.plan_request(world.store, "", None, first, last, **kw)
    assert plan["problem"] is None, plan["problem"]
    return inbox.open_request(world.store, "", plan, "a test")


def test_asked_for_names_go_out_thirty_a_minute_after_the_lost_files_and_never_before_the_first_day_is_through(world):
    shelf = Shelf(world.known()).old(40)                                     # 80 files of 40 programs
    shelf.put("Lost.mpf", b"lost", "2026-03-01T14:00:00Z").sent["Lost.mpf"] = sha(b"lost")       # the store lost this one
    assert shelf.beat() == ["Lost.mpf"]
    req = ask(world)
    assert len(req["files"]) == 80 and world.store.get("courier/saw-pc.json")["request"] == req["id"]
    # a courier that is still sending its first-day files gets no asked-for name yet
    world.tick(minutes=1)
    assert shelf.beat(initial_done=False) == ["Lost.mpf"]
    assert request_of(world)["held"] == "the courier's first-day files are not through yet"
    # then: the lost file first, and the oldest 15 programs, each with both its files
    world.tick(minutes=1)
    first = shelf.beat()
    assert first[0] == "Lost.mpf" and first[1:] == [f"Old {k:02d}{ext}" for k in range(15) for ext in (".dxf", ".mpf")]
    assert request_of(world)["held"] is None
    # the next heartbeat comes too soon (the courier says "quiet" right after a batch): nothing more is handed out
    shelf.send(first)
    world.tick(seconds=20)
    assert shelf.beat() == [] and len(states(world)["arrived"]) == 30
    assert world.sweep()["checked"] == 16 and world.sent == []                # 15 of them and the lost one: not a word in the chat
    world.tick(seconds=40)
    second = shelf.beat()
    assert second == [f"Old {k:02d}{ext}" for k in range(15, 30) for ext in (".dxf", ".mpf")]
    # a courier still busy with them is given nothing on top: never more than 30 on their way
    world.tick(minutes=1)
    shelf.send(second[:10])
    assert shelf.beat(settled=False) == [f"Old {k:02d}{ext}" for k in range(30, 35) for ext in (".dxf", ".mpf")]
    shelf.send(second[10:] + [f"Old {k:02d}{ext}" for k in range(30, 35) for ext in (".dxf", ".mpf")])
    world.tick(minutes=1)
    last = shelf.beat()
    assert last == [f"Old {k:02d}{ext}" for k in range(35, 40) for ext in (".dxf", ".mpf")]
    shelf.send(last)
    world.tick(seconds=30)
    assert shelf.beat() == []
    req = request_of(world)
    assert req["closed"] == world.store.now() and req["how"] == "done" and states(world) == {"arrived": sorted(req["files"])}
    assert world.store.get("courier/saw-pc.json")["request"] is None
    events = [json.loads(ln)["what"] for ln in world.store.b.read("events/2026-03-02.jsonl")[0].decode().splitlines()]
    assert events.count("older files handed out") == 4 and events.count("older files asked for") == 1


def test_a_request_leaves_room_under_the_days_limit_of_uploads(world, monkeypatch):
    shelf = Shelf(world.known()).old(10)
    shelf.beat()
    ask(world)
    monkeypatch.setattr(inbox, "MAX_UPLOADS_A_DAY", 14)
    monkeypatch.setattr(inbox, "DAY_RESERVE", 4)                             # 10 uploads a day are the request's at most
    world.tick(minutes=1)
    first = shelf.beat()
    assert len(first) == 10
    shelf.send(first)
    world.tick(minutes=1)
    assert shelf.beat() == [] and request_of(world)["held"] == "the day's limit of uploads is near: it goes on tomorrow"
    world.tick(minutes=24 * 60)
    assert len(shelf.beat()) == 10                                           # the next day


def test_a_changed_or_vanished_file_is_dropped_and_three_misses_give_a_name_up(world):
    shelf = Shelf(world.known())
    for name in ("Arrives", "Vanishes", "Changes", "Never comes"):
        shelf.put(name + ".mpf", name.encode(), OCT_1)
    shelf.beat()
    ask(world)
    del shelf.files["Vanishes.mpf"]                                          # deleted or renamed on the saw's PC
    world.findings[sha(b"saved again")] = [SINK_W]
    shelf.put("Changes.mpf", b"saved again", world.store.now())              # saved again: a new file, the day's own work
    world.tick(minutes=1)
    assert shelf.beat(settled=False) == ["Arrives.mpf", "Never comes.mpf"]
    assert states(world) == {"dropped": ["Changes.mpf", "Vanishes.mpf"], "waiting": ["Arrives.mpf", "Never comes.mpf"]}
    assert {n: f.get("why") for n, f in request_of(world)["files"].items() if f["state"] == "dropped"} == {"Changes.mpf": "changed", "Vanishes.mpf": "gone"}
    shelf.send(["Arrives.mpf", "Changes.mpf"])
    world.tick(seconds=20)
    assert shelf.beat() == []                                                # quiet, and one name did not come: the first miss
    world.sweep()
    assert [m["text"].splitlines()[0] for m in world.sent] == ["<b>CNC check (beta)</b> · Changes"]      # the changed one, as any new program
    world.tick(minutes=1)
    assert shelf.beat(settled=False) == ["Never comes.mpf"]                  # handed out a second time
    # while the courier is busy a name counts as on its way for ten minutes
    world.tick(minutes=5)
    assert shelf.beat(settled=False) == [] and request_of(world)["files"]["Never comes.mpf"]["handed"] == 2
    world.tick(minutes=5)
    assert shelf.beat(settled=False) == ["Never comes.mpf"]                  # the second miss, and the third time out
    world.tick(minutes=1)
    assert shelf.beat() == []                                                # the third miss: given up
    req = request_of(world)
    assert states(world) == {"arrived": ["Arrives.mpf"], "dropped": ["Changes.mpf", "Vanishes.mpf"], "gave up": ["Never comes.mpf"]}
    assert req["closed"] and req["how"] == "done"
    world.sweep()
    assert world.sent[-1]["kind"] == "summary" and world.sent[-1]["text"] == (
        "<b>CNC check (beta)</b> · older files from SAW-PC\n1 file changed 2025-10-01 to 2025-12-31 received. 1 program checked: "
        "0 with a CRITICAL, 0 with a WARNING and no CRITICAL, 1 with neither.\n1 file changed meanwhile and came the usual way.\n"
        "2 files could not be sent: Never comes.mpf, Vanishes.mpf")
    world.sweep()
    assert len(world.sent) == 2                                              # once


def test_what_was_asked_for_is_checked_quietly_and_summed_up_in_one_message(world, monkeypatch):
    monkeypatch.delenv("CNC_SCOPE")                                          # the shop's jobs only, as it runs
    shelf = Shelf(world.known()).old(6, exts=(".mpf", ".dxf", ".asd"))
    verdicts = (("shape", [EDGE_1, SINK_W]), ("name", [SINK_W]), ("shape", []), ("skipped", []), ("skipped", []), ("shape", [EDGE_1]))
    for k, (verdict, findings) in enumerate(verdicts):
        data = shelf.files[f"Old {k:02d}.mpf"][0]
        world.findings[sha(data)], world.verdicts[sha(data)] = findings, verdict
    world.crash.add(sha(shelf.files["Old 05.mpf"][0]))                       # one of them cannot be checked
    shelf.beat()
    req = ask(world, last="2025-10-31")
    world.tick(minutes=1)
    names = shelf.beat()
    assert len(names) == 18
    shelf.send(names)
    rows = world.program("Old 00")["files"]
    assert all(rows[ext][-1]["asked"] == req["id"] and rows[ext][-1]["initial"] is False for ext in (".mpf", ".dxf", ".asd"))
    world.tick(seconds=30)
    shelf.beat()
    assert request_of(world)["closed"]                                       # every file is there
    for _ in range(3):                                                       # the failing check is tried three times
        world.sweep()
    assert [m["kind"] for m in world.sent] == ["summary"]
    assert world.sent[0]["text"] == (
        "<b>CNC check (beta)</b> · older files from SAW-PC\n18 files changed 2025-10-01 to 2025-10-31 received. 3 programs checked: "
        "1 with a CRITICAL, 1 with a WARNING and no CRITICAL, 1 with neither. 1 could not be checked.\n2 programs of other jobs were skipped.")
    assert tags(world.sent[0]["text"]) == {"<b>", "</b>"} and world.sent[0]["pictures"] == [] and world.sent[0]["report"] is None
    ver = decided(world, "Old 00")
    assert ver["asked"] == req["id"] and ver["initial"] is False and ver["counts"]["CRITICAL"] == 1 and ver["message"] is None
    req = request_of(world)
    assert req["summary"] and sorted(r["skipped"] for r in req["results"].values()) == [False] * 4 + [True] * 2
    # the status shows the request, also when it is through
    whose, s = status_of(world)
    state = s["couriers"][0]["request"]
    assert {k: state[k] for k in ("files", "arrived", "waiting", "handed", "dropped", "gave_up", "programs", "how", "first", "last")} == dict(
        files=18, arrived=18, waiting=0, handed=0, dropped=0, gave_up=0, programs=6, how="done", first="2025-10-01", last="2025-10-31")
    assert whose["Old 00"] == "the shop's (by shape)" and whose["Old 03"] == "skipped (" + NOT_MINE + ")"
    # one of them saved again today is the day's own work: no message was ever sent about it, so its mistake is posted in full
    world.tick(minutes=5)
    shelf.put("Old 01.mpf", b"old 1, saved again", world.store.now())
    world.findings[sha(b"old 1, saved again")], world.verdicts[sha(b"old 1, saved again")] = [SINK_W], "name"
    shelf.send(["Old 01.mpf"])
    shelf.beat()
    world.sweep()
    assert world.sent[-1]["kind"] == "program" and world.sent[-1]["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Old 01"
    assert "asked" not in decided(world, "Old 01") and len(world.sent) == 2


def test_what_the_record_holds_is_not_asked_for_and_a_dry_run_writes_nothing(world):
    shelf = Shelf(world.known())
    for ext in (".mpf", ".dxf", ".asd"):
        shelf.put("Held" + ext, b"held " + ext.encode(), OCT_1)
    shelf.send(sorted(shelf.files), initial=True)                            # these came on the courier's first day
    shelf.put("Half.mpf", b"half", OCT_1 + timedelta(days=1)).put("Half.dxf", b"its layout", OCT_1 + timedelta(days=1))
    shelf.send(["Half.mpf"])
    del shelf.sent["Half.mpf"]                                               # ... and the courier's own list was lost since
    shelf.put("Wanted.mpf", b"wanted", OCT_1 + timedelta(days=2)).put("Wanted.dxf", b"layout", OCT_1 + timedelta(days=40))
    shelf.put("Today.mpf", b"today", MONDAY_10 + timedelta(minutes=1))       # saved since the courier is there: it sends that itself
    shelf.put("Empty.mpf", b"", OCT_1 + timedelta(days=3)).put("Huge.asd", b"x", OCT_1 + timedelta(days=3), size=inbox.MAX_FILE_BYTES + 1)
    shelf.put("Elsewhere.mpf", b"elsewhere", "2025-07-01T14:00:00Z")         # outside the range
    world.tick(minutes=2)
    shelf.beat()
    before = world.store.b.names("")
    plan = inbox.plan_request(world.store, "", None, "2025-10-01", "2025-10-31")
    # a program with one file in the range is asked for whole: its layout was saved in November
    assert [f["name"] for f in plan["files"]] == ["Half.dxf", "Wanted.mpf", "Wanted.dxf"]
    assert (plan["programs"], plan["bytes"], plan["oldest"], plan["newest"]) == (2, 22, "2025-10-02T14:00:00Z", "2025-11-10T14:00:00Z")
    assert (plan["held"], plan["later"], plan["cannot"], plan["problem"]) == (4, 0, ["Empty.mpf", "Huge.asd"], None)
    assert world.store.b.names("") == before and world.store.get("courier/saw-pc.json")["request"] is None       # nothing was written
    # up to today: what was saved since the courier's first heartbeat is left to the courier
    assert inbox.plan_request(world.store, "", PC, "2025-10-01")["later"] == 1
    # a word of the name
    assert [f["name"] for f in inbox.plan_request(world.store, "", None, "2025-10-01", "2025-10-31", "WANT")["files"]] == ["Wanted.mpf", "Wanted.dxf"]
    assert inbox.plan_request(world.store, "", None, "2025-01-01", "2025-01-31")["problem"].startswith("there is nothing to ask for")
    # what cannot be asked
    for bad in (dict(first="yesterday"), dict(first="2025-10-02", last="2025-10-01"), dict(first="2025-10-01", pc="OTHER-PC")):
        with pytest.raises(inbox.Refused):
            inbox.plan_request(world.store, "", bad.pop("pc", None), bad["first"], bad.get("last"))
    with pytest.raises(inbox.Refused):
        inbox.plan_request(world.store, "test/", None, "2025-10-01")                                              # no courier there


def test_one_request_at_a_time_and_cancel_closes_it(world, monkeypatch):
    shelf = Shelf(world.known()).old(3)
    shelf.beat(initial_done=False)
    early = inbox.plan_request(world.store, "", None, "2025-10-01", "2025-10-31")
    assert early["problem"] == "the courier is still sending its first-day files: ask again when they are through"
    with pytest.raises(inbox.Refused) as refused:
        inbox.open_request(world.store, "", early, "a test")
    assert refused.value.status == 409 and world.store.b.names("requests/") == []
    world.tick(minutes=1)
    shelf.beat()
    monkeypatch.setattr(inbox, "MAX_ASKED", 5)
    assert inbox.plan_request(world.store, "", None, "2025-10-01", "2025-10-31")["problem"] == (
        "6 files are more than the 5 one request may hold: ask for a shorter range")
    monkeypatch.setattr(inbox, "MAX_ASKED", 2000)
    one, two = (inbox.plan_request(world.store, "", None, "2025-10-01", "2025-10-31") for _ in range(2))
    first = inbox.open_request(world.store, "", one, "a test")
    with pytest.raises(inbox.Refused):                                       # planned before the other was opened
        inbox.open_request(world.store, "", two, "a test")
    assert world.store.get("courier/saw-pc.json")["request"] == first["id"]
    assert sorted(r.get("how") or "open" for r in map(world.store.get, world.store.b.names("requests/"))) == ["not opened", "open"]
    assert inbox.plan_request(world.store, "", None, "2025-10-01", "2025-10-31")["problem"].startswith("a request for this courier is open already")
    # cancel: the names that were not handed out yet are never handed out; what is on its way still arrives, quietly
    world.tick(minutes=1)
    monkeypatch.setattr(inbox, "HAND_OUT", 2)
    names = shelf.beat()
    assert names == ["Old 00.dxf", "Old 00.mpf"]
    done = inbox.cancel_request(world.store, "", None, "a test")
    assert done["how"] == "cancelled" and done["closed"] and inbox.cancel_request(world.store, "", None, "a test") is None
    assert states(world) == {"cancelled": sorted(done["files"])} and world.store.get("courier/saw-pc.json")["request"] is None
    world.findings[sha(shelf.files["Old 00.mpf"][0])] = [EDGE_1]
    shelf.send(names)
    world.tick(minutes=1)
    assert shelf.beat() == []
    world.sweep()
    assert world.sent == [] and decided(world, "Old 00")["asked"] == first["id"]     # checked, no message; nothing had arrived: no summary
    # and the next request can be opened: it asks for what is still missing
    again = ask(world, last="2025-10-31")
    assert sorted(again["files"]) == ["Old 01.dxf", "Old 01.mpf", "Old 02.dxf", "Old 02.mpf"]
    assert world.store.get("courier/saw-pc.json")["asked"] == [again["id"], first["id"]]


def test_the_files_come_home_under_their_own_names(world, tmp_path, monkeypatch):
    from service import named
    monkeypatch.delenv("CNC_SCOPE")
    shelf = Shelf(world.known()).old(3, exts=(".mpf", ".dxf", ".asd"))
    for k, verdict in enumerate(("shape", "skipped", "shape")):
        data = shelf.files[f"Old {k:02d}.mpf"][0]
        world.findings[sha(data)], world.verdicts[sha(data)] = [SINK_W] if k == 0 else [], verdict
    shelf.put("Layout only.dxf", b"no program", OCT_1)
    shelf.beat()
    ask(world)
    world.tick(minutes=1)
    shelf.send(shelf.beat())
    world.tick(seconds=30)
    shelf.beat()
    world.sweep()
    record = tmp_path / "record"                                             # a copy of the job record in a folder: here the record itself
    out = named.lay_out(record)
    home = record / "named" / "saw-pc"
    assert (out["programs"], out["files"], out["written"], out["missing"], out["failed"], out["checked"], out["pcs"]) == (4, 10, 14, 0, 0, 2, ["saw-pc"])
    for name, (data, _) in shelf.files.items():                              # every file, those of the other jobs too
        assert (home / os.path.splitext(name)[0] / name).read_bytes() == data
    assert (home / "Old 00" / "CNC report.txt").read_text(encoding="utf-8").startswith("CNC check v0.2\nProgram: Old 00")
    assert (home / "Old 00" / "CNC check.png").read_bytes() == PNG and not (home / "Old 01" / "CNC report.txt").exists()
    rows = [ln.split("\t") for ln in (home / "_programs.tsv").read_text(encoding="utf-8").splitlines()]
    assert rows[0] == list(named.HEAD) and [r[1] for r in rows[1:]] == ["Layout only", "Old 00", "Old 01", "Old 02"]
    assert rows[1][2:4] == ["dxf", "no program: not checked"]
    assert rows[2] == ["2025-10-01T14:00:00Z", "Old 00", "mpf dxf asd", "the shop's (by shape)", "0", "1", "0", "asked for"]
    assert rows[3][3] == "skipped (" + NOT_MINE + ")" and rows[3][7] == "asked for"
    # again: nothing is written a second time, and nothing is ever deleted
    (home / "Old 00" / "a note of mine.txt").write_text("kept")
    assert named.lay_out(record)["written"] == 0 and (home / "Old 00" / "a note of mine.txt").exists()
    # a name from another PC is one plain name here, and never a device's
    assert [named.plain(x) for x in ("Job A", "..\\..\\Job B", "CON", "nul.one", "", None)] == ["Job A", "Job B", "_CON", "_nul.one", None, None]


def test_a_fault_in_a_request_costs_the_days_own_work_nothing(world, monkeypatch, caplog):
    shelf = Shelf(world.known()).old(2)
    shelf.put("Lost.mpf", b"lost", "2026-03-01T14:00:00Z").sent["Lost.mpf"] = sha(b"lost")
    shelf.beat()
    req = ask(world)

    def broken(*args, **kw):
        raise KeyError("made up")
    real = {name: getattr(inbox, name) for name in ("_hand_out", "_asked", "_asked_result", "_request_summary")}
    for name in real:
        monkeypatch.setattr(inbox, name, broken)
    world.tick(minutes=1)
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        assert shelf.beat() == ["Lost.mpf"]                                  # the heartbeat is answered, the lost file is still asked for
        world.findings[sha(b"today")] = [EDGE_1]
        assert world.upload("Today.mpf", b"today").status_code == 200       # an upload is taken
        world.beat()
        world.store.update("courier/saw-pc.json", lambda old: dict(old, summaries_due=[req["id"]]))
        assert world.sweep()["checked"] == 1                                 # the sweep checks, and the message goes out
    assert [m["text"].splitlines()[0] for m in world.sent] == ["<b>CNC check (beta)</b> · Today"]
    assert world.client.get("/cnc/status", headers={"X-Api-Key": KEY}).status_code == 200
    said = [r.getMessage() for r in caplog.records if "request" in r.getMessage()]
    assert any("left alone (KeyError)" in line for line in said) and any("summary" in line and "KeyError" in line for line in said)
    assert not any("Lost" in line or "Today" in line or "made up" in line for line in said)      # no name and no content in the log
    # with the fault gone the request goes on where it was
    for name, fn in real.items():
        monkeypatch.setattr(inbox, name, fn)
    world.tick(minutes=1)
    assert shelf.beat()[1:] == ["Old 00.dxf", "Old 00.mpf", "Old 01.dxf", "Old 01.mpf"]


# ---------------------------------------------------------------------------------------------------------------------
# Task 43 (2026-12-15): a CRITICAL is never quiet; every checked program of the shop's gets a message
# ---------------------------------------------------------------------------------------------------------------------
C1_B = dict(F("CRITICAL", "Step 19: the blade's slot on the top face cuts into piece B (92 7/8\" × 45 3/16\"): 1 3/4\" of it, past the end of "
              "the cut.", rule="C1", topic="Blade slot", piece="B", step=19),
            advice="Step 19 runs to (129.91, 28.06); the slot reaches 4 5/16\" past it, 1 3/4\" into piece B. Stop the blade 4 1/2\" before B "
                   "and finish with the waterjet.")


def orchestrated(world):
    """The orchestrator's record of each message (what=orchestrator in the job record's events): {message id: ai}."""
    out = {}
    for name in world.store.b.names("events/"):
        for ln in world.store.b.read(name)[0].decode().splitlines():
            e = json.loads(ln)
            if e.get("what") == "orchestrator" and e.get("message"):
                out[e["message"]] = e.get("ai")
    return out


def test_a_critical_of_the_first_day_saved_in_the_last_14_days_is_posted_on_its_own_marked_late(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")                                           # as it runs: every checked program of the shop's ...
    monkeypatch.delenv("CNC_SCOPE")                                          # ... and only the shop's jobs
    batch = (("Recent kitchen", 2, "shape", [C1_B, SINK_W]),                 # a CRITICAL saved 2 days ago: its own message
             ("Older kitchen", 30, "shape", [EDGE_1]),                       # saved 30 days ago: the summary only
             ("Warned vanity", 2, "name", [SINK_W]),                         # a WARNING only: the summary only
             ("Clean vanity", 2, "shape", []),                               # clean: the summary only
             ("Other job", 2, "skipped", [EDGE_1]))                          # another manager's job: nothing
    for k, (name, days, verdict, findings) in enumerate(batch):
        world.verdicts[sha(b"program %d" % k)] = verdict
        first_day(world, name, b"program %d" % k, findings, days=days, layout=b"layout %d" % k)
    world.beat(initial_done=True)
    world.sweep()
    assert [m["kind"] for m in world.sent] == ["courier", "program", "summary"]
    late = world.sent[1]
    assert late["text"].splitlines() == [
        "<b>CNC check (beta)</b> · Recent kitchen · came late",
        "<b>Saved Feb 28, 10:00 am, before the checker was watching: check it before it is cut.</b>",
        "1 CRITICAL and 1 WARNING in the cuts. Cuts 2 pieces.",
        "Sent 02-28 10:00 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"",
        "✗ <b>F1 Blade slot</b> · " + C1_B["advice"],                        # the cut and where the blade should stop
        "! <b>F2 Sink</b> · " + SINK_W["title"],
        inbox.C1_TODO,
        inbox.CLOSING]
    assert len(late["pictures"]) == 1 and late["report"]["name"] == "Recent kitchen - CNC report.txt"
    assert orchestrated(world)[late["id"]] == "no key"                       # the orchestrator's turn, as for any CRITICAL (off here)
    assert world.sent[2]["text"] == (
        "<b>CNC check (beta)</b> · the first day on SAW-PC\n4 programs of the last 30 days checked: 2 with a CRITICAL, 1 with a WARNING "
        "and no CRITICAL, 1 with neither. 1 with a CRITICAL, saved in the last 14 days, was posted on its own; none of the others.\n"
        "1 program of other jobs was skipped.")
    rec = world.program("Recent kitchen")
    assert rec["posted"]["late"] is True and rec["versions"][rec["decided"]]["posted_late"] is True
    assert world.program("Older kitchen")["posted"] is None and world.program("Other job")["posted"] is None
    # saved again later, unchanged: a message all the same, against the late one
    saved(world, b"program 0", [C1_B, SINK_W], name="Recent kitchen", layout=b"layout 0, saved again")
    assert world.sent[-1]["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Recent kitchen · saved again, nothing changed"
    assert world.sent[-1]["text"].splitlines()[-2] == inbox.C1_TODO


def test_a_first_day_critical_with_no_time_to_go_by_is_posted_too(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    world.findings[sha(b"undated")] = [EDGE_1]
    world.sent_times[sha(b"undated")] = "no time"
    world.upload("Undated.mpf", b"undated", initial=True, headers={"X-File-Mtime": None})
    world.beat(initial_done=True)
    world.sweep()
    assert [m["kind"] for m in world.sent] == ["courier", "program", "summary"]
    assert world.sent[1]["text"].splitlines()[:2] == ["<b>CNC check (beta)</b> · Undated · came late",
                                                      "<b>Saved before the checker was watching: check it before it is cut.</b>"]


def test_an_asked_for_critical_saved_in_the_last_14_days_is_posted_late_and_an_old_one_stays_in_the_summary(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    shelf = Shelf(world.known()).old(1)                                      # Old 00: saved in October 2025
    three_days = world.now - timedelta(days=3)
    shelf.put("Recent 00.mpf", b"recent program", three_days).put("Recent 00.dxf", b"recent layout", three_days)
    world.findings[sha(shelf.files["Old 00.mpf"][0])] = [EDGE_1]
    world.findings[sha(b"recent program")] = [EDGE_1, SINK_W]
    shelf.beat()
    ask(world, first="2025-10-01", last="2026-03-02")
    world.tick(minutes=1)
    shelf.send(shelf.beat())
    world.tick(seconds=30)
    shelf.beat()
    world.sweep()
    assert [(m["kind"], m["text"].splitlines()[0]) for m in world.sent] == [
        ("program", "<b>CNC check (beta)</b> · Recent 00 · came late"), ("summary", "<b>CNC check (beta)</b> · older files from SAW-PC")]
    assert world.sent[0]["text"].splitlines()[1] == "<b>Saved Feb 27, 3:00 pm, before the checker was watching: check it before it is cut.</b>"
    assert world.sent[1]["text"].endswith("2 programs checked: 2 with a CRITICAL, 0 with a WARNING and no CRITICAL, 0 with neither. "
                                          "1 with a CRITICAL, saved in the last 14 days, was posted on its own; none of the others.")
    assert decided(world, "Old 00")["message"] is None and decided(world, "Recent 00")["posted_late"] is True


def test_a_clean_new_program_of_the_shops_gets_one_message_with_its_sheet_and_report(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    monkeypatch.delenv("CNC_SCOPE")
    world.known()
    world.verdicts[sha(b"clean")] = "shape"
    saved(world, b"clean", [NOTE_N], name="Demo vanity")
    (msg,) = world.sent
    assert msg["text"].splitlines()[:2] == ["<b>CNC check (beta)</b> · Demo vanity", "No problems in the cuts. Cuts 2 pieces."]   # Task 58
    assert [p["name"] for p in msg["pictures"]] == ["Demo vanity - CNC check.png"] and msg["report"]["name"] == "Demo vanity - CNC report.txt"
    assert orchestrated(world)[msg["id"]] == "plain"                         # no AI for a clean one
    # another manager's job: nothing, clean or not
    world.verdicts[sha(b"theirs")] = "skipped"
    saved(world, b"theirs", [EDGE_1], name="Their kitchen")
    assert len(world.sent) == 1


def test_the_c1_line_says_where_to_stop_and_the_message_ends_with_what_to_do():
    rows = [inbox._row(C1_B), inbox._row(SINK_W)]
    text = inbox.program_text("Demo kitchen", answer("Demo kitchen", [C1_B, SINK_W]), ("problems", rows), rows)
    assert ("✗ <b>Blade slot</b> · " + C1_B["advice"]) in text.splitlines() and text.splitlines()[-2:] == [inbox.C1_TODO, inbox.CLOSING]
    # fixed: the report's own sentence, and nothing to do
    again = ("again", [rows[1]], [rows[0]], [rows[1]], [])
    text = inbox.program_text("Demo kitchen", answer("Demo kitchen", [SINK_W]), again, [rows[1]])
    assert "✓ <b>Blade slot</b> · " + C1_B["title"] in text and inbox.C1_TODO not in text
    # no C1: no such line
    text = inbox.program_text("Demo kitchen", answer("Demo kitchen", [SINK_W]), ("problems", [rows[1]]), [rows[1]])
    assert inbox.C1_TODO not in text


def test_the_one_off_posts_each_quiet_critical_saved_since_the_day_once_marked_late(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    monkeypatch.delenv("CNC_SCOPE")
    monkeypatch.setattr(inbox, "LATE_DAYS", -1)                              # as before the rule: the first day kept quiet
    batch = (("Since kitchen", 5, "shape", [C1_B]), ("Before kitchen", 20, "shape", [EDGE_1]), ("Warned since", 5, "name", [SINK_W]),
             ("Other since", 5, "skipped", [EDGE_1]))
    for k, (name, days, verdict, findings) in enumerate(batch):
        world.verdicts[sha(b"quiet %d" % k)] = verdict
        first_day(world, name, b"quiet %d" % k, findings, days=days, layout=b"layout %d" % k)
    world.beat(initial_done=True)
    world.sweep()
    assert [m["kind"] for m in world.sent] == ["courier", "summary"]
    monkeypatch.setattr(inbox, "LATE_DAYS", 14)
    assert [r["name"] for r in inbox.late_candidates(world.store, "", "2026-02-20")] == ["Since kitchen"]
    assert [r["name"] for r in inbox.late_candidates(world.store, "", "2026-02-01")] == ["Before kitchen", "Since kitchen"]
    # the shop asks from its own PC; the next sweep (or the service's start) posts them, once
    assert inbox.late_pending(world.store) is False
    world.store.put_new(inbox.LATE_REQUEST, dict(schema=1, id="20260302-t43", since="2026-02-20", by="a test", asked=world.store.now()))
    assert inbox.late_pending(world.store) is True
    world.sweep()
    late = world.sent[2]
    assert late["id"].endswith("-late") and late["text"].splitlines()[:2] == [
        "<b>CNC check (beta)</b> · Since kitchen · came late",
        "<b>Saved Feb 25, 10:00 am, before the checker was watching: check it before it is cut.</b>"]
    assert inbox.C1_TODO in late["text"] and len(late["pictures"]) == 1 and late["report"]
    req = world.store.get(inbox.LATE_REQUEST)
    assert req["done"] and [p["program"] for p in req["posted"]] == ["Since kitchen"] and inbox.late_pending(world.store) is False
    rec = world.program("Since kitchen")
    assert rec["posted"]["late"] is True and rec["posted"]["message"] == late["id"]
    world.sweep()
    assert len(world.sent) == 3                                              # once
    assert inbox.late_candidates(world.store, "", "2026-02-20") == []


def test_the_service_runs_an_open_one_off_when_it_starts(world):
    svc._warm_store()
    assert world.kicks == []
    world.store.put_new(inbox.LATE_REQUEST, dict(schema=1, id="t", since="2026-02-20", by="a test", asked=world.store.now()))
    svc._warm_store()
    assert world.kicks == [False]


def test_programs_asked_to_be_posted_again_are_checked_again_and_posted_as_new_ones_once(world, monkeypatch):
    """Task 59 (`job_store.py repost` in the shop's own repo): the programs named are checked again by the service as
    it is now and posted as new messages, not as "saved again"; once. Task 77: as tests, and nothing of the program's own
    record changes (test_test_messages.py)."""
    monkeypatch.delenv("CNC_POST")
    saved(world.known(), b"v1", [EDGE_1, SINK_W])
    saved(world, b"w1", [SINK_W], name="Demo vanity")
    assert len(world.sent) == 2 and len(world.calls) == 2
    pk = f"saw-pc/{inbox.program_key('Demo kitchen')}"
    world.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r-59", programs=[pk, "saw-pc/no-such-program"], names=["Demo kitchen"],
                                                   by="a test", asked=world.store.now()))
    assert inbox.late_pending(world.store) is True
    world.findings[sha(b"v1")] = [EDGE_1]                                    # the checker as it is now: one problem fewer
    world.sweep()
    assert len(world.calls) == 3 and len(world.sent) == 3                    # checked again, and posted
    again = world.sent[2]["text"].splitlines()
    assert again[:2] == ["[TEST] <b>CNC check (beta)</b> · Demo kitchen", "1 CRITICAL in the cuts. Cuts 2 pieces."]
    assert "saved again" not in world.sent[2]["text"]
    req = world.store.get(inbox.REPOST_REQUEST)
    assert req["done"] and inbox.late_pending(world.store) is False
    assert req["posted"] == [dict(program=pk, name="Demo kitchen", version=world.program("Demo kitchen")["decided"], message=world.sent[2]["id"]),
                             dict(program="saw-pc/no-such-program", problem="it is not in the job record")]
    assert world.program("Demo kitchen")["posted"]["message"] == world.sent[0]["id"]      # what the next save is compared with
    world.sweep()
    assert len(world.sent) == 3 and len(world.calls) == 3                    # once


# ---------------------------------------------------------------------------------------------------------------------
# the pictures for the chat (Tasks 44 and 79): the whole slab first, then the close-ups, then the files
# ---------------------------------------------------------------------------------------------------------------------
SLAB_PNG, F1_PNG = b"\x89PNG\r\n\x1a\n the slab, made up", b"\x89PNG\r\n\x1a\n a close-up, made up"


def placed(f, at=(20.0, 0.5)):
    return dict(f, at=list(at))


def two_photos(data, ask):
    return dict(slab=SLAB_PNG, photos=[dict(id="F1", caption="F1 · Slab edge: " + EDGE_1["title"], png=F1_PNG)], failed=[])


def test_a_program_message_carries_the_slabs_photo_then_its_close_ups_then_its_files(world):
    """Task 79 (the shop: "first I want to see general pics of the whole area (kitchen, etc) and then zoomed in"): the slab's photo in a field of
    its own, so a workflow that does not know it posts what it posted before."""
    world.photos_back = two_photos
    saved(world.known(), b"v1", [placed(EDGE_1), SINK_W])
    (msg,) = world.sent
    assert msg["slab"] == dict(name="Demo kitchen - the slab.png", caption="CNC check · Demo kitchen: the whole slab",
                               content_base64=base64.b64encode(SLAB_PNG).decode("ascii"))
    (shot,) = msg["photos"]
    assert shot["name"] == "Demo kitchen - F1.png" and base64.b64decode(shot["content_base64"]) == F1_PNG
    assert shot["caption"] == "F1 · Slab edge: " + EDGE_1["title"]
    assert [p["name"] for p in msg["pictures"]] == ["Demo kitchen - CNC check.png"] and msg["report"]["name"] == "Demo kitchen - CNC report.txt"
    (out,) = [m for m in world.messages() if m["kind"] == "program"]
    assert [f["kind"] for f in out["files"]] == ["slab", "photo", "picture", "report"]
    (ask,) = world.asked_photos                      # the close-ups of the problems with a place: EDGE_1 has one, SINK_W none
    assert ask == dict(name="Demo kitchen", slab=True, show=["F1"], more=1)


def test_a_tests_slab_photo_says_that_it_is_a_test(world):
    """It is the first thing in the chat, so [TEST] stands on it too, not only on the text (Task 77)."""
    world.photos_back = two_photos
    world.findings[sha(b"v1")] = [placed(EDGE_1)]
    world.upload("Demo kitchen.mpf", b"v1", test=True)
    world.upload("Demo kitchen.dxf", b"layout", test=True)
    world.beat(test=True)
    world.sweep()
    (msg,) = [m for m in world.sent if m["kind"] == "program"]
    assert msg["test"] and msg["text"].startswith("[TEST] ") and msg["slab"]["caption"] == "[TEST] CNC check · Demo kitchen: the whole slab"


def test_ten_close_ups_at_most_critical_first_and_the_rest_is_counted():
    """Task 59 (the shop: "all warnings separate pics"): every CRITICAL and WARNING, ten at most."""
    rows = [inbox._row(placed(dict(F("CRITICAL" if k in (5, 9) else "WARNING", f"Problem {k}.", step=k), id=f"F{k}"), (k, 1.0)))
            for k in range(1, 13)]
    ask = inbox.photo_ask("Demo kitchen", ("problems", rows[:9]))
    assert ask["show"] == ["F5", "F9", "F1", "F2", "F3", "F4", "F6", "F7", "F8"] and ask["more"] == 0
    ask = inbox.photo_ask("Demo kitchen", ("problems", rows))
    assert ask["show"] == ["F5", "F9", "F1", "F2", "F3", "F4", "F6", "F7", "F8", "F10"] and ask["more"] == 2


def test_saved_again_close_ups_of_what_is_still_there_and_new(monkeypatch):
    monkeypatch.delenv("CNC_POST", raising=False)
    a = inbox._row(placed(dict(EDGE_1, id="F1"), (100.0, 30.0)))
    b = inbox._row(placed(dict(EDGE_2, id="F2"), (1.0, 30.0)))
    c = inbox._row(placed(dict(SINK_W, id="F3"), (40.0, 20.0)))
    new = inbox._row(placed(dict(F("WARNING", "Pieces A and B are 3/16\" apart.", rule="A3", topic="Pieces too close", piece="A, B"), id="F2"), (50.0, 40.0)))
    post = inbox.what_to_post(dict(findings=[a, b, c]), [dict(c, id="F1"), new], False)
    assert post[0] == "again"
    assert inbox.photo_ask("Demo kitchen", post) == dict(name="Demo kitchen", show=["F1", "F2"], more=0)
    for kind in ("clean now", "clean"):
        assert inbox.photo_ask("Demo kitchen", (kind, [])) == dict(name="Demo kitchen", show=[], more=0)


def test_a_clean_program_has_the_slabs_photo_and_nothing_to_close_in_on(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    world.photos_back = lambda data, ask: dict(slab=SLAB_PNG, photos=[], failed=[])
    saved(world.known(), b"v1", [OPEN_C])
    (msg,) = world.sent
    assert base64.b64decode(msg["slab"]["content_base64"]) == SLAB_PNG and msg["photos"] == []
    assert [p["name"] for p in msg["pictures"]] == ["Demo kitchen - CNC check.png"]
    assert [(a["slab"], a["show"]) for a in world.asked_photos] == [(True, [])]


@pytest.mark.parametrize("how", ["one close-up", "the slab", "all of them", "the drawer breaks"])
def test_pictures_that_fail_are_named_in_the_report_and_the_message_still_goes_out(world, how):
    if how == "one close-up":
        world.photos_back = lambda data, ask: dict(slab=SLAB_PNG, photos=[], failed=[dict(id="F1", why="ValueError: made up")])
        words = "the close-up of F1 (ValueError: made up)"
    elif how == "the slab":
        world.photos_back = lambda data, ask: dict(two_photos(data, ask), slab=None, failed=[dict(id="slab", why="ValueError: made up")])
        words = "the whole slab (ValueError: made up)"
    elif how == "all of them":
        world.photos_back = lambda data, ask: dict(photos=[], failed=[dict(id="all", why="took more than 60 s")])
        words = "the pictures (took more than 60 s)"
    else:
        world.photos_back = lambda data, ask: 1 / 0
        words = "the pictures (ZeroDivisionError)"
    saved(world.known(), b"v1", [placed(EDGE_1)])
    (msg,) = world.sent
    assert ("slab" in msg) == (how == "one close-up") and len(msg["photos"]) == (1 if how == "the slab" else 0)
    assert msg["text"].startswith("<b>CNC check (beta)</b> · Demo kitchen")
    report = base64.b64decode(msg["report"]["content_base64"]).decode("utf-8")
    assert report.startswith("CNC check v0.2\nProgram: Demo kitchen\n")
    assert report.endswith(f"\n\nPictures for the chat not drawn: {words}. The sheet shows every finding.\n")
    ver = world.program("Demo kitchen")["versions"][world.program("Demo kitchen")["decided"]]
    assert world.store.file(ver["report"]).decode("utf-8") == "CNC check v0.2\nProgram: Demo kitchen\n"    # the version's own report is kept


def test_the_drawing_has_sixty_seconds_and_never_raises(monkeypatch):
    def slow(*a, **kw):
        raise inbox.subprocess.TimeoutExpired(a[0], inbox.PHOTOS_TIMEOUT_S)
    monkeypatch.setattr(inbox.subprocess, "run", slow)
    assert inbox.draw_photos(dict(findings=[]), dict(show=[])) == dict(photos=[], failed=[dict(id="all", why="took more than 60 s")])
    monkeypatch.setattr(inbox.subprocess, "run", lambda *a, **kw: 1 / 0)
    assert inbox.draw_photos(dict(findings=[]), dict(show=[])) == dict(photos=[], failed=[dict(id="all", why="ZeroDivisionError")])


def test_photos_keep_the_chat_under_eighteen_posts_a_minute(monkeypatch):
    now, waits, beats = [0.0], [], []
    monkeypatch.setattr(inbox, "CLOCK", lambda: now[0])

    def sleep(s):
        waits.append(s)
        now[0] += s
    monkeypatch.setattr(inbox, "SLEEP", sleep)
    eight = dict(files=[dict(kind="slab")] + [dict(kind="photo")] * 6 + [dict(kind="picture"), dict(kind="report")])           # 10 posts with its text
    recent = []
    inbox._pace(recent, eight, lambda: beats.append(1))
    assert waits == []                                   # the first goes at once
    recent.append((now[0], inbox._posts(eight)))
    now[0] += 5.0
    inbox._pace(recent, eight, lambda: beats.append(1))
    assert now[0] >= 60.0 and beats and all(w <= 10.0 for w in waits)    # the second waits for the minute, alive all the while
    plain = dict(files=[dict(kind="picture"), dict(kind="report")])
    recent[:] = [(now[0], 18)]
    waits.clear()
    inbox._pace(recent, plain)
    assert waits == []                                   # a message with no photos never waits


def test_the_real_pictures_of_a_made_up_job_go_with_its_message(world, tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    monkeypatch.setattr(inbox, "PHOTOS", inbox.draw_photos)
    template(world.known(), tmp_path / "t", [L_TOP, RUN, END])
    program(world, tmp_path / "p1", "Demo slab 1", [laid(L_TOP, at=(10.0, 10.0), sinks=[CLOSE_SINK])], "2026-03-02 09:41:07.000")
    world.beat()
    assert world.sweep()["checked"] == 1
    (msg,) = world.sent
    from PIL import Image
    import io as _io
    shots = msg["photos"]
    with Image.open(_io.BytesIO(base64.b64decode(msg["slab"]["content_base64"]))) as im:       # Task 79: the whole slab, first in the chat
        assert max(im.size) == 2560
    assert msg["pictures"][0]["name"] == "Demo slab 1 - CNC check.png"
    assert shots and all(p["caption"].startswith("WARNING F") for p in shots)  # a close-up of each problem
    assert [p["name"] for p in shots] == [f"Demo slab 1 - {p['caption'].split()[1]}.png" for p in shots]
    for p in shots:
        with Image.open(_io.BytesIO(base64.b64decode(p["content_base64"]))) as im:
            assert im.size[0] == 1080 and im.size[1] >= 1080
    sink = next(p for p in shots if "· Sink:" in p["caption"])
    assert sink["caption"].endswith("from the back wall: under 5 1/2\" (kitchen, a stone splash assumed).")


# ---------------------------------------------------------------------------------------------------------------------
# the templater's notes about cut-outs (Task 46): their line in every message, their picture first
# ---------------------------------------------------------------------------------------------------------------------
A10_LINE = dict(F("INFO", 'Outlets on piece A (full-height splash 60" × 18"): 4 of 4 as the templater drew them, nothing added '
                  '(the templater left one box out of the drawing on purpose).', rule="A10", topic="Cut-outs", piece="A"),
                numbers=dict(notes=1, ok=True), at=[30.0, 9.0])


def test_the_cut_out_line_of_a_piece_with_his_notes_is_in_every_message_and_its_picture_first(world, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    saved(world.known(), b"v1", [A10_LINE])                                   # a clean program: the line all the same
    (msg,) = world.sent
    assert msg["text"].splitlines()[:4] == ["<b>CNC check (beta)</b> · Demo kitchen", "No problems in the cuts. Cuts 2 pieces.",
                                            "Sent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"", "✓ <b>Cut-outs</b> · " + A10_LINE["title"]]
    assert world.asked_photos[-1]["show"] == ["F1"] and world.asked_photos[-1]["more"] == 0
    bad = dict(A10_LINE, title="Outlets on piece A (full-height splash 60\" × 18\"): 4 of 4 as the templater drew them, 1 cut-out added "
                               "(the templater left one box out of the drawing on purpose).", numbers=dict(notes=1, ok=False))
    added = dict(F("CRITICAL", 'Cut-out A5 (2 1/2" × 4") on piece A is not in the templater\'s drawing.', rule="A10", topic="Cut-outs",
                   piece="A5"), at=[3.0, 9.0])
    saved(world, b"v2", [added, bad])
    lines = world.sent[1]["text"].splitlines()
    assert lines[3] == "✗ <b>Cut-outs</b> · " + bad["title"] and lines[4] == "✗ <b>F1 Cut-outs</b> · " + added["title"]
    assert world.asked_photos[-1]["show"] == ["F2", "F1"]                    # the piece's picture, then the problem's
    assert inbox.note_lines(dict(findings=[dict(A10_LINE, numbers=dict(notes=0, ok=True))])) == []    # no note: no line


EMAIL_LINE = dict(F("INFO", 'The templater left one box out of the drawing on purpose ("Ignored red outlet in the drawing."): nothing added '
                    'on A or B.', rule="A10", topic="Cut-outs", piece=""), numbers=dict(notes=1, scope="email", ok=True, pieces=["A", "B"]))
PIECE_LINE = dict(A10_LINE, title='Outlets on piece A (full-height splash 60" × 18"): 4 of 4 as the templater drew them, nothing added.',
                  numbers=dict(notes=0, wide=1, ok=True))


def test_his_note_of_the_whole_email_is_one_line_first_then_the_lines_of_the_pieces(world, monkeypatch):
    """Task 50: a box left out of the drawing covers the whole email: the program's one line, first, then the line of
    each piece it covers, in every message; the pieces' pictures, none for the program's line."""
    monkeypatch.delenv("CNC_POST")
    saved(world.known(), b"v1", [PIECE_LINE, EMAIL_LINE])                    # the program's line second: shown first all the same
    (msg,) = world.sent
    assert msg["text"].splitlines()[3:5] == ["✓ <b>Cut-outs</b> · " + EMAIL_LINE["title"], "✓ <b>Cut-outs</b> · " + PIECE_LINE["title"]]
    assert world.asked_photos[-1]["show"] == ["F1"]
    data = dict(findings=[dict(EMAIL_LINE, id="F1", numbers=dict(EMAIL_LINE["numbers"], ok=False),
                               title=EMAIL_LINE["title"].replace("nothing added on A or B", "cut-out B3 added on B, nothing added on A"))])
    assert inbox.note_lines(data) == ["✗ <b>Cut-outs</b> · " + data["findings"][0]["title"]] and inbox.note_ids(data) == []


def test_an_outline_with_no_cuts_is_never_in_a_message(world, monkeypatch):
    """Task 51 (the shop, 2026-12-16: "pieces that are not cut ... were just a part of layout so no any notes at all should
    be given"): S7 is INFO, in the report and the record only."""
    monkeypatch.delenv("CNC_POST")
    s7 = dict(F("INFO", 'An outline of 40" × 20" in the layout has no cuts in this program.', rule="S7", topic="No cuts", piece=""),
              at=[100.0, 14.0])
    saved(world.known(), b"v1", [EDGE_1, s7])
    (msg,) = world.sent
    assert "No cuts" not in msg["text"] and "has no cuts" not in msg["text"]
    assert all(s7["title"] not in (p.get("caption") or "") for p in msg.get("photos") or [])


def test_what_was_cut_so_far_holds_every_outline_the_pcs_other_programs_cut(world):
    """Task 49: a program that fits no template is in no area's record; its outlines are in its PC's cut index, and
    the next check of that PC gets them (stone already cut from a slab, found by its place)."""
    own, other, gone = (f"saw-pc/{inbox.program_key(n)}" for n in ("Slab 2", "Slab 1", "Slab 0"))
    box = dict(label="A", bbox=[82.0, 4.0, 122.0, 24.0], area=800.0)
    inbox._note_cuts(world.store, "", other, "v1", dict(program="Slab 1", sent="2026-03-02 09:41:07", outlines=[box]))
    inbox._note_cuts(world.store, "", own, "v1", dict(program="Slab 2", sent="2026-03-02 10:00:00", outlines=[box]))
    inbox._note_cuts(world.store, "", gone, "v1", dict(program="Slab 0", sent="2024-01-02 10:00:00", outlines=[box]))
    assert sorted(world.store.get("index/cut-saw-pc.json")["programs"]) == sorted([own, other])     # a year and more ago: out
    recs = inbox.so_far(world.store, "", [], own)
    assert recs == [dict(program="Slab 1", sent="2026-03-02 09:41:07", layout=None, pieces=[], outlines=[box])]
    inbox._note_cuts(world.store, "", other, "v2", dict(program="Slab 1", sent="2026-03-02 09:41:07", outlines=[]))
    assert inbox.so_far(world.store, "", [], own) == [] and inbox.so_far(world.store, "test/", [], own) == []


# ---------------------------------------------------------------------------------------------------------------------
# Task 52: Moraware's backsplash for a template that says nothing of its wall
# ---------------------------------------------------------------------------------------------------------------------
def test_the_inbox_asks_moraware_for_the_wall_of_a_template_that_says_nothing(monkeypatch):
    from service import moraware
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    asked = []

    def lookup(subject, email_text=None, customers=(), when=None, cfg=None, areas=(), seen=None):
        asked.append((subject, list(customers), when))
        if "nobody" in subject:
            return dict(status="not reached", why="HTTP 503")
        if "unsure" in subject:          # Task 67: a job with no template date near the email is not sure, and gives nothing
            return dict(status="match", strength="weak", template=None, template_read=True, forms=[])
        return dict(status="match", strength="sure", forms=[dict(room="Kitchen", backsplash="Tile")])
    monkeypatch.setattr(moraware, "lookup", lookup)
    says = dict(facts=dict(job=dict(customer="demo", area="kitchen"), wall=dict(behind="stone", how="the drawing")), subject="Demo kitchen")
    kept = dict(facts=dict(job=dict(customer="demo", area="kitchen"), wall=dict(behind=None)), subject="Demo kitchen", crm=dict(status="match"))
    quiet = [dict(facts=dict(job=dict(customer="demo", area=a), wall=dict(behind=None)), subject="Demo kitchen",
                  received="2026-12-11T01:30:00Z") for a in ("kitchen", "bar")]        # 8:30 pm on Dec 10 at the shop
    down = dict(facts=dict(job=dict(customer="nobody", area="kitchen"), wall=dict(behind=None)), subject="Re: nobody")
    weak = dict(facts=dict(job=dict(customer="unsure", area="kitchen"), wall=dict(behind=None)), subject="Re: unsure")
    templates = [says, kept, *quiet, down, weak]
    assert inbox.moraware_walls(templates) == 3                   # one lookup per email
    assert asked == [("Demo kitchen", ["demo"], datetime(2026, 12, 10).date()), ("Re: nobody", ["nobody"], None), ("Re: unsure", ["unsure"], None)]
    assert "crm_wall" not in says and "crm_wall" not in kept
    assert quiet[0]["crm_wall"] == dict(behind="tile", how='its Details form says "Tile"') == quiet[1]["crm_wall"]   # one form only
    assert down["crm_wall"] == dict(behind=None, how="Moraware not reached")
    assert weak["crm_wall"] == dict(behind=None, how="the Moraware job is not sure")
    monkeypatch.delenv("MORAWARE_BRIDGE_URL")
    assert inbox.moraware_walls([dict(quiet[0])]) == 0            # Moraware off: not asked


def test_the_miters_are_in_every_message(world, monkeypatch):
    """Task 53: one line per mitered piece (A12), clean or not."""
    monkeypatch.delenv("CNC_POST")
    a12 = dict(F("INFO", 'Miters: A\'s right edge, 45 1/16", step 1 (45.5°). A (37" × 31 3/4") is a waterfall or panel.', rule="A12",
                 topic="Miters", piece="A"), numbers=dict(miters=[dict(side="right", step=1)]))
    saved(world.known(), b"v1", [a12])
    (msg,) = world.sent
    assert '<b>Miters</b> · A\'s right edge, 45 1/16", step 1 (45.5°). A (37" × 31 3/4") is a waterfall or panel.' in msg["text"]


def test_the_stone_left_for_later_that_a_program_cuts_is_ticked_in_its_message(world, monkeypatch):
    """Task 54: one line per program that left stone for later which this one cuts, clean or not."""
    monkeypatch.delenv("CNC_POST")
    a13 = dict(F("INFO", 'Cuts the 4 pieces left for later on Nov 17 ("Demo slab 0"): 56" × 16", 12" × 40" twice, 32" × 4".', rule="A13",
                 topic="Left for later", piece="A, B, C, D"),
               numbers=dict(ok=True, program="Demo slab 0", sent="2026-11-17 10:09:05", pieces=["A", "B", "C", "D"]))
    saved(world.known(), b"v1", [a13])
    (msg,) = world.sent
    assert ('✓ <b>Left for later</b> · Cuts the 4 pieces left for later on Nov 17 ("Demo slab 0"): 56" × 16", 12" × 40" twice, 32" × 4".'
            in msg["text"].splitlines())


def test_the_cut_index_keeps_what_each_program_left_for_later(world):
    """Task 54: the PC's cut index keeps what a program left still to cut and took as cut before, with its slab, also when
    it cut nothing; the next check of that PC gets it."""
    left = dict(bbox=[82.0, 4.0, 114.0, 8.0], area=128.0, size='32" × 4"', how="second part", why="a strip 4\" deep, a splash")
    taken = dict(bbox=[0.0, 0.0, 40.0, 20.0], area=800.0, size='40" × 20"', how="first part", why="a counter 20\" deep")
    rec = dict(program="Demo slab 1", sent="2026-03-02 09:41:07", outlines=[], later=[left], assumed=[taken], slab="9000001")
    pk = f"saw-pc/{inbox.program_key('Demo slab 1')}"
    inbox._note_cuts(world.store, "", pk, "v1", rec)
    got = world.store.get("index/cut-saw-pc.json")["programs"][pk]
    assert (got["later"], got["assumed"], got["slab"], got["outlines"]) == ([left], [taken], "9000001", [])
    (r,) = inbox.so_far(world.store, "", [], f"saw-pc/{inbox.program_key('Demo slab 2')}")
    assert (r["program"], r["later"], r["slab"], r["outlines"]) == ("Demo slab 1", [left], "9000001", [])


def test_the_next_check_is_told_how_big_each_earlier_slab_is(world):
    """Task 78: a slab may lie the other way round the next time, and the check turns a layout only with a slab of the same size. The cut index
    keeps the slab's box; for an entry from before it did, the box comes from that program's stored result (the shop's own job, or one checked
    for WhatsApp alone). Nothing there, or nothing that can be read: the check is told nothing, and goes on."""
    cut = dict(label="A", bbox=[82.0, 4.0, 122.0, 24.0], area=800.0)
    pks = {n: f"saw-pc/{inbox.program_key(n)}" for n in ("New slab", "Old slab", "Other's slab", "No result", "Bad result", "No slab")}
    for name, pk in pks.items():
        inbox._note_cuts(world.store, "", pk, "v1", dict(program=name, sent="2026-03-02 09:41:07", outlines=[cut], slab_box=[0.0, 0.0, 138.0, 79.0]))

    def as_it_was(rec):
        for name in list(pks)[1:]:
            del rec["programs"][pks[name]]["slab_box"]
        return rec
    world.store.update("index/cut-saw-pc.json", as_it_was)
    result = lambda slab: json.dumps(dict(layout=dict(slab=slab))).encode("utf-8")      # noqa: E731
    world.store.b.write(f"results/{pks['Old slab']}/v1.json", result(dict(width=120.0, bounds=[0.0, 0.0, 120.0, 60.0])))
    world.store.b.write(f"results/{pks["Other's slab"]}/v1-w.json", result(dict(bounds=[0.0, 0.0, 100.0, 50.0])))
    world.store.b.write(f"results/{pks['Bad result']}/v1.json", b"{")
    world.store.b.write(f"results/{pks['No slab']}/v1.json", result(None))
    recs = {r["program"]: r for r in inbox.so_far(world.store, "", [], f"saw-pc/{inbox.program_key('This one')}")}
    assert {n: r.get("slab_box") for n, r in recs.items()} == {
        "New slab": [0.0, 0.0, 138.0, 79.0], "Old slab": [0.0, 0.0, 120.0, 60.0], "Other's slab": [0.0, 0.0, 100.0, 50.0], "No result": None,
        "Bad result": None, "No slab": None}
    assert all(r["outlines"] == [cut] for r in recs.values())
