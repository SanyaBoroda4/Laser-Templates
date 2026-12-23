"""Tests for the email to the templater (service/email_note.py, service/email_preview.py). Made-up drawings only; the
addresses are made up too."""
import base64
import email
import email.policy
import os
import re
import sys

import pytest
from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import markup  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from service import app as svc  # noqa: E402
from service import email_note, email_preview  # noqa: E402
from test_markup import CROWDED, DRAWINGS  # noqa: E402
from test_service import KEY, as_json_files, post_json  # noqa: E402

TEST = dict(mode="test", **{"from": "shop@example.com"}, test_to="owner@example.com", to="pat@example.com")
LIVE = dict(mode="live", **{"from": "shop@example.com"}, test_to="owner@example.com", to="pat@example.com",
            message_id_header="<abc-123@mail.example.com>", thread_id="18f0a")


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def entry(path, text=None):
    """One drawing as the service has it: the checker's JSON."""
    return svc.file_entry(os.path.basename(path), tc.to_dict(tc.run(path, text)), None)


def finding(n, level, row, note, piece='40" top', edge=None, many=None, label=True):
    return dict(id=f"F{n}", rule="R1", severity=level, piece=piece, title="made up", lines=[], at=[0, 0],
                email=dict(row=row, note=note, edge=edge, many=many, label=label) if row else None)


def drawing(findings, checklist=(), tops=2):
    """A made-up result with `tops` tops."""
    return dict(name="jane doe - kitchen_Exploded View.dxf", ok=True, error=None, findings=findings, tall_splashes=[],
                job=dict(name="jane doe - kitchen", area="kitchen", type="kitchen"), checklist=[dict(row=r, value=v) for r, v in checklist],
                pieces=[dict(label=f"{k} top", kind="top") for k in range(tops)] + [dict(label="4 splash", kind="splash")])


def shown(rows):
    return [(r["mark"], r["row"], r["refs"], r.get("value") or r["note"]) for r in rows]


# ---------------------------------------------------------------------------- the rows
def test_rows_come_in_the_checklists_order_with_their_marks():
    f = drawing([finding(1, "CRITICAL", "Drawing", "no closed outline", label=False),
                 finding(2, "WARNING", "Exposed end", '**2"** · max 1"', edge="right end"),
                 finding(3, "CHECK", "Corners", "a corner at a wall drawn round: should it be sharp?"),
                 finding(4, "NOTE", "Front overhang", '**2"** · standard 1 1/2", fine for seating', edge="front"),
                 finding(5, "NOTE", None, ""), finding(6, "INFO", None, "")],
                [("Front overhang", '1 1/2"'), ("Corners", "radius where needed"), ("Range opening", '30" at 3 points'), ("Splashes", '3 × 4"')])
    assert shown(email_note.drawing_rows(f, 1, {})) == [
        ("ok", "Front overhang", "", '1 1/2"'),                                      # the good values stay beside a problem
        ("warn", "Front overhang", "", '40" top, front: **2"** · standard 1 1/2", fine for seating'),     # yellow: off the standard;
                                                                                       # no mark on a picture, so no label (Task 75)
        ("warn", "Exposed end", "F2", '40" top, right end: **2"** · max 1"'),
        ("ask", "Corners", "F3", '40" top: a corner at a wall drawn round: should it be sharp?'),       # no ✓ beside a problem
        ("ok", "Range opening", "", '30" at 3 points'),
        ("ok", "Splashes", "", '3 × 4"'),
        ("crit", "Drawing", "F1", "No closed outline")]                                # other notes and information: no row


def test_the_same_finding_on_several_tops_is_one_row():
    many = 'no wall line on {tops} tops. Was the 1/16" gap added?'
    f = drawing([finding(n, "CHECK", "Wall gap", "no wall line on the back. Was it added?", piece=f'{n} top', many=many) for n in (3, 4, 5, 6)]
                + [finding(7, "CHECK", "Sink", "Pat, please advise the sink lip: customer's sink", label=False,
                           many="Pat, please advise the sink lips: {n} customer's sinks")], tops=4)
    assert shown(email_note.drawing_rows(f, 1, {})) == [
        ("ask", "Sink", "F7", "Pat, please advise the sink lip: customer's sink"),
        ("ask", "Wall gap", "F3–F6", 'No wall line on 4 tops. Was the 1/16" gap added?')]
    alone = drawing([finding(1, "CHECK", "Wall gap", "no wall line on the back. Was it added?", many=many)], tops=1)
    assert shown(email_note.drawing_rows(alone, 1, {})) == [("ask", "Wall gap", "F1", "No wall line on the back. Was it added?")]


