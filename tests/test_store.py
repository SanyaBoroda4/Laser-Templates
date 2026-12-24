"""Tests of the job record (service/store.py) and of what the service writes into it. Made-up drawings only; the two
backends are a folder and a stand-in for the blob client. No test touches Azure, and none calls the AI.
"""
import base64
import json
import logging
import os
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
from azure.core import MatchConditions
from azure.core import exceptions as azure
from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc import cnc_check, layout, link  # noqa: E402
from service import app as svc  # noqa: E402
from service import review as ai  # noqa: E402
from service import store as js  # noqa: E402

KEY = "test-key-not-a-secret"


# ---------------------------------------------------------------------------------------------------------------------
# a stand-in for the blob container: the few calls the store makes, with the service's own errors and ETags
# ---------------------------------------------------------------------------------------------------------------------
class FakeContainer:
    def __init__(self):
        self.blobs, self.calls, self.lock = {}, 0, threading.Lock()

    def get_blob_client(self, name):
        return FakeBlob(self, name)

    def list_blob_names(self, name_starts_with=""):
        with self.lock:
            return [n for n in self.blobs if n.startswith(name_starts_with)]


class FakeBlob:
    def __init__(self, c, name):
        self.c, self.name = c, name

    def download_blob(self):
        with self.c.lock:
            self.c.calls += 1
            if self.name not in self.c.blobs:
                raise azure.ResourceNotFoundError("not there")
            data, tag = self.c.blobs[self.name]

        class Got:
            properties = type("P", (), {"etag": tag})()

            @staticmethod
            def readall():
                return data
        return Got()

    def upload_blob(self, data, overwrite=False, etag=None, match_condition=None):
        with self.c.lock:
            self.c.calls += 1
            have = self.c.blobs.get(self.name)
            if not overwrite and have is not None:
                raise azure.ResourceExistsError("already there")
            if match_condition is MatchConditions.IfNotModified and (have is None or have[1] != etag):
                raise azure.ResourceModifiedError("changed")
            self.c.blobs[self.name] = (bytes(data), f'"{len(self.c.blobs)}-{self.c.calls}"')

    def exists(self):
        with self.c.lock:
            self.c.calls += 1
            return self.name in self.c.blobs

    def delete_blob(self):
        with self.c.lock:
            self.c.calls += 1
            if self.name not in self.c.blobs:
                raise azure.ResourceNotFoundError("not there")
            del self.c.blobs[self.name]

    def create_append_blob(self, match_condition=None):
        with self.c.lock:
            if self.name in self.c.blobs and match_condition is MatchConditions.IfMissing:
                raise azure.ResourceExistsError("already there")
            self.c.blobs[self.name] = (b"", '"a"')

    def append_block(self, data):
        with self.c.lock:
            self.c.calls += 1
            if self.name not in self.c.blobs:
                raise azure.ResourceNotFoundError("not there")
            self.c.blobs[self.name] = (self.c.blobs[self.name][0] + bytes(data), '"a"')


@pytest.fixture(params=["dir", "blob"])
def store(request, tmp_path):
    """The store on each of its two backends, with a clock the test can set."""
    backend = js.DirBackend(tmp_path / "record") if request.param == "dir" else js.BlobBackend(FakeContainer())
    st = js.Store(backend, clock=lambda: st.time)
    st.time = datetime(2026, 1, 5, 14, 0, 0, tzinfo=timezone.utc)
    return st


def drawing(folder, make=synthetic.vanity, **kw):
    """(name, bytes, the checker's own result) of a made-up drawing."""
    os.makedirs(str(folder), exist_ok=True)
    path = make(str(folder), **kw)
    return os.path.basename(path), open(path, "rb").read(), tc.to_dict(tc.run(path))


def item(d):
    return dict(name=d[0], data=d[1], result=d[2])


L_TOP_AREA = 96 * 25.5 + 25.5 * 34.5                  # the L-shaped top of the made-up kitchen, without its corner radii
MAIL = dict(subject="Demo vanity", thread_id="t-1", message_id="m-1", received_at="2026-01-04T09:30:00-05:00")
BY = "template-check " + tc.VERSION


# ---------------------------------------------------------------------------------------------------------------------
# the store itself
# ---------------------------------------------------------------------------------------------------------------------
def test_files_in_a_part_of_the_store_and_wiping_the_test_part(store):
    sha, new = store.put_file(b"a program", "test/")
    assert new and store.put_file(b"a program", "test/") == (sha, False)       # the same bytes twice: one file
    assert store.file(sha, "test/") == b"a program" and store.file(sha) is None  # the test part is apart from the real one
    real, _ = store.put_file(b"a real file")
    many = [store.put_file(b"file %d" % k, "test/")[0] for k in range(25)]
    assert store.have([sha, real, "0" * 64, "not a hash"], "test/") == {sha}     # a few: asked one by one
    assert store.have(many + [real, "f" * 64], "test/") == set(many)             # many: one listing
    assert store.put_new("test/outbox/m-1.json", dict(id="m-1")) and not store.put_new("test/outbox/m-1.json", dict(id="other"))
    assert store.get("test/outbox/m-1.json") == dict(id="m-1")
    store.events([dict(what="made up")], "test/")
    assert store.b.read("test/events/2026-01-05.jsonl") is not None and store.b.read("events/2026-01-05.jsonl") is None
    with pytest.raises(js.StoreError):
        store.wipe("")                                                           # only ever the test part
    with pytest.raises(js.StoreError):
        store.wipe("files/")
    assert store.wipe("test/") == 28 and store.b.names("test/") == [] and store.wipe("test/") == 0
    assert store.file(real) == b"a real file"
    assert store.utc() == datetime(2026, 1, 5, 14, 0, 0, tzinfo=timezone.utc)


