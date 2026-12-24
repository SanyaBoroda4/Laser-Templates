"""What the area's name says about the overhang (R1): a bench has no cabinet under it, so none; a laundry, a mud room and the pieces beside a range
have the kitchen's (the shop's yes, 2026-12-24). And the front of a small top beside a range: between a wall and a range it is the green edge,
though the yellow one beside it is longer (Task 82). Made-up drawings only."""
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "checker"))
sys.path.insert(0, HERE)

import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc_synthetic import rect  # noqa: E402

NO_CABINET = ("INFO", "no cabinet line (a bench has no cabinet under it)")


def overhang(res):
    """What the check says about the overhang."""
    return [(f.severity, f.title) for f in res["findings"] if f.rule in ("R1", "R1r")]


def judged(res):
    return [x for x in overhang(res) if x[0] != "INFO" and not x[1].startswith("job type ")]


def type_note(res):
    """What the full report says of the job's type, where the name does not give it."""
    return [x for x in overhang(res) if x[1].startswith("job type ")]


def green(res):
    """The one green edge of the first piece."""
    (one,) = [sd for sd in res["pieces"][0].sides if sd.color == "green"]
    return one


# ---------------------------------------------------------------------------- the name
@pytest.mark.parametrize("area, kind", [
    ("bench", "bench"), ("Benches", "bench"), ("window seat", "bench"), ("window-seats", "bench"), ("mudroom bench", "bench"), ("kitchen bench", "bench"),
    ("bench and vanity", "vanity"), ("bench, laundry", "laundry"), ("bench & range", "range"),           # a cabinet in the same drawing: judged
    ("laundry", "laundry"), ("Laundry Room", "laundry"), ("master laundry", "laundry"), ("laundry vanity", "vanity"), ("laundry bar", "bar"),
    ("mud room", "mud room"), ("mudroom", "mud room"), ("Mud-Room", "mud room"),
    ("range", "range"), ("range piece", "range"), ("Range Area", "range"), ("left of range", "range"), ("kitchen range", "kitchen"),
    ("vanities", "vanity"), ("arrange", None), ("orange room", None), ("benchmark", None), ("mil suite", None),
    ("1234 rifle range", None), ("12 Range Road", None), ("12 range rd", None),                          # streets
])
def test_the_areas_name_gives_the_type(area, kind):
    assert tc.job_from_filename(f"jane doe - {area}_Exploded View.dxf")["type"] == kind


@pytest.mark.parametrize("customer", ("range", "mike range", "johnny bench", "laundry"))
def test_a_customers_name_is_no_area(customer):
    assert tc.job_from_filename(f"{customer} - foyer_Exploded View.dxf")["type"] is None
    assert tc.job_from_filename(f"{customer}_Exploded View.dxf")["type"] is None
    assert tc.job_from_filename(f"{customer} - kitchen_Exploded View.dxf")["type"] == "kitchen"


# ---------------------------------------------------------------------------- a bench
def test_a_bench_with_no_cabinet_line_is_not_asked_for_one(tmp_path):
    """Its right end is green with nothing under it: "overhang not added", a CRITICAL, was false. Under a name nobody knows it is asked about."""
    res = tc.run(synthetic.bench(str(tmp_path)))
    assert overhang(res) == [NO_CABINET] and res["fixes"] == []
    assert judged(tc.run(synthetic.bench(str(tmp_path), name="demo - foyer"))) == [
        ("WARNING", "no cabinet line on the right end: was the overhang added?")]


def test_a_benchs_overhang_is_shown_and_not_judged(tmp_path):
    """1/2" at the front and 2" at the end: a kitchen's would be a CRITICAL and a WARNING."""
    res = tc.run(synthetic.vanity(str(tmp_path), front=0.5, side=2.0, name="demo - window seat"))
    (one,) = [f for f in res["findings"] if f.rule == "R1"]
    assert (one.severity, one.title) == ("INFO", "bench overhang (a bench has no set rule)")
    assert [re.search(r': (\S.*") \(', line).group(1) for line in one.lines] == ['1/2"', '2"']
    rows = {c["row"]: c["value"] for c in tc.to_dict(res)["checklist"]}
    assert rows["Front overhang"] == '1/2"' and rows["Exposed end"] == '2"'
    assert len(judged(tc.run(synthetic.vanity(str(tmp_path), front=0.5, side=2.0, name="demo - kitchen")))) == 2


@pytest.mark.parametrize("make, more, rule", [(synthetic.bench, dict(longer=2.0), "R10"), (synthetic.square_corners, {}, "R6"),
                                              (synthetic.uneven_wall, dict(square=0.75), "R2"), (synthetic.kitchen_run, {}, "R4")])
def test_a_benchs_miters_corners_and_walls_are_checked_as_ever(tmp_path, make, more, rule):
    def rest(area):
        return [(f.severity, f.rule, f.title, f.lines) for f in tc.run(make(str(tmp_path), name=f"demo - {area}", **more))["findings"] if f.rule != "R1"]
    assert rest("bench") == rest("kitchen") and any(f[1] == rule and f[0] != "INFO" for f in rest("bench"))
    assert any(f[1] == "R5" and "polish:" in f[2] for f in rest("bench"))


