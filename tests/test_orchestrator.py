"""Tests of the orchestrator (service/orchestrator.py, Task 41): every message of the inbox passes through it; a program
of the shop's job with a CRITICAL or a WARNING gets the agent's turn, with recorded Claude answers (a scripted fake
client: no network, no real key), read-only tools over a job record in a folder, and the code gate.
"""
import json
import os
import sys
import threading
import time
from types import SimpleNamespace

import anthropic
import httpx
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from service import inbox, orchestrator  # noqa: E402
from test_inbox import EDGE_1, F, KEY, SINK_W, World, answer, first_day, saved, sha, world  # noqa: E402,F401
from test_sink_wall import WALL_KITCHEN  # noqa: E402


class Script:
    """Stands in for the Anthropic client: answers each call with the next item of `steps`: ("tools", [(name, input)]),
    ("answer", dict), or an exception to raise. Each call takes `usage` tokens."""

    def __init__(self, steps, usage=(2000, 300)):
        self.steps, self.usage, self.calls = list(steps), usage, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        step = self.steps.pop(0)
        u = SimpleNamespace(input_tokens=self.usage[0], output_tokens=self.usage[1], cache_read_input_tokens=0)
        if isinstance(step, Exception):
            raise step
        kind, what = step
        if kind == "tools":
            blocks = [SimpleNamespace(type="tool_use", id=f"toolu_{k}", name=n, input=i) for k, (n, i) in enumerate(what)]
            return SimpleNamespace(stop_reason="tool_use", content=blocks, model="claude-opus-5-5", usage=u)
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(what))],
                               model="claude-opus-5-5", usage=u)


