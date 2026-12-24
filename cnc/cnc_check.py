#!/usr/bin/env python3
"""CNC check v0.23: checks the program the CNC programmer sends to the saw, before anything is cut.

    python cnc/cnc_check.py <program.mpf> [<layout.dxf>] [--json] [--picture <png>] [--machine <json>]
                            [--templates <facts.json or folder> ...] [--stored <n>] [--so-far <json>] [--named <customer>]
                            [--known <json>] [--save <n>]
    python cnc/cnc_check.py <folder> [--json] [--pictures <folder>] [--machine <json>] [--templates ...] [--so-far <json>]
    python cnc/cnc_check.py <program.mpf> [<layout.dxf>] --shapes | --joints

One program: the report as text, or with --json as data; --picture also draws its sheet. Without a layout the program
and the order of its cuts are still checked, and a NOTE says that the geometry checks did not run.
A folder: every program in it, each with the layout of the same file name; layouts with no program are listed and not
checked. With --templates the programs are checked in the order they were sent, each knowing what the ones before cut.

--templates: the stored templates, as the facts the template checker writes for each (its --facts output, or its
--json output, or a record with the facts and the time the template came in). Each outline of the layout is looked up
in them by its shape; the checks A1, A6 and A9 and the checklist of each area need them.
--stored: how many templates the store holds in all, when --templates gives only the few that can fit (a store with an
index: the service). The report then counts the whole store, as it does when every template is given.
--named: the caller holds this program to be a job of this customer, by its file name (a store that sorts programs by
whose job they are: the service). When no outline of the layout fits a template, the report says so in a CHECK (T4).
--known: what the caller knows of the job of a program that no drawing of the templater's fits (Task 71): what Moraware's
forms say of the wall, the faucet and the sink. The checks M1 and M2 run with it, and only then (cnc/known.py).
--save: which save of this program it is (the caller counts them): the sheet's header says "2nd save" (Task 73).
--so-far: what has been cut so far: a JSON list of the records of earlier programs (the `record` block of this check's
--json output). A piece that an earlier program already cut is a warning.
--joints: no check. Prints the program's name, the time it was sent and the mitered and seam edges of its pieces, as JSON: what the
other programs of its job are told (Task 73; in --so-far, the `joints` of a record). The records of programs of the same job count
for that whether they were sent earlier or later.
--shapes: no check. Prints the program's name, the time it was sent and the area and size of each outline of its layout,
as JSON: what a store of many templates is asked with, to find the few templates worth giving to --templates.

It reads the program (.mpf), the layout (.dxf), those two, and of the CAM's own drawing (.asd) beside the program the
blade and the texts (cnc/asd.py). All of them are untrusted input and are only ever read as data. Every finding is a
measurement made by code. The same input always gives the same report, byte for byte.
"""
CNC_VERSION = "0.23"         # keep in step with the first docstring line (a test checks it)

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:                 # run as a script, with or without -I: the package is the folder this file is in
    sys.path.insert(0, ROOT)


def check(program_path, layout_path=None, machine_file=None, templates=None, so_far=None, stored=None, named=None, asd_path=None,
          known=None, only_read=False, save=None) -> dict:
    """Reads a program and, when given, its layout, and runs every check. Returns everything the report, the data and
    the picture are made from.
    templates: the stored templates: a template.Store, or a list of facts (JSON data); None: none were given, and the
    checks that need the templater's drawing say so. so_far: the records of the programs checked before this one.
    stored: how many templates the whole store holds, when `templates` is only the few that can fit.
    named: the customer whose name the caller found in the program's file name (T4). asd_path: the CAM's drawing with
    the program; None: the .asd beside the program, if any (Task 53: the blade the checks use is read from it).
    known: what the caller knows of the job of a program with no template (cnc/known.py: read); None: not given. save: which
    save of this program it is, as the caller counted them (Task 73: the sheet's header says "2nd save"); None: not given.
    only_read: the files are read and the order of the cuts worked out, and no check runs (Task 73: joints_of)."""
    import dataclasses

    from cnc import asd, checks, layout, limits, link, mpf, sequence, template
    from cnc import machine as machines

    m, overridden = machines.load(machine_file or os.environ.get("CNC_MACHINE"))
    usual = (m.blade_radius, m.blade_kerf)
    found = asd.blade(asd_path or asd.beside(program_path))
    blade = dict(name=None, kerf=m.blade_kerf, radius=m.blade_radius, source="usual", asd=bool(asd_path or asd.beside(program_path)))
    if found is not None:
        blade.update(name=found["name"], kerf=found["kerf"], radius=found["radius"], source="asd", how=found["how"])
        if abs(found["radius"] - m.blade_radius) > 0.0005 or abs(found["kerf"] - m.blade_kerf) > 0.0005:
            m = dataclasses.replace(m, blade_radius=found["radius"], blade_kerf=found["kerf"])
            overridden = list(overridden) + [k for k in ("blade_radius", "blade_kerf") if k not in overridden]
    prog = mpf.read(program_path)
    if len(prog.ops) > limits.MAX_STEPS:
        raise ValueError(f"the program has {len(prog.ops)} cuts, more than the {limits.MAX_STEPS} the check takes")
    said = asd.texts(asd_path or asd.beside(program_path))          # Task 73: his words, some of which stand only there
    lay = layout.read(layout_path, cuts=cut_lines(prog), jets=cut_lines(prog, "jet"), said=said) if layout_path else None
    thickness = prog.thickness if prog.thickness is not None else limits.USUAL_THICKNESS
    st = sequence.study(prog, lay, m, thickness, names=False)
    store = templates if templates is None or isinstance(templates, template.Store) else template.store(templates)
    if store is not None and stored:
        store.total = int(stored)
    if store is not None and lay is not None:
        link.link(st, store, prog.name)      # which piece of which template each outline is
    link.mark_tall(st)                       # the tall splashes, and whether this program cuts them
    sequence.name(st)                        # the letters, now that it is known what is cut
    job = checks.Job(prog=prog, lay=lay, st=st, machine=m, thickness=thickness, store=store, so_far=list(so_far or []),
                     named=str(named).strip() or None if named else None, blade=dict(blade, usual=list(usual)), known=known)
    findings = [] if only_read else checks.run(job)
    return dict(version=CNC_VERSION, prog=prog, lay=lay, st=st, job=job, machine=m, overridden=overridden, thickness=thickness,
                findings=findings, save=save, program_file=os.path.basename(program_path),
                layout_file=os.path.basename(layout_path) if layout_path else None)


