"""Tests of what changed between two saves of one program (Task 73). The case: a program saved again six minutes later with the cuts of one
more piece in it; the new piece took the letter of another, and the same two problems were listed as "Fixed" and as "New". So a piece is
known by its place and its size, never by its letter, and a finding by its rule and its place or its piece, never by its step. The
programs are made up; each case is checked as a whole, from the files to the words.
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
from cnc import changes, cnc_check, report  # noqa: E402
from test_cnc import blade, lengthen, shift  # noqa: E402

FIRST, SECOND = "2026-03-02 15:29:00.000", "2026-03-02 15:35:00.000"
TOP = (8, 8, 70, 26)
LOW = (90, 0.17, 20, 24)                             # a small piece 0.17" from the slab's bottom edge: its CRITICAL is the planted problem


def piece(box, sink=None):
    return syn.Piece(syn.rect(*box), cutouts=[syn.Cutout(sink, 14.0, 17.0, 12.5, r=1.75)] if sink else [])


@pytest.fixture
def save(tmp_path):
    """Checks one save of the made-up program and returns the check's data, as the service keeps it."""
    n = iter(range(99))

    def go(*pieces, sent=SECOND, cuts=None, **kw):
        job = syn.Job(name="made-up saves", slab=syn.scan(150, 80), pieces=list(pieces), **kw)
        ops = syn.plan(job)
        folder = tmp_path / str(next(n))
        folder.mkdir()
        prog, lay = syn.write(str(folder), job, ops=cuts(ops) if cuts else ops, sent=sent)
        return json.loads(json.dumps(report.to_dict(cnc_check.check(prog, lay))))
    return go


def rows(data):
    return [f for f in data["findings"] if f["level"] in ("CRITICAL", "WARNING")]


def compared(old, new):
    return [[(r["rule"], r["piece"], r["step"]) for r in rs] for rs in changes.compare(rows(old), rows(new), old, new)]


def test_a_piece_added_takes_a_letter_and_the_old_problem_is_still_there(save):
    old, new = save(piece(TOP), piece(LOW), sent=FIRST), save(piece(TOP), piece(LOW), piece((8, 40, 48, 36.5)))
    assert [(f["rule"], f["piece"], f["step"]) for f in rows(old)] == [("A8", "B", 5), ("A4", "A", 2)]
    assert [(f["rule"], f["piece"], f["step"]) for f in rows(new)] == [("A8", "C", 5), ("A4", "B", 9)]        # B became C
    fixed, still, fresh = compared(old, new)
    assert still == [("A8", "C", 5)] and fixed == [("A4", "A", 2)] and fresh == [("A4", "B", 9)]              # (the new piece lies in the left-over)
    assert changes.letters(old, new)[0] == {"A": "A", "C": "B"}
    assert changes.saved_again(old, new) == 'Saved again at 3:35 pm: cuts added for a 48" × 36 1/2" piece (steps 9 to 12)'
    fixed, still, fresh = compared(new, old)                                     # and the other way round: the piece is taken out again
    assert still == [("A8", "B", 5)] and changes.words(new, old) == 'no cuts any more for a 48" × 36 1/2" piece'


@pytest.mark.parametrize("before, after, words, still", [
    ((TOP, LOW), (TOP, LOW), "the cuts are the same", {"A8", "A4"}),
    ((TOP, LOW), (TOP, (87.75, 0.17, 20, 24)), 'B moved 2 1/4" to the left', {"A8", "A4"}),
    ((TOP, LOW), (TOP, (90, 1.5, 20, 24)), 'B moved 1 5/16" up', {"A4"}),                                     # off the slab's edge: repaired
    ((TOP, LOW), (TOP, (90, 0.17, 22, 24)), 'B is 22" × 24" now, it was 20" × 24"', {"A8", "A4"}),
])
def test_pieces_that_moved_or_changed_keep_their_findings(save, before, after, words, still):
    old, new = save(*map(piece, before), sent=FIRST), save(*map(piece, after))
    fixed, there, fresh = compared(old, new)
    assert changes.words(old, new) == words and {r for r, _, _ in there} == still and fresh == []
    assert {r for r, _, _ in fixed} == {"A8", "A4"} - still


@pytest.mark.parametrize("before, after, words", [
    (None, 30.0, 'a 17" × 12 1/2" cut-out added in A (steps 5, 6, 11, 12)'),
    (30.0, 31.5, 'cut-out A1 moved 1 1/2" to the right'),
    (30.0, None, "A's 17\" × 12 1/2\" cut-out is gone"),
])
def test_what_changed_in_a_cut_out(save, before, after, words):
    assert changes.words(save(piece(TOP, before), piece(LOW), sent=FIRST), save(piece(TOP, after), piece(LOW))) == words


