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
B = dict(layer="External", color=5)    # blue: a sink cabinet box


def _doc():
    d = ezdxf.new("R2000")
    d.layers.add("External", color=7)
    return d, d.modelspace()


def _save(d, folder, name):
    path = os.path.join(folder, f"{name}_Exploded View.dxf")
    d.saveas(path)
    return path


def vanity(folder, front=1.5, side=0.75, cabinet_lines=True, black_corner=False, name="demo - vanity", gap=None, depth=None):
    """48" x 22" (depth) vanity: wall at the back and on the left, polished front and right end, 1/4" radius front-right corner.
    front, side: the overhang past the cabinet line on each (the standard: 1 1/2" and 3/4" to 1"). gap: the black wall lines
    that far outside the back and the left end (none without it: two walls with only a red line). cabinet_lines=False: it is 21" deep, a bare
    vanity cabinet's depth, so its overhang was not added (Task 84); with another depth that is only a question."""
    d, m = _doc()
    L, D, r = 48.0, depth or (22.0 if cabinet_lines else 21.0), 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)                                        # front
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=K if black_corner else G)              # front-right corner
    m.add_line((L, r), (L, D), dxfattribs=G)                                            # right end
    m.add_line((L, D), (0, D), dxfattribs=R)                                            # back wall
    m.add_line((0, D), (0, 0), dxfattribs=R)                                            # left wall
    if cabinet_lines:
        m.add_line((0, front), (L - side, front), dxfattribs=K)
        m.add_line((L - side, front), (L - side, D), dxfattribs=K)
    if gap is not None:
        m.add_line((0, D + gap), (L, D + gap), dxfattribs=K)
        m.add_line((-gap, 0), (-gap, D), dxfattribs=K)
    return _save(d, folder, name)


def kitchen_run(folder, length=60.0, depth=25.5, front=1.5, side=1.0, tilt=0.0, name="demo - kitchen"):
    """A straight run: walls at the back and on the left, exposed end on the right, 1/4" radius front-right corner. tilt: how much
    further in the exposed end's cabinet line is at the wall than at the front."""
    d, m = _doc()
    L, D, r = length, depth, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, front), (L - side, front), dxfattribs=K)
    m.add_line((L - side, front), (L - side - tilt, D), dxfattribs=K)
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


def boxed_run(folder, wide=49.0, color="blue", turned=False, name="demo - kitchen box"):
    """A 130" x 25 1/2" kitchen run with its cabinet lines, 1 1/2" and 1" in, and in the middle of it a closed box `wide` long and 21 3/4" deep, blue
    or black (None: no box), with nothing cut out in it (Task 81). turned: the whole drawing by 90 degrees."""
    from cnc_synthetic import rect
    at = (lambda pts: [(-y, x) for x, y in pts]) if turned else list
    lines = [((0, 1.5), (129, 1.5)), ((129, 1.5), (129, 25.5))]
    box = rect(65 - wide / 2, 2.25, wide, 21.75)
    if color == "black":
        lines += zip(box, box[1:] + box[:1])
    x, y = map(min, zip(*at(box)))
    top = dict(pts=at(rect(0, 0, 130, 25.5)), colors="ggrr", radius={1: 0.25}, lines=[at(ln) for ln in lines],
               boxes=[(x, y, 21.75, wide) if turned else (x, y, wide, 21.75)] if color == "blue" else [])
    return shaped(folder, [top], name=name)


def island_cabinet(folder, color="blue", name="demo - kitchen island cabinet"):
    """A 99" x 62 1/8" island with nothing cut out of it. The outline of its cabinet, 96" x 59 1/8" and 1 1/2" inside the stone all round, is
    drawn blue instead of black (Task 81)."""
    from cnc_synthetic import rect
    box = rect(1.5, 1.5, 96, 59.125)
    return shaped(folder, [dict(pts=rect(0, 0, 99, 62.125), colors="gggg", radius=dict.fromkeys(range(4), 0.25),
                                boxes=[(1.5, 1.5, 96, 59.125)] if color == "blue" else [], lines=list(zip(box, box[1:] + box[:1])) if color == "black" else [])],
                  name=name)


def square_corners(folder, jog_radius=0.0, name="demo - kitchen square corners"):
    """A run with a square polished outside corner at (60, 0) and a wall jog: an inside corner at (30, 22) and an outside
    corner at (30, 25.5), both between red edges. jog_radius: the inside corner drawn as a red arc of that radius."""
    d, m = _doc()
    k = jog_radius
    m.add_line((0, 0), (60, 0), dxfattribs=G)
    m.add_line((60, 0), (60, 25.5), dxfattribs=G)
    m.add_line((60, 25.5), (30, 25.5), dxfattribs=R)
    m.add_line((30, 25.5), (30, 22 + k), dxfattribs=R)
    if k:
        m.add_arc((30 - k, 22 + k), k, 270, 0, dxfattribs=R)
    m.add_line((30 - k, 22), (0, 22), dxfattribs=R)
    m.add_line((0, 22), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (59, 1.5), dxfattribs=K)
    m.add_line((59, 1.5), (59, 25.5), dxfattribs=K)
    return _save(d, folder, name)


def three_levels(folder, name="demo - kitchen three levels"):
    """Task 60: a CRITICAL and WARNINGS on one top: a run like square_corners', but as deep as a bare kitchen cabinet, 24", and with no
    cabinet line (R1: overhang not added); its square polished outside corner (R6), and no wall line behind it (R4)."""
    d, m = _doc()
    m.add_line((0, 0), (60, 0), dxfattribs=G)
    m.add_line((60, 0), (60, 24), dxfattribs=G)
    m.add_line((60, 24), (20, 24), dxfattribs=R)
    m.add_line((20, 24), (20, 20.5), dxfattribs=R)
    m.add_line((20, 20.5), (0, 20.5), dxfattribs=R)
    m.add_line((0, 20.5), (0, 0), dxfattribs=R)
    return _save(d, folder, name)


def black_corner(folder, cut=0.5, name="demo - vanity black corner"):
    """Task 60: a vanity whose back right corner is cut by a short black line between the red back and the green right
    end (R0: part of the outline drawn black, not between two green edges): the templater's question, a WARNING. cut: so
    much of both edges goes, and the line is 1.4 times as long."""
    d, m = _doc()
    m.add_line((0, 0), (47.75, 0), dxfattribs=G)
    m.add_arc((47.75, 0.25), 0.25, 270, 0, dxfattribs=G)              # R 1/4"
    m.add_line((48, 0.25), (48, 22 - cut), dxfattribs=G)
    m.add_line((48, 22 - cut), (48 - cut, 22), dxfattribs=K)          # the back right corner, drawn black
    m.add_line((48 - cut, 22), (0, 22), dxfattribs=R)
    m.add_line((0, 22), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (47, 1.5), dxfattribs=K)
    m.add_line((47, 1.5), (47, 22), dxfattribs=K)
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


def open_outline(folder, gap=3.0, name="demo - vanity open"):
    """A vanity whose outline has a `gap` in the back wall. Over 2" (3" by default): nothing closes, so nothing can be
    checked; 2" or less: closed with a straight line for the check (R0, 2026-12-11)."""
    d, m = _doc()
    m.add_line((0, 0), (48, 0), dxfattribs=G)
    m.add_line((48, 0), (48, 22), dxfattribs=G)
    m.add_line((48, 22), (24 + gap, 22), dxfattribs=R)
    m.add_line((24, 22), (0, 22), dxfattribs=R)
    m.add_line((0, 22), (0, 0), dxfattribs=R)
    return _save(d, folder, name)


def sink_fit(folder, box=30.0, cut=27.0, lip=1.0, shift=0.0, angle=0.0, note=False, sink_line=None, corner=0.5,
             name="demo - kitchen sink", behind=None):
    """A 72" x 25 1/2" kitchen run with a blue sink cabinet box `box` wide (between the side panels), 2 1/4" to 24" from
    the front, and a green cut-out `cut` wide x 16" deep with 1/2" radius corners, its centre `shift` to the right of
    the box's centre. lip: a closed black outline that far outside the cut-out (the sink's outer edge), or None.
    angle: the whole drawing turned this many degrees (a corner sink is set at 45). note: a two-line note on the drawing
    and a dimension label. sink_line: the sink edge drawn as black lines that far outside the cut-out's sides (the
    stone's overhang over the sink), or None. corner: the cut-out's corner radius. behind: one black line that far behind
    the cut-out, as wide as it, bowed a hair as a line measured on site is."""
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
    cl, cr, cb, ct, k = cx - cut / 2, cx + cut / 2, 5.0, 21.0, corner
    line((cl + k, cb), (cr - k, cb), G); arc((cr - k, cb + k), k, 270, 0, G)
    line((cr, cb + k), (cr, ct - k), G); arc((cr - k, ct - k), k, 0, 90, G)
    line((cr - k, ct), (cl + k, ct), G); arc((cl + k, ct - k), k, 90, 180, G)
    line((cl, ct - k), (cl, cb + k), G); arc((cl + k, cb + k), k, 180, 270, G)
    if lip is not None:
        o = [(cl - lip, cb - lip), (cr + lip, cb - lip), (cr + lip, ct + lip), (cl - lip, ct + lip)]
        for a, b in zip(o, o[1:] + o[:1]):
            line(a, b, K)
    if sink_line is not None:
        e = sink_line
        o = [(cl - e, cb - e), (cr + e, cb - e), (cr + e, ct + e), (cl - e, ct + e)]
        for a, b in zip(o, o[1:] + o[:1]):
            line(a, b, K)
    if behind is not None:
        half = math.degrees(math.asin(cut / 2 / 3000.0))
        arc((cx, ct + behind + 3000.0), 3000.0, 270 - half, 270 + half, K)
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


def _box(m, x0, y0, x1, y1, attrs):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        m.add_line(a, b, dxfattribs=attrs)


def _rounded(m, x0, y0, x1, y1, k, attrs):
    """A cut-out x0..x1 by y0..y1 with radius k corners."""
    m.add_line((x0 + k, y0), (x1 - k, y0), dxfattribs=attrs); m.add_arc((x1 - k, y0 + k), k, 270, 0, dxfattribs=attrs)
    m.add_line((x1, y0 + k), (x1, y1 - k), dxfattribs=attrs); m.add_arc((x1 - k, y1 - k), k, 0, 90, dxfattribs=attrs)
    m.add_line((x1 - k, y1), (x0 + k, y1), dxfattribs=attrs); m.add_arc((x0 + k, y1 - k), k, 90, 180, dxfattribs=attrs)
    m.add_line((x0, y1 - k), (x0, y0 + k), dxfattribs=attrs); m.add_arc((x0 + k, y0 + k), k, 180, 270, dxfattribs=attrs)


