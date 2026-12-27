"""What the templater writes in a template's thread after its drawings (Task 86): POST /templates/note, his words in the job record, what they change there
and what they never do, the CNC check before and after them, and what its agent is given (the shop, 2026-12-26: "Agent can still scan for future messages
[...] and yes agent must pass this info along to next agnet cnc"). Made-up drawings, programs and words only."""
import base64
import hashlib
import json
import logging
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from service import app as svc  # noqa: E402
from service import later, orchestrator  # noqa: E402
from service import store as js  # noqa: E402
from test_cnc_templates import L_TOP, laid  # noqa: E402
from test_inbox import KEY, decided, program, sorting, world  # noqa: E402, F401

BY = f"template-check {tc.VERSION}"
FIRST = "Two people, first floor."                                                 # what he wrote with the drawings
T0, T1, T2, T3 = (f"2026-01-05T{h}:00:00Z" for h in ("14", "15", "16", "17"))
JOB = dict(area="kitchen", type="kitchen", name="demo - kitchen", customer="demo")
CRM = dict(status="match", name="Demo", list="Production", strength="strong", forms=[dict(room="Kitchen", backsplash="Full Height")])


@pytest.fixture(autouse=True)
def _alone(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "TEMPLATER_NAME", "MORAWARE_BRIDGE_URL"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    return TestClient(svc.app)


@pytest.fixture
def record(tmp_path, monkeypatch):
    """The job record on, in a folder."""
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    return js.open_store()


def near(folder, name="demo - kitchen", right=1.4375, **kw):
    """A run with a customer's sink whose cut-out stands `right` from the right panel of its cabinet."""
    os.makedirs(str(folder), exist_ok=True)
    return synthetic.sink_fit(str(folder), box=24.0 + 3.0 + right, cut=24.0, shift=(3.0 - right) / 2, lip=None, name=name, **kw)


def keep(store, *paths, text=FIRST, thread="t-1", message="m-1", at=T0, crm=None, **kw):
    """The drawings of one of his emails in the job record, as /check-json stores them. Returns their records' paths."""
    items = []
    for p in paths:
        told = svc.crm_file(Path(p).parent, crm, os.path.basename(p))
        res = tc.to_dict(tc.run(str(p), text, "Demo kitchen", tc.read_crm(str(told)) if told else None, [str(q) for q in paths if q != p]))
        items.append(dict(name=os.path.basename(p), data=Path(p).read_bytes(), result=res, **(dict(crm=crm) if crm else {})))
    kw.setdefault("mark", not kw.get("drawn_by"))
    store.store_templates(items, dict(subject="Demo kitchen", thread_id=thread, message_id=message, received_at=at, text=text), by=BY, route="check-json", **kw)
    return [f"templates/{hashlib.sha256(i['data']).hexdigest()}.json" for i in items]


def note(client, new, *before, at=T1, thread="t-1", message="m-2", words=None, key=KEY, **over):
    """One later message of his, as the workflow sends it: all he wrote in the thread, a form feed between two messages, and this one apart."""
    body = dict(thread_id=thread, message_id=message, received_at=at, subject="Re: Demo kitchen", new_text=new,
                email_text=later.MESSAGE.join([FIRST, *before, new]) if words is None else words)
    body.update(over)
    return client.post("/templates/note", json=body, headers={"X-Api-Key": key} if key else {})


def boxes(rec):
    """The lip and the base as the record's facts have them: [(lip, held)] of each sink."""
    return [(b.get("lip"), b.get("held")) for p in rec["facts"]["pieces"] for b in p["sink_boxes"]]


def sinks(rec):
    """What the record's findings say of a sink's lip and its room: [(level, title)]; the faucet and the center left out."""
    return [(f["severity"], f["title"]) for f in rec["findings"] if f["rule"] == "R3" and "(R3w)" not in f["title"] and "sink center" not in f["title"]]


def whole(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}


# ---------------------------------------------------------------------------------------------------------------------
# his words, as the checker reads them
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("words, lip, held", [
    ("Sink lip 1 1/8", [1.125], None), ("1 1/8, on its base", [1.125], "base"), ("1 1/8, on anchors", [1.125], "anchors"),
    # the answer to "please advise the sink lip: customer's sink. Will it sit on its base?" (the shop, 2026-12-26)
    ("1 1/8, yes", [1.125], "base"), ("1 1/8, no", [1.125], "anchors"), ('1 1/8", Yes.', [1.125], "base"), ("1 1/8 yes it will", [1.125], "base"),
    ("1 1/8, no it won't", [1.125], "anchors"), ("Sink lip 1, yes", [1.0], "base"), ("Kitchen 1 1/8, yes", [1.125], "base"),
    ("Kitchen 1 1/8, yes\nBar 3/4, no", [1.125], "base"), ("1 1/8, yes (kitchen)", [1.125], "base"),
    # what could answer any question, a count, another room, a question of his own, a line he quotes
    ("yes", [], None), ("No", [], None), ("1 1/8", [], None), ("2, yes", [], None), ("2 people, yes", [], None), ("Bar 1 1/8, yes", [], None),
    ("1 1/8, yes?", [1.125], None), ("Overhang 1 1/8, no", [], None), ("> 1 1/8, yes", [], None), ("12/26, yes", [], None), ("Yes, 1 1/8", [], None),
    # two messages: what he wrote later counts more, on what it speaks of
    ("Sink lip 1 in\f1 1/8, yes", [1.125], "base"), ("Sink lip 1 in\fSink lip 1 1/8", [1.125], None), ("Sink lip 1 in\nSink lip 1 1/8", [1.0, 1.125], None),
    ("Sink on anchors\f1 in, on its base", [1.0], "base"), ("Sink lip 1 1/8\fyes", [1.125], None), ("Sink lip 1 in\fThey are home all day", [1.0], None),
    ("Kitchen sink lip 1 in\fBar 3/4, yes", [1.0], None)])
def test_his_answer_in_a_few_words(words, lip, held):
    assert (tc.written_lip(tc.lip_statements(words), [], JOB)["sizes"], tc.held_by(words, [], JOB)[0]) == (lip, held)


def test_a_note_on_the_drawing_answers_no_question():
    """"1 1/8, no" beside a piece is a size of it; a lip typed there names the sink."""
    assert tc.held_statements("1 1/8, yes", typed=True) == [] == tc.lip_statements("1 1/8, no", typed=True)
    assert [s["sizes"] for s in tc.lip_statements("Sink lip 1 1/8", typed=True)] == [[1.125]]


# ---------------------------------------------------------------------------------------------------------------------
# his words, as the record keeps them
# ---------------------------------------------------------------------------------------------------------------------
def said(*pairs):
    return [dict(at=at, text=text) for at, text in pairs]


def test_the_words_a_drawing_came_with():
    """The automation sends all he wrote in the thread as one text, the newest at its end: what is kept already is not kept twice."""
    first = later.with_text(None, "  Two people.\r\n\r\n\r\nSink lip 1 in  ", T0)
    assert first == said((T0, "Two people.\n\nSink lip 1 in")) == later.with_text(first, "Two people.\n\nSink lip 1 in", T1)
    assert later.with_text(first, "Two people.\n\nSink lip 1 in\n\nBar 3/4, on its base", T1) == said((T0, first[0]["text"]), (T1, "Bar 3/4, on its base"))
    assert later.with_text(None, "", T0) == [] == later.with_text(None, None, T0) and later.with_text(first, None, T1) == first
    # a line of its own is another one, though it begins alike
    assert later.with_text(said((T0, "Sink lip 1")), "Sink lip 1 1/8", T1) == said((T0, "Sink lip 1"), (T1, "Sink lip 1 1/8"))


def test_long_words_are_kept_in_pieces_and_twice_the_same():
    """2,000 characters of a message at the most: a long text in pieces of whole paragraphs, of a very long one the end."""
    paragraphs = [f"{n}. " + "word " * 120 for n in range(12)]                    # 600 characters each
    text = "\n\n".join(p.strip() for p in paragraphs)
    kept = later.with_text(None, text, T0)
    assert all(len(e["text"]) <= later.SAID_MAX for e in kept) and "\n\n".join(e["text"] for e in kept) == text and len(kept) == 4
    assert later.with_text(kept, text, T1) == kept
    more = later.with_text(kept, text + "\n\n1 1/8, on its base", T1)
    assert more == kept + said((T1, "1 1/8, on its base"))
    line = "x" * 25_000                                                            # with no paragraph in it, and its end counts
    kept = later.with_text(None, line + "\n\nSink lip 1 in", T0)
    assert sum(len(e["text"]) for e in kept) <= later.TEXT_MAX and kept[-1]["text"].endswith("Sink lip 1 in")
    assert later.with_text(kept, line + "\n\nSink lip 1 in", T1) == kept


def test_a_later_message_finds_its_place():
    """All of the thread is kept, each message with its own time; the same one twice changes nothing."""
    thread = later.MESSAGE.join([FIRST, "Sink lip 1 1/8", "yes"])
    kept, mine = later.with_message(None, thread, "Sink lip 1 1/8", T1, T0, T3)
    assert kept == said((T0, FIRST), (T1, "Sink lip 1 1/8"), (T3, "yes")) and mine == kept[1]                         # the third one's own turn comes
    again, _ = later.with_message(kept, thread, "Sink lip 1 1/8", T1, T0, T3)
    assert again == kept
    kept, mine = later.with_message(kept, thread, "yes", T2, T0, T3)
    assert kept == said((T0, FIRST), (T1, "Sink lip 1 1/8"), (T2, "yes")) and mine == kept[2]
    # out of order: the newest came first, and the thread was read as far as that one
    late, _ = later.with_message(said((T0, FIRST)), thread, "yes", T2, T0, T3)
    assert late == said((T0, FIRST), (T2, "Sink lip 1 1/8"), (T2, "yes"))
    late, mine = later.with_message(late, thread, "Sink lip 1 1/8", T1, T0, T3)
    assert late == kept and mine == kept[1]


def test_two_messages_of_one_second_keep_their_order():
    """Times are kept to the second: the later one of the thread stays the later one, whichever is sent again."""
    one, two = later.MESSAGE.join([FIRST, "Sink lip 1"]), later.MESSAGE.join([FIRST, "Sink lip 1", "Sink lip 1 1/8"])
    kept, _ = later.with_message(None, one, "Sink lip 1", T1, T0, T3)
    kept, _ = later.with_message(kept, two, "Sink lip 1 1/8", T1, T0, T3)
    assert kept == said((T0, FIRST), (T1, "Sink lip 1"), (T1, "Sink lip 1 1/8"))
    for words, new in ((one, "Sink lip 1"), (two, "Sink lip 1 1/8"), (one, "Sink lip 1")):
        again, mine = later.with_message(kept, words, new, T1, T0, T3)
        assert again == kept and mine == dict(at=T1, text=new)


def test_a_message_that_a_check_has_kept_already():
    """A drawing sent again brings all he wrote in one text (T3): the thread takes it apart. When the thread cannot be read, the record is left as it is."""
    one = said((T3, f"{FIRST}\n\nSink lip 1 1/8"))
    kept, mine = later.with_message(one, later.MESSAGE.join([FIRST, "Sink lip 1 1/8"]), "Sink lip 1 1/8", T1, T0, T3)
    assert kept == said((T1, FIRST), (T1, "Sink lip 1 1/8")) and mine == kept[1]
    kept, mine = later.with_message(one, "", "Sink lip 1 1/8", T1, T0, T3)
    assert kept == one and mine is None


def test_the_checker_reads_message_by_message():
    assert later.MESSAGE == tc.MESSAGE
    long = "\n\n".join(["word " * 300] * 3) + "\n\nSink lip 1 in"                                                     # cut short in the record, read in full
    kept, mine = later.with_message(said((T0, FIRST)), later.MESSAGE.join([FIRST, long]), long, T1, T0, T3)
    assert len(kept[1]["text"]) <= later.SAID_MAX and "Sink lip" not in kept[1]["text"]
    text = later.as_read(kept, later.MESSAGE.join([FIRST, long]))
    assert text == f"{FIRST}\n{later.MESSAGE}\n{later.plain(long)}" and tc.lip_statements(text)[0]["message"] == 1
    assert later.as_read(kept, "", mine) == FIRST


# ---------------------------------------------------------------------------------------------------------------------
# the route
# ---------------------------------------------------------------------------------------------------------------------
def test_who_may_call_it_and_with_what(client, tmp_path, monkeypatch):
    assert note(client, "1 1/8", key=None).status_code == 401 == note(client, "1 1/8", key=KEY + "x").status_code
    assert note(client, "1 1/8").status_code == 503                                                                    # no job record
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    head = {"X-Api-Key": KEY}
    for body in (b"not json", b"[1]"):
        assert client.post("/templates/note", content=body, headers=head).status_code == 400
    for over, word in ((dict(thread_id=None), "thread_id"), (dict(thread_id=7), "thread_id"), (dict(new_text="  \n "), "new_text"),
                       (dict(received_at="soon"), "not a time"), (dict(received_at=None), "received_at"), (dict(email_text=["a"]), "email_text")):
        r = note(client, "1 1/8", **over)
        assert r.status_code == 400 and word in r.json()["detail"], over
    assert client.post("/templates/note", content=b"x" * (svc.MAX_FIELD_BYTES + 1), headers=head).status_code == 413
    assert not (tmp_path / "record").exists()                                                                          # nothing was written

    def broken(spec=None):
        raise js.StoreError("the store could not be read (made up)")
    monkeypatch.setattr(js, "open_store", broken)
    r = note(client, "1 1/8")
    assert r.status_code == 503 and "could not be reached" in r.json()["detail"]                                       # the workflow asks again


@pytest.mark.parametrize("new, read, box, left", [
    ("1 1/8, on its base", 'sink lip 1 1/8", on its base', (1.125, "base"), []),                                       # 1 1/4" is enough then
    ("1 1/8, yes\nThanks", 'sink lip 1 1/8", on its base', (1.125, "base"), []),
    ("Sink lip 1 1/8", 'sink lip 1 1/8"', (1.125, None), [("CRITICAL", '2 1/4"'), ("CHECK", "base")]),
    ("1 1/8, no", 'sink lip 1 1/8", on anchors', (1.125, "anchors"), [("CRITICAL", '2 1/4"')]),
    ("The sink sits on its base", "the sink sits on its base", (None, "base"), [("CHECK", "lip")]),
    ("yes", "", (None, None), None), ("They are home all day", "", (None, None), None), ("Bar 1 1/8, yes", "", (None, None), None)])
def test_what_he_writes_later_is_in_the_record(client, record, tmp_path, new, read, box, left):
    """The lip and how the sink is held stand in the facts, an answered question is no longer among the findings, and the words are kept, whatever they say.
    Nothing else of the record changes: not the pieces, not the index, not the list of what is new."""
    (path,) = keep(record, near(tmp_path))
    old, before = record.get(path), whole(tmp_path / "record")
    assert [s for s, _ in sinks(old)] == ["CRITICAL", "CHECK"] and boxes(old) == [(None, None)]
    got = note(client, new).json()
    rec, after = record.get(path), whole(tmp_path / "record")
    assert got == dict(version=tc.VERSION, thread_id="t-1", message_id="m-2", templates=1, changed=1, read=read, telegram_html=got["telegram_html"])
    words = " ".join(new.split())
    assert got["telegram_html"] == f'The templater wrote again · Demo kitchen: "{words}"\n' + (
        f"Read: {read}. The CNC check counts with it." if read else "Kept for the CNC check.")
    assert rec["said"] == said((T0, FIRST), (T1, new))
    assert boxes(rec) == [box]
    if left is None:                                                                                                   # nothing read: his words, and nothing else
        other = "Bar" in new                                                                                           # but what he said of another room
        assert {k for k in rec if rec[k] != old.get(k)} == {"said"} | ({"findings", "words_by", "words_at"} if other else set())
        assert [(f["severity"], f["title"]) for f in rec["findings"]] == [(f["severity"], f["title"]) for f in old["findings"]]
        assert any(f'The email gives the lip of other rooms only: "{new}"' in f["lines"] for f in rec["findings"]) == other
    else:
        assert [s for s, _ in sinks(rec)] == [s for s, _ in left] and all(w in t for (_, w), (_, t) in zip(left, sinks(rec)))
        assert (rec["words_by"], rec["by"]) == (BY, BY) and rec["counts"] == dict(rec["counts"], CRITICAL=sum(f["severity"] == "CRITICAL" for f in rec["findings"]))
    assert [{k: v for k, v in p.items() if k != "sink_boxes"} for p in rec["facts"]["pieces"]] == [
        {k: v for k, v in p.items() if k != "sink_boxes"} for p in old["facts"]["pieces"]]
    changed = {k for k in after if before.get(k) != after[k]}
    assert changed == {path} | {k for k in after if k.startswith("events/")} and set(before) <= set(after)              # no index, no state/templates.json


def test_the_same_message_twice_changes_nothing(client, record, tmp_path):
    keep(record, near(tmp_path))
    first, before = note(client, "1 1/8, on its base").json(), whole(tmp_path / "record")
    again = note(client, "1 1/8, on its base").json()
    assert whole(tmp_path / "record") == before and again == dict(first, changed=0)                                     # no second event either


def test_a_later_word_counts_more_than_an_earlier_one(client, record, tmp_path):
    (path,) = keep(record, near(tmp_path), text=f"{FIRST}\nSink lip 3/4 inch")
    assert boxes(record.get(path)) == [(0.75, None)]
    note(client, "1 1/8, on its base", words=later.MESSAGE.join([f"{FIRST}\nSink lip 3/4 inch", "1 1/8, on its base"]))
    assert boxes(record.get(path)) == [(1.125, "base")]
    # and a third one, on something else, takes neither back
    third = later.MESSAGE.join([f"{FIRST}\nSink lip 3/4 inch", "1 1/8, on its base", "The slab is at the shop"])
    got = note(client, "The slab is at the shop", at=T2, message="m-3", words=third).json()
    assert boxes(record.get(path)) == [(1.125, "base")] and got["read"] == "" and len(record.get(path)["said"]) == 3


def test_a_thread_without_a_template(client, record, tmp_path):
    """Nothing stored: the workflow asks once more after five minutes, then it stops without a word."""
    keep(record, near(tmp_path))
    before = whole(tmp_path / "record")
    got = note(client, "1 1/8, on its base", thread="t-2").json()
    assert got == dict(version=tc.VERSION, thread_id="t-2", message_id="m-2", templates=0, changed=0, read="", telegram_html="")
    assert whole(tmp_path / "record") == before


def test_two_rooms_and_one_is_named(client, record, tmp_path):
    """The kitchen's words are the kitchen's; the bar's sink keeps its question, and its record his words."""
    kitchen, bar = keep(record, near(tmp_path / "a"), near(tmp_path / "b", "demo - bar", 2.5))
    got = note(client, "Kitchen sink lip 1 1/8, on its base").json()
    assert (got["templates"], got["changed"], got["read"]) == (2, 2, 'kitchen: sink lip 1 1/8", on its base')
    assert boxes(record.get(kitchen)) == [(1.125, "base")] and boxes(record.get(bar)) == [(None, None)]
    assert record.get(bar)["said"] == record.get(kitchen)["said"] and any("lip" in t for _, t in sinks(record.get(bar)))
    got = note(client, "Bar 3/4, no", "Kitchen sink lip 1 1/8, on its base", at=T2, message="m-3").json()
    assert got["read"] == 'bar: sink lip 3/4", on anchors' and boxes(record.get(bar)) == [(0.75, "anchors")]
    assert boxes(record.get(kitchen)) == [(1.125, "base")]


def test_the_drawings_are_read_as_at_their_check(client, record, tmp_path, monkeypatch):
    """With what Moraware said then, beside the other drawings of their email, and not beside those of a later one in the same thread; no AI, no picture."""
    a, b = keep(record, near(tmp_path / "a"), near(tmp_path / "b", "demo - bar", 2.5), crm=CRM)
    wall = record.get(a)["facts"]["wall"]
    assert wall["behind"] == "stone" and "Moraware" in wall["how"]
    faucet = [f["title"] for f in record.get(a)["findings"] if "(R3w)" in f["title"]]
    c, = keep(record, near(tmp_path / "c", right=1.5), message="m-9", at=T1)
    seen, real = [], svc.check_dxf

    def check(path, email=None, crm=None, others=()):
        seen.append((Path(path).name.split("_")[0], crm is not None, sorted(Path(p).name.split("_")[0] for p in others)))
        return real(path, email, crm, others)
    monkeypatch.setattr(svc, "check_dxf", check)
    monkeypatch.setattr(svc, "markup_pictures", lambda *a, **kw: pytest.fail("no pictures"))
    assert note(client, "1 1/8, on its base", at=T2).json()["templates"] == 3
    assert sorted(seen) == [("demo - bar", True, ["demo - kitchen"]), ("demo - kitchen", False, []), ("demo - kitchen", True, ["demo - bar"])]
    rec = record.get(a)
    assert rec["facts"]["wall"] == wall and faucet and [f["title"] for f in rec["findings"] if "(R3w)" in f["title"]] == faucet and rec["crm"] == CRM


def test_a_reading_of_an_old_version_stays_and_takes_his_words(client, record, tmp_path):
    """A record of version 0.32: its pieces are as they were read then. Words that say nothing of a sink leave its findings too; words that do bring today's
    findings, and `words_by` says who read them."""
    (path,) = keep(record, near(tmp_path))

    def older(rec):
        rec["by"] = "template-check 0.32"
        rec["facts"]["pieces"][0]["label"] = "as it was read then"
        for b in rec["facts"]["pieces"][0]["sink_boxes"]:
            b.pop("held", None), b.pop("held_how", None)
        rec["findings"] = [dict(id="F1", rule="R3", severity="CHECK", piece="top", title="lip size?", lines=[])]
        rec.pop("said")
        return rec
    record.update(path, older)
    note(client, "They are home all day")
    rec = record.get(path)
    assert [f["title"] for f in rec["findings"]] == ["lip size?"] and "words_by" not in rec and rec["said"] == said((T0, FIRST), (T1, "They are home all day"))
    note(client, "1 1/8, on its base", "They are home all day", at=T2, message="m-3")
    rec = record.get(path)
    assert (rec["by"], rec["words_by"], rec["facts"]["pieces"][0]["label"]) == ("template-check 0.32", BY, "as it was read then")
    assert boxes(rec) == [(1.125, "base")] and sinks(rec) == []


def test_a_new_check_takes_the_reading_over(client, record, tmp_path):
    """The drawing sent once more: all of its record is one reading again, his later words in it, and none is kept twice."""
    path = near(tmp_path)
    (rec_path,) = keep(record, path)
    note(client, "1 1/8, on its base")
    assert record.get(rec_path)["words_by"] == BY

    def other(rec):
        rec["by"] = "template-check 0.32"
        return rec
    record.update(rec_path, other)
    body = dict(subject="Demo kitchen", thread_id="t-1", message_id="m-4", email_text=f"{FIRST}\n\n1 1/8, on its base",
                files=[dict(name=os.path.basename(path), content_base64=base64.b64encode(Path(path).read_bytes()).decode())])
    assert client.post("/check-json", json=body, headers={"X-Api-Key": KEY}).json()["store"]["changed"] == 1
    rec = record.get(rec_path)
    assert rec["by"] == BY and "words_by" not in rec and "words_at" not in rec
    assert rec["said"] == said((T0, FIRST), (T1, "1 1/8, on its base")) and boxes(rec) == [(1.125, "base")]


def test_another_managers_drawing_has_none_of_his_words(client, record, tmp_path):
    (path,) = keep(record, near(tmp_path), drawn_by="Sam")
    assert "said" not in record.get(path)
    assert note(client, "1 1/8, on its base").json()["templates"] == 0 and "said" not in record.get(path)


def test_the_line_for_the_chat():
    """His words as they are, 300 characters of them, as Telegram's HTML."""
    line = later.chat_line("pat", "Demo <kitchen> & bar", "Lip is <1 in>\n\n& it   hangs", 'sink lip 1"')
    assert line == 'Pat wrote again · Demo &lt;kitchen&gt; &amp; bar: "Lip is &lt;1 in&gt; &amp; it hangs"\nRead: sink lip 1". The CNC check counts with it.'
    long = later.chat_line("the templater", "Demo", "word " * 200, "")
    words = long.split('"')[1]
    assert len(words) <= later.CHAT_MAX and words.endswith("word…") and long.endswith("\nKept for the CNC check.")


def test_neither_the_log_nor_the_event_has_his_words(client, record, tmp_path, caplog):
    keep(record, near(tmp_path, "jane roe - kitchen"))
    with caplog.at_level(logging.DEBUG):
        note(client, "1 1/8, on its base, says Jane Roe")
        note(client, "Gate code is 4711", "1 1/8, on its base, says Jane Roe", at=T2, message="m-3")
    text = "\n".join(caplog.messages)
    events = b"".join(v for k, v in whole(tmp_path / "record").items() if k.startswith("events/")).decode()
    (last,) = [json.loads(ln) for ln in events.splitlines() if "wrote later" in ln and "m-3" in ln]
    assert {k: last[k] for k in ("templates", "changed", "read", "route")} == dict(templates=1, changed=1, read=False, route="templates/note")
    assert "templates/note: 1 template(s) of the thread, 1 changed, read" in text and "1 changed, kept" in text
    for word in ("jane", "roe", "4711", "gate", "says", ".dxf"):
        assert word not in text.lower() and word not in "\n".join(ln for ln in events.lower().splitlines() if "wrote later" in ln), word


# ---------------------------------------------------------------------------------------------------------------------
# the CNC check, before and after
# ---------------------------------------------------------------------------------------------------------------------
CUT = (20 + 1.4375, 5.9, 30, 16, 1.0)                                             # his cut-out, 1 7/16" from the right panel (seen from the front)


def a1(world, stem):
    """A1 of a program's newest version: [(level, title)]."""
    got = world.store.get(decided(world, stem)["result"])
    return [(f["level"], f["title"]) for f in got["findings"] if f["rule"] == "A1" and f["level"] != "INFO"]


def test_the_cnc_check_counts_with_what_he_wrote_later(sorting, tmp_path):                                              # noqa: F811
    """A1 needs 2 1/8" while nobody has said how the sink is held, and 1 1/4" once he writes "1 1/8, on its base" (the shop, 2026-12-26: "agent must pass
    this info along to next agnet cnc"). A program that was posted is not posted again, one that was skipped is not looked at again; the next save is
    checked with his words."""
    world_, top = sorting, dict(L_TOP, sinks=[CUT])
    os.makedirs(str(tmp_path / "t"))
    keep(world_.store, synthetic.shaped(str(tmp_path / "t"), [top], (), "demo - kitchen"), at="2026-03-01T12:00:00Z")
    piece = laid(top)
    program(world_, tmp_path / "p1", "Demo slab 1", [piece], "2026-03-02 09:41:07.000")
    program(world_, tmp_path / "p2", "Somebody else", [no_template()], "2026-03-02 09:42:07.000")
    world_.beat()
    world_.sweep()
    ((level, title),) = a1(world_, "Demo slab 1")
    assert level == "CRITICAL" and '1 7/16"' in title and decided(world_, "Somebody else")["skipped"]
    sent = len(world_.sent)
    got = note(world_.client, "1 1/8, on its base", at="2026-03-02T14:50:00Z").json()
    assert got["changed"] == 1 and got["read"] == 'sink lip 1 1/8", on its base'
    for _ in range(3):
        world_.tick(minutes=31)
        world_.beat()
        assert world_.sweep()["checked"] == 0
    assert len(world_.sent) == sent and a1(world_, "Demo slab 1") == [(level, title)]                                   # as it was posted
    program(world_, tmp_path / "p3", "Demo slab 1", [piece], "2026-03-02 11:41:07.000")
    world_.beat()
    assert world_.sweep()["checked"] == 1 and a1(world_, "Demo slab 1") == []


def no_template():
    """A piece that fits none."""
    return laid(dict(pts=[(0, 0), (33, 0), (33, 19), (0, 19)]))


def test_its_agent_is_given_his_words(record, tmp_path):
    """The template tool: his last eight messages, of a long one the end: a drawing's words are one text, the newest at its end."""
    (path,) = keep(record, near(tmp_path))
    texts = [f"message {n}" for n in range(9)] + ["word " * 200 + "1 1/8, on its base"]

    def with_words(rec):
        rec["said"] = [dict(at=T0, text=t) for t in texts]
        return rec
    record.update(path, with_words)
    from service import inbox
    record.update(inbox.area_path("", "demo", "kitchen"), lambda old: dict(templates=[dict(sha256=Path(path).stem, name="demo - kitchen", current=True)]))
    got = orchestrator.Tools(record, "", {"demo/kitchen": ("demo", "kitchen")}, {}).template("demo/kitchen")
    assert [e["text"] for e in got["said"][:-1]] == texts[2:9] and [e["at"] for e in got["said"]] == [T0] * 8
    assert got["said"][-1]["text"].startswith("…") and got["said"][-1]["text"].endswith("1 1/8, on its base") and len(got["said"][-1]["text"]) == 500
    assert "wrote later counts more" in orchestrator.TOOLS[0]["description"]
