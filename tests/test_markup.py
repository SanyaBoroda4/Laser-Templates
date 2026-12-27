"""Tests for the pictures (checker/markup.py, marks.py, canvas.py, closer.py), the finding anchors and the appliance-edge rule. Made-up drawings
only. What a picture shows is read with tests/painted.py; what no picture may have is in painted.problems(). The zoomed photos have a file of
their own, test_email_closeups.py."""
import json
import math
import os
import subprocess
import sys
from types import SimpleNamespace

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
                              synthetic.post_notch, synthetic.library_sink, synthetic.long_top, synthetic.mitered_island, synthetic.waterfalls,
                              synthetic.bench, synthetic.apron_missing, synthetic.line_off_center, synthetic.cut_off_center,
                              synthetic.two_sinks_off_center, synthetic.boxed_run, synthetic.island_cabinet]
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


def photo(res, folder, **kw):
    """(what email_pictures says of the area's big photo, the photo itself)."""
    (e, *_), (pic, *_) = painted.email(res, folder, **kw)
    return e, pic


# ---------------------------------------------------------------------------- the command line
def by_command(*args):
    done = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "checker", "markup.py"), *map(str, args)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_the_command_line(tmp_path):
    """One big photo per drawing, a zoomed one of each CRITICAL after it, and the sheet; the k-th drawing has the k-th letter."""
    dxfs = [synthetic.square_corners(str(tmp_path)), synthetic.rounded_l(str(tmp_path)), synthetic.two_groups(str(tmp_path))]
    (tmp_path / "email.txt").write_text("lip 1 inch", encoding="utf-8")
    got = by_command(tmp_path / "out", "--email", tmp_path / "email.txt", *dxfs)
    assert set(got) == {"markups", "photos"} and [os.path.basename(m["png"]) for m in got["markups"]] == [f"markup-{k}.png" for k in range(3)]
    assert [(os.path.basename(p["png"]), p["letter"], p["focus"], p["level"]) for p in got["photos"]] == [
        ("photo-0.png", "A", None, None), ("photo-1.png", "B", None, None), ("photo-1-zoom-1.png", "B", 1, "CRITICAL"), ("photo-2.png", "C", None, None)]
    assert all(os.path.exists(p["png"]) and p["error"] is None for p in got["photos"]) and [p["dxf"] for p in got["photos"]] == [dxfs[k] for k in (0, 1, 1, 2)]


def test_a_drawing_that_fails_keeps_its_letter_and_the_others_are_drawn(tmp_path):
    good = synthetic.vanity(str(tmp_path))
    got = by_command(tmp_path / "out", tmp_path / "missing_Exploded View.dxf", good)
    assert got["markups"][0]["png"] is None and got["markups"][0]["error"] and got["markups"][1]["png"]
    assert [(p["letter"], p["error"]) for p in got["photos"]] == [("B", None)]


def test_after_the_review_only_the_photos_it_changed_are_drawn_again(tmp_path):
    """Task 75: a finding the review lowered leaves the photo, or keeps its mark in the lower level's colour; a CRITICAL lowered has no zoomed one."""
    dxfs = [synthetic.rounded_l(str(tmp_path)), synthetic.square_corners(str(tmp_path))]
    (tmp_path / "final.json").write_text(json.dumps({dxfs[0]: {"F1": "WARNING"}}), encoding="utf-8")
    got = by_command(tmp_path / "out", "--photos-only", "--final", tmp_path / "final.json", *dxfs)
    assert got["markups"] == [] and [(os.path.basename(p["png"]), p["focus"]) for p in got["photos"]] == [("photo-0.png", None)]


# ---------------------------------------------------------------------------- what every picture must be (Task 76)
@pytest.mark.parametrize("make", EVERY, ids=lambda f: f.__name__)
def test_every_picture_follows_the_rules(tmp_path, make):
    """The shop, 2026-12-23, to a picture full of arrows: "I see 2 lines are intersecting - I dont like it ... I need modern
    visually comfortable vision"; "general photo must be big enough to see evrything in the email". The big photo of the area, the zoomed
    photo of each CRITICAL, and the sheet: painted.problems() has the rules."""
    res = tc.run(make(str(tmp_path)), "Customer's sink, lip 1 inch.")
    out, seen = painted.email(res, tmp_path / "e", focus=markup.pick_focus([res]).get(0, ()))
    sheet = painted.sheet(res, tmp_path)
    assert {p.name: painted.problems(res, p) for p in [*seen, sheet]} == {p.name: [] for p in [*seen, sheet]}
    assert painted.row_problems(res, seen[:1]) == [] and painted.row_problems(res, [sheet]) == []
    # "Just make it visible so we understand what these alarms are about without zooming in" (2026-12-26): a mark at a wall has its words, but in two
    # drawings with no room for them, beside a knee wall and between the seams of a splash
    assert sum(words.startswith(("installation gap", "wall ")) for words in seen[0].left) == {synthetic.bar_knee_wall: 2, synthetic.seam_splash: 1}.get(make, 0)
    assert len({x for _, x in sheet.key_places}) == 2 or len(sheet.key) <= 3                        # the key, in two columns
    assert [bool(e["focus"]) for e in out] == [False] + [True] * (len(out) - 1) and out[0]["size"][0] == 1800      # one photo of the area, never two
    for e in out:
        with Image.open(e["png"]) as img:
            assert img.size == tuple(e["size"])


