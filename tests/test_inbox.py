"""Tests of the CNC inbox (service/inbox.py) and its four routes: the courier's uploads and heartbeats, when a program is
ready, the run, what is posted, the way to the chat, and the courier watch.

The job record is a folder, n8n a stand-in, the clock one the test sets. For most tests the CNC checker is a stand-in
too (its answer is made up from what the test says the program holds); the last tests send made-up jobs through the real
one. Nothing here touches Azure, n8n or Telegram.
"""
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
from service import app as svc  # noqa: E402
from service import inbox  # noqa: E402
from service import store as js  # noqa: E402
from test_cnc_templates import END, L_TOP, RUN, SINK, laid  # noqa: E402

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
        return dict(data=answer(name, self.findings.get(mpf["sha256"], []), layout=dxf is not None), picture=PNG, templates=0,
                    seconds=dict(shapes=0.0, templates=0.0, check=0.0, total=0.0))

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
    for name in ("CNC_POST", "CNC_HOURS", "CNC_TZ", "CNC_NOTIFY_HOSTS", "TEMPLATER_NAME", "CNC_PROGRAMMER_NAME", "ANTHROPIC_API_KEY", "CNC_MACHINE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    monkeypatch.setenv("COURIER_KEY", COURIER)
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    monkeypatch.setenv("CNC_NOTIFY_URL", "https://made-up.n8n.cloud/webhook/cnc-check")
    w = World(TestClient(svc.app), js.open_store())
    w.store._clock = lambda: w.now
    monkeypatch.setattr(inbox, "NOTIFY", w.notify)
    monkeypatch.setattr(inbox, "examine", w.examine)
    monkeypatch.setattr(inbox, "kick", lambda watching=False: w.kicks.append(watching))
    inbox.stopping.clear()
    return w


def tags(text):
    return set(re.findall(r"</?[^>]*>", text))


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
    assert world.sweep() == dict(ran=False, checked=0, failed=0, queued=0, sent=0, not_sent=0)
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
    count = lambda: dict(checked=0, failed=0, queued=0, sent=0, not_sent=0)      # noqa: E731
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
    assert world.sweep() == dict(ran=True, checked=0, failed=0, queued=0, sent=0, not_sent=0) and len(world.calls) == 3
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
SINK_W = F("WARNING", "Cut-out A1 (28 7/8\" × 15 3/4\") is 5 3/8\" from the back wall: under 5 1/2\" (kitchen).", rule="A1", topic="Sink", piece="A1")
OPEN_C = F("CHECK", "Piece B: one corner where a radius is needed was not found.", rule="A9", topic="Corner radius", piece="B")
NOTE_N = F("NOTE", "The slab outline in this layout was drawn by hand.")


def saved(world, data, findings, name="Demo kitchen", layout=b"layout"):
    """Saves a program (again) with these findings, lets the courier say so, and sweeps."""
    world.tick(minutes=3)
    world.findings[sha(data)] = findings
    assert world.upload(name + ".mpf", data).status_code == 200
    if layout:
        world.upload(name + ".dxf", layout)
    world.beat()
    return world.sweep()


def test_a_clean_program_posts_nothing(world):
    assert saved(world.known(), b"v1", [OPEN_C, NOTE_N, F("INFO", "No open line.")]) == dict(ran=True, checked=1, failed=0, queued=0, sent=0, not_sent=0)
    assert [m for m in world.messages() if m["kind"] == "program"] == [] and world.program("Demo kitchen")["posted"] is None
    (row,) = world.store.get("state/recent.json")["programs"]
    assert row["counts"] == dict(CRITICAL=0, WARNING=0, CHECK=1, NOTE=1, INFO=1) and row["message"] is None and row["program"] == "Demo kitchen"


def test_a_program_with_a_mistake_is_one_message_with_its_picture_and_report(world):
    saved(world.known(), b"v1", [EDGE_1, EDGE_2, SINK_W, OPEN_C, NOTE_N])
    (msg,) = world.sent
    assert msg["text"].splitlines() == [
        "<b>CNC check (beta)</b> · Demo kitchen",
        "Sent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"",
        "✗ <b>Slab edge</b> · " + EDGE_1["title"],
        "✗ <b>Slab edge</b> · " + EDGE_2["title"],
        "! <b>Sink</b> · " + SINK_W["title"],
        "? <b>Corner radius</b> · " + OPEN_C["title"],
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
        "Sent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\"",
        "<b>Fixed:</b>",
        "✓ <b>Slab edge</b> · " + inbox._short(EDGE_2["title"], 200),
        "<b>Still there:</b>",
        "✗ <b>Slab edge</b> · " + edge_moved["title"],
        "! <b>Sink</b> · " + SINK_W["title"],
        "<b>New:</b>",
        "! <b>Pieces too close</b> · " + close["title"],
        "<i>Beta: measured by code, no AI. Only this chat gets it.</i>"]
    assert len(world.sent[1]["pictures"]) == 1 and world.sent[1]["id"].endswith("-3")
    # clean: one short line, no files
    saved(world, b"v4", [OPEN_C])
    assert world.sent[2]["text"] == "<b>CNC check (beta)</b> · Demo kitchen is clean now (sent 03-02 09:41)."
    assert world.sent[2]["pictures"] == [] and world.sent[2]["report"] is None
    # clean again: nothing. With a mistake again: a message as for a new program
    saved(world, b"v5", [])
    assert len(world.sent) == 3
    saved(world, b"v6", [SINK_W])
    assert world.sent[3]["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Demo kitchen" and "saved again" not in world.sent[3]["text"]
    # the very first bytes again: checked before, so only what to post is decided, against the last message
    saved(world, b"v1", [EDGE_1, EDGE_2, SINK_W])
    assert len(world.calls) == 6 and world.sent[4]["text"].splitlines()[2:5] == ["<b>Still there:</b>", "! <b>Sink</b> · " + SINK_W["title"], "<b>New:</b>"]


def test_what_is_fixed_what_is_still_there_and_what_is_new():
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


def test_cnc_post_all_posts_a_line_for_a_clean_program(world, monkeypatch):
    monkeypatch.setenv("CNC_POST", "all")
    saved(world.known(), b"v1", [NOTE_N])
    assert world.sent[0]["text"] == "<b>CNC check (beta)</b> · Demo kitchen: nothing to look at.\nSent 03-02 09:41 · 2 pieces, 1 cut-out · 12 steps · 1 1/4\""
    assert world.sent[0]["pictures"] == [] and world.sent[0]["report"] is None
    saved(world, b"v2", [SINK_W])
    saved(world, b"v3", [])
    assert [t.splitlines()[0] for t in world.texts()[1:]] == ["<b>CNC check (beta)</b> · Demo kitchen",
                                                              "<b>CNC check (beta)</b> · Demo kitchen is clean now (sent 03-02 09:41)."]


def test_a_long_message_is_cut_to_whole_lines(world):
    many = [F("CRITICAL" if k < 6 else "WARNING", f"Step {k}: " + "the blade is <off> the slab & more. " * 12, step=k) for k in range(1, 15)]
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
        data = b"old program %d" % k
        world.findings[sha(data)] = findings
        world.upload(f"Old {k}.mpf", data, initial=True)
    world.crash.add(sha(b"broken"))
    world.upload("Old broken.mpf", b"broken", initial=True)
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
    assert s["settings"] == dict(courier_key="set", notify="set", post="problems", hours="Mon-Fri 08:00-17:00", time_zone="America/New_York", problem=None)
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
def template(world, folder, pieces, name="demo - kitchen"):
    """Stores a made-up template in the job record, the way the template check does."""
    os.makedirs(str(folder), exist_ok=True)
    path = synthetic.shaped(str(folder), pieces, (), name)
    item = dict(name=os.path.basename(path), data=open(path, "rb").read(), result=tc.to_dict(tc.run(path)))
    world.store.store_templates([item], dict(subject="Demo kitchen"), by="template-check " + tc.VERSION)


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
        program(world, tmp_path / "p2", "Demo slab 2", [laid(RUN, at=(10.0, 10.0)), laid(L_TOP, turn=180, at=(10.0, 40.0), sinks=[SINK])],
                "2026-03-02 10:02:00.000", slab=(160, 110))
        world.beat()
        assert world.sweep()["checked"] == 1
    first, second = world.sent[1], world.sent[2]
    lines = first["text"].splitlines()
    assert lines[0] == "<b>CNC check (beta)</b> · Demo slab 1" and lines[1] == "Sent 03-02 09:41 · 1 piece, 1 cut-out · " + lines[1].split(" · ", 2)[2]
    assert lines[1].endswith("steps · 1 1/4\"")
    assert "! <b>Sink</b> · Cut-out A1 (30\" × 16\") is 4 7/8\" from the back wall: under 5 1/2\" (kitchen)." in lines
    assert all(ln.startswith("! <b>Left-over</b> · Step ") for ln in lines[2:-2] if "Sink" not in ln)    # the slab is far bigger than the job
    assert lines[-2] == "demo - kitchen: this program cuts 1 of the 3 tops. 2 are not programmed yet." and lines[-1] == inbox.CLOSING
    assert tags(first["text"]) <= {"<b>", "</b>", "<i>", "</i>"}
    png = __import__("base64").b64decode(first["pictures"][0]["content_base64"])
    assert png.startswith(b"\x89PNG") and len(png) > 20000 and first["pictures"][0]["name"] == "Demo slab 1 - CNC check.png"
    report = __import__("base64").b64decode(first["report"]["content_base64"]).decode("utf-8")
    assert report.startswith("CNC check v0.2\nProgram: Demo slab 1\n") and "Layout: Demo slab 1.dxf" in report
    assert "TEMPLATES (1 template stored; 1 of the 1 outline of this layout found in them)" in report
    assert "To the red edge behind it in Chris's drawing" in report         # the names come from the deployment
    # the second program knows what the first one cut: read from the area's record
    assert "! <b>Area</b> · Piece A (top 96\" × 60\" of \"demo - kitchen\") was already cut in program \"Demo slab 1\", sent 2026-03-02 09:41:07." \
        in second["text"].splitlines()
    assert "demo - kitchen: this program cuts 2 of the 3 tops. 1 is not programmed yet." in second["text"].splitlines()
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
    program(world, tmp_path / "p3", "Demo slab 2", [laid(RUN, at=(10.0, 10.0))], "2026-03-02 10:30:00.000", slab=(160, 110))
    world.beat()
    world.sweep()
    again = world.texts()[3].splitlines()
    assert again[0] == "<b>CNC check (beta)</b> · Demo slab 2 · saved again" and again[1].startswith("Sent 03-02 10:30 · 1 piece, 0 cut-outs · ")
    assert again[2] == "<b>Fixed:</b>" and any(ln.startswith("✓ <b>Area</b> · Piece A (top 96\" × 60\" of \"demo - kitchen\") was already cut")
                                               for ln in again[3:again.index("<b>Still there:</b>")])
    assert "demo - kitchen: this program cuts 1 of the 3 tops. 1 was cut in \"Demo slab 1\" (sent 2026-03-02 09:41:07). 1 is not programmed yet." in again
    assert [e["piece"] for e in world.store.get("areas/demo/kitchen.json")["programs"][keys[1]]["pieces"]] == ['top 40" × 25 1/2"']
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
    assert "no layout" in text.splitlines()[1]
