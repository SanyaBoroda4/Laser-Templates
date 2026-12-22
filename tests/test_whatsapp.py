"""Tests of WhatsApp, the second chat of the CNC check (Task 68): the short text in WhatsApp's own formatting, the sheet
and the close-ups after it, each message delivered to each chat on its own (tries, "delivered", a try again from the
first post that did not go), which messages go there, the pictures at twice the density, the settings that turn it on
and off, and a re-post to WhatsApp alone. The job record is a folder, both automation webhooks are stand-ins, the names
are made up. Nothing here touches n8n, WhatsApp or Telegram.
"""
import base64
import io
import os
import sys
from datetime import date

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from service import inbox, orchestrator, whatsapp  # noqa: E402
from test_inbox import EDGE_1, EDGE_2, F, KEY, NOTE_N, OPEN_C, PNG, SINK_W, answer, saved, sha, world  # noqa: E402,F401
from test_orchestrator import ASK_PAT, WHY_PAT, Script, agent  # noqa: E402,F401

WA_URL = "https://made-up.n8n.cloud/webhook/whatsapp"
CRM_URL = "https://crm.example/sys/job/101"
SHOT, SHOT_HD = b"\x89PNG\r\n\x1a\n close-up", b"\x89PNG\r\n\x1a\n close-up, twice the density"


NONE_FITS = "No template of the templater's fits: checked from the CNC programmer's program"


def placed(f, at=(10.0, 5.0)):
    """A finding with a place: it gets a close-up."""
    return dict(f, at=list(at))


class Gateway:
    """Stands in for the automation's WhatsApp workflow: posts the text, then each picture, from `from` on; stops at the
    first post that fails and says how many went, as workflow 06 does. `group`: what the group got, in order."""

    def __init__(self):
        self.calls, self.group, self.down, self.fail_at = [], [], False, None

    def __call__(self, url, payload):
        self.calls.append(dict(payload, url=url))
        if self.down:
            return False, "n8n answered 500", None
        posts = [("text", payload["text"])] + [(m["as"], m["name"], m["caption"]) for m in payload["media"]]
        for i in range(payload["from"], len(posts)):
            if self.fail_at == i:
                self.fail_at = None
                return False, f"{i} of {len(posts)} posts went: the gateway answered 500", i
            self.group.append(posts[i])
        return True, None, len(posts)


@pytest.fixture
def wa(world, monkeypatch):
    """The world of test_inbox with WhatsApp on: its webhook set, a stand-in for workflow 06, and pictures for the chat
    (one close-up per finding with a place, at twice the density when asked)."""
    for name in ("CNC_CHANNELS", "CNC_WHATSAPP_FORMAT", "CNC_WHATSAPP_SHEET_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CNC_WHATSAPP_URL", WA_URL)
    world.gw = Gateway()
    monkeypatch.setattr(inbox, "WA_NOTIFY", world.gw)

    def photos(data, ask):
        return dict(photos=[dict(id=pid, caption=f"close-up {pid}", png=SHOT + pid.encode(), **({"hd": SHOT_HD + pid.encode()} if ask.get("hd") else {}))
                            for pid in ask["show"]], failed=[])
    world.photos_back = photos
    return world


def with_job(world, monkeypatch, crm):
    """The stand-in checker's answer carries the job block of the templater's email, with Moraware's job (Task 68)."""
    plain = world.examine

    def examine(*a):
        got = plain(*a)
        if got.get("data"):
            got["data"]["jobs"] = [dict(email="m1", lines=["The templater's email of Dec 2 (demo): 1 top."], crm=crm)]
        return got
    monkeypatch.setattr(inbox, "examine", examine)


# ---------------------------------------------------------------------------------------------------------------------
# the words
# ---------------------------------------------------------------------------------------------------------------------
def test_the_text_is_short_with_the_job_its_link_and_one_line_per_problem(wa, monkeypatch):
    with_job(wa, monkeypatch, dict(status="match", strength="sure", job_id=101, name="Jane Roe_Kitchen", url=CRM_URL))
    saved(wa.known(), b"v1", [placed(SINK_W), placed(EDGE_1), EDGE_2, OPEN_C, NOTE_N], name="1234567 Jane Roe Kitchen_2")
    (call,) = wa.gw.calls
    assert call["url"] == WA_URL and call["from"] == 0 and call["total"] == 4 and call["test"] is False
    assert call["text"].splitlines() == [
        "🔴 *Jane Roe Kitchen*: 2 CRITICAL, 1 WARNING",
        "Moraware: " + CRM_URL,
        "Program: 1234567 Jane Roe Kitchen_2",
        "1. 🔴 *Slab edge*: " + EDGE_1["title"],                       # CRITICAL first, in the check's order
        "2. 🔴 *Slab edge*: " + EDGE_2["title"],
        "3. 🟠 *Sink*: " + SINK_W["title"],                             # no CHECK, no NOTE, no beta line, no report
        NONE_FITS]                                                     # what it was checked with (Task 71)
    assert len(call["text"]) <= whatsapp.MAX and "<b>" not in call["text"]
    # then the sheet, with the job and the counts; then each close-up, CRITICAL first, numbered
    assert [(m["as"], m["caption"]) for m in call["media"]] == [
        ("image", "Jane Roe Kitchen: 2 CRITICAL, 1 WARNING"),
        ("image", "1/2 🔴 *Slab edge*: " + whatsapp.brief(EDGE_1["title"], whatsapp.CAPTION)),
        ("image", "2/2 🟠 *Sink*: " + SINK_W["title"])]
    assert base64.b64decode(call["media"][0]["content_base64"]) == PNG and call["media"][0]["name"] == "1234567 Jane Roe Kitchen_2 - CNC check.png"
    assert [base64.b64decode(m["content_base64"]) for m in call["media"][1:]] == [SHOT_HD + b"F2", SHOT_HD + b"F1"]    # twice the density
    assert all(m["mimetype"] == "image/png" for m in call["media"])
    # Telegram's message is as it was: its own text, its pictures at their size, the report
    (tg,) = wa.sent
    assert tg["text"].startswith("<b>CNC check (beta)</b> · 1234567 Jane Roe Kitchen_2") and tg["report"]
    assert [base64.b64decode(p["content_base64"]) for p in tg["photos"]] == [SHOT + b"F2", SHOT + b"F1"]


