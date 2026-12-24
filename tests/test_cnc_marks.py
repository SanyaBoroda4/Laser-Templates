"""Task 65 (2026-12-17): the shop's answers on the CAM's own pictures of four slots and two questions. Made-up jobs only:
the real programs are in the private repo.

- a slot into an outline the CNC programmer marked "Layout Only" ("For Layout Only") or "Later" is a WARNING, with what to
  do when that outline is programmed; any other outline still to cut stays CRITICAL. His words are tied to the outline they
  label: written in it, in a hole of it, or in its notch;
- the blade goes straight down where a cut starts and comes straight up where it ends, so its slot on top reaches back
  behind a start too: the message says so, and the close-up shows the dot, the way the cut runs and the slot both ways;
- his marks "Miter" and "XMiter" are tied to the edge they are written across; the edge is purple on the sheet and the
  close-ups; a marked edge cut straight is a CHECK;
- an apron's end left long (a strip up to 3" wide with a mitered long edge, free with its run-on) is a NOTE;
- a switch between the blade and the waterjet is no finding: a blade cut after the waterjet has started, a pierce on a
  blade cut's line where the waterjet takes over, the little stone left where one tool stops and the other starts. A
  blade slot into a piece stays CRITICAL, and an edge left uncut along its length a WARNING;
- an outline drawn round the pieces that no cut runs along and that does not fit on the slab is a frame, not a piece; a
  remnant drawn with a box beside its lower left corner is the slab; and a mark drawn as two crossed lines (an X) is no
  open outline.
"""
import json
import os
import sys

import matplotlib.pyplot as plt
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import cnc_synthetic as syn  # noqa: E402
from cnc import closeups, cnc_check, layout, limits, picture, report  # noqa: E402
from cnc import placing as mk  # noqa: E402
from cnc.words import inch  # noqa: E402
from test_cnc import blade, dxf, found, jets, lengthen, run, sheet_texts_ok, square  # noqa: E402

LEVELS = ("CRITICAL", "WARNING", "CHECK", "NOTE")


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)
    for k in ("TEMPLATER_NAME", "CNC_PROGRAMMER_NAME", "SHOP_NAME"):
        monkeypatch.delenv(k, raising=False)


def data_of(res) -> dict:
    return json.loads(json.dumps(report.to_dict(res)))


def shown(data, f) -> str:
    """Draws the close-up of f, checks it has no fault, and returns every text on it, each on one line."""
    fig, ax, lay, _ = closeups.closeup(data, f)
    try:
        assert closeups.faults(fig, ax, lay) == []
        return "\n".join(" ".join(t.get_text().split()) for t in list(ax.texts) + list(fig.texts))
    finally:
        plt.close(fig)


def named(res) -> list:
    return [f for f in res["findings"] if f.level in LEVELS]


# ---------------------------------------------------------------------------------------------------------------------
# 1. "Layout Only" and "Later": a slot into such an outline is a WARNING
# ---------------------------------------------------------------------------------------------------------------------
def run_on(job, start=True, end=True):
    """The surround job with the top's front cut started at its corner (its slot reaches back along the surround's front
    edge) and its back cut run on to its corner (its slot runs on into the surround)."""
    ops = syn.plan(job)
    front, back = blade(ops, edge=0), blade(ops, edge=2)
    if start:
        front["a"] = (50.0, front["a"][1])
    if end:
        back["b"] = (50.0, back["b"][1])
    return ops


def test_a_slot_into_an_outline_marked_layout_only_is_a_warning_with_what_to_do(tmp_path):
    job = syn.surround()
    res = run(tmp_path, job, run_on(job))
    assert not found(res, "C1", "CRITICAL")
    a, b = found(res, "C1", "WARNING")
    todo = "It is not cut in this program and its real size is not known yet: when it is programmed, keep it clear of this slot, or move it."
    who = "the 'Layout Only' outline (FPL Surround, 40\" × 30\")"
    assert a.title == f"Step {a.step}'s slot runs {inch(a.numbers['into'])} into {who}. {todo}"
    assert a.lines[0].startswith('The CNC programmer marked it "Layout Only": it is in the layout, and this program does not cut it.')
    assert a.numbers["marked"] == "Layout Only" and a.numbers["past"] == "start" and b.numbers["past"] == "end"
    # the message's line: where the blade goes down or comes up, how far its slot reaches from there, and what to do
    assert a.numbers["graze"] and a.numbers["side"] == "bottom" and a.numbers["deep"] == pytest.approx(0.05, abs=0.002)
    assert a.advice == (f"The blade goes straight down at the start of step {a.step}; its slot on top reaches 4 5/16\" back from there, "
                        f"{inch(a.numbers['into'])} along the bottom edge of {who}, up to 1/16\" (0.05) into it. {todo}")
    assert not b.numbers["graze"] and b.numbers["through"] == pytest.approx(1.361 - b.numbers["to_piece"], abs=0.02)
    assert b.advice == (f"The blade comes straight up at the end of step {b.step}; its slot on top reaches 4 5/16\" past that point, "
                        f"{inch(b.numbers['into'])} into {who}, its first {inch(b.numbers['through'])} cut right through. {todo}")
    # the report and the data name the outline by his words, and the summary line is true
    text = report.text(res)
    assert 'not cut by this program: a shape of 40" × 30", labelled "Layout Only" (FPL Surround)' in text
    assert "[C1] No blade slot cuts into a piece this program cuts." in text
    (other,) = data_of(res)["others"]
    assert other["kind"] == "layout only" and other["marked"] == dict(words="Layout Only", name="FPL Surround")
    assert other["notes"] == ["FPL Surround", "Layout Only"]


