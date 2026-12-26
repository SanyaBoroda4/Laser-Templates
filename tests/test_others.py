"""Tests of every manager's programs in WhatsApp (Task 71): the scope per chat, only what arrives after the switch, what is
posted and what each text says it had and could not check, Telegram's way untouched and never slowed, at most so many
reports an hour, a program that turns out to be the shop's, what Moraware's forms and files give, a drawing made with
another template program, and the orchestrator's question. The job record is a folder; the automation, the bridge and
(for most tests) the checker are stand-ins; every name is made up.
"""
import base64
import json
import os
import sys
from datetime import date

import ezdxf
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
import legend  # noqa: E402
import template_check as tc  # noqa: E402
from service import inbox, moraware, orchestrator, others, whatsapp  # noqa: E402
from service import store as js  # noqa: E402
from test_inbox import EDGE_1, F, KEY, NOTE_N, PNG, REAL_EXAMINE, SINK_W, answer, saved, sha, world  # noqa: E402,F401
from test_orchestrator import Script, agent  # noqa: E402,F401
from test_whatsapp import CRM_URL, WA_URL, Gateway, placed, wa  # noqa: E402,F401

REAL_EXAMINE_OTHER = inbox.examine_other
SURE = dict(status="match", strength="sure", job_id=9, name="Jane Roe_Kitchen", url=CRM_URL, template="2026-02-27", salesperson="Robin Marlow",
            forms=[dict(room="Kitchen", backsplash="Tile", faucet="Single", sink_type="Customer's Sink", sink_installed="Undermount")])
HAD = "No template: sizes and sink fit not checked"                       # Task 74: one line, with what is true for that program


@pytest.fixture
def every(wa, monkeypatch):  # noqa: F811
    """WhatsApp gets every manager's programs, Telegram only the shop's own jobs. The stand-in checker says "skipped" of the
    programs a test names in `verdicts`; `learned`: what is known of their jobs; `others_calls`: the checks for WhatsApp."""
    monkeypatch.setenv("CNC_SCOPE", "mine")
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")
    monkeypatch.delenv("CNC_POST")
    wa.learned = dict(crm=SURE, files={}, forms=True)
    wa.others_calls, wa.others_crash, wa.drawn_by, wa.waits = [], set(), [], []

    def examine_other(store, part, name, mpf, dxf, own, learned):
        wa.others_calls.append(name)
        if mpf["sha256"] in wa.others_crash:
            raise inbox.CheckFailed("the checker stopped (exit 1): made up")
        data = answer(name, wa.findings.get(mpf["sha256"], []))
        data["not_checked"] = [dict(what="sink fit", why="no cabinet size"), dict(what="sizes", why="no template")]
        return dict(wa.learned, known=others.known(wa.learned["crm"]), data=data, picture=PNG, templates=0, drawn_by=list(wa.drawn_by),
                    seconds=dict(total=0.0))
    monkeypatch.setattr(inbox, "examine_other", examine_other)
    monkeypatch.setattr(inbox, "later", wa.waits.append)
    return wa.known()


def theirs(world, data, findings, name="7654321 Jane Roe Kitchen_2"):  # noqa: F811
    """Another manager's program is saved: no template fits it, and its name names no customer of the shop's."""
    world.verdicts[sha(data)] = "skipped"
    return saved(world, data, findings, name=name)


def ours(world, data, findings, name="Demo kitchen"):  # noqa: F811
    world.verdicts[sha(data)] = "shape"
    return saved(world, data, findings, name=name)


# ---------------------------------------------------------------------------------------------------------------------
# which chat gets what
# ---------------------------------------------------------------------------------------------------------------------
def test_the_scope_is_each_chats_own(monkeypatch):
    for name in ("CNC_SCOPE", "CNC_SCOPE_WHATSAPP", "CNC_CHANNELS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CNC_WHATSAPP_URL", WA_URL)
    assert (inbox.scope(), inbox.scope("whatsapp"), inbox.others_on()) == ("mine", "mine", False)
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", " ALL ")
    assert (inbox.scope(), inbox.scope("whatsapp"), inbox.others_on()) == ("mine", "all", True)
    monkeypatch.delenv("CNC_WHATSAPP_URL")                               # WhatsApp off: nothing is checked for it
    assert inbox.others_on() is False
    monkeypatch.setenv("CNC_WHATSAPP_URL", WA_URL)
    monkeypatch.setenv("CNC_SCOPE", "all")                               # both get everything: one way for all, as ever
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "mine")
    assert (inbox.scope(), inbox.scope("whatsapp"), inbox.others_on()) == ("all", "all", False)


