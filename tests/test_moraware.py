"""Moraware, read only (Task 38; Task 67: the template date decides): finding the job of the templater's email through
the shop's bridge, the fields of its Details form, the sink rule's backsplash, and the line in the report, the email and
the chat. Every answer of the bridge here is recorded and made up: no test calls the network."""
import base64
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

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
DAY = dt.date(2026, 12, 10)                      # a Thursday: the email's day
CFG = dict(url="https://bridge.example", key="", budget=20.0)        # s: the made-up bridge answers at once, but a busy PC can need more than 2 s
PHONE, MAIL = "843-555-0100", "someone@example.com"


def ago(days):
    return (DAY - dt.timedelta(days=days)).isoformat()


def job(job_id, name, created, lst="Leads with Layouts", address=None, templates=()):
    return dict(job_id=job_id, name=name, created=created, list=lst, address=address, templates=list(templates))


JOBS = {j["job_id"]: j for j in [
    job(101, "Jane Doe", "2026-11-20", address="12 Example St, Springfield, SC 29000", templates=[ago(0)]),
    job(102, "Jane Doe Smith", "2024-06-07"),
    job(201, "Acme Builders", "2026-10-02", address="414 Birch Ave, Springfield, SC 29000", templates=[ago(0)]),
    job(202, "Birchwood Homes", "2026-09-30", address="1414 Birchwood Ln, Springfield, SC 29000"),
    job(301, "John Roe", "2026-11-01"),
    job(302, "John Roe", "2026-10-15"),
    job(401, "Ann Poe", "2026-11-03", lst="Dones"),
    job(501, "Bob Loe", "2026-11-12", address="88 Pine Rd, Springfield, SC 29000", templates=[ago(0)]),
    job(502, "Bob Loe", "2026-10-20", lst="Jobs"),
    job(601, "Old Client", "2024-03-01", address="5 Elm St, Springfield, SC 29000"),
    job(701, "Two Rooms", "2026-11-25", templates=[ago(0)]),
    job(801, "Dana Smithson", "2026-11-05", templates=[ago(0)]),
    job(802, "Dana White", "2026-11-06"),
    job(901, "Lee Vance", "2026-01-15", lst="Jobs"),          # 11 months before DAY
    job(902, "Kim Hale", "2025-11-01", lst="Jobs"),           # 13 months before DAY
    # Task 67: the shop's five corrections, with made-up names
    job(1001, "Miles Tanner", "2026-12-03", lst="Jobs", templates=[ago(3), ago(0)]),      # the email says "Marcel tanner"
    job(1002, "Tanner Reyes", "2025-12-12", lst="Jobs"),
    job(1003, "Lauren Tanner", "2025-11-06", lst="Dones"),
    job(1101, "Robin Dennoly", "2026-11-21", lst="Jobs", templates=[ago(0)]),             # the email says "Robin denley"
    job(1102, "Robin Marsh", "2026-11-30", lst="Jobs", templates=[ago(0)]),               # the first name alone: nothing
    job(1103, "Deborah Denley Shower Curbs", "2020-06-20", lst="Dones"),
    job(1201, "Sam Vale_outdoor table", "2026-12-06", lst="Jobs", templates=[ago(1)]),
    job(1202, "Sam Vale_ 14 Example Ct", "2026-02-24", lst="Jobs", templates=["2026-03-05", "2026-03-16"]),
    job(1301, "Cory Mead_personal home", "2026-12-11"),                                   # made the day after the email; no template date
    job(1302, "Cory Mead", "2026-12-09", lst="Jobs", templates=[ago(0)]),
    job(1401, "Hill Homes - 29 Brook Meadow (Outdoor)", "2026-11-28", lst="Jobs", templates=[ago(0)]),
    # two older emails that had found no job at all
    job(1501, "Owen Carlon", "2026-12-08", lst="Jobs", templates=[ago(0)]),               # the email says "Owen harlow"
    job(1502, "Jenna Harlow_ pantry", "2026-11-02", lst="Jobs"),
    job(1601, "Nadia_vanity", "2026-12-01", lst="Jobs", templates=[ago(0)]),              # the email says "Nadia - vanity"
    job(1602, "Benji and Nadia Grove", "2026-10-23", lst="Jobs"),
    # Task 71: an email named by its address alone, one word of it spelt another way
    job(1701, "Dana Frost_77 Harbor Club Villas", "2026-06-20", lst="Jobs", templates=[ago(30), ago(1)]),
    job(1702, "Hal Pine_78 Harbor Club Villas", "2026-11-20", lst="Jobs", templates=[ago(0)]),
    # ... and the CNC programs of a builder, named by the house number
    job(1801, "Marlin - 640 Quarry St", "2026-11-14", lst="Jobs", templates=[ago(5), ago(2)]),
    job(1802, "Marlin - 2750 Slate Rd", "2026-12-05", lst="Jobs"),                          # no template date at all
    job(1803, "KLM_3180 Cove Rd", "2025-03-05", lst="Jobs", templates=[ago(50), ago(3)]),   # 21 months old, still going
    job(1804, "Ray Stone - 720 Heron Walk (Porter)", "2025-11-12", lst="Jobs"),
    job(1805, "Marlin - 345 Garden (Left Side)", "2026-09-30", lst="Jobs", templates=[ago(90)]),
    job(1806, "Marlin - 345 Garden (Right Side)", "2026-09-30", lst="Jobs", templates=[ago(4)]),
    job(1807, "Marlin - 22 Dune Ln", "2020-01-10", lst="Dones"),                            # far too old
    job(1808, "Nora Quill", "2026-11-01", lst="Jobs", templates=[ago(1)]),
    # Task 73: programs named by a first name and a house number; the job is a builder's, at that number
    job(1901, "Sable Homes - 4165 Juniper Loop", "2026-11-10", lst="Jobs"),
    job(1902, "Sable Homes lot 12", "2026-11-10", lst="Jobs", address="7340 Larch Ct, Springfield, SC 29000", templates=[ago(6)]),
    job(1903, "Sable Homes - 5120 Rowan St", "2026-10-01", lst="Jobs", templates=[ago(8)]),
    job(1904, "Tern Point - 5120 Alder Way", "2026-10-20", lst="Jobs", templates=[ago(20)]),        # the same number, templated too
    job(1905, "Sable Homes - 6230 Hazel Dr", "2026-10-01", lst="Jobs", templates=[ago(10)]),
    job(1906, "Tern Point - 6230 Maple Ave", "2025-10-20", lst="Dones", templates=[ago(300)]),      # the same number, long done
    job(1907, "Sable Homes - 8450 Aspen Rd", "2023-02-01", lst="Jobs", templates=[ago(4)]),         # made more than three years ago
]}
INSTALLS = {1901: [ago(-13)]}                        # its install is thirteen days after DAY; no template date at all
STRONG = {"jane doe": [101], "john roe": [301, 302], "ann poe": [401], "bob loe": [501, 502], "old client": [601], "two rooms": [701],
          "lee vance": [901], "kim hale": [902], "robin denley": [1103]}
WEAK = {"jane doe": [102], "dana smithon": [801, 802],     # the bridge says "weak" for a slip in the name, or two like names
        "marcel tanner": [1001, 1002, 1003], "robin denley": [1101, 1102], "sam vale": [1201, 1202], "cory mead": [1301, 1302],
        "owen harlow": [1501, 1502], "nadia": [1601, 1602],
        "marlin 640": [1801], "marlin 2750": [1802], "klm 3180": [1803], "porter 720": [1804], "marlin 345": [1805, 1806], "marlin 22": [1807],
        "marlin": [1801, 1802, 1805, 1806]}
STRONG["nora quill"] = [1808]
ROOMS = {1201: "Outdoor Kitchen", 1202: "Fireplace"}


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
    return dict(Forms=[summary, form(ROOMS.get(job_id, "Kitchen"), "Tile")])


