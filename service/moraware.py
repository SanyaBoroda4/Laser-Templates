"""Moraware, read only (Task 38, 2026-12-15; Task 67, 2026-12-17: the template date decides): the job of the templater's
email in the shop's CRM, found through the shop's own bridge to Moraware, and the fields of its Details form the checks use.

    lookup(subject, email_text, customers, when, areas)  ->  {"status": "match" | "none" | "not reached", ...}

How the job is found (the shop's words: the templater always names the customer or the address in the subject):
  - the queries: the subject (and the customer part of each drawing's file name), cut into a name ("Pat Q") and an
    address ("414 Birch", also a partial one); the email's text only when those give nothing;
  - the candidates: jobs matched by name (the bridge's strength "strong", or every word of the name in the job's name,
    one slip allowed: `_name_fits`) or by address (the house number and the street in the job's address or its name;
    since Task 71 the house number with at least one of the street's words counts, near spellings too, `address_kind`:
    an email named only by "12 example court villas" for a job at 12 Example Court Vistas had found nothing).
    Since Task 67 also a job whose name fits only in part (`name_kind`, `_evidence`): the last name alone; the first
    name with a last name spelt close to the templater's or sounding like it; the first name with the street of his
    address; or the first name (or the one name he wrote) with a room word of the email that the job's name holds;
    and the jobs on Moraware's calendar with a Template activity near the email's day, each judged by its name the same
    way (the shop, 2026-12-17: "open a calendar with the date ... and see if any jobs that are on calendar with
    template event for this date");
  - the template date is the strongest sign (the shop, 2026-12-17, after marking 50 emails: every right job had a
    Template activity on the email's day or up to 3 days before, and the one job taken wrongly had no template date
    at all). A candidate is supported when Moraware dates a Template activity of it on the email's day or in the
    TEMPLATE_DAYS before: read from the job's own activities, live; the calendar (the bridge's index of it, one read a
    day for each window) finds the jobs the name does not, and stands in when a job's activities cannot be read;
  - the choice (`decide`): the one supported job that fits by the whole name or the address; else the one supported job
    whose name fits in part, and the line says what the email said (never when a job by the whole name is there with
    no template date: then no job; and only with its template on the email's day or the day before, PART_DAYS). Several
    supported ones: the room words of the email (`area_fit`: in a job's name or the rooms of its Details forms), then
    the one whose template is on the email's own day; still several: no job, and the line names them with their
    template dates;
  - no supported job at all: the rules of Task 38 (`choose`: a job matched both ways, else the only one in "Leads with
    Layouts", else the only one in the other open lists, Dones or Canceled only as the only one) still name a job, but
    it is not sure (`strength` "weak"): the line says "job not sure", and nothing of that job is passed on. No form is
    read, and no account or salesperson is kept (the shop, 2026-12-17: "i am afraid that agent will match to wrong job
    from moraware and the mistake will be carried over"). Never a silent guess.

A CNC program is looked up by its own file name (`lookup_program`, Task 71): the customer's (or the builder's) name with
the house number, when the file name has both ("Acme 414 bck" for "Acme - 414 Birch Ave"), else the whole name with a
template dated on the program's day or in the PROGRAM_DAYS before (Task 70). When none of that makes a job sure, the house
number alone gives one job's link, and nothing else of it (Task 73, `_by_number_alone`; `strength` "number").

What is read of a job: its name, link, list, account, salesperson and the day it was created (the overview), of each
Details form the fields in FIELDS, and the days of its Template activities. Nothing else: never a phone number, an email
address, a contact, an assignee or a note.

The bridge's address is the setting MORAWARE_BRIDGE_URL (https). Not set: off, and the checks go on as before. A key,
when the bridge asks for one, is MORAWARE_BRIDGE_KEY, sent as X-Api-Key and never logged. The whole lookup has
MORAWARE_BUDGET seconds (12): slow or failing, the check goes on and says "Moraware not reached". Logs carry counts and
timings, never a name. Nothing is ever written to Moraware: the calls below are the only ones, and all of them read.
"""
from __future__ import annotations

import concurrent.futures
import datetime as dt
import logging
import os
import re
import threading
import time

log = logging.getLogger("moraware")

WINDOW_DAYS = 365              # 12 months (the shop, 2026-12-15); was 183 ("created within last 4-6 months"), and most misses were older
AFTER_DAYS = 7                 # a job created a few days after the email still counts (entered late)
FIRST_LIST = "Leads with Layouts"
OPEN_LISTS = ("Leads with Layouts", "Jobs", "Leads", "Measurement", "Jobs on Holds")
CLOSED_LISTS = ("Dones", "Canceled")
BUDGET_S = 12.0                # 8 until Task 67: a job's activities are one more read of about 0.7 s each
CALL_S = 5.0
CALENDAR_S = 3.0               # the calendar is a help, never a hold-up
MAX_QUERIES = 2                # names and addresses, each
MAX_OVERVIEWS = 4              # jobs matched by name only are looked up one by one for their list and date
# Task 67 (the shop, 2026-12-17). On the 44 emails the shop confirmed, the right job's Template activity was dated the
# email's day (39), the day before (3) or 3 days before (2: a Friday's template sent on Monday); the 5 it corrected:
# the email's day (4) and the day before (1). None was dated after its email. One more day for a Monday off.
TEMPLATE_DAYS = 4
# Task 70 (the shop, 2026-12-18: "Job name, moraware link"): a CNC program that cuts no piece of a stored template is
# looked up by its own name, and a job by its whole name counts when its template is dated on the program's day or in
# the PROGRAM_DAYS before. Of the 74 programs that cut a piece of one of the templater's emails, the program came a day
# after the email (half of them), 6 days at most for 95%; two re-cuts came 88 days after.
PROGRAM_DAYS = 14
# Task 71 (the shop, 2026-12-21: every manager's programs, "maybe moraware job will be hard to find"): a program named by a
# customer and a house number ("Acme 414 bck") is the one job that has both in its name. Of 60 such programs of the last
# weeks each named one job; most had a template near the day too. Not older than this:
NUMBER_DAYS = 1095             # three years: a house may take two from its first job to its last splash
# Task 73 (the shop, 2026-12-22, of a program named by a first name and a house number: the message said "job not sure", and its job
# is the one of a builder at that number): a house number of ALONE_DIGITS digits or more that exactly one job has, with a Template or
# an Install day from ALONE_BEFORE days before the program to ALONE_AFTER days after it, gives that job's link and nothing else
ALONE_DIGITS = 3
ALONE_BEFORE, ALONE_AFTER = 60, 30
ALONE_JOBS = 5                 # jobs with that number whose activities are read; with more of them nothing is said
PROGRAM_BUDGET_S = 20.0        # a program is looked up in the background: a little longer than an email's check may wait
PART_DAYS = 1                  # a job whose name fits only in part: its template on the email's day or the day before (the 3 such: the day)
TEMPLATE_TYPE = "Template"
INSTALL_TYPE = "Install"
MAX_TIMELINES = 3              # jobs whose activities are read for one email (about 0.7 s each)
MAX_LAST_NAME = 2              # with no job by the whole name: the newest jobs by the last name that are read ("by last name and latest job created")
MAX_TIED_FORMS = 3             # supported jobs that tie: their Details forms are read for the room
CALENDAR_KEEP = 64             # windows of the calendar kept in memory
SHOP_TZ = "America/New_York"   # the shop's day (the setting CNC_TZ, as for the courier watch)
FULL = frozenset({"name", "address"})                 # found by the whole name or the address
NUMBER = "house number and street"                     # by the house number and at least one word of its street (Task 71)
FIRM = FULL | {NUMBER}
ALONE = "house number alone"                           # by the house number and nothing else (Task 73): its link, never a fact
PART_RANK = {"close name": 2, "last name": 3, "first name and street": 3, "name and room": 3}
# the Details form: Moraware's field name -> ours. Nothing outside this list is ever kept.
FIELDS = {"Room type": "room", "Backsplash": "backsplash", "Sink Types": "sink_type", "Sink Installed As": "sink_installed",
          "Edge": "edge", "Material Name": "material", "Supplier": "supplier", "Sq Ft": "sq_ft", "Faucet info": "faucet"}