def test_another_managers_program_goes_to_whatsapp_alone(every):
    out = theirs(every, b"v1", [placed(SINK_W), placed(EDGE_1), NOTE_N])
    assert (out["skipped"], out["checked"], out["others"], out["sent"]) == (1, 0, 1, 1)
    assert every.sent == []                                              # Telegram: nothing, as before
    (call,) = every.gw.calls
    assert call["text"].splitlines() == [
        "🔴 *Jane Roe Kitchen* (Robin): 1 CRITICAL, 1 WARNING",            # whose job it is, from Moraware
        "Moraware: " + CRM_URL,
        "Program: 7654321 Jane Roe Kitchen_2",
        "1. 🔴 *Slab edge*: " + EDGE_1["title"],
        "2. 🟠 *Sink*: " + SINK_W["title"],
        HAD]
    assert [m["caption"].split(" *")[0] for m in call["media"]] == ["Jane Roe Kitchen (Robin): 1 CRITICAL, 1 WARNING", "1/2 🔴", "2/2 🟠"]
    msg = every.store.get(f"outbox/{call['id']}.json")
    assert msg["channels"] == ["whatsapp"] and msg["delivered"] is None and every.store.get("state/outbox.json")["waiting"] == []
    assert every.asked_photos[-1]["slab"] is False and "slab" not in [f["kind"] for f in msg["files"]]        # Telegram's alone (Task 79)
    # the record: skipped for Telegram, with what came of the check for WhatsApp beside it
    rec = every.program("7654321 Jane Roe Kitchen_2")
    ver = rec["versions"][rec["decided"]]
    assert ver["skipped"] and ver["result"] is None and ver["message"] is None and rec["posted"] is None
    o = ver["other"]
    assert (o["posted"], o["message"], o["counts"]["CRITICAL"], o["tries"], o["claim"]) == ("problems", call["id"], 1, 1, None)
    assert every.store.get(o["result"])["counts"]["WARNING"] == 1 and rec["posted_whatsapp"]["findings"] == [r for r in o["findings"] if r["level"] != "NOTE"]
    s = inbox.status(every.store)
    assert s["programs"][0]["whose"] == "another manager's: checked for WhatsApp alone (problems)"
    assert (s["settings"]["scope"], s["settings"]["scope_whatsapp"], s["settings"]["whatsapp_reports_last_hour"], s["whatsapp_waiting"]) == ("mine", "all", 1, 0)
    # another sweep, another heartbeat: nothing again
    every.beat()
    every.sweep()
    assert len(every.others_calls) == 1 and len(every.gw.calls) == 1


def test_with_no_sure_job_it_says_so_and_names_no_manager(every):
    every.learned = dict(crm=dict(status="none", why="no job found by the name or the address"), files={}, forms=False)
    theirs(every, b"v1", [placed(SINK_W)])
    assert every.gw.calls[0]["text"].splitlines() == [
        "🟠 *Jane Roe Kitchen*: 1 WARNING", "Moraware: job not sure", "Program: 7654321 Jane Roe Kitchen_2",
        "1. 🟠 *Sink*: " + SINK_W["title"], HAD]


def test_the_shops_own_jobs_go_to_both_chats_as_ever(every):
    out = ours(every, b"v1", [placed(SINK_W)])
    assert out["checked"] == 1 and "others" not in out and every.others_calls == []
    assert len(every.sent) == 1 and len(every.gw.calls) == 1
    assert every.sent[0]["text"].startswith("<b>CNC check (beta)</b> · Demo kitchen") and "Not checked" not in every.sent[0]["text"]
    ours(every, b"v2", [])                                               # clean now
    ours(every, b"v3", [])                                               # clean: Telegram's message, as ever; WhatsApp silent
    assert len(every.sent) == 3 and [c["text"].splitlines()[0] for c in every.gw.calls] == ["🟠 *Demo kitchen*: 1 WARNING", "✅ *Demo kitchen*: clean now"]


def test_what_is_posted_is_what_the_shops_jobs_get(every):
    theirs(every, b"v1", [NOTE_N])                                       # clean: silent
    assert every.gw.calls == [] and len(every.others_calls) == 1
    theirs(every, b"v2", [placed(SINK_W)])
    theirs(every, b"v3", [placed(SINK_W)])                               # saved again, the same
    theirs(every, b"v4", [placed(SINK_W), placed(EDGE_1)])
    theirs(every, b"v5", [])
    assert [c["text"].splitlines()[0] for c in every.gw.calls] == [
        "🟠 *Jane Roe Kitchen* (Robin): 1 WARNING", "🟠 *Jane Roe Kitchen* (Robin): 1 WARNING · saved again, nothing changed",
        "🔴 *Jane Roe Kitchen* (Robin): 1 CRITICAL, 1 WARNING · saved again", "✅ *Jane Roe Kitchen* (Robin): clean now"]
    assert every.gw.calls[-1]["media"] == [] and every.gw.calls[-1]["text"].splitlines()[-2:] == ["No CRITICAL or WARNING left in the cuts.", HAD]
    assert every.sent == []


# ---------------------------------------------------------------------------------------------------------------------
# from the switch on only
# ---------------------------------------------------------------------------------------------------------------------
def not_switched_yet(world, monkeypatch):  # noqa: F811
    monkeypatch.delenv("CNC_SCOPE_WHATSAPP")
    world.store.b.delete(inbox.SCOPE_STATE)


def test_nothing_that_came_before_the_switch_is_posted(every, monkeypatch):
    not_switched_yet(every, monkeypatch)
    theirs(every, b"old", [placed(EDGE_1)], name="Old one")
    assert every.others_calls == [] and every.store.get(inbox.SCOPE_STATE) is None
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")                      # switched
    every.tick(minutes=1)
    every.sweep()
    since = every.store.now()
    assert every.store.get(inbox.SCOPE_STATE)["since"] == since and inbox.status(every.store)["settings"]["whatsapp_every_program_since"] == since
    # a template comes in: the skipped program is looked at again, and is still not the shop's: nothing
    every.tick(minutes=1)
    every.store.b.write("state/templates.json", js._dump(dict(schema=1, changed=every.store.stamp())))
    every.sweep()
    assert every.others_calls == [] and every.gw.calls == [] and every.sent == []
    theirs(every, b"new", [placed(EDGE_1)], name="New one")              # what arrives now is posted
    theirs(every, b"old, saved again", [placed(EDGE_1)], name="Old one")
    assert every.others_calls == ["New one", "Old one"] and len(every.gw.calls) == 2


