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
WAY_OUT = 0.05              # in: where a waterjet run goes off, the jet's middle is this far or more from every finished edge (Task 73;
                            # the shop, 2026-12-22: "it looks like waterjet always goes a little bit away after it finishes the cut - so we
                            # need to check it for every waterjet cut so it safely going away"; measured in 303 programs: 1/16" is usual,
                            # the least 0.054")
WAY_OUT_TOUCH = 0.005       # in: ... and on its way there it cuts no deeper than this into a finished piece
SMALL_HOLE = 1.25           # in across: a hole smaller than this has no room for PIERCE_MIN, so the run starts at its centre
SMALL_HOLE_CENTRE = 0.0625  # in: how far from the centre that start may be
JET_ON_EDGE = 0.02          # in: a waterjet run of a cut-out that starts this close to its edge starts on it (Task 51; the shop,
                            # 2026-12-16: "If there is no pierce and waterjet starts drilling right on the edge then it is a
                            # critical warning")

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
PASS_ON = 0.01              # in: a blade pass makes an edge where the side of its slot lies within this of it (Task 51:
                            # one pass that makes both edges is a common cut, a NOTE; the shop, 2026-12-16)
PASS_SAMPLE = 1.0           # in between the points along an edge where that is measured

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
LEFTOVER_STAYS = 0.8        # Task 74: no cut goes through the left-over, and one piece of this share of its area or more (and of LEFTOVER
                            # or more) stays: a NOTE, no WARNING (the shop, 2026-12-22, asked whether a blade that only runs its normal 3 to 4
                            # inches into a left-over, with 80% or more of it in one piece, is still a warning: "No, only a note on the sheet")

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
EDGE_WARNING = 0.375        # under this -> WARNING. 1/2" until 2026-12-18 (the shop, on the first WhatsApp reports: 3/8")
EDGE_ON_PIECE = 1 / 16      # in: Task 70 (the shop, 2026-12-18: "Blade already left the actual piece and from that point we dont care
                            # if it is too close to slab outer edge"): only where a piece lies along the slot, within this of its
                            # side, does the slab's edge count; the stretch over waste, before the piece or after it, counts for nothing
EDGE_MIN_RUN = 3.0          # in: the blade must run along the slab edge at least this far (a cut that leaves through
                            # the edge at a steep angle does not count)
EDGE_ALONG = 20.0           # degrees: a cut within this of the slab edge runs along it
EDGE_STEP = 0.1             # in between the points looked at along a cut
EDGE_OFF_SAY = 0.5          # in: "part of the blade is off the slab for ..." is said from this length on
EDGE_NEAR = 1.0             # in: a piece's edge this near the slab edge is "on that side"
EDGE_SIDE = 1.5             # in: a point this near a side of the slab's bounding box is on that side
HAND_DRAWN_POINTS = 9       # a slab outline with this many points or fewer, its size on a 1/4" grid, was drawn by hand

# ---------------------------------------------------------------------------------------------------------------------
# S6: a technical seam (Task 70, the shop, 2026-12-18: "This is tecnhical seam programmed when blade or waterjet just make one
# piece seamed. The only thing is that blade eats some thickness of the material so this eaten thickness must be eqaually added
# to 2 seamed pieces (half and half). So these 2 warnings should not appear at all.")
# ---------------------------------------------------------------------------------------------------------------------
SEAM_GAP_EXTRA = 1 / 32     # in: two pieces facing each other across one cut no wider apart than the blade's slot and this
SEAM_MARK_NEAR = 3.0        # in: a "Seam" the CNC programmer wrote this near the seam's middle line marks it as one

