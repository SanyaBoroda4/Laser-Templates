"""Tests of the CNC check against the templater's drawings: the facts of a template, the link by shape, the checks A1,
A6 and A9, the flipped piece, and one area cut in several programs.

Every job here is made up twice from one description: the template (tests/synthetic.py: shaped), read by the template
checker into its facts, and a program that cuts its pieces (tests/cnc_synthetic.py), turned, shifted or mirrored on its
slab. No real file, no network.
"""
import json
import math
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc import areas, cnc_check, layout, link, report, template  # noqa: E402
from cnc.words import just_miter  # noqa: E402
from test_markup import CROWDED, DRAWINGS  # noqa: E402
from test_cnc import sheet_texts_ok  # noqa: E402

FLAGGED = ("CRITICAL", "WARNING", "CHECK")
CMD = os.path.join(ROOT, "cnc", "cnc_check.py")
TEMPLATE_CMD = os.path.join(ROOT, "checker", "template_check.py")


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    """A check that fails must fail the test, not turn into a NOTE."""
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)


# ---------------------------------------------------------------------------------------------------------------------
# the made-up templates: each piece as tests/synthetic.py takes it
# ---------------------------------------------------------------------------------------------------------------------
# an L-shaped kitchen top in the corner of a room: walls along its two outer sides (red), polished along the inside of
# the L and at its two ends. R6 asks for a radius at corners 3 and 5 (outside, green to green) and 4 (the inside corner).
# The sink cabinet stands against the wall under the long leg; the templater drew no sink.
L_TOP = dict(pts=[(0, 0), (96, 0), (96, 60), (70.5, 60), (70.5, 25.5), (0, 25.5)], colors="rrgggg", radius={3: 0.25, 4: 0.5, 5: 0.25},
             boxes=[(20, 0.75, 36, 23.25)])
SINK = (23, 5.9, 30, 16, 1.0)            # the sink the CNC programmer adds in that cabinet: 3" to each panel, 5.9" to the wall
# two more tops of the same kitchen, drawn beside it
RUN = dict(pts=syn.rect(120, 0, 40, 25.5), colors="ggrr", radius={1: 0.5})
END = dict(pts=syn.rect(120, 40, 36, 25.5), colors="grrg", radius={0: 0.25})
# a vanity: wall at the back and on the left, a radius at the front right corner, the templater's own sink in its cabinet
VANITY = dict(pts=syn.rect(0, 0, 60, 22), colors="ggrr", radius={1: 0.25}, boxes=[(12, 1.5, 36, 20.5)], sinks=[(21.5, 4.0, 17, 12.5, 1.75)])
STRIP = dict(pts=syn.rect(0, 30, 60, 4), colors="grrr")
STRIP_END = dict(pts=syn.rect(70, 0, 4, 22), colors="rgrr")
# a vanity in an alcove: walls on three sides, so a true rectangle with no radius anywhere
ALCOVE = dict(pts=syn.rect(0, 0, 60, 22), colors="grrr")


def facts(folder, pieces, black=(), name="demo - kitchen", received=None):
    """The facts of a made-up template, as the template checker writes them (in a folder of its own)."""
    os.makedirs(str(folder), exist_ok=True)
    f = tc.facts(tc.run(synthetic.shaped(str(folder), pieces, black, name)))
    return dict(facts=f, received=received, source=name) if received else f


def move(p, turn=0.0, shift=(0.0, 0.0), mirror=False):
    x, y = (-p[0], p[1]) if mirror else p
    a = math.radians(turn)
    return (x * math.cos(a) - y * math.sin(a) + shift[0], x * math.sin(a) + y * math.cos(a) + shift[1])


def laid(tp, turn=0, at=(10.0, 10.0), mirror=False, radius=None, sinks=None, **kw):
    """The piece of a made-up program that cuts the template piece `tp`: turned, mirrored, and laid with the lower left
    corner of its box at `at`. radius, sinks: in place of the template's own, in the template's corner numbers and
    coordinates: what the CNC programmer changed (a radius added or lost, a sink added)."""
    pts = [move(p, turn, mirror=mirror) for p in tp["pts"]]
    rad = dict(tp.get("radius", {}) if radius is None else radius)
    if mirror:                           # a mirror image runs the other way round: keep it counter-clockwise
        pts = pts[::-1]
        rad = {len(pts) - 1 - i: r for i, r in rad.items()}
    dx, dy = at[0] - min(p[0] for p in pts), at[1] - min(p[1] for p in pts)
    pts = [(x + dx, y + dy) for x, y in pts]
    cuts = []
    for x, y, w, h, r in (tp.get("sinks", ()) if sinks is None else sinks):
        q = [move(c, turn, (dx, dy), mirror) for c in syn.rect(x, y, w, h)]
        x0, y0 = min(c[0] for c in q), min(c[1] for c in q)
        cuts.append(syn.Cutout(x0, y0, max(c[0] for c in q) - x0, max(c[1] for c in q) - y0, r=r))
    return syn.Piece(pts, radius=rad, cutouts=cuts, **kw)


def check(tmp_path, pieces, templates, name="made-up program", slab=(150, 90), so_far=None, named=None, **kw):
    """Writes a made-up program that cuts `pieces` and checks it against the templates (facts)."""
    job = syn.Job(name=name, slab=syn.scan(*slab), pieces=pieces)
    prog, lay = syn.write(str(tmp_path), job, **kw)
    return cnc_check.check(prog, lay, templates=templates, so_far=so_far, named=named)


def found(res, rule, level=None):
    return [f for f in res["findings"] if f.rule == rule and (level is None or f.level == level)]


def flagged(res, *rules):
    return [f for f in res["findings"] if f.level in FLAGGED and (not rules or f.rule in rules)]


def match(res, label="A"):
    return res["st"].by_label(label).match


OURS = ("T1", "T2", "T3", "A1", "A6", "A9")      # the rules of this file


# ---------------------------------------------------------------------------------------------------------------------
# Part 1: the facts of a template
# ---------------------------------------------------------------------------------------------------------------------
def test_the_facts_of_a_template(tmp_path):
    f = facts(tmp_path, [L_TOP, dict(VANITY, pts=syn.rect(120, 0, 60, 22), boxes=[(132, 1.5, 36, 20.5)], sinks=[(141.5, 4.0, 17, 12.5, 1.75)]),
                         dict(STRIP, pts=syn.rect(120, 30, 60, 4))], black=[syn.rect(0, 80, 96, 18)])
    assert f["facts_version"] == tc.FACTS_VERSION and f["checker"] == tc.VERSION
    assert f["job"] == dict(name="demo - kitchen", customer="demo", area="kitchen", type="kitchen", type_guessed=False, type_from="file name")
    assert f["corner_rule"] == dict(min_turn=tc.CORNER_MIN_TURN, max_radius=tc.CORNER_MAX_RADIUS, min_radius=tc.MIN_RADIUS)
    assert json.loads(json.dumps(f)) == f                                    # plain data
    top, vanity, strip = f["pieces"]
    assert (top["kind"], vanity["kind"], strip["kind"]) == ("top", "top", "splash strip")
    assert top["size"] == pytest.approx([96, 60]) and strip["size"] == pytest.approx([60, 4])
    # the outline as drawn: lines and arcs in order round the piece, each with its colour
    assert [s["kind"] for s in top["outline"]].count("arc") == 3 and len(top["outline"]) == 9
    assert {s["color"] for s in top["outline"]} == {"red", "green"}
    for a, b in zip(top["outline"], top["outline"][1:] + top["outline"][:1]):
        assert math.dist(a["p1"], b["p0"]) < 1e-6                            # it chains
    # every corner: where, inside or outside, its radius, the colours of its two edges, and whether R6 asks for a radius
    need = {(round(c["vertex"][0], 3), round(c["vertex"][1], 3)): c for c in top["corners"] if c["needs_radius"]}
    assert sorted(need) == [(0.0, 25.5), (70.5, 25.5), (70.5, 60.0)]
    assert need[(70.5, 25.5)]["stone"] == "inside" and need[(70.5, 25.5)]["radius"] == pytest.approx(0.5)
    assert need[(0.0, 25.5)]["stone"] == "outside" and need[(0.0, 25.5)]["colors"] == ["green", "green"]
    walls = [c for c in top["corners"] if not c["needs_radius"]]
    assert sorted(c["asks"] for c in walls) == ["meets wall", "meets wall", "wall"] and all(c["radius"] == 0 for c in walls)
    assert all(not c["needs_radius"] and c["asks"] == "splash strip" for c in strip["corners"]) and len(strip["corners"]) == 4
    # the sink cabinet with its lines as drawn and the way it faces; the cut-out the templater drew
    (box,) = top["sink_boxes"]
    assert box["color"] == "blue" and len(box["lines"]) == 4 and not box["cooktop"]
    assert box["into"] == pytest.approx([0, -1]) and box["width_front"] == pytest.approx(36)        # the wall is the bottom edge
    assert sorted(min(p[0][0], p[1][0]) for p in box["panels"]) == pytest.approx([20, 56])
    (sink,) = vanity["cutouts"]
    assert sink["kind"] == "sink" and sink["polished"] and sink["colors"] == ["green"]
    assert len(sink["corners"]) == 4 and all(c["needs_radius"] and c["radius"] == pytest.approx(1.75) for c in sink["corners"])
    assert sink["setback"]["back"]["color"] == "red" and sink["setback"]["back"]["min"] == pytest.approx(5.5)
    # the black closed outline
    (black,) = f["black_outlines"]
    assert black["size"] == pytest.approx([96, 18]) and len(black["outline"]) == 4 and black["rect"]


def test_the_facts_come_with_the_template_checkers_own_run(tmp_path):
    path = synthetic.shaped(str(tmp_path), [L_TOP])
    whole = json.loads(subprocess.run([sys.executable, "-I", TEMPLATE_CMD, path, "--json"], capture_output=True, text=True, encoding="utf-8").stdout)
    only = json.loads(subprocess.run([sys.executable, "-I", TEMPLATE_CMD, path, "--facts"], capture_output=True, text=True, encoding="utf-8").stdout)
    assert whole["facts"] == only and only["facts_version"] == tc.FACTS_VERSION
    assert "facts" not in whole["report"]                                    # the report itself says nothing new


def test_a_fault_in_the_facts_never_fails_the_template_check(tmp_path, monkeypatch):
    res = tc.run(synthetic.vanity(str(tmp_path)))
    monkeypatch.setattr(tc, "rect_size", lambda poly: 1 / 0)
    f = tc.to_dict(res)["facts"]
    assert f["facts_version"] == tc.FACTS_VERSION and f["error"].startswith("ZeroDivisionError")
    with pytest.raises(ValueError, match="could not make its facts"):
        template.from_data(f)


@pytest.mark.parametrize("make", CROWDED + DRAWINGS + [synthetic.full_height, synthetic.named_sink, synthetic.hearth, synthetic.surround],
                         ids=lambda f: f.__name__)
def test_r6_has_one_source(tmp_path, make):
    """On every made-up drawing: the corners the facts say need a radius and are drawn square are exactly the corners
    the template checker's own rule R6 warns about. (The replay tool runs the same test on every stored template.)"""
    res = tc.run(make(str(tmp_path)))
    f = tc.facts(res)
    warned = sorted((round(x.at[0], 3), round(x.at[1], 3)) for x in res["findings"] if x.rule == "R6" and x.severity == "WARNING")
    square = sorted((round(c["at"][0], 3), round(c["at"][1], 3)) for p in f["pieces"]
                    for c in p["corners"] + [c for cut in p["cutouts"] for c in cut["corners"]] if c["needs_radius"] and c["square"])
    assert square == warned
    for p in f["pieces"]:                # a corner with a radius where one is needed is no warning, and is still "needed"
        for c in p["corners"]:
            assert c["needs_radius"] == (c["asks"] == "flag" and c["r6"] != "not judged")


