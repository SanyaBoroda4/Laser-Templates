"""Tests of the templater's notes about cut-outs on the template side (Task 46; the shop, 2026-12-15: "it mean both
agents needs to communicate it and when [the CNC programmer] sends file we need to see clearly that outlet is removed in
cutting file"): the row of the email, the line of the post and of the report, the red cross on the pictures, and the
notes kept with the template in the job record for the CNC check. Task 50: a box left out of the drawing on purpose is
the whole email's, on no piece: one row over the drawings, and a note on every template of the email. Made-up drawings
only; no test calls the API.
"""
import json
import os
import sys
from datetime import datetime, timezone

import matplotlib
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "checker"))

matplotlib.use("Agg")

import markup  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from checker import email_rows  # noqa: E402
from cnc import template  # noqa: E402
from service import app as svc  # noqa: E402
from service import cutouts, email_note  # noqa: E402
from service import review as ai  # noqa: E402
from service import store as js  # noqa: E402

OUTLETS = [(6.75, 7.0, 2.5, 4.0), (22.75, 7.0, 2.5, 4.0), (43.0, 7.0, 4.3125, 4.0), (52.75, 7.0, 2.5, 4.0)]
SPLASH = dict(pts=[(0, 0), (60, 0), (60, 18), (0, 18)], colors="rrrg", cooktops=OUTLETS)
QUOTE = "Ignored red outlet in the drawing."
MAIL = dict(subject="Demo splash", thread_id="t-1", message_id="m-1", received_at="2026-01-04T09:30:00-05:00")


@pytest.fixture(autouse=True)
def _names(monkeypatch):
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


RANGE = dict(pts=[(0, 0), (48, 0), (48, 18), (0, 18)], colors="rrrg", cooktops=[(10.0, 7.0, 2.5, 4.0), (36.0, 7.0, 2.5, 4.0)])
BOX = dict(drawing=None, piece=None, cutout=None, action="left out of the drawing", where="framed red at the far left, next to the corner",
           quote=QUOTE, photo="P2", scope="email")                 # as the gate keeps it (Task 50)


def drawing(tmp_path, shape=SPLASH, name="demo - sink splash"):
    """(name, bytes, the checker's result) of a made-up splash with its outlets."""
    os.makedirs(tmp_path / name, exist_ok=True)
    path = synthetic.shaped(str(tmp_path / name), [shape], (), name)
    return os.path.basename(path), open(path, "rb").read(), tc.to_dict(tc.run(path))


def entry(tmp_path, shape=SPLASH, name="demo - sink splash"):
    name, _, res = drawing(tmp_path, shape, name)
    return svc.file_entry(name, res, None)


def reviewed(*notes):
    """The review's result with these notes kept by the gate (a box left out of the drawing when none is given)."""
    return dict(ai._result("ok", model="test"), cutout_notes=list(notes) or [dict(BOX)])


def drawn(f, **over):
    """A note about a drawn cut-out of the first piece of drawing D1."""
    n = dict(drawing="D1", piece=f["pieces"][0]["label"], cutout=None, action="do not cut", where="", quote="Leave the left outlet out.", photo=None)
    n.update(over)
    return n


def test_the_checker_names_every_drawn_cut_out(tmp_path):
    f = entry(tmp_path)
    rows = sorted(f["cutout_list"], key=lambda c: c["name"])
    assert [(c["name"], c["size"]) for c in rows] == [("outlet 1", '2 1/2" × 4"'), ("outlet 2", '2 1/2" × 4"'), ("outlet 3", '4 5/16" × 4"'),
                                                      ("outlet 4", '2 1/2" × 4"')]
    assert [c["centre"] for c in rows] == [8.0, 24.0, 45.156, 54.0] and all(c["id"].startswith("p1c") for c in rows)


def test_a_box_left_out_of_the_drawing_is_one_row_over_the_drawings_and_one_line_of_the_post_and_the_report(tmp_path):
    """Task 50: the whole email's row, after the Moraware line and before the first drawing; never under Outlets."""
    f = entry(tmp_path)
    before = next(c["value"] for c in f["checklist"] if c["row"] == "Outlets")
    rev = reviewed()
    assert cutouts.apply([f], rev, "Robin") == dict(notes=0, email=1)
    assert next(c["value"] for c in f["checklist"] if c["row"] == "Outlets") == before and "cutout_notes" not in f
    words = "the box framed red at the far left, next to the corner in photo 2"
    row = dict(row="Left out on purpose", mark="ok", refs="", value=f'{words} (your note: "{QUOTE}")')
    assert cutouts.top_rows(rev) == [row]
    note = email_note.build("Demo splash", [f], rev, crm=("Moraware: Demo (Jobs)", None), top=cutouts.top_rows(rev))
    text = note["text"].splitlines()
    k = text.index(f'✓ Left out on purpose: {words} (your note: "{QUOTE}")')
    assert text[k - 2:k] == ["Moraware: Demo (Jobs)", ""] and text[k + 1:k + 3] == ["", email_rows.heading(f).upper()]
    assert sum(QUOTE in t for t in text) == 1 and not any(t.startswith("✓ Outlets") and QUOTE in t for t in text)
    assert note["html"].index("Left out on purpose") < note["html"].index("letter-spacing:.08em;text-transform:uppercase;color:#57606a;")
    assert cutouts.email_lines(rev, "Robin") == [f'Left out on purpose: {words} (Robin\'s note: "{QUOTE}")']
    post = svc.telegram_html("Demo splash", [f], rev).splitlines()
    assert post[:3] == ["<b>Template check</b>", "Demo splash", f'<b>Left out on purpose:</b> {words} (the templater\'s note: "{QUOTE}")']
    assert sum(QUOTE in t for t in post) == 1
    report = svc.report_txt("Demo splash", [f], rev)
    assert report.count(QUOTE) == 1 and f'Cut-out note of the whole email (Left out on purpose: {words} (the templater\'s note: "{QUOTE}"))' in report