# ---------------------------------------------------------------------------------------------------------------------
# The link: which piece of which of the templater's drawings a piece of the layout is. File names do not say it; the
# shapes do, because the CNC programmer uses the templater's geometry as it is. (Figures of the planning side,
# 2026-12-12, from the samples: the thirteen real matches all fit within 0.001".)
# ---------------------------------------------------------------------------------------------------------------------
FIT_AREA = 0.01             # two outlines whose areas differ by more than this share are not looked at
FIT_MAX = 0.01              # in: the mean distance between the two outlines after the best turn and shift; within this, a match
L_LEG_MIN = 6.0             # in: an inside corner between two edges this long or longer makes a top an L (Task 58's job block)
NOTCH_EXTRA = 1.0           # sq in: a part laid on a piece with the shop's sink cut-out at its seam (Task 58): no more stone than
                            # this may lie outside the part, nor be missing outside the sink cabinet the seam runs through
SAME_FIT = 0.002            # in: two ways of laying a template piece on a piece that fit within this of each other fit equally well
SAME_WORST = 0.005          # ... when the largest distance between the two outlines is also the same within this. (The mean
                            # hardly sees one rounded corner; the largest distance does: a 1/4" radius on a square corner is 0.1".)
EXACT = 0.9                 # a cut-out lands exactly on another when the area they share is this share of the area they cover
STRIP_WIDE = 8.0            # in: a plain rectangle up to this wide is a splash strip. A strip fits any strip of its size, so it
                            # is linked only to a template another piece of the program is linked to, or whose customer's
                            # name is in the program's name
LANDS_ON = 0.5              # a cut-out lands on another when they share this much of the smaller one's area
SAME_PLACE = 0.05           # in, and
SAME_TURN = 0.5             # degrees: a piece that lies this near where an earlier program had it is the same layout posted again

# ---------------------------------------------------------------------------------------------------------------------
# A1: the sink cut-out against the cabinet and the back wall (the shop, 2026-12-12 21:14: "agent needs to give a warning
# when after [the CNC programmer] programs sink and there is less then 2" between the start cut out to the cabinet
# panel."; 22:15: "It is applicable to kitchen. But let`s go down from 6" to 5.5" For the vanity it should give warning
# if it is less than 5" from the back wall to start cut out.")
# ---------------------------------------------------------------------------------------------------------------------
SINK_PANEL_ROOMS = ("kitchen",)                 # where the room to the cabinet panels is judged; a vanity's is reported
# the room for the sink's anchors between its lip and the panel (Task 52; the shop, 2026-12-16, on a sink 1 7/16" from its
# panel: "There is no info from [the templater] on sink lip but agent must assume it is regular sink lip 1". With overhang of counter
# over the sink for about 1/4" then minus 1" lip it will be only 1/4" space to install anchor between lip and cabinet panel").
# The numbers since 2026-12-26, the same as the template check's (R3f): "if the distance between the panel and start sink cut out is
# less than 2 1/8" then it may not enough space for installers to install anchors. It is applicable to undermound sinks with lips 1".
# If the sink is still undermount but sitting on the base then 1 1/8" disrtance is good as installers dont need extra 1" for anchors"
ANCHOR_ROOM = 1.0           # in the anchors need between the sink's lip and the panel: less -> CRITICAL; a sink on its base needs none
SINK_LIP_USUAL = 1.0        # in: the lip taken when the templater gave none
SINK_OVER_USUAL = 0.125     # in: the stone over the sink (the reveal) taken when he drew no sink line
# the back wall (the shop, 2026-12-14: "The minimum distance between undermount start of sink cutout from the back to the
# finished wall ... is 5 3/4". ... in case tall backsllash out of stone goes on the wall or 4" splash then it is gonna be
# 4 1/2" distance between the bakcspalsh and start of cut out and that`s enough for the faucet."; tile: "thickness of the
# tile is normally 3/8 not 1 1/4 like stone"; "Keep 5" for the vanity"; not known: "assume there will stone splash"; and
# the bare studs: since Task 45, 2026-12-15, the wall stays where the templater drew it: he always allows the 1/2" sheetrock)
# The numbers since 2026-12-26 ("Adjust"), from the finished wall, which is the templater's black line ("if there is no black line then
# obviously agent will need to measure from red line"):
SINK_WALL = {"stone": 5.5, "tile": 4.75}        # in, a kitchen: to the back of the cut-out, so that the faucet fits, by what is on the wall
WALL_BLACK = 1.5            # in: his black wall line stands no further behind the red edge than this (as the template check has it)
ON_WALL = {"stone": 1.25, "tile": 0.375}        # in: a stone splash (4", 6" or tall); tile
SINK_WALL_VANITY = 5.0      # in from the finished wall to the back of a vanity's cut-out, whatever is on the wall
ROOM_OF = {"kitchen": "kitchen", "vanity": "vanity"}    # the template checker's job types that are a kitchen and a vanity
VANITY_DEEP = 23.0          # in: with no such type, a piece no deeper than this is a vanity, a deeper one a kitchen
SINK_ENDS = 1 / 32          # in: the two ends of the cut-out's back edge further apart than this from the wall: both are given
UNDER = 0.0005              # in: a distance is under its limit when it is this much under it (5.4996 is 5 1/2")

