"""Mitered edges (R10) and the center of a sink (R3c), Task 80. The shop, 2026-12-24: "purple line is mitered edge. So it is always 2 sides and
they connect to each other during the install - cut under 45 degree"; and of a line drawn through a sink's cabinet: "that line will be center of
the sink and it is clearly shifted as you can see ... it is not center of the cabinet itselft. This must a warning but not critical".
Since Task 86 a waterfall's three heights and the room a miter needs before the cabinet. Made-up drawings only."""
import itertools
import json
import math
import os
import sys

import ezdxf
import pytest
from shapely.geometry import Point

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "checker"))
sys.path.insert(0, HERE)

import marks  # noqa: E402
import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc_synthetic import rect  # noqa: E402

MISSING = "its other side is not in this drawing: where is it?"


def rows(res):
    return {c["row"]: c["value"] for c in tc.to_dict(res)["checklist"]}


def names(res):
    return [p.shown for p in res["pieces"]]


def asked(res, rule=None):
    """What the email says of a drawing: [(severity, rule, words)], in the check's order."""
    return [(f.severity, f.rule, f.email["note"].replace("**", "")) for f in res["findings"]
            if f.severity in ("CRITICAL", "WARNING", "CHECK") and rule in (None, f.rule)]


def folder(tmp_path, name):
    os.makedirs(str(tmp_path / name), exist_ok=True)
    return str(tmp_path / name)


# ---------------------------------------------------------------------------- aprons and waterfalls
def test_an_island_and_its_four_aprons_are_eight_joints(tmp_path):
    """No splash, no top, no overhang that is missing, no backsplash: "The latest case ... it is island with miters"."""
    res = tc.run(synthetic.mitered_island(str(tmp_path)))
    assert names(res) == ["top"] + ["miter"] * 4
    assert [p.label for p in res["pieces"]] == ['96" top'] + ['96" x 2 15/16" miter', '42" x 2 15/16" miter'] * 2
    assert [j["how"] for j in res["joints"]] == ["facing"] * 4 + ["corner"] * 4 and all(tc.joint_fits(j) for j in res["joints"])
    assert asked(res) == [] and rows(res) == {"Corners": "radius where needed",
                                              "Mitered edges": 'island and 4 miters 2 15/16": both sides of all 8 joints match, 45°'}
    assert [p["kind"] for p in tc.facts(res)["pieces"]] == ["top"] + ["apron"] * 4
    assert not [f for f in res["findings"] if f.rule == "LEGEND"]                                # purple is a colour the check knows


def test_an_apron_with_a_deeper_part_is_as_tall_as_at_its_ends(tmp_path):
    """The stone in front of a sink goes further down. The deeper part's four corners are between green edges: they need a radius; those at a
    purple edge need none."""
    res = tc.run(synthetic.mitered_island(str(tmp_path), deep=(30.0, 60.0, 11.0)))
    (deep,) = [p for p in res["pieces"] if len(p.sides) > 4]
    assert (deep.label, deep.hangs, deep.drop) == ('96" x 2 15/16" miter', "apron", pytest.approx(2.9375))
    assert rows(res)["Mitered edges"] == 'island and 4 miters 2 15/16": both sides of all 8 joints match, 45°' and "Splashes" not in rows(res)
    assert [(s, r) for s, r, _ in asked(res)] == [("WARNING", "R6")] * 4
    corners = [(c["verdict"], c["colors"]) for c in res["corners"] if c["piece"] is deep]
    assert sorted(v for v, _ in corners) == ["flag"] * 4 + ["mitered"] * 4
    assert all(("magenta" in colors) == (v == "mitered") for v, colors in corners)


def test_two_waterfalls_are_no_tops(tmp_path):
    """The end of the cabinet drawn in one is no sink's cabinet, its red edge is no wall at the back or the front but the floor."""
    res = tc.run(synthetic.waterfalls(str(tmp_path)))
    assert names(res) == ["top", "waterfall", "waterfall"] and [p.label for p in res["pieces"]] == ['90" top'] + ['40" x 36" waterfall'] * 2
    assert rows(res) == {"Island overhang": '1 1/2", 12"', "Corners": "radius where needed",
                         "Waterfall": "; ".join(f'{one} one: top 36", middle 36 1/16", bottom 36"' for one in ("left", "right")),
                         "Mitered edges": "island and 2 waterfalls: both sides of both joints match, 45°"}
    assert not tc.sink_cabinets(res["survey"]) and not res["centers"]
    assert asked(res) == [] and not [f for f in res["findings"] if f.rule in ("R2", "R4")]      # the stone stands on the floor: no gap there (Task 83)


def leg(side, floor, at=(0.0, 0.0), colors=None):
    """A waterfall beside a top, on its left, its right, below or above it: its mitered edge starts `at`, `floor` is its line on the floor, [(how far along,
    how tall)], along from the left or from the top. colors: the two sides', the left or top one first (green)."""
    (x, y), wide, (c0, c1) = at, floor[-1][0], colors or "gg"
    put = dict(below=lambda s, h: (x + s, y - h), above=lambda s, h: (x + s, y + h), left=lambda s, h: (x - h, y - s), right=lambda s, h: (x + h, y - s))[side]
    pts, colors = [put(0, 0), *(put(s, h) for s, h in floor), put(wide, 0)], c0 + "r" * (len(floor) - 1) + c1 + "m"
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:                      # counter-clockwise, as shaped() wants it
        pts, colors = pts[::-1], colors[:-1][::-1] + colors[-1]
    return dict(pts=pts, colors=colors)


