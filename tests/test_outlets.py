"""The outlets of a splash (R9, Task 86; the shop, 2026-12-26): at one height above the counter, and 2" of stone at least between an outlet and the end of
its splash. Made-up drawings only (tests/synthetic.py)."""
import math
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import canvas  # noqa: E402
import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

W, H = 60.0, 17.5                                                                 # the made-up splash (synthetic.tall_splash)
LEAN = [(0, 0), (W, 0.5), (W, H), (0, H)]                                         # its bottom line rises 1/2" to the right, as the counter does
WINDOW = [(0, 0), (W, 0), (W, H), (48, H), (48, 5), (20, 5), (20, H), (0, H)]
STEP = [(0, 0), (W, 0), (W, H), (30, H), (30, 12), (0, 12)]


@pytest.fixture(autouse=True)
def _names(monkeypatch):
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def splash(folder, outlets, *args, **kw):
    return tc.run(synthetic.tall_splash(str(folder), *args, outlets=outlets, **kw))


def seams(folder, outlets, **kw):
    """A splash in three pieces: 12" and 10" wide ends, seams at x 12 and 92, 10" of stone under the window between them."""
    return tc.run(synthetic.seam_splash(str(folder), strip=(80.0, 10.0), outlets=[(*o, 2.5, 4.0)[:4] for o in outlets], **kw))


def loud(res, rule="R9"):
    return [(f.severity, f.title) for f in res["findings"] if f.rule == rule and f.severity != "INFO"]


def rows(res):
    return [(r["mark"], r.get("note") or r.get("value")) for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] == "Outlets"]


def pictures(res, folder):
    """The email's photos of a drawing, the big one first: each without a fault, and the sheet too."""
    pics = painted.email(res, folder / "e", focus=markup.pick_focus([res]).get(0, ()), files=False)[1]
    assert [painted.problems(res, p) for p in [*pics, painted.sheet(res, folder, files=False)]] == [[]] * (len(pics) + 1)
    return pics


def heights(pic):
    """The heights on a photo, left to right: [(words, color)]; every one of them under the counter's line."""
    items = sorted((it for it in pic.tagged("up") if it.at is not None), key=lambda it: it.spot().x)
    return [(painted.said(it), it.color) for it in items]


# ---------------------------------------------------------------------------- at one height
@pytest.mark.parametrize("ups, apart", [
    ([6.0], None), ([6.0, 6.0], None), ([6.0, 6.0625], None), ([6.0, 6.03, 6.0625], None), ([6.0, 6.125], ('6"', '6 1/8"', 0)), ([6.125, 6.0], ('6"', '6 1/8"', 1)),
    ([6.0, 6.0, 6.3125], ('6"', '6 5/16"', 2)), ([6.0, 6.0625, 6.125], ('6"', '6 1/8"', 0)), ([5.5, 6.0, 6.0], ('5 1/2"', '6"', 0))])
def test_more_than_a_sixteenth_between_them_is_asked(tmp_path, ups, apart):
    """The shop, 2026-12-26: "all outlets will be visually at the same height from counter", "If it is 1/16 ok but higher must be yellow warning. Neve
    critical", "measured right?" Its pin stands at the one furthest from the others (of two at the lower one); no zoomed photo. The heights are always on
    the photo, for one outlet as well, amber where they are asked about."""
    xs = [10.0, 30.0, 45.0][:len(ups)]
    res = splash(tmp_path, list(zip(xs, ups)))
    assert markup.pick_focus([res]) == {} and len(pics := pictures(res, tmp_path)) == 1
    if not apart:
        assert loud(res) == [] and [m for m, _ in rows(res)] == ["ok"] and '" above the counter' in rows(res)[0][1]
        assert heights(pics[0]) == [(tc.inch(u), canvas.SET) for u in ups]
        return
    low, high, odd = apart
    assert loud(res) == [("WARNING", f"outlets not at the same height: {low} to {high} above the counter")]
    assert rows(res) == [("warn", f"Not at the same height: **{low}** to **{high}** above the counter. Measured right?")]
    (f,) = [f for f in res["findings"] if f.rule == "R9" and f.severity == "WARNING"]
    assert f.at == (pytest.approx(xs[odd] + 1.25), pytest.approx(ups[odd] + 2.0)) and f.email["asks"] == "outlets"
    assert heights(pics[0]) == [(tc.inch(u), canvas.OFF) for u in ups]


def test_the_height_is_measured_to_the_bottom_line_not_to_the_level(tmp_path):
    """The splash is cut to the counter, and the counter may lean: outlets level to the picture are not level to the counter, and the other way round."""
    level = splash(tmp_path, [(10, 6), (45, 6)], pts=LEAN)
    assert [t for _, t in loud(level)] == ['outlets not at the same height: 5 5/8" to 5 7/8" above the counter']                     # 5.615 and 5.906
    along = splash(tmp_path, [(10, 6 + 11.25 / 120), (45, 6 + 46.25 / 120)], pts=LEAN, name="demo - sink splash along")
    assert loud(along) == [] and rows(along)[0][1].startswith('2, 2 × 2 1/2" × 4"; all 6" above the counter')
    for res in (level, along):
        for o in res["talls"][0]["outlets"]:
            (x, y), (x2, y2) = o["drop"]
            assert x == x2 == pytest.approx(o["at"][0]) and y2 == pytest.approx(0.5 * x / W) and o["above"] == pytest.approx(y - y2)


