"""Tests of the joints (Task 73; the shop, 2026-12-22: "It is the cut under 45 degree. ... It is island with damn waterfall"): which edges are
mitered and which are seams, who joins whom in one program and in the other programs of the same job, what the pieces are, and an edge
marked "Miter" that is cut straight. Every job, name and size is made up.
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
from cnc import areas, cnc_check, joints, limits, report  # noqa: E402
from test_cnc import flagged, found  # noqa: E402

TOP, LEG = "7000001 Job K 12 Kitchen_4", "7000002 Job K 12 Kitchen_2"             # two programs of one job


@pytest.fixture
def check(tmp_path):
    """Checks a made-up job in a folder of its own, with what is known of its other programs."""
    n = iter(range(99))

    def go(job, so_far=None, **kw):
        folder = tmp_path / str(next(n))
        folder.mkdir()
        prog, lay = syn.write(str(folder), job, **kw)
        return cnc_check.check(prog, lay, so_far=so_far)
    return go


def marks(piece, *edges, text="Miter"):
    return syn.edge_marks(piece.pts, edges, text)


def island(x=True, leg=36.5, left=False, name=TOP):
    """A 90" x 48" top with a sink, and its waterfall leg across one slot from its right end, both edges cut at 45.5 degrees; x: the top's
    long sides are marked X (exposed); left: its left end is mitered too, and its leg is not in this program."""
    top = syn.Piece(syn.rect(10, 10, 90, 48), miter_edges=(1, 3) if left else (1,), cutouts=[syn.Cutout(35, 14, 30, 18, r=1.0)])
    side = syn.Piece(syn.rect(101, 10, leg, 48), miter_edges=(3,))
    return syn.Job(name=name, slab=syn.scan(150, 70), pieces=[top, side], texts=(marks(top, 0, 2, text="X") if x else []) + marks(top, 1) + marks(side, 3))


def legs(count=1, straight=False, name=LEG):
    """Programs that hold only a leg (or two of one size): 48" x 36 1/2", its top edge marked "Miter" and cut so, or straight."""
    pieces = [syn.Piece(syn.rect(10 + 60 * k, 10, 48, 36.5), miter_edges=() if straight else (2,)) for k in range(count)]
    return syn.Job(name=name, slab=syn.scan(20 + 60 * count, 60), pieces=pieces, texts=[m for p in pieces for m in marks(p, 2)])


def what(res):
    return joints.lines(res["job"])


def kept(res):
    """What the program leaves for the job's other programs, as the service keeps it: plain JSON."""
    import json
    return json.loads(json.dumps(res["job"].record))


# ---------------------------------------------------------------------------------------------------------------------
# in one program
# ---------------------------------------------------------------------------------------------------------------------
def test_a_top_and_its_leg_are_an_island_with_a_waterfall(check):
    res = check(island())
    assert what(res) == ['Island with a waterfall, 1 1/4" stone', 'A: the top, 90" × 48", sink cut-out',
                         'B: the waterfall leg at A\'s right end, 36 1/2" × 48"', 'A | B: mitered joint, 48" (steps 2 and 12)']
    d = report.to_dict(res)
    assert d["what"]["lines"] == what(res) and d["what"]["line"] == 'Island with a waterfall, 1 1/4" stone. A: the top, 90" × 48", sink cut-out.'
    assert "WHAT THIS IS" in d["report"] and [joints.role(res["job"], r) for r in res["st"].pieces] == [
        "the top of an island with a waterfall", "the island's waterfall leg"]
    assert not [f for f in flagged(res) if f.rule == "A12"]
    # its twins: no X on both long sides, so no island; a piece across the joint that is no leg by its size
    assert what(check(island(x=False)))[0] == 'Counter with a waterfall, 1 1/4" stone'
    for size in (limits.LEG_MIN - 1, limits.LEG_MAX + 1):
        assert what(check(island(leg=size))) == ['A | B: mitered joint, 48" (steps 2 and 12)'], size