@pytest.mark.parametrize("ids,text", [(["F1", "F4"], "F1, F4"), (["F4", "F3"], "F3, F4"), (["F1", "F2", "F3", "F7"], "F1–F3, F7")])
def test_finding_numbers_are_written_as_ranges(ids, text):
    assert email_note.refs_text(ids) == text


def test_the_review_lowers_rows_and_never_adds_one():
    f = drawing([finding(1, "WARNING", "Wall", "out of square", edge="back"), finding(2, "WARNING", "Corners", "square inside corner"),
                 finding(3, "CRITICAL", "Front overhang", "no overhang added at the front")])
    review = dict(ok=True, questions=[], findings=[
        dict(ref="D1-F1", verdict="lower", new_severity="CHECK"), dict(ref="D1-F2", verdict="lower", new_severity="NOTE"),
        dict(ref="D1-F3", verdict="keep", new_severity=None)])
    notes = {n["ref"]: n for n in review["findings"]}
    assert [(m, r) for m, r, *_ in shown(email_note.drawing_rows(f, 1, notes))] == [("crit", "Front overhang"), ("ask", "Wall")]
    assert email_note.build("x", [f], review)["counts"] == dict(drawings=1, look=1, questions=1)
    assert [m for m, *_ in shown(email_note.drawing_rows(f, 1, {}))].count("warn") == 2            # review off: the code's levels


# ---------------------------------------------------------------------------- the note
def test_the_summary_counts_rows_and_questions():
    f = drawing([finding(1, "WARNING", "Exposed end", "x", edge="front"), finding(2, "NOTE", "Front overhang", "y", edge="front"),
                 finding(3, "CHECK", "Wall gap", "z")])
    review = dict(ok=True, findings=[], questions=["What is the sink?", "Is the bar raised?", "Which range?", "One too many?"])
    note = email_note.build("Jane Doe", [f, drawing([])], review, templater="Pat")
    assert note["counts"] == dict(drawings=2, look=2, questions=4)                                  # three of the questions
    assert "2 drawings  ·  2 to look at  ·  4 questions for Pat" in note["text"]
    assert note["text"].count("\n? ") == 4 and "One too many?" not in note["text"] and "QUESTIONS\n? What is the sink?" in note["text"]
    for off in (None, dict(ok=False, findings=[], questions=["What is the sink?"])):
        assert "What is the sink?" not in email_note.build("Jane Doe", [f], off)["text"]           # review off or failed: none
    assert note["text"].startswith("AI template check — Jane Doe\nThis is an analysis by AI, not by a person. Reply if something looks off.\n2 drawings")
    assert note["text"].rstrip().endswith("F1, F2… are the labels on each drawing.") and "beta" not in note["text"]
    good = email_note.build("Re: Jane Doe", [drawing([])])
    assert "1 drawing  ·  All good" in good["text"] and good["subject"] == "Re: Jane Doe"           # not "Re: Re:"
    assert "for the templater" not in email_note.build("x", [f], templater="the templater")["text"]


def test_the_html_is_plain_tables_with_the_pictures_up_to_1000_px():
    f = drawing([finding(1, "CRITICAL", "Front overhang", "no overhang <b>added</b>", piece='<img src=x> top')])
    note = email_note.build("Jane & Co", [f], pictures={1: [dict(png=b"x"), dict(png=b"y")]})
    page = note["html"]
    assert not re.search(r"<(style|script|link)\b", page) and re.findall(r'<img src="([^"]+)"', page) == [f"cid:{c}" for _, _, c in note["cids"]]
    assert page.count("max-width:560px") >= 2 and page.count('width="1000" style="display:block;width:100%;max-width:1000px;') == 2
    first = re.sub(r"<[^>]+>", " ", page.split("<body", 1)[1].split(">", 1)[1]).split()
    assert " ".join(first[:5]) == "AI template check Jane &amp;"                                    # Gmail's preview line starts with it
    assert page.index("This is an analysis by AI, not by a person.") < page.index("1 drawing") and "beta" not in page
    assert "<img src=x>" not in page and "&lt;b&gt;added&lt;/b&gt;" in page and "Jane &amp; Co" in page   # everything is escaped
    assert "✕" in page and "#ffebe9" in page                                                          # a critical row, red
    assert "[Kitchen 1/2]" in note["text"] and "[Kitchen 2/2]" in note["text"]


