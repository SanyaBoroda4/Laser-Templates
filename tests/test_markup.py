"""Tests for the pictures (checker/markup.py, marks.py, canvas.py), the finding anchors and the appliance-edge rule. Made-up drawings
only. What a picture shows is read with tests/painted.py; what no picture may have is in painted.problems()."""
import json
import math
import os
import subprocess
import sys

import matplotlib.pyplot as plt
import pytest
import shapely
from matplotlib.colors import to_rgb
from PIL import Image
from shapely.geometry import LineString, Point

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import canvas  # noqa: E402
import markup  # noqa: E402
import marks  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

DRAWINGS = [synthetic.vanity, synthetic.kitchen_run, synthetic.island, synthetic.square_corners, synthetic.open_outline,
            synthetic.vanity_return, synthetic.bar_knee_wall, synthetic.island_offset, synthetic.island_skewed,
            synthetic.island_open_side, synthetic.no_area, synthetic.range_end, synthetic.sink_fit, synthetic.seam_top,
            synthetic.stepped_front, synthetic.cutout, synthetic.island_sink, synthetic.kitchen_splash, synthetic.range_pair,
            synthetic.wall_gap, synthetic.wedge_bar, synthetic.hearth, synthetic.surround, synthetic.dropped_line,
            synthetic.raised_bar, synthetic.bar_on_knee_wall, synthetic.l_bar, synthetic.gappy_kitchen, synthetic.open_sink,
            synthetic.outlet_splash, synthetic.sink_and_cooktop, synthetic.far_note, synthetic.long_line, synthetic.lines_join,
            synthetic.range_notch, synthetic.seating_front, synthetic.seam_splash, synthetic.window_splash, synthetic.far_wall, synthetic.seam_gap]
CROWDED = [synthetic.crowded_vanity, synthetic.crowded_l]
EVERY = CROWDED + DRAWINGS + [synthetic.narrow_bar, synthetic.standing_bar, synthetic.full_height, synthetic.two_groups, synthetic.rounded_l,
                              synthetic.range_splash, synthetic.peninsula, synthetic.peninsula_sink, synthetic.kitchen_tall, synthetic.three_levels,
                              synthetic.post_notch, synthetic.library_sink, synthetic.long_top]
MARKED = ("CRITICAL", "WARNING", "CHECK")


# ---------------------------------------------------------------------------- R6: appliance edge
def test_square_corner_at_a_yellow_appliance_edge_is_not_flagged(tmp_path):
    res = tc.run(synthetic.range_end(str(tmp_path)))
    assert not [f for f in res["findings"] if f.rule == "R6" and f.severity == "WARNING"]
    (c,) = [c for c in res["corners"] if c["verdict"] == "appliance edge"]
    assert c["stone"] == "outside" and set(c["colors"]) == {"green", "yellow"}
    (info,) = [f for f in res["findings"] if f.rule == "R6" and f.severity == "INFO"]
    assert info.title == "corners: 0 with a radius, 3 square at a wall, 1 at an appliance edge, 0 flagged"
    assert any(ln.startswith("Square at an appliance edge (yellow), no radius needed:") for ln in info.lines)


def test_square_corner_between_two_green_edges_is_still_flagged(tmp_path):
    res = tc.run(synthetic.square_corners(str(tmp_path)))
    assert "square outside corner, no radius" in [f.title for f in res["findings"] if f.rule == "R6" and f.severity == "WARNING"]
    assert not [c for c in res["corners"] if c["verdict"] == "appliance edge"]


# ---------------------------------------------------------------------------- anchors
@pytest.mark.parametrize("make", DRAWINGS)
def test_every_marked_finding_has_an_anchor(tmp_path, make):
    res = tc.run(make(str(tmp_path)))
    for f in res["findings"]:
        if f.severity in MARKED or f.piece not in ("job", "drawing"):
            assert f.at is not None, (f.rule, f.title)
            assert len(f.at) == 2 and all(isinstance(v, float) for v in f.at)
    data = tc.to_dict(res)
    assert all("at" in f for f in data["findings"])
    assert all(f["at"] is not None for f in data["findings"] if f["severity"] in MARKED)
    json.dumps(data)


def test_anchors_point_at_the_right_place(tmp_path):
    res = tc.run(synthetic.square_corners(str(tmp_path)))
    flagged = sorted(tuple(round(v, 3) for v in c["at"]) for c in res["corners"] if c["verdict"] == "flag")
    r6 = sorted(tuple(round(v, 3) for v in f.at) for f in res["findings"] if f.rule == "R6" and f.severity == "WARNING")
    assert r6 == flagged                                                   # R6: the corner itself
    res = tc.run(synthetic.bar_knee_wall(str(tmp_path)))
    (check,) = [f for f in res["findings"] if f.rule == "R5" and f.severity == "WARNING"]      # a WARNING since Task 60
    assert check.at == next(r["point"] for r in res["returns"] if r["black"])   # R5: where the wall ends
    res = tc.run(synthetic.no_area(str(tmp_path)))
    (r3,) = [f for f in res["findings"] if f.rule == "R3" and not f.title.startswith("cut-out setbacks")]
    assert r3.at == pytest.approx((30.0, 13.25))                           # R3: the middle of the sink cabinet box


# ---------------------------------------------------------------------------- the detail sheet, the command line
@pytest.mark.parametrize("make,kinds", [
    (synthetic.square_corners, ["corner"]),                 # R6 warning (the wall jog's corners are not flagged)
    (synthetic.bar_knee_wall, ["black"]),                   # a stretch drawn black
    (synthetic.vanity, []), (synthetic.island_offset, []), (synthetic.range_end, []), (synthetic.vanity_return, []),
    (synthetic.kitchen_run, []), (synthetic.no_area, []), (synthetic.sink_fit, []),
    (synthetic.hearth, []), (synthetic.surround, []),       # fireplace pieces: square corners are not judged (R8)
])
def test_detail_only_for_real_problems(tmp_path, make, kinds):
    assert [it["kind"] for it in markup.detail_items(tc.run(make(str(tmp_path))))] == kinds


def test_detail_sheet_renders_and_keeps_black_stretches_first(tmp_path):
    sq, bar = tc.run(synthetic.square_corners(str(tmp_path))), tc.run(synthetic.bar_knee_wall(str(tmp_path)))
    entries = [("square", sq, it) for it in markup.detail_items(sq)] * 8 + [("bar", bar, it) for it in markup.detail_items(bar)]
    assert len(entries) == 9
    out = tmp_path / "detail.png"
    markup.detail_sheet(entries, str(out))
    with Image.open(out) as img:
        assert img.size == (3900, 2250)


def test_the_command_line(tmp_path):
    dxfs = [synthetic.square_corners(str(tmp_path)), synthetic.vanity(str(tmp_path))]
    (tmp_path / "email.txt").write_text("lip 1 inch", encoding="utf-8")
    done = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "checker", "markup.py"), str(tmp_path / "out"),
                           "--email", str(tmp_path / "email.txt")] + dxfs, capture_output=True, text=True, check=True)
    result = json.loads(done.stdout)
    assert [os.path.basename(m["png"]) for m in result["markups"]] == ["markup-0.png", "markup-1.png"]
    assert result["detail"].endswith("detail.png") and result["panels"] == 1
    bad = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "checker", "markup.py"), str(tmp_path / "out2"),
                          str(tmp_path / "missing_Exploded View.dxf"), dxfs[1]], capture_output=True, text=True, check=True)
    result = json.loads(bad.stdout)
    assert result["markups"][0]["png"] is None and result["markups"][0]["error"]
    assert result["markups"][1]["png"] and result["detail"] is None and "email" not in result
    pics = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "checker", "markup.py"), str(tmp_path / "out3"),
                           "--email-pictures", synthetic.two_groups(str(tmp_path))], capture_output=True, text=True, check=True)
    email = json.loads(pics.stdout)["email"]                 # the pictures for the email, one per group of tops
    assert [os.path.basename(e["png"]) for e in email] == ["email-0-1.png", "email-0-2.png"]
    assert all(os.path.exists(e["png"]) and e["error"] is None for e in email)