@pytest.mark.parametrize("cuts, words", [
    (lambda ops: lengthen(blade(ops, edge=1), 2.0) or ops, "step 2 cuts differently"),
    (lambda ops: [o for o in ops if o is not blade(ops, edge=3)], "1 cut taken out"),
    (lambda ops: [ops[1], ops[0]] + ops[2:], "the cuts in another order"),
    (lambda ops: ops[:4] + [syn.pause()] + ops[4:], "a pause added after step 4"),
])
def test_what_changed_in_the_cuts_alone(save, cuts, words):
    assert changes.words(save(piece(TOP), piece(LOW), sent=FIRST), save(piece(TOP), piece(LOW), cuts=cuts)) == words


def test_another_thickness_many_pieces_and_another_day(save):
    old = save(piece(TOP), piece(LOW), sent=FIRST)
    assert changes.words(old, save(piece(TOP), piece(LOW), thickness=0.75)) == '3/4" stone, it was 1 1/4"'
    many = save(piece(TOP), piece(LOW), *(piece((8 + 20 * k, 40, 14 + k, 30)) for k in range(6)))
    line = changes.words(old, many)
    assert line == 'cuts added for 6 pieces, 19" × 30", 18" × 30", 17" × 30", 16" × 30" and 2 more (steps 9 to 32)' and len(line) <= changes.MOST
    assert changes.saved_again(old, save(piece(TOP), piece(LOW), sent="2026-03-04 07:10:00.000")) == "Saved again on Mar 4 at 7:10 am: the cuts are the same"


@pytest.mark.parametrize("cuts, words", [
    (None, '1 3/8" stone, it was 1 1/4"'),                                       # the blade stops earlier at the sink's corners: the same cuts
    (lambda ops: lengthen(blade(ops, edge=1), 2.0) or ops, '1 3/8" stone, it was 1 1/4"; step 2 cuts differently'),
    (lambda ops: shift(blade(ops, edge=1), 0.125, 0) or ops, '1 3/8" stone, it was 1 1/4"; step 2 cuts differently'),     # to the side
    (lambda ops: [ops[1], ops[0]] + ops[2:], '1 3/8" stone, it was 1 1/4"; the cuts in another order'),
])
def test_in_stone_of_another_thickness_a_cut_that_only_stops_elsewhere_on_its_line_is_the_same_cut(save, cuts, words):
    old, new = save(piece(TOP, 30.0), piece(LOW), sent=FIRST), save(piece(TOP, 30.0), piece(LOW), thickness=1.375, cuts=cuts)
    assert any(a["end"] != b["end"] for a, b in zip(old["steps"], new["steps"]) if a["kind"] == "blade")                 # they do stop elsewhere
    assert changes.words(old, new) == words


def test_a_pause_taken_out_is_said_first_also_when_the_older_result_did_not_know_a_pause(save):
    paused = save(piece(TOP), piece(LOW), sent=FIRST, cuts=lambda ops: ops[:4] + [syn.pause()] + ops[4:])
    new = save(piece(TOP), piece(LOW), thickness=1.375)
    assert changes.words(paused, new) == 'the pause after step 4 taken out; 1 3/8" stone, it was 1 1/4"'
    older = {k: v for k, v in paused.items() if k != "pauses"}                    # as the check wrote it before: the line is one it did not know
    assert changes.words(older, new) == '1 3/8" stone, it was 1 1/4"'
    older["findings"] = older["findings"] + [dict(id="", rule="P8", level="NOTE", title="The reader does not know 1 line of the program: line 40.",
                                                  lines=["Line 40: N32 SJ8_PAUSEMACHINE (a macro the reader does not know)."])]
    assert changes.words(older, new) == 'the pause taken out; 1 3/8" stone, it was 1 1/4"' and changes.words(older, paused) == "the cuts are the same"


def test_results_that_do_not_tell_how_the_steps_run_say_nothing_and_are_still_compared(save):
    """A result from long ago, or one cut short: no line about what changed, and a finding is the same by its rule and its letter."""
    old, new = save(piece(TOP), piece(LOW), sent=FIRST), save(piece(TOP), piece(LOW))
    bare = [dict(d, steps=[dict(n=s["n"]) for s in d["steps"]], pieces=[{k: v for k, v in p.items() if k != "bounds"} for p in d["pieces"]],
                 findings=[{k: v for k, v in f.items() if k not in ("at", "numbers")} for f in d["findings"]]) for d in (old, new)]
    assert changes.words(*bare) is None and changes.saved_again(*bare) is None
    fixed, still, fresh = compared(*bare)
    assert fixed == fresh == [] and len(still) == 2