def test_the_whole_checklist_comes_first_then_the_drawings_each_with_its_caption():
    """The shop (2026-12-10): "Check list is a separate photo but template notes is a separate photo"."""
    kitchen = drawing([finding(1, "WARNING", "Exposed end", '**2"** · max 1"', edge="right end"),
                       finding(3, "CHECK", "Wall gap", "no wall line on the back. Was it added?")], [("Front overhang", '1 1/2"')])
    master = dict(drawing([finding(1, "CRITICAL", "Front overhang", "no overhang added at the front")], [("Corners", "radius where needed")]),
                  name="jane doe - master_Exploded View.dxf", job=dict(name="jane doe - master", area="master", type="vanity"))
    pics = {1: [dict(png=b"a", pieces=['60" top'], findings=[1]), dict(png=b"b", pieces=['40" top', '26" top'], findings=[3], turned=90)],
            2: [dict(png=b"c", pieces=['72" top'], findings=[1])]}
    review = dict(ok=True, findings=[], questions=["Is the bar raised?"])
    note = email_note.build("Jane Doe", [kitchen, master], review, pictures=pics, templater="Pat")
    caps = ['Kitchen 1/2 · 60" top · F1', 'Kitchen 2/2 · 40" top, 26" top · F3 · turned sideways', 'Master · 72" top · F1']
    page, text = note["html"], note["text"]
    first = page.index("<img")
    for words in ("Front overhang", "Exposed end", "Wall gap", "Corners", "radius where needed", "no overhang added",
                  "Is the bar raised?", "MASTER" if "MASTER" in page else "Master"):
        assert page.index(words) < first, words                                          # every row before the first picture
    assert page.index(">Drawings<") < first
    shown = re.findall(r'padding:14px 0 4px;font-size:12px;color:#6e7781;">([^<]+)<', page)
    assert shown == [c.replace('"', "&quot;") for c in caps]                       # one caption over each picture, in order
    assert re.findall(r'alt="([^"]*)"', page) == [c.replace('"', "&quot;") for c in caps]
    assert [c for _, _, c in note["cids"]] == re.findall(r'src="cid:([^"]+)"', page)
    lines = text.splitlines()
    pics_at = lines.index("DRAWINGS")
    assert lines[pics_at + 1:pics_at + 4] == [f"[{c}]" for c in caps]                    # one line per picture
    assert all(i < pics_at for i, ln in enumerate(lines) if ln[:2] in ("✓ ", "! ", "✕ ", "? "))
    assert "DRAWINGS" not in email_note.build("Jane Doe", [kitchen])["text"]            # no pictures: no drawings part


def test_section_names_come_from_the_area_in_the_file_name():
    def head(area, name="jane doe"):
        return email_note.heading(dict(name="x.dxf", job=dict(area=area, name=name)))
    assert head("jack and jill") == "Jack and Jill" and head("kitchen") == "Kitchen" and head("") == "Jane Doe"


# ---------------------------------------------------------------------------- the message for Gmail
def parsed(raw):
    return email.message_from_bytes(base64.urlsafe_b64decode(raw), policy=email.policy.default)


def two_groups_note(tmp_path):
    path = synthetic.two_groups(str(tmp_path))
    f = entry(path)
    pictures = {1: markup.email_pictures(tc.run(path), str(tmp_path / "p"))}                         # one per group of tops
    return email_note.build("Jane Doe", [f], pictures=pictures), pictures


def test_the_message_carries_the_pictures_inside(tmp_path):
    note, pictures = two_groups_note(tmp_path)
    assert len(note["cids"]) == len(pictures[1]) == 2
    msg = parsed(email_note.raw(note, pictures, email_note.settings(TEST)))
    assert msg.get_content_type() == "multipart/related" and msg["Subject"] == "[TEST] Re: Jane Doe"
    assert msg["To"] == "owner@example.com" and msg["From"] == "shop@example.com" and msg["In-Reply-To"] is None
    assert msg["Cc"] is None and msg["Bcc"] is None and msg["References"] is None                   # no one in copy
    alt, *images = msg.iter_parts()
    assert [p.get_content_type() for p in alt.iter_parts()] == ["text/plain", "text/html"]
    text, page = (p.get_content() for p in alt.iter_parts())
    assert text.replace("\r\n", "\n") == note["text"] and page.replace("\r\n", "\n").strip() == note["html"]
    assert [i.get_content_type() for i in images] == ["image/png", "image/png"]
    assert all(i.get_content_disposition() == "inline" for i in images)
    assert {i["Content-ID"] for i in images} == {f"<{c}>" for c in re.findall(r'src="cid:([^"]+)"', page)}    # every cid has its part
    assert images[0].get_content() == open(pictures[1][0]["png"], "rb").read()