def test_the_switch_holds_through_a_restart_and_begins_anew_after_it_was_off(every, monkeypatch):
    every.sweep()
    first = every.store.get(inbox.SCOPE_STATE)["since"]
    monkeypatch.delenv("CNC_SCOPE_WHATSAPP")                             # the old copy of the service, for two minutes after a change
    every.tick(minutes=2)
    every.sweep()
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")
    every.tick(minutes=1)
    every.sweep()
    assert every.store.get(inbox.SCOPE_STATE)["since"] == first
    monkeypatch.delenv("CNC_SCOPE_WHATSAPP")                             # off for an hour, its sweeps all the while, then on again
    for _ in range(4):
        every.tick(minutes=15)
        every.sweep()
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")
    every.sweep()
    rec = every.store.get(inbox.SCOPE_STATE)
    assert rec["since"] == every.store.now() > first and rec["switches"] == [first, rec["since"]] and "off" not in rec


def test_a_quiet_evening_and_night_are_no_switch(every, monkeypatch):
    """Dec 22: the last heartbeat at 4:14 pm, the schedule's watches until 5:30 pm, nothing until the morning. A program that comes
    with the first heartbeat after that is posted as any other."""
    every.sweep()
    first = every.store.get(inbox.SCOPE_STATE)["since"]
    for _ in range(3):                                                   # the evening's watches, half an hour apart
        every.tick(minutes=30)
        every.sweep()
    every.tick(minutes=14 * 60)                                          # the night
    theirs(every, b"saved while the courier was away", [placed(EDGE_1)])
    rec = every.store.get(inbox.SCOPE_STATE)
    assert rec["since"] == first and rec["switches"] == [first] and len(every.gw.calls) == 1


def test_switched_off_late_in_the_day_and_on_the_next_morning(every, monkeypatch):
    """Seen off only once (a sweep, then nothing all night): too short to tell, so the switch goes on as it was."""
    every.sweep()
    first = every.store.get(inbox.SCOPE_STATE)["since"]
    monkeypatch.delenv("CNC_SCOPE_WHATSAPP")
    every.tick(minutes=5)
    every.sweep()
    assert every.store.get(inbox.SCOPE_STATE)["off"] == dict(first=every.store.now(), last=every.store.now())
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")
    every.tick(minutes=15 * 60)
    every.sweep()
    rec = every.store.get(inbox.SCOPE_STATE)
    assert rec["since"] == first and "off" not in rec


def test_reading_the_status_on_a_pc_without_the_setting_writes_nothing(every, monkeypatch):
    """Dec 22: the status was read twice on a PC, straight from the live record, 20 minutes apart. Each time it noted that the switch was
    off, and at its next start the service began the switch anew."""
    every.sweep()
    first, wrote, plain = every.store.get(inbox.SCOPE_STATE)["since"], [], every.store.b.write
    monkeypatch.setattr(every.store.b, "write", lambda path, *a, **k: (wrote.append(path), plain(path, *a, **k))[1])
    monkeypatch.delenv("CNC_SCOPE_WHATSAPP")                             # the PC
    for _ in range(2):
        every.tick(minutes=20)
        assert inbox.status(every.store)["settings"]["whatsapp_every_program_since"] is None
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")                      # the service
    every.tick(minutes=20)
    assert inbox.status(every.store)["settings"]["whatsapp_every_program_since"] == first and wrote == []
    every.sweep()
    rec = every.store.get(inbox.SCOPE_STATE)
    assert rec["since"] == first and rec["switches"] == [first] and "off" not in rec and inbox.SCOPE_STATE in wrote


def test_a_program_the_old_copy_skipped_after_the_switch_is_not_lost(every, monkeypatch):
    every.sweep()                                                        # the switch is known
    monkeypatch.delenv("CNC_SCOPE_WHATSAPP")
    theirs(every, b"v1", [placed(SINK_W)])                               # the old copy looks at it, without the setting
    assert every.others_calls == []
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")
    every.sweep()
    assert len(every.gw.calls) == 1


def test_the_first_day_and_older_files_asked_for_are_never_posted(every):
    data = b"first day"
    every.verdicts[sha(data)], every.findings[sha(data)] = "skipped", [placed(EDGE_1)]
    every.tick(minutes=1)
    every.upload("First day.mpf", data, initial=True)
    every.beat()
    every.sweep()
    assert every.others_calls == [] and every.gw.calls == []


# ---------------------------------------------------------------------------------------------------------------------
# it turns out to be the shop's, and a re-post
# ---------------------------------------------------------------------------------------------------------------------
def back_in_line(world, name):  # noqa: F811
    """What redecide does when a template came in for a skipped program."""
    pk = f"saw-pc/{inbox.program_key(name)}"
    rec = world.store.get(f"programs/{pk}.json")
    v = rec["decided"]

    def again(old):
        old["decided"] = None
        old["versions"][v]["late"] = True
        return old
    world.store.update(f"programs/{pk}.json", again)
    entry = dict(pc="saw-pc", key=pk.split("/")[1], version=v, last_arrival=rec["last_arrival"], mtime=None, initial=False)
    world.store.update("state/pending.json", lambda old: dict(old or dict(schema=1), programs={pk: entry}))


