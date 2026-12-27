"""A farmhouse sink in the front edge, and its reveal (Task 83). Made-up drawings only (tests/synthetic.py)."""
import math
import os
import sys

import pytest
from shapely.geometry import Point, Polygon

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
    """Its words in the notch say the reveal; each side has its number on the photo (the shop, 2026-12-26, with one reveal all round, said in the words
    alone: "I still cant see reveal at the farmhouse sink")."""
    res = tc.run(synthetic.farmhouse(str(tmp_path), reveal=UNEVEN))
    (s,) = tc.to_dict(res)["farm_sinks"]
    assert s["reveal"] == dict(left=[0.25, 0.25], back=[0.312, 0.312], right=[0.438, 0.438])          # least and most of each side
    even = tc.run(synthetic.farmhouse(str(tmp_path), name="demo - kitchen farmhouse even"))
    none = tc.run(synthetic.farmhouse(str(tmp_path), reveal=None, name="demo - kitchen farmhouse bare"))
    for r, said, more in ((res, 'farmhouse sink\nreveal 1/4"–7/16"', ['1/4"', '5/16"', '7/16"']), (even, 'farmhouse sink\nreveal 1/4"', ['1/4"'] * 3),
                          (none, "farmhouse sink", [])):
        (pic,) = painted.email(r, tmp_path / f"e{len(more)}{len(said)}")[1][:1]
        assert painted.problems(r, pic) == []
        own = [t for t in pic.texts if t.startswith("farmhouse")]
        assert [" ".join(t.split()) for t in own] == [" ".join(said.split())]
        blue = [t for t in pic.texts if t in ('1/4"', '5/16"', '7/16"')]
        assert sorted(blue) == sorted(more)
        assert painted.problems(r, painted.sheet(r, tmp_path)) == []


def reveals(pic):
    """{'left': the item, ...}: the reveal's numbers on the photo, by the side of the sink they stand at."""
    at = {id(it.tag[1]): it for it in pic.tagged("reveal")}
    return {name: at[id(sd)] for p in pic.drawings[0][1].plan.pieces for f in p.farm for name, sd, _ in tc.farm_sides(f) if id(sd) in at}


def shown(pic):
    return {name: painted.said(it) for name, it in reveals(pic).items()}


@pytest.mark.parametrize("island", [False, True])
@pytest.mark.parametrize("turned", [0, 1, 2, 3])
@pytest.mark.parametrize("reveal", [(0.25, 0.25, 0.25), UNEVEN])
def test_the_reveal_stands_where_it_is(tmp_path, reveal, turned, island):
    """Drawn like an overhang at each side: a tick from the green edge to the sink's black line, the number on the stone right past that line. The notch may
    open to the front, to the side or away from it, in a top or in an island. Where it opens to the side, and the sides differ, the stone behind it is too
    narrow for the back's number: that one stands on the tick's other side, in the notch."""
    res = tc.run(synthetic.farmhouse(str(tmp_path), reveal=reveal, turned=turned, island=island))
    pic = painted.email(res, tmp_path / "e", files=False)[1][0]
    (top,), pt = res["pieces"], pic.drawings[0][1].plan.pt
    sides = {name: (sd, r) for name, sd, r in tc.farm_sides(top.farm[0])}
    (a, _), (b, _), (c, _) = sides.values()
    notch, ends = Polygon([a.p0, a.p1, b.p0, b.p1, c.p0, c.p1]).buffer(0), [n for n in sides if n != "back"]
    assert painted.problems(res, pic) == [] and set(shown(pic)) >= set(sides if reveal is UNEVEN else ends)
    for name, it in reveals(pic).items():
        (sd, (_, most)), s, box = sides[name], it.spot(), painted.shape(it)
        edge, black = (Point(q) for q in s.wire)
        assert painted.said(it) == tc.inch(most) and s.how == "tick"
        assert sd.line.distance(edge) < 1e-6 and top.poly.contains(black) and edge.distance(black) >= most - 1e-6
        over = name == "back" and turned % 2 and reveal is UNEVEN
        assert (notch if over else top.poly).contains(box) and box.distance(edge if over else black) < 12 * pt
    both = [reveals(pic)[n] for n in ends]
    assert len({(it.sizes.get(it.spot().form, it.fs), it.spot().form in it.plain) for it in both}) == 1                       # both ends alike
    (words,) = pic.tagged("farm")
    assert notch.contains(painted.shape(words))                                                                              # they stay in the notch


@pytest.mark.parametrize("reveal, said", [
    ((0.0625,) * 3, dict(left='1/16"', back='1/16"', right='1/16"')), ((1.0,) * 3, dict(left='1"', back='1"', right='1"')),
    ((0.25, None, 0.25), dict(left='1/4"', right='1/4"')), ((None, 0.25, 0.375), dict(back='1/4"', right='3/8"')), ((0.25, None, None), dict(left='1/4"')),
    (None, {})])
def test_a_side_with_no_line_has_no_number(tmp_path, reveal, said):
    """What is not drawn is not measured, and not made up from the other sides."""
    res = tc.run(synthetic.farmhouse(str(tmp_path), reveal=reveal))
    pic = painted.email(res, tmp_path / "e", files=False)[1][0]
    assert shown(pic) == said and painted.problems(res, pic) == []


def test_a_strip_behind_the_sink_too_narrow_for_the_number(tmp_path):
    """3 1/2" of stone behind the notch. With one reveal all round the number at the back goes, the words and both sides have it; where they differ it stays."""
    even, uneven = (tc.run(synthetic.farmhouse(str(tmp_path), deep=22.0, long=170.0, reveal=r, name=f"demo - kitchen strip {n}"))
                    for n, r in enumerate(((0.25, 0.25, 0.25), UNEVEN)))
    pics = [painted.email(r, tmp_path / f"e{n}", files=False)[1][0] for n, r in enumerate((even, uneven))]
    assert [shown(p) for p in pics] == [dict(left='1/4"', right='1/4"'), dict(left='1/4"', back='5/16"', right='7/16"')]
    assert [painted.problems(r, p) for r, p in zip((even, uneven), pics)] == [[], []]


def test_with_little_room_the_number_is_smaller_then_without_its_pill(tmp_path):
    """The longer the run, the smaller the notch on the photo: the numbers keep clear of the radius notes in its corners all the same."""
    seen = []
    for long in (90.0, 170.0, 230.0):
        res = tc.run(synthetic.farmhouse(str(tmp_path), deep=22.0, long=long, name=f"demo - kitchen run {long:.0f}"))
        pic = painted.email(res, tmp_path / f"e{long:.0f}", files=False)[1][0]
        assert painted.problems(res, pic) == []
        size = {pic.drawings[0][1].plan.sty[k]: k for k in ("small", "num")}
        ends = {(size[it.sizes.get(it.spot().form, it.fs)], "plain" if it.spot().form in it.plain else "pill") for it in reveals(pic).values()}
        seen += ends if len(ends) == 1 else [ends]
    assert seen == [("num", "pill"), ("small", "pill"), ("small", "plain")]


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
