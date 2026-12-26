"""What the templater's older drawings showed (Task 84): each rule on a made-up drawing, and its opposite beside it (tests/synthetic.py)."""
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import canvas  # noqa: E402
import email_rows  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc_synthetic import rect  # noqa: E402

LOUD = ("CRITICAL", "WARNING", "CHECK")


def said(res, *rules):
    """What the email asks or says is wrong, of these rules."""
    return [(f.severity, f.title) for f in res["findings"] if f.severity in LOUD and f.rule in rules]


def edges(res):
    """[(edge, role, verdict)] of every edge whose overhang is looked at."""
    return [(r["side"].name, r["role"], r["verdict"]) for r in res["rows"]]


def kinds(res):
    return [(p.label, p.kind) for p in res["pieces"]]


def rows(res, row):
    return [r["value"] for r in tc.checklist(res) if r["row"] == row]


def drawn(tmp_path, *pieces, **kw):
    return synthetic.shaped(str(tmp_path), [dict(p) for p in pieces], **kw)


# ---------------------------------------------------------------------------- edges and overhangs
@pytest.mark.parametrize("radius, edge", [(2.0, False), (3.0, False), (12.0, False), (13.0, True)])
def test_a_corners_radius_is_no_edge(tmp_path, radius, edge):
    """An arc of 1" to 12" that turns a corner lies between two edges and has no overhang of its own: a 2" and a 3" corner were "overhang not added"."""
    res = tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 60, 25.5), colors="ggrr", radius={1: radius}, lines=[((0, 1.5), (59, 1.5)), ((59, 1.5), (59, 25.5))])))
    assert len(res["rows"]) == (3 if edge else 2)
    assert edge or edges(res) == [("bottom edge", "front", "ok"), ("right edge", "side", "ok")] and said(res, "R1") == []


def test_an_end_is_told_by_the_whole_front_it_hangs_off(tmp_path):
    """The short leg of an L comes 15" forward, so the front beside its 25 1/2" end is shorter than the end; the front goes on behind the inside corner."""
    res = tc.run(synthetic.l_end(str(tmp_path)))
    assert edges(res)[0] == ("bottom edge", "side", "ok") and said(res, "R1") == []
    short = tc.run(synthetic.l_end(str(tmp_path), front=1.0, name="demo - kitchen l short"))         # its fronts are held to 1 1/2" all the same
    assert [t for _, t in said(short, "R1")] == [f'{e} edge overhang is 1", standard for a kitchen is 1 1/2"' for e in ("right", "bottom")]
    plain = tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 60, 25.5), colors="grrr", lines=[((0, 1.0), (60, 1.0))]), name="demo - kitchen plain"))
    assert said(plain, "R1") == [("CRITICAL", 'front overhang is 1", standard for a kitchen is 1 1/2"')]


@pytest.mark.parametrize("own, long, role", [("g", 15.0, "side"), ("y", 15.0, "front"), ("y", 30.0, "side")])
def test_a_yellow_edge_makes_no_run(tmp_path, own, long, role):
    """A range or a dishwasher stands at a yellow edge: what lies behind it is another front. Beside a yellow one longer than itself an edge that
    ends at the wall stays the end it was."""
    pts = [(0, 0), (25.5, 0), (25.5, long), (100, long), (100, long + 25.5), (0, long + 25.5)]
    lines = [((0, 1.5), (24, 1.5)), ((24, 1.5), (24, long + 1.5)), ((24, long + 1.5), (100, long + 1.5))]
    res = tc.run(drawn(tmp_path, dict(pts=pts, colors="g" + own + "grrr", lines=lines)))
    got = {r["side"].name: r["role"] for r in res["rows"] if abs(r["length"] - 25.5) < 0.1 and r["side"].middle[1] < 1}
    assert list(got.values()) == ["front" if (own, long) == ("y", 30.0) else role]


@pytest.mark.parametrize("turn, over, role", [(20, 1.0, "side"), (45, 1.0, "side"), (58, 1.0, "side"), (65, 1.5, "front")])
def test_a_short_end_at_the_wall_behind_an_angled_front(tmp_path, turn, over, role):
    """A front that comes in at an angle and stops 10" before the wall: the 10" that are left are the end of the run, unless they go on nearly straight
    (less than 30 degrees off it)."""
    x = 50 + 15.5 / math.tan(math.radians(turn))
    pts, k = [(0, 0), (50, 0), (x, 15.5), (x, 25.5), (0, 25.5)], 1.5 * math.tan(math.radians(turn / 2))
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    a, b = (50 - k, 1.5), (x - 1.5 * s, 15.5 + 1.5 * c)
    end = (x - over, a[1] + (x - over - a[0]) * s / c)
    res = tc.run(drawn(tmp_path, dict(pts=pts, colors="gggrr", lines=[((0, 1.5), a), (a, end if end[0] < b[0] else b), ((x - over, end[1]), (x - over, 25.5))])))
    got = next(r for r in res["rows"] if abs(r["length"] - 10) < 0.1)
    assert (got["role"], got["verdict"]) == (role, "ok") and said(res, "R1") == []