@pytest.mark.parametrize("words,level,ends", [
    (("For Layout Only",), "WARNING", "into the 'For Layout Only' outline (40\" × 30\"). It is not cut"),
    (("BCK Later",), "WARNING", "into the 'BCK Later' outline (40\" × 30\"). It is not cut"),
    (("bck later", "Vanity"), "WARNING", "into the 'bck later' outline (Vanity, 40\" × 30\"). It is not cut"),
    (("FPL Surround",), "CRITICAL", "(not cut in this program): it would be spoiled."),
    ((), "CRITICAL", "(not cut in this program): it would be spoiled."),
])
def test_later_counts_like_layout_only_and_any_other_outline_stays_critical(tmp_path, words, level, ends):
    job = syn.surround(words=words)
    res = run(tmp_path, job, run_on(job, start=False))
    (c,) = [f for f in found(res, "C1") if f.level != "INFO"]
    assert c.level == level and ends in c.title
    assert ("marked" in c.numbers) == (level == "WARNING")


def test_the_words_are_tied_to_the_outline_they_label():
    def lay_of(*texts, cuts=()):
        """A 40" square with a 20" opening, and an L (30" x 30", its notch at the upper right), 10" apart."""
        ells = [["  0", "LINE", " 62", 3, "  8", "0", " 10", a[0], " 20", a[1], " 11", b[0], " 21", b[1]]
                for a, b in zip(L, L[1:] + L[:1])]
        notes = [["  0", "TEXT", "  8", "TEXTSLAYER", " 10", x, " 20", y, " 40", 0.7, " 50", 0.0, "  1", t] for t, x, y in texts]
        return layout.parse(dxf(*square("0", 0, 0, 40), *square("0", 10, 10, 20), *ells, *notes), cuts=list(cuts))
    L = [(50, 0), (80, 0), (80, 12), (62, 12), (62, 30), (50, 30)]
    by = lambda lay: {round(o.poly.area): o for o in lay.outlines}               # noqa: E731
    # in the stone of an outline: its own, as before
    lay = lay_of(("For Layout Only", 3.0, 3.0))
    assert by(lay)[1600].kind == "layout only" and by(lay)[1600].notes == ["For Layout Only"] and by(lay)[576].kind == "piece"
    # in a hole of it: the hole passes the words to its outer outline
    lay = lay_of(("FPL Surround", 15.0, 18.0), ("Layout Only", 15.0, 22.0))
    assert by(lay)[1600].kind == "layout only" and by(lay)[1600].notes == ["FPL Surround", "Layout Only"]
    # in the notch of a shape: in its box, and in no outline
    lay = lay_of(("Layout Only", 70.0, 20.0))
    assert by(lay)[576].kind == "layout only" and by(lay)[1600].kind == "piece" and not by(lay)[1600].notes
    # outside every box: it labels nothing
    lay = lay_of(("Layout Only", 45.0, 35.0))
    assert [o.kind for o in lay.outlines] == ["piece", "piece"] and not any(o.notes for o in lay.outlines)
    # an outline the program cuts round is a piece, whatever stands in its hole or its notch (in its own stone: as before)
    from shapely.geometry import LineString
    round_it = [LineString([(0, 0), (40, 0), (40, 40), (0, 40), (0, 0)])]
    lay = lay_of(("Layout Only", 15.0, 22.0), cuts=round_it)
    assert by(lay)[1600].kind == "piece" and by(lay)[1600].notes == ["Layout Only"]
    lay = lay_of(("Layout Only", 3.0, 3.0), cuts=round_it)
    assert by(lay)[1600].kind == "layout only"
    # marks, part numbers and the slab's ID are no words of an outline
    lay = lay_of(("X", 3.0, 3.0), ("Part12", 3.0, 5.0), ("SlabID 9000001", 3.0, 7.0), ("Seam", 3.0, 30.0))
    assert by(lay)[1600].notes == ["Seam"]


def test_the_message_says_a_slot_runs_into_the_shape_kept_for_later(tmp_path):
    from service import inbox
    job = syn.surround()
    data = data_of(run(tmp_path, job, run_on(job, start=False)))
    (line,) = inbox.slab_lines(data)
    assert line.endswith("a slot runs into one: see above.")
    rows = [inbox._row(f) for f in data["findings"] if f["level"] in ("CRITICAL", "WARNING")]
    text = inbox.program_text("made-up surround", data, ("problems", rows), rows)
    assert "1 WARNING in the cuts." in text and "The blade comes straight up at the end of step" in text
    assert inbox.C1_TODO not in text                 # that line is for a slot into a piece: a top moved after its cuts were made


# ---------------------------------------------------------------------------------------------------------------------
# 2. where the blade goes down: the slot behind a plunge, in words and on the close-up
# ---------------------------------------------------------------------------------------------------------------------
def test_the_slot_reaches_back_behind_the_start_of_a_cut_whichever_way_it_runs(tmp_path):
    job = syn.surround(words=())
    res = run(tmp_path, job, run_on(job, end=False))
    (c,) = found(res, "C1", "CRITICAL")
    n = c.numbers
    step = res["st"].steps[c.step - 1]
    assert step.dir == pytest.approx((1.0, 0.0)) and step.op.plunged and step.op.lifted      # it runs right, away from the surround
    assert n["past"] == "start" and n["down"] and n["reach"] == pytest.approx(4.318, abs=0.001)
    assert n["into"] == pytest.approx(n["reach"] - n["to_piece"], abs=0.02)
    assert c.advice.startswith(f"The blade goes straight down at the start of step {c.step}; its slot on top reaches 4 5/16\" back from there, ")
    assert c.advice.endswith("Start the blade 4 1/2\" away from it and finish that end with the waterjet.")
    data = data_of(res)
    f = next(x for x in data["findings"] if x["rule"] == "C1" and x["level"] == "CRITICAL")
    text = shown(data, f)
    assert "blade goes down here" in text and 'slot reaches back 4 5/16"' in text
    assert f"step {c.step} runs this way" in text or f"step {c.step}" in text


