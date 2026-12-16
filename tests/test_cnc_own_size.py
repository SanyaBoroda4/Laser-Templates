"""Task 56: a piece is named by its own size, turned with it, never by its box on the slab's axes (the shop, 2026-12-16:
"ok" to naming every piece in the CNC reports by its own size). A piece laid a little turned has a bigger box: 0.2
degrees on a 74 5/8" piece adds 1/4" across, and the planning chat once took such a box for a piece cut too big.
Made-up jobs only (tests/cnc_synthetic.py)."""
import math
import os
import sys

import pytest
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import cnc_synthetic as syn  # noqa: E402
from cnc import checks, cnc_check, layout, limits, report, words  # noqa: E402


def turned(pts, turn, at):
    """Corners turned by `turn` degrees round 0,0, then moved so that their box's lower left corner is at `at`."""
    a = math.radians(turn)
    q = [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in pts]
    dx, dy = at[0] - min(p[0] for p in q), at[1] - min(p[1] for p in q)
    return [(x + dx, y + dy) for x, y in q], (dx, dy)


def turned_job(turn):
    """A 72" × 26" counter with a 30" × 16" sink turned with it, and a 40" × 30" panel mitered on its right edge, both
    laid `turn` degrees off the slab's axes."""
    counter, (dx, dy) = turned(syn.rect(0, 0, 72, 26), turn, (8, 8))
    a = math.radians(turn)
    cx, cy = 36 * math.cos(a) - 13 * math.sin(a) + dx, 36 * math.sin(a) + 13 * math.cos(a) + dy     # the sink's centre, with the counter
    sink = syn.Cutout(cx - 15, cy - 8, 30, 16, r=0.5, turn=turn)
    panel, _ = turned(syn.rect(0, 0, 40, 30), turn, (92, 8))
    return syn.Job(name="made-up program", slab=syn.scan(150, 90),
                   pieces=[syn.Piece(counter, cutouts=[sink]), syn.Piece(panel, miter_edges=(1,))])


@pytest.mark.parametrize("turn", [0.2, 5.0])
def test_a_piece_laid_turned_is_named_by_its_own_size_everywhere(tmp_path, turn):
    from cnc import picture
    from service import inbox
    import matplotlib.pyplot as plt
    prog, lay = syn.write(str(tmp_path), turned_job(turn))
    res = cnc_check.check(prog, lay)
    st = res["st"]
    a, a1, b = st.by_label("A"), st.by_label("A1"), st.by_label("B")
    own = {"A": '72" × 26"', "A1": '30" × 16"', "B": '40" × 30"'}
    boxes = {words.size(*r.outline.size) for r in (a, a1, b)}
    assert boxes.isdisjoint(own.values())                    # laid turned, each box reads bigger than the piece

    # the outline: its own size and its turn; its box stays its place on the slab
    for r in (a, a1, b):
        assert r.outline.turn == pytest.approx(turn, abs=0.01)
        assert words.size(*r.outline.own) == own[r.label]
    assert a.outline.size[0] > 72.05 and a.outline.size == pytest.approx((a.poly.bounds[2] - a.poly.bounds[0], a.poly.bounds[3] - a.poly.bounds[1]))

    # the report: the piece list says the turn; no line names a piece by its box
    txt = report.text(res)
    lines = txt.splitlines()
    for label in ("A", "A1", "B"):
        assert any(ln.startswith(f"  {label:<4}{own[label]} (turned {turn:.1f}°)") for ln in lines), label
    assert not any(box in txt for box in boxes)
    titles = [f.title for f in res["findings"]] + [ln for f in res["findings"] for ln in f.lines]
    assert 'Piece A (72" × 26") is cut free by blade cut 4, before the waterjet starts.' in titles
    assert "Miters: B's right edge, 30\", step 10 (45.5°). B (40\" × 30\") is a waterfall or panel." in titles

    # the data and the record: the own size, the turn; the box is the bounds
    d = report.to_dict(res)
    pa = next(p for p in d["pieces"] if p["label"] == "A")
    assert (pa["width"], pa["height"]) == pytest.approx((72.0, 26.0), abs=1e-3) and pa["turn"] == pytest.approx(turn, abs=0.01)
    assert pa["bounds"][2] - pa["bounds"][0] == pytest.approx(a.outline.size[0], abs=1e-3)
    c = d["cutouts"][0]
    assert (c["label"], c["width"], c["height"]) == ("A1", pytest.approx(30.0, abs=1e-3), pytest.approx(16.0, abs=1e-3))
    rec = {o["label"]: o for o in res["job"].record["outlines"]}
    assert rec["A"]["size"] == own["A"] and rec["A"]["turn"] == pytest.approx(turn, abs=0.01) and rec["B"]["size"] == own["B"]

    # the sheet's labels
    fig, ax, _ = picture.draw(res)
    try:
        shown = {t.get_text() for t in ax.texts}
    finally:
        plt.close(fig)
    assert {f'A  ·  {own["A"]}', f'B  ·  {own["B"]}', f'A1  {own["A1"]}'} <= shown
    assert not any(box in t for t in shown for box in boxes)

    # the message: its own size, never its box, never the turn
    rows = [inbox._row(f) for f in d["findings"] if f.get("level") in inbox.LEVELS]
    post = inbox.what_to_post(None, rows, False)
    msg = inbox.program_text("made-up program", d, post, rows, None)
    assert 'B (40" × 30") is a waterfall or panel.' in msg
    assert not any(box in msg for box in boxes) and "turned" not in msg


