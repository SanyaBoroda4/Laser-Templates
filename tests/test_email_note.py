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

import email_rows  # noqa: E402
import markup  # noqa: E402
import painted  # noqa: E402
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


def finding(n, level, row, note, piece='40" top', edge=None, many=None):
    return dict(id=f"F{n}", rule="R1", severity=level, piece=piece, title="made up", lines=[], at=[0, 0],
                email=dict(row=row, note=note, edge=edge, many=many) if row else None)


def drawing(findings, checklist=(), tops=2):
    """A made-up result with `tops` tops."""
    return dict(name="jane doe - kitchen_Exploded View.dxf", ok=True, error=None, findings=findings, tall_splashes=[],
                job=dict(name="jane doe - kitchen", area="kitchen", type="kitchen"), checklist=[dict(row=r, value=v) for r, v in checklist],
                pieces=[dict(label=f"{k} top", kind="top") for k in range(tops)] + [dict(label="4 splash", kind="splash")])


def shown(rows):
    return [(r["mark"], r["row"], r["refs"], r.get("value") or r["note"]) for r in rows]


# ---------------------------------------------------------------------------- the rows
def test_rows_come_in_the_checklists_order_with_their_marks():
    f = drawing([finding(1, "CRITICAL", "Drawing", "no closed outline"),
                 finding(2, "WARNING", "Exposed end", '**2"** · max 1"', edge="right end"),
                 finding(3, "CHECK", "Corners", "a corner at a wall drawn round: should it be sharp?"),
                 finding(4, "NOTE", "Front overhang", '**2"** · standard 1 1/2", fine for seating', edge="front"),
                 finding(5, "NOTE", None, ""), finding(6, "INFO", None, "")],
                [("Front overhang", '1 1/2"'), ("Corners", "radius where needed"), ("Range opening", '30" at 3 points'), ("Splashes", '3 × 4"')])
    assert shown(email_note.drawing_rows(f, 1, {})) == [
        ("ok", "Front overhang", "", '1 1/2"'),                                      # the good values stay beside a problem
        ("warn", "Front overhang", "", 'Front: **2"** · standard 1 1/2", fine for seating'),       # yellow: off the standard; no mark
                                                                                       # on a picture, so no label (Task 75)
        ("warn", "Exposed end", "F2", 'Right end: **2"** · max 1"'),                   # the number says which piece (Task 76)
        ("ask", "Corners", "F3", "A corner at a wall drawn round: should it be sharp?"),       # no ✓ beside a problem
        ("ok", "Range opening", "", '30" at 3 points'),
        ("ok", "Splashes", "", '3 × 4"'),
        ("crit", "Drawing", "F1", "No closed outline")]                                # other notes and information: no row


def test_a_row_with_no_pin_says_which_picture_it_is_on():
    """An overhang off its standard has a yellow number on its edge and no pin, and the words have no size of its top (Task 76)."""
    note = dict(finding(4, "NOTE", "Front overhang", '**3 1/8"** · standard 1 1/2", fine for seating', edge="top edge"), piece_no=1)
    f = drawing([note, finding(5, "CHECK", "Drawing", "job type not known: which area is it?")])
    f["findings"][1].update(piece_no=None, at=None)                                     # about the whole drawing
    said = 'Top edge: **3 1/8"** · standard 1 1/2", fine for seating'
    assert shown(email_note.drawing_rows(f, 1, {}))[0] == ("warn", "Front overhang", "", said)             # no pictures, no names
    for p, name in zip(f["pieces"], ("left top B", "right top B", "splash C")):
        p["name"] = name
    assert shown(email_note.drawing_rows(f, 1, {})) == [("warn", "Front overhang", "B", said),
                                                        ("ask", "Drawing", "", "Job type not known: which area is it?")]


def test_the_same_finding_on_several_tops_is_one_row():
    many = "no overhang added on {tops} tops"
    f = drawing([finding(n, "CRITICAL", "Front overhang", "no overhang added", edge="front", piece=f'{n} top', many=many) for n in (3, 4, 5, 6)]
                + [finding(7, "CHECK", "Sink", "Pat, please advise the sink lip: customer's sink",
                           many="Pat, please advise the sink lips: {n} customer's sinks")], tops=4)
    assert shown(email_note.drawing_rows(f, 1, {})) == [
        ("crit", "Front overhang", "F3–F6", "No overhang added on 4 tops"), ("ask", "Sink", "F7", "Pat, please advise the sink lip: customer's sink")]
    alone = drawing([finding(1, "CRITICAL", "Front overhang", "no overhang added", edge="front", many=many)], tops=1)
    assert shown(email_note.drawing_rows(alone, 1, {})) == [("crit", "Front overhang", "F1", "Front: no overhang added")]