def seam_top(folder, short=0.0, stub=False, name="demo - kitchen seam", cutout=True):
    """A 96" x 25 1/2" kitchen run drawn as one outline with a red seam across it at 48" (walls at the back and on the
    left, polished front and right end), through a red 30" x 20" cooktop cut-out in a black box. The seam starts at a
    corner of the back wall (the wall is drawn as two lines meeting there) and ends on the front, or `short` before it.
    stub: a loose 3/16" green line carrying on from the top of the right end. cutout=False: the box alone, no cut-out
    drawn in it (the shop adds it, half in each part: Task 58)."""
    d, m = _doc()
    L, D, r = 96.0, 25.5, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (48.0, D), dxfattribs=R)                                         # back wall, in two lines
    m.add_line((48.0, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)                                  # cabinet lines
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    m.add_line((48.0, D), (48.0, short), dxfattribs=R)                                  # the seam
    _box(m, 31.5, 2.0, 64.5, 24.5, K)                                                   # cooktop box
    if cutout:
        _box(m, 33.0, 3.0, 63.0, 23.0, R)                                               # cooktop cut-out (red)
    if stub:
        m.add_line((L, D), (L, D + 0.1875), dxfattribs=G)
    return _save(d, folder, name)


def stepped_front(folder, name="demo - kitchen stepped"):
    """A 96" x 25 1/2" kitchen run whose front steps out 11/16" for 30" in the middle (at a cooktop), with 1/4" radius
    corners at the step. One cabinet line 1 1/2" behind the main front runs the whole length; the stepped part has its
    own short line 1 1/2" behind it. Walls at the back and on the left, exposed right end 1" past its line."""
    d, m = _doc()
    L, D, s, k = 96.0, 25.5, 0.6875, 0.25
    a, b = 33.0, 63.0                                                                   # the step, from a to b
    m.add_line((0, 0), (a - k, 0), dxfattribs=G)
    m.add_arc((a - k, -k), k, 0, 90, dxfattribs=G)
    m.add_line((a, -k), (a, -s + k), dxfattribs=G)
    m.add_arc((a + k, -s + k), k, 180, 270, dxfattribs=G)
    m.add_line((a + k, -s), (b - k, -s), dxfattribs=G)
    m.add_arc((b - k, -s + k), k, 270, 0, dxfattribs=G)
    m.add_line((b, -s + k), (b, -k), dxfattribs=G)
    m.add_arc((b + k, -k), k, 90, 180, dxfattribs=G)
    m.add_line((b + k, 0), (L - k, 0), dxfattribs=G)
    m.add_arc((L - k, k), k, 270, 0, dxfattribs=G)
    m.add_line((L, k), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)                                  # the one long cabinet line
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    m.add_line((a + 0.5, 1.5 - s), (b - 0.5, 1.5 - s), dxfattribs=K)                    # the cooktop base's own line
    return _save(d, folder, name)


def cutout(folder, shape="square", dropin=(18.0, 16.0), box=30.0, name="demo - kitchen cut-out"):
    """A 72" x 25 1/2" kitchen run (walls at the back and on the left, polished front and right end, cabinet lines
    1 1/2" and 1" in) with one cut-out, for the setbacks (R3s):
    square:  a green 30" x 16" sink cut-out with square corners, 4" from the front and 5 1/2" from the wall
    skew:    the same, its right end 1/4" further back: 4" / 4 1/4" from the front, 5 1/2" / 5 1/4" from the wall
    radius:  a green 13" x 15" cut-out with 3" radius corners, 4 1/2" from the front, 6" from the wall
    turned:  a green 13" wide x 17" deep cut-out (long side front to back), 4" from the front, 4 1/2" from the wall
    box:     an empty blue sink cabinet box 30" wide, 2 1/4" to 24" from the front (EMG sink): 1 1/2" from the wall
    cooktop: a red 30" x 21" cut-out inside a black box 33" x 23": the cooktop's cabinet
    cooktop29: a red 29" x 20" cut-out with square corners, no box round it
    cooktop_round: cooktop's red 30" x 21" cut-out drawn with 1/2" radius corners, in the same black box
    dropin:  a red cut-out `dropin` (wide, deep; 18" x 16" unless given) centred in a blue sink cabinet box `box` wide,
             2 1/4" to 24" from the front: a drop-in sink"""
    d, m = _doc()
    L, D, r = 72.0, 25.5, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    if shape == "square":
        _box(m, 20.0, 4.0, 50.0, 20.0, G)
    elif shape == "skew":
        pts = [(20.0, 4.0), (50.0, 4.25), (50.0, 20.25), (20.0, 20.0)]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            m.add_line(a, b, dxfattribs=G)
    elif shape == "radius":
        _rounded(m, 40.0, 4.5, 53.0, 19.5, 3.0, G)
    elif shape == "turned":
        _box(m, 20.0, 4.0, 33.0, 21.0, G)
    elif shape == "box":
        _box(m, 20.0, 2.25, 50.0, 24.0, dict(layer="External", color=5))
    elif shape == "cooktop":
        _box(m, 18.0, 1.75, 51.0, 24.75, K)
        _box(m, 19.5, 2.5, 49.5, 23.5, R)
    elif shape == "cooktop29":
        _box(m, 20.0, 3.0, 49.0, 23.0, R)
    elif shape == "cooktop_round":
        _box(m, 18.0, 1.75, 51.0, 24.75, K)
        _rounded(m, 19.5, 2.5, 49.5, 23.5, 0.5, R)
    elif shape == "dropin":
        x0, (w, dd) = 20.0, dropin
        _box(m, x0, 2.25, x0 + box, 24.0, dict(layer="External", color=5))
        cx = x0 + box / 2
        _box(m, cx - w / 2, 4.0, cx + w / 2, 4.0 + dd, R)
    return _save(d, folder, name)


def seating_bar(folder, front_line=True, wall_lines=False, name="demo - kitchen seating"):
    """A 62 1/2" kitchen top in an alcove: walls on the left, at the back and on the right (red), a green front with a
    7" seating overhang (cabinet line 7" in, between the walls), and the overhang carried 1 1/4" past each wall: a green
    6" end, then a red 1 1/4" step back to the wall. front_line=False: no cabinet line behind the front.
    wall_lines: the walls as measured, black, 1/16" outside them, turning onto part of each step."""
    d, m = _doc()
    s, W, D, e = 1.25, 60.0, 20.0, 6.0
    L = W + 2 * s
    pts = [((0, 0), (L, 0), G), ((L, 0), (L, e), G), ((L, e), (L - s, e), R), ((L - s, e), (L - s, D), R),
           ((L - s, D), (s, D), R), ((s, D), (s, e), R), ((s, e), (0, e), R), ((0, e), (0, 0), G)]
    for a, b, c in pts:
        m.add_line(a, b, dxfattribs=c)
    if front_line:
        m.add_line((s, 7.0), (L - s, 7.0), dxfattribs=K)
    if wall_lines:
        g = 0.0625
        path = [(s - 0.5, e + g), (s - g, e + g), (s - g, D + g), (L - s + g, D + g), (L - s + g, e + g), (L - s + 0.5, e + g)]
        for a, b in zip(path, path[1:]):
            m.add_line(a, b, dxfattribs=K)
    return _save(d, folder, name)


def island_sink(folder, back=18.0, deep=40.0, name="demo - island sink"):
    """80" x 40" (`deep`) island (1/2" radius corners, 1 1/2" overhang all round, the cabinet outline a closed black box) with a
    green 30" x 16" sink cut-out 6" from the bottom edge and 18" (`back`) from the top edge."""
    d, m = _doc()
    L, D, r, o = 80.0, deep, 0.5, 1.5
    _island_outline(m, L, D, r)
    _box(m, o, o, L - o, D - o, K)
    _box(m, 25.0, D - back - 16.0, 55.0, D - back, G)
    return _save(d, folder, name)


def kitchen_splash(folder, name="demo - kitchen splash", h=4.0, added=True):
    """kitchen_run's 60" x 25 1/2" top, with a 60" x 4" backsplash (`h` tall) drawn above it (red at the bottom and ends, green
    along the top), as the templater draws a plain rectangle. added=False: no cabinet line, and the top is 24" deep like a bare cabinet: no
    overhang was added, and the splash that ends flush with the exposed end must grow with it."""
    d, m = _doc()
    L, D, r = 60.0, 25.5 if added else 24.0, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    if added:
        m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)
        m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    y0, y1 = D + 3.0, D + 3.0 + h
    m.add_line((0, y0), (L, y0), dxfattribs=R)
    m.add_line((L, y0), (L, y1), dxfattribs=R)
    m.add_line((L, y1), (0, y1), dxfattribs=G)
    m.add_line((0, y1), (0, y0), dxfattribs=R)
    return _save(d, folder, name)


def range_pair(folder, gap=30.0, taper=0.0, bit=0.0, long=40.0, name="demo - kitchen range pair"):
    """Two 40" (`long`) x 25 1/2" runs with a range between them: walls at the back, green fronts, and yellow (appliance) ends
    facing each other `gap` apart at the front; taper: the right run's yellow end leans that much further right at the
    back (the opening is wider at the back); bit: so much of both fronts, at the range, is drawn black (Task 85)."""
    d, m = _doc()
    D = 25.5
    # left run: wall at the back and on the left, yellow right end
    m.add_line((0, 0), (long - bit, 0), dxfattribs=G)
    m.add_line((long, 0), (long, D), dxfattribs=Y)
    m.add_line((long, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (long, 1.5), dxfattribs=K)
    # right run: yellow left end, wall at the back and on the right
    x0 = long + gap
    m.add_line((x0 + bit, 0), (x0 + long, 0), dxfattribs=G)
    for a in (long - bit, x0) if bit else ():
        m.add_line((a, 0), (a + bit, 0), dxfattribs=K)
    m.add_line((x0 + long, 0), (x0 + long, D), dxfattribs=R)
    m.add_line((x0 + long, D), (x0 + taper, D), dxfattribs=R)
    m.add_line((x0 + taper, D), (x0, 0), dxfattribs=Y)
    m.add_line((x0, 1.5), (x0 + long, 1.5), dxfattribs=K)
    return _save(d, folder, name)


def wall_gap(folder, gap=0.0625, name="demo - kitchen wall gap"):
    """kitchen_run's top with a black wall line `gap` outside the red back wall (the wall as measured)."""
    path = kitchen_run(folder, name=name)
    d = ezdxf.readfile(path)
    d.modelspace().add_line((0, 25.5 + gap), (60.0, 25.5 + gap), dxfattribs=K)
    d.saveas(path)
    return path


def wedge_bar(folder, name="demo - bar wedge"):
    """A 70" bar that narrows on purpose: walls at the back and on the left; the back turns about 31 deg at 50" and runs
    to a 3/4" end; the front angles up to meet it (cabinet lines 3/4" inside both fronts)."""
    d, m = _doc()
    m.add_line((0, 0), (50, 0), dxfattribs=G)                               # front
    m.add_line((50, 0), (70, 9), dxfattribs=G)                              # angled front
    m.add_line((70, 9), (70, 9.75), dxfattribs=G)                           # the 3/4" end
    m.add_line((70, 9.75), (50, 22), dxfattribs=R)                          # angled wall
    m.add_line((50, 22), (0, 22), dxfattribs=R)                             # back wall
    m.add_line((0, 22), (0, 0), dxfattribs=R)                               # left wall
    m.add_line((0, 0.75), (49.8, 0.75), dxfattribs=K)
    u, n = (20 / math.hypot(20, 9), 9 / math.hypot(20, 9)), (-9 / math.hypot(20, 9), 20 / math.hypot(20, 9))
    m.add_line((50 + 0.75 * n[0] + 1 * u[0], 0.75 * n[1] + 1 * u[1]), (50 + 0.75 * n[0] + 18 * u[0], 0.75 * n[1] + 18 * u[1]), dxfattribs=K)
    return _save(d, folder, name)


def hearth(folder, flat=1.5, depth=13.5, length=60.0, ticks=True, corner=0.0, name="demo - hearth"):
    """A 60" x 13 1/2" hearth, square corners: red at the back (against the wall), each end flat (yellow) for `flat`
    from the back, then bevel (green) to the front, and a bevelled (green) front. ticks: a short black line outside
    each end where the flat turns into bevel, the way the templater marks it."""
    d, m = _doc()
    L, D, y = length, depth, depth - flat
    k = corner                                                  # the front-right corner's radius, if any
    m.add_line((0, 0), (L - k, 0), dxfattribs=G)                # front: bevel
    if k:
        m.add_arc((L - k, k), k, 270, 0, dxfattribs=G)
    m.add_line((L, k), (L, y), dxfattribs=G)                    # right end: bevel ...
    m.add_line((L, y), (L, D), dxfattribs=Y)                    # ... then flat at the back
    m.add_line((L, D), (0, D), dxfattribs=R)                    # back
    m.add_line((0, D), (0, y), dxfattribs=Y)                    # left end: flat at the back ...
    m.add_line((0, y), (0, 0), dxfattribs=G)                    # ... then bevel
    if ticks:
        m.add_line((L, y), (L + 1.0, y), dxfattribs=K)
        m.add_line((0, y), (-1.0, y), dxfattribs=K)
    return _save(d, folder, name)


def _dim(m, text, a, b, at, edge, vertical=False):
    """A dimension label as the templating software draws it: a line on "Dimensions" from a to b, `at` away (a y for a
    horizontal label, an x for a vertical one), the text on it, and an extension line from each end back towards the
    edge it measures (at `edge`), stopping 1/2" short of it."""
    stop = edge - 0.5 if at < edge else edge + 0.5
    dim, conn = dict(layer="Dimensions"), dict(layer="Connector_lines")
    if vertical:
        m.add_line((at, a), (at, b), dxfattribs=dim)
        for y in (a, b):
            m.add_line((at, y), (stop, y), dxfattribs=conn)
        m.add_text(text, dxfattribs=dict(layer="Dimensions", height=1.0, rotation=90, insert=(at, (a + b) / 2)))
    else:
        m.add_line((a, at), (b, at), dxfattribs=dim)
        for x in (a, b):
            m.add_line((x, at), (x, stop), dxfattribs=conn)
        m.add_text(text, dxfattribs=dict(layer="Dimensions", height=1.0, insert=((a + b) / 2, at)))


def dropped_line(folder, lines=((1.5, 0.0, 72.0), (0.4375, 49.0, 72.0)), sink=None, length=72.0,
                 name="demo - kitchen dishwasher", attrs=K, depth=25.5):
    """A `length` (72") x 25 1/2" kitchen run between two walls (red at the back and at both ends) with a green front, and black
    lines along the front, each (distance from the front, from x, to x). By default the cabinet line along the whole
    front at 1 1/2", and a 23" line at 7/16" at the right end, where the cabinet line drops. sink: (from x, to x) of a
    sink cabinet box (blue) behind the cabinet line; a line beside it, dishwasher long, is the dishwasher (R1). attrs: the lines' color."""
    d, m = _doc()
    L, D = length, depth
    m.add_line((0, 0), (L, 0), dxfattribs=G)
    m.add_line((L, 0), (L, D), dxfattribs=R)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    for off, x0, x1 in lines:
        m.add_line((x0, off), (x1, off), dxfattribs=attrs)
    if sink:
        _box(m, sink[0], 3.0, sink[1], 23.0, B)
    return _save(d, folder, name)


def raised_bar(folder, depth=12.0, beside=True, red_back=False, name="demo - kitchen"):
    """A 60" bar top `depth` deep: green on both long sides and at the right (open) end, red at the left end (the wall),
    nothing drawn inside. beside: its knee wall drawn as a closed black 58" x 6" outline 10" below it, with its own two
    labels drawn as the templating software draws them. red_back: the back long side red (against a wall)."""
    d, m = _doc()
    d.layers.add("Dimensions", color=1)
    d.layers.add("Connector_lines", color=8)
    L, D = 60.0, depth
    m.add_line((0, 0), (L, 0), dxfattribs=G)                          # front, the seating side
    m.add_line((L, 0), (L, D), dxfattribs=G)                          # the open end
    m.add_line((L, D), (0, D), dxfattribs=R if red_back else G)       # back, the kitchen side
    m.add_line((0, D), (0, 0), dxfattribs=R)                          # the end against the wall
    if beside:
        x0, x1, y0, y1 = 1.0, 59.0, -16.0, -10.0
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            m.add_line(a, b, dxfattribs=K)
        _dim(m, "58", x0, x1, -22.0, y0)                               # below it: the wall's length
        _dim(m, "6", y0, y1, 65.0, x1, vertical=True)                  # right of it: its width
    return _save(d, folder, name)


def bar_on_knee_wall(folder, past=(7.0, 1.5), wall=6.5, name="demo - bar"):
    """A 60" bar top between two walls (red ends), green front and back, on a knee wall drawn inside it: two black
    lines, the wall's faces, past[0] in from the front and past[1] in from the back. The top is past[0] + wall + past[1]
    deep (15" by default)."""
    d, m = _doc()
    L, D = 60.0, past[0] + wall + past[1]
    m.add_line((0, 0), (L, 0), dxfattribs=G)
    m.add_line((L, 0), (L, D), dxfattribs=R)
    m.add_line((L, D), (0, D), dxfattribs=G)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, past[0]), (L, past[0]), dxfattribs=K)
    m.add_line((0, D - past[1]), (L, D - past[1]), dxfattribs=K)
    return _save(d, folder, name)