def test_the_arrows_stand_in_one_row_and_run_straight_down(tmp_path):
    """One arrow at each outlet, from the middle of its lower edge to the bottom line; the numbers in one row under it, a double outlet's too."""
    res = splash(tmp_path, [(10, 6), (30, 6, 4.5, 4.0), (45, 6)])
    (pic,) = pictures(res, tmp_path)
    plan = pic.drawings[0][1].plan
    assert [tuple(plan.lines[f"up0.{n}"].coords) for n in range(3)] == [((11.25, 6), (11.25, 0)), ((32.25, 6), (32.25, 0)), ((46.25, 6), (46.25, 0))]
    ys = {round(it.spot().y, 3) for it in pic.tagged("up")}
    assert len(ys) == 1 and max(ys) < 0 and heights(pic) == [('6"', canvas.SET)] * 3


def test_the_pieces_of_one_splash_are_one_splash_and_two_splashes_are_two(tmp_path):
    """The shop, 2026-12-26: "if one splash was cut in pieces it is still one splash"; two splashes in one drawing may have outlets of their own height."""
    assert loud(seams(tmp_path, [(4, 5), (96, 5.0625)])) == []
    cut = seams(tmp_path, [(4, 5), (50, 5), (96, 5.25)], name="demo - sink splash apart")               # the bottom line bows up 1/16" in its middle
    assert loud(cut) == [("WARNING", 'outlets not at the same height: 4 15/16" to 5 1/4" above the counter')]
    assert [bool(t["apart"]) for t in cut["talls"]] == [True] * 3 and len(rows(cut)) == 1
    other = dict(pts=[(80, 0), (140, 0), (140, H), (80, H)], colors="rrrr", cooktops=[(100, 7, 2.5, 4.0)], lines=[((79.875, H + 0.125), (140.125, H + 0.125))])
    two = splash(tmp_path, [(10, 6)], more=[other], name="demo - sink splash two")
    assert loud(two) == [] and [it for it in heights(pictures(two, tmp_path)[0])] == [('6"', canvas.SET), ('7"', canvas.SET)]


# ---------------------------------------------------------------------------- too near to an end
def ends_words(size, what):
    return ([("CRITICAL", f"an outlet {size} from {what} of the splash: the stone may crack there")],
            [("crit", f'One is **{size}** from {what}. It needs 2", or the stone may crack there')])


@pytest.mark.parametrize("room, size", [(2.0, None), (1.97, None), (1.96, '1 15/16"'), (1.9375, '1 15/16"'), (1.375, '1 3/8"'), (0.5, '1/2"')])
@pytest.mark.parametrize("left", [False, True])
def test_less_than_two_inches_to_the_end_may_crack(tmp_path, room, size, left):
    """The shop, 2026-12-26: "The limit is 2" [...] The problem is that stone may crack in that area." As shown to 1/16": 1 15/16" is too near, 2" is fine.
    Whatever the end's color."""
    for colors in ("rrrr", "rgrg"):
        res = splash(tmp_path, [(room, 6)] if left else [(W - 2.5 - room, 6)], colors, name=f"demo - sink splash {colors}")
        said, row = ends_words(size, "the left end" if left else "the right end")
        assert loud(res) == (said if size else []) and (rows(res) == row if size else rows(res)[0][0] == "ok")
        assert markup.pick_focus([res]) == ({0: {next(i for i, f in markup.numbered(res) if f.rule == "R9" and f.severity == "CRITICAL")}} if size else {})


@pytest.mark.parametrize("pts, colors, over, outlet, what, name", [
    (WINDOW, "rrrgrgrr", [(-0.125, 20.125), (47.875, 60.125)], (20 - 2.5 - 1, 8), "the edge on its right", "edge"),       # a window's side
    (WINDOW, "rrrgrgrr", [(-0.125, 20.125), (47.875, 60.125)], (48 + 1, 8), "the edge on its left", "edge"),
    (STEP, "rrrrrr", [(30, 60.125)], (31, 12.5), "the edge on its left", "edge")])                                        # a step in the splash
def test_a_side_of_a_window_and_a_step_are_edges_too(tmp_path, pts, colors, over, outlet, what, name):
    res = splash(tmp_path, [outlet], colors, over=over, pts=pts)
    assert (loud(res), rows(res)) == ends_words('1"', what)
    big, close = pictures(res, tmp_path)
    assert '1" to the edge' in big.texts and sorted(close.texts) == ['1"', name, "outlet"]


