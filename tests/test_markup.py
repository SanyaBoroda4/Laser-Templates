"""Tests for the pictures (checker/markup.py), the finding anchors and the appliance-edge rule. Made-up drawings only."""
import json
import math
import os
import subprocess
import sys

import matplotlib.axes
import matplotlib.figure
import matplotlib.pyplot as plt
import pytest
import shapely
from PIL import Image
from shapely.geometry import Point

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import markup  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

DRAWINGS = [synthetic.vanity, synthetic.kitchen_run, synthetic.island, synthetic.square_corners, synthetic.open_outline,
            synthetic.vanity_return, synthetic.bar_knee_wall, synthetic.island_offset, synthetic.island_skewed,
            synthetic.island_open_side, synthetic.no_area, synthetic.range_end, synthetic.sink_fit, synthetic.seam_top,
            synthetic.stepped_front, synthetic.cutout, synthetic.island_sink, synthetic.kitchen_splash, synthetic.range_pair,
            synthetic.wall_gap, synthetic.wedge_bar, synthetic.hearth, synthetic.surround, synthetic.dropped_line,
            synthetic.raised_bar, synthetic.bar_on_knee_wall, synthetic.l_bar]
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
    (check,) = [f for f in res["findings"] if f.rule == "R5" and f.severity == "CHECK"]
    assert check.at == next(r["point"] for r in res["returns"] if r["black"])   # R5: where the wall ends
    res = tc.run(synthetic.no_area(str(tmp_path)))
    (r3,) = [f for f in res["findings"] if f.rule == "R3" and not f.title.startswith("cut-out setbacks")]
    assert r3.at == pytest.approx((30.0, 13.25))                           # R3: the middle of the sink cabinet box


# ---------------------------------------------------------------------------- the pictures
@pytest.mark.parametrize("make", DRAWINGS)
def test_the_markup_renders_for_every_made_up_drawing(tmp_path, make):
    out = tmp_path / "markup.png"
    markup.markup_sheet(tc.run(make(str(tmp_path))), str(out))
    with Image.open(out) as img:
        assert img.size == (3900, 2250)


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


# ---------------------------------------------------------------------------- R8: fireplace jobs
def test_a_fireplace_markup_shows_the_flat_edge_and_nothing_about_cabinet_lines(tmp_path, monkeypatch):
    seen, real = [], markup.label

    def spy(ax, lay, x, y, text, *a, **k):
        seen.append(text)
        return real(ax, lay, x, y, text, *a, **k)
    monkeypatch.setattr(markup, "label", spy)
    for make in (synthetic.hearth, synthetic.surround):
        markup.markup_sheet(tc.run(make(str(tmp_path))), str(tmp_path / "m.png"))
    assert seen.count('flat 1 1/2"') == 2                    # one on each flat (yellow) stretch of the hearth
    assert not [t for t in seen if "cabinet" in t], seen
    seen.clear()
    markup.markup_sheet(tc.run(synthetic.vanity(str(tmp_path), cabinet_lines=False)), str(tmp_path / "v.png"))
    assert "no cabinet line" in seen                         # a counter still gets it


# ---------------------------------------------------------------------------- R1 steps, R1r raised bars, R0 outlines
def labels_drawn(monkeypatch, res, path):
    seen, real = [], markup.label

    def spy(ax, lay, x, y, text, *a, **k):
        seen.append(text)
        return real(ax, lay, x, y, text, *a, **k)
    monkeypatch.setattr(markup, "label", spy)
    markup.markup_sheet(res, str(path))
    return seen


def test_a_raised_bar_and_its_knee_wall_on_the_markup(tmp_path, monkeypatch):
    res = tc.run(synthetic.raised_bar(str(tmp_path)))
    seen = labels_drawn(monkeypatch, res, tmp_path / "m.png")
    assert 'knee wall 6"' in seen and "no cabinet line" not in seen
    assert '60" top  ·  raised bar' in [t[0] for t in drawn(monkeypatch, res, tmp_path / "n.png")]   # the piece label
    minx, maxx, miny, maxy = markup.extent(res)              # the sheet frames the outline too, not only the pieces
    assert miny == pytest.approx(-16.0)