def test_a_sink_that_does_not_fit_gets_a_close_up_with_the_free_space(tmp_path):
    res = tc.run(synthetic.sink_fit(str(tmp_path), box=30, cut=27.625, lip=1.125, shift=0.96875, angle=45))
    (item,) = markup.detail_items(res)
    assert item["kind"] == "sink" and item["fit"]["level"] == "WARNING"
    fr = item["fit"]["_frame"]
    assert round(fr["s1"] - fr["sR"], 3) == 0.906 and round(fr["s0"] - fr["sL"], 3) == 1.031      # 29/32" past, 1 1/32" free
    markup.markup_sheet(res, str(tmp_path / "m.png"))
    markup.detail_sheet([(None, res, item)], str(tmp_path / "d.png"))
    for name in ("m.png", "d.png"):
        with Image.open(tmp_path / name) as img:
            assert img.size == (3900, 2250)
    ok = tc.run(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1))                # fits with room: no close-up
    assert markup.detail_items(ok) == []


# ---------------------------------------------------------------------------- what every picture must be (Task 76)
@pytest.mark.parametrize("make", EVERY, ids=lambda f: f.__name__)
def test_every_picture_follows_the_rules(tmp_path, make):
    """The shop, 2026-12-23, to a picture full of arrows: "I see 2 lines are intersecting - I dont like it ... I need modern
    visually comfortable vision". The email's pictures with their close-ups, and the sheet: painted.problems() has the rules."""
    res = tc.run(make(str(tmp_path)), "Customer's sink, lip 1 inch.")
    out, seen = painted.email(res, tmp_path / "e", focus=markup.pick_focus([res])[0].get(0))
    sheet = painted.sheet(res, tmp_path)
    assert {p.name: painted.problems(res, p) for p in [*seen, sheet]} == {p.name: [] for p in [*seen, sheet]}
    groups = [p for e, p in zip(out, seen) if not e["closeup"] and not e.get("focus")]
    assert painted.row_problems(res, groups) == [] and painted.row_problems(res, [sheet]) == []
    assert all(len({x for _, x in pic.key_places}) == 2 for pic in [*groups, sheet] if len(pic.key) > 3)       # the key, in two columns
    for e in out:                                                        # landscape (the shop, 2026-12-10), and the size it says
        with Image.open(e["png"]) as img:
            assert img.size == tuple(e["size"]) and img.size[1] < img.size[0], (e["pieces"], img.size)


@pytest.mark.parametrize("make", EVERY, ids=lambda f: f.__name__)
def test_what_the_sheet_shows_inside_a_sink_is_on_the_email_too(tmp_path, make):
    """The shop (2026-12-11): "in email what i get some info is missing and in telegram it was more info". Every value the sheet
    has inside a sink or a cut-out (the cabinet's size, the free space, the reveal and lip, the setbacks, the cut-out's radius)
    is on the email picture or on the close-up after it."""
    res = tc.run(make(str(tmp_path)), "Customer's sink, lip 1 inch.")
    out = markup.email_pictures(res, str(tmp_path / "e"))
    on_sheet = {it.forms[0] for it in painted.sheet(res, tmp_path).tagged("inside")}
    on_email = {s for e in out for s in e["inner"]}
    assert on_sheet <= on_email, on_sheet - on_email
    for e in out:
        if e["closeup"]:
            assert e["closeup"].split()[0] in ("sink", "cooktop", "cut-out") and e["size"][1] < e["size"][0]


@pytest.fixture
def blank():
    """Empty axes, one drawing unit a point of paper, and what faults() finds on them."""
    fig = plt.figure(figsize=(6, 4), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 432)
    ax.set_ylim(0, 288)
    ax.axis("off")
    ax.found = lambda: [(what, one) for what, one, _ in canvas.faults(ax)]
    yield ax
    plt.close(fig)


def test_the_rules_find_a_text_on_a_line_on_a_text_and_past_the_edge(blank):
    """The check itself: a text keeps a third of its size clear (the shop, 2026-12-11: "No text touches another text or a line")."""
    blank.plot([0, 432], [100, 100], color="k", lw=1)
    t = blank.text(200, 100, "label", ha="center", va="center", fontsize=21, gid="t:1")
    assert blank.found() == [("on a line", "label")]
    blank.figure.canvas.draw()
    half = t.get_window_extent().height * 72 / 150 / 2                   # half its height, in points
    t.set_position((200, 100 + half + 5))                                # clear of the line, but by less than 7 pt
    assert blank.found() == [("on a line", "label")]
    y = 100 + half + 8.5
    t.set_position((200, y))
    assert blank.found() == []
    u = blank.text(200, y + 2 * half + 5, "label", ha="center", va="center", fontsize=21, gid="t:2")
    assert blank.found() == [("on a text", "label")]
    u.set_position((200, y + 2 * half + 8.5))
    assert blank.found() == []
    u.set_position((425, y + 2 * half + 8.5))
    assert blank.found() == [("past the edge", "label")]
    u.remove()
    blank.add_patch(canvas.Circle((200, y), 60, fc="none", ec="k"))      # a ring round it is a line as well, but not near it
    assert blank.found() == []
    blank.add_patch(canvas.Circle((200, y), 20, fc="none", ec="k"))
    assert ("on a line", "label") in blank.found()


def test_the_rules_find_lines_that_cross_and_pins_on_each_other(blank):
    def line(a, b, gid):
        blank.plot([a[0], b[0]], [a[1], b[1]], color="r", lw=2, gid=gid)
    line((50, 50), (150, 150), "m:one")
    line((150, 150), (250, 50), "m:two")                                 # they meet at their ends: fine
    line((300, 20), (300, 280), None)                                    # the drawing's own line
    assert blank.found() == []
    line((50, 100), (150, 100), "w:1")                                   # a text's thin line across the first one
    assert blank.found() == [("across a line", "mone")]
    line((280, 200), (320, 200), "m:three")                              # over the drawing's own line: fine
    assert blank.found() == [("across a line", "mone")]
    blank.add_patch(canvas.Patch([(20, 200), (80, 200), (80, 260), (20, 260)], closed=True, fc="white", gid="cut"))
    line((10, 230), (90, 230), "m:four")
    assert ("across a cut-out", "mfour") in blank.found()
    for n, x in enumerate((200, 215), 1):
        blank.add_patch(canvas.Circle((x, 240), 10, fc="r", gid=f"p:{n}"))
    assert ("on a pin", "pin 1") in blank.found()
    line((200, 270), (200, 200), "m:five")
    assert ("across a pin", "five") in blank.found()
    blank.owns = {"1": frozenset(["five"]), "2": frozenset(["five"])}    # a pin may stand on the line it is about
    assert ("across a pin", "five") not in blank.found()


