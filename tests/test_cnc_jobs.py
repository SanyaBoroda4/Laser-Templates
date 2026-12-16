"""Tests of Tasks 58 and 59 on made-up jobs: the job block (what a program means for the templater's whole email), a
top cut at his seams (and the notched fit, where the shop adds the sink at a seam), the message's headline and slab
line, and the close-ups: one picture per place a piece is not cut free. No real file, no network."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import matplotlib.pyplot as plt  # noqa: E402

import cnc_synthetic as syn  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
import test_cnc as T  # noqa: E402
import test_cnc_templates as TT  # noqa: E402
from cnc import areas, closeups, cnc_check, picture, report, template  # noqa: E402
from service import inbox  # noqa: E402


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    """A check that fails must fail the test, not turn into a NOTE."""
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def data_of(res) -> dict:
    return json.loads(json.dumps(report.to_dict(res)))


def lines(res) -> list:
    (j,) = res["job"].jobs
    return j["lines"]


# ---------------------------------------------------------------------------------------------------------------------
# the job block: one email, three programs
# ---------------------------------------------------------------------------------------------------------------------
def test_the_job_block_follows_the_email_through_its_programs(tmp_path):
    """Task 58 (the shop: "Absolutely no info. And I know there must be 2 slabs and more pieces to cut."): every piece of
    the email, cut here, programmed before (or in a later program), or still to program; and the job's programs."""
    f = TT.facts(tmp_path / "t", [TT.L_TOP, TT.RUN, TT.END])
    kw = dict(templates=[f], slab=(150, 90))
    for d in ("1", "2", "3", "1b"):
        os.makedirs(tmp_path / d)
    first = TT.check(tmp_path / "1", [TT.laid(TT.L_TOP, sinks=[TT.SINK])], name="Demo kitchen_1", sent="2026-01-05 09:00:00.000", **kw)
    assert lines(first) == ["The templater's email: 3 tops.", "✓ Cut here: A kitchen L-top 96\" × 60\".",
                            "Still to program: kitchen 40\" × 25 1/2\"; kitchen 36\" × 25 1/2\".",
                            "Programs for this job so far: _1 (slab 9000001, this one)."]
    second = TT.check(tmp_path / "2", [TT.laid(TT.RUN)], name="Demo kitchen_2", sent="2026-01-05 10:00:00.000", so_far=[first["job"].record], **kw)
    assert lines(second)[1:4] == ["✓ Cut here: A kitchen 40\" × 25 1/2\".", "Programmed before in _1 (slab 9000001, Jan 5 09:00): kitchen L-top 96\" × 60\".",
                                  "Still to program: kitchen 36\" × 25 1/2\"."]
    third = TT.check(tmp_path / "3", [TT.laid(TT.END)], name="Demo kitchen_3", sent="2026-01-06 08:00:00.000",
                     so_far=[second["job"].record, first["job"].record], **kw)
    assert lines(third)[1:] == ["✓ Cut here: A kitchen 36\" × 25 1/2\".",
                                "Programmed before in _1 (slab 9000001, Jan 5 09:00): kitchen L-top 96\" × 60\".",
                                "Programmed before in _2 (slab 9000001, Jan 5 10:00): kitchen 40\" × 25 1/2\".",
                                "Every top of the templater's email is now in a program.",
                                "Programs for this job so far: _1 (slab 9000001, Jan 5 09:00), _2 (slab 9000001, Jan 5 10:00), _3 (slab 9000001, this one)."]
    # the first program looked at again knows the later ones: "In _2", not "Programmed before"
    again = TT.check(tmp_path / "1b", [TT.laid(TT.L_TOP, sinks=[TT.SINK])], name="Demo kitchen_1", sent="2026-01-05 09:00:00.000",
                     so_far=[second["job"].record, third["job"].record], **kw)
    assert lines(again)[2:4] == ["In _2 (slab 9000001, Jan 5 10:00): kitchen 40\" × 25 1/2\".", "In _3 (slab 9000001, Jan 6 08:00): kitchen 36\" × 25 1/2\"."]
    # in the data and in the message, bold up to the colon of its first line
    d = data_of(third)
    assert d["jobs"][0]["done"] is True and [p["short"] for p in d["jobs"][0]["programs"]] == ["_1", "_2", "_3"]
    assert inbox.job_lines(d)[0] == "<b>The templater's email:</b> 3 tops."
    assert inbox.headline(d, []) == "No problems in the cuts. Cuts 1 top."