# ---------------------------------------------------------------------------------------------------------------------
# A10: the cut-outs as the templater drew them, and his notes about them (Task 46, the shop, 2026-12-15: "when [the CNC
# programmer] sends file we need to see clearly that outlet is removed in cutting file")
# ---------------------------------------------------------------------------------------------------------------------
TWIN = 1 / 8                # in: two parts of one top, cut at its seam, this near each other in size cannot be told apart by their
                            # outline: the CNC programmer adds half the blade (0.0675") to a part at the seam (Task 71)
CUTOUT_SAME = 1 / 16        # in: a cut-out is cut as drawn when the program's is the same size and in the same place within this

# ---------------------------------------------------------------------------------------------------------------------
# A9: a radius on every exposed corner (the shop, 2026-12-12 22:15: "another thing which [the CNC programmer] can miss -
# radiuses on exposed sides ( green lines from [the templater's] dxf). ... we must be sure that he added radiuses where
# [the templater] missed it."). Which corners need one is the template checker's rule R6, read from the template's facts;
# from what radius a corner is no longer square is R6's figure too (1/32").
# ---------------------------------------------------------------------------------------------------------------------
CORNER_NEAR = 0.2           # in: a corner of the layout this near a corner of the template is that corner
# Task 74, a piece with no drawing behind it: its corners by the CNC programmer's marks (cnc/corners.py). The shop, 2026-12-22, 14:08:
# "square corners stay square if 2 red lines are connecting, or 2 yellow line, But if 2 green lines a connecting radius must be programmed
# either by [the templater] or by [the CNC programmer]!" The first three are R6's own figures, which the template's facts hand to A9
# where a drawing stands behind the piece; what is not looked at is R6's too
CORNER_TURN = 20.0          # degrees: where an edge turns by less there is no corner
CORNER_ARC = 12.0           # in: an arc with a larger radius is an edge, no corner
CORNER_SQUARE = 1 / 32      # in: a corner with a smaller radius is square
CORNER_STRIP = 6.5          # in: a piece no wider than this is a splash
CORNER_SPLASH = r"bcks?(?![a-z])|splash|full[\s_-]*height|(?<![a-z])fh(?![a-z])"     # ... and one of a program named so ("BCKs_6"), or
                            # with such a note in it