@pytest.mark.parametrize("sink", [False, True])
def test_the_notch_of_a_farmhouse_sink_stops_a_run(tmp_path, sink):
    """Beside a farmhouse sink 12" of front are left up to the end of the top. The end is told by those 12" and by what stands beyond the sink no
    more than before: it stays an end or a front as the plain rule says, never a finding about the sink's own sides."""
    path = synthetic.farmhouse(str(tmp_path)) if sink else synthetic.kitchen_run(str(tmp_path))
    res = tc.run(path)
    assert not {id(r["side"]) for r in res["rows"]} & {id(sd) for p in res["pieces"] for sd in p.sides if sd.role == tc.SINK_SIDE}
    assert [t for s, t in said(res, "R1", "R1i") if s == "CRITICAL"] == []


@pytest.mark.parametrize("front, back, end, red", [
    (1.5, 1.0, 1.0, []), (1.5, 0.75, 1.125, []), (1.75, 1.125, 0.75, []),
    (1.5, 0.625, 1.0, ['back overhang is 5/8"']), (1.5, 1.1875, 1.0, ['back overhang is 1 3/16"']),
    (1.0, 1.0, 1.0, ['front overhang is 1"', 'back overhang is 1"'])])
def test_the_back_and_the_far_end_of_a_peninsula_are_exposed_sides(tmp_path, front, back, end, red):
    """3/4" to 1 1/8" is right there when the top has a front at 1 1/2"; with no such front every one of them is held to it."""
    res = tc.run(synthetic.peninsula_ends(str(tmp_path), front, back, end))
    assert [t.split(",")[0] for s, t in said(res, "R1")] == red and {s for s, _ in said(res, "R1")} <= {"CRITICAL"}
    if not red:
        assert edges(res) == [("front", "front", "ok"), ("right end", "side", "ok"), ("back", "side", "ok")]


@pytest.mark.parametrize("panel, short", [
    ({}, []), (dict(step=3.5), []), (dict(at=1.125), []), (dict(at=0.75), []),
    (dict(step=3.75), ['1"']), (dict(wide=14.0), ['1"']), (dict(at=1.1875), ['1 3/16"', '1 3/16"']), (dict(at=0.625), ['5/8"', '5/8"'])])
def test_a_front_that_steps_out_round_a_panel(tmp_path, panel, short):
    """The last 10" of a run stand 3" further forward, round a panel: 1" is right there. Further out, or longer than 12", it is a front like the rest,
    and so it is with less than 3/4" or more than 1 1/8"."""
    res = tc.run(synthetic.panel_front(str(tmp_path), **panel))
    assert [(s, t.split(" is ")[1].split(",")[0]) for s, t in said(res, "R1")] == [("CRITICAL", x) for x in short]


def test_a_front_that_steps_in_is_a_front(tmp_path):
    """Only a panel stands further out: a stretch that steps in behind the front keeps its 1 1/2"."""
    red = [t for s, t in said(tc.run(synthetic.panel_front(str(tmp_path), step=-3.0)), "R1") if s == "CRITICAL"]
    assert red == ['bottom edge overhang is 1", standard for a kitchen is 1 1/2"']


@pytest.mark.parametrize("out", [5.0, 8.0])
@pytest.mark.parametrize("front", [1.5, 1.0])
def test_a_cabinet_that_stands_forward_has_a_front(tmp_path, out, front):
    """In the middle of a run 36" of front stand further out, with a wall a counter's depth behind: no end of the run, though it turns off the two
    longer stretches beside it."""
    res = tc.run(synthetic.forward_cabinet(str(tmp_path), out, front))
    got = [r for r in res["rows"] if abs(r["length"] - 36) < 0.1]
    assert [(r["role"], r["verdict"]) for r in got] == [("front", "ok" if front == 1.5 else "short")]
    assert [t for s, t in said(res, "R1") if s == "CRITICAL"] == ([] if front == 1.5 else ['bottom edge overhang is 1", standard for a kitchen is 1 1/2"'])


@pytest.mark.parametrize("wide", [15.5, 28.0])
def test_the_front_beside_a_knee_space_stays_a_front(tmp_path, wide):
    """A notch 14" wide and 12 3/4" deep in the front, and `wide` of front beside it up to the wall. The front goes on behind the notch in the same line:
    no part of it is an end."""
    end = 39 + wide
    pts = [(0, 0), (25, 0), (25, 12.75), (39, 12.75), (39, 0), (end, 0), (end, 22.75), (0, 22.75)]
    lines = [((0, 1.5), (23.5, 1.5)), ((23.5, 1.5), (23.5, 14.25)), ((23.5, 14.25), (40.5, 14.25)), ((40.5, 14.25), (40.5, 1.5)), ((40.5, 1.5), (end, 1.5))]
    res = tc.run(drawn(tmp_path, dict(pts=pts, colors="gggggrrr", lines=lines)))
    assert [(r["role"], r["verdict"]) for r in res["rows"] if r["side"].middle[1] < 1] == [("front", "ok")] * 2 and said(res, "R1") == []


