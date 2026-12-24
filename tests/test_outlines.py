"""An outline that does not close (Task 83): two lines that cross at a corner, a side drawn in another color, an edge drawn only as far as the
cabinet, and a top that is not checked, which the email says in red. Made-up drawings only (tests/synthetic.py)."""
import os
import sys
from pathlib import Path

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

LOUD = ("CRITICAL", "WARNING", "CHECK")
OPEN_TOP = "The top was not checked: its outline does not close. Close it and send it again."


def about_the_outline(res):
    return [(f.severity, f.title) for f in res["findings"] if f.rule == "R0" and f.severity != "INFO"]


def notes(res):
    """The R0 sentences of the email, as they are shown."""
    return [r["note"].replace("**", "") for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] in ("Drawing", "Polish")]


def tops(res):
    return [p.label for p in res["pieces"]]


def shown(res, folder):
    """Every picture of the drawing follows the rules; the texts of the big photo, and of all the pictures together."""
    pics = painted.email(res, folder / "e")[1] + [painted.sheet(res, folder)]
    for pic in pics:
        assert painted.problems(res, pic) == [], pic.name
    return pics[0].texts, [t for pic in pics for t in pic.texts]


# ---------------------------------------------------------------------------- two lines past their corner
@pytest.mark.parametrize("past, severity", [(1 / 16, "NOTE"), (0.125, "NOTE"), (0.25, "WARNING"), (1.5, "WARNING"), (2.0, "WARNING")])
def test_two_lines_that_cross_at_a_corner_are_read_up_to_it(tmp_path, past, severity):
    """Each up to 2" past the crossing. The top is checked, and its corner is judged like any other: it has no radius."""
    res = tc.run(synthetic.crossed(str(tmp_path), past=past))
    assert tops(res) == ['96" top'] and not res["open_chains"] and tc.to_dict(res)["unchecked"] == []
    told = about_the_outline(res)
    assert [s for s, _ in told] == [severity] and (severity == "NOTE" or notes(res) == [f"2 lines run {tc.inch(past, 32)} past their corner: trim them"])
    assert {r["side"].name: r["cab"][0] for r in res["rows"]} == {"front": pytest.approx(1.5), "right end": pytest.approx(1.0)}
    (corner,) = [f for f in res["findings"] if f.rule == "R6" and f.severity in LOUD]
    assert corner.at == (pytest.approx(96.0), pytest.approx(0.0))
    big, _ = shown(res, tmp_path)
    assert "not checked" not in big and "no radius" in big


@pytest.mark.parametrize("past, other", [(1.5, 0.0), (0.5, 0.0), (1.5, 0.25)])
def test_one_line_past_the_corner_and_two_by_different_lengths(tmp_path, past, other):
    res = tc.run(synthetic.crossed(str(tmp_path), past=past, other=other))
    assert tops(res) == ['96" top'] and notes(res) == [f"1 line runs {tc.inch(past)} past its corner: trim it" if not other else
                                                       '2 lines run 1/4"–1 1/2" past their corner: trim them']


@pytest.mark.parametrize("past", [2.25, 3.0])
def test_more_than_two_inches_past_the_corner_is_not_checked(tmp_path, past):
    """And no size of an opening is made of the two ends: the lines meet, they only run on."""
    res = tc.run(synthetic.crossed(str(tmp_path), past=past))
    assert res["pieces"] == [] and about_the_outline(res) == [("CRITICAL", "the top was not checked: its outline does not close")]
    assert notes(res) == [OPEN_TOP]
    _, texts = shown(res, tmp_path)
    assert "not checked" in texts and not [t for t in texts if t.startswith("open ")]


# ---------------------------------------------------------------------------- a side in another color
@pytest.mark.parametrize("attrs, color", [(synthetic.B, "blue"), (synthetic.K, "black")])
@pytest.mark.parametrize("second", [False, True])
def test_a_side_drawn_in_another_color_closes_the_top(tmp_path, attrs, color, second):
    """The top is checked with it, and only that side's polish is asked for."""
    res = tc.run(synthetic.side_in(str(tmp_path), attrs, second=second))
    assert sorted(tops(res)) == ['60" top'] * 2 and not res["open_chains"]
    assert notes(res) == [f"Left end: drawn {color}: polished?"]
    (told,) = [f for f in res["findings"] if f.rule in ("R0", "R5") and f.severity in LOUD]
    assert told.severity == "WARNING" and told.at == (pytest.approx(90.0), pytest.approx(12.75))
    assert not [f for f in res["findings"] if f.rule in ("R2", "R4") and f.at == told.at]                        # nothing else about it
    big, _ = shown(res, tmp_path)
    assert f"drawn {color}, polished ?" in [" ".join(t.split()) for t in big]


def test_a_sink_cabinet_that_only_touches_the_outline_is_no_side_of_it(tmp_path):
    res = tc.run(synthetic.side_in(str(tmp_path), box=True))
    assert len(tops(res)) == 1 and about_the_outline(res)[0][0] == "CRITICAL" and not [n for n in notes(res) if "drawn blue" in n]


