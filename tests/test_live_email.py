"""Task 75 (2026-12-23): the email goes to the templater himself, with the team in copy; its lists and its photos say the
same; and a sink lip that is not written is asked (since Task 79 in the list of its area alone).

The shop: "Now I want template checker to actually reply to [the templater's] messages via email with all people in copy",
"Agent must always question [the templater] what are sink lips in case in dxf sink is programmed and sink lip is not stated
in the email". Made-up drawings only; the names and the addresses are made up too."""
import base64
import email
import email.policy
import json
import os
import re
import sys
from html import escape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import canvas  # noqa: E402
import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from service import app as svc  # noqa: E402
from service import email_note, email_preview, moraware, review  # noqa: E402
from test_checker import wall_case  # noqa: E402
from test_email_note import LIVE, TEST, drawing, entry, finding, parsed  # noqa: E402
from test_review import FakeClient, answer, use  # noqa: E402
from test_service import KEY, as_json_files, post_json  # noqa: E402

TEAM = ["ann@example.com", "bob@example.com"]
SIDES = r"[A-Z]+\d+"
SURE = dict(status="match", strength="sure", job_id=1, name="Jane Doe", url="https://crm.example/sys/job/1", list="Leads", template="2026-12-23",
            template_read=True, email_day="2026-12-23", matched_by=["name"], note=None, said=None,
            forms=[dict(room="Kitchen", backsplash="Tile", sink_type="Customer's Sink (Jobsite)", sink_installed="Undermount")])


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "TEMPLATER_NAME", "MORAWARE_BRIDGE_URL", "JOB_STORE", "REVIEW_MODEL", "REVIEW_TIMEOUT", "REVIEW_EFFORT"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    return TestClient(svc.app)


def expand(refs):
    """'A1–A3, B1' -> {'A1', 'A2', 'A3', 'B1'}"""
    out = set()
    for a, b in re.findall(rf"({SIDES})(?:–({SIDES}))?", refs):
        letter = a.rstrip("0123456789")
        out |= {f"{letter}{n}" for n in range(int(a[len(letter):]), int((b or a)[len(letter):]) + 1)}
    return out


def listed(text):
    """Every label the email's lists name."""
    out = set()
    for ln in text.splitlines():
        if ln[:2] in ("! ", "? ", "✕ "):
            for refs in re.findall(rf"\(({SIDES}(?:(?:–|, ){SIDES})*)\)", ln):
                out |= expand(refs)
    return out


# ---------------------------------------------------------------------------- the copies, the sender's name, the header
def message(block, note=None, answers=None):
    note = note or email_note.build("Jane Doe", [drawing([])])
    return parsed(email_note.raw(note, {}, dict(email_note.settings(block), answers=answers)))


def test_a_live_email_goes_to_the_templater_with_the_team_in_copy():
    msg = message(dict(LIVE, cc=TEAM, from_name="Sam Hill"), answers="18f0a1b2c3")
    assert msg["To"] == "pat@example.com" and msg["Cc"] == "ann@example.com, bob@example.com" and msg["Bcc"] is None
    assert msg["From"] == "Sam Hill <shop@example.com>"
    assert msg["In-Reply-To"] == msg["References"] == "<abc-123@mail.example.com>"
    assert msg["X-Template-Check"] == "18f0a1b2c3" and msg["Subject"] == "Re: Jane Doe"
    assert "Live, this goes to" not in msg.get_body(("plain",)).get_content()


def test_a_test_email_has_no_copy_and_says_who_would_get_it_live(tmp_path, client):
    body = post_json(client, dict(subject="Jane Doe", message_id="18f0a1b2c3", files=as_json_files(synthetic.vanity(str(tmp_path))),
                                  email=dict(TEST, cc=TEAM, from_name="Sam Hill"))).json()["email"]
    msg = parsed(body["raw"])
    assert body["error"] is None and body["mode"] == "test"
    assert msg["To"] == "owner@example.com" and msg["Cc"] is None and msg["X-Template-Check"] == "18f0a1b2c3"
    assert msg["Subject"].startswith("[TEST] ") and msg["In-Reply-To"] is None
    last = "Live, this goes to: pat@example.com; copy: ann@example.com, bob@example.com"
    assert body["text"].rstrip().splitlines()[-2:] == ["AI (test): review off", last]
    assert re.sub(r"<[^>]+>", " ", body["html"]).split("AI (test): review off")[1].split() == last.split()     # the very bottom
    assert body["text"].startswith("AI template check")                       # the automation knows our emails by it, too