@pytest.mark.parametrize("make", EVERY, ids=lambda f: f.__name__)
def test_a_value_inside_a_sink_is_on_the_photo_as_on_the_sheet_or_not_at_all(tmp_path, make):
    """Task 79: the distances of a sink to the front and to the wall, the reveal and the lip, the cabinet, the free space stand on the photo where
    they have room, each with its own arrow. Without room neither is there; the sheet has every one."""
    res = tc.run(make(str(tmp_path)), "Customer's sink, lip 1 inch.")
    e, pic = photo(res, tmp_path / "e")
    on_sheet, on_photo = ({it.forms[0] for it in p.tagged("inside")} for p in (painted.sheet(res, tmp_path), pic))
    assert on_photo <= on_sheet and on_photo == set(e["inner"])
    lacks = {synthetic.sink_and_cooktop: 2, synthetic.cut_off_center: 1, synthetic.two_sinks_off_center: 3}       # the lip and more, in a full sink
    assert len(on_sheet - on_photo) <= lacks.get(make, 0)
    arrows = {g for g in pic.gids if g.startswith("m:in")}
    assert all(it.spot().wire is None or it.spot().how in ("arrow", "tick", "lead") for it in pic.tagged("inside")), arrows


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


@pytest.mark.parametrize("meek", [False, True])
def test_a_text_that_yields_pushes_no_other_one_out(meek):
    """Task 83: a wall's words stand where there is room. What stands in their way may move for them, but never goes."""
    cv = canvas.Canvas(72.0, (0, 6, 0, 4))
    small = cv.text("small", [canvas.Spot(3, 3)], 20, "k", worth=canvas.HELPS, order=2)
    moves = cv.text("moves", [canvas.Spot(1, 1), canvas.Spot(1, 2, cost=0.5)], 20, "k", worth=canvas.WANTED, order=2)
    it = cv.text("wall", [canvas.Spot(3, 3.02)], 20, "k", worth=canvas.WANTED / 2, order=3, meek=meek)
    other = cv.text("bump", [canvas.Spot(1, 1.02)], 20, "k", worth=canvas.WANTED / 2, order=3, meek=meek)
    cv.settle()
    cv.polish()
    assert (small.at, it.at) == ((0, None) if meek else (None, 0))
    assert (moves.at, other.at) == (1, 0)                               # it has another place, so both stand there


def test_a_thin_line_never_runs_along_an_edge_of_the_drawing():
    """Task 83: nobody can tell what such a line leads to. Straight across the edges it may run, however many there are: a wall, its black line and
    the splash beside it are three or four."""
    for y, free in ((2.01, False), (2.5, True)):
        cv = canvas.Canvas(72.0, (0, 6, 0, 4))
        cv.outlines += [LineString([(0, 2), (6, 2)]), *(LineString([(x, 1), (x, 3)]) for x in (1.4, 1.8, 2.2, 2.6, 3.0))]
        it = cv.text("far", [canvas.Spot(4, y, how="lead", wire=((1, y), (3.7, y)))], 20, "k")
        cv.settle()
        assert (it.at is not None) == free


def test_a_size_that_has_all_the_words_beats_bigger_letters(tmp_path, monkeypatch):
    """Task 83, 85: a number that stands there without "installation gap ?" left the shop asking what it is about: these words are worth a step to
    smaller letters. A word the card has as well is not."""
    chosen = {}
    for worth in (canvas.SAYS, canvas.HELPS):
        class Fake:
            def __init__(self, ppu, *a, k=1.0, **kw):
                self.big, self.items = k > 1, []
                self.left = [SimpleNamespace(tag=("ask",), meek=False, worth=worth, at=None)] if self.big else []

            def settle(self):
                return worth * self.big

            def polish(self):
                pass
        with monkeypatch.context() as m:
            m.setattr(markup, "Canvas", Fake)
            m.setattr(markup, "Plan", lambda *a, **kw: SimpleNamespace(build=lambda: None))
            looks = [(dict(k=2.0), 1.0, 0.0), (dict(k=1.0), 1.0, canvas.HELPS + 1.0)]
            chosen[worth] = markup.best_plan({}, (0, 1, 0, 1), (1, 1), looks, least=0)[0].big
    assert chosen == {canvas.SAYS: False, canvas.HELPS: True}
    asked = [it for it in photo(tc.run(synthetic.vanity(str(tmp_path))), tmp_path / "e")[1].tagged("ask")]
    assert len(asked) == 2 and {it.worth for it in asked} == {canvas.SAYS} and all(it.follow is not None for it in asked)