@pytest.mark.parametrize("more", [False, True])
def test_when_a_template_makes_it_the_shops_each_chat_goes_on_from_its_own_last_message(every, more):
    theirs(every, b"v1", [placed(SINK_W)], name="Demo bath")
    assert every.sent == [] and len(every.gw.calls) == 1
    every.verdicts[sha(b"v1")] = "shape"                                 # the templater's drawing came in after it
    every.findings[sha(b"v1")] = [placed(SINK_W)] + ([placed(EDGE_1)] if more else [])
    back_in_line(every, "Demo bath")
    every.tick(minutes=1)
    every.sweep()
    assert len(every.sent) == 1 and "saved again" not in every.sent[0]["text"]          # new to Telegram
    if more:                                                             # new to WhatsApp only what it has not said
        assert every.gw.calls[1]["text"].splitlines()[0] == "🔴 *Demo bath*: 1 CRITICAL, 1 WARNING · checked again with a new template"
    else:
        assert len(every.gw.calls) == 1
    assert "posted_whatsapp" not in every.program("Demo bath")
    ours(every, b"v2", [], name="Demo bath")                             # from here on both go on together
    assert len(every.sent) == 2 and every.gw.calls[-1]["text"].splitlines()[0] == "✅ *Demo bath*: clean now"


def test_a_repost_shows_another_managers_program_in_telegram_alone_and_before_the_switch_too(every, monkeypatch):
    not_switched_yet(every, monkeypatch)
    theirs(every, b"v1", [placed(SINK_W)], name="Rolling hills")
    theirs(every, b"x1", [placed(SINK_W)], name="Another one")
    assert every.gw.calls == [] and every.sent == []
    pk = f"saw-pc/{inbox.program_key('Rolling hills')}"
    every.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r1", programs=[pk], channels=["whatsapp"], test=True))    # as an older tool asks
    every.tick(minutes=1)
    every.sweep()
    assert every.others_calls == ["Rolling hills"] and every.gw.calls == []      # that one, checked as for WhatsApp, and in Telegram alone (Task 77)
    assert [m["text"].splitlines()[0] for m in every.sent] == ["[TEST] <b>CNC check (beta)</b> · Rolling hills"]
    monkeypatch.setenv("CNC_SCOPE_WHATSAPP", "all")
    every.tick(minutes=1)
    every.sweep()
    assert every.gw.calls == [] and len(every.sent) == 1                 # the switch brings neither back


# ---------------------------------------------------------------------------------------------------------------------
# the pace; Telegram never waits
# ---------------------------------------------------------------------------------------------------------------------
def test_so_many_reports_an_hour_the_rest_wait_in_order(every, monkeypatch):
    monkeypatch.setattr(inbox, "WHATSAPP_PER_HOUR", 3)
    for k in range(5):
        theirs(every, f"v{k}".encode(), [placed(SINK_W)], name=f"Job {k}")
    names = lambda: [c["text"].splitlines()[2] for c in every.gw.calls]  # noqa: E731
    assert names() == ["Program: Job 0", "Program: Job 1", "Program: Job 2"]
    assert every.store.get("state/outbox.json")["waiting"] and every.waits and 0 < every.waits[-1] <= 3600.0
    ours(every, b"mine", [placed(EDGE_1)])                               # the shop's own job: Telegram at once, WhatsApp in its turn
    assert len(every.sent) == 1 and len(every.gw.calls) == 3
    every.tick(minutes=48)
    every.sweep()                                                        # an hour after the first two, not yet after the third
    assert names()[3:] == ["Program: Job 3", "Program: Job 4"] and every.waits[-1] <= 180.0
    every.tick(minutes=4)
    every.sweep()
    assert names()[3:] == ["Program: Job 3", "Program: Job 4", "Program: Demo kitchen"] and len(every.sent) == 1
    assert every.store.get("state/outbox.json")["waiting"] == []


def test_a_program_for_telegram_goes_before_what_waits_for_whatsapp(every, monkeypatch):
    log = []
    real = every.gw

    def gw(url, payload):
        log.append(payload["text"].splitlines()[2])
        if len(log) == 1:                                                # while the first goes out, the shop's own program is saved
            every.verdicts[sha(b"mine")], every.findings[sha(b"mine")] = "shape", [placed(EDGE_1)]
            every.upload("Demo kitchen.mpf", b"mine")
            every.beat()
        return real(url, payload)
    monkeypatch.setattr(inbox, "WA_NOTIFY", gw)
    monkeypatch.setattr(inbox, "NOTIFY", lambda url, payload: (log.append("Telegram: " + payload["text"].split(" · ")[1].splitlines()[0]), (True, None))[1])
    for k in range(3):
        every.verdicts[sha(f"v{k}".encode())], every.findings[sha(f"v{k}".encode())] = "skipped", [placed(SINK_W)]
        every.upload(f"Job {k}.mpf", f"v{k}".encode(), mtime=f"2026-03-02T09:0{k}:00-05:00")
    every.beat()
    every.sweep()
    assert log == ["Program: Job 0", "Telegram: Demo kitchen", "Program: Demo kitchen", "Program: Job 1", "Program: Job 2"]


def test_a_timer_wakes_the_sweep_only_in_the_running_service(monkeypatch):
    kicked = []
    monkeypatch.setattr(inbox, "kick", lambda watching=False: kicked.append(1))
    started = []

    class Timer:
        def __init__(self, seconds, fn):
            self.seconds, self.fn, self.daemon, self.gone = seconds, fn, False, False

        def start(self):
            started.append(self)

        def cancel(self):
            self.gone = True

        def is_alive(self):
            return not self.gone
    monkeypatch.setattr(inbox.threading, "Timer", Timer)
    monkeypatch.setattr(inbox, "_timer", dict(it=None, at=0.0))
    inbox.stopping.clear()
    inbox.awake.clear()
    inbox.later(100)
    assert started == []                                                 # not in a test, nor in a tool
    inbox.awake.set()
    try:
        inbox.later(1800)
        inbox.later(3600)                                                # later than the one that waits: nothing new
        inbox.later(300)                                                 # sooner: in its place
        assert [round(t.seconds) for t in started] == [1801, 301] and started[0].gone and not started[1].gone and started[1].daemon
        inbox.later(1e9)
        assert len(started) == 2
    finally:
        inbox.awake.clear()


