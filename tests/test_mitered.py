"""Mitered edges (R10) and the center of a sink (R3c), Task 80. The shop, 2026-12-24: "purple line is mitered edge. So it is always 2 sides and
they connect to each other during the install - cut under 45 degree"; and of a line drawn through a sink's cabinet: "that line will be center of
the sink and it is clearly shifted as you can see ... it is not center of the cabinet itselft. This must a warning but not critical".
Made-up drawings only."""
import itertools
import json
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "checker"))
sys.path.insert(0, HERE)

import marks  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from cnc_synthetic import rect  # noqa: E402

MISSING = "its other side is not in this drawing: where is it?"


def rows(res):
    return {c["row"]: c["value"] for c in tc.to_dict(res)["checklist"]}


def names(res):
    return [p.shown for p in res["pieces"]]


def asked(res, rule=None):
    """What the email says of a drawing: [(severity, rule, words)], in the check's order."""
    return [(f.severity, f.rule, f.email["note"].replace("**", "")) for f in res["findings"]
            if f.severity in ("CRITICAL", "WARNING", "CHECK") and rule in (None, f.rule)]


def folder(tmp_path, name):
    os.makedirs(str(tmp_path / name), exist_ok=True)
    return str(tmp_path / name)


# ---------------------------------------------------------------------------- aprons and waterfalls
def test_an_island_and_its_four_aprons_are_eight_joints(tmp_path):
    """No splash, no top, no overhang that is missing, no backsplash: "The latest case ... it is island with miters"."""
    res = tc.run(synthetic.mitered_island(str(tmp_path)))
    assert names(res) == ["top"] + ["miter"] * 4
    assert [p.label for p in res["pieces"]] == ['96" top'] + ['96" x 2 15/16" miter', '42" x 2 15/16" miter'] * 2
    assert [j["how"] for j in res["joints"]] == ["facing"] * 4 + ["corner"] * 4 and all(tc.joint_fits(j) for j in res["joints"])
    assert asked(res) == [] and rows(res) == {"Corners": "radius where needed",
                                              "Mitered edges": 'island and 4 miters 2 15/16": both sides of all 8 joints match, 45°'}
    assert [p["kind"] for p in tc.facts(res)["pieces"]] == ["top"] + ["apron"] * 4
    assert not [f for f in res["findings"] if f.rule == "LEGEND"]                                # purple is a colour the check knows


def test_an_apron_with_a_deeper_part_is_as_tall_as_at_its_ends(tmp_path):
    """The stone in front of a sink goes further down. The deeper part's four corners are between green edges: they need a radius; those at a
    purple edge need none."""
    res = tc.run(synthetic.mitered_island(str(tmp_path), deep=(30.0, 60.0, 11.0)))
    (deep,) = [p for p in res["pieces"] if len(p.sides) > 4]
    assert (deep.label, deep.hangs, deep.drop) == ('96" x 2 15/16" miter', "apron", pytest.approx(2.9375))
    assert rows(res)["Mitered edges"] == 'island and 4 miters 2 15/16": both sides of all 8 joints match, 45°' and "Splashes" not in rows(res)
    assert [(s, r) for s, r, _ in asked(res)] == [("WARNING", "R6")] * 4
    corners = [(c["verdict"], c["colors"]) for c in res["corners"] if c["piece"] is deep]
    assert sorted(v for v, _ in corners) == ["flag"] * 4 + ["mitered"] * 4
    assert all(("magenta" in colors) == (v == "mitered") for v, colors in corners)


def test_two_waterfalls_are_no_tops(tmp_path):
    """The end of the cabinet drawn in one is no sink's cabinet, its red edge is no wall at the back or the front but the floor."""
    res = tc.run(synthetic.waterfalls(str(tmp_path)))
    assert names(res) == ["top", "waterfall", "waterfall"] and [p.label for p in res["pieces"]] == ['90" top'] + ['40" x 36" waterfall'] * 2
    assert rows(res) == {"Island overhang": '1 1/2", 12"', "Corners": "radius where needed",
                         "Mitered edges": "island and 2 waterfalls: both sides of both joints match, 45°"}
    assert not tc.sink_cabinets(res["survey"]) and not res["centers"]
    assert asked(res) == [] and not [f for f in res["findings"] if f.rule in ("R2", "R4")]      # the stone stands on the floor: no gap there (Task 83)