def test_more_than_six_problems_and_long_sentences_stay_within_700_characters(wa):
    rule = {k: ("C6", "Slab edge") if k < 6 else ("A3", "Pieces too close") if k < 9 else ("S3", "Order") for k in range(1, 10)}     # three of a rule at most
    many = [placed(F("CRITICAL" if k < 3 else "WARNING", f"Step {k}: the blade runs along the edge of piece A for 43\" with only 1/8\" "
                     f"of stone left beside it (piece A is 3/32\" from the slab's edge on that side), so it can chip. Limit 1/4\".", step=k,
                     rule=rule[k][0], topic=rule[k][1])) for k in range(1, 10)]
    saved(wa.known(), b"v1", many)
    text = wa.gw.calls[0]["text"]
    lines = text.splitlines()
    assert len(text) - len(NONE_FITS) - 1 <= whatsapp.MAX and lines[-1] == NONE_FITS and lines[0] == "🔴 *Demo kitchen*: 2 CRITICAL, 7 WARNINGS" and lines[1] == "Moraware: no job found"
    assert [ln[:4] for ln in lines[3:9]] == ["1. 🔴", "2. 🔴", "3. 🟠", "4. 🟠", "5. 🟠", "6. 🟠"] and lines[9] == "+3 more on the picture"
    assert len(wa.gw.calls[0]["media"]) == 1 + 6 and wa.gw.calls[0]["media"][-1]["caption"].startswith("6/6 🟠")       # of the lines in the text (Task 73)
    # a long name and long sentences: fewer lines that still say something, never lines too short to say anything
    sp = dict(head=["🔴 *Jane Roe 12 Oak St Unit C and Vanities*: 10 CRITICAL, 1 WARNING", "Moraware: no job found",
                    "Program: 1234567 Jane Roe 12 Oak St_4_Unit C and Vanities"], more=5, tail=[],
              rows=[("CRITICAL", "Left-over", f"Step {k}: cuts down along F, 4 7/8\" through the 135 1/2\" × 27 1/2\" left-over: 47 1/2\" "
                                              "× 33\" is left in one piece.") for k in range(20, 26)])
    out = whatsapp.text(sp)
    shown = [ln for ln in out.splitlines() if ln[:1].isdigit()]
    assert len(out) <= whatsapp.MAX and 3 <= len(shown) < 6 and all(len(ln) >= 80 for ln in shown)
    assert out.splitlines()[-1] == f"+{5 + 6 - len(shown)} more on the picture"


