"""A customer's undermount sink too close to a side panel of its cabinet, in a kitchen (R3f, Task 85; the shop, 2026-12-26: "it should be a critical
alarm"): what each side needs, what the templater's words and Moraware's form change of it, the question beside it, and what stays as it was.
Made-up drawings and made-up words only (tests/synthetic.py)."""
import os
import sys

import ezdxf
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import markup  # noqa: E402
import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402

KITCHEN = "demo - kitchen sink"
LIP_ASKED = "Please advise the sink lip: customer's sink"
LIP_AND_BASE = "Please advise the sink lip: customer's sink. Will it sit on its base?"
BASE_ASKED = "Please advise: will the sink sit on its base?"


@pytest.fixture(autouse=True)
def _names(monkeypatch):
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def drawn(tmp_path, left, right, cut=24.0, name=KITCHEN, typed=None, **kw):
    """A run whose sink cut-out stands `left` and `right` from the side panels of its cabinet; typed: a note on the drawing, beside the piece."""
    kw.setdefault("lip", None)
    path = synthetic.sink_fit(str(tmp_path), box=left + cut + right, cut=cut, shift=(left - right) / 2, name=name, **kw)
    if typed:
        d = ezdxf.readfile(path)
        d.modelspace().add_text(typed, dxfattribs=dict(layer="External", color=7, height=1.0, insert=(20.0, -4.0)))
        d.saveas(path)
    return path


def sink(tmp_path, left, right, email=None, crm=None, **kw):
    return tc.run(drawn(tmp_path, left, right, **kw), email, None, crm)


def said(res):
    """What the check says on the room and the lip of a sink: [(level, title, the row's words, what it asks)]; the faucet and the center left out."""
    return [(f.severity, f.title, f.email.get("note"), f.email.get("asks")) for f in res["findings"]
            if f.rule == "R3" and f.severity in ("CRITICAL", "WARNING", "CHECK") and "(R3w)" not in f.title and f.email.get("asks") != "center"]


def alarms(res):
    return [title for level, title, _, _ in said(res) if level == "CRITICAL"]


def asked(res):
    return [note for level, _, note, _ in said(res) if level == "CHECK"]


# ---------------------------------------------------------------------------- what each side needs
@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize("email, need", [
    (None, 2.125), ("Sink lip 1 inch", 2.125), ("Sink lip 3/4 inch", 1.875), ("Sink lip 1 1/2 inch", 2.625), ("Sink lip 3/4 in, on anchors", 1.875),
    ("The sink will sit on its base", 1.125), ("Sink lip 3/4 in, on its base", 0.875), ("Sink lip 1 1/2 in, on its base", 1.625)])
def test_what_each_side_needs(tmp_path, email, need, side):
    """The shop, 2026-12-26: "if the distance between the panel and start sink cut out is less than 2 1/8" then it may not enough space for installers to
    install anchors"; "If the sink is still undermount but sitting on the base then 1 1/8" disrtance is good". The reveal, the lip as it is written, and
    1" for the anchors. At the number it is enough, 1/16" under it is an alarm, on either side."""
    for near, loud in ((need, False), (need - 1 / 16, True)):
        res = sink(tmp_path, *((near, 4.0) if side == "left" else (4.0, near)), email)
        assert alarms(res) == ([f"sink cut-out {tc.inch(near)} from the {side} panel of its cabinet: {tc.inch(need)} is needed"] if loud else [])
        room = res["survey"][0]["fit"]["room"]
        assert (room["ok"], room["near"], room["need"]) == (not loud, side, pytest.approx(need)) and tc.report(res)


@pytest.mark.parametrize("right, words", [(2.1, None), (2.09, '2 1/16"'), (2.1875, None)])
def test_the_number_as_it_is_shown_decides(tmp_path, right, words):
    """2.1" is written 2 1/8" and is enough; 2.09" is written 2 1/16"."""
    assert alarms(sink(tmp_path, 4.0, right)) == ([f'sink cut-out {words} from the right panel of its cabinet: 2 1/8" is needed'] if words else [])


