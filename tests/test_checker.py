"""Tests on made-up drawings. Real templates are customer data and stay out of this repository."""
import json
import os
import sys

import ezdxf
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "checker"))
sys.path.insert(0, HERE)

import synthetic  # noqa: E402
import template_check as tc  # noqa: E402


def findings(path, rule=None, severity=None):
    res = tc.run(path)
    return [f for f in res["findings"] if (rule is None or f.rule == rule) and (severity is None or f.severity == severity)]


def titles(fs):
    return " | ".join(f.title for f in fs)


def asks_the_gap(f):
    """R4's warning at a wall with only a red line (Task 76): most made-up drawings have no black wall lines."""
    return (f.email or {}).get("asks") == "gap"


def test_correct_vanity_passes(tmp_path):
    path = synthetic.vanity(str(tmp_path), gap=1 / 16)
    bad = [f for f in findings(path) if f.severity in ("CRITICAL", "WARNING", "CHECK")]
    assert not bad, titles(bad)


def test_vanity_without_overhang_is_critical(tmp_path):
    """The green edge was drawn on the cabinet: no black cabinet line inside it, and the top is as deep as the bare cabinet (Task 84)."""
    path = synthetic.vanity(str(tmp_path), cabinet_lines=False, depth=21.25)
    crit = findings(path, "R1", "CRITICAL")
    assert any("overhang not added" in f.title for f in crit), titles(crit)


def r1(path):
    return [(f.severity, f.title) for f in findings(path, "R1")]


@pytest.mark.parametrize("front,side,want", [
    (1.5, 0.75, []),                                                                     # the standard (the shop, 2026-12-10)
    (0.75, 1.0, [("WARNING", 'front overhang is 3/4", standard 1 1/2"')]),                # short: a warning, not critical
    (2.0, 0.75, [("NOTE", 'front overhang is 2"')]),                                      # customers sometimes ask for more
    (1.5, 1.5, [("WARNING", 'right end overhang is 1 1/2" on an exposed side, more than 1 1/8"')]),
    (1.5, 0.5, [("NOTE", 'right end overhang is 1/2" on an exposed side, under 3/4"')]),
])
def test_vanity_standards_are_the_kitchens(tmp_path, front, side, want):
    """The shop, 2026-12-10: "lets keep 1.5" as a standard ovehang for both kitchen and vanities (for front). For sides
    standard is 3/4 to 1"": a vanity front was 3/4", its sides 3/4"."""
    got = [x for x in r1(synthetic.vanity(str(tmp_path), front=front, side=side)) if x[0] != "INFO"]
    assert got == want


@pytest.mark.parametrize("side,written,outlined", [
    (1.0, '1"', False), (1.03, '1"', False),                                             # its standard, as it is written
    (1.0625, '1 1/16"', True), (1.125, '1 1/8"', True), (1.15, '1 1/8"', True),          # fine, and its pill has an outline
])
def test_an_exposed_end_of_1_1_8_is_fine_and_outlined(tmp_path, side, written, outlined):
    """The shop, 2026-12-23: "And for the exposed end on the side overhang can be 1 but also 1 1/8 is fine - I would outline
    it". The number as it is written, to 1/16", counts: '1 1/8" · max 1 1/8"' can never come."""
    res = tc.run(synthetic.vanity(str(tmp_path), side=side, gap=1 / 16))
    assert not [f for f in res["findings"] if f.severity != "INFO"], titles(res["findings"])
    assert {"row": "Exposed end", "value": written} in tc.checklist(res)
    assert [tc.side_outlined(r) for r in res["rows"] if r["role"] == "side"] == [outlined]
    assert not [r for r in res["rows"] if r["role"] == "front" and tc.side_outlined(r)]


@pytest.mark.parametrize("side,written", [(1.16, '1 3/16"'), (1.375, '1 3/8"')])
def test_an_exposed_end_past_1_1_8_is_the_warning(tmp_path, side, written):
    res = tc.run(synthetic.vanity(str(tmp_path), side=side, gap=1 / 16))
    (w,) = [f for f in res["findings"] if f.severity == "WARNING"]
    assert w.title == f'right end overhang is {written} on an exposed side, more than 1 1/8"'
    assert w.email["note"] == f'**{written}** · max 1 1/8"'
    assert not [r for r in tc.checklist(res) if r["row"] == "Exposed end"] and not any(tc.side_outlined(r) for r in res["rows"])


def test_kitchen_sides_under_three_quarters_are_a_note_and_fronts_as_before(tmp_path):
    assert [x for x in r1(synthetic.kitchen_run(str(tmp_path), side=0.5)) if x[0] != "INFO"] == \
        [("NOTE", 'right end overhang is 1/2" on an exposed side, under 3/4"')]
    assert [x[0] for x in r1(synthetic.kitchen_run(str(tmp_path), front=0.75)) if x[0] != "INFO"] == ["CRITICAL"]


def test_a_missing_cabinet_line_on_a_vanity_is_corrected_by_its_own_standard(tmp_path):
    """The front 1 1/2", an exposed side 3/4" (the least of 3/4" to 1"); a kitchen the same (the shop, 2026-12-10: "sides for
    kitchen is normal withing 3/4 to 1" for kitchen as well"). A job of no known type: the one size, as before."""
    (crit,) = findings(synthetic.vanity(str(tmp_path), cabinet_lines=False, depth=21.0), "R1", "CRITICAL")
    assert crit.lines[-1].endswith('(vanity overhang added: 1 1/2" at a front and 3/4" at an exposed side)')
    kitchen = synthetic.vanity(str(tmp_path), cabinet_lines=False, name="demo - kitchen", depth=24.0)
    (crit,) = findings(kitchen, "R1", "CRITICAL")
    assert crit.lines[-1].endswith('(kitchen overhang added: 1 1/2" at a front and 3/4" at an exposed side)')


def test_a_bar_has_no_set_overhang(tmp_path):
    """The shop, 2026-12-10: "for bar there is no certain rule as there is not cabinet line so it may different"."""
    res = tc.run(synthetic.vanity(str(tmp_path), front=0.5, side=2.0, name="demo - bar"))
    (bar,) = [f for f in res["findings"] if f.rule == "R1"]
    assert bar.severity == "INFO" and bar.title == "bar overhang (a bar has no set rule)" and len(bar.lines) == 2
    res = tc.run(synthetic.vanity(str(tmp_path), cabinet_lines=False, name="demo - wet bar"))
    assert [(f.severity, f.title) for f in res["findings"] if f.rule == "R1"] == [("INFO", "no cabinet line (a bar has no set rule)")]
    assert res["fixes"] == []                                                             # no corrected sizes, no splash to grow
    res = tc.run(synthetic.seating_bar(str(tmp_path), front_line=False, name="demo - kitchen bar"))
    assert not [f for f in res["findings"] if f.severity == "CRITICAL"], titles(res["findings"])


def test_kitchen_run_front_and_end_read_the_right_way_round(tmp_path):
    path = synthetic.kitchen_run(str(tmp_path))
    bad = [f for f in findings(path, "R1") if f.severity in ("CRITICAL", "WARNING", "CHECK")]
    assert not bad, titles(bad)
    res = tc.run(path)
    roles = {s.name: s.role for p in res["pieces"] for s in p.sides if s.color == "green" and s.chord > 2}
    assert sorted(roles.values()) == ["front", "side"], roles


def test_kitchen_exposed_end_over_one_inch_is_flagged(tmp_path):
    path = synthetic.kitchen_run(str(tmp_path), side=1.5)
    warn = findings(path, "R1", "WARNING")
    assert any("exposed side" in f.title for f in warn), titles(warn)


# ---------------------------------------------------------------------------- R1: island overhang, job type
def island_sides(path):
    (isl,) = tc.run(path)["islands"]
    return {s["side"]: s for s in isl["sides"]}


def test_island_is_reported_not_judged(tmp_path):
    """1 1/2" all round: one NOTE, no kitchen front or exposed-side verdicts, no 'island?' question."""
    path = synthetic.island(str(tmp_path))
    r1 = findings(path, "R1")
    assert [(f.severity, f.title) for f in r1] == [("NOTE", "island overhang")]
    assert r1[0].lines == ['Bottom side (79"): 1 1/2" (1.500).', 'Right side (39"): 1 1/2" (1.500).',
                           'Top side (79"): 1 1/2" (1.500).', 'Left side (39"): 1 1/2" (1.500).']


def test_island_with_an_offset_cabinet_has_a_seating_side(tmp_path):
    sides = island_sides(synthetic.island_offset(str(tmp_path)))
    assert sides["left"]["seating"] and sides["left"]["min"] == pytest.approx(27.0)
    assert sides["left"]["short"] == 'left 27" (seating)'
    for name in ("right", "top", "bottom"):
        assert sides[name]["min"] == pytest.approx(1.0) and not sides[name]["seating"] and sides[name]["parallel"]
    assert not [f for f in findings(synthetic.island_offset(str(tmp_path))) if f.rule == "R1" and f.severity != "NOTE"]


def test_island_with_a_skewed_cabinet_line_gives_a_range(tmp_path):
    path = synthetic.island_skewed(str(tmp_path))
    s = island_sides(path)["bottom"]
    assert (round(s["min"], 3), round(s["max"], 3), s["parallel"]) == (1.0, 1.75, False)
    assert s["short"] == 'bottom 1"–1 3/4" (cabinet line not parallel)'
    (note,) = findings(path, "R1", "NOTE")
    assert 'Bottom side (69"): 1"–1 3/4" (1.000–1.750); the cabinet line is not parallel to this edge.' in note.lines


def test_an_island_side_with_no_cabinet_line_is_asked_about(tmp_path):
    """A CRITICAL up to 0.49: an island's side has no wall behind it whose distance could prove that nothing was added (Task 84)."""
    path = synthetic.island_open_side(str(tmp_path))
    assert [(f.severity, f.title) for f in tc.run(path)["findings"] if f.rule == "R1" and f.severity in ("CRITICAL", "WARNING", "CHECK")] == [
        ("WARNING", "no cabinet line on the back: was the overhang added?")]
    assert island_sides(path)["top"]["min"] is None and island_sides(path)["top"]["short"] == "top: no cabinet line"