def test_the_words_for_a_phone():
    long = ("Step 3: the blade runs along the top edge of the slab for 6\" with 1/8\" of stone outside it at the least (piece B "
            "is 13/32\" from the slab's edge on that side). Limit 1/2\".")
    assert whatsapp.brief(long, 200) == long
    assert whatsapp.brief(long, 120) == ("Step 3: the blade runs along the top edge of the slab for 6\" with 1/8\" of stone outside it at the "
                                         "least. Limit 1/2\".")                                       # without the brackets
    assert whatsapp.brief(long, 60) == "Step 3: the blade runs along the top edge of the slab…"      # at a word: never "for 6\" with…"
    assert whatsapp.brief(long, 80) == "Step 3: the blade runs along the top edge of the slab for 6\" with 1/8\"…"
    gap = ("Pieces B and E are 9/32\" to 11/32\" apart for 24 1/8\", each edge cut by its own pass (steps 6 and 11): under 5/8\", so "
           "little stone is left between the two slots.")
    assert whatsapp.brief(gap, 80) == "Pieces B and E are 9/32\" to 11/32\" apart for 24 1/8\"…"            # at the last clause that fits
    strip = "Piece D's left edge is not cut on its line: a 1/16\" strip (0.055\") of stone stays on it for 2 9/16\"."
    assert whatsapp.brief(strip, 80) == "Piece D's left edge is not cut on its line: a 1/16\" strip of stone stays on it…"   # the width kept
    cut = "Step 25 cuts down along F, 4 7/8\" through the 135 1/2\" × 27 1/2\" left-over: 47 1/2\" × 33\" is left in one piece."
    assert whatsapp.brief(cut, 60) == "Step 25 cuts down along F, 4 7/8\"…"                          # never a measurement cut in two
    left = "30 1/4\" × 44 1/2\": step 12 cuts 20 1/4\" through it (steps 10 and 14 run 3 1/8\" into it too). 30 1/4\" × 36 1/2\" stays in one piece."
    assert whatsapp.brief(left, 110) == "30 1/4\" × 44 1/2\": step 12 cuts 20 1/4\" through it. 30 1/4\" × 36 1/2\" stays in one piece."
    assert whatsapp.brief(left, 80) == "30 1/4\" × 44 1/2\": step 12 cuts 20 1/4\" through it."              # the next sentence begins with a number
    assert all(len(whatsapp.brief(long + gap, n)) <= n for n in range(20, 300, 7))
    # nothing of a name can turn into WhatsApp's formatting; a layer's name keeps its underscore
    assert whatsapp.safe("_Jane*Roe_ ~kitchen~ `x` GREEN_EASED\nnext") == "Jane∗Roe  ∼kitchen∼ 'x' GREEN_EASED next"
    assert whatsapp.program_job("1234567 Jane Roe Kitchen_2") == "Jane Roe Kitchen" and whatsapp.program_job("Jane Roe") == "Jane Roe"
    assert whatsapp.program_job("1234567 Jane Roe 12 Oak St_4_Unit C and Vanities") == "Jane Roe 12 Oak St Unit C and Vanities"
    assert whatsapp.counts([dict(level="WARNING")]) == "1 WARNING" and whatsapp.counts([dict(level="CRITICAL")] * 2) == "2 CRITICAL"


def test_the_room_that_is_left_goes_to_a_sentence_that_was_cut():
    """Dec 22: in the first message of the new check both CRITICAL sentences were cut short beside a long question, with room to spare."""
    near = ("Step 7 trims only 1/8\" to 3/16\" off A's left edge, for 30 1/4\", right beside step 1's open slot: the blade has stone on one side "
            "only and can slide off.")
    left = "30 1/4\" × 44 1/2\": step 12 cuts 20 1/4\" through it (steps 10 and 14 run 3 1/8\" into it too). 30 1/4\" × 36 1/2\" stays in one piece."
    slot = "Step 3's slot runs 4\" into the 'BCK Later' outline (90\" × 20\"). It is not cut in this program: when it is programmed, keep it clear of it."
    sp = dict(head=["🔴 *Demo kitchen*: 2 CRITICAL, 1 WARNING", "Moraware: no job found", "Program: Demo kitchen"], more=0, tail=[],
              rows=[("CRITICAL", "Pieces too close", near), ("CRITICAL", "Left-over", left), ("WARNING", "Blade slot", slot)])
    plain = [" ".join(ln.split(": ", 1)[1].split()) for ln in whatsapp.text(sp).splitlines()[3:]]
    assert plain == [near, left, slot]                                           # all of it when there is room

    def said(question):
        out = whatsapp.text(sp, ("Ask:", question))
        assert len(out) <= whatsapp.MAX and out.endswith(f"“{question}”")
        return [ln.split(": ", 1)[1] for ln in out.splitlines()[3:6]]
    short = ["Step 7 trims only 1/8\" to 3/16\" off A's left edge, for 30 1/4\"…", "30 1/4\" × 44 1/2\": step 12 cuts 20 1/4\" through it.",
             "Step 3's slot runs 4\" into the 'BCK Later' outline (90\" × 20\")."]
    assert said("w" * 340) == short                                              # a long question, and little room
    assert said("w" * 310) == [short[0][:-1] + ", right beside step 1's open slot…", *short[1:]]
    assert said("w" * 200)[0] == near and said("w" * 200)[2] == short[2]         # what is whole gets no second sentence for the room that is left


def test_moraware_sure_not_sure_or_no_job():
    sure = dict(status="match", strength="sure", job_id=7, name="Jane Roe_Kitchen", url=CRM_URL)
    assert whatsapp.jobs(dict(jobs=[dict(crm=sure)]), "1234567 Roe_2") == ("Jane Roe Kitchen", ["Moraware: " + CRM_URL])
    weak = dict(sure, strength="weak")                                   # Task 67: not sure: no link, the program's own name
    assert whatsapp.jobs(dict(jobs=[dict(crm=weak)]), "1234567 Roe kitchen_2") == ("Roe kitchen", ["Moraware: job not sure"])
    assert whatsapp.jobs(dict(jobs=[dict(crm=None)]), "Roe") == ("Roe", ["Moraware: no job found"])
    assert whatsapp.jobs(dict(jobs=[dict(crm=dict(status="not reached"))]), "Roe") == ("Roe", ["Moraware: no job found"])
    # two emails of one job: named once; a match from before Task 67 (no strength) is taken as it was shown then
    older = dict(status="match", job_id=7, name="Jane Roe_Kitchen", url=CRM_URL)
    assert whatsapp.jobs(dict(jobs=[dict(crm=sure), dict(crm=older)]), "x") == ("Jane Roe Kitchen", ["Moraware: " + CRM_URL])
    other = dict(sure, job_id=8, name="Jane Roe_Vanity", url="https://crm.example/sys/job/102")
    assert whatsapp.jobs(dict(jobs=[dict(crm=sure), dict(crm=other)]), "x")[0] == "Jane Roe Kitchen + Jane Roe Vanity"
    # a link that is not https is not shown as one
    assert whatsapp.jobs(dict(jobs=[dict(crm=dict(sure, url="javascript:x"))]), "x")[1] == ["Moraware: Jane Roe Kitchen"]