def test_a_cabinet_line_that_drops_is_labelled_where_it_drops(tmp_path, monkeypatch):
    seen = labels_drawn(monkeypatch, tc.run(synthetic.dropped_line(str(tmp_path))), tmp_path / "m.png")
    assert 'drops to 7/16"' in seen and '1 1/2"' in seen and "no cabinet line" not in seen


# ---------------------------------------------------------------------------- radius notes, overhang marks, the sink, labels
def drawn(monkeypatch, res, path):
    """Every text the markup writes: (text, x, y, colour, size)."""
    texts, real = [], matplotlib.axes.Axes.text

    def spy(self, x, y, s, *a, **k):
        texts.append((s, x, y, k.get("color"), k.get("fontsize")))
        return real(self, x, y, s, *a, **k)
    monkeypatch.setattr(matplotlib.axes.Axes, "text", spy)
    markup.markup_sheet(res, str(path))
    return texts


def notes(texts):
    return [t for t in texts if t[3] == markup.NOTE and t[0].startswith("R ")]      # not the key's swatch


def test_a_radius_note_at_every_rounded_corner_and_none_at_a_square_one(tmp_path, monkeypatch):
    """The shop (2026-12-10): "mark all radiues in every conrner where the it is not squared. SMall notes next to each
    corner". An L with a 1/4" outside corner, a 1/2" inside corner, and square corners at the walls."""
    res = tc.run(synthetic.rounded_l(str(tmp_path)))
    ns = notes(drawn(monkeypatch, res, tmp_path / "m.png"))
    assert sorted(t[0] for t in ns) == ['R 1/2"', 'R 1/4"'] and all(t[4] == 9 for t in ns)
    p = res["pieces"][0]
    for txt, x, y, *_ in ns:                                  # each just off its corner, on the side away from the stone
        c = next(c for c in res["corners"] if not c["square"] and markup.radius_text(c["r"]) == txt)
        assert math.dist((x, y), c["at"]) < 6 and not p.poly.contains(Point(x, y))
    square = [c["at"] for c in res["corners"] if c["square"]]
    assert len(square) == 4 and all(min(math.dist((x, y), q) for _, x, y, *_ in ns) > 6 for q in square)


def test_a_cut_out_gets_a_note_inside_its_opening_at_each_corner(tmp_path, monkeypatch):
    res = tc.run(synthetic.sink_fit(str(tmp_path), corner=1.75))
    ns = [t for t in notes(drawn(monkeypatch, res, tmp_path / "m.png")) if t[0] == 'R 1 3/4"']
    hole = res["pieces"][0].inner_loops[0]["poly"]
    assert len(ns) == 4 and all(hole.contains(Point(x, y)) for _, x, y, *_ in ns)


def test_a_square_corner_that_needs_a_radius_keeps_its_ring_and_gets_no_note(tmp_path, monkeypatch):
    res = tc.run(synthetic.square_corners(str(tmp_path)))
    flagged = [c["at"] for c in res["corners"] if c["verdict"] == "flag"]
    rings, real = [], markup.Circle
    monkeypatch.setattr(markup, "Circle", lambda xy, r, **k: rings.append(xy) or real(xy, r, **k))
    ns = notes(drawn(monkeypatch, res, tmp_path / "m.png"))
    assert flagged and all(any(math.dist(f, q) < 1e-6 for q in rings) for f in flagged)
    assert not [t for t in ns if min(math.dist((t[1], t[2]), f) for f in flagged) < 3]