class FakeBridge:
    """The bridge's six read routes with recorded answers. `down`: every call fails; `slow`: every call takes that long;
    `no_calendar`, `no_activities`: that route fails; `mute`: names the name search answers nothing for; `unlisted`:
    jobs the calendar (an index made once a day) does not have yet. `templates`: each job's Template days, to change."""

    def __init__(self, down=False, slow=0.0, no_calendar=False, no_activities=False, mute=(), unlisted=()):
        self.down, self.slow, self.calls = down, slow, []
        self.no_calendar, self.no_activities, self.mute, self.unlisted = no_calendar, no_activities, set(mute), set(unlisted)
        self.templates = {i: list(j["templates"]) for i, j in JOBS.items()}
        self.canceled = {}                           # job -> days of Template activities that were canceled
        self.installs = {i: list(days) for i, days in INSTALLS.items()}

    def _call(self, what):
        self.calls.append(what)
        if self.slow:
            time.sleep(self.slow)
        if self.down:
            raise moraware.Unreachable("HTTP 503")

    def count(self, kind):
        return len([c for c in self.calls if c[0] == kind])

    def by_name(self, name, limit=10):
        self._call(("name", name))
        key = name.lower()
        if key in self.mute:
            return dict(Matches=[], Ambiguous=False)
        rows = [dict(JobId=i, CustomerName=JOBS[i]["name"], LeadUrl=f"https://crm.example/sys/job/{i}",
                     CreationDate="0001-01-01T00:00:00" if i != 1103 else JOBS[i]["created"] + "T00:00:00",
                     NameMatchStrength="strong") for i in STRONG.get(key, [])]
        rows += [dict(JobId=i, CustomerName=JOBS[i]["name"], LeadUrl=f"https://crm.example/sys/job/{i}",
                      CreationDate=JOBS[i]["created"] + "T00:00:00", NameMatchStrength="weak") for i in WEAK.get(key, [])]
        return dict(Matches=rows, Ambiguous=False)

    def by_address(self, text, limit=10):
        self._call(("address", text))
        words = text.lower().split()
        rows = [j for j in JOBS.values() if j["address"] and words[-1][:3] in j["address"].lower()]   # loose, as a search is
        rows += [j for j in JOBS.values() if j["job_id"] > 1700 and all(w in j["name"].lower() for w in words)]     # every word (Task 71)
        return dict(Matches=[dict(JobId=j["job_id"], JobName=j["name"], JobUrl=f"https://crm.example/sys/job/{j['job_id']}",
                                  Account="Shop's Jobs", Salesperson="the shop", List=j["list"], Process=j["list"],
                                  CreationDate=j["created"], Address=j["address"], Zip=(j["address"] or " ").split(" ")[-1]) for j in rows])

    def overview(self, job_id):
        self._call(("overview", job_id))
        j = JOBS[job_id]
        return dict(JobId=job_id, JobName=j["name"], JobUrl=f"https://crm.example/sys/job/{job_id}", CreationDate=j["created"],
                    Salesperson="the shop", List=j["list"], Process=j["list"], Account=dict(AccountName="Shop's Jobs"),
                    JobAddress=dict(Phones=PHONE, Emails=MAIL), JobContacts=[dict(Name="Someone", Phone=PHONE)])

    def details(self, job_id):
        self._call(("details", job_id))
        return details(job_id)

    def calendar(self, first, last, limit=400):
        """The calendar's Template activities of the days asked for, as the bridge's index has them, with a note, an
        assignee, a canceled one and an appointment that must never count or be kept."""
        self._call(("calendar", first.isoformat(), last.isoformat()))
        if self.no_calendar:
            raise moraware.Unreachable("HTTP 500")
        rows = [dict(Date=first.isoformat(), ActivityType="Appointment", IsAppointment=True, AppointmentTitle="SHOP CLOSED", JobId=None)]
        for i, days in sorted(self.templates.items()):
            if i in self.unlisted:
                continue
            for day, kind in [(d, "Complete") for d in days] + [(d, "Canceled") for d in self.canceled.get(i, [])]:
                if first.isoformat() <= day <= last.isoformat():
                    rows.append(dict(Date=day, Time=None, ActivityType="Template", IsAppointment=False, JobId=i, JobName=JOBS[i]["name"],
                                     JobUrl=f"https://crm.example/sys/job/{i}", StatusName=kind, StatusType=kind,
                                     Assignees=["Someone"], Notes=f"gate code 1234, call {PHONE}"))
        return dict(Entries=rows, Total=len(rows), HasMore=False, Degraded=True, DegradedReason="made up", Source="cache")

    def activities(self, job_id):
        """Every activity of one job, live: its dated Templates, one with no date, a canceled one, and other types."""
        self._call(("activities", job_id))
        if self.no_activities:
            raise moraware.Unreachable("HTTP 500")
        rows = [dict(ActivityId=1, Date=None, TypeName="Measure", StatusName="Estimate", StatusType="Active", Notes=f"call {PHONE}"),
                dict(ActivityId=2, Date=None, TypeName="Template", StatusName="Estimate", StatusType="Active", Notes=""),
                dict(ActivityId=3, Date=DAY.isoformat(), TypeName="Quote", StatusName="Complete", StatusType="Complete", Notes="")]
        rows += [dict(ActivityId=10 + k, Date=d, TypeName="Template", StatusName="Complete", StatusType="Complete", AssigneeName="Someone",
                      Notes=f"call {PHONE}") for k, d in enumerate(self.templates.get(job_id, []))]
        rows += [dict(ActivityId=50 + k, Date=d, TypeName="Template", StatusName="Canceled", StatusType="Canceled", Notes="")
                 for k, d in enumerate(self.canceled.get(job_id, []))]
        rows += [dict(ActivityId=70 + k, Date=d, TypeName="Install", StatusName="Scheduled", StatusType="Active", AssigneeName="Someone",
                      Notes=f"call {PHONE}") for k, d in enumerate(self.installs.get(job_id, []))]
        return dict(JobId=job_id, Count=len(rows), Activities=rows, Source="live")

    def close(self):
        pass


@pytest.fixture(autouse=True)
def fresh_calendar():
    moraware._CALENDAR.clear()                       # the calendar is kept for the day: not from one test to the next
    yield
    moraware._CALENDAR.clear()


@pytest.fixture
def bridge(monkeypatch):
    fake = FakeBridge()
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    return fake


def look(subject, customers=(), email_text=None, when=DAY, cfg=CFG, areas=(), seen=None):
    return moraware.lookup(subject, email_text, customers, when=when, cfg=cfg, areas=areas, seen=seen)


# ---------------------------------------------------------------------------- finding the job
def test_a_strong_name_match_with_its_template_on_the_emails_day(bridge):
    r = look("Re: Jane Doe", ["jane doe"])
    assert (r["status"], r["strength"], r["job_id"], r["matched_by"], r["list"], r["created"]) == (
        "match", "sure", 101, ["name"], "Leads with Layouts", "2026-11-20")
    assert (r["template"], r["email_day"]) == ("2026-12-10", "2026-12-10")
    assert r["forms"] == [dict(room="Kitchen", sq_ft="46", supplier="Stock", material="Made-up White", sink_type="Customer's Sink (Jobsite)",
                               sink_installed="Undermount", edge="Eased", backsplash="Tile")]
    assert moraware.line(r) == ("Moraware: Jane Doe (Leads with Layouts), template Dec 10 (the email's day), backsplash Tile, "
                                "sink Customer's Sink (Jobsite) Undermount")
    assert moraware.link(r) == "https://crm.example/sys/job/101" and moraware.unsure(r) is None
    kept = json.dumps(moraware.stored(r))
    assert PHONE not in kept and MAIL not in kept and "Notes" not in kept and "call" not in kept     # no contact, no note
    assert "Someone" not in kept and "gate" not in kept                              # no assignee, nothing of the calendar's notes
    assert ("overview", 102) not in bridge.calls and ("activities", 102) not in bridge.calls    # a job of 2024 is not read


def test_an_address_only_match(bridge):
    r = look("414 birch")
    assert (r["status"], r["strength"], r["job_id"], r["matched_by"]) == ("match", "sure", 201, ["address"])
    assert ("name", "414 birch") not in bridge.calls                                 # an address is not looked up as a name