def test_a_cut_with_no_plunge_or_lift_of_its_own_is_said_as_before(tmp_path):
    job = syn.surround(words=())
    ops = run_on(job, start=False)

    def plant(body):                                 # the blade lifted while it moves away, not straight up
        k = max(i for i, ln in enumerate(body) if "F = 110.0" in ln and "X50.0 " in ln)
        assert body[k + 2].startswith("G90 G0 X50.0 ")
        return body[:k + 2] + [body[k + 2].replace("X50.0 ", "X51.0 ")] + body[k + 3:]
    res = run(tmp_path, job, ops, edit_program=plant)
    (c,) = found(res, "C1", "CRITICAL")
    assert c.numbers["past"] == "end" and not c.numbers["up"]
    assert c.advice.startswith(f"Step {c.step} runs to (50.00, 28.07); its slot on top reaches 4 5/16\" past it, ")
    assert "blade stops" in shown(data_of(res), next(x for x in data_of(res)["findings"] if x["rule"] == "C1" and x["level"] == "CRITICAL"))


# ---------------------------------------------------------------------------------------------------------------------
# 3. the CNC programmer's "Miter" marks
# ---------------------------------------------------------------------------------------------------------------------
def mitered_job(marks=(0, 1, 2, 3), cut=(0,), text="Miter", kept=False):
    """The mitered top (30" x 12") with the CAM's marks on the edges `marks` and tilted cuts along the edges `cut`; kept:
    beside it a 14" x 9" outline that is not cut, marked "XMiter" all round."""
    job = syn.mitered()
    piece = job.pieces[0]
    piece.miter_edges = tuple(cut)
    job.texts += syn.edge_marks(piece.pts, marks, text)
    if kept:
        other = syn.Piece(syn.rect(54, 30, 14, 9), cut=False)
        job.pieces.append(other)
        job.texts += syn.edge_marks(other.pts, (0, 1, 2, 3), "XMiter")
    return job


def test_a_miter_mark_names_the_edge_it_is_written_across(tmp_path):
    job = mitered_job(kept=True)
    res = run(tmp_path, job)
    top = res["st"].pieces[0].outline
    assert [(m["text"], m["side"]) for m in top.miters] == [("Miter", "bottom"), ("Miter", "right"), ("Miter", "top"), ("Miter", "left")]
    assert [round(mk_len(m), 3) for m in top.miters] == [30.0, 12.0, 30.0, 12.0]
    (kept,) = res["st"].no_cuts
    assert [m["text"] for m in kept.outline.miters] == ["XMiter"] * 4 and not res["lay"].miter_loose
    # one line for the message, naming the edges per outline; the report's piece list has them too
    (line,) = [f for f in found(res, "A12", "INFO") if f.numbers.get("kind") == "marked"]
    assert line.topic == "Miter marks"
    assert line.title == ('The CNC programmer marked 8 edges as mitered: A all 4 edges "Miter"; the 14" × 9" outline (not cut here) all 4 edges '
                          '"XMiter".')
    text = report.text(res)
    assert 'A   30" × 12"  cut free at step' in text and text.count('· marked "Miter" on all 4 edges') == 1
    assert 'an outline of 14" × 9", no label' in text and '· marked "XMiter" on all 4 edges' in text
    data = data_of(res)
    assert len(data["drawing"]["miters"]) == 8 and data["pieces"][0]["miters"][0]["side"] == "bottom"
    from service import inbox
    assert any(ln.startswith("<b>Miter marks</b> · The CNC programmer marked 8 edges") for ln in inbox.miter_lines(data))