def test_the_box_s_words_name_the_photo_once():
    """'framed red in the photo, high at the far left' with photo 2: the photo is named once, by its number."""
    n = dict(BOX, where="framed red in the photo, high at the far left next to the corner by the half wall")
    assert cutouts.box_words(n) == "the box framed red high at the far left next to the corner by the half wall in photo 2"
    assert cutouts.box_words(dict(n, photo=None)) == "the box framed red in the photo, high at the far left next to the corner by the half wall"
    assert cutouts.box_words(dict(BOX, where="")) == "a box in photo 2"
    # words that name the box already (the reader's words of a real run: "blue box framed red, high at the left …")
    assert cutouts.box_words(dict(BOX, where="blue box framed red, high at the left next to the corner")) == \
        "the blue box framed red, high at the left next to the corner in photo 2"
    assert cutouts.box_words(dict(BOX, where="the outlet box framed red")) == "the outlet box framed red in photo 2"
    assert cutouts.box_words(dict(BOX, where="box framed red")) == "the box framed red in photo 2"
    assert cutouts.box_words(dict(BOX, where="at the far left, next to the boxes")) == "the box at the far left, next to the boxes in photo 2"


def test_two_splashes_and_a_reader_that_names_the_wrong_one(tmp_path):
    """Task 50: the reader ties the box to the range splash; the gate makes it the whole email's, the email has one row
    over both drawings, and both templates carry the note into the job record, so the CNC check finds it from either."""
    sink, rng = drawing(tmp_path), drawing(tmp_path, RANGE, "demo - range splash")
    files = [svc.file_entry(n, r, None) for n, _, r in (sink, rng)]
    answer = dict(job_reading=dict(layout="Two full-height splashes.", pieces=[]), photo_notes=[], note_points=[], unclear=[],
                  instructions_seen=False, sink_wall=dict(on_wall="stone splash", bare_studs=False, sheetrock_allowed=False, photo=None),
                  cutout_notes=[dict(drawing="D2", piece=files[1]["pieces"][0]["label"], cutout=None, action="left out of the drawing",
                                     where="framed red, high at the far left next to the corner", quote=QUOTE, photo="P2")])
    photos = [dict(id="P1", name="one.jpg"), dict(id="P2", name="two.jpg")]
    reading = ai.check_reading(answer, files, photos, f"{QUOTE}\n\nThanks")
    (kept,) = reading["cutout_notes"]
    assert kept == dict(drawing=None, piece=None, cutout=None, action="left out of the drawing",
                        where="framed red, high at the far left next to the corner", quote=QUOTE, photo="P2", scope="email")
    (why,) = [r for r in reading["rejected"] if r["item"] == "cutout_notes"]
    assert why["reason"].startswith("a box left out of the drawing belongs to the email") and why["text"] == "D2 " + files[1]["pieces"][0]["label"]
    rev = reviewed(*reading["cutout_notes"])
    outlets = [next(c["value"] for c in f["checklist"] if c["row"] == "Outlets") for f in files]
    assert cutouts.apply(files, rev, "Robin") == dict(notes=0, email=1)
    assert [next(c["value"] for c in f["checklist"] if c["row"] == "Outlets") for f in files] == outlets
    text = email_note.build("Demo splashes", files, rev, top=cutouts.top_rows(rev))["text"]
    assert text.count("✓ Left out on purpose: the box framed red, high at the far left next to the corner in photo 2") == 1
    lines = text.splitlines()
    assert lines.index(email_rows.heading(files[0]).upper()) - 2 == next(k for k, t in enumerate(lines) if t.startswith("✓ Left out on purpose"))
    notes = cutouts.for_store(files, rev)
    box = dict(piece=None, piece_id=None, cutout=None, name=None, action="left out of the drawing",
               where="framed red, high at the far left next to the corner", quote=QUOTE, photo="P2", scope="email")
    assert notes == {sink[0]: [box], rng[0]: [box]}
    st = js.Store(js.DirBackend(tmp_path / "record"), clock=lambda: datetime(2026, 1, 5, 14, 0, tzinfo=timezone.utc))
    st.store_templates([dict(name=n, data=d, result=r, cutout_notes=notes[n]) for n, d, r in (sink, rng)], MAIL, by="t", mark=True)
    for n, _, r in (sink, rng):
        p = r["facts"]["pieces"][0]
        picked, _ = st.candidates([[p["area"], p["size"][0], p["size"][1], False]], "Demo splashes", mine=True)
        t = next(template.from_data(x) for x in picked if x["facts"]["job"]["name"] == r["facts"]["job"]["name"])
        assert t.email_notes == [box] and t.piece_notes("p1") == []