def test_a_shallow_bench_is_not_asked_about_a_raised_bar(tmp_path):
    """12" deep and green on both long sides, as a raised bar is: the name has said what it is."""
    assert overhang(tc.run(synthetic.raised_bar(str(tmp_path), beside=False, name="demo - bench"))) == [NO_CABINET]
    asked = judged(tc.run(synthetic.raised_bar(str(tmp_path), beside=False, name="demo - foyer")))
    assert asked == [("CHECK", "looks like a raised bar: no cabinet line expected")]


def test_the_report_and_the_pictures_call_it_a_bench(tmp_path):
    """Never a bar, and no "no cabinet line" in red on the picture."""
    res = tc.run(synthetic.bench(str(tmp_path)))
    report = tc.report(res)
    assert "area: bench, type: bench)" in report and "(bench: none needed)" in report and not re.search(r"\bbars?\b", report, re.I)
    for pic in (painted.sheet(res, tmp_path), *painted.email(res, tmp_path / "e")[1]):
        assert painted.problems(res, pic) == [] and not [t for t in pic.texts if "cabinet" in t]


# ---------------------------------------------------------------------------- the kitchen's overhang
@pytest.mark.parametrize("area", ["laundry", "mud room", "mudroom", "range piece", "range area"])
def test_these_areas_have_the_kitchens_overhang(tmp_path, area):
    """1 1/2" at the front and 1" to 1 1/8" at an exposed end; word for word what a kitchen's drawing gets."""
    def run(name=area, **more):
        return tc.run(synthetic.kitchen_run(str(tmp_path), name=f"demo - {name}", **more))
    assert overhang(run()) == [("INFO", "overhang as it should be")] and judged(run(side=1.125)) == []
    assert judged(run(front=1.0)) == [("CRITICAL", 'front overhang is 1", standard for a kitchen is 1 1/2"')]
    assert judged(run(side=1.25)) == [("WARNING", 'right end overhang is 1 1/4" on an exposed side, more than 1 1/8"')]
    for more in (dict(front=1.0), dict(side=1.25), dict(side=0.5)):
        assert [(f.severity, f.title, f.lines, f.email) for f in run(**more)["findings"] if f.rule == "R1"] == \
               [(f.severity, f.title, f.lines, f.email) for f in run("kitchen", **more)["findings"] if f.rule == "R1"]


def test_every_other_name_has_the_kitchens_numbers_too(tmp_path):
    """Nothing is asked (up to 0.49: "job type not known", at each edge). A short front there is a WARNING: the agent does not know the room (Task 84)."""
    for area in ("mil suite", "foyer", "arrange"):
        res = tc.run(synthetic.kitchen_run(str(tmp_path), name=f"demo - {area}"))
        assert judged(res) == [] and type_note(res) == [("NOTE", f'job type not known (the area "{area}" is not one the agent knows)')]
        assert judged(tc.run(synthetic.kitchen_run(str(tmp_path), front=0.75, name=f"demo - {area}"))) == [("WARNING", 'front overhang is 3/4", standard 1 1/2"')]


def test_a_laundry_with_no_cabinet_line_gets_the_kitchens_corrected_sizes(tmp_path):
    res = tc.run(synthetic.vanity(str(tmp_path), cabinet_lines=False, name="demo - laundry", depth=24.0))
    (crit,) = [f for f in res["findings"] if f.severity == "CRITICAL"]
    assert crit.title == "overhang not added" and crit.lines[-1].endswith('(kitchen overhang added: 1 1/2" at a front and 3/4" at an exposed side)')


def test_nobody_sits_at_a_deeper_front_in_a_laundry(tmp_path):
    """2" past the cabinet: a note either way; in a kitchen it may be seating, in a laundry the customer may have asked for it."""
    for area, words in (("kitchen", "fine for seating"), ("laundry", "if the customer asked"), ("vanity", "if the customer asked")):
        (note,) = [f for f in tc.run(synthetic.kitchen_run(str(tmp_path), front=2.0, name=f"demo - {area}"))["findings"] if f.severity == "NOTE" and f.rule == "R1"]
        assert note.title == 'front overhang is 2"' and note.email["note"].endswith(words) and ("seating" in " ".join(note.lines)) == (area == "kitchen")


def test_the_report_says_whose_overhang_it_is(tmp_path):
    for area, kind in (("laundry", "laundry (the kitchen's overhang)"), ("mudroom", "mud room (the kitchen's overhang)"),
                       ("range piece", "range (the kitchen's overhang)"), ("vanities", "vanity"), ("kitchen", "kitchen")):
        assert f"area: {area}, type: {kind})" in tc.report(tc.run(synthetic.kitchen_run(str(tmp_path), name=f"demo - {area}")))


# ---------------------------------------------------------------------------- nothing else of a kitchen's
@pytest.mark.parametrize("note, sizes", [("Kitchen sink lip 1 inch", []), ("Sink lip 7/8 in on island", []), ("Laundry sink lip 1 1/4 inch", [1.25]),
                                         ("Sink lip 7/8 in", [0.875]), ("Sink lips:\nKitchen 1\nLaundry 3/4", [0.75])])