def test_a_partial_address_the_last_word_may_be_cut_short(bridge):
    r = look("Re: 12 Exam - kitchen")
    assert (r["status"], r["job_id"]) == ("match", 101)
    assert moraware.address_kind("12 Exam", "12 Example St, Springfield") == "address" and moraware.address_kind("12 Exam", "120 Example St") is None
    assert moraware.address_kind("414 Birch", "1414 Birchwood Ln, Springfield") is None    # the number is a whole word
    assert moraware.address_kind("77 harbourview plantaton", "77 Harbourview Plantation Dr") == "address"    # a slip in a long word


def test_two_close_candidates_give_no_match_and_say_so(bridge):
    r = look("John Roe")
    assert (r["status"], r["why"]) == ("none", "two or more close candidates")
    assert moraware.line(r) == ("Moraware: no sure match; candidates: John Roe (Leads with Layouts, no template date), "
                                "John Roe (Leads with Layouts, no template date)")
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
    ("Sam fenwick", "Sam and Robin Fenwick", True), ("Toby harlow", "Toby Carlon", False), ("Morgan pell", "Milo Pell", False),
    ("Quinn", "Quinn Abbot", False),                                   # one name alone: only the bridge's own "strong"
    ("Pat q", "Patrick Quill", False),
])
def test_the_name_check(query, name, fits):
    assert moraware._name_fits(query, name) is fits


def test_a_job_matched_by_the_name_and_the_address_wins(bridge):
    r = look("Bob Loe - 88 Pine")
    assert (r["status"], r["job_id"], r["matched_by"]) == ("match", 501, ["address", "name"])
    bridge.templates[502] = [ago(0)]                                   # the other Bob Loe was templated that day too:
    moraware._CALENDAR.clear()
    r = look("Bob Loe - 88 Pine")                                      # the one that fits both ways still wins
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 501)


def test_the_only_match_in_dones_is_named_but_not_sure_without_a_template_date(bridge):
    r = look("Ann Poe")
    assert (r["status"], r["strength"], r["job_id"], r["note"]) == ("match", "weak", 401, "the only match, in Dones")
    assert moraware.line(r) == "Moraware: job not sure: Ann Poe (Dones), it has no template date; nothing is taken from it"
    bridge.templates[401] = [ago(1)]
    moraware._CALENDAR.clear()
    r = look("Ann Poe")                                                # templated the day before the email: the job, whatever its list
    assert (r["status"], r["strength"], r["job_id"], r["note"]) == ("match", "sure", 401, None)
    assert moraware.line(r).startswith("Moraware: Ann Poe (Dones), template Dec 9 (the day before the email), backsplash Tile")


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
    assert moraware.line(r, "master") == ("Moraware: Two Rooms (Leads with Layouts), template Dec 10 (the email's day), "
                                          "backsplash 4\", sink Shop's sink Undermount")


@pytest.mark.parametrize("area", [None, "laundry"])
def test_with_a_form_for_each_room_and_no_room_told_the_line_names_them(bridge, area):
    """An email with three drawings said "backsplash not given" while the kitchen's own row counted with the "Tall" of its form (Task 84)."""
    said = moraware.line(look("Two Rooms"), area)
    assert said.endswith("backsplash Tile (Kitchen), 4\" (Master Bath), sink Customer's Sink (Jobsite) Undermount (Kitchen), "
                         "Shop's sink Undermount (Master Bath)") and "not given" not in said


@pytest.mark.parametrize("splashes, said", [
    (("Tile", "Tile", "Tile"), "backsplash Tile, "), (("Tall", "", None), "backsplash Tall (Kitchen), "), ((None, "", None), "backsplash not given, "),
    (("Tall", '4"', '4"'), 'backsplash Tall (Kitchen), 4" (Bath, Bar), '), (("Tall", None, "Tall"), "backsplash Tall (Kitchen, Bar), ")])
def test_a_value_stands_once_and_is_called_not_given_only_when_no_form_has_it(bridge, splashes, said):
    forms = [dict(room=r, backsplash=b, sink_type="N/A", sink_installed="") for r, b in zip(("Kitchen", "Bath", "Bar"), splashes)]
    assert f"{said}sink N/A" in moraware.line(dict(look("Two Rooms"), forms=forms))
    assert "(" not in moraware.by_room([dict(f, room="") for f in forms], lambda f: f["backsplash"] or "Tall")     # a form with no room on it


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


# ---------------------------------------------------------------------------- Task 67: the template date decides
def test_a_match_with_no_template_date_is_not_sure_and_passes_nothing_on(bridge):
    """The shop, 2026-12-17: "i am afraid that agent will match to wrong job from moraware and the mistake will be carried
    over". A job the old rules name, with no template date near the email: named, never used."""
    r = look("Lee Vance")
    assert (r["status"], r["strength"], r["job_id"], r["why"]) == ("match", "weak", 901, "no template date near the email")
    assert (r["forms"], r["account"], r["salesperson"]) == ([], None, None)          # no form, no account, no salesperson
    assert not any(c[0] == "details" for c in bridge.calls)                           # its forms are not even read
    assert moraware.line(r) == "Moraware: job not sure: Lee Vance (Jobs), it has no template date; nothing is taken from it"
    assert moraware.unsure(r) == "it has no template date" and moraware.form_for(r, "kitchen") is None
    assert moraware.link(r) == "https://crm.example/sys/job/901"                      # the link stays: the shop can look
    kept = moraware.stored(r)
    assert (kept["strength"], kept["forms"], kept["template"], kept["template_read"]) == ("weak", [], None, True)
    assert "salesperson" in kept and kept["salesperson"] is None


@pytest.mark.parametrize("days,strength,words", [
    (0, "sure", "template Dec 10 (the email's day)"), (1, "sure", "template Dec 9 (the day before the email)"),
    (3, "sure", "template Dec 7 (3 days before the email)"),              # a Friday's template sent on Monday
    (4, "sure", "template Dec 6 (4 days before the email)"),              # and one day more, for a Monday off
    (5, "weak", "its template is dated Dec 5 (5 days before the email)"),
    (-1, "weak", "its template is dated Dec 11 (the day after the email)"),     # none of the shop's 49 was dated after its email
    (-30, "weak", "its template is dated Jan 9, 2027 (30 days after the email)"),
])
def test_a_template_counts_on_the_emails_day_and_up_to_four_days_before(bridge, days, strength, words):
    bridge.templates[901] = [ago(days)]
    r = look("Lee Vance")
    assert (r["status"], r["strength"], r["job_id"], r["template"]) == ("match", strength, 901, ago(days))
    assert words in moraware.line(r)
    assert moraware.TEMPLATE_DAYS == 4 and moraware.PART_DAYS == 1


@pytest.mark.parametrize("days,strength", [(0, "sure"), (6, "sure"), (14, "sure"), (15, "weak"), (-1, "weak")])
def test_a_cnc_program_by_its_own_name_counts_a_template_up_to_two_weeks_before_it(bridge, days, strength):
    """Task 70: a CNC program that cuts no piece of a stored template is looked up by its own name; the program comes
    some days after the template (a day for half of them, 6 days for 95%), so a template on the day it was saved or in
    the PROGRAM_DAYS before supports the job by the whole name. No calendar is read for it."""
    bridge.templates[901] = [ago(days)]
    r = look_program("Lee Vance")
    assert (r["status"], r["strength"], r["job_id"]) == ("match", strength, 901)
    assert moraware.PROGRAM_DAYS == 14 and bridge.count("calendar") == 0


def test_a_cnc_program_by_its_own_name_is_never_decided_by_a_part_of_a_name(bridge):
    """For an email a job by the last name templated that day is sure (Task 67); a program's name gives no such day."""
    assert look("Marcel tanner")["strength"] == "sure"
    r = look_program("Marcel tanner")
    assert r["status"] != "match" or r["strength"] == "weak"
    assert look_program("Jane Doe")["strength"] == "sure"                # by the whole name, templated on the day


def look_program(name, when=DAY):
    return moraware.lookup(name, None, [], when=when, cfg=CFG, window=moraware.PROGRAM_DAYS)