@pytest.mark.parametrize("out, wide, at, says", [
    (8.0, 20.0, 1.5, []), (8.0, 20.0, 1.0, ["CHECK"]), (8.0, 40.0, 1.0, ["CRITICAL"]), (15.7, 16.3, 0.9375, []), (15.7, 16.3, 1.5, ["WARNING"])])
def test_the_end_of_a_short_leg_or_a_cabinet_that_stands_forward(tmp_path, out, wide, at, says):
    """Beside the wall `wide` of the front stand `out` further forward. Less than 12" out nothing tells a cabinet that stands forward from the end of an
    L's leg: 1 1/2" is right for the one, and 1" is asked. From 12" on, narrower than it is deep, it is the leg's end."""
    deep = 16.7
    pts = [(0, 0), (60, 0), (60, -out), (60 + wide, -out), (60 + wide, deep), (0, deep)]
    lines = [((0, 1.5), (61.5, 1.5)), ((61.5, 1.5), (61.5, at - out)), ((61.5, at - out), (60 + wide, at - out))]
    res = tc.run(drawn(tmp_path, dict(pts=pts, colors="gggrrr", lines=lines)))
    assert [s for s, _ in said(res, "R1")] == says


SMALL = dict(pts=rect(0, 0, 24, 25.5), colors="ggrg", radius={0: 0.25, 1: 0.25})


def small_top(folder, front, right, left, turned=0, name="demo - kitchen small top"):
    """A 24" x 25 1/2" top of which only the back stands at a wall, with these overhangs; turned: by 180 degrees, its front at the top of the sheet."""
    lines = [((left, front), (24 - right, front)), ((left, front), (left, 25.5)), ((24 - right, front), (24 - right, 25.5))]
    if turned:
        lines = [tuple((24 - x, 25.5 - y) for x, y in ln) for ln in lines]
        return synthetic.shaped(str(folder), [dict(pts=rect(0, 0, 24, 25.5), colors="rggg", radius={2: 0.25, 3: 0.25}, lines=lines)], name=name)
    return synthetic.shaped(str(folder), [dict(SMALL, lines=lines)], name=name)


def test_a_small_top_with_three_open_edges(tmp_path):
    """The one at 1 1/2" is the front, the others are its ends. With two at 1 1/2", or none, it is asked."""
    for n, (f, r, le, names) in enumerate([(1.5, 1.0, 1.0, "front"), (1.0, 1.5, 1.0, "right edge"), (1.0, 0.75, 1.625, "left edge")]):
        res = tc.run(small_top(tmp_path, f, r, le, name=f"demo - kitchen small {n}"))
        assert said(res, "R1") == [] and [r["side"].name for r in res["rows"] if r["role"] == "front"] == [names]
    for n, over in enumerate([(1.5, 1.5, 1.0), (1.0, 1.0, 1.0), (1.5, 0.625, 1.0)]):
        got = said(tc.run(small_top(tmp_path, *over, name=f"demo - kitchen small ask {n}")), "R1")
        assert got and all(s == "CHECK" and t.endswith("front or exposed side?") for s, t in got), over


# ---------------------------------------------------------------------------- curves, and a cabinet line in blue or in part
@pytest.mark.parametrize("line", ["pieces", "arc"])
@pytest.mark.parametrize("wall", [False, True])
def test_a_curved_front_is_measured_square_to_it(tmp_path, line, wall):
    """An island's side in one big curve, 9" of overhang all along: its cabinet line drawn in short pieces, or as an arc."""
    res = tc.run(synthetic.curved_top(str(tmp_path), line, wall=wall))
    row = next(r for r in res["rows"] if r["side"].segs[0].kind == "ARC")
    assert row["cab"][1] == pytest.approx(9.0, abs=0.06) and row["cab"][2] == pytest.approx(9.0, abs=0.06) and said(res, "R1", "R1i") == []
    assert row["verdict"] == ("seating" if wall else "island")
    assert not [f for f in res["findings"] if "parallel" in f.title or "out of square" in f.title]


def test_a_curved_front_with_no_cabinet_line_is_asked_about(tmp_path):
    res = tc.run(synthetic.curved_top(str(tmp_path), None))
    assert said(res, "R1") == [("WARNING", "no cabinet line on the front: was the overhang added?")]


@pytest.mark.parametrize("length, close, read", [(72.0, True, True), (13.0, True, True), (11.0, True, False)])
def test_a_cabinet_line_drawn_in_blue(tmp_path, length, close, read):
    """One straight blue line of 12" or more that belongs to no box is a cabinet line in the wrong color; a shorter one is not."""
    K, B = synthetic.K, synthetic.B
    black = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, length),), length=length, name="demo - kitchen black"))
    blue = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, length),), length=length, attrs=B, name="demo - kitchen blue"))
    assert K != B and edges(black)[0] == ("front", "front", "ok") and (edges(blue) == edges(black)) == read
    assert read or said(blue, "R1") == [("WARNING", "no cabinet line on the front: was the overhang added?")] or edges(blue)[0][2] != "ok"