def mk_len(m) -> float:
    a, b = m["line"][0], m["line"][-1]
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def test_a_marked_edge_cut_straight_is_a_warning_and_one_cut_tilted_is_not(tmp_path):
    """Task 73: a WARNING; as a CHECK (Task 65) it never reached WhatsApp."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    res = run(tmp_path / "a", mitered_job(marks=(0, 1, 2, 3), cut=(0,), text="XMiter"))       # one edge mitered, three cut straight
    (c,) = found(res, "A12", "WARNING")
    assert c.piece == "A" and c.numbers["sides"] == ["right", "top", "left"] and c.at is not None and not found(res, "A12", "CHECK")
    assert c.title == ('A\'s right, top and left edges, 12", 30" and 12", are marked "XMiter", but steps 2, 3 and 4 cut them straight, at 90°.')
    assert [ln.split(":")[0] for ln in c.lines] == ['Right edge, 12"', 'Top edge, 30"', 'Left edge, 12"']
    res = run(tmp_path / "b", mitered_job(marks=(0,), cut=(0,)))                # its one marked edge is the mitered one
    assert not found(res, "A12", "WARNING") and [f.level for f in named(res)] == ["NOTE"] * len(named(res))


def test_marks_moved_off_the_edge_turned_or_written_outside_and_marks_that_name_no_edge():
    def lay_of(*marks):
        texts = [["  0", "TEXT", "  8", "TEXTSLAYER", " 10", x, " 20", y, " 40", 1.378, " 50", turn, "  1", t] for t, x, y, turn in marks]
        return layout.parse(dxf(*square("0", 10, 10, 30), *square("0", 50, 10, 1.6), *texts))
    side = lambda lay, k=0: [m["side"] for m in sorted(lay.outlines, key=lambda o: -o.poly.area)[k].miters]      # noqa: E731
    assert side(lay_of(("Miter", 25.0, 10.984, 180.0))) == ["bottom"]            # as the CAM writes it: 0.984" in, towards the edge
    assert side(lay_of(("XMITER", 25.0, 11.374, 180.0))) == ["bottom"]           # an edge moved since: up to 1.4" from the mark
    assert side(lay_of(("miter", 11.0, 25.0, 90.0))) == ["left"] and side(lay_of(("Miter", 39.0, 25.0, 270.0))) == ["right"]
    assert side(lay_of(("Miter", 25.0, 39.0, 0.0))) == ["top"]
    # in a strip narrower than twice the mark's distance: still the edge it is written towards, not the nearest one
    assert side(lay_of(("Miter", 50.616, 10.8, 270.0)), 1) == ["right"] and side(lay_of(("Miter", 50.984, 10.8, 90.0)), 1) == ["left"]
    # written the other way up: no edge that way within its reach, so the nearest edge within 1"
    assert side(lay_of(("Miter", 25.0, 10.6, 0.0))) == ["bottom"]
    # written outside every outline: the nearest edge of the nearest outline within 1"; further off, it names none
    assert side(lay_of(("Miter", 25.0, 9.4, 0.0))) == ["bottom"]
    lay = lay_of(("Miter", 25.0, 25.0, 0.0), ("Miter", 45.0, 30.0, 0.0))
    assert side(lay) == [] and [m["at"] for m in lay.miter_loose] == [(25.0, 25.0), (45.0, 30.0)]
    # two marks on one edge are one edge; "X" alone and a mark cut short are no marks
    assert side(lay_of(("Miter", 20.0, 10.984, 180.0), ("XMiter", 30.0, 10.984, 180.0))) == ["bottom"]
    assert side(lay_of(("X", 25.0, 10.984, 180.0), ("Mit", 25.0, 39.016, 0.0))) == []


def test_marked_edges_are_purple_on_the_sheet_and_on_the_close_ups(tmp_path):
    job = mitered_job(marks=(0, 1, 2, 3), cut=(0,), text="XMiter", kept=True)
    res = run(tmp_path, job)
    fig, ax, lay = picture.draw(res)
    try:
        sheet_texts_ok(res, ax, lay)
        bg = fig.axes[0]
        purple = [ln for ln in bg.lines if ln.get_color() == picture.MITER_EDGE]
        assert len(purple) == 8 and all(ln.get_linewidth() == picture.MITER_PT for ln in purple)
        top = res["st"].pieces[0]
        for ln in purple[:4]:                        # each just inside its outline, along the whole edge
            x, y = ln.get_xdata(), ln.get_ydata()
            mid = ((x[0] + x[-1]) / 2, (y[0] + y[-1]) / 2)
            from shapely.geometry import Point
            assert top.poly.contains(Point(mid)) and top.ring.distance(Point(mid)) == pytest.approx(picture.MITER_IN_PT / lay.ppu, abs=1e-6)
        key = [t.get_text() for t in fig.axes[2].texts]
        assert 'purple, inside an edge: mitered (cut at 45.5° or the CNC programmer marked it "XMiter")' in key
        words = [t.get_text() for t in ax.texts if t.get_color() == picture.MITER_EDGE]      # Task 73: and says so, along the edge
        assert "Miter 45.5°" in words and "Miter" in words
    finally:
        plt.close(fig)
    data = data_of(res)
    warning = next(f for f in data["findings"] if f["rule"] == "A12" and f["level"] == "WARNING")
    fig, ax, lay, said = closeups.closeup(data, warning)
    try:
        assert closeups.faults(fig, ax, lay) == []
        assert sum(1 for ln in ax.lines if ln.get_color() == picture.MITER_EDGE) >= 4 and 'marked "XMiter"' in said
    finally:
        plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------------
# 5. an apron's end left long
# ---------------------------------------------------------------------------------------------------------------------
def long_end(job, run_on_to=60.3):
    """The apron job with its right end not cut and its two long cuts run out to the slab's edge."""
    ops = [o for o in syn.plan(job) if not (o["kind"] in ("blade", "miter") and o["edge"] == 1)]
    bottom, top = blade(ops, edge=0), blade(ops, edge=2)
    if run_on_to is not None:
        bottom["b"] = (run_on_to, bottom["b"][1])
        top["a"] = (run_on_to, top["a"][1])
    return ops


def test_an_aprons_end_left_long_is_a_note(tmp_path):
    job = syn.apron()
    res = run(tmp_path, job, long_end(job))
    (n,) = found(res, "S6")
    assert n.level == "NOTE" and n.topic == "Miter end" and n.piece == "A" and n.numbers["kind"] == "long"
    (end,) = n.numbers["ends"]
    assert end["side"] == "right" and end["extra"] == pytest.approx(3.05, abs=0.05)          # to the slab's edge
    assert n.title == f"A comes off {inch(end['extra'])} long at its right end: cut to length by hand (the shop cuts miter ends to fit)."
    assert not [f for f in res["findings"] if f.level in ("CRITICAL", "WARNING", "CHECK")]
    text = report.text(res)
    assert "A (47\" × 2 7/8\") is a miter: a strip no wider than 3\" with a mitered long edge." in " ".join(n.lines) and "apron" not in text.lower()
    assert f"A   47\" × 2 7/8\"  comes off {inch(end['extra'])} long at its right end (that end is not cut)" in text
    assert data_of(res)["pieces"][0]["long"][0]["side"] == "right"


@pytest.mark.parametrize("change,why", [
    (dict(mitered=False), "no mitered long edge: a strip, not an apron"),
    (dict(wide=3.5), "wider than 3 inches"),
    (dict(run_on_to=None), "nothing frees it past its end: it is held by the slab"),
])
def test_any_other_end_left_uncut_stays_a_warning(tmp_path, change, why):
    job = syn.apron(**{k: v for k, v in change.items() if k != "run_on_to"})
    res = run(tmp_path, job, long_end(job, **{k: v for k, v in change.items() if k == "run_on_to"}))
    (w,) = found(res, "S6")
    assert w.level == "WARNING" and "is not cut free when the program ends" in w.title, why