@pytest.mark.parametrize("kw, need", [(dict(sink_line=0.25), 2.25), (dict(lip=1.0), 2.0), (dict(lip=1.125), 2.125)])
def test_the_reveal_and_the_outline_as_they_are_drawn(tmp_path, kw, need):
    """A reveal of 1/4" on the drawing counts as 1/4". An outline drawn round the cut-out is the sink's rim itself, so its lip is not asked."""
    outline = "lip" in kw
    assert alarms(sink(tmp_path, 4.0, need, **kw)) == [] and asked(sink(tmp_path, 4.0, need, **kw)) == ([] if outline else [LIP_ASKED])
    res = sink(tmp_path, 4.0, need - 1 / 16, **kw)
    assert alarms(res) == [f"sink cut-out {tc.inch(need - 1 / 16)} from the right panel of its cabinet: {tc.inch(need)} is needed"]
    assert asked(res) == [BASE_ASKED if outline else LIP_AND_BASE]


# ---------------------------------------------------------------------------- what the email says
def test_the_words_of_the_alarm(tmp_path):
    """Both distances, what is needed, what is enough on its base, and what the middle would give: only where that is enough for more. As seen from the
    front. It takes the place of the two findings such a sink had until 0.51: its size asked, and a warning on its free room."""
    res = sink(tmp_path, 1.5625, 0.875)
    assert said(res) == [
        ("CHECK", "Please advise the sink lip: customer's sink, cut-out drawn on site", LIP_AND_BASE, "lip"),
        ("CRITICAL", 'sink cut-out 7/8" from the right panel of its cabinet: 2 1/8" is needed',
         'cut-out **7/8"** from the right panel, 1 9/16" from the left. Needs **2 1/8"**: 1/8" reveal + 1" lip (both assumed) + 1" for the anchors; '
         'on its base 1 1/8". Centered it has 1 1/4" on each side', None)]
    (f,) = [f for f in res["findings"] if f.severity == "CRITICAL"]
    assert f.at == res["survey"][0]["fit"]["room"]["at"] and 20 + 26.4375 - 0.875 <= f.at[0] <= 20 + 26.4375      # between the cut-out and that panel
    text = " ".join(f.lines)
    assert "too close even for a sink that sits on its base" in text and "1 1/4\" (1.219): enough when it sits on its base" in text


@pytest.mark.parametrize("left, right, email, ends", [
    (4.0, 1.0, None, '. Centered it has 2 1/2" on each side'),                                                      # enough for anchors
    (1.5, 1.25, None, '; on its base 1 1/8"'),                                                                    # 1 3/8" is no more than on its base now
    (1.5, 1.5, None, '; on its base 1 1/8"'),                                                                     # in the middle already
    (1.625, 1.0, "Sink lip 1 in, on anchors", "for the anchors"),                                               # 1 5/16" is not enough for anchors
    (2.0, 0.75, "The sink sits on its base", '. Centered it has 1 3/8" on each side')])
def test_the_middle_is_named_only_where_it_helps(tmp_path, left, right, email, ends):
    (note,) = [note for level, _, note, _ in said(sink(tmp_path, left, right, email)) if level == "CRITICAL"]
    assert note.endswith(ends)


@pytest.mark.parametrize("email, kw, needs", [
    (None, {}, '**2 1/8"**: 1/8" reveal + 1" lip (both assumed) + 1" for the anchors; on its base 1 1/8"'),
    ("Sink lip 3/4 inch", {}, '**1 7/8"**: 1/8" reveal (assumed) + 3/4" lip + 1" for the anchors; on its base 7/8"'),
    (None, dict(sink_line=0.25), '**2 1/4"**: 1/4" reveal + 1" lip (assumed) + 1" for the anchors; on its base 1 1/4"'),
    ("Sink lip 3/4 inch", dict(sink_line=0.25), '**2"**: 1/4" reveal + 3/4" lip + 1" for the anchors; on its base 1"'),
    (None, dict(lip=1.0), '**2"**: 1" to the sink\'s outline + 1" for the anchors; on its base 1"'),
    ("Sink lip 1 in, on anchors", {}, '**2 1/8"**: 1/8" reveal (assumed) + 1" lip + 1" for the anchors'),               # how it is held is known: no other number
    ("The sink sits on its base", {}, '**1 1/8"** on its base: 1/8" reveal + 1" lip (both assumed)'),
    ("1 1/8, yes", {}, '**1 1/4"** on its base: 1/8" reveal (assumed) + 1 1/8" lip'),
    ("1 1/8, no", {}, '**2 1/4"**: 1/8" reveal (assumed) + 1 1/8" lip + 1" for the anchors')])