@pytest.fixture
def agent(world, monkeypatch):
    """The world of test_inbox with the orchestrator's AI part on (a made-up key) and the people named."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key-not-real")
    monkeypatch.delenv("ORCHESTRATOR", raising=False)
    monkeypatch.setenv("TEMPLATER_NAME", "Chris")
    monkeypatch.setenv("CNC_PROGRAMMER_NAME", "Pat")
    monkeypatch.setenv("OPERATOR_NAME", "Lee")
    world.known()

    def use(script):
        monkeypatch.setattr(orchestrator, "make_client", lambda key, timeout: script)
        return script
    world.use = use
    return world


def events_of(world, part=""):
    out = []
    for name in world.store.b.names(f"{part}events/"):
        out += [json.loads(ln) for ln in world.store.b.read(name)[0].decode().splitlines()]
    return [e for e in out if e.get("what") == "orchestrator"]


WHY_PAT = "F1: piece A is 5/64\" from the slab's edge where the blade runs along it; the template does not ask for that."
ASK_PAT = "Can you move piece A in from the slab's right edge so the blade stays on the stone, and send it again?"


def test_a_finding_is_routed_to_the_programmer_with_why_and_the_drafted_question(agent):
    script = agent.use(Script([("tools", [("cnc", {"program": "Demo kitchen"})]),
                               ("answer", dict(whose="programmer", why=WHY_PAT, question=ASK_PAT, urgency="before cutting", findings=["F1"]))]))
    saved(agent, b"v1", [EDGE_1, SINK_W])
    (msg,) = agent.sent
    lines = msg["text"].splitlines()
    assert lines[-4:-1] == ["<b>Whose:</b> Pat (the program) · before cutting", "<b>Why:</b> " + WHY_PAT.replace("5/64", "1/16"),     # never a 64th
                            "<b>Ask Pat:</b> “" + ASK_PAT + "”"]
    assert lines[0] == "<b>CNC check (beta)</b> · Demo kitchen"
    assert lines[-1] == orchestrator.AI_CLOSING and "no AI" not in msg["text"]     # the closing line stays true
    # Claude got the findings, the tools and the gate's rules; the tool read the program from the job record
    first = script.calls[0]
    assert first["model"] == "claude-opus-5-5" and first["output_config"]["effort"] == "low" and [t["name"] for t in first["tools"]] == [
        "template", "cnc", "area_checklist", "history", "still_to_cut"]
    text = first["messages"][0]["content"]
    assert "F1 CRITICAL A8 on A: Step 1: the blade runs along the right edge" in text and '"Demo kitchen"' in text
    tool_result = script.calls[1]["messages"][2]["content"][0]
    assert tool_result["type"] == "tool_result" and '"id":"F1"' in tool_result["content"] and "is_error" not in tool_result
    (e,) = [e for e in events_of(agent) if e["event"] == "program"]
    assert (e["ai"], e["verdict"], e["tools"], e["tokens"]["input_tokens"], e["cost_usd"]) == ("ran", "accepted", ["cnc(Demo kitchen)"], 4000, 0.028)
    assert e["answer"]["whose"] == "programmer" and "test-anthropic-key-not-real" not in json.dumps(e)


def test_a_template_mistake_carried_into_the_program_is_routed_to_the_templater(agent, tmp_path, monkeypatch):
    """A1 already short in the templater's drawing: the template check found the same on his template, and the tool shows it."""
    os.makedirs(str(tmp_path / "t"))
    path = synthetic.shaped(str(tmp_path / "t"), [dict(WALL_KITCHEN, sinks=[(23, 5.375, 30, 16, 1.0)])], (), "demo - kitchen")
    res = tc.to_dict(tc.run(path))
    agent.store.store_templates([dict(name=os.path.basename(path), data=open(path, "rb").read(), result=res)], dict(subject="demo"),
                                by="template-check", route="check", mark=True)
    a1 = F("WARNING", 'Cut-out A1 (30" × 16") is 5 3/8" from the back wall: under 5 3/4" (kitchen, a stone splash assumed).',
           rule="A1", topic="Sink", piece="A1")
    linked = dict(template="demo - kitchen", customer="demo", area="kitchen", piece='top 96" × 60"', kind="top", flipped=False, fit=0.001)

    def examine(store, part, name, mpf, dxf, own):
        data = answer(name, [a1])
        data["pieces"] = [dict(label="A", template=linked)]
        return dict(data=data, picture=b"\x89PNG", templates=1, seconds={}, mine="shape", skipped=None, named=None)
    monkeypatch.setattr(inbox, "examine", examine)
    why = 'F1: the template already puts the sink 5 3/8" from the wall, under 5 3/4"; the program follows the drawing.'
    script = agent.use(Script([("tools", [("template", {"area": "demo/kitchen"})]),
                               ("answer", dict(whose="templater", why=why, question="Can the sink move forward in the template, or is the wall finished?",
                                               urgency="before cutting", findings=["F1"]))]))
    saved(agent, b"v1", [a1])
    (msg,) = agent.sent
    assert "<b>Whose:</b> Chris (the drawing) · before cutting" in msg["text"] and "<b>Ask Chris:</b>" in msg["text"]
    tool_text = script.calls[1]["messages"][2]["content"][0]["content"]
    assert '"template_check_findings"' in tool_text and "(R3w)" in tool_text and '"wall":{"behind":null' in tool_text


def test_the_template_tool_gives_the_templaters_note_of_the_whole_email(agent, tmp_path):
    """Task 50: a box left out of the drawing is kept on every template of the email with no piece; the tool says so."""
    os.makedirs(str(tmp_path / "t"))
    path = synthetic.shaped(str(tmp_path / "t"), [dict(WALL_KITCHEN, sinks=[(23, 5.375, 30, 16, 1.0)])], (), "demo - kitchen")
    res = tc.to_dict(tc.run(path))
    box = dict(piece=None, piece_id=None, cutout=None, name=None, action="left out of the drawing", where="framed red by the window",
               quote="Ignored red outlet in the drawing.", photo="P2", scope="email")
    old = dict(box, piece='top 96" × 60"', piece_id="p1", scope=None)          # kept on a piece before Task 50
    agent.store.store_templates([dict(name=os.path.basename(path), data=open(path, "rb").read(), result=res, cutout_notes=[box, old])],
                                dict(subject="demo"), by="template-check", route="check", mark=True)
    got = orchestrator.Tools(agent.store, "", {"demo/kitchen": ("demo", "kitchen")}, {}).template("demo/kitchen")
    assert got["cutout_notes"] == [dict(piece=None, cutout=None, action="left out of the drawing", where="framed red by the window",
                                        quote="Ignored red outlet in the drawing.", scope="email"),
                                   dict(piece='top 96" × 60"', cutout=None, action="left out of the drawing", where="framed red by the window",
                                        quote="Ignored red outlet in the drawing.", scope="email")]


