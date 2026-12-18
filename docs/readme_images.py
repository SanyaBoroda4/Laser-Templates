"""The pictures of the README (docs/img/), drawn by code.

    python docs/readme_images.py hero                                   docs/img/hero.png (1280 x 640, the social preview)
    python docs/readme_images.py architecture                           docs/img/architecture-dark.svg and -light.svg
    python docs/readme_images.py cuts <program.mpf> <layout.dxf> <out.gif> [--title TEXT]
    python docs/readme_images.py chat <message.txt> <out.png> [--file "NAME|CAPTION" ...]

`cuts` steps through a program's cuts in machine order with the CNC check's own reading of the program (cnc/), and
`chat` draws a message of the CNC inbox (Telegram HTML: <b> and <i>) as the shop's chat shows it. Real programs and
messages are not in this repo: they are given on the command line, with every name taken out first.

The numbers on the hero are the job record's and the test count on the day it was drawn (HERO_NUMBERS).
"""
from __future__ import annotations

import argparse
import html
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "img"

# the hero's three numbers, as on 2026-12-15: templates in the job record, programs the CNC check has checked (the
# 25 live ones of the shop's jobs and every complete program in the offline study), and the time from a program saved
# in the watched folder to the chat message, measured when the courier's install was rehearsed
HERO_NUMBERS = [("115", "templates measured"), ("93", "CNC programs checked"), ("17 s", "from a saved program\nto the chat")]
HERO_LINE = "Three AI agents that check every countertop job\nbefore the stone is cut"


