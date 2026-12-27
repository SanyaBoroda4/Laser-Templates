#!/usr/bin/env python3
"""
Laser-Templates: countertop template checker (v0.53, beta).

Reads the DXF the templater sends after a template and reports problems.

Rules
  R1  Overhang on exposed (green) edges: cabinet line must be there, at the standard distance (the shop, 2026-12-10).
      Kitchen and vanity: 1 1/2" on a front, up to 1 3/4" (more is fine: a note; shorter: kitchen critical, vanity warning), 3/4" to
      1 1/8" on an exposed side (1" is the standard; more: warning; less: note). A bar has no set rule: reported, never judged; an edge with no
      cabinet line is not "overhang not added". A bar word in the area name (dry bar, wet bar, bar top) wins over kitchen.
      A bench or a window seat has no cabinet under it: no overhang is asked for, as on a bar; nor for a shelf, a sill, a niche, a curb, a
      jamb, a threshold, a ledge or a table. A laundry, a mud room and the pieces beside a range have the kitchen's overhang (2026-12-24).
      Front or exposed side: told by the whole front the edge hangs off, on through inside corners and little steps. 3/4" to 1 1/8" is
      right on the side of a top whose front has 1 1/2", also round the outside corner from it (the back, a peninsula's far end). The arc of
      a rounded corner, 1" to 12", is no edge. A curved edge is measured square to it all along (2026-12-24).
      A green edge that turns off a longer yellow edge (an appliance stands there) is no exposed side because of that edge: on a small
      top between a wall and a range it is the front (2026-12-24). On a small top with two such edges the one at 1 1/2" to 1 3/4" is the
      front and the one at 3/4" to 1 1/8" the exposed side: nothing is asked (2026-12-24).
      Islands (no red edge, cabinet lines inside): the overhang on each side is reported, not judged.
      No area the agent knows in the file name: the room the email's subject names; else a kitchen where a yellow edge, a cooktop or a sink
      cabinet with 24-27" deep wall tops says so; else the kitchen's numbers. A short front is a warning there, and nobody is asked for
      the type (2026-12-24).
      R1b: an overhang over 8" (not an island) is shown on the picture and in the post.
      An overhang over 7" on any top (not a bar) is seating space, by design: reported, never judged (2026-12-11);
      on a peninsula from 6".
      A green edge with no cabinet line that turns off a front and lies inside that front's overhang is the end of the
      overhang (information), not a missing cabinet line.
      A top that goes round the end of a wall, 3" to 8" thick, is flush there with the wall's other face: the black line inside that edge is
      the wall's, and no overhang is judged (information, 2026-12-26).
      The cabinet line is the nearest band of black lines (lines within 1/4" of each other's distance) that runs along at
      least half of the edge; a nearer band is a step where the line drops (information). With no such band but all
      together along half the edge, the band along the most of it; less than half in all: no cabinet line, unless a piece of it 5/8"
      to 2" in is at least 4" long, or there are two short ones at the edge's two ends (2026-12-24). A straight blue line of 12" or more in no
      box is one too, and a piece of 4" or more, 2.1" to 20" in, where the cabinet ends.
      No cabinet line at all: critical only where the top is as deep as a bare cabinet (21" a vanity, 24" a kitchen): the overhang was not
      added. Everywhere else it is asked, a warning (2026-12-24).
  R1r Raised bars: a top no more than 18" deep, green on every long side, nothing inside but the knee wall, is a raised
      bar: no cabinet line needed, not judged. Confirmed by the knee wall drawn inside (overhang past it reported), a
      knee wall outline drawn beside it, or a word (raised, bar top, knee wall ...); otherwise asked (CHECK).
  R2  Uneven wall on unfinished (red) edges: out of square / not straight / bump. Warning at 1/2" out of square,
      a 3/8" straight-cut gap or a 7/32" bump inside 6"; note from 1/8". Not checked on fireplace jobs.
      A back wall more than 10 deg off its front (a top that narrows on purpose) is measured against its own line only. Never a floor.
  R3  Whose sink: empty sink cabinet box = EMG sink; library cut-out = EMG sink (vanities), also a cut-out or box with
      "large rect", "small rect", "large oval" or "small oval" typed in or beside it, or a vanity's sink the email names as
      the shop's own; a cut-out templated on site = customer's sink -> the lip must be written, a size with the word lip or
      lips in the email (room by room) or on the drawing, else the templater is asked by name (CHECK). Never read from a
      drawn line (2026-12-23). Box width reported every time, and how far the stone overhangs the sink whenever the drawing
      shows it. A green box of straight lines under 2" from the wall behind it is the sink cabinet, drawn in the wrong
      color: one question (CHECK), and nothing judged on it as a cut-out.
      A farmhouse sink stands in a notch of the front edge, open to the front (three green sides, 20" to 42" wide, 12" to 22" deep): its
      sides are no front and no exposed side, and no lip is asked for (2026-12-24). The black line just inside them is the sink's own
      edge: how far the stone runs over it, the reveal, is measured on each side and reported; there is no limit.
      R3f (draft) sink fit: the sink's outer size against the space between the side panels of its cabinet box.
      Wider: critical. Past a panel line as drawn: warning, with how far to move the cut-out. Under 3/4" free on a side:
      warning, with the room for the anchors; under 1/2" also the installers' line. Size not known and the cut-out
      within 1 1/2" of a panel: asked. A customer's undermount sink in a kitchen (2026-12-26): each side needs its reveal, its lip and 1"
      for the anchors between the cut-out and the panel, 2 1/8" with the usual 1/8" and 1"; without the anchors when the templater's
      words say that it sits on its base. Less is critical, and how it is held is asked with the lip. Never a farmhouse sink.
      R3s setbacks: every cut-out's distance from the finished front edge and from the wall (information).
      R3w the back of an undermount sink's cut-out against the wall: 5 1/2" with a stone splash (or when nothing says
          what goes on the wall), 4 3/4" with tile, 5" in a vanity (2026-12-26), from the black wall line, else the red edge.
      R3c the center of the sink, its cut-out's or else that of the black line drawn through its cabinet's box, more than 1/4" from the
          middle between the two side panels: warning, never more (2026-12-24) and never less, also where the email's words explain it
          (2026-12-26). That line is no cabinet line. Not in a corner cabinet cut off at an angle.
      A red cut-out 21" or more on its longer side is a cooktop; a smaller one is a drop-in sink (no lip check; R3f only
      checks that the cut-out fits between the panels). A red sink cut-out is a drop-in sink whatever its size: a red
      cut-out in a blue sink box when the drawing has no other sink. Its setbacks, front and wall, are in the email's
      sink row. A customer's sink with no sink line: the usual 1/8" reveal.
      A red cut-out no bigger than 7" either way is an outlet (or switch) box, never a sink: listed, no setbacks; a piece
      with outlets and nothing of a top's is a splash.
  R4  Installation gap: red (CNC) edge sits 1/16" to 1/8" inside the black wall line, as written to 1/32" (fine, reported);
      another size, or none: warning. Only a red line, no wall line: a warning for each wall, was an installation gap added?
      A red step under 2" at the end of a wall is not judged: the wall line turns away there. Not on fireplace jobs, and not at the floor.
  R5  Polish map: where polish runs, where it stops, exact lengths.
      Polish where the wall ends (returns): where a red edge turns green or yellow part-way, how much to polish,
      to 1/16". A black stretch in that place is asked about. A return needs no cabinet line (R1), whatever its length.
      The top edge of a tall splash past the upper cabinet, at a polished end: red there is critical, nothing covers it (2026-12-26).
  R6  Corners: no square corner, outside or inside. Every corner is listed with its radius.
      Where two red edges meet there is never a radius: listed as a wall corner, a radius drawn there is asked.
      A red cut-out (cooktop, drop-in sink or outlet) has no radius either: its corners are listed; a rounded cooktop is
      asked. Splash strips are plain rectangles and are not checked. Nothing is judged where a gap was closed (R0).
      A square corner where a yellow edge meets is never flagged, inside or outside: a slide-in range goes there.
      A black step under 1/16" is a line that missed its corner by a hair: no radius fits on it, none is asked for.
  R7  Range opening: two yellow edges facing each other 20-60" apart, measured at the back, middle and front, with the
      nearest standard range width; narrower than that width by 1/16" or more: warning. Between two tops, or a notch
      in one top edged yellow on its sides (2026-12-11).
  R8  Fireplace jobs (hearth, surround, mantel): told from the area name in the file name; with no known area name,
      from the email subject or text, or from the shape (one piece like an upside-down U round the opening, red only
      at the feet of its legs), never when the drawing shows a cabinet. No radius checks (R6), no installation gap (R4),
      nothing about cabinet lines (R1), no range opening (R7). Yellow is the flat edge, green the bevel: every flat
      stretch, the flat length where it turns into bevel along one edge, and the totals per piece.
  R9  Full-height splashes: told from the area name (full height, fh, tall splash, backsplash, splash) or, with no
      known area, the email subject; never when the drawing shows a cabinet. Every piece but a plain strip is a splash,
      width x height as drawn upright. No radius (R6), cabinet line (R1), sink (R3) or range (R7) checks; the bottom edge
      stands on the counter: no wall (R2) or installation gap (R4) there. The height of every outlet over the counter, from the middle of its
      lower edge straight down to the splash's own bottom line: more than 1/16" apart on one splash is a warning. An outlet less than 2" from
      an end of its splash, or from an upright edge beside it, is critical: the stone may crack there (2026-12-26).
  R0  Drawing: every piece outline must close; outline pieces with no finish colour are asked about, unless between
      two green edges (read as green). A red line across a top is a seam; a loose stub under 1/2" is left out.
      An outline open by 2" or less is closed with a straight line for the check (no colour: nothing judged on it, drawn
      dashed) and the gap listed with its place and size; where an edge is drawn only as far as the cabinet, the rest of it is asked for. A
      closed red loop in a sink box or inside an outline that does not close is a cut-out, never a piece.
      Two lines that cross at a corner, each up to 2" past the crossing, are read up to it: past 1/8" a warning, trim them; less, a note. One
      straight blue or black line from one open end to the other is that side of the top: closed with it, its polish asked (2026-12-24).
      A top whose outline still does not close is not checked, and that is critical: the drawing never reads as if it were fine.
      A green line right across a top, without which every outline closes, is no edge: read as the line of what is under the top. A loose line or
      two beside closed outlines, up to 6" in all: a note (2026-12-24).
      A closed black outline outside every piece is listed with its size (information), and keeps its own labels.
  R10 Mitered edges (purple, 45°): there are always two sides, joined on site (2026-12-24). Each is matched with the one it is joined to:
      drawn facing each other, the ends of two miters at one corner, the same length, or in another drawing of the email. No other
      side, or two that differ by more than 1/16": warning. What hangs from a top there is a miter (up to 10" at its ends) or a waterfall:
      no splash and no top, no overhang, no cabinet line. A corner at a mitered edge needs no radius. A waterfall's red edge stands on the
      floor: no gap there. Its height is written at its left side, in its middle and at its right side (2026-12-26).
      The cabinet stays 1 1/4" or more behind a mitered edge, all along it, or the miter does not fit: warning (2026-12-26).
  Splashes: the height of a splash 2" to 6" tall is shown (picture, email and post). It is the only size of a piece shown
      there (2026-12-23); the report has them all. A plain rectangle up to 26" long, as tall as another splash of the drawing, is a splash.
  Notes written on the drawing (not a dimension, a piece label or a lip note) are copied into the report word for word.

Colour legend (shop standard)
  green  exposed edge, eased + polished (a green sink cut-out is a polished, undermount cut-out)
  red    unfinished edge against a wall or panel; the line the CNC cuts
  purple mitered edge, 45°: one of two sides that are joined on site (R10)
  yellow flat polish, appliance edge: a range or other appliance sits against it (no radius needed at its corners)
         on a fireplace job: yellow = flat edge, green = bevel (R8)
  blue or black closed box = sink cabinet box; with a side longer than 48" the cabinet under the top: its lines are cabinet lines (2026-12-24)
  black  line inside a green edge = cabinet line; outside a red edge = wall as measured
  black  cross = centre of the sink cabinet (on the front edge); a line through its box, square to the front = the centre of the sink
  black  outline all round a sink cut-out, further out than the sink edge line = the sink's outer edge, for the sink fit
"""
from __future__ import annotations

import itertools
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field, replace
from fractions import Fraction

import ezdxf
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, polygonize, unary_union

VERSION = "0.53"           # keep in step with the first docstring line (a test checks it)

# ----------------------------------------------------------------------------
# conventions
# ----------------------------------------------------------------------------
# who makes the templates; reports say "Ask <name>". Set TEMPLATER_NAME in the deployment, not in the code.
TEMPLATER = os.environ.get("TEMPLATER_NAME", "the templater")
TEMPLATER_POSS = (TEMPLATER + "'s") if TEMPLATER != "the templater" else "The templater's"

ACI_NAME = {1: "red", 2: "yellow", 3: "green", 5: "blue", 6: "magenta", 7: "black", 0: "black"}     # magenta: a mitered edge (Task 53)
OUTLINE_LAYER = "External"                      # piece outlines, cabinet lines, sink cabinet boxes
OUTLINE_COLORS = ("green", "red", "yellow", "magenta")     # colours that make up the edge of a stone piece; magenta: mitered, 45° (Task 53)
POLISHED = ("green", "yellow")
ANNOTATION_LAYERS = ("Dimensions", "Connector_lines", "Defpoints", "0")

# ----------------------------------------------------------------------------
# shop standards
# ----------------------------------------------------------------------------
STD_OVERHANG = {"kitchen": 1.5, "vanity": 1.5}    # past the cabinet line, on the FRONT edge. The shop (2026-12-10): "lets
# keep 1.5" as a standard ovehang for both kitchen and vanities (for front). For sides standard is 3/4 to 1"" (a vanity
# was 3/4" on front and side). More on a front is fine: seating on a kitchen; on a vanity customers sometimes ask for it.
SIDE_STD = 1.0                # in, an exposed side, kitchen or vanity: the standard ...
SIDE_OVERHANG = (0.75, 1.125)  # ... and what is fine. The shop (2026-12-23): "for the exposed end on the side overhang can be 1 but
# also 1 1/8 is fine - I would outline it" (side_outlined). More is flagged (before: more than 1", 2026-11-25)
SPLASH_SHOWN = (1.875, 6.125)   # in, a splash 2" to 6" tall, 1/8" either way: its height is the only size of a piece in the pictures,
# the email and the post. The shop (2026-12-23): "we dont need to write all dimensions like length and width of each piece. I
# only need to see how tall are splashes ( incase it is betwee 2-6 inches). If it is taller then omit" (splash_shown)
# bars: no set rule (2026-12-10: "for bar there is no certain rule as there is not cabinet line so it may different"):
# every overhang is reported, none judged, and an edge with no cabinet line is not "overhang not added"
# corners (shop rule, 2026-11-25): a corner cannot be 90 degrees, outside or inside. Radii on one top need not match.
# (shop rule, 2026-11-26): a corner between walls is good at 90 degrees or close to it, no radius needed there.
#                     the templater does not template splashes, only plain rectangles: their corners are not checked.
CORNER_MIN_TURN = 20.0     # deg, the edge changing direction this much at one spot is a corner (walls wiggle by 1-2 deg)
CORNER_MAX_RADIUS = 12.0   # in, an arc bigger than this is a curved edge, not a corner radius
MIN_RADIUS = 1 / 32        # in, an arc smaller than this is a square corner for all practical purposes
HAIR_STEP = 2 * MIN_RADIUS # in, a step drawn black that is shorter has no room for the smallest radius at its two corners: none is asked
JOB_WORDS = {
    "vanity": ("master", "bath", "vanity", "vanities", "powder", "guest", "hall", "primary", "ensuite", "jack"),
    "kitchen": ("kitchen", "island", "pantry", "butler", "perimeter"),
    "fireplace": ("surround", "hearth", "fireplace", "mantel", "firebox"),   # no cabinets, no sink, no splash: R1-R4, R6, R7 off
}
BAR_AREA = re.compile(r"\b(?:dry|wet)?[ -]?bars?\b")       # bar, drybar, dry bar, wet bar, bar top: a bar, also "kitchen bar"
# more names (Task 82, the shop's yes of 2026-12-24). A bench or a window seat has no cabinet under it: no overhang is asked for, as on a bar. A
# laundry, a mud room and the pieces beside a range have the kitchen's overhang, and nothing else of a kitchen's: a sink there takes the lip of its
# own room, and its distance to the wall goes by the top's depth, as in a room the agent does not know. "Rifle range" and "range road" are streets
BENCH_AREA = re.compile(r"\bbench(?:es)?\b|\bwindow[ -]?seats?\b")
KITCHEN_LIKE = {"laundry": r"\blaundry\b", "mud room": r"\bmud[ -]?room\b",
                "range": r"(?<!rifle )\branges?\b(?! (?:rd|road|st|street|ave|avenue|dr|drive|ln|lane|ct|court|cir|circle|way|pl|place|blvd)\b)"}
# what else stands on no cabinet (Task 84; ASSUMED, not confirmed by the shop yet): a shelf wherever it is ("hall shelf"), a sill, a niche, a curb, a
# jamb, a threshold, a ledge, a table. Its overhang is shown and not judged, as a bench's, and a narrow piece there is that shelf or curb, no splash
SHELF_AREA = re.compile(r"\bshel(?:f|ves|ving)\b|\b(?:sill|niche|curb|jamb|threshold|ledge|table)s?\b")
OVERHANG_AS = {"bench": "bar", "shelf": "bar", **dict.fromkeys(KITCHEN_LIKE, "kitchen")}      # R1: whose overhang rule such a job goes by
OTHER = "other"            # R1 (Task 84; ASSUMED): an area the agent cannot tell goes by the kitchen's numbers, a short front there is no CRITICAL
# the rooms an email's subject may name (Task 84). The subject is mostly the customer's name, and "Hall", "Butler", "Masters" and "Island" are
# also names of people and of streets: so fewer words than JOB_WORDS
SUBJECT_ROOMS = {"kitchen": r"\b(?:kitchens?|pantry|perimeter)\b", "bar": r"\b(?:dry|wet)[ -]?bars?\b|\bbar tops?\b",
                 "vanity": r"\b(?:vanit(?:y|ies)|bath(?:room)?s?|powder(?: room)?|en ?suite|jack (?:and|&|n) jill)\b"}
# a full-height splash (2026-12-10: "sometime we install tall splashes instead of tile"): the whole area name, or these words in it
SPLASH_AREAS = ("splash", "splashes", "backsplash", "backsplashes", "back splash")
SPLASH_TALL = re.compile(r"\b(?:full[\s-]*height|tall\s+splash(?:es)?|fh)\b")
SPLASH_ANY = re.compile(r"\b(?:back[\s-]?)?splash(?:es)?\b")
SPLASH_WORD = re.compile(r"spla?sh")       # Task 45: "splash" or the templater's "splsh" anywhere in an area name
TALL_MIN = 8.0             # in, R9 (Task 45): a piece with outlets this tall as drawn is a full-height splash, not a strip
JOB_PRIORITY = ("fireplace", "splash", "bench", "shelf", "bar", "kitchen", *KITCHEN_LIKE, "vanity")     # an area name with words of two: the first
NO_CABINET_JOBS = ("fireplace", "splash")
BRIDGE_MAX_SEGS = 3        # black outline pieces that close a gap in the finish-coloured outline (ASSUMED: left uncoloured by mistake)
BRIDGE_MAX_LEN = 12.0      # in
MARK_MAX = 3.0             # in, a black line inside a top shorter than this, touching the outline, is a mark, not a cabinet line
WALL_LINE_MIN = 1.0        # in, R4 (Task 28): a black line at least this long, outside a top, with WALL_LINE_SHARE of it within
WALL_LINE_SHARE = 0.6      # 1/4" of the outline, is a wall line, though its end runs on past the corner (the wall goes on)
LIBRARY_SINKS = ("oval large", "oval small", "rectangular large", "rectangular small")   # EMG library, vanities only
INSTALL_GAPS = (1 / 16, 1 / 8)   # in, R4: the red (CNC) edge sits this far inside the black wall line. From the one to the other is
# fine, as it is written to 1/32" (the shop, 2026-12-23; "Installation gap can be 1/8 or 1/16", 2026-12-07)
# R4, a red edge with no wall line within 1/4" (Task 71, the shop, 2026-12-21, on a range splash whose wall runs 3/4" from its
# right edge: "agent did not notice the wall line on the right"): the wall line is looked for further out
WALL_FAR = 1.5             # in outside the red edge, at most
WALL_FAR_ANGLE = 2.0       # deg: parallel to it within this
WALL_FAR_SHARE = 0.5       # of the edge, at least, along which its parts (lines and nearly straight arcs) run together
WALL_FAR_MIN = 1.0         # in: a part that runs beside the edge for less than this is not one
WALL_BOW = 1 / 16          # in: an arc bowed less than this is read as a straight wall line
NO_GAP = 1 / 32            # in, R4: a red line closer than this to its wall line has no installation gap
SHORT_WALL = 6.0           # in, R4: a red edge shorter than this with no wall line is asked about with the longer one beside it
# seams (2026-12-04): a straight red line across a top, from the outline to the outline, is a seam, not an edge
SEAM_SHORT_MAX = 1.5       # in, a seam may stop this far short of the edge (one stopped 11/16" short of a stepped-out front)
SEAM_SHORT_CHECK = 1 / 16  # in, a seam that stops short by more than this is asked about
# Task 71 (the shop, 2026-12-21: "Seam makes 2 pieces out of 1. It is always red line which connect sides of one piece of
# counters"): on counters and on splashes, and also one that ends on a window or a cut-out of the piece
SEAM = "seam"              # the "colour" of a piece's edge along a seam: no edge of the job, nothing judged on it (as OPEN)
SEAM_PAST = 1 / 8          # in, a seam's end may lie this far past the line it ends on (as a line past a corner, TEE_MAX: the
                           # templater draws it down to the corner's level, and the bottom line bows up by 1/32" or more)
SEAM_MIN = 0.25            # in of stone, at least, that a seam cuts through
SEAM_JOINTS = 24           # places where three lines meet, in one outline: more than this is no drawing of seams
SEAM_TRIES = 600           # ... and this many ways of choosing the seams are looked at, at most
SEAM_PART_MIN = 4.0        # sq in: a sliver smaller than this, left by a seam drawn off a corner, is no piece (cnc/template.py)
SEAM_STRIP = 8.0           # in: between two ends, a piece no taller than this is called the strip
STUB_MAX = 0.5             # in, an outline line shorter than this with one free end is a loose stub, left out
SETBACK_ENDS = 1 / 16      # in, R3s: a cut-out side whose two ends are further apart than this from the edge: both given
COOKTOP_MIN = 21.0         # in, a red cut-out this long or longer on its longer side is a cooktop; smaller, a drop-in sink
                           # (the shop, 2026-12-09: "It is a bar sink. Cook top are always bigger"; makers' sizes: a 24"
                           # cooktop's cut-out is about 22", a bar sink 15"-25" x about 15")
REVEAL = 0.125             # in, the stone over a customer's undermount sink when no sink line is drawn (the shop, 2026-12-09:
                           # "It is called reveal ... normally is it 1/8 everywhere")
OVERHANG_END_TOL = 0.125   # in, the end of an overhang may be this much longer than the overhang it ends (R1)
WALL_STEP_MAX = 2.0        # in, a red edge shorter than this at the end of a wall is a step: R4 does not judge it
RANGE_WIDTHS = (24, 30, 36, 48, 60)   # in, standard range widths; the opening is the nominal width (makers' guides)
RANGE_NARROW = 1 / 16      # in, the narrowest of the three this much or more under the range width: a warning
CAB_BAND = 0.25            # in, black lines this close in distance from an edge are one cabinet line drawn in pieces (a band)
STEP_END = 3.0             # in, a step in the cabinet line that comes this close to an end of the edge is "at" that end
DW_LENGTH = (17.0, 25.0)   # in, a band nearer the edge than the cabinet line, this long, beside a sink: the dishwasher (an 18"
DW_NEAR = 3.0              # or a 24" one), when it starts this close to the sink box's side, along the edge (2026-12-11)
BAR_MAX_DEPTH = 18.0       # in, a raised bar (a ledge on a knee wall) is no deeper than this (R1r, 2026-12-10; ledges 12"-16")
KNEE_WALL = (3.0, 10.0)    # in, a knee wall is this thick: two black lines this far apart inside a bar, or an outline this wide
KNEE_WALL_NEAR = 36.0      # in, a knee wall drawn as an outline beside its bar lies within this of it
BAR_WORDS = ("raised", "bar top", "knee wall", "pony wall", "half wall", "ledge")   # words that say a top is a raised bar
EXT_LINE_GAP = 1.0         # in, an extension line starts this close to the outline it measures (the software leaves about 1/2")

# ----------------------------------------------------------------------------
# settings still to be confirmed by the shop
# ----------------------------------------------------------------------------
OVERHANG_TOL = 1 / 16      # in, how far from standard before it is worth a warning
FRONT_OVER_OK = 0.25       # in, a front this much over its standard is at the standard (the shop, 2026-12-11: "This is
                           # tolerable. No need to give even a yellow warning for this")
# R2 wall limits, set 2026-12-04. The shop: "Well you can reduce the warning threshold to best of your knowledge
# so we get a little less warnings." (At 1/4", 1/4" and 3/16", 20 of 31 stored tops with a wall got a warning.)
SQUARE_WARN = 0.5          # in, wall this far out of square / not parallel to the front -> warning
GAP_WARN = 0.375           # in, a straight cut corner to corner leaves a gap this big -> warning
WALL_NOTE = 0.125          # in, below this the wall is not mentioned at all
BUMP_SPAN = 6.0            # in, a "bump" is in/out movement inside a stretch this long
BUMP_WARN = 0.21875        # in, bump this big -> warning (7/32": the shop's own example wall stays a warning)
WALL_PARALLEL_MAX = 10.0   # deg, a back wall further off its front than this meets it at an angle on purpose (a top that
                           # narrows to a point): measured against its own straight line only (2026-12-07)
RUN_DEPTH_MAX = 36.0       # in, a front edge shorter than this could itself be the end of a run: front / side not certain
RETURN_MAX = 2.0           # in, a green stretch shorter than this is a polish return, not an edge of its own
CONNECT_MAX = 6.0          # in, a polished stretch shorter than this (clipped corner, return) only connects two edges
CABINET_OUTLINE_SHARE = 0.5   # a closed black box covering this share of a top is the cabinet outline, not a sink cabinet (ASSUMED, no island seen yet)
SINK_CABINET_MOST = 48.25  # in: a closed box with a longer side is the cabinet under the top, blue or black, no sink's (the shop, 2026-12-24,
                           # on an island's box drawn blue: "the biggest sink cabinet I saw was mauybe 48" so bigger than thant it is
                           # definitely a cabinet line"); 1/4" over his 48" still counts as a sink cabinet; the widest on record: 43 5/8"
JOIN_TOL = 0.02            # in, endpoints closer than this are the same corner
TEE_MAX = 1 / 8            # in, R0 (Task 45): a line drawn this far past the corner, where another edge ends on it, is read
                           # up to that edge (the templater's bottom line of a splash runs 1/16" past its side edges)
PAST_MAX = 2.0             # in, R0 (Task 83, 2026-12-24): the same further out, where the outline closes with it: a line that runs this far past its
                           # corner at most is read up to it, and the templater is asked to trim it
BOX_NEAR = 1 / 16          # in, R0: a blue or black line whose end is this near another one's of its color is a side of a box, never of a top
OPEN_THIN = 2.0            # in, R0: what an open outline surrounds is no top when it is narrower than this: the strip behind a range, which shares
                           # its lines with the tops beside it
GAP_CLOSE_MAX = 2.0        # in, R0: an outline whose free ends are this close is closed with a straight line for the check
OVERHANG_END_SQUARE = 10.0  # deg, R0: a gap this near square to the end of a front is the end of an overhang (2026-12-12)
OPEN_GAP_MAX = 60.0        # in, R0: free ends further apart than this are not one gap: each is listed as a loose end
OPEN = "open"              # the "colour" of that straight line: no finish, nothing judged on it (the shop, 2026-12-11)
OUTLET_MAX = 7.0           # in, a red cut-out no bigger than this either way is an outlet or switch box (1 to 3 gangs: a
                           # single box about 2" x 4", a triple about 6.3" wide), never a sink (the shop, 2026-12-11)
FLUSH_TOL = 0.15           # in, a splash end this close to a top end is "flush" with it
SINK_ANCHORS = 0.75        # in, less free than this beside one of the shop's library sinks, as shown (1/32"): a warning, the room for the anchors
#                             (2026-12-07); a customer's undermount sink since 2026-12-26: ANCHORS, below
ANCHORS = 1.0              # in, beside the rim of a customer's undermount sink, for its anchors. The shop, 2026-12-26: "if the distance between the
#                             panel and start sink cut out is less than 2 1/8" then it may not enough space for installers to install anchors. It is
#                             applicable to undermound sinks with lips 1". If the sink is still undermount but sitting on the base then 1 1/8"
#                             disrtance is good as installers dont need extra 1" for anchors installation": 1/8" reveal + 1" lip + 1"
USUAL_LIP = 1.0            # in, the lip counted when none is written
SINK_TIGHT = 0.5           # in, less than this between the sink's outer edge and a side panel: the sink goes in first (R3f, draft)
SINK_CUTOUT_NEAR = 1.5     # in, sink's outer size not known and the cut-out this close to a panel: ask for the size (R3f, draft)
LIP_MIN, LIP_MAX = 0.375, 3.0   # in, a black outline all round a cut-out, this far past the sink edge line: the sink's outer edge
LIP_SAID = (0.25, 3.0)     # in, R3: a number beside the word lip that is smaller or bigger than this is not a lip's size
GREEN_BOX_WALL = 2.0       # in, R3 (2026-12-23): a green box nearer than this to the wall behind it is no sink cut-out but the sink
                           # cabinet, drawn in the wrong color (every real cut-out is 4 7/8" from the wall or more)


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n) if n else (0.0, 0.0)


def angle_between(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, dot(a, b)))))


def signed_turn(u, v):
    """Degrees turned going from direction u to direction v: + = to the left, - = to the right."""
    return math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))


def round16(v):
    return round(v * 16) / 16


def round32(v):
    return round(v * 32) / 32


def inch(x, den=16):
    """78.97 -> '79"', 21.944 -> '21 15/16"' (nearest 1/16 unless den given)."""
    n = round(abs(x) * den)
    whole, rem = divmod(n, den)
    f = Fraction(rem, den)
    txt = (str(whole) if whole or not rem else "") + (f" {f}" if rem else "")
    return ("-" if x < 0 and n else "") + txt.strip() + '"'


def feet(x):
    return f"{x / 12:.2f} ft"


def parse_len(txt):
    m = re.fullmatch(r"(\d+)(?:\s+(\d+)/(\d+))?", txt.strip().replace('"', ""))
    if not m:
        return None
    v = Fraction(int(m.group(1)))
    if m.group(2):
        v += Fraction(int(m.group(2)), int(m.group(3)))
    return float(v)


def job_from_filename(path):
    """'b0c241c8-jane_doe_-_bar_Exploded_View.dxf' -> customer, area, job type."""
    name = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"^[0-9a-f]{8}-", "", name).replace("_", " ")
    name = re.sub(r"\s*(Exploded|Detailed) View\s*$", "", name, flags=re.I).strip()
    customer, _, area = name.partition(" - ")
    low = re.sub(r"\s+", " ", area.lower()).strip()
    kinds = {k for k, words in JOB_WORDS.items() if any(re.search(rf"\b{w}", low) for w in words)}
    if BAR_AREA.search(low):                             # a bar word wins over "kitchen": "kitchen dry bar" is a bar
        kinds.add("bar")
    rooms = [x for x in re.split(r"[,&+]|\b(?:and|with)\b", low) if re.search("[a-z]", x)]
    if rooms and all(BENCH_AREA.search(x) or SHELF_AREA.search(x) for x in rooms):      # "kitchen bench" is a bench, "bench and curb" too; "bench and
        kinds.add("bench" if any(BENCH_AREA.search(x) for x in rooms) else "shelf")     # vanity" is not: the vanity is still judged
    if not re.search(r"\b(?:bath|vanit|powder)", low):             # "master laundry" is a laundry, "laundry vanity" a vanity
        kinds |= {k for k, rx in KITCHEN_LIKE.items() if re.search(rx, low)}
    if low.replace("-", " ") in SPLASH_AREAS or SPLASH_TALL.search(low):
        kinds.add("splash")
    kind = next((k for k in JOB_PRIORITY if k in kinds), None)
    return dict(name=name, customer=customer.strip(), area=area.strip(), type=kind, guessed=False,
                found="file name" if kind else None)


def read_email(path):
    """The email as the service writes it: an optional first line 'Subject: ...', then the text. -> (subject, text).
    A stored email with no such line is all text."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    m = re.match(r"Subject:[ \t]*([^\r\n]*)(?:\r?\n)?", text)
    if not m:
        return None, text
    return m.group(1).strip() or None, text[m.end():].lstrip("\r\n")


FOUND = {"email subject": "from the email subject", "email text": "from the email text",
         "shape": "from the shape: a surround", "area name": "from the area name",
         "splash shape": "from the shape: a piece with outlets, 8\" or more tall"}      # how a job type was found (R8, R9)


def type_text(job):
    """'kitchen', 'kitchen (guessed)', 'fireplace (from the email subject)', "laundry (the kitchen's overhang)" ..., or None when the type
    is not known."""
    if not job["type"]:
        return None
    how = job.get("found")
    return job["type"] + (" (guessed)" if job.get("guessed") else f" ({FOUND[how]})" if how in FOUND
                          else " (the kitchen's overhang)" if job["type"] in KITCHEN_LIKE else "")


def names_fireplace(text):
    """True when the text names a fireplace piece as a word: surround, hearth, fireplace, mantel or firebox (or the
    plural). A tub, shower or bath surround is not one."""
    low = (text or "").lower()
    for w in JOB_WORDS["fireplace"]:
        for m in re.finditer(rf"\b{w}s?\b", low):
            if w == "surround" and re.search(r"\b(?:tub|shower|bath)\w*[\s/-]*$", low[:m.start()]):
                continue
            return True
    return False


def cabinet_shown(pieces):
    """The drawing shows a cabinet: a cabinet line, a sink cabinet box, a library cut-out or a red cut-out (a cooktop
    or a drop-in sink). A fireplace piece has none of them. An outlet is in a splash or a wall, never a cabinet (Task 45)."""
    return any(p.cabinet_lines or p.sink_cabinets or p.sink_boxes or p.cutouts
               or any(lp["kind"] in ("cooktop", "drop-in") for lp in p.inner_loops) for p in pieces)


def surround_shape(p):
    """R8: one piece shaped like an upside-down U round the firebox opening. Finished (green or yellow) all round but
    for the feet of its two legs: red, short, on one line, with the opening between them."""
    if p.kind != "top" or p.cabinet_lines or p.sink_cabinets or p.sink_boxes or p.cutouts or p.inner_loops or p.holes:
        return False
    sides, n = p.sides, len(p.sides)
    if n < 6 or any(s.color not in OUTLINE_COLORS for s in sides):
        return False
    start = next((i for i in range(n) if sides[i].color == "red" and sides[i - 1].color != "red"), None)
    if start is None:
        return False
    feet = []                                    # runs of red sides, in order round the outline
    for k in range(n):
        sd = sides[(start + k) % n]
        if sd.color == "red":
            if feet and sides[(start + k - 1) % n].color == "red":
                feet[-1].append(sd)
            else:
                feet.append([sd])
    if len(feet) != 2:
        return False
    b = p.bbox
    width = max(b[2] - b[0], b[3] - b[1])
    (a0, a1), (c0, c1) = [(f[0].p0, f[-1].p1) for f in feet]
    ua, uc = unit(sub(a1, a0)), unit(sub(c1, c0))
    if max(dist(a0, a1), dist(c0, c1)) > 0.35 * width or angle_between(ua, uc) > 5:
        return False
    na = (ua[1], -ua[0]) if chain_ccw(p.segs) else (-ua[1], ua[0])        # outward, as for a side
    if abs(dot(sub(c0, a0), na)) > 0.5:
        return False                             # the feet are not on one line
    # the opening: between the feet, just inside their line, is outside the stone but inside its hull
    q0, q1 = min(((x, y) for x in (a0, a1) for y in (c0, c1)), key=lambda t: dist(*t))
    probe = Point((q0[0] + q1[0]) / 2 - na[0], (q0[1] + q1[1]) / 2 - na[1])
    hull = p.poly.convex_hull
    if p.poly.contains(probe) or not hull.contains(probe):
        return False
    gap = hull.difference(p.poly)
    part = next((g for g in getattr(gap, "geoms", [gap]) if g.contains(probe)), None)
    return part is not None and part.area >= 0.15 * hull.area


def tell_fireplace(job, pieces, subject=None, email_text=None):
    """R8 (2026-12-09): a file whose name gives no known area is a fireplace job when the email subject names one,
    else the email text, else when a piece has the shape of a surround. Never when the drawing shows a cabinet: a
    kitchen email can mention a fireplace (a customer who decided not to do the fireplace surround). A file named for
    another area is never changed. Sets job['found'] to how the type was found."""
    if job["type"] or cabinet_shown(pieces):
        return
    if names_fireplace(subject):
        how = "email subject"
    elif names_fireplace(email_text):
        how = "email text"
    elif any(surround_shape(p) for p in pieces):
        how = "shape"
    else:
        return
    job.update(type="fireplace", found=how)


def names_splash(subject):
    """True when an email subject names a full-height splash: 'full height', 'tall splash' or 'fh', or a (back)splash
    and no other kind of job ('Jane Doe kitchen and splash' is a kitchen email)."""
    low = (subject or "").lower()
    if SPLASH_TALL.search(low):
        return True
    other = BAR_AREA.search(low) or any(re.search(rf"\b{w}", low) for words in JOB_WORDS.values() for w in words)
    return bool(SPLASH_ANY.search(low)) and not other


def tall_by_shape(p):
    """R9 (Task 45): a piece with outlets, with no cabinet line, sink or other cut-out, 8" or more tall as drawn, is a
    full-height splash, whatever the file is called. A 4" or 6" splash stays a strip."""
    others = [lp for lp in p.inner_loops if lp["kind"] != "outlet"]
    if not p.outlets or others or p.cabinet_lines or p.sink_boxes or p.sink_cabinets or p.cutouts:
        return False
    return upright_size(p)[1] >= TALL_MIN


def tell_splash(job, pieces, subject=None):
    """R9 (2026-12-10): a full-height splash job, never when the drawing shows a cabinet (as R8 does for fireplaces):
    - the area name has "splash" or the templater's "splsh" anywhere in it ("range splash", "sink splsh"; Task 45), also
      when it names another area too ("kitchen splash"). One that names nothing else ("side splash") is a splash also with a black line in it,
      when the drawing has outlets and nothing of a sink or a cooktop (Task 84): outlets are never in a top;
    - a file whose name gives no known area, or only one with the kitchen's overhang (a file named "range" can be the splash behind it): the
      email subject names one, or a piece is one by its shape (tall_by_shape).
    A file named for another area is otherwise never changed."""
    named = SPLASH_WORD.search((job.get("area") or "").lower())
    only_lines = any(p.outlets for p in pieces) and not any(p.sink_cabinets or p.sink_boxes or p.cutouts or any(lp["kind"] != "outlet" for lp in p.inner_loops)
                                                            for p in pieces)
    if named and not job["type"] and only_lines:
        job.update(type="splash", found="area name")
        return
    if cabinet_shown(pieces) or job["type"] in ("splash", "fireplace"):
        return
    if named:
        job.update(type="splash", found="area name")
    elif (not job["type"] or job["type"] in KITCHEN_LIKE) and names_splash(subject):
        job.update(type="splash", found="email subject")
    elif any(tall_by_shape(p) for p in pieces):
        job.update(type="splash", found="splash shape")


# ----------------------------------------------------------------------------
# geometry containers
# ----------------------------------------------------------------------------
@dataclass
class Seg:
    kind: str                 # LINE / ARC / CIRCLE
    layer: str
    color: str
    handle: str
    p0: tuple = None          # start point (in direction of travel)
    p1: tuple = None
    center: tuple = None
    r: float = None
    a0: float = None          # degrees, as stored (counter-clockwise a0 -> a1)
    a1: float = None
    flipped: bool = False     # arc travelled clockwise (a1 -> a0)
    drawn: float = None       # an edge along a seam (Task 71): the seam's length as the templater drew it

    @property
    def length(self):
        if self.kind == "LINE":
            return dist(self.p0, self.p1)
        if self.kind == "CIRCLE":
            return 2 * math.pi * self.r
        return math.radians((self.a1 - self.a0) % 360) * self.r

    @property
    def is_corner(self):
        return self.kind == "ARC" and self.r <= 1.0        # small corner radius, not an edge of its own

    def reversed(self):
        return Seg(self.kind, self.layer, self.color, self.handle, self.p1, self.p0,
                   self.center, self.r, self.a0, self.a1, not self.flipped, self.drawn)

    def points(self, step=0.05):
        """Vertices along the segment in direction of travel (arcs are sampled)."""
        if self.kind == "LINE":
            return [self.p0, self.p1]
        a0, a1 = (0.0, 360.0) if self.kind == "CIRCLE" else (self.a0, self.a0 + (self.a1 - self.a0) % 360)
        n = max(6, int(math.radians(a1 - a0) * self.r / step) + 1)
        pts = [(self.center[0] + self.r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))),
                self.center[1] + self.r * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1)))) for i in range(n)]
        return pts[::-1] if self.flipped else pts

    @property
    def mid(self):
        p = self.points()
        return p[len(p) // 2] if self.kind != "LINE" else ((self.p0[0] + self.p1[0]) / 2, (self.p0[1] + self.p1[1]) / 2)

    def tangent(self, at_end):
        """Direction of travel at the start (at_end=False) or at the end of the segment."""
        if self.kind == "LINE":
            return unit(sub(self.p1, self.p0))
        if not self.flipped:                                  # counter-clockwise, a0 -> a1
            a = math.radians(self.a1 if at_end else self.a0)
            return (-math.sin(a), math.cos(a))
        a = math.radians(self.a0 if at_end else self.a1)      # clockwise, a1 -> a0
        return (math.sin(a), -math.cos(a))

    @property
    def sweep(self):
        """Degrees an arc turns through (0 for a line)."""
        return (self.a1 - self.a0) % 360 if self.kind == "ARC" else 0.0


@dataclass
class Side:
    """One colour-uniform stretch of a piece's edge between two corners."""
    color: str
    segs: list
    normal: tuple = (0.0, 0.0)     # outward
    sits: bool = False             # R9: the bottom edge of a full-height splash, which stands on the counter: no wall
    inner: bool = False            # Task 71: the edge of a cut-out or a window a seam runs into: no wall, no front
    name: str = ""
    role: str = ""                 # green: front / side / return ; red: wall
    behind: object = None          # the side an inward ray from this one hits first
    depth_behind: float = None
    sure: bool = True              # False when front / exposed side cannot be told apart for certain (small piece)
    panel: bool = False            # the last stretch of a front, which steps out round a panel (steps_out, Task 84)

    @property
    def start_dir(self):
        return self.segs[0].tangent(False)

    @property
    def end_dir(self):
        return self.segs[-1].tangent(True)

    @property
    def p0(self):
        return self.segs[0].p0

    @property
    def p1(self):
        return self.segs[-1].p1

    @property
    def length(self):
        return sum(s.length for s in self.segs)

    @property
    def chord(self):
        return dist(self.p0, self.p1)

    @property
    def direction(self):
        return unit(sub(self.p1, self.p0))

    def path(self, step=0.05):
        pts = [self.segs[0].p0]
        for s in self.segs:
            pts += s.points(step)[1:]
        return pts

    @property
    def line(self):
        return LineString(self.path())

    @property
    def middle(self):
        ln = self.line
        return ln.interpolate(ln.length / 2).coords[0]


@dataclass
class Piece:
    segs: list
    poly: Polygon = None
    sides: list = field(default_factory=list)
    kind: str = "top"              # top / splash
    tall: bool = False             # R9: a full-height splash, checked like a top but with no cabinet, sink or radius rules

    @property
    def shown(self):
        """What the report calls it: 'splash' for a full-height splash, what it hangs as from a mitered edge, else its kind."""
        return "splash" if self.tall else SAID.get(self.hangs, self.hangs) or self.kind
    label: str = ""
    rect: bool = True              # a plain four-sided piece
    dims: list = field(default_factory=list)          # dimension labels that belong to this piece
    cabinet_lines: list = field(default_factory=list)  # black lines inside the piece
    wall_lines: list = field(default_factory=list)     # black lines hugging the outside of an edge
    marks: list = field(default_factory=list)          # short black lines that touch the outline from outside
    centerlines: list = field(default_factory=list)
    black_boxes: list = field(default_factory=list)    # closed black rectangles
    sink_boxes: list = field(default_factory=list)     # blue lines
    sink_cabinets: list = field(default_factory=list)  # closed boxes, blue or black: where a sink goes
    cutouts: set = field(default_factory=set)          # cut-out layer names
    inner_loops: list = field(default_factory=list)    # closed green/red/yellow loops drawn inside the piece
    holes: list = field(default_factory=list)          # circles in an edge colour inside the piece
    horizontal: bool = True
    peninsula: bool = False        # R1: an end of it turns an outside corner at both ends (classify_sides)
    fp: str = ""                   # R8, a fireplace job: what the piece is (hearth, surround, mantel ...), fireplace_kinds()
    fp_how: str = ""               # ... and how that was told
    thin: bool = False             # under 10" one way and over 3 times as long: a strip
    whole: object = None           # Task 71: a piece cut at the templater's seams: the piece as drawn ...
    part: str = ""                 # ... and what it is of it ("left end", "strip", "top right")
    seamed: bool = False           # it is cut at seams (Task 71)
    hangs: str = ""                # Task 80: what hangs from a top at a mitered (purple) edge: "apron" or "waterfall" (miter_joints) ...
    hung: object = None            # ... the edge of it that is mitered to the top ...
    drop: float = 0.0              # ... and how far down it goes from there
    turned: bool = False           # its front is not towards the bottom of the sheet: its edges are "top edge" ..., not "front" ... (Task 84)
    farm: list = field(default_factory=list)           # R3 (Task 83): the notches in its front edge where a farmhouse sink stands (farm_sinks)
    stubs: list = field(default_factory=list)          # R1 (Task 83): black lines under MARK_MAX inside it, away from its edges: bits of a cabinet line
    blues: list = field(default_factory=list)          # R1 (Task 84): straight blue lines inside it that are in no box: a cabinet line in the wrong color
    cab_arcs: list = field(default_factory=list)       # R1 (Task 84): black arcs inside it: the cabinet line beside a curved edge

    @property
    def outlets(self):
        """The outlet cut-outs drawn inside it (R3, 2026-12-11)."""
        return [lp for lp in self.inner_loops if lp["kind"] == "outlet"]

    @property
    def bbox(self):
        return self.poly.bounds                     # minx, miny, maxx, maxy

    def side(self, name):
        return [s for s in self.sides if s.name == name]


@dataclass
class Dim:
    text: str
    value: float          # what the label says
    measured: float       # what the geometry says
    axis: str             # 'x' (measures left-right) or 'y' (measures front-back)
    lo: float
    hi: float
    at: float             # position of the dimension line on the other axis
    piece: Piece = None


@dataclass
class Finding:
    rule: str
    severity: str         # CRITICAL / WARNING / CHECK / NOTE / INFO
    piece: str
    title: str
    lines: list
    at: tuple = None      # where on the drawing it is about (x, y in drawing inches); None for the job as a whole
    email: dict = None    # its line in the email to the templater (mail()); None: no row there
    beside: tuple = ()    # the few words that stand beside its pin on the pictures, a longer and a shorter form (Task 83)


# the rows of the email's checklist, in order (the shop, 2026-12-10: "We need very short beatiful note that will look like
# table maybe with minimalistic format and like checklitsts. If need some remark then a note next to to it")
EMAIL_ROWS = ("Seams", "Front overhang", "Exposed end", "Seating", "Island overhang", "Raised bar", "Corners", "Wall", "Waterfall", "Sink",
              "Cooktop", "Outlets", "Range opening", "Installation gap", "Polish", "Splashes", "Flat edge", "Edge profile", "Mitered edges",
              "Drawing")


def mail(row, note, edge=None, many=None, asks=None):
    """A finding's short form for the email, written where the finding is made: the checklist row, a note of at most about
    70 characters (**x** for what stands out), the edge it is about, and `many`: the note when the same finding is on several
    tops ({tops}), several times ({n}) or at several walls ({walls}). No note names a piece: its size is in the report, and
    the number on the picture shows it (the shop, 2026-12-23). Findings at CRITICAL, WARNING and CHECK get a row by their
    level; a NOTE or INFO with a form is an overhang off its standard, a yellow row.
    asks: a question that is always asked, so the AI review may not lower it. "lip": a sink's lip (Task 75); "base": whether a sink too close
    to a panel sits on its base (Task 85); "center": a sink off the middle of its cabinet, a warning whatever is written (Task 85). Only the
    templater's own words can settle: "gap", a wall with only a red line, was an installation gap added (Task 76); "miter", a mitered edge
    whose two sides are not both there and alike (Task 80); "miter room", a cabinet in the way of a miter, and "outlets", outlets that are not
    at the same height (Task 86); "overhang", a top with no cabinet line (Task 84). "bare" and "outlet end" (Task 86) name two CRITICALs."""
    assert row in EMAIL_ROWS
    return dict(row=row, note=note, edge=edge, many=many, **({"asks": asks} if asks else {}))


def centre(piece):
    """A point inside the piece, for findings about a piece as a whole."""
    c = piece.poly.centroid
    q = c if piece.poly.contains(c) else piece.poly.representative_point()
    return (q.x, q.y)


# ----------------------------------------------------------------------------
# reading the DXF
# ----------------------------------------------------------------------------
def load(path):
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    layer_aci = {l.dxf.name: l.dxf.color for l in doc.layers}
    segs, points, texts, skipped = [], [], [], {}
    for e in msp:
        aci = e.dxf.get("color", 256)
        if aci in (0, 256):
            aci = layer_aci.get(e.dxf.layer, 7)
        base = dict(layer=e.dxf.layer, color=ACI_NAME.get(aci, f"colour#{aci}"), handle=e.dxf.handle)
        t = e.dxftype()
        if t == "LINE":
            segs.append(Seg("LINE", p0=(e.dxf.start.x, e.dxf.start.y), p1=(e.dxf.end.x, e.dxf.end.y), **base))
        elif t == "ARC":
            c, r = (e.dxf.center.x, e.dxf.center.y), e.dxf.radius
            pt = lambda a: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
            segs.append(Seg("ARC", p0=pt(e.dxf.start_angle), p1=pt(e.dxf.end_angle), center=c, r=r,
                            a0=e.dxf.start_angle, a1=e.dxf.end_angle, **base))
        elif t == "CIRCLE":
            c = (e.dxf.center.x, e.dxf.center.y)
            segs.append(Seg("CIRCLE", p0=c, p1=c, center=c, r=e.dxf.radius, **base))
        elif t == "POINT":
            points.append(dict(p=(e.dxf.location.x, e.dxf.location.y), **base))
        elif t in ("MTEXT", "TEXT"):
            txt = e.text if t == "MTEXT" else e.dxf.text
            plain = e.plain_text()                    # without formatting codes; MTEXT may have several lines
            ins = e.dxf.insert
            h = e.dxf.get("char_height", 1.0) if t == "MTEXT" else e.dxf.get("height", 1.0)
            texts.append(dict(text=txt.strip(), plain=" / ".join(ln.strip() for ln in plain.splitlines() if ln.strip()),
                              p=(ins.x, ins.y), rot=e.dxf.get("rotation", 0.0), h=h or 1.0, **base))
        else:
            skipped[t] = skipped.get(t, 0) + 1
    return dict(segs=segs, points=points, texts=texts, skipped=skipped, path=path,
                insunits=doc.header.get("$INSUNITS", None))


# ----------------------------------------------------------------------------
# pieces: chain outline segments into closed loops
# ----------------------------------------------------------------------------
def build_loops(segs):
    unused = list(segs)
    loops = []
    while unused:
        chain = [unused.pop(0)]
        closed = False
        while True:
            if len(chain) > 1 and dist(chain[0].p0, chain[-1].p1) <= JOIN_TOL:
                closed = True
                break
            hit = None
            for i, s in enumerate(unused):
                if dist(s.p0, chain[-1].p1) <= JOIN_TOL:
                    hit = (i, s, "end")
                elif dist(s.p1, chain[-1].p1) <= JOIN_TOL:
                    hit = (i, s.reversed(), "end")
                elif dist(s.p1, chain[0].p0) <= JOIN_TOL:
                    hit = (i, s, "start")
                elif dist(s.p0, chain[0].p0) <= JOIN_TOL:
                    hit = (i, s.reversed(), "start")
                if hit:
                    break
            if not hit:
                break
            unused.pop(hit[0])
            chain.append(hit[1]) if hit[2] == "end" else chain.insert(0, hit[1])
        loops.append((chain, closed))
    return loops


def crossing(a, b):
    """Where two straight lines cross, or None."""
    x = LineString([a.p0, a.p1]).intersection(LineString([b.p0, b.p1]))
    return (x.x, x.y) if x.geom_type == "Point" and not x.is_empty else None


def trim_tees(segs, most=TEE_MAX):
    """R0 (Task 45, 2026-12-15): the templater draws a splash's bottom line from wall to wall and its side edges 1/16" in
    from its ends, so each side edge ends on the bottom line (a T), not at its end, and the outline does not close. An
    outline line's free end that lies on another straight outline line, no more than `most` from that line's own free
    end, splits that line there: the bit beyond is left out of the outline. The same where two straight lines cross at a
    corner and both run on to a free end (Task 83, 2026-12-24): both are read up to the crossing. Returns (the segments, the
    trims: one dict per bit left out: handle, drawn (the line's length as drawn), beyond, at (the corner), tip (its end as drawn))."""
    segs, trims, drawn = list(segs), [], {}

    def joined(pt, skip):
        return any(k not in skip and (dist(pt, t.p0) <= JOIN_TOL or dist(pt, t.p1) <= JOIN_TOL) for k, t in enumerate(segs))

    def trim(j, tip, q):
        b = segs[j]
        drawn.setdefault(b.handle, b.length)
        segs[j] = Seg("LINE", b.layer, b.color, b.handle, q, b.p1) if tip == b.p0 else Seg("LINE", b.layer, b.color, b.handle, b.p0, q)
        trims.append(dict(handle=b.handle, drawn=drawn[b.handle], beyond=dist(tip, q), at=q, tip=tip))

    def tee():
        for i, a in enumerate(segs):
            for pt in (a.p0, a.p1):
                if joined(pt, {i}):
                    continue
                for j, b in enumerate(segs):
                    if j == i or b.kind != "LINE" or LineString([b.p0, b.p1]).distance(Point(pt)) > JOIN_TOL:
                        continue
                    near, far = (b.p0, b.p1) if dist(pt, b.p0) <= dist(pt, b.p1) else (b.p1, b.p0)
                    beyond = dist(pt, near)
                    if not JOIN_TOL < beyond <= most or joined(near, {j}):
                        continue
                    u = unit(sub(far, near))
                    return [(j, near, (near[0] + u[0] * beyond, near[1] + u[1] * beyond))]       # the end, exactly on the line
        return []

    def cross():
        loose = [(k, s) for k, s in enumerate(segs) if s.kind == "LINE" and not (joined(s.p0, {k}) and joined(s.p1, {k}))]
        for n, (i, a) in enumerate(loose):
            for j, b in loose[n + 1:]:
                q = crossing(a, b)
                if q is None:
                    continue
                tips = [min((s.p0, s.p1), key=lambda t: dist(t, q)) for s in (a, b)]
                if all(JOIN_TOL < dist(t, q) <= most for t in tips) and not joined(tips[0], {i}) and not joined(tips[1], {j}):
                    return [(i, tips[0], q), (j, tips[1], q)]
        return []
    for find in (tee, cross):
        for _ in range(16):
            hit = find()
            for j, tip, q in hit:
                trim(j, tip, q)
            if not hit:
                break
    return segs, trims


def past_corners(data):
    """R0 (Task 83, 2026-12-24): a WARNING for each corner that a line runs past by more than TEE_MAX. The outline is read up to the corner, so the
    top is checked whole, and the corner like any other."""
    out, corners = [], []
    for t in data.get("tees", []):
        near = next((c for c in corners if dist(c[0]["at"], t["at"]) <= JOIN_TOL), None)
        near.append(t) if near else corners.append([t])
    for c in corners:
        far = sorted((t for t in c if t["beyond"] > TEE_MAX), key=lambda t: -t["beyond"])
        if not far:
            continue
        (x, y), tip, size = far[0]["at"], far[0]["tip"], least_most(far[-1]["beyond"], far[0]["beyond"])
        what, its, it = ("1 line runs", "its", "it") if len(far) == 1 else (f"{len(far)} lines run", "their", "them")
        out.append(Finding("R0", "WARNING", "drawing", f"{what} {size} past {its} corner", [
            f"At ({x:.1f}, {y:.1f}): " + " and ".join(f"{inch(t['beyond'], 32)} ({t['beyond']:.3f})" for t in far) + " past the corner. The outline is read "
            f"up to the corner, which is judged like any other. Trim {it} in the drawing."], at=((x + tip[0]) / 2, (y + tip[1]) / 2),
            email=mail("Drawing", f"{what} **{size}** past {its} corner: trim {it}")))
    return out


def tee_note(data, pieces):
    """R0 (Task 45): one NOTE for the lines drawn up to TEE_MAX past a corner and read up to the edges that meet them, or None."""
    by = {}
    for t in data.get("tees", []):
        by.setdefault(t["handle"], []).append(t)
    lines, first = [], None
    for h, ts in by.items():
        drawn = ts[0]["drawn"]
        read = drawn - sum(t["beyond"] for t in ts)
        ts = [t for t in ts if t["beyond"] <= TEE_MAX]        # one further past its corner has a WARNING of its own (past_corners)
        if not ts:
            continue
        first = first or ts[0]["at"]
        p, k = next(((p, k) for p in pieces for k, sd in enumerate(p.sides) if any(s.handle == h for s in sd.segs)), (None, None))
        if p is None:
            lines.append(f"An outline line runs {_and(list(dict.fromkeys(inch(t['beyond']) for t in ts)))} past the edge that meets it "
                         f"({inch(drawn)} as drawn): read up to that edge, {inch(read)}.")
            continue
        sd, n = p.sides[k], len(p.sides)
        meet = []
        for t in sorted(ts, key=lambda t: (t["at"][0], t["at"][1])):          # left to right
            nb = p.sides[(k - 1) % n] if dist(t["at"], sd.p0) <= dist(t["at"], sd.p1) else p.sides[(k + 1) % n]
            meet.append(nb.name)
        what = SAID.get(p.hangs, p.hangs) or ("splash" if p.kind == "splash" or p.tall else "top")
        lines.append(f"The {sd.name} runs {_and(list(dict.fromkeys(inch(t['beyond']) for t in ts)))} past the {join_names(meet)} "
                     f"({inch(drawn)} as drawn): the {what} is read between its edges, {inch(read)}.")
    if not lines:
        return None
    return Finding("R0", "NOTE", "drawing", lines[0] if len(lines) == 1 else f"{len(lines)} outline lines drawn past a corner, read up to it",
                   [] if len(lines) == 1 else lines, at=first)


def bridge_gaps(loops, blacks):
    """An outline that does not close in green/red/yellow is often closed by a short black piece (a corner arc, a stub).
    Find black paths of at most BRIDGE_MAX_SEGS segments that run from one open end to another. Returns a list of paths."""
    ends = []
    for chain, ok in loops:
        if not ok:
            ends += [chain[0].p0, chain[-1].p1]
    if len(ends) < 2:
        return []
    def at_end(pt, skip):
        return any(dist(pt, e) <= JOIN_TOL for e in ends if dist(e, skip) > JOIN_TOL)
    paths, used = [], set()
    for start in ends:
        frontier = [(start, [])]
        found = None
        for _ in range(BRIDGE_MAX_SEGS):
            nxt = []
            for pt, path in frontier:
                for s in blacks:
                    if s.handle in used or any(s is q for q in path):
                        continue
                    for a, b in ((s.p0, s.p1), (s.p1, s.p0)):
                        if dist(a, pt) <= JOIN_TOL:
                            np = path + [s]
                            if sum(x.length for x in np) > BRIDGE_MAX_LEN:
                                continue
                            if at_end(b, start):
                                found = found or np
                            nxt.append((b, np))
            if found:
                break
            frontier = nxt
        if found:
            used |= {s.handle for s in found}
            paths.append(found)
    return paths


def chain_polygon(chain):
    pts = []
    for s in chain:
        pts += s.points()[:-1]
    poly = Polygon(pts)
    return poly if poly.is_valid else poly.buffer(0)


def chain_ccw(chain):
    """True when a closed chain is travelled counter-clockwise (shoelace on its own vertices, in its own order)."""
    pts = []
    for s in chain:
        pts += s.points()[:-1]
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) > 0


def make_sides(chain, ccw):
    sides, cur = [], None
    for s in chain:
        if s.is_corner:
            cur = None
            continue
        d = unit(sub(s.p1, s.p0))
        if cur and cur.color == s.color:
            prev = unit(sub(cur.segs[-1].p1, cur.segs[-1].p0))
            if angle_between(prev, d) < 10:
                cur.segs.append(s)
                continue
        cur = Side(s.color, [s])
        sides.append(cur)
    # the loop may start in the middle of an edge: join last + first if they continue each other
    if len(sides) > 1 and sides[0].color == sides[-1].color and dist(sides[-1].p1, sides[0].p0) <= JOIN_TOL:
        a = unit(sub(sides[-1].segs[-1].p1, sides[-1].segs[-1].p0))
        b = unit(sub(sides[0].segs[0].p1, sides[0].segs[0].p0))
        if angle_between(a, b) < 10:
            sides[0].segs = sides[-1].segs + sides[0].segs
            sides.pop()
    for sd in sides:
        d = sd.direction
        sd.normal = (d[1], -d[0]) if ccw else (-d[1], d[0])
    return sides


def name_sides(piece):
    """Plain four-sided piece: front / back / left end / right end. Anything else: named by where it sits on the sheet."""
    big = [s for s in piece.sides if s.chord >= RETURN_MAX]
    b = piece.bbox
    piece.rect = not piece.part and len(big) == 4 and piece.poly.area / ((b[2] - b[0]) * (b[3] - b[1])) > 0.9
    for sd in piece.sides:
        nx, ny = sd.normal
        if piece.rect:
            # exploded view is drawn with the front of each top towards the bottom of the sheet
            sd.name = ("front" if ny < 0 else "back") if abs(ny) >= abs(nx) else ("right end" if nx > 0 else "left end")
        else:
            sd.name = (("bottom" if ny < 0 else "top") if abs(ny) >= abs(nx) else ("right" if nx > 0 else "left")) + " edge"


def continues_wall(sides, i):
    """True when side i carries straight on from a red side, meeting it at one point (no corner between):
    the edge runs along a wall, and the wall ends part-way along it."""
    sd, n = sides[i], len(sides)
    prev, nxt = sides[i - 1], sides[(i + 1) % n]
    if prev is not sd and prev.color == "red" and dist(prev.p1, sd.p0) <= JOIN_TOL and angle_between(prev.end_dir, sd.start_dir) < 10:
        return True
    return nxt is not sd and nxt.color == "red" and dist(sd.p1, nxt.p0) <= JOIN_TOL and angle_between(sd.end_dir, nxt.start_dir) < 10


def classify_sides(piece):
    """Red: wall. Green/yellow: return (polish where the wall ends), side (exposed end of a run) or front.

    A return is a polished side that carries straight on from a red side (shop rule, 2026-11-30: polished where the wall
    or panel ends, whatever its length), or any polished stretch shorter than RETURN_MAX, or a corner's radius (corner_arc, Task 84). It needs no
    cabinet line. The sides of a farmhouse sink's notch have their role already (farm_sinks).
    An exposed side is the end of a run: it turns an OUTSIDE corner off a longer front, and its other end runs to a wall, or to another such
    corner on a peninsula. How long that front is: all of it, through inside corners and little steps (run), not the one stretch beside the corner:
    the end of an L's short leg is an end (Task 84). A short end that touches the wall itself, behind a front that comes in at an angle (30 to 60
    degrees), is one too. Every other polished edge is a front.
    A yellow edge stands against an appliance (a range, a dishwasher): it is no front that a green edge hangs off, so on a small top between a
    wall and a range the green edge is the front, though the yellow one is longer (Task 82, 2026-12-24). A shorter yellow edge changes nothing:
    the end of a peninsula beside one is a front as before.
    piece.sides is in order around the outline, so neighbours in the list are neighbours on the stone."""
    ext = piece.poly.exterior
    sides, n = piece.sides, len(piece.sides)
    ccw = chain_ccw(piece.segs)
    for i, sd in enumerate(sides):
        sd.sure = True
        if sd.role == SINK_SIDE:
            continue
        if sd.color == "red":
            sd.role = "wall"
            continue
        if sd.color in (OPEN, SEAM):
            sd.role = "gap" if sd.color == OPEN else "seam"      # R0: the straight line that closes a gap, for the check
            continue                                             # only; an edge along a seam: no edge of the job (Task 71)
        if sd.color not in POLISHED:
            sd.role = "unmarked"          # an outline piece with no finish colour (black)
            continue
        if sd.chord < RETURN_MAX or continues_wall(sides, i) or corner_arc(sd):
            sd.role = "return"
            continue
        # what lies behind this edge, square to it (used for walls and for the sink cabinet)
        m, n_in = sd.middle, (-sd.normal[0], -sd.normal[1])
        ray = LineString([(m[0] + 0.05 * n_in[0], m[1] + 0.05 * n_in[1]), (m[0] + 600 * n_in[0], m[1] + 600 * n_in[1])])
        hit = ray.intersection(ext)
        pts = [g.coords[0] for g in getattr(hit, "geoms", [hit]) if not g.is_empty]
        if pts:
            q = min(pts, key=lambda c: dist(c, m))
            sd.depth_behind = dist(q, m)
            sd.behind = min((o for o in sides if o is not sd), key=lambda o: o.line.distance(Point(q)))

    def reach(i, step):
        """What edge i runs into at one end: a wall; a polished edge through an outside corner, by the whole run it belongs to (longer / shorter;
        angled: a longer one that comes in at 30 to 60 degrees; a longer yellow one beside a green edge: an appliance); or other. -> (which, that
        edge, how long its run is, whether the edge itself is the next one there)"""
        sd = sides[i]
        for k in range(1, n):
            j = (i + step * k) % n
            nb = sides[j]
            if nb.color in ("red", SEAM):            # at a seam the run carries on in the next piece, as into a wall
                return "wall", nb, 0.0, k == 1
            if nb.role == SINK_SIDE:                 # the notch of a farmhouse sink: the front goes on behind it
                return "other", nb, 0.0, k == 1
            if nb.chord < CONNECT_MAX and nb.chord < sd.chord:
                continue                                   # a return or a clipped corner: look past it
            t = signed_turn(sd.end_dir, nb.start_dir) if step == 1 else signed_turn(nb.end_dir, sd.start_dir)
            if (t > 0) == ccw and 30 <= abs(t) <= 120:
                run = [nb] if nb.color == "yellow" else run_from(sides, j, step, ccw)      # yellow makes no run
                long_ = sum(s.chord for s in run)
                if nb.chord <= sd.chord < long_ and counter_front(sd):
                    leg = nb.behind is not None and nb.behind.color == "red" and nb.depth_behind < sd.depth_behind - 1.0 \
                        and not carries_on(sides, sd, run[-1], step)
                    if not leg or nb.chord < LEG_MIN:
                        long_, sd.sure = nb.chord, not leg
                if abs(t) < 60:
                    return ("angled" if long_ > sd.chord and nb.color == "green" else "other"), nb, long_, k == 1
                return ("shorter" if long_ <= sd.chord else "appliance" if nb.color == "yellow" and sd.color == "green" else "longer"), nb, long_, k == 1
            return "other", nb, 0.0, k == 1
        return "none", None, 0.0, False

    for i, sd in enumerate(sides):
        if sd.role:
            continue
        ends = [reach(i, -1), reach(i, +1)]
        kinds = [e[0] for e in ends]
        behind_angle = "angled" in kinds and any(e[0] == "wall" and e[3] for e in ends)
        if behind_angle or "longer" in kinds and all(k in ("longer", "appliance", "wall") for k in kinds):
            sd.role = "side"
            piece.peninsula = piece.peninsula or "wall" not in kinds
            for kind, nb, long_, _ in ends:                # the front it hangs off is itself short: could be the other way round
                if kind == "longer" and long_ < RUN_DEPTH_MAX:
                    sd.sure = nb.sure = False
        else:
            sd.role = "front"
    for i, sd in enumerate(sides):
        sd.panel = sd.role == "front" and sd.color == "green" and any(steps_out(sides, i, step) for step in (-1, 1))


LEG_MIN = 12.0             # in, R1 (Task 84): the short leg of an L comes at least this far forward: a cabinet stands along it


def counter_front(sd):
    """A wall is a counter's depth behind the edge (RUN_DEPTH_MAX): it is that counter's front, also beside a notch (a knee space, a column) or where a
    cabinet stands forward, and there the front that goes on behind the corner does not make it an end (Task 84). The end of a narrow L's short leg
    can have its wall as near: then the wall behind the leg's own front is nearer still, that front is long enough for a cabinet (LEG_MIN; a shorter
    one leaves it open which of the two the edge is), and no other front goes on in the line of the end (carries_on)."""
    return sd.behind is not None and sd.behind.color == "red" and sd.depth_behind <= RUN_DEPTH_MAX


def carries_on(sides, sd, last, step):
    """Behind a run of edges reached from edge sd (`last` is its far end) the outline goes on in sd's own line: the run is a notch in one front."""
    at = next(k for k, s in enumerate(sides) if s is last)
    for k in range(1, len(sides)):
        nb = sides[(at + step * k) % len(sides)]
        if nb.chord >= CONNECT_MAX or nb.chord >= sd.chord:
            return nb is not sd and nb.color == "green" and dot(nb.normal, sd.normal) > 0.99 and abs(dot(sub(nb.middle, sd.middle), sd.normal)) <= PANEL_STEP
    return False


def curved(sd):
    """An edge that is not straight: an arc wider than a corner's radius is part of it."""
    return any(s.kind == "ARC" and s.r > CORNER_MAX_RADIUS and s.length - dist(s.p0, s.p1) > CURVE_BOW for s in sd.segs)


def flows(a, b):
    """Edge a runs on into edge b with no corner between them, and one of the two is curved: a front drawn as several arcs."""
    return (curved(a) or curved(b)) and dist(a.p1, b.p0) <= JOIN_TOL and angle_between(a.end_dir, b.start_dir) < 15


def run_from(sides, j, step, ccw):
    """The green edges that are one front with edge j, on from it one way round the outline (step 1 or -1): straight on, through inside corners (the
    other leg of an L), past little steps and clipped corners, across the notch of a farmhouse sink, and along a curve (Task 84)."""
    out, at, n = [sides[j]], j, len(sides)
    for k in range(1, n):
        nb = sides[(j + step * k) % n]
        if nb.color != "green":
            break
        if nb.role == SINK_SIDE or nb.chord < CONNECT_MAX and nb.chord < sides[at].chord:
            continue
        a, b = (sides[at], nb) if step == 1 else (nb, sides[at])
        t = signed_turn(a.direction, b.direction)
        if not (abs(t) < 15 or (t > 0) != ccw and 30 <= abs(t) <= 120 or flows(a, b)):
            break
        out.append(nb)
        at = (j + step * k) % n
    return out


CURVE_BOW = 0.02           # in: an arc that leaves its chord by less than this in length is as good as straight
PANEL_STEP, PANEL_LONG = 3.5, 12.0     # in, R1 (Task 84): a front that steps out this little round a panel at its end, whose own line is at most this long


def steps_out(sides, i, step):
    """Edge i is the last stretch of a front that steps out (PANEL_STEP at most) from a longer one beside it, which runs the same way."""
    sd, stepped = sides[i], False
    for k in range(1, len(sides)):
        nb = sides[(i + step * k) % len(sides)]
        if nb.chord <= PANEL_STEP and nb.chord < sd.chord:
            stepped = True
            continue
        return stepped and nb.color == "green" and nb.chord > sd.chord and dot(nb.normal, sd.normal) > 0.99 \
            and 0 < dot(sub(sd.middle, nb.middle), sd.normal) <= PANEL_STEP
    return False


CORNER_SWEEP = (25.0, 110.0)       # deg: an arc no wider than CORNER_MAX_RADIUS that turns this much is the radius of a corner


def corner_arc(sd):
    """The radius of a corner, 1" to 12" (a smaller one is no side at all: is_corner): it only turns from one edge into the next, so no overhang
    is asked of it (Task 84: a 2" and a 3" corner were edges of their own, "overhang not added")."""
    return bool(sd.segs) and all(s.kind == "ARC" and s.r <= CORNER_MAX_RADIUS for s in sd.segs) \
        and CORNER_SWEEP[0] <= sum(s.sweep for s in sd.segs) <= CORNER_SWEEP[1]


def corner_bit(sides, k):
    """Whether a side is only the corner between the two beside it: its radius, a short clipped bit, or anything under an inch."""
    s, a, b = sides[k], sides[k - 1], sides[(k + 1) % len(sides)]
    return s.chord < 1.0 or corner_arc(s) or s.chord < CONNECT_MAX and all(
        20 <= abs(signed_turn(u.direction, v.direction)) <= 70 for u, v in ((a, s), (s, b)))


FARM_WIDE, FARM_DEEP = (20.0, 42.0), (12.0, 22.0)      # in, R3: the notch in a front edge where a farmhouse sink stands
REVEAL_MOST = 1.0          # in: a black line this near inside the notch's edge is the sink's own edge ...
REVEAL_ALONG = 3.0, 0.25   # in, or this share of the side: ... when it runs along at least that much of it
SINK_SIDE = "sink"         # the role of a side of that notch: no front, no exposed end


def farm_sinks(piece, blacks):
    """R3 (Task 83, the shop, 2026-12-24: "good job on determining farm house sink"): a farmhouse sink stands in a notch of the front edge, of a top or
    of an island: three green sides with two inside corners, open to the front, FARM_WIDE wide and FARM_DEEP deep. Its sides are no front and no
    exposed end (role SINK_SIDE): no overhang is asked of them; its corners are judged like any other. The sink is not the shop's to cut, so
    nothing asks for a lip. blacks: the drawing's black lines, among them the sink's own edge (reveal_along).
    [dict(sides (an end, the back, the other end), wide, deep, reveal (per side (least, most) or None))]"""
    sides, ccw, out = piece.sides, chain_ccw(piece.segs), []
    big = [k for k in range(len(sides)) if not corner_bit(sides, k)]
    for n in range(len(big) if len(big) >= 5 else 0):
        ix = [big[(n + d) % len(big)] for d in range(5)]
        f1, a, b, c, f2 = five = [sides[k] for k in ix]
        if any(s.color != "green" for s in (a, b, c)) or any(s.color not in ("green", "magenta") for s in (f1, f2)):
            continue
        turns = [signed_turn(s.direction, t.direction) for s, t in zip(five, five[1:])]
        if not all(75 <= abs(q) <= 105 for q in turns) or [(q > 0) == ccw for q in turns] != [True, False, False, True]:
            continue
        wide, front = LineString([a.p0, a.p1]).distance(LineString([c.p0, c.p1])), f1.direction
        deep = abs(cross_off(b.middle, f1.p0, front))
        if not FARM_WIDE[0] <= wide <= FARM_WIDE[1] or not FARM_DEEP[0] <= deep <= FARM_DEEP[1] or abs(cross_off(f2.middle, f1.p0, front)) > 1.0:
            continue
        for k in range(ix[1], ix[3] + 1 if ix[3] >= ix[1] else ix[3] + 1 + len(sides)):
            sides[k % len(sides)].role = SINK_SIDE
        out.append(dict(sides=(a, b, c), wide=wide, deep=deep, reveal=[reveal_along(s, blacks) for s in (a, b, c)]))
    return out


def reveal_along(sd, blacks):
    """The reveal on one side of a farmhouse sink's notch (the shop, 2026-12-24: "distance between black and green line. It is called reveal"): how far
    into the stone the sink's own edge runs, the black line along it: (least, most), measured every 1/4" beside the side; None with no such line."""
    u, n_in, offs, run = sd.direction, (-sd.normal[0], -sd.normal[1]), [], 0.0
    for s in blacks:
        if s.kind != "LINE" or s.length < 0.5 or abs(dot(unit(sub(s.p1, s.p0)), u)) < 0.99:
            continue
        for q in resample([s.p0, s.p1], 0.25):
            if 0.0 <= dot(sub(q, sd.p0), u) <= sd.chord and dot(sub(q, sd.p0), n_in) > 0 and JOIN_TOL < (d := sd.line.distance(Point(q))) <= REVEAL_MOST:
                offs.append(d)
                run += 0.25
    return (min(offs), max(offs)) if offs and run >= min(REVEAL_ALONG[0], REVEAL_ALONG[1] * sd.chord) else None


def cross_off(pt, at, u):
    """How far a point lies off the line through `at` in direction `u`."""
    return (pt[0] - at[0]) * u[1] - (pt[1] - at[1]) * u[0]


def least_most(lo, hi):
    """'1/4"' or '1/4"–3/8"', the two as measured (span() writes the middle of two that lie close)."""
    return inch(lo) if inch(lo) == inch(hi) else f"{inch(lo)}–{inch(hi)}"


def farm_reveal(f):
    """'1/4"', '1/4"–3/8"': the reveal all round a farmhouse sink; None where the sink's own edge is not drawn."""
    known = [r for r in f["reveal"] if r]
    return least_most(min(r[0] for r in known), max(r[1] for r in known)) if known else None


def farm_words(f):
    """The ✓ row of a farmhouse sink. The reveal has no limit, as over any sink: it is said, never judged."""
    return f"farmhouse · opening {inch(f['wide'])} × {inch(f['deep'])} · reveal {farm_reveal(f) or 'not drawn'}"


def farm_sides(f):
    """The three sides of a farmhouse sink's notch, by where they are as drawn: [('left', side, its reveal), ('back', ...), ('right', ...)]."""
    a, b, c = f["sides"]
    k = 0 if abs(a.middle[0] - c.middle[0]) >= abs(a.middle[1] - c.middle[1]) else 1
    first, last = (("left", "right"), ("bottom", "top"))[k][::1 if a.middle[k] <= c.middle[k] else -1]
    return list(zip((first, "back", last), (a, b, c), f["reveal"]))


def close_outline(outline, blacks):
    """Chain the outline into loops, closing gaps with short black pieces where that works."""
    loops = build_loops(outline)
    bridged = bridge_gaps(loops, blacks)
    if bridged:
        loops = build_loops(outline + [s for path in bridged for s in path])
    return loops, bridged


def free_ends(loops):
    """The ends of the open chains that nothing else meets: [(point, chain index)]. An end at a T (on another line, or
    where two other lines end) is not free: the outline carries on there."""
    chains = [c for c, ok in loops if not ok]
    segs = [s for c, _ in loops for s in c]
    out = []
    for k, c in enumerate(chains):
        for pt, s in ((c[0].p0, c[0]), (c[-1].p1, c[-1])):
            if end_kind(pt, s, segs) == "free":
                out.append((pt, k))
    return out


def close_gaps(loops):
    """R0 (the shop, 2026-12-11: a kitchen open for 1 1/2" was read as one small "top", its sink cut-out): the free
    ends of the open chains, paired nearest first, each pair at most GAP_CLOSE_MAX apart, and kept only where every chain
    of a loop is joined at both ends. Returns the straight lines that close them, colour OPEN: no finish, nothing is
    judged on them (no polish, no radius, no installation gap)."""
    chains = [c for c, ok in loops if not ok]
    ends = free_ends(loops)
    pairs = sorted((dist(a[0], b[0]), i, j) for i, a in enumerate(ends) for j, b in enumerate(ends) if i < j
                   and dist(a[0], b[0]) <= GAP_CLOSE_MAX)
    used, links = set(), []
    for d, i, j in pairs:
        if i in used or j in used:
            continue
        k = ends[i][1]
        if k == ends[j][1]:                            # a chain closed on itself: a real shape, not a line and back
            gap = Seg("LINE", OUTLINE_LAYER, OPEN, "", ends[j][0], ends[i][0])
            if len(chains[k]) < 2 or chain_polygon(chains[k] + [gap]).area < 1.0:
                continue
        used |= {i, j}
        links.append((i, j))
    joined = {}                                        # chain -> how many of its ends are joined
    root = list(range(len(chains)))

    def find(x):
        while root[x] != x:
            x = root[x]
        return x
    for i, j in links:
        for e in (i, j):
            joined[ends[e][1]] = joined.get(ends[e][1], 0) + 1
        root[find(ends[i][1])] = find(ends[j][1])
    whole = {find(k) for k in range(len(chains))} - {find(k) for k in range(len(chains)) if joined.get(k, 0) < 2}
    keep = [(i, j) for i, j in links if find(ends[i][1]) in whole]
    return [Seg("LINE", OUTLINE_LAYER, OPEN, f"gap-{n}", ends[i][0], ends[j][0]) for n, (i, j) in enumerate(keep, 1)]


def still_open(loops):
    return any(not ok for _, ok in loops)


def in_loops(loops):
    """The handles of every line in a closed loop."""
    return {s.handle for c, ok in loops if ok for s in c}


def closed_up(outline, blacks):
    """The outline read (find_seams), and what is still open by GAP_CLOSE_MAX or less closed with a straight line for the check (2026-12-11).
    Returns (as find_seams, those lines)."""
    found = find_seams(outline, blacks)
    gaps = close_gaps(found[1]) if still_open(found[1]) else []
    if gaps:
        found = find_seams(outline + gaps, blacks)
        kept = [g for g in gaps if g.handle in in_loops(found[1])]
        if len(kept) < len(gaps):                # a line that closed nothing: left out
            found = find_seams(outline + kept, blacks)
        gaps = kept
    return found, gaps


def wrong_sides(loops, lines):
    """R0 (Task 83, 2026-12-24): one straight blue or black line from one open end of the outline to another is that side, drawn in the wrong color.
    Never a side of a box that only stands on the outline there, a sink's cabinet: at its ends other lines of its color go on."""
    ends, out = [q for q, _ in free_ends(loops)], []
    lines = [s for s in lines if s.color in ("blue", "black") and s.kind in ("LINE", "ARC")]
    for s in lines:
        at = {next((k for k, q in enumerate(ends) if dist(q, tip) <= JOIN_TOL), None) for tip in (s.p0, s.p1)}
        if s.kind != "LINE" or None in at or len(at) < 2:
            continue
        near = [[min(dist(tip, o.p0), dist(tip, o.p1)) <= BOX_NEAR for tip in (s.p0, s.p1)] for o in lines if o is not s and o.color == s.color]
        if not any(any(n) and not all(n) for n in near):      # the very same line drawn twice does not go on
            out.append(s)
    return out


def open_ends(loops):
    """R0: what is still open once the small gaps are closed: the free ends paired nearest first, at most OPEN_GAP_MAX
    apart ([dict(ends=(a, b), length)]), and the free ends left over ([dict(p)])."""
    ends = free_ends(loops)
    pairs = sorted((dist(a[0], b[0]), i, j) for i, a in enumerate(ends) for j, b in enumerate(ends) if i < j
                   and dist(a[0], b[0]) <= OPEN_GAP_MAX)
    used, out = set(), []
    for d, i, j in pairs:
        if i not in used and j not in used:
            used |= {i, j}
            out.append(dict(ends=(ends[i][0], ends[j][0]), length=d))
    return out, [dict(p=e[0]) for k, e in enumerate(ends) if k not in used]


# ----------------------------------------------------------------------------
# seams and loose stubs: lines that keep an outline from closing (2026-12-04)
# ----------------------------------------------------------------------------
def end_kind(pt, seg, segs):
    """How one end of `seg` meets the rest of the outline: 'free' (nothing there), 'link' (one other end there: an
    ordinary corner of a chain), 'run' (two or more other ends there, and the line runs straight on from one of them:
    it is part of the outline that passes through) or 'joint' (a T: the outline passes through there without it,
    meeting at ends or in the middle of another line)."""
    others = [s for s in segs if s is not seg and (dist(s.p0, pt) <= JOIN_TOL or dist(s.p1, pt) <= JOIN_TOL)]
    if not others:
        on = any(s is not seg and LineString(s.points(0.05)).distance(Point(pt)) <= JOIN_TOL for s in segs)
        return "joint" if on else "free"
    if len(others) == 1:
        return "link"

    def away(s):                                 # the direction a segment leaves this point in
        return s.tangent(False) if dist(s.p0, pt) <= JOIN_TOL else (-s.tangent(True)[0], -s.tangent(True)[1])
    mine = away(seg)
    return "run" if any(abs(dot(mine, away(o))) > math.cos(math.radians(10)) for o in others) else "joint"


def stub_candidates(outline):
    """Outline lines under STUB_MAX with one free end, the other on the outline where it carries on without them."""
    out = []
    for s in outline:
        if s.kind == "LINE" and s.length < STUB_MAX:
            kinds = sorted((end_kind(s.p0, s, outline), end_kind(s.p1, s, outline)))
            if kinds in (["free", "joint"], ["free", "run"]):
                out.append(s)
    return out


def seam_candidates(outline):
    """Straight red lines that meet the outline in a T at one end at least (the outline passes straight on there, or
    turns, without them), the other end a T too or free. Candidates only: find_seams keeps those the outline closes
    without."""
    out = []
    for s in outline:
        if s.kind == "LINE" and s.color == "red":
            kinds = {end_kind(s.p0, s, outline), end_kind(s.p1, s, outline)}
            if "joint" in kinds and kinds <= {"joint", "free"}:
                out.append(s)
    return out


def seam_fits(s, polys):
    """A seam left out of the outline: its middle is inside a closed piece, each end is on that piece's outline or
    stops short of it (inside, at most SEAM_SHORT_MAX away), at least one end is on it, and the line does not run
    along the outline. Returns the seam as a dict, or None when the line is not a seam."""
    mid = Point((s.p0[0] + s.p1[0]) / 2, (s.p0[1] + s.p1[1]) / 2)
    home = [q for q in polys if q.buffer(-0.05).contains(mid)]
    if not home:
        return None
    poly = max(home, key=lambda q: q.area)
    ext = poly.exterior
    ends = []
    for a, b in ((s.p0, s.p1), (s.p1, s.p0)):
        d = ext.distance(Point(a))
        if d <= 2 * JOIN_TOL:
            ends.append(dict(p=a, short=0.0))
        elif poly.contains(Point(a)) and d <= SEAM_SHORT_MAX:
            u = unit(sub(a, b))                  # carry the line on past its end: how far to the outline that way
            ray = LineString([a, (a[0] + u[0] * 2 * SEAM_SHORT_MAX, a[1] + u[1] * 2 * SEAM_SHORT_MAX)])
            hits = [Point(q).distance(Point(a)) for q in geom_points(ray.intersection(ext))] if ray.intersects(ext) else []
            ends.append(dict(p=a, short=min(hits) if hits else d))
        else:
            return None
    if all(e["short"] > 0 for e in ends):
        return None
    inner = [(s.p0[0] + (s.p1[0] - s.p0[0]) * k / 20, s.p0[1] + (s.p1[1] - s.p0[1]) * k / 20) for k in range(2, 19)]
    if any(ext.distance(Point(q)) <= 0.05 for q in inner):
        return None                              # runs along the outline: an edge, not a seam
    return dict(seg=s, ends=ends, length=s.length)


def joints(segs):
    """The places where the ends of outline lines meet: ([dict(ends=[(line, end)], on=[the lines that pass there])],
    {(line, end): its place}). An end that meets no other end belongs to a corner or a line within SEAM_PAST of it."""
    places, of = [], {}
    for i, s in enumerate(segs):
        for e, pt in enumerate((s.p0, s.p1)):
            n = next((n for n in places if dist(n["p"], pt) <= JOIN_TOL), None)
            if n is None:
                n = dict(p=pt, ends=[], on=[])
                places.append(n)
            n["ends"].append((i, e))
            of[(i, e)] = n
    lines = np.array([LineString(s.points(0.05)) for s in segs], dtype=object)
    for n in places:
        alone = len(n["ends"]) == 1
        reach = SEAM_PAST if alone else JOIN_TOL
        if alone:                                # drawn just past a corner, or just short of it
            near = min((q for q in places if q is not n and len(q["ends"]) >= 2 and dist(q["p"], n["p"]) <= SEAM_PAST
                        and all(i != n["ends"][0][0] for i, _ in q["ends"])), key=lambda q: dist(q["p"], n["p"]), default=None)
            if near is not None:
                near["ends"].append(n["ends"][0])
                of[n["ends"][0]] = near
                n["ends"] = []
                continue
        mine = {i for i, _ in n["ends"]}
        d = shapely.distance(lines, Point(n["p"]))
        hits = sorted((float(d[j]), j) for j in range(len(segs)) if j not in mine and d[j] <= reach)
        n["on"] = [j for _, j in (hits[:1] if alone else hits)]
    return [n for n in places if n["ends"]], of


def seam_across(s, polys):
    """A red line left out of the outline, with the closed outlines the rest makes: a seam when it lies across the stone
    of the piece round its middle (the piece less the cut-outs and windows drawn in it). Each end lies on that stone's
    edge (within 2 x JOIN_TOL, or up to SEAM_PAST past it) or stops short of it inside (SEAM_SHORT_MAX at most), one of
    them at least is on it, and it does not run along an edge. Returns the seam as a dict, or None."""
    mid = Point((s.p0[0] + s.p1[0]) / 2, (s.p0[1] + s.p1[1]) / 2)
    home = [q for q in polys if q.buffer(-0.01).contains(mid)]
    if not home:
        return None
    whole = max(home, key=lambda q: q.area)
    holes = [q for q in polys if q is not whole and q.area < whole.area and whole.contains(q.representative_point())]
    stone = whole.difference(unary_union(holes)) if holes else whole
    if stone.intersection(LineString([s.p0, s.p1])).length < SEAM_MIN:
        return None
    edge, ends = stone.boundary, []
    for a, b in ((s.p0, s.p1), (s.p1, s.p0)):
        d = edge.distance(Point(a))
        inside = stone.contains(Point(a))
        if d <= 2 * JOIN_TOL or (d <= SEAM_PAST and not inside):
            ends.append(dict(p=a, short=0.0))
        elif inside and d <= SEAM_SHORT_MAX:
            u = unit(sub(a, b))
            ray = LineString([a, (a[0] + u[0] * 2 * SEAM_SHORT_MAX, a[1] + u[1] * 2 * SEAM_SHORT_MAX)])
            hits = [Point(q).distance(Point(a)) for q in geom_points(ray.intersection(edge))] if ray.intersects(edge) else []
            ends.append(dict(p=a, short=min(hits) if hits else d))
        else:
            return None
    if all(e["short"] > 0 for e in ends):
        return None
    inner = [(s.p0[0] + (s.p1[0] - s.p0[0]) * k / 20, s.p0[1] + (s.p1[1] - s.p0[1]) * k / 20) for k in range(5, 16)]
    if any(edge.distance(Point(q)) <= 0.05 for q in inner):
        return None                              # runs along an edge: not a seam
    return dict(seg=s, ends=ends, length=s.length)


def seams_at_joints(outline, blacks):
    """Task 71: the seams of an outline that does not close, told by its joints. In an outline every place joins two
    line ends; at a seam's end a third line meets there, or the seam's end lies on a line. The red lines are left out one
    by one until no place joins more than two, in every way that leaves no end open; a way counts when what is left closes
    and every line left out is a seam (seam_across), and of several the one that leaves out the least. So the line that
    carries straight on from an edge (a seam below the inside corner of a splash) and one between two windows are found
    too. Returns the seams (dicts) of every group of lines where that works."""
    places, of = joints(outline)
    root = list(range(len(outline)))

    def find(x):
        while root[x] != x:
            root[x] = root[root[x]]
            x = root[x]
        return x
    for n in places:
        ids = [i for i, _ in n["ends"]] + n["on"]
        for j in ids[1:]:
            root[find(j)] = find(ids[0])
    start = {id(n): len(n["ends"]) + 2 * len(n["on"]) for n in places}
    red = {i for i, s in enumerate(outline) if s.kind == "LINE" and s.color == "red" and s.length >= SEAM_MIN}
    out = []
    for g in sorted({find(i) for i in range(len(outline))}):
        crowded = [n for n in places if find(n["ends"][0][0]) == g and start[id(n)] > 2]
        if not crowded or len(crowded) > SEAM_JOINTS:
            continue
        ways, seen = [], set()

        def leave(gone, count, crowded=crowded, ways=ways, seen=seen):
            n = next((n for n in crowded if count[id(n)] > 2), None)
            if n is None:
                ways.append(gone)
                return
            for i, _ in n["ends"]:
                if i not in red or i in gone or len(seen) >= SEAM_TRIES:
                    continue
                a, b = id(of[(i, 0)]), id(of[(i, 1)])
                left = dict(count)
                left[a] -= 1
                left[b] -= 1
                nxt = gone | {i}
                if left[a] == 1 or left[b] == 1 or nxt in seen:        # an edge: without it another line ends in the open
                    continue
                seen.add(nxt)
                leave(nxt, left)
        leave(frozenset(), start)
        good = []
        for gone in ways:
            loops, _ = close_outline([s for i, s in enumerate(outline) if find(i) == g and i not in gone], blacks)
            if gone and all(ok for _, ok in loops):
                polys = [chain_polygon(c) for c, _ in loops]
                found = [seam_across(outline[i], polys) for i in sorted(gone)]
                if all(found):
                    good.append((round(sum(x["length"] for x in found), 6), sorted(gone), found))
        if good:
            out += min(good, key=lambda w: (w[0], w[1]))[2]
    return out


def find_seams(outline, blacks):
    """When the outline does not close: leave out the loose stubs and the seams it closes without (seams_left_out), and
    when it still does not close, the seams its joints tell (seams_at_joints, Task 71), as long as that closes more of
    it. Returns (outline, loops, bridged, seams, stubs)."""
    loops, bridged = close_outline(outline, blacks)
    if all(ok for _, ok in loops):
        return outline, loops, bridged, [], []
    best = seams_left_out(outline, blacks, loops, bridged)
    stubs = stub_candidates(outline)
    for loose in ([], stubs) if stubs else ([],):
        if all(ok for _, ok in best[1]):
            break
        base = [s for s in outline if not any(s is t for t in loose)]
        seams = seams_at_joints(base, blacks)
        if not seams:
            continue
        rest = [s for s in base if not any(s is x["seg"] for x in seams)]
        loops2, bridged2 = close_outline(rest, blacks)
        if sum(not ok for _, ok in loops2) < sum(not ok for _, ok in best[1]):
            best = rest, loops2, bridged2, seams, [dict(seg=t) for t in loose]
    return best


def seams_left_out(outline, blacks, loops, bridged):
    """The loose stubs and the seams that meet the outline in a T without carrying on from an edge (2026-12-04): all of
    them left out at once, those that turn out not to be seams put back. Returns as find_seams."""
    stubs = stub_candidates(outline)
    rest = [s for s in outline if not any(s is t for t in stubs)]
    cands = seam_candidates(rest)
    for _ in range(2):                           # a candidate that turns out not to be a seam goes back in, once
        if not cands and not stubs:
            break
        trial = [s for s in rest if not any(s is c for c in cands)]
        loops2, bridged2 = close_outline(trial, blacks)
        polys = [chain_polygon(c) for c, ok in loops2 if ok]
        seams = [x for x in (seam_fits(c, polys) for c in cands) if x]
        kept = [t for t in stubs if any(q.exterior.distance(Point(e)) <= JOIN_TOL for q in polys for e in (t.p0, t.p1))]
        if len(seams) == len(cands) and len(kept) == len(stubs):
            return trial, loops2, bridged2, seams, [dict(seg=t) for t in stubs]
        cands, stubs = [x["seg"] for x in seams], kept
        rest = [s for s in outline if not any(s is t for t in stubs)]
    return outline, loops, bridged, [], []


def green_between(loops, bridged):
    """A black piece that closes an outline between two green edges is read as green: polish, and a black arc there is
    the corner's radius (the shop, 2026-12-07: "agent can just disregard that green lines are interrupted with black.
    We adjust it manually later."). Its segments in the closed loops are replaced by green copies; the drawing keeps
    them black. Returns the bridged paths read as green."""
    handles = {s.handle for path in bridged for s in path}
    greened = set()
    for chain, ok in loops:
        n = len(chain)
        if not ok or n < 3:
            continue
        for i in range(n):
            if chain[i].handle not in handles or chain[i - 1].handle in handles:
                continue                         # not the start of a run of black pieces
            j = i
            while chain[j % n].handle in handles and j - i < n:
                j += 1
            if chain[i - 1].color == "green" and chain[j % n].color == "green":
                for k in range(i, j):
                    chain[k % n] = replace(chain[k % n], color="green")
                    greened.add(chain[k % n].handle)
    return [path for path in bridged if all(s.handle in greened for s in path)]


def cutout_kind(colors, size=None):
    """A loop drawn inside a top: a red one is a cooktop (the shop, 2026-12-04: "red cut out is always most of the time
    cook top") when it is COOKTOP_MIN or more on its longer side, else a drop-in sink (2026-12-09: "It is a bar sink.
    Cook top are always bigger"); a green one is an undermount sink."""
    if colors == ["red"]:
        if size is not None and max(size) <= OUTLET_MAX:
            return "outlet"                    # an outlet or switch box (the shop, 2026-12-11): never a sink
        return "cooktop" if size is None or max(size) >= COOKTOP_MIN else "drop-in"
    return "sink" if "green" in colors else "cut-out"


CUTOUT_NAME = {"cooktop": "cooktop cut-out", "drop-in": "drop-in sink cut-out", "sink": "cut-out drawn on site",
               "cut-out": "cut-out drawn on site", "outlet": "outlet cut-out"}                                     # R6
CUTOUT_LABEL = {"cooktop": "cooktop cut-out", "drop-in": "drop-in sink cut-out", "sink": "sink cut-out", "cut-out": "cut-out",
                "outlet": "outlet cut-out"}                                                                         # R3s, seams
RED_CUTOUTS = ("cooktop", "drop-in", "outlet")     # unpolished cut-outs: never a radius (the shop, 2026-12-09)


def loose_outline(chain, poly):
    """A closed black outline outside every piece (R0, 2026-12-10): not stone, listed with its size. long / short are
    the sides of the smallest rectangle round it, dir the direction of the long side; rect: a plain rectangle."""
    mrr = poly.minimum_rotated_rectangle
    q = list(mrr.exterior.coords)[:4]
    e1, e2 = dist(q[0], q[1]), dist(q[1], q[2])
    return dict(segs=chain, poly=poly, long=max(e1, e2), short=min(e1, e2),
                dir=unit(sub(q[1], q[0])) if e1 >= e2 else unit(sub(q[2], q[1])),
                rect=poly.area >= 0.97 * mrr.area, what=None, dims=[])


def longest_side(poly) -> float:
    """The longer side of a box, however it is turned."""
    q = list(poly.minimum_rotated_rectangle.exterior.coords)
    return max(dist(q[0], q[1]), dist(q[1], q[2]))


STRAY_MOST = 6.0           # in, R0 (Task 84): a line or two, this long in all, that close nothing beside outlines that all do: left over in the drawing
INNER_MIN = 12.0           # in, R0 (Task 84): a green line this long or longer that leaves an edge and runs across a top is no edge of it


def line_across(outline, blacks):
    """R0 (Task 84): a green line that runs across a top, from an edge to nowhere or to the other edge: the line of the wall or the cabinet under the
    top, in the wrong color (a counter that runs out over a half wall: its outline "did not close", so the top was not checked and its sink cut-out
    was read as a top). Told by the outline: with the line it does not close, without it everything does, round the line. (the lines, what
    find_seams gives without them) or ([], None)."""
    kinds = {id(s): {end_kind(q, s, outline) for q in (s.p0, s.p1)} for s in outline if s.kind == "LINE" and s.color == "green" and s.length >= INNER_MIN}
    some = [s for s in outline if "joint" in kinds.get(id(s), ()) and kinds[id(s)] <= {"joint", "free"}]
    for n in (1, 2) if len(some) <= 8 else ():
        for left in itertools.combinations(some, n):
            found = find_seams([s for s in outline if not any(s is x for x in left)], blacks)
            polys = [] if still_open(found[1]) else [chain_polygon(c) for c, _ in found[1]]
            if polys and all(any(q.contains(Point(s.mid)) for q in polys) for s in left):
                return list(left), found
    return [], None


def left_over(loops):
    """R0 (Task 84): a loose line or two beside outlines that all close, STRAY_MOST long in all: left over in the drawing, no outline that does not
    close. The open chains, or none."""
    chains = [c for c, ok in loops if not ok]
    few = 0 < sum(len(c) for c in chains) <= 2 and sum(s.length for c in chains for s in c) <= STRAY_MOST
    return chains if few and len(chains) < len(loops) else []


def sink_edges_blue(segs):
    """R3 (Task 84): a closed blue box inside another one of a sink cabinet's size is the sink's own outer edge, not a second cabinet (both sinks of a
    kitchen "did not fit between the panels", measured against themselves). The handles of its lines: read as black, the color such an edge has in
    every other drawing."""
    boxes = [(c, chain_polygon(c)) for c, ok in build_loops([s for s in segs if s.color == "blue" and s.kind == "LINE"]) if ok and len(c) >= 3]
    return {s.handle for c, b in boxes if any(d is not c and longest_side(q) <= SINK_CABINET_MOST and q.area > 1.05 * b.area and q.buffer(0.05).contains(b)
                                              for d, q in boxes) for s in c}


def build_pieces(data):
    edges = sink_edges_blue([s for s in data["segs"] if s.layer == OUTLINE_LAYER])
    if edges:
        data["segs"] = [replace(s, color="black") if s.handle in edges else s for s in data["segs"]]
    ext = [s for s in data["segs"] if s.layer == OUTLINE_LAYER]
    outline = [s for s in ext if s.color in OUTLINE_COLORS and s.kind != "CIRCLE"]
    circles = [s for s in ext if s.color in OUTLINE_COLORS and s.kind == "CIRCLE"]
    blacks0 = [s for s in ext if s.color == "black" and s.kind in ("LINE", "ARC")]
    outline, data["tees"] = trim_tees(outline)    # R0: a line drawn past a corner, read up to the edge that ends on it
    found, gaps, wrong = find_seams(outline, blacks0), [], []
    if still_open(found[1]):                     # what does not close by itself, each where it closes the outline and not else (Task 83):
        longer, past = trim_tees(outline, PAST_MAX)                          # lines that run further past their corner
        inside = in_loops(closed_up(longer, blacks0)[0][1]) if past else ()
        if past := [t for t in past if t["handle"] in inside]:
            outline, data["tees"] = longer, data["tees"] + past
        wrong = wrong_sides(find_seams(outline, blacks0)[1], ext)            # a side drawn blue or black
        if wrong:
            as_drawn, handles = {s.handle: s for s in wrong}, {s.handle for s in wrong}
            blacks1 = [s for s in blacks0 if s.handle not in handles]
            sides = [Seg("LINE", s.layer, "black", s.handle, s.p0, s.p1) for s in wrong]
            inside = in_loops(closed_up(outline + sides, blacks1)[0][1])
            sides = [s for s in sides if s.handle in inside]
            wrong = [as_drawn[s.handle] for s in sides]
            outline, blacks0 = outline + sides, [s for s in blacks0 if all(s.handle != w.handle for w in wrong)]
        found, gaps = closed_up(outline, blacks0)                            # an outline open by 2" or less, closed for the check (2026-12-11)
    data["across"] = []
    if still_open(found[1]):                     # a green line across a top is no edge of it (Task 84), but the line of what stands under it
        data["across"], without = line_across(found[0], blacks0)
        found = without or found
        ext = ext + [Seg("LINE", s.layer, "black", s.handle, s.p0, s.p1) for s in data["across"]]
    outline, loops, data["bridged"], data["seams"], data["stubs"] = found
    data["strays"] = left_over(loops)
    loops = [(c, ok) for c, ok in loops if not any(c is x for x in data["strays"])]
    data["wrong_sides"] = [dict(handle=s.handle, color=s.color, length=s.length, at=s.mid) for s in wrong]
    wrong = {s.handle for s in wrong}
    data["gaps"] = sorted((dict(seg=g, length=g.length, piece=None, place="") for g in gaps), key=lambda g: -g["length"])
    data["greened"] = green_between(loops, data["bridged"])
    open_chains = [c for c, ok in loops if not ok]
    data["opens"], data["loose_ends"] = open_ends(loops)
    closed = [(c, chain_polygon(c)) for c, ok in loops if ok]

    # a closed loop drawn inside another one is a cut-out of that piece, not a piece
    parent = {}
    for i, (_, pa) in enumerate(closed):
        inside = [j for j, (_, pb) in enumerate(closed) if j != i and pb.area > pa.area and pb.contains(pa.representative_point())]
        if inside:
            parent[i] = min(inside, key=lambda j: closed[j][1].area)
    # a red loop in a sink box, or inside an outline that does not close, is a cut-out of that outline, never a piece
    # (the shop, 2026-12-11): the cut-out of a kitchen left open by 1 1/2" had been read as a top
    boxes = [chain_polygon(c) for c, ok in build_loops([s for s in ext if s.color == "blue" and s.kind == "LINE"]) if ok and len(c) >= 3]
    hulls = [chain_polygon(c) for c in open_chains if len(c) >= 3]
    data["orphans"] = []
    for i, (chain, poly) in enumerate(closed):
        if i in parent or {s.color for s in chain} != {"red"}:
            continue
        pt = poly.representative_point()
        around = [b for b in boxes if b.area > poly.area and b.buffer(0.5).contains(poly)]
        size = loop_size(poly, chain, (1.0, 0.0))
        if around or any(h.area > poly.area and h.contains(pt) for h in hulls):
            kind = cutout_kind(["red"], size)
            sink = any(longest_side(b) <= SINK_CABINET_MOST for b in around)
            data["orphans"].append(dict(segs=chain, poly=poly, colors=["red"], size=size,
                                        kind="drop-in" if sink and kind == "cooktop" else kind))
        elif max(size) <= OUTLET_MAX:            # an outlet is never a piece (Task 45), also with no piece round it
            data["orphans"].append(dict(segs=chain, poly=poly, colors=["red"], size=size, kind="outlet", alone=True))
    orphans = {id(o["segs"]) for o in data["orphans"]}
    pieces, index = [], {}
    for i, (chain, poly) in enumerate(closed):
        if i not in parent and id(chain) not in orphans:
            index[i] = Piece(chain, poly, make_sides(chain, chain_ccw(chain)))
            pieces.append(index[i])
    for i, j in parent.items():
        while j in parent:
            j = parent[j]
        if j not in index:                       # inside a cut-out of an open outline: left with it
            continue
        colors = sorted({s.color for s in closed[i][0]})
        size = loop_size(closed[i][1], closed[i][0], (1.0, 0.0))
        index[j].inner_loops.append(dict(segs=closed[i][0], poly=closed[i][1], colors=colors, kind=cutout_kind(colors, size),
                                         how="size"))

    def owner(pt):
        for p in pieces:
            if p.poly.contains(Point(pt)):
                return p
        return None

    def nearest(pt, reach):
        if not pieces:
            return None
        d, p = min(((p.poly.exterior.distance(Point(pt)), p) for p in pieces), key=lambda t: t[0])
        return p if d <= reach else None

    for c in circles:
        p = owner(c.center)
        if p:
            p.holes.append(c)

    # ---- black linework on the outline layer (minus any black piece that now closes an outline)
    bridged = {s.handle for path in data["bridged"] for s in path}
    blacks = [s for s in ext if s.color == "black" and s.kind in ("LINE", "ARC") and s.handle not in bridged | wrong]
    box_handles = set()
    data["loose"] = []
    for chain, ok in build_loops([s for s in blacks if s.kind == "LINE"]):
        if ok and len(chain) >= 3:
            box = chain_polygon(chain)
            p = owner(box.representative_point().coords[0])
            if p and (box.area >= CABINET_OUTLINE_SHARE * p.poly.area or longest_side(box) > SINK_CABINET_MOST):
                continue                            # fills most of the top, or too long for a sink's: the cabinet outline, so plain cabinet lines
            box_handles |= {s.handle for s in chain}
            if p:
                p.black_boxes.append(chain)
            elif all(q.poly.intersection(box).area < 0.05 * box.area for q in pieces):
                data["loose"].append(loose_outline(chain, box))     # R0: a black outline that is not a piece (2026-12-10)
    crosses = [pt["p"] for pt in data["points"]] + [s.center for s in data["segs"] if s.kind == "CIRCLE"]
    data["wall_blacks"] = [s for s in blacks if s.handle not in box_handles]      # where a wall further out is looked for (R4)
    for s in blacks:
        if s.handle in box_handles:
            continue
        # 11 samples along a line: a cabinet line drawn from edge to edge touches the outline at both ends, but lies inside
        samples = s.points(0.25) if s.kind == "ARC" else [(s.p0[0] + (s.p1[0] - s.p0[0]) * k / 10, s.p0[1] + (s.p1[1] - s.p0[1]) * k / 10) for k in range(11)]
        p = owner(s.mid) or nearest(s.mid, 1.5)
        if not p:
            continue
        inside = sum(p.poly.buffer(-0.01).contains(Point(q)) for q in samples) / len(samples)
        away = [p.poly.exterior.distance(Point(q)) for q in samples]
        if s.kind == "LINE" and any(min(dist(s.p0, m), dist(s.p1, m)) <= JOIN_TOL for m in crosses):
            p.centerlines.append(s)                 # starts on a cross / ends on a hole centre
        elif inside >= 0.5 and (s.kind != "LINE" or s.length >= MARK_MAX):
            if s.kind == "LINE":
                p.cabinet_lines.append(s)           # straight black line inside the piece
            else:
                p.cab_arcs.append(s)                # a bent one: it counts beside a curved edge (curve_line)
        elif max(away) <= 0.25:
            p.wall_lines.append(s)                  # black line hugging the outside of an edge = wall as measured
        elif s.length >= WALL_LINE_MIN and sum(a <= 0.25 for a in away) >= WALL_LINE_SHARE * len(away):
            p.wall_lines.append(s)                  # most of it hugs the edge, its end runs on past the corner (2026-12-12)
        elif min(away[0], away[-1]) <= 0.03 and (inside < 0.5 or s.length < MARK_MAX):
            p.marks.append(s)                       # short black line that only touches the outline = a mark
        elif s.kind == "LINE" and inside >= 0.99 and min(away) > 0.5:
            p.stubs.append(s)                       # a short bit of a cabinet line, inside the top (Task 83)

    for s in data["segs"]:
        if s.layer in ANNOTATION_LAYERS or s.kind == "CIRCLE":
            continue
        p = owner(s.mid)
        if not p:
            continue
        if s.layer == OUTLINE_LAYER and s.kind == "LINE" and s.color == "blue":
            if s.handle not in wrong:            # a side of the top drawn blue is no sink cabinet's
                p.sink_boxes.append(s)
        elif s.layer != OUTLINE_LAYER:
            p.cutouts.add(s.layer)

    # sink cabinet boxes: drawn blue, sometimes black. Either way a closed box inside a top.
    for chain, ok in build_loops([s for s in ext if s.color == "blue" and s.kind == "LINE"]):
        if ok and len(chain) >= 3:
            poly = chain_polygon(chain)
            p = owner(poly.representative_point().coords[0])
            if p and longest_side(poly) > SINK_CABINET_MOST:             # the cabinet's outline, drawn blue instead of black (Task 81)
                for s in chain:
                    q = owner(s.mid) or p                                # each line counts for the top it lies in
                    q.sink_boxes = [x for x in q.sink_boxes if x is not s]
                    q.cabinet_lines.append(s)
            elif p:
                p.sink_cabinets.append(dict(color="blue", poly=poly))
    lone_blues(pieces, ext)
    for p in pieces:
        # a closed black loop lying mostly inside a bigger box is the sink's outline (the other templater draws one; it
        # may cross a panel line when the sink is too far over), not a second cabinet: two cabinets do not overlap.
        # It is left to R3, which reads it as a line round the cut-out.
        polys = [c["poly"] for c in p.sink_cabinets] + [chain_polygon(c) for c in p.black_boxes]
        keep = []
        for chain in p.black_boxes:
            box = chain_polygon(chain)
            if not any(q.area > box.area and q.intersection(box).area >= 0.5 * box.area for q in polys):
                keep.append(chain)
        p.black_boxes = keep
        for chain in p.black_boxes:
            p.sink_cabinets.append(dict(color="black", poly=chain_polygon(chain)))
    drop_in_sinks(pieces)
    for p in pieces:
        # a box with a red cut-out (a cooktop) inside, and no sink, is the cooktop's cabinet, not a sink cabinet (2026-12-04);
        # a box with a drop-in sink (a small red cut-out) is a sink cabinet (2026-12-09)
        for cab in p.sink_cabinets:
            inside = {lp["kind"] for lp in p.inner_loops if cab["poly"].buffer(0.5).contains(lp["poly"].representative_point())}
            cab["cooktop"] = "cooktop" in inside and not inside & {"sink", "drop-in"}

    for p in pieces:
        minx, miny, maxx, maxy = p.bbox
        w, h = maxx - minx, maxy - miny
        a, b = rect_sides(p.poly)                    # as it is cut: a strip drawn turned is a strip too (Task 84)
        p.thin = min(w, h) < 10 and max(w, h) / min(w, h) > 3 or a < 10 and b > 3 * a and p.poly.area > 0.97 * a * b
        # a piece with outlets is a splash (the shop, 2026-12-11: "If it is really small like here this is outlet cut out
        # in the backsplash"): outlets are only ever in a splash or a wall
        p.kind = "splash" if (p.thin or p.outlets) and plain_stone(p) else "top"     # what is mitered to a top: miter_joints, once the job is known
        p.horizontal = w >= h
        name_sides(p)
        p.farm = farm_sinks(p, [s for s in ext if s.color == "black"])           # first: its notch is no front and no end of one
        classify_sides(p)
    small_splashes(pieces)
    for p in pieces:
        turned_names(p)
    sink_lines(data, pieces)
    for g in data["gaps"]:
        g["piece"], g["side"], g["place"] = gap_place(pieces, g["seg"])
        g["end"] = open_at_overhang_end(g)
        g["stops"] = None if g["end"] else stops_short(g)
    return pieces, open_chains


def lone_blues(pieces, lines):
    """R1 (Task 84): one straight blue line, BLUE_LINE long or longer, that stands on its own inside a top is a cabinet line in the wrong color: no
    side of a box, closed or open (a sink's cabinet), so no other blue line begins or ends where it does."""
    blues = [s for s in lines if s.color == "blue" and s.kind == "LINE"]
    for s in blues:
        if s.length >= BLUE_LINE and not any(o is not s and min(dist(a, b) for a in (s.p0, s.p1) for b in (o.p0, o.p1)) <= BOX_NEAR for o in blues):
            p = next((p for p in pieces if any(x is s for x in p.sink_boxes)), None)
            if p is not None:
                p.blues.append(s)


BLUE_LINE = 12.0           # in
SMALL_SPLASH = 1 / 8       # in, R9 (Task 84): a small piece this near the height of a splash of the drawing is a piece of splash too ...
SMALL_SPLASH_MOST = 26.0   # in: ... when it is no longer than this


def rect_sides(poly):
    """(the shorter, the longer) side of the smallest rectangle round a shape, however it is turned."""
    q = list(poly.minimum_rotated_rectangle.exterior.coords)
    return tuple(sorted((dist(q[0], q[1]), dist(q[1], q[2])))) if len(q) >= 4 else (0.0, 0.0)


def plain_stone(p):
    """Nothing of a top's is drawn in the piece: no cabinet line, no box, no cut-out but an outlet's."""
    return not (p.cabinet_lines or p.sink_boxes or p.cutouts or p.black_boxes or p.sink_cabinets or any(lp["kind"] != "outlet" for lp in p.inner_loops))


def splash_heights(pieces):
    """How tall the drawing's strips of splash are."""
    return [rect_sides(p.poly)[0] for p in pieces if p.kind == "splash" and p.thin]


def splash_high(size, heights):
    """Whether one of a small piece's two sides is as tall as a splash of the drawing."""
    return any(abs(s - h) <= SMALL_SPLASH for h in heights for s in size)


def small_splashes(pieces):
    """R9 (Task 84): a short piece of splash is not three times as long as it is tall, so its shape does not tell (13 1/8" x 5" and 5 3/4" x 5" beside
    four 5" splashes were tops: "overhang not added", "no radius"). Its height does: a plain rectangle, one side of it as tall as another splash of the
    drawing, nothing of a top's in it, and all its edges red or green."""
    heights = splash_heights(pieces)
    for p in pieces:
        if p.kind == "top" and plain_stone(p) and len([s for s in p.sides if s.chord >= STUB_MAX]) == 4 and all(s.color in ("green", "red") for s in p.sides):
            a, b = rect_sides(p.poly)
            if p.poly.area > 0.97 * a * b and b <= SMALL_SPLASH_MOST and splash_high((a, b), heights):
                p.kind = "splash"


AS_DRAWN = {"front": "bottom edge", "back": "top edge", "left end": "left edge", "right end": "right edge"}


def turned_names(p):
    """The names of a four-sided top's edges: "front" is the one towards the bottom of the sheet. Where that one is a wall, "front" would name the
    wall and "back" the front (Task 84): then its edges are named by where they are as drawn, like those of any other shape. Not an island's (no
    wall, so no front to be wrong about), and only for a top with a cabinet line or a sink cabinet: a piece of a tall splash has its own names.
    Asked again once the overhangs have told which edge of a small top is its front (tell_front)."""
    if p.turned:
        p.turned = False
        for s in p.sides:
            s.name = next((k for k, v in AS_DRAWN.items() if v == s.name), s.name)
    low = [s for s in p.sides if s.name == "front" and s.chord >= RETURN_MAX]
    if p.kind != "top" or not p.rect or not low or not (p.cabinet_lines or p.sink_cabinets) or all(s.color != "red" for s in p.sides):
        return
    if all(s.color in POLISHED and s.role in ("front", SINK_SIDE) for s in low):
        return
    p.turned = True
    for s in p.sides:
        s.name = AS_DRAWN.get(s.name, s.name)


def drop_in_sinks(pieces):
    """R3 (the shop, 2026-12-11: "If the sink cut out is red then it is a drop sink"): a red cut-out the size of a cooktop
    is the drop-in sink when it lies in a blue sink box and the drawing has no other sink (no other cut-out, no empty
    box). Elsewhere a red cut-out 21" or more is still the cooktop: one in a black box (the cooktop's cabinet, 2026-12-04);
    a kitchen's cooktop drawn in a blue box, its sink green in another box; an island's cooktop with a centre line
    through it, as a sink has (a centre line does not tell them apart)."""
    def sink_places(skip):
        n = sum(1 for p in pieces for lp in p.inner_loops if lp is not skip and lp["kind"] in ("sink", "drop-in"))
        n += sum(1 for p in pieces if p.cutouts)
        n += sum(1 for p in pieces for c in p.sink_cabinets if not any(              # an empty box: an EMG sink
            c["poly"].buffer(0.5).contains(lp["poly"].representative_point()) for lp in p.inner_loops))
        return n
    for p in pieces:
        for lp in p.inner_loops:
            if lp["kind"] != "cooktop":
                continue
            blue = [c for c in p.sink_cabinets if c["color"] == "blue"]
            if any(c["poly"].buffer(0.5).contains(lp["poly"].representative_point()) for c in blue) and not sink_places(lp):
                lp.update(kind="drop-in", how="sink box")


def back_to_wall(p, lp):
    """How far the back of a cut-out is from the wall (the red edge) behind it, measured as R3w does (setback_side); None
    with no wall behind it."""
    front = front_for(p, lp["poly"])
    if front is None:
        return None
    n_in = (-front.normal[0], -front.normal[1])
    got = setback_side(p, lp["poly"], straight_parts(lp["segs"]), n_in, (n_in[1], -n_in[0]), +1, [(sd, sd.line) for sd in p.sides],
                       lambda sd: sd.color == "red")
    return got["min"] if got and got["edge"].color == "red" else None


def green_boxes(pieces):
    """R3 (2026-12-23): a green box, straight lines only, less than GREEN_BOX_WALL from the wall behind it is not a sink
    cut-out: it is the sink cabinet, which the templater drew in the wrong color. It is read as the cabinet (rule_sinks asks
    him), so nothing judges it as a cut-out: no lip, no distance to the wall (R3w), no radius (R6)."""
    for p in pieces:
        for lp in [lp for lp in p.inner_loops if p.kind == "top" and lp["colors"] == ["green"] and all(s.kind == "LINE" for s in lp["segs"])]:
            if max(loop_size(lp["poly"], lp["segs"], (1.0, 0.0))) <= OUTLET_MAX:       # too small for a cabinet
                continue
            wall = back_to_wall(p, lp)
            if wall is not None and wall < GREEN_BOX_WALL:
                p.inner_loops.remove(lp)
                p.sink_cabinets.append(dict(color="green", poly=lp["poly"], cooktop=False, segs=lp["segs"], wall=wall))


def gap_place(pieces, gap):
    """Where a gap closed for the check is (R0): (piece, the edge beside it, 'at the left end of the bottom edge (green,
    63 1/8")'). The edge is the one the gap ends square to, else the longer one beside it."""
    for p in pieces:
        for k, g in enumerate(p.sides):
            if not any(s.handle == gap.handle for s in g.segs):
                continue
            n = len(p.sides)
            nbs = [sd for sd in (p.sides[k - 1], p.sides[(k + 1) % n]) if sd is not g]
            if not nbs:
                return p, None, "on its outline"
            sd = min(nbs, key=lambda x: (abs(dot(x.direction, g.direction)) > math.cos(math.radians(20)), -x.length))
            a, b = end_names(sd)
            end = a if dist(sd.p0, g.middle) <= dist(sd.p1, g.middle) else b
            return p, sd, f"at the {end} of the {sd.name} ({sd.color}, {inch(sd.length)})"
        for lp in p.inner_loops:
            if any(s.handle == gap.handle for s in lp["segs"]):
                return p, None, f"on the {CUTOUT_LABEL[lp['kind']]} drawn inside it"
    return None, None, ""


def open_at_overhang_end(g):
    """R0 (the shop, 2026-12-12, on a kitchen open for 1 1/2" at the end of its front: "[the templater] did not draw any line where the
    overhang is where it adhered to the cabinet panel ... the overhang should 1.5 (missing line) should be polished. So
    agent must ask that not closed line is supposed to be polished? Just ask, not saying something for sure"). A gap closed
    for the check is the end of an overhang when it runs from the end of a green front, about square to it (within
    OVERHANG_END_SQUARE), to the start of a red edge, and its far end lies on a cabinet line of the top (within 1/16"):
    the cabinet's panel ends there and the top runs past it. Returns {end: 'left end', edge: 'bottom edge'} or None."""
    p, front, seg = g["piece"], g["side"], g["seg"]
    if p is None or front is None or front.color != "green" or front.role != "front" or not p.cabinet_lines:
        return None
    k = next((k for k, sd in enumerate(p.sides) if any(x.handle == seg.handle for x in sd.segs)), None)
    if k is None:
        return None
    n = len(p.sides)
    other = next((sd for sd in (p.sides[k - 1], p.sides[(k + 1) % n]) if sd is not front), None)
    if other is None or other.color != "red":
        return None
    if abs(dot(unit((seg.p1[0] - seg.p0[0], seg.p1[1] - seg.p0[1])), front.direction)) > math.sin(math.radians(OVERHANG_END_SQUARE)):
        return None
    near = min((seg.p0, seg.p1), key=lambda q: min(dist(q, front.p0), dist(q, front.p1)))
    far = seg.p1 if near is seg.p0 else seg.p0
    if min(LineString(c.points(0.25)).distance(Point(far)) for c in p.cabinet_lines) > OVERHANG_TOL:
        return None
    a, b = end_names(front)
    return dict(end=a if dist(front.p0, near) <= dist(front.p1, near) else b, edge=front.name)


def stops_short(g):
    """R0 (Task 83, the shop's yes of 2026-12-24): the yellow or red edge, 6" or longer, that a gap closed for the check goes on from in one line, up to the corner
    where the outline turns off: drawn only as far as the cabinet, the part under the overhang (PART_OFF at least) left out. None for any other gap."""
    p = g["piece"] if g["length"] >= PART_OFF[0] else None
    k = next((k for k, sd in enumerate(p.sides) if any(x.handle == g["seg"].handle for x in sd.segs)), None) if p is not None else None
    if k is None:
        return None
    u, before, after = g["seg"].tangent(False), p.sides[k - 1], p.sides[(k + 1) % len(p.sides)]
    for sd, on, other in ((before, before.end_dir, after.start_dir), (after, after.start_dir, before.end_dir)):
        if sd.color in ("yellow", "red") and sd.length >= SHORT_WALL and before is not after and abs(dot(on, u)) > 0.99 and abs(dot(other, u)) < 0.9:
            return sd
    return None


def gap_json(g):
    """R0: a gap closed for the check, for the JSON and the AI's job reader: {piece, length, place, end_of_overhang, short}."""
    e, stops = g.get("end"), g.get("stops")
    short = (f"open {inch(g['length'], 32)} at the {e['end']} of the {e['edge']}, from the front edge to the cabinet line"
             if e else f"the {stops.color} edge stops {inch(g['length'])} before the corner" if stops
             else f"open {inch(g['length'], 32)} {g['place']}".rstrip())
    return dict(piece=g["piece"].label if g["piece"] else None, length=round(g["length"], 3), place=g["place"],
                end_of_overhang=bool(e), short=short)


def overhang_end_line(g):
    """R0: the end of an overhang left open, in words (a question, never an answer)."""
    e = g["end"]
    return (f"{g['piece'].label}: the outline is open for {inch(g['length'], 32)} at the {e['end']} of the {e['edge']}, from the "
            "front edge to the cabinet line, where the panel ends. Is that end polished? Close it in green if it is, in red if not.")


# ----------------------------------------------------------------------------
# dimension labels: pair each text with its dimension line, then with a piece
# ----------------------------------------------------------------------------
def read_dims(data, pieces):
    dlines = [s for s in data["segs"] if s.layer == "Dimensions" and s.kind == "LINE" and s.length > 1.0]
    conns = [s for s in data["segs"] if s.layer == "Connector_lines" and s.kind == "LINE"]
    loose = data.get("loose", [])

    def owner_of(pts):
        """The piece nearest these points; a black outline that is not a piece only when they lie on it (R0, 2026-12-10:
        the labels that measure such an outline are its own, not the nearest top's)."""
        cs = [(p, p.poly.exterior) for p in pieces]
        cs += [(o, o["poly"].exterior) for o in loose if all(o["poly"].exterior.distance(Point(q)) <= EXT_LINE_GAP for q in pts)]
        return min(cs, key=lambda k: sum(k[1].distance(Point(q)) for q in pts))[0] if cs else None
    dims = []
    for t in data["texts"]:
        if t["layer"] != "Dimensions":
            continue
        val = parse_len(t["text"])
        vertical = abs(t["rot"] - 90) < 1
        ends = []
        for l in dlines:
            if vertical and abs(l.p0[0] - t["p"][0]) < 0.01 and abs(l.p1[0] - t["p"][0]) < 0.01:
                ends += [l.p0[1], l.p1[1]]
            if not vertical and abs(l.p0[1] - t["p"][1]) < 0.01 and abs(l.p1[1] - t["p"][1]) < 0.01:
                ends += [l.p0[0], l.p1[0]]
        if not ends or val is None:
            dims.append(Dim(t["text"], val, None, "y" if vertical else "x", None, None, None))
            continue
        d = Dim(t["text"], val, max(ends) - min(ends), "y" if vertical else "x", min(ends), max(ends),
                t["p"][0] if vertical else t["p"][1])
        # extension (connector) lines run from the piece corner out to the dimension line
        tips = [(d.at, d.lo), (d.at, d.hi)] if vertical else [(d.lo, d.at), (d.hi, d.at)]
        votes = {}
        for tip in tips:
            for c in conns:
                far = c.p0 if dist(c.p1, tip) < 0.05 else (c.p1 if dist(c.p0, tip) < 0.05 else None)
                best = owner_of([far]) if far is not None else None
                if best is not None:
                    votes[id(best)] = (votes.get(id(best), (0, best))[0] + 1, best)
        if votes:
            win = max(votes.values(), key=lambda v: v[0])[1]
        else:                                   # dimension drawn straight off the piece (no extension lines)
            win = owner_of(tips)
        if isinstance(win, dict):
            win["dims"].append(d)               # a loose outline's label
        elif win is not None:
            d.piece = win
            d.piece.dims.append(d)
        dims.append(d)
    return dims


def name_pieces(pieces):
    for p in pieces:
        minx, miny, maxx, maxy = p.bbox
        long_ = max(maxx - minx, maxy - miny)
        if p.tall or p.part:                             # R9: width x height, as it stands (Task 45: the height over most
            def size(v, axis):                           # of its length, never a notch's depth); a piece cut at a seam: its
                d = next((d for d in p.dims if d.measured and d.axis == axis and abs(d.measured - v) < 1 / 32), None)     # own size
                return d.text.strip() + chr(34) if d else inch(v)
            w, h, top = upright_size(p) if p.tall else (maxx - minx, maxy - miny, 0.0)
            if p.seamed:                                 # a whole splash cut at seams: up to its tallest point
                h = top
            p.label = f"{size(w, 'x')} × {size(h, 'y')} {p.part or 'splash'}"
        elif p.hangs and p.kind == "top":                # R10: a waterfall, or an apron with a deeper part: along the top x down from it
            p.label = f"{inch(p.hung.length)} x {inch(p.drop)} {SAID.get(p.hangs, p.hangs)}"
        elif p.kind == "top":
            dx = [d for d in p.dims if d.measured and abs(d.measured - long_) < 0.5]
            p.label = f"{dx[0].text.strip() + chr(34) if dx else inch(long_)} {p.fp or 'top'}"      # R8: '58" surround'
        else:
            ls = sorted(s.length for s in p.sides)
            p.label = f"{inch(ls[-1])} x {inch(ls[0])} {p.shown}"


def side_tag(sd, den=16):
    return f"{sd.name} ({inch(sd.length, den)})"


# ----------------------------------------------------------------------------
# R10 - mitered edges: every purple edge with the one it is joined to, and what hangs from a top there (Task 53, Task 80)
# ----------------------------------------------------------------------------
# The shop, 2026-12-16: "in the itinital template [the templater] sends the miter edge 45 degree is always purple line"; 2026-12-24: "purple line
# is mitered edge. So it is always 2 sides and they connect to each other during the install - cut under 45 degree".
MITER_SAME = 1 / 16         # in: the two sides of a joint are as long as each other, to this
MITER_ALIKE = 1 / 4         # in: two purple edges drawn apart are one joint when they are as long as each other, to this
MITER_NEAR = 15.0           # in: an exploded view draws a piece 7 7/8" from the edge it is mitered to (all 12 on the stored drawings: 7.9 to 8.0)
APRON_MOST = 10.0           # in: what goes down this far or less from a mitered edge is an apron; further, a waterfall
LEG_TALL, LEG_WIDE = (28.0, 44.0), 8.0      # in: a waterfall is as tall as a table to a bar, and at least this wide: how one drawn alone is told ...
LEG_AREA = re.compile(r"\b(?:water ?falls?|wf|legs?)\b")      # ... or by its drawing's name ("wf left")
HANGING = ("apron", "waterfall")            # what hangs from a top at a mitered edge (Piece.hangs)
SAID = {"apron": "miter"}                   # what people read (the shop, 2026-12-24: "dont call it apron. Just Miter"); the code and the facts
#                                             keep their name for it: the CNC check's history of what has been cut goes by it
FLOOR, UPPER = "floor", "upper edge"        # what a waterfall stands on; the mitered edge that it, or an apron, hangs from


@dataclass(eq=False)
class Miter:
    """A purple edge: one side of a mitered joint. area: the drawing it is in, when that is another one of the same email."""
    piece: Piece
    side: Side
    area: str = ""
    beside: int = 0                # how many mitered pieces are drawn beside its piece


def has_cutout(p):
    return bool(p.cutouts or any(lp["kind"] != "outlet" for lp in p.inner_loops))


def holds_things(p):
    """Whether something of a top is drawn in a piece: a cabinet line, the box of a sink's cabinet, a cut-out that is no outlet."""
    return bool(p.cabinet_lines or p.sink_cabinets or p.black_boxes or has_cutout(p))


def edges_beside(p, sd):
    """The two edges of a piece that turn off one of its edges, at its two ends (a clipped corner between them is looked past)."""
    k, n = next(i for i, s in enumerate(p.sides) if s is sd), len(p.sides)
    square = [next((s for j in range(1, n) for s in [p.sides[(k + step * j) % n]] if abs(dot(s.direction, sd.direction)) < 0.5), None) for step in (-1, 1)]
    return [s for s in square if s is not None]


def drop_from(p, sd):
    """How far a piece goes down from one of its edges, at that edge's own ends: an apron with a deeper part in its middle, the stone in front
    of a sink, is as tall as at its ends."""
    return min((s.length for s in edges_beside(p, sd)), default=0.0)


def on_the_floor(p, sd):
    """The red edges of a piece that face away from one of its edges: what a waterfall mitered there stands on."""
    return [s for s in p.sides if s.color == "red" and dot(s.normal, sd.normal) <= -math.cos(math.radians(45))]


def like_a_leg(p, sd):
    """Whether a piece can be a waterfall from one of its edges, by its size: as tall, wide enough, red where it stands on the floor, and no
    cut-out in it. (The end of the cabinet behind it may be drawn in it: a blue outline with its toe kick, on a stored one.)"""
    return LEG_TALL[0] <= drop_from(p, sd) <= LEG_TALL[1] and sd.length >= LEG_WIDE and bool(on_the_floor(p, sd)) and not has_cutout(p)


def short_end(e):
    """Whether a purple edge is the end of an apron, mitered to the next apron round the corner: a short one beside a longer purple one."""
    return e.side.length <= APRON_MOST and any(s.color == "magenta" and s.length > e.side.length for s in edges_beside(e.piece, e.side))


def twins(a, b):
    """Whether two purple edges are those of two legs, or of two aprons, of one top: neither piece is a top by what is drawn in it, and both go
    down as far. Both are joined to that top, wherever it is, never to each other."""
    if any(holds_things(e.piece) and not like_a_leg(e.piece, e.side) for e in (a, b)) or (short_end(a) and short_end(b)):
        return False
    deep = [drop_from(e.piece, e.side) for e in (a, b)]
    return abs(deep[0] - deep[1]) <= 0.1 * max(deep)


def alike(a, b):
    return abs(a.side.length - b.side.length) <= MITER_ALIKE


def facing(a, b):
    """Whether a purple edge lies beside another one, facing it, as an exploded view draws the two sides of a joint: (how far from it, from
    where to where along it), else None."""
    u, sd, se = a.side.direction, a.side, b.side
    if a.piece is b.piece or dot(sd.normal, se.normal) > -math.cos(math.radians(3)):
        return None
    away = dot(sub(se.middle, sd.middle), sd.normal)
    (a0, a1), (b0, b1) = (sorted((dot(s.p0, u), dot(s.p1, u))) for s in (sd, se))
    return (away, b0, b1) if -0.1 < away <= MITER_NEAR and min(a1, b1) - max(a0, b0) >= 0.8 * min(sd.length, se.length) else None


def hang(joint, mark=True):
    """What hangs from what at a joint: its `low` and its `top`; with `mark` the low one says so (Piece.hangs, hung, drop). The top is the
    one with something drawn in it. Of two with nothing: the one with more pieces beside it; else the one that is no apron, then no
    leg, by its size; else the upper one, as the front of a top is towards the bottom of the sheet; else the longer one. A splash
    mitered to the next one round a corner hangs from nothing: that edge is its short end, and an apron is no taller than it is long."""
    rows = []
    for e, other in ((joint["a"], joint["b"]), (joint["b"], joint["a"])):
        d = drop_from(e.piece, e.side)
        if e.side.length >= (d if d <= APRON_MOST else LEG_WIDE):
            under = joint["how"] == "facing" and dot(e.side.normal, (0.0, 1.0)) > 0.7
            rows.append(((holds_things(e.piece), e.beside, d > APRON_MOST, not LEG_TALL[0] <= d <= LEG_TALL[1], not under, d), e, other, d))
    if not rows:
        return
    _, e, other, d = min(rows, key=lambda r: r[0])
    if holds_things(e.piece) and d > APRON_MOST and not like_a_leg(e.piece, e.side):      # two tops
        return
    joint.update(low=e.piece, top=other.piece)
    if mark and not e.piece.hangs:
        hang_piece(e.piece, e.side, d)


def hang_piece(p, sd, drop):
    """An apron or a waterfall: how far down it goes from which edge, and its edges by how it stands. A waterfall is checked like a top,
    but for the overhang; a box drawn in it is the end of the cabinet behind it, no sink's."""
    p.hangs, p.hung, p.drop, sd.name = "apron" if drop <= APRON_MOST else "waterfall", sd, drop, UPPER
    if p.hangs == "waterfall":
        p.kind, p.sink_cabinets, p.black_boxes = "top", [], []
        floor = {id(s) for s in on_the_floor(p, sd)}
        for a, s, b in zip(p.sides[-1:] + p.sides[:-1], p.sides, p.sides[1:] + p.sides[:1]):
            # with a small step in it, where the floor has one (Task 83)
            if id(s) in floor or s.color == "red" and s.length < SHORT_WALL and id(a) in floor and id(b) in floor:
                s.name = FLOOR


def miter_joints(pieces, job, name="", elsewhere=None):
    """R10: every purple edge with the one it is joined to; there are always two. In this order: the edges drawn facing each other (one
    long edge may have two pieces along it); the ends of two aprons at one corner of their top; two as long as each other, drawn apart;
    and for one still alone the other drawings of the same email (elsewhere: free_miters, looked at only then; name: this drawing's file).
    Returns [dict(a, b: its two sides (Miter; b None: no other side), how ("facing", "corner", "length", "email"; None: alone, "waits": alone, the
    end of an apron beside the edge of its top whose own apron is missing), with (all that lie along a), off (how much longer one side
    is), low, top (the piece that hangs there and the one it hangs from; None: nothing hangs))].
    Marks what hangs from a top (hang), but on a fireplace job and among full-height splashes, whose pieces have names of their own:
    there only a strip is an apron."""
    every = [Miter(p, sd) for p in pieces for sd in p.sides if sd.color == "magenta"]
    free, out, mark = list(every), [], job["type"] not in NO_CABINET_JOBS

    def join(a, sides, how):
        off = abs(a.side.length - sum(b.side.length for b in sides))
        out.extend({"a": a, "b": b, "how": how, "with": sides, "off": off, "low": None, "top": None} for b in sides)
        for e in (a, *sides):
            if e in free:
                free.remove(e)

    def linked(p, q):
        """Whether two pieces are joined already, by way of others (the four sides of a column)."""
        seen = [p]
        for x in seen:
            for j in out:
                two = j["a"].piece, j["b"].piece
                seen += [v for u, v in (two, two[::-1]) if u is x and all(v is not s for s in seen)]
        return any(q is s for s in seen)
    for a in sorted(every, key=lambda e: -e.side.length):
        near = sorted((not alike(a, b), got[0], n, got[1:]) for n, b in enumerate(free) for got in [facing(a, b)]
                      if got and (alike(a, b) or not (short_end(a) or short_end(b)))) if a in free else []
        take = []                                            # the one as long as it; with none, all that lie side by side along it
        for longer, _, n, (lo, hi) in near:
            if not take or near[0][0] and all(hi <= x0 + 0.5 or lo >= x1 - 0.5 for _, x0, x1 in take):
                take.append((free[n], lo, hi))
        if take:
            join(a, [b for b, _, _ in take], "facing")
    for e in every:
        e.beside = sum(e.piece is j["a"].piece or e.piece is j["b"].piece for j in out)
    for j in out:
        hang(j, mark)

    def ends():
        """The free ends of the aprons: [(the top, at which of its corners, the end)]; of one drawn apart from its top both can be it."""
        got = []
        for j in out:
            low, top = (j["a"], j["b"]) if j["low"] is j["a"].piece else (j["b"], j["a"])
            if j["low"] is None or drop_from(low.piece, low.side) > APRON_MOST:
                continue
            for e in [e for e in free if e.piece is low.piece]:
                near = min((low.side.p0, low.side.p1), key=lambda v: e.side.line.distance(Point(v)))
                at = sorted((top.side.p0, top.side.p1), key=lambda v: abs(dot(sub(v, near), top.side.direction)))
                got.append((top.piece, at[:1] if j["how"] == "facing" else at, e))
        return got
    every_end = ends()
    for n, (top, at, e) in enumerate(every_end):
        other = next((f for t, q, f in every_end[n + 1:] if t is top and f.piece is not e.piece and dist(at[0], q[0]) <= 1.0 and f in free), None)
        if other is not None and e in free:
            join(e, [other], "corner")

    def waiting():
        """The free ends of aprons that go to one not drawn here: the top's other edge at their corner has no other side either."""
        return [e for top, at, e in ends() if any(f.piece is top and min(dist(q, v) for q in at for v in (f.side.p0, f.side.p1)) <= 1.0 for f in free)]
    while True:
        wait = waiting()
        pairs = [(abs(a.side.length - b.side.length), n, m) for n, a in enumerate(free) for m, b in enumerate(free) if n < m and a not in wait
                 and b not in wait and a.piece is not b.piece and alike(a, b) and (not twins(a, b) or linked(a.piece, b.piece))]
        if not pairs:
            break
        _, n, m = min(pairs)
        join(free[n], [free[m]], "length")
        hang(out[-1], mark)
    for a, b in email_joints(free, name, elsewhere()) if free and elsewhere is not None else []:
        join(a, [b], "email")
        hang(out[-1], mark)
    wait = waiting()
    out += [{"a": e, "b": None, "how": "waits" if e in wait else None, "with": [], "off": 0.0, "low": None, "top": None} for e in free]
    for e in sorted(free, key=lambda e: -e.side.length) if mark else []:                # alone in its drawing: by its size, or its drawing's name
        p, d = e.piece, drop_from(e.piece, e.side)
        named = e.side.length >= LEG_WIDE and not has_cutout(p) and LEG_AREA.search(job["area"].lower())
        pair = like_a_leg(p, e.side) and any(o is not e and alike(o, e) and twins(o, e) for o in free)      # two legs, whatever is drawn in them
        if not p.hangs and all(j["top"] is not p for j in out) and (
                named or pair or not holds_things(p) and (d <= min(APRON_MOST, e.side.length) or like_a_leg(p, e.side))):
            hang_piece(p, e.side, d)
    for p in pieces if job["type"] == "splash" else []:
        long_ = max((sd for sd in p.sides if sd.color == "magenta"), key=lambda sd: sd.length, default=None)
        if long_ is not None and p.kind == "splash" and drop_from(p, long_) <= APRON_MOST:
            hang_piece(p, long_, drop_from(p, long_))
    return out


def email_joints(mine, name, others):
    """The purple edges of one email's drawings with no other side in their own drawing: two as long as each other, in two drawings, are one
    joint, the nearest in length first. The same pairs whichever drawing asks. mine: this one's, name: its file's; others: free_miters().
    Returns [(one of mine, its other side)]."""
    every = sorted([(name, n, e) for n, e in enumerate(mine)] + [(other, n, e) for other, es in others for n, e in enumerate(es)], key=lambda t: t[:2])
    pairs = sorted((abs(a.side.length - b.side.length), n, m) for n, (x, _, a) in enumerate(every) for m, (y, _, b) in enumerate(every)
                   if n < m and x != y and alike(a, b) and not twins(a, b))
    used, out = set(), []
    for _, n, m in pairs:
        if n not in used and m not in used:
            used |= {n, m}
            a, b = every[n][2], every[m][2]
            out += [(a, b)] if any(a is e for e in mine) else [(b, a)] if any(b is e for e in mine) else []
    return out


def free_miters(paths):
    """The purple edges of an email's other drawings that have no other side in their own: [(file name, [Miter])]. One that cannot be read
    has none."""
    out = []
    for path in paths:
        try:
            job, (pieces, _) = job_from_filename(path), build_pieces(load(path))
            tell_splash(job, pieces)
            joints = miter_joints(pieces, job)
        except Exception:                    # noqa: BLE001  (it is checked by itself, and says there what is wrong with it)
            continue
        out.append((os.path.basename(path), [replace(j["a"], area=job["area"] or job["name"]) for j in joints if j["b"] is None]))
    return out


def joint_fits(j):
    return j["b"] is not None and j["off"] <= MITER_SAME


def joint_groups(joints):
    """The joints by what they hold together, an island with its four aprons and all their joints: [dict(ends (a Miter per piece), joints)]."""
    out = []
    for j in joints:
        ends = [e for e in (j["a"], j["b"]) if e is not None]
        met = [g for g in out if any(e.piece is q.piece for e in ends for q in g["ends"])]
        one = dict(ends=[q for g in met for q in g["ends"]], joints=[x for g in met for x in g["joints"]] + [j])
        for e in ends:
            if all(e.piece is not q.piece for q in one["ends"]):
                one["ends"].append(e)
        out = [g for g in out if all(g is not m for m in met)] + [one]
    return out


def joined_words(ends):
    """The pieces of a group of joints: 'island and 4 miters 2 15/16"', 'island and 2 waterfalls', 'island, and 2 waterfalls in "wf left" and
    "wf right"'. What hangs from nothing comes first, what is in another drawing of the email last, with that drawing's name; of a miter
    its height, as of a splash (splash_shown)."""
    def said(some, one):
        names, rows = [e.piece.fp or ("island" if is_island(e.piece) else e.piece.hangs or e.piece.shown) for e in some], []
        for name in sorted(dict.fromkeys(names), key=HANGING.count):
            n = names.count(name)
            high = list(dict.fromkeys(inch(e.piece.drop) for e in some if e.piece.hangs == name == "apron" and splash_shown(e.piece.drop)))
            rows.append(" ".join(filter(None, [str(n) if n > 1 else one or "1" * HANGING.count(name),
                                               SAID.get(name, name) + ("" if n == 1 else "es" if name.endswith("sh") else "s"), _and(high) if high else ""])))
        return _and(rows)
    here, there = [e for e in ends if not e.area], [e for e in ends if e.area]
    return said(here, "") + (f", and {said(there, 'the')} in " + _and([f'"{a}"' for a in dict.fromkeys(e.area for e in there)]) if there else "")


def mitered_words(joints):
    """The email's ✓ row: 'island and 4 miters 2 15/16": both sides of all 8 joints match, 45°', for each group of joints that is right."""
    out = []
    for g in joint_groups(joints):
        n = len(g["joints"])
        if all(joint_fits(j) for j in g["joints"]):
            out.append(f"{joined_words(g['ends'])}: both sides of {'the joint' if n == 1 else 'both joints' if n == 2 else f'all {n} joints'} match, 45°")
    return "; ".join(out)


def rule_mitered(joints, findings, looked=False):
    """R10: a WARNING where the other side of a purple edge is not in the drawing, nor in another one of its email (looked: there were some),
    and where the two sides are not the same length: they are joined on site. And an INFO line with every joint, so the report lists them."""
    def place(e):
        return f"{e.piece.label}{' in ' + chr(34) + e.area + chr(34) if e.area else ''}, {side_tag(e.side)}"
    lines = []
    for j in joints:
        a, b = j["a"], j["b"]
        size, edge = inch(a.side.length), None if a.piece.hangs else a.side.name
        if b is None:
            lines.append(f"{place(a)}: its other side is not in this drawing.")
            if j["how"] == "waits":                          # it is an end of the apron that is asked for already
                continue
            findings.append(Finding("R10", "WARNING", a.piece.label, f"the other side of a mitered edge is not in this drawing: {size}", [
                f"{side_tag(a.side).capitalize()} is purple: a mitered edge, 45°. There are always two sides, as long as each other, that are joined on site. "
                f"The other one is not drawn here{', or in another drawing of the email' if looked else ''}. Ask {TEMPLATER} where it is."],
                at=a.side.middle, email=mail("Mitered edges", f"**{size}** · its other side is not in this drawing: where is it?", edge, asks="miter")))
            continue
        lines.append("{}: mitered to the {}.".format(*map(place, (b, a) if j["top"] is b.piece else (a, b))))
        if not joint_fits(j) and b is j["with"][0]:
            other = inch(sum(e.side.length for e in j["with"])) + (f" ({len(j['with'])} pieces)" if len(j["with"]) > 1 else "")
            findings.append(Finding("R10", "WARNING", a.piece.label, f"the two sides of a mitered edge are not the same length: {size} and {other}", [
                f"{place(a)}, is mitered to the {_and([place(e) for e in j['with']])}: {j['off']:.3f} apart. The two sides are joined on site, 45°."],
                at=a.side.middle, email=mail("Mitered edges", f"**{size}** and **{other}**: the two sides must be the same", edge, asks="miter")))
    if joints:
        alone, odd = sum(j["b"] is None for j in joints), sum(j["b"] is not None and not joint_fits(j) for j in joints)
        findings.append(Finding("R10", "INFO", "drawing", "mitered edges (drawn purple): " + "; ".join(filter(None, [
            mitered_words(joints), f"{alone} with no other side here" if alone else "", f"{odd} with two sides of different length" if odd else ""])), lines))


MITER_ROOM = 1.25          # in: the cabinet stays at least this far behind a mitered edge, all along it
MITER_SEES = 6.0           # in: a cabinet line further behind it than this is not the one under that edge
MITER_LEAN = 10.0          # deg: one that leans more than this against it is the cabinet's other side


def line_behind(sd, lines):
    """The nearest of the lines that run beside an edge, inside the stone, each only as far as it runs beside it: (how far in, how far along the edge),
    or None. One that crosses the edge is 0 in."""
    u, into, got = sd.direction, (-sd.normal[0], -sd.normal[1]), []
    for ln in lines:
        (a, da), (b, db) = sorted((dot(sub(q, sd.p0), u), dot(sub(q, sd.p0), into)) for q in (ln.p0, ln.p1))
        lo, hi = max(a, 0.0), min(b, sd.chord)
        if hi - lo < 0.25 or abs(db - da) > math.tan(math.radians(MITER_LEAN)) * (b - a):
            continue
        (d0, s0), (d1, s1) = sorted((da + (db - da) * (s - a) / (b - a), s) for s in (lo, hi))
        if d1 >= -0.05 and d0 <= MITER_SEES:
            got.append((d0, s0) if d0 >= -0.05 else (0.0, s0 + (s1 - s0) * -d0 / (d1 - d0)))
    return min(got, default=None)


def miter_rooms(pieces):
    """R10: how near the cabinet comes to each mitered edge of a top: [dict(piece, side, room, arrow)], the arrow from the edge to that place. A line that
    leans against the edge counts by its nearest place: "it has to be not less than 1 1/4" along the whole miter edge". One drawn blue counts where
    there is no black one, as for an overhang (Piece.blues)."""
    out = []
    for p in (p for p in pieces if p.kind == "top" and not p.hangs):
        for sd in (sd for sd in p.sides if sd.color == "magenta"):
            near = line_behind(sd, p.cabinet_lines + p.stubs) or line_behind(sd, p.blues)
            if near:
                d, (u, n) = near[0], (sd.direction, sd.normal)
                q = (sd.p0[0] + u[0] * near[1], sd.p0[1] + u[1] * near[1])
                out.append(dict(piece=p, side=sd, room=d, arrow=(q, (q[0] - n[0] * d, q[1] - n[1] * d))))
    return out


def rule_miter_rooms(rooms, findings):
    """R10 (the shop, 2026-12-26: a warning, "because it would mean that miter wont be able to be attached because cabinet will be impeding")."""
    for r in rooms:
        r["tight"] = round16(r["room"]) < MITER_ROOM - 1e-6
        if r["tight"]:
            sd, edge = r["side"], r["side"].name
            findings.append(Finding("R10", "WARNING", r["piece"].label, f"the cabinet is in the way of the miter: {inch(r['room'])} behind {side_tag(sd)}", [
                f"What is mitered to this edge goes down in front of the cabinet: the cabinet has to stay {inch(MITER_ROOM)} or more behind it, all along the "
                f"edge. At the nearest place it is {r['room']:.3f}."], at=sd.middle,
                beside=("cabinet too close for the miter", "cabinet too close\nfor the miter", "cabinet\ntoo close for\nthe miter"),
                email=mail("Mitered edges", f"the cabinet is **{inch(max(r['room'], 0.0))}** behind it, at least {inch(MITER_ROOM)} needed for the miter", edge,
                           asks="miter room")))


# ----------------------------------------------------------------------------
# measuring a line that runs inside a piece, parallel to one of its sides
# ----------------------------------------------------------------------------
def parallel_inside(side, lines, max_off=None, max_angle=3.0):
    """Lines roughly parallel to `side`, lying inside the piece. A line counts when at least half of it runs alongside
    the edge, or when it runs alongside at least half of the edge, however long the line is (2026-12-04: where the
    front steps out, one long cabinet line runs behind several shorter front edges).
    Returns [(mean offset, min, max, (a0,a1) covered stretch along the side, seg, (offset at a0, offset at a1))], nearest first."""
    u, n_in, L = side.direction, (-side.normal[0], -side.normal[1]), side.chord
    edge = side.line
    out = []

    def sample(t0, t1, keep_all):
        offs, along = [], []
        for i in range(41):
            t = t0 + (t1 - t0) * i / 40
            p = (ln.p0[0] + (ln.p1[0] - ln.p0[0]) * t, ln.p0[1] + (ln.p1[1] - ln.p0[1]) * t)
            a = dot(sub(p, side.p0), u)
            if keep_all or -0.01 <= a <= L + 0.01:
                sign = 1 if dot(sub(p, side.p0), n_in) >= 0 else -1
                offs.append(sign * edge.distance(Point(p)))
                along.append(a)
        return offs, along
    for ln in lines:
        d = unit(sub(ln.p1, ln.p0))
        if math.degrees(math.acos(min(1.0, abs(dot(u, d))))) > max_angle:
            continue
        offs, along = sample(0.0, 1.0, False)
        if len(offs) < 21:                       # less than half of the line runs alongside this edge:
            a0, a1 = dot(sub(ln.p0, side.p0), u), dot(sub(ln.p1, side.p0), u)
            if abs(a1 - a0) < 1e-9:
                continue
            t0, t1 = sorted(((-0.01 - a0) / (a1 - a0), (L + 0.01 - a0) / (a1 - a0)))
            t0, t1 = max(0.0, t0), min(1.0, t1)
            if t1 <= t0 or (t1 - t0) * abs(a1 - a0) < 0.5 * L:
                continue                         # ... and it runs alongside less than half of the edge
            offs, along = sample(t0, t1, True)   # 41 points along the part of the line beside the edge
        mean = sum(offs) / len(offs)
        if mean > 0.05 and (max_off is None or mean <= max_off):
            ends = (offs[along.index(min(along))], offs[along.index(max(along))])
            out.append((mean, min(offs), max(offs), (min(along), max(along)), ln, ends))
    return sorted(out, key=lambda t: t[0])


def coverage(found, L):
    """Fraction of the side's length that has a line running alongside."""
    tot, end = 0.0, -1e9
    for a, b in sorted(f[3] for f in found):
        a = max(a, end)
        if b > a:
            tot += b - a
            end = b
    return tot / L if L else 0.0


# ----------------------------------------------------------------------------
# R1 - overhang / cabinet line on green edges
# ----------------------------------------------------------------------------
def cabinet_bands(found, L):
    """The lines parallel_inside found, in bands: lines within CAB_BAND of a band's nearest line are one line drawn in
    pieces. Nearest first. Each band: its lines (nearest first), cover (the share of the edge they run along together),
    lo / hi (distance from the edge), mean, and a0 / a1 (where along the edge, from the side's start)."""
    bands = []
    for f in found:
        if bands and abs(f[0] - bands[-1]["lines"][0][0]) < CAB_BAND:
            bands[-1]["lines"].append(f)
        else:
            bands.append(dict(lines=[f]))
    for b in bands:
        b.update(cover=coverage(b["lines"], L), lo=min(f[1] for f in b["lines"]), hi=max(f[2] for f in b["lines"]),
                 mean=b["lines"][0][0], a0=min(f[3][0] for f in b["lines"]), a1=max(f[3][1] for f in b["lines"]))
    return bands


def cabinet_step(sd, band, line):
    """A band of lines at another distance from the edge than the cabinet line: a step in it (2026-12-10). Where it runs,
    as drawn: at one end of the edge, along the whole of it, or from ... to ... from one end."""
    L, names = sd.chord, end_names(sd)
    a0, a1 = max(0.0, band["a0"]), min(L, band["a1"])
    if a0 <= STEP_END and a1 >= L - STEP_END:
        where = f"along the whole {sd.name}"
    elif a1 >= L - STEP_END:
        where = f"at the {names[1]} of the {sd.name}"
    elif a0 <= STEP_END:
        where = f"at the {names[0]} of the {sd.name}"
    else:
        where = f"{inch(a0)} to {inch(a1)} from the {names[0]} of the {sd.name}"
    mean = (band["lo"] + band["hi"]) / 2
    drops = mean < line["mean"]
    length = band["cover"] * L
    return dict(side=sd, lo=band["lo"], hi=band["hi"], mean=mean, a0=a0, a1=a1, length=length, where=where, drops=drops,
                cab=line["lines"][0][0], at=(sd.p0[0] + sd.direction[0] * (a0 + a1) / 2, sd.p0[1] + sd.direction[1] * (a0 + a1) / 2),
                text=f"the cabinet line {'drops' if drops else 'steps back'} to {inch(mean)} for {inch(length)} {where}")


def span_text(lo, hi, den=32):
    """'3/8"–15/32" (0.366–0.466)', or one value when both round the same."""
    a, b = inch(lo, den), inch(hi, den)
    return f"{a} ({lo:.3f})" if a == b else f"{a}–{b} ({lo:.3f}–{hi:.3f})"


def step_line(s):
    """One line of the R1 INFO on a step in the cabinet line."""
    where = s["where"].replace(f" of the {s['side'].name}", "").replace(f"the whole {s['side'].name}", "the whole edge")
    return (f"{side_tag(s['side']).capitalize()}: the cabinet line is {inch(s['cab'])} ({s['cab']:.3f}) in from the edge; it "
            f"{'drops' if s['drops'] else 'steps back'} to {span_text(s['lo'], s['hi'])} for {inch(s['length'])} ({s['length']:.3f}) "
            f"{where}." + (" Where the line drops, the stone overhangs only that much past whatever stands there." if s["drops"] else "")
            + " For information: there is no standard.")


PART_OFF = (0.625, 2.0)    # in, R1 (Task 83, 2026-12-24): a piece of black line this far inside a green edge, as it is written, is its cabinet line,
                           # also where it covers less than half of the edge: the overhang is there all the same. It is ...
PART_LINE = 4.0            # in: ... at least this long, ...
STUB_ENDS = 6.0            # in: ... or there are two short pieces in one line, each this near an end of the edge


def cabinet_line(bands, L):
    """(the cabinet line, the steps, how much of the edge it covers, whether it is drawn only along a part of it) among the bands: see
    measure_overhangs."""
    line = next((b for b in bands if b["cover"] >= 0.5), None)
    steps, cover = (bands[:bands.index(line)], line["cover"]) if line else ([], 0.0)
    if line is None and bands:
        together = coverage([f for b in bands for f in b["lines"]], L)
        if together >= 0.5:
            line = max(bands, key=lambda b: b["cover"])
            return line, [b for b in bands if b is not line], together, False
        part = [b for b in bands if PART_OFF[0] <= round16(b["mean"]) <= PART_OFF[1] and (
            b["cover"] * L >= PART_LINE or len(b["lines"]) >= 2 and b["a0"] <= STUB_ENDS and b["a1"] >= L - STUB_ENDS)]
        line = max(part, key=lambda b: b["cover"]) if part else bands[0]         # none: the nearest band, which is no cabinet line
        return line, [], line["cover"], bool(part)
    return line, steps, cover, False


FAR_PART = (2.1, 20.0)     # in, R1 (Task 84): a piece of cabinet line this far in is the cabinet's end, when the cabinet stops there (cabinet_stops)
FAR_NEAR = 2.5             # in: ... which another line of it, or the wall beside the edge, tells by ending this near
CURVE_IN, CURVE_TURN = 30.0, 35.0      # in, deg, R1 (Task 84): how far in from a curved edge its cabinet line is looked for, and how far it may turn off it


def curve_line(sd, lines):
    """R1 (Task 84): the cabinet line beside a curved edge. It is drawn as an arc, or in short straight pieces that follow the curve, so it is looked
    for square to the edge at 41 points along it: the nearest black line at each that runs about the way the edge does. (a line as parallel_inside
    gives it, the share of the edge it runs along)"""
    path, L, found = sd.line, sd.length, []
    drawn = [(ln, LineString(ln.points())) for ln in lines]
    for k in range(41):
        a = L * (k + 0.5) / 41
        q, before, after = (path.interpolate(x).coords[0] for x in (a, max(0.0, a - 0.1), min(L, a + 0.1)))
        u = unit(sub(after, before))
        n_in = (-u[1], u[0]) if dot((-u[1], u[0]), sd.normal) < 0 else (u[1], -u[0])
        ray, near = LineString([(q[0] + d * n_in[0], q[1] + d * n_in[1]) for d in (0.1, CURVE_IN)]), []
        for ln, shape in drawn:
            for g in getattr(x := ray.intersection(shape), "geoms", [x]):
                if g.geom_type == "Point" and not g.is_empty:
                    way = unit(sub(ln.p1, ln.p0)) if ln.kind == "LINE" else unit((ln.center[1] - g.y, g.x - ln.center[0]))
                    if math.degrees(math.acos(min(1.0, abs(dot(u, way))))) <= CURVE_TURN:
                        near.append((dist(q, (g.x, g.y)), len(found), a, ln))
        if near:
            found.append(min(near, key=lambda h: h[0]))
    if not found:
        return None, 0.0
    offs, share = sorted(f[0] for f in found), sd.chord / L
    mid = offs[len(offs) // 2]
    return (mid, offs[0], offs[-1], (found[0][2] * share, found[-1][2] * share), min(found, key=lambda f: abs(f[0] - mid))[3],
            (found[0][0], found[-1][0])), len(found) / 41


def cabinet_stops(p, sd, band):
    """R1 (Task 84): a line that runs along less than half of an edge, FAR_PART in: is it the cabinet's end all the same? Yes when it is PART_LINE long
    or more, when nothing of a cabinet reaches further towards the edge, and when something ends right at it: another cabinet line of the top (the
    cabinet's corner), or the wall beside the edge (red up to there, polished from there on)."""
    ln, off, n_in = max((f[4] for f in band["lines"]), key=lambda s: s.length), band["mean"], (-sd.normal[0], -sd.normal[1])
    if not FAR_PART[0] < off <= FAR_PART[1] or ln.length < PART_LINE:
        return False

    def into(q):
        return dot(sub(q, sd.p0), n_in)
    ends = [into(q) for c in p.cabinet_lines if abs(dot(unit(sub(c.p1, c.p0)), sd.direction)) < 0.87 for q in (c.p0, c.p1)]
    boxes = [into(q) for cab in p.sink_cabinets for q in cab["poly"].exterior.coords]
    if any(e < off - FAR_NEAR for e in ends + boxes):
        return False
    walls = [into(a.p1) for a, b in zip(p.sides, p.sides[1:] + p.sides[:1]) if {a.color, b.color} == {"red", "green"}
             and abs(dot(a.direction, b.direction)) > 0.99 and abs(dot(a.direction, sd.direction)) < 0.5]
    return any(abs(e - off) <= FAR_NEAR for e in ends + walls)


def on_cabinet(r):
    """Whether a green edge has its cabinet line inside it: along half of the edge or more, or drawn only along a part of it."""
    return r["cab"] is not None and (r["cab_cover"] >= 0.5 or bool(r.get("partly")))


def dishwasher_side(p, sd, band, L):
    """R1 (the shop, 2026-12-11: "whenever there is such line which is closer to edge either from the right or left from
    the sink closer to front it is DW"): a band DW_LENGTH long that starts within DW_NEAR of a sink box's left or right
    side, along the edge, on the same top. Returns the side of the sink it is on, as drawn ('right', 'left'), or None.
    Whether it is nearer the edge than the cabinet line is for the caller."""
    if not DW_LENGTH[0] <= band["cover"] * L <= DW_LENGTH[1]:
        return None
    a0, a1, names = max(0.0, band["a0"]), min(L, band["a1"]), end_names(sd)
    for cab in p.sink_cabinets:
        if cab.get("cooktop"):
            continue
        along = [dot(sub(q, sd.p0), sd.direction) for q in cab["poly"].exterior.coords]
        s0, s1 = min(along), max(along)
        if abs(a0 - s1) <= DW_NEAR and a1 > s1:
            return names[1].split()[0]               # past the box's far side: towards the edge's end at p1
        if abs(a1 - s0) <= DW_NEAR and a0 < s0:
            return names[0].split()[0]
    return None


def dishwasher_line(sd, band, side, line):
    """The dishwasher's line on an edge: where, how far in, how long, and the line for the report."""
    L = sd.chord
    a0, a1 = max(0.0, band["a0"]), min(L, band["a1"])
    mean, length = (band["lo"] + band["hi"]) / 2, band["cover"] * L
    edge = "front edge" if sd.role == "front" else sd.name
    return dict(side=sd, of=side, lo=band["lo"], hi=band["hi"], mean=mean, a0=a0, a1=a1, length=length, cab=line["lines"][0][0],
                at=(sd.p0[0] + sd.direction[0] * (a0 + a1) / 2, sd.p0[1] + sd.direction[1] * (a0 + a1) / 2),
                text=f"dishwasher line {DW_SIDE.get(side, side + ' of')} the sink: {inch(length)} long, {inch(mean)} in from the {edge}")


DW_SIDE = {"right": "right of", "left": "left of", "top": "above", "bottom": "below"}    # as drawn: an upright front edge


def measure_overhangs(pieces):
    """For every green edge of every top (polish returns excluded): where is the cabinet line. The shop (2026-12-10):
    "there is clearly a cabinet line come one. You can see black line starts from the right, sometime it drops but still
    it is there". The cabinet line is the nearest band that runs along at least half of the edge; a band nearer the edge
    is a step, where the line drops. When no band does but all together do, the cabinet line is the band that runs along
    the most of it, and every other band is a step. With less than half in all there is no cabinet line, but for a piece of it
    5/8" to 2" in (PART_OFF, Task 83): drawn only along a part of the edge (`partly`), or as two short bits at its ends. Bits under
    MARK_MAX count only where no longer line runs along the edge.
    A band nearer the edge than the cabinet line, beside a sink and a dishwasher long (dishwasher_side), is the
    dishwasher (2026-12-11): not a step, and not part of the cabinet line's cover.
    A curved edge is measured square to it (curve_line). Where the black lines give no cabinet line, one drawn blue does (Piece.blues), and one
    further in that shows only where the cabinet ends (cabinet_stops); both Task 84.
    What hangs from a top (R10) has no cabinet under it, and no overhang."""
    rows = []
    for p in pieces:
        if p.kind != "top" or p.hangs:
            continue
        for sd in p.sides:
            if sd.color != "green" or sd.role in ("return", SINK_SIDE) or sd.inner:
                continue
            L = sd.chord
            if curved(sd):
                line, cover = curve_line(sd, p.cabinet_lines + p.stubs + p.cab_arcs)
                if cover >= 0.5:
                    rows.append(dict(piece=p, side=sd, length=L, role=sd.role, cab=line, cab_cover=cover, partly=False, steps=[], dws=[]))
                    continue
            bands = cabinet_bands(parallel_inside(sd, p.cabinet_lines, max_off=30.0), L)
            if not bands and p.stubs:
                bands = cabinet_bands(parallel_inside(sd, p.stubs, max_off=PART_OFF[1] + 0.05), L)
            beside = {id(b): w for b in bands if (w := dishwasher_side(p, sd, b, L))}
            line, steps, cover, partly = cabinet_line([b for b in bands if id(b) not in beside], L)
            dws = [b for b in bands if id(b) in beside and (cover >= 0.5 or partly) and b["mean"] < line["mean"]]
            if len(dws) < len(beside):               # one beside a sink is not nearer than the cabinet line: as before
                line, steps, cover, partly = cabinet_line([b for b in bands if all(b is not x for x in dws)], L)
            if cover < 0.5 and not partly:
                bands = cabinet_bands(parallel_inside(sd, p.cabinet_lines + p.blues, max_off=30.0), L)
                blue = cabinet_line(bands, L) if p.blues else (None, [], 0.0, False)
                stop = next((b for b in bands if cabinet_stops(p, sd, b)), None)
                if blue[2] >= 0.5 or blue[3]:
                    line, steps, cover, partly = blue
                elif stop:
                    line, steps, cover, partly = stop, [], stop["cover"], True
            rows.append(dict(piece=p, side=sd, length=L, role=sd.role, cab=line["lines"][0] if line else None, cab_cover=cover, partly=partly,
                             steps=[cabinet_step(sd, b, line) for b in steps] if cover >= 0.5 else [],
                             dws=[dishwasher_line(sd, b, beside[id(b)], line) for b in dws]))
    return rows


SEATING_MIN = 6.0          # in, an island side overhanging this much is a seating side
SEATING_ANY = 7.0          # in, on any top: an overhang more than this is seating space, by design (the shop, 2026-12-11)
BIG_OVERHANG = 8.0         # in, R1b: an overhang over this is shown on the picture and in the post (the shop, 2026-12-07)
NOT_PARALLEL = 0.125       # in, an island side whose overhang varies more than this: the cabinet line is not parallel
KITCHEN_DEPTH = (24.0, 27.0)   # in, tops against a wall this deep, with a sink cabinet: a kitchen when the file has no area name


def is_island(piece):
    """An island: a top that touches no wall (no red edge), with cabinet lines drawn inside."""
    return piece.kind == "top" and not piece.hangs and bool(piece.cabinet_lines) and not any(s.color == "red" for s in piece.sides)


def sheet_side(sd):
    """'left' / 'right' / 'top' / 'bottom', as drawn on the sheet: an island has no fixed front."""
    nx, ny = sd.normal
    return ("bottom" if ny < 0 else "top") if abs(ny) >= abs(nx) else ("right" if nx > 0 else "left")


def overhang_text(lo, hi):
    """'27" (26.953–27.047)', '13/16" (0.835)', or a range when the cabinet line is not parallel: '1"–1 13/16" (1.000–1.787)'."""
    if hi - lo > NOT_PARALLEL:
        return f"{inch(lo)}–{inch(hi)} ({lo:.3f}–{hi:.3f})"
    dec = f"{lo:.3f}" if f"{lo:.3f}" == f"{hi:.3f}" else f"{lo:.3f}–{hi:.3f}"
    return f"{inch((lo + hi) / 2)} ({dec})"


def island_overhangs(pieces, rows):
    """Island overhang (shop rule, 2026-11-30): for every island, the overhang on each polished side, from the edge to
    the cabinet line inside. Reported, not judged: islands are not held to the kitchen front or exposed-side standards."""
    out = []
    for p in pieces:
        if not is_island(p):
            continue
        sides = []
        for r in (x for x in rows if x["piece"] is p):
            sd = r["side"]
            name = sheet_side(sd)
            if not on_cabinet(r):
                sides.append(dict(side=name, length=sd.length, min=None, max=None, seating=False, parallel=None,
                                  short=f"{name}: no cabinet line"))
                continue
            lo, hi = r["cab"][1], r["cab"][2]
            parallel = hi - lo <= NOT_PARALLEL
            seating = (lo + hi) / 2 >= SEATING_MIN
            value = inch((lo + hi) / 2) if parallel else f"{inch(lo)}–{inch(hi)}"
            sides.append(dict(side=name, length=sd.length, min=lo, max=hi, seating=seating, parallel=parallel,
                              short=f"{name} {value}" + (" (seating)" if seating else "")
                              + ("" if parallel else " (cabinet line not parallel)")))
        out.append(dict(piece=p.label, sides=sides, _piece=p))
    return out


def island_lines(isl):
    lines = []
    for s in isl["sides"]:
        head = f"{s['side'].capitalize()} side ({inch(s['length'])})"
        if s["min"] is None:
            lines.append(f"{head}: no cabinet line inside it (overhang not added, above).")
            continue
        lines.append(f"{head}: {overhang_text(s['min'], s['max'])}"
                     + (", seating side" if s["seating"] else "")
                     + ("; the cabinet line is not parallel to this edge" if not s["parallel"] else "") + ".")
    return lines


APPLIANCE_EDGE = 12.0      # in: a yellow edge this long stands against a range or a dishwasher; the flat polish at the end of a hearth is 1 1/2"


def guess_job_type(job, pieces, subject=None, beside=()):
    """The job type where the file's name gives none: it names no area, or one the agent does not know (often the customer's, behind the builder's:
    "builder - jane doe", Task 84). First the email's subject, where it names one room, and not that of another drawing of the email (beside); then a
    yellow edge or a cooktop: a kitchen; then a sink cabinet with tops against a wall that are kitchen depth (KITCHEN_DEPTH), measured from each front
    edge to the wall behind it: a kitchen. What stays unknown goes by the kitchen's numbers (OTHER in rule_overhang)."""
    if job["type"]:
        return
    said = [kind for kind, words in SUBJECT_ROOMS.items() if re.search(words, (subject or "").lower())]
    if len(said) == 1 and not (job["area"] and any(job_from_filename(b)["type"] == said[0] for b in beside)):
        job.update(type=said[0], found="email subject")
        return
    tops = [p for p in pieces if p.kind == "top" and not p.hangs]
    if any(s.color == "yellow" and s.chord >= APPLIANCE_EDGE for p in tops for s in p.sides) or any(lp["kind"] == "cooktop" for p in tops for lp in p.inner_loops):
        job.update(type="kitchen", guessed=True, found="guess", depths=None)
        return
    walled = [p for p in tops if not is_island(p) and any(s.color == "red" for s in p.sides)]
    depths = [sd.depth_behind for p in walled for sd in p.sides
              if sd.role == "front" and sd.behind is not None and sd.behind.color == "red" and sd.depth_behind]
    sink = any(not c.get("cooktop") for p in pieces if p.kind == "top" for c in p.sink_cabinets)
    if sink and depths and all(KITCHEN_DEPTH[0] <= d <= KITCHEN_DEPTH[1] for d in depths):
        job.update(type="kitchen", guessed=True, found="guess", depths=(min(depths), max(depths)))


def type_notes(job):
    """R1: what the full report says of a job type that was guessed, or that nothing gives."""
    if job["type"] and not job.get("guessed"):
        return []
    named = f'the area "{job["area"]}" is not one the agent knows' if job["area"] else "no area name in the file name"
    if not job["type"]:
        return [Finding("R1", "NOTE", "job", f"job type not known ({named})", [
            "Its overhangs are held to the kitchen's numbers, and a short front is a WARNING at most."])]
    if job.get("depths"):
        lo, hi = job["depths"]
        why = (f"The job has a sink cabinet, and its tops against a wall are {inch(lo)}" + (f"–{inch(hi)}" if inch(hi) != inch(lo) else "")
               + f" deep ({lo:.3f}" + (f"–{hi:.3f}" if f"{hi:.3f}" != f"{lo:.3f}" else "") + "), kitchen depth.")
    else:
        why = "The drawing has a range opening or a cooktop."
    return [Finding("R1", "NOTE", "job", f"job type guessed: kitchen ({named})", [f"{why} Kitchen overhang standards are applied."])]


def overhang_end(r, rs, good):
    """R1: a green edge with no cabinet line inside it that turns off a front at a corner, lies wholly between that front
    and the front's cabinet line carried on, and is no longer than that overhang (+ OVERHANG_END_TOL) is the end of the
    front's overhang, not a missing cabinet line (the shop, 2026-12-09: "Sometime overhangs are 6" which is fine").
    Returns (the front's row, the overhang at that corner) or None. Islands are left to R1i."""
    p, sd = r["piece"], r["side"]
    if is_island(p):
        return None
    k = next(i for i, x in enumerate(p.sides) if x is sd)
    for nb in (p.sides[k - 1], p.sides[(k + 1) % len(p.sides)]):
        f = next((x for x in rs if x["side"] is nb), None)
        if f is None or f not in good or f["role"] != "front":
            continue
        (a0, a1), (e0, e1) = f["cab"][3], f["cab"][5]
        u, n_in = nb.direction, (-nb.normal[0], -nb.normal[1])

        def behind(q):                    # (along the front, in from the front, the cabinet line carried on at that point)
            a = dot(sub(q, nb.p0), u)
            line = e0 if abs(a1 - a0) < 1e-9 else e0 + (e1 - e0) * (a - a0) / (a1 - a0)
            return a, dot(sub(q, nb.p0), n_in), line
        if not all(-JOIN_TOL <= t <= line + JOIN_TOL for _, t, line in map(behind, resample(sd.path(), 0.1))):
            continue
        corner = sd.p0 if min(dist(sd.p0, nb.p0), dist(sd.p0, nb.p1)) <= min(dist(sd.p1, nb.p0), dist(sd.p1, nb.p1)) else sd.p1
        oh = behind(corner)[2]
        if sd.chord <= oh + OVERHANG_END_TOL:
            return f, oh
    return None


def tell_front(open_, std):
    """R1 (Task 83, the shop's yes of 2026-12-24): the two or three open edges of a small top (three: Task 84), of which any could be the front. One at
    the front's standard (1 1/2" to 1 3/4"), the others at an exposed end's (3/4" to 1 1/8"): that tells which is which, all are right, and nothing is
    asked."""
    fronts = [r for r in open_ if at_front(r["cab"][0], std)]
    if len(fronts) == 1 and all(at_end(r["cab"][0]) for r in open_ if r is not fronts[0]):
        for r in open_:
            r["role"] = r["side"].role = "front" if r is fronts[0] else "side"
            r["side"].sure = True


def at_front(oh, std):
    """An overhang as a front's should be: the standard, up to 1/4" more."""
    return std - OVERHANG_TOL <= oh and round16(oh) <= std + FRONT_OVER_OK


def at_end(oh):
    """An overhang as an exposed side's should be: 3/4" to 1 1/8"."""
    return SIDE_OVERHANG[0] - OVERHANG_TOL <= oh and round16(oh) <= SIDE_OVERHANG[1]


def exposed_sides(rs, good, std):
    """R1 (Task 84; ASSUMED, not confirmed by the shop yet): edges read as a front that stand for an exposed side. In a top that has a front at its
    standard, 3/4" to 1 1/8" is right
    - on an edge that is not in one run with such a front, but round an outside corner from it: the back and the far end of a peninsula (never one
      that faces the same way as that front, with a wall a counter's depth behind it: the front of a cabinet that stands forward);
    - on the last stretch of a front that steps out round a panel, whose own line is short (three kitchens and a bar have 1" there)."""
    fronts = [r for r in rs if r in good and r["role"] == "front"]
    right = [r["side"] for r in fronts if at_front(r["cab"][0], std)]
    if not right:
        return []
    p = rs[0]["piece"]
    ccw, runs = chain_ccw(p.segs), set()
    for j, sd in enumerate(p.sides):
        if any(sd is s for s in right):
            runs |= {id(s) for step in (-1, 1) for s in run_from(p.sides, j, step, ccw)}

    def forward(sd):
        return counter_front(sd) and any(dot(sd.normal, f.normal) > 0.9 for f in right)
    return [r for r in fronts if at_end(r["cab"][0]) and (id(r["side"]) not in runs and not forward(r["side"])
                                                          or r["side"].panel and r["cab"][4].length <= PANEL_LONG)]


BARE_DEPTHS = ((20.75, 21.75), (23.75, 24.75))     # in, R1 (Task 84; ASSUMED, not confirmed by the shop yet): how deep a top is, front to wall, whose overhang
                           # was not added: a vanity cabinet is 21" deep, a kitchen's 24". The vanity the shop named as the case for it is 21 5/16"
STRIP_DEPTH = 10.0         # in: a green edge nearer than this to the wall behind it runs along a ledge or a strip, which stands on no cabinet


def wall_depth(r):
    """How deep the top is behind a green edge, up to the wall there; None where no wall is."""
    sd = r["side"]
    return sd.depth_behind if sd.behind is not None and sd.behind.color == "red" else None


WALL_THICK = (3.0, 8.0)    # in, R1: a wall that ends under a top is this thick, as it is written
WALL_LINE = 6.0            # in: its black line comes this near to its end ...
WALL_LEVEL = 0.25          # in: ... and lies this near to where its red line would run on


def round_a_wall(p, r):
    """R1 (the shop, 2026-12-26, on a green edge 5 1/16" past a black line, where a wall ends: "There should not be any alarm"): a top that goes round the
    end of a wall is flush there with the wall's other face. The green edge ends at a red one that goes into the stone, that one leads to the wall's own
    red line, which goes on away from the edge, and the black line inside the edge carries that line on: it is the wall's, no cabinet's, and what lies
    past it is as wide as the wall is thick. How thick (measured between the wall's red line and the edge, so a radius between them does no harm), or None."""
    sides, sd, (_, _, _, along, _, offs) = p.sides, r["side"], r["cab"]
    big = [s for k, s in enumerate(sides) if s is sd or not corner_bit(sides, k)]
    k = next(i for i, s in enumerate(big) if s is sd)
    for way, off, short in ((1, offs[1], sd.chord - along[1]), (-1, offs[0], along[0])):       # its two ends
        end, face = big[(k + way) % len(big)], big[(k + 2 * way) % len(big)]
        thick = -dot(sub(face.p0 if way > 0 else face.p1, sd.p0), sd.normal)
        if end.color == face.color == "red" and WALL_THICK[0] <= round16(thick) <= WALL_THICK[1] and round16(short) <= WALL_LINE \
                and round16(abs(off - thick)) <= WALL_LEVEL and -way * dot(end.direction, sd.normal) > 0.95 and dot(face.direction, sd.direction) > 0.95:
            return thick
    return None


def rule_overhang(pieces, rows, job):
    """R1. Front: 1 1/2" on a kitchen and a vanity (the shop, 2026-12-10). Kitchen: longer is fine for seating (NOTE),
    shorter critical. Vanity: longer a NOTE (customers sometimes ask for more), shorter a WARNING. Exposed side of either:
    3/4" to 1 1/8" as it is written (to 1/16"), so "1 1/8", max 1 1/8"" never comes; more is a WARNING, less a NOTE. A bar has
    no set rule: every overhang reported, none judged; a bench and a shelf the same. A laundry, a mud room and the pieces beside a range: as a
    kitchen. An area the agent does not know, or that nothing names (Task 84): the kitchen's numbers, but a short front is a WARNING at most.
    No cabinet line inside the edge: the overhang was not added, a CRITICAL, only where the top is as deep as a bare cabinet (BARE_DEPTHS, Task 84);
    everywhere else it is asked."""
    findings, fixes = [], []
    like = OVERHANG_AS.get(job["type"], job["type"]) or OTHER         # Task 82: whose rule it goes by; the words of a finding name that one
    kitchen, bar = like == "kitchen", like == "bar"
    std = STD_OVERHANG.get("kitchen" if like == OTHER else like)
    certain = kitchen and (not job.get("guessed") or bool(job.get("depths")) and not job["area"])     # not guessed over a name the agent does not know
    lo_side, hi_side = SIDE_OVERHANG
    good = [r for r in rows if on_cabinet(r)]
    by_piece = {}
    for r in rows:
        by_piece.setdefault(id(r["piece"]), []).append(r)
    findings += type_notes(job)

    for rs in by_piece.values():
        p = rs[0]["piece"]
        missing, ends = [], []
        for r in (x for x in rs if x not in good):
            end = overhang_end(r, rs, good)
            if end:
                r["verdict"], r["end_of"] = "overhang end", end
                ends.append(r)
            else:
                missing.append(r)
        ok_lines, bar_lines = [], []
        unsure = [r for r in rs if r in good and not r["side"].sure and r["role"] in ("front", "side")]
        if not bar and not is_island(p):
            if len(unsure) in (2, 3):
                tell_front(unsure, std)
                if p.turned:
                    turned_names(p)
            for r in exposed_sides(rs, good, std):
                r["role"] = r["side"].role = "side"
        if ends:
            findings.append(Finding("R1", "INFO", p.label, "end of the " + " and ".join(dict.fromkeys(f"{inch(r['end_of'][1])}" for r in ends))
                                    + " overhang, no cabinet behind it", [
                f"{side_tag(r['side']).capitalize()}, green: no cabinet line inside it. It turns off the {side_tag(r['end_of'][0]['side'])}, "
                f"inside that edge's {inch(r['end_of'][1])} ({r['end_of'][1]:.3f}) overhang: the end of the overhang, not a missing "
                "cabinet line. Nothing added to the size." for r in ends], at=ends[0]["side"].middle))
        if is_island(p):
            for r in rs:
                if r in good:
                    r["verdict"] = "island"
            isl = next(i for i in island_overhangs([p], rs))
            findings.append(Finding("R1", "NOTE", p.label, "island overhang", island_lines(isl), at=centre(p)))
        for r in (x for x in rs if x in good and not is_island(p)):
            oh, sd = r["cab"][0], r["side"]
            what = "front" if r["role"] == "front" else "exposed side"
            where = f"{side_tag(sd).capitalize()}, {what}"
            r["verdict"], wall = "ok", round_a_wall(p, r)
            if wall:
                r["verdict"] = "round a wall"
                findings.append(Finding("R1", "INFO", p.label, f"{sd.name} goes round the end of a wall {inch(wall)} thick, flush with its other face", [
                    f"{where}: the black line {r['cab'][1]:.3f}-{r['cab'][2]:.3f} inside it carries on from the wall's red line. It is the wall's, not a "
                    "cabinet's: no overhang to judge."], at=sd.middle))
            elif bar:                                    # no set rule: reported, never judged
                r["verdict"] = job["type"]
                bar_lines.append(f"{where}: {inch(oh)} ({r['cab'][1]:.3f}-{r['cab'][2]:.3f}) past the cabinet line.")
            elif (p.peninsula and oh >= SEATING_MIN) or oh > SEATING_ANY:
                # seating space, by design (the shop, 2026-12-11): on a peninsula from 6"; on any top over 7" ("whenever there
                # is and overhang greater than 7 " it is seating space. Agent must just relfect the overhang without any questions")
                r["verdict"] = "seating"
                lo, hi = r["cab"][1], r["cab"][2]
                size = inch(oh) if hi - lo <= NOT_PARALLEL else f"{inch(lo)}–{inch(hi)}"
                why = (f"on a peninsula: seating space, by design (an overhang of {inch(SEATING_MIN)} or more on a peninsula)"
                       if p.peninsula and oh >= SEATING_MIN else f"more than {inch(SEATING_ANY)}: seating space, by design")
                findings.append(Finding("R1", "INFO", p.label, f"seating overhang {size} ({p.label}, {sd.name})", [
                    f"{where}: {overhang_text(lo, hi)} past the cabinet line, {why}. Not judged."], at=sd.middle))
            elif r["role"] == "side":
                # shop rules: an exposed side is 3/4" to 1 1/8" (2026-12-23; a kitchen's and a vanity's alike, 2026-12-10)
                if round16(oh) > hi_side:
                    if not sd.sure and oh >= std - OVERHANG_TOL:
                        r["verdict"] = "front or side?"
                        findings.append(Finding("R1", "CHECK", p.label, f"{sd.name} overhang is {inch(oh)}: front or exposed side?", [
                            f"{where}: right for a front, more than {inch(hi_side)} for an exposed side. "
                            "On a piece this small the agent cannot tell which of the two this edge is."], at=sd.middle,
                            email=mail("Exposed end", f"**{inch(oh)}** · front or exposed side?", sd.name)))
                    else:
                        r["verdict"] = "side too wide"
                        findings.append(Finding("R1", "WARNING", p.label, f"{sd.name} overhang is {inch(oh)} on an exposed side, more than {inch(hi_side)}", [
                            f"{where}: green edge is {r['cab'][1]:.3f}-{r['cab'][2]:.3f} in past the cabinet line. "
                            f"On {'an' if like == OTHER else f"a {like}'s"} exposed side anything bigger than {inch(hi_side)} is flagged."], at=sd.middle,
                            email=mail("Exposed end", f"**{inch(oh)}** · max {inch(hi_side)}", sd.name)))
                elif oh < lo_side - OVERHANG_TOL:
                    r["verdict"] = "side under 3/4 in"
                    findings.append(Finding("R1", "NOTE", p.label, f"{sd.name} overhang is {inch(oh)} on an exposed side, under {inch(lo_side)}", [
                        f"{where}: green edge is {r['cab'][1]:.3f}-{r['cab'][2]:.3f} in past the cabinet line. "
                        f"On an exposed side {inch(SIDE_STD)} is the standard, and {inch(lo_side)} to {inch(hi_side)} is fine."], at=sd.middle,
                        email=mail("Exposed end", f"**{inch(oh)}** · min {inch(lo_side)}", sd.name)))
                elif kitchen:
                    ok_lines.append(f"{where}: {inch(oh)} overhang. Not more than {inch(hi_side)}, correct for a kitchen's exposed side.")
                else:
                    ok_lines.append(f"{where}: {inch(oh)} overhang. On an exposed side {inch(SIDE_STD)} is the standard, "
                                    f"and {inch(lo_side)} to {inch(hi_side)} is fine.")
            elif oh < std - OVERHANG_TOL:
                if kitchen and not sd.sure and round16(oh) <= hi_side:
                    r["verdict"] = "front or side?"
                    findings.append(Finding("R1", "CHECK", p.label, f"{sd.name} overhang is {inch(oh)}: front or exposed side?", [
                        f"{where}: short for a front ({inch(std)}), right for an exposed side. "
                        "On a piece this small the agent cannot tell which of the two this edge is."], at=sd.middle,
                        email=mail("Front overhang", f"**{inch(oh)}** · front or exposed side?", sd.name)))
                    continue
                r["verdict"] = "short"
                if certain:
                    findings.append(Finding("R1", "CRITICAL", p.label, f"{sd.name} overhang is {inch(oh)}, standard for a {like} is {inch(std)}",
                                            [f"{where}: green edge is {r['cab'][1]:.3f}-{r['cab'][2]:.3f} in past the cabinet line, {inch(std - oh)} short."],
                                            at=sd.middle, email=mail("Front overhang", f"**{inch(oh)}** · standard {inch(std)}", sd.name)))
                else:                                    # a vanity: not critical, 1" is wanted there at times; and a type the agent only guessed
                    findings.append(Finding("R1", "WARNING", p.label, f"{sd.name} overhang is {inch(oh)}, standard {inch(std)}",
                                            [f"{where}: green edge is {r['cab'][1]:.3f}-{r['cab'][2]:.3f} in past the cabinet line, "
                                             f"{inch(std - oh)} short of the {inch(std)} standard for a {'' if like == OTHER else f"{like}'s "}front."],
                                            at=sd.middle, email=mail("Front overhang", f"**{inch(oh)}** · standard {inch(std)}", sd.name)))
            elif round(oh * 16) / 16 > std + FRONT_OVER_OK:
                r["verdict"] = "long"
                if oh > BIG_OVERHANG:
                    continue                       # R1b shows it, on the picture and in the post
                seats = job["type"] in ("kitchen", None)     # nobody sits in a laundry, a mud room or beside a range
                why = "fine if it is seating space" if seats else f"customers sometimes ask for more than the {inch(std)} standard"
                findings.append(Finding("R1", "NOTE", p.label, f"{sd.name} overhang is {inch(oh)}", [f"{where}: {why}."], at=sd.middle,
                                        email=mail("Front overhang", f"**{inch(oh)}** · standard {inch(std)}"
                                                   + (", fine for seating" if seats else ", if the customer asked"), sd.name)))
            elif oh > std + OVERHANG_TOL:                # up to 1/4" over: at the standard (2026-12-11)
                ok_lines.append(f"{where}: {inch(oh)} overhang, no more than {inch(FRONT_OVER_OK)} over the {inch(std)} "
                                "standard: as it should be.")
            else:
                ok_lines.append(f"{where}: {inch(oh)} overhang, standard.")
        if ok_lines:
            findings.append(Finding("R1", "INFO", p.label, "overhang as it should be", ok_lines, at=centre(p)))
        if bar_lines:
            findings.append(Finding("R1", "INFO", p.label, f"{job['type']} overhang (a {job['type']} has no set rule)", bar_lines, at=centre(p)))
        steps = [s for r in rs if r in good for s in r.get("steps", [])]
        if steps:                                  # the cabinet line drops or steps back along part of an edge (2026-12-10)
            findings.append(Finding("R1", "INFO", p.label, steps[0]["text"] if len(steps) == 1 else
                                    f"the cabinet line steps in {len(steps)} places", [step_line(s) for s in steps], at=steps[0]["at"]))
        for dw in (d for r in rs if r in good for d in r.get("dws", [])):      # the dishwasher (2026-12-11)
            names = end_names(dw["side"])
            findings.append(Finding("R1", "INFO", p.label, dw["text"], [
                f"{side_tag(dw['side']).capitalize()}: a black line {span_text(dw['lo'], dw['hi'])} in from the edge for "
                f"{inch(dw['length'])} ({dw['length']:.3f}), {inch(dw['a0'])} to {inch(dw['a1'])} from the {names[0]}, "
                f"starting beside the sink box: the dishwasher, which stands further forward than the cabinets. Not a step "
                f"in the cabinet line, which is {inch(dw['cab'])} ({dw['cab']:.3f}) in. For information."], at=dw["at"]))
        if not missing:
            continue
        if bar:                                          # no cabinet line, and none needed: no corrected sizes
            for r in missing:
                r["verdict"] = f"{job['type']}, no cabinet line"
            why = {"bench": "a bench has no cabinet under it", "shelf": "a shelf stands on no cabinet"}.get(job["type"], "a bar has no set rule")
            findings.append(Finding("R1", "INFO", p.label, f"no cabinet line ({why})", [
                f"{side_tag(r['side']).capitalize()}, green: no black cabinet line inside it." for r in missing], at=missing[0]["side"].middle))
            continue
        fronts = [r for r in missing if r["role"] == "front"]
        ledges = [r for r in fronts if (wall_depth(r) or STRIP_DEPTH) < STRIP_DEPTH] if not p.cabinet_lines and not p.sink_cabinets else []
        if ledges:                                       # a ledge or a strip (Task 84): its short ends too, all of it when it has no deeper front
            if not any(r["length"] >= STRIP_DEPTH for r in fronts if all(r is not x for x in ledges)):
                ledges = missing
            for r in ledges:
                r["verdict"] = "strip, no cabinet line"
            findings.append(Finding("R1", "INFO", p.label, "no cabinet line (a ledge or a strip stands on no cabinet)", [
                f"{side_tag(r['side']).capitalize()}, green: no black cabinet line inside it." for r in ledges], at=ledges[0]["side"].middle))
            missing = [r for r in missing if all(r is not x for x in ledges)]
            fronts = [r for r in missing if r["role"] == "front"]
            if not missing:
                continue
        missing.sort(key=lambda r: r["role"] != "front")
        names, row = join_names([r["side"].name for r in missing]), "Front overhang" if fronts else "Exposed end"
        bare = next((d for d in map(wall_depth, fronts) if d and any(a <= d <= b for a, b in BARE_DEPTHS)), None)
        if bare is None:                                 # no line, and nothing that says the overhang is missing: asked
            for r in missing:
                r["verdict"] = "cabinet line not drawn"
            deep = next(filter(None, map(wall_depth, fronts)), None)
            findings.append(Finding("R1", "WARNING", p.label, f"no cabinet line on the {names}: was the overhang added?", [
                f"{side_tag(r['side']).capitalize()}, green: no black cabinet line inside it." for r in missing] + ([
                    f"The top is {inch(deep)} deep there ({deep:.3f}), front to wall; a bare vanity cabinet is 21\", a kitchen's 24\"."] if deep else []),
                at=missing[0]["side"].middle, email=mail(row, f"no cabinet line on the {names}. Overhang added?", asks="overhang",
                                                         many="no cabinet line on {tops} tops. Overhang added?")))
            continue
        lines = [f"{side_tag(r['side']).capitalize()}, green: no black cabinet line inside it, so this green edge is the cabinet line."
                 for r in missing] + [f"The top is {inch(bare)} deep ({bare:.3f}), front to wall: the depth of a bare cabinet."]
        for r in missing:
            r["verdict"] = "no cabinet line"
        fx = dict(piece=p, sides=[r["side"] for r in missing], add=std, dims=[], splashes=[])
        # each edge by its own standard: an exposed side by the least that is fine, 3/4", on a vanity and on a kitchen
        # (the shop, 2026-12-10: "sides for kitchen is normal withing 3/4 to 1" for kitchen as well")
        fx["adds"] = {id(r["side"]): lo_side if r["role"] == "side" else std for r in missing}
        for d in p.dims:
            if d.measured is None:
                continue
            more = sum(fx["adds"][id(sd)] for sd in fx["sides"] if (d.axis == "x") == (abs(sd.normal[0]) > abs(sd.normal[1])))
            if more:
                fx["dims"].append((d, d.measured + more))
        added, kind = list(dict.fromkeys((r["role"] == "side", fx["adds"][id(r["side"])]) for r in missing)), "" if like == OTHER else f"{like} "
        each = (f"{inch(added[0][1])} {kind}overhang added per missing edge" if len({v for _, v in added}) == 1
                else f"{kind}overhang added: " + " and ".join(f"{inch(v)} at {'an exposed side' if side else 'a front'}" for side, v in sorted(added)))
        lines.append("Corrected size: " + ", ".join(f"{d.text.strip()}\" -> {inch(new)}" for d, new in fx["dims"]) + f"  ({each})")
        fixes.append(fx)
        findings.append(Finding("R1", "CRITICAL", p.label, "overhang not added", lines, at=missing[0]["side"].middle,
                                email=mail(row, f"no overhang added at the {names}", many="no overhang added on {tops} tops")))
    return findings, fixes


def side_outlined(r):
    """An exposed side wider than its standard 1" and still fine (up to 1 1/8"): the pictures outline its number."""
    return r["role"] == "side" and r.get("verdict") == "ok" and round16(r["cab"][0]) > SIDE_STD


def overhang_shown(r):
    """An overhang as the pictures and the email's list write it: the one number R1 goes by when it is outlined, else the smallest and the
    largest where the cabinet line is not parallel."""
    return inch(r["cab"][0]) if side_outlined(r) else span(r["cab"][1], r["cab"][2])


def splash_followups(pieces, fixes, findings):
    """Which top a splash stands on, or a strip hangs from; and one that ends flush with a corrected edge has to grow with it."""
    tops = [p for p in pieces if p.kind == "top" and not p.hangs]
    for sp in (p for p in pieces if p.kind == "splash"):
        sminx, sminy, smaxx, smaxy = sp.bbox
        lo, hi = (sminx, smaxx) if sp.horizontal else (sminy, smaxy)
        cands = []
        for t in tops:                           # the top it belongs to: the one whose run contains it, nearest to it
            b = t.bbox
            tlo, thi = (b[0], b[2]) if sp.horizontal else (b[1], b[3])
            if lo >= tlo - 0.5 and hi <= thi + 0.5:
                cands.append((t.poly.distance(sp.poly), t, tlo, thi))
        if not cands:
            continue
        _, top, tlo, thi = min(cands, key=lambda c: c[0])
        sp.belongs_to = top
        fx = next((f for f in fixes if f["piece"] is top), None)
        if not fx:
            continue
        grow, why, ends = 0.0, [], []
        for sd in fx["sides"]:
            runs_x = abs(sd.normal[0]) > abs(sd.normal[1])              # an end side (left/right) vs front/back
            if sp.horizontal != runs_x:
                continue
            at_hi = (sd.normal[0] > 0) if runs_x else (sd.normal[1] > 0)
            end_s, end_t = (hi, thi) if at_hi else (lo, tlo)
            if abs(end_s - end_t) <= FLUSH_TOL:
                grow += fx["adds"][id(sd)]
                ends.append((sd.normal, fx["adds"][id(sd)]))
                why.append(f"its end is flush with the top's {sd.name} ({abs(end_s - end_t):.3f} in apart)")
        if grow:
            length = max(s.length for s in sp.sides)
            fx["splashes"].append(dict(piece=sp, ends=ends))          # for the zoomed photo: which end, and how much further
            findings.append(Finding("R1", "CRITICAL", top.label, f"{sp.shown} must grow with the corrected edge",
                                    [f"{sp.label}: {inch(length)} -> {inch(length + grow)}, because " + " and ".join(why) + "."],
                                    at=centre(sp), email=mail("Mitered edges" if sp.hangs else "Splashes",
                                                              f"{sp.shown + ' ' if sp.hangs else ''}length {inch(length)} → **{inch(length + grow)}**")))


def cut_lines(data, piece):
    """Green lines of a sink / cooktop cut-out: on a cut-out layer, or a green loop drawn inside the piece."""
    near = piece.poly.buffer(0.1)
    segs = [s for s in data["segs"] if s.layer in piece.cutouts and s.color == "green" and near.contains(Point(s.mid))]
    for lp in piece.inner_loops:
        if "green" in lp["colors"]:
            segs += lp["segs"]
    return segs


def sink_setbacks(data, pieces):
    rows = []
    for p in pieces:
        if p.kind != "top":
            continue
        segs = cut_lines(data, p)
        if not segs:
            continue
        g = unary_union([LineString(s.points(0.01)) for s in segs])
        row = dict(piece=p, cut=g)
        for sd in p.sides:
            row[sd.name] = sd.line.distance(g)
        rows.append(row)
    return rows


def sink_followups(data, pieces, fixes, findings):
    rows = sink_setbacks(data, pieces)
    for fx in fixes:
        r = next((x for x in rows if x["piece"] is fx["piece"]), None)
        front = next((sd for sd in fx["sides"] if sd.name == "front" or fx["piece"].turned and sd.role == "front"), None)
        if not r or front is None:
            continue
        out = fx["adds"][id(front)]                  # how far the front edge moves out
        now, after = r[front.name], r[front.name] + out
        others = [x for x in rows if x["piece"] is not fx["piece"] and "front" in x]
        txt = (f"Cut line is {inch(now)} from the drawn front edge. Once the edge moves out {inch(out)} it will be "
               f"{inch(after)} from the real front edge unless the sink moves forward too.")
        if others:
            txt += " Other tops in this job: " + ", ".join(f"{x['piece'].label} {inch(x['front'])}" for x in others) + "."
        fx["sink"] = (now, after)
        findings.append(Finding("R1", "CHECK", fx["piece"].label, "sink setback changes with the corrected front edge", [txt],
                                at=front.middle, email=mail("Sink", f"setback {inch(now)} → **{inch(after)}** once the front moves out")))
    return rows


# ----------------------------------------------------------------------------
# R1b - overhang over 8" (the shop, 2026-12-07: "Whenever overhang is greater than 8 inches I need agent to reflect it
# on the drawing."). Information, every green edge but an island's (R1i shows every island side).
# ----------------------------------------------------------------------------
def end_names(sd):
    """Names of an edge's two ends as drawn, (end at p0, end at p1): left/right, or top/bottom for an upright edge."""
    u = sd.direction
    if abs(u[0]) >= abs(u[1]):
        return ("left end", "right end") if u[0] > 0 else ("right end", "left end")
    return ("bottom end", "top end") if u[1] > 0 else ("top end", "bottom end")


def big_overhangs(rows):
    out = []
    for r in rows:
        p, sd, cab = r["piece"], r["side"], r["cab"]
        if is_island(p) or not on_cabinet(r) or cab[0] <= BIG_OVERHANG:
            continue
        (e0, e1), names = cab[5], end_names(sd)
        if abs(e0 - e1) > SETBACK_ENDS:
            (n1, a), (n2, b) = sorted(((names[0], e0), (names[1], e1)), key=lambda t: t[1])
            text, short = f"{inch(a)} ({n1}, {a:.3f}) to {inch(b)} ({n2}, {b:.3f})", f"{inch(a)}–{inch(b)}"
        else:
            dec = f"{cab[1]:.3f}" if f"{cab[1]:.3f}" == f"{cab[2]:.3f}" else f"{cab[1]:.3f}–{cab[2]:.3f}"
            text, short = f"{inch((cab[1] + cab[2]) / 2)} ({dec})", inch((cab[1] + cab[2]) / 2)
        out.append(dict(piece=p, side=sd, verdict=r.get("verdict"), mean=cab[0], min=cab[1], max=cab[2], ends=(e0, e1), text=text, short=short,
                        post=f"{short} on the {p.label} ({sd.name})"))
    return out


def rule_big_overhangs(bigs, findings):
    for b in bigs:
        sd = b["side"]
        findings.append(Finding("R1b", "INFO", b["piece"].label, f"overhang over 8\": {b['short']} on the {sd.name}", [
            f"{side_tag(sd).capitalize()}: the green edge is {b['text']} past the cabinet line, more than 8\". Shown on the picture."],
            at=sd.middle, email=mail("Front overhang", f"**{b['short']}** · over 8\"", sd.name) if b["verdict"] == "long" else None))


def big_json(b):
    return dict(piece=b["piece"].label, edge=b["side"].name, min=round(b["min"], 3), max=round(b["max"], 3),
                ends=[round(b["ends"][0], 3), round(b["ends"][1], 3)], text=b["text"], short=b["post"])


# ----------------------------------------------------------------------------
# R1r - raised bars (the shop, 2026-12-10: "the piece on far left is the bar. It is a raised bar ... of course there should
# not be a cabinet line"). A ledge on a knee wall: no cabinet stands under it, so R1 does not judge it.
# ----------------------------------------------------------------------------
def inward_depth(piece, sd):
    """From the middle of a side, square into the piece, to the outline on the far side (None when nothing is hit)."""
    m, n_in = sd.middle, (-sd.normal[0], -sd.normal[1])
    ray = LineString([(m[0] + 0.05 * n_in[0], m[1] + 0.05 * n_in[1]), (m[0] + 600 * n_in[0], m[1] + 600 * n_in[1])])
    hit = ray.intersection(piece.poly.exterior)
    pts = [g.coords[0] for g in getattr(hit, "geoms", [hit]) if not g.is_empty]
    return min(dist(q, m) for q in pts) if pts else None


def bar_word(job, texts, subject=None, email_text=None):
    """The first raised-bar word (BAR_WORDS, as a whole word or its plural) in the file name, the email subject, the
    email text or the drawing's text: (word, where), or (None, None)."""
    for where, text in (("file name", job["name"]), ("email subject", subject), ("email text", email_text),
                        ("drawing", " / ".join(texts))):
        low = (text or "").lower()
        for w in BAR_WORDS:
            if re.search(r"\b" + r"\s*".join(w.split()) + r"s?\b", low):
                return w, where
    return None, None


def raised_bars(data, pieces, rows, job, subject=None, email_text=None):
    """R1r: every top shaped like a raised bar, and what confirms it.
    The shape: no more than BAR_MAX_DEPTH deep (on an L, each leg); green on every side at least twice the depth long;
    nothing inside (sink box or cabinet, cut-out, loop, hole, centre line) but the knee wall.
    Confirmed by, in this order: the knee wall drawn inside (from each long side a black line, a second one KNEE_WALL
    further in, then the far edge); a loose black outline beside it (KNEE_WALL wide, from 0.8 of the top's length to 1"
    longer, parallel, within KNEE_WALL_NEAR: the nearest); a word (BAR_WORDS). Otherwise "shape only".
    The rows of every raised bar get the verdict "raised bar": R1 does not judge them."""
    word, word_at = bar_word(job, [t["plain"] for t in data.get("texts", [])], subject, email_text)
    out = []
    for p in pieces:
        if (p.kind != "top" or p.hangs or p.sink_cabinets or p.sink_boxes or p.cutouts or p.inner_loops or p.holes or p.centerlines
                or len(p.sides) < 3):
            continue
        deep = {id(sd): inward_depth(p, sd) for sd in p.sides}
        legs = [deep[id(sd)] for sd in p.sides if deep[id(sd)] and sd.chord >= 2 * deep[id(sd)]]
        if not legs or max(legs) > BAR_MAX_DEPTH:
            continue
        depth = max(legs)
        long_sides = [sd for sd in p.sides if sd.chord >= 2 * depth]
        if not long_sides or any(sd.color != "green" for sd in long_sides):
            continue
        past, faces, used = [], [], set()
        for sd in long_sides:                     # the knee wall drawn inside: a line, a second one 3"-10" further in
            bands = [b for b in cabinet_bands(parallel_inside(sd, p.cabinet_lines, max_off=deep[id(sd)] or 0.0), sd.chord)
                     if b["cover"] >= 0.5]
            if (len(bands) < 2 or not KNEE_WALL[0] <= bands[1]["mean"] - bands[0]["mean"] <= KNEE_WALL[1]
                    or bands[1]["hi"] >= (deep[id(sd)] or 0.0)):
                break
            past.append(dict(side=sd, edge=sd.name, min=bands[0]["lo"], max=bands[0]["hi"], mean=bands[0]["mean"]))
            faces.append(bands[1]["mean"] - bands[0]["mean"])
            used |= {id(f[4]) for b in bands[:2] for f in b["lines"]}
        inside = len(past) == len(long_sides) and used >= {id(s) for s in p.cabinet_lines}
        if p.cabinet_lines and not inside:
            continue                               # something else is drawn inside: a top on cabinets
        outline, gap = None, None
        if inside:
            how = "knee wall inside"
        else:
            mrr = p.poly.minimum_rotated_rectangle
            q = list(mrr.exterior.coords)[:4]
            e1, e2 = dist(q[0], q[1]), dist(q[1], q[2])
            length, ldir = (e1, unit(sub(q[1], q[0]))) if e1 >= e2 else (e2, unit(sub(q[2], q[1])))
            near = [(o["poly"].distance(p.poly), o) for o in data.get("loose", [])
                    if KNEE_WALL[0] <= o["short"] <= KNEE_WALL[1] and 0.8 * length <= o["long"] <= length + 1.0
                    and abs(dot(o["dir"], ldir)) >= math.cos(math.radians(5))]
            near = [t for t in near if t[0] <= KNEE_WALL_NEAR]
            if near:
                gap, outline = min(near, key=lambda t: t[0])
                outline["what"] = f"the knee wall beside the {p.label}"
                how = "knee wall beside"
            else:
                how = "words" if word else "shape only"
        for r in rows:
            if r["piece"] is p:
                r["verdict"] = "raised bar"
        thick = sum(faces) / len(faces) if inside else outline["short"] if outline else None
        b = dict(_piece=p, piece=p.label, depth=depth, how=how, word=word if how == "words" else None,
                 word_at=word_at if how == "words" else None, past=past if inside else [], gap=gap, _outline=outline,
                 wall=dict(thickness=thick, length=outline["long"] if outline else None) if thick else None)
        if how == "knee wall inside":
            b["short"] = f"{p.label}, {_and([inch(x['mean']) for x in past])} past the knee wall"
        elif how == "knee wall beside":
            b["short"] = f"{p.label}, on a {inch(thick)} knee wall drawn beside it; no cabinet line needed"
        elif how == "words":
            b["short"] = f'{p.label} ("{word}" in the {word_at}); no cabinet line needed'
        else:
            b["short"] = f"{p.label}: looks like a raised bar (no cabinet line, nothing drawn inside); asked"
        out.append(b)
    return out


def bar_how(b):
    return {"knee wall inside": "the knee wall drawn inside it", "knee wall beside": "the knee wall drawn beside it",
            "words": f"the word \"{b['word']}\" in the {b['word_at']}"}.get(b["how"], "its shape only")


def rule_raised_bars(bars, findings):
    """R1r findings: an INFO for a confirmed raised bar, a CHECK when only its shape says so. Never "overhang not added"."""
    for b in bars:
        p, d = b["_piece"], b["depth"]
        if b["how"] == "shape only":
            findings.append(Finding("R1r", "CHECK", b["piece"], "looks like a raised bar: no cabinet line expected", [
                f"{inch(d)} deep ({d:.3f}), green on every long side, with nothing drawn inside: the shape of a bar ledge on a "
                "knee wall. Nothing on the drawing or in the email confirms it (no knee wall drawn, no word such as \"raised bar\"). "
                "If it sits on cabinets, the overhang was not added."], at=centre(p), email=mail("Raised bar", "looks like a raised bar: is it?")))
            continue
        lines = [f"Told from {bar_how(b)}. {inch(d)} deep ({d:.3f}). A raised bar stands on a knee wall, not on cabinets: it needs "
                 "no cabinet line, and no overhang standard applies."]
        w = b["wall"]
        if b["how"] == "knee wall inside":
            lines.append(f"Knee wall about {inch(w['thickness'])} thick ({w['thickness']:.3f}). Past it: "
                         + ", ".join(f"{x['edge']} {span_text(x['min'], x['max'], 16)}" for x in b["past"])
                         + ". Reported, not judged (an overhang over 8\" is still shown, R1b).")
        elif b["how"] == "knee wall beside":
            lines.append(f"Knee wall drawn beside it, {inch(b['gap'])} away: {inch(w['thickness'])} × {inch(w['length'])}. The top is "
                         f"{inch(d - w['thickness'])} wider than the wall. The overhang on each side is not drawn: the drawing "
                         "shows the two apart.")
        findings.append(Finding("R1r", "INFO", b["piece"], "raised bar: no cabinet line needed", lines, at=centre(p)))


def bar_json(b):
    def num(v):
        return None if v is None else round(v, 3)
    w = b["wall"]
    return dict(piece=b["piece"], depth=num(b["depth"]), how=b["how"], word=b["word"], word_at=b["word_at"],
                wall=dict(thickness=num(w["thickness"]), length=num(w["length"])) if w else None,
                past=[dict(edge=x["edge"], min=num(x["min"]), max=num(x["max"])) for x in b["past"]], short=b["short"])


def outline_text(o):
    """'65 3/8" × 6"', with ', not a plain rectangle' when it is not one."""
    return f"{inch(o['long'])} × {inch(o['short'])}" + ("" if o["rect"] else ", not a plain rectangle")


TALL_NEAR = 12.0           # in, R0: an outline this close behind a run's wall edges, parallel to them, ...
TALL_ENDS = 1.0            # ... its ends in line with the run's within this,
TALL_DEEP = (4.0, 60.0)    # ... and its other side this long: the tall splash to come (the shop, 2026-12-11)


def tall_to_come(data, pieces):
    """R0 (the shop, 2026-12-11: "Black lines are future approximate tall backsplash line which will be templated later"):
    a closed black outline outside every piece is the tall splash to come when it lies behind a run, on the wall side:
    its long side parallel to the run's wall (red) edges, wholly beyond them and within TALL_NEAR of them; its ends in
    line with the run's within TALL_ENDS; its other side TALL_DEEP. The run: the tops it lies behind that way, with any
    range opening between them. Sets o['tall'] to those tops, in order along the run."""
    for o in data.get("loose", []):
        if o["what"] or not TALL_DEEP[0] <= o["short"] <= TALL_DEEP[1]:
            continue
        u, ring = o["dir"], list(o["poly"].exterior.coords)
        lo, hi = min(dot(q, u) for q in ring), max(dot(q, u) for q in ring)
        run = []
        for p in pieces:
            for sd in (s for s in p.sides if p.kind == "top" and not p.hangs and s.color == "red"
                       and abs(dot(s.direction, u)) >= math.cos(math.radians(3))):
                out = [dot(sub(q, sd.p0), sd.normal) for q in ring]          # beyond the wall line, on the wall's side
                a0, a1 = sorted((dot(sd.p0, u), dot(sd.p1, u)))
                if min(out) >= -0.05 and min(out) <= TALL_NEAR and min(a1, hi) - max(a0, lo) >= 0.5 * (a1 - a0):
                    run.append(p)
                    break
        if not run:
            continue
        ends = [dot(q, u) for p in run for q in p.poly.exterior.coords]
        if abs(min(ends) - lo) <= TALL_ENDS and abs(max(ends) - hi) <= TALL_ENDS:
            o["tall"] = sorted(run, key=lambda p: dot(centre(p), u))


def tall_text(o):
    """'the tall splash to come behind the 110 5/16" top: approximate, templated later'."""
    tops = [f"the {p.label}" for p in o["tall"]]
    return f"the tall splash to come behind {tops[0] if len(tops) == 1 else ', '.join(tops[:-1]) + ' and ' + tops[-1]}: " \
           "approximate, templated later"


def rule_loose_outlines(data, findings):
    """R0 (2026-12-10): closed black outlines outside every piece, one INFO per drawing. Not stone; nothing is judged.
    One behind a run is named: the tall splash to come (2026-12-11)."""
    loose = data.get("loose", [])
    if not loose:
        return
    lines = [f"{outline_text(o)}" + (f": {o['what']} (R1r)" if o["what"] else f": {tall_text(o)}" if o.get("tall") else "")
             + (f". Its labels: {', '.join(d.text.strip() + chr(34) for d in o['dims'])}" if o["dims"] else "") + "."
             for o in loose]
    lines.append("Drawn black, outside every piece: not stone, and nothing is judged. Listed so nothing on the drawing is "
                 "missed; their dimension labels are kept apart from the tops.")
    if any(o.get("tall") for o in loose):
        lines.append("A black outline behind a run is the approximate area of a tall (full-height) splash, templated later.")
    c = loose[0]["poly"].representative_point()
    talls = sum(1 for o in loose if o.get("tall"))
    title = f"{len(loose)} black outline{'s' if len(loose) != 1 else ''} not part of any piece"
    if talls == len(loose):
        title += f": the tall splash{'es' if talls > 1 else ''} to come"
    findings.append(Finding("R0", "INFO", "drawing", title, lines, at=(c.x, c.y)))


def loose_json(o):
    c = o["poly"].centroid
    return dict(length=round(o["long"], 3), width=round(o["short"], 3), rect=o["rect"],
                what=o["what"] or (tall_text(o) if o.get("tall") else None),
                labels=[d.text.strip() for d in o["dims"]], at=[round(c.x, 3), round(c.y, 3)], short=outline_text(o))


def steps_json(rows):
    """The steps in the cabinet lines (R1, 2026-12-10), one entry per step."""
    return [dict(piece=r["piece"].label, edge=r["side"].name, cabinet_line=round(s["cab"], 3), min=round(s["lo"], 3),
                 max=round(s["hi"], 3), along=[round(s["a0"], 3), round(s["a1"], 3)], length=round(s["length"], 3),
                 where=s["where"], drops=s["drops"], short=s["text"])
            for r in rows for s in r.get("steps", []) if r.get("verdict") != "raised bar"]


def dishwashers_json(rows):
    """The dishwasher lines (R1, 2026-12-11), one entry per line."""
    return [dict(piece=r["piece"].label, edge=r["side"].name, of=s["of"], min=round(s["lo"], 3), max=round(s["hi"], 3),
                 along=[round(s["a0"], 3), round(s["a1"], 3)], length=round(s["length"], 3), short=s["text"])
            for r in rows for s in r.get("dws", []) if r.get("verdict") != "raised bar"]


# ----------------------------------------------------------------------------
# R7 - range opening (the shop, 2026-12-07: "I always need agent to measure in 3 points distance between the 2 pieces
# where range goes in."). The tops sit where they go in the Exploded View, so the gap between them is the opening.
# ----------------------------------------------------------------------------
RANGE_GAP = (20.0, 60.0)   # in, two yellow edges this far apart, facing each other: a range opening
RANGE_PARALLEL = 5.0       # deg
RANGE_TAPER = 0.125        # in, the three measurements differ by this much or more: asked


def wall_end(piece, sd):
    """The end of an edge that runs into a red side (the wall), or None."""
    k, sides = next(i for i, x in enumerate(piece.sides) if x is sd), piece.sides
    prev, nxt = sides[k - 1], sides[(k + 1) % len(sides)]
    if prev.color == "red" and nxt.color != "red":
        return sd.p0
    if nxt.color == "red" and prev.color != "red":
        return sd.p1
    return None


def notch_back(piece, a, b):
    """A range notch in one top (2026-12-11): the end of its side `a` where the notch's back edge, the side that joins
    `a` to `b`, meets it; None when no side joins them."""
    sides = piece.sides
    k = next(i for i, x in enumerate(sides) if x is a)
    for nb, end in ((sides[k - 1], a.p0), (sides[(k + 1) % len(sides)], a.p1)):
        if nb is not b and nb is not a and min(dist(q, e) for q in (nb.p0, nb.p1) for e in (b.p0, b.p1)) <= 1.0:
            return end
    return None


def range_openings(pieces):
    """R7: every pair of yellow edges facing each other 20"-60" apart: on two tops, or the two sides of a notch in one top
    (the shop, 2026-12-11, on a slide-in range: "agent should measure like a normal range opening")."""
    tops = [p for p in pieces if p.kind == "top"]
    yel = [(p, sd) for p in tops for sd in p.sides if sd.color == "yellow" and sd.chord >= RETURN_MAX]
    out = []
    for i, (pa, a) in enumerate(yel):
        for pb, b in yel[i + 1:]:
            notch = pb is pa
            t = angle_between(a.direction, b.direction)
            if min(t, 180 - t) > RANGE_PARALLEL:
                continue
            ma, mb = a.middle, b.middle
            if dot(a.normal, sub(mb, ma)) <= 0 or dot(b.normal, sub(ma, mb)) <= 0:
                continue                         # not facing each other
            u = a.direction
            ra, rb = sorted((dot(a.p0, u), dot(a.p1, u))), sorted((dot(b.p0, u), dot(b.p1, u)))
            lo, hi = max(ra[0], rb[0]), min(ra[1], rb[1])
            if hi - lo < 0.5 * min(a.chord, b.chord):
                continue                         # they do not overlap along most of their length
            gap = abs(dot(sub(mb, ma), a.normal))
            if not RANGE_GAP[0] <= gap <= RANGE_GAP[1]:
                continue
            back = notch_back(pa, a, b) if notch else wall_end(pa, a) or wall_end(pb, b)
            inset = min(1.0, (hi - lo) / 4)
            ss = [lo + inset, (lo + hi) / 2, hi - inset]
            names = ("one end", "the middle", "the other end")
            if back is not None:
                if abs(dot(back, u) - hi) < abs(dot(back, u) - lo):
                    ss = ss[::-1]
                names = ("the back", "the middle", "the front")
            bl = b.line
            got = []
            for s in ss:
                p0 = (a.p0[0] + u[0] * (s - dot(a.p0, u)), a.p0[1] + u[1] * (s - dot(a.p0, u)))
                ray = LineString([p0, (p0[0] + a.normal[0] * 2 * RANGE_GAP[1], p0[1] + a.normal[1] * 2 * RANGE_GAP[1])])
                hits = geom_points(ray.intersection(bl)) if ray.intersects(bl) else []
                if not hits:
                    break
                q = min(hits, key=lambda h: dist(h, p0))
                got.append((dist(p0, q), p0, q))
            if len(got) == 3:
                vals = [g[0] for g in got]
                width = min(RANGE_WIDTHS, key=lambda w: abs(w - min(vals)))      # the standard range this opening is for
                out.append(dict(a=pa, b=pb, sides=(a, b), values=vals, names=names, arrows=[(g[1], g[2]) for g in got],
                                taper=max(vals) - min(vals), width=width, narrow=width - min(vals) >= RANGE_NARROW - 1e-6, notch=notch))
    return out


def range_text(r, decimals=True):
    """'30" (30.000) at the back, 30" (30.000) in the middle, 30" (30.000) at the front'."""
    word = {"the back": "at the back", "the middle": "in the middle", "the front": "at the front",
            "one end": "at one end", "the other end": "at the other end"}
    return ", ".join(f"{inch(v)}" + (f" ({v:.3f})" if decimals else "") + f" {word[n]}" for v, n in zip(r["values"], r["names"]))


def range_row(r):
    """'30" front, middle and rear'; '30" front · 30 1/16" middle · 30 1/8" rear': the opening is measured in three spots, and each is said (the shop,
    2026-12-26: "should be measure in 3 spots (front, rear and middle)")."""
    word = {"the back": "rear", "the middle": "middle", "the front": "front", "one end": "one end", "the other end": "the other end"}
    got = sorted(((word[n], inch(v)) for n, v in zip(r["names"], r["values"])), key=lambda t: ("front", "one end", "middle", "rear", "the other end").index(t[0]))
    if len({v for _, v in got}) == 1:
        return f"{got[0][1]} {got[0][0]}, {got[1][0]} and {got[2][0]}"
    return " · ".join(f"{v} {n}" for n, v in got)


def rule_ranges(ranges, findings):
    for r in ranges:
        (a, b), pa, pb = r["sides"], r["a"], r["b"]
        notch = r.get("notch")
        where = pa.label if notch else f"{pa.label} and {pb.label}"
        what = f"the notch in the {pa.label}" if notch else f"the opening between the {pa.label} and the {pb.label}"
        mid = ((r["arrows"][1][0][0] + r["arrows"][1][1][0]) / 2, (r["arrows"][1][0][1] + r["arrows"][1][1][1]) / 2)
        w = r["width"]
        findings.append(Finding("R7", "INFO", where, f"range opening: {range_text(r, False)} (a {w}\" range)", [
            (f"A notch in the {pa.label}, between its {a.name} and its {b.name} (yellow): {range_text(r)}. Measured square to "
             "the edges, about 1\" in from each end, like an opening between two tops (the shop, 2026-12-11: a slide-in range "
             "goes there)." if notch else
             f"Between the {pa.label} ({a.name}, yellow) and the {pb.label} ({b.name}, yellow): {range_text(r)}. Measured square to the "
             "edges, about 1\" in from each end. The tops sit where they go in the drawing, so this is the opening as templated."),
            f"Nearest standard range width: {w}\". A range needs its full nominal width: a {w}\" range needs a {w}\" opening."], at=mid))
        if r["narrow"]:
            k = r["values"].index(min(r["values"]))
            v, n = r["values"][k], r["names"][k]
            findings.append(Finding("R7", "WARNING", where, f"range opening {inch(v)}: narrower than a {w}\" range needs", [
                f"{what[0].upper() + what[1:]} is {inch(v)} ({v:.3f}) at {n.removeprefix('the ')}, "
                f"{inch(w - v, 32)} ({w - v:.3f}) under {w}\": {range_text(r)}. A {w}\" range needs a {w}\" opening. "
                f"Ask {TEMPLATER}."], at=mid, email=mail("Range opening", f"**{inch(v)}** · narrower than a {w}\" range")))
        if r["taper"] >= RANGE_TAPER - 1e-9:
            findings.append(Finding("R7", "CHECK", where, f"range opening is {inch(min(r['values']))} at one end and {inch(max(r['values']))} at the other", [
                f"{what[0].upper() + what[1:]} differs by {inch(r['taper'], 32)} ({r['taper']:.3f}): {range_text(r)}. "
                f"Is that right for the range? Ask {TEMPLATER}."], at=mid,
                email=mail("Range opening", f"**{inch(min(r['values']))}** at one end, **{inch(max(r['values']))}** at the other")))


def range_json(r):
    return dict(between=[r["a"].label] if r.get("notch") else [r["a"].label, r["b"].label], notch=bool(r.get("notch")),
                values=[round(v, 3) for v in r["values"]], where=[n.removeprefix("the ") for n in r["names"]],
                range_width=r["width"], narrow=r["narrow"],
                short=(f"notch in the {r['a'].label}: " if r.get("notch") else "") + f"{range_text(r, False)} (a {r['width']}\" range)")


def splash_list(pieces):
    """Every splash, length × height (the shop, 2026-12-07: "I want agent to reflect splash heigh always"). An apron is none (R10)."""
    out = []
    for p in (x for x in pieces if x.kind == "splash" and not x.hangs):
        ls = sorted(sd.length for sd in p.sides)
        out.append(dict(piece=p, length=ls[-1], height=ls[0], short=f"{inch(ls[-1])} × {inch(ls[0])}"))
    return out


# ----------------------------------------------------------------------------
# R2 - uneven wall on red edges
# ----------------------------------------------------------------------------
def resample(path, step=0.1):
    """Points every `step` inches along a polyline (keeps both ends)."""
    line = LineString(path)
    n = max(2, int(round(line.length / step)) + 1)
    return [line.interpolate(line.length * i / (n - 1)).coords[0] for i in range(n)]


def upper_hull(pts):
    """Upper convex hull of (s, d) points sorted by s."""
    hull = []
    for p in pts:
        while len(hull) >= 2:
            (x1, y1), (x2, y2) = hull[-2], hull[-1]
            if (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1) >= 0:
                hull.pop()
            else:
                break
        hull.append(p)
    return hull


def wall_reference(piece, sd):
    """The green edge a wall is judged against: the front edge it stands behind ('back'), else the front it meets at a corner ('end')."""
    greens = [g for g in piece.sides if g.color in POLISHED and g.role in ("front", "side")]
    behind = [g for g in greens if g.role == "front" and g.behind is sd]
    if behind:
        return "back", max(behind, key=lambda g: g.chord)
    perp = []
    for g in greens:
        a = angle_between(sd.direction, g.direction)
        if 78 < a < 102:
            perp.append((min(dist(x, y) for x in (sd.p0, sd.p1) for y in (g.p0, g.p1)), g))
    if perp:
        return "end", min(perp, key=lambda t: t[0])[1]
    return None, None


def measure_walls(pieces):
    """Every red edge of every top, measured against (a) a line square to its front edge and (b) a straight cut. Not what a waterfall stands on
    (rule_waterfalls), and an apron has none."""
    rows = []
    for p in pieces:
        if p.kind != "top" or p.hangs == "apron":
            continue
        for sd in p.sides:
            if sd.color != "red" or sd.sits or sd.name == FLOOR:         # R9: a splash stands on the counter there, no wall
                continue
            mode, front = wall_reference(p, sd)
            if front is None:
                continue
            is_end = mode == "end"
            uf = front.direction                              # along the front edge
            nb = (-front.normal[0], -front.normal[1])         # from the front edge towards the back
            pts = resample(sd.path())
            u = sd.direction
            along_x = abs(u[0]) >= abs(u[1])
            if is_end:       # reference corner = the one nearest the front edge
                key = lambda q: min(dist(q, front.p0), dist(q, front.p1))
                names = ("front corner", "back corner", "from the front")
            elif along_x:    # a back wall drawn left-right: start from the left end
                key = lambda q: q[0]
                names = ("left end", "right end", "from the left end")
            else:            # a back wall drawn up-down: start from the top end
                key = lambda q: -q[1]
                names = ("top end", "bottom end", "from the top end")
            ref, far = sorted([pts[0], pts[-1]], key=key)
            if pts[0] != ref:
                pts = pts[::-1]
            run = unit(nb if is_end else uf)              # the direction the wall would run if it were square
            inward = (-sd.normal[0], -sd.normal[1])       # from the wall into the top
            chord = unit(sub(far, ref))
            n_ch = (-chord[1], chord[0])
            if dot(n_ch, inward) < 0:
                n_ch = (-n_ch[0], -n_ch[1])
            S = [dot(sub(q, ref), chord) for q in pts]                    # distance along the wall
            D = [dot(sub(q, ref), n_ch) for q in pts]                     # + = into the top, vs corner-to-corner line
            perp = (-run[1], run[0])
            if dot(perp, inward) < 0:
                perp = (-perp[0], -perp[1])
            E = [dot(sub(q, ref), perp) for q in pts]                     # + = into the top, vs square line
            turn = angle_between(sd.direction, front.direction)
            angle = min(turn, 180.0 - turn)
            angled = not is_end and angle > WALL_PARALLEL_MAX or curved(front)       # behind a curve (Task 84) nothing is parallel or square either
            if angled:       # not meant to run parallel to the front: bumps against its own straight line, nothing square
                E = list(D)
            L = S[-1]
            # straight cut: the stone rests on the high spots of the wall
            hull = upper_hull(list(zip(S, D)))
            edge = next(((a, b) for a, b in zip(hull, hull[1:]) if a[0] <= L / 2 <= b[0]), (hull[0], hull[-1]))
            (s1, d1), (s2, d2) = edge
            gaps = [d1 + (d2 - d1) * (s - s1) / (s2 - s1) - d for s, d in zip(S, D)]
            gi = max(range(len(gaps)), key=lambda i: gaps[i])
            # bump: biggest in/out movement inside any BUMP_SPAN stretch, measured square to the front edge
            n = max(1, int(round(BUMP_SPAN / (L / (len(S) - 1)))))
            best = (0.0, 0, 0)
            for i in range(len(E)):
                j = min(len(E) - 1, i + n)
                win = E[i:j + 1]
                hi, lo = max(win), min(win)
                if hi - lo > best[0]:
                    a, b = i + win.index(lo), i + win.index(hi)
                    best = (hi - lo, min(a, b), max(a, b))
            # tighten to the stretch that holds 90% of that movement (so "the last 4 in" reads as it looks)
            a, b = best[1], best[2]
            while b - a > 1:
                if abs(E[b] - E[a + 1]) >= 0.9 * best[0] and abs(E[b] - E[a + 1]) >= abs(E[b - 1] - E[a]):
                    a += 1
                elif abs(E[b - 1] - E[a]) >= 0.9 * best[0]:
                    b -= 1
                else:
                    break
            tight = (abs(E[b] - E[a]), a, b)
            rows.append(dict(piece=p, side=sd, length=L, is_end=is_end, front=front, ref=ref, far=far, S=S, D=D, E=E, pts=pts,
                             square=0.0 if angled else E[-1], angled=angle if angled else None, gap=gaps[gi], gap_at=S[gi], rests=(s1, s2),
                             bump=best[0], bump_tight=tight[0], bump_from=S[tight[1]], bump_to=S[tight[2]],
                             bump_dir="in" if E[tight[2]] > E[tight[1]] else "out",
                             ref_name=names[0], far_name=names[1], origin=names[2]))
    return rows


def true_size(piece):
    """Largest length and depth of a plain four-sided top, measured square to its front edge."""
    fronts = (piece.side("front") or [s for s in piece.sides if s.role == "front" and s.color in POLISHED]) if piece.rect else []
    if not fronts:
        return None
    front = max(fronts, key=lambda s: s.length)
    uf, nb = front.direction, (-front.normal[0], -front.normal[1])
    pts = [q for sd in piece.sides for q in sd.path()]
    a = [dot(sub(q, front.p0), uf) for q in pts]
    b = [dot(sub(q, front.p0), nb) for q in pts]
    i = max(range(len(b)), key=lambda k: b[k])
    return dict(length=max(a) - min(a), depth=max(b), depth_at=a[i] - min(a))


def waterfall_heights(p):
    """R10: how tall a waterfall is at its very left and right side and in the middle (the shop, 2026-12-26: "i would like agent to reflect left and right
    side of the waterfall in inches as well as middle height", "heights must very left and very right side"): from its mitered edge straight down to the
    line on the floor. dict(piece, names, values, arrows): the three as on the picture from left to right ("left", "middle", "right"), from top to
    bottom where the waterfall hangs at a side of the drawing; an arrow goes from the mitered edge to the floor. A lower edge in another color than red
    is its floor line all the same. None for what is no waterfall."""
    if p.hangs != "waterfall":
        return None
    floor = [sd for sd in p.sides if sd.name == FLOOR] or [sd for sd in p.sides if dot(sd.normal, p.hung.normal) <= -math.cos(math.radians(45))]
    pts = [q for sd in floor for q in sd.path()]
    if not pts:
        return None
    o, u, down = p.hung.p0, p.hung.direction, (-p.hung.normal[0], -p.hung.normal[1])

    def along(q):
        return dot(sub(q, o), u)

    def deep(q):
        return dot(sub(q, o), down)
    ends, at = [pick(pts, key=along) for pick in (min, max)], []
    s0, s1 = along(ends[0]), along(ends[1])
    mid = (s0 + s1) / 2
    for sd in floor:                                 # the floor line's own point under the middle
        for q, r in zip(sd.path(), sd.path()[1:]):
            a, b = along(q), along(r)
            if min(a, b) - 1e-6 <= mid <= max(a, b) + 1e-6:
                at.append(deep(q) + (deep(r) - deep(q)) * ((mid - a) / (b - a) if abs(b - a) > 1e-9 else 0.0))
    if not at:
        return None
    got, flat = [(s0, deep(ends[0])), (mid, max(at)), (s1, deep(ends[1]))], abs(u[0]) >= abs(u[1])
    if (u[0] if flat else -u[1]) < 0:
        got.reverse()
    arrows = [tuple((o[0] + u[0] * s + down[0] * d, o[1] + u[1] * s + down[1] * d) for d in (0.0, v)) for s, v in got]
    return dict(piece=p, names=("left", "middle", "right") if flat else ("top", "middle", "bottom"), values=[v for _, v in got], arrows=arrows)


def rule_waterfalls(pieces, findings):
    """R10: the three heights of every waterfall, information. No question about its floor line (the shop, 2026-12-26: "Let`s remove it and dont question
    it"; from Task 83 to Task 85 one that was perfectly straight was asked about), no installation gap there and no wall that is not straight."""
    falls = [w for w in map(waterfall_heights, pieces) if w]
    for w in falls:
        findings.append(Finding("R10", "INFO", w["piece"].label, "waterfall, its height: " + heights_text(w), [
            "From the mitered edge down to the floor: " + ", ".join(f"{n} {v:.3f}" for n, v in zip(w["names"], w["values"])) + "."], at=w["arrows"][1][1]))
    return falls


def heights_text(w):
    """'left 36 5/8", middle 36 9/16", right 36 1/2"'."""
    return ", ".join(f"{n} {inch(v)}" for n, v in zip(w["names"], w["values"]))


def waterfall_words(falls):
    """The email's row: one waterfall's three heights; of several each by where it is on the picture: 'top: left ...; bottom: left ...'."""
    if len(falls) < 2:
        return "".join(map(heights_text, falls))
    at = [w["piece"].poly.centroid for w in falls]
    stacked = max(c.y for c in at) - min(c.y for c in at) >= max(c.x for c in at) - min(c.x for c in at)
    order = sorted(range(len(falls)), key=lambda k: -at[k].y if stacked else at[k].x)
    names = {(2, True): ("top", "bottom"), (2, False): ("left one", "right one"), (3, True): ("top", "middle one", "bottom"),
             (3, False): ("left one", "middle one", "right one")}.get((len(falls), stacked)) or [str(k) for k in range(1, len(falls) + 1)]
    return "; ".join(f"{name}: {heights_text(falls[k])}" for name, k in zip(names, order))


def rule_walls(pieces, walls, findings):
    r32 = lambda v: round(v * 32) / 32
    for p in {id(w["piece"]): w["piece"] for w in walls}.values():
        mine = [w for w in walls if w["piece"] is p]
        for w in mine:
            sq, gap, bump = abs(w["square"]), w["gap"], w["bump"]
            worst = max(r32(sq), r32(gap))
            w["severity"] = "quiet"
            if worst < WALL_NOTE and r32(bump) < WALL_NOTE:
                continue
            sev = "WARNING" if (r32(sq) >= SQUARE_WARN or r32(gap) >= GAP_WARN or r32(bump) >= BUMP_WARN) else "NOTE"
            w["severity"], sd = sev, w["side"]
            lines = []
            if w.get("angled"):
                lines.append(f"Meets the front at an angle ({w['angled']:.0f} deg), so it is measured against its own straight line only.")
            if sq >= 1 / 32 and w["is_end"]:
                lines.append(f"Out of square: the back corner is {inch(sq, 32)} ({sq:.2f}) further {'in' if w['square'] > 0 else 'out'} than the front corner.")
            elif sq >= 1 / 32:
                lines.append(f"Not parallel to the front: the top is {inch(sq, 32)} ({sq:.2f}) {'shallower' if w['square'] > 0 else 'deeper'} "
                             f"at the {w['far_name']} than at the {w['ref_name']}.")
            if gap >= 1 / 32:
                lines.append(f"Not straight: a straight cut corner to corner leaves a {inch(gap, 32)} ({gap:.2f}) gap, {inch(w['gap_at'], 4)} {w['origin']}.")
            if r32(bump) >= WALL_NOTE:
                lines.append(f"Bump: the wall moves {w['bump_dir']} {inch(w['bump_tight'], 32)} ({w['bump_tight']:.2f}) between {inch(w['bump_from'], 4)} and "
                             f"{inch(w['bump_to'], 4)} {w['origin']} ({inch(bump, 32)} inside any {BUMP_SPAN:.0f} in).")
            short, beside = None, ()
            if sev == "WARNING":                     # in the email, and in a few words beside its pin (Task 83)
                if r32(sq) >= SQUARE_WARN:
                    what, size = "out of square" if w["is_end"] else "not parallel", inch(sq)
                    said = f"{what}{'' if w['is_end'] else ' to the front'} by **{size}**"
                elif r32(gap) >= GAP_WARN:
                    what, size = "not straight", inch(gap)
                    said = f"the wall is not straight, a straight cut leaves a **{size}** gap"
                else:
                    what, size = "bump", inch(bump)
                    said = f"a **{size}** bump in {BUMP_SPAN:.0f}\""
                short, beside = mail("Wall", said, sd.name), (f"wall {what} {size}", f"wall {what}\n{size}")
            findings.append(Finding("R2", sev, p.label, f"{sd.name} wall ({inch(w['length'], 4)} long) is uneven", lines, at=sd.middle, email=short,
                                    beside=beside))
        ts = true_size(p)
        if ts and any(w["severity"] == "WARNING" for w in mine):
            notes = []
            for d in p.dims:
                if d.measured is None:
                    continue
                real = ts["length"] if d.axis == "x" else ts["depth"]
                if real - d.measured >= 1 / 16:
                    notes.append(f"Label says {d.text.strip()}\" but the piece is up to {inch(real)} {'long' if d.axis == 'x' else 'deep'}"
                                 + (f" (deepest {inch(ts['depth_at'], 4)} from the left end)" if d.axis == "y" else "") + ".")
            if notes:
                findings.append(Finding("R2", "NOTE", p.label, "largest size is bigger than the labels", notes, at=centre(p)))


# ----------------------------------------------------------------------------
# R3 - whose sink is it, the lip, and the width of the sink cabinet
# ----------------------------------------------------------------------------
# The shop (2026-12-23): "Agent must always question [the templater] what are sink lips in case in dxf sink is programmed and
# sink lip is not stated in the email or for the vanity our sink is programmed by [him] and there is a note in dxf". And: "Lip is
# never drawn in dxf - he draws cut line for sink cut out." So a lip counts only in writing: a size with the word lip or lips.
LIP_RE = re.compile(r"\blips?\b", re.I)
# the shop (2026-12-10): "Sometime he inputs our vanity sinks so we dont need lips for that as well (it must be visible in
# his template, he normally types large rect or small rect": a library sink named on the drawing, in either order
TYPED_SINK = re.compile(r"\b(large|lrg|lg|small|sml|sm)\b[\s.,/-]*(rect\w*|oval)\b|\b(rect\w*|oval)\b[\s.,/-]*(large|lrg|lg|small|sml|sm)\b", re.I)
TYPED_NEAR = 3.0           # in, the name stands inside the cut-out or the sink cabinet box, or this close to it


def sink_name(text):
    """The library sink a text names ('large rect', 'small oval' ...), or None."""
    m = TYPED_SINK.search(text)
    if not m:
        return None
    size, shape = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
    return f"{'large' if size.lower()[0] == 'l' else 'small'} {'oval' if shape.lower() == 'oval' else 'rect'}"


def typed_sink(data, poly, near=TYPED_NEAR):
    """The library sink named on the drawing inside this shape or within `near` of it: 'large rect', 'small oval' ...,
    or None."""
    best = None
    for t in data["texts"]:
        name = sink_name(t["plain"])
        if not name:
            continue
        d = poly.distance(Point(t["p"]))
        if d <= near and (best is None or d < best[0]):
            best = (d, name)
    return best[1] if best else None


def ask_templater():
    """'<name>, please advise' in the deployment (TEMPLATER_NAME), 'Please advise' without a name."""
    return f"{TEMPLATER}, please advise" if TEMPLATER != "the templater" else "Please advise"


# ---- the lip in words, room by room (Task 75)
LIP_SIZE = re.compile(r"(?<![\d./x])(?<!\d-)(\d+(?:\s+|-)\d+/\d+|\d+/\d+|\d*\.\d+|\d+)(st|nd|rd|ths?)?(?![\d/x]|-\d)"
                      r"\s*(\"|''|[”“″]|inch(?:es)?\b|in\b\.?)?", re.I)
# a size that is not the lip's, by the word after it ("+ 1/4 inch reveal", "1/16 in neg overhang", "3 cm stone") or before it ("Overhang 1/8")
_OTHER = r"(?:neg\w*|pos\w*|over\s?hangs?|reveals?|gaps?|(?:back\s?)?splash\w*|radius|steps?|brackets?|holes?|faucets?|plywood|thick\w*)"
NOT_A_LIP = re.compile(rf"^\s*(?:cm|mm)\b|^\s*(?:of\s+)?(?:an?\s+)?{_OTHER}\b(?!\s*(?:is|of|=|:)?\s*\d)", re.I)
NOT_A_LIP_BEFORE = re.compile(rf"\b{_OTHER}\s*(?:is|are|of|=|:)?\s*$", re.I)
# a whole number with no unit is a size only right at the word lip ("Sink lip kitchen 1"), and never a count ("lips 2 sinks", "lip 3 people")
_LINK = r"(?:[\s:=~,(]|-|(?:room|sinks?|sizes?|is|are|of|on|in|for|at|the|about|all|both|sides?)\b)*"
LIP_BEFORE = re.compile(rf"\blips?\b{_LINK}$", re.I)
LIP_AFTER = re.compile(r"^\s*(?:$|[,.;:)(+&-]|(?:on|in|for|at|all|each|both|with|and|room|(?:sink\s+)?lips?)\b)", re.I)
NO_LIP = re.compile(r"\bno\s+(?:\w+\s+)?lips?\b(?!\s+(?:sizes?|info\w*|measure\w*|dim\w*|details?|given|yet|known|stated))", re.I)     # an answer too
BATHS = {"master": r"\b(?:master|primary)\b", "guest": r"\bguest\b", "powder": r"\bpowder\b", "hall": r"\bhall\b", "jack and jill": r"\bjack\b"}
ROOMS = {"kitchen": r"\bkitchens?\b", "perimeter": r"\bperimeter\b", "island": r"\bislands?\b", "bar": r"\b(?:(?:wet|dry|coffee)[\s-]?)?bars?\b",
         "laundry": r"\b(?:laundry|mud[\s-]?room|utility)\b", "pantry": r"\b(?:pantry|scullery|butlers?)\b", "office": r"\boffice\b",
         "basement": r"\b(?:basement|downstairs)\b", "upstairs": r"\bupstairs\b", "outdoor": r"\b(?:outdoors?|outside|patio|pool|porch)\b",
         "garage": r"\b(?:garage|casita|apartment|cottage)\b", **BATHS}                  # the rooms a line can name, by their words
EVERY_BATH = re.compile(r"\b(?:vanit(?:y|ies)|bath(?:room)?s?)\b", re.I)      # with no bathroom's name or number beside it: all of them
BATH_NUMBER = re.compile(r"\b(?:bath(?:room)?s?|guests?|vanit(?:y|ies))\s?#?((?!1\s+\d+/\d)\d+\b(?!\s*(?:[\"'”“″/]|in\b|inch))"     # "Bath 3" in the
                         r"(?:\s*(?:,|&|and|\+)\s*\d+\b(?!\s*(?:[\"'”“″/\d]|in\b|inch|lip)))*)", re.I)     # email is "guest 3" in the file's name
LIP_HEADING = re.compile(r"\W*(?:sinks?\s+)?lips?(?:\s+sizes?)?\W*", re.I)               # "Sink lips:", the rooms in the lines under it
# EMG's own sink at a vanity, named in the email: "EMG sinks in the vanities", "Our small rectangle goes in bath 4"
OWN_SINK = re.compile(r"\b(?:emg|our)\b[^.\n]{0,25}\b(?:sinks?|rect\w*|ovals?)\b|\b(?:large|small|lg|sm)\s+(?:rect\w*|ovals?)\b", re.I)
NOT_OURS = re.compile(r"\b(?:not?|isn'?t|aren'?t|won'?t|don'?t|doesn'?t|didn'?t|instead\s+of|rather\s+than|(?:customer|client|owner)'?s|their|his|her)\b", re.I)
VULGAR = {"¼": "1/4", "½": "1/2", "¾": "3/4", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8"}


def said_plainly(text):
    """The text with its sizes as they are read: '1¼' and '1 and 1/4' as '1 1/4', 'one inch' as '1 inch'."""
    for sign, words in VULGAR.items():
        text = text.replace(sign, f" {words}")
    text = re.sub(r"(\d)[ \t]*(?:and|&)[ \t]*(\d+/\d+)", r"\1 \2", text, flags=re.I)
    return re.sub(r"\b(?:one|an?)[ \t]+(?=inch\b)", "1 ", text, flags=re.I)


def rooms_named(text, area=False):
    """The rooms a line of the email names: its words, and a numbered bathroom by its number alone ('no 3'); 'vanity' for
    every bathroom, when the line names none of them. area: the text is a file's area name, where the word counts too
    ('guest 3' is the guest bath, and number 3)."""
    text = text or ""
    numbers = {f"no {n}" for group in BATH_NUMBER.findall(text) for n in re.findall(r"\d+", group)}
    rest = text if area else BATH_NUMBER.sub(" ", text)
    named = {name for name, rx in ROOMS.items() if re.search(rx, rest, re.I)} | numbers
    return named | {"vanity"} if EVERY_BATH.search(rest) and not named & ({*BATHS} | numbers) else named


def rooms_out(text):
    """The text with every room it names as the one word 'room' ('rooms' for "2 vanities": a count, not a size)."""
    text = BATH_NUMBER.sub("room", text)
    for rx in (*ROOMS.values(), EVERY_BATH.pattern):
        text = re.sub(rx, lambda m: "rooms" if m.group().lower().endswith(("s", "S")) else "room", text, flags=re.I)
    return text


def lip_sizes(text):
    """The lip sizes in a line, in inches: never a room's number, a reveal, an overhang or a number of people."""
    text, out = rooms_out(text), []
    for m in LIP_SIZE.finditer(text):
        before, after, words = text[:m.start()], text[m.end():], m.group(1).replace("-", " ")
        if words.isdigit() and (m.group(2) or not m.group(3) and not (LIP_AFTER.match(after) and (
                LIP_BEFORE.search(before) or re.match(r"\s*(?:sink\s+)?lips?\b", after, re.I)))):
            continue
        if "/" in words and int(words.rsplit("/", 1)[1]) not in (2, 4, 8, 16, 32):         # a date, not a size
            continue
        v = num_value(words)
        if v is not None and LIP_SAID[0] <= v <= LIP_SAID[1] and not NOT_A_LIP.match(after) and not NOT_A_LIP_BEFORE.search(before):
            out.append(round(v, 4))
    return out


def lip_parts(line):
    """A line in the parts that each say one thing: by sentence, and at a comma or "and" when every part with a size of its
    own names a room or has the word lip ('Sink lips 1 inch kitchen, 3/4 vanity')."""
    out = []
    for text in re.split(r"(?<=[\w)\"”])[.;]\s+", line):
        cut = [x for x in re.split(r",|&|\band\b", text) if x.strip()]
        sized = [x for x in cut if lip_sizes(x)]
        out += cut if len(sized) > 1 and all(rooms_named(x) or LIP_RE.search(x) for x in sized) else [text]
    return out


def goes_on(text):
    """Whether a part with no word lip only gives a room its size ('3/4 in on kitchen'): nothing else is said in it."""
    rest = re.sub(r"\b(?:rooms?|sinks?|is|are|on|in|for|at|the|all|both|other)\b|[\W_]", " ", LIP_SIZE.sub(" ", rooms_out(text)), flags=re.I)
    return bool(rooms_named(text)) and not rest.strip()


HELD_ONLY = re.compile(r"\b(?:and|yes|yep|no|not|(?:do|does|wo|is)n['’]?t|it|it['’]?s|they|will|sits?|sitting|be|is|are|goes|going|gonna|to|on|with|"
                       r"without|the|an?|its|their|own|both|hangs?|hanging|needs?|needed|required|have|has|any|sinks?|for|in|rooms?)\b|[\W_]", re.I)


MESSAGE = "\f"             # between two of the templater's messages in one thread, on a line of its own, the first message first (Task 86;
#                            service/later.py). What he wrote later counts before what he wrote first


def newest_first(text):
    """His messages of one thread, the newest first; one email is one message."""
    return [words for words in reversed((text or "").split(MESSAGE)) if words.strip()]


YES_OR_NO = re.compile(r"\W*(?:(yes|yep|yeah)(?:\W+(?:it|they)\W+(?:will|does|do|is|are))?"
                       r"|no(?:pe)?(?:\W+(?:it|they)\W+(?:won['’]?t|(?:does|do|is|are)n['’]?t|(?:will|does|do|is|are)\W+not))?)"
                       r"\W*(?:(?:(?:in|on|for|at)\W+)?(?:the\W+)?rooms?\W*)?", re.I)


def lip_and_yes(line):
    """'1 1/8, yes' and '1 1/8, no' on a line of its own, with no more than the word lip or a room beside it (the shop, 2026-12-26): his answer to both
    questions of the sink's row, "please advise the sink lip: customer's sink. Will it sit on its base?": "base" or "anchors". None for any other
    line: a bare "yes" could answer any question, and a number with no inches and no fraction may be a count ("2, yes")."""
    line = rooms_out(said_plainly(line))
    m = LIP_SIZE.search(line)
    if not m or not (m.group(3) or "/" in m.group(1) or "." in m.group(1) or LIP_RE.search(line[:m.start()])) or not lip_sizes("lip " + line):
        return None
    said = YES_OR_NO.fullmatch(line[m.end():])
    if not said or re.sub(r"\b(?:rooms?|sinks?|lips?|sizes?|is|in|on|for|at|the)\b|[\W_]", "", line[:m.start()], flags=re.I):
        return None
    return "base" if said.group(1) else "anchors"


def lip_and_base(line):
    """The size in an answer to both questions of the sink's row, "1 in, on its base", "3/4 yes on base" or "1 in, no anchors needed" (Task 85), or
    just "1 1/8, yes" (lip_and_yes): it is the lip, as nothing else is said in the line. [] for any other line; a number with no inches and no
    fraction may be a count ("2 on base")."""
    if lip_and_yes(line):
        return lip_sizes("lip " + said_plainly(line))
    line = rooms_out(line)
    m = LIP_SIZE.search(line)
    if not m or not (m.group(3) or "/" in m.group(1) or "." in m.group(1)) or not re.search(r"\bon\b|\bwith|\bnot?\b|n['’]?t\b", line[m.end():], re.I):
        return []
    sizes = lip_sizes("lip " + line)
    return sizes if len(sizes) == 1 and re.fullmatch(r"(?:base|bases|anchors?)+", HELD_ONLY.sub("", LIP_SIZE.sub(" ", line, count=1)), re.I) else []


def lip_statements(text, typed=False):
    """Every statement of a lip in the templater's words: [dict(sizes, rooms, quote, message)]. A line with the word lip or lips and
    a size, or one that says there is none (sizes [0.0]: "The sink has no lip"); and what goes on under it, or in the same
    line, with another room ('Sink lips 7/8 inch in the vanities' / '1 1/4 in kitchen'). The word with no size states nothing,
    but as a heading ("Sink lips:"). Quoted lines (>) are an earlier message. message: which of his messages says it (MESSAGE), 0 the first.
    typed: a note on the drawing answers no question ("1 1/8, no")."""
    out, before, at = [], None, 0                                        # before: "said" or "heading", the line above
    for n, line in ((n, line) for n, words in enumerate(said_plainly(text or "").split(MESSAGE)) for line in words.splitlines()):
        before, at = before if n == at else None, n
        if line.lstrip().startswith(">") or not line.strip() or typed and lip_and_yes(line):
            before = None
            continue
        went_on = "heading" if LIP_HEADING.fullmatch(line) else None
        answers = lip_parts(line)
        if lip_and_base(line) and sum(bool(rooms_named(x)) for x in answers) < 2:      # "1 1/4 in. On its base"; not "Vanity 1 in. Kitchen on base"
            answers = [line]
        if not LIP_RE.search(line) and all(map(lip_and_base, answers)):
            out += [dict(sizes=lip_and_base(x), rooms=rooms_named(x), quote=x.strip(), message=n) for x in answers]
            before = "said"
            continue
        for part in lip_parts(line):
            sizes, lip = lip_sizes(part), LIP_RE.search(part)
            if not lip and before and goes_on(part):
                sizes = sizes or (lip_sizes("lip " + part) if before == "heading" else [])     # "Kitchen 1" under "Sink lips:"
            elif not lip or not (sizes or NO_LIP.search(part)):
                continue
            if sizes or lip:
                out.append(dict(sizes=sizes or [0.0], rooms=rooms_named(part), quote=part.strip(), message=n))
                before = went_on = before if before == "heading" and not lip else "said"
        before = went_on
    return out


def speaks_of(rooms, job, island=None):
    """Whether words that name these rooms speak of a sink in this drawing. No room named: of every sink of the email.
    island: the sink's top is an island, in a drawing that has both (True or False), or None: not told apart."""
    here, kind = rooms_named(job.get("area"), area=True), job.get("type")
    if not rooms:
        return True
    if kind == "kitchen" and "kitchen" not in rooms and rooms & {"island", "perimeter"}:
        if island is None and len({"island", "perimeter"} & here) == 1:                  # the file is one of the two
            island = "island" in here
        return ("island" in rooms and island is not False) or ("perimeter" in rooms and island is not True)
    if kind == "bar":
        here.discard("kitchen")                                                          # "kitchen coffee bar" is the bar
    return bool(rooms & here) or {"kitchen": "kitchen", "bar": "bar", "vanity": "vanity"}.get(kind) in rooms


def which_top(p, both, job, beside=(), said=()):
    """Which of a kitchen's tops a sink's top is, for words that name one (the lip; how the sink is held): True, the island; False, not the island; None,
    not told apart, and words on either may be about it. A drawing with both kinds of tops tells it (is_island), and so does its file's name. Else (Task
    85) the email's other drawings, when they are named after one of the two, or the templater's words, when they name the island and the kitchen each
    (said: the rooms of each statement): then a top at a wall is not the island."""
    if both:
        return is_island(p)
    here, others = (rooms & {"island", "perimeter"} for rooms in (
        rooms_named(job.get("area"), area=True), {w for b in beside for w in rooms_named(job_from_filename(b)["area"], area=True)}))
    if len(here) == 1 or not here and len(others) == 1:
        return "island" in here if here else "perimeter" in others
    if any("island" in rooms for rooms in said) and any(rooms & {"kitchen", "perimeter"} and "island" not in rooms for rooms in said):
        return not any(s.color == "red" for s in p.sides)
    return None


def closest(said, rooms, island=None):
    """Of what is said of a sink, room by room (rooms: of one statement), what is closest to it: on the island the words that name the island, before those
    that name its kitchen (Task 85: "Island sink on anchors. Kitchen sink on its base"); on a run those that name the perimeter, then those that don't
    name the island; then words that name a room, before those for all sinks."""
    near = {True: [lambda r: "island" in r], False: [lambda r: "perimeter" in r, lambda r: r and "island" not in r]}.get(island, [])
    return next((out for out in ([s for s in said if right(rooms(s))] for right in near + [bool]) if out), said)


def written_lip(said, typed, job, island=None):
    """The lip the templater wrote for a sink of this drawing: dict(sizes (in; [0.0]: he says there is none), email, dxf (his
    words, as found in each), other (his words about the lips of other rooms)). said: the statements of the email
    (lip_statements), where one that names the room counts before one for all sinks, and of those what he wrote last; typed: those typed on the
    drawing, which speak of its own sinks."""
    mine = closest([s for s in said if speaks_of(s["rooms"], job, island)], lambda s: s["rooms"], island)
    mine = [s for s in mine if s["message"] == max(x["message"] for x in mine)]
    sizes = {v for s in mine + typed for v in s["sizes"] if v} or ({0.0} if mine or typed else set())
    return dict(sizes=sorted(sizes), email=[s["quote"] for s in mine], dxf=[s["quote"] for s in typed],
                other=[s["quote"] for s in said if s not in mine and s["rooms"]])


def own_sink_said(email_text, job):
    """(the library sink's name or None, his words) when the email says that this VANITY's sink is one of EMG's own, else
    None. Never for a kitchen or a bar: the library sinks are for vanities only."""
    if job["type"] != "vanity":
        return None
    for line in (email_text or "").splitlines():
        m = OWN_SINK.search(line)
        if m and not line.lstrip().startswith(">") and not NOT_OURS.search(line[:m.start()]) and speaks_of(rooms_named(line), job):
            return sink_name(line), line.strip()
    return None


def box_size(piece, cab):
    """Sink cabinet box measured the way the cabinet faces: side to side (between the two side panels) and front to back."""
    c = cab["poly"].centroid
    fronts = [s for s in piece.sides if s.role == "front"] or [s for s in piece.sides if s.color in POLISHED and s.role != SINK_SIDE]
    if not fronts:
        return None
    front = min(fronts, key=lambda s: s.line.distance(c))
    u, n_in = front.direction, (-front.normal[0], -front.normal[1])
    pts = list(cab["poly"].exterior.coords)[:-1]
    if len(pts) != 4:
        pts = list(cab["poly"].minimum_rotated_rectangle.exterior.coords)[:-1]
    by_depth = sorted(pts, key=lambda q: dot(q, n_in))
    near, far = by_depth[:2], by_depth[2:]                     # the two corners at the front of the box, the two at the back
    by_side = sorted(pts, key=lambda q: dot(q, u))
    left, right = by_side[:2], by_side[2:]
    rt = (n_in[1], -n_in[0])                    # to the right of someone standing at the front edge, facing the wall
    by_rt = sorted(pts, key=lambda q: dot(q, rt))
    return dict(front=front, width_front=dist(*near), width_back=dist(*far), depth_a=dist(*left), depth_b=dist(*right),
                behind_front=min(front.line.distance(Point(q)) for q in near),
                right=rt, n_in=n_in, left_panel=tuple(by_rt[:2]), right_panel=tuple(by_rt[2:]))


def sink_survey(data, pieces):
    """One row per sink position on a top: the cabinet box, what cut-out (if any) sits in it, and what is drawn around it."""
    rows = []
    for p in pieces:
        if p.kind != "top":
            continue
        near = p.poly.buffer(0.1)
        sinks = []
        for lp in p.inner_loops:                                   # cut-out drawn straight on the outline layer
            if "green" in lp["colors"]:
                sinks.append(dict(source="drawn", name=None, geom=LineString(lp["poly"].exterior.coords), poly=lp["poly"]))
            elif lp["kind"] == "drop-in":                          # a small red cut-out: a drop-in sink (2026-12-09)
                sinks.append(dict(source="drop-in", name=None, geom=LineString(lp["poly"].exterior.coords), poly=lp["poly"], loop=lp))
        for layer in sorted(p.cutouts):                            # cut-out placed from the library, on its own layer
            segs = [s for s in data["segs"] if s.layer == layer and s.color == "green" and near.contains(Point(s.mid))]
            if segs:
                g = unary_union([LineString(s.points(0.02)) for s in segs])
                sinks.append(dict(source="library", name=layer.replace("_", " "), geom=g, poly=g.convex_hull))
        for sk in sinks:                                           # a cut-out the templater names: one of EMG's library sinks
            if sk["source"] == "drawn":                            # named at the cut-out, or anywhere in its cabinet box
                boxes = [c["poly"] for c in p.sink_cabinets if c["poly"].buffer(0.5).contains(sk["poly"].representative_point())]
                name = typed_sink(data, sk["poly"]) or next(filter(None, (typed_sink(data, b, near=0.0) for b in boxes)), None)
                if name:
                    sk.update(source="library", name=name, typed=True)
        mine, used = [], set()
        for cab in [c for c in p.sink_cabinets if not c.get("cooktop")] or [None]:     # a cooktop box is not a sink cabinet
            inside = [k for k, sk in enumerate(sinks) if cab is None or cab["poly"].buffer(0.5).contains(sk["poly"].representative_point())]
            used |= set(inside)
            if not inside:
                if cab is not None:                                # an empty box may name the library sink the shop cuts there
                    mine.append(dict(piece=p, cabinet=cab, sink=None, typed=typed_sink(data, cab["poly"])))
                continue
            for k in inside:
                mine.append(dict(piece=p, cabinet=cab, sink=sinks[k]))
        for k, sk in enumerate(sinks):
            if k not in used:
                mine.append(dict(piece=p, cabinet=None, sink=sk))
        # what is drawn around each sink: the sink edge, lines behind it, holes
        bridged = {x.handle for path in data.get("bridged", []) for x in path}
        blacks = [s for s in data["segs"] if s.color == "black" and s.kind in ("LINE", "ARC") and s.layer not in ANNOTATION_LAYERS and s.handle not in bridged
                  and near.contains(Point(s.mid))]
        skip = {x.handle for x in p.cabinet_lines + p.wall_lines + p.centerlines + p.marks} | {x.handle for c in p.black_boxes for x in c}
        for r in mine:
            r["box"] = box_size(p, r["cabinet"]) if r["cabinet"] else None
            if not r["sink"]:
                continue
            g, poly = r["sink"]["geom"], r["sink"]["poly"]
            b = g.bounds
            r["size"] = (b[2] - b[0], b[3] - b[1])
            bx = r["box"]
            if r["sink"]["source"] == "drop-in":                     # along its own sides, side to side first
                lp = r["sink"]["loop"]
                r["size"] = loop_size(lp["poly"], lp["segs"], bx["right"] if bx else right_for(p, lp["poly"]))
            elif bx and min(abs(bx["right"][0]), abs(bx["right"][1])) > math.sin(math.radians(5)):
                # a sink cabinet set at an angle (a corner sink): the cut line measured along the box, not across the sheet
                pts = geom_points(g)
                r["size"] = tuple(max(dot(q, a) for q in pts) - min(dot(q, a) for q in pts) for a in (bx["right"], bx["n_in"]))
            outside = [s for s in blacks if s.handle not in skip and not poly.buffer(-0.02).contains(Point(s.mid)) and g.distance(Point(s.mid)) < 6]
            offs = sorted(min(g.distance(Point(q)) for q in s.points(0.1)) for s in outside)
            rings = []                                                 # distances of black lines outside the cut line,
            for d in offs:                                             # merged when closer than 1/8 in (corner radii wobble)
                if not rings or d - rings[-1] > 0.125:
                    rings.append(d)
            r["rings"] = [round(d * 64) / 64 for d in rings]
            r["holes"] = [dict(color=h.color, dia=2 * h.r, centre=g.distance(Point(h.center)), edge=g.distance(Point(h.center)) - h.r)
                          for h in p.holes if g.distance(Point(h.center)) < 8]
            # the stone's overhang over the sink = cut line to the sink edge: the black line that runs ALONGSIDE the cut line,
            # just outside it. A line that merely crosses or touches the cut line (a centre line) is not the sink edge.
            r["over_sink"] = r["over_sides"] = r["over_corners"] = r["line_behind"] = None
            spans = []
            r["outside"] = []                                          # (line, nearest, farthest from the cut line): for R3f
            for s in outside:
                ds = [g.distance(Point(q)) for q in resample(s.points(0.05), 0.1)]
                spans.append((min(ds), max(ds), s.length))
                r["outside"].append((s, min(ds), max(ds)))
            edge = [t for t in spans if t[0] <= 0.5 and t[1] - t[0] <= 0.4]
            if edge:
                sides_ = [t for t in edge if t[2] >= 3.0] or edge              # the long pieces are the sides of the sink,
                corners_ = [t for t in edge if t[2] < 3.0] if len(sides_) < len(edge) else []   # the short ones its corners
                base = min(t[0] for t in sides_)
                r["over_sink"] = round(base * 64) / 64
                r["over_sides"] = (base, max(t[1] for t in sides_))
                r["over_corners"] = (min(t[0] for t in corners_), max(t[1] for t in corners_)) if corners_ else None
                # the next line out, unless it belongs to a hole (its edge or its centre): until 2026-12-23 it was read as the
                # lip. The templater never draws the lip, so it only gets a line in the report
                if r["sink"]["source"] == "drawn":
                    for d in r["rings"]:
                        behind = d - r["over_sink"]
                        hole_line = any(abs(d - h["edge"]) < 1 / 32 or abs(d - h["centre"]) < 1 / 32 for h in r["holes"])
                        if LIP_MIN <= behind <= LIP_MAX and not hole_line:
                            r["line_behind"] = behind
                            break
        rows += mine
    return rows


def own_words(sk):
    """'EMG sink (small rect)': one of the shop's own sinks, by its name on the drawing or in the email ('EMG sink' when the
    email gives no name)."""
    return "EMG sink" + (f" ({sk['name'].lower()})" if sk["name"] else "")


def sink_cabinets(survey):
    """Every sink cabinet box drawn, once: width side to side between the panels, depth front to back, and whose sink."""
    out, seen = [], set()
    for r in survey:
        bx, cab = r.get("box"), r.get("cabinet")
        if not bx or id(cab) in seen:
            continue
        seen.add(id(cab))
        wf, wb = bx["width_front"], bx["width_back"]
        depth = (bx["depth_a"] + bx["depth_b"]) / 2
        width = inch((wf + wb) / 2) if inch(wf) == inch(wb) else f"{inch(min(wf, wb))}–{inch(max(wf, wb))}"      # low to high
        sk = r["sink"]
        kind = ("drawn green: is it the sink cabinet?" if sk is None and cab.get("color") == "green"
                else (f"EMG sink ({r['typed']})" if r.get("typed") else "EMG sink") + ", cut-out added by the shop" if sk is None
                else own_words(sk) if sk.get("typed") or sk.get("said") else "EMG library sink" if sk["source"] == "library"
                else f"drop-in sink, cut-out {size_text(*r['size'])}" if sk["source"] == "drop-in" else "customer's sink")
        short = f"{width} wide × {inch(depth)} deep ({r['piece'].label}, {kind})"
        fit = r.get("fit")
        if fit and fit["sink"] is not None and fit["how"] != "drop-in":
            how = f"cut-out + {reveal_text(fit)}; " if fit.get("reveal") else ""
            short += f", sink {inch(fit['sink'], 32)} ({how}{spare_text(fit['spare'])})"
        out.append(dict(piece=r["piece"].label, width_front=wf, width_back=wb, depth=depth, kind=kind, short=short,
                        fit=fit_json(fit), _row=r))
    return out


# ----------------------------------------------------------------------------
# R3c - the center of a sink against the middle of its cabinet (Task 80)
# ----------------------------------------------------------------------------
# The shop, 2026-12-24: "[the templater] drew a line a little bit shifted from the center to the left - that line will be center of the sink and it
# is clearly shifted as you can see and it is also not same as cabinet center overall but the most important it is not center of the cabinet
# itselft. This must a warning but not critical"
CENTER_OFF = 1 / 4          # in: a sink no further than this from the middle of its cabinet is in the middle. Of 58 on the stored drawings 52
#                             are, none is between 1/4" and 1/2" off, six are further
CENTER_SAME = 1 / 8         # in: this near the middle of the whole cabinet it is meant to be there: the question says so
CENTER_NEAR = 3.0           # in: the cabinet's front line is no further than this from the front of the sink's box
CENTER_TITLE = "sink center is"         # how its finding begins: marks.py puts its pin on the center's line


def box_frame(poly, rt, n_in):
    """A sink cabinet's box as it faces, rt to the right and n_in to the wall: (its left side, its right side, half way back; its front, its back)."""
    pts = list(poly.exterior.coords)[:-1]
    ts, far = [dot(q, n_in) for q in pts], max(abs(dot(q, rt)) for q in pts) + 10
    tm = (min(ts) + max(ts)) / 2
    got = poly.intersection(LineString([(rt[0] * s + n_in[0] * tm, rt[1] * s + n_in[1] * tm) for s in (-far, far)]))
    ss = [dot(q, rt) for g in getattr(got, "geoms", [got]) for q in g.coords]
    return min(ss), max(ss), min(ts), max(ts)


def sink_lines(data, pieces):
    """The center line the templater draws through a sink's cabinet: a black line square to the front, through the middle part of its box. It is
    kept with the cabinet (cab["line"]) and is no cabinet line of the top (one was read as a seating overhang of 11 13/16"). Two of them
    beside each other are two sinks in one cabinet, whose middle says nothing of either.
    With no cabinet drawn at all (Task 84): the only line of a top, square to its front and in the middle of it, is the center line of its sink too
    (two vanities said "seating 23 11/16\"")."""
    for p in pieces:
        front = max((s for s in p.sides if s.role == "front"), key=lambda s: s.chord, default=None)
        if p.kind == "top" and p.cabinet_lines and not p.sink_cabinets and front is not None:
            along = [dot(q, front.direction) for s in p.sides for q in (s.p0, s.p1)]
            if all(ln.kind == "LINE" and abs(dot(ln.tangent(False), front.normal)) >= math.cos(math.radians(5))
                   and abs(dot(ln.mid, front.direction) - (min(along) + max(along)) / 2) <= MIDDLE_NEAR for ln in p.cabinet_lines):
                p.centerlines, p.cabinet_lines = p.centerlines + p.cabinet_lines, []
        boxed = {s.handle for ch in p.black_boxes for s in ch}
        for cab in p.sink_cabinets:
            bx = box_size(p, cab)
            if bx is None:
                continue
            rt, n_in = bx["right"], bx["n_in"]
            lo, hi, _, _ = box_frame(cab["poly"], rt, n_in)
            lines = [s for s in data["segs"] if s.kind == "LINE" and s.color == "black" and s.layer not in ANNOTATION_LAYERS and s.handle not in boxed
                     and s.length >= 4 and abs(dot(s.tangent(False), n_in)) >= math.cos(math.radians(5))
                     and lo + 0.2 * (hi - lo) < dot(s.mid, rt) < hi - 0.2 * (hi - lo) and LineString([s.p0, s.p1]).intersection(cab["poly"]).length >= 2]
            at = [dot(s.mid, rt) for s in lines]
            if lines and max(at) - min(at) <= 1.0:
                cab["line"] = max(lines, key=lambda s: s.length)
            handles = {s.handle for s in lines}
            p.centerlines += [s for s in p.cabinet_lines if s.handle in handles]
            p.cabinet_lines = [s for s in p.cabinet_lines if s.handle not in handles]


def sink_centers(survey):
    """R3c: per sink cabinet, where the center of its sink is, that of its cut-out or else the templater's line through the box, against the
    middle between its two side panels, half way back: [dict(piece, off (to the right as seen from the front; left: under 0), cut (told by the
    cut-out), width (between the panels), whole (it is the middle of the whole cabinet), moved (R3f says already how far the cut-out must move to
    the middle), at, pts (the center's line, from front to back), ends (the middle's))]. Two sinks in one cabinet are not judged."""
    out, seen = [], set()
    for r in survey:
        p, cab, bx = r["piece"], r.get("cabinet"), r.get("box")
        if not cab or not bx or id(cab) in seen:
            continue
        seen.add(id(cab))
        sinks, line = [x["sink"]["poly"] for x in survey if x.get("cabinet") is cab and x.get("sink")], cab.get("line")
        a, b = rect_sides(cab["poly"])
        if len(sinks) > 1 or not sinks and line is None or cab["poly"].area < SQUARE_BOX * a * b:      # a corner cabinet has no plain middle
            continue
        rt, n_in = bx["right"], bx["n_in"]
        lo, hi, t0, t1 = box_frame(cab["poly"], rt, n_in)
        at = [dot(q, rt) for q in (sinks[0].exterior.coords if sinks else [line.mid])]
        center, middle = (min(at) + max(at)) / 2, (lo + hi) / 2
        front = [dot(q, rt) for s in p.cabinet_lines if abs(dot(s.tangent(False), rt)) >= math.cos(math.radians(5))
                 and abs(dot(s.mid, n_in) - t0) <= CENTER_NEAR for q in (s.p0, s.p1)]
        whole = (min(front) + max(front)) / 2 if front else None

        def on(s, t):
            return rt[0] * s + n_in[0] * t, rt[1] * s + n_in[1] * t
        out.append(dict(piece=p, off=center - middle, cut=bool(sinks), width=hi - lo, moved=any(past_a_panel(x.get("fit")) for x in survey
                                                                                                if x.get("cabinet") is cab),
                        whole=whole is not None and abs(center - whole) <= CENTER_SAME and abs(whole - middle) > CENTER_OFF,
                        at=on(center, (t0 + t1) / 2), pts=[line.p0, line.p1] if line is not None and abs(dot(line.mid, rt) - center) <= CENTER_SAME
                        else [on(center, t0), on(center, t1)], ends=[on(middle, t0), on(middle, t1)]))
    return out


MIDDLE_NEAR = 0.5          # in: this near the middle of a top its only line is its sink's center line (sink_lines)
SQUARE_BOX = 0.95          # R3c (Task 84): a sink cabinet with less of its rectangle than this is a corner cabinet, cut off at an angle
CENTERED = r"cent(?:er|re)(?:ed|d)?\b"
NOT_CENTERED = re.compile(rf"\b(?:not|isn'?t|wasn'?t|aren'?t|off)\W+(?:\w+\W+){{0,2}}{CENTERED}", re.I)      # "was not centered with", "off center"
MOVED = re.compile(r"\b(?:cheat(?:ed|ing)?|moved?|moving|shift(?:ed|ing)?)\b", re.I)
OF_A_SINK = re.compile(r"\b(?:sinks?|cabinets?|faucets?|bowls?|vanity|windows?)\b", re.I)


def center_said(email_text, job):
    """R3c (Task 84): the templater's own words that a sink of this drawing does not stand in the middle, or that he moved it ("Sink cabinet was not
    centered with the window so I cheated it a half inch"): the line, with the next one where that says it. None when he wrote nothing of it; a
    quoted line (>) is not his."""
    lines = [ln.strip() for ln in (email_text or "").splitlines() if ln.strip() and not ln.lstrip().startswith(">")]
    for n, ln in enumerate(lines):
        two = " ".join(lines[n:n + 2])
        said = ln if NOT_CENTERED.search(ln) or re.search(rf"\b{CENTERED}", ln, re.I) and MOVED.search(ln) else \
            two if re.search(rf"\b{CENTERED}", ln, re.I) and MOVED.search(two) else None
        if said and OF_A_SINK.search(said) and speaks_of(rooms_named(said), job):
            return said
    return None


def rule_sink_centers(centers, findings, said=None):
    """R3c: a WARNING, never more and never less, where the center of a sink is over CENTER_OFF from the middle of its cabinet, also where R3f says
    that it is too close to a panel (the shop, 2026-12-26: "more info about off center wont hurt"). said: the templater's own words about it
    (center_said): then the row says so and asks nothing (`told`). Not a second one beside R3f's warning that says how far to move it."""
    for c in centers:
        off = round16(abs(c["off"])) > CENTER_OFF and not c["moved"]
        c["asked"], c["told"] = off, bool(off and said)
        if not off:
            continue
        side, size = "right" if c["off"] > 0 else "left", inch(abs(c["off"]))
        findings.append(Finding("R3", "WARNING", c["piece"].label, f"{CENTER_TITLE} {size} {side} of the middle of the sink cabinet", [
            f"{'The middle of the cut-out' if c['cut'] else 'The center line drawn in the box'} is {abs(c['off']):.3f} to the {side} of the middle between the "
            f"side panels ({inch(c['width'])} apart), as seen from the front of the cabinet."
            + (" It is the middle of the whole cabinet." if c["whole"] else "") + (f' The email: "{said}"' if said else "")], at=c["at"],
            email=mail("Sink", f"center **{size}** {side} of the middle of the sink cabinet{' (it is the middle of the whole cabinet)' if c['whole'] else ''}"
                       + (", as you wrote" if said else ": is that right?"), asks="center")))


# ----------------------------------------------------------------------------
# R3f - does the sink fit between the panels of its cabinet? (draft, 2026-12-02)
# ----------------------------------------------------------------------------
INSTALLERS_LINE = "Installers: put the sink in the cabinet before the countertop goes on."


def geom_points(g):
    """Every vertex of a line, a polygon or a collection of them."""
    if hasattr(g, "geoms"):
        return [q for part in g.geoms for q in geom_points(part)]
    if hasattr(g, "exterior"):
        return list(g.exterior.coords)
    return list(g.coords)


def num_value(txt):
    """'1 1/8' -> 1.125, '3/4' -> 0.75, '.75' -> 0.75, '1' -> 1.0."""
    txt = txt.strip()
    m = re.fullmatch(r"(\d+)\s+(\d+)/(\d+)", txt)
    if m:
        return int(m[1]) + int(m[2]) / int(m[3]) if int(m[3]) else None
    m = re.fullmatch(r"(\d+)/(\d+)", txt)
    if m:
        return int(m[1]) / int(m[2]) if int(m[2]) else None
    try:
        return float(txt)
    except ValueError:
        return None


def stated_lip(written):
    """The lip the fit counts with: (inches, where it is written) when exactly one size is written for the sink, else None."""
    if len(written["sizes"]) != 1:
        return None
    return written["sizes"][0], "the email" if written["email"] else "the DXF text"


def lip_words(written):
    """'1" lip', '3/4" or 1" lip', 'no lip': what the templater wrote, for the picture and the email's row; None: nothing."""
    if not written or not written["sizes"]:
        return None
    return "no lip" if written["sizes"] == [0.0] else " or ".join(inch(v) for v in written["sizes"]) + " lip"


def sink_fit(r, lip=None):
    """R3f: does the sink fit between the side panels of its cabinet box? Measured across the box; left and right as
    seen by someone standing at the front edge. The sink's outer size comes from the first of: a black outline drawn
    round the cut-out (the other templater draws one), the lip written in the email or DXF text (the rim taken as the
    same all round). With none of these the outer size is not known, and only the cut-out is measured. A line behind the
    sink edge is not read as its rim (2026-12-23)."""
    bx, sk = r.get("box"), r.get("sink")
    if not bx or not sk:
        return None
    rt, n_in = bx["right"], bx["n_in"]

    def inward_from(panel, other):
        a, b = panel
        d = unit(sub(b, a))
        n = (-d[1], d[0])
        mid_other = ((other[0][0] + other[1][0]) / 2, (other[0][1] + other[1][1]) / 2)
        if dot(sub(mid_other, a), n) < 0:
            n = (-n[0], -n[1])
        return lambda q: dot(sub(q, a), n)          # how far q is inside the box from this panel line
    from_left = inward_from(bx["left_panel"], bx["right_panel"])
    from_right = inward_from(bx["right_panel"], bx["left_panel"])
    cut = [q for q in resample(geom_points(sk["geom"]), 0.1)] if sk["source"] == "drawn" else geom_points(sk["geom"])
    c_rt = [dot(q, rt) for q in cut]
    c_in = [dot(q, n_in) for q in cut]
    fit = dict(piece=r["piece"].label, cut=max(c_rt) - min(c_rt), cut_left=min(from_left(q) for q in cut),
               cut_right=min(from_right(q) for q in cut), sink=None, how=None, left=None, right=None, space=None,
               spare=None, move=None, beside=None, offset=None, at=(sk["poly"].centroid.x, sk["poly"].centroid.y))

    # 1. a black outline drawn round the cut-out: the nearest ring of lines past the sink edge that runs along both sides
    base = r.get("over_sink") or 0.0
    fit["reveal"] = 0.0
    lo, hi = min(c_rt), max(c_rt)
    n0, n1 = min(c_in), max(c_in)
    if sk["source"] == "drop-in":
        # a drop-in sink hangs from its rim on the stone: only the cut-out goes between the panels (2026-12-09)
        base = 0.0
        fit.update(how="drop-in", sink=fit["cut"], offset=0.0, left=fit["cut_left"], right=fit["cut_right"])
    rings = sorted(((d0, s) for s, d0, _ in r.get("outside", []) if LIP_MIN <= d0 - base <= LIP_MAX
                    and sk["source"] != "drop-in"), key=lambda x: x[0])
    groups = []
    for d0, s in rings:
        if groups and d0 - groups[-1][0] <= 0.125:
            groups[-1][1].append(s)
        else:
            groups.append((d0, [s]))
    for d0, segs in groups:
        pts = [q for s in segs for q in resample(s.points(0.05), 0.1)]
        beside = [q for q in pts if n0 <= dot(q, n_in) <= n1]
        left = [q for q in beside if dot(q, rt) < lo - 0.1]
        right = [q for q in beside if dot(q, rt) > hi + 0.1]
        ends = [q for q in pts if dot(q, n_in) < n0 - 0.1 or dot(q, n_in) > n1 + 0.1]
        if left and right and ends:
            fit.update(how="outline", ring=d0, sink=max(dot(q, rt) for q in right) - min(dot(q, rt) for q in left),
                       left=min(from_left(q) for q in left), right=min(from_right(q) for q in right),
                       beside=[(q[0], q[1]) for q in left + right])
            break
    else:
        # 2. the lip stated in the email or DXF text: the cut-out plus that much
        if fit["how"] == "drop-in":
            pass
        elif lip is not None and not sk.get("typed") and not sk.get("said"):     # a stated lip is for a customer's sink, not for EMG's
            # a customer's sink with no sink line: the templater cut the cut-out with the usual 1/8" reveal in it (the shop, 2026-12-09, Q19)
            rev = REVEAL if r.get("over_sink") is None and sk["source"] == "drawn" else 0.0
            fit.update(how=f"lip in {lip[1]}", offset=base + rev + lip[0], lip=lip[0], reveal=rev)
        if fit["offset"] is not None and fit["how"] != "drop-in":
            e = fit["offset"]
            fit.update(sink=fit["cut"] + 2 * e, left=fit["cut_left"] - e, right=fit["cut_right"] - e)
    fit["over"] = base
    if fit["sink"] is not None:
        fit["space"] = fit["left"] + fit["sink"] + fit["right"]
        fit["spare"] = fit["left"] + fit["right"]
        fit["move"] = (fit["left"] - fit["right"]) / 2          # + = the cut-out moves to the left
    fit["level"], fit["installers"] = fit_level(fit)

    # for the pictures: the box frame (s across the box to the right, t from the front toward the wall); the box is sL to sR and b0 to b1,
    # the cut-out c0 to c1 and n0 to n1, the sink s0 to s1 and o0 to o1
    tm = (n0 + n1) / 2

    def panel_s(panel):
        (a, b), ta, tb = panel, dot(panel[0], n_in), dot(panel[1], n_in)
        k = (tm - ta) / (tb - ta) if abs(tb - ta) > 1e-9 else 0.5
        return dot((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k), rt)
    ts = [dot(q, n_in) for panel in (bx["left_panel"], bx["right_panel"]) for q in panel]
    frame = dict(rt=rt, n_in=n_in, tm=tm, sL=panel_s(bx["left_panel"]), sR=panel_s(bx["right_panel"]), b0=min(ts), b1=max(ts), c0=lo, c1=hi, n0=n0, n1=n1)
    if fit["how"] == "outline":                                 # the outline as drawn, front to back about the ring's distance out
        frame.update(s0=min(dot(q, rt) for q in fit["beside"]), s1=max(dot(q, rt) for q in fit["beside"]),
                     o0=n0 - fit["ring"], o1=n1 + fit["ring"])
    elif fit["sink"] is not None:
        e = fit["offset"]
        frame.update(s0=lo - e, s1=hi + e, o0=n0 - e, o1=n1 + e)
    fit["_frame"] = frame
    return fit


def fit_level(fit):
    """The worst R3f level that applies, and whether the installers' line goes with it. A drop-in sink: only whether the
    cut-out fits between the panels at all."""
    if fit["how"] == "drop-in":
        return ("CRITICAL" if fit["spare"] < -1 / 64 else None), False
    if fit["sink"] is None:
        return ("CHECK" if min(fit["cut_left"], fit["cut_right"]) < SINK_CUTOUT_NEAR else None), False
    if fit["spare"] < -1 / 64:
        return "CRITICAL", False
    if min(fit["left"], fit["right"]) < -1 / 64:                   # crosses a panel line as drawn
        return "WARNING", fit["spare"] / 2 < SINK_TIGHT
    if min(fit["left"], fit["right"]) < SINK_TIGHT:
        return "WARNING", True
    if round32(min(fit["left"], fit["right"])) < SINK_ANCHORS:     # little room for the anchors (the shop, 2026-12-07)
        return "WARNING", False
    return None, False


def spare_text(spare):
    return f"{inch(spare, 32)} spare" if spare >= -1 / 64 else f"{inch(-spare, 32)} too wide"


def lip_of(r) -> dict:
    """What the CNC check needs of the templater's sink in a cabinet (Task 52, the room for the sink's anchors): the lip,
    when it is known (stated in the email or in a note, or an outline drawn round the cut-out, as the other templater
    does), with how; the stone's overhang over the sink, when he drew the sink edge line; lip_known: these facts carry the
    two (older facts do not). A line behind the sink edge is no lip (Task 75; older facts may still say "lip line").
    held, held_how: how the sink is held, "base", "anchors" or "farmhouse", and whose words say so; None: not known (Task 85)."""
    fit = (r or {}).get("fit") or {}
    how = fit.get("how")
    lip = None
    if how == "outline" and fit.get("ring") is not None:
        lip = fit["ring"] - ((r or {}).get("over_sink") or 0.0)
    elif isinstance(how, str) and how.startswith("lip in"):
        lip = fit.get("lip")
    over = (r or {}).get("over_sink")
    return dict(lip=(round(lip, 4) if isinstance(lip, (int, float)) else None), lip_how=(how if lip is not None else None),
                over_sink=(round(over, 4) if isinstance(over, (int, float)) else None), lip_known=True,
                held=((r or {}).get("held") or (None, None))[0], held_how=((r or {}).get("held") or (None, None))[1])


def fit_json(fit):
    if not fit:
        return None
    keys = ("how", "lip", "reveal", "cut", "sink", "space", "left", "right", "spare", "move", "cut_left", "cut_right", "level", "installers")
    room, of_room = fit.get("room"), ("left", "right", "need", "base", "rim", "how", "words", "ok", "middle")          # Task 85: to the panels
    pick = lambda d, names: {k: (round(d[k], 3) if isinstance(d.get(k), float) else d.get(k)) for k in names}
    return dict(pick(fit, keys), room=pick(room, of_room) if room else None)


def fit_source(fit):
    c = inch(fit["cut"], 32)
    if fit["how"] == "outline":
        return "from the black outline drawn round the cut-out"
    if fit.get("reveal"):
        return (f"the cut-out {c} + {reveal_text(fit)} (no sink line drawn: the usual {inch(REVEAL)} reveal counted; "
                f"the lip stated in {fit['how'][7:]})")
    over = f"{inch(fit['over'], 32)} reveal + " if fit["over"] else ""
    return f"the cut-out {c} plus {inch(fit['offset'], 32)} a side ({over}the {inch(fit['lip'], 32)} lip stated in {fit['how'][7:]})"


def reveal_text(fit):
    """'1/8" reveal + 3/4" lip each side': how the sink's size was made up when the reveal was counted."""
    return f"{inch(fit['reveal'], 32)} reveal + {inch(fit['lip'], 32)} lip each side"


def side_free(name, v):
    return f"on the {name} the sink runs {inch(-v, 32)} ({-v:.3f}) past the panel line" if v < -1 / 64 \
        else f"{inch(max(v, 0), 32)} ({v:.3f}) free on the {name}"


def past_a_panel(fit):
    """Whether a sink that could go in runs past the line of a side panel as it is drawn: its cut-out has to move."""
    return bool(fit) and fit["level"] == "WARNING" and min(fit["left"], fit["right"]) < -1 / 64


# ---- how a customer's sink is held, in the templater's words (Task 85): on its base, on anchors, or it is a farmhouse sink
_NOT = r"\b(?:not?|never|without|cannot|(?:do|does|did|is|are|was|were|wo|would|ca|has|have|had)n['’]?t)\b"
_CABINET = r"(?!\s+(?:cabinets?|cabs?|units?|drawings?|files?|plans?|mou?ld\w*|trim|boards?)\b)"           # "on the base cabinets": no base of a sink
_ON = r"\bon(?:to)?\s+(?:(?:top\s+of|it['’]?s|the|an?|their|own|cabinets?|wood(?:en)?|plywood|solid)\s+)*"
_STANDS = r"\b(?:sit|stand|rest|set|lay|lie|go|place|mount|install|support|h[eo]ld)(?:s|es|ts|ting|ing|ed|d)?\s+(?:(?:up|down|right|directly)\s+)?"
_NEEDED = r"(?:needed|required|necessary)"
# (the words, what they say, what they say after a "not", whether the part must speak of the sink)
HELD = [(re.compile(rx, re.I), says, denied, named) for rx, says, denied, named in (
    (rf"{_ON}bases?\b{_CABINET}|{_STANDS}{_ON}(?:bottom|platform|shelf|supports?|frame|cradle|ledger|plywood|2\s?x\s?[46]s?)\b"
     r"|\b(?:supported|held|carried)\s+(?:up\s+)?from\s+(?:below|under(?:neath)?|the\s+bottom)\b", "base", "anchors", False),
    (rf"\b(?:no|without)\s+(?:need\s+(?:for|of)\s+)?(?:(?:an?|its|own)\s+)*base\b{_CABINET}", "anchors", None, False),
    (r"^\W*(?:(?:it['’]?s|an?|the|own)\s+)*base\W*$", "base", None, False),                                       # '1", base'
    (rf"\bbase\s+(?:built|made)\b|\b(?:buil[dt]|building|mak(?:e|es|ing)|made|needs?|gets?|has|have|having|with)\s+(?:(?:an?|its|the|own)\s+)*base\b{_CABINET}",
     "base", "anchors", True),                                                                                 # "Coffee bar sink needs base built"
    (r"^\W*no\s+(?:sink\s+)?anchors?\W*(?:(?:on|for|in)\s+(?:the\s+)?(?:room|sinks?)\W*)?$"
     rf"|\b(?:no|without)\s+(?:any\s+)?(?:sink\s+)?anchors?\s+(?:(?:are|is|will\s+be)\s+)?{_NEEDED}\b|\b(?:no\s+need\s+(?:for|of)|without)\s+(?:any\s+)?anchors?\b"
     rf"|{_NOT}\s+(?:(?:be|going\s+to|gonna)\s+)?(?:need|require|use|have|get)\w*\s+(?:any\s+|to\s+be\s+)?anchor"
     rf"|{_NOT}\s+(?:be\s+)?anchored\b|\banchors?\s+(?:(?:are|is|will)\s+)?not\s+(?:be\s+)?{_NEEDED}\b", "base", None, False),       # no anchors, so it stands
    (r"(?<!bring )(?<!extra )(?<!more )(?<!order )(?<!\d )\banchor(?:s|ed|ing)?\b|\bh(?:angs?|anging|ung)\b", "anchors", None, False))]
FARMHOUSE = re.compile(r"\bfarm\s?-?\s?house\b|\bfarm\s+sinks?\b|\bapron[\s-]*front\b", re.I)
# what may stand beside the word
ONLY_FARMHOUSE = re.compile(r"\b(?:yes|it|it['’]?s|is|an?|the|rooms?|sinks?|style|in|on|for|customer['’]?s|white|reveals?)\b|[\W\d_]", re.I)
MAYBE = re.compile(r"\b(?:could|can(?!['’]?t\b|not\b)|may|might|maybe|perhaps|prob\w*|possibl[ey]|should|would|or|either|whether|unsure|sure|think|guess|"
                   r"assum\w*|hop(?:e|ing)|ask|check|verify|confirm|find\s+out|tbd|idk)\b", re.I)                       # no answer: "the sink could sit on a shelf"
ASKS = re.compile(r"\?|\b(?:if|unless|depend\w*)\b"
                  r"|^\W*(?:do|does|did|is|are|will|can|has|have|was)\s+(?:it|they|the|this|that|these|we|you|he|she|sinks?)\b", re.I)
ITS_PLACE = re.compile(r"\b(?:cent(?:er|re)(?:ed|d)?|middle|align\w*|line[sd]?\s+up|measur\w*|mark\w*|draw\w*)\b", re.I)      # "centered on the base"
A_SINK = re.compile(r"\bsinks?\b(?!\s*(?:cabinet|cab|base|box|wall|area|side|run|top|(?:back)?splash|cut\s?-?\s?out|hole|rail|front|center|centre)(?:e?s)?\b)"
                    r"|\blips?\b|\bbowls?\b|\bunder\s?-?\s?mount\w*", re.I)
ALL_SINKS = re.compile(r"\b(?:sinks|all|both|others?)\b", re.I)          # more than one: no word on the one room that is named after it
NO_SINK = re.compile(r"\b(?:(?:counter\s?)?tops?|counters?|granite|stone|slabs?|quartz\w*|marble|(?:back\s?)?splash\w*|cabinets?|cabs?|dish\s?washers?|dw|"
                     r"range|stove|cook\s?tops?|hoods?|ovens?|fridge|refrigerator|legs?|brackets?|waterfalls?|hearth|fire\s?place|mantel|tub|shower|curbs?|seams?|"
                     r"walls?|tiles?|pieces?|panels?|overhangs?|faucets?|outlets?|windows?|trim|house|sink\s?(?:cabinet|cab|base|box)s?)\b", re.I)


def held_statements(text, typed=False):
    """What the templater writes on how a sink is held: [(what, rooms, his line)]. what: "base", it sits on its base, so no anchors; "anchors";
    "farmhouse"; "no farmhouse". Each line is read part by part ("Kitchen: 1 in, on its base"): a part that names no room and no thing speaks of
    what the part before it does. Nothing is said by a question, an "if" or a "could" ("the sink could sit on a shelf"), by what another thing
    stands on ("granite sits on plywood"), or by a quoted line (>). typed: a note on the drawing answers no question, so it has to name the sink."""
    out, heading = [], set()
    if typed and not (A_SINK.search(text) or FARMHOUSE.search(text) or any(map(lip_and_base, text.splitlines()))):
        return out
    for line in (text or "").splitlines():
        if line.lstrip().startswith(">") or not line.strip():
            heading = set()
            continue
        if not rooms_left(line):                                             # "Island sink:", and what is said of it in the next lines
            heading = rooms_named(line)
            continue
        named = [x for x in re.split(r"[,.;:]", line) if rooms_named(x)]
        rooms, before, yet = rooms_named(line) if len(named) == 1 else set(heading), "", False        # one room, wherever it stands in the line
        for sentence in [line] if lip_and_yes(line) else re.findall(r"[^.;!?]+(?:\.(?=\d)[^.;!?]+)*[.;!?]*", line):      # "1 1/8 in. Yes" is one answer
            sentence, about = re.sub(r"\b(?:call|text|e-?mail|ask|tell|let)\s+(?:me|us)\b.*", "", sentence, flags=re.I), None
            if ASKS.search(sentence):
                continue
            if not typed and lip_and_yes(sentence):                                                   # "1 1/8, yes": his answer to both questions
                out.append((lip_and_yes(sentence), frozenset(rooms_named(sentence) or rooms), line.strip()))
                continue
            for part in re.split(r"[,:()–—]|\s-\s|\b(?:but|and|so|because)\b", sentence, flags=re.I):
                rooms = rooms_named(part) | (rooms if before and not rooms_left(before) else set()) if rooms_named(part) else rooms      # "Kitchen and island"
                before, yet = part, yet or bool(rooms_named(part))
                whose = rooms if yet or not ALL_SINKS.search(part) else heading                # "Sinks on anchors. Kitchen sink on its base"
                part = re.sub(r"^\W*(?:yes|yep|yeah|ok|correct|no(?=\s+(?:it|they|the|this|that|sinks?|we|with|on\s+anchors?)\b))\b", " ",
                              rooms_out(part), flags=re.I)
                m, says, denied, need = next(((m, *more) for rx, *more in HELD for m in [rx.search(part)] if m), (None, None, None, False))
                other = NO_SINK.search(part[:m.start()] if m else part) or m and re.search(rf"\bfor\b.*{NO_SINK.pattern}", part[m.start():], re.I)
                about = "sink" if A_SINK.search(part) else "other" if other else about
                farm, what = FARMHOUSE.search(part), None
                if MAYBE.search(part):
                    continue
                if farm and (A_SINK.search(part) or not ONLY_FARMHOUSE.sub("", FARMHOUSE.sub("", part))):
                    what = "no farmhouse" if re.search(_NOT, part[:farm.start()], re.I) else "farmhouse"
                elif m and about != "other" and not ITS_PLACE.search(part) and (about or not need or re.search(r"\b(?:it|they|them)\b", part, re.I)):
                    first = part[:m.start()]                 # "no on base" alone: which of the two?
                    what = says if not re.search(_NOT, first, re.I) else denied if first.strip().lower() != "no" else None
                if what:
                    out.append((what, frozenset(whose), line.strip()))
    return out


def rooms_left(line):
    """What a line says besides the names of rooms and of a sink: '' for "Island sink:"."""
    return re.sub(r"\b(?:rooms?|sinks?|the|both)\b|[\W_]", "", rooms_out(line), flags=re.I) if rooms_named(line) else line


def held_by(said, typed, job, crm=None, island=None, notch=False):
    """How a customer's sink of this drawing is held, as far as it is known: ("base", his words), it sits on its base; ("anchors", his words);
    ("farmhouse", whose words); (None, None). said: the email; typed: the notes on the drawing. Words that name this room count before words for all
    sinks, and of those the last ones; where one line says both, nothing is known. crm: what Moraware's Details form says ("sink", of its room
    "sink_room"), for a farmhouse sink where he wrote nothing against it. notch: a farmhouse sink stands in this drawing already, in the notch of a
    front edge (farm_sinks): those words are about that one."""
    mine = [s for s in [x for t in typed for x in held_statements(t, typed=True)] + held_statements(said) if speaks_of(s[1], job, island)]
    mine = closest(mine, lambda s: s[1], island)
    farm, held = [s for s in mine if "farmhouse" in s[0]], [s for s in mine if "farmhouse" not in s[0]]
    if farm and farm[-1][0] == "farmhouse" and not notch:
        return "farmhouse", f'"{farm[-1][2]}"'
    if held:
        what, _, line = held[-1]
        return (what, f'"{line}"') if all(s[0] == what for s in held if s[2] == line) else (None, None)
    form, room = (" ".join(str((crm or {}).get(k) or "").split()) for k in ("sink", "sink_room"))
    if FARMHOUSE.search(form) and not (crm or {}).get("unsure") and not farm and not notch and speaks_of(rooms_named(room, area=True), job, island):
        return "farmhouse", f'Moraware\'s Details form says "{form}"'
    return None, None


def panel_room(fit, held, over=None):
    """R3f for a customer's undermount sink in a kitchen (the shop, 2026-12-26): from the cut-out to both side panels, and what each side needs: the
    sink's rim (the outline drawn round it; else the lip that is written, or the usual 1", and the reveal, `over` as drawn or the usual 1/8"), and 1"
    more for the anchors unless it sits on its base. {left, right, near, rim, need, base (what it needs on its base), seen (whether the reveal is
    drawn), given (the lip), how, words, ok, middle}; None
    when the rule is not for it. middle: what each side would have with the cut-out in the middle of the cabinet, when that is enough for more."""
    if held[0] == "farmhouse" or fit["how"] == "drop-in":
        return None
    lip, seen, over = fit["lip"] if fit.get("lip") is not None else USUAL_LIP, over is not None, REVEAL if over is None else over
    rim = fit["ring"] if fit["how"] == "outline" else over + lip
    need, both = rim if held[0] == "base" else rim + ANCHORS, (fit["cut_left"], fit["cut_right"])
    near, mid = round16(min(both)), round16(sum(both) / 2)                 # the numbers as they are shown decide
    ok, as_base = near >= round16(need), near >= round16(rim)
    better = not ok and mid > near and (mid >= round16(need) or held[0] is None and not as_base and mid >= round16(rim))
    return dict(left=both[0], right=both[1], near="left" if both[0] <= both[1] else "right", lip=lip, over=over, rim=rim, need=need, base=rim,
                given=fit.get("lip") is not None or fit["how"] == "outline", seen=seen, outline=fit["how"] == "outline", how=held[0], words=held[1], ok=ok,
                as_base=as_base,
                middle=sum(both) / 2 if better else None)


def too_close(fit):
    """Whether this sink is too close to a side panel of its cabinet (R3f, rule_panel_room)."""
    return bool(fit and fit.get("room") and not fit["room"]["ok"] and not (fit["sink"] is not None and fit["spare"] < -1 / 64))


def fit_at(fit):
    """Where a finding on a sink's room between the panels is: too close to one of them, right there, between the panel and the cut-out (the
    distance to the wall behind the same sink has a place of its own); else the sink's own place."""
    return fit["room"]["at"] if too_close(fit) else fit["at"]


def panel_gap(v):
    """A distance from the cut-out to a side panel as it is said: ('7/8"', 'from'); ('1/2"', 'past') where the cut-out runs past it."""
    return (inch(-v), "past") if round16(v) < 0 else (inch(max(v, 0)), "from")


def rim_words(room):
    """What the sink itself takes past its cut-out, and what of it the agent only assumes: '1/8" reveal + 1" lip (both assumed)' (the shop, 2026-12-26:
    "countertop overhangs 1/8 from where the sink lip start. [...] state that he assuemd the reveal is 1/8 and based on that he made all the
    calculations")."""
    if room["outline"]:
        return f"{inch(room['rim'])} to the sink's outline"
    reveal, lip = f"{inch(room['over'])} reveal", f"{inch(room['lip'])} lip"
    if not room["seen"] and not room["given"]:
        return f"{reveal} + {lip} (both assumed)"
    return f"{reveal}{'' if room['seen'] else ' (assumed)'} + {lip}{'' if room['given'] else ' (assumed)'}"


def panel_words(room):
    """What the list and the zoomed photo say of it: 'cut-out **7/8"** from the right panel, 1 9/16" from the left. Needs **2 1/8"**: 1/8" reveal + 1" lip
    (both assumed) + 1" for the anchors; on its base 1 1/8". Centered it has 1 1/4" on each side'."""
    other = "right" if room["near"] == "left" else "left"
    (size, where), (size2, where2) = panel_gap(room[room["near"]]), panel_gap(room[other])
    needs = f"**{inch(room['need'])}** on its base: {rim_words(room)}" if room["how"] == "base" else (
        f"**{inch(room['need'])}**: {rim_words(room)} + {inch(ANCHORS)} for the anchors" + (
            f"; on its base {inch(room['base'])}" if room["how"] is None else ""))
    return f"cut-out **{size}** {where} the {room['near']} panel, {size2} {where2} the {other}. Needs {needs}" + (
        f". Centered it has {inch(room['middle'])} on each side" if room["middle"] is not None else "")


def rule_panel_room(r, findings):
    """R3f, the customer's undermount sink too close to a side panel of its cabinet: a CRITICAL (the shop, 2026-12-26: "it should be a critical
    alarm")."""
    p, f, room = r["piece"], r["fit"], r["fit"]["room"]
    size, where = panel_gap(room[room["near"]])
    sides = [f"{d} ({abs(room[name]):.3f}) {how} the {name} panel" for name in ("left", "right") for d, how in [panel_gap(room[name])]]
    lip = (f"the outline drawn round it, {inch(room['rim'])} past the cut-out" if f["how"] == "outline" else
           f"{inch(room['over'])} of reveal{'' if room['seen'] else ', the usual one,'} and "
           f"{'the lip, ' if room['given'] else 'a lip of the usual '}{inch(room['lip'])}")
    lines = [f"Sink cabinet box: {inch(f['cut_left'] + f['cut'] + f['cut_right'])} between the side panels. Cut-out {inch(f['cut'])} side to side, "
             f"{' and '.join(sides)}, left and right as seen from the front.",
             f"Each side needs {inch(room['base'])} for the sink itself ({lip})" + (
                 f"; it sits on its base ({room['words']}), so no anchors." if room["how"] == "base" else
                 f" and {inch(ANCHORS)} for the anchors: {inch(room['need'])}." + (f" It hangs on anchors: {room['words']}." if room["how"] == "anchors" else
                                                                                   f" A sink that sits on its base needs only the {inch(room['base'])}."))]
    if not room["as_base"]:
        lines.append("As drawn it is too close even for a sink that sits on its base.")
    if room["middle"] is not None:
        lines.append(f"In the middle of the cabinet each side has {inch(room['middle'])} ({room['middle']:.3f}): enough"
                     + ("." if round16(room["middle"]) >= round16(room["need"]) else " when it sits on its base."))
    if f["installers"]:
        lines.append(INSTALLERS_LINE)
    findings.append(Finding("R3", "CRITICAL", p.label, f"sink cut-out {size} {where} the {room['near']} panel of its cabinet: {inch(room['need'])} is needed",
                            lines, at=room["at"], email=mail("Sink", panel_words(room))))


def rule_sink_fit(rows, findings):
    """One R3f finding per sink in a cabinet box, at the worst level that applies (none when it fits with room)."""
    for r in rows:
        fit = r.get("fit")
        if not fit or not fit["level"]:
            continue
        if fit.get("room") and not (fit["sink"] is not None and fit["spare"] < -1 / 64):
            rule_panel_room(r, findings)
            continue
        p, f = r["piece"], fit
        space = f"Sink cabinet box: {inch(f['space'], 32)} between the side panels ({f['space']:.3f})" if f["sink"] is not None else None
        if f["level"] == "CHECK":
            near = "left" if f["cut_left"] <= f["cut_right"] else "right"
            d = min(f["cut_left"], f["cut_right"])
            where = f"runs {inch(-d, 32)} past the {near} panel line" if d < -1 / 64 else f"is {inch(max(d, 0), 32)} from the {near} panel"
            lines = [f"Cut-out {inch(f['cut'], 32)} side to side ({f['cut']:.3f}); as drawn {inch(max(f['cut_left'], 0), 32)} "
                     f"({f['cut_left']:.3f}) to the left panel and {inch(max(f['cut_right'], 0), 32)} ({f['cut_right']:.3f}) to the right "
                     "panel, left and right as seen from the front of the cabinet.",
                     "No outline round the cut-out, " + ("no lip line and " if r.get("line_behind") is None else "")
                     + "no single lip size in the email or DXF text: the sink's outer size "
                     f"is not known. A sink's rim usually reaches about 1\" past the cut-out, so it may not fit between the panels. "
                     f"Ask {TEMPLATER} for the sink's outer size."]
            findings.append(Finding("R3", "CHECK", p.label, f"sink's outer size not known, and the cut-out {where}", lines, at=f["at"],
                                    email=mail("Sink", f"sink size not known, the cut-out {where}")))
            continue
        if f["how"] == "drop-in":
            findings.append(Finding("R3", "CRITICAL", p.label,
                                    f"drop-in sink cut-out does not fit between the cabinet panels: {inch(-f['spare'], 32)} too wide", [
                f"{space}. Drop-in sink cut-out {inch(f['cut'], 32)} side to side ({f['cut']:.3f}): the sink drops through it into "
                f"the cabinet, so the cut-out has to fit between the side panels. It is {inch(-f['spare'], 32)} ({-f['spare']:.3f}) wider.",
                f"The sink, the cabinet or the drawing is wrong. Ask {TEMPLATER}."], at=f["at"],
                email=mail("Sink", f"drop-in cut-out **{inch(-f['spare'], 32)}** wider than the cabinet")))
            continue
        lines = [f"{space}. Sink {inch(f['sink'], 32)} side to side ({f['sink']:.3f}), {fit_source(f)}. "
                 + (f"Spare {inch(f['spare'], 32)} in total ({f['spare']:.3f}): {inch(f['spare'] / 2, 32)} a side when centred."
                    if f["spare"] >= -1 / 64 else f"The sink is {inch(-f['spare'], 32)} ({-f['spare']:.3f}) wider than the space."),
                 f"As drawn: {side_free('left', f['left'])}; {side_free('right', f['right'])}. Left and right as seen from the front "
                 "of the cabinet."]
        tight = min(f["left"], f["right"])
        near_side = "left" if f["left"] <= f["right"] else "right"
        short = f"**{inch(max(tight, 0), 32)}** beside the sink on the {near_side} · under {inch(SINK_ANCHORS)} for the anchors"
        if f["level"] == "CRITICAL":
            title = f"sink does not fit between the cabinet panels: {inch(-f['spare'], 32)} too wide"
            short = f"sink **{inch(-f['spare'], 32)}** wider than between the panels"
            lines.append(f"The sink, the cabinet or the drawing is wrong. Ask {TEMPLATER}.")
        elif past_a_panel(f):
            side, over = ("left", -f["left"]) if f["left"] < f["right"] else ("right", -f["right"])
            way = "left" if f["move"] > 0 else "right"
            title = f"sink runs {inch(over, 32)} past the {side} panel line: the cut-out must move {inch(abs(f['move']), 32)} {way} to centre it"
            short = f"sink **{inch(over, 32)}** past the {side} panel: move the cut-out {inch(abs(f['move']), 32)} {way}"
            lines.append(f"To centre the sink between the panels, the cut-out moves {inch(abs(f['move']), 32)} ({abs(f['move']):.3f}) "
                         f"to the {way}. Ask {TEMPLATER} where the sink goes.")
        elif min(f["left"], f["right"]) < SINK_TIGHT:
            side = "left" if f["left"] <= f["right"] else "right"
            title = f"sink barely fits between the cabinet panels: {inch(max(min(f['left'], f['right']), 0), 32)} free on the {side}"
        else:
            side = "left" if f["left"] <= f["right"] else "right"
            title = (f"under {inch(SINK_ANCHORS)} beside the sink for the anchors: {inch(min(f['left'], f['right']), 32)} free on the {side}")
        if f["level"] == "WARNING" and min(f["left"], f["right"]) >= -1 / 64:
            lines.append(f"Installers: room for the sink anchors {inch(f['left'], 32)} on the left and {inch(f['right'], 32)} on the right "
                         f"(under {inch(SINK_ANCHORS)} on a side is a warning).")
        if f["installers"]:
            lines.append(INSTALLERS_LINE)
        findings.append(Finding("R3", f["level"], p.label, title, lines, at=f["at"], email=mail("Sink", short)))


# ----------------------------------------------------------------------------
# cooktops: a red cut-out, and the box round it (2026-12-04)
# ----------------------------------------------------------------------------
def loop_size(poly, segs, rt):
    """Size of a cut-out along its own sides: the longest chord across it each way, (side to side, front to back), the
    size more nearly along `rt` (across the top, seen from the front) first. A cut-out drawn a hair out of square still
    reads as drawn (29 1/2" x 20 1/2", not the 29 9/16" of the box round it), and a rounded one at its full size."""
    parts = sorted(straight_parts(segs), key=lambda ab: -dist(*ab))
    if parts:
        a = unit(sub(parts[0][1], parts[0][0]))
        b = next((unit(sub(y, x)) for x, y in parts[1:] if abs(dot(unit(sub(y, x)), a)) < math.cos(math.radians(45))), (-a[1], a[0]))
    else:                                    # round or oval: its own long axis
        pts = list(poly.minimum_rotated_rectangle.exterior.coords)[:3]
        a, b = unit(sub(pts[1], pts[0])), unit(sub(pts[2], pts[1]))
    def chord(u):
        v = (-u[1], u[0])
        ts = [dot(q, v) for q in poly.exterior.coords]
        best = 0.0
        for k in range(1, 40):
            t = min(ts) + (max(ts) - min(ts)) * k / 40
            o = (v[0] * t, v[1] * t)
            ln = LineString([(o[0] - 2000 * u[0], o[1] - 2000 * u[1]), (o[0] + 2000 * u[0], o[1] + 2000 * u[1])])
            best = max(best, ln.intersection(poly).length)
        return best
    la, lb = chord(a), chord(b)
    return (la, lb) if abs(dot(a, rt)) >= abs(dot(b, rt)) else (lb, la)


def front_for(piece, poly):
    """The finished edge a cut-out is measured from: the nearest front edge of the top (any polished edge but a return
    when the top has no front)."""
    cands = ([sd for sd in piece.sides if sd.color in POLISHED and sd.role == "front"]
             or [sd for sd in piece.sides if sd.color in POLISHED and sd.role not in ("return", SINK_SIDE)])
    return min(cands, key=lambda sd: sd.line.distance(poly)) if cands else None


def right_for(piece, poly):
    """Across the top, to the right of someone standing at the front edge in front of `poly`, facing the wall."""
    f = front_for(piece, poly)
    return (-f.normal[1], f.normal[0]) if f is not None else (1.0, 0.0)


def size_text(w, d):
    return f"{inch(w)} × {inch(d)}"


def cooktop_boxes(pieces):
    """Every box with a red cut-out (a cooktop) inside it: the cooktop's cabinet."""
    out = []
    for p in pieces:
        if p.kind != "top":
            continue
        for cab in (c for c in p.sink_cabinets if c.get("cooktop")):
            lp = next(lp for lp in p.inner_loops if lp["kind"] == "cooktop" and cab["poly"].buffer(0.5).contains(lp["poly"].representative_point()))
            bx = box_size(p, cab)
            rt = bx["right"] if bx else (1.0, 0.0)
            out.append(dict(piece=p, cabinet=cab, box=bx, cutout=lp, size=loop_size(lp["poly"], lp["segs"], rt)))
    return out


def rule_cooktops(rows, findings):
    for r in rows:
        bx, cab = r["box"], r["cabinet"]
        if bx:
            lo_, hi_ = sorted((bx["width_front"], bx["width_back"]))
            width = inch(lo_) if inch(lo_) == inch(hi_) else f"{inch(lo_)}–{inch(hi_)}"
            box = f"{width} side to side, {inch((bx['depth_a'] + bx['depth_b']) / 2)} front to back"
        else:
            box = "size not measured"
        c = cab["poly"].centroid
        findings.append(Finding("R3", "INFO", r["piece"].label, "cooktop box: the red cut-out inside it is the cooktop", [
            f"Box ({cab['color']}) {box}, with the cooktop cut-out ({size_text(*r['size'])}) inside: the cooktop's cabinet, "
            "not a sink cabinet. No sink checks."], at=(c.x, c.y)))


def outlet_size(p, lp):
    """An outlet cut-out's size, the smaller first, as a box is named: '2 1/2" × 4"'; on a full-height splash as it
    stands, width × height (Task 45: '4 5/16" × 4"')."""
    if p.tall:
        b = lp["poly"].bounds
        return size_text(b[2] - b[0], b[3] - b[1])
    return size_text(*sorted(loop_size(lp["poly"], lp["segs"], (1.0, 0.0))))


def outlet_places(p):
    """R9 (Task 45): each outlet of a full-height splash, from its left end: [dict(size, centre (from the left end to its
    centre), above (from the counter to its bottom), at)], left to right."""
    minx, miny = p.bbox[0], p.bbox[1]
    out = []
    for lp in sorted(p.outlets, key=lambda lp: lp["poly"].bounds[0]):
        b = lp["poly"].bounds
        x = (b[0] + b[2]) / 2
        low = [q[1] for q in geom_points(lp["poly"].exterior.intersection(LineString([(x, b[1] - 1), (x, b[3] + 1)])))]
        y = min(low) if low else b[1]                # from the middle of its lower edge ...
        splash = (p.whole or p).poly                 # ... down to the splash's bottom line straight under it: not a level one, and not a seam's
        ground = [q[1] for q in geom_points(splash.exterior.intersection(LineString([(x, splash.bounds[1] - 1), (x, y - 0.01)])))]
        base = max(ground) if ground else miny
        out.append(dict(size=outlet_size(p, lp), centre=x - minx, above=y - base, top=b[3] - base, drop=((x, y), (x, base)),
                        left=b[0] - minx, at=(x, (b[1] + b[3]) / 2), lp=lp))
    return out


OUTLETS_APART = 1 / 16     # in, R9: outlets of one splash may stand this much higher or lower than each other, as written; more is a WARNING
OUTLET_END = 2.0           # in, R9: less stone than this between an outlet and the end of the splash may crack: CRITICAL


def rule_outlet_heights(talls, findings):
    """R9 (the shop, 2026-12-26: "Whenever there is a tall splash with more than 1 outlet I want agent to make sure that all outlets will be visually at the
    same height from counter", "If it is 1/16 ok but higher must be yellow warning. Neve critical"): from the middle of each cut-out's lower edge
    straight down to the splash's own bottom line, which need not be level. The pieces that seams make of one splash are one splash."""
    splashes = {}
    for t in talls:
        splashes.setdefault(id(t["piece"].whole or t["piece"]), []).append(t)
    for ts in splashes.values():
        every = sorted(((o, t["piece"]) for t in ts for o in t["outlets"]), key=lambda x: x[0]["at"][0])
        up = [round16(o["above"]) for o, _ in every]
        apart = len(up) > 1 and max(up) - min(up) > OUTLETS_APART + 1e-6
        for t in ts:
            t["apart"] = apart
        if apart:
            usual = sorted(up)[len(up) // 2]
            odd, p = max(every, key=lambda x: abs(round16(x[0]["above"]) - usual))           # its pin: at the one furthest from the others
            findings.append(Finding("R9", "WARNING", p.label, f"outlets not at the same height: {inch(min(up))} to {inch(max(up))} above the counter", [
                "From the middle of each cut-out's lower edge straight down to the bottom of the splash, left to right: "
                + ", ".join(f"{o['above']:.3f}" for o, _ in every) + "."], at=odd["at"],
                email=mail("Outlets", f"not at the same height: **{inch(min(up))}** to **{inch(max(up))}** above the counter. Measured right?", asks="outlets")))


def outlet_ends(p):
    """R9: the stone between each outlet of a splash and the edges beside it, along the splash: [dict(lp, room, way (-1 left or down, 1 right or up), end,
    seam, out, arrow)], the nearest edge on each side, whatever its color: an end of the splash (end), or a side of an opening or a step in it. A low
    splash that is drawn upright has its ends at the top and at the bottom. arrow: from the outlet to that edge; out: that way."""
    if not p.tall and p.kind != "splash":
        return []
    lo, hi, out = p.poly.bounds[:2], p.poly.bounds[2:], []
    flat = bool(p.tall) or hi[0] - lo[0] >= hi[1] - lo[1]
    i, j = (0, 1) if flat else (1, 0)                        # along the splash, across it

    def place(s, t):
        return (s, t) if flat else (t, s)
    for lp in p.outlets:
        b = (lp["poly"].bounds[:2], lp["poly"].bounds[2:])
        for way, near, far in ((-1, b[0][i], lo[i] - 1), (1, b[1][i], hi[i] + 1)):
            hit = p.poly.exterior.intersection(box(*place(min(near, far), b[0][j]), *place(max(near, far), b[1][j])))
            if hit.is_empty:
                continue
            at = hit.bounds[i + 2] if way < 0 else hit.bounds[i]
            q = min((q for g in getattr(hit, "geoms", [hit]) for q in g.coords), key=lambda q: abs(q[i] - at))
            sd, t = min(p.sides, key=lambda s: s.line.distance(Point(q))), (b[0][j] + b[1][j]) / 2
            if sd.line.distance(Point(place(at, t))) > 0.1:         # that edge does not run beside the outlet's middle
                t = q[j]
            out.append(dict(lp=lp, room=(at - near) * way, way=way, end=abs(at - (lo if way < 0 else hi)[i]) <= 0.6 and not p.part, seam=sd.color == SEAM,
                            out=place(float(way), 0.0), arrow=(place(near, t), place(at, t))))
    return out


def rule_outlet_ends(pieces, findings):
    """R9 (the shop, 2026-12-26: "if the edge of the outlet is too close to the end of the backsplash there should a red critical alarm. The limit is 2".
    [...] The problem is that stone may crack in that area"). Every splash with outlets, tall or not. Returns those that are too close."""
    out = []
    for p in pieces:
        for r in outlet_ends(p):
            if round16(r["room"]) >= OUTLET_END - 1e-6:
                continue
            side = {(-1, 0): "left", (1, 0): "right", (0, -1): "bottom", (0, 1): "top"}[r["out"]]
            what = "the seam" if r["seam"] else f"the {side} end" if r["end"] else f"the edge on its {side}"
            out.append(dict(r, piece=p, at=r["arrow"][1], what=what))
            findings.append(Finding("R9", "CRITICAL", p.label, f"an outlet {inch(r['room'])} from {what} of the splash: the stone may crack there", [
                f"Between the cut-out and {what} there is {r['room']:.3f} of stone, at least {inch(OUTLET_END)} is needed."], at=r["arrow"][1],
                email=mail("Outlets", f"one is **{inch(r['room'])}** from {what}. It needs {inch(OUTLET_END)}, or the stone may crack there", asks="outlet end")))
    return out


def outlets_text(p):
    """'3 × 2 1/2" × 4"', one entry per size."""
    sizes = [outlet_size(p, lp) for lp in p.outlets]
    return ", ".join(f"{sizes.count(s)} × {s}" for s in dict.fromkeys(sizes))


def rule_outlets(pieces, findings):
    """R3 (the shop, 2026-12-11: "Agent must not confuse red cut outs because sometime it is just outlests. If it is really
    small like here this is outlet cut out in the backsplash"): a red cut-out no bigger than OUTLET_MAX either way is an
    outlet or switch box, listed: no sink, no setbacks. A piece with outlets and nothing of a top's is a splash."""
    for p in pieces:
        if not p.outlets:
            continue
        n = len(p.outlets)
        sizes = [outlet_size(p, lp) for lp in p.outlets]
        what = sizes[0] if len(set(sizes)) == 1 else outlets_text(p)
        c = p.outlets[0]["poly"].centroid
        findings.append(Finding("R3", "INFO", p.label, f"{n} outlet cut-out{'s' if n != 1 else ''}, {what}", [
            f"Red (unpolished) cut-out{'s' if n != 1 else ''} no bigger than {inch(OUTLET_MAX)} either way: "
            f"{'outlet or switch boxes' if n != 1 else 'an outlet or switch box'} (1 to 3 gangs), not a sink. No setbacks, no sink checks."]
            + (["A piece with outlets is a splash: no overhang, sink or corner checks, as for a 4\" splash."] if p.kind == "splash" else [])
            + ([f"Outlet {k} ({o['size']}): its centre {inch(o['centre'])} ({o['centre']:.3f}) from {'its left side' if p.part else 'the left end'}, its bottom "
                f"{inch(o['above'])} ({o['above']:.3f}) above the counter." for k, o in enumerate(outlet_places(p), 1)] if p.tall else []),
            at=(c.x, c.y)))


# ----------------------------------------------------------------------------
# R3s - setbacks: how far every cut-out sits from the finished edge in front of it and from the wall behind it
# (the shop, 2026-12-04). Information; only the back of a sink has a standard (R3w, below).
# ----------------------------------------------------------------------------
def straight_parts(segs):
    """The straight stretches of a loop (lines, and very flat arcs), without its corner radii: [(a, b)]."""
    return [(s.p0, s.p1) for s in segs if s.kind == "LINE" or (s.kind == "ARC" and s.r > CORNER_MAX_RADIUS)]


WALL_BLACK = 1.5           # in, the black wall line of a red edge is no further behind it than this (as far_wall looks for it, R4)


def to_the_wall(v, got, walls):
    """The distances to a wall measured to its black line where one is drawn behind the red edge (the shop, 2026-12-26: from "the finished wall,
    which is [the templater's] black line", "But if there is no black line then obviously agent will need to measure from red line"): v, a side
    of setback_side against a red edge, with the rays `got` it was made of; walls: {id(side): its black lines}. A line that stands behind less
    than half of the rays does not count."""
    line = walls.get(id(v["edge"])) if v["edge"].color == "red" else None
    if line is None:
        return v
    far = []
    for g in got:
        d = unit(sub(g[3], g[2]))
        hits = geom_points(LineString([g[3], (g[3][0] + d[0] * WALL_BLACK, g[3][1] + d[1] * WALL_BLACK)]).intersection(line))
        if hits:
            c = min(hits, key=lambda h: dist(h, g[3]))
            far.append((g[0], dist(c, g[2]), g[2], c))
    if len(far) < 0.5 * len(got):
        return v
    ds, at = [g[1] for g in far], far[int(0.3 * (len(far) - 1))]
    return dict(min=min(ds), max=max(ds), left=ds[0], right=ds[-1], edge=v["edge"], arrow=(at[2], at[3]), black=True)


def setback_side(piece, poly, parts, n_in, rt, toward, side_lines, aim, blocks=(), walls=None):
    """Distances from one side of a cut-out to the top's outline, square to the front edge: toward=-1 to the front,
    +1 to the back. Measured from the straight parts of the cut-out that face that way (the outermost of them), every
    1/20 of their length; a cut-out with no straight side (round, oval) from its outermost point. Only the distances
    to an edge aim(side) accepts count (the front edge, the wall), unless none of them reaches one.
    blocks: black lines (a sink box's: the cabinet lines). When one lies between the box and a finished edge, the
    distance given is the overhang, from the black line nearest the edge to the edge (overhang=True: the shop,
    2026-12-11, "It should start from the nearest black line to the overhang")."""
    look = (n_in[0] * toward, n_in[1] * toward)
    facing = []
    for a, b in parts:
        if dist(a, b) < 0.25:
            continue
        m, d = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), unit(sub(b, a))
        out = (-d[1], d[0])
        if poly.contains(Point(m[0] + 0.05 * out[0], m[1] + 0.05 * out[1])):
            out = (-out[0], -out[1])
        if dot(out, look) >= math.cos(math.radians(45)):
            facing.append((a, b))
    if facing:
        reach = [max(dot(q, look) for q in ab) for ab in facing]
        facing = [ab for ab, r in zip(facing, reach) if max(reach) - r <= 0.5]
        pts = [(a[0] + (b[0] - a[0]) * k / 20, a[1] + (b[1] - a[1]) * k / 20) for a, b in facing for k in range(21)]
    else:
        pts = [max(poly.exterior.coords, key=lambda q: dot(q, look))]
    ext = piece.poly.exterior
    got = []
    for q in pts:
        ray = LineString([q, (q[0] + look[0] * 600, q[1] + look[1] * 600)])
        if not ray.intersects(ext):
            continue
        hits = [h for h in geom_points(ray.intersection(ext)) if dist(h, q) > 1e-6]
        if hits:
            h = min(hits, key=lambda h: dist(h, q))
            got.append((dot(q, rt), dist(h, q), q, h))
    if not got:
        return None
    got.sort(key=lambda g: g[0])
    hit = [min(range(len(side_lines)), key=lambda k: side_lines[k][1].distance(Point(g[3]))) for g in got]
    kept = [(g, k) for g, k in zip(got, hit) if aim(side_lines[k][0])]
    if kept:                                     # e.g. a corner sink longer than the angled front: its ends look past it
        got, hit = [g for g, _ in kept], [k for _, k in kept]
    ds = [g[1] for g in got]
    edge = side_lines[max(sorted(set(hit)), key=hit.count)][0]          # the edge most of the rays hit
    at = got[int(0.3 * (len(got) - 1))]          # the picture's arrow, a third of the way along (a seam often runs mid-way)
    if blocks and edge.color in POLISHED:
        over = []
        for g in got:
            seg = LineString([g[2], g[3]])
            cs = [c for b in blocks if seg.intersects(b) for c in geom_points(seg.intersection(b))
                  if dist(c, g[2]) > 0.05 and dist(c, g[3]) > 0.05]
            if cs:
                c = min(cs, key=lambda c: dist(c, g[3]))                # the black line nearest the edge
                over.append((g[0], dist(c, g[3]), c, g[3]))
        if over and len(over) >= 0.5 * len(got):
            ds = [o[1] for o in over]
            at = over[int(0.3 * (len(over) - 1))]
            return dict(min=min(ds), max=max(ds), left=ds[0], right=ds[-1], edge=edge, arrow=(at[2], at[3]), overhang=True)
    return to_the_wall(dict(min=min(ds), max=max(ds), left=ds[0], right=ds[-1], edge=edge, arrow=(at[2], at[3])), got, walls or {})


def setback_text(v):
    """'2 15/16" (2.905–2.958)'; both ends when they are more than 1/16" apart: '2" (right end, 2.018) to 2 3/16" (left
    end, 2.168)', with the closest point when it is 1/16" closer than both; the range when only the middle differs (a
    bowed side): '4" to 4 1/8" (4.000–4.145)'."""
    if abs(v["left"] - v["right"]) > SETBACK_ENDS:
        (n1, a), (n2, b) = sorted((("left", v["left"]), ("right", v["right"])), key=lambda t: t[1])
        return (f"{inch(a)} ({n1} end, {a:.3f}) to {inch(b)} ({n2} end, {b:.3f})"
                + (f", {inch(v['min'])} ({v['min']:.3f}) at the closest" if v["min"] < a - SETBACK_ENDS else ""))
    if v["max"] - v["min"] > SETBACK_ENDS:
        return f"{inch(v['min'])} to {inch(v['max'])} ({v['min']:.3f}–{v['max']:.3f})"
    dec = f"{v['min']:.3f}" if f"{v['min']:.3f}" == f"{v['max']:.3f}" else f"{v['min']:.3f}–{v['max']:.3f}"
    return f"{inch((v['min'] + v['max']) / 2)} ({dec})"


def setback_short(v):
    if abs(v["left"] - v["right"]) > SETBACK_ENDS:
        (n1, a), (n2, b) = sorted((("left", v["left"]), ("right", v["right"])), key=lambda t: t[1])
        return f"{inch(a)} ({n1}) to {inch(b)} ({n2})"
    if v["max"] - v["min"] > SETBACK_ENDS:
        return f"{inch(v['min'])}–{inch(v['max'])}"
    return inch((v["min"] + v["max"]) / 2)


def wall_lines_of(gaps):
    """{id(red edge): its black wall line}, as the installation gap found it (R4)."""
    out = {}
    for g in gaps:
        segs = g.get("far") or (g["piece"].wall_lines if g.get("gap") else ())
        if segs:
            out[id(g["side"])] = unary_union([LineString(s.points(0.05)) for s in segs])
    return out


def measure_setbacks(data, pieces, survey, gaps=()):
    """R3s: one row per cut-out on a top (sink or cooktop, drawn on site or from the library), and per empty sink box
    (EMG sink, the shop adds the cut-out): front = to the finished edge in front of it, back = to the wall behind it
    (on an island, to the other edge). Square to the front edge, from the straight part of the cut-out's sides."""
    rows, walls = [], wall_lines_of(gaps)
    for p in pieces:
        if p.kind != "top":
            continue
        items = [(lp["kind"], CUTOUT_LABEL[lp["kind"]], lp["poly"], lp["segs"], lp) for lp in p.inner_loops if lp["kind"] != "outlet"]
        items += [("library", f"library sink '{layer.replace('_', ' ')}'", chain_polygon(ch), ch, None) for layer, ch in library_loops(data, p)]
        for r in survey:
            if r["piece"] is p and r["sink"] is None and r["cabinet"] is not None:
                cs = list(r["cabinet"]["poly"].exterior.coords)
                items.append(("sink box", "sink box (no cut-out drawn)", r["cabinet"]["poly"],
                              [Seg("LINE", "", "", "", a, b) for a, b in zip(cs, cs[1:])], r))
        side_lines = [(sd, sd.line) for sd in p.sides]
        island = is_island(p)
        black = [LineString(s.points(0.25)) for s in p.cabinet_lines]
        for kind, name, poly, segs, r in items:
            parts = straight_parts(segs)
            front = front_for(p, poly)
            if front is None:
                continue
            n_in = (-front.normal[0], -front.normal[1])
            rt = (n_in[1], -n_in[0])               # to the right of someone at the front edge, facing the wall

            def along_front(sd, front=front):    # the front edge, or a finished edge parallel to it (a stepped front)
                return sd is front or (sd.color in POLISHED and abs(dot(sd.direction, front.direction)) > math.cos(math.radians(10)))
            blocks = black if kind == "sink box" else ()          # an EMG sink box: the overhang where a cabinet line is between
            f = setback_side(p, poly, parts, n_in, rt, -1, side_lines, along_front, blocks)
            b = setback_side(p, poly, parts, n_in, rt, +1, side_lines,
                             (lambda sd: sd.color == "red") if not island else along_front, blocks, walls)
            if f is None or b is None:
                continue
            if r is not None and r.get("box") and kind == "sink box":
                bx = r["box"]
                size = f"{inch((bx['width_front'] + bx['width_back']) / 2)} × {inch((bx['depth_a'] + bx['depth_b']) / 2)}"
            else:
                size = size_text(*loop_size(poly, segs, rt))
            c = poly.centroid
            rows.append(dict(piece=p, kind=kind, name=name, size=size, front=f, back=b, island=island, at=(c.x, c.y)))
            if kind == "drop-in":                # the email's sink row says them (the shop, 2026-12-11)
                for s in survey:
                    if s["piece"] is p and s.get("sink") and s["sink"].get("loop") is r:
                        s["setback"] = rows[-1]
    return rows


def setback_where(v, island, which):
    """What the distance runs to: 'the finished edge' / 'the wall' as expected, else the edge by name."""
    sd = v["edge"]
    if island:
        return f"the {sheet_side(sd)} edge"
    if which == "front" and sd.color in POLISHED:
        return "the finished edge"
    if which == "back" and sd.color == "red":
        return "the wall"
    return f"the {sd.name} ({sd.color})"


def over_word(v):
    """' (from the cabinet line)' after the overhang given for a sink box's side (setback_side, overhang=True), else ''."""
    return " (from the cabinet line)" if v.get("overhang") else ""


def setback_line(r):
    f, b = r["front"], r["back"]
    head = f"{r['name'][0].upper() + r['name'][1:]} {r['size']}"

    def one(v, island, which, word):
        if v.get("overhang"):                    # a cabinet line between the box and the edge: the overhang (2026-12-11)
            return f"overhang {setback_text(v)} from the cabinet line to {setback_where(v, island, which)}"
        return f"{word}{setback_text(v)} to {setback_where(v, island, which)}"
    if r["island"]:
        return f"{head}: {one(f, True, 'front', '')}, {one(b, True, 'back', '')}."
    return f"{head}: {one(f, False, 'front', 'front ')}; {one(b, False, 'back', 'back ')}" + (wall_verdict(r["wall"]) if r.get("wall") else "") + "."


def setback_post(r):
    """One line for the chat: '119 3/8" top, cooktop cut-out: front 2 15/16", back 2" (right) to 2 3/16" (left)'; a sink
    box's side with a cabinet line in front of it: 'overhang 12 1/4" (from the cabinet line)'."""
    f, b = r["front"], r["back"]

    def one(v, which):
        if v.get("overhang"):
            return f"overhang {setback_short(v)}{over_word(v)}"
        if r["island"]:
            return f"{setback_short(v)} to the {sheet_side(v['edge'])} edge"
        return f"{which} {setback_short(v)}"
    return f"{r['piece'].label}, {r['name']}: {one(f, 'front')}, {one(b, 'back')}"


def rule_setbacks(rows, findings):
    for p in {id(r["piece"]): r["piece"] for r in rows}.values():
        mine = [r for r in rows if r["piece"] is p]
        findings.append(Finding("R3", "INFO", p.label, "cut-out setbacks (R3s): from the front edge and from the wall"
                                if not mine[0]["island"] else "cut-out setbacks (R3s): from the edges",
                                [setback_line(r) for r in mine]
                                + ["Measured square to the front edge, from the straight part of the cut-out's sides; left and right as "
                                   "seen from the front. For information: only the back of a sink has a standard (R3w)."], at=mine[0]["at"]))


# ----------------------------------------------------------------------------
# R3w - the back of an undermount sink against the wall (the shop, 2026-12-14: "The minimum distance between undermount
# start of sink cutout from the back to the finished wall ... is 5 3/4". The reason is that in case tall backsllash out of
# stone goes on the wall or 4" splash then it is gonna be 4 1/2" distance between the bakcspalsh and start of cut out
# and that`s enough for the faucet. ... If it is know there is not backsplash or there will be tile then if it is less
# than 5 3/4 then it is fine as thickness of the tile is normally 3/8 not 1 1/4 like stone."; to the planning chat's
# questions: the 4 1/2" holds with tile; "Keep 5" for the vanity"; "If agent does not know assume there will stone splash
# but agent can mention that that he assume there will splash with thickness of 1 1/4""; and "it cant be nothing on the
# wall. It is always either tall splash, 4" splash maybe 6 or tile.")
# ----------------------------------------------------------------------------
SINK_WALL = {"stone": 5.5, "tile": 4.75}          # in, a kitchen: from the wall to the back of an undermount sink's cut-out, by what goes on the
#                             wall (the shop, 2026-12-26: "Adjust"; from 2026-12-14 to then 5 3/4" and 4 7/8"); not known: a stone splash
ON_WALL = {"stone": 1.25, "tile": 0.375}          # in, a stone splash (4", 6" or tall) and tile, as thick as they are
SINK_WALL_VANITY = 5.0     # in, a vanity: from the wall to the back of the cut-out, whatever is on the wall
VANITY_DEEP = 23.0         # in: a top of no job type this shallow is judged as a vanity (as the CNC check, cnc/limits.py)
TILE_WORDS = re.compile(r"\btil(?:e|es|ed)\b", re.I)
NO_SPLASH = re.compile(r"\bno\s+(?:stone\s+)?(?:back[\s-]?)?splash(?:es)?\b", re.I)
STONE_WORDS = re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s*(?:\"|''|in\b\.?|inch(?:es)?\b)?\s*-?\s*(?:back[\s-]?)?splash(?:es)?\b"
                         r"|\bfull[\s-]*height\b|\btall\s+(?:back)?splash(?:es)?\b", re.I)
# Moraware's Details form (Task 38, 2026-12-15): its Backsplash field, when the service found the email's job there
# (--crm). Free text: "None", "No" or "No splash" is tile (there is always something on the wall: no stone splash is
# tile); a height ("4\""), "full height", "FH", "tall" or a stone word is stone; a tile word is tile. Anything
# else is not known, and a stone splash is assumed as without it. The drawing and the templater's words come first.
CRM_NONE = re.compile(r"^\s*(?:none|no|no\s+(?:back[\s-]?)?splash(?:es)?)\s*\.?\s*$", re.I)
CRM_STONE = re.compile(r"\d+(?:\.\d+)?\s*(?:\"|''|in\b|inch)|\bfull[\s-]*height\b|\bfh\b|\btall\b|\bstone\b|\bquartz\b"
                       r"|\bgranite\b|\bmarble\b|\bquartzite\b|\bsame\s+material\b", re.I)


def crm_backsplash(text):
    """What goes on the wall by Moraware's Backsplash field: "stone", "tile" or None (not known)."""
    t = " ".join(str(text or "").split())
    if not t:
        return None
    if CRM_NONE.search(t):
        return "tile"
    if CRM_STONE.search(t):
        return "stone"
    if TILE_WORDS.search(t):
        return "tile"
    return None


def sink_wall_limit(room, behind):
    """The least distance from the wall to the back of the cut-out: a vanity 5"; a kitchen by what goes on the wall, as with a stone splash
    when that is not known."""
    return SINK_WALL_VANITY if room == "vanity" else SINK_WALL["tile" if behind == "tile" else "stone"]


def wall_behind(data, pieces, subject, email_text, crm=None):
    """What goes on the wall behind the sinks of this drawing, and how that is known: ("stone", how), ("tile", how) or
    (None, how). Stone: splash pieces or a full-height splash in the drawing, the tall splash to come behind a run, or
    the email or a note on the drawing naming a splash with its height ("4\" splash"), a tall or a full-height one.
    Tile: the email or a note says tile, or "no splash" (there is always something on the wall: no stone splash is tile).
    Then Moraware's Details form, when the service found the job there (crm: {"backsplash": its text}, Task 38)."""
    if any(p.kind == "splash" and not p.hangs for p in pieces):
        return "stone", "the drawing has splash pieces"
    if any(o.get("tall") for o in data.get("loose", [])):
        return "stone", "the drawing shows the tall splash to come"
    texts = [("the email's subject", subject or ""), ("the email", email_text or "")] + [("a note on the drawing", n) for n in drawing_notes(data)]
    for words in newest_first(email_text)[:-1]:                              # what he wrote later: "No 4 inch splash, they want tile"
        stone = [m for m in STONE_WORDS.finditer(words) if not re.search(r"\b(?:no|not|without|instead\s+of)\b[^.,;\n]{0,15}$", words[:m.start()], re.I)]
        for kind, m in (("stone", next(iter(stone), None)), ("tile", TILE_WORDS.search(words) or NO_SPLASH.search(words) or STONE_WORDS.search(words))):
            if m:
                return kind, f'the email says "{" ".join(m.group(0).split())}"'
    for where, text in texts:
        m = STONE_WORDS.search(text)
        if m:
            return "stone", f'{where} says "{" ".join(m.group(0).split())}"'
    for where, text in texts:
        m = TILE_WORDS.search(text) or NO_SPLASH.search(text)
        if m:
            return "tile", f'{where} says "{" ".join(m.group(0).split())}"'
    if (crm or {}).get("unsure"):                     # Task 67: a job that is not sure gives nothing, and the line says so
        return None, "nothing in the drawing or the email says what goes on the wall, and the Moraware job is not sure, so its form is not used"
    said = " ".join(str((crm or {}).get("backsplash") or "").split())
    kind = crm_backsplash(said)
    if kind:
        return kind, f'Moraware\'s Details form says "{said}"'
    return None, "nothing in the drawing, the email or Moraware says what goes on the wall" if crm else \
        "nothing in the drawing or the email says what goes on the wall"


def sink_room(job, piece):
    """('kitchen' or 'vanity', how it was told): the job type, or for any other job the top's depth."""
    if job.get("type") in ("kitchen", "vanity"):
        return job["type"], f"a {job['type']} job"
    deep = rect_size(piece.poly)[1]
    room = "vanity" if deep <= VANITY_DEEP + 1e-9 else "kitchen"
    return room, (f"a {job['type']} job" if job.get("type") else "no job type") + f", a top {inch(deep)} deep: judged as a {room}"


def behind_words(behind, how):
    if behind == "stone":
        return f"a stone splash on the wall ({how})"
    if behind == "tile":
        return f"tile on the wall ({how})"
    return "a stone splash assumed: nothing says what goes on the wall"


def judge_sink_walls(setbacks, job, behind, findings):
    """R3w: every undermount sink cut-out (drawn on site, or one of the shop's library sinks) on a top against a wall,
    from the wall (the red edge behind it, the finished wall as drawn) to the back of its cut-out, against its limit.
    A drop-in sink, a cooktop, an empty sink box (the shop adds the cut-out: the CNC check judges it) and an island's
    sink are not judged. One WARNING per sink under its limit; a sink that is fine says so in its R3s line (the row is
    kept on the setback row as `wall`). Returns the rows."""
    what, how = behind
    rows = []
    for r in setbacks:
        b = r["back"]
        if r["kind"] not in ("sink", "library") or r["island"] or b["edge"].color != "red":
            continue
        room, room_how = sink_room(job, r["piece"])
        limit = sink_wall_limit(room, what)
        d = b["min"]
        rows.append(dict(r=r, piece=r["piece"].label, cutout=r["name"], kind=r["kind"], back=d, room=room, room_how=room_how,
                         behind=what, how=how, limit=limit, ok=round16(d) >= limit, at=r["at"]))         # as shown: never "5 1/2": under 5 1/2""
        r["wall"] = rows[-1]
    for w in rows:
        if w["ok"]:
            continue
        r, d, lim = w["r"], w["back"], w["limit"]
        line = "the black line behind the red edge" if r["back"].get("black") else "the red edge: no black line right behind it"
        lines = [f"From the wall ({line}) to the back of the cut-out: {setback_text(r['back'])}, {inch(d)} ({d:.3f}) at the closest point."]
        if w["room"] == "vanity":
            lines.append(f"A vanity ({w['room_how']}): at least {inch(SINK_WALL_VANITY)} from the wall, whatever is on it.")
            short = ""
        elif w["behind"] == "tile":
            lines.append(f"Tile on the wall ({how}): at least {inch(lim)}, so that the faucet fits.")
            short = " (tile)"
        elif w["behind"] == "stone":
            lines.append(f"A stone splash on the wall ({how}), {inch(ON_WALL['stone'])} thick: at least {inch(lim)}, so that the faucet fits.")
            short = " (stone splash)"
        else:
            lines.append(f"{how[:1].upper() + how[1:]}: a stone splash {inch(ON_WALL['stone'])} thick "
                         f"is assumed, so {inch(lim)}. With tile {inch(sink_wall_limit('kitchen', 'tile'))} would do.")
            short = " (splash assumed)"
        lines.append(f"{inch(lim - d)} more is needed.")
        room_word = (w["room"] if w["room"] == "vanity" else
                     "kitchen, " + {"stone": "a stone splash", "tile": "tile"}.get(w["behind"], "a stone splash assumed"))
        findings.append(Finding("R3", "WARNING", r["piece"].label,
                                f"{inch(d)} from the wall to the back of the {r['name']}: under {inch(lim)} ({room_word}) (R3w)", lines,
                                at=r["at"], email=mail("Sink", f"**{inch(d)}** from the wall: under **{inch(lim)}**{short}")))
    return rows


def wall_verdict(w):
    """R3w in a sink's R3s line: ' (R3w: at least 5 1/2", kitchen, stone splash assumed)', or ' (R3w: under 5 1/2",
    kitchen, stone splash)' when the WARNING says so."""
    what = ("vanity" if w["room"] == "vanity" else
            "kitchen, " + {"stone": "stone splash", "tile": "tile"}.get(w["behind"], "stone splash assumed"))
    return f" (R3w: {'at least' if w['ok'] else 'under'} {inch(w['limit'])}, {what})"


def sink_wall_json(w):
    return dict(piece=w["piece"], cutout=w["cutout"], kind=w["kind"], back=round(w["back"], 3), room=w["room"], room_how=w["room_how"],
                behind=w["behind"], how=w["how"], limit=w["limit"], ok=bool(w["ok"]), at=[round(w["at"][0], 3), round(w["at"][1], 3)])


def setback_json(r):
    def side(v, which):
        return dict(edge=v["edge"].name, color=v["edge"].color, min=round(v["min"], 3), max=round(v["max"], 3),
                    left=round(v["left"], 3), right=round(v["right"], 3), text=setback_text(v),
                    to=setback_where(v, r["island"], which).removeprefix("the "), overhang=bool(v.get("overhang")))
    return dict(piece=r["piece"].label, cutout=r["name"], kind=r["kind"], size=r["size"], island=r["island"],
                front=side(r["front"], "front"), back=side(r["back"], "back"), short=setback_post(r))


# ----------------------------------------------------------------------------
# R0 - seams across a top, and loose stubs left out of the outline (2026-12-04)
# ----------------------------------------------------------------------------
def seam_ends_on(sm, edge):
    """The two points where a seam meets the edge of the stone: where its line crosses it at an end drawn on it or just
    past it; at an end that stops short, where the line carried on reaches it."""
    s, out = sm["seg"], []
    for e in sm["ends"]:
        p = e["p"]
        u = unit(sub(p, s.p1 if dist(p, s.p0) <= dist(p, s.p1) else s.p0))
        short = e["short"] > JOIN_TOL
        ahead = 2 * SEAM_SHORT_MAX if short else SEAM_PAST + 0.05
        back = 0.0 if short else min(SEAM_PAST + 0.05, 0.45 * s.length)
        way = LineString([(p[0] - u[0] * back, p[1] - u[1] * back), (p[0] + u[0] * ahead, p[1] + u[1] * ahead)])
        hits = geom_points(way.intersection(edge)) if way.intersects(edge) else []
        q = min(hits, key=lambda h: dist(h, p), default=None)
        out.append(q if q is not None else nearest_points(edge, Point(p))[0].coords[0])
    return out


def cut_at(segs, points):
    """Outline lines cut in two where one of these points lies on them (not at their ends). The colour stays."""
    out = []
    for s in segs:
        line = LineString(s.points(0.02)) if s.kind != "CIRCLE" else None
        on = sorted((line.project(Point(q)), q) for q in points if line.distance(Point(q)) <= 0.01
                    and min(dist(q, s.p0), dist(q, s.p1)) > JOIN_TOL) if line is not None else []
        if not on:
            out.append(s)
            continue
        stops = [s.p0] + [q for _, q in on] + [s.p1]
        for a, b in zip(stops, stops[1:]):
            if s.kind == "LINE":
                out.append(replace(s, p0=a, p1=b))
                continue
            at = [math.degrees(math.atan2(q[1] - s.center[1], q[0] - s.center[0])) for q in ((b, a) if s.flipped else (a, b))]
            out.append(replace(s, p0=a, p1=b, a0=at[0], a1=at[1]))
    return out


def pieces_at_seams(p, seams):
    """Task 71 (the shop, 2026-12-21: "Seam makes 2 pieces out of 1"): the pieces the templater's seams cut one of his
    pieces into, each a Piece of its own with the edges of the whole that lie on it, in their colours, and an edge of
    the colour SEAM along each seam: no edge of the job, so nothing is judged on it. A cut-out or a window that a seam
    runs into is part of the outline of the pieces beside it; the others stay cut-outs of the piece they lie in. A wall
    line or a cabinet line of the whole counts for every piece it runs along. [] when the seams cut nothing off."""
    mine = [sm for sm in seams if sm["piece"] is p]
    if not mine:
        return []
    met = [lp for lp in p.inner_loops if any(LineString([sm["seg"].p0, sm["seg"].p1]).distance(lp["poly"]) <= SEAM_PAST for sm in mine)]
    stone = p.poly.difference(unary_union([lp["poly"] for lp in met])) if met else p.poly
    lines = list(p.segs) + [s for lp in met for s in lp["segs"]]
    inside = {s.handle for lp in met for s in lp["segs"]}
    corners = [q for s in lines for q in (s.p0, s.p1)]

    def snap(q):                                 # a cut that ends at a corner ends exactly there
        c = min(corners, key=lambda c: dist(c, q))
        return c if dist(c, q) <= JOIN_TOL else q
    cuts = []                                    # (seam, from, to): more than one where it crosses a cut-out
    for k, sm in enumerate(mine):
        a, b = seam_ends_on(sm, stone.boundary)
        over = LineString([a, b]).intersection(stone) if dist(a, b) >= SEAM_MIN else None
        got = [g for g in getattr(over, "geoms", [over]) if g is not None and g.geom_type == "LineString" and g.length >= SEAM_MIN / 2]
        for g in got:
            cuts.append((k, snap(g.coords[0]), snap(g.coords[-1]), sm["length"] if len(got) == 1 else None))
    if not cuts:
        return []

    def longer(a, b, by=1e-4):                   # so that it surely crosses the line it ends on (a corner it ends at stays a
        u = unit(sub(b, a))                      # point of it: past the corner alone it could miss both lines there)
        return LineString([(a[0] - u[0] * by, a[1] - u[1] * by), a, b, (b[0] + u[0] * by, b[1] + u[1] * by)])
    rings = [LineString(g.coords) for q in ([stone] if stone.geom_type == "Polygon" else list(stone.geoms)) for g in [q.exterior, *q.interiors]]
    faces = [g for g in polygonize(unary_union(rings + [longer(a, b) for _, a, b, _ in cuts]))
             if g.area >= SEAM_PART_MIN and stone.contains(g.representative_point())]
    if len(faces) < 2:
        return []
    lines = cut_at(lines, [q for _, a, b, _ in cuts for q in (a, b)])
    lines += [Seg("LINE", OUTLINE_LAYER, SEAM, f"seam-{k + 1}", a, b, drawn=drawn) for k, a, b, drawn in cuts]
    out, low = [], p.bbox[1]
    for g in faces:
        ring = g.exterior
        around = [s for s in lines if ring.distance(Point(s.mid)) <= 0.005 and max(ring.distance(Point(s.p0)), ring.distance(Point(s.p1))) <= JOIN_TOL]
        loops = build_loops(around)
        if len(loops) != 1 or not loops[0][1]:
            return []                            # not worked out: the piece is checked as drawn
        chain = loops[0][0]
        q = Piece(chain, chain_polygon(chain), make_sides(chain, chain_ccw(chain)), kind="top", tall=p.tall, dims=p.dims,
                  cabinet_lines=p.cabinet_lines, wall_lines=p.wall_lines, centerlines=p.centerlines, fp=p.fp, fp_how=p.fp_how, whole=p, part="piece")
        q.marks = [m for m in p.marks if q.poly.distance(LineString([m.p0, m.p1])) <= 0.05]
        q.inner_loops = [lp for lp in p.inner_loops if all(lp is not x for x in met) and q.poly.contains(lp["poly"].representative_point())]
        q.holes = [h for h in p.holes if q.poly.contains(Point(h.center))]
        b = q.bbox
        q.horizontal = b[2] - b[0] >= b[3] - b[1]
        name_sides(q)
        classify_sides(q)
        q.peninsula = p.peninsula
        if p.hangs:                              # a part of a waterfall or an apron hangs as the whole does (R10)
            top = max((s for s in q.sides if s.color == "magenta" and dot(s.normal, p.hung.normal) > 0.9), key=lambda s: s.length, default=None)
            if top is not None:
                hang_piece(q, top, p.drop)
        for sd in q.sides:
            sd.inner = any(s.handle in inside for s in sd.segs)
            if sd.inner:
                sd.role = "cut-out"
        if p.tall:                               # only the edge at the foot of the whole splash stands on the counter
            for sd in q.sides:
                sd.sits = sd.color != SEAM and -sd.normal[1] >= math.cos(math.radians(45)) and sd.middle[1] <= low + 1.0
        out.append(q)
    out = name_parts(out, p)
    for k, sm in enumerate(mine):
        sm["between"] = [q.part for q in out if any(s.handle == f"seam-{k + 1}" for s in q.segs)]
    return out


def name_parts(parts, whole):
    """What each piece cut at the seams is called, as drawn, and their order. Side by side: "left end", "strip" (no taller
    than SEAM_STRIP or half the whole) or "middle", "right end"; two of them "left piece" and "right piece". One above the
    other: "top piece", "middle", "bottom piece". Else by the sides of the whole they reach: "top", "left side", "bottom
    right", "middle". A name used twice is numbered."""
    B, boxes = whole.bbox, {id(q): q.bbox for q in parts}
    W, H = B[2] - B[0], B[3] - B[1]

    def line_up(lo, hi):
        order = sorted(parts, key=lambda q: boxes[id(q)][lo] + boxes[id(q)][hi])
        least = min(boxes[id(q)][hi] - boxes[id(q)][lo] for q in parts)
        return order if all(boxes[id(b)][lo] >= boxes[id(a)][hi] - 0.1 * least for a, b in zip(order, order[1:])) else None
    names = {}
    order = line_up(0, 2)
    if order:
        for k, q in enumerate(order):
            tall = boxes[id(q)][3] - boxes[id(q)][1]
            names[id(q)] = (("left piece", "right piece")[k] if len(order) == 2 else "left end" if k == 0 else "right end" if k == len(order) - 1
                            else "strip" if tall <= max(SEAM_STRIP, H / 2) else "middle")
    elif line_up(1, 3):
        order = line_up(1, 3)[::-1]
        for k, q in enumerate(order):
            names[id(q)] = "top piece" if k == 0 else "bottom piece" if k == len(order) - 1 else "middle"
    else:
        order = sorted(parts, key=lambda q: (-round(boxes[id(q)][3]), round(boxes[id(q)][0]), -q.poly.area))
        for q in order:
            b, near = boxes[id(q)], 0.5
            left, right, top, bottom = b[0] <= B[0] + near, b[2] >= B[2] - near, b[3] >= B[3] - near, b[1] <= B[1] + near
            wide, high = b[2] - b[0] >= 0.6 * W, b[3] - b[1] >= 0.6 * H
            across = "" if left == right else "left" if left else "right"
            up = "" if top == bottom else "top" if top else "bottom"
            if up and across and wide != high:       # it reaches a corner of the whole, along one of its two sides
                up, across = (up, "") if wide else ("", across)
            names[id(q)] = f"{up} {across}" if up and across else up or (f"{across} side" if across else "middle")
    twice = {n for n in names.values() if list(names.values()).count(n) > 1}
    seen = {}
    for q in order:
        n = names[id(q)]
        if n in twice:
            seen[n] = seen.get(n, 0) + 1
            n = f"{n} {seen[n]}"
        q.part = n
    return order


def seams_words(seams, parts):
    """'2: left end | strip, strip | right end': how many seams, and the pieces on both sides of each, in the pieces' order
    (each pair once: a seam that runs into a cut-out goes on past it); '1' when the pieces were not worked out."""
    order = [q.part for q in parts]
    pairs = sorted({tuple(sorted(sm["between"], key=order.index)) for sm in seams if len(sm.get("between") or []) == 2},
                   key=lambda w: [order.index(n) for n in w])
    return f"{len(seams)}" + (": " + ", ".join(" | ".join(w) for w in pairs) if pairs else "")


def describe_seams(data, pieces, cooktops, tall=False):
    """Each seam with the top it is on, what it crosses, and how far a free end stops short of the edge. An end on a
    cut-out of the piece (Task 71) has it as `on` ("the cooktop cut-out"; in a full-height splash, "the opening")."""
    out = []
    cook_ids = {id(r["cabinet"]) for r in cooktops}
    for sm in data.get("seams", []):
        s = sm["seg"]
        line, mid = LineString([s.p0, s.p1]), Point((s.p0[0] + s.p1[0]) / 2, (s.p0[1] + s.p1[1]) / 2)
        p = next((q for q in pieces if q.poly.contains(mid)), None)
        if p is None:
            continue
        crosses = []
        for lp in p.inner_loops:
            if line.intersection(lp["poly"]).length > SEAM_PAST:         # (one that only ends on it does not cross it)
                crosses.append(f"the {CUTOUT_LABEL[lp['kind']]} ({size_text(*loop_size(lp['poly'], lp['segs'], right_for(p, lp['poly'])))})")
        for cab in p.sink_cabinets:
            if line.intersects(cab["poly"]):
                full = any(cab["poly"].buffer(0.5).contains(lp["poly"].representative_point()) for lp in p.inner_loops)
                crosses.append("the cooktop box" if id(cab) in cook_ids or cab.get("cooktop")
                               else "the sink box" if full else "the sink box (no cut-out drawn)")
        ends = []
        for e in sm["ends"]:
            near = min(p.sides, key=lambda sd: sd.line.distance(Point(e["p"])))
            loop = min(p.inner_loops, key=lambda lp: lp["poly"].exterior.distance(Point(e["p"])), default=None)
            on = None
            if loop is not None and loop["poly"].exterior.distance(Point(e["p"])) < min(near.line.distance(Point(e["p"])), SEAM_PAST + 1e-9):
                on = "opening" if tall and loop["kind"] != "outlet" else CUTOUT_LABEL[loop["kind"]]
            ends.append(dict(e, side=near, on=on))
        out.append(dict(seg=s, piece=p, length=sm["length"], crosses=crosses, ends=ends))
    return out


def colour_tag(sd):
    return f"{sd.name} ({sd.color}, {inch(sd.length)})"


def seam_end(e):
    return e.get("on") or colour_tag(e["side"])


def seam_text(sm):
    on = [e for e in sm["ends"] if e["short"] <= JOIN_TOL]
    short = [e for e in sm["ends"] if e["short"] > JOIN_TOL]
    txt = f"{inch(sm['length'])} ({sm['length']:.3f}) long, "
    if short:
        e = short[0]
        txt += f"from the {seam_end(on[0])} to {inch(e['short'])} ({e['short']:.3f}) short of the {seam_end(e)}"
    else:
        txt += f"from the {seam_end(on[0])} to the {seam_end(on[1])}"
    return txt + (", across " + " and ".join(sm["crosses"]) if sm["crosses"] else ", across no cut-out or box")


def seam_short(sm, length=True):
    """'119 3/8" top: 24 7/8" across the cooktop cut-out and the cooktop box, stops 11/16" short of the bottom edge'; for the chat
    without the seam's length, which is the top's own width there (Task 76)."""
    short = [e for e in sm["ends"] if e["short"] > JOIN_TOL]
    words = ([inch(sm["length"])] if length else []) + (["across " + " and ".join(c.split(" (")[0] for c in sm["crosses"])] if sm["crosses"] else [])
    stops = [f"stops {inch(short[0]['short'])} short of the {short[0]['side'].name}"] if short else []
    said = ", ".join(([" ".join(words)] if words else []) + stops)
    return sm["piece"].label + (f": {said}" if said else "")


def rule_seams(seams, data, pieces, findings, cut=None):
    """R0: the seams the templater drew, one INFO per piece they cut. Task 71 (the shop, 2026-12-21: "Seam makes 2 pieces
    out of 1. It is always red line which connect sides of one piece"): the pieces they make, each with its size; their
    own checks are added to it later (check_seam_pieces). A seam that stops short of an edge is asked about."""
    for p in {id(sm["piece"]): sm["piece"] for sm in seams}.values():
        mine = [sm for sm in seams if sm["piece"] is p]
        parts = (cut or {}).get(id(p)) or []
        n = f"{len(mine)} seam{'s' if len(mine) != 1 else ''}"
        findings.append(Finding("R0", "INFO", p.label,
                                f"seams: {seams_words(mine, parts)}" if parts else f"{n} drawn across the {'splash' if p.tall else 'top'} (red line)",
                                [f"Seam {seam_text(sm)}." for sm in mine]
                                + ([f"The pieces after the seams: {'; '.join(q.label for q in parts)}. Each is checked on its own; an edge along "
                                    "a seam is no exposed edge: no polish, no radius and no installation gap there."] if parts else
                                   ["A seam is not an edge: it is left out of the outline, so the top reads as one piece."]),
                                at=mine[0]["seg"].mid))
        for sm in mine:
            for e in (e for e in sm["ends"] if e["short"] > SEAM_SHORT_CHECK):
                findings.append(Finding("R0", "CHECK", p.label, f"seam stops {inch(e['short'])} short of the {e['side'].name}", email=mail(
                "Drawing", f"seam stops **{inch(e['short'])}** short of the {e['side'].name}"), lines=[
                    f"The seam ({inch(sm['length'])}" + (", across " + " and ".join(sm["crosses"]) if sm["crosses"] else "")
                    + f") ends {inch(e['short'])} ({e['short']:.3f}) short of the {colour_tag(e['side'])}. A seam runs right through the stone: "
                    f"should it carry on to the edge? Ask {TEMPLATER}."], at=e["p"]))
    for st in data.get("stubs", []):
        s = st["seg"]
        p = min(pieces, key=lambda q: q.poly.exterior.distance(Point(s.mid))) if pieces else None
        findings.append(Finding("R0", "NOTE", p.label if p else "drawing", f"loose {inch(s.length)} {s.color} stub left out of the outline", [
            f"A {s.color} line {inch(s.length)} ({s.length:.3f}) long near ({s.mid[0]:.1f}, {s.mid[1]:.1f}) has one free end. "
            "It is left out, so the piece closes; it is not an edge of the stone."], at=s.mid))


def seam_json(sm):
    short = [e for e in sm["ends"] if e["short"] > JOIN_TOL]
    return dict(piece=sm["piece"].label, length=round(sm["length"], 3), crosses=sm["crosses"],
                short=round(short[0]["short"], 3) if short else 0.0, short_of=short[0]["side"].name if short else None,
                between=list(sm.get("between") or []), text=seam_short(sm), post=seam_short(sm, length=False))


def check_seam_pieces(data, wholes, cut, job, rows, gaps, barred, findings, fireplace=False, tall=False):
    """Task 71: every piece the seams cut a top into, checked on its own: its overhang past the cabinet line, its
    installation gap and its polish, measured along its own edges. (The pieces of a full-height splash are checked like any
    splash: they are the pieces of the run.) What each measures is added to the seams' INFO; a finding of its own only
    where the piece fails and the top as a whole does not (a gap or an overhang wrong on one side of the seam, hidden in
    the middle value of the whole edge). A run that goes on over the seam keeps its role: a piece's edge is a front, an
    exposed side or a wall as on the whole top. The whole edge's row or gap then has `parts`, each piece's own: the pictures write
    those (Task 76), so that no number stands beside a note that says another one. Returns [dict(whole, piece, short)]."""
    out = []
    for p in wholes:
        parts = cut.get(id(p)) or []
        if not parts:
            continue
        info = next((f for f in findings if f.rule == "R0" and f.piece == p.label and f.title.startswith("seams: ")), None)
        of = {sg.handle: sd for sd in p.sides for sg in sd.segs}
        if not tall:
            for sd in (sd for q in parts for sd in q.sides if sd.color in POLISHED and sd.segs[0].handle in of):
                sd.role, sd.sure = of[sd.segs[0].handle].role, of[sd.segs[0].handle].sure
        own = [] if fireplace or tall or id(p) in barred else measure_overhangs(parts)
        found = rule_overhang(parts, own, dict(job))[0] if own else []
        whole_rows = {id(r["side"]): r for r in rows if r["piece"] is p}
        on = [(whole_rows.get(id(of.get(r["side"].segs[0].handle))), r) for r in own]
        for w, r in on:                          # its overhang, where the whole edge's is another one
            if r.get("verdict") in ("short", "side too wide", "front or side?") and (w or {}).get("verdict") != r["verdict"]:
                findings += [f for f in found if f.severity in ("CRITICAL", "WARNING", "CHECK") and f.at == r["side"].middle]
                if w is not None and w["cab"] and r["cab"]:
                    w["parts"] = [o for v, o in on if v is w and on_cabinet(o)]
        mine = [] if fireplace or tall else measure_gaps(parts, data.get("wall_blacks") or ())
        asked = []
        rule_gaps(parts, mine, asked)
        whole_gaps = {id(g["side"]): g for g in gaps if g["piece"] is p}
        on = [(whole_gaps.get(id(of.get(g["side"].segs[0].handle))), g) for g in mine]
        for w, g in on:                          # its gap, where the whole edge's is fine or was not measured
            if g.get("gap") and not g.get("step") and not g.get("fine") and (w is None or w.get("fine") or not w.get("gap")):
                findings += [f for f in asked if f.severity == "WARNING" and f.at == g["side"].middle]
                if w is not None and w.get("gap"):
                    w["parts"] = [o for v, o in on if v is w and o.get("gap") and not o.get("step")]
        for q in parts:
            words = []
            over = [inch(r["cab"][0]) for r in own if r["piece"] is q and on_cabinet(r)]
            if over:
                words.append("overhang " + ", ".join(dict.fromkeys(over)))
            met = [gap_text(g["gap"][1]) for g in mine if g["piece"] is q and g.get("gap") and not g.get("step")]
            if met:
                words.append("installation gap " + ", ".join(dict.fromkeys(met)))
            elif any(g["piece"] is q and not g.get("step") for g in mine):
                words.append("no black line at the wall")
            pol = sum(sg.length for sg in q.segs if sg.color in POLISHED and sg.handle in of)
            if not tall:
                words.append(f"polish {inch(pol)}" if pol >= 1 / 32 else "no polished edge")
            out.append(dict(whole=p, piece=q, short=q.label + (": " + "; ".join(words) if words else "")))
            if info is not None and words:
                info.lines.append(f"{q.label}: {'; '.join(words)}.")
    return out


# ----------------------------------------------------------------------------
# notes on the drawing: text that is not a dimension, a piece label or a lip note, word for word
# ----------------------------------------------------------------------------
LENGTH_LABEL_RE = re.compile(r"^\s*(?:R\s*)?(?:\d+(?:\s+\d+/\d+)?|\d+/\d+|\d*\.\d+)\s*(?:\"|''|in\.?|inch(?:es)?)?\s*(?:dia\.?)?\s*$", re.I)
PIECE_LABEL_RE = re.compile(r"^\s*(?:(?:piece|top|splash|pc\.?|#)\s*)?(?:[A-Z]|\d{1,2})\s*$", re.I)


def drawing_notes(data):
    """The templater's notes written on the drawing, word for word. Lines of one note (the same angle, stacked within
    2.5 text heights) are joined with ' / ', top line first."""
    def plain(t):
        return (t.get("plain") or t["text"]).strip()
    texts = [t for t in data["texts"] if plain(t)
             and not LENGTH_LABEL_RE.match(plain(t)) and not PIECE_LABEL_RE.match(plain(t)) and not lip_statements(plain(t), typed=True)]
    group = list(range(len(texts)))

    def root(k):
        while group[k] != k:
            k = group[k]
        return k
    for i, a in enumerate(texts):
        for j in range(i + 1, len(texts)):
            b = texts[j]
            if abs(((a["rot"] - b["rot"] + 180) % 360) - 180) > 1 or a["layer"] != b["layer"]:
                continue
            ang = math.radians(a["rot"])
            d, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
            v, h = sub(b["p"], a["p"]), max(a["h"], b["h"])
            if abs(dot(v, n)) <= 2.5 * h and abs(dot(v, d)) <= 3 * h:
                group[root(j)] = root(i)
    notes = {}
    for k, t in enumerate(texts):
        notes.setdefault(root(k), []).append(t)
    out = []
    for k in sorted(notes):
        ts = notes[k]
        ang = math.radians(ts[0]["rot"])
        n = (-math.sin(ang), math.cos(ang))
        ts.sort(key=lambda t: -dot(t["p"], n))
        out.append(" / ".join(plain(t) for t in ts))
    return out


def over_sink_line(r):
    """The reveal, how far the stone goes over the sink ("It is called reveal", the shop). Its rule: 1/4" is acceptable; there is no limit to check, but
    say what it is whenever the drawing shows it."""
    if r.get("over_sink") is None:
        return None
    lo, hi = r["over_sides"]
    txt = (f"Reveal {inch(r['over_sink'], 32)}, the stone over the sink: the green cut line sits that far inside the sink edge line "
           f"({lo:.3f} to {hi:.3f} in along the sides")
    if r["over_corners"]:
        txt += f", {r['over_corners'][0]:.3f} to {r['over_corners'][1]:.3f} in at the corners"
    return txt + ")."


def rule_green_boxes(pieces, findings):
    """R3 (Task 75): one question for a green box at the wall (green_boxes), in place of the lip's, the distance to the wall
    and the corners'."""
    for p in pieces:
        for cab in (c for c in p.sink_cabinets if c["color"] == "green"):
            size, c = size_text(*loop_size(cab["poly"], cab["segs"], right_for(p, cab["poly"]))), cab["poly"].centroid
            ask = f"The green box {size} is {inch(cab['wall'])} from the wall: is it the sink cabinet? Then it should be black."
            findings.append(Finding("R3", "CHECK", p.label, ask, [
                f"Green (polished) box {size}, straight lines and square corners, {inch(cab['wall'])} ({cab['wall']:.3f}) from the wall behind "
                f"it at the closest point. A sink cut-out is never this near the wall: under {inch(GREEN_BOX_WALL)} it is read as the sink "
                "cabinet, drawn in the wrong color.",
                "Not judged as a cut-out: no lip, no distance to the wall (R3w), no radius at its corners (R6)."], at=(c.x, c.y),
                email=mail("Sink", f"the green box **{size}** is **{inch(cab['wall'])}** from the wall: is it the sink cabinet? Then it "
                                   "should be black.")))


def lip_lines(written, email_text):
    """What the report says of the lip in words (R3): where it is stated, or that it is not, with the words that come near."""
    quoted = "; ".join
    lines = []
    if written["email"]:
        lines.append("Email states the lip: " + quoted(f'"{q}"' for q in written["email"]))
    elif email_text is None:
        lines.append("Email text not supplied, so the lip could not be looked for there.")
    elif written["other"]:
        lines.append("The email gives the lip of other rooms only: " + quoted(f'"{q}"' for q in written["other"]))
    else:
        near = [ln.strip() for ln in email_text.splitlines() if LIP_RE.search(ln) and not ln.lstrip().startswith(">")]
        lines.append("The email speaks of a lip and gives no size: " + quoted(f'"{q}"' for q in near) if near
                     else "Email text says nothing about the sink lip.")
    if written["dxf"]:
        lines.append("DXF text states the lip: " + quoted(written["dxf"]))
    return lines


def rule_sinks(data, pieces, findings, job, email_text=None, crm=None, beside=()):
    rows = sink_survey(data, pieces)
    said = lip_statements(email_text)                                    # the lips in words, room by room (Task 75)
    typed = [s for t in data["texts"] for s in lip_statements(t.get("plain") or t["text"], typed=True)]
    both = len({is_island(p) for p in pieces if p.kind == "top" and not p.hangs}) == 2     # "sink lip 1 in on island" speaks of that top only
    rooms = [s["rooms"] for s in said] + [s[1] for s in held_statements(email_text)]
    ours = own_sink_said(email_text, job)
    later = newest_first(email_text)[:-1] if not beside and len([r for r in rows if r["sink"]]) == 1 else []      # the email's only sink: all he
    for r in rows:                                                       # writes of a sink later is about it, whatever room he named first
        sk = r["sink"]
        if ours and sk and sk["source"] == "drawn":                      # a vanity's sink the email names as one of the shop's own
            sk.update(source="library", name=ours[0], said=ours[1])
    rule_green_boxes(pieces, findings)
    for r in rows:
        p, sk, cab, bx = r["piece"], r["sink"], r["cabinet"], r["box"]
        island = which_top(p, both, job, beside, rooms)
        notch = any(q.farm for q in pieces)
        r["written"] = next((w for w in (written_lip(lip_statements(t), [], job, island) for t in later) if w["sizes"]), None) \
            or written_lip(said, typed, job, island)
        r["held"] = held = next((h for h in (held_by(t, [], job, None, island, notch) for t in later) if h[0]), None) \
            or held_by(email_text, [t.get("plain") or t["text"] for t in data["texts"]], job, crm, island, notch)
        r["fit"] = sink_fit(r, stated_lip(r["written"]))
        if r["fit"]:
            r["fit"]["said"] = lip_words(r["written"])
            if sk["source"] == "drawn" and sink_room(job, p)[0] != "vanity":     # a customer's undermount sink in a kitchen: the room to the
                # panels (the shop, 2026-12-26; of the same distance on 2026-12-12: "It is applicable to kitchen"). A vanity's as before.
                room = r["fit"]["room"] = panel_room(r["fit"], held, r.get("over_sink"))
                if room:
                    if cab["poly"].area < SQUARE_BOX * math.prod(rect_sides(cab["poly"])):      # a corner cabinet has no plain middle (R3c)
                        room["middle"] = None
                    fr, e = r["fit"]["_frame"], room["rim"]
                    s = (fr["sL"] + fr["c0"]) / 2 if room["near"] == "left" else (fr["sR"] + fr["c1"]) / 2
                    room["at"] = (fr["rt"][0] * s + fr["n_in"][0] * fr["tm"], fr["rt"][1] * s + fr["n_in"][1] * fr["tm"])
                    if "s0" not in fr:                                       # the sink's rim, for its zoomed photo
                        fr.update(s0=fr["c0"] - e, s1=fr["c1"] + e, o0=fr["n0"] - e, o1=fr["n1"] + e)
                if room is None:                                             # a farmhouse sink: never
                    r["fit"].update(level=None, installers=False)
                elif r["fit"]["level"] != "CRITICAL":                        # (wider than between the panels: that says it all)
                    r["fit"]["level"] = None if room["ok"] else "CRITICAL"
        shape = cab["poly"] if cab else (sk["poly"] if sk else None)
        at = (shape.centroid.x, shape.centroid.y) if shape is not None else centre(p)
        if bx:
            same = abs(bx["width_front"] - bx["width_back"]) < 1 / 32
            width = inch(bx["width_front"]) if same else f"{inch(bx['width_front'])} at the front, {inch(bx['width_back'])} at the back"
            box = (f"Sink cabinet box ({cab['color']}): {width} side to side between the panels "
                   f"({bx['width_front']:.3f} / {bx['width_back']:.3f}), {inch((bx['depth_a'] + bx['depth_b']) / 2)} front to back.")
        else:
            box = "No sink cabinet box drawn."
        if sk is None and cab.get("color") == "green":
            r["verdict"] = "green box at the wall: is it the sink cabinet?"      # rule_green_boxes asks it
            continue
        if sk is None:
            named = r.get("typed")
            who = f"EMG sink ({named})" if named else f"a sink with a lip of {lip_given(r)}, by the email" if lip_given(r) else "EMG sink"
            r["verdict"] = f"empty box: {who}, shop adds the cut-out"
            sev, lines = "INFO", [box] + ([f'Named on the drawing: "{named}", one of EMG\'s library sinks. No lip check.'] if named else [])
            if named and job["type"] in ("kitchen", "bar"):
                sev = "CHECK"
                lines.append(f"Library sinks are for vanities only, and this job is a {job['type']}.")
            findings.append(Finding("R3", sev, p.label, f"sink cabinet box is empty: {who}, cut-out to be added by the shop", lines, at=at,
                                    email=mail("Sink", f"vanity sink ({named}) on a {job['type']}?") if sev == "CHECK" else None))
            continue
        size = f"{inch(r['size'][0])} x {inch(r['size'][1])}"
        if sk["source"] == "drop-in":
            # a small red cut-out: a drop-in sink, set in from above with its rim on the stone (2026-12-09). No lip check.
            # A red sink cut-out of any size is a drop-in sink (2026-12-11): never ask for its model; its setbacks matter
            why = {"sink box": "in the sink box, and the drawing has no other sink: the drop-in sink (a red sink cut-out is a drop-in "
                               "sink)"}.get(sk["loop"].get("how"), f"under {inch(COOKTOP_MIN)} on its longer side: a drop-in sink (a bar sink)")
            r["verdict"] = f"drop-in sink, cut-out {size_text(*r['size'])}"
            findings.append(Finding("R3", "INFO", p.label, f"drop-in sink: red cut-out {size_text(*r['size'])}", [
                box, f"Red (unpolished) cut-out {size_text(*r['size'])}, {why}, set in from above with its rim on the stone, not a "
                "cooktop. No lip check."], at=at))
            continue
        if sk["source"] == "library":
            if sk.get("typed"):
                r["verdict"] = f"EMG sink ({sk['name']}), named on the drawing"
                lines = [box, f'Cut line {size}, named on the drawing ("{sk["name"]}"): one of EMG\'s library sinks, no lip check.']
            elif sk.get("said"):
                r["verdict"] = f"{own_words(sk)}, named in the email"
                lines = [box, f'Cut line {size}. The email says "{sk["said"]}": one of EMG\'s own sinks, no lip check.']
            else:
                r["verdict"] = f"library cut-out '{sk['name']}': EMG sink"
                lines = [box, f"Cut line {size}, placed from the EMG library: EMG sink, no lip check."]
            if over_sink_line(r):
                lines.append(over_sink_line(r))
            sev = "INFO"
            if job["type"] in ("kitchen", "bar"):
                sev = "CHECK"
                lines.append(f"Library cut-outs are for vanities only, and this job is a {job['type']}.")
            findings.append(Finding("R3", sev, p.label, f"EMG library sink ({sk['name']}), named on the drawing" if sk.get("typed")
                                    else r["verdict"] if sk.get("said") else f"library cut-out '{sk['name']}'", lines, at=at,
                                    email=mail("Sink", f"vanity sink ({sk['name'].lower()}) on a {job['type']}?") if sev == "CHECK" else None))
            continue
        # cut-out templated on site -> customer's sink -> lip size must be given
        lines = [box, f"Cut line {size}, drawn on site inside the box: customer's sink."]
        outline = r["fit"] and r["fit"]["how"] == "outline"
        if over_sink_line(r):
            lines.append(over_sink_line(r))
        elif outline:
            lines.append("No sink edge line is drawn just outside the cut line (the reveal); the sink's outer size is read from the "
                         "outline drawn round it.")
        else:
            lines.append(f"No sink edge line is drawn just outside the cut line: the reveal (the stone over the sink) is counted as "
                         f"the usual {inch(REVEAL)} a side, already in the cut-out as templated.")
        lines += lip_lines(r["written"], email_text)
        room = (r["fit"] or {}).get("room")
        if room and room["ok"] and room["how"] == "base":
            lines.append(f"It sits on its base ({room['words']}), so no anchors: {inch(room['need'])} to each side panel is enough; it has "
                         f"{inch(room['left'])} on the left and {inch(room['right'])} on the right."
                         + (" " + INSTALLERS_LINE if r["fit"]["installers"] else ""))
        elif r["held"][0] == "farmhouse" and r["fit"] and sink_room(job, p)[0] != "vanity":
            lines.append(f"A farmhouse sink ({r['held'][1]}): it stands on its base, so the room to the side panels is not judged.")
        if r["line_behind"] is not None:
            lines.append(f"A black line {inch(r['line_behind'], 32)} behind the sink edge is not read as the lip: the lip is never drawn, only written.")
        # an outline drawn all round (the other templater's way) is the sink's outer edge for the fit and the CNC check. It
        # answers the lip only where there is no email, so nobody to ask: a drawn line never answers for the templater
        drawn = bool(outline) and email_text is None
        if outline:
            lines.append(f"Sink outline drawn round the cut-out, {inch(r['fit']['ring'] - (r['over_sink'] or 0), 32)} past "
                         + ("the sink edge" if r["over_sink"] is not None else "it") + ": read as the sink's outer edge"
                         + (" (the lip)." if drawn else " for the fit; the lip itself is asked." if not r["written"]["sizes"] else "."))
        for h in r["holes"]:
            base = r["over_sink"] or 0
            lines.append(f"{h['color'].capitalize()} hole {inch(h['dia'], 32)} dia: centre {inch(h['centre'] - base, 32)} and near edge "
                         f"{inch(h['edge'] - base, 32)} behind the sink edge.")
        found = bool(r["written"]["sizes"]) or drawn
        asks_base = too_close(r["fit"]) and room["how"] is None                 # how it is held decides: asked with the lip
        over = (f"reveal {inch(r['over_sink'], 32)}" if r["over_sink"] is not None
                else "reveal not drawn" if outline else f"reveal not drawn: counted as the usual {inch(REVEAL)}")
        r["verdict"] = "customer's sink, lip " + ("drawn as an outline round the cut-out" if drawn and not r["written"]["sizes"]
                                                  else "stated" if found else "NOT stated") + ", " + over
        # the shop (2026-12-10): the agent must name the templater and ask them to advise on the sink lips when the DXF has
        # the cut-outs already drawn, because then they are customers' sinks they templated: asked by name
        findings.append(Finding("R3", "INFO" if found else "CHECK", p.label,
                                f"customer's sink: {'no lip, as written' if r['written']['sizes'] == [0.0] else 'lip size found'}; {over}" if found
                                else f"{ask_templater()} the sink lip: customer's sink, cut-out drawn on site", lines, at=at,
                                email=None if found else mail("Sink", f"{ask_templater()} the sink lip: customer's sink. Will it sit on its base?" if asks_base
                                                              else f"{ask_templater()} the sink lip: customer's sink",
                                                              many=f"{ask_templater()} the sink lips: {{n}} customer's sinks"
                                                              + (". Will they sit on their base?" if asks_base else ""), asks="lip")))
        if found and asks_base:
            findings.append(Finding("R3", "CHECK", p.label, "does the sink sit on its base, or hang on anchors?", [
                f"The cut-out is {' '.join(panel_gap(room[room['near']]))} the {room['near']} panel of the cabinet. With anchors it needs "
                f"{inch(room['need'])}, on its base {inch(room['base'])}."], at=at,
                email=mail("Sink", f"{ask_templater()}: will the sink sit on its base?", asks="base")))
    rule_sink_fit(rows, findings)
    return rows


# ----------------------------------------------------------------------------
# R9 - full-height splashes. The shop (2026-12-10), on the templater's email "... full height splash": "So sometime we
# install tall splashes instead of tile. And in that case we dont need radiuses as well between green lines."
# ----------------------------------------------------------------------------
def upright_size(p):
    """A splash as it stands (drawn upright; Task 45): (width, height, tallest), in inches. The height is the one over
    the most of its length, never a notch's depth (a range splash with a 3/4" notch in its top is 17 1/2" tall);
    tallest: up to its highest point (a section in the middle that rises higher)."""
    minx, miny, maxx, maxy = p.bbox
    w, tallest = maxx - minx, maxy - miny
    if w <= 0:
        return w, tallest, tallest
    ends = []                                    # its two ends, where it has them
    for at, sign in ((minx, -1), (maxx, 1)):
        ys = [y for sd in p.sides if sd.normal[0] * sign >= 0.9 and abs(sd.middle[0] - at) <= 1.0 for y in (sd.p0[1], sd.p1[1])]
        if ys:
            ends.append(max(ys) - min(ys))
            if p.part:                           # a seam's own length, as he drew it (Task 71: it runs 1/32" past the bottom line)
                drawn = [sg.drawn for sd in p.sides for sg in sd.segs if sg.drawn and sd.normal[0] * sign >= 0.9 and abs(sd.middle[0] - at) <= 1.0]
                if drawn and abs(sum(drawn) - ends[-1]) <= SEAM_PAST:
                    ends[-1] = sum(drawn)
                    tallest = max(tallest, ends[-1])
    n = max(40, min(2000, int(w / 0.25)))
    count = {}
    for k in range(n):
        x = minx + (k + 0.5) * w / n
        cut = p.poly.intersection(LineString([(x, miny - 1.0), (x, maxy + 1.0)]))
        if not cut.is_empty:
            h = round((cut.bounds[3] - miny) * 16) / 16
            count[h] = count.get(h, 0) + 1
    height = max(count, key=lambda h: (count[h], h)) if count else tallest
    if len(ends) == 2 and abs(max(ends) - height) <= 1.0:      # the taller end: the templater's own figure (a top that is
        height = max(ends)                                     # not quite level does not change it)
    return w, min(height, tallest), tallest


def mark_tall(pieces):
    """Every piece of a splash job that is not a plain splash strip is a full-height splash: checked like a top, but with
    no cabinet, sink, range or radius rules. Its bottom edge as drawn (splashes are drawn upright) stands on the counter:
    no wall there, so no R2 and no R4."""
    for p in pieces:
        if p.kind == "splash" and (p.thin or not p.outlets or upright_size(p)[2] < TALL_MIN):     # a plain strip: not checked
            continue                             # (its tallest point: a low strip between two tall ends is no plain strip, Task 71)
        p.kind, p.tall = "top", True
        low = p.bbox[1]
        for sd in p.sides:
            if -sd.normal[1] >= math.cos(math.radians(45)) and sd.middle[1] <= low + 1.0:
                sd.sits = True


def splash_polish(p):
    """What is polished on a full-height splash, (as the post says it, as the email's one line says it):
    ('12 3/16" down each side, and the 2" ledges', '12 3/16" each side, 2" ledges'), or (None, None)."""
    top = p.bbox[3]
    where = {}
    for sd in p.sides:
        if sd.color not in POLISHED or sd.chord < 1 / 16:
            continue
        nx, ny = sd.normal
        k = ("left" if nx < 0 else "right") if abs(nx) >= abs(ny) else \
            ("top" if sd.middle[1] >= top - 1.0 else "ledge") if ny > 0 else "under"
        where.setdefault(k, []).append(sd.length)
    long_, short = [], []
    left, right = sum(where.get("left", [])), sum(where.get("right", []))
    if left and right and inch(left) == inch(right):
        long_.append(f"{inch(left)} down each side")
        short.append(f"{inch(left)} each side")
    else:
        for k, v in (("left", left), ("right", right)):
            if v:
                long_.append(f"{inch(v)} down the {k} side")
                short.append(f"{k} {inch(v)}")
    if where.get("top"):
        long_.append(f"{inch(sum(where['top']))} along the top")
        short.append(f"top {inch(sum(where['top']))}")
    led = where.get("ledge", [])
    if led:
        sizes = list(dict.fromkeys(inch(v) for v in led))
        long_.append(f"the {sizes[0]} ledges" if len(led) > 1 and len(sizes) == 1 else
                     f"the {sizes[0]} ledge" if len(led) == 1 else "ledges of " + _and(sizes))
        short.append(f"{sizes[0]} ledge{'s' if len(led) > 1 else ''}" if len(sizes) == 1 else "ledges " + ", ".join(sizes))
    if where.get("under"):
        long_.append(f"{inch(sum(where['under']))} along an underside")
        short.append(f"underside {inch(sum(where['under']))}")
    if not long_:
        return None, None
    return long_[0] + (", and " + _and(long_[1:]) if len(long_) > 1 else ""), ", ".join(short)


def tall_splashes(pieces, gaps=(), returns=()):
    """One entry per full-height splash: width × height as it stands (and its tallest point when a section rises 1" or
    more higher), where it is polished, and its block for the post and the email (Task 45): its size (in the report only), the
    installation gaps, the polish and its outlets."""
    out = []
    for p in (x for x in pieces if x.tall):
        w, h, top = upright_size(p)
        size = p.label.removesuffix(f" {p.part or 'splash'}")
        top_words = f"{inch(top)} at the tallest" if top - h >= 1.0 else ""
        size_long = (f"{p.part} " if p.part else "") + size + (f", {top_words}" if top_words else "")
        pol, pol_short = splash_polish(p)
        rets = [r for r in returns if r.get("_piece") is p and not r.get("black")]
        places = outlet_places(p)
        mine = [g for g in gaps if g["piece"] is p]
        gap_words, gap_fine, polish_words = tall_gap_words(p, mine), tall_gap_words(p, mine, fine_only=True), tall_polish_words(p, rets)
        block = [size_long, "Installation gap: " + gap_words, "Polish: " + polish_words]
        outlet_words = None
        if places:
            sizes = [o["size"] for o in places]
            lo, high, up = min(o["above"] for o in places), max(o["above"] for o in places), [inch(o["above"]) for o in places]
            level = inch(lo) == inch(high)
            outlet_words = (f"{len(places)}, " + ", ".join(f"{sizes.count(s)} × {s}" for s in dict.fromkeys(sizes))
                            + f"; {'all ' * (level and len(places) > 1)}{', '.join(up[:1] if level else up)} above the counter"
                            + f"; centres from {'its left side' if p.part else 'the left end'}: "
                            + ", ".join(inch(o["centre"]) for o in places))
            block.append("Outlets: " + outlet_words)
        out.append(dict(piece=p, part=p.part, width=w, height=h, tallest=top, top_words=top_words, size=size, size_long=size_long, polish=pol,
                        polish_short=pol_short,
                        outlets=places, block=block, gap_words=gap_words, gap_fine=gap_fine, polish_words=polish_words,
                        outlet_words=outlet_words, short=size_long + (f"; polish {pol}" if pol else "; no polished edge")))
    return out


def tall_gap_words(p, rows, fine_only=False):
    """The installation gaps of a full-height splash in a few words (Task 45), from small to large, each place once: '1/16"
    and 3/32" at the sides, 1/8" along the top; right end 3/16" (!)'. Short steps are left out; an edge with no black line is
    said so."""
    minx, maxx = p.bbox[0], p.bbox[2]

    def group(sd):
        nx, ny = sd.normal
        return "at the sides" if abs(nx) >= abs(ny) else "along the top" if ny > 0 else "along the underside"

    end = "side" if p.part else "end"            # a piece between seams (Task 71): its sides ("left end" may be its own name)

    def name(sd):
        nx, ny = sd.normal
        if abs(nx) >= abs(ny) and abs(sd.middle[0] - (minx if nx < 0 else maxx)) <= 1.0:
            return f"left {end}" if nx < 0 else f"right {end}"
        return sd.name
    fine, other = {}, []
    for g in rows:
        if g.get("step"):
            continue
        sd = g["side"]
        if g.get("gap") is None:
            other.append(f"{name(sd)}: no black line (!)")
        elif g.get("fine"):
            fine.setdefault(group(sd), set()).add(g["fine"])
        else:
            other.append(f"{name(sd)}: {gap_text(g['gap'][1])} (!)")
    alike = {}                                   # the sizes -> the places that have just these
    for place, sizes in fine.items():
        alike.setdefault(tuple(sorted(sizes)), []).append(place)
    text = ", ".join(f"{sizes_text(sizes)} {_and(places)}" for sizes, places in sorted(alike.items()))
    if fine_only:
        return text
    if other:
        text += ("; " if text else "") + "; ".join(other)
    return text or "no red edge with a wall"


def tall_polish_words(p, rets):
    """What of a full-height splash is polished (Task 45). A side that is polished from corner to corner by its name alone (the shop, 2026-12-26: "agent
    should not state how long are polished sides. Only when red line turns green then we measure"); with its length only a stretch that begins where the
    color changes along the edge: 'right end, top; top edge 17", from where the red ends'; 'left end 11 3/8", above the 6" red'. 'none' when nothing is."""
    minx, maxx, top = p.bbox[0], p.bbox[2], p.bbox[3]
    used = {h: r for r in rets for h in r["_handles"]}
    flat = {h for r in rets for h in r["_before"]}                  # yellow that turns green: said with the green
    whole, part, end = [], [], "side" if p.part else "end"          # a piece between seams (Task 71): its sides
    for sd in p.sides:
        if sd.color not in POLISHED or sd.chord < 1 / 16:
            continue
        nx, ny, (x, y) = *sd.normal, sd.middle
        upright, changes = abs(nx) >= abs(ny), next((used[s.handle] for s in sd.segs if s.handle in used and s.kind == "LINE"), None)
        if not changes and any(s.handle in flat for s in sd.segs):
            continue
        after = "" if not changes else ", from where the red ends" if changes["after"] == "red" else f", from where the {inch(changes['red'])} yellow ends"
        at = "left" if x - minx <= 6.0 else "right" if maxx - x <= 6.0 else None
        if upright:
            outer = abs(x - (minx if nx < 0 else maxx)) <= 1.0
            name = f"{'left' if nx < 0 else 'right'} {end}" if outer else "opening"
            red = sum(o.length for o in p.sides if o is not sd and o.color == "red" and abs(o.normal[0]) >= abs(o.normal[1]) and o.normal[0] * nx > 0
                      and o.middle[1] < y and abs(o.middle[0] - x) <= 1.0)
            if changes:
                part.append(f"{name if outer else 'side'} {inch(sd.length)}" + (f", above the {inch(red)} red" if red else after))
        elif ny > 0:
            name = "top" if y >= top - 1.0 else "ledges"
            if changes:
                part.append(f"{'top edge' if name == 'top' else 'ledge'} {inch(sd.length)}{f' at the {at} {end}' if at else ''}{after}")
        else:
            name = "underside"
            if changes:
                part.append(f"underside {inch(sd.length)}{after}")
        if not changes and name not in whole:
            whole.append(name)
    both = {f"left {end}", f"right {end}"}
    if both <= set(whole):
        whole = [f"both {end}s"] + [w for w in whole if w not in both]
    order = ("both", "left", "right", "top", "ledges", "opening", "underside")
    whole.sort(key=lambda w: order.index(w.split()[0]))
    part = [f"{part.count(x)} {x.replace(' ', 's ', 1)}" if part.count(x) > 1 and x.startswith("side ") else x for x in dict.fromkeys(part)]
    return "; ".join([", ".join(whole)] * bool(whole) + part) or "none"


def rule_tall(job, talls, findings):
    """R9 findings: how the job was told to be a splash, and for every piece its size and polish (information)."""
    how = FOUND.get(job.get("found"), "from the area name")
    findings.append(Finding("R9", "INFO", "job", f"full-height splash job, {how}", [
        "On a full-height splash there is no cabinet line (R1), no sink (R3), no range opening (R7), and no corner needs a "
        "radius (R6). The bottom edge stands on the counter: no wall (R2) and no installation gap (R4) there. The other red "
        "edges and the polish are checked as always; a red edge with no black wall line, or on it with no installation gap, is a "
        "WARNING with the question to the templater (R4, 2026-12-15)."]))
    for t in talls:
        findings.append(Finding("R9", "INFO", t["piece"].label, f"full-height splash {t['short']}", [
            f"Width {inch(t['width'])} ({t['width']:.3f}), height {inch(t['height'])} ({t['height']:.3f})"
            + (f", {inch(t['tallest'])} ({t['tallest']:.3f}) at the tallest" if t["size_long"] != t["size"] else "")
            + ", as drawn upright: the height over most of its length."] + t["block"][1:],
            at=centre(t["piece"])))


def tall_json(t):
    return dict(piece=t["piece"].label, part=t["part"], width=round(t["width"], 3), height=round(t["height"], 3), tallest=round(t["tallest"], 3),
                size=t["size"], size_long=t["size_long"], polish=t["polish"], polish_short=t["polish_short"], short=t["short"],
                block=list(t["block"]), gap_words=t["gap_words"], polish_words=t["polish_words"], outlet_words=t["outlet_words"],
                outlets=[dict(size=o["size"], centre=round(o["centre"], 3), above=round(o["above"], 3)) for o in t["outlets"]])


# ----------------------------------------------------------------------------
# R4 - the installation gap between the wall (black) and the CNC line (red), 1/16" to 1/8"
# ----------------------------------------------------------------------------
def wall_step(piece, k):
    """A red edge under WALL_STEP_MAX at the end of a wall: through short red edges it reaches a longer red edge (the
    wall) one way and a finished edge the other. The wall line turns away there, so R4 does not judge it (2026-12-09)."""
    sides, n = piece.sides, len(piece.sides)
    if sides[k].color != "red" or sides[k].chord >= WALL_STEP_MAX:
        return False
    if piece.tall:                               # a full-height splash (Task 45): every short red step (a ledge, the sides
        return True                              # of a notch in its top) is not judged

    def reach(step):
        for j in range(1, n):
            nb = sides[(k + step * j) % n]
            if not (nb.color == "red" and nb.chord < WALL_STEP_MAX):
                return nb.color
        return None
    return sorted((reach(-1) == "red", reach(+1) == "red")) == [False, True]


def far_wall(sd, blacks):
    """R4, Task 71: the wall line of a red edge that has none within 1/4": the black lines, and arcs bowed less than
    WALL_BOW, that run outside it within WALL_FAR, parallel to it within WALL_FAR_ANGLE, the nearest ones, joined along
    the edge: together along WALL_FAR_SHARE of it or more. Returns (the lines, [(from, to) along the edge], how much of
    the edge they cover), or None."""
    u, n, L = sd.direction, sd.normal, sd.chord
    if L < WALL_STEP_MAX:
        return None
    found = []
    for s in blacks:
        if s.kind == "ARC":
            half = dist(s.p0, s.p1) / 2
            if s.sweep >= 90 or s.r - math.sqrt(max(s.r ** 2 - half ** 2, 0.0)) >= WALL_BOW:
                continue
        elif s.kind != "LINE":
            continue
        if s.length < WALL_FAR_MIN or min(angle_between(u, unit(sub(s.p1, s.p0))), angle_between(u, unit(sub(s.p0, s.p1)))) > WALL_FAR_ANGLE:
            continue
        beside = [(a, dot(sub(q, sd.p0), n)) for q in resample(s.points(0.25), 0.25) for a in [dot(sub(q, sd.p0), u)] if -0.01 <= a <= L + 0.01]
        if len(beside) < 2 or beside[-1][0] - beside[0][0] == 0:
            continue
        a0, a1 = min(a for a, _ in beside), max(a for a, _ in beside)
        lo, hi = min(h for _, h in beside), max(h for _, h in beside)
        if a1 - a0 < min(WALL_FAR_MIN, 0.5 * L) or lo <= NO_GAP or hi > WALL_FAR + 1e-6:
            continue
        found.append(((lo + hi) / 2, a0, a1, s))
    if not found:
        return None
    near = min(f[0] for f in found)
    mine = sorted((f for f in found if f[0] - near <= CAB_BAND), key=lambda f: f[1])
    spans, end = [], None                        # the stretches of the edge they run along, joined
    for _, a0, a1, _ in mine:
        if spans and a0 <= spans[-1][1] + 0.5:
            spans[-1][1] = max(spans[-1][1], a1)
        else:
            spans.append([a0, a1])
    cover = sum(b - a for a, b in spans) / L
    return ([f[3] for f in mine], [tuple(x) for x in spans], min(cover, 1.0)) if cover >= WALL_FAR_SHARE else None


def measure_gaps(pieces, blacks=()):
    """R4: every red edge that stands against a wall, and the installation gap to its black wall line along it (within 1/4"; with none
    there, the one further out: far_wall, `far`). blacks: the black lines of the drawing a wall further out can be. What a waterfall stands on has
    none (the shop, 2026-12-24: it "goes all the way to the floor"), and an apron's red edge (R10) stands against nothing."""
    rows = []
    tops = [p for p in pieces if p.kind == "top" and p.hangs != "apron"]
    for p in tops:
        wall = unary_union([LineString(s.points(0.05)) for s in p.wall_lines]) if p.wall_lines else None
        for k, sd in enumerate(p.sides):
            if sd.color != "red" or sd.sits or sd.inner or sd.name == FLOOR:             # R9: a splash stands on the counter there, no wall
                continue
            if wall_step(p, k):
                rows.append(dict(piece=p, side=sd, length=sd.chord, cover=0.0, ok_share=0.0, gap=None, splash=None, marks=[],
                                 step=True, fine=None))
                continue
            pts = resample(sd.path(), 0.25)
            ds = [wall.distance(Point(q)) for q in pts] if wall is not None else []
            near = sorted(d for d in ds if d <= 0.25)
            cover = len(near) / len(pts) if pts and ds else 0.0
            if cover < 0.05:
                near, cover = [], 0.0
            ok = sum(1 for d in near if fine_gap(d)) / len(near) if near else 0.0
            row = dict(piece=p, side=sd, length=sd.chord, cover=cover, ok_share=ok,
                       gap=(near[0], near[len(near) // 2], near[-1]) if near else None, splash=None, marks=[], step=False)
            out = far_wall(sd, blacks) if not near and blacks else None
            if out:                              # the wall runs further out (Task 71): the gap along the stretches it runs beside
                line = unary_union([LineString(x.points(0.05)) for x in out[0]])
                u = sd.direction
                far = sorted(line.distance(Point(q)) for q in pts if any(a - 1e-6 <= dot(sub(q, sd.p0), u) <= b + 1e-6 for a, b in out[1]))
                if far:
                    row.update(gap=(far[0], far[len(far) // 2], far[-1]), cover=out[2], far=out[0])
            # the splash that stands on this edge, if it runs the whole edge: how long is it compared with the edge?
            for sp in (x for x in pieces if x.kind == "splash" and not x.hangs and getattr(x, "belongs_to", None) is p):
                b, t = sp.bbox, p.bbox
                where = ("back" if b[1] >= t[3] - 1 else "front") if sp.horizontal else ("right end" if b[0] >= t[2] - 1 else "left end")
                if where == sd.name:
                    L = max(s.length for s in sp.sides)
                    if abs(L - row["length"]) < 0.25:
                        row["splash"] = (L, L - row["length"])
            # a black mark that touches this red edge: how far is its end from the edge?
            for m in p.marks:
                d = min(sd.line.distance(Point(m.p0)), sd.line.distance(Point(m.p1)))
                if d <= 0.03:
                    row["marks"].append((m, d))
            rows.append(row)
    return rows


def fine_gap(mid):
    """The installation gap as it is written (to 1/32"), when that is from 1/16" to 1/8" (R4); else None."""
    gap = round32(mid)
    return gap if INSTALL_GAPS[0] <= gap <= INSTALL_GAPS[1] else None


def short_wall(length):
    """Whether a wall is a step too short for a question of its own beside a longer one (R4): under SHORT_WALL, as it is written."""
    return round16(length) < SHORT_WALL


def gap_text(mid):
    """One number for an installation gap everywhere, to the nearest 1/32" (0.080 and 0.100 are '3/32"'); 'none' when the red
    line is on the black one. Decimals only in the report's lines."""
    return inch(mid, 32) if mid >= NO_GAP else "none"


def sizes_text(sizes):
    """'1/16" and 3/32"': installation gaps from small to large, each once."""
    return _and([gap_text(z) for z in sorted(set(sizes))])


def join_names(names):
    """['left edge', 'bottom edge'] -> 'left and bottom edges'; ['bottom edge', 'bottom edge'] -> 'bottom edges';
    ['back', 'left end'] -> 'back and left end'."""
    many = len(names) > 1
    names = list(dict.fromkeys(names))
    if many and all(n.endswith(" edge") for n in names):
        return _and([n[:-5] for n in names]) + " edges"
    return _and(names)


def _and(words):
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def on_edges(names):
    """'on the back and left end', 'on the bottom edges'."""
    return f"on the {join_names(names)}"


FINE_GAPS = "1/16\" to 1/8\""
ONLY_RED = "no black line on {walls}. Installation gap added: 1/16\", 1/8\" or none?"
ASK_GAP = "Added: 1/16\", 1/8\" or none?"                  # the same on a picture's card, under the name "Installation gap"


def rule_gaps(pieces, gaps, findings):
    """R4, each wall by itself. The red line 1/16" to 1/8" inside its black wall line, as written (fine_gap), is fine: INFO, the
    size at that wall on the picture and in the email's row (the shop, 2026-12-07: "it is not a warning but agent must just
    mention it and reflect on the drawing"; 2026-12-23: every size between the two). A wall line along part of the edge is
    fine too, with the gap where it runs (2026-12-12: only a line not closed at the overhang matters; the templater leaves
    black lines open). Another size, none at all, or a wall line further out: WARNING.
    Only a red line, no wall line: a WARNING for each wall (the shop, 2026-12-23: "if there is no black line but only red then
    it must be a warning (not ctirical) asking if 1/16 or 1/8 or any gap was added", and "should be a separate note about
    installation gap for right wall"), never lowered by the AI review; one under SHORT_WALL goes with the longer one beside it.
    The cover and the gap are measured along the red edge as drawn, its lines and arcs (measure_gaps)."""
    for p in {id(g["piece"]): g["piece"] for g in gaps}.values():
        mine = [g for g in gaps if g["piece"] is p and not g.get("step")]     # a short step at a wall end: not judged
        none = [g for g in mine if g["cover"] == 0]
        fine = []
        for g in mine:
            g["fine"] = None
            if g["cover"] == 0:
                continue
            sd, (least, gap, most) = g["side"], g["gap"]
            name = side_tag(sd, 4).capitalize()
            if g.get("far"):                     # the wall line runs further out (Task 71): asked, with the number
                size, where = inch(gap), "wall on the " + sd.name.removesuffix(" edge").removesuffix(" end").removesuffix(" side")
                findings.append(Finding("R4", "WARNING", p.label, f"{size} to the {where}: on purpose?", [
                    f"{name}: the black wall line runs {size} ({least:.3f} to {most:.3f}) outside the red line"
                    + (f", along {g['cover']:.0%} of the edge" if g["cover"] < 0.9 else "") + f". An installation gap is {FINE_GAPS}."]
                    + ([f"It is about the thickness of a stone splash ({inch(ON_WALL['stone'])}): room for the splash on that wall?"]
                       if abs(gap - ON_WALL["stone"]) <= 1 / 8 else [])
                    + [f"Ask {TEMPLATER}: {size} to the {where}: on purpose?"], at=sd.middle,
                    email=mail("Installation gap", f"**{size}** to the wall: on purpose?", sd.name)))
            elif gap < NO_GAP:
                findings.append(Finding("R4", "WARNING", p.label, f"no installation gap {on_edges([sd.name])}: the red line is on the black wall line", [
                    f"{name}: the red line sits {gap:.3f} in from the black wall line (from {least:.3f} to {most:.3f}): no room to set the "
                    f"stone. An installation gap is {FINE_GAPS}.",
                    f"Ask {TEMPLATER}: was an installation gap added there?"], at=sd.middle,
                    email=mail("Installation gap", f"**none**: red on the black line · should be {FINE_GAPS}", sd.name)))
            elif fine_gap(gap) is None:
                findings.append(Finding("R4", "WARNING", p.label, f"installation gap {on_edges([sd.name])} is {gap_text(gap)}, should be {FINE_GAPS}", [
                    f"{name}: along most of the edge the red line sits {gap:.3f} in inside the black wall line (from {least:.3f} to "
                    f"{most:.3f}; {g['ok_share']:.0%} of it {FINE_GAPS})."], at=sd.middle,
                    email=mail("Installation gap", f"**{gap_text(gap)}** · should be {FINE_GAPS}", sd.name)))
            else:
                g["fine"] = fine_gap(gap)
                fine.append(g)
        if fine:
            title = "; ".join(f"{gap_text(z)} {on_edges([g['side'].name for g in fine if g['fine'] == z])}" for z in sorted({g["fine"] for g in fine}))
            findings.append(Finding("R4", "INFO", p.label, f"installation gap: {title}", [
                f"{side_tag(g['side'], 4).capitalize()}: {gap_text(g['fine'])} ({g['gap'][1]:.3f}; from {g['gap'][0]:.3f} to {g['gap'][2]:.3f}) "
                f"inside the black wall line. {FINE_GAPS} is fine."
                + (f" The wall line runs along {g['cover']:.0%} of the edge; the rest is not flagged (the shop, 2026-12-12)."
                   if g["cover"] < 0.9 else "") for g in fine], at=fine[0]["side"].middle))
        asked = [g for g in none if not short_wall(g["length"])] or sorted(none, key=lambda g: -g["length"])[:1]
        steps = [g for g in none if g not in asked]
        for g in asked:
            sd = g["side"]
            lines = [f"No black wall line outside the {side_tag(sd, 4)}. Either the installation gap was added and the black line "
                     f"deleted, or the black line was turned red with no installation gap. Ask {TEMPLATER} which."]
            if g is asked[0] and steps:
                lines.append(f"No black wall line either, each under {inch(SHORT_WALL)}: {', '.join(side_tag(s['side'], 4) for s in steps)}.")
            if g["splash"]:
                lines.append(f"Hint: the splash on the {sd.name} is {g['splash'][0]:.3f} in, the red edge {g['length']:.3f} in "
                             f"({g['splash'][1]:+.3f}). Where the installation gap is drawn the splash follows the wall and is about 1/16 longer.")
            for m, d in g["marks"]:
                lines.append(f"Hint: a black mark ({inch(m.length, 16)} long) ends {d:.3f} in from the {sd.name}, i.e. on the red line itself. "
                             "If black is the wall as measured, there is no 1/16 between wall and red line at that spot.")
            findings.append(Finding("R4", "WARNING", p.label, f"only a red line {on_edges([sd.name])}, no black wall line: was an "
                                    "installation gap added, 1/16\" or 1/8\"?", lines, at=sd.middle,
                                    email=mail("Installation gap", f"no black line. {ASK_GAP}", sd.name, many=ONLY_RED, asks="gap")))


# ----------------------------------------------------------------------------
# R5 - polish map: where polish runs, where it stops, how much there is
# ----------------------------------------------------------------------------
def polish_map(piece):
    """Walk the outline once and describe its finish: runs of one colour, what each is made of, and every polish stop."""
    segs = list(piece.segs)
    n = len(segs)
    start = next((i for i in range(n) if segs[i].color != segs[i - 1].color), 0)       # begin where the colour changes
    segs = segs[start:] + segs[:start]
    runs = []
    for s in segs:
        if runs and runs[-1]["color"] == s.color:
            runs[-1]["segs"].append(s)
        else:
            runs.append(dict(color=s.color, segs=[s]))
    for r in runs:
        r["length"] = sum(s.length for s in r["segs"])
        parts, cur = [], None
        for s in r["segs"]:                                   # straight stretches and corner radii, in order
            if s.is_corner:
                parts.append(dict(kind="radius", r=s.r, length=s.length))
                cur = None
            else:
                d = unit(sub(s.p1, s.p0))
                if cur and angle_between(cur["dir"], d) < 10:
                    cur["length"] += s.length
                    cur["dir"] = d
                    cur["end"] = s.p1
                else:
                    cur = dict(kind="straight", length=s.length, dir=d, start=s.p0, end=s.p1)
                    parts.append(cur)
        r["parts"] = parts
        r["start"], r["end"] = r["segs"][0].p0, r["segs"][-1].p1
    totals = {}
    for r in runs:
        totals[r["color"]] = totals.get(r["color"], 0.0) + r["length"]
    # polish stops: every place a polished run meets an unfinished one
    stops = []
    m = len(runs)
    for i, r in enumerate(runs):
        nxt = runs[(i + 1) % m]
        if m < 2 or (r["color"] in POLISHED) == (nxt["color"] in POLISHED):
            continue
        a, b = r["segs"][-1], nxt["segs"][0]
        pt = a.p1
        da, db = unit(sub(a.p1, a.p0)), unit(sub(b.p1, b.p0))
        mid_edge = (not a.is_corner) and (not b.is_corner) and angle_between(da, db) < 10
        pol, raw = (r, nxt) if r["color"] in POLISHED else (nxt, r)
        stop = dict(point=pt, mid_edge=mid_edge, polished=pol, unfinished=raw)
        if mid_edge:
            # how far the polish runs along this edge before the corner, and how far that is from the next polished edge
            pparts = pol["parts"] if pol is nxt else pol["parts"][::-1]
            stop["straight"] = pparts[0]["length"] if pparts and pparts[0]["kind"] == "straight" else 0.0
            stop["radius"] = pparts[1]["r"] if len(pparts) > 1 and pparts[1]["kind"] == "radius" else None
            nxt_straight = next((q for q in pparts[1:] if q["kind"] == "straight"), None)
            if nxt_straight:                         # square distance to the LINE of the next polished edge, not to its end point
                a0, a1 = nxt_straight["start"], nxt_straight["end"]
                ua = unit(sub(a1, a0))
                stop["from_next_edge"] = abs(dot(sub(pt, a0), (-ua[1], ua[0])))
            else:
                stop["from_next_edge"] = None
            uparts = raw["parts"][::-1] if pol is nxt else raw["parts"]
            stop["unfinished_straight"] = uparts[0]["length"] if uparts else 0.0
        stop["marked"] = any(min(dist(mk.p0, pt), dist(mk.p1, pt)) <= 0.03 for mk in piece.marks)
        stops.append(stop)
    return dict(runs=runs, totals=totals, stops=stops)


RETURN_MATCH = 0.25        # in, a black return this close in depth to a polished one on the same top is probably the same
WALL_END_MARK = 0.25       # in, a black line ending this close to where the wall ends marks it


def polish_returns(piece, data, yellow=False):
    """Polish where the wall ends (shop rule, 2026-11-30). On one straight edge of a top, the outline changes from red
    to green or yellow part-way: from that point to the corner, and round it, the edge is polished. The same with black
    in place of green (a black return): a black stretch that closes the outline, carries straight on from a red edge and
    leads into a polished corner or edge; it may be a return left uncoloured.
    yellow: also where yellow turns green, how long the green is from there (the shop, 2026-12-26: "if yellow turn green"); not on a fireplace (R8).

    One dict per return: piece, side, onto (the straight edge the polish wraps onto), color, straight (the polished,
    or black, straight length), corner ({"radius": r}, "square", "black" or None), corner_r, depth (square distance from
    where the wall ends to the line of `onto`, or None), after (the color before it), red (the length of that side), wall_end_mark, point, black."""
    if piece.kind != "top" or len(piece.segs) < 3:
        return []
    segs, n = piece.segs, len(piece.segs)
    side_of = {s.handle: sd for sd in piece.sides for s in sd.segs}
    bridged = {s.handle for path in data.get("bridged", []) for s in path}
    ends = [q for s in data["segs"] if s.layer == OUTLINE_LAYER and s.color == "black" and s.kind == "LINE"
            and s.handle not in bridged for q in (s.p0, s.p1)]

    def straightish(s):           # a line, or a wall drawn as a very flat arc
        return s.kind == "LINE" or (s.kind == "ARC" and s.r > CORNER_MAX_RADIUS)

    def corner_arc(s):
        return s.kind == "ARC" and s.r <= CORNER_MAX_RADIUS

    out = []
    for j, red in enumerate(segs):
        if red.color not in ("red", "yellow" if yellow else "red") or not straightish(red):
            continue
        for step in (1, -1):
            def turn(a, b):       # degrees the edge turns from seg index a to the next one b, walking away from the wall
                x, y = (a, b) if step == 1 else (b, a)
                return angle_between(segs[x].tangent(True), segs[y].tangent(False))

            def ahead(i):
                return (i + step) % n

            fi = ahead(j)
            first = segs[fi]
            black = first.color == "black" and first.handle in bridged
            if not straightish(first) or not (first.color in POLISHED or black) or turn(j, fi) >= 10:
                continue
            if red.color == "yellow" and first.color != "green":
                continue
            pt = first.p0 if step == 1 else first.p1      # where the polish (or black) begins
            stretch, prev, k = [], j, fi
            while k != j and segs[k].color == first.color and straightish(segs[k]) and turn(prev, k) < 10:
                stretch.append(segs[k])
                prev, k = k, ahead(k)
            nxt = segs[k]
            corner, corner_r, oi, used = None, None, None, list(stretch)
            if corner_arc(nxt) and nxt.color not in ("red", OPEN, SEAM):
                corner_r = nxt.r
                corner = "black" if nxt.color == "black" else {"radius": nxt.r}
                used.append(nxt)
                if straightish(segs[ahead(k)]) and segs[ahead(k)].color not in ("red", OPEN, SEAM):
                    oi = ahead(k)
            elif straightish(nxt) and nxt.color not in ("red", OPEN, SEAM) and turn(prev, k) >= 10:
                corner, corner_r, oi = "square", 0.0, k
            onto = segs[oi] if oi is not None else None
            if black and (onto is None or onto.color not in POLISHED):
                continue                       # black that does not lead into polish: not a return (R0 asks about it)
            depth = None
            if onto is not None:               # the line of the whole straight edge the polish wraps onto
                last, o = oi, ahead(oi)
                while o != j and segs[o].color == onto.color and straightish(segs[o]) and turn(last, o) < 10:
                    last, o = o, ahead(o)
                a, b = (onto.p0, segs[last].p1) if step == 1 else (onto.p1, segs[last].p0)
                u = unit(sub(b, a))
                depth = abs(dot(sub(pt, a), (-u[1], u[0])))
            out.append(dict(piece=piece.label, side=side_of[red.handle].name, onto=side_of[onto.handle].name if onto else None,
                            color=first.color, straight=sum(s.length for s in stretch), corner=corner, corner_r=corner_r, depth=depth,
                            after=red.color, red=side_of[red.handle].length,
                            wall_end_mark=any(dist(q, pt) <= WALL_END_MARK for q in ends),
                            point=pt, black=black, match=None, match_depth=None, _handles={s.handle for s in used}, _piece=piece,
                            _before={s.handle for s in side_of[red.handle].segs} if red.color == "yellow" else set()))
    for b in (r for r in out if r["black"] and r["depth"] is not None):
        near = [r for r in out if not r["black"] and r["depth"] is not None and abs(r["depth"] - b["depth"]) <= RETURN_MATCH]
        if near:
            m = min(near, key=lambda r: abs(r["depth"] - b["depth"]))
            b["match"], b["match_depth"] = where_return(m), m["depth"]
    return out


BARE_LEAST = 0.5           # in, R5: less than this past the upper cabinet's line is how the line was drawn
BARE_ABOVE = 0.6           # in: the upper cabinet's line is no further above the splash's top edge than this


def bare_tops(pieces, data):
    """R5: the bit of a tall splash's top edge past the upper cabinet that is red, at a corner whose other side is polished: [dict(piece, side, length,
    way (-1 left, 1 right), end ("left end", "opening"), at (its middle), ends (where the cabinet ends, the corner), cabinet (the black line), down (the
    polished side there))]. The black line over the top edge is the bottom of the upper cabinet: past it nothing covers the edge. An edge with no black
    line at all is R4's."""
    lines = [s for s in data["segs"] if s.layer == OUTLINE_LAYER and s.color == "black" and s.kind == "LINE" and s.length > BARE_LEAST]
    out = []
    for p in (p for p in pieces if p.tall):
        for i, sd in enumerate(p.sides):
            if sd.color != "red" or sd.normal[1] < 0.9 or round16(sd.chord) < BARE_LEAST:
                continue
            for end, other, step in ((sd.p0, sd.p1, -1), (sd.p1, sd.p0, 1)):
                k = (i + step) % len(p.sides)        # the side it turns into there, past the corner's own radius
                if corner_bit(p.sides, k) and p.sides[k].color in POLISHED and abs(dot(p.sides[k].direction, sd.direction)) < 0.94:
                    k = (k + step) % len(p.sides)
                down = p.sides[k]
                if down.color not in POLISHED or abs(down.normal[0]) < 0.7 or min(down.p0[1], down.p1[1]) >= end[1] - 1.0:
                    continue                         # the corner is not at a polished end
                u, over = unit(sub(other, end)), []
                for s in lines:                      # where, from the corner, each black line over this edge begins
                    a, b = sorted((dot(sub(q, end), u), dot(sub(q, end), sd.normal)) for q in (s.p0, s.p1))
                    if abs(b[1] - a[1]) < 0.06 * (b[0] - a[0]) and -0.1 <= a[1] <= BARE_ABOVE and b[0] > BARE_LEAST and a[0] < sd.chord:
                        over.append((max(a[0], 0.0), s))
                bare, line = min(over, key=lambda x: x[0]) if over else (0.0, None)
                if round16(bare) >= BARE_LEAST:
                    q = (end[0] + u[0] * bare, end[1] + u[1] * bare)
                    way, edge = ("right", p.bbox[2]) if u[0] < 0 else ("left", p.bbox[0])
                    where = "opening" if abs(end[0] - edge) > 1.0 else f"{way} {'side' if p.part else 'end'}"
                    out.append(dict(piece=p, side=sd, length=bare, way=1 if u[0] < 0 else -1, end=where, at=((end[0] + q[0]) / 2, (end[1] + q[1]) / 2),
                                    ends=(q, end), cabinet=line, down=down))
    return out


def rule_bare_tops(bare, findings):
    """R5 (the shop, 2026-12-26, on a top edge that is red past the upper cabinet, where people see it: "Yes, it must be a critical warning with a separate
    zoomed in pic")."""
    for r in bare:
        size = inch(r["length"])
        findings.append(Finding("R5", "CRITICAL", r["piece"].label, f"top edge not polished past the upper cabinet: {size} at the {r['end']}", [
            f"The black line, the bottom of the upper cabinet, ends {r['length']:.3f} before the {r['end']}, and the side there is polished. Nothing covers that "
            f"bit of the top edge, and it is drawn red. Ask {TEMPLATER}: polish it too?"], at=r["at"],
            beside=(f"{size} red, polish ?", f"{size} red,\npolish ?"),
            email=mail("Polish", f"top edge, {'at the ' * (r['end'] == 'opening')}{r['end']}: the last **{size}** past the upper cabinet is red. Nothing covers it: "
                                 "polish it too?", asks="bare")))


def where_return(r):
    return f"{r['side']}, at the {r['onto']}" if r["onto"] else r["side"]


def return_line(r):
    """One line of the 'polish where the wall ends' note (polished returns)."""
    word = "polish" if r["color"] == "green" else "flat polish"
    c = r["corner"]
    if isinstance(c, dict) or c == "square":
        made = f"{inch(r['straight'])} straight + {inch(c['radius'])} radius corner" if isinstance(c, dict) else f"{inch(r['straight'])} straight, square corner"
        txt = f"{word} {inch(r['depth'])} ({r['depth']:.3f}), made of {made}."
    elif c == "black":
        txt = (f"{word} {inch(r['straight'])} ({r['straight']:.3f}) straight; the {inch(r['corner_r'])} radius corner after it is drawn black"
               + (f", {inch(r['depth'])} ({r['depth']:.3f}) to the {r['onto']} if that corner is polished too" if r["depth"] is not None else "") + ".")
    else:
        txt = f"{word} {inch(r['straight'])} ({r['straight']:.3f}) straight, with red {'past' if r['after'] == 'yellow' else 'on both sides of'} it."
    if r["after"] == "yellow":
        return f"{where_return(r)[0].upper() + where_return(r)[1:]}: {txt} The yellow runs {inch(r['red'])} before that."
    return (f"{where_return(r)[0].upper() + where_return(r)[1:]}: {txt} The wall (red) runs {inch(r['red'])} before that."
            + (" A black line ends at that point, marking the wall end." if r["wall_end_mark"] else ""))


def black_return_line(r):
    c = r["corner"]
    if c == "black":
        what = f"{inch(r['straight'])} straight and the {inch(r['corner_r'])} radius corner after it are drawn black"
    elif isinstance(c, dict):
        what = f"{inch(r['straight'])} straight is drawn black (the {inch(c['radius'])} radius corner after it is polished)"
    else:
        what = f"{inch(r['straight'])} straight is drawn black, square corner"
    return (f"{where_return(r)[0].upper() + where_return(r)[1:]}: {what}, carrying on from the red wall edge into the polished {r['onto']}. "
            f"If it is polished: polish {inch(r['depth'])} ({r['depth']:.3f})."
            + (f" Likely the same as the {r['match']}, which is polished {inch(r['match_depth'])} ({r['match_depth']:.3f})." if r["match"] else "")
            + f" The wall (red) runs {inch(r['red'])} before it. Ask {TEMPLATER} whether it is polished.")


def rule_polish(data, pieces, findings, returns=(), fireplace=False, profile=None):
    """R5. On a fireplace job (R8) yellow on the hearth is the flat edge, its green the eased and polished edge unless the
    templater names a profile (Task 47), and a loop drawn inside is the opening."""
    named = profile is not None and profile.get("name") and profile.get("source")
    maps, job_total, cut_total = [], 0.0, 0.0
    for p in pieces:
        mine = [r for r in returns if r["_piece"] is p]
        for after, title in (("red", "polish where the wall ends"), ("yellow", "polish where yellow turns green")):
            some = [r for r in mine if not r["black"] and r["after"] == after]
            if some:
                findings.append(Finding("R5", "NOTE", p.label, title, [return_line(r) for r in some], at=some[0]["point"]))
        for r in (x for x in mine if x["black"]):
            # a WARNING since Task 60 (the shop, 2026-12-16: "this type of note ... must be classified as a regualr
            # warnings (Yellow color)"); the words still ask the templater
            findings.append(Finding("R5", "WARNING", p.label, "part of an edge past the wall end is drawn black", [black_return_line(r)],
                                    at=r["point"], email=mail("Polish", (f"**{inch(r['depth'])}** " if r["depth"] is not None else "")
                                                              + "drawn black: polished?", r["side"])))
        pm = polish_map(p)
        pm["piece"] = p
        maps.append(pm)
        pol = sum(v for c, v in pm["totals"].items() if c in POLISHED)
        job_total += pol
        cuts = sum(s.length for s in cut_lines(data, p)) if p.kind == "top" else 0.0
        cut_total += cuts
        pm["polished"], pm["cutouts"] = pol, cuts
        lines = []
        for r in pm["runs"]:
            if r["color"] not in POLISHED:
                continue
            if fireplace and p.fp != "hearth":         # a surround, a mantel: plain polish (R8, 2026-12-11)
                what = "polish"
            elif fireplace:
                what = (profile_text(profile, short=True) if named else "eased and polished") if r["color"] == "green" else "flat edge"
            else:
                what = "eased and polished" if r["color"] == "green" else "flat polished"
            made = " + ".join(f"{inch(q['length'])} straight" if q["kind"] == "straight" else f"{inch(q['r'], 16)} radius corner" for q in r["parts"])
            lines.append(f"{r['color'].capitalize()} ({what}): {inch(r['length'])} = {r['length']:.2f} in, made of {made}.")
        if cuts and fireplace:
            lines.append(f"Opening drawn inside this piece: {inch(cuts)} of {profile_text(profile, short=True) if p.fp == 'hearth' and named else 'polish'} round it "
                         f"({cuts:.2f} in), not counted in the edge total.")
        elif cuts:
            lines.append(f"Sink cut-out drawn on this top: {inch(cuts)} of polished cut line ({cuts:.2f} in), not counted in the edge total.")
        red = pm["totals"].get("red", 0.0)
        lines.append(f"Unfinished (red): {inch(red)}.")
        lines += [f"Open {inch(g['length'], 32)} at the {g['end']['end']} of the {g['end']['edge']}: asked (R0), not counted."
                  for g in data.get("gaps", []) if g.get("end") and g["piece"] is p]
        findings.append(Finding("R5", "INFO", p.label, f"polish: {inch(pol)} of edge = {feet(pol)}", lines, at=centre(p)))
    return dict(maps=maps, total=job_total, cutouts=cut_total)


# ----------------------------------------------------------------------------
# R8 - fireplace jobs: the flat edge (yellow) and the bevel (green). The shop (2026-12-09): "yellow line transits into
# green. That means yellow is flat edge and green is bevel edge. We need to measure how much of flat edge it is"
# ----------------------------------------------------------------------------
FIREPLACE_PIECES = ("hearth", "mantel", "surround", "firebox", "fireplace")   # what a piece is called, from the area name
FP_NAMED = ("hearth", "surround", "mantel")      # what a fireplace piece can be (fireplace_kinds)
FP_LABEL_NEAR = 3.0                              # in, the drawing's own word for a piece stands inside it or this close


# R8 (Task 47, the shop, 2026-12-15: "Agent should not treat hearth with bevel edge by default. Green line is eased edge
# by default unless [the templater] mentioned something different"): a profile only where the templater names one
PROFILE_WORDS = re.compile(r"\b(bevel(?:l?ed|l?ing|s)?|bull[\s-]?nosed?|ogee|du[\s-]?pont|coved?|chamfer(?:ed|s)?|mit(?:er|re)(?:ed|d|s)?)\b", re.I)
PROFILE_OPEN = re.compile(r"\b(?:await\w*|pending|to be (?:confirmed|decided)|tb[cd]|not (?:yet )?(?:confirmed|decided|sure)|"
                          r"unconfirmed|waiting|maybe|possibly|might)\b|\?", re.I)
PROFILE_SIZE = re.compile(r"(\d+\s+\d+/\d+|\d+/\d+|\d*\.\d+|\d+)\s*(?:\"|''|in(?:ch(?:es)?)?\b)?", re.I)
PROFILE_EASED = re.compile(r"\beased?\b", re.I)      # no profile: the polish that green is anyway
PROFILE_NAMES = (("bevel", "bevel"), ("bull", "bullnose"), ("ogee", "ogee"), ("du", "dupont"), ("cove", "cove"), ("chamfer", "chamfer"),
                 ("mit", "mitered"))
PROFILE_SOURCES = {"note": "note on the drawing", "email": "email", "subject": "email subject"}


def _profile_size(sent, m):
    """The size given with a profile word ('3/8 bevel', 'bevel 3/8', '3/8 in bevel'), in inches, or None."""
    best = None
    for s in PROFILE_SIZE.finditer(sent):
        gap = m.start() - s.end() if s.end() <= m.start() else s.start() - m.end()
        if 0 <= gap <= 8 and (best is None or gap < best[0]):
            best = (gap, s.group(1))
    if best is None:
        return None
    try:
        v = float(sum(Fraction(x) for x in best[1].split()))
    except (ValueError, ZeroDivisionError):
        return None
    return v if 0 < v <= 2.0 else None                   # a profile is small: a bigger number is something else's


def hearth_profile(data, subject=None, email_text=None):
    """R8 (Task 47): the edge profile the templater names for a hearth, or None (its green edge is then the eased,
    polished edge, as green is everywhere). Where he may name one, in this order: a note on the drawing, the email's
    text, its subject. A profile word counts as a whole word (bevel, bullnose, ogee, dupont, cove, chamfer, mitered, and
    their usual spellings), with its size when given; his words, word for word, go with it. A sentence that leaves it
    open ("awaiting confirmation", "TBD", a question) makes it open: a CHECK with his words, never a ✓. What he writes later in the thread
    settles it, whatever he wrote or drew before: "Just confirmed: they want eased edge" (Task 86).
    Returns dict(name, size, source, quote, open, open_source, open_quote): name None when only open words name one."""
    def sentences(text):
        return [x for x in re.split(r"(?<=[.!?])\s+|\n+", text or "") if x.strip()]
    sources = [("note", t.get("plain") or t["text"]) for t in data.get("texts", [])] + [("email", email_text or ""), ("subject", subject or "")]
    found = opened = None
    for words in newest_first(email_text)[:-1]:
        about = [x for x in sentences(words) if PROFILE_WORDS.search(x) or PROFILE_EASED.search(x)]
        if about and not any(PROFILE_OPEN.search(x) or PROFILE_WORDS.search(x) and PROFILE_EASED.search(x) for x in about):
            m = PROFILE_WORDS.search(about[-1])
            return dict(name=_profile_name(m.group(1)), size=_profile_size(about[-1], m), source="email", quote=" ".join(about[-1].split()),
                        open=False, open_source=None, open_quote=None, open_name=None) if m else None
        if about:                                            # left open once more
            break
    for src, text in sources:
        for sent in sentences(text):
            m = PROFILE_WORDS.search(sent)
            if not m:
                continue
            q = " ".join(sent.split())
            if PROFILE_OPEN.search(sent):
                opened = opened or dict(source=src, quote=q, name=_profile_name(m.group(1)))
            elif found is None:
                found = dict(name=_profile_name(m.group(1)), size=_profile_size(sent, m), source=src, quote=q)
    if found is None and opened is None:
        return None
    out = dict(found or dict(name=None, size=None, source=None, quote=None))
    out.update(open=opened is not None, open_source=opened["source"] if opened else None, open_quote=opened["quote"] if opened else None,
               open_name=opened["name"] if opened else None)
    return out


def _profile_name(word):
    low = word.lower()
    return next(name for start, name in PROFILE_NAMES if low.startswith(start))


def profile_text(prof, whose=None, short=False):
    """'3/8" bevel' (short) or 'bevel 3/8" (Pat's note on the drawing: "bevel 3/8 - green area only")'."""
    size = f'{inch(prof["size"])} ' if prof.get("size") else ""
    if short:
        return f"{size}{prof['name']}"
    who = whose or whose_words()
    return f'{prof["name"]}{" " + inch(prof["size"]) if prof.get("size") else ""} ({who} {PROFILE_SOURCES[prof["source"]]}: "{prof["quote"]}")'


def fireplace_kinds(data, pieces, job, subject=None, email_text=None):
    """R8 (the shop, 2026-12-11: "Edge profile like bevel for example are only done for hearth and never for surrounds"):
    what each piece of a fireplace job is, p.fp, and how that was told, p.fp_how. In this order: a file named for the
    hearth, the surround or the mantel holds that; the drawing's own word inside the piece or FP_LABEL_NEAR from it; the
    upside-down U (or a piece with the opening drawn inside it) is the surround; the only other piece is the hearth when
    the email names one; any other piece is taken as the hearth."""
    area = (job.get("area") or "").lower()
    word = next((w for w in FP_NAMED if re.search(rf"\b{w}", area)), None)
    said = [(t, m.group(1)) for t in data.get("texts", [])
            for m in [re.search(r"\b(hearth|surround|mantel)s?\b", (t.get("plain") or t["text"]).lower())] if m]
    shaped = {id(p) for p in pieces if surround_shape(p) or p.inner_loops}
    others = [p for p in pieces if id(p) not in shaped]
    email = re.search(r"\bhearths?\b", f"{subject or ''} {email_text or ''}".lower())
    for p in pieces:
        near = [w for t, w in said if p.poly.distance(Point(t["p"])) <= FP_LABEL_NEAR]
        if word:
            p.fp, p.fp_how = word, f"the file is named for the {word}"
        elif len(set(near)) == 1:
            p.fp, p.fp_how = near[0], f"the drawing calls it the {near[0]}"
        elif id(p) in shaped:
            p.fp, p.fp_how = "surround", ("the opening is drawn inside it" if p.inner_loops
                                          else "it is shaped like a surround, an upside-down U round the opening")
        elif email and len(others) == 1:
            p.fp, p.fp_how = "hearth", "the email names the hearth, and it is the only piece that is not a surround"
        else:
            p.fp, p.fp_how = "hearth", "taken as the hearth: it is not shaped like a surround, and nothing names it"


def fireplace_names(piece, surround):
    """Edge names on a fireplace piece, {id(side): name}, and the direction to the right as seen from the front.
    A piece against a wall or the firebox (red) is named from it: back, front, left end, right end. A surround, or a
    piece with no red edge, keeps the names it has (as drawn on the sheet, or front / back / ends for a rectangle)."""
    names = {id(sd): sd.name for sd in piece.sides}
    reds = [sd for sd in piece.sides if sd.color == "red"]
    nb = (sum(sd.normal[0] * sd.chord for sd in reds), sum(sd.normal[1] * sd.chord for sd in reds))
    if surround or not reds or math.hypot(*nb) < 0.5 * sum(sd.chord for sd in reds):
        return names, (1.0, 0.0)
    nb = unit(nb)                                 # towards the back
    right = (nb[1], -nb[0])                       # the right hand of someone at the front, facing the back
    for sd in piece.sides:
        c = dot(sd.normal, nb)
        names[id(sd)] = ("back" if c >= 0.7 else "front" if c <= -0.7
                         else "right end" if dot(sd.normal, right) > 0 else "left end")
    return names, right


def flat_text(flats):
    """The flat stretches in a few words: '1 1/2" at the back of each end', '2" on the front' ..."""
    groups = {}
    for f in flats:
        groups.setdefault((inch(f["length"]), f["corner"] if len(f["into"]) == 1 else None), []).append(f["edge"])
    out = []
    for (length, corner), edges in groups.items():
        if corner in ("back", "front") and sorted(edges) == ["left end", "right end"]:
            out.append(f"{length} at the {corner} of each end")
        elif corner in ("back", "front"):
            out.append(f"{length} at the {corner} of the {join_names(edges)}")
        elif corner:
            out.append(f"{length} on the {join_names(edges)}, next to the {corner}")
        else:
            out.append(f"{length} on the {join_names(edges)}")
    return ", ".join(out)


def fireplace_edges(data, pieces, job, profile=None):
    """R8: on the hearth yellow is the flat edge and green the eased, polished edge, as green is everywhere, unless the
    templater names a profile (Task 47: hearth_profile); on any other fireplace piece (a surround, a mantel) green is the
    plain polished edge (the shop, 2026-12-11), and so is yellow: no flat. One dict per piece: on the hearth every flat
    (yellow) stretch with where it is and how long; along one straight edge where flat turns into green, the flat length
    from the corner and the green after it, and the point (a tick on the picture); the green by edge. On a surround the
    polish outside and round the opening. The totals; `heading` and `short`, the post's line."""
    bridged = {s.handle for path in data.get("bridged", []) for s in path}
    ends = [q for s in data["segs"] if s.layer == OUTLINE_LAYER and s.color == "black" and s.kind == "LINE"
            and s.handle not in bridged for q in (s.p0, s.p1)]
    named = profile is not None and bool(profile.get("name")) and bool(profile.get("source"))

    def straight_on(a, b):                        # b carries straight on from a, meeting it at one point
        return dist(a.p1, b.p0) <= JOIN_TOL and angle_between(a.end_dir, b.start_dir) < 10
    out = []
    for p in pieces:
        sides, n = p.sides, len(p.sides)
        if n < 2:
            continue
        surround = surround_shape(p) or bool(p.inner_loops)
        hearth = p.fp == "hearth"
        names, right = fireplace_names(p, surround)
        flats, greens = [], []
        for i, sd in enumerate(sides if hearth else []):
            if sd.color == "green":
                greens.append(dict(edge=names[id(sd)], length=sd.length, side=sd))
            if sd.color != "yellow":
                continue
            prev, nxt = sides[i - 1], sides[(i + 1) % n]
            into, corner = [], None
            for nb, pt, on in ((prev, sd.p0, straight_on(prev, sd)), (nxt, sd.p1, straight_on(sd, nxt))):
                if on and nb.color == "green":
                    into.append(dict(green=nb.length, point=pt, marked=any(dist(q, pt) <= WALL_END_MARK for q in ends)))
                elif not on and nb is not sd:
                    corner = names[id(nb)]       # the edge round the corner from this one
            flats.append(dict(edge=names[id(sd)], length=sd.length, corner=corner, into=into, side=sd))
        greens.sort(key=lambda b: dot(b["side"].middle, right))      # left to right, as seen from the front
        inner = [s for lp in p.inner_loops for s in lp["segs"]]
        finish = ("green",) if hearth else POLISHED              # the green on the hearth, else every polished edge
        flat = sum((s.length for s in p.segs + inner if s.color == "yellow"), 0.0) if hearth else 0.0
        edged = sum((s.length for s in p.segs + inner if s.color in finish), 0.0)
        if surround:
            greens = []                           # a surround: outside and round the opening, below
        outside = opening = None
        if surround:
            if inner:
                opening = sum(s.length for s in inner if s.color in finish)
            else:                                 # the U: the finished edge off the piece's hull runs round the opening
                hull = p.poly.convex_hull.exterior
                opening = sum(s.length for s in p.segs if s.color in finish and hull.distance(Point(s.mid)) > 0.05)
            outside = edged - opening
        size = p.label.rsplit(" ", 1)[0]
        name = f"{p.fp.capitalize()} {size}"
        prof = hearth and named
        what = profile_text(profile, short=True) if prof else "polish (eased)" if hearth else "polish"
        flat_words = f"flat {flat_text(flats)}; " if hearth and flats else ""
        words = f"{what} {inch(edged)}" if edged > 1e-6 else f"no {what if prof else 'polished edge'}"
        said = f" ({profile_text(profile).split(' (', 1)[1]}" if prof else ""  # his words, and where they are
        long_ = bare = ""                         # where it is: with each edge's length, and without (the post, Task 76)
        if edged > 1e-6 and surround:
            long_ = bare = f" ({inch(outside)} outside, {inch(opening)} round the opening)"
        elif edged > 1e-6 and len(greens) > 1:
            long_, bare = " (" + ", ".join(f"{b['edge']} {inch(b['length'])}" for b in greens) + ")", f" ({_and([b['edge'] for b in greens])})"
        heading = ("Flat edge and " + (profile["name"] if prof else "polish")) if hearth and flats else \
                  ("Edge profile" if prof else "Polish")
        out.append(dict(piece=p.label, name=name, kind=p.fp, how=p.fp_how, hearth=hearth, flat=flat,
                        profiled=edged if prof else 0.0, eased=edged if hearth and not prof else 0.0,
                        polish=0.0 if prof else edged, outside=outside, opening=opening,
                        flats=flats, greens=greens, surround=surround, profile=profile if hearth and profile else None, _piece=p,
                        heading=heading,
                        short=f"{name}: {flat_words}{words}{long_}{said}", post=flat_words + words + bare + said))
    return out


def fireplace_how(job):
    if job.get("found") == "file name":
        return f"from the area name in the file name ('{job['area']}')"
    return FOUND.get(job.get("found"), "type not known")


def rule_fireplace(job, edges, findings, profile=None):
    """R8 findings: how the job was told to be a fireplace, and for every piece its flat edge and its green edge, the
    eased polish or the profile the templater names (information); a profile his words leave open: a CHECK (Task 47)."""
    findings.append(Finding("R8", "INFO", "job", f"fireplace job, {fireplace_how(job)}", [
        "On a fireplace job there are no radius checks (R6), no installation gap (R4) and no range opening (R7), and "
        "the overhang, wall and sink rules (R1-R3) are off. On a hearth yellow is the flat edge and green the eased, "
        "polished edge, as everywhere, unless the templater names an edge profile; on a surround or a mantel green is the "
        "plain polished edge (R8)."]))
    for fe in edges:
        lines = [f"{fe['name']}: {fe['how']}."]
        if not fe["hearth"]:
            pol = fe["polish"]
            if fe["surround"] and pol > 1e-6:
                lines.append(f"Polish outside {inch(fe['outside'])} ({fe['outside']:.3f}), round the opening "
                             f"{inch(fe['opening'])} ({fe['opening']:.3f}).")
            lines.append(f"In all: polish {inch(pol)} ({pol:.3f}). A {fe['kind']} gets no edge profile: no flat edge, no bevel.")
            findings.append(Finding("R8", "INFO", fe["piece"], f"polish {inch(pol)}" if pol > 1e-6 else "no polished edge", lines,
                                    at=centre(fe["_piece"])))
            continue
        prof = fe["profiled"] > 1e-6 or (fe["profile"] is not None and fe["profile"].get("name") and fe["profile"].get("source"))
        green = profile_text(fe["profile"], short=True) if prof else "polish (eased)"
        for f in fe["flats"]:
            head, L = f["edge"][0].upper() + f["edge"][1:], f"{inch(f['length'])} ({f['length']:.3f})"
            marks = " A black line marks the change." if any(x["marked"] for x in f["into"]) else ""
            if len(f["into"]) == 1:
                b = f["into"][0]["green"]
                at = f" from the corner at the {f['corner']}" if f["corner"] else ""
                lines.append(f"{head}: flat {L}{at}, then {green} {inch(b)} ({b:.3f}).{marks}")
            elif len(f["into"]) == 2:
                b0, b1 = (x["green"] for x in f["into"])
                lines.append(f"{head}: flat {L} between {green} {inch(b0)} ({b0:.3f}) and {green} {inch(b1)} ({b1:.3f}).{marks}")
            else:
                lines.append(f"{head}: flat {L}, the whole edge.")
        edged = fe["profiled"] if prof else fe["eased"]
        if fe["surround"] and edged > 1e-6:
            lines.append(f"{green[:1].upper() + green[1:]} outside {inch(fe['outside'])} ({fe['outside']:.3f}), round the opening "
                         f"{inch(fe['opening'])} ({fe['opening']:.3f}).")
        elif len(fe["greens"]) > 1:
            lines.append(f"{green[:1].upper() + green[1:]} by edge: "
                         + ", ".join(f"{b['edge']} {inch(b['length'])} ({b['length']:.3f})" for b in fe["greens"]) + ".")
        lines.append("In all: " + (f"flat {inch(fe['flat'])} ({fe['flat']:.3f}), " if fe["flat"] > 1e-6 else "")
                     + f"{green} {inch(edged)} ({edged:.3f}).")
        if prof:
            lines.append(f"The profile as {TEMPLATER} named it: {profile_text(fe['profile'])}.")
        title = (f"flat edge {inch(fe['flat'])}, " if fe["flat"] > 1e-6 else "") + f"{green} {inch(edged)}"
        findings.append(Finding("R8", "INFO", fe["piece"], title, lines, at=centre(fe["_piece"])))
        p = fe["profile"]
        if p is not None and p.get("open"):          # his words leave the profile open: asked, with his words
            src = PROFILE_SOURCES[p["open_source"]]
            ask = p["name"] or p.get("open_name") or "a profile"
            findings.append(Finding("R8", "CHECK", fe["piece"], f'edge profile left open: {whose_words()} {src}: "{p["open_quote"]}"', [
                f"{fe['name']}: the green edge, {inch(edged)}, is " + (f"shown as {profile_text(p)}" if prof else "read as the eased, polished edge")
                + f", but the {src} leaves the profile open. Ask: {ask}, or the plain eased edge?"], at=centre(fe["_piece"]),
                email=mail("Edge profile", f'"{_short_quote(p["open_quote"])}": **{ask}** or eased?')))


def whose_words():
    """The templater's name with 's when the deployment gives it (TEMPLATER_NAME), else "the templater's"."""
    return f"{TEMPLATER}'s" if TEMPLATER != "the templater" else "the templater's"


def _short_quote(q, n=60):
    q = " ".join(str(q).split())
    return q if len(q) <= n else q[: n - 1] + "…"


def fireplace_json(fe):
    def num(v):
        return None if v is None else round(v, 3)
    p = fe["profile"]
    return dict(piece=fe["piece"], name=fe["name"], kind=fe["kind"], told=fe["how"], flat=num(fe["flat"]),
                profiled=num(fe["profiled"]), eased=num(fe["eased"]), polish=num(fe["polish"]), outside=num(fe["outside"]),
                opening=num(fe["opening"]),
                profile=None if p is None else dict(name=p.get("name"), size=num(p.get("size")), source=p.get("source"), quote=p.get("quote"),
                                                    open=bool(p.get("open")), open_source=p.get("open_source"), open_quote=p.get("open_quote")),
                flats=[dict(edge=f["edge"], length=num(f["length"]), corner=f["corner"],
                            green_after=[num(x["green"]) for x in f["into"]]) for f in fe["flats"]],
                greens=[dict(edge=b["edge"], length=num(b["length"])) for b in fe["greens"]], heading=fe["heading"], short=fe["short"],
                post=fe["post"])


# ----------------------------------------------------------------------------
# R6 - corners: a corner cannot be square, outside or inside
# ----------------------------------------------------------------------------
def loop_corners(chain, ccw):
    """Every corner of a closed loop, in order of travel.
    A corner is either an arc that turns the edge (a radius) or a spot where the edge changes direction at a point (square).
    'convex' is as seen from inside the loop."""
    out, n = [], len(chain)
    for i, s in enumerate(chain):
        prev, nxt = chain[i - 1], chain[(i + 1) % n]
        if s.kind == "ARC" and s.sweep >= CORNER_MIN_TURN and s.r <= CORNER_MAX_RADIUS:
            out.append(dict(square=s.r < MIN_RADIUS, r=s.r, turn=s.sweep, angle=180.0 - s.sweep, at=s.mid, convex=(not s.flipped) == ccw,
                            before=prev, after=nxt, arc=s))
        t = signed_turn(s.tangent(True), nxt.tangent(False))
        if abs(t) >= CORNER_MIN_TURN:
            out.append(dict(square=True, r=0.0, turn=abs(t), angle=180.0 - abs(t), at=s.p1, convex=(t > 0) == ccw, before=s, after=nxt, arc=None))
    return out


def library_loops(data, p):
    """The cut-outs placed on a top from the library, each on its own layer: [(layer, its closed chain)]."""
    near = p.poly.buffer(0.1)
    out = []
    for layer in sorted(p.cutouts):
        segs = [s for s in data["segs"] if s.layer == layer and s.kind in ("LINE", "ARC") and s.color in OUTLINE_COLORS
                and near.contains(Point(s.mid))]
        out += [(layer, ch) for ch, ok in build_loops(segs) if ok and len(ch) >= 2]
    return out


def corner_asks(c):
    """R6, the one place that says it: what a square corner at this place is. 'flag': a radius is needed there (an
    inside corner, an outside corner between two polished edges, a corner of a polished cut-out); any other word: none
    is needed, and why. The CNC check reads the same answer from the template's facts (facts())."""
    a, b = c["before"].color, c["after"].color
    if c["where"] == "outline" and a == "red" and b == "red":
        # the shop (2026-12-07): "there should be never a radius when 2 red lines meet. It is unfinished, maybe wall or
        # panel to which counter adhere to." Inside or outside, any angle: a wall corner.
        return "wall"
    if c["where"] == "cut-out" and c.get("kind") in RED_CUTOUTS:
        # the shop (2026-12-09): "cook top cut out is always red lines (unpolished) so there should be never any
        # radiuses". Square: listed, never flagged.
        return "red cut-out"
    if c["stone"] == "inside" or c["where"] == "cut-out":
        # an inside corner cannot be square, whatever the finish; but where a yellow edge meets, a slide-in range goes
        # and square is right (the shop, 2026-12-11: "Never radiuses in the corners where yellow lines are")
        return "appliance edge" if "yellow" in (a, b) else "hair step" if c.get("hair") else "flag"
    if "yellow" in (a, b) and a in POLISHED and b in POLISHED:
        return "appliance edge"              # shop rule (2026-11-30): yellow is an appliance edge, the range sits against it
    if a in POLISHED and b in POLISHED:
        return "flag"                        # outside corner between two polished edges
    if "magenta" in (a, b):
        return "mitered"                     # a mitered (purple) edge: an apron or a panel joins there, no radius (Task 53)
    if a not in POLISHED and b not in POLISHED:
        return "wall"                        # shop rule: a corner between walls is good at 90 degrees or close, no radius needed
    return "meets wall"                      # a polished edge running square into a wall or panel (agent's reading: not flagged)


def hair_steps(ring):
    """Marks the two corners of a step drawn black that is under HAIR_STEP (Task 84, 2026-12-24): a black bit that closes the outline missed the line
    beside it by 1/32". R0 asks about the bit ("drawn black: polished?"); "no radius" at the same place was a second question, and none fits there."""
    for a, b in zip(ring, ring[1:] + ring[:1]):
        s = a["after"]
        if s is b["before"] and s.color == "black" and s.length < HAIR_STEP and a["convex"] != b["convex"]:
            a["hair"] = b["hair"] = s.length
    return ring


def corner_survey(data, pieces, fireplace=False, tall=False):
    """One row per corner: on the outline of every piece, and on every cut-out (drawn on site or from the library).
    On a fireplace job (R8) and on a full-height splash (R9) every corner's verdict is 'not judged'."""
    rows = []
    for p in pieces:
        if p.kind == "splash":
            continue                 # shop rule: splashes are not templated, only drawn as plain rectangles. Their corners are not checked.
        side_of = {s.handle: sd for sd in p.sides for s in sd.segs}
        for c in hair_steps(loop_corners(p.segs, chain_ccw(p.segs))):
            if OPEN in (c["before"].color, c["after"].color) or SEAM in (c["before"].color, c["after"].color):
                continue             # R0: at a gap closed for the check, and where a seam ends, nothing is judged
            c.update(piece=p, where="outline", cutout=None, stone="outside" if c["convex"] else "inside",
                     side_a=side_of.get(c["before"].handle), side_b=side_of.get(c["after"].handle))
            rows.append(c)
        loops = [("opening" if fireplace else CUTOUT_NAME[lp["kind"]], lp["segs"], lp) for lp in p.inner_loops]
        loops += [(f"library cut-out '{layer.replace('_', ' ')}'", ch, None) for layer, ch in library_loops(data, p)]
        for name, chain, lp in loops:
            for c in loop_corners(chain, chain_ccw(chain)):
                if OPEN in (c["before"].color, c["after"].color):
                    continue
                # the stone is OUTSIDE a cut-out loop, so a corner that is convex for the loop is an inside corner of the stone
                c.update(piece=p, where="cut-out", cutout=name, stone="inside" if c["convex"] else "outside", side_a=None, side_b=None,
                         kind=lp["kind"] if lp else "library", loop=lp)
                rows.append(c)
    for c in rows:
        a, b = c["before"].color, c["after"].color
        c["colors"] = (a, b)
        c["asks"] = corner_asks(c)           # what R6 says of this place, however the corner is drawn
        if c["square"]:
            c["verdict"] = c["asks"]
        elif c["where"] == "outline" and a == "red" and b == "red":
            c["verdict"] = "red radius"      # a radius drawn between two red edges is asked
        elif c["asks"] == "red cut-out":     # a cooktop drawn round is asked; a drop-in sink is left alone
            c["verdict"] = "cooktop radius" if c["kind"] == "cooktop" else "radius"
        else:
            c["verdict"] = "radius"
    if fireplace or tall:
        for c in rows:
            # the shop (2026-12-10), on full-height splashes: "in that case we dont need radiuses as well between green
            # lines" (R9). The shop (2026-12-09), on fireplaces and hearths: "There no readiuses anywhere. either it is yellow, black,
            # green or red. No radiuses." Every corner is listed, none is judged (R8).
            c["verdict"] = "not judged"
    return rows


def corner_place(c):
    if c["where"] == "cut-out":
        return f"on the {c['cutout']}"
    a, b = c["side_a"], c["side_b"]
    if a is None or b is None:
        return f"at ({c['at'][0]:.1f}, {c['at'][1]:.1f}) on the drawing"
    return f"where the {a.name} ({a.color}, {inch(a.length)}) meets the {b.name} ({b.color}, {inch(b.length)})"


def rule_corners(data, pieces, findings, fireplace=False, tall=False):
    rows = corner_survey(data, pieces, fireplace, tall)
    for p in pieces:
        mine = [c for c in rows if c["piece"] is p]
        if not mine:
            continue
        if tall:
            nr = sum(1 for x in mine if not x["square"])
            findings.append(Finding("R6", "INFO", p.label, f"corners: {len(mine)}, not judged on a full-height splash", [
                f"{len(mine) - nr} square, {nr} with a radius. A full-height splash needs no radius at any corner, also where "
                "two green edges meet (R9)."], at=centre(p)))
            continue
        if fireplace:
            nr = sum(1 for x in mine if not x["square"])
            findings.append(Finding("R6", "INFO", p.label, f"corners: {len(mine)}, not judged on a fireplace job", [
                f"{len(mine) - nr} square, {nr} with a radius. A fireplace piece has no radius checks (R8): "
                "its corners are listed in the report only."], at=centre(p)))
            continue
        for c in (x for x in mine if x["verdict"] == "flag"):
            why = ("An inside corner needs a radius." if c["stone"] == "inside"
                   else "An outside corner between two polished edges needs a radius.")
            tiny = f" An arc is drawn but its radius is only {c['r']:.3f} in." if c["arc"] is not None else ""
            word = "square" if 80 <= c["angle"] <= 100 else "sharp"
            findings.append(Finding("R6", "WARNING", p.label, f"{word} {c['stone']} corner, no radius", [
                f"{c['stone'].capitalize()} corner {corner_place(c)}: the two edges meet at a point, at {c['angle']:.1f} degrees, with no radius. {why}{tiny}"],
                at=c["at"], email=mail("Corners", f"{word} {c['stone']} corner, no radius: "
                                       + (c["cutout"] if c["where"] == "cut-out" else f"{c['side_a'].name} and {c['side_b'].name}" if c["side_a"] and c["side_b"]
                                          else "see the drawing"), many="{n} corners with no radius")))
        lines = []
        for c in (x for x in mine if x["verdict"] == "radius" and x["where"] == "outline"):
            lines.append(f"{c['stone'].capitalize()} corner {corner_place(c)}: {inch(c['r'], 32)} radius.")
        cut = {}
        for c in (x for x in mine if x["verdict"] == "radius" and x["where"] == "cut-out"):
            cut.setdefault((c["cutout"], round(c["r"], 3)), []).append(c)
        for (name, r), cs in cut.items():
            lines.append(f"{name[0].upper() + name[1:]}: {len(cs)} corner{'s' if len(cs) != 1 else ''} with a {inch(r, 32)} radius.")
        for lp in {id(x["loop"]): x["loop"] for x in mine if x["verdict"] == "cooktop radius"}.values():
            arcs = [x for x in mine if x["verdict"] == "cooktop radius" and x["loop"] is lp]
            radii = list(dict.fromkeys(inch(x["r"], 32) for x in sorted(arcs, key=lambda x: x["r"])))
            size = size_text(*loop_size(lp["poly"], lp["segs"], right_for(p, lp["poly"])))
            findings.append(Finding("R6", "CHECK", p.label, "cooktop cut-out drawn with rounded corners: should be square", [
                f"Cooktop cut-out {size}: {len(arcs)} corner{'s' if len(arcs) != 1 else ''} drawn with a {' / '.join(radii)} radius. "
                f"A cooktop cut-out is red (unpolished) and never has a radius. Ask {TEMPLATER}."], at=arcs[0]["at"],
                email=mail("Corners", "cooktop cut-out drawn with round corners: should it be square?")))
        cut_sq = {}
        for c in (x for x in mine if x["verdict"] == "red cut-out"):
            cut_sq.setdefault(c["cutout"], []).append(c)
        for name, cs in cut_sq.items():
            lines.append(f"{name[0].upper() + name[1:]}: {len(cs)} square corner{'s' if len(cs) != 1 else ''}. "
                         "A red (unpolished) cut-out has no radius: none needed.")
        for c in (x for x in mine if x["verdict"] == "red radius"):
            findings.append(Finding("R6", "CHECK", p.label, "corner against a wall or panel drawn round: should it be sharp?", [
                f"{c['stone'].capitalize()} corner {corner_place(c)}: a {inch(c['r'], 32)} radius between two red (unfinished) edges, "
                f"at {c['angle']:.1f} degrees. Where two red edges meet there is never a radius: the corner sits against a wall or panel."],
                at=c["at"], email=mail("Corners", "a corner at a wall drawn round: should it be sharp?",
                                       many="{n} corners at a wall drawn round: should they be sharp?")))
        walls = [x for x in mine if x["verdict"] == "wall"]
        if walls:
            lines.append(f"Corner between walls, no radius: {len(walls)} ({', '.join(f'{x['angle']:.1f} deg' for x in walls)} as drawn). None needed there.")
        for c in (x for x in mine if x["verdict"] == "meets wall"):
            lines.append(f"Polished edge runs into a wall with no radius, not flagged: {corner_place(c)}, {c['angle']:.1f} deg.")
        miters = [x for x in mine if x["verdict"] == "mitered"]
        if miters:
            lines.append(f"Corner at a mitered (purple) edge, no radius: {len(miters)} ({', '.join(f'{x['angle']:.1f} deg' for x in miters)} as drawn). "
                         "Its other side joins there: none needed.")
        for c in (x for x in mine if x["verdict"] == "appliance edge"):
            lines.append(f"Square at an appliance edge (yellow), no radius needed: {corner_place(c)}, {c['angle']:.1f} deg.")
        for c in (x for x in mine if x["verdict"] == "hair step"):
            lines.append(f"At a black step of {inch(c['hair'], 32)}, no radius asked (none fits there): {corner_place(c)}, {c['angle']:.1f} deg.")
        nr = sum(1 for x in mine if x["verdict"] == "radius")
        nf = sum(1 for x in mine if x["verdict"] == "flag")
        nw = sum(1 for x in mine if x["verdict"] in ("wall", "meets wall"))
        nm = sum(1 for x in mine if x["verdict"] == "mitered")
        na = sum(1 for x in mine if x["verdict"] == "appliance edge")
        nh = sum(1 for x in mine if x["verdict"] == "hair step")
        nq = sum(1 for x in mine if x["verdict"] in ("red radius", "cooktop radius"))
        nc = sum(1 for x in mine if x["verdict"] == "red cut-out")
        findings.append(Finding("R6", "INFO", p.label, f"corners: {nr} with a radius, {nw} square at a wall, "
                                + (f"{nm} at a mitered edge, " if nm else "")
                                + (f"{nc} square on a red cut-out, " if nc else "")
                                + (f"{na} at an appliance edge, " if na else "") + (f"{nh} at a black step under 1/16\", " if nh else "")
                                + f"{nf} flagged" + (f", {nq} asked" if nq else ""),
                                lines, at=centre(p)))
    return rows


# ----------------------------------------------------------------------------
# other observations worth a line
# ----------------------------------------------------------------------------
def legend_checks(data, pieces, findings):
    for p in pieces:
        if p.kind != "top":
            continue
        unknown = sorted({s.color for s in data["segs"] if s.layer not in ANNOTATION_LAYERS and s.color.startswith("colour#")
                          and p.poly.buffer(0.3).contains(Point(s.mid))})
        if unknown:
            findings.append(Finding("LEGEND", "CHECK", p.label, "colour outside the legend", [", ".join(unknown)], at=centre(p),
                                    email=mail("Drawing", "a colour that is not in the legend")))


# ----------------------------------------------------------------------------
def run(path, email_text=None, subject=None, crm=None, beside=()):
    """Check one drawing. email_text and subject are the templater's email (used for the lip and the job type); crm:
    what the service read in Moraware for this drawing (Task 38: {"backsplash", "line"}; Task 85: "sink", "sink_room"), or None.
    beside: the other drawings of the same email, where the other side of a mitered edge is looked for (R10); their names tell
    which top is the island (R3)."""
    data = load(path)
    job = job_from_filename(path)
    pieces, open_chains = build_pieces(data)
    tell_fireplace(job, pieces, subject, email_text)
    tell_splash(job, pieces, subject)
    if job["type"] == "shelf":                                   # a curb or a sill is narrow: no splash (Task 84)
        for p in (p for p in pieces if p.kind == "splash" and not p.outlets):
            p.kind = "top"
    fireplace, tall = job["type"] == "fireplace", job["type"] == "splash"
    joints = miter_joints(pieces, job, os.path.basename(path), (lambda: free_miters(beside)) if beside else None)      # R10: what hangs from what
    if fireplace:
        for p in pieces:
            p.kind = "top"                # R8: a fireplace job has no splash; a narrow piece is a fireplace piece too
        fireplace_kinds(data, pieces, job, subject, email_text)      # R8: the hearth, the surround (2026-12-11)
    profile = hearth_profile(data, subject, email_text) if fireplace else None     # R8: only one the templater names (Task 47)
    if tall:
        mark_tall(pieces)                 # R9: every piece but a plain strip is a full-height splash
    dims = read_dims(data, pieces)
    no_cab = job["type"] in NO_CABINET_JOBS
    if not no_cab:
        green_boxes(pieces)                                      # R3: a green box at the wall is the sink cabinet (Task 75)
    cooktops = [] if no_cab else cooktop_boxes(pieces)
    seams = describe_seams(data, pieces, cooktops, tall)
    cut = {id(p): pieces_at_seams(p, seams) for p in pieces}     # Task 71: the pieces the seams make of one
    for p in pieces:
        p.seamed = bool(cut[id(p)])
    name_pieces(pieces + [q for p in pieces for q in cut[id(p)]])
    wholes = pieces
    if tall:                                                     # each piece of a full-height splash is checked on its own
        pieces = [q for p in wholes for q in cut[id(p)] or [p]]
    returns = [r for p in pieces for r in polish_returns(p, data, not fireplace)]
    ranges = [] if no_cab else range_openings(pieces)            # R8: on a fireplace job yellow is the flat edge
    open_tops(data, wholes, open_chains, job)                    # R0: what does not close is not checked (Task 83)
    pre = outline_findings(data, wholes, open_chains, returns, ranges) + past_corners(data)
    tee = tee_note(data, wholes)                                 # R0: a line drawn past a corner, read up to it (Task 45)
    if tee:
        pre.append(tee)
    rule_seams(seams, data, wholes, pre, cut)
    guess_job_type(job, pieces, subject, beside)
    rows = [] if no_cab else measure_overhangs(pieces)          # R8, R9: nothing about cabinet lines
    bars = [] if no_cab or job["type"] in ("bench", "shelf") else raised_bars(data, pieces, rows, job, subject, email_text)   # R1r, before R1 judges a top
    barred = {id(b["_piece"]) for b in bars}
    islands = [i for i in island_overhangs(pieces, rows) if id(i["_piece"]) not in barred]
    if not no_cab:
        tall_to_come(data, pieces)                               # R0: the tall splash to come behind a run (2026-12-11)
    rule_loose_outlines(data, pre)                               # R0: black outlines that are not pieces
    if no_cab:
        findings, fixes = [Finding("R1", "INFO", "job", f"overhang not checked: a {'full-height splash' if tall else job['type'] + ' job'} "
                                   "has no cabinets", [])], []
        bigs = []
    else:
        findings, fixes = rule_overhang(pieces, [r for r in rows if id(r["piece"]) not in barred], job)
        rule_raised_bars(bars, findings)
        bigs = big_overhangs(rows)
        rule_big_overhangs(bigs, findings)
    findings = pre + findings
    splash_followups(pieces, fixes, findings)
    sinks = sink_followups(data, pieces, fixes, findings)
    falls = []
    if fireplace:
        walls = []
        findings.append(Finding("R2", "INFO", "job", f"walls not checked: a {job['type']} job has no splash", []))
    else:
        walls = measure_walls(wholes)        # a wall is one wall, whatever seams the stone on it has (Task 71)
        rule_walls(wholes, walls, findings)
        falls = rule_waterfalls(wholes, findings)
    centers = []
    if no_cab:
        survey, setbacks, sink_walls, behind = [], [], [], (None, "no sink on this job")
        findings.append(Finding("R3", "INFO", "job", "sinks not checked: a full-height splash has no sink" if tall
                                else f"sinks not checked: a {job['type']} job has no sink (an opening is the firebox)", []))
        if tall:
            rule_outlets(pieces, findings)       # the outlets in a full-height splash, listed
    else:
        survey = rule_sinks(data, pieces, findings, job, email_text, crm, beside)
        rule_cooktops(cooktops, findings)
        rule_outlets(pieces, findings)
        gaps = [] if fireplace else measure_gaps(pieces, data.get("wall_blacks") or ())
        setbacks = measure_setbacks(data, pieces, survey, gaps)
        behind = wall_behind(data, pieces, subject, email_text, crm)
        sink_walls = judge_sink_walls(setbacks, job, behind, findings)       # before R3s: its lines say how each sink stands
        rule_setbacks(setbacks, findings)
        centers = sink_centers(survey)
        rule_sink_centers(centers, findings, center_said(email_text, job))
    if fireplace:
        gaps = []                         # R8: a red edge on a fireplace piece stands on the floor or against the wall
        findings.append(Finding("R4", "INFO", "job", "installation gap not checked: on a fireplace job a red edge "
                                "stands on the floor or against the wall", []))
    else:
        gaps = measure_gaps(pieces, data.get("wall_blacks") or ()) if no_cab else gaps
        rule_gaps(pieces, gaps, findings)
    seam_pieces = check_seam_pieces(data, wholes, cut, job, rows, gaps, barred, findings, fireplace, tall)
    polish = rule_polish(data, pieces, findings, returns, fireplace, profile)
    bare = bare_tops(pieces, data)
    rule_bare_tops(bare, findings)
    corners = rule_corners(data, pieces, findings, fireplace, tall)
    rule_ranges(ranges, findings)
    fp_edges = fireplace_edges(data, pieces, job, profile) if fireplace else []
    if fireplace:
        rule_fireplace(job, fp_edges, findings, profile)
    talls = tall_splashes(pieces, gaps, returns) if tall else []
    if tall:
        rule_tall(job, talls, findings)
        rule_outlet_heights(talls, findings)
    tight = rule_outlet_ends(pieces, findings)
    rule_mitered(joints, findings, bool(beside))                  # R10: the edges drawn purple, mitered (Task 53, Task 80)
    rooms = [] if no_cab else miter_rooms(wholes)
    rule_miter_rooms(rooms, findings)
    legend_checks(data, pieces, findings)
    return dict(data=data, job=job, pieces=pieces, open_chains=open_chains, dims=dims, rows=rows, sinks=sinks,
                walls=walls, survey=survey, gaps=gaps, polish=polish, returns=returns, islands=islands, corners=corners, findings=findings,
                fixes=fixes, notes=drawing_notes(data), seams=seams, cooktops=cooktops, setbacks=setbacks,
                bigs=bigs, ranges=ranges, splashes=splash_list(pieces), fireplace=fp_edges, bars=bars,
                talls=talls, sink_walls=sink_walls, behind=behind, crm=crm, wholes=wholes, cut=cut, seam_pieces=seam_pieces,
                joints=joints, centers=centers, waterfalls=falls, miter_rooms=rooms, bare=bare, outlet_ends=tight)


def gap_line(g):
    """R0: a gap closed for the check, in words, with its place and size."""
    what = f"The outline of the {g['piece'].label}" if g["piece"] else "An outline"
    return (f"{what} is open for {inch(g['length'], 32)} {g['place']}: closed with a straight line for the check (drawn "
            "dashed), nothing judged on it. Close it in the drawing before the stone is cut.")


def open_line(o):
    """R0: a gap too wide to close for the check."""
    a, b = o["ends"]
    return (f"An outline is open for {inch(o['length'], 32)} between ({a[0]:.1f}, {a[1]:.1f}) and ({b[0]:.1f}, {b[1]:.1f}): "
            "drawn as it is, not checked there. Close it in the drawing before the stone is cut.")


def orphan_line(o):
    """R0: a cut-out left outside every piece."""
    if o.get("alone"):
        return f"An outlet with no piece round it: {size_text(*o['size'])} (red), not a piece."
    return (f"Inside an outline that does not close: a {CUTOUT_LABEL[o['kind']]} {size_text(*o['size'])} (red), a cut-out of that "
            "outline, not a piece. It is checked once the outline closes.")


def meeting_line(t):
    """R0: why a top with no opening does not close."""
    (x, y), n = t["at"], t["meet"]
    if not n:
        return "No single line goes round it."
    return (f"{'Two' if n == 2 else 'Three' if n == 3 else n} lines meet at ({x:.1f}, {y:.1f}){' and run on past it' if n == 2 else ''}: "
            "no single line goes round it.")


def outline_gap_lines(data, gaps, opens):
    """Every gap closed for the check, every one too wide for that, every loose end, every cut-out left outside a piece."""
    return ([gap_line(g) for g in gaps] + [open_line(o) for o in opens]
            + [f"An outline line ends at ({q['p'][0]:.1f}, {q['p'][1]:.1f}) with nothing joined to it." for q in data.get("loose_ends", [])]
            + [orphan_line(o) for o in data.get("orphans", [])])


def outline_gap_email(gaps, opens, chains):
    """The row in the email for what is open and has no words of its own (outline_findings)."""
    if len(gaps) + len(opens) == 1 and gaps and gaps[0]["piece"] is not None and gaps[0]["side"] is not None:
        g = gaps[0]
        a, b = end_names(g["side"])
        end = a if dist(g["side"].p0, g["seg"].mid) <= dist(g["side"].p1, g["seg"].mid) else b
        return mail("Drawing", f"outline open **{inch(g['length'], 32)}** at the {end} of the {g['side'].name}: close it")
    if len(gaps) + len(opens) == 1:
        return mail("Drawing", f"outline open **{inch((gaps + opens)[0]['length'], 32)}**: close it")
    if gaps or opens:
        sizes = ", ".join(inch(x["length"], 32) for x in gaps + opens)
        return mail("Drawing", f"outline open in {len(gaps) + len(opens)} places ({sizes}): close them")
    if not chains:
        return mail("Drawing", "a red cut-out with no top round it")
    return mail("Drawing", f"{len(chains)} outline{'s do' if len(chains) != 1 else ' does'} not close")


def net_of(segs, by=1.5 * JOIN_TOL):
    """These lines and arcs as one net: ends that are the same corner at the very same place, and a free end drawn on by a little, so that it
    crosses a line that it only nearly reaches."""
    ends = [q for s in segs for q in (s.p0, s.p1)]
    same = [next(k for k in range(n + 1) if dist(ends[k], q) <= JOIN_TOL) for n, q in enumerate(ends)]
    lines = []
    for n, s in enumerate(segs):
        pts = list(s.points(0.05))
        for end, k, u, way in ((0, 2 * n, s.tangent(False), -1), (-1, 2 * n + 1, s.tangent(True), 1)):
            free = same.count(same[k]) < 2
            pts[end] = (pts[end][0] + way * by * u[0], pts[end][1] + way * by * u[1]) if free else ends[same[k]]
        lines.append(LineString(pts))
    return lines


def lines_meet(poly, segs):
    """Where no single line goes round a shape: three lines or more meet on its edge, or two and one of them runs on past the place. (the place,
    how many lines) of the uppermost one, those of three first; (None, 0) with none."""
    lines, met = [LineString(s.points(0.05)) for s in segs], []
    tips = [q for s in segs for q in (s.p0, s.p1) if poly.exterior.distance(Point(q)) <= 2 * JOIN_TOL]
    for x, y in {(round(q[0], 3), round(q[1], 3)) for q in [*tips, *poly.exterior.coords]}:
        here = [s for s, ln in zip(segs, lines) if ln.distance(Point(x, y)) <= 2 * JOIN_TOL]
        if len(here) >= 3 or len(here) == 2 and any(min(dist((x, y), s.p0), dist((x, y), s.p1)) > 2 * JOIN_TOL for s in here):
            met.append((len(here) < 3, -y, x, len(here)))
    return ((min(met)[2], -min(met)[1]), min(met)[3]) if met else (None, 0)


def open_tops(data, pieces, open_chains, job):
    """R0 (Task 83, 2026-12-24): the tops whose outline still does not close. Nothing is checked on them, and the email says so: before, a drawing
    with one could read as if all of it were fine. Such a top is what the lines left over surround, with a straight line across each
    opening, together with the edges of the closed pieces they touch; nothing narrower than OPEN_THIN, and nothing inside a closed piece. Sets
    data["unchecked"]: [dict(name ('right top'), kind, poly, opens (its openings), ends (their ends), at (the middle of the widest; with
    none, where its lines meet), meet (how many do there), lone (only a line or two, no outline))], and data["astray"]: the open chains that
    surround nothing."""
    chains, root = open_chains, list(range(len(open_chains)))
    whole = [unary_union([LineString(s.points(0.05)) for s in c]) for c in chains]

    def find(k):
        while root[k] != k:
            k = root[k]
        return k

    def ending(q):
        return [k for k, c in enumerate(chains) if min(dist(q, c[0].p0), dist(q, c[-1].p1)) <= JOIN_TOL]
    for k in range(len(chains)):
        for j in range(k):
            if whole[k].distance(whole[j]) <= 1.5 * JOIN_TOL:
                root[find(k)] = find(j)
    for o in data["opens"]:
        for k in ending(o["ends"][1]):
            for j in ending(o["ends"][0]):
                root[find(k)] = find(j)

    def is_top(f):
        return not f.is_empty and not f.buffer(-OPEN_THIN / 2).is_empty and not any(p.poly.contains(f.representative_point()) for p in pieces)
    tops = []
    for r in sorted({find(k) for k in range(len(chains))}):
        mine = [k for k in range(len(chains)) if find(k) == r]
        opens = [o for o in data["opens"] if any(k in mine for k in ending(o["ends"][0]))]
        net = net_of([s for k in mine for s in chains[k]] + [Seg("LINE", OUTLINE_LAYER, OPEN, "", *o["ends"]) for o in opens])
        net += [LineString(p.poly.exterior.coords) for p in pieces if any(p.poly.exterior.distance(whole[k]) <= 1.5 * JOIN_TOL for k in mine)]
        faces, lines = [f for f in polygonize(unary_union(net)) if is_top(f)], sum(len(chains[k]) for k in mine)
        if not faces and lines >= 3:                 # an opening too wide to be one gap: as its longest chain closes on itself
            most = max((chains[k] for k in mine), key=len)        # single lines that only touch each other: what they stand round
            shape = chain_polygon(most) if len(most) >= 3 else unary_union([whole[k] for k in mine]).convex_hull
            faces = [f for f in [max(getattr(shape, "geoms", [shape]), key=lambda g: g.area)] if f.geom_type == "Polygon" and is_top(f)]
        for f in faces:
            own = [o for o in opens if f.exterior.distance(Point((o["ends"][0][0] + o["ends"][1][0]) / 2, (o["ends"][0][1] + o["ends"][1][1]) / 2)) <= 0.05]
            tops.append(dict(poly=f, opens=own, chains=mine, lone=lines < 3))
    tops = [t for t in tops if not any(o["poly"].area > t["poly"].area and o["poly"].contains(t["poly"].representative_point()) for o in tops)]
    segs = [s for p in pieces for s in p.segs] + [s for c in chains for s in c]
    for t in tops:
        t["ends"] = [q for o in t["opens"] for q in o["ends"]]
        a, b = max(t["opens"], key=lambda o: o["length"])["ends"] if t["opens"] else (None, None)
        met, t["meet"] = (None, 0) if a else lines_meet(t["poly"], segs)
        t["at"] = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) if a else met or t["poly"].representative_point().coords[0]
        x0, y0, x1, y1 = t["poly"].bounds
        w, h = x1 - x0, y1 - y0
        t["kind"] = {"fireplace": "piece", "splash": "splash"}.get(job["type"]) or ("splash" if min(w, h) < 10 and max(w, h) > 3 * min(w, h) else "top")
    for kind in dict.fromkeys(t["kind"] for t in tops):
        same = [t for t in tops if t["kind"] == kind]
        boxes = [p.bbox for p in pieces if kind == "piece" or p.shown == kind] + [t["poly"].bounds for t in same]
        for t, place in zip(same, places(boxes)[-len(same):]):
            t["name"] = f"{place} {kind}".strip()
    data["unchecked"] = tops
    # the ends of two lines that cross at a top's corner and run on are no opening of it
    data["opens"] = [o for o in data["opens"] if any(o is x for t in tops for x in t["opens"])
                     or not any(k in t["chains"] for t in tops for q in o["ends"] for k in ending(q))]
    data["astray"] = [c for k, c in enumerate(chains) if all(k not in t["chains"] for t in tops)]


def places(boxes):
    """Where each of these boxes (x0, y0, x1, y1) lies among them, as drawn: 'left', 'middle', 'right' where they stand side by side,
    'upper', 'middle', 'lower' where one lies above the other, else 'upper left' ...; 'first', 'second' ... from the left or from the
    top when that does not tell them apart. [''] for one alone."""
    n = len(boxes)
    if n < 2:
        return [""] * n

    def in_line(lo, hi):                             # one after the other this way, each clear of the next
        order = sorted(range(n), key=lambda k: boxes[k][lo] + boxes[k][hi])
        least = min(b[hi] - b[lo] for b in boxes)
        return order if all(boxes[b][lo] >= boxes[a][hi] - 0.1 * least for a, b in zip(order, order[1:])) else None
    across, down = in_line(0, 2), (in_line(1, 3) or [])[::-1]
    order, words = (across, ("left", "middle", "right")) if across else (down, ("upper", "middle", "lower"))
    if order and n <= 3:
        said = dict(zip(order, words if n == 3 else (words[0], words[2])))
    else:
        cx, cy = [(b[0] + b[2]) / 2 for b in boxes], [(b[1] + b[3]) / 2 for b in boxes]
        mx, my = (min(cx) + max(cx)) / 2, (min(cy) + max(cy)) / 2
        said = {k: ("upper " if cy[k] > my else "lower ") + ("left" if cx[k] < mx else "right") for k in range(n)}
        if order or len(set(said.values())) < n:
            order = order or sorted(range(n), key=lambda k: (-round(cy[k]), cx[k]))
            nth = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth")
            said = {k: nth[i] if i < len(nth) else f"{i + 1}th" for i, k in enumerate(order)}
    return [said[k] for k in range(n)]


def not_checked(t):
    """What is said of a top whose outline does not close: 'the right top was not checked: its outline does not close'."""
    return "an outline was not checked: it does not close" if t["lone"] else f"the {t['name']} was not checked: its outline does not close"


def path_middle(path):
    """The point half way along a chain of lines."""
    left = sum(s.length for s in path) / 2
    for s in path:
        if left <= s.length + 1e-9:
            line = LineString(s.points(0.05))
            return line.interpolate(left / s.length, normalized=True).coords[0] if s.length else s.p0
        left -= s.length
    return path[-1].p1


def outline_findings(data, pieces, open_chains, returns=(), ranges=()):
    """R0. ranges: the openings measured between yellow edges (R7): which yellow edge stands "at the range"."""
    out, tops = [], data.get("unchecked", [])
    if not pieces and not tops:
        out.append(Finding("R0", "CRITICAL", "drawing", "no closed piece outline: the drawing cannot be checked", [
            f"The green/red/yellow lines form {len(open_chains)} open chain{'s' if len(open_chains) != 1 else ''} and no closed shape. "
            "Either pieces are drawn touching each other (T-joints), or the outline has gaps."]
            + outline_gap_lines(data, data.get("gaps", []), data.get("opens", [])), at=open_chains[0][0].p0 if open_chains else None,
            email=mail("Drawing", "no closed outline: the drawing cannot be checked")))
    for t in tops:                                    # Task 83: never a drawing that reads as if a top like that were fine
        x0, y0, x1, y1 = t["poly"].bounds
        many = "{n} outlines were not checked: they do not close." if t["lone"] else f"{{n}} {t['kind']}{'es' if t['kind'][-1] == 'h' else 's'} were not checked: " \
                                                                                    "their outlines do not close."
        what = not_checked(t)
        out.append(Finding("R0", "CRITICAL", "drawing", what, [
            f"About {inch(x1 - x0)} x {inch(y1 - y0)} as drawn. Nothing was checked on it: no overhang, no corner, no wall, no sink."]
            + ([open_line(o) for o in t["opens"]] or [meeting_line(t)])
            + [orphan_line(o) for o in data.get("orphans", []) if t["poly"].contains(o["poly"].representative_point())],
            at=t["at"], email=mail("Drawing", f"{what}. Close it and send it again.", many=f"{many} Close them and send them again.")))
    for c in data.get("strays", []):                  # Task 84: a line or two left over beside outlines that close: said, nothing to do
        out.append(Finding("R0", "NOTE", "drawing", f"a loose line, {inch(sum(s.length for s in c), 32)} long, that belongs to no outline", [
            f"It begins at ({c[0].p0[0]:.1f}, {c[0].p0[1]:.1f}) and closes nothing. Every outline of the drawing closes without it."], at=c[0].mid))
    for s in data.get("across", []):                  # Task 84: a green line across a top, which is no edge of it
        out.append(Finding("R0", "NOTE", "drawing", f"a green line runs across the top: {inch(s.length)}", [
            "It leaves an edge and lies inside the stone. Read as the line of the wall or the cabinet under the top, not as an edge."], at=s.mid))
    asked = set().union(*(r["_handles"] for r in returns if r["black"])) if returns else set()
    greened = {s.handle for path in data.get("greened", []) for s in path}
    green_lines = []
    for path in data.get("bridged", []):
        if any(s.handle in asked for s in path):
            continue                                  # a black return: R5 asks about it, with the length to polish
        if all(s.handle in greened for s in path):    # between two green edges: read as green, no question
            a = path[0].p0
            green_lines.append(" + ".join(f"{'arc r' + inch(s.r, 32) if s.kind == 'ARC' else 'line'} {inch(s.length, 32)}" for s in path)
                               + f" near ({a[0]:.1f}, {a[1]:.1f})")
            continue
        a, b = path[0].p0, path[-1].p1
        kinds = " + ".join(f"{'arc r' + inch(s.r, 32) if s.kind == 'ARC' else 'line'} {inch(s.length, 32)}" for s in path)
        # a WARNING since Task 60 (the shop, 2026-12-16), like R5's black return: the question to the templater stays
        size, at = inch(sum(s.length for s in path if s.length >= 1 / 16) or sum(s.length for s in path)), path_middle(path)      # without the hair that joins it
        out.append(Finding("R0", "WARNING", "drawing", "part of the outline has no finish colour (drawn black)", [
            f"{kinds} near ({a[0]:.1f}, {a[1]:.1f}) closes the outline but is black. Polished or unfinished?"], at=at,
            beside=(f"{size} drawn black,\npolished ?", f"{size} drawn black, polished ?", f"{size} drawn\nblack,\npolished ?"),
            email=mail("Polish", f"**{size}** of the outline is drawn black: polished?",
                       many="{n} bits of the outline are drawn black: polished?")))
    if green_lines:
        out.append(Finding("R0", "INFO", "drawing", "drawn black between two green edges: read as green", [
            f"{g}: black between two green edges, read as polished (a black arc there is the corner's radius)." for g in green_lines],
            at=data["greened"][0][0].p0))
    for w in data.get("wrong_sides", []):             # Task 83: a whole side drawn blue or black: the top is closed with it, and only its polish asked for
        p, sd = next(((p, sd) for p in pieces for sd in p.sides if any(s.handle == w["handle"] for s in sd.segs)), (None, None))
        side = f"the {sd.name}" if sd else "a side of a cut-out"
        out.append(Finding("R0", "WARNING", p.label if p else "drawing", f"{side} has no finish colour (drawn {w['color']})", [
            f"A straight {w['color']} line, {inch(w['length'])} ({w['length']:.3f}), closes the outline there from one open end to the other. "
            "Polished or unfinished?"],
            at=sd.middle if sd else w["at"], beside=(f"drawn {w['color']}, polished ?", f"drawn {w['color']},\npolished ?"),
            email=mail("Polish", f"drawn {w['color']}: polished?", sd.name if sd else "a side of the cut-out",
                       many="{n} sides are drawn in the wrong color: polished?")))
    gaps = data.get("gaps", [])
    for g in (g for g in gaps if g.get("end")):       # the end of an overhang left open (2026-12-12): ask, never say
        out.append(Finding("R0", "CHECK", g["piece"].label, f"outline open for {inch(g['length'], 32)} at the {g['end']['end']} of the "
                           f"{g['end']['edge']}, where the panel ends: polished?", [overhang_end_line(g)], at=g["seg"].mid,
                           email=mail("Polish", f"open **{inch(g['length'], 32)}** past the panel: polished?",
                                      f"{g['end']['end']} of the front")))
    at_range = {id(sd) for r in ranges for sd in r["sides"]}
    for g in (g for g in gaps if g.get("stops")):     # Task 83: an edge drawn only as far as the cabinet, each asked by itself
        sd, size = g["stops"], inch(g["length"])
        what = f"the {sd.color} edge{' at the range' if id(sd) in at_range else ''} stops"
        out.append(Finding("R0", "WARNING", g["piece"].label, f"{what} {size} before the corner", [
            f"{side_tag(sd).capitalize()}: it ends {g['length']:.3f} before the corner, as if drawn only as far as the cabinet. The outline is closed with a "
            f"straight line there for the check (drawn dashed), nothing judged on it. Draw the rest of the edge: polished or not? Ask {TEMPLATER}."],
            at=g["seg"].mid, email=mail("Drawing", f"{what} **{size}** before the corner. Draw the rest: polished or not?")))
    gaps = [g for g in gaps if not g.get("end") and not g.get("stops")]      # the other gaps, and the lines that surround nothing: the WARNING below
    chains = data.get("astray", open_chains)
    opens = [o for o in data.get("opens", []) if any(min(dist(q, c[0].p0), dist(q, c[-1].p1)) <= JOIN_TOL for c in chains for q in o["ends"])]
    heights = splash_heights(pieces)                  # a small red outline as tall as the job's splashes is a piece of one (Task 84)
    data = dict(data, orphans=[o for o in data.get("orphans", []) if not (o.get("alone") and splash_high(o["size"], heights))])
    outlets = [o for o in data["orphans"] if not any(t["poly"].contains(o["poly"].representative_point()) for t in tops)]
    if (pieces or tops) and (chains or gaps or outlets):
        # the shop (2026-12-11), on a kitchen left open by 1 1/2": the gap, with its place and size, for the templater to
        # close before the stone is cut; the outline is checked as if closed
        n = len(gaps) + len(opens)
        left = sum(len(c) for c in chains)
        title = (f"outline open in {n} place{'s' if n != 1 else ''}: close {'it' if n == 1 else 'them'} before the stone is cut" if n
                 else f"{len(chains)} outline chain{'s' if len(chains) != 1 else ''} do not close" if chains
                 else "a red cut-out outside every piece")
        at = (gaps[0]["seg"].mid if gaps else ((opens[0]["ends"][0][0] + opens[0]["ends"][1][0]) / 2, (opens[0]["ends"][0][1] + opens[0]["ends"][1][1]) / 2)
              if opens else chains[0][0].p0 if chains else outlets[0]["poly"].representative_point().coords[0])
        out.append(Finding("R0", "WARNING", "drawing", title, outline_gap_lines(data, gaps, opens)
                           + ([f"{left} green/red/yellow segments are not part of any closed piece."] if chains else []),
                           at=at, email=outline_gap_email(gaps, opens, chains)))
    return out


def report(res):
    d, job = res["data"], res["job"]
    out = []
    P = out.append
    P(f"JOB  {job['name']}   (customer: {job['customer']}, area: {job['area']}, type: {type_text(job) or 'NOT KNOWN'})")
    if (res.get("crm") or {}).get("line"):
        P(f"  {res['crm']['line']}")
    fireplace, tall = job["type"] == "fireplace", job["type"] == "splash"
    ok = [x for x in res["dims"] if x.measured is not None and abs(round(x.measured * 16) / 16 - x.value) < 1e-6]
    P(f"  units: {'declared' if d['insunits'] else 'not declared in file'}; {len(ok)}/{len(res['dims'])} labels match the geometry in inches")
    unknown = sorted({s.color for s in d["segs"] if s.layer not in ANNOTATION_LAYERS and s.color.startswith('colour#')})
    P(f"  colours outside the legend: {unknown or 'none'}   | entity types not read: {d['skipped'] or 'none'}")
    P(f"  outline chains that do not close: {len(res['open_chains'])}"
      + (f"; gaps closed for the check: {', '.join(inch(g['length'], 32) for g in d.get('gaps', []))}" if d.get("gaps") else "")
      + "".join(f"; {not_checked(t)}" for t in d.get("unchecked", [])))
    P("")
    if res.get("notes"):
        P("NOTES ON THE DRAWING   (word for word)")
        for n in res["notes"]:
            P(f'  "{n}"')
        P("")
    P("PIECES")
    for p in res["pieces"]:
        sides = ", ".join(f"{s.name} {s.color}{'/' + s.role if s.color not in ('red', OPEN, SEAM) else ''} "
                          f"{inch(s.length, 32 if s.color == OPEN else 16)}" for s in p.sides)
        P(f"  [{p.shown:6s}] {p.label:22s} {'' if p.rect else '(not a plain rectangle) '}{sides}")
        if p.kind == "splash" and p.outlets:
            P(f"           outlet cut-outs {len(p.outlets)}: {outlets_text(p)}")
        if p.kind == "top" and (fireplace or tall):     # R8, R9: nothing about cabinet lines
            P(f"           wall lines {len(p.wall_lines)}, marks {len(p.marks)}, centre lines {len(p.centerlines)}, "
              f"loops drawn inside {[lp['colors'] for lp in p.inner_loops] or 'none'}, holes {[(h.color, round(2 * h.r, 3)) for h in p.holes] or 'none'}")
        elif p.kind == "top":
            P(f"           cabinet lines {len(p.cabinet_lines)}, wall lines {len(p.wall_lines)}, marks {len(p.marks)}, centre lines {len(p.centerlines)}, "
              f"sink cabinets {[c['color'] for c in p.sink_cabinets] or 'none'}, cut-out layers {sorted(p.cutouts) or 'none'}, "
              f"loops drawn inside {[lp['colors'] for lp in p.inner_loops] or 'none'}, holes {[(h.color, round(2 * h.r, 3)) for h in p.holes] or 'none'}")
    P("")
    if res.get("seams") or d.get("stubs"):
        P("SEAMS AND LOOSE STUBS   (left out of the outline)")
        for sm in res.get("seams", []):
            P(f"  {sm['piece'].label:22s} seam {seam_text(sm)}")
        for g in seam_groups(res):                 # Task 71: the pieces the seams make
            P(f"  {g['piece']:22s} Seams: {g['words']}")
            for q in g["pieces"]:
                P(f"  {'':22s}   {q['short']}")
        for st in d.get("stubs", []):
            s = st["seg"]
            P(f"  {'':22s} loose stub: {s.color} line {s.length:.3f} long at ({s.mid[0]:.2f}, {s.mid[1]:.2f}), one free end")
        P("")
    if d.get("loose"):
        P("BLACK OUTLINES NOT PART OF ANY PIECE (R0)   not stone; their labels are kept apart from the tops")
        for o in d["loose"]:
            c = o["poly"].centroid
            P(f"  {o['long']:.3f} x {o['short']:.3f}{'' if o['rect'] else ' (not a plain rectangle)'} at ({c.x:.1f}, {c.y:.1f})"
              + (f"  {o['what']}" if o["what"] else f"  {tall_text(o)}" if o.get("tall") else "")
              + (f"  labels: {', '.join(x.text.strip() for x in o['dims'])}" if o["dims"] else ""))
        P("")
    if tall:
        P("FULL-HEIGHT SPLASHES (R9)   width x height as drawn; the bottom edge stands on the counter: no wall there")
        for t in res.get("talls", []):
            P(f"  {t['piece'].label:22s} {t['width']:.3f} x {t['height']:.3f} (tallest {t['tallest']:.3f}); polish: {t['polish'] or 'none'}")
            for line in t["block"][1:]:
                P(f"      {line}")
        P("")
    if not (fireplace or tall):            # R8, R9: nothing about cabinet lines
        P("GREEN EDGES - cabinet line")
        for r in res["rows"]:
            cab = (f"{r['cab'][1]:.3f}-{r['cab'][2]:.3f} in past the cabinet line (line covers {r['cab_cover']:.0%} of the edge"
                   + (", drawn along a part of it only)" if r.get("partly") else ")")) if r["cab"] else "NO CABINET LINE"
            if r.get("verdict") == "raised bar":
                cab += "   (raised bar: past the knee wall)" if on_cabinet(r) else "   (raised bar: none needed)"
            elif r.get("verdict") in ("bench, no cabinet line", "shelf, no cabinet line", "strip, no cabinet line"):
                cab += f"   ({r['verdict'].split(',')[0]}: none needed)"
            P(f"  {r['piece'].label:14s} {side_tag(r['side']):26s} {r['role']:6s} {cab}")
            for s in r.get("steps", []):
                P(f"  {'':14s}   step: {s['lo']:.3f}-{s['hi']:.3f} in for {s['length']:.3f} ({s['a0']:.1f} to {s['a1']:.1f} along the edge), "
                  f"{s['where']}: the cabinet line {'drops' if s['drops'] else 'steps back'}")
            for s in r.get("dws", []):
                P(f"  {'':14s}   dishwasher: {s['lo']:.3f}-{s['hi']:.3f} in for {s['length']:.3f} ({s['a0']:.1f} to {s['a1']:.1f} "
                  f"along the edge), {DW_SIDE.get(s['of'], s['of'] + ' of')} the sink")
        P("")
        P("ISLAND OVERHANG   (from the edge to the cabinet line inside; islands are not held to the kitchen standards)")
        if not res["islands"]:
            P("  none")
        for isl in res["islands"]:
            if not isl["sides"]:
                P(f"  {isl['piece']:14s} no green edge (mitered edges are purple): not measured")
            for sd in isl["sides"]:
                if sd["min"] is None:
                    P(f"  {isl['piece']:14s} {sd['side'] + ' side (' + inch(sd['length']) + ')':24s} NO CABINET LINE")
                    continue
                P(f"  {isl['piece']:14s} {sd['side'] + ' side (' + inch(sd['length']) + ')':24s} {sd['min']:7.3f}-{sd['max']:.3f}"
                  + ("   seating side" if sd["seating"] else "") + ("   cabinet line not parallel" if not sd["parallel"] else ""))
        P("")
        if res.get("bars"):
            P("RAISED BARS (R1r)   a ledge on a knee wall: no cabinet line, not judged")
            for b in res["bars"]:
                w = b["wall"]
                wall = (f"; knee wall {w['thickness']:.3f}" + (f" x {w['length']:.3f}, {b['gap']:.3f} away" if w["length"] else "")) if w else ""
                past = ("; past the wall: " + ", ".join(f"{x['edge']} {x['min']:.3f}-{x['max']:.3f}" for x in b["past"])) if b["past"] else ""
                P(f"  {b['piece']:14s} {b['depth']:.3f} deep; {b['how']}" + (f" (\"{b['word']}\", {b['word_at']})" if b["word"] else "")
                  + wall + past)
            P("")
    P("RED EDGES - walls                                   length   out of square   straight-cut gap   bump in 6 in   result")
    for w in res["walls"]:
        sq = f"{'angled ' + format(w['angled'], '.0f') + ' deg':>13s}" if w.get("angled") else f"{w['square']:+13.3f}"
        P(f"  {w['piece'].label:14s} {w['side'].name:11s} ({'end ' if w['is_end'] else 'back'})        {w['length']:7.2f}   {sq}   "
          f"{w['gap']:16.3f}   {w['bump']:12.3f}   {w.get('severity', '')}")
    P("")
    P("SINKS")
    for r in res["survey"]:
        bx = r["box"]
        cab = f"{r['cabinet']['color']} box {bx['width_front']:.3f}/{bx['width_back']:.3f} wide" if r["cabinet"] and bx else "no box"
        P(f"  {r['piece'].label:14s} {cab:34s} -> {r['verdict']}")
        if r.get("over_sides"):
            c = r["over_corners"]
            P(f"  {'':14s} {'':34s}    reveal (the stone over the sink): {r['over_sides'][0]:.3f} to {r['over_sides'][1]:.3f} in along the sides"
              + (f", {c[0]:.3f} to {c[1]:.3f} in at the corners" if c else ""))
        f = r.get("fit")
        if f:
            if f["how"] == "drop-in":
                P(f"  {'':14s} {'':34s}    drop-in sink: cut-out {f['cut']:.3f} in {f['space']:.3f} between the panels, "
                  f"free left {f['left']:.3f} / right {f['right']:.3f}, spare {f['spare']:.3f}")
            elif f["sink"] is not None:
                P(f"  {'':14s} {'':34s}    sink fit ({f['how']}): sink {f['sink']:.3f} in {f['space']:.3f} between the panels, "
                  f"free left {f['left']:.3f} / right {f['right']:.3f}, spare {f['spare']:.3f}"
                  + (f" (cut-out + {reveal_text(f)})" if f.get("reveal") else ""))
            else:
                P(f"  {'':14s} {'':34s}    sink fit: outer size not known; cut-out {f['cut']:.3f}, "
                  f"to the left panel {f['cut_left']:.3f} / right panel {f['cut_right']:.3f}")
    for p, f in ((p, f) for p in res["pieces"] for f in p.farm):
        P(f"  {p.label:14s} {'a notch in the front edge':34s} -> farmhouse sink: opening {f['wide']:.3f} x {f['deep']:.3f}; reveal: "
          + ", ".join(f"{name} " + (f"{r[0]:.3f} to {r[1]:.3f}" if r else "not drawn") for name, _, r in farm_sides(f)))
    for r in res.get("cooktops", []):
        bx = r["box"]
        cab = f"{r['cabinet']['color']} box {bx['width_front']:.3f}/{bx['width_back']:.3f} wide" if bx else f"{r['cabinet']['color']} box"
        P(f"  {r['piece'].label:14s} {cab:34s} -> cooktop box: red cooktop cut-out {size_text(*r['size'])} inside, not a sink cabinet")
    P("")
    if res.get("setbacks"):
        P("SETBACKS (R3s)   square to the front edge, from the straight part of each side; left/right as seen from the front")
        for r in res["setbacks"]:
            f, b = r["front"], r["back"]
            words = [("overhang from the cabinet line " if v.get("overhang") else which + " ")
                     + f"{v['min']:.3f}-{v['max']:.3f} (left {v['left']:.3f}, right {v['right']:.3f}) to the {v['edge'].name}"
                     for v, which in ((f, "front"), (b, "back"))]
            P(f"  {r['piece'].label:14s} {r['name'] + ' ' + r['size']:44s} {words[0]}; {words[1]}")
        P("")
    P("RED EDGES - installation gap to the black wall line")
    if fireplace:
        P("  not checked: a fireplace job (R8)")
    for g in res["gaps"]:
        gap = (f"step at the wall end (under {inch(WALL_STEP_MAX)}): not judged" if g.get("step")
               else f"{g['gap'][0]:.3f}-{g['gap'][2]:.3f} in (wall line along {g['cover']:.0%})" if g["gap"] else "NO WALL LINE")
        P(f"  {g['piece'].label:14s} {side_tag(g['side'], 4):26s} {gap}")
    P("")
    if res.get("ranges"):
        P("RANGE OPENINGS (R7)   between two yellow edges facing each other, square to them, about 1 in from each end")
        for r in res["ranges"]:
            P(f"  {r['a'].label} {r['sides'][0].name} / {r['b'].label} {r['sides'][1].name}{' (a notch)' if r.get('notch') else ''}: "
              + ", ".join(f"{n.removeprefix('the ')} {v:.3f}" for v, n in zip(r["values"], r["names"]))
              + f"; a {r['width']}\" range" + (", NARROWER than it needs" if r["narrow"] else ""))
        P("")
    P(f"POLISH - job total {res['polish']['total']:.2f} in = {feet(res['polish']['total'])} of edge"
      + (f", plus {res['polish']['cutouts']:.2f} in {'round the opening' if fireplace else 'of sink cut-out'}"
         if res["polish"]["cutouts"] else ""))
    P("")
    if fireplace:
        P("FIREPLACE EDGES (R8)   hearth: yellow = flat edge, green = eased polish (or the profile the templater names); "
          "surround, mantel: green = polish")
        if not res.get("fireplace"):
            P("  nothing measured: no closed piece")
        for fe in res.get("fireplace", []):
            P(f"  {fe['piece']:14s} {fe['kind']}: {fe['how']}")
            if not fe["hearth"]:
                if fe["surround"]:
                    P(f"  {fe['piece']:14s} polish outside {fe['outside']:.3f}, round the opening {fe['opening']:.3f}")
                P(f"  {fe['piece']:14s} in all: polish {fe['polish']:.3f}")
                continue
            green = profile_text(fe["profile"], short=True) if fe["profiled"] > 1e-6 else "eased"
            for f in fe["flats"]:
                after = f", then {green} " + " / ".join(f"{x['green']:.3f}" for x in f["into"]) if f["into"] else ""
                at = f" from the corner at the {f['corner']}" if f["corner"] and len(f["into"]) == 1 else ""
                P(f"  {fe['piece']:14s} {f['edge']:14s} flat {f['length']:.3f}{at}{after}"
                  + ("; marked" if any(x["marked"] for x in f["into"]) else ""))
            edged = fe["profiled"] + fe["eased"]
            if fe["surround"]:
                P(f"  {fe['piece']:14s} {green} outside {fe['outside']:.3f}, round the opening {fe['opening']:.3f}")
            else:
                P(f"  {fe['piece']:14s} {green} by edge: " + ", ".join(f"{b['edge']} {b['length']:.3f}" for b in fe["greens"]))
            P(f"  {fe['piece']:14s} in all: flat {fe['flat']:.3f}, {green} {edged:.3f}")
            if fe["profile"] is not None and fe["profiled"] > 1e-6:
                P(f"  {fe['piece']:14s} as named: {profile_text(fe['profile'])}")
            if fe["profile"] is not None and fe["profile"].get("open"):
                P(f"  {fe['piece']:14s} left open by the {PROFILE_SOURCES[fe['profile']['open_source']]}: \"{fe['profile']['open_quote']}\"")
        P("")
    P("POLISH WHERE THE WALL ENDS   (depth = from the wall end to the edge the polish wraps onto)")
    if not res["returns"]:
        P("  none")
    for r in res["returns"]:
        c = r["corner"]
        corner = (f"r{c['radius']:.3f}" if isinstance(c, dict) else "square corner" if c == "square"
                  else f"r{r['corner_r']:.3f} drawn black" if c == "black" else "no corner")
        depth = f"{r['depth']:.3f}" if r["depth"] is not None else "-"
        P(f"  {r['piece']:14s} {where_return(r):34s} {'BLACK' if r['black'] else r['color']:6s} depth {depth:>7s} = "
          f"{r['straight']:.3f} straight + {corner}; red {r['red']:.3f}; wall-end mark {'yes' if r['wall_end_mark'] else 'no'}"
          + (f"; likely as the {r['match']}" if r["match"] else ""))
    P("")
    P("CORNERS (splashes not checked)   where                             of the stone   edges            angle     radius     result")
    for c in res["corners"]:
        where = c["cutout"] if c["where"] == "cut-out" else f"({c['at'][0]:.2f}, {c['at'][1]:.2f})"
        rad = "SQUARE" if c["square"] else f"{c['r']:.4f}"
        P(f"  {c['piece'].label:22s} {where:36s} {c['stone']:8s}  {c['colors'][0] + ' / ' + c['colors'][1]:16s} {c['angle']:7.2f}   {rad:>8s}     {c['verdict']}")
    P("")
    P("FINDINGS")
    if not res["findings"]:
        P("  none")
    for f in ordered_findings(res):
        P(f"  [{f.severity}] {f.rule} - {f.piece}: {f.title}")
        for ln in f.lines:
            P(f"      - {ln}")
    return "\n".join(out)


SEVERITIES = ("CRITICAL", "WARNING", "CHECK", "NOTE", "INFO")


def once(values):
    """Each value once, in order: '1 1/2", 2"'."""
    return ", ".join(dict.fromkeys(v for v in values if v))


def span(lo, hi):
    return inch((lo + hi) / 2) if hi - lo <= NOT_PARALLEL else f"{inch(lo)}–{inch(hi)}"


def lip_given(r):
    """R3 (Task 84): '3/4"', the lip the templater wrote for a sink whose cut-out is not drawn, or None. Nobody writes a lip for one of EMG's own sinks;
    in a top with a library sink the words may be about another one."""
    sizes = [] if r["piece"].cutouts or r.get("typed") else [v for v in (r.get("written") or {}).get("sizes", []) if v]
    return " and ".join(inch(v) for v in sizes) if sizes else None


def sink_ok(r):
    """What the email's ✓ row says about one sink, or None when a finding asks or warns about it."""
    sk, fit = r["sink"], r.get("fit")
    if fit and fit["level"]:
        return None
    box = f" · box {inch((r['box']['width_front'] + r['box']['width_back']) / 2)}" if r.get("box") else ""
    if sk is None and r["cabinet"].get("color") == "green":
        return None                                      # a green box at the wall: the finding asks (Task 75)
    if sk is None and lip_given(r):
        return f"lip {lip_given(r)}, cut-out not drawn" + box
    if sk is None:
        return (f"EMG sink ({r['typed']})" if r.get("typed") else "EMG sink") + box
    if sk["source"] == "library":
        return own_words(sk)
    if sk["source"] == "drop-in":
        sb = r.get("setback")
        if sb is None:
            return f"drop-in sink, cut-out {size_text(*r['size'])}"
        if sb["island"]:
            return (f"drop-in · {setback_short(sb['front'])} to the {sheet_side(sb['front']['edge'])} edge · "
                    f"{setback_short(sb['back'])} to the {sheet_side(sb['back']['edge'])} edge")
        return f"drop-in · {setback_short(sb['front'])} to the front · {setback_short(sb['back'])} to the wall"
    how = (fit or {}).get("how") or ""
    if "NOT stated" in r.get("verdict", "NOT stated"):
        return None                                      # no lip: the finding asks for it
    lip = lip_words(r.get("written")) if how != "outline" else None
    lip = (lip + (" (from your email)" if r["written"]["email"] else "")) if lip else "sink outline drawn" if how == "outline" else None
    return (lip or "lip given") + (" · on its base" if fit and (fit.get("room") or {}).get("how") == "base" else "") + (
        " · fits" if fit and fit["sink"] is not None else "")


def of_part(t, words):
    """'left end: 1/16" at the sides': what is said of one piece of a full-height splash cut at seams (Task 71)."""
    return f"{t['part']}: {words}" if t.get("part") else words


def seam_groups(res):
    """Task 71: per piece with seams, the seams in words and the pieces they make: [dict(piece (its label as drawn),
    words ('2: left end | strip, strip | right end'), pieces ([dict(name, label, short)]))]. short: what was measured
    on it, on a top; on a full-height splash each has its own block (tall_splashes)."""
    out = []
    for p in {id(sm["piece"]): sm["piece"] for sm in res.get("seams") or []}.values():
        parts = (res.get("cut") or {}).get(id(p)) or []
        if parts:
            mine = [sm for sm in res["seams"] if sm["piece"] is p]
            short = {id(x["piece"]): x["short"] for x in res.get("seam_pieces") or []}
            out.append(dict(piece=p.label, words=seams_words(mine, parts),
                            pieces=[dict(name=q.part, label=q.label, short=short.get(id(q), q.label)) for q in parts]))
    return out


def splash_shown(height):
    """Whether a splash's height is shown on the pictures, in the email and in the post (SPLASH_SHOWN, as it is written)."""
    return SPLASH_SHOWN[0] <= round16(height) <= SPLASH_SHOWN[1]


def checklist(res):
    """The ✓ rows of the email to the templater: each item that is as it should be, with its values, each once. Rows with
    a problem come from the findings (Finding.email); the email shows a ✓ row only where no finding has the item, or beside
    it (email_rows.BOTH). No row has the size of a piece but a splash's height (splash_shown)."""
    out, job = [], res["job"]

    def row(name, value):
        if value:
            out.append(dict(row=name, value=value))
    fine = [r for r in res["rows"] if r.get("verdict") in ("ok", "bar", "bench", "shelf") and r["cab"]]
    row("Seams", "; ".join(x["words"] for x in seam_groups(res)))                       # Task 71
    row("Waterfall", waterfall_words(res.get("waterfalls") or []))
    row("Front overhang", once(overhang_shown(r) for r in fine if r["role"] == "front"))
    row("Exposed end", once(overhang_shown(r) for r in fine if r["role"] == "side"))
    row("Seating", once(span(r["cab"][1], r["cab"][2]) for r in res["rows"] if r.get("verdict") == "seating"))
    row("Island overhang", once(span(sd["min"], sd["max"]) for i in res["islands"] for sd in i["sides"] if sd["min"] is not None))
    row("Raised bar", once((f"{inch(b['wall']['thickness'])} knee wall" if b["how"] == "knee wall beside" else
                            f"{_and([inch(x['mean']) for x in b['past']])} past the knee wall" if b["past"] else "no cabinet line needed")
                           for b in res.get("bars", []) if b["how"] != "shape only"))
    if job["type"] not in ("fireplace", "splash") and res["corners"] and not any(f.email and f.email["row"] == "Corners" for f in res["findings"]):
        row("Corners", "radius where needed")
    sinks = [(r, sink_ok(r)) for r in res["survey"]]
    good = [x for _, x in sinks if x]
    farm = once(farm_words(f) for p in res["pieces"] for f in p.farm)                    # Task 83
    if good or farm:
        n, text = len(good), once(good)
        if n > 1 and text.endswith(" · fits") and len(set(good)) == 1:
            text = text.removesuffix(" · fits") + (" · both fit" if n == 2 else " · all fit")
        row("Sink", "; ".join(x for x in ((f"{n} · " if n > 1 else "") + text, farm) if x))
    row("Cooktop", once(f"cut-out {size_text(*loop_size(lp['poly'], lp['segs'], right_for(p, lp['poly'])))}"
                        for p in res["pieces"] for lp in p.inner_loops if lp["kind"] == "cooktop"))
    if job["type"] == "splash" and any(t["outlet_words"] for t in res.get("talls", [])):     # R9 (Task 45): where each one is
        row("Outlets", "; ".join(of_part(t, t["outlet_words"]) for t in res["talls"] if t["outlet_words"]))
    elif job["type"] != "fireplace":
        sizes = [outlet_size(p, lp) for p in res["pieces"] for lp in p.outlets]
        row("Outlets", ", ".join(f"{sizes.count(s)} × {s}" for s in dict.fromkeys(sizes)))
    row("Range opening", once(range_row(r) for r in res.get("ranges", []) if not r["narrow"]))
    if res.get("talls"):                                         # R9 (Task 45): where each one is, and where to polish
        row("Installation gap", "; ".join(of_part(t, t["gap_fine"]) for t in res["talls"] if t["gap_fine"]))
    else:
        fine = [g["fine"] for g in res.get("gaps", []) if g.get("fine")]
        row("Installation gap", sizes_text(fine) if fine else "")
    row("Polish", "; ".join([of_part(t, t["polish_words"]) for t in res.get("talls", []) if t["polish_words"] != "none"]
                            + [("eased " if fe["hearth"] else "") + inch(fe["polish"])                  # a hearth: eased (Task 47)
                               for fe in res.get("fireplace", []) if fe["polish"] > 1e-6]))
    heights = [inch(x["height"]) for x in res.get("splashes", []) if splash_shown(x["height"])]
    row("Splashes", ", ".join(f"{heights.count(h)} × {h}" for h in dict.fromkeys(heights)))
    fp = res.get("fireplace", [])
    flats = [inch(f["length"]) for fe in fp for f in fe["flats"]]
    row("Flat edge", f"{flats[0]} each end" if len(flats) == 2 and flats[0] == flats[1] else once(flats))
    row("Edge profile", "; ".join(f"{profile_text(fe['profile'], short=True)} {inch(fe['profiled'])} "            # only one the templater
                                  f"({profile_text(fe['profile'], whose='your').split(' (', 1)[1]}"       # names (Task 47)
                                  for fe in fp if fe["profiled"] > 1e-6 and not fe["profile"].get("open")))
    row("Mitered edges", mitered_words(res["joints"]))                                  # drawn purple: 45°, two sides (Task 53, Task 80)
    return out


def ordered_findings(res):
    """Findings in report order: by severity, and in the order the rules found them within one severity."""
    order = {s: i for i, s in enumerate(SEVERITIES)}
    return sorted(res["findings"], key=lambda f: order.get(f.severity, 9))


def piece_number(res, f):
    """Which of the JSON's `pieces` a finding is about, from 0: two pieces can have one size, so one name; then the nearer to its place.
    None for the drawing as a whole."""
    same = [(q.poly.distance(Point(f.at)) if f.at is not None else 0.0, k) for k, q in enumerate(res["pieces"]) if q.label == f.piece]
    return min(same)[1] if same else None


def to_dict(res):
    """The result as plain JSON-ready data. 'report' is exactly the text report."""
    fs = ordered_findings(res)
    counts = {s: 0 for s in SEVERITIES}
    for f in fs:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    job = res["job"]
    return dict(
        version=VERSION,
        job=dict({k: job[k] for k in ("name", "customer", "area", "type")}, type_guessed=bool(job.get("guessed")),
                 type_from=job.get("found")),
        pieces=[dict(label=p.label, kind=p.shown) for p in res["pieces"]],
        outline_gaps=[gap_json(g) for g in res["data"].get("gaps", [])],
        unchecked=[dict(name=None if t["lone"] else t["name"], at=[round(v, 3) for v in t["at"]], short=not_checked(t))
                   for t in res["data"].get("unchecked", [])],
        findings=[dict(id=f"F{i}", rule=f.rule, severity=f.severity, piece=f.piece, piece_no=piece_number(res, f), title=f.title,
                       lines=[str(x) for x in f.lines], at=[round(f.at[0], 3), round(f.at[1], 3)] if f.at is not None else None, email=f.email)
                  for i, f in enumerate(fs, 1)],
        counts=counts,
        polish_returns=[returns_json(r) for r in res["returns"]],
        sink_cabinets=[{k: (round(v, 3) if isinstance(v, float) else v) for k, v in c.items() if not k.startswith("_")}
                       for c in sink_cabinets(res["survey"])],
        islands=[dict(piece=i["piece"], sides=[{k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}
                                               for s in i["sides"]]) for i in res["islands"]],
        notes=list(res.get("notes") or []),
        farm_sinks=[dict(piece=p.label, wide=round(f["wide"], 3), deep=round(f["deep"], 3), short=farm_words(f),
                         reveal={name: [round(v, 3) for v in r] if r else None for name, _, r in farm_sides(f)}) for p in res["pieces"] for f in p.farm],
        seams=[seam_json(sm) for sm in res.get("seams", [])],
        seam_groups=seam_groups(res),
        setbacks=[setback_json(r) for r in res.get("setbacks", [])],
        splashes=[dict(piece=x["piece"].label, length=round(x["length"], 3), height=round(x["height"], 3), short=x["short"])
                  for x in res.get("splashes", [])],
        range_openings=[range_json(r) for r in res.get("ranges", [])],
        big_overhangs=[big_json(b) for b in res.get("bigs", [])],
        cabinet_line_steps=steps_json(res.get("rows", [])),
        dishwasher_lines=dishwashers_json(res.get("rows", [])),
        raised_bars=[bar_json(b) for b in res.get("bars", [])],
        loose_outlines=[loose_json(o) for o in res["data"].get("loose", [])],
        install_gaps=install_gaps_json(res.get("gaps", [])),
        fireplace_edges=[fireplace_json(fe) for fe in res.get("fireplace", [])],
        tall_splashes=[tall_json(t) for t in res.get("talls", [])],
        cutout_list=cutout_list(res),
        sink_walls=[sink_wall_json(w) for w in res.get("sink_walls", [])],
        checklist=checklist(res),
        facts=safe_facts(res),
        report=report(res),
    )


def install_gaps_json(gaps):
    """The fine installation gaps, one entry per top and size: '1/8" on the 55 3/16" top (left and bottom edges)'."""
    out = []
    for p in {id(g["piece"]): g["piece"] for g in gaps}.values():
        mine = [g for g in gaps if g["piece"] is p and g.get("fine")]
        for z in sorted({g["fine"] for g in mine}):
            names = [g["side"].name for g in mine if g["fine"] == z]
            out.append(dict(piece=p.label, gap=round(z, 3), size=gap_text(z), edges=names,
                            short=f"{gap_text(z)} on the {p.label} ({join_names(names)})"))
    return out


def returns_json(r):
    """A return as plain data: lengths in inches to 1/1000, internal keys left out."""
    def num(v):
        return None if v is None else round(v, 3)
    c = r["corner"]
    return dict(piece=r["piece"], side=r["side"], onto=r["onto"], color=r["color"], after=r["after"], straight=num(r["straight"]),
                corner={"radius": num(c["radius"])} if isinstance(c, dict) else c, corner_r=num(r["corner_r"]),
                depth=num(r["depth"]), red=num(r["red"]), wall_end_mark=r["wall_end_mark"],
                point=[num(r["point"][0]), num(r["point"][1])], black=r["black"], match=r["match"],
                match_depth=num(r["match_depth"]), short=return_short(r))


def return_short(r):
    """How much to polish, in a few words for the chat: '3"', 'drawn black, 1" if polished?' ..."""
    if r["black"]:
        txt = f"drawn black, {inch(r['depth'])} if polished?"
    elif r["corner"] == "black":
        txt = f"{inch(r['straight'])} straight, corner drawn black"
    elif r["depth"] is not None:
        txt = inch(r["depth"])
    else:
        txt = f"{inch(r['straight'])} straight"
    return txt + (" (flat polish)" if r["color"] == "yellow" else "")


# ----------------------------------------------------------------------------
# the facts of a template: what the CNC check needs to know of the drawing (2026-12-13)
# ----------------------------------------------------------------------------
FACTS_VERSION = 1          # raise it when a field changes its meaning: a job record keeps facts made by older versions


def _xy(p):
    return [round(float(p[0]), 6), round(float(p[1]), 6)]


def seg_json(s):
    """One line, arc or circle as drawn, in its direction of travel round its outline."""
    if s.kind == "CIRCLE":
        return dict(kind="circle", color=s.color, centre=_xy(s.center), radius=round(s.r, 6))
    d = dict(kind="line" if s.kind == "LINE" else "arc", color=s.color, p0=_xy(s.p0), p1=_xy(s.p1))
    if s.kind == "ARC":
        d.update(centre=_xy(s.center), radius=round(s.r, 6), ccw=not s.flipped)
    return d


def rect_size(poly):
    """The sides of the smallest rectangle round a shape, the longer first."""
    q = list(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    e1, e2 = dist(q[0], q[1]), dist(q[1], q[2])
    return [round(max(e1, e2), 4), round(min(e1, e2), 4)]


def corner_vertex(c):
    """Where the two edges of a corner meet: the corner itself when it is square; for a radius, the point where the
    lines through the two ends of its arc cross (the corner as it would be with no radius)."""
    s = c["arc"]
    if s is None:
        return c["at"]
    p, u, q, v = s.p0, s.tangent(False), s.p1, s.tangent(True)
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-9:
        return c["at"]
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
    return (p[0] + u[0] * t, p[1] + u[1] * t)


def corner_json(c):
    """A corner for the facts. needs_radius: R6 asks for a radius at this place (corner_asks), whatever is drawn there."""
    asks = c.get("asks")
    return dict(at=_xy(c["at"]), vertex=_xy(corner_vertex(c)), stone=c["stone"], radius=round(c["r"], 6), square=bool(c["square"]),
                turn=round(c["turn"], 2), colors=list(c["colors"]), needs_radius=asks == "flag" and c.get("verdict") != "not judged",
                asks=asks, r6=c.get("verdict"))


def strip_corners(p):
    """The corners of a splash strip, which R6 leaves out: listed for the facts, none of them asked for a radius."""
    rows = []
    for c in loop_corners(p.segs, chain_ccw(p.segs)):
        c.update(stone="outside" if c["convex"] else "inside", colors=(c["before"].color, c["after"].color), asks="splash strip",
                 verdict="not checked")
        rows.append(c)
    return rows


CUTOUT_WORD = {"outlet": "outlet", "sink": "sink cut-out", "cooktop": "cooktop cut-out", "drop-in": "drop-in sink cut-out",
               "cut-out": "cut-out", "library": "sink cut-out", "hole": "hole"}


def cutout_loops(data, p):
    """Every cut-out of a piece as the facts list it, in their order (the order gives their ids, p1c1 ...): the closed
    loops drawn inside it, then the sinks placed from the library, then the round holes drawn as circles (Task 63: the
    templater's four 1 3/8" holes on a niche, which the CNC programmer cut; before, the CNC check took them for cut-outs
    the templater had not drawn): [(kind, label, segs, polygon, colours)]."""
    loops = [(lp["kind"], CUTOUT_LABEL[lp["kind"]], lp["segs"], lp["poly"], lp["colors"]) for lp in p.inner_loops]
    loops += [("library", f"library sink '{layer.replace('_', ' ')}'", ch, chain_polygon(ch), sorted({s.color for s in ch}))
              for layer, ch in library_loops(data, p)]
    loops += [("hole", f"hole {inch(2 * h.r)} round", [h], Point(h.center).buffer(h.r, quad_segs=32), [h.color])
              for h in sorted(p.holes, key=lambda h: (round(h.center[0], 3), round(h.center[1], 3)))]
    return loops


def cutout_number(rows):
    """Task 46: each cut-out's name on its piece, numbered per kind left to right as drawn ('outlet 1', 'outlet 2' ...):
    rows are dict(kind, x (its centre's x), id); returns {id: name}. The CNC check numbers them the same from the facts."""
    out, counts = {}, {}
    for r in sorted(rows, key=lambda r: (r["x"], r["id"])):
        w = CUTOUT_WORD.get(r["kind"], "cut-out")
        counts[w] = counts.get(w, 0) + 1
        out[r["id"]] = f"{w} {counts[w]}"
    return out


def cutout_list(res):
    """Task 46: every cut-out drawn on every piece, as the job reader and the CNC check name it: [dict(piece (its label),
    id (as in the facts: p1c3), kind, name ('outlet 1'), size, centre (from the piece's left end to its centre, in), above
    (on a full-height splash, from the counter to its bottom; else None))]."""
    out, cut = [], res.get("cut") or {}
    for k, p in enumerate(res.get("wholes") or res["pieces"], 1):       # (the facts' own numbers: Task 71)
        rows = []
        for j, (kind, _, segs, poly, _) in enumerate(cutout_loops(res["data"], p), 1):
            b, c = poly.bounds, poly.centroid
            q = next((q for q in cut.get(id(p)) or [] if q.poly.contains(c)), p) if p.tall else p     # the piece between seams it is in
            rows.append(dict(piece=q.label, id=f"p{k}c{j}", kind=kind, x=c.x, centre=round(c.x - q.bbox[0], 3),
                             above=round(b[1] - p.bbox[1], 3) if p.tall else None,
                             size=outlet_size(p, dict(poly=poly, segs=segs)) if kind == "outlet" else size_text(*rect_size(poly))))
        names = cutout_number(rows)
        out += [dict(piece=r["piece"], id=r["id"], kind=r["kind"], name=names[r["id"]], size=r["size"], centre=r["centre"], above=r["above"])
                for r in rows]
    return out


def facts(res):
    """The facts of one template as plain data (2026-12-13): what the CNC check needs to find each piece of a saw program
    in the templater's drawing, and to check the program against it. Everything here is read from the DXF and its email
    by the rules above and from nothing else, so a job record can keep it and the DXF is never read a second time.
        job             customer, area and type, as told here
        corner_rule     R6's figures: what counts as a corner, and from what radius a corner is no longer square
        pieces          every piece: its outline as drawn (lines and arcs in order round the piece, each with its
                        colour), its kind (top, splash strip, apron, waterfall, full-height splash, fireplace piece; of an apron or a
                        waterfall also `strip`: whether it is drawn as a plain strip) and its size; every
                        corner (where, inside or outside, its radius, the colours of its two edges, and whether R6 asks
                        for a radius there); every cut-out with its outline, its colours, what it is taken for and its
                        corners; the sink cabinet boxes with their lines as drawn and the way they face; centre marks
        seams           per piece, the seams the templater drew across it (Task 58): p0 and p1 as drawn (a seam may stop
                        short of an edge), its length and what it crosses; the CNC check splits the piece there, so the
                        CNC programmer's pieces cut at the seams are found in it
        black_outlines  the closed black outlines that are not pieces: a tall splash to come, a knee wall
        wall            what goes on the wall behind the sinks, as the drawing and the email tell it (R3w): behind
                        ("stone", "tile" or None: not known) and how it is known
    Lengths in inches; points as [x, y] in the drawing's own coordinates, rounded to a millionth."""
    data, job, pieces = res["data"], res["job"], res.get("wholes") or res["pieces"]
    rows, setbacks = res.get("corners") or [], res.get("setbacks") or []
    if any(p.part for p in res["pieces"]):       # a full-height splash cut at seams: the corners of the splash as drawn (Task 71)
        rows = corner_survey(data, pieces, tall=True)
    cabs = sink_cabinets(res.get("survey") or [])
    said = {id(c["_row"]["cabinet"]): c["kind"] for c in cabs}
    sink_rows = {id(c["_row"]["cabinet"]): c["_row"] for c in cabs}

    def walls_of(p):
        mine = [g for g in res.get("gaps") or [] if g["piece"] is p or p.poly.contains(g["piece"].poly.representative_point())]
        return list({id(s): s for g in mine for s in (g.get("far") or (g["piece"].wall_lines if g.get("gap") else ()))}.values())

    def side(v):
        return dict(min=round(v["min"], 4), max=round(v["max"], 4), left=round(v["left"], 4), right=round(v["right"], 4),
                    color=v["edge"].color, overhang=bool(v.get("overhang")))
    out = []
    for k, p in enumerate(pieces, 1):
        pid = f"p{k}"
        mine = [c for c in rows if c["piece"] is p]
        corners = strip_corners(p) if p.kind == "splash" else [c for c in mine if c["where"] == "outline"]
        loops = cutout_loops(data, p)
        cuts = []
        for j, (kind, name, segs, poly, colors) in enumerate(loops, 1):
            handles = {s.handle for s in segs}
            c = poly.centroid
            sb = next((r for r in setbacks if r["piece"] is p and dist(r["at"], (c.x, c.y)) < 1e-6), None)
            front = front_for(p, poly)
            cuts.append(dict(id=f"{pid}c{j}", kind=kind, name=name, colors=list(colors),
                             polished=kind not in RED_CUTOUTS and not (kind == "hole" and set(colors) == {"red"}),
                             area=round(poly.area, 3), size=rect_size(poly), at=_xy((c.x, c.y)),
                             into=_xy((-front.normal[0], -front.normal[1])) if front is not None else None,
                             setback=dict(front=side(sb["front"]), back=side(sb["back"]), island=bool(sb["island"])) if sb else None,
                             outline=[seg_json(s) for s in segs],
                             corners=[corner_json(x) for x in mine if x["where"] == "cut-out" and x["before"].handle in handles]))
        boxes = []
        for j, cab in enumerate(p.sink_cabinets, 1):
            pts = list(cab["poly"].exterior.coords)
            b = dict(id=f"{pid}b{j}", color=cab["color"], cooktop=bool(cab.get("cooktop")), area=round(cab["poly"].area, 3),
                     what=said.get(id(cab)) or ("cooktop cabinet" if cab.get("cooktop") else None),
                     lines=[[_xy(a), _xy(z)] for a, z in zip(pts, pts[1:])])
            b.update(lip_of(sink_rows.get(id(cab))))      # the sink's lip and the stone over it, as the templater gave them (Task 52)
            bx = box_size(p, cab)
            if bx:                       # how the cabinet faces: its two side panels, left and right seen from the front
                b.update(panels=[[_xy(q) for q in bx["left_panel"]], [_xy(q) for q in bx["right_panel"]]],
                         width_front=round(bx["width_front"], 4), width_back=round(bx["width_back"], 4),
                         depth=round((bx["depth_a"] + bx["depth_b"]) / 2, 4), into=_xy(bx["n_in"]), right=_xy(bx["right"]))
            boxes.append(b)
        kind = ("fireplace piece" if job["type"] == "fireplace" else "full-height splash" if p.tall
                else p.hangs or ("splash strip" if p.kind == "splash" else "top"))
        out.append(dict(id=pid, label=p.label, kind=kind, **({"strip": p.kind == "splash"} if kind in HANGING else {}),
                        what=p.fp or None, island=is_island(p), area=round(p.poly.area, 3),
                        size=rect_size(p.poly), bbox=[round(v, 4) for v in p.bbox], at=_xy(centre(p)), ccw=chain_ccw(p.segs),
                        outline=[seg_json(s) for s in p.segs], corners=[corner_json(c) for c in corners], cutouts=cuts,
                        sink_boxes=boxes, centre_marks=[_xy(pt["p"]) for pt in data["points"] if p.poly.contains(Point(pt["p"]))],
                        centre_lines=[[_xy(s.p0), _xy(s.p1)] for s in p.centerlines],
                        wall_lines=[seg_json(s) for s in walls_of(p)],       # his black lines behind its red edges: the finished wall (Task 85)
                        seams=[dict(p0=_xy(sm["seg"].p0), p1=_xy(sm["seg"].p1), length=round(sm["length"], 4), crosses=list(sm["crosses"]),
                                    **({"between": list(sm["between"])} if sm.get("between") else {}))       # Task 71: the two pieces it parts
                               for sm in res.get("seams") or [] if sm.get("piece") is p]))
    blacks = []
    for k, o in enumerate(data.get("loose", []), 1):
        c = o["poly"].centroid
        blacks.append(dict(id=f"b{k}", what="knee wall" if o["what"] else "tall splash to come" if o.get("tall") else None,
                           text=o["what"] or (tall_text(o) if o.get("tall") else None), rect=bool(o["rect"]),
                           area=round(o["poly"].area, 3), size=[round(o["long"], 4), round(o["short"], 4)], at=_xy((c.x, c.y)),
                           outline=[seg_json(s) for s in o["segs"]]))
    return dict(facts_version=FACTS_VERSION, checker=VERSION,
                job=dict({k: job[k] for k in ("name", "customer", "area", "type")}, type_guessed=bool(job.get("guessed")),
                         type_from=job.get("found")),
                corner_rule=dict(min_turn=CORNER_MIN_TURN, max_radius=CORNER_MAX_RADIUS, min_radius=MIN_RADIUS),
                pieces=out, black_outlines=blacks,
                wall=dict(behind=(res.get("behind") or (None, ""))[0], how=(res.get("behind") or (None, ""))[1]))


def safe_facts(res):
    """The facts, or why they could not be made. A fault here must never fail the check of a template."""
    try:
        return facts(res)
    except Exception as exc:              # noqa: BLE001
        return dict(facts_version=FACTS_VERSION, checker=VERSION, error=f"{type(exc).__name__}: {exc}"[:200])


def read_crm(path):
    """--crm: what the service read in Moraware for this drawing. A file that cannot be read is no input, never a fault."""
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(got, dict):
        return None
    return {k: " ".join(str(got[k]).split())[:300] for k in ("backsplash", "line", "unsure", "sink", "sink_room") if got.get(k)}


def main(argv):
    """template_check.py <dxf> [email.txt] [--json | --facts] [--crm crm.json] [--beside other.dxf ...]

    --json: the whole result as data, with the facts of the template in its 'facts' block; --facts: only those facts.
    --crm: what the service read in Moraware for this drawing ({"backsplash": "...", "line": "Moraware: ...", "sink": "...", "sink_room": "..."}).
    --beside: another drawing of the same email, once for each: a mitered edge's other side can be there (R10)."""
    crm, beside = None, []
    while "--beside" in argv:
        k = argv.index("--beside")
        beside += argv[k + 1:k + 2]
        argv = argv[:k] + argv[k + 2:]
    if "--crm" in argv:
        k = argv.index("--crm")
        if k + 1 >= len(argv):
            print(main.__doc__, file=sys.stderr)
            return 2
        crm = read_crm(argv[k + 1])
        argv = argv[:k] + argv[k + 2:]
    as_json, as_facts = "--json" in argv, "--facts" in argv
    args = [a for a in argv if a not in ("--json", "--facts")]
    if not args:
        print(main.__doc__, file=sys.stderr)
        return 2
    subject = email = None
    if len(args) > 1:
        subject, email = read_email(args[1])
    res = run(args[0], email, subject, crm, beside)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # the report is UTF-8 everywhere (-I ignores PYTHONIOENCODING)
    print(json.dumps(safe_facts(res), indent=1) if as_facts else json.dumps(to_dict(res), indent=1) if as_json else report(res))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