def test_unclear_says_so_and_asks_the_shop(agent):
    agent.use(Script([("answer", dict(whose="unclear", why="No template was found for piece A, so the drawing cannot be compared.",
                                      question="Which template is piece A cut from?", urgency="note", findings=[]))]))
    saved(agent, b"v1", [SINK_W])
    text = agent.sent[0]["text"]
    assert "<b>Whose:</b> unclear · note" in text and "<b>Ask:</b> “Which template is piece A cut from?”" in text


@pytest.mark.parametrize("words", ["step 1's cut", "step 6's plunge", "steps 14 and 17’s ends"])
def test_a_steps_own_s_is_no_measurement(agent, words):
    """Task 87: "step 6's plunge" was read as six feet, and a good answer was dropped (2026-12-21)."""
    agent.use(Script([("answer", dict(whose="programmer", why=f"F1: {words} runs along the slab's edge.", question=f"Can you move {words} in?",
                                      urgency="before cutting", findings=["F1"]))]))
    saved(agent, b"v1", [EDGE_1])
    assert f"<b>Why:</b> F1: {words} runs along the slab's edge." in agent.sent[0]["text"]
    assert [e["verdict"] for e in events_of(agent) if e["event"] == "program"] == ["accepted"]
    raw = dict(whose="programmer", why="F1: the piece is 6' long.", question="Move it?", urgency="note", findings=["F1"])
    assert orchestrator.gate(raw, [dict(EDGE_1, id="F1")], [], "")[1] == "a number the tools did not give (6')"       # six feet are still six feet


@pytest.mark.parametrize("raw,why", [
    (dict(whose="programmer", why="F1: the piece is 6 1/2\" from the edge.", question="Move it?", urgency="before cutting", findings=["F1"]),
     "rejected: a number the tools did not give (6 1/2\")"),
    (dict(whose="Pat", why="F1.", question="Move it?", urgency="before cutting", findings=["F1"]), "rejected: the person is not one of the four"),
    (dict(whose="programmer", why="F1.", question="Move it?", urgency="before cutting", findings=["F9"]),
     "rejected: it cites a finding this program does not have"),
    (dict(whose="programmer", why="", question="Move it?", urgency="before cutting", findings=[]), "rejected: why or the question is empty"),
    (dict(whose="programmer", why="x" * 301, question="Move it?", urgency="note", findings=[]), "rejected: why or the question is too long"),
    (dict(whose="programmer", why="F1 is the program's.", question="Chris, can you move piece A in?", urgency="before cutting", findings=["F1"]),
     "rejected: the question speaks to somebody else (Chris)"),
])
def test_an_answer_the_gate_rejects_leaves_the_message_as_today(agent, raw, why):
    agent.use(Script([("answer", raw)]))
    saved(agent, b"v1", [EDGE_1])
    assert "Whose:" not in agent.sent[0]["text"]
    (e,) = [e for e in events_of(agent) if e["event"] == "program"]
    assert e["verdict"] == why


@pytest.mark.parametrize("step,verdict", [
    (anthropic.APITimeoutError(request=httpx.Request("POST", "https://api.invalid")), "timeout"),
    (RuntimeError("boom"), "failed: internal error (RuntimeError)"),
])
def test_a_timeout_or_a_fault_leaves_the_message_as_today(agent, step, verdict):
    agent.use(Script([step]))
    saved(agent, b"v1", [EDGE_1])
    assert "Whose:" not in agent.sent[0]["text"] and agent.sent[0]["text"].splitlines()[0] == "<b>CNC check (beta)</b> · Demo kitchen"
    assert [e["verdict"] for e in events_of(agent) if e["event"] == "program"] == [verdict]


def test_over_the_cost_cap_the_turn_stops(agent):
    agent.use(Script([("tools", [("cnc", {"program": "Demo kitchen"})]), ("answer", {})], usage=(30000, 1000)))
    saved(agent, b"v1", [EDGE_1])                    # 30,000 in and 1,000 out on Opus: 14 cents, over the 10
    assert "Whose:" not in agent.sent[0]["text"]
    (e,) = [e for e in events_of(agent) if e["event"] == "program"]
    assert e["verdict"] == "over the cost cap (0.140 USD)" and e["tools"] == []


