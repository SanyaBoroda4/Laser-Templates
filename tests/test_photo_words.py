"""What the email's photos show since the shop's words of 2026-12-26 on eight test emails (Task 85): a sink too close to a side panel, on the big photo and
close up, and its two center lines; the distance to the wall; a bit of the outline drawn black; the range's opening in three spots; no useless number on
an island; a farmhouse sink's words in its notch; and a pin that goes where its words have room. Since the words of that afternoon on five of them (Task
86): a cut-out's radius inside the cut-out. Made-up drawings only (tests/synthetic.py)."""
import math
import os
import sys

import pytest
from shapely.geometry import LineString, Point, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import canvas  # noqa: E402
import marks  # noqa: E402
import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from test_checker import walled  # noqa: E402
from test_sink_panels import sink  # noqa: E402

ORANGE = canvas.SEV["WARNING"]


@pytest.fixture(autouse=True)
def _names(monkeypatch):
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def photos(res, folder):
    """The big photo and the zoomed ones, each as it must be (painted.problems)."""
    pics = painted.email(res, folder, focus=markup.pick_focus([res]).get(0, ()))[1]
    assert {p.name: painted.problems(res, p) for p in pics} == {p.name: [] for p in pics}
    return pics


def plan_of(pic):
    return pic.drawings[0][1].plan


def colors(items):
    """{a text: its color}."""
    return {painted.said(it): it.color for it in items}


def own_lines(pic, key):
    """The painted lines of one of the check's own marks."""
    return [ln for ln in pic.lines if ln.get_gid() == f"m:{key}"]


def size_of(it):
    """The size of an item's text, in the wording it got."""
    return it.sizes.get(it.spot().form, it.fs)


# ---------------------------------------------------------------------------- a sink too close to its panel
@pytest.mark.parametrize("left, right, big, near", [
    (1.5625, 0.875, {'1 9/16"': marks.OFF, '7/8" to the panel': marks.OFF}, {'1 9/16"': marks.OFF, '7/8"': marks.OFF}),        # both too little
    (4.0, 1.4375, {'4"': marks.SINK, '1 7/16" to the panel': marks.OFF}, {'4"': marks.SINK, '1 7/16"': marks.OFF}),
    (1.4375, 4.0, {'1 7/16" to the panel': marks.OFF, '4"': marks.SINK}, {'1 7/16"': marks.OFF, '4"': marks.SINK}),
    (6.0, -0.5, {'6"': marks.SINK, '1/2" past the panel': marks.OFF}, {'6"': marks.SINK, '1/2" past': marks.OFF})])
def test_both_distances_to_the_panels_are_on_both_photos(tmp_path, left, right, big, near):
    """The shop, 2026-12-26: "it should be a zoomed in photo with all the details like what is the distance from both sides of sink cut out to panels". The
    side with too little is in the warning's color, and on the big photo it says what it is. Past the panel there is nothing to measure across: no arrow."""
    photo, zoom = photos(sink(tmp_path, left, right), tmp_path / "e")
    assert colors(photo.tagged("room")) == big and colors(zoom.tagged("room")) == near
    for pic in (photo, zoom):
        assert [bool(it.pill) for it in pic.tagged("room")] == [it.color == marks.OFF for it in pic.tagged("room")]
        assert {g for g in pic.gids if g.startswith("m:room")} == {"m:room0left"} | ({"m:room0right"} if right > 0 else set())


def test_a_sink_with_room_has_no_numbers_to_its_panels(tmp_path):
    (photo,) = photos(sink(tmp_path, 4.0, 2.125), tmp_path / "e")                     # and nothing to zoom in on
    assert photo.tagged("room") == [] and not [g for g in photo.gids if g.startswith("m:room")]