def test_a_live_message_answers_the_templaters_email(tmp_path):
    note, pictures = two_groups_note(tmp_path)
    mail = email_note.settings(LIVE)
    msg = parsed(email_note.raw(note, pictures, mail))
    assert msg["To"] == "pat@example.com" and msg["Subject"] == "Re: Jane Doe" and mail["thread_id"] == "18f0a"
    assert msg["In-Reply-To"] == msg["References"] == "<abc-123@mail.example.com>"
    assert msg["Cc"] is None and msg["Bcc"] is None


def test_pictures_go_as_jpeg_when_the_message_is_too_big(tmp_path, monkeypatch):
    note, pictures = two_groups_note(tmp_path)
    monkeypatch.setattr(email_note, "RAW_MAX", 10_000)
    msg = parsed(email_note.raw(note, pictures, email_note.settings(TEST)))
    assert [p.get_content_type() for p in list(msg.iter_parts())[1:]] == ["image/jpeg", "image/jpeg"]


@pytest.mark.parametrize("block", [
    dict(TEST, mode="send"), dict(TEST, test_to="owner"), dict(TEST, **{"from": "shop@example.com\r\nBcc: x@example.com"}),
    dict(TEST, test_to=None), dict(LIVE, message_id_header="no brackets"), dict(LIVE, to="a@b.c, d@e.f"), dict(LIVE, to=None),
])
def test_unusable_settings_are_refused(block):
    with pytest.raises(email_note.EmailSettings):
        email_note.settings(block)


# ---------------------------------------------------------------------------- in the service
@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    return TestClient(svc.app)


def test_check_json_returns_the_email_and_the_message_only_when_asked(tmp_path, client):
    files = as_json_files(synthetic.two_groups(str(tmp_path)))
    plain = post_json(client, dict(subject="Jane Doe", files=files)).json()["email"]
    assert plain["raw"] is None and plain["error"] is None and plain["subject"] == "Re: Jane Doe" and "<img" not in plain["html"]
    body = post_json(client, dict(subject="Jane Doe", files=files, email=TEST)).json()
    got = body["email"]
    assert got["mode"] == "test" and got["thread_id"] is None and got["html"].count('src="cid:') == 2
    assert parsed(got["raw"])["To"] == "owner@example.com"
    live = post_json(client, dict(subject="Jane Doe", files=files, email=LIVE)).json()["email"]
    assert live["mode"] == "live" and live["thread_id"] == "18f0a"


@pytest.mark.parametrize("block", ["send it", dict(mode="test"), dict(TEST, test_to="nobody")])
def test_a_bad_email_block_never_fails_the_check(tmp_path, client, block):
    r = post_json(client, dict(files=as_json_files(synthetic.vanity(str(tmp_path))), email=block))
    assert r.status_code == 200 and r.json()["telegram_html"]
    assert r.json()["email"]["raw"] is None and r.json()["email"]["error"] and r.json()["email"]["text"]


# ---------------------------------------------------------------------------- every finding has its line
@pytest.mark.parametrize("make", CROWDED + DRAWINGS + [synthetic.full_height, synthetic.named_sink], ids=lambda f: f.__name__)
def test_every_finding_that_matters_has_a_short_line(tmp_path, make):
    assert email_note.ROWS == tc.EMAIL_ROWS
    d = entry(make(str(tmp_path)))
    for x in d["findings"]:
        if x["severity"] in ("CRITICAL", "WARNING", "CHECK"):
            assert x["email"] and x["email"]["row"] in email_note.ROWS, x["title"]
        if x["email"]:
            assert len(x["email"]["note"].replace("**", "")) <= 75, x["email"]["note"]
    assert all(c["row"] in email_note.ROWS and c["value"] for c in d["checklist"])


def test_the_full_height_splash_rows(tmp_path):
    rows = shown(email_note.drawing_rows(entry(synthetic.full_height(str(tmp_path))), 1, {}))
    assert rows[0] == ("ok", "Size", "", '34" × 25"') and ("ok", "Polish", "", '12" each end; 2" ledges') in rows
    assert ("ok", "Wall gap", "", '1/16" at the sides and along the top') in rows          # beside its warning (Task 45)