def test_fireplace_pieces_get_radius_notes_and_an_arch_gets_one(tmp_path, monkeypatch):
    res = tc.run(synthetic.hearth(str(tmp_path), corner=2.0))
    assert [t[0] for t in notes(drawn(monkeypatch, res, tmp_path / "h.png"))] == ['R 2"']
    res = tc.run(synthetic.surround(str(tmp_path), arch=30.0))          # a curve bigger than a corner: one note
    (n,) = notes(drawn(monkeypatch, res, tmp_path / "s.png"))
    assert n[0] == 'R 30"' and n[2] > 53.4 and abs(n[1] - 25.0) < 3      # just above the arch's peak, off the stone


def test_the_overhang_is_an_arrow_to_the_cabinet_line_and_a_boxed_number(tmp_path, monkeypatch):
    """The shop (2026-12-10), on a vanity: "agent did not reflect the overhang"; the number sat on the cabinet line."""
    res = tc.run(synthetic.vanity(str(tmp_path)))                       # 1 1/2" on the front, 3/4" on the right end
    arrows, real = [], markup.FancyArrowPatch
    monkeypatch.setattr(markup, "FancyArrowPatch", lambda a, b, **k: arrows.append((a, b, k.get("color"))) or real(a, b, **k))
    calls, real_label = [], markup.label

    def spy(ax, lay, x, y, text, color, fs, **k):
        calls.append((text, color, fs, k.get("ec"), y))
        return real_label(ax, lay, x, y, text, color, fs, **k)
    monkeypatch.setattr(markup, "label", spy)
    markup.markup_sheet(res, str(tmp_path / "v.png"))
    ((a, b),) = [(a, b) for a, b, col in arrows if col == markup.OH and abs(a[1]) < 1e-6]   # from the front edge (y = 0)
    assert 0 < a[0] < 47.75 and b == pytest.approx((a[0], 1.5))
    front = [c for c in calls if c[:4] == ('1 1/2"', markup.OH, 14, markup.OH) and c[4] > 1.5]
    assert front                                                         # boxed, past the cabinet line, not on it


def test_an_overhang_off_its_standard_is_yellow(tmp_path, monkeypatch):
    """The shop, 2026-12-10: "It can be just highligted in yellow. Normal ovehang greenish"."""
    def marks(path):
        calls, real = {}, markup.label

        def spy(ax, lay, x, y, text, color, fs, **k):
            calls[text] = (color, k.get("ec"), k.get("fc", "white"))
            return real(ax, lay, x, y, text, color, fs, **k)
        with monkeypatch.context() as mp:
            mp.setattr(markup, "label", spy)
            markup.markup_sheet(tc.run(path), str(tmp_path / "m.png"))
        return calls
    off = marks(synthetic.vanity(str(tmp_path), front=0.75, side=1.0))
    assert off['3/4"'] == (markup.OFF_TEXT, markup.OFF_LINE, markup.OFF_BOX) and off['1"'] == (markup.OH, markup.OH, "white")
    texts = [t[0] for t in drawn(monkeypatch, tc.run(synthetic.vanity(str(tmp_path), front=0.75)), tmp_path / "k.png")]
    assert any(t.startswith("yellow: off the standard") for t in texts)                    # the key says what yellow means
    bar = marks(synthetic.vanity(str(tmp_path), front=0.75, name="demo - bar"))               # a bar is not judged: green
    assert bar['3/4"'] == (markup.OH, markup.OH, "white")
    none = marks(synthetic.vanity(str(tmp_path), cabinet_lines=False, name="demo - wet bar"))
    assert "no cabinet line" not in none


def test_a_customers_sink_shows_the_reveal_and_the_lip_used(tmp_path, monkeypatch):
    path = synthetic.sink_fit(str(tmp_path), box=34, cut=27, lip=None)
    assert '1/8" reveal · 1" lip' in labels_drawn(monkeypatch, tc.run(path, "Customer's sink, lip 1 inch."), tmp_path / "a.png")
    assert '1/8" reveal · lip not given' in labels_drawn(monkeypatch, tc.run(path), tmp_path / "b.png")
    shop = labels_drawn(monkeypatch, tc.run(synthetic.no_area(str(tmp_path))), tmp_path / "c.png")   # an EMG sink: nothing
    assert not [t for t in shop if "reveal" in t]