def test_the_front_of_a_blue_box_is_no_cabinet_line(tmp_path):
    """A sink cabinet's own front is not the line of the cabinets: with nothing else drawn the overhang is asked about."""
    res = tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 60, 25.5), colors="grrr", boxes=[(15, 1.5, 30, 22)])))
    assert not any(p.blues for p in res["pieces"]) and [t for _, t in said(res, "R1")] == ["no cabinet line on the front: was the overhang added?"]


@pytest.mark.parametrize("part, seat", [
    ({}, True), (dict(by="wall"), True), (dict(length=4.5), True),
    (dict(length=3.0), False), (dict(end=34.0), False), (dict(end=20.0), False), (dict(by=None), False), (dict(by="wall", end=20.0), False)])
def test_a_cabinet_line_drawn_in_part_tells_where_the_cabinet_ends(tmp_path, part, seat):
    """14" of the cabinet's back are drawn, 12" in from the edge: that is the seating when the cabinet's side, or the wall, ends right there. Not when
    the piece is under 4", when the side runs on further out, or when nothing ends there."""
    res = tc.run(synthetic.cabinet_end(str(tmp_path), **part))
    back = next(r for r in res["rows"] if r["side"].middle[1] > 37.9)
    if seat:
        assert back["verdict"] == "seating" and back["cab"][0] == pytest.approx(12.0) and said(res, "R1") == []
    else:
        assert back["verdict"] == "cabinet line not drawn" and [s for s, _ in said(res, "R1")] == ["WARNING"]


@pytest.mark.parametrize("at, line", [(24.0, False), (24.4, False), (30.0, True)])
def test_a_line_in_the_middle_of_a_top_with_no_cabinet_is_its_sinks_center(tmp_path, at, line):
    """Square to the front and in the middle, the only line of the top: where the sink's middle is to be, no cabinet 24" in ("seating 23 1/2")."""
    res = tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 48, 22), colors="ggrr", lines=[((at, 2.0), (at, 20.0))]), name="demo - vanity center line"))
    top = res["pieces"][0]
    assert bool(top.cabinet_lines) == line and len(top.centerlines) == (0 if line else 1)
    assert line or not [f for f in res["findings"] if "seating" in f.title] and [s for s, _ in said(res, "R1")] == ["WARNING"]


# ---------------------------------------------------------------------------- a missing cabinet line
@pytest.mark.parametrize("deep, red", [
    (20.6875, False), (20.75, True), (21.3125, True), (21.75, True), (21.8125, False), (22.0, False), (22.5, False), (23.6875, False), (23.75, True),
    (24.0, True), (24.75, True), (24.8125, False), (25.5, False)])
@pytest.mark.parametrize("area", ["vanity", "kitchen"])
def test_no_overhang_added_is_red_only_where_the_depth_proves_it(tmp_path, deep, red, area):
    """A bare vanity cabinet is 21" deep, a kitchen's 24": a top as deep as one of them has no overhang in it. At every other depth it is asked."""
    res = tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 48, deep), colors="grrr"), name=f"demo - {area}"))
    assert said(res, "R1") == [("CRITICAL", "overhang not added") if red else ("WARNING", "no cabinet line on the front: was the overhang added?")]
    f = next(f for f in res["findings"] if f.rule == "R1" and f.severity in LOUD)
    assert any(tc.inch(deep) in x for x in f.lines)
    (_, pics) = painted.email(res, tmp_path / "e")
    it = pics[0].text("no cabinet line")
    assert it.color == canvas.SEV["CRITICAL" if red else "WARNING"] and painted.problems(res, pics[0]) == []


@pytest.mark.parametrize("deep, asked", [(4.0, False), (9.9375, False), (10.0, True), (12.0, True)])
def test_a_green_edge_near_its_wall_is_a_ledge(tmp_path, deep, asked):
    """Less than 10" of stone in front of the wall stand on no cabinet: said, not asked, of its short ends neither."""
    res = tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 2.5 * deep, deep), colors="ggrr"), name="demo - kitchen strip"))
    assert kinds(res) == [(f'{tc.inch(2.5 * deep)} top', "top")]
    assert {r["verdict"] for r in res["rows"]} == {"cabinet line not drawn" if asked else "strip, no cabinet line"}
    assert [s for s, _ in said(res, "R1")] == (["WARNING"] if asked else [])


# ---------------------------------------------------------------------------- names of edges
def test_with_the_wall_at_the_bottom_the_edges_are_named_by_the_sheet(tmp_path):
    """"front" would name the wall and "back" the front: then a four-sided top's edges are the top, bottom, left and right edge."""
    res = tc.run(synthetic.turned_top(str(tmp_path)))
    assert {sd.name for sd in res["pieces"][0].sides if sd.chord > 1} == {"top edge", "bottom edge", "left edge", "right edge"}
    assert edges(res) == [("right edge", "side", "ok"), ("top edge", "front", "ok")]
    bare = tc.run(synthetic.turned_top(str(tmp_path), line=False, name="demo - kitchen turned bare"))         # nothing says which way it stands
    assert {sd.name for sd in bare["pieces"][0].sides if sd.chord > 1} == {"front", "back", "left end", "right end"}
    usual = tc.run(synthetic.kitchen_run(str(tmp_path)))
    assert [e[0] for e in edges(usual)] == ["front", "right end"]