@pytest.mark.parametrize("x, near", [(12 - 2.5 - 1, True), (12 + 1.9375, True), (12 + 2, False)])
def test_a_seam_is_an_end(tmp_path, x, near):
    """The saw cuts there. Close up the seam is dashed, as on the big photo, with its name and the size past it, on the next piece's stone."""
    res = seams(tmp_path, [(x, 4)])
    size = tc.inch(12 - 2.5 - x if x < 12 else x - 12)
    assert loud(res) == (ends_words(size, "the seam")[0] if near else [])
    if near:
        assert rows(res) == ends_words(size, "the seam")[1]
        big, close = pictures(res, tmp_path)
        assert [t for t in big.texts if t.startswith(size)] and sorted(close.texts) == sorted([size, "outlet", "seam"])


def test_the_top_and_the_bottom_are_no_ends(tmp_path):
    """An outlet stands low over the counter or high under the cabinet: that is how they are."""
    assert loud(splash(tmp_path, [(10, 1), (30, 1)])) == [] == loud(splash(tmp_path, [(20, H - 4.5)], name="demo - sink splash high"))


def test_two_outlets_too_near_are_two(tmp_path):
    """Each has its own row, its own arrow and its own photo."""
    res = splash(tmp_path, [(1.375, 6), (W - 2.5 - 1.5, 6)])
    left, right = ends_words('1 3/8"', "the left end"), ends_words('1 1/2"', "the right end")
    assert loud(res) == left[0] + right[0] and rows(res) == left[1] + right[1]
    big, *close = pictures(res, tmp_path)
    assert {'1 3/8" to the end', '1 1/2" to the end'} <= set(big.texts)
    assert [sorted(p.texts) for p in close] == [['1 3/8"', "left end", "outlet"], ['1 1/2"', "outlet", "right end"]]


@pytest.mark.parametrize("outlet, said", [((1.5, 2), 'left end'), ((72 - 2.5 - 1.5, 2), 'right end'), ((2, 2), None), ((40, 0.5), None)])
@pytest.mark.parametrize("upright", [False, True])
def test_a_low_splash_too(tmp_path, outlet, said, upright):
    """"Every splash with outlets, a low one too." Drawn upright its ends are at the top and at the bottom."""
    x, y = outlet
    turn = (lambda a, b, w, h: (a, b, w, h)) if not upright else (lambda a, b, w, h: (90 + b, a, h, w))
    x0, y0, w, h = turn(0, 30, 72, 6)
    ox, oy, ow, oh = turn(x, 30 + y, 2.5, 3.0)
    top = dict(pts=[(0, 0), (72, 0), (72, 25.5), (0, 25.5)], colors="grrr", lines=[((0, 1.5), (72, 1.5))])
    low = dict(pts=[(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], colors="rrrr", cooktops=[(ox, oy, ow, oh)])
    res = tc.run(synthetic.shaped(str(tmp_path), [top, low]))
    assert [p.kind for p in res["pieces"] if p.outlets] == ["splash"]
    if upright and said:
        said = dict(left="bottom", right="top")[said.split()[0]] + " end"
    assert loud(res) == (ends_words('1 1/2"', f"the {said}")[0] if said else [])
    if said:
        assert sorted(pictures(res, tmp_path)[1].texts) == sorted(['1 1/2"', "outlet", said])


def test_the_pin_stands_past_the_end_and_past_a_missing_wall_line(tmp_path):
    """The outlet, its arrow and the end's own line stay in sight; the dashes of a missing black line too, and that question's pin covers no outlet."""
    res = splash(tmp_path, [(W - 2.5 - 1.5, 6)])
    big = pictures(res, tmp_path)[0]
    plan, ids = big.drawings[0][1].plan, {i: f for i, f in markup.numbered(res)}
    pins = {f.title: painted.shape(big.pins[res["labels"][i]]) for i, f in ids.items() if i in res["labels"] and res["labels"][i] in big.pins}
    (near,) = [s for t, s in pins.items() if t.startswith("an outlet")]
    (r,), outlet = res["outlet_ends"], res["pieces"][0].outlets[0]["poly"]
    dashes = min(plan.dashes.values(), key=lambda ln: ln.distance(near))
    assert near.bounds[0] > dashes.bounds[2] > W and near.distance(dashes) < 6 * plan.pt and abs(near.centroid.y - r["at"][1]) < near.bounds[3] - near.bounds[1]
    assert all(not s.intersects(outlet) for s in pins.values()) and math.isclose(r["room"], 1.5, abs_tol=1e-6)


def test_the_outlets_words_name_what_is_there(tmp_path):
    """The row lists the outlets and their heights when nothing is wrong, and only what is wrong when something is."""
    good = splash(tmp_path, [(10, 6), (30, 6)])
    assert rows(good) == [("ok", '2, 2 × 2 1/2" × 4"; all 6" above the counter; centres from the left end: 11 1/4", 31 1/4"')]
    both = splash(tmp_path, [(1.5, 6), (30, 6.25)], name="demo - sink splash both")
    assert [m for m, _ in rows(both)] == ["crit", "warn"] and not re.search(r"\d+ × ", str(rows(both)))