def test_the_old_automation_goes_on_as_before(tmp_path, client):
    """The workflow of before Task 75 sends no `cc`: its test emails stay as they are."""
    body = post_json(client, dict(subject="Jane Doe", files=as_json_files(synthetic.vanity(str(tmp_path))), email=TEST)).json()["email"]
    msg = parsed(body["raw"])
    assert body["error"] is None and "Live, this goes to" not in body["text"]
    assert msg["From"] == "shop@example.com" and msg["Cc"] is None and msg["X-Template-Check"] is None


def test_nobody_in_copy_is_said_too():
    assert email_note.settings(dict(TEST, cc=[]))["would"] == "Live, this goes to: pat@example.com; copy: nobody"


def test_an_address_is_in_copy_once():
    assert email_note.settings(dict(LIVE, cc=["ann@example.com", " Ann@Example.com ", "bob@example.com"]))["cc"] == TEAM


@pytest.mark.parametrize("cc", ["ann@example.com", ["ann"], [None], ["ann@example.com\r\nBcc: x@example.com"], ["a@example.com, b@example.com"],
                                [f"p{k}@example.com" for k in range(21)]])
@pytest.mark.parametrize("block", [TEST, LIVE])
def test_unusable_copies_are_refused(block, cc):
    with pytest.raises(email_note.EmailSettings):
        email_note.settings(dict(block, cc=cc))


def test_twenty_copies_are_fine():
    assert len(email_note.settings(dict(LIVE, cc=[f"p{k}@example.com" for k in range(20)]))["cc"]) == 20


@pytest.mark.parametrize("name,shown", [
    ("Sam Hill", "Sam Hill <shop@example.com>"), ("Sam  Hill-Roe Jr.", '"Sam Hill-Roe Jr." <shop@example.com>'),
    ("Sam Hill (shop)", '"Sam Hill (shop)" <shop@example.com>'), ("", "shop@example.com"), (None, "shop@example.com"), (5, "shop@example.com"),
    ('Sam "x" Hill', "shop@example.com"), ("Sam <boss@example.com>", "shop@example.com"), ("Sam\r\nBcc: x@example.com", "shop@example.com"),
    ("Sam, Hill", "shop@example.com"), ("S" * 61, "shop@example.com"), ("sam@example.com", "shop@example.com")])
def test_only_a_plain_name_goes_in_from(name, shown):
    block = dict(LIVE, from_name=name)
    assert email_note.settings(block)["sender"] == shown
    msg = message(block)
    assert msg["From"].addresses[0].addr_spec == "shop@example.com" and msg["Bcc"] is None


@pytest.mark.parametrize("answers", [None, "", "a b", "x\r\nBcc: x@example.com", "é", "x" * 201])
def test_only_a_plain_message_id_goes_in_the_header(answers):
    msg = message(LIVE, answers=answers)
    assert msg["X-Template-Check"] is None and msg["Bcc"] is None


# ---------------------------------------------------------------------------- Moraware's line in a live email
def test_the_live_line_is_short_and_only_for_a_sure_match():
    assert moraware.short_line(SURE) == "Moraware: Jane Doe, backsplash Tile, sink Customer's Sink (Jobsite)"
    assert "sink Customer's Sink (Jobsite) Undermount" in moraware.line(SURE)                          # the long one has it all
    bare = dict(SURE, forms=[dict(room="Kitchen", backsplash="", sink_type=None, sink_installed=None)])
    assert moraware.short_line(bare) == "Moraware: Jane Doe"                           # nothing that is "not given"
    assert moraware.short_line(dict(SURE, forms=[])) == "Moraware: Jane Doe"
    for other in (None, dict(status="not reached"), dict(status="none", why="no match", candidates=[]),
                  dict(SURE, strength="number"), dict(SURE, strength="weak", template="2026-12-01")):
        assert moraware.short_line(other) is None


@pytest.mark.parametrize("crm,live", [(SURE, "Moraware: Jane Doe, backsplash Tile, sink Customer's Sink (Jobsite)"),
                                      (dict(status="none", why="no match", candidates=[]), None), (dict(status="not reached"), None),
                                      (dict(SURE, strength="weak", template="2026-12-01"), None)])