def l_bar(folder, name="demo - kitchen bar"):
    """An L-shaped bar, both legs 16" deep: one 60" along the bottom, one 56" up the right; red where each leg ends at
    a wall, green elsewhere; the knee wall drawn inside as two L-shaped black lines, its faces 7" in from the outer
    edges and 1 1/2" in from the inner edges (a 7 1/2" wall)."""
    d, m = _doc()
    pts = [(0, 0), (60, 0), (60, 56), (44, 56), (44, 16), (0, 16)]
    for a, b, c in zip(pts, pts[1:] + pts[:1], (G, G, R, G, G, R)):
        m.add_line(a, b, dxfattribs=c)
    for a, b in (((0, 7), (53, 7)), ((53, 7), (53, 56)), ((0, 14.5), (45.5, 14.5)), ((45.5, 14.5), (45.5, 56))):
        m.add_line(a, b, dxfattribs=K)
    return _save(d, folder, name)


def surround(folder, arch=0.0, name="demo - surround"):
    """A 50" x 40" fireplace surround, square corners: one piece shaped like an upside-down U round a 34" x 30" opening,
    legs 8" wide. All bevel (green) but the feet of the two legs, which stand on the floor (red)."""
    d, m = _doc()
    W, H, leg, top = 50.0, 40.0, 8.0, 30.0
    pts = [(0, 0), (leg, 0), (leg, top), (W - leg, top), (W - leg, 0), (W, 0), (W, H), (0, H)]
    for k, (a, b, c) in enumerate(zip(pts, pts[1:] + pts[:1], (R, G, G, G, R, G, G, G))):
        if arch and k == 6:                                      # the top drawn as an arch of radius `arch`
            sag = arch - math.sqrt(arch ** 2 - (W / 2) ** 2)
            half = math.degrees(math.asin(W / 2 / arch))
            m.add_arc((W / 2, H - arch + sag), arch, 90 - half, 90 + half, dxfattribs=G)
            continue
        m.add_line(a, b, dxfattribs=c)
    return _save(d, folder, name)


def rounded_l(folder, name="demo - kitchen l"):
    """An L-shaped kitchen top with no overhang: no cabinet line, and its legs are 24" deep like bare cabinets, along a back wall and a left
    wall (red), the right end against a panel (red): a 1/4" radius outside corner at the bottom end of the left leg, a 1/2" radius inside
    corner where the two fronts meet, and square corners between the walls and where a front meets a wall."""
    d, m = _doc()
    D = 24.0
    m.add_line((0, 0), (D - 0.25, 0), dxfattribs=G)                   # the left leg's exposed end
    m.add_arc((D - 0.25, 0.25), 0.25, 270, 0, dxfattribs=G)           # R 1/4"
    m.add_line((D, 0.25), (D, 34.0), dxfattribs=G)                    # the left leg's front
    m.add_arc((D + 0.5, 34.0), 0.5, 90, 180, dxfattribs=G)            # R 1/2", inside corner
    m.add_line((D + 0.5, 34.5), (60.0, 34.5), dxfattribs=G)           # the back leg's front
    m.add_line((60.0, 34.5), (60.0, 34.5 + D), dxfattribs=R)          # against a panel
    m.add_line((60.0, 34.5 + D), (0, 34.5 + D), dxfattribs=R)         # back wall
    m.add_line((0, 34.5 + D), (0, 0), dxfattribs=R)                   # left wall
    return _save(d, folder, name)


def post_notch(folder, name="demo - kitchen post"):
    """kitchen_run's 60" x 25 1/2" top with a 5" notch in its back edge, round a post, the wall drawn 1/16" outside all of it: the notch's
    two inside corners have a 3/4" radius, and in the notch is no room for a word."""
    d, m = _doc()
    L, D, r, x0, x1, y, k, g = 60.0, 25.5, 0.25, 27.5, 32.5, 20.5, 0.75, 1 / 16
    m.add_line((0, 0), (L - r, 0), dxfattribs=G); m.add_arc((L - r, r), r, 270, 0, dxfattribs=G); m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (x1, D), dxfattribs=R); m.add_line((x1, D), (x1, y + k), dxfattribs=R)
    m.add_arc((x1 - k, y + k), k, 270, 0, dxfattribs=R); m.add_line((x1 - k, y), (x0 + k, y), dxfattribs=R)
    m.add_arc((x0 + k, y + k), k, 180, 270, dxfattribs=R); m.add_line((x0, y + k), (x0, D), dxfattribs=R)
    m.add_line((x0, D), (0, D), dxfattribs=R); m.add_line((0, D), (0, 0), dxfattribs=R)
    wall = [(0, D + g), (x0 + g, D + g), (x0 + g, y + g), (x1 - g, y + g), (x1 - g, D + g), (L, D + g)]
    for a, b in [*zip(wall, wall[1:]), ((-g, 0), (-g, D)), ((0, 1.5), (L - 1, 1.5)), ((L - 1, 1.5), (L - 1, D))]:
        m.add_line(a, b, dxfattribs=K)
    return _save(d, folder, name)


def long_top(folder, length=160.0, cut=(22.0, 15.0), front=3.0, name="demo - kitchen long top"):
    """A 160" x 25 1/2" run, so everything on it is small on a picture: the walls 1/8" outside the back and the left end, and a green
    cut-out 22" x 15" with 1" radius corners, 3" behind the front edge."""
    d, m = _doc()
    L, D, r, x = length, 25.5, 0.25, length * 0.6
    m.add_line((0, 0), (L - r, 0), dxfattribs=G); m.add_arc((L - r, r), r, 270, 0, dxfattribs=G); m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R); m.add_line((0, D), (0, 0), dxfattribs=R)
    for a, b in (((0, 1.5), (L - 1, 1.5)), ((L - 1, 1.5), (L - 1, D)), ((0, D + 0.125), (L, D + 0.125)), ((-0.125, 0), (-0.125, D))):
        m.add_line(a, b, dxfattribs=K)
    _rounded(m, x - cut[0] / 2, front, x + cut[0] / 2, front + cut[1], 1.0, G)
    return _save(d, folder, name)


def narrow_bar(folder, name="demo - kitchen"):
    """A 12" x 60" bar top drawn upright (its long sides left and right, green), red at the bottom (the wall), green at
    the top, with its 6" knee wall drawn as an outline beside it: a piece narrower than its label."""
    d, m = _doc()
    m.add_line((0, 0), (12, 0), dxfattribs=R)
    m.add_line((12, 0), (12, 60), dxfattribs=G)
    m.add_line((12, 60), (0, 60), dxfattribs=G)
    m.add_line((0, 60), (0, 0), dxfattribs=G)
    for a, b in (((20, 1), (26, 1)), ((26, 1), (26, 59)), ((26, 59), (20, 59)), ((20, 59), (20, 1))):
        m.add_line(a, b, dxfattribs=K)
    return _save(d, folder, name)


def crowded_vanity(folder, name="demo - vanity small sink"):
    """A small 36" x 22" vanity with everything close together: walls at the back and on the left (red, each with its
    wall line 1/16" outside), a 1/4" radius at the front right corner, cabinet lines 1 1/2" and 1" in, a blue sink
    cabinet box 20" wide, a green cut-out with 1 3/4" radius corners, and a 4" splash drawn above it."""
    d, m = _doc()
    L, D, r, g = 36.0, 22.0, 0.25, 1 / 16
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, D + g), (L, D + g), dxfattribs=K)                  # the walls as measured
    m.add_line((-g, 0), (-g, D), dxfattribs=K)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)                # cabinet lines
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    _box(m, 8.0, 2.0, 28.0, 20.0, dict(layer="External", color=5))     # the sink cabinet
    _rounded(m, 11.0, 5.0, 25.0, 17.0, 1.75, G)                       # the sink cut-out
    y0, y1 = D + 3.0, D + 7.0                                         # the splash, drawn above the top
    m.add_line((0, y0), (L, y0), dxfattribs=R)
    m.add_line((L, y0), (L, y1), dxfattribs=R)
    m.add_line((L, y1), (0, y1), dxfattribs=G)
    m.add_line((0, y1), (0, y0), dxfattribs=R)
    return _save(d, folder, name)


def crowded_l(folder, name="demo - kitchen l sink"):
    """rounded_l's L with a sink cabinet right at the inside corner: a blue box 28" wide on the back leg with a green
    cut-out (1/2" radius corners) in it, cabinet lines 1 1/2" inside both fronts and 1" inside the open end, and wall
    lines 1/16" outside the back and left walls."""
    path = rounded_l(folder, name=name)
    d = ezdxf.readfile(path)
    m = d.modelspace()
    g = 1 / 16
    m.add_line((0, 60.0 + g), (60.0, 60.0 + g), dxfattribs=K)
    m.add_line((-g, 0), (-g, 60.0), dxfattribs=K)
    m.add_line((0, 1.0), (24.0, 1.0), dxfattribs=K)
    m.add_line((24.0, 1.0), (24.0, 36.0), dxfattribs=K)
    m.add_line((24.0, 36.0), (60.0, 36.0), dxfattribs=K)
    _box(m, 28.0, 37.5, 56.0, 58.5, dict(layer="External", color=5))
    _rounded(m, 31.0, 40.0, 53.0, 56.0, 0.5, G)
    d.saveas(path)
    return path