def test_a_wall_whose_dashes_a_ring_covers_counts_as_left_out(tmp_path):
    """Task 83: a plan with smaller rings is tried then, so that every wall with no black line shows its dashes (the short end of a raised bar, with the
    ring where the polish starts right on it)."""
    res = tc.run(synthetic.raised_bar(str(tmp_path)))
    markup.assign_labels(res, 0)
    marked = [(i, f) for i, f in markup.numbered(res) if f.at is not None and f.severity in markup.SEV]
    cv = markup.photo_plan(res, marked, res["labels"])[0]
    assert cv.hidden == 0
    now = markup.lost(cv)
    cv.hidden = 1
    assert markup.lost(cv) == now + canvas.WANTED
    plan = marks.Plan(canvas.Canvas(72.0, (0, 100, 0, 60)), res, markup.photo_looks(1.0)[0][0], marked=marked, labels=res["labels"], photo=True)
    plan.build()
    walls = [g["side"] for g in res["gaps"] if not g.get("gap")]
    assert walls and plan.cv.hidden == 0
    plan.rings.append((walls[0].middle, walls[0].middle, walls[0].length, "ring9"))                 # a ring as big as the wall is long
    plan.install_gaps()
    assert plan.cv.hidden == 1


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
    """A notch round a post, too small for a word: its two radii are written on the stone beside it, with no line to them."""
    res = tc.run(synthetic.post_notch(str(tmp_path)))
    _, pic = photo(res, tmp_path)
    its = [it for it in notes(pic) if painted.said(it) == 'R 3/4"']
    assert len(its) == 2 and painted.problems(res, pic) == []
    for it in its:
        assert it.spot().wire is None and not off_stone(pic, it, res)
        assert min(painted.shape(it).distance(Point(c["at"])) for c in res["corners"] if c["r"] == 0.75) * pic.drawings[0][1].ppu < 1.2 * it.fs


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
    _, pic = photo(tc.run(synthetic.window_splash(str(tmp_path))), tmp_path)
    it = pic.text("middle")
    assert it.spot().rot == 90 and shapely.box(45, 5, 55, 45).contains(painted.shape(it))


@pytest.mark.parametrize("make, many", [(synthetic.square_corners, 1), (synthetic.crossed, 1), (synthetic.cutout, 4), (synthetic.sink_and_cooktop, 4)])
def test_every_corner_with_no_radius_says_so_at_its_ring(tmp_path, make, many):
    """Task 83 (the shop, 2026-12-24: "it should also mention that there is no radius if there is no radius"): at one corner and at four, on the photo
    and on the sheet, in the color of its finding; at a cut-out's corner in the opening or on the stone, not outside the piece. The last one is as full
    as a small sink can be (eight findings, both distances to its panels too short): on its photo two stand just outside, still right at their rings."""
    res = tc.run(make(str(tmp_path)))
    flagged = [f for f in res["findings"] if f.rule == "R6" and f.severity in ("CRITICAL", "WARNING", "CHECK")]
    for pic in (painted.email(res, tmp_path / "e")[1][0], painted.sheet(res, tmp_path)):
        assert painted.problems(res, pic) == [] and pic.texts.count("no radius") == many
        words = [it for it in pic.tagged("noradius") if " ".join(it.forms[it.spot().form].split()) == "no radius"]
        assert len(words) == many and {it.color for it in words} <= {canvas.SEV[f.severity] for f in flagged}
        inside = [any(shapely.Polygon(p.poly.exterior).contains(shapely.Point(it.spot().x, it.spot().y)) for p in res["pieces"]) for it in words]
        full = make is synthetic.sink_and_cooktop and pic.name != "m.png"
        assert inside.count(True) == (2 if full else many if many == 4 else 0)
        far = [min(shapely.distance(painted.shape(it), shapely.Point(c)) - r for _, c, r, _ in pic.drawings[0][1].plan.rings) for it in words]
        assert max(far) < 5.0, far                                                                # in: none further from its ring than that


@pytest.mark.parametrize("kw, beside, row", [
    (dict(gap=0.4375), 'wall not straight 7/16"', 'Back: the wall is not straight, a straight cut leaves a **7/16"** gap'),
    (dict(square=0.5), 'wall not parallel 1/2"', 'Back: not parallel to the front by **1/2"**'), (dict(bump=0.25), 'wall bump 1/4"', 'Back: a **1/4"** bump in 6"')])
