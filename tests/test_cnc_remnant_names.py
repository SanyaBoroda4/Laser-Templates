"""Task 63 (2026-12-16): a program of the shop's job was skipped as another manager's. The CNC programmer had drawn a
remnant (no slab number) on the piece layers with five boxes on its edge, so the check took the remnant for a piece and
the five pieces for its cut-outs; and the file name carried the customer's name as Moraware has it, not as the templater
wrote it. Made-up jobs only: the real program is in the private repo.

- the customer's name in Moraware counts: a file name with every word of it is the shop's (cnc/link.py: every_word, crm_in);
- a remnant drawn on the piece layers, with boxes on its edge that no cut runs along, is the slab (cnc/layout.py:
  _slab_marks); the boxes are part of its drawing, never pieces, and their stone is not counted;
- the templater's round holes are cut-outs of his drawing (checker/template_check.py: cutout_loops), compared with the
  program's (A10) and never judged as a sink (A1).
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import cnc_synthetic as syn  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc import cnc_check, layout, link, report  # noqa: E402
from test_cnc import dxf, found, square  # noqa: E402
from test_cnc_templates import facts  # noqa: E402

FLAGGED = ("CRITICAL", "WARNING", "CHECK")


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)


# ---------------------------------------------------------------------------------------------------------------------
# the customer's name in Moraware
# ---------------------------------------------------------------------------------------------------------------------
def test_a_file_name_with_every_word_of_the_moraware_name_names_that_customer():
    assert link.every_word("Jane Roesmith", "Jane Roesmith")
    assert link.every_word("Jane Roesmith", "Roesmith Jane kitchen_2")               # in any order
    assert link.every_word("Jane Roesmith", "3012 jane_ROESMITH vanity")
    assert not link.every_word("Jane Roesmith", "Jane R kitchen")                    # the templater's short name is not enough
    assert not link.every_word("Al Bo", "Al Bo kitchen")                             # no word of three letters names nobody
    assert link.crm_in(["Jane Roesmith", "Jane Roesmith Lane"], "Jane Roesmith Lane_2") == "Jane Roesmith Lane"   # the longest
    assert link.crm_in(["Jane Roesmith"], "3012 Roesmith kitchen") is None


# ---------------------------------------------------------------------------------------------------------------------
# a remnant drawn on the piece layers with boxes on its edge
# ---------------------------------------------------------------------------------------------------------------------
def remnant_dxf():
    """A 40" remnant at 0,0 on the piece layer, two pieces on it, and four boxes on its edge: one in a corner, three
    side by side round the other corner, the middle one touching what is left of the remnant only at a corner (as in the
    CNC programmer's drawing)."""
    return dxf(*square("APS_GEOMETRY", 0, 0, 40), *square("APS_GEOMETRY", 5, 5, 10), *square("APS_GEOMETRY", 20, 5, 10),
               *square("APS_GEOMETRY", 0, 36, 4), *square("APS_GEOMETRY", 28, 34, 6), *square("APS_GEOMETRY", 34, 34, 6),
               *square("APS_GEOMETRY", 34, 28, 6))


def test_a_remnant_with_boxes_on_its_edge_is_the_slab_and_its_boxes_no_pieces():
    lay = layout.parse(remnant_dxf(), cuts=[])
    assert lay.slab_source == "drawn" and lay.slab.bounds == pytest.approx((0, 0, 40, 40))
    assert len(lay.slab_marks) == 4 and len(lay.pieces) == 2 and all(o.size == pytest.approx((10, 10)) for o in lay.pieces)
    assert lay.slab.area == pytest.approx(1600 - 16 - 3 * 36)                   # their stone is not the slab's
    # the program's cuts not known: as before, the remnant is a piece and the boxes too
    lay = layout.parse(remnant_dxf())
    assert lay.slab is None and not lay.slab_marks and len(lay.pieces) == 5
    # a box along which the program cuts is a piece, not a mark: then nothing is taken for the slab
    from shapely.geometry import LineString
    along = [LineString([(0.0, 36.0), (4.0, 36.0)]), LineString([(4.0, 36.0), (4.0, 40.0)])]
    lay = layout.parse(remnant_dxf(), cuts=along)
    assert lay.slab is None


def test_the_check_of_a_remnant_with_boxes_reads_its_pieces(tmp_path):
    job = syn.remnant()                                  # the vanity on an 86" x 37" remnant drawn by hand
    job.lines = [(syn.chain(syn.rect(0, 32, 3, 5)), 3), (syn.chain(syn.rect(78, 30, 8, 7)), 3), (syn.chain(syn.rect(74, 33, 4, 4)), 3)]
    prog, lay = syn.write(str(tmp_path), job)
    res = cnc_check.check(prog, lay)
    st, lay_ = res["st"], res["lay"]
    assert lay_.slab_source == "drawn" and len(lay_.slab_marks) == 3
    assert [round(r.outline.own[0], 3) for r in st.pieces] == [60.0] and not [f for f in res["findings"] if f.level == "CRITICAL"]
    text = report.text(res)
    assert ('Slab: 86" × 37", drawn on the piece layers; with 3 boxes drawn on its edge (3" × 5", 4" × 4", 8" × 7"): '
            "part of its drawing, not pieces") in text
    assert not found(res, "A7", "WARNING") and not found(res, "S7")
    assert report.to_dict(res)["layout"]["slab"]["marks"] and len(report.to_dict(res)["layout"]["slab"]["marks"]) == 3
    # the shapes the shop's templates are looked up with: the vanity only
    shapes = cnc_check.shapes(prog, lay)["shapes"]
    assert len(shapes) == 1 and shapes[0][1:3] == pytest.approx([60.0, 22.0])


def test_open_lines_of_the_remnants_own_drawing_are_not_open_outlines():
    stub = [["  0", "LINE", " 62", 3, "  8", "APS_GEOMETRY", " 10", 28.0, " 20", 34.0, " 11", 28.0, " 21", 30.0]]   # off a box, ending free
    lay = layout.parse(remnant_dxf().replace("  0\r\nENDSEC", "\r\n".join(str(x) for x in stub[0]) + "\r\n  0\r\nENDSEC"), cuts=[])
    assert lay.slab_source == "drawn" and not lay.loose_ends and len(lay.slab_loose) == 1


# ---------------------------------------------------------------------------------------------------------------------
# the templater's round holes
# ---------------------------------------------------------------------------------------------------------------------
NICHE = dict(pts=syn.rect(0, 0, 30, 10), colors="grrr", radius={1: 0.25}, holes=[(5.0, 5.0, 1.375), (25.0, 5.0, 1.375)])   # one round corner: one way


def test_round_holes_are_cut_outs_of_the_templaters_drawing(tmp_path):
    f = facts(tmp_path, [NICHE], name="demo - niches")
    (p,) = f["pieces"]
    assert [(c["id"], c["kind"], c["name"], c["polished"]) for c in p["cutouts"]] == [
        ("p1c1", "hole", 'hole 1 3/8" round', False), ("p1c2", "hole", 'hole 1 3/8" round', False)]
    assert p["cutouts"][0]["size"] == pytest.approx([1.375, 1.375], abs=0.01) and p["cutouts"][0]["outline"][0]["kind"] == "circle"
    os.makedirs(str(tmp_path / "again"))
    res = tc.run(synthetic.shaped(str(tmp_path / "again"), [NICHE], (), "demo - niches"))
    assert [(c["id"], c["name"]) for c in tc.cutout_list(res)] == [("p1c1", "hole 1"), ("p1c2", "hole 2")]


def test_holes_cut_as_drawn_are_compared_and_never_judged_as_a_sink(tmp_path):
    tpl = dict(facts=facts(tmp_path / "t", [NICHE], name="demo - niches"), received="2026-12-01T10:00:00Z", source="demo - niches")
    piece = syn.Piece(syn.rect(20, 20, 30, 10), radius={1: 0.25}, cutouts=[syn.Cutout(24.3125, 24.3125, 1.375, 1.375, round=True),
                                                                          syn.Cutout(44.3125, 24.3125, 1.375, 1.375, round=True)])
    job = syn.Job(name="made-up niches", slab=syn.scan(90, 50), pieces=[piece])
    for d in ("p", "q"):
        os.makedirs(str(tmp_path / d))
    prog, lay = syn.write(str(tmp_path / "p"), job)
    res = cnc_check.check(prog, lay, templates=[tpl])
    assert not [f for f in res["findings"] if f.level in FLAGGED and f.rule in ("A1", "A10")]
    (line,) = [f for f in found(res, "A10", "INFO") if f.title.startswith("Outlets on piece A") or f.title.startswith("Cut-outs on piece A")]
    assert "2 of 2 as the templater drew them, nothing added" in line.title
    assert sum(1 for f in found(res, "A1", "INFO") if "a round hole" in f.title) == 2
    # one hole left out of the program: the usual question, will it be cut on site?
    job.pieces[0].cutouts = job.pieces[0].cutouts[:1]
    prog, lay = syn.write(str(tmp_path / "q"), job)
    res = cnc_check.check(prog, lay, templates=[tpl])
    (miss,) = found(res, "A10", "WARNING")
    assert "hole 2" in miss.title and "will it be cut on site?" in miss.title