def test_the_row_says_the_reveal_and_the_lip_it_counted(tmp_path, email, kw, needs):
    """The shop, 2026-12-26, on a sink 3/4" from its panel: "Agent thinks that sink lip starts right from the green line on the side. [...] countertop overhangs
    1/8 from where the sink lip start. [...] state that he assuemd the reveal is 1/8 and based on that he made all the calculations". What nobody drew or wrote is
    said to be assumed; the outline drawn round a cut-out is the sink's rim itself."""
    (note,) = [note for level, _, note, _ in said(sink(tmp_path, 6.1875, 0.8125, email, **kw)) if level == "CRITICAL"]
    assert note == f'cut-out **13/16"** from the right panel, 6 3/16" from the left. Needs {needs}. Centered it has 3 1/2" on each side'


@pytest.mark.parametrize("left, right, email", [(6.1875, 0.8125, None), (1.5625, 0.875, None), (6.1875, 0.8125, "Sink lip 3/4 inch"), (3.0, 1.875, "1 1/8, no")])
def test_the_zoomed_photos_heading_has_all_the_words(tmp_path, left, right, email):
    """The row has grown by the reveal and the lip: up close it has four lines where it needs them, and none of its words is cut off."""
    res = sink(tmp_path, left, right, email)
    (i,) = [i for i, f in markup.numbered(res) if f.severity == "CRITICAL"]
    _, (_, close) = painted.email(res, tmp_path / "e", focus={i})
    lines = [x for x, *_ in close.head[2:]]
    said_ = markup.focus_words(res, {i})[i].partition(": ")[2]
    assert " ".join(lines).replace("\u00a0", " ") == said_[:1].upper() + said_[1:] and 3 <= len(lines) <= markup.FOCUS_LINES == 4
    assert painted.problems(res, close) == [] and [t for t in close.texts if "reveal + " in t]


@pytest.mark.parametrize("cut_off, ends", [(0, 'Centered it has 8" on each side'), (10, '; on its base 1 1/8"')])
def test_no_middle_in_a_corner_cabinet(tmp_path, cut_off, ends):
    """A corner cabinet, cut off at an angle, has no plain middle to move a sink to; its panels are judged all the same."""
    box = [(18, 2.25), (54 - cut_off, 2.25), (54, 2.25 + cut_off), (54, 24), (18, 24)] if cut_off else [(18, 2.25), (54, 2.25), (54, 24), (18, 24)]
    res = tc.run(synthetic.shaped(str(tmp_path), [dict(pts=[(0, 0), (72, 0), (72, 25.5), (0, 25.5)], colors="grrr", lines=[((0, 1.5), (72, 1.5))], blue=[box],
                                                       sinks=[(19, 6, 20, 14, 0.5)])], name=KITCHEN))
    (note,) = [note for level, _, note, _ in said(res) if level == "CRITICAL"]
    assert note.startswith('cut-out **1"** from the left panel, 15" from the right.') and note.endswith(ends)


def test_a_cut_out_past_the_panel(tmp_path):
    """The sink's place is wrong, not the sink: "past" in the row, in the title and in the report."""
    res = sink(tmp_path, 6.0, -0.5)
    assert alarms(res) == ['sink cut-out 1/2" past the right panel of its cabinet: 2 1/8" is needed']
    (f,) = [f for f in res["findings"] if f.severity == "CRITICAL"]
    assert f.email["note"].startswith('cut-out **1/2"** past the right panel, 6" from the left. Needs **2 1/8"**')
    assert '6" (6.000) from the left panel and 1/2" (0.500) past the right panel' in f.lines[0]
    assert tc.panel_gap(-0.02) == ('0"', "from") and tc.panel_gap(-0.0625) == ('1/16"', "past")


