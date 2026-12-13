"""The machine's numbers: the saw with a blade and a waterjet that the programs are posted for.

Every number the checks take from the machine sits here, each with where it comes from. A small JSON file can override
any of them, so a new blade needs no code change:

    python cnc/cnc_check.py program.mpf layout.dxf --machine machine.json       (or the environment variable CNC_MACHINE)

    {"blade_radius": 8.0, "blade_kerf": 0.14}

Only the names below are accepted; an unknown name or a value of the wrong kind is refused, never ignored. The report
says which numbers were overridden.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, fields, replace


@dataclass(frozen=True)
class Machine:
    # --- the blade. Source: the blade's tool definition in the CNC programmer's CAM drawings (2026-12-12); the same
    # radius shows in the stop-short distances of all ten sample drawings
    blade_radius: float = 7.4685        # in: about 14.94" across
    blade_kerf: float = 0.135           # in: how wide the blade cuts
    # Source: every sample program (Z-0.125 on every blade cut)
    blade_depth: float = -0.125         # in: the blade's lowest point, 1/8" below the slab
    # Source: measured in the CAM drawings: the blade stops 4.57" short of the next piece at 1.25" thick and 4.46" at
    # 1.181" (the slot on the top face, 4.318" and 4.219", plus this margin)
    stop_short_margin: float = 0.25     # in: the CAM keeps the slot on the top face this far clear of every other piece
    # --- a miter cut. Source: 8 cuts in one sample program: the least certain part of the model
    miter_angle: float = 45.5           # degrees the blade leans; the kept piece is on the left of travel
    # --- the waterjet. Source: the waterjet's tool definition in the CAM drawings
    jet_kerf: float = 0.08              # in: its centre runs half of this outside the stone's edge
    # --- the usual feeds and speed. Source: every sample program
    feed_blade: float = 110.0           # in/min along a blade cut
    feed_miter: float = 45.0            # in/min along a miter cut
    feed_jet: float = 12.0              # in/min along a waterjet run
    feed_plunge: float = 10.0           # in/min, the blade going down into the stone
    spindle_rpm: float = 1700.0
    # --- the head. The rapid height in the samples is 3.25" (2" over a 1.25" slab) and the approach 1.75"
    rapid_clear: float = 0.25           # in above the slab top: a sideways rapid lower than this is a crash (P5)
    # --- the post that writes the program. Source: the header of every sample program
    post: str = "PI-SaberJet_V2"
    post_version: str = "1.0.13.3"
    toolbar_version: str = "2023.4.2"
    cam_version: str = "v2023.4.0.111"

    # ---- what follows from them
    @property
    def blade_line(self) -> float:
        """How far outside the piece's edge the blade's centre runs: half the blade, in the waste (0.0675")."""
        return self.blade_kerf / 2

    @property
    def jet_line(self) -> float:
        """How far outside the edge the waterjet's centre runs (0.04")."""
        return self.jet_kerf / 2

    def lean(self, angle: float = 0.0) -> float:
        """The cosine of a miter cut's angle: a leaning blade cuts a slot 1/cos wider on the top face, and deeper."""
        return math.cos(math.radians(angle))

    def half_slot(self, angle: float = 0.0) -> float:
        """Half the width of the slot on the top face: 0.0675", or 0.0963" on a 45.5 degree miter cut. A blade line
        runs this far outside the edge it cuts."""
        return self.blade_kerf / 2 / self.lean(angle)

    def reach(self, height: float) -> float:
        """How far a round blade's slot reaches past the programmed end of a cut, `height` above the blade's lowest
        point: sqrt(2Rh - h^2)."""
        return math.sqrt(max(0.0, 2 * self.blade_radius * height - height * height))

    def reach_top(self, thickness: float, depth: float | None = None, angle: float = 0.0) -> float:
        """The slot on the top face past the programmed end: 4.318" at 1.25" thick, 5.045" on a 45.5 degree miter."""
        depth = self.blade_depth if depth is None else depth
        return self.reach((thickness - depth) / self.lean(angle))

    def reach_through(self, depth: float | None = None, angle: float = 0.0) -> float:
        """The part of the slot that is through the stone, past the programmed end: 1.361" at 1/8" below the slab."""
        depth = self.blade_depth if depth is None else depth
        return self.reach(max(0.0, -depth) / self.lean(angle))

    def stop_short(self, thickness: float, angle: float = 0.0) -> float:
        """How far before another piece the CAM ends a blade cut: 4.568" at 1.25" thick."""
        return self.reach_top(thickness, angle=angle) + self.stop_short_margin


DEFAULT = Machine()


def load(path: str | None) -> tuple[Machine, list[str]]:
    """The machine's numbers, with those of the JSON file at `path` in place of the defaults. Returns the machine and
    the names that were overridden, in the order of the fields."""
    if not path:
        return DEFAULT, []
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("the machine file must hold one JSON object")
    kinds = {f.name: f.type for f in fields(Machine)}
    changes = {}
    for name, value in data.items():
        if name not in kinds:
            raise ValueError(f"the machine file has a name the checker does not know: {name!r}")
        if kinds[name] == "str":
            if not isinstance(value, str):
                raise ValueError(f"{name} must be text")
            changes[name] = value
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{name} must be a number")
            changes[name] = float(value)
    m = replace(DEFAULT, **changes)
    if m.blade_radius <= 0 or m.blade_kerf <= 0 or m.jet_kerf <= 0 or not 0 <= m.miter_angle < 80:
        raise ValueError("the machine file has a blade or a waterjet with no size")
    return m, [f.name for f in fields(Machine) if f.name in changes and getattr(m, f.name) != getattr(DEFAULT, f.name)]