@pytest.mark.parametrize("setting,key,state", [("off", "k", "off"), ("", "", "no key"), ("on", "k", "on")])
def test_the_off_switch_and_no_key(agent, monkeypatch, setting, key, state):
    monkeypatch.setenv("ORCHESTRATOR", setting)
    if key:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key-not-real")
    else:
        monkeypatch.delenv("ANTHROPIC_API_KEY")
    script = agent.use(Script([("answer", dict(whose="programmer", why=WHY_PAT, question=ASK_PAT, urgency="note", findings=["F1"]))]))
    saved(agent, b"v1", [EDGE_1])
    assert orchestrator.state() == state and agent.client.get("/health").json()["orchestrator"] == state
    assert ("Whose:" in agent.sent[0]["text"]) is (state == "on") and len(script.calls) == (1 if state == "on" else 0)


def test_plain_events_pass_through_with_no_ai_call(agent):
    script = agent.use(Script([]))
    agent.beat(pc="OTHER-PC", settled=True)          # a courier online
    agent.sweep()
    saved(agent, b"clean", [])                       # a clean program: no message
    assert [m["kind"] for m in agent.sent] == ["courier"] and script.calls == []
    assert [(e["event"], e["ai"]) for e in events_of(agent)] == [("courier", "plain")] * 2          # this PC's (world.known) and the other's


def test_the_first_day_and_a_second_run_cost_nothing_more(agent):
    script = agent.use(Script([("answer", dict(whose="programmer", why=WHY_PAT, question=ASK_PAT, urgency="note", findings=["F1"]))]))
    first_day(agent, "Old", b"old", [EDGE_1])       # saved 20 days ago, quiet: no message, no turn
    agent.beat(initial_done=True)
    agent.sweep()
    assert script.calls == [] and [m["kind"] for m in agent.sent] == ["summary"]
    saved(agent, b"v1", [EDGE_1])
    assert len(script.calls) == 1
    # the same message asked for again (a run done twice): the turn is not paid twice
    msg = agent.store.get(f"outbox/{agent.sent[-1]['id']}.json")
    inbox.queue(agent.store, "", msg["id"], "program", "text", event=dict(pk="saw-pc/x", version="v", name="Demo kitchen", data={}, post="problems"))
    assert len(script.calls) == 1 and events_of(agent)[-1]["ai"] == "skipped: the message is out already"


def test_the_lines_never_take_the_message_over_the_chat_limit():
    extra = ["<b>Whose:</b> x", "<b>Why:</b> " + "w" * 200, "<b>Ask:</b> “q”"]
    text = "a\nb\nclosing"
    assert orchestrator.add_lines(text, extra, 1000).splitlines() == ["a", "b"] + extra + ["closing"]
    short = orchestrator.add_lines(text, extra, 80)
    assert short.splitlines() == ["a", "b", extra[0], extra[2], "closing"]          # without the why
    assert orchestrator.add_lines(text, extra, 30) == text                           # else as it was
    # the inbox's closing line says "no AI": with the agent's lines it says what made them; without them it stays
    with_ai = orchestrator.add_lines("a\n" + inbox.CLOSING, extra, 1000).splitlines()
    assert with_ai == ["a"] + extra + [orchestrator.AI_CLOSING]
    assert orchestrator.add_lines("a\n" + inbox.CLOSING, extra, 30) == "a\n" + inbox.CLOSING