# ---------------------------------------------------------------------------- Task 81: a closed box longer than 48" is the cabinet
def asked_of(res):
    return [f"{f.severity} {f.rule} {f.title}" for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK")]


@pytest.mark.parametrize("turned", [False, True])
@pytest.mark.parametrize("color", ["blue", "black"])
def test_a_box_longer_than_48_inches_is_the_cabinet_under_the_top(tmp_path, color, turned):
    """The shop, 2026-12-24: "the biggest sink cabinet I saw was mauybe 48" so bigger than thant it is definitely a cabinet line". 1/4" over his
    48" still counts as a sink's. No EMG sink is read into a longer one, and with it the drawing says what it says with no box."""
    bare = tc.run(synthetic.boxed_run(str(tmp_path), color=None, turned=turned))
    assert "Sink" not in {r["row"] for r in tc.checklist(bare)}
    for wide, sink in ((47.0, 'EMG sink · box 47"'), (48.125, 'EMG sink · box 48 1/8"'), (49.0, None)):
        res = tc.run(synthetic.boxed_run(str(tmp_path), wide, color, turned))
        (p,) = res["pieces"]
        rest = {r["row"]: r["value"] for r in tc.checklist(res)}
        assert rest.pop("Sink", None) == sink and rest == {r["row"]: r["value"] for r in tc.checklist(bare)}
        assert [cab["color"] for cab in p.sink_cabinets] == [color] * bool(sink) and len(p.cabinet_lines) == (2 if sink else 6)
        assert bool(p.sink_boxes) == (color == "blue" and bool(sink)) and asked_of(res) == asked_of(bare)
        assert len(tc.facts(res)["pieces"][0]["sink_boxes"]) == bool(sink)                       # nor does the CNC check get one


def test_a_cabinet_drawn_blue_is_read_as_one_drawn_black(tmp_path):
    """An island with nothing cut out of it (the shop: "[the templater] just confused the colors ... There should be no warning"): its overhang
    is measured from the blue box, and nothing is said of the color."""
    blue, black = (tc.run(synthetic.island_cabinet(folder, color)) for color in ("blue", "black") for folder in [str(tmp_path / color)] if not os.makedirs(folder))
    assert {r["row"]: r["value"] for r in tc.checklist(blue)} == {"Island overhang": '1 1/2"', "Corners": "radius where needed"}
    assert asked_of(blue) == [] and not tc.sink_cabinets(blue["survey"]) and [s["short"] for s in blue["islands"][0]["sides"]] == \
        ['bottom 1 1/2"', 'right 1 1/2"', 'top 1 1/2"', 'left 1 1/2"']
    assert tc.report(blue) == tc.report(black) and tc.checklist(blue) == tc.checklist(black)


def test_the_outline_of_a_cabinet_round_two_sinks_is_no_sinks_cabinet(tmp_path):
    """A vanity's cabinet, 58" long, drawn as one blue box round both cut-outs: no sink is judged against its panels or its middle."""
    top = dict(pts=[(0, 0), (60, 0), (60, 22), (0, 22)], colors="ggrg", radius={0: 0.25, 1: 0.25}, boxes=[(1, 1.5, 58, 19)],
               sinks=[(6, 4, 17, 12.5, 1.75), (37, 4, 17, 12.5, 1.75)])
    res = tc.run(synthetic.shaped(str(tmp_path), [top], name="demo - vanity"))
    assert {r["row"]: r["value"] for r in tc.checklist(res)} == {"Front overhang": '1 1/2"', "Exposed end": '1"', "Corners": "radius where needed"}
    assert res["centers"] == [] and [x.split(":")[0] for x in asked_of(res) if " R4 " not in x] == ["CHECK R3 Please advise the sink lip"] * 2


def test_a_line_of_the_cabinets_box_counts_for_the_top_it_lies_in(tmp_path):
    """One box from a top into the next one, 1/2" beside it: neither has a sink's box."""
    tops = [dict(pts=[(0, 0), (120, 0), (120, 25.5), (0, 25.5)], colors="ggrr", boxes=[(1, 1.5, 168, 23)]),
            dict(pts=[(120.5, 0), (170, 0), (170, 25.5), (120.5, 25.5)], colors="ggrr")]
    first, second = tc.run(synthetic.shaped(str(tmp_path), tops))["pieces"]
    assert (len(first.cabinet_lines), len(second.cabinet_lines)) == (3, 1) and not first.sink_boxes + second.sink_boxes + first.sink_cabinets


def test_no_area_name_with_a_sink_and_kitchen_depth_is_a_kitchen(tmp_path):
    res = tc.run(synthetic.no_area(str(tmp_path)))
    assert res["job"]["area"] == "" and res["job"]["type"] == "kitchen" and res["job"]["guessed"]
    r1 = [f for f in res["findings"] if f.rule == "R1"]
    assert ("NOTE", "job type guessed: kitchen (no area name in the file name)") in [(f.severity, f.title) for f in r1]
    assert not [f for f in r1 if "not known" in f.title]
    assert "type: kitchen (guessed)" in tc.report(res).splitlines()[0]
    assert tc.to_dict(res)["job"]["type_guessed"] is True


def test_a_job_whose_type_nothing_gives_goes_by_the_kitchens_numbers(tmp_path):
    """No area in the file's name, or one the agent does not know: a note in the full report, no question in the email (Task 84)."""
    for path, why in ((synthetic.no_area(str(tmp_path), depth=22.0), "no area name in the file name"),
                      (synthetic.kitchen_run(str(tmp_path), name="demo - mil suite"), 'the area "mil suite" is not one the agent knows')):
        res = tc.run(path)
        assert res["job"]["type"] is None and not res["job"]["guessed"]
        r1 = [(f.severity, f.piece, f.title) for f in res["findings"] if f.rule == "R1" and f.severity != "INFO"]
        assert r1 == [("NOTE", "job", f"job type not known ({why})")]


def test_islands_in_the_json_and_the_report(tmp_path):
    data = tc.to_dict(tc.run(synthetic.island_offset(str(tmp_path))))
    (isl,) = data["islands"]
    assert isl["piece"] == '70" top' and len(isl["sides"]) == 4
    assert set(isl["sides"][0]) >= {"side", "min", "max", "seating", "parallel"}
    assert __import__("json").dumps(data)
    section = data["report"].split("ISLAND OVERHANG", 1)[1].split("\n\n", 1)[0]
    assert section.count("\n  ") == 4 and "seating side" in section
    assert data["report"].index("GREEN EDGES") < data["report"].index("ISLAND OVERHANG") < data["report"].index("RED EDGES - walls")
    assert tc.to_dict(tc.run(synthetic.vanity(str(tmp_path))))["islands"] == []


def test_square_corners(tmp_path):
    """A square polished outside corner needs a radius. The wall jog's corners (red meets red) never get a warning,
    inside or outside (the shop, 2026-12-07)."""
    path = synthetic.square_corners(str(tmp_path))
    warn = findings(path, "R6", "WARNING")
    assert [f.title for f in warn] == ["square outside corner, no radius"]
    res = tc.run(path)
    jog = [c for c in res["corners"] if c["colors"] == ("red", "red")]
    assert {c["stone"] for c in jog} == {"inside", "outside"} and {c["verdict"] for c in jog} == {"wall"}
    assert not findings(path, "R6", "CHECK")


def test_corner_between_walls_is_not_flagged(tmp_path):
    path = synthetic.square_corners(str(tmp_path))
    res = tc.run(path)
    walls = [c for c in res["corners"] if c["verdict"] == "wall"]
    assert len(walls) >= 2


def test_a_black_corner_between_two_green_edges_reads_as_green(tmp_path):
    """The shop (2026-12-07): "disregard that green lines are interrupted with black". No question, it counts as polish,
    and the black arc is the corner's radius."""
    path = synthetic.vanity(str(tmp_path), black_corner=True)
    res = tc.run(path)
    assert not [f for f in res["findings"] if f.severity == "CHECK" and f.rule in ("R0", "R5")], titles(res["findings"])
    (info,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "INFO"]
    assert info.title == "drawn black between two green edges: read as green"
    plain = tc.run(synthetic.vanity(str(tmp_path), name="demo - vanity plain"))
    assert round(res["polish"]["total"], 3) == round(plain["polish"]["total"], 3)
    assert [c["verdict"] for c in res["corners"] if c["colors"] == ("green", "green")] == ["radius"]
    assert len(res["data"]["greened"]) == 1 and len(res["data"]["bridged"]) == 1


def test_open_outline_is_reported_not_crashed(tmp_path):
    path = synthetic.open_outline(str(tmp_path))
    assert [f.title for f in findings(path, "R0", "CRITICAL")] == ["the top was not checked: its outline does not close"]       # Task 83


# ---------------------------------------------------------------------------- R2: uneven wall (limits set 2026-12-04)
def r2_of(path):
    return [(f.severity, f.title) for f in findings(path, "R2")]


def test_a_straight_square_wall_is_not_mentioned(tmp_path):
    assert r2_of(synthetic.uneven_wall(str(tmp_path))) == []


@pytest.mark.parametrize("kw,level", [
    (dict(square=15 / 32), "NOTE"), (dict(square=1 / 2), "WARNING"),       # not parallel to the front: warning at 1/2"
    (dict(gap=11 / 32), "NOTE"), (dict(gap=3 / 8), "WARNING"),             # straight-cut gap: warning at 3/8"
    (dict(bump=3 / 16), "NOTE"), (dict(bump=7 / 32), "WARNING"),           # bump inside 6": warning at 7/32"
    (dict(square=1 / 8), "NOTE"), (dict(square=3 / 32), None),             # a note from 1/8"; below that, not mentioned
])
def test_wall_limits(tmp_path, kw, level):
    want = [(level, 'back wall (60" long) is uneven')] if level else []
    assert r2_of(synthetic.uneven_wall(str(tmp_path), **kw)) == want


def test_wall_warning_gives_its_numbers(tmp_path):
    (f,) = findings(synthetic.uneven_wall(str(tmp_path), square=0.5), "R2")
    assert f.lines == ['Not parallel to the front: the top is 1/2" (0.50) deeper at the right end than at the left end.']


def test_fireplace_job_skips_the_wall_rule(tmp_path):
    res = tc.run(synthetic.uneven_wall(str(tmp_path), square=1.0, gap=1.0, name="demo - hearth"))
    assert res["walls"] == []
    assert [(f.severity, f.title) for f in res["findings"] if f.rule == "R2"] == [("INFO", "walls not checked: a fireplace job has no splash")]


# ---------------------------------------------------------------------------- R5: polish where the wall ends
def returns(path):
    return [r for r in tc.run(path)["returns"]]


def test_vanity_return_is_measured_and_needs_no_cabinet_line(tmp_path):
    path = synthetic.vanity_return(str(tmp_path))
    res = tc.run(path)
    (r,) = res["returns"]
    assert (r["side"], r["onto"], r["color"], r["black"]) == ("left end", "front", "green", False)
    assert r["depth"] == pytest.approx(1.5, abs=0.01)
    assert r["straight"] == pytest.approx(1.25, abs=0.001) and r["corner"] == {"radius": pytest.approx(0.25)}
    assert r["red"] == pytest.approx(20.5, abs=0.001) and not r["wall_end_mark"]
    assert not any(row["side"].name == "left end" for row in res["rows"])            # R1 does not look at it
    assert not [f for f in res["findings"] if f.rule == "R1" and "left end" in (f.title + " ".join(f.lines)).lower()]
    (note,) = [f for f in res["findings"] if f.rule == "R5" and f.severity == "NOTE"]
    assert note.title == "polish where the wall ends"
    assert note.lines == ['Left end, at the front: polish 1 1/2" (1.500), made of 1 1/4" straight + 1/4" radius corner. '
                          'The wall (red) runs 20 1/2" before that.']
    info = [f for f in res["findings"] if f.rule == "R5" and f.severity == "INFO"][0]
    assert not any("part-way" in ln for ln in info.lines)                           # the old wording is gone


def test_bar_on_a_knee_wall(tmp_path):
    """Returns of 3, 3 and 1, a black return of about 1 matched to the right end, and no false 'overhang not added'."""
    path = synthetic.bar_knee_wall(str(tmp_path))
    res = tc.run(path)
    polished = sorted((r for r in res["returns"] if not r["black"]), key=lambda r: (r["side"], r["onto"]))
    assert [(r["side"], r["onto"], round(r["depth"], 3)) for r in polished] == [
        ("left edge", "top edge", 3.0), ("right edge", "bottom edge", 1.0), ("right edge", "top edge", 3.0)]
    assert [r["wall_end_mark"] for r in polished] == [False, False, True]          # the tick at the top right
    (black,) = [r for r in res["returns"] if r["black"]]
    assert black["depth"] == pytest.approx(1.0, abs=0.01) and black["corner"] == "black"
    assert black["match"] == "right edge, at the bottom edge"
    assert not [f for f in res["findings"] if f.severity == "CRITICAL"]
    (check,) = [f for f in res["findings"] if f.rule == "R5" and f.severity == "WARNING"]      # a WARNING since Task 60
    assert check.title == "part of an edge past the wall end is drawn black"
    assert 'If it is polished: polish 1" (1.000).' in check.lines[0]
    assert 'Likely the same as the right edge, at the bottom edge, which is polished 1" (1.000).' in check.lines[0]
    assert not [f for f in res["findings"] if f.rule == "R0"]                       # asked once, under R5, not twice
    roles = {(s.name, round(s.chord, 2)): s.role for p in res["pieces"] for s in p.sides if s.color == "green"}
    assert roles[("left edge", 2.75)] == roles[("right edge", 2.75)] == "return"


def test_square_return(tmp_path):
    res = tc.run(synthetic.vanity_return(str(tmp_path), square=True))
    (r,) = res["returns"]
    assert r["corner"] == "square" and r["depth"] == pytest.approx(r["straight"]) == pytest.approx(1.5)
    assert any(f.title == "square outside corner, no radius" for f in res["findings"] if f.rule == "R6")


def test_yellow_return_is_flat_polish(tmp_path):
    res = tc.run(synthetic.vanity_return(str(tmp_path), color=synthetic.Y))
    (r,) = res["returns"]
    assert r["color"] == "yellow"
    (note,) = [f for f in res["findings"] if f.rule == "R5" and f.severity == "NOTE"]
    assert note.lines[0].startswith('Left end, at the front: flat polish 1 1/2" (1.500)')
    assert tc.to_dict(res)["polish_returns"][0]["short"] == '1 1/2" (flat polish)'


def test_returns_in_the_json_and_the_text_report(tmp_path):
    res = tc.run(synthetic.bar_knee_wall(str(tmp_path)))
    data = tc.to_dict(res)
    assert len(data["polish_returns"]) == 4
    one = data["polish_returns"][0]
    assert set(one) == {"piece", "side", "onto", "color", "straight", "corner", "corner_r", "depth", "after", "red", "wall_end_mark",
                        "point", "black", "match", "match_depth", "short"} and one["after"] == "red"      # the color before it (Task 86)
    assert __import__("json").dumps(data)                                           # plain data only
    section = data["report"].split("POLISH WHERE THE WALL ENDS", 1)[1].split("\n\n", 1)[0]
    assert section.count("\n  ") == 4 and "BLACK" in section and "likely as the right edge, at the bottom edge" in section
    plain = tc.to_dict(tc.run(synthetic.vanity(str(tmp_path))))
    assert plain["polish_returns"] == []
    assert "POLISH WHERE THE WALL ENDS" in plain["report"] and plain["report"].split("POLISH WHERE THE WALL ENDS", 1)[1].split("\n")[1] == "  none"


@pytest.mark.parametrize("name,kind", [
    ("jane doe - master", "vanity"), ("jane doe - drybar", "bar"), ("jane doe - perimeter", "kitchen"),
    ("jane doe - hearth", "fireplace"), ("jane doe - mil suite", None),
    ("jane doe - kitchen dry bar", "bar"), ("jane doe - kitchen bar top", "bar"), ("jane doe - kitchen bar", "bar"),   # a bar word wins
    ("jane doe - wet bar", "bar"), ("jane doe - kitchen", "kitchen"), ("jane doe - barn bath", "vanity"),
    ("jane doe - full height", "splash"), ("jane doe - Kitchen Full-Height", "splash"), ("jane doe - fh", "splash"),
    ("jane doe - tall splash", "splash"), ("jane doe - backsplash", "splash"), ("jane doe - kitchen splash", "kitchen"),
])
def test_job_type_from_file_name(name, kind):
    assert tc.job_from_filename(f"{name}_Exploded View.dxf")["type"] == kind


def test_templater_name_comes_from_the_environment(tmp_path):
    assert tc.TEMPLATER in ("the templater", os.environ.get("TEMPLATER_NAME"))


# ---------------------------------------------------------------------------- R3f: does the sink fit between the panels?
# a vanity's sink: since Task 85 (2026-12-26) a customer's undermount sink in a kitchen has a rule of its own, tests/test_sink_panels.py
VANITY_SINK = "demo - vanity sink"


def sink_fit_of(path, email=None):
    res = tc.run(path, email)
    (fit,) = [r["fit"] for r in res["survey"] if r.get("fit")]        # one sink: the outline is not a second cabinet
    return res, fit, [f for f in res["findings"] if f.rule == "R3" and (f.title.startswith("sink") or "for the anchors" in f.title)]


def test_sink_with_room_on_each_side_gives_no_fit_finding(tmp_path):
    res, fit, fs = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1))
    assert not fs, titles(fs)
    assert (fit["how"], round(fit["sink"], 3), round(fit["left"], 3), round(fit["right"], 3)) == ("outline", 28.0, 3.0, 3.0)
    (cab,) = tc.sink_cabinets(res["survey"])
    assert cab["short"] == '34" wide × 21 3/4" deep (72" top, customer\'s sink), sink 28" (6" spare)'
    assert cab["fit"]["installers"] is False
    (r3,) = [f for f in res["findings"] if f.rule == "R3" and not f.title.startswith("cut-out setbacks") and "(R3w)" not in f.title]
    assert r3.severity == "INFO" and "Sink outline drawn round the cut-out, 1\" past it" in " ".join(r3.lines)


def test_sink_that_barely_fits_carries_the_installers_line(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27.25, lip=1, shift=0.125, name=VANITY_SINK))
    assert f.severity == "WARNING" and f.title == 'sink barely fits between the cabinet panels: 1/4" free on the right'
    assert f.lines[-1] == tc.INSTALLERS_LINE == "Installers: put the sink in the cabinet before the countertop goes on."
    assert f.at == pytest.approx((35.125, 13.0))                                       # the sink


def test_sink_past_a_panel_line_says_how_far_to_move_the_cut_out(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1, shift=3.5, name=VANITY_SINK))
    assert f.severity == "WARNING"
    assert f.title == 'sink runs 1/2" past the right panel line: the cut-out must move 3 1/2" left to centre it'
    assert 'on the right the sink runs 1/2" (0.500) past the panel line' in f.lines[1]
    assert tc.INSTALLERS_LINE not in f.lines                                          # 3" a side once it is centred


def test_sink_wider_than_the_space_is_critical(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=29, lip=1))
    assert f.severity == "CRITICAL" and f.title == 'sink does not fit between the cabinet panels: 1" too wide'
    assert round(fit["spare"], 3) == -1.0


def test_sink_size_not_known_and_the_cut_out_near_a_panel_is_asked(tmp_path):
    _, fit, (f, off) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27, lip=None, shift=0.5, name=VANITY_SINK))
    assert fit["sink"] is None
    assert f.severity == "CHECK" and f.title == "sink's outer size not known, and the cut-out is 1\" from the right panel"
    assert off.severity == "WARNING" and off.title == 'sink center is 1/2" right of the middle of the sink cabinet'      # R3c (Task 80)
    _, _, fs = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=34, cut=27, lip=None, name=VANITY_SINK))   # 3 1/2" a side: nothing to ask
    assert not fs, titles(fs)


def test_the_lip_stated_in_the_email_gives_the_sink_size_with_the_reveal(tmp_path):
    # no sink line drawn: the cut-out has the usual 1/8" reveal in it, so the rim is the cut-out + 1/8" + the lip a side
    res, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27, lip=None, name=VANITY_SINK), "Customer's sink, lip 1 1/4 inch.")
    assert fit["how"] == "lip in the email" and round(fit["sink"], 3) == 29.75 and fit["reveal"] == 0.125
    assert f.severity == "WARNING" and f.lines[-1] == tc.INSTALLERS_LINE
    assert ('Sink 29 3/4" side to side (29.750), the cut-out 27" + 1/8" reveal + 1 1/4" lip each side (no sink line drawn: '
            'the usual 1/8" reveal counted; the lip stated in the email)') in f.lines[0]
    (cab,) = tc.sink_cabinets(res["survey"])
    assert cab["short"].endswith('sink 29 3/4" (cut-out + 1/8" reveal + 1 1/4" lip each side; 1/4" spare)')
    (r3,) = [x for x in res["findings"] if x.title.startswith("customer's sink")]
    assert r3.title == 'customer\'s sink: lip size found; reveal not drawn: counted as the usual 1/8"'


def test_a_drawn_sink_line_is_used_instead_of_the_reveal(tmp_path):
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=27, lip=None, sink_line=0.25)
    res, fit, _ = sink_fit_of(path, "Customer's sink, lip 3/4 inch.")
    assert fit["how"] == "lip in the email" and fit["reveal"] == 0.0 and round(fit["over"], 3) == 0.25
    assert round(fit["sink"], 3) == 29.0                                              # 27 + 2 x (1/4" drawn + 3/4" lip)


def test_a_corner_sink_at_45_degrees_like_the_reference_case(tmp_path):
    """30" between the panels, a 29 7/8" sink 1 1/8" outside the cut-out, the cut-out 31/32" right of the centre."""
    res, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27.625, lip=1.125, shift=0.96875, angle=45, name=VANITY_SINK))
    assert f.severity == "WARNING"
    assert f.title == 'sink runs 29/32" past the right panel line: the cut-out must move 31/32" left to centre it'
    assert 'Spare 1/8" in total (0.125): 1/16" a side when centred.' in f.lines[0]
    assert f.lines[1].startswith('As drawn: 1 1/32" (1.031) free on the left; on the right the sink runs 29/32" (0.906)')
    assert f.lines[-1] == tc.INSTALLERS_LINE
    (cab,) = tc.sink_cabinets(res["survey"])
    assert cab["short"].endswith(', sink 29 7/8" (1/8" spare)') and cab["fit"]["installers"] is True
    (r3,) = [x for x in res["findings"] if x.rule == "R3" and x.title.startswith("customer's sink")]
    assert r3.severity == "INFO" and 'Cut line 27 5/8" x 16", drawn on site' in r3.lines[1]     # measured along the box


def test_notes_on_the_drawing_come_through_word_for_word(tmp_path):
    res = tc.run(synthetic.sink_fit(str(tmp_path), note=True, angle=45))
    assert res["notes"] == ["Put the sink in the cabinet / Before countertops"]
    text = tc.report(res)
    assert 'NOTES ON THE DRAWING   (word for word)\n  "Put the sink in the cabinet / Before countertops"' in text
    assert tc.to_dict(res)["notes"] == res["notes"]
    plain = tc.run(synthetic.vanity(str(tmp_path)))
    assert plain["notes"] == [] and "NOTES ON THE DRAWING" not in tc.report(plain)


def test_dimension_labels_piece_labels_and_lip_notes_are_not_notes():
    def t(text, y, layer="External"):
        return dict(text=text, plain=text, p=(0.0, y), rot=0.0, h=1.0, layer=layer)
    data = dict(texts=[t("25 1/2", 0, "Dimensions"), t('R 1/2"', 10), t("A", 20), t('sink lip 1"', 30), t("3/8 in bevel", 40),
                       t("Bracket", 60), t("Bracket", 80)])
    assert tc.drawing_notes(data) == ["3/8 in bevel", "Bracket", "Bracket"]


# ---------------------------------------------------------------------------- R0: seams and loose stubs (2026-12-04)
def test_a_red_seam_across_a_top_is_left_out_and_reported(tmp_path):
    res = tc.run(synthetic.seam_top(str(tmp_path)))
    assert [p.kind for p in res["pieces"]] == ["top"] and not res["open_chains"]
    assert not [f for f in res["findings"] if f.rule == "R0" and f.severity in ("CRITICAL", "WARNING", "CHECK")]
    (sm,) = res["seams"]
    assert round(sm["length"], 3) == 25.5 and sm["crosses"] == ['the cooktop cut-out (30" × 20")', "the cooktop box"]
    (info,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "INFO"]
    assert info.title == "seams: 1: left piece | right piece"            # Task 71: the pieces the seam makes
    assert info.lines[0] == ('Seam 25 1/2" (25.500) long, from the back (red, 96") to the front (green, 95 3/4"), '
                             'across the cooktop cut-out (30" × 20") and the cooktop box.')
    assert info.lines[1].startswith('The pieces after the seams: 48" × 25 1/2" left piece; 48" × 25 1/2" right piece. Each is checked on its own')
    j = tc.to_dict(res)["seams"]
    assert j == [dict(piece='96" top', length=25.5, crosses=sm["crosses"], short=0.0, short_of=None, between=["left piece", "right piece"],
                      text='96" top: 25 1/2" across the cooktop cut-out and the cooktop box',
                      post='96" top: across the cooktop cut-out and the cooktop box')]             # no size of a piece (Task 76)


def test_a_seam_that_stops_short_of_the_edge_is_asked_about(tmp_path):
    res = tc.run(synthetic.seam_top(str(tmp_path), short=0.6875))
    assert [p.kind for p in res["pieces"]] == ["top"]
    (chk,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "CHECK"]
    assert chk.title == 'seam stops 11/16" short of the front'
    assert '11/16" (0.688) short of the front (green, 95 3/4")' in chk.lines[0]
    assert tc.to_dict(res)["seams"][0]["short"] == 0.688


def test_a_real_red_edge_is_not_a_seam(tmp_path):
    """An open outline whose red lines all run along it: nothing is taken for a seam, the outline stays open."""
    res = tc.run(synthetic.open_outline(str(tmp_path)))
    assert res["seams"] == [] and not res["data"]["stubs"]
    assert [f for f in res["findings"] if f.rule == "R0" and f.severity == "CRITICAL"]


def test_a_loose_stub_is_left_out_and_noted(tmp_path):
    res = tc.run(synthetic.seam_top(str(tmp_path), stub=True))
    assert [p.kind for p in res["pieces"]] == ["top"] and not res["open_chains"] and len(res["seams"]) == 1
    (note,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "NOTE"]
    assert note.title == 'loose 3/16" green stub left out of the outline'
    assert not [f for f in res["findings"] if f.rule == "R0" and f.severity in ("CRITICAL", "WARNING")]


# ---------------------------------------------------------------------------- R1: one cabinet line behind several edges
def test_one_long_cabinet_line_behind_a_stepped_front(tmp_path):
    res = tc.run(synthetic.stepped_front(str(tmp_path)))
    assert not [f for f in res["findings"] if f.rule == "R1" and f.severity == "CRITICAL"], titles(res["findings"])
    fronts = [r for r in res["rows"] if r["role"] == "front"]
    assert len(fronts) == 3 and all(r["cab"] and r["cab_cover"] >= 0.5 for r in fronts)
    assert all(round(r["cab"][1], 3) == round(r["cab"][2], 3) == 1.5 for r in fronts)


# ---------------------------------------------------------------------------- R3: cooktops, R3s: setbacks
def setback(path):
    res = tc.run(path)
    (r,) = res["setbacks"]
    return res, r, tc.setback_line(r)


def test_setbacks_of_a_square_cut_out(tmp_path):
    res, r, line = setback(synthetic.cutout(str(tmp_path), "square"))
    assert line == ('Sink cut-out 30" × 16": front 4" (4.000) to the finished edge; back 5 1/2" (5.500) to the wall '
                    '(R3w: at least 5 1/2", kitchen, stone splash assumed).')
    (f,) = [f for f in res["findings"] if f.title.startswith("cut-out setbacks (R3s)")]
    assert f.severity == "INFO" and f.lines[0] == line
    j = tc.to_dict(res)["setbacks"][0]
    assert j["front"]["min"] == j["front"]["max"] == 4.0 and j["back"]["to"] == "wall"
    assert j["short"] == '72" top, sink cut-out: front 4", back 5 1/2"'