def test_a_piece_is_called_as_on_the_pictures():
    """Task 76 (the shop: "we dont need to write all dimensions like length and width of each piece")."""
    f = dict(pieces=[dict(label='60" top', name="left top A"), dict(label='60" x 4" splash', name="splash C"), dict(label='30 1/2" top', name="top B"),
                     dict(label='60" top', name="right top D")])
    for text, said in (('12" on the 30 1/2" top (front)', '12" on top B (front)'), ('The 60" x 4" splash is short', "Splash C is short"),
                       ("60″ × 4″ splash", "splash C"), ("the 60 inch top", "left top A or right top D"), ('130 1/2" top', '130 1/2" top'),
                       ("Bathe 30 1/2\" top", "Bathe top B")):
        assert email_rows.named(f, text) == said
    assert email_rows.named(dict(pieces=[dict(label='60" top')]), 'the 60" top') == 'the 60" top'          # no pictures: only its size tells it


@pytest.mark.parametrize("walls,said", [
    ([("back", 0)], "the back"), ([("back", 0), ("right end", 0)], "the back and right end"), ([("left end", 0), ("right end", 0)], "both ends"),
    ([("left edge", 0), ("top edge", 0)], "the left and top edges"), ([("back", 0), ("left end", 0), ("right end", 0)], "3 walls"),
    ([("back", 0), ("back", 1), ("left end", 1), ("back", 2)], "4 walls of 3 tops"), ([("back", 0), ("back", 1)], "2 walls of 2 tops")])
def test_walls_with_only_a_red_line_are_one_row_with_their_names(walls, said):
    """Task 76: 'Installation gap (A2, A3): No black line on the back and right end. Installation gap added: 1/16", 1/8" or none?'; 90
    characters at most. Two tops of one size are two (`piece_no`)."""
    f = drawing([dict(finding(n, "WARNING", "Installation gap", f"no black line. {tc.ASK_GAP}", edge=edge, many=tc.ONLY_RED), piece_no=top)
                 for n, (edge, top) in enumerate(walls, 1)])
    (row,) = email_note.drawing_rows(f, 1, {})
    assert row["note"] == f'No black line on {said}. Installation gap added: 1/16", 1/8" or none?' and len(row["note"]) <= 90
    assert row["row"] == "Installation gap" and row["mark"] == "warn" and row["ids"] == list(range(1, len(walls) + 1))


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
                 finding(3, "CHECK", "Corners", "z")])
    review = dict(ok=True, findings=[], questions=["What is the sink?", "Is the bar raised?", "Which range?", "One too many?"])
    note = email_note.build("Jane Doe", [f, drawing([])], review, templater="Pat")
    assert note["counts"] == dict(drawings=2, look=2, questions=4)                                  # three of the questions
    assert "2 drawings  ·  2 to look at  ·  4 questions for Pat" in note["text"]
    assert note["text"].count("\n? ") == 4 and "One too many?" not in note["text"]
    assert "for Pat\n\n? What is the sink?\n? Is the bar raised?\n? Which range?\n\nKITCHEN\n" in note["text"]      # which of the two? on top
    for off in (None, dict(ok=False, findings=[], questions=["What is the sink?"])):
        assert "What is the sink?" not in email_note.build("Jane Doe", [f], off)["text"]           # review off or failed: none
    assert note["text"].startswith("AI template check — Jane Doe\nThis is an analysis by AI, not by a person. Reply if something looks off.\n2 drawings")
    assert note["text"].rstrip().endswith("F1, F2… are the labels on each drawing.") and "beta" not in note["text"]
    good = email_note.build("Re: Jane Doe", [drawing([])])
    assert "1 drawing  ·  All good" in good["text"] and good["subject"] == "Re: Jane Doe"           # not "Re: Re:"
    assert "for the templater" not in email_note.build("x", [f], templater="the templater")["text"]


