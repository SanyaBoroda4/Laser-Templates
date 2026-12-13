#!/usr/bin/env python3
"""CNC check v0.1: checks the program the CNC programmer sends to the saw, before anything is cut.

    python cnc/cnc_check.py <program.mpf> [<layout.dxf>] [--json] [--picture <png>] [--machine <json>]
    python cnc/cnc_check.py <folder> [--json] [--pictures <folder>] [--machine <json>]

One program: the report as text, or with --json as data; --picture also draws its sheet. Without a layout the program
and the order of its cuts are still checked, and a NOTE says that the geometry checks did not run.
A folder: every program in it, each with the layout of the same file name; layouts with no program are listed and not
checked.

It reads the program (.mpf) and the layout (.dxf), and nothing else: the CAM's own drawing cannot be read without the
CAM and is kept for the record only. Both files are untrusted input and are only ever read as text.
Every finding is a measurement made by code. The same files always give the same report, byte for byte.
"""
CNC_VERSION = "0.1"          # keep in step with the first docstring line (a test checks it)

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:                 # run as a script, with or without -I: the package is the folder this file is in
    sys.path.insert(0, ROOT)


def check(program_path, layout_path=None, machine_file=None) -> dict:
    """Reads a program and, when given, its layout, and runs every check. Returns everything the report, the data and
    the picture are made from."""
    from cnc import checks, layout, limits, mpf, sequence
    from cnc import machine as machines

    m, overridden = machines.load(machine_file or os.environ.get("CNC_MACHINE"))
    prog = mpf.read(program_path)
    if len(prog.ops) > limits.MAX_STEPS:
        raise ValueError(f"the program has {len(prog.ops)} cuts, more than the {limits.MAX_STEPS} the check takes")
    lay = layout.read(layout_path) if layout_path else None
    thickness = prog.thickness if prog.thickness is not None else limits.USUAL_THICKNESS
    st = sequence.study(prog, lay, m, thickness)
    job = checks.Job(prog=prog, lay=lay, st=st, machine=m, thickness=thickness)
    findings = checks.run(job)
    return dict(version=CNC_VERSION, prog=prog, lay=lay, st=st, job=job, machine=m, overridden=overridden, thickness=thickness,
                findings=findings, program_file=os.path.basename(program_path),
                layout_file=os.path.basename(layout_path) if layout_path else None)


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


def main(argv) -> int:
    from cnc import report

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("program", help="a program (.mpf), or a folder of programs and layouts")
    ap.add_argument("layout", nargs="?", help="the program's layout (.dxf)")
    ap.add_argument("--json", action="store_true", help="print the report as data")
    ap.add_argument("--picture", metavar="PNG", help="draw the program's sheet to this file")
    ap.add_argument("--pictures", metavar="FOLDER", help="with a folder: draw every program's sheet into this folder")
    ap.add_argument("--machine", metavar="JSON", help="a file of machine numbers in place of the usual ones")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")

    def draw(res, png):
        from cnc import picture
        return picture.sheet(res, png)

    if os.path.isdir(args.program):
        if args.layout or args.picture:
            ap.error("with a folder, give no layout and use --pictures")
        progs, alone = pairs(args.program)
        results, refused = [], []
        for mpf_path, dxf_path in progs:
            try:
                res = check(mpf_path, dxf_path, args.machine)
            except ValueError as exc:    # far too big to be a program: said, and the others are still checked
                refused.append(f"{os.path.basename(mpf_path)}: {exc}")
                continue
            if args.pictures:
                os.makedirs(args.pictures, exist_ok=True)
                res["picture"] = draw(res, os.path.join(args.pictures, os.path.splitext(os.path.basename(mpf_path))[0] + ".png"))
            results.append(res)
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
    try:
        res = check(args.program, args.layout, args.machine)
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