@pytest.mark.parametrize("angle", [0.0, 45.0, 90.0, 180.0, 270.0])
def test_the_zoomed_photo_shows_the_whole_cabinet_and_names_what_it_shows(tmp_path, angle):
    """Both panels by name, left and right as the words say them: seen from the front, however the piece lies; the sink's rim with the reveal and the lip
    that were counted, dashed, and where it is past the panel; the space between the panels; and both center lines by name. The tick from the cut-out to
    the rim says what is counted; in a cabinet at 45 degrees it has no room, and the photo's heading says it alone (Task 86)."""
    res = sink(tmp_path, 1.5625, 0.875, angle=angle)
    _, zoom = photos(res, tmp_path / "e")
    fr, (x0, x1, y0, y1) = res["survey"][0]["fit"]["_frame"], plan_of(zoom).window
    for s in (fr["sL"], fr["sR"]):
        for t in (fr["b0"], fr["b1"]):
            x, y = marks.in_frame(fr, s, t)
            assert x0 < x < x1 and y0 < y < y1
    assert zoom.left == (['1/8" reveal + 1" lip'] if angle == 45.0 else [])
    for words, side in (("left panel", -1), ("right panel", 1), ('1 9/16"', -1), ('7/8"', 1), ("middle of the cabinet", -1), ("center of the sink", 1)):
        at = zoom.text(words).spot()
        assert side * (tc.dot((at.x, at.y), fr["rt"]) - (fr["sL"] + fr["sR"]) / 2) > 0, words
    seen = [t.replace(" · ", " ") for t in zoom.texts]
    assert '26 7/16" between the panels sink 26 1/4"' + ", reveal and lip assumed" * (angle != 45.0) in seen and '3/8" off center' in seen
    assert ('1/8" reveal + 1" lip' in seen) == (angle != 45.0)
    if angle != 45.0:
        assert math.dist(*zoom.text('1/8" reveal + 1" lip').spot().wire) == pytest.approx(1.125, abs=1e-6)
    assert own_lines(zoom, "panel0left") and own_lines(zoom, "panel0right") and "m:space0" in zoom.gids
    rim = own_lines(zoom, "rim0.0") + own_lines(zoom, "rim0.1")
    assert {(ln.get_color(), ln.is_dashed()) for ln in rim} == {(marks.SINK, True), (canvas.SEV["CRITICAL"], False)}            # red: past the panel


@pytest.mark.parametrize("left, right, email, kw, words", [
    (1.5, 1.5, "Sink lip 1 inch", {}, ('27" between the panels sink 26 1/4", reveal assumed', '1/8" reveal + 1" lip')),
    (1.5, 1.5, "Sink lip 3/4 inch", {}, ('27" between the panels sink 25 3/4", reveal assumed', '1/8" reveal + 3/4" lip')),
    (1.5, 1.5, None, dict(sink_line=0.25), ('27" between the panels sink 26 1/2", lip assumed', '1/4" reveal + 1" lip')),
    (1.5, 1.5, "Sink lip 3/4 inch", dict(sink_line=0.25), ('27" between the panels sink 26"', '1/4" reveal + 3/4" lip')),
    (1.5, 1.5, None, dict(lip=1.0), ('27" between the panels sink 26" as drawn',))])
def test_the_zoomed_photo_says_which_lip_was_counted(tmp_path, left, right, email, kw, words):
    """What of the reveal and the lip is assumed; an outline drawn round the cut-out is the rim itself, with no reveal. And a sink in the middle of its
    cabinet has no center lines there."""
    _, zoom = photos(sink(tmp_path, left, right, email, **kw), tmp_path / "e")
    assert set(words) <= {t.replace(" · ", " ") for t in zoom.texts} and any("reveal" in t for t in zoom.texts) == ("lip" not in kw)
    assert not [t for t in zoom.texts if "center" in t or "middle" in t] and not own_lines(zoom, "center0") + own_lines(zoom, "middle0")


@pytest.mark.parametrize("left, right", [(4.0, 2.5), (1.5625, 0.875)])
def test_the_two_center_lines_are_thin_and_told_apart(tmp_path, left, right):
    """The shop, 2026-12-26: "I can see 2 lines on the middle of the sink, and it is not possible to see anything as the right grey line is so thick. It is
    overlapping"."""
    for pic in photos(sink(tmp_path, left, right), tmp_path / "e"):
        (center,), (middle,), cv = own_lines(pic, "center0"), own_lines(pic, "middle0"), pic.drawings[0][1]
        assert (center.get_color(), center.is_dashed()) == (ORANGE, False) and (middle.get_color(), middle.is_dashed()) == (canvas.GREY, True)
        wide = center.get_linewidth(), middle.get_linewidth()
        assert max(wide) <= 0.6 * max(ln.get_linewidth() for ln in pic.lines if not (ln.get_gid() or "").startswith("m:"))         # than the outline's
        assert (left - right) / 2 * cv.ppu > sum(wide) / 2 + 1                                                                   # white between them


