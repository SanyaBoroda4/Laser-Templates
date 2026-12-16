"""Moraware, read only (Task 38): finding the job of the templater's email through the shop's bridge, the fields of its
Details form, the sink rule's backsplash, and the line in the report, the email and the chat. Every answer of the bridge
here is recorded and made up: no test calls the network."""
import base64
import datetime as dt
import json
import os
import sys
import time

import pytest
from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, HERE)

import synthetic  # noqa: E402
import template_check as tc  # noqa: E402
from service import app as svc  # noqa: E402
from service import moraware  # noqa: E402
from service import store as js  # noqa: E402

KEY = "test-key-not-a-secret"
DAY = dt.date(2026, 12, 10)
CFG = dict(url="https://bridge.example", key="", budget=2.0)
PHONE, MAIL = "843-555-0100", "someone@example.com"


def job(job_id, name, created, lst="Leads with Layouts", address=None):
    return dict(job_id=job_id, name=name, created=created, list=lst, address=address)


JOBS = {j["job_id"]: j for j in [
    job(101, "Jane Doe", "2026-11-20", address="12 Example St, Springfield, SC 29000"),
    job(102, "Jane Doe Smith", "2024-06-07"),
    job(201, "Acme Builders", "2026-10-02", address="414 Birch Ave, Springfield, SC 29000"),
    job(202, "Birchwood Homes", "2026-09-30", address="1414 Birchwood Ln, Springfield, SC 29000"),
    job(301, "John Roe", "2026-11-01"),
    job(302, "John Roe", "2026-10-15"),
    job(401, "Ann Poe", "2026-11-03", lst="Dones"),
    job(501, "Bob Loe", "2026-11-12", address="88 Pine Rd, Springfield, SC 29000"),
    job(502, "Bob Loe", "2026-10-20", lst="Jobs"),
    job(601, "Old Client", "2024-03-01", address="5 Elm St, Springfield, SC 29000"),
    job(701, "Two Rooms", "2026-11-25"),
    job(801, "Dana Smithson", "2026-11-05"),
    job(802, "Dana White", "2026-11-06"),
    job(901, "Lee Vance", "2026-01-15", lst="Jobs"),          # 11 months before DAY
    job(902, "Kim Hale", "2025-11-01", lst="Jobs"),           # 13 months before DAY
]}
STRONG = {"jane doe": [101], "john roe": [301, 302], "ann poe": [401], "bob loe": [501, 502], "old client": [601], "two rooms": [701],
          "lee vance": [901], "kim hale": [902]}
WEAK = {"jane doe": [102], "dana smithon": [801, 802]}      # the bridge says "weak" for a slip in the name, or two like names


def details(job_id):
    """A Job Summary form and Details forms, with a phone and a note that must never be kept."""
    def form(room, backsplash, sink="Customer's Sink (Jobsite)"):
        return dict(FormName="x", FormTemplateName="Details", Fields=[
            dict(Name="Room type", Value=room), dict(Name="Sq Ft", Value="46"), dict(Name="Supplier", Value="Stock"),
            dict(Name="Material Name", Value="Made-up White"), dict(Name="Sink Types", Value=sink),
            dict(Name="Sink Installed As", Value="Undermount"), dict(Name="Edge", Value="Eased"),
            dict(Name="Backsplash", Value=backsplash), dict(Name="Notes", Value=f"call {PHONE}"),
            dict(Name="Customer Phone", Value=PHONE), dict(Name="Email", Value=MAIL)])
    summary = dict(FormName="x", FormTemplateName="Job Summary", Fields=[dict(Name="Deposit received", Value="1")])
    if job_id == 701:
        return dict(Forms=[summary, form("Kitchen", "Tile"), form("Master Bath", '4"', "Shop's sink")])
    return dict(Forms=[summary, form("Kitchen", "Tile")])


