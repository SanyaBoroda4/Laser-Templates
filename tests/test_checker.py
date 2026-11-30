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


def test_island_ends_are_a_question_not_a_warning(tmp_path):
    path = synthetic.island(str(tmp_path))
    assert not findings(path, "R1", "WARNING")
    assert any("no wall edge" in f.title for f in findings(path, "R1", "CHECK"))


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


@pytest.mark.parametrize("name,kind", [
    ("jane doe - master", "vanity"), ("jane doe - drybar", "bar"), ("jane doe - perimeter", "kitchen"),
    ("jane doe - hearth", "fireplace"), ("jane doe - mud room", None),
])
def test_job_type_from_file_name(name, kind):
    assert tc.job_from_filename(f"{name}_Exploded View.dxf")["type"] == kind


def test_templater_name_comes_from_the_environment(tmp_path):
    assert tc.TEMPLATER in ("the templater", os.environ.get("TEMPLATER_NAME"))
