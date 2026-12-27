"""Tests of the pictures for the chat (cnc/closeups.py, Task 44; the shop, 2026-12-15: "I love to get pictures with
details - not only text"), on made-up programs and layouts. No real file, no network.

Each close-up is drawn from a made-up job with one planted mistake, read back for texts on lines or on other texts (and
nearer to them than a third of their size), texts with no free place, lines past the edge and texts under 30 px, and
checked for the finding's own numbers.
"""
import base64
import copy
import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import matplotlib.pyplot as plt  # noqa: E402

import cnc_synthetic as syn  # noqa: E402
import test_cnc as T  # noqa: E402
import test_cnc_templates as TT  # noqa: E402
from cnc import closeups, cnc_check, report  # noqa: E402
from cnc.words import inch  # noqa: E402

CMD = os.path.join(ROOT, "cnc", "closeups.py")


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def data_of(res) -> dict:
    """The check's data as the job record keeps it: plain JSON."""
    return json.loads(json.dumps(report.to_dict(res)))


def run(tmp_path, job, ops=None):
    prog, lay = syn.write(str(tmp_path), job, ops=ops)
    return data_of(cnc_check.check(prog, lay))


def the(data, rule, level=None):
    hits = [f for f in data["findings"] if f["rule"] == rule and f["level"] in ((level,) if level else ("CRITICAL", "WARNING"))]
    assert hits, [(f["rule"], f["level"]) for f in data["findings"]]
    return hits[0]


def shown(data, f) -> str:
    """Draws the close-up of f, checks it has no fault, and returns every text on it."""
    fig, ax, lay, said = closeups.closeup(data, f)
    try:
        assert closeups.faults(fig, ax, lay) == []
        return "\n".join([t.get_text() for t in ax.texts] + [t.get_text() for t in fig.texts])
    finally:
        plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------------
# the made-up jobs, one planted mistake each
# ---------------------------------------------------------------------------------------------------------------------
def c1_past_the_end(tmp_path):
    job = syn.kitchen_l()
    ops = syn.plan(job)
    T.lengthen(T.blade(ops, edge=3), 4.0)                # the cut down the inside of the upright leg, on toward the inside corner
    return run(tmp_path, job, ops)