def test_a_text_stands_right_at_its_place_and_leaves_out_what_has_no_room():
    """The canvas: the cheapest free spot; what stands there may move to another spot of its own; with none free it is left out and
    counted, never written over something."""
    cv = canvas.Canvas(72.0, (0, 6, 0, 4))
    cv.line([(0, 2), (6, 2)], "k", 1)
    on_line, above = canvas.Spot(3, 2), canvas.Spot(3, 3, cost=1.0)
    a = cv.text("one", [on_line, above], 20, "k", order=1)
    b = cv.text("two", [canvas.Spot(3, 3), canvas.Spot(1, 1, cost=2.0)], 20, "k", order=2)      # wants the place `one` took
    c = cv.text("three", [canvas.Spot(3, 2.05)], 20, "k", worth=canvas.HELPS, order=3)
    cv.settle()
    assert a.spot() is above and (b.spot().x, b.spot().y) == (1, 1)      # `one` has no other spot, `two` has
    assert cv.left == [c] and c.at is None
    pin = cv.pin("A1", canvas.SEV["WARNING"], [canvas.Spot(5, 2)], 16, 16.5)
    cv.settle()
    assert pin.spot().x == 5                                             # a pin stands on a line of the drawing


def test_a_text_sits_inside_no_piece_but_its_own():
    cv = canvas.Canvas(72.0, (0, 6, 0, 4))
    mine, other = shapely.box(0.2, 0.2, 2, 2), shapely.box(3, 0.2, 5.8, 3.8)
    cv.stones += [(mine, "mine"), (other, "other")]
    it = cv.text("label", [canvas.Spot(4.5, 2.0), canvas.Spot(1.1, 1.0, cost=1.0)], 12, "k", home="mine")
    cv.settle()
    assert (it.spot().x, it.spot().y) == (1.1, 1.0)


def test_a_size_never_breaks_over_two_lines():
    for width in range(30, 300, 15):
        lines = canvas.wrap('Right edge: 1 3/8" · max 1 1/8"', 16, "normal", width)
        assert sum('1\u00a03/8"' in ln for ln in lines) == sum('1\u00a01/8"' in ln for ln in lines) == 1, lines
    assert len(lines) == 1 and canvas.wrap("", 16, "normal", 90) == []


def test_a_name_the_font_cannot_write_falls_back_and_changes_no_global_font():
    """A job's name can hold any character; the CNC check's pictures keep matplotlib's own font."""
    assert canvas.font(20, "bold", "Kitchen").get_file().endswith("Inter-Bold.otf")
    assert canvas.font(20, "bold", "台所").get_file() is None
    assert "Inter" not in " ".join(plt.rcParams["font.family"]) and "Inter" not in " ".join(plt.rcParams["font.sans-serif"])


# ---------------------------------------------------------------------------- what is drawn, what it is called
def test_a_fireplace_markup_shows_the_flat_edge_and_nothing_about_cabinet_lines(tmp_path):
    hearth, surround = (painted.sheet(tc.run(make(str(tmp_path))), tmp_path) for make in (synthetic.hearth, synthetic.surround))
    assert hearth.texts == ['flat 1 1/2"'] * 2                           # one on each flat (yellow) stretch of the hearth
    assert sum(g.startswith("m:flat") for g in hearth.gids) == 2 and hearth.key == ["flat edge"]      # a tick where it turns into bevel
    assert surround.texts == [] and surround.key == []                   # a surround has neither, and no size
    counter = painted.sheet(tc.run(synthetic.vanity(str(tmp_path), cabinet_lines=False)), tmp_path)
    assert "no cabinet line" in counter.texts                            # a counter still gets it