def test_the_html_is_plain_tables_with_the_photos_and_the_lists_up_to_1000_px():
    f = drawing([finding(1, "CRITICAL", "Front overhang", "no overhang <b>added</b>", piece='<img src=x> top')])
    note = email_note.build("Jane & Co", [f], pictures={1: [dict(png=b"x", letter="A"), dict(png=b"y", letter="A", labels=["A1"], focus=1)]})
    page = note["html"]
    assert not re.search(r"<(style|script|link)\b", page) and re.findall(r'<img src="([^"]+)"', page) == [f"cid:{c}" for _, _, c in note["cids"]]
    for img in re.findall(r"<img[^>]*>", page):                                                       # the whole width of the message, 1000 px at most
        assert 'width="1000"' in img and "width:100%;max-width:1000px;height:auto;" in img
    head, area = page[:page.index("<img")], page[page.index("<img"):]
    assert "max-width:560px" in head and "max-width:560px" not in area and area.count("max-width:1000px;font-family") == 1      # its list as wide as its photo
    first = re.sub(r"<[^>]+>", " ", page.split("<body", 1)[1].split(">", 1)[1]).split()
    assert " ".join(first[:5]) == "AI template check Jane &amp;"                                    # Gmail's preview line starts with it
    assert page.index("This is an analysis by AI, not by a person.") < page.index("1 drawing") and "beta" not in page
    assert "<img src=x>" not in page and "&lt;b&gt;added&lt;/b&gt;" in page and "Jane &amp; Co" in page   # everything is escaped
    assert "✕" in page and "#ffebe9" in page                                                          # a critical row, red


KITCHEN = drawing([finding(1, "WARNING", "Exposed end", '**2"** · max 1"', edge="right end"),
                   finding(3, "CHECK", "Corners", "a corner at a wall drawn round: should it be sharp?")], [("Front overhang", '1 1/2"')])
MASTER = dict(drawing([finding(1, "CRITICAL", "Front overhang", "no overhang added at the front")], [("Corners", "radius where needed")]),
              name="jane doe - master_Exploded View.dxf", job=dict(name="jane doe - master", area="master", type="vanity"))
PHOTOS = {1: [dict(png=b"a", letter="A", labels=["A1", "A2"])],
          2: [dict(png=b"b", letter="B", labels=["B1"]), dict(png=b"c", letter="B", labels=["B1"], focus=1)]}


def test_each_area_is_its_photo_then_what_is_critical_up_close_then_its_checklist():
    """The shop, 2026-12-23: "under each general photo there should be a checkkist with qeustuons if any. So general photo, zoomed in photos if
    any and then checklists with questions if any in email"."""
    review = dict(ok=True, findings=[], questions=["Master: is the bar raised?", "Kitchen: Which range?", "When is the installation?"])
    note = email_note.build("Jane Doe", [KITCHEN, MASTER], review, pictures=PHOTOS, templater="Pat")
    page, text = note["html"], note["text"]
    assert re.findall(r'<img src="cid:([^"]+)" alt="([^"]*)"', page) == [
        ("d1-1@template-check", "A · Kitchen"), ("d2-1@template-check", "B · Master"), ("d2-2@template-check", "B · Master, B1 up close")]
    words = ["When is the installation?", 'cid:d1-1', "Front overhang", "Exposed end", "should it be sharp?", "Which range?",
             "cid:d2-1", "cid:d2-2", "No overhang added at the front", "radius where needed", "Is the bar raised?", "the letter is the area"]
    places = [page.index(w) for w in words]
    assert places == sorted(places), [w for _, w in sorted(zip(places, words))]
    assert "Kitchen:" not in page and "Master:" not in page                              # a question's area is where it stands
    assert ">A · Kitchen<" not in page and "[" not in text and "Drawings" not in page        # the photo has its name on it: no heading, no caption
    assert text.splitlines()[4:] == [
        "? When is the installation?", "", "A · KITCHEN", '✓ Front overhang: 1 1/2"', '! Exposed end (F1): Right end: 2" · max 1"',
        "? Corners (F3): A corner at a wall drawn round: should it be sharp?", "? Which range?", "", "B · MASTER",
        "✕ Front overhang (F1): No overhang added at the front", "✓ Corners: radius where needed", "? Is the bar raised?", "", email_note.FOOTER_LABELS[0]]


def test_an_area_without_a_photo_has_its_name_over_its_list():
    page = email_note.build("Jane Doe", [KITCHEN, MASTER], pictures={2: PHOTOS[2][:1]})["html"]
    assert page.index(">Kitchen<") < page.index("Exposed end") < page.index("<img") and ">B · Master<" not in page
    assert email_note.build("Jane Doe", [KITCHEN])["text"].rstrip().endswith("F1, F2… are the labels on each drawing.")
    broken = dict(name="jane doe - bath_Exploded View.dxf", ok=False, error="x", job=None, findings=[], checklist=[], pieces=[])
    assert "✕ Drawing: not checked: the file could not be read" in email_note.build("Jane Doe", [KITCHEN, broken], pictures=PHOTOS)["text"]