DETAILS_FORM = "Details"

# words of a subject that name the room, not the customer or the street
AREA_WORDS = set("""kitchen kitchens vanity vanities master bath baths bathroom bathrooms powder fireplace fireplaces hearth
surround mantel island bar bars laundry dry coffee pantry mudroom mud room jack jill and   upstairs downstairs
outdoor splash splashes backsplash backsplashes full height fh tall top tops remnant remnants slab slabs fp wet
office desk shower showers tub deck sill sills window bench benches  walls cabinet cabinets area areas the of re fw
fwd test new revised revision rev updated update inch inches in ft feet sink sinks piece pieces sq sqft x range ranges
waterfall waterfalls peninsula nook stove oven cooktop part parts phase remake redo fix repair measure template templates
layout layouts drawing drawings dxf pdf photos pics pictures job jobs second first final""".split())
# a last word that is no one's last name: it never ties a job to an email by itself (Task 67)
NOT_NAMES = set("""house home homes residence residences project projects builders builder construction interiors interior
design designs llc inc co company group properties property custom homeowner personal client customer family
contractors contracting renovation renovations remodel remodeling development developments realty rental rentals
condo unit apt lot street road avenue drive lane court circle way place""".split())
# words of a street that name no street by themselves (Task 71)
STREET_TYPES = set("""st street rd road ave avenue dr drive ln lane ct court cir circle blvd boulevard way pl place hwy highway
pkwy parkway trl trail ter terrace n s e w north south east west old new unit apt suite the of and""".split())
# where the job's name ends in a CNC program's file name: a room, a piece, the stone, or what the CNC programmer adds (Task 71)
PROGRAM_STOP = AREA_WORDS | set("""bck bcks bk fhbck fhbcks backs back slab leftover leftovers remnant remnants real redo recut
quartz quartzite marble granite carrara carrera calacatta taj mahal pure ivory black white grill shelf shelves unit units addition
tile mitered miter prelayout vertical garage club closet media cut test spare extra""".split())
# the words of a drawing's name or a subject that say what the piece is, and the room each belongs to (Task 67: the shop,
# of an email whose drawing was named "table": "one of them will [be] this ... with also "table" in the name")
AREA_SIGNS = {"table": "table", "tables": "table", "kitchen": "kitchen", "kitchens": "kitchen", "island": "kitchen",
              "vanity": "bath", "vanities": "bath", "bath": "bath", "baths": "bath", "bathroom": "bath", "bathrooms": "bath",
              "master": "bath", "powder": "bath", "shower": "bath", "showers": "bath", "tub": "bath",
              "hearth": "fireplace", "fireplace": "fireplace", "fireplaces": "fireplace", "surround": "fireplace",
              "mantel": "fireplace", "fp": "fireplace", "bar": "bar", "bars": "bar", "drybar": "bar", "laundry": "laundry",
              "outdoor": "outdoor", "bench": "bench", "benches": "bench", "desk": "desk", "office": "desk",
              "pantry": "pantry", "mudroom": "mudroom", "sill": "sill", "sills": "sill", "curb": "curb", "curbs": "curb",
              "niche": "niche", "niches": "niche"}
PREFIX = re.compile(r"^\s*(?:(?:re|fw|fwd)\s*:\s*|\[test\]\s*)+", re.I)
HOUSE = re.compile(r"(?<![\w#])(\d{1,6}[a-z]?)\s+((?:[a-z][a-z.'-]*\s*){1,3})", re.I)
STREET_IN_TEXT = re.compile(r"\b\d{2,6}\s+[A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){0,2}\s+(?:St|Street|Rd|Road|Ave|Avenue|Dr|Drive|"
                            r"Ln|Lane|Ct|Court|Cir|Circle|Blvd|Boulevard|Way|Pl|Place|Hwy|Highway|Pkwy|Parkway|Trl|Trail|Ter|Terrace)\b")


class Unreachable(Exception):
    """The bridge did not answer, or not in time, or not with JSON."""


class SessionLost(Unreachable):
    """Moraware threw the bridge's sign-in out (Task 52, Dec 16: "Session Timed Out (Error Id = 1) Your user name was used to
    log in elsewhere."): the same Moraware user signed in somewhere else. The lookup tries once more."""


SESSION_LOST = re.compile(r"session\s+timed\s+out|used\s+to\s+log\s+in\s+elsewhere", re.I)


def settings() -> dict:
    url = os.environ.get("MORAWARE_BRIDGE_URL", "").strip().rstrip("/")
    try:
        budget = float(os.environ.get("MORAWARE_BUDGET", "") or BUDGET_S)
    except ValueError:
        budget = BUDGET_S
    return dict(url=url if url.startswith("https://") else "", key=os.environ.get("MORAWARE_BRIDGE_KEY", "").strip(),
                budget=max(1.0, min(budget, 30.0)))


def state() -> str:
    """For /health: "on" (the bridge's address is set), "off", or "bad address" (set, but not https)."""
    raw = os.environ.get("MORAWARE_BRIDGE_URL", "").strip()
    if not raw:
        return "off"
    return "on" if settings()["url"] else "bad address"


def _zone():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(os.environ.get("CNC_TZ", "").strip() or SHOP_TZ)
    except Exception:                                 # no time zone data: the time's own day
        return None


def today() -> dt.date:
    """The shop's day now."""
    now, tz = dt.datetime.now(dt.timezone.utc), _zone()
    return now.astimezone(tz).date() if tz else now.date()


