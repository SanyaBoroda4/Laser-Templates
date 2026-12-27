"""The zoomed photos of the email and of the chat: one of every CRITICAL, right after its area's big photo (Tasks 60 and 79), and "drawn
black: polished?" as a WARNING (Task 60).

The shop, 2026-12-23: "for warnings ( orange) i dont need zoomed in photos below. We need only zoomed in for critical warnings from template
checker". Made-up drawings only; the addresses are made up too."""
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
    assert '! Polish (A3): 11/16" of the outline is drawn black: polished?' in text                # its size, as on the photo (Task 85)
    assert "1 drawing  ·  2 to look at\n" in text                              # and the walls with no black line
    assert "#fff8c5" in body["email"]["html"]                                    # the yellow row
    assert "[R0 WARNING]" in body["telegram_html"] and "R0 CHECK" not in body["telegram_html"]


def test_drawn_black_is_drawn_in_the_warning_colour(tmp_path):
    res = tc.run(synthetic.black_corner(str(tmp_path)))
    _, (pic,) = painted.email(res, tmp_path / "e", focus=markup.pick_focus([res]).get(0, ()))      # a WARNING: no zoomed photo
    band = [ln for ln in pic.lines if ln.get_color() == canvas.SEV["WARNING"] and ln.get_alpha() not in (None, 1)]
    assert band and all(ln.get_linewidth() > 10 for ln in band)                   # a wide band under the stretch
    assert "drawn black" in painted.sheet(res, tmp_path).key


def test_the_review_never_lowers_a_stretch_drawn_black():
    for rule, title in (("R0", "part of the outline has no finish colour (drawn black)"),
                        ("R5", "part of an edge past the wall end is drawn black")):
        f = dict(name="a.dxf", ok=True, findings=[dict(id="F1", rule=rule, severity="WARNING", piece="drawing", title=title,
                                                        lines=["x"], email=None)], checklist=[], pieces=[], job={})
        raw = dict(summary="s", findings=[dict(id="D1-F1", verdict="lower", new_severity="CHECK", note="A photo shows it.")],
                   questions_for_templater=[], job_reading=None)
        out = review.check(raw, [f], [])
        assert out["findings"] == [] and out["rejected"][0]["reason"].startswith("a stretch drawn black is a warning as it is")


# ---------------------------------------------------------------------------- one zoomed photo per CRITICAL, right after its area's
KINDS = {                                                        # what a zoomed photo shows, and a drawing with one
    "overhang": lambda d: synthetic.vanity(d, front=0.75, name="demo - kitchen"), "none": synthetic.rounded_l,
    "splash": lambda d: synthetic.kitchen_splash(d, name="demo - kitchen", added=False), "sink": lambda d: synthetic.sink_fit(d, box=30, cut=29, lip=1),
    "open": synthetic.open_outline, "bare": lambda d: synthetic.tall_splash(d, "rgrr", over=[(-0.125, 58.625)]),
    "outlet": lambda d: synthetic.tall_splash(d, outlets=[(1.375, 6)])}


def zoomed(res, folder):
    """[(what email_pictures says of it, the zoomed photo)] of a drawing, and its big one."""
    out, seen = painted.email(res, folder, focus=markup.pick_focus([res]).get(0, ()))
    return list(zip(out[1:], seen[1:])), seen[0]


def test_a_zoomed_photo_of_each_critical_follows_its_areas_photo_and_none_of_a_warning(tmp_path, client):
    body = emailed(client, synthetic.vanity(str(tmp_path)), synthetic.three_levels(str(tmp_path)))
    labels = {x["label"]: x for f in body["files"] for x in f["findings"] if x.get("label")}
    assert {k: (v["severity"], v["rule"]) for k, v in labels.items()} == {
        "A1": ("WARNING", "R4"), "A2": ("WARNING", "R4"),
        "B1": ("CRITICAL", "R1"), "B2": ("WARNING", "R6"), "B3": ("WARNING", "R4"), "B4": ("WARNING", "R4"), "B5": ("WARNING", "R4")}
    page = body["email"]["html"]
    assert re.findall(r'<img src="cid:[^"]+" alt="([^"]*)"', page) == ["A · Vanity", "B · Kitchen Three Levels", "B · Kitchen Three Levels, B1 up close"]
    assert page.rindex("Corners") > page.rindex("<img") and "up close" not in body["email"]["text"]      # then the area's list
    assert [(p["closeup"], p["caption"]) for p in body["photos"]] == [                                     # the chat gets the same photos
        (False, "Template check · Demo\nA · Vanity"), (False, "B · Kitchen Three Levels"),
        (True, "B1 · Front overhang: No overhang added at the bottom and right edges")]