def test_the_lists_of_drawings_with_no_area_in_their_names():
    """`heading` gives them the file's name: the review's questions find them by it."""
    files = [dict(MASTER, job=dict(name=f"jane doe {k}", area="", type=None), name=f"jane doe {k}.dxf") for k in (1, 2)]
    assert email_note.asked_of("Jane Doe 2: is it raised?", files) == (2, "Is it raised?")


ROOMS = [dict(KITCHEN, job=dict(name="jane doe - x", area=area, type="vanity"), pieces=[dict(label="30 top", kind="top", name=top)])
         for area, top in (("bath", "top A"), ("bath 2", "left top B"), ("kitchen", "right top C"))]


@pytest.mark.parametrize("q,number,words", [
    ("Bath 2: is the left sink centered?", 2, "Is the left sink centered?"), ("bath — is it raised?", 1, "Is it raised?"),
    ("Is left top B raised?", 2, "Is left top B raised?"), ("Is the bar in the kitchen raised?", 3, "Is the bar in the kitchen raised?"),
    ("Is the sink in Bath 2 centered?", 2, "Is the sink in Bath 2 centered?"),            # not "Bath"
    ("Do the kitchen and Bath 2 get the same edge?", 0, "Do the kitchen and Bath 2 get the same edge?"), ("Which edge?", 0, "Which edge?"),
    ("Kitchenette: which edge?", 0, "Kitchenette: which edge?")])
def test_a_question_of_the_review_stands_in_its_areas_list(q, number, words):
    """The review writes the area's name in front (service/review.py); else the top or the area it names, when that is one; else it is about the
    whole email."""
    assert email_note.asked_of(q, ROOMS) == (number, words)


def test_with_one_drawing_every_question_is_about_it():
    assert email_note.asked_of("Which edge?", ROOMS[:1]) == (1, "Which edge?")
    failed = dict(name="b.dxf", ok=False, findings=[], pieces=[])
    assert email_note.asked_of("Which edge?", [failed, ROOMS[0]]) == (2, "Which edge?") and email_note.asked_of("Which edge?", [failed]) == (0, "Which edge?")


def test_the_review_is_told_to_name_the_area():
    from service import review
    for words in (review.SYSTEM, review.REVIEWER_SYSTEM):
        assert 'begin each question with the area it is about and a colon ("Guest bath: ...")' in words


def test_section_names_come_from_the_area_in_the_file_name():
    def head(area, name="jane doe"):
        return email_note.heading(dict(name="x.dxf", job=dict(area=area, name=name)))
    assert head("jack and jill") == "Jack and Jill" and head("kitchen") == "Kitchen" and head("") == "Jane Doe"


# ---------------------------------------------------------------------------- the message for Gmail
def parsed(raw):
    return email.message_from_bytes(base64.urlsafe_b64decode(raw), policy=email.policy.default)


def l_note(tmp_path):
    """An L with a critical finding: its big photo and a zoomed one."""
    path = synthetic.rounded_l(str(tmp_path))
    f = entry(path)
    pictures = {1: markup.email_pictures(tc.run(path), str(tmp_path / "p"), focus={1})}
    return email_note.build("Jane Doe", [f], pictures=pictures), pictures


def test_the_message_carries_the_pictures_inside(tmp_path):
    note, pictures = l_note(tmp_path)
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
    note, pictures = l_note(tmp_path)
    mail = email_note.settings(LIVE)
    msg = parsed(email_note.raw(note, pictures, mail))
    assert msg["To"] == "pat@example.com" and msg["Subject"] == "Re: Jane Doe" and mail["thread_id"] == "18f0a"
    assert msg["In-Reply-To"] == msg["References"] == "<abc-123@mail.example.com>"
    assert msg["Cc"] is None and msg["Bcc"] is None


def test_pictures_go_as_jpeg_when_the_message_is_too_big(tmp_path, monkeypatch):
    note, pictures = l_note(tmp_path)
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
    files = as_json_files(synthetic.rounded_l(str(tmp_path)))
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
            words = x["email"]["note"].replace("**", "")
            # what was not checked is said in two sentences; a sink too close to a panel in three: both distances, what it needs, the middle (Task 85)
            most = 100 if "was not checked" in words else 160 if x["title"].startswith("sink cut-out") and "panel of its cabinet" in x["title"] else 75
            assert len(words) <= most, words
            assert not painted.piece_sizes(x["email"]["note"], [p["label"] for p in d["pieces"]]), x["email"]["note"]      # Task 76
            assert not painted.bare_gaps(x["email"]["note"]) and not painted.bare_gaps(x["title"]), x["title"]
    assert all(c["row"] in email_note.ROWS and c["value"] and not painted.piece_sizes(c["value"]) for c in d["checklist"])


