"""A farmhouse sink in the front edge, and its reveal (Task 83). Made-up drawings only (tests/synthetic.py)."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

UNEVEN = (0.25, 0.3125, 0.4375)


def loud(res):
    """What the email says, but for the installation gaps of a run between two walls."""
    return [(f.severity, f.rule, f.title) for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK") and f.rule != "R4"]


def sinks(res):
    return [(s["wide"], s["deep"], s["short"]) for s in tc.to_dict(res)["farm_sinks"]]


def rows(res, row):
    return [c for c in tc.checklist(res) if c["row"] == row]


@pytest.mark.parametrize("island", [False, True])
@pytest.mark.parametrize("turned", [0, 1, 2, 3])
@pytest.mark.parametrize("reveal, words", [((0.25, 0.25, 0.25), 'reveal 1/4"'), (UNEVEN, 'reveal 1/4"–7/16"'), (None, "reveal not drawn")])
def test_a_farmhouse_sink_in_a_top_and_in_an_island(tmp_path, island, turned, reveal, words):
    """The shop, 2026-12-24: "good job on determining farm house sink. But it woukd be nice if you determine overhang if the counter over the sink
    distance between black and green line. It is called reveal." Its sides are no front and no exposed end, whichever way the piece lies."""
    res = tc.run(synthetic.farmhouse(str(tmp_path), reveal=reveal, island=island, turned=turned))
    (sink,) = sinks(res)
    assert sink == (pytest.approx(30.0), pytest.approx(19.0), f'farmhouse · opening 30" × 19" · {words}')
    assert loud(res) == [] and not [f for f in res["findings"] if f.rule == "R3" and f.severity != "INFO"]         # nothing asked, not about a lip either
    assert rows(res, "Sink") == [dict(row="Sink", value=sink[2])]                      # a row with a check mark: nothing asked in it
    sides = [sd for p in res["pieces"] for sd in p.sides if p.farm and sd.role == tc.SINK_SIDE]
    assert len(sides) == 3 and not {id(r["side"]) for r in res["rows"]} & {id(sd) for sd in sides}                  # no overhang is measured on them
    assert not res["ranges"] and tc.report(res)


def test_each_side_of_the_reveal_is_measured_and_written(tmp_path):
    """Where the sides differ each has its own number on the photo; an even one is said once, in the notch or in front of it."""
    res = tc.run(synthetic.farmhouse(str(tmp_path), reveal=UNEVEN))
    (s,) = tc.to_dict(res)["farm_sinks"]
    assert s["reveal"] == dict(left=[0.25, 0.25], back=[0.312, 0.312], right=[0.438, 0.438])          # least and most of each side
    even = tc.run(synthetic.farmhouse(str(tmp_path), name="demo - kitchen farmhouse even"))
    none = tc.run(synthetic.farmhouse(str(tmp_path), reveal=None, name="demo - kitchen farmhouse bare"))
    for r, said, more in ((res, 'farmhouse sink\nreveal 1/4"–7/16"', ['1/4"', '5/16"', '7/16"']), (even, 'farmhouse sink\nreveal 1/4"', []),
                          (none, "farmhouse sink", [])):
        (pic,) = painted.email(r, tmp_path / f"e{len(more)}{len(said)}")[1][:1]
        assert painted.problems(r, pic) == []
        own = [t for t in pic.texts if t.startswith("farmhouse")]
        assert [" ".join(t.split()) for t in own] == [" ".join(said.split())]
        blue = [t for t in pic.texts if t in ('1/4"', '5/16"', '7/16"')]
        assert sorted(blue) == sorted(more)
        assert painted.problems(r, painted.sheet(r, tmp_path)) == []


@pytest.mark.parametrize("kw, why", [
    (dict(wide=19.0), "too narrow"), (dict(wide=43.0), "too wide"), (dict(deep=11.0), "not deep enough"), (dict(deep=23.0, island=True), "too deep"),
    (dict(colors="rrr"), "a column"), (dict(colors="grg"), "a wall at its back"), (dict(colors="yyy"), "a range")])
def test_what_is_no_farmhouse_sink(tmp_path, kw, why):
    """20" to 42" wide and 12" to 22" deep, its three sides green, and open to the front."""
    res = tc.run(synthetic.farmhouse(str(tmp_path), **kw))
    assert sinks(res) == [] and not [p for p in res["pieces"] if p.farm] and not [c for c in rows(res, "Sink") if "farmhouse" in c["value"]], why


@pytest.mark.parametrize("wide, deep", [(20.0, 12.0), (42.0, 22.0)])
def test_the_smallest_and_the_largest(tmp_path, wide, deep):
    assert [(w, d) for w, d, _ in sinks(tc.run(synthetic.farmhouse(str(tmp_path), wide=wide, deep=deep)))] == [(pytest.approx(wide), pytest.approx(deep))]


def test_a_yellow_notch_for_a_range_stays_a_range_opening(tmp_path):
    res = tc.run(synthetic.range_notch(str(tmp_path)))
    assert res["ranges"] and sinks(res) == [] and not rows(res, "Sink")


def test_its_corners_are_checked_as_ever(tmp_path):
    """The two corners at the front need a radius like any other; the two at the back are inside corners."""
    path = synthetic.shaped(str(tmp_path), [dict(
        pts=[(0, 0), (30, 0), (30, 19), (60, 19), (60, 0), (90, 0), (90, 25.5), (0, 25.5)], colors="gggggrrr", radius={2: 0.5, 3: 0.5},
        lines=[((0, 1.5), (28.5, 1.5)), ((61.5, 1.5), (90, 1.5))])], name="demo - kitchen farmhouse square")
    res = tc.run(path)
    assert len(sinks(res)) == 1
    corners = [f for f in res["findings"] if f.rule == "R6" and f.severity in ("CRITICAL", "WARNING", "CHECK")]
    assert len(corners) == 2 and {f.at for f in corners} == {(30.0, 0.0), (60.0, 0.0)}
    pic = painted.email(res, tmp_path / "e")[1][0]
    assert pic.texts.count("no radius") == 2 and painted.problems(res, pic) == []


def test_the_ai_is_told_of_it(tmp_path):
    """The guides have the rule, and the reader's request says what stands in the notch."""
    sys.path.insert(0, ROOT)
    from pathlib import Path

    from service import app as svc
    from service import reader, review
    path = synthetic.farmhouse(str(tmp_path))
    f = svc.file_entry(os.path.basename(path), *svc.check_dxf(Path(path), None))
    _, content = reader.build_request([f], None, [], [], [])
    assert "a farmhouse sink stands in the notch of its front edge" in content[0]["text"]
    for guide in (review.RULES_FILE, reader.GUIDE_FILE):
        assert "farmhouse sink" in guide.read_text(encoding="utf-8")
    out = review.check(dict(summary="", findings=[], photo_notes=[], email_points=[], questions_for_templater=["Is the farmhouse sink's lip over the cut-out?"],
                            job_reading=None), [f], [])
    assert out["questions"] == [] and "the Sink row covers it" in out["rejected"][0]["reason"]