@pytest.mark.parametrize("kind", KINDS)
def test_a_zoomed_photo_says_what_is_wrong_and_shows_it_on_the_line(tmp_path, kind):
    """Its pin, the row's name in bold and the email's words in grey on top; the finding's own lines thick and bright, the rest faded, its pin on
    the line itself; closer than the big photo."""
    res = tc.run(KINDS[kind](str(tmp_path)))
    found, close, big = dict(markup.numbered(res)), *zoomed(res, tmp_path / "e")
    assert kind in {markup.zoom_kind(res, found[e["focus"]])[0] for e, _ in close}
    words = markup.focus_words(res, {e["focus"] for e, _ in close})
    assert [i for i, f in found.items() if f.severity == "CRITICAL" and f.at is not None] == sorted(e["focus"] for e, _ in close)
    for e, pic in close:
        pin, bold, *lines = pic.head
        name, _, note = words[e["focus"]].partition(": ")
        assert (pin[0], bold[0]) == (res["labels"][e["focus"]], name)
        assert " ".join(x for x, *_ in lines).replace("\u00a0", " ") == note[:1].upper() + note[1:]
        assert {col for _, col, _ in lines} == {canvas.GREY} and "CRITICAL" not in " ".join(pic.texts)
        assert {label: it.pill for label, it in pic.pins.items()} == {pin[0]: canvas.SEV["CRITICAL"]} and painted.untouched_pins(pic) == []
        assert [ln for ln in pic.lines if ln.get_alpha() in (None, 1) and ln.get_linewidth() >= markup.FOCUS_LW * 0.6]
        assert [ln for ln in pic.lines if ln.get_alpha() == markup.FOCUS_FADE]
        assert painted.problems(res, pic) == [] and pic.left == [] and e["level"] == "CRITICAL" and e["letter"] == "A"
        big_ppu, ppu = (p.drawings[0][1].ppu / p.size[0] for p in (big, pic))
        assert ppu > 1.2 * big_ppu
        with Image.open(e["png"]) as img:
            assert img.size == (1200, 900) == tuple(e["size"])


def test_an_overhang_too_short_has_its_size_on_an_arrow_between_the_two_lines(tmp_path):
    """Task 79, point 5: "where the finding has a size, the zoomed photo shows it with an arrow and the number"."""
    ((_, pic),), _ = zoomed(tc.run(KINDS["overhang"](str(tmp_path))), tmp_path / "e")
    assert set(pic.texts) == {'3/4"', "cabinet", "front edge"} and "m:size" in pic.gids
    lo, hi = sorted(q[1] for q in pic.drawings[0][1].plan.res["rows"][0]["side"].line.coords[:1] + [(0, 0.75)])
    assert (lo, hi) == (0, 0.75) and pic.text('3/4"').color == canvas.OFF


@pytest.mark.parametrize("closer,in_sight", [(markup.FOCUS_CLOSER, 3), (2.0, 1)])
def test_every_edge_in_sight_with_no_overhang_says_no_cabinet_line(tmp_path, monkeypatch, closer, in_sight):
    """One finding for all of them; the words stand at each that is in the photo, once. From nearer, an L's long front begins past the photo's rim."""
    monkeypatch.setattr(markup, "FOCUS_CLOSER", closer)
    res = tc.run(synthetic.rounded_l(str(tmp_path)))
    ((e, pic),), _ = zoomed(res, tmp_path / "e")
    edges = [r["side"] for r in res["rows"] if r.get("verdict") == "no cabinet line"]
    words = [it for it in pic.items if painted.said(it) == "no cabinet line"]
    assert pic.head[2][0] == "No overhang added at the right and bottom edges"                   # the front first
    assert len(edges) == 3 and len(words) == in_sight == len({id(it.tag[1]) for it in words} & {id(sd) for sd in edges})
    for it in words:
        assert painted.shape(it).distance(it.tag[1].line) * pic.drawings[0][1].ppu < 30 and it.color == canvas.SEV["CRITICAL"]


def test_a_splash_that_must_grow_shows_where_its_end_has_to_be_and_how_much_further(tmp_path):
    res = tc.run(KINDS["splash"](str(tmp_path)))
    close, _ = zoomed(res, tmp_path / "e")
    assert [pic.head[1][0] for _, pic in close] == ["Front overhang", "Splashes"]
    pic = close[1][1]
    (a, b, more), = markup.splash_ends(res["fixes"][0]["splashes"][0])
    assert " ".join(x for x, *_ in pic.head[2:]).replace("\u00a0", " ") == 'Length 60" → 60 3/4"'
    assert (a, b, more) == ((60.0, 29.0), (60.75, 29.0), 0.75) and '+3/4"' in pic.texts and {"m:more0", "m:grow0"} <= set(pic.gids)