def test_of_two_jobs_by_the_name_the_one_with_the_template_date(bridge):
    """The shop's correction: two jobs by the customer's name; the old rules took the only one in "Leads with Layouts",
    made the day after the email, with no template date at all; the right one was templated on the email's day."""
    seen = {}
    r = look("Cory mead", ["cory mead"], areas=["kitchen"], seen=seen)
    assert (r["status"], r["strength"], r["job_id"], r["list"], r["template"]) == ("match", "sure", 1302, "Jobs", "2026-12-10")
    assert ("activities", 1301) in bridge.calls and ("activities", 1302) in bridge.calls       # both read, live
    by_id = {c["job_id"]: c for c in seen["cands"]}
    assert (by_id[1301]["templates"], by_id[1301]["support"], by_id[1302]["support"]) == ([], None, "2026-12-10")
    weak = moraware.choose([dict(moraware._candidate(i, name=JOBS[i]["name"], list=JOBS[i]["list"], created=JOBS[i]["created"]), by={"name"})
                            for i in (1301, 1302)], DAY)
    assert weak["job"]["job_id"] == 1301                               # what the rules of Task 38 alone would take


def test_a_job_is_found_by_the_last_name_and_its_template_date(bridge):
    """The shop: "by last name and latest job created agent could have found it". The templater wrote another first
    name; the job by that last name was templated on the email's day."""
    r = look("Marcel tanner full height splash", ["marcel tanner"], areas=["full height"])
    assert (r["status"], r["strength"], r["job_id"], r["matched_by"], r["said"], r["template"]) == (
        "match", "sure", 1001, ["last name"], "Marcel tanner", "2026-12-10")
    assert moraware.line(r) == ('Moraware: Miles Tanner (Jobs), found by its template date (the email says "Marcel tanner"), '
                                "template Dec 10 (the email's day), backsplash Tile, sink Customer's Sink (Jobsite) Undermount")
    assert ("activities", 1002) not in bridge.calls and ("activities", 1003) not in bridge.calls   # not on the calendar: not read
    r = look("Marcel tanner", when=DAY - dt.timedelta(days=3))         # his first email of that job, three days earlier
    assert (r["job_id"], r["template"]) == (1001, "2026-12-07")


def test_the_calendar_finds_a_job_the_name_search_does_not(monkeypatch):
    """The shop: "open a calendar with the date ... and see if any jobs that are on calendar with template event"."""
    fake = FakeBridge(mute={"marcel tanner"})
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Marcel tanner")
    assert (r["status"], r["strength"], r["job_id"], r["matched_by"], r["found"], r["list"]) == (
        "match", "sure", 1001, ["last name"], "calendar", "Jobs")
    assert fake.count("calendar") == 1 and ("activities", 1001) in fake.calls         # found on the calendar, then read live


def test_without_the_calendar_the_newest_jobs_by_the_last_name_are_read(monkeypatch):
    fake = FakeBridge(no_calendar=True)
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Marcel tanner")
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 1001)
    assert [c for c in fake.calls if c[0] == "activities"] == [("activities", 1001), ("activities", 1002)]     # the newest two, no more
    fake = FakeBridge(unlisted={1001})                                 # booked that morning: the bridge's index has it tomorrow
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    moraware._CALENDAR.clear()
    assert look("Marcel tanner")["job_id"] == 1001


def test_a_last_name_spelt_close_with_the_same_first_name(bridge):
    """The shop: "last name is a little bit of different but look at least agent could have shortlist this job ... and
    then check if date of planned template per moraware are same or close". The bridge's "strong" answer is a job of
    2020 with that last name; the job itself is spelt another way and was templated on the email's day."""
    r = look("Robin denley", ["robin denley"], areas=["kitchen"])
    assert (r["status"], r["strength"], r["job_id"], r["matched_by"], r["said"]) == ("match", "sure", 1101, ["close name"], "Robin denley")
    assert 'found by its template date (the email says "Robin denley")' in moraware.line(r)
    assert ("activities", 1102) not in bridge.calls                    # the first name alone ties no job to the email


@pytest.mark.parametrize("query,name,kind", [
    ("Marcel tanner", "Miles Tanner", "last name"), ("Marcel tanner", "Miles Tanner_12 Example St", "last name"),
    ("Marcel tanner", "Miles Tanners", None),                          # the last name alone: letter for letter
    ("Marcel brook", "Hill Homes - 29 Brook Meadow (Outdoor)", None),  # a street is no one's last name
    ("Marcel tanner", "Hill Homes_14 Tanner Creek Rd", None),
    ("Robin denley", "Robin Dennoly", "close name"), ("Robin denley", "Rob Dennoly", None), ("Robin denley", "Robin Marsh", None),
    ("Robin hanway", "Robin Hanley", "close name"),                    # two slips
    ("Owen harlow", "Owen Carlon", "close name"),                      # two slips, one of them the first letter
    ("Robin denley", "Robin Stanley", None),
    ("Pat q", "Pat Quill", "name"), ("Pat lee", "Dana Lee", None),      # under 4 letters: no last name
    ("Pat house", "Hill House", None), ("Pat kitchen", "Dana Kitchen", None),      # no one's last name
    ("Quinn", "Quinn Abbot", None), ("Marcel tanner", None, None),
])
def test_how_a_name_fits_in_part(query, name, kind):
    assert moraware.name_kind(query, name) == kind


def test_names_that_sound_alike():
    assert moraware._soundex("denley") == moraware._soundex("Dennoly") == "D540"
    assert moraware._distance("denley", "dennoly") == 3 and moraware._alike("denley", "dennoly")     # three slips, the same sound
    assert moraware._alike("hanway", "hanley") and not moraware._alike("denley", "stanley")
    assert not moraware._alike("hale", "hall")                         # short names: only the name check's own one slip
    assert moraware._alike("harlow", "carlon") and moraware._distance("harlow", "carlon") == 2      # the first letter may be the slip
    assert not moraware._alike("harlow", "barton")


def test_a_last_name_two_slips_off_with_the_same_first_name_and_a_template_that_day(bridge):
    """An older email that had found no job: the templater wrote a last name that only sounds like the job's. The name
    search gives that job as "weak", and a job by his last name with another first name; only the first was templated
    on the email's day."""
    r = look("Owen harlow", ["owen harlow"], areas=["kitchen"])
    assert (r["status"], r["strength"], r["job_id"], r["matched_by"], r["said"]) == ("match", "sure", 1501, ["close name"], "Owen harlow")
    assert moraware.line(r).startswith('Moraware: Owen Carlon (Jobs), found by its template date (the email says "Owen harlow"), template Dec 10')


def test_one_name_and_the_room_word_in_the_jobs_name(bridge):
    """An older email that had found no job: the subject names the customer by one name and the room, and the job is named
    by both. One name alone ties no job to an email; with the room in the job's name and a template that day it does."""
    r = look("Nadia - vanity", ["nadia"], areas=["vanity"])
    assert (r["status"], r["strength"], r["job_id"], r["matched_by"], r["said"]) == ("match", "sure", 1601, ["name and room"], "Nadia")
    assert moraware.line(r).startswith('Moraware: Nadia_vanity (Jobs), found by its template date (the email says "Nadia"), template Dec 10')
    assert look("Nadia", ["nadia"])["status"] == "none"               # no room named in the email: one name is not enough
    assert look("Nadia - kitchen", ["nadia"], areas=["kitchen"])["status"] == "none"      # another room than the job's name says
    bridge.templates[1601] = [ago(2)]                                  # and its template must be on the day or the day before
    moraware._CALENDAR.clear()
    assert look("Nadia - vanity", ["nadia"], areas=["vanity"])["status"] == "none"
    kinds, said = moraware._evidence("Nadia_vanity", ["Nadia"], [], moraware.area_words(["vanity"]))
    assert (kinds, said) == ({"name and room"}, "Nadia")
    assert moraware._evidence("Benji and Nadia Grove", ["Nadia"], [], moraware.area_words(["vanity"])) == (set(), None)


def test_a_like_name_never_beats_a_job_by_the_whole_name_that_has_no_template_date(bridge):
    """Never a silent guess: the email says "Lee vance"; that job is there with no template date, and another Vance was
    templated that day. No job, and the line names both with their template dates."""
    JOBS[903] = job(903, "Morgan Vance", "2026-12-01", lst="Jobs")
    WEAK["lee vance"] = [903]
    try:
        bridge.templates[903] = [ago(0)]
        r = look("Lee vance")
        assert (r["status"], r["why"]) == ("none", "a job by the name has no template date near the email, and a job with a like name has one")
        assert moraware.line(r) == ("Moraware: no sure match; candidates: Lee Vance (Jobs, no template date), "
                                    "Morgan Vance (Jobs, template Dec 10)")
        assert not any(c[0] == "details" for c in bridge.calls)
    finally:
        del JOBS[903], WEAK["lee vance"]


