"""The files of the CNC programs under their own names, in a folder on the shop's own PC.

The job record keeps every file once, under its SHA-256. A copy of the record in a folder (a `dir:` store, or what a
tool brought home from the live one) is therefore hard to read by hand. `lay_out` writes beside it, for every program
of every PC:

    <folder>/<part>named/<pc>/<program>/<the file's name>     its newest program, layout and CAM drawing
    <folder>/<part>named/<pc>/<program>/CNC report.txt        the report of its last check, when it was checked
    <folder>/<part>named/<pc>/<program>/CNC check.png         the sheet of that check
    <folder>/<part>named/<pc>/_programs.tsv                   every program in one list: when it was saved, which files
                                                              are there, whose job it was taken for, and its counts

It reads only the folder it is given: nothing here talks to the service or to a cloud. It deletes nothing, and a file
that is there already with the same bytes is left alone, so it can be run again after every "bring home".

The names come from another PC and are treated so: each is made into one plain file name (service/inbox.py:
file_name), a name Windows keeps for a device gets an underscore, and a hash that is not a SHA-256 is not opened.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from service import inbox

RESERVED = {"con", "prn", "aux", "nul"} | {f"com{k}" for k in range(1, 10)} | {f"lpt{k}" for k in range(1, 10)}
REPORT, PICTURE, LIST = "CNC report.txt", "CNC check.png", "_programs.tsv"
HEAD = ("saved (UTC)", "program", "files", "whose job", "CRITICAL", "WARNING", "CHECK", "came")


def plain(stem) -> str | None:
    """A program's name as a folder name: one path part, never a device name. None when nothing is left of it."""
    name = inbox.file_name(str(stem or "") + ".mpf")
    if name is None:
        return None
    stem = name[:-4]
    return "_" + stem if stem.split(".")[0].casefold() in RESERVED else stem


def _put(source: Path, target: Path, out: dict) -> bool:
    """Copies one stored file to its name, unless it is there with the same bytes. Returns whether it is there now."""
    if not re.fullmatch(r"[0-9a-f]{64}", source.name) or not source.is_file():
        out["missing"] += 1
        return False
    data = source.read_bytes()
    try:
        if target.is_file() and target.stat().st_size == len(data) and target.read_bytes() == data:
            return True
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, target)
    except OSError:                                  # a path too long for this PC, a file held open: counted, not fatal
        out["failed"] += 1
        return False
    out["written"] += 1
    return True


def lay_out(folder, part: str = "") -> dict:
    """Writes the programs of one part of a copied job record ("" the real one, "test/" the test uploads) under their
    names. Returns dict(where, programs, files, written, missing, failed, checked, pcs): how many programs and files
    are laid out now, how many files were written by this call, how many the copy lacks, how many could not be
    written, how many programs have a report, and the PCs."""
    base = Path(folder) / part if part else Path(folder)
    out = dict(where=str(base / "named"), programs=0, files=0, written=0, missing=0, failed=0, checked=0, pcs=[])
    lists = {}
    for path in sorted((base / "programs").glob("*/*.json")):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pc, stem = path.parent.name, plain(rec.get("name") if isinstance(rec, dict) else None)
        if stem is None or not re.fullmatch(r"[a-z0-9-]+", pc):
            continue
        newest = {ext: rows[-1] for ext, rows in (rec.get("files") or {}).items() if ext in inbox.EXTS and rows}
        if not newest:
            continue
        target = base / "named" / pc / stem
        have = []
        for ext in inbox.EXTS:
            a = newest.get(ext)
            if a is None:
                continue
            name = inbox.file_name(a.get("name"))
            if name is None or os.path.splitext(name)[1] != ext or name[:-len(ext)].split(".")[0].casefold() in RESERVED:
                name = stem + ext
            if _put(base / "files" / str(a.get("sha256")), target / name, out):
                have.append(ext[1:])
                out["files"] += 1
        ver = (rec.get("versions") or {}).get(rec.get("decided") or "") or {}
        if ver.get("report") and _put(base / "files" / str(ver["report"]), target / REPORT, out):
            out["checked"] += 1
        if ver.get("picture"):
            _put(base / "files" / str(ver["picture"]), target / PICTURE, out)
        counts = ver.get("counts") or {}
        saved = (newest.get(".mpf") or max(newest.values(), key=lambda a: str(a.get("mtime") or ""))).get("mtime") or ""
        verdict = inbox.whose(ver) if ver else ("not checked yet" if ".mpf" in newest else "no program: not checked")
        came = "asked for" if ver.get("asked") else "first day" if ver.get("initial") else ""
        lists.setdefault(pc, []).append((saved, stem, " ".join(have), verdict, *(str(counts.get(lv, "")) for lv in ("CRITICAL", "WARNING", "CHECK")),
                                         came))
        out["programs"] += 1
    for pc, rows in sorted(lists.items()):
        rows.sort(key=lambda r: (r[0], r[1].casefold()))
        text = "".join("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row) + "\n" for row in [HEAD] + rows)
        target = base / "named" / pc / LIST
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8", newline="\n")
        out["pcs"].append(pc)
    return out
