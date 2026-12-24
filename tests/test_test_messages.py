"""Tests of Task 77, part A. The shop, 2026-12-23: "all tests must be coming to telegram group only (CNC checker) not the group where I
added all people already". Every way a message is made, as a test and as a real one, with and without the orchestrator's question:
nothing marked as a test is ever handed to WhatsApp, and a real one goes where it goes today. A re-post is a test, and changes
nothing that a program's next message goes by; a test that an older service left waiting for WhatsApp is closed, not sent; and one
way on purpose sends the group a real report. The job record is a folder; both webhooks, the checker and the AI are stand-ins;
every name is made up.
"""
import json
import os
import re
import sys
from datetime import timedelta
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from service import inbox, orchestrator, whatsapp  # noqa: E402
from test_inbox import EDGE_1, KEY, OLD_DAYS, SINK_W, Shelf, first_day, sha, world  # noqa: E402,F401
from test_orchestrator import ASK_PAT, WHY_PAT  # noqa: E402
from test_others import every, not_switched_yet, ours, theirs  # noqa: E402,F401
from test_whatsapp import Gateway, placed, wa  # noqa: E402,F401

BOTH = [placed(EDGE_1), placed(SINK_W)]                      # a CRITICAL (F1) and a WARNING, each with its place
MINE, THEIRS = "Demo kitchen", "7654321 Jane Roe Kitchen_2"


# ---------------------------------------------------------------------------------------------------------------------
# every way a message is made
# ---------------------------------------------------------------------------------------------------------------------
def put(w, name, data, findings, test, own=True):
    """A program is saved (again), by the courier or as a test upload; its heartbeat, and the sweep."""
    w.tick(minutes=3)
    w.findings[sha(data)], w.verdicts[sha(data)] = findings, "shape" if own else "skipped"
    assert w.upload(name + ".mpf", data, test=test).status_code == 200 and w.upload(name + ".dxf", b"layout", test=test).status_code == 200
    w.beat(test=test)
    w.sweep()


def new(w, test):
    put(w, MINE, b"v1", BOTH, test)


def saved_again(w, test):
    put(w, MINE, b"v1", BOTH[1:], test)
    put(w, MINE, b"v2", BOTH, test)


def nothing_changed(w, test):
    put(w, MINE, b"v1", BOTH, test)
    put(w, MINE, b"v2", BOTH, test)


def clean_now(w, test):
    put(w, MINE, b"v1", BOTH, test)
    put(w, MINE, b"v2", [], test)


def another_managers(w, test):
    put(w, THEIRS, b"v1", BOTH, test, own=False)


def another_managers_clean_now(w, test):
    put(w, THEIRS, b"v1", BOTH, test, own=False)
    put(w, THEIRS, b"v2", [], test, own=False)


def on_the_first_day(w, test, days=3):
    w.verdicts[sha(b"v1")] = "shape"
    first_day(w, MINE, b"v1", BOTH, days=days, layout=b"layout", test=test)
    w.beat(test=test, initial_done=True)
    w.sweep()


def asked_for(w, test):
    """The shop asked for older files; one of them, saved three days ago, has a CRITICAL: posted late."""
    part = "test/" if test else ""
    shelf = Shelf(w).old(1)
    w.verdicts[sha(shelf.files["Old 00.mpf"][0])] = "shape"
    then = w.now - timedelta(days=3)
    shelf.put("Recent 00.mpf", b"recent", then).put("Recent 00.dxf", b"recent layout", then)
    w.findings[sha(b"recent")], w.verdicts[sha(b"recent")] = BOTH, "shape"
    shelf.beat(test=test)
    plan = inbox.plan_request(w.store, part, None, "2025-10-01", "2026-03-02")
    assert plan["problem"] is None, plan["problem"]
    inbox.open_request(w.store, part, plan, "a test")
    w.tick(minutes=1)
    shelf.send(shelf.beat(test=test), test=test)
    w.tick(seconds=30)
    shelf.beat(test=test)
    w.sweep()


