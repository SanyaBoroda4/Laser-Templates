"""A top that goes round the end of a wall has no overhang there (R1, Task 86; the shop, 2026-12-26, on an alarm of 5 1/16" where the black line was the
wall's: "There should not be any alarm"). Made-up drawings only (tests/synthetic.py)."""
import os
import sys
from pathlib import Path

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

ROUND = "goes round the end of a wall"


@pytest.fixture(autouse=True)
def _names(monkeypatch):
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def overhangs(res):
    """What R1 says, but for the edges that are as they should be."""
    return [(f.severity, f.title) for f in res["findings"] if f.rule == "R1" and f.title != "overhang as it should be"]


def goes_round(size):
    return [("INFO", f"bottom edge {ROUND} {size} thick, flush with its other face")]


def too_far(size):
    return [("WARNING", f'bottom edge overhang is {size} on an exposed side, more than 1 1/8"')]


@pytest.mark.parametrize("left", [False, True])
@pytest.mark.parametrize("face", [False, True])
def test_the_end_of_a_wall_is_no_overhang(tmp_path, left, face):
    """At either end of the edge, and with the wall's far face drawn or not. The report says what it is; on the photo it has no number and no pin; the email's
    rows are those of the other edges."""
    res = tc.run(synthetic.round_wall(str(tmp_path), left=left, face=face))
    assert overhangs(res) == goes_round('5 1/16"')
    assert "It is the wall's, not a cabinet's: no overhang to judge." in tc.report(res)
    assert {c["row"]: c["value"] for c in tc.checklist(res) if c["row"] in ("Front overhang", "Exposed end")} == {"Front overhang": '1 1/2"', "Exposed end": '1"'}
    assert "5 1/16" not in str(tc.checklist(res))
    pics = painted.email(res, tmp_path / "e", focus=markup.pick_focus([res]).get(0, ()))[1] + [painted.sheet(res, Path(tmp_path))]
    assert len(pics) == 2 and [painted.problems(res, p) for p in pics] == [[], []]
    assert not [t for p in pics for t in p.texts if "5 1/16" in t] and len(pics[0].pins) == 2                      # the two installation gaps


@pytest.mark.parametrize("thick, said", [
    (2.875, too_far('2 7/8"')), (2.9375, too_far('2 15/16"')), (3.0, goes_round('3"')), (4.5, goes_round('4 1/2"')), (6.5, goes_round('6 1/2"')),
    (8.0, goes_round('8"')), (8.0625, [("INFO", 'seating overhang 8 1/16" (100" top, bottom edge)')]),
    (8.125, [("INFO", 'seating overhang 8 1/8" (100" top, bottom edge)')])])
def test_a_wall_is_3_to_8_inches_thick(tmp_path, thick, said):
    """Under that it is a step in a wall, over it no wall of a house: the edge is judged as ever (over 7" it is seating space)."""
    assert overhangs(tc.run(synthetic.round_wall(str(tmp_path), thick=thick))) == said


@pytest.mark.parametrize("off, said", [
    (0.25, goes_round('5 1/16"')), (-0.25, goes_round('5 1/16"')), (0.3125, too_far('5 3/8"')), (-0.3125, too_far('4 3/4"')), (0.375, too_far('5 7/16"'))])
def test_the_black_line_carries_the_walls_red_line_on(tmp_path, off, said):
    """Within 1/4". Further in or out it is a line of its own: a cabinet's."""
    assert overhangs(tc.run(synthetic.round_wall(str(tmp_path), off=off))) == said


@pytest.mark.parametrize("short, said", [
    (0.0, goes_round('5 1/16"')), (5.0, goes_round('5 1/16"')), (6.0, goes_round('5 1/16"')), (6.0625, too_far('5 1/16"')), (7.0, too_far('5 1/16"'))])
def test_the_black_line_comes_to_the_walls_end(tmp_path, short, said):
    """Up to 6" before it: the wall's line is often not drawn over the whole length."""
    assert overhangs(tc.run(synthetic.round_wall(str(tmp_path), short=short))) == said


@pytest.mark.parametrize("colors, level", [("grgrgggg", "WARNING"), ("gyrrgggg", "CHECK"), ("ggrrgggg", "CHECK")])
def test_all_of_it_is_red(tmp_path, colors, level):
    """The wall's end and its near face. A step to a green edge is a step in the top, one at a range is the range's."""
    got = overhangs(tc.run(synthetic.round_wall(str(tmp_path), colors=colors)))
    assert (level, '5 1/16"') in [(lv, title.split(" is ")[-1][:7]) for lv, title in got] and ROUND not in str(got)


def test_an_end_against_a_wall_is_judged_as_ever(tmp_path):
    """The usual end of a run: the side goes back to the wall behind it, as deep as the top. Its red line turns the other way, along the wall."""
    top = dict(pts=[(0, 0), (60, 0), (60, 25.5), (0, 25.5)], colors="ggrr", radius={1: 0.25}, lines=[((0, 1.5), (54.9375, 1.5)), ((54.9375, 1.5), (54.9375, 25.5))])
    assert overhangs(tc.run(synthetic.shaped(str(tmp_path), [top]))) == [("WARNING", 'right end overhang is 5 1/16" on an exposed side, more than 1 1/8"')]
