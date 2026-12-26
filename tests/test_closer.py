"""checker/closer.py (Task 79): a drawing with its empty bands shortened, for the big photo of an area too full for its texts. "Then empty
bands get shorter (never a measured opening)": what the check found stays what it is, only its place moves. Made-up drawings only."""
import collections
import copy
import math
import os
import sys

import pytest
import shapely
from shapely.geometry import Point

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "checker"))
sys.path.insert(0, HERE)

import closer  # noqa: E402
import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from test_sink_panels import drawn  # noqa: E402


def near_panel(folder):
    """A sink 7/8" from the right panel of its cabinet and 1 9/16" from the left one (Task 85)."""
    return drawn(folder, 1.5625, 0.875)


APART = [synthetic.two_groups, synthetic.crowded_l, synthetic.kitchen_splash, synthetic.island_sink, synthetic.sink_and_cooktop, synthetic.gappy_kitchen,
         synthetic.range_splash, synthetic.bar_knee_wall, synthetic.square_corners, synthetic.seam_gap, synthetic.sink_fit, synthetic.three_levels,
         synthetic.mitered_island, synthetic.waterfalls, synthetic.line_off_center, synthetic.cut_off_center, synthetic.black_corner, synthetic.farmhouse,
         near_panel]


def spread(folder, make, by=70.0):
    """A made-up drawing and the same one again `by` inches to the right of it and above it: two areas far apart, in one file."""
    path = make(str(folder))
    import ezdxf
    from ezdxf import bbox
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    box, first = bbox.extents(msp), list(msp)
    for e in first:
        again = e.copy()
        msp.add_entity(again)
        again.translate(box.size.x + by, box.size.y + by, 0)
    doc.saveas(path)
    return tc.run(path)


def marked(res):
    return [(i, f) for i, f in markup.numbered(res) if f.at is not None]


@pytest.mark.parametrize("make", APART, ids=lambda f: f.__name__)
def test_every_finding_keeps_its_line_and_every_piece_its_shape(tmp_path, make):
    """The copy: each piece only moved, the bands between them at most KEEP wide (from one's wall line to the next one's), each finding on the
    same spot of the same piece."""
    res = spread(tmp_path, make)
    near = closer.closer(dict(res, marked=marked(res)))
    assert near is not None and len(near["pieces"]) == len(res["pieces"])
    for p, q in zip(res["pieces"], near["pieces"]):
        d = q.bbox[0] - p.bbox[0], q.bbox[1] - p.bbox[1]
        assert shapely.affinity.translate(p.poly, *d).equals_exact(q.poly, 1e-6) and p.label == q.label
        for a, b in zip(p.sides, q.sides):
            assert math.dist((a.middle[0] + d[0], a.middle[1] + d[1]), b.middle) < 1e-6 and a.length == pytest.approx(b.length)
    boxes = sorted((p.bbox[0], p.bbox[2]) for p in near["pieces"])
    end = boxes[0][1]
    for lo, hi in boxes:
        assert lo - end <= closer.KEEP + 1
        end = max(end, hi)
    for (i, f), (j, g) in zip(marked(res), near["marked"]):
        under, now = [[k for k, p in enumerate(r["pieces"]) if p.poly.distance(Point(x.at)) < 1e-6] for r, x in ((res, f), (near, g))]
        assert i == j and f.title == g.title and f.lines == g.lines and under == now
        if under:
            p, q = res["pieces"][under[0]], near["pieces"][under[0]]
            assert math.dist((f.at[0] - p.bbox[0], f.at[1] - p.bbox[1]), (g.at[0] - q.bbox[0], g.at[1] - q.bbox[1])) < 1e-6


@pytest.mark.parametrize("make", APART, ids=lambda f: f.__name__)
def test_a_photo_of_the_shortened_drawing_follows_every_rule(tmp_path, make):
    """What the check stored as a place and closer() does not move would leave a mark behind: painted.problems() measures each one."""
    res = spread(tmp_path, make)
    near = closer.closer(dict(res, marked=marked(res)))
    markup.assign_labels(res)
    found = [(i, f) for i, f in near["marked"] if f.severity in ("CRITICAL", "WARNING", "CHECK")]
    with painted.watching(files=False) as seen:
        markup.area_photo(dict(near, letter=res["letter"], labels=res["labels"], names=res["names"]), found, res["labels"], str(tmp_path / "p.png"))
    assert [x for x in painted.problems(near, seen[0]) if not x.startswith("no room for")] == []
    assert sorted([*seen[0].pins, *(w for w in seen[0].left if w in res["labels"].values())]) == sorted(res["labels"][i] for i, _ in found)


@pytest.mark.parametrize("make", [synthetic.square_corners, synthetic.black_corner, synthetic.kitchen_splash, synthetic.range_pair, near_panel],
                         ids=lambda f: f.__name__)