def test_the_replay_answers_for_the_stored_programs_and_sends_nothing(agent):
    agent.use(Script([("answer", dict(whose="programmer", why=WHY_PAT, question=ASK_PAT, urgency="before cutting", findings=["F1"]))]))
    saved(agent, b"v1", [EDGE_1])
    sent = len(agent.sent)
    rec = agent.program("Demo kitchen")
    agent.store.update(f"programs/saw-pc/{inbox.program_key('Demo kitchen')}.json",
                       lambda old: dict(old, versions={k: dict(v, mine="shape") for k, v in old["versions"].items()}))
    assert rec is not None
    script = agent.use(Script([("tools", [("history", {"program": "Demo kitchen"})]),
                               ("answer", dict(whose="programmer", why=WHY_PAT, question=ASK_PAT, urgency="before cutting", findings=["F1"]))]))
    agent.store.b.write(orchestrator.REPLAY_REQUEST, json.dumps(dict(id="r1", budget_usd=1.0)).encode())
    done = threading.Event()
    real = orchestrator.replay
    orchestrator_replay = []

    def run(store, request):
        try:
            orchestrator_replay.append(real(store, request))
        finally:
            done.set()
    import pytest as _p
    mp = _p.MonkeyPatch()
    mp.setattr(orchestrator, "replay", run)
    try:
        orchestrator.replay_pending(agent.store)
        orchestrator.replay_pending(agent.store)     # the second worker finds the claim
        assert done.wait(20)
        time.sleep(0.2)
    finally:
        mp.undo()
    (out,) = orchestrator_replay
    assert (out["programs"], out["accepted"], out["rows"][0]["program"], out["rows"][0]["answer"]["whose"]) == (1, 1, "Demo kitchen", "programmer")
    assert agent.store.get("test/orchestrator-replay/r1.json")["accepted"] == 1 and len(script.calls) == 2
    assert len(agent.sent) == sent and agent.store.get("state/outbox.json")["waiting"] == []        # nothing was sent
    orchestrator.replay_pending(agent.store)          # done already: not again
    assert len(script.calls) == 2


def test_the_record_tool_says_what_is_still_to_cut(agent):
    """Task 54: what was left for later on a program's slab and in its job, and not cut since, from the PC's cut index."""
    pk1, pk2, pk3 = (f"saw-pc/{inbox.program_key(n)}" for n in ("Demo slab 1", "Demo slab 2", "Other job"))
    strip = dict(bbox=[82.0, 4.0, 114.0, 8.0], area=128.0, size='32" × 4"', how="second part", why="a strip 4\" deep, a splash")
    cut = dict(bbox=[10.0, 10.0, 70.0, 32.0], area=1320.0, size='60" × 22"', how="not known", why="nothing on record says it was cut")
    index = dict(schema=1, programs={
        pk1: dict(program="Demo slab 1", sent="2026-03-02 09:41:07", outlines=[], later=[strip], assumed=[], slab="9000001"),
        pk2: dict(program="Demo slab 2", sent="2026-03-03 09:41:07", outlines=[], later=[], slab="9000001",
                  assumed=[dict(bbox=[0.0, 0.0, 40.0, 20.0], area=800.0, size='40" × 20"', how="first part", why="a counter 20\" deep")]),
        pk3: dict(program="Other job", sent="2026-03-01 09:00:00", outlines=[], later=[cut], assumed=[], slab="9000002")})
    agent.store.update("index/cut-saw-pc.json", lambda old: index)
    tools = orchestrator.Tools(agent.store, "", {}, {"Demo slab 2": pk2, "Demo slab 1": pk1})
    text, err = tools.run("still_to_cut", {"program": "Demo slab 2"})
    got = json.loads(text)
    assert not err and got["slab"] == "9000001"
    assert [(r["size"], r["left_by"], r["left_on"]) for r in got["on_this_slab"]] == [('32" × 4"', "Demo slab 1", "2026-03-02 09:41:07")]
    assert [r["size"] for r in got["for_this_job"]] == ['32" × 4"']                         # not the other job's
    assert [r["size"] for r in got["taken_as_cut_before"]] == ['40" × 20"']


def test_a_strips_shapes_stay_out_of_what_the_model_reads():
    """Task 64: a strip left on an edge carries its shapes for its picture; the model reads its measurements only."""
    numbers = dict(kind="strip", left=2.46, strips=[dict(width=0.055, along="E", step=28, gap=0.135, edge=[[50.09, 10.6], [50.09, 13.1]],
                                                         strip=[[50.04, 10.6], [50.09, 10.6], [50.09, 13.1], [50.04, 13.1]], cut=[[[49.96, 9.9]] * 4])])
    lean = orchestrator._lean_numbers(numbers)
    assert lean == dict(kind="strip", left=2.46, strips=[dict(width=0.055, along="E", step=28, gap=0.135)])
    assert numbers["strips"][0]["edge"] and orchestrator._lean_numbers(dict(gap=0.2)) == dict(gap=0.2) and orchestrator._lean_numbers(None) is None