def late_by_request(w, test):
    """The one-off of Task 43: a program that came quietly, too old to be posted by itself."""
    on_the_first_day(w, test, days=OLD_DAYS)
    assert not reports(w)
    w.store.put_new(f"{'test/' if test else ''}{inbox.LATE_REQUEST}", dict(schema=1, id="late", since="2026-02-01", by="a test"))
    w.tick(minutes=1)
    w.sweep()


def reports(w):
    """What went into Telegram about programs: not the courier's own messages, not the summary of a first day."""
    return [m for m in w.sent if m["kind"] == "program"]


class Asks:
    """The orchestrator's AI, always with a question for the CNC programmer about F1 (EDGE_1) once it has looked at the program."""

    def __init__(self):
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        use = SimpleNamespace(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0)
        name = re.search(r'"((?:Demo kitchen|7654321|Recent)[^"]*)"', kw["messages"][0]["content"]).group(1)
        if len(kw["messages"]) == 1:
            return SimpleNamespace(stop_reason="tool_use", model="made-up", usage=use,
                                   content=[SimpleNamespace(type="tool_use", id="toolu_1", name="cnc", input={"program": name})])
        text = json.dumps(dict(whose="programmer", why=WHY_PAT, question=ASK_PAT, urgency="before cutting", findings=["F1"]))
        return SimpleNamespace(stop_reason="end_turn", model="made-up", usage=use, content=[SimpleNamespace(type="text", text=text)])


