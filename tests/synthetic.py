"""Made-up template drawings for the tests and the README pictures.

Each function writes one DXF in the same layout the templating software uses: layer "External", drawn 1:1 in inches,
green = polished edge, red = unfinished edge against a wall, yellow = flat polish, black = cabinet line inside a top.
None of these is a real job.
"""
import os

import ezdxf

G = dict(layer="External", color=3)    # green: polished
R = dict(layer="External", color=1)    # red: unfinished, against a wall
Y = dict(layer="External", color=2)    # yellow: flat polish
K = dict(layer="External", color=7)    # black: cabinet line


def _doc():
    d = ezdxf.new("R2000")
    d.layers.add("External", color=7)
    return d, d.modelspace()


def _save(d, folder, name):
    path = os.path.join(folder, f"{name}_Exploded View.dxf")
    d.saveas(path)
    return path


def vanity(folder, overhang=0.75, cabinet_lines=True, black_corner=False, name="demo - vanity"):
    """48" x 22" vanity: wall at the back and on the left, polished front and right end, 1/4" radius front-right corner."""
    d, m = _doc()
    L, D, r = 48.0, 22.0, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)                                        # front
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=K if black_corner else G)              # front-right corner
    m.add_line((L, r), (L, D), dxfattribs=G)                                            # right end
    m.add_line((L, D), (0, D), dxfattribs=R)                                            # back wall
    m.add_line((0, D), (0, 0), dxfattribs=R)                                            # left wall
    if cabinet_lines:
        m.add_line((0, overhang), (L - overhang, overhang), dxfattribs=K)
        m.add_line((L - overhang, overhang), (L - overhang, D), dxfattribs=K)
    return _save(d, folder, name)


def kitchen_run(folder, length=60.0, depth=25.5, front=1.5, side=1.0, name="demo - kitchen"):
    """A straight run: walls at the back and on the left, exposed end on the right, 1/4" radius front-right corner."""
    d, m = _doc()
    L, D, r = length, depth, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, front), (L - side, front), dxfattribs=K)
    m.add_line((L - side, front), (L - side, D), dxfattribs=K)
    return _save(d, folder, name)


def island(folder, name="demo - island"):
    """80" x 40" island, 1/2" radius corners, 1 1/2" overhang all round, cabinet outline drawn as a closed black box."""
    d, m = _doc()
    L, D, r, o = 80.0, 40.0, 0.5, 1.5
    m.add_line((r, 0), (L - r, 0), dxfattribs=G); m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D - r), dxfattribs=G); m.add_arc((L - r, D - r), r, 0, 90, dxfattribs=G)
    m.add_line((L - r, D), (r, D), dxfattribs=G); m.add_arc((r, D - r), r, 90, 180, dxfattribs=G)
    m.add_line((0, D - r), (0, r), dxfattribs=G); m.add_arc((r, r), r, 180, 270, dxfattribs=G)
    for a, b in (((o, o), (L - o, o)), ((L - o, o), (L - o, D - o)), ((L - o, D - o), (o, D - o)), ((o, D - o), (o, o))):
        m.add_line(a, b, dxfattribs=K)
    return _save(d, folder, name)


def square_corners(folder, name="demo - kitchen square corners"):
    """A run with a square polished outside corner at (60, 0) and a square inside corner at a wall jog (30, 22)."""
    d, m = _doc()
    m.add_line((0, 0), (60, 0), dxfattribs=G)
    m.add_line((60, 0), (60, 25.5), dxfattribs=G)
    m.add_line((60, 25.5), (30, 25.5), dxfattribs=R)
    m.add_line((30, 25.5), (30, 22), dxfattribs=R)
    m.add_line((30, 22), (0, 22), dxfattribs=R)
    m.add_line((0, 22), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (59, 1.5), dxfattribs=K)
    m.add_line((59, 1.5), (59, 25.5), dxfattribs=K)
    return _save(d, folder, name)


def open_outline(folder, name="demo - vanity open"):
    """A vanity whose outline has a 1" gap in the back wall: nothing closes, so nothing can be checked."""
    d, m = _doc()
    m.add_line((0, 0), (48, 0), dxfattribs=G)
    m.add_line((48, 0), (48, 22), dxfattribs=G)
    m.add_line((48, 22), (25, 22), dxfattribs=R)
    m.add_line((24, 22), (0, 22), dxfattribs=R)
    m.add_line((0, 22), (0, 0), dxfattribs=R)
    return _save(d, folder, name)