def shop_day(at) -> dt.date | None:
    """The shop's calendar day of a moment given as ISO text (an email's received_at): a template is dated by the shop's
    day, and an email sent in the evening is already the next day in UTC. A time with no zone is taken as it stands.
    None when the text is no time."""
    try:
        moment = dt.datetime.fromisoformat(str(at or "").strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    tz = _zone()
    return moment.astimezone(tz).date() if moment.tzinfo is not None and tz else moment.date()


class Bridge:
    """The read routes of the shop's bridge (the same ones its Moraware MCP server calls)."""

    def __init__(self, url: str, key: str = "", timeout: float = CALL_S):
        import httpx
        headers = {"X-Api-Key": key} if key else {}
        self.http = httpx.Client(base_url=url, timeout=timeout, headers=headers, follow_redirects=False)
        self.timeout = timeout

    def _send(self, method: str, path: str, **kw):
        """One request; once more when the connection itself failed (the bridge was never reached: every route only
        reads, so asking twice changes nothing). A slow or a wrong answer is not asked for again."""
        import httpx
        try:
            return self.http.request(method, path, **kw)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            return self.http.request(method, path, **kw)

    def _json(self, response):
        if SESSION_LOST.search(response.text or ""):
            raise SessionLost("Moraware's session was lost (its user signed in elsewhere)")
        if response.status_code != 200:
            raise Unreachable(f"HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError:
            raise Unreachable("not JSON") from None

    def _get(self, path: str, params: dict, timeout: float | None = None):
        """A route the lookup can do without (the calendar, a job's activities): any failure is Unreachable."""
        import httpx
        try:
            return self._json(self._send("GET", path, params=params, **({"timeout": timeout} if timeout else {})))
        except httpx.HTTPError as exc:
            raise Unreachable(type(exc).__name__) from None

    def by_name(self, name: str, limit: int = 10) -> dict:
        return self._json(self._send("POST", "/api/checkbot/find-job-by-name", json={"job_name": name, "limit": limit}))

    def by_address(self, text: str, limit: int = 10) -> dict:
        return self._json(self._send("GET", "/api/jobs/by-address", params={"text": text, "limit": limit}))

    def overview(self, job_id: int) -> dict:
        return self._json(self._send("GET", f"/api/job/{int(job_id)}/overview"))

    def details(self, job_id: int) -> dict:
        return self._json(self._send("GET", "/api/jobinfo/job-details", params={"jobId": int(job_id)}))

    def calendar(self, first: dt.date, last: dt.date, limit: int = 400) -> dict:
        """The calendar's Template activities from `first` to `last` (31 days at most). It may say "Degraded": the
        bridge's own index of the job activities, which is all this needs."""
        return self._get("/api/calendar", {"from": first.isoformat(), "to": last.isoformat(), "activityTypes": TEMPLATE_TYPE,
                                           "limit": limit, "offset": 0}, timeout=min(CALENDAR_S, self.timeout))

    def activities(self, job_id: int) -> dict:
        """Every activity of one job, live."""
        return self._get("/api/scheduler/job-activities", {"jobId": int(job_id)})

    def files(self, job_id: int) -> dict:
        """The files kept with a job (Task 71): {"Files": [{"FileId", "Name", "Size", ...}]}, none of the quoting tool's."""
        return self._get(f"/api/job/{int(job_id)}/files", {"includeCounterGo": "false"})

    def file(self, file_id, limit: int) -> bytes:
        """The bytes of one of them. The bridge answers a fault as JSON with 200: that is Unreachable too."""
        import httpx
        try:
            r = self._send("GET", f"/api/files/{int(file_id)}", params={"kind": "job"})
        except httpx.HTTPError as exc:
            raise Unreachable(type(exc).__name__) from None
        if r.status_code != 200 or "json" in r.headers.get("content-type", "").lower():
            raise Unreachable(f"HTTP {r.status_code}")
        if len(r.content) > limit:
            raise Unreachable("too big")
        return r.content

    def close(self):
        self.http.close()


def make_bridge(cfg: dict):
    """The seam the tests replace."""
    return Bridge(cfg["url"], cfg["key"], timeout=min(CALL_S, cfg["budget"]))


# ---------------------------------------------------------------------------------------------------------------------
# the queries
# ---------------------------------------------------------------------------------------------------------------------
def _words(text: str) -> list:
    return re.findall(r"[A-Za-z][A-Za-z.'-]*", text)


def queries(subject: str | None, customers=(), email_text: str | None = None) -> tuple[list, list]:
    """(names, addresses) to look up, best first: from the subject, then the customer part of each drawing's file name;
    the email's text only for an address, and only when the rest gives none."""
    names, addresses, tail = [], [], []

    def add(lst, q):
        q = " ".join(q.split()).strip(" -,.")
        if q and q.lower() not in [x.lower() for x in lst]:
            lst.append(q)

    for text in [PREFIX.sub("", subject or "")] + [c for c in customers if c]:
        for part in re.split(r"\s+[-–—/|]\s+|,|;|\(|\)", text):
            part = " ".join(part.split())
            if not part:
                continue
            rest = part
            for m in HOUSE.finditer(part):
                street = [w for w in m.group(2).split() if w.lower().strip(".") not in AREA_WORDS]
                if street:
                    add(addresses, f"{m.group(1)} {' '.join(street)}")
                rest = rest.replace(m.group(0), " ")
            words = _words(rest)                       # room words come off the ends only: "Pat and Lou" stays whole
            while len(words) > 1 and words[-1].lower().strip(".") in AREA_WORDS:
                words.pop()
            while len(words) > 1 and words[0].lower().strip(".") in AREA_WORDS:
                words.pop(0)
            if all(w.lower().strip(".") in AREA_WORDS for w in words):
                words = []
            if words and any(len(w.strip(".")) >= 2 for w in words):
                add(names, " ".join(words))
                if len(words) >= 3 and words[-2].lower() not in AREA_WORDS:   # "Builder first last": often the last two
                    tail.append(" ".join(words[-2:]))
    if not addresses and email_text:
        for m in STREET_IN_TEXT.finditer(email_text):
            add(addresses, m.group(0))
    names = names[:MAX_QUERIES]
    for q in tail:                                     # after the whole names, within one more query
        if len(names) <= MAX_QUERIES:
            add(names, q)
    return names, addresses[:MAX_QUERIES]


def area_words(areas=(), subject: str | None = None) -> set:
    """The rooms and pieces the email is about (Task 67): the words of each drawing's area and of the subject that say
    what the piece is ("table", "hearth"), with the room each belongs to ("hearth": also "fireplace")."""
    out = set()
    for text in list(areas or ()) + [subject or ""]:
        for w in _tokens(text):
            if w in AREA_SIGNS:
                out |= {w.rstrip("s") if w.endswith("s") and w[:-1] in AREA_SIGNS else w, AREA_SIGNS[w]}
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the candidates and the choice
# ---------------------------------------------------------------------------------------------------------------------
def _date(text) -> dt.date | None:
    try:
        d = dt.date.fromisoformat(str(text)[:10])
    except ValueError:
        return None
    return None if d.year < 1990 else d               # the bridge's cache may say 0001-01-01: not a date


def _distance(a: str, b: str) -> int:
    """Edits from a to b: a letter added, dropped, changed, or two side by side swapped (Smithon, Smithson; Jonhson, Johnson)."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def _close(word: str, have: str) -> bool:
    """The same word, or one slip in a word of 5 letters or more (two in one of 8 or more)."""
    if word == have:
        return True
    n = min(len(word), len(have))
    return n >= 5 and _distance(word, have) <= (2 if n >= 8 else 1)


SOUNDS = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"), **dict.fromkeys("dt", "3"), "l": "4",
          **dict.fromkeys("mn", "5"), "r": "6"}


def _soundex(word: str) -> str:
    """The Soundex code of a name: its first letter and the sounds of its next consonants (Denley and Dennoly: D540)."""
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return ""
    out, last = word[0].upper(), SOUNDS.get(word[0], "")
    for ch in word[1:]:
        code = SOUNDS.get(ch, "")
        if code and code != last:
            out += code
        if ch not in "hw":
            last = code
    return (out + "000")[:4]


def _alike(a: str, b: str) -> bool:
    """A last name spelt close to another or sounding like it (Task 67: "denley" for a Dennoly, "harlow" for a Carlon;
    the shop's own cases were of both kinds): names of 5 letters or more, two slips apart at most, or three when they
    sound the same (the same Soundex code)."""
    if min(len(a), len(b)) < 5:
        return False
    d = _distance(a, b)
    return d <= 2 or (d <= 3 and _soundex(a) == _soundex(b))


def _tokens(text: str | None) -> list:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _split_tokens(text: str | None) -> list:
    """As _tokens, with a number that stands against a word on its own: "unit7313" -> unit, 7313."""
    return re.findall(r"[a-z]+|[0-9]+", (text or "").lower())


def address_kind(query: str, text: str | None) -> str | None:
    """How an address the templater wrote fits a job's address, or its name: "address" when the job has its house number
    and each of its street's words (a slip or a near spelling allowed: "vistas" for Villas; the last word may be cut
    short); NUMBER when it has the house number and at least one of them that names the street (Task 71: "the house number
    with at least one street word counts"; a "Road" or a "West" names none); else None."""
    if not text:
        return None
    num, *street = query.split()
    have = _tokens(text)
    if num.lower() not in have:
        return None
    words = [w for w in (re.sub(r"[^a-z0-9]", "", s.lower()) for s in street) if w]
    if not words:
        return None

    def fits(w, last):
        return any(_close(w, h) or _alike(w, h) or (last and h.startswith(w)) for h in have)
    ok = [fits(w, k == len(words) - 1) for k, w in enumerate(words)]
    named = [w for w, yes in zip(words, ok) if yes and len(w) >= 3 and w not in STREET_TYPES and not w.isdigit()]
    if all(ok):
        return "address"
    return NUMBER if named else None


def _name_fits(query: str, name: str | None) -> bool:
    """A job's name fits the subject's name when each word of it is in the job's name (one slip allowed in a long
    word; one letter matches a word it begins: "Pat Q"). The job's name may say more ("_personal house", "and
    Robin"). Two words at least: one name alone is the bridge's own "strong" or nothing."""
    words, have = _tokens(query), _tokens(name)
    if len(words) < 2 or not any(len(w) >= 3 for w in words):
        return False
    return all(any((len(w) == 1 and h.startswith(w)) or (len(w) > 1 and _close(w, h)) for h in have) for w in words)


def _person_words(name: str | None) -> list:
    """The words of a job's name that can be a person's: those of its parts with no number in them. A job is named
    "Pat Quill_12 Example St" or "Builder - 29 Green Meadow (Outdoor)": a street is no one's last name."""
    out = []
    for part in re.split(r"_|\s[-–—]\s|[(),/]", name or ""):
        words = _tokens(part)
        if words and not any(w[0].isdigit() for w in words):
            out += words
    return out


def name_kind(query: str, name: str | None) -> str | None:
    """How a job's name fits the name the templater wrote (Task 67): "name" (every word of it, `_name_fits`); "close
    name" (his first name, and a last name spelt close to his or sounding like it: "robin denley", Robin Dennoly); "last
    name" (his last name, letter for letter, with another first name: "marcel tanner", Miles Tanner); or None. The
    last two never choose a job by themselves: only with a template date on the email's day or the day before
    (`decide`). A last word of under 4 letters, a room word or a word like "house" is no last name, and neither is a
    word of a street in the job's name."""
    if _name_fits(query, name):
        return "name"
    words, have = _tokens(query), _person_words(name)
    if len(words) < 2 or not have:
        return None
    first, last = words[0], words[-1]
    if len(last) < 4 or last.isdigit() or last in AREA_WORDS or last in NOT_NAMES:
        return None
    if last in have:
        return "last name"
    if len(first) >= 3 and any(_close(first, h) for h in have) and any(_alike(last, h) for h in have if not _close(first, h)):
        return "close name"
    return None


def _evidence(name: str | None, names, addresses, rooms=frozenset()) -> tuple[set, str | None]:
    """(how a job's name ties it to the email, the words of the email that did it when the name fits only in part): by
    the name (`name_kind`); by the address the templater wrote when the job's name holds it ("12 Example St" in "Pat
    Quill_12 Example St"); by his first name and every street word of that address (a slip in the house number); or
    by his first name, or the one name he wrote, and a room word of the email that the job's name holds ("Nadia -
    vanity", Nadia_vanity: `rooms` are the email's, `area_words`)."""
    kinds, said = set(), None
    for q in names:
        kind = name_kind(q, name)
        if kind:
            kinds.add(kind)
            if kind != "name" and said is None:
                said = q
    for q in addresses:
        kind = address_kind(q, name)
        if kind:
            kinds.add(kind)
            if kind == NUMBER and said is None:
                said = q
    if kinds & FIRM or not names:
        return kinds, said
    people, have = _person_words(name), _tokens(name)
    firsts = [(q, w[0]) for q, w in ((q, _tokens(q)) for q in names) if w and len(w[0]) >= 3 and w[0] not in AREA_WORDS and w[0] not in NOT_NAMES]
    hit = next((q for q, f in firsts if any(_close(f, h) for h in people)), None)
    if hit is None:
        return kinds, said
    for q in addresses:
        street = [w for w in _tokens(q)[1:] if w not in AREA_WORDS]
        if any(len(w) >= 4 for w in street) and all(any(_close(w, h) for h in have) for w in street):
            kinds.add("first name and street")
    if rooms and rooms & area_words([name or ""]):
        kinds.add("name and room")
    if kinds and said is None:
        said = hit
    return kinds, said


def _candidate(job_id, **kw) -> dict:
    return dict(job_id=int(job_id), name=kw.get("name"), url=kw.get("url"), list=kw.get("list"), account=kw.get("account"),
                salesperson=kw.get("salesperson"), created=kw.get("created"), by=set())


def _recent(c: dict, when: dt.date) -> bool:
    d = _date(c.get("created"))
    return d is not None and when - dt.timedelta(days=WINDOW_DAYS) <= d <= when + dt.timedelta(days=AFTER_DAYS)


def _short(cs, limit: int = 4) -> list:
    """The candidates as the answer names them: never more than a name, a list, two days and a link."""
    return [dict(name=c["name"], list=c["list"], created=c["created"], url=c["url"],
                 **({"template": c["template"], "template_read": True} if "template" in c else {})) for c in cs[:limit]]


def choose(cands: list, when: dt.date) -> dict:
    """The one clear best job by its name, its address and its list (Task 38), or none with why and the candidates. Since
    Task 67 this alone makes no job sure: `decide` asks it only when no candidate has a template date near the email."""
    if not cands:
        return dict(status="none", why="no job found by the name or the address", candidates=[])
    fresh = [c for c in cands if _recent(c, when)]
    if not fresh:
        return dict(status="none", why=f"no job created in the {WINDOW_DAYS // 30} months before the email", candidates=_short(cands))
    both = [c for c in fresh if {"name", "address"} <= c["by"]]
    if len(both) == 1:
        return dict(status="match", job=both[0], note=None)
    if len(both) > 1:
        return dict(status="none", why="two or more jobs match both the name and the address", candidates=_short(both))
    for tier in ([FIRST_LIST], [x for x in OPEN_LISTS if x != FIRST_LIST]):
        here = [c for c in fresh if c["list"] in tier]
        if len(here) == 1:
            return dict(status="match", job=here[0], note=None)
        if len(here) > 1:
            return dict(status="none", why="two or more close candidates", candidates=_short(here))
    rest = [c for c in fresh if c["list"] not in OPEN_LISTS]
    if len(rest) == 1:
        return dict(status="match", job=rest[0], note=f"the only match, in {rest[0]['list'] or 'no list'}")
    return dict(status="none", why="two or more close candidates", candidates=_short(rest))


# ---------------------------------------------------------------------------------------------------------------------
# the template date (Task 67)
# ---------------------------------------------------------------------------------------------------------------------
def template_days(answer: dict | None, types=(TEMPLATE_TYPE,)) -> list:
    """The days of a job's Template activities, oldest first: the dated ones that were not canceled. types: of these activities."""
    days, types = set(), {t.lower() for t in types}
    for a in (answer or {}).get("Activities") or []:
        if (a.get("TypeName") or "").strip().lower() not in types or (a.get("StatusType") or "").strip().lower() == "canceled":
            continue
        d = _date(a.get("Date"))
        if d:
            days.add(d)
    return sorted(days)


def _support(days, when: dt.date, window: int = TEMPLATE_DAYS) -> dt.date | None:
    """The template day that supports a job for an email of `when`: the latest on that day or in the `window` days before
    (TEMPLATE_DAYS; a CNC program looked up by its own name, PROGRAM_DAYS)."""
    ok = [d for d in days or () if when - dt.timedelta(days=window) <= d <= when]
    return max(ok) if ok else None


def _nearest(days, when: dt.date) -> dt.date | None:
    """For the words about a job with no template near the email: its template day nearest to the email."""
    return min(days, key=lambda d: (abs((when - d).days), d)) if days else None


_CALENDAR: dict = {}           # (the bridge, first day, last day) -> (the shop's day it was read, the jobs)
_CALENDAR_LOCK = threading.Lock()


def calendar_jobs(bridge, cfg: dict, first: dt.date, last: dt.date) -> tuple[dict, int]:
    """(the jobs with a Template activity from `first` to `last`: {job id: dict(name, url, days)}, the reads made: 0 or
    1). One read a day for each window (the task's "cache one read per day"): kept in memory until the shop's day
    changes. Raises Unreachable when the calendar gives no entries list."""
    key, day = (cfg.get("url"), first, last), today()
    with _CALENDAR_LOCK:
        hit = _CALENDAR.get(key)
    if hit and hit[0] == day:
        return hit[1], 0
    answer = bridge.calendar(first, last)
    if not isinstance(answer, dict) or not isinstance(answer.get("Entries"), list):
        raise Unreachable("the calendar was not read")
    jobs: dict = {}
    for e in answer["Entries"]:
        if (e.get("IsAppointment") or (e.get("ActivityType") or "").strip().lower() != TEMPLATE_TYPE.lower()
                or (e.get("StatusType") or "").strip().lower() == "canceled" or not e.get("JobId")):
            continue
        d = _date(e.get("Date"))
        if d is None or not first <= d <= last:
            continue
        job = jobs.setdefault(int(e["JobId"]), dict(name=e.get("JobName"), url=e.get("JobUrl"), days=[]))
        if d not in job["days"]:
            job["days"].append(d)
    for job in jobs.values():
        job["days"].sort()
    with _CALENDAR_LOCK:
        _CALENDAR[key] = (day, jobs)
        while len(_CALENDAR) > CALENDAR_KEEP:
            _CALENDAR.pop(next(iter(_CALENDAR)))
    return jobs, 1


def area_fit(words: set, c: dict) -> int:
    """How many of the email's room words (`area_words`) the job's name or the rooms of its Details forms hold."""
    if not words:
        return 0
    have = area_words([c.get("name") or ""] + [f.get("room") or "" for f in c.get("forms") or []])
    return len(words & have)


def _rank(c: dict) -> int:
    """How well a candidate's name or address fits: 0 both, 1 the whole name or the address, 1.5 the house number and a
    word of its street, then the partial ones."""
    if FULL <= c["by"]:
        return 0
    if c["by"] & FULL:
        return 1
    if NUMBER in c["by"]:
        return 1.5
    return min([PART_RANK[k] for k in c["by"] if k in PART_RANK] or [9])


def _backed(c: dict, when: dt.date) -> bool:
    """A template date supports the candidate: within TEMPLATE_DAYS for a job found by the whole name or the address,
    within PART_DAYS for one whose name fits only in part."""
    if not c.get("support"):
        return False
    return bool(c["by"] & FIRM) or (when - c["support"]).days <= PART_DAYS


def decide(cands: list, when: dt.date, words=frozenset()) -> dict:
    """The job of the email among the candidates, or none with why. Each candidate has `by` (how its name or address
    ties it to the email) and `support` (its template day near the email, or None).
      - "match", `strength` "sure": the one job a template date supports (the top of this file says which);
      - "match", `strength` "weak": no template date supports any, and the rules of Task 38 name this one (`choose`);
      - "tie": supported jobs fit equally and the email names a room: the caller reads the Details forms of `tied`
        (each then has `forms`) and asks again;
      - "none": with `why` and the candidates."""
    backed = [c for c in cands if _backed(c, when)]
    if not backed:
        full = [c for c in cands if c["by"] & FIRM]
        pick = choose(full, when)
        if pick["status"] == "match":
            pick["strength"] = "weak"
            return pick
        near = [c for c in cands if c.get("support") and not c["by"] & FIRM]
        if near:                                       # a like name templated some days before the email: named, never taken
            pick["candidates"] = (pick.get("candidates") or []) + _short(near)
            if not full:
                pick["why"] = "only a job with a like name was templated near the email, and not on its day or the day before"
        return pick
    best = min(_rank(c) for c in backed)
    top = [c for c in backed if _rank(c) == best]
    if best >= 2:                                      # the name fits only in part: it is the template date that found the job
        rivals = [c for c in cands if c["by"] & FIRM and not c.get("support") and _recent(c, when)]
        if rivals:
            return dict(status="none", why="a job by the name has no template date near the email, and a job with a like name has one",
                        candidates=_short(rivals + top))
    if len(top) > 1 and words:                         # the room the email is about: in a job's name, or in its forms
        fit = {c["job_id"]: area_fit(words, c) for c in top}
        most = max(fit.values())
        fitting = [c for c in top if fit[c["job_id"]] == most]
        if most > 0 and len(fitting) == 1:
            top = fitting
        elif any("forms" not in c for c in top):
            return dict(status="tie", tied=top)
        elif most > 0:
            top = fitting
    if len(top) > 1:                                   # then the one whose template is on the email's own day
        same = [c for c in top if c["support"] == when]
        if len(same) == 1:
            top = same
    if len(top) == 1:
        return dict(status="match", strength="sure", job=top[0], note=None)
    return dict(status="none", why="two or more jobs have a template date near the email", candidates=_short(top))


def details_forms(answer: dict) -> list:
    """The Details forms of a job: for each, only the fields in FIELDS (values as text, trimmed)."""
    forms = []
    for f in (answer or {}).get("Forms") or []:
        if (f.get("FormTemplateName") or "").strip().lower() != DETAILS_FORM.lower():
            continue
        out = {}
        for fld in f.get("Fields") or []:
            key = FIELDS.get((fld.get("Name") or "").strip())
            if key:
                out[key] = " ".join(str(fld.get("Value") or "").split())[:120]
        forms.append(out)
    return forms


ROOM_OF_AREA = (("kitchen", ("kitchen",)), ("bath", ("vanity", "master", "bath", "powder", "jack", "jill", "guest")),
                ("bar", ("bar",)), ("laundry", ("laundry",)), ("fireplace", ("fireplace", "hearth", "surround", "mantel")))


def form_for(result: dict | None, area: str | None) -> dict | None:
    """The Details form for one drawing: the only one, or the one whose room type fits the drawing's area."""
    forms = (result or {}).get("forms") or []
    if len(forms) == 1:
        return forms[0]
    a = (area or "").lower()
    kind = next((k for k, words in ROOM_OF_AREA if any(w in a for w in words)), None)
    if kind is None:
        return None
    fit = [f for f in forms if kind in (f.get("room") or "").lower() or (kind == "bath" and "vanit" in (f.get("room") or "").lower())]
    return fit[0] if len(fit) == 1 else None


def lookup(subject: str | None, email_text: str | None = None, customers=(), when: dt.date | None = None,
           cfg: dict | None = None, areas=(), seen: dict | None = None, window: int = TEMPLATE_DAYS) -> dict | None:
    """The job of one email. None when the bridge is not set (off). Never raises; never takes longer than the budget.
    when: the email's day at the shop (`shop_day`); areas: the area part of each drawing's name, for the room words;
    seen: a dict that is given everything the lookup looked at (a test of the match; never logged); window: how many
    days before `when` a template date supports a job found by its whole name (Task 70: PROGRAM_DAYS for a CNC program
    looked up by its own name, `when` the day it was saved)."""
    cfg = cfg or settings()
    if not cfg["url"]:
        return None
    when = when or today()
    return _timed(lambda: _lookup(subject, email_text, list(customers), when, cfg, list(areas or ()), seen, window), when, cfg)


def address_asks(q: str) -> list:
    """What the address search is asked, in order: the address as written, then its house number with the first word that
    names the street (Task 71: the search wants every word, so one word spelt another way finds nothing)."""
    num, *street = q.split()
    first = next((w for w in street if len(w) >= 3 and w.lower().strip(".") not in STREET_TYPES), None)
    short = f"{num} {first}" if first else q
    return [q] if short.lower() == q.lower() else [q, short]


# ---------------------------------------------------------------------------------------------------------------------
# a CNC program, by its own file name (Task 70, Task 71)
# ---------------------------------------------------------------------------------------------------------------------
def program_words(name: str) -> dict:
    """What a CNC program's file name says of its job: dict(names (the words of the customer or the builder), number (the
    house number), street (the words after it), unit). The slab's number in front, the program's own number and the
    slab's rooms after it are left out: "1234567 Acme 414 Birch BCK_24_Kitchen, Master" -> acme, 414, birch. The name
    ends at the first word of a room, a piece or the stone (PROGRAM_STOP); a size ("139x48") is no number."""
    s = re.sub(r"^\d{6,}\s*(?=[A-Za-z])|^\d{5,}\s+", "", str(name or "").strip())
    head = re.split(r"_\d{1,3}(?=_|$)", s, maxsplit=1)[0]
    unit = re.search(r"\bunits?\s+([a-z0-9]{1,6})\b", head, re.I)
    out = dict(names=[], number=None, street=[], unit=unit.group(1).lower() if unit else None)
    for k, raw in enumerate(re.split(r"[\s_.,/()-]+", head)):
        w = re.sub(r"[^a-z0-9'x]", "", raw.lower()).replace("'", "")
        if not w or re.fullmatch(r"\d+x\d+", w):
            continue
        if re.fullmatch(r"\d{1,5}[a-z]?", w):
            if out["number"] is not None:
                break
            if len(w) == 1 and not out["names"]:     # "2 Jane Roe": two of them, no house number
                continue
            out["number"] = w
            continue
        if w in ("and", "of", "the") and (out["names"] or w == "the"):
            continue
        if w in PROGRAM_STOP or w.isdigit():
            if out["names"] or out["number"]:
                break
            continue
        if out["number"] is None:
            out["names"].append(w)
        elif len(out["street"]) < 3:
            out["street"].append(w)
    if out["number"] is None and unit and unit.group(1).isdigit():       # "Jane Roe Unit 7313": the number the job goes by
        out["number"] = unit.group(1)
    return out


def program_fit(w: dict, name: str | None, address: str | None = None) -> tuple | None:
    """How a job fits a program's file name by the house number: (the name fits, how many street words fit, the unit fits),
    more is better; None when it does not: the job has the house number and either every word of the name, or a word of
    the street. A number of one digit counts only with a word of the street."""
    have = set(_split_tokens(name)) | set(_split_tokens(address))
    number = w.get("number")
    if not number or not {number, re.sub(r"[a-z]$", "", number)} & have:
        return None
    named = bool(w["names"]) and any(len(n) >= 3 for n in w["names"]) and all(any(_close(n, h) for h in have) for n in w["names"])
    street = sum(1 for x in w["street"] if len(x) >= 3 and x not in STREET_TYPES and any(_close(x, h) or _alike(x, h) for h in have))
    if not (named or street) or (len(number) < 2 and not street):
        return None
    unit = bool(w.get("unit")) and bool(re.search(rf"\bunit\s*{re.escape(w['unit'])}\b", (name or "").lower()))
    return named, street, unit


def _by_number(name: str, when: dt.date, cfg: dict) -> dict | None:
    """The one job that has the program's house number with its customer's name, or with a word of its street, in Moraware's
    own name or address; of several the one that fits best, then the one with a template dated on the program's day or in
    the PROGRAM_DAYS before. None when there is none, or when several are left."""
    w = program_words(name)
    if not w["number"] or not (w["names"] or w["street"]):
        return None
    bridge, calls = make_bridge(cfg), 0
    try:
        cands: dict[int, dict] = {}

        def add(job_id, c, fit):
            made = _date(c.get("created"))
            if fit and (made is None or made >= when - dt.timedelta(days=NUMBER_DAYS)):
                cands.setdefault(int(job_id), dict(c, fit=fit))
        for q in dict.fromkeys(" ".join(x) for x in ([*w["names"], w["number"]], [*w["street"][:1], w["number"]]) if len(x) > 1):
            calls += 1
            for m in bridge.by_name(q).get("Matches") or []:
                add(m["JobId"], _candidate(m["JobId"], name=m.get("CustomerName"), url=m.get("LeadUrl"), created=m.get("CreationDate")),
                    program_fit(w, m.get("CustomerName")))
            if cands:
                break
        if not cands and w["street"]:
            calls += 1
            for m in bridge.by_address(f"{w['number']} {w['street'][0]}").get("Matches") or []:
                add(m["JobId"], _candidate(m["JobId"], name=m.get("JobName"), url=m.get("JobUrl"), list=m.get("List") or m.get("Process"),
                                           account=m.get("Account"), salesperson=m.get("Salesperson"), created=m.get("CreationDate")),
                    program_fit(w, m.get("JobName"), m.get("Address")))
        if not cands:
            return None
        best = max(c["fit"] for c in cands.values())
        top = sorted((c for c in cands.values() if c["fit"] == best), key=lambda c: str(c.get("created") or ""), reverse=True)
        for c in top[:MAX_TIMELINES]:
            calls += 1
            try:
                c["templates"] = template_days(bridge.activities(c["job_id"]))
            except SessionLost:
                raise
            except Unreachable:
                c["templates"] = None
            c["support"] = _support(c["templates"], when, PROGRAM_DAYS)
        if len(top) > 1:
            top = [c for c in top if c.get("support")]
            if len(top) != 1:
                return None
        job = top[0]
        calls += 2
        ov = bridge.overview(job["job_id"])
        acc = ov.get("Account") if isinstance(ov.get("Account"), dict) else {}
        forms = details_forms(bridge.details(job["job_id"]))
        day = job.get("support") or _nearest(job.get("templates"), when)
        return dict(status="match", strength="sure", job_id=job["job_id"], url=ov.get("JobUrl") or job["url"], name=ov.get("JobName") or job["name"],
                    list=ov.get("List") or ov.get("Process"), account=acc.get("AccountName"), salesperson=ov.get("Salesperson") or acc.get("Salesperson"),
                    created=ov.get("CreationDate") or job["created"], matched_by=["name and house number" if job["fit"][0] else NUMBER], note=None,
                    template=day.isoformat() if day else None, template_read=job.get("templates") is not None, said=None, found="program name",
                    forms=forms, calls=calls)
    finally:
        bridge.close()


def _by_number_alone(name: str, when: dt.date, cfg: dict) -> dict | None:
    """Task 73: the one job that has the program's house number (ALONE_DIGITS digits or more) in its address or its name, and a
    Template or an Install day from ALONE_BEFORE days before the program to ALONE_AFTER after it. Its link and its name are all that is
    taken (`strength` "number"). None when no job has it, when two have, or when one of them could not be read: never a guess."""
    number = program_words(name)["number"] or ""
    if len(re.sub(r"[a-z]$", "", number)) < ALONE_DIGITS:
        return None
    wanted = {number, re.sub(r"[a-z]$", "", number)}
    first, last = when - dt.timedelta(days=ALONE_BEFORE), when + dt.timedelta(days=ALONE_AFTER)
    bridge, calls = make_bridge(cfg), 2
    try:
        cands: dict[int, dict] = {}

        def add(m, name_, url, text, **kw):
            made = _date(m.get("CreationDate"))
            if wanted & set(_split_tokens(text)) and (made is None or when - dt.timedelta(days=NUMBER_DAYS) <= made <= last):
                cands.setdefault(int(m["JobId"]), _candidate(m["JobId"], name=name_, url=url, created=m.get("CreationDate"), **kw))
        for m in bridge.by_address(number, 50).get("Matches") or []:
            street = str(m.get("Address") or "").replace(str(m.get("Zip") or "\0"), " ")       # a ZIP code is no house number
            add(m, m.get("JobName"), m.get("JobUrl"), f"{street} {m.get('JobName') or ''}", list=m.get("List") or m.get("Process"))
        # the name search with a word that many jobs have: a number that no job's name holds must not start the bridge's live search
        for m in bridge.by_name(f"{number} kitchen", 25).get("Matches") or []:
            add(m, m.get("CustomerName"), m.get("LeadUrl"), m.get("CustomerName"))
        if not cands or len(cands) > ALONE_JOBS:
            return None
        near = []
        for c in cands.values():
            calls += 1
            days = [d for d in template_days(bridge.activities(c["job_id"]), (TEMPLATE_TYPE, INSTALL_TYPE)) if first <= d <= last]
            if days:
                near.append((c, _nearest(days, when)))
        if len(near) != 1:
            return None
        c, day = near[0]
        return dict(status="match", strength="number", why="by the house number alone", job_id=c["job_id"], url=c["url"], name=c["name"], list=c["list"],
                    account=None, salesperson=None, created=c["created"], matched_by=[ALONE], note=None, template=None, template_read=True,
                    day=day.isoformat(), said=None, found="program name", forms=[], calls=calls)
    except SessionLost:
        raise
    except Unreachable:                                # one of them could not be read: which is the one, nobody can say
        return None
    finally:
        bridge.close()


def lookup_program(name: str, when: dt.date | None = None, cfg: dict | None = None, seen: dict | None = None,
                   patient: bool = False) -> dict | None:
    """The job of a CNC program by its own file name, as `lookup` answers: by the customer and the house number when the
    file name has them (_by_number, Task 71), else by the whole name with a template dated on `when` (the day the program
    was saved) or in the PROGRAM_DAYS before (Task 70). A job by a part of the name is never taken. With no sure job: the
    link of the one job with the program's house number (_by_number_alone, Task 73). patient: nothing else
    waits for the answer (PROGRAM_BUDGET_S in place of the usual budget). Never raises."""
    from service.whatsapp import program_job
    cfg = cfg or settings()
    if not cfg["url"]:
        return None
    if patient:
        cfg = dict(cfg, budget=max(cfg["budget"], PROGRAM_BUDGET_S))
    when = when or today()

    def by_name():
        out = _lookup(program_job(name), None, [], when, cfg, [], seen, PROGRAM_DAYS)
        words, asked = program_words(name)["names"], [n.lower() for n in queries(program_job(name))[0]]
        for plain in dict.fromkeys((" ".join(words), " ".join(words[:2]))):      # the name alone; then its first two words: a first
            if (out.get("status"), out.get("strength")) == ("match", "sure"):    # and a last name, without who sent the customer
                break
            if len(plain.split()) < 2 or plain in asked:
                continue
            again = _lookup(plain, None, [], when, cfg, [], None, PROGRAM_DAYS)
            if again.get("status") == "match" and (again.get("strength") == "sure" or out.get("status") != "match"):
                out = again
        return out

    def work():
        out, failed = None, False
        for search in (lambda: _by_number(name, when, cfg), by_name):
            try:
                out = search()
            except SessionLost:
                raise
            except Exception as exc:                   # noqa: BLE001  (a name no job has: the bridge then searches live, one search at
                log.info("moraware: a search by name failed (%s)", type(exc).__name__)    # a time, and that can take longer than CALL_S)
                out, failed = None, True
            if out is not None and (out.get("status"), out.get("strength")) == ("match", "sure"):
                return out
        alone = _by_number_alone(name, when, cfg)
        if alone is None and failed:                   # what the search that failed knows, nobody can say
            raise Unreachable("a search by name failed")
        return alone or out
    return _timed(work, when, cfg)


def _timed(work, when: dt.date, cfg: dict) -> dict:
    """Runs a lookup within its budget. A session lost to a sign-in elsewhere is asked once more; anything else that goes
    wrong is "not reached". Never raises."""
    t0 = time.monotonic()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        try:
            out = pool.submit(work).result(timeout=cfg["budget"])
        except SessionLost:              # signed out by a sign-in elsewhere: the bridge signs in again on the next call, once
            left = cfg["budget"] - (time.monotonic() - t0)
            if left < 1.0:
                raise
            log.info("moraware: the session was lost; asking once more")
            out = pool.submit(work).result(timeout=left)
    except concurrent.futures.TimeoutError:
        out = dict(status="not reached", why=f"no answer in {cfg['budget']:g} s", calls=None)
    except Unreachable as exc:
        out = dict(status="not reached", why=str(exc)[:80], calls=None)
    except Exception as exc:                          # never fails a check
        out = dict(status="not reached", why=f"the lookup failed ({type(exc).__name__})", calls=None)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    out["seconds"] = round(time.monotonic() - t0, 2)
    out["read_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out["email_day"] = when.isoformat()
    log.info("moraware: %s%s in %.2f s (%s calls)", out["status"], f" ({out['strength']})" if out.get("strength") else "",
             out["seconds"], out.get("calls"))
    return out


def _lookup(subject, email_text, customers, when, cfg, areas=(), seen=None, window=TEMPLATE_DAYS) -> dict:
    bridge = make_bridge(cfg)
    calls = looked = 0
    cands: dict[int, dict] = {}
    names, addresses, calendar = [], [], None

    def order(cs):
        return sorted(cs, key=lambda c: str(c.get("created") or ""), reverse=True)

    def old(c):
        d = _date(c.get("created"))
        return d is not None and d < when - dt.timedelta(days=WINDOW_DAYS)

    def read(c):
        """The days of a job's Template activities, live. Not read: the calendar's days stand in."""
        nonlocal calls
        calls += 1
        try:
            c["templates"] = template_days(bridge.activities(c["job_id"]))
        except SessionLost:
            raise
        except Unreachable:
            c["templates"] = None

    def overviews(some, always=False):
        """The list, the account and the true date of jobs known only by their names: one read each."""
        nonlocal calls, looked
        for c in some:
            if c["list"] is not None or (old(c) and not c.get("support")):
                continue                               # read with the address search; or dated before the window by the name search
            if looked >= MAX_OVERVIEWS and not always:
                break
            looked += 1
            calls += 1
            ov = bridge.overview(c["job_id"])
            acc = ov.get("Account") if isinstance(ov.get("Account"), dict) else {}
            c.update(name=ov.get("JobName") or c["name"], url=ov.get("JobUrl") or c["url"], list=ov.get("List") or ov.get("Process"),
                     account=acc.get("AccountName"), salesperson=ov.get("Salesperson") or acc.get("Salesperson"),
                     created=ov.get("CreationDate") or c["created"])

    try:
        names, addresses = queries(subject, customers)
        if not names and not addresses:
            names, addresses = queries(None, (), email_text)
        if not names and not addresses:
            return dict(status="none", why="the subject names no customer and no address", candidates=[], calls=0)
        words = area_words(areas, subject)             # the rooms the email is about
        for q in addresses:
            for ask in address_asks(q):                # the whole address, then its house number and the street's first word
                calls += 1
                try:
                    found = bridge.by_address(ask).get("Matches") or []
                except SessionLost:
                    raise
                except Unreachable:
                    if ask == q:
                        raise
                    break                              # the shorter question is a help, never a reason to give up
                hits = [(m, address_kind(q, m.get("Address")) or address_kind(q, m.get("JobName"))) for m in found]
                for m, kind in ((m, kind) for m, kind in hits if kind):
                    c = cands.setdefault(int(m["JobId"]), _candidate(m["JobId"], name=m.get("JobName"), url=m.get("JobUrl"),
                                                                    list=m.get("List") or m.get("Process"), account=m.get("Account"),
                                                                    salesperson=m.get("Salesperson"), created=m.get("CreationDate")))
                    c["by"].add(kind)
                    if kind == NUMBER:
                        c.setdefault("said", q)
                if any(kind for _, kind in hits):
                    break
        for q in names:
            calls += 1
            for m in (bridge.by_name(q).get("Matches") or []):
                kinds, said = _evidence(m.get("CustomerName"), [q], addresses, words)      # the whole name, a part of it, the address in it
                if (m.get("NameMatchStrength") or "").lower() == "strong":
                    kinds.add("name")
                if not kinds:
                    continue
                c = cands.setdefault(int(m["JobId"]), _candidate(m["JobId"], name=m.get("CustomerName"), url=m.get("LeadUrl"),
                                                                created=m.get("CreationDate")))
                c["by"] |= kinds
                if said:
                    c.setdefault("said", said)

        # the calendar: the jobs with a template on the email's day or just before it, each judged by its name (not for
        # a CNC program looked up by its own name: only a job by the whole name can be its job, Task 70)
        try:
            calendar, made = calendar_jobs(bridge, cfg, when - dt.timedelta(days=TEMPLATE_DAYS), when) if window == TEMPLATE_DAYS else (None, 0)
            calls += made
        except SessionLost:
            raise
        except Unreachable:
            calendar = None                            # the candidates' own activities are read all the same
        for job_id, e in (calendar or {}).items():
            c = cands.get(job_id)
            if c is None:
                kinds, said = _evidence(e["name"], names, addresses, words)
                if not kinds:
                    continue
                c = cands[job_id] = _candidate(job_id, name=e["name"], url=e["url"])
                c["by"] |= kinds
                c["found"] = "calendar"
                if said:
                    c["said"] = said
            c["calendar"] = list(e["days"])

        # the template days, live: of the candidates on the calendar first, then of the newest by the whole name or the
        # address; with none of those and nothing found, of the newest by the last name ("by last name and latest job
        # created")
        full = [c for c in order(cands.values()) if c["by"] & FIRM]
        part = [c for c in order(cands.values()) if not c["by"] & FIRM]
        todo = ([c for c in full if c.get("calendar")]
                + [c for c in part if any((when - d).days <= PART_DAYS for d in c.get("calendar") or ())]
                + [c for c in full if not c.get("calendar") and not old(c)])
        for c in todo[:MAX_TIMELINES]:
            read(c)
        for c in cands.values():
            c["support"] = _support(c["templates"] if c.get("templates") is not None else c.get("calendar"), when, window)
            if window != TEMPLATE_DAYS and not c["by"] & FIRM:
                c["support"] = None                    # Task 70: a program by its own name: a part of a name never decides
        if not full and not any(_backed(c, when) for c in cands.values()):
            for c in [c for c in part if "templates" not in c and _recent(c, when)][:MAX_LAST_NAME]:
                read(c)
                c["support"] = _support(c.get("templates"), when, window) if window == TEMPLATE_DAYS else None
        for c in cands.values():                       # for the words: the day that supports it, else its template nearest to the email
            if c.get("templates") is not None:
                day = c["support"] or _nearest(c["templates"], when)
                c["template"] = day.isoformat() if day else None
            elif c["support"]:
                c["template"] = c["support"].isoformat()

        backed = [c for c in order(cands.values()) if _backed(c, when)]
        best = min((_rank(c) for c in backed), default=None)
        if best is None or best >= 2:
            overviews(full)                            # the old rules go by the list; a recent job by the whole name speaks against a like name
        if best is None:                               # a like name templated some days before: its list, for the line that names it
            overviews([c for c in part if c["support"]][:MAX_LAST_NAME], always=True)
        top = [c for c in backed if _rank(c) == best]
        if len(top) > 1 or (best or 0) >= 2:
            overviews(top[:MAX_OVERVIEWS], always=True)    # jobs that may tie, or lose to a job by the whole name: their lists, for the line
        pick = decide(order(cands.values()), when, words)
        if pick["status"] == "tie":                    # the rooms of their Details forms
            for k, c in enumerate(pick["tied"]):
                if "forms" not in c and k < MAX_TIED_FORMS:
                    calls += 1
                    c["forms"] = details_forms(bridge.details(c["job_id"]))
                c.setdefault("forms", [])
            pick = decide(order(cands.values()), when, words)
        if pick["status"] != "match":
            pick["calls"] = calls
            return pick
        job = pick["job"]
        overviews([job], always=True)
        if pick["strength"] != "sure":                 # not sure: nothing of the job is passed on (Task 67)
            return dict(status="match", strength="weak", job_id=job["job_id"], url=job["url"], name=job["name"], list=job["list"],
                        account=None, salesperson=None, created=job["created"], matched_by=sorted(job["by"]), note=pick.get("note"),
                        template=job.get("template"), template_read="template" in job, why="no template date near the email",
                        forms=[], calls=calls)
        if "forms" not in job:
            calls += 1
            job["forms"] = details_forms(bridge.details(job["job_id"]))
        return dict(status="match", strength="sure", job_id=job["job_id"], url=job["url"], name=job["name"], list=job["list"],
                    account=job["account"], salesperson=job["salesperson"], created=job["created"], matched_by=sorted(job["by"]),
                    note=pick.get("note"), template=job["template"], said=None if job["by"] & FULL else job.get("said"),
                    found=job.get("found"), forms=job["forms"], calls=calls)
    finally:
        if seen is not None:                           # for a test of the match: what was looked at, as plain data
            seen.clear()
            seen.update(names=list(names), addresses=list(addresses), calendar=None if calendar is None else
                        [dict(job_id=k, name=v["name"], days=[d.isoformat() for d in v["days"]]) for k, v in sorted(calendar.items())],
                        cands=[dict(job_id=c["job_id"], name=c["name"], url=c["url"], list=c["list"], created=c["created"],
                                    by=sorted(c["by"]), said=c.get("said"), found=c.get("found"),
                                    calendar=[d.isoformat() for d in c.get("calendar") or []],
                                    templates=None if c.get("templates") is None else [d.isoformat() for d in c["templates"]],
                                    read="templates" in c, support=c["support"].isoformat() if c.get("support") else None,
                                    rooms=[f.get("room") for f in c["forms"]] if "forms" in c else None) for c in order(cands.values())])
        bridge.close()


# ---------------------------------------------------------------------------------------------------------------------
# the words
# ---------------------------------------------------------------------------------------------------------------------
def _day_words(day: str | None, email_day: str | None) -> str:
    """'Dec 7 (the email's day)', 'Dec 6 (the day before the email)', 'Dec 4 (3 days before the email)', 'Jan 5'."""
    d, e = _date(day), _date(email_day)
    if d is None:
        return ""
    said = f"{d:%b} {d.day}" + (f", {d.year}" if e and d.year != e.year else "")
    if e is None:
        return said
    gap = (e - d).days
    if gap == 0:
        return f"{said} (the email's day)"
    if gap == 1:
        return f"{said} (the day before the email)"
    if gap == -1:
        return f"{said} (the day after the email)"
    return f"{said} ({abs(gap)} days {'before' if gap > 0 else 'after'} the email)"


def unsure(result: dict | None) -> str | None:
    """Why a matched job is not sure (Task 67), in a few words, or None when it is sure (or there is no match)."""
    if result and result.get("status") == "match" and result.get("strength") == "number":
        return "it was found by the house number alone"
    if not result or result.get("status") != "match" or result.get("strength") != "weak":
        return None
    if result.get("template"):
        return f"its template is dated {_day_words(result['template'], result.get('email_day'))}"
    return "it has no template date" if result.get("template_read") else "its template date was not read"


def by_room(forms: list, said) -> str | None:
    """What a job's Details forms say of one thing: once when they all say the same, else each value with its rooms: 'Tall (Kitchen), 4" (Bath)'.
    None when no form says anything of it."""
    values = {}
    for f in forms:
        if said(f):
            values.setdefault(said(f), []).append(f.get("room"))
    if len(values) == 1 and len(next(iter(values.values()))) == len(forms):
        return next(iter(values))
    return ", ".join(v + (f" ({', '.join(dict.fromkeys(r for r in rooms if r))})" if any(rooms) else "") for v, rooms in values.items()) or None


def line(result: dict | None, area: str | None = None) -> str | None:
    """The one line for the report, the email and the chat (plain text; the link is beside it, see `link`). With a Details form for each room and
    no room told by `area`, it names each one's value: it said "backsplash not given" of a kitchen whose form had it (Task 84, 2026-12-24)."""
    if result is None:
        return None
    if result["status"] == "not reached":
        return "Moraware: not reached"
    if result["status"] != "match":
        def one(c):
            bits = [c["list"] or "no list"]
            if c.get("template"):
                bits.append(f"template {_day_words(c['template'], None)}")
            elif c.get("template_read"):
                bits.append("no template date")
            else:
                bits.append(c["created"] or "no date")
            return f"{c['name']} ({', '.join(bits)})"
        names = ", ".join(one(c) for c in result.get("candidates") or [])
        return "Moraware: no sure match" + (f"; candidates: {names}" if names else f" ({result.get('why')})")
    if unsure(result):
        return (f"Moraware: job not sure: {result['name']} ({result['list'] or 'no list'}), {unsure(result)}; "
                "nothing is taken from it")
    form = form_for(result, area)
    forms = [form] if form else result.get("forms") or []
    bits = [f"Moraware: {result['name']} ({result['list'] or 'no list'})"]
    if result.get("note"):
        bits[0] += f", {result['note']}"
    if result.get("said"):
        how = "its house number and its template date" if NUMBER in (result.get("matched_by") or []) else "its template date"
        bits.append(f'found by {how} (the email says "{result["said"]}")')
    if result.get("template"):
        bits.append(f"template {_day_words(result['template'], result.get('email_day'))}")
    bits.append(f"backsplash {by_room(forms, lambda f: f.get('backsplash')) or 'not given'}")
    bits.append(f"sink {by_room(forms, lambda f: ' '.join(x for x in (f.get('sink_type'), f.get('sink_installed')) if x)) or 'not given'}")
    return ", ".join(bits)


def short_line(result: dict | None, area: str | None = None) -> str | None:
    """The line for a live email to the templater (Task 75): "Moraware: Jane Doe, backsplash Tile, sink Customer's Sink
    (Jobsite)". Only for a sure match; no list, no template date, not how the sink goes in, and nothing that is not given.
    None in every other case."""
    if not result or result.get("status") != "match" or unsure(result):
        return None
    form = form_for(result, area) or {}
    return ", ".join([f"Moraware: {result['name']}"] + [f"{name} {form[key]}" for name, key in (("backsplash", "backsplash"), ("sink", "sink_type"))
                                                        if form.get(key)])


def link(result: dict | None) -> str | None:
    return result.get("url") if result and result.get("status") == "match" else None


def stored(result: dict | None) -> dict | None:
    """What the job record keeps with each template: the match, how sure it is, and the fields read, at that time."""
    if result is None:
        return None
    keep = ("status", "why", "strength", "job_id", "url", "name", "list", "account", "salesperson", "created", "matched_by",
            "said", "found", "template", "template_read", "email_day", "note", "forms", "candidates", "read_at")
    return {k: result[k] for k in keep if k in result}