def test_a_small_tops_edges_are_named_once_its_front_is_told(tmp_path):
    """Which edge is the front only its overhang tells (tell_front): at the bottom of the sheet the usual names stay, at the top they are the sheet's."""
    low = tc.run(small_top(tmp_path, 1.5, 1.0, 1.0))
    assert [e[:2] for e in edges(low)] == [("front", "front"), ("right end", "side"), ("left end", "side")]
    high = tc.run(small_top(tmp_path, 1.5, 1.0, 1.0, turned=180, name="demo - kitchen small turned"))
    assert sorted(e[:2] for e in edges(high)) == [("left edge", "side"), ("right edge", "side"), ("top edge", "front")]


# ---------------------------------------------------------------------------- which rules a job goes by
def job_of(tmp_path, name, subject=None, beside=(), front=1.5, **top):
    path = drawn(tmp_path, dict(dict(pts=rect(0, 0, 60, 25.5), colors="grrr", lines=[((0, front), (60, front))]), **top), name=name)
    return tc.run(path, None, subject, beside=beside)


@pytest.mark.parametrize("subject, kind", [
    ("Demo kitchen template", "kitchen"), ("Demo pantry", "kitchen"), ("Demo primary bath", "vanity"), ("Demo powder room", "vanity"),
    ("Demo Jack & Jill", "vanity"), ("Demo dry bar", "bar"), ("Demo bar top", "bar"),
    ("Demo kitchen and vanity", None), ("Bar Harbor Demo", None), ("Demo Hall", None), ("Demo Island", None), ("Kitchener Demo", None), ("Bathgate Demo", None),
    ("Re: template", None), ("", None), (None, None)])
def test_the_subject_names_a_job_the_file_does_not(tmp_path, subject, kind):
    """The subject is mostly the customer's name: only a whole word that is a room counts, and only one room."""
    job = job_of(tmp_path, "demo - somebody", subject)["job"]
    assert job["type"] == kind and (kind is None or job["found"] == "email subject" and not job.get("guessed"))
    assert job_of(tmp_path, "demo - laundry", subject)["job"]["type"] == "laundry"                      # the file's own name comes first


def test_the_subjects_room_can_be_another_drawings(tmp_path):
    """"Demo kitchen" with a kitchen and a second drawing in the email: the subject says nothing of the second one."""
    other = synthetic.kitchen_run(str(tmp_path), name="demo - kitchen")
    assert job_of(tmp_path, "demo - somebody", "Demo kitchen", beside=(other,))["job"]["type"] is None
    assert job_of(tmp_path, "demo - somebody", "Demo kitchen", beside=(synthetic.vanity(str(tmp_path)),))["job"]["type"] == "kitchen"


@pytest.mark.parametrize("top, kind", [
    (dict(pts=[(0, 0), (60, 0), (60, 13), (60, 25.5), (0, 25.5)], colors="gyrrr"), "kitchen"),
    (dict(pts=[(0, 0), (60, 0), (60, 11), (60, 25.5), (0, 25.5)], colors="gyrrr"), None),
    (dict(cooktops=[(15, 3, 30, 20)]), "kitchen"), ({}, None)])
def test_a_range_or_a_cooktop_makes_a_kitchen(tmp_path, top, kind):
    """A yellow edge of 12" or more, or a cooktop: a kitchen, though nothing says so. A shorter yellow one is the flat polish of a hearth."""
    job = job_of(tmp_path, "demo - somebody", **top)["job"]
    assert (job["type"], bool(job.get("guessed"))) == (kind, kind is not None)


@pytest.mark.parametrize("name, top, level", [
    ("demo - kitchen", {}, "CRITICAL"), ("demo - somebody", {}, "WARNING"), ("demo", {}, "WARNING"),
    ("demo - somebody", dict(cooktops=[(15, 3, 30, 20)]), "WARNING"), ("demo - somebody", dict(boxes=[(15, 2.25, 30, 21)]), "WARNING"),
    ("demo", dict(boxes=[(15, 2.25, 30, 21)]), "CRITICAL")])
def test_a_short_front_of_a_job_nothing_names_is_no_critical(tmp_path, name, top, level):
    """An area the agent cannot tell goes by the kitchen's numbers, but its short front is a WARNING; so it is where the type is guessed over a name
    the agent does not know. The question "job type not known" is gone: only the full report says it."""
    res = job_of(tmp_path, name, front=0.75, **top)
    (short,) = [f for f in res["findings"] if f.rule == "R1" and f.severity in LOUD]
    assert short.severity == level and short.email["note"] == '**3/4"** · standard 1 1/2"'
    assert not [f for f in res["findings"] if "job type" in f.title and f.severity in LOUD]
    assert bool([f for f in res["findings"] if "job type" in f.title and f.severity == "NOTE"]) == (name != "demo - kitchen")