def beside(*sides, size=(90.0, 40.0)):
    """An island on its cabinet, and where the waterfall of each of these sides starts: 8" off the edge it is mitered to."""
    (L, D), e = size, 8.0
    colors, cabinet = "".join("m" if side in sides else "g" for side in ("below", "right", "above", "left")), rect(1.5, 1.5, L - 3, D - 3)
    top = dict(pts=rect(0, 0, L, D), colors=colors, lines=list(zip(cabinet, cabinet[1:] + cabinet[:1])))
    return top, dict(below=(0, -e), above=(0, D + e), left=(-e, D), right=(L + e, D))


LEAN = (36.625, 36.5625, 36.5)
FLOORS = [([(0, 36), (40, 36)], (36, 36, 36)), ([(0, 36.625), (40, 36.5)], LEAN), ([(0, 36.5), (40, 36.625)], LEAN[::-1]),       # level, leaning either way
          ([(0, 36), (20, 36.5), (40, 36)], (36, 36.5, 36)), ([(0, 36.625), (15, 36.578125), (40, 36.5)], LEAN),                 # bent; one line in two pieces
          ([(0, 36), (12, 36), (12, 35.5), (40, 35.5)], (36, 35.5, 35.5))]                                                       # a step in the floor


@pytest.mark.parametrize("side", ["below", "above", "left", "right"])
@pytest.mark.parametrize("floor, tall", FLOORS)
def test_a_waterfalls_three_heights(tmp_path, side, floor, tall):
    """The shop, 2026-12-26: "i would like agent to reflect left and right side of the waterfall in inches as well as middle height", "So 3 heighs (2 from
    corners and one from the middle)", "heights must very left and very right side"; and of its floor line, which was asked about when it was perfectly
    straight: "Let`s remove it and dont question it". Hung at a side of the drawing it reads from the top down."""
    top, at = beside(side, size=(40.0, 40.0))
    res = tc.run(synthetic.shaped(str(tmp_path), [top, leg(side, floor, at[side])]))
    three = ("left", "middle", "right") if side in ("below", "above") else ("top", "middle", "bottom")
    (w,), said = res["waterfalls"], ", ".join(f"{n} {tc.inch(v)}" for n, v in zip(three, tall))
    assert sorted(names(res)) == ["top", "waterfall"] and w["names"] == three and w["values"] == pytest.approx(tall)
    assert rows(res)["Waterfall"] == said and asked(res, "R10") == asked(res, "R2") == asked(res, "R4") == []
    assert [(f.severity, f.title) for f in res["findings"] if "its height" in f.title] == [("INFO", f"waterfall, its height: {said}")]
    for pic in painted.email(res, tmp_path / "e", files=False)[1] + [painted.sheet(res, tmp_path, files=False)]:
        assert painted.problems(res, pic) == []
        its, body, plan = {it.tag[1][-1]: it for it in pic.tagged("fall")}, w["piece"].poly, pic.drawings[0][1].plan
        assert [painted.said(its[k]) for k in "012"] == [tc.inch(v) for v in tall]
        lines = [plan.lines[f"fall0.{k}"] for k in range(3)]
        assert [ln.length for ln in lines] == pytest.approx(tall)                                              # each arrow is as long as its number says
        assert [body.buffer(1e-6).contains(ln) for ln in lines] == [False, True, False]                        # the outer two right outside its sides
        assert max(ln.distance(body) for ln in lines) < 14 * plan.pt and painted.shape(its["1"]).intersects(lines[1])


OLD = ("too straight", "perfectly straight", "off straight", "not straight", "template the floor", "perfectly even", "floor line")          # Tasks 83 to 85


def test_the_floor_line_is_never_asked_about(tmp_path):
    """However straight it is: no "too straight", no installation gap, no wall that is not straight; not in the email, not in the post, not in the report."""
    for n, floor in enumerate((None, 0.0, 0.015, 1 / 16, 0.75)):                 # one line, two in one direction, a hair off, as templated, much
        res = tc.run(synthetic.waterfalls(str(tmp_path), floor=floor, name=f"demo - kitchen floor {n}"))
        said = json.dumps({k: v for k, v in tc.to_dict(res).items() if k != "facts"}, ensure_ascii=False)
        assert not [words for words in OLD if words in said] and asked(res) == [] and not [g for g in res["gaps"] if g["side"].name == tc.FLOOR]
        pics = painted.email(res, tmp_path / f"e{n}", files=False)[1]
        assert len(pics) == 1 and not pics[0].pins and not pics[0].drawings[0][1].plan.dashes and "straight" not in " ".join(pics[0].texts)
        assert not [r for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["mark"] != "ok" or r["row"] == "Floor"]
    assert "Floor" not in tc.EMAIL_ROWS and "Floor" not in painted.email_rows.ROWS


@pytest.mark.parametrize("sides, said", [
    (("above", "below"), 'top: left 36", middle 36", right 36"; bottom: left 36 5/8", middle 36 9/16", right 36 1/2"'),
    (("left", "right"), 'left one: top 36", middle 36", bottom 36"; right one: top 36 5/8", middle 36 9/16", bottom 36 1/2"')])