def test_setbacks_of_a_cut_out_not_parallel_to_the_front(tmp_path):
    _, r, line = setback(synthetic.cutout(str(tmp_path), "skew"))
    assert ('front 4" (left end, 4.000) to 4 1/4" (right end, 4.250) to the finished edge; '
            'back 5 1/4" (right end, 5.250) to 5 1/2" (left end, 5.500) to the wall (R3w: under 5 1/2", kitchen, stone splash assumed).') in line
    assert tc.setback_post(r) == '72" top, sink cut-out: front 4" (left) to 4 1/4" (right), back 5 1/4" (right) to 5 1/2" (left)'


def test_setbacks_are_taken_from_the_straight_side_not_the_corner_radius(tmp_path):
    _, r, line = setback(synthetic.cutout(str(tmp_path), "radius"))
    assert line == ('Sink cut-out 13" × 15": front 4 1/2" (4.500) to the finished edge; back 6" (6.000) to the wall '
                    '(R3w: at least 5 1/2", kitchen, stone splash assumed).')
    assert r["front"]["min"] == r["front"]["max"]


def test_setbacks_of_a_cut_out_turned_long_side_front_to_back(tmp_path):
    _, _, line = setback(synthetic.cutout(str(tmp_path), "turned"))
    assert line == ('Sink cut-out 13" × 17": front 4" (4.000) to the finished edge; back 4 1/2" (4.500) to the wall '
                    '(R3w: under 5 1/2", kitchen, stone splash assumed).')


def test_setbacks_on_an_island_go_to_both_edges(tmp_path):
    _, r, line = setback(synthetic.island_sink(str(tmp_path)))
    assert line == 'Sink cut-out 30" × 16": 6" (6.000) to the bottom edge, 18" (18.000) to the top edge.'
    assert tc.setback_post(r) == '80" top, sink cut-out: 6" to the bottom edge, 18" to the top edge'


def test_setbacks_of_an_empty_sink_box(tmp_path):
    """Toward the front the cabinet line lies between the box and the edge: the overhang from it, not the box's distance
    (Task 25); toward the wall nothing does: the box's distance, as before."""
    _, r, line = setback(synthetic.cutout(str(tmp_path), "box"))
    assert r["kind"] == "sink box"
    assert line == ('Sink box (no cut-out drawn) 30" × 21 3/4": overhang 1 1/2" (1.500) from the cabinet line to the finished edge; '
                    'back 1 1/2" (1.500) to the wall.')


def test_a_red_cut_out_in_a_box_is_a_cooktop_not_a_sink(tmp_path):
    res, r, line = setback(synthetic.cutout(str(tmp_path), "cooktop"))
    assert line.startswith('Cooktop cut-out 30" × 21": front 2 1/2" (2.500)')
    (ck,) = res["cooktops"]
    assert [c for c in res["pieces"][0].sink_cabinets if c.get("cooktop")]
    assert tc.sink_cabinets(res["survey"]) == []                                         # not in the post's sink cabinet lines
    assert not [f for f in res["findings"] if f.rule == "R3" and ("empty" in f.title or "sink" in f.title)]
    (info,) = [f for f in res["findings"] if f.title == "cooktop box: the red cut-out inside it is the cooktop"]
    assert 'with the cooktop cut-out (30" × 21") inside' in info.lines[0]
    assert {c["cutout"] for c in res["corners"] if c["where"] == "cut-out"} == {"cooktop cut-out"}
    assert "cooktop box: red cooktop cut-out" in tc.report(res)


def test_reports_without_cut_outs_or_seams_have_no_new_sections(tmp_path):
    text = tc.report(tc.run(synthetic.vanity(str(tmp_path))))
    assert "SETBACKS" not in text and "SEAMS" not in text


# ---------------------------------------------------------------------------- Task 12 (the shop's notes of 2026-12-07)
def test_splash_heights_are_listed(tmp_path):
    res = tc.run(synthetic.kitchen_splash(str(tmp_path)))
    assert tc.to_dict(res)["splashes"] == [dict(piece='60" x 4" splash', length=60.0, height=4.0, short='60" × 4"')]
    assert tc.to_dict(tc.run(synthetic.vanity(str(tmp_path))))["splashes"] == []


@pytest.mark.parametrize("cut,level,installers", [
    (26.4375, None, False),          # 25/32" free a side: nothing
    (26.75, "WARNING", False),       # 5/8": a warning, the room for the anchors
    (27.25, "WARNING", True),        # 3/8": the same, and the sink goes in first
])
def test_room_for_the_sink_anchors(tmp_path, cut, level, installers):
    res, fit, fs = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=cut, lip=1, name=VANITY_SINK))
    assert (fit["level"], fit["installers"]) == (level, installers)
    if level is None:
        assert not fs
        return
    (f,) = fs
    free = tc.inch(fit["left"], 32)
    assert f"Installers: room for the sink anchors {free} on the left and {free} on the right" in " ".join(f.lines)
    assert (tc.INSTALLERS_LINE in f.lines) is installers
    if not installers:
        assert f.title == f'under 3/4" beside the sink for the anchors: 5/8" free on the left'


def test_a_round_corner_between_two_red_edges_is_asked(tmp_path):
    res = tc.run(synthetic.square_corners(str(tmp_path), jog_radius=0.25))
    (chk,) = [f for f in res["findings"] if f.rule == "R6" and f.severity == "CHECK"]
    assert chk.title == "corner against a wall or panel drawn round: should it be sharp?"
    assert "a 1/4\" radius between two red (unfinished) edges" in chk.lines[0]
    assert [f.title for f in res["findings"] if f.rule == "R6" and f.severity == "WARNING"] == ["square outside corner, no radius"]


def test_range_opening_at_three_points(tmp_path):
    res = tc.run(synthetic.range_pair(str(tmp_path)))
    (r,) = res["ranges"]
    assert [round(v, 3) for v in r["values"]] == [30.0, 30.0, 30.0] and r["names"] == ("the back", "the middle", "the front")
    (info,) = [f for f in res["findings"] if f.rule == "R7"]
    assert info.severity == "INFO" and info.title == 'range opening: 30" at the back, 30" in the middle, 30" at the front (a 30" range)'
    j = tc.to_dict(res)["range_openings"][0]
    assert j["short"] == '30" at the back, 30" in the middle, 30" at the front (a 30" range)'
    assert j["range_width"] == 30 and j["narrow"] is False


def test_a_tapered_range_opening_is_asked(tmp_path):
    res = tc.run(synthetic.range_pair(str(tmp_path), taper=0.25))
    (r,) = res["ranges"]
    back, middle, front = r["values"]
    assert front < middle < back and round(back - front, 2) == round(0.25 * 23.5 / 25.5, 2)
    (chk,) = [f for f in res["findings"] if f.rule == "R7" and f.severity == "CHECK"]
    assert chk.title.startswith('range opening is 30" at one end')


def test_tops_far_apart_are_not_a_range_opening(tmp_path):
    res = tc.run(synthetic.range_pair(str(tmp_path), gap=80.0))
    assert res["ranges"] == [] and not [f for f in res["findings"] if f.rule == "R7"]


@pytest.mark.parametrize("gap,size,severity", [
    (0.05, '1/16"', "INFO"), (0.0625, '1/16"', "INFO"), (0.08, '3/32"', "INFO"), (0.1, '3/32"', "INFO"), (0.125, '1/8"', "INFO"),
    (0.14, '1/8"', "INFO"),                                                                          # it reads 1/8"
    (0.035, '1/32"', "WARNING"), (0.142, '5/32"', "WARNING"), (0.2, '3/16"', "WARNING"), (0.24, '1/4"', "WARNING"),
])
def test_an_installation_gap_from_one_sixteenth_to_one_eighth_is_fine(tmp_path, gap, size, severity):
    """The shop, 2026-12-23, to "any wall gap from 1/16" to 1/8" is fine": "I agree". One number everywhere, to the nearest
    1/32": what it reads is what counts."""
    res = tc.run(synthetic.wall_gap(str(tmp_path), gap))
    (f,) = [f for f in res["findings"] if f.rule == "R4" and "back" in f.title]
    assert f.severity == severity
    ticks = [r["value"] for r in tc.checklist(res) if r["row"] == "Installation gap"]
    if severity == "INFO":
        assert f.title == f"installation gap: {size} on the back" and ticks == [size]
        (g,) = tc.to_dict(res)["install_gaps"]
        assert (g["piece"], g["size"], g["edges"], g["short"]) == ('60" top', size, ["back"], f'{size} on the 60" top (back)')
    else:
        assert f.title == f'installation gap on the back is {size}, should be 1/16" to 1/8"' and ticks == []
        assert f.email == dict(row="Installation gap", note=f'**{size}** · should be 1/16" to 1/8"', edge="back", many=None)
        assert tc.to_dict(res)["install_gaps"] == []


@pytest.mark.parametrize("gap", [0.0, 0.02])
def test_a_red_line_on_the_black_line_of_a_top_has_no_installation_gap(tmp_path, gap):
    res = tc.run(synthetic.wall_gap(str(tmp_path), gap))
    (f,) = [f for f in res["findings"] if f.rule == "R4" and "on the back" in f.title and not asks_the_gap(f)]
    assert (f.severity, f.title) == ("WARNING", "no installation gap on the back: the red line is on the black wall line")
    assert f.email["note"] == '**none**: red on the black line · should be 1/16" to 1/8"'


def test_every_wall_with_only_a_red_line_is_a_warning_of_its_own(tmp_path):
    """The shop, 2026-12-23: "if there is no black line but only red then it must be a warning (not ctirical) asking if 1/16 or
    1/8 or any gap was added", and "should be a separate note about installation gap for right wall". A step under 6" goes with
    the longer wall beside it."""
    res = tc.run(synthetic.square_corners(str(tmp_path)))                    # walls 30", a 3 1/2" step, 30", and 22" at the left
    asked = [f for f in res["findings"] if f.rule == "R4" and f.severity != "INFO"]
    assert [(f.severity, f.email["edge"]) for f in asked] == [("WARNING", "top edge"), ("WARNING", "top edge"), ("WARNING", "left edge")]
    assert all(asks_the_gap(f) and f.at is not None for f in asked) and len({f.at for f in asked}) == 3
    assert asked[2].title == 'only a red line on the left edge, no black wall line: was an installation gap added, 1/16" or 1/8"?'
    assert asked[2].email == dict(row="Installation gap", note='no black line. Added: 1/16", 1/8" or none?', edge="left edge", asks="gap",
                                  many='no black line on {walls}. Installation gap added: 1/16", 1/8" or none?')
    assert 'No black wall line either, each under 6": left edge (3 1/2").' in asked[0].lines + asked[1].lines
    assert not [r for r in tc.checklist(res) if r["row"] == "Installation gap"]                                 # nothing measured


def test_the_sizes_of_the_installation_gaps_run_from_small_to_large_each_once():
    assert tc.sizes_text([0.125, 0.0625, 0.09375, 0.0625]) == '1/16", 3/32" and 1/8"' and tc.sizes_text([0.125]) == '1/8"'
    assert [tc.gap_text(g) for g in (0.0, 0.03, 0.08, 0.1, 0.156)] == ["none", "none", '3/32"', '3/32"', '5/32"']


@pytest.mark.parametrize("height,shown", [(1.5, False), (1.9, True), (2.0, True), (4.0, True), (6.0, True), (6.125, True), (6.25, False), (8.0, False)])
def test_only_the_height_of_a_splash_from_2_to_6_inches_is_shown(height, shown):
    """The shop, 2026-12-23: "I only need to see how tall are splashes ( incase it is betwee 2-6 inches). If it is taller then
    omit"."""
    assert tc.splash_shown(height) is shown


def test_a_top_that_narrows_on_purpose_is_not_an_uneven_wall(tmp_path):
    res = tc.run(synthetic.wedge_bar(str(tmp_path)))
    assert not [f for f in res["findings"] if f.rule == "R2" and f.severity == "WARNING"], titles(res["findings"])
    (w,) = [w for w in res["walls"] if w.get("angled")]
    assert 50 < w["angled"] < 60 and w["square"] == 0.0 and w["bump"] < 0.01


def test_overhang_over_8_inches_is_shown(tmp_path):
    res = tc.run(synthetic.kitchen_run(str(tmp_path), front=12.0, name="demo - kitchen peninsula"))
    (b,) = [f for f in res["findings"] if f.rule == "R1b"]
    assert b.severity == "INFO" and b.title == 'overhang over 8": 12" on the front'
    assert not [f for f in res["findings"] if f.rule == "R1" and f.severity == "NOTE"]      # it takes the place of R1's note
    assert tc.to_dict(res)["big_overhangs"][0]["short"] == '12" on the 60" top (front)'
    assert [r["verdict"] for r in res["rows"] if r["role"] == "front"] == ["seating"]   # over 7": seating, any top (2026-12-11)
    assert [b["verdict"] for b in res["bigs"]] == ["seating"] and b.email is None


def test_an_island_side_over_8_inches_is_r1i_only(tmp_path):
    res = tc.run(synthetic.island_offset(str(tmp_path)))
    assert res["bigs"] == [] and not [f for f in res["findings"] if f.rule == "R1b"]
    assert any(s["seating"] for s in res["islands"][0]["sides"])


# ---------------------------------------------------------------------------- Task 13 (the shop's answers of 2026-12-09)
def r6(res, severity):
    return [f for f in res["findings"] if f.rule == "R6" and f.severity == severity]


def test_a_square_cornered_red_cut_out_is_a_cooktop_with_no_corner_warning(tmp_path):
    res = tc.run(synthetic.cutout(str(tmp_path), "cooktop29"))
    (lp,) = res["pieces"][0].inner_loops
    assert lp["kind"] == "cooktop"
    cut = [c for c in res["corners"] if c["where"] == "cut-out"]
    assert len(cut) == 4 and {c["verdict"] for c in cut} == {"red cut-out"} and {c["cutout"] for c in cut} == {"cooktop cut-out"}
    assert not r6(res, "WARNING") and not r6(res, "CHECK"), titles(res["findings"])
    (info,) = r6(res, "INFO")
    assert "4 square on a red cut-out" in info.title
    assert "Cooktop cut-out: 4 square corners. A red (unpolished) cut-out has no radius: none needed." in info.lines


def test_a_cooktop_drawn_with_rounded_corners_is_asked(tmp_path):
    res = tc.run(synthetic.cutout(str(tmp_path), "cooktop_round"))
    assert res["pieces"][0].inner_loops[0]["kind"] == "cooktop" and res["cooktops"]
    (chk,) = r6(res, "CHECK")
    assert chk.title == "cooktop cut-out drawn with rounded corners: should be square"
    assert chk.lines[0].startswith('Cooktop cut-out 30" × 21": 4 corners drawn with a 1/2" radius.')
    assert not r6(res, "WARNING")


def test_a_small_red_cut_out_in_a_box_is_a_drop_in_sink(tmp_path):
    res = tc.run(synthetic.cutout(str(tmp_path), "dropin"), "lip not given")
    (lp,) = res["pieces"][0].inner_loops
    assert lp["kind"] == "drop-in" and res["cooktops"] == []
    (cab,) = tc.sink_cabinets(res["survey"])
    assert cab["short"] == '30" wide × 21 3/4" deep (72" top, drop-in sink, cut-out 18" × 16")'
    assert cab["fit"]["how"] == "drop-in" and cab["fit"]["level"] is None
    r3 = [f for f in res["findings"] if f.rule == "R3"]
    assert [f.severity for f in r3 if not f.title.startswith("cut-out setbacks")] == ["INFO"], titles(r3)
    assert 'drop-in sink: red cut-out 18" × 16"' in titles(r3)
    assert not [f for f in r3 if "lip" in f.title]
    assert not r6(res, "WARNING") and not r6(res, "CHECK")
    assert {c["cutout"] for c in res["corners"] if c["where"] == "cut-out"} == {"drop-in sink cut-out"}
    assert tc.setback_post(res["setbacks"][0]) == '72" top, drop-in sink cut-out: front 4", back 5 1/2"'


def test_a_drop_in_sink_wider_than_its_cabinet_is_critical_and_nothing_else(tmp_path):
    res = tc.run(synthetic.cutout(str(tmp_path), "dropin", dropin=(20.0, 16.0), box=19.0))
    (f,) = [f for f in res["findings"] if f.rule == "R3" and f.severity != "INFO"]
    assert f.severity == "CRITICAL" and f.title == 'drop-in sink cut-out does not fit between the cabinet panels: 1" too wide'
    res = tc.run(synthetic.cutout(str(tmp_path), "dropin", dropin=(20.0, 16.0), box=20.5))    # 1/4" a side: fine for a drop-in
    assert not [f for f in res["findings"] if f.rule == "R3" and f.severity != "INFO"], titles(res["findings"])


def test_green_ends_inside_a_seating_overhang_are_not_a_missing_cabinet_line(tmp_path):
    res = tc.run(synthetic.seating_bar(str(tmp_path)))
    assert not [f for f in res["findings"] if f.severity == "CRITICAL"], titles(res["findings"])
    (end,) = [f for f in res["findings"] if f.rule == "R1" and f.title.startswith("end of")]
    assert end.severity == "INFO" and end.title == 'end of the 7" overhang, no cabinet behind it' and len(end.lines) == 2
    assert res["fixes"] == []
    (note,) = [f for f in res["findings"] if f.rule == "R1" and f.severity == "NOTE"]
    assert note.title == 'bottom edge overhang is 7"'


def test_green_ends_with_no_cabinet_line_behind_the_front_are_asked_about(tmp_path):
    """They are no end of an overhang (the front has none that is known): one question for the three."""
    res = tc.run(synthetic.seating_bar(str(tmp_path), front_line=False))
    (ask,) = [f for f in res["findings"] if f.rule == "R1" and f.severity in ("CRITICAL", "WARNING", "CHECK")]
    assert (ask.severity, ask.title) == ("WARNING", "no cabinet line on the bottom, right and left edges: was the overhang added?")
    assert len([ln for ln in ask.lines if "no black cabinet line" in ln]) == 3


def test_a_short_red_step_at_a_wall_end_is_not_judged(tmp_path):
    res = tc.run(synthetic.seating_bar(str(tmp_path), wall_lines=True))
    steps = [g for g in res["gaps"] if g.get("step")]
    assert len(steps) == 2 and all(round(g["length"], 3) == 1.25 for g in steps)
    assert not [f for f in res["findings"] if f.rule == "R4" and f.severity != "INFO"], titles(res["findings"])
    assert "step at the wall end (under 2\"): not judged" in tc.report(res)