def test_moraware_as_the_service_found_it_itself():
    """Task 70: the program's own lookup, when its job block names no job: a sure job, its name and link; anything else
    "job not sure"; the job block's own match first; no lookup at all (Moraware off): "no job found", as before."""
    sure = dict(status="match", strength="sure", job_id=9, name="Jane Roe_Kitchen", url=CRM_URL, by="program")
    none = dict(jobs=[dict(crm=None)])
    assert whatsapp.jobs(none, "1234567 Roe kitchen_2", sure) == ("Jane Roe Kitchen", ["Moraware: " + CRM_URL])
    for other in (dict(sure, strength="weak"), dict(status="none", why="no job found by the name or the address"),
                  dict(status="not reached", why="no answer in 12 s")):
        assert whatsapp.jobs(none, "1234567 Roe kitchen_2", other) == ("Roe kitchen", ["Moraware: job not sure"])
    block = dict(jobs=[dict(crm=dict(sure, job_id=7, name="Jane Roe_Vanity", url="https://crm.example/sys/job/7"))])
    assert whatsapp.jobs(block, "x", sure) == ("Jane Roe Vanity", ["Moraware: https://crm.example/sys/job/7"])
    assert whatsapp.jobs(none, "Roe", None) == ("Roe", ["Moraware: no job found"])


class Lookups:
    """Stands in for moraware.lookup (Task 70): what it was asked, and its answers in turn (the last one again after)."""

    def __init__(self, *answers):
        self.asked, self.answers = [], list(answers)

    def __call__(self, subject, email_text=None, customers=(), when=None, cfg=None, areas=(), seen=None, window=4):
        self.asked.append(dict(subject=subject, customers=list(customers), when=when, areas=list(areas), window=window))
        return dict(self.answers.pop(0) if len(self.answers) > 1 else self.answers[0])


class ByName(Lookups):
    """Stands in for moraware.lookup_program (Task 71)."""

    def __call__(self, name, when=None, cfg=None, seen=None, patient=False):
        self.asked.append(dict(name=name, when=when, patient=patient))
        return dict(self.answers.pop(0) if len(self.answers) > 1 else self.answers[0])


SURE = dict(status="match", strength="sure", job_id=9, name="Jane Roe_Kitchen", url=CRM_URL, template="2026-02-27", forms=[])


def test_a_program_with_no_job_is_looked_up_once_by_its_own_name(wa, monkeypatch):
    from service import moraware
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    look = ByName(SURE)
    monkeypatch.setattr(moraware, "lookup_program", look)
    saved(wa.known(), b"v1", [placed(EDGE_1)], name="1234567 Jane Roe Kitchen_2")
    # no template of the templater's: by the program's own file name and the day it was saved; Telegram's message waits for the
    # answer, so the usual budget holds
    assert look.asked == [dict(name="1234567 Jane Roe Kitchen_2", when=date(2026, 3, 2), patient=False)]
    assert wa.gw.calls[-1]["text"].splitlines()[:2] == ["🔴 *Jane Roe Kitchen*: 1 CRITICAL", "Moraware: " + CRM_URL]
    kept = wa.program("1234567 Jane Roe Kitchen_2")["crm"]
    assert kept["by"] == "program" and kept["status"] == "match" and kept["url"] == CRM_URL
    # saved again: the kept answer, never a second lookup; Telegram's message is as it was
    saved(wa, b"v2", [placed(EDGE_1), placed(EDGE_2)], name="1234567 Jane Roe Kitchen_2")
    assert len(look.asked) == 1 and len(wa.gw.calls) == 2 and wa.gw.calls[-1]["text"].splitlines()[1] == "Moraware: " + CRM_URL
    assert all("Moraware" not in t for t in wa.texts())


def test_a_program_of_an_email_is_looked_up_as_that_email(wa, monkeypatch):
    from service import moraware
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    look = Lookups(dict(status="none", why="no job found by the name or the address", candidates=[]))
    monkeypatch.setattr(moraware, "lookup", look)
    plain = wa.examine

    def examine(*a):                                 # the job block of a template it cuts, stored before Moraware was on
        got = plain(*a)
        got["data"]["jobs"] = [dict(email="m1", subject="Jane Roe - kitchen", customer="Jane Roe", received="2026-02-27T21:30:00Z",
                                    areas=["kitchen"], crm=None, lines=["The templater's email of Feb 27 (Jane Roe - kitchen): 1 top."])]
        return got
    monkeypatch.setattr(inbox, "examine", examine)
    saved(wa.known(), b"v1", [placed(EDGE_1)])
    # as the template check looks the email up: its subject, customer, rooms and the shop's day it came (Task 67's window)
    assert look.asked == [dict(subject="Jane Roe - kitchen", customers=["Jane Roe"], when=date(2026, 2, 27), areas=["kitchen"],
                               window=moraware.TEMPLATE_DAYS)]
    assert wa.gw.calls[-1]["text"].splitlines()[:2] == ["🔴 *Demo kitchen*: 1 CRITICAL", "Moraware: job not sure"]
    assert wa.program("Demo kitchen")["crm"]["by"] == "email" and wa.program("Demo kitchen")["crm"]["status"] == "none"