# ---------------------------------------------------------------------------- the distance to the wall
@pytest.mark.parametrize("back, gap, words", [(5.0625, 1 / 16, '5 1/8" to the wall'), (4.0, None, '4" to the wall'), (5.4375, 1 / 16, None), (6.0, None, None)])
def test_a_sink_too_close_to_the_wall_says_so_at_its_arrow(tmp_path, back, gap, words):
    """In the warning's color, with its pin beside it; with room enough it is a plain number."""
    res = walled(tmp_path, back, gap)
    photo, plan = (lambda p: (p, plan_of(p)))(photos(res, tmp_path / "e")[0])
    mine, warned = [it for it in photo.items if "to the wall" in painted.said(it)], [i for i, f in plan.marked if "(R3w)" in f.title]
    if words is None:
        assert mine == warned == [] and colors(photo.items)[tc.inch(back + (gap or 0))] == canvas.SET
        return
    (it,), (pin,) = mine, [p for p in photo.pins.values() if p.tag[1] in warned]
    assert painted.said(it) == words and it.color == marks.OFF and it.pill
    assert painted.shape(pin).distance(plan.lines["wall0"]) * photo.drawings[0][1].ppu < 40


# ---------------------------------------------------------------------------- a bit of the outline drawn black
@pytest.mark.parametrize("long, ring", [(0.5, True), (2.875, True), (3.0, False), (3.125, False)])
def test_a_short_black_bit_has_a_ring_and_its_pin_beside_it(tmp_path, long, ring):
    """The shop, 2026-12-26: "you place alarm A7 and A8 right on that corners so we can really see anything on general photo". Under 3" the pin stands
    beside a ring round the bit, never on it, with its words; a longer one is long enough to be seen under its pin. The row says how long it is."""
    cut = long / math.sqrt(2)
    res = tc.run(synthetic.black_corner(str(tmp_path), cut))
    (photo,), (f,) = photos(res, tmp_path / "e"), [f for f in res["findings"] if f.rule == "R0" and f.severity == "WARNING"]
    assert f.email["note"] == f"**{tc.inch(long)}** of the outline is drawn black: polished?"
    rings, bit = [(c, r) for q, c, r, _ in plan_of(photo).rings if q == f.at], LineString([(48, 22 - cut), (48 - cut, 22)])
    (pin,) = [p for p in photo.pins.values() if dict(plan_of(photo).marked)[p.tag[1]] is f]
    assert len(rings) == ring and (painted.shape(pin).distance(bit) > 0) == ring
    if ring:
        assert f"{tc.inch(long)} drawn black, polished ?" in photo.texts and Point(rings[0][0]).buffer(rings[0][1]).contains(bit)


# ---------------------------------------------------------------------------- the range's opening
@pytest.mark.parametrize("taper, row, numbers", [
    (0.0, '30" front, middle and rear', ['30"', '30" range', '30"']),
    (0.25, '30" front · 30 1/8" middle · 30 1/4" rear', ['30 1/4"', '30 1/8" 30" range', '30"'])])
def test_a_ranges_opening_is_measured_in_three_spots(tmp_path, taper, row, numbers):
    """The shop, 2026-12-26: "The distance between 2 pieces where the range should be measure in 3 spots (front, rear and middle)". Where the three are the
    same one of the outer numbers may go for want of room; where they differ none may."""
    res = tc.run(synthetic.range_pair(str(tmp_path), taper=taper))
    photo = photos(res, tmp_path / "e")[0]
    assert [c.get("note") or c["value"] for c in tc.checklist(res) if c["row"] == "Range opening"] == [row]
    got, arrows = photo.tagged("range"), [plan_of(photo).lines[f"range0.{j}"].centroid.y for j in range(3)]
    assert [painted.said(it) for it in got] == numbers
    assert [round(y, 2) for y in arrows] == [24.5, 12.75, 1.0]                                          # rear, middle, front
    assert [it.worth for it in got] == ([canvas.WANTED, canvas.MUST, canvas.WANTED] if not taper else [canvas.MUST] * 3)