def test_a_like_name_needs_its_template_on_the_day_or_the_day_before(bridge):
    bridge.templates[1001] = [ago(2)]
    r = look("Marcel tanner")                                          # two days before: not enough for a name that fits in part
    assert (r["status"], r["why"]) == ("none", "only a job with a like name was templated near the email, and not on its day or the day before")
    assert moraware.line(r) == "Moraware: no sure match; candidates: Miles Tanner (Jobs, template Dec 8)"     # named, never taken
    assert not any(c[0] == "details" for c in bridge.calls)
    bridge.templates[1001] = [ago(1)]
    moraware._CALENDAR.clear()
    r = look("Marcel tanner")
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 1001)


def test_a_street_in_a_jobs_name_is_no_last_name(bridge):
    r = look("Marcel brook")                                           # "Hill Homes - 29 Brook Meadow (Outdoor)" was templated that day
    assert (r["status"], r["why"]) == ("none", "no job found by the name or the address")


def test_the_room_word_of_the_drawing_breaks_a_tie(bridge):
    """The shop: "in [the] DXF file name there is a "table" ... one of them will [be] this ... with also "table" in the
    name". Two jobs by the name, both templated near the email."""
    r = look("Sam vale", ["sam vale"], areas=["table"])                # as it was: only the table job has a template date near
    assert (r["status"], r["strength"], r["job_id"], r["template"]) == ("match", "sure", 1201, "2026-12-09")
    bridge.templates[1202] = [ago(1)]                                  # both templated the day before
    moraware._CALENDAR.clear()
    r = look("Sam vale", ["sam vale"], areas=["table"])
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 1201)       # "table" is in its name
    assert not any(c[0] == "details" and c[1] == 1202 for c in bridge.calls)           # the name said it: no form read for it
    moraware._CALENDAR.clear()
    r = look("Sam vale", ["sam vale"], areas=["hearth"])
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 1202)       # its Details form is a Fireplace
    assert moraware.area_words(["hearth"], "Sam vale") == {"hearth", "fireplace"}
    assert moraware.area_words(["table"], "Re: Sam vale outdoor") == {"table", "outdoor"}


def test_two_templated_jobs_that_tie_give_no_match_with_their_template_dates(bridge):
    bridge.templates[1202] = [ago(1)]
    r = look("Sam vale", ["sam vale"], areas=["laundry"])              # a laundry: neither job's name nor its form says so
    assert (r["status"], r["why"]) == ("none", "two or more jobs have a template date near the email")
    assert moraware.line(r) == ("Moraware: no sure match; candidates: Sam Vale_outdoor table (Jobs, template Dec 9), "
                                "Sam Vale_ 14 Example Ct (Jobs, template Dec 9)")
    assert bridge.count("details") == 2                                # the forms of the two that tie were read for the room
    r = look("Sam vale", ["sam vale"])                                 # an email that names no room: no form is read, the same answer
    assert r["status"] == "none" and bridge.count("details") == 2
    bridge.templates[1202] = [ago(0)]                                  # one of them on the email's own day: that one
    moraware._CALENDAR.clear()
    r = look("Sam vale", ["sam vale"], areas=["laundry"])
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 1202)
    r = look("Sam vale", ["sam vale"], areas=["kitchen"])              # but a room word outweighs the day: 1201's form is an Outdoor Kitchen
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 1201)


def test_only_dated_templates_that_were_not_canceled_count(bridge):
    answer = dict(Activities=[dict(Date="2026-12-10", TypeName="Template", StatusType="Canceled"),
                              dict(Date=None, TypeName="Template", StatusType="Active"),
                              dict(Date="2026-12-09", TypeName="Template", StatusName="Estimate", StatusType="Active"),    # a planned one counts
                              dict(Date="2026-12-08", TypeName="Measure", StatusType="Complete"),
                              dict(Date="2026-12-07T00:00:00", TypeName="template", StatusType="Complete"),
                              dict(Date="0001-01-01", TypeName="Template", StatusType="Complete")])
    assert moraware.template_days(answer) == [dt.date(2026, 12, 7), dt.date(2026, 12, 9)]
    assert moraware.template_days(None) == [] and moraware.template_days({}) == []
    bridge.canceled[901] = [ago(0)]                                    # a template that was canceled supports no job
    r = look("Lee Vance")
    assert (r["strength"], r["template"]) == ("weak", None)


def test_the_calendar_is_read_once_a_day_for_each_window(bridge, monkeypatch):
    look("Re: Jane Doe")
    look("Dana smithon")
    assert bridge.count("calendar") == 1                               # the same days: one read
    assert [c for c in bridge.calls if c[0] == "calendar"] == [("calendar", "2026-12-06", "2026-12-10")]
    look("Re: Jane Doe", when=DAY + dt.timedelta(days=1))
    assert bridge.count("calendar") == 2                               # another email day: its own window
    monkeypatch.setattr(moraware, "today", lambda: dt.date(2031, 1, 1))
    look("Re: Jane Doe")
    assert bridge.count("calendar") == 3                               # a new day at the shop: read again
    assert len(moraware._CALENDAR) <= moraware.CALENDAR_KEEP


def test_with_the_calendar_down_the_jobs_own_activities_still_decide(monkeypatch):
    fake = FakeBridge(no_calendar=True)
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Re: Jane Doe")
    assert (r["status"], r["strength"], r["job_id"], r["template"]) == ("match", "sure", 101, "2026-12-10")
    assert fake.count("calendar") == 1 and not moraware._CALENDAR      # a failed read is not kept


def test_with_the_activities_down_the_calendar_stands_in(monkeypatch):
    fake = FakeBridge(no_activities=True)
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Re: Jane Doe")
    assert (r["status"], r["strength"], r["job_id"], r["template"]) == ("match", "sure", 101, "2026-12-10")
    r = look("Lee Vance")                                              # neither says a template date: not sure, and it says why
    assert (r["status"], r["strength"]) == ("match", "weak")
    assert moraware.line(r) == "Moraware: job not sure: Lee Vance (Jobs), its template date was not read; nothing is taken from it"


def test_a_template_the_calendar_does_not_have_yet_is_read_from_the_job(monkeypatch):
    fake = FakeBridge(unlisted={101})                                  # booked that morning: the index is made once a day
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Re: Jane Doe")
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 101)


def test_a_date_the_calendar_still_shows_but_the_job_no_longer_has_does_not_count(bridge):
    bridge.templates[901] = [ago(0)]
    look("Re: Jane Doe")                                               # the calendar is read and kept, with Lee Vance on it
    bridge.templates[901] = [ago(-7)]                                  # then his template is moved to next week
    r = look("Lee Vance")
    assert (r["strength"], r["template"]) == ("weak", "2026-12-17")    # the job's own activities, live, decide


def test_an_old_job_templated_on_the_emails_day_is_the_job(bridge):
    bridge.templates[601] = [ago(0)]                                   # created in 2024: a new piece for an old customer
    r = look("Old Client")
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 601)


def test_the_shops_day_of_an_email_sent_in_the_evening(monkeypatch):
    monkeypatch.delenv("CNC_TZ", raising=False)
    assert moraware.shop_day("2026-12-11T01:30:00Z") == dt.date(2026, 12, 10)       # 8:30 pm at the shop: still the 10th
    assert moraware.shop_day("2026-12-10T15:00:00Z") == dt.date(2026, 12, 10)
    assert moraware.shop_day("2026-12-10T23:30:00") == dt.date(2026, 12, 10)        # no zone: as it stands
    assert moraware.shop_day("") is None and moraware.shop_day(None) is None and moraware.shop_day("yesterday") is None
    assert svc.email_day(dict(received_at="1796952600000")) == dt.date(2026, 12, 10)      # milliseconds, as the job record takes them
    assert svc.email_day(dict(received_at=None)) is None
    monkeypatch.setenv("CNC_TZ", "America/Los_Angeles")
    assert moraware.shop_day("2026-12-11T07:30:00Z") == dt.date(2026, 12, 10)