@pytest.mark.parametrize("area, kind", [
    ("window sill", "shelf"), ("shelves", "shelf"), ("niche", "shelf"), ("shower curb", "shelf"), ("door jamb", "shelf"), ("threshold", "shelf"),
    ("tub ledge", "shelf"), ("table", "shelf"), ("kitchen shelf", "shelf"), ("curbs and sills", "shelf"), ("bench and curb", "bench"),
    ("vanity and shelf", "vanity"), ("kitchen and sill", "kitchen"), ("vegetable room", None), ("seneca", None)])
def test_what_stands_on_no_cabinet(tmp_path, area, kind):
    """A shelf, a sill, a niche, a curb, a jamb, a threshold, a ledge, a table: its overhang is shown and never judged, like a bench's."""
    res = job_of(tmp_path, f"demo - {area}", front=0.5)
    assert res["job"]["type"] == kind
    if kind in ("shelf", "bench"):
        bare = tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 48, 21), colors="grrr"), name=f"demo - {area}"))                  # as deep as a bare cabinet
        assert said(res, "R1") == said(bare, "R1") == [] and [r["verdict"] for r in res["rows"] + bare["rows"]] == [kind, f"{kind}, no cabinet line"]


def test_a_narrow_piece_of_a_sill_is_no_splash(tmp_path):
    for area, kind in (("window sill", "top"), ("kitchen", "splash")):
        assert [p.kind for p in tc.run(drawn(tmp_path, dict(pts=rect(0, 0, 60, 5), colors="grrr"), name=f"demo - {area}"))["pieces"]] == [kind]


# ---------------------------------------------------------------------------- splashes
@pytest.mark.parametrize("piece, kind", [
    ({}, "splash"), (dict(size=(5.75, 5.0)), "splash"), (dict(size=(5.0, 13.125)), "splash"), (dict(size=(13.125, 5.125)), "splash"),
    (dict(turned=30.0), "splash"), (dict(size=(26.0, 9.5), strip=9.5), "splash"),
    (dict(size=(13.125, 5.1875)), "top"), (dict(size=(27.0, 9.5), strip=9.5), "top"), (dict(line=True), "top"), (dict(colors="yrgr"), "top")])
def test_a_short_piece_of_splash(tmp_path, piece, kind):
    """A plain rectangle up to 26" long with one side as tall as another splash of the drawing (to 1/8") is a piece of splash: 13 1/8" x 5" was a top
    with "overhang not added". With a cabinet line in it, or a yellow edge, it is a top."""
    res = tc.run(synthetic.short_splash(str(tmp_path), **piece))
    assert [p.kind for p in res["pieces"]] == ["top", "splash", kind]
    assert kind == "top" or said(res, "R0", "R1", "R6") == []


@pytest.mark.parametrize("size, asked", [((4.0, 5.0), False), ((5.0, 3.0), False), ((3.0, 4.0), True)])
def test_a_small_red_outline_as_tall_as_the_splashes(tmp_path, size, asked):
    """It is a bit of splash too, no "cut-out outside every piece"; of any other height it is said as ever."""
    res = tc.run(synthetic.short_splash(str(tmp_path), size=size, colors="rrrr"))
    assert said(res, "R0") == ([("WARNING", "a red cut-out outside every piece")] if asked else [])


@pytest.mark.parametrize("top, kind", [
    (dict(cooktops=[(10, 8, 2.5, 4), (40, 8, 2.5, 4)]), "splash"), ({}, None), (dict(cooktops=[(10, 8, 2.5, 4)], boxes=[(20, 3, 30, 12)]), None)])
def test_a_side_splash_with_outlets_is_a_splash(tmp_path, top, kind):
    """Outlets are never in a top: "side splash" with outlets is a splash, though a black line lies in it. Not without them, nor with a sink cabinet."""
    piece = dict(pts=rect(0, 0, 60, 18), colors="rgrg", lines=[((0, 1.5), (60, 1.5))])
    res = tc.run(drawn(tmp_path, dict(piece, **top), name="demo - side splash"))
    assert res["job"]["type"] == kind and [p.label.split()[-1] for p in res["pieces"]] == ["splash" if kind else "top"]
    assert bool(res["rows"]) == (kind is None)                                                                     # no overhang is looked for on it


# ---------------------------------------------------------------------------- outlines
@pytest.mark.parametrize("line, note", [({}, 'a green line runs across the top: 30"'), (dict(to_edge=True), 'a green line runs across the top: 96"'),
                                        (dict(length=12.5), 'a green line runs across the top: 12 1/2"'), (dict(length=10.0), None)])
