"""Made-up template drawings for the tests and the README pictures.

Each function writes one DXF in the same layout the templating software uses: layer "External", drawn 1:1 in inches,
green = polished edge, red = unfinished edge against a wall, yellow = flat polish, black = cabinet line inside a top.
None of these is a real job.
"""
import math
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


def range_end(folder, name="demo - kitchen range"):
    """A run ending at a range: walls at the back and on the left, polished front, and a yellow (flat polish, appliance)
    right end meeting the front at a square corner."""
    d, m = _doc()
    L, D = 60.0, 25.5
    m.add_line((0, 0), (L, 0), dxfattribs=G)
    m.add_line((L, 0), (L, D), dxfattribs=Y)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L, 1.5), dxfattribs=K)
    return _save(d, folder, name)


def _island_outline(m, L=70.0, D=40.0, r=0.5):
    m.add_line((r, 0), (L - r, 0), dxfattribs=G); m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D - r), dxfattribs=G); m.add_arc((L - r, D - r), r, 0, 90, dxfattribs=G)
    m.add_line((L - r, D), (r, D), dxfattribs=G); m.add_arc((r, D - r), r, 90, 180, dxfattribs=G)
    m.add_line((0, D - r), (0, r), dxfattribs=G); m.add_arc((r, r), r, 180, 270, dxfattribs=G)


def island_offset(folder, name="demo - island seating"):
    """70" x 40" island, cabinet box set to the right: 27" seating overhang on the left, 1" on the other three sides."""
    d, m = _doc()
    _island_outline(m)
    a, b, c, e = (27.0, 1.0), (69.0, 1.0), (69.0, 39.0), (27.0, 39.0)
    for p, q in ((a, b), (b, c), (c, e), (e, a)):
        m.add_line(p, q, dxfattribs=K)
    return _save(d, folder, name)


def island_skewed(folder, name="demo - island skewed"):
    """70" x 40" island whose cabinet line along the bottom is skewed: 1" at the left end, 1 3/4" at the right end.
    1 1/2" on the other three sides."""
    d, m = _doc()
    _island_outline(m)
    a, b, c, e = (1.5, 1.0), (68.5, 1.75), (68.5, 38.5), (1.5, 38.5)
    for p, q in ((a, b), (b, c), (c, e), (e, a)):
        m.add_line(p, q, dxfattribs=K)
    return _save(d, folder, name)


def island_open_side(folder, name="demo - island open side"):
    """70" x 40" island with cabinet lines on three sides only: no line along the top, so that overhang was never added."""
    d, m = _doc()
    _island_outline(m)
    a, b, c, e = (1.5, 1.5), (68.5, 1.5), (68.5, 39.5), (1.5, 39.5)
    for p, q in ((e, a), (a, b), (b, c)):
        m.add_line(p, q, dxfattribs=K)
    return _save(d, folder, name)


def no_area(folder, depth=25.5, name="demo"):
    """A straight run with a sink cabinet box (blue), in a file named with no area: 'demo_Exploded View.dxf'.
    Walls at the back and on the left, exposed end on the right, 1 1/2" front and 1" end overhang."""
    d, m = _doc()
    L, D, r = 60.0, depth, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    B = dict(layer="External", color=5)                                                  # blue: sink cabinet box
    a, b, c, e = (20.0, 1.5), (40.0, 1.5), (40.0, D - 0.5), (20.0, D - 0.5)
    for p, q in ((a, b), (b, c), (c, e), (e, a)):
        m.add_line(p, q, dxfattribs=B)
    return _save(d, folder, name)


def vanity_return(folder, square=False, color=None, name="demo - vanity return"):
    """48" x 22" vanity, wall at the back and on the left. The left end is red down to 1 1/2" from the front, then
    polished (a return): 1 1/4" straight + a 1/4" radius onto the front, or 1 1/2" meeting the front at a point (square).
    color: the return's colour (green unless given, e.g. Y for yellow). Cabinet line 3/4" inside front and right end."""
    d, m = _doc()
    L, D, r, ret = 48.0, 22.0, 0.25, 1.5
    pol = color or G
    m.add_line((0, D), (0, ret), dxfattribs=R)                                          # left wall, red
    if square:
        m.add_line((0, ret), (0, 0), dxfattribs=pol)                                    # the return, square onto the front
        m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    else:
        m.add_line((0, ret), (0, r), dxfattribs=pol)                                    # the return: 1 1/4" straight
        m.add_arc((r, r), r, 180, 270, dxfattribs=pol)                                  # + 1/4" radius onto the front
        m.add_line((r, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)                                      # front-right corner
    m.add_line((L, r), (L, D), dxfattribs=G)                                            # right end, exposed
    m.add_line((L, D), (0, D), dxfattribs=R)                                            # back wall
    m.add_line((1.0, 0.75), (L - 0.75, 0.75), dxfattribs=K)                             # cabinet lines
    m.add_line((L - 0.75, 0.75), (L - 0.75, D), dxfattribs=K)
    return _save(d, folder, name)


def bar_knee_wall(folder, name="demo - bar"):
    """60" x 12" bar top on a knee wall: polished front and back, both ends red in the middle (a wall or panel there).
    Left end: black 3/4" straight + black 1/4" radius at the bottom (a return left uncoloured), red, then 2 3/4" + 1/4"
    radius polished at the top. Right end: 2 3/4" + 1/4" radius at the top, red, 3/4" + 1/4" radius at the bottom.
    A short black tick marks where the wall ends at the top right. Cabinet (knee wall) lines 3/4" inside both long edges."""
    d, m = _doc()
    L, D, r = 60.0, 12.0, 0.25
    m.add_arc((r, r), r, 180, 270, dxfattribs=K)                                        # bottom-left corner, black
    m.add_line((0, r), (0, 1.0), dxfattribs=K)                                          # black 3/4" carrying on the wall
    m.add_line((0, 1.0), (0, 9.0), dxfattribs=R)                                        # left wall
    m.add_line((0, 9.0), (0, D - r), dxfattribs=G)                                      # return 2 3/4"
    m.add_arc((r, D - r), r, 90, 180, dxfattribs=G)
    m.add_line((r, D), (L - r, D), dxfattribs=G)                                        # back (top of the sheet)
    m.add_arc((L - r, D - r), r, 0, 90, dxfattribs=G)
    m.add_line((L, D - r), (L, 9.0), dxfattribs=G)                                      # return 2 3/4"
    m.add_line((L, 9.0), (L, 1.0), dxfattribs=R)                                        # right wall
    m.add_line((L, 1.0), (L, r), dxfattribs=G)                                          # return 3/4"
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L - r, 0), (r, 0), dxfattribs=G)                                        # front
    m.add_line((L, 9.0), (L + 0.5, 9.0), dxfattribs=K)                                  # tick where the wall ends
    m.add_line((2.0, 0.75), (L - 2.0, 0.75), dxfattribs=K)                              # knee wall lines
    m.add_line((2.0, D - 0.75), (L - 2.0, D - 0.75), dxfattribs=K)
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


