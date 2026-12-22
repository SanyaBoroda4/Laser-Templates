"""Task 74, Part 2 (the shop, 2026-12-22): a square corner between two exposed edges needs a radius, also where no drawing stands behind
the piece: which edges are exposed is read from the CNC programmer's marks (X exposed, # next to an appliance, no mark a wall).

"square corners stay square if 2 red lines are connecting, or 2 yellow line, But if 2 green lines a connecting radius must be programmed".
Made-up jobs only.
"""
import json
import os
import sys

import matplotlib.pyplot as plt
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import cnc_synthetic as syn  # noqa: E402
from cnc import changes, closeups, cnc_check, corners, picture, report  # noqa: E402
from test_cnc import found, run, sheet_texts_ok  # noqa: E402

BOTTOM, RIGHT, TOP, LEFT = range(4)
TOP_AT = syn.rect(20, 15, 60, 25)                    # a top 60" × 25"
L_TOP = [(10, 10), (70, 10), (70, 28), (48, 28), (48, 40), (10, 40)]           # an L: (48, 28) is its inside corner


def bare(pts, **kw):
    """A piece with no mark of the CAM's."""
    return syn.Piece(pts, x=False, **kw)


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)
    for k in ("TEMPLATER_NAME", "CNC_PROGRAMMER_NAME", "SHOP_NAME"):
        monkeypatch.delenv(k, raising=False)


def job(marks, pts=TOP_AT, radius=None, name="made-up top", **kw):
    """One top; marks: {edge: "X", "#", "Seam" ...}, the edge by the index of its first corner."""
    texts = [t for i, w in marks.items() for t in syn.edge_marks(pts, [i], text=w)]
    return syn.Job(name=name, slab=syn.scan(120, 60), pieces=[bare(pts, radius=radius or {})], texts=texts, **kw)


def square(res) -> list:
    return found(res, "A9", "WARNING")


def said(res) -> list:
    return [f.title for f in found(res, "A9", "INFO")]


# ---------------------------------------------------------------------------------------------------------------------
# the rule
# ---------------------------------------------------------------------------------------------------------------------
def test_a_square_corner_between_two_exposed_edges_is_a_warning_and_with_a_radius_it_is_not(tmp_path):
    front = {LEFT: "X", BOTTOM: "X", RIGHT: "X"}
    res = run(tmp_path, job(front))
    (f,) = square(res)
    assert f.title == "2 exposed corners are square and need a radius: A." and f.topic == "Corner radius" and f.piece == "A"
    assert f.lines == ['A (60" × 25"): at (20.00, 15.00) and (80.00, 15.00).',
                       "Both edges at each of these corners are marked X (exposed) by the CNC programmer: a radius must be programmed."]
    assert f.numbers == dict(kind="marks", square=2, inside=0, each={"A": 2}, least=1 / 32) and f.at == (20.0, 15.0)
    assert said(res) == ["Corners by the CNC programmer's marks, X an exposed edge: A 2 square."]
    clean = run(tmp_path, job(front, radius={0: 0.5, 1: 0.25}))
    assert square(clean) == [] and said(clean) == ['Corners by the CNC programmer\'s marks, X an exposed edge: A 2 with a radius (R 1/4", R 1/2").']
    (f,) = square(run(tmp_path, job(front, radius={0: 0.5})))
    assert f.title == "1 exposed corner is square and needs a radius: A." and f.at == (80.0, 15.0)


@pytest.mark.parametrize("left, bottom", [("X", None), ("X", "#"), ("#", "#"), (None, None), ("#", None), ("X", "Seam"), ("Seam", "Seam"), ("X", "Miter")])
def test_any_other_two_edges_meet_in_a_square_corner_and_nothing_is_said(tmp_path, left, bottom):
    """A wall (no mark), an appliance (#), a seam or a miter at the corner: as rule R6 has it."""
    res = run(tmp_path, job({k: w for k, w in ((LEFT, left), (BOTTOM, bottom)) if w}))
    assert square(res) == [] and res["job"].corner_marks == []


