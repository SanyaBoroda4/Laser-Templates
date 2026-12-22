"""Tests of the arrows on the sheet (Task 73; the shop, 2026-12-22: "So small arrows next to each cut number is a must"): beside every
step's number the way its tool runs there, the two one label that covers no line and no text; and where a sheet would lose a number by
it, the numbers as before with a small arrow head on each cut. The programs are made up.
"""
import math
import os
import sys

import numpy as np
import pytest
from shapely.geometry import LineString

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
from cnc import picture  # noqa: E402
from test_cnc import blade, run, sheet_texts_ok  # noqa: E402


@pytest.fixture
def sheet(tmp_path):
    """Draws a made-up job's sheet: (the result, its figure, its axes, its Layout)."""
    import matplotlib.pyplot as plt
    figs, n = [], iter(range(99))

    def go(job, ops=None):
        folder = tmp_path / str(next(n))
        folder.mkdir()
        res = run(folder, job, ops)
        fig, ax, lay = picture.draw(res)
        figs.append(fig)
        return res, fig, ax, lay
    yield go
    for fig in figs:
        plt.close(fig)


def points(g) -> tuple:
    """The way an arrow points: from the middle of its tail to its tip; of a head alone, from the middle of its base (its shortest side)."""
    c = list(g.exterior.coords)[:-1]
    if len(c) == 7:                                                              # picture._arrow: a tail corner, ..., the tip, ..., the other one
        base, tip = (c[0], c[6]), c[3]
    else:
        c = list(g.simplify(1e-6).exterior.coords)[:-1]                          # (without the middle of its base)
        assert len(c) == 3
        i = min(range(3), key=lambda k: math.dist(c[k], c[k - 1]))
        base, tip = (c[i], c[i - 1]), c[i - 2]
    return tip[0] - (base[0][0] + base[1][0]) / 2, tip[1] - (base[0][1] + base[1][1]) / 2


def angle(u, v) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / math.hypot(*u) / math.hypot(*v)))))


def arrows_ok(res, ax, lay) -> None:
    """Every number that is drawn has an arrow that points the way its tool runs right there; nothing lies on anything."""
    drawn = {t.get_text() for t in ax.texts}
    for s in res["st"].steps:
        if s.kind == "pierce" or s.n in lay.left_steps:
            continue
        g = lay.step_arrows[s.n]
        assert g is not None and str(s.n) in drawn, s.n
        line, label = LineString(s.pts), lay.step_labels[s.n]
        near = label.distance(line) + max(picture.NEAR_CUT, lay.far) / 2         # where the cut passes right beside the label
        beside = [d for d in np.arange(0.05, line.length, 0.03) if label.distance(line.interpolate(d)) <= near]
        ways = [(b.x - a.x, b.y - a.y) for d in beside for a, b in [(line.interpolate(d - 0.03), line.interpolate(d + 0.03))]]
        assert min(angle(points(g), w) for w in ways if math.hypot(*w) > 1e-9) < 5, s.n
    assert picture.mk.text_clashes(ax) == [] and picture.mk.cut_count(ax) == 0 and lay.crowd["forced"] == 0


@pytest.mark.parametrize("key", sorted(syn.JOBS))
def test_every_number_has_an_arrow_the_way_its_tool_runs(sheet, key):
    res, _, ax, lay = sheet(syn.JOBS[key]())
    arrows_ok(res, ax, lay)
    sheet_texts_ok(res, ax, lay)
    apart = [n for n, g in lay.step_arrows.items() if g is not None and not lay.step_labels[n].buffer(1e-6).contains(g)]
    assert apart == []                                                           # each one label with its number


def test_the_arrow_turns_with_the_cut(sheet):
    job = syn.mitered()
    for turned in (False, True):
        ops = syn.plan(job)
        cut = blade(ops, edge=2)                                                 # the back edge, 30" long
        if turned:
            cut["a"], cut["b"] = cut["b"], cut["a"]
        res, _, ax, lay = sheet(job, ops)
        arrows_ok(res, ax, lay)
        (s,) = [s for s in res["st"].steps if s.op.start == pytest.approx(cut["a"]) and s.kind == "blade"]
        assert angle(points(lay.step_arrows[s.n]), (1.0 if turned else -1.0, 0.0)) < 1


def test_the_number_of_a_short_cut_may_stand_a_little_past_its_end(sheet, monkeypatch):
    """A 3" cut between two others, with no room beside it for its number and an arrow."""
    x = [10.0, 13.0]
    job = syn.Job(name="made-up short cut", slab=syn.scan(60, 40), pieces=[syn.Piece(syn.rect(x[0], 8, 3.0, 24))])
    res, _, ax, lay = sheet(job)
    arrows_ok(res, ax, lay)
    assert lay.left_steps == [] and all(lay.step_labels[s.n].distance(LineString(s.pts)) <= max(picture.NEAR_CUT, lay.far) + 1e-6
                                        for s in res["st"].steps if s.kind != "pierce")
    s = next(s for s in res["st"].steps if s.length < picture.SHORT_RUN)
    spots = picture._number_spots(s, lay, 1.2, 1.0, picture.NEAR_CUT, picture.ARROWS[0])
    past = [p for p in spots if not (min(q[0] for q in s.pts) <= p.x <= max(q[0] for q in s.pts))]
    assert past and all(p.shape.distance(LineString(s.pts)) <= picture.NEAR_CUT + 1e-6 for p in spots)


@pytest.mark.parametrize("key", ["kitchen_l", "niches", "vanity"])
def test_a_sheet_that_would_lose_a_number_has_the_arrow_heads_on_the_cuts(sheet, monkeypatch, key):
    """Where the numbers with their arrows do not all find room, every number is drawn as before, alone, and its arrow is a small head on
    its cut (planted: no arrangement comes out)."""
    monkeypatch.setattr(picture._Numbers, "arrange", lambda self, today: None)
    res, _, ax, lay = sheet(syn.JOBS[key]())
    arrows_ok(res, ax, lay)
    assert lay.left_steps == []
    on = 0
    for s in res["st"].steps:
        if s.kind != "pierce":
            g = lay.step_arrows[s.n]
            assert not lay.step_labels[s.n].contains(g.centroid) and len(g.simplify(1e-6).exterior.coords) == 4, s.n
            on += g.distance(LineString(s.pts)) < 1e-6
    assert on >= 0.8 * len(lay.step_arrows)                                      # on the cut itself; one with no room there stands beside its number


def test_the_legend_says_what_the_arrows_mean_and_the_close_ups_have_none(sheet, tmp_path):
    from cnc import closeups, report
    res, fig, _, _ = sheet(syn.kitchen_l())
    key = [t.get_text() for t in fig.axes[2].texts]
    assert "blade cut; number: its order, arrow: the way the blade runs" in key
    assert "waterjet; arrow: the way it runs; dot: a pierce (its run has the number)" in key
    res, _, _, _ = sheet(syn.strips(gap=0.2))
    import matplotlib.pyplot as plt
    data = report.to_dict(res)
    f = next(f for f in data["findings"] if f["level"] == "CRITICAL")
    cfig, cax, clay, _ = closeups.closeup(data, f)
    try:
        assert closeups.faults(cfig, cax, clay) == []
    finally:
        plt.close(cfig)