def test_a_walls_number_says_what_it_is_about(tmp_path, kw, beside, row):
    """Task 83: he had to ask what three numbers on a photo meant."""
    res = tc.run(synthetic.uneven_wall(str(tmp_path), **kw))
    assert [r["note"] for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] == "Wall"] == [row]
    for pic in (painted.email(res, tmp_path / "e")[1][0], painted.sheet(res, tmp_path)):
        assert painted.problems(res, pic) == [] and [" ".join(t.split()) for t in pic.texts].count(beside) == 1


def test_a_square_corner_that_needs_a_radius_has_a_ring_with_its_pin_and_no_radius_note(tmp_path):
    """The ring in the color of its finding (Task 83: it was red beside an orange number)."""
    res = tc.run(synthetic.square_corners(str(tmp_path)))
    flagged = [c["at"] for c in res["corners"] if c["verdict"] == "flag"]
    pic = painted.sheet(res, tmp_path)
    rings = [q for q in pic.patches if (q.get_gid() or "").startswith("m:ring")]
    assert flagged and sorted(q.center for q in rings) == sorted(flagged)
    assert all(q.get_edgecolor()[:3] == to_rgb(canvas.SEV["WARNING"]) for q in rings) and "no radius" in pic.key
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
    """Task 46, in the look of Task 76: a red cross and "do not cut (the templater)", in the cut-out or right at it, on the sheet and on the area's
    photo. In it stands nothing else but its finding's pin; the cross gives way to both."""
    res = tc.run(make(str(tmp_path)))
    cuts = tc.cutout_list(res)
    for c in cuts[:1] + cuts[1:][-1:]:
        res["do_not_cut"], crossed = [c["id"]], 0
        for pic in (photo(res, tmp_path / "e")[1], painted.sheet(res, tmp_path, "s")):
            assert painted.problems(res, pic) == []
            words, cross = [it for it in pic.items if "do not cut" in painted.said(it)], [g for g in pic.gids if g == "m:cross0"]
            assert len(words) == bool(cross), pic.name
            for poly in pic.drawings[0][1].plan.crossed:
                inside = [it for it in pic.items if painted.shape(it).intersects(poly.buffer(-0.05))]
                assert all(it.tag and it.tag[0] == "pin" or it in words for it in inside), [painted.said(it) for it in inside]
            crossed += bool(cross)
        assert crossed == 2, c["name"]
    assert cuts


def test_a_sinks_free_space_is_a_number_over_its_arrow(tmp_path):
    """Task 76: the cabinet's size in one blue line, no arrows for its width and depth; each free space on its own arrow."""
    res = tc.run(synthetic.sink_fit(str(tmp_path), box=30, cut=27.625, lip=1.125, shift=0.96875, angle=45, name="demo - vanity sink"))
    pic = painted.sheet(res, tmp_path)
    fr = next(r["fit"]["_frame"] for r in res["survey"] if r.get("fit"))
    assert pic.text(next(t for t in pic.texts if t.startswith("sink cabinet"))).color == canvas.SINK
    free = {painted.said(it) for it in pic.tagged("inside") if it.spot().how != "lead" and painted.said(it).endswith('"')}
    assert {tc.inch(fr["s0"] - fr["sL"], 32), tc.inch(fr["s1"] - fr["sR"], 32)} <= free or '1 1/32"' in " ".join(free)
    assert "free space" in pic.key and "sink cabinet" in pic.key


# ---------------------------------------------------------------------------- the installation gap (R4, Task 76)
def at_wall(pic, name):
    """What is written at a wall, its colour and whether it is dashed."""
    (g, number, dashed, _), = [w for w in painted.walls(pic) if w[0]["side"].name == name]
    it = next((it for it in pic.tagged("gap") if it.tag[1] is g["side"]), None)
    return number, it and it.color, dashed


@pytest.mark.parametrize("gap,number,fine", [(1 / 16, '1/16"', True), (0.08, '3/32"', True), (0.1, '3/32"', True), (1 / 8, '1/8"', True),
                                             (0.15, '5/32" !', False), (3 / 16, '3/16" !', False), (0.02, "none !", False)])