def test_a_sink_too_big_shows_the_space_between_the_panels(tmp_path):
    ((_, pic),), _ = zoomed(tc.run(KINDS["sink"](str(tmp_path))), tmp_path / "e")
    assert sorted(pic.texts) == ['30" between the panels · sink 31"', 'sink 1/2" past the left panel', 'sink 1/2" past the right panel']


def test_ten_zoomed_photos_at_most_in_drawing_and_report_order(monkeypatch):
    class F:
        def __init__(self, level):
            self.severity, self.at = level, (0, 0)
    one, two = (dict(findings=[F(lv) for lv in levels]) for levels in (["CRITICAL"] * 7 + ["WARNING"] * 3, ["WARNING"] + ["CRITICAL"] * 6))
    monkeypatch.setattr(markup, "numbered", lambda res: list(enumerate(res["findings"], 1)))
    assert markup.pick_focus([one, None, two]) == {0: set(range(1, 8)), 2: {2, 3, 4}} and markup.FOCUS_MAX == 10
    lowered = {0: {i: "WARNING" for i in range(1, 6)}}                                # after the AI review: the places go to the others
    assert markup.pick_focus([one, None, two], lowered) == {0: {6, 7}, 2: {2, 3, 4, 5, 6, 7}}


def fronts(folder, *sizes, corner=False, name="demo - kitchen fronts"):
    """Kitchen tops side by side, each with its own front overhang. corner: first a top round an inside corner, 3/4" at its two fronts."""
    tops = [dict(pts=[(x, 0), (x + 50, 0), (x + 50, 25.5), (x, 25.5)], colors="grrr", lines=[((x, oh), (x + 50, oh))])
            for x, oh in zip(range(130 * corner, 999, 60), sizes)]
    if corner:
        tops.insert(0, dict(pts=[(0, 0), (25.5, 0), (25.5, 40), (100, 40), (100, 65.5), (0, 65.5)], colors="gggrrr", radius={1: 0.25, 2: 0.25},
                            lines=[((0, 1), (24.75, 1)), ((24.75, 1), (24.75, 40.75)), ((24.75, 40.75), (100, 40.75))]))
    return synthetic.shaped(str(folder), tops, name=name)


def test_one_number_at_several_edges_has_one_zoomed_photo_with_all_its_pins(tmp_path, client):
    """The shop, 2026-12-26, on four photos of one drawing that said the same: "Agree, that makes a lot of sense." One photo, of the first of these edges, with
    all their pins on it; another number has its own. The big photo keeps every pin; the chat's caption and the email's picture text name them all."""
    path = fronts(tmp_path, 1.0, 0.75, 0.75, corner=True)
    res = tc.run(path)
    out, (big, *close) = painted.email(res, tmp_path / "e", focus=markup.pick_focus([res]).get(0, ()))
    reds = {res["labels"][i]: i for i, f in markup.numbered(res) if f.severity == "CRITICAL"}
    same = ["A1", "A2", "A3", "A4"]
    assert sorted(reds) == [*same, "A5"] and set(reds) <= set(big.pins)
    assert [(e["labels"], e["findings"], e["focus"]) for e in out[1:]] == [(same, sorted(reds[n] for n in same), reds["A1"]), (["A5"], [reds["A5"]], reds["A5"])]
    assert [pic.head[0][0] for pic in close] == ["A1–A4", "A5"] and [sorted(pic.pins) for pic in close] == [["A1"], ["A5"]]
    assert [" ".join(x for x, *_ in pic.head[1:]).replace("\u00a0", " ") for pic in close] == [
        'Front overhang 3/4" at 4 edges · standard 1 1/2"', 'Front overhang Front: 1" · standard 1 1/2"']
    assert [painted.problems(res, p) for p in (big, *close)] == [[]] * 3
    body = emailed(client, path)
    assert [p["caption"] for p in body["photos"] if p["closeup"]] == ['A1–A4 · Front overhang: 3/4" at 4 edges · standard 1 1/2"',
                                                                     'A5 · Front overhang: Front: 1" · standard 1 1/2"']
    alts = re.findall(r'<img src="cid:[^"]+" alt="([^"]*)"', body["email"]["html"])
    assert [a.split(", ", 1)[1] for a in alts[1:]] == ["A1–A4 up close", "A5 up close"] and "without a photo up close" not in body["email"]["text"]