@pytest.mark.parametrize("bit", [0.5, 1.0])
def test_a_ranges_front_arrow_stands_clear_of_the_marks_at_its_corners(tmp_path, bit):
    """Both front corners of the opening drawn black: the arrow stands further in, clear of their rings, and the middle one halfway between the others."""
    photo = photos(tc.run(synthetic.range_pair(str(tmp_path), bit=bit)), tmp_path / "e")[0]
    plan = plan_of(photo)
    rear, middle, front = (plan.lines[f"range0.{j}"] for j in range(3))
    assert len(plan.rings) == 2 and all(front.distance(Point(c)) > r for _, c, r, _ in plan.rings)
    assert front.centroid.y > 3 and rear.centroid.y == pytest.approx(24.5) and middle.centroid.y == pytest.approx((front.centroid.y + 24.5) / 2)
    assert [painted.said(it) for it in photo.tagged("range")] == ['30"', '30" range', '30"']


def test_a_strip_of_stone_behind_the_range_has_no_number_on_it(tmp_path):
    photo = photos(tc.run(synthetic.range_notch(str(tmp_path))), tmp_path / "e")[0]
    behind = LineString([(30, 25.5), (60, 25.5)])                                                        # the notch's own back edge
    assert plan_of(photo).lines["range0.0"].centroid.y < 24 and all(painted.shape(it).distance(behind) > 0.3 for it in photo.tagged("range"))


@pytest.mark.parametrize("long, taper, words", [(90.0, 0.0, ['24"'] * 3), (120.0, 0.0, ['24"'] * 3), (120.0, 0.25, ['24 1/4"', '24 1/8"', '24"'])])
def test_a_small_opening_in_a_long_kitchen_loses_the_word_before_a_number(tmp_path, long, taper, words):
    """No thin line of a number crosses the arrow before or behind it: the middle one stands on the stone beside the opening then."""
    photo = photos(tc.run(synthetic.range_pair(str(tmp_path), gap=24.0, long=long, taper=taper)), tmp_path / "e")[0]
    got, plan = photo.tagged("range"), plan_of(photo)
    assert [painted.said(it) for it in got] == words
    for j, it in enumerate(got):
        wire = LineString(it.spot().wire) if it.spot().wire else None
        assert wire is None or not any(wire.intersects(plan.lines[f"range0.{k}"]) for k in range(3) if k != j)


# a number out on a thin line: (where that ends, from the middle of its arrow, how long the arrow is, whether it is fine)
OWN_ARROW = [
    ((0.0, 0.8), 4.0, True), ((0.8, 0.45), 4.0, True), ((0.8, 0.25), 0.26, True),      # away from the arrow, at 30 and at 17 degrees
    ((0.8, 0.05), 4.0, False), ((0.8, 0.0), 4.0, False), ((0.8, 0.07), 0.26, False),   # nearly along it, or on it: which is which?
    ((0.8, 0.0), 0.17, True)]                                                          # an arrow of 12 pt: the line goes on from its head


@pytest.mark.parametrize("to, long, fine", OWN_ARROW)
def test_a_thin_line_starts_on_its_own_arrow_and_leaves_it(to, long, fine):
    """The canvas takes a dearer place before a line that runs along the arrow; and the audit finds one that does, or that comes back over it."""
    cv = canvas.Canvas(72.0, (0, 6, 0, 4))
    cv.arrow((3 - long / 2, 2), (3 + long / 2, 2), "k", 1.2, "free0", head=9)
    w, end = cv.size("1 7/8\"", 12)[0], (3 + to[0], 2 + to[1])
    it = cv.text("1 7/8\"", [canvas.Spot(end[0] + (w / 2 if to[0] else 0), end[1] + (0 if to[0] else 0.12), how="lead", wire=((3, 2), end)),
                            canvas.Spot(3, 1, cost=5.0, how="lead", wire=((3, 2), (3, 1.2)))], 12, "k", own=frozenset(["free0"]))
    first = it.spots[0]
    cv.settle()
    assert (it.spot() is first) == fine
    it.spots[it.at] = first                                                             # and there all the same
    fig = markup.plt.figure(figsize=(6, 4), dpi=100)
    found = {what for what, _, _ in canvas.faults(markup.paint(fig, cv, 1.0, 0, 0, 6, 4))}
    markup.plt.close(fig)
    assert ("across a line" in found) != fine