def test_two_waterfalls_are_told_apart(tmp_path, sides, said):
    top, at = beside(*sides, size=(40.0, 40.0))
    pieces = [top] + [leg(side, floor, at[side]) for side, (floor, _) in zip(sides, FLOORS)]
    res = tc.run(synthetic.shaped(str(tmp_path), pieces))
    assert rows(res)["Waterfall"] == said and asked(res) == []
    pic = painted.email(res, tmp_path / "e", files=False)[1][0]
    assert painted.problems(res, pic) == [] and len(pic.tagged("fall")) == 6


def test_three_waterfalls_are_told_apart(tmp_path):
    """In a row in a drawing of their own: the left one, the middle one, the right one; of four each has its number from left to right."""
    floors = [[(0, 34 + n / 4), (30, 34 + n / 4)] for n in range(4)]
    for many, ones in ((3, ("left one", "middle one", "right one")), (4, ("1", "2", "3", "4"))):
        pieces = [leg("below", floors[n], (n * 50.0, 0.0)) for n in range(many)]
        res = tc.run(synthetic.shaped(str(tmp_path), pieces, name=f"demo - wf {many}"))
        tall = [tc.inch(34 + n / 4) for n in range(many)]
        assert names(res) == ["waterfall"] * many
        assert rows(res)["Waterfall"] == "; ".join(f"{one}: left {t}, middle {t}, right {t}" for one, t in zip(ones, tall))


def test_a_waterfall_with_an_apron_beside_it_has_only_its_own_heights(tmp_path):
    """What hangs down 10" at the most is a miter of the top: it has its height in its name and no arrows."""
    top, at = beside("below", "above", size=(40.0, 40.0))
    res = tc.run(synthetic.shaped(str(tmp_path), [top, leg("below", [(0, 36), (40, 36)], at["below"]), leg("above", [(0, 4), (40, 4)], at["above"])]))
    assert names(res) == ["top", "waterfall", "miter"] and [w["piece"].hangs for w in res["waterfalls"]] == ["waterfall"]
    assert rows(res)["Waterfall"] == 'left 36", middle 36", right 36"'


def test_all_of_the_floors_edge_is_one_line_and_a_narrow_waterfall_is_one_too(tmp_path):
    """A step in the floor belongs to it: no gap is asked for there."""
    step = [(0, 0), (40, 0), (40, 36), (20, 36), (20, 35.75), (0, 35.75)]
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=step, colors="mgrrrg")], name="demo - wf left"))
    assert names(res) == ["waterfall"] and [t for _, _, t in asked(res)] == [f'40" · {MISSING}']      # nor is a gap asked for at the step
    assert [sd.name for sd in res["pieces"][0].sides if sd.color == "red"] == [tc.FLOOR] * 3
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=rect(0, 0, 5, 36), colors="mgrg")], name="demo - wf right"))
    assert [t for _, _, t in asked(res)] == [f'5" · {MISSING}']


# ---------------------------------------------------------------------------- the miter's room: how far the cabinet stays behind a mitered edge (Task 86)
ROOM = 'at least 1 1/4" needed for the miter'


def tight(res):
    """[(level, the row's words, what it asks)] of the cabinets that are in the way of a miter."""
    return [(f.severity, f.email["note"], f.email["asks"]) for f in res["findings"] if "in the way of the miter" in f.title]


def front_miter(folder, lines=(), blue=()):
    """A 60" top whose front is mitered to a 3" strip, with these lines in it, black and blue."""
    pieces = [dict(pts=rect(0, 0, 60, 25.5), colors="mgrg", lines=list(lines)), dict(pts=rect(0, -11, 60, 3), colors="ggmg")]
    path = synthetic.shaped(str(folder), pieces)
    if blue:
        d = ezdxf.readfile(path)
        for a, b in blue:
            d.modelspace().add_line(a, b, dxfattribs=synthetic.B)
        d.saveas(path)
    return tc.run(path)


@pytest.mark.parametrize("cabinet, said", [
    ((1.1875,) * 2, '1 3/16"'), ((1.21,) * 2, '1 3/16"'), ((1.22,) * 2, None), ((1.25,) * 2, None), ((1.5,) * 2, None),              # as shown, to 1/16"
    ((1.1875, 1.75), '1 3/16"'), ((1.75, 1.1875), '1 3/16"'), ((1.0, 4.0), '1"'), ((6.0,) * 2, None), ((0.0625,) * 2, '1/16"')])
def test_the_cabinet_stays_an_inch_and_a_quarter_behind_a_mitered_edge(tmp_path, cabinet, said):
    """The shop, 2026-12-26: "it has to be not less than 1 1/4" along the whole miter edge", "because it would mean that miter wont be able to be attached
    because cabinet will be impeding". A cabinet that leans against the edge counts by its nearest place."""
    res = tc.run(synthetic.mitered_island(str(tmp_path), cabinet=(*cabinet, 1.5)))
    assert tight(res) == ([("WARNING", f"the cabinet is **{said}** behind it, {ROOM}", "miter room")] if said else [])
    pics = painted.email(res, tmp_path / "e", focus=markup.pick_focus([res]).get(0, ()), files=False)[1]
    (pic,), plan = pics, pics[0].drawings[0][1].plan                            # a warning has no zoomed photo
    assert painted.problems(res, pic) == [] and len(pic.pins) == bool(said) and pic.texts.count("cabinet too close for the miter") == bool(said)
    if said:
        (it,), near = [it for it in pic.items if not it.radius and painted.said(it) == said], 1.5 if cabinet[0] <= cabinet[1] else 94.5
        (x, _), _ = it.spot().wire                                               # its tick where the cabinet is nearest, but for the last 5% of the edge
        assert it.color == marks.OFF and it.pill and abs(x - near) < 0.05 * 96 and painted.shape(it).distance(Point(x, cabinet[near > 48])) < 20 * plan.pt


