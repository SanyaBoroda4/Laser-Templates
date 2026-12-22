"""Reads the program the saw runs (.mpf): text in a Siemens-style dialect, written by the CAM's post for the machine.

What a program holds, in the order the machine runs it:
  - a header: lines such as `G4 0.2;FILE: ...`, CREATED, MODEL, POST, the versions, and PIQ with the time it was sent
  - the thickness: `SJ1_THICKNESS(1.25)`
  - the blade section (`T1 D1`, `S1700 M3`): each cut is a rapid to its start, a plunge (`G1 ... Z-0.125 F = 10.0`) and
    one straight cut (`G1 ... F = 110.0`); a miter cut is one line,
    `SJ11_MITERCUT_BLADE(x1, y1, x2, y2, plunge feed, cut feed, thickness, angle, ?, depth)`
  - the waterjet tilted to finish a mitered corner (Task 62): one line, `SJ12_MITERCUT_WATERJET("G41", x1, y1, x2, y2,
    feed, angle, ?, ?, thickness)`, a straight run from (x1, y1) to (x2, y2) on that side, at that angle, through; and in
    a waterjet run `SJ15_MITER_ANGLE(45.5)`, its tilt, between `SJ16_ARC_MITER_SET(1)` and `SJ16_ARC_MITER_SET(0)` (a
    setting: 1 right before such a run, 0 right after it)
  - the waterjet section (`T2 D1`): `SJ2_PIERCE` at the head's place is a pre-pierce; `SJ4_WATERJET_CUT_ON` to
    `SJ5_WATERJET_CUT_OFF` is one run of G1, G2 and G3 moves (arc centres as `I = AC(...) J = AC(...)`), with G41, G42
    or G40. The programmed path is the stone's edge; the control offsets the jet to the left (G41) or the right (G42)
    of its travel
  - a pause (Task 73): `MSG ("Remove leftover - Paused - Press Cycle Start to continue")` puts those words on the
    operator's screen, and `SJ8_PAUSEMACHINE` right after it stops the machine until he presses Cycle Start
  - the end: `SJ7_PUMP_STOP`, `PARKMACHINE`, `M30`

The reader never guesses and never stops: a line it does not know is kept, with its number, and nothing in it is
acted on. It reads as latin-1 and only ever treats the file as text.
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field

NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)"
_N = re.compile(r"\s*N\d+\s*")
_MACRO_ARGS = re.compile(r"([A-Z_][A-Z0-9_]*)\s*\((.*)\)\Z")
_MACRO = re.compile(r"[A-Z_][A-Z0-9_]*\Z")
_WORD = [(re.compile(p + r"\Z"), k) for p, k in (
    (r"G(\d+)", "G"), (r"M(\d+)", "M"), (r"T(\d+)", "T"), (r"D(\d+)", "D"), (rf"S({NUM})", "S"),
    (rf"([XYZAC])({NUM})", "axis"), (rf"F=?({NUM})", "F"), (rf"([IJ])=AC\(({NUM})\)", "centre"),
    (rf"(J[ZAC])=({NUM})", "jparam"), (rf"ACC=({NUM})", "acc"), (rf"({NUM})", "number"))]

KNOWN_G = {0, 1, 2, 3, 4, 40, 41, 42, 54, 90, 100, 109, 110}
KNOWN_M = {3, 5, 8, 9, 30}
# macros with no arguments that the reader knows, and what the reader does with them
QUIET_MACROS = {"SJ0_BR_INIT", "TRAORI", "BLK_ASST_BLADE", "BLK_ASST_WATERJET", "BLK_ASST_PIERCE", "SJ7_PUMP_STOP",
                "PARKMACHINE"}
PAUSE = "SJ8_PAUSEMACHINE"
_SAID = re.compile(r'\s*"([^"]*)"\s*\Z')          # what a MSG puts on the screen
END = ("SJ7_PUMP_STOP", "PARKMACHINE", "M30")
BLADE, JET = "T1", "T2"


@dataclass
class Move:
    """One feed move of a cut: a line, or an arc round `centre` (cw: clockwise, G2)."""
    kind: str                    # "line" or "arc"
    a: tuple
    b: tuple
    comp: str                    # G40, G41 or G42 as it stood on this line
    feed: float | None
    line: int
    centre: tuple | None = None
    cw: bool = False

    @property
    def radius(self) -> float:
        return math.dist(self.a, self.centre) if self.centre else 0.0

    def points(self, tol: float = 0.002) -> list:
        """The move as points; an arc with its chords no more than `tol` off it."""
        if self.kind == "line":
            return [self.a, self.b]
        return arc_points(self.a, self.b, self.centre, self.cw, tol)

    @property
    def length(self) -> float:
        pts = self.points()
        return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))


@dataclass
class Op:
    """One thing the machine does to the stone: a blade cut, a miter cut, a pierce or a waterjet run."""
    kind: str                    # "blade", "miter", "pierce" or "jet"
    line: int                    # the line it starts on: the plunge, the macro, the pierce, the jet ON
    start: tuple
    end: tuple = None
    moves: list = field(default_factory=list)
    depth: float | None = None           # a blade or miter cut: the Z it cuts at
    depths: list = field(default_factory=list)   # every Z of a blade cut's lines, when they differ
    feed: float | None = None            # along the cut
    plunge_feed: float | None = None
    angle: float = 0.0                   # a miter cut: how far the blade leans; a waterjet run: how far the jet leans (Task 62)
    thickness: float | None = None       # a miter cut: the thickness its line gives
    extra: float | None = None           # a miter cut: the ninth value, whose meaning is not known
    plunged: bool = True                 # a blade cut: False when it has no plunge line of its own
    lifted: bool = False                 # a blade cut: the blade comes straight up at its end (a rapid up, with no move
                                         # sideways, right after it); a miter cut's macro goes down and comes up itself
    end_line: int | None = None

    def points(self, tol: float = 0.002) -> list:
        if self.kind == "pierce" or not self.moves:
            return [self.start] if self.end is None or self.end == self.start else [self.start, self.end]
        pts = [self.moves[0].a]
        for m in self.moves:
            seg = m.points(tol)
            pts.extend(seg if math.dist(pts[-1], seg[0]) > 1e-9 else seg[1:])
        return pts

    @property
    def length(self) -> float:
        if self.kind == "pierce":
            return 0.0
        if not self.moves:
            return math.dist(self.start, self.end) if self.end else 0.0
        return sum(m.length for m in self.moves)


@dataclass
class Pause:
    """A stop in the program (Task 73): the machine waits until the operator presses Cycle Start."""
    line: int
    screen: str                          # what the MSG right before it puts on the screen; "" when there is none
    after: int                           # how many steps come before it: 5 = after step 5

    @property
    def said(self) -> str:
        """The CNC programmer's own words, without the post's " - Paused - Press Cycle Start to continue"."""
        return re.split(r"\s+-\s+Paused\b", self.screen, maxsplit=1, flags=re.I)[0].strip()


@dataclass
class Program:
    name: str                            # the file's name without its ending
    header: dict = field(default_factory=dict)
    thickness: float | None = None
    thicknesses: list = field(default_factory=list)     # every SJ1_THICKNESS value, in order
    ops: list = field(default_factory=list)             # in machine order
    rapids: list = field(default_factory=list)          # (line, from (x, y, z), to (x, y, z))
    unknown: list = field(default_factory=list)         # (line, text, why)
    jet_problems: list = field(default_factory=list)    # (kind, line, more): see P6
    empty_plunges: list = field(default_factory=list)   # lines of a blade plunge with no cut after it
    pauses: list = field(default_factory=list)          # [Pause]: where the machine waits for the operator (Task 73)
    rpm: list = field(default_factory=list)             # every spindle speed
    tail: list = field(default_factory=list)            # the last statements, for P3
    lines: int = 0

    @property
    def sent(self) -> str | None:
        """When the CNC programmer sent it to the saw, as the header says (to the second)."""
        m = re.search(r"gCodeSentTimeStamp\s*=\s*([0-9][0-9\-:. ]+)", self.header.get("PIQ", ""))
        return m.group(1).strip().split(".")[0] if m else None

    @property
    def path_time(self) -> str | None:
        m = re.search(r"ProgramPathTime\s*=\s*(" + NUM + ")", self.header.get("PIQ", ""))
        return m.group(1) if m else None

    @property
    def post(self) -> str | None:
        """The post's name: the last part of the POST line, without folders or ending."""
        v = self.header.get("POST")
        if not v:
            return None
        return os.path.splitext(re.split(r"[\\/]", v.strip())[-1])[0] or None