def test_a_narrow_pieces_label_stays_over_it(tmp_path, monkeypatch):
    res = tc.run(synthetic.narrow_bar(str(tmp_path)))
    (lbl,) = [t for t in drawn(monkeypatch, res, tmp_path / "m.png") if t[0].startswith('60" top') and t[4] == 15]
    b = res["pieces"][0].bbox
    assert lbl[0] == '60" top\nraised bar' and b[0] <= lbl[1] <= b[2] and lbl[2] > b[3]


# ---------------------------------------------------------------------------- no text on a line, the email pictures (2026-12-10)
CROWDED = [synthetic.crowded_vanity, synthetic.crowded_l]


def clashes(monkeypatch, draw):
    """What text_clashes finds on every picture `draw` saves, the drawing and the panel beside it (an email picture's)
    alike: per picture, [(text, 'line' or 'text')]."""
    found, real = [], matplotlib.figure.Figure.savefig

    def spy(self, *a, **k):
        found.append([(t.get_text(), kind) for ax in self.axes for t, kind, _ in markup.text_clashes(ax)])
        return real(self, *a, **k)
    with monkeypatch.context() as mp:
        mp.setattr(matplotlib.figure.Figure, "savefig", spy)
        draw()
    return found


def pictures(monkeypatch, res, folder):
    """email_pictures, and what each picture holds: the drawing's texts with their sizes (points), the panel's (texts,
    sizes, and the fill of the box round each F number), its titles, how many axes."""
    seen, now = [], dict(texts=[], panel=[], titles=[])
    text, title, save = matplotlib.axes.Axes.text, matplotlib.figure.Figure.text, matplotlib.figure.Figure.savefig

    def spy_text(self, x, y, s, *a, **k):
        if self.figure.axes.index(self) == 0:
            now["texts"].append((s, k.get("fontsize")))
        else:
            now["panel"].append((s, k.get("fontsize"), (k.get("bbox") or {}).get("fc")))
        return text(self, x, y, s, *a, **k)

    def spy_title(self, x, y, s, *a, **k):
        now["titles"].append(s)
        return title(self, x, y, s, *a, **k)

    def spy_save(self, *a, **k):
        seen.append(dict(now, axes=len(self.axes)))
        now.update(texts=[], panel=[], titles=[])
        return save(self, *a, **k)
    with monkeypatch.context() as mp:
        mp.setattr(matplotlib.axes.Axes, "text", spy_text)
        mp.setattr(matplotlib.figure.Figure, "text", spy_title)
        mp.setattr(matplotlib.figure.Figure, "savefig", spy_save)
        out = markup.email_pictures(res, str(folder))
    return out, seen


def test_the_check_finds_a_text_on_a_line_or_on_a_text_but_not_its_own_leader():
    fig = plt.figure(figsize=(6, 4), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 40)
    ax.plot([0, 60], [20, 20], color="k", lw=1)

    def found():
        return [(t.get_text(), kind) for t, kind, _ in markup.text_clashes(ax)]
    t = ax.text(30, 20, "label", ha="center", va="center", fontsize=12)
    assert found() == [("label", "line")]
    t.set_position((30, 30))
    assert found() == []
    u = ax.text(31, 30, "other", ha="center", va="center", fontsize=12)
    assert found() == [("label", "text")]
    u.remove()
    t.set_gid("t:1")                                          # its leader, tagged with its number, ends in its box
    ax.plot([30, 30], [20, 30], lw=1, gid="l:1")
    assert found() == []
    ax.add_patch(markup.Circle((30, 30), 2, fc="none", ec="k"))     # a ring through it is a line too
    assert found() == [("label", "line")]
    plt.close(fig)


