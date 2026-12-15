"""Tests of the sink against the back wall after the job reader (service/sink_wall.py, Task 37 and Task 45): bare studs
in a photo bring one question to the templater, as a confirmation, and change nothing else (the wall is where he drew
it); the job record keeps what the reader saw, for the CNC check. Made-up drawings and a fake API only (tests/test_review.py's SplitFake)."""
import copy
import json
import os
import sys
from pathlib import Path

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import synthetic  # noqa: E402
from service import review, sink_wall  # noqa: E402
from service import store as js  # noqa: E402
from test_checker import WALL_KITCHEN  # noqa: E402
from test_review import SplitFake, env, jpeg, judging, post, reading, split, use  # noqa: E402,F401

STUDS = dict(on_wall="not known", bare_studs=True, sheetrock_allowed=False, photo="P1")
QUESTION = "The photos show bare studs (P1): you allowed the usual 1/2\" for the sheetrock, right?"


def a_file(back=5.9, ok=True, limit=5.75, room="kitchen", warned=False):
    """A checked drawing as the service holds it: one sink judged against the wall (R3w)."""
    findings = []
    if warned:
        findings.append(dict(id="F1", rule="R3", severity="WARNING", piece='96" top', label="A1",
                             title=f'{back}" from the wall to the back of the sink cut-out: under 5 3/4" (kitchen, a stone splash assumed) (R3w)',
                             lines=["From the wall ..."], at=[38.0, 13.9], email=dict(row="Sink", note='**5 1/2"** from the wall: under **5 3/4"** (splash assumed)',
                                                                                     edge=None, many=None, label=True)))
    return dict(name="demo - kitchen_Exploded View.dxf", ok=True, findings=findings, counts=dict(CRITICAL=0, WARNING=len(findings)),
                sink_walls=[dict(piece='96" top', cutout="sink cut-out", kind="sink", back=back, room=room, room_how="a kitchen job",
                                 behind=None, how="nothing says", limit=limit, ok=ok, at=[38.0, 13.9])])


def a_review(sink=STUDS, questions=("Where does the dishwasher go?",), ok=True):
    return dict(ok=ok, status="ok" if ok else "failed", questions=list(questions), sink_wall=dict(sink) if sink else None)


def test_bare_studs_ask_the_templater_to_confirm_and_change_nothing_else():
    """Task 45 (the shop, 2026-12-15: the templater always allows the 1/2" of the sheetrock): the wall stays where he
    drew it; the question, a confirmation, goes first."""
    f, rev = a_file(back=5.5, ok=False, warned=True), a_review(questions=["Was the wall board off when you templated?", "a", "b"])
    before = copy.deepcopy(f)
    out = sink_wall.apply([f], rev)
    assert out == dict(studs=True, sinks=1, added=0, question=QUESTION)
    assert f == before                                                    # no finding added, none changed
    assert rev["questions"] == [QUESTION, "a", "b"]                    # the AI's own wall-board question goes: the code's stands
    f, rev = a_file(back=5.9), a_review()
    assert sink_wall.apply([f], rev)["added"] == 0 and f["findings"] == [] and rev["questions"] == [QUESTION, "Where does the dishwasher go?"]


@pytest.mark.parametrize("sink,ok", [(dict(STUDS, sheetrock_allowed=True), True), (dict(STUDS, bare_studs=False), True), (None, True),
                                     (STUDS, False)])
def test_nothing_changes_without_bare_studs_or_once_the_sheetrock_is_allowed_for(sink, ok):
    f, rev = a_file(back=5.9), a_review(sink=sink, ok=ok)
    before = copy.deepcopy((f, rev))
    assert sink_wall.apply([f], rev)["studs"] is False and (f, rev) == before