def test_a_template_is_read_in_three_forms_and_an_odd_one_is_left_out(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    (tmp_path / "store").mkdir()
    (tmp_path / "store" / "a.json").write_text(json.dumps(f), encoding="utf-8")                                     # the facts
    (tmp_path / "store" / "b.json").write_text(json.dumps(dict(version="0.32", facts=f, report="...")), encoding="utf-8")   # --json
    (tmp_path / "store" / "c.json").write_text(json.dumps(dict(facts=f, received="2026-01-04 10:00", source="mail")), encoding="utf-8")
    (tmp_path / "store" / "d.json").write_text(json.dumps(dict(f, facts_version=99)), encoding="utf-8")
    (tmp_path / "store" / "e.json").write_text("not json", encoding="utf-8")
    st = template.load([str(tmp_path / "store")])
    assert len(st) == 3 and [t.received for t in st.templates] == [None, None, "2026-01-04 10:00"]
    assert [s for s, _ in st.problems] == ["d.json", "e.json"] and "facts version 99" in st.problems[0][1]
    assert [p.name for p in st.near(3327.7)] == ['top 96" × 60"'] * 3 and st.near(3400.0) == []      # found by its area, within 1%


# ---------------------------------------------------------------------------------------------------------------------
# Part 2: the link
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("turn", [0, 90, 180, 270])
def test_a_piece_is_found_in_its_template_however_it_is_turned(tmp_path, turn):
    f = facts(tmp_path / "t", [L_TOP, RUN, END])
    res = check(tmp_path, [laid(L_TOP, turn, sinks=[SINK])], [f])
    m = match(res)
    assert m.template.name == "demo - kitchen" and m.piece.name == 'top 96" × 60"'
    assert m.fit < 0.001 and not m.flipped and len(m.ways) == 1 and m.way.turn == pytest.approx(turn)
    assert flagged(res, "T1", "T2") == []
    line = next(ln for ln in report.text(res).splitlines() if ln.startswith("  A   top"))
    assert line == f'  A   top 96" × 60" of "demo - kitchen"  ·  turned {turn}°  ·  fits within 0.001"'
    d = report.to_dict(res)
    assert d["pieces"][0]["template"]["template"] == "demo - kitchen" and d["pieces"][0]["template"]["turn"] == pytest.approx(turn)
    assert d["templates"] == dict(stored=1, given=1, not_read=[])


def test_a_piece_turned_by_any_angle_is_found(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    res = check(tmp_path, [laid(L_TOP, 37.5, at=(20.0, 12.0))], [f], slab=(170, 130))
    m = match(res)
    assert m.fit < 0.001 and not m.flipped and m.way.turn == pytest.approx(37.5, abs=0.05)


def test_a_mirrored_piece_is_flipped(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    res = check(tmp_path, [laid(L_TOP, mirror=True, sinks=[SINK])], [f])
    (c,) = found(res, "T2")
    assert c.level == "CRITICAL" and c.piece == "A"
    assert c.title == 'Piece A (96" × 60") is flipped compared with the templater\'s template: it fits top 96" × 60" of "demo - kitchen" only turned over.'
    assert "the right way up it does not fit" in c.lines[0] and c.numbers["direct_fit"] is None
    assert match(res).flipped and "FLIPPED" in next(ln for ln in report.text(res).splitlines() if ln.startswith("  A   top"))
    assert found(check(tmp_path, [laid(L_TOP, sinks=[SINK])], [f]), "T2") == []          # the clean twin


def test_a_true_rectangle_is_put_the_right_way_round_by_its_cut_out(tmp_path):
    """The outline fits four ways (as drawn, turned half round, and both mirrored). The templater's sink is off centre,
    so only one of them lays it on the sink of the layout."""
    tp = dict(ALCOVE, boxes=[(4, 1.5, 36, 20.5)], sinks=[(10, 4.0, 17, 12.5, 1.75)])
    f = facts(tmp_path / "t", [tp], name="demo - vanity")
    res = check(tmp_path, [laid(tp, 180)], [f])
    m = match(res)
    assert len(m.ways) == 1 and m.settled == "cut-outs" and not m.flipped and m.way.turn == pytest.approx(180)
    assert flagged(res, *OURS) == [] and len(found(res, "A1", "INFO")) == 1
    # the same piece mirrored: the templater's sink lands on the layout's only with the piece turned over
    res = check(tmp_path, [laid(tp, mirror=True)], [f])
    (c,) = found(res, "T2", "CRITICAL")
    assert match(res).flipped and match(res).settled == "cut-outs"
    assert c.lines[0] == ("The outline fits both ways round. The templater's cut-outs land on the cut-outs of the layout only with the "
                          "piece turned over.")


def test_a_true_rectangle_with_nothing_to_tell_the_ways_apart_is_not_judged(tmp_path):
    """The sink cabinet is in the middle of the top and the templater drew no sink: the sink the CNC programmer added
    lies in the cabinet whichever way round the piece is taken. The check says so, and judges no distance."""
    tp = dict(ALCOVE, boxes=[(12, 2.0, 36, 18.0)])
    f = facts(tmp_path / "t", [tp], name="demo - vanity")
    res = check(tmp_path, [laid(tp, sinks=[(21.5, 4.0, 17, 12.5, 1.75)])], [f])        # 5 1/2" to one long edge, 4" to the other
    m = match(res)
    assert len(m.ways) == 4 and not m.flipped and m.settled == ""
    (t1,) = [x for x in found(res, "T1", "INFO") if x.piece == "A"]
    assert "in 4 ways" in t1.title and "nothing settles which" in t1.title
    (a1,) = found(res, "A1")
    assert a1.level == "INFO" and a1.title.startswith("The cut-outs of piece A are not judged against the cabinet and the wall")
    assert flagged(res, *OURS) == []
    assert "fits in 4 ways, nothing settles which" in report.text(res)


def test_ways_that_make_no_difference_are_judged(tmp_path):
    """The sink sits in the middle of the cabinet from side to side: the piece fits as drawn and mirrored, and both
    ways give the same distances. They are reported."""
    tp = dict(ALCOVE, boxes=[(12, 1.5, 36, 20.5)], sinks=[(21.5, 4.0, 17, 12.5, 1.75)])
    f = facts(tmp_path / "t", [tp], name="demo - vanity")
    res = check(tmp_path, [laid(tp)], [f])
    m = match(res)
    assert len(m.ways) == 2 and [w.flipped for w in m.ways] == [False, True] and not m.flipped
    (a1,) = found(res, "A1")
    assert a1.level == "INFO" and a1.numbers["wall"] == pytest.approx(5.5) and a1.numbers["panels"] == pytest.approx([9.5, 9.5])


def test_a_strip_is_linked_only_with_a_sibling_or_the_customers_name(tmp_path):
    f = facts(tmp_path / "t", [VANITY, STRIP, STRIP_END], name="demo - master")
    strip = laid(STRIP, at=(10.0, 40.0))
    # alone in a program whose name does not say whose it is: a 60" x 4" strip could be anybody's
    res = check(tmp_path, [strip], [f], name="made-up strips")
    assert match(res) is None and "no template of this shape is stored" in report.text(res)
    # the customer's name in the program's name
    res = check(tmp_path, [strip], [f], name="3001 Demo strips")
    assert match(res).piece.name == 'splash strip 60" × 4"'
    # or another piece of the program that is of that template
    res = check(tmp_path, [laid(VANITY), strip], [f], name="made-up vanity")
    assert match(res, "A").piece.name == 'top 60" × 22"' and match(res, "B").piece.name == 'splash strip 60" × 4"'
    assert flagged(res, *OURS) == []
    (never,) = [x for x in found(res, "A9") if x.piece == "B"]
    assert never.title == "Piece B: corners not checked: a splash strip is drawn as a plain rectangle."
    assert never.lines == ['Piece B is splash strip 60" × 4" of "demo - master".']
    # two strips of one program: one line for both
    res = check(tmp_path, [laid(VANITY), strip, laid(STRIP_END, at=(75.0, 10.0))], [f], name="made-up vanity")
    assert "Pieces B and C: corners not checked: a splash strip is drawn as a plain rectangle." in [x.title for x in found(res, "A9")]


def test_a_technical_seam_by_the_template_one_top_cut_in_two(tmp_path):
    """Task 70 (the shop, 2026-12-18: a technical seam is "programmed when blade or waterjet just make one piece seamed"):
    two pieces one blade apart, the waterjet along one's edge only, so a strip stays on the other's edge (Task 64). When
    the templater drew them as one top (their union, with the gap or without it, is his piece), they are a technical seam:
    no strip, no pieces-too-close, one INFO line. When he drew two pieces (a case like the shop's Job T: two of his
    pieces side by side), the strip stays a WARNING."""
    one = dict(pts=syn.rect(0, 0, 22.3225, 4), colors="grgg")                 # 10 5/8" + the blade + 11 9/16", 4" deep
    two = [dict(pts=syn.rect(0, 0, 10.625, 4), colors="grgr"), dict(pts=syn.rect(20, 0, 11.5625, 4), colors="grrg")]
    left = syn.Piece(syn.rect(40, 10, 10.625, 4), jet_edges=(1,))
    right = syn.Piece(syn.rect(50.76, 10, 11.5625, 4), jet_edges=(3,))
    for name, pieces, seam in (("one top", [one], True), ("two tops", two, False)):
        f = facts(tmp_path / name, pieces, name=f"demo - {name}")
        job = syn.Job(name="3001 Demo niches", slab=syn.scan(80, 34), pieces=[left, right])
        ops = syn.plan(job)
        ops.remove([o for o in ops if o["kind"] == "jet" and o["piece"] == 1 and o["cutout"] is None][0])
        prog, lay = syn.write(str(tmp_path / name), job, ops=ops)
        res = cnc_check.check(prog, lay, templates=[f])
        strips = [x for x in found(res, "S6", "WARNING") if x.topic == "Strip left"]
        seams = [x for x in found(res, "S6", "INFO") if x.numbers.get("kind") == "seam"]
        if seam:
            assert strips == [] and len(seams) == 1 and seams[0].numbers["how"] == "template"
            assert seams[0].title == 'Seam: A | B (technical seam, 4").' and not flagged(res, "A3")
        else:
            assert len(strips) == 1 and seams == []


def test_a_piece_of_another_job_is_linked_to_its_own_template(tmp_path):
    kitchen = facts(tmp_path / "t1", [L_TOP, RUN], name="demo - kitchen")
    other = facts(tmp_path / "t2", [VANITY], name="jane roe - master")
    res = check(tmp_path, [laid(RUN, at=(10.0, 10.0)), laid(VANITY, at=(10.0, 45.0))], [kitchen, other], name="Demo kitchen slab 2")
    by = {r.label: r.match.template.name for r in res["st"].pieces}
    assert sorted(by.values()) == ["demo - kitchen", "jane roe - master"]
    text = report.text(res)
    assert "demo - kitchen: this program cuts 1 of the 2 tops. 1 is not programmed yet." in text
    assert "jane roe - master: this program cuts 1 of the 1 top. Every piece of this template is now in a program." in text


def test_no_template_of_this_shape(tmp_path):
    f = facts(tmp_path / "t", [RUN])
    res = check(tmp_path, [laid(VANITY)], [f])
    assert match(res) is None and flagged(res, *OURS) == []
    assert [x.title for x in found(res, "T1")] == ["No outline of the layout is in the stored templates (1 template): no template of this shape is stored."]
    assert [x.title for x in found(res, "A1")] == ["Cut-out A1 is not judged against a cabinet or a wall: no template of its piece's shape is stored."]
    assert [x.title for x in found(res, "A9")] == ["Corners by the CNC programmer's marks, X an exposed edge: A no corner between two exposed edges."]
    assert "  A   no template of this shape is stored" in report.text(res)
    # with no templates given at all the check says that, once
    res = check(tmp_path, [laid(VANITY)], None)
    assert [x.title for x in found(res, "T1")] == ["No stored templates were given to this check: the pieces were not looked up in the "
                                                    "templater's drawings. A1 did not run, the corners are read from the CNC programmer's marks, "
                                                    "and a tall splash is known only by its label."]
    assert found(res, "A1") == [] and flagged(res, "A9") == [] and report.to_dict(res)["templates"] is None


def test_of_several_templates_the_sibling_then_the_newest(tmp_path):
    """The templater sent the kitchen twice (the second with another top beside it), so the L top fits both."""
    old = facts(tmp_path / "t1", [L_TOP], name="demo - kitchen", received="2026-01-02 08:00")
    new = facts(tmp_path / "t2", [L_TOP, RUN], name="demo - kitchen new", received="2026-01-04 08:00")
    res = check(tmp_path, [laid(L_TOP, sinks=[SINK])], [old, new])
    m = match(res)
    assert m.template.name == "demo - kitchen new" and m.also == ["demo - kitchen"]                # the newest
    assert 'also fits "demo - kitchen"' in report.text(res)
    twin = facts(tmp_path / "t3", [L_TOP, END], name="demo - kitchen first", received="2026-01-01 08:00")
    res = check(tmp_path, [laid(L_TOP, sinks=[SINK]), laid(END, at=(112.0, 10.0))], [old, new, twin])
    assert match(res, "A").template.name == "demo - kitchen first"                                # the one its sibling matched
    assert sorted(match(res, "A").also) == ["demo - kitchen", "demo - kitchen new"]


def test_a_template_piece_twice_in_one_program_is_asked_about(tmp_path):
    f = facts(tmp_path / "t", [RUN, END])
    res = check(tmp_path, [laid(RUN, at=(10.0, 10.0)), laid(RUN, at=(10.0, 45.0))], [f])
    (c,) = flagged(res, "T1")
    assert c.level == "CHECK" and "a second time" in c.title and "the template has one piece of this shape" in c.title
    assert flagged(check(tmp_path, [laid(RUN, at=(10.0, 10.0)), laid(END, at=(10.0, 45.0))], [f]), "T1") == []


def test_a_radius_the_programmer_added_does_not_break_the_link(tmp_path):
    square = dict(L_TOP, radius={})                                          # the templater drew every corner square
    f = facts(tmp_path / "t", [square])
    res = check(tmp_path, [laid(square, radius={3: 0.25, 4: 0.5, 5: 0.25}, sinks=[SINK])], [f])
    assert match(res).fit < 0.002 and len(match(res).ways) == 1


def test_the_fit_of_two_outlines():
    from shapely import affinity
    from shapely.geometry import Polygon
    a = Polygon([(0, 0), (96, 0), (96, 60), (70.5, 60), (70.5, 25.5), (0, 25.5)])
    b = affinity.translate(affinity.rotate(a, 33.0, origin=(0, 0)), 40.0, -7.0)
    (w,) = link.ways(a, b)
    assert w.fit < 1e-6 and not w.flipped and w.turn == pytest.approx(33.0)
    assert w.pt((96, 60)) == pytest.approx(list(b.exterior.coords)[2])
    (w,) = link.ways(a, affinity.scale(b, xfact=-1, origin=(0, 0)))
    assert w.flipped and w.fit < 1e-6
    assert link.ways(a, affinity.scale(a, xfact=1.01, yfact=1.0)) == []      # 1" longer: not the same piece
    square = Polygon([(0, 0), (30, 0), (30, 30), (0, 30)])
    assert len(link.ways(square, affinity.rotate(square, 12.0))) == 8        # a square fits eight ways
    hexagon = Polygon([(20 * math.cos(math.radians(60 * k)), 20 * math.sin(math.radians(60 * k))) for k in range(6)])
    assert len(link.ways(hexagon, affinity.rotate(hexagon, 20.0))) >= 1      # no single smallest rectangle: found by its profile


# ---------------------------------------------------------------------------------------------------------------------
# Part 3: A1, the sink cut-out against the cabinet and the back wall
# ---------------------------------------------------------------------------------------------------------------------
def kitchen_sink(tmp_path, x=23.0, wall=5.9, turn=0):
    f = facts(tmp_path / "t", [L_TOP])
    return check(tmp_path, [laid(L_TOP, turn, sinks=[(x, wall, 30, 16, 1.0)])], [f])


@pytest.mark.parametrize("turn", [0, 90])
def test_a1_a_kitchen_sink_with_room_all_round(tmp_path, turn):
    res = kitchen_sink(tmp_path, turn=turn)
    (a1,) = found(res, "A1")
    assert a1.level == "INFO" and a1.piece == "A1"
    n = a1.numbers
    assert n["room"] == "kitchen" and n["panels"] == pytest.approx([3.0, 3.0]) and n["wall"] == pytest.approx(5.9)
    assert n["front"] == pytest.approx(3.6) and n["width"] == pytest.approx([36, 36]) and n["ends"] == pytest.approx([5.9, 5.9])
    assert n["behind"] is None and n["allowance"] == 0.0
    size = '30" × 16"' if turn == 0 else '16" × 30"'
    assert a1.title == (f'Cut-out A1 ({size}), a sink added by the CNC programmer in the sink cabinet the templater drew, kitchen: 3" and 3" to the '
                        'cabinet panels (limit 2 1/8"); 5 7/8" to the back wall (limit 5 1/2", kitchen, a stone splash assumed); 3 5/8" to the '
                        'front edge; cabinet 36" between the panels.')
    assert a1.lines[1:5] == [
        'The sink\'s room to the panel: 1/8" reveal + 1" lip (both assumed) and 1" for the anchors: 2 1/8".',
        "To the red edge behind it in the templater's drawing: 5 7/8\" (5.9) at the closest point.",
        'Nothing says what goes on the wall: a stone splash 1 1/4" thick is assumed, so 5 1/2". With tile 4 3/4" would do.',
        'With a stone splash assumed on the wall, 4 5/8" is left for the faucet.']


@pytest.mark.parametrize("gap,size,left", [(1.9, '1 7/8"', '25/32"'), (2.0625, '2 1/16"', '15/16"'), (2.08, '2 1/16"', '31/32"'), (2.1, '2 1/8"', None),
                                           (2.125, '2 1/8"', None)])
def test_a1_a_kitchen_sink_close_to_a_cabinet_panel(tmp_path, gap, size, left):
    """The shop, 2026-12-26: "if the distance between the panel and start sink cut out is less than 2 1/8" then it may not enough space for
    installers to install anchors": the stone over the sink (1/8" when the templater drew no sink line), the lip (1" when he gave none) and 1" for
    the anchors. To 2026-12-26 it was 2". The number as it is shown, to 1/16", decides."""
    res = kitchen_sink(tmp_path, x=20.0 + gap)
    c = found(res, "A1", "CRITICAL")
    assert len(c) == (1 if left else 0) and not found(res, "A1", "WARNING")
    if left:
        assert c[0].title == (f'Sink A1 is {size} from the right panel of the sink cabinet: it needs 2 1/8": 1/8" reveal + 1" lip (both assumed) + 1" for the '
                              f'anchors. The templater gave no lip, so the usual 1" is taken: the lip ends {left} from the panel. If it sits on its base, '
                              '1 1/8" is enough. Check the sink and the cabinet before cutting.')
        n = c[0].numbers
        assert n["panels"] == pytest.approx([gap, 6 - gap]) and n["anchors"] == pytest.approx(gap - 1.125, abs=1e-3)
        assert (n["lip"], n["lip_given"], n["over"], n["need"], n["held"], n["limit"], n["side"]) == (1.0, False, 0.125, 2.125, None, 1.0, "right")
        assert c[0].piece == "A1"                                                              # seen from the front: the wall is at y = 0
        assert c[0].lines[1] == 'The sink\'s room to the panel: 1/8" reveal + 1" lip (both assumed) and 1" for the anchors: 2 1/8".'


@pytest.mark.parametrize("wall,size", [(5.4375, '5 7/16"'), (5.46, '5 7/16"'), (5.48, None), (5.5, None), (5.85, None)])
def test_a1_a_kitchen_sink_close_to_the_back_wall(tmp_path, wall, size):
    """The shop, 2026-12-26: 5 1/2" with a stone splash (5 3/4" since 2026-12-14); nothing says what goes on the wall here, so a stone splash is
    assumed and said."""
    res = kitchen_sink(tmp_path, wall=wall)
    w = found(res, "A1", "WARNING")
    assert len(w) == (1 if size else 0)
    if size:
        assert w[0].title == f'Cut-out A1 (30" × 16") is {size} from the back wall: under 5 1/2" (kitchen, a stone splash assumed).'
        assert w[0].numbers["wall"] == pytest.approx(wall) and w[0].numbers["limit"] == 5.5
        assert w[0].lines[1:3] == ['Nothing says what goes on the wall: a stone splash 1 1/4" thick is assumed, so 5 1/2". With tile 4 3/4" would do.',
                                   'With a stone splash assumed on the wall, 4 3/16" is left for the faucet.']


@pytest.mark.parametrize("wall,warned", [(4.9, True), (5.1, False)])
def test_a1_a_vanity_sink_close_to_the_back_wall(tmp_path, wall, warned):
    tp = dict(VANITY, sinks=[(21.5, 22 - wall - 12.5, 17, 12.5, 1.75)])
    f = facts(tmp_path / "t", [tp], name="demo - master")
    res = check(tmp_path, [laid(tp)], [f])
    w = found(res, "A1", "WARNING")
    assert len(w) == (1 if warned else 0)
    (info,) = found(res, "A1", "INFO")
    assert info.numbers["room"] == "vanity" and info.numbers["wall"] == pytest.approx(wall) and "a sink drawn by the templater, vanity" in info.title
    if warned:
        assert w[0].title == 'Cut-out A1 (17" × 12 1/2") is 4 7/8" from the back wall: under 5" (vanity).'


def test_a1_a_vanitys_panel_gap_is_reported_and_not_judged(tmp_path):
    tp = dict(VANITY, boxes=[(20.5, 1.5, 19, 20.5)])                         # 1" from the sink to each panel
    f = facts(tmp_path / "t", [tp], name="demo - master")
    res = check(tmp_path, [laid(tp)], [f])
    assert flagged(res, "A1") == []
    (info,) = found(res, "A1", "INFO")
    assert info.numbers["panels"] == pytest.approx([1.0, 1.0]) and "1\" and 1\" to the cabinet panels (a vanity's are not judged)" in info.title
    # the same sink and cabinet in a kitchen: no room for the anchors; its 5 1/2" to the wall is enough since 2026-12-26
    f = facts(tmp_path / "t2", [tp], name="demo - kitchen")
    kitchen = check(tmp_path, [laid(tp)], [f])
    assert found(kitchen, "A1", "WARNING") == []
    (c,) = found(kitchen, "A1", "CRITICAL")
    assert "the lip reaches 1/8\" past the panel" in c.title


def test_a1_the_room_is_told_from_the_depth_when_the_template_names_none(tmp_path):
    tp = dict(VANITY, sinks=[(21.5, 4.8, 17, 12.5, 1.75)])                   # 4.7" to the wall
    f = facts(tmp_path / "t", [tp], name="demo")
    assert f["job"]["type"] is None
    res = check(tmp_path, [laid(tp)], [f])
    (w,) = found(res, "A1", "WARNING")
    assert "(vanity)" in w.title
    (info,) = found(res, "A1", "INFO")
    assert info.lines[-1].endswith('the template names no kind of room; the piece is 22" deep, so it is judged as a vanity.')
    # a laundry has the kitchen's overhang (Task 82), and its sink is judged as before: by the depth
    f = facts(tmp_path / "t2", [tp], name="demo - laundry")
    laundry = check(tmp_path, [laid(tp)], [f])
    assert f["job"]["type"] == "laundry" and [(x.level, x.title) for x in found(laundry, "A1")] == [(x.level, x.title) for x in found(res, "A1")]
    (info,) = found(laundry, "A1", "INFO")
    assert info.lines[-1].endswith('the template names a laundry job; the piece is 22" deep, so it is judged as a vanity.')


def test_a1_an_island_sink_has_no_wall_behind_it(tmp_path):
    tp = dict(pts=syn.rect(0, 0, 80, 40), colors="gggg", radius={0: 0.5, 1: 0.5, 2: 0.5, 3: 0.5}, boxes=[(22, 8, 36, 24)],
              lines=[((1.5, 1.5), (78.5, 1.5)), ((78.5, 1.5), (78.5, 38.5)), ((78.5, 38.5), (1.5, 38.5)), ((1.5, 38.5), (1.5, 1.5))])
    f = facts(tmp_path / "t", [tp], name="demo - island")
    assert f["pieces"][0]["island"] and f["job"]["type"] == "kitchen"
    res = check(tmp_path, [laid(tp, sinks=[(25, 12, 30, 16, 1.0)])], [f])
    (info,) = found(res, "A1")
    assert info.level == "INFO" and info.numbers["wall"] is None and info.numbers["panels"] == pytest.approx([3.0, 3.0], abs=1e-4)
    assert "no wall behind it (no red edge), so the back is not judged" in info.title


def test_a1_a_cooktop_is_not_checked(tmp_path):
    tp = dict(pts=syn.rect(0, 0, 60, 25.5), colors="ggrr", radius={1: 0.25}, cooktops=[(15, 1.0, 30, 20.5)])      # 4" to the wall
    f = facts(tmp_path / "t", [tp])
    assert f["pieces"][0]["cutouts"][0]["kind"] == "cooktop"
    res = check(tmp_path, [laid(tp, sinks=[(15, 1.0, 30, 20.5, 0.0)])], [f])
    (info,) = found(res, "A1")
    assert info.level == "INFO" and info.title == 'Cut-out A1 (30" × 20 1/2") is the cooktop\'s cut-out (drawn red): not checked against the cabinet or the wall.'
    assert flagged(res, "A1", "A9") == []                                    # and no radius is asked on it


def test_a10_a_drawn_cut_out_the_layout_lacks_and_one_it_adds_are_warnings_now(tmp_path):
    """Task 46: what A1 asked as two CHECKs is A10's, as WARNINGs, on every piece found in a template."""
    f = facts(tmp_path / "t", [VANITY], name="demo - master")
    res = check(tmp_path, [laid(VANITY, sinks=[])], [f])                     # the templater's sink is not in the layout
    assert flagged(res, "A1") == []
    (c,) = flagged(res, "A10")
    assert c.level == "WARNING" and c.title == ('The templater drew sink cut-out 1 (17" × 12 1/2", centre 30" from the left end) on piece A; '
                                                'the program has no cut-out there: will it be cut on site?')
    res = check(tmp_path, [laid(VANITY, sinks=[(21.5, 4.0, 17, 12.5, 1.75), (51, 6, 6, 8, 1.0)])], [f])           # and one more, outside the cabinet
    (c,) = flagged(res, "A10")
    assert c.level == "WARNING" and c.piece == "A2" and c.title.startswith('Cut-out A2 (6" × 8") on piece A is not in the templater\'s drawing')
    (line,) = [x for x in found(res, "A10") if x.level == "INFO"]
    assert line.title == ('Cut-outs on piece A (top 60" × 22"): 1 of 1 as the templater drew it, 1 cut-out added.')
    assert line.numbers["notes"] == 0 and not line.numbers["ok"]


# ---------------------------------------------------------------------------------------------------------------------
# A10: the outlets as the templater drew them, and his notes about them (Task 46)
# ---------------------------------------------------------------------------------------------------------------------
OUTLETS = [(6.75, 7.0), (22.75, 7.0), (43.0, 7.0), (52.75, 7.0)]            # lower left corners; outlet 3 is the wide one
SPLASH = dict(pts=syn.rect(0, 0, 60, 18), colors="rrrg",
              cooktops=[(x, y, 4.3125 if k == 2 else 2.5, 4.0) for k, (x, y) in enumerate(OUTLETS)])
LEFT_OUT = dict(piece=None, piece_id=None, cutout=None, name=None, action="left out of the drawing",
                where="framed red at the far left, next to the corner", quote="Ignored red outlet in the drawing.", photo="P2", scope="email")
NOT_TO_CUT = dict(piece="60\" × 18\" splash", piece_id="p1", cutout="p1c1", name="outlet 1", action="do not cut", where="",
                  quote="Leave the left outlet out.", photo=None)


def outlets(skip=(), extra=(), shift=None):
    """The program's cut-outs for SPLASH: its outlets as drawn, but `skip` (by number from 1), plus `extra` ones, one
    moved by `shift` = (number, dx)."""
    out = []
    for k, (x, y, w, h) in enumerate(SPLASH["cooktops"], 1):
        if k in skip:
            continue
        if shift and shift[0] == k:
            x += shift[1]
        out.append((x, y, w, h, 0.0))
    return out + [(x, y, 2.5, 4.0, 0.0) for x, y in extra]


def splash_check(tmp_path, notes=(), **kw):
    f = facts(tmp_path / "t", [SPLASH], name="demo - sink splash")
    tpl = dict(facts=f, source="demo", cutout_notes=list(notes))
    return check(tmp_path, [laid(SPLASH, sinks=outlets(**kw))], [tpl])


def a10_line(res, piece="A"):
    """A10's line of one piece (INFO)."""
    (line,) = [x for x in found(res, "A10") if x.level == "INFO" and x.piece == piece]
    return line


def email_line(res):
    """A10's one line of the program about the templater's notes of the whole email (Task 50)."""
    (line,) = [x for x in found(res, "A10") if x.level == "INFO" and x.numbers.get("scope") == "email"]
    return line


def test_a10_every_outlet_as_drawn_and_nothing_added_with_his_note(tmp_path):
    res = splash_check(tmp_path, [LEFT_OUT])
    assert flagged(res, "A10") == []
    line = a10_line(res)
    assert line.title == 'Outlets on piece A (full-height splash 60" × 18"): 4 of 4 as the templater drew them, nothing added.'
    assert line.numbers["notes"] == 0 and line.numbers["wide"] == 1 and line.numbers["ok"] and line.numbers["as_drawn"] == 4
    assert [c["name"] for c in line.numbers["cutouts"]] == ["outlet 1", "outlet 2", "outlet 3", "outlet 4"]
    assert line.lines[0] == "outlet 1: as drawn."
    every = email_line(res)
    assert every.title == ('The templater left one box out of the drawing on purpose ("Ignored red outlet in the drawing."): '
                           'nothing added on A.')
    assert every.piece == "" and every.at is None and every.numbers["ok"] and every.numbers["pieces"] == ["A"]
    assert every.lines[0] == ('The templater\'s note of the whole email: "Ignored red outlet in the drawing." (left out of the drawing, '
                              'framed red at the far left, next to the corner, P2).')
    assert found(res, "A10").index(every) < found(res, "A10").index(line)       # the program's line first


def test_a10_an_outlet_added_where_he_left_a_box_out_on_purpose_is_critical(tmp_path):
    res = splash_check(tmp_path, [LEFT_OUT], extra=[(1.5, 11.0)])            # a fifth, near the far left
    (c,) = flagged(res, "A10")
    assert c.level == "CRITICAL" and c.title == ('Cut-out A1 (2 1/2" × 4") on piece A is not in the templater\'s drawing, and the templater '
                                                 'left a box out of the drawing on purpose: "Ignored red outlet in the drawing." '
                                                 'Don\'t cut it until the templater says so.')
    assert not a10_line(res).numbers["ok"]
    every = email_line(res)
    assert every.title == ('The templater left one box out of the drawing on purpose ("Ignored red outlet in the drawing."): '
                           'cut-out A1 added on A.') and not every.numbers["ok"] and every.numbers["added"] == ["A1"]
    (w,) = flagged(splash_check(tmp_path / "plain", extra=[(1.5, 11.0)]), "A10")       # with no note: a WARNING
    assert w.level == "WARNING"


def test_a10_a_note_kept_on_one_piece_before_task_50_covers_the_whole_template(tmp_path):
    """A box left out of the drawing, kept with a piece by the first version (Task 46): read as the whole email's."""
    old = dict(LEFT_OUT, piece='60" × 18" splash', piece_id="p1")
    del old["scope"]
    res = splash_check(tmp_path, [old], extra=[(1.5, 11.0)])
    (c,) = flagged(res, "A10")
    assert c.level == "CRITICAL" and email_line(res).numbers["pieces"] == ["A"]
    assert a10_line(res).numbers["notes"] == 0


def test_a10_a_drawn_outlet_the_program_lacks_is_a_warning(tmp_path):
    res = splash_check(tmp_path, [LEFT_OUT], skip=(3,))
    (c,) = flagged(res, "A10")
    assert c.level == "WARNING" and c.title == ('The templater drew outlet 3 (4 5/16" × 4", centre 45 1/8" from the left end) on piece A; '
                                                'the program has no cut-out there: will it be cut on site?')


def test_a10_an_outlet_he_said_not_to_cut(tmp_path):
    """A "do not cut" note stays on its piece (Task 50 changes only the box left out of the drawing)."""
    res = splash_check(tmp_path, [NOT_TO_CUT], skip=(1,))
    assert flagged(res, "A10") == []
    assert a10_line(res).title == ('Outlets on piece A (full-height splash 60" × 18"): 3 of 3 as the templater drew them, outlet 1 not cut, '
                                   'as the templater wrote, nothing added.')
    assert a10_line(res).numbers["notes"] == 1 and a10_line(res).numbers["wide"] == 0
    assert [x for x in found(res, "A10") if x.numbers.get("scope") == "email"] == []
    (c,) = flagged(splash_check(tmp_path / "cut", [NOT_TO_CUT]), "A10")          # cut all the same
    assert c.level == "CRITICAL" and c.title == ('Piece A: outlet 1 (2 1/2" × 4", centre 8" from the left end) is cut, and the templater '
                                                 'wrote not to cut it: "Leave the left outlet out".')


def test_a10_an_outlet_cut_off_its_place(tmp_path):
    res = splash_check(tmp_path, shift=(2, 0.125))
    (c,) = flagged(res, "A10")
    assert c.level == "WARNING" and c.title.startswith("Piece A: outlet 2 is cut 1/8\" from where the templater drew it")
    assert flagged(splash_check(tmp_path / "close", shift=(2, 1 / 32)), "A10") == []       # within 1/16": as drawn


# Task 50: two splashes of one email, both templates with his note of the whole email
RANGE = dict(pts=syn.rect(0, 0, 48, 18), colors="rrrg", cooktops=[(10.0, 7.0, 2.5, 4.0), (36.0, 7.0, 2.5, 4.0)])


def two_splashes(tmp_path, notes=(LEFT_OUT,), sink_extra=(), range_extra=()):
    sink = dict(facts=facts(tmp_path / "t1", [SPLASH], name="demo - sink splash"), source="sink", cutout_notes=list(notes))
    rng = dict(facts=facts(tmp_path / "t2", [RANGE], name="demo - range splash"), source="range", cutout_notes=list(notes))
    cuts = [(x, y, w, h, 0.0) for x, y, w, h in RANGE["cooktops"]] + [(x, y, 2.5, 4.0, 0.0) for x, y in range_extra]
    return check(tmp_path, [laid(SPLASH, sinks=outlets(extra=sink_extra)), laid(RANGE, at=(10.0, 45.0), sinks=cuts)], [sink, rng])


def test_a10_his_note_of_the_whole_email_covers_both_splashes(tmp_path):
    res = two_splashes(tmp_path)
    assert flagged(res, "A10") == []
    assert [match(res, p).template.name for p in "AB"] == ["demo - sink splash", "demo - range splash"]
    every = email_line(res)
    assert every.title == ('The templater left one box out of the drawing on purpose ("Ignored red outlet in the drawing."): '
                           'nothing added on A or B.')
    assert every.numbers["pieces"] == ["A", "B"] and every.numbers["notes"] == 1 and every.numbers["ok"]
    assert a10_line(res, "A").title == 'Outlets on piece A (full-height splash 60" × 18"): 4 of 4 as the templater drew them, nothing added.'
    assert a10_line(res, "B").title.endswith(": 2 of 2 as the templater drew them, nothing added.")
    assert a10_line(res, "B").numbers["wide"] == 1


@pytest.mark.parametrize("where", ["sink", "range"])
def test_a10_a_cut_out_he_did_not_draw_on_either_splash_is_critical(tmp_path, where):
    res = two_splashes(tmp_path, sink_extra=[(1.5, 11.0)] if where == "sink" else (), range_extra=[(22.0, 11.0)] if where == "range" else ())
    (c,) = flagged(res, "A10")
    on = "A" if where == "sink" else "B"
    assert c.level == "CRITICAL" and c.piece.startswith(on) and f"on piece {on} is not in the templater's drawing, and the templater left a box" in c.title
    assert c.title.endswith('"Ignored red outlet in the drawing." Don\'t cut it until the templater says so.')
    other = "B" if on == "A" else "A"
    assert email_line(res).title.endswith(f"cut-out {c.piece} added on {on}, nothing added on {other}.")


def test_a10_a_note_with_no_full_stop_still_ends_its_sentence(tmp_path):
    res = splash_check(tmp_path, [dict(LEFT_OUT, quote="ignored red outlet")], extra=[(1.5, 11.0)])
    (c,) = flagged(res, "A10")
    assert c.title.endswith('on purpose: "ignored red outlet". Don\'t cut it until the templater says so.')


def test_a1_gives_both_ends_when_the_wall_is_not_parallel(tmp_path):
    tp = dict(pts=[(0, 0), (60, 0), (60, 25.2), (0, 25.8)], colors="ggrr", boxes=[(12, 1.5, 36, 22)])             # the back wall runs out of square
    f = facts(tmp_path / "t", [tp])
    res = check(tmp_path, [laid(tp, sinks=[(15, 4.0, 30, 16, 1.0)])], [f])
    (w,) = found(res, "A1", "WARNING")
    lo, hi = w.numbers["ends"]
    assert lo == pytest.approx(5.36, abs=0.005) and hi == pytest.approx(5.64, abs=0.005) and w.numbers["wall"] < lo + 1e-6
    assert w.title == 'Cut-out A1 (30" × 16") is 5 3/8" from the back wall: under 5 1/2" (kitchen, a stone splash assumed).'
    assert "the two ends of its back edge are" in w.lines[0]
    (info,) = found(res, "A1", "INFO")
    assert '5 3/8" to 5 5/8" to the back wall (limit 5 1/2", kitchen, a stone splash assumed)' in info.title


# ---------------------------------------------------------------------------------------------------------------------
# A1, the back wall since 2026-12-14: what is on the wall, a strip the CNC programmer cuts, bare studs
# ---------------------------------------------------------------------------------------------------------------------
def kitchen_facts(folder, email=None):
    os.makedirs(str(folder), exist_ok=True)
    return tc.facts(tc.run(synthetic.shaped(str(folder), [L_TOP], (), "demo - kitchen"), email))


def wall_warnings(res):
    return [f for f in found(res, "A1", "WARNING") if "back wall" in f.title]


@pytest.mark.parametrize("wall,warned", [(4.75, False), (4.6875, True)])
def test_a1_with_tile_on_the_wall_4_3_4_will_do(tmp_path, wall, warned):
    """The template's email says tile (the shop, 2026-12-26: "Tile (3/8" thick), or "no splash" 4 3/4"")."""
    f = kitchen_facts(tmp_path / "t", "tile backsplash")
    assert f["wall"] == dict(behind="tile", how='the email says "tile"')
    res = check(tmp_path, [laid(L_TOP, sinks=[(23, wall, 30, 16, 1.0)])], [f])
    ws = wall_warnings(res)
    assert len(ws) == (1 if warned else 0)
    (info,) = found(res, "A1", "INFO")
    assert "(limit 4 3/4\", kitchen, tile)" in info.title and info.numbers["behind"] == "tile"
    if warned:
        assert ws[0].title == 'Cut-out A1 (30" × 16") is 4 11/16" from the back wall: under 4 3/4" (kitchen, tile).'
        assert ws[0].lines[1] == 'On the wall: tile, 3/8" thick (from the templater\'s template: the email says "tile"), so 4 3/4".'


def test_a1_a_splash_strip_the_cnc_programmer_cuts_is_a_stone_splash(tmp_path):
    """The template says tile, and has no splash; the program cuts a splash strip that is in no template: stone, said so."""
    f = kitchen_facts(tmp_path / "t", "tile backsplash")
    res = check(tmp_path, [laid(L_TOP, sinks=[(23, 5.25, 30, 16, 1.0)]), laid(STRIP, at=(10.0, 75.0))], [f])
    (w,) = wall_warnings(res)
    assert w.title == 'Cut-out A1 (30" × 16") is 5 1/4" from the back wall: under 5 1/2" (kitchen, a stone splash).'
    assert w.lines[1] == 'On the wall: a stone splash, 1 1/4" thick (this program cuts 1 splash strip that is in no template (B)), so 5 1/2".'
    assert w.numbers["behind"] == "stone" and w.numbers["limit"] == 5.5
    # without the strip, the template's tile stands: 5 1/4" is fine
    os.makedirs(str(tmp_path / "alone"))
    assert wall_warnings(check(tmp_path / "alone", [laid(L_TOP, sinks=[(23, 5.25, 30, 16, 1.0)])], [f])) == []


def test_a1_splash_pieces_in_the_template_are_a_stone_splash(tmp_path):
    os.makedirs(str(tmp_path / "t"))
    f = tc.facts(tc.run(synthetic.shaped(str(tmp_path / "t"), [L_TOP, STRIP], (), "demo - kitchen")))
    res = check(tmp_path, [laid(L_TOP, sinks=[(23, 5.25, 30, 16, 1.0)])], [f])
    (w,) = wall_warnings(res)
    assert w.lines[1] == 'On the wall: a stone splash, 1 1/4" thick (from the templater\'s template: the drawing has splash pieces), so 5 1/2".'


@pytest.mark.parametrize("allowed", [False, True])
def test_a1_bare_studs_leave_the_wall_where_the_templater_drew_it(tmp_path, allowed):
    """Task 45 (the shop, 2026-12-15: the templater always allows the 1/2" of the sheetrock): what the job reader saw
    (bare studs behind the sink, kept as the template's `site`) no longer moves the wall; the question is the template
    check's."""
    f = kitchen_facts(tmp_path / "t")
    data = dict(facts=f, received="2026-12-14T15:00:00Z", source="t", site=dict(on_wall="not known", bare_studs=True, sheetrock_allowed=allowed,
                                                                                    photo="P2"))
    res = check(tmp_path, [laid(L_TOP, sinks=[SINK])], [data])              # 5.9" from the red edge
    (info,) = found(res, "A1", "INFO")
    assert wall_warnings(res) == [] and info.numbers["allowance"] == 0.0 and "finished wall" not in info.title
    assert "5 7/8\" to the back wall (limit 5 1/2\"" in info.title


def test_a1_a_vanity_keeps_5_with_a_stone_splash_too(tmp_path):
    tp = dict(VANITY, sinks=[(21.5, 22 - 5.1 - 12.5, 17, 12.5, 1.75)])
    os.makedirs(str(tmp_path / "t"))
    f = tc.facts(tc.run(synthetic.shaped(str(tmp_path / "t"), [tp, STRIP], (), "demo - master"), '4" splash'))
    res = check(tmp_path, [laid(tp)], [f])
    assert wall_warnings(res) == []
    (info,) = found(res, "A1", "INFO")
    assert "(limit 5\", vanity)" in info.title


def test_a1_measures_what_the_template_checker_measures(tmp_path):
    """A sink the templater drew is measured twice: by the template checker in its own drawing (R3s, in the facts) and
    by the CNC check in the layout, turned. Both give the same distances."""
    f = facts(tmp_path / "t", [VANITY], name="demo - master")
    setback = f["pieces"][0]["cutouts"][0]["setback"]
    res = check(tmp_path, [laid(VANITY, 90)], [f])
    (info,) = found(res, "A1", "INFO")
    assert info.numbers["wall"] == pytest.approx(setback["back"]["min"], abs=1e-3) and info.numbers["front"] == pytest.approx(setback["front"]["min"], abs=1e-3)


# ---------------------------------------------------------------------------------------------------------------------
# Part 4: A6, tall splashes
# ---------------------------------------------------------------------------------------------------------------------
TALL = syn.rect(0, 40, 60, 18)                   # the templater's black outline behind the run: a tall splash to come


def tall_job(tmp_path, cut, with_top=True, label=None):
    f = facts(tmp_path / "t", [dict(RUN, pts=syn.rect(0, 0, 60, 25.5))], black=[TALL])
    pieces = ([laid(dict(RUN, pts=syn.rect(0, 0, 60, 25.5)), at=(10.0, 10.0))] if with_top else []) + [syn.Piece(syn.rect(10, 45, 60, 18), cut=cut, label=label)]
    return check(tmp_path, pieces, [f] if label is None else [], slab=(110, 80))


def test_a6_a_tall_splash_cut_together_with_the_counters(tmp_path):
    res = tall_job(tmp_path, cut=True)
    (w,) = found(res, "A6")
    assert w.level == "WARNING" and w.title == 'Tall splash B (60" × 18") is cut together with the counters.'
    assert w.lines[0] == 'It fits a black outline of the templater\'s drawing "demo - kitchen" within 0.001".' and w.piece == "B"
    assert w.lines[1] == "It is cut free at step 9." or w.lines[1].startswith("It is cut free at step")
    assert 'This program also cuts piece A (60" × 25 1/2").' in w.lines


def test_a6_a_tall_splash_that_is_in_the_layout_and_not_cut(tmp_path):
    res = tall_job(tmp_path, cut=False)
    (i,) = found(res, "A6")
    assert i.level == "INFO" and i.title == 'The tall splash of 60" × 18" is in the layout and is not cut.'
    assert flagged(res, "S7", *OURS) == [] and found(res, "S7") == []        # it is no longer "an outline with no cuts"
    text = report.text(res)
    assert 'not cut by this program: an outline of 60" × 18", no label: a tall splash, by a black outline of a template' in text
    assert 'black outline 60" × 18"  in the layout of this program, not cut' in text
    assert report.to_dict(res)["others"][0]["tall"] == "black outline"


def test_a6_a_program_that_cuts_only_the_tall_splash(tmp_path):
    res = tall_job(tmp_path, cut=True, with_top=False)
    (i,) = found(res, "A6")
    assert i.level == "INFO" and i.title == 'Tall splash A (60" × 18") is cut by this program, which cuts no counter with it.'
    assert flagged(res, "A6") == []


def test_a6_a_shape_labelled_for_layout_only(tmp_path):
    res = tall_job(tmp_path, cut=False, label="For Layout Only")
    (i,) = found(res, "A6")
    assert i.level == "INFO" and i.title == 'The tall splash of 60" × 18" is in the layout and is not cut.'
    assert i.lines == ['It is labelled "For Layout Only".'] and found(res, "S7") == []
    res = tall_job(tmp_path, cut=True, label="For Layout Only")              # and with cuts round it
    (w,) = found(res, "A6")
    assert w.level == "WARNING" and w.title == 'The tall splash of 60" × 18" is cut together with the counters.'
    assert w.lines[1].startswith("4 cuts of its own: step")


def test_s7_stays_for_an_outline_with_no_label_and_no_template(tmp_path):
    f = facts(tmp_path / "t", [dict(RUN, pts=syn.rect(0, 0, 60, 25.5))], black=[TALL])
    res = check(tmp_path, [laid(dict(RUN, pts=syn.rect(0, 0, 60, 25.5))), syn.Piece(syn.rect(10, 45, 50, 18), cut=False)], [f], slab=(110, 80))
    (c,) = found(res, "S7")
    assert c.level == "INFO" and found(res, "A6") == []                  # never in a message (Task 51)
    assert c.title == 'An outline of 50" × 18" in the layout has no cuts in this program: still to cut, nothing on record says it was cut.'
    assert c.lines == ['It has no "For Layout Only" label, and no stored template has a black outline of its shape.',
                       "The record keeps it, by slab: a later program that cuts it is told so, one that covers it is asked."]


# ---------------------------------------------------------------------------------------------------------------------
# Part 5: A9, a radius on every exposed corner
# ---------------------------------------------------------------------------------------------------------------------
def test_a9_every_corner_that_needs_a_radius_has_one(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    res = check(tmp_path, [laid(L_TOP, 90, sinks=[SINK])], [f])
    (a9,) = found(res, "A9")
    assert a9.level == "INFO" and a9.title == ('Piece A: 3 corners need a radius and all have one: 2 × R 1/4" outside, R 1/2" inside; '
                                               'cut-out A1: 4 corners, R 1".')
    assert a9.numbers == dict(need=3, have=3)
    marks = res["job"].corner_marks
    assert sorted(m["text"] for m in marks) == ['4 × R 1"', 'R 1/2"', 'R 1/4"', 'R 1/4"'] and all(m["ok"] for m in marks)


def test_a9_a_square_outside_corner_where_the_templater_drew_a_radius(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    res = check(tmp_path, [laid(L_TOP, radius={3: 0.25, 4: 0.5}, sinks=[SINK])], [f])               # corner 5 lost its radius
    (w,) = found(res, "A9", "WARNING")
    assert w.title == "Piece A: the outside corner at (10.00, 35.50) is square, and it needs a radius." and w.piece == "A"
    assert w.lines[0] == 'The templater drew R 1/4", it is gone in the CNC programmer\'s file.'
    assert w.at == pytest.approx((10.0, 35.5)) and w.numbers["drawn"] == pytest.approx(0.25)
    (i,) = found(res, "A9", "INFO")
    assert "3 corners need a radius and 2 of them have one" in i.title


def test_a9_a_square_inside_corner(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    res = check(tmp_path, [laid(L_TOP, radius={3: 0.25, 5: 0.25}, sinks=[SINK])], [f])
    (w,) = found(res, "A9", "WARNING")
    assert w.title == "Piece A: the inside corner at (80.50, 35.50) is square, and it needs a radius."
    assert w.lines == ['The templater drew R 1/2", it is gone in the CNC programmer\'s file.', 'It is an inside corner of top 96" × 60" of "demo - kitchen".']


def test_a9_the_templater_forgot_it_and_the_programmer_added_it(tmp_path):
    forgot = dict(L_TOP, radius={3: 0.25, 5: 0.25})                          # the inside corner drawn square: R6 warns about it
    f = facts(tmp_path / "t", [forgot])
    res = check(tmp_path, [laid(forgot, radius={3: 0.25, 4: 0.5, 5: 0.25}, sinks=[SINK])], [f])
    assert flagged(res, "A9") == []
    (i,) = found(res, "A9")
    assert 'R 1/2" inside, added by the CNC programmer' in i.title


def test_a9_the_templater_forgot_it_and_the_programmer_did_not_add_it(tmp_path):
    forgot = dict(L_TOP, radius={3: 0.25, 5: 0.25})
    f = facts(tmp_path / "t", [forgot])
    res = check(tmp_path, [laid(forgot, sinks=[SINK])], [f])
    (w,) = found(res, "A9", "WARNING")
    assert w.lines[0] == "The templater drew it square and the CNC programmer did not add one."


def test_a9_a_square_corner_in_a_sink_the_programmer_added(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    res = check(tmp_path, [laid(L_TOP, sinks=[(23, 5.6, 30, 16, 0.0)])], [f])
    (w,) = found(res, "A9", "WARNING")
    assert w.piece == "A1" and w.title == 'Cut-out A1 (30" × 16"): 4 corners are square. A polished sink cut-out needs a radius at every corner.'
    assert w.lines[0].endswith("the CNC programmer added this cut-out and left the corner square.") and len(w.lines) == 4


def test_a9_a_sink_of_the_templaters_that_lost_its_radius(tmp_path):
    f = facts(tmp_path / "t", [VANITY], name="demo - master")
    res = check(tmp_path, [laid(VANITY, sinks=[(21.5, 4.0, 17, 12.5, 0.0)])], [f])
    (w,) = found(res, "A9", "WARNING")
    assert w.piece == "A1" and w.lines[0].endswith('the templater drew R 1 3/4", it is gone in the CNC programmer\'s file.')


def test_a9_the_piece_mirrored(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    res = check(tmp_path, [laid(L_TOP, mirror=True, sinks=[SINK])], [f])
    assert [x.level for x in found(res, "T2")] == ["CRITICAL"]
    assert flagged(res, "A9") == [] and "3 corners need a radius and all have one" in found(res, "A9")[0].title      # judged through the mirror


@pytest.mark.parametrize("name,kind,why", [("demo - full height", "full-height splash", "a full-height splash needs no radius"),
                                           ("demo - hearth", "fireplace piece", "a fireplace piece has no radius checks")])
def test_a9_is_never_asked_on_a_full_height_splash_or_a_fireplace_piece(tmp_path, name, kind, why):
    tp = dict(pts=syn.rect(0, 0, 60, 25.5), colors="gggg")
    f = facts(tmp_path / "t", [tp], name=name)
    assert f["pieces"][0]["kind"] == kind and not any(c["needs_radius"] for c in f["pieces"][0]["corners"])
    res = check(tmp_path, [laid(tp)], [f])
    assert flagged(res, "A9") == []
    (never,) = found(res, "A9")
    assert never.level == "INFO" and never.title == f"Piece A: corners not checked: {why}."
    assert never.lines == [f'Piece A is {kind} 60" × 25 1/2"' + (' (hearth)' if "hearth" in name else '') + f' of "{name}".']


def test_the_corners_of_a_layout_outline(tmp_path):
    job = syn.Job(pieces=[syn.Piece([(10, 10), (60, 10), (60, 40), (40, 40), (40, 30), (10, 30)], radius={1: 0.25, 4: 0.5},
                                    cutouts=[syn.Cutout(20, 14, 10, 8, r=1.0), syn.Cutout(45, 20, 3.0, 3.0, round=True)])])
    _, lay_path = syn.write(str(tmp_path), job)
    (o,) = layout.read(lay_path).pieces
    cs = layout.corners(o)
    assert len(cs) == 6 and sorted(round(c["radius"], 3) for c in cs) == [0, 0, 0, 0, 0.25, 0.5]
    assert next(c for c in cs if c["radius"] == pytest.approx(0.25))["vertex"] == pytest.approx((60, 10))
    assert next(c for c in cs if c["radius"] == pytest.approx(0.5))["vertex"] == pytest.approx((40, 30))
    sink, hole = sorted(o.cutouts, key=lambda c: -c.poly.area)
    assert [round(c["radius"], 3) for c in layout.corners(sink)] == [1.0] * 4
    assert [round(c["radius"], 3) for c in layout.corners(hole)] == [1.5, 1.5]            # a round hole drawn as two arcs: no square corner


# ---------------------------------------------------------------------------------------------------------------------
# Part 6: one area, several programs
# ---------------------------------------------------------------------------------------------------------------------
def test_one_area_cut_in_three_programs(tmp_path):
    f = facts(tmp_path / "t", [L_TOP, RUN, END])
    kw = dict(templates=[f], slab=(150, 90))
    first = check(tmp_path, [laid(L_TOP, sinks=[SINK])], name="Demo kitchen L", sent="2026-01-05 09:00:00.000", **kw)
    rec1 = first["job"].record
    assert rec1["program"] == "Demo kitchen L" and rec1["sent"] == "2026-01-05 09:00:00" and len(rec1["pieces"]) == 1 and rec1["pieces"][0]["cut"]
    (a,) = first["job"].areas
    assert a["line"] == "demo - kitchen: this program cuts 1 of the 3 tops. 2 are not programmed yet."
    assert [r["status"] for r in a["rows"]] == ["this program: piece A", "not programmed yet", "not programmed yet"]
    second = check(tmp_path, [laid(RUN)], name="Demo kitchen run", sent="2026-01-05 10:00:00.000", so_far=[rec1], **kw)
    (a,) = second["job"].areas
    assert a["line"] == ('demo - kitchen: this program cuts 1 of the 3 tops. 1 was cut in "Demo kitchen L" (sent 2026-01-05 09:00:00). '
                         "1 is not programmed yet.")
    third = check(tmp_path, [laid(END)], name="Demo kitchen end", sent="2026-01-06 08:00:00.000", so_far=[second["job"].record, rec1], **kw)
    (a,) = third["job"].areas
    assert a["line"].endswith("Every piece of this template is now in a program.") and a["not_programmed"] == 0
    assert [r["status"] for r in a["rows"]] == ['cut in "Demo kitchen L" (sent 2026-01-05 09:00:00)', 'cut in "Demo kitchen run" (sent 2026-01-05 10:00:00)',
                                               "this program: piece A"]
    assert flagged(third, "T3") == [] and [x.title for x in found(third, "T3", "INFO")] == [a["line"]]
    text = report.text(third)
    assert "AREAS\n  demo - kitchen: this program cuts 1 of the 3 tops." in text
    d = report.to_dict(third)
    assert d["record"] == third["job"].record and d["areas"][0]["template"] == "demo - kitchen"
    # the table of the whole area
    (cover,) = areas.coverage(template.store([f]), [third["job"].record, rec1, second["job"].record])
    assert [r["status"] for r in cover["rows"]] == ['"Demo kitchen L" (sent 2026-01-05 09:00:00)', '"Demo kitchen run" (sent 2026-01-05 10:00:00)',
                                                    '"Demo kitchen end" (sent 2026-01-06 08:00:00)']


def test_a_piece_cut_in_two_programs_is_a_warning_on_the_later_one(tmp_path):
    f = facts(tmp_path / "t", [RUN, END])
    kw = dict(templates=[f], slab=(150, 90))
    first = check(tmp_path, [laid(RUN, at=(10.0, 10.0))], name="Demo slab 1", sent="2026-01-05 09:00:00.000", **kw)
    again = check(tmp_path, [laid(RUN, at=(40.0, 30.0)), laid(END, at=(90.0, 30.0))], name="Demo slab 2", sent="2026-01-06 09:00:00.000",
                  so_far=[first["job"].record], **kw)
    (w,) = flagged(again, "T3")
    assert w.level == "WARNING" and w.piece == "A"
    assert w.title == 'Piece A (top 40" × 25 1/2" of "demo - kitchen") was already cut in program "Demo slab 1", sent 2026-01-05 09:00:00.'
    assert 'this program: piece A; already cut in "Demo slab 1" (sent 2026-01-05 09:00:00)' in report.text(again)
    # the earlier program knows nothing of the later one
    assert flagged(check(tmp_path, [laid(RUN, at=(10.0, 10.0))], name="Demo slab 1", sent="2026-01-05 09:00:00.000", so_far=[again["job"].record], **kw),
                   "T3") == []


def test_a_program_sent_again_is_not_a_second_cut(tmp_path):
    f = facts(tmp_path / "t", [RUN, END])
    kw = dict(templates=[f], slab=(150, 90))
    first = check(tmp_path, [laid(RUN, at=(10.0, 10.0))], name="Demo slab 1", sent="2026-01-05 09:00:00.000", **kw)
    # saved again under its own name, the piece moved: the later one takes the place of the earlier
    resaved = check(tmp_path, [laid(RUN, at=(14.0, 12.0))], name="Demo slab 1", sent="2026-01-05 11:00:00.000", so_far=[first["job"].record], **kw)
    assert flagged(resaved, "T3") == [] and resaved["job"].areas[0]["cut_here"] == 1
    # the same layout under another name: the piece lies where the first program had it
    renamed = check(tmp_path, [laid(RUN, at=(10.0, 10.0))], name="Demo slab 1 again", sent="2026-01-05 12:00:00.000", so_far=[first["job"].record], **kw)
    assert flagged(renamed, "T3") == []
    titles = [x.title for x in found(renamed, "T3", "INFO")]
    assert 'Piece A (top 40" × 25 1/2" of "demo - kitchen") lies where program "Demo slab 1" had it: the same layout posted again, not a second cut.' in titles
    assert 'the same cut as in "Demo slab 1" (sent 2026-01-05 09:00:00), posted again' in report.text(renamed)


def test_the_same_layout_posted_again_is_said_also_without_a_template(tmp_path):
    kw = dict(templates=[], slab=(150, 90))
    first = check(tmp_path, [laid(RUN)], name="Demo slab 1", sent="2026-01-05 09:00:00.000", **kw)
    again = check(tmp_path, [laid(RUN)], name="5001 Demo slab 1", sent="2026-01-05 12:00:00.000", so_far=[first["job"].record], **kw)
    assert [x.title for x in found(again, "T3")] == ['This layout has the same pieces in the same places as program "Demo slab 1", sent 2026-01-05 09:00:00: '
                                                     "the same layout posted again."]
    moved = check(tmp_path, [laid(RUN, at=(30.0, 20.0))], name="5002 Demo slab 1", sent="2026-01-05 13:00:00.000", so_far=[first["job"].record], **kw)
    assert found(moved, "T3") == []


# ---------------------------------------------------------------------------------------------------------------------
# the command
# ---------------------------------------------------------------------------------------------------------------------
def test_the_command_takes_the_templates_and_what_was_cut_so_far(tmp_path):
    f = facts(tmp_path / "t", [RUN, END])
    store = tmp_path / "store"
    store.mkdir()
    (store / "demo - kitchen.json").write_text(json.dumps(f), encoding="utf-8")
    job = syn.Job(name="Demo slab 1", slab=syn.scan(150, 90), pieces=[laid(RUN)])
    prog, lay = syn.write(str(tmp_path), job)
    out = subprocess.run([sys.executable, "-I", CMD, prog, lay, "--json", "--templates", str(store)], capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    d = json.loads(out.stdout)
    assert d["pieces"][0]["template"]["piece"] == 'top 40" × 25 1/2"' and d["record"]["pieces"][0]["cut"]
    so_far = tmp_path / "so-far.json"
    so_far.write_text(json.dumps([dict(d["record"], program="Demo slab 0", sent="2026-01-04 09:00:00",
                                       pieces=[dict(d["record"]["pieces"][0], at=[90.0, 60.0])])]), encoding="utf-8")
    out = subprocess.run([sys.executable, "-I", CMD, prog, lay, "--templates", str(store / "demo - kitchen.json"), "--so-far", str(so_far)],
                         capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    assert '[T3] Piece A (top 40" × 25 1/2" of "demo - kitchen") was already cut in program "Demo slab 0", sent 2026-01-04 09:00:00.' in out.stdout
    bad = subprocess.run([sys.executable, "-I", CMD, prog, lay, "--so-far", str(tmp_path / "missing.json")], capture_output=True, text=True, encoding="utf-8")
    assert bad.returncode == 1 and bad.stderr.startswith("Not checked:")


def test_the_command_for_a_store_with_an_index(tmp_path):
    """A store of many templates is asked first for the few that can fit (--shapes), and tells the check how many it
    holds in all (--stored): the report then reads as if every template had been given."""
    f = facts(tmp_path / "t", [RUN, END])
    store = tmp_path / "store"
    store.mkdir()
    (store / "demo - kitchen.json").write_text(json.dumps(f), encoding="utf-8")
    prog, lay = syn.write(str(tmp_path), syn.Job(name="Demo slab 1", slab=syn.scan(150, 90), pieces=[laid(RUN), laid(STRIP, at=(10.0, 50.0))]),
                          sent="2026-01-05 09:30:00.000")
    run = lambda *args: subprocess.run([sys.executable, "-I", CMD, *args], capture_output=True, text=True, encoding="utf-8")      # noqa: E731
    out = run(prog, lay, "--shapes")
    assert out.returncode == 0, out.stderr
    asked = json.loads(out.stdout)
    assert asked["program"] == "Demo slab 1" and asked["sent"] == "2026-01-05 09:30:00"
    assert asked["shapes"] == [[pytest.approx(40 * 25.5, abs=0.1), pytest.approx(40.0, abs=0.01), pytest.approx(25.5, abs=0.01), False],
                               [pytest.approx(240.0), pytest.approx(60.0), pytest.approx(4.0), True]]
    assert asked["boxes"] == [[10.0, 10.0, 50.0, 35.5], [10.0, 50.0, 70.0, 54.0]]          # where each outline lies (Task 49)
    assert json.loads(run(prog, "--shapes").stdout) == dict(program="Demo slab 1", sent="2026-01-05 09:30:00", shapes=[], boxes=[], slab_box=None)  # no layout
    bad = run(str(tmp_path / "missing.mpf"), "--shapes")
    assert bad.returncode == 1 and bad.stdout == ""
    few = run(prog, lay, "--templates", str(store), "--stored", "38")
    assert few.returncode == 0, few.stderr
    assert "TEMPLATES (38 templates stored; 1 of the 2 outlines of this layout found in them)" in few.stdout
    assert "[T1] 1 of the 2 outlines of the layout is in the stored templates (38 templates)." in few.stdout
    every = run(prog, lay, "--templates", str(store))
    assert every.stdout == few.stdout.replace("38 templates", "1 template")                  # nothing else changes
    d = json.loads(run(prog, lay, "--json", "--templates", str(store), "--stored", "38").stdout)
    assert d["templates"] == dict(stored=38, given=1, not_read=[])


def test_a_program_taken_by_its_name_says_so_when_no_piece_fits(tmp_path):
    """T4: the caller found the customer's name in the file name (--named). When no outline fits a template the report
    says so in a CHECK; when one fits, or with no name given, nothing is said."""
    f = facts(tmp_path / "t", [RUN, END])
    halves = [syn.Piece(syn.rect(10, 10, 20, 25.5)), syn.Piece(syn.rect(40, 10, 20, 25.5))]      # the run cut in two at a seam
    res = check(tmp_path, halves, [f], name="Demo slab 5")
    assert found(res, "T4") == []
    job = syn.Job(name="Demo slab 5", slab=syn.scan(150, 90), pieces=halves)
    prog, lay = syn.write(str(tmp_path), job)
    named = cnc_check.check(prog, lay, templates=[f], named="demo")
    (c,) = found(named, "T4")
    assert c.level == "CHECK" and c.topic == "Template" and c.numbers == dict(customer="demo")
    assert c.title == "No piece of this program fits the templater's drawing exactly. It is taken as the shop's job by its name (customer demo)."
    assert "  F" in report.text(named) and "[T4] No piece of this program fits" in report.text(named)
    assert [x.title for x in named["findings"] if x.rule != "T4"] == [x.title for x in res["findings"]]      # nothing else changes
    fits = check(tmp_path / "b", [laid(RUN)], [f], name="Demo slab 6", named="demo") if os.makedirs(str(tmp_path / "b")) is None else None
    assert found(fits, "T4") == [] and match(fits) is not None                 # a piece fits: by shape, nothing to say
    assert found(cnc_check.check(prog, lay, named="demo"), "T4") == []          # no templates given: nothing to say it of
    store = tmp_path / "store"
    store.mkdir()
    (store / "demo - kitchen.json").write_text(json.dumps(f), encoding="utf-8")
    run = lambda *more: subprocess.run([sys.executable, "-I", CMD, prog, lay, "--templates", str(store), *more],     # noqa: E731
                                       capture_output=True, text=True, encoding="utf-8")
    with_name, without = run("--named", "demo"), run()
    assert with_name.returncode == 0 and "  F" in with_name.stdout and "[T4] No piece of this program fits" in with_name.stdout
    assert "[T4]" not in without.stdout and "0 CHECK" in without.stdout.split("RESULT:")[1].splitlines()[0]


def test_a_customers_name_in_a_programs_file_name():
    assert link.in_name("jane roe", "3012 Jane_Roe kitchen 2") and link.in_name("Jane Roe", "jane-roe.KITCHEN") and link.in_name("roe", "Jane Roe")
    assert not link.in_name("jane roe", "Jane and Roe") and not link.in_name("jane roe", "Roe Jane") and not link.in_name("jane roe", "Janet Roe")
    assert not link.in_name("", "Jane Roe") and not link.in_name("j r", "J R kitchen") and not link.in_name("1200", "1200 Maple Court")
    assert link.in_name("1200 maple court", "1200 Maple Court Kitchen_2") and link.in_name("Jörg", "JÖRG küche")
    assert link.customer_in(["jane", "jane roe", "roe", "demo"], "Jane Roe kitchen") == "jane roe" and link.customer_in(["demo"], "Jane Roe") is None


def test_a_folder_is_checked_in_the_order_the_programs_were_sent(tmp_path):
    f = facts(tmp_path / "t", [RUN, END])
    store = tmp_path / "store"
    store.mkdir()
    (store / "kitchen.json").write_text(json.dumps(f), encoding="utf-8")
    progs = tmp_path / "programs"
    progs.mkdir()
    # by name "A later" comes first; it was sent last, and it cuts the piece a second time
    syn.write(str(progs), syn.Job(name="A later", slab=syn.scan(150, 90), pieces=[laid(RUN, at=(50.0, 30.0))]), sent="2026-01-07 09:00:00.000")
    syn.write(str(progs), syn.Job(name="B first", slab=syn.scan(150, 90), pieces=[laid(RUN)]), sent="2026-01-05 09:00:00.000")
    out = subprocess.run([sys.executable, "-I", CMD, str(progs), "--json", "--templates", str(store)], capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    later, first = json.loads(out.stdout)["programs"]
    assert [later["program"]["name"], first["program"]["name"]] == ["A later", "B first"]                 # listed by name
    assert [x["level"] for x in later["findings"] if x["rule"] == "T3" and x["level"] != "INFO"] == ["WARNING"]
    assert [x for x in first["findings"] if x["rule"] == "T3" and x["level"] != "INFO"] == []


def test_the_names_of_the_people_come_from_the_deployment(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    (tmp_path / "f.json").write_text(json.dumps(f), encoding="utf-8")
    job = syn.Job(name="Demo L", slab=syn.scan(150, 90), pieces=[laid(L_TOP, radius={3: 0.25, 4: 0.5}, sinks=[SINK])])
    prog, lay = syn.write(str(tmp_path), job)
    env = dict(os.environ, TEMPLATER_NAME="Chris", CNC_PROGRAMMER_NAME="Sam")
    out = subprocess.run([sys.executable, "-I", CMD, prog, lay, "--templates", str(tmp_path / "f.json")], capture_output=True, text=True,
                         encoding="utf-8", env=env).stdout
    assert 'Chris drew R 1/4", it is gone in Sam\'s file.' in out and "a sink added by Sam in the sink cabinet Chris drew" in out
    assert "the templater" not in out and "the CNC programmer" not in out


# ---------------------------------------------------------------------------------------------------------------------
# the picture: what the template adds to the sheet
# ---------------------------------------------------------------------------------------------------------------------
def _sheet_kitchen(tmp_path):
    f = facts(tmp_path / "t", [L_TOP, RUN, END])
    return check(tmp_path, [laid(L_TOP, 90, sinks=[SINK]), laid(END, at=(80.0, 10.0))], [f], name="Demo kitchen")


def _sheet_tight_sink(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    return check(tmp_path, [laid(L_TOP, radius={3: 0.25, 4: 0.5}, sinks=[(21.9, 5.4, 30, 16, 0.0)])], [f], name="Demo kitchen")


def _sheet_vanity(tmp_path):
    f = facts(tmp_path / "t", [VANITY, STRIP, STRIP_END], name="demo - master")
    other = facts(tmp_path / "t2", [RUN], name="jane roe - kitchen")
    return check(tmp_path, [laid(VANITY), laid(STRIP, at=(10.0, 33.0)), laid(STRIP_END, at=(72.0, 10.0)), laid(RUN, at=(80.0, 10.0))], [f, other],
                 name="made-up vanity")


def _sheet_flipped(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    return check(tmp_path, [laid(L_TOP, mirror=True, sinks=[SINK])], [f])


def _sheet_tall(tmp_path):
    return tall_job(tmp_path, cut=False)


def _sheet_tall_cut(tmp_path):
    return tall_job(tmp_path, cut=True)


SHEETS = dict(kitchen=_sheet_kitchen, tight_sink=_sheet_tight_sink, vanity=_sheet_vanity, flipped=_sheet_flipped, tall=_sheet_tall,
              tall_cut=_sheet_tall_cut)


@pytest.mark.parametrize("key", sorted(SHEETS))
def test_the_sheet_with_a_template_crops_nothing_and_puts_no_text_on_a_line(tmp_path, key):
    from cnc import picture
    import matplotlib.pyplot as plt
    res = SHEETS[key](tmp_path)
    fig, ax, lay = picture.draw(res)
    try:
        assert picture.mk.cut_count(ax) == 0                                     # nothing runs past the picture's edge
        clashes = picture.mk.text_clashes(ax)
        assert clashes == [], [(t.get_text(), kind) for t, kind, _ in clashes]   # no text on a line or on another text
        assert lay.crowd["forced"] == 0                                          # every text found a free place
        shown = {t.get_text() for t in ax.texts}
        panel = {t.get_text() for t in fig.axes[2].texts}
        sheet_texts_ok(res, ax, lay)                                             # Task 64: each number beside its own cut
        assert {f.id for f in res["findings"] if f.level in FLAGGED and f.at is not None} <= shown
        names = {lb: nm for j in res["job"].jobs for lb, nm in (j.get("labels") or {}).items()}
        for r in res["st"].pieces:                                               # each matched piece says which template piece it is
            m = r.match
            if m is not None and not m.black:
                if r.label in names:                                             # Task 58: by its name in the job block, on its label
                    assert f"{r.label}  ·  {names[r.label]}" in shown or f"{r.label} = {names[r.label]}" in panel, names[r.label]
                    continue
                name = m.piece.name
                assert any(name in t for t in shown) or any(t.startswith(f"{r.label} = ") and name in t for t in panel), name
        marks = [c["text"] for c in res["job"].corner_marks]
        assert sum(t in marks for t in [t.get_text() for t in ax.texts]) + len(lay.left_corners) == len(marks), marks
        assert not lay.left_corners or any(t.startswith("the radius at ") for t in panel)     # each corner's radius, or the key says
        if key == "flipped":
            assert "FLIPPED" in shown
        if key in ("kitchen", "tight_sink"):
            assert ({'3"', '5 7/8"'} if key == "kitchen" else {'1 7/8"', '5 3/8"', "square"}) <= shown        # A1's distances, and A9's marks
        if key == "tall":
            assert 'tall splash, not cut  ·  60" × 18"' in shown
    finally:
        plt.close(fig)


def test_the_colours_of_the_templaters_edges_lie_inside_the_piece(tmp_path):
    from cnc import picture
    res = _sheet_kitchen(tmp_path)
    r = res["st"].by_label("A")
    bands = picture._bands(r, 0.1)
    assert sorted({c for c, _ in bands}) == ["green", "red"] and len(bands) == 9             # six edges and three corner arcs
    from shapely.geometry import LineString
    for colour, pts in bands:
        mid = LineString(pts).interpolate(0.5, normalized=True)                  # the middle of each band: inside, 0.1" from the outline
        assert r.poly.contains(mid) and mid.distance(r.poly.exterior) == pytest.approx(0.1, abs=0.01)
    # the wall of the template is the long outer edge of the L: 96" of red, laid upright here (the piece is turned 90 degrees)
    longest = max((LineString(p) for c, p in bands if c == "red"), key=lambda g: g.length)
    (x0, y0), (x1, y1) = longest.coords[0], longest.coords[-1]
    assert abs(x0 - x1) < 1e-4 and abs(y1 - y0) == pytest.approx(96, abs=0.7)


# ---------------------------------------------------------------------------------------------------------------------
# Task 52: the lip the templater gave, and Moraware's backsplash
# ---------------------------------------------------------------------------------------------------------------------
def lipped(x, lip):
    """L_TOP with the sink drawn at x (1" corners) and a black outline round it `lip` outside (the sink's outer edge)."""
    sink = (x, 5.9, 30, 16, 1.0)
    x0, y0, x1, y1 = x - lip, 5.9 - lip, x + 30 + lip, 5.9 + 16 + lip
    ring = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
    return dict(L_TOP, sinks=[sink], lines=list(L_TOP.get("lines", ())) + ring), sink


@pytest.mark.parametrize("lip,gap,said", [
    (0.5, 1.5, None),                    # 1/2" + 1" for the anchors: the outline is the sink's rim itself, nothing comes on top
    (0.5, 1.4375, 'it needs 1 1/2": 1/2" to the sink\'s outline + 1" for the anchors. The templater\'s lip is 1/2" (the outline he drew round the cut-out): '
                  'the lip ends 15/16" from the panel'),
    (None, 1.5, 'it needs 2 1/8": 1/8" reveal + 1" lip (both assumed) + 1" for the anchors. The templater gave no lip, so the usual 1" is taken: the lip '
                'ends 3/8" from the panel')])
def test_a1_the_lip_he_drew_counts(tmp_path, lip, gap, said):
    """The outline round the cut-out is the sink's rim, as in the template check (R3f, Task 85)."""
    x = 20.0 + gap
    tp, sink = lipped(x, lip) if lip else (dict(L_TOP, sinks=[(x, 5.9, 30, 16, 1.0)]), (x, 5.9, 30, 16, 1.0))
    f = facts(tmp_path / "t", [tp])
    box = f["pieces"][0]["sink_boxes"][0]
    assert box["lip_known"] and box["lip"] == (pytest.approx(lip) if lip else None)
    got = [x for x in found(check(tmp_path, [laid(tp, sinks=[sink])], [f]), "A1") if x.level != "INFO"]
    assert [x.level for x in got] == (["CRITICAL"] if said else [])
    if said:
        assert said in got[0].title and got[0].numbers["lip_given"] == bool(lip) and got[0].numbers["need"] == (1.5 if lip else 2.125)


def test_a1_an_old_template_with_no_lip_kept_says_so(tmp_path):
    f = facts(tmp_path / "t", [L_TOP])
    for p in f["pieces"]:
        for b in p["sink_boxes"]:
            for k in ("lip", "lip_how", "over_sink", "lip_known"):
                b.pop(k, None)
    (c,) = found(check(tmp_path, [laid(L_TOP, sinks=[(21.9, 5.9, 30, 16, 1.0)])], [f]), "A1", "CRITICAL")
    assert "No lip of the templater's is known (the template was stored before lips were kept)" in c.title


@pytest.mark.parametrize("said,warned", [(dict(behind="tile", how='its Details form says "Tile"'), False),
                                         (dict(behind=None, how="Moraware not reached"), True), (None, True)])
def test_a1_the_back_wall_by_moraware(tmp_path, said, warned):
    """Task 52: a template that says nothing of its wall takes Moraware's backsplash (the CNC inbox asks); tile needs
    4 3/4" from the wall; not reached, a stone splash is assumed and said."""
    f = facts(tmp_path / "t", [L_TOP])
    tpl = dict(facts=f, source="demo", **({"crm_wall": said} if said else {}))
    res = check(tmp_path, [laid(L_TOP, sinks=[(23, 5.1, 30, 16, 1.0)])], [tpl])
    assert len(wall_warnings(res)) == (1 if warned else 0)
    (info,) = found(res, "A1", "INFO")
    if not warned:
        assert "(limit 4 3/4\", kitchen, tile, from Moraware)" in info.title
        assert 'On the wall: tile, from Moraware, 3/8" thick (from Moraware: its Details form says "Tile"), so 4 3/4".' in info.lines
    elif said:
        assert wall_warnings(res)[0].lines[1].startswith("Nothing says what goes on the wall")
        assert info.numbers["behind"] is None


# ---------------------------------------------------------------------------------------------------------------------
# Task 85: how the sink is held, and the templater's black wall line, as the template check has them (R3f, R3w)
# ---------------------------------------------------------------------------------------------------------------------
def held_facts(folder, held=None, how=None, **box):
    """L_TOP's facts with what is known of how its sink is held; held=False: as they were stored before Task 85, with none of its fields."""
    f = facts(folder, [L_TOP])
    for p in f["pieces"]:
        for b in p["sink_boxes"]:
            b.update(held=held or None, held_how=how, **box)
            if held is False:
                del b["held"], b["held_how"]
        if held is False:
            del p["wall_lines"]
    return f


def near_panel(tmp_path, f, gap, wall=5.9):
    """The sink the CNC programmer adds `gap` from the right panel of the cabinet (seen from the front)."""
    return check(tmp_path, [laid(L_TOP, sinks=[(20.0 + gap, wall, 30, 16, 1.0)])], [f])


@pytest.mark.parametrize("held, how, lip, need, takes", [
    (False, None, None, 2.125, '1/8" reveal + 1" lip (both assumed)'), (None, None, None, 2.125, '1/8" reveal + 1" lip (both assumed)'),
    ("anchors", '"on anchors"', 1.0, 2.125, '1/8" reveal (assumed) + 1" lip'), ("anchors", '"on anchors"', 0.75, 1.875, '1/8" reveal (assumed) + 3/4" lip'),
    ("base", '"on its base"', 1.0, 1.125, '1/8" reveal (assumed) + 1" lip'), ("base", '"on its base"', 1.5, 1.625, '1/8" reveal (assumed) + 1 1/2" lip')])
def test_a1_what_the_panel_needs_by_how_the_sink_is_held(tmp_path, held, how, lip, need, takes):
    """The shop, 2026-12-26: "If the sink is still undermount but sitting on the base then 1 1/8" disrtance is good as installers dont need extra 1" for
    anchors installation". Facts stored before that say nothing of it: not known, so the anchors count, and the words name the other number."""
    f = held_facts(tmp_path / "t", held, how, **(dict(lip=lip, lip_how=f'"{lip} in" in the email', lip_known=True) if lip else {}))
    for k, (gap, loud) in enumerate(((need, False), (need - 1 / 16, True))):
        os.makedirs(str(tmp_path / str(k)))
        res = near_panel(tmp_path / str(k), f, gap)
        assert [x.level for x in found(res, "A1") if x.level != "INFO"] == (["CRITICAL"] if loud else [])
        (i,) = found(res, "A1", "INFO")
        assert i.numbers["held"] == (held or None) and i.numbers["need"] == pytest.approx(need) and f"(limit {tc.inch(need)})" in i.title
        (room,) = [ln for ln in i.lines if ln.startswith("The sink's room to the panel")]
        assert room.endswith(f'it sits on its base ({how}), so no anchors: {tc.inch(need)}.' if held == "base" else f'and 1" for the anchors: {tc.inch(need)}.')
    (c,) = found(res, "A1", "CRITICAL")
    assert (f"it needs {tc.inch(need)} on its base: {takes}. The templater" if held == "base" else
            f'it needs {tc.inch(need)}: {takes} + 1" for the anchors. The templater') in c.title
    assert ("If it sits on its base, 1 1/8\" is enough" in c.title) == (not held)                        # nobody said how: the number that would do


@pytest.mark.parametrize("gap", [1.0, 0.25])
def test_a1_a_farmhouse_sink_is_not_judged_against_the_panels(tmp_path, gap):
    """The shop, 2026-12-26: "this rule is not applicable to farmhouse sink as farmhouse is sitting on the base as well"."""
    res = near_panel(tmp_path, held_facts(tmp_path / "t", "farmhouse", "Moraware's form"), gap)
    (i,) = found(res, "A1")
    assert i.level == "INFO" and "to the cabinet panels (a farmhouse sink stands on its base: not judged)" in i.title and "need" not in i.numbers
    assert res["job"].sinks[0]["panel_limit"] is None


def test_a1_a_vanitys_panels_are_not_judged_however_its_sink_is_held(tmp_path):
    """Of this distance the shop said "It is applicable to kitchen"."""
    tp = dict(VANITY, boxes=[(20.5, 1.5, 19, 20.5)])                         # 1" from the sink to each panel
    f = facts(tmp_path / "t", [tp], name="demo - master")
    for held in ("anchors", "base", None):
        f["pieces"][0]["sink_boxes"][0].update(held=held, held_how="his words" if held else None)
        os.makedirs(str(tmp_path / str(held)))
        res = check(tmp_path / str(held), [laid(tp)], [f])
        assert flagged(res, "A1") == [] and "(a vanity's are not judged)" in found(res, "A1", "INFO")[0].title


@pytest.mark.parametrize("behind, upto, line, short", [
    (0.5, 96, "black wall line", None), (0.25, 96, "black wall line", '5 7/16"'),                       # 5 11/16" and 5 7/16" to the finished wall
    (1.5, 96, "black wall line", None), (2.0, 96, "red edge", '5 3/16"'),                                # up to 1 1/2" behind the red edge it is his wall line
    (0.5, 39, "black wall line", None), (0.5, 33, "red edge", '5 3/16"')])                                # behind 16" of the 30", behind 10" of them
def test_a1_the_wall_is_the_templaters_black_line(tmp_path, behind, upto, line, short):
    """The shop, 2026-12-26: "Yes. But if there is no black line then obviously agent will need to measure from red line". The sink stands 5.2" from the
    red edge; his black line runs `behind` it, up to `upto` along the wall (the sink from 23 to 53)."""
    f = facts(tmp_path / "t", [L_TOP])
    assert f["pieces"][0]["wall_lines"] == []
    f["pieces"][0]["wall_lines"] = [dict(kind="line", p0=[0, -behind], p1=[upto, -behind], color="black")]
    res = check(tmp_path, [laid(L_TOP, 90, sinks=[(23, 5.1875, 30, 16, 1.0)])], [f])                      # turned on its slab
    (i,) = found(res, "A1", "INFO")
    assert i.numbers["wall"] == pytest.approx(5.1875 + (behind if line == "black wall line" else 0.0), abs=1e-3)
    assert f"To the {line} behind it in the templater's drawing: " in " ".join(i.lines)
    assert [w.title.split(" is ")[1].split(" from ")[0] for w in wall_warnings(res)] == ([short] if short else [])


def test_the_facts_keep_his_wall_lines_and_how_the_sink_is_held(tmp_path):
    """Read from the drawing and the email by the template check, and used by the CNC check as they are. facts_version stays 1: a template stored before
    works as it did."""
    os.makedirs(str(tmp_path / "t"))
    tp = dict(L_TOP, lines=[((0, -0.125), (96, -0.125))])
    f = tc.facts(tc.run(synthetic.shaped(str(tmp_path / "t"), [tp], (), "demo - kitchen"), "The kitchen sink sits on its base."))
    p = f["pieces"][0]
    assert f["facts_version"] == 1 and [(s["p0"][1], s["p1"][1]) for s in p["wall_lines"]] == [(-0.125, -0.125)]
    b = p["sink_boxes"][0]
    assert (b["held"], b["held_how"]) == ("base", '"The kitchen sink sits on its base."')
    res = near_panel(tmp_path, json.loads(json.dumps(f)), 1.125, wall=5.375)
    assert flagged(res, "A1") == [] and "To the black wall line behind it" in " ".join(found(res, "A1", "INFO")[0].lines)


@pytest.mark.parametrize("email", ["Sink lip 1 in", "Sink lip 3/4 in, on anchors", "Sink lip 1 in, on its base", "Sink lip 1 1/2 in, on its base", None,
                                   "Farmhouse sink"])
@pytest.mark.parametrize("wall", [5.4375, 5.5])
def test_both_checks_judge_a_sink_alike(tmp_path, email, wall):
    """Task 85: "the same numbers in the CNC check": a customer's sink the templater drew, laid as he drew it. What the template check calls too close to a
    panel, or too close to the wall, the CNC check does too, and nothing else."""
    pieces, folder = [], tmp_path / "t"
    for k, gap in enumerate((0.8125, 0.875, 1.0625, 1.125, 1.5625, 1.625, 1.8125, 1.875, 2.0625, 2.125)):
        os.makedirs(str(folder / str(k)))
        os.makedirs(str(tmp_path / str(k)))
        tp = dict(L_TOP, sinks=[(20.0 + gap, wall, 30, 16, 1.0)])
        res = tc.run(synthetic.shaped(str(folder / str(k)), [tp], (), "demo - kitchen"), email)
        theirs = [f.severity for f in res["findings"] if f.severity == "CRITICAL"], [f.title for f in res["findings"] if "(R3w)" in f.title]
        ours = check(tmp_path / str(k), [laid(tp)], [tc.facts(res)])
        pieces.append((gap, bool(theirs[0]), bool(found(ours, "A1", "CRITICAL")), bool(theirs[1]), bool(wall_warnings(ours))))
    assert all(a == b and c == d for _, a, b, c, d in pieces), pieces
    need = {None: 2.125, "Sink lip 1 in": 2.125, "Sink lip 3/4 in, on anchors": 1.875, "Sink lip 1 in, on its base": 1.125,
            "Sink lip 1 1/2 in, on its base": 1.625, "Farmhouse sink": 0}[email]
    assert [a for _, a, *_ in pieces] == [gap < need for gap, *_ in pieces] and {c for *_, c, _ in pieces} == {wall < 5.5}


@pytest.mark.parametrize("email, drawn, takes", [
    (None, {}, '1/8" reveal + 1" lip (both assumed) + 1" for the anchors'), ("Sink lip 3/4 in", {}, '1/8" reveal (assumed) + 3/4" lip + 1" for the anchors'),
    (None, dict(sink_line=0.25), '1/4" reveal + 1" lip (assumed) + 1" for the anchors'), (None, dict(lip=0.5), '1/2" to the sink\'s outline + 1" for the anchors'),
    ("Sink lip 3/4 in", dict(sink_line=0.25), '1/4" reveal + 3/4" lip + 1" for the anchors'),
    ("Sink lip 1 in, on anchors", {}, '1/8" reveal (assumed) + 1" lip + 1" for the anchors'),
    ("Sink lip 1 in, on its base", {}, 'on its base: 1/8" reveal (assumed) + 1" lip'), ("1 1/8, yes", {}, 'on its base: 1/8" reveal (assumed) + 1 1/8" lip')])
def test_both_checks_say_the_same_of_a_sinks_room(tmp_path, email, drawn, takes):
    """Task 86, word for word (the shop, 2026-12-26: "Overall agent must keep that in mind always as well as CNC checker"): one sink 3/4" from its panel, in the
    templater's drawing and in the program that cuts it as he drew it."""
    os.makedirs(str(tmp_path / "t"))
    path = synthetic.sink_fit(str(tmp_path / "t"), **dict(dict(box=33.75, shift=2.625, lip=None, name="demo - kitchen"), **drawn))
    res = tc.run(path, email)
    (row,) = [f.email["note"] for f in res["findings"] if f.severity == "CRITICAL"]
    top = dict(pts=syn.rect(0, 0, 72, 25.5), radius={1: 0.25})
    box = res["survey"][0]["fit"]
    (c,) = found(check(tmp_path, [laid(top, sinks=[(20 + 33.75 - 0.75 - 27, 5, 27, 16, 0.5)])], [tc.facts(res)]), "A1", "CRITICAL")
    need = tc.inch(box["room"]["need"])
    then = "" if takes.startswith("on its") else ":"
    assert row.startswith('cut-out **3/4"** from the right panel, 6" from the left. ')
    assert c.title.startswith('Sink A1 is 3/4" from the right panel of the sink cabinet: ')
    assert f"Needs **{need}**{then} {takes}" in row and f"it needs {need}{then} {takes}. The templater" in c.title


# ---------------------------------------------------------------------------------------------------------------------
# Task 53: every mitered edge named; the templater's purple edges against the program's 45° cuts
# ---------------------------------------------------------------------------------------------------------------------
def mitered_check(tmp_path, colors, miter_edges, name="demo - kitchen top"):
    tp = dict(pts=syn.rect(0, 0, 40, 30), colors=colors)
    f = facts(tmp_path / "t", [tp], name=name)
    piece = syn.Piece([(x + 10, y + 10) for x, y in tp["pts"]], miter_edges=miter_edges)
    return check(tmp_path, [piece], [f], slab=(100, 70))


def test_a12_names_every_mitered_edge_and_what_the_piece_is_for(tmp_path):
    (i,) = found(mitered_check(tmp_path, "gggg", (1,)), "A12", "INFO")
    assert i.title == 'Miters: A\'s right edge, 30", step 2 (45.5°). A (40" × 30") is a waterfall or panel.'
    assert i.numbers["miters"] == [dict(side="right", step=2, length=30.0, angle=45.5)]
    (w,) = found(mitered_check(tmp_path / "w", "gggg", (1,), name="demo - waterfall"), "A12", "INFO")
    assert w.title.endswith("A (40\" × 30\") is a waterfall.")


@pytest.mark.parametrize("colors,miters,want", [
    ("gggg", (1,), [("CRITICAL", "right")]),         # a 45° cut where he drew no purple edge: it cannot be made square again
    ("gmgm", (), [("WARNING", "right"), ("WARNING", "left")]),   # purple edges cut square: they can still be mitered
    ("gmgm", (1, 3), []),                            # as he drew them
    ("mmmm", (0, 1, 2, 3), []),                      # mitered all round, as drawn
])
def test_a12_the_purple_edges_against_the_45_degree_cuts(tmp_path, colors, miters, want):
    res = mitered_check(tmp_path, colors, miters)
    got = [(f.level, f.numbers["side"]) for f in found(res, "A12") if f.level != "INFO"]
    assert sorted(got) == sorted(want)


def test_the_template_check_reads_purple_as_a_mitered_edge(tmp_path):
    """The templater draws a 45° miter in purple (magenta, colour 6): an edge of the piece, listed (R10) and in the email. The stored template of
    an apron and of a waterfall says so in its facts; the island's three other edges have no other side here."""
    os.makedirs(str(tmp_path / "t"), exist_ok=True)
    path = synthetic.shaped(str(tmp_path / "t"), [dict(pts=syn.rect(0, 0, 60, 40), colors="mmmm"),
                                                  dict(pts=syn.rect(0, 45, 60, 2.875), colors="gmmm")], (), "demo - kitchen")
    res = tc.run(path)
    labels = sorted(p.label for p in res["pieces"])
    assert labels == ['60" top', '60" x 2 7/8" miter']
    *asked, r10 = [f for f in res["findings"] if f.rule == "R10"]
    assert r10.title == "mitered edges (drawn purple): 5 with no other side here"
    assert [f.email["note"] for f in asked] == [f'**{size}"** · its other side is not in this drawing: where is it?' for size in (40, 60, 40)]
    assert "Mitered edges" not in {c["row"] for c in tc.to_dict(res)["checklist"]}                    # no ✓ for it
    f = tc.facts(res)
    assert [p["kind"] for p in f["pieces"]] == ["top", "apron"]
    assert not [x for x in res["findings"] if x.rule == "LEGEND"]                # purple is in the legend now
    (r6,) = [x for x in res["findings"] if x.rule == "R6" and x.piece == '60" top']
    assert r6.title == "corners: 0 with a radius, 0 square at a wall, 4 at a mitered edge, 0 flagged"
    top = next(p for p in f["pieces"] if p["kind"] == "top")
    assert [c["asks"] for c in top["corners"]] == ["mitered"] * 4 and not any(c["needs_radius"] for c in top["corners"])


# ---------------------------------------------------------------------------------------------------------------------
# Task 80: what hangs from a top at a mitered edge: "it is always 2 sides and they connect to each other during the install"
# ---------------------------------------------------------------------------------------------------------------------
# an island with an apron at its front and a waterfall at each end, as the templater's exploded view shows it: each 8" off its edge
ISLAND = dict(pts=syn.rect(0, 0, 90, 40), colors="mmgm", lines=[((0, 1.5), (90, 1.5)), ((0, 28), (90, 28))])
APRON = dict(pts=syn.rect(0, -11, 90, 3), colors="ggmg")
LEGS = [dict(pts=syn.rect(-44, 0, 36, 40), colors="gmgr"), dict(pts=syn.rect(98, 0, 36, 40), colors="grgm")]
# a counter whose apron goes down deeper in front of the sink
DEEPER = [dict(pts=syn.rect(200, 0, 70, 25), colors="mgrg", lines=[((200, 1.5), (270, 1.5))]),
          dict(pts=[(200, -11), (220, -11), (220, -19), (250, -19), (250, -11), (270, -11), (270, -8), (200, -8)], colors="ggggggmg")]


def test_an_apron_and_a_waterfall_have_their_own_kind_and_the_history_its_old_word(tmp_path):
    """The facts say what hangs from a top. A template read before has the same pieces, a plain strip as an apron, an apron with a deeper part and a
    waterfall as a top: what is kept of them (the key of the job's history) fits both, so a piece cut before the change is found again after it."""
    f = facts(tmp_path, [ISLAND, APRON, *LEGS, *DEEPER])
    assert [p["kind"] for p in f["pieces"]] == ["top", "apron", "waterfall", "waterfall", "top", "apron"] and f["facts_version"] == tc.FACTS_VERSION
    assert [p.get("strip") for p in f["pieces"]] == [None, True, False, False, None, False]
    was = [dict({k: v for k, v in p.items() if k != "strip"}, kind=kind) for p, kind in zip(f["pieces"], ("top", "apron", "top", "top", "top", "top"))]
    now, was = (template.from_data(x).pieces for x in (f, dict(f, pieces=was)))
    assert [p.key for p in now] == [p.key for p in was] and [p.by_shape for p in now] == ["top", "apron", "top", "top", "top", "top"]
    assert [p.name for p in now[:4]] == ['top 90" × 40"', 'miter 90" × 3"', 'waterfall 40" × 36"', 'waterfall 40" × 36"']      # as people read it (Task 81)


def test_a_program_that_cuts_the_island_and_leaves_its_apron_and_a_waterfall(tmp_path):
    """They are the second part of the job, by their template: still to cut. No corner of a plain apron is asked for a radius."""
    f = facts(tmp_path / "t", [ISLAND, APRON, *LEGS])
    later = [laid(APRON, at=(10.0, 60.0), cut=False), laid(LEGS[0], at=(110.0, 10.0), cut=False)]
    res = check(tmp_path, [laid(ISLAND, miter_edges=(0, 1, 3)), *later], [f], slab=(170, 90))
    said = " ".join(x.title for x in found(res, "S7"))
    assert "a miter by its template" in said and "a waterfall by its template" in said and not flagged(res, "S7", "T2", "T3")
    left = res["job"].record
    res = check(tmp_path, [laid(ISLAND, miter_edges=(0, 1, 3)), laid(APRON, at=(10.0, 60.0), miter_edges=(2,))], [f], slab=(170, 90))
    assert "Piece B: none of its 4 corners needs a radius." in [x.title for x in found(res, "A9")]
    assert not flagged(res, *OURS, "A12")
    # what a program left for later is told in the words used now, also from a record of before Task 81
    for o in left["later"]:
        o["why"] = str(o["why"]).replace("a miter by", "an apron by")
    assert any("an apron by its template" in o["why"] for o in left["later"])
    res = check(tmp_path, [laid(APRON, at=(10.0, 60.0), miter_edges=(2,))], [f], slab=(170, 90), so_far=[left], name="3001 Demo miter")
    (a,) = found(res, "A13", "INFO")
    assert "(a miter by its template" in a.lines[0] and "apron" not in report.text(res).lower()


@pytest.mark.parametrize("text, said", [
    ("An apron hangs there; the aprons' ends are mitred.", "A miter hangs there; the miters' ends are mitered."),
    ('kitchen apron 40 9/16" × 2 7/8", 3" deep apron', 'kitchen miter 40 9/16" × 2 7/8", 3" deep miter'),
    ('He wrote "left apron comes later", so the apron waits.', 'He wrote "left apron comes later", so the miter waits.'),
    ("“No aprons here” is his answer. Aprons, mitring, a mitre.", "“No aprons here” is his answer. Miters, mitering, a miter."),
    ("The apron-front sink, an apron sink and an apron front stay.", "The apron-front sink, an apron sink and an apron front stay."),
    ("a counter, a top of its template", "a counter, a top of its template"), ("", "")])
def test_the_shops_word_in_a_text_from_elsewhere(text, said):
    """An older record's or the AI's (the shop, 2026-12-24: "dont call it apron. Just Miter"). A quote stays, an apron-front sink keeps its name."""
    assert just_miter(text) == said


def test_a_waterfall_is_told_by_the_drawing_whatever_its_name(tmp_path):
    """Its template is called "kitchen": the purple edge and the red one on the floor say what it is."""
    f = facts(tmp_path / "t", [ISLAND, APRON, *LEGS])
    res = check(tmp_path, [laid(LEGS[1], miter_edges=(3,))], [f], name="3001 Demo leg")
    assert match(res).piece.name == 'waterfall 40" × 36"'
    (i,) = found(res, "A12", "INFO")
    assert i.title.endswith('A (36" × 40") is a waterfall.')


def test_an_islands_apron_is_no_stone_splash_on_the_wall(tmp_path):
    """The email says tile. The kitchen's drawing has an island with an apron beside the counter: 5 1/4" behind the sink is fine with tile."""
    os.makedirs(str(tmp_path / "t"))
    beside = [dict(p, pts=[(x + 160, y) for x, y in p["pts"]], lines=[tuple((x + 160, y) for x, y in ln) for ln in p.get("lines", ())])
              for p in (ISLAND, APRON, *LEGS)]
    for n, (more, stone) in enumerate((([], False), (beside, False), ([STRIP_AWAY], True))):
        f = tc.facts(tc.run(synthetic.shaped(str(tmp_path / "t"), [L_TOP, *more], (), "demo - kitchen"), "tile backsplash"))
        os.makedirs(str(tmp_path / str(n)))
        assert bool(wall_warnings(check(tmp_path / str(n), [laid(L_TOP, sinks=[(23, 5.25, 30, 16, 1.0)])], [f]))) == stone


STRIP_AWAY = dict(pts=syn.rect(0, 80, 60, 4), colors="grrr")      # a 4" splash, drawn over the counter