def two_groups(folder, name="demo - kitchen groups"):
    """One drawing with two groups of tops: range_pair's two 40" runs with a 30" range opening between them, and 34"
    above them kitchen_splash's 60" run with its backsplash."""
    path = range_pair(folder, name=name)
    d = ezdxf.readfile(path)
    m = d.modelspace()
    L, D, r, up = 60.0, 25.5, 0.25, 60.0
    m.add_line((0, up), (L - r, up), dxfattribs=G)
    m.add_arc((L - r, up + r), r, 270, 0, dxfattribs=G)
    m.add_line((L, up + r), (L, up + D), dxfattribs=G)
    m.add_line((L, up + D), (0, up + D), dxfattribs=R)
    m.add_line((0, up + D), (0, up), dxfattribs=R)
    m.add_line((0, up + 1.5), (L - 1.0, up + 1.5), dxfattribs=K)
    m.add_line((L - 1.0, up + 1.5), (L - 1.0, up + D), dxfattribs=K)
    y0, y1 = up + D + 3.0, up + D + 7.0
    for a, b, attrs in (((0, y0), (L, y0), R), ((L, y0), (L, y1), R), ((L, y1), (0, y1), G), ((0, y1), (0, y0), R)):
        m.add_line(a, b, dxfattribs=attrs)
    d.saveas(path)
    return path


def full_height(folder, width=34.0, height=25.0, band=6.0, notch=2.0, upper=7.0, walls=True, name="demo - full height",
                band_walls=False, gap=1 / 16):
    """A full-height splash instead of tile, drawn upright: `width` wide along a `band` high strip at the bottom, narrower
    by `notch` on each side above it (2" green ledges), `height` in all. Red at the bottom (it stands on the counter), red
    on the band's sides, at the top and on the upper `upper` inches of each side (under and beside the cabinets), green on
    the sides between. walls: the walls as measured, black, `gap` (1/16") outside the top and the upper sides; band_walls:
    also outside the band's two sides (Task 39: with gap 0 the black lines lie on the red ones)."""
    d, m = _doc()
    W, H, b, n, u = width, height, band, notch, upper
    pts = [(0, 0), (W, 0), (W, b), (W - n, b), (W - n, H - u), (W - n, H), (n, H), (n, H - u), (n, b), (0, b)]
    cols = [R, R, G, G, R, R, R, G, G, R]               # bottom, band, ledge, side, upper side, top, upper side, side, ledge, band
    for (a, e), c in zip(zip(pts, pts[1:] + pts[:1]), cols):
        m.add_line(a, e, dxfattribs=c)
    if walls:
        g = gap
        for a, e in (((W - n + g, H - u), (W - n + g, H + g)), ((W - n + g, H + g), (n - g, H + g)), ((n - g, H + g), (n - g, H - u))):
            m.add_line(a, e, dxfattribs=K)
        if band_walls:
            for a, e in (((W + g, 0), (W + g, b)), ((-g, b), (-g, 0))):
                m.add_line(a, e, dxfattribs=K)
    return _save(d, folder, name)


def named_sink(folder, text="large rect", at=(24.0, 11.0), cut=True, name="demo - vanity named sink"):
    """vanity's 48" x 22" top with a blue sink cabinet box, 20" x 17", in the middle, and a green cut-out (1" radius
    corners) in it (cut=False: an empty box), with `text` typed on the drawing at `at` (None: nothing typed)."""
    path = vanity(folder, name=name)
    d = ezdxf.readfile(path)
    m = d.modelspace()
    _box(m, 14.0, 2.5, 34.0, 19.5, dict(layer="External", color=5))
    if cut:
        _rounded(m, 17.0, 5.0, 31.0, 17.0, 1.0, G)
    if text is not None:
        d.layers.add("Text", color=7)
        m.add_text(text, height=1.0, dxfattribs=dict(layer="Text", insert=at))
    d.saveas(path)
    return path


def library_sink(folder, name="demo - vanity library sink"):
    """vanity()'s 48" x 22" top with a sink placed from the shop's library, on a layer of its own: the green cut-out, 14" x 12" with 1"
    radius corners, the sink's rim round it and its centre lines, in a 20" x 17" blue cabinet box."""
    path = vanity(folder, name=name, gap=1 / 16)
    d = ezdxf.readfile(path)
    m = d.modelspace()
    d.layers.add("Large_Rectangle", color=7)
    _box(m, 14.0, 2.5, 34.0, 19.5, B)
    _rounded(m, 17.0, 5.0, 31.0, 17.0, 1.0, dict(layer="Large_Rectangle", color=3))
    _rounded(m, 16.0, 4.0, 32.0, 18.0, 1.5, dict(layer="Large_Rectangle"))
    for a, b in (((24.0, 4.0), (24.0, 18.0)), ((16.0, 11.0), (32.0, 11.0))):
        m.add_line(a, b, dxfattribs=dict(layer="Large_Rectangle"))
    d.saveas(path)
    return path


def green_box(folder, wall=0.75, size=(30.0, 19.5), corner=0.0, sink=False, name="demo - vanity green box"):
    """vanity's 48" x 22" top with a green box, `size` wide x deep, its back `wall` from the red edge behind it: the sink
    cabinet, drawn in the wrong color. corner: a radius at its corners (a real cut-out has one); sink: a green cut-out,
    1" radius corners, in the box."""
    path = vanity(folder, name=name)
    d = ezdxf.readfile(path)
    m = d.modelspace()
    x0, y1 = 8.0, 22.0 - wall
    if corner:
        _rounded(m, x0, y1 - size[1], x0 + size[0], y1, corner, G)
    else:
        _box(m, x0, y1 - size[1], x0 + size[0], y1, G)
    if sink:
        _rounded(m, 14.0, 4.0, 32.0, 16.0, 1.0, G)
    d.saveas(path)
    return path


def standing_bar(folder, wall="right", name="demo - kitchen"):
    """A 12" x 60" kitchen top drawn standing up (taller than wide): a wall (red) along one long side (`wall`, "right" or
    "left"), the other long side the front (green, a cabinet line 1 1/2" in), the two short ends green with a cabinet line
    3/4" in. For the email picture, which lays it across with the wall at the top."""
    d, m = _doc()

    def X(x):                                        # the wall on the left: the same drawing, mirrored
        return x if wall == "right" else 12.0 - x
    m.add_line((X(0), 0), (X(0), 60), dxfattribs=G)                    # the front
    m.add_line((X(12), 0), (X(12), 60), dxfattribs=R)                  # the wall
    m.add_line((X(0), 0), (X(12), 0), dxfattribs=G)                    # the ends
    m.add_line((X(0), 60), (X(12), 60), dxfattribs=G)
    m.add_line((X(1.5), 0.75), (X(1.5), 59.25), dxfattribs=K)          # the cabinet
    m.add_line((X(1.5), 0.75), (X(12), 0.75), dxfattribs=K)
    m.add_line((X(1.5), 59.25), (X(12), 59.25), dxfattribs=K)
    return _save(d, folder, name)


def _run(m, L, D, r=0.25):
    """A kitchen run L x D: walls (red) at the back and on the left, the front and the right end green, a radius r at the
    front-right corner, the cabinet line 1 1/2" in from the front and 1" in from the right end."""
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)


def peninsula(folder, seat=12.0, name="demo - kitchen peninsula"):
    """A 72" x 36" peninsula: a wall (red) at its left end only; the front (bottom), the right end and the back (top)
    green, 1/4" radius corners at the right end. The cabinets 1 1/2" in from the front, 1" from the right end and `seat`
    from the back: a seating overhang on that side."""
    d, m = _doc()
    L, D, r = 72.0, 36.0, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D - r), dxfattribs=G)
    m.add_arc((L - r, D - r), r, 0, 90, dxfattribs=G)
    m.add_line((L - r, D), (0, D), dxfattribs=G)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)
    m.add_line((L - 1.0, 1.5), (L - 1.0, D - seat), dxfattribs=K)
    m.add_line((L - 1.0, D - seat), (0, D - seat), dxfattribs=K)
    return _save(d, folder, name)


def kitchen_tall(folder, shift=0.0, length=None, name="demo - kitchen behind"):
    """A 60" x 25 1/2" kitchen run (_run) and, 8" behind its back wall, a black outline `length` x 20" (as long as the
    run by default): where a tall splash will be templated later. shift: moves the outline sideways."""
    d, m = _doc()
    L, D = 60.0, 25.5
    _run(m, L, D)
    _box(m, shift, D + 8.0, shift + (L if length is None else length), D + 28.0, K)
    return _save(d, folder, name)


def fireplace_set(folder, label=None, name="demo - fireplace"):
    """A fireplace in one file: the surround (the upside-down U of surround(): 50" x 40", 8" legs, bevel-green but the
    red feet) and, drawn below it, a 60" x 16" piece, green but its red back. label: a word written inside that piece."""
    d, m = _doc()
    W, H, leg, top = 50.0, 40.0, 8.0, 30.0
    pts = [(0, 0), (leg, 0), (leg, top), (W - leg, top), (W - leg, 0), (W, 0), (W, H), (0, H)]
    for a, b, c in zip(pts, pts[1:] + pts[:1], (R, G, G, G, R, G, G, G)):
        m.add_line(a, b, dxfattribs=c)
    y0 = -30.0
    for a, b, c in (((-5, y0), (55, y0), G), ((55, y0), (55, y0 + 16), G), ((55, y0 + 16), (-5, y0 + 16), R),
                    ((-5, y0 + 16), (-5, y0), G)):
        m.add_line(a, b, dxfattribs=c)
    if label:
        m.add_text(label, dxfattribs=dict(layer="0", height=1.0, insert=(25.0, y0 + 8)))
    return _save(d, folder, name)