@pytest.mark.parametrize("gap,width,narrow", [
    (29.8125, 30, True),             # 29 13/16": narrower than a 30" range needs
    (47.9375, 48, True),             # 47 15/16": a 48" range, 1/16" short
    (30.1875, 30, False),            # 30 3/16": a 30" range, nothing
])
def test_range_opening_against_the_standard_range_width(tmp_path, gap, width, narrow):
    res = tc.run(synthetic.range_pair(str(tmp_path), gap=gap))
    (r,) = res["ranges"]
    assert r["width"] == width and r["narrow"] is narrow
    (info,) = [f for f in res["findings"] if f.rule == "R7" and f.severity == "INFO"]
    assert info.title.endswith(f'(a {width}" range)')
    warn = [f for f in res["findings"] if f.rule == "R7" and f.severity == "WARNING"]
    if narrow:
        (w,) = warn
        assert w.title == f'range opening {tc.inch(gap)}: narrower than a {width}" range needs'
    else:
        assert not warn


# R8: fireplace jobs (the shop, 2026-12-09)
def test_a_hearth_has_no_radius_or_gap_check_and_gets_its_flat_edge_and_eased_polish(tmp_path):
    """Each end 1 1/2" flat (yellow) at the back, then 12" green; square corners. No word of the templater's about the
    edge: green is the eased, polished edge, as everywhere (Task 47)."""
    res = tc.run(synthetic.hearth(str(tmp_path)))
    assert res["job"]["type"] == "fireplace" and res["job"]["found"] == "file name"
    assert not [f for f in res["findings"] if f.rule in ("R4", "R6") and f.severity != "INFO"], titles(res["findings"])
    assert not [f for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK")], titles(res["findings"])
    assert {c["verdict"] for c in res["corners"]} == {"not judged"} and res["gaps"] == []
    (fe,) = res["fireplace"]
    assert fe["flat"] == pytest.approx(3.0) and fe["eased"] == pytest.approx(84.0) and fe["profiled"] == 0 and fe["profile"] is None
    assert sorted((f["edge"], f["length"], f["corner"]) for f in fe["flats"]) == [("left end", 1.5, "back"), ("right end", 1.5, "back")]
    assert all(x["marked"] for f in fe["flats"] for x in f["into"])             # the templater's ticks at the changes
    assert fe["short"] == 'Hearth 60": flat 1 1/2" at the back of each end; polish (eased) 84" (left end 12", front 60", right end 12")'
    assert [p.label for p in res["pieces"]] == ['60" hearth'] and fe["kind"] == "hearth" and fe["polish"] == pytest.approx(84.0)
    assert fe["heading"] == "Flat edge and polish"
    rows = tc.to_dict(res)["checklist"]
    assert {"row": "Polish", "value": 'eased 84"'} in rows and {"row": "Flat edge", "value": '1 1/2" each end'} in rows
    assert not [r for r in rows if r["row"] == "Edge profile"]
    (r8,) = [f for f in res["findings"] if f.rule == "R8" and f.piece != "job"]
    assert r8.title == 'flat edge 3", polish (eased) 84"'
    assert ('Right end: flat 1 1/2" (1.500) from the corner at the back, then polish (eased) 12" (12.000). '
            'A black line marks the change.') in r8.lines
    r5 = [ln for f in res["findings"] if f.rule == "R5" for ln in f.lines]
    assert 'Yellow (flat edge): 1 1/2" = 1.50 in, made of 1 1/2" straight.' in r5
    assert 'Green (eased and polished): 84" = 84.00 in, made of 12" straight + 60" straight + 12" straight.' in r5
    assert "bevel" not in tc.report(res).lower()                              # nothing says bevel, nothing assumes one


def test_a_surround_has_no_radius_or_gap_check_and_nothing_about_cabinet_lines(tmp_path):
    res = tc.run(synthetic.surround(str(tmp_path)))
    assert res["job"]["type"] == "fireplace"
    assert not [f for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK")], titles(res["findings"])
    assert res["rows"] == [] and res["islands"] == [] and res["gaps"] == []
    out = tc.report(res) + json.dumps(tc.to_dict(res))
    assert "cabinet line" not in out.lower()
    (fe,) = res["fireplace"]
    assert fe["surround"] and fe["outside"] == pytest.approx(130.0) and fe["opening"] == pytest.approx(94.0)
    # green on a surround is the plain polished edge: edge profiles are only done on a hearth (the shop, 2026-12-11)
    assert fe["short"] == 'Surround 50": polish 224" (130" outside, 94" round the opening)'
    assert fe["profiled"] == 0 and fe["flat"] == 0 and fe["flats"] == [] and fe["polish"] == pytest.approx(224.0)
    assert [p.label for p in res["pieces"]] == ['50" surround'] and fe["how"] == "the file is named for the surround"
    (r8,) = [f for f in res["findings"] if f.rule == "R8" and f.piece != "job"]
    assert r8.title == 'polish 224"' and r8.piece == '50" surround'
    assert 'Green (polish): 130" = 130.00 in' in " ".join(ln for f in res["findings"] if f.rule == "R5" for ln in f.lines)
    rows = tc.to_dict(res)["checklist"]
    assert {"row": "Polish", "value": '224"'} in rows and not [r for r in rows if r["row"] in ("Edge profile", "Flat edge")]


def test_a_file_with_no_area_name_is_a_fireplace_job_when_the_email_says_so(tmp_path):
    path = synthetic.hearth(str(tmp_path), name="demo")
    assert tc.run(path)["job"]["type"] is None                                  # a plain hearth shape alone says nothing
    res = tc.run(path, subject="Demo - fireplace")
    assert res["job"]["type"] == "fireplace" and res["job"]["found"] == "email subject"
    assert "type: fireplace (from the email subject)" in tc.report(res)
    assert any(f.rule == "R8" and f.title == "fireplace job, from the email subject" for f in res["findings"])
    assert not [f for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK")], titles(res["findings"])
    assert tc.run(path, "The hearth is ready to cut.")["job"]["found"] == "email text"
    assert tc.run(path, "Polish the tub surround all round.")["job"]["type"] is None       # a tub surround is not one
    assert tc.run(path, "The surrounding tile stays.")["job"]["type"] is None


def test_a_kitchen_whose_email_mentions_a_fireplace_stays_a_kitchen(tmp_path):
    email = "She decided not to do the fireplace surround."
    res = tc.run(synthetic.kitchen_run(str(tmp_path)), email, "Demo - fireplace")
    assert res["job"]["type"] == "kitchen" and res["fireplace"] == [] and res["rows"]
    # no area name, but the drawing shows a cabinet (a sink cabinet box): the email does not make it a fireplace
    res = tc.run(synthetic.no_area(str(tmp_path)), email, "Demo - fireplace")
    assert res["job"]["type"] == "kitchen" and res["job"]["guessed"]


def test_a_surround_shape_with_no_area_name_and_no_email_is_a_fireplace_job(tmp_path):
    res = tc.run(synthetic.surround(str(tmp_path), name="demo"))
    assert res["job"]["type"] == "fireplace" and res["job"]["found"] == "shape"
    assert "type: fireplace (from the shape: a surround)" in tc.report(res)
    assert not [f for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK")], titles(res["findings"])


@pytest.mark.parametrize("make", [synthetic.vanity, synthetic.kitchen_run, synthetic.bar_knee_wall, synthetic.seating_bar,
                                  synthetic.square_corners, synthetic.wedge_bar, synthetic.hearth])
def test_no_counter_is_taken_for_a_surround(tmp_path, make):
    pieces, _ = tc.build_pieces(tc.load(make(str(tmp_path))))
    assert pieces and not any(tc.surround_shape(p) for p in pieces)


def test_the_email_file_may_start_with_the_subject(tmp_path):
    p = tmp_path / "email.txt"
    p.write_text("Subject: Demo - fireplace\n\nBevel 3/8 on the hearth.", encoding="utf-8")
    assert tc.read_email(str(p)) == ("Demo - fireplace", "Bevel 3/8 on the hearth.")
    p.write_text("Subject: \n\nSink lip 3/4 in", encoding="utf-8")
    assert tc.read_email(str(p)) == (None, "Sink lip 3/4 in")
    p.write_text("Sink lip 3/4 in", encoding="utf-8")
    assert tc.read_email(str(p)) == (None, "Sink lip 3/4 in")


# R1 (the shop, 2026-12-10): a cabinet line that drops is still the cabinet line
def test_a_cabinet_line_that_drops_at_one_end_is_still_the_cabinet_line(tmp_path):
    """The cabinet line along the whole front at 1 1/2", and a 23" line at 7/16" at the right end (a dishwasher)."""
    res = tc.run(synthetic.dropped_line(str(tmp_path)))
    assert not [f for f in res["findings"] if f.severity == "CRITICAL"], titles(res["findings"])
    (row,) = res["rows"]
    assert row["cab"][0] == pytest.approx(1.5) and row["cab_cover"] > 0.95
    (step,) = row["steps"]
    assert step["drops"] and step["text"] == 'the cabinet line drops to 7/16" for 23" at the right end of the front'
    (info,) = [f for f in res["findings"] if f.rule == "R1" and f.title.startswith("the cabinet line")]
    assert info.severity == "INFO" and info.title == step["text"]
    assert info.lines[0].startswith('Front (72"): the cabinet line is 1 1/2" (1.500) in from the edge; it drops to 7/16" (0.438) '
                                    'for 23" (23.000) at the right end.')
    assert 'Front (72"), front: 1 1/2" overhang, standard.' in [ln for f in res["findings"] for ln in f.lines]
    (js,) = tc.to_dict(res)["cabinet_line_steps"]
    assert js["short"] == step["text"] and js["drops"] and js["min"] == js["max"] == 0.438 and js["length"] == 23.0
    assert "step: 0.438-0.438 in for 23.000" in tc.report(res)


def test_when_no_line_runs_along_half_the_edge_the_lines_together_decide(tmp_path):
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, 28.8), (0.4375, 50.4, 72.0))))   # 40% and 30%
    assert not [f for f in res["findings"] if f.severity == "CRITICAL"], titles(res["findings"])
    (row,) = res["rows"]
    assert row["cab"][0] == pytest.approx(1.5) and len(row["steps"]) == 1 and row["steps"][0]["drops"]
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((2.5, 0.0, 20.0), (0.4375, 50.0, 64.0))))   # 47% in all, no piece of it at 5/8" to 2"
    (ask,) = [f for f in res["findings"] if f.rule == "R1" and f.severity in ("CRITICAL", "WARNING")]
    assert ask.title == "no cabinet line on the front: was the overhang added?" and res["rows"][0]["steps"] == []


@pytest.mark.parametrize("lines, cab", [
    # 7" of a 72" front, 4" of it, two bits of one line; at 5/8" and at 2" as well; a stub at each end
    (((1.5, 30.0, 37.2),), 1.5), (((1.5, 0.0, 20.0), (0.4375, 50.0, 64.0)), 1.5), (((1.5, 20.0, 22.5), (1.5, 50.0, 52.5)), 1.5),
    (((0.625, 30.0, 34.0),), 0.625), (((2.0, 30.0, 34.0),), 2.0), (((1.5, 1.0, 3.5), (1.5, 68.5, 71.0)), 1.5),
    # none; too short; too near and too far; one stub; two that are not in one line; two that are not at the ends
    ((), None), (((1.5, 30.0, 33.5),), None), (((0.5, 30.0, 40.0),), None), (((2.25, 30.0, 40.0),), None),
    (((1.5, 1.0, 3.5),), None), (((1.5, 1.0, 2.5), (1.0, 69.5, 71.0)), None), (((1.5, 20.0, 21.5), (1.5, 50.0, 51.5)), None)])
def test_a_piece_of_the_cabinet_line_is_enough(tmp_path, lines, cab):
    """Task 83 (2026-12-24): the overhang was added there, however little of the line was drawn. Never "no overhang added" on it; what was added is
    judged as ever (5/8" is short on a front). With less than that it is asked about."""
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=lines))
    crit = [f.title for f in res["findings"] if f.severity == "CRITICAL"]
    (row,) = res["rows"]
    assert crit == (['front overhang is 5/8", standard for a kitchen is 1 1/2"'] if cab and cab < 1 else [])
    assert ("no cabinet line on the front: was the overhang added?" in titles(res["findings"])) == (cab is None)
    assert tc.on_cabinet(row) == bool(cab)
    if cab:
        assert row["cab"][0] == pytest.approx(cab) and row["partly"] and "drawn along a part of it only" in tc.report(res)


def test_a_short_bit_of_line_counts_only_where_no_longer_one_stands(tmp_path):
    """Two stubs at 1 1/2" beside a whole line at 1": the whole one is the cabinet line, and the stubs change nothing."""
    whole = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.0, 0.0, 72.0),)))
    stubs = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.0, 0.0, 72.0), (1.5, 1.0, 3.5), (1.5, 68.5, 71.0))))
    assert [r["cab"] for r in whole["rows"]] == [r["cab"] for r in stubs["rows"]] and titles(whole["findings"]) == titles(stubs["findings"])


@pytest.mark.parametrize("bottom, left, front, asked", [(1.5, 0.75, "front", False), (0.75, 1.5, "left edge", False), (1.75, 1.125, "front", False),
                                                        (1.5, 1.5, None, True), (1.5, 1.25, None, True)])
def test_the_two_open_edges_of_a_small_top(tmp_path, bottom, left, front, asked):
    """Task 83 (2026-12-24): one at 1 1/2" to 1 3/4", the other at 3/4" to 1 1/8": the first is the front, the second the exposed end, both ways
    round, and nothing is asked. An edge at the bottom of the sheet that is no front is not called "front" (Task 84)."""
    res = tc.run(synthetic.small_top(str(tmp_path), bottom, left))
    assert any(f.severity == "CHECK" and f.title.endswith("front or exposed side?") for f in res["findings"]) == asked
    if front:
        assert not [f for f in res["findings"] if f.rule == "R1" and f.severity != "INFO"]
        assert [r["side"].name for r in res["rows"] if r["role"] == "front"] == [front]
        assert {c["row"]: c["value"] for c in tc.checklist(res) if "verhang" in c["row"] or "end" in c["row"]} == {
            "Front overhang": tc.inch(max(bottom, left)), "Exposed end": tc.inch(min(bottom, left))}


# R1r (the shop, 2026-12-10): raised bars
def r1_judged(res):
    return [f for f in res["findings"] if f.rule == "R1" and f.severity in ("CRITICAL", "WARNING", "NOTE")]


def test_a_raised_bar_with_its_knee_wall_drawn_beside_it(tmp_path):
    res = tc.run(synthetic.raised_bar(str(tmp_path)))
    assert not r1_judged(res) and res["fixes"] == [], titles(res["findings"])
    (b,) = res["bars"]
    assert b["how"] == "knee wall beside" and b["wall"]["thickness"] == pytest.approx(6.0) and b["wall"]["length"] == pytest.approx(58.0)
    (info,) = [f for f in res["findings"] if f.rule == "R1r"]
    assert info.severity == "INFO" and info.title == "raised bar: no cabinet line needed"
    assert 'Told from the knee wall drawn beside it. 12" deep (12.000).' in info.lines[0]
    assert 'Knee wall drawn beside it, 10" away: 6" × 58". The top is 6" wider than the wall.' in info.lines[1]
    assert b["short"] == '60" top, on a 6" knee wall drawn beside it; no cabinet line needed'
    (o,) = res["data"]["loose"]                               # the outline is the knee wall, and keeps its own labels
    assert o["what"] == 'the knee wall beside the 60" top' and sorted(x.text for x in o["dims"]) == ["58", "6"]
    assert res["pieces"][0].dims == []
    (r0,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "INFO"]
    assert r0.title == "1 black outline not part of any piece"
    assert r0.lines[0] == '58" × 6": the knee wall beside the 60" top (R1r). Its labels: 58", 6".'
    data = tc.to_dict(res)
    assert data["raised_bars"][0]["how"] == "knee wall beside" and data["loose_outlines"][0]["what"] == o["what"]


def test_a_bar_shaped_top_with_nothing_to_confirm_it_is_asked_and_a_word_confirms_it(tmp_path):
    path = synthetic.raised_bar(str(tmp_path), beside=False)
    res = tc.run(path)
    (chk,) = [f for f in res["findings"] if f.rule == "R1r"]
    assert chk.severity == "CHECK" and chk.title == "looks like a raised bar: no cabinet line expected"
    assert chk.lines[0].endswith("If it sits on cabinets, the overhang was not added.")
    assert not r1_judged(res) and res["fixes"] == []
    res = tc.run(path, "Raised bar on the half wall.\n\n1 in lip on sinks")
    (b,) = res["bars"]
    assert (b["how"], b["word"], b["word_at"]) == ("words", "raised", "email text")
    (info,) = [f for f in res["findings"] if f.rule == "R1r"]
    assert info.severity == "INFO" and info.lines[0].startswith('Told from the word "raised" in the email text.')


def test_a_bar_on_a_knee_wall_drawn_inside_gets_the_overhang_past_it_not_judged(tmp_path):
    """A 15" top in a bar file, two black lines inside 6 1/2" apart: 7" and 1 1/2" from the edges."""
    res = tc.run(synthetic.bar_on_knee_wall(str(tmp_path)))
    assert not r1_judged(res), titles(res["findings"])
    (b,) = res["bars"]
    assert b["how"] == "knee wall inside" and b["wall"]["thickness"] == pytest.approx(6.5) and b["depth"] == pytest.approx(15.0)
    assert [round(x["mean"], 3) for x in b["past"]] == [7.0, 1.5]
    assert b["short"] == '60" top, 7" and 1 1/2" past the knee wall'
    (info,) = [f for f in res["findings"] if f.rule == "R1r"]
    assert info.lines[1].startswith('Knee wall about 6 1/2" thick (6.500). Past it: front 7" (7.000), back 1 1/2" (1.500).')
    assert res["bigs"] == []
    res = tc.run(synthetic.bar_on_knee_wall(str(tmp_path), past=(9.0, 1.5)))      # 9" past the wall: R1b still shows it
    (big,) = res["bigs"]
    assert big["short"] == '9"' and [f.title for f in res["findings"] if f.rule == "R1b"] == ['overhang over 8": 9" on the front']
    assert not r1_judged(res)


@pytest.mark.parametrize("kw", [dict(depth=25.0, beside=False), dict(red_back=True, beside=False)])
def test_a_deep_top_or_one_against_a_wall_is_not_a_raised_bar(tmp_path, kw):
    res = tc.run(synthetic.raised_bar(str(tmp_path), **kw))
    assert res["bars"] == []
    assert len([f for f in res["findings"] if f.severity == "WARNING" and f.title.startswith("no cabinet line on the front")]) == 1


def test_an_l_shaped_bar_on_a_knee_wall(tmp_path):
    res = tc.run(synthetic.l_bar(str(tmp_path)))
    (b,) = res["bars"]
    assert b["how"] == "knee wall inside" and b["depth"] == pytest.approx(16.0) and b["wall"]["thickness"] == pytest.approx(7.5)
    assert sorted(round(x["mean"], 3) for x in b["past"]) == [1.5, 1.5, 7.0, 7.0]
    assert [f.severity for f in res["findings"] if f.rule == "R1r"] == ["INFO"] and not r1_judged(res)