def test_the_order_of_the_cuts_never_reaches_the_model(agent):
    """Task 87 (the shop, 2026-12-30: "This alarm is irrelevant"): results and messages of before keep the order of the cuts as a WARNING
    or a NOTE. The tools leave it out, and the prompt says that it is no problem."""
    order = F("WARNING", "2 cut-outs of piece A are finished after the piece is already cut free: piece A is free at step 4.", rule="S3", topic="Order", step=7)
    loose = F("NOTE", "Piece A is cut free by blade cut 4, before the waterjet starts.", rule="S5", topic="Order", step=4)
    turns = F("WARNING", "1 blade cut comes after the waterjet has started (step 10): step 14.", rule="S1", topic="Order")
    lines = dict(whose="programmer", why="F1 is in the program.", question="Can you move piece A in?", urgency="before cutting", findings=["F1"])
    agent.use(Script([("answer", lines), ("answer", lines)]))
    saved(agent, b"v1", [EDGE_1, order, loose, turns])
    saved(agent, b"v2", [EDGE_1, SINK_W])
    tools = orchestrator.Tools(agent.store, "", {}, {"Demo kitchen": f"saw-pc/{inbox.program_key('Demo kitchen')}"})
    told = [json.loads(tools.run(name, {"program": "Demo kitchen"})[0]) for name in ("cnc", "history")]
    assert [f["rule"] for f in told[0]["findings"]] == ["A8", "A1"]
    assert sorted(f["rule"] for v in told[1]["versions"] for f in v["findings"]) == ["A1", "A8", "A8"]
    assert sorted(v["counts"]["WARNING"] for v in told[1]["versions"]) == [0, 1]           # nor in the counts beside them: v1 had two
    assert "cut free" not in json.dumps(told) and "waterjet has started" not in json.dumps(told)
    assert "The order of the cuts is no problem" in orchestrator.SYSTEM and "he added or moved, the order of the cuts" not in orchestrator.SYSTEM


# ---------------------------------------------------------------------------------------------------------------------
# the words of an answer (Task 74): fractions, and a question that speaks to nobody but the person it is for
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("said, shown", [
    ("only 0.0222 to 0.0768 of stone is left", 'only under 1/32" to 1/16" of stone is left'),
    ("the sink measures 5.6612 at its closest point", 'the sink measures 5 11/16" at its closest point'),
    ('leaves a 0.055" strip', 'leaves a 1/16" strip'),
    ('the pierce is 1/4" (0.2354) from A', 'the pierce is 1/4" from A'),
    ("one blade-width (0.135\") apart", "one blade-width (1/8\") apart"),
    ('one common cut with the pieces 0.135" apart', "one common cut with the pieces one blade's width apart"),
    ('A and B are 33/64" apart, 1 3/64 at the other end', 'A and B are 1/2" apart, 1 1/16" at the other end'),
    # what stays: places on the slab, angles, other units, fractions, and names with a dot in them
    ('2 7/8" near (80.94, 26.05) is not cut', '2 7/8" near (80.94, 26.05) is not cut'),
    ("a miter of 45.5° and one of 45.5 degrees", "a miter of 45.5° and one of 45.5 degrees"),
    ('19 1/16" × 4", 0.5 mm and 12.5%', '19 1/16" × 4", 0.5 mm and 12.5%'),
    ("step 14 of slab 9000001. Then step 2.", "step 14 of slab 9000001. Then step 2."),
])
def test_an_answers_lengths_come_out_as_fractions(said, shown):
    assert orchestrator.fractions(said) == shown


