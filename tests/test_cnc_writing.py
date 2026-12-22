"""Tests of the words the CNC programmer writes (Task 73): TEXT in the layout, the texts of the CAM's own drawing (.asd), and words that
are only strokes in the layout; one word per place; what his marks mean and where they stand on the sheet; and yellow strokes on a
piece layer that are writing, never an open line, a piece or a hole. Every drawing and every word's place is made up.
"""
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
from cnc import asd, layout, report, writing  # noqa: E402
from test_cnc import flagged, found, run  # noqa: E402

LINE = lambda *pts: [("line", a, b, 0) for a, b in zip(pts, pts[1:])]        # noqa: E731


def drawn(word, x, y, quarter=0, color=2):
    """A hand-typed word's strokes for Job.lines: on the piece layer, each a line of its own."""
    return [([e], color) for e in syn.typed(word, x, y, quarter)]


def marks(res, label="A"):
    return [(m["kind"], m["side"]) for m in res["st"].by_label(label).outline.marks if m["kind"] != "exposed"]


def checked(tmp_path, job, name="x", texts=None, **kw):
    folder = tmp_path / name
    folder.mkdir()
    if texts is not None:
        syn.asd_file(str(folder / (job.name + ".asd")), texts=texts)
    return run(folder, job, **kw)


# ---------------------------------------------------------------------------------------------------------------------
# a word broken up into strokes on a piece layer
# ---------------------------------------------------------------------------------------------------------------------
def test_a_word_broken_up_on_the_piece_layer_is_writing_and_no_open_line(tmp_path):
    """The case (the shop, 2026-12-22: "F5 - F17 is absolute noise and should be avoided for future"): the letters of "Miter", yellow,
    on the piece layer. Read as lines they were fifteen WARNINGs."""
    job = syn.vanity(sink=False)
    job.lines = drawn("Miter", 60.0, 28.6)
    res = checked(tmp_path, job)
    assert not found(res, "A7", "WARNING") and not res["lay"].loose_ends and not res["lay"].unread
    assert [r.label for r in res["st"].rings] == ["A", "B"]                      # no piece and no hole of them either
    assert marks(res) == [("miter", "top")]                                      # and it is read: the edge it stands at
    assert [f.rule for f in flagged(res)] == ["A12"]                             # (which is cut straight here)
    job.lines = drawn("Miter", 60.0, 28.6, color=7)                              # the same strokes in white are lines, as ever
    assert len(found(checked(tmp_path, job, "white"), "A7", "WARNING")) == 15


@pytest.mark.parametrize("line, why", [
    (LINE((40.0, 20.0), (42.3, 20.0)), "longer than 1 1/2 inches"),
    (LINE((40.0, 8.0), (40.0, 9.2)), "it touches a longer line, the edge of the top"),
    (LINE((40.0, 20.0), (41.0, 20.0), (41.0, 22.5)), "it hangs together with a longer line"),
])
def test_a_yellow_line_that_is_no_writing_stays_an_open_line(tmp_path, line, why):
    job = syn.vanity(sink=False)
    job.lines = [(line, 2)]
    res = checked(tmp_path, job)
    assert found(res, "A7", "WARNING") and res["lay"].loose_ends, why


def test_a_small_yellow_hole_the_program_cuts_is_a_hole(tmp_path):
    """A closed yellow shape of short lines is writing only when no cut runs along it."""
    hole = syn.Cutout(40, 18, 1.2, 1.2)
    job = syn.Job(name="made-up yellow hole", slab=syn.scan(86, 40), pieces=[syn.Piece(syn.rect(13, 8, 60, 22), radius={0: 0.25}, cutouts=[hole])])
    yellow = lambda rows: [(ch, 2 if color == 1 else color) for ch, color in rows]      # noqa: E731
    res = checked(tmp_path, job, edit_layout=yellow)
    assert [c.label for c in res["st"].cutouts] == ["A1"] and not found(res, "C3")
    bare = syn.Job(name=job.name, slab=job.slab, pieces=[syn.Piece(job.pieces[0].pts, radius={0: 0.25})], lines=[(syn.cutout_chain(hole), 2)])
    res = checked(tmp_path, bare, "not cut")
    assert res["st"].cutouts == [] and flagged(res) == []