def test_every_wall_has_its_installation_gap_right_at_it(tmp_path, gap, number, fine):
    """The shop, 2026-12-23: "gaps must indicated by agent". One number everywhere, to the nearest 1/32": grey when it is one of 1/16" to
    1/8", else orange with "!" and a finding's number on that edge."""
    res = tc.run(synthetic.vanity(str(tmp_path), gap=gap))
    (_, pic), sheet = photo(res, tmp_path / "e"), painted.sheet(res, tmp_path)
    for wall in ("back", "left end"):
        assert at_wall(pic, wall) == (number, canvas.GREY if fine else canvas.SEV["WARNING"], False)
        g = next(g for g in res["gaps"] if g["side"].name == wall)
        it = next(it for it in pic.tagged("gap") if it.tag[1] is g["side"])
        pin = 0 if fine else marks.BIG["pin"]                             # right at its own wall, or right over the pin on it
        assert painted.shape(it).distance(g["side"].line) * pic.drawings[0][1].ppu < pin + 0.7 * it.fs
    found = [res["labels"][i] for i, f in markup.numbered(res) if f.rule == "R4" and f.severity != "INFO"]
    assert sorted(pic.pins) == sorted(found) and len(found) == (0 if fine else 2)
    said = number.removesuffix(" !")
    assert ("Installation gap" in sheet.notes) is not fine and (fine or f"Back: {said}" in sheet.notes)
    assert "installation gap" in sheet.key and "no black line" not in sheet.key


def test_a_wall_with_only_a_red_line_is_dashed_with_its_own_number_and_note(tmp_path):
    """The shop, 2026-12-23: "should be a separate note about installation gap for right wall"."""
    res = tc.run(synthetic.vanity(str(tmp_path)))
    (_, pic), sheet = photo(res, tmp_path / "e"), painted.sheet(res, tmp_path)
    walls = {f.at: res["labels"][i] for i, f in markup.numbered(res) if (f.email or {}).get("asks") == "gap"}
    assert len(walls) == 2 and {f.severity for f in res["findings"] if f.at in walls} == {"WARNING"}
    for g in res["gaps"]:
        sd = g["side"]
        dash = pic.drawings[0][1].plan.dashes[id(sd)]
        assert not res["pieces"][0].poly.intersects(dash) and dash.length > 0.5 * sd.length      # where that line would be, outside the red one
        pin = painted.shape(pic.pins[walls[sd.middle]])
        assert pin.intersects(dash) and pin.intersects(sd.line)                                  # its number on them
        words = next(it for it in pic.tagged("ask") if it.tag[1] is sd)
        cv = pic.drawings[0][1]
        assert painted.said(words) == "installation gap ?" and painted.shape(words).distance(pin) * cv.ppu < canvas.BESIDE * cv.k      # beside its number
        assert f'Installation gap {sd.name.capitalize()}: no black line. Added: 1/16", 1/8" or none?' in sheet.notes
    assert len({it.get_color() for it in pic.lines if (it.get_gid() or "").startswith("m:dash")}) == 1
    assert "no black line" in sheet.key and "installation gap" not in sheet.key


def test_from_five_walls_on_the_sheet_its_card_has_one_note(tmp_path):
    res = tc.run(synthetic.two_groups(str(tmp_path)))
    sheet = painted.sheet(res, tmp_path)
    assert sheet.notes.count("Installation gap") == 1 and 'No black line on 6 walls. Added: 1/16", 1/8" or none?' in sheet.notes
    assert len(sheet.card_pins) == len(sheet.pins) == 6                  # with all their numbers
    four = painted.sheet(tc.run(synthetic.full_height(str(tmp_path))), tmp_path)
    asked = [f for f in tc.run(synthetic.full_height(str(tmp_path)))["findings"] if (f.email or {}).get("asks") == "gap"]
    assert 1 < len(asked) <= markup.WALLS_APART and four.notes.count("no black line. Added:") == len(asked)      # up to four: a note each


def test_each_side_of_a_seam_has_its_own_number(tmp_path):
    """Task 71 checks the pieces a seam makes on their own; Task 76: where one of them is wrong, the picture has each piece's number, not the
    whole edge's: no number beside a note that says another one."""
    res = tc.run(synthetic.seam_gap(str(tmp_path), overhangs=(1.5, 0.75)))
    _, pic = photo(res, tmp_path / "e")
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
def test_photo_and_sheet_have_every_finding_once_under_the_areas_letter(tmp_path, make):
    """Task 79: one letter per area, on its photo, in its checklist and on its sheet alike; each number once, in its level's colour, from 1 with no
    hole; the sheet's card has the checklist's words for each (the shop, 2026-12-10: "I think we need to see all notes as well on the right")."""
    res = tc.run(make(str(tmp_path)))
    e, pic = photo(res, tmp_path / "e", first=2)
    level = {res["labels"][i]: f.severity for i, f in markup.numbered(res) if i in res["labels"]}
    placed = [i for i, f in markup.numbered(res) if f.severity in MARKED and f.at is not None]
    assert e["findings"] == placed and e["letter"] == res["letter"] == "C"
    sheet, rows = painted.sheet(res, tmp_path), markup.email_rows.drawing_rows(tc.to_dict(res), 1, {})
    for p in (pic, sheet):
        assert sorted(p.pins, key=markup.label_key) == e["labels"] == [f"C{n}" for n in range(1, len(placed) + 1)]
        assert all(it.pill == canvas.SEV[level[s]] for s, it in p.pins.items())
        assert any(words.startswith("C · ") for words, *_ in p.head)      # letter and area on top
    assert dict(sheet.card_pins) == {s: canvas.SEV[level[s]] for s in e["labels"]}
    assert all(r["row"] in sheet.notes and r["note"].replace("**", "").split()[-1] in sheet.notes for r in rows if set(r.get("ids", ())) & set(placed))
    assert placed or "Nothing to fix here" in sheet.notes