def _open_run(m, x0=0.0, gap=1.5, cab=1.5):
    """A 72" x 25 1/2" kitchen run at x0 (_run's), its left wall stopping `gap` short of the front: the outline is open
    there, at the left end of the front, as on a real kitchen (2026-12-11). Its cabinet line `cab` in from the front."""
    L, D, r = 72.0, 25.5, 0.25
    m.add_line((x0, 0), (x0 + L - r, 0), dxfattribs=G)
    m.add_arc((x0 + L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((x0 + L, r), (x0 + L, D), dxfattribs=G)
    m.add_line((x0 + L, D), (x0, D), dxfattribs=R)
    m.add_line((x0, D), (x0, gap), dxfattribs=R)
    m.add_line((x0, cab), (x0 + L - 1.0, cab), dxfattribs=K)
    m.add_line((x0 + L - 1.0, cab), (x0 + L - 1.0, D), dxfattribs=K)


def open_end(folder, gap=1.5, cab=1.5, name="demo - kitchen open end"):
    """_open_run alone: open `gap` at the left end of its front, its cabinet line `cab` in from the front. With gap ==
    cab the gap runs from the front to the cabinet line, where the cabinet's end panel stops: the end of an overhang left
    open (the shop, 2026-12-12)."""
    d, m = _doc()
    _open_run(m, gap=gap, cab=cab)
    return _save(d, folder, name)


def gappy_kitchen(folder, name="demo - kitchen gaps"):
    """Two tops, each outline open: a 72" run open for 1 1/2" at the left end of its front (_open_run), and, beside it,
    a 30" x 25 1/2" top open for 5/32" at its back right corner, where its green right end stops short of the wall."""
    d, m = _doc()
    _open_run(m, gap=1.5)
    x0, L, D, r = 100.0, 30.0, 25.5, 0.25
    m.add_line((x0, 0), (x0 + L - r, 0), dxfattribs=G)
    m.add_arc((x0 + L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((x0 + L, r), (x0 + L, D - 5 / 32), dxfattribs=G)
    m.add_line((x0 + L, D), (x0, D), dxfattribs=R)
    m.add_line((x0, D), (x0, 0), dxfattribs=R)
    m.add_line((x0, 1.5), (x0 + L - 1.0, 1.5), dxfattribs=K)
    m.add_line((x0 + L - 1.0, 1.5), (x0 + L - 1.0, D), dxfattribs=K)
    return _save(d, folder, name)


def open_sink(folder, gap=1.5, cut=(31.5, 20.5), box=34.0, name="demo - kitchen open sink"):
    """_open_run open by `gap`, with a blue sink cabinet box `box` wide (round the middle, 37" along the front, 2 1/4" to 24" from it) and in
    it a red cut-out `cut` with 3/8" radius corners, 3" from the front, centred in the box: a drop-in sink's cut-out
    (the shop, 2026-12-11: "If the sink cut out is red then it is a drop sink")."""
    d, m = _doc()
    _open_run(m, gap=gap)
    _box(m, 37.0 - box / 2, 2.25, 37.0 + box / 2, 24.0, B)
    w, dd = cut
    _rounded(m, 37.0 - w / 2, 3.0, 37.0 + w / 2, 3.0 + dd, 0.375, R)
    return _save(d, folder, name)


def outlet_splash(folder, name="demo - kitchen outlets"):
    """A 72" x 25 1/2" kitchen run (_run) and above it a 72" x 8" backsplash strip, red but its green right end, with three
    red 2 1/2" x 4" cut-outs in it: outlets (the shop, 2026-12-11: "If it is really small like here this is outlet cut out
    in the backsplash")."""
    d, m = _doc()
    _run(m, 72.0, 25.5)
    y0, y1 = 28.0, 36.0
    for a, b, c in (((0, y0), (72, y0), R), ((72, y0), (72, y1), G), ((72, y1), (0, y1), R), ((0, y1), (0, y0), R)):
        m.add_line(a, b, dxfattribs=c)
    for x in (10.0, 30.0, 60.0):
        _box(m, x, 30.0, x + 2.5, 34.0, R)
    return _save(d, folder, name)


def sink_and_cooktop(folder, name="demo - kitchen sink and cooktop"):
    """A 120" x 25 1/2" kitchen run (_run) with two blue boxes 33" wide: a green 30" x 16" sink cut-out in the first, a red
    30" x 21" cut-out in the second: that one is the cooktop, the kitchen's sink being the green one."""
    d, m = _doc()
    _run(m, 120.0, 25.5)
    _box(m, 10.0, 2.25, 43.0, 24.0, B)
    _box(m, 11.5, 4.0, 41.5, 20.0, G)
    _box(m, 70.0, 2.25, 103.0, 24.0, B)
    _box(m, 71.5, 2.5, 101.5, 23.5, R)
    return _save(d, folder, name)


def far_note(folder, below=40.0, name="demo - kitchen note"):
    """kitchen_run's 60" x 25 1/2" top with the templater's word written `below` inches under it, far from the top."""
    d, m = _doc()
    _run(m, 60.0, 25.5)
    m.add_text("bevel 3/8 - green area only", dxfattribs=dict(layer="0", height=1.2, insert=(20.0, -below)))
    return _save(d, folder, name)


def long_line(folder, name="demo - kitchen long line"):
    """kitchen_run's 60" x 25 1/2" top and a black line 40" long that starts beside its right end and runs off past it:
    a picture must show it whole (Task 22: "It should never be cropped")."""
    d, m = _doc()
    _run(m, 60.0, 25.5)
    m.add_line((61.0, 30.0), (101.0, 30.0), dxfattribs=K)
    return _save(d, folder, name)


def lines_join(folder, name="demo - kitchen joined"):
    """Two 60" x 25 1/2" runs (_run), 40" apart, and a black line from inside the first that runs into the second: their
    email pictures are one, so that the line is not drawn running into an empty space."""
    d, m = _doc()
    _run(m, 60.0, 25.5)
    for a, b, c in (((100, 0), (160, 0), G), ((160, 0), (160, 25.5), G), ((160, 25.5), (100, 25.5), R), ((100, 25.5), (100, 0), R)):
        m.add_line(a, b, dxfattribs=c)
    m.add_line((100, 1.5), (159, 1.5), dxfattribs=K)
    m.add_line((159, 1.5), (159, 25.5), dxfattribs=K)
    m.add_line((20.0, 12.0), (110.0, 12.0), dxfattribs=K)
    return _save(d, folder, name)


def range_notch(folder, width=30.0, name="demo - kitchen notch"):
    """A 90" x 51" top (a wall at the back and at the left end, its front and right end green, a 1/2" radius at the
    front-right corner) with a notch `width` wide and 25 1/2" deep cut into its front at 30", edged yellow on its three
    sides: a slide-in range goes there (the shop, 2026-12-11). The cabinet line 1 1/2" in from the front and from the
    right end (a front too: it is the longer edge there)."""
    d, m = _doc()
    L, D, n0, nd, r = 90.0, 51.0, 30.0, 25.5, 0.5
    n1 = n0 + width
    for a, b, c in (((0, 0), (n0, 0), G), ((n0, 0), (n0, nd), Y), ((n0, nd), (n1, nd), Y), ((n1, nd), (n1, 0), Y),
                    ((n1, 0), (L - r, 0), G)):
        m.add_line(a, b, dxfattribs=c)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (n0 - 1.5, 1.5), dxfattribs=K)
    m.add_line((n1 + 1.5, 1.5), (L - 1.5, 1.5), dxfattribs=K)
    m.add_line((L - 1.5, 1.5), (L - 1.5, D), dxfattribs=K)
    return _save(d, folder, name)


def seating_front(folder, seat=14.0, name="demo - kitchen seating front"):
    """A 72" x 36" kitchen run: walls at the back and on the left, the front and the right end green (1/4" radius between
    them), the cabinets `seat` in from the front and 1" from the right end: seating space at the front."""
    d, m = _doc()
    L, D, r = 72.0, 36.0, 0.25
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, seat), (L - 1.0, seat), dxfattribs=K)
    m.add_line((L - 1.0, seat), (L - 1.0, D), dxfattribs=K)
    return _save(d, folder, name)


def peninsula_sink(folder, name="demo - kitchen peninsula sink"):
    """peninsula()'s 72" x 36" peninsula (seating 12" at the back) with an empty blue sink box 30" wide, 2 1/4" to 23" from
    the front: a cabinet line lies between the box and each finished edge, 1 1/2" in at the front, 12" at the back."""
    d, m = _doc()
    L, D, r, seat = 72.0, 36.0, 0.25, 12.0
    m.add_line((0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D - r), dxfattribs=G)
    m.add_arc((L - r, D - r), r, 0, 90, dxfattribs=G)
    m.add_line((L - r, D), (0, D), dxfattribs=G)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1.0, 1.5), dxfattribs=K)
    m.add_line((L - 1.0, 1.5), (L - 1.0, D - seat), dxfattribs=K)
    m.add_line((L - 1.0, D - seat), (0, D - seat), dxfattribs=K)
    _box(m, 20.0, 2.25, 50.0, 23.0, B)
    return _save(d, folder, name)


def wall_follow(folder, how="kink", name=None):
    """A 72" x 25 1/2" kitchen run (front green, right end green, back red) whose red left end is drawn as the templater
    draws a wall that is not straight, with its black wall line 1/16" out along it all, as on three real tops (2026-12-12):
    how="kink": two red lines with a 1 deg kink 7 5/8" from the front; "arc": a red line and a very flat red arc (r 300");
    "half": straight, the wall line along its back half only. The wall line along the lower part runs on 1/2" past the
    front corner (the wall goes on), and the back wall line 1/16" out along the back."""
    import math
    d, m = _doc()
    L, D, r, g = 72.0, 25.5, 0.25, 1 / 16
    if how == "kink":
        k = 7.625
        x0 = -k * math.tan(math.radians(1.0))                     # the front starts here: the lower part leans 1 deg
        m.add_line((0, D), (0, k), dxfattribs=R)
        m.add_line((0, k), (x0, 0), dxfattribs=R)
        m.add_line((-g, D + g), (-g, k), dxfattribs=K)
        u = (x0 - 0, 0 - k)
        n = math.hypot(*u)
        u = (u[0] / n, u[1] / n)
        m.add_line((-g, k), (x0 - g + u[0] * 0.5, u[1] * 0.5 - 0.0), dxfattribs=K)     # on past the front corner
    elif how == "arc":
        x0, R_ = 0.0, 300.0
        cx = math.sqrt(R_ ** 2 - 36.0)
        m.add_line((0, D), (0, 12.0), dxfattribs=R)
        m.add_arc((cx, 6.0), R_, math.degrees(math.atan2(6.0, -cx)), math.degrees(math.atan2(-6.0, -cx)) + 360, dxfattribs=R)
        m.add_arc((cx, 6.0), R_ + g, math.degrees(math.atan2(6.0, -cx)), math.degrees(math.atan2(-6.0, -cx)) + 360, dxfattribs=K)
        m.add_line((-g, D + 0.6), (-g, 12.0), dxfattribs=K)        # on past the back corner
    else:
        x0 = 0.0
        m.add_line((0, D), (0, 0), dxfattribs=R)
        m.add_line((-g, D + g), (-g, D / 2), dxfattribs=K)         # along the back half only
    m.add_line((x0, 0), (L - r, 0), dxfattribs=G)
    m.add_arc((L - r, r), r, 270, 0, dxfattribs=G)
    m.add_line((L, r), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D + g), (L, D + g), dxfattribs=K)
    m.add_line((0.5, 1.5), (L - 1.0, 1.5), dxfattribs=K)
    m.add_line((L - 1.0, 1.5), (L - 1.0, D), dxfattribs=K)
    return _save(d, folder, name or f"demo - kitchen wall {how}")


# ---------------------------------------------------------------------------------------------------------------------
# for the CNC check's tests: a template from a short description, so that a made-up program can cut its very pieces
# ---------------------------------------------------------------------------------------------------------------------
M = dict(layer="External", color=6)    # magenta (purple): a mitered edge, 45° (Task 53)
COLOURS = {"g": G, "r": R, "y": Y, "k": K, "m": M}


def shaped(folder, pieces, black=(), name="demo - kitchen"):
    """A template drawn from a short description. Each piece is a dict:
        pts       its corners, counter-clockwise
        colors    one letter per edge (edge i runs from corner i to corner i + 1): g green, r red, y yellow, m purple
        radius    {corner: radius}: that corner drawn as an arc (in green, or the colour in `arc`)
        sinks     [(x, y, w, h, r)]: cut-outs drawn green, with corner radius r (0: square)
        cooktops  [(x, y, w, h)]: cut-outs drawn red
        holes     [(x, y, d)]: round holes d across, centred at (x, y), drawn red (Task 63)
        boxes     [(x, y, w, h)]: sink cabinet boxes, drawn blue
        blue      [corners]: other closed blue shapes (Task 84: a corner cabinet, a sink's own edge)
        lines     [((x, y), (x, y))]: black lines inside it (cabinet lines)
    black: closed black outlines outside the pieces (lists of corners): the rough tall splashes to come.
    The corners are rounded the same way tests/cnc_synthetic.py rounds them, so a made-up program cut from the same
    corners fits the template to the last digit."""
    from cnc_synthetic import chain
    d, m = _doc()
    for p in pieces:
        for el in chain(p["pts"], p.get("radius")):
            if el[0] == "line":
                m.add_line(el[1], el[2], dxfattribs=COLOURS[p["colors"][el[3]]])
            else:
                a, b = (el[1], el[2]) if el[4] else (el[2], el[1])       # a DXF arc runs counter-clockwise
                c = el[3]
                m.add_arc(c, math.dist(el[1], c), math.degrees(math.atan2(a[1] - c[1], a[0] - c[0])) % 360,
                          math.degrees(math.atan2(b[1] - c[1], b[0] - c[0])) % 360, dxfattribs=COLOURS[p.get("arc", "g")])
        for x, y, w, h, r in p.get("sinks", ()):
            _rounded(m, x, y, x + w, y + h, r, G) if r else _box(m, x, y, x + w, y + h, G)
        for x, y, w, h in p.get("cooktops", ()):
            _box(m, x, y, x + w, y + h, R)
        for x, y, dia in p.get("holes", ()):
            m.add_circle((x, y), dia / 2, dxfattribs=R)
        for x, y, w, h in p.get("boxes", ()):
            _box(m, x, y, x + w, y + h, B)
        for pts in p.get("blue", ()):
            for a, b in zip(pts, pts[1:] + pts[:1]):
                m.add_line(a, b, dxfattribs=B)
        for a, b in p.get("lines", ()):
            m.add_line(a, b, dxfattribs=K)
    for pts in black:
        for a, b in zip(pts, pts[1:] + pts[:1]):
            m.add_line(a, b, dxfattribs=K)
    return _save(d, folder, name)