@pytest.mark.parametrize("make", CROWDED + DRAWINGS, ids=lambda f: f.__name__)
def test_no_text_sits_on_a_line_or_on_another_text(tmp_path, monkeypatch, make):
    """The shop (2026-12-10): "figures and text should never overlay with any lines"."""
    res = tc.run(make(str(tmp_path)))
    assert clashes(monkeypatch, lambda: markup.markup_sheet(res, str(tmp_path / "m.png"))) == [[]]
    emails = clashes(monkeypatch, lambda: markup.email_pictures(res, str(tmp_path / "e")))
    assert emails and all(c == [] for c in emails)


def test_a_crowded_sheet_still_shows_every_label(tmp_path, monkeypatch):
    """Nothing is dropped to keep the lines clear: the small vanity with its sink, setbacks, both gaps, every radius."""
    res = tc.run(synthetic.crowded_vanity(str(tmp_path)))
    on_it = drawn(monkeypatch, res, tmp_path / "m.png")
    texts = [t[0] for t in on_it]
    assert texts.count('1/16" gap') == 2 and len(notes(on_it)) == 5
    for v in (res["setbacks"][0]["front"], res["setbacks"][0]["back"]):
        assert tc.setback_short(v) in texts
    assert any(t.startswith("sink cabinet") for t in texts) and '36" top' in texts and '36" x 4" splash' in texts


def test_a_text_sits_inside_no_piece_but_its_own():
    """A piece's label is not written inside another piece, nor inside an outline that is not a piece."""
    fig = plt.figure(figsize=(6, 4), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 40)
    lay = markup.Layout(7.2, bounds=(0, 60, 0, 40), ax=ax)                 # 10 px per drawing inch
    mine, other = shapely.box(2, 2, 20, 20), shapely.box(30, 2, 58, 38)
    lay.shapes += [(mine, "mine"), (other, "other")]
    assert markup.put(ax, lay, (20, 10), "label", "k", 12, near=[(45, 20), (11, 10)]) == (11, 10)
    plt.close(fig)


def test_one_email_picture_per_group_of_tops(tmp_path, monkeypatch):
    """A top with its splashes and what is drawn beside it; tops that face each other across a range stay together."""
    out, seen = pictures(monkeypatch, tc.run(synthetic.two_groups(str(tmp_path))), tmp_path / "e")
    assert [e["pieces"] for e in out] == [['60" top'], ['40" top', '40" top']]         # in reading order
    top, pair = ({s for s, _ in p["texts"]} for p in seen)
    assert '60" x 4" splash' in top and '60" x 4" splash' not in pair                    # a splash goes with its top
    assert any('a 30" range' in s for s in pair) and not any("range" in s for s in top)
    out, (bar,) = pictures(monkeypatch, tc.run(synthetic.raised_bar(str(tmp_path))), tmp_path / "b")
    assert len(out) == 1 and 'knee wall 6"' in {s for s, _ in bar["texts"]}               # the knee wall with its bar
    out, _ = pictures(monkeypatch, tc.run(synthetic.open_outline(str(tmp_path))), tmp_path / "o")
    assert len(out) == 1 and out[0]["findings"]                                          # no closed piece: all of it, once


