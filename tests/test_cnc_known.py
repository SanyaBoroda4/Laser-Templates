"""Tests of the CNC check of a program with no template of the templater's (Task 71, cnc/known.py): the stone behind a
sink and three faucet holes against what the caller knows of the job, what could not be checked, and nothing of it for the
shop's own programs. Every job is made up."""
import json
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
from cnc import closeups, cnc_check, known, report  # noqa: E402

NOTHING = dict(job=False, wall={}, faucet={}, sink="", installed="")


def job(deep=25.5, front=4.0, sink=(28.0, 16.0), r=1.0, holes=(), wide=80.0, turn=False):
    """A plain top with one sink cut-out `front` inches from an edge, and round holes (x from the sink's middle, y from its
    back) behind it."""
    x, y = 10.0, 10.0
    w, h = sink
    cuts = [syn.Cutout(x + 26, y + front, w, h, r=r)] + [syn.Cutout(x + 26 + w / 2 + dx - 0.6875, y + front + h + dy - 0.6875, 1.375, 1.375, round=True)
                                                          for dx, dy in holes]
    return syn.Job(name="made-up top", slab=syn.scan(120, 60), pieces=[syn.Piece(syn.rect(x, y, wide, deep), cutouts=cuts, part="Part1")])


def run(tmp_path, j, templates=(), **given):
    prog, lay = syn.write(str(tmp_path), j)
    return report.to_dict(cnc_check.check(prog, lay, templates=list(templates), known=dict(NOTHING, **given)))


def of(data, rule, level=None):
    return [f for f in data["findings"] if f["rule"] == rule and (level is None or f["level"] == level)]


@pytest.mark.parametrize("deep, wall, says", [
    (25.25, None, 'Cut-out A1 (28" × 16") has 5 1/4" of stone behind it at the most: a faucet and a stone splash need 5 1/2".'),
    (25.4375, None, 'Cut-out A1 (28" × 16") has 5 7/16" of stone behind it at the most: a faucet and a stone splash need 5 1/2".'),
    (25.5, None, None), (25.48, None, None),                                          # 5 1/2", and what reads 5 1/2": just enough
    (24.75, dict(behind="tile", said="Tile"), None),                                  # tile: 4 3/4" is enough
    (24.6875, dict(behind="tile", said="Tile"), 'Cut-out A1 (28" × 16") has 4 11/16" of stone behind it at the most: a faucet and tile need 4 3/4".'),
    (25.25, dict(behind="stone", said='4"'), 'Cut-out A1 (28" × 16") has 5 1/4" of stone behind it at the most: a faucet and a stone splash need 5 1/2".'),
])
def test_the_stone_behind_a_kitchen_sink(tmp_path, deep, wall, says):
    d = run(tmp_path, job(deep=deep), job=True, wall=dict(kitchen=wall) if wall else {})
    got = of(d, "M1")
    assert len(got) == 1 and got[0]["topic"] == "Sink" and got[0]["piece"] == "A1"
    assert ([f["title"] for f in got if f["level"] == "WARNING"] or [None]) == [says]
    said = " ".join(got[0]["lines"])
    assert "the deeper side is taken as the back" in said and "The other side has 4\"." in said
    assert (f"Backsplash \"{wall['said']}\"" in said) if wall else ("a stone splash is assumed" in said)
    if says:                                             # its picture says the distance and the limit
        ids = [f["id"] for f in got]
        out = closeups.pictures(d, str(tmp_path / "pics"), dict(name="x", kind="problems", show=ids))
        assert [p["id"] for p in out["photos"]] == ids and out["failed"] == []


def test_a_vanity_has_its_own_limit_and_the_deeper_side_counts(tmp_path):
    narrow = dict(sink=(17.0, 12.5), r=1.75, wide=60.0)
    assert [f["title"] for f in of(run(tmp_path, job(deep=21.0, front=4.0, **narrow), job=True), "M1", "WARNING")] == [
        'Cut-out A1 (17" × 12 1/2") has 4 1/2" of stone behind it at the most: a vanity needs 5".']
    assert of(run(tmp_path, job(deep=22.0, front=4.0, **narrow), job=True), "M1", "WARNING") == []
    # laid the other way up on the slab: the deeper side is the same one
    assert of(run(tmp_path, job(deep=22.0, front=5.5, **narrow), job=True), "M1", "WARNING") == []