def test_only_an_outline_laid_a_little_off_the_slabs_axes_is_turned():
    def sides(pts):
        return list(zip(pts, pts[1:] + pts[:1]))

    def rect_turned(turn):
        return turned(syn.rect(0, 0, 60, 25), turn, (0, 0))[0]

    assert layout.own_turn(sides(rect_turned(3.0))) == pytest.approx(3.0, abs=0.01)
    assert layout.own_turn(sides(rect_turned(-0.2))) == pytest.approx(-0.2, abs=0.01)
    assert layout.own_turn(sides(rect_turned(limits.TURNED_MAX))) == pytest.approx(limits.TURNED_MAX, abs=0.01)
    assert layout.own_turn(sides(rect_turned(10.0))) == 0.0         # further off: not a piece laid a little turned; its box is its size
    angled_end = [(0, 0), (60, 0), (60, 20), (50, 30), (0, 30)]     # square on the slab, one corner cut at 45 degrees
    assert layout.own_turn(sides(angled_end)) == 0.0
    round_hole = layout.Outline(poly=Polygon([(5 + 3 * math.cos(k * math.pi / 60), 5 + 3 * math.sin(k * math.pi / 60)) for k in range(120)]),
                                kind="cut-out")
    assert round_hole.turn == 0.0 and round_hole.own == pytest.approx(round_hole.size)   # its chords are too short to tell a way
    panel = layout.Outline(poly=Polygon(rect_turned(0.2)))
    assert panel.turn == pytest.approx(0.2, abs=0.01) and panel.own == pytest.approx((60.0, 25.0), abs=1e-6)


def test_an_outline_of_a_record_is_named_by_its_own_size():
    """A record made before Task 56 says an outline's box in `size`: the points it keeps tell its own size. A rectangle on
    the slab's axes is kept as its box alone, and its box is its size."""
    pts, _ = turned(syn.rect(0, 0, 40, 30), 0.2, (10, 10))
    g = Polygon(pts)
    b = g.bounds
    older = dict(bbox=list(b), area=g.area, outline=[list(p) for p in pts] + [list(pts[0])], size=words.size(b[2] - b[0], b[3] - b[1]))
    assert older["size"] != '40" × 30"' and checks.record_size(older) == '40" × 30"'
    assert checks.record_size(dict(bbox=[0, 0, 40, 30], area=1200.0)) == '40" × 30"'
    assert checks.record_size(dict(bbox=[0, 0, 40.2, 30.3], area=1200.0, size='40" × 30"')) == '40" × 30"'