def test_what_the_lookup_saw_is_given_to_a_test_of_the_match(bridge):
    seen = {}
    r = look("Bob Loe - 88 Pine", ["bob loe"], seen=seen)
    assert r["job_id"] == 501 and seen["names"] == ["Bob Loe"] and seen["addresses"] == ["88 Pine"]
    assert [(c["job_id"], c["by"], c["support"]) for c in seen["cands"]] == [(501, ["address", "name"], "2026-12-10"), (502, ["name"], None)]
    assert {j["job_id"] for j in seen["calendar"]} >= {101, 501, 1001} and all(set(j) == {"job_id", "name", "days"} for j in seen["calendar"])
    text = json.dumps(seen)
    assert PHONE not in text and "gate" not in text and "Someone" not in text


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


def test_moraware_tile_lets_a_sink_5_1_4_from_the_wall_pass(tmp_path):
    res = kitchen(tmp_path, 5.25, crm=dict(backsplash="Tile"))
    assert res["behind"] == ("tile", 'Moraware\'s Details form says "Tile"') and r3w(res) == []
    assert tc.facts(res)["wall"] == dict(behind="tile", how='Moraware\'s Details form says "Tile"')    # the CNC check's A1 too


def test_moraware_stone_keeps_5_1_2(tmp_path):
    (w,) = r3w(kitchen(tmp_path, 5.25, crm=dict(backsplash='4"')))
    assert w.lines[1] == 'A stone splash on the wall (Moraware\'s Details form says "4""), 1 1/4" thick: at least 5 1/2", so that the faucet fits.'


def test_the_drawing_and_the_email_come_before_moraware(tmp_path):
    res = kitchen(tmp_path, 5.25, email='4" splash all round', crm=dict(backsplash="Tile"))
    assert res["behind"] == ("stone", 'the email says "4" splash"') and len(r3w(res)) == 1


def test_an_unclear_backsplash_says_moraware_was_read_too(tmp_path):
    (w,) = r3w(kitchen(tmp_path, 5.25, crm=dict(backsplash="TBD")))
    assert w.lines[1].startswith("Nothing in the drawing, the email or Moraware says what goes on the wall: a stone splash 1 1/4\" thick")


def test_a_job_that_is_not_sure_gives_the_sink_rule_nothing_and_the_rule_says_so(tmp_path):
    """Task 67: even a backsplash that came along is not used when the job is not sure."""
    res = kitchen(tmp_path, 5.25, crm=dict(backsplash="Tile", unsure="it has no template date"))
    (w,) = r3w(res)
    assert w.lines[1].startswith("Nothing in the drawing or the email says what goes on the wall, and the Moraware job is not sure, "
                                 "so its form is not used: a stone splash 1 1/4\" thick is assumed, so 5 1/2\".")
    assert res["behind"][0] is None and tc.facts(res)["wall"]["behind"] is None       # and the CNC check's A1 gets no wall from it
    assert kitchen(tmp_path / "2", 5.25, email="tile backsplash", crm=dict(unsure="it has no template date"))["behind"][0] == "tile"


def test_without_moraware_the_rule_is_as_before(tmp_path):
    (w,) = r3w(kitchen(tmp_path, 5.25))
    assert w.lines[1].startswith("Nothing in the drawing or the email says what goes on the wall: a stone splash")


@pytest.mark.parametrize("forms, strength, alarm", [
    ([dict(room="Kitchen", sink_type="Customer's Sink (Jobsite)", sink_installed="Farmhouse")], "sure", False),
    ([dict(room="Kitchen", sink_type="Customer's Sink (Jobsite)", sink_installed="Undermount")], "sure", True),
    ([dict(room="Kitchen", sink_type="Customer's Sink (Jobsite)", sink_installed="Farmhouse")], "weak", True),
    ([dict(room="Bar", sink_type="Farmhouse"), dict(room="Kitchen", sink_type="Customer's Sink (Jobsite)")], "sure", True)])
def test_the_forms_sink_goes_all_the_way_to_the_list_and_to_the_photos(tmp_path, forms, strength, alarm):
    """Task 85: a farmhouse sink stands on its base, so its cut-out needs no room for anchors. As the service hands it over: its file (crm_file), the
    checker's own command for the list, and once more for the photos. Until the day this was written the command let only the backsplash through."""
    path = Path(synthetic.sink_fit(str(tmp_path), box=29.375, cut=24, shift=1.3125, lip=None, name="demo - kitchen"))
    given = svc.crm_file(tmp_path, dict(status="match", strength=strength, name="Jane Doe", list="Jobs", url="https://crm.example/1", forms=forms), path.name)
    res, err = svc.check_dxf(path, None, given)
    assert err is None and [f["rule"] for f in res["findings"] if f["severity"] == "CRITICAL"] == ["R3"] * alarm
    assert [cab["fit"]["room"] is None for cab in res["sink_cabinets"]] == [not alarm]
    photos = svc.markup_pictures([(path.name, path)], None, tmp_path / "pictures", crms={path: given})[2]
    assert [p.get("level") for p in photos[0]][1:] == ["CRITICAL"] * alarm                    # the big photo, and a zoomed one of the alarm