@pytest.mark.parametrize("whose, question, to", [
    ("programmer", "Sam, step 15's slot runs into the outline. Can you move that cut?", "Sam"),          # the shop owner (the real case)
    ("programmer", "Hi Chris, can you move A?", "Chris"),
    ("programmer", "Robin, can you move A?", "Robin"),                                                    # a name the settings do not know
    ("programmer", "Can you move A in, Sam?", "Sam"),
    ("templater", "Pat: is the wall finished?", "Pat"),
    ("templater", "Programmer, is the wall finished?", "Programmer"),
    ("programmer", "Pat, can you move A?", None),
    ("programmer", "Hello Pat, can you move A?", None),
    ("programmer", "Can you move A in, as Chris drew it?", None),                                          # a name inside it is no address
    ("programmer", "Also, can you move A?", None),
    ("programmer", "On Kitchen_2, can you move A?", None),
    ("programmer", "Kitchen_2: can you move A?", None),
    ("programmer", "Kitchen_2, step 4: can you move that cut?", None),
    ("programmer", "Miter: can you cut B's top edge tilted?", None),
    ("programmer", "A, B and C are too close. Can you space them out?", None),
    ("programmer", "Can you space out A, B and C?", None),
    ("unclear", "Sam, is that stone kept?", None),                                                        # it is for the shop itself
    ("unclear", "Pat, is that stone kept?", "Pat"),
])
def test_a_question_speaks_only_to_the_person_it_is_for(monkeypatch, whose, question, to):
    for k, v in dict(TEMPLATER_NAME="Chris", CNC_PROGRAMMER_NAME="Pat", OPERATOR_NAME="Lee", SHOP_NAME="Sam").items():
        monkeypatch.setenv(k, v)
    assert orchestrator.misaddressed(question, whose) == to


def test_for_another_managers_job_the_templater_is_the_one_who_drew_it(monkeypatch):
    monkeypatch.setenv("TEMPLATER_NAME", "Chris")
    event = dict(other=dict(drawn_by=["Robin"]))
    assert orchestrator.misaddressed("Robin, is the wall finished?", "templater", event) is None
    assert orchestrator.misaddressed("Chris, is the wall finished?", "templater", event) == "Chris"


def test_an_answer_says_miter_as_the_shop_does(agent, tmp_path):
    """Task 81: the prompt asks for it, the tools hand the kind over by that word, and the gate puts right what still comes."""
    script = agent.use(Script([("answer", dict(whose="programmer", why="F1: the apron A lies on the slab's edge, and its end is mitred.", urgency="before cutting",
                                               findings=["F1"], question="Can you move apron A in from the slab's edge?"))]))
    saved(agent, b"v1", [EDGE_1])
    text = agent.sent[0]["text"]
    assert "“Can you move miter A in from the slab's edge?”" in text and "<b>Why:</b> F1: the miter A lies on the slab's edge, and its end is mitered." in text
    assert 'never "apron"' in script.calls[0]["system"]
    os.makedirs(str(tmp_path / "t"))
    path = synthetic.mitered_island(str(tmp_path / "t"), name="demo - island")
    agent.store.store_templates([dict(name=os.path.basename(path), data=open(path, "rb").read(), result=tc.to_dict(tc.run(path)))],
                                dict(subject="demo"), by="template-check", route="check", mark=True)
    got = orchestrator.Tools(agent.store, "", {"demo/island": ("demo", "island")}, {}).template("demo/island")
    assert [p["kind"] for p in got["pieces"]] == ["top"] + ["miter"] * 4 and "apron" not in json.dumps(got)


def test_the_prompt_says_both_rules_and_the_message_shows_the_fractions(agent):
    script = agent.use(Script([("answer", dict(whose="programmer", why='F1: piece A is 5/64" from the slab\'s edge.', urgency="before cutting", findings=["F1"],
                                               question="Can you move piece A 0.5\" in from the slab's edge?"))]))
    near = dict(EDGE_1, lines=['The blade needs 1/2" (0.5) of stone.'])
    saved(agent, b"v1", [near])
    text = agent.sent[0]["text"]
    assert '“Can you move piece A 1/2" in from the slab\'s edge?”' in text and '<b>Why:</b> F1: piece A is 1/16" from the slab\'s edge.' in text
    system = script.calls[0]["system"]
    assert "speaks to that person and to nobody else" in system and 'fractions of an inch down to 1/32"' in system
    (e,) = [e for e in events_of(agent) if e["event"] == "program"]
    assert e["verdict"] == "accepted" and "0.5" in e["answer"]["question"]        # the record keeps the answer as it came