def test_a_green_line_across_a_top_is_no_edge(tmp_path, line, note):
    """With it the outline does not close, without it everything does: the line of the wall or the cabinet under the top, in the wrong color. The top is
    checked, its sink cut-out is a cut-out, and the line is noted. A line of 10" is too short to be told: nothing is taken out."""
    res = tc.run(synthetic.line_over(str(tmp_path), **line))
    assert kinds(res) == [('96" top', "top")] and [lp["kind"] for lp in res["pieces"][0].inner_loops] == ["sink"] and said(res, "R1") == []
    assert edges(res) == [("front", "front", "ok"), ("right end", "side", "ok"), ("back", "front", "ok")]
    assert [f.title for f in res["findings"] if f.rule == "R0" and f.severity == "NOTE" and "across" in f.title] == ([note] if note else [])
    assert bool(said(res, "R0")) == (note is None)
    for pic in painted.email(res, tmp_path / "e")[1]:
        assert painted.problems(res, pic) == []


@pytest.mark.parametrize("lengths, loud", [((2.0, 0.0), False), ((6.0, 0.0), False), ((2.0, 3.0), False), ((7.0, 0.0), True), ((4.0, 3.0), True)])
def test_a_loose_line_beside_closed_outlines(tmp_path, lengths, loud):
    """One or two, up to 6" in all, are a NOTE: every outline is closed without them, and nothing says "not checked"."""
    res = tc.run(synthetic.loose_line(str(tmp_path), *lengths))
    notes = [f.title for f in res["findings"] if f.rule == "R0" and f.severity == "NOTE"]
    assert bool(said(res, "R0")) == loud and all(s == "WARNING" for s, _ in said(res, "R0"))
    assert loud or notes == [f'a loose line, {tc.inch(n)} long, that belongs to no outline' for n in lengths if n]
    assert edges(res) == [("front", "front", "ok"), ("right end", "side", "ok")]


def test_the_photo_and_the_list_say_open_alike(tmp_path):
    """`outline open **3/16"**` in the list, `open 3/16"` on the photo ("not drawn 3/16"" stood there); "not drawn" stays for a line that stops short."""
    res = tc.run(synthetic.open_outline(str(tmp_path), gap=3 / 16))
    (row,) = [r for r in email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] == "Drawing"]
    assert '**3/16"**' in row["note"] and "open" in row["note"]
    for pic in [*painted.email(res, tmp_path / "e")[1], painted.sheet(res, tmp_path)]:
        assert 'open 3/16"' in pic.texts and not [t for t in pic.texts if "not drawn" in t] and painted.problems(res, pic) == []


# ---------------------------------------------------------------------------- sinks
def test_a_blue_box_in_a_blue_box_is_the_sinks_own_edge(tmp_path):
    """No second cabinet: the sink was measured between the "panels" of its own rim and did not fit."""
    res = tc.run(synthetic.blue_rim(str(tmp_path)))
    (top,) = res["pieces"]
    assert len(top.sink_cabinets) == 1 and not [t for _, t in said(res, "R3") if "panel" in t or "center" in t]
    moved = tc.run(synthetic.blue_rim(str(tmp_path), shift=3.0, name="demo - kitchen blue rim moved"))           # its cabinet still tells the middle
    assert [t for _, t in said(moved, "R3") if "center" in t] == ['sink center is 3" right of the middle of the sink cabinet']


@pytest.mark.parametrize("cut_off, asked", [(10.0, False), (14.0, False), (0.0, True), (3.0, True)])
def test_a_corner_cabinet_has_no_middle(tmp_path, cut_off, asked):
    """Cut off at an angle, the cabinet is a corner cabinet: nothing is "off center" in it. A corner cut by 3" is still a box."""
    res = tc.run(synthetic.corner_box(str(tmp_path), cut_off))
    assert bool([t for _, t in said(res, "R3") if "center" in t]) == asked


@pytest.mark.parametrize("words, area, told", [
    ("Sink cabinet was not centered with the window. By 1 inch\nI cheated it a half inch. Customer agreed.", "kitchen", True),
    ("The sink isn't centered on the cabinet", "kitchen", True), ("Kitchen sink is off center, homeowner knows", "kitchen", True),
    ("I moved the sink to center it on the window", "kitchen", True), ("Not centred: vanity bowl", "vanity", True),
    ("Kitchen sink is off center, homeowner knows", "vanity", False), ("Please center the sink", "kitchen", False), ("Sink is centered", "kitchen", False),
    ("I moved the dishwasher", "kitchen", False), ("The island is off center", "kitchen", False),
    ("Thanks\n> The sink is not centered: is that right?", "kitchen", False), ("", "kitchen", False), (None, "kitchen", False)])
def test_what_the_email_says_of_the_middle_is_not_asked_again(tmp_path, words, area, told):
    """His own words that the sink is not in the middle, or that he moved it: still the yellow warning (the shop, 2026-12-26: "Also a regular alarm
    should the fact that sink center is not aligned with the sink cabinet"; a NOTE from Task 84 to then), but "as you wrote" and no question."""
    res = tc.run(synthetic.sink_center(str(tmp_path), 1.0, name=f"demo - {area} center"), words)
    (f,) = [f for f in res["findings"] if tc.CENTER_TITLE in f.title]
    assert f.severity == "WARNING" and f.email["note"].endswith(", as you wrote" if told else ": is that right?")
    assert ('The email: "' in f.lines[0]) == told and res["centers"][0]["told"] == told
    pic = painted.email(res, tmp_path / "e")[1][0]
    (it,) = [it for it in pic.items if painted.said(it).endswith("off center")]
    assert it.color == canvas.OFF and painted.problems(res, pic) == []