def arc_points(a, b, c, cw, tol=0.002):
    """An arc from a to b round c as points, with its chords no more than `tol` off it. a = b: the whole circle."""
    r = math.dist(a, c)
    a0, a1 = math.atan2(a[1] - c[1], a[0] - c[0]), math.atan2(b[1] - c[1], b[0] - c[0])
    if cw:
        while a1 >= a0:
            a1 -= 2 * math.pi
    else:
        while a1 <= a0:
            a1 += 2 * math.pi
    if math.dist(a, b) < 1e-9:
        a1 = a0 + (-2 * math.pi if cw else 2 * math.pi)
    sweep = abs(a1 - a0)
    step = 2 * math.acos(max(-1.0, min(1.0, 1 - tol / max(r, 1e-6)))) if r > tol else sweep
    n = max(4, int(math.ceil(sweep / max(step, 1e-4))))
    pts = [(c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    pts[0], pts[-1] = tuple(a), tuple(b)
    return pts


def _header(prog, comment):
    """A header line's `KEY: value` (the first one of each key counts)."""
    c = comment.strip().lstrip(";").strip()
    if ":" not in c or c.startswith("-"):
        return
    k, _, v = c.partition(":")
    if k.strip():
        prog.header.setdefault(k.strip(), v.strip())


def _classify(code):
    """The words of a line of G-code: [(kind, groups)], or None when one of them is not known."""
    out = []
    for w in re.sub(r"\s*=\s*", "=", code).split():
        for rx, kind in _WORD:
            m = rx.match(w)
            if m:
                out.append((kind, m.groups()))
                break
        else:
            return None
    return out


def _jet_miter(args):
    """Task 62: the values of SJ12_MITERCUT_WATERJET("G41", x1, y1, x2, y2, feed, angle, ?, ?, thickness): (side, the
    nine numbers), or None when it is not that."""
    if len(args) != 10 or args[0].strip().strip('"') not in ("G41", "G42"):
        return None
    try:
        nums = [float(a) for a in args[1:]]
    except ValueError:
        return None
    return args[0].strip().strip('"'), nums


def read(path: str, name: str | None = None) -> Program:
    with open(path, "r", encoding="latin-1", newline="") as fh:
        text = fh.read()
    return parse(text, name if name is not None else os.path.splitext(os.path.basename(path))[0])


def parse(text: str, name: str = "") -> Program:
    prog = Program(name=name)
    x = y = z = None                     # where the head is, as far as the program says
    motion, comp, feed, tool = 0, "G40", None, None
    jet_on = False
    cur = None                           # the blade cut or the waterjet run being read
    dry = []                             # lines of feed moves in the waterjet section with the jet off
    screen = None                        # a MSG whose pause has not come yet: (line, raw, words)
    statements = []

    def unknown(n, raw, why):
        prog.unknown.append((n, raw.strip(), why))

    def close_blade():
        nonlocal cur
        if cur is not None and cur.kind == "blade":
            if cur.moves:
                prog.ops.append(cur)
            else:
                prog.empty_plunges.append(cur.line)
            cur = None

    def close_jet(n, missing_off=False):
        nonlocal cur, jet_on
        if cur is not None and cur.kind == "jet":
            cur.end = cur.moves[-1].b if cur.moves else cur.start
            cur.end_line = n
            prog.ops.append(cur)
            if missing_off:
                prog.jet_problems.append(("no off", cur.line, n))
        cur, jet_on = None, False

    raw_lines = text.splitlines()
    prog.lines = len(raw_lines)
    for n, raw in enumerate(raw_lines, 1):
        code, _, comment = raw.partition(";")
        m = _N.match(code)
        code = (code[m.end():] if m else code).strip()
        if not code:
            _header(prog, comment)
            continue
        statements.append(code)
        if screen is not None and code != PAUSE:                  # words on the screen with no pause right after them
            unknown(screen[0], screen[1], "a message with no pause after it")
            screen = None
        if re.match(r"G4\s", code) and comment.strip():          # a header line: a short dwell with a comment
            if re.match(rf"G4\s+{NUM}\Z", code):
                _header(prog, comment)
            else:
                unknown(n, raw, "a dwell the reader does not know")
            continue
        if code.startswith("EXTERN"):                             # a macro's declaration: nothing happens
            continue
        mm = _MACRO_ARGS.match(code)
        if mm and not re.match(r"[GMXYZ]\d", code):
            macro, args = mm.group(1), [a.strip() for a in mm.group(2).split(",")]
            try:
                vals = [float(a) for a in args]
            except ValueError:
                vals = None
            said = _SAID.match(mm.group(2)) if macro == "MSG" else None
            if said:
                screen = (n, raw, said.group(1))
            elif macro == "SJ1_THICKNESS" and vals and len(vals) == 1:
                prog.thickness = vals[0]
                prog.thicknesses.append(vals[0])
            elif macro == "SJ11_MITERCUT_BLADE" and vals and len(vals) == 10:
                close_blade()
                op = Op(kind="miter", line=n, start=(vals[0], vals[1]), end=(vals[2], vals[3]), plunge_feed=vals[4],
                        feed=vals[5], thickness=vals[6], angle=vals[7], extra=vals[8], depth=vals[9], end_line=n, lifted=True)
                op.moves.append(Move("line", op.start, op.end, "G40", vals[5], n))
                prog.ops.append(op)
                x, y = op.end
            elif macro == "SJ12_MITERCUT_WATERJET" and _jet_miter(args) is not None:
                # Task 62: the waterjet tilted, finishing a corner the miter blade stops short of (the CAM draws it
                # yellow): one straight run from (x1, y1) to (x2, y2), on the side G41 or G42, at the angle, cut through
                side, nums = _jet_miter(args)
                close_blade()
                if jet_on:
                    close_jet(n, missing_off=True)
                op = Op(kind="jet", line=n, start=(nums[0], nums[1]), end=(nums[2], nums[3]), feed=nums[4], angle=nums[5],
                        extra=nums[6], thickness=nums[8], end_line=n)
                op.moves.append(Move("line", op.start, op.end, side, nums[4], n))
                prog.ops.append(op)
                x, y = op.end
            elif macro == "SJ16_ARC_MITER_SET" and vals is not None and len(vals) == 1 and vals[0] in (0.0, 1.0):
                pass                     # Task 62: a setting, 1 right before a tilted waterjet run and 0 right after it
            elif macro == "SJ15_MITER_ANGLE" and vals is not None and len(vals) == 1 and cur is not None and cur.kind == "jet":
                cur.angle = vals[0]      # the tilt of the waterjet run it stands in (its moves carry A45.5 too)
            else:
                unknown(n, raw, "a macro the reader does not know")
            continue
        if _MACRO.match(code) and not re.match(r"[GMTDS]\d", code):
            if code == "SJ2_PIERCE":
                if x is None or y is None:
                    unknown(n, raw, "a pierce before the head has a place")
                else:
                    prog.ops.append(Op(kind="pierce", line=n, start=(x, y), end=(x, y), end_line=n))
            elif code == "SJ4_WATERJET_CUT_ON":
                if jet_on:
                    close_jet(n, missing_off=True)
                close_blade()
                if x is None or y is None:
                    unknown(n, raw, "the jet goes on before the head has a place")
                else:
                    cur, jet_on, dry = Op(kind="jet", line=n, start=(x, y)), True, []
            elif code == "SJ5_WATERJET_CUT_OFF":
                if jet_on:
                    close_jet(n)
                elif dry:
                    prog.jet_problems.append(("no on", n, list(dry)))
                dry = []
            elif code == PAUSE:
                close_blade()            # a cut before the pause is a step before it
                prog.pauses.append(Pause(line=n, screen=screen[2] if screen else "", after=len(prog.ops)))
                screen = None
            elif code not in QUIET_MACROS:
                unknown(n, raw, "a macro the reader does not know")
            continue
        words = _classify(code)
        if words is None:
            unknown(n, raw, "a word the reader does not know")
            continue
        gs = [int(g[0]) for k, g in words if k == "G"]
        ms = [int(g[0]) for k, g in words if k == "M"]
        kinds = {k for k, _ in words}
        if any(g not in KNOWN_G for g in gs) or any(v not in KNOWN_M for v in ms):
            unknown(n, raw, "a G or M code the reader does not know")
            continue
        setup = [g for g in gs if g in (4, 100, 109, 110)]
        if setup:                        # G100 JZ=0.0, G110 5, G110 ACC=0.1, G109 100, G4 0.2: settings, no motion
            ok = len(gs) == 1 and kinds <= ({"G", "jparam"} if setup[0] == 100 else {"G", "number", "acc"})
            if not ok:
                unknown(n, raw, "a setting the reader does not know")
            continue
        if kinds & {"number", "acc", "jparam"}:
            unknown(n, raw, "a value with nothing it belongs to")
            continue
        for k, g in words:
            if k == "T":
                close_blade()
                if jet_on:
                    close_jet(n, missing_off=True)
                if dry:
                    prog.jet_problems.append(("no on", n, list(dry)))
                    dry = []
                tool = "T" + g[0]
            elif k == "S":
                prog.rpm.append(float(g[0]))
            elif k == "F":
                feed = float(g[0])
        for g in gs:
            if g in (0, 1, 2, 3):
                motion = g
            elif g in (40, 41, 42):
                comp = f"G{g}"
        axis = {g[0]: float(g[1]) for k, g in words if k == "axis"}
        centre = {g[0]: float(g[1]) for k, g in words if k == "centre"}
        if not (axis.keys() & {"X", "Y", "Z"}):
            if centre:
                unknown(n, raw, "an arc centre with no move")
            continue
        old = (x, y, z)
        x, y, z = axis.get("X", x), axis.get("Y", y), axis.get("Z", z)
        new = (x, y, z)
        if x is None or y is None:
            continue
        moved = old[0] is None or old[1] is None or math.dist(old[:2], new[:2]) > 1e-9
        if motion == 0:
            if (cur is not None and cur.kind == "blade" and cur.moves and not moved and z is not None
                    and (old[2] is None or z > old[2])):
                cur.lifted = True        # Task 65: straight up where the cut ends
            close_blade()
            if jet_on and moved:
                unknown(n, raw, "a rapid move with the jet on")
            if old[0] is not None and old[1] is not None:
                prog.rapids.append((n, old, new))
            continue
        if motion in (2, 3) and ("I" not in centre or "J" not in centre):
            unknown(n, raw, "an arc with no centre")
            continue
        if old[0] is None or old[1] is None:
            unknown(n, raw, "a feed move before the head has a place")
            continue
        if tool == JET or jet_on:
            if not moved:
                continue
            mv = (Move("line", old[:2], new[:2], comp, feed, n) if motion == 1 else
                  Move("arc", old[:2], new[:2], comp, feed, n, centre=(centre["I"], centre["J"]), cw=(motion == 2)))
            if jet_on and cur is not None:
                cur.moves.append(mv)
            else:
                dry.append(n)
            continue
        # the blade (or no tool chosen yet)
        if motion in (2, 3):
            unknown(n, raw, "an arc move with the blade")
            continue
        if not moved:                    # straight down: the plunge
            if z is not None and (old[2] is None or z < old[2]):
                close_blade()
                cur = Op(kind="blade", line=n, start=new[:2], depth=z, depths=[z], plunge_feed=feed)
            continue
        if cur is None or cur.kind != "blade":
            if z is None:
                unknown(n, raw, "a feed move with the blade at no known height")
                continue
            cur = Op(kind="blade", line=n, start=old[:2], depth=z, depths=[z], plunged=False)
        cur.moves.append(Move("line", old[:2], new[:2], comp, feed, n))
        cur.end, cur.feed, cur.end_line = new[:2], feed, n
        if z is not None and z not in cur.depths:
            cur.depths.append(z)
    if screen is not None:
        unknown(screen[0], screen[1], "a message with no pause after it")
    close_blade()
    if jet_on:
        close_jet(prog.lines, missing_off=True)
    if dry:
        prog.jet_problems.append(("no on", prog.lines, list(dry)))
    prog.tail = statements[-3:]
    return prog
