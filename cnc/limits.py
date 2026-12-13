"""The figures the shop set or agreed to, and the tolerances of the checks. One place, each with its source.

"The shop" is the shop's owner; the dates are the days he gave the figure. A figure marked "not confirmed" was put in
by the planning side and is waiting for his word.
"""

# ---------------------------------------------------------------------------------------------------------------------
# A2: the waterjet must come to the edge slowly (the shop, 2026-12-12 21:14: "It start cutting with waterject right on
# the edge of the hole of oval sink outer edge and stone can chip so we always need a piece so waterjet will come
# slowly to the edge.")
# ---------------------------------------------------------------------------------------------------------------------
PIERCE_MIN = 0.5            # in from the finished edge to where the first run starts. NOT CONFIRMED by the shop: the
                            # planning side's figure; the CNC programmer's own pierces sit about 1 1/4" away
SMALL_HOLE = 1.25           # in across: a hole smaller than this has no room for PIERCE_MIN, so the run starts at its centre
SMALL_HOLE_CENTRE = 0.0625  # in: how far from the centre that start may be

# ---------------------------------------------------------------------------------------------------------------------
# A3: pieces too close for two blade cuts (the shop, 2026-12-12 21:14: "Very often [the CNC programmer] places pieces
# in the lay out too close to each other and when blade start cutting and approaching area where the 2 pieces are too
# close it may slide away."). His OK to 5/8": 2026-12-12 23:23.
# ---------------------------------------------------------------------------------------------------------------------
CLOSE_WARNING = 0.625       # in: pieces closer than this, side by side for CLOSE_MIN_SIDE or more -> WARNING
CLOSE_MIN_SIDE = 12.0       # in side by side
CLOSE_MIN_SHARE = 0.5       # the blade cuts along both edges on at least this share of that
CLOSE_MIN_BLADE = 3.0       # in: a stretch with the blade on both edges shorter than this is not counted
CLOSE_PARALLEL = 0.02       # the sine of the angle between two facing edges: about 1 degree
CLOSE_MIN_OVERLAP = 1.0     # in: two edges are side by side when they run along each other this far
CLOSE_LOOK = 2.0            # in: pieces further apart than this are not looked at
CLOSE_EDGE_MIN = 1.0        # in: a straight edge shorter than this is not looked at
CLOSE_SHARED_TOL = 0.006    # in: "exactly one blade apart" is the blade's width within this ...
CLOSE_SHARED_EVEN = 0.01    # ... and the same at both ends within this
CLOSE_OVERLAP_TOL = 0.005   # in: under two blades less this, the two slots overlap -> CRITICAL
CLOSE_TOOL_REACH = 0.12     # in: a cut within this of an edge cuts that edge
CLOSE_TOOL_MIN = 0.2        # in of an edge under a cut before the cut counts for it

# ---------------------------------------------------------------------------------------------------------------------
# A4: save the left-over (the shop, 2026-12-12 21:14: "whenever there is a piece at least 36" by 23" that can be saved
# we need to avoid cut so agent will need to check the lay out and measure possible left overs pieces and then check
# if he programmed that way that blade will stop and switch to waterjet.")
# ---------------------------------------------------------------------------------------------------------------------
LEFTOVER = (36.0, 23.0)     # in: a left-over worth saving, either way round
LEFTOVER_GRID = 0.25        # in: the grid the free rectangle is looked for on, parallel to the table
LEFTOVER_EDGE = 0.25        # in in from the slab's edge
LEFTOVER_KEEP = 0.05        # in round a shape that is in the layout and not cut by this program
LEFTOVER_CUT = 0.03         # in round a cut
LEFTOVER_INSIDE = 0.5       # in: a blade slot counts when it runs this far into the rectangle
LEFTOVER_HIT = 0.05         # sq in of the slot inside it

# ---------------------------------------------------------------------------------------------------------------------
# A7: no open lines (the shop, 2026-12-12 21:14: "sometime [the templater] leave sone lines disconnected - and [the CNC
# programmer] can miss it too so agent must be sure that all line are connected and there are not interruptions.")
# ---------------------------------------------------------------------------------------------------------------------
OPEN_END = 0.002            # in: an end that meets no other end within this is open