@pytest.mark.parametrize("email, right, question", [
    (None, 2.0625, LIP_AND_BASE), (None, 2.125, LIP_ASKED),                                       # the base is asked beside the alarm only
    ("Sink lip 1 inch", 2.0625, BASE_ASKED), ("Sink lip 1 inch", 2.125, None),
    ("The sink is on anchors", 2.0625, LIP_ASKED), ("The sink sits on its base", 1.0625, LIP_ASKED),             # that is known
    ("The sink sits on its base", 1.125, LIP_ASKED), ("Sink lip 1 inch, on anchors", 2.0625, None), ("Sink lip 1 inch, on its base", 1.125, None)])
def test_what_is_asked(tmp_path, email, right, question):
    """The shop, 2026-12-26: "raise a couple of questions like what is the sink lip. if the sink is gonna be sitting on its base?" One line for both. The
    words "please advise the sink lip" stay letter for letter: the mail workflow looks for them, to read a bare size in the answer as the lip."""
    res = sink(tmp_path, 4.0, right, email)
    assert asked(res) == ([question] if question else [])
    if question != BASE_ASKED:
        assert all("please advise the sink lip" in q.lower() for q in asked(res))
    assert bool(alarms(res)) == (right in (2.0625, 1.0625))


# ---------------------------------------------------------------------------- how the sink is held: the templater's own words
BASE = """The sink will sit on its base
Sink sits on a plywood shelf base
It's sitting on its own base
1 in, on its base
1", on its base
1 1/4 in. On its base
Sink lip 1 in, sits on its base
7/8 lip on base
Yes it will sit on its base
on base
Kitchen sink on base
Both sinks sit on their bases
Sink sits on the bottom of the cabinet
The sink is supported from below
They will build a base for the sink
No anchors needed
Sink does not need anchors
sink doesn’t need anchors
Sink won't be anchored, it sits on the base
Sink will sit on its base, call me if any questions
On its base in the kitchen
Kitchen: 1", base
Kitchen on its base, island on anchors
Island: 3/4 in, on anchors. Kitchen: 1 in, on its base
Kitchen sink: / 1 in / on its base
Sinks on anchors. Kitchen sink on its base
Both sinks on base. Bar on anchors
Sink on anchors / / Changed: the sink will sit on its base""".splitlines()
ANCHORS = """It will not sit on its base
It won’t sit on its base
Not on its base
No, on anchors
1 in, not on its base
Sink will be anchored
Sink is hanging, not on base
No base for the sink
sink doesnt have base
Undermount, on anchors
Needs anchors
Kitchen on anchors, island on its base
Sinks sit on base but kitchen on anchors
All sinks on base, kitchen on anchors
The sink sits on its base / / Sorry, no base, it will be on anchors""".splitlines()
FARM = """Farmhouse sink
farm sink
Kitchen is a farmhouse sink
It's a farmhouse sink, sits on its base
Farmhouse sink reveal 1/4""".splitlines()
NOTHING = """Yes
Yes, it will
Sink could sit on its base
The sink might sit on a base
the sink can sit on its base
Sink should sit on its base
if the sink sits on its base it fits
Sink sits on its base if there is no room
Will it sit on its base?
Sink sits on its base, right?
> it will sit on its base
> Will the sink sit on its base?
Maybe on its base
I think it sits on its base
On its base or on anchors
One sink on base, one on anchors
Not sure if it sits on its base
I will ask if the sink sits on its base
Not enough room for anchors
Sink base cabinet is 36
Sink is centered on its base
Countertop sits on the base cabinets
The top sits on its base
Granite sits on plywood
Sink cabinet sits on its base
Splash is anchored
Dishwasher is anchored to the cabinet
Bring 12 anchors
Range hood hangs over the splash
no on base
Vanity sink sits on its base
Island: 1 in, on its base
Island sink: / 1 in, on its base
Based on the drawing it is fine
Sink on site
Cabinet base needs to be cut
Hearth sits on base
Not a farmhouse sink
is it a farmhouse sink?
Vanity has a farmhouse sink
Farmhouse style house
The address is 12 Farmhouse Rd""".splitlines()