CORNER_FIREPLACE = r"(?<![a-z])fpl?(?![a-z])|fire\s?place|hearth|surround|mantel|firebox"     # the same: a fireplace piece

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
SLOT_STOP_CLEAR = 1 / 16    # in: C1's advice for the chat (Task 43, 2026-12-15): the blade stops so far before the piece that its slot
SLOT_STOP_STEP = 0.25       # ends at least 1/16" short of it, given rounded up to the next 1/4" (a slot of 4 5/16": "stop the blade 4 1/2" before B")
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
# the CNC programmer's dimensions (Task 49): never an outline or an open end
# ---------------------------------------------------------------------------------------------------------------------
DIM_TIPS = 0.005            # in: two arrows are a dimension's when their tips are its number apart within this
DIM_POLISH = 1 / 32         # in: a dimension within this of a polished length the templater drew on the piece says so
DIM_ON_LINE = 0.005         # in: a shaft or an extension line passes this near a tip, or lies this near the arrows' line
DIM_NUMBER_NEAR = 30.0      # in: a dimension's number stands no further than this from the line between its tips
DIM_ANGLE = 1.0             # degrees: a shaft runs along the arrows' line, an extension line across it, within this
ARROW_STYLE = (4.0, 1.334)  # in: the arrowhead the CNC programmer's CAM draws: this long and this wide (an arrow with no
ARROW_STYLE_TOL = 0.02      # number is a dimension's only in this style, within this, on a shaft of its own)
ARROW_SHAPE = (1.0, 6.0, 0.1, 0.6)    # an arrowhead with a number: long within these, its width this share of its length
DIM_CUT_NEAR = 0.25         # in: a cut of the program this near an arrow's shaft, along half of it, runs along it
DIM_LEADER = 3              # lines, and
DIM_LEADER_LONG = 12.0      # in at most: a shaft goes on as a leader toward its number (an elbow) that ends free
# a remnant drawn on the piece layers (Task 63, a job of the CNC programmer's of 2026-12-16: a remnant with no slab
# number, its outline and five boxes on its edge drawn with the pieces): a closed outline that shares this much of its
# outline with the biggest one's, and along which the program cuts less than this share of its own, is a box marked on
# the remnant (`lay.slab_marks`), never a piece
SLAB_MARK_SHARED = 1.0      # in
SLAB_MARK_CUT = 0.25

# ---------------------------------------------------------------------------------------------------------------------
# stone already cut from this slab (Task 49): an outline of this layout that an earlier program had at the same place and cut
# ---------------------------------------------------------------------------------------------------------------------
GONE_SAME = 0.01            # in: the same outline at the same place: its box within this, each side
GONE_AREA = 0.005           # ... and its area within this share
GONE_AT = 0.01              # in: an earlier record of the older kind (no outlines): its centre within this
GONE_AGAIN = 0.85           # a piece over this share of the larger of itself and a piece cut before at that place is that
                            # piece programmed again (A11 INFO), not a piece over stone cut out (A11 CRITICAL)
# Task 78 (2026-12-23: a left-over that lay the other way round on the table; the seven pieces cut from it two days before were taken for stone
# still to cut, three false CRITICALs): the layout is also looked at turned by 180 degrees about the slab's middle, as a whole
GONE_TURNED = 2             # this many outlines or more lie, turned, on pieces one earlier program cut, and more than do not turned

# ---------------------------------------------------------------------------------------------------------------------
# a cut-out drawn by the template program on its own layer (Task 51: an oval sink on GREEN_EASED, the shop, 2026-12-16)
# ---------------------------------------------------------------------------------------------------------------------
TEMPLATE_HOLE_JET = 0.1     # in: the waterjet cuts round such an outline when its runs pass this near its edge ...
TEMPLATE_HOLE_SHARE = 0.8   # ... along this share of it or more
TEMPLATE_HOLE_MIN = 1.0     # sq in: a smaller closed shape on those layers is not read
TEMPLATE_PIECE_SHARE = 0.6  # Task 71: cut along this share of it or more ...
TEMPLATE_PIECE_BLADE = 0.25 # ... and along this share with the line of the cut outside it, it is a piece, not a hole
TEMPLATE_PIECE_OFF = 0.02   # in: "outside" (the blade's line runs 0.0675" outside a piece)