def test_an_apron_marked_miter_with_its_long_edge_cut_tilted_by_the_waterjet_counts_too(tmp_path):
    job = syn.apron(mitered=False)                   # its top edge cut by a plain blade here, but marked "Miter" in the layout
    job.texts += syn.edge_marks(job.pieces[0].pts, (2,))
    res = run(tmp_path, job, long_end(job))
    assert [f.level for f in found(res, "S6")] == ["NOTE"]
    assert [f.numbers["sides"] for f in found(res, "A12", "WARNING")] == [["top"]]           # and that edge, cut straight, is a finding


# ---------------------------------------------------------------------------------------------------------------------
# 6. a switch between the blade and the waterjet is no finding
# ---------------------------------------------------------------------------------------------------------------------
def in_the_gap(op) -> bool:
    """A waterjet run of the small CAM's that cuts along the gap between the two tops (a test makes those cuts itself)."""
    return op["kind"] == "jet" and any(abs(q[0] - x) < 0.01 and 12.05 < q[1] < 31.95 for x in (22.0, 22.0 + syn.KERF)
                                       for e in op["path"] for q in (e[1], e[2]))


def corridor(pierce_x=0.0, back=0.25):
    """Two 12" x 20" tops one blade apart (A left, B right) and a 30" x 6" top below them, 0.85" away. The blade makes
    their common cut down from above and stops where its slot on top ends in that corridor. The waterjet takes over: it
    pierces in the corridor, `back` past the end of the blade's slot on the blade's own line (`pierce_x` to its side),
    0.425" from the tops' ends, and runs back up each top's edge to where the blade cut through."""
    k = syn.KERF
    job = syn.Job(name="made-up corridor", slab=syn.scan(50, 40),
                  pieces=[syn.Piece(syn.rect(10, 12, 12, 20)), syn.Piece(syn.rect(22 + k, 12, 12, 20)), syn.Piece(syn.rect(8, 5.15, 30, 6))])
    ops = [o for o in syn.plan(job) if not in_the_gap(o)]
    x = 22 + k / 2
    at = (x + pierce_x, 11.575)
    common = blade(ops, piece=0, edge=1)
    common["a"] = (x, 11.575 + back + syn.reach(1.25 + 0.125))       # the end of its slot on top: `back` above the pierce
    top = common["a"][1] - syn.reach(0.125) + 0.3                     # the runs end 0.3" inside its cut through the stone
    runs = [dict(kind="jet", start=at, comp=comp, path=[("line", at, (ex, 11.9)), ("line", (ex, 11.9), (ex, top))], out=(x, top),
                 pierce=True, piece=pi, cutout=None) for pi, ex, comp in ((0, 22.0, "G42"), (1, 22.0 + k, "G41"))]
    blades = [o for o in ops if o["kind"] in ("blade", "miter")]
    pierces = [dict(kind="pierce", at=at, piece=r["piece"], cutout=None) for r in runs]
    return job, blades + pierces + [o for o in ops if o["kind"] not in ("blade", "miter")] + runs


def test_a_pierce_on_the_blades_line_where_the_waterjet_takes_over_is_no_finding(tmp_path):
    job, ops = corridor()
    res = run(tmp_path, job, ops)
    assert not found(res, "A2", "WARNING")
    (i,) = [f for f in found(res, "A2", "INFO") if f.numbers.get("switch")]
    assert i.title.startswith("2 pierces stand on a blade cut's line, where the waterjet takes over from the blade: step ")
    assert i.title.endswith("A switch: no distance is asked of it.")
    assert not [f for f in res["findings"] if f.level in ("CRITICAL", "WARNING", "CHECK")]


@pytest.mark.parametrize("change", [dict(pierce_x=0.2), dict(pierce_x=-0.2), dict(back=0.7)])
def test_a_pierce_beside_the_blades_line_or_well_past_its_slot_is_judged_as_before(tmp_path, change):
    job, ops = corridor(**change)
    res = run(tmp_path, job, ops)
    a, b = found(res, "A2", "WARNING")               # its two pierces, one for each run
    assert "the waterjet pierces" in a.title and a.numbers["distance"] == pytest.approx(0.425, abs=0.01)
    assert a.numbers["distance"] < limits.PIERCE_MIN and a.step != b.step


def test_the_little_stone_a_switch_leaves_is_no_finding_and_an_edge_left_uncut_along_its_length_is(tmp_path):
    """Two tops one blade apart: the blade makes the common cut and stops short of the piece below; the waterjet finishes
    it, along the left top's edge only. On the right top's edge a strip narrower than the waterjet stays for as far as the
    waterjet ran alone: 0.3" of it is the little stone of a switch; 3" of it is an edge left uncut along its length."""
    for d, alone, level in (("a", 0.3, "INFO"), ("b", 3.0, "WARNING")):
        (tmp_path / d).mkdir()
        job, ops = gap_job(alone)
        res = run(tmp_path / d, job, ops)
        (f,) = found(res, "S6")
        assert f.level == level and f.piece == "B", (alone, f.title)
        if level == "INFO":
            assert f.numbers["kind"] == "switch" and f.topic == "Switch" and f.at is None
            assert "a little stone is left on its edge" in f.title and f.title.endswith("A switch between the blade and the waterjet: normal.")
            assert not [x for x in res["findings"] if x.level in ("CRITICAL", "WARNING", "CHECK") and x.rule == "S6"]
            assert "cut free, but for" in report.text(res) and not data_of(res)["drawing"]["uncut"]
            assert res["st"].by_label("B").switch and not [x for x in data_of(res)["findings"] if x["rule"] == "S6" and x.get("at")]
        else:
            assert f.numbers["kind"] == "strip" and f.numbers["length"] == pytest.approx(alone, abs=0.05) and data_of(res)["drawing"]["uncut"]


