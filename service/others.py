"""Every manager's programs (Task 71): what can be known of a job when no template of the templater's fits its program.

The shop, 2026-12-21: "I want all the files from CNC checker to send to our newly created whatsapp group. I understand
that it will be different as agent does not have initial template files and maybe moraware job will be hard to find but
still I want all jobs to be analyzed to the best of agent knowledge using all possible resources".

What is used, in this order (service/inbox.py: run_other):
  1. the job in Moraware, by the program's own file name (moraware.lookup_program), read only;
  2. its Details forms: the backsplash, the faucet and the sink, each for the kitchen and for a vanity (`known`), for the
     CNC check's own M1 and M2 (cnc/known.py);
  3. its files in Moraware (`from_moraware`): a DXF there is read by the template checker and stored like a template. A
     PDF is counted and not read;
  4. the drawings of the other managers that reached the shop's email, stored without the templater's mark
     (POST /cnc/templates with `templater`), and those of 3: found by their shape, as the templater's own are;
  5. the program itself.

A drawing made with another template program is read through checker/legend.py. All of these files are untrusted: only a
process of its own ever opens one. Nothing here logs a name.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from service.review import child_env

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "checker" / "template_check.py"
LEGEND = ROOT / "checker" / "legend.py"
log = logging.getLogger("uvicorn.error")

READ_TIMEOUT_S = 60
LEGEND_TIMEOUT_S = 30
NOT_OTHER = 3                        # legend.py's exit code: the drawing is in the shop's own legend (or in none it knows)
MAX_DRAWINGS = 10                    # DXFs of one job in Moraware
MAX_DRAWING_BYTES = 8 * 1024 * 1024
SEEN = "state/moraware-files.json"   # {"files": {file id: sha256 or why not}}: each is fetched once

KITCHEN = r"kitchens?|kit"
VANITY = r"baths?|bathrooms?|vanit(?:y|ies)|master|powder|guest|jack|laundry"
ROOM = re.compile(rf"\b(?:(?P<kitchen>{KITCHEN})|(?P<vanity>{VANITY}))\b", re.I)


# ---------------------------------------------------------------------------------------------------------------------
# 2: the forms, room by room
# ---------------------------------------------------------------------------------------------------------------------
def said_for(text, room: str) -> str:
    """What a free text of the form says for one room ("kitchen" or "vanity"): 'Kitchen - Tile Bath - 4"' says 'Kitchen -
    Tile' for the kitchen and 'Bath - 4"' for a vanity; '3 holes 8" spread vanity, single for kitchen' the same way; a text that names no
    room is for both. "" when it names only the other room, or says nothing ("-")."""
    s = " ".join(str(text or "").split())
    if not re.search(r"\w", s):
        return ""
    if not ROOM.search(s):
        return s
    s = re.sub(rf"\s+(?=(?:{KITCHEN}|{VANITY})\s*[-:–])", ", ", s, flags=re.I)
    out, last = [], None
    for part in (p.strip() for p in re.split(r"[,;\n]+", s)):
        if not part:
            continue
        named = {k for m in ROOM.finditer(part) for k in ("kitchen", "vanity") if m.group(k)}
        last = named or last
        if last is None or room in last:
            out.append(part)
    return ", ".join(out)


def _forms_of(forms: list, room: str) -> list:
    """The Details forms that speak of a room: those of that room type, else those of no single room (Entire Project)."""
    def kind(f):
        m = ROOM.search(str(f.get("room") or ""))
        return None if m is None else "kitchen" if m.group("kitchen") else "vanity"
    own = [f for f in forms if kind(f) == room]
    return own or [f for f in forms if kind(f) is None]


def _wall_kind(said: str):
    try:
        from checker.template_check import crm_backsplash
        return crm_backsplash(said)
    except Exception:                                # noqa: BLE001  (never fails a check)
        return None


def known(crm: dict | None) -> dict:
    """What the CNC check is told of the job (cnc_check.py --known): from the forms of a sure job, else only that there is
    none. Two forms of one room that say different things say nothing."""
    sure = isinstance(crm, dict) and crm.get("status") == "match" and crm.get("strength") == "sure"
    out = dict(job=sure, wall={}, faucet={}, sink="", installed="")
    if not sure:
        return out
    forms = [f for f in crm.get("forms") or [] if isinstance(f, dict)]
    for room in ("kitchen", "vanity"):
        mine = _forms_of(forms, room)
        said = [s for s in (said_for(f.get("backsplash"), room) for f in mine) if s]
        kinds = {k for k in map(_wall_kind, said) if k}
        if len(kinds) == 1:
            kind = kinds.pop()
            out["wall"][room] = dict(behind=kind, said=next(s for s in said if _wall_kind(s) == kind)[:80])
        taps = list(dict.fromkeys(s for s in (said_for(f.get("faucet"), room) for f in mine) if s))
        if len(taps) == 1:
            out["faucet"][room] = taps[0][:120]
    for key, field in (("sink", "sink_type"), ("installed", "sink_installed")):
        values = list(dict.fromkeys(str(f[field]).strip() for f in forms if str(f.get(field) or "").strip() not in ("", "-", "N/A")))
        if len(values) == 1:
            out[key] = values[0][:80]
    return out


def has_forms(crm: dict | None) -> bool:
    """A sure job with a Details form that says anything at all: "Moraware's forms" is said of the check."""
    return bool(known(crm)["job"]) and any(str(v or "").strip(" -") for f in crm.get("forms") or [] if isinstance(f, dict) for v in f.values())


# ---------------------------------------------------------------------------------------------------------------------
# 3, 4: another templater's drawing
# ---------------------------------------------------------------------------------------------------------------------
def job_file(name: str) -> str:
    """The name such a drawing gets for the checker, which reads the job from it ("customer - area.dxf"): the other template
    program writes "Jane Roe.Page 2.dxf" and "Jane Roe - 12 Oak (BCK).Page 2.dxf"."""
    stem, ext = os.path.splitext(name)
    return (stem.replace(".", " ") if " - " in stem else stem.replace(".", " - ", 1)) + ext


def in_our_legend(path: Path) -> Path:
    """The drawing as the template checker reads it: the file itself, or its copy in the shop's legend, in a folder beside it,
    named so that the checker can read the job (job_file). Never raises: a file that cannot be read stays as it is, and
    the checker says so."""
    out = path.parent / "in the shop's legend" / job_file(path.name)
    try:
        out.parent.mkdir(exist_ok=True)
        done = subprocess.run([sys.executable, "-I", str(LEGEND), str(path), str(out)], capture_output=True, timeout=LEGEND_TIMEOUT_S,
                              env=child_env(), cwd=path.parent)
        return out if done.returncode == 0 and out.is_file() else path
    except (OSError, subprocess.SubprocessError):
        return path


def read_drawing(path: Path) -> dict | None:
    """The template checker's own result for one drawing (its facts are what the CNC check needs), or None."""
    try:
        done = subprocess.run([sys.executable, "-I", str(CHECKER), str(in_our_legend(path)), "--json"], capture_output=True,
                              timeout=READ_TIMEOUT_S, env=child_env(), cwd=path.parent)
        got = json.loads(done.stdout) if done.returncode == 0 else None
        return got if isinstance(got, dict) and isinstance(got.get("facts"), dict) else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def drawing_name(raw, k: int) -> str:
    """A name of plain characters for a file of Moraware's."""
    stem = os.path.splitext(str(raw or "").replace("\\", "/").rsplit("/", 1)[-1])[0]
    stem = " ".join(re.sub(r"[^A-Za-z0-9 ._()+,&'-]", " ", stem).split()).strip(" .")[:80]
    return (stem or f"drawing {k}") + ".dxf"