def test_two_seam_edges_of_one_length_are_a_seam_and_a_third_makes_it_none(check):
    a, b, c = syn.Piece(syn.rect(10, 10, 60, 25.5)), syn.Piece(syn.rect(80, 10, 40, 25.5)), syn.Piece(syn.rect(10, 40, 30, 25.5))
    job = syn.Job(name="made-up seam", slab=syn.scan(130, 70), pieces=[a, b], texts=marks(a, 1, text="Seam") + marks(b, 3, text="Seam"))
    assert what(check(job)) == ['A | B: seam, 25 1/2"']
    job = syn.Job(name="made-up seam", slab=syn.scan(130, 70), pieces=[a, b, c], texts=job.texts + marks(c, 1, text="Seam"))
    assert what(check(job)) == []                                                # two possible partners: none is named
    b = syn.Piece(syn.rect(80, 10, 40, 26.0))                                    # half an inch longer: not the same edge
    job = syn.Job(name="made-up seam", slab=syn.scan(130, 70), pieces=[a, b], texts=marks(a, 1, text="Seam") + marks(b, 3, text="Seam"))
    assert what(check(job)) == []


@pytest.mark.parametrize("layer", ["MITER", "WATERJETMITERLAYER", None])
def test_the_cams_own_miter_lines_mark_the_edge_and_are_no_outline(check, layer):
    """The CAM draws an edge it miters on a layer of its own. Those lines are never an outline or an open line, and the edge is a mitered
    one with no word at it and no tilted cut along it. (None: the job without them.)"""
    top = syn.Piece(syn.rect(20, 18, 30, 12))
    a, b = top.pts[0], top.pts[1]
    lines = {"MITER": syn.drawn_miter(a, b), None: [],
             "WATERJETMITERLAYER": [[("line", (x, a[1]), (x, a[1] + 1.2), 0)] for x in (a[0], (a[0] + b[0]) / 2, b[0])]}[layer]
    res = check(syn.Job(name="made-up drawn miter", slab=syn.scan(70, 50), pieces=[top]), edit_text=syn.on_layer(layer or "MITER", *lines, color=1))
    assert [r.label for r in res["st"].rings] == ["A"] and not res["lay"].loose_ends and flagged(res) == []
    assert [(e.side, e.miter, e.drawn, e.words) for e in joints.edges(res["job"])] == ([("bottom", True, True, "Miter")] if layer else [])


def test_the_sheet_shows_every_mitered_edge_and_what_the_thing_is(check):
    import matplotlib.pyplot as plt
    from cnc import picture
    res = check(island(left=True))
    fig, ax, lay = picture.draw(res)
    try:
        words = [t.get_text() for t in ax.texts if t.get_color() == picture.MITER_EDGE]
        assert words == ["Miter 45.5°"] * 3                                      # A's two ends and B's edge
        assert picture.mk.text_clashes(ax) == [] and picture.mk.cut_count(ax) == 0
        panel = [" ".join(t.get_text().split()) for t in fig.axes[2].texts]
        k = panel.index("What this is")
        assert panel[k + 1:k + 1 + len(what(res))] == [w + "." for w in what(res)] and k < panel.index("Findings")
        assert "purple, inside an edge: mitered (cut at 45.5°)" in panel
    finally:
        plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------------
# in the other programs of the job
# ---------------------------------------------------------------------------------------------------------------------
def test_the_leg_of_another_program_is_found_from_both_sides(check):
    top, leg = check(island(left=True)), check(legs())
    assert "its leg is" not in " ".join(what(top)) and what(leg) == ['A: a waterfall or panel, 48" × 36 1/2"']       # each alone
    res = check(island(left=True), so_far=[kept(leg)])
    assert what(res)[-1] == "A's left edge is mitered too (step 4): its leg is A of Kitchen_2" and len(what(res)) == limits.WHAT_LINES
    res = check(legs(), so_far=[kept(top)])
    assert what(res) == ['A: the island\'s other waterfall leg, 48" × 36 1/2" (the top is A of Kitchen_4)']
    assert flagged(res) == []
    # two legs of that size: nothing says which one; another job's top: no partner, whatever its size
    assert "its leg is" not in " ".join(what(check(island(left=True), so_far=[kept(check(legs(count=2)))])))
    other = check(island(left=True, name="7000001 Job L 14 Kitchen_4"))
    assert what(check(legs(), so_far=[kept(other)])) == ['A: a waterfall or panel, 48" × 36 1/2"']


