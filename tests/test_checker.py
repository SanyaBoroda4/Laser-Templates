"""Tests on made-up drawings. Real templates are customer data and stay out of this repository."""
import os
import sys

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


def test_correct_vanity_passes(tmp_path):
    path = synthetic.vanity(str(tmp_path))
    bad = [f for f in findings(path) if f.severity in ("CRITICAL", "WARNING")]
    assert not bad, titles(bad)


def test_vanity_without_overhang_is_critical(tmp_path):
    """The green edge was drawn on the cabinet: no black cabinet line inside it."""
    path = synthetic.vanity(str(tmp_path), cabinet_lines=False)
    crit = findings(path, "R1", "CRITICAL")
    assert any("overhang not added" in f.title for f in crit), titles(crit)


def test_vanity_with_kitchen_overhang_is_flagged(tmp_path):
    path = synthetic.vanity(str(tmp_path), overhang=1.5)
    warn = findings(path, "R1", "WARNING")
    assert any("1 1/2\"" in f.title for f in warn), titles(warn)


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


def test_island_side_with_no_cabinet_line_is_still_critical(tmp_path):
    path = synthetic.island_open_side(str(tmp_path))
    crit = findings(path, "R1", "CRITICAL")
    assert [f.title for f in crit] == ["overhang not added"]
    assert island_sides(path)["top"]["min"] is None and island_sides(path)["top"]["short"] == "top: no cabinet line"


def test_no_area_name_with_a_sink_and_kitchen_depth_is_a_kitchen(tmp_path):
    res = tc.run(synthetic.no_area(str(tmp_path)))
    assert res["job"]["area"] == "" and res["job"]["type"] == "kitchen" and res["job"]["guessed"]
    r1 = [f for f in res["findings"] if f.rule == "R1"]
    assert ("NOTE", "job type guessed: kitchen (no area name in the file name)") in [(f.severity, f.title) for f in r1]
    assert not [f for f in r1 if "not known" in f.title]
    assert "type: kitchen (guessed)" in tc.report(res).splitlines()[0]
    assert tc.to_dict(res)["job"]["type_guessed"] is True


def test_no_area_name_and_vanity_depth_asks_once(tmp_path):
    res = tc.run(synthetic.no_area(str(tmp_path), depth=22.0))
    assert res["job"]["type"] is None and not res["job"]["guessed"]
    unknown = [f for f in res["findings"] if "not known" in f.title]
    assert [(f.severity, f.piece, f.title) for f in unknown] == [("CHECK", "job", "job type not known: overhang standards not checked")]
    assert unknown[0].lines[:2] == ['60" top, front (59 3/4"), front: 1 1/2" (1.500-1.500) past the cabinet line.',
                                    '60" top, right end (21 3/4"), exposed side: 1" (1.000-1.000) past the cabinet line.']


def test_an_unknown_area_name_still_asks_per_edge(tmp_path):
    """Only a file with NO area name gets the one question; an area name the agent does not know is asked per edge."""
    path = synthetic.kitchen_run(str(tmp_path), name="demo - mud room")
    assert len([f for f in findings(path, "R1", "CHECK") if "job type not known" in f.title]) == 2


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
    """A square polished outside corner and a square inside corner both need a radius."""
    path = synthetic.square_corners(str(tmp_path))
    warn = findings(path, "R6", "WARNING")
    kinds = sorted(f.title for f in warn)
    assert kinds == ["square inside corner, no radius", "square outside corner, no radius"], kinds


def test_corner_between_walls_is_not_flagged(tmp_path):
    path = synthetic.square_corners(str(tmp_path))
    res = tc.run(path)
    walls = [c for c in res["corners"] if c["verdict"] == "wall"]
    assert len(walls) >= 2


def test_uncoloured_outline_piece_is_asked_about(tmp_path):
    path = synthetic.vanity(str(tmp_path), black_corner=True)
    check = findings(path, "R0", "CHECK")
    assert any("no finish colour" in f.title for f in check), titles(check)


def test_open_outline_is_reported_not_crashed(tmp_path):
    path = synthetic.open_outline(str(tmp_path))
    crit = findings(path, "R0", "CRITICAL")
    assert any("no closed piece outline" in f.title for f in crit), titles(crit)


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
    (check,) = [f for f in res["findings"] if f.rule == "R5" and f.severity == "CHECK"]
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
    assert set(one) == {"piece", "side", "onto", "color", "straight", "corner", "corner_r", "depth", "red", "wall_end_mark",
                        "point", "black", "match", "match_depth", "short"}
    assert __import__("json").dumps(data)                                           # plain data only
    section = data["report"].split("POLISH WHERE THE WALL ENDS", 1)[1].split("\n\n", 1)[0]
    assert section.count("\n  ") == 4 and "BLACK" in section and "likely as the right edge, at the bottom edge" in section
    plain = tc.to_dict(tc.run(synthetic.vanity(str(tmp_path))))
    assert plain["polish_returns"] == []
    assert "POLISH WHERE THE WALL ENDS" in plain["report"] and plain["report"].split("POLISH WHERE THE WALL ENDS", 1)[1].split("\n")[1] == "  none"


@pytest.mark.parametrize("name,kind", [
    ("jane doe - master", "vanity"), ("jane doe - drybar", "bar"), ("jane doe - perimeter", "kitchen"),
    ("jane doe - hearth", "fireplace"), ("jane doe - mud room", None),
])
def test_job_type_from_file_name(name, kind):
    assert tc.job_from_filename(f"{name}_Exploded View.dxf")["type"] == kind


def test_templater_name_comes_from_the_environment(tmp_path):
    assert tc.TEMPLATER in ("the templater", os.environ.get("TEMPLATER_NAME"))