@pytest.mark.parametrize("how, lines", [("base", BASE), ("anchors", ANCHORS), ("farmhouse", FARM), (None, NOTHING)])
def test_how_the_sink_is_held_in_the_templaters_words(how, lines):
    """The email's words, room by room, for the perimeter sink of a kitchen that has an island too. A "could", an "if", a question or a quoted line is no
    answer, nor is what another thing stands on; a bare "Yes" is not enough for the checker to know which question it answers. " / " is a new line."""
    job = dict(type="kitchen", area="Kitchen")
    got = {line: tc.held_by(line.replace(" / ", "\n"), [], job, island=False)[0] for line in lines}
    assert {line: g for line, g in got.items() if g != how} == {}


@pytest.mark.parametrize("words, perimeter, island", [
    ("Kitchen sink is on its base, island sink on anchors", "base", "anchors"), ("Kitchen on anchors, island on its base", "anchors", "base"),
    ("Island sink on anchors\nKitchen sink on its base", "base", "anchors"), ("Kitchen sink on its base\nIsland sink on anchors", "base", "anchors"),
    ("Island on its base\nKitchen on anchors", "anchors", "base"), ("Kitchen sinks on anchors. Perimeter sink on its base", "base", "anchors"),
    ("Kitchen sink on its base", "base", "base"), ("Island sink on its base", None, "base"), ("Perimeter sink on its base", "base", None),
    ("Kitchen and island sinks on base", "base", "base"), ("Sinks on anchors\nIsland sink on its base", "anchors", "base"),
    ("Kitchen sink on its base\nKitchen island sink on anchors", "base", "anchors"), ("Perimeter sink on its base. Kitchen sinks on anchors", "base", "anchors")])
def test_the_island_and_the_run_each_have_their_own_words(tmp_path, words, perimeter, island):
    """A kitchen includes its island, but words that name the island count first there, whatever comes last; the lip goes the same way. Read wrong, the
    kitchen's "on its base" would quiet the alarm of an island sink on anchors."""
    job = dict(type="kitchen", area="Kitchen")
    assert [tc.held_by(words, [], job, island=i)[0] for i in (False, True)] == [perimeter, island]
    lips = tc.lip_statements("Island sink lip 3/4 in\nKitchen sink lip 1 in")
    assert [tc.written_lip(lips, [], job, island=i)["sizes"] for i in (False, True)] == [[1.0], [0.75]]


@pytest.mark.parametrize("words, others, loud, lip", [
    ("Island sink on its base", [], False, []), ("Island sink on its base", ["demo - bar"], False, []),              # the only sink there is: it may be meant
    ("Island sink on its base", ["demo - island"], True, []), ("Island sink on its base", ["demo - perimeter"], False, []),
    ("Island sink lip 3/4 in", [], True, [0.75]), ("Island sink lip 3/4 in", ["demo - island"], True, []),
    ("Kitchen sink on its base, island sink on anchors", [], False, []), ("Kitchen sink on anchors, island sink on its base", [], True, []),
    ("Island: 3/4 in, on its base. Kitchen: 1 in, on anchors", ["demo - island"], True, [1.0]),
    ("Kitchen perimeter sink on its base. Kitchen island sink on anchors", [], False, [])])
def test_a_run_alone_in_its_drawing(tmp_path, words, others, loud, lip):
    """A drawing with one kind of top does not say whether it is the island: the email's other drawings do, by their names, or the templater's words, when
    they name both. This one stands at a wall."""
    res = tc.run(drawn(tmp_path, 4.0, 1.375), words, None, None, [str(tmp_path / f"{n}_Exploded View.dxf") for n in others])
    assert bool(alarms(res)) == loud and res["survey"][0]["written"]["sizes"] == lip


