"""How the CNC check writes lengths and sizes, and what it calls the people. Inches everywhere."""
from __future__ import annotations

import os
from fractions import Fraction

# who draws the templates and who programs the saw. Reports name them; set the names in the deployment, not in the code
# (TEMPLATER_NAME is the template checker's own setting).
TEMPLATER = os.environ.get("TEMPLATER_NAME", "the templater")
PROGRAMMER = os.environ.get("CNC_PROGRAMMER_NAME", "the CNC programmer")
SHOP = os.environ.get("SHOP_NAME", "the shop")       # whose jobs the check is for: the one the templater emails


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def poss(name: str) -> str:
    """'the templater's', 'Chris's'."""
    return name + "'s"


def inch(x: float) -> str:
    """Under 1" to the nearest 1/32", from 1" to the nearest 1/16": 0.0795 -> '3/32"', 44.52 -> '44 1/2"'. Task 59 (the
    shop, 2026-12-16: "I dont want to fractions in 64. Better in 1/32."): never a 64th; a value under 1/32" is
    'under 1/32" (0.022)', with its decimal."""
    if 0 < abs(x) < 1 / 32:
        return f'under 1/32" ({dec(x)})'
    den = 32 if abs(x) < 1 else 16
    n = round(abs(x) * den)
    whole, rem = divmod(n, den)
    f = Fraction(rem, den)
    txt = (str(whole) if whole or not rem else "") + (f" {f}" if rem else "")
    return ("-" if x < 0 and n else "") + txt.strip() + '"'


def dec(x: float) -> str:
    """The exact decimal beside a fraction: four places under 1", three from 1", without trailing zeros."""
    s = f"{x:.4f}" if abs(x) < 1 else f"{x:.3f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


def both(x: float) -> str:
    """'3/32" (0.0795)': the fraction a person reads and the decimal that was measured (a value under 1/32" has it
    already)."""
    a = inch(x)
    return a if a.startswith("under") else f"{a} ({dec(x)})"


def against(x: float, limit: float) -> str:
    """A measured value beside its limit (Task 59): its fraction, and its decimal too when the two fractions read the
    same or the rounding puts the value on the other side of the limit: '1/2" (0.492)' against a 1/2" limit."""
    a, b = inch(x), inch(limit)
    crossed = (x < limit and _frac_value(a) >= limit) or (x > limit and _frac_value(a) <= limit)
    return both(x) if a == b or crossed else a


def _frac_value(text: str) -> float:
    """What a fraction of inch() reads as, in inches ('under 1/32"' reads as 0)."""
    t = text.strip().rstrip('"')
    if t.startswith("under"):
        return 0.0
    neg = t.startswith("-")
    t = t.lstrip("-").strip()
    total = 0.0
    for part in t.split():
        if "/" in part:
            a, b = part.split("/")
            total += float(a) / float(b)
        else:
            total += float(part)
    return -total if neg else total


def size(w: float, h: float) -> str:
    """A piece's size as drawn on the layout: across by up, each to the nearest 1/16". Give it an outline's own size
    (`Outline.own`, Task 56), never its box on the slab, when the words name the piece."""
    return f"{_sixteenth(w)} × {_sixteenth(h)}"


def turned(turn: float, least: float) -> str:
    """' (turned 0.2°)' for an outline that lies more than `least` degrees off the slab's axes (Task 56: the report's
    piece list only, never a message); '' otherwise."""
    return f" (turned {abs(turn):.1f}°)" if abs(turn) > least else ""


def _sixteenth(x: float) -> str:
    n = round(abs(x) * 16)
    whole, rem = divmod(n, 16)
    f = Fraction(rem, 16)
    return ((str(whole) if whole or not rem else "") + (f" {f}" if rem else "")).strip() + '"'


def point(p) -> str:
    return f"({p[0]:.2f}, {p[1]:.2f})"


def plural(n: int, word: str, many: str | None = None) -> str:
    return f"{n} {word if n == 1 else (many or word + 's')}"


def listing(items) -> str:
    """'1', '1 and 2', '1, 2 and 3'."""
    items = [str(i) for i in items]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def clean(text, limit: int = 80) -> str:
    """Text copied out of a file, safe to print: one line, printable, no longer than `limit`."""
    s = "".join(ch if ch.isprintable() else " " for ch in str(text))
    s = " ".join(s.split())
    return s if len(s) <= limit else s[: limit - 1] + "…"