# ---------------------------------------------------------------------------- an island's sink
@pytest.mark.parametrize("back, deep, front, behind", [(18.0, 40.0, '6"', None), (5.5, 27.5, '5 1/2"', None), (5.4375, 26.875, '5 7/16"', '5 7/16"')])
def test_no_number_behind_a_sink_with_no_wall_behind_it(tmp_path, back, deep, front, behind):
    """The shop, 2026-12-26, on 35 5/16" behind an island's sink: "is useless here. We dont need this dimension on the island". Under 5 1/2" it stays: a
    faucet needs that. The report and the JSON have it as before."""
    res = tc.run(synthetic.island_sink(str(tmp_path), back, deep))
    photo = photos(res, tmp_path / "e")[0]
    assert sorted(painted.said(it) for it in photo.items if it.kind == "setback") == sorted(t for t in (front, behind) if t)
    (row,), said = tc.to_dict(res)["setbacks"], tc.report(res)
    assert sorted([row["front"]["min"], row["back"]["min"]]) == pytest.approx(sorted([back, deep - back - 16.0]), abs=6e-4)
    assert f'{row["front"]["text"]} to the {row["front"]["to"]}, {row["back"]["text"]} to the {row["back"]["to"]}' in said


# ---------------------------------------------------------------------------- a farmhouse sink
@pytest.mark.parametrize("kw, usual", [
    ({}, True), (dict(wide=20.0, deep=12.0), False), (dict(wide=42.0, deep=22.0), True), (dict(turned=1), True), (dict(turned=2), True),
    (dict(turned=3), True), (dict(island=True), True), (dict(wide=20.0, deep=12.0, long=170.0), False), (dict(long=200.0, reveal=(0.25, 0.3125, 0.4375)), False)])
def test_a_farmhouse_sinks_words_stand_in_its_notch_and_its_notes_alike(tmp_path, kw, usual):
    """The shop, 2026-12-26: "make farmhouse sink reveal 1/4 smaller font to it can fit inside the sink cutout and then r 1/2 can fit symetrically". The words
    are as big as they can be there. The notes of the two back corners stand alike, in the notch or, where it has no room for both, on the stone beside it;
    so do those of the two front corners."""
    res = tc.run(synthetic.farmhouse(str(tmp_path), **kw))
    photo = photos(res, tmp_path / "e")[0]
    plan, (it,) = plan_of(photo), photo.tagged("farm")
    a, b, c = plan.pieces[0].farm[0]["sides"]
    notch = Polygon([a.p0, a.p1, b.p0, b.p1, c.p0, c.p1])
    assert notch.contains(painted.shape(it)) and marks.NOTCH_LEAST <= size_of(it) <= plan.sty["small"] and (size_of(it) == plan.sty["small"]) == usual
    along = marks.unit((b.p1[0] - b.p0[0], b.p1[1] - b.p0[1]))
    for words in ('R 1/2"', 'R 1/4"'):
        near = sorted((x for x in photo.items if painted.said(x) == words), key=lambda x: painted.shape(x).distance(notch))[:2]
        (s0, t0), (s1, t1) = [[tc.dot((x.spot().x - b.middle[0], x.spot().y - b.middle[1]), v) for v in (along, b.normal)] for x in near]
        assert len(near) == 2 and s0 == pytest.approx(-s1, abs=0.6) and t0 == pytest.approx(t1, abs=0.6), words


def test_a_notch_too_small_for_its_words_has_them_in_front_in_the_usual_size(tmp_path):
    """Smaller than 10 pt nobody can read them."""
    photo = photos(tc.run(synthetic.farmhouse(str(tmp_path), wide=20.0, deep=12.0, long=230.0)), tmp_path / "e")[0]
    (it,) = photo.tagged("farm")
    assert it.spot().how == "front" and size_of(it) == plan_of(photo).sty["small"] and painted.shape(it).bounds[3] < 0
    assert min(px for words, px in photo.px if "farmhouse" in words) >= painted.LEAST_PX