def gap_job(alone: float, below: float | None = None):
    """Two 12" x 20" tops one blade apart (A left, B right). The blade makes their common cut down from above and stops
    where its cut through the stone ends `alone` above their bottom corners; the waterjet finishes the gap, along A's edge
    only. below: a 30" x 6" top that far under them (None: none)."""
    k = syn.KERF
    pieces = [syn.Piece(syn.rect(10, 12, 12, 20)), syn.Piece(syn.rect(22 + k, 12, 12, 20))]
    if below is not None:
        pieces.append(syn.Piece(syn.rect(8, 6 - below, 30, 6)))
    job = syn.Job(name="made-up common cut", slab=syn.scan(50, 40), pieces=pieces)
    ops = [o for o in syn.plan(job) if not in_the_gap(o)]
    x = 22 + k / 2
    common = blade(ops, piece=0, edge=1)
    common["a"] = (x, 12.0 + alone + syn.reach(0.125))               # its cut through the stone ends `alone` above the corners
    start = (x, 12.0 + alone + 0.3)                  # the waterjet starts in the blade's slot and runs down A's edge to its corner
    run_ = dict(kind="jet", start=start, comp="G41", path=[("line", start, (22.0, start[1])), ("line", (22.0, start[1]), (22.0, 11.9))],
                out=(x, 11.9), pierce=False, piece=0, cutout=None)
    return job, ops + [run_]


def test_a_blade_slot_into_a_piece_at_a_switch_stays_critical(tmp_path):
    """The blade went on too long before the waterjet took over: its slot on top runs into the piece below."""
    job, ops = gap_job(0.3, below=2.0)               # a top 2" under them: the blade's slot on top reaches 3" past their corners
    res = run(tmp_path, job, ops)
    (c,) = found(res, "C1", "CRITICAL")
    assert c.piece == "C" and c.numbers["past"] == "start" and c.advice.startswith("The blade goes straight down at the start of step")
    jet = next(s for s in res["st"].steps if s.kind == "jet" and s.starts_in == "slot" and abs(s.start[0] - (22 + syn.KERF / 2)) < 0.01)
    assert jet.n > c.step                            # the switch itself is fine: the slot is the finding
    assert [f.level for f in found(res, "S6")] == ["INFO"]


# ---------------------------------------------------------------------------------------------------------------------
# a frame drawn round the pieces, and a remnant with a box beside its corner
# ---------------------------------------------------------------------------------------------------------------------
def framed(frame=syn.rect(-8, -1, 100, 34)):
    """The vanity, with an outline drawn round it and its splash on the piece layer: by default one that sticks out of
    the slab on three sides."""
    job = syn.vanity(at=(13.0, 2.0), gap=1.0)
    job.lines = [(syn.chain(frame), 3)]
    return job