def test_marked_miter_but_cut_straight_is_a_warning_that_names_the_edge_it_joins(check):
    top = kept(check(island(left=True)))
    res = check(legs(straight=True), so_far=[top])
    (w,) = flagged(res)
    assert (w.rule, w.level, w.piece, w.step) == ("A12", "WARNING", "A", 3)
    assert w.title == 'A\'s top edge, 48", is marked "Miter", but step 3 cuts it straight, at 90°. The edge it joins is mitered (Kitchen_4, step 4).'
    (w,) = flagged(check(legs(straight=True)))                                   # nothing known of the job's other programs
    assert w.title == 'A\'s top edge, 48", is marked "Miter", but step 3 cuts it straight, at 90°.'
    assert not found(check(legs(), so_far=[top]), "A12", "WARNING")              # cut at 45.5 degrees: its clean twin


def test_programs_are_of_one_job_by_the_words_of_their_names():
    assert areas.family("1234567 Job B 45 Kitchen_2_Kitchen") == areas.family("Job B 45  kitchen_4") == "job b 45 kitchen"
    assert areas.short_program("1234567 Job B 45 Kitchen_2_Kitchen") == "Kitchen_2" and areas.short_program(TOP) == "Kitchen_4"

    def one(a, b, x="2026-03-02 09:00:00", y="2026-03-02 09:00:00"):
        return areas.same_job(dict(program=a, sent=x), dict(program=b, sent=y))
    assert one(TOP, LEG) and not one(TOP, "7000002 Job K 14 Kitchen_2")
    assert one(TOP, LEG, y="2026-04-01 09:00:00") and not one(TOP, LEG, y="2026-08-01 09:00:00")      # the same words months later: another job
    assert not one("_2", "_4")                                                   # a name with no words says nothing


def test_a_record_of_joints_alone_says_nothing_of_what_was_cut(check):
    """The service gives the joints of a program that is not in the slab's own list yet: they must never make stone gone."""
    rec = kept(check(legs()))
    only = {k: rec[k] for k in ("program", "sent", "joints")}
    assert areas.joints_only(only) and not areas.joints_only(rec)
    assert areas.in_order([only]) == [] and [h["program"] for h in areas.in_order([only, rec])] == [LEG]
    assert what(check(island(left=True), so_far=[only]))[-1].endswith("its leg is A of Kitchen_2")


# ---------------------------------------------------------------------------------------------------------------------
# two thicknesses in one joint (Task 74, Part 3; the shop, 2026-12-22: "Yes, a warning")
# ---------------------------------------------------------------------------------------------------------------------
def thick(job, t):
    job.thickness = t
    return job


def two(res):
    return [f for f in found(res, "A12", "WARNING") if f.numbers.get("kind") == "thickness"]