# ---------------------------------------------------------------------------------------------------------------------
# A8: a piece laid too close to the edge of the slab (the shop, 2026-12-12 22:15: "when [the CNC programmer] places
# piece need to be cut very close to the edge of the slab ... when we were cutting blade went off. it was passing to
# close to the edge of the slab."). His OK to 1/4" and 1/2": 2026-12-12 23:23.
# ---------------------------------------------------------------------------------------------------------------------
EDGE_CRITICAL = 0.25        # in from the piece's edge to the slab's edge, along EDGE_MIN_RUN or more -> CRITICAL
EDGE_WARNING = 0.5          # under this -> WARNING
EDGE_MIN_RUN = 3.0          # in: the blade must run along the slab edge at least this far (a cut that leaves through
                            # the edge at a steep angle does not count)
EDGE_ALONG = 20.0           # degrees: a cut within this of the slab edge runs along it
EDGE_STEP = 0.1             # in between the points looked at along a cut
EDGE_OFF_SAY = 0.5          # in: "part of the blade is off the slab for ..." is said from this length on
EDGE_NEAR = 1.0             # in: a piece's edge this near the slab edge is "on that side"
EDGE_SIDE = 1.5             # in: a point this near a side of the slab's bounding box is on that side
HAND_DRAWN_POINTS = 9       # a slab outline with this many points or fewer, its size on a 1/4" grid, was drawn by hand

# ---------------------------------------------------------------------------------------------------------------------
# the checks of the program against the layout, and the order of the cuts (tolerances of the model, from the prototype
# of 2026-12-12 run on the ten sample programs)
# ---------------------------------------------------------------------------------------------------------------------
BLADE_LINE_TOL = 0.01       # in: C6, a blade line this far from half a blade outside its edge makes the piece the wrong size
BLADE_LINE_LOOK = 0.3       # in: the edge a blade cut belongs to is the nearest parallel one within this
BLADE_LINE_MIN = 1.0        # in: a blade cut shorter than this is not judged
SLOT_INTO = 0.002           # sq in: C1, a slot that covers this much of a piece cuts into it
SLOT_SHRINK = 0.01          # in: a piece is taken this much smaller, so that a slot along its edge does not count
SLOT_PROBE = 2.0            # in: how far straight ahead of a slot's end the room is measured
ON_PIECE_SHRINK = 0.02      # in: C2 and C3, a point this far inside a piece's outline is on the piece
JET_SIDE_MIN = 0.3          # in: C3, a stretch shorter than this (a lead-in from a slot) is not judged
JET_SIDE_PROBE = 0.03       # in to the side of the programmed path where the jet's side is looked up
OUTSIDE_SLAB = 0.05         # sq in: C5, a piece with this much outside the slab outline is outside it
CUT_TOL = 0.02              # in: a cut is taken this much wider than the tool when its marks are joined up
FREE_LEFT = 0.15            # in: an outline is cut free when less than this of it is still not cut through
WORKS_ON = 0.3              # in: a cut works on an outline when this much of it runs along the outline
WORKS_REACH = 0.05          # in beside the tool's own half width
IN_SLOT = 0.01              # in: a run starts in a slot when its start is this near the slot
AT_PIERCE = 0.02            # in: a run starts at a pierce when its start is this near it
ON_SLAB_EDGE = 0.05         # in: a cut that starts this near the slab outline starts at the slab's edge
SAME_END = OPEN_END         # in: two ends of lines this near each other are one corner

# ---------------------------------------------------------------------------------------------------------------------
# the program
# ---------------------------------------------------------------------------------------------------------------------
USUAL_THICKNESS = 1.25      # in (3 cm stone): what the checks take when the program gives no thickness (P1 says so)
MAX_STEPS = 2000            # a real program has a few dozen cuts; one with more than this is refused (untrusted input)