def test_an_outline_round_the_pieces_that_does_not_fit_on_the_slab_is_a_frame(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    plain = run(tmp_path / "a", syn.vanity(at=(13.0, 2.0), gap=1.0))
    res = run(tmp_path / "b", framed())
    assert [g.bounds for g in res["lay"].frames] == [pytest.approx((-8, -1, 92, 33))]
    assert [(r.label, r.kind) for r in res["st"].pieces + res["st"].cutouts] == [(r.label, r.kind) for r in plain["st"].pieces + plain["st"].cutouts]
    assert [(f.rule, f.level) for f in named(res) if f.rule != "LAYOUT"] == [(f.rule, f.level) for f in named(plain)]
    (note,) = found(res, "LAYOUT", "NOTE")
    assert note.title == ('An outline of 100" × 34" drawn round the pieces is taken for a frame, not for a piece: no cut runs along it and it '
                          "does not fit on the slab.")
    assert 'A frame of 100" × 34" is drawn round pieces' in report.text(res) and data_of(res)["layout"]["frames"]


def test_an_outline_round_the_pieces_that_fits_on_the_slab_or_is_cut_stays_what_it_was(tmp_path):
    job = framed(syn.rect(6, 0.5, 74, 31))           # on the slab: it may be stone to cut (a piece with its cut-outs), as before
    res = run(tmp_path, job)
    assert not res["lay"].frames and res["st"].pieces[0].outline.size == pytest.approx((74, 31))
    lay = layout.parse(dxf(*square("0", -5, -5, 60), *square("0", 10, 10, 20), *square("EDGEOFSLAB", 0, 0, 50)), cuts=[])
    assert [g.bounds for g in lay.frames] == [pytest.approx((-5, -5, 55, 55))] and [o.size for o in lay.pieces] == [pytest.approx((20, 20))]
    from shapely.geometry import LineString
    lay = layout.parse(dxf(*square("0", -5, -5, 60), *square("0", 10, 10, 20), *square("EDGEOFSLAB", 0, 0, 50)),
                       cuts=[LineString([(-5, -5), (55, -5), (55, 55)])])      # the program cuts along it: a piece
    assert not lay.frames and len(lay.outlines) == 1 and len(lay.outlines[0].cutouts) == 1
    lay = layout.parse(dxf(*square("0", -5, -5, 60), *square("0", 10, 10, 20), *square("EDGEOFSLAB", 0, 0, 50)))   # no program known
    assert not lay.frames


def test_a_remnant_drawn_with_a_box_beside_its_lower_left_corner_is_the_slab():
    """A leftover drawn on the piece layer from x = 1.5, with a 1.5" x 27" box beside it that starts at 0,0."""
    def rect_(x, y, w, h):
        pts = syn.rect(x, y, w, h)
        return [["  0", "LINE", " 62", 3, "  8", "APS_GEOMETRY", " 10", a[0], " 20", a[1], " 11", b[0], " 21", b[1]] for a, b in zip(pts, pts[1:] + pts[:1])]
    text = dxf(*rect_(1.5, 0, 110.5, 55), *rect_(0, 0, 1.5, 27), *rect_(22, 2, 33, 4), *rect_(22, 8, 33, 4))
    lay = layout.parse(text, cuts=[])
    assert lay.slab_source == "drawn" and lay.slab.bounds == pytest.approx((1.5, 0, 112, 55)) and len(lay.slab_marks) == 1
    assert [o.kind for o in lay.outlines] == ["piece", "piece"] and all(o.size == pytest.approx((33, 4)) for o in lay.outlines)
    text = dxf(*rect_(1.5, 0, 110.5, 55), *rect_(0.4, 0, 1.1, 27), *rect_(22, 2, 33, 4), *rect_(22, 8, 33, 4))
    assert layout.parse(text, cuts=[]).slab is None                              # the box not at 0,0: as before, no slab


def cross(x, y, w=0.755, h=1.0, lean=0.02):
    """The CAM's "X" mark as two crossed lines (as two real layouts have it): 1 1/4" long each, their middles 0.02" apart."""
    return [("line", (x + w, y), (x, y + h), 0)], [("line", (x + w + lean, y + h), (x + lean, y), 0)]


def lines_dxf(*chains, layer="APS_GEOMETRY", color=2):
    return [["  0", "LINE", " 62", color, "  8", layer, " 10", e[1][0], " 20", e[1][1], " 11", e[2][0], " 21", e[2][1]] for ch in chains for e in ch]


def test_a_mark_drawn_as_two_crossed_lines_is_no_open_outline(tmp_path):
    """The shop, 2026-12-17: "Sometime I see you confuse some remarks with cutting lines". (In yellow, the colour of his
    words, such a mark is writing: Task 73, tests/test_cnc_writing.py. In any other colour this rule finds it.)"""
    def lines_dxf(*chains):
        return globals()["lines_dxf"](*chains, color=3)
    lay = layout.parse(dxf(*square("APS_GEOMETRY", 10, 10, 30), *lines_dxf(*cross(20, 20), *cross(30, 12))))
    assert [tuple(round(v, 2) for v in c) for c in lay.cross_marks] == [(20.39, 20.5), (30.39, 12.5)] and not lay.marks_loose
    assert not lay.loose_ends and len(lay.outlines) == 1 and len(lay.segs) == 4
    # its twins stay open lines, as before: an end on an outline's edge; two lines of different lengths; two long lines; one alone
    for chains in (cross(10.0 - 0.755, 20), (cross(20, 20)[0], [("line", (20.8, 21.2), (20.02, 20.0), 0)]),
                   cross(20, 20, w=2.2, h=2.2), cross(20, 20)[:1]):
        twin = layout.parse(dxf(*square("APS_GEOMETRY", 10, 10, 30), *lines_dxf(*chains)))
        assert not twin.cross_marks and twin.loose_ends, chains
    # through the check: no open-line warning, one line of fact
    job = syn.vanity()
    job.lines = [(ch, 3) for ch in cross(40.0, 15.0) + cross(70.0, 15.0)]
    res = run(tmp_path, job)
    assert not found(res, "A7", "WARNING") and not [f for f in res["findings"] if f.level in ("CRITICAL", "WARNING", "CHECK")]
    (i,) = [f for f in found(res, "LAYOUT", "INFO") if f.numbers.get("marks")]
    assert i.title == ("2 marks drawn as two crossed lines (an X) on the piece layers are no outline and no open line: at (40.39, 15.50) "
                       "and (70.39, 15.50).")
    assert data_of(res)["layout"]["cross_marks"] == [[40.3875, 15.5], [70.3875, 15.5]]


# ---------------------------------------------------------------------------------------------------------------------
# every picture of these jobs
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("key", ["surround", "apron", "mitered", "corridor", "gap", "framed"])
def test_the_sheets_and_close_ups_of_these_jobs_have_no_fault(tmp_path, key):
    if key == "surround":
        job = syn.surround()
        ops = run_on(job)
    elif key == "apron":
        job = syn.apron()
        ops = long_end(job)
    elif key == "mitered":
        job, ops = mitered_job(text="XMiter", kept=True), None
    elif key == "corridor":
        job, ops = corridor(pierce_x=0.2)
    elif key == "gap":
        job, ops = gap_job(3.0)
    else:
        job, ops = framed(), None
    res = run(tmp_path, job, ops)
    fig, ax, lay = picture.draw(res)
    try:
        sheet_texts_ok(res, ax, lay)
        assert mk.cut_count(ax) == 0
    finally:
        plt.close(fig)
    data = data_of(res)
    got = closeups.pictures(data, str(tmp_path / "out"))
    assert got["failed"] == [] and len(got["photos"]) == sum(closeups.places(f) for f in closeups.problems(data) if f.get("at"))
    for f in closeups.problems(data):
        if f.get("at"):
            for part in range(1, closeups.places(f) + 1):
                k = closeups.places(f)
                fig, ax, lay, _ = closeups.closeup(data, f, part if k > 1 else None, k if k > 1 else None)
                try:
                    assert closeups.faults(fig, ax, lay) == [], (key, f["rule"], f["title"])
                finally:
                    plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------------
# a piece that is cut from another slab (Task 74, Part 4; the shop, 2026-12-22: "Yes, that stone is free")
# ---------------------------------------------------------------------------------------------------------------------
def folder(path):
    path.mkdir()
    return path


def beside(*words, x=95.0, y=14.0, down=2.0):
    """The vanity, a 40" x 20" outline beside it that is not cut, with the CNC programmer's words in it, one line under the other, and its
    front cut run 6" on: the blade's slot runs into that outline."""
    job = syn.vanity(slab=syn.scan(126, 40))
    job.pieces.append(syn.Piece(syn.rect(82, 4, 40, 20), cut=False))
    job.texts = [("TEXTSLAYER", 40, w, x, y - down * k, 1.0, 0.0) for k, w in enumerate(words)]
    ops = syn.plan(job)
    lengthen(blade(ops, edge=0), 6.0)
    return job, ops


def test_cuts_may_run_into_the_place_of_a_piece_that_comes_from_another_slab(tmp_path):
    res = run(folder(tmp_path / "a"), *beside("This BCK from", "the blue slab"))
    assert not [f for f in found(res, "C1") if f.level != "INFO"] and not found(res, "C2") and not found(res, "A3")
    (kept,) = res["job"].not_cut()
    assert kept.later["cls"] == "from another slab" and kept.later["note"] == "This BCK from the blue slab" and res["job"].kept() == []
    (s7,) = found(res, "S7")
    assert (s7.level, s7.title) == ("INFO", 'The piece of the 40" × 20" outline with no cuts in this program comes from another slab: its place here is '
                                            'free, and cuts may run into it.')
    assert s7.lines == ['The CNC programmer wrote "This BCK from the blue slab" in it.']
    assert ('not cut by this program: an outline of 40" × 20", no label: its piece comes from another slab ("This BCK from the blue slab"), its '
            'place here is free') in report.text(res)
    # nothing of it is left for later on this slab
    assert res["job"].record["later"] == [] and res["job"].record["assumed"] == []
    # its clean twin: the same outline without the note is still to cut, and the slot into it spoils it
    (c,) = [f for f in found(run(folder(tmp_path / "b"), *beside()), "C1") if f.level != "INFO"]
    assert c.level == "CRITICAL" and "still to cut" in c.title


@pytest.mark.parametrize("words, free", [
    (("Splash from the other slab",), True), (("BCK FROM SLAB 2",), True), (("this piece", "from remnant slab"), True),
    (("BCK from this slab",), False), (("from the same slab",), False), (("Move slab 6 in",), False), (("BCK from the kitchen",), False),
    (("From: the blue one",), False), (("Later",), False)])
def test_which_words_say_so(tmp_path, words, free):
    res = run(tmp_path, *beside(*words))
    assert (not [f for f in found(res, "C1") if f.level != "INFO"]) == free
    assert (res["job"].kept() == []) == free


def test_two_notes_that_are_not_one_say_nothing(tmp_path):
    """"BCK from the kitchen" and, far below it, a note about the slab: no one note says the piece comes from another slab."""
    assert len(run(tmp_path, *beside("BCK from", "Slab 2", y=22.0, down=16.0))["job"].kept()) == 1


def test_a_note_in_a_piece_that_is_cut_here_changes_nothing(tmp_path):
    job, ops = beside()
    job.texts = [("TEXTSLAYER", 40, "This top from the blue slab", 20.0, 12.0, 1.0, 0.0)]
    res = run(tmp_path, job, ops)
    assert [f.level for f in found(res, "C1") if f.level != "INFO"] == ["CRITICAL"] and len(res["job"].kept()) == 1


def test_the_place_of_such_a_piece_is_no_left_over_and_a_pierce_in_it_is_a_pierce_in_the_waste(tmp_path):
    from cnc import checks
    for k, words in enumerate(((), ("This BCK from", "the blue slab"))):
        job = syn.Job(name="made-up", slab=syn.scan(120, 60), texts=[("TEXTSLAYER", 40, w, 60.0, 30.0 - 2.0 * i, 1.0, 0.0) for i, w in enumerate(words)],
                      pieces=[syn.Piece(syn.rect(4, 4, 30, 40)), syn.Piece(syn.rect(50, 4, 60, 40), cut=False)])
        res = run(folder(tmp_path / str(k)), job)
        (a4,) = found(res, "A4")
        assert (a4.level, a4.title) == ("INFO", 'Nothing of 36" × 23" or more is left on this slab.')       # not even with its place free
        assert checks.from_slab(res["job"].not_cut()[0]) == ("This BCK from the blue slab" if words else None)
    job, ops = beside("This BCK from", "the blue slab")
    ops.insert(1, dict(kind="pierce", at=(100.0, 20.0)))                          # on that outline: a C2 without the note
    assert not found(run(folder(tmp_path / "c"), job, ops), "C2")
    job, ops = beside()
    ops.insert(1, dict(kind="pierce", at=(100.0, 20.0)))
    assert [f.level for f in found(run(folder(tmp_path / "d"), job, ops), "C2")] == ["WARNING"]


def test_stone_an_earlier_program_left_for_later_is_closed_when_its_piece_comes_from_another_slab(tmp_path):
    """The first program leaves the outline for later; the next save of the job's other program says where the piece comes from: a
    third program that cuts over its place is not asked whether the plan was changed."""
    from cnc import areas
    job, ops = beside()
    first = json.loads(json.dumps(run(folder(tmp_path / "1"), job, ops)["job"].record))
    first.update(program="made-up first", sent="2026-01-05 08:00:00.000")
    assert len(areas.still_to_cut([first])) == 1
    job, ops = beside("This BCK from", "the blue slab")
    prog, lay = syn.write(str(folder(tmp_path / "2")), job, ops)                  # sent at 9:30
    res = cnc_check.check(prog, lay, so_far=[first])
    rec = json.loads(json.dumps(res["job"].record))
    assert len(rec["used"]) == 1 and areas.still_to_cut([first, rec]) == []


def test_the_sheet_and_the_messages_name_it_and_keep_his_words(tmp_path):
    from service import inbox
    res = run(tmp_path, *beside("This BCK from", "the blue slab"))
    fig, ax, lay = picture.draw(res)
    try:
        sheet_texts_ok(res, ax, lay)
        said = " | ".join(" ".join(t.get_text().split()) for t in list(ax.texts) + [t for a in fig.axes for t in a.texts] + list(fig.texts))
        assert 'from another slab · 40" × 20"' in said and '"This BCK from the blue slab"' in said
    finally:
        plt.close(fig)
    data = data_of(res)
    assert "; 1 shape from another slab." in inbox.headline(data, [])
    assert ['<b>From another slab:</b> 1 shape (40" × 20"), "This BCK from the blue slab": its place on this slab is free.'] == [
        ln.replace("&quot;", '"') for ln in inbox.slab_lines(data)]