def test_an_email_picture_is_drawn_for_the_email(tmp_path, monkeypatch):
    """A PNG 1800 px wide: the drawing on the left, every label at least EMAIL_MIN_PT (about 25 px when Gmail on a computer
    shows it 1000 px wide; the shop chose that over a phone's size, 2026-12-10), and its panel on the right, its text at
    least 16 pt (about 18 px there) and its headings bigger. No title."""
    for make in (synthetic.crowded_vanity, synthetic.crowded_l, synthetic.two_groups, synthetic.sink_fit, synthetic.hearth):
        out, seen = pictures(monkeypatch, tc.run(make(str(tmp_path))), tmp_path / make.__name__)
        for e, p in zip(out, seen):
            with Image.open(e["png"]) as img:
                assert img.size == tuple(e["size"]) and img.size[0] == markup.EMAIL_W_PX
            small = [(s, fs) for s, fs in p["texts"] if fs < markup.EMAIL_MIN_PT]
            assert p["texts"] and not small, small
            px = markup.EMAIL_MIN_PT * markup.EMAIL_DPI / 72 * markup.COMPUTER_PX / markup.EMAIL_W_PX
            assert px > 25                                                                    # on a computer
            assert p["axes"] == 2 and p["titles"] == []
            sizes = {s: fs for s, fs, _ in p["panel"]}
            assert min(sizes.values()) >= 16 and sizes["Notes"] > max(fs for s, fs, _ in p["panel"] if s not in ("Notes", "On the drawing"))
            assert not {"Notes", "On the drawing"} & {s for s, _ in p["texts"]}             # the panel is not in the drawing


def test_each_email_picture_carries_only_its_own_groups_markers(tmp_path, monkeypatch):
    res = tc.run(synthetic.two_groups(str(tmp_path)))
    out, seen = pictures(monkeypatch, res, tmp_path / "e")
    marked = [i for i, f in markup.numbered(res) if f.severity in MARKED and f.at is not None]
    assert marked and sorted(i for e in out for i in e["findings"]) == marked             # each marker in one picture, once
    for e, p in zip(out, seen):
        assert sorted(s for s, _ in p["texts"] if s[:1] == "F" and s[1:].isdigit()) == sorted(f"F{i}" for i in e["findings"])
    assert {f.piece for i, f in markup.numbered(res) if i in out[0]["findings"]} == {'60" top'}


def test_an_email_picture_leaves_the_sinks_details_to_the_sheet(tmp_path, monkeypatch):
    """At a phone's text size the cabinet's size, free space, reveal and lip and setbacks do not fit in a sink."""
    res = tc.run(synthetic.sink_fit(str(tmp_path), box=34, cut=27, lip=None), "Customer's sink, lip 1 inch.")
    sheet = [t[0] for t in drawn(monkeypatch, res, tmp_path / "m.png")]
    _, (pic,) = pictures(monkeypatch, res, tmp_path / "e")
    for word in ("sink cabinet", "free", "reveal"):
        assert any(word in s for s in sheet) and not any(word in s for s, _ in pic["texts"])


# ---------------------------------------------------------------------------- landscape (2026-12-10)
def turns(monkeypatch, draw):
    """Every text `draw` writes on the drawing (not the panel beside it): (text, its rotation in degrees)."""
    seen, real = [], matplotlib.axes.Axes.text

    def spy(self, x, y, s, *a, **k):
        if self.figure.axes.index(self) == 0:
            seen.append((s, k.get("rotation", 0) or 0))
        return real(self, x, y, s, *a, **k)
    with monkeypatch.context() as mp:
        mp.setattr(matplotlib.axes.Axes, "text", spy)
        draw()
    return seen


@pytest.mark.parametrize("make", CROWDED + DRAWINGS + [synthetic.narrow_bar, synthetic.standing_bar, synthetic.full_height],
                         ids=lambda f: f.__name__)
def test_every_email_picture_is_wider_than_it_is_tall(tmp_path, make):
    """The shop (2026-12-10): "do in landscape mode so it does seem so long down below"."""
    for e in markup.email_pictures(tc.run(make(str(tmp_path))), str(tmp_path / "e")):
        with Image.open(e["png"]) as img:
            assert img.size == tuple(e["size"]) and img.size[1] < img.size[0], (e["pieces"], img.size)