# ---------------------------------------------------------------------------- a pin and its words (the canvas)
GAP = "installation gap ?"


def wall():
    """(a canvas with a wall across it at y = 2, how high its words stand right over a pin of 10 pt that is on it)."""
    cv = canvas.Canvas(72.0, (0, 10, 0, 4))
    cv.line([(0, 2), (10, 2)], "k", 1)
    return cv, 2 + (10 + 6) / 72 + cv.size(GAP, 14)[1] / 2


@pytest.mark.parametrize("dear, goes", [(1.0, True), (canvas.WORDLESS + 0.5, False)])
def test_a_pin_goes_along_its_wall_to_where_its_words_have_room(dear, goes):
    """The shop, 2026-12-26: "Just make it visible so we understand what these alarms are about without zooming in and reading below the description". Another
    text stands where the words would be at the pin's first place."""
    cv, over = wall()
    cv.text("in the way", [canvas.Spot(2, over)], 14, "k", worth=canvas.MUST, order=1)
    pin = cv.pin("A1", ORANGE, [canvas.Spot(2, 2), canvas.Spot(7, 2, cost=dear)], 12, 10.0)
    words = cv.text(GAP, [canvas.Spot(2, over), canvas.Spot(7, over)], 14, "k", worth=canvas.SAYS, order=3, follow=pin)
    cv.settle()
    cv.polish()
    assert (pin.at, words.at) == ((1, 1) if goes else (0, None))


@pytest.mark.parametrize("worth, room, places", [
    (canvas.WANTED / 2, True, (0, 1, 1)), (canvas.WANTED / 2, False, (1, 0, 0)), (canvas.MUST, True, (0, 1, 1)), (canvas.MUST, False, (0, 1, None))])
def test_a_pin_that_makes_room_takes_its_words_along(worth, room, places):
    """A number wants the pin's place, and the pin has another one. With room for its words there both go. Without it the pin stays, the number stands at
    its next place, and everything is as it was; only for a value the picture cannot do without it goes all the same."""
    cv, over = wall()
    pin = cv.pin("A1", ORANGE, [canvas.Spot(2, 2), canvas.Spot(7, 2, cost=1.0)], 12, 10.0)
    words = cv.text(GAP, [canvas.Spot(2, over), *([canvas.Spot(7, over)] if room else [])], 14, "k", worth=canvas.SAYS, order=2, follow=pin)
    under = 2 - cv.size("1/2", 14)[1] / 2 - 6 / 72
    number = cv.text("1/2", [canvas.Spot(2, under), canvas.Spot(5, 1, cost=5.5)], 14, "k", worth=worth, order=1)
    cv.settle()
    cv.polish()
    assert (number.at, pin.at, words.at) == places


@pytest.mark.parametrize("dear, stays", [(1.0, False), (canvas.WORDLESS + 0.5, True)])
def test_words_do_not_stand_right_beside_another_findings_pin(dear, stays):
    """They would name the wrong one: nearer to another pin than to their own they go to another place, if that costs little more."""
    cv = canvas.Canvas(72.0, (0, 10, 0, 4))
    w = cv.size(GAP, 14)[0]
    beside = (10 + 7) / 72 + w / 2                                                                      # 7 pt off its own pin, 5 pt off the other one
    own = cv.pin("A1", ORANGE, [canvas.Spot(4, 2)], 12, 10.0)
    cv.pin("A2", ORANGE, [canvas.Spot(4 + beside + w / 2 + (10 + 5) / 72, 2)], 12, 10.0)
    words = cv.text(GAP, [canvas.Spot(4 + beside, 2), canvas.Spot(4 - beside, 2, cost=dear)], 14, "k", worth=canvas.SAYS, order=2, follow=own)
    cv.settle()
    cv.polish()
    assert words.at == (0 if stays else 1)


# ---------------------------------------------------------------------------- a cut-out's radius stands inside the cut-out (Task 86)
def with_hole(folder, **hole):
    """A 72" run between two walls with one cut-out in it."""
    top = dict(pts=[(0, 0), (72, 0), (72, 25.5), (0, 25.5)], colors="grrr", lines=[((0, 1.5), (72, 1.5))], **hole)
    return tc.run(synthetic.shaped(str(folder), [top]))