def test_a_program_of_no_template_has_no_job_block(tmp_path):
    res = T.run(tmp_path, syn.vanity())
    d = data_of(res)
    assert res["job"].jobs == [] and inbox.job_lines(d) == [] and inbox.headline(d, []) == "No problems in the cuts. Cuts 2 pieces."


# ---------------------------------------------------------------------------------------------------------------------
# a top cut at the templater's seams
# ---------------------------------------------------------------------------------------------------------------------
# the two parts of tests/synthetic.py: seam_top as the CNC programmer cuts them: each with half the cooktop as a notch
PART_1 = [(0, 0), (48, 0), (48, 3), (33, 3), (33, 23), (48, 23), (48, 25.5), (0, 25.5)]
PART_2 = [(48, 0), (96, 0), (96, 25.5), (48, 25.5), (48, 23), (63, 23), (63, 3), (48, 3)]


def part(pts, at, radius=None):
    dx, dy = at[0] - min(x for x, _ in pts), at[1] - min(y for _, y in pts)
    return syn.Piece([(x + dx, y + dy) for x, y in pts], radius=radius or {})


def seam_check(folder, pieces, f, name, sent, so_far=None):
    os.makedirs(str(folder))
    prog, lay = syn.write(str(folder), syn.Job(name=name, slab=syn.scan(150, 90), pieces=pieces), sent=sent)
    return cnc_check.check(prog, lay, templates=[f], so_far=so_far)


def test_a_top_cut_at_his_seams_is_one_top_in_two_pieces(tmp_path):
    """Task 58: the seam is carried across the whole top; the cooktop it runs through becomes a notch in each part; the
    parts are found in the top through their own outlines; the top counts once, in the job block and the headline."""
    os.makedirs(tmp_path / "t")
    f = tc.facts(tc.run(synthetic.seam_top(str(tmp_path / "t"))))
    (seam,) = f["pieces"][0]["seams"]
    assert seam["p0"] == [48.0, 25.5] and seam["p1"] == [48.0, 0.0] and seam["crosses"][0].startswith("the cooktop cut-out")
    (top,) = template.store([f]).templates[0].pieces
    one, two = top.parts
    assert one.name == 'top 96" × 25 1/2" (part 1 of 2, at the seams)' and one.key.endswith("|1/2") and two.key.endswith("|2/2")
    assert one.poly.area == pytest.approx(48 * 25.5 - 15 * 20) and two.poly.area == pytest.approx(one.poly.area, abs=0.05)
    both = seam_check(tmp_path / "p", [part(PART_1, (10, 10)), part(PART_2, (70, 10), radius={1: 0.25})], f, "Demo seam_1", "2026-01-05 09:00:00.000")
    assert [r.match.piece.name for r in both["st"].pieces] == [one.name, two.name]
    assert lines(both) == ["The templater's email: 1 top.",
                           "✓ Cut here: kitchen seam 96\" × 25 1/2\" in 2 pieces, A and B (at the templater's seams).",
                           "Every top of the templater's email is now in a program.", "Programs for this job so far: _1 (slab 9000001, this one)."]
    assert inbox.headline(data_of(both), []) == "No problems in the cuts. Cuts 1 top (the top in 2 pieces)."
    # the sheet names each piece by the job block
    fig, ax, lay = picture.draw(both)
    try:
        shown = {t.get_text() for t in ax.texts}
    finally:
        plt.close(fig)
    assert 'A  ·  kitchen seam 96" × 25 1/2", part 1 of 2' in shown and 'B  ·  kitchen seam 96" × 25 1/2", part 2 of 2' in shown