def from_moraware(store, crm: dict | None) -> dict:
    """The files of a sure job in Moraware, read only: each DXF not seen before is fetched, read by the template checker
    and stored like a template, without the templater's mark. Returns dict(dxf, pdf, other: how many the job has; new: how
    many drawings were stored now), or {} when there is no sure job or Moraware could not be asked. Never raises."""
    from service import moraware
    out = {}
    if not known(crm)["job"] or not crm.get("job_id"):
        return out
    cfg = moraware.settings()
    if not cfg["url"]:
        return out
    try:
        bridge = moraware.make_bridge(cfg)
        try:
            rows = [f for f in (bridge.files(crm["job_id"]) or {}).get("Files") or [] if isinstance(f, dict)]
            ext = [os.path.splitext(str(f.get("Name") or ""))[1].lower() for f in rows]
            out = dict(dxf=ext.count(".dxf"), pdf=ext.count(".pdf"), other=sum(1 for e in ext if e not in (".dxf", ".pdf")), new=0)
            seen = (store.get(SEEN) or {}).get("files") or {}
            todo = [f for f, e in zip(rows, ext) if e == ".dxf" and str(f.get("FileId")) not in seen][:MAX_DRAWINGS]
            got = {}
            with tempfile.TemporaryDirectory(prefix="moraware-", ignore_cleanup_errors=True) as tmp:
                items = []
                for k, f in enumerate(todo, 1):
                    if int(f.get("Size") or 0) > MAX_DRAWING_BYTES:
                        got[str(f.get("FileId"))] = "too big"
                        continue
                    data = bridge.file(f["FileId"], MAX_DRAWING_BYTES)
                    name = drawing_name(f.get("Name"), k)
                    path = Path(tmp) / f"f{k}" / name
                    path.parent.mkdir()
                    path.write_bytes(data)
                    res = read_drawing(path)
                    got[str(f.get("FileId"))] = "read" if res else "not a drawing the checker reads"
                    if res:
                        items.append(dict(name=name, data=data, result=res, crm=crm))
                if items:
                    out["new"] = store.store_templates(items, None, by=f"template-check {items[0]['result'].get('version')}", route="moraware",
                                                       drawn_by="Moraware")["templates"]
            if got:
                store.update(SEEN, lambda old: dict(old or dict(schema=1), files={**((old or {}).get("files") or {}), **got}))
        finally:
            bridge.close()
    except Exception as exc:                         # noqa: BLE001  (never fails a check)
        log.warning("cnc others: the job's files in Moraware were not read (%s)", type(exc).__name__)
    if out:
        log.info("cnc others: the job has %d DXF, %d PDF and %d other file(s) in Moraware, %d drawing(s) stored", out["dxf"], out["pdf"], out["other"],
                 out["new"])
    return out