def cut_note(pic):
    """(how the cut-out's radius note stands: inside, or on the stone; its size against the usual one) and the item."""
    (it,) = [it for it in pic.items if it.kind == "radius" and it.tag[0] == "inside"]
    holes = [lp["poly"] for p in plan_of(pic).pieces for lp in p.inner_loops]
    inside = any(h.contains(painted.shape(it)) for h in holes)
    assert inside or not any(h.intersects(painted.shape(it)) for h in holes)                          # never across its edge
    return ("inside" if inside else "on the stone", round(plan_of(pic).sty["small"] - size_of(it), 2)), it


@pytest.mark.parametrize("make, note", [
    (lambda d: with_hole(d, sinks=[(30, 6, 24, 15, 0.75)]), 'R 3/4"'),                                # one pin in it: the lip's question
    (lambda d: sink(d, 1.5625, 0.875), 'R 1/2"'),                                                     # four pins, two center lines, "3/8" off center"
    (lambda d: tc.run(synthetic.crowded_vanity(str(d))), 'R 1 3/4"')])
def test_a_cut_outs_radius_stands_in_the_cut_out(tmp_path, make, note):
    """The shop, 2026-12-26, of a sink full of pins whose radius stood on the stone, where the number to the panel belongs: "R 1 3/4" must be inside the sink
    cut out so 1 5/8" must be close to cabinet panel"."""
    photo = photos(make(tmp_path), tmp_path / "e")[0]
    how, it = cut_note(photo)
    assert how == ("inside", 0) and painted.said(it) == note


@pytest.mark.parametrize("high, less", [(4.0, 3.0), (4.25, 1.5), (4.5, 0.0)])
def test_a_low_cut_out_has_its_radius_a_little_smaller(tmp_path, high, less):
    """As little as it takes, 3 pt at the most, and for this note alone: the others keep their size."""
    (photo,) = photos(with_hole(tmp_path, sinks=[(30, 9, 30, high, 0.75)]), tmp_path / "e")
    assert cut_note(photo)[0] == ("inside", less) and {0.0, *marks.CUT_SMALLER} == {0.0, 1.5, 3.0}
    assert {size_of(x) for x in photo.items if x.kind == "setback"} == {plan_of(photo).sty["small"]}


@pytest.mark.parametrize("wide, high", [(30, 3.0), (7, 7), (3, 3)])
def test_a_cut_out_too_small_for_its_radius_has_it_on_the_stone_at_its_corner(tmp_path, wide, high):
    """Too low for the note, or full with its pin alone: on the stone, in the usual size, right at one of its corners, with no line to it."""
    (photo,) = photos(with_hole(tmp_path, sinks=[(30, 9, wide, high, 0.75)]), tmp_path / "e")
    how, it = cut_note(photo)
    corners = [Point(x, y) for x in (30, 30 + wide) for y in (9, 9 + high)]
    assert how == ("on the stone", 0) and it.spot().how == "on" and not photo.leads
    assert min(painted.shape(it).distance(q) for q in corners) < 25 * plan_of(photo).pt


@pytest.mark.parametrize("hole", [dict(holes=[(36, 12, 16.0)]), dict(holes=[(36, 12, 4.0)]), dict(sinks=[(30, 6, 24, 15, 0)])])
def test_a_round_hole_and_a_square_cut_out_have_no_radius_to_write(tmp_path, hole):
    (photo,) = photos(with_hole(tmp_path, **hole), tmp_path / "e")
    assert not [it for it in photo.items if it.kind == "radius"] and not [t for t in photo.texts if t.startswith("R ")]


def test_the_number_to_the_panel_stands_right_at_the_panel(tmp_path):
    """With the radius out of its way."""
    photo = photos(sink(tmp_path, 1.5625, 0.875), tmp_path / "e")[0]
    (it,), panel = [it for it in photo.tagged("room") if "to the panel" in painted.said(it)], 20 + 1.5625 + 24 + 0.875
    assert 0 < painted.shape(it).bounds[0] - panel < 20 * plan_of(photo).pt and it.spot().how != "lead"