@pytest.mark.parametrize("floor, words", [(None, "perfectly straight"), (0.0, "perfectly straight"), (0.015, "perfectly straight"),      # one line, two in one
                                          (1 / 64, '1/64" off straight'), (1 / 16, '1/16" off straight')])                        # direction, a hair off
def test_a_waterfalls_floor_line_that_is_too_straight(tmp_path, floor, words):
    """The shop, 2026-12-24, to the installation gap that was asked for there: "irrelevant as this side of waterfall goes all the way to the floor. THe
    only thing agent needs to check here is this red line is perfectly straight - in that case I would raise a regular alarm that line is too
    straight - [the templater] did you template the floor or is that perfectly even? Rarely floors are perfectly even"."""
    res = tc.run(synthetic.waterfalls(str(tmp_path), floor=floor))
    told = [(f.severity, f.title) for f in res["findings"] if f.title.startswith("floor line")]
    straight = words == "perfectly straight"
    assert [s for s, _ in told] == ["WARNING" if straight else "INFO"] * 2 and all(words in t for _, t in told)
    assert not [f for f in res["findings"] if f.rule in ("R2", "R4")] and not [g for g in res["gaps"] if g["side"].name == tc.FLOOR]
    note = "the line is too straight. Did you template the floor, or is it perfectly even?"
    assert asked(res) == ([("WARNING", "R10", note)] * 2 if straight else [])
    many = "The lines under 2 waterfalls are **too straight**. Did you template the floor, or is it perfectly even?"
    assert [r["note"] for r in painted.email_rows.drawing_rows(tc.to_dict(res), 1, {}) if r["row"] == "Floor"] == [many] * straight
    pics = painted.email(res, tmp_path / "e")[1] + [painted.sheet(res, tmp_path)]
    for pic in pics:                                                     # beside each pin, and no dashes at the floor
        assert painted.problems(res, pic) == [] and pic.texts.count("too straight, floor templated ?") == 2 * straight
        assert "installation gap ?" not in pic.texts and not pic.drawings[0][1].plan.dashes


def test_a_floor_line_with_a_step_was_templated_and_a_short_one_is_not_judged(tmp_path):
    """All of the floor's edge is judged together, from its first corner to its last."""
    step = [(0, 0), (40, 0), (40, 36), (20, 36), (20, 35.75), (0, 35.75)]
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=step, colors="mgrrrg")], name="demo - wf left"))
    assert names(res) == ["waterfall"] and [t for _, _, t in asked(res)] == [f'40" · {MISSING}']      # nor is a gap asked for at the step
    assert [sd.name for sd in res["pieces"][0].sides if sd.color == "red"] == [tc.FLOOR] * 3
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=rect(0, 0, 5, 36), colors="mgrg")], name="demo - wf right"))
    assert [t for _, _, t in asked(res)] == [f'5" · {MISSING}']


@pytest.mark.parametrize("high, kind", [(4.0, "miter"), (10.0, "miter"), (10.25, "waterfall")])
def test_a_bench_with_two_aprons_and_how_far_down_an_apron_goes(tmp_path, high, kind):
    res = tc.run(synthetic.bench(str(tmp_path), high=high))
    assert names(res) == ["top", kind, kind] and "Splashes" not in rows(res)
    assert rows(res)["Mitered edges"] == f"top and 2 {kind}s{' 4' + chr(34) if high == 4.0 else ''}: both sides of all 3 joints match, 45°"


@pytest.mark.parametrize("area, blue, kind", [("kitchen", False, "waterfall"), ("kitchen", True, "waterfall"), ("kitchen", "box", "top"),
                                              ("wf left", "box", "waterfall"), ("island leg", "box", "waterfall"), ("waterfall", "box", "waterfall")])
def test_a_waterfall_alone_in_its_drawing_is_told_by_its_size_or_the_drawings_name(tmp_path, area, blue, kind):
    """As tall as a table to a bar, red at the floor, with nothing of a top drawn in it: a waterfall. With a closed blue box in it, as of a
    sink's cabinet, the drawing's name tells. Its other side is asked for all the same."""
    res = tc.run(synthetic.waterfalls(str(tmp_path), legs=("left",), top=False, behind=blue, name=f"demo - {area}"))
    assert names(res) == [kind] and ("WARNING", "R10", f'40" · {MISSING}') in asked(res)


