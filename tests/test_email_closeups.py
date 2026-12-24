"""Task 60 (2026-12-16): the email to the templater gets a zoomed picture of every CRITICAL and WARNING, right after its
group's picture, and "drawn black: polished?" is a WARNING.

The shop: "In the telegram template checker send me 2 pics and 2nd pictures showed a problem zoomed in. In email it send
just one general pic and I think it is better to send detailed pics in email as well. So looks like there 3 kind of notes
- Critical warnings, just warning and notes. Notes - I dont need separated zoomed in pics in the email but for all types
of warnings I need. Also this type of note (attached) must be classified as a regualr warnings (Yellow color)".
Made-up drawings only; the addresses are made up too."""
import os
import re
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image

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
from service import email_note, review  # noqa: E402
from test_service import KEY, as_json_files, post_json  # noqa: E402

TEST = dict(mode="test", **{"from": "shop@example.com"}, test_to="owner@example.com")


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)
    monkeypatch.delenv("JOB_STORE", raising=False)
    monkeypatch.delenv("MORAWARE_BRIDGE_URL", raising=False)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    return TestClient(svc.app)


def emailed(client, *paths, text=None):
    """The service's answer to a test email of these drawings."""
    return post_json(client, dict(subject="Demo", email_text=text, files=as_json_files(*paths), email=TEST)).json()


def captions(body):
    return [ln[1:-1] for ln in body["email"]["text"].splitlines() if ln.startswith("[")]


# ---------------------------------------------------------------------------- drawn black is a WARNING
@pytest.mark.parametrize("make,rule", [(synthetic.black_corner, "R0"), (synthetic.bar_knee_wall, "R5")])
def test_drawn_black_is_a_warning_and_still_asks_the_templater(tmp_path, make, rule):
    res = tc.run(make(str(tmp_path)))
    (f,) = [f for f in res["findings"] if f.rule == rule and "drawn black" in f.title]
    assert f.severity == "WARNING" and f.email["row"] == "Polish" and f.email["note"].endswith("drawn black: polished?")
    assert any("Polished or unfinished?" in ln or "whether it is polished" in ln for ln in f.lines)    # the question stays


def test_drawn_black_is_yellow_in_the_email_and_counts_to_look_at(tmp_path, client):
    body = emailed(client, synthetic.black_corner(str(tmp_path)))
    text = body["email"]["text"]
    assert "! Polish (A3): Part of the outline is drawn black: polished?" in text
    assert "1 drawing  ·  2 to look at\n" in text                              # and the walls with no black line
    assert "#fff8c5" in body["email"]["html"]                                    # the yellow row
    assert "[R0 WARNING]" in body["telegram_html"] and "R0 CHECK" not in body["telegram_html"]


def test_drawn_black_is_drawn_in_the_warning_colour(tmp_path):
    res = tc.run(synthetic.black_corner(str(tmp_path)))
    out, (pic, close) = painted.email(res, tmp_path / "e", focus={i for i, _ in markup.focus_items(res)})
    for p, words in ((pic, None), (close, "drawn black")):
        band = [ln for ln in p.lines if ln.get_color() == canvas.SEV["WARNING"] and ln.get_alpha() not in (None, 1)]
        assert band and all(ln.get_linewidth() > 10 for ln in band)               # a wide band under the stretch
        assert words is None or p.text(words).color == canvas.SEV["WARNING"]
    assert "drawn black" in pic.key


def test_the_review_never_lowers_a_stretch_drawn_black():
    for rule, title in (("R0", "part of the outline has no finish colour (drawn black)"),
                        ("R5", "part of an edge past the wall end is drawn black")):
        f = dict(name="a.dxf", ok=True, findings=[dict(id="F1", rule=rule, severity="WARNING", piece="drawing", title=title,
                                                        lines=["x"], email=None)], checklist=[], pieces=[], job={})
        raw = dict(summary="s", findings=[dict(id="D1-F1", verdict="lower", new_severity="CHECK", note="A photo shows it.")],
                   questions_for_templater=[], job_reading=None)
        out = review.check(raw, [f], [])
        assert out["findings"] == [] and out["rejected"][0]["reason"].startswith("a stretch drawn black is a warning as it is")


# ---------------------------------------------------------------------------- one close-up per CRITICAL and WARNING
def test_a_close_up_of_each_critical_and_warning_follows_its_group_and_none_for_a_check(tmp_path, client):
    body = emailed(client, synthetic.three_levels(str(tmp_path)))
    labels = {x["label"]: x for x in body["files"][0]["findings"] if x.get("label")}
    assert {k: (v["severity"], v["rule"]) for k, v in labels.items()} == {
        "A1": ("CRITICAL", "R1"), "A2": ("WARNING", "R6"), "A3": ("WARNING", "R4"), "A4": ("WARNING", "R4"), "A5": ("WARNING", "R4")}
    assert captions(body) == ["A · Kitchen Three Levels · A1–A5", "A · Kitchen Three Levels · close-up of A1",
                              "A · Kitchen Three Levels · close-up of A2"]          # a wall with only a red line has none (Task 76)
    html_ = body["email"]["html"]
    assert len(re.findall(r'<img src="cid:', html_)) == 3 and "more warning" not in body["email"]["text"]