def jet_on_the_piece(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    T.start_at(T.jets(ops)[0], (20.0, 12.0))            # a waterjet run started in the middle of the top
    return run(tmp_path, job, ops)


def test_c1_the_cut_the_stop_the_slot_and_how_far_it_runs_into_the_piece(tmp_path):
    data = c1_past_the_end(tmp_path)
    f = the(data, "C1", "CRITICAL")
    n = f["numbers"]
    assert n["past"] == "end" and n["to_piece"] + n["into"] == pytest.approx(n["reach"], abs=0.02)      # stop, gap and slot agree
    text = shown(data, f)
    # Task 65: where the blade comes up, and how far its slot reaches past that point; the rest where there is room
    assert n["up"] and "blade comes up here" in text and f'slot reaches {inch(n["reach"])} past the end' in text
    assert f'slot runs {inch(n["into"])} into A' in text or f'{inch(n["into"])} into A' in text
    assert "F1 · Blade slot" in text and "critical · step" in text


def test_c1_a_cut_that_itself_runs_in_the_piece(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    T.shift(T.blade(ops, edge=2), 0.0, -0.135)           # the back edge's blade line, one blade onto the piece
    data = run(tmp_path, job, ops)
    f = the(data, "C1", "CRITICAL")
    assert "to_piece" not in f["numbers"]
    assert f'the slot runs {inch(f["numbers"]["into"])} into A' in shown(data, f)
    c6 = the(data, "C6", "WARNING")                      # a rule with no close-up of its own: its place, with its mark
    assert c6["id"] in shown(data, c6)


def test_a8_the_slab_edge_the_cut_and_the_limit(tmp_path):
    data = run(tmp_path, syn.vanity(at=(13.0, 0.17)))
    f = the(data, "A8", "CRITICAL")
    n = f["numbers"]
    assert len(n["edge_at"]) == 2 and len(n["gap_at"]) == 2 and len(n["gap_edge"]) == 2
    text = shown(data, f)
    assert f'{inch(n["piece_gap"])} from A to the slab\'s edge' in text and f'limit {inch(n["limit"])}' in text


def test_a3_both_pieces_both_cuts_the_gap_and_the_limit(tmp_path, monkeypatch):
    """Task 59: two panels. Above, the run: both pieces, the gap at the narrow end; below, the section across the gap:
    the two slots (here they overlap: the gap is under two blades' width) and what is between them. Task 70 (the shop,
    2026-12-18: "a fat orange line which overlaps literally everything"): the gap a light fill inside it with its two
    edges thin, the slots see-through, and a gap too narrow to see at the run's scale magnified 6 times or more at its
    narrowest point, in a row of its own under the run, with the stone left between the two slots in words."""
    data = run(tmp_path, syn.strips(gap=0.2))
    f = the(data, "A3", "CRITICAL")
    n = f["numbers"]
    assert n["narrow"] and n["wide"]
    fig, ax, lay, said = closeups.closeup(data, f)
    try:
        assert closeups.faults(fig, ax, lay) == []
        assert len(fig.axes) == 4 and fig.get_size_inches()[1] > fig.get_size_inches()[0]        # upright: the run, the inset, the section
        top = "\n".join(t.get_text() for t in ax.texts)
        low = "\n".join(t.get_text() for t in fig.axes[3].texts)
        head = "\n".join(t.get_text() for t in fig.texts)
        widths = [ln.get_linewidth() for ln in ax.lines if ln.get_color() == closeups.mk.SEV["CRITICAL"]]
    finally:
        plt.close(fig)
    assert f'{inch(n["gap"])} apart' in top and "A" in top and "B" in top
    assert head.startswith("CRITICAL F") and "Pieces too close" in head and "its narrowest point" in head
    mag = int(re.search(r"×(\d+) at the narrowest point", head).group(1))
    assert mag >= closeups.INSET_MAG and "the two slots overlap here" in head
    assert widths and max(widths) <= 1.5                                                       # no fat line over the drawing
    assert "the two slots overlap: no stone left between them" in low and f'limit {inch(n["limit"])}' in low and "0.135" in low
    # a gap that shows at the run's scale gets no inset: the two panels as before (an A3 runs 12" or more, so at its
    # scale every gap under 5/8" is under 10 pt: here the threshold is lowered instead; this 0.2" gap is 1.4 pt)
    monkeypatch.setattr(closeups, "INSET_GAP_PT", 1.0)
    fig, ax, lay, said = closeups.closeup(data, f)
    try:
        assert closeups.faults(fig, ax, lay) == [] and len(fig.axes) == 3
    finally:
        plt.close(fig)


def test_a4_the_left_over_the_slot_that_runs_into_it_and_both_sizes(tmp_path):
    job = syn.big_slab()
    ops = syn.plan(job)
    T.lengthen(T.blade(ops, edge=1), 30.0)               # the right end of the top, 30" on up the slab
    data = run(tmp_path, job, ops)
    f = the(data, "A4", "CRITICAL")                      # the cut itself crosses the left-over (Task 51)
    n = f["numbers"]
    text = shown(data, f)
    assert f'could be saved:\n{inch(n["width"])} × {inch(n["height"])}' in text and f'slot runs {inch(n["into"])}\ninto it' in text
    assert f'left with these cuts:\n{inch(n["left"][0])} × {inch(n["left"][1])}' in text and len(n["left_at"]) == 2


def test_the_waterjet_the_start_the_edge_and_how_far_inside(tmp_path):
    data = jet_on_the_piece(tmp_path)
    c2, c3, s2 = the(data, "C2", "CRITICAL"), the(data, "C3", "CRITICAL"), the(data, "S2", "CRITICAL")
    assert f'{inch(c2["numbers"]["inside"])} inside the edge of A' in shown(data, c2) and len(c2["numbers"]["edge_at"]) == 2
    assert f'offset onto A: {inch(c3["numbers"]["undersize"])} too small' in shown(data, c3)
    assert "the run starts in solid stone" in shown(data, s2)


def test_a2_an_outlet_started_on_its_edge(tmp_path):
    data = run(tmp_path, syn.backsplash(pierce=0.04))
    f = the(data, "A2", "WARNING")
    n = f["numbers"]
    assert f'{inch(n["distance"])} from the edge (at least {inch(n["limit"])})' in shown(data, f)


def test_s6_the_stretch_left_uncut_with_its_length(tmp_path):
    job = syn.vanity()
    ops = syn.plan(job)
    ops.remove(T.jets(ops)[0])                           # a corner of the top
    data = run(tmp_path, job, ops)
    f = the(data, "S6", "WARNING")
    (x, y, L), = f["numbers"]["stretches"]
    assert f"{inch(L)} not cut through" in shown(data, f)
    assert data["drawing"]["uncut"] and data["drawing"]["uncut"][0]["label"] == "A"


def test_s6_a_strip_left_on_an_edge_its_width_the_cut_beside_it_and_the_edge(tmp_path):
    """Task 64: the strip in orange with its width, the waterjet's cut beside it at its real width with its step and the
    piece it runs along, the piece's edge; one picture, with the finding's own words in its caption."""
    job = syn.niches()
    ops = syn.plan(job)
    ops.remove(T.jets(ops, piece=2)[0])
    data = run(tmp_path, job, ops)
    f = the(data, "S6", "WARNING")
    assert f["topic"] == "Strip left" and closeups.places(f) == 1
    text = shown(data, f)
    for words in ('1/16" strip left (0.055")', f"step {f['step']}:", "waterjet along C", "B's left edge", "Strip left"):
        assert words in text.replace("\n", " "), words
    assert text.count(f"step {f['step']}:") == 1 and f"step {f['step']}\n" not in text + "\n"      # named once, by its own words
    got = closeups.pictures(data, str(tmp_path / "pics"), dict(show=[f["id"]]))
    assert [p["caption"] for p in got["photos"]] == [f"WARNING {f['id']} · Strip left: {f['title']}"] and not got["failed"]


def test_a1_the_sink_the_panels_and_the_wall_each_with_its_limit(tmp_path):
    res = TT.kitchen_sink(tmp_path, x=21.9)              # 1.9" to a cabinet panel: no room for the anchors (Task 52)
    data = data_of(res)
    f = the(data, "A1", "CRITICAL")
    a, b = sorted(f["numbers"]["panels"])
    text = shown(data, f)
    assert f'{inch(a)} to the panel:\n1/8" reveal + 1" lip,\n25/32" for the anchors (need 1")' in text and f'{inch(b)} to the panel (limit 2 1/8")' in text
    assert f'{inch(f["numbers"]["wall"])} to the wall (limit 5 1/2")' in text and "cut-out A1" in text
    sink = data["drawing"]["sinks"][0]
    assert sink["label"] == "A1" and sink["panel_limit"] == 2.125 and {ln["what"] for ln in sink["lines"]} == {"panel", "wall"}
    assert data["drawing"]["cabinets"] and data["drawing"]["templates"][0]["laid"]


def test_a1_the_close_up_says_what_the_sink_takes_past_its_cut_out(tmp_path):
    """Task 86: the reveal and the lip by themselves, as the templater gave them. The outline he drew round the cut-out is the rim itself; and a finding stored
    before the reveal was counted has the words it had."""
    data = data_of(TT.near_panel(tmp_path, TT.held_facts(tmp_path / "t", None, None, lip=0.75, lip_how='"3/4 in" in the email', lip_known=True), 1.5))
    f = the(data, "A1", "CRITICAL")
    assert '1 1/2" to the panel:\n1/8" reveal + 3/4" lip,\n5/8" for the anchors (need 1")' in shown(data, f)
    for gone in (dict(over=0.0), dict(over=None), dict(lip=None)):
        assert '1 1/2" to the panel:\n5/8" for the anchors (need 1")' in shown(data, dict(f, numbers=dict(f["numbers"], **gone)))


def test_a1_on_its_base_the_close_up_names_no_anchors(tmp_path):
    f_ = TT.held_facts(tmp_path / "t", "base", '"on its base"')
    data = data_of(TT.near_panel(tmp_path, f_, 1.0))
    f = the(data, "A1", "CRITICAL")
    text = shown(data, f)
    assert '1" to the panel:\non its base it needs 1 1/8"' in text and '5" to the panel (limit 1 1/8")' in text and "anchors" not in text
    assert closeups.pictures(data, str(tmp_path / "pics"), dict(show=[f["id"]]))["failed"] == []


def test_a9_the_corner_with_the_radius_asked_for(tmp_path):
    f_ = TT.facts(tmp_path / "t", [TT.L_TOP])
    res = TT.check(tmp_path, [TT.laid(TT.L_TOP, radius={3: 0.25, 4: 0.5}, sinks=[TT.SINK])], [f_])       # corner 5 lost its radius
    data = data_of(res)
    f = the(data, "A9", "WARNING")
    assert f["numbers"]["least"] > 0
    assert 'square: the templater drew R 1/4"' in shown(data, f)


def test_t2_the_programs_piece_over_the_templaters_the_right_way_up(tmp_path):
    f_ = TT.facts(tmp_path / "t", [TT.L_TOP])
    res = TT.check(tmp_path, [TT.laid(TT.L_TOP, mirror=True, sinks=[TT.SINK])], [f_])
    data = data_of(res)
    f = the(data, "T2", "CRITICAL")
    (tpl,) = data["drawing"]["templates"]
    assert tpl["flipped"] and tpl["right_way_up"] and len(tpl["right_way_up"]) == len(tpl["laid"])
    text = shown(data, f)
    assert "this program's piece" in text and "The templater's piece, the right way up" in text


# ---------------------------------------------------------------------------------------------------------------------
# the slab's photo (Task 79)
# ---------------------------------------------------------------------------------------------------------------------
def on_the_slab(data, name=""):
    """Draws the slab's photo, checks it has no fault; (every text on the drawing, the title, its width and height in pixels, what it shows of the
    slab: the share of its width and of its height)."""
    fig, ax, lay = closeups.slab_photo(data, name)
    try:
        assert closeups.faults(fig, ax, lay, slab=True) == []
        w, h = (round(v * closeups.SLAB_DPI) for v in fig.get_size_inches())
        slab = data["layout"]["slab"]["bounds"]
        (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
        return [t.get_text() for t in ax.texts], fig.texts[0].get_text(), (w, h), ((slab[2] - slab[0]) / (x1 - x0), (slab[3] - slab[1]) / (y1 - y0))
    finally:
        plt.close(fig)


@pytest.mark.parametrize("key", sorted(syn.JOBS) + sorted(T.PLANTED))
def test_the_slabs_photo_has_every_letter_and_every_mark_and_no_text_on_a_line(tmp_path, key):
    job, ops = T.PLANTED[key]() if key in T.PLANTED else (syn.JOBS[key](), None)
    data = run(tmp_path, job, ops)
    texts, title, (w, h), _ = on_the_slab(data)
    assert {f["id"] for f in data["findings"] if f["level"] in ("CRITICAL", "WARNING", "CHECK") and f["at"]} <= set(texts)
    assert {p["label"] for p in data["pieces"]} <= set(texts)
    assert title == data["program"]["name"] and max(w, h) <= 2560
    assert not [t for t in texts if t.startswith("step")]                     # the steps' numbers stand on the sheet


def test_the_slab_fills_its_photo_and_nothing_stands_beside_it(tmp_path):
    """The shop, 2026-12-23: "first I want to see general pics of the whole area ... big enough to see evrything"."""
    *_, (w, h), (across, up) = on_the_slab(run(tmp_path, syn.kitchen_l()))
    assert w == 2560 and across > 0.93 and up > 0.9                           # 5% white round it; the program's name over it
    data = run(tmp_path, syn.kitchen_l())
    slab = data["layout"]["slab"]                                             # a strip of a slab: white above and below, never a thin ribbon
    slab["outline"] = [[0.0, 0.0], [0.0, 10.0], [126.0, 10.0], [126.0, 0.0], [0.0, 0.0]]
    slab["bounds"] = [0.0, 0.0, 126.0, 10.0]
    data.update(pieces=[], cutouts=[], others=[], steps=[], findings=[])
    texts, _, (w, h), (across, _) = on_the_slab(data)
    assert texts == [] and w == 2560 and abs(w / h - closeups.SLAB_SHAPE[1]) < 0.01 and across > 0.93


def test_under_a_letter_stands_its_name_in_the_job_else_its_size_and_a_shape_kept_says_why(tmp_path):
    data = run(tmp_path, syn.JOBS["with_kept"]())
    texts, *_ = on_the_slab(data)
    a = next(p for p in data["pieces"] if p["label"] == "A")
    assert closeups.size(a["width"], a["height"]) in texts
    (kept,) = data["others"]
    assert kept["words"] and any(t.startswith(kept["words"]) for t in texts)
    data["jobs"] = [dict(labels=dict(A="island"))]
    texts, *_ = on_the_slab(data)
    assert "island" in texts and closeups.size(a["width"], a["height"]) not in texts


def test_a_long_program_name_is_whole_in_smaller_letters(tmp_path):
    name = "1234567 Jane Roe and John Doe 12 Demo Street Unit C_4_Kitchen, Island, 4 Bathrooms, Bar"
    data = run(tmp_path, syn.vanity())
    fig, ax, lay = closeups.slab_photo(data, name)
    try:
        (title,) = fig.texts
        assert title.get_text() == name and closeups.SLAB_MIN_PT <= title.get_fontsize() < closeups.NAME_PT[0]
        assert closeups.faults(fig, ax, lay, slab=True) == []
    finally:
        plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------------
# what is drawn for a message
# ---------------------------------------------------------------------------------------------------------------------
def nine(data) -> dict:
    """The data of a program with nine problems (the C1 of the made-up kitchen, nine times): 2 CRITICAL, 7 WARNING."""
    out = copy.deepcopy(data)
    f = the(out, "C1", "CRITICAL")
    out["findings"] = [dict(f, id=f"F{k}", level="CRITICAL" if k in (4, 8) else "WARNING") for k in range(1, 10)]
    return out


def test_nine_problems_get_six_close_ups_critical_first_and_the_rest_is_said(tmp_path):
    """One close-up per problem, CRITICAL first, ten at most; past ten the last caption says how many more are on the sheet. Each caption starts
    with the level and the number."""
    data = nine(c1_past_the_end(tmp_path))
    ask = closeups.default_ask(data)
    assert ask["show"] == ["F4", "F8", "F1", "F2", "F3", "F5", "F6", "F7", "F9"] and ask["more"] == 0
    got = closeups.pictures(data, str(tmp_path / "out"), ask)
    assert got["failed"] == [] and [p["id"] for p in got["photos"]] == ["F4", "F8", "F1", "F2", "F3", "F5", "F6", "F7", "F9"]
    f4 = got["photos"][0]
    assert f4["caption"].startswith("CRITICAL F4 · Blade slot: Step ") and len(f4["caption"]) <= 1000
    assert got["photos"][2]["caption"].startswith("WARNING F1 · Blade slot: ")
    twelve = copy.deepcopy(data)                     # twelve problems: ten pictures, and the rest said on the last one
    twelve["findings"] += [dict(data["findings"][0], id=f"F{k}") for k in (10, 11, 12)]
    more = closeups.pictures(twelve, str(tmp_path / "out12"))
    assert len(more["photos"]) == 10 and more["photos"][-1]["caption"].endswith("… and 2 more on the sheet.")
    from PIL import Image
    for p in got["photos"]:
        with Image.open(tmp_path / "out" / p["file"]) as im:
            assert im.size[0] == 1080 and im.size[1] >= 1080


def test_a_clean_program_gets_the_slabs_photo_alone_and_none_when_it_is_not_asked_for(tmp_path):
    data = run(tmp_path, syn.vanity())
    assert closeups.pictures(data, str(tmp_path / "out")) == dict(slab=dict(file="slab.png"), photos=[], failed=[])
    assert (tmp_path / "out" / "slab.png").is_file()
    assert closeups.pictures(data, str(tmp_path / "none"), dict(slab=False, show=[])) == dict(slab=None, photos=[], failed=[])


def test_a_slab_that_cannot_be_drawn_is_named_and_the_close_ups_still_come(tmp_path, monkeypatch):
    data = jet_on_the_piece(tmp_path)
    monkeypatch.setattr(closeups, "slab_photo", lambda data, name="": 1 / 0)
    got = closeups.pictures(data, str(tmp_path / "out"))
    assert got["slab"] is None and got["photos"] and got["failed"] == [dict(id="slab", why="ZeroDivisionError: division by zero")]


def test_a_close_up_that_fails_is_named_and_the_others_are_drawn(tmp_path, monkeypatch):
    data = jet_on_the_piece(tmp_path)
    monkeypatch.setitem(closeups.SHOTS, "C3", lambda sc, f: 1 / 0)
    got = closeups.pictures(data, str(tmp_path / "out"))
    assert [p["id"] for p in got["photos"]] == ["F1", "F3"]
    assert got["failed"] == [dict(id="F2", why="ZeroDivisionError: division by zero")]


def test_a_finding_with_no_place_gets_no_close_up(tmp_path):
    job = syn.vanity()
    data = run(tmp_path, job)
    p1 = dict(id="F9", rule="P1", topic="Thickness", level="WARNING", piece="", step=None, title="The program does not give the thickness.",
              lines=[], numbers={}, at=None)
    data["findings"].append(p1)
    ask = closeups.default_ask(data)
    assert ask["show"] == [] and ask["more"] == 1
    with pytest.raises(ValueError):
        closeups.closeup(data, p1)


def test_the_same_data_gives_the_same_pictures(tmp_path):
    data = c1_past_the_end(tmp_path)
    one, two = closeups.pictures(data, str(tmp_path / "one")), closeups.pictures(data, str(tmp_path / "two"))
    assert one == two
    for p in [one["slab"], *one["photos"]]:
        assert (tmp_path / "one" / p["file"]).read_bytes() == (tmp_path / "two" / p["file"]).read_bytes()


def test_hd_saves_the_same_picture_at_twice_the_density_for_whatsapp(tmp_path):
    """Task 68 (the shop: "Must very good resolution of the photo"): with "hd" asked, each close-up is also saved at twice
    the density, 2160 px wide, for WhatsApp; the picture Telegram gets is the same bytes as without it."""
    from PIL import Image, ImageChops, ImageStat
    data = c1_past_the_end(tmp_path)
    plain = closeups.pictures(data, str(tmp_path / "plain"))
    hd = closeups.pictures(data, str(tmp_path / "hd"), dict(hd=True))
    assert [{k: v for k, v in p.items() if k != "hd"} for p in hd["photos"]] == plain["photos"] and hd["failed"] == []
    for p, q in zip(plain["photos"], hd["photos"]):
        assert (tmp_path / "hd" / p["file"]).read_bytes() == (tmp_path / "plain" / p["file"]).read_bytes()
        assert q["hd"] == p["file"][:-4] + "-hd.png"
        with Image.open(tmp_path / "plain" / p["file"]) as one, Image.open(tmp_path / "hd" / q["hd"]) as two:
            assert two.size == (2 * one.size[0], 2 * one.size[1]) and two.size[0] == 2160
            small = two.convert("RGB").resize(one.size, Image.LANCZOS)
            assert max(ImageStat.Stat(ImageChops.difference(small, one.convert("RGB"))).mean) < 6     # the same picture


def test_the_command_draws_into_a_folder_and_prints_what_it_drew(tmp_path):
    data = c1_past_the_end(tmp_path)
    (tmp_path / "check.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "ask.json").write_text(json.dumps(dict(name="Demo kitchen", slab=True, show=["F1"], more=0)), encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    done = subprocess.run([sys.executable, "-I", CMD, str(tmp_path / "check.json"), str(tmp_path / "out"), "--ask", str(tmp_path / "ask.json")],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=180)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["slab"] == dict(file="slab.png") and [p["file"] for p in got["photos"]] == ["00-F1.png"] and got["failed"] == []
    assert got["photos"][0]["caption"].startswith("CRITICAL F1 · Blade slot: ")
    assert all((tmp_path / "out" / f).read_bytes()[:8] == base64.b64decode("iVBORw0KGgo=") for f in ("slab.png", "00-F1.png"))


def test_a10_each_outlet_marked_as_the_templater_wanted(tmp_path):
    """Task 46: the piece with his notes, each outlet marked ✓ or ✗; its picture comes before the problems'."""
    data = data_of(TT.splash_check(tmp_path, [TT.LEFT_OUT], extra=[(1.5, 11.0)]))
    line = next(f for f in data["findings"] if f["rule"] == "A10" and f["level"] == "INFO" and f["piece"] == "A")
    every = next(f for f in data["findings"] if f["rule"] == "A10" and (f["numbers"] or {}).get("scope") == "email")
    assert every["at"] is None and every["id"] not in closeups.default_ask(data)["show"]     # the whole email's line (Task 50): no picture
    added = the(data, "A10", "CRITICAL")
    text = shown(data, line)
    for k in (1, 2, 3, 4):
        assert f"✓ outlet {k}" in text
    assert "✗ cut-out A1:\nnot in the templater's drawing" in text and "✗ not as the templater wanted" in text
    assert "✗ cut-out A1:\nnot in the templater's drawing" in shown(data, added)
    ask = closeups.default_ask(data)
    assert ask["show"][0] == line["id"] and added["id"] in ask["show"] and ask["more"] == 0
    assert data["drawing"]["templates"][0]["cutouts"] and len(data["drawing"]["templates"][0]["cutouts"]) == 4


def test_a_pierce_in_the_waste_is_drawn_with_its_distance_to_the_edge(tmp_path):
    """Task 61: the pierce, the piece's edge and the distance written on the picture."""
    job, ops = T.waste_pierce(73.25)
    data = run(tmp_path, job, ops)
    f = next(x for x in data["findings"] if x["rule"] == "A2" and x["level"] == "WARNING")
    text = shown(data, f)
    assert '1/4" from the edge of piece A (at least 1/2")' in text and "pierce" in text