def test_two_waterfalls_alone_are_never_joined_to_each_other(tmp_path):
    """Two of one size: both hang from the same top, wherever that is."""
    res = tc.run(synthetic.waterfalls(str(tmp_path), top=False, name="demo - kitchen"))
    assert names(res) == ["waterfall"] * 2 and asked(res, "R10") == [("WARNING", "R10", f'40" · {MISSING}')] * 2


def test_splashes_mitered_at_a_corner_stay_splashes(tmp_path):
    """Two 4" splashes that meet at 45° in the corner of the walls: a joint, and neither hangs from anything."""
    pieces = [dict(pts=rect(0, 0, 60, 25.5), colors="gggg", lines=[((1, 1.5), (59, 1.5))]),
              dict(pts=rect(0, 34, 60, 4), colors="gmgg"), dict(pts=rect(68, 34, 25, 4), colors="gggm")]
    res = tc.run(synthetic.shaped(str(tmp_path), pieces))
    assert names(res) == ["top", "splash", "splash"] and rows(res)["Splashes"] == '2 × 4"'
    assert rows(res)["Mitered edges"] == "2 splashes: both sides of the joint match, 45°" and asked(res, "R10") == []


def test_a_fireplaces_pieces_keep_their_names(tmp_path):
    """The hearth's front apron is a part of the hearth (its profile says so): R10 matches its joint and names nothing there."""
    pieces = [dict(pts=rect(0, 0, 60, 16), colors="mgrg"), dict(pts=rect(0, -12, 60, 4), colors="ggmg")]
    res = tc.run(synthetic.shaped(str(tmp_path), pieces, name="demo - fireplace hearth"))
    assert not [p for p in res["pieces"] if p.hangs] and [j["how"] for j in res["joints"]] == ["facing"] and asked(res, "R10") == []


@pytest.mark.parametrize("make, more", [(synthetic.mitered_island, {}), (synthetic.mitered_island, dict(deep=(30.0, 60.0, 11.0), longer=2.0)),
                                        (synthetic.apron_missing, {}), (synthetic.bench, {}), (synthetic.waterfalls, {})])
def test_no_text_calls_a_miter_an_apron(tmp_path, make, more):
    """Task 81 (the shop, 2026-12-24: "dont call it apron. Just Miter"): the report, every finding and row, the names of the pieces and what the AI
    gets. The facts keep their kinds: the CNC check's history of what has been cut goes by them."""
    res = tc.run(make(str(tmp_path), **more))
    tc_facts, data = tc.facts(res), tc.to_dict(res)
    hung = [p for p in res["pieces"] if p.hangs == "apron"]
    assert painted.not_our_words(data["report"]) == [] == painted.not_our_words(json.dumps({k: v for k, v in data.items() if k != "facts"}, ensure_ascii=False))
    assert [p["kind"] for p in data["pieces"]] == names(res) and names(res).count("miter") == len(hung) == sum(p["kind"] == "apron" for p in tc_facts["pieces"])
    assert not painted.not_our_words(" ".join(p["label"] for p in tc_facts["pieces"]))


def test_a_line_drawn_past_the_corner_of_a_miter_names_it_so(tmp_path):
    """R0: the templater's bottom line runs 1/16" past the side edge."""
    res = tc.run(synthetic.mitered_island(str(tmp_path)))
    strip = next(p for p in res["pieces"] if p.hangs)
    low = max((sd for sd in strip.sides if sd.color == "green"), key=lambda sd: sd.length)
    note = tc.tee_note(dict(tees=[dict(handle=low.segs[0].handle, drawn=low.length + 1 / 16, beyond=1 / 16, at=low.p1)]), res["pieces"])
    assert f"the miter is read between its edges, {tc.inch(low.length)}." in note.title