def test_writing_that_cannot_be_read_is_one_line_of_the_report_and_no_finding(tmp_path):
    job = syn.vanity(sink=False)
    job.lines = [(LINE((40.0, 15.0), (41.2, 15.0)), 2), (LINE((40.3, 16.0), (41.0, 16.6)), 2)]
    res = checked(tmp_path, job)
    assert flagged(res) == [] and res["lay"].unread and not res["lay"].loose_ends
    said = [ln.strip() for ln in report.text(res).splitlines() if "could not be read" in ln]
    assert said == ["Writing in the layout that could not be read: 2 places, (40.60, 15.00), (40.65, 16.30)"]
    assert not any("writing" in f.title.lower() for f in res["findings"])


# ---------------------------------------------------------------------------------------------------------------------
# three sources, one word per place
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("source", ["text", "asd", "strokes", "all three"])
def test_a_word_is_read_from_each_source_and_counts_once(tmp_path, source):
    job = syn.vanity(sink=False)
    texts, kw = None, {}
    if source in ("text", "all three"):
        job.texts = [("TEXTSLAYER", 40, "Seam", 60.0, 28.4, 1.0)]
    if source in ("asd", "all three"):
        texts = [("Seam", (60.0, 28.4, 64.3, 29.4))]                             # typed by hand: at (0, 0) in the .asd, its place is its box
    if source in ("strokes", "all three"):
        kw = dict(edit_text=syn.on_layer("TEXT", *[[e] for e in syn.typed("SEAM", 60.0, 28.4)]))
    res = checked(tmp_path, job, texts=texts, **kw)
    assert marks(res) == [("seam", "top")] and flagged(res) == []


@pytest.mark.parametrize("quarter", [0, 1, 2, 3])
@pytest.mark.parametrize("word", sorted(writing.WORDS))
def test_every_word_is_read_from_its_strokes_whichever_way_it_is_turned(tmp_path, word, quarter):
    _, path = syn.write(str(tmp_path), syn.vanity(sink=False), edit_text=syn.on_layer("TEXT", *[[e] for e in syn.typed(word, 30.0, 12.0, quarter)]))
    strokes = [writing.stroke(s) for s in layout.read(path).text_strokes]
    words, rest = writing.read(strokes)
    assert [w for w, _, _ in words] == [word] and rest == [] and len(strokes) == len(writing.WORDS[word])
    assert words[0][2] % 2 == quarter % 2                                        # an X looks the same upside down
    assert word not in [w for w, _, _ in writing.read(strokes[:-1])[0]]          # a stroke short: not the word


def test_the_texts_of_the_cams_drawing_are_found_by_their_whole_record(tmp_path):
    path = str(tmp_path / "x.asd")
    syn.asd_file(path, texts=[("Seam", (1.0, 2.0, 5.0, 3.0)), ('Move Slab 6" --->', (10.0, 2.0, 25.0, 3.0), (10.0, 2.0), 90.0)])
    assert asd.texts(path) == [dict(text="Seam", ins=(0.0, 0.0), box=(1.0, 2.0, 5.0, 3.0), rot=None, hand=True),
                               dict(text='Move Slab 6" --->', ins=(10.0, 2.0), box=(10.0, 2.0, 25.0, 3.0), rot=90.0, hand=False)]
    assert asd.blade(path)["name"] == "TERMINATOR"                               # the blade is still read beside them
    data = open(path, "rb").read()
    k = data.index("Seam".encode("utf-16-le")) - 4                               # its length says 7 letters: no text is made of it
    open(path, "wb").write(data[:k] + b"\x07" + data[k + 1:])
    assert [t["text"] for t in asd.texts(path)] == ['Move Slab 6" --->']
    open(path, "wb").write(data[:data.index("Move".encode("utf-16-le")) + 9])    # cut off in the middle of a record
    assert [t["text"] for t in asd.texts(path)] == ["Seam"]
    assert asd.texts(str(tmp_path / "missing.asd")) is None