def test_a_live_email_has_the_short_line_and_a_test_email_the_whole_one(crm, live):
    files = [dict(drawing([]), name="jane doe - kitchen_Exploded View.dxf")]
    say = {m: svc.templater_email("Jane Doe", files, None, {}, b, crm)["text"] for m, b in (("live", LIVE), ("test", TEST))}
    assert [ln for ln in say["test"].splitlines() if ln.startswith("Moraware")][0].startswith(moraware.line(crm))
    assert [ln.split(" https://")[0] for ln in say["live"].splitlines() if "Moraware" in ln] == ([live] if live else [])
    assert ("https://crm.example/sys/job/1" in say["live"]) is bool(live)


def test_the_line_with_a_details_form_for_each_room():
    """One drawing: the form of its room, in the test email as in the live one. Several: the test email names each room's value, the live one none."""
    crm = dict(SURE, forms=[dict(room="Kitchen", backsplash="Tall", sink_type="Customer's Sink (Jobsite)", sink_installed="Undermount"),
                            dict(room="Bath", backsplash='4"', sink_type="N/A", sink_installed="")])

    def said(mode, *areas):
        text = svc.templater_email("Jane Doe", [room(a) for a in areas], None, {}, mode, crm)["text"]
        return [ln.split(" https://")[0] for ln in text.splitlines() if ln.startswith("Moraware")][0]
    assert said(TEST, "kitchen").endswith("backsplash Tall, sink Customer's Sink (Jobsite) Undermount")
    assert said(LIVE, "kitchen") == "Moraware: Jane Doe, backsplash Tall, sink Customer's Sink (Jobsite)"
    assert said(TEST, "kitchen", "bath").endswith("backsplash Tall (Kitchen), 4\" (Bath), sink Customer's Sink (Jobsite) Undermount (Kitchen), N/A (Bath)")
    assert said(LIVE, "kitchen", "bath") == "Moraware: Jane Doe"


# ---------------------------------------------------------------------------- the sink lip
def lip(n, label=None, at=(0, 0)):
    x = finding(n, "CHECK", "Sink", "Pat, please advise the sink lip: customer's sink", many="Pat, please advise the sink lips: {n} customer's sinks")
    return dict(x, label=label, at=list(at) if at else None, email=dict(x["email"], asks="lip"))


def room(area, *findings):
    return dict(drawing(list(findings)), name=f"jane doe - {area}_Exploded View.dxf", job=dict(name=f"jane doe - {area}", area=area, type="vanity"))


def test_the_lip_is_asked_once_in_the_list_of_its_area():
    """Task 75 had a second, blue row on top of the email. The shop, 2026-12-23: "under each general photo there should be a checkkist with
    qeustuons if any": the head has the number of questions, the question stands in its area's list."""
    files = [room("bath 2", lip(1, "A1")), room("kitchen"), room("powder", lip(1, "C1"), lip(2, "C2"))]
    note = email_note.build("Jane Doe", files, templater="Pat", crm=("Moraware: Jane Doe", None))
    lines = note["text"].splitlines()
    assert lines[2:6] == ["3 drawings  ·  2 questions for Pat", "Moraware: Jane Doe", "", "A · BATH 2"]
    assert [ln for ln in lines if "advise the sink lip" in ln] == ["? Sink (A1): Pat, please advise the sink lip: customer's sink",
                                                                  "? Sink (C1, C2): Pat, please advise the sink lips: 2 customer's sinks"]
    assert note["counts"] == dict(drawings=3, look=0, questions=2) and note["html"].count("advise the sink lip") == 2
    row = note["html"][note["html"].index(">A · Bath 2<"):note["html"].index("advise the sink lip:")]
    assert email_note.MARK["ask"][2] in row                                                          # a blue row


def test_no_lip_is_asked_when_the_email_gives_it(tmp_path):
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=None)
    asked = email_note.build("Jane Doe", [entry(path)], templater="Pat")["text"]
    assert asked.count("advise the sink lip") == 1
    assert "advise the sink lip" not in email_note.build("Jane Doe", [entry(path, "Sink lip 1 inch")], templater="Pat")["text"]