# ---------------------------------------------------------------------------- one side missing, two sides that differ
@pytest.mark.parametrize("out, size", [("back", '96"'), ("left", '42"')])
def test_an_apron_that_is_missing_is_asked_for_once(tmp_path, out, size):
    """The ends of the two aprons beside it have no other side either: one question, at the island's edge."""
    res = tc.run(synthetic.mitered_island(str(tmp_path), leave_out=(out,)))
    assert asked(res) == [("WARNING", "R10", f"{size} · {MISSING}")]
    (f,) = [f for f in res["findings"] if f.rule == "R10" and f.severity == "WARNING"]
    edge = next(sd for sd in res["pieces"][0].sides if sd.name == ("back" if out == "back" else "left end"))
    assert f.at == edge.middle and f.email["edge"] == edge.name
    assert "Mitered edges" not in rows(res)
    (info,) = [f for f in res["findings"] if f.rule == "R10" and f.severity == "INFO"]
    assert info.title == "mitered edges (drawn purple): 3 with no other side here"


def test_a_waterfall_that_is_missing_is_a_warning(tmp_path):
    res = tc.run(synthetic.waterfalls(str(tmp_path), legs=("left",)))
    assert asked(res, "R10") == [("WARNING", "R10", f'40" · {MISSING}')]


@pytest.mark.parametrize("longer, words", [(0.0, None), (1 / 16, None), (1 / 8, '96 1/8" and 96": the two sides must be the same'),
                                           (0.5, '96 1/2" and 96": the two sides must be the same')])
def test_the_two_sides_are_as_long_as_each_other(tmp_path, longer, words):
    res = tc.run(synthetic.mitered_island(str(tmp_path), longer=longer))
    assert asked(res) == ([("WARNING", "R10", words)] if words else []) and ("Mitered edges" in rows(res)) == (words is None)


def test_two_pieces_along_one_long_edge_are_its_other_side_together(tmp_path):
    """A long front apron in two parts: 60" and 36" along the island's 96"."""
    aprons = [dict(pts=rect(0, -11, 60, 3), colors="ggmg"), dict(pts=rect(60.5, -11, 36, 3), colors="ggmg")]
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=rect(0, 0, 96, 42), colors="mggg", lines=[((0, 1), (96, 1))])] + aprons))
    assert names(res) == ["top", "miter", "miter"] and asked(res, "R10") == []
    assert rows(res)["Mitered edges"] == 'island and 2 miters 3": both sides of both joints match, 45°'
    aprons[1]["pts"] = rect(60.5, -11, 34, 3)
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=rect(0, 0, 96, 42), colors="mggg", lines=[((0, 1), (96, 1))])] + aprons))
    assert asked(res, "R10") == [("WARNING", "R10", '96" and 94" (2 pieces): the two sides must be the same')]


# ---------------------------------------------------------------------------- the other drawings of the same email
def test_the_other_side_can_be_in_another_drawing_of_the_same_email(tmp_path):
    """"look in the other drawings of the same email first": an island and its two waterfalls in three files."""
    top = synthetic.waterfalls(folder(tmp_path, "a"), legs=(), name="demo - kitchen")
    legs = [synthetic.waterfalls(folder(tmp_path, side), legs=(side,), top=False, name=f"demo - wf {side}") for side in ("left", "right")]
    email = [top, *legs]
    assert len(asked(tc.run(top), "R10")) == 2 and all(len(asked(tc.run(leg), "R10")) == 1 for leg in legs)      # each alone
    got = {os.path.basename(p): tc.run(p, beside=[q for q in email if q != p]) for p in email}
    assert [asked(res, "R10") for res in got.values()] == [[], [], []]
    a, b, c = [rows(res)["Mitered edges"] for res in got.values()]
    assert a == 'island, and 2 waterfalls in "wf left" and "wf right": both sides of both joints match, 45°'
    assert b == c == '1 waterfall, and the island in "kitchen": both sides of the joint match, 45°'
    # one of them missing in the email: the island asks for it, the other leg does not
    assert len(asked(tc.run(top, beside=legs[:1]), "R10")) == 1 and asked(tc.run(legs[0], beside=[top]), "R10") == []