def with_the_question(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key-not-real")
    monkeypatch.delenv("ORCHESTRATOR", raising=False)
    monkeypatch.setenv("CNC_PROGRAMMER_NAME", "Pat")
    monkeypatch.setattr(orchestrator, "make_client", lambda key, timeout: Asks())


# the way, and how many messages the shop's chats get of a real one: Telegram, WhatsApp; how many reports the way makes
WAYS = [(new, 1, 1, 1), (saved_again, 2, 2, 2), (nothing_changed, 2, 2, 2), (clean_now, 2, 2, 2), (another_managers, 0, 1, 1),
        (another_managers_clean_now, 0, 2, 2), (on_the_first_day, 1, 1, 1), (asked_for, 1, 1, 1), (late_by_request, 1, 1, 1)]


@pytest.mark.parametrize("question", [False, True], ids=["no question", "with the question"])
@pytest.mark.parametrize("way, telegram, group, made", WAYS, ids=[w[0].__name__ for w in WAYS])
def test_a_test_goes_to_telegram_alone_and_a_real_one_where_it_goes_today(every, monkeypatch, way, telegram, group, made, question, request):  # noqa: F811
    if question:
        with_the_question(monkeypatch)
    # as a test upload: Telegram alone, each marked; WhatsApp is handed nothing at all
    way(every, True)
    assert every.gw.calls == [] and len(reports(every)) == made
    for m in every.sent:
        assert m["test"] is True and m["text"].startswith("[TEST] "), m["kind"]
    told = [m for m in every.messages("test/") if m["kind"] == "program"]
    assert len(told) == made and all(m["channels"] == ["telegram"] and "whatsapp" not in m and m["delivered"] for m in told)
    assert not [m for m in every.messages() if m["kind"] == "program"]                       # and nothing of it in the shop's own part
    assert any("<b>Ask Pat:</b>" in m["text"] for m in reports(every)) is question
    every.sent.clear()
    # a real one of the same files, the test's behind it: as ever
    every.tick(minutes=1)
    way(every, False)
    assert (len(reports(every)), len(every.gw.calls)) == (telegram, group)
    assert not [m for m in every.sent if m["test"] or "[TEST]" in m["text"]]
    for c in every.gw.calls:
        assert c["test"] is False and "[TEST]" not in c["text"] and not any("[TEST]" in m["caption"] for m in c["media"])
    assert any("*Ask Pat:*" in c["text"] for c in every.gw.calls) is question


REPOSTS = [(MINE, True), (THEIRS, False)]


def repost(w, *names, rid="r1", **more):
    """What `job_store.py repost` writes, and the sweep that finds it."""
    req = dict(schema=1, id=rid, by="a test", programs=[f"saw-pc/{inbox.program_key(n)}" for n in names], **more)
    w.store.update(inbox.REPOST_REQUEST, lambda old: req)
    w.sent.clear()
    w.gw.calls.clear()
    w.tick(minutes=1)
    w.sweep()
    return w.store.get(inbox.REPOST_REQUEST)


@pytest.mark.parametrize("question", [False, True], ids=["no question", "with the question"])
@pytest.mark.parametrize("name, own", REPOSTS, ids=["the shop's own", "another manager's"])
def test_a_repost_is_a_test_whatever_an_older_tool_asked_for(every, monkeypatch, name, own, question):  # noqa: F811
    if question:
        with_the_question(monkeypatch)
    put(every, name, b"v1", BOTH, False, own=own)
    assert (len(every.sent), len(every.gw.calls)) == (1 if own else 0, 1)
    asked = [{}, dict(channels=["telegram"], test=True), dict(channels=["whatsapp"], test=True), dict(channels=["whatsapp"]), dict(test=False),
             dict(for_the_group="yes")]                                  # not True: no slip of a hand opens the way to the group
    for k, more in enumerate(asked):
        req = repost(every, name, rid=f"r{k}", **more)
        assert every.gw.calls == [] and len(every.sent) == 1, more
        (msg,) = every.sent
        assert msg["test"] is True and msg["text"].splitlines()[0] == f"[TEST] <b>CNC check (beta)</b> · {name}" and msg["pictures"] and msg["report"]
        assert ("<b>Ask Pat:</b>" in msg["text"]) is question
        assert every.store.get(f"outbox/{msg['id']}.json")["channels"] == ["telegram"]
        assert req["done"] and [r["message"] for r in req["posted"]] == [msg["id"]]


@pytest.mark.parametrize("question", [False, True], ids=["no question", "with the question"])
@pytest.mark.parametrize("name, own", REPOSTS, ids=["the shop's own", "another manager's"])
def test_one_way_on_purpose_sends_the_group_a_real_report(every, monkeypatch, name, own, question):  # noqa: F811
    if question:
        with_the_question(monkeypatch)
    put(every, name, b"v1", BOTH, False, own=own)
    first = every.gw.calls[0]
    req = repost(every, name, for_the_group=True)
    assert every.sent == [] and len(every.gw.calls) == 1                 # WhatsApp alone
    (call,) = every.gw.calls
    assert call["test"] is False and call["text"] == first["text"] and [m["caption"] for m in call["media"]] == [m["caption"] for m in first["media"]]
    assert ("*Ask Pat:*" in call["text"]) is question and "[TEST]" not in call["text"]
    # the group was told: its next message goes on from this one; Telegram's own last message stays
    rec = every.program(name)
    assert rec["posted_whatsapp"]["message"] == call["id"] == req["posted"][0]["message"] and (rec["posted"] is None) is not own
    put(every, name, b"v2", BOTH[1:], False, own=own)
    lines = every.gw.calls[-1]["text"].splitlines()
    assert "saved again" in lines[0] and "✅ Fixed: Slab edge (was step 1)" in lines and len(every.sent) == (1 if own else 0)


def test_what_the_group_gets_nothing_about(every, monkeypatch):  # noqa: F811
    put(every, MINE, b"v1", [], False)
    put(every, THEIRS, b"t1", BOTH, False, own=False)
    req = repost(every, MINE, "Not here", THEIRS, for_the_group=True)
    assert [r.get("problem") for r in req["posted"]] == ["it is clean, and the group gets nothing about a clean program", "it is not in the job record", None]
    assert len(every.gw.calls) == 1 and every.sent == []
    monkeypatch.delenv("CNC_WHATSAPP_URL")
    assert repost(every, THEIRS, rid="r2", for_the_group=True)["posted"][0]["problem"] == "WhatsApp is off" and every.gw.calls == every.sent == []
    monkeypatch.setenv("CNC_CHANNELS", "whatsapp")
    assert repost(every, THEIRS, rid="r3")["posted"][0]["problem"] == "Telegram is off" and every.gw.calls == every.sent == []


# ---------------------------------------------------------------------------------------------------------------------
# a re-post changes nothing that the next message goes by
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name, own", REPOSTS, ids=["the shop's own", "another manager's"])
def test_a_repost_leaves_the_record_as_it_is(every, name, own):  # noqa: F811
    put(every, name, b"v1", BOTH[1:], False, own=own)
    put(every, name, b"v2", BOTH, False, own=own)

    def record():                                                        # but for the log, the heartbeats and the sweep's own claim
        return {p: every.store.b.read(p)[0] for p in every.store.b.names("") if not p.startswith(("events/", "courier/", "state/sweep"))}
    before = record()
    (row,) = repost(every, name)["posted"]
    after = record()
    slab = {f"files/{x['sha256']}" for x in json.loads(after[f"outbox/{row['message']}.json"])["files"] if x["kind"] == "slab"}
    assert len(slab) == 1 and bool(slab - set(before)) is not own        # Telegram's photo of the slab: new where only WhatsApp was told
    assert set(before) <= set(after) and {p for p in after if after[p] != before.get(p)} - slab == {
        inbox.REPOST_REQUEST, f"outbox/{row['message']}.json", f"results/{row['program']}/{row['version']}-again.json"}
    # so the next save speaks of what each chat was told before the test, in both chats
    put(every, name, b"v3", BOTH[:1], False, own=own)
    lines = every.gw.calls[-1]["text"].splitlines()
    assert "saved again" in lines[0] and "✅ Fixed: Sink" in lines and any("(still there)" in ln for ln in lines)
    if own:
        assert "<b>Fixed:</b>" in every.sent[-1]["text"].splitlines() and "[TEST]" not in every.sent[-1]["text"]


def test_a_program_that_came_quietly_or_is_clean_is_posted_as_a_test_too(every):  # noqa: F811
    on_the_first_day(every, False, days=OLD_DAYS)                        # it stays in the summary
    put(every, "Clean one", b"c1", [], False)
    assert [m["kind"] for m in every.sent] == ["summary", "program"] and every.gw.calls == []
    req = repost(every, MINE, "Clean one")
    assert [m["text"].splitlines()[0] for m in every.sent] == [f"[TEST] <b>CNC check (beta)</b> · {n}" for n in (MINE, "Clean one")]
    assert "came late" not in every.sent[0]["text"] and every.gw.calls == [] and all(r.get("message") for r in req["posted"])
    assert every.program(MINE)["posted"] is None                         # still for the summary alone


def test_a_request_is_run_once_and_goes_on_where_it_stopped(every, monkeypatch):  # noqa: F811
    for name in ("One", "Two", "Three"):
        put(every, name, name.encode(), BOTH, False)
    every.sent.clear()
    every.gw.calls.clear()
    plain, seen = inbox.examine, []

    def examine(*a):
        seen.append(a[2])
        if len(seen) == 2:
            inbox.stopping.set()                                         # the service is stopped during the second
        if len(seen) == 3:
            raise RuntimeError("C:/secret/" + a[2])                      # and one that cannot be checked
        return plain(*a)
    monkeypatch.setattr(inbox, "examine", examine)
    pks = [f"saw-pc/{inbox.program_key(n)}" for n in ("One", "Two", "Three")]
    every.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r1", programs=pks))
    every.sweep()
    assert seen == ["One", "Two"] and not every.store.get(inbox.REPOST_REQUEST).get("done")
    inbox.stopping.clear()
    every.sweep()                                                        # taken a moment ago: not yet again
    assert seen == ["One", "Two"]
    every.tick(minutes=6)
    every.sweep()
    req = every.store.get(inbox.REPOST_REQUEST)
    assert seen == ["One", "Two", "Three"] and req["done"]               # the two that were through are not checked or posted twice
    assert [bool(r.get("message")) for r in req["posted"]] == [True, True, False] and req["posted"][2]["problem"] == "the check failed (RuntimeError)"
    assert [m["text"].splitlines()[0].split(" · ")[1] for m in every.sent] == ["One", "Two"] and every.gw.calls == []
    every.tick(minutes=6)
    every.sweep()
    assert len(seen) == 3 and len(every.sent) == 2


def test_the_days_own_programs_go_first(every):  # noqa: F811
    put(every, "Yesterday", b"y", BOTH, False)
    every.calls.clear()
    every.sent.clear()
    every.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r1", programs=[f"saw-pc/{inbox.program_key('Yesterday')}"]))
    put(every, "Just saved", b"j", BOTH, False)
    assert [c[1] for c in every.calls] == ["Just saved", "Yesterday"]
    assert [m["text"].splitlines()[0].split(" · ")[1] for m in every.sent] == ["Just saved", "Yesterday"]


# ---------------------------------------------------------------------------------------------------------------------
# what a service from before Task 77 left behind
# ---------------------------------------------------------------------------------------------------------------------
def waiting(w, mid, test, tg="<b>CNC check (beta)</b> · Demo", words="🟠 *Demo*: 1 WARNING", part="", chats=("whatsapp",)):
    """A message in the outbox as the service of Task 76 left it."""
    one = dict(tries=0, last_try=None, last_error=None, delivered=None, gave_up=False, claim=None)
    w.store.put_new(f"{part}outbox/{mid}.json", dict(schema=1, id=mid, kind="program", test=test, created=w.store.now(), text=tg, files=[], channels=list(chats),
                                                     whatsapp=dict(one, text=words, media=[], posted=0), **one))

    def add(old):
        old = old or dict(schema=1, waiting=[])
        old["waiting"] = [mid] + list(old.get("waiting") or [])
        return old
    w.store.update(f"{part}state/outbox.json", add)


@pytest.mark.parametrize("how", ["its field", "the front of its text", "the front of Telegram's text", "the test part"])
def test_a_test_that_waits_for_whatsapp_is_closed_with_the_reason_and_holds_nothing_up(wa, monkeypatch, caplog, how):  # noqa: F811
    monkeypatch.setattr(inbox, "WHATSAPP_PER_HOUR", 1)                   # the hour has room for one report, and it is not the test's
    wa.known()
    part = "test/" if how == "the test part" else ""
    waiting(wa, "p-old", how == "its field", part=part, **({"words": "[TEST] 🟠 *Demo*: 1 WARNING"} if how == "the front of its text" else {}),
            **({"tg": "[TEST] <b>CNC check (beta)</b> · Demo"} if how == "the front of Telegram's text" else {}))
    put(wa, MINE, b"v1", BOTH, False)
    assert [c["text"].splitlines()[0] for c in wa.gw.calls] == ["🔴 *Demo kitchen*: 1 CRITICAL, 1 WARNING"]     # the real one, at once
    old = wa.store.get(f"{part}outbox/p-old.json")["whatsapp"]
    assert (old["gave_up"], old["last_error"], old["tries"], old["delivered"], old["posted"]) == (True, inbox.NO_TESTS, 0, None, 0)
    assert wa.store.get(f"{part}state/outbox.json")["waiting"] == []
    events = [json.loads(ln) for p in wa.store.b.names(f"{part}events/") for ln in wa.store.b.read(p)[0].decode().splitlines()]
    assert [(e["message"], e["why"]) for e in events if e["what"] == "message not sent to whatsapp"] == [("p-old", inbox.NO_TESTS)]
    assert "Demo" not in caplog.text and "a test, closed and not sent" in caplog.text
    wa.tick(minutes=121)
    wa.sweep()
    assert len(wa.gw.calls) == 1                                         # and it does not come back


def test_the_same_message_still_goes_to_telegram(wa):  # noqa: F811
    waiting(wa.known(), "p-both", True, tg="[TEST] <b>CNC check (beta)</b> · Demo", chats=("telegram", "whatsapp"))
    wa.down = True
    wa.sweep()
    assert wa.store.get("state/outbox.json")["waiting"] == ["p-both"] and wa.gw.calls == []       # n8n is down: Telegram's part waits
    wa.down = False
    wa.tick(minutes=5)
    wa.sweep()
    msg = wa.store.get("outbox/p-both.json")
    assert [m["id"] for m in wa.sent] == ["p-both"] and msg["delivered"] and msg["whatsapp"]["last_error"] == inbox.NO_TESTS
    assert wa.store.get("state/outbox.json")["waiting"] == [] and wa.gw.calls == []


def test_a_real_one_that_waits_is_no_test(wa):  # noqa: F811
    waiting(wa.known(), "p-real", False)
    wa.sweep()
    assert [c["id"] for c in wa.gw.calls] == ["p-real"] and wa.store.get("outbox/p-real.json")["whatsapp"]["delivered"]


@pytest.mark.parametrize("name, own", REPOSTS, ids=["the shop's own", "another manager's"])
def test_a_program_that_an_older_service_put_back_as_a_test_stays_one(every, name, own):  # noqa: F811
    """The older service put a program of a re-post back among those that wait for a check, its last messages forgotten."""
    put(every, name, b"v1", BOTH, False, own=own)
    every.sent.clear()
    every.gw.calls.clear()
    pk = f"saw-pc/{inbox.program_key(name)}"
    v = every.program(name)["decided"]

    def back(old):
        old["versions"][v].update(result=None, report=None, picture=None, tries=0, failed=False, skipped=None, message=None, late=True,
                                  repost="r0", repost_to=["whatsapp"], repost_test=True)
        old["versions"][v].pop("other", None)
        old.update(decided=None, posted=None, claim=None)
        old.pop("posted_whatsapp", None)
        return old
    every.store.update(f"programs/{pk}.json", back)
    every.store.update("state/pending.json", lambda old: dict(old, programs={pk: dict(
        pc="saw-pc", key=pk.split("/")[1], version=v, last_arrival=every.program(name)["last_arrival"], mtime=None, initial=False)}))
    if not own:                                                          # and this one it had looked at already, and noted for WhatsApp
        every.store.update("state/skipped.json", lambda old: dict(old, programs={pk: dict(old["programs"][pk], wa=None, repost=True, test=True)}))
    every.tick(minutes=1)
    every.sweep()
    assert every.gw.calls == [] and every.sent == [] and "repost_test" not in every.program(name)["versions"][v]
    assert inbox.waiting_others(every.store, "") == []
    put(every, name, b"v2", BOTH, False, own=own)                        # saved again: a real one, as ever
    assert len(every.gw.calls) == 1 and "[TEST]" not in every.gw.calls[0]["text"] and len(every.sent) == (1 if own else 0)


# ---------------------------------------------------------------------------------------------------------------------
# no way round it
# ---------------------------------------------------------------------------------------------------------------------
def test_one_place_alone_hands_a_message_to_whatsapp():
    """`WA_NOTIFY` is called in one place, `_send`, right after it has looked whether the message is a test."""
    calls = []
    for name in sorted(os.listdir(os.path.join(ROOT, "service"))):
        if name.endswith(".py"):
            with open(os.path.join(ROOT, "service", name), encoding="utf-8") as f:
                for block in re.split(r"(?m)^(?=def |class )", f.read()):
                    calls += [(name, block.split("(")[0])] * len(re.findall(r"\bWA_NOTIFY\(|\bsend_to_whatsapp\(", block))
    assert sorted(calls) == [("inbox.py", "def _send"), ("inbox.py", "def send_to_whatsapp")]     # the call, and what stands behind the name


def test_a_test_asked_for_by_name_reaches_no_group_through_the_outbox(wa):  # noqa: F811
    """`_queue` itself: whoever asks for WhatsApp with a test, or from the test part, gets Telegram at most."""
    sp = dict(head=["🟠 *Demo*: 1 WARNING"], rows=[], media=[])
    for k, (part, test, only, chats) in enumerate([("", True, ["whatsapp"], []), ("", True, None, ["telegram"]), ("test/", False, ["whatsapp"], []),
                                                   ("test/", False, None, ["telegram"]), ("", False, ["whatsapp"], ["whatsapp"]),
                                                   ("", False, None, ["telegram", "whatsapp"])]):
        assert inbox._queue(wa.store, part, f"m{k}", "program", "Demo", wa=sp, only=only, test=test)
        msg = wa.store.get(f"{part}outbox/m{k}.json")
        assert msg["channels"] == chats and ("whatsapp" in msg) is ("whatsapp" in chats) and msg["test"] is bool(part or test)