def range_splash(folder, past=1 / 16, width=60.0, height=17.5, notch=(30.0, 0.75), outlets=((12.0, 7.0), (48.0, 7.0)),
                 right_gap=3 / 16, top_gap=1 / 8, ret=1.5, name="demo - range splash"):
    """A full-height splash behind a range, drawn upright as the templater draws it (Task 45): `width` × `height`, its
    bottom line (red: it stands on the counter) drawn from wall to wall, `past` beyond each side edge; a `notch` (wide,
    deep) in the middle of its top; outlets of 2 1/2" × 4" (red) with their centres `outlets` (x from the left end,
    their bottom above the counter); the left end green (exposed), the top red but its first `ret` inches green (the
    polish where the cabinet ends, a black tick at the stop); the walls as measured, black, `top_gap` above the top and
    the notch and `right_gap` beside the right end."""
    d, m = _doc()
    W, H, (nw, nd) = width, height, notch
    a, b = (W - nw) / 2, (W + nw) / 2
    m.add_line((-past, 0), (W + past, 0), dxfattribs=R)                     # the bottom, drawn from wall to wall
    m.add_line((W, 0), (W, H), dxfattribs=R)                                # the right end
    top = [(W, H), (b, H), (b, H - nd), (a, H - nd), (a, H), (ret, H)]
    for p, q in zip(top, top[1:]):
        m.add_line(p, q, dxfattribs=R)
    m.add_line((ret, H), (0, H), dxfattribs=G)                              # the return, polished where the cabinet ends
    m.add_line((0, H), (0, 0), dxfattribs=G)                                # the left end, exposed
    g, k = top_gap, right_gap
    for p, q in (((W + k, 0), (W + k, H + g)), ((W + k, H + g), (b - g, H + g)), ((b - g, H + g), (b - g, H - nd + g)),
                 ((b - g, H - nd + g), (a + g, H - nd + g)), ((a + g, H - nd + g), (a + g, H + g)), ((a + g, H + g), (ret, H + g))):
        m.add_line(p, q, dxfattribs=K)
    m.add_line((ret, H + 0.05), (ret, H + 1.0), dxfattribs=K)                # the templater's tick where the cabinet ends
    for x, y in outlets:
        _box(m, x - 1.25, y, x + 1.25, y + 4.0, R)
    return _save(d, folder, name)


def tall_splash(folder, colors="rrrr", over=((-0.125, 60.125),), outlets=(), pts=None, radius=None, more=(), name="demo - sink splash"):
    """A full-height splash of 60" x 17 1/2" with its corner at (0, 0), or the shape `pts`, an edge's color each as in `shaped` (from its bottom on, to
    the right). over: [(x, x)], black lines 1/8" over its top: the upper cabinets' bottom. outlets: [(x, y)] or [(x, y, w, h)], their lower left
    corners; 2 1/2" x 4" where no size is given. more: other pieces, as in `shaped` (Task 86)."""
    pts = pts or [(0, 0), (60, 0), (60, 17.5), (0, 17.5)]
    top = max(y for _, y in pts) + 0.125
    return shaped(folder, [dict(pts=pts, colors=colors, radius=radius or {}, cooktops=[(*o, 2.5, 4.0)[:4] for o in outlets],
                                lines=[((a, top), (b, top)) for a, b in over]), *more], name=name)


def seam_splash(folder, past=1 / 32, ends=(12.0, 10.0), strip=(80.0, 3.5), height=17.0, wall=1.25, color=None, outlets=None, top=None, over=(),
                name="demo - sink splash"):
    """A U-shaped full-height splash under a window (Task 71): two ends `ends` wide and `height` tall with a strip
    `strip` (long, tall) between them, drawn as one outline. The templater's seams: two red lines (`color`, another one)
    that carry straight on from the inner side of each end, from the strip's top corners down to the bottom line, whose
    middle bows up by 1/16", so they run `past` it, and end in the middle of a line. The tops (`top`, another color) and the inner sides green; the wall
    line `wall` outside the left side; an outlet in the right end, else those of `outlets` [(x, y, w, h)]. over: [(x, x)], black lines 1/8" over the
    tops, the upper cabinets."""
    d, m = _doc()
    (a, b), (L, h), H = ends, strip, height
    x0, x1 = a, a + L                                                       # where the strip begins and ends
    W, bow = x1 + b, 1 / 16
    at = lambda x: bow * (1 - abs(x - W / 2) / (W / 2))                     # noqa: E731  the bottom line, bowed up in its middle
    m.add_line((0, 0), (W / 2, bow), dxfattribs=R)
    m.add_line((W / 2, bow), (W, 0), dxfattribs=R)
    m.add_line((W, 0), (W, H), dxfattribs=R)
    m.add_line((W, H), (x1, H), dxfattribs=top or G)
    m.add_line((x1, H), (x1, h), dxfattribs=G)
    m.add_line((x1, h), (x0, h), dxfattribs=R)                              # the strip's top, under the window
    m.add_line((x0, h), (x0, H), dxfattribs=G)
    m.add_line((x0, H), (0, H), dxfattribs=top or G)
    m.add_line((0, H), (0, 0), dxfattribs=R)
    for x in (x0, x1):
        m.add_line((x, h), (x, at(x) - past), dxfattribs=color or R)        # the seams
    m.add_line((-wall, 0), (-wall, H + 0.1), dxfattribs=K)                   # the wall on the left
    for a, c in over:
        m.add_line((a, H + 0.125), (c, H + 0.125), dxfattribs=K)
    for x, y, w, t in outlets or [(x1 + b / 2 - 2, 9.0, 4.0, 4.0)]:
        _box(m, x, y, x + w, y + t, R)
    return _save(d, folder, name)


def window_splash(folder, name="demo - window splash"):
    """A full-height splash round two windows, cut in pieces by seams that end on the windows (Task 71): 100" × 60", two
    green openings 30" × 40", six red lines: from each window's outer top corner to the side, from its outer bottom
    corner to the foot, and between the two windows at their tops and at their bottoms. Wall lines 1/8" outside the top
    and the sides."""
    d, m = _doc()
    W, H = 100.0, 60.0
    _box(m, 0, 0, W, H, R)
    left, right = (15.0, 5.0, 45.0, 45.0), (55.0, 5.0, 85.0, 45.0)
    for x0, y0, x1, y1 in (left, right):
        _box(m, x0, y0, x1, y1, G)
    for p, q in (((0, 45.0), (15.0, 45.0)), ((85.0, 45.0), (W, 45.0)), ((15.0, 5.0), (15.0, 0)), ((85.0, 5.0), (85.0, 0)),
                 ((45.0, 45.0), (55.0, 45.0)), ((45.0, 5.0), (55.0, 5.0))):
        m.add_line(p, q, dxfattribs=R)
    for p, q in (((-0.125, 0), (-0.125, H + 0.125)), ((-0.125, H + 0.125), (W + 0.125, H + 0.125)), ((W + 0.125, H + 0.125), (W + 0.125, 0))):
        m.add_line(p, q, dxfattribs=K)
    return _save(d, folder, name)


def far_wall(folder, gap=0.75, bow=1 / 32, tilt=0.0, share=1.0, name="demo - range splash"):
    """A full-height splash 60" × 17 1/2" whose wall on the right runs `gap` away from its edge (Task 71): below the
    middle a line, above it an arc bowed `bow`, as the templating software writes a wall that is nearly straight.
    tilt: the wall leans by so many inches over its height; share: how much of the edge the wall line runs beside, from
    the foot. The walls on the left and along the top 1/8" away."""
    d, m = _doc()
    W, H = 60.0, 17.5
    _box(m, 0, 0, W, H, R)
    top = H * share
    x = lambda y: W + gap + tilt * y / H                                    # noqa: E731
    mid = top / 2
    m.add_line((x(0), 0), (x(mid), mid), dxfattribs=K)
    half = math.dist((x(mid), mid), (x(top), top)) / 2
    r = (half * half + bow * bow) / (2 * bow)                               # the arc through both ends, bowed away from the splash
    cx, cy = (x(mid) + x(top)) / 2 - (r - bow), (mid + top) / 2
    turn = math.degrees(math.asin(half / r))
    m.add_arc((cx, cy), r, -turn, turn, dxfattribs=K)
    m.add_line((-0.125, 0), (-0.125, H + 0.125), dxfattribs=K)
    m.add_line((-0.125, H + 0.125), (W + 0.125, H + 0.125), dxfattribs=K)
    return _save(d, folder, name)


def seam_gap(folder, left=1 / 16, right=0.2, overhangs=(1.5, 1.5), name="demo - kitchen seam gap"):
    """A 96" x 25 1/2" kitchen run cut by a seam at 60" (Task 71): its back wall line `left` away along the left piece and
    `right` away along the right one, and its front past the cabinet line by `overhangs` on the two pieces."""
    d, m = _doc()
    L, D, s = 96.0, 25.5, 60.0
    m.add_line((0, 0), (L, 0), dxfattribs=G)
    m.add_line((L, 0), (L, D), dxfattribs=R)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((s, D), (s, 0), dxfattribs=R)                                # the seam
    m.add_line((0, overhangs[0]), (s, overhangs[0]), dxfattribs=K)
    m.add_line((s, overhangs[1]), (L, overhangs[1]), dxfattribs=K)
    m.add_line((-left, 0), (-left, D), dxfattribs=K)
    m.add_line((0, D + left), (s, D + left), dxfattribs=K)
    m.add_line((s, D + right), (L, D + right), dxfattribs=K)
    m.add_line((L + left, D), (L + left, 0), dxfattribs=K)
    return _save(d, folder, name)


def mitered_island(folder, apron=2.9375, deep=None, leave_out=(), longer=0.0, size=(96.0, 42.0), cabinet=(1.5, 1.5, 1.5),
                   name="demo - kitchen mitered island"):
    """An island mitered to four aprons (Task 80), as the templater's exploded view shows one: every mitered edge purple, each apron `apron`
    tall and 8" off the edge it hangs from, its ends mitered to the next ones. deep: (from, to, how deep): a deeper part of the front apron, the
    stone in front of a sink. leave_out: the aprons that are not drawn ("front", "right", "back", "left"). longer: this much more length
    on the back apron. cabinet: how far its lines stay behind the front edge at the left and at the right end, and behind both ends of the island (Task 86);
    at the back they are 12" in, for seating."""
    from cnc_synthetic import rect
    (L, D), h, e = size, apron, 8.0
    front, colors = rect(0, -e - h, L, h), "gmmm"
    if deep:
        a, b, k = deep
        front = [(0, -e - h), (a, -e - h), (a, -e - k), (b, -e - k), (b, -e - h), (L, -e - h), (L, -e), (0, -e)]
        colors = "gggggmmm"
    aprons = dict(front=dict(pts=front, colors=colors), right=dict(pts=rect(L + e, 0, h, D), colors="mgmm"),
                  back=dict(pts=rect(0, D + e, L + longer, h), colors="mmgm"), left=dict(pts=rect(-e - h, 0, h, D), colors="mmmg"))
    a, b, c = cabinet
    lines = [((c, a), (L - c, b)), ((L - c, b), (L - c, D - 12)), ((L - c, D - 12), (c, D - 12)), ((c, D - 12), (c, a))]
    return shaped(folder, [dict(pts=rect(0, 0, L, D), colors="mmmm", lines=lines)] + [p for side, p in aprons.items() if side not in leave_out], name=name)


def waterfalls(folder, legs=("left", "right"), top=True, longer=0.0, behind=True, tall=36.0, size=(90.0, 40.0), floor=1 / 16,
               name="demo - kitchen waterfalls"):
    """An island with a waterfall at each end (Task 80): both legs 8" off the end they are mitered to, purple there and red where they stand on the
    floor, with the end of the cabinet behind them drawn in blue (`behind`), open at the floor for its toe kick ("box": closed). longer: the
    right leg is this much deeper than the top; top=False: the legs alone, as in a drawing of their own. floor: the floor line is this far
    off straight in its middle, as a floor is that was templated (Task 83); 0.0: two lines in one direction; None: one straight line."""
    from cnc_synthetic import rect
    (L, D), e, more, bent = size, 8.0, longer, floor is not None
    pieces = [dict(pts=rect(0, 0, L, D), colors="gmgm", lines=[((0, 1.5), (L, 1.5)), ((0, D - 12), (L, D - 12))])] if top else []
    if "left" in legs:
        pieces.append(dict(pts=rect(-e - tall, 0, tall, D) + [(-e - tall - (floor or 0), D / 2)] * bent, colors="gmgr" + "r" * bent))
    if "right" in legs:
        a, b, c, d4 = rect(L + e, 0, tall, D + more)
        pieces.append(dict(pts=[a, b, *[(L + e + tall + (floor or 0), (D + more) / 2)] * bent, c, d4], colors="gr" + "r" * bent + "gm"))
    path = shaped(folder, pieces, name=name)
    if behind:
        d = ezdxf.readfile(path)
        for s, x in [(-1, -e)] * ("left" in legs) + [(1, L + e)] * ("right" in legs):      # s: which way the floor is
            a, b, kick = x + s, x + s * (tall - 0.5), x + s * (tall - 4.5)
            pts = [(b, D - 12), (a, D - 12), (a, 1.5), (kick, 1.5), (kick, 5), (b, 5)] + [(b, D - 12)] * (behind == "box")
            for p, q in zip(pts, pts[1:]):
                d.modelspace().add_line(p, q, dxfattribs=B)
        d.saveas(path)
    return path