def test_a_check_that_fails_is_tried_three_times_and_told_in_the_status_only(every):
    every.others_crash.add(sha(b"v1"))
    theirs(every, b"v1", [placed(EDGE_1)])
    for _ in range(4):
        every.tick(minutes=1)
        every.sweep()
    assert len(every.others_calls) == 3 and every.gw.calls == [] and every.sent == []
    s = inbox.status(every.store)
    assert s["programs"][0]["whose"] == "another manager's: checked for WhatsApp alone (the check failed)" and s["whatsapp_waiting"] == 0
    theirs(every, b"v2", [placed(EDGE_1)])                               # the next save is a new one
    assert len(every.gw.calls) == 1


def test_a_check_that_takes_too_long_is_tried_once_more_only(every, monkeypatch):
    calls = []

    def slow(*a):
        calls.append(1)
        raise inbox.CheckFailed(f"the checker took more than {inbox.CHECK_TIMEOUT_S} s")
    monkeypatch.setattr(inbox, "examine_other", slow)
    theirs(every, b"v1", [placed(EDGE_1)])
    for _ in range(3):
        every.tick(minutes=1)
        every.sweep()
    assert len(calls) == 2 and every.gw.calls == [] and every.sent == []
    assert inbox.status(every.store)["programs"][0]["whose"] == "another manager's: checked for WhatsApp alone (the check failed)"


# ---------------------------------------------------------------------------------------------------------------------
# the lines of the text
# ---------------------------------------------------------------------------------------------------------------------
def test_the_line_of_what_it_had_and_of_what_it_could_not_check(monkeypatch):
    monkeypatch.setenv("TEMPLATER_NAME", "Lou")
    monkeypatch.setenv("CNC_PROGRAMMER_NAME", "Pat")
    piece = lambda t: dict(template=dict(template=t) if t else None)     # noqa: E731
    assert whatsapp.had(dict(pieces=[piece("a - kitchen"), piece(None)])) == "Checked with Lou's template"
    assert whatsapp.had(dict(pieces=[piece("a - kitchen"), piece("a - bath")], not_checked=[])) == "Checked with Lou's templates; every check ran"
    assert whatsapp.had(dict(pieces=[piece(None)])) == "No template of Lou's fits: checked from Pat's program"
    # Task 74: another manager's job: one line, with only what is true for that program
    sink, sizes, bare = dict(what="sink fit", why="no cabinet size"), dict(what="sizes", why="no template"), dict(what="corners", why="no X marks")
    alone, drawn = dict(drawn_by=[], forms=True), dict(drawn_by=["Robin", "Moraware"], forms=True)
    assert whatsapp.had(dict(not_checked=[sink, sizes]), alone) == "No template: sizes and sink fit not checked"
    assert whatsapp.had(dict(not_checked=[sizes]), alone) == "No template: sizes not checked"
    assert whatsapp.had(dict(not_checked=[sink, sizes, bare]), alone) == "No template: sizes, corners and sink fit not checked"
    assert whatsapp.had(dict(not_checked=[sink]), dict(drawn_by=["Robin"])) == "Checked with Robin's template; sink fit not checked"
    assert whatsapp.had(dict(not_checked=[sink, dict(sizes, what="sizes of B")]), drawn) == \
        "Checked with Robin's template and a drawing from Moraware; sizes of B and sink fit not checked"
    assert whatsapp.had(dict(not_checked=[]), dict(drawn_by=[""])) == "Checked with another manager's template"
    assert whatsapp.had({}, alone) == "No template: checked from Pat's program"            # a result from before the check said it
    assert whatsapp.had(dict(not_checked=[dict(what="the pieces and the slab", why="no layout came with the program")]), alone) == \
        "No layout: the pieces and the slab not checked"
    assert whatsapp.missing({}) is None and whatsapp.missing(dict(not_checked=[])) is None
    assert whatsapp.missing(dict(not_checked=[dict(what="sink fit", why="no cabinet size")])) == "Not checked: sink fit (no cabinet size)"
    assert whatsapp.managers({}, dict(status="match", strength="sure", salesperson="Robin Marlow")) == "Robin"
    assert whatsapp.managers({}, dict(status="match", strength="weak", salesperson="Robin Marlow")) == ""       # not sure: nobody
    jobs = [dict(crm=dict(status="match", strength="sure", salesperson=s)) for s in ("Robin Marlow", "Sam Hill", "Robin Marlow", None)]
    assert whatsapp.managers(dict(jobs=jobs), dict(status="match", strength="sure", salesperson="Kim")) == "Robin, Sam"


def test_the_two_lines_take_no_room_from_the_findings():
    rows = [("CRITICAL", "Left-over", f"Step {k}: cuts down along F, 4 7/8\" through the 135 1/2\" × 27 1/2\" left-over: 47 1/2\" × 33\" is left.") for k in range(6)]
    sp = dict(head=["🔴 *Jane Roe Kitchen*: 6 CRITICAL", "Moraware: " + CRM_URL, "Program: 7654321 Jane Roe Kitchen_2"], rows=rows, more=0, tail=[])
    left = "Not checked: sink fit (no cabinet size)"
    bare, full = whatsapp.text(sp), whatsapp.text(dict(sp, notes=[HAD, left]))
    assert full == bare + "\n" + HAD + "\n" + left and len(bare) <= whatsapp.MAX