# ---------------------------------------------------------------------------- R9: full-height splashes (2026-12-10)
def test_a_full_height_splash_has_no_radius_checks_and_stands_on_the_counter(tmp_path):
    """The shop, 2026-12-10: "sometime we install tall splashes instead of tile. And in that case we dont need radiuses
    as well between green lines"."""
    res = tc.run(synthetic.full_height(str(tmp_path)))
    assert res["job"]["type"] == "splash" and [p.label for p in res["pieces"]] == ['34" × 25" splash']     # width x height
    judged = [(f.severity, f.rule) for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK")]
    assert judged == [("WARNING", "R4")] * 2, titles(res["findings"])                      # no R1, no R6 at the ledges
    gaps = [f for f in res["findings"] if f.rule == "R4" and f.severity == "WARNING"]      # Task 39: no wall line on a splash
    assert [f.email["edge"] for f in gaps] == ["right edge", "left edge"]                  # one for each wall (Task 76):
    assert all('(6")' in f.lines[0] and "bottom edge" not in f.lines[0] for f in gaps)     # the band's two sides only
    assert all(c["verdict"] == "not judged" for c in res["corners"])
    d = tc.to_dict(res)
    assert d["pieces"] == [dict(label='34" × 25" splash', kind="splash")]
    assert d["tall_splashes"][0]["short"] == '34" × 25"; polish 12" down each side, and the 2" ledges'
    assert "FULL-HEIGHT SPLASHES (R9)" in d["report"] and "GREEN EDGES - cabinet line" not in d["report"]


def test_a_full_height_splash_from_the_email_subject(tmp_path):
    path = synthetic.full_height(str(tmp_path), name="jane doe")                             # no area in the file name
    res = tc.run(path, None, "Jane Doe full height splash")
    assert res["job"]["type"] == "splash" and res["job"]["found"] == "email subject"
    assert tc.run(path, None, "Jane Doe kitchen and splash")["job"]["type"] == "kitchen"     # another area in the subject
    cabinet = synthetic.kitchen_run(str(tmp_path), name="jane doe")                          # it shows a cabinet: no splash
    assert tc.run(cabinet, None, "Jane Doe full height splash")["job"]["type"] != "splash"


# ---------------------------------------------------------------------------- R3: the sink lip, EMG's sinks by name (2026-12-10)
def r3(path, email=None):
    return [(f.severity, f.title) for f in tc.run(path, email)["findings"] if f.rule == "R3" and "R3s" not in f.title]


def test_a_customers_sink_with_no_lip_asks_the_templater_by_name(tmp_path, monkeypatch):
    path = synthetic.named_sink(str(tmp_path), text=None)
    assert r3(path) == [("CHECK", "Please advise the sink lip: customer's sink, cut-out drawn on site")]
    monkeypatch.setattr(tc, "TEMPLATER", "Pat")
    assert r3(path) == [("CHECK", "Pat, please advise the sink lip: customer's sink, cut-out drawn on site")]
    assert r3(path, "1 in lip on sinks")[0][0] == "INFO"                                     # given: nothing to ask


@pytest.mark.parametrize("text", ["large rect", "Small Rect", "RECT LARGE", "lg rect", "sm rectangle", "large oval", "oval small"])
def test_a_cut_out_named_on_the_drawing_is_the_shops_own_sink(tmp_path, text):
    """The shop, 2026-12-10: "he normally types large rect or small rect": a library sink, no lip needed."""
    (one,) = r3(synthetic.named_sink(str(tmp_path), text=text))
    assert one[0] == "INFO" and one[1].startswith("EMG library sink (") and one[1].endswith("), named on the drawing")


def test_a_named_sink_in_an_empty_box_on_a_kitchen_and_far_away(tmp_path):
    assert r3(synthetic.named_sink(str(tmp_path), cut=False)) == \
        [("INFO", "sink cabinet box is empty: EMG sink (large rect), cut-out to be added by the shop")]
    assert r3(synthetic.named_sink(str(tmp_path), name="demo - kitchen named"))[0][0] == "CHECK"   # library sinks are for vanities
    far = r3(synthetic.named_sink(str(tmp_path), at=(24.0, 30.0)))                              # 10 1/2" above the cabinet box
    assert far == [("CHECK", "Please advise the sink lip: customer's sink, cut-out drawn on site")]


# ---------------------------------------------------------------------------- R3: the lip in words, room by room (Task 75)
TWO_ROOMS = "Sink lips 7/8 inch in the vanities\n1 1/4 in kitchen\n\n1/8 in overhang on both sinks"


@pytest.mark.parametrize("note, area, kind, sizes", [
    ("Sink lips 3/4 inch\n\n2nd floor, 12 steps up.", "kitchen", "kitchen", [0.75]),                   # the plural; no steps, no floor
    ("7/8 in lip on sinks", "guest", "vanity", [0.875]), ("2-3 people\n\n7/8 inch sink lip", "kitchen", "kitchen", [0.875]),
    ("Sink lip 1 3/8", "kitchen", "kitchen", [1.375]), ("sink lip 1.5 in", "kitchen", "kitchen", [1.5]), ("Lip 1", "kitchen", "kitchen", [1.0]),
    ("Sink lip 1¼", "kitchen", "kitchen", [1.25]), ("Sink lip 1-1/4 inch", "kitchen", "kitchen", [1.25]), ("The lip is one inch", "kitchen", "kitchen", [1.0]),
    ("Please ask about the sink lip", "kitchen", "kitchen", []), ("Sink lip ?", "kitchen", "kitchen", []), ("2 sinks, lip not known", "kitchen", "kitchen", []),
    ("Need the lip for 2 sinks", "kitchen", "kitchen", []), ("Sink lip 2nd floor", "kitchen", "kitchen", []), ("The lip comes 12/22", "kitchen", "kitchen", []),
    ("No sink lip size yet", "kitchen", "kitchen", []), ("5/8 in\n\n> And the sink lip?", "kitchen", "kitchen", []),
    ("The sink has no lip", "kitchen", "kitchen", [0.0]), ('No back lip on this one. Lips on the ends are 1 1/8"', "master", "vanity", [1.125]),
    ("Vanity sink lip 1 3/8 inch + 1/8 inch reveal", "master", "vanity", [1.375]), ("Sink 7/8 in lip 1/8 in overhang", "kitchen", "kitchen", [0.875]),
    ("Sink lip 5/8\n\nOverhang 3/8", "kitchen", "kitchen", [0.625]), ("Sink lip 1 in, 3 cm stone", "kitchen", "kitchen", [1.0]),
    (TWO_ROOMS, "master", "vanity", [0.875]), (TWO_ROOMS, "kitchen", "kitchen", [1.25]), (TWO_ROOMS, "wet bar", "bar", []),
    ("Sink lip 3/4 inch kitchen\n1 3/8 in vanity", "bath 1", "vanity", [1.375]), ("Kitchen sink lip 1 inch\n2 brackets for vanity", "bath 1", "vanity", []),
    ("Kitchen sink lip 1 inch\n2 inch step in vanity", "bath 1", "vanity", []), ("Sink lips:\nKitchen 1\nVanity 3/4", "bath 1", "vanity", [0.75]),
    ("1 in lip on kitchen and 3/4 on bar", "wet bar", "bar", [0.75]), ("Kitchen and bar sink lips 1 inch", "bar", "bar", [1.0]),
    ("Kitchen sink lip 1 in", "kitchen coffee bar", "bar", []), ("Guest bath sink lip 1 in", "master bath", "vanity", []),
    ('Bath 4 sink 1 3/8 " lip', "guest 4", "vanity", [1.375]), ('Bath 4 sink 1 3/8 " lip', "bath 3", "vanity", []),
    ("Bath 2 and 3 sink lips 1 inch", "guest 3", "vanity", [1.0]), ("Sink lips 1 inch\nKitchen sink lip 1 1/4", "kitchen", "kitchen", [1.25]),
    ("Sink lips 1 inch\nKitchen sink lip 1 1/4", "master", "vanity", [1.0]), ("Outdoor sink lip 1 in", "kitchen", "kitchen", []),
    ("Sink lip 7/8 in on island", "island", "kitchen", [0.875]), ("Sink lip 7/8 in on island", "kitchen perimeter", "kitchen", []),
    ("Clip the sink with 1 in screws", "kitchen", "kitchen", []), ("", "kitchen", "kitchen", []), (None, "kitchen", "kitchen", []),
])
def test_the_lip_is_read_in_words_room_by_room(note, area, kind, sizes):
    """The shop, 2026-12-23: the lip is a size with the word lip or lips, and each drawing takes the lip of its own room."""
    assert tc.written_lip(tc.lip_statements(note), [], dict(area=area, type=kind))["sizes"] == sizes


def test_a_drawing_with_an_island_and_a_run_takes_the_island_lip_for_the_island_only():
    said, job = tc.lip_statements("Sink lip 7/8 in on island"), dict(area="kitchen", type="kitchen")
    assert [tc.written_lip(said, [], job, island=i)["sizes"] for i in (True, False, None)] == [[0.875], [], [0.875]]
    assert tc.written_lip(tc.lip_statements("Kitchen sink lip 1 in"), [], job, island=False)["sizes"] == [1.0]


def test_the_word_lip_without_a_size_and_another_rooms_lip_are_no_answer(tmp_path):
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=None)                                  # a kitchen
    for email, line in (("They will send the sink lip", 'The email speaks of a lip and gives no size: "They will send the sink lip"'),
                        ("Vanity sink lip 1 in", 'The email gives the lip of other rooms only: "Vanity sink lip 1 in"'),
                        ("3 people", "Email text says nothing about the sink lip.")):
        (f,) = [f for f in tc.run(path, email)["findings"] if f.title.startswith("Please advise the sink lip")]
        assert f.severity == "CHECK" and f.email["asks"] == "lip" and line in f.lines
    res, fit, _ = sink_fit_of(path, "Sink lips 1 inch")
    assert fit["how"] == "lip in the email" and r3(path, "Sink lips 1 inch")[0][0] == "INFO"


def test_two_sizes_answer_the_question_and_the_fit_counts_with_none(tmp_path):
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=None)
    res, fit, _ = sink_fit_of(path, "Sink lips 1 inch, sides 3/4 inch")
    assert fit["sink"] is None and fit["said"] == '3/4" or 1" lip'
    assert r3(path, "Sink lips 1 inch, sides 3/4 inch")[0][0] == "INFO"
    assert {"row": "Sink", "value": '3/4" or 1" lip (from your email)'} in tc.to_dict(res)["checklist"]
    res, fit, _ = sink_fit_of(path, "The sink has no lip")
    assert fit["lip"] == 0.0 and round(fit["sink"], 3) == 26.25 and fit["said"] == "no lip"             # the cut-out and the usual 1/8"
    assert r3(path, "The sink has no lip")[0][1].startswith("customer's sink: no lip, as written; ")


def test_a_lip_typed_on_the_drawing_answers_and_the_word_alone_stays_a_note(tmp_path):
    path = synthetic.named_sink(str(tmp_path), text="Sink lips 1 in")
    assert r3(path, "")[0][0] == "INFO" and tc.run(path, "")["notes"] == []
    path = synthetic.named_sink(str(tmp_path), text="Ask for the lip")
    assert r3(path, "")[0][0] == "CHECK" and tc.run(path, "")["notes"] == ["Ask for the lip"]


def test_a_black_line_behind_the_sink_is_never_its_lip(tmp_path):
    """Until 0.42 a line 1" behind the sink edge was read as the lip. The templater never draws it (the shop, 2026-12-23)."""
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=None, sink_line=0.25, behind=1.25)
    for email in (None, ""):
        res, fit, _ = sink_fit_of(path, email)
        (f,) = [f for f in res["findings"] if f.title.startswith("Please advise the sink lip")]
        assert f.severity == "CHECK" and 'A black line 1" behind the sink edge is not read as the lip: the lip is never drawn, only written.' in f.lines
        assert fit["sink"] is None and fit["how"] is None
        assert [b["lip"] for p in tc.facts(res)["pieces"] for b in p["sink_boxes"]] == [None]            # nor for the CNC check


def test_an_outline_round_the_cut_out_is_the_sinks_edge_and_no_answer_to_an_email(tmp_path):
    """The other templater draws the sink's outer edge all round, and sends no email: nobody to ask. An email that says
    nothing of the lip is asked, whatever is drawn; the outline stays the sink's edge for the fit and the CNC check."""
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1)
    assert r3(path)[0][0] == "INFO"
    assert r3(path, "")[0] == ("CHECK", "Please advise the sink lip: customer's sink, cut-out drawn on site")
    for email in (None, "", "Sink lip 1 in"):
        res, fit, _ = sink_fit_of(path, email)
        assert (fit["how"], round(fit["sink"], 3)) == ("outline", 28.0)
        assert [(b["lip"], b["lip_how"]) for p in tc.facts(res)["pieces"] for b in p["sink_boxes"]] == [(1.0, "outline")]


@pytest.mark.parametrize("email, ours", [("EMG sinks in the vanities", "EMG sink, named in the email"),
                                         ("Our small rectangle goes in guest", "EMG sink (small rect), named in the email"),
                                         ("Large oval in guest", "EMG sink (large oval), named in the email"),
                                         ("Our small rectangle goes in master", None), ("Not our sink", None), ("Customer's sink", None)])
def test_a_vanitys_sink_the_email_names_as_the_shops_own(tmp_path, email, ours):
    path = synthetic.named_sink(str(tmp_path), text=None, name="demo - guest")
    (one,) = r3(path, email)
    assert one == (("INFO", ours) if ours else ("CHECK", "Please advise the sink lip: customer's sink, cut-out drawn on site"))
    kitchen = synthetic.named_sink(str(tmp_path), text=None, name="demo - kitchen")                     # library sinks are for vanities only
    assert r3(kitchen, email)[0][0] == "CHECK"


def test_a_green_box_at_the_wall_is_the_sink_cabinet_in_the_wrong_color(tmp_path):
    res = tc.run(synthetic.green_box(str(tmp_path)), "")
    asked = [f for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK") and f.rule != "R4"]
    assert [f.title for f in asked] == ['The green box 30" × 19 1/2" is 3/4" from the wall: is it the sink cabinet? Then it should be black.']
    assert asked[0].severity == "CHECK" and asked[0].at == pytest.approx((23.0, 11.5)) and "asks" not in asked[0].email
    (cab,) = tc.sink_cabinets(res["survey"])
    assert cab["short"] == '30" wide × 19 1/2" deep (48" top, drawn green: is it the sink cabinet?)'
    d = tc.to_dict(res)
    assert not [r for r in d["checklist"] if r["row"].startswith("Sink")]                                # no green tick beside the question
    (top,) = [p for p in tc.facts(res)["pieces"] if p["kind"] == "top"]
    assert top["cutouts"] == [] and [b["color"] for b in top["sink_boxes"]] == ["green"]


@pytest.mark.parametrize("kw", [dict(wall=2.0, size=(30.0, 16.0)), dict(corner=1.0), dict(size=(6.0, 5.0))])
def test_a_green_box_off_the_wall_with_radius_corners_or_small_stays_a_cut_out(tmp_path, kw):
    res = tc.run(synthetic.green_box(str(tmp_path), **kw), "")
    assert not [f for f in res["findings"] if "green box" in f.title]
    assert [f for f in res["findings"] if f.title.startswith("Please advise the sink lip")]


def test_a_green_box_at_the_wall_with_a_cut_out_in_it_asks_both(tmp_path):
    path = synthetic.green_box(str(tmp_path), sink=True)
    assert [(s, t[:26]) for s, t in r3(path, "")] == [("CHECK", 'The green box 30" × 19 1/2'), ("CHECK", "Please advise the sink lip")]
    assert [(s, t[:26]) for s, t in r3(path, "Sink lip 1 in")] == [("CHECK", 'The green box 30" × 19 1/2'), ("INFO", "customer's sink: lip size ")]
    assert not [f for f in tc.run(path, "")["findings"] if f.severity in ("CRITICAL", "WARNING") and not asks_the_gap(f)]


# ---------------------------------------------------------------------------- Task 21 (the shop, 2026-12-11)
def dishwashers(res):
    return [d for r in res["rows"] for d in r.get("dws", [])]


def steps(res):
    return [s for r in res["rows"] for s in r["steps"]]


def test_a_dishwasher_line_right_of_the_sink_is_not_a_step(tmp_path):
    """A 24" line 7/16" in from the front, starting 1" right of the sink box: the dishwasher (R1)."""
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, 72.0), (0.4375, 47.0, 71.0)), sink=(16.0, 46.0)))
    (dw,) = dishwashers(res)
    assert dw["of"] == "right" and dw["length"] == pytest.approx(24.0) and steps(res) == []
    (f,) = [f for f in res["findings"] if "dishwasher" in f.title]
    assert (f.rule, f.severity, f.email) == ("R1", "INFO", None)
    assert f.title == 'dishwasher line right of the sink: 24" long, 7/16" in from the front edge'
    assert not [f for f in res["findings"] if "drops" in f.title]
    assert [r["cab_cover"] for r in res["rows"]] == [pytest.approx(1.0)]       # the cabinet line covers the edge on its own
    (j,) = tc.to_dict(res)["dishwasher_lines"]
    assert j["of"] == "right" and j["length"] == 24.0 and j["along"] == [47.0, 71.0]


def test_a_dishwasher_line_left_of_the_sink(tmp_path):
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, 72.0), (0.4375, 5.0, 29.0)), sink=(30.0, 60.0)))
    (dw,) = dishwashers(res)
    assert dw["of"] == "left" and dw["length"] == pytest.approx(24.0) and steps(res) == []


def test_an_18_inch_dishwasher_line(tmp_path):
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, 72.0), (0.4375, 47.0, 65.0)), sink=(16.0, 46.0)))
    (dw,) = dishwashers(res)
    assert dw["length"] == pytest.approx(18.0) and steps(res) == []


@pytest.mark.parametrize("line, sink", [((0.4375, 31.0, 71.0), (10.0, 30.0)),        # 40" long: too long for a dishwasher
                                        ((0.4375, 40.0, 64.0), (10.0, 30.0))])       # 24", but 10" from the sink
def test_a_nearer_band_too_long_or_away_from_the_sink_is_still_a_step(tmp_path, line, sink):
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, 96.0), line), sink=sink, length=96.0))
    assert dishwashers(res) == [] and len(steps(res)) == 1 and steps(res)[0]["drops"]


def test_a_peninsulas_seating_overhang_is_design(tmp_path):
    """The back of a peninsula 12" past the cabinets: seating space, an INFO, a checklist row, drawn green (R1)."""
    res = tc.run(synthetic.peninsula(str(tmp_path)))
    (r,) = [r for r in res["rows"] if r.get("verdict") == "seating"]
    assert r["piece"].peninsula and r["side"].name == "back" and r["cab"][0] == pytest.approx(12.0)
    (f,) = [f for f in res["findings"] if f.title.startswith("seating overhang")]
    assert (f.rule, f.severity, f.email) == ("R1", "INFO", None)
    assert f.title == 'seating overhang 12" (72" top, back)'
    assert not [f for f in res["findings"] if f.rule in ("R1", "R1b") and (f.severity != "INFO" or f.email)], titles(res["findings"])
    assert {"row": "Seating", "value": '12"'} in tc.to_dict(res)["checklist"]
    assert [b["verdict"] for b in res["bigs"]] == ["seating"]                    # R1b still draws it large, green