def test_one_word_changes_the_alarm(tmp_path):
    """The words reach the check: the same drawing, 1 3/8" from the panel, as it is held."""
    for email, loud, question in (("The sink will sit on its base", False, LIP_ASKED), ("The sink could sit on its base", True, LIP_AND_BASE),
                                  ("If the sink sits on its base it fits", True, LIP_AND_BASE), ("Will the sink sit on its base?", True, LIP_AND_BASE),
                                  ("> The sink will sit on its base", True, LIP_AND_BASE), ("The sink will not sit on its base", True, LIP_ASKED),
                                  ("1 in, on its base", False, None), ("Farmhouse sink", False, LIP_ASKED)):
        res = sink(tmp_path, 4.0, 1.375, email)
        assert (bool(alarms(res)), asked(res)) == (loud, [question] if question else []), email


def test_a_note_on_the_drawing(tmp_path):
    """Typed on the drawing it counts as in the email, where it speaks of the sink; "on base" beside a cabinet is no word on one."""
    assert alarms(sink(tmp_path, 4.0, 1.375, typed="Sink on its base")) == [] and alarms(sink(tmp_path, 4.0, 1.375, typed="SINK 1 IN LIP, ON BASE")) == []
    assert len(alarms(sink(tmp_path, 4.0, 1.375, typed="on base"))) == len(alarms(sink(tmp_path, 4.0, 1.375, typed="Sink on anchors"))) == 1
    assert alarms(sink(tmp_path, 4.0, 0.5, typed="farmhouse sink")) == []


def test_two_rooms_and_one_is_named(tmp_path):
    """Words that name a room speak of that room, and count before words for all sinks."""
    for email, loud in (("Kitchen sink sits on its base", False), ("Bar sink sits on its base", True), ("Vanity sinks on base, kitchen sink on anchors", True),
                        ("All sinks on base", False), ("Sinks on anchors. Kitchen sink on its base", False), ("Vanity 1 in. Kitchen on base", False)):
        assert bool(alarms(sink(tmp_path, 4.0, 1.375, email))) == loud, email
    assert tc.held_by("Bar: on its base", [], dict(type="bar", area="Bar"))[0] == "base"


def test_what_a_known_sink_says_in_its_row(tmp_path):
    """A sink that has the room it needs keeps its check mark, and its row says that it stands on its base."""
    res = sink(tmp_path, 1.5, 1.5, "Sink lip 1 in, on its base")
    assert said(res) == [] and [c["value"] for c in tc.checklist(res) if c["row"] == "Sink"] == ['1" lip (from your email) · on its base · fits']
    assert "so no anchors" in tc.report(res)


def test_the_json_carries_what_each_side_has_and_needs(tmp_path):
    """docs/ARCHITECTURE.md, "fit": as it was measured, and whose words say how the sink is held; null where the rule is not for the sink."""
    def rooms(*args, **kw):
        return [cab["fit"]["room"] for cab in tc.to_dict(sink(tmp_path, *args, **kw))["sink_cabinets"]]
    assert rooms(1.5625, 0.875) == [dict(left=1.562, right=0.875, need=2.125, base=1.125, rim=1.125, how=None, words=None, ok=False, middle=1.219)]
    assert rooms(1.5, 1.5, "Sink lip 1 in, on its base") == [dict(left=1.5, right=1.5, need=1.125, base=1.125, rim=1.125, how="base", ok=True, middle=None,
                                                                  words='"Sink lip 1 in, on its base"')]
    assert rooms(4.0, 0.5, "Farmhouse sink") == rooms(4.0, 0.5, name="demo - bath 1") == [None]


# ---------------------------------------------------------------------------- a farmhouse sink
@pytest.mark.parametrize("email, crm, loud", [
    ("It is a farmhouse sink", None, False), ("Not a farmhouse sink", None, True), ("Is it a farmhouse sink?", None, True),
    (None, dict(sink="Farmhouse", sink_room="Kitchen"), False), (None, dict(sink="Customer's, Farmhouse", sink_room=None), False),
    (None, dict(sink="Farmhouse", sink_room="Kitchen", unsure="it has no template date"), True),             # not sure that it is this job
    (None, dict(sink="Farmhouse", sink_room="Vanity"), True), ("Not a farmhouse sink", dict(sink="Farmhouse", sink_room="Kitchen"), True),
    (None, dict(sink="Undermount", sink_room="Kitchen"), True), (None, dict(sink=None, sink_room=None), True)])
