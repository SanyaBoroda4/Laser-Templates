"""Tests of what a message says since Task 73 (the shop, 2026-12-22, after the first reports of a job in WhatsApp): one finding per cause and
more than three WARNINGs of one rule on one line; close-ups for the lines in the text alone; what a program that was saved again changed;
what the pieces are to each other and what the operator does at a pause; a clean program's sheet in the test round; and how the job's other
programs reach the check. The check's answers here are the real check's, of made-up programs; both chats are stand-ins.
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE, os.path.join(ROOT, "checker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cnc_synthetic as syn  # noqa: E402
from cnc import cnc_check, limits, report  # noqa: E402
from service import inbox, whatsapp  # noqa: E402
from test_inbox import EDGE_1, EDGE_2, F, OPEN_C, REAL_EXAMINE, SINK_W, saved, sha, world  # noqa: E402,F401
from test_whatsapp import Gateway, placed, wa  # noqa: E402,F401

NAME = "Demo kitchen"
TOP, LOW, LEG = (8, 8, 70, 26), (90, 0.17, 20, 24), (8, 40, 48, 36.5)           # LOW: 0.17" from the slab's edge, a CRITICAL


def close(k, gap, level="WARNING"):
    """A pair of pieces too close, as the check gives one, with its few words for the line of several places."""
    return placed(dict(F(level, f"Pieces P{k} and Q{k} are {gap}\" apart for 20\", one cut between them. Limit 5/8\".", rule="A3", topic="Pieces too close",
                         piece=f"P{k}", step=k), **({"short": f"P{k} | Q{k}, {gap}\" apart", "rank": gap} if level == "WARNING" else {})), at=(10.0 * k, 5.0))


def rows_of(text):
    return [ln for ln in text.splitlines() if ln[:2] in ("1.", "2.", "3.", "4.", "5.", "6.", "7.")]


# ---------------------------------------------------------------------------------------------------------------------
# one line for more than three WARNINGs of a rule, and close-ups for the text's lines alone (Part 6)
# ---------------------------------------------------------------------------------------------------------------------
def test_more_than_three_warnings_of_one_rule_are_one_line_with_the_worst_place(wa):
    gaps = [0.5, 0.45, 0.375, 0.55]
    saved(wa.known(), b"v1", [placed(EDGE_1), placed(EDGE_2)] + [close(k, g) for k, g in enumerate(gaps, 1)] + [placed(SINK_W)])
    text, tg = wa.gw.calls[0]["text"], wa.sent[0]["text"]
    assert text.splitlines()[0] == "🔴 *Demo kitchen*: 2 CRITICAL, 5 WARNINGS"                    # every one of them counts
    assert rows_of(text) == ["1. 🔴 *Slab edge*: " + EDGE_1["title"], "2. 🔴 *Slab edge*: " + EDGE_2["title"],
                             "3. 🟠 *Pieces too close*: 4 places, the worst P3 | Q3, 0.375\" apart", "4. 🟠 *Sink*: " + SINK_W["title"]]
    assert "more on the picture" not in text
    # four close-ups, one a line; that of the four places is the worst place's
    assert [m["caption"].split(": ")[0] for m in wa.gw.calls[0]["media"][1:]] == ["1/4 🔴 *Slab edge*", "2/4 🔴 *Slab edge*", "3/4 🟠 *Pieces too close*",
                                                                               "4/4 🟠 *Sink*"]
    assert "4 places" in wa.gw.calls[0]["media"][3]["caption"] and wa.asked_photos[-1]["show"][:5] and "F5" in wa.asked_photos[-1]["show"]
    # Telegram says the same in its own words; the report has every place
    assert "! <b>F5 Pieces too close</b> · 4 places, the worst P3 | Q3, 0.375\" apart" in tg.splitlines() and "P1 and Q1" not in tg
    assert tg.splitlines()[1].startswith("2 CRITICAL and 5 WARNINGs in the cuts.")


def test_three_warnings_of_a_rule_and_every_critical_keep_their_own_lines(wa):
    saved(wa.known(), b"v1", [close(k, 0.5) for k in (1, 2, 3)])
    assert len(rows_of(wa.gw.calls[0]["text"])) == 3 and "places" not in wa.gw.calls[0]["text"]
    many = [close(k, 0.2, "CRITICAL") for k in (1, 2, 3, 4, 5)]
    saved(wa, b"w1", many, name="Demo vanity")
    assert len(rows_of(wa.gw.calls[1]["text"])) == 5 and "places" not in wa.gw.calls[1]["text"]
    out = inbox.gathered([inbox._row(f) for f in many + [close(k, 0.5) for k in range(6, 10)]])
    assert [r["level"] for r in out] == ["CRITICAL"] * 5 + ["WARNING"] and out[-1]["places"] == 4


def test_warnings_that_do_not_say_their_measure_name_the_first_place():
    rows = [inbox._row(F("WARNING", f"Step {k} runs into C.", rule="C1", topic="Blade slot", piece="C", step=k)) for k in (4, 7, 9, 12)]
    (line,) = inbox.gathered(rows)
    assert line["title"] == "4 places, the first step 4" and line["step"] == 4
    assert inbox.gathered(rows[:3]) == rows[:3] and inbox.gathered([]) == []


def test_six_close_ups_at_most_and_only_of_the_lines_in_the_text(wa):
    topics = [("C6", "Slab edge"), ("A8", "Saw's reach"), ("S3", "Order"), ("A7", "Open line")]
    nine = [placed(F("CRITICAL" if k == 9 else "WARNING", f"Step {k}: a made-up sentence of the check's about one place.", step=k, rule=topics[k % 4][0],
                     topic=topics[k % 4][1])) for k in range(1, 10)]
    saved(wa.known(), b"v1", nine)
    (call,) = wa.gw.calls
    assert len(rows_of(call["text"])) == 6 and "+3 more on the picture" in call["text"]
    shots = [m["caption"] for m in call["media"][1:]]
    assert len(shots) == whatsapp.CLOSEUPS == 6 and [c.split(" ", 1)[0] for c in shots] == [f"{k}/6" for k in range(1, 7)]
    assert [c.split(": ", 1)[1] for c in shots] == [r.split(": ", 1)[1] for r in rows_of(call["text"])]      # the same six, in the same order
    # a finding drawn in two pictures: the first picture of every line goes before the second of any
    media = [dict(role="close-up", line=k, words=f"line {k}, picture {n}") for k in range(4) for n in (1, 2)]
    assert [m["words"] for m in whatsapp._close_ups(media, 4)] == ["line 0, picture 1", "line 0, picture 2", "line 1, picture 1", "line 1, picture 2",
                                                                  "line 2, picture 1", "line 3, picture 1"]
    assert [m["words"] for m in whatsapp._close_ups(media, 1)] == ["line 0, picture 1", "line 0, picture 2"]


# ---------------------------------------------------------------------------------------------------------------------
# a program that was saved again (Part 7), with the real check's answers
# ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def real(wa, tmp_path, monkeypatch):  # noqa: F811
    """WhatsApp's world with the real check's answer to each made-up save: `save(bytes, pieces…)` checks them, uploads and sweeps."""
    monkeypatch.setattr(limits, "LEFTOVER_STAYS", 2.0)        # a small slot into a left-over stays the WARNING these jobs are told of (Task 74: a note)
    n, answers = iter(range(99)), {}
    plain = wa.examine

    def examine(store, part, name, mpf, dxf, own):
        got = plain(store, part, name, mpf, dxf, own)
        return dict(got, data=json.loads(json.dumps(answers[mpf["sha256"]]))) if mpf["sha256"] in answers else got
    monkeypatch.setattr(inbox, "examine", examine)

    def save(data, *boxes, sent, cuts=None, sinks=(), name=NAME, job=None, **more):
        job = job or syn.Job(name=name, slab=syn.scan(150, 80), pieces=[
            syn.Piece(syn.rect(*b), cutouts=[syn.Cutout(*sinks, r=1.75)] if k == 0 and sinks else []) for k, b in enumerate(boxes)])
        folder = tmp_path / f"job{next(n)}"
        folder.mkdir()
        prog, lay = syn.write(str(folder), job, ops=cuts(syn.plan(job)) if cuts else None, sent=f"2026-03-02 {sent}:00.000")
        answers[sha(data)] = dict(report.to_dict(cnc_check.check(prog, lay)), **more)
        return saved(wa, data, [], name=name)
    wa.known()
    wa.save, wa.answers = save, answers
    return wa


def test_the_second_line_says_what_the_new_save_changed(real):
    real.save(b"v1", TOP, LOW, sent="15:29")
    first = real.gw.calls[0]["text"].splitlines()
    assert first[0] == "🔴 *Demo kitchen*: 1 CRITICAL, 1 WARNING" and not any("aved again" in ln for ln in first)
    real.save(b"v2", TOP, LEG, LOW, sent="15:35")                                # one more piece: B becomes C
    lines = real.gw.calls[1]["text"].splitlines()
    assert lines[:2] == ["🔴 *Demo kitchen*: 1 CRITICAL, 1 WARNING", 'Saved again at 3:35 pm: cuts added for a 48" × 36 1/2" piece (steps 5 to 8)']
    assert "✅ Fixed: Left-over (was step 2)" in lines
    rows = rows_of(real.gw.calls[1]["text"])
    assert rows[0].startswith("1. 🔴 *Slab edge* (still there): Step 9 cuts C's bottom edge") and rows[1].startswith("2. 🟠 *Left-over* (new): ")
    # the same in Telegram
    tg = real.sent[1]["text"].splitlines()
    assert tg[:2] == ["<b>CNC check (beta)</b> · Demo kitchen", lines[1]]
    heads = [ln for ln in tg if ln in ("<b>Fixed:</b>", "<b>Still there:</b>", "<b>New:</b>")]
    assert heads == ["<b>Fixed:</b>", "<b>Still there:</b>", "<b>New:</b>"]


def test_saved_again_with_the_same_cuts_and_then_repaired(real, monkeypatch):
    monkeypatch.delenv("CNC_POST")                                               # as it is live: every program gets its message
    real.save(b"v1", TOP, LOW, sent="15:29")
    real.save(b"v2", TOP, LOW, sent="15:35")
    lines = real.gw.calls[1]["text"].splitlines()
    assert lines[0] == "🔴 *Demo kitchen*: 1 CRITICAL, 1 WARNING · the same problems as before"
    assert lines[1] == "Saved again at 3:35 pm: the cuts are the same" and "(still there)" not in real.gw.calls[1]["text"]
    real.save(b"v3", TOP, (90, 8, 20, 24), sent="15:41")
    text = real.gw.calls[2]["text"].splitlines()
    assert text[1] == 'Saved again at 3:41 pm: B moved 7 13/16" up' and "✅ Fixed: Slab edge (was step 5)" in text
    assert [r.split(":")[0] for r in rows_of(real.gw.calls[2]["text"])] == ["1. 🟠 *Left-over* (still there)"]


def test_a_problem_that_grew_is_still_there_and_not_the_same_as_before(real, monkeypatch):
    """Dec 22, the first message about a save with the new check: a slot that ran deeper was "Fixed" and "new"."""
    from test_cnc_changes import reach
    monkeypatch.delenv("CNC_POST")

    def slot(end):
        r = reach(end=end)
        return dict(cuts=r["cuts"], job=syn.Job(name=NAME, slab=syn.scan(150, 80), notes=r["notes"], pieces=[
            syn.Piece(syn.rect(52, 8, 46, 26)), syn.Piece(syn.rect(102, 4, 40, 20), cut=False), syn.Piece(syn.rect(8, 4, 40, 20), cut=False)]))
    real.save(b"v1", sent="15:29", **slot(1.0))
    real.save(b"v2", sent="15:35", **slot(5.0))
    text, tg = real.gw.calls[1]["text"], real.sent[1]["text"].splitlines()
    assert text.splitlines()[:2] == ["🟠 *Demo kitchen*: 2 WARNINGS", "Saved again at 3:35 pm: step 1 cuts differently"]
    assert [r.split(' into')[0] for r in rows_of(text)] == ["1. 🟠 *Blade slot* (still there): Step 1's slot runs 4 11/16\"",
                                                            "2. 🟠 *Left-over* (still there): 149 1/2\" × 45 1/2\": step 2 runs 3 5/8\""]
    assert "Fixed" not in text and [ln for ln in tg if ln.startswith("<b>") and ln.endswith(":</b>")] == ["<b>Still there:</b>"]
    real.save(b"v3", sent="15:41", **slot(5.0))                                  # and once more, with nothing changed
    assert real.gw.calls[2]["text"].splitlines()[0] == "🟠 *Demo kitchen*: 2 WARNINGS · the same problems as before"


@pytest.mark.parametrize("was, now, one", [
    ("Step 9 cuts C's bottom edge with 1/8\" of stone beside it.", "Step 5 cuts B's bottom edge with 1/8\" of stone beside it.", True),
    ("C | D, 1/2\" apart, cut in steps 3, 4 and 7.", "A1 | B, 1/2\" apart, cut in steps 10 and 11.", True),
    ("Step 2's slot runs 4\" into it.", "Step 2's slot runs 8\" into it.", False),
    ("Step 12, 24 1/4\" long, stops in stone.", "Step 12, 36 1/4\" long, stops in stone.", False),
])
def test_two_sentences_are_one_problem_but_for_the_steps_and_the_letters(was, now, one):
    a, b = (inbox._says(inbox._row(F("WARNING", t))) for t in (was, now))
    assert (a == b) is one and inbox._says(inbox._row(F("CRITICAL", was))) != a


def test_clean_now_says_what_changed_too(real):
    real.save(b"v1", TOP, sent="15:29", findings=[dict(placed(EDGE_1), id="F1")], counts=dict(CRITICAL=1, WARNING=0, CHECK=0, NOTE=0, INFO=0))
    real.save(b"v2", (8, 8, 72, 26), sent="15:50", findings=[], counts=dict(CRITICAL=0, WARNING=0, CHECK=0, NOTE=0, INFO=0))
    lines = real.gw.calls[1]["text"].splitlines()
    assert lines[:2] == ["✅ *Demo kitchen*: clean now", 'Saved again at 3:50 pm: A is 72" × 26" now, it was 70" × 26"']
    assert real.sent[1]["text"].splitlines()[1] == lines[1] and real.gw.calls[1]["media"] == []


def test_whatsapp_is_told_only_of_the_saves_it_heard_of(real, monkeypatch):
    """A clean program never goes to WhatsApp: a later save with a problem is new there, and "saved again" in Telegram alone."""
    monkeypatch.delenv("CNC_POST")
    none = dict(findings=[], counts=dict(CRITICAL=0, WARNING=0, CHECK=0, NOTE=0, INFO=0))
    real.save(b"v1", TOP, sent="15:29", **none)
    assert len(real.sent) == 1 and real.gw.calls == []
    real.save(b"v2", TOP, LOW, sent="15:35")
    assert not any("aved again" in ln or "(new)" in ln for ln in real.gw.calls[0]["text"].splitlines())
    assert real.sent[1]["text"].splitlines()[1].startswith("Saved again at 3:35 pm: cuts added for a 20\" × 24\" piece")


def test_after_a_new_version_of_the_check_nothing_is_called_fixed(real):
    real.save(b"v1", TOP, LOW, sent="15:29", version="0.1")
    real.save(b"v2", TOP, (90, 8, 20, 24), sent="15:41")
    assert "✅ No longer found: Slab edge (was step 5)" in real.gw.calls[1]["text"].splitlines() and "Fixed" not in real.gw.calls[1]["text"]
    assert "<b>No longer found:</b>" in real.sent[1]["text"].splitlines()


def test_a_repost_of_a_later_save_says_what_it_changed(real):
    real.save(b"v1", TOP, LOW, sent="15:29")
    real.save(b"v2", TOP, LEG, LOW, sent="15:35")
    pk, line = f"saw-pc/{inbox.program_key(NAME)}", 'Saved again at 3:35 pm: cuts added for a 48" × 36 1/2" piece (steps 5 to 8)'
    real.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r1", programs=[pk]))
    real.tick(minutes=1)
    real.sweep()
    assert real.sent[-1]["text"].splitlines()[:2] == ["[TEST] <b>CNC check (beta)</b> · Demo kitchen", line]
    assert "New:" not in real.sent[-1]["text"] and (len(real.sent), len(real.gw.calls)) == (3, 2)     # Telegram alone; a re-post compares nothing
    # the one way on purpose: the real report, for the group
    real.store.update(inbox.REPOST_REQUEST, lambda old: dict(schema=1, id="r2", programs=[pk], for_the_group=True))
    real.tick(minutes=1)
    real.sweep()
    lines = real.gw.calls[-1]["text"].splitlines()
    assert lines[:2] == ["🔴 *Demo kitchen*: 1 CRITICAL, 1 WARNING", line] and "(new)" not in "".join(lines) and (len(real.sent), len(real.gw.calls)) == (3, 3)


def test_a_result_that_cannot_be_compared_never_holds_a_message_back(real, monkeypatch):
    from cnc import changes
    monkeypatch.setattr(changes, "compare", lambda *a: 1 / 0)
    monkeypatch.setattr(changes, "saved_again", lambda *a: 1 / 0)
    real.save(b"v1", TOP, LOW, sent="15:29")
    real.save(b"v2", TOP, LEG, LOW, sent="15:35")
    assert len(real.gw.calls) == len(real.sent) == 2 and real.gw.calls[1]["text"].splitlines()[0].endswith(" · saved again")


# ---------------------------------------------------------------------------------------------------------------------
# what the pieces are, the pause, and a clean program in a test
# ---------------------------------------------------------------------------------------------------------------------
def island(pause=False):
    from test_cnc_joints import island as made
    job = made()
    ops = syn.plan(job)
    return dict(job=job, cuts=(lambda _: ops[:2] + [syn.pause()] + ops[2:]) if pause else None)


def test_what_it_is_and_the_pause_are_one_line_each_in_both_chats(real):
    # (one WARNING of its own: the sink cut after its piece is free was this program's only one, and is none since Task 87)
    square = dict(F("WARNING", "2 exposed corners are square and need a radius: A.", rule="A9", topic="Corner radius"), id="F1")
    real.save(b"v1", sent="15:29", **island(pause=True), findings=[square], counts=dict(CRITICAL=0, WARNING=1, CHECK=0, NOTE=0, INFO=0))
    text, tg = real.gw.calls[0]["text"].splitlines(), real.sent[0]["text"].splitlines()
    assert '*What this is*: Island with a waterfall, 1 1/4" stone. A: the top, 90" × 48", sink cut-out.' in text
    (operator,) = [ln for ln in text if ln.startswith("*For the operator*: ")]
    assert operator.startswith('*For the operator*: Pause after step 2 ("Remove leftover"): ')
    assert text.index(operator) > max(text.index(r) for r in rows_of("\n".join(text)))           # after the findings
    assert '<b>What this is</b> · Island with a waterfall, 1 1/4" stone. A: the top, 90" × 48", sink cut-out.' in tg
    assert [ln for ln in tg if ln.startswith("<b>For the operator</b> · Pause after step 2")]


def test_their_lines_take_no_room_from_the_findings():
    rows = [("WARNING", "Left-over", f"Step {k}: " + "the blade runs into the stone that is left over. " * 3, "") for k in range(6)]
    plain = dict(head=["🟠 *Demo*: 6 WARNINGS", "Moraware: no job found", "Program: Demo_2"], rows=rows, more=0, tail=[], notes=[])
    own = ["Saved again at 3:35 pm: " + "cuts added " * 12, "*What this is*: " + "a top " * 30]
    more = dict(plain, head=plain["head"] + own, own=sum(len(x) + 1 for x in own))
    assert rows_of(whatsapp.text(more)) == rows_of(whatsapp.text(plain)) and all(x in whatsapp.text(more) for x in own)


def test_a_clean_program_is_in_no_message_of_whatsapps_and_the_test_round_shows_it_with_its_sheet(real, monkeypatch):
    monkeypatch.delenv("CNC_POST")
    none = dict(findings=[], counts=dict(CRITICAL=0, WARNING=0, CHECK=0, NOTE=0, INFO=0))
    real.save(b"v1", sent="15:29", **island(), **none)
    assert len(real.sent) == 1 and real.gw.calls == []
    pk = f"saw-pc/{inbox.program_key(NAME)}"
    real.store.put_new(inbox.REPOST_REQUEST, dict(schema=1, id="r1", programs=[pk], for_the_group=True))
    real.tick(minutes=1)
    real.sweep()
    (row,) = real.store.get(inbox.REPOST_REQUEST)["posted"]
    assert row["problem"].startswith("it is clean") and "message" not in row and real.gw.calls == [] and len(real.sent) == 1
    # what the test round shows of it (Task 77): the group's message, a clean program's too, with its sheet; nothing is queued
    got = inbox.look_again(real.store, "", pk, "round", group=True, test=True)
    words, media = whatsapp.message(got["wa"], None, True)
    lines = words.splitlines()
    assert lines[0] == "[TEST] ✅ *Demo kitchen*: no CRITICAL or WARNING" and any(ln.startswith("*What this is*: Island with a waterfall") for ln in lines)
    assert [m["role"] for m in media] == ["sheet"] and real.store.get(f"outbox/{got['message']}.json") is None


# ---------------------------------------------------------------------------------------------------------------------
# the job's other programs, and which save it is, on their way to the check
# ---------------------------------------------------------------------------------------------------------------------
def test_which_save_it_is():
    rec = {"files": {".mpf": [dict(sha256=s) for s in ("a", "b", "c", "b")]}}
    assert [inbox.save_number(rec, s) for s in ("a", "c", "b", "x")] == [1, 3, 4, 1] and inbox.save_number({}, None) == 1


def test_a_waterfalls_leg_in_another_program_of_the_job_is_found_from_both_sides(wa, tmp_path, monkeypatch):
    """The real checker, in its own process: the first program of the job knows no other; the second finds the first one's edge in the
    index; the first, saved again, finds the second one's. The sheet is told which save it is."""
    from test_cnc_joints import LEG as LEG_NAME, TOP as TOP_NAME, island as made, legs
    monkeypatch.setattr(inbox, "examine", REAL_EXAMINE)
    asked, plain = [], inbox._child
    monkeypatch.setattr(inbox, "_child", lambda args, *a, **k: asked.append(args) or plain(args, *a, **k))
    wa.known()

    def send(job, sent):
        folder = tmp_path / f"job{len(asked)}"
        folder.mkdir()
        for path in syn.write(str(folder), job, sent=sent):
            assert wa.upload(os.path.basename(path), open(path, "rb").read()).status_code == 200
        wa.tick(minutes=1)
        wa.beat()
        assert wa.sweep()["checked"] == 1
        rec = wa.program(job.name)
        return wa.store.get(rec["versions"][rec["decided"]]["result"])
    top = send(made(left=True), "2026-03-02 15:29:00.000")
    assert "its leg is" not in " ".join(top["what"]["lines"])
    leg = send(legs(), "2026-03-02 15:35:00.000")
    assert any("Kitchen_4" in ln for ln in leg["what"]["lines"]), leg["what"]
    kept = wa.store.get("index/joints-saw-pc.json")["programs"]
    assert {e["program"] for e in kept.values()} == {TOP_NAME, LEG_NAME} and all(e["joints"] for e in kept.values())
    top = send(made(left=True), "2026-03-02 15:41:00.000")
    assert any("Kitchen_2" in ln for ln in top["what"]["lines"]), top["what"]
    saves = [args[args.index("--save") + 1] for args in asked if "--save" in args]
    assert saves == ["1", "1", "2"] and not [args for args in asked if "--joints" in args]         # each check keeps its own joints