class FakeBridge:
    """The bridge's four read routes with recorded answers. `down`: every call fails; `slow`: every call takes that long."""

    def __init__(self, down=False, slow=0.0):
        self.down, self.slow, self.calls = down, slow, []

    def _call(self, what):
        self.calls.append(what)
        if self.slow:
            time.sleep(self.slow)
        if self.down:
            raise moraware.Unreachable("HTTP 503")

    def by_name(self, name, limit=10):
        self._call(("name", name))
        key = name.lower()
        rows = [dict(JobId=i, CustomerName=JOBS[i]["name"], LeadUrl=f"https://crm.example/sys/job/{i}",
                     CreationDate="0001-01-01T00:00:00", NameMatchStrength="strong") for i in STRONG.get(key, [])]
        rows += [dict(JobId=i, CustomerName=JOBS[i]["name"], LeadUrl=f"https://crm.example/sys/job/{i}",
                      CreationDate=JOBS[i]["created"] + "T00:00:00", NameMatchStrength="weak") for i in WEAK.get(key, [])]
        return dict(Matches=rows, Ambiguous=False)

    def by_address(self, text, limit=10):
        self._call(("address", text))
        words = text.lower().split()
        rows = [j for j in JOBS.values() if j["address"] and words[-1][:3] in j["address"].lower()]   # loose, as a search is
        return dict(Matches=[dict(JobId=j["job_id"], JobName=j["name"], JobUrl=f"https://crm.example/sys/job/{j['job_id']}",
                                  Account="Shop's Jobs", Salesperson="the shop", List=j["list"], Process=j["list"],
                                  CreationDate=j["created"], Address=j["address"]) for j in rows])

    def overview(self, job_id):
        self._call(("overview", job_id))
        j = JOBS[job_id]
        return dict(JobId=job_id, JobName=j["name"], JobUrl=f"https://crm.example/sys/job/{job_id}", CreationDate=j["created"],
                    Salesperson="the shop", List=j["list"], Process=j["list"], Account=dict(AccountName="Shop's Jobs"),
                    JobAddress=dict(Phones=PHONE, Emails=MAIL), JobContacts=[dict(Name="Someone", Phone=PHONE)])

    def details(self, job_id):
        self._call(("details", job_id))
        return details(job_id)

    def close(self):
        pass


@pytest.fixture
def bridge(monkeypatch):
    fake = FakeBridge()
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    return fake


def look(subject, customers=(), email_text=None, when=DAY, cfg=CFG):
    return moraware.lookup(subject, email_text, customers, when=when, cfg=cfg)


# ---------------------------------------------------------------------------- finding the job
def test_a_strong_name_match_in_leads_with_layouts(bridge):
    r = look("Re: Jane Doe", ["jane doe"])
    assert (r["status"], r["job_id"], r["matched_by"], r["list"], r["created"]) == ("match", 101, ["name"], "Leads with Layouts", "2026-11-20")
    assert r["forms"] == [dict(room="Kitchen", sq_ft="46", supplier="Stock", material="Made-up White", sink_type="Customer's Sink (Jobsite)",
                               sink_installed="Undermount", edge="Eased", backsplash="Tile")]
    assert moraware.line(r) == "Moraware: Jane Doe (Leads with Layouts), backsplash Tile, sink Customer's Sink (Jobsite) Undermount"
    assert moraware.link(r) == "https://crm.example/sys/job/101"
    kept = json.dumps(moraware.stored(r))
    assert PHONE not in kept and MAIL not in kept and "Notes" not in kept and "call" not in kept     # no contact, no note
    assert ("overview", 102) not in bridge.calls                                   # a weak name match is no candidate


def test_an_address_only_match(bridge):
    r = look("414 birch")
    assert (r["status"], r["job_id"], r["matched_by"]) == ("match", 201, ["address"])
    assert ("name", "414 birch") not in bridge.calls                                 # an address is not looked up as a name