def cut_lines(prog, kind: str | None = None) -> list:
    """The program's blade cuts and waterjet runs as lines, for the layout reader (an arrow along which a cut runs is no
    dimension of the CNC programmer's, Task 49); kind="jet": the waterjet runs only (a cut-out on a template layer is read
    when the waterjet cuts round it, Task 51)."""
    from shapely.geometry import LineString
    out = []
    for op in prog.ops:
        if op.kind == "pierce" or (kind is not None and op.kind != kind):
            continue
        pts = op.points()
        if len(pts) > 1:
            out.append(LineString(pts))
    return out


def shapes(program_path, layout_path=None) -> dict:
    """What a store of templates is asked with before the check: the program's name, when it was sent, and (square
    inches, long side, short side, a plain strip?) for each outline of the layout (link.shapes_of); and the box of each
    outline and of the slab (`boxes`, Task 49, and `slab_box`, Task 78: which earlier programs may have cut stone at the same
    place, as the slab lies or turned)."""
    from cnc import layout, link, mpf

    prog = mpf.read(program_path)
    lay = layout.read(layout_path, cuts=cut_lines(prog), jets=cut_lines(prog, "jet")) if layout_path else None
    rows = link.shapes_of(lay) if lay is not None else []
    boxes = [[round(v, 3) for v in o.poly.bounds] for o in lay.outlines] if lay is not None else []
    return dict(program=prog.name, sent=prog.sent, shapes=[[round(a, 4), round(b, 4), round(c, 4), bool(strip)] for a, b, c, strip in rows],
                boxes=boxes, slab_box=lay.slab_box() if lay is not None else None)


def joints_of(program_path, layout_path=None, machine_file=None) -> dict:
    """What the other programs of a job are told of this one (Task 73): its name, when it was sent, and the mitered and seam
    edges of its pieces (joints.rows). No check runs."""
    from cnc import joints

    res = check(program_path, layout_path, machine_file, only_read=True)
    return dict(program=res["prog"].name, sent=res["prog"].sent, joints=joints.rows(res["job"]))


def pairs(folder) -> tuple:
    """The programs of a folder, each with the layout of the same file name: ([(program, layout or None)], [layouts
    with no program]), by name."""
    names = sorted(os.listdir(folder), key=lambda n: (n.lower(), n))
    stems = {}
    for n in names:
        stem, ext = os.path.splitext(n)
        if ext.lower() in (".mpf", ".dxf") and os.path.isfile(os.path.join(folder, n)):
            stems.setdefault(stem.lower(), {}).setdefault(ext.lower(), os.path.join(folder, n))
    progs = [(d[".mpf"], d.get(".dxf")) for d in stems.values() if ".mpf" in d]
    alone = [d[".dxf"] for d in stems.values() if ".mpf" not in d]
    return progs, alone