# ---------------------------------------------------------------------------------------------------------------------
# A12: what a mitered piece is for, by its shape, when no template says (Task 53, the planning chat's figures)
# ---------------------------------------------------------------------------------------------------------------------
MITER_STRIP = 8.0           # in: narrower than this, mitered along its long side: a mitered edge strip (an apron)
MITER_PANEL_MIN = 12.0      # in: this or more each way, no longer than MITER_PANEL_MAX, one mitered edge: a waterfall or panel
MITER_PANEL_MAX = 48.0
MITER_COUNTER = 18.0        # in deep or more, mitered at an end: the counter's end of a miter joint
# Task 54 (the shop, 2026-12-16): "wherever the job is done in 2 parts (first counters and then backsplashes) then we cut it in
# 2 steps. First counters always, Then backsplashes. ... Another scenario is when we do waterfalls"
COUNTER_DEEP = 18.0         # in deep or more: a counter, the first part of a job (a strip up to STRIP_WIDE deep is a splash)
LATER_WORDS = ("later",)    # a word of the CNC programmer's note inside an outline that leaves it for later ("BCK Later")
LATER_WITHIN = 0.9          # a piece this share of whose area lies on stone left for later is cut from that stone, as meant
TURNED_MAX = 5.0            # degrees: a piece this little off the slab's axes is named by its own size, not its box on the slab
# Task 56 (the shop, 2026-12-16: "ok" to naming every piece by its own size): a piece laid a little turned on the slab is
# named by its size turned with it, never by its box on the slab's axes (its box reads bigger: 0.2 degrees on a 74 5/8"
# piece adds 1/4" across)
OWN_EDGE_MIN = 1.0          # in: the straight edges this long or longer tell which way an outline lies (arcs never do)
OWN_SAME_WAY = 0.05         # degrees: edges this near one direction run the same way
TURN_SHOWN = 0.1            # degrees: an outline turned more than this has its turn in the report's piece list and the record
MITER_NEAR = 0.3           # in: a cut runs along an edge of the templater's drawing when its line is this near it ...
MITER_MIN = 3.0             # ... along this much of it or more (a tilted blade's line lies off the top edge by up to its half slot)

# ---------------------------------------------------------------------------------------------------------------------
# Task 65 (the shop's answers on the CAM's own pictures, 2026-12-17)
# ---------------------------------------------------------------------------------------------------------------------
# an outline the CNC programmer marked as not cut now (the shop: "the left piece ... is not cut right now but will be
# programmed later. Agent should show it as warning but not critical and advise that there will be cuts which may affect
# piece to be cut later as we don't know exact measurments of that piece"): a slot into it is a WARNING. "Later" is the
# planning side's reading of that answer (LATER_WORDS, above); every other outline still to cut stays CRITICAL
LAYOUT_ONLY_WORDS = ("layout only",)    # in a note of his, in any case: "Layout Only", "For Layout Only"
# a piece that is cut from another slab (Task 74; the shop, 2026-12-22, on an outline this program does not cut with such a note in
# it, asked whether cuts may run into it without a warning: "Yes, that stone is free"): "from ... slab", over two lines too
OTHER_SLAB = r"(?<![a-z])from(?![a-z])(?!\s+(this|same|the\s+same)(?![a-z])).*(?<![a-z])slabs?(?![a-z])"      # "from this slab" is none
NOTE_CUT = 0.25             # an outline with such a note in a hole of it or in its notch (not in its own stone) is there for the
                            # layout only when the program cuts along less than this share of its outline
# his edge marks (the shop: "all 4 edges are cut under 45 degree and it is clearly stated as text "MIter" on each edge ... I
# want agent to read such kind of thinga and pull that info ... pain those stone edges into pink or purple")
MITER_MARKS = ("miter", "xmiter")       # the whole text of a mark, in any case; "X" alone is not one (the shop has not said)
MITER_MARK_REACH = 1.0      # in: a mark names the edge its letters are written across, or reach to within this of (the CAM
                            # writes it 0.98" inside the edge, 1.38" tall, towards the edge; an edge moved since is up to 1.4" off)
MITER_MARK_NEAR = 1.0       # in: with no edge that way, the nearest edge within this of where it is written
MITER_MARK_CUT = 0.5        # a marked edge is cut straight when plain cuts run along this share of it or more, and tilted
                            # cuts (the blade or the waterjet at an angle) along less than this share
