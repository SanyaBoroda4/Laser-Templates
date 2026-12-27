"""The edges of a full-height splash (Task 86): its top edge red past the upper cabinet (R5), and its polish in words, with a length only where the color
changes (the shop, 2026-12-26). Made-up drawings only (tests/synthetic.py)."""
import os
import sys

import pytest
from shapely.geometry import Point

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import marks  # noqa: E402
import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

W, H = 60.0, 17.5                                                                 # the made-up splash (synthetic.tall_splash)
ALL = (-0.125, W + 0.125)                                                         # an upper cabinet over all of it, from wall to wall
NOTCH = [(0, 0), (W, 0), (W, H), (48, H), (48, 5), (20, 5), (20, H), (0, H)]      # with an opening in its top: a window, a hood
LOW_END = [(0, 0), (W, 0), (W, 6), (50, 6), (50, H), (0, H)]                      # its right end only 6" tall: a ledge


@pytest.fixture(autouse=True)
def _names(monkeypatch):
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def splash(folder, *args, **kw):
    return tc.run(synthetic.tall_splash(str(folder), *args, **kw))


def bare(res):
    return [(f.severity, f.title.removeprefix("top edge not polished past the upper cabinet: ")) for f in res["findings"]
            if f.rule == "R5" and (f.email or {}).get("asks") == "bare"]


def rows(res, row="Polish"):
    """The email's rows of this name: [(mark, words)]."""
    return [(r["mark"], r.get("note") or r.get("value")) for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] == row]


def pictures(res, folder):
    """The email's photos of a drawing, the big one first, and its sheet: each without a fault."""
    pics = painted.email(res, folder / "e", focus=markup.pick_focus([res]).get(0, ()), files=False)[1]
    assert [painted.problems(res, p) for p in [*pics, painted.sheet(res, folder, files=False)]] == [[]] * (len(pics) + 1)
    return pics


def asks_for(where, size):
    return f"Top edge, {where}: the last **{size}** past the upper cabinet is red. Nothing covers it: polish it too?"


# ---------------------------------------------------------------------------- R5: past the upper cabinet
@pytest.mark.parametrize("short, size", [(0.4375, None), (0.5, '1/2"'), (1.375, '1 3/8"'), (9.0, '9"')])
@pytest.mark.parametrize("left", [False, True])
def test_the_top_edge_past_the_upper_cabinet_is_polished(tmp_path, short, size, left):
    """The shop, 2026-12-26, on the last 1 3/8" of a top edge, red past the cabinet, at a green end: "Yes, it must be a critical warning with a separate
    zoomed in pic." Less than 1/2" is how the line was drawn."""
    res = splash(tmp_path, "rrrg" if left else "rgrr", over=[(short, ALL[1]) if left else (ALL[0], W - short)])
    end = "left end" if left else "right end"
    assert bare(res) == ([("CRITICAL", f"{size} at the {end}")] if size else [])
    assert rows(res) == [("ok", end)] + ([("crit", asks_for(end, size))] if size else [])
    assert markup.pick_focus([res]) == ({0: {next(i for i, f in markup.numbered(res) if f.rule == "R5")}} if size else {})


def test_each_end_has_its_own_question_and_its_own_photo(tmp_path):
    res = splash(tmp_path, "rgrg", over=[(1.375, W - 2)])
    assert sorted(bare(res)) == [("CRITICAL", '1 3/8" at the left end'), ("CRITICAL", '2" at the right end')]
    big, *close = pictures(res, tmp_path)
    assert sorted(t for t in big.texts if "polish" in t) == ['1 3/8" red, polish ?', '2" red, polish ?'] and len(close) == 2
    assert [sorted(p.texts) for p in close] == [sorted([size, "upper cabinet", "not polished", "polished end"]) for size in ('2"', '1 3/8"')]


def test_how_the_bare_bit_is_shown(tmp_path):
    """On the big photo a ring round that bit, its words, and the pin beside the ring. Close up the cabinet's black line with its name, the bit with its
    size, and the polished end."""
    res = splash(tmp_path, "rgrr", over=[(ALL[0], W - 1.375)])
    big, close = pictures(res, tmp_path)
    plan, (r,) = big.drawings[0][1].plan, res["bare"]
    (_, centre, radius, _), = [q for q in plan.rings if q[0] == r["at"]]
    assert all(Point(q).distance(Point(centre)) < radius for q in r["ends"])                                    # the ring holds all of it ...
    pin = big.pins[res["labels"][next(i for i, f in markup.numbered(res) if f.rule == "R5")]]
    assert abs(painted.shape(pin).distance(Point(centre).buffer(radius).exterior)) < 0.75 * plan.pt             # ... and the pin touches it
    assert '1 3/8" red, polish ?' in big.texts and sorted(close.texts) == ['1 3/8"', "not polished", "polished end", "upper cabinet"]