def test_a_lookup_that_did_not_reach_moraware_says_not_sure_and_is_asked_again(wa, monkeypatch):
    from service import moraware
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    look = ByName(dict(status="not reached", why="no answer in 12 s"), SURE)
    monkeypatch.setattr(moraware, "lookup_program", look)
    saved(wa.known(), b"v1", [placed(EDGE_1)])
    assert wa.gw.calls[-1]["text"].splitlines()[1] == "Moraware: job not sure" and wa.program("Demo kitchen")["crm"]["status"] == "not reached"
    saved(wa, b"v2", [placed(EDGE_1), placed(EDGE_2)])
    assert len(look.asked) == 2 and wa.gw.calls[-1]["text"].splitlines()[:2] == ["🔴 *Jane Roe Kitchen*: 2 CRITICAL · saved again",
                                                                                "Moraware: " + CRM_URL]


def test_no_lookup_when_moraware_or_whatsapp_is_off_or_the_job_block_has_the_job(wa, monkeypatch):
    from service import moraware
    look = Lookups(SURE)
    monkeypatch.setattr(moraware, "lookup", look)
    monkeypatch.setattr(moraware, "lookup_program", look)
    saved(wa.known(), b"v1", [placed(EDGE_1)])                       # Moraware off: as before Task 70
    assert look.asked == [] and wa.gw.calls[-1]["text"].splitlines()[1] == "Moraware: no job found"
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    with_job(wa, monkeypatch, dict(status="match", strength="sure", job_id=101, name="Jane Roe_Kitchen", url="https://crm.example/sys/job/101"))
    saved(wa, b"v2", [placed(EDGE_1), placed(EDGE_2)])               # the job block has the job: no lookup
    assert look.asked == [] and wa.gw.calls[-1]["text"].splitlines()[1] == "Moraware: https://crm.example/sys/job/101"
    monkeypatch.delenv("CNC_WHATSAPP_URL")
    monkeypatch.setattr(inbox, "examine", wa.examine)
    saved(wa, b"v3", [placed(EDGE_2)])                               # WhatsApp off: Telegram's message needs no lookup
    assert look.asked == [] and len(wa.sent) == 3


def test_the_question_of_the_orchestrator_is_its_one_ask_line(agent, monkeypatch):
    monkeypatch.setenv("CNC_WHATSAPP_URL", WA_URL)
    gw = Gateway()
    monkeypatch.setattr(inbox, "WA_NOTIFY", gw)
    agent.use(Script([("tools", [("cnc", {"program": "Demo kitchen"})]),
                      ("answer", dict(whose="programmer", why=WHY_PAT, question=ASK_PAT, urgency="before cutting", findings=["F1"]))]))
    saved(agent, b"v1", [EDGE_1, SINK_W])
    lines = gw.calls[0]["text"].splitlines()
    assert lines[-1] == "*Ask Pat:* “" + ASK_PAT + "”" and "Whose" not in gw.calls[0]["text"] and "Why" not in gw.calls[0]["text"]
    assert "<b>Whose:</b>" in agent.sent[0]["text"]                     # Telegram keeps all three lines
    # a long question and long lines: the lines give way first, then the question, and the text stays within the limit
    sp = dict(head=["🔴 *Demo kitchen*: 6 WARNINGS", "Moraware: no job found", "Program: Demo kitchen"], more=0, tail=[],
              rows=[("WARNING", "Pieces too close", "Pieces A and B are 3/8\" apart for 76\", each edge cut by its own pass " * 3)] * 6)
    out = whatsapp.text(sp, ("Ask Pat:", "Can you " + "move piece A in from the slab's edge and " * 7 + "send it again?"))
    assert len(out) <= whatsapp.MAX and out.splitlines()[-1].startswith("*Ask Pat:* “Can you move piece A") and len(out.splitlines()) == 10


def test_a_test_upload_says_test_in_front_and_on_the_sheet(wa):
    data = b"program"
    wa.findings[sha(data)] = [placed(SINK_W)]
    wa.upload("Demo kitchen.mpf", data, test=True)
    wa.beat(test=True)
    wa.sweep()
    (call,) = wa.gw.calls
    assert call["test"] is True and call["text"].startswith("[TEST] 🟠 *Demo kitchen*: 1 WARNING")
    assert call["media"][0]["caption"] == "[TEST] Demo kitchen: 1 WARNING" and not call["media"][1]["caption"].startswith("[TEST]")