def test_an_email_first_known_by_its_subject_is_one_email(store, tmp_path):
    d = drawing(tmp_path / "d")
    sha = __import__("hashlib").sha256(d[1]).hexdigest()
    store.store_templates([item(d)], dict(subject="Demo vanity"), BY, route="tool")           # stored from a PC: no ids
    store.store_templates([item(d)], MAIL, BY, route="check-json")                            # then through the service
    rec = store.get(f"templates/{sha}.json")
    assert rec["emails"] == [dict(subject="Demo vanity", thread_id="t-1", message_id="m-1", received_at="2026-01-04T14:30:00Z")]
    assert rec["received"] == "2026-01-04T14:30:00Z" and rec["received_from"] == "email"
    store.store_templates([item(d)], dict(MAIL, thread_id="t-2", message_id="m-2"), BY)       # sent again in another email
    assert [e["message_id"] for e in store.get(f"templates/{sha}.json")["emails"]] == ["m-1", "m-2"]


def test_a_template_is_stored_with_its_record_its_facts_and_its_index_lines(store, tmp_path):
    name, data, res = drawing(tmp_path / "d")
    out = store.store_templates([item((name, data, res))], MAIL, BY, route="check-json")
    assert {k: out[k] for k in ("files", "new_files", "templates", "new", "changed")} == dict(files=1, new_files=1, templates=1, new=1, changed=0)
    sha = __import__("hashlib").sha256(data).hexdigest()
    assert store.file(sha) == data                                           # the bytes, under their SHA-256
    rec = store.get(f"templates/{sha}.json")
    assert rec["schema"] == 1 and rec["sha256"] == sha and rec["size"] == len(data) and rec["names"] == [name]
    assert rec["by"] == BY and rec["stored"] == "2026-01-05T14:00:00Z" and rec["checked"] == "2026-01-05T14:00:00Z"
    assert rec["received"] == "2026-01-04T14:30:00Z" and rec["received_from"] == "email"          # the email's own date, in UTC
    assert rec["emails"] == [dict(subject="Demo vanity", thread_id="t-1", message_id="m-1", received_at="2026-01-04T14:30:00Z")]
    assert rec["job"] == res["job"] and rec["counts"] == res["counts"]
    assert rec["facts"] == res["facts"] == tc.facts(tc.run(str(tmp_path / "d" / name)))          # the facts of Task 30, as they are
    assert [f["severity"] for f in rec["findings"]] == [f["severity"] for f in res["findings"] if f["severity"] in ("CRITICAL", "WARNING", "CHECK")]
    area = store.get("areas/demo/vanity.json")
    assert [(t["sha256"], t["current"]) for t in area["templates"]] == [(sha, True)] and area["customer"] == "demo" and area["area"] == "vanity"
    idx = store.get("index/pieces.json")
    assert [(r["template"], r["piece"], r["black"]) for r in idx["pieces"]] == [(sha, "p1", False)]
    assert idx["pieces"][0]["sq_in"] == pytest.approx(48 * 22, abs=0.1) and idx["pieces"][0]["size"] == pytest.approx([48, 22])
    assert idx["pieces"][0]["customer"] == "demo" and idx["pieces"][0]["received"] == rec["received"]
    events = [json.loads(ln) for ln in store.b.read("events/2026-01-05.jsonl")[0].decode().splitlines()]
    assert [e["what"] for e in events] == ["file stored", "template stored", "area record changed", "index changed"]
    assert all(e["at"] == "2026-01-05T14:00:00Z" for e in events) and events[1]["by"] == BY and events[0]["route"] == "check-json"


def test_the_same_template_stored_twice_changes_nothing(store, tmp_path):
    d = drawing(tmp_path / "d", make=synthetic.kitchen_tall)                 # a top and a black outline: two index lines
    store.store_templates([item(d)], MAIL, BY)
    before = {n: store.b.read(n) for n in store.b.names("")}
    store.time = datetime(2026, 1, 6, 8, 0, 0, tzinfo=timezone.utc)          # a day later
    out = store.store_templates([item(d)], MAIL, BY)
    assert {k: out[k] for k in ("files", "new_files", "templates", "new", "changed")} == dict(files=1, new_files=0, templates=1, new=0, changed=0)
    assert {n: store.b.read(n) for n in store.b.names("")} == before          # one file, one record, the same index, no new event
    assert len(store.b.names("files/")) == 1 and len(store.b.names("templates/")) == 1
    assert [r["black"] for r in store.get("index/pieces.json")["pieces"]] == [False, True]


def test_the_same_file_in_another_email_and_under_another_name_is_one_record(store, tmp_path):
    name, data, res = drawing(tmp_path / "d")
    store.store_templates([item((name, data, res))], dict(MAIL, received_at=None), BY)
    sha = store.b.names("files/")[0].split("/")[1]
    rec = store.get(f"templates/{sha}.json")
    assert rec["received"] == "2026-01-05T14:00:00Z" and rec["received_from"] == "stored"      # no date: the time of the first storing
    store.time = datetime(2026, 1, 7, 8, 0, 0, tzinfo=timezone.utc)
    out = store.store_templates([item(("copy of " + name, data, res))], dict(MAIL, message_id="m-2", received_at="1767542400"), BY)
    assert (out["new_files"], out["new"], out["changed"]) == (0, 0, 1)
    rec = store.get(f"templates/{sha}.json")
    assert rec["names"] == [name, "copy of " + name] and [e["message_id"] for e in rec["emails"]] == ["m-1", "m-2"]
    assert rec["received"] == "2026-01-04T16:00:00Z" and rec["received_from"] == "email" and rec["stored"] == "2026-01-05T14:00:00Z"
    # the first email's date arrives later (the old emails are posted again with their dates): it is filled in
    store.store_templates([item((name, data, res))], dict(MAIL, received_at="2026-01-03T10:00:00Z"), BY)
    rec = store.get(f"templates/{sha}.json")
    assert rec["emails"][0]["received_at"] == "2026-01-03T10:00:00Z" and rec["received"] == "2026-01-03T10:00:00Z" and len(rec["emails"]) == 2


