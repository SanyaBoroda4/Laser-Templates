"""Tests of the CNC check, on made-up programs and layouts (tests/cnc_synthetic.py). No real file, no network.

Each finding is tested with a planted mistake and its clean twin: the made-up jobs are clean as they come (the first
test), so a finding in a test below is there because of what that test changed.
"""
import json
import math
import os
import subprocess
import sys
import types

import pytest
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import cnc_synthetic as syn  # noqa: E402
from cnc import checks, cnc_check, layout, limits, machine, mpf, report, sequence, words  # noqa: E402

FLAGGED = ("CRITICAL", "WARNING", "CHECK")
CMD = os.path.join(ROOT, "cnc", "cnc_check.py")


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    """A check that fails must fail the test, not turn into a NOTE."""
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)


def run(tmp_path, job, ops=None, **kw):
    prog, lay = syn.write(str(tmp_path), job, ops=ops, **kw)
    return cnc_check.check(prog, lay)


def found(res, rule, level=None):
    return [f for f in res["findings"] if f.rule == rule and (level is None or f.level == level)]


def flagged(res):
    return [f for f in res["findings"] if f.level in FLAGGED]


def rules(res, *levels):
    return sorted({f.rule for f in res["findings"] if f.level in (levels or FLAGGED)})


def blade(ops, piece=0, edge=0, cutout=None):
    return next(o for o in ops if o["kind"] in ("blade", "miter") and o["piece"] == piece and o["edge"] == edge and o["cutout"] == cutout)


def jets(ops, piece=0, cutout=None):
    return [o for o in ops if o["kind"] == "jet" and o["piece"] == piece and o["cutout"] == cutout]


def shift(op, dx, dy):
    op["a"], op["b"] = (op["a"][0] + dx, op["a"][1] + dy), (op["b"][0] + dx, op["b"][1] + dy)


def lengthen(op, by):
    u = syn.unit(op["a"], op["b"])
    op["b"] = (op["b"][0] + u[0] * by, op["b"][1] + u[1] * by)


def start_at(run_op, point):
    """Moves where a waterjet run starts (and its lead-in with it)."""
    run_op["start"] = point
    run_op["path"][0] = ("line", point, run_op["path"][0][2])


# ---------------------------------------------------------------------------------------------------------------------
# the made-up jobs are clean
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("key", sorted(syn.JOBS))
def test_every_made_up_job_is_clean(tmp_path, key):
    res = run(tmp_path, syn.JOBS[key]())
    assert flagged(res) == [], [f.title for f in flagged(res)]
    assert all(r.freed_at for r in res["st"].pieces + res["st"].cutouts)          # everything is cut free
    assert all(s.starts_in in ("slot", "pierce") for s in res["st"].steps if s.kind == "jet")


def test_the_version_stands_in_the_docstring_and_on_the_first_line(tmp_path):
    assert cnc_check.__doc__.startswith(f"CNC check v{cnc_check.CNC_VERSION}:")
    res = run(tmp_path, syn.vanity())
    assert report.text(res).splitlines()[0] == f"CNC check v{cnc_check.CNC_VERSION}"


