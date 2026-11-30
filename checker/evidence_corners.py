#!/usr/bin/env python3
"""Evidence picture for rule R6 (corners): the whole top with every corner numbered + one zoom per corner.
Usage: evidence_corners.py <dxf> <out.png> [piece label or ""] [title]      (default: the biggest top)"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle, Polygon as MplPolygon, Rectangle
from shapely.geometry import box as sbox

import template_check as tc

dxf_path, out_png = sys.argv[1], sys.argv[2]
res = tc.run(dxf_path)
data, job = res["data"], res["job"]
tops = [p for p in res["pieces"] if p.kind == "top"]
p = next((x for x in tops if len(sys.argv) > 3 and x.label == sys.argv[3]), max(tops, key=lambda x: x.poly.area))
corners = [c for c in res["corners"] if c["piece"] is p and c["where"] == "outline"]
if tc.chain_ccw(p.segs):
    corners = corners[::-1]
_first = min(range(len(corners)), key=lambda i: tc.dist(corners[i]["at"], (p.bbox[0], p.bbox[3])))
corners = corners[_first:] + corners[:_first]
cut = [c for c in res["corners"] if c["piece"] is p and c["where"] == "cut-out"]

COL = {"green": "#12a012", "red": "#e02020", "blue": "#1a1ae6", "black": "#111111", "yellow": "#e0b000"}
OK, GREY, BAD, STONE = "#0d7a0d", "#6b6b6b", "#d00000", "#efe9dc"
FIN = {"green": "polished", "yellow": "flat-polished", "red": "unfinished"}


def tone(c):
    return OK if c["verdict"] == "radius" else (BAD if c["verdict"] == "flag" else GREY)


def draw(ax, lw_green=2.4, lw_red=1.3, lw_other=1.0):
    for s in data["segs"]:
        if s.layer in tc.ANNOTATION_LAYERS:
            continue
        col = COL.get(s.color, "#888888")
        lw = lw_green if s.color in ("green", "yellow") else (lw_red if s.color == "red" else lw_other)
        z = 3 if s.color in ("green", "yellow", "red") else 2
        if s.kind == "LINE":
            ax.plot([s.p0[0], s.p1[0]], [s.p0[1], s.p1[1]], color=col, lw=lw, solid_capstyle="round", zorder=z)
        elif s.kind == "ARC":
            ax.add_patch(Arc(s.center, 2 * s.r, 2 * s.r, theta1=s.a0, theta2=s.a1, color=col, lw=lw, zorder=z))
        else:
            ax.add_patch(Circle(s.center, s.r, fill=False, color=col, lw=lw, zorder=z))


def frame(ax):
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spn in ax.spines.values():
        spn.set_color("#999")


def outward(c):
    """Direction pointing off the stone at a corner (bisector of the two edges' outward normals)."""
    a, b = c["side_a"], c["side_b"]
    if a is None or b is None:
        ctr = p.poly.centroid.coords[0]
        return tc.unit(tc.sub(c["at"], ctr))
    v = tc.unit((a.normal[0] + b.normal[0], a.normal[1] + b.normal[1]))
    return v if v != (0.0, 0.0) else a.normal


def headline(c):
    if c["verdict"] == "radius":
        return f"{c['stone']} corner  ·  {tc.inch(c['r'], 32)} radius"
    if c["verdict"] == "flag":
        return f"SQUARE {c['stone']} corner  ·  WARNING"
    if c["verdict"] == "wall":
        return "between walls  ·  no radius needed"
    return "edge meets a wall  ·  not flagged"


def subline(c):
    a, b = c["side_a"], c["side_b"]
    if a is None or b is None:
        return ""
    return f"{FIN[a.color]} {tc.inch(a.length)}  meets  {FIN[b.color]} {tc.inch(b.length)}"


n_rad = sum(1 for c in corners if c["verdict"] == "radius")
n_wall = sum(1 for c in corners if c["verdict"] in ("wall", "meets wall"))
n_flag = sum(1 for c in corners + cut if c["verdict"] == "flag")
n = len(corners)
cols = 2 if n <= 4 else (3 if n <= 6 else 4)
rows_ = math.ceil(n / cols)

fig = plt.figure(figsize=(14.2, 8.9), dpi=140)
summary = f"{n_rad} with a radius, {n_wall} at a wall without one, " + ("none flagged" if not n_flag else f"{n_flag} FLAGGED")
title = sys.argv[4] if len(sys.argv) > 4 else f"{job['name'].replace(' - ', ' – ')}  ·  corner check: {summary}"
fig.suptitle(title, fontsize=15, fontweight="bold", x=0.02, ha="left", y=0.968, color=BAD if len(sys.argv) > 4 else "#000")
gs = fig.add_gridspec(rows_, cols + 1, width_ratios=[0.86] + [1.0] * cols, hspace=0.36, wspace=0.06, left=0.02, right=0.985, top=0.845, bottom=0.125)

# ------------------------------------------------------------------ whole top
ax = fig.add_subplot(gs[:, 0])
ax.add_patch(MplPolygon(list(p.poly.exterior.coords), closed=True, fc=STONE, ec="none", zorder=1))
draw(ax, 3.0, 1.5, 0.7)
minx, miny, maxx, maxy = p.bbox
span = max(maxx - minx, maxy - miny)
for sd in p.sides:
    if sd.chord < tc.RETURN_MAX:
        continue
    m, nrm = sd.middle, sd.normal
    vertical = abs(sd.direction[1]) > abs(sd.direction[0])
    # a short polished side sits between two corner numbers: label it inside the stone, clear of them
    off = -span * 0.036 if (sd.chord < 0.25 * span and sd.color != "red") else span * 0.034
    ax.text(m[0] + nrm[0] * off, m[1] + nrm[1] * off, tc.inch(sd.length), color=COL["green"] if sd.color != "red" else "#b00000",
            fontsize=9.5, fontweight="bold", rotation=90 if vertical else 0, ha="center", va="center", zorder=7)
for k, c in enumerate(corners, 1):
    o = outward(c)
    ax.text(c["at"][0] + o[0] * span * 0.05, c["at"][1] + o[1] * span * 0.05, str(k), color="white", fontsize=11, fontweight="bold", ha="center", va="center",
            bbox=dict(boxstyle="circle,pad=0.28", fc=tone(c), ec="none"), zorder=8)
ax.set_title("Whole top, every corner numbered", fontsize=12.5, fontweight="bold", loc="left", pad=22, color="#222")
ax.text(0.0, 1.012, "green = polished  ·  red = unfinished", transform=ax.transAxes, fontsize=9.2, color="#444", ha="left", va="bottom")
pad = span * 0.105
ax.set_xlim(minx - pad, maxx + pad)
ax.set_ylim(miny - pad, maxy + pad)
frame(ax)

# ------------------------------------------------------------------ one zoom per corner
for k, c in enumerate(corners, 1):
    a = fig.add_subplot(gs[(k - 1) // cols, 1 + (k - 1) % cols])
    half = 2.0 if c["verdict"] != "radius" else max(1.0, 4.0 * c["r"])
    o = outward(c)
    cx, cy = c["at"][0] - o[0] * half * 0.18, c["at"][1] - o[1] * half * 0.18       # keep a little more stone than air in view
    win = sbox(cx - half, cy - half, cx + half, cy + half)
    part = p.poly.intersection(win)
    for g in getattr(part, "geoms", [part]):
        if g.geom_type == "Polygon" and not g.is_empty:
            a.add_patch(MplPolygon(list(g.exterior.coords), closed=True, fc=STONE, ec="none", zorder=1))
    draw(a, 4.0, 3.0, 1.2)
    col = tone(c)
    if c["arc"] is not None:
        s = c["arc"]
        mid = s.mid
        a.plot([s.center[0], mid[0]], [s.center[1], mid[1]], color=col, lw=1.3, zorder=6)
        a.plot(*s.center, marker="+", color=col, ms=9, mew=1.5, zorder=6)
        away = tc.unit(tc.sub(s.center, mid))
        a.text(s.center[0] + away[0] * half * 0.2, s.center[1] + away[1] * half * 0.2, f"R {tc.inch(s.r, 32)}", color=col, fontsize=12.5, fontweight="bold",
               ha="center", va="center", zorder=7)
    else:
        q = half * 0.16                                                              # square mark tucked into the corner, on the stone
        da, db = c["before"].tangent(True), c["after"].tangent(False)
        x0, y0 = c["at"]
        pts = [(x0 - da[0] * q, y0 - da[1] * q), (x0 - da[0] * q + db[0] * q, y0 - da[1] * q + db[1] * q), (x0 + db[0] * q, y0 + db[1] * q)]
        a.plot([pt[0] for pt in pts], [pt[1] for pt in pts], color=col, lw=1.4, zorder=6)
        a.text(x0 - o[0] * half * 0.42, y0 - o[1] * half * 0.42, f"{c['angle']:.1f}°", color=col, fontsize=11.5, fontweight="bold", ha="center", va="center", zorder=7)
        if c["verdict"] == "flag":
            a.add_patch(Circle(c["at"], half * 0.3, fill=False, ec=BAD, lw=2.0, zorder=7))
    bar = 1.0 if half >= 1.5 else 0.5                                                # scale bar, under the panel
    frac = bar / (2 * half)
    a.plot([1 - frac, 1], [-0.045, -0.045], transform=a.transAxes, color="#333", lw=2.0, solid_capstyle="butt", clip_on=False)
    a.text(1 - frac - 0.02, -0.045, f"scale: {tc.inch(bar)}", transform=a.transAxes, color="#333", fontsize=8.5, ha="right", va="center")
    a.text(0.0, 1.135, str(k), transform=a.transAxes, color="white", fontsize=10.5, fontweight="bold", ha="left", va="center",
           bbox=dict(boxstyle="circle,pad=0.25", fc=col, ec="none"))
    a.text(0.105, 1.135, headline(c), transform=a.transAxes, color=col, fontsize=11.2, fontweight="bold", ha="left", va="center")
    a.text(0.0, 1.035, subline(c), transform=a.transAxes, color="#444", fontsize=9.0, ha="left", va="center")
    a.set_xlim(cx - half, cx + half)
    a.set_ylim(cy - half, cy + half)
    frame(a)

# ------------------------------------------------------------------ legend + rule
y = 0.058
fig.text(0.02, y, "●", color=OK, fontsize=15, va="center")
fig.text(0.036, y, "corner has a radius", fontsize=10.5, va="center", color="#222")
fig.text(0.175, y, "●", color=GREY, fontsize=15, va="center")
fig.text(0.191, y, "no radius at a wall: none needed between two walls; a polished edge running into a wall is not flagged", fontsize=10.5, va="center", color="#222")
fig.text(0.775, y, "●", color=BAD, fontsize=15, va="center")
fig.text(0.791, y, "no radius where one is needed: warning", fontsize=10.5, va="center", color="#222")
extra = ""
if cut:
    radii = sorted({round(c["r"], 3) for c in cut if c["verdict"] == "radius"})
    extra = (f"   Sink cut-out on this top: {sum(1 for c in cut if c['verdict'] == 'radius')} corners with a radius ("
             + ", ".join(tc.inch(r, 32) for r in radii) + ")" + (f", {sum(1 for c in cut if c['verdict'] == 'flag')} square" if any(c["verdict"] == "flag" for c in cut) else "") + ".")
fig.text(0.02, 0.022, "Rule: a corner cannot be square, outside or inside. Warning for a square corner between two polished edges, and for any square inside corner. Splash strips are not checked." + extra,
         fontsize=10.5, va="center", color="#222")
fig.savefig(out_png, facecolor="white")
print("saved", out_png, "| corners:", [(k, c["verdict"], round(c["r"], 3)) for k, c in enumerate(corners, 1)])