@pytest.mark.parametrize("wall,deg", [("right", 90), ("left", -90)])
def test_a_tall_group_is_turned_with_its_wall_at_the_top(tmp_path, monkeypatch, wall, deg):
    """A 12" x 60" top drawn standing up is turned a quarter turn before it is drawn (the drawing, not the picture): the
    way that puts its wall at the top. Every text stays upright and none sits on a line or on another text."""
    res = tc.run(synthetic.standing_bar(str(tmp_path), wall=wall))
    before = [p.poly.wkt for p in res["pieces"]] + [f.at for f in res["findings"]]
    out = []
    texts = turns(monkeypatch, lambda: out.extend(markup.email_pictures(res, str(tmp_path / "e"))))
    (e,) = out
    assert e["turned"] == deg and e["size"][0] > 1.8 * e["size"][1]
    assert texts and all(r % 360 == 0 for _, r in texts), texts                        # upright
    assert clashes(monkeypatch, lambda: markup.email_pictures(res, str(tmp_path / "f"))) == [[]]
    assert [p.poly.wkt for p in res["pieces"]] + [f.at for f in res["findings"]] == before    # the check's result is not touched
    wall_side = next(sd for sd in res["pieces"][0].sides if sd.color == "red")
    assert markup.turn(wall_side.normal, deg)[1] > 0.99                                 # turned that way, the wall faces up


def test_a_turned_picture_keeps_its_labels_and_numbers(tmp_path, monkeypatch):
    """The 12" x 60" bar standing up with its knee wall beside it: turned, the same labels and F markers as drawn as it
    stands (its label fits on one line now). An island's side names would no longer be its sides: a turned picture leaves
    them out."""
    res = tc.run(synthetic.narrow_bar(str(tmp_path)))
    turned = [t for t, _ in turns(monkeypatch, lambda: markup.email_pictures(res, str(tmp_path / "t")))]
    monkeypatch.setattr(markup, "TURN_MIN", 1e9)
    upright = [t for t, _ in turns(monkeypatch, lambda: markup.email_pictures(res, str(tmp_path / "u")))]

    def same(texts):
        return sorted(" ".join(t.replace("·", " ").split()) for t in texts if not t.startswith("R "))
    assert same(turned) == same(upright) and '60" top  ·  raised bar' in turned and 'knee wall 6"' in turned
    sty = dict(markup.EMAIL, turned=True)
    res = tc.run(synthetic.island(str(tmp_path)))
    shown = turns(monkeypatch, lambda: markup.email_picture(res, markup.groups(res)[0], [], str(tmp_path / "i.png"), sty))
    assert not any(t.split()[0] in ("left", "right", "top", "bottom") for t, _ in shown if '"' in t)


def test_a_nearly_square_group_stays_as_drawn(tmp_path):
    """An L-shaped kitchen a little taller than wide is not turned: on its side it would be no shorter."""
    g = dict(extent=(0.0, 100.0, 0.0, 120.0), pieces=[])
    assert markup.quarter_turn(g) == 0 and markup.quarter_turn(dict(g, extent=(0.0, 100.0, 0.0, 126.0))) == 90


# ---------------------------------------------------------------------------- the notes beside each picture (2026-12-10)
def badges(p):
    """The F numbers in a picture's panel (the boxes), with their fills."""
    return [(s, fc) for s, fs, fc in p["panel"] if fc and s[:1] == "F" and s[1:].isdigit()]


@pytest.mark.parametrize("make", [synthetic.two_groups, synthetic.crowded_l, synthetic.standing_bar, synthetic.cutout,
                                  synthetic.raised_bar, synthetic.island], ids=lambda f: f.__name__)