def test_a_pin_has_no_line_and_the_photos_texts_are_as_big_as_in_the_approved_example(tmp_path):
    """Shown 1000 px wide: numbers 30 px and small texts 24 px where the drawing has room for them (as in the shop's example), a full one 27 and 21, then
    23 and 18, never less."""
    seen = set()
    for make in EVERY:
        _, p = photo(tc.run(make(str(tmp_path)), "Customer's sink, lip 1 inch."), tmp_path / make.__name__)
        assert all(it.spot().wire is None for it in p.pins.values())
        sizes = {round(it.fs * 1000 / 12 / 72) for it in p.tagged("overhang")}
        assert len(sizes) <= 1 and sizes <= {30, 27, 23}, (make.__name__, sizes)
        seen |= {(make.__name__, max(sizes))} if sizes else set()
        assert round(next(px for words, px in p.px if words.startswith("A · "))) == 30             # its name on top
    # a 15' top; small sinks full of marks; since Task 83 "no radius" stands at each of the four corners of a sink's cut-out; since Task 86 a waterfall
    # has its height at three places
    assert {name for name, px in seen if px < 30} == {"long_top", "two_sinks_off_center", "sink_and_cooktop", "waterfalls"}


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
    assert names['60" top'] == "upper left top A" and names['60" x 4" splash'] == "splash A"
    assert {n for p, n in zip(res["pieces"], res["names"]) if p.label == '40" top'} == {"lower left top A", "lower right top A"}
    assert len(set(res["names"])) == len(res["names"])                   # no name twice in one email
    with_no_pictures = tc.run(synthetic.two_groups(str(tmp_path)))
    markup.markup_sheet(with_no_pictures, str(tmp_path / "m.png"))
    assert with_no_pictures["names"] == res["names"] and with_no_pictures["labels"] == res["labels"]


def test_notes_that_do_not_fit_the_sheets_card_end_with_and_n_more():
    """Its type comes down to the least size, then the last notes give way to "… and N more in the full report"; the key stays."""
    many = [([(f"A{i}", canvas.SEV["WARNING"])], "Wall", f'Back: a 1/4" bump in 6", not straight by 3/8" ({i})') for i in range(1, 60)]
    ops, tall = markup.card("A · Kitchen", [many], {"radius", "wall"}, 400, 900, marks.SHEET)
    words = " ".join(op[3] for op in ops if op[0] == "text")
    kept = [op[3] for op in ops if op[0] == "pin"]
    assert tall <= 900 and 0 < len(kept) < 59 and f"… and {59 - len(kept)} more in the full report" in words and "R = radius" in words
    assert min(op[4] for op in ops if op[0] == "text") == markup.SHEET_FS[-1]


def test_the_key_lists_only_what_is_drawn_on_the_sheet(tmp_path):
    """In short words: what is drawn on that sheet, not what one might show."""
    pair = painted.sheet(tc.run(synthetic.two_groups(str(tmp_path))), tmp_path)
    assert "range opening" in pair.key and "no radius" not in pair.key and "polish" not in pair.key
    vanity = painted.sheet(tc.run(synthetic.crowded_vanity(str(tmp_path))), tmp_path)
    assert {"installation gap", "R = radius", "setback", "wall line"} <= set(vanity.key) and "no black line" not in vanity.key
    island = painted.sheet(tc.run(synthetic.island(str(tmp_path))), tmp_path)
    assert island.key == ["R = radius", "overhang"] and "Nothing to fix here" in island.notes
    splash = painted.sheet(tc.run(synthetic.range_splash(str(tmp_path))), tmp_path)
    assert len(set(splash.key)) == len(splash.key)                       # two marks never have the same words