def test_no_cooktop_no_drop_in_and_no_small_cut_out_is_taken_for_an_undermount_sink(tmp_path):
    assert of(run(tmp_path, job(front=2.5, sink=(28.5, 19.5), r=0.8), job=True), "M1") == []          # as deep as a cooktop
    assert of(run(tmp_path, job(front=3.0, sink=(30.0, 18.25), r=0.0), job=True), "M1") == []         # square corners
    assert of(run(tmp_path, job(sink=(4.0, 2.5), r=0.0), job=True), "M1") == []                       # an outlet
    assert of(run(tmp_path, job(deep=24.0), job=True, installed="Drop-In"), "M1") == []


HOLES_8, HOLES_4 = [(-4.0, 2.25), (0.0, 2.25), (4.0, 2.25)], [(-2.0, 2.25), (0.0, 2.25), (2.0, 2.25)]


@pytest.mark.parametrize("holes, said, level, words", [
    (HOLES_8, '3 Holes 8" Spread', "INFO", 'The 3 faucet holes at A1 are 8" apart, the outer two, as Moraware\'s form says.'),
    (HOLES_4, "vanities 3 holes 8'' spread", "WARNING", 'The 3 faucet holes at A1 are 4" apart, the outer two; Moraware\'s form says 8".'),
    (HOLES_8, "Kitchen - Single", "WARNING", "3 faucet holes at A1; Moraware's form says a single one."),
    (HOLES_8, "on site", None, None),                                                  # nothing to compare with
    (HOLES_8, None, None, None),
    (HOLES_8[:2], "Single", None, None),                                               # a faucet and a soap dispenser: not a row of three
])
def test_three_faucet_holes_against_the_form(tmp_path, holes, said, level, words):
    d = run(tmp_path, job(deep=26.5, holes=holes), job=True, faucet=dict(kitchen=said) if said else {})
    got = of(d, "M2")
    assert [(f["level"], f["title"]) for f in got] == ([(level, words)] if level else [])
    if got:
        assert got[0]["topic"] == "Faucet holes" and len(got[0]["piece"].split(", ")) == 3 and got[0]["at"]


def test_another_templaters_square_corners_are_one_line(tmp_path):
    """Task 71: he draws a radius where he wants one; a top with four corners he left square is one line, with all of them on
    its picture (since Task 74 one line for the program). For the templater's own drawing it stays a line per corner."""
    import synthetic
    import template_check as tc
    G = synthetic.G
    d, m = synthetic._doc()
    pts = [(0, 0), (60, 0), (60, 18), (38, 18), (38, 30), (0, 30)]
    for k, a in enumerate(pts):
        m.add_line(a, pts[(k + 1) % 6], dxfattribs=G)
    facts = tc.safe_facts(tc.run(synthetic._save(d, str(tmp_path), "roe - island")))
    j = syn.Job(name="made-up island", slab=syn.scan(90, 50), pieces=[syn.Piece([(x + 10, y + 10) for x, y in pts], part="Part1")])
    d = run(tmp_path, j, templates=[facts], job=True)
    (f,) = of(d, "A9", "WARNING")
    n = f["numbers"]["square"]
    assert n >= 5 and f["title"] == f"{n} exposed corners are square and need a radius: A." and f["piece"] == "A" and f["numbers"]["each"] == {"A": n}
    assert len(f["lines"]) == 1 and f["lines"][0].count("(") == n + 1 and f["lines"][0].endswith('square in the templater\'s drawing "roe - island" too.')
    out = closeups.pictures(d, str(tmp_path / "pics"), dict(name="x", kind="problems", show=[f["id"]]))
    assert [p["id"] for p in out["photos"]] == [f["id"]] and out["failed"] == []
    prog, lay = syn.write(str(tmp_path), j)
    assert len(of(report.to_dict(cnc_check.check(prog, lay, templates=[facts])), "A9", "WARNING")) == n


def test_of_two_halves_of_one_island_the_one_with_the_sink_is_it(tmp_path):
    """Task 71: an island cut by a seam exactly in its middle, a sink in one half: both halves fit the outline alike, and the
    cut-outs say which one it is. (The half without the sink was taken, and the sink was "not in the drawing".)"""
    import synthetic
    import template_check as tc
    G, R = synthetic.G, synthetic.R
    d, m = synthetic._doc()
    for a, b in (((0, 0), (120, 0)), ((120, 0), (120, 44)), ((120, 44), (0, 44)), ((0, 44), (0, 0))):
        m.add_line(a, b, dxfattribs=G)
    m.add_line((60, 0), (60, 44), dxfattribs=R)                          # the seam
    synthetic._box(m, 78, 8, 106, 24, G)                                 # the sink, in the right half
    facts = tc.safe_facts(tc.run(synthetic._save(d, str(tmp_path), "roe - island")))
    assert len(facts["pieces"]) == 1 and len(facts["pieces"][0]["seams"]) == 1
    halves = [syn.Piece(syn.rect(6, 4, 60, 44), part="Part1"), syn.Piece(syn.rect(80, 4, 60, 44), cutouts=[syn.Cutout(98, 12, 28, 16)], part="Part2")]
    for order in (halves, halves[::-1]):
        d = run(tmp_path, syn.Job(name="made-up halves", slab=syn.scan(150, 60), pieces=order), templates=[facts], job=True)
        assert of(d, "A10", "WARNING") == [] and len({p["template"]["piece"] for p in d["pieces"]}) == 2
    # half the blade added at the seam: only the other half fits, by accident; nothing is claimed of the sink
    halves[1] = syn.Piece(syn.rect(80, 4, 60.04, 44), cutouts=[syn.Cutout(98, 12, 28, 16)], part="Part2")
    d = run(tmp_path, syn.Job(name="made-up halves", slab=syn.scan(150, 60), pieces=halves), templates=[facts], job=True)
    assert of(d, "A10", "WARNING") == [] and any("two parts of the same size" in f["title"] for f in of(d, "A10", "INFO"))