# ---------------------------------------------------------------------------- an edge drawn as far as the cabinet
@pytest.mark.parametrize("kw, words", [
    (dict(), 'The yellow edge at the range stops 1 1/2" before the corner. Draw the rest: polished or not?'),
    (dict(short=0.75), 'The yellow edge at the range stops 3/4" before the corner. Draw the rest: polished or not?'),
    (dict(beside=False), 'The yellow edge stops 1 1/2" before the corner. Draw the rest: polished or not?'),                # no range opening measured
    (dict(color=synthetic.R, beside=False, short=1.0), 'The red edge stops 1" before the corner. Draw the rest: polished or not?')])
def test_an_edge_that_stops_at_the_cabinet(tmp_path, kw, words):
    """Where a red end stops right at the cabinet line the question is the one of Task 27, as ever: "open 1 1/2" past the panel: polished?"."""
    res = tc.run(synthetic.short_edge(str(tmp_path), **kw))
    size = tc.inch(kw.get("short", 1.5))
    assert notes(res) == [words] and [s for s, _ in about_the_outline(res)] == ["WARNING"]
    (gap,) = tc.to_dict(res)["outline_gaps"]
    assert gap["short"] == f"the {'red' if 'color' in kw else 'yellow'} edge stops {size} before the corner"
    big, texts = shown(res, tmp_path)
    assert f"not drawn {size}" in [" ".join(t.split()) for t in big] and not [t for t in texts if t.startswith("open ")]


def test_a_smaller_opening_keeps_its_words(tmp_path):
    res = tc.run(synthetic.short_edge(str(tmp_path), short=0.25))
    assert notes(res) == ['open 1/4": close it'] or 'open 1/4"' in " ".join(notes(res))
    assert any(t.startswith('open 1/4"') for t in shown(res, tmp_path)[1])


# ---------------------------------------------------------------------------- not checked
def test_a_top_whose_outline_does_not_close_is_named_in_red(tmp_path):
    """Until Task 83 a top beside others was left out without a word. The good one is checked."""
    res = tc.run(synthetic.side_in(str(tmp_path), None))
    assert tops(res) == ['60" top']
    assert notes(res) == ["The right top was not checked: its outline does not close. Close it and send it again."]
    (row,) = [r for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] == "Drawing"]
    assert (row["mark"], row["refs"]) == ("crit", "F1")
    (t,) = tc.to_dict(res)["unchecked"]
    assert t["name"] == "right top" and t["short"] == "the right top was not checked: its outline does not close" and len(t["at"]) == 2
    big, texts = shown(res, tmp_path)
    assert "not checked" in big and 'open 25 1/2"' in texts
    assert "right top was not checked" in tc.report(res)


def test_three_lines_that_meet_at_a_corner(tmp_path):
    """A strip behind the range shares its lines with both tops: both are named in one row, and the report says where the lines meet."""
    res = tc.run(synthetic.strip_behind(str(tmp_path)))
    assert notes(res) == ["2 tops were not checked: their outlines do not close. Close them and send them again."]
    assert about_the_outline(res) == [("CRITICAL", f"the {side} top was not checked: its outline does not close") for side in ("left", "right")]
    text = tc.report(res)
    assert "Three lines meet at (30.0, 25.5)" in text and "Three lines meet at (60.0, 25.5)" in text
    big, _ = shown(res, tmp_path)
    assert big.count("not checked") == 2


def test_single_lines_that_only_touch_each_other():
    """No two of them run on into each other, so there is no chain to close: the top is what they stand round, and the check goes on."""
    lines = [tc.Seg("LINE", tc.OUTLINE_LAYER, "red", str(n), p, q) for n, (p, q) in enumerate((((0, 0), (40, 0)), ((20, 0), (20, 25)), ((0, 12), (20, 12))))]
    data = dict(segs=lines, opens=[])
    tc.open_tops(data, [], [[s] for s in lines], dict(type="kitchen"))
    (t,) = data["unchecked"]
    assert (t["name"], t["kind"]) == ("top", "top") and t["poly"].bounds == (0, 0, 40, 25) and data["astray"] == []


def test_the_ai_never_calls_such_a_top_fine_and_never_lowers_it(tmp_path):
    from service import app as svc
    from service import reader, review
    path = synthetic.side_in(str(tmp_path), None)
    f = svc.file_entry(os.path.basename(path), *svc.check_dxf(Path(path), None))
    _, content = reader.build_request([f], None, [], [], [])
    assert "Also drawn, not in the list: the right top was not checked: its outline does not close." in content[0]["text"]
    for guide in (review.RULES_FILE, reader.GUIDE_FILE):
        assert "never call it fine" in guide.read_text(encoding="utf-8") or "never called fine" in guide.read_text(encoding="utf-8")
    (x,) = [x for x in f["findings"] if x["severity"] == "CRITICAL"]
    out = review.check(dict(summary="", findings=[dict(id=f"D1-{x['id']}", verdict="lower", new_severity="NOTE", note="The photo shows it.")], photo_notes=[],
                            email_points=[], questions_for_templater=["Can you close the outline of the right top?"], job_reading=None), [f], [])
    assert out["findings"] == [] and out["questions"] == [] and len(out["rejected"]) == 2