def test_the_automation_can_see_that_the_lip_was_asked():
    """The workflow looks for these words in our email's text: they must hold for one lip and for several."""
    for files in ([room("bath 2", lip(1, "A1"))], [room("bath 2", lip(1, "A1"), lip(2, "A2"))], [room("bath 2", lip(1, "A1")), room("bath 3", lip(1, "B1"))]):
        assert re.search(r"please advise the sink lip", email_note.build("Jane Doe", files, templater="Pat")["text"], re.I)


def test_the_review_never_lowers_the_question_on_the_lip(tmp_path):
    f = dict(entry(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=None)))
    (x,) = [x for x in f["findings"] if (x.get("email") or {}).get("asks") == "lip"]
    assert x["severity"] == "CHECK" and "please advise the sink lip" in x["title"].lower()
    for level in ("NOTE", "INFO"):
        raw = dict(summary="s", findings=[dict(id=f"D1-{x['id']}", verdict="lower", new_severity=level, note="A photo shows the sink.")],
                   questions_for_templater=[], job_reading=None)
        out = review.check(raw, [f], [])
        assert out["findings"] == [] and out["rejected"][0]["reason"].startswith("the sink lip is always asked: never lowered")
    for words in (review.SYSTEM, review.REVIEWER_SYSTEM):
        assert "Never lower the question on a sink's lip" in words


# ---------------------------------------------------------------------------- the list and the photos say the same
def marks(res, folder, **kw):
    """The pins on the email's photos, {label: F number}, the photos, and what each one shows."""
    pics, seen = painted.email(res, folder, focus=markup.pick_focus([res], {0: kw.get("levels") or {}}).get(0, ()), **kw)
    on = {}
    for label, it in (x for p in seen for x in p.pins.items()):
        assert on.setdefault(label, it.tag[1]) == it.tag[1]                    # one label, one finding, on every photo
    assert set(seen[0].pins) == set(on) == set(pics[0]["labels"])              # the area's own photo has them all
    return on, pics, seen


def told(f, labels, pics, levels=None):
    """The email of one drawing with these labels, at these levels."""
    svc.give_labels([f], {0: {f"F{i}": lab for i, lab in labels.items()}})
    rev = dict(ok=True, questions=[], findings=[dict(ref=f"D1-F{i}", verdict="lower", new_severity=lv, note="so") for i, lv in (levels or {}).items()])
    return email_note.build("Jane Doe", [f], rev, pictures={1: pics})["text"]


def wall_kitchen(folder):
    os.makedirs(folder, exist_ok=True)
    return next(os.path.join(folder, n) for n in os.listdir(folder) if n.endswith(".dxf")) if wall_case(folder, 5.25) else None


@pytest.mark.parametrize("make", [synthetic.three_levels, synthetic.crowded_l, synthetic.two_groups, synthetic.standing_bar, synthetic.gappy_kitchen,
                                  synthetic.black_corner, synthetic.no_area, synthetic.green_box], ids=lambda f: f.__name__)
def test_every_label_in_the_list_is_on_the_photo_and_the_other_way(tmp_path, make):
    path = make(str(tmp_path))
    res = tc.run(path)
    first, pics, _ = marks(res, tmp_path / "e")
    by_number = {i: f for i, f in markup.numbered(res)}
    assert first and listed(told(entry(path), res["labels"], pics)) == set(first)
    assert all(res["labels"][i] == lab for lab, i in first.items())
    # one finding lowered to a note: its mark is gone from the list and the photo, and every other label stays
    for i in list(first.values())[:2]:
        if by_number[i].severity == "CRITICAL":
            continue
        again, pics2, _ = marks(res, tmp_path / f"l{i}", levels={i: "NOTE"})
        text = told(entry(path), res["labels"], pics2, {i: "NOTE"})
        assert again == {lab: n for lab, n in first.items() if n != i} and listed(text) == set(again)