def test_every_f_number_on_a_picture_is_in_its_panel_and_only_those(tmp_path, monkeypatch, make):
    """The shop (2026-12-10): "I think we need to see all notes as well on the right in the email". Each F number on the
    picture once, in its marker's colour, with the checklist's words for its row; none from the other pictures."""
    res = tc.run(make(str(tmp_path)))
    out, seen = pictures(monkeypatch, res, tmp_path / "e")
    level = {i: f.severity for i, f in markup.numbered(res)}
    rows = markup.email_rows.drawing_rows(tc.to_dict(res), 1, {})
    for e, p in zip(out, seen):
        marks = sorted(s for s, _ in p["texts"] if s[:1] == "F" and s[1:].isdigit())
        assert marks == sorted(f"F{i}" for i in e["findings"])
        assert sorted(s for s, _ in badges(p)) == marks                                    # the panel: those, and only those
        assert all(fc == markup.SEV[level[int(s[1:])]] for s, fc in badges(p))
        words = " ".join(s for s, fs, fc in p["panel"] if not fc)
        for r in rows:
            if set(r.get("ids", ())) & set(e["findings"]):
                assert r["row"] in words and r["note"].replace("**", "").split()[-1] in words
        if not e["findings"]:
            assert "Nothing to fix here" in words


def panel_words(p):
    """A picture's panel as one line of words (its notes and key items wrap over several lines)."""
    return " ".join(s for s, fs, fc in p["panel"] if not fc)


def test_the_key_lists_only_what_is_drawn_on_the_picture(tmp_path, monkeypatch):
    """The key of each picture, in short words: what is drawn on that picture, not what the sheet might show."""
    _, (top, pair) = pictures(monkeypatch, tc.run(synthetic.two_groups(str(tmp_path))), tmp_path / "g")
    assert "range opening" in panel_words(pair) and "range opening" not in panel_words(top)   # in the second only
    assert all("polish where the wall ends" not in panel_words(p) and "red ring" not in panel_words(p) for p in (top, pair))
    _, (vanity,) = pictures(monkeypatch, tc.run(synthetic.crowded_vanity(str(tmp_path))), tmp_path / "v")
    drawn = [s for s, _ in vanity["texts"]]
    assert drawn.count('1/16"') == 2 and "installation gap, along the red edge" in panel_words(vanity)   # "1/16"", not "1/16" gap"
    assert any(s.startswith("R ") for s in drawn) and 'R 1/4" = corner radius' in panel_words(vanity)
    assert "range opening" not in panel_words(vanity) and "island" not in panel_words(vanity)
    _, (island,) = pictures(monkeypatch, tc.run(synthetic.island(str(tmp_path))), tmp_path / "i")
    assert "island: the overhang on each side" in panel_words(island) and "installation gap" not in panel_words(island)
    assert "Nothing to fix here" in panel_words(island)


def test_notes_that_do_not_fit_end_with_and_n_more(tmp_path, monkeypatch):
    """A made-up group with many findings: the panel's type comes down to 16 pt, then the last notes give way to
    "... and N more in the checklist above". The picture stays landscape and nothing clashes."""
    res = tc.run(synthetic.vanity(str(tmp_path)))
    g = markup.groups(res)[0]
    notes = [([(i, markup.SEV["WARNING"])], "Wall", f'{i}" top, back: a 1/4" bump in 6", not straight by 3/8"') for i in range(1, 25)]
    shown = []
    real = matplotlib.axes.Axes.text

    def spy(self, x, y, s, *a, **k):
        if self.figure.axes.index(self) == 1:
            shown.append((s, k.get("fontsize")))
        return real(self, x, y, s, *a, **k)
    with monkeypatch.context() as mp:
        mp.setattr(matplotlib.axes.Axes, "text", spy)
        found = clashes(mp, lambda: shown.append(("size", markup.email_picture(res, g, [], str(tmp_path / "m.png"), notes=notes))))
    size = shown.pop()[1]
    words = " ".join(s for s, _ in shown)
    kept = [s for s, _ in shown if s[:1] == "F" and s[1:].isdigit()]
    assert 0 < len(kept) < 24 and f"… and {24 - len(kept)} more in the checklist above" in words
    assert words.index("more in the checklist above") < words.index("On the drawing")      # the key stays
    assert min(fs for _, fs in shown) == 16 and size[1] < size[0] and found == [[]]