def test_the_same_pairs_whichever_drawing_asks(tmp_path):
    """Three islands' ends of 40", 40 1/8" and 40 1/4", and two legs of 40" and 40 1/8", all in drawings of their own: the nearest in length
    first, and the same answer from each side."""
    from itertools import count
    n = count()

    def one(deep, leg):
        pts, colors = (rect(0, 0, 36, deep), "gmgr") if leg else (rect(0, 0, 90, deep), "ggrm")
        return synthetic.shaped(folder(tmp_path, str(next(n))), [dict(pts=pts, colors=colors, lines=[] if leg else [((0, 1.5), (90, 1.5))])],
                                name=f"demo - {'leg' if leg else 'kitchen'} {deep}")
    email = [one(40.0, False), one(40.125, False), one(40.25, False), one(40.0, True), one(40.125, True)]
    alone = [any(MISSING in words for *_, words in asked(tc.run(p, beside=[q for q in order if q != p]), "R10")) for order in ([*email], email[::-1])
             for p in email]
    assert alone == [False, False, True, False, False] * 2


def test_a_drawing_beside_it_that_cannot_be_read_changes_nothing(tmp_path):
    top = synthetic.waterfalls(str(tmp_path), legs=("left",))
    broken = tmp_path / "demo - bath_Exploded View.dxf"
    broken.write_text("no drawing at all")
    assert asked(tc.run(top, beside=[str(broken), str(tmp_path / "not there.dxf")])) == asked(tc.run(top))


def test_the_command_takes_the_drawings_beside_it(tmp_path):
    import json
    import subprocess
    top = synthetic.waterfalls(folder(tmp_path, "a"), legs=("right",), name="demo - kitchen")
    leg = synthetic.waterfalls(folder(tmp_path, "b"), legs=("left",), top=False, name="demo - wf left")
    out = [json.loads(subprocess.run([sys.executable, "-I", tc.__file__, top, *more, "--json"], capture_output=True, text=True, encoding="utf-8").stdout)
           for more in ([], ["--beside", leg, "--beside", top])]
    said = [[f["rule"] for f in (o[0] if isinstance(o, list) else o)["findings"] if f["severity"] == "WARNING"] for o in out]
    assert said == [["R10"], []]


# ---------------------------------------------------------------------------- the center of a sink
@pytest.mark.parametrize("off, words", [(0.0, None), (0.25, None), (-0.25, None), (0.3125, '5/16" right'), (-0.3125, '5/16" left'), (-1.25, '1 1/4" left'),
                                        (6.0, '6" right')])
@pytest.mark.parametrize("how", [dict(), dict(cut=15.0, line=False), dict(cut=15.0), dict(cut=15.0, line=0.0), dict(turned=True)],
                         ids=["line", "cut-out", "both", "cut-out, line in the middle", "turned"])
def test_a_sink_off_the_middle_of_its_cabinet_is_a_warning(tmp_path, off, words, how):
    """The cut-out's center, else that of the black line through the box, against the middle between the two side panels: to 1/4" nothing. Left and
    right as seen from the front, however the drawing lies. Never a CRITICAL."""
    res = tc.run(synthetic.sink_center(str(tmp_path), off=off, **how))
    said = [w for _, _, w in asked(res, "R3") if w.startswith("center")]
    assert said == ([f"center {words} of the middle of the sink cabinet: is that right?"] if words else [])
    (c,) = res["centers"]
    assert c["off"] == pytest.approx(off) and c["cut"] == ("cut" in how) and c["asked"] == bool(words)
    if words:
        (f,) = [f for f in res["findings"] if f.title.startswith("sink center")]
        assert f.severity == "WARNING" and f.at == pytest.approx(c["at"]) and f.email["row"] == "Sink"


def test_no_line_and_no_cut_out_is_no_center(tmp_path):
    res = tc.run(synthetic.sink_center(str(tmp_path), off=2.0, line=False))
    assert res["centers"] == [] and not [w for _, _, w in asked(res) if "center" in w]


def test_the_middle_of_the_whole_cabinet_is_said_with_it(tmp_path):
    """The line stands in the middle of the vanity's cabinet, whose sink part is not in its middle."""
    note = "center **1 1/4\"** right of the middle of the sink cabinet (it is the middle of the whole cabinet): is that right?"
    for near, whole in ((0.0, True), (0.125, True), (0.1875, False)):
        res = tc.run(synthetic.sink_center(str(tmp_path), off=1.25, box=(13.75, 30.0), cabinet=(1.0, 59.0 + 2 * near)))
        (f,) = [f for f in res["findings"] if f.title.startswith("sink center")]
        assert (f.email["note"] == note) == whole and ("the whole cabinet" in " ".join(f.lines)) == whole