def test_an_inside_corner_counts_too_and_the_line_says_so(tmp_path):
    res = run(tmp_path, job({k: "X" for k in (2, 3)}, L_TOP))
    (f,) = square(res)
    assert f.title == "1 exposed corner is square and needs a radius: A." and f.numbers["inside"] == 1 and f.lines[0] == 'A (60" × 30"): inside corner at (48.00, 28.00).'
    (f,) = square(run(tmp_path, job({k: "X" for k in range(6)}, L_TOP)))
    assert f.numbers["square"] == 6 and f.lines[0].endswith("and (70.00, 28.00), inside corner at (48.00, 28.00).")


def test_the_piece_with_the_most_comes_first_in_one_line_for_the_program(tmp_path):
    res = run(tmp_path, three_tops())
    (f,) = square(res)
    assert f.title == "7 exposed corners are square and need a radius: B (4), C (2), A (1)." and f.piece == "B, C, A"
    assert f.numbers["each"] == {"B": 4, "C": 2, "A": 1} and [w[:1] for w in f.lines[:3]] == ["B", "C", "A"]
    assert len(res["job"].corner_marks) == 7


# ---------------------------------------------------------------------------------------------------------------------
# which mark names which edge
# ---------------------------------------------------------------------------------------------------------------------
def test_an_edge_with_an_x_and_a_number_sign_is_one_next_to_an_appliance(tmp_path):
    marks = {LEFT: "X", BOTTOM: "X"}
    j = job(marks)
    j.texts += [("TEXTSLAYER", 40, "#", 30.0, 16.0, 1.378, 0.0)]                 # a second mark at the bottom edge
    assert square(run(tmp_path, j)) == [] and len(square(run(tmp_path, job(marks)))) == 1


def test_on_a_top_laid_at_an_angle_the_marks_are_turned_with_their_edges(tmp_path):
    """A real top lies at 45 degrees with every X turned with its edge: a mark at an angle to the slab is none at an angle to its edge.
    One at an angle to its edge stands at a rounded corner and names no edge."""
    import math
    c, s = math.cos(math.radians(40)), math.sin(math.radians(40))
    pts = [(60 + x * c - y * s, 5 + x * s + y * c) for x, y in ((0, 0), (50, 0), (50, 24), (0, 24))]
    j = syn.Job(name="made-up turned top", slab=syn.scan(130, 80), pieces=[bare(pts)], texts=syn.edge_marks(pts, (BOTTOM, RIGHT), "X"))
    assert [f.numbers["square"] for f in square(run(tmp_path, j))] == [1]
    j.texts = [t[:6] + ((t[6] + 45) % 360,) for t in j.texts]
    assert square(run(tmp_path, j)) == []


def test_a_piece_with_no_x_is_told_as_not_checked(tmp_path):
    """Nothing says which of its edges are exposed."""
    res = run(tmp_path, job({}))
    assert square(res) == [] and said(res) == ["Piece A: no X marks: corners not checked."] and [r.label for r in corners.unmarked(res["job"])] == ["A"]


# ---------------------------------------------------------------------------------------------------------------------
# what is not looked at (as in R6)
# ---------------------------------------------------------------------------------------------------------------------
ALL = {k: "X" for k in range(4)}


@pytest.mark.parametrize("name", ["Roe BCKs_6", "Roe Tall Bck_12", "Roe FHBCKs_4_White", "Roe Backsplash redo_4", "Roe Full Height_2", "Roe FH_2"])
def test_the_corners_of_a_splash_are_not_looked_at(tmp_path, name):
    res = run(tmp_path, job(ALL, name=name))
    assert square(res) == [] and said(res) == ["Corners not looked at: A (a splash)."]