def test_an_island_with_a_miter_on_each_side_has_a_row_for_each(tmp_path):
    """The seating side has its cabinet 12" back: nothing there."""
    res = tc.run(synthetic.mitered_island(str(tmp_path), cabinet=(1.0, 1.0, 1.125)))
    assert [note for _, note, _ in tight(res)] == [f"the cabinet is **{size}** behind it, {ROOM}" for size in ('1"', '1 1/8"', '1 1/8"')]
    assert [r["note"] for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] == "Mitered edges"] == [
        f"{where}: the cabinet is **{size}** behind it, {ROOM}" for where, size in (("Front", '1"'), ("Right end", '1 1/8"'), ("Left end", '1 1/8"'))]


@pytest.mark.parametrize("lines, room", [
    ([], None), ([((0, 7), (60, 7))], None), ([((0, 6), (60, 6))], 6.0),                                    # none; one 7" and one 6" behind the edge
    ([((20, 1), (23, 1)), ((0, 1.5), (60, 1.5))], 1.0), ([((20, 1), (20.2, 1)), ((0, 1.5), (60, 1.5))], 1.5),            # a short one counts, a bit does not
    ([((20, 0.5), (20, 3)), ((0, 1.5), (60, 1.5))], 1.5),                                                                # the end of a cabinet, square to it
    ([((20, 1), (30, 2.7)), ((0, 1.5), (60, 1.5))], 1.0), ([((20, 1), (30, 2.8)), ((0, 1.5), (60, 1.5))], 1.5),          # leaning 9.6 and 10.2 degrees
    ([((0, -0.5), (60, 2.5))], 0.0), ([((-20, 1), (-1, 1)), ((0, 1.5), (60, 1.5))], 1.5)])                               # across the edge; past its end
def test_the_cabinet_line_that_counts(tmp_path, lines, room):
    """The nearest one that runs beside the edge: up to 10 degrees off it and up to 6" behind it. With none nothing is new."""
    res = front_miter(tmp_path, lines)
    assert [round(r["room"], 3) for r in res["miter_rooms"]] == ([room] if room is not None else [])
    assert [note.split("**")[1] for _, note, _ in tight(res)] == ([tc.inch(room)] if room is not None and room < 1.25 else [])


def test_a_cabinet_drawn_blue_counts_where_there_is_no_black_line(tmp_path):
    """As for an overhang (R1)."""
    blue = [((0, 1), (60, 1))]
    assert [round(r["room"], 3) for r in front_miter(folder(tmp_path, "a"), blue=blue)["miter_rooms"]] == [1.0]
    assert [round(r["room"], 3) for r in front_miter(folder(tmp_path, "b"), [((0, 1.5), (60, 1.5))], blue)["miter_rooms"]] == [1.5]


def test_only_the_top_has_room_to_keep(tmp_path):
    """The purple edges of what hangs from it are the same miters: no cabinet is behind them. A green front keeps its own rule (R1)."""
    res = tc.run(synthetic.waterfalls(str(tmp_path)))
    assert res["miter_rooms"] == [] and tight(res) == []
    res = tc.run(synthetic.mitered_island(str(tmp_path), cabinet=(1.5, 1.5, 1.5)))
    assert {r["piece"].kind for r in res["miter_rooms"]} == {"top"} and len(res["miter_rooms"]) == 3


@pytest.mark.parametrize("high, kind", [(4.0, "miter"), (10.0, "miter"), (10.25, "waterfall")])
def test_a_bench_with_two_aprons_and_how_far_down_an_apron_goes(tmp_path, high, kind):
    res = tc.run(synthetic.bench(str(tmp_path), high=high))
    assert names(res) == ["top", kind, kind] and "Splashes" not in rows(res)
    assert rows(res)["Mitered edges"] == f"top and 2 {kind}s{' 4' + chr(34) if high == 4.0 else ''}: both sides of all 3 joints match, 45°"


@pytest.mark.parametrize("area, blue, kind", [("kitchen", False, "waterfall"), ("kitchen", True, "waterfall"), ("kitchen", "box", "top"),
                                              ("wf left", "box", "waterfall"), ("island leg", "box", "waterfall"), ("waterfall", "box", "waterfall")])
def test_a_waterfall_alone_in_its_drawing_is_told_by_its_size_or_the_drawings_name(tmp_path, area, blue, kind):
    """As tall as a table to a bar, red at the floor, with nothing of a top drawn in it: a waterfall. With a closed blue box in it, as of a
    sink's cabinet, the drawing's name tells. Its other side is asked for all the same."""
    res = tc.run(synthetic.waterfalls(str(tmp_path), legs=("left",), top=False, behind=blue, name=f"demo - {area}"))
    assert names(res) == [kind] and ("WARNING", "R10", f'40" · {MISSING}') in asked(res)