# ---------------------------------------------------------------------------------------------------------------------
# the hero
# ---------------------------------------------------------------------------------------------------------------------
def hero(out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import FancyBboxPatch, Polygon

    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig = plt.figure(figsize=(12.8, 6.4), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1280)
    ax.set_ylim(0, 640)
    ax.axis("off")
    yy, xx = np.mgrid[0:1:200j, 0:1:400j]
    ax.imshow(0.65 * xx + 0.35 * (1 - yy), extent=(0, 1280, 0, 640), origin="lower", aspect="auto", zorder=0,
              cmap=LinearSegmentedColormap.from_list("bg", ["#0a0e16", "#0f1830", "#141f3d"]))
    for x in range(0, 1281, 32):
        ax.plot([x, x], [0, 640], color="white", alpha=0.025, lw=1, zorder=1)
    for y in range(0, 641, 32):
        ax.plot([0, 1280], [y, y], color="white", alpha=0.025, lw=1, zorder=1)

    # on the right: a program on its slab, as the CNC check reads it (a made-up L-shaped top with a sink)
    s, ox, oy = 4.3, 735, 118
    def p(x, y):
        return ox + s * x, oy + s * y
    slab = [p(-2, -3), p(114, -3), p(114, 82), p(-2, 82)]
    ax.add_patch(Polygon(slab, closed=True, fc="#c9b896", ec="#e6d7b5", alpha=0.10, lw=1.2, zorder=2))
    top = [(0, 0), (110, 0), (110, 66), (80, 66), (80, 25), (0, 25)]
    ax.add_patch(Polygon([p(*q) for q in top], closed=True, fc="#5b8def", ec="none", alpha=0.10, zorder=3))
    ax.plot(*zip(*[p(*q) for q in top + top[:1]]), color="#e6edf3", lw=1.0, alpha=0.55, zorder=4)
    sink = []
    for cx, cy, a0 in ((56, 18.5, 0), (34, 18.5, 90), (34, 7.5, 180), (56, 7.5, 270)):
        sink += [p(cx + 2.5 * math.cos(math.radians(a0 + t)), cy + 2.5 * math.sin(math.radians(a0 + t))) for t in range(0, 91, 10)]
    ax.add_patch(Polygon(sink, closed=True, fc="#0a0e16", ec="#ff6b6b", lw=2.0, alpha=0.95, zorder=5))
    blade, slot = "#4fc3f7", "#4fc3f7"
    for (x0, y0), (x1, y1), n, at in (((0, 0), (110, 0), "1", (55, -1.2)), ((110, 0), (110, 66), "2", (111.2, 33)),
                                      ((80, 66), (110, 66), "3", (95, 67.2)), ((0, 0), (0, 25), "4", (-1.2, 12.5)),
                                      ((0, 25), (74, 25), "5", (37, 26.2)), ((80, 31), (80, 66), "6", (78.8, 48))):
        dx, dy = (x1 - x0, y1 - y0)
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        e = 6.0
        ax.plot(*zip(p(x0 - ux * e, y0 - uy * e), p(x1 + ux * e, y1 + uy * e)), color=slot, lw=5, alpha=0.18, zorder=5,
                solid_capstyle="butt")
        ax.plot(*zip(p(x0, y0), p(x1, y1)), color=blade, lw=2.2, alpha=0.95, zorder=6, solid_capstyle="butt")
        bx, by = p(*at)
        ax.text(bx, by, n, color="#0a0e16", fontsize=8.5, weight="bold", ha="center", va="center", zorder=8,
                bbox=dict(boxstyle="round,pad=0.25", fc=blade, ec="none"))
    jet = [p(74, 25), p(77.5, 25.5), p(79.5, 27.5), p(80, 31)]
    ax.plot(*zip(*jet), color="#ff6b6b", lw=2.2, zorder=6)
    for q in (p(74, 25), p(45, 7.5 - 2.5)):
        ax.plot(*q, "o", ms=5, color="#ff6b6b", mec="white", mew=0.8, zorder=7)
    fx, fy = p(110, 52)                                 # a finding, marked as the CNC check marks it
    ax.annotate("", xy=(fx + 3, fy), xytext=(fx + 46, fy + 24), zorder=9,
                arrowprops=dict(arrowstyle="-|>", color="#ff5252", lw=1.6, mutation_scale=12))
    ax.text(fx + 58, fy + 30, "F1", color="white", fontsize=11, weight="bold", ha="center", va="center", zorder=9,
            bbox=dict(boxstyle="circle,pad=0.35", fc="#e53935", ec="none"))
    ax.text(p(55, 72)[0], p(55, 72)[1] + 8, "every cut in machine order · checked before it is cut", color="#8b949e",
            fontsize=11, ha="center", va="bottom", zorder=8, style="italic")

    # on the left: the name, the line, the numbers
    ax.text(64, 520, "Laser-Templates", color="white", fontsize=46, weight="bold", va="baseline", zorder=10)
    ax.text(66, 488, HERO_LINE, color="#c9d1d9", fontsize=19, va="top", linespacing=1.35, zorder=10)
    accents = ["#58a6ff", "#f0883e", "#bc8cff"]
    for i, (num, label) in enumerate(HERO_NUMBERS):
        x0, y0, w, h = 64 + i * 214, 150, 202, 150
        ax.add_patch(FancyBboxPatch((x0, y0), w, h, boxstyle="round,pad=0,rounding_size=14", fc="#ffffff", alpha=0.045,
                                    ec="#ffffff", lw=1.0, zorder=9))
        ax.add_patch(FancyBboxPatch((x0, y0 + h - 5), w, 5, boxstyle="round,pad=0,rounding_size=2", fc=accents[i],
                                    ec="none", zorder=10))
        ax.text(x0 + 20, y0 + h - 30, num, color="white", fontsize=36, weight="bold", va="top", zorder=10)
        ax.text(x0 + 21, y0 + 22, label, color="#9da7b3", fontsize=12, va="bottom", linespacing=1.3, zorder=10)
    ax.text(64, 70, "Python  ·  Claude  ·  Azure  ·  n8n  ·  PowerShell        live in a stone shop since December 2026",
            color="#8b949e", fontsize=12.5, zorder=10)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=100)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------------
# the architecture, one SVG per theme
# ---------------------------------------------------------------------------------------------------------------------
THEMES = {
    "dark": dict(bg="#0d1117", panel="#161b22", line="#30363d", text="#e6edf3", muted="#8b949e", arrow="#6e7681",
                 blue="#58a6ff", orange="#f0883e", green="#3fb950", purple="#bc8cff", claude="#e8936f", code="#8b949e",
                 chip="#21262d", soft=0.10),
    "light": dict(bg="#ffffff", panel="#f6f8fa", line="#d0d7de", text="#1f2328", muted="#59636e", arrow="#8c959f",
                  blue="#0969da", orange="#bc4c00", green="#1a7f37", purple="#8250df", claude="#c15f3c", code="#59636e",
                  chip="#ffffff", soft=0.07),
}
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def _svg_text(x, y, text, size, fill, weight="normal", anchor="start", italic=False):
    style = " font-style=\"italic\"" if italic else ""
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}"{style}>{html.escape(text)}</text>')