# ---------------------------------------------------------------------------------------------------------------------
# which messages go
# ---------------------------------------------------------------------------------------------------------------------
def test_only_reports_with_a_critical_or_a_warning_and_clean_now_go_to_whatsapp(wa, monkeypatch):
    monkeypatch.delenv("CNC_POST")                                       # every checked program gets a Telegram message
    saved(wa.known(), b"v1", [NOTE_N])                                   # clean: Telegram only
    assert wa.gw.calls == [] and len(wa.sent) == 1
    (msg,) = [m for m in wa.messages() if m["kind"] == "program"]
    assert msg["channels"] == ["telegram"] and "whatsapp" not in msg
    saved(wa, b"v2", [placed(SINK_W)])                                   # a WARNING: both
    saved(wa, b"v3", [placed(SINK_W), OPEN_C])                           # saved again, nothing changed: both
    saved(wa, b"v4", [])                                                 # clean now: both, its text only
    assert [c["text"].splitlines()[0] for c in wa.gw.calls] == ["🟠 *Demo kitchen*: 1 WARNING",
                                                               "🟠 *Demo kitchen*: 1 WARNING · saved again, nothing changed",
                                                               "✅ *Demo kitchen*: clean now"]
    assert wa.gw.calls[2]["media"] == [] and wa.gw.calls[2]["text"].splitlines()[-2:] == ["No CRITICAL or WARNING left in the cuts.", NONE_FITS]
    assert len(wa.sent) == 4
    # the courier's own messages, a summary and a failed check never go there
    inbox.queue(wa.store, "", "courier-x-silent", "courier", "<b>The courier on X has not been heard from.</b>")
    inbox.queue(wa.store, "", "summary-x", "summary", "the first day on X")
    wa.sweep()
    assert len(wa.gw.calls) == 3 and len(wa.sent) == 6


def test_a_message_queued_while_whatsapp_was_off_never_goes_there(wa, monkeypatch):
    monkeypatch.delenv("CNC_WHATSAPP_URL")
    saved(wa.known(), b"v1", [placed(SINK_W)])
    assert wa.photos_back and wa.asked_photos[-1].get("hd") is None      # no picture at twice the density while it is off
    (msg,) = [m for m in wa.messages() if m["kind"] == "program"]
    assert msg["channels"] == ["telegram"] and msg["delivered"] and wa.store.get("state/outbox.json")["waiting"] == []
    monkeypatch.setenv("CNC_WHATSAPP_URL", WA_URL)
    wa.sweep()
    assert wa.gw.calls == []
    status = wa.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()["settings"]
    assert status["channels"] == ["telegram", "whatsapp"] and status["whatsapp"] == "set" and status["whatsapp_pictures"] == "png"


# ---------------------------------------------------------------------------------------------------------------------
# each chat on its own
# ---------------------------------------------------------------------------------------------------------------------
def test_whatsapp_down_never_posts_to_telegram_again(wa):
    wa.gw.down = True
    saved(wa.known(), b"v1", [placed(SINK_W)])
    msg = next(m for m in wa.messages() if m["kind"] == "program")
    assert msg["delivered"] and msg["tries"] == 1 and msg["whatsapp"]["delivered"] is None and msg["whatsapp"]["tries"] == 1
    assert msg["whatsapp"]["last_error"] == "n8n answered 500" and msg["id"] in wa.store.get("state/outbox.json")["waiting"]
    out = wa.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()["outbox"]
    assert [(m["id"], m["delivered"] is not None, m["whatsapp"]["tries"], m["whatsapp"]["posts"]) for m in out] == [(msg["id"], True, 1, 3)]
    wa.tick(seconds=299)
    wa.sweep()
    assert len(wa.gw.calls) == 1                                         # its waits count from the end of a try: 5 minutes
    wa.gw.down = False
    wa.tick(seconds=2)
    wa.sweep()
    assert len(wa.gw.calls) == 2 and len(wa.sent) == 1                   # Telegram got it once
    msg = wa.store.get(f"outbox/{msg['id']}.json")
    assert msg["whatsapp"]["delivered"] and msg["whatsapp"]["tries"] == 2 and msg["whatsapp"]["posted"] == 3
    assert wa.store.get("state/outbox.json")["waiting"] == []


def test_telegram_down_never_posts_to_whatsapp_again(wa):
    wa.down = True
    saved(wa.known(), b"v1", [placed(SINK_W)])
    assert len(wa.gw.calls) == 1 and len(wa.gw.group) == 3
    for _ in range(3):
        wa.tick(minutes=6)
        wa.sweep()
    msg = next(m for m in wa.messages() if m["kind"] == "program")
    assert msg["tries"] == 3 and msg["delivered"] is None and msg["whatsapp"]["tries"] == 1 and len(wa.gw.calls) == 1
    wa.down = False
    wa.tick(minutes=31)
    wa.sweep()
    assert len(wa.gw.calls) == 1 and wa.store.get(f"outbox/{msg['id']}.json")["delivered"]


def test_a_try_again_begins_at_the_first_post_that_did_not_go(wa):
    wa.gw.fail_at = 2                                                    # the text and the sheet went, the first close-up did not
    saved(wa.known(), b"v1", [placed(EDGE_1), placed(SINK_W)])
    msg = next(m for m in wa.messages() if m["kind"] == "program")["whatsapp"]
    assert msg["posted"] == 2 and msg["delivered"] is None and msg["last_error"] == "2 of 4 posts went: the gateway answered 500"
    wa.tick(minutes=6)
    wa.sweep()
    assert [c["from"] for c in wa.gw.calls] == [0, 2]
    assert [p[0] for p in wa.gw.group] == ["text", "image", "image", "image"]          # each post once, in its order
    assert [p[2].split(" ", 1)[0] for p in wa.gw.group[2:]] == ["1/2", "2/2"]