# ---------------------------------------------------------------------------------------------------------------------
# what is known of the job: the forms and the files of Moraware
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text, kitchen, vanity", [
    ('4"', '4"', '4"'), ("-", "", ""), (None, "", ""), ("none", "none", "none"),
    ('Kitchen - Tile\nBath - 4"', "Kitchen - Tile", 'Bath - 4"'),
    ('Bath - 4"', "", 'Bath - 4"'),
    ("3 holes 8'' spread vanity , single for kitchen, soap dispenser", "single for kitchen, soap dispenser", "3 holes 8'' spread vanity"),
    ('5" in both bath (6" minus thickness)', "", '5" in both bath (6" minus thickness)'),
])
def test_a_forms_free_text_room_by_room(text, kitchen, vanity):
    assert (others.said_for(text, "kitchen"), others.said_for(text, "vanity")) == (kitchen, vanity)


def test_what_the_cnc_check_is_told_of_the_job():
    forms = [dict(room="Kitchen", backsplash="Tile", faucet="Single", sink_type="Customer's Sink", sink_installed="Undermount"),
             dict(room="Master Bath", backsplash='4"', faucet='3 Holes 8" Spread', sink_type="N/A", sink_installed="Undermount")]
    crm = dict(status="match", strength="sure", forms=forms)
    assert others.known(crm) == dict(job=True, wall=dict(kitchen=dict(behind="tile", said="Tile"), vanity=dict(behind="stone", said='4"')),
                                     faucet=dict(kitchen="Single", vanity='3 Holes 8" Spread'), sink="Customer's Sink", installed="Undermount")
    # two forms of one room that do not agree say nothing of it; one form for the whole project speaks for both rooms
    two = dict(crm, forms=[dict(room="Kitchen", backsplash="Tile"), dict(room="Kitchen", backsplash='4"')])
    assert others.known(two)["wall"] == {}
    whole = dict(crm, forms=[dict(room="Entire Project", backsplash='Kitchen - Tile Bath - 4"')])
    assert {k: v["behind"] for k, v in others.known(whole)["wall"].items()} == dict(kitchen="tile", vanity="stone")
    # a job that is not sure gives nothing at all
    for no in (None, dict(status="none"), dict(crm, strength="weak")):
        assert others.known(no) == dict(job=False, wall={}, faucet={}, sink="", installed="") and others.has_forms(no) is False
    assert others.has_forms(crm) is True and others.has_forms(dict(crm, forms=[dict(room="", backsplash="-")])) is False


class Files:
    """The bridge's two routes for a job's files."""

    def __init__(self, files):
        self.rows, self.asked = files, []

    def files(self, job_id):
        self.asked.append(("files", job_id))
        return dict(Files=[dict(FileId=k, Name=name, Size=len(data)) for k, (name, data) in self.rows.items()])

    def file(self, file_id, limit):
        self.asked.append(("file", file_id))
        return self.rows[file_id][1]

    def close(self):
        pass


def test_a_drawing_among_the_jobs_files_in_moraware_is_stored_once_without_the_mark(world, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    other = other_drawing(tmp_path / "roe - kitchen.dxf")
    bridge = Files({11: ("roe - kitchen.dxf", other.read_bytes()), 12: ("quote.pdf", b"%PDF made up"), 13: ("notes.txt", b"x"),
                    14: ("broken.dxf", b"not a drawing")})
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: bridge)
    assert others.from_moraware(world.store, SURE) == dict(dxf=2, pdf=1, other=1, new=1)
    (path,) = world.store.b.names("templates/")
    rec = world.store.get(path)
    assert rec["drawn_by"] == "Moraware" and not rec.get("mine") and rec["job"]["customer"] == "roe" and len(rec["facts"]["pieces"]) == 1
    assert world.store.file(rec["sha256"]) == other.read_bytes()         # the file as it came
    assert world.store.get(others.SEEN)["files"] == {"11": "read", "14": "not a drawing the checker reads"}
    others.from_moraware(world.store, SURE)                              # each file is fetched once; a PDF never is
    assert [a for a in bridge.asked if a[0] == "file"] == [("file", 11), ("file", 14)]
    # a job that is not sure is asked nothing; a bridge that fails never fails a check
    n = len(bridge.asked)
    assert others.from_moraware(world.store, dict(SURE, strength="weak")) == {} and len(bridge.asked) == n
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: (_ for _ in ()).throw(moraware.Unreachable("HTTP 503")))
    assert others.from_moraware(world.store, SURE) == {}


def test_a_program_is_looked_up_once_for_whatsapp_and_again_only_while_the_job_is_not_sure(every, monkeypatch):
    asked, answers = [], [dict(status="match", strength="weak", job_id=9, name="Jane Roe", forms=[]), SURE]
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    monkeypatch.setattr(moraware, "lookup_program", lambda name, when=None, patient=False, **kw: (asked.append((name, when, patient)), answers[min(len(asked), 2) - 1])[1])
    monkeypatch.setattr(others, "from_moraware", lambda store, crm: {})
    plain = inbox.examine_other

    def examine_other(*a):
        every.learned = {k: v for k, v in a[-1]("2026-03-02 09:41:07.000").items() if k != "known"}
        return plain(*a)
    monkeypatch.setattr(inbox, "examine_other", examine_other)
    for k in range(3):
        theirs(every, f"v{k}".encode(), [placed(SINK_W)])
    assert asked == [("7654321 Jane Roe Kitchen_2", date(2026, 3, 2), True)] * 2          # the third time the sure answer is kept
    assert [c["text"].splitlines()[1] for c in every.gw.calls] == ["Moraware: job not sure", "Moraware: " + CRM_URL, "Moraware: " + CRM_URL]
    assert every.program("7654321 Jane Roe Kitchen_2")["crm"]["by"] == "program"