def test_an_outline_behind_a_run_is_the_tall_splash_to_come(tmp_path):
    res = tc.run(synthetic.kitchen_tall(str(tmp_path)))
    (o,) = res["data"]["loose"]
    assert [p.label for p in o["tall"]] == ['60" top']
    (f,) = [f for f in res["findings"] if f.rule == "R0"]
    assert f.title == "1 black outline not part of any piece: the tall splash to come"
    assert f.lines[0] == '60" × 20": the tall splash to come behind the 60" top: approximate, templated later.'
    assert tc.to_dict(res)["loose_outlines"][0]["what"] == "the tall splash to come behind the 60\" top: approximate, templated later"


@pytest.mark.parametrize("kw", [dict(shift=70.0), dict(length=40.0)])
def test_an_outline_off_to_the_side_or_not_in_line_with_the_run_stays_unnamed(tmp_path, kw):
    res = tc.run(synthetic.kitchen_tall(str(tmp_path), **kw))
    (o,) = res["data"]["loose"]
    assert not o.get("tall")
    (f,) = [f for f in res["findings"] if f.rule == "R0"]
    assert f.title == "1 black outline not part of any piece" and "tall splash" not in " ".join(f.lines)


def test_in_a_fireplace_file_the_u_is_the_surround_and_the_other_piece_the_hearth(tmp_path):
    path = synthetic.fireplace_set(str(tmp_path))
    res = tc.run(path)
    by = {fe["kind"]: fe for fe in res["fireplace"]}
    assert sorted(by) == ["hearth", "surround"]
    assert by["surround"]["polish"] > 0 and by["surround"]["profiled"] == 0 and by["hearth"]["eased"] == pytest.approx(92.0)
    assert by["hearth"]["how"] == "taken as the hearth: it is not shaped like a surround, and nothing names it"
    assert [p.label for p in res["pieces"]] == ['50" surround', '60" hearth']
    assert "hearth: taken as the hearth: it is not shaped like a surround" in tc.report(res)
    res = tc.run(path, "The hearth and the surround are ready.")
    assert [p.fp_how for p in res["pieces"]][1] == "the email names the hearth, and it is the only piece that is not a surround"
    res = tc.run(synthetic.fireplace_set(str(tmp_path), label="SURROUND", name="demo - fireplace 2"))
    assert [(p.fp, p.fp_how) for p in res["pieces"]][1] == ("surround", "the drawing calls it the surround")
    assert all(fe["profiled"] == 0 for fe in res["fireplace"])


# ---------------------------------------------------------------------------- R0: an outline that does not close (Task 22)
def test_an_outline_open_by_2_inches_or_less_is_closed_checked_and_listed(tmp_path):
    """The shop, 2026-12-11: a kitchen open for 1 1/2" at the left end of its front was read as one small "top", its sink
    cut-out. Each gap is closed with a straight line for the check, nothing is judged on that line, and the gap is listed
    with its place and size for the templater to close."""
    res = tc.run(synthetic.gappy_kitchen(str(tmp_path)))
    assert [p.label for p in res["pieces"]] == ['72" top', '30" top'] and not res["open_chains"]
    assert [round(g["length"], 4) for g in res["data"]["gaps"]] == [1.5, 0.1562]
    # the 72" run's gap is the end of its overhang, a polish question since 2026-12-12 (Task 27); the other keeps the WARNING
    (end,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "CHECK"]
    assert end.title == 'outline open for 1 1/2" at the left end of the front, where the panel ends: polished?'
    (f,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "WARNING"]
    assert f.title == "outline open in 1 place: close it before the stone is cut"
    assert f.lines[0].startswith('The outline of the 30" top is open for 5/32" at the right end of the back (red, 30")')
    assert f.email["note"] == 'outline open **5/32"** at the right end of the back: close it'        # no size of a piece (Task 76)
    assert f.at == pytest.approx((130.0, 25.5 - 5 / 64))
    # nothing judged on the closing line: no corner, wall, installation gap or overhang there
    assert not [c for c in res["corners"] if tc.OPEN in c["colors"]]
    assert not [r for k in ("walls", "gaps", "rows") for r in res[k] if r["side"].color == tc.OPEN]
    assert not [x for x in res["findings"] if x.severity in ("CRITICAL", "WARNING") and x.rule != "R0" and not asks_the_gap(x)], titles(res["findings"])
    assert all(c["verdict"] != "flag" for c in res["corners"])
    assert 'gaps closed for the check: 1 1/2", 5/32"' in tc.report(res)
    assert 'left end open 1 1/2"' in tc.report(res) and 'right end open 5/32"' in tc.report(res)


def test_one_gap_says_where_it_is_in_the_email(tmp_path):
    res = tc.run(synthetic.open_outline(str(tmp_path), gap=1.0, name="demo - vanity gap"))
    assert [p.label for p in res["pieces"]] == ['48" top'] and res["data"]["gaps"][0]["length"] == pytest.approx(1.0)
    (f,) = [f for f in res["findings"] if f.rule == "R0"]
    assert f.title == "outline open in 1 place: close it before the stone is cut"
    assert f.email["note"].startswith('outline open **1"** at the ') and f.email["note"].endswith(": close it")


def test_an_outline_open_by_more_than_2_inches_is_listed_with_its_place_and_size(tmp_path):
    res = tc.run(synthetic.open_outline(str(tmp_path)))                         # open for 3"
    assert res["pieces"] == [] and [round(o["length"], 3) for o in res["data"]["opens"]] == [3.0]
    (f,) = [f for f in res["findings"] if f.rule == "R0"]
    assert f.severity == "CRITICAL" and 'An outline is open for 3" between (' in f.lines[1] and "(24.0, 22.0)" in f.lines[1]


def test_a_red_cut_out_in_the_sink_box_of_an_open_outline_is_the_drop_in_sink_never_a_top(tmp_path):
    """The shop, 2026-12-11: "If the sink cut out is red then it is a drop sink. No need to have a sink spec but what is
    very important to measure setback from the front and back"."""
    res = tc.run(synthetic.open_sink(str(tmp_path)))
    (p,) = res["pieces"]
    assert p.label == '72" top' and [(lp["kind"], lp["how"]) for lp in p.inner_loops] == [("drop-in", "sink box")]
    (sb,) = res["setbacks"]
    assert (sb["kind"], tc.setback_short(sb["front"]), tc.setback_short(sb["back"])) == ("drop-in", '3"', '2"')
    assert {"row": "Sink", "value": 'drop-in · 3" to the front · 2" to the wall'} in tc.checklist(res)
    (r3,) = [f for f in res["findings"] if f.title.startswith("drop-in sink")]
    assert "in the sink box, and the drawing has no other sink: the drop-in sink" in r3.lines[1]
    assert not [f for f in res["findings"] if f.rule in ("R4", "R6") and f.severity != "INFO" and "cut-out" in " ".join(f.lines)]
    res = tc.run(synthetic.open_sink(str(tmp_path), gap=4.0, name="demo - kitchen open sink 2"))    # too wide to close
    assert res["pieces"] == [] and [o["kind"] for o in res["data"]["orphans"]] == ["drop-in"]
    (f,) = [f for f in res["findings"] if f.rule == "R0"]
    assert 'a drop-in sink cut-out 31 1/2" × 20 1/2" (red), a cut-out of that outline, not a piece' in " ".join(f.lines) and f.severity == "CRITICAL"
    res = tc.run(synthetic.open_sink(str(tmp_path), gap=4.0, box=60.0, name="demo - kitchen open sink 3"))      # the cabinet's outline (Task 81)
    assert res["pieces"] == [] and [o["kind"] for o in res["data"]["orphans"]] == ["cooktop"]                    # told by its size alone


# ---------------------------------------------------------------------------- R3: drop-in sinks and outlets (Task 22)
@pytest.mark.parametrize("cut,box,how", [((15.0, 20.0), 30.0, "size"), ((31.5, 20.0), 34.0, "sink box")])
def test_a_red_cut_out_in_a_sink_box_is_a_drop_in_sink_with_its_setbacks_in_the_email(tmp_path, cut, box, how):
    res = tc.run(synthetic.cutout(str(tmp_path), "dropin", dropin=cut, box=box))
    (lp,) = res["pieces"][0].inner_loops
    assert (lp["kind"], lp["how"]) == ("drop-in", how) and res["cooktops"] == []
    assert {"row": "Sink", "value": 'drop-in · 4" to the front · 1 1/2" to the wall'} in tc.checklist(res)


def test_a_red_cut_out_in_a_blue_box_is_still_the_cooktop_when_the_sink_is_elsewhere(tmp_path):
    """As on a stored kitchen (its cooktop in a blue box, its sink green in another), and a cooktop in a black box."""
    res = tc.run(synthetic.sink_and_cooktop(str(tmp_path)))
    assert sorted(lp["kind"] for lp in res["pieces"][0].inner_loops) == ["cooktop", "sink"] and len(res["cooktops"]) == 1
    res = tc.run(synthetic.cutout(str(tmp_path), "cooktop"))
    assert [lp["kind"] for lp in res["pieces"][0].inner_loops] == ["cooktop"]
    res = tc.run(synthetic.cutout(str(tmp_path), "dropin", dropin=(31.5, 20.0), box=56.0, name="demo - kitchen cabinet box"))      # the cabinet's outline (Task 81)
    assert [(lp["kind"], lp["how"]) for lp in res["pieces"][0].inner_loops] == [("cooktop", "size")]


def test_an_outlet_sized_red_cut_out_is_an_outlet_even_in_a_sink_box(tmp_path):
    res = tc.run(synthetic.cutout(str(tmp_path), "dropin", dropin=(4.0, 4.0)))
    (p,) = res["pieces"]
    assert p.kind == "top" and [lp["kind"] for lp in p.inner_loops] == ["outlet"]
    assert not [s for s in res["setbacks"] if s["kind"] == "outlet"] and not [r for r in res["survey"] if r["sink"]]


def test_a_strip_with_outlets_is_a_splash_with_outlets_not_a_top_with_sinks(tmp_path):
    """The shop, 2026-12-11: "Agent must not confuse red cut outs because sometime it is just outlests. If it is really small
    like here this is outlet cut out in the backsplash"."""
    res = tc.run(synthetic.outlet_splash(str(tmp_path)))
    top, sp = res["pieces"]
    assert (sp.kind, sp.label, [lp["kind"] for lp in sp.outlets]) == ("splash", '72" x 8" splash', ["outlet"] * 3)
    for k in ("survey", "setbacks", "rows", "corners", "walls", "gaps"):
        assert not [r for r in res[k] if r["piece"] is sp], k
    (f,) = [f for f in res["findings"] if f.piece == sp.label and f.rule == "R3"]
    assert (f.severity, f.title) == ("INFO", '3 outlet cut-outs, 2 1/2" × 4"')
    assert not [f for f in res["findings"] if f.piece == sp.label and f.rule in ("R1", "R2", "R4", "R6")]
    ck = {c["row"]: c["value"] for c in tc.checklist(res)}
    assert ck["Outlets"] == '3 × 2 1/2" × 4"' and "Splashes" not in ck and "Sink" not in ck       # 8" tall: over 6" is left out
    assert 'outlet cut-outs 3: 3 × 2 1/2" × 4"' in tc.report(res)


def test_a_box_width_range_runs_low_to_high():
    """Task 22: a close-up read "32 3/16"–32 1/16" wide"."""
    r = dict(box=dict(width_front=32.1875, width_back=32.0625, depth_a=21.0, depth_b=21.0), cabinet={}, sink=None,
             piece=type("P", (), {"label": "x"})(), typed=None, fit=None)
    (c,) = tc.sink_cabinets([r])
    assert c["short"].startswith('32 1/16"–32 3/16" wide')


# ---------------------------------------------------------------------------- Task 23: yellow corners, range notches, seating
@pytest.mark.parametrize("width,narrow", [(30.0, False), (29.0, True)])
def test_a_slide_in_range_notch_is_measured_like_a_range_opening_and_its_corners_stay_square(tmp_path, width, narrow):
    """The shop, 2026-12-11: "Regarding yellow cut - no radiuses in the corners. There will be slide in range. Never
    radiuses in the corners where yellow lines are. ANd yes agent should measure like a normal range opening"."""
    res = tc.run(synthetic.range_notch(str(tmp_path), width=width, name=f"demo - kitchen notch {width:.0f}"))
    assert not [f for f in res["findings"] if f.rule == "R6" and f.severity != "INFO"], titles(res["findings"])
    assert [c["verdict"] for c in res["corners"] if "yellow" in c["colors"]] == ["appliance edge"] * 4
    (r,) = res["ranges"]
    assert r["notch"] and r["names"] == ("the back", "the middle", "the front") and r["width"] == 30
    assert r["values"] == pytest.approx([width] * 3) and r["narrow"] == narrow
    assert [f.title for f in res["findings"] if f.rule == "R7" and f.severity == "WARNING"] ==         (['range opening 29": narrower than a 30" range needs'] if narrow else [])
    (info,) = [f for f in res["findings"] if f.rule == "R7" and f.severity == "INFO"]
    assert info.piece == '90" top' and info.lines[0].startswith('A notch in the 90" top, between its ')
    assert ({"row": "Range opening", "value": '30" front, middle and rear'} in tc.checklist(res)) == (not narrow)
    assert tc.to_dict(res)["range_openings"][0]["between"] == ['90" top']


def test_an_overhang_over_7_inches_is_seating_on_any_top(tmp_path):
    """The shop, 2026-12-11: "yes whenever there is and overhang greater than 7 " it is seating space. Agent must just
    relfect the overhang without any questions"."""
    res = tc.run(synthetic.seating_front(str(tmp_path)))
    (f,) = [f for f in res["findings"] if f.title.startswith("seating overhang")]
    assert (f.severity, f.title, f.email) == ("INFO", 'seating overhang 14" (72" top, front)', None)
    assert "more than 7\": seating space, by design. Not judged." in f.lines[0]
    assert not [x for x in res["findings"] if x.rule in ("R1", "R1b") and (x.severity != "INFO" or x.email)], titles(res["findings"])
    assert {"row": "Seating", "value": '14"'} in tc.checklist(res)
    assert [b["verdict"] for b in res["bigs"]] == ["seating"]                    # R1b still draws it large, green
    res = tc.run(synthetic.seating_front(str(tmp_path), seat=6.5, name="demo - kitchen seating 2"))
    assert [(x.severity, x.title) for x in res["findings"] if x.rule == "R1" and x.severity != "INFO"] ==         [("NOTE", 'front overhang is 6 1/2"')]                                  # 7" or less: as before


# ---------------------------------------------------------------------------- Task 25: fronts up to 1/4" over; a sink box's overhang
@pytest.mark.parametrize("make", [synthetic.kitchen_run, synthetic.vanity])
def test_a_front_up_to_a_quarter_inch_over_its_standard_is_fine(tmp_path, make):
    """The shop, 2026-12-11, on a 1 11/16" front: "This is tolerable. No need to give even a yellow warning for this"."""
    res = tc.run(make(str(tmp_path), front=1 + 11 / 16, name=f"demo - {make.__name__} a"))
    assert not [f for f in res["findings"] if f.rule == "R1" and f.severity != "INFO"], titles(res["findings"])
    (front,) = [r for r in res["rows"] if r["role"] == "front"]
    assert front["verdict"] == "ok"                                              # green on the pictures, no F number
    assert {"row": "Front overhang", "value": '1 11/16"'} in tc.checklist(res)
    (ok,) = [f for f in res["findings"] if f.title == "overhang as it should be"]
    assert any('1 11/16" overhang, no more than 1/4" over the 1 1/2" standard' in ln for ln in ok.lines)
    res = tc.run(make(str(tmp_path), front=1 + 13 / 16, name=f"demo - {make.__name__} b"))
    assert [(f.severity, f.title) for f in res["findings"] if f.rule == "R1" and f.severity != "INFO"] ==         [("NOTE", 'front overhang is 1 13/16"')]                               # more than 1/4" over: a note, as before


def test_a_sink_boxs_side_with_a_cabinet_line_in_front_gives_the_overhang_from_it(tmp_path):
    """The shop, 2026-12-11, on a peninsula's sink box: "overhang is measured incorrectly. It should start from the
    nearest black line to the overhang but agent measureed from sink cabinet here"."""
    res, r, line = setback(synthetic.peninsula_sink(str(tmp_path)))
    assert r["kind"] == "sink box" and r["back"]["overhang"] and r["front"]["overhang"]
    assert r["back"]["edge"].color == "green" and r["back"]["min"] == pytest.approx(12.0) and r["front"]["min"] == pytest.approx(1.5)
    assert line == ('Sink box (no cut-out drawn) 30" × 20 3/4": overhang 1 1/2" (1.500) from the cabinet line to the finished edge; '
                    'overhang 12" (12.000) from the cabinet line to the back (green).')
    assert tc.setback_post(r) == ('72" top, sink box (no cut-out drawn): overhang 1 1/2" (from the cabinet line), '
                                  'overhang 12" (from the cabinet line)')
    j = tc.to_dict(res)["setbacks"][0]
    assert j["front"]["overhang"] and j["back"]["overhang"]
    assert "overhang from the cabinet line 12.000-12.000" in tc.report(res)


# ---------------------------------------------------------------------------- R0: the end of an overhang left open (Task 27)
def test_an_outline_open_from_the_front_to_its_cabinet_line_asks_whether_that_end_is_polished(tmp_path):
    """The shop (2026-12-12): "agent must ask that not closed line is supposed to be polished? Just ask, not saying
    something for sure"."""
    res = tc.run(synthetic.open_end(str(tmp_path)))
    (f,) = [f for f in res["findings"] if f.rule == "R0"]
    assert (f.severity, f.piece) == ("CHECK", '72" top')
    assert f.title == 'outline open for 1 1/2" at the left end of the front, where the panel ends: polished?'
    assert f.lines == ['72" top: the outline is open for 1 1/2" at the left end of the front, from the front edge to the cabinet '
                       "line, where the panel ends. Is that end polished? Close it in green if it is, in red if not."]
    assert f.email == dict(row="Polish", note='open **1 1/2"** past the panel: polished?', edge="left end of the front", many=None)
    (pol,) = [x for x in res["findings"] if x.rule == "R5" and x.title.startswith("polish:")]
    assert pol.lines[-1] == 'Open 1 1/2" at the left end of the front: asked (R0), not counted.'
    (g,) = tc.to_dict(res)["outline_gaps"]
    assert g["end_of_overhang"] and g["short"] == 'open 1 1/2" at the left end of the front, from the front edge to the cabinet line'


@pytest.mark.parametrize("gap,cab,title", [(1.5, 2.0, 'the red edge stops 1 1/2" before the corner'), (1.0, 1.5, 'the red edge stops 1" before the corner'),
                                           (0.5, 1.5, "outline open in 1 place: close it before the stone is cut")])