def farmhouse(folder, wide=30.0, deep=19.0, reveal=(0.25, 0.25, 0.25), island=False, colors="ggg", turned=0, long=90.0, name="demo - kitchen farmhouse"):
    """A 90" (`long`) x 25 1/2" run between two walls with a farmhouse sink in its front edge (Task 83): a notch `wide` x `deep`, open to the front, its two
    inside corners rounded, its three sides in `colors`; the sink's own edge, a black line `reveal` inside the stone on the left, at the back and
    on the right (None: not drawn, one of them or all); the cabinet line 1 1/2" in on both sides of the notch. island: the same notch in the long
    side of a 90" x 40" island, green all round. turned: by so many quarter turns."""
    L, D, a = long, 40.0 if island else 25.5, 30.0
    b, end = a + wide, "g" if island else "r"
    pts = [(0, 0), (a, 0), (a, deep), (b, deep), (b, 0), (L, 0), (L, D), (0, D)]
    lines = [((1.5 if island else 0, 1.5), (a - 1.5, 1.5)), ((b + 1.5, 1.5), (L - 1.5 if island else L, 1.5))]
    if island:
        lines += [((L - 1.5, 1.5), (L - 1.5, D - 12)), ((L - 1.5, D - 12), (1.5, D - 12)), ((1.5, D - 12), (1.5, 1.5))]
    if reveal:
        p, q, r = (v or 0.0 for v in reveal)
        own = [((a - p, 0), (a - p, deep + q)), ((a - p, deep + q), (b + r, deep + q)), ((b + r, deep + q), (b + r, 0))]
        lines += [ln for ln, v in zip(own, reveal) if v]
    for _ in range(turned):
        pts, lines = [(-y, x) for x, y in pts], [tuple((-y, x) for x, y in ln) for ln in lines]
    round_ = {1: 0.25, 2: 0.5, 3: 0.5, 4: 0.25, **({0: 0.25, 5: 0.25, 6: 0.25, 7: 0.25} if island else {})}
    return shaped(folder, [dict(pts=pts, colors="g" + colors + "g" + end * 3, radius=round_, lines=lines)], name=name)


def crossed(folder, past=1.5, other=None, name="demo - kitchen crossed"):
    """A 96" x 25 1/2" run between a wall on its left and a green right end, 1 1/2" and 1" past the cabinet: its front runs `past` beyond the corner
    with the right end, and that end `other` beyond the front (None: as far), so that the two lines cross there and the outline has two
    free ends (Task 83)."""
    d, m = _doc()
    L, D, other = 96.0, 25.5, past if other is None else other
    m.add_line((0, 0), (L + past, 0), dxfattribs=G)
    m.add_line((L, -other), (L, D), dxfattribs=G)
    m.add_line((L, D), (0, D), dxfattribs=R)
    m.add_line((0, D), (0, 0), dxfattribs=R)
    m.add_line((0, 1.5), (L - 1, 1.5), dxfattribs=K)
    m.add_line((L - 1, 1.5), (L - 1, D), dxfattribs=K)
    return _save(d, folder, name)


def side_in(folder, attrs=B, box=False, second=False, name="demo - kitchen one side"):
    """Two runs, 60" x 25 1/2" each, the right one with its left end drawn in another color, `attrs` (Task 83), from the front to the wall (None: not
    drawn at all). box: a blue sink cabinet stands there instead, its side in the place of the missing edge. second: that line drawn twice."""
    d, m = _doc()
    for x in (0.0, 90.0):
        m.add_line((x, 0), (x + 60, 0), dxfattribs=G)
        m.add_line((x + 60, 0), (x + 60, 25.5), dxfattribs=R)
        m.add_line((x + 60, 25.5), (x, 25.5), dxfattribs=R)
        m.add_line((x, 1.5), (x + 60, 1.5), dxfattribs=K)
        if not x:
            m.add_line((x, 25.5), (x, 0), dxfattribs=R)
    for _ in range(1 + second if attrs else 0):
        m.add_line((90, 25.5), (90, 0), dxfattribs=attrs)
    if box:
        for p, q in (((90, 25.5), (120, 25.5)), ((120, 25.5), (120, 0)), ((120, 0), (90, 0))):
            m.add_line(p, q, dxfattribs=attrs)
    return _save(d, folder, name)


def strip_behind(folder, strip=1.25, name="demo - kitchen strip"):
    """Two tops, 30" x 25 1/2", with a range between them and a strip of stone behind it, `strip` deep, that shares its lines with both (Task 83):
    three lines meet at each top's corner at the wall, so no single line goes round either top."""
    d, m = _doc()
    for a, b, c in (((0, 0), (30, 0), G), ((30, 0), (30, 25.5), Y), ((60, 0), (60, 25.5), Y), ((60, 0), (90, 0), G), ((90, 0), (90, 25.5), R),
                    ((90, 25.5), (60, 25.5), R), ((60, 25.5), (30, 25.5), R), ((30, 25.5), (0, 25.5), R), ((0, 25.5), (0, 0), R),
                    ((30, 25.5 - strip), (60, 25.5 - strip), Y), ((0, 1.5), (30, 1.5), K), ((60, 1.5), (90, 1.5), K)):
        m.add_line(a, b, dxfattribs=c)
    return _save(d, folder, name)


def short_edge(folder, short=1.5, color=Y, beside=True, name="demo - kitchen short edge"):
    """A 30" x 25 1/2" top between a wall and a range, whose side at the range (`color`) is drawn only as far as the cabinet, `short` before the
    front (Task 83); beside: the top on the other side of the range, 30" away, so that its opening is measured."""
    d, m = _doc()
    for a, b, c in (((0, 0), (30, 0), G), ((30, short), (30, 25.5), color), ((30, 25.5), (0, 25.5), R), ((0, 25.5), (0, 0), R), ((0, 1.5), (30, 1.5), K)):
        m.add_line(a, b, dxfattribs=c)
    if beside:
        for a, b, c in (((60, 0), (90, 0), G), ((90, 0), (90, 25.5), R), ((90, 25.5), (60, 25.5), R), ((60, 25.5), (60, 0), Y), ((60, 1.5), (90, 1.5), K)):
            m.add_line(a, b, dxfattribs=c)
    return _save(d, folder, name)


def small_top(folder, bottom=1.5, left=0.75, wide=24.0, name="demo - kitchen small top"):
    """A top `wide` x 25 1/2" in a corner of the walls, its bottom and its left edge green, so either could be the front (Task 83): the cabinet line
    `bottom` in from the one and `left` in from the other."""
    from cnc_synthetic import rect
    return shaped(folder, [dict(pts=rect(0, 0, wide, 25.5), colors="grrg", radius={0: 0.25},
                                lines=[((left, bottom), (wide, bottom)), ((left, bottom), (left, 25.5))])], name=name)


def l_end(folder, leg=15.0, end=1.0, front=1.5, own="g", name="demo - kitchen l end"):
    """An L in a corner of the walls whose short leg comes only `leg` forward, so the edge beside its 25 1/2" end is shorter than the end itself, though
    the front behind the inside corner goes on for 74 1/2" (Task 84). The end `end` past the cabinet, the fronts `front`; own: the color of the
    leg's own front (yellow: a range stands there)."""
    D, L = 25.5, 100.0
    pts = [(0, 0), (D, 0), (D, leg), (L, leg), (L, leg + D), (0, leg + D)]
    lines = [((0, end), (D - front, end)), ((D - front, end), (D - front, leg + front)), ((D - front, leg + front), (L, leg + front))]
    return shaped(folder, [dict(pts=pts, colors="g" + own + "grrr", radius={1: 0.25} if own == "g" else {}, lines=lines)], name=name)


def peninsula_ends(folder, front=1.5, back=1.0, end=1.0, name="demo - kitchen peninsula ends"):
    """A 80" x 36" peninsula, the wall at its left end: the overhang of its front, of its far end and of its back (Task 84)."""
    from cnc_synthetic import rect
    x, y = 80 - end, 36 - back
    return shaped(folder, [dict(pts=rect(0, 0, 80, 36), colors="gggr", radius={1: 0.5, 2: 0.5},
                                lines=[((0, front), (x, front)), ((x, front), (x, y)), ((x, y), (0, y))])], name=name)


def panel_front(folder, step=3.0, wide=10.0, at=1.0, name="demo - kitchen panel"):
    """A run between two walls whose front steps out by `step` for its last `wide` inches, round a panel, with an overhang of `at` there and 1 1/2"
    before it (Task 84). A negative step: it steps in."""
    end = 60 + wide
    return shaped(folder, [dict(pts=[(0, 0), (60, 0), (60, -step), (end, -step), (end, 25.5), (0, 25.5)], colors="gggrrr",
                                lines=[((0, 1.5), (60 + at, 1.5)), ((60 + at, 1.5), (60 + at, at - step)), ((60 + at, at - step), (end, at - step))])],
                  name=name)


def forward_cabinet(folder, out=8.0, front=1.5, name="demo - kitchen forward"):
    """A run whose front stands `out` further forward for 36" in its middle, with an overhang of `front` there and 1 1/2" elsewhere (Task 84)."""
    pts = [(0, 0), (40, 0), (40, -out), (76, -out), (76, 0), (116, 0), (116, 25.5), (0, 25.5)]
    lines = [((0, 1.5), (38.5, 1.5)), ((41.5, front - out), (74.5, front - out)), ((77.5, 1.5), (116, 1.5)),
             ((41.5, front - out), (41.5, 1.5)), ((74.5, front - out), (74.5, 1.5))]
    return shaped(folder, [dict(pts=pts, colors="gggggrrr", lines=lines)], name=name)


def curved_top(folder, line="pieces", seat=9.0, wall=False, name="demo - kitchen curve"):
    """A 90" x 45" island whose long side at the bottom is an arc, 8" out in its middle, with `seat` of overhang all along it (Task 84): its cabinet
    line drawn in 5" straight pieces ("pieces"), as an arc ("arc"), or not at all (None). wall: the other three sides stand at walls."""
    d, m = _doc()
    big = (45.0 ** 2 + 8.0 ** 2) / 16.0
    c, half = (45.0, big - 8.0), math.degrees(math.asin(45.0 / big))
    m.add_arc(c, big, 270 - half, 270 + half, dxfattribs=G)
    for a, b in (((90, 0), (90, 45)), ((90, 45), (0, 45)), ((0, 45), (0, 0))):
        m.add_line(a, b, dxfattribs=R if wall else G)
    r, x = big - seat, 45.0 if wall else 43.5                    # the cabinet line: as far in everywhere, up to the walls or to the cabinet's sides
    span = math.degrees(math.asin(x / r))
    if line == "arc":
        m.add_arc(c, r, 270 - span, 270 + span, dxfattribs=K)
    elif line:
        at = [math.radians(270 - span + 2 * span * k / 18) for k in range(19)]
        for a, b in zip(at, at[1:]):
            m.add_line((c[0] + r * math.cos(a), c[1] + r * math.sin(a)), (c[0] + r * math.cos(b), c[1] + r * math.sin(b)), dxfattribs=K)
    if not wall:
        y = c[1] - math.sqrt(r * r - x * x)
        for a, b in (((88.5, y), (88.5, 43.5)), ((88.5, 43.5), (1.5, 43.5)), ((1.5, 43.5), (1.5, y))):
            m.add_line(a, b, dxfattribs=K)
    return _save(d, folder, name)


