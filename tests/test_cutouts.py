"""Tests of the templater's notes about cut-outs on the template side (Task 46; the shop, 2026-12-15: "it mean both
agents needs to communicate it and when [the CNC programmer] sends file we need to see clearly that outlet is removed in
cutting file"): the row of the email, the line of the post and of the report, the red cross on the pictures, and the
notes kept with the template in the job record for the CNC check. Made-up drawings only; no test calls the API.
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
from service import cutouts  # noqa: E402
from service import store as js  # noqa: E402

OUTLETS = [(6.75, 7.0, 2.5, 4.0), (22.75, 7.0, 2.5, 4.0), (43.0, 7.0, 4.3125, 4.0), (52.75, 7.0, 2.5, 4.0)]
SPLASH = dict(pts=[(0, 0), (60, 0), (60, 18), (0, 18)], colors="rrrg", cooktops=OUTLETS)
QUOTE = "Ignored red outlet in the drawing."
MAIL = dict(subject="Demo splash", thread_id="t-1", message_id="m-1", received_at="2026-01-04T09:30:00-05:00")


@pytest.fixture(autouse=True)
def _names(monkeypatch):
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)


def drawing(tmp_path):
    """(name, bytes, the checker's result) of a made-up splash with four outlets."""
    os.makedirs(tmp_path / "t", exist_ok=True)
    path = synthetic.shaped(str(tmp_path / "t"), [SPLASH], (), "demo - sink splash")
    return os.path.basename(path), open(path, "rb").read(), tc.to_dict(tc.run(path))


def entry(tmp_path):
    name, _, res = drawing(tmp_path)
    return svc.file_entry(name, res, None)


def reviewed(f, **over):
    n = dict(drawing="D1", piece=f["pieces"][0]["label"], cutout=None, action="left out of the drawing",
             where="framed red at the far left, next to the corner", quote=QUOTE, photo="P2")
    n.update(over)
    return dict(ok=True, cutout_notes=[n])


def test_the_checker_names_every_drawn_cut_out(tmp_path):
    f = entry(tmp_path)
    rows = sorted(f["cutout_list"], key=lambda c: c["name"])
    assert [(c["name"], c["size"]) for c in rows] == [("outlet 1", '2 1/2" × 4"'), ("outlet 2", '2 1/2" × 4"'), ("outlet 3", '4 5/16" × 4"'),
                                                      ("outlet 4", '2 1/2" × 4"')]
    assert [c["centre"] for c in rows] == [8.0, 24.0, 45.156, 54.0] and all(c["id"].startswith("p1c") for c in rows)


def test_a_kept_note_is_a_row_of_the_email_and_a_line_of_the_post_and_the_report(tmp_path):
    f = entry(tmp_path)
    before = next(c["value"] for c in f["checklist"] if c["row"] == "Outlets")
    assert cutouts.apply([f], reviewed(f), "Robin") == dict(notes=1)
    words = "the box framed red at the far left, next to the corner in photo 2 is left out on purpose"
    row = next(c for c in f["checklist"] if c["row"] == "Outlets")
    assert row["value"] == f'{before}; {words} (your note: "{QUOTE}")'
    assert dict(row="Outlets", mark="ok", refs="", value=row["value"]) in email_rows.drawing_rows(f, 1, {})
    assert cutouts.post_lines(f, "Robin") == [f'Outlets: {words} (Robin\'s note: "{QUOTE}")']
    assert f"<b>Outlets:</b> {words} (the templater&#x27;s note" in svc.telegram_html("Demo splash", [f]) or \
        f"<b>Outlets:</b> {words} (the templater's note" in svc.telegram_html("Demo splash", [f])
    assert f'Cut-out note (Outlets: {words} (the templater\'s note: "{QUOTE}"))' in svc.report_txt("Demo splash", [f])


def test_a_drawn_outlet_not_to_cut_is_named_and_crossed(tmp_path):
    f = entry(tmp_path)
    first = next(c for c in f["cutout_list"] if c["name"] == "outlet 1")
    cutouts.apply([f], reviewed(f, cutout=first["id"], action="do not cut", quote="Leave the left outlet out."), "Robin")
    assert f["cutout_notes"][0]["words"] == 'outlet 1 (2 1/2" × 4") is not to be cut'
    assert cutouts.crosses([f]) == {f["name"]: [first["id"]]}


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
    rev = reviewed(f)
    cutouts.apply([f], rev, "Robin")
    notes = cutouts.for_store([f], rev)
    assert notes == {name: [dict(piece=f["pieces"][0]["label"], piece_id="p1", cutout=None, name=None, action="left out of the drawing",
                                 where="framed red at the far left, next to the corner", quote=QUOTE, photo="P2")]}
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
