"""Tests of the pause in a program (Task 73): the operator takes stone off the table there and goes on, so a later slot into its place
is no finding, and what he has to do is told instead. Each case with its twin without the pause. Every program is made up.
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
from cnc import checks, mpf, report  # noqa: E402
from test_cnc import blade, flagged, found, run  # noqa: E402


def alone(job, k):
    """The cuts of one piece as if nothing lay beside it: every cut to its full length, its slots into whatever is there."""
    return [dict(o, piece=k) for o in syn.plan(syn.Job(name=job.name, slab=job.slab, pieces=[job.pieces[k]]))]


def beside():
    """Two pieces an inch apart. The left one (B, the smaller) is cut first; the slots of the right one's front and back cuts then run
    3 5/16" into its place. Returns (job, the left one's cuts, the right one's)."""
    job = syn.Job(name="made-up pause", slab=syn.scan(90, 40), pieces=[syn.Piece(syn.rect(10, 8, 20, 24)), syn.Piece(syn.rect(31, 12, 40, 16))])
    return job, alone(job, 0), alone(job, 1)


def pauses(res):
    return [{k: v for k, v in p.items() if k != "parts"} for p in checks.pause_lines(res["job"])]


def test_a_slot_into_the_place_of_a_piece_taken_off_at_a_pause_is_no_finding(tmp_path):
    job, left, right = beside()
    for d in ("a", "b", "c"):
        (tmp_path / d).mkdir()
    planted = run(tmp_path / "a", job, left + right)                             # no pause: B still lies there
    assert [(f.rule, f.level, f.step, f.piece) for f in flagged(planted)] == [("C1", "CRITICAL", 5, "B"), ("C1", "CRITICAL", 7, "B")]
    assert pauses(planted) == [] and report.to_dict(planted)["pauses"] == []
    res = run(tmp_path / "b", job, left + [syn.pause()] + right)
    assert flagged(res) == [] and not found(res, "P8")                           # and both lines of the pause are known
    (p,) = pauses(res)
    assert p["text"] == 'Pause after step 4 ("Remove leftover"): take B off the table. Steps 5 and 7 run 3 5/16" into B\'s place.'
    assert (p["after"], p["said"], p["pieces"]) == (4, "Remove leftover", ["B"])
    assert [(n, lb) for n, _, lb in p["into"]] == [(5, "B"), (7, "B")] and p["into"][0][1] == pytest.approx(3.308, abs=0.001)
    assert p["text"] in report.text(res)
    (row,) = report.to_dict(res)["pauses"]                                       # what the message and the pictures are made from
    assert row["text"] == p["text"] and len(row["stone"]) == 1 and row["stone"][0][0] == pytest.approx([29.98, 31.98])
    late = run(tmp_path / "c", job, left + right[:1] + [syn.pause()] + right[1:])        # a pause one step too late helps the later one only
    assert [(f.rule, f.step) for f in flagged(late)] == [("C1", 5)]


def test_a_pause_with_no_words_is_one_too_and_words_with_no_pause_stop_nothing(tmp_path):
    job, left, right = beside()
    (tmp_path / "b").mkdir()
    res = run(tmp_path, job, left + [syn.pause(said=None)] + right)
    assert flagged(res) == [] and pauses(res)[0]["text"].startswith("Pause after step 4: take B off the table.")
    res = run(tmp_path / "b", job, left + [syn.pause(stop=False)] + right)       # the machine goes on: B is still there
    assert {f.rule for f in flagged(res)} == {"C1"} and pauses(res) == []
    (note,) = found(res, "P8", "NOTE")
    assert "a message with no pause after it" in note.lines[0]


def test_two_slots_that_overlap_stay_a_finding_whoever_is_off_the_table(tmp_path):
    """The blade then has stone on one side only: at a pause as without one. Two slots with stone left between them: the piece on the
    other side of the pause is gone, and with it the thin rest."""
    for gap, flat, paused in ((0.20, "CRITICAL", "CRITICAL"), (0.50, "WARNING", None)):
        job = syn.strips(gap=gap)
        for name, stop, want in (("flat", [], flat), ("paused", [syn.pause()], paused)):
            folder = tmp_path / f"{name}{gap}"
            folder.mkdir()
            res = run(folder, job, alone(job, 0) + stop + alone(job, 1))
            assert [(f.rule, f.level) for f in flagged(res)] == ([("A3", want)] if want else []), (gap, name)
            if want == "CRITICAL":
                assert found(res, "A3", "CRITICAL")[0].title == (
                    'Step 8 trims only 1/16" off B\'s left edge, for 40", right beside step 2\'s open slot: the blade has stone on one side only and '
                    "can slide off.")


def strip_first():
    """The top's back edge cut right across the slab, which frees the strip above it; then the other three. (job, that cut, the rest)."""
    job = syn.Job(name="made-up strip first", slab=syn.scan(120, 80), pieces=[syn.Piece(syn.rect(12, 10, 70, 26))])
    ops = syn.plan(job)
    first = blade(ops, edge=2)
    y = first["a"][1]
    first["a"], first["b"] = (121.0, y), (-1.0, y)
    return job, first, [o for o in ops if o is not first]


def test_a_left_over_taken_off_at_a_pause_is_not_spoiled_by_later_slots(tmp_path):
    job, first, rest = strip_first()
    (tmp_path / "b").mkdir()
    planted = run(tmp_path, job, [first] + rest)
    (w,) = found(planted, "A4")                       # most of it stays in one piece: a NOTE since Task 74
    assert (w.level, w.step) == ("NOTE", 3) and "(step 4 runs 3 5/8\" into it too)" in w.title and flagged(planted) == []
    res = run(tmp_path / "b", job, [first, syn.pause()] + rest)
    assert flagged(res) == [] and [f.level for f in found(res, "A4")] == ["INFO"]
    assert pauses(res)[0]["text"] == ('Pause after step 1 ("Remove leftover"): take the top part of the slab (120 1/8" × 43 15/16") off the table. '
                                      'Steps 3 and 4 run 4 3/16" into its place.')


def test_the_sheet_shows_what_comes_off_and_tells_the_operator(tmp_path):
    import matplotlib.pyplot as plt
    from cnc import picture
    for n, (job, ops) in enumerate((lambda j, a, b: (j, a + [syn.pause()] + b), lambda j, a, b: (j, [a, syn.pause()] + b))[k](*made()) for k, made in enumerate((beside, strip_first))):
        folder = tmp_path / str(n)
        folder.mkdir()
        res = run(folder, job, ops)
        fig, ax, lay = picture.draw(res)
        try:
            after = pauses(res)[0]["after"]
            words = [" ".join(t.get_text().split()) for t in ax.texts]
            assert f"off the table at the pause, after step {after}" in words
            assert picture.mk.text_clashes(ax) == [] and picture.mk.cut_count(ax) == 0
            panel = [" ".join(t.get_text().split()) for t in fig.axes[2].texts]
            assert "For the operator" in panel and pauses(res)[0]["text"] in panel and "hatched: off the table at the pause" in panel
        finally:
            plt.close(fig)


def test_the_reader_keeps_where_the_program_stops(tmp_path):
    job, left, right = beside()
    prog, _ = syn.write(str(tmp_path), job, left + [syn.pause()] + right + [syn.pause(said="Check cut")])
    p = mpf.read(prog)
    assert [(x.after, x.screen) for x in p.pauses] == [(4, syn.LEFTOVER), (len(p.ops), "Check cut")] and [x.said for x in p.pauses] == ["Remove leftover", "Check cut"]
    assert not p.unknown