def sink_fit(folder, box=30.0, cut=27.0, lip=1.0, shift=0.0, angle=0.0, note=False, name="demo - kitchen sink"):
    """A 72" x 25 1/2" kitchen run with a blue sink cabinet box `box` wide (between the side panels), 2 1/4" to 24" from
    the front, and a green cut-out `cut` wide x 16" deep with 1/2" radius corners, its centre `shift` to the right of
    the box's centre. lip: a closed black outline that far outside the cut-out (the sink's outer edge), or None.
    angle: the whole drawing turned this many degrees (a corner sink is set at 45). note: a two-line note on the drawing
    and a dimension label."""
    d, m = _doc()
    d.layers.add("Dimensions", color=1)
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def P(x, y):
        return (x * c - y * s, x * s + y * c)

    def line(a, b, attrs):
        m.add_line(P(*a), P(*b), dxfattribs=attrs)

    def arc(ctr, r, a0, a1, attrs):
        m.add_arc(P(*ctr), r, a0 + angle, a1 + angle, dxfattribs=attrs)
    L, D, r = 72.0, 25.5, 0.25
    line((0, 0), (L - r, 0), G)
    arc((L - r, r), r, 270, 0, G)
    line((L, r), (L, D), G)
    line((L, D), (0, D), R)
    line((0, D), (0, 0), R)
    line((0, 1.5), (L - 1.0, 1.5), K)
    line((L - 1.0, 1.5), (L - 1.0, D), K)
    B = dict(layer="External", color=5)
    x0, y0, y1 = 20.0, 2.25, 24.0
    box_pts = [(x0, y0), (x0 + box, y0), (x0 + box, y1), (x0, y1)]
    for a, b in zip(box_pts, box_pts[1:] + box_pts[:1]):
        line(a, b, B)
    cx = x0 + box / 2 + shift
    cl, cr, cb, ct, k = cx - cut / 2, cx + cut / 2, 5.0, 21.0, 0.5
    line((cl + k, cb), (cr - k, cb), G); arc((cr - k, cb + k), k, 270, 0, G)
    line((cr, cb + k), (cr, ct - k), G); arc((cr - k, ct - k), k, 0, 90, G)
    line((cr - k, ct), (cl + k, ct), G); arc((cl + k, ct - k), k, 90, 180, G)
    line((cl, ct - k), (cl, cb + k), G); arc((cl + k, cb + k), k, 180, 270, G)
    if lip is not None:
        o = [(cl - lip, cb - lip), (cr + lip, cb - lip), (cr + lip, ct + lip), (cl - lip, ct + lip)]
        for a, b in zip(o, o[1:] + o[:1]):
            line(a, b, K)
    if note:
        for txt, y in (("Put the sink in the cabinet", -4.0), ("Before countertops", -6.0)):
            m.add_text(txt, dxfattribs=dict(layer="External", color=7, height=1.0, rotation=angle, insert=P(20.0, y)))
        m.add_text("72", dxfattribs=dict(layer="Dimensions", height=1.0, insert=P(36.0, -10.0)))
    return _save(d, folder, name)


def uneven_wall(folder, square=0.0, gap=0.0, bump=0.0, name="demo - kitchen wall"):
    """A 60" x 25 1/2" kitchen run like kitchen_run, with an uneven back wall (red), measured from its left end:
    square: the right end of the wall this much further back (not parallel to the front);
    gap: the wall bowing back this much at the middle (a straight cut corner to corner leaves this gap);
    bump: the wall bowing back this much at 30" from the left end, inside 6" (27" to 33")."""
    d, m = _doc()
    L, D, r = 60.0, 25.5, 0.25

    def y(x):
        tent = gap * (1 - abs(x - L / 2) / (L / 2))
        step = bump * max(0.0, 1 - abs(x - L / 2) / 3.0)
        return D + square * x / L + tent + step
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, y(L)), dxfattribs=G)
    xs = [L, 33.0, 30.0, 27.0, 0.0]
    for a, b in zip(xs, xs[1:]):
        m.add_line((a, y(a)), (b, y(b)), dxfattribs=R)                                   # back wall, right to left
    m.add_line((0, D), (0, 0), dxfattribs=R)                                                # left wall
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    return _save(d, folder, name)