def test_a_gap_that_does_not_end_on_the_cabinet_line_keeps_the_warning(tmp_path, gap, cab, title):
    """5/8" or more of an edge left out has words of its own since Task 83."""
    res = tc.run(synthetic.open_end(str(tmp_path), gap=gap, cab=cab, name=f"demo - kitchen open end {gap} {cab}"))
    (f,) = [f for f in res["findings"] if f.rule == "R0"]
    assert (f.severity, f.title) == ("WARNING", title)
    assert not tc.to_dict(res)["outline_gaps"][0]["end_of_overhang"]


# ---------------------------------------------------------------------------- R4: a wall line along a kink or a curve (Task 28)
@pytest.mark.parametrize("how", ["kink", "arc"])
def test_a_wall_line_that_follows_a_kinked_or_curved_red_edge_covers_it(tmp_path, how):
    """Three real tops warned "a wall line on 43%/54%/67% only" though the wall line ran all along the red edge, 1/16" or
    1/8" out: one black line ran on past the corner and was not taken as a wall line. Measured along the red edge as drawn."""
    res = tc.run(synthetic.wall_follow(str(tmp_path), how))
    (p,) = res["pieces"]
    (left,) = [g for g in res["gaps"] if g["side"].name == "left end"]
    assert left["cover"] == pytest.approx(1.0) and left["fine"] == pytest.approx(1 / 16)
    assert any(s.length > 7 and s.kind == "LINE" and abs(s.p0[0] + 1 / 16) < 1e-6 for s in p.wall_lines)     # the one past the corner
    assert not [f for f in res["findings"] if f.rule == "R4" and f.severity != "INFO"], titles(res["findings"])
    (info,) = [f for f in res["findings"] if f.rule == "R4"]
    assert info.title == 'installation gap: 1/16" on the left end and back' and "runs along" not in " ".join(info.lines)


def test_a_wall_line_that_stops_short_is_not_a_warning(tmp_path):
    """The shop, 2026-12-12: "Agent must only pay attention if the black line is not closed at the overhang"."""
    res = tc.run(synthetic.wall_follow(str(tmp_path), "half"))
    assert not [f for f in res["findings"] if f.rule == "R4" and f.severity != "INFO"], titles(res["findings"])
    (info,) = [f for f in res["findings"] if f.rule == "R4"]
    assert any(ln.startswith('Left end (25 1/2"): 1/16"') and ln.endswith("The wall line runs along 50% of the edge; the rest is not "
                                                                         "flagged (the shop, 2026-12-12).") for ln in info.lines)
    assert {"row": "Installation gap", "value": '1/16"'} in tc.checklist(res)
    res = tc.run(synthetic.open_end(str(tmp_path)))                     # an outline open at an overhang: still asked
    assert [(f.severity, f.rule) for f in res["findings"] if f.rule == "R0"] == [("CHECK", "R0")]


# ---------------------------------------------------------------------------- R3w: the sink against the back wall (2026-12-14)
# a kitchen top in a corner: the wall along its back (y = 0) and its right end; a sink cabinet; the customer's sink
# cut-out drawn on site (green), 30" x 16", `back` from the wall
WALL_KITCHEN = dict(pts=[(0, 0), (96, 0), (96, 60), (70.5, 60), (70.5, 25.5), (0, 25.5)], colors="rrgggg", radius={3: 0.25, 4: 0.5, 5: 0.25},
                    boxes=[(20, 0.75, 36, 23.25)])
# a vanity: the wall along its back (y = 22) and its left end; a 17" x 12 1/2" sink cut-out, `back` from the wall
WALL_VANITY = dict(pts=[(0, 0), (60, 0), (60, 22), (0, 22)], colors="ggrr", radius={1: 0.25}, boxes=[(12, 1.5, 36, 20.5)])
SPLASH_STRIP = dict(pts=[(0, 70), (60, 70), (60, 74), (0, 74)], colors="grrr")


def wall_case(tmp_path, back, email=None, subject=None, vanity=False, splash=False):
    if vanity:
        top = dict(WALL_VANITY, sinks=[(21.5, 22 - back - 12.5, 17, 12.5, 1.75)])
        name = "demo - master"
    else:
        top = dict(WALL_KITCHEN, sinks=[(23, back, 30, 16, 1.0)])
        name = "demo - kitchen"
    os.makedirs(str(tmp_path), exist_ok=True)
    path = synthetic.shaped(str(tmp_path), [top] + ([SPLASH_STRIP] if splash else []), (), name)
    return tc.run(path, email, subject)


def r3w(res):
    return [f for f in res["findings"] if "(R3w" in f.title]


def setback_line_of(res):
    (sb,) = [f for f in res["findings"] if f.title.startswith("cut-out setbacks")]
    (line,) = [ln for ln in sb.lines if ln.startswith("Sink cut-out")]
    return line


@pytest.mark.parametrize("back,size,warned", [(5.4375, '5 7/16"', True), (5.46, '5 7/16"', True), (5.48, '5 1/2"', False), (5.5, '5 1/2"', False)])
def test_r3w_a_kitchen_sink_with_nothing_said_about_the_wall_is_judged_with_a_stone_splash(tmp_path, back, size, warned):
    """The shop, 2026-12-26 ("Adjust"): "Stone splash: 4", 6" or tall (1 1/4" thick) 5 1/2" [...] Not known: the agent assumes a stone splash
    and says so 5 1/2"" (5 3/4" since 2026-12-14). The number as it is shown, to 1/16", decides: never "5 1/2": under 5 1/2""."""
    res = wall_case(tmp_path, back)
    ws = r3w(res)
    (row,) = tc.to_dict(res)["sink_walls"]
    assert (row["room"], row["behind"], row["limit"], row["ok"], row["back"]) == ("kitchen", None, 5.5, not warned, round(back, 3))
    if not warned:
        assert ws == []
        assert setback_line_of(res).endswith('to the wall (R3w: at least 5 1/2", kitchen, stone splash assumed).')
        return
    (w,) = ws
    assert (w.rule, w.severity) == ("R3", "WARNING")
    assert w.title == f'{size} from the wall to the back of the sink cut-out: under 5 1/2" (kitchen, a stone splash assumed) (R3w)'
    assert w.lines == [f'From the wall (the red edge: no black line right behind it) to the back of the cut-out: {size} ({back:.3f}), {size} ({back:.3f}) at the '
                       'closest point.',
                       'Nothing in the drawing or the email says what goes on the wall: a stone splash 1 1/4" thick is assumed, so 5 1/2". '
                       'With tile 4 3/4" would do.', '1/16" more is needed.']
    assert "faucet's 4 1/2" not in " ".join(w.lines) and "clear" not in " ".join(w.lines)
    assert w.email == dict(row="Sink", note=f'**{size}** from the wall: under **5 1/2"** (splash assumed)', edge=None, many=None)
    assert setback_line_of(res).endswith('to the wall (R3w: under 5 1/2", kitchen, stone splash assumed).')


def test_r3w_splash_pieces_in_the_drawing_are_a_stone_splash(tmp_path):
    res = wall_case(tmp_path, 5.25, splash=True)
    (w,) = r3w(res)
    assert w.title.endswith('under 5 1/2" (kitchen, a stone splash) (R3w)')
    assert w.lines[1] == 'A stone splash on the wall (the drawing has splash pieces), 1 1/4" thick: at least 5 1/2", so that the faucet fits.'
    assert w.email["note"] == '**5 1/4"** from the wall: under **5 1/2"** (stone splash)'
    assert tc.facts(res)["wall"] == dict(behind="stone", how="the drawing has splash pieces")


@pytest.mark.parametrize("email,behind,how", [
    ('4" splash all round', "stone", 'the email says "4" splash"'),
    ("Tile backsplash by others", "tile", 'the email says "Tile"'),
    ("6 inch backsplash, tile above it", "stone", 'the email says "6 inch backsplash"'),       # the stone splash is what the faucet meets
    ("No splash on this one", "tile", 'the email says "No splash"'),                          # always something on the wall: tile then
    ("full height splash to come", "stone", 'the email says "full height"'),
    ("Please call before you cut", None, "nothing in the drawing or the email says what goes on the wall"),
])
def test_r3w_what_goes_on_the_wall_is_read_from_the_email(tmp_path, email, behind, how):
    res = wall_case(tmp_path, 5.25, email)
    assert res["behind"] == (behind, how) and tc.facts(res)["wall"] == dict(behind=behind, how=how)
    (row,) = tc.to_dict(res)["sink_walls"]
    assert row["limit"] == (4.75 if behind == "tile" else 5.5) and row["ok"] is (behind == "tile")


def test_r3w_with_tile_4_3_4_will_do(tmp_path):
    """The shop, 2026-12-26: "Tile (3/8" thick), or "no splash" 4 3/4"" (4 7/8" before)."""
    for back, email in ((4.75, "tile backsplash"), (4.75, "No splash"), (4.73, "tile backsplash")):
        assert r3w(wall_case(tmp_path / f"{back} {email}", back, email)) == []
    (w,) = r3w(wall_case(tmp_path / "b", 4.6875, "tile backsplash"))
    assert w.title == '4 11/16" from the wall to the back of the sink cut-out: under 4 3/4" (kitchen, tile) (R3w)'
    assert w.lines[1:] == ['Tile on the wall (the email says "tile"): at least 4 3/4", so that the faucet fits.', '1/16" more is needed.']
    assert w.email["note"] == '**4 11/16"** from the wall: under **4 3/4"** (tile)'


@pytest.mark.parametrize("back,email,warned", [(4.9, None, True), (5.1, None, False), (5.1, '4" splash', False), (4.9, "tile", True)])
def test_r3w_a_vanity_keeps_5_whatever_is_on_the_wall(tmp_path, back, email, warned):
    """The shop, 2026-12-14: "Keep 5" for the vanity"; 2026-12-26: "Vanity, whatever is on the wall 5""."""
    res = wall_case(tmp_path, back, email, vanity=True)
    (row,) = tc.to_dict(res)["sink_walls"]
    assert (row["room"], row["limit"], row["ok"]) == ("vanity", 5.0, not warned)
    ws = r3w(res)
    assert len(ws) == (1 if warned else 0)
    if warned:
        assert ws[0].title.endswith('from the wall to the back of the sink cut-out: under 5" (vanity) (R3w)')
        assert ws[0].lines[1] == 'A vanity (a vanity job): at least 5" from the wall, whatever is on it.'


def test_r3w_judges_no_drop_in_sink_no_cooktop_no_empty_sink_box_and_no_island_sink(tmp_path):
    for sub in "abc":
        os.makedirs(str(tmp_path / sub))
    drop_in = dict(WALL_KITCHEN, cooktops=[(23, 3.0, 18, 16)])                # a red cut-out under 21": a drop-in sink, 3" from the wall
    res = tc.run(synthetic.shaped(str(tmp_path / "a"), [drop_in], (), "demo - kitchen"))
    assert res["sink_walls"] == [] and r3w(res) == []
    res = tc.run(synthetic.shaped(str(tmp_path / "b"), [WALL_KITCHEN], (), "demo - kitchen"))    # the box, no cut-out: the shop adds it
    assert res["sink_walls"] == [] and r3w(res) == []
    island = dict(pts=[(0, 0), (80, 0), (80, 40), (0, 40)], colors="gggg", radius={0: 0.5, 1: 0.5, 2: 0.5, 3: 0.5}, boxes=[(22, 8, 36, 24)],
                  sinks=[(25, 12, 30, 16, 1.0)])
    res = tc.run(synthetic.shaped(str(tmp_path / "c"), [island], (), "demo - island"))
    assert res["sink_walls"] == [] and r3w(res) == []


def walled(tmp_path, back, gap=None, upto=96.0, email=None, vanity=False, **more):
    """wall_case's top with the finished wall drawn too: a black line `gap` behind the red wall edge, from the left corner to x = `upto`."""
    top = dict(WALL_VANITY, sinks=[(21.5, 22 - back - 12.5, 17, 12.5, 1.75)]) if vanity else dict(WALL_KITCHEN, sinks=[(23, back, 30, 16, 1.0)], **more)
    path = synthetic.shaped(str(tmp_path), [top], (), "demo - master" if vanity else "demo - kitchen")
    if gap is not None:
        d, y = ezdxf.readfile(path), 22 + gap if vanity else -gap
        d.modelspace().add_line((0, y), (min(upto, 60.0) if vanity else upto, y), dxfattribs=synthetic.K)
        d.saveas(path)
    return tc.run(path, email)


@pytest.mark.parametrize("gap,upto,back,measured,ok", [
    (None, 96, 5.4375, 5.4375, False),                                         # no black line: from the red edge
    (1 / 16, 96, 5.4375, 5.5, True), (1 / 8, 96, 5.3125, 5.4375, False),          # right behind it, and still too little
    (1.5, 96, 4.0, 5.5, True), (1.5625, 96, 4.0, 4.0, False), (2.0, 96, 4.0, 4.0, False),        # further behind it is something else
    (1 / 16, 33, 5.4375, 5.4375, False), (1 / 16, 43, 5.4375, 5.5, True)])        # behind a third of the cut-out's back, and behind two thirds
def test_r3w_is_measured_from_the_black_wall_line(tmp_path, gap, upto, back, measured, ok):
    """The shop, 2026-12-26, on the black line: "Yes. But if there is no black line then obviously agent will need to measure from red line"."""
    res = walled(tmp_path, back, gap, upto)
    (row,) = tc.to_dict(res)["sink_walls"]
    assert (row["back"], row["limit"], row["ok"]) == (pytest.approx(measured, abs=6e-4), 5.5, ok)
    assert [f.lines[0].split(" to the back")[0] for f in r3w(res)] == ([] if ok else [
        "From the wall (the black line behind the red edge)" if measured != back else "From the wall (the red edge: no black line right behind it)"])
    assert f'back {tc.inch(measured)} ({measured:.3f}) to the wall' in setback_line_of(res)            # the report says the same


def test_r3w_the_black_line_counts_for_tile_and_in_a_vanity_too(tmp_path):
    for back, kw in ((4.6875, dict(email="tile backsplash")), (4.9375, dict(vanity=True))):
        assert len(r3w(walled(tmp_path, back, **kw))) == 1 and r3w(walled(tmp_path, back, 1 / 16, **kw)) == []


def test_a_cooktops_distance_to_the_wall_is_measured_the_same_way(tmp_path):
    """One photo measures one way: the cooktop beside the sink from the same black line, and from the red edge where there is none behind it."""
    def back(gap, upto=96.0):
        res = walled(tmp_path, 6.0, gap, upto, cooktops=[(60, 3.0, 24, 19)])
        return [(r["kind"], round(r["back"]["min"], 3)) for r in res["setbacks"]]
    assert back(None) == [("sink", 6.0), ("cooktop", 3.0)] and back(1 / 8) == [("sink", 6.125), ("cooktop", 3.125)]
    assert back(1 / 8, 55.0) == [("sink", 6.125), ("cooktop", 3.0)]


# ---------------------------------------------------------------------------- R4 on full-height splashes (Task 39, 2026-12-15)
def r4_judged(res):
    return [(f.severity, f.title) for f in res["findings"] if f.rule == "R4" and f.severity in ("CRITICAL", "WARNING", "CHECK")]


def test_r4_a_full_height_splash_with_every_gap_drawn_is_fine(tmp_path):
    res = tc.run(synthetic.full_height(str(tmp_path), band_walls=True))
    assert r4_judged(res) == []
    (info,) = [f for f in res["findings"] if f.rule == "R4" and f.severity == "INFO"]
    assert info.title.startswith('installation gap: 1/16" on the')


def only_red(edge):
    return f'only a red line on the {edge}, no black wall line: was an installation gap added, 1/16" or 1/8"?'


def test_r4_a_red_edge_of_a_full_height_splash_with_no_wall_line_is_a_warning_with_the_question(tmp_path, monkeypatch):
    """The shop, 2026-12-14: the installers found no gap on a full-height splash; "in case there is not black line and
    just red then it must be a warning and question should go to [the templater] if he allowed for a gap". One for each wall,
    in a top's words (Task 76)."""
    monkeypatch.setattr(tc, "TEMPLATER", "Pat")
    res = tc.run(synthetic.full_height(str(tmp_path)))                     # the band's two red sides have no wall line
    assert r4_judged(res) == [("WARNING", only_red("right edge")), ("WARNING", only_red("left edge"))]
    for w, edge in zip([f for f in res["findings"] if f.rule == "R4" and f.severity == "WARNING"], ("right edge", "left edge")):
        assert w.lines == [f'No black wall line outside the {edge} (6"). Either the installation gap was added and the black line '      # not the bottom
                           "deleted, or the black line was turned red with no installation gap. Ask Pat which."]
        assert asks_the_gap(w) and w.email["edge"] == edge and w.at is not None            # the picture marks the edge


def test_r4_a_red_edge_of_a_full_height_splash_on_its_wall_line_is_a_warning(tmp_path):
    res = tc.run(synthetic.full_height(str(tmp_path), band_walls=True, gap=0.0))
    judged = r4_judged(res)
    assert len(judged) == 5 and all(s == "WARNING" and t.startswith("no installation gap on the ") for s, t in judged)
    w = next(f for f in res["findings"] if f.rule == "R4" and f.severity == "WARNING")
    assert w.lines[0].endswith('no room to set the stone. An installation gap is 1/16" to 1/8".')
    assert w.email["note"] == '**none**: red on the black line · should be 1/16" to 1/8"'


def test_r4_a_wrong_gap_on_a_full_height_splash_is_the_usual_warning(tmp_path):
    ((sev, title), *rest) = r4_judged(tc.run(synthetic.full_height(str(tmp_path), band_walls=True, gap=0.2)))
    assert sev == "WARNING" and title.startswith("installation gap on the ") and title.endswith('is 3/16", should be 1/16" to 1/8"')


def test_r4_a_top_with_a_red_edge_and_no_wall_line_is_a_warning_for_each_wall(tmp_path):
    """One CHECK for a whole top until Task 76."""
    res = tc.run(synthetic.kitchen_run(str(tmp_path)))
    assert r4_judged(res) == [("WARNING", only_red("back")), ("WARNING", only_red("left end"))]


def test_r4_the_tall_splash_to_come_brings_no_gap_warning(tmp_path):
    """A tall splash the templater only sketched behind a run (a black outline, R0) is no piece: nothing about its gap."""
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=[(0, 0), (96, 0), (96, 25.5), (0, 25.5)], colors="gggr",
                                                       lines=[((0, 1.5), (96, 1.5))])],
                                  black=[[(0, 26.5), (96, 26.5), (96, 45), (0, 45)]], name="demo - kitchen"))
    assert r4_judged(res) == [("WARNING", only_red("left end"))]                           # the run's own wall alone


# ---------------------------------------------------------------------------- Task 45: full-height splashes read right
def test_a_bottom_line_drawn_past_both_corners_is_read_up_to_the_edges(tmp_path):
    """The templater draws a splash's bottom line from wall to wall, 1/16" past its side edges (a T at each corner): the
    outline closes, the splash is read between its edges, and one NOTE says so."""
    res = tc.run(synthetic.range_splash(str(tmp_path)))
    assert not res["open_chains"] and not [f for f in res["findings"] if f.rule == "R0" and f.severity != "NOTE"]
    (note,) = [f for f in res["findings"] if f.rule == "R0" and f.severity == "NOTE"]
    assert note.title == ('The bottom edge runs 1/16" past the left and right edges (60 1/8" as drawn): the splash is read between '
                          'its edges, 60".')
    (p,) = res["pieces"]
    assert p.tall and p.label == '60" × 17 1/2" splash' and p.bbox[0] == pytest.approx(0.0) and p.bbox[2] == pytest.approx(60.0)