def test_the_report_shows_the_line_and_a_bad_crm_file_is_no_input(tmp_path, capsys):
    path = synthetic.shaped(str(tmp_path), [dict(KITCHEN, sinks=[(23, 5.25, 30, 16, 1.0)])], (), "demo - kitchen")
    crm = tmp_path / "crm.json"
    crm.write_text(json.dumps(dict(backsplash="Tile", line="Moraware: Jane Doe (Leads with Layouts), backsplash Tile, sink not given")), encoding="utf-8")
    assert tc.main([path, "--crm", str(crm)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[1] == "  Moraware: Jane Doe (Leads with Layouts), backsplash Tile, sink not given" and "[WARNING] R3 " not in out
    crm.write_text("not json", encoding="utf-8")
    assert tc.main([path, "--crm", str(crm)]) == 0
    out = capsys.readouterr().out
    assert "Moraware" not in out.splitlines()[1] and "[WARNING] R3 " in out                 # nothing known: a stone splash assumed
    crm.write_text(json.dumps(dict(backsplash="", unsure="it has no template date",
                                   line="Moraware: job not sure: Lee Vance (Jobs), it has no template date; nothing is taken from it")), encoding="utf-8")
    assert tc.main([path, "--crm", str(crm)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[1] == "  Moraware: job not sure: Lee Vance (Jobs), it has no template date; nothing is taken from it"
    assert "the Moraware job is not sure, so its form is not used" in out


# ---------------------------------------------------------------------------- through the service
@pytest.fixture
def service(tmp_path, monkeypatch, bridge):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TEMPLATER_NAME", raising=False)
    monkeypatch.delenv("CNC_TZ", raising=False)
    monkeypatch.setenv("CHECKER_API_KEY", KEY)
    monkeypatch.setenv("JOB_STORE", f"dir:{tmp_path / 'record'}")
    monkeypatch.setenv("MORAWARE_BRIDGE_URL", "https://bridge.example")
    return TestClient(svc.app)


def check(client, tmp_path, subject, back=5.25, name="jane doe - kitchen", received="2026-12-10T15:00:00Z"):
    path = synthetic.shaped(str(tmp_path / "in"), [dict(KITCHEN, sinks=[(23, back, 30, 16, 1.0)])], (), name)
    body = dict(subject=subject, received_at=received,
                files=[dict(name=os.path.basename(path), content_base64=base64.b64encode(open(path, "rb").read()).decode())])
    r = client.post("/check-json", json=body, headers={"X-Api-Key": KEY})
    assert r.status_code == 200
    return r.json()


def test_the_service_finds_the_job_and_tells_the_chat_the_email_the_report_and_the_job_record(service, tmp_path, bridge):
    os.makedirs(tmp_path / "in", exist_ok=True)
    out = check(service, tmp_path, "Re: Jane Doe")
    line = "Moraware: Jane Doe (Leads with Layouts), template Dec 10 (the email&#x27;s day), backsplash Tile, sink Customer&#x27;s Sink (Jobsite) Undermount"
    assert f'<a href="https://crm.example/sys/job/101">{line}</a>' in out["telegram_html"].replace("'", "&#x27;")
    assert "Moraware: Jane Doe (Leads with Layouts), template Dec 10 (the email's day), backsplash Tile" in out["email"]["text"]
    assert 'href="https://crm.example/sys/job/101"' in out["email"]["html"]
    f = out["files"][0]
    assert f["report"].splitlines()[1].startswith("  Moraware: Jane Doe") and f["sink_walls"][0]["behind"] == "tile"
    assert not [x for x in f["findings"] if "(R3w" in x["title"]]                   # tile: 5 1/4" is enough
    st = js.open_store()
    (name,) = [n for n in st.b.names("templates/") if n.endswith(".json")]
    rec = st.get(name)
    assert (rec["crm"]["job_id"], rec["crm"]["list"], rec["crm"]["forms"][0]["backsplash"]) == (101, "Leads with Layouts", "Tile")
    assert (rec["crm"]["strength"], rec["crm"]["template"], rec["crm"]["email_day"]) == ("sure", "2026-12-10", "2026-12-10")
    assert PHONE not in json.dumps(rec) and MAIL not in json.dumps(rec) and rec["crm_at"]
    assert out["moraware"]["status"] == "match" and service.get("/health").json()["moraware"] == "on"


def test_the_service_takes_the_emails_day_at_the_shop(service, tmp_path, bridge):
    os.makedirs(tmp_path / "in", exist_ok=True)
    out = check(service, tmp_path, "Re: Jane Doe", received="2026-12-11T01:30:00Z")      # 8:30 pm on the 10th at the shop
    assert (out["moraware"]["email_day"], out["moraware"]["strength"], out["moraware"]["template"]) == ("2026-12-10", "sure", "2026-12-10")
    assert ("calendar", "2026-12-06", "2026-12-10") in bridge.calls


def test_a_job_that_is_not_sure_is_said_so_and_nothing_of_it_reaches_the_checks_or_the_record(service, tmp_path, bridge):
    """Task 67, done when: "A weak match says "job not sure" and passes no form data on." """
    os.makedirs(tmp_path / "in", exist_ok=True)
    out = check(service, tmp_path, "Lee Vance", name="lee vance - kitchen")
    line = "Moraware: job not sure: Lee Vance (Jobs), it has no template date; nothing is taken from it"
    assert f'<a href="https://crm.example/sys/job/901">{line}</a>' in out["telegram_html"]
    assert line in out["email"]["text"]
    f = out["files"][0]
    assert f["report"].splitlines()[1] == "  " + line
    (w,) = [x for x in f["findings"] if "(R3w" in x["title"]]                       # the job's "Tile" is not used: a stone splash assumed
    assert "(kitchen, a stone splash assumed)" in w["title"]
    assert any("the Moraware job is not sure, so its form is not used" in ln for ln in w["lines"])
    assert f["sink_walls"][0]["behind"] is None
    assert not any(c[0] == "details" for c in bridge.calls)                          # its forms were never read
    st = js.open_store()
    (name,) = [n for n in st.b.names("templates/") if n.endswith(".json")]
    crm = st.get(name)["crm"]
    assert (crm["status"], crm["strength"], crm["job_id"], crm["forms"], crm["salesperson"], crm["account"]) == ("match", "weak", 901, [], None, None)
    assert st.get(name)["facts"]["wall"]["behind"] is None                           # the CNC check's A1 gets no wall from it
    assert out["moraware"]["strength"] == "weak"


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


def test_a_session_lost_while_the_jobs_activities_are_read_is_asked_once_more(monkeypatch):
    class LostAtActivities(FakeBridge):
        lost = 1

        def activities(self, job_id):
            if self.lost:
                self.lost -= 1
                self.calls.append(("activities", job_id))
                raise moraware.SessionLost("Moraware's session was lost (its user signed in elsewhere)")
            return super().activities(job_id)
    fake = LostAtActivities()
    monkeypatch.setattr(moraware, "make_bridge", lambda cfg: fake)
    r = look("Re: Jane Doe", ["jane doe"])
    assert (r["status"], r["strength"], r["job_id"]) == ("match", "sure", 101) and fake.count("activities") == 2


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


def test_a_connection_that_fails_is_tried_once_more_and_a_slow_answer_is_not():
    """Task 67: a lookup makes more reads now; one that never reached the bridge is asked for again, once."""
    import httpx

    class Answer:
        status_code, text = 200, "{}"

        def json(self):
            return {"Matches": []}

    class Http:
        def __init__(self, fails, error=httpx.ConnectTimeout):
            self.fails, self.error, self.asked = fails, error, []

        def request(self, method, path, **kw):
            self.asked.append((method, path))
            if self.fails:
                self.fails -= 1
                raise self.error("made up")
            return Answer()
    b = moraware.Bridge.__new__(moraware.Bridge)
    b.timeout = 5.0
    b.http = Http(fails=1)
    assert b.by_name("Jane Doe") == {"Matches": []} and b.http.asked == [("POST", "/api/checkbot/find-job-by-name")] * 2
    b.http = Http(fails=1, error=httpx.ConnectError)
    assert b.activities(101) == {"Matches": []} and len(b.http.asked) == 2
    b.http = Http(fails=2)
    with pytest.raises(httpx.ConnectTimeout):                          # twice: the lookup says "not reached"
        b.overview(101)
    b.http = Http(fails=2)
    with pytest.raises(moraware.Unreachable):                          # the calendar is a help: its failure is only "not read"
        b.calendar(DAY, DAY)
    b.http = Http(fails=1, error=httpx.ReadTimeout)
    with pytest.raises(httpx.ReadTimeout):                             # a slow answer is not asked for again
        b.details(101)
    assert len(b.http.asked) == 1


# ---------------------------------------------------------------------------------------------------------------------
# Task 71: an address with a near spelling; a CNC program by its own name
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("asked, text, kind", [
    ("77 harbor club vistas", "Dana Frost_77 Harbor Club Villas", "address"),           # every word, one of them nearly
    ("77 harbor lofts", "Dana Frost_77 Harbor Club Villas", moraware.NUMBER),           # the number and one word of the street
    ("77 harbour", "77 Harbor Club Villas, Springfield, SC 29000", "address"),
    ("78 harbor club villas", "Dana Frost_77 Harbor Club Villas", None),                # another house
    ("77 pine road", "77 Harbor Road", None),                                           # "Road" names no street
    ("77 pine", "77 Harbor Road", None), ("77 harbor", None, None), ("77", "77 Harbor Road", None),
])
def test_the_house_number_with_at_least_one_word_of_the_street_counts(asked, text, kind):
    assert moraware.address_kind(asked, text) == kind


def test_an_email_named_by_its_address_alone_finds_the_job_through_a_near_spelling(bridge):
    got = moraware.lookup("77 harbor club vistas", None, ["77 harbor club vistas"], when=DAY, cfg=CFG, areas=["sink splash"])
    assert (got["status"], got["strength"], got["job_id"], got["matched_by"]) == ("match", "sure", 1701, ["address"])
    # the search wants every word as it is written: with nothing found it is asked again, by the number and the street's first word
    assert [c[1] for c in bridge.calls if c[0] == "address"] == ["77 harbor club vistas", "77 harbor"]
    # one word of the street is enough, and the line says how it was found
    got = moraware.lookup("77 harbor lofts", None, [], when=DAY, cfg=CFG)
    assert (got["job_id"], got["strength"], got["matched_by"], got["said"]) == (1701, "sure", [moraware.NUMBER], "77 harbor lofts")
    assert 'found by its house number and its template date (the email says "77 harbor lofts")' in moraware.line(got)


def test_the_shorter_question_is_a_help_and_never_a_reason_to_give_up(bridge, monkeypatch):
    real = bridge.by_address

    def by_address(text, limit=10):
        if text == "77 harbor":
            raise moraware.Unreachable("HTTP 503")
        return real(text, limit)
    monkeypatch.setattr(bridge, "by_address", by_address)
    got = moraware.lookup("77 harbor club vistas", None, [], when=DAY, cfg=CFG)      # the calendar's jobs still give it, by its name
    assert (got["status"], got["job_id"], got["strength"]) == ("match", 1701, "sure")


@pytest.mark.parametrize("name, names, number, street", [
    ("1234567 Marlin 640 Quarry BCK_24_Kitchen, Master", ["marlin"], "640", ["quarry"]),
    ("1234567Marlin 640 Leftover 1", ["marlin"], "640", []),                            # the slab's number against the name
    ("Marlin 4410 120x40 Remnant", ["marlin"], "4410", []),                             # a size is no number
    ("720 Porter Garage_2_Club Room", [], "720", ["porter"]),                           # after the number: a street, or whose house it is
    ("2 Jane Roe Vanities", ["jane", "roe"], None, []),                                 # two of them
    ("1234567 Chris Vale Unit 4021 Kitchen_2_Kitchen", ["chris", "vale"], "4021", []),
    ("Nora Quill Vanities Newbrand_2", ["nora", "quill"], None, []),
])
def test_what_a_programs_file_name_says_of_its_job(name, names, number, street):
    w = moraware.program_words(name)
    assert (w["names"], w["number"], w["street"]) == (names, number, street)


@pytest.mark.parametrize("name, job_id, how, template", [
    ("Marlin 640 Leftover Island", 1801, "name and house number", ago(2)),
    ("1234567 Marlin 640 Quarry BCK_22_Kitchen, Master", 1801, "name and house number", ago(2)),
    ("Marlin 2750 Slab", 1802, "name and house number", None),                          # no template date: the number says it
    ("1234567 KLM 3180 FHBCKs_6_Carrara", 1803, "name and house number", ago(3)),      # older than a year, and still going
    ("1234567 720 Porter Garage_2_Club Room", 1804, moraware.NUMBER, None),
    ("Marlin 345 Garden 52x28 Remnant", 1806, "name and house number", ago(4)),        # two with the number: the one templated now
    ("1234567 Nora Quill Newbrand L shape_2_Kitchen, Vanity 2", 1808, "name", ago(1)),  # no number, and a word more than the customer's name
])
def test_a_program_finds_its_job_by_its_own_name(bridge, name, job_id, how, template):
    got = moraware.lookup_program(name, when=DAY, cfg=CFG)
    assert (got["status"], got["strength"], got["job_id"], got["matched_by"], got["template"]) == ("match", "sure", job_id, [how], template), got.get("why")
    assert got["forms"] and got["url"].endswith(str(job_id))


@pytest.mark.parametrize("name", ["Marlin 22 Vanity", "Marlin 999 Slab", "Marlin", "Totally Unknown Bar_2", "Slab 9"])
def test_a_program_with_no_job_of_its_own_is_never_given_another(bridge, name):
    got = moraware.lookup_program(name, when=DAY, cfg=CFG)
    assert (got["status"], got.get("strength")) != ("match", "sure"), got


# ---------------------------------------------------------------------------------------------------------------------
# Task 73: the house number alone gives a link, and nothing else
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name, job_id, day", [
    ("1234567 Dmitri 4165 Kitchen_2", 1901, ago(-13)),                                  # by its install; it has no template date
    ("Dmitri 7340 Kitchen_2_Kitchen", 1902, ago(6)),                                    # the number is in the job's address, not in its name
    ("Dmitri 6230 Vanities_4", 1905, ago(10)),                                          # two at that number: the one at work now
])
def test_the_one_job_with_the_house_number_and_work_near_the_day_gives_its_link(bridge, name, job_id, day):
    from service import others, whatsapp
    got = moraware.lookup_program(name, when=DAY, cfg=CFG)
    assert (got["status"], got["strength"], got["job_id"], got["day"]) == ("match", "number", job_id, day), got.get("why")
    assert got["why"] == "by the house number alone" and got["url"] == f"https://crm.example/sys/job/{job_id}"
    # only the link: no form, no manager, no template date, and nothing of it for a check
    assert got["forms"] == [] and got["salesperson"] is None and got["account"] is None and got["template"] is None
    assert bridge.count("details") == 0
    assert others.known(got) == others.known(None) or not any((others.known(got) or {}).values())
    title, lines = whatsapp.jobs({}, name, got)
    assert title.startswith("Dmitri") and lines == [f"Moraware: https://crm.example/sys/job/{job_id} (by the house number)"] and PHONE not in str(got)


@pytest.mark.parametrize("name, why", [
    ("Dmitri 5120 Kitchen_2", "two jobs at that number were templated in these weeks"),
    ("Dmitri 8450 Kitchen_2", "the only job with it was made more than three years ago"),
    ("Dmitri 9999 Kitchen_2", "no job has it"),
    ("Dmitri 29 Kitchen_2", "two digits: too many jobs have such a number in them"),
    ("Dmitri 29000 Kitchen_2", "a ZIP code is no house number"),
    ("Dmitri Kitchen_2", "there is none"),
])
def test_a_house_number_that_does_not_name_one_job_says_nothing(bridge, name, why):
    got = moraware.lookup_program(name, when=DAY, cfg=CFG)
    assert (got["status"], got.get("strength")) not in (("match", "sure"), ("match", "number")), why


@pytest.mark.parametrize("days, kind, found", [
    (60, "template", True), (61, "template", False), (-30, "install", True), (-31, "install", False), (0, "install", True), (5, "canceled", False),
])
def test_the_window_of_the_house_number(bridge, days, kind, found):
    """A Template or an Install day from 60 days before the program to 30 days after it."""
    bridge.installs, bridge.templates[1901] = {}, []
    dict(template=bridge.templates, install=bridge.installs, canceled=bridge.canceled)[kind][1901] = [ago(days)]
    got = moraware.lookup_program("Dmitri 4165 Kitchen_2", when=DAY, cfg=CFG)
    assert (got.get("strength") == "number") is found


def test_a_job_known_by_its_name_is_never_asked_by_its_number_alone(bridge):
    got = moraware.lookup_program("Marlin 640 Leftover Island", when=DAY, cfg=CFG)
    assert got["strength"] == "sure" and ("name", "640 kitchen") not in bridge.calls


def test_a_name_search_that_fails_does_not_end_the_search_by_the_number(bridge, monkeypatch):
    """A first name no job has makes the bridge search live, and that can take longer than a call may."""
    real = bridge.by_name

    def by_name(name, limit=10):
        if "dmitri" in name.lower():
            raise moraware.Unreachable("no answer")
        return real(name, limit)
    monkeypatch.setattr(bridge, "by_name", by_name)
    got = moraware.lookup_program("Dmitri 4165 Kitchen_2", when=DAY, cfg=CFG)
    assert (got["status"], got["strength"], got["job_id"]) == ("match", "number", 1901)
    got = moraware.lookup_program("Dmitri 5120 Kitchen_2", when=DAY, cfg=CFG)            # and with neither: not reached, as before
    assert got["status"] == "not reached"
    got = moraware.lookup_program("Marlin 640 Dmitri Island", when=DAY, cfg=CFG)         # the search by name and number fails, the whole
    assert (got["status"], got["job_id"]) == ("match", 1801)                             # name fails: the number names the same job


def test_a_job_that_cannot_be_read_makes_the_number_say_nothing(bridge, monkeypatch):
    """Which of two jobs it is, nobody can say while the days of one are not known."""
    real = bridge.activities
    monkeypatch.setattr(bridge, "activities", lambda i: real(i) if i != 1906 else (_ for _ in ()).throw(moraware.Unreachable("HTTP 500")))
    got = moraware.lookup_program("Dmitri 6230 Vanities_4", when=DAY, cfg=CFG)
    assert got.get("strength") != "number"


def test_a_program_lookup_is_patient_only_when_nothing_waits_for_it(monkeypatch):
    budgets = []
    monkeypatch.setattr(moraware, "_timed", lambda work, when, cfg: budgets.append(cfg["budget"]) or dict(status="none"))
    moraware.lookup_program("Marlin 640 Slab", when=DAY, cfg=CFG)
    moraware.lookup_program("Marlin 640 Slab", when=DAY, cfg=CFG, patient=True)
    assert budgets == [CFG["budget"], moraware.PROGRAM_BUDGET_S]
    assert moraware.lookup_program("Marlin 640 Slab", when=DAY, cfg=dict(CFG, url="")) is None