def test_a_finding_with_no_place_has_no_label_anywhere(tmp_path):
    """Task 75: a question about the whole drawing was A8 in the list and nowhere else. The sheet's card says it with no pin (Task 76). (It was "job
    type not known", which nothing asks any more since Task 84; so the question is put in here.)"""
    path = synthetic.vanity(str(tmp_path))
    res, checked = tc.run(path), entry(path)
    asked = tc.Finding("R0", "CHECK", "drawing", "which way do the veins run?", ["Nothing says it."], email=tc.mail("Drawing", "which way do the veins run?"))
    res["findings"].append(asked)
    checked["findings"].append(dict(checked["findings"][0], id=f"F{len(res['findings'])}", rule="R0", severity="CHECK", piece="drawing", piece_no=None,
                                    title=asked.title, lines=asked.lines, at=None, email=asked.email))
    first, pics, _ = marks(res, tmp_path / "e")
    (i,) = [i for i, f in markup.numbered(res) if f is asked]
    assert first and res["labels"][i] not in first
    text = told(checked, res["labels"], pics)
    (row,) = [ln for ln in text.splitlines() if "do the veins run" in ln]
    assert res["labels"][i] not in row and res["labels"][i] not in listed(text)
    sheet = painted.sheet(res, tmp_path)
    assert "Which way do the veins run?" in sheet.notes and res["labels"][i] not in dict(sheet.card_pins)


def test_a_warning_lowered_to_a_question_keeps_its_mark_in_the_questions_colour(tmp_path):
    res = tc.run(synthetic.three_levels(str(tmp_path)))
    first, *_ = marks(res, tmp_path / "e")
    _, _, (pic, close) = marks(res, tmp_path / "f", levels={first["A2"]: "CHECK"})
    level = {canvas.SEV[lv]: lv for lv in canvas.SEV}
    assert {label: level[it.pill] for label, it in pic.pins.items()} == dict(A1="CRITICAL", A2="CHECK", A3="WARNING", A4="WARNING", A5="WARNING")
    assert set(close.pins) == {"A1"}
    assert [f.severity for f in res["findings"] if f.rule == "R6" and f.at and f.severity != "INFO"] == ["WARNING"]     # the result is not touched


def test_a_critical_the_review_lowers_loses_its_zoomed_photo(tmp_path):
    """Task 79, point 5: "none for a finding the AI review lowers from CRITICAL"."""
    res = tc.run(synthetic.three_levels(str(tmp_path)))
    first, _, seen = marks(res, tmp_path / "e")
    assert [len(p.pins) for p in seen] == [5, 1]
    for level in ("WARNING", "CHECK", "NOTE"):
        assert len(marks(res, tmp_path / level, levels={first["A1"]: level})[2]) == 1


def test_a_lowered_finding_leaves_no_ring_no_exclamation_mark_and_no_amber_number(tmp_path):
    def picture(res, levels):
        return marks(res, tmp_path / "p", levels=levels)[2][0]
    square = tc.run(synthetic.square_corners(str(tmp_path)))
    (corner,) = [i for i, f in markup.numbered(square) if f.rule == "R6" and f.severity == "WARNING"]
    for levels, n in ((None, 1), ({corner: "CHECK"}, 1), ({corner: "NOTE"}, 0)):
        assert sum(g.startswith("m:ring") for g in picture(square, levels).gids) == n, levels
    short = tc.run(synthetic.vanity(str(tmp_path), front=0.75))
    (over,) = [i for i, f in markup.numbered(short) if f.rule == "R1" and f.severity in ("WARNING", "CRITICAL")]
    for levels, col in ((None, canvas.OFF), ({over: "NOTE"}, canvas.OK)):
        (front,) = [it for it in picture(short, levels).tagged("overhang") if it.tag[1].name == "front"]
        assert painted.said(front) == '3/4"' and front.color == col
    wide = tc.run(synthetic.vanity(str(tmp_path), gap=3 / 16))
    walls = [i for i, f in markup.numbered(wide) if f.rule == "R4" and f.severity == "WARNING"]
    for levels, number in ((None, '3/16" !'), ({i: "NOTE" for i in walls}, '3/16"')):
        assert [n for _, n, *_ in painted.walls(picture(wide, levels))] == [number] * 2


def test_a_wall_the_templaters_note_explains_loses_its_dashes_and_words(tmp_path):
    """Task 76: the review may lower a wall with only a red line only when the templater's own note speaks of the installation gap; then its dashes
    and its words go too, and the other wall keeps its own."""
    res = tc.run(synthetic.vanity(str(tmp_path)))
    asked = {f.email["edge"]: i for i, f in markup.numbered(res) if (f.email or {}).get("asks") == "gap"}

    def shown(levels):
        _, _, (pic,) = marks(res, tmp_path / "e", levels=levels)
        return {g["side"].name: d for g, _, d, _ in painted.walls(pic)}, pic.texts.count("installation gap ?"), len(pic.pins)
    assert shown(None) == ({"back": True, "left end": True}, 2, 2)
    assert shown({asked["back"]: "NOTE"}) == ({"back": False, "left end": True}, 1, 1)
    assert shown({i: "NOTE" for i in asked.values()}) == ({"back": False, "left end": False}, 0, 0)