def test_a_line_a_quarter_inch_past_the_corner_is_read_up_to_it_and_must_be_trimmed(tmp_path):
    """Until Task 83 the splash was not checked at all then."""
    res = tc.run(synthetic.range_splash(str(tmp_path), past=0.25))
    assert not res["open_chains"] and [p.label for p in res["pieces"]] == ['60" × 17 1/2" splash']
    assert [(f.severity, f.email["note"]) for f in res["findings"] if f.rule == "R0"] == [("WARNING", '1 line runs **1/4"** past its corner: trim it')] * 2


def test_an_outlet_is_never_a_piece_also_in_an_outline_that_does_not_close(tmp_path):
    res = tc.run(synthetic.range_splash(str(tmp_path), past=3.0))
    assert all("2 1/2" not in p.label for p in res["pieces"])
    assert sum(1 for o in res["data"]["orphans"] if o["kind"] == "outlet") == 2
    # an outlet with no piece round it at all: named in the R0 finding, never a piece
    import ezdxf
    os.makedirs(str(tmp_path / "lone"))
    path = synthetic.range_splash(str(tmp_path / "lone"), name="demo - kitchen")
    d = ezdxf.readfile(path)
    synthetic._box(d.modelspace(), 80.0, 7.0, 82.5, 11.0, synthetic.R)
    d.saveas(path)
    res = tc.run(path)
    assert [o.get("alone") for o in res["data"]["orphans"]] == [True] and len(res["pieces"]) == 1
    assert any("An outlet with no piece round it" in ln for f in res["findings"] if f.rule == "R0" for ln in f.lines)


def test_a_range_splash_with_outlets_is_a_full_height_splash_17_1_2_tall_not_3_4(tmp_path):
    """"range splash" names no area the checker knew, and the outlets were taken for a cabinet: the job type was not
    known and the piece a strip, "110 7/16" x 3/4"" (its notch's depth). Now: a splash job by its area name, its height
    the one over most of its length."""
    res = tc.run(synthetic.range_splash(str(tmp_path)))
    assert (res["job"]["type"], res["job"]["found"]) == ("splash", "area name")
    (t,) = res["talls"]
    assert (t["size"], round(t["height"], 3), t["size_long"]) == ('60" × 17 1/2"', 17.5, '60" × 17 1/2"')
    assert t["block"][1:] == ['Installation gap: 1/8" along the top; right end: 3/16" (!)',
                              'Polish: left end; top edge 1 1/2" at the left end, from where the red ends',      # a length only there (Task 86)
                              'Outlets: 2, 2 × 2 1/2" × 4"; all 7" above the counter; centres from the left end: 12", 48"']
    assert [(f.rule, f.severity) for f in res["findings"] if f.severity == "WARNING"] == [("R4", "WARNING")]       # the 3/16"
    steps = [g for g in res["gaps"] if g.get("step")]
    assert len(steps) == 2 and all(g["side"].chord < 2 for g in steps)            # the notch's sides: not judged
    # "splsh", the templater's spelling, and by its shape when the file names no area
    for sub in ("a", "b", "c"):
        os.makedirs(str(tmp_path / sub))
    assert tc.run(synthetic.range_splash(str(tmp_path / "a"), name="demo - sink splsh"))["job"]["type"] == "splash"
    res = tc.run(synthetic.range_splash(str(tmp_path / "b"), name="demo"))
    assert (res["job"]["type"], res["job"]["found"]) == ("splash", "splash shape")
    # a 6" splash with an outlet stays a strip (8" or more is a full-height splash)
    res = tc.run(synthetic.range_splash(str(tmp_path / "c"), height=6.0, notch=(30.0, 0.5), outlets=((12.0, 1.0),), name="demo"))
    (p,) = res["pieces"]
    assert not tc.tall_by_shape(p) and res["job"]["type"] is None and not p.tall


def test_each_outlet_of_a_full_height_splash_has_its_place(tmp_path):
    res = tc.run(synthetic.range_splash(str(tmp_path), outlets=((7.5, 6.875), (43.0, 6.875))))
    (r3,) = [f for f in res["findings"] if f.rule == "R3" and "outlet" in f.title]
    assert r3.lines[1:] == ['Outlet 1 (2 1/2" × 4"): its centre 7 1/2" (7.500) from the left end, its bottom 6 7/8" (6.875) above the counter.',
                            'Outlet 2 (2 1/2" × 4"): its centre 43" (43.000) from the left end, its bottom 6 7/8" (6.875) above the counter.']


# ---------------------------------------------------------------------------- Task 47: a profile only where the templater names one
def hearth_with(tmp_path, note=None, name="demo - hearth"):
    """synthetic.hearth, with a note written on the drawing when given."""
    import ezdxf
    path = synthetic.hearth(str(tmp_path), name=name)
    if note:
        d = ezdxf.readfile(path)
        d.modelspace().add_text(note, dxfattribs=dict(layer="0", height=1.0, insert=(20.0, -6.0)))
        d.saveas(path)
    return path


def test_a_hearth_with_no_word_about_its_edge_is_eased_polish(tmp_path):
    res = tc.run(hearth_with(tmp_path), "Thanks.", "Demo hearth")
    (fe,) = res["fireplace"]
    assert fe["profile"] is None and fe["eased"] == pytest.approx(84.0) and fe["profiled"] == 0
    assert "bevel" not in (tc.report(res) + json.dumps(tc.to_dict(res)["checklist"])).lower()


@pytest.mark.parametrize("where", ["email", "subject", "note"])
def test_a_profile_the_templater_names_is_shown_with_his_words(tmp_path, where):
    words = "3/8 bevel on the hearth"
    res = tc.run(hearth_with(tmp_path, note=words if where == "note" else None),
                 words if where == "email" else "Thanks.", words if where == "subject" else "Demo hearth")
    (fe,) = res["fireplace"]
    assert fe["profiled"] == pytest.approx(84.0) and fe["eased"] == 0 and fe["profile"]["size"] == pytest.approx(0.375)
    src = {"email": "email", "subject": "email subject", "note": "note on the drawing"}[where]
    (r8,) = [f for f in res["findings"] if f.rule == "R8" and f.piece != "job"]
    assert r8.title == 'flat edge 3", 3/8" bevel 84"' and r8.severity == "INFO"
    assert f'The profile as the templater named it: bevel 3/8" (the templater\'s {src}: "3/8 bevel on the hearth").' in r8.lines
    assert fe["short"].endswith(f'3/8" bevel 84" (left end 12", front 60", right end 12") (the templater\'s {src}: "3/8 bevel on the hearth")')
    rows = tc.to_dict(res)["checklist"]
    assert {"row": "Edge profile", "value": f'3/8" bevel 84" (your {src}: "3/8 bevel on the hearth")'} in rows
    assert not [r for r in rows if r["row"] == "Polish"]


def test_words_that_leave_the_profile_open_make_a_check_with_them(tmp_path):
    res = tc.run(hearth_with(tmp_path), "awaiting confirmation on beveled edge profile.", "Demo hearth")
    (fe,) = res["fireplace"]
    assert fe["profiled"] == 0 and fe["eased"] == pytest.approx(84.0) and fe["profile"]["open"]
    (c,) = [f for f in res["findings"] if f.severity == "CHECK"]
    assert c.rule == "R8" and c.title == 'edge profile left open: the templater\'s email: "awaiting confirmation on beveled edge profile."'
    assert c.email["row"] == "Edge profile" and "**bevel** or eased?" in c.email["note"]
    assert not [r for r in tc.to_dict(res)["checklist"] if r["row"] == "Edge profile"]          # no tick: a question
    # named on the drawing and left open in the email (Job P in the rulebook): shown with his note, and asked
    os.makedirs(str(tmp_path / "m"))
    res = tc.run(hearth_with(tmp_path / "m", note="bevel 3/8 - green area only"), "awaiting confirmation on beveled edge profile.", "x")
    (fe,) = res["fireplace"]
    assert fe["profiled"] == pytest.approx(84.0) and [f.severity for f in res["findings"] if f.rule == "R8" and f.piece != "job"] == ["INFO", "CHECK"]


def test_the_profile_words(tmp_path):
    data = lambda *notes: dict(texts=[dict(text=n, plain=n) for n in notes])                     # noqa: E731
    assert tc.hearth_profile(data("61 3/16", "20 3/4")) is None
    assert tc.hearth_profile(data(), "We want an eased edge.") is None                          # eased is no profile
    assert tc.hearth_profile(data(), "Bullnose all round")["name"] == "bullnose"
    assert tc.hearth_profile(data(), "Ogee edge on the hearth")["name"] == "ogee"
    assert tc.hearth_profile(data(), "1/4\" chamfered front")["size"] == pytest.approx(0.25)
    assert tc.hearth_profile(data(), "mitered apron")["name"] == "mitered"
    assert tc.hearth_profile(data(), "the bevelled front, TBD")["open"] is True
    assert tc.hearth_profile(data(), "a beveler came")["name"] is None if tc.hearth_profile(data(), "a beveler came") else True    # not a whole word


# ---------------------------------------------------------------------------- Task 71: a seam makes two pieces out of one
def _warnings(res, rule=None):
    return [(f.piece, f.title) for f in res["findings"] if f.severity in ("CRITICAL", "WARNING", "CHECK") and rule in (None, f.rule)]


@pytest.mark.parametrize("past", [0.0, 1 / 32, 0.0356, 1 / 8])
def test_a_splash_cut_at_its_seams_is_checked_piece_by_piece(tmp_path, past):
    """The shop, 2026-12-21: "Seam makes 2 pieces out of 1. It is always red line which connect sides of one piece". The
    seams carry straight on from the inner sides of the ends and end in the middle of the bottom line, or up to 1/8" past
    it: the outline closes, and each piece has its size, its gaps, its polish and its outlets."""
    res = tc.run(synthetic.seam_splash(str(tmp_path), past=past))
    assert not res["open_chains"] and not [f for f in res["findings"] if f.rule == "R0" and f.severity != "INFO"]
    left, strip, right = res["pieces"]
    assert [p.part for p in res["pieces"]] == ["left end", "strip", "right end"] and all(p.tall for p in res["pieces"])
    assert left.label == '12" × 17" left end' and right.label == '10" × 17" right end' and strip.label.startswith('80" × 3 ')
    (g,) = tc.seam_groups(res)
    assert g["words"] == "2: left end | strip, strip | right end"
    data = tc.to_dict(res)
    assert [r["row"] for r in data["checklist"]] == ["Seams", "Outlets", "Polish"]                       # no "Size" row since Task 76
    assert data["checklist"][0]["value"] == g["words"]
    # the edge along a seam: no polish, no radius, no installation gap
    seam_sides = [sd for p in res["pieces"] for sd in p.sides if sd.color == tc.SEAM]
    assert len(seam_sides) == 4 and {sd.role for sd in seam_sides} == {"seam"}
    assert not [g for g in res["gaps"] if g["side"].color == tc.SEAM]
    assert not [c for c in res["corners"] if tc.SEAM in c["colors"]]
    by = {t["part"]: t for t in res["talls"]}
    assert by["left end"]["polish_words"] == "right side, top" and by["strip"]["polish_words"] == "none"
    assert by["right end"]["outlet_words"].startswith('1, 1 × 4" × 4"; 9" above the counter; centres from its left side: 5"')
    assert by["left end"]["outlets"] == by["strip"]["outlets"] == []
    assert _warnings(res, "R4") == [
        ('12" × 17" left end', '1 1/4" to the wall on the left: on purpose?'),
        (strip.label, only_red("top edge")), ('10" × 17" right end', only_red("right edge"))]


@pytest.mark.parametrize("kw", [dict(past=0.2), dict(color=synthetic.Y), dict(color=synthetic.G)])
def test_a_line_that_is_no_seam_is_left_as_it_was(tmp_path, kw):
    """Too far past the line it should end on, or not red: no seam, and the outline does not close, as before."""
    res = tc.run(synthetic.seam_splash(str(tmp_path), **kw))
    assert res["seams"] == [] and res["open_chains"]


def test_seams_that_end_on_windows_cut_a_splash_in_pieces(tmp_path):
    res = tc.run(synthetic.window_splash(str(tmp_path)))
    assert not res["open_chains"] and len(res["seams"]) == 6
    assert [p.label for p in res["pieces"]] == ['100" × 15" top', '15" × 45" left side', '10" × 40" middle', '15" × 45" right side', '70" × 5" bottom']
    (g,) = tc.seam_groups(res)
    assert g["words"] == "6: top | left side, top | middle, top | right side, left side | bottom, middle | bottom, right side | bottom"
    assert any("from the opening to the opening" in tc.seam_text(sm) for sm in res["seams"])
    assert _warnings(res) == []                                      # walls 1/8" away; no wall and no counter at a window
    assert [bool(sd.sits) for p in res["pieces"] if p.part == "top" for sd in p.sides] == [False] * len(res["pieces"][0].sides)
    assert sum(sd.length for p in res["pieces"] for sd in p.sides if sd.sits) == pytest.approx(100.0)


def test_the_facts_keep_the_splash_as_drawn_with_its_seams(tmp_path):
    """The job record keeps the piece as the templater drew it, with his seams: the CNC check cuts it there itself, into the
    same pieces (cnc/template.py). A cut-out's id is the facts'; it is named on the piece it lies in."""
    sys.path.insert(0, os.path.dirname(HERE))
    from cnc import template as ct
    for make, parts in ((synthetic.seam_splash, 3), (synthetic.window_splash, 5), (synthetic.seam_top, 2), (synthetic.seam_gap, 2)):
        res = tc.run(make(str(tmp_path)))
        facts = json.loads(json.dumps(tc.facts(res)))
        assert len(facts["pieces"]) == 1 and len(facts["pieces"][0]["seams"]) == len(res["seams"])
        (p,) = ct.Template(facts=facts).pieces
        assert len(p.parts) == parts
        mine = res["cut"][id(res["wholes"][0])]
        assert sorted(q.poly.area for q in p.parts) == pytest.approx(sorted(q.poly.area for q in mine), abs=0.05)
    res = tc.run(synthetic.seam_splash(str(tmp_path)))
    (cut,) = tc.cutout_list(res)
    assert (cut["id"], cut["name"], cut["piece"], cut["centre"], cut["above"]) == ("p1c1", "outlet 1", '10" × 17" right end', 5.0, 9.0)
    assert tc.facts(res)["pieces"][0]["cutouts"][0]["id"] == "p1c1"


def test_each_piece_of_a_seamed_top_is_checked_on_its_own(tmp_path):
    """The whole edge's middle value hides what is wrong on one side of the seam: the installation gap and the overhang."""
    ok = tc.run(synthetic.seam_gap(str(tmp_path), right=1 / 16))
    assert _warnings(ok) == [] and [p.label for p in ok["pieces"]] == ['96" top']
    (g,) = tc.seam_groups(ok)
    assert [q["short"] for q in g["pieces"]] == ['60" × 25 1/2" left piece: overhang 1 1/2"; installation gap 1/16"; polish 60"',
                                                  '36" × 25 1/2" right piece: overhang 1 1/2"; installation gap 1/16"; polish 36"']
    gap = tc.run(synthetic.seam_gap(str(tmp_path)))
    assert _warnings(gap) == [('36" × 25 1/2" right piece', 'installation gap on the top edge is 3/16", should be 1/16" to 1/8"')]
    over = tc.run(synthetic.seam_gap(str(tmp_path), right=1 / 16, overhangs=(1.5, 1.125)))
    assert _warnings(over) == [('36" × 25 1/2" right piece', 'bottom edge overhang is 1 1/8", standard for a kitchen is 1 1/2"')]


def test_a_seam_through_a_cut_out_makes_no_wall_of_its_edge(tmp_path):
    """A piece beside a cooktop cut at the seam has the cut-out's edge in its outline: no wall, no front."""
    res = tc.run(synthetic.seam_top(str(tmp_path)))
    inner = [sd for q in res["cut"][id(res["wholes"][0])] for sd in q.sides if sd.inner]
    assert len(inner) == 6 and {sd.color for sd in inner} == {"red"} and {sd.role for sd in inner} == {"cut-out"}
    assert _warnings(res) == [('96" top', only_red("back")), ('96" top', only_red("left end"))]        # of the top itself, as before


# ---------------------------------------------------------------------------- Task 71: a wall line further out than 1/4"
def test_a_wall_line_drawn_partly_as_an_arc_and_further_out_is_found(tmp_path):
    """The shop, 2026-12-21, on a range splash: "agent did not notice the wall line on the right". It runs 3/4" from the
    edge, below as a line, above as an arc bowed 1/32": found, measured, and asked with the number."""
    res = tc.run(synthetic.far_wall(str(tmp_path)))
    (row,) = [g for g in res["gaps"] if g.get("far")]
    assert row["side"].name == "right end" and [s.kind for s in row["far"]] == ["LINE", "ARC"] and row["cover"] > 0.99
    assert row["gap"][0] == pytest.approx(0.75, abs=0.001) and row["gap"][2] == pytest.approx(0.78, abs=0.005)
    assert _warnings(res) == [('60" × 17 1/2" splash', '3/4" to the wall on the right: on purpose?')]
    (f,) = [f for f in res["findings"] if f.severity == "WARNING"]
    assert f.email["note"] == '**3/4"** to the wall: on purpose?' and f.lines[-1] == f"Ask {tc.TEMPLATER}: 3/4\" to the wall on the right: on purpose?"
    assert not any("stone splash" in ln for ln in f.lines)
    deep = tc.run(synthetic.far_wall(str(tmp_path), gap=1.25))                 # a 3 cm splash stands on the other wall?
    (f,) = [f for f in deep["findings"] if f.severity == "WARNING"]
    assert f.title == '1 1/4" to the wall on the right: on purpose?' and "room for the splash on that wall?" in f.lines[1]


@pytest.mark.parametrize("kw", [dict(gap=1.6), dict(tilt=1.0), dict(share=0.4)])
def test_a_line_too_far_leaning_or_too_short_is_no_wall_line(tmp_path, kw):
    res = tc.run(synthetic.far_wall(str(tmp_path), **kw))
    assert not [g for g in res["gaps"] if g.get("far")]
    assert _warnings(res) == [('60" × 17 1/2" splash', only_red("right end"))]


def test_an_arc_that_bows_is_not_read_as_a_straight_wall(tmp_path):
    res = tc.run(synthetic.far_wall(str(tmp_path), bow=0.2))
    (row,) = [g for g in res["gaps"] if g.get("far")]
    assert [s.kind for s in row["far"]] == ["LINE"] and row["cover"] == pytest.approx(0.5, abs=0.01)      # the line alone


def test_a_wall_line_beside_the_edge_is_measured_as_before(tmp_path):
    res = tc.run(synthetic.far_wall(str(tmp_path), gap=0.125))
    assert not [g for g in res["gaps"] if g.get("far")] and _warnings(res) == []