def test_two_waterfalls_alone_are_never_joined_to_each_other(tmp_path):
    """Two of one size: both hang from the same top, wherever that is."""
    res = tc.run(synthetic.waterfalls(str(tmp_path), top=False, name="demo - kitchen"))
    assert names(res) == ["waterfall"] * 2 and asked(res, "R10") == [("WARNING", "R10", f'40" · {MISSING}')] * 2


def test_splashes_mitered_at_a_corner_stay_splashes(tmp_path):
    """Two 4" splashes that meet at 45° in the corner of the walls: a joint, and neither hangs from anything."""
    pieces = [dict(pts=rect(0, 0, 60, 25.5), colors="gggg", lines=[((1, 1.5), (59, 1.5))]),
              dict(pts=rect(0, 34, 60, 4), colors="gmgg"), dict(pts=rect(68, 34, 25, 4), colors="gggm")]
    res = tc.run(synthetic.shaped(str(tmp_path), pieces))
    assert names(res) == ["top", "splash", "splash"] and rows(res)["Splashes"] == '2 × 4"'
    assert rows(res)["Mitered edges"] == "2 splashes: both sides of the joint match, 45°" and asked(res, "R10") == []


def test_a_fireplaces_pieces_keep_their_names(tmp_path):
    """The hearth's front apron is a part of the hearth (its profile says so): R10 matches its joint and names nothing there."""
    pieces = [dict(pts=rect(0, 0, 60, 16), colors="mgrg"), dict(pts=rect(0, -12, 60, 4), colors="ggmg")]
    res = tc.run(synthetic.shaped(str(tmp_path), pieces, name="demo - fireplace hearth"))
    assert not [p for p in res["pieces"] if p.hangs] and [j["how"] for j in res["joints"]] == ["facing"] and asked(res, "R10") == []


@pytest.mark.parametrize("make, more", [(synthetic.mitered_island, {}), (synthetic.mitered_island, dict(deep=(30.0, 60.0, 11.0), longer=2.0)),
                                        (synthetic.apron_missing, {}), (synthetic.bench, {}), (synthetic.waterfalls, {})])
def test_no_text_calls_a_miter_an_apron(tmp_path, make, more):
    """Task 81 (the shop, 2026-12-24: "dont call it apron. Just Miter"): the report, every finding and row, the names of the pieces and what the AI
    gets. The facts keep their kinds: the CNC check's history of what has been cut goes by them."""
    res = tc.run(make(str(tmp_path), **more))
    tc_facts, data = tc.facts(res), tc.to_dict(res)
    hung = [p for p in res["pieces"] if p.hangs == "apron"]
    assert painted.not_our_words(data["report"]) == [] == painted.not_our_words(json.dumps({k: v for k, v in data.items() if k != "facts"}, ensure_ascii=False))
    assert [p["kind"] for p in data["pieces"]] == names(res) and names(res).count("miter") == len(hung) == sum(p["kind"] == "apron" for p in tc_facts["pieces"])
    assert not painted.not_our_words(" ".join(p["label"] for p in tc_facts["pieces"]))


def test_a_line_drawn_past_the_corner_of_a_miter_names_it_so(tmp_path):
    """R0: the templater's bottom line runs 1/16" past the side edge."""
    res = tc.run(synthetic.mitered_island(str(tmp_path)))
    strip = next(p for p in res["pieces"] if p.hangs)
    low = max((sd for sd in strip.sides if sd.color == "green"), key=lambda sd: sd.length)
    note = tc.tee_note(dict(tees=[dict(handle=low.segs[0].handle, drawn=low.length + 1 / 16, beyond=1 / 16, at=low.p1)]), res["pieces"])
    assert f"the miter is read between its edges, {tc.inch(low.length)}." in note.title


# ---------------------------------------------------------------------------- one side missing, two sides that differ
@pytest.mark.parametrize("out, size", [("back", '96"'), ("left", '42"')])
def test_an_apron_that_is_missing_is_asked_for_once(tmp_path, out, size):
    """The ends of the two aprons beside it have no other side either: one question, at the island's edge."""
    res = tc.run(synthetic.mitered_island(str(tmp_path), leave_out=(out,)))
    assert asked(res) == [("WARNING", "R10", f"{size} · {MISSING}")]
    (f,) = [f for f in res["findings"] if f.rule == "R10" and f.severity == "WARNING"]
    edge = next(sd for sd in res["pieces"][0].sides if sd.name == ("back" if out == "back" else "left end"))
    assert f.at == edge.middle and f.email["edge"] == edge.name
    assert "Mitered edges" not in rows(res)
    (info,) = [f for f in res["findings"] if f.rule == "R10" and f.severity == "INFO"]
    assert info.title == "mitered edges (drawn purple): 3 with no other side here"


def test_a_waterfall_that_is_missing_is_a_warning(tmp_path):
    res = tc.run(synthetic.waterfalls(str(tmp_path), legs=("left",)))
    assert asked(res, "R10") == [("WARNING", "R10", f'40" · {MISSING}')]


@pytest.mark.parametrize("longer, words", [(0.0, None), (1 / 16, None), (1 / 8, '96 1/8" and 96": the two sides must be the same'),
                                           (0.5, '96 1/2" and 96": the two sides must be the same')])