def test_a_partial_address_the_last_word_may_be_cut_short(bridge):
    r = look("Re: 12 Exam - kitchen")
    assert (r["status"], r["job_id"]) == ("match", 101)
    assert moraware._address_fits("12 Exam", "12 Example St, Springfield") and not moraware._address_fits("12 Exam", "120 Example St")
    assert not moraware._address_fits("414 Birch", "1414 Birchwood Ln, Springfield")    # the number is a whole word
    assert moraware._address_fits("77 harbourview plantaton", "77 Harbourview Plantation Dr")    # a slip in a long word


def test_two_close_candidates_give_no_match_and_say_so(bridge):
    r = look("John Roe")
    assert (r["status"], r["why"]) == ("none", "two or more close candidates")
    assert moraware.line(r) == ("Moraware: no sure match; candidates: John Roe (Leads with Layouts, 2026-11-01), "
                                "John Roe (Leads with Layouts, 2026-10-15)")
    assert not any(c[0] == "details" for c in bridge.calls)


def test_an_old_job_only_is_no_match(bridge):
    r = look("Old Client")
    assert (r["status"], r["why"]) == ("none", "no job created in the 12 months before the email")
    assert [c["name"] for c in r["candidates"]] == ["Old Client"]


def test_a_job_created_eleven_months_before_the_email_is_found(bridge):
    # the window was 6 months until 2026-12-15; the shop widened it to 12, where most of the misses were
    r = look("Lee Vance")
    assert (r["status"], r["job_id"], r["created"]) == ("match", 901, "2026-01-15")


def test_a_job_created_thirteen_months_before_the_email_is_not(bridge):
    r = look("Kim Hale")
    assert (r["status"], r["why"]) == ("none", "no job created in the 12 months before the email")
    assert not any(c[0] == "details" for c in bridge.calls)


@pytest.mark.parametrize("created,found", [
    ("2025-12-10", True),                      # 365 days before the email: the first day of the window
    ("2025-12-09", False),                     # 366 days
    ("2026-12-17", True),                      # 7 days after: entered late, still counts
    ("2026-12-18", False),                     # 8 days after
])
def test_the_window_is_twelve_months_before_the_email_and_seven_days_after(created, found):
    c = moraware._candidate(1, name="Pat Quill", list="Jobs", created=created)
    c["by"].add("name")
    r = moraware.choose([c], DAY)
    assert (r["status"] == "match") is found
    assert moraware.WINDOW_DAYS == 365 and moraware.AFTER_DAYS == 7


def test_a_weak_answer_counts_when_every_word_of_the_name_fits(bridge):
    r = look("Dana smithon")                                          # one letter short: still Dana Smithson, not Dana White
    assert (r["status"], r["job_id"], r["matched_by"]) == ("match", 801, ["name"])


@pytest.mark.parametrize("query,name,fits", [
    ("Robin larkspur", "Robin Larkspur_personal house", True), ("Dana smithon", "Dana Smithson", True),
    ("Casey morrisson", "Casey Morrison", True), ("Lee jonhson", "Lee Johnson", True), ("Pat q", "Pat Quill", True),
    ("Sam fenwick", "Sam and Robin Fenwick", True), ("Toby harlow", "Toby Carlon", False), ("Morgan pell", "Myers Pell", False),
    ("Quinn", "Quinn Abbot", False),                                   # one name alone: only the bridge's own "strong"
    ("Pat q", "Patrick Quill", False),
])
def test_the_name_check(query, name, fits):
    assert moraware._name_fits(query, name) is fits


def test_a_job_matched_by_the_name_and_the_address_wins(bridge):
    r = look("Bob Loe - 88 Pine")
    assert (r["status"], r["job_id"], r["matched_by"]) == ("match", 501, ["address", "name"])