# ---------------------------------------------------------------------------- the preview
def test_the_preview_writes_the_page_the_text_and_the_message(tmp_path, capsys):
    out = tmp_path / "out" / "email.html"
    assert email_preview.main([synthetic.two_groups(str(tmp_path)), "--subject", "Jane Doe", "--out", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    pics = re.findall(r'<img src="([^"]+)"', page)
    assert pics == ["email-d1-1.png", "email-d1-2.png"] and all((out.parent / p).exists() for p in pics)
    assert "Jane Doe" in (out.parent / "email.txt").read_text(encoding="utf-8")
    msg = email.message_from_bytes((out.parent / "email.eml").read_bytes(), policy=email.policy.default)
    assert msg["Subject"] == "[TEST] Re: Jane Doe" and len(list(msg.iter_parts())) == 3
    assert "2 picture(s)" in capsys.readouterr().out


def test_a_close_up_of_a_sink_is_captioned_after_its_group():
    """Task 21: a close-up of a group's sink follows its picture, with the group's number; two sinks, 1/2 and 2/2."""
    assert email_note.caption("Master", 1, 1, dict(closeup="sink close-up 2/2", findings=[1], pieces=['91 9/16" top'])) ==         "Master · sink close-up 2/2 · F1"
    assert email_note.caption("Kitchen", 1, 3, dict(closeup="sink close-up", pieces=['110 5/16" top'])) == "Kitchen 1/3 · sink close-up"
    assert email_note.caption("Kitchen", 2, 3, dict(closeup=False, pieces=['67 1/2" top'], turned=90)) ==         'Kitchen 2/3 · 67 1/2" top · turned sideways'


# ---------------------------------------------------------------------------- one letter per picture (Task 27)
def test_every_picture_has_a_letter_and_every_finding_a_label(tmp_path, client):
    """The shop (2026-12-12): "F1 can be used multiple times in different drawings so it is quite confusing. On every
    picture AI makes we have to use different letters so from check list it will be very easy to pick up and scroll down
    to find the correct picture of warning"."""
    files = as_json_files(synthetic.two_groups(str(tmp_path)), synthetic.crowded_vanity(str(tmp_path)))
    body = post_json(client, dict(subject="Demo", email_text="Customer's sink, lip 1 inch.", files=files, email=TEST)).json()
    text = body["email"]["text"]
    caps = [ln for ln in text.splitlines() if ln.startswith("[")]
    assert caps == ['[A · Kitchen Groups 1/2 · 60" top · A1]', '[B · Kitchen Groups 2/2 · 40" top, 40" top · B1, B2]',
                    '[C · Vanity Small Sink · 36" top]', '[C · Vanity Small Sink · sink close-up]']    # a close-up: its picture's
    assert "? Wall gap (A1, B1, B2): No wall line on 2 tops." in text                                   # a row across letters
    assert text.rstrip().splitlines()[-2] == "A1, B2…: the letter is the picture below, the number the mark on it."
    labels = [x["label"] for f in body["files"] for x in f["findings"] if x.get("label")]
    assert sorted(labels) == ["A1", "B1", "B2"] and len(set(labels)) == len(labels)                    # each label once
    kitchen = body["files"][0]
    assert [x["id"] for x in kitchen["findings"]][:3] == ["F1", "F2", "F3"]                             # the F numbers stay
    assert all(x["label"] is None for x in kitchen["findings"] if x["severity"] not in ("CRITICAL", "WARNING", "CHECK") and not x["email"])
    html_ = body["email"]["html"]
    assert '<b style="font-size:16px;color:#1f2328;">A</b> &middot; Kitchen Groups 1/2' in html_         # the letter, bold and larger
    assert "• B1 [R4 CHECK] 40\" top" in body["telegram_html"]                                         # the post: labels too


def test_labels_run_within_a_letter_and_sort_by_letter():
    assert email_note.refs_text(["C3", "A2", "C2", "B1"]) == "A2, B1, C2, C3"
    assert email_note.refs_text(["C1", "C2", "C3", "D1"]) == "C1–C3, D1"
    assert email_note.refs_text(["A1", "A2"]) == "A1, A2"
    assert email_note.caption("Kitchen", 1, 3, dict(letter="A", pieces=['110 5/16" top'], labels=["A2", "A1"], findings=[2, 5])) == \
        'A · Kitchen 1/3 · 110 5/16" top · A1, A2'
