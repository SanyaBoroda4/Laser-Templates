"""Tests of how a waterjet run ends (Task 73; the shop, 2026-12-22: "it looks like waterjet always goes a little bit away after it finishes
the cut - so we need to check it for every waterjet cut so it safely going away"): it moves away from the stone, and only then goes off.
Each planted end beside its clean twin; every program is made up.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
from cnc import limits, report  # noqa: E402
from test_cnc import flagged, found, jets, run  # noqa: E402

RIGHT, END = 50.0, 9.3       # the top's right edge, and how far up it the run round the top's front right corner cuts


def corner_job(rounded=(1,)):
    """A top whose rounded front right corner the waterjet cuts (step 9), and a second piece 2" to its right."""
    return syn.Job(name="made-up way out", slab=syn.scan(90, 40),
                   pieces=[syn.Piece(syn.rect(10, 8, 40, 20), radius={k: 1.0 for k in rounded}), syn.Piece(syn.rect(52, 8, 20, 20))])


def ends(tmp_path, out, job=None):
    """The program with the last move of its waterjet run to `out` (None: as the CAM makes it)."""
    job = job or corner_job()
    ops = syn.plan(job)
    (r,) = jets(ops)
    assert r["path"][-1][2] == pytest.approx((RIGHT, END))
    if out is not None:
        r["out"] = out
    return run(tmp_path, job, ops)


def way(res, *levels):
    return [f for f in found(res, "A2") if f.numbers.get("kind") == "way out" and (not levels or f.level in levels)]


@pytest.mark.parametrize("out, away", [(None, 0.0625), ((RIGHT + limits.WAY_OUT, END), 0.05), ((RIGHT + 0.10, END), 0.10), ((RIGHT + 1.0, END + 0.5), 1.0)])
def test_a_run_that_moves_away_before_it_stops_is_one_line_for_the_program(tmp_path, out, away):
    res = ends(tmp_path, out)
    assert flagged(res) == []
    (i,) = way(res)
    assert i.level == "INFO" and i.title == "Waterjet: its one run moves away before it stops." and i.numbers["least"] == pytest.approx(away, abs=1e-6)


@pytest.mark.parametrize("out, level, piece, verdict, words", [
    ((RIGHT, END), "WARNING", "A", "no move", "the waterjet goes off where its last cut ends, at piece A's edge, with no move away from the stone."),
    ((RIGHT + 0.02, END), "CRITICAL", "A", "against", "the waterjet goes off against piece A's edge, under 1/32\" (0.02) from it."),
    ((RIGHT - 0.4, END), "CRITICAL", "A", "inside", "the waterjet goes off in piece A, 13/32\" inside its edge."),
    ((52.6, END), "CRITICAL", "B", "inside", "the waterjet goes off in piece B, 19/32\" inside its edge."),
    ((RIGHT + 3.5, 7.0), "CRITICAL", "B", "crosses", "on its way out, after its cut, the waterjet runs 1/32\" into piece B."),
])
def test_a_run_that_ends_on_against_or_through_finished_stone(tmp_path, out, level, piece, verdict, words):
    res = ends(tmp_path, out)
    (f,) = flagged(res)
    assert (f.rule, f.level, f.step, f.piece, f.numbers["verdict"]) == ("A2", level, 9, piece, verdict)
    assert f.title.startswith("Step 9: " + words) and f.advice and f.at is not None
    assert not way(res, "INFO")                                                  # nothing says that every run ends well
    row = next(r for r in report.to_dict(res)["findings"] if r["rule"] == "A2" and r["level"] == level)
    assert row["at"] == pytest.approx([f.at[0], f.at[1]], abs=1e-3)              # its place, for the sheet and the close-up


def test_a_piece_taken_off_at_a_pause_is_no_stone_on_the_way(tmp_path):
    """The neighbour the run would end in is off the table by then."""
    job = corner_job()
    ops = syn.plan(job)
    (r,) = jets(ops)
    r["out"] = (52.15, END)
    first, second = ([o for o in ops if o["piece"] == k] for k in (0, 1))
    for name, stop, want in (("lies there", [], ["CRITICAL"]), ("off", [syn.pause()], [])):
        (tmp_path / name).mkdir()
        res = run(tmp_path / name, job, second + stop + first)
        assert [p["pieces"] for p in report.to_dict(res)["pauses"]] == [["B"]] * len(stop) and [f.level for f in flagged(res)] == want, name


def test_the_sheet_says_in_one_line_that_every_run_ends_well(tmp_path):
    import matplotlib.pyplot as plt
    from cnc import picture
    for name, job, want in (("one", corner_job(), "Waterjet: its one run moves away before it stops."),
                            ("two", corner_job((0, 1)), "Waterjet: both runs move away before they stop."),
                            ("many", syn.kitchen_l(), "Waterjet: all 8 runs move away before they stop.")):
        (tmp_path / name).mkdir()
        fig, _, _ = picture.draw(run(tmp_path / name, job))
        try:
            assert want in [t.get_text() for t in fig.axes[2].texts]
        finally:
            plt.close(fig)


def test_a_tilted_run_is_judged_too(tmp_path):
    """A run with the waterjet at an angle, written out move by move: its last cut ends on the edge and the jet goes off right there."""
    job = corner_job()

    def tilt(lines):
        return [x for ln in lines for x in ([ln, "SJ15_MITER_ANGLE(45.5)"] if ln == "SJ4_WATERJET_CUT_ON" else [ln])]
    res = {}
    for name, out in (("away", None), ("stays", (RIGHT, END))):
        (tmp_path / name).mkdir()
        ops = syn.plan(job)
        if out:
            jets(ops)[0]["out"] = out
        res[name] = run(tmp_path / name, job, ops, edit_program=tilt)
        assert [s.angle for s in res[name]["st"].steps if s.kind == "jet"] == [45.5]
    assert [f.level for f in way(res["away"])] == ["INFO"] and [f.level for f in way(res["stays"])] == ["WARNING"]
