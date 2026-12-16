"""Moraware, read only (Task 38, 2026-12-15): the job of the templater's email in the shop's CRM, found through the
shop's own bridge to Moraware, and the fields of its Details form the checks use.

    lookup(subject, email_text, customers, when)  ->  {"status": "match" | "none" | "not reached", ...}

How the job is found (the shop's words: the templater always names the customer or the address in the subject):
  - the queries: the subject (and the customer part of each drawing's file name), cut into a name ("Pat Q") and an
    address ("414 Birch", also a partial one); the email's text only when those give nothing;
  - the candidates: jobs matched by name (the bridge's strength "strong", or every word of the name in the job's name,
    one slip allowed: `_name_fits`) or by address (the house number and the street in the job's address), created in
    the WINDOW_DAYS before the email;
  - one clear best: a job matched both ways; else the only one in "Leads with Layouts"; else the only one in the other
    open lists; a job in Dones or Canceled only when it is the only one, and then the line says so. Two or more close
    ones, or none: no job, and the answer says so with the candidates. Never a silent guess.

What is read of a job: its name, link, list, account, salesperson and the day it was created (the overview), and of
each Details form the fields in FIELDS. Nothing else: never a phone number, an email address, a contact or a note.

The bridge's address is the setting MORAWARE_BRIDGE_URL (https). Not set: off, and the checks go on as before. A key,
when the bridge asks for one, is MORAWARE_BRIDGE_KEY, sent as X-Api-Key and never logged. The whole lookup has
MORAWARE_BUDGET seconds (8): slow or failing, the check goes on and says "Moraware not reached". Logs carry counts and
timings, never a name. Nothing is ever written to Moraware: the calls below are the only ones, and all of them read.
"""
from __future__ import annotations

import concurrent.futures
import datetime as dt
import logging
import os
import re
import time

log = logging.getLogger("moraware")

WINDOW_DAYS = 365              # 12 months (the shop, 2026-12-15); was 183 ("created within last 4-6 months"), and most misses were older
AFTER_DAYS = 7                 # a job created a few days after the email still counts (entered late)
FIRST_LIST = "Leads with Layouts"
OPEN_LISTS = ("Leads with Layouts", "Jobs", "Leads", "Measurement", "Jobs on Holds")
CLOSED_LISTS = ("Dones", "Canceled")
BUDGET_S = 8.0
CALL_S = 5.0
MAX_QUERIES = 2                # names and addresses, each
MAX_OVERVIEWS = 4              # jobs matched by name only are looked up one by one for their list and date
# the Details form: Moraware's field name -> ours. Nothing outside this list is ever kept.
FIELDS = {"Room type": "room", "Backsplash": "backsplash", "Sink Types": "sink_type", "Sink Installed As": "sink_installed",
          "Edge": "edge", "Material Name": "material", "Supplier": "supplier", "Sq Ft": "sq_ft"}
DETAILS_FORM = "Details"

# words of a subject that name the room, not the customer or the street
AREA_WORDS = set("""kitchen kitchens vanity vanities master bath baths bathroom bathrooms powder fireplace fireplaces hearth
surround mantel island bar bars laundry dry coffee pantry mudroom mud room jack jill and   upstairs downstairs
outdoor splash splashes backsplash backsplashes full height fh tall top tops remnant remnants slab slabs fp wet 
office desk shower showers tub deck sill sills window bench benches  walls cabinet cabinets area areas the of re fw
fwd test new revised revision rev updated update inch inches in ft feet sink sinks piece pieces sq sqft x range ranges
waterfall waterfalls peninsula nook stove oven cooktop part parts phase remake redo fix repair measure template templates
layout layouts drawing drawings dxf pdf photos pics pictures job jobs second first final""".split())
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