@pytest.mark.parametrize("name", ["Roe FP_2", "Roe Bar and Fireplace_2", "Roe Hearth_4", "Roe FPL Surround_6"])
def test_the_corners_of_a_fireplace_piece_are_not_looked_at(tmp_path, name):
    res = run(tmp_path, job(ALL, name=name))
    assert square(res) == [] and said(res) == ["Corners not looked at: A (a fireplace piece)."]


@pytest.mark.parametrize("name", ["Roe Kitchen_6", "Roe Offbackside_2", "Roe Fpgate_2"])
def test_any_other_name_is_looked_at(tmp_path, name):
    assert len(square(run(tmp_path, job(ALL, name=name)))) == 1


def test_a_strip_and_a_piece_he_calls_a_splash_are_not_looked_at_and_the_top_beside_them_is(tmp_path):
    top, strip, tall = syn.rect(5, 5, 60, 25), syn.rect(5, 36, 60, 6.5), syn.rect(72, 5, 30, 40)
    j = syn.Job(name="made-up vanity", slab=syn.scan(120, 60), pieces=[bare(top), bare(strip), bare(tall, label="BCK")],
                texts=[t for p in (top, strip, tall) for t in syn.edge_marks(p, range(4), "X")])
    res = run(tmp_path, j)
    (f,) = square(res)
    assert f.title == "4 exposed corners are square and need a radius: A." and "Corners not looked at: B and C (a splash)." in said(res)
    j.pieces[1].pts = syn.rect(5, 36, 60, 7)                                     # a little wider: no splash strip any more
    j.texts = [t for p in (top, j.pieces[1].pts, tall) for t in syn.edge_marks(p, range(4), "X")]
    assert square(run(tmp_path, j))[0].title == "8 exposed corners are square and need a radius: A (4), C (4)."


def test_the_corners_of_a_waterfall_leg_are_not_looked_at(tmp_path):
    """The leg of an island: its lower corners stand on the floor."""
    top, leg = syn.rect(5, 5, 80, 40), syn.rect(86.2, 5, 34, 40)                 # mitered to the top's right end
    j = syn.Job(name="made-up island", slab=syn.scan(130, 50), pieces=[bare(top, miter_edges=(RIGHT,)), bare(leg, miter_edges=(LEFT,))],
                texts=syn.edge_marks(top, (BOTTOM, TOP, LEFT), "X") + syn.edge_marks(leg, (BOTTOM, TOP, RIGHT), "X"))
    res = run(tmp_path, j)
    (f,) = square(res)
    assert f.title == "2 exposed corners are square and need a radius: A." and "Corners not looked at: B (a waterfall leg)." in said(res)


# ---------------------------------------------------------------------------------------------------------------------
# with a drawing behind the piece the drawing decides
# ---------------------------------------------------------------------------------------------------------------------
def drawn(tmp_path, colours, name):
    """A made-up template of the L top, its edges in the templater's colours, from the bottom one round to the left."""
    import synthetic
    import template_check as tc
    d, m = synthetic._doc()
    pts = [(x - 10, y - 10) for x, y in L_TOP]
    for k, c in enumerate(colours):
        m.add_line(pts[k], pts[(k + 1) % 6], dxfattribs=c)
    return tc.safe_facts(tc.run(synthetic._save(d, str(tmp_path), name)))


def test_with_a_drawing_behind_the_piece_the_marks_decide_nothing(tmp_path):
    import synthetic
    G, R = synthetic.G, synthetic.R
    walls = drawn(tmp_path, (G, R, R, R, R, R), "roe - vanity")                  # only its front is green: no corner needs a radius
    j = job({k: "X" for k in range(6)}, L_TOP)
    prog, lay = syn.write(str(tmp_path), j)
    assert square(cnc_check.check(prog, lay, templates=[walls])) == [] and len(square(cnc_check.check(prog, lay))) == 1
    green = drawn(tmp_path, (G, G, R, R, R, G), "roe - vanity 2")
    res = cnc_check.check(prog, lay, templates=[green])
    assert [f.title.split(" at ")[0] for f in square(res)] == ["Piece A: the outside corner"] * 2       # the templater's own: a line for each, as before