def test_the_full_height_splash_rows(tmp_path):
    rows = shown(email_note.drawing_rows(entry(synthetic.full_height(str(tmp_path))), 1, {}))
    assert rows[0] == ("ok", "Installation gap", "", '1/16" at the sides and along the top')      # beside its warning (Task 45)
    assert ("ok", "Polish", "", 'ledges; 2 sides 12", from where the red ends') in rows                               # a length only there (Task 86)
    assert not [r for r in rows if r[1] == "Size"]                                                                   # no size (Task 76)


# ---------------------------------------------------------------------------- the preview
def test_the_preview_writes_the_page_the_text_and_the_message(tmp_path, capsys):
    out = tmp_path / "out" / "email.html"
    assert email_preview.main([synthetic.rounded_l(str(tmp_path)), "--subject", "Jane Doe", "--out", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    pics = re.findall(r'<img src="([^"]+)"', page)
    assert pics == ["email-d1-1.png", "email-d1-2.png"] and all((out.parent / p).exists() for p in pics)
    assert "Jane Doe" in (out.parent / "email.txt").read_text(encoding="utf-8")
    msg = email.message_from_bytes((out.parent / "email.eml").read_bytes(), policy=email.policy.default)
    assert msg["Subject"] == "[TEST] Re: Jane Doe" and len(list(msg.iter_parts())) == 3
    assert "2 picture(s)" in capsys.readouterr().out


# ---------------------------------------------------------------------------- one letter per area (Tasks 27 and 79)
def test_every_area_has_a_letter_and_every_finding_a_label(tmp_path, client):
    """The shop (2026-12-12): "F1 can be used multiple times in different drawings so it is quite confusing ... we have to use different
    letters so from check list it will be very easy to pick up". Since Task 79 a letter is an area: the same on its photo, in its list, on its
    sheet and in the chat."""
    files = as_json_files(synthetic.two_groups(str(tmp_path)), synthetic.crowded_vanity(str(tmp_path)), synthetic.rounded_l(str(tmp_path)))
    body = post_json(client, dict(subject="Demo", email_text="Customer's sink, lip 1 inch.", files=files, email=TEST)).json()
    text = body["email"]["text"]
    assert [ln for ln in text.splitlines() if re.match("[A-Z] · ", ln)] == ["A · KITCHEN GROUPS", "B · VANITY SMALL SINK", "C · KITCHEN L"]
    row = '(A1–A6): No black line on 6 walls of 3 tops. Installation gap added: 1/16", 1/8" or none?'
    assert f"! Installation gap {row}" in text
    assert text.rstrip().splitlines()[-2] == "A1, B2…: the letter is the area, the number the mark on its photo."
    labels = [x["label"] for f in body["files"] for x in f["findings"] if x.get("label")]
    assert sorted(x for x in labels if x[0] == "A") == [f"A{n}" for n in range(1, 7)] and len(set(labels)) == len(labels)      # each label once
    assert {x[0] for x in labels} == {"A", "C"} and [p["caption"].split("\n")[-1].split(":")[0] for p in body["photos"]] == [
        "A · Kitchen Groups", "B · Vanity Small Sink", "C · Kitchen L", "C1 · Front overhang"]
    assert [p["name"] for p in body["files"][0]["pieces"]] == ["lower left top A", "lower right top A", "upper left top A", "splash A"]      # as in the words
    kitchen = body["files"][0]
    assert [x["id"] for x in kitchen["findings"]][:3] == ["F1", "F2", "F3"]                             # the F numbers stay
    assert all(x["label"] is None for x in kitchen["findings"] if x["severity"] not in ("CRITICAL", "WARNING", "CHECK") and not x["email"])
    assert "• " + row.replace("(", "").replace("):", " [R4 WARNING] Installation gap:") in body["telegram_html"]      # the post: labels too


def test_labels_run_within_a_letter_and_sort_by_letter():
    assert email_note.refs_text(["C3", "A2", "C2", "B1"]) == "A2, B1, C2, C3"
    assert email_note.refs_text(["C1", "C2", "C3", "D1"]) == "C1–C3, D1"
    assert email_note.refs_text(["A1", "A2"]) == "A1, A2"
