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


# ---------------------------------------------------------------------------- R3f: does the sink fit between the panels?
def sink_fit_of(path, email=None):
    res = tc.run(path, email)
    (fit,) = [r["fit"] for r in res["survey"] if r.get("fit")]        # one sink: the outline is not a second cabinet
    return res, fit, [f for f in res["findings"] if f.rule == "R3" and f.title.startswith("sink")]


def test_sink_with_room_on_each_side_gives_no_fit_finding(tmp_path):
    res, fit, fs = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1))
    assert not fs, titles(fs)
    assert (fit["how"], round(fit["sink"], 3), round(fit["left"], 3), round(fit["right"], 3)) == ("outline", 28.0, 3.0, 3.0)
    (cab,) = tc.sink_cabinets(res["survey"])
    assert cab["short"] == '34" wide × 21 3/4" deep (72" top, customer\'s sink), sink 28" (6" spare)'
    assert cab["fit"]["installers"] is False
    (r3,) = [f for f in res["findings"] if f.rule == "R3"]
    assert r3.severity == "INFO" and "Sink outline drawn round the cut-out, 1\" past it" in " ".join(r3.lines)


def test_sink_that_barely_fits_carries_the_installers_line(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27.25, lip=1, shift=0.125))
    assert f.severity == "WARNING" and f.title == 'sink barely fits between the cabinet panels: 1/4" free on the right'
    assert f.lines[-1] == tc.INSTALLERS_LINE == "Installers: put the sink in the cabinet before the countertop goes on."
    assert f.at == pytest.approx((35.125, 13.0))                                       # the sink


def test_sink_past_a_panel_line_says_how_far_to_move_the_cut_out(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1, shift=3.5))
    assert f.severity == "WARNING"
    assert f.title == 'sink runs 1/2" past the right panel line: the cut-out must move 3 1/2" left to centre it'
    assert 'on the right the sink runs 1/2" (0.500) past the panel line' in f.lines[1]
    assert tc.INSTALLERS_LINE not in f.lines                                          # 3" a side once it is centred


def test_sink_wider_than_the_space_is_critical(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=29, lip=1))
    assert f.severity == "CRITICAL" and f.title == 'sink does not fit between the cabinet panels: 1" too wide'
    assert round(fit["spare"], 3) == -1.0


def test_sink_size_not_known_and_the_cut_out_near_a_panel_is_asked(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27, lip=None, shift=0.5))
    assert fit["sink"] is None
    assert f.severity == "CHECK" and f.title == "sink's outer size not known, and the cut-out is 1\" from the right panel"
    _, _, fs = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=34, cut=27, lip=None))   # 3 1/2" a side: nothing to ask
    assert not fs, titles(fs)


def test_the_lip_stated_in_the_email_gives_the_sink_size(tmp_path):
    _, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27, lip=None), "Customer's sink, lip 1 1/4 inch.")
    assert fit["how"] == "lip in the email" and round(fit["sink"], 3) == 29.5
    assert f.severity == "WARNING" and f.lines[-1] == tc.INSTALLERS_LINE
    assert "the cut-out 27\" plus 1 1/4\" a side (the 1 1/4\" lip stated in the email)" in f.lines[0]


def test_a_corner_sink_at_45_degrees_like_the_reference_case(tmp_path):
    """30" between the panels, a 29 7/8" sink 1 1/8" outside the cut-out, the cut-out 31/32" right of the centre."""
    res, fit, (f,) = sink_fit_of(synthetic.sink_fit(str(tmp_path), box=30, cut=27.625, lip=1.125, shift=0.96875, angle=45))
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
