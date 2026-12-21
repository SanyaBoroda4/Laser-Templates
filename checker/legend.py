"""Other templaters' drawings in the shop's own legend (Task 71).

The template checker reads one legend: piece outlines on the layer `External`, each line's colour saying what its edge
is (red: raw, against a wall; green: polished; magenta: mitered; black: cabinets and walls). A drawing measured with
another template program says the same with the names of its layers instead:

    RED_UNFINISHED                                              a raw edge                  -> red
    GREEN_EASED, ORANGE_FLAT_POLISHED, YELLOW_DESIGNERS_EDGE,
    OLIVE_ADDITIONAL...                                         a finished edge             -> green
    ORCHID_MITER                                                a mitered edge              -> magenta
    GRAY_SEAM                                                   a seam                      -> red, across the piece
    CABINETS                                                    the cabinets                -> black
    BLUE_WALLS, BLACK_PANEL, any other                          walls, dimensions, notes    -> left out

`translate` writes such a drawing again in the shop's legend, lines and arcs only, so that the checker can read its
pieces, cut-outs and seams. It is for the facts the CNC check needs (sizes, edges, cut-outs, cabinets) and for nothing
else: no report is written about another templater's drawing. The walls and the dimensions are left out because that
program draws both with the same lines.
"""
from __future__ import annotations

import sys

import ezdxf

OUTLINE_LAYER = "External"          # the layer the template checker reads (template_check.OUTLINE_LAYER)
RED, GREEN, MAGENTA, BLACK = 1, 3, 6, 7
LAYERS = {"RED_UNFINISHED": RED, "GREEN_EASED": GREEN, "ORANGE_FLAT_POLISHED": GREEN, "YELLOW_DESIGNERS_EDGE": GREEN,
          "ORCHID_MITER": MAGENTA, "GRAY_SEAM": RED, "CABINETS": BLACK}
STARTS = (("OLIVE_ADDITIONAL", GREEN),)          # a layer known by how its name begins
EDGES = ("RED_UNFINISHED", "GREEN_EASED", "ORANGE_FLAT_POLISHED", "YELLOW_DESIGNERS_EDGE", "ORCHID_MITER")


def colour_of(layer: str) -> int | None:
    name = str(layer or "").strip().upper()
    if name in LAYERS:
        return LAYERS[name]
    return next((c for start, c in STARTS if name.startswith(start)), None)


def is_other(doc) -> bool:
    """The drawing has no outline in the shop's legend, and has edges in the other one."""
    used = {str(e.dxf.layer).strip().upper() for e in doc.modelspace() if e.dxftype() in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE")}
    return OUTLINE_LAYER.upper() not in used and bool(used & set(EDGES))


def translate(path, out) -> bool:
    """Writes the drawing at `path` in the shop's legend to `out`. False (and nothing written) when it is not one of the
    other legend."""
    doc = ezdxf.readfile(path)
    if not is_other(doc):
        return False
    new = ezdxf.new("R2010")
    new.layers.add(OUTLINE_LAYER)
    msp = new.modelspace()

    def put(e):
        kind = e.dxftype()
        c = colour_of(e.dxf.layer)
        if c is None:
            return
        at = dict(layer=OUTLINE_LAYER, color=c)
        if kind == "LINE":
            msp.add_line((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y), dxfattribs=at)
        elif kind == "ARC":
            msp.add_arc((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle, dxfattribs=at)
        elif kind == "CIRCLE":
            msp.add_circle((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, dxfattribs=at)
        elif kind in ("LWPOLYLINE", "POLYLINE"):
            for part in e.virtual_entities():
                part.dxf.layer = e.dxf.layer
                put(part)
    for e in doc.modelspace():
        put(e)
    new.saveas(out)
    return True


def main(argv) -> int:
    """legend.py <in.dxf> <out.dxf>: 0 when the drawing was written in the shop's legend, 3 when it is not one of the
    other legend, 1 when it cannot be read."""
    if len(argv) != 2:
        print(main.__doc__, file=sys.stderr)
        return 2
    try:
        return 0 if translate(argv[0], argv[1]) else 3
    except (OSError, ValueError, TypeError, AttributeError, ezdxf.DXFError) as exc:
        print(f"not read: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