def cabinet_end(folder, length=14.0, end=26.0, by="line", name="demo - kitchen cabinet end"):
    """A 72" x 38" top from a wall on its left, its cabinet 12" in from the back, of which only the last `length` inches are drawn (Task 84). by "line":
    the cabinet's side stands at the right end, 1" in, and stops at `end` from the front; "wall": a wall stands there up to `end`, and the
    edge is polished from there on; None: neither."""
    pts, colors = [(0, 0), (72, 0), (72, 38), (0, 38)], "gggr"
    lines = [((0, 1.5), (71, 1.5)), ((71 - length, 26), (71, 26))]
    if by == "wall":
        pts, colors = [(0, 0), (72, 0), (72, end), (72, 38), (0, 38)], "grggr"
    elif by:
        lines.append(((71, 1.5), (71, end)))
    return shaped(folder, [dict(pts=pts, colors=colors, lines=lines)], name=name)


def turned_top(folder, line=True, name="demo - kitchen turned"):
    """A 60" x 25 1/2" run with its wall at the bottom of the sheet and its front at the top (Task 84). line: with its cabinet line."""
    from cnc_synthetic import rect
    return shaped(folder, [dict(pts=rect(0, 0, 60, 25.5), colors="rggr", radius={2: 0.25}, lines=[((0, 24), (59, 24)), ((59, 24), (59, 0))] if line else [])],
                  name=name)


def short_splash(folder, size=(13.125, 5.0), strip=5.0, line=False, turned=0.0, colors="rrgr", name="demo - kitchen short splash"):
    """A run, a 60" strip of splash `strip` tall, and a small piece beside it of `size`, red at the bottom and at its ends, green along its top
    (Task 84). line: a cabinet line in the small piece. turned: the strip turned by so many degrees. colors: the small piece's edges."""
    c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))

    def quad(x, y, w, h, t=True):
        pts = [(0, 0), (w, 0), (w, h), (0, h)]
        return [(x + a * c - b * s, y + a * s + b * c) if t else (x + a, y + b) for a, b in pts]
    w, h = size
    return shaped(folder, [
        dict(pts=[(0, 0), (60, 0), (60, 25.5), (0, 25.5)], colors="grrr", lines=[((0, 1.5), (60, 1.5))]),
        dict(pts=quad(0, 40, 60, strip), colors="rrgr"),
        dict(pts=quad(80, 0, w, h, False), colors=colors, lines=[((80, h - 1.5), (80 + w, h - 1.5))] if line else [])], name=name)


def line_over(folder, length=30.0, to_edge=False, name="demo - kitchen line across"):
    """A 96" x 40" top whose right end is drawn as two lines, and where they meet a green line starts and runs `length` into the stone, to nowhere or
    (to_edge) on to the left wall: the half wall under it, in the wrong color (Task 84). With its sink cut-out and cabinet line."""
    d, m = _doc()
    for a, b, c in (((0, 0), (96, 0), G), ((96, 0), (96, 30), G), ((96, 30), (96, 40), G), ((96, 40), (0, 40), G), ((0, 40), (0, 30), R), ((0, 30), (0, 0), R)):
        m.add_line(a, b, dxfattribs=c)
    m.add_line((96, 30), (0 if to_edge else 96 - length, 30), dxfattribs=G)
    m.add_line((0, 1.5), (95, 1.5), dxfattribs=K)
    m.add_line((95, 1.5), (95, 28.5), dxfattribs=K)
    m.add_line((0, 38.5), (95, 38.5), dxfattribs=K)
    m.add_line((95, 38.5), (95, 31.5), dxfattribs=K)
    _box(m, 30.0, 3.0, 63.0, 24.0, B)
    _rounded(m, 33.0, 5.0, 60.0, 21.0, 0.5, G)
    return _save(d, folder, name)


def loose_line(folder, length=2.0, second=0.0, name="demo - kitchen loose line"):
    """kitchen_run's 60" top, closed, and a green line `length` long that lies loose beside it (second: one more, that long; Task 84)."""
    path = kitchen_run(folder, name=name)
    d = ezdxf.readfile(path)
    for x, ln in ((70, length), (90, second)):
        if ln:
            d.modelspace().add_line((x, 10), (x + ln, 10), dxfattribs=G)
    d.saveas(path)
    return path


def blue_rim(folder, inner=True, shift=0.0, name="demo - kitchen blue rim"):
    """A 72" run with a blue sink cabinet, 33" wide, the cut-out of its sink, and the sink's own edge 1" outside that, drawn blue as well (Task 84).
    inner=False: without that edge."""
    x = 24 + shift
    return shaped(folder, [dict(pts=[(0, 0), (72, 0), (72, 25.5), (0, 25.5)], colors="grrr", lines=[((0, 1.5), (72, 1.5))], boxes=[(19.5, 2.25, 33, 21.75)],
                                sinks=[(x, 5, 24, 16, 0.5)], blue=[[(x - 1, 4), (x + 25, 4), (x + 25, 22), (x - 1, 22)]] if inner else [])], name=name)


def corner_box(folder, cut_off=10.0, off=1.0, name="demo - kitchen corner cabinet"):
    """A 72" run with a blue 36" sink cabinet whose front corner is cut off at 45 degrees, `cut_off` along each side (0: a plain box), and a sink cut-out
    `off` right of the middle of its full width (Task 84)."""
    box = [(18, 2.25), (54 - cut_off, 2.25), (54, 2.25 + cut_off), (54, 24), (18, 24)] if cut_off else [(18, 2.25), (54, 2.25), (54, 24), (18, 24)]
    return shaped(folder, [dict(pts=[(0, 0), (72, 0), (72, 25.5), (0, 25.5)], colors="grrr", lines=[((0, 1.5), (72, 1.5))], blue=[box],
                                sinks=[(36 + off - 10, 6, 20, 14, 0.5)])], name=name)


def bench(folder, high=4.0, longer=0.0, name="demo - bench"):
    """A bench's top with a mitered apron at its front and at its left end; its back at the wall (Task 80)."""
    from cnc_synthetic import rect
    e = 8.0
    return shaped(folder, [dict(pts=rect(0, 0, 55, 14), colors="mgrm"), dict(pts=rect(0, -e - high, 55 + longer, high), colors="ggmm"),
                           dict(pts=rect(-e - high, 0, high, 14), colors="mmrg")], name=name)


def range_piece(folder, wall="left", front=1.5, turned=0, wide=12.0, name="demo - range"):
    """A small top between a wall and a range, 26" deep: green along its front, `wide` long, yellow where it stands against the range, red at the
    back and at the wall on its other side (wall: "left" or "right", as seen from the front); its cabinet line `front` in from the green edge
    (Task 82). turned: by so many quarter turns, as such a piece lies on a real sheet."""
    from cnc_synthetic import rect
    pts, line = rect(0, 0, wide, 26.0), ((0, front), (wide, front))
    for _ in range(turned):
        pts, line = [(-y, x) for x, y in pts], tuple((-y, x) for x, y in line)
    return shaped(folder, [dict(pts=pts, colors="gyrr" if wall == "left" else "grry", lines=[line])], name=name)


def sink_center(folder, off=0.0, cut=None, line=True, box=(15.0, 30.0), front=1.5, turned=False, cabinet=(1.0, 59.0), name="demo - vanity center"):
    """A 60" x 22" vanity against the wall, its sink cabinet a blue box `box` (from, wide), and the center of its sink `off` to the right of that
    box's middle, as seen from the front (Task 80): the templater's black line through the box (`line`; a number: that far from the middle
    itself), a cut-out `cut` wide, both, or neither. cabinet: from where to where the cabinet line runs along the front. turned: the front at
    the top of the sheet."""
    middle = box[0] + box[1] / 2
    x, at = middle + off, middle + (off if isinstance(line, bool) else line)
    lines = [((cabinet[0], front), (cabinet[1], front))] + [((at, front), (at, 19.5))] * (line is not False)
    top = dict(pts=[(0, 0), (60, 0), (60, 22), (0, 22)], colors="grrr", boxes=[(box[0], 2.5, box[1], 18.0)], lines=lines,
               sinks=[(x - cut / 2, 5.0, cut, 12.5, 0.5)] if cut else [])
    if turned:                                               # by half a turn: the front at the top, the right of the box on the sheet's left
        top.update(pts=[(60 - a, 22 - b) for a, b in top["pts"]], lines=[tuple((60 - a, 22 - b) for a, b in ln) for ln in lines],
                   boxes=[(60 - a - w, 22 - b - h, w, h) for a, b, w, h in top["boxes"]],
                   sinks=[(60 - a - w, 22 - b - h, w, h, r) for a, b, w, h, r in top["sinks"]])
    return shaped(folder, [top], name=name)


def apron_missing(folder, name="demo - kitchen one side missing"):
    """A mitered island whose back apron is not drawn, and whose front one goes further down in front of a sink."""
    return mitered_island(folder, deep=(30.0, 60.0, 11.0), leave_out=("back",), name=name)


def line_off_center(folder, name="demo - vanity line off center"):
    """A sink's center line 1 1/4" left of the middle of its cabinet."""
    return sink_center(folder, off=-1.25, name=name)


def cut_off_center(folder, name="demo - vanity cut-out off center"):
    """A drawn cut-out 1" right of the middle of its cabinet."""
    return sink_center(folder, off=1.0, cut=17.0, line=False, name=name)


def two_sinks_off_center(folder, name="demo - vanity two sinks"):
    """A 92" x 22 1/2" vanity between two walls, the walls drawn 1/16" outside it, with its three splashes: at each end a 32" sink cabinet, and its
    17" x 12 1/2" sink 5/8" and 3/4" off the middle of it, both towards the middle of the vanity. Each sink is full of marks."""
    boxes, off, g = [(1.0, 2.0, 32.0, 19.5), (59.0, 2.0, 32.0, 19.5)], (0.625, -0.75), 1 / 16
    walls = [((92 + g, 0), (92 + g, 22.5 + g)), ((92 + g, 22.5 + g), (-g, 22.5 + g)), ((-g, 22.5 + g), (-g, 0))]
    top = dict(pts=[(0, 0), (92, 0), (92, 22.5), (0, 22.5)], colors="grrr", boxes=boxes, lines=[((2, 1.5), (90, 1.5)), *walls],
               sinks=[(x + w / 2 + o - 8.5, 4.0, 17.0, 12.5, 1.75) for (x, _, w, _), o in zip(boxes, off)])
    splashes = [dict(pts=[(x, y), (x + w, y), (x + w, y + h), (x, y + h)], colors=c)
                for x, y, w, h, c in ((0, 30.5, 92, 4, "rrgr"), (-12, 0, 4, 22.5, "grrg"), (100, 0, 4, 22.5, "ggrr"))]
    return shaped(folder, [top, *splashes], name=name)


def island_in_three(folder):
    """One email's three drawings: an island, and each of its two waterfalls in a drawing of its own (Task 80)."""
    legs = [waterfalls(folder, legs=(side,), top=False, name=f"demo - wf {side}") for side in ("left", "right")]
    return [waterfalls(folder, legs=(), name="demo - kitchen"), *legs]


def round_wall(folder, thick=5.0625, off=0.0, short=0.0, left=False, face=False, colors="grrrgggg", name="demo - kitchen round a wall"):
    """An L-shaped top that goes round the end of a wall (Task 86): its lower edge, green and 24" long, is flush with the wall's far face; then a red step
    `thick` into the stone, the wall's end; then the wall's near face, red, goes on for 76". The black line inside the green edge carries that face on,
    `off` further into the stone, up to `short` before the wall's end. left: the wall is on the left. face: its far face is drawn as well."""
    top, at = thick + 25.5, thick + off
    pts, rad = [(0, 0), (24, 0), (24, thick), (100, thick), (100, top), (26, top), (26, 70), (0, 70)], {0: 0.25, 5: 0.5, 6: 0.25, 7: 0.25}
    lines = [((1.5, at), (24 - short, at)), ((24.5, top - 1.5), (100, top - 1.5)), ((24.5, top - 1.5), (24.5, 69)), ((24.5, 69), (1.5, 69)), ((1.5, 69), (1.5, at))]
    lines += [((24, 0), (100, 0))] if face else []
    if left:
        pts, colors = [(100 - x, y) for x, y in pts][::-1], colors[:-1][::-1] + colors[-1]
        lines, rad = [((100 - a, b), (100 - c, d)) for (a, b), (c, d) in lines], {len(pts) - 1 - i: r for i, r in rad.items()}
    return shaped(folder, [dict(pts=pts, colors=colors, radius=rad, lines=lines)], name=name)