def test_the_only_match_in_dones_is_used_and_the_line_says_so(bridge):
    r = look("Ann Poe")
    assert (r["status"], r["job_id"], r["note"]) == ("match", 401, "the only match, in Dones")
    assert moraware.line(r).startswith("Moraware: Ann Poe (Dones), the only match, in Dones, backsplash Tile")


def test_a_subject_with_neither_a_name_nor_an_address(bridge):
    r = look("Re: kitchen")
    assert (r["status"], r["why"], bridge.calls) == ("none", "the subject names no customer and no address", [])


def test_the_email_text_gives_the_address_only_when_the_subject_gives_nothing(bridge):
    r = look("Re: kitchen", email_text="Hi, the job at 12 Example St is ready.")
    assert (r["status"], r["job_id"]) == ("match", 101)


def test_each_drawing_gets_the_details_form_of_its_room(bridge):
    r = look("Two Rooms")
    assert len(r["forms"]) == 2
    assert moraware.form_for(r, "kitchen")["backsplash"] == "Tile"
    assert moraware.form_for(r, "master")["backsplash"] == '4"'
    assert moraware.form_for(r, "laundry") is None
    assert moraware.line(r, "master") == "Moraware: Two Rooms (Leads with Layouts), backsplash 4\", sink Shop's sink Undermount"


def test_moraware_down_or_slow_never_holds_up_a_check(monkeypatch):
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: FakeBridge(down=True))
    r = look("Jane Doe")
    assert (r["status"], r["why"]) == ("not reached", "HTTP 503") and moraware.line(r) == "Moraware: not reached"
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: FakeBridge(slow=3.0))
    t0 = time.monotonic()
    r = look("Jane Doe", cfg=dict(CFG, budget=0.3))
    assert r["status"] == "not reached" and r["why"] == "no answer in 0.3 s" and time.monotonic() - t0 < 1.5


def test_off_without_the_bridge_address(monkeypatch):
    monkeypatch.delenv("MORAWARE_BRIDGE_URL", raising=False)
    assert moraware.lookup("Jane Doe") is None and moraware.state() == "off" and moraware.line(None) is None
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "http://bridge.example")             # https only
    assert moraware.state() == "bad address" and moraware.lookup("Jane Doe") is None
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example/")
    assert moraware.state() == "on" and moraware.settings()["url"] == "https://bridge.example"


def test_the_key_goes_in_a_header_and_never_into_the_answer(monkeypatch):
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    monkeypatch.setenv("MORAWARE_BRIDGE_KEY", "made-up-key")
    b = moraware.make_bridge(moraware.settings())
    try:
        assert b.http.headers["X-Api-Key"] == "made-up-key"
    finally:
        b.close()
    assert "made-up-key" not in json.dumps(moraware.settings() | {"key": None})


@pytest.mark.parametrize("said,kind", [
    ("Tile", "tile"), ("tile backsplash", "tile"), ("Tile by others", "tile"), ("None", "tile"), ("No splash", "tile"),
    ('4"', "stone"), ("4 inch", "stone"), ('6" splash', "stone"), ("Full Height", "stone"), ("FH", "stone"), ("Tall", "stone"),
    ('4" splash + tile above', "stone"), ("Stone splash", "stone"), ("Same material", "stone"),
    ("", None), ("TBD", None), ("N/A", None), ("Backsplash", None),
])
def test_each_backsplash_wording(said, kind):
    assert tc.crm_backsplash(said) == kind


# ---------------------------------------------------------------------------- the sink rule takes it (R3w)
KITCHEN = dict(pts=[(0, 0), (96, 0), (96, 60), (70.5, 60), (70.5, 25.5), (0, 25.5)], colors="rrgggg", radius={3: 0.25, 4: 0.5, 5: 0.25},
               boxes=[(20, 0.75, 36, 23.25)])


def kitchen(tmp_path, back, email=None, crm=None):
    os.makedirs(str(tmp_path), exist_ok=True)
    path = synthetic.shaped(str(tmp_path), [dict(KITCHEN, sinks=[(23, back, 30, 16, 1.0)])], (), "demo - kitchen")
    return tc.run(path, email, None, crm)