@pytest.mark.parametrize("colors, over, pts, said", [
    ("rrrr", [(1.375, W - 1.375)], None, []),                                                                   # both ends stand at a wall
    ("rgrr", [ALL], None, []), ("rgrr", [(ALL[0], W)], None, []),                                               # the cabinet covers all of it
    ("rgrr", [], None, []),                                                                                     # no black line at all: R4 asks about it
    ("rggr", [(ALL[0], W - 1.375)], None, []),                                                                  # polished all along
    ("ryrr", [(ALL[0], W - 1.375)], None, ['1 3/8" at the right end']),                                         # a flat polish is a polish
    ("rgrr", [(ALL[0], 30), (30, W - 1.375)], None, ['1 3/8" at the right end']),                               # two cabinets side by side
    ("rgrr", [(ALL[0], 30), (W - 12, W - 0.25)], None, []),                                                     # ... or apart: the last one covers the end
    ("rrrgrgrr", [(ALL[0], 20 - 1.375), (48, ALL[1])], NOTCH, ['1 3/8" at the opening']),
    ("rrrgrgrr", [(ALL[0], 20), (48 + 0.75, ALL[1])], NOTCH, ['3/4" at the opening']),
])
def test_where_nothing_covers_it_and_where_nobody_asks(tmp_path, colors, over, pts, said):
    assert [t for _, t in bare(splash(tmp_path, colors, over=over, pts=pts))] == said


def test_a_corner_with_a_radius_and_a_line_too_high(tmp_path):
    """The bit ends where the corner's own radius begins. A black line more than 0.6" over the edge is no cabinet's bottom."""
    assert bare(splash(tmp_path, "rgrr", over=[(ALL[0], W - 1.375)], radius={2: 0.25})) == [("CRITICAL", '1 1/8" at the right end')]
    for high, said in ((0.5, [("CRITICAL", '1 3/8" at the right end')]), (0.75, [])):
        path = synthetic.shaped(str(tmp_path), [dict(pts=[(0, 0), (W, 0), (W, H), (0, H)], colors="rgrr", lines=[((ALL[0], H + high), (W - 1.375, H + high))])],
                                name=f"demo - sink splash {high}")
        assert bare(tc.run(path)) == said


def test_a_splash_cut_at_its_seams(tmp_path):
    """The two ends of a splash round a window are pieces of their own: their inner sides are polished, and their tops past the cabinets too."""
    kw = dict(strip=(80.0, 10.0), top=synthetic.R)                                                               # the ends: 0" to 12" and 92" to 102"
    res = tc.run(synthetic.seam_splash(str(tmp_path), over=[(ALL[0], 12 - 1.375), (92 + 2, 102.125)], **kw))
    assert sorted(bare(res)) == [("CRITICAL", '1 3/8" at the right side'), ("CRITICAL", '2" at the left side')]
    assert rows(res)[1:] == [("crit", asks_for("right side", '1 3/8"')), ("crit", asks_for("left side", '2"'))]
    assert [t for p in pictures(res, tmp_path)[1:] for t in p.texts if "end" in t or "side" in t] == ["polished side"] * 2
    assert bare(tc.run(synthetic.seam_splash(str(tmp_path), over=[(ALL[0], 12), (92, 102.125)], name="demo - sink splash covered", **kw))) == []


def test_a_kitchens_top_is_not_asked(tmp_path):
    """The same lines round a countertop: the black line behind it is the wall, and its red edge is none to polish."""
    top = dict(pts=[(0, 0), (72, 0), (72, 25.5), (0, 25.5)], colors="ggrr", lines=[((0, 1.5), (71, 1.5)), ((0, 25.625), (72 - 1.375, 25.625))])
    res = tc.run(synthetic.shaped(str(tmp_path), [top]))
    assert [bool(p.tall) for p in res["pieces"]] == [False] and bare(res) == [] and res["bare"] == []


# ---------------------------------------------------------------------------- the polish in words
PART_TOP = [(0, 0), (W, 0), (W, H), (43, H), (0, H)]
PART_END = [(0, 0), (W, 0), (W, 8), (W, H), (0, H)]
PART_LEDGE = [(0, 0), (W, 0), (W, 6), (54, 6), (50, 6), (50, H), (0, H)]


@pytest.mark.parametrize("colors, pts, words", [
    ("rggg", None, "both ends, top"), ("rgrg", None, "both ends"), ("rgrr", None, "right end"), ("rrgr", None, "top"), ("ryyr", None, "right end, top"),
    ("rrrgggrr", NOTCH, "ledges, opening"), ("rrggrr", LOW_END, "ledges, opening"), ("rrrr", None, None)])