def test_the_gate_keeps_bare_studs_only_with_a_photo_that_was_sent():
    rejected = []

    def reject(item, reason, text=None):
        rejected.append((item, reason))
    photos = [dict(id="P1", name="wall.jpg")]
    assert review.check_sink_wall(dict(on_wall="tile", bare_studs=True, sheetrock_allowed=False, photo="P1"), photos, reject) == dict(
        on_wall="tile", bare_studs=True, sheetrock_allowed=False, photo="P1")
    assert review.check_sink_wall(dict(on_wall="marble", bare_studs=True, sheetrock_allowed="yes", photo="P7"), photos, reject) == dict(
        on_wall="not known", bare_studs=False, sheetrock_allowed=False, photo=None)
    assert rejected == [("sink_wall", "bare studs named with no photo that was sent")]
    assert review.check_sink_wall(None, photos, reject) == dict(on_wall="not known", bare_studs=False, sheetrock_allowed=False, photo=None)


def test_the_job_record_keeps_what_the_reader_saw_and_gives_it_to_the_cnc_check(tmp_path):
    st = js.Store(js.DirBackend(tmp_path / "record"))
    import template_check as tc
    os.makedirs(str(tmp_path / "t"))
    path = synthetic.shaped(str(tmp_path / "t"), [WALL_KITCHEN], (), "demo - kitchen")
    res = tc.to_dict(tc.run(path))
    item = dict(name="demo - kitchen_Exploded View.dxf", data=Path(path).read_bytes(), result=res, site=STUDS)
    st.store_templates([item], dict(subject="demo"), by="template-check test", route="check", mark=True)
    (rec,) = st.templates()
    assert rec["site"] == STUDS and rec["site_at"]
    shapes = [[round(r["area"], 4), r["size"][0], r["size"][1], False] for r in res["facts"]["pieces"]]
    (t,), _ = st.candidates(shapes, "demo kitchen", mine=True)
    assert t["site"] == STUDS
    from cnc import template
    assert template.from_data(t).site == STUDS and template.from_data(t["facts"]).site is None
    # the same drawing again with no reading (the review was off): what was seen stays; a new reading replaces it
    st.store_templates([dict(item, site=None)], dict(subject="demo"), by="template-check test", route="check", mark=True)
    assert st.templates()[0]["site"] == STUDS
    st.store_templates([dict(item, site=dict(STUDS, sheetrock_allowed=True))], dict(subject="demo"), by="template-check test", route="check", mark=True)
    assert st.templates()[0]["site"]["sheetrock_allowed"] is True


def test_through_the_service_bare_studs_bring_the_question_and_the_record_and_no_warning(split, monkeypatch, tmp_path):
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    os.makedirs(str(tmp_path / "t"))
    kitchen = synthetic.shaped(str(tmp_path / "t"), [dict(WALL_KITCHEN, sinks=[(23, 5.9, 30, 16, 1.0)])], (), "demo - kitchen")
    fake = use(monkeypatch, SplitFake(dict(
        reader=reading(sink_wall=dict(on_wall="not known", bare_studs=True, sheetrock_allowed=False, photo="P1")),
        reviewer=judging(questions_for_templater=["Is the wall board going back on before the install?", "Which side is the dishwasher on?"]))))
    body = post([kitchen, ("wall.jpg", jpeg(1200, 900))], subject="Demo kitchen", email_text="kitchen").json()
    assert fake.roles() == ["reader", "reviewer"] and body["review"]["ok"]
    assert body["review"]["sink_wall"] == dict(on_wall="not known", bare_studs=True, sheetrock_allowed=False, photo="P1")
    (f,) = body["files"]
    assert [x for x in f["findings"] if "(R3w" in x["title"]] == []        # 5 7/8" from the wall as drawn: fine (Task 45)
    assert body["review"]["questions"] == [QUESTION, "Which side is the dishwasher on?"]
    assert "you allowed the usual 1/2" in body["telegram_html"] and "5 3/8" not in body["email"]["text"]
    (rec,) = js.open_store().templates()
    assert rec["site"] == dict(on_wall="not known", bare_studs=True, sheetrock_allowed=False, photo="P1")