def test_a_program_checked_before_this_is_read_for_its_joints_once(wa, tmp_path, monkeypatch):
    from test_cnc_joints import LEG as LEG_NAME, TOP as TOP_NAME, island as made, legs
    wa.known()
    keys = {}
    for job, sent in ((made(left=True), "2026-03-02 15:29:00.000"), (legs(), "2026-03-02 15:35:00.000")):
        folder = tmp_path / job.name
        folder.mkdir()
        for path in syn.write(str(folder), job, sent=sent):
            data = open(path, "rb").read()
            assert wa.upload(os.path.basename(path), data).status_code == 200
        keys[job.name] = f"saw-pc/{inbox.program_key(job.name)}"
    assert wa.store.get("index/joints-saw-pc.json") is None
    asked, plain = [], inbox._child
    monkeypatch.setattr(inbox, "_child", lambda args, *a, **k: asked.append(args) or plain(args, *a, **k))
    (got,) = inbox.job_joints(wa.store, "", keys[LEG_NAME], LEG_NAME, "2026-03-02 15:35:00.000")
    assert got["program"] == TOP_NAME and got["pieces"] == [] and got["joints"] and [a[-1] for a in asked] == ["--joints"]
    assert inbox.job_joints(wa.store, "", keys[LEG_NAME], LEG_NAME, "2026-03-02 15:35:00.000") == [got] and len(asked) == 1     # kept
    # one that was kept before the joints said for which stone they are (Task 74) is read again, and once
    assert all(j["thickness"] == 1.25 for j in got["joints"])

    def older(rec):
        for e in rec["programs"].values():
            for j in e["joints"]:
                del j["thickness"]
        return rec
    wa.store.update("index/joints-saw-pc.json", older)
    for _ in range(2):
        assert inbox.job_joints(wa.store, "", keys[LEG_NAME], LEG_NAME, "2026-03-02 15:35:00.000") == [got] and len(asked) == 2
    # another job's program, and one sent months apart, are none of this job
    assert inbox.job_joints(wa.store, "", "saw-pc/other-0000000000", "7000009 Job Q 40 Kitchen_2", "2026-03-02 15:35:00.000") == []
    assert inbox.job_joints(wa.store, "", keys[LEG_NAME], LEG_NAME, "2026-07-02 15:35:00.000") == []
    # one that cannot be read costs nothing but its joints
    monkeypatch.setattr(inbox, "_child", lambda *a, **k: (_ for _ in ()).throw(inbox.CheckFailed("made up")))
    assert inbox.job_joints(wa.store, "", keys[TOP_NAME], TOP_NAME, "2026-03-02 15:29:00.000") == []