# two mitered edges that join, cut for two thicknesses of stone (Task 74; the shop, 2026-12-22, asked whether that is a warning: "Yes, a
# warning"): the line of a tilted cut on the top face moves by the difference x tan 45.5 degrees, so the joint does not close
MITER_THICK = 1 / 16        # in: two thicknesses further apart than this (1 1/4" and 1.181" are 0.069" apart)
# an apron's end left long (the shop, on four mitered aprons whose ends the program does not cut: "I knwow we cut it that
# way and everything was ok"): a NOTE, not a WARNING
APRON_WIDE = 3.0            # in: a strip no wider than this, with a mitered long edge, is an apron
APRON_END = 0.3             # in: what is not cut of it lies within this of its end, and the stone left on it within this of its width
# a switch between the blade and the waterjet (the shop: "where the waterjet switches to blade or vice versa - there is
# should not be a warning a note"; "it is not even a note. It is jsut normal fabrication process"): what the switch itself
# causes is no finding. An edge left uncut along its length stays a WARNING (a strip longer than SWITCH_LITTLE)
SWITCH_NEAR = 0.5           # in: this near where one tool stops and the other starts is at the switch
SWITCH_LITTLE = 0.5         # in: stone left on an edge for no more than this, at a switch, is the little stone a switch leaves
SWITCH_ON_LINE = 0.01       # in: a pierce this near a blade cut's slot (to its side) is on the blade's line
# a frame drawn round the pieces (a program of 2026-11-11: a 177" x 51 1/2" outline on a 137" slab, no cut along it, the
# pieces inside it: every piece was read as a cut-out of it, and every cut as a slot into it)
FRAME_CUT = 0.02            # the program cuts along less than this share of a frame's outline
FRAME_OUT = 0.02            # ... and this share of it or more lies outside the slab's own outline
# a mark drawn as two crossed lines (two layouts have the CAM's "X" edge marks as lines on the piece layer, 1 1/4" long: each
# was read as two open outlines; the shop, 2026-12-17: "Sometime I see you confuse some remarks with cutting lines")
CROSS_MARK_MAX = 2.0        # in: each of its two lines is no longer than this ...
CROSS_MARK_MID = 0.05       # ... they are the same length and cross within this of both their middles, and no end meets a line

# ---------------------------------------------------------------------------------------------------------------------
# Task 73: the CNC programmer's words and marks (the shop, 2026-12-22: "I want agent to reflect same text as in asd file - in
# particular where is the seam line and where is the miter"). Measured on 303 programs
# ---------------------------------------------------------------------------------------------------------------------
WRITE_COLOR = 2             # yellow: the colour of a word he typed by hand, as strokes in the layout
WRITE_LONG = 1.5            # in: none of its strokes is longer (the longest measured: 1 1/4"). A yellow line on a piece layer no longer
                            # than this that hangs together with no longer line is writing, never an outline or an open line
WORD_SAME = 0.05            # in: a text of the .asd and one of the layout are the same when they are written this near
WORD_NEAR = 0.6             # in: a word read from strokes and a text of the .asd are one when their middles are this near
MARK_NEAR = 1.75            # in: a mark names the nearest edge within this of its middle (measured: 0.2" to 1.1", the furthest 1.57")
MARK_EDGE_MIN = 1.0         # in: a straight edge shorter than this has no mark on the sheet
MARK_TURNED = 10.0          # degrees off its edge, and off square to it: an X written so stands at a rounded corner, not at an edge
NOTE_LINE_ALONG = 0.1       # in: two texts are two lines of one note when they start this near under each other ...
NOTE_LINE_DOWN = 9.5        # ... and no more than this many letter heights apart (measured: 1.5 to 9)
OPERATOR_WORDS = r"\b(move|use|keep|check|blocks?|remove|pause)\b"      # a note with one of these, or an arrow, is for the operator