class Bridge:
    """The four read routes of the shop's bridge (the same ones its Moraware MCP server calls)."""

    def __init__(self, url: str, key: str = "", timeout: float = CALL_S):
        import httpx
        headers = {"X-Api-Key": key} if key else {}
        self.http = httpx.Client(base_url=url, timeout=timeout, headers=headers, follow_redirects=False)

    def _json(self, response):
        if SESSION_LOST.search(response.text or ""):
            raise SessionLost("Moraware's session was lost (its user signed in elsewhere)")
        if response.status_code != 200:
            raise Unreachable(f"HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError:
            raise Unreachable("not JSON") from None

    def by_name(self, name: str, limit: int = 10) -> dict:
        return self._json(self.http.post("/api/checkbot/find-job-by-name", json={"job_name": name, "limit": limit}))

    def by_address(self, text: str, limit: int = 10) -> dict:
        return self._json(self.http.get("/api/jobs/by-address", params={"text": text, "limit": limit}))

    def overview(self, job_id: int) -> dict:
        return self._json(self.http.get(f"/api/job/{int(job_id)}/overview"))

    def details(self, job_id: int) -> dict:
        return self._json(self.http.get("/api/jobinfo/job-details", params={"jobId": int(job_id)}))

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


def _tokens(text: str | None) -> list:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _address_fits(query: str, address: str | None) -> bool:
    """The job's address has the query's house number and each of its street words (one slip allowed; the last word
    may be cut short)."""
    if not address:
        return False
    num, *street = query.split()
    have = _tokens(address)
    if num.lower() not in have:
        return False
    words = [w for w in (re.sub(r"[^a-z0-9]", "", s.lower()) for s in street) if w]
    if not words:
        return False
    return (all(any(_close(w, h) for h in have) for w in words[:-1])
            and any(h.startswith(words[-1]) or _close(words[-1], h) for h in have))


def _name_fits(query: str, name: str | None) -> bool:
    """A job's name fits the subject's name when each word of it is in the job's name (one slip allowed in a long
    word; one letter matches a word it begins: "Pat Q"). The job's name may say more ("_personal house", "and
    Robin"). Two words at least: one name alone is the bridge's own "strong" or nothing."""
    words, have = _tokens(query), _tokens(name)
    if len(words) < 2 or not any(len(w) >= 3 for w in words):
        return False
    return all(any((len(w) == 1 and h.startswith(w)) or (len(w) > 1 and _close(w, h)) for h in have) for w in words)


def _candidate(job_id, **kw) -> dict:
    return dict(job_id=int(job_id), name=kw.get("name"), url=kw.get("url"), list=kw.get("list"), account=kw.get("account"),
                salesperson=kw.get("salesperson"), created=kw.get("created"), by=set())


def choose(cands: list, when: dt.date) -> dict:
    """The one clear best job, or none with why and the candidates."""
    def recent(c):
        d = _date(c.get("created"))
        return d is not None and when - dt.timedelta(days=WINDOW_DAYS) <= d <= when + dt.timedelta(days=AFTER_DAYS)

    def short(cs):
        return [dict(name=c["name"], list=c["list"], created=c["created"], url=c["url"]) for c in cs[:4]]

    if not cands:
        return dict(status="none", why="no job found by the name or the address", candidates=[])
    fresh = [c for c in cands if recent(c)]
    if not fresh:
        return dict(status="none", why=f"no job created in the {WINDOW_DAYS // 30} months before the email", candidates=short(cands))
    both = [c for c in fresh if {"name", "address"} <= c["by"]]
    if len(both) == 1:
        return dict(status="match", job=both[0], note=None)
    if len(both) > 1:
        return dict(status="none", why="two or more jobs match both the name and the address", candidates=short(both))
    for tier in ([FIRST_LIST], [x for x in OPEN_LISTS if x != FIRST_LIST]):
        here = [c for c in fresh if c["list"] in tier]
        if len(here) == 1:
            return dict(status="match", job=here[0], note=None)
        if len(here) > 1:
            return dict(status="none", why="two or more close candidates", candidates=short(here))
    rest = [c for c in fresh if c["list"] not in OPEN_LISTS]
    if len(rest) == 1:
        return dict(status="match", job=rest[0], note=f"the only match, in {rest[0]['list'] or 'no list'}")
    return dict(status="none", why="two or more close candidates", candidates=short(rest))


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
           cfg: dict | None = None) -> dict | None:
    """The job of one email. None when the bridge is not set (off). Never raises; never takes longer than the budget."""
    cfg = cfg or settings()
    if not cfg["url"]:
        return None
    when = when or dt.datetime.now(dt.timezone.utc).date()
    t0 = time.monotonic()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        try:
            out = pool.submit(_lookup, subject, email_text, list(customers), when, cfg).result(timeout=cfg["budget"])
        except SessionLost:              # signed out by a sign-in elsewhere: the bridge signs in again on the next call, once
            left = cfg["budget"] - (time.monotonic() - t0)
            if left < 1.0:
                raise
            log.info("moraware: the session was lost; asking once more")
            out = pool.submit(_lookup, subject, email_text, list(customers), when, cfg).result(timeout=left)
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
    log.info("moraware: %s in %.2f s (%s calls)", out["status"], out["seconds"], out.get("calls"))
    return out