def test_a_close_up_says_what_it_is_about_on_the_picture(tmp_path):
    """Its pin, the row's name in bold and the email's words in grey go on top (Task 76: the pin's colour is the level); the finding's
    own lines thick and bright, the rest faded, its pin on the line in the drawing."""
    res = tc.run(synthetic.three_levels(str(tmp_path)))
    pics, (_, *seen) = painted.email(res, tmp_path / "e", focus={i for i, _ in markup.focus_items(res)})
    found = dict(markup.numbered(res))
    assert [(p["closeup"], p.get("level")) for p in pics] == [(False, None), ("close-up of A1", "CRITICAL"), ("close-up of A2", "WARNING")]
    for p, pic, label, name, words in zip(pics[1:], seen, ("A1", "A2"), ("Exposed end", "Corners"),
                                          ("No overhang added at the right edge", "Square outside corner, no radius: bottom edge and right edge")):
        pin, bold, *lines = pic.head
        assert pin[0] == label and bold[0] == name and " ".join(t for t, *_ in lines) == words
        assert {col for _, col, _ in lines} == {canvas.GREY} and "CRITICAL" not in words
        assert {label: it.pill for label, it in pic.pins.items()} == {label: canvas.SEV[p["level"]]}
        assert found[p["focus"]].severity == p["level"] and painted.untouched_pins(pic) == []
        assert [ln for ln in pic.lines if ln.get_alpha() in (None, 1) and ln.get_linewidth() >= markup.FOCUS_LW * 0.6]
        assert [ln for ln in pic.lines if ln.get_alpha() == markup.FOCUS_FADE]
        with Image.open(p["png"]) as img:
            assert img.size == (1200, 900) == tuple(p["size"])


WALLS_ONLY = (synthetic.vanity_return, synthetic.full_height)      # their only warnings are walls with no black line: no close-up


@pytest.mark.parametrize("make", [synthetic.black_corner, synthetic.bar_knee_wall, synthetic.sink_fit, synthetic.cutout,
                                  synthetic.island_open_side, synthetic.gappy_kitchen, synthetic.vanity_return,
                                  synthetic.full_height, synthetic.crowded_l], ids=lambda f: f.__name__)
def test_every_close_up_follows_the_rules(tmp_path, make):
    res = tc.run(make(str(tmp_path)))
    focus = {i for i, _ in markup.focus_items(res)}
    pics, seen = painted.email(res, tmp_path / "e", focus=focus)
    close = [pic for e, pic in zip(pics, seen) if e.get("focus")]
    assert len(close) == len(focus) and (focus or make in WALLS_ONLY)
    assert [painted.problems(res, pic) for pic in close] == [[]] * len(close) and all(pic.left == [] for pic in close)


def test_ten_close_ups_at_most_criticals_first():
    class F:
        def __init__(self, level, asks=None):
            self.severity, self.at, self.email = level, (0, 0), dict(asks=asks)
    one = dict(findings=[F("WARNING") for _ in range(8)] + [F("WARNING", asks="gap")])      # that one is not counted (Task 76)
    two = dict(findings=[F("WARNING") for _ in range(4)] + [F("CRITICAL")])
    real = markup.numbered
    try:
        markup.numbered = lambda res: list(enumerate(res["findings"], 1))
        picked, more = markup.pick_focus([one, None, two])
    finally:
        markup.numbered = real
    assert sum(len(v) for v in picked.values()) == markup.FOCUS_MAX == 10 and more == 3
    assert 5 in picked[2]                                           # the CRITICAL, though it comes last
    assert picked[0] == set(range(1, 9)) and picked[2] == {1, 5}    # then in drawing and report order


def test_the_email_says_how_many_more_have_no_close_up():
    f = dict(name="jane doe - kitchen_Exploded View.dxf", ok=True, job=dict(area="kitchen"), checklist=[], tall_splashes=[],
             pieces=[dict(label='60" top', kind="top")],
             findings=[dict(id="F1", rule="R6", severity="WARNING", piece='60" top', title="t", lines=[], at=[0, 0],
                            email=dict(row="Corners", note="square outside corner, no radius", edge=None, many=None))])
    pics = {1: [dict(png=b"a", pieces=['60" top'], letter="A", labels=["A1"]),
                dict(png=b"b", pieces=['60" top'], letter="A", closeup="close-up of A1", focus=1, level="WARNING", more=3)]}
    note = email_note.build("Jane Doe", [f], pictures=pics)
    assert "3 more warnings are marked on the drawings above, without a close-up (ten close-ups at most)." in note["text"]
    assert len(note["cids"]) == 2
    assert "1 more warning is marked" in email_note.more_line(1)


def test_a_close_up_leaves_the_email_when_the_review_lowers_its_finding():
    f = dict(name="jane doe - kitchen_Exploded View.dxf", ok=True, job=dict(area="kitchen"), checklist=[], tall_splashes=[],
             pieces=[dict(label='60" top', kind="top")],
             findings=[dict(id="F1", rule="R6", severity="WARNING", piece='60" top', title="t", lines=[], at=[0, 0],
                            email=dict(row="Corners", note="square outside corner, no radius", edge=None, many=None))])
    pics = {1: [dict(png=b"a", pieces=['60" top']), dict(png=b"b", pieces=['60" top'], closeup="close-up of A1", focus=1,
                                                        level="WARNING")]}
    kept = email_note.build("Jane Doe", [f], pictures=pics)
    lowered = email_note.build("Jane Doe", [f], dict(ok=True, questions=[], findings=[
        dict(ref="D1-F1", verdict="lower", new_severity="NOTE", note="A cabinet stands there.")]), pictures=pics)
    assert len(kept["cids"]) == 2 and [k for _, k, _ in lowered["cids"]] == [1]
    assert "close-up of A1" in kept["text"] and "close-up of A1" not in lowered["text"]


def test_telegram_stays_as_it_is(tmp_path, client):
    """The chat's pictures do not change: one markup per drawing and the detail sheet, no close-ups of their own."""
    body = emailed(client, synthetic.three_levels(str(tmp_path)))
    assert [p["kind"] for p in body["pictures"]] == ["markup", "detail"]