# ---------------------------------------------------------------------------------------------------------------------
# another template program's drawing
# ---------------------------------------------------------------------------------------------------------------------
def other_drawing(path, wide=80.0, deep=25.5, seam=None, layer_of_front="GREEN_EASED"):
    """A top with a sink cut-out and its cabinet, as another template program draws it: the layers' names say what each
    edge is; walls, dimensions and notes are lines and texts on layers of their own."""
    doc = ezdxf.new("R12")
    msp = doc.modelspace()

    def line(a, b, layer):
        msp.add_line(a, b, dxfattribs=dict(layer=layer))
    pts = [(0, 0), (wide, 0), (wide, deep), (0, deep)]
    for k, layer in enumerate((layer_of_front, "ORANGE_FLAT_POLISHED", "RED_UNFINISHED", "RED_UNFINISHED")):
        line(pts[k], pts[(k + 1) % 4], layer)
    x, y, w, h = 25.0, 4.25, 28.0, 16.0
    for a, b in (((x + 1, y), (x + w - 1, y)), ((x + w, y + 1), (x + w, y + h - 1)), ((x + w - 1, y + h), (x + 1, y + h)), ((x, y + h - 1), (x, y + 1))):
        line(a, b, "GREEN_EASED")
    for cx, cy, a0 in ((x + 1, y + 1, 180), (x + w - 1, y + 1, 270), (x + w - 1, y + h - 1, 0), (x + 1, y + h - 1, 90)):
        msp.add_arc((cx, cy), 1.0, a0, a0 + 90, dxfattribs=dict(layer="GREEN_EASED"))
    line((0, deep + 0.5), (wide, deep + 0.5), "BLUE_WALLS")
    line((0, -6), (wide, -6), "BLACK_PANEL")
    msp.add_text("80\"", dxfattribs=dict(layer="BLACK_PANEL", insert=(wide / 2, -8), height=1.5))
    if seam:
        line((seam, 0), (seam, deep), "GRAY_SEAM")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(path)
    return path


def test_another_template_programs_drawing_reads_in_the_shops_legend(tmp_path):
    src, out = other_drawing(tmp_path / "in.dxf", seam=20.0), tmp_path / "out.dxf"
    assert legend.translate(str(src), str(out)) is True
    facts = tc.safe_facts(tc.run(str(out), None, None))
    (p,) = facts["pieces"]
    assert [round(v, 3) for v in p["size"]] == [80.0, 25.5] and [c["kind"] for c in p["cutouts"]] == ["sink"] and len(p["seams"]) == 1
    # the shop's own legend is left alone, and so is a drawing with nothing it knows
    ours_ = ezdxf.new("R2010")
    ours_.layers.add("External")
    ours_.modelspace().add_line((0, 0), (10, 0), dxfattribs=dict(layer="External", color=1))
    ours_.saveas(tmp_path / "ours.dxf")
    assert legend.translate(str(tmp_path / "ours.dxf"), str(tmp_path / "no.dxf")) is False and not (tmp_path / "no.dxf").exists()
    assert legend.main([str(tmp_path / "ours.dxf"), str(tmp_path / "no.dxf")]) == 3
    (tmp_path / "bad.dxf").write_bytes(b"not a drawing")
    assert legend.main([str(tmp_path / "bad.dxf"), str(tmp_path / "no.dxf")]) == 1
    assert others.in_our_legend(tmp_path / "ours.dxf") == tmp_path / "ours.dxf"
    got = others.in_our_legend(src)
    assert got != src and got.name == src.name and got.is_file()         # under its own name: the job is read from it
    assert legend.colour_of("OLIVE_ADDITIONAL__ZERO_") == legend.GREEN and legend.colour_of("BLUE_WALLS") is None


@pytest.mark.parametrize("name, says", [("Jane Roe.Page 2.dxf", "Jane Roe - Page 2.dxf"), ("Jane Roe - 12 Oak (BCK).Page 2.dxf", "Jane Roe - 12 Oak (BCK) Page 2.dxf"),
                                        ("The Shop.Range (Redo).dxf", "The Shop - Range (Redo).dxf"), ("jane roe - kitchen.dxf", "jane roe - kitchen.dxf")])
def test_the_job_in_another_template_programs_file_name(name, says):
    assert others.job_file(name) == says


def store_theirs(world, path, name, **more):  # noqa: F811
    body = dict(subject="Roe kitchen", message_id="m1", received_at="2026-03-01T10:00:00-05:00", **more,
                files=[dict(name=name, content_base64=base64.b64encode(path.read_bytes()).decode("ascii"))])
    return world.client.post("/cnc/templates", json=body, headers={"X-Api-Key": KEY})