def _lookup(subject, email_text, customers, when, cfg) -> dict:
    bridge = make_bridge(cfg)
    calls = 0
    try:
        names, addresses = queries(subject, customers)
        if not names and not addresses:
            names, addresses = queries(None, (), email_text)
        if not names and not addresses:
            return dict(status="none", why="the subject names no customer and no address", candidates=[], calls=0)
        cands: dict[int, dict] = {}
        for q in addresses:
            calls += 1
            for m in (bridge.by_address(q).get("Matches") or []):
                if not _address_fits(q, m.get("Address")):
                    continue
                c = cands.setdefault(int(m["JobId"]), _candidate(m["JobId"], name=m.get("JobName"), url=m.get("JobUrl"),
                                                                list=m.get("List") or m.get("Process"), account=m.get("Account"),
                                                                salesperson=m.get("Salesperson"), created=m.get("CreationDate")))
                c["by"].add("address")
        for q in names:
            calls += 1
            for m in (bridge.by_name(q).get("Matches") or []):
                if (m.get("NameMatchStrength") or "").lower() != "strong" and not _name_fits(q, m.get("CustomerName")):
                    continue
                c = cands.setdefault(int(m["JobId"]), _candidate(m["JobId"], name=m.get("CustomerName"), url=m.get("LeadUrl"),
                                                                created=m.get("CreationDate")))
                c["by"].add("name")
        looked = 0
        for c in sorted(cands.values(), key=lambda c: str(c.get("created") or ""), reverse=True):
            # matched by name only: the list and the true date from the overview; not for a job the name search already
            # dates before the window (it cannot be chosen)
            d = _date(c.get("created"))
            if d is not None and d < when - dt.timedelta(days=WINDOW_DAYS):
                continue
            if c["list"] is None and looked < MAX_OVERVIEWS:
                looked += 1
                calls += 1
                ov = bridge.overview(c["job_id"])
                acc = ov.get("Account") if isinstance(ov.get("Account"), dict) else {}
                c.update(name=ov.get("JobName") or c["name"], url=ov.get("JobUrl") or c["url"], list=ov.get("List") or ov.get("Process"),
                         account=acc.get("AccountName"), salesperson=ov.get("Salesperson"), created=ov.get("CreationDate") or c["created"])
        pick = choose(sorted(cands.values(), key=lambda c: str(c.get("created") or ""), reverse=True), when)
        pick["calls"] = calls
        if pick["status"] != "match":
            return pick
        job = pick.pop("job")
        calls += 1
        forms = details_forms(bridge.details(job["job_id"]))
        return dict(status="match", job_id=job["job_id"], url=job["url"], name=job["name"], list=job["list"], account=job["account"],
                    salesperson=job["salesperson"], created=job["created"], matched_by=sorted(job["by"]), note=pick.get("note"),
                    forms=forms, calls=calls)
    finally:
        bridge.close()


# ---------------------------------------------------------------------------------------------------------------------
# the words
# ---------------------------------------------------------------------------------------------------------------------
def line(result: dict | None, area: str | None = None) -> str | None:
    """The one line for the report, the email and the chat (plain text; the link is beside it, see `link`)."""
    if result is None:
        return None
    if result["status"] == "not reached":
        return "Moraware: not reached"
    if result["status"] != "match":
        names = ", ".join(f"{c['name']} ({c['list'] or 'no list'}, {c['created'] or 'no date'})" for c in result.get("candidates") or [])
        return "Moraware: no sure match" + (f"; candidates: {names}" if names else f" ({result.get('why')})")
    form = form_for(result, area) or {}
    bits = [f"Moraware: {result['name']} ({result['list'] or 'no list'})"]
    if result.get("note"):
        bits[0] += f", {result['note']}"
    bits.append(f"backsplash {form.get('backsplash') or 'not given'}")
    sink = " ".join(x for x in (form.get("sink_type"), form.get("sink_installed")) if x)
    bits.append(f"sink {sink or 'not given'}")
    return ", ".join(bits)


def link(result: dict | None) -> str | None:
    return result.get("url") if result and result.get("status") == "match" else None


def stored(result: dict | None) -> dict | None:
    """What the job record keeps with each template: the match and the fields read, at that time."""
    if result is None:
        return None
    keep = ("status", "why", "job_id", "url", "name", "list", "account", "salesperson", "created", "matched_by", "note",
            "forms", "candidates", "read_at")
    return {k: result[k] for k in keep if k in result}