def test_the_two_sides_are_as_long_as_each_other(tmp_path, longer, words):
    res = tc.run(synthetic.mitered_island(str(tmp_path), longer=longer))
    assert asked(res) == ([("WARNING", "R10", words)] if words else []) and ("Mitered edges" in rows(res)) == (words is None)


def test_two_pieces_along_one_long_edge_are_its_other_side_together(tmp_path):
    """A long front apron in two parts: 60" and 36" along the island's 96"."""
    aprons = [dict(pts=rect(0, -11, 60, 3), colors="ggmg"), dict(pts=rect(60.5, -11, 36, 3), colors="ggmg")]
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=rect(0, 0, 96, 42), colors="mggg", lines=[((0, 1.5), (96, 1.5))])] + aprons))
    assert names(res) == ["top", "miter", "miter"] and asked(res, "R10") == []
    assert rows(res)["Mitered edges"] == 'island and 2 miters 3": both sides of both joints match, 45°'
    aprons[1]["pts"] = rect(60.5, -11, 34, 3)
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=rect(0, 0, 96, 42), colors="mggg", lines=[((0, 1.5), (96, 1.5))])] + aprons))
    assert asked(res, "R10") == [("WARNING", "R10", '96" and 94" (2 pieces): the two sides must be the same')]


# ---------------------------------------------------------------------------- the other drawings of the same email
def test_the_other_side_can_be_in_another_drawing_of_the_same_email(tmp_path):
    """"look in the other drawings of the same email first": an island and its two waterfalls in three files."""
    top = synthetic.waterfalls(folder(tmp_path, "a"), legs=(), name="demo - kitchen")
    legs = [synthetic.waterfalls(folder(tmp_path, side), legs=(side,), top=False, name=f"demo - wf {side}") for side in ("left", "right")]
    email = [top, *legs]
    assert len(asked(tc.run(top), "R10")) == 2 and all(len(asked(tc.run(leg), "R10")) == 1 for leg in legs)      # each alone
    got = {os.path.basename(p): tc.run(p, beside=[q for q in email if q != p]) for p in email}
    assert [asked(res, "R10") for res in got.values()] == [[], [], []]
    a, b, c = [rows(res)["Mitered edges"] for res in got.values()]
    assert a == 'island, and 2 waterfalls in "wf left" and "wf right": both sides of both joints match, 45°'
    assert b == c == '1 waterfall, and the island in "kitchen": both sides of the joint match, 45°'
    # one of them missing in the email: the island asks for it, the other leg does not
    assert len(asked(tc.run(top, beside=legs[:1]), "R10")) == 1 and asked(tc.run(legs[0], beside=[top]), "R10") == []


def test_the_same_pairs_whichever_drawing_asks(tmp_path):
    """Three islands' ends of 40", 40 1/8" and 40 1/4", and two legs of 40" and 40 1/8", all in drawings of their own: the nearest in length
    first, and the same answer from each side."""
    from itertools import count
    n = count()

    def one(deep, leg):
        pts, colors = (rect(0, 0, 36, deep), "gmgr") if leg else (rect(0, 0, 90, deep), "ggrm")
        return synthetic.shaped(folder(tmp_path, str(next(n))), [dict(pts=pts, colors=colors, lines=[] if leg else [((0, 1.5), (90, 1.5))])],
                                name=f"demo - {'leg' if leg else 'kitchen'} {deep}")
    email = [one(40.0, False), one(40.125, False), one(40.25, False), one(40.0, True), one(40.125, True)]
    alone = [any(MISSING in words for *_, words in asked(tc.run(p, beside=[q for q in order if q != p]), "R10")) for order in ([*email], email[::-1])
             for p in email]
    assert alone == [False, False, True, False, False] * 2


def test_a_drawing_beside_it_that_cannot_be_read_changes_nothing(tmp_path):
    top = synthetic.waterfalls(str(tmp_path), legs=("left",))
    broken = tmp_path / "demo - bath_Exploded View.dxf"
    broken.write_text("no drawing at all")
    assert asked(tc.run(top, beside=[str(broken), str(tmp_path / "not there.dxf")])) == asked(tc.run(top))


def test_the_command_takes_the_drawings_beside_it(tmp_path):
    import json
    import subprocess
    top = synthetic.waterfalls(folder(tmp_path, "a"), legs=("right",), name="demo - kitchen")
    leg = synthetic.waterfalls(folder(tmp_path, "b"), legs=("left",), top=False, name="demo - wf left")
    out = [json.loads(subprocess.run([sys.executable, "-I", tc.__file__, top, *more, "--json"], capture_output=True, text=True, encoding="utf-8").stdout)
           for more in ([], ["--beside", leg, "--beside", top])]
    said = [[f["rule"] for f in (o[0] if isinstance(o, list) else o)["findings"] if f["severity"] == "WARNING"] for o in out]
    assert said == [["R10"], []]


# ---------------------------------------------------------------------------- the center of a sink
@pytest.mark.parametrize("off, words", [(0.0, None), (0.25, None), (-0.25, None), (0.3125, '5/16" right'), (-0.3125, '5/16" left'), (-1.25, '1 1/4" left'),
                                        (6.0, '6" right')])