# ---------------------------------------------------------------------------------------------------------------------
# reading the program
# ---------------------------------------------------------------------------------------------------------------------
def test_the_program_is_read_step_by_step(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    res = run(tmp_path, job, ops)
    prog = res["prog"]
    assert [o.kind for o in prog.ops] == [o["kind"] for o in ops]
    assert prog.thickness == 1.25 and prog.sent == "2026-01-05 09:30:00" and prog.post == "PI-SaberJet_V2"
    assert prog.unknown == [] and prog.jet_problems == [] and prog.tail == list(mpf.END)
    first = prog.ops[0]
    assert first.depth == -0.125 and first.feed == 110.0 and first.plunge_feed == 10.0
    assert first.start == pytest.approx(ops[0]["a"]) and first.end == pytest.approx(ops[0]["b"])
    run_op = next(o for o in prog.ops if o.kind == "jet")
    assert {m.comp for m in run_op.moves} == {"G41", "G40"} and any(m.kind == "arc" for m in run_op.moves)


def test_a_line_the_reader_does_not_know_is_a_note_and_reading_goes_on(tmp_path):
    job = syn.vanity()

    def plant(body):
        k = body.index("T2 D1")
        return body[:5] + ["G17"] + body[5:k] + ["SJ17_COMPACT_CUT(1.0,2.0,3.0)"] + body[k:]
    res = run(tmp_path, job, edit_program=plant)
    note = found(res, "P8", "NOTE")
    assert len(note) == 1 and len(res["prog"].unknown) == 2
    assert "2 lines" in note[0].title and any("SJ17_COMPACT_CUT" in ln for ln in note[0].lines)
    assert len(res["st"].steps) == len(syn.plan(job)) and flagged(res) == []      # everything else was still read


def test_a_plunge_with_no_cut_after_it_is_a_note(tmp_path):
    job = syn.vanity()

    def plant(body):
        k = next(i for i, ln in enumerate(body) if "F = 110.0" in ln)
        return body[:k] + body[k + 1:]
    res = run(tmp_path, job, edit_program=plant)
    assert any("comes straight back up" in f.title for f in found(res, "P8", "NOTE"))
    assert found(res, "S6", "WARNING")                                           # and the edge it should have cut is not cut


def test_bytes_that_are_not_ascii_do_not_stop_the_reader(tmp_path):
    job = syn.vanity()
    prog_path, lay_path = syn.write(str(tmp_path), job)
    with open(prog_path, "rb") as fh:
        data = fh.read()
    with open(prog_path, "wb") as fh:
        fh.write(data.replace(b"G4 0.015;MODEL: SaberJet", b"G4 0.015;MODEL: SaberJet 45\xb0 \xff"))
    res = cnc_check.check(prog_path, lay_path)
    assert flagged(res) == [] and len(res["st"].steps) == 14


# ---------------------------------------------------------------------------------------------------------------------
# P: the program alone
# ---------------------------------------------------------------------------------------------------------------------
def test_p1_no_thickness_is_a_warning_and_the_usual_one_is_taken(tmp_path):
    res = run(tmp_path, syn.vanity(), thickness=False)
    assert [f.rule for f in flagged(res)] == ["P1"] and found(res, "P1", "WARNING")
    assert res["thickness"] == limits.USUAL_THICKNESS and "not given in the program" in report.text(res)


def test_p1_two_thicknesses_in_one_program_is_a_warning(tmp_path):
    job = syn.mitered()

    def plant(body):
        return [ln.replace(",1.25,45.5,", ",0.75,45.5,") for ln in body]
    res = run(tmp_path, job, edit_program=plant)
    assert any("more than one thickness" in f.title for f in found(res, "P1", "WARNING"))


def test_p2_another_post_version_is_a_note(tmp_path):
    res = run(tmp_path, syn.vanity(), post_version="1.0.14.0")
    note = found(res, "P2", "NOTE")
    assert len(note) == 1 and "1.0.14.0" in note[0].title and flagged(res) == []


def test_p3_a_program_that_does_not_end_with_m30_is_a_warning(tmp_path):
    res = run(tmp_path, syn.vanity(), edit_program=lambda body: body[:-1])
    assert [f.rule for f in flagged(res)] == ["P3"]


def test_p4_a_blade_cut_at_another_depth_is_a_warning(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    ops[2]["depth"] = -0.25
    res = run(tmp_path, job, ops)
    w = found(res, "P4", "WARNING")
    assert len(w) == 1 and w[0].step == 3 and "Z-0.25" in w[0].title


def test_p5_a_sideways_rapid_with_the_head_low_is_critical(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    ops[1]["rapid_z"] = 0.5                          # the move to the second cut's start, at Z0.5
    res = run(tmp_path, job, ops)
    c = found(res, "P5", "CRITICAL")
    assert len(c) == 1 and "Z0.5" in c[0].title and c[0].at is not None
    ops[1]["rapid_z"] = 1.75                         # half an inch over the slab: fine
    assert not found(run(tmp_path, job, ops), "P5")


def test_p6_a_jet_on_without_its_off_is_critical(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    jets(ops, cutout=0)[0]["off"] = False
    res = run(tmp_path, job, ops)
    assert any("not switched off" in f.title for f in found(res, "P6", "CRITICAL"))


def test_p6_a_run_with_no_jet_on_is_critical(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    jets(ops, cutout=0)[0]["on"] = False
    res = run(tmp_path, job, ops)
    assert any("with the waterjet off" in f.title for f in found(res, "P6", "CRITICAL"))
    assert found(res, "S6", "WARNING")               # what that run should have cut is not cut


def test_p7_an_unusual_feed_is_a_note(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    ops[0]["feed"] = 90.0
    res = run(tmp_path, job, ops, rpm=1500)
    note = found(res, "P7", "NOTE")
    assert len(note) == 1 and "blade feed 90" in note[0].title and any("1500" in ln for ln in note[0].lines + [note[0].title])
    assert flagged(res) == []


# ---------------------------------------------------------------------------------------------------------------------
# C: the program against the layout
# ---------------------------------------------------------------------------------------------------------------------
def test_c1_a_blade_pushed_on_into_a_corner_cuts_into_the_piece(tmp_path):
    job = syn.kitchen_l()
    ops = syn.plan(job)
    lengthen(blade(ops, edge=3), 4.0)                # the cut down the inside of the upright leg, on toward the inside corner
    res = run(tmp_path, job, ops)
    c = found(res, "C1", "CRITICAL")
    assert len(c) == 1 and c[0].piece == "A" and "past the end of the cut" in c[0].title
    assert 3.0 < c[0].numbers["into"] < 4.5 and c[0].at is not None
    # for the chat (Task 43): the cut, how far its slot reaches, and where the blade should stop
    n = c[0].numbers
    assert n["past"] == "end" and n["stop"] >= n["reach"] + 1 / 16 and n["stop"] % 0.25 == 0 and n["stop"] - n["reach"] < 0.32
    # Task 65: the blade comes straight up where the cut ends, and its slot on top reaches past that point whichever way
    # the cut ran; the part of the piece it cuts right through is said too
    assert n["up"] and n["down"] and not n["graze"] and 0 < n["through"] <= n["into"]
    assert c[0].advice == (f"The blade comes straight up at the end of step {c[0].step}; its slot on top reaches {words.inch(n['reach'])} past "
                           f"that point, {words.inch(n['into'])} into piece A, its first {words.inch(n['through'])} cut right through. "
                           f"Stop the blade {words.inch(n['stop'])} before A and finish with the waterjet.")
    assert c[0].lines[0].startswith(f"The blade comes straight up at the end of step {c[0].step}; its slot on top reaches ")   # in the report too


def test_c1_and_c6_a_blade_line_moved_onto_the_piece(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    shift(blade(ops, edge=2), 0.0, -0.135)           # the back edge's blade line, one blade onto the piece
    res = run(tmp_path, job, ops)
    c = found(res, "C1", "CRITICAL")
    assert len(c) == 1 and "along the cut itself" in c[0].title
    assert c[0].advice == "" and "past" not in c[0].numbers                   # no stop helps when the cut itself runs in the piece
    w = found(res, "C6", "WARNING")
    assert len(w) == 1 and "inside the edge" in w[0].title and "too small" in w[0].title
    assert w[0].numbers["off"] == pytest.approx(-0.135, abs=1e-6)


def test_c1_a_slot_into_stone_still_to_cut_is_critical(tmp_path):
    """Task 54: a shape this program does not cut is still to cut unless something says otherwise; a slot into it spoils it."""
    job = syn.with_kept(label=None)                  # (a shape marked "For Layout Only" is a WARNING since Task 65: tests/test_cnc_marks.py)
    job.pieces[-1].pts = syn.rect(82, 4, 40, 4)      # a 4" strip: a splash, the second part of the job
    ops = syn.plan(job)
    lengthen(blade(ops, edge=0), 6.0)                # the front edge's cut, on toward the shape that is not cut
    res = run(tmp_path, job, ops)
    (c,) = [f for f in found(res, "C1", "CRITICAL") if "not cut in this program" in f.title]
    assert c.title.endswith('into the 40" × 4" piece left for the second part of the job (not cut in this program): it would be spoiled.')
    assert c.numbers["later"] == "second part" and c.advice and not found(res, "C1", "WARNING")


def test_c1_reports_the_least_room(tmp_path):
    res = run(tmp_path, syn.kitchen_l())
    info = found(res, "C1", "INFO")
    assert len(info) == 1 and 0.25 <= info[0].numbers["ahead"] < 0.35           # the made-up CAM keeps 1/4" too


def test_c2_a_waterjet_start_moved_onto_the_piece(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    start_at(jets(ops)[0], (20.0, 12.0))             # a corner run, started in the middle of the top
    res = run(tmp_path, job, ops)
    c = found(res, "C2", "CRITICAL")
    assert len(c) == 1 and c[0].piece == "A" and "starts on piece A" in c[0].title
    assert found(res, "S2", "CRITICAL")              # and it starts in solid stone


def test_c2_a_pierce_on_the_piece(tmp_path):
    job = syn.backsplash()
    ops = syn.plan(job)
    pierce = next(o for o in ops if o["kind"] == "pierce" and o["cutout"] == 0)
    pierce["at"] = (20.0, 20.0)
    start_at(jets(ops, cutout=0)[0], (20.0, 20.0))
    res = run(tmp_path, job, ops)
    c = found(res, "C2", "CRITICAL")
    assert len(c) == 2 and any("the pierce is on piece A" in f.title for f in c)


def test_c3_the_offset_side_flipped(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    jets(ops, cutout=0)[0]["comp"] = "G42"           # a sink run: the drop is on the left of its travel
    res = run(tmp_path, job, ops)
    c = found(res, "C3", "CRITICAL")
    assert len(c) == 1 and "G42 where it should be G41" in c[0].title and c[0].numbers["stretches"] >= 1


def test_c5_a_piece_past_the_slab_outline(tmp_path):
    res = run(tmp_path, syn.vanity(at=(-3.0, 8.0)))
    c = found(res, "C5", "CRITICAL")
    assert {f.piece for f in c} == {"A", "B"}
    assert all(2.8 < f.numbers["outside"] < 3.1 for f in c)


def test_c6_a_blade_line_too_far_out(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    shift(blade(ops, edge=2), 0.0, 0.05)
    res = run(tmp_path, job, ops)
    w = found(res, "C6", "WARNING")
    assert len(w) == 1 and "too big" in w[0].title and w[0].numbers["off"] == pytest.approx(0.05, abs=1e-6)
    assert not found(res, "C1", "CRITICAL")
    shift(blade(ops, edge=2), 0.0, -0.045)           # 0.005 out: within the tolerance
    assert not found(run(tmp_path, job, ops), "C6", "WARNING")


def test_c6_a_miter_cut_runs_further_out(tmp_path):
    res = run(tmp_path, syn.mitered())
    step = next(s for s in res["st"].steps if s.kind == "miter")
    assert step.half == pytest.approx(0.135 / 2 / math.cos(math.radians(45.5))) and step.reach_top == pytest.approx(5.045, abs=0.002)
    assert not found(res, "C6", "WARNING")


# ---------------------------------------------------------------------------------------------------------------------
# S: the order of the cuts
# ---------------------------------------------------------------------------------------------------------------------
def test_the_steps_say_what_they_work_on_and_what_they_free(tmp_path):
    res = run(tmp_path, syn.vanity())
    st = res["st"]
    assert [s.n for s in st.steps] == list(range(1, 15))
    assert {r.label: r.freed_at for r in st.pieces + st.cutouts} == {"A": 14, "A1": 12, "B": 10}
    assert st.steps[0].labels == ["A"] and st.steps[4].labels == ["A1"]
    assert all(s.starts_in == "slot" and s.start_through for s in st.steps if s.kind == "jet")
    assert st.steps[0].reach_top == pytest.approx(4.318, abs=0.001) and st.steps[0].reach_through == pytest.approx(1.361, abs=0.001)


def test_s1_a_blade_cut_moved_behind_the_waterjet(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    last_blade = max(i for i, o in enumerate(ops) if o["kind"] == "blade")
    ops.append(ops.pop(last_blade))
    res = run(tmp_path, job, ops)
    # Task 65 (the shop, 2026-12-17: a switch between the blade and the waterjet "is jsut normal fabrication process"): the
    # order is said in the report, and is no warning and no note
    (w,) = found(res, "S1")
    assert w.level == "INFO" and w.numbers == dict(steps=[14], first_jet=10) and w.at is None
    assert w.title == "The blade and the waterjet take turns: 1 blade cut comes after the waterjet has started (step 10): step 14."
    assert not [f for f in res["findings"] if f.rule == "S1" and f.level != "INFO"]


def test_s2_a_pierce_deleted(tmp_path):
    job = syn.backsplash()
    ops = [o for o in syn.plan(job) if not (o["kind"] == "pierce" and o["cutout"] == 0)]
    res = run(tmp_path, job, ops)
    c = found(res, "S2", "CRITICAL")
    assert len(c) == 1 and c[0].piece == "A1" and "solid stone" in c[0].title
    assert any("S2 reports the missing pierce" in f.title for f in found(res, "A2", "INFO"))


def test_s3_the_sink_runs_moved_to_the_end(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    sink = jets(ops, cutout=0)
    ops = [o for o in ops if o not in sink] + sink
    res = run(tmp_path, job, ops)
    # Task 87 (the shop, 2026-12-30: "There should be no warning"): only said in the report, with no mark and no picture. A WARNING before
    (c,) = found(res, "S3")
    assert c.level == "INFO" and c.piece == "A" and c.at is None and c.step is None
    assert c.numbers == dict(piece_free=12, cutouts={"A1": 14})
    assert c.title == "A1 is cut out after piece A is free: piece A at step 12, A1 at step 14. Normal."
    assert flagged(res) == []


def test_s3_cut_outs_cut_after_the_blade_has_freed_the_piece(tmp_path):
    res = run(tmp_path, syn.backsplash(corner=0))
    (c,), (s5,) = found(res, "S3"), found(res, "S5")
    assert (c.level, s5.level) == ("INFO", "INFO") and c.title.startswith("A1, A2 and A3 are cut out after piece A is free: piece A at step 4, ")
    assert flagged(res) == [] and not [f for f in res["findings"] if f.level == "NOTE"]


def test_a_vessel_sink_vanity_cut_free_by_the_blade_has_no_warning_for_its_holes(tmp_path):
    """Task 87: the shop's two programs of 2026-12-29, made up: four blade cuts free the top, then the waterjet cuts the drain hole of
    a vessel sink and a faucet hole, or a round sink and three faucet holes. Nothing about their order on the sheet or in a message."""
    for holes in ([(15, 11, 2.5), (15.5, 18, 1.375)], [(10, 4, 13.25), (11, 19.5, 1.375), (15, 19.5, 1.375), (19, 19.5, 1.375)]):
        top = syn.Piece(syn.rect(2, 2, 49.5, 22), cutouts=[syn.Cutout(x, y, w, w, round=True, pierce=min(1.2, w / 2)) for x, y, w in holes])
        res = run(tmp_path, syn.Job(name="Demo vessel", slab=syn.scan(60, 34), pieces=[top]))
        (s3,), (s5,) = found(res, "S3"), found(res, "S5")
        assert (s3.level, s5.level) == ("INFO", "INFO") and len(s3.numbers["cutouts"]) == len(holes)
        assert "Order" not in {f.topic for f in res["findings"] if f.level != "INFO"}
        assert not [f for f in res["findings"] if f.level in ("CRITICAL", "WARNING", "CHECK") and f.rule in ("S1", "S3", "S5")]


def test_s5_a_piece_cut_free_by_the_blade_is_only_said_in_the_report(tmp_path):
    res = run(tmp_path, syn.vanity())
    (s5,) = found(res, "S5")
    assert (s5.level, s5.piece, s5.at, s5.lines) == ("INFO", "B", None, []) and s5.numbers == dict(step=10, before_the_jet=True)
    assert "before the waterjet starts" in s5.title and "loose" not in report.text(res)


def test_s6_a_waterjet_run_deleted(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    ops.remove(jets(ops)[0])                         # a corner of the top
    res = run(tmp_path, job, ops)
    w = found(res, "S6", "WARNING")
    assert len(w) == 1 and w[0].piece == "A" and w[0].numbers["places"] == 1
    assert 0.15 < w[0].numbers["left"] < math.pi / 8 + 0.01                        # what the blade's slots leave of a 1/4" corner
    assert res["st"].by_label("A").freed_at is None


def test_s6_a_blade_cut_deleted(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    ops.remove(blade(ops, edge=3))                   # the left end of the top
    res = run(tmp_path, job, ops)
    w = found(res, "S6", "WARNING")
    assert len(w) == 1 and w[0].piece == "A" and 19.0 < w[0].numbers["left"] < 22.0
    assert found(res, "S2", "CRITICAL")              # and the corner run has no slot to start in


def test_s6_a_strip_narrower_than_the_waterjet_left_on_an_edge_is_said_plainly(tmp_path):
    """Task 64 (the shop, 2026-12-17: "I dont understand the sense of the warning"): two pieces one blade apart, the
    waterjet along one's edge only. Its cut is 0.08" wide, so 0.055" of stone stays on the other's edge; the blade cuts
    cross that strip at both ends, so the piece comes off the table with the strip stuck to it."""
    job = syn.niches()
    ops = syn.plan(job)
    ops.remove(jets(ops, piece=2)[0])                # the run along the right piece's left edge
    res = run(tmp_path, job, ops)
    s6 = found(res, "S6")
    assert len(s6) == 1 and not found(res, "S3")
    f = s6[0]
    assert (f.level, f.topic, f.piece) == ("WARNING", "Strip left", "B") and res["st"].by_label("B").freed_at is None
    d, = f.numbers["strips"]
    along = res["st"].steps[d["step"] - 1]           # the run along the other piece's edge, the only one left there
    assert along.kind == "jet" and along.labels == ["C"] and along.frees == [res["st"].by_label("C")] and f.step == d["step"]
    assert f.title == 'Piece B\'s left edge is not cut on its line: a 1/16" strip (0.055") of stone stays on it for 3 15/16".'
    assert f.lines[0] == (f'Step {along.n} cuts along C\'s edge only, and C and B are one blade-width apart (0.135"). Cut that gap '
                          "with one blade pass, or run the waterjet along B's edge too.")
    assert "so B comes off the table with the strip on its edge" in f.lines[1] and f.advice == f"{f.title} {f.lines[0]}"
    assert (d["side"], d["along"], d["step_kind"]) == ("left", "C", "jet")
    assert d["width"] == pytest.approx(0.055, abs=0.001) and d["gap"] == pytest.approx(0.135, abs=0.001)
    assert d["length"] == pytest.approx(3.96, abs=0.01) and f.at == pytest.approx(d["at"]) and len(d["strip"]) >= 4 and d["cut"]
    g = next(x for x in report.to_dict(res)["findings"] if x["rule"] == "S6")
    assert g["topic"] == "Strip left" and g["numbers"]["kind"] == "strip" and g["advice"] == f.advice


def test_s6_at_a_technical_seam_marked_seam_no_strip_and_one_fact_line(tmp_path):
    """Task 70 (the shop, 2026-12-18: "This is tecnhical seam programmed when blade or waterjet just make one piece
    seamed ... So these 2 warnings should not appear at all"): the strip's twin above with the CNC programmer's word
    "Seam" written across the gap: one top cut in two, so no strip and no pieces-too-close for the two; one INFO line
    names the seam, its gap and its length."""
    job = syn.niches()
    job.texts = [("TEXTSLAYER", 40, "Seam", 51.6, 10.5, 0.7087, 90.0)]
    ops = syn.plan(job)
    ops.remove(jets(ops, piece=2)[0])
    res = run(tmp_path, job, ops)
    assert not [f for f in res["findings"] if f.rule in ("S6", "A3") and f.level in ("CRITICAL", "WARNING", "CHECK")]
    (seam,) = [f for f in found(res, "S6", "INFO") if f.numbers.get("kind") == "seam"]
    assert seam.title == 'Seam: B | C (technical seam, 4").' and seam.numbers["how"] == "marked"
    assert seam.numbers["gap"] == pytest.approx(0.135, abs=0.001) and seam.numbers["length"] == pytest.approx(4.0, abs=0.01)
    g = next(x for x in report.to_dict(res)["findings"] if x["rule"] == "S6")
    assert g["topic"] == "Seam" and g["level"] == "INFO"
    # the word far from the gap, or no word: a strip, as before
    for texts in ([("TEXTSLAYER", 40, "Seam", 20.0, 30.0, 0.7087, 90.0)], []):
        job.texts = texts
        res = run(tmp_path, job, ops)
        assert [f.topic for f in found(res, "S6", "WARNING")] == ["Strip left"]
        assert not [f for f in found(res, "S6", "INFO") if f.numbers.get("kind") == "seam"]


def test_s6_strips_in_several_places_are_said_once_per_edge_and_once_per_cause():
    """Task 64: two strips on one edge (one seam, the waterjet along the other piece at both its ends) get one title and
    one sentence; strips on two edges name each edge."""
    from types import SimpleNamespace as NS
    job = NS(machine=machine.Machine(), unknown_note="")
    r = NS(label="D", left=4.93, stretches=[((80.94, 26.05), 2.89), ((80.94, 3.04), 2.04)])
    strip = dict(width=0.055, widest=0.055, side="left", along="A", gap=0.135, ends=[39, 40], step_kind="jet")
    sl = [dict(strip, at=(80.94, 26.05), length=2.891, step=78), dict(strip, at=(80.94, 3.04), length=2.043, step=75, ends=[42, 43])]
    f = checks._strip_finding(job, r, sl)
    assert f.title == ('Piece D\'s left edge is not cut on its line in 2 places: strips of stone narrower than the waterjet stay on it '
                       '(1/16" for 2 7/8" and 1/16" for 2 1/16").')
    assert f.lines[0] == ('Steps 75 and 78 cut along A\'s edge only, and A and D are one blade-width apart (0.135"). Cut that gap with one '
                          "blade pass, or run the waterjet along D's edge too.") and len(f.lines) == 3
    assert f.advice == f"{f.title} {f.lines[0]}" and (f.step, f.at, f.topic) == (78, (80.94, 26.05), "Strip left")
    sl[1].update(side="bottom", along=None, gap=None, width=0.02)
    f = checks._strip_finding(job, r, sl)
    assert f.title == ('Piece D is not cut on its line in 2 places: strips of stone narrower than the waterjet stay on its edges '
                       '(left: 1/16" for 2 7/8" and bottom: under 1/32" for 2 1/16").')
    assert f.lines[1] == 'Step 75 runs beside D\'s edge, 0.020" off it, not on it. Run it along D\'s edge.'
    assert f.advice == f"{f.title} {f.lines[0]} {f.lines[1]}"


def test_s6_not_cut_free_stays_for_a_piece_really_held(tmp_path):
    """Task 64's twins: both runs, no S6; neither run, the two pieces still hold each other: not cut free, as before;
    0.2" apart, the stone left on the edge is wider than the waterjet: not cut free, as before."""
    for k in ("both", "neither", "wide"):
        (tmp_path / k).mkdir()
    job = syn.niches()
    assert not found(run(tmp_path / "both", job, syn.plan(job)), "S6")
    ops = syn.plan(job)
    for piece in (1, 2):
        ops.remove(jets(ops, piece=piece)[0])
    res = run(tmp_path / "neither", job, ops)
    assert sorted((f.piece, f.topic, "kind" in f.numbers) for f in found(res, "S6")) == [("B", "Not cut free", False), ("C", "Not cut free", False)]
    job = syn.niches(gap=0.2)
    ops = syn.plan(job)
    ops.remove(jets(ops, piece=2)[0])
    s6 = found(run(tmp_path / "wide", job, ops), "S6")
    assert [(f.piece, f.topic) for f in s6] == [("B", "Not cut free")] and "not cut free when the program ends" in s6[0].title


def test_s7_an_outline_with_no_cuts_and_no_label_is_info(tmp_path):
    """Task 51 (the shop, 2026-12-16: "they were just a part of layout so no any notes at all should be given"): in the
    report and the record, never in a message."""
    res = run(tmp_path, syn.with_kept(label=None))
    c = found(res, "S7", "INFO")
    assert len(c) == 1 and '40" × 20"' in c[0].title and not flagged(res)
    labelled = run(tmp_path, syn.with_kept())            # with its label it is a tall splash: A6 speaks of it, as INFO
    assert not flagged(labelled) and found(labelled, "S7") == []
    assert [(f.level, f.lines) for f in found(labelled, "A6")] == [("INFO", ['It is labelled "For Layout Only".'])]


def test_s7_a_cut_out_with_no_cuts_is_info(tmp_path):
    job = syn.vanity()
    ops = [o for o in syn.plan(job) if o["cutout"] is None]
    res = run(tmp_path, job, ops)
    c = found(res, "S7", "INFO")
    assert len(c) == 1 and c[0].piece == "A1"


def test_pieces_are_named_by_size_and_equal_ones_by_place(tmp_path):
    st = run(tmp_path, syn.strips())["st"]
    assert [(r.label, r.poly.bounds[0]) for r in st.pieces] == [("A", 20.0), ("B", 26.7)]
    st = run(tmp_path, syn.vanity())["st"]
    assert [(r.label, round(r.poly.area)) for r in st.pieces] == [("A", 1320), ("B", 240)]
    assert [(r.label, r.parent.label) for r in st.cutouts] == [("A1", "A")]
    assert sequence.letter(0) == "A" and sequence.letter(25) == "Z" and sequence.letter(26) == "AA"


# ---------------------------------------------------------------------------------------------------------------------
# A: the shop's checks that need only these two files
# ---------------------------------------------------------------------------------------------------------------------
def test_a2_an_outlet_run_started_on_its_edge(tmp_path):
    res = run(tmp_path, syn.backsplash(pierce=0.04))
    w = found(res, "A2", "WARNING")
    ends = [f for f in w if f.numbers.get("kind") == "way out"]                  # Task 73: these two runs stop where they start, on the edge
    assert {f.piece for f in w if f not in ends} == {"A1", "A3"}                 # the two outlets; the round hole starts at its centre
    assert {f.step for f in ends} == {f.step for f in w if f not in ends}
    assert all(f.numbers["distance"] == pytest.approx(0.04, abs=0.005) for f in w)
    clean = run(tmp_path, syn.backsplash())
    starts = [f for f in found(clean, "A2", "INFO") if f.numbers.get("kind") != "way out"]
    assert len(starts) == 3 and not found(clean, "A2", "WARNING")
    assert all(f.numbers["distance"] == pytest.approx(1.2, abs=0.01) for f in starts if f.piece != "A2")


def test_a2_a_small_hole_is_started_at_its_centre(tmp_path):
    job = syn.backsplash()
    ops = syn.plan(job)
    pierce = next(o for o in ops if o["kind"] == "pierce" and o["cutout"] == 2)
    off = (pierce["at"][0] + 0.25, pierce["at"][1])
    pierce["at"] = off
    start_at(jets(ops, cutout=2)[0], off)
    res = run(tmp_path, job, ops)
    w = found(res, "A2", "WARNING")
    assert len(w) == 1 and w[0].piece == "A2" and "off its centre" in w[0].title


@pytest.mark.parametrize("gap, length, jet_edge, want", [
    (0.135, 40.0, False, None),          # exactly one blade apart, one shared cut
    (0.20, 40.0, False, "CRITICAL"),     # under two blades: the two slots overlap
    (0.50, 20.0, False, "WARNING"),      # under 5/8" along 12" or more
    (0.50, 8.0, False, None),            # under 5/8", but only along 8"
    (0.70, 40.0, False, None),           # 5/8" or more
    (0.50, 20.0, True, None),            # under 5/8", the waterjet on one of the two edges
])
def test_a3_pieces_too_close_for_two_blade_cuts(tmp_path, gap, length, jet_edge, want):
    res = run(tmp_path, syn.strips(gap=gap, length=length, jet_edge=jet_edge))
    hits = [f for f in found(res, "A3") if f.level in FLAGGED]
    assert [f.level for f in hits] == ([want] if want else []), [f.title for f in hits]
    assert [f.rule for f in flagged(res)] == (["A3"] if want else [])
    if want:
        assert hits[0].piece == "A, B" and hits[0].numbers["gap"] == pytest.approx(gap, abs=0.002)
        assert hits[0].numbers["side"] == pytest.approx(length, abs=0.01)
    if gap == 0.135:                     # a common cut (Task 51): a NOTE that names the pass
        (common,) = found(res, "A3", "NOTE")
        assert common.title.startswith("A and B are cut by one blade pass, step ") and common.title.endswith(" (a common cut).")
        assert sum(1 for s in res["st"].steps if s.kind == "blade") == 7        # seven cuts for the eight edges


def test_a4_a_blade_cut_made_longer_into_a_left_over(tmp_path):
    job = syn.big_slab()
    ops = syn.plan(job)
    clean = run(tmp_path, job, ops)
    info = found(clean, "A4", "INFO")
    assert len(info) == 1 and info[0].numbers["width"] >= 36 and info[0].numbers["height"] >= 23 and not flagged(clean)
    lengthen(blade(ops, edge=1), 30.0)               # the right end of the top, 30" on up the slab
    res = run(tmp_path, job, ops)
    c = found(res, "A4", "CRITICAL")                 # the cut itself crosses the left-over (Task 51)
    assert len(c) == 1 and c[0].step == 2 and c[0].numbers["into"] > 20 > c[0].numbers["overrun"]
    assert c[0].numbers["left"][0] < info[0].numbers["width"]                     # what is left is smaller than what could be saved
    assert c[0].title == 'Left-over 139 1/2" × 46 1/2": step 2 cuts 28 5/8" through it. 63 1/4" × 79 1/2" stays in one piece.'
    assert [f.rule for f in flagged(res)] == ["A4"]


def test_a4_says_when_nothing_worth_saving_is_left(tmp_path):
    info = found(run(tmp_path, syn.vanity()), "A4", "INFO")
    assert len(info) == 1 and "Nothing of 36" in info[0].title


def test_a7_an_outline_with_a_gap(tmp_path):
    def plant(drawn):
        ch, color = drawn[0]                         # the top's outline: its first line stops 0.05" short
        kind, a, b, k = ch[0]
        u = syn.unit(a, b)
        ch[0] = (kind, a, (b[0] - u[0] * 0.05, b[1] - u[1] * 0.05), k)
        return drawn
    res = run(tmp_path, syn.vanity(), edit_layout=plant)
    w = found(res, "A7", "WARNING")
    assert len(w) == 1 and "open" in w[0].title and w[0].numbers["gap"] == pytest.approx(0.05, abs=1e-6)
    assert [f.rule for f in flagged(res)] == ["A7"]                              # closed for the checks: the rest still ran
    assert res["st"].by_label("A").outline.closed_for_check and res["st"].by_label("A").freed_at == 14


def test_a7_a_line_that_ends_nowhere(tmp_path):
    def plant(drawn):
        ch, color = drawn[0]
        return drawn + [([("line", ch[2][1], (ch[2][1][0] + 2.0, ch[2][1][1] + 1.0), 0)], color)]
    res = run(tmp_path, syn.vanity(splash=False), edit_layout=plant)
    w = found(res, "A7", "WARNING")
    assert len(w) == 1 and "open end" in w[0].title
    assert any("No open line" in f.title for f in found(run(tmp_path, syn.vanity()), "A7", "INFO"))


@pytest.mark.parametrize("from_edge, want", [(0.17, "CRITICAL"), (0.30, "WARNING"), (0.42, None), (0.60, None)])
def test_a8_a_top_laid_close_to_the_edge_of_the_slab(tmp_path, from_edge, want):
    """Task 70 (the shop, 2026-12-18): a WARNING under 3/8" (0.42" was one under the 1/2" before), a CRITICAL under 1/4",
    measured from the piece's edge where the blade cuts it."""
    res = run(tmp_path, syn.vanity(at=(13.0, from_edge)))
    hits = [f for f in found(res, "A8") if f.level in FLAGGED]
    assert [f.level for f in hits] == ([want] if want else [])
    if want:
        f = hits[0]
        assert f.step == 1 and f.piece == "A" and f.title.startswith("Step 1 cuts A's bottom edge ")
        assert f.numbers["piece_gap"] == pytest.approx(from_edge, abs=0.001) and f.numbers["limit"] == (0.25 if want == "CRITICAL" else 0.375)
        assert f.numbers["least_stone"] == pytest.approx(from_edge - 0.135, abs=0.001)
        assert f.numbers["along"] == pytest.approx(59.5, abs=0.2) and f.numbers["off_slab"] == 0
        assert not found(res, "A8", "NOTE")          # a scanned outline: no word about a hand-drawn one
    else:
        assert any("closest piece edge" in f.title for f in found(res, "A8", "INFO"))


def test_a8_counts_only_the_stretch_along_a_piece_never_the_waste(tmp_path):
    """Task 70 (the shop, 2026-12-18: "Blade already left the actual piece and from that point we dont care if it is too
    close to slab outer edge"): the top's front cut runs on 10" over waste, where the slab's edge comes up to 1/4" from
    it; along the top the slab's edge is 0.6" away. Before Task 70 that stretch alone made a WARNING; now nothing."""
    slab = [(0.0, 0.0), (43.0, 0.0), (76.0, 0.0), (76.5, 0.35), (86.0, 0.35), (86.05, 20.0), (86.03, 40.02), (43.0, 40.1), (-0.04, 40.03), (-0.05, 20.0)]
    job = syn.vanity(at=(13.0, 0.6), slab=slab)
    ops = syn.plan(job)
    lengthen(blade(ops, 0, 0), 10.0)
    res = run(tmp_path, job, ops)
    assert [f for f in found(res, "A8") if f.level in FLAGGED] == []
    assert any("No blade cut along a piece runs closer than 3/8\"" in f.title for f in found(res, "A8", "INFO"))


def test_a8_a_blade_half_off_the_slab_and_a_hand_drawn_outline(tmp_path):
    job = syn.vanity(splash=False, at=(13.0, 0.10), slab=syn.rect(0, 0, 86, 37), slab_kind="drawn")
    res = run(tmp_path, job)
    c = found(res, "A8", "CRITICAL")
    assert len(c) == 1 and "part of the blade is off the slab" in c[0].title and c[0].numbers["off_slab"] > 50
    assert c[0].numbers["least_stone"] == pytest.approx(-0.035, abs=0.001)
    assert len(found(res, "A8", "NOTE")) == 1 and res["lay"].slab_source == "drawn" and res["lay"].drawn_by_hand()


def test_a8_and_a4_say_so_when_there_is_no_slab_outline(tmp_path):
    res = run(tmp_path, syn.vanity(slab_kind="none"))
    assert res["lay"].slab is None and not flagged(res)
    assert any("cannot be checked" in f.title for f in found(res, "A8", "INFO"))
    assert any("cannot be measured" in f.title for f in found(res, "A4", "INFO"))


def test_a_wrong_thickness_is_not_caught_here(tmp_path):
    """0.75 in the program of a 1 1/4" job: these two files cannot show it (it needs the job's material)."""
    job = syn.vanity()
    ops = syn.plan(job)                              # programmed for 1 1/4"
    job.thickness = 0.75
    res = run(tmp_path, job, ops)
    assert res["thickness"] == 0.75 and flagged(res) == []


# ---------------------------------------------------------------------------------------------------------------------
# reading the layout
# ---------------------------------------------------------------------------------------------------------------------
def dxf(*ents):
    lines = ["  0", "SECTION", "  2", "ENTITIES"]
    for e in ents:
        lines += [str(x) for x in e]
    return "\r\n".join(lines + ["  0", "ENDSEC", "  0", "EOF"]) + "\r\n"


def square(layer, x, y, size, color=3):
    pts = syn.rect(x, y, size, size)
    return [["  0", "LINE", " 62", color, "  8", layer, " 21", b[1], " 11", b[0], " 20", a[1], " 10", a[0]] for a, b in zip(pts, pts[1:] + pts[:1])]


def test_the_layout_reader_takes_the_codes_in_any_order_and_layers_in_any_case():
    lay = layout.parse(dxf(*square("aps_geometry", 5, 5, 10), *square("EdgeOfSlab", 0, 0, 30.3, color=8)))
    assert len(lay.outlines) == 1 and lay.outlines[0].size == pytest.approx((10, 10)) and lay.slab_source == "scan"
    assert lay.slab.bounds == pytest.approx((0, 0, 30.3, 30.3)) and not lay.loose_ends


def test_a_polyline_with_a_rounded_corner_is_read():
    b = math.tan(math.radians(90) / 4)
    poly = ["  0", "LWPOLYLINE", "  8", "0", " 90", 5, " 70", 1, " 10", 0, " 20", 0, " 10", 9, " 20", 0, " 42", b, " 10", 10, " 20", 1,
            " 10", 10, " 20", 6, " 10", 0, " 20", 6]
    lay = layout.parse(dxf(poly))
    assert len(lay.outlines) == 1
    o = lay.outlines[0]
    assert o.poly.area == pytest.approx(60 - (1 - math.pi / 4), abs=0.01)
    assert sorted(e.kind for e in o.edges) == ["arc", "line", "line", "line", "line"]
    arc = next(e for e in o.edges if e.kind == "arc")
    assert arc.r == pytest.approx(1.0) and arc.centre == pytest.approx((9.0, 1.0))


def test_an_old_style_polyline_and_a_circle_are_read():
    old = [["  0", "POLYLINE", "  8", "0", " 70", 1]] + [["  0", "VERTEX", "  8", "0", " 10", x, " 20", y] for x, y in syn.rect(5, 5, 20, 10)] \
        + [["  0", "SEQEND"]]
    hole = ["  0", "CIRCLE", "  8", "0", " 10", 15, " 20", 10, " 40", 1.5]
    lay = layout.parse(dxf(*old, hole))
    assert len(lay.outlines) == 1 and len(lay.outlines[0].cutouts) == 1 and lay.slab is None
    assert lay.outlines[0].cutouts[0].poly.area == pytest.approx(math.pi * 1.5 ** 2, rel=0.01)
    assert lay.outlines[0].solid.area == pytest.approx(200 - math.pi * 1.5 ** 2, rel=0.01)


def test_a_shape_the_reader_does_not_draw_is_counted_not_guessed(tmp_path):
    spline = ["  0", "SPLINE", "  8", "0", " 10", 1, " 20", 1]
    lay = layout.parse(dxf(*square("0", 5, 5, 10), spline))
    assert dict(lay.unknown) == {("SPLINE", "0"): 1} and len(lay.outlines) == 1
    job = syn.vanity()
    prog_path, lay_path = syn.write(str(tmp_path), job)
    with open(lay_path, "r", encoding="latin-1", newline="") as fh:
        text = fh.read()
    with open(lay_path, "w", encoding="latin-1", newline="") as fh:
        fh.write(text.replace("  0\r\nENDSEC", "  0\r\nSPLINE\r\n  8\r\n0\r\n  0\r\nENDSEC"))
    res = cnc_check.check(prog_path, lay_path)
    assert any("does not draw" in f.title for f in found(res, "LAYOUT", "NOTE")) and flagged(res) == []


def test_a_layout_that_breaks_off_is_read_as_far_as_it_goes():
    text = dxf(*square("0", 5, 5, 10)).replace("  0\r\nENDSEC", "this is not a group code\r\nat all\r\n  0\r\nENDSEC")
    lay = layout.parse(text)
    assert lay.problem and "could not be read past line" in lay.problem and len(lay.outlines) == 1


def test_the_slab_drawn_on_the_piece_layers_is_the_outline_that_holds_the_others():
    lay = layout.parse(dxf(*square("APS_GEOMETRY", 0, 0, 40), *square("APS_GEOMETRY", 5, 5, 10), *square("APS_GEOMETRY", 20, 5, 10)))
    assert lay.slab_source == "drawn" and lay.slab.area == pytest.approx(1600) and len(lay.pieces) == 2 and lay.drawn_by_hand()
    # one outline holding another, away from 0,0: a piece with a cut-out, not a slab
    lay = layout.parse(dxf(*square("APS_GEOMETRY", 3, 3, 40), *square("APS_GEOMETRY", 8, 8, 10)))
    assert lay.slab is None and len(lay.pieces) == 1 and len(lay.pieces[0].cutouts) == 1 and "0,0" in lay.slab_problem
    # three deep, anywhere: slab, piece, cut-out
    lay = layout.parse(dxf(*square("0", 3, 3, 40), *square("0", 8, 8, 20), *square("0", 12, 12, 5)))
    assert lay.slab_source == "drawn" and len(lay.pieces) == 1 and len(lay.pieces[0].cutouts) == 1
    # away from 0,0 with its slab ID written inside it, and not inside a piece: the slab (Task 49: a slab drawn 0.17" left
    # of 0,0 was known only by the CNC programmer's dimension marks, read as cut-outs two deep)
    slab_id = ["  0", "TEXT", "  8", "TEXTSLAYER", " 10", 4.0, " 20", 4.0, " 30", 0.0, " 40", 0.98, "  1", "SlabID 9000001"]
    lay = layout.parse(dxf(*square("APS_GEOMETRY", -0.17, 0.02, 40), *square("APS_GEOMETRY", 8, 8, 10), *square("APS_GEOMETRY", 22, 8, 10), slab_id))
    assert lay.slab_source == "drawn" and lay.slab_id == "9000001" and len(lay.pieces) == 2 and lay.slab_problem is None
    in_piece = list(slab_id)
    in_piece[5], in_piece[7] = 12.0, 12.0                # the ID inside a piece says nothing about the outline round it
    lay = layout.parse(dxf(*square("APS_GEOMETRY", -0.17, 0.02, 40), *square("APS_GEOMETRY", 8, 8, 10), *square("APS_GEOMETRY", 22, 8, 10), in_piece))
    assert lay.slab is None and "0,0" in lay.slab_problem


def test_texts_of_the_layout(tmp_path):
    job = syn.with_kept()
    job.notes = [('Move Slab 2" --->', 20.0, -8.0)]
    res = run(tmp_path, job)
    lay = res["lay"]
    assert lay.slab_id == "9000001" and dict(lay.notes) == {"For Layout Only": 1, 'Move Slab 2" --->': 1}
    assert [o.kind for o in lay.outlines] == ["piece", "layout only", "piece"] and lay.outlines[0].part == "Part1"
    assert 'Notes in the layout: "Move Slab 2\\" --->"; "For Layout Only"'.replace("\\", "") in report.text(res)      # Task 73: the operator's first


# ---------------------------------------------------------------------------------------------------------------------
# the machine's numbers
# ---------------------------------------------------------------------------------------------------------------------
def test_the_machine_numbers():
    m = machine.DEFAULT
    assert m.blade_line == 0.0675 and m.jet_line == 0.04
    assert m.reach_top(1.25) == pytest.approx(4.318, abs=0.001) and m.reach_through() == pytest.approx(1.361, abs=0.001)
    assert m.stop_short(1.25) == pytest.approx(4.568, abs=0.001) and m.stop_short(1.181) == pytest.approx(4.469, abs=0.001)
    assert m.half_slot(45.5) == pytest.approx(0.0963, abs=0.0001) and m.reach_top(1.25, angle=45.5) == pytest.approx(5.045, abs=0.001)


def test_a_bigger_blade_from_the_machine_file_reaches_the_next_piece(tmp_path):
    job = syn.kitchen_l()
    prog_path, lay_path = syn.write(str(tmp_path), job)
    numbers = tmp_path / "machine.json"
    numbers.write_text(json.dumps({"blade_radius": 9.0}), encoding="utf-8")
    res = cnc_check.check(prog_path, lay_path, str(numbers))
    assert res["overridden"] == ["blade_radius"] and found(res, "C1", "CRITICAL")
    assert "Not the usual machine numbers: blade_radius = 9.0" in report.text(res)
    assert not found(cnc_check.check(prog_path, lay_path), "C1", "CRITICAL")


@pytest.mark.parametrize("content", ['{"blade_diameter": 16}', '{"blade_radius": "big"}', '[7.5]', '{"blade_radius": 0}'])
def test_a_machine_file_the_checker_cannot_take_is_refused(tmp_path, content):
    numbers = tmp_path / "machine.json"
    numbers.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        machine.load(str(numbers))


# ---------------------------------------------------------------------------------------------------------------------
# the report, the data and the command
# ---------------------------------------------------------------------------------------------------------------------
def test_lengths_are_written_as_fractions_with_the_decimal_beside():
    assert words.inch(0.0795) == '3/32"' and words.inch(0.066) == '1/16"' and words.inch(44.52) == '44 1/2"'    # Task 59: 1/32, never 1/64
    assert words.inch(0.022) == 'under 1/32" (0.022)' and words.both(0.022) == 'under 1/32" (0.022)' and words.inch(0) == '0"'
    assert words.against(0.49, 0.5) == '1/2" (0.49)' and words.against(0.3, 0.5) == '5/16"' and words.against(0.51, 0.5) == '1/2" (0.51)'
    assert words.inch(0.999) == '1"' and words.inch(1.04) == '1 1/16"' and words.inch(0) == '0"' and words.inch(-0.0675) == '-1/16"'
    assert words.both(0.0795) == '3/32" (0.0795)' and words.both(8.953) == '8 15/16" (8.953)' and words.both(43.0) == '43" (43)'
    assert words.size(91.547, 22.46) == '91 9/16" × 22 7/16"'
    assert words.clean("a\tb\x00c" + "x" * 100, 20) == "a b c" + "x" * 14 + "…"


def test_the_same_files_give_the_same_report_and_no_folder_in_it(tmp_path):
    job = syn.kitchen_l()
    prog_path, lay_path = syn.write(str(tmp_path), job)
    one, two = cnc_check.check(prog_path, lay_path), cnc_check.check(prog_path, lay_path)
    text = report.text(one)
    assert text == report.text(two)
    assert json.dumps(report.to_dict(one), sort_keys=True) == json.dumps(report.to_dict(two), sort_keys=True)
    assert str(tmp_path) not in text and tmp_path.name not in text and os.path.basename(lay_path) in text
    for part in ("PIECES AND CUT-OUTS (1 piece, 1 cut-out)", "STEPS (18: 10 blade, 0 miter, 0 pierce, 8 waterjet)", "FINDINGS",
                 "nothing at CRITICAL, WARNING, CHECK or NOTE", "INFO", "RESULT: 0 CRITICAL, 0 WARNING, 0 CHECK, 0 NOTE, 8 INFO",
                 "TEMPLATES", "none given to this check: the pieces were not looked up in the templater's drawings",
                 "cut free at step 18", "sent 2026-01-05 09:30:00", 'Thickness: 1 1/4" (1.25)'):
        assert part in text, part


def test_the_data_holds_what_the_next_steps_need(tmp_path):
    job = syn.vanity(at=(13.0, 0.17))
    res = run(tmp_path, job)
    d = json.loads(json.dumps(report.to_dict(res)))                               # it is plain JSON
    assert d["version"] == cnc_check.CNC_VERSION and d["report"] == report.text(res)
    assert d["counts"]["CRITICAL"] == 1 and d["step_counts"] == {"blade": 10, "miter": 0, "pierce": 0, "jet": 4}
    assert d["program"]["thickness"] == 1.25 and d["program"]["sent"] == "2026-01-05 09:30:00" and d["program"]["file"].endswith(".mpf")
    assert d["layout"]["slab"]["source"] == "scan" and d["layout"]["slab"]["id"] == "9000001"
    assert [p["label"] for p in d["pieces"]] == ["A", "B"] and d["pieces"][0]["cutouts"] == ["A1"] and d["cutouts"][0]["piece"] == "A"
    top = d["pieces"][0]
    assert top["freed_at"] == 14 and len(top["edges"]) == 6 and sum(e["kind"] == "arc" for e in top["edges"]) == 2
    assert {"kind", "layer", "color", "p0", "p1"} <= set(top["edges"][0]) and len(top["outline"]) > 6
    assert [s["n"] for s in d["steps"]] == list(range(1, 15)) and d["steps"][0]["on"] == ["A"] and d["steps"][-1]["frees"] == ["A"]
    assert d["steps"][0]["reach_top"] == pytest.approx(4.318, abs=0.001) and d["steps"][-1]["starts_in"] == "slot"
    f = d["findings"][0]
    assert f["id"] == "F1" and f["rule"] == "A8" and f["level"] == "CRITICAL" and f["topic"] == "Slab edge" and f["step"] == 1 and f["piece"] == "A"
    assert len(f["at"]) == 2 and f["numbers"]["limit"] == 0.25 and f["lines"]
    assert [x["id"] for x in d["findings"]] == [f"F{k}" for k in range(1, len(d["findings"]) + 1)]
    assert d["machine"]["blade_radius"] == 7.4685 and d["machine"]["overridden"] == []


def test_a_program_with_no_layout_is_still_checked(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    ops.append(ops.pop(0))                           # the first blade cut moved behind the waterjet
    prog_path, _ = syn.write(str(tmp_path), job, ops, layout=False)
    res = cnc_check.check(prog_path)
    assert res["lay"] is None and found(res, "S1", "INFO") and not found(res, "S1", "WARNING")
    note = found(res, "LAYOUT", "NOTE")
    assert len(note) == 1 and "No layout with this program's name" in note[0].title
    assert "Layout: none with this program's name" in report.text(res) and len(res["st"].steps) == 14
    assert not [f for f in res["findings"] if f.rule[0] in "CA"]


def test_the_command_prints_the_report_or_the_data(tmp_path):
    job = syn.vanity()
    prog_path, lay_path = syn.write(str(tmp_path), job)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    done = subprocess.run([sys.executable, "-I", CMD, prog_path, lay_path], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert done.returncode == 0, done.stderr
    assert done.stdout == report.text(cnc_check.check(prog_path, lay_path))
    done = subprocess.run([sys.executable, "-I", CMD, prog_path, lay_path, "--json"], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["counts"] == {"CRITICAL": 0, "WARNING": 0, "CHECK": 0, "NOTE": 0, "INFO": 10}   # one says: no templates given; one the blade (P9)
    done = subprocess.run([sys.executable, "-I", CMD, str(tmp_path / "missing.mpf")], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert done.returncode == 1 and "No such program: missing.mpf" in done.stderr and str(tmp_path) not in done.stderr


def test_a_folder_pairs_programs_and_layouts_by_name(tmp_path, capsys):
    syn.write(str(tmp_path), syn.vanity(name="made-up one"))
    syn.write(str(tmp_path), syn.strips(name="made-up two"), layout=False)
    prog_path, _ = syn.write(str(tmp_path), syn.mitered(name="made-up alone"))
    os.remove(prog_path)                             # a layout with no program
    progs, alone = cnc_check.pairs(str(tmp_path))
    assert [(os.path.basename(p), l and os.path.basename(l)) for p, l in progs] == [("made-up one.mpf", "made-up one.dxf"), ("made-up two.mpf", None)]
    assert [os.path.basename(p) for p in alone] == ["made-up alone.dxf"]
    assert cnc_check.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "2 programs checked." in out and "Layouts with no program (listed, not checked): made-up alone.dxf" in out
    assert out.count("CNC check v") == 2 and "Layout: none with this program's name" in out
    assert cnc_check.main([str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["programs"]) == 2 and data["layouts_without_program"] == ["made-up alone.dxf"]


def test_a_check_that_fails_says_so_and_the_others_still_run(tmp_path, monkeypatch):
    monkeypatch.delenv("CNC_DEBUG")
    monkeypatch.setattr(checks, "WITH_LAYOUT", (("C1", lambda job: 1 / 0),) + tuple(checks.WITH_LAYOUT[1:]))
    res = run(tmp_path, syn.vanity(at=(13.0, 0.17)))
    note = [f for f in found(res, "C1", "NOTE") if "could not run" in f.title]
    assert len(note) == 1 and "ZeroDivisionError" in note[0].title and found(res, "A8", "CRITICAL")


# ---------------------------------------------------------------------------------------------------------------------
# the picture
# ---------------------------------------------------------------------------------------------------------------------
PLANTED = dict(
    slab_edge=lambda: (syn.vanity(at=(13.0, 0.17)), None),
    too_close=lambda: (syn.strips(gap=0.20), None),
    no_label=lambda: (syn.with_kept(label=None), None),
)


def _planted_not_free():
    job = syn.vanity()
    ops = syn.plan(job)
    ops.remove(blade(ops, edge=3))
    return job, ops


PLANTED["not_free"] = _planted_not_free


@pytest.mark.parametrize("key", sorted(syn.JOBS) + sorted(PLANTED))
def test_the_sheet_crops_nothing_and_puts_no_text_on_a_line(tmp_path, key):
    from cnc import picture
    import matplotlib.pyplot as plt
    job, ops = PLANTED[key]() if key in PLANTED else (syn.JOBS[key](), None)
    res = run(tmp_path, job, ops)
    fig, ax, lay = picture.draw(res)
    try:
        assert picture.mk.cut_count(ax) == 0                                     # nothing runs past the picture's edge
        clashes = picture.mk.text_clashes(ax)
        assert clashes == [], [(t.get_text(), kind) for t, kind, _ in clashes]   # no text on a line or on another text
        assert lay.crowd["forced"] == 0                                          # every text found a free place
        shown = {t.get_text() for t in ax.texts}
        sheet_texts_ok(res, ax, lay)                                             # Task 64: each number beside its own cut
        assert {f.id for f in res["findings"] if f.level in FLAGGED and f.at is not None} <= shown    # each finding its mark
    finally:
        plt.close(fig)


def test_the_sheet_names_a_row_of_holes_once_and_writes_each_number_by_its_cut(tmp_path):
    """Task 64: four holes of one size in a row get one label, beside the row; a pierce has no number; every other
    number is small and beside its own cut, with no leader, and on this roomy made-up slab none is left out."""
    from cnc import picture
    import matplotlib.pyplot as plt
    res = run(tmp_path, syn.niches())
    fig, ax, lay = picture.draw(res)
    try:
        shown = [t.get_text() for t in ax.texts]
        assert 'A1–A4: 4 holes 1 3/8" × 1 3/8"' in shown and not any(t.startswith("A1  ") for t in shown)
        assert lay.left_steps == [] and lay.left_cutouts == [] and picture.mk.text_clashes(ax) == []
        sheet_texts_ok(res, ax, lay)
        leads = [ln.get_xydata() for ln in ax.lines if (ln.get_gid() or "").startswith("l:")]
        assert all(math.dist(xy[0], xy[-1]) < picture.NEAR_CUT for xy in leads) and len(leads) <= 1      # Task 73: with its arrow one label stands a little off
        assert {t.get_fontsize() for t in ax.texts if t.get_text().isdigit()} == {picture.STEP_FS} and picture.STEP_FS < 0.75 * 9.5
    finally:
        plt.close(fig)


def sheet_texts_ok(res, ax, lay):
    """Task 64 (the shop, 2026-12-17: "Maybe number of cut can be close to actual cuts with smaller font"): no pierce has
    a number; every other step has its number, small, beside its own cut (no further than NEAR_CUT, never on a long
    leader), or the key names it as left to the report; each piece has its letter; each cut-out its size, inside it or
    beside it (one label for same-size cut-outs in a row), or it is left to the report."""
    from cnc import picture
    from shapely.geometry import LineString, Point
    st = res["st"]
    texts = list(ax.texts)
    shown = {t.get_text() for t in texts}
    assert not {str(s.n) for s in st.steps if s.kind == "pierce"} & shown        # a pierce: its dot, no number
    reach = max(picture.NEAR_CUT, lay.far) + 1e-6
    for s in st.steps:
        if s.kind == "pierce":
            continue
        mine = [t for t in texts if t.get_text() == str(s.n)]
        assert len(mine) == (0 if s.n in lay.left_steps else 1), (s.n, len(mine), lay.left_steps)
        for t in mine:                                                           # Task 73: the number and its arrow are one label
            label, cut = lay.step_labels[s.n], LineString(s.pts)
            assert t.get_fontsize() == picture.STEP_FS and label.contains(Point(t.get_position())), s.n
            assert label.distance(cut) <= reach, s.n
            assert lay.step_arrows[s.n] is not None and lay.step_arrows[s.n].distance(cut) <= reach + lay.measure("88", picture.STEP_FS, "bold", ("round", 0.25))[0], s.n
    leads = {(ln.get_gid() or "")[2:]: ln for ln in ax.lines if (ln.get_gid() or "").startswith("l:")}
    for t in texts:                                                              # never a long leader to a number
        if t.get_text().isdigit() and (t.get_gid() or "")[2:] in leads:
            xy = leads[t.get_gid()[2:]].get_xydata()
            assert math.dist(xy[0], xy[-1]) <= reach, t.get_text()
    for r in st.pieces:
        assert any(x == r.label or x.startswith(f"{r.label}  ") for x in shown), r.label
    for group in picture._cutout_groups(st):
        each = [f"{r.label}  {picture.size(*r.outline.own)}" for r in group]
        assert all(x in shown for x in each) or picture._cutout_text(group) in shown or all(r.label in lay.left_cutouts for r in group), each


def test_the_sheet_is_a_png_of_the_template_sheets_size_and_always_the_same(tmp_path):
    from cnc import picture
    from PIL import Image
    res = run(tmp_path, syn.vanity(at=(13.0, 0.42)))
    one, two = tmp_path / "one.png", tmp_path / "two.png"
    info = picture.sheet(res, str(one))
    picture.sheet(res, str(two))
    assert info == dict(png="one.png", cut=0, forced=0)
    assert one.read_bytes() == two.read_bytes()
    with Image.open(one) as im:
        assert im.size == (3900, 2250)


def test_the_command_draws_the_sheet(tmp_path):
    prog_path, lay_path = syn.write(str(tmp_path), syn.backsplash())
    png = tmp_path / "sheet.png"
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    done = subprocess.run([sys.executable, "-I", CMD, prog_path, lay_path, "--json", "--picture", str(png)], capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=180)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["picture"] == dict(png="sheet.png", cut=0, forced=0) and png.stat().st_size > 20000


def test_a_layout_with_far_too_many_lines_is_not_worked_out(monkeypatch):
    monkeypatch.setattr(layout, "MAX_LINES", 6)
    lay = layout.parse(dxf(*square("0", 5, 5, 10), *square("0", 20, 5, 10)))
    assert lay.outlines == [] and "too many" in lay.problem


def test_a_layout_with_far_too_many_outlines_or_open_ends_is_cut_short(monkeypatch):
    monkeypatch.setattr(layout, "MAX_OUTLINES", 2)
    lay = layout.parse(dxf(*square("0", 5, 5, 10), *square("0", 20, 5, 10), *square("0", 35, 5, 10)))
    assert lay.outlines == [] and "too many to check" in lay.problem
    monkeypatch.setattr(layout, "MAX_LOOSE", 3)
    stubs = [["  0", "LINE", "  8", "0", " 10", x, " 20", 0, " 11", x, " 21", 5] for x in range(0, 30, 3)]
    lay = layout.parse(dxf(*stubs))
    assert len(lay.loose_ends) == 3 and lay.loose_more == 17


def test_the_nearest_other_end_is_found_however_far(tmp_path):
    lay = layout.parse(dxf(["  0", "LINE", "  8", "0", " 10", 0, " 20", 0, " 11", 10, " 21", 0],
                           ["  0", "LINE", "  8", "0", " 10", 40, " 20", 0, " 11", 50, " 21", 0]))
    gaps = sorted(round(e["gap"], 6) for e in lay.loose_ends)
    assert gaps == [10.0, 10.0, 10.0, 10.0] and not any(e["on_line"] for e in lay.loose_ends)


def test_lines_that_cross_all_over_are_not_worked_out(tmp_path):
    hatch = [["  0", "LINE", "  8", "0", " 10", 0, " 20", k, " 11", 40, " 21", k] for k in range(1, 31)] \
        + [["  0", "LINE", "  8", "0", " 10", k, " 20", 0, " 11", k, " 21", 40] for k in range(1, 31)]
    lay = layout.parse(dxf(*hatch))
    assert lay.outlines == [] and "cross each other all over" in lay.problem
    # a seam drawn across a piece is two crossings, not a mess
    seam = ["  0", "LINE", "  8", "0", " 10", 10, " 20", 3, " 11", 10, " 21", 17]
    lay = layout.parse(dxf(*square("0", 5, 5, 10), seam))
    assert lay.problem is None and len(lay.outlines) >= 1


def test_a_program_with_far_too_many_cuts_is_refused(tmp_path, monkeypatch, capsys):
    prog_path, lay_path = syn.write(str(tmp_path), syn.vanity())
    monkeypatch.setattr(limits, "MAX_STEPS", 5)
    with pytest.raises(ValueError, match="14 cuts"):
        cnc_check.check(prog_path, lay_path)
    assert cnc_check.main([prog_path, lay_path]) == 1
    assert "Not checked: the program has 14 cuts" in capsys.readouterr().err
    assert cnc_check.main([str(tmp_path)]) == 1
    assert "Not checked: made-up vanity.mpf: the program has 14 cuts" in capsys.readouterr().out


# ---------------------------------------------------------------------------------------------------------------------
# Task 49: the CNC programmer's dimensions are not outlines; stone already cut from this slab is not a piece
# ---------------------------------------------------------------------------------------------------------------------
def shapes_of(res):
    return sorted((r.kind, r.label or "", round(r.poly.area, 3)) for r in res["st"].rings)


@pytest.mark.parametrize("halves", [False, True])
def test_a_dimension_of_the_cnc_programmer_is_not_an_outline(tmp_path, halves):
    clean = run(tmp_path, syn.vanity())
    job = syn.vanity()
    lines, text = syn.dimension((76.0, 8.0), (76.0, 30.0), "22.000", (96.0, 19.0), halves=halves)   # its number 20" from its line
    job.lines.append((lines, 7))
    job.texts.append(text)
    res = run(tmp_path, job)
    (d,) = res["lay"].dimensions
    assert d["value"] == 22.0 and len(d["segs"]) == len(lines) == (12 if halves else 10)
    assert shapes_of(res) == shapes_of(clean) and res["lay"].loose_ends == []
    assert not flagged(res) and not found(res, "A7", "WARNING")
    assert not [f for f in found(res, "LAYOUT") if "dimension" in f.title]         # no line at all since Task 51; the record keeps them
    assert report.to_dict(res)["layout"]["dimensions"] and "dimension" not in report.text(res).split("INFO")[-1]


def test_a_dimension_whose_shaft_goes_on_toward_its_number_is_taken_whole(tmp_path):
    job = syn.vanity()
    lines, text = syn.dimension((76.0, 8.0), (76.0, 30.0), "22.000", (78.0, 19.0))
    lines.append(("line", (76.0, 10.5), (76.3, 10.5), 0))       # the shaft from (76, 8) ends at (76, 10.5): an elbow toward the number
    job.lines.append((lines, 7))
    job.texts.append(text)
    res = run(tmp_path, job)
    (d,) = res["lay"].dimensions
    assert len(d["segs"]) == len(lines) == 11 and res["lay"].loose_ends == [] and not flagged(res)


def test_an_arrow_with_no_number_on_a_shaft_of_its_own_is_a_dimension_too(tmp_path):
    job = syn.vanity()
    job.lines.append((syn.arrow((80.0, 20.0), (0.0, 1.0)) + [("line", (80.0, 20.0), (80.0, 12.0), 0)], 7))
    res = run(tmp_path, job)
    assert [d["value"] for d in res["lay"].dimensions] == [None] and res["lay"].loose_ends == []
    assert not flagged(res) and shapes_of(res) == shapes_of(run(tmp_path, syn.vanity()))
    assert not [f for f in found(res, "LAYOUT") if "dimension" in f.title]


def test_an_arrow_on_a_line_a_cut_runs_along_is_an_open_line(tmp_path):
    job = syn.vanity()
    op = blade(syn.plan(job), edge=0)                    # the blade's cut along the top's front edge, to x = 72.75
    y = op["a"][1]
    assert op["b"][1] == y and max(op["a"][0], op["b"][0]) == pytest.approx(72.75)
    job.lines.append((syn.arrow((78.0, y), (1.0, 0.0)) + [("line", (78.0, y), (62.0, y), 0)], 7))   # its shaft on that cut
    res = run(tmp_path, job)
    assert res["lay"].dimensions == []
    w = [f for f in found(res, "A7", "WARNING") if "open end" in f.title]
    assert w and any(math.dist(f.at, (62.0, y)) < 0.01 for f in w)
    assert not [f for f in found(res, "LAYOUT", "INFO") if "dimensions" in f.title]


def earlier(tmp_path, pieces, name="made-up earlier program", sent="2026-01-04 10:00:00.000"):
    """The record of a program sent the day before on the same slab (126" x 40"): what it cut, and where."""
    folder = tmp_path / "earlier"
    folder.mkdir(parents=True, exist_ok=True)
    return run(folder, syn.Job(name=name, slab=syn.scan(126, 40), pieces=pieces), sent=sent)["job"].record


def checked(tmp_path, job, ops=None, so_far=None):
    prog, lay = syn.write(str(tmp_path), job, ops=ops)
    return cnc_check.check(prog, lay, so_far=so_far)


def test_a_slot_into_stone_an_earlier_program_cut_from_this_slab_is_info(tmp_path):
    rec = earlier(tmp_path, [syn.Piece(syn.rect(82, 4, 40, 20))])
    assert [(o["label"], o["bbox"], o["area"]) for o in rec["outlines"]] == [("A", [82.0, 4.0, 122.0, 24.0], 800.0)]
    job = syn.with_kept(label=None)
    ops = syn.plan(job)
    lengthen(blade(ops, edge=0), 6.0)                # the front edge's cut, on toward the shape that is not cut
    alone = checked(tmp_path, job, ops)
    assert [f.level for f in found(alone, "C1") if "not cut in this program" in f.title] == ["CRITICAL"] and found(alone, "S7", "INFO")
    res = checked(tmp_path, job, ops, so_far=[rec])
    assert not flagged(res)
    (c1,) = [f for f in found(res, "C1", "INFO") if "gone" in f.title]
    assert c1.title.startswith("Step ") and c1.title.endswith(
        ' into where the 40" × 20" piece was cut on Jan 4 ("made-up earlier program"): that stone is gone.')
    (s7,) = found(res, "S7")
    assert s7.level == "INFO" and s7.title == ('The outline of 40" × 20" with no cuts in this program was cut on Jan 4 ("made-up earlier program"): '
                                               'that stone is gone.')
    (r,) = res["st"].no_cuts
    assert r.gone["program"] == "made-up earlier program" and r.gone["label"] == "A"
    assert '  not cut by this program: an outline of 40" × 20", no label: already cut on Jan 4 ("made-up earlier program")' \
        in report.text(res).splitlines()
    others = [o for o in report.to_dict(res)["others"]]
    assert [o["gone"]["program"] for o in others] == ["made-up earlier program"]


def test_a_record_of_the_older_kind_finds_the_stone_by_its_centre(tmp_path):
    rec = earlier(tmp_path, [syn.Piece(syn.rect(82, 4, 40, 20))])
    old = dict(program=rec["program"], sent=rec["sent"], layout=rec["layout"],
               pieces=[dict(template="t", key="top|800.0|40|20", piece="top", black=False, cut=True, label="A", at=[102.0, 14.0], turn=0.0, flipped=False)])
    res = checked(tmp_path, syn.with_kept(label=None), so_far=[old])
    assert [f.level for f in found(res, "S7")] == ["INFO"]
    (s7,) = found(checked(tmp_path, syn.with_kept(label=None), so_far=[dict(old, pieces=[dict(old["pieces"][0], at=[102.5, 14.0])])]), "S7")
    assert s7.title.startswith("An outline of") and "gone" not in s7.title        # not that stone: no cuts, and not known to be gone


def test_a11_a_piece_over_stone_an_earlier_program_cut_out_is_critical(tmp_path):
    rec = earlier(tmp_path, [syn.Piece(syn.rect(82, 4, 40, 20)), syn.Piece(syn.rect(82, 27, 30, 8))])

    def job():
        j = syn.vanity(slab=syn.scan(126, 40))
        j.pieces += [syn.Piece(syn.rect(82, 27, 30, 8), cut=False), syn.Piece(syn.rect(95, 8, 15, 10))]
        return j
    res = checked(tmp_path, job(), so_far=[rec])
    (c,) = found(res, "A11", "CRITICAL")
    assert c.piece == "C" and c.numbers["missing"] == pytest.approx(150.0, abs=0.01)
    assert c.title == 'Piece C lies over stone cut out on Jan 4 in "made-up earlier program": 150 sq in of it is missing.'
    assert [f.level for f in found(res, "S7")] == ["INFO"]                 # the strip it proves the slab by: already cut
    beside = earlier(tmp_path / "b", [syn.Piece(syn.rect(112, 4, 10, 20)), syn.Piece(syn.rect(82, 27, 30, 8))])
    twin = checked(tmp_path, job(), so_far=[beside])                    # its clean twin: that stone was cut beside the piece
    assert not found(twin, "A11") and [f.level for f in found(twin, "S7")] == ["INFO"]
    # the same piece programmed again at the same place, as it was or 2" shorter, is not a piece over stone cut out
    for w in (40, 38):
        again = syn.vanity(slab=syn.scan(126, 40))
        again.pieces += [syn.Piece(syn.rect(82, 27, 30, 8), cut=False), syn.Piece(syn.rect(82, 4, w, 20))]
        (i,) = found(checked(tmp_path, again, so_far=[rec]), "A11")
        assert i.level == "INFO" and i.title == ('Piece B is where a 40" × 20" piece was cut on Jan 4 ("made-up earlier program"): taken for '
                                                 'the same piece programmed again, that one not cut.')


def test_a_layout_moved_as_a_whole_is_not_the_stone_cut_before(tmp_path):
    rec = earlier(tmp_path, [syn.Piece(syn.rect(82, 4, 40, 20))])
    job = syn.with_kept(label=None)
    job.slab = [(x + 0.5, y) for x, y in job.slab]
    for p in job.pieces:
        p.pts = [(x + 0.5, y) for x, y in p.pts]
        for c in p.cutouts:
            c.x += 0.5
    ops = syn.plan(job)
    lengthen(blade(ops, edge=0), 6.0)
    res = checked(tmp_path, job, ops, so_far=[rec])
    assert [f.title.startswith("An outline of") for f in found(res, "S7")] == [True]
    assert [f.level for f in found(res, "C1") if "not cut in this program" in f.title] == ["CRITICAL"]
    assert not found(res, "A11") and not getattr(res["st"].no_cuts[0], "gone", None)


# ---------------------------------------------------------------------------------------------------------------------
# Task 51: the shop's answers of Dec 16
# ---------------------------------------------------------------------------------------------------------------------
def test_a3_two_passes_are_named_with_how_far_apart_they_run(tmp_path):
    (c,) = found(run(tmp_path, syn.strips(gap=0.20)), "A3", "CRITICAL")
    a, b = c.numbers["steps"]
    assert len(a) == len(b) == 1 and a != b
    # Task 73's words: what the second pass does to which edge, and why that is dangerous; the two passes and the way out in the report
    assert c.title == (f'Step {max(a + b)} trims only 1/16" off B\'s left edge, for 40", right beside step {min(a + b)}\'s open slot: the blade has '
                       'stone on one side only and can slide off.')
    assert c.lines[0] == (f'Pieces A and B are 3/16" apart for 40", and the CNC programmer cuts each edge with its own pass (steps {min(a + b)} and '
                          f'{max(a + b)}), about 1/16" apart: the second runs with part of the blade in the first one\'s slot. A common cut would be '
                          'one pass, with the pieces 0.135" apart.')
    assert c.numbers["passes_apart"] == pytest.approx([0.065, 0.065], abs=0.002)
    (w,) = found(run(tmp_path, syn.strips(gap=0.50, length=20.0)), "A3", "WARNING")
    # how much it trims, in words: a strip that begins at nothing is "up to" its widest
    a, b = (types.SimpleNamespace(label=k, poly=Polygon([(x, 0), (x + 10, 0), (x + 10, 40), (x, 40)])) for k, x in (("A", 0), ("B", 10.2)))
    side = [dict(side=40.0, seg=((10, 0), (10, 40)), seg2=((10.2, 0), (10.2, 40)))]
    for apart, much in (((1 / 16, 1 / 16), 'only 1/16"'), ((1 / 16, 5 / 32), 'only 1/16" to 5/32"'), ((0.0, 5 / 32), 'up to 5/32"'), ((0.02, 0.02), 'under 1/32" (0.02)')):
        assert checks._trims(a, b, side, [5], [2], apart, 40.0).startswith(f"Step 5 trims {much} off A's right edge, for 40\", right beside step 2's open slot: ")
    assert "each edge cut by its own pass (steps " in w.title and "so little stone is left between the two slots" in w.title


def test_a4_only_the_overrun_is_no_critical_and_a_left_over_that_keeps_its_size_is_nothing(tmp_path):
    job = syn.big_slab()
    ops = syn.plan(job)
    lengthen(blade(ops, edge=1), 3.0)                # the slot's overrun runs in, not the cut: 95% stays (Task 74: a NOTE)
    (w,) = found(run(tmp_path, job, ops), "A4", "NOTE")
    assert w.numbers["into"] < 4.32
    assert w.title == 'Left-over 139 1/2" × 46 1/2": step 2 runs 1 5/8" into it. 139 1/2" × 44 1/2" stays in one piece.'
    ops = syn.plan(job)
    lengthen(blade(ops, edge=1), 1.0)                # a left-over of the same size is left all the same
    res = run(tmp_path, job, ops)
    assert not flagged(res)
    (i,) = found(res, "A4", "INFO")
    assert i.title.endswith("and the cuts leave one of that size.")


@pytest.mark.parametrize("x, level, stays, left", [
    (122.0, "NOTE", 0.873, '121 3/4" × 24"'),         # nearly all of it stays in one piece
    (70.0, "WARNING", 0.5, '69 3/4" × 24"'),          # the same slot in the middle: half of it stays
])
def test_a4_a_small_slot_into_a_left_over_is_a_note_while_most_of_it_stays_in_one_piece(tmp_path, x, level, stays, left):
    """Task 74 (the shop, 2026-12-22, asked whether the blade's normal 3 to 4 inches into a left-over, with 80% or more of it in one piece,
    is still a warning: "No, only a note on the sheet")."""
    from cnc import checks
    job = syn.low_left_over(x)
    ops = syn.plan(job)
    clean = run(tmp_path, job, ops)
    assert [f.level for f in found(clean, "A4")] == ["INFO"] and not flagged(clean)
    lengthen(blade(ops, edge=1), 3.0)
    res = run(tmp_path, job, ops)
    (f,) = found(res, "A4")
    assert (f.level, f.step) == (level, 2) and f.numbers["stays"] == pytest.approx(stays, abs=0.01)
    assert f.title == f'Left-over 139 1/2" × 24": step 2 runs 2 1/4" into it. {left} stays in one piece.'
    said = [ln for ln in f.lines if "a note, no warning" in ln]
    assert said == ([f"No cut goes through it, and {int(100 * f.numbers['stays'])}% of it stays in one piece: a note, no warning (the shop, 2026-12-22)."]
                    if level == "NOTE" else [])
    (row,) = [r for r in report.to_dict(res)["findings"] if r["rule"] == "A4"]        # what a message is made from: a NOTE is no line of it
    assert ("short" in row) == (level == "WARNING") and bool(checks.in_short(f))
    from service import inbox
    assert (level in inbox.LEVELS) == (level == "WARNING")


def test_a4_nothing_worth_saving_after_a_slot_stays_a_warning(tmp_path):
    """A left-over 40" long and 24" high: after the normal end of a blade cut in it neither side of it is 36" long. Its twin: the same
    cuts, stopped before it."""
    job = syn.Job(name="made-up small left-over", slab=syn.rect(52.0, 0.0, 40.6, 57.5), pieces=[syn.Piece(syn.rect(54.0, 6.0, 18.0, 27.0))])
    (f,) = found(run(tmp_path, job), "A4")
    assert (f.level, f.numbers["stays"], f.numbers["left"]) == ("WARNING", 0.0, None) and f.numbers["into"] < 4.32
    assert f.title == ('Left-over 40" × 24": step 2 runs 3 5/8" into it (step 4 runs 3 5/8" into it too). Nothing of 36" × 23" or more stays '
                       "in one piece.")
    job.keep_clear = [syn.rect(52.0, 33.25, 40.6, 24.25)]
    assert [f.level for f in found(run(tmp_path, job), "A4")] == ["INFO"]


def test_a4_each_left_over_is_one_finding_at_its_highest_level_that_names_every_step(tmp_path):
    """Task 73 (the shop, 2026-12-22, on a message that listed one left-over three times): the step that spoils most, the others named."""
    job = syn.big_slab()
    ops = syn.plan(job)
    left = blade(ops, edge=3)
    u = syn.unit(left["b"], left["a"])
    left["a"] = (left["a"][0] + u[0] * 3.0, left["a"][1] + u[1] * 3.0)           # step 4: its slot alone runs in
    lengthen(blade(ops, edge=1), 30.0)                                           # step 2: the cut itself runs through it
    (f,) = [f for f in found(run(tmp_path, job, ops), "A4") if f.level in FLAGGED]
    assert (f.level, f.step, f.numbers["others"]) == ("CRITICAL", 2, [4])
    assert f.title == ('Left-over 139 1/2" × 46 1/2": step 2 cuts 28 5/8" through it (step 4 runs 1 5/8" into it too). 63 1/4" × 79 1/2" '
                       "stays in one piece.")
    assert [ln.split(":")[0].split(" (")[0] for ln in f.lines] == ["The left-over", "Step 2", "Step 4"]        # the report: each step with its own words
    ops = [o for o in ops if o is not left]                                      # its twin: one step alone, no others to name
    (f,) = [f for f in found(run(tmp_path, job, ops), "A4") if f.level in FLAGGED]
    assert f.numbers["others"] == [] and " too)" not in f.title


def test_a_warning_carries_its_place_and_measure_in_a_few_words(tmp_path):
    """Task 73: for the one line a message has for more than three WARNINGs of one rule, with the worst place."""
    from cnc import checks
    res = run(tmp_path, syn.strips(gap=0.50))
    (f,) = found(res, "A3", "WARNING")
    assert checks.in_short(f) == ('A | B, 1/2" apart', pytest.approx(0.5))
    (row,) = [r for r in report.to_dict(res)["findings"] if r["rule"] == "A3"]
    assert (row["short"], row["rank"]) == ('A | B, 1/2" apart', pytest.approx(0.5))
    res = run(tmp_path, syn.strips(gap=0.20))                                    # a CRITICAL keeps its own line: it carries none
    assert "short" not in next(r for r in report.to_dict(res)["findings"] if r["rule"] == "A3")
    job = syn.low_left_over()
    ops = syn.plan(job)
    lengthen(blade(ops, edge=1), 3.0)
    (f,) = found(run(tmp_path, job, ops), "A4", "WARNING")
    short, rank = checks.in_short(f)
    assert short == 'step 2, 2 1/4" into 139 1/2" × 24"' and rank == pytest.approx(-f.numbers["into"], abs=0.001)      # further in is worse


def without_pierce(ops, cutout):
    """The run of a cut-out started where its lead-in ends (on its edge), and its pierce taken out."""
    ops = [o for o in ops if not (o["kind"] == "pierce" and o["cutout"] == cutout)]
    run_op = next(o for o in ops if o["kind"] == "jet" and o["cutout"] == cutout)
    run_op["start"] = run_op["path"][0][2]
    run_op["path"] = run_op["path"][1:]
    return ops


def test_a2_a_cut_out_started_on_its_edge_with_no_pierce_inside_is_critical(tmp_path):
    """The shop, 2026-12-16: "If there is no pierce and waterjet starts drilling right on the edge then it is a critical
    warning." S2 leaves that run to A2: one line, not two."""
    job = syn.backsplash()
    res = run(tmp_path, job, without_pierce(syn.plan(job), 0))
    (c,) = found(res, "A2", "CRITICAL")
    assert c.piece == "A1" and c.title == ('Cut-out A1 (2 1/2" × 4") on piece A: the waterjet starts on its edge, with no pierce inside. The stone '
                                           'chips there: pierce inside the cut-out and lead in.')
    assert not found(res, "S2") and [f.rule for f in flagged(res)] == ["A2"]
    (tmp_path / "p").mkdir()
    (p,) = found(run(tmp_path / "p", syn.backsplash(pierce=0.0)), "A2", "CRITICAL")[:1]        # a pierce on the edge: the same
    assert "starts on its edge" in p.title


def lone_hole():
    return syn.Job(name="made-up sink hole", slab=syn.scan(40, 30),
                   pieces=[syn.Piece(syn.rect(2, 2, 34, 24), cutouts=[syn.Cutout(10, 8, 11.0, 11.0, round=True)])])


def test_a_program_that_cuts_only_a_hole_cuts_a_drop_not_a_piece(tmp_path):
    """The shop, 2026-12-16 ("Pierce is inside as basically the cut out is the garbage"): a closed outline in no piece,
    cut by the waterjet alone from a pierce inside it, with the jet offset into it, is a hole."""
    job = lone_hole()
    ops = [o for o in syn.plan(job) if o["cutout"] == 0]
    res = run(tmp_path, job, ops, edit_layout=lambda drawn: drawn[1:])       # the layout without the piece round it
    assert not flagged(res) and [(r.kind, r.label) for r in res["st"].rings] == [("cut-out", "1")]
    assert [f.title for f in found(res, "LAYOUT", "INFO")] == ['Cut-out 1 (11" × 11"): a hole cut on its own.']
    assert [f.level for f in found(res, "A2")] == ["INFO"]
    assert any(ln.strip().startswith("1 ") and "a hole cut on its own" in ln for ln in report.text(res).splitlines())
    assert report.to_dict(res)["cutouts"][0]["piece"] is None


def on_green(job, hole):
    """The layout with the hole drawn on the template program's GREEN_EASED layer, not on the piece layers."""
    def edit(text):
        ents = "\n".join(syn._chain_ents(syn.cutout_chain(hole), "GREEN_EASED", 3))
        assert "  0\nENDSEC" in text
        return text.replace("  0\nENDSEC", ents + "\n  0\nENDSEC", 1)
    return edit


def test_an_oval_sink_drawn_on_green_eased_is_a_cut_out(tmp_path):
    """Task 51 (the shop, 2026-12-16, a powder vanity: "a vanity with an oval sink which is cut by waterjet so a pierce is
    the must inside the cut out"): a closed outline on a template layer, inside a piece, that the waterjet cuts round."""
    job = syn.Job(name="made-up powder vanity", slab=syn.scan(60, 40),
                  pieces=[syn.Piece(syn.rect(4, 4, 48, 22), cutouts=[syn.Cutout(18, 8, 12.0, 12.0, round=True)])])
    prog, lay = syn.write(str(tmp_path), job, edit_layout=lambda drawn: [d for d in drawn if d[1] != 1])
    with open(lay, encoding="latin-1") as fh:
        text = on_green(job, job.pieces[0].cutouts[0])(fh.read())
    with open(lay, "w", encoding="latin-1", newline="") as fh:
        fh.write(text)
    res = cnc_check.check(prog, lay)
    assert [(r.kind, r.label, getattr(r.outline, "layer", None)) for r in res["st"].rings] == [("piece", "A", None), ("cut-out", "A1", "GREEN_EASED")]
    assert not found(res, "C2") and not found(res, "C3") and [f.level for f in found(res, "A2")] == ["INFO", "INFO"]      # its start, and its end
    assert [f.title for f in found(res, "LAYOUT", "INFO")] == [
        'Cut-out A1 (12" × 12") in piece A is read on the layer GREEN_EASED, drawn by the template program; the waterjet cuts round it.']
    blind = layout.read(lay)                         # with no program known, the layer is not read
    assert [len(o.cutouts) for o in blind.outlines] == [0] and len(blind.template_segs) > 0


def test_a_top_left_on_the_template_programs_layer_is_a_piece_and_its_sink_a_hole(tmp_path):
    """Task 71: one top of a real remnant stood on GREEN_EASED, not on the piece layers: its sink hole was read as a piece cut
    on the wrong side, and the top itself as a left-over (five false CRITICALs). Cut round from the outside, it is a piece."""
    top = syn.Piece(syn.rect(4, 4, 70, 30), cutouts=[syn.Cutout(20, 10, 27.0, 15.5, r=4.0)])
    job = syn.Job(name="made-up island", slab=syn.scan(110, 40), pieces=[top, syn.Piece(syn.rect(80, 4, 20, 25))])
    whole = run(tmp_path, job)

    def on_layer(drawn_layer):
        (tmp_path / drawn_layer).mkdir()
        prog, lay = syn.write(str(tmp_path / drawn_layer), job, edit_layout=lambda drawn: drawn[1:])
        with open(lay, encoding="latin-1", newline="") as fh:
            text = fh.read()
        ents = "\r\n".join(syn._chain_ents(syn.chain(top.pts), drawn_layer, 3))
        with open(lay, "w", encoding="latin-1", newline="") as fh:
            fh.write(text.replace("  0\r\nENDSEC", ents + "\r\n  0\r\nENDSEC", 1))
        return prog, lay
    prog, lay = on_layer("GREEN_EASED")
    res = cnc_check.check(prog, lay)
    said = lambda r: [(f.rule, f.level, f.title) for f in r["findings"] if f.rule != "LAYOUT"]      # noqa: E731
    assert said(res) == said(whole) and [(r.kind, r.label) for r in res["st"].rings] == [(r.kind, r.label) for r in whole["st"].rings]
    assert [f.title for f in found(res, "LAYOUT", "INFO")] == [
        'Piece A (70" × 30") is drawn on the layer GREEN_EASED, by the template program; the program cuts round it, so it is read as a piece.']
    assert [o.kind for o in layout.read(lay).outlines] == ["piece", "piece"]                 # with no program known the layer is not read
    # a layer nobody knows is still left out, and the hole then stands alone
    prog, lay = on_layer("SOME_NOTES")
    assert found(cnc_check.check(prog, lay), "C3", "CRITICAL")


# ---------------------------------------------------------------------------------------------------------------------
# Task 53: the blade, read from the CAM's own drawing (.asd) beside the program
# ---------------------------------------------------------------------------------------------------------------------
fake_asd = syn.asd_file


def test_the_asd_reader_finds_each_tool_and_the_blade(tmp_path):
    from cnc import asd
    p = str(tmp_path / "x.asd")
    fake_asd(p, [("TERMINATOR", 0.135, 7.4685), ("WATER JET12", 0.08, 3.0), ("TERMINATOR", 0.135, 7.4685)])
    assert asd.tools(open(p, "rb").read()) == [("TERMINATOR", 0.135, 7.4685), ("WATER JET12", 0.08, 3.0), ("TERMINATOR", 0.135, 7.4685)]
    b = asd.blade(p)
    assert (b["name"], b["kerf"], b["radius"], b["records"]) == ("TERMINATOR", 0.135, 7.4685, 2)
    fake_asd(p, [("TERMINATOR_MITER", 0.1926, 7.4685)])               # only the tilted blade's record: its kerf set upright
    assert asd.blade(p)["kerf"] == pytest.approx(0.135, abs=0.0005)
    fake_asd(p, [("WATER JET12", 0.08, 3.0)])                         # no blade at all
    assert asd.blade(p) is None and asd.blade(str(tmp_path / "missing.asd")) is None


def test_another_blade_in_the_asd_is_a_note_and_the_checks_use_it(tmp_path):
    job = syn.vanity()
    prog, lay = syn.write(str(tmp_path), job)
    usual = cnc_check.check(prog, lay)
    (info,) = found(usual, "P9", "INFO")
    assert info.title.startswith("Blade: the usual numbers (no .asd)")
    fake_asd(os.path.splitext(prog)[0] + ".asd", [("NEW BLADE", 0.125, 7.0), ("WATER JET12", 0.08, 3.0)])
    res = cnc_check.check(prog, lay)
    (note,) = found(res, "P9", "NOTE")
    assert note.title == ('Blade in the CNC programmer\'s file: NEW BLADE, kerf 0.125", radius 7" (usual: 0.135" kerf, 7.4685" radius). '
                          "The checks use the CNC programmer's.")
    assert res["machine"].blade_radius == 7.0 and res["machine"].blade_kerf == 0.125 and "blade_radius" in res["overridden"]
    assert res["machine"].reach_top(1.25) < usual["machine"].reach_top(1.25)      # a smaller blade: a shorter slot past each cut
    assert res["job"].record["blade"] == dict(name="NEW BLADE", kerf=0.125, radius=7.0, source="asd")
    fake_asd(os.path.splitext(prog)[0] + ".asd", [("TERMINATOR", 0.135, 7.4685)])
    (same,) = found(cnc_check.check(prog, lay), "P9", "INFO")
    assert same.title == 'Blade in the CNC programmer\'s file: TERMINATOR, kerf 0.135", radius 7.4685", the usual one.'


# ---------------------------------------------------------------------------------------------------------------------
# Task 54: the job's memory: what was cut, and what is still to cut
# ---------------------------------------------------------------------------------------------------------------------
def mine(res):
    """The flags of the checks Task 54 changed (a made-up slab this wide has a left-over warning of its own)."""
    return [f for f in flagged(res) if f.rule in ("C1", "S7", "A13")]


def test_an_outline_with_no_cuts_is_still_to_cut_or_taken_as_cut_before(tmp_path):
    """The shop, 2026-12-16: "First counters always, Then backsplashes." A splash strip beside a counter this program
    cuts is still to cut (the second part); a counter beside a program that cuts only a splash is taken as cut before."""
    for d in ("a", "b"):
        (tmp_path / d).mkdir()
    job = syn.vanity(slab=syn.scan(126, 40))
    job.pieces.append(syn.Piece(syn.rect(82, 4, 32, 4), cut=False))
    res = run(tmp_path / "a", job)
    (s7,) = found(res, "S7")
    assert s7.title == ('An outline of 32" × 4" in the layout has no cuts in this program: still to cut, a strip 4" deep, a splash, '
                        'the second part of the job, while this program cuts the first.')
    rec = res["job"].record
    assert [(o["size"], o["how"], o["bbox"]) for o in rec["later"]] == [('32" × 4"', "second part", [82.0, 4.0, 114.0, 8.0])]
    assert rec["assumed"] == [] and rec["slab"] == "9000001" and not mine(res)
    assert '  not cut by this program: an outline of 32" × 4", no label: still to cut, the second part of the job' in report.text(res).splitlines()
    # a splash strip alone, its front cut run on into the counter it does not cut: taken as cut before, nothing to look at
    only = syn.Job(name="made-up splash program", slab=syn.scan(126, 40),
                   pieces=[syn.Piece(syn.rect(13, 8, 60, 4)), syn.Piece(syn.rect(82, 4, 40, 20), cut=False)])
    ops = syn.plan(only)
    lengthen(blade(ops, edge=0), 6.0)
    res = run(tmp_path / "b", only, ops)
    assert not mine(res)
    (c1,) = [f for f in found(res, "C1", "INFO") if "taken as cut before" in f.title]
    assert c1.title.endswith('into the 40" × 20" outline taken as cut before: a counter 20" deep, while this program cuts only the second part '
                             'of the job: counters are cut first.')
    (s7,) = found(res, "S7")
    assert "taken as cut before" in s7.title and s7.lines[-1] == "Not proven: the record keeps it as taken, not as cut."
    assert [o["size"] for o in res["job"].record["assumed"]] == ['40" × 20"'] and res["job"].record["later"] == []


def test_a_note_of_the_programmers_leaves_an_outline_for_later(tmp_path):
    """Three real programs have "BCK Later" written inside a backsplash they do not cut."""
    job = syn.vanity(slab=syn.scan(126, 40))
    job.pieces.append(syn.Piece(syn.rect(82, 4, 40, 20), cut=False))
    job.notes.append(("BCK Later", 95.0, 12.0))
    ops = syn.plan(job)
    lengthen(blade(ops, edge=0), 6.0)
    res = run(tmp_path, job, ops)
    # Task 65: a slot into an outline the CNC programmer marked "Later" is a WARNING, with what to do when it is programmed
    (c,) = found(res, "C1", "WARNING")
    assert not found(res, "C1", "CRITICAL")
    assert c.title.endswith("into the 'BCK Later' outline (40\" × 20\"). It is not cut in this program and its real size is not known "
                            "yet: when it is programmed, keep it clear of this slot, or move it.")
    assert c.lines[0].startswith('The CNC programmer marked it "BCK Later": it is in the layout, and this program does not cut it.')
    assert c.numbers["marked"] == "BCK Later" and c.numbers["later"] == "note"
    assert [(o["how"], o["note"]) for o in res["job"].record["later"]] == [("note", "BCK Later")]


def test_a13_a_later_program_cuts_what_was_left_for_later_or_lays_a_piece_over_it(tmp_path):
    for d in "1234567":
        (tmp_path / d).mkdir()
    first = syn.vanity(slab=syn.scan(126, 40))
    first.pieces.append(syn.Piece(syn.rect(82, 4, 32, 4), cut=False))
    rec = run(tmp_path / "1", first, sent="2026-01-04 10:00:00.000")["job"].record
    # the second program cuts that strip: one line, which the chat shows with a tick
    second = syn.Job(name="made-up second part", slab=syn.scan(126, 40), pieces=[syn.Piece(syn.rect(82, 4, 32, 4))])
    res = checked(tmp_path / "2", second, so_far=[rec])
    (a,) = found(res, "A13")
    assert a.level == "INFO" and a.title == 'Cuts the piece left for later on Jan 4 ("made-up vanity"): 32" × 4".'
    assert a.numbers["ok"] and a.numbers["pieces"] == ["A"] and not mine(res)
    # one that lays a piece over it instead and does not cut it: was the plan changed?
    third = syn.Job(name="made-up changed plan", slab=syn.scan(126, 40), pieces=[syn.Piece(syn.rect(80, 2, 30, 10))])
    (w,) = found(checked(tmp_path / "3", third, so_far=[rec]), "A13")
    assert w.level == "WARNING" and w.title == 'Piece A lies over the 32" × 4" piece left for later on Jan 4 ("made-up vanity"). Was the plan changed?'
    assert w.numbers["over"] == pytest.approx(112.0, abs=0.01)
    # its clean twin on another slab (no slab ID, no outline of that program in it): nothing
    twin = syn.Job(name="made-up other slab", slab=syn.rect(0, 0, 126, 40), slab_kind="drawn", pieces=[syn.Piece(syn.rect(80, 2, 30, 10))])
    assert not found(checked(tmp_path / "4", twin, so_far=[rec]), "A13")
    # once a program has cut it, a later one is told nothing more about it
    assert not found(checked(tmp_path / "5", third, so_far=[rec, res["job"].record]), "A13")
    # a piece cut from that stone as it was meant (within it): a tick too, and the record keeps that stone as used
    inside = syn.Job(name="made-up splash cut smaller", slab=syn.scan(126, 40), pieces=[syn.Piece(syn.rect(83, 4.25, 30, 3.5))])
    got = checked(tmp_path / "6", inside, so_far=[rec])
    (u,) = found(got, "A13")
    assert u.level == "INFO" and u.title == 'Cuts A from the stone left for later on Jan 4 ("made-up vanity"): 32" × 4".' and u.numbers["used"]
    assert [o["size"] for o in got["job"].record["used"]] == ['32" × 4"']
    assert not found(checked(tmp_path / "7", third, so_far=[rec, got["job"].record]), "A13")


def test_the_left_for_later_list_follows_the_records_in_the_order_they_were_sent():
    from cnc import areas
    strip = dict(bbox=[82.0, 4.0, 114.0, 8.0], area=128.0, size='32" × 4"', how="second part")
    one = dict(program="one", sent="2026-01-04 10:00:00", outlines=[], later=[strip], slab="9")
    two = dict(program="two", sent="2026-01-05 10:00:00", outlines=[], later=[dict(strip, **{"from": "one", "since": one["sent"]})])
    three = dict(program="three", sent="2026-01-06 10:00:00", outlines=[dict(label="A", bbox=[82.0, 4.0, 114.0, 8.0], area=128.0)])
    (left,) = areas.still_to_cut([two, one])
    assert (left["from"], left["sent"], left["slab"]) == ("one", "2026-01-04 10:00:00", "9")       # left once, by the first one
    assert areas.still_to_cut([one, two, three]) == []


# ---------------------------------------------------------------------------------------------------------------------
# Task 61: every pierce in the waste, at least 1/2" from a finished edge
# ---------------------------------------------------------------------------------------------------------------------
def waste_pierce(x):
    """The vanity, its first corner run started at a pierce in the waste at (x, 9), right of the top's right edge (x = 73)."""
    job = syn.vanity()
    ops = syn.plan(job)
    first = jets(ops)[0]
    start_at(first, (x, 9.0))
    ops.insert(ops.index(first), dict(kind="pierce", at=(x, 9.0), piece=0, cutout=None))
    return job, ops


def test_a2_a_pierce_in_the_waste_near_a_finished_edge_is_a_warning(tmp_path):
    """The shop (2026-12-16): "we need to avoid start cutting with waterjet anything without pierce (not cut outs),
    anything. it shall start with pierce and then approach the stone cut and start cutting actual cuts"."""
    job, ops = waste_pierce(73.25)
    res = run(tmp_path, job, ops)
    (w,) = [f for f in found(res, "A2") if f.numbers.get("waste")]
    assert (w.level, w.piece, w.step) == ("WARNING", "A", 13)
    assert w.title == ("Step 13: the waterjet pierces 1/4\" (0.25) from piece A's edge. Pierce at least 1/2\" away in the waste and lead "
                       "in, or the stone can chip there.")
    assert w.numbers["distance"] == pytest.approx(0.25) and w.numbers["edge_at"] == pytest.approx([73.0, 9.0]) and w.advice
    # its clean twin: 3/4" off the edge, one INFO line with the nearest
    job, ops = waste_pierce(73.75)
    os.makedirs(str(tmp_path / "far"))
    (i,) = [f for f in found(run(tmp_path / "far", job, ops), "A2") if f.numbers.get("waste")]
    assert i.level == "INFO" and i.title.startswith('Every pierce in the waste is 1/2" or more from a piece\'s edge: the nearest 3/4" (0.75)')


def test_a2_the_cut_outs_own_pierces_and_c2_are_as_before(tmp_path):
    """A pierce inside a cut-out is judged as before; one on the piece is C2's, never also a waste pierce."""
    job = syn.backsplash()
    ops = syn.plan(job)
    res = run(tmp_path, job, ops)
    assert not [f for f in found(res, "A2") if f.numbers.get("waste") and f.level != "INFO"]
    assert [f.level for f in found(res, "A2") if not f.numbers.get("waste") and f.numbers.get("kind") != "way out"] == ["INFO"] * 3
    pierce = next(o for o in ops if o["kind"] == "pierce" and o["cutout"] == 0)
    pierce["at"] = (20.0, 20.0)
    start_at(jets(ops, cutout=0)[0], (20.0, 20.0))
    os.makedirs(str(tmp_path / "on"))
    res = run(tmp_path / "on", job, ops)
    assert any("the pierce is on piece A" in f.title for f in found(res, "C2", "CRITICAL"))
    assert not [f for f in found(res, "A2") if f.numbers.get("waste") and f.level == "WARNING"]


# ---------------------------------------------------------------------------------------------------------------------
# Task 62: the waterjet miter cut (SJ12_MITERCUT_WATERJET) and the tilted run's setting (SJ16_ARC_MITER_SET)
# ---------------------------------------------------------------------------------------------------------------------
def test_the_waterjet_miter_cut_is_a_tilted_run_and_its_setting_no_p8():
    text = "\r\n".join(["N1 SJ1_THICKNESS(1.25)", "N2 T2 D1", 'N3 SJ12_MITERCUT_WATERJET("G41",10.0,5.0,10.0,9.5,12,45.5,0,0,1.25)',
                        "N4 G90 G0 X20.0 Y5.0 Z3.25 A0.0", "N5 SJ16_ARC_MITER_SET(1)", "N6 SJ4_WATERJET_CUT_ON", "N7 SJ15_MITER_ANGLE(45.5)",
                        "N8 G90  G42 G1 X20.0 Y9.0 A45.5 C-90.0 F = 5.0", "N9 SJ16_ARC_MITER_SET(0)", "N10 SJ5_WATERJET_CUT_OFF",
                        'N11 SJ12_MITERCUT_WATERJET("G40",1,2,3,4,12,45.5,0,0,1.25)'])
    prog = mpf.parse(text)
    first, second = [o for o in prog.ops if o.kind == "jet"]
    assert (first.start, first.end, first.angle, first.moves[0].comp, first.thickness, first.line) == ((10.0, 5.0), (10.0, 9.5), 45.5, "G41", 1.25, 3)
    assert second.angle == 45.5 and second.moves[0].comp == "G42"               # the tilt of the run it stands in
    assert [(n, why) for n, _, why in prog.unknown] == [(11, "a macro the reader does not know")]   # only a side it does not know


def tilted_top(tmp_path, with_run=True):
    """The vanity without its splash, the blade cut along its back edge left out; with_run: that edge cut instead by the
    waterjet tilted at 45.5 degrees, started in the right edge's slot."""
    job = syn.vanity(splash=False)
    ops = syn.plan(job)
    top = blade(ops, piece=0, edge=2)
    ops = [o for o in ops if o is not top]
    run_line = 'SJ12_MITERCUT_WATERJET("G42",73.03,30.0,12.97,30.0,12,45.5,0,0,1.25)'
    return run(tmp_path, job, ops, edit_program=(lambda body: body[:-6] + [run_line] + body[-6:]) if with_run else None)


def test_an_edge_cut_by_the_tilted_waterjet_is_cut_through(tmp_path):
    os.makedirs(str(tmp_path / "none"))
    assert found(tilted_top(tmp_path / "none", with_run=False), "S6", "WARNING")      # the back edge left uncut
    res = tilted_top(tmp_path)
    assert not found(res, "S6") and not found(res, "S2") and not found(res, "P8") and not found(res, "P3")
    (s,) = [s for s in res["st"].steps if s.kind == "jet" and s.angle]
    assert s.starts_in == "slot" and [r.label for r in s.frees] == ["A"]
    assert any(ln.startswith(f"  {s.n:>3}  waterjet 45.5° (73.03, 30.00) -> (12.97, 30.00)") for ln in report.text(res).splitlines())
    (d,) = [x for x in report.to_dict(res)["steps"] if x["n"] == s.n]
    assert (d["kind"], d["angle"], d["comp"]) == ("jet", 45.5, ["G42"])
    from cnc import picture
    import matplotlib.pyplot as plt
    fig, ax, lay = picture.draw(res)
    try:
        assert f"waterjet at 45.5°: step {s.n}, tilted to finish a mitered corner" in {t.get_text() for t in fig.findobj(matplotlib_text())}
    finally:
        plt.close(fig)


def matplotlib_text():
    from matplotlib.text import Text
    return Text