# ---------------------------------------------------------------------------- one big photo per area (Task 79)
def test_everything_drawn_of_an_area_is_on_one_photo_where_it_was_drawn(tmp_path):
    """The shop, 2026-12-23: "in the very beginning the general big photo with all the areas". Two tops, a pair with a range between them, a
    splash, a knee wall: one photo, nothing split off, turned or cropped, no card beside it."""
    res = tc.run(synthetic.two_groups(str(tmp_path)))
    e, pic = photo(res, tmp_path / "e")
    assert '4" splash' in pic.texts and '30" range' in pic.texts and pic.card == [] and e["cut"] == 0
    assert pic.head[-1][0] == e["letter"] + " · " + e["area"]
    (_, cv), = pic.drawings
    assert cv.plan.res["pieces"] is res["pieces"] and len(cv.plan.pieces) == len(res["pieces"])      # the drawing itself, whole
    _, bar = photo(tc.run(synthetic.raised_bar(str(tmp_path))), tmp_path / "b")
    assert "knee wall" in bar.texts
    e, _ = photo(tc.run(synthetic.open_outline(str(tmp_path))), tmp_path / "o")
    assert e["findings"]                                                 # no closed piece: what there is


def test_a_standing_top_stays_standing(tmp_path):
    """Task 27 turned a tall group; the shop now wants the area as the templater drew it."""
    for wall in ("right", "left"):
        res = tc.run(synthetic.standing_bar(str(tmp_path), wall=wall))
        e, pic = photo(res, tmp_path / wall)
        (_, cv), = pic.drawings
        assert cv.plan.pieces[0].poly.equals(res["pieces"][0].poly) and all(it.spot().rot % 360 in (0, 90) for it in pic.items)
        assert all(it.spot().rot == 0 for it in pic.items if it.pill)                    # a number in a pill is level


def test_a_small_piece_is_not_blown_up(tmp_path):
    """A photo shows how big an area is: a 48" vanity takes less than half the width, a 15' top most of it; it is as tall as it needs, no
    taller."""
    share, tall = {}, {}
    for make in (synthetic.vanity, synthetic.kitchen_run, synthetic.long_top):
        res = tc.run(make(str(tmp_path)))
        e, _ = photo(res, tmp_path / make.__name__)
        x0, x1, *_ = markup.extent(res)
        share[make.__name__], tall[make.__name__] = (x1 - x0) * e["scale"] / markup.PHOTO_IN, e["size"][1]
    assert share["vanity"] < 0.45 < share["kitchen_run"] < 0.56 and share["long_top"] == pytest.approx(markup.PHOTO_FILL, abs=0.01)
    assert max(tall.values()) < 800


def test_a_photo_too_full_grows_taller_then_its_empty_bands_shorten(monkeypatch, tmp_path):
    """Task 79, point 3: "still too full: taller; then empty bands get shorter (never a measured opening); only then the usual radii may go". Which
    drawing is planned, in which height, is read off the planner itself."""
    res = tc.run(synthetic.crowded_l(str(tmp_path)))
    asked, real = [], markup.best_plan

    def planned(drawing, frame, paper, looks, least, last, **kw):
        asked.append(("whole" if drawing["pieces"] is res["pieces"] else "shorter", paper[1] > paper[0], kw["tight"]))
        cv, *rest = real(drawing, frame, paper, looks, least, last, **kw)
        cv.left = [it for it in cv.items if not it.radius][:1]               # a text it needs, with no room
        monkeypatch.setattr(cv.left[0], "worth", canvas.MUST)
        return cv, *rest
    monkeypatch.setattr(markup, "best_plan", planned)
    markup.photo_plan(res, [], {})
    near = markup.closer(dict(res, marked=[])) is not None
    assert asked[0] == ("whole", False, False) and asked[1:] == [q for q in (
        ("whole", True, False) if markup.photo_scale(res, 1.5) > markup.photo_scale(res, 1.0) else None, ("shorter", True, False) if near else None,
        ("shorter" if near else "whole", True, True)) if q]