def read_so_far(path) -> list:
    """What has been cut so far, from a JSON file: a list of records, or {"programs": [...]}."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("programs") or data.get("records") or []
    if not isinstance(data, list):
        raise ValueError("the file of what has been cut so far is not a list of records")
    return [h for h in data if isinstance(h, dict)]


def main(argv) -> int:
    from cnc import areas, known, mpf, report, template

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("program", help="a program (.mpf), or a folder of programs and layouts")
    ap.add_argument("layout", nargs="?", help="the program's layout (.dxf)")
    ap.add_argument("--json", action="store_true", help="print the report as data")
    ap.add_argument("--picture", metavar="PNG", help="draw the program's sheet to this file")
    ap.add_argument("--pictures", metavar="FOLDER", help="with a folder: draw every program's sheet into this folder")
    ap.add_argument("--machine", metavar="JSON", help="a file of machine numbers in place of the usual ones")
    ap.add_argument("--templates", metavar="JSON", nargs="+", help="the stored templates: facts files, or folders of them")
    ap.add_argument("--stored", metavar="N", type=int, help="how many templates the store holds in all, when --templates gives a few")
    ap.add_argument("--so-far", metavar="JSON", dest="so_far", help="what has been cut so far: the records of earlier programs")
    ap.add_argument("--named", metavar="CUSTOMER", help="the customer whose name the caller found in the program's file name")
    ap.add_argument("--known", metavar="JSON", help="what is known of the job of a program with no template: Moraware's forms")
    ap.add_argument("--save", metavar="N", type=int, help="which save of this program it is: the sheet's header says so from the 2nd on")
    ap.add_argument("--shapes", action="store_true", help="no check: print the name, the send time and the outlines' sizes as JSON")
    ap.add_argument("--joints", action="store_true", help="no check: print the name, the send time and the mitered and seam edges as JSON")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")

    def draw(res, png):
        from cnc import picture
        return picture.sheet(res, png)

    try:
        store = template.load(args.templates) if args.templates else None
        so_far = read_so_far(args.so_far) if args.so_far else []
        given = known.read(args.known) if args.known else None
    except (OSError, ValueError) as exc:
        print(f"Not checked: {exc}", file=sys.stderr)
        return 1
    if os.path.isdir(args.program):
        if args.layout or args.picture:
            ap.error("with a folder, give no layout and use --pictures")
        progs, alone = pairs(args.program)
        if store is not None:            # in the order they were sent: each program knows what the ones before it cut
            def sent(pair):
                try:
                    return mpf.read(pair[0]).sent or ""
                except (OSError, ValueError):
                    return ""
            order = sorted(range(len(progs)), key=lambda k: (sent(progs[k]), k))
        else:
            order = list(range(len(progs)))
        results, refused = {}, []
        of_job = {}                      # Task 73: the joints of every program of the folder, for the others of its job, sent earlier or later
        for k in order if len(progs) > 1 else []:
            try:
                of_job[k] = joints_of(*progs[k], args.machine)
            except Exception:            # noqa: BLE001  (its own check says what is wrong with it)
                continue
        for k in order:
            mpf_path, dxf_path = progs[k]
            try:
                mine = {h.get("program") for h in so_far if h.get("joints") is not None}
                more = [dict(j, pieces=[]) for q, j in of_job.items() if q != k and j["joints"] and j["program"] not in mine
                        and areas.same_job(j, of_job.get(k) or {})]
                res = check(mpf_path, dxf_path, args.machine, store, more + so_far, args.stored)
            except ValueError as exc:    # far too big to be a program: said, and the others are still checked
                refused.append(f"{os.path.basename(mpf_path)}: {exc}")
                continue
            if res["job"].record:
                so_far = so_far + [res["job"].record]
            if args.pictures:
                os.makedirs(args.pictures, exist_ok=True)
                res["picture"] = draw(res, os.path.join(args.pictures, os.path.splitext(os.path.basename(mpf_path))[0] + ".png"))
            results[k] = res
        results = [results[k] for k in sorted(results)]
        lonely = [os.path.basename(p) for p in alone]
        if args.json:
            print(json.dumps(dict(version=CNC_VERSION, programs=[report.to_dict(r) for r in results], layouts_without_program=lonely,
                                  not_checked=refused), ensure_ascii=False, indent=1))
        else:
            for res in results:
                sys.stdout.write(report.text(res) + "\n" + "=" * 100 + "\n")
            print(f"{len(results)} programs checked." if len(results) != 1 else "1 program checked.")
            print("Layouts with no program (listed, not checked): " + ("; ".join(lonely) if lonely else "none"))
            for line in refused:
                print(f"Not checked: {line}")
        return 1 if refused else 0
    if args.pictures:
        ap.error("--pictures goes with a folder; for one program use --picture")
    if not os.path.isfile(args.program):
        print(f"No such program: {os.path.basename(args.program)}", file=sys.stderr)
        return 1
    if args.layout and not os.path.isfile(args.layout):
        print(f"No such layout: {os.path.basename(args.layout)}", file=sys.stderr)
        return 1
    if args.shapes or args.joints:
        try:
            print(json.dumps((joints_of if args.joints else shapes)(args.program, args.layout), ensure_ascii=False))
        except (OSError, ValueError) as exc:
            print(f"Not read: {exc}", file=sys.stderr)
            return 1
        return 0
    try:
        res = check(args.program, args.layout, args.machine, store, so_far, args.stored, args.named, known=given, save=args.save)
    except ValueError as exc:            # a machine file the check cannot take, or a program far too big to be one
        print(f"Not checked: {exc}", file=sys.stderr)
        return 1
    if args.picture:
        res["picture"] = draw(res, args.picture)
    if args.json:
        data = report.to_dict(res)
        if args.picture:
            data["picture"] = res["picture"]
        print(json.dumps(data, ensure_ascii=False, indent=1))
    else:
        sys.stdout.write(report.text(res))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