def test_a_newer_template_of_the_same_area_is_the_current_one_and_the_older_is_kept(store, tmp_path):
    old = drawing(tmp_path / "a", front=1.5)
    new = drawing(tmp_path / "b", front=2.0)                                 # the corrected drawing: the same name, other lines
    assert old[0] == new[0] and old[1] != new[1]
    store.store_templates([item(old)], dict(MAIL, received_at="2026-01-02T10:00:00Z"), BY)
    store.store_templates([item(new)], dict(MAIL, message_id="m-2", received_at="2026-01-04T10:00:00Z"), BY)
    area = store.get("areas/demo/vanity.json")
    assert [(t["received"], t["current"]) for t in area["templates"]] == [("2026-01-04T10:00:00Z", True), ("2026-01-02T10:00:00Z", False)]
    assert len(store.b.names("files/")) == 2 and len(store.b.names("templates/")) == 2
    assert len(store.get("index/pieces.json")["pieces"]) == 2                 # both versions can still be found by their shape
    # the older one stored again, later: the newer stays the current one
    store.time = datetime(2026, 1, 9, 8, 0, 0, tzinfo=timezone.utc)
    store.store_templates([item(old)], dict(MAIL, received_at="2026-01-02T10:00:00Z"), BY)
    assert [t["current"] for t in store.get("areas/demo/vanity.json")["templates"]] == [True, False]