@pytest.mark.parametrize("how", [dict(), dict(cut=15.0, line=False), dict(cut=15.0), dict(cut=15.0, line=0.0), dict(turned=True)],
                         ids=["line", "cut-out", "both", "cut-out, line in the middle", "turned"])
def test_a_sink_off_the_middle_of_its_cabinet_is_a_warning(tmp_path, off, words, how):
    """The cut-out's center, else that of the black line through the box, against the middle between the two side panels: to 1/4" nothing. Left and
    right as seen from the front, however the drawing lies. Never a CRITICAL."""
    res = tc.run(synthetic.sink_center(str(tmp_path), off=off, **how))
    said = [w for _, _, w in asked(res, "R3") if w.startswith("center")]
    assert said == ([f"center {words} of the middle of the sink cabinet: is that right?"] if words else [])
    (c,) = res["centers"]
    assert c["off"] == pytest.approx(off) and c["cut"] == ("cut" in how) and c["asked"] == bool(words)
    if words:
        (f,) = [f for f in res["findings"] if f.title.startswith("sink center")]
        assert f.severity == "WARNING" and f.at == pytest.approx(c["at"]) and f.email["row"] == "Sink"


def test_no_line_and_no_cut_out_is_no_center(tmp_path):
    res = tc.run(synthetic.sink_center(str(tmp_path), off=2.0, line=False))
    assert res["centers"] == [] and not [w for _, _, w in asked(res) if "center" in w]


def test_the_middle_of_the_whole_cabinet_is_said_with_it(tmp_path):
    """The line stands in the middle of the vanity's cabinet, whose sink part is not in its middle."""
    note = "center **1 1/4\"** right of the middle of the sink cabinet (it is the middle of the whole cabinet): is that right?"
    for near, whole in ((0.0, True), (0.125, True), (0.1875, False)):
        res = tc.run(synthetic.sink_center(str(tmp_path), off=1.25, box=(13.75, 30.0), cabinet=(1.0, 59.0 + 2 * near)))
        (f,) = [f for f in res["findings"] if f.title.startswith("sink center")]
        assert (f.email["note"] == note) == whole and ("the whole cabinet" in " ".join(f.lines)) == whole


def test_two_sinks_in_one_cabinet_are_not_judged(tmp_path):
    """The middle of a cabinet for two sinks is the center of neither: two cut-outs, or two lines."""
    top = dict(pts=rect(0, 0, 90, 22), colors="grrr", boxes=[(22, 2.5, 46, 18)], lines=[((1, 1.5), (89, 1.5))])
    two = tc.run(synthetic.shaped(str(tmp_path), [dict(top, sinks=[(25, 5, 15, 12, 0.5), (50, 5, 15, 12, 0.5)])], name="demo - vanity"))
    lines = tc.run(synthetic.shaped(str(tmp_path), [dict(top, lines=top["lines"] + [((x, 1.5), (x, 19)) for x in (34, 56)])], name="demo - vanity"))
    assert two["centers"] == lines["centers"] == []
    assert [len(p.cabinet_lines) for p in lines["pieces"]] == [1]                                 # they are no cabinet lines of the top either


def test_the_line_through_the_sinks_cabinet_is_no_cabinet_line(tmp_path):
    """One was read as a seating overhang. The front overhang is what it is without the line."""
    with_line, without = (tc.run(synthetic.sink_center(str(tmp_path), off=-1.25, line=line)) for line in (True, False))
    assert [len(res["pieces"][0].cabinet_lines) for res in (with_line, without)] == [1, 1] and len(with_line["pieces"][0].centerlines) == 1
    assert rows(with_line)["Front overhang"] == rows(without)["Front overhang"] == '1 1/2"' and "Seating" not in rows(with_line)


def test_the_center_is_not_asked_twice(tmp_path):
    """In a vanity: past a panel's line the check says already how far to move the cut-out to the middle; where the sink only barely fits it is asked."""
    past = tc.run(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1, shift=3.5, name="demo - vanity past"))
    assert [w for _, _, w in asked(past, "R3") if "center" in w or "centre" in w] == [] and past["centers"][0]["moved"]
    tight = tc.run(synthetic.sink_fit(str(tmp_path), box=30, cut=27.25, lip=1, shift=0.3125, name="demo - vanity tight"))
    assert not tight["centers"][0]["moved"] and [w for _, _, w in asked(tight, "R3") if w.startswith('center 5/16" right')]


@pytest.mark.parametrize("shift, words", [(3.5, '3 1/2" right'), (-0.3125, '5/16" left'), (0.25, None)])
def test_the_center_is_said_beside_the_alarm_on_the_panels(tmp_path, shift, words):
    """The shop, 2026-12-26, of a kitchen's sink too close to a panel: "more info about off center wont hurt"."""
    res = tc.run(synthetic.sink_fit(str(tmp_path), box=30 if abs(shift) < 1 else 34, cut=26, lip=1, shift=shift))
    alarm, center = ([(s, w) for s, _, w in asked(res, "R3") if w.startswith(start)] for start in ("cut-out", "center"))
    assert [s for s, _ in alarm] == ["CRITICAL"] and not res["centers"][0]["moved"]
    assert center == ([("WARNING", f"center {words} of the middle of the sink cabinet: is that right?")] if words else [])


