"""Tests for the pictures (checker/markup.py), the finding anchors and the appliance-edge rule. Made-up drawings only."""
import json
import os
import subprocess
import sys

import pytest
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import markup  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

DRAWINGS = [synthetic.vanity, synthetic.kitchen_run, synthetic.island, synthetic.square_corners, synthetic.open_outline,
            synthetic.vanity_return, synthetic.bar_knee_wall, synthetic.island_offset, synthetic.island_skewed,
            synthetic.island_open_side, synthetic.no_area, synthetic.range_end, synthetic.sink_fit, synthetic.seam_top,
            synthetic.stepped_front, synthetic.cutout, synthetic.island_sink, synthetic.kitchen_splash, synthetic.range_pair,
            synthetic.wall_gap, synthetic.wedge_bar, synthetic.hearth, synthetic.surround, synthetic.dropped_line,
            synthetic.raised_bar, synthetic.bar_on_knee_wall, synthetic.l_bar]
MARKED = ("CRITICAL", "WARNING", "CHECK")


# ---------------------------------------------------------------------------- R6: appliance edge
def test_square_corner_at_a_yellow_appliance_edge_is_not_flagged(tmp_path):
    res = tc.run(synthetic.range_end(str(tmp_path)))
    assert not [f for f in res["findings"] if f.rule == "R6" and f.severity == "WARNING"]
    (c,) = [c for c in res["corners"] if c["verdict"] == "appliance edge"]
    assert c["stone"] == "outside" and set(c["colors"]) == {"green", "yellow"}
    (info,) = [f for f in res["findings"] if f.rule == "R6" and f.severity == "INFO"]
    assert info.title == "corners: 0 with a radius, 3 square at a wall, 1 at an appliance edge, 0 flagged"
    assert any(ln.startswith("Square at an appliance edge (yellow), no radius needed:") for ln in info.lines)


def test_square_corner_between_two_green_edges_is_still_flagged(tmp_path):
    res = tc.run(synthetic.square_corners(str(tmp_path)))
    assert "square outside corner, no radius" in [f.title for f in res["findings"] if f.rule == "R6" and f.severity == "WARNING"]
    assert not [c for c in res["corners"] if c["verdict"] == "appliance edge"]


# ---------------------------------------------------------------------------- anchors
@pytest.mark.parametrize("make", DRAWINGS)
def test_every_marked_finding_has_an_anchor(tmp_path, make):
    res = tc.run(make(str(tmp_path)))
    for f in res["findings"]:
        if f.severity in MARKED or f.piece not in ("job", "drawing"):
            assert f.at is not None, (f.rule, f.title)
            assert len(f.at) == 2 and all(isinstance(v, float) for v in f.at)
    data = tc.to_dict(res)
    assert all("at" in f for f in data["findings"])
    assert all(f["at"] is not None for f in data["findings"] if f["severity"] in MARKED)
    json.dumps(data)


def test_anchors_point_at_the_right_place(tmp_path):
    res = tc.run(synthetic.square_corners(str(tmp_path)))
    flagged = sorted(tuple(round(v, 3) for v in c["at"]) for c in res["corners"] if c["verdict"] == "flag")
    r6 = sorted(tuple(round(v, 3) for v in f.at) for f in res["findings"] if f.rule == "R6" and f.severity == "WARNING")
    assert r6 == flagged                                                   # R6: the corner itself
    res = tc.run(synthetic.bar_knee_wall(str(tmp_path)))
    (check,) = [f for f in res["findings"] if f.rule == "R5" and f.severity == "CHECK"]
    assert check.at == next(r["point"] for r in res["returns"] if r["black"])   # R5: where the wall ends
    res = tc.run(synthetic.no_area(str(tmp_path)))
    (r3,) = [f for f in res["findings"] if f.rule == "R3" and not f.title.startswith("cut-out setbacks")]
    assert r3.at == pytest.approx((30.0, 13.25))                           # R3: the middle of the sink cabinet box


# ---------------------------------------------------------------------------- the pictures
@pytest.mark.parametrize("make", DRAWINGS)
def test_the_markup_renders_for_every_made_up_drawing(tmp_path, make):
    out = tmp_path / "markup.png"
    markup.markup_sheet(tc.run(make(str(tmp_path))), str(out))
    with Image.open(out) as img:
        assert img.size == (3900, 2250)


@pytest.mark.parametrize("make,kinds", [
    (synthetic.square_corners, ["corner"]),                 # R6 warning (the wall jog's corners are not flagged)
    (synthetic.bar_knee_wall, ["black"]),                   # a stretch drawn black
    (synthetic.vanity, []), (synthetic.island_offset, []), (synthetic.range_end, []), (synthetic.vanity_return, []),
    (synthetic.kitchen_run, []), (synthetic.no_area, []), (synthetic.sink_fit, []),
    (synthetic.hearth, []), (synthetic.surround, []),       # fireplace pieces: square corners are not judged (R8)
])
def test_detail_only_for_real_problems(tmp_path, make, kinds):
    assert [it["kind"] for it in markup.detail_items(tc.run(make(str(tmp_path))))] == kinds