def test_the_whole_way_with_another_managers_drawing_and_the_real_checker(every, tmp_path, monkeypatch):
    """The other manager's drawing is stored without the mark; the program cut from it is not the shop's job; its check for
    WhatsApp finds the drawing by its shape, and the text says whose it is."""
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    monkeypatch.setattr(inbox, "examine_other", REAL_EXAMINE_OTHER)
    stone = dict(SURE, forms=[dict(SURE["forms"][0], backsplash='4"')])
    monkeypatch.setattr(inbox, "learn", lambda *a: dict(crm=stone, files={}, known=others.known(stone), forms=True))
    drawing = other_drawing(tmp_path / "roe - kitchen.dxf")
    r = store_theirs(every, drawing, "roe - kitchen.dxf", templater="Sam")
    assert r.status_code == 200 and r.json()["files"][0]["ok"]
    (path,) = every.store.b.names("templates/")
    rec = every.store.get(path)
    assert rec["drawn_by"] == "Sam" and not rec.get("mine") and [round(v, 2) for v in rec["facts"]["pieces"][0]["size"]] == [80.0, 25.5]
    # the program: that top as he drew it, 5 1/4" from the sink to the raw edge at the wall; Moraware says a 4" stone splash
    top = syn.Piece(syn.rect(10, 10, 80, 25.5), cutouts=[syn.Cutout(35, 10 + 4.25, 28, 16, r=1.0)], part="Part1")
    (tmp_path / "p").mkdir()
    prog, lay = syn.write(str(tmp_path / "p"), syn.Job(name="7654321 Roe_2", slab=syn.scan(120, 60), pieces=[top]), sent="2026-03-02 09:41:07.000")
    every.tick(minutes=1)
    for p in (prog, lay):
        every.upload(os.path.basename(p), open(p, "rb").read())
    every.beat()
    out = every.sweep()
    assert (out["skipped"], out["others"], out["checked"]) == (1, 1, 0) and every.sent == []
    ver = every.program("7654321 Roe_2")
    ver = ver["versions"][ver["decided"]]
    data = every.store.get(ver["other"]["result"])
    assert data["pieces"][0]["template"]["template"] == "roe - kitchen" and data["templater"] == "Sam" and ver["other"]["sources"]["drawn_by"] == ["Sam"]
    lines = every.gw.calls[0]["text"].splitlines()
    assert lines[0].startswith("🟠 *Jane Roe Kitchen* (Robin): ") and any("*Sink*: Cut-out A1" in ln and "5 1/4\" from the back wall" in ln for ln in lines)
    assert "Checked with Sam's template; sink fit not checked" in lines  # his drawing gives the sizes and the corners, and no sink cabinet
    # the same drawing in the templater's own email is his: the mark wins, and another manager's name never comes back
    every.store.store_templates([dict(name="roe - kitchen.dxf", data=drawing.read_bytes(), result=None)], None, by="t")
    assert store_theirs(every, drawing, "roe - kitchen.dxf").status_code == 200
    rec = every.store.get(path)
    assert rec["mine"] is True and "drawn_by" not in rec
    store_theirs(every, drawing, "roe - kitchen.dxf", templater="Sam")
    assert "drawn_by" not in every.store.get(path) and every.store.get(path)["mine"] is True


# ---------------------------------------------------------------------------------------------------------------------
# the orchestrator's question
# ---------------------------------------------------------------------------------------------------------------------
def ask_about(agent_, monkeypatch, whose, drawn_by):  # noqa: F811
    """One program of another manager's through the agent's turn, its answer naming `whose`."""
    monkeypatch.setenv("CNC_WHATSAPP_URL", WA_URL)
    gw = Gateway()
    monkeypatch.setattr(inbox, "WA_NOTIFY", gw)
    script = Script([("answer", dict(whose=whose, why="The sink sits too far back.", question="Can you move the sink forward?",
                                     urgency="before cutting", findings=["F1"]))])
    agent_.use(script)
    data = answer("Demo kitchen", [SINK_W])
    data.update(known=others.known(SURE), not_checked=[dict(what="sink fit", why="no cabinet size")])
    agent_.store.b.write("results/saw-pc/x/v1-w.json", js._dump(data))
    sp = dict(head=["🟠 *Demo kitchen*: 1 WARNING"], rows=[], more=0, tail=[], notes=[], media=[])
    orchestrator.post(agent_.store, "", "m1", "program", "text\nend", [], dict(pk="saw-pc/x", version="v1", name="Demo kitchen", data=data, post="problems",
                      result="results/saw-pc/x/v1-w.json", other=dict(drawn_by=drawn_by, forms=True)), wa=sp, only=["whatsapp"])
    return agent_.store.get("outbox/m1.json")["whatsapp"]["text"], script


def test_the_question_never_goes_to_the_templater_for_a_job_that_is_not_his(agent, monkeypatch):  # noqa: F811
    monkeypatch.setenv("TEMPLATER_NAME", "Lou")
    text, script = ask_about(agent, monkeypatch, "templater", [])
    assert "Ask" not in text                                             # nobody's drawing is known: the answer is dropped
    prompt = json.dumps(script.calls[0]["messages"], ensure_ascii=False)
    assert "No drawing of it is known" in prompt and "sink fit (no cabinet size)" in prompt and "Tile" in prompt


def test_the_question_goes_to_the_one_who_drew_it(agent, monkeypatch):  # noqa: F811
    monkeypatch.setenv("TEMPLATER_NAME", "Lou")
    text, script = ask_about(agent, monkeypatch, "templater", ["Sam"])
    assert text.splitlines()[-1] == "*Ask Sam:* “Can you move the sink forward?”"


def test_the_programmers_question_is_the_same_for_every_job(agent, monkeypatch):  # noqa: F811
    monkeypatch.setenv("CNC_PROGRAMMER_NAME", "Pat")
    text, _ = ask_about(agent, monkeypatch, "programmer", [])
    assert text.splitlines()[-1] == "*Ask Pat:* “Can you move the sink forward?”"