# ---------------------------------------------------------------------------------------------------------------------
# his notes
# ---------------------------------------------------------------------------------------------------------------------
def test_his_other_words_are_notes_those_for_the_operator_first(tmp_path):
    job = syn.vanity(sink=False)
    job.texts = [("TEXTSLAYER", 40, "Grain up", 20.0, 37.0, 1.0), ("TEXTSLAYER", 40, 'Move Slab 6" --->', 40.0, 37.0, 1.0)]
    hand = [("Keep cutoff for miters", (2.0, 36.0, 12.0, 37.0)), ("USE BLOCKS 3 AND 5", (70.0, 34.0, 84.0, 35.0)),
            ("Part 12", (1, 1, 4, 2)), ("SlabID 9000002", (1, 3, 4, 4)), ("12", (1, 5, 2, 6)), ("B", (1.0, 5.0, 2.0, 6.0), (1.0, 5.0), 0.0)]
    res = checked(tmp_path, job, texts=hand)
    said = [(n["text"], n["operator"]) for n in res["lay"].said]
    assert sorted(said[:3]) == sorted([('Move Slab 6" --->', True), ("Keep cutoff for miters", True), ("USE BLOCKS 3 AND 5", True)])
    assert said[3:] == [("Grain up", False)]                                     # no part number, no slab ID, no number, none of the table's letters
    assert report.to_dict(res)["said"][0]["operator"] is True and flagged(res) == []
    text = report.text(res)
    assert all(f'"{w}"' in text for w, _ in said)


# ---------------------------------------------------------------------------------------------------------------------
# on the sheet
# ---------------------------------------------------------------------------------------------------------------------
def test_the_sheet_writes_his_marks_along_their_edges(tmp_path):
    """"Seam" in teal and "Miter" in purple; X and # small and grey, one per straight edge, none at a rounded corner."""
    import matplotlib.pyplot as plt
    from cnc import picture
    job = syn.vanity()
    pts = job.pieces[0].pts
    job.texts = syn.edge_marks(pts, (1,), "Seam") + syn.edge_marks(pts, (3,), "Miter") + syn.edge_marks(pts, (2,), "#") + syn.edge_marks(pts, (2,), "#", inside=0.9)
    corner = (pts[0][0] + 0.35, pts[0][1] + 0.35)                                # an X at the arc of the rounded front corner
    job.texts.append(("TEXTSLAYER", 40, "X", corner[0], corner[1], 1.38))
    res = checked(tmp_path, job)
    fig, ax, lay = picture.draw(res)
    try:
        by = {}
        for t in ax.texts:
            by.setdefault(t.get_text(), []).append(t)
        assert [t.get_color() for t in by["Seam"]] == [picture.SEAM] and [t.get_color() for t in by["Miter"]] == [picture.MITER_EDGE]
        assert abs(by["Seam"][0].get_rotation() % 180) == 90                     # along the right edge
        assert len(by["#"]) == 1 and len(by["X"]) == 2                           # one X for each piece's front edge, none for the corner's
        assert by["X"][0].get_fontsize() <= by["Seam"][0].get_fontsize() and by["X"][0].get_color() == by["#"][0].get_color()
        assert by["X"][0].get_color() not in (picture.SEAM, picture.MITER_EDGE)
        assert picture.mk.text_clashes(ax) == [] and picture.mk.cut_count(ax) == 0
        key = " ".join(t.get_text() for t in fig.axes[2].texts)
        assert re.search(r"teal, inside an edge: a seam", key) and re.search(r"purple, inside an edge: mitered", key)
        assert "X: an exposed edge" in key and "#: next to an appliance" in key
    finally:
        plt.close(fig)


def test_an_s_at_an_edge_is_a_seam_and_is_shown_as_one(tmp_path):
    """Task 74: he wrote "S" on the two ends of splash strips that meet, and typed by hand it was one of his notes."""
    import matplotlib.pyplot as plt
    from cnc import picture
    ends = [syn.rect(4, 4, 62.5, 4), syn.rect(4, 14, 62.5, 4)]
    hand = [("S", (4.3, 5.5, 4.9, 6.5))]                                          # typed by hand on the first strip's left end: a text of the .asd
    job = syn.Job(name="made-up strips", slab=syn.scan(90, 30), pieces=[syn.Piece(p, x=False) for p in ends], texts=syn.edge_marks(ends[1], (1,), "S"))
    res = checked(tmp_path, job, texts=hand)
    marks = [(r.label, m["kind"], m["text"], m["side"]) for r in res["st"].pieces for m in r.outline.marks]
    assert marks == [("A", "seam", "Seam", "left"), ("B", "seam", "Seam", "right")] and res["lay"].said == []
    assert '· marked "Seam" on its left edge' in report.text(res) and res["job"].what["lines"] == ['A | B: seam, 4"']
    fig, ax, lay = picture.draw(res)
    try:
        shown = [t.get_text() for t in ax.texts]
        assert shown.count("Seam") == 2 and "S" not in shown
    finally:
        plt.close(fig)