def test_never_for_a_farmhouse_sink(tmp_path, email, crm, loud):
    """The shop, 2026-12-26: "this rule is not applicable to farmhouse sink as farmhouse is sitting on the base as well". Told by the templater's words or by
    Moraware's form, never by the form of a job that is not sure, nor against his own words."""
    res = sink(tmp_path, 4.0, 0.5, email, crm and dict(crm, backsplash=""))
    assert bool(alarms(res)) == loud and asked(res) == [LIP_AND_BASE if loud else LIP_ASKED]


# ---------------------------------------------------------------------------- what stays as it was
def test_wider_than_the_space_is_an_alarm_of_its_own(tmp_path):
    """A sink wider than the space between the panels: its own CRITICAL, alone, and nothing about a base."""
    res = sink(tmp_path, 0.75, 0.75, "Sink lip 1 inch")
    assert [(level, title) for level, title, _, _ in said(res)] == [("CRITICAL", 'sink does not fit between the cabinet panels: 3/4" too wide')]
    assert said(sink(tmp_path, 0.75, 0.75, "Sink lip 1 inch, on its base"))[0][1] == said(res)[0][1]


def test_the_installers_line_stays(tmp_path):
    """A sink that barely fits is put in before the top: that line stays, beside the alarm and without one."""
    res = sink(tmp_path, 1.25, 1.25, "Sink lip 1 inch")
    assert len(alarms(res)) == 1 and tc.INSTALLERS_LINE in " ".join(ln for f in res["findings"] for ln in f.lines)
    assert "before the countertop" in tc.report(sink(tmp_path, 1.25, 1.25, "Sink lip 1 inch, on its base"))


def test_a_vanity_keeps_its_own_numbers(tmp_path):
    """Of this distance the shop said "It is applicable to kitchen": in a vanity a sink's size is asked under 1 1/2", and under 3/4" free is a warning."""
    lip, vanity = ("CHECK", LIP_ASKED + ", cut-out drawn on site", LIP_ASKED, "lip"), dict(name="demo - vanity sink")
    assert said(sink(tmp_path, 1.5, 1.5, **vanity)) == [lip]
    assert said(sink(tmp_path, 1.375, 1.375, **vanity)) == [lip, ("CHECK", 'sink\'s outer size not known, and the cut-out is 1 3/8" from the left panel',
                                                                 'sink size not known, the cut-out is 1 3/8" from the left panel', None)]
    for email in ("Sink lip 1 inch", "Sink lip 1 inch, on its base"):
        assert said(sink(tmp_path, 1.5, 1.5, email, **vanity)) == [("WARNING", 'sink barely fits between the cabinet panels: 3/8" free on the left',
                                                                    '**3/8"** beside the sink on the left · under 3/4" for the anchors', None)]
    assert said(sink(tmp_path, 1.875, 1.875, "Sink lip 1 inch", **vanity)) == []


def test_not_for_the_shops_own_sinks_nor_a_drop_in(tmp_path):
    """A cut-out from the library, an empty cabinet box and a drop-in sink: no word on anchors or a base."""
    paths = [synthetic.library_sink(str(tmp_path)), synthetic.library_sink(str(tmp_path), name="demo - kitchen library sink"),
             synthetic.cutout(str(tmp_path), "box"), synthetic.cutout(str(tmp_path), "dropin", dropin=(28.0, 16.0), name="demo - kitchen drop-in")]
    for path in paths:
        res = tc.run(path)
        assert not [t for _, t, _, asks in said(res) if asks == "base" or "is needed" in t]
        assert all(not (r.get("fit") or {}).get("room") for r in res["survey"])


def test_a_bar_is_a_kitchen_here(tmp_path):
    """A bar sink is a customer's sink like the kitchen's."""
    assert len(alarms(sink(tmp_path, 4.0, 1.0, name="demo - kitchen bar"))) == 1 == len(alarms(sink(tmp_path, 4.0, 1.0, name="demo - bar")))