def test_two_sinks_in_one_cabinet_are_not_judged(tmp_path):
    """The middle of a cabinet for two sinks is the center of neither: two cut-outs, or two lines."""
    top = dict(pts=rect(0, 0, 90, 22), colors="grrr", boxes=[(22, 2.5, 46, 18)], lines=[((1, 1.5), (89, 1.5))])
    two = tc.run(synthetic.shaped(str(tmp_path), [dict(top, sinks=[(25, 5, 15, 12, 0.5), (50, 5, 15, 12, 0.5)])], name="demo - vanity"))
    lines = tc.run(synthetic.shaped(str(tmp_path), [dict(top, lines=top["lines"] + [((x, 1.5), (x, 19)) for x in (34, 56)])], name="demo - vanity"))
    assert two["centers"] == lines["centers"] == []
    assert [len(p.cabinet_lines) for p in lines["pieces"]] == [1]                                 # they are no cabinet lines of the top either


def test_the_line_through_the_sinks_cabinet_is_no_cabinet_line(tmp_path):
    """One was read as a seating overhang. The front overhang is what it is without the line."""
    with_line, without = (tc.run(synthetic.sink_center(str(tmp_path), off=-1.25, line=line)) for line in (True, False))
    assert [len(res["pieces"][0].cabinet_lines) for res in (with_line, without)] == [1, 1] and len(with_line["pieces"][0].centerlines) == 1
    assert rows(with_line)["Front overhang"] == rows(without)["Front overhang"] == '1 1/2"' and "Seating" not in rows(with_line)


def test_the_center_is_not_asked_twice(tmp_path):
    """In a vanity: past a panel's line the check says already how far to move the cut-out to the middle; where the sink only barely fits it is asked."""
    past = tc.run(synthetic.sink_fit(str(tmp_path), box=34, cut=26, lip=1, shift=3.5, name="demo - vanity past"))
    assert [w for _, _, w in asked(past, "R3") if "center" in w or "centre" in w] == [] and past["centers"][0]["moved"]
    tight = tc.run(synthetic.sink_fit(str(tmp_path), box=30, cut=27.25, lip=1, shift=0.3125, name="demo - vanity tight"))
    assert not tight["centers"][0]["moved"] and [w for _, _, w in asked(tight, "R3") if w.startswith('center 5/16" right')]


@pytest.mark.parametrize("shift, words", [(3.5, '3 1/2" right'), (-0.3125, '5/16" left'), (0.25, None)])
def test_the_center_is_said_beside_the_alarm_on_the_panels(tmp_path, shift, words):
    """The shop, 2026-12-26, of a kitchen's sink too close to a panel: "more info about off center wont hurt"."""
    res = tc.run(synthetic.sink_fit(str(tmp_path), box=30 if abs(shift) < 1 else 34, cut=26, lip=1, shift=shift))
    alarm, center = ([(s, w) for s, _, w in asked(res, "R3") if w.startswith(start)] for start in ("cut-out", "center"))
    assert [s for s, _ in alarm] == ["CRITICAL"] and not res["centers"][0]["moved"]
    assert center == ([("WARNING", f"center {words} of the middle of the sink cabinet: is that right?")] if words else [])


# ---------------------------------------------------------------------------- on the pictures
def test_the_photo_shows_how_far_the_sink_is_off_the_middle(tmp_path):
    """"On the big photo: [his] line in orange, the cabinet's middle dashed beside it, "1 1/4" off center", and the number at [his] line". It is a
    WARNING: no zoomed photo. Both thin, the cabinet's gray (the shop, 2026-12-26: "I can see 2 lines on the middle of the sink, and it is not
    possible to see anything as the right grey line is so thick")."""
    for k, how in enumerate((dict(off=-1.25), dict(off=1.0, cut=17.0, line=False), dict(off=-1.25, turned=True))):
        res = tc.run(synthetic.sink_center(str(tmp_path), **how))
        out, (pic, *more) = painted.email(res, tmp_path / str(k))
        assert len(out) == 1 and not more and painted.problems(res, pic) == []
        (c,), (pill,) = res["centers"], [it for it in pic.tagged("inside") if it.tag[1] == "center"]
        assert painted.said(pill) == f"{tc.inch(abs(how['off']))} off center" and pill.pill
        (ln,), (mid,) = ([x for x in pic.lines if (x.get_gid() or "").endswith(key)] for key in ("center0", "middle0"))
        assert (ln.get_color(), mid.get_color()) == (marks.SEV["WARNING"], marks.GREY)
        assert max(ln.get_linewidth(), mid.get_linewidth()) <= 0.6 * max(x.get_linewidth() for x in pic.lines if not x.get_gid())      # the stone's edges
        assert ln.get_linestyle() in ("-", "solid") and mid.get_linestyle() not in ("-", "solid")
        pin = next(it for f, it in ((f, pic.pins[label]) for label, f in painted_labels(res, pic)) if f.title.startswith("sink center"))
        a, b = c["pts"]
        spot = pin.spot()
        t = ((spot.x - a[0]) * (b[0] - a[0]) + (spot.y - a[1]) * (b[1] - a[1])) / math.dist(a, b) ** 2
        near = a[0] + (b[0] - a[0]) * min(1, max(0, t)), a[1] + (b[1] - a[1]) * min(1, max(0, t))
        assert math.dist((spot.x, spot.y), near) < pin.radius + 1e-6                              # the number stands on the line or touches it