def test_a_laundrys_sink_takes_the_lip_of_its_own_room(note, sizes):
    assert tc.written_lip(tc.lip_statements(note), [], tc.job_from_filename("jane doe - laundry.dxf"))["sizes"] == sizes


def test_a_library_sink_in_a_laundry_is_not_asked_about(tmp_path):
    """"Library sinks are for vanities only" is asked on a kitchen's drawing; nobody has said it of a laundry."""
    for area, severity in (("laundry", "INFO"), ("mud room", "INFO"), ("vanity", "INFO"), ("kitchen", "CHECK"), ("bar", "CHECK")):
        for cut in (True, False):
            found = [f for f in tc.run(synthetic.named_sink(str(tmp_path), cut=cut, name=f"demo - {area}"))["findings"] if "large rect" in f.title]
            assert [f.severity for f in found] == [severity], (area, cut)


def test_the_wall_behind_a_laundrys_sink_goes_by_the_tops_depth(tmp_path):
    """As in every room the check does not know: a top 23" deep or less is judged as a vanity, a deeper one as a kitchen."""
    for depth, room in ((22.0, "vanity"), (25.5, "kitchen")):
        (top,) = tc.run(synthetic.kitchen_run(str(tmp_path), depth=depth, name="demo - laundry"))["pieces"]
        assert tc.sink_room(tc.job_from_filename("demo - laundry.dxf"), top)[0] == room


def test_a_file_named_range_in_a_splashs_email_is_the_splash(tmp_path):
    """"Range" is also the wall behind it. With a cabinet in the drawing it is a top, whatever the subject says."""
    splash = synthetic.full_height(str(tmp_path), name="demo - range")
    assert tc.run(splash, subject="Jane Doe range splash")["job"]["type"] == "splash"
    assert tc.run(splash, subject="Jane Doe kitchen")["job"]["type"] == "range"
    assert tc.run(synthetic.range_piece(str(tmp_path)), subject="Jane Doe range splash")["job"]["type"] == "range"


# ---------------------------------------------------------------------------- the front beside an appliance
@pytest.mark.parametrize("area", ["range", "kitchen"])
@pytest.mark.parametrize("wall", ["left", "right"])
@pytest.mark.parametrize("turned", range(4))
def test_between_a_wall_and_a_range_the_green_edge_is_the_front(tmp_path, turned, wall, area):
    """12" of front beside 26" of yellow: it read as an exposed end, so 1 1/2" was asked about and 3/4" passed."""
    def run(front):
        return tc.run(synthetic.range_piece(str(tmp_path), wall, front, turned, name=f"demo - {area}"))
    assert green(run(1.5)).role == "front" and overhang(run(1.5)) == [("INFO", "overhang as it should be")]
    ((severity, title),) = judged(run(0.75))
    assert severity == "CRITICAL" and title.endswith(' overhang is 3/4", standard for a kitchen is 1 1/2"')


def test_between_two_appliances_too(tmp_path):
    """A range on one side, a fridge on the other."""
    top = dict(pts=rect(0, 0, 15, 25.5), colors="gyry", lines=[((0, 1.5), (15, 1.5))])
    res = tc.run(synthetic.shaped(str(tmp_path), [top]))
    assert green(res).role == "front" and judged(res) == [] and not res["pieces"][0].peninsula


def corner(folder, yellow, end, area="kitchen", overhangs=(1.5, 1.0)):
    """A 60" front, its right end `end` long, and along the back, from that end on, `yellow` inches of yellow, then the wall."""
    front, side = overhangs
    top = dict(pts=[(0, 0), (60, 0), (60, end), (60 - yellow, end), (0, end)], colors="ggyrr", radius={1: 0.5},
               lines=[((0, front), (60 - side, front)), ((60 - side, front), (60 - side, end))])
    return synthetic.shaped(folder, [top], name=f"demo - {area}")


def test_a_shorter_yellow_edge_changes_nothing(tmp_path):
    """The 37" end of a peninsula between its longer front and 25 1/2" of yellow is a front, as ever: 1 1/2" there is no "exposed side" too wide."""
    res = tc.run(corner(str(tmp_path), 25.5, 37.25, overhangs=(1.5, 1.5)))
    assert [sd.role for sd in res["pieces"][0].sides if sd.color == "green" and sd.chord > 2] == ["front", "front"] and judged(res) == []


def test_an_end_that_hangs_off_a_longer_green_front_is_an_exposed_side_beside_yellow_too(tmp_path):
    """Its front is 60" and green; the 40" of yellow on its other side do not make it one."""
    fine, wide = (tc.run(corner(str(tmp_path), 40.0, 25.5, overhangs=(1.5, side))) for side in (1.0, 1.5))
    assert [sd.role for sd in fine["pieces"][0].sides if sd.color == "green" and sd.chord > 2] == ["front", "side"] and judged(fine) == []
    assert judged(wide) == [("WARNING", 'right edge overhang is 1 1/2" on an exposed side, more than 1 1/8"')]