def test_five_tries_at_most_then_given_up_and_shown(wa):
    wa.gw.down = True
    saved(wa.known(), b"v1", [placed(SINK_W)])
    for _ in range(8):
        wa.tick(minutes=121)
        wa.sweep()
    msg = next(m for m in wa.messages() if m["kind"] == "program")
    assert msg["whatsapp"]["tries"] == 5 and msg["whatsapp"]["gave_up"] is True and len(wa.gw.calls) == 5
    (row,) = wa.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()["outbox"]
    assert row["whatsapp"]["gave_up"] is True and row["delivered"]


def test_cnc_channels_turns_either_chat_off(wa, monkeypatch):
    monkeypatch.setenv("CNC_CHANNELS", "telegram")
    saved(wa.known(), b"v1", [placed(SINK_W)])
    assert wa.gw.calls == [] and len(wa.sent) == 1 and wa.asked_photos[-1].get("hd") is None
    monkeypatch.setenv("CNC_CHANNELS", "whatsapp")
    saved(wa, b"v2", [placed(SINK_W), placed(EDGE_1)])
    assert len(wa.sent) == 1 and len(wa.gw.calls) == 1
    msg = next(m for m in wa.messages() if m["kind"] == "program" and m["id"].endswith("-2"))
    assert msg["channels"] == ["whatsapp"] and msg["delivered"] is None and wa.store.get("state/outbox.json")["waiting"] == []
    monkeypatch.setenv("CNC_CHANNELS", "fax")                            # nothing it knows: both, and the status says so
    assert inbox.channels() == (["telegram", "whatsapp"], "CNC_CHANNELS names no chat this service knows (fax): both are on")


def test_whatsapp_turned_off_while_a_message_waits_for_it(wa, monkeypatch):
    wa.gw.down = True
    saved(wa.known(), b"v1", [placed(SINK_W)])
    monkeypatch.delenv("CNC_WHATSAPP_URL")                               # off: nothing waits for it any more
    wa.sweep()
    assert wa.store.get("state/outbox.json")["waiting"] == [] and len(wa.gw.calls) == 1


def test_a_repost_can_go_to_whatsapp_alone_and_say_test(wa):
    saved(wa.known(), b"v1", [placed(SINK_W)])
    assert len(wa.sent) == 1 and len(wa.gw.calls) == 1
    pk = f"saw-pc/{inbox.program_key('Demo kitchen')}"
    wa.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r1", programs=[pk], channels=["whatsapp"], test=True))
    wa.tick(minutes=1)
    wa.sweep()
    assert len(wa.sent) == 1 and len(wa.gw.calls) == 2 and wa.gw.calls[1]["text"].startswith("[TEST] 🟠 *Demo kitchen*: 1 WARNING")
    msg = wa.store.get(f"outbox/{wa.gw.calls[1]['id']}.json")
    assert msg["channels"] == ["whatsapp"] and msg["test"] is True and msg["text"].startswith("[TEST] <b>CNC check (beta)</b>")
    ver = wa.program("Demo kitchen")["versions"][wa.program("Demo kitchen")["decided"]]
    assert "repost_to" not in ver and "repost_test" not in ver           # for that one message only
    saved(wa, b"v2", [placed(SINK_W), placed(EDGE_1)])                   # the next save: both chats, as usual
    assert len(wa.sent) == 2 and len(wa.gw.calls) == 3 and not wa.gw.calls[2]["text"].startswith("[TEST]")


def test_a_test_repost_posts_a_program_that_came_asked_for(wa, monkeypatch):
    """A program that came with older files the shop asked for is checked quietly; re-posted as it was, it stays quiet;
    re-posted as a test (Task 69's: to WhatsApp alone, "[TEST]" in front), it is posted."""
    from test_inbox import Shelf, ask, decided, request_of
    monkeypatch.delenv("CNC_SCOPE")
    shelf = Shelf(wa.known()).old(1)
    data = shelf.files["Old 00.mpf"][0]
    wa.findings[sha(data)], wa.verdicts[sha(data)] = [placed(EDGE_1), placed(SINK_W)], "name"
    shelf.beat()
    ask(wa, last="2025-10-31")
    wa.tick(minutes=1)
    shelf.send(shelf.beat())
    wa.tick(seconds=30)
    shelf.beat()
    assert request_of(wa)["closed"]
    wa.sweep()
    assert [m["kind"] for m in wa.sent] == ["summary"] and wa.gw.calls == [] and decided(wa, "Old 00")["message"] is None
    pk = f"saw-pc/{inbox.program_key('Old 00')}"
    wa.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r1", programs=[pk]))
    wa.tick(minutes=1)
    wa.sweep()
    assert len(wa.sent) == 1 and wa.gw.calls == []                       # as it was: quiet
    wa.store.update(inbox.REPOST_REQUEST, lambda old: dict(schema=1, id="r2", programs=[pk], channels=["whatsapp"], test=True))
    wa.tick(minutes=1)
    wa.sweep()
    assert len(wa.sent) == 1 and [c["text"].splitlines()[0] for c in wa.gw.calls] == ["[TEST] 🔴 *Old 00*: 1 CRITICAL, 1 WARNING"]
    assert [m["caption"].split(" *")[0] for m in wa.gw.calls[0]["media"]] == ["[TEST] Old 00: 1 CRITICAL, 1 WARNING", "1/2 🔴", "2/2 🟠"]