# ---------------------------------------------------------------------------- the same, through the service
def ask(client, *paths, block=LIVE, text=None, subject="Jane Doe"):
    return post_json(client, dict(subject=subject, email_text=text, message_id="m1", files=as_json_files(*paths), email=block)).json()


def lowering(monkeypatch, *verdicts):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key-not-real")
    monkeypatch.setenv("REVIEW_MODE", "single")
    return use(monkeypatch, FakeClient(answer(summary="Fine.", findings=[dict(id=i, verdict="lower", new_severity=lv, note="A cabinet stands there.")
                                                                             for i, lv in verdicts])))


def watch(monkeypatch):
    """Every run of the picture program: where it writes, its options, and {drawing: the labels on its photo}."""
    runs, real = [], svc._markup

    def seen(dxfs, email, out, options, crms, limit):
        got = real(dxfs, email, out, options, crms, limit)
        runs.append((out.name, options, {os.path.basename(p["dxf"]): set(p["labels"]) for p in got["photos"] if not p["focus"]}))
        return got
    monkeypatch.setattr(svc, "_markup", seen)
    return runs


def images(body):
    return [p.get_content() for p in parsed(body["email"]["raw"]).walk() if p.get_content_maintype() == "image"]


def chat(body):
    return [p["png_base64"] for p in body["photos"]]


def test_the_photos_follow_the_review_and_the_sheet_stays(tmp_path, client, monkeypatch):
    path, runs = synthetic.three_levels(str(tmp_path)), watch(monkeypatch)
    plain = ask(client, path)
    name, every = os.path.basename(path), {"A1", "A2", "A3", "A4", "A5"}
    assert listed(plain["email"]["text"]) == every == runs[0][2][name] and [r[0] for r in runs] == ["pictures"]
    ids = {x["label"]: x["id"] for x in plain["files"][0]["findings"] if x.get("label")}
    lowering(monkeypatch, (f"D1-{ids['A2']}", "NOTE"))
    body = ask(client, path)
    assert [r[0] for r in runs[1:]] == ["pictures", "pictures-final"] and "--photos-only" in runs[2][1]
    assert listed(body["email"]["text"]) == every - {"A2"} == runs[2][2][name]
    assert len(images(body)) == len(images(plain)) == 2 and images(body)[0] != images(plain)[0] and images(body)[1] == images(plain)[1]
    assert [base64.b64decode(p) for p in chat(body)] == images(body)                                                    # the chat gets the same ones
    assert [p["png_base64"] for p in body["pictures"]] == [p["png_base64"] for p in plain["pictures"]]                # the sheet, with every mark
    assert {x["label"]: x["id"] for x in body["files"][0]["findings"] if x.get("label")} == ids                              # and labels


def test_only_the_drawings_the_review_changed_are_drawn_again(tmp_path, client, monkeypatch):
    paths, runs = [synthetic.kitchen_run(str(tmp_path)), synthetic.square_corners(str(tmp_path))], watch(monkeypatch)
    plain = ask(client, *paths)
    (x,) = [x for x in plain["files"][1]["findings"] if x["rule"] == "R6" and x["severity"] == "WARNING"]
    lowering(monkeypatch, (f"D2-{x['id']}", "NOTE"))
    body = ask(client, *paths)
    was, now = images(plain), images(body)
    assert len(now) == len(was) == 2 and now[0] == was[0] and now[1] != was[1]             # the first drawing's photo is the same one
    first, second = map(os.path.basename, paths)
    assert set(runs[2][2]) == {second} and x["label"] == "B1"
    assert listed(body["email"]["text"]) == runs[1][2][first] | runs[2][2][second] == listed(plain["email"]["text"]) - {"B1"}