def test_two_full_sinks_keep_their_other_numbers(tmp_path):
    """Two small sinks off the middle, full of marks: on the photo each one's distance to the front edge stands where it always does, the "off center"
    beside it; the full-size sheet has every number, the reveal and the lip with a thin line from the sink's own edge."""
    res = tc.run(synthetic.two_sinks_off_center(str(tmp_path)), "Customer's sink, lip 1 inch.")
    assert [c["off"] for c in res["centers"]] == pytest.approx([5 / 8, -3 / 4])
    _, (pic, *more) = painted.email(res, tmp_path / "e")
    assert not more and painted.problems(res, pic) == []
    said = [painted.said(it) for it in pic.tagged("inside")]
    assert said.count('4"') == 2 and {'5/8" off center', '3/4" off center'} <= set(said)
    sheet = painted.sheet(res, tmp_path)
    assert not sheet.left and painted.problems(res, sheet) == []
    assert [painted.said(it) for it in sheet.tagged("inside")].count('1/8" reveal · 1" lip') == 2


def painted_labels(res, pic):
    """(the label of each pin on a picture, its finding)."""
    found = dict(pic.drawings[0][1].plan.marked)
    return [(label, found[it.tag[1]]) for label, it in pic.pins.items()]


def test_what_hangs_from_a_top_has_its_name_and_the_joints_their_angle(tmp_path):
    """"2 15/16" miter" or "waterfall", never "splash"; "45°" where there is room, and purple in the key."""
    for make, words in ((synthetic.mitered_island, ['2 15/16" miter'] * 4 + ["island"]), (synthetic.waterfalls, ["island", "waterfall", "waterfall"]),
                        (synthetic.bench, ['4" miter'] * 2)):
        res = tc.run(make(str(tmp_path)))
        sheet, (_, (photo,)) = painted.sheet(res, tmp_path), painted.email(res, tmp_path / make.__name__)
        for pic in (sheet, photo):
            assert painted.problems(res, pic) == [], make.__name__
            texts = sorted(t for t in map(painted.said, pic.items) if "miter" in t or t in ("island", "waterfall") or "splash" in t)
            assert texts == sorted(words), (make.__name__, pic.name)
        assert "mitered edge" in sheet.key and ("45°" in map(painted.said, sheet.items) or make is synthetic.waterfalls)      # too small there


def test_every_mix_of_what_is_drawn_gives_a_report(tmp_path):
    """No drawing of a mitered island makes the check fail, whichever aprons are missing, and every purple edge is in one joint."""
    sides = ("front", "right", "back", "left")
    for k, out in enumerate(c for n in range(5) for c in itertools.combinations(sides, n)):
        res = tc.run(synthetic.mitered_island(folder(tmp_path, str(k)), leave_out=out))
        purple = [sd for p in res["pieces"] for sd in p.sides if sd.color == "magenta"]
        in_joints = [e.side for j in res["joints"] for e in (j["a"], j["b"]) if e is not None]
        assert len(in_joints) == len(purple) and all(any(sd is x for x in in_joints) for sd in purple), out
        assert len(asked(res, "R10")) == len(asked(res)) == len(out), out                      # one question for each that is missing