def test_what_could_not_be_checked_and_why(tmp_path):
    d = run(tmp_path, job(), job=True)
    assert [(x["what"], x["why"]) for x in d["not_checked"]] == [("sink fit", "no cabinet size"), ("sizes", "no template")]        # it has an X
    assert d["not_checked"][0]["of"] == ["A1"] and d["not_checked"][1]["of"] == ["A"]
    plain = run(tmp_path, syn.Job(name="plain", slab=syn.scan(120, 60), pieces=[syn.Piece(syn.rect(10, 10, 80, 25), part="Part1")]))
    assert [x["what"] for x in plain["not_checked"]] == ["sizes"]
    bare = run(tmp_path, syn.Job(name="bare", slab=syn.scan(120, 60), pieces=[syn.Piece(syn.rect(4, 4, 80, 25), x=False), syn.Piece(syn.rect(4, 40, 80, 4), x=False)]))
    assert [(x["what"], x["why"]) for x in bare["not_checked"]] == [("sizes", "no template"), ("corners of A", "no X marks")]       # B is a splash
    prog, _ = syn.write(str(tmp_path), job())
    alone = report.to_dict(cnc_check.check(prog, None, known=dict(NOTHING)))
    assert alone["not_checked"] == [dict(what="the pieces and the slab", why="no layout came with the program")]


def test_the_shops_own_programs_are_checked_and_reported_as_before(tmp_path):
    prog, lay = syn.write(str(tmp_path), job(deep=24.0, holes=HOLES_4))
    res = cnc_check.check(prog, lay, templates=[])
    d = report.to_dict(res)
    assert of(d, "M1") == [] and of(d, "M2") == [] and d["known"] is None and "WHAT IS KNOWN" not in d["report"] and "Not checked" not in d["report"]
    assert d["not_checked"]                              # said to the service alone, for WhatsApp's line
    with_known = run(tmp_path, job(deep=24.0, holes=HOLES_4), job=True, wall=dict(kitchen=dict(behind="tile", said="Tile")), sink="Customer's Sink")
    block = with_known["report"].split("WHAT IS KNOWN OF THE JOB\n")[1].split("\n\n")[0].splitlines()
    assert block == ['  Moraware\'s forms: Backsplash "Tile" (kitchen); Sink "Customer\'s Sink"',
                     "  Not checked: sink fit (no cabinet size); sizes (no template)"]


def test_the_command_line_takes_what_is_known_as_data(tmp_path):
    prog, lay = syn.write(str(tmp_path), job(deep=24.0))
    given = tmp_path / "known.json"
    given.write_text(json.dumps(dict(job=True, wall=dict(kitchen=dict(behind="tile", said="  Tile \n please "), attic=dict(behind="x", said="y")),
                                     faucet=dict(kitchen=7), extra=dict(a=1))), encoding="utf-8")
    assert known.read(given) == dict(job=True, wall=dict(kitchen=dict(behind="tile", said="Tile please")), faucet=dict(kitchen="7"), sink="", installed="")
    done = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "cnc", "cnc_check.py"), prog, lay, "--json", "--known", str(given)],
                          capture_output=True, timeout=60)
    d = json.loads(done.stdout)
    assert [f["title"] for f in of(d, "M1", "WARNING")] == ['Cut-out A1 (28" × 16") has 4" of stone behind it at the most: a faucet and tile need 4 3/4".']
    given.write_text("[1, 2]", encoding="utf-8")
    bad = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "cnc", "cnc_check.py"), prog, lay, "--known", str(given)], capture_output=True, timeout=60)
    assert bad.returncode == 1 and b"Not checked" in bad.stderr