def test_detail_sheet_renders_and_keeps_black_stretches_first(tmp_path):
    sq, bar = tc.run(synthetic.square_corners(str(tmp_path))), tc.run(synthetic.bar_knee_wall(str(tmp_path)))
    entries = [("square", sq, it) for it in markup.detail_items(sq)] * 8 + [("bar", bar, it) for it in markup.detail_items(bar)]
    assert len(entries) == 9
    out = tmp_path / "detail.png"
    markup.detail_sheet(entries, str(out))
    with Image.open(out) as img:
        assert img.size == (3900, 2250)


def test_the_command_line(tmp_path):
    dxfs = [synthetic.square_corners(str(tmp_path)), synthetic.vanity(str(tmp_path))]
    (tmp_path / "email.txt").write_text("lip 1 inch", encoding="utf-8")
    done = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "checker", "markup.py"), str(tmp_path / "out"),
                           "--email", str(tmp_path / "email.txt")] + dxfs, capture_output=True, text=True, check=True)
    result = json.loads(done.stdout)
    assert [os.path.basename(m["png"]) for m in result["markups"]] == ["markup-0.png", "markup-1.png"]
    assert result["detail"].endswith("detail.png") and result["panels"] == 1
    bad = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "checker", "markup.py"), str(tmp_path / "out2"),
                          str(tmp_path / "missing_Exploded View.dxf"), dxfs[1]], capture_output=True, text=True, check=True)
    result = json.loads(bad.stdout)
    assert result["markups"][0]["png"] is None and result["markups"][0]["error"]
    assert result["markups"][1]["png"] and result["detail"] is None


def test_a_sink_that_does_not_fit_gets_a_close_up_with_the_free_space(tmp_path):
    res = tc.run(synthetic.sink_fit(str(tmp_path), box=30, cut=27.625, lip=1.125, shift=0.96875, angle=45))
    (item,) = markup.detail_items(res)
    assert item["kind"] == "sink" and item["fit"]["level"] == "WARNING"
    fr = item["fit"]["_frame"]
    assert round(fr["s1"] - fr["sR"], 3) == 0.906 and round(fr["s0"] - fr["sL"], 3) == 1.031      # 29/32" past, 1 1/32" free
    markup.markup_sheet(res, str(tmp_path / "m.png"))
    markup.detail_sheet([(None, res, item)], str(tmp_path / "d.png"))
    for name in ("m.png", "d.png"):
        with Image.open(tmp_path / name) as img:
            assert img.size == (3900, 2250)
    ok = tc.run(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1))                # fits with room: no close-up
    assert markup.detail_items(ok) == []


# ---------------------------------------------------------------------------- R8: fireplace jobs
def test_a_fireplace_markup_shows_the_flat_edge_and_nothing_about_cabinet_lines(tmp_path, monkeypatch):
    seen, real = [], markup.label

    def spy(ax, lay, x, y, text, *a, **k):
        seen.append(text)
        return real(ax, lay, x, y, text, *a, **k)
    monkeypatch.setattr(markup, "label", spy)
    for make in (synthetic.hearth, synthetic.surround):
        markup.markup_sheet(tc.run(make(str(tmp_path))), str(tmp_path / "m.png"))
    assert seen.count('flat 1 1/2"') == 2                    # one on each flat (yellow) stretch of the hearth
    assert not [t for t in seen if "cabinet" in t], seen
    seen.clear()
    markup.markup_sheet(tc.run(synthetic.vanity(str(tmp_path), cabinet_lines=False)), str(tmp_path / "v.png"))
    assert "no cabinet line" in seen                         # a counter still gets it


# ---------------------------------------------------------------------------- R1 steps, R1r raised bars, R0 outlines
def labels_drawn(monkeypatch, res, path):
    seen, real = [], markup.label

    def spy(ax, lay, x, y, text, *a, **k):
        seen.append(text)
        return real(ax, lay, x, y, text, *a, **k)
    monkeypatch.setattr(markup, "label", spy)
    markup.markup_sheet(res, str(path))
    return seen


def test_a_raised_bar_and_its_knee_wall_on_the_markup(tmp_path, monkeypatch):
    res = tc.run(synthetic.raised_bar(str(tmp_path)))
    seen = labels_drawn(monkeypatch, res, tmp_path / "m.png")
    assert '60" top  ·  raised bar' in seen and 'knee wall 6"' in seen and "no cabinet line" not in seen
    minx, maxx, miny, maxy = markup.extent(res)              # the sheet frames the outline too, not only the pieces
    assert miny == pytest.approx(-16.0)


def test_a_cabinet_line_that_drops_is_labelled_where_it_drops(tmp_path, monkeypatch):
    seen = labels_drawn(monkeypatch, tc.run(synthetic.dropped_line(str(tmp_path))), tmp_path / "m.png")
    assert 'drops to 7/16"' in seen and '1 1/2"' in seen and "no cabinet line" not in seen