def test_a_crowded_sheet_still_shows_every_value(tmp_path):
    """The small vanity with its sink, setbacks, both installation gaps and every radius: nothing is left out to keep the lines clear."""
    res = tc.run(synthetic.crowded_vanity(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    assert pic.left == [] and [number for _, number, *_ in painted.walls(pic)] == ['1/16"'] * 2 and len(notes(pic)) >= 2
    for v in (res["setbacks"][0]["front"], res["setbacks"][0]["back"]):
        assert tc.setback_short(v) in pic.texts
    assert any(t.startswith("sink cabinet") for t in pic.texts) and '4" splash' in pic.texts


# ---------------------------------------------------------------------------- single marks
def test_a_seam_is_drawn_dashed_with_its_word_and_the_key_names_it(tmp_path):
    """Task 71: a seam is no edge: a dashed red line, "seam" beside it where there is room, the key says it."""
    res = tc.run(synthetic.seam_splash(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    dashed = {round(float(x), 2) for ln in pic.lines if ln.get_color() == canvas.EDGE["red"] and ln.is_dashed() for x in ln.get_xdata()}
    assert dashed == {12.0, 92.0} and "seam" in pic.key                  # the two seams, at x 12 and x 92
    assert "seam" in painted.sheet(tc.run(synthetic.seam_top(str(tmp_path))), tmp_path).texts
    assert "seam" not in painted.sheet(tc.run(synthetic.full_height(str(tmp_path))), tmp_path).key


def test_the_dishwasher_is_labelled_dw_not_a_drop(tmp_path):
    res = tc.run(synthetic.dropped_line(str(tmp_path), lines=((1.5, 0.0, 72.0), (0.4375, 47.0, 71.0)), sink=(16.0, 46.0)))
    sheet = painted.sheet(res, tmp_path)
    for p in (photo(res, tmp_path / "e")[1], sheet):
        assert "DW" in p.texts and not any(t.startswith("drops to") for t in p.texts)
    assert "DW = dishwasher" in sheet.key


def test_the_tall_splash_to_come_is_labelled_light_grey(tmp_path):
    res = tc.run(synthetic.kitchen_tall(str(tmp_path)))
    sheet = painted.sheet(res, tmp_path)
    for p in (photo(res, tmp_path / "e")[1], sheet):
        assert p.text("tall splash to come").color == canvas.LOOSE
    assert "splash to come" in sheet.key and "not a piece" not in sheet.key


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


def test_a_range_opening_is_measured_in_three_spots(tmp_path):
    """The shop, 2026-12-26: "The distance between 2 pieces where the range should be measure in 3 spots (front, rear and middle)" (one arrow when all
    three were the same, to then)."""
    def arrows(pic):
        return sum(g.startswith("m:range") for g in pic.gids)
    pic = painted.sheet(tc.run(synthetic.range_pair(str(tmp_path))), tmp_path)
    assert [t for t in pic.texts if "range" in t] == ['30" range'] and arrows(pic) == 3 and pic.texts.count('30"') == 2
    notch = painted.sheet(tc.run(synthetic.range_notch(str(tmp_path))), tmp_path)      # Task 23: a notch like an opening between two tops
    assert [t for t in notch.texts if "range" in t] == ['30" range'] and arrows(notch) == 3 and notch.texts.count('30"') == 2


def test_a_surround_has_no_flat_or_bevel_ticks(tmp_path):
    res = tc.run(synthetic.surround(str(tmp_path)))
    for pic in (photo(res, tmp_path / "e")[1], painted.sheet(res, tmp_path)):
        assert not any(t.startswith("flat ") for t in pic.texts) and "flat edge" not in pic.key


def test_a_line_past_the_tops_is_drawn_whole(tmp_path):
    """The shop (2026-12-11): "Photo is cropped and unreadable. It should never be cropped"."""
    res = tc.run(synthetic.long_line(str(tmp_path)))
    x0, x1, y0, y1 = markup.extent(res)
    assert x1 == pytest.approx(101.0) and y1 == pytest.approx(30.0)            # a picture frames the line, not only the top
    (e,) = markup.email_pictures(res, str(tmp_path / "a"))
    assert e["cut"] == 0


def test_a_gap_in_the_outline_is_drawn_dashed_with_its_size(tmp_path):
    res = tc.run(synthetic.gappy_kitchen(str(tmp_path)))
    sheet = painted.sheet(res, tmp_path)
    for p in (sheet, photo(res, tmp_path / "e")[1]):
        assert 'open 5/32"' in p.texts
        assert any(t.startswith('open 1 1/2"') and t.endswith("polished?") for t in p.texts)      # the end of an overhang asks (Task 27)
    assert "outline open" in sheet.key


def test_the_number_of_an_outline_too_wide_to_close_stands_between_its_ends(tmp_path):
    res = tc.run(synthetic.open_outline(str(tmp_path)))
    pic = painted.sheet(res, tmp_path)
    (a, b), = [o["ends"] for o in res["data"]["opens"]]
    (pin,) = pic.pins.values()
    assert painted.shape(pin).intersects(shapely.LineString([a, b])) and 'open 3"' in pic.texts


def test_outlets_are_labelled_small(tmp_path):
    res = tc.run(synthetic.outlet_splash(str(tmp_path)))
    for p in (photo(res, tmp_path / "e")[1], painted.sheet(res, tmp_path)):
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
    assert sorted(number for _, number, *_ in painted.walls(pic)) == ['1/8"', '1/8"', '1/8"', '3/16" !']      # another size in orange, with "!"
    assert [t for t in pic.texts if "polish" in t] == ['polish 1 1/2"']                   # the return; the end is polished all along: no length (Task 86)
    assert "on the counter" in pic.texts and '2 outlets 2 1/2" × 4"' in pic.texts and '↔ 12"' in pic.texts and pic.texts.count('7"') == 2
    assert not any("splash" in t for t in pic.texts)                                      # taller than 6": no height (Task 76)
    assert {"wall line", "outlets", "polish"} <= set(pic.key) and "polished edge" not in pic.key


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
