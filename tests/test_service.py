"""Tests for the web service. Made-up drawings only (tests/synthetic.py)."""
import base64
import os
import re
import subprocess
import sys
import time

import pytest
from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import painted  # noqa: E402
import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from service import app as svc  # noqa: E402

KEY = "test-key-not-a-secret"
CHECKER = os.path.join(ROOT, "checker", "template_check.py")


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    """These tests never call the API: the AI review is off unless a test turns it on with a fake client."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)
    monkeypatch.delenv("MORAWARE_BRIDGE_URL", raising=False)       # Moraware is off unless a test turns it on (Task 38)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    return TestClient(svc.app)


def upload(*paths_or_pairs):
    """('name', bytes) pairs or DXF paths -> the 'files' list for a multipart post."""
    out = []
    for x in paths_or_pairs:
        if isinstance(x, tuple):
            name, data = x
        else:
            name, data = os.path.basename(x), open(x, "rb").read()
        out.append(("files", (name, data, "application/octet-stream")))
    return out


def post(client, files, key=KEY, **fields):
    headers = {"X-Api-Key": key} if key is not None else {}
    return client.post("/check", files=files, data=fields, headers=headers)


def tags(html):
    return set(re.findall(r"</?[^>]*>", html))


# ---------------------------------------------------------------------------- health and keys
def test_health_needs_no_key(monkeypatch):
    monkeypatch.delenv("CHECKER_API_KEY", raising=False)
    monkeypatch.delenv("JOB_STORE", raising=False)
    r = TestClient(svc.app).get("/health")
    assert r.status_code == 200
    # a working copy has no build commit; since Task 31 also the CNC check's version and how the job record is (off here);
    # since Task 41 the orchestrator's AI part (no API key in these tests)
    assert r.json() == {"ok": True, "version": tc.VERSION, "commit": None, "cnc_version": svc.CNC_VERSION, "store": "off",
                        "orchestrator": "no key", "moraware": "off"}


def test_check_without_key_is_401(client, tmp_path):
    r = post(client, upload(synthetic.vanity(str(tmp_path))), key=None)
    assert r.status_code == 401


def test_check_with_wrong_key_is_401(client, tmp_path):
    r = post(client, upload(synthetic.vanity(str(tmp_path))), key=KEY + "x")
    assert r.status_code == 401


def test_check_is_refused_when_no_key_is_configured(monkeypatch, tmp_path):
    monkeypatch.delenv("CHECKER_API_KEY", raising=False)
    r = post(TestClient(svc.app), upload(synthetic.vanity(str(tmp_path))), key="anything")
    assert r.status_code == 503
    monkeypatch.setenv("CHECKER_API_KEY", "   ")
    assert post(TestClient(svc.app), upload(synthetic.vanity(str(tmp_path))), key="   ").status_code == 503


def test_check_needs_files(client):
    r = client.post("/check", data={"subject": "no attachments"}, files=[("other", ("a.txt", b"x"))],
                    headers={"X-Api-Key": KEY})
    assert r.status_code == 400


# ---------------------------------------------------------------------------- results
def test_one_drawing_gives_findings_and_a_clean_telegram_message(client, tmp_path):
    path = synthetic.vanity(str(tmp_path), cabinet_lines=False)
    r = post(client, upload(path), subject="Job <A> & B", thread_id="t-1", message_id="m-1", email_text="lip 1\"")
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["version"], body["subject"], body["thread_id"], body["message_id"]) == (tc.VERSION, "Job <A> & B", "t-1", "m-1")
    f = body["files"][0]
    assert f["ok"] and f["error"] is None
    assert f["job"]["type"] == "vanity"
    assert f["counts"]["CRITICAL"] >= 1
    assert any(x["rule"] == "R1" and x["severity"] == "CRITICAL" for x in f["findings"])
    assert [x["id"] for x in f["findings"]] == [f"F{i}" for i in range(1, len(f["findings"]) + 1)]
    msg = body["telegram_html"]
    assert tags(msg) <= {"<b>", "</b>", "<i>", "</i>"}, tags(msg)
    assert not re.search(r"&(?!amp;|lt;|gt;)", msg)
    lines = msg.splitlines()
    assert lines[0] == "<b>Template check</b>"
    assert lines[1] == "Job &lt;A&gt; &amp; B"
    assert lines[2] == "<i>AI review off.</i>"                 # no ANTHROPIC_API_KEY in the tests
    assert lines[-1] == "<i>Beta: checked by code only.</i>"
    assert body["review"]["status"] == "off" and not body["review"]["ok"]
    assert "AI REVIEW" in body["report_txt"] and "AI review off." in body["report_txt"]
    crit = next(x for x in f["findings"] if x["rule"] == "R1" and x["severity"] == "CRITICAL")
    assert crit["label"] == "A1"                                     # its label, as on the markup (Task 27); `id` stays
    assert any(ln.startswith(f"• {crit['label']} [R1 CRITICAL]") for ln in lines)
    assert len(msg) <= 3500
    assert f["report"] in body["report_txt"]
    assert body["ignored"] == []
    assert [p["kind"] for p in body["pictures"]] == ["markup"] and [p["closeup"] for p in body["photos"]] == [False, True]


def png_size(b64):
    data = base64.b64decode(b64)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def test_every_drawing_gives_its_full_size_sheet_and_its_photos(client, tmp_path):
    """The sheet as a file for the chat; the photos (Task 79) by themselves, so an automation that does not know them goes on as before.
    The sheet of details is gone: a zoomed photo shows a CRITICAL."""
    paths = [synthetic.square_corners(str(tmp_path)), synthetic.bar_knee_wall(str(tmp_path)), synthetic.rounded_l(str(tmp_path))]
    body = post(client, upload(*paths)).json()
    names = [os.path.basename(p) for p in paths]
    assert [(p["kind"], p["for_file"], p["caption"]) for p in body["pictures"]] == [("markup", n, f"{n}: markup, tap to open full size") for n in names]
    assert all(p["name"].endswith(".png") and png_size(p["png_base64"]) == (3900, 2250) for p in body["pictures"])
    assert [(p["for_file"], p["closeup"]) for p in body["photos"]] == [(names[0], False), (names[1], False), (names[2], False), (names[2], True)]
    big, close = png_size(body["photos"][0]["png_base64"]), png_size(body["photos"][3]["png_base64"])
    assert big[0] == 1800 and big[1] < 1.5 * big[0] and close == (1200, 900)


def test_the_service_no_longer_makes_corner_pictures():
    assert not hasattr(svc, "corner_pictures") and "evidence_corners" not in open(svc.__file__, encoding="utf-8").read()


def test_sink_cabinet_line_in_the_post(client, tmp_path):
    data = open(synthetic.no_area(str(tmp_path)), "rb").read()
    body = post(client, upload(("demo & co_Exploded View.dxf", data))).json()
    f = body["files"][0]
    (cab,) = f["sink_cabinets"]
    assert cab["short"] == '20" wide × 23 1/2" deep (60" top, EMG sink, cut-out added by the shop)'
    lines = body["telegram_html"].splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.startswith("<b>demo &amp; co_Exploded View.dxf</b>:"))
    assert lines[i + 1] == '<b>Sink cabinet:</b> 20" wide × 23 1/2" deep (top A, EMG sink, cut-out added by the shop)'      # called as on the picture
    assert tags(body["telegram_html"]) <= {"<b>", "</b>", "<i>", "</i>"}
    many = [dict(f, sink_cabinets=[dict(short="<b>" + "x" * 150)] * 3, findings=[dict(id=f"F{k}", rule="R2", severity="WARNING", piece="p", title="w" * 240) for k in range(30)])] * 4
    msg = svc.telegram_html("s", many)
    assert len(msg) <= 3500 and msg.count("<b>Sink cabinet:</b> &lt;b&gt;") == 12          # kept when the post is cut



def test_sink_fit_installers_line_and_drawing_notes_in_the_post(client, tmp_path):
    path = synthetic.sink_fit(str(tmp_path), box=30, cut=27.625, lip=1.125, shift=0.96875, angle=45, note=True)
    body = post(client, upload(path)).json()
    f = body["files"][0]
    assert f["notes"] == ["Put the sink in the cabinet / Before countertops"]
    (cab,) = f["sink_cabinets"]
    assert cab["fit"]["level"] == "CRITICAL" and cab["fit"]["installers"] is True and cab["fit"]["spare"] == 0.125       # 3/16" from a panel (Task 85)
    lines = body["telegram_html"].splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.startswith("<b>demo - kitchen sink_Exploded View.dxf</b>:"))
    assert lines[i + 1] == '<b>Note on the drawing:</b> "Put the sink in the cabinet / Before countertops"'
    assert lines[i + 2].startswith('<b>Sink cabinet:</b> 30" wide') and lines[i + 2].endswith(', sink 29 7/8" (1/8" spare)')
    assert lines[i + 3] == svc.INSTALLERS == "<b>Installers:</b> put the sink in the cabinet before the countertop goes on."
    assert [p["kind"] for p in body["pictures"]] == ["markup"]
    many = [dict(f, findings=[dict(id=f"F{k}", rule="R2", severity="WARNING", piece="p", title="w" * 240) for k in range(30)])] * 3
    msg = svc.telegram_html("s", many)
    assert len(msg) <= 3500 and msg.count(svc.INSTALLERS) == 3 and msg.count("<b>Note on the drawing:</b>") == 3   # kept when cut


def test_seam_and_setback_lines_in_the_post(client, tmp_path):
    body = post(client, upload(synthetic.seam_top(str(tmp_path), short=0.6875))).json()
    f = body["files"][0]
    assert [s["text"] for s in f["seams"]] == ['96" top: 24 13/16" across the cooktop cut-out and the cooktop box, stops 11/16" short of the front']
    assert [r["short"] for r in f["setbacks"]] == ['96" top, cooktop cut-out: front 3", back 2 1/2"']
    lines = body["telegram_html"].splitlines()
    i = lines.index("<b>Seams, top A:</b> 1: left piece | right piece")         # Task 71: the pieces after the seam, each on its own
    assert lines[i + 1] == '• left piece: overhang 1 1/2"; no black line at the wall; polish 48"' and lines[i + 2].startswith("• right piece: ")
    assert lines[i + 3] == "<b>Setbacks</b> (cut-out to the front edge and to the wall):"
    assert lines[i + 4] == '• top A, cooktop cut-out: front 3", back 2 1/2"'
    assert any("Seam stops 11/16\" short of the front" in ln for ln in lines)
    assert tags(body["telegram_html"]) <= {"<b>", "</b>", "<i>", "</i>"}
    many = [dict(f, findings=[dict(id=f"F{k}", rule="R2", severity="WARNING", piece="p", title="w" * 240) for k in range(30)])] * 3
    msg = svc.telegram_html("s", many)
    assert len(msg) <= 3500 and msg.count("<b>Seams, top A:</b>") == 3 and msg.count("• top A, cooktop cut-out") == 3   # kept when cut


def test_the_post_says_where_the_polish_begins(client, tmp_path):
    """Task 86: from red to green as before, from yellow to green with a word on it; a front of one color is not in the list."""
    tops = [dict(pts=[(x, 0), (x + 30, 0), (x + w, 0), (x + w, 25.5), (x, 25.5)], colors=colors, lines=[((x, 1.5), (x + w, 1.5))])
            for x, w, colors in ((0, 72, "gyrrr"), (80, 71, "grrrr"), (160, 70, "ggrrr"))]
    lines = post(client, upload(synthetic.shaped(str(tmp_path), tops))).json()["telegram_html"].splitlines()
    i = lines.index("<b>Polish where the wall ends:</b>")
    assert lines[i + 1:i + 3] == ['• left top A, bottom edge: 30" straight, from where the yellow ends', '• middle top A, bottom edge: 30" straight']
    assert not lines[i + 3].startswith("•")


def test_a_splash_cut_at_its_seams_in_the_post(client, tmp_path):
    """Task 71: one line for the seams, then each piece with its own gaps, polish and outlets; no size of its own (Task 76)."""
    body = post(client, upload(synthetic.seam_splash(str(tmp_path)))).json()
    lines = body["telegram_html"].splitlines()
    i = lines.index("<b>Seams:</b> 2: left end | strip, strip | right end")
    heads = [ln for ln in lines[i + 1:] if ln.startswith("<b>Full-height splash")]
    assert heads == [f"<b>Full-height splash, {part} A</b>" for part in ("left end", "strip", "right end")]
    assert lines[lines.index(heads[1]) + 1] == "• Installation gap: top edge: no black line (!)"
    assert any('No black line on 2 walls of 2 pieces. Installation gap added: 1/16", 1/8" or none?' in ln for ln in lines)
    assert '• Outlets: 1, 1 × 4" × 4"; 9" above the counter; centres from its left side: 5"' in lines and "• Polish: right side, top" in lines
    assert not any("No closed outline" in ln for ln in lines) and body["files"][0]["counts"]["CRITICAL"] == 0
    assert tags(body["telegram_html"]) <= {"<b>", "</b>", "<i>", "</i>"}


def test_splashes_range_gap_and_big_overhang_lines_in_the_post(client, tmp_path):
    body = post(client, upload(synthetic.kitchen_splash(str(tmp_path)), synthetic.range_pair(str(tmp_path)),
                               synthetic.wall_gap(str(tmp_path), 0.125), synthetic.kitchen_run(str(tmp_path), front=12.0, name="demo - kitchen big"))).json()
    msg = body["telegram_html"]
    lines = msg.splitlines()
    assert lines.count("<b>Splashes:</b> none in the drawing") == 3
    assert '<b>Splashes:</b> 1 × 4"' in lines                                      # how many, how tall (Task 76)
    assert '<b>Range opening:</b> 30" at the back, 30" in the middle, 30" at the front (a 30" range)' in lines
    assert '<b>Installation gap:</b> 1/8"' in lines
    assert '<b>Overhang over 8":</b> 12" on top D (front)' in lines
    assert not painted.piece_sizes(msg, ['60" top', '40" top', '60" x 4" splash']) and not painted.bare_gaps(msg)
    assert tags(msg) <= {"<b>", "</b>", "<i>", "</i>"}
    many = [dict(f, findings=[dict(id=f"F{k}", rule="R2", severity="WARNING", piece="p", title="w" * 240) for k in range(30)])
            for f in body["files"]]
    cut = svc.telegram_html("s", many)
    assert len(cut) <= 3500 and "more in the full report" in cut                       # findings are cut, these lines stay
    for line in ('<b>Splashes:</b> 1 × 4"', "<b>Range opening:</b>", "<b>Installation gap:</b>", "<b>Overhang over 8\":</b>"):
        assert line in cut


def test_other_file_types_are_ignored(client, tmp_path):
    path = synthetic.vanity(str(tmp_path))
    body = post(client, upload(path, ("setup.exe", b"MZ not a program"), ("plan.pdf", b"%PDF-1.4"))).json()
    assert body["ignored"] == ["setup.exe"]
    assert [f["name"] for f in body["files"]] == [os.path.basename(path)]


def test_a_broken_dxf_is_reported_not_crashed(client):
    body = post(client, upload(("demo - vanity_Exploded View.dxf", b"this is not a drawing"))).json()
    f = body["files"][0]
    assert not f["ok"] and f["error"].startswith("checker failed")
    assert "not checked" in body["telegram_html"]


def test_file_over_the_limit_is_413(client):
    big = b"0" * (svc.MAX_FILE_BYTES + 1)
    r = post(client, upload(("big - vanity_Exploded View.dxf", big)))
    assert r.status_code == 413


def test_request_over_the_limit_is_413(client, monkeypatch):
    monkeypatch.setattr(svc, "MAX_REQUEST_BYTES", 50_000)
    r = post(client, upload(("a.dxf", b"0" * 30_000), ("b.dxf", b"0" * 30_000)))
    assert r.status_code == 413
    # the same without a Content-Length header: the body is counted as it arrives
    boundary = "xBOUNDARYx"
    part = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"a.dxf\"\r\n"
            f"Content-Type: application/octet-stream\r\n\r\n").encode() + b"0" * 60_000 + f"\r\n--{boundary}--\r\n".encode()
    r = client.post("/check", content=iter([part[:20_000], part[20_000:]]),
                    headers={"X-Api-Key": KEY, "Content-Type": f"multipart/form-data; boundary={boundary}"})
    assert r.status_code == 413


def test_each_drawing_is_checked_beside_the_others_of_its_email(client, tmp_path):
    """The other side of a mitered edge: "look in the other drawings of the same email first" (Task 80)."""
    paths = synthetic.island_in_three(str(tmp_path))

    def r10(*some):
        return [[f["title"] for f in x["findings"] if f["rule"] == "R10" and f["severity"] == "WARNING"] for x in post(client, upload(*some)).json()["files"]]
    assert r10(*paths) == [[], [], []]
    assert [len(x) for x in r10(*paths[:2])] == [1, 0] and [len(x) for x in r10(paths[0])] == [2]      # what is in no drawing of the email is asked for


def test_upload_name_keeps_only_the_base_name(client, tmp_path, monkeypatch):
    seen = []
    real = svc.check_dxf

    def spy(dxf, *more):
        seen.append(dxf)
        return real(dxf, *more)

    monkeypatch.setattr(svc, "check_dxf", spy)
    data = open(synthetic.vanity(str(tmp_path)), "rb").read()
    body = post(client, upload(("..\\..\\evil.dxf", data))).json()
    assert body["files"][0]["name"] == "evil.dxf"
    assert seen[0].name == "evil.dxf"
    assert seen[0].parent.parent.name.startswith("tcheck-")     # inside the request's own temp folder
    assert not seen[0].exists()                                 # ... which is gone after the request


@pytest.mark.parametrize("raw,clean", [
    ("..\\..\\evil.dxf", "evil.dxf"), ("../../etc/passwd", "passwd"), ("C:\\Users\\x\\job - bath_Exploded View.dxf", "job - bath_Exploded View.dxf"),
    ("a<b>|c?.dxf", "abc.dxf"), ("...", "file"), ("", "file"), (".hidden.dxf", "hidden.dxf"),
])
def test_safe_name(raw, clean):
    assert svc.safe_name(raw) == clean


def test_telegram_message_stays_short_and_lists_the_worst_first():
    findings = ([dict(rule="R6", severity="INFO", piece="top", title="corners")]
                + [dict(rule="R2", severity="CHECK", piece="top", title=f"check {i}") for i in range(5)]
                + [dict(rule="R1", severity="WARNING", piece="top", title=f"warning {i}") for i in range(5)]
                + [dict(rule="R0", severity="CRITICAL", piece="drawing", title="critical <x>")])
    order = {s: i for i, s in enumerate(tc.SEVERITIES)}
    findings.sort(key=lambda x: order[x["severity"]])                     # as the checker returns them
    findings = [dict(x, id=f"F{n}") for n, x in enumerate(findings, 1)]
    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in tc.SEVERITIES}
    one = dict(name="demo - kitchen_Exploded View.dxf", ok=True, error=None, counts=counts, findings=findings)
    msg = svc.telegram_html("subject", [one])
    lines = msg.splitlines()
    listed = [ln for ln in lines if ln.startswith("•")]
    assert len(listed) == 8
    assert listed[0] == "• F1 [R0 CRITICAL] critical &lt;x&gt;"
    assert [ln.split()[3].rstrip("]") for ln in listed] == ["CRITICAL"] + ["WARNING"] * 5 + ["CHECK"] * 2
    assert "… and 3 more in the full report" in lines
    assert "1 critical, 5 warnings, 5 checks" in msg
    many = svc.telegram_html("s" * 5000, [dict(one, name=f"{i} " + "n" * 300) for i in range(40)])
    assert len(many) <= 3500
    assert tags(many) <= {"<b>", "</b>", "<i>", "</i>"}
    assert svc.CUT_LINE in many and many.endswith("<i>Beta: checked by code only.</i>")


def test_polish_where_the_wall_ends_is_in_the_post(client, tmp_path):
    body = post(client, upload(synthetic.bar_knee_wall(str(tmp_path)))).json()
    f = body["files"][0]
    assert [r["short"] for r in f["polish_returns"]] == ['3"', 'drawn black, 1" if polished?', '1"', '3"']
    lines = body["telegram_html"].splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.startswith(f"<b>{os.path.basename(f['name'])}</b>:"))
    assert lines[i + 1] == "<b>Polish where the wall ends:</b>"
    assert lines[i + 2:i + 6] == ['• top A, left edge, at the top edge: 3"',
                                  '• top A, left edge, at the bottom edge: drawn black, 1" if polished?',
                                  '• top A, right edge, at the bottom edge: 1"',
                                  '• top A, right edge, at the top edge: 3"']
    assert tags(body["telegram_html"]) <= {"<b>", "</b>", "<i>", "</i>"}
    assert "POLISH WHERE THE WALL ENDS" in body["report_txt"]
    plain = post(client, upload(synthetic.vanity(str(tmp_path)))).json()
    assert plain["files"][0]["polish_returns"] == [] and "Polish where the wall ends" not in plain["telegram_html"]


def test_island_overhang_is_in_the_post(client, tmp_path):
    body = post(client, upload(synthetic.island_skewed(str(tmp_path)))).json()
    f = body["files"][0]
    assert f["islands"][0]["piece"] == '70" top'
    lines = body["telegram_html"].splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.startswith(f"<b>{os.path.basename(f['name'])}</b>:"))
    assert lines[i + 1] == ('<b>Island overhang:</b> bottom 1"–1 3/4" (cabinet line not parallel) · right 1 1/2" · '
                            'top 1 1/2" · left 1 1/2"')
    assert tags(body["telegram_html"]) <= {"<b>", "</b>", "<i>", "</i>"}
    assert "ISLAND OVERHANG" in body["report_txt"]
    two = dict(f, name="two islands - kitchen_Exploded View.dxf", islands=[dict(piece='70" <top>', sides=[dict(short="left 1\" & more")])] * 2)
    msg = svc.telegram_html("s", [two])
    assert msg.count('<b>Island overhang, 70" &lt;top&gt;:</b> left 1" &amp; more') == 2      # no name for it: its size tells the two apart


def test_polish_lines_stay_when_the_post_is_cut(tmp_path):
    rets = [dict(piece='60" top', side="left edge", onto="top <edge>", short='3" & more', black=False) for _ in range(6)]
    findings = [dict(id=f"F{k}", rule="R2", severity="WARNING", piece="top", title="w" * 240) for k in range(30)]
    files = [dict(name=f"demo {n} - bar_Exploded View.dxf", ok=True, error=None, counts={"WARNING": 30}, findings=findings,
                  polish_returns=rets) for n in range(4)]
    msg = svc.telegram_html("subject", files)
    assert len(msg) <= 3500 and svc.CUT_LINE in msg                                # even 8 findings do not fit: cut
    lines = msg.splitlines()
    assert lines.count("<b>Polish where the wall ends:</b>") == 4
    assert lines.count('• 60" top, left edge, at the top &lt;edge&gt;: 3" &amp; more') == 24
    assert sum(1 for ln in lines if ln.endswith("30 warnings, 0 checks")) == 4      # every drawing is still named
    assert 0 < sum(1 for ln in lines if re.match(r"• [A-Z]+\d+ ", ln) and "[R2 WARNING]" in ln) < 8
    assert tags(msg) <= {"<b>", "</b>", "<i>", "</i>"}


# ---------------------------------------------------------------------------- /check-json
def as_json_files(*paths_or_pairs):
    return [dict(name=name, content_base64=base64.b64encode(data).decode("ascii"))
            for _, (name, data, _) in upload(*paths_or_pairs)]


def post_json(client, body, key=KEY):
    headers = {"X-Api-Key": key} if key is not None else {}
    return client.post("/check-json", json=body, headers=headers)


def test_check_json_happy_path(client, tmp_path):
    path = synthetic.vanity(str(tmp_path), cabinet_lines=False)
    r = post_json(client, dict(subject="Job <A>", email_text="", thread_id="t", message_id="m",
                               files=as_json_files(path, ("setup.exe", b"MZ"))))
    assert r.status_code == 200, r.text
    body = r.json()
    f = body["files"][0]
    assert f["ok"] and f["name"] == os.path.basename(path)
    assert any(x["rule"] == "R1" and x["severity"] == "CRITICAL" for x in f["findings"])
    assert body["ignored"] == ["setup.exe"]
    assert body["telegram_html"].splitlines()[1] == "Job &lt;A&gt;"


def test_check_json_key_check(client, monkeypatch, tmp_path):
    body = dict(files=as_json_files(synthetic.vanity(str(tmp_path))))
    assert post_json(client, body, key=None).status_code == 401
    assert post_json(client, body, key="wrong").status_code == 401
    monkeypatch.delenv("CHECKER_API_KEY")
    assert post_json(client, body, key=KEY).status_code == 503


def test_check_json_bad_base64_names_the_file(client, tmp_path):
    files = as_json_files(synthetic.vanity(str(tmp_path)))
    files.append(dict(name="..\\photo 2.jpg", content_base64="not*base64"))
    r = post_json(client, dict(files=files))
    assert r.status_code == 400
    assert "photo 2.jpg" in r.json()["detail"]
    for bad in ("QUJD\nREVG", "QUJDRA", "QUJD RA=="):                  # line break, missing padding, space: strict
        r = post_json(client, dict(files=[dict(name="a.dxf", content_base64=bad)]))
        assert r.status_code == 400, bad


def test_check_json_limit_is_on_the_decoded_size(client, monkeypatch):
    monkeypatch.setattr(svc, "MAX_FILE_BYTES", 1000)
    over = as_json_files(("a - vanity_Exploded View.dxf", b"0" * 1001))
    assert post_json(client, dict(files=over)).status_code == 413
    # 999 bytes are 1,332 base64 characters: over the limit encoded, under it decoded, so it is taken
    under = as_json_files(("a - vanity_Exploded View.dxf", b"0" * 999))
    assert len(under[0]["content_base64"]) > 1000
    r = post_json(client, dict(files=under))
    assert r.status_code == 200 and not r.json()["files"][0]["ok"]     # taken, then not readable as a drawing


def test_check_json_request_limit_is_on_the_raw_body(client, monkeypatch):
    monkeypatch.setattr(svc, "MAX_REQUEST_BYTES", 10_000)
    r = post_json(client, dict(files=as_json_files(("a.dxf", b"0" * 8_000))))       # 8 kB decoded, ~10.7 kB as JSON
    assert r.status_code == 413


@pytest.mark.parametrize("body,status", [
    (None, 400), ([], 400), ({"files": []}, 400), ({"files": [{"name": "a.dxf"}]}, 400),
    ({"subject": 5, "files": [{"name": "a.dxf", "content_base64": ""}]}, 400),
])
def test_check_json_rejects_a_bad_body(client, body, status):
    if body is None:
        r = client.post("/check-json", content=b"{not json", headers={"X-Api-Key": KEY, "Content-Type": "application/json"})
    else:
        r = post_json(client, body)
    assert r.status_code == status, r.text


@pytest.mark.parametrize("make", [synthetic.vanity, synthetic.square_corners])
def test_check_and_check_json_give_the_same_answer(client, tmp_path, make):
    path = make(str(tmp_path))
    fields = dict(subject="same", email_text="lip 1/2", thread_id="t-9", message_id="m-9")
    a = post(client, upload(path, ("notes.docx", b"x")), **fields)
    b = post_json(client, dict(fields, files=as_json_files(path, ("notes.docx", b"x"))))
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json()


def test_health_reads_the_build_commit(tmp_path, monkeypatch):
    (tmp_path / "service").mkdir()
    build = tmp_path / "service" / "build.txt"
    monkeypatch.setattr(svc, "ROOT", tmp_path)
    build.write_text("$Format:%H$\n")
    assert svc._build_commit() is None
    build.write_text("0123456789abcdef0123456789abcdef01234567\n")
    assert svc._build_commit() == "0123456789abcdef0123456789abcdef01234567"


# ---------------------------------------------------------------------------- the checker's --json
@pytest.mark.parametrize("make", [synthetic.vanity, synthetic.kitchen_run, synthetic.island, synthetic.square_corners, synthetic.open_outline])
def test_json_matches_the_text_report(tmp_path, make):
    path = make(str(tmp_path))
    text = subprocess.run([sys.executable, CHECKER, path], capture_output=True, text=True, check=True).stdout
    out = subprocess.run([sys.executable, CHECKER, path, "--json"], capture_output=True, text=True, check=True).stdout
    data = __import__("json").loads(out)
    assert text == data["report"] + "\n"
    assert data["version"] == tc.VERSION
    assert set(data["job"]) == {"name", "customer", "area", "type", "type_guessed", "type_from"}
    assert sum(data["counts"].values()) == len(data["findings"])
    # findings in report order
    heads = [ln.strip() for ln in text.split("\nFINDINGS\n", 1)[1].splitlines() if ln.startswith("  [")]
    assert heads == [f"[{f['severity']}] {f['rule']} - {f['piece']}: {f['title']}" for f in data["findings"]]
    assert [p["label"] for p in data["pieces"]] == [p.label for p in tc.run(path)["pieces"]]


def test_version_is_in_the_docstring():
    assert f"(v{tc.VERSION}, beta)" in tc.__doc__


def test_a_fireplace_post_has_the_flat_edge_and_the_eased_polish_and_no_splash_line(client, tmp_path):
    """No area name in the file name: the subject alone (no email text) tells a fireplace job (R8)."""
    path = synthetic.hearth(str(tmp_path), name="demo")
    body = post(client, upload(path), subject="Demo - fireplace").json()
    (f,) = body["files"]
    assert f["job"]["type"] == "fireplace" and f["job"]["type_from"] == "email subject"
    assert f["counts"]["CRITICAL"] == f["counts"]["WARNING"] == f["counts"]["CHECK"] == 0, f["findings"]
    assert f["fireplace_edges"][0]["flat"] == 3.0 and f["fireplace_edges"][0]["eased"] == 84.0
    lines = body["telegram_html"].splitlines()
    assert ('<b>Flat edge and polish:</b> hearth A: flat 1 1/2" at the back of each end; '
            'polish (eased) 84" (left end, front and right end)') in lines
    surround = post(client, upload(synthetic.surround(str(tmp_path))), subject="Demo - surround").json()
    assert ('<b>Polish:</b> surround A: polish 224" (130" outside, 94" round the opening)'
            in surround["telegram_html"].splitlines())
    assert not [ln for ln in lines if ln.startswith("<b>Splashes:</b>")]
    assert "cabinet line" not in body["telegram_html"] and "cabinet line" not in body["report_txt"]
    kitchen = post(client, upload(synthetic.kitchen_run(str(tmp_path))), subject="Demo - fireplace",
                   email_text="She decided not to do the fireplace surround.").json()
    assert kitchen["files"][0]["job"]["type"] == "kitchen" and kitchen["files"][0]["fireplace_edges"] == []
    assert "<b>Splashes:</b> none in the drawing" in kitchen["telegram_html"]


def test_a_raised_bar_gets_one_post_line_and_a_suspected_one_only_its_check(client, tmp_path):
    bar = synthetic.raised_bar(str(tmp_path), name="demo - kitchen")
    body = post(client, upload(bar)).json()
    (f,) = body["files"]
    assert [b["how"] for b in f["raised_bars"]] == ["knee wall beside"] and f["pieces"] == [{"label": '60" top', "kind": "top", "name": "top A"}]
    lines = body["telegram_html"].splitlines()
    assert '<b>Raised bar:</b> top A, on a 6" knee wall drawn beside it; no cabinet line needed' in lines
    assert f["counts"]["CRITICAL"] == 0 and [x["severity"] for x in f["findings"] if x["rule"] == "R1r"] == ["INFO"]
    plain = synthetic.raised_bar(str(tmp_path), beside=False, name="demo - kitchen plain")
    body = post(client, upload(plain)).json()
    assert not [ln for ln in body["telegram_html"].splitlines() if ln.startswith("<b>Raised bar:</b>")]
    assert any("[R1r CHECK]" in ln and "Looks like a raised bar: is it?" in ln for ln in body["telegram_html"].splitlines())


def test_drop_in_sink_and_reveal_on_the_sink_cabinet_lines(client, tmp_path):
    a = synthetic.cutout(str(tmp_path), "dropin", name="demo - bar drop-in")
    b = synthetic.sink_fit(str(tmp_path), box=34, cut=27, lip=None, name="demo - kitchen reveal")
    body = post(client, upload(a, b), email_text="Customer's sink, lip 3/4 inch.").json()
    lines = body["telegram_html"].splitlines()
    assert '<b>Sink cabinet:</b> 30" wide × 21 3/4" deep (top A, drop-in sink, cut-out 18" × 16")' in lines
    assert ('<b>Sink cabinet:</b> 34" wide × 21 3/4" deep (top B, customer\'s sink), sink 28 3/4" '
            '(cut-out + 1/8" reveal + 3/4" lip each side; 5 1/4" spare)') in lines
    fits = [c["fit"] for f in body["files"] for c in f["sink_cabinets"]]
    assert [(x["how"], x["reveal"]) for x in fits] == [("drop-in", 0.0), ("lip in the email", 0.125)]


def test_a_full_height_splash_has_its_own_line_and_no_splashes_line(tmp_path, client):
    """R9 (2026-12-10; Task 45, 2026-12-15: one block per full-height splash: its installation gaps, its polish, its outlets; no size since
    Task 76)."""
    msg = post(client, upload(synthetic.full_height(str(tmp_path)))).json()["telegram_html"]
    assert ('<b>Full-height splash A</b>\n• Installation gap: 1/16" at the sides and along the top; right end: no black line (!); left end: '
            'no black line (!)\n• Polish: ledges; 2 sides 12", from where the red ends') in msg
    assert "Splashes:" not in msg


def test_a_customers_sink_with_no_lip_is_asked_by_name_in_the_post(tmp_path, client, monkeypatch):
    monkeypatch.setenv("TEMPLATER_NAME", "Pat")                          # the checker runs in its own process and reads it
    msg = post(client, upload(synthetic.named_sink(str(tmp_path), text=None))).json()["telegram_html"]
    assert "• A1 [R3 CHECK] Sink: Pat, please advise the sink lip: customer's sink" in msg.splitlines()