def test_a_seamed_top_over_two_programs(tmp_path):
    os.makedirs(tmp_path / "t")
    f = tc.facts(tc.run(synthetic.seam_top(str(tmp_path / "t"))))
    first = seam_check(tmp_path / "p1", [part(PART_1, (10, 10))], f, "Demo seam_1", "2026-01-05 09:00:00.000")
    assert lines(first)[1:3] == ["✓ Cut here: A kitchen seam 96\" × 25 1/2\", part 1 of 2 (at the templater's seams).",
                                 "Still to program: kitchen seam 96\" × 25 1/2\", part 2 of 2."]
    assert inbox.headline(data_of(first), []) == "No problems in the cuts. Cuts 1 top (1 of the top's 2 pieces)."
    second = seam_check(tmp_path / "p2", [part(PART_2, (10, 10), radius={1: 0.25})], f, "Demo seam_2", "2026-01-05 10:00:00.000",
                        so_far=[first["job"].record])
    assert lines(second)[1:4] == ["✓ Cut here: A kitchen seam 96\" × 25 1/2\", part 2 of 2 (at the templater's seams).",
                                  "Programmed before in _1 (slab 9000001, Jan 5 09:00): kitchen seam 96\" × 25 1/2\", part 1 of 2.",
                                  "Every top of the templater's email is now in a program."]


def test_a_seam_through_a_sink_cabinet_with_no_cut_out_drawn(tmp_path):
    """Task 58: the shop adds the sink cut-out at the seam, half in each part: each part is found in the top all the same
    (the notched fit: what is missing lies in the cabinet the seam runs through)."""
    os.makedirs(tmp_path / "t")
    f = tc.facts(tc.run(synthetic.seam_top(str(tmp_path / "t"), cutout=False, name="demo - kitchen open")))
    assert f["pieces"][0]["seams"][0]["crosses"] == ["the sink box (no cut-out drawn)"]
    (top,) = template.store([f]).templates[0].pieces
    assert [round(p.notch_area, 2) for p in top.parts] == [371.25, 371.25]          # the cabinet's half in each part
    res = seam_check(tmp_path / "p", [part(PART_1, (10, 10)), part(PART_2, (70, 10), radius={1: 0.25})], f, "Demo open_1", "2026-01-05 09:00:00.000")
    assert [r.match.piece.name for r in res["st"].pieces] == [p.name for p in top.parts]
    assert lines(res)[1] == "✓ Cut here: kitchen open 96\" × 25 1/2\" in 2 pieces, A and B (at the templater's seams)."


def test_the_l_top_is_told_by_its_inside_corner():
    """An L: one inside corner between two long edges, rounded or not; a step of the wall is no corner."""
    def piece(pts):
        from shapely.geometry import Polygon
        return type("P", (), dict(kind="top", poly=Polygon(pts)))()
    assert areas.shape_word(piece([(0, 0), (96, 0), (96, 60), (70.5, 60), (70.5, 25.5), (0, 25.5)])) == "L-top"
    rounded = [(0, 0), (96, 0), (96, 60), (70.5, 60), (70.5, 26.0), (70.35, 25.65), (70.0, 25.5), (0, 25.5)]
    assert areas.shape_word(piece(rounded)) == "L-top"
    jog = [(0, 0), (96, 0), (96, 25.5), (50, 25.5), (50, 26.25), (0, 26.25)]       # the wall steps back 3/4"
    assert areas.shape_word(piece(jog)) == "top"
    u = [(0, 0), (120, 0), (120, 60), (95, 60), (95, 25), (25, 25), (25, 60), (0, 60)]
    assert areas.shape_word(piece(u)) == "top"


# ---------------------------------------------------------------------------------------------------------------------
# the message: the headline and the slab line
# ---------------------------------------------------------------------------------------------------------------------
LATER = [dict(width=119.5, height=40.25, later=dict(cls="still to cut")), dict(width=30.0, height=4.0, later=dict(cls="still to cut"))]