# ---------------------------------------------------------------------------- on the pictures
def test_the_photo_shows_how_far_the_sink_is_off_the_middle(tmp_path):
    """"On the big photo: [his] line in orange, the cabinet's middle dashed beside it, "1 1/4" off center", and the number at [his] line". It is a
    WARNING: no zoomed photo. Both thin, the cabinet's gray (the shop, 2026-12-26: "I can see 2 lines on the middle of the sink, and it is not
    possible to see anything as the right grey line is so thick")."""
    for k, how in enumerate((dict(off=-1.25), dict(off=1.0, cut=17.0, line=False), dict(off=-1.25, turned=True))):
        res = tc.run(synthetic.sink_center(str(tmp_path), **how))
        out, (pic, *more) = painted.email(res, tmp_path / str(k))
        assert len(out) == 1 and not more and painted.problems(res, pic) == []
        (c,), (pill,) = res["centers"], [it for it in pic.tagged("inside") if it.tag[1] == "center"]
        assert painted.said(pill) == f"{tc.inch(abs(how['off']))} off center" and pill.pill
        (ln,), (mid,) = ([x for x in pic.lines if (x.get_gid() or "").endswith(key)] for key in ("center0", "middle0"))
        assert (ln.get_color(), mid.get_color()) == (marks.SEV["WARNING"], marks.GREY)
        assert max(ln.get_linewidth(), mid.get_linewidth()) <= 0.6 * max(x.get_linewidth() for x in pic.lines if not x.get_gid())      # the stone's edges
        assert ln.get_linestyle() in ("-", "solid") and mid.get_linestyle() not in ("-", "solid")
        pin = next(it for f, it in ((f, pic.pins[label]) for label, f in painted_labels(res, pic)) if f.title.startswith("sink center"))
        a, b = c["pts"]
        spot = pin.spot()
        t = ((spot.x - a[0]) * (b[0] - a[0]) + (spot.y - a[1]) * (b[1] - a[1])) / math.dist(a, b) ** 2
        near = a[0] + (b[0] - a[0]) * min(1, max(0, t)), a[1] + (b[1] - a[1]) * min(1, max(0, t))
        assert math.dist((spot.x, spot.y), near) < pin.radius + 1e-6                              # the number stands on the line or touches it


def test_two_full_sinks_keep_their_other_numbers(tmp_path):
    """Two small sinks off the middle, full of marks: on the photo each one's distance to the front edge stands where it always does, the "off center"
    beside it; the full-size sheet has every number, the reveal and the lip with a thin line from the sink's own edge."""
    res = tc.run(synthetic.two_sinks_off_center(str(tmp_path)), "Customer's sink, lip 1 inch.")
    assert [c["off"] for c in res["centers"]] == pytest.approx([5 / 8, -3 / 4])
    _, (pic, *more) = painted.email(res, tmp_path / "e")
    assert not more and painted.problems(res, pic) == []
    said = [painted.said(it) for it in pic.tagged("inside")]
    assert said.count('4"') == 2 and {'5/8" off center', '3/4" off center'} <= set(said)
    sheet = painted.sheet(res, tmp_path)
    assert not sheet.left and painted.problems(res, sheet) == []
    assert [painted.said(it) for it in sheet.tagged("inside")].count('1/8" reveal · 1" lip') == 2


def painted_labels(res, pic):
    """(the label of each pin on a picture, its finding)."""
    found = dict(pic.drawings[0][1].plan.marked)
    return [(label, found[it.tag[1]]) for label, it in pic.pins.items()]


def test_what_hangs_from_a_top_has_its_name_and_the_joints_their_angle(tmp_path):
    """"2 15/16" miter" or "waterfall", never "splash"; "45°" where there is room, and purple in the key."""
    for make, words in ((synthetic.mitered_island, ['2 15/16" miter'] * 4 + ["island"]), (synthetic.waterfalls, ["island", "waterfall", "waterfall"]),
                        (synthetic.bench, ['4" miter'] * 2)):
        res = tc.run(make(str(tmp_path)))
        sheet, (_, (photo,)) = painted.sheet(res, tmp_path), painted.email(res, tmp_path / make.__name__)
        for pic in (sheet, photo):
            assert painted.problems(res, pic) == [], make.__name__
            texts = sorted(t for t in map(painted.said, pic.items) if "miter" in t or t in ("island", "waterfall") or "splash" in t)
            assert texts == sorted(words), (make.__name__, pic.name)
        assert "mitered edge" in sheet.key and ("45°" in map(painted.said, sheet.items) or make is synthetic.waterfalls)      # too small there


def test_every_mix_of_what_is_drawn_gives_a_report(tmp_path):
    """No drawing of a mitered island makes the check fail, whichever aprons are missing, and every purple edge is in one joint."""
    sides = ("front", "right", "back", "left")
    for k, out in enumerate(c for n in range(5) for c in itertools.combinations(sides, n)):
        res = tc.run(synthetic.mitered_island(folder(tmp_path, str(k)), leave_out=out))
        purple = [sd for p in res["pieces"] for sd in p.sides if sd.color == "magenta"]
        in_joints = [e.side for j in res["joints"] for e in (j["a"], j["b"]) if e is not None]
        assert len(in_joints) == len(purple) and all(any(sd is x for x in in_joints) for sd in purple), out
        assert len(asked(res, "R10")) == len(asked(res)) == len(out), out                      # one question for each that is missing