@pytest.mark.parametrize("words, row", [("Sink lip 3/4 in", 'lip 3/4", cut-out not drawn'), ("Thanks", "EMG sink"), (None, "EMG sink")])
def test_a_lip_in_the_words_and_no_cut_out_drawn(tmp_path, words, row):
    """Nobody writes a lip for one of the shop's own sinks: the row says what is there, not "EMG sink"."""
    res = tc.run(synthetic.named_sink(str(tmp_path), text=None, cut=False), words)
    assert [r.split(" · ")[0] for r in rows(res, "Sink")] == [row]
    typed = tc.run(synthetic.named_sink(str(tmp_path), cut=False, name="demo - vanity typed sink"), words)               # its name stands on the drawing
    assert rows(typed, "Sink") and all(r.startswith("EMG sink (") for r in rows(typed, "Sink"))


# ---------------------------------------------------------------------------- corners
@pytest.mark.parametrize("step, colors, asked", [(0.037, "gkkrrr", 0), (0.06, "gkkrrr", 0), (0.07, "gkkrrr", 1), (0.037, "gggrrr", 1), (0.037, "gkrrrr", 1)])
def test_no_radius_is_asked_at_a_black_step_of_a_hair(tmp_path, step, colors, asked):
    """The end is drawn red, and black for the last 3/4" to the front; the black bit misses the red line by 1/32". Its inside corner was "no radius"
    beside the question on the bit itself. Not for a longer step, and not when the step is drawn in a color: that is an edge like any other."""
    pts = [(0, 0), (60 - step, 0), (60 - step, 0.75), (60, 0.75), (60, 25.5), (0, 25.5)]
    res = tc.run(drawn(tmp_path, dict(pts=pts, colors=colors, lines=[((0, 1.5), (59, 1.5))])))
    corners = [t for _, t in said(res, "R6")]
    assert corners.count("square inside corner, no radius") == asked
    if asked == 0:
        assert corners == [] and [c["asks"] for c in res["corners"] if c.get("hair") and c["stone"] == "inside"] == ["hair step"]
        assert not any(c["needs_radius"] for c in tc.facts(res)["pieces"][0]["corners"])
        assert any(t.startswith("part of the outline has no finish colour") for _, t in said(res, "R0"))           # the bit is still asked about
        assert "none fits there" in tc.report(res)


# ---------------------------------------------------------------------------- the list
def test_the_same_number_at_several_edges_is_one_row(tmp_path):
    """Three fronts at 3/4" are one row with every pin in it, and each pin stands on the photo at its own edge; another number is a row of its own."""
    pts, low = [(0, 0), (25.5, 0), (25.5, 40), (100, 40), (100, 65.5), (0, 65.5)], 0.75
    leg = dict(pts=pts, colors="gggrrr", radius={1: 0.25, 2: 0.25}, lines=[((0, 1), (24.75, 1)), ((24.75, 1), (24.75, 40.75)), ((24.75, 40.75), (100, 40.75))])
    tops = [dict(pts=rect(x, 0, 60, 25.5), colors="grrr", lines=[((x, oh), (x + 60, oh))]) for x, oh in ((130, low), (220, 1.0))]
    res = tc.run(drawn(tmp_path, leg, *tops))
    marked = tc.to_dict(res)
    for n, f in enumerate((f for f in marked["findings"] if f["severity"] == "CRITICAL"), 1):
        f["label"] = f"A{n}"
    got = [(r["refs"], r["note"]) for r in email_rows.drawing_rows(marked, 1, {}) if r["row"] == "Front overhang" and r["mark"] == "crit"]
    assert got == [("A1–A3", '**3/4"** at 3 edges · standard 1 1/2"'), ("A4", got[1][1])] and got[1][1].endswith('**1"** · standard 1 1/2"')
    (pic,) = painted.email(res, tmp_path / "e")[1][:1]
    assert {"A1", "A2", "A3", "A4"} <= set(pic.pins) and [t for t in pic.texts if t.startswith("3/4")] == ['3/4"'] * 3 and painted.problems(res, pic) == []


@pytest.mark.parametrize("gap, words", [(0.58, '9/16"'), (0.6, '5/8"'), (1.03, '1"'), (0.2, '3/16"'), (3 / 32, '3/32"')])
def test_a_wall_further_out_has_one_size_in_the_list_and_on_the_photo(tmp_path, gap, words):
    """The list said 9/16" and the photo 19/32": a wall line further out is written to 1/16" in both, an installation gap to 1/32"."""
    res = tc.run(synthetic.vanity(str(tmp_path), gap=gap))
    pics = painted.email(res, tmp_path / "e")[1]
    assert painted.row_problems(res, pics[:1]) == [] and any(t.removesuffix(" !") == words for t in pics[0].texts)