def test_the_headline_says_what_happened():
    """Task 58: never "nothing to look at"."""
    pieces = [dict(label="A"), dict(label="B"), dict(label="C", width=40.0, height=4.0)]
    jobs = [dict(here=['A kitchen 96" × 60"', 'B kitchen 40" × 25 1/2"'], here_kinds=dict(top=2), count=dict(top=3), labels=dict(A="x", B="y"))]
    rows = [dict(level="WARNING"), dict(level="WARNING"), dict(level="CRITICAL")]
    assert inbox.headline(dict(pieces=pieces, jobs=jobs, others=LATER, layout="x.dxf"), rows) == \
        "1 CRITICAL and 2 WARNINGs in the cuts. Cuts 2 tops and 1 more piece (40\" × 4\"); 2 shapes kept for later."
    assert inbox.headline(dict(pieces=pieces[:1], layout="x.dxf"), []) == "No problems in the cuts. Cuts 1 piece."
    assert inbox.headline(dict(pieces=[], layout=None), rows[:1]) == "1 WARNING in the cuts. No layout came with the program."


def test_the_shapes_kept_for_later_are_one_plain_line_never_a_warning():
    """Task 58 (rulebook Q7): the shapes this program does not cut, by class, with their sizes; a job whose Moraware
    backsplash is Tall asks whether they are the tall splashes."""
    assert inbox.slab_lines(dict(others=LATER, findings=[])) == [
        '<b>Kept for later on this slab:</b> 2 shapes (119 1/2" × 40 1/4", 30" × 4"); no cut runs into them.']
    assert inbox.slab_lines(dict(others=LATER, jobs=[dict(backsplash=["Tall"])], findings=[])) == [
        '<b>Kept for later on this slab:</b> 2 shapes (119 1/2" × 40 1/4", 30" × 4"); no cut runs into them '
        '(the tall splashes? Moraware: backsplash Tall).']
    slot = dict(rule="C1", level="CRITICAL", numbers=dict(later=True))
    assert inbox.slab_lines(dict(others=LATER[:1], findings=[slot]))[0].endswith("1 shape (119 1/2\" × 40 1/4\"); a slot runs into one: see above.")
    gone = [dict(width=30.0, height=4.0, gone=dict(program="Demo kitchen_1", sent="2026-01-05T09:00:00"))]
    assert inbox.slab_lines(dict(others=gone, findings=[]))[0].startswith("<b>Already cut</b> ")


# ---------------------------------------------------------------------------------------------------------------------
# the close-ups: a piece not cut free in two places gets a picture of each
# ---------------------------------------------------------------------------------------------------------------------
def test_a_piece_not_cut_free_in_two_places_gets_a_picture_of_each(tmp_path):
    """Task 59 (the shop: "all warnings separate pics zoomed in"): S6 has a close-up per place, each captioned with its
    level, its number and which place it is."""
    job = syn.vanity()
    ops = syn.plan(job)
    for run in T.jets(ops)[:2]:                       # two corners of the top left uncut
        ops.remove(run)
    d = data_of(T.run(tmp_path, job, ops))
    (f,) = [x for x in d["findings"] if x["rule"] == "S6"]
    assert f["numbers"]["places"] == 2 and len(closeups.stretches(f)) == 2
    got = closeups.pictures(d, str(tmp_path / "out"))
    assert got["failed"] == [] and [(p["id"], p["part"], p["file"]) for p in got["photos"]] == [(f["id"], 1, "00-F1-1.png"), (f["id"], 2, "01-F1-2.png")]
    assert got["photos"][0]["caption"].startswith(f"WARNING {f['id']} (1 of 2) · Not cut free: ")
    for k in (1, 2):
        fig, ax, lay, said = closeups.closeup(d, f, k, 2)
        try:
            assert closeups.faults(fig, ax, lay) == []
        finally:
            plt.close(fig)