def r3w(res):
    return [f for f in res["findings"] if "(R3w" in f.title]


def test_moraware_tile_lets_a_sink_5_1_2_from_the_wall_pass(tmp_path):
    res = kitchen(tmp_path, 5.5, crm=dict(backsplash="Tile"))
    assert res["behind"] == ("tile", 'Moraware\'s Details form says "Tile"') and r3w(res) == []
    assert tc.facts(res)["wall"] == dict(behind="tile", how='Moraware\'s Details form says "Tile"')    # the CNC check's A1 too


def test_moraware_stone_keeps_5_3_4(tmp_path):
    (w,) = r3w(kitchen(tmp_path, 5.5, crm=dict(backsplash='4"')))
    assert w.lines[1] == 'A stone splash on the wall (Moraware\'s Details form says "4""): 1 1/4" thick, so the faucet\'s 4 1/2" clear needs 5 3/4".'


def test_the_drawing_and_the_email_come_before_moraware(tmp_path):
    res = kitchen(tmp_path, 5.5, email='4" splash all round', crm=dict(backsplash="Tile"))
    assert res["behind"] == ("stone", 'the email says "4" splash"') and len(r3w(res)) == 1


def test_an_unclear_backsplash_says_moraware_was_read_too(tmp_path):
    (w,) = r3w(kitchen(tmp_path, 5.5, crm=dict(backsplash="TBD")))
    assert w.lines[1].startswith("Nothing in the drawing, the email or Moraware says what goes on the wall: a stone splash 1 1/4\" thick")


def test_without_moraware_the_rule_is_as_before(tmp_path):
    (w,) = r3w(kitchen(tmp_path, 5.5))
    assert w.lines[1].startswith("Nothing in the drawing or the email says what goes on the wall: a stone splash")