def architecture_svg(theme: str) -> str:
    t = THEMES[theme]
    W, H = 1280, 720
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           "<defs>",
           f'<marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           f'<path d="M0,0 L10,5 L0,10 z" fill="{t["arrow"]}"/></marker>',
           "</defs>",
           f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="16" fill="{t["bg"]}" stroke="{t["line"]}"/>']

    def box(x, y, w, h, title, lines=(), accent=None, dashed=False, title_size=15, tag=None):
        stroke = accent or t["line"]
        dash = ' stroke-dasharray="6 5"' if dashed else ""
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{t["panel"]}" stroke="{stroke}" '
                   f'stroke-width="{1.6 if accent else 1}"{dash}/>')
        if accent:
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{accent}" fill-opacity="{t["soft"]}"/>')
        out.append(_svg_text(x + 16, y + 28, title, title_size, accent or t["text"], "bold"))
        if tag:
            out.append(_svg_text(x + w - 14, y + 27, tag, 11.5, t["muted"], anchor="end"))
        for i, line in enumerate(lines):
            out.append(_svg_text(x + 16, y + 52 + i * 19, line, 12.5, t["muted"]))

    def chip(x, y, w, label, who):
        col = t["claude"] if who == "Claude" else t["code"]
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="40" rx="8" fill="{t["chip"]}" stroke="{col}" stroke-width="1.3"/>')
        out.append(_svg_text(x + w / 2, y + 17, label, 12.5, t["text"], "bold", "middle"))
        out.append(_svg_text(x + w / 2, y + 32, who, 11, col, "normal", "middle"))

    def arrow(points, label=None, at=None, dashed=False, anchor="middle"):
        d = "M" + " L".join(f"{x},{y}" for x, y in points)
        dash = ' stroke-dasharray="5 5"' if dashed else ""
        out.append(f'<path d="{d}" fill="none" stroke="{t["arrow"]}" stroke-width="1.6"{dash} marker-end="url(#a)"/>')
        if label:
            lx, ly = at or ((points[0][0] + points[-1][0]) / 2, (points[0][1] + points[-1][1]) / 2 - 7)
            out.append(_svg_text(lx, ly, label, 11.5, t["muted"], anchor=anchor, italic=True))

    # the sources
    box(24, 64, 180, 92, "Gmail", ["the templater's email:", "DXF, PDF, photos, note"])
    box(24, 446, 180, 92, "Saw's PC", ["AlphaCAM saves each", "program and its layout"])
    box(228, 64, 180, 92, "n8n", ["email in,", "the answer out"])
    box(228, 446, 180, 92, "Courier", ["PowerShell, read-only,", "HTTPS out, heartbeat"])
    arrow([(204, 110), (226, 110)])
    arrow([(204, 492), (226, 492)])

    # the template agent
    box(440, 40, 470, 168, "Template agent", ["17 rules: overhangs, walls, sinks, corners, splashes …"], t["blue"], tag="per email")
    xs = [456, 566, 676, 786]
    for x, (label, who) in zip(xs, [("measure", "code"), ("job reader", "Claude"), ("reviewer", "Claude"), ("gate", "code")]):
        chip(x, 112, 104, label, who)
    for a, b in zip(xs, xs[1:]):
        arrow([(a + 104, 132), (b - 2, 132)])
    out.append(_svg_text(456, 186, "checklist and marked-up pictures by email · questions for the templater", 12, t["muted"]))
    arrow([(408, 110), (438, 110)])

    # the CNC agent
    box(440, 420, 470, 140, "CNC agent", ["31 checks, measured by code, no AI"], t["orange"], tag="CNC inbox · per program")
    for x, label in zip([456, 566, 676, 786], ["program", "layout", "templates", "cut order"]):
        chip(x, 490, 104, label, "code")
    arrow([(408, 492), (438, 492)])

    # the job record
    box(440, 262, 470, 104, "Job record", ["Azure Blob Storage · files kept under their SHA-256 · a record is", "written only if unchanged since read · managed identity, no keys"],
        t["green"], tag="one place")
    arrow([(675, 210), (675, 260)], "templates, facts", at=(685, 240), anchor="start")
    arrow([(675, 418), (675, 368)], "programs, results, events", at=(685, 398), anchor="start")

    # the orchestrator
    box(962, 228, 294, 214, "Orchestrator agent", ["one event at a time: a finding on", "the shop's job"], t["purple"])
    chip(978, 318, 128, "4 read-only tools", "code")
    chip(1114, 318, 126, "whose · why · ask", "Claude")
    chip(978, 368, 262, "gate: numbers, finding ids", "code")
    out.append(_svg_text(978, 430, "60 s and 10 cents per event at most", 12, t["muted"]))
    arrow([(912, 314), (960, 314)], "reads", at=(936, 306))
    arrow([(912, 470), (936, 470), (936, 420), (960, 420)], "events", at=(914, 462), anchor="start")

    # the outputs
    box(962, 64, 294, 92, "Email to the templater", ["a short checklist, each finding on", "its picture (test emails for now)"])
    arrow([(912, 110), (960, 110)])
    box(962, 496, 294, 92, "Telegram: the shop's chat", ["each finding, whose it is, why,", "and the question to ask"])
    arrow([(1109, 444), (1109, 494)])

    # the watchdog, and the shop's CRM
    box(440, 600, 470, 84, "n8n watchdog", ["every 30 minutes in work hours: is the courier alive,", "has the saw's folder changed? It asks the CNC inbox."])
    arrow([(675, 598), (675, 562)])
    box(24, 262, 384, 104, "Moraware CRM", ["each email's job, found by its name, its address", "and the date of its template visit; its forms:", "backsplash, sink, edge, material. Read only."])
    arrow([(408, 314), (438, 314)])
    out.append(_svg_text(24, H - 24, "Claude: judgment  ·  code: measuring and every gate", 12.5, t["muted"]))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def architecture(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (folder / f"architecture-{theme}.svg").write_text(architecture_svg(theme), encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# a program's cuts, one frame per step
# ---------------------------------------------------------------------------------------------------------------------
def cuts(program: Path, layout: Path, out: Path, title: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon
    from PIL import Image

    sys.path.insert(0, str(ROOT))
    from cnc import cnc_check, picture, words

    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    res = cnc_check.check(str(program), str(layout))
    st, lay = res["st"], res["lay"]
    steps = [s for s in st.steps if s.pts]
    xs, ys = [], []
    for r in st.pieces + st.cutouts:
        x0, y0, x1, y1 = r.poly.bounds
        xs += [x0, x1]
        ys += [y0, y1]
    for s in steps:
        for q, _ in s.tips():
            xs.append(q[0])
            ys.append(q[1])
    pad = 4.0
    x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
    W, H, dpi = 9.6, 4.6, 100
    free_fill = "#dcedc8"

    def frame(k: int):
        fig = plt.figure(figsize=(W, H), dpi=dpi, facecolor="white")
        ax = fig.add_axes([0.02, 0.04, 0.96, 0.74])
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal")
        ax.axis("off")
        if lay is not None and lay.slab is not None:
            ax.add_patch(Polygon(list(lay.slab.exterior.coords), closed=True, fc=picture.SLAB_FILL, ec=picture.SLAB_EDGE, lw=0.8, zorder=0))
        done = {id(r) for s in steps if s.n <= k for r in s.frees}
        for r in st.pieces:
            ax.add_patch(Polygon(list(r.poly.exterior.coords), closed=True, fc=free_fill if id(r) in done else picture.PIECE_FILL,
                                 ec=picture.PIECE_EDGE, lw=0.8, zorder=1))
        for r in st.cutouts:
            ax.add_patch(Polygon(list(r.poly.exterior.coords), closed=True, fc=picture.DROP_FILL, ec=picture.PIECE_EDGE, lw=0.8, zorder=2))
        now = None
        for s in steps:
            if s.n > k:
                continue
            last = s.n == k
            if s.is_blade and s.op.moves:
                (t0, _), (t1, _) = s.tips()
                first, lastm = s.op.moves[0], s.op.moves[-1]
                for a, b in ((t0, first.a), (lastm.b, t1)):
                    ax.plot([a[0], b[0]], [a[1], b[1]], color=picture.SLOT, lw=2.2, zorder=3, solid_capstyle="butt")
            if s.kind == "pierce":
                ax.add_patch(Circle(s.start, 0.9 if not last else 1.4, fc=picture.JET, ec="white", lw=0.6, zorder=6))
            else:
                col = picture.JET if s.kind == "jet" else picture.BLADE
                if last:
                    ax.plot([p[0] for p in s.pts], [p[1] for p in s.pts], color="#ffd54f", lw=9, alpha=0.75, zorder=4,
                            solid_capstyle="round")
                ax.plot([p[0] for p in s.pts], [p[1] for p in s.pts], color=col, lw=2.6 if last else 1.8, zorder=5,
                        solid_capstyle="butt")
            if last:
                now = s
        for r in st.pieces:
            x, y = r.outline.at
            w, h = r.outline.size
            if w > 12 and h > 12:
                ax.text(x, y, r.label + ("  free" if id(r) in done else ""), color=picture.PIECE_EDGE, fontsize=11,
                        weight="bold", ha="center", va="center", zorder=7)
        head = fig.add_axes([0, 0.8, 1, 0.2])
        head.axis("off")
        head.text(0.02, 0.62, title, fontsize=15, weight="bold", color="#1f2328", va="center", transform=head.transAxes)
        if now is not None:
            what = {"blade": "blade cut", "miter": "miter cut", "jet": "waterjet run", "pierce": "pierce"}[now.kind]
            freed = f" · frees {', '.join(sorted(r.label for r in now.frees if r.label))}" if now.frees else ""
            size = f" · {words.inch(now.length)}" if now.kind != "pierce" else ""
            head.text(0.02, 0.18, f"step {now.n} of {len(steps)}: {what}{size}{freed}", fontsize=12.5, color="#59636e", va="center",
                      transform=head.transAxes)
        else:
            head.text(0.02, 0.18, f"{len(steps)} steps, in the order the machine runs them", fontsize=12.5, color="#59636e", va="center",
                      transform=head.transAxes)
        for i, (label, col) in enumerate((("blade", picture.BLADE), ("its slot", picture.SLOT), ("waterjet", picture.JET))):
            head.plot([0.66 + i * 0.11, 0.69 + i * 0.11], [0.62, 0.62], color=col, lw=3, transform=head.transAxes)
            head.text(0.697 + i * 0.11, 0.62, label, fontsize=10.5, color="#59636e", va="center", transform=head.transAxes)
        fig.canvas.draw()
        im = Image.frombuffer("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba()).convert("RGB")
        plt.close(fig)
        return im

    frames = [frame(0)] + [frame(s.n) for s in steps]
    palette = frames[-1].quantize(colors=160, method=Image.Quantize.FASTOCTREE)
    gif = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    durations = [1400] + [420] * (len(gif) - 2) + [3200]
    out.parent.mkdir(parents=True, exist_ok=True)
    gif[0].save(out, save_all=True, append_images=gif[1:], duration=durations, loop=0, optimize=True, disposal=1)


# ---------------------------------------------------------------------------------------------------------------------
# a chat message as it arrives
# ---------------------------------------------------------------------------------------------------------------------
def _fonts(scale):
    from PIL import ImageFont
    win = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    import matplotlib
    dv = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    pick = {"normal": [win / "segoeui.ttf", dv / "DejaVuSans.ttf"], "bold": [win / "segoeuib.ttf", dv / "DejaVuSans-Bold.ttf"],
            "italic": [win / "segoeuii.ttf", dv / "DejaVuSans-Oblique.ttf"], "symbol": [win / "seguisym.ttf", dv / "DejaVuSans.ttf"]}
    out = {}
    for k, paths in pick.items():
        path = next(p for p in paths if p.exists())
        out[k] = ImageFont.truetype(str(path), int(15 * scale))
    out["small"] = ImageFont.truetype(str(next(p for p in pick["normal"] if p.exists())), int(12.5 * scale))
    out["head"] = ImageFont.truetype(str(next(p for p in pick["bold"] if p.exists())), int(16 * scale))
    return out


def _runs(line: str):
    """Telegram HTML of one line -> [(text, style)]."""
    runs, style = [], "normal"
    for part in re.split(r"(</?[bi]>)", line):
        if part in ("<b>", "<i>"):
            style = "bold" if part == "<b>" else "italic"
        elif part in ("</b>", "</i>"):
            style = "normal"
        elif part:
            runs.append((html.unescape(part), style))
    return runs


def chat(message: Path, out: Path, files: list) -> None:
    from PIL import Image, ImageDraw

    sc = 2
    F = _fonts(sc)
    W = 760 * sc
    bubble_x, bubble_w, pad = 64 * sc, 600 * sc, 14 * sc
    text_w = bubble_w - 2 * pad
    col = dict(bg="#0e1621", bar="#17212b", bubble="#182533", text="#f5f5f5", muted="#7f91a4", name="#64b5ef", icon="#5288c1")
    symbols = set("✗✓")

    def font_of(ch, style):
        return F["symbol"] if ch in symbols else F[style]

    def width(text, style):
        return sum(font_of(ch, style).getlength(ch) for ch in text)

    def wrap(runs):
        """[(text, style)] -> lines of [(text, style)] within text_w."""
        lines, cur, cur_w = [], [], 0.0
        for text, style in runs:
            for word in re.split(r"(\s+)", text):
                if not word:
                    continue
                w = width(word, style)
                if cur_w + w > text_w and word.strip() and cur:
                    lines.append(cur)
                    cur, cur_w = [], 0.0
                    if not word.strip():
                        continue
                cur.append((word, style))
                cur_w += w
        lines.append(cur)
        return lines

    raw = message.read_text(encoding="utf-8").strip("\n").split("\n")
    body = []
    for line in raw:
        body += wrap(_runs(line)) if line.strip() else [[]]
    lh = int(21 * sc)
    name_h = int(24 * sc)
    msg_h = pad + name_h + lh * len(body) + pad
    doc_h = 64 * sc
    H = 58 * sc + 18 * sc + msg_h + len(files) * (doc_h + 8 * sc) + 22 * sc
    im = Image.new("RGB", (W, H), col["bg"])
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 58 * sc], fill=col["bar"])
    d.ellipse([16 * sc, 11 * sc, 52 * sc, 47 * sc], fill=col["icon"])
    d.text((34 * sc, 29 * sc), "S", font=F["head"], fill="white", anchor="mm")
    d.text((64 * sc, 12 * sc), "The shop's chat", font=F["head"], fill=col["text"])
    d.text((64 * sc, 33 * sc), "the checker and the shop", font=F["small"], fill=col["muted"])
    y = 58 * sc + 18 * sc
    d.ellipse([14 * sc, y + msg_h - 38 * sc, 50 * sc, y + msg_h - 2 * sc], fill="#3e7bbd")
    d.text((32 * sc, y + msg_h - 20 * sc), "C", font=F["head"], fill="white", anchor="mm")
    d.rounded_rectangle([bubble_x, y, bubble_x + bubble_w, y + msg_h], radius=12 * sc, fill=col["bubble"])
    d.text((bubble_x + pad, y + pad - 2 * sc), "Checker", font=F["bold"], fill=col["name"])
    ty = y + pad + name_h
    for line in body:
        x = bubble_x + pad
        for text, style in line:
            for ch in text:
                f = font_of(ch, style)
                d.text((x, ty), ch, font=f, fill=col["text"] if style != "italic" else col["muted"])
                x += f.getlength(ch)
        ty += lh
    y += msg_h + 8 * sc
    for spec in files:
        name, _, caption = spec.partition("|")
        d.rounded_rectangle([bubble_x, y, bubble_x + bubble_w, y + doc_h], radius=12 * sc, fill=col["bubble"])
        d.ellipse([bubble_x + 12 * sc, y + 10 * sc, bubble_x + 56 * sc, y + 54 * sc], fill=col["icon"])
        d.polygon([(bubble_x + 26 * sc, y + 26 * sc), (bubble_x + 42 * sc, y + 26 * sc), (bubble_x + 34 * sc, y + 38 * sc)], fill="white")
        d.rectangle([bubble_x + 31 * sc, y + 18 * sc, bubble_x + 37 * sc, y + 27 * sc], fill="white")
        d.text((bubble_x + 68 * sc, y + 12 * sc), name, font=F["bold"], fill=col["text"])
        d.text((bubble_x + 68 * sc, y + 35 * sc), caption, font=F["small"], fill=col["muted"])
        y += doc_h + 8 * sc
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, optimize=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)
    sub.add_parser("hero")
    sub.add_parser("architecture")
    c = sub.add_parser("cuts")
    c.add_argument("program", type=Path)
    c.add_argument("layout", type=Path)
    c.add_argument("out", type=Path)
    c.add_argument("--title", default="A program's cuts")
    m = sub.add_parser("chat")
    m.add_argument("message", type=Path)
    m.add_argument("out", type=Path)
    m.add_argument("--file", action="append", default=[], help='"NAME|CAPTION" of a document under the message')
    a = ap.parse_args(argv)
    if a.what == "hero":
        hero(IMG / "hero.png")
    elif a.what == "architecture":
        architecture(IMG)
    elif a.what == "cuts":
        cuts(a.program, a.layout, a.out, a.title)
    else:
        chat(a.message, a.out, a.file)
    return 0


if __name__ == "__main__":
    sys.exit(main())
