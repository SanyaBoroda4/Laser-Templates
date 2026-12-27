"""A drawing with its empty bands shortened, for the big photo of an area that is too full for its texts (Task 79). The shop, 2026-12-23: "general
photo must be big enough to see evrything in the email".

A band is a strip right across the drawing, from top to bottom or from side to side, with nothing in it: no piece, no line, no opening that is
measured (a range's arrow runs across that one). What stays of it is KEEP inches; what lies beyond it moves up as it is, nothing is turned or
scaled. closer(res) gives a copy of the check's result, as marks.Plan draws it; the result itself is not touched: every label, number and word
stays the same.
"""
from __future__ import annotations

import copy
import dataclasses

import shapely
import template_check as tc
from shapely.geometry.base import BaseGeometry

KEEP = 16.0                          # in: what stays of a band
POINTS = ("at", "point", "p", "start", "end")        # what the check stores as a place (a key or a field) ...
POINT_SETS = ("ends", "arrow", "arrows", "drop", "beside", "left_panel", "right_panel", "pts")      # ... and as several of them
ALONG = ("sL", "sR", "c0", "c1", "s0", "s1")         # a sink's frame: the distances along its direction "rt" ...
INWARD = ("tm", "b0", "b1", "n0", "n1", "o0", "o1")  # ... and along "n_in"


def closer(res, keep=KEEP):
    """A copy of the check's result with every empty band shortened to `keep` inches; None when there is none longer than that."""
    bands = [_bands(sorted(_spans(res, axis)), keep) for axis in (0, 1)]
    return _moved(res, _Shift(bands, keep), {}) if any(bands) else None


def _spans(res, axis):
    """From where to where each thing drawn and each opening measured lies on an axis (0: x, 1: y)."""
    for shape in [p.poly for p in res["pieces"]] + [o["poly"] for k in ("loose", "unchecked") for o in res["data"].get(k, [])]:
        yield shape.bounds[axis], shape.bounds[axis + 2]
    for s in res["data"]["segs"]:
        if s.layer not in tc.ANNOTATION_LAYERS:
            at = [q[axis] for q in ([s.p0, s.p1] if s.kind == "LINE" else s.points(0.25))]
            yield min(at), max(at)
    for a, b in [pair for r in res.get("ranges", []) for pair in r["arrows"]] + [o["ends"] for o in res["data"].get("opens", [])]:
        yield min(a[axis], b[axis]), max(a[axis], b[axis])


def _bands(spans, keep):
    """[(from, to)] of what is empty between the spans for more than `keep`."""
    out, end = [], spans[0][1] if spans else 0.0
    for a, b in spans:
        if a - end > keep:
            out.append((end, a))
        end = max(end, b)
    return out


class _Shift:
    """Where a place of the drawing goes."""

    def __init__(self, bands, keep):
        self.bands, self.keep = bands, keep

    def _by(self, v, axis):
        return sum(min((v - lo) / (hi - lo), 1.0) * (hi - lo - self.keep) for lo, hi in self.bands[axis] if v > lo)

    def of(self, q):
        """How far a place moves."""
        return -self._by(q[0], 0), -self._by(q[1], 1)

    def point(self, q):
        d = self.of(q)
        return q[0] + d[0], q[1] + d[1]


def _is_xy(v):
    return isinstance(v, tuple) and len(v) == 2 and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in v)


def _moved(obj, shift, memo, name=None):
    """A copy of obj, whatever the check stores, with every place in it moved. memo maps id(original) -> its copy, as copy.deepcopy's does."""
    if _is_xy(obj):
        return shift.point(obj) if name in POINTS or name in POINT_SETS else obj
    if obj is None or isinstance(obj, (str, bytes, int, float, bool)):
        return obj
    if id(obj) in memo:
        return memo[id(obj)]
    if isinstance(obj, BaseGeometry):
        out = memo[id(obj)] = shapely.transform(obj, lambda xy: [shift.point(q) for q in xy])
    elif isinstance(obj, tc.Seg):                                              # as it is, also an arc whose centre lies far away
        out, d = copy.copy(obj), shift.of(obj.center if obj.kind == "CIRCLE" else obj.mid)
        out.p0, out.p1, out.center = (None if q is None else (q[0] + d[0], q[1] + d[1]) for q in (obj.p0, obj.p1, obj.center))
        memo[id(obj)] = out
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):          # a side, a piece, a finding ...
        out = memo[id(obj)] = copy.copy(obj)
        for f in dataclasses.fields(obj):
            setattr(out, f.name, _moved(getattr(obj, f.name), shift, memo, f.name))
    elif isinstance(obj, dict):
        out = memo[id(obj)] = {}
        for k, v in obj.items():
            out[k] = _moved(v, shift, memo, k)
        if "rt" in obj and "n_in" in obj:                                      # a sink's frame
            u, v, s, t = obj["rt"], obj["n_in"], (obj["c0"] + obj["c1"]) / 2, obj["tm"]
            d = shift.of((u[0] * s + v[0] * t, u[1] * s + v[1] * t))
            out.update({k: obj[k] + tc.dot(d, w) for keys, w in ((ALONG, u), (INWARD, v)) for k in keys if k in obj})
    elif isinstance(obj, list):
        out = memo[id(obj)] = []
        out.extend(_moved(v, shift, memo, name) for v in obj)
    elif isinstance(obj, tuple):
        out = tuple(_moved(v, shift, memo, name) for v in obj)
    else:                                                                      # sets of handles and the like: no place in them
        out = obj
    return out