@pytest.mark.parametrize("how", ["no time", "it fails", "it breaks"])
def test_when_they_cannot_be_drawn_again_the_first_photos_go(tmp_path, client, monkeypatch, how):
    path = synthetic.rounded_l(str(tmp_path))
    plain = ask(client, path)
    (x,) = [x for x in plain["files"][0]["findings"] if x["severity"] == "WARNING" and x["at"]][:1]
    lowering(monkeypatch, (f"D1-{x['id']}", "NOTE"))
    real = svc._markup

    def broken(dxfs, email, out, *a):
        if out.name != "pictures-final":
            return real(dxfs, email, out, *a)
        if how == "it breaks":
            raise OSError("no room")
        return None
    monkeypatch.setattr(svc, "_markup", broken)
    if how == "no time":
        monkeypatch.setattr(svc, "FINAL_MIN_S", 10_000)
    body = ask(client, path)
    assert body["email"]["error"] is None and images(body) == images(plain) and len(images(plain)) == 2


def test_moraware_changes_the_marks_as_it_changes_the_list(tmp_path, client, monkeypatch):
    """Task 75: the pictures were drawn without Moraware's answer, so their numbers were not the list's. 5 1/4" to the wall:
    a warning with a stone splash assumed, none with Moraware's tile."""
    path, runs = wall_kitchen(str(tmp_path / "w")), watch(monkeypatch)
    plain = ask(client, path, text="")
    monkeypatch.setattr(svc, "moraware_lookup", lambda items, fields: SURE)
    body = ask(client, path, text="")
    for b, run in zip((plain, body), runs):
        assert listed(b["email"]["text"]) == run[2][os.path.basename(path)] == {
            x["label"] for x in b["files"][0]["findings"] if x["severity"] in ("CRITICAL", "WARNING", "CHECK") and x["at"]}
    warned = [sum(1 for x in b["files"][0]["findings"] if "(R3w)" in x["title"]) for b in (plain, body)]
    assert warned == [1, 0] and len(listed(body["email"]["text"])) == len(listed(plain["email"]["text"])) - 1
    assert images(plain)[0] != images(body)[0]


def test_a_red_cross_and_a_lowered_finding_together(tmp_path, client, monkeypatch):
    """Task 46's second drawing (a cut-out not to be cut) is drawn at the final levels as well; the chat's sheet keeps its marks."""
    path = synthetic.square_corners(str(tmp_path))
    (x,) = [x for x in ask(client, path)["files"][0]["findings"] if x["rule"] == "R6" and x["severity"] == "WARNING"]
    lowering(monkeypatch, (f"D1-{x['id']}", "NOTE"))
    monkeypatch.setattr(svc.cutouts, "crosses", lambda files: {os.path.basename(path): ["p1c1"]})
    runs = watch(monkeypatch)
    body = ask(client, path)
    assert [r[0] for r in runs] == ["pictures", "pictures-crossed"] and {"--cross", "--final"} <= set(runs[1][1])
    assert "--photos-only" not in runs[1][1] and listed(body["email"]["text"]) == runs[1][2][os.path.basename(path)]
    assert x["label"] not in listed(body["email"]["text"]) and [p["kind"] for p in body["pictures"]] == ["markup"]


@pytest.mark.parametrize("subject", ["Jane Doe", None, "", "x" * 300])
def test_the_chats_photos_have_the_job_and_the_area_as_their_words(tmp_path, client, subject):
    """Task 79, point 7: "caption: the area; the first one also the job"; a zoomed photo says what is wrong there."""
    body = ask(client, synthetic.vanity(str(tmp_path)), synthetic.rounded_l(str(tmp_path)), subject=subject)
    first, *rest = body["photos"]
    job = {"Jane Doe": " · Jane Doe", "x" * 300: " · " + "x" * 199 + "…"}.get(subject, "")
    assert first["caption"] == f"Template check{job}\nA · Vanity" and not first["closeup"]
    assert [(p["caption"], p["closeup"]) for p in rest] == [
        ("B · Kitchen L", False), ("B1 · Front overhang: No overhang added at the right and bottom edges", True)]
    assert [p["name"] for p in body["photos"]] == ["demo - vanity_Exploded View photo.png", "demo - kitchen l_Exploded View photo.png",
                                                   "demo - kitchen l_Exploded View B1.png"]
    assert [p["for_file"] for p in body["photos"]] == [body["files"][k]["name"] for k in (0, 1, 1)]
    assert all(base64.b64decode(p["png_base64"]).startswith(b"\x89PNG") for p in body["photos"])