def test_the_words_at_the_walls_and_the_corners_stay_on_the_shortened_photo(tmp_path, make):
    """A place that was moved differs in its last digits from the same place moved along with something else. Compared to the last one, whole pieces had pins
    without their words (Task 85). There may be more of them, for there is more room. (70.3": a distance that no float holds exactly.)"""
    res, words = spread(tmp_path, make, by=70.3), []
    markup.assign_labels(res)
    for r in (dict(res, marked=marked(res)), closer.closer(dict(res, marked=marked(res)))):
        found = [(i, f) for i, f in r["marked"] if f.severity in ("CRITICAL", "WARNING", "CHECK")]
        with painted.watching(files=False) as seen:
            markup.area_photo(dict(r, letter=res["letter"], labels=res["labels"], names=res["names"]), found, res["labels"], str(tmp_path / "p.png"))
        words.append(collections.Counter(w for w in seen[0].texts if w.startswith(("installation gap", "wall ", "no radius")) or "drawn black" in w
                                         or "to the panel" in w))
    assert words[0] and not words[0] - words[1]


def test_the_checks_own_result_is_not_touched(tmp_path):
    res = spread(tmp_path, synthetic.crowded_l)
    before = copy.deepcopy([(p.poly.wkt, [sd.middle for sd in p.sides]) for p in res["pieces"]]), [f.at for f in res["findings"]]
    closer.closer(dict(res, marked=marked(res)))
    assert ([(p.poly.wkt, [sd.middle for sd in p.sides]) for p in res["pieces"]], [f.at for f in res["findings"]]) == before


def test_an_opening_that_is_measured_is_never_shortened(tmp_path):
    """A range between two tops: its arrow runs across the band. Two tops 30" apart with a range stay 30" apart."""
    res = tc.run(synthetic.range_pair(str(tmp_path)))
    assert res["ranges"] and closer.closer(dict(res, marked=[])) is None
    near = closer.closer(dict(spread(tmp_path, synthetic.range_pair), marked=[]))
    for r in near["ranges"]:
        assert [math.dist(a, b) for a, b in r["arrows"]] == pytest.approx(r["values"], abs=1e-6)


def test_a_drawing_with_no_empty_band_has_no_shorter_copy(tmp_path):
    for make in (synthetic.vanity, synthetic.kitchen_splash, synthetic.island):
        assert closer.closer(dict(tc.run(make(str(tmp_path))), marked=[])) is None


def test_a_second_time_changes_nothing(tmp_path):
    """Run on its own copy it must find nothing left to shorten: else the marks, moved once, would stand beside their lines."""
    near = closer.closer(dict(spread(tmp_path, synthetic.kitchen_run), marked=[]))
    again = closer.closer(near)
    assert again is None or all(p.poly.equals_exact(q.poly, 1e-6) for p, q in zip(near["pieces"], again["pieces"]))


def test_a_sinks_frame_moves_with_its_cabinet(tmp_path):
    """Its places are distances along its own two directions, not points: they move too."""
    res = spread(tmp_path, synthetic.sink_fit)
    near = closer.closer(dict(res, marked=[]))
    fits = [[(p, r["fit"]) for p in x["pieces"] for r in x["survey"] if r.get("fit") and r["piece"] is p] for x in (res, near)]
    assert len(fits[0]) == len(fits[1]) == 2
    for (p, a), (q, b) in zip(*fits):
        d, u, v = (q.bbox[0] - p.bbox[0], q.bbox[1] - p.bbox[1]), a["_frame"]["rt"], a["_frame"]["n_in"]
        for key in closer.ALONG:
            assert b["_frame"][key] - a["_frame"][key] == pytest.approx(tc.dot(d, u), abs=1e-6), key
        for key in (k for k in closer.INWARD if k in a["_frame"]):
            assert b["_frame"][key] - a["_frame"][key] == pytest.approx(tc.dot(d, v), abs=1e-6), key


@pytest.mark.parametrize("make", [synthetic.mitered_island, synthetic.waterfalls, synthetic.line_off_center, synthetic.cut_off_center],
                         ids=lambda f: f.__name__)
def test_joints_and_a_sinks_center_move_with_their_pieces(tmp_path, make):
    """Task 80: both sides of a mitered joint are sides of the pieces in the copy, an apron's edge is its own, and the center of a sink stays where
    it is on its piece, with the middle of its cabinet."""
    res = spread(tmp_path, make)
    near = closer.closer(dict(res, marked=marked(res)))
    assert len(near["joints"]) == len(res["joints"]) and len(near["centers"]) == len(res["centers"]) and (res["joints"] or res["centers"])
    for j in near["joints"]:
        for e in (j["a"], j["b"]):
            assert any(p is e.piece for p in near["pieces"]) and any(sd is e.side for sd in e.piece.sides)
        assert any(j["low"] is p for p in near["pieces"]) == (j["low"] is not None)
    assert all(any(sd is p.hung for sd in p.sides) for p in near["pieces"] if p.hangs)
    for a, b in zip(res["centers"], near["centers"]):
        p, q = a["piece"], b["piece"]
        assert any(q is x for x in near["pieces"])
        for u, v in [(a["at"], b["at"]), *zip(a["pts"], b["pts"]), *zip(a["ends"], b["ends"])]:
            assert (v[0] - q.bbox[0], v[1] - q.bbox[1]) == pytest.approx((u[0] - p.bbox[0], u[1] - p.bbox[1]), abs=1e-6)