def test_two_writers_at_once_both_end_up_in_the_record(store):
    """Both read the record before either writes: one write is refused, read again and made again."""
    both_read = threading.Barrier(2, timeout=5)
    first_try = threading.local()

    def add(who):
        def change(old):
            rec = old or dict(schema=1, writers=[])
            if not getattr(first_try, "done", False):
                first_try.done = True
                both_read.wait()
            rec["writers"] = sorted(rec["writers"] + [who])
            return rec
        store.update("areas/demo/kitchen.json", change)
    store.update("areas/demo/kitchen.json", lambda old: dict(schema=1, writers=[]))
    threads = [threading.Thread(target=add, args=(w,)) for w in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert store.get("areas/demo/kitchen.json")["writers"] == ["a", "b"]


def test_a_write_is_refused_when_the_record_changed_or_a_new_file_is_there(store):
    store.b.write("index/pieces.json", b"{}", new=True)
    data, tag = store.b.read("index/pieces.json")
    store.b.write("index/pieces.json", b'{"a": 1}', etag=tag)
    with pytest.raises(js.Conflict):
        store.b.write("index/pieces.json", b'{"a": 2}', etag=tag)             # the tag is the old one
    with pytest.raises(js.Conflict):
        store.b.write("index/pieces.json", b"{}", new=True)
    assert store.b.read("index/pieces.json")[0] == b'{"a": 1}' and store.b.read("index/none.json") is None
    assert store.put_file(b"abc") == (__import__("hashlib").sha256(b"abc").hexdigest(), True) and store.put_file(b"abc")[1] is False


def test_the_index_made_again_from_the_records_is_the_index_kept_on_the_way(store, tmp_path):
    for k, make in enumerate((synthetic.vanity, synthetic.kitchen_run, synthetic.kitchen_tall, synthetic.island)):
        store.store_templates([item(drawing(tmp_path / str(k), make=make))], dict(MAIL, message_id=f"m-{k}"), BY)
    kept = store.b.read("index/pieces.json")[0]
    store.b.write("index/pieces.json", b'{"schema": 1, "pieces": []}')       # lost
    again = store.rebuild_index()
    assert store.b.read("index/pieces.json")[0] == kept and len(again["pieces"]) == 5
    events = [json.loads(ln)["what"] for ln in store.b.read("events/2026-01-05.jsonl")[0].decode().splitlines()]
    assert events[-1] == "index rebuilt"
    store.rebuild_index()                                                    # and again: nothing changes, nothing is logged
    assert [json.loads(ln)["what"] for ln in store.b.read("events/2026-01-05.jsonl")[0].decode().splitlines()] == events


def test_a_drawing_the_checker_could_not_read_is_kept_as_a_file_only(store):
    out = store.store_templates([dict(name="broken.dxf", data=b"not a drawing", result=None)], MAIL, BY)
    assert (out["files"], out["new_files"], out["templates"]) == (1, 1, 0)
    assert len(store.b.names("files/")) == 1 and store.b.names("templates/") == [] and store.get("index/pieces.json") is None


def test_the_date_of_an_email_is_read_in_the_forms_it_comes_in():
    assert js.when("2026-01-04T09:30:00-05:00") == "2026-01-04T14:30:00Z"
    assert js.when("2026-01-04T14:30:00Z") == "2026-01-04T14:30:00Z" and js.when("2026-01-04 14:30:00") == "2026-01-04T14:30:00Z"
    assert js.when("Sun, 04 Jan 2026 09:30:00 -0500") == "2026-01-04T14:30:00Z"
    assert js.when("1767537000") == js.when("1767537000000") == "2026-01-04T14:30:00Z"
    assert [js.when(x) for x in (None, "", "yesterday", "12", "1999-01-01T00:00:00Z", "99999999999999999")] == [None] * 6
    assert js.slug("Jane Doe") == "jane-doe" and js.slug(" Kitchen / Bar #2 ") == "kitchen-bar-2" and js.slug("") == js.slug(None) == "none"


def test_the_setting_names_the_store(tmp_path, monkeypatch):
    monkeypatch.delenv("JOB_STORE", raising=False)
    assert js.open_store() is None                                           # not set: off
    st = js.open_store(f"dir:{tmp_path / 'r'}")
    assert isinstance(st.b, js.DirBackend) and js.open_store(f"dir:{tmp_path / 'r'}") is st
    for bad in ("folder", "dir:", "blob:", "blob:https://account.example", "s3:bucket"):
        with pytest.raises(js.StoreError, match="JOB_STORE"):
            js.open_store(bad)
    with pytest.raises(js.StoreError):
        st.b.read("../outside.json")                                         # never a path out of the store


# ---------------------------------------------------------------------------------------------------------------------
# the link through the store
# ---------------------------------------------------------------------------------------------------------------------
L_TOP = dict(pts=[(0, 0), (96, 0), (96, 60), (70.5, 60), (70.5, 25.5), (0, 25.5)], colors="rrgggg", radius={3: 0.25, 4: 0.5, 5: 0.25})
VANITY = dict(pts=syn.rect(0, 0, 60, 22), colors="ggrr", radius={1: 0.25})
STRIP = dict(pts=syn.rect(0, 30, 60, 4), colors="grrr")


def shaped(folder, pieces, name):
    os.makedirs(str(folder), exist_ok=True)
    path = synthetic.shaped(str(folder), pieces, name=name)
    return os.path.basename(path), open(path, "rb").read(), tc.to_dict(tc.run(path))


def test_the_link_opens_only_the_templates_that_can_fit(store, tmp_path):
    store.store_templates([item(shaped(tmp_path / "1", [L_TOP], "demo - kitchen"))], dict(MAIL, message_id="1"), BY)
    store.store_templates([item(shaped(tmp_path / "2", [VANITY, STRIP], "jane roe - master"))], dict(MAIL, message_id="2"), BY)
    store.store_templates([item(shaped(tmp_path / "3", [STRIP], "someone else - bath"))], dict(MAIL, message_id="3"), BY)
    job = syn.Job(name="Demo slab", slab=syn.scan(150, 90),
                  pieces=[syn.Piece([(x + 10, y + 10) for x, y in L_TOP["pts"]], radius=L_TOP["radius"]), syn.Piece(syn.rect(10, 75, 60, 4))])
    prog, lay_path = syn.write(str(tmp_path), job)
    shapes = link.shapes_of(layout.read(lay_path))
    assert [s[3] for s in shapes] == [False, True]                           # the L top, and a plain strip
    picked = store.templates_for(shapes, "Demo slab")
    assert [t["facts"]["job"]["name"] for t in picked] == ["demo - kitchen"]  # the strip alone opens no template
    assert picked[0]["received"] == "2026-01-04T14:30:00Z"
    res = cnc_check.check(prog, lay_path, templates=picked)
    assert res["st"].by_label("A").match.template.name == "demo - kitchen" and res["st"].by_label("B").match is None
    # with the customer's name in the program's name the strip's template is opened too
    named = store.templates_for(shapes, "Jane Roe master and Demo slab")
    assert sorted(t["facts"]["job"]["name"] for t in named) == ["demo - kitchen", "jane roe - master"]
    assert store.templates_for([(10.0, 5.0, 2.0, False)], "Demo slab") == []
    # ... and with them, how many templates the index holds in all: the CNC report says that number
    few, total = store.candidates([list(s) for s in shapes], "Demo slab")    # the shapes as JSON gives them back
    assert [t["source"] for t in few] == [t["source"] for t in picked] and total == 3


def test_a_seamed_top_has_a_line_per_part_and_the_drawings_of_one_email_come_together(store, tmp_path):
    """Task 58: the index has a line per part of a top cut at the templater's seams, so the link picks its template for
    either part alone; and the CNC check gets every drawing of the email that drawing came in (the job block), each
    with the email's subject and key."""
    os.makedirs(str(tmp_path / "s"))
    seam_path = synthetic.seam_top(str(tmp_path / "s"))
    seam = (os.path.basename(seam_path), open(seam_path, "rb").read(), tc.to_dict(tc.run(seam_path)))
    bath = shaped(tmp_path / "b", [VANITY], "demo - bath")
    other = shaped(tmp_path / "o", [STRIP], "someone else - bath")
    store.store_templates([item(seam), item(bath)], dict(MAIL, subject="Demo kitchen and bath", message_id="m-7"), BY)
    store.store_templates([item(other)], dict(MAIL, subject="Someone else", message_id="m-8"), BY)
    idx = store.index()
    sha = lambda d: __import__("hashlib").sha256(d[1]).hexdigest()           # noqa: E731
    parts = [r for r in idx["pieces"] if r.get("part_of")]
    assert [(r["template"], r["notch"], r["size"]) for r in parts] == [(sha(seam), 0.0, [48.0, 25.5]), (sha(seam), 0.0, [48.0, 25.5])]
    assert {r["template"]: r["mail"] for r in idx["templates"]} == {sha(seam): "m-7", sha(bath): "m-7", sha(other): "m-8"}
    # the program cuts one part of the seamed top: its template comes with the other drawing of the same email
    job = syn.Job(name="Demo slab", slab=syn.scan(150, 90),
                  pieces=[syn.Piece([(x + 10, y + 10) for x, y in [(0, 0), (48, 0), (48, 3), (33, 3), (33, 23), (48, 23), (48, 25.5), (0, 25.5)]])])
    prog, lay_path = syn.write(str(tmp_path), job)
    shapes = [list(s) for s in link.shapes_of(layout.read(lay_path))]
    got, _ = store.candidates(shapes, "Demo slab")
    assert sorted(t["facts"]["job"]["name"] for t in got) == ["demo - bath", "demo - kitchen seam"]
    assert {t["mail"] for t in got} == {"m-7"} and {t["subject"] for t in got} == {"Demo kitchen and bath"}
    res = cnc_check.check(prog, lay_path, templates=got)
    assert res["st"].by_label("A").match.piece.name == 'top 96" × 25 1/2" (part 1 of 2, at the seams)'
    (j,) = res["job"].jobs
    assert j["lines"][0] == "The templater's email of Jan 4 (Demo kitchen and bath): 2 tops." and sorted(j["todo"]) == [
        'bath 60" × 22"', 'kitchen seam 96" × 25 1/2", part 2 of 2']


def test_a_template_of_the_templaters_emails_is_marked_and_only_those_count(store, tmp_path):
    kitchen, bath, strip = (shaped(tmp_path / "1", [L_TOP], "demo - kitchen"), shaped(tmp_path / "2", [VANITY, STRIP], "jane roe - master"),
                            shaped(tmp_path / "3", [STRIP], "someone else - bath"))
    sha = lambda d: __import__("hashlib").sha256(d[1]).hexdigest()           # noqa: E731
    store.store_templates([item(kitchen)], dict(MAIL, message_id="1"), BY, route="check-json", mark=True)
    store.store_templates([item(bath)], dict(MAIL, message_id="2"), BY, route="made by hand")            # cannot say so: not marked
    rec = store.get(f"templates/{sha(kitchen)}.json")
    assert (rec["mine"], rec["mine_by"], rec["mine_since"]) == (True, "check-json", "2026-01-05T14:00:00Z")
    assert "mine" not in store.get(f"templates/{sha(bath)}.json")
    idx = store.index()
    assert {r["template"]: r["mine"] for r in idx["pieces"]} == {sha(kitchen): True, sha(bath): False}
    assert idx["templates"] == [dict(template=sha(kitchen), job="demo - kitchen", customer="demo", received="2026-01-04T14:30:00Z", mine=True,
                                     mail="1", crm=None),               # Task 58: the email it came in (its Gmail id); Task 63: Moraware's name
                                dict(template=sha(bath), job="jane roe - master", customer="jane roe", received="2026-01-04T14:30:00Z", mine=False,
                                     mail="2", crm=None)]
    changed = store.get("state/templates.json")["changed"]
    assert changed == "2026-01-05T14:00:00.000000Z"
    # the customers a program can be told by: of the templates that count, of the last 90 days
    assert store.customers(idx, 90) == ["demo"] and store.customers(idx, 90, mine=False) == ["demo", "jane roe"]
    store.time = datetime(2026, 4, 5, 14, 0, 0, tzinfo=timezone.utc)         # 91 days after the email
    assert store.customers(idx, 90) == []
    store.time = datetime(2026, 1, 6, 8, 0, 0, tzinfo=timezone.utc)
    # the link asks only among the templates that count, and counts only those
    prog, lay_path = syn.write(str(tmp_path), syn.Job(name="Demo slab", slab=syn.scan(150, 90), pieces=[
        syn.Piece([(x + 10, y + 10) for x, y in L_TOP["pts"]], radius=L_TOP["radius"]), syn.Piece(syn.rect(10, 75, 60, 22))]))
    shapes = link.shapes_of(layout.read(lay_path))
    assert ([t["facts"]["job"]["name"] for t in store.candidates(shapes, "Demo slab")[0]], store.candidates(shapes, "Demo slab")[1]) == \
        (["demo - kitchen", "jane roe - master"], 2)
    assert ([t["facts"]["job"]["name"] for t in store.candidates(shapes, "Demo slab", mine=True)[0]], store.candidates(shapes, "Demo slab", mine=True)[1]) == \
        (["demo - kitchen"], 1)
    # the same template again, by a route that says so: marked from then on; the mark is never taken away
    store.store_templates([item(bath)], dict(MAIL, message_id="2"), BY, route="cnc/templates", mark=True)
    store.store_templates([item(kitchen)], dict(MAIL, message_id="1"), BY, route="made by hand")
    assert store.get(f"templates/{sha(bath)}.json")["mine_by"] == "cnc/templates" and store.get(f"templates/{sha(kitchen)}.json")["mine"] is True
    assert store.get("state/templates.json")["changed"] == "2026-01-06T08:00:00.000000Z" and all(t["mine"] for t in store.index()["templates"])
    # the templates stored before the mark existed: marked in one go, and a second go changes nothing
    store.store_templates([item(strip)], dict(MAIL, message_id="3"), BY)
    assert store.mark_all("marked by hand") == 1 and store.get(f"templates/{sha(strip)}.json")["mine_by"] == "marked by hand"
    before = {p: store.b.read(p)[0] for p in store.b.names("") if not p.startswith("events/")}
    assert store.mark_all("marked by hand") == 0
    assert {p: store.b.read(p)[0] for p in store.b.names("") if not p.startswith("events/")} == before
    assert len(store.index()["templates"]) == 3 and all(r["mine"] for r in store.index()["pieces"])


def test_the_index_keeps_each_templates_customer_name_in_moraware(store, tmp_path):
    """Task 63: the customer's name in Moraware, when the email was matched to one job there, is the shop's customer too
    (the templater wrote "jane r"; Moraware has "Jane Roesmith", and so may the CNC programmer's file name)."""
    kitchen, bath = shaped(tmp_path / "1", [L_TOP], "jane r - kitchen"), shaped(tmp_path / "2", [VANITY, STRIP], "jane r - bath")
    store.store_templates([dict(item(kitchen), crm=dict(status="match", name="Jane  Roesmith", job_id=7))], dict(MAIL, message_id="1"), BY,
                          route="check-json", mark=True)
    store.store_templates([dict(item(bath), crm=dict(status="no sure match", name="Jane Other"))], dict(MAIL, message_id="2"), BY,
                          route="check-json", mark=True)
    idx = store.index()
    assert {t["job"]: t["crm"] for t in idx["templates"]} == {"jane r - kitchen": "Jane Roesmith", "jane r - bath": None}
    assert store.crm_names(idx, 90) == ["Jane Roesmith"] and store.customers(idx, 90) == ["jane r"]
    assert store.rebuild_index()["templates"] == idx["templates"]                  # the same when made again from the records
    store.time = datetime(2026, 4, 5, 14, 0, 0, tzinfo=timezone.utc)                # 91 days after the email
    assert store.crm_names(store.index(), 90) == []


def test_an_index_from_before_the_mark_picks_nothing_that_counts_until_it_is_made_again(store, tmp_path):
    store.store_templates([item(shaped(tmp_path / "1", [L_TOP], "demo - kitchen"))], dict(MAIL, message_id="1"), BY, mark=True)
    old = store.get("index/pieces.json")
    del old["templates"]
    for row in old["pieces"]:
        del row["mine"]
    store.b.write("index/pieces.json", js._dump(old))                         # as the store wrote it before
    shapes = [(L_TOP_AREA, 96.0, 60.0, False)]
    assert store.candidates(shapes, "x", mine=True) == ([], 0) and len(store.candidates(shapes, "x")[0]) == 1
    assert store.customers(store.index(), 90) == []
    # a template stored meanwhile does not make half a list of templates
    store.store_templates([item(shaped(tmp_path / "2", [VANITY], "jane roe - master"))], dict(MAIL, message_id="2"), BY, mark=True)
    assert "templates" not in store.get("index/pieces.json")
    store.rebuild_index()
    assert len(store.candidates(shapes, "x", mine=True)[0]) == 1 and store.customers(store.index(), 90) == ["demo", "jane roe"]


# ---------------------------------------------------------------------------------------------------------------------
# the service
# ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)
    monkeypatch.delenv("JOB_STORE", raising=False)
    monkeypatch.delenv("MORAWARE_BRIDGE_URL", raising=False)
    svc._store_seen.update(at=None, spec=None, state="off")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    return TestClient(svc.app)


@pytest.fixture
def record(tmp_path, monkeypatch):
    """The job record on, in a folder."""
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    return js.open_store()


def body_of(path, **fields):
    return dict(fields, files=[dict(name=os.path.basename(path), content_base64=base64.b64encode(open(path, "rb").read()).decode())])


def post_json(client, route, body, key=KEY):
    return client.post(route, json=body, headers={"X-Api-Key": key} if key else {})


def test_with_the_store_off_the_answer_is_as_before(client, tmp_path):
    r = post_json(client, "/check-json", body_of(synthetic.vanity(str(tmp_path)), subject="Demo vanity"))
    assert r.status_code == 200 and "store" not in r.json()
    assert client.get("/health").json() == {"ok": True, "version": tc.VERSION, "commit": None, "cnc_version": cnc_check.CNC_VERSION, "store": "off",
                                            "orchestrator": "no key", "moraware": "off"}


def test_a_check_writes_its_drawings_into_the_job_record(client, record, tmp_path):
    path = synthetic.vanity(str(tmp_path))
    off = None
    with pytest.MonkeyPatch.context() as mp:                                 # the same request with the store off
        mp.delenv("JOB_STORE")
        off = post_json(client, "/check-json", body_of(path, subject="Demo vanity", thread_id="t-1", message_id="m-1")).json()
    r = post_json(client, "/check-json", body_of(path, subject="Demo vanity", thread_id="t-1", message_id="m-1", received_at="2026-01-04T14:30:00Z"))
    assert r.status_code == 200
    on = r.json()
    assert on.pop("store") == dict(ok=True, files=1, new_files=1, templates=1, new=1, changed=0)
    assert json.dumps(on, sort_keys=True) == json.dumps(off, sort_keys=True)  # the rest of the answer: what it is without the store
    (rec,) = record.templates()
    assert rec["names"] == ["demo - vanity_Exploded View.dxf"] and rec["by"] == f"template-check {tc.VERSION}"
    assert rec["emails"] == [dict(subject="Demo vanity", thread_id="t-1", message_id="m-1", received_at="2026-01-04T14:30:00Z")]
    assert rec["received"] == "2026-01-04T14:30:00Z" and rec["facts"] == tc.facts(tc.run(path))                 # Task 30's facts
    assert record.file(rec["sha256"]) == open(path, "rb").read()
    # the multipart route stores too, and the same drawing again is nothing new
    r = client.post("/check", files=[("files", (os.path.basename(path), open(path, "rb").read(), "application/octet-stream"))],
                    data=dict(subject="Demo vanity", thread_id="t-1", message_id="m-1"), headers={"X-Api-Key": KEY})
    assert r.json()["store"] == dict(ok=True, files=1, new_files=0, templates=1, new=0, changed=0)
    assert client.get("/health").json()["store"] == "ok"


def whole(folder):
    """Every file under a folder with its bytes."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}


@pytest.mark.parametrize("known", [False, True])
def test_a_check_that_is_not_to_be_stored_leaves_the_record_as_it_is(client, record, tmp_path, known):
    """Task 84: "store": false. An email of last summer goes through the live service as a test: the same answer, but no template, no event, nothing
    at all in the job record, also when the drawing lies there already. Anything but true and false is refused: it is never stored by a slip."""
    path = synthetic.vanity(str(tmp_path))
    body = body_of(path, subject="Demo vanity", email_text="Two people.", message_id="m-1", received_at="2026-01-04T14:30:00Z")
    if known:
        assert post_json(client, "/check-json", body).json()["store"]["new"] == 1
    before = whole(tmp_path / "record") if known else {}
    r = post_json(client, "/check-json", dict(body, subject="Demo vanity again", store=False))
    assert r.status_code == 200 and "store" not in r.json()
    assert (whole(tmp_path / "record") if (tmp_path / "record").exists() else {}) == before and bool(before) == known
    stored = post_json(client, "/check-json", dict(body, subject="Demo vanity again", store=True)).json()
    assert stored.pop("store")["ok"] and json.dumps(stored, sort_keys=True) == json.dumps(r.json(), sort_keys=True)
    now = whole(tmp_path / "record")
    assert now != before
    for wrong in ("false", 0, None, []):
        r = post_json(client, "/check-json", dict(body, store=wrong))
        assert r.status_code == 400 and r.json()["detail"] == "'store' must be true or false"
    r = post_json(client, "/cnc/templates", dict(body, store=False))
    assert r.status_code == 400 and whole(tmp_path / "record") == now


def test_a_test_email_is_stored_too(client, record, tmp_path):
    body = body_of(synthetic.vanity(str(tmp_path)), subject="Demo vanity",
                   email=dict(mode="test", **{"from": "shop@example.com"}, test_to="me@example.com"))
    r = post_json(client, "/check-json", body)
    assert r.status_code == 200 and r.json()["email"]["mode"] == "test" and r.json()["store"]["new"] == 1


def test_a_date_that_is_no_date_never_fails_a_check(client, record, tmp_path):
    path = synthetic.vanity(str(tmp_path))
    for bad in ("yesterday", ["2026"], {"a": 1}, True):
        r = post_json(client, "/check-json", body_of(path, subject="Demo vanity", message_id="m-1", received_at=bad))
        assert r.status_code == 200 and r.json()["store"]["ok"]
    (rec,) = record.templates()
    assert rec["received_from"] == "stored" and rec["emails"][0]["received_at"] is None
    r = post_json(client, "/check-json", body_of(path, subject="Demo vanity", message_id="m-1", received_at=1767537000000))    # as a number
    assert r.status_code == 200 and record.templates()[0]["received"] == "2026-01-04T14:30:00Z"


class Broken:
    def store_templates(self, *a, **kw):
        raise js.StoreError("the store could not be written (ServiceRequestError)")

    def ping(self):
        raise js.StoreError("the store could not be read (ServiceRequestError)")


def test_a_store_that_fails_never_fails_the_check(client, tmp_path, monkeypatch, caplog):
    path = synthetic.vanity(str(tmp_path))
    off = post_json(client, "/check-json", body_of(path, subject="Demo vanity")).json()
    monkeypatch.setenv("JOB_STORE", "blob:https://account.example/records")
    monkeypatch.setattr(js, "open_store", lambda spec=None: Broken())
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        r = post_json(client, "/check-json", body_of(path, subject="Demo vanity"))
    assert r.status_code == 200
    on = r.json()
    assert on.pop("store") == dict(ok=False, error="the store could not be written (ServiceRequestError)")
    assert json.dumps(on, sort_keys=True) == json.dumps(off, sort_keys=True)
    assert any("store: failed" in m and "StoreError" in m for m in caplog.messages)                       # counted in the log
    assert client.get("/health").json()["store"] == "error"
    # a setting that names no store, and a fault nobody foresaw: said, and the check still goes out
    monkeypatch.setattr(js, "open_store", lambda spec=None: (_ for _ in ()).throw(js.StoreError("the setting JOB_STORE is neither ...")))
    assert post_json(client, "/check-json", body_of(path)).json()["store"]["ok"] is False
    monkeypatch.setattr(js, "open_store", lambda spec=None: (_ for _ in ()).throw(RuntimeError("secret detail")))
    assert post_json(client, "/check-json", body_of(path)).json()["store"] == dict(ok=False, error="the job record could not be written (RuntimeError)")


def test_a_slow_store_does_not_hold_the_check_up(client, tmp_path, monkeypatch):
    path = synthetic.vanity(str(tmp_path))
    t0 = time.monotonic()
    post_json(client, "/check-json", body_of(path))
    plain = time.monotonic() - t0
    release = threading.Event()

    class Slow:
        def store_templates(self, *a, **kw):
            release.wait(60)
            return dict(files=0, new_files=0, templates=0, new=0, changed=0, bytes=0, seconds=0)
    monkeypatch.setenv("JOB_STORE", "blob:https://account.example/records")
    monkeypatch.setattr(js, "open_store", lambda spec=None: Slow())
    monkeypatch.setattr(svc, "STORE_BUDGET_S", 1.0)
    assert svc.store_drawings.__defaults__[0] == 5.0                         # what it gets in the service: 5 seconds
    try:
        t0 = time.monotonic()
        stored = svc.store_drawings([("a.dxf", b"x", None)], dict(subject=None), "check", budget=svc.STORE_BUDGET_S)
        waited = time.monotonic() - t0
        assert stored == dict(ok=False, error="the job record took more than 1 s") and 0.9 < waited < 3.0
        monkeypatch.setattr(svc.store_drawings, "__defaults__", (1.0, None, None, None, None))       # budget, site, crm, notes, drawn_by
        t0 = time.monotonic()
        r = post_json(client, "/check-json", body_of(path))
        assert r.status_code == 200 and r.json()["store"]["ok"] is False and time.monotonic() - t0 < plain + 1.0 + 3.0
    finally:
        release.set()


def test_cnc_templates_stores_and_does_nothing_else(client, record, tmp_path, monkeypatch):
    path = synthetic.kitchen_tall(str(tmp_path))
    assert post_json(client, "/cnc/templates", body_of(path), key=None).status_code == 401
    assert post_json(client, "/cnc/templates", body_of(path), key=KEY + "x").status_code == 401
    called = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")                     # the review is on: it must not be called
    monkeypatch.setattr(ai, "run", lambda *a, **kw: called.append("review"))
    monkeypatch.setattr(svc, "markup_pictures", lambda *a, **kw: called.append("pictures"))
    body = body_of(path, subject="Demo kitchen", thread_id="t-9", message_id="m-9", received_at="2026-01-02T10:00:00Z")
    body["files"].append(dict(name="photo.jpg", content_base64=base64.b64encode(b"not a photo").decode()))
    r = post_json(client, "/cnc/templates", body)
    assert r.status_code == 200 and called == []
    out = r.json()
    assert sorted(out) == ["cnc_version", "files", "ignored", "store", "version"] and out["ignored"] == ["photo.jpg"]
    assert out["store"] == dict(ok=True, files=1, new_files=1, templates=1, new=1, changed=0)
    assert [(f["name"], f["ok"], f["job"]["type"]) for f in out["files"]] == [("demo - kitchen behind_Exploded View.dxf", True, "kitchen")]
    (rec,) = record.templates()
    assert rec["received"] == "2026-01-02T10:00:00Z" and len(rec["facts"]["black_outlines"]) == 1
    events = [json.loads(ln) for ln in record.b.read(record.b.names("events/")[0])[0].decode().splitlines()]
    assert [(e["what"], e.get("route")) for e in events[:2]] == [("file stored", "cnc/templates"), ("template stored", "cnc/templates")]
    assert post_json(client, "/cnc/templates", body).json()["store"]["new"] == 0          # again: nothing new


@pytest.mark.parametrize("templater", [None, "Sam"])
def test_cnc_templates_reads_each_drawing_beside_the_others_of_its_email(client, record, tmp_path, templater):
    """Task 80: an island and its two waterfalls in three drawings of one email, the templater's or another one's: every joint has its two sides."""
    paths = synthetic.island_in_three(str(tmp_path))
    body = body_of(paths[0], subject="Demo kitchen", **(dict(templater=templater) if templater else {}))
    body["files"] = [f for p in paths for f in body_of(p)["files"]]
    out = post_json(client, "/cnc/templates", body).json()
    assert [f["counts"]["WARNING"] for f in out["files"]] == [0, 0, 0]
    assert sorted(p["kind"] for r in record.templates() for p in r["facts"]["pieces"]) == ["top", "waterfall", "waterfall"]


def test_cnc_templates_says_when_there_is_no_store_or_it_cannot_be_written(client, tmp_path, monkeypatch):
    path = synthetic.vanity(str(tmp_path))
    r = post_json(client, "/cnc/templates", body_of(path))
    assert r.status_code == 503 and "JOB_STORE" in r.json()["detail"]
    monkeypatch.setenv("JOB_STORE", "blob:https://account.example/records")
    monkeypatch.setattr(js, "open_store", lambda spec=None: Broken())
    r = post_json(client, "/cnc/templates", body_of(path))
    assert r.status_code == 502 and r.json()["detail"] == "the job record could not be written: the store could not be written (ServiceRequestError)"
    assert post_json(client, "/cnc/templates", dict(files=[])).status_code == 400


def test_the_services_routes_mark_the_templates_they_store(client, record, tmp_path):
    """Every route of the service carries the templater's emails to the shop: what it stores counts for the CNC check."""
    for folder in ("a", "b"):
        os.makedirs(str(tmp_path / folder))
    post_json(client, "/check-json", body_of(synthetic.vanity(str(tmp_path / "a")), subject="Demo vanity"))
    post_json(client, "/cnc/templates", body_of(synthetic.vanity(str(tmp_path / "b"), name="jane roe - master"), subject="Jane Roe"))
    marks = sorted((r["job"]["name"], r["mine"], r["mine_by"]) for r in record.templates())
    assert [m[1:] for m in marks] == [(True, "check-json"), (True, "cnc/templates")]
    assert [t["mine"] for t in record.index()["templates"]] == [True, True] and record.get("state/templates.json")["changed"]


def test_the_log_names_no_file_and_no_customer(client, record, tmp_path, monkeypatch, caplog):
    path = synthetic.vanity(str(tmp_path), name="jane roe - master")
    with caplog.at_level(logging.DEBUG):
        post_json(client, "/check-json", body_of(path, subject="Jane Roe master bath"))
        post_json(client, "/cnc/templates", body_of(path, subject="Jane Roe master bath"))
        monkeypatch.setattr(js, "open_store", lambda spec=None: Broken())
        post_json(client, "/check-json", body_of(path, subject="Jane Roe master bath"))
    text = "\n".join(caplog.messages).lower()
    assert "store: 1 file(s), 1 new, 1 template record(s), 1 new, 0 changed" in text and "store: failed" in text
    for word in ("jane", "roe", "master", "exploded", ".dxf"):
        assert word not in text, word


def test_health_asks_the_store_once_a_minute(client, record, monkeypatch):
    asked = []
    monkeypatch.setattr(js.Store, "ping", lambda self: asked.append(1))
    assert [client.get("/health").json()["store"] for _ in range(3)] == ["ok"] * 3 and len(asked) == 1
    svc._store_seen["at"] -= svc.STORE_ASK_S + 1                             # a minute later
    assert client.get("/health").json()["store"] == "ok" and len(asked) == 2
    assert sorted(client.get("/health").json()) == ["cnc_version", "commit", "moraware", "ok", "orchestrator", "store", "version"]      # nothing else about the store