# ---------------------------------------------------------------------------------------------------------------------
# the pictures as WhatsApp gets them
# ---------------------------------------------------------------------------------------------------------------------
def png_of(w, h):
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGBA", (w, h), (255, 255, 255, 255)).save(out, "PNG")
    return out.getvalue()


def test_pictures_go_at_full_size_up_to_4096_px_or_as_jpeg(monkeypatch):
    from PIL import Image
    sheet = png_of(3900, 2250)
    assert whatsapp.png_size(sheet) == (3900, 2250) and whatsapp.image(sheet) == (sheet, "image/png", ".png")      # as drawn
    big, mime, ext = whatsapp.image(png_of(5000, 1000))
    assert Image.open(io.BytesIO(big)).size == (4096, 819) and (mime, ext) == ("image/png", ".png")
    jpeg, mime, ext = whatsapp.image(sheet, "jpeg")
    with Image.open(io.BytesIO(jpeg)) as im:
        assert im.format == "JPEG" and im.size == (3900, 2250) and (mime, ext) == ("image/jpeg", ".jpg")
    assert whatsapp.image(PNG, "jpeg") == (PNG, "image/png", ".png")     # bytes that are no picture go as they are
    monkeypatch.setenv("CNC_WHATSAPP_FORMAT", "JPEG")
    assert whatsapp.picture_format() == "jpeg"


def test_the_jpeg_and_sheet_file_settings_change_what_is_sent(wa, monkeypatch):
    monkeypatch.setenv("CNC_WHATSAPP_FORMAT", "jpeg")
    monkeypatch.setenv("CNC_WHATSAPP_SHEET_FILE", "yes")
    real = png_of(1080, 1080)
    wa.photos_back = lambda data, ask: dict(photos=[dict(id="F1", caption="c", png=real, hd=real)], failed=[])
    saved(wa.known(), b"v1", [placed(SINK_W)])
    media = wa.gw.calls[0]["media"]
    assert [(m["as"], m["mimetype"], m["name"][-4:]) for m in media] == [("image", "image/png", ".png"),       # the sheet: no picture
                                                                         ("document", "image/png", ".png"),    # the sheet as a file
                                                                         ("image", "image/jpeg", ".jpg")]       # the close-up
    assert wa.client.get("/cnc/status", headers={"X-Api-Key": KEY}).json()["settings"]["whatsapp_pictures"] == "jpeg and the sheet as a file"


# ---------------------------------------------------------------------------------------------------------------------
# the way to the automation
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("url, why", [
    ("", "not set: WhatsApp is off"),
    ("http://made-up.n8n.cloud/webhook/x", "refused: the address is not https"),
    ("https://evil-n8n.cloud/webhook/x", "refused: the host is not an allowed one"),
    ("https://user:pw@made-up.n8n.cloud/webhook/x", "refused: the address has a user name, a port or no host"),
])
def test_whatsapps_address_has_the_rule_of_the_telegram_one(monkeypatch, url, why):
    monkeypatch.setenv("CNC_WHATSAPP_URL", url)
    monkeypatch.delenv("CNC_CHANNELS", raising=False)
    assert inbox.whatsapp_address() == (None, why) and inbox.on("whatsapp") is False


def test_the_message_goes_with_the_checker_key_and_the_answer_says_how_far_it_got(monkeypatch):
    import httpx
    seen, answers = [], []

    def post(url, **kw):
        seen.append(kw)
        return answers.pop(0)
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    body = dict(id="m1", text="t", media=[], total=3, **{"from": 0})
    answers[:] = [httpx.Response(200, json=dict(ok=True, sent=3, total=3)), httpx.Response(200, json=dict(ok=False, sent=1, total=3, error="Bad Request")),
                  httpx.Response(500), httpx.Response(200, text="not json"), httpx.Response(200, json=dict(ok=True, sent=2, total=3))]
    assert inbox.send_to_whatsapp(WA_URL, body) == (True, None, 3)
    assert inbox.send_to_whatsapp(WA_URL, body) == (False, "1 of 3 posts went: Bad Request", 1)
    assert inbox.send_to_whatsapp(WA_URL, body) == (False, "n8n answered 500", None)
    assert inbox.send_to_whatsapp(WA_URL, body) == (False, "n8n's answer could not be read", None)
    assert inbox.send_to_whatsapp(WA_URL, body)[:2] == (False, "2 of 3 posts went")           # "ok" with posts missing is not
    assert all(kw["headers"] == {"X-Api-Key": KEY} and kw["follow_redirects"] is False and kw["timeout"] == inbox.WHATSAPP_TIMEOUT_S
               for kw in seen)