def test_another_managers_drawing_and_the_marks_are_one_line(tmp_path):
    import synthetic
    G, R = synthetic.G, synthetic.R
    his = drawn(tmp_path, (G, G, R, R, R, G), "roe - vanity")
    a, b = L_TOP, syn.rect(84, 15, 30, 20)
    j = syn.Job(name="made-up tops", slab=syn.scan(130, 60), pieces=[bare(a), bare(b)], texts=syn.edge_marks(b, range(4), "X"))
    prog, lay = syn.write(str(tmp_path), j)
    res = cnc_check.check(prog, lay, templates=[his], known=dict(job=False, wall={}, faucet={}))
    (f,) = square(res)
    assert f.title == "6 exposed corners are square and need a radius: B (4), A (2)." and len(f.lines) == 3
    assert f.lines[1].endswith("square in the templater's drawing \"roe - vanity\" too.") and f.lines[2].startswith("Both edges at each corner of B are marked X")
    assert sum(c["text"] == "square" for c in res["job"].corner_marks) == 6


# ---------------------------------------------------------------------------------------------------------------------
# on the sheet, the close-up, and when it is saved again
# ---------------------------------------------------------------------------------------------------------------------
def three_tops():
    a, b, c = syn.rect(5, 8, 40, 25), syn.rect(52, 8, 30, 25), syn.rect(5, 40, 36, 20)
    return syn.Job(name="made-up tops", slab=syn.scan(120, 70), pieces=[bare(p) for p in (a, b, c)],
                   texts=syn.edge_marks(a, (BOTTOM, RIGHT), "X") + syn.edge_marks(b, range(4), "X") + syn.edge_marks(c, (LEFT, BOTTOM, RIGHT), "X"))


def test_each_square_corner_is_marked_on_the_sheet_and_one_close_up_shows_the_piece_with_the_most(tmp_path):
    res = run(tmp_path, three_tops())
    fig, ax, lay = picture.draw(res)
    try:
        assert sum(t.get_text() == "square" for t in ax.texts) == 7
        side = " ".join(" ".join(t.get_text().split()) for a in fig.axes for t in a.texts)
        assert '"square": an exposed corner with no radius' in side and "R ...:" not in side and "need a radius: B (4), C (2), A (1)." in side
        sheet_texts_ok(res, ax, lay)
    finally:
        plt.close(fig)
    data = json.loads(json.dumps(report.to_dict(res)))
    (f,) = [x for x in data["findings"] if x["rule"] == "A9" and x["level"] == "WARNING"]
    assert closeups.default_ask(data)["show"].count(f["id"]) == 1
    fig, ax, lay, _ = closeups.closeup(data, f)
    try:
        assert closeups.faults(fig, ax, lay) == [] and sum(t.get_text() == "square" for t in ax.texts) == 4        # B's four
    finally:
        plt.close(fig)


def test_with_a_corner_less_or_a_piece_less_it_is_the_same_finding(tmp_path):
    def data(j):
        return json.loads(json.dumps(report.to_dict(run(tmp_path, j))))

    def rows(d):
        return [dict(id=f["id"], rule=f["rule"], level=f["level"], piece=f["piece"], step=f["step"], title=f["title"], at=f["at"], topic=f["topic"])
                for f in d["findings"] if f["level"] in ("CRITICAL", "WARNING")]
    before = three_tops()
    after = three_tops()
    after.pieces[1].radius = {0: 0.5, 1: 0.5, 2: 0.5, 3: 0.5}                    # the piece with the most has its radii now
    old, new = data(before), data(after)
    fixed, still, fresh = changes.compare(rows(old), rows(new), old, new)
    assert (fixed, fresh) == ([], []) and [r["title"] for r in still] == ["3 exposed corners are square and need a radius: C (2), A (1)."]