def test_a_fault_in_the_chats_photos_never_fails_the_check(tmp_path, client, monkeypatch):
    monkeypatch.setattr(svc, "chat_photos", lambda *a: 1 / 0)
    body = ask(client, synthetic.vanity(str(tmp_path)))
    assert body["photos"] == [] and len(body["pictures"]) == 1 and len(images(body)) == 1 and body["telegram_html"]


def test_the_raw_message_is_what_the_gmail_api_takes():
    """base64url with no line breaks, the copies inside."""
    raw = email_note.raw(email_note.build("Jane Doe", [drawing([])]), {}, email_note.settings(dict(LIVE, cc=TEAM)))
    assert re.fullmatch(r"[A-Za-z0-9_=-]+", raw) and email.message_from_bytes(base64.urlsafe_b64decode(raw), policy=email.policy.default)["Cc"]


# ---------------------------------------------------------------------------- the preview
def test_the_preview_shows_the_live_answer(tmp_path, capsys):
    """python -m service.email_preview --live --crm --lower: the page as the templater would get it, with made-up addresses."""
    (tmp_path / "crm.json").write_text(json.dumps(SURE), encoding="utf-8")
    path, out = synthetic.three_levels(str(tmp_path)), tmp_path / "out" / "live.html"
    assert email_preview.main([path, "--subject", "Jane Doe", "--live", "--crm", str(tmp_path / "crm.json"), "--lower", "A2=NOTE", "--out", str(out)]) == 0
    text = (out.parent / "live.txt").read_text(encoding="utf-8")
    assert "Moraware: Jane Doe, backsplash Tile, sink Customer's Sink (Jobsite) https://crm.example/sys/job/1" in text.splitlines()
    assert listed(text) == {"A1", "A3", "A4", "A5"} and "AI (test)" not in text
    msg = email.message_from_bytes((out.parent / "live.eml").read_bytes(), policy=email.policy.default)
    assert msg["Subject"] == "Re: Jane Doe" and msg["To"].endswith(".invalid") and msg["In-Reply-To"].endswith(".invalid>")
    assert "2 picture(s)" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="no finding Z9: there are A1"):
        email_preview.main([path, "--lower", "Z9=NOTE", "--out", str(out)])


def test_the_test_rounds_email_is_the_live_one_in_an_envelope_of_its_own(tmp_path):
    """Task 77: before a new version answers the templater, the shop owner gets what it would have sent: the same words and pictures, one
    recipient, "[TEST]" in the subject, a line above it that says what to look at, and who would get it live at its end."""
    path = synthetic.vanity(str(tmp_path))
    live = email_preview.preview([Path(path)], None, "Jane Doe", tmp_path / "live.html", live=True)
    block = {"mode": "test", "from": "shop@example.com", "from_name": "The Shop", "test_to": "owner@example.com", "to": "templater@example.com",
             "cc": ["office@example.com"]}
    first, last = 'Task 78: an exposed end up to 1 1/8" is fine now & <so> on', [email_note.settings(block)["would"], "Made without the AI's part."]
    got = email_preview.preview([Path(path)], None, "Jane Doe", tmp_path / "test.html", live=True, block=block, first=first, last=last)
    assert (got["counts"], got["pictures"]) == (live["counts"], live["pictures"])
    msg = email.message_from_bytes((tmp_path / "test.eml").read_bytes(), policy=email.policy.default)
    assert msg["Subject"] == "[TEST] Re: Jane Doe" and msg["To"] == "owner@example.com" and msg["From"] == "The Shop <shop@example.com>"
    assert [msg[k] for k in ("Cc", "Bcc", "In-Reply-To", "References")] == [None] * 4
    was = email.message_from_bytes((tmp_path / "live.eml").read_bytes(), policy=email.policy.default)
    text, before = (m.get_body(("plain",)).get_content() for m in (msg, was))
    assert text == first + "\n\n" + before.rstrip("\n") + "\n" + "\n".join(last) + "\n"
    page, before = (m.get_body(("html",)).get_content() for m in (msg, was))
    shown = re.sub(r"<[^>]*>", "", page)
    assert shown.startswith(escape(first)) and shown.endswith("".join(escape(x) for x in last))
    assert re.sub(r"<[^>]*>", "", before) == shown[len(escape(first)):-len("".join(escape(x) for x in last))]
    assert [p.get_content() for p in msg.walk() if p.get_content_maintype() == "image"] == [
        p.get_content() for p in was.walk() if p.get_content_maintype() == "image"]