def test_the_report_shows_the_line_and_a_bad_crm_file_is_no_input(tmp_path, capsys):
    path = synthetic.shaped(str(tmp_path), [dict(KITCHEN, sinks=[(23, 5.5, 30, 16, 1.0)])], (), "demo - kitchen")
    crm = tmp_path / "crm.json"
    crm.write_text(json.dumps(dict(backsplash="Tile", line="Moraware: Jane Doe (Leads with Layouts), backsplash Tile, sink not given")), encoding="utf-8")
    assert tc.main([path, "--crm", str(crm)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[1] == "  Moraware: Jane Doe (Leads with Layouts), backsplash Tile, sink not given" and "[WARNING]" not in out
    crm.write_text("not json", encoding="utf-8")
    assert tc.main([path, "--crm", str(crm)]) == 0
    assert "Moraware" not in capsys.readouterr().out.splitlines()[1]


# ---------------------------------------------------------------------------- through the service
@pytest.fixture
def service(tmp_path, monkeypatch, bridge):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    return TestClient(svc.app)


def check(client, tmp_path, subject, back=5.5, name="jane doe - kitchen"):
    path = synthetic.shaped(str(tmp_path / "in"), [dict(KITCHEN, sinks=[(23, back, 30, 16, 1.0)])], (), name)
    body = dict(subject=subject, received_at="2026-12-10T15:00:00Z",
                files=[dict(name=os.path.basename(path), content_base64=base64.b64encode(open(path, "rb").read()).decode())])
    r = client.post("/check-json", json=body, headers={"X-Api-Key": KEY})
    assert r.status_code == 200
    return r.json()


def test_the_service_finds_the_job_and_tells_the_chat_the_email_the_report_and_the_job_record(service, tmp_path, bridge):
    os.makedirs(tmp_path / "in", exist_ok=True)
    out = check(service, tmp_path, "Re: Jane Doe")
    line = "Moraware: Jane Doe (Leads with Layouts), backsplash Tile, sink Customer&#x27;s Sink (Jobsite) Undermount"
    assert f'<a href="https://crm.example/sys/job/101">{line}</a>' in out["telegram_html"].replace("Customer's", "Customer&#x27;s")
    assert "Moraware: Jane Doe (Leads with Layouts), backsplash Tile" in out["email"]["text"]
    assert 'href="https://crm.example/sys/job/101"' in out["email"]["html"]
    f = out["files"][0]
    assert f["report"].splitlines()[1].startswith("  Moraware: Jane Doe") and f["sink_walls"][0]["behind"] == "tile"
    assert not [x for x in f["findings"] if "(R3w" in x["title"]]                   # tile: 5 1/2" is enough
    st = js.open_store()
    (name,) = [n for n in st.b.names("templates/") if n.endswith(".json")]
    rec = st.get(name)
    assert (rec["crm"]["job_id"], rec["crm"]["list"], rec["crm"]["forms"][0]["backsplash"]) == (101, "Leads with Layouts", "Tile")
    assert PHONE not in json.dumps(rec) and MAIL not in json.dumps(rec) and rec["crm_at"]
    assert out["moraware"]["status"] == "match" and service.get("/health").json()["moraware"] == "on"


def test_with_moraware_down_the_check_goes_on_and_says_so(service, tmp_path, monkeypatch):
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: FakeBridge(down=True))
    os.makedirs(tmp_path / "in", exist_ok=True)
    out = check(service, tmp_path, "Re: Jane Doe")
    assert "Moraware: not reached" in out["telegram_html"] and out["files"][0]["ok"]
    assert len([x for x in out["files"][0]["findings"] if "(R3w" in x["title"]]) == 1        # a stone splash assumed, as before


def test_off_the_service_is_as_before(tmp_path, monkeypatch):
    monkeypatch.delenv("MORAWARE_BRIDGE_URL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("JOB_STORE", raising=False)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: pytest.fail("no call when off"))
    os.makedirs(tmp_path / "in", exist_ok=True)
    out = check(TestClient(svc.app), tmp_path, "Re: Jane Doe")
    assert "Moraware" not in out["telegram_html"] and "Moraware" not in out["files"][0]["report"] and out["moraware"] is None


# ---------------------------------------------------------------------------------------------------------------------
# Task 52: Moraware threw the bridge's sign-in out ("Your user name was used to log in elsewhere")
# ---------------------------------------------------------------------------------------------------------------------
SESSION_TEXT = "Session Timed Out (Error Id = 1) Your user name was used to log in elsewhere."


class LostOnce(FakeBridge):
    """The bridge's first `lost` calls answer with Moraware's session error."""

    def __init__(self, lost=1):
        super().__init__()
        self.lost = lost

    def _call(self, what):
        super()._call(what)
        if self.lost:
            self.lost -= 1
            raise moraware.SessionLost("Moraware's session was lost (its user signed in elsewhere)")


def test_a_lost_session_is_asked_once_more(monkeypatch):
    fake = LostOnce(lost=1)
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Re: Jane Doe", ["jane doe"])
    assert r["status"] == "match" and r["job_id"] == 101


def test_lost_twice_is_moraware_not_reached(monkeypatch):
    fake = LostOnce(lost=99)
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Re: Jane Doe", ["jane doe"])
    assert r["status"] == "not reached" and "session was lost" in r["why"]
    assert moraware.line(r) == "Moraware: not reached"


def test_the_session_error_text_is_known_in_any_answer():
    class Answer:
        def __init__(self, code, text):
            self.status_code, self.text = code, text

        def json(self):
            return {"error": self.text}
    b = moraware.Bridge.__new__(moraware.Bridge)
    for code in (200, 500):
        with pytest.raises(moraware.SessionLost):
            b._json(Answer(code, SESSION_TEXT))
    assert b._json(Answer(200, "{}")) == {"error": "{}"}