def test_two_mitered_edges_that_join_and_are_cut_for_two_thicknesses_are_a_warning(check):
    top, leg = check(thick(island(left=True), 1.375)), check(legs())             # the leg is in another program, set to 1 1/4"
    assert two(top) == [] and two(leg) == []                                     # each alone
    res = check(thick(island(left=True), 1.375), so_far=[kept(leg)])
    (w,) = two(res)
    assert (w.rule, w.level, w.piece, w.step, w.topic) == ("A12", "WARNING", "A", 4, "Stone thickness")
    assert w.title == ('A\'s left edge (step 4) joins A of Kitchen_2. This program is set for 1 3/8" stone, Kitchen_2 for 1 1/4". '
                       'A 45° cut lands about 1/8" off when the thickness is 1/8" off.')
    assert w.lines == ['The line of a cut tilted 45.5° moves on the top face by the difference of the thicknesses × tan 45.5°: 0.125 × 1.018 = 0.1272".',
                       f'The other program: "{LEG}", its newest save.'] and w.numbers["off"] == pytest.approx(0.1272, abs=1e-4)
    (w,) = flagged(check(legs(), so_far=[kept(top)]))                            # and when the leg is the one that is checked
    assert w.title.startswith('A\'s top edge (step 3) joins A of Kitchen_4. This program is set for 1 1/4" stone, Kitchen_4 for 1 3/8".')
    same = check(thick(legs(), 1.375))                                           # its clean twin: saved again for the same stone
    assert two(check(thick(island(left=True), 1.375), so_far=[kept(same)])) == [] and flagged(same) == []


@pytest.mark.parametrize("here, there, warns", [(1.25, 1.3125, 0), (1.25, 1.181, 1), (1.181, 0.787, 1), (1.25, 1.25, 0)])
def test_up_to_a_sixteenth_apart_is_no_warning(check, here, there, warns):
    leg = kept(check(thick(legs(), there)))
    assert len(two(check(thick(island(left=True), here), so_far=[leg]))) == warns


def test_the_other_edge_counts_too_when_it_is_only_marked_miter(check):
    """The real case: the leg's edge was marked "Miter" and cut straight, and its program was set to another stone."""
    leg = kept(check(legs(straight=True)))
    assert len(two(check(thick(island(left=True), 1.375), so_far=[leg]))) == 1


def test_a_record_from_before_says_no_thickness_and_a_program_without_one_is_not_compared(check):
    leg = kept(check(legs()))
    for x in leg["joints"]:
        del x["thickness"]
    assert two(check(thick(island(left=True), 1.375), so_far=[leg])) == []
    bare = check(legs(), edit_program=lambda lines: [x for x in lines if "SJ1_THICKNESS" not in x])
    assert bare["prog"].thickness is None


def test_in_one_program_the_pair_is_told_once(check):
    """The CAM writes the thickness into every tilted cut: two that differ (never seen in a real program) are one line for the joint."""
    def edit(lines):
        k = next(i for i, x in enumerate(lines) if x.startswith("SJ11_MITERCUT_BLADE"))
        return lines[:k] + [lines[k].replace(",45,1.25,", ",45,1.5,")] + lines[k + 1:]
    res = check(island(), edit_program=edit)
    assert sorted(s.op.thickness for s in res["st"].steps if s.kind == "miter") == [1.25, 1.5]
    (w,) = two(res)
    assert w.title.endswith('The first is cut for 1 1/2" stone, the second for 1 1/4". A 45° cut lands about 1/4" off when the thickness is 1/4" off.')
    assert " edge (step " in w.title and " joins " in w.title and two(check(island())) == []


def test_the_close_up_shows_the_edge_and_both_thicknesses(check, tmp_path):
    import json

    import matplotlib.pyplot as plt
    from cnc import closeups
    leg = kept(check(legs()))
    data = json.loads(json.dumps(report.to_dict(check(thick(island(left=True), 1.375), so_far=[leg]))))
    (f,) = [x for x in data["findings"] if x["rule"] == "A12" and x["level"] == "WARNING"]
    fig, ax, lay, said = closeups.closeup(data, f)
    try:
        assert closeups.faults(fig, ax, lay) == []
        words = " ".join(" ".join(t.get_text().split()) for t in ax.texts)
        assert 'A: cut for 1 3/8" stone' in words and 'A of Kitchen_2: cut for 1 1/4" stone' in words
        (mine,), (theirs,) = ([t.get_position()[0] for t in ax.texts if s in t.get_text()] for s in ('1 3/8"', '1 1/4"'))
        assert theirs < 10 < mine                                                # the edge is A's left end: the leg's words outside it
    finally:
        plt.close(fig)