# ---------------------------------------------------------------------------------------------------------------------
# Task 73: the joints (the shop, 2026-12-22: "It is the cut under 45 degree. ... It is island with damn waterfall and thickness of the
# stone is 1.25"")
# ---------------------------------------------------------------------------------------------------------------------
JOINT_SAME = 0.25           # in: two mitered edges, or two seam edges, whose lengths differ by no more than this can be one joint
JOINT_FACING = 1.5          # in: ... and they are the two sides of one slot when they lie no further apart than this (measured: 0.5"
                            # to 1.2" between two mitered edges)
JOINT_AWAY = 12.0           # in: a joint with a piece of another program is named from this length on; a shorter one (a strip's end,
                            # the stone behind a sink) only when the same two pieces have two such edges
COPY_SAME = 0.1             # in: two pieces of two programs with the same marked edges on the same sides, all this near in length, are
                            # two copies of one shape (two apartments), not the two sides of a joint
JOB_DAYS = 45               # days: two programs whose names have the same words are of one job when they were sent within this
WHAT_LINES = 5              # the block "What this is": no more lines than this
LEG_MIN, LEG_MAX = 30.0, 44.0      # in across the joint: a piece joined to a top by a miter is a waterfall leg
MITER_DRAWN_MAX = 3.0       # in: the CAM's hatching of a mitered edge lies no further than this from its line (measured: 1.2" and 1.3")
MITER_LINES_MAX = 4000      # lines of such drawings that are looked at (a real layout has 160 at most)

# ---------------------------------------------------------------------------------------------------------------------
# Task 73: a pause of the program (six of 303 programs, 2026-12-22: "Remove leftover - Paused - Press Cycle Start to continue"):
# the operator takes stone off the table and goes on. The planning side's reading of those words, from the six programs
# ---------------------------------------------------------------------------------------------------------------------
PAUSE_CUT = 0.25            # in: a later step cuts a part of the slab when its line runs more than this in it: that part stays
PAUSE_PART = 1.0            # sq in: a smaller part of the slab is not looked at
PAUSE_RIM = 0.05            # in: a part that is off the table is taken this much wider: the rim of its own cuts (CUT_TOL and more, and
                            # less than the narrowest cut, the waterjet's 0.08")
PAUSE_SAY = 10.0            # sq in: waste smaller than this is not named in the operator's line

# ---------------------------------------------------------------------------------------------------------------------
# Task 73: a program that was saved again (cnc/changes.py): what is the same in both saves
# ---------------------------------------------------------------------------------------------------------------------
SAVED_SIZE = 0.0625         # in: a piece has the same size when its width and its height differ by no more than this
SAVED_PLACE = 0.25          # in: ... and lies where it lay when no side of its box moved further than this
SAVED_SHARED = 0.5          # a piece of another size is the same piece when this share of the two boxes is one; a cut that begins or stops
                            # elsewhere on its line the same cut when its ends moved no further than this share of its length
SAVED_NEAR = 1.0            # in: a finding is the same when one of its rule stands this near (measured from its piece)
SAVED_STEP = 0.02           # in: a cut is the same when it runs where it ran, within this ...
SAVED_LEAD = 0.5            # ... but where the waterjet starts and goes off in the waste may move this far
SAVED_THICKNESS = 2.0       # ... and in stone of another thickness the blade may stop, and the waterjet take over, this many times the
                            # difference earlier or later on the same line: the slot past the end of a cut has another length then (at 1 3/8"
                            # it is 0.17" longer than at 1 1/4"). The case: a program saved again for 1 3/8" stone, 14 of its 18 cuts so

# ---------------------------------------------------------------------------------------------------------------------
# the program
# ---------------------------------------------------------------------------------------------------------------------
USUAL_THICKNESS = 1.25      # in (3 cm stone): what the checks take when the program gives no thickness (P1 says so)
MAX_STEPS = 2000            # a real program has a few dozen cuts; one with more than this is refused (untrusted input)