def test_a_raised_bar_and_its_knee_wall_on_the_markup(tmp_path):
    res = tc.run(synthetic.raised_bar(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    assert {"raised bar", "knee wall"} <= set(pic.texts) and "no cabinet line" not in pic.texts      # what they are, with no size
    minx, maxx, miny, maxy = markup.extent(res)                          # the sheet frames the outline too, not only the pieces
    assert miny == pytest.approx(-16.0)


def test_no_piece_has_its_size_but_a_splash_its_height(tmp_path):
    """The shop, 2026-12-23: "we dont need to write all dimensions like length and width of each piece. I only need to see how tall are
    splashes ( incase it is betwee 2-6 inches). If it is taller then omit"."""
    for height, words in ((4, ['4" splash']), (1.875, ['1 7/8" splash']), (6.125, ['6 1/8" splash']), (6.25, []), (1.75, [])):
        pic = painted.sheet(tc.run(synthetic.kitchen_splash(str(tmp_path), h=height)), tmp_path)
        assert [t for t in pic.texts if "splash" in t] == words, height
        assert not [t for t in pic.texts if '60"' in t or '25 1/2"' in t]
    (it,) = painted.sheet(tc.run(synthetic.kitchen_splash(str(tmp_path), h=4)), tmp_path).tagged("splash")
    assert it.tag[1].poly.contains(painted.shape(it))                    # inside the splash itself
    assert "island" in painted.sheet(tc.run(synthetic.island(str(tmp_path))), tmp_path).texts


def test_a_cabinet_line_that_drops_is_labelled_where_it_drops(tmp_path):
    texts = painted.sheet(tc.run(synthetic.dropped_line(str(tmp_path))), tmp_path).texts
    assert 'drops to 7/16"' in texts and '1 1/2"' in texts and "no cabinet line" not in texts


def notes(pic):
    return [it for it in pic.items if painted.said(it).startswith("R ")]


def off_stone(pic, it, res):
    """Whether a radius note stands off every piece (in a cut-out is off the stone)."""
    stone = shapely.union_all([p.poly.difference(shapely.union_all([lp["poly"] for lp in p.inner_loops])) for p in res["pieces"]])
    return not painted.shape(it).intersects(stone.buffer(-0.01))


def test_a_radius_note_at_every_rounded_corner_and_none_at_a_square_one(tmp_path):
    """The shop (2026-12-10): "mark all radiues in every conrner where the it is not squared. SMall notes next to each
    corner". An L with a 1/4" outside corner, a 1/2" inside corner, and square corners at the walls."""
    res = tc.run(synthetic.rounded_l(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    ns = notes(pic)
    assert sorted(painted.said(it) for it in ns) == ['R 1/2"', 'R 1/4"']
    for it in ns:                                                        # each just off its corner, off the stone
        c = next(c for c in res["corners"] if not c["square"] and marks.radius_text(c["r"]) == painted.said(it))
        assert painted.shape(it).distance(Point(c["at"])) < 2.5 and off_stone(pic, it, res)
    square = [c["at"] for c in res["corners"] if c["square"]]
    assert len(square) == 4 and all(painted.shape(it).distance(Point(q)) > 5 for it in ns for q in square)


def test_a_cut_outs_radius_is_written_once_inside_its_opening(tmp_path):
    res = tc.run(synthetic.sink_fit(str(tmp_path), corner=1.75))
    pic = painted.sheet(res, tmp_path)
    (it,) = [it for it in notes(pic) if painted.said(it) == 'R 1 3/4"']
    assert res["pieces"][0].inner_loops[0]["poly"].contains(painted.shape(it))


def test_a_cut_outs_radius_never_stands_past_the_front_edge(tmp_path):
    """On a long top the sink is small and its pin fills it: its radius then stands on the stone. Under the front edge it would read as the
    front edge's."""
    res = tc.run(synthetic.long_top(str(tmp_path)))
    for pic in (painted.sheet(res, tmp_path), painted.email(res, tmp_path)[1][0]):
        for it in (it for it in notes(pic) if painted.said(it) == 'R 1"'):
            assert res["pieces"][0].poly.contains(painted.shape(it))
        assert 'R 1"' in pic.texts and painted.stray_radii(pic) == []


def test_a_radius_with_no_room_off_the_stone_stands_on_it_right_at_its_corner(tmp_path):
    """A notch round a post, too small for a word: its radius is written on the stone beside it, with no line to it."""
    res = tc.run(synthetic.post_notch(str(tmp_path)))
    _, (pic,) = painted.email(res, tmp_path)
    (it,) = [it for it in notes(pic) if painted.said(it) == 'R 3/4"']
    assert it.spot().wire is None and not off_stone(pic, it, res) and painted.problems(res, pic) == []
    assert min(painted.shape(it).distance(Point(c["at"])) for c in res["corners"] if c["r"] == 0.75) < 2.5


def test_a_sink_of_the_shops_library_is_an_opening_like_any_other(tmp_path):
    """Its cut-out comes on a layer of its own, with the sink's rim and centre lines: white, with none of these lines in it, and its
    radius inside."""
    res = tc.run(synthetic.library_sink(str(tmp_path)))
    assert [r["sink"]["source"] for r in res["survey"]] == ["library"]
    _, (pic,) = painted.email(res, tmp_path)
    (hole,) = pic.drawings[0][1].cuts
    drawn = [LineString(ln.get_xydata()) for ln in pic.lines]
    assert not any(ln.intersects(hole.buffer(-0.2)) for ln in drawn) and any(ln.within(hole.buffer(1.8).difference(hole.buffer(0.5))) for ln in drawn)
    assert hole.contains(painted.shape(pic.text('R 1"'))) and painted.problems(res, pic) == []


def test_the_name_of_a_standing_strip_is_upright_in_it(tmp_path):
    """Between two windows is no room for "middle" lying down."""
    _, (pic, *_) = painted.email(tc.run(synthetic.window_splash(str(tmp_path))), tmp_path)
    it = pic.text("middle")
    assert it.spot().rot == 90 and shapely.box(45, 5, 55, 45).contains(painted.shape(it))


def test_a_square_corner_that_needs_a_radius_has_a_ring_with_its_pin_and_no_radius_note(tmp_path):
    res = tc.run(synthetic.square_corners(str(tmp_path)))
    flagged = [c["at"] for c in res["corners"] if c["verdict"] == "flag"]
    pic = painted.sheet(res, tmp_path)
    rings = [q for q in pic.patches if (q.get_gid() or "").startswith("m:ring")]
    assert flagged and sorted(q.center for q in rings) == sorted(flagged)
    assert all(q.get_edgecolor()[:3] == to_rgb(canvas.SEV["CRITICAL"]) for q in rings) and "no radius" in pic.key
    r6 = [i for i, f in markup.numbered(res) if f.rule == "R6" and f.severity == "WARNING"]
    for i in r6:                                                         # the number touches the ring, off the stone where it can
        disc = painted.shape(pic.pins[res["labels"][i]])
        assert min(disc.distance(Point(q.center).buffer(q.radius).exterior) for q in rings) < 0.05
    assert not [it for it in notes(pic) if min(painted.shape(it).distance(Point(q)) for q in flagged) < 1]


def test_fireplace_pieces_get_radius_notes_and_an_arch_gets_one(tmp_path):
    res = tc.run(synthetic.hearth(str(tmp_path), corner=2.0))
    assert [painted.said(it) for it in notes(painted.sheet(res, tmp_path))] == ['R 2"']
    res = tc.run(synthetic.surround(str(tmp_path), arch=30.0))           # a curve bigger than a corner: one note
    pic = painted.sheet(res, tmp_path)
    (it,) = notes(pic)
    assert painted.said(it) == 'R 30"' and off_stone(pic, it, res)
    assert it.spot().y > 53.4 and abs(it.spot().x - 25.0) < 3            # just above the arch's peak


def test_an_overhang_is_a_short_line_to_the_cabinet_line_and_a_green_pill_outside_the_edge(tmp_path):
    """The shop (2026-12-10), on a vanity: "agent did not reflect the overhang"; the number sat on the cabinet line. (2026-12-23:
    soft pills, no frames, outside their edge first.)"""
    res = tc.run(synthetic.vanity(str(tmp_path)))                        # 1 1/2" on the front, 3/4" on the right end
    pic = painted.sheet(res, tmp_path)
    front, side = pic.text('1 1/2"'), pic.text('3/4"')
    a, b = front.spot().wire
    assert a[1] == pytest.approx(0) and 0 < a[0] < 47.75 and b == pytest.approx((a[0], 1.5))      # from the front edge (y = 0)
    assert painted.shape(front).bounds[3] < 0 and painted.shape(side).bounds[0] > 48               # outside the stone
    assert all(it.color == canvas.OK and it.pill == canvas.PILL[canvas.OK] and it.ring is None for it in (front, side))


def test_an_overhang_off_its_standard_is_amber(tmp_path):
    """The shop, 2026-12-10: "It can be just highligted in yellow. Normal ovehang greenish"."""
    off = painted.sheet(tc.run(synthetic.vanity(str(tmp_path), front=0.75, side=1.0)), tmp_path)
    assert off.text('3/4"').color == canvas.OFF and off.text('1"').color == canvas.OK
    assert "overhang off" in off.key and "overhang" in off.key
    assert '3/4" · standard' in off.notes                                # the number of its note
    bar = painted.sheet(tc.run(synthetic.vanity(str(tmp_path), front=0.75, name="demo - bar")), tmp_path)      # a bar is not judged: green
    assert bar.tagged("overhang") and {it.color for it in bar.tagged("overhang")} == {canvas.OK}
    none = painted.sheet(tc.run(synthetic.vanity(str(tmp_path), cabinet_lines=False, name="demo - wet bar")), tmp_path)
    assert "no cabinet line" not in none.texts


def test_an_exposed_end_up_to_1_1_8_is_fine_and_outlined(tmp_path):
    """The shop, 2026-12-23: "for the exposed end on the side overhang can be 1 but also 1 1/8 is fine - I would outline it"."""
    def end(side):
        res = tc.run(synthetic.vanity(str(tmp_path), side=side))
        pic = painted.sheet(res, tmp_path)
        (it,) = [it for it in pic.tagged("overhang") if it.tag[1].name == "right end"]
        return painted.said(it), it.color, bool(it.ring), "Exposed end" in pic.notes
    assert end(1.0) == ('1"', canvas.OK, False, False)
    assert end(1.0625) == ('1 1/16"', canvas.OK, True, False) and end(1.125) == ('1 1/8"', canvas.OK, True, False)
    assert end(1.15) == ('1 1/8"', canvas.OK, True, False)               # as it is written: "1 1/8" · max 1 1/8"" can never come
    assert end(1.1875) == ('1 3/16"', canvas.OFF, False, True)


def test_an_outlined_end_has_the_same_one_number_in_the_list(tmp_path):
    """Its cabinet line runs from 1" to 1 1/4" in from the edge: 1 1/8" counts and is written, in the pill and in the ✓ row."""
    res = tc.run(synthetic.kitchen_run(str(tmp_path), tilt=0.25))
    (r,) = [r for r in res["rows"] if r["role"] == "side"]
    assert (round(r["cab"][1], 2), round(r["cab"][2], 2)) == (1.0, 1.25) and tc.side_outlined(r)
    pic = painted.sheet(res, tmp_path)
    assert dict(row="Exposed end", value='1 1/8"') in tc.checklist(res) and '1 1/8"' in pic.texts and painted.row_problems(res, [pic]) == []


def test_a_customers_sink_shows_the_reveal_and_the_lip_used(tmp_path):
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=27, lip=None)
    assert '1/8" reveal · 1" lip' in painted.sheet(tc.run(path, "Customer's sink, lip 1 inch."), tmp_path).texts
    assert '1/8" reveal · lip not given' in painted.sheet(tc.run(path), tmp_path).texts
    shop = painted.sheet(tc.run(synthetic.no_area(str(tmp_path))), tmp_path)      # the shop's own sink: nothing
    assert not [t for t in shop.texts if "reveal" in t]


@pytest.mark.parametrize("make", [synthetic.sink_fit, synthetic.cutout, synthetic.crowded_l, synthetic.crowded_vanity, synthetic.sink_and_cooktop,
                                  synthetic.island_sink, synthetic.outlet_splash, synthetic.window_splash, synthetic.range_splash], ids=lambda f: f.__name__)
def test_a_cut_out_not_to_be_cut_has_its_cross_and_words_and_nothing_else(tmp_path, make):
    """Task 46, in the look of Task 76: a red cross and "do not cut (the templater)", in the cut-out or right at it, on the sheet and on the email's
    picture. In it stands nothing else but its finding's pin; the cross gives way to both."""
    res = tc.run(make(str(tmp_path)))
    cuts = tc.cutout_list(res)
    for c in cuts[:1] + cuts[1:][-1:]:
        res["do_not_cut"], crossed = [c["id"]], 0
        for pic in [*painted.email(res, tmp_path / "e")[1], painted.sheet(res, tmp_path, "s")]:
            assert painted.problems(res, pic) == []
            words, cross = [it for it in pic.items if "do not cut" in painted.said(it)], [g for g in pic.gids if g == "m:cross0"]
            assert len(words) == bool(cross), pic.name
            for poly in pic.drawings[0][1].plan.crossed:
                inside = [it for it in pic.items if painted.shape(it).intersects(poly.buffer(-0.05))]
                assert all(it.tag and it.tag[0] == "pin" or it in words for it in inside), [painted.said(it) for it in inside]
            crossed += bool(cross)
        assert crossed >= 2, c["name"]
    assert cuts


def test_a_sinks_close_up_has_the_free_space_as_a_number_over_its_arrow(tmp_path):
    """Task 76: the cabinet's size in one blue line, no arrows for its width and depth; each free space on its own arrow."""
    res = tc.run(synthetic.sink_fit(str(tmp_path), box=30, cut=27.625, lip=1.125, shift=0.96875, angle=45))
    pic = painted.sheet(res, tmp_path)
    fr = next(r["fit"]["_frame"] for r in res["survey"] if r.get("fit"))
    assert pic.text(next(t for t in pic.texts if t.startswith("sink cabinet"))).color == canvas.SINK
    free = {painted.said(it) for it in pic.tagged("inside") if it.spot().how != "lead" and painted.said(it).endswith('"')}
    assert {tc.inch(fr["s0"] - fr["sL"], 32), tc.inch(fr["s1"] - fr["sR"], 32)} <= free or '1 1/32"' in " ".join(free)
    assert "free space" in pic.key and "sink cabinet" in pic.key


# ---------------------------------------------------------------------------- the installation gap (R4, Task 76)
def at_wall(pic, name):
    """What is written at a wall, its colour and whether it is dashed."""
    (g, number, dashed), = [w for w in painted.walls(pic) if w[0]["side"].name == name]
    it = next((it for it in pic.tagged("gap") if it.tag[1] is g["side"]), None)
    return number, it and it.color, dashed


@pytest.mark.parametrize("gap,number,fine", [(1 / 16, '1/16"', True), (0.08, '3/32"', True), (0.1, '3/32"', True), (1 / 8, '1/8"', True),
                                             (0.15, '5/32" !', False), (3 / 16, '3/16" !', False), (0.02, "none !", False)])
def test_every_wall_has_its_installation_gap_right_at_it(tmp_path, gap, number, fine):
    """The shop, 2026-12-23: "gaps must indicated by agent". One number everywhere, to the nearest 1/32": grey when it is one of 1/16" to
    1/8", else orange with "!" and a finding's number on that edge."""
    res = tc.run(synthetic.vanity(str(tmp_path), gap=gap))
    out, (pic, *_) = painted.email(res, tmp_path / "e")
    for wall in ("back", "left end"):
        assert at_wall(pic, wall) == (number, canvas.GREY if fine else canvas.SEV["WARNING"], False)
        g = next(g for g in res["gaps"] if g["side"].name == wall)
        it = next(it for it in pic.tagged("gap") if it.tag[1] is g["side"])
        assert painted.shape(it).distance(g["side"].line) * pic.drawings[0][1].ppu < 15       # right at its own wall
    found = [res["labels"][i] for i, f in markup.numbered(res) if f.rule == "R4" and f.severity != "INFO"]
    assert sorted(pic.pins) == sorted(found) and len(found) == (0 if fine else 2)
    said = number.removesuffix(" !")
    assert ("Installation gap" in pic.notes) is not fine and (fine or f"Back: {said}" in pic.notes)
    assert "installation gap" in pic.key and "no black line" not in pic.key


def test_a_wall_with_only_a_red_line_is_dashed_with_its_own_number_and_note(tmp_path):
    """The shop, 2026-12-23: "should be a separate note about installation gap for right wall"."""
    res = tc.run(synthetic.vanity(str(tmp_path)))
    out, (pic,) = painted.email(res, tmp_path / "e")
    walls = {f.at: res["labels"][i] for i, f in markup.numbered(res) if (f.email or {}).get("asks") == "gap"}
    assert len(walls) == 2 and {f.severity for f in res["findings"] if f.at in walls} == {"WARNING"}
    for g in res["gaps"]:
        sd = g["side"]
        dash = pic.drawings[0][1].plan.dashes[id(sd)]
        assert not res["pieces"][0].poly.intersects(dash) and dash.length > 0.5 * sd.length      # where that line would be, outside the red one
        pin = painted.shape(pic.pins[walls[sd.middle]])
        assert pin.intersects(dash) and pin.intersects(sd.line)                                  # its number on them
        words = next(it for it in pic.tagged("ask") if it.tag[1] is sd)
        assert painted.said(words) == "installation gap ?" and painted.shape(words).distance(pin) * pic.drawings[0][1].ppu < 12      # beside its number
        assert f'Installation gap {sd.name.capitalize()}: no black line. Added: 1/16", 1/8" or none?' in pic.notes
    assert len({it.get_color() for it in pic.lines if (it.get_gid() or "").startswith("m:dash")}) == 1
    assert "no black line" in pic.key and "installation gap" not in pic.key


def test_from_five_walls_on_one_picture_the_card_has_one_note(tmp_path):
    res = tc.run(synthetic.two_groups(str(tmp_path)))
    sheet = painted.sheet(res, tmp_path)
    assert sheet.notes.count("Installation gap") == 1 and 'No black line on 6 walls. Added: 1/16", 1/8" or none?' in sheet.notes
    assert len(sheet.card_pins) == len(sheet.pins) == 6                  # with all their numbers
    _, (two, four) = painted.email(res, tmp_path / "e")
    assert [p.notes.count("no black line. Added:") for p in (two, four)] == [2, 4]      # up to four: a note each


def test_a_wall_with_only_a_red_line_has_no_close_up(tmp_path):
    """A zoom shows a plain red line: nothing to see (Task 76). A size that is wrong has one."""
    none, wrong = tc.run(synthetic.vanity(str(tmp_path))), tc.run(synthetic.vanity(str(tmp_path), gap=3 / 16))
    assert markup.pick_focus([none]) == ({}, 0)
    chosen, more = markup.pick_focus([wrong])
    assert len(chosen[0]) == 2 and more == 0


def test_each_side_of_a_seam_has_its_own_number(tmp_path):
    """Task 71 checks the pieces a seam makes on their own; Task 76: where one of them is wrong, the picture has each piece's number, not the
    whole edge's: no number beside a note that says another one."""
    res = tc.run(synthetic.seam_gap(str(tmp_path), overhangs=(1.5, 0.75)))
    _, (pic,) = painted.email(res, tmp_path / "e")
    cut = 60.0                                                           # the seam's x
    back = {painted.said(it): it.spot().x for it in pic.tagged("gap") if abs(it.tag[1].normal[1]) > 0.9}
    assert set(back) == {'1/16"', '3/16" !'} and back['1/16"'] < cut < back['3/16" !']
    front = {painted.said(it): (it.spot().x, it.color) for it in pic.tagged("overhang")}
    assert front['1 1/2"'][0] < cut < front['3/4"'][0] and front['3/4"'][1] == canvas.OFF and front['1 1/2"'][1] == canvas.OK
    whole = painted.sheet(tc.run(synthetic.seam_gap(str(tmp_path), right=1 / 16)), tmp_path)
    assert len([it for it in whole.tagged("gap") if abs(it.tag[1].normal[1]) > 0.9]) == 1      # both sides fine: one number


# ---------------------------------------------------------------------------- the pins, the names, the card
@pytest.mark.parametrize("make", [synthetic.two_groups, synthetic.crowded_l, synthetic.standing_bar, synthetic.cutout,
                                  synthetic.raised_bar, synthetic.island], ids=lambda f: f.__name__)
def test_every_number_on_a_picture_is_in_its_card_and_only_those(tmp_path, make):
    """The shop (2026-12-10): "I think we need to see all notes as well on the right in the email". Each number on the picture once, in its
    level's colour, with the checklist's words for its row; none from the other pictures; from 1 with no hole (Task 76)."""
    res = tc.run(make(str(tmp_path)))
    out, seen = painted.email(res, tmp_path / "e")
    level = {res["labels"][i]: f.severity for i, f in markup.numbered(res) if i in res["labels"]}
    placed = [i for i, f in markup.numbered(res) if f.severity in MARKED and f.at is not None]
    assert sorted(i for e in out if not e["closeup"] for i in e["findings"]) == placed      # each finding on one picture, once
    rows = markup.email_rows.drawing_rows(tc.to_dict(res), 1, {})
    for e, p in zip(out, seen):
        assert sorted(p.pins) == sorted(res["labels"][i] for i in e["findings"]) == sorted(e["labels"])
        assert all(s[0] == e["letter"] and it.pill == canvas.SEV[level[s]] for s, it in p.pins.items())
        if not e["closeup"]:
            assert sorted(p.pins, key=markup.label_key) == [f"{e['letter']}{n}" for n in range(1, len(p.pins) + 1)]
        for r in rows:
            if set(r.get("ids", ())) & set(e["findings"]):
                assert r["row"] in p.notes and r["note"].replace("**", "").split()[-1] in p.notes
        if not e["findings"]:
            assert "Nothing to fix here" in p.notes


def test_a_pin_has_no_line_and_no_text_is_smaller_than_can_be_read(tmp_path):
    """A PNG 1800 px wide: the drawing on the left, its card on the right. Gmail on a computer shows it 1000 px wide: every text 15 pt or more
    on the drawing (17 px there), 13 pt or more in the card."""
    for make in (synthetic.crowded_vanity, synthetic.crowded_l, synthetic.two_groups, synthetic.sink_fit, synthetic.hearth):
        out, seen = painted.email(tc.run(make(str(tmp_path)), "Customer's sink, lip 1 inch."), tmp_path / make.__name__)
        for e, p in zip(out, seen):
            assert p.size[0] == markup.EMAIL_W_PX and p.items and min(it.fs for it in p.items) >= 15
            assert all(it.spot().wire is None for it in p.pins.values())
            sizes = {words: fs for words, _, fs in p.head}
            title = next(words for words in sizes if words.startswith(f"{e['letter']} · "))      # letter and area on top (Task 76)
            assert min(sizes.values()) >= 13 and sizes[title] == max(sizes.values())


def boxes(*xs):
    return [tuple(map(float, x)) for x in xs]


@pytest.mark.parametrize("where,said", [
    (boxes((0, 0, 60, 25)), [""]),
    (boxes((0, 0, 60, 25), (90, 0, 150, 25)), ["left", "right"]),
    (boxes((90, 0, 150, 25), (0, 0, 60, 25), (200, 0, 260, 25)), ["middle", "left", "right"]),
    (boxes((0, 0, 60, 25), (0, 40, 60, 65)), ["lower", "upper"]),
    (boxes((0, 0, 60, 25), (90, 0, 150, 25), (0, 40, 60, 65), (90, 40, 150, 65)), ["lower left", "lower right", "upper left", "upper right"]),
    (boxes((0, 0, 9, 9), (10, 0, 19, 9), (20, 0, 29, 9), (30, 0, 39, 9)), ["first", "second", "third", "fourth"]),
])
def test_a_piece_is_named_by_its_place(where, said):
    """Task 76: no size in the words; the pieces of one kind on one picture are told apart by where they lie."""
    assert markup.places(where) == said


def test_the_names_of_a_drawings_pieces(tmp_path):
    res = tc.run(synthetic.two_groups(str(tmp_path)))
    markup.email_pictures(res, str(tmp_path / "e"))
    names = dict(zip([p.label for p in res["pieces"]], res["names"]))
    assert names['60" top'] == "top A" and names['60" x 4" splash'] == "splash A"
    assert {n for p, n in zip(res["pieces"], res["names"]) if p.label == '40" top'} == {"left top B", "right top B"}
    assert len(set(res["names"])) == len(res["names"])                   # no name twice in one email
    with_no_pictures = tc.run(synthetic.two_groups(str(tmp_path)))
    markup.markup_sheet(with_no_pictures, str(tmp_path / "m.png"))
    assert with_no_pictures["names"] == res["names"] and with_no_pictures["labels"] == res["labels"]


def test_notes_that_do_not_fit_end_with_and_n_more(tmp_path):
    """A made-up group with many findings: the card's type comes down to 13 pt, then the last notes give way to
    "... and N more in the list above". The picture stays landscape and its key stays."""
    res = tc.run(synthetic.vanity(str(tmp_path)))
    g = markup.groups(res)[0]
    many = [([(f"A{i}", canvas.SEV["WARNING"])], "Wall", f'Back: a 1/4" bump in 6", not straight by 3/8" ({i})') for i in range(1, 25)]
    with painted.watching() as seen:
        size = markup.email_picture(res, g, [], str(tmp_path / "m.png"), letter_="A", notes=[many])["size"]
    (pic,) = seen
    kept = [label for label, _ in pic.card_pins]
    assert 0 < len(kept) < 24 and f"… and {24 - len(kept)} more in the list above" in pic.notes
    assert pic.key and min(fs for _, _, fs in pic.head) >= 13 and size[1] < size[0]


def test_the_key_lists_only_what_is_drawn_on_the_picture(tmp_path):
    """The key of each picture, in short words: what is drawn on that picture, not what the sheet might show."""
    _, (top, pair) = painted.email(tc.run(synthetic.two_groups(str(tmp_path))), tmp_path / "g")
    assert "range opening" in pair.key and "range opening" not in top.key      # in the second only
    assert all("no radius" not in p.key and "polish" not in p.key for p in (top, pair))
    _, (vanity,) = painted.email(tc.run(synthetic.crowded_vanity(str(tmp_path))), tmp_path / "v")
    assert {"installation gap", "R = radius", "setback", "wall line"} <= set(vanity.key) and "no black line" not in vanity.key
    _, (island,) = painted.email(tc.run(synthetic.island(str(tmp_path))), tmp_path / "i")
    assert island.key == ["R = radius", "overhang"] and "Nothing to fix here" in island.notes
    _, (splash, *_) = painted.email(tc.run(synthetic.range_splash(str(tmp_path))), tmp_path / "s")
    assert len(set(splash.key)) == len(splash.key)                       # two marks never have the same words


# ---------------------------------------------------------------------------- one picture per group, landscape
def test_one_email_picture_per_group_of_tops(tmp_path):
    """A top with its splashes and what is drawn beside it; tops that face each other across a range stay together."""
    out, (top, pair) = painted.email(tc.run(synthetic.two_groups(str(tmp_path))), tmp_path / "e")
    assert [e["pieces"] for e in out] == [['60" top'], ['40" top', '40" top']]          # in reading order
    assert '4" splash' in top.texts and '4" splash' not in pair.texts                    # a splash goes with its top
    assert '30" range' in pair.texts and not any("range" in t for t in top.texts)
    out, (bar,) = painted.email(tc.run(synthetic.raised_bar(str(tmp_path))), tmp_path / "b")
    assert len(out) == 1 and "knee wall" in bar.texts                                    # the knee wall with its bar
    out, _ = painted.email(tc.run(synthetic.open_outline(str(tmp_path))), tmp_path / "o")
    assert len(out) == 1 and out[0]["findings"]                                          # no closed piece: all of it, once


def test_a_crowded_sheet_still_shows_every_value(tmp_path):
    """The small vanity with its sink, setbacks, both installation gaps and every radius: nothing is left out to keep the lines clear."""
    res = tc.run(synthetic.crowded_vanity(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    assert pic.left == [] and [number for _, number, _ in painted.walls(pic)] == ['1/16"'] * 2 and len(notes(pic)) >= 2
    for v in (res["setbacks"][0]["front"], res["setbacks"][0]["back"]):
        assert tc.setback_short(v) in pic.texts
    assert any(t.startswith("sink cabinet") for t in pic.texts) and '4" splash' in pic.texts


def test_a_crowded_sink_gets_a_close_up_after_its_group(tmp_path):
    """The crowded L cannot hold its sink's values: its picture is drawn without them and a close-up of the sink follows it, with its own
    card; the email's caption says so."""
    res = tc.run(synthetic.crowded_l(str(tmp_path)), "Customer's sink, lip 1 inch.")
    out, seen = painted.email(res, tmp_path / "e")
    kinds = [e["closeup"] for e in out]
    assert kinds[0] is False and all(k and "close-up" in k for k in kinds[1:]) and len(kinds) > 1 and {e["group"] for e in out} == {1}
    main, *close = seen
    assert not main.tagged("inside") and any(p.tagged("inside") for p in close)
    assert all(e["letter"] == "A" for e in out)                          # a close-up takes its picture's letter
    assert all("Close-up of the" in p.notes for p in close)
    sys.path.insert(0, ROOT)
    from service import email_note
    assert email_note.caption("Kitchen", 1, 1, dict(out[1], labels=[])) == f"A · Kitchen · {out[1]['closeup']}"
    assert email_note.caption("Kitchen", 1, 3, dict(out[1], labels=["A3"])) == f"A · Kitchen 1/3 · {out[1]['closeup']} · A3"


@pytest.mark.parametrize("wall,deg", [("right", 90), ("left", -90)])
def test_a_tall_group_is_turned_with_its_wall_at_the_top(tmp_path, wall, deg):
    """The shop (2026-12-10): "do in landscape mode so it does seem so long down below". A 12" x 60" top drawn standing up is turned a
    quarter turn before it is drawn: the way that puts its wall at the top. Every text stays upright."""
    res = tc.run(synthetic.standing_bar(str(tmp_path), wall=wall))
    before = [p.poly.wkt for p in res["pieces"]] + [f.at for f in res["findings"]]
    (e,), (pic,) = painted.email(res, tmp_path / "e")
    assert e["turned"] == deg and e["size"][0] > 1.8 * e["size"][1]
    assert pic.texts and all(it.spot().rot % 360 in (0, 90) for it in pic.items) and pic.faults == []
    assert all(it.spot().rot == 0 for it in pic.items if it.pill)                       # a number in a pill is level
    assert [p.poly.wkt for p in res["pieces"]] + [f.at for f in res["findings"]] == before    # the check's result is not touched
    wall_side = next(sd for sd in res["pieces"][0].sides if sd.color == "red")
    assert markup.turn(wall_side.normal, deg)[1] > 0.99                                  # turned that way, the wall faces up


def test_a_turned_picture_keeps_its_words_and_numbers(tmp_path, monkeypatch):
    """The 12" x 60" bar standing up with its knee wall beside it: turned, the same words and numbers as drawn as it stands."""
    res = tc.run(synthetic.narrow_bar(str(tmp_path)))
    (e,), (turned,) = painted.email(res, tmp_path / "t")
    monkeypatch.setattr(markup, "TURN_MIN", 1e9)
    (u,), (upright,) = painted.email(res, tmp_path / "u")
    assert e["turned"] and not u["turned"] and sorted(turned.pins) == sorted(upright.pins) and turned.notes == upright.notes
    needed = {"raised bar", "knee wall"}
    assert needed <= set(turned.texts) and needed <= set(upright.texts)


def test_a_nearly_square_group_stays_as_drawn(tmp_path):
    """An L-shaped kitchen a little taller than wide is not turned: on its side it would be no shorter."""
    g = dict(extent=(0.0, 100.0, 0.0, 120.0), pieces=[])
    assert markup.quarter_turn(g) == 0 and markup.quarter_turn(dict(g, extent=(0.0, 100.0, 0.0, 126.0))) == 90


# ---------------------------------------------------------------------------- single marks
def test_a_seam_is_drawn_dashed_with_its_word_and_the_key_names_it(tmp_path):
    """Task 71: a seam is no edge: a dashed red line, "seam" beside it where there is room, the key says it; the pieces it makes stay on
    one picture."""
    res = tc.run(synthetic.seam_splash(str(tmp_path)))
    assert len(markup.groups(res)) == 1                                  # three pieces, one splash, one picture
    pic = painted.sheet(res, tmp_path)
    dashed = {round(float(x), 2) for ln in pic.lines if ln.get_color() == canvas.EDGE["red"] and ln.is_dashed() for x in ln.get_xdata()}
    assert dashed == {12.0, 92.0} and "seam" in pic.key                  # the two seams, at x 12 and x 92
    assert "seam" in painted.sheet(tc.run(synthetic.seam_top(str(tmp_path))), tmp_path).texts
    assert "seam" not in painted.sheet(tc.run(synthetic.full_height(str(tmp_path))), tmp_path).key


def test_the_dishwasher_is_labelled_dw_not_a_drop(tmp_path):
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, 72.0), (0.4375, 47.0, 71.0)), sink=(16.0, 46.0)))
    _, (pic, *_) = painted.email(res, tmp_path / "e")
    for p in (pic, painted.sheet(res, tmp_path)):
        assert "DW" in p.texts and "DW = dishwasher" in p.key and not any(t.startswith("drops to") for t in p.texts)


def test_the_tall_splash_to_come_is_labelled_light_grey(tmp_path):
    res = tc.run(synthetic.kitchen_tall(str(tmp_path)))
    _, (pic,) = painted.email(res, tmp_path / "e")
    for p in (pic, painted.sheet(res, tmp_path)):
        assert p.text("tall splash to come").color == canvas.LOOSE and "splash to come" in p.key and "not a piece" not in p.key


def test_seating_is_green_on_its_own_arrow(tmp_path):
    """Task 23: an overhang over 7" on any top is seating; Task 76: its number stands on its own arrow."""
    for make, words, depth in ((synthetic.peninsula, '12" seating', 12.0), (synthetic.seating_front, '14" seating', 14.0)):
        pic = painted.sheet(tc.run(make(str(tmp_path))), tmp_path)
        it = pic.text(words)
        a, b = it.spot().wire
        assert it.color == canvas.OK and it.spot().how == "arrow" and math.dist(a, b) == pytest.approx(depth, abs=0.01)
        assert painted.shape(it).buffer(0.01).intersects(shapely.LineString([a, b]).buffer(3))


def test_an_islands_sides_are_written_like_every_other_overhang(tmp_path):
    """Task 76: no names of its sides beside them ("top 1 1/2""), no frame."""
    pic = painted.sheet(tc.run(synthetic.island(str(tmp_path))), tmp_path)
    assert pic.texts.count('1 1/2"') == 4 and {pic.texts.count(t) for t in ("top", "bottom", "left", "right")} == {0}


def test_a_range_opening_with_one_size_is_one_arrow(tmp_path):
    def arrows(pic):
        return sum(g.startswith("m:range") for g in pic.gids)
    pic = painted.sheet(tc.run(synthetic.range_pair(str(tmp_path))), tmp_path)
    assert [t for t in pic.texts if "range" in t] == ['30" range'] and arrows(pic) == 1
    notch = painted.sheet(tc.run(synthetic.range_notch(str(tmp_path))), tmp_path)      # Task 23: a notch like an opening between two tops
    assert [t for t in notch.texts if "range" in t] == ['30" range'] and arrows(notch) == 1


def test_a_surround_has_no_flat_or_bevel_ticks(tmp_path):
    _, (pic,) = painted.email(tc.run(synthetic.surround(str(tmp_path))), tmp_path / "e")
    assert not any(t.startswith("flat ") for t in pic.texts) and "flat edge" not in pic.key


def test_a_line_past_the_tops_is_drawn_whole_and_a_line_into_another_group_joins_them(tmp_path):
    """The shop (2026-12-11): "Photo is cropped and unreadable. It should never be cropped"."""
    res = tc.run(synthetic.long_line(str(tmp_path)))
    x0, x1, y0, y1 = markup.extent(res)
    assert x1 == pytest.approx(101.0) and y1 == pytest.approx(30.0)            # the sheet frames the line, not only the top
    (e,) = markup.email_pictures(res, str(tmp_path / "a"))
    assert e["cut"] == 0
    res = tc.run(synthetic.lines_join(str(tmp_path)))
    assert len(markup.groups(res, pairs=False)) == 1                            # the line runs into the second top: one picture
    (e,) = markup.email_pictures(res, str(tmp_path / "b"))
    assert e["pieces"] == ['60" top', '60" top'] and e["cut"] == 0


def test_a_gap_in_the_outline_is_drawn_dashed_with_its_size(tmp_path):
    res = tc.run(synthetic.gappy_kitchen(str(tmp_path)))
    _, seen = painted.email(res, tmp_path / "e")
    for on in (painted.sheet(res, tmp_path).texts, [t for p in seen for t in p.texts]):
        assert any(t.startswith('open 1 1/2"') and t.endswith("polished?") for t in on) and 'open 5/32"' in on      # the end of an overhang asks (Task 27)
    assert any("outline open" in p.key for p in seen)


def test_the_number_of_an_outline_too_wide_to_close_stands_between_its_ends(tmp_path):
    res = tc.run(synthetic.open_outline(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    (a, b), = [o["ends"] for o in res["data"]["opens"]]
    (pin,) = pic.pins.values()
    assert painted.shape(pin).intersects(shapely.LineString([a, b])) and 'open 3"' in pic.texts


def test_outlets_are_labelled_small_and_get_no_close_up(tmp_path):
    res = tc.run(synthetic.outlet_splash(str(tmp_path)))
    out, seen = painted.email(res, tmp_path / "e")
    assert not [e for e in out if e["closeup"]]
    for p in (*seen, painted.sheet(res, tmp_path)):
        assert p.texts.count("outlet") == 3 and p.text("1\"").fs > next(it.fs for it in p.items if painted.said(it) == "outlet")
        assert not any("drop-in" in t for t in p.texts)


def test_the_templaters_own_labels_are_not_on_the_pictures(tmp_path):
    """Task 76: his grey labels go; Task 22: words far off the tops never made a picture taller (his note is in the report)."""
    res = tc.run(synthetic.far_note(str(tmp_path)))
    (far,), (pic,) = painted.email(res, tmp_path / "f")
    (plain,) = markup.email_pictures(tc.run(synthetic.kitchen_run(str(tmp_path))), str(tmp_path / "p"))
    assert far["size"] == plain["size"] and res["data"]["texts"] and not {t["text"] for t in res["data"]["texts"]} & set(pic.texts)


def test_a_sink_boxs_overhang_side_is_drawn_as_an_overhang(tmp_path):
    """Task 25: green, like an overhang, not teal like a setback."""
    pic = painted.sheet(tc.run(synthetic.peninsula_sink(str(tmp_path))), tmp_path)
    assert {painted.said(it) for it in pic.tagged("overhang")} == {'12" seating', '1 1/2"', '1"'}
    assert not [it for it in pic.items if it.color == canvas.SET] and "setback" not in pic.key


# ---------------------------------------------------------------------------- Task 45: what a full-height splash shows
def test_every_gap_every_polish_and_the_outlets_of_a_full_height_splash_are_drawn(tmp_path):
    pic = painted.sheet(tc.run(synthetic.range_splash(str(tmp_path))), tmp_path)
    assert sorted(number for _, number, _ in painted.walls(pic)) == ['1/8"', '1/8"', '1/8"', '3/16" !']      # another size in orange, with "!"
    assert 'polish 17 1/2"' in pic.texts and 'polish 1 1/2"' in pic.texts                 # the end, and the return
    assert "on the counter" in pic.texts and '2 outlets 2 1/2" × 4"' in pic.texts and '↔ 12"' in pic.texts
    assert not any("splash" in t for t in pic.texts)                                      # taller than 6": no height (Task 76)
    assert {"wall line", "outlets", "polish", "polished edge"} <= set(pic.key)


def test_a_black_line_beside_a_coloured_edge_is_drawn_just_off_it(tmp_path):
    """The templater's wall line lies 1/16" or 1/8" from the red edge: drawn there, the thick red line covered it (Task 45).
    It is drawn far enough off the edge, on its own side, that the two never merge."""
    res = tc.run(synthetic.range_splash(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    ((_, cv),) = pic.drawings
    sty = cv.plan.sty
    sep = (sty["lw"] / 2 + sty["thin"] / 2 + marks.BLACK_SEP_PT) * cv.pt
    (w,) = [ln for ln in pic.lines if ln.get_color() == canvas.EDGE["black"] and abs(ln.get_xdata()[0] - ln.get_xdata()[1]) < 1e-9
            and min(ln.get_ydata()) < 1 and ln.get_xdata()[0] > 60]                       # the wall line beside the right end
    assert w.get_xdata()[0] - 60.0 == pytest.approx(max(sep, 3 / 16), abs=1e-6)
    assert marks.black_shift(tc.Seg("LINE", "External", "black", "x", (3.0, 17.5 + 1 / 16), (11.0, 17.5 + 1 / 16)),
                             [(sd.line, sd, p) for p in res["pieces"] for sd in p.sides], 0.2) == pytest.approx((0.0, 0.2 - 1 / 16))