def test_a_side_polished_from_corner_to_corner_has_no_length(tmp_path, colors, pts, words):
    """The shop, 2026-12-26: "agent should not state how long are polished sides. Only when red line turns green then we measure how line is green line
    polished or if red turns yellow or if yellow turn green." Not in the list, not in the post, and on the photo nothing."""
    res = splash(tmp_path, colors, over=[], pts=pts)
    assert rows(res) == ([("ok", words)] if words else [])
    assert [ln for ln in res["talls"][0]["block"] if ln.startswith("Polish")] == [f"Polish: {words or 'none'}"]
    assert not res["returns"] and not [t for t in pictures(res, tmp_path)[0].texts if "polish" in t]


@pytest.mark.parametrize("colors, pts, words, photo", [
    ("rggrr", PART_TOP, 'right end; top edge 17", from where the red ends', 'polish 17"'),
    ("rryrr", PART_TOP, 'top edge 17", from where the red ends', 'polish 17" straight (flat polish)'),
    ("rrgyr", PART_TOP, 'top edge 17", from where the 43" yellow ends', 'polish 17" straight'),
    ("rrgrr", PART_END, 'right end 9 1/2", above the 8" red', 'polish 9 1/2" straight'),
    ("rgrrr", PART_END, 'right end 8", from where the red ends', 'polish 8" straight'),
    ("rrgrrrr", PART_LEDGE, 'ledge 6" at the right end, from where the red ends', 'polish 6" straight'),
])
def test_where_the_color_changes_the_polish_has_its_length(tmp_path, colors, pts, words, photo):
    """Red to green, red to yellow, yellow to green, on the top, an end and a ledge: how long the polish is from there, in the list and on the photo, with
    a ring where it begins."""
    res = splash(tmp_path, colors, over=[], pts=pts)
    assert [w for m, w in rows(res) if m == "ok"] == [words]
    big = pictures(res, tmp_path)[0]
    assert [t for t in big.texts if t.startswith("polish")] == [photo]
    assert [q[0] for q in big.drawings[0][1].plan.rings] == [r["point"] for r in res["returns"]] and len(res["returns"]) == 1


@pytest.mark.parametrize("room, usual", [(6.0, True), (3.0, False), (2.25, False)])
def test_the_ring_stays_off_an_outlet_under_it(tmp_path, monkeypatch, room, usual):
    """An outlet right under the place where the polish starts, `room` below the top edge: the ring is drawn smaller there, with white between it and the outlet.
    On a real splash it ran over the outlet's corner (seen in the test round of 2026-12-26). The audit of the pictures sees one that does."""
    res = splash(tmp_path, "rryrr", over=[], pts=PART_TOP, outlets=[(42, H - room - 4)])
    cv = pictures(res, tmp_path)[0].drawings[0][1]
    (_, _, radius, _), = cv.plan.rings
    white = (room - radius) * cv.ppu - (2.4 * cv.k + cv.plan.sty["lw"]) / 2                                     # pt, between the two lines
    assert (radius * cv.ppu == pytest.approx(marks.RING_PT["polish"] * cv.k)) == usual and white > marks.CLEAR_PT - 0.01
    if not usual:
        monkeypatch.setattr(marks, "CLEAR_PT", -40.0)
        assert "over a cut-out it is not about" in str(painted.problems(res, painted.email(res, tmp_path / "e", files=False)[1][0]))


def test_the_pieces_of_a_splash_have_sides(tmp_path):
    """"left end" may be a piece's own name: its edges are its sides. And a window's rim is polished without a length."""
    assert rows(tc.run(synthetic.seam_splash(str(tmp_path)))) == [("ok", "left end: right side, top; right end: left side, top")]
    res = tc.run(synthetic.window_splash(str(tmp_path)))
    assert rows(res) == [("ok", "top: underside; left side: right side; middle: both sides; right side: left side; bottom: top")]


@pytest.mark.parametrize("colors, photo, before", [
    ("gyrrr", 'polish 30" straight', 'red past it. The yellow runs 42" before that.'),
    ("ygrrr", 'polish 42" straight', 'red past it. The yellow runs 30" before that.'),
    ("grrrr", 'polish 30" straight', 'red on both sides of it. The wall (red) runs 42" before that.'), ("ggrrr", None, None), ("yyrrr", None, None)])
def test_a_top_where_yellow_turns_green(tmp_path, colors, photo, before):
    """On a top as on a splash: the green stretch, from where the yellow ends. A front of one color has no length."""
    top = dict(pts=[(0, 0), (30, 0), (72, 0), (72, 25.5), (0, 25.5)], colors=colors, lines=[((0, 1.5), (72, 1.5))])
    res = tc.run(synthetic.shaped(str(tmp_path), [top]))
    said = [ln.split(" straight, with ")[1] for ln in tc.report(res).splitlines() if " straight, with " in ln]
    assert said == ([before] if before else [])
    assert [t for t in pictures(res, tmp_path)[0].texts if t.startswith("polish")] == ([photo] if photo else [])