def test_a_number_at_several_edges_counts_once_in_the_limit(monkeypatch):
    class F:
        severity, at, rule, piece = "CRITICAL", (0, 0), "R1", "top"

        def __init__(self, size, row="Front overhang", edge="front edge"):
            self.email = tc.mail(row, f'**{size}** · standard 1 1/2"', edge=edge)
    monkeypatch.setattr(markup, "numbered", lambda res: list(enumerate(res["findings"], 1)))
    res = dict(findings=[F('3/4"'), F('1/2"'), F('3/4"'), F('3/4"'), F('1/4"'), F('1/2"', edge="left end"), *(F(f'{n}"', "Exposed end") for n in range(2, 11))])
    assert markup.pick_focus([res]) == {0: {1, 2, 5, *range(7, 14)}}                                 # 3 numbers for 6 edges, and 7 of the 9 others
    lowered = {0: {1: "WARNING", 3: "NOTE"}}                                                         # after the review: of the first that is left
    assert markup.pick_focus([res], lowered) == {0: {2, 4, 5, *range(7, 14)}}
    assert markup.same_number(res, [2, 4, 5, 6]) == {2: ('Front overhang: 1/2" at 2 edges · standard 1 1/2"', [2, 6])}


def test_edges_that_the_review_lowered_leave_the_zoomed_photo(tmp_path):
    """Two of four: the photo is of the first that is left and names those two. Edges of one name have the words of one, as in the list."""
    res = tc.run(fronts(tmp_path, 0.75, 0.75, 0.75, 0.75))
    ids = [i for i, f in markup.numbered(res) if f.severity == "CRITICAL"]
    levels = {ids[0]: "WARNING", ids[2]: "WARNING"}
    focus = markup.pick_focus([res], {0: levels})[0]
    out, seen = painted.email(res, tmp_path / "e", focus=focus, levels=levels)
    assert focus == {ids[1]} and [(e["labels"], e["findings"]) for e in out[1:]] == [(["A2", "A4"], [ids[1], ids[3]])]
    assert " ".join(x for x, *_ in seen[1].head).replace("\u00a0", " ") == 'A2, A4 Front overhang Front: 3/4" · standard 1 1/2"'


def critical(n, level="CRITICAL"):
    return dict(id=f"F{n}", rule="R1", severity=level, piece='60" top', title="t", lines=[], at=[0, 0],
                email=dict(row="Front overhang", note="no overhang added", edge="front", many=None))


def with_photos(*findings, zoomed=()):
    f = dict(name="jane doe - kitchen_Exploded View.dxf", ok=True, job=dict(area="kitchen"), checklist=[], tall_splashes=[],
             pieces=[dict(label='60" top', kind="top")], findings=list(findings))
    return f, {1: [dict(png=b"a", letter="A", labels=[], focus=None, level=None)]
               + [dict(png=b"b", letter="A", labels=[f"A{n}"], focus=n, level="CRITICAL") for n in zoomed]}


def test_the_email_says_how_many_more_have_no_zoomed_photo():
    f, pics = with_photos(*(critical(n) for n in range(1, 5)), critical(5, "WARNING"), zoomed=(1, 2))
    note = email_note.build("Jane Doe", [f], pictures=pics)
    said = "2 more are marked in red on the photo, without a photo up close."
    assert said in note["text"].splitlines() and note["html"].rindex("<img") < note["html"].index(said) < note["html"].index("overhang added")
    assert len(note["cids"]) == 3 and email_note.more_line(1).startswith("1 more is marked")
    pics[1][1] |= dict(labels=["A1", "A3", "A4"], findings=[1, 3, 4])                              # one number at three edges: none is without a photo
    note = email_note.build("Jane Doe", [f], pictures=pics)
    assert "without a photo" not in note["text"] and "A1, A3, A4 up close" in note["html"] and len(note["cids"]) == 3
    f, pics = with_photos(critical(1), critical(2, "WARNING"), zoomed=(1,))
    assert "marked in red" not in email_note.build("Jane Doe", [f], pictures=pics)["text"]


def test_a_zoomed_photo_leaves_the_email_when_the_review_lowers_its_finding():
    f, pics = with_photos(critical(1), zoomed=(1,))
    kept = email_note.build("Jane Doe", [f], pictures=pics)
    lowered = email_note.build("Jane Doe", [f], dict(ok=True, questions=[], findings=[
        dict(ref="D1-F1", verdict="lower", new_severity="WARNING", note="A cabinet stands there.")]), pictures=pics)
    assert len(kept["cids"]) == 2 and [k for _, k, _ in lowered["cids"]] == [1]
    assert "A1 up close" in kept["html"] and "up close" not in lowered["html"] + lowered["text"]


def test_the_chat_gets_the_full_size_sheet_as_before(tmp_path, client):
    """One sheet per drawing; the sheet of details went with Task 79: the photos say it."""
    body = emailed(client, synthetic.three_levels(str(tmp_path)))
    assert [p["kind"] for p in body["pictures"]] == ["markup"]