def test_a_drawn_outlet_not_to_cut_is_named_and_crossed(tmp_path):
    """A "do not cut" note stays on its piece: its row under Outlets, its red cross, its line of the post (Task 50
    changes only the box left out of the drawing)."""
    f = entry(tmp_path)
    first = next(c for c in f["cutout_list"] if c["name"] == "outlet 1")
    rev = reviewed(drawn(f, cutout=first["id"]))
    assert cutouts.apply([f], rev, "Robin") == dict(notes=1, email=0)
    assert f["cutout_notes"][0]["words"] == 'outlet 1 (2 1/2" × 4") is not to be cut'
    assert cutouts.crosses([f]) == {f["name"]: [first["id"]]}
    row = next(c["value"] for c in f["checklist"] if c["row"] == "Outlets")
    assert row.endswith('; outlet 1 (2 1/2" × 4") is not to be cut (your note: "Leave the left outlet out.")')
    assert cutouts.top_rows(rev) == [] and cutouts.email_lines(rev, "Robin") == []
    assert cutouts.post_lines(f, "Robin") == ['Outlets: outlet 1 (2 1/2" × 4") is not to be cut (Robin\'s note: "Leave the left outlet out.")']
    assert cutouts.for_store([f], rev)[f["name"]] == [dict(piece=f["pieces"][0]["label"], piece_id="p1", cutout=first["id"], name="outlet 1",
                                                           action="do not cut", where="", quote="Leave the left outlet out.", photo=None)]


def test_the_red_cross_and_its_words_on_the_sheet(tmp_path, monkeypatch):
    os.makedirs(tmp_path / "t", exist_ok=True)
    path = synthetic.shaped(str(tmp_path / "t"), [SPLASH], (), "demo - sink splash")
    res = tc.run(path)
    first = next(c for c in tc.cutout_list(res) if c["name"] == "outlet 1")
    res["do_not_cut"] = [first["id"]]
    assert len(markup.crossed_cutouts(res)) == 1
    seen, save = {}, matplotlib.figure.Figure.savefig

    def spy(self, fname, *a, **k):
        ax = self.axes[0]
        seen.update(texts=[t.get_text() for t in ax.texts], clashes=[(t.get_text(), kind) for t, kind, _ in markup.text_clashes(ax)],
                    red=sum(1 for ln in ax.lines if ln.get_color() == markup.SEV["CRITICAL"]))
        return save(self, fname, *a, **k)
    monkeypatch.setattr(matplotlib.figure.Figure, "savefig", spy)
    markup.markup_sheet(res, str(tmp_path / "sheet.png"))
    assert "do not cut (the templater)" in seen["texts"] and seen["clashes"] == [] and seen["red"] >= 2
    (tmp_path / "cross.json").write_text(json.dumps({path: [first["id"]]}), encoding="utf-8")
    monkeypatch.undo()
    assert markup.main([str(tmp_path / "out"), "--cross", str(tmp_path / "cross.json"), path]) == 0


def test_the_notes_are_kept_with_the_template_and_reach_the_cnc_check(tmp_path):
    name, data, res = drawing(tmp_path)
    f = svc.file_entry(name, res, None)
    rev = reviewed()
    cutouts.apply([f], rev, "Robin")
    notes = cutouts.for_store([f], rev)
    assert notes == {name: [dict(piece=None, piece_id=None, cutout=None, name=None, action="left out of the drawing",
                                 where="framed red at the far left, next to the corner", quote=QUOTE, photo="P2", scope="email")]}
    assert cutouts.for_store([f], None) is None and cutouts.for_store([f], dict(ok=False)) is None
    st = js.Store(js.DirBackend(tmp_path / "record"), clock=lambda: datetime(2026, 1, 5, 14, 0, tzinfo=timezone.utc))
    st.store_templates([dict(name=name, data=data, result=res, cutout_notes=notes[name])], MAIL, by="t", mark=True)
    (path,) = st.b.names("templates/")
    assert st.get(path)["cutout_notes"] == notes[name]
    st.store_templates([dict(name=name, data=data, result=res)], MAIL, by="t", mark=True)              # no review: kept
    assert st.get(path)["cutout_notes"] == notes[name]
    p = res["facts"]["pieces"][0]
    picked, _ = st.candidates([[p["area"], p["size"][0], p["size"][1], False]], "Demo splash", mine=True)
    t = template.from_data(picked[0])
    assert t.cutout_notes == notes[name] and t.pieces[0].id == "p1"
    st.store_templates([dict(name=name, data=data, result=res, cutout_notes=[])], MAIL, by="t", mark=True)    # a later email says none
    assert st.get(path)["cutout_notes"] == []
