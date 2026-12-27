# Template check rulebook

What the agent checks when the templater emails template files after a template. Built case by case from the shop's instructions. Last updated 2026-12-26 (rules R0 to R10; the wall limits, R2, are set; seams, cooktops and the cut-out setbacks, R3s, from 2026-12-04; from the shop's notes of 2026-12-07: room for the sink anchors (R3f), the 1/8" installation gap (R4), no radius where two red edges meet (R6), the range opening (R7), black between green edges (R0), overhangs over 8" (R1b), splash heights and the angled wall (R2); from the shop's answers of 2026-12-09 (checker 0.16): no radius on red cut-outs (R6), cooktop or drop-in sink by size (R3), the ends of an overhang (R1), the standard appliance sizes (R7, "Standard sizes"), short red steps at a wall end (R4) and the 1/8" reveal over the sink (R3f, Q19); and fireplace jobs (checker 0.17): told from the email and the shape, no radius, nothing about cabinet lines, no installation gap, flat edge and bevel (R8); and from the shop's notes of 2026-12-10 (checker 0.18): the cabinet line that drops (R1), raised bars (R1r), black outlines that are not pieces (R0) and the AI review's reading of the whole job; and (checker 0.20) no text on a line, and pictures for the email to the templater; and (checker 0.21) the overhang standards (R1, Q5), full-height splashes (R9), the sink lip asked by name and the shop's sinks named on the drawing (R3), and the email to the templater; and from the shop's notes of 2026-12-11 (checker 0.25): the dishwasher line (R1), seating on a peninsula (R1), the tall splash to come (R0), the templater's shorthand, polish and not bevel on a surround (R8), and the email pictures showing what the sheet shows; and from the shop's words of 2026-12-23 (checker 0.43): the sink lip always asked when it is not written, read room by room and never from the drawing (R3), a green box at the wall (R3), and the email that answers the templater; and, the same day (checker 0.44), an installation gap for every wall, always called so (R4), an exposed side of up to 1 1/8" (R1), and one calm look for every picture: no two lines cross, and no piece has its size on it but a splash 2" to 6" tall; and from 2026-12-24 (checker 0.45): each area in one big photo, then zoomed photos of its CRITICALs only, then its checklist, in the email; and the big photos first in the chat; and, the same day (checker 0.46): a purple edge is one of two mitered sides, matched with the other one, and what hangs from a top there is a miter or a waterfall, no splash and no top (R10); and a sink that is not in the middle of its cabinet (R3c); and, the same day (checker 0.47): "miter", never "apron" (R10), and a closed box longer than 48" is the cabinet under the top, not a sink's (R1); and, the same day (checker 0.48): no overhang on a bench, the kitchen's in a laundry, a mud room and beside a range, and the green edge between a wall and a range as the front (R1); and, the same day (checker 0.49): a farmhouse sink in the front edge and its reveal (R3), no installation gap at a waterfall's floor but a warning for a floor line that is too straight (R10), lines that run past their corner, a whole side drawn blue or black, and a top that is not checked because its outline does not close (R0), a small top with two open edges and a cabinet line drawn only in part (R1), and words beside every mark; and, the same day (checker 0.50), from a blind test on 82 older drawings that no version had read: "no overhang added" only where the depth proves it, an exposed side by the whole front it hangs off, curved edges and corners (R1), no question about the job type any more, small pieces of splash, a green line across a top (R0), what the templater wrote is not asked again (R3, R3c), and the same number at several edges in one row; and from the shop's words of 2026-12-26 on eight test emails (checker 0.52): a customer's sink too close to a side panel of its cabinet is a CRITICAL, and whether it sits on its base decides how close it may be (R3f), a sink off the middle of its cabinet is always a warning (R3c), new numbers from the wall to the sink, measured from the templater's black line (R3w), a range's opening in three spots (R7), a short black bit with a ring and its size (R0), no useless number behind an island's sink (R3s), and words at every mark of a photo wherever there is any room; and, later the same day, from the shop's remarks on five more test emails (checker 0.53): no overhang where a top goes round the end of a wall (R1), a farmhouse sink's reveal drawn where it is (R3), the reveal and the lip said beside a sink too close to its panel (R3f), polish without lengths and a tall splash's bare top edge past the upper cabinet (R5), the outlets of a tall splash at one height and 2" from its ends (R9), room for a miter and three heights of a waterfall, whose floor line is no question any more (R10), one zoomed photo for one number at several edges, and what the templater writes later, kept for the CNC check). Developed on 15 real template emails (kept private); job names below are replaced by letters.

## How the agent works

- **DXF is the source of truth.** It is drawn 1:1 in inches. The file does not declare units, so the agent confirms inches on every job by matching the dimension labels to the geometry.
- **PDF** is used only for the title block (project, date, thickness, overhang, remarks) and to confirm it is the same drawing as the DXF.
- **The whole email counts, not just the DXF.** The agent reads the templater's full email, including any photos of the cabinets, and uses common sense before judging the drawing. Example: on *Job A – master* the backsplash stops short because a cabinet stands on the counter in the corner; a photo in the email shows it. On *Job B – bar* the templater's text says a cabinet will be added on the stone, which explains the short backsplash there.
- **The AI review reads the whole job first** (the shop, 2026-12-10: "I need agent to analyze very thoroughly pictures max attached so he can understands the whole idea and not only details").
  - Before it looks at the findings, the review works out the job as a whole from the photos, a picture of each drawing (the markup) and the checker's report: the room and the shape of the counters; which wall each top runs along; what stands where (sink, range or cooktop, dishwasher, fridge, tall cabinets, windows); anything not on base cabinets (a raised bar on a half wall, a ledge, an open end); walls opened up for a full-height backsplash.
  - It names each top the way the checker does, says what it is, and gives the photo that shows it. The post shows this first, under "AI read the job".
  - The templater's shorthand (the shop, 2026-12-11): "N people" is how many people he expects to carry the big pieces, "HLF" the heavy lifting fee, "first floor" or "second floor" where the install is. The review never asks what these mean.
  - Then it uses the reading on the findings: a raised bar the checker only suspects (a CHECK) is lowered to INFO when a photo shows the half wall; when the checker reads a top differently from what the photos show, the review says so plainly. It still never lowers a CRITICAL, and it still writes no measurements: the code drops a top it names wrongly, a photo it was not sent, and any number the checker did not make.
- **Context items are notes, not warnings.** A splash that does not cover a whole wall, or a wall with no splash, is checked against the email and photos first and raised only as a note when nothing explains it.
- **Job type sets the standards.** Read from the area name in the attachment file name. Working list: master, bath, vanity, vanities, powder, guest = vanity; bar, drybar, dry bar, wet bar, bar top = bar (a bar word wins over kitchen: "kitchen dry bar" is a bar, 2026-12-10); kitchen, perimeter, island, pantry = kitchen; laundry, mud room and range (range piece, range area) have the kitchen's overhang, and bench and window seat are a bench (2026-12-24, R1); surround, hearth, fireplace, mantel, firebox = fireplace; full height, fh, tall splash, backsplash, splash = a full-height splash (R9). Shelf, sill, niche, curb, jamb, threshold, ledge and table stand on no cabinet and go as a bench. Any other area name (a customer's, behind the builder's), or none, is no question any more: see [Job type when the file has no area name](#job-type-when-the-file-has-no-area-name) (2026-12-24, checker 0.50). A fireplace job is also told from the email and the shape (R8), and a full-height splash from the email subject (R9).
- **Fireplace jobs** (hearth, surround, mantel) have no cabinets, no sink and no splash. The overhang rule (R1), the sink rule (R3) and, from 2026-12-04, the wall rule (R2) are skipped. The firebox opening is not a sink. From 2026-12-09 (R8) there are also no radius checks, no installation gap and nothing about cabinet lines, and the agent reports the flat edge (yellow) and the bevel (green) on the hearth; from 2026-12-11 a surround's green is the plain polished edge (R8). The agent also tells a fireplace job from the email and the shape (R8).
- **When the agent cannot tell, it asks.** A reading the drawing does not settle is raised as a question, not as a warning.
- **Only the templater's files are checked.** The shop has a second templater who rarely sends templates; his program draws differently (another layout, and colours that mean other things), and the automation does not pass his emails to the agent. One of his jobs, *Job K – kitchen*, is the reference case for the sink fit (R3f), redrawn in the templater's layers as a test copy.

## Layers and layout in the templater's DXF

- `External`: piece outlines, cabinet lines, wall lines, sink cabinet boxes, centre crosses. A sink templated on site is also drawn here, as a closed green loop inside a top.
- One layer per library cutout, named after it (e.g. `Large_Rectangle`). The library block carries its own black lines on that layer: the sink line just outside the green cut line, and the sink's outer edge further out.
- `Dimensions`, `Connector_lines`: labels and their extension lines.
- Exploded view: every stone piece is a closed outline. A backsplash is drawn above the top it belongs to, a side splash beside it. A top can be L-shaped, with two legs in one outline.
- Corner radii are drawn as arcs.
- The tops sit where they go, so a gap between two tops is real: the range opening is 30" on *Job N* and 48" on *Job O* (R7).
- **Seams (2026-12-04).** Usually every stone piece is its own outline. On *Job M – kitchen* the templater drew an L-shaped top as one outline with two straight red lines across it, through the cooktop and through the sink; the email says "Seam on sink and cooktop". The line at the cooktop stops 11/16" short of the front edge, where the front steps out at the cooktop.
- **Cut-outs.** A red cut-out is unpolished: a cooktop or a drop-in sink (the shop, 2026-12-04: "red cut out is always most of the time cook top"; 2026-12-09, on *Job E*: "It is a bar sink. Cook top are always bigger"). The agent tells them apart by size (see "Standard sizes"): 21" or more on the longer side is a cooktop, anything smaller a drop-in sink. A cooktop usually has no box round it (four jobs); *Job E*'s 19 3/4" × 18 1/2" red cut-out, in a 33 1/8" blue box, is a bar sink. An undermount sink is a green loop inside a blue or black sink cabinet box. On *Job M – kitchen* the cooktop is a red cut-out, 29 1/2" × 20 1/2", inside a black box (the cooktop's cabinet), and the sink is a black box with nothing inside: an EMG sink, so the shop adds the cut-out.
- **Stepped front.** On *Job M – kitchen* the front steps out 11/16" for 35 1/2" at the cooktop. One 89 13/16" cabinet line runs behind the whole run, and the cooktop base has its own short front line.
- **Notes on the drawing.** Any text on the drawing that is not a dimension label, a piece label or a lip's size is a note from the templater (e.g. "3/8 in bevel" on the Job G hearth). The agent copies every note word for word into the report and the post, whatever the numbers say; lines stacked as one note are joined with " / ".
- **Splashes are not templated (shop rule).** The templater creates each backsplash and side splash as a plain rectangle.
  - **A short piece of splash** (2026-12-24, checker 0.50) is not three times as long as it is tall, so its shape does not tell: 13 1/8" × 5" and 5 3/4" × 5", beside four 5" splashes, were read as tops, with two CRITICALs and three WARNINGs. Its height tells: a plain rectangle up to 26" long, with nothing of a top's in it, one side of it as tall (within 1/8") as another splash of the drawing. A strip drawn turned is a strip too, and a small red outline of that height is no "outline that does not close".

## Color legend (shop standard)

| Color | Meaning |
|---|---|
| Green | Exposed edge: eased, polished. A green sink cutout is a polished cutout (undermount). |
| Red | Unfinished edge against a wall or panel (whatever the top butts to). This is the line the CNC cuts. A red cut-out is unpolished: a cooktop, a drop-in sink or an outlet (R3). |
| Yellow | Flat polish, appliance edge: a range or other appliance sits against it (either side of a range, against a fridge). On a hearth: the flat edge, and green the eased, polished edge unless the templater names a profile; on a surround or a mantel green is the plain polished edge (R8) |
| Purple (magenta) | A mitered edge, 45°: one of two sides that are joined to each other on site (R10). The shop, 2026-12-16: "the miter edge 45 degree is always purple line"; 2026-12-24: "purple line is mitered edge. So it is always 2 sides and they connect to each other during the install - cut under 45 degree." It is an edge of the piece, not a color outside the legend. A corner where a purple edge meets needs no radius: another piece joins there (R6: "at a mitered edge"); a mitered island with no green edge has no overhang to measure. The other templater's program has the layer ORCHID_MITER for the same. |
| Blue box | Sink cabinet box, where the sink is installed. With a side longer than 48" it is the outline of the cabinet under the top, and its lines are cabinet lines (2026-12-24, R1) |
| Black box | The same as a blue one: a sink cabinet box, or the outline of the cabinet under the top (longer than 48", or half the top or more). The templater sometimes draws one in the other's color; the agent reads both alike and says nothing about it. |
| Black line inside a green edge | Cabinet line |
| Black line outside a red edge | The finished wall as measured. The distance from a sink or a cooktop to the wall is measured to it (R3w, 2026-12-26) |
| Black line just inside a notch in the front edge | The edge of a farmhouse sink; the stone past it is the reveal (R3) |
| Short black line touching the outline | A mark, e.g. where a wall or panel ends and polish stops |
| Black cross on the front | Centre of the sink cabinet |
| Black line through a sink's box, square to the front | The center of the sink (R3c, 2026-12-24). It is no cabinet line |
| Black outline all round a sink cutout, further out than the sink line | The sink's outer edge, as the shop's other templater draws it. The templater never draws a lip: a black line only behind a sink says nothing about it (2026-12-23) |

Any other color on a piece or cutout is reported as unknown. This legend is the templater's; the other templater's program uses colours that mean different things.

## Standard sizes (research, 2026-12-09)

**The shop (2026-12-09):** "Cook top are always bigger, you should know that. Do some research please so you will not ask such stupid questions about cooktops and ranges regular dimensions."

From the makers' guides and installation sheets (Whirlpool, Maytag, KitchenAid, Wolf, JennAir, Summit, Elkay) and two home-store buying guides:

| Item | Common sizes | Countertop cut-out or opening |
|---|---|---|
| Cooktop | 30" and 36" most; also 15", 24", 45", 48" | Smaller than the cooktop. 24": about 22" wide. 30": 28 3/8"–28 15/16". 36": 34 3/8"–34 7/16". About 19"–21" deep. The same size varies by model, up to about 1 1/2". |
| 15" cooktop module | two burners, often paired with a 30" or 36" cooktop | 10 3/4"–14 1/2" wide × 19"–20 1/2" deep |
| Range (freestanding or slide-in) | 30" most; 36", 48"; compact 20"–24"; pro double-oven 48"–60" | The opening is the nominal width: a 30" range is about 29 7/8" wide and needs a 30" opening. Measure front and back and go by the smaller. |
| Kitchen sink | single about 30" × 22"; double 33" and up | — |
| Bar or prep sink | 15"–25" long, about 15" wide; round 9"–18" | drop-in examples: 15" × 15" with 1" corners; 16 3/8" × 18 3/8" with 1 1/2" corners |
| Raised bar (a bar ledge on a knee wall) | about 42" high; the ledge about 12"–16" deep, with about 10"–12" of knee space on the seating side | the agent's limit of 18" leaves room for deeper ledges; a kitchen counter on base cabinets is 25" or more |

**How the agent uses them:**
- **Cooktop or drop-in sink (R3).** A red cut-out 21" or more on its longer side is a cooktop; a smaller one is a drop-in sink. One stored kitchen's 28 15/16" × 19 1/8" is a 30" cooktop's cut-out; *Job E*'s 19 3/4" × 18 1/2" is a bar sink. Limits, none seen yet: a 15" cooktop module would read as a sink, and a red drop-in kitchen sink (30" and up) as a cooktop.
- **Range opening (R7):** the agent names the standard range width the opening is for, and warns when the opening is narrower than that width.

## Rules

### R0 — The drawing itself (every job)

**Why:** a piece whose outline does not close cannot be measured, and the CNC cannot cut it. Found in the replay.

- **No closed outline at all:** critical. The agent says the drawing cannot be checked. Seen on a fireplace surround drawn as pieces meeting in T-joints.
- **An outline that closes only through black pieces** (a corner arc, a short stub): the agent closes it to keep checking. Seen on two bar tops and one top.
  - **Between two green edges it is read as green, with no question** (the shop, 2026-12-07: "agent can just disregard that green lines are interrupted with black. We adjust it manually later."). It counts as polish (R5), and a black arc there is a radius (R6). Before this, *Job O – kitchen* got two CHECKs for 1/2" corner arcs drawn black.
  - Anywhere else it is still asked: polished or unfinished? A black stretch that continues a red edge into a polished corner is the R5a question.
  - **A WARNING, not a CHECK** (the shop, 2026-12-16, on a hearth's "Polish: part of the outline is drawn black: polished?" shown in the check colour: "this type of note … must be classified as a regualr warnings (Yellow color)"). Only the level and the colour change: the words still ask the templater. It is yellow in the email (a "!" row, counted with "to look at"), orange on the pictures like every warning, a WARNING in the post, the report and the job record. The AI review never lowers it.
  - **A short one has a ring, its size and its words on the photo** (2026-12-26, checker 0.52). The shop, on a kitchen where two pins stood right on two corners: "you place alarm A7 and A8 right on that corners so we can really see anything on general photo. Just make it visible so we understand what these alarms are about without zooming in and reading below the description." A bit under 3" has a ring on it, the pin stands beside the ring and never over the corner, and the words there say "1/2" drawn black, polished ?". One such stretch has its size in the email's row too: "**1/2"** of the outline is drawn black: polished?"; several are one row, "2 bits of the outline are drawn black: polished?". From 3" on a stretch is seen by itself: the orange band with the pin on it, as before.
- **An outline that does not close** (the shop, 2026-12-11, on *Job R*'s test email: "Photo is cropped and unreadable. It should never be cropped"). *Job R – kitchen*'s L-shaped top was open for 1 1/2" at the left end of its front, where the green front stops and the red end starts again at the cabinet line, and its second top for 5/32" at a corner. With no closed outline but the red sink cut-out, the agent took the cut-out for a top: four corner questions and a wall-gap question on it, all wrong, nothing about the sink, and both pictures framed that "top" and cut the kitchen off.
  - **Open by 2" or less:** closed with a straight line for the check, then checked as a piece like any other. The line has no colour and nothing is judged on it: no polish, no radius, no installation gap. It is drawn dashed on the pictures, with its size ("open 1 1/2"").
  - **The WARNING** gives one line per gap, with its place and size, e.g. "The outline of the 115 15/16" top is open for 1 1/2" at the left end of the bottom edge (green, 63 1/8")": the templater must close it before the stone is cut. In the email: "outline open in 2 places (1 1/2", 5/32"): close them".
  - **Open by more than 2":** not checked, and critical; see "A top that is not checked" below.
  - **An edge drawn only as far as the cabinet** (2026-12-24, checker 0.49). Where an opening of 5/8" to 2" goes straight on from a yellow or a red edge to the front, that edge was drawn only to the cabinet line: "The yellow edge at the range stops **1 1/2"** before the corner. Draw the rest: polished or not?" On the photo: "not drawn 1 1/2"". "At the range" only where the range opening is measured (R7). Any other small opening keeps the row above.
  - **Open at the end of a front: a polish question, not a warning** (the shop, 2026-12-12, on *Job R*: "[the templater] did not draw any line where the overhang is where it adhered to the cabinet panel ... the overhang should 1.5 (missing line) should be polished. So agent must ask that not closed line is supposed to be polished? Just ask, not saying something for sure"). A gap closed for the check is the end of an overhang when it runs from the end of a green front, about square to it (within 10°), to the start of a red edge, and its far end lies on that front's cabinet line (within 1/16"): the cabinet's end panel stops there and the top runs past it. That gap is a CHECK, not the WARNING: "the outline is open for 1 1/2" at the left end of the bottom edge, from the front edge to the cabinet line, where the panel ends. Is that end polished? Close it in green if it is, in red if not."; in the email's Polish row, "? Polish: Left end of the front: open 1 1/2" past the panel: polished?". It asks; it never says the end is polished. On the pictures the dashed line reads "open 1 1/2": polished?"; in R5 it is listed, not counted. The AI's job reader is told where each outline is open and says what the photos show at that end; the review never lowers this CHECK and never asks it again. Every other gap stays as it is: *Job R*'s 5/32" gap between red and yellow keeps the WARNING.
  - *Job F*'s main file (a 1.1" gap: before this its largest top was not checked at all) and *Job R* now close and are checked; the outlines left open on *Job J*'s kitchen (four corners of 15 3/16", four green lines) and *Job E*'s mil suite (37 1/8") are listed with their places.
- **A closed red loop in a sink box, or inside an outline** (closed by the rule above or not), is a cut-out of that outline, never a piece (R3).
- **A colour outside the legend:** reported. One island was drawn partly in magenta.
- **A seam drawn as a red line across a top** (2026-12-04). A straight red line with one end on the outline, the other on the outline or stopping just short of it (up to 1 1/2"), and its middle inside the top, is a seam, not an edge.
  - The agent leaves it out of the outline, so the top still closes, and lists each seam (INFO): the top, what it crosses (a cut-out or a box), its length, and any end that stops short of the edge, with how far.
  - A seam that stops more than 1/16" short of the edge is asked about (CHECK): a seam runs right through the stone.
  - A real red edge is never taken for a seam: the outline must still close without the line, and the line must not run along the outline.
  - Before this, the *Job M* kitchen's L-top could not be read at all, and its red cooktop cut-out came out as a separate "top".
- **A seam makes two pieces out of one** (Task 71, 2026-12-21, checker 0.42; the shop, on the sink splash of *Job X*: "These are seams - sometime [the templater] marks it. Seam makes 2 pieces out of 1. It is always red line which connect sides of one piece of counters").
  - **What a seam is:** a red line inside a piece, a counter or a splash, whose two ends lie on the piece's outline, on two different sides (or at a corner and the side across), or on a window or a cut-out of it. An end counts up to 1/8" past the line it ends on, as any line drawn past a corner does (*Job X*'s two seams run 0.031" and 0.036" past the bottom line). Any number of seams may cut one piece.
  - **Closing an outline:** a seam's end may meet an outline line in the middle of that line, and a seam may carry straight on from an edge. The outline is followed through such a place, so it closes: a drawing whose only fault was its seams is no "no closed outline" any more.
  - **The pieces after the seams** are named (left end, strip, right end; left piece, top right …), each with its size. On a full-height splash each is checked on its own: its installation gap, its polish, its outlets and where they are from its own left side. On a top each has its line: its size, its overhang, its wall line, its polish.
  - **One line says the seams:** "Seams: 2: left end | strip, strip | right end", in the report, the email and the post.
  - **An edge along a seam is no exposed edge:** no polish, no radius and no installation gap is asked there.
  - **No question about the pieces:** the seams say what is cut apart and what runs between what. The review drops a question on it.
  - **On the pictures** a seam is a dashed red line with the word "seam", and the key names it.
  - **The CNC check** gets the seams with the template and cuts the same pieces at them; two pieces of a program that meet at one are its technical seam (CNC rulebook, S6).
  - **Reference case** (*Job X*, the sink splash): a 17 3/8" tall end on each side and a 3 5/8" strip between them, drawn as one outline with two short red lines. Before: "No closed outline: the drawing cannot be checked", and the review asked whether the splash is three separate pieces. Now: 2 seams; left end 12 7/16" × 17 3/8", strip 86 3/16" × 3 5/8", right end 10 1/2" × 17 3/8".
- **Black outlines that are not stone pieces** (2026-12-10). A closed black outline outside every piece is listed with its size (R0 INFO), and what it is when that is known, so the review and the shop see everything on the drawing. Nothing is judged.
- **The tall splash to come** (the shop, 2026-12-11, answering the AI's question on *Job Q*: "Black lines are future approximate tall backsplash line which will be templated later"). A black outline behind a run is the approximate area of a tall (full-height) backsplash, templated later; the review never asks about it. The agent names it when it lies behind a run, on the wall side: its long side parallel to the run's wall (red) edges and within 12" of them, its ends in line with the run's within 1" (a run: the tops along one wall, with the range openings between them), its other side 4"–60". It is listed as "the tall splash to come behind the 110 5/16" top: approximate, templated later", and labelled "tall splash to come" in light grey on the pictures. An outline off to the side, or with ends that do not line up, stays unnamed. *Job Q*: the 110 5/16" × 41 3/4" outline lies 7 13/16" behind the 110 5/16" top, the 110 3/4" × 19" one 7 11/16" behind the 39 5/16" top, the range opening and the 41 7/16" top.
  - The dimension labels that measure such an outline are its own: a label goes to it when its extension lines start on it (within 1"; the software leaves about 1/2"). Before this, the agent put them on the nearest top and "corrected" them with that top's size.
  - *Job Q – kitchen* has three: the knee wall, 65 3/8" × 6", beside the raised bar (R1r); and two the size of the walls between the counters and the upper cabinets, 110 5/16" overall (not a plain rectangle: a taller part over the sink) and 110 3/4" × 19". The photos show those walls opened to the studs: probably the backsplash areas, drawn black for later.
  - *Job J – kitchen* has one, 72" × 27 1/4", inside the island drawn in magenta (Q4); the island's own labels stay as they were. None of the other stored templates has one.
- **A loose stub on the outline** (2026-12-04). A short outline line (under 1/2") with one free end is left out and noted (NOTE). The *Job M* kitchen bar has a 3/16" green stub at its right end; before this, the whole bar top "could not be checked".
- **A loose line or two, up to 6" in all** (2026-12-24, checker 0.50), beside outlines that all close, are left over in the drawing: a NOTE, no "outline that does not close", and no top is "not checked" because of them.
- **A green line that runs across a top is no edge** (the same day). A green line, 12" or longer, that leaves an edge and runs across the top, to nowhere or to the other edge: with it the outline does not close, without it everything does. It is read as the line of the wall or the cabinet under the top, drawn in the wrong color, and noted. One older kitchen's main top runs out over a half wall and had such a line: it was not checked because of it, and its sink cut-out was read as a top.
- **Two lines that cross at a corner** (2026-12-24, checker 0.49), each up to 2" past the crossing, are read up to the crossing, and the corner is judged like any other. More than 1/8" past: a WARNING, "2 lines run 1 1/2" past their corner: trim them", because the CNC would follow them. Up to 1/8" it stays the NOTE it was (R9). Longer than 1/8" only where the outline does not close without it. Before this, a stored kitchen's biggest top, 165 3/4" long, was not checked at all, and the email read as if it were fine.
- **A whole side drawn in the wrong color** (the same day). One straight blue or black line from one open end of an outline to the other is that side of the top: the top is closed with it and checked, and only that side's polish is asked for, "Left end: drawn blue: polished?" A line that is a side of a closed box is never taken for one.
- **A top that is not checked** (the same day). What still does not close is not checked, and that is critical: "The right top was not checked: its outline does not close. Close it and send it again." On the photo that top is light red, with "not checked" on it, and the pin stands at the opening, or where three lines meet and no single line goes round the top. Until then the drawing's other tops were checked and nothing said that one was missing. The AI's guides know it too: such a top is never called fine.
  - It is what the open lines surround together with the edges of the closed pieces beside them, a straight line across each opening. Nothing narrower than 2": the strip behind a range shares its lines with the tops and gets no finding of its own.
  - On the stored drawings: the L-shaped top of a kitchen and both tops of another (the strip behind the range is drawn onto their corners), a splash (its window box is blue), and two loose lines in a showroom's notch.

### R1 — Overhang on exposed edges (critical)

**The dishwasher** (the shop, 2026-12-11, on *Job Q*: "The cabinet line is there but also there is one more black line to the right from the sink so it is not cabinet line. it is Dish washer line. SO whenever there is such line which is closer to edge either from the right or left from the sink closer to front it is DW and agent should not confuse it with cavbinet line"). A line nearer the edge than the cabinet line is the dishwasher, not a step, when it starts within 3" of a sink box's left or right side (along the edge), on the same top, and runs 17"–25" (a standard dishwasher fits a 24" opening, a compact one an 18" opening). It is an INFO with its numbers, e.g. "dishwasher line right of the sink: 23 1/16" long, 7/16" in from the front edge"; it is not a step and does not count in the cabinet line's cover; on the pictures it is labelled "DW" ("DW = dishwasher" in the key), with no "drops to". Any other nearer line stays a step. *Job Q*'s 110 5/16" top: the line 3/8"–15/32" in, from 59 1/4" to 82 5/16" along the 84 1/8" front, starts 1 1/8" right of the sink box (22 11/16" to 58 1/8"): the dishwasher (it was "the cabinet line drops to 7/16" for 23 1/16"").

**Seating on a peninsula** (the shop, 2026-12-11, on *Job O*: "There is overhang 12" on the peninsula for sitting space so agent should not question it - it is design."). On a peninsula (a top whose end turns an outside corner at both ends), an edge that overhangs 6" or more is a seating side: an INFO, "seating overhang 12 1/4" (147 1/4" top, right edge)", not judged; the email gives it a ✓ row, "✓ Seating: 12 1/4"", with no F number; the pictures draw it green, and R1b still draws it large. A wall run's front at 12" stays a note ("fine if it is seating space") or R1b, as before.

**A front up to 1/4" over its standard is fine** (the shop, 2026-12-11, on *Job R*'s "! Front overhang … 1 11/16" · standard 1 1/2", fine for seating": "This is tolerable. No need to give even a yellow warning for this. It is almost 1/2". For overhang that`s fine"). On a kitchen or vanity front, 1 1/2" up to 1 3/4" is at the standard: an INFO, "overhang as it should be", green, no F number, in the ✓ Front overhang row with the other values ("1 1/2", 1 11/16""). More than 1 3/4" up to 7" stays a note, yellow; over 7" is seating. *Job R*'s 1 11/16" front and the four 1 5/8" fronts of the *Job K* test copy are fine now.

**Seating on any top** (the shop, 2026-12-11, answering the agent's question on *Job R*: "yes whenever there is and overhang greater than 7 " it is seating space. Agent must just relfect the overhang without any questions"). An edge more than 7" past its cabinet line, on any top, is seating space, by design: the same INFO ("seating overhang 14"–14 1/2" (115 15/16" top, right edge)"), ✓ row and green drawing as on a peninsula, never judged, never a question. Peninsulas and islands keep their 6"; a bar stays unjudged. *Job R*'s right edge (14"–14 1/2", the email: "14 in overhang") and *Job D*'s 38" vanity left end (18 7/8", a warning before: over 1" on an exposed side) are seating now. 7" or less is as before: a front a note, an exposed side over 1 1/8" a warning (over 1" until 2026-12-23).

**Standard (the shop, 2026-12-10).** "lets keep 1.5" as a standard ovehang for both kitchen and vanities (for front). For sides standard is 3/4 to 1"", and "for bar there is no certain rule as there is not cabinet line so it may different".

| | Front | Exposed side |
|---|---|---|
| Kitchen | 1 1/2" | 3/4"–1"; up to 1 1/8" is fine |
| Vanity | 1 1/2" (was 3/4") | 3/4"–1" (was 3/4"); up to 1 1/8" is fine |
| Bar | no set rule: reported, never judged (was 3/4") | no set rule (was 3/4") |
| Laundry, mud room, the pieces beside a range (2026-12-24) | 1 1/2", as a kitchen | 3/4"–1"; up to 1 1/8" is fine |
| Bench, window seat (2026-12-24) | none asked for: reported, never judged | none asked for |
| Shelf, sill, niche, curb, jamb, threshold, ledge, table (2026-12-24; assumed) | none asked for: reported, never judged | none asked for |
| No name the agent knows, and nothing that tells (2026-12-24; assumed) | 1 1/2"; less is a warning, never critical | 3/4"–1"; up to 1 1/8" is fine |

A file whose area name has a bar word (bar, drybar, dry bar, wet bar, bar top) is a bar, also with "kitchen" in it ("kitchen dry bar", "kitchen bar top"). More on a front is fine: on a kitchen for seating, on a vanity because customers sometimes ask for more ("normally overhang for vanity is 1' but sometime custoemrs asks for more like 1.5").

**A bench has no overhang** (the shop, 2026-12-24, yes to the question; checker 0.48). A bench or a window seat has no cabinet under it. So an area with that name goes by a bar's rule: an overhang that is drawn is shown, none is judged, and an edge with no cabinet line is "no cabinet line (a bench has no cabinet under it)", an INFO, never "overhang not added". Its miters, corners, walls and polish are checked as ever, and the report calls it a bench. Before this, a bench with two miters got a CRITICAL at its green end. "Mudroom bench" is a bench; "bench and vanity" is not, because there a cabinet's overhang is still to be judged.

**What else stands on no cabinet** (2026-12-24, checker 0.50; assumed until the shop has seen it): an area named shelf, sill, niche, curb, jamb, threshold, ledge or table. It goes as a bench: an overhang that is drawn is shown, none is judged, and an edge with no cabinet line is "no cabinet line (a shelf stands on no cabinet)", an INFO. A narrow piece there is no splash. "Bench and curb" is a bench.

**A laundry, a mud room and the pieces beside a range have the kitchen's overhang** (the shop, 2026-12-24, yes to the question; checker 0.48): area names with laundry, mud room (mudroom) or range (range piece, range area). Before, each of their edges was asked about, "job type not known".
- Only the overhang is the kitchen's. A sink there takes the lip of its own room (R3), the room behind it goes by the top's depth (R3w), and a library sink there is not asked about.
- A name with two rooms keeps the one it had: "laundry vanity" is a vanity, "laundry bar" a bar, "kitchen range" a kitchen. A street is no room ("12 Range Road").
- A file named for a range can also be the splash behind it: the email's subject tells, when no cabinet is drawn (R9).

**Up to 1 1/8" on an exposed side is fine** (the shop, 2026-12-23: "for the exposed end on the side overhang can be 1 but also 1 1/8 is fine - I would outline it."). 1" stays the standard. The size as it is written, to 1/16", counts, so "1 1/8" · max 1 1/8"" can never come. From 1 1/16" to 1 1/8" there is no warning and no pin: the green number on the picture has an outline, so it is seen, and the list has it as "✓ Exposed end: 1 1/8"". More is a warning: "Right edge: 1 3/8" · max 1 1/8"". The same limit goes for the question "front or exposed side?" on a small piece. On the stored templates seven warnings went: 1 1/8" four times, 1 1/16" three times.

**The mistake:** the templater draws the cabinet, turns that line green and does not add the overhang. The tell is a green edge with no black cabinet line inside it.

**How the agent detects it,** for every green edge of a countertop:

1. A black cabinet line must run inside the edge. None found: "overhang not added", critical, **only where the depth proves it** (below); everywhere else it is asked.
2. Green edge to black line must match the standard for the job type and for the kind of edge:
   - Kitchen front shorter than 1 1/2": critical. Longer: a note ("fine if it is seating space"); over 8": R1b.
   - Vanity front shorter: a warning, "standard 1 1/2"" (not critical: 1" is wanted on a vanity at times). Longer: a note, "customers sometimes ask for more".
   - Exposed side, kitchen or vanity: over 1 1/8" a warning (over 1" until 2026-12-23), under 3/4" a note.
   - Bar: every overhang is reported (information), none is judged. A green edge with no cabinet line is "no cabinet line (a bar has no set rule)", with no corrected sizes. R1b and R1r still apply.
   - The tolerance is 1/16", as before. An edge with no cabinet line is corrected by 1 1/2" at a front and 3/4" at an exposed side (the least of its 3/4" to 1"), on a vanity and on a kitchen: the shop, 2026-12-10, "sides for kitchen is normal withing 3/4 to 1" for kitchen as well". Up to checker 0.22 a kitchen side was corrected by 1 1/2"; no stored template had one, so no report changed.

**"No overhang added" only where the depth proves it** (2026-12-24, checker 0.50; assumed until the shop has seen it). A bare vanity cabinet is 21" deep, a kitchen's 24". So where a top has no cabinet line and is as deep as that from its front to the wall, 20 3/4" to 21 3/4" or 23 3/4" to 24 3/4", the green edge is the cabinet line and the overhang was not added: CRITICAL, with the corrected size, as before.
- **Everywhere else it is a question,** a WARNING with one row: "No cabinet line on the front, right end and left end. Overhang added?" On the photo the missing line is dashed in orange, with "no cabinet line" beside it and the pin on it. The AI may lower it only when the templater's own words speak of the overhang.
- **Why.** Before, every top with no cabinet line was red. In a blind test on 82 older drawings most of those reds were false: tops 22 1/4" to 22 1/2" deep, whose overhang is in them. On the stored drawings 21 false reds are gone, and every true one is still there.
- **A ledge or a strip:** a green edge less than 10" from the wall behind it, in a top with no cabinet line and no sink cabinet, stands on no cabinet: an INFO.

**On the drawing** (the shop: "It can be just highligted in yellow. Normal ovehang greenish"): every overhang is a number in a soft pill, green at its standard, amber when it is off it, then with the number its note says. Bar, raised-bar and island overhangs are not judged, so they stay green, and a bar's edge with no cabinet line gets no red "no cabinet line".

**Cabinet line or mark:** a black line inside a top counts as a cabinet line when it is at least 3" long, even if both its ends touch the outline. A shorter black line touching the outline is a mark.

**One cabinet line behind several edges** (2026-12-04). When the front steps out, as at the *Job M* cooktop, one long cabinet line runs behind several shorter front edges. It counts for each edge it runs behind along at least half of that edge. Before this, the two front stretches beside the step got a false CRITICAL, "overhang not added": the agent wanted at least half of the line to run alongside the edge, instead of half of the edge. None of the 31 earlier templates changed.

**A cabinet line that drops is still the cabinet line** (the shop, 2026-12-10, on the *Job Q* kitchen: "there is clearly a cabinet line come one. You can see black line starts from the right, sometime it drops but still it is there").
- **What the templater drew.** On the 110 5/16" top, a black line runs the whole 84 1/8" front, 1 1/2" (1.500) in from the edge. A second, shorter black line runs closer to the edge, 3/8"–15/32" (0.366–0.466) in, along the last 23 1/16" at the right end, where a photo shows the dishwasher: it stands further forward than the cabinets, so the line drops.
- **What went wrong.** Checkers 0.16 and 0.17 used only the black line nearest the edge. It covers 27% of the front, so the agent said there was no cabinet line: a CRITICAL, "overhang not added", with corrected sizes, two of them (19" and 22 3/4") the labels of a black outline drawn above the top (R0).
- **The rule.**
  - Black lines within 1/4" of each other's distance from the edge count as one line.
  - The cabinet line of a green edge is the nearest line that runs along at least half of the edge.
  - A line nearer the edge than that is a step in the cabinet line, where it drops: reported with its distance and where it runs (INFO; on the picture "drops to 7/16""), never a missing cabinet line. Where the line drops, the stone overhangs only that much past whatever stands there. There is no standard for it.
  - When no line runs along half of the edge but the lines together do, the one that runs along the most of it is the cabinet line, and every other one is a step (closer to the edge it drops, further in it steps back).
  - The cabinet line is missing only when all the lines together run along less than half of the edge.
  - **A piece of it is enough** (2026-12-24, checker 0.49): a black line 5/8" to 2" inside a green edge is its cabinet line also when it covers less than half, if it is at least 4" long, or if there are two short pieces in one line at the edge's two ends. The overhang was given there, so it is never "overhang not added". Short pieces under 3" count only where no longer line stands along the edge. On record: an island whose fourth side has a stub at each corner, and three more tops, each with a false CRITICAL before.
  - **The cabinet's end, further in** (2026-12-24, checker 0.50): a piece of 4" or more, 2 1/8" to 20" inside the edge, is the cabinet's end when nothing of a cabinet reaches further out and another cabinet line, or the wall beside the edge, ends right there (within 2 1/2"). It gives a seating overhang of 12", and 5 1/16" and 7 5/8", where "no overhang added" was red.
  - **A cabinet line in blue** (the same day): one straight blue line of 12" or more that is in no box and touches no other blue line is a cabinet line. Nothing is said about its color.
  - **A top's only line, square to its front and in the middle of it,** is its sink's center line, also with no box drawn: no cabinet line (two vanities said "seating 23 11/16"").
- **The agent's reading.** A second full line further in than the cabinet line (another cabinet's line, the far side of a box, a knee wall's other face) is not listed as a step: six stored templates have one, and none of them is a step.

**The end of an overhang is not a missing cabinet line** (the shop, 2026-12-09, on the *Job M* kitchen bar: "Sometime overhangs are 6" which is fine. Only if the overhang is greater than 8" i need agent to draw and reflect it as it may requite support brackets for the installation.")
- A green edge with no cabinet line inside it that turns off a front at a corner, lies wholly between that front and the front's cabinet line carried on, and is no longer than that front's overhang plus 1/8", is the end of the overhang: no cabinet stands behind it.
- The agent lists it (INFO, "end of the 7" overhang, no cabinet behind it") and adds nothing to the corrected size. On the picture it is labelled "end of overhang".
- When the front itself has no cabinet line (*Job A*), both are judged as any edge without one. Islands are left to R1i.
- The *Job M* kitchen bar has a 7" seating overhang along its 87 3/16" bottom edge, and green ends of 6" and 6 1/8" past the walls. Checkers 0.14 and 0.15 gave it a CRITICAL, "overhang not added", with a corrected size of 90 11/16". From 0.16 it is INFO. No other stored top has such an end.
- An overhang up to 8" is only reported; over 8" it is drawn large (R1b).

**Front or exposed side:** an exposed side is the end of a run. It turns an outside corner off a longer polished edge (the front), and its other end runs to a wall. On a peninsula the end turns an outside corner at both ends. Every other green edge is a front, including the front of each leg of an L. A green stretch shorter than 2" is a polish return and is not checked for overhang; so is a polished stretch of any length that carries straight on from a red edge (R5a, 2026-11-30).

**An exposed end is told by the whole front it hangs off** (2026-12-24, checker 0.50), not by the one edge next to it. The front runs on through inside corners, past little steps and clipped corners, along a curve and across a farmhouse sink's notch. So the end of an L's short leg, 12" or more, is an exposed end, and 1" is right there: it was red. A short end that touches the wall behind a front at an angle (30° to 60°) is an end too. A yellow edge makes no such front. A cabinet that stands forward in the middle of a run, with the wall a counter's depth behind it, keeps its front: 1 1/2".

**3/4" to 1 1/8" is right on every exposed side of a top whose front has 1 1/2"** (the same day; assumed until the shop has seen it): the back and the far end of a peninsula, round an outside corner from the front; and the last stretch of a front that steps out by up to 3 1/2" round a panel, when that stretch is no longer than 12". Three kitchens and a bar have 1" there, and all were red.

**The front beside a range** (2026-12-24, checker 0.48). A green edge that turns off a longer yellow edge is not an exposed side because of that edge: yellow stands against the appliance. So a small top between a wall and a range has its front at the green edge, at 1 1/2", though the yellow side is twice as long. Before, it read as the end of a run: 1 1/2" was asked about ("front or exposed side?", five of the stored kitchens), and 3/4" would have passed. A shorter yellow edge changes nothing (the end of a peninsula beside one is a front as before), and an end that hangs off a longer green front stays an exposed side.

**A small top with two open edges** (2026-12-24, checker 0.49). When one of them is at 1 1/2" to 1 3/4" and the other at 3/4" to 1 1/8", the first is the front and the second the exposed side, whatever their lengths: both are right, and nothing is asked. Five stored kitchens had a question at such a top. With three open edges the same (checker 0.50): the one at 1 1/2" is the front, the others are ends.

**Round the end of a wall there is no overhang** (2026-12-26, checker 0.53). The shop, to a warning "5 1/16" · max 1 1/8"" at the end of a kitchen: "There should not be any alarm. No idea why agent alarmed it." The top went round the end of a wall there: its green edge lay flush with the wall's far face, and the black line inside it was the wall's own, not a cabinet's. The drawing alone shows it, by three things together:

- the green edge ends at a red edge that goes into the stone, 3" to 8" long: the end of the wall;
- that one leads to a red edge that runs on, away from the green one: the wall's face;
- the black line inside the green edge carries that red line on: it ends within 6" of it, and lies as far in as the wall is thick, to 1/4".

Then no overhang is judged at that edge, no number and no pin stands there, and the report says so in one line (INFO): "bottom edge goes round the end of a wall 5" thick, flush with its other face". An end against a wall, a raised bar, a seating side and a step in a wall under 3" stay as they were. Of 230 drawings on record one has such an edge.

**A corner's radius is no edge** (2026-12-24, checker 0.50). An arc of 1" to 12" that turns 25° to 110° is the corner between two edges, and no overhang is asked of it. A 2" and a 3" corner were edges of their own, "no overhang added".

**A curved edge** (the same day) is measured square to it at 41 points along it, against a cabinet line drawn as an arc or in short straight pieces. An island with a big curve said "no cabinet line" and has 8 1/8" to 9 7/16" of seating. A front drawn as several arcs that flow into each other is one front. A wall behind a curved front is not judged "not parallel" or "out of square" (R2).

**Names of the edges** (the same day). "Front" is the edge towards the bottom of the sheet. Where the wall is there, "front" named the wall and "back" the front. Now the edges of such a four-sided top are "top", "bottom", "left" and "right edge", as drawn.

**Where the agent asks instead of warning:**

- A small piece whose front is shorter than 36": the front could itself be the end of the run. If an edge is right for one reading and wrong for the other, the agent says so and asks which it is. Not beside a longer yellow edge: there the green edge is the front (above).
- A top with no wall edge at all (an island): the 1" limit has not been confirmed for islands, so an end over 1" is raised as a question.

**A closed box longer than 48" is the cabinet under the top** (2026-12-24, checker 0.47). The shop, on an island with nothing cut out of it whose cabinet was drawn blue: "Clearly there is no sink cut out or any cut out at all, we can see it. [The templater] just confused the colors - he was supposed to mark black line. Insead he did it blue and agent considered it is a sink cabinet. It is not. It is a cabinet line. SO for future I need agent not to confuse it with sink cabinets. There should be no warning. I mean the biggest sink cabinet I saw was mauybe 48" so bigger than thant it is definitely a cabinet line."

- Blue or black, wherever it lies in the top: with a side longer than 48" its lines are cabinet lines, and the overhang is measured from them. It is no sink cabinet, and no EMG sink is read into it. Up to 1/4" over 48" it still counts as a sink cabinet.
- Nothing is said about its color: in no list, picture, report or question.
- Each of its lines counts for the top it lies in, when it runs from one top into the next.
- A red cut-out in it is told by its size (R3): from 21" a cooktop, as where there is no box.
- By its length, not by its share of the top: on six stored vanities the real sink cabinet covers 52% to 79% of its top. By length nothing is in doubt: the widest sink cabinet on record is 43 5/8", then comes that island's 96" × 59 1/8".
- **A black box also by its share** (assumed): one that covers half or more of a top is read as the cabinet outline, however long it is.

**No rule on the sink cabinet box.** Its distance to the cabinet line floats, so it is not used as a test (shop rule).

**What the agent reports:**

- Which edges are affected, and the corrected overall size (one overhang added per affected edge).
- Every splash whose end is flush with a corrected edge grows by the same amount.
- The sink setback from the front edge, because the sink was positioned off the drawn (wrong) edge. Treatment still open.

**Reference case:** *Job A – master* (two vanities), templated 2026-11-17.

- 79" vanity: front edge and right end are green with no cabinet line.
- 40 3/16" vanity in the same job is correct: 3/4" overhang on front and left end.
- Corrected top: 79" × 21 3/16" becomes 79 3/4" × 21 15/16".
- Backsplash: 48 1/8" becomes 48 7/8".
- Both sinks are drawn exactly 3 1/2" from their green front edge, so the 79" sink would sit 4 1/4" from the corrected edge unless moved.

**Passing examples:**

- *Job B – bar*: 3/4" on its front edge, correct for a bar.
- *Job C – perimeter* (kitchen): 1 1/2" on both front edges, 1" on the exposed side. Correct (shop rule).

**Checked on test copies** (one thing changed on purpose):

- Job C with the cabinet line behind the exposed end moved to 1 1/2": warning.
- A 30" run with an exposed end, 1 1/2" front and 1" end: passes, front and end read the right way round.

**Overhang marks** (2026-12-10; the look since 2026-12-23). The shop, on the *Job Q* master markup: "Also I see on latest analysus agent did not reflect the overhang on the vanity". The checker had measured it (1 1/2", F1), but the number was drawn small in the middle of the 91" front, right on the cabinet line, and read like part of the line. So every green edge with a cabinet line has its number in a pill, outside the edge first, with a short tick (an arrow where there is room for its heads) from the edge to the cabinet line. A cabinet line that is not parallel still shows the range. Islands' sides are drawn like every other. Only an edge shorter than 3", at its standard, goes without a number where there is no room.

### R1i — Island overhang (information, every island)

**Shop rule (2026-11-30):** the agent must say what the overhang is on every island.

**What an island is to the agent.** A top with no red edge (it touches no wall) and with cabinet lines drawn inside.

**What the agent reports, every time and in the chat post.** The overhang on each side of the island, from the edge to the cabinet line inside, to the nearest 1/16" with the decimals.

- Sides are named as drawn on the sheet (left, right, top, bottom), because an island has no fixed front.
- When the cabinet line is not parallel to the edge (the overhang varies by more than 1/8"), the agent gives the range and says so.
- A side of 6" or more is labelled the seating side.
- Island sides are not held to the kitchen front (1 1/2") or exposed-side (1") standards. The agent only reports them.
- A side with no cabinet line inside is asked about: "No cabinet line on the left edge. Overhang added?" (a WARNING since checker 0.50; it was critical).
- **No support reminder (shop rule).** Brackets or steel are decided on every job from the type of stone and the length of the overhang. The agent reports the number only.

**Reference cases** (values from the drawing coordinates):

| Island | Left | Right | Top (as drawn) | Bottom (as drawn) |
|---|---|---|---|---|
| Island with a seating overhang, 70" × 68 5/8" | 27" (26.953–27.047), seating | 13/16" (0.835) | 13/16"–1" (0.800–1.000), line not parallel | 1"–1 13/16" (1.000–1.787), line not parallel |
| Island, 78 5/16" top | 1 1/2" | 12", seating | 12", seating | 1 1/2" |

#### Job type when the file has no area name

Rewritten 2026-12-24, checker 0.50 (assumed until the shop has seen it). A file's name often has no area (`customer_Exploded View.dxf`), or one that the agent does not know, most often the customer's behind the builder's. Until then the agent asked: "job type not known". Nobody has to answer that any more. In this order:

1. **The email's subject,** when it names one room ("Jane - master bath"), and not the room of another drawing of the same email.
2. **A yellow edge of 12" or more, or a cooktop:** a kitchen, guessed.
3. **The depth:** a sink cabinet, and tops against a wall that are 24"–27" deep: a kitchen, guessed, as before.
4. **Else the kitchen's numbers,** for each edge.

- **Not sure, so never critical:** where the type is guessed over a name the agent does not know, or not known at all, a short front is a WARNING.
- Islands are always treated as islands.
- The full report says how the type was told (a NOTE). The email and the chat say nothing of it.

### R1b — Overhang over 8" (information, 2026-12-07)

**The shop (2026-12-07), with the *Job O* kitchen:** "Whenever overhang is greater than 8 inches I need agent to reflect it on the drawing." On 2026-12-09 the shop said why: "as it may requite support brackets for the installation". The agent draws and lists the number only; it does not remind anyone about brackets (support, R1i).

**What the agent shows,** for every green edge more than 8" past its cabinet line, on any top but an island (R1i already shows every island side):
- On the picture: an arrow from the edge to the cabinet line, square to it, with the number and what it is on it: `12" seating`, or `9" overhang`.
- In the post: one line, e.g. "Overhang over 8": 12 1/4" on the 147 1/4" top (right edge)".
- To the nearest 1/16", with the decimals. In the report it takes the place of R1's note for that edge; R1's warnings stay as they are.

**Reference case:** *Job O – kitchen*, the 147 1/4" top's angled sink run, 38 1/4" deep. Its right edge (79 13/16") is 12 1/4" (12.250) past the cabinet line. Before this it was an R1 note, not in the post, and on the picture a small green number. On the earlier templates one more edge has one: the *Job D* 38" vanity's left end, 18 7/8" (its R1 warning stays).

### R1r — Raised bars (2026-12-10)

**The shop (2026-12-10), on *Job Q*:** "the piece on far left is the bar. It is a raised bar. I need agent to analyze very thoroughly pictures max attached so he can understands the whole idea and not only details. So it is raised bar and of course there should not be a cabinet line"

**What a raised bar is.** A narrow top on a half wall (a knee wall or pony wall), higher than the counter beside it, usually between the kitchen and the next room, with stools on the far side. It is polished on both long sides. No cabinet stands under it, so it has no cabinet line. Sizes are under "Standard sizes". The templater draws the knee wall either inside the top, as two black lines (the wall's faces: *Job F* bar top, *Job D* kitchen bar top, *Job M* kitchen bar), or as a black outline beside the top (*Job Q*).

**How the agent knows.**
1. **The drawing (checker).** The top is no more than 18" deep (on an L, each leg), green on every side at least twice the depth long, with no sink, cut-out or loop inside and nothing else drawn inside but the knee wall.
2. **What confirms it.** Any one of: the knee wall drawn inside (going in from each long side, a black line, then a second black line 3"–10" further in, then the far edge); a black outline beside the top, 3"–10" wide, from 0.8 of the top's length to 1" longer, parallel to it, within 36"; one of the words raised, bar top, knee wall, pony wall, half wall or ledge in the file name, the email or the drawing.
3. **The photos (the AI review).** A photo shows the top on a half wall.

**What it reports.**
- **Confirmed:** an INFO, "raised bar: no cabinet line needed", saying how it was told, and one line in the post.
  - With the knee wall drawn inside: the overhang past the wall on each long side, reported, not judged: no bar or kitchen standard. An overhang over 8" is still shown (R1b).
  - With the wall drawn beside the top: the wall's size, and how much wider the top is than the wall. The overhang on each side cannot be measured, because the drawing shows the two apart.
- **Shape only:** a CHECK, "looks like a raised bar: no cabinet line expected", with the reason: if it sits on cabinets, the overhang was not added. The AI review lowers it to INFO when a photo shows the half wall.
- **Never "overhang not added"** on a raised bar, and no corrected sizes.
- **On the picture:** "raised bar" beside the piece, no "no cabinet line" on it, and "knee wall" in the wall's outline.

**Cases.**

| Job | The top | Knee wall | Past the wall | Before (0.17) |
|---|---|---|---|---|
| *Job Q* – kitchen | 67 1/2" × 12" | beside it, 6" × 65 3/8" | not drawn | CRITICAL, "overhang not added", corrected size 12" → 15" (and the knee wall's own labels) |
| Job F – bar top | 64 7/16", about 11" deep | inside, about 6 15/16" | 3" (3.000) and 1" (1.000) | 2 warnings against the bar standard of 3/4" |
| Job D – kitchen bar top | 92 1/4", L-shaped, about 16" deep | inside, about 7 1/2" | 7" and 7 1/8" on the seating sides, 1 1/2" on the kitchen sides | 2 notes, "fine if it is seating space" |
| *Job M* – kitchen bar | 87 11/16", 15" deep | inside, about 6 1/2" | 7" on the seating side, 1 1/2" on the kitchen side | a note on the 7", and the INFO "end of the 7" overhang" |

### R2 — Uneven wall on red edges (limits set 2026-12-04)

**Shop rule:** walls normally have a bump. When it is really big the agent measures it and warns. His example of a wall that deserves a warning: the left wall on *Job B – bar*.

Never at a waterfall's floor: that line is looked at for something else (R10).

**What the agent measures on every red edge of a top:**

- **Out of square:** how far the back corner sits in or out compared with a line square to the front edge. On a back wall, how much deeper the top is at one end than the other.
- **Not straight:** the biggest gap a straight cut from corner to corner would leave.
- **Bump:** the most the wall moves in or out inside any 6" stretch.

**Limits (set 2026-12-04).** The shop: "Well you can reduce the warning threshold to best of your knowledge so we get a little less warnings." At the draft limits (1/4" out of square, 1/4" straight-cut gap, 3/16" bump), 20 of the templater's 31 stored tops with a wall got a wall warning.

- **Why higher.** The stone is cut to the templated wall line, so a wall that is out of square or bowed is built into the piece and causes no trouble by itself. What shows at install:
  - a gap behind a straight splash, where the wall bows more than a caulk line fills
  - a sharp swing the splash can't follow
  - a reading so far off that the template itself may be wrong
- **Warning** at any of:
  - 1/2" out of square (or not parallel to the front)
  - a 3/8" straight-cut gap
  - a 7/32" bump inside 6"

  The shop's own example, the Job B bar left wall (7/32" bump), stays a warning.
- **Note** from 1/8" on any of the three. Notes appear in the report only, not in the post. Below 1/8" the wall is not mentioned.
- **Fireplace jobs are skipped.** They have no splash, and the Job G surround read 22" "out of square".
- **A top that narrows on purpose is not an uneven wall** (2026-12-07). The *Job O* dry bar's back turns about 30° and runs 24 1/4" to a 3/4" end; its front angles in to meet it. R2 read that as a warning: 19 17/32" out of parallel and a 4 15/32" bump. R2 compares a wall with the front only where the two are meant to run parallel (within 10°); a wall that meets the front at an angle is measured against its own straight line only (not straight, bump). The same goes for the short step of a wall jog.
- **On the 31 stored templates,** 29 wall warnings on 20 tops become 6 warnings on 6 tops:
  - Job I kitchen, back of the 96 3/8" top: 13/32" gap
  - Job J kitchen, left edge of the 73 13/16" top: 15/32" gap
  - Job F drybar, right end: 7/32" bump
  - Job L (no area name), top edge of the 139 11/16" top: 5/8" out of square, 7/16" gap
  - Job D kitchen, top edge of the 106" top: 1/2" (0.516) out of square
  - Job B bar, left end: 7/32" bump

**The warning also gives the largest real size of the piece** when it is bigger than the labels, because a label is measured at one spot only.

**Reference example:** *Job B – bar*, left wall, 24 3/4" long.

- Within 3/32" of straight for the first 20 1/2", then swings in 3/16" over the last 4" before the back corner.
- Back corner ends 9/32" further in than the front corner.
- A straight cut corner to corner leaves a 5/32" gap.
- Same job: label says 24 7/16" deep (measured at the right end) but the piece is 24 13/16" deep about 10 1/2" from the left end.

**All walls measured so far:**

| Wall | Length | Out of square | Straight-cut gap | Bump in 6" | At the 2026-12-04 limits |
|---|---|---|---|---|---|
| Job C kitchen, right | 138 1/2" | 11/32" | 3/16" | 5/32" | Note |
| Job B bar, left | 24 3/4" | 9/32" | 5/32" | 7/32" | Warning |
| Job A 79", back | 78 3/4" | 1/8" | 1/4" | 3/32" | Note |
| Job C kitchen, left end | 25" | 1/4" | 0 | 1/16" | Note |
| Job B bar, back | 65 1/4" | 7/32" | 3/16" | 5/32" | Note |
| Job A 79", left | 21" | 7/32" | 3/32" | 3/32" | Note |
| Job C kitchen, back | 48" | 1/32" | 3/16" | 3/32" | Note |
| Job A 40 3/16", back | 40" | 1/8" | 3/32" | 1/32" | Note |
| Job B bar, right | 24 1/2" | 1/16" | 1/8" | 1/8" | Note |
| Job A 40 3/16", right | 21 3/4" | 1/32" | 0 | 0 | Quiet |

### R3 — Sinks: whose sink, the lip, the overhang over the sink, the cabinet width

**Shop rule:** most sinks are undermount, so the cutout is green (polished). If the customer uses an EMG sink, the templater normally leaves the sink cabinet box empty and the shop adds the cutout. If the template has a cutout drawn on site, it is the customer's sink. Then the agent must check that the sink lip size is given, and ask for it when it is not (the shop, 2026-12-23: "Agent must always question [the templater] what are sink lips in case in dxf sink is programmed and sink lip is not stated in the email").

**Always, for information:** the agent measures every sink cabinet box side to side and states the distance between the two panels.

**The drawing says whose sink it is** (the shop, 2026-12-12: "It is customer sink he template on job site not ours. Sometime it is ours but in that case in the dxf you will find a remark what kind of our sink is that"): ours when the cut-out is on a library layer (`Large_Rectangle` …) or has our sink's name typed by it ("large rect" …), or when the box is empty (the shop adds the cut-out); the customer's for any other cut-out, templated on site, whose lip is asked. **Never ask the templater which of our sinks goes in a box**: the AI's review drops such a question.

**How the agent decides,** for every sink cabinet box (blue or black, no side longer than 48": a longer one is the cabinet's outline, R1):

1. **Box is empty:** EMG sink, cutout to be added by the shop. Nothing to check.
   - **Not when the templater wrote a lip for it** (2026-12-24, checker 0.50): nobody writes a lip for one of the shop's own sinks. The sink is the customer's and its cut-out is not drawn yet: "✓ Sink: lip 3/4", cut-out not drawn". Not in a top that has a library sink: the words may be about that one.
   - **A blue box inside a blue box** (the same day) is the sink's own outer edge, not a second cabinet. Both sinks of an older kitchen "did not fit between the panels": they had been measured against themselves.
2. **Cutout placed from the EMG library on its own layer:** EMG sink, no lip check. The library has four: oval large, oval small, rectangular large, rectangular small. They are for vanities only, so a library cutout on a kitchen or bar is flagged.
3. **Cutout drawn on the `External` layer inside the box:** customer's sink templated on site. The lip must be written: in the email, or typed on the drawing (see "The lip is written, never drawn" below). Not written is a question to the templater, by name, always (the shop, 2026-12-10: "agent must mention [the templater] and tell hin to advise on sink lips in case in his dxf there cut outs already programmed so it means it is customers sinks he templated"): a CHECK, "[name], please advise the sink lip: customer's sink, cut-out drawn on site" (it was a warning). It is in the post and in the email. Four stored jobs have one.
   - **The shop's own sinks named on the drawing** (the shop: "Sometime he inputs our vanity sinks so we dont need lips for that as well (it must be visible in his template, he normally types large rect or small rect"). A cut-out with a drawing text such as "large rect", "small rect", "lg rect", "sm rect", "large oval" or "small oval" (either order, any case) inside it, in its cabinet box, or within 3" of it is a library sink: no lip question, and the post and the email name it, "EMG sink (large rect)". So is a sink cabinet box with such a text and no cut-out: the shop adds that cut-out. On a job that is not a vanity it is asked about, as a library cut-out is.
   - **Or named in his email** (the shop, 2026-12-23: "or for the vanity our sink is programmed by [the templater] and there is a note"; checker 0.43): when his note names the shop's own sink for that room ("our small rectangle goes in bath 4", "[the shop's] sinks in the vanities"), a cut-out in a vanity is that sink, with no lip question. Vanities only.
4. **A red cut-out inside the box: a cooktop or a drop-in sink, by size** (the shop, 2026-12-04 and 2026-12-09; see "Standard sizes").
   - **21" or more on its longer side: a cooktop.** The box is the cooktop's cabinet, not a sink cabinet box: R3 and R3f skip it, it is not in the post's sink cabinet lines, and the report names it "cooktop box". Example: a stored kitchen's 28 15/16" × 19 1/8" red cut-out, a 30" cooktop's, in a 31 5/8" blue box.
   - **Smaller: a drop-in sink**, set in from above with its rim on the stone. The box is a sink cabinet, named "drop-in sink, cut-out W × D" on the post's sink cabinet line. No lip check and no anchors warning; R3f only checks that the cut-out fits between the panels. Example: *Job E*, a 19 3/4" × 18 1/2" cut-out in a 33 1/8" blue box (13 3/8" spare). Checkers 0.14 and 0.15 called it a cooktop box.
   - **A red sink cut-out is a drop-in sink, whatever its size** (the shop, 2026-12-11, answering the AI's question on *Job R*: "If the sink cut out is red then it is a drop sink. No need to have a sink spec but what is very important to measure setback from the front and back so we know the counter space between the cut out to the wall and cut out to the pokished front edge."). A red cut-out of 21" or more is that drop-in sink when it lies in a blue sink box and the drawing has no other sink (no other cut-out, no empty box): *Job R*'s 32 1/4" × 21 1/4" cut-out (31 1/2" × 20 1/2" between its 3/8" corners) in a 34 3/16" blue box, its email saying "Drop in style sink". Elsewhere it is still the cooktop: a stored kitchen's cooktop is drawn in a blue box of its own, its sink green in another; *Job M*'s is in a black box beside an empty sink box; an island's has a centre line through it, as a sink has, so a centre line does not tell them apart. Its setbacks, front and wall, are in the email's sink row (R3s). Never ask for its model or spec sheet.
5. **A red cut-out no bigger than 7" either way: an outlet** (the shop, 2026-12-11, on *Job S*: "So Agent must not confuse red cut outs because sometime it is just outlests. If it is really small like here this is outlet cut out in the backsplash."). An outlet or switch box, 1 to 3 gangs (a single box about 2" × 4", a cover plate 2 3/4" × 4 1/2", a double box 4 1/2" × 4 1/2", a triple 6.3" wide), never a sink, even in a sink box. Labelled "outlet", small, on the pictures; listed as an INFO ("3 outlet cut-outs, 2 1/2" × 4"") and in the email ("✓ Outlets: 3 × 2 1/2" × 4""); no setbacks, no sink row.
   - **A piece with outlets is a splash** (outlets are only ever in a splash or a wall), when nothing in it is a top's (no cabinet line, no sink box, no other cut-out): the splash rules apply, as for a 4" splash (no R1, R3 or R6, no cabinet line), and it is named with its size. *Job S – kitchen*: the 91 1/4" × 7 15/16" strip between the counter and the raised bar, with three 2 1/2" × 4" red cut-outs, had been read as a top with three drop-in sinks, an "overhang not added" critical, a corner warning and "no cabinet line"; it is now "91 1/4" x 7 15/16" splash" with 3 outlets. A full-height splash with outlets is still a full-height splash (R9).
6. **A green box less than 2" from the wall is no cut-out** (2026-12-23, checker 0.43) but most likely the sink cabinet, drawn in the wrong color: on a stored master vanity such a box, 34 9/16" × 19 3/4", sits 3/4" from the wall, where every real sink cut-out is 4 7/8" or more away. One CHECK asks: "The green box 34 9/16" × 19 3/4" is 3/4" from the wall: is it the sink cabinet? Then it should be black." It stands in for the lip question, the distance to the wall (R3w) and the four corner warnings (R6) the box got before.

**Overhang over the sink (shop rule):** undermount sinks are installed with the stone overhanging the sink a little. 1/4" is acceptable. There is no limit to check. Whenever the drawing shows it, the agent states how far the stone overhangs the sink, so everyone is aware.

- The black line that runs alongside the green cut line, just outside it, is the sink line. The distance between the two is the overhang.
- A black line that only crosses or touches the cut line (a centre line) is not the sink line.
- A customer's sink with no such line: the templater drew the cut-out with the overhang, the reveal, already in it, normally 1/8" all round. The shop (2026-12-09): "the green cut out is already cut out for sink - [the templater] templated it. He added minimal overhang alrady so stone is overhaning above sink lip. It is called reveal. No sure how much he added - normally is it 1/8 everywhere." The agent counts 1/8" and says so: "reveal not drawn: counted as the usual 1/8"". Where the sink's size comes from an outline drawn round it, the reveal is not needed and the agent says only "reveal not drawn".
- **It is called the reveal** everywhere, at an undermount sink too (the shop, 2026-12-24).

**A farmhouse sink** (2026-12-24, checker 0.49) stands in a notch of the front edge, open to the front: three green sides with two inside corners, 20" to 42" wide and 12" to 22" deep, in a top or in an island. The shop, to a picture of one: "good job on determining farm house sink. But it woukd be nice if you determine overhang if the counter over the sink distance between black and green line. It is called reveal."

- **Its three sides are no front and no exposed side:** no standard overhang and no "overhang not added" there. Its corners are checked as before (R6), and no lip is asked for. A notch with yellow sides is a range's (R7); a red one goes round a column.
- **The reveal is measured on each side,** from the green edge to the black line just inside the stone, which is the sink's own edge: "✓ Sink: farmhouse · opening 30 3/8" × 19 1/8" · reveal 1/4"–3/8"", the least and the most of the three. No black line: "reveal not drawn". There is no limit, as for any sink.
- **On the photo:** "farmhouse sink, reveal 1/4"" inside the notch, and the notes of its corners alike on both sides (2026-12-26, checker 0.52; the shop: "make farmhouse sink reveal 1/4 smaller font to it can fit inside the sink cutout and then r 1/2 can fit symetrically"). The words get as small as they must, 10 pt at the least; what does not fit even then stands in front of the notch in the usual size. The notes of the two back corners stand both in the notch, or both on the stone beside it.
- **And the reveal where it is** (2026-12-26, checker 0.53; the shop, to the next photo: "I still cant see reveal at the farmhouse sink (distance between black line - cabinet) and green line actual counter line"). Each side of the notch has it like an overhang: a short tick from the green edge to the sink's black line, and the number in a soft blue pill on the stone right past that line. The words stay in the notch. The two sides always have theirs; at the back it may be left out when all three are the same and the stone behind has no room for it. The numbers keep clear of the corners' notes: smaller, or without the pill, where there is little room.
- Six stored drawings have one. Before, its sides were judged as fronts and exposed sides, and "1/4" · standard 1 1/2"" was a false CRITICAL.

**The lip is written, never drawn** (the shop, 2026-12-23: "Lip is never drawn in dxf - he draws cut line for sink cut out"; checker 0.43). This replaces the first rule, which read a black line about 1" behind a sink as its lip.

- **What counts:** a size with the word lip or lips, in the email or typed on the drawing: "Sink lip 1 1/4 inch", "Lips on both sinks 1 in", "7/8 lip". The word with no size is no answer; "no lip" is one. Sizes from 1/4" to 3" count, and a number that measures something else (an overhang, a reveal, the stone's thickness, people, a date) never does.
- **Room by room:** "Kitchen sink lip 1 inch, 3/4 in the powder" answers each of those two drawings with its own lip, for the fit between the panels (R3f) too. A drawing the note does not cover is asked about. A lip with no room named is for every sink of the email; one that names the room beats it. A kitchen includes its island, but on the island the words that name the island count first (Task 85, 2026-12-26: "island sink 3/4 in, on anchors / kitchen sink 1 in, on its base"). In a drawing with one kind of top the email's other files tell by their names whether it is the island, or the words themselves, when they name both.
- **His answer in a few words** (2026-12-26, checker 0.53). The Sink row asks two things in one line: "please advise the sink lip: customer's sink. Will it sit on its base?" So "1 1/8, yes" on a line of its own is the lip and "on its base"; "1 1/8, no" is the lip, on anchors. A room may stand beside it ("kitchen 1 1/8, yes"). A bare "yes" could answer any question: it is not read, only kept.
- **What he wrote later counts more** (the same day). Where two messages of one thread give the same sink another lip, or another word on its base, the later one is right. A later message that gives no lip changes none.
- **Never from the drawing:** a black line behind a cut-out answers nothing, and R3f does not take it for the sink's rim; the report only says that it is there.
- **An outline drawn all round the cut-out,** as the shop's other templater draws it, stays the sink's outer edge for the fit (R3f) and the CNC check. It answers the lip only where there is no email at all: his drawings come without one.
- **The AI review never lowers this question,** whatever a photo shows: the code refuses it.
- **On top of the email** to the templater, before everything else: see "The email to the templater".
- A closed black loop lying mostly inside a sink cabinet box is that outline, not a second sink cabinet: two cabinets do not overlap. (On Job K the outline crosses a panel line, so it is not wholly inside the box.)
- With the sink cabinet set at an angle (a corner sink), the cut line size is measured along the box, not across the sheet.

**Reference case:** *Job B – bar*, templated 2026-07-08.

- Black sink cabinet box, 15 3/4" between panels, with a green cutout 9 1/8" × 14 1/2" drawn inside: customer's sink.
- Stone overhangs the sink by 1/4" along all four sides (0.250" to 0.269"), up to 0.330" at the rounded corners.
- A black line 1" behind the bowl. Up to checker 0.42 the agent read it as the lip; since 0.43 it asks (2026-12-23).
- The 1 3/8" hole is centred 2 1/16" behind the sink edge; its near edge is 1 3/8" behind.
- The templater's email says nothing about the lip, and no lip is written in the DXF.

**Library cutout "Large Rectangle"** (both *Job A* vanities): cut line 17 3/4" × 11 3/4" with 1" radius corners. The cut line sits 1/4" inside the first black line of the block: 0.250" at the closest point on each side. The back and left lines of the block are not quite parallel to the cut line, so at one end of those sides the gap grows to between 5/16" and 3/8".

**Sink cabinet widths measured so far:**

| Job | Box | Between panels |
|---|---|---|
| Job C kitchen | blue, empty | 34 11/16" at the front, 34 13/16" at the back |
| Job A 79" vanity | blue, library Large Rectangle | 22 5/16" |
| Job A 40 3/16" vanity | blue, library Large Rectangle | 22 3/8" at the front, 22 5/16" at the back |
| Job B bar | black, customer's sink | 15 3/4" |
| Job K kitchen (the other templater) | dashed, corner sink base at 45°, customer's sink | 30" |
| Job M kitchen, right leg | black, empty (EMG sink) | 36 9/16" at the front, 36 5/8" at the back |

### R3f — Does the sink fit between the cabinet panels? (draft limits)

**Shop rule (2026-12-02),** on Job K: the sink barely fits and comes very close to the right panel of the sink cabinet, so the installers must put the sink in the cabinet before the countertop is laid on it; otherwise the sink is hard to install.

**A customer's undermount sink in a kitchen, too close to a side panel, is a CRITICAL** (2026-12-26, checker 0.52). For these sinks it takes the place of points 3 and 4 below, which stay for every other sink. The shop: "if the distance between the panel and start sink cut out is less than 2 1/8" then it may not enough space for installers to install anchors. It is applicable to undermound sinks with lips 1". If the sink is still undermount but sitting on the base then 1 1/8" disrtance is good as installers dont need extra 1" for anchors installation. Also this rule is not applicable to farmhouse sink as farmhouse is sitting on the base as well."

- **What each side needs,** from the cut-out to the panel: the reveal (as drawn, else 1/8"), the lip (as written, else 1"), and 1" for the anchors. A sink that sits on its base needs no anchors. An outline drawn round the cut-out is the sink's rim itself, and nothing comes on top. The number as it is shown, to 1/16", decides.

| The lip | On anchors, or not known | On its base |
|---|---|---|
| 1", or not written | **2 1/8"** | **1 1/8"** |
| 3/4" | 1 7/8" | 7/8" |
| 1 1/2" | 2 5/8" | 1 5/8" |

- **What it says** (the sum since checker 0.53): "Cut-out **7/8"** from the right panel, 1 9/16" from the left. Needs **2 1/8"**: 1/8" reveal + 1" lip (both assumed) + 1" for the anchors; on its base 1 1/8". Centered it has 1 1/4" on each side". The last sentence only where the middle is enough for more, and never in a corner cabinet cut off at an angle. A cut-out that runs past its panel: "1/2" past the right panel".
- **What is only assumed, it says** (2026-12-26). The shop, to the zoomed photo of 0.52, whose dashed rim nobody explained: "Agent thinks that sink lip starts right from the green line (start cut out) and measure 1" of the lip toward the panel but the truth is that countertop overhangs 1/8 from where the sink lip start. So agent must keep that in mind during sending zoomed in pcs of sink cutout and state that he assuemd the reveal is 1/8 and based on that he made all the calculations. Overall agent must keep that in mind always as well as CNC checker". The numbers had the reveal in them from the start; nothing said so. Now: "1/8" reveal + 1" lip (both assumed)"; with a lip the templater wrote "1/8" reveal (assumed) + 3/4" lip"; a reveal that is drawn has no "(assumed)" either; and an outline drawn round the cut-out says "7/8" to the sink's outline". The CNC check says it in the same words.
- **The question** goes with the lip, in one row: "[name], please advise the sink lip: customer's sink. Will it sit on its base?"; where the lip is written: "[name], please advise: will the sink sit on its base?" Only beside this CRITICAL, and only when he has not said it.
- **How the sink is held** comes from the templater's words, in the email or on the drawing, room by room as the lip does: on its base ("sits on its base", "on plywood", "no anchors"), on anchors ("on anchors", "not on its base"), or a farmhouse sink. "1 in, on its base" in one line is the lip and the base. "Could", "should", "if", a question and a quoted line are no answer; a line that says both isn't either. Words for all sinks count only where none name this room. The form in the shop's CRM can say "Farmhouse", for its own room, and only when the job is sure.
- **On the big photo** both distances, the tight one with the words "to the panel" where they fit. **On the zoomed photo** the whole cabinet, both distances, "left panel" and "right panel" as seen from the front, the sink's rim dashed, with a tick to it from the cut-out and `1/8" reveal + 1" lip` (checker 0.53), before the cabinet `30 11/16" between the panels · sink 30 1/2", reveal and lip assumed`, and off center both center lines by name. Its heading has the whole sum, on up to four lines. Where a corner cabinet leaves the tick's words no room, the heading has them.
- **Not judged so:** a farmhouse sink (never), a vanity's, one of the shop's own sinks and a drop-in sink. A sink wider than the space between the panels has point 1's CRITICAL, alone. The installers' line of point 3 goes with this CRITICAL as well.
- **On 230 drawings on record** nine kitchens turn red, at 7/8" to 2"; two more stand at 2 1/8" exactly, and are fine.

**Why.** An undermount sink hangs under the stone, between the side panels of the sink cabinet. With little room at the sides, the top cannot be set with the sink already hanging from it. The installers put the sink in the cabinet first, set the top, then lift the sink up to the stone.

**What the agent measures,** for every sink cutout inside a sink cabinet box:
- the space between the two side panels (already reported under R3)
- the sink's outer size, from the first of:
  - a black outline drawn all round the cutout, as drawn (the other templater draws one; the shop's library block has one too)
  - the cutout plus the lip stated in the email or DXF text for that drawing, when exactly one lip size is given there, plus the reveal on each side: the drawn overhang when the sink line is drawn, otherwise the usual 1/8" (Q19, answered 2026-12-09). The size is given as "sink 30" (cut-out + 1/8" reveal + 3/4" lip each side)", and the blue dashed rim on the markup sits that far out.

  With none of these, the outer size is not known. (Up to checker 0.42 a line drawn only behind the sink counted as its rim, too: see "The lip is written, never drawn".)
- as drawn: the free space from the sink's outer edge to each side panel, and the spare in total (the space between the panels minus the sink's width). Left and right are as seen from the front of the cabinet. Lengths are given to 1/32"; the spare is often under 1/16".

**What the agent says,** in one finding per sink at the worst level that applies (a customer's undermount sink in a kitchen: the rule above in place of points 2 to 4, since 2026-12-26):
1. **Sink wider than the space between the panels:** CRITICAL. The sink does not fit.
2. **Sink fits in total, but as drawn its outer edge crosses a side panel line** (more than 1/64"): WARNING. The agent gives how far it crosses and how far the cutout would have to move to centre the sink between the panels, and asks the templater. The installers' line goes with it when, centred, less than 1/2" a side would be left. The front and back lines of the box are not checked.
3. **Less than 3/4" free on either side** (the shop, 2026-12-07): WARNING for the installers, with the room they have for the sink anchors on each side. "Agent drew it and calculated distance to panels so guys will know how much of space they will have for anchors - perfect. By the way if the distance is less than 3/4" it should give a warning so installers will be aware." The limit applies to the free space as shown (to 1/32"), so a warning never shows 3/4".
   - **Less than 1/2"** (draft limit): the warning also says "Installers: put the sink in the cabinet before the countertop goes on."
4. **Outer size not known, and the cutout is less than 1 1/2" from a panel:** CHECK, asking for the sink's outer size. (A sink's rim usually reaches about 1" past the cutout.)
5. **A note the templater wrote on the drawing** is repeated word for word in the post, whatever the numbers say.

A sink that fits with 3/4" or more on each side gets no finding; the post still gives its size and the spare.

**A drop-in sink** (a red cut-out under 21", R3): only point 1, for the cut-out itself: a cut-out wider than the space between the panels is CRITICAL. Nothing else; no anchors warning and no installers' line, because the sink hangs from its rim on the stone.

**Reference case:** *Job K – kitchen*, the other templater, templated 2026-11-30, measured by hand from the drawing's coordinates and checked by the agent on a copy redrawn in the templater's layers.
- Corner sink cabinet set at 45°: 30" between the panels (dashed), 23 7/8" deep.
- Sink outline (black): 29 7/8" × 18 7/8", 1 1/8" outside the cutout on every side.
- Cutout (green): 27 5/8" × 16 5/8", 1/2" radius corners.
- Spare: 1/8" in total. Centred between the panels, that is 1/16" a side.
- As drawn, the cutout is centred on the countertop's front edge, 31/32" right of the cabinet's centre. So the sink runs 29/32" past the right panel line, with 1 1/32" free on the left.
- Note on the drawing: "Put the sink in the cabinet / Before countertops".
- **The agent's result:** one WARNING: the sink runs 29/32" past the right panel line, 1/8" spare, 1/16" a side when centred, the cutout moves 31/32" left; with the installers' line, and the note repeated.

**On the 13 real emails:**
- *Job I – kitchen*: CHECK. No outline and no stated lip, and the 31 1/2" cutout is about 1 1/2" from the left panel and 1 13/32" from the right in a 34 1/2" box. (A CRITICAL since 2026-12-26: 1 7/16" where 2 1/8" is needed.)
- *Job A* vanities: the library block's outer line is a full outline, 20 25/32" wide, in boxes of 22 5/16". 0.68" to 0.86" free on each side: fits. From 2026-12-07 each gets the 3/4" anchors warning: 23/32" free on the right of the 79" vanity, 11/16" on the left of the 40 3/16" one.
- *Job B – bar*: outer size not known since checker 0.43 (no lip is written); the cutout is 3 5/16" from each panel, so nothing is asked about the fit, only the lip (R3). Up to 0.42: sink 11 5/8" from the line behind it, 2 1/16" free on each side.
- *Job J – kitchen* and one more kitchen: outer size not known, but the cutouts are 3 7/16" or more from the panels. Nothing asked.
- *Job N – kitchen* (2026-12-07): island sink, green cutout 28 1/4" × 17 3/8", in a cabinet 31 1/2"–31 5/8" between the panels. Lip 3/4" from the email ("Sink lip 3/4 in"); no sink line is drawn.
  - Up to checker 0.15 the agent took the sink as 29 3/4" wide (cut-out + lip), shown as the blue dashed line. The shop: "If the blue dotted line is the sink lip then it is good job."
  - From 0.16 it also adds the usual 1/8" reveal on each side: 30", spare 1 17/32".
  - Free: 3/4" (0.743) on the left, 25/32" (0.784) on the right; before, 7/8" (0.868) and 29/32" (0.909). Not under 3/4" as shown (to 1/32"), so no warning. It is the only stored sink with a stated lip and no sink line.

**The reveal and lip are written on the drawing** (2026-12-10). At a customer's sink (a cut-out drawn on site) the markup writes what the sink fit used: `1/8" reveal · 1" lip`. The reveal is the stone's overhang over the sink as drawn, or the usual 1/8" when no sink line is drawn; the lip comes from the email or a text on the drawing ("no lip" when he wrote that), or reads "lip not given" when the agent asks for it. Where a sink outline is drawn, it says "sink outline as drawn". Nothing new for a shop sink (an empty box) or a library cut-out.

### R3s — Setbacks of every cut-out (information, 2026-12-04)

**The shop (2026-12-04), on *Job M – kitchen*:** measure the setback at the front and at the back, between the counter edge and where the cut-out starts, for the cooktop and the sink: from the wall to the cut-out, and from the finished (green) edge to the cut-out.

**What the agent reports,** every time and in the post, for every cut-out on a top: sinks, drop-in sinks and cooktops, in any colour, library cut-outs too.
- **Front:** from the finished edge in front of the cut-out (or a finished edge parallel to it, where the front steps), to the cut-out.
- **Back:** from the wall behind it to the cut-out: the templater's black line where he drew one, else the red edge (2026-12-26, as in R3w). On an island both sides are finished edges, and both are measured to the edge.
- **Behind a sink with no wall behind it** (an island, a peninsula, a bar) the number is not on the photo any more (2026-12-26, checker 0.52; the shop, on 35 5/16" behind an island's sink: "is useless here. We dont need this dimension on the island."). Under 5 1/2" it stays, because there the faucet has no room. The report and the JSON keep every number.
- **Direction:** square to the finished front edge, not along the cut-out's own long side.
- **Where on the cut-out:** from the straight part of its sides, not its corner radii (a round or oval cut-out: its nearest point).
- **Not parallel:** when the two ends differ by more than 1/16", both are given; when only the middle differs (a bowed side), the range.
- **Precision:** to the nearest 1/16", with the decimals.
- **No standard yet** for the front, nor for a cooktop: the numbers are for information. The back of an undermount sink has one since 2026-12-14 (R3w, below).
- **A box with no cut-out drawn:** the same two distances, to the box, labelled "sink box (no cut-out drawn)".
- **Where it shows:** a finding per top in the report, the JSON (per cut-out), one line per cut-out in the post (kept when the post is cut to length), and two thin arrows at each cut-out on the pictures, a setback that is not the same at both ends as `5 3/4"–5 13/16"`.
- **An empty sink box: the overhang from the cabinet line** (the shop, 2026-12-11, on *Job O*'s sink close-up: "overhang is measured incorrectly. It should start from the nearest black line to the overhang but agent measureed from sink cabinet here"). Where a black line (a cabinet line) lies between an empty sink box and a finished edge, the box's distance to that edge is not given: the overhang is, from the black line nearest the edge to the edge, drawn green as an overhang, and written "overhang 12 1/4" (from the cabinet line)" in the report and the post. Toward a wall, or with nothing between, the box's distance as before; a cut-out's setbacks are unchanged. *Job O*'s peninsula box: "overhang 12 1/4"" (seating) instead of 13 1/8"–13 1/4" to the edge; and the front of every empty sink box, which stands behind the front's cabinet line: "overhang 1 1/2"" instead of its 2"–3" to the edge (14 boxes on 13 drawings, three of them test copies).
- **A drop-in sink's setbacks are in the email's sink row** (the shop, 2026-12-11: "what is very important to measure setback from the front and back"): "✓ Sink: drop-in · 3 1/16" to the front · 2" to the wall".
- **Never for an outlet.**

**Reference cases,** *Job M*, measured by hand with the seam lines taken out; the agent reads the same.

| Top | Cut-out | Front (finished edge) | Back (wall) |
|---|---|---|---|
| Kitchen, 119 1/2" L-top | cooktop: red cut-out, 29 1/2" × 20 1/2" | 2 15/16" (2.905–2.957), from the stepped-out front | 2" (right end, 2.018) to 2 3/16" (left end, 2.168): not parallel to the wall |
| Kitchen, same top, right leg | sink: no cut-out drawn (EMG sink); black box 36 9/16"–36 5/8" × 21 13/16" | box at 2 5/8" (2.630–2.659) | box at 1 3/16" (1.155–1.175) |
| Wet bar, 69 15/16" top | sink: green, 13" wide × 15" deep, 3" radius corners | 4 1/2" (4.500) | 6 7/16" (6.410–6.448) |
| *Job N* kitchen, 61 13/16" island | sink: green, 28 1/4" × 17 3/8" | bottom edge (as drawn): 4" (4.000) | top edge (as drawn): 8 5/8" (8.625); an island, so a finished edge too |

**On the earlier templates:** 16 cut-outs and empty sink boxes on 15 tops of the 22 real drawings get setbacks. On the *Job K* test copy (a corner sink), the cut-out is longer than the angled front, so it is measured only where it faces that front (4 1/4"), not past its ends.

### R3w — The back of an undermount sink against the wall (2026-12-14)

**The shop (2026-12-14):** "The minimum distance between undermount start of sink cutout from the back to the finished wall ... is 5 3/4". The reason is that in case tall backsllash out of stone goes on the wall or 4" splash then it is gonna be 4 1/2" distance between the bakcspalsh and start of cut out and that`s enough for the faucet. ... If it is know there is not backsplash or there will be tile then if it is less than 5 3/4 then it is fine as thickness of the tile is normally 3/8 not 1 1/4 like stone." To the planning chat's three questions: the 4 1/2" for the faucet holds with tile ("yes"); "Keep 5" for the vanity"; "If agent does not know assume there will stone splash but agent can mention that that he assume there will splash with thickness of 1 1/4"". And: "it cant be nothing on the wall. It is always either tall splash, 4" splash maybe 6 or tile."

**The numbers since 2026-12-26** (checker 0.52). The shop, to the table as it was: "Adjust: Stone splash: 4", 6" or tall (1 1/4" thick) 5 1/2" / Tile (3/8" thick), or "no splash" 4 3/4" / Not known: the agent assumes a stone splash and says so 5 1/2" / Vanity, whatever is on the wall 5"". And on measuring from the finished wall, the templater's black line: "Yes. But if there is no black line then obviously agent will need to measure from red line".

| On the wall behind the sink | The back of the cut-out at least this far from the finished wall | 2026-12-14 to 12-26 |
|---|---|---|
| A stone splash: 4", 6" or tall (1 1/4" thick) | **5 1/2"** | 5 3/4" |
| Tile (about 3/8"), or "no splash" | **4 3/4"** | 4 7/8" |
| Not known | **5 1/2"**: a stone splash is assumed, and the finding says so ("with tile 4 3/4" would do") | 5 3/4" |
| A vanity, whatever is on the wall | **5"** | 5" |

- **Which sinks:** every undermount cut-out on a top against a wall: one drawn on site (green), or one of the shop's library sinks. Not judged here: a drop-in sink (red, its rim on the stone), a cooktop, an empty sink box (the shop adds the cut-out: the CNC check judges it, A1), an island's sink (no wall).
- **Measured** as R3s measures the back, square to the front edge, the closest point: from the templater's black wall line, up to 1 1/2" behind the red edge, where it stands behind at least half of the cut-out's back; else from the red edge (until checker 0.51 always from there). A cooktop's distance to the wall is measured the same way, so that one photo measures one way.
- **What is on the wall:** a stone splash when the drawing has splash pieces or shows the tall splash to come behind a run, or when the email or a note on the drawing names a splash with its height ("4" splash", "6 inch backsplash"), a tall or a full-height splash. Tile when the email or a note says tile, or "no splash" (there is always something on the wall: no stone splash is tile). A stone splash wins over tile ("4" splash, tile above": the faucet meets the splash). Then the job's Details form in the shop's CRM (Moraware), when the service found the email's job there (Task 38, 2026-12-15) and is sure of it (Task 67, below: a job with no template date near the email gives nothing): its Backsplash field, read as stone (a height such as 4", full height, FH, tall, a stone word), tile (a tile word; "None" or "No splash": there is always something on the wall), or not known ("TBD", "as per template", empty). The drawing and the templater's words come first. Otherwise not known.
- **The room:** the job type (kitchen, vanity); any other job (a bar) by the top's depth, as the CNC check does: 23" or less is a vanity.
- **Under the limit: WARNING**, with the distance, what is on the wall and how that is known, and how much more is needed. The email's Sink row: "**5 1/4"** from the wall: under **5 1/2"** (splash assumed)". On the photo "5 1/4" to the wall" in the warning's color, the pin beside it, and no zoomed photo. A sink that is fine says so in its R3s line: "(R3w: at least 5 1/2", kitchen, stone splash assumed)".
- **Bare studs** (the shop: "not the studs - that`s something agent can check based on photo [the templater] send and ask in the initial AI analysis, and if [the templater] accounted for sheetrock thickness"). When the AI's job reader sees the wall behind a sink with no sheetrock yet (bare studs) clearly in a photo the templater sent, and his note does not say he allowed for the sheetrock, he is asked once per email, first among the questions, as a confirmation: "The photos show bare studs: you allowed the usual 1/2" for the sheetrock, right?" Nothing else changes: the wall is where he drew it (the shop, 2026-12-15: "when [the templater] sends a dxf and there is not sheetrock he always assumes there will be sheetrock half inch thick so shifts wall line in advance"). Until then (Task 37) the service had taken the finished wall 1/2" closer than his red edge, with a warning of its own, and so had the CNC check's A1. The job record keeps what the reader saw with the template.
- **The shop's CRM** (Task 38): the report, the email and the chat get one line, "Moraware: <job> (<list>), template <day>, backsplash <value>, sink <value>" with the link, or "Moraware: no sure match" with the candidates, or "Moraware: not reached". How the job is found: `docs/ARCHITECTURE.md`, "Moraware".
- **Which job, and how sure** (Task 67, 2026-12-17; the shop: "i am afraid that agent will match to wrong job from moraware and the mistake will be carried over"). The shop marked the match on the templater's last 50 emails: 44 right, 1 wrong job, 4 with no job found, 1 left open. In every one of the 49 with a known job, the CRM dated that job's Template activity on the email's day (43), the day before (4) or 3 days before (2); the wrong job had no template date at all. So:
  - **The template date decides.** A job is taken as sure only when the CRM dates a Template activity of it on the email's day or up to 4 days before (3 measured, a Friday's template sent on Monday; one more for a Monday off). None was dated after its email, so no day after counts.
  - **The calendar finds what the name does not** (the shop: "open a calendar with the date [the templater] sends the message and see if any jobs that are on calendar with template event for this date"). A job whose name fits only in part is taken when it was templated on the email's day or the day before: the last name with another first name (the shop: "by last name and latest job created agent could have found it"), or the first name with a last name spelt a little differently or sounding alike (the shop: "last name is a little bit of different but ... agent could have shortlist this job"), or one name with the room that the job's name holds too ("Nadia - vanity" for a job named "Nadia_vanity"). The line then says what the email said: "found by its template date (the email says "…")". Never when a job by the whole name is there with no template date: then no job, and both are named.
  - **Two jobs templated near the email:** the room word of the drawing or the subject decides when one job's name or form holds it ("table", "hearth"; the shop: "in [the] DXF file name there is a "table""), then the job templated on the email's own day; else no job, and the line names them with their template dates.
  - **A job with no template date near the email is not sure.** The line says "Moraware: job not sure: <job> (<list>), it has no template date; nothing is taken from it". Its form is not used: R3w assumes a stone splash, as with no job, and says "the Moraware job is not sure, so its form is not used". The job record keeps the job with no form, no account and no salesperson, so the CNC check takes nothing from it either.

### R3c — The center of a sink and the middle of its cabinet (2026-12-24, checker 0.46)

**The shop,** on a black line in the box of a vanity's sink: "[The templater] drew a line a little bit shifted from the center to the left - that line will be center of the sink and it is clearly shifted as you can see and it is also not same as cabinet center overall but the most important it is not center of the cabinet itselft. This must a warning but not critical".

**What the agent measures,** for every sink cabinet:

- the sink's center: the middle of its cut-out; with an empty box, the black line the templater drew through it, square to the front. That line is the sink's center and nothing else: it is no cabinet line (one had been read as a seating overhang of 11 13/16").
- against the middle between the two side panels of its cabinet, half way back. Left and right are as seen from the front.

**What it says.** Up to 1/4" off: nothing. More: a WARNING, never a CRITICAL, and always a question: "Sink: center 1 3/8" left of the middle of the sink cabinet: is that right?" When the sink sits in the middle of the whole cabinet instead (within 1/8"), it says so: "center 1 1/4" left of the middle of the sink cabinet (it is the middle of the whole cabinet): is that right?"

- **Always a warning** (2026-12-26, checker 0.52). The shop, on a kitchen where the templater had explained it: "Also a regular alarm should the fact that sink center is not aligned with the sink cabinet but no need to zoom in. But in this particular case it will be zoomed in anyway because of proximity of side panels so more info about off center wont hurt". So also where he explained it, then with "as you wrote" in place of "is that right?", and also beside the CRITICAL of a sink too close to a panel (R3f). The AI review never lowers it.
- **On the photo** the sink's center is a thin orange line with the pin on it, the cabinet's middle a thin gray dashed one beside it, and "1 3/8" off center" next to them. (The shop: "it is not possible to see anything as the right grey line is so thick. It is overlapping.") No zoomed photo of its own: it is a WARNING.
- **Not asked:** two sinks in one cabinet; a box with neither a cut-out nor a line; and a sink of which the fit (R3f, points 2 and 3) already says how far its cut-out must move to the middle (*Job K*); a corner cabinet cut off at an angle, which has no plain middle (2026-12-24, checker 0.50).
- **What the templater wrote is not asked again** (the same day). When his words say that the sink is not in the middle, or that he moved it ("the sink cabinet is not centered with the window, I cheated it half an inch, the customer agreed"), the warning says "as you wrote" and asks nothing. (From 2026-12-24 to 12-26 it was a NOTE, gray on the photo.)

**On the stored drawings:** 58 sinks with a center, 27 told by their cut-out and 31 by the line. 52 are within 7/32" of the middle, none is between that and 9/16", and six are 9/16" to 1 3/8" off, on five drawings.

### R4 — Installation gap on red edges: 1/16" to 1/8"

**Shop rule:** the black line outside a red edge is the wall as measured. The red line is what the CNC cuts, 1/16" to 1/8" inside the wall. The space between the two is the installation gap, and the agent checks that it was added at every wall.

**The shop (2026-12-23),** three answers of one afternoon:

- "I agree but gaps must indicated by agent and if there is no black line but only red then it must be a warning (not ctirical) asking if 1/16 or 1/8 or any gap was added". So anything from 1/16" to 1/8" is fine, every wall shows its number, and a wall with only a red line is a WARNING.
- "not just gap - installation gap". So it is called that everywhere: in the email, on the pictures, in the post, in the report and by the AI. Never just "gap", "wall gap" or "gap to the wall". Two other things keep their word: the space a straight cut leaves at an uneven wall (R2) and a gap in an outline (R0).
- "there should be a separate note about installation gap for right wall". So a wall is asked about on its own, not once per top.

Before, 2026-12-07: "Installation gap can be 1/8 or 1/16 - it is not a warning but agent must just mention it and reflect on the drawing." With no black line at all, either the templater added the installation gap and deleted the wall lines for simplicity, or he turned the wall lines red without adding one. It is hard to say, so the agent asks.

**One number everywhere:** the installation gap to the nearest 1/32", on the picture, in the list, in the post and in the findings' titles. Decimals stand only in the report's detail lines. (Until checker 0.43 the list said "0.100"" beside a picture that said "1/8" !".)

**Never at a waterfall's floor** (the shop, 2026-12-24): the stone stands on it. No question, no dashes and no size there (R10).

**How the agent checks,** for every red edge of a top:

1. A black wall line runs along the edge and the red edge sits 1/16", 3/32" or 1/8" inside it: fine, INFO. The number stands in grey right at its wall on the picture, the list has a row "✓ Installation gap: 1/16" and 3/32" at the sides", also beside a problem row, and the post has one line. The templater's software writes 0.062" and 0.125"; 0.080" and 0.100" both read 3/32". The agent judges the installation gap along most of the edge (the middle value), because wall lines bend away at the corners. Until 2026-12-23 only 1/16" and 1/8" were fine, within 0.010".
2. The wall line is there but the installation gap has another size: WARNING, "Top edge: 3/16" · should be 1/16" to 1/8"", and `3/16" !` in orange at the wall. Example: the *Job O* dry bar's 24 1/4" angled wall, where it runs from 0.005" to 0.224" (middle value 0.200"). A red line right on the black line (under 1/32") has none: "none: red on the black line · should be 1/16" to 1/8"", and `none !`.
   - **A wall line along part of the edge is not a warning** (the shop, 2026-12-12: "Agent must only pay attention if the black line is not closed at the overhang"; the templater leaves black lines open, and draws the final lines by copying them with an offset). The installation gap is given where the wall line runs (INFO, "the wall line runs along 43% of the edge; the rest is not flagged"), with its number at the wall on the picture.
   - **Measured along the red edge as drawn,** its lines and arcs, not corner to corner: a black arc that follows a red arc is a wall line like a black line, and so is a black line whose end runs on past the corner (at least 1", most of it within 1/4" of the outline). Before this, three edges warned "a wall line on 43%/54%/67% only" although the wall line ran all along them, 1/16" or 1/8" out: *Job Q*'s master (a red line and a flat arc), *Job S*'s coffee bar (a flat arc and a line) and *Job O*'s dry bar (two lines with a 1° kink); in each, one black line ran on past the corner and was not counted.
   - **A wall line further out** (Task 71, 2026-12-21, checker 0.42; the shop, on the range splash of *Job X*: "agent did not notice the wall line on the right but agent missed it"). An edge with no wall line within 1/4" is looked at once more: black lines outside it up to 1 1/2" away, parallel to it within 2°, the nearest ones, joined along the edge (a line and an arc one after the other), together along half of it or more. An arc bowed less than 1/16" is read as a straight line. The distance is then measured and judged as any other: it is more than 1/8", so it is a warning, and the question gives the number: "3/4" to the wall on the right: on purpose?". About 1 1/4" is what the other wall's stone splash needs, and the details say so. On *Job X* the wall was drawn 0.73" to 0.83" to the right as a flat arc (radius 314", bowed 1/32") and a line; it was the distance that hid it, not the arc.
3. **Only a red line, no black one: a WARNING for each such wall,** on a top and on a full-height splash, never a CRITICAL. (Until checker 0.43 it was one question per top, "installation gap cannot be confirmed".)
   - On the picture: orange dashes where the black line would be, the finding's pin on them, and "installation gap ?" beside it where the words fit.
   - The note beside the picture, one per wall: "Installation gap. Right end: no black line. Added: 1/16", 1/8" or none?". From five walls on one picture on, one note with all their numbers: "No black line on 6 walls. Added: 1/16", 1/8" or none?".
   - The email's list has one row per drawing, with all its labels: "No black line on the back and right end. Installation gap added: 1/16", 1/8" or none?", or "on 4 walls of 3 tops" where that is shorter; 90 characters at most.
   - **A step under 6" beside a longer wall** (its length as it is written, to 1/16") gets no number of its own: the longer wall's finding names it. When every wall of a piece is that short, the longest is asked about.
   - **The AI review never lowers it** (the service refuses, as for the sink lip), unless the templater's own note, in his email or on the drawing, speaks of the installation gap: then it goes, with its dashes and words. A question of the AI about it is dropped: the row asks it already.
4. **A short red step (under 2") at the end of a wall** is not judged and not listed, because the wall line turns away there (2026-12-09, the agent's own reading). It is a red edge that reaches a longer red edge (the wall) one way and a finished edge the other, through other short red edges. Example: the 1 1/8" steps at both ends of the *Job M* kitchen bar; up to checker 0.15 each got a "wall line covers only 33%" warning. On four more drawings, *Job N*, *Job O* kitchen, *Job E* and one more kitchen, steps of 1/4"–1 7/16" with no wall line dropped out of the question; it stays for the walls themselves.

**On a full-height splash (R9; Task 39, 2026-12-15).** The shop: "today installers complained about one job where they were installing tall splashes and they told [the templater] did give installation gaps for splashes. Either 1/16 or sometime 1/8. Nothing it was! ... in case there is not black line and just red then it must be a warning and question should go to [the templater] if he allowed for a gap". So a full-height splash had the WARNING first; since 2026-12-23 tops have it too, in the same words. Not judged: the bottom edge (it stands on the counter), a tall splash only sketched for later (a black outline), plain splash strips, fireplace jobs.

**Hints the agent adds when there is no wall line:**

- Where the installation gap is drawn, the splash on that edge follows the wall line and is about 1/16" longer than the red edge. A splash exactly as long as the red edge suggests that none was added.
- A black mark that ends exactly on the red edge means wall and red line coincide at that spot.

**Reference cases:**

- *Job B – bar*: all three walls have the wall line and an installation gap of 0.062". Pass. The side splash is 24.735", the same as the wall line and 0.060" longer than the red edge.
- *Job A – master*: no wall line on any of the four red edges. Both splashes on the 40 3/16" vanity are exactly as long as their red edges.
- *Job C – perimeter*: no wall line on any of the three red edges. The one black mark left, at the polish stop, ends exactly on the red edge.

Before 2026-12-07 every installation gap of 1/8" was a warning: two on *Job N*, four on *Job O* (kitchen and dry bar), and on Job D (kitchen and bar top), Job G (hearth) and *Job M*. On 2026-12-23 eighteen more warnings went, on 0.080" to 0.140"; six stay (5/32" and 3/16"), and 235 walls on 79 of the stored drawings have only a red line.

### R5 — Polish map (information, every job)

**Shop rule:** the agent must check and advise where polish is needed and where it stops, with exact measurements of how much is polished.

**What the agent reports for every piece:**

- Each polished run in order around the piece: straight lengths and corner radii.
- Every polish stop. A stop part-way along an edge, where the wall ends, is reported under R5a below.
- Total polished length per piece and for the job, in inches and feet. Polished sink cut lines are listed separately.
- The end of an overhang left open (R0, 2026-12-12) is listed, not counted: "Open 1 1/2" at the left end of the bottom edge: asked (R0), not counted."

**Reference case:** *Job C – perimeter*, templated 2026-11-05. One L-shaped top, 48" × 138 9/16".

- Polished run, 161.26" (13.44 ft): 1/4" straight, 1/4" radius corner, 21 3/4" front of the short leg, 1/2" radius inside corner, 112 1/8" front of the long leg, 1/2" radius corner, 25 3/16" exposed end.
- Polish stop on the left end: polish wraps the 1/4" radius corner and runs 1/4" up the end, so it stops 1/2" (0.501") from the front edge. The other 24 15/16" of that end is unfinished. The templater's black mark is exactly at the stop.
- Unfinished: back wall 48", right wall 138 9/16", left end 24 15/16".

**A length only where the color changes** (2026-12-26, checker 0.53). The shop, on a tall splash with "polish 23 1/2"" and "polish 13 3/16"" along its sides: "agent should not state how long are polished sides. Only when red line turns green then we measure how line is green line polished or if red turns yellow or if yellow turn green." So, on the photo, in the list and in the post:

- **A side that has one color from corner to corner has no length.** The list names it: "✓ Polish: right end, top, opening". The names: left end, right end, both ends, top, ledges, opening, underside. The pieces of a splash cut at its seams have sides, not ends.
- **Where the color changes along one straight edge,** red to green, red to yellow or yellow to green, the polished stretch has its length, and the photo its ring at the change: "top edge 17", from where the red ends". From yellow to green it is the green stretch: "from where the 7 3/4" yellow ends". "Top edge" is an edge at the splash's very top; a stretch on a lower edge is a "ledge". With an outlet right under it the ring is smaller, so that it stays off the outlet.
- **The full report keeps every length,** as the first rule of R5 asks. Fireplaces stay as they are (R8). On tops nothing changes: every such change on record there goes from red to green (R5a).

**A tall splash's top edge past the upper cabinet: CRITICAL** (2026-12-26, checker 0.53). The black line over the top edge of a full-height splash is the bottom of the upper cabinet. Where that line ends 1/2" or more before a corner whose other side is polished, nothing covers the bit of the top edge past it, and people see it. Where the templater drew that bit red it stays rough. The shop, to a picture of one, asked whether it is a warning or an alarm: "Yes, it must be a critical warning with a separate zoomed in pic."

- **Its size:** from the end of the black line to the corner. The list, row Polish: "✕ Top edge, right end: the last **1 3/8"** past the upper cabinet is red. Nothing covers it: polish it too?"
- **On the photo** a ring round that bit, its pin beside the ring, and the words `1 3/8" red, polish ?`. **On its zoomed photo** the black line named "upper cabinet", the bit thick and named "not polished" with its size, and "polished end" at the side.
- **Not judged:** a corner at a wall or at any side that is not polished; a top edge with no black line at all (R4 asks about that one); less than 1/2"; a low splash or a top. The AI never lowers it.
- **On record** three of 230 drawings: 15/16", 1 1/4" and 1 3/8". On six others the top edge turns green right where the black line ends, as it should.

### R5a — Polish where the wall ends (returns)

**Shop rule (2026-11-30):** very often the overhang must be polished where the wall or panel ends. The agent must always notice it and say, in inches to the 1/16", how much needs polishing. Where a red line turns green, the edge becomes exposed and needs polish.

**How the templater draws it.**

- An edge that runs along a wall or panel is red up to the point where the wall ends. From there to the corner it is green, or yellow, usually round a 1/4" radius corner onto the front.
- At that point the black wall line usually turns away from the edge, or the cabinet line runs out to it, or a short black tick is drawn outside.

**What the agent reports, every time and in the chat post.** One line for each place where red turns green or yellow part-way along one straight edge (a return):

- which top, and which end
- how much to polish, to the nearest 1/16", with the exact decimal: measured from the edge the polish wraps onto, back to where the wall ends
- what that is made of: the straight part and the radius corner (or a square corner)
- whether the corner after it is drawn black
- whether a black line ends at that point (within 1/4"), marking the wall end

A wall drawn as a very flat arc counts as straight; the red and the polished part must meet at one point and run within 10° of each other.

**R1 change.** A polished stretch that carries on from a red edge is a return, not an exposed side, however long it is. It needs no cabinet line. Before this rule, a bar top on a knee wall with two 2 3/4" returns got a false critical, "overhang not added".

**Also asked (a WARNING since 2026-12-16; a CHECK before, see R0).** A stretch drawn black that carries on from a red edge into a polished corner or edge may be a return the templater forgot to colour. The agent gives the length it would be if polished. When the same top has a polished return of about the same length (within 1/4"), the agent names it as the likely match. That black stretch is asked about once, here, not again under R0.

**Reference cases** (values checked against the drawings' coordinates):

| Top | Return | Polish | Made of |
|---|---|---|---|
| Bar top on a knee wall | one end, back side | 3" (3.000) | 2 3/4" + 1/4" radius |
| | other end, back side | 3" (3.000) | 2 3/4" + 1/4" radius |
| | other end, front side | 1" (1.026) | 3/4" + 1/4" radius |
| | first end, front side | drawn black: 1" (0.971) if polished | 3/4" + 1/4" radius, both black → ask; likely as the other end |
| Drybar | one end at the front | 1 1/2" (1.483) | 1 1/4" + 1/4" radius |
| Vanity-size top | one end at the front | 1 1/2" (1.500) | 1 1/4" + 1/4" radius |
| L-shaped kitchen run | end at the front | 1/2" (0.501) | 1/4" + 1/4" radius; the templater's mark at the stop |
| Kitchen bar top | one end, both sides | 7 1/4" (7.274) and 1 1/2" (1.500) | 6 3/4" + 1/2" radius; 1 1/4" + 1/4" radius |
| | other end, both sides | 7 5/8" (7.605) and 1 7/16" (1.446) | 7 1/8" + 1/2" radius; 1 3/16" + 1/4" radius. The corners are drawn black: asked until 2026-12-07, now read as green (R0) |
| Kitchen top | one end of a back wall | drawn black: 2 11/16" if polished | a black line carrying on from the red wall into the polished front |

**Never asked.** Whether the wall or panel runs the full depth of an end, or stops short so part of the end should be polished: a red edge runs to its end (the shop, 2026-12-12, on the AI's question on *Job Q*: "Of course the wall or panel runs toward the end. Omit this one."). The checker does not raise it, and the AI review drops such a question.

### R6 — Corners: no square corner, outside or inside

**Shop rule:** the agent always checks radii, everywhere, not only on outside exposed edges. Only the presence of a radius matters: a corner cannot be 90 degrees, on an outside corner or on an inside corner (for example the inside corner of an L). A square corner gets a warning. Radii on one top do not have to match: Job C has 1/4" at the polish stop and 1/2" at the exposed end, and that is good as drawn.

**Where no radius is needed (shop rule, 2026-11-26):**

- **Where two red edges meet: never a radius** (the shop, 2026-12-07: "there should be never a radius when 2 red lines meet. It is unfinished, maybe wall or panel to which counter adhere to.").
  - Outside or inside, at any angle: the agent lists the corner with its angle ("wall") and does not warn.
  - Before this, a red inside corner was flagged: a 1/4" step in the wall on *Job N*, two on *Job O*, and five on the earlier templates.
- **Red cut-outs: never a radius either** (the shop, 2026-12-09: "cook top cut out is always red lines (unpolished) so there should be never any radiuses").
  - The corners of a red cut-out, cooktop or drop-in sink, are listed ("red cut-out") and never flagged.
  - Up to checker 0.15 every cooktop got four warnings: *Job E*, *Job M* kitchen, the 78 5/16" island and two more kitchens.
- **Backsplash strips.** The templater does not template splashes, only draws plain rectangles. The agent does not check or mention their corners.
- **An appliance edge (shop rule, 2026-11-30).** The yellow line is an appliance edge: a range or other appliance stands against it, so no radius is needed there. An outside corner where green meets yellow, or yellow meets yellow, is listed with its angle ("appliance edge") and not flagged. Since 2026-12-11 inside corners too: **no radius where a yellow line meets another edge**, a slide-in range goes there (the shop, answering the agent's question on *Job R*: "Regarding yellow cut - no radiuses in the corners. There will be slide in range. Never radiuses in the corners where yellow lines are"). *Job R*'s range notch had two square inside corners flagged; they are listed as appliance edges now.

**How the agent reads a corner:**

- A corner is any spot where the edge changes direction by 20° or more. Walls wiggle by 1° to 2° from point to point; real corners on the templates so far are all within 10° of square.
- A corner drawn as an arc has a radius. The agent lists it with its radius and says whether it is an outside or an inside corner. An arc under 1/32" counts as square.
- A corner where two lines meet at a point has no radius. The agent gives the angle between the two edges.
- Cutouts are checked too. A cutout's corners are inside corners in the stone.

**Warning:**

- A square outside corner between two green edges on a top. (Green meeting yellow is an appliance edge, above.)
- Any square inside corner on a top, unless both its edges are red: the inside of an L, a corner of a green (polished) cut-out.

**Not flagged, the agent's own reading (to be confirmed by the shop):**

- **A black step under 1/16"** (2026-12-24, checker 0.51). A black bit that closes the outline can miss the line beside it by a hair, 1/32". No radius fits on such a step, and the bit itself is asked about: "drawn black: polished?" (R0). Before, the same place also said "no radius". A step drawn in a color, or a longer one, is judged as ever.
- A polished edge that runs into a wall with no radius: green meeting red at an outside corner. Examples: Job C's exposed end at the right wall, the front of a vanity at a side wall. A radius there would open a gap at the wall. Every top so far has one or two.

**Asked, the agent's own reading of the shop's "never a radius" (not seen on a real template yet):**

- A radius drawn where two red edges meet: CHECK. The corner sits against a wall or panel, so it should be sharp.
- A cooktop cut-out drawn with rounded corners (1/32" or more): CHECK, "cooktop cut-out drawn with rounded corners: should be square", because the shop says a cooktop cut-out never has a radius. Drop-in sink cut-outs are left alone: the makers' templates often have round corners (1"–1 1/2").

**Limit:** the agent cannot tell a wall from a panel, because both are red. Where a front corner stays visible beside a panel, the templater wraps the polish round a radius (Job C, left end). If he drew such a corner square, green meeting red, the agent would not flag it.

**Reference cases** (nothing flagged on any of them):

| Top | Corners with a radius | Between walls, no radius | Polished edge into a wall, no radius |
|---|---|---|---|
| Job C kitchen (L-shaped) | 1/4" outside at the polish stop, 1/2" inside at the L, 1/2" outside at the exposed end | 2 (90.2°, 91.2°) | 1 (exposed end at the right wall, 89.4°) |
| Job A 79" vanity | 1/4" outside, front to right end. Sink cutout: four at 1" | 1 (91.5°) | 2 |
| Job A 40 3/16" vanity | 1/4" outside, front to left end. Sink cutout: four at 1" | 1 (90.5°) | 2 |
| Job B bar | None on the outline (the front runs wall to wall). Sink cutout: four at 1" | 2 (94.2°, 96.6°) | 2 |

Angles are as drawn at the corner itself. Job B's 94.2° and 96.6° come from the last few inches of walls that R2 already reports as uneven.

**Checked on test copies** (one thing changed on purpose):

- Job C with the inside corner of the L squared: warning.
- Job C with the corner at the exposed end squared: warning.
- Job B with one corner of the sink cutout squared: warning.
- A wall jog: neither of its corners gets a warning (before 2026-12-07 its inside corner did).

**Radius notes on the drawing** (2026-12-10). The shop: "I need agent to mark all radiues in every conrner where the it is not squared. SMall notes next to each corner. In case it is squared and it complies with rules then no need to state radius at tall". On the markup every corner drawn with a radius gets a small note next to it, `R 1/4"` (to the nearest 1/16"), just off the arc on the side away from the stone: outside the piece for an outline corner, inside the opening for a cut-out; with no room there, on the stone right at the corner. Fireplace pieces get them too, and so does a curve bigger than a corner (an arched top: `R 31 1/16"` on the Job G surround). A square corner the rules accept gets no note; one that needs a radius keeps its red ring. Two corners of one radius right beside each other (a small jog) share their note, and a cut-out's radius is written once. The key says "R = radius". Nothing changes in the report.

### R7 — Range opening (information, 2026-12-07)

**The shop (2026-12-07), on *Job N*:** "I always need agent to measure in 3 points distance between the 2 pieces where range goes in."

**In three spots on the photo and in the email** (2026-12-26, checker 0.52). The shop, on a kitchen where one arrow stood for all three: "The distance between 2 pieces where the range should be measure in 3 spots (front, rear and middle)". Three arrows, front, middle and rear, each with its size, the middle one with `30" range`. The row: "30" front, middle and rear", or each size where they differ: "30" front · 30 1/16" middle · 30 1/8" rear". In a small opening an outer arrow stands a little further in, clear of the strip of stone behind the range and of a ring at its corner; the pins stand beside the opening; and the word "range" goes before a number does. When all three are the same, an outer number may still go for want of room; when they differ, none.

**What the agent looks for.** Two tops, each with a yellow (appliance) edge, facing each other across a gap: the range goes between them. The tops sit where they go in the Exploded View, so the gap is the opening as templated. The agent measures only when the two yellow edges:
- are nearly parallel (within 5°) and face each other
- overlap along most of their length
- are 20" to 60" apart

Otherwise it says nothing. A range at the end of a run has only one yellow edge.

**A range notch** (the shop, 2026-12-11: "agent should measure like a normal range opening"): a notch cut into one top, edged yellow on its sides, where a slide-in range goes, is measured the same way, between its two facing sides; the back is the end where the notch's third yellow edge joins them. *Job R – kitchen*: a 30" × 25 1/2" notch in the 115 15/16" L-top, "30" at the back, 30" in the middle, 30" at the front (a 30" range)"; the email's ✓ row "30" front, middle and rear".

**What the agent reports, every time, on the picture and in the post:**
- the distance between the two yellow edges at three points: at the back (the wall end), in the middle and at the front, about 1" in from each end
- measured square to the edges, to the nearest 1/16", with the decimals
- if the three differ by 1/8" or more, a CHECK (the agent's own reading): the opening is wider at one end

**Standard widths** (2026-12-09, from the makers' instructions; see "Standard sizes"):
- The agent names the standard range width the opening is for: the nearest of 24", 30", 36", 48" and 60" to the narrowest of the three. Example: "Range opening: 30" at the back, 30" in the middle, 30" at the front (a 30" range)". It is in the finding, the JSON (`range_width`), the post and on the picture: one arrow with `30" range` on it, three arrows only when the three sizes differ.
- A range needs its full nominal width: a 30" range is about 29 7/8" wide and needs a 30" opening.
- When the narrowest of the three is 1/16" or more under that width: WARNING, "range opening 29 13/16": narrower than a 30" range needs" (the agent's own reading).
- So far every opening is exactly 30" or 48"; the *Job K* test copy is 30 3/16". No warnings.

**Reference cases:**

| Job | Between | Back | Middle | Front |
|---|---|---|---|---|
| *Job N* kitchen | 26 1/16" top and 55 3/16" top | 30" (30.000) | 30" (30.000) | 30" (30.000) |
| *Job O* kitchen | 80 3/8" top and 47 9/16" top | 48" (48.000) | 48" (48.000) | 48" (48.000) |

On the earlier templates four more openings, each 30" (30.000) at all three points between two yellow ends about 25 1/2" long: Job D kitchen, Job F (main file), Job L, and one more kitchen. The *Job K* test copy reads 30 3/16".

### R8 — Fireplace jobs: hearth and surround (2026-12-09)

**The shop (2026-12-09), on *Job P*** (a hearth and a surround, with a photo): "I will agent to determine it from email and general context that sometine it is not counters but fireplaces. So with fireplaces and hearths there are different rules: 1. I attached a drawing created by agent. There no readiuses anywhere. either it is yellow, black, green or red. No radiuses. Agent also should not write anything about cabinet lines. F5 installation gap - should be disregarded. 2. On another screenshot there is hearth and we can see yellow line transits into green. That means yellow is flat edge and green is bevel edge. We need to measure how much of flat edge it is"

**Telling a fireplace job.**
- The area name in the file name, as before: surround, hearth, fireplace, mantel, and also firebox.
- When the file name gives no known area:
  - the email subject, then the email text ("fireplace", "hearth", "surround", "mantel", "firebox" as words; a tub or shower surround is not one)
  - the shape: a surround is one piece shaped like an upside-down U round the firebox opening, red only at the feet of its two legs (the feet short and on one line, the opening between them)
- A file named for another area (kitchen, vanity, bar) is never turned into a fireplace by the email. Nor is a drawing that shows a cabinet (a cabinet line, a sink cabinet box, a library or a red cut-out), whatever the email says: a kitchen email can mention a fireplace. On *Job E* the customer decided not to do the fireplace surround, and the mil suite file (no known area name) stays as it was.
- The report says how the type was found, e.g. "type: fireplace (from the email subject)", and an R8 line says it for every fireplace job.
- The service writes the email's subject as the first line of the email file it gives the checker ("Subject: …"), so the checker and the markup both have it.

**What changes on a fireplace job.** R1, R2 and R3 were already skipped. On top of that:
- **No radius checks (R6).** No corner is flagged, whatever its colours. Corners are listed in the report only ("not judged"). No red rings.
- **Nothing about cabinet lines.** No "no cabinet line" on the picture, nothing in the post, and the report leaves out the cabinet-line and island sections.
- **No installation gap (R4).** A red edge on a fireplace piece stands on the floor or against the wall. No reading of it, and no warning for an edge with only a red line.
- **No range opening (R7)** (the agent's own reading): yellow is the flat edge here, not an appliance edge.
- **No splash.** Every piece is a fireplace piece, even a narrow one, and the post has no splash line.
- **Only the hearth has an edge profile** (the shop, 2026-12-11, answering the AI's question on *Job P*: "Edge profile like bevel for example are only done for hearth and never for surrounds", and "SUrrounds always stands on the hearth"). Green is the bevel only on a hearth. On every other fireplace piece (a surround, a mantel) green is the plain polished edge: reported as polish, outside and round the opening, never as bevel, flat or profile, with no flat or bevel ticks on its picture; the email row reads "✓ Polish: 245 11/16"". Which piece is the hearth: the piece in a file named for the hearth, or the one the email or the drawing calls the hearth; when a fireplace file names neither, the upside-down U is the surround (as before) and any other piece is taken as the hearth; the report says how it was told. Fireplace pieces are named by what they are, in the report, on the pictures and in the email: "58" surround", "65 7/8" hearth". The review never asks whether a surround gets a profile, nor where its legs stand: a surround always stands on the hearth. Before 0.25 the *Job P* surround was "bevel 245 11/16"" and the *Job G* surround "bevel 256 15/16""; both are polish now.

**Green on a hearth is the eased edge (Task 47, 2026-12-15).** The shop: "AI just decided it itself there will be a bevel on the hearth but [the templater] did not mention it nor he did not put any text on the template. In that case it is just eased edge. Agent should not treat hearth with bevel edge by default. Green line is eased edge by default unless [the templater] mentioned something different". The bevel of *Job P* came from the templater's words, never from the colour. So:
- Green on a hearth is the eased, polished edge, as green is everywhere: "Polish (eased) 61 3/16"". The words bevel, profile or flat edge are not used for it.
- A profile only when the templater names one: in the email's subject or text, or in a note on the drawing, as a whole word (bevel, beveled, bullnose, ogee, dupont, cove, chamfer, mitered, and their usual spellings), with its size when given ("3/8 bevel"). It goes where his words say ("green area only"); with no place given, on the hearth's green edges. Every line that shows it quotes him and says where the words are: "bevel 3/8" (the templater's note on the drawing: "bevel 3/8 - green area only")". The email's row is "Edge profile".
- Words that leave it open ("awaiting confirmation", "TBD", a question) make it a CHECK with his words, never a ✓.
- **A later message of his that names the edge settles it** (2026-12-26, checker 0.53): "Just confirmed: they want eased edge", written after "awaiting confirmation on beveled edge profile", leaves nothing open.
- Yellow on a hearth stays the flat edge. Nothing changes on a surround or a mantel.
- The AI never assumes a profile; it never asks whether a plain green hearth edge is beveled (the gate drops such a question when a hearth of the email has no word about its edge); it may ask only when his words leave it open.

**Flat edge and its green, on the hearth.** Yellow is the flat edge; green the eased polish (or the profile he names); R5 labels them so. For the hearth the agent reports (INFO):
  - each flat (yellow) stretch: where it is and how long, to the nearest 1/16", with the decimals
  - along one edge where yellow turns into green: the flat length from the corner, then the green length, and whether a black tick marks the change
  - the green by edge, left to right as seen from the front (the front faces away from the red back)
  - the totals, flat and green
  - in the post, one line per piece, e.g. "Flat edge and polish: Hearth 60": flat 1 1/2" at the back of each end; polish (eased) 84" (left end 12", front 60", right end 12")", or with a named profile "Flat edge and bevel: Hearth 65 7/8": flat 1 1/2" at the back of each end; bevel 3/8" 90 1/16" (...) (the templater's note on the drawing: "bevel 3/8 - green area only")"
  - on the picture, "flat 1 1/2"" on each yellow stretch, and a tick where it turns into green
  - the templater's note on the drawing, word for word as before (on *Job P* "bevel 3/8 - green area only")
- **For the AI review:** if the email names another edge profile than the drawing shows, the review says so. On *Job P* the templater's reply says "they want eased edge" while the drawing has a bevel.

**The templater's notes about cut-outs** (Task 46, 2026-12-15; the shop: "He mentioned that one outlet must be omitted on the far left. So it mean both agents needs to communicate it and when [the CNC programmer] sends file we need to see clearly that outlet is removed in cutting file"). On the splashes of *Job A* (Task 45) the templater wrote "Ignored red outlet in the drawing." and framed a box in red in a photo; the shop settled it: he left that box out of the drawing on purpose, so the CNC programmer had nothing to remove. The job reader lists every such instruction with his exact words; the code keeps a note only with words that are in his email and a cut-out that exists (or none, for a box left out on purpose), asks him which one he means when his words tie to none, and never guesses. Each note is a row of the email ("✓ Outlets: …; outlet 1 is not to be cut (your note: "…")"), a line of the post, a red cross on a drawn cut-out not to cut, and is kept with the template for the CNC check (its A10: every outlet cut as he drew it, nothing added).

**A box left out of the drawing covers the whole email** (Task 50, 2026-12-15; the shop: "yes", to "a box the templater left out of the drawing is not drawn, so the AI should not have to guess which piece it is on; his note covers the whole email"). On *Job A* the job reader put the note on the range splash, but the box is on the sink splash's wall. Such a note is now on no drawing and no piece: one row of the email over the drawings ("✓ Left out on purpose: the box framed red high at the far left next to the corner in photo 2 (your note: "Ignored red outlet in the drawing.")"), never under a drawing's Outlets row and never a red cross (nothing is drawn), one line of the post and of the report, and kept on every template of that email, so that the CNC check judges every piece of them against it.

**Reference cases.**
- ***Job P***, 2026-12-09. The email subject names the fireplace; the text: "awaiting confirmation on beveled edge profile", and a reply 12 minutes later: "Just confirmed: they want eased edge."
  - **Hearth, 65 7/8" × 13 5/8":** the back is red (8 13/16" + 47 15/16" + 9 3/16", with two small steps). Each end is 1 1/2" (1.500) flat at the back, then bevel: 12 1/8" (12.116) on the right, 12 1/16" (12.088) on the left; the templater's ticks mark the two changes. The front is bevel, 65 7/8" (65.864). In all: flat 3", bevel 90 1/16".
  - **Surround, 58" × 42 1/2":** an upside-down U round the firebox opening, all green but the feet of the legs (8" each). No flat edge. Bevel 245 11/16": 142 7/8" outside and 102 7/8" round the opening.
  - Checker 0.16 gave the surround four R6 warnings and an R4 CHECK, the hearth two R6 warnings and an R4 CHECK, and both pictures "no cabinet line" on every green edge. All of it went with R8.
- ***Job G*** (checker 0.17): the hearth has no flat edge, bevel 102 1/2" (left end 23 1/8", front 56 3/8", right end 23"); its two R6 warnings and the R4 gap reading went. The surround (an arched top, the opening drawn inside the piece) has bevel 256 15/16" (127 1/4" outside, 129 5/8" round the opening); its six R6 warnings and the R4 CHECK went.

### R9 — Full-height splashes (2026-12-10)

**The shop, on a templater's email "… full height splash":** "So sometime we install tall splashes instead of tile. And in that case we dont need radiuses as well between green lines."

- **Telling it.** A new job type, splash: the area name is "full height" (or "full-height", "fh", "tall splash", "backsplash", "splash"), or, when the file name gives no known area, the email subject says so, as R8 does for fireplaces. Never when the drawing shows a cabinet.
- **On a splash job** every piece but a plain splash strip is a full-height splash, named in the report by width × height as drawn upright: "34 3/8" × 25 3/8" splash".
  - No corner needs a radius (R6), also where two green edges meet. Radius notes still mark any rounded corner.
  - No cabinet line (R1), no sink (R3), no range opening (R7).
  - The bottom edge as drawn stands on the counter: it is not a wall, so no installation gap (R4) and no wall check (R2) there. The other red edges get both as always; R5 as always. A red edge with no black wall line, or right on its wall line, is a WARNING with the question to the templater (R4).
  - The post: a block "Full-height splash, splash A" with its installation gaps, its polish ("ledges; 2 sides 12 3/16", from where the red ends") and its outlets, instead of "Splashes: none in the drawing". The email: an Installation gap row and a Polish row. No size of it (the shop, 2026-12-23: "If it is taller then omit"); the report has it.
- **Read right (Task 45, 2026-12-15).** The shop, on two full-height splashes of *Job A* (a sink splash and a range splash): "I see black lines in original [the templater's] files but I cant see them in agents pics and we need to see installation gaps between wall and actual cuts", and "a lot of info is missing about polishing".
  - **Telling it:** an outlet is not a cabinet (only a cooktop or a drop-in sink is); an area name with "splash" or the templater's "splsh" anywhere in it ("range splash", "sink splsh", "hood splash") is a splash job, unless the drawing shows a cabinet; and, whatever the name, a piece with outlets and no cabinet line, sink or other cut-out, 8" or more tall as drawn, is a full-height splash. A 4" or 6" splash stays a strip.
  - **A "side splash" with outlets is a splash** (2026-12-24, checker 0.50), though a black line lies in it: outlets are never in a top, and the name says nothing of another room.
  - **Its size:** width × height as it stands, the height the one over most of its length (the taller of its two ends, the templater's own figure), never a notch's depth: a range splash with a 3/4" notch in its top is 17 1/2" tall, not "110 7/16" x 3/4"". A section that rises 1" or more higher adds its tallest point: "110 3/16" × 17 1/2", 40 3/4" at the tallest".
  - **A line drawn past the corner (R0):** the templater draws the bottom line from wall to wall and the side edges 1/16" in from its ends. An outline line's end that lands on another outline line within 1/8" of that line's end splits it there; the bit beyond is left out of the outline, and one NOTE says so: "The bottom edge runs 1/16" past the left and right edges (110 5/16" as drawn): the splash is read between its edges, 110 3/16"." Over 1/8": as before (R0).
  - **An outlet is never a piece:** a closed red loop no bigger than 7" either way is an outlet: inside a piece, that piece's; inside an outline that does not close, listed with it; inside nothing, named in the R0 finding ("an outlet with no piece round it"). It never gets a size row, an R4 or an R5 line of its own.
  - **Every rule it has:** R4 on every red edge but the bottom, a notch's edges too; red steps under 2" (a ledge, a notch's sides) are not judged. R5 and R5a. Each outlet's size and place: its centre from the left end and its bottom above the counter.
  - **The post:** one block per full-height splash: "Installation gap: 1/8" along the top; right end: 3/16" (!)"; "Polish: left end; top edge 1 1/2" at the left end, from where the red ends" (lengths only where the color changes, since checker 0.53: R5); its outlets, their sizes, their height above the counter and their centres from the left end. The email: the same in its Outlets, Installation gap and Polish rows (the last two beside any warning).
- **The outlets of a tall splash stand at one height** (2026-12-26, checker 0.53). The shop: "Whenever there is a tall splash with more than 1 outlet I want agent to make sure that all outlets will be visually at the same height from counter so i need agent draw heights from the below line of cutout of outlet (middle) to the down line of the tall splash. You must realize that we talk about visual same height once it is installed", also where "the bottom of the backspkash line itself is not going at perfect horizontal line"; then: "agent must always input on general pics these heights. Warning must come when the difference between lowest and highest outlet down line is more than 1/16. If it is 1/16 ok but higher must be yellow warning. Neve critical."
  - **Measured** from the middle of the outlet's lower edge straight down to the splash's own bottom line, which need not be level.
  - **Always on the big photo,** for one outlet as well: an arrow under each, all in one row under the counter's line, with the numbers beside them.
  - **More than 1/16" between the lowest and the highest,** as written, is a yellow WARNING and never red: "! Outlets: Not at the same height: **6 1/16"** to **6 3/8"** above the counter. Measured right?" Its pin is at the outlet furthest from the others (of two, at the lower one), the numbers are amber, and it has no zoomed photo. The AI lowers it only when the templater's own note speaks of it.
  - The pieces that seams make of one splash are one splash. Two splashes in one drawing are two.
- **An outlet too near to an end may crack the stone: CRITICAL** (the same day). The shop: "if the edge of the outlet is too close to the end of the backsplash there should a red critical alarm. The limit is 2". [...] The problem is that stone may crack in that area."
  - **From the outlet's edge to the upright edge beside it, whatever its color:** the end of the splash, a side of a window or a step in it, a seam. Less than 2" as written, so 1 15/16" is red and 2" is fine. Every splash with outlets, a low one too; never the top or the bottom edge.
  - The list: "✕ Outlets: One is **1 3/8"** from the right end. It needs 2", or the stone may crack there". **On the big photo** an arrow, `1 3/8" to the end` ("to the edge", "to the seam") and the pin right past that edge. **On its zoomed photo** the outlet, the edge thick, the arrow and the size, and "right end". The AI never lowers it.
  - That the 2" count at a window, a step and a seam too is how the agent reads the rule: the stone is as thin there. On record two outlets stand too near: 1 3/8" from an end, and 1 7/8" from the edge beside a window.
- **Its polish** has a length only where the color changes, and its top edge is polished past the upper cabinet: R5 (2026-12-26).
- **Reference case** (*Job N*, full height): 34 3/8" wide along a 6" band at the bottom, 30 1/4" above it, 25 3/8" tall; red at the bottom, the top and the upper 7" of each side, green for 12 3/16" down each side with a 2" ledge where it narrows. Up to checker 0.20 its type was not known and the piece was read as a top: a CRITICAL "overhang not added" (the ledges), two WARNINGs for the square corners where the ledges meet the green sides, a CHECK for no wall line on the bottom and the 6" sides, and an uneven-wall note on the bottom. Since then: only the two 6" sides with no wall line are asked about (one CHECK then, a WARNING for each since 2026-12-23); the note on the left edge and the polish stay.

### R10 — Mitered edges: always two sides (2026-12-24, checker 0.46)

**The shop:** "I have already told you before - purple line is mitered edge. So it is always 2 sides and they connect to each other during the install - cut under 45 degree."

Until then the agent only listed the purple edges, and to every other rule a piece that goes down from one was a splash or a top: an island's two waterfalls had "overhang not added" at the CRITICAL level, its miters a row under Splashes.

**Every purple edge is matched with the one it is joined to,** in this order:

1. The edge drawn facing it. An exploded view draws a mitered piece beside its edge, 7 7/8" to 8" away; the agent looks up to 15". One long edge can have two pieces along it.
2. The ends of two miters that meet at one corner of their top.
3. A purple edge as long as it (to 1/4") elsewhere in the drawing. Never two legs or two miters with each other: both are joined to the top.
4. The same in the other drawings of the email: a waterfall is often a drawing of its own ("wf left").

**What hangs from a top at a purple edge** is a **miter**, when it goes down 10" or less at its ends (a deeper part in its middle, in front of a sink, changes nothing), or a **waterfall**, when it goes further. Checker 0.46 called the first an apron; the shop, the same day: "dont call it apron. Just Miter". So nothing that people read says "apron", nor does the AI (what still comes in its texts is put right); the names in the code and in the stored facts are the old ones. An apron-front sink is a kind of sink and keeps its name.

- It is no splash and no top: no overhang, no cabinet line, no row under Splashes, no stone splash behind a sink (R3w).
- It is called what it is, on the photo and in every list: `2 15/16" miter`, `waterfall`. A miter 2" to 6" tall has its height, as a splash has.
- Its edges are named as it hangs. The mitered one is its upper edge. A waterfall's red edge stands on the floor (below).
- The corners stay as they were (R6): two green edges that meet need a radius, on a waterfall and on a miter with a deeper part; a corner at a purple edge needs none. A miter drawn as a plain strip is not looked at, as a splash is not.
- Alone in its drawing, a piece is a waterfall when the drawing's name says it ("waterfall", "wf", "leg"), when two of them are alike, or when it is 28" to 44" tall, at least 8" wide, red where it stands on the floor, with nothing of a top's drawn in it.
- A splash mitered to the next one round a corner stays a splash: the purple edge is its short end. The pieces of a fireplace (R8) and of a full-height splash (R9) keep their names.

**The floor under a waterfall** (2026-12-24, checker 0.49). The shop, to the installation gap that was asked for there: "irrelevant as this side of waterfall goes all the way to the floor. THe only thing agent needs to check here is this red line is perfectly straight - in that case I would raise a regular alarm that line is too straight - [the templater] did you template the floor or is that perfectly even? Rarely floors are perfectly even."

- No installation gap is asked for or drawn there, and an uneven line is no warning: that is how a floor is.
- **Nothing is asked about that line any more** (2026-12-26, checker 0.53). The shop: "waterfall too straight - phrase. Let`s remove it and dont question it". It is in no list, on no photo and in no report, and the AI does not ask about it either.
- As it was from checker 0.49 to 0.52: a line perfectly straight from corner to corner, less than 1/64" off, was a WARNING: "Floor: the line is **too straight**. Did you template the floor, or is it perfectly even?" One island's two waterfalls had come first with floor lines that were dead straight, and again 24 days later, about 1/16" off straight.

**A waterfall has three heights** (2026-12-26, checker 0.53). The shop: "i would like agent to reflect left and right side of the waterfall in inches as well as middle height. So 3 heighs (2 from corners and one from the middle)", and to the first picture: "heights must very left and very right side".

- **Measured** at its very left side, in its middle and at its very right side, from the mitered edge straight down to the line on the floor. A waterfall that hangs at a side of the drawing reads top, middle, bottom.
- **The list,** row Waterfall: "✓ Waterfall: left 36 5/8", middle 36 9/16", right 36 1/2""; with two of them "top: left …; bottom: left …", or "left one" and "right one". It is information (INFO), never a question.
- **On the big photo** the two outer arrows stand right outside the waterfall's sides with their numbers beside them, the middle one inside, on its number.

**The cabinet leaves room for the miter** (2026-12-26, checker 0.53). What is mitered to a top's edge goes down in front of the cabinet. The shop, asked whether less than 1 1/4" should be a warning: "Yes because it would mean that miter wont be able to be attached because cabinet will be impeding and it is important as it has to be not less than 1 1/4" along the whole miter edge."

- **At every mitered edge of a top** the nearest cabinet line counts that runs beside it (up to 10° off it, up to 6" behind it), at its nearest place. The number as it is written, to 1/16", decides: 1 3/16" is too little, 1 1/4" is right. No cabinet line behind the edge: nothing new is said.
- **Less is a yellow WARNING,** with no zoomed photo: "! Mitered edges: Front edge: the cabinet is **1"** behind it, at least 1 1/4" needed for the miter". On the photo an arrow at the nearest place, the number amber, and "cabinet too close for the miter". The AI lowers it only when the templater's own note speaks of it.
- **On record** no mitered edge has less: 1 1/4", 1 5/16" and 1 3/8".

**What the agent says:**

- **Both sides are there:** one row in the checklist, "✓ Mitered edges: island and 4 miters 2 15/16": both sides of all 8 joints match, 45°". The report lists every joint.
- **One side is missing:** a WARNING with its pin on the edge: "53 1/8" · its other side is not in this drawing: where is it?" A miter that is missing is asked for once, not at the ends of its neighbors too.
- **Two sides more than 1/16" apart in length:** a WARNING: "53 1/8" and 53 11/16": the two sides must be the same".

**On the stored drawings:** six have purple edges. Two islands with four miters each (8 joints each), an island with two waterfalls (2 joints) and a bench with two miters (3 joints): every one of the 21 has its two sides, as long as each other. Two drawings of one waterfall each: the other side is in no drawing of their email, and the agent asks.

## What the agent posts

**One look for every picture (2026-12-23, checker 0.44).** The shop, to a picture with the old arrows: "I see 2 lines are intersecting - I dont like it. Also A2 arrows only to back wall but also should be a separate note about installation gap for right wall. I need modern visually comfortable vision"; and to the first pictures of the new look: "we dont need to write all dimensions like length and width of each piece. I only need to see how tall are splashes ( incase it is betwee 2-6 inches). If it is taller then omit. And for the exposed end on the side overhang can be 1 but also 1 1/8 is fine - I would outline it." So, on every picture:

- **A finding's number is a round pin on the very line it is about,** in the colour of its level: in the middle of its edge or further along it, on the dashes of a missing black line, on a corner's ring, in the middle of a cut-out; at a short edge just outside it. No arrow goes from a number to its place.
- **No two lines cross.** A text stands right at what it labels. A thin line to it is the last resort: short, and never across another line of the check's, a pin, an arrow or a cut-out. No text lies on a line, on another text or off the picture. What has no room is left out when it only helps ("on the counter", "seam", "no cabinet line"); a number of the check always finds a place, if need be on a drawing drawn a little smaller. A test measures all of this on every stored template.
- **The drawing is calm:** the stone light grey, the cut-outs white with no lines in them, cabinet and centre lines thin grey, wall lines black, the finish in the shop's colours; one typeface (Inter).
- **Words beside the marks** (2026-12-24, checker 0.49; the shop, to a corner: "it should laso mention that there is no radius if there is no radius"). Every ring at a corner without a radius says "no radius", in the color of its finding. At a wall that is a warning: "wall not straight 7/16"", "wall out of square 1/2"", "wall not parallel 1/2"", "wall bump 1/4"", where there is room. A pin or a number is never left out for them.
- **Wherever there is any room for a mark's words, they are there** (2026-12-26, checker 0.52; the shop: "Just make it visible so we understand what these alarms are about without zooming in and reading below the description"). A wall's pin moves along its own wall to where "installation gap ?" or "wall bump 3/16"" has room, and the photo tries its other sizes before it leaves them out. A pin's words never stand right beside another finding's pin.
- **A cut-out's radius stands inside the cut-out** (2026-12-26, checker 0.53). The shop, to a "R 1 3/4"" that stood between a sink and the distance to its panel: "R 1 3/4" must be inside the sink cut out so 1 5/8" must be close to cabinet panel." It stands at one of the cut-out's corners, else anywhere in it, up to 3 pt smaller for that; on the stone only when it does not fit inside at all.
- **Numbers in soft pills, no frames.** The overhang green, amber when it is off its standard, outlined from 1 1/16" to 1 1/8" on an exposed side; a large one on its own arrow (`12" seating`); an opening for a range on three arrows, front, middle and rear, each with its size.
- **No size of a piece,** no length and no width, on no piece. Only a splash 2" to 6" tall (1/8" either way) has its height, inside it: `4" splash`. "island", "raised bar" and the names of a splash's parts ("left side") stay, without a size. The templater's own size labels are not drawn.
- **The same in the words:** the notes, the captions, the email's list and the post call a piece by its letter and place ("left top A") or by the edge alone ("Top edge: a straight cut leaves …"), never by its size; so does the AI. Kept: a splash that must get longer ("Length 22 1/4" → 23 3/4""), and every size in the full report and the JSON. The report lists which name is which piece.
- **The notes stand on a card** on the right of the full-size sheet: the letter and the area on top ("A · Master"), then each note with its pin, a bold name and grey words (a size never breaks over two lines), then a short key in two columns, only of what is drawn.

**First each area in one big photo (2026-12-24, checker 0.45).** The shop, 2026-12-23: "The only one thing I hate that both telegrams and test emails dont provide in the very beginning the general big photo with all the areas. I mean I dont need to combine various dxf files into one but first I want to see general pics of the whole area (kitchen, etc) and then zoomed in if it is necessary"; "ALso for warnings ( orange) i dont need zoomed in photos below. We need only zoomed in for critical warnings from template checker"; "but general photo must be big enough to see evrything in the email"; and "under each general photo there should be a checkkist with qeustuons if any. So general photo, zoomed in photos if any and then checklists with questions if any in email".

- **The big photo of an area,** one per drawing: everything the templater drew of it, where he drew it, in one picture. Never split, never turned, never cropped, nothing beside it. Its letter and name are on it: "B · Kitchen". The same photo in the email and in the chat.
- **Big enough:** where a computer shows it 1,000 px wide, its numbers are 30 px and its small texts 24 px; in a full kitchen 27 and 21, then 23 and 18, and never less. It is as tall as it needs to be. The file has almost twice the pixels, so it stays sharp when he zooms in on a phone. A small piece is not blown up.
- **An area too full for its texts,** one step after the other and only as far as needed: the smaller texts; a taller photo; the empty bands between the pieces shorter (never a measured opening); and only then the usual radii (1/4" and 1/2") where there is no room for them.
- **A zoomed photo only for a CRITICAL,** one each, after the big photo of its area, ten at most in one email. None for a WARNING, a CHECK or a NOTE, none for a finding the AI review lowered, none of a sink that is fine.
  - **One number at several edges is one zoomed photo** (2026-12-26, checker 0.53; the shop, to four alike photos of one kitchen's fronts beside the one that would do: "Agree, that makes a lot of sense"). What the list writes as one row gets the photo of the first of its edges, and all its pins are named on it, "B1–B4", as in the caption in the chat and in the picture's text in the email. It counts once in the ten. The big photo keeps every pin.
  - On top its pin, the row's name and the checklist's words: "A1 · Front overhang: No overhang added at the front".
  - What is wrong is on it with its size: the overhang that is there and the one that is needed, on arrows; "no cabinet line" along each edge that has none; how much longer a splash must be, and where it must end; the whole cabinet of a sink that does not fit; the free ends of an outline that does not close.
  - The finding's own lines are thick and bright, the rest is faded.
- **In the chat,** area by area: the big photo as a photo, with the area as its caption (the first one also says the job), then the zoomed photos of its CRITICALs. After them the text, then the full-size sheets and the full report as files. The sheet with close-ups that followed the markups is gone.


- **One full-size sheet per drawing** (3900 × 2250), sent as a file so the chat does not shrink it: the whole drawing with every mark, and the card with the notes. Every critical, warning and check has its label A1, B2 … as in the post and the email (see Labels below). Its texts are as large as the drawing leaves room for (three sizes).
- **The email to the templater:** area by area its big photo and its short checklist; see [The email to the templater](#the-email-to-the-templater-2026-12-10).
- **No text on a line** (the shop, 2026-12-10): "figures and text should never overlay with any lines". On every picture, every number, label, note, pin and radius note covers no line (edges, cabinet and wall lines, sink boxes, cut-outs, arrows, rings) and no other text, with a small margin round it, and never stands inside a piece or outline that is not its own. A white box over a line does not count.
- **What the shop said of the email's pictures before, and still holds:** "pics needs to be bigger sizes with higher quality in the email so i dont need to zoom in" (2026-12-10); "in email what i get some info is missing and in telegram it was more info" (2026-12-11: what the check says inside the sinks and the cut-outs is on the big photo too, as far as there is room); "all info is too close to each other, it is all unreadable" (2026-12-11: every text keeps a clear space of a third of its size from every line and every other text). From 2026-12-10 to 2026-12-23 the email had one picture per group of tops, landscape, with its notes on a card on the right, a close-up of a crowded sink, and since 2026-12-16 one of every CRITICAL and WARNING.
- **Sink fit (R3f):** at the sink, the free space to each panel as a number over its arrow, the cabinet's size in one blue line under the top ("sink cabinet 35 3/8" × 22 1/4"", no arrows for it), and in red any part of the sink past a panel line. The zoomed photo of a sink that does not fit shows the whole cabinet, with the space between its panels on an arrow of its own. On the big photo the setback to the front and the one to the wall each stand on their own where there is room; the cabinet's size, the free space, the reveal and the lip only where they have room. A sink too close to a panel shows both distances to the panels, one too close to the wall `5 1/4" to the wall`.
- **Setbacks (R3s):** two thin arrows at each cut-out, to the front edge and to the wall, with the distance beside them. A red cut-out is labelled "cooktop", "drop-in sink cut-out" or, small, "outlet", and a seam "seam".
- **The center of a sink (R3c)** more than 1/4" from the middle of its cabinet: the sink's center thin and orange with the pin on it, the cabinet's middle thin, gray and dashed beside it, and "1 3/8" off center".
- **Mitered edges (R10):** purple, with a small "45°" at the edge where there is room, and what hangs there by its name: `2 15/16" miter`, `waterfall`. A waterfall has its three heights on arrows, left, middle and right (2026-12-26).
- **Never cropped** (the shop, 2026-12-11: "Photo is cropped and unreadable. It should never be cropped"). The sheet and the big photo always show the whole drawing: every outline, closed or not, every outline that is not a piece, and every line. (A zoomed photo shows part of it on purpose.) On the stored templates 111 lines were cut on the markups and 122 on the email pictures with checker 0.25, on four drawings (*Job F*'s main file, *Job J*'s kitchen, *Job E*'s mil suite and *Job R*): none now.
- **A gap in an outline** (R0): the straight line that closes it for the check, dashed, with its size ("open 1 1/2"", as the list says it: also at a small opening of 3/16"; or "not drawn 1 1/2"" where an edge stops at the cabinet line); a wider gap gets its size only, and its top says "not checked".
- **A value by its arrow** (Task 22): a setback or a free space stands beside its arrow, never far off; when there is no room for it on a photo, the post and the report have it. Ranges read low to high ("32 1/16"–32 3/16"").
- **Range opening (R7):** on the picture, three arrows across the opening, front, middle and rear, each with its size. In the post, one line, e.g. "Range opening: 30" at the back, 30" in the middle, 30" at the front (a 30" range)".
- **Installation gap (R4):** on the picture, every wall has it: the number in grey right at its wall; another size than 1/16" to 1/8" in orange with "!" (`3/16" !`, or `none !` for a red line on the black one); with no black line, orange dashes where that line would be, with the pin on them. In the post, one line, from small to large, each place once, e.g. "Installation gap: 1/16" and 1/8"", and the walls that need an answer in one finding: "No black line on 3 walls of 2 tops. Installation gap added: 1/16", 1/8" or none?".
- **The templater's black lines (Task 45):** every black line of the drawing is drawn, thinner than the outline: wall lines, cabinet lines, ticks. One within 1/2" of a coloured edge (a wall line outside a red edge) is drawn just off that edge, on its own side, not to scale, so the thick coloured line never covers it; the number at the edge is the real installation gap. On a full-height splash also: "on the counter" under its bottom, "polish 1 1/2"" with its ring where the color changes along an edge (until checker 0.52 along every polished stretch), the height of every outlet above the counter on its arrow (R9, since 0.53), its outlets' sizes once ("3 outlets 2 1/2" × 4"") and each one's centre from the left end where it fits.
- **Splash heights (the shop, 2026-12-07 and 2026-12-23):** "I want agent to reflect splash heigh always in the drawings he sends", then "I only need to see how tall are splashes ( incase it is betwee 2-6 inches). If it is taller then omit." So a splash 2" to 6" tall has its height written in it; a taller one has nothing. The post has one line, e.g. "Splashes: 2 × 4"", or "Splashes: none in the drawing".
- **Overhang over 8" (R1b):** its own arrow on the picture, from the edge to the cabinet line, and one line in the post.
- **Raised bars (R1r):** one line per raised bar, e.g. "Raised bar: top A, on a 6" knee wall drawn beside it; no cabinet line needed" or "Raised bar: top A, 3" and 1" past the knee wall". A bar the agent only suspects is a CHECK in the findings instead. On the picture: "raised bar" beside it, "knee wall" in the wall's outline, and every black outline that is not a piece in light grey, without its size.
- **The AI's reading of the job** (2026-12-10) comes first: "AI read the job:" with the layout, then one line per top, e.g. "• top A: raised bar on the half wall between the kitchen and the living room (P2)". When the post is too long, the top lines go first (with the photo notes), the layout one step later (with the points from the note). Everything is in the full report.
- **Fireplace jobs (R8):** on the picture of the hearth, "flat 1 1/2"" on each flat (yellow) stretch and a tick where it turns into green, with nothing about cabinet lines and no corner rings. In the post, one line per piece, e.g. "Flat edge and bevel: hearth A: flat 1 1/2" at the back of each end; bevel 90 1/16" (left end, front and right end)", or for a surround "Polish: surround A: polish 245 11/16" (142 7/8" outside, 102 7/8" round the opening)", and no splash line.
- **No pictures of corners that are fine**: with a radius, between walls, or at an appliance edge.
- **Labels, one letter per area** (the shop, 2026-12-12: "F1 can be used multiple times in different drawings so it is quite confusing. On every picture AI makes we have to use different letters so from check list it will be very easy to pick up and scroll down to find the correct picture of warning"; per area, so per drawing, since 2026-12-24: until then one per picture). The drawings of an email have the letters A, B, C … in their order; a zoomed photo has its area's. Every finding with a mark (or a checklist row) gets a label: its area's letter and a number, counted in the order the checklist lists the findings, those with a pin first, so that a photo's numbers have no hole (2026-12-23). The label replaces the F number wherever a person or the AI reads it: the checklist rows ("! Exposed end (C1)", "! Installation gap (A2, A3)", a run "C1–C3"), the pins on every picture, the captions, the chat's post and its sheets, and the AI's input. The report keeps its F numbers; the JSON keeps `id` (F1 …) and adds `label`. *Job Q* (three drawings): its kitchen is A, the master B, the jack and jill C.
- The text post carries the same labels, the notes written on the drawing (word for word), the island overhang, the sink cabinet size with the sink's outer size and the spare (e.g. "sink 29 7/8" (1/8" spare)", or "sink 30" (cut-out + 1/8" reveal + 3/4" lip each side; 1 17/32" spare)"; a drop-in sink as "drop-in sink, cut-out 19 3/4" × 18 1/2""), the line for the installers when the sink barely fits, each seam, the setbacks (one line per cut-out), the polish where the wall ends, any overhang over 8", the range opening, the installation gap and the splashes. Those lines stay when the post is cut to length.

## The email to the templater (2026-12-10)

**The shop:** "We need very short beatiful note that will look like table maybe with minimalistic format and like checklitsts. If need some remark then a note next to to it. It is too much text." Then: "I want agent to send email not at attachment picture but full size picture in the email so it is visible without clicking for attached pic", and "we also need agent to mention from very beginning that it is analysys by AI".

The service builds the whole email after the AI review, and n8n hands it to Gmail as the shop's reply to the templater's email. **At first it was a test:** it went only to the shop's other address, from the shop's address, with "[TEST]" in the subject and nobody in copy (the shop: "As test we can send from actual [the shop's] email without anyone in copy to my other email"). A run by hand still does.

**It answers the templater (2026-12-23).** The shop: "Now I want template checker to actually reply to [the templater's] messages via email with all people in copy."

- **To** the templater, in his own thread, from the shop's address and in the shop's name. **In copy:** everybody he wrote to, and always the people on the shop's list, also when he forgot one. An address outside the company gets no copy.
- **It waits a minute and reads the whole thread first,** so a line he adds right after his email counts (the sink's lip, half a minute later). A bare size that answers a question on the lip is read as the lip.
- **What he writes later without a drawing gets no answer, but it is read** (2026-12-26, checker 0.53; not switched on yet). The shop: "agent does not need to reply in case [he] replies with sink lip or base existence. Agent can still scan for future messages from [the templater] for better picture and yes agent must pass this info along to next [agent, the CNC check]." So nobody gets one more email. His own words, without his signature and what he quotes, are kept with every template of the thread, those of his first email too. When they give a sink's lip, say how it is held or what goes on the wall, the stored template has it from then on, his answer closes the open question, and the CNC check counts with it when the program comes. One line in the template check's own chat says what he wrote and what was read of it. Nothing that was posted before is posted again.
- **One answer per email, never two.** A later email of his with a new DXF, in a thread the check has answered, is checked and answered too. **Older emails are never touched** (the shop: "dont touch older emails"): no answer to an email more than a day old, and none in a thread the check never answered.
- **When no answer went out, the chat says so,** with the reason. A fault of the chat never holds the answer back.
- **The sink lip** (R3) is asked in the checklist of its area: "Sink: [name], please advise the sink lip: customer's sink". From 2026-12-23 to 2026-12-24 it also stood in a blue row on top.
- **The Moraware line** only for a sure match, and short: "Moraware: Jane Doe, backsplash Tile, sink Customer's Sink (Jobsite)", with its link; nothing that is not given. The test emails, the chat and the report keep the long one; when a job has a form for each room, that one names each value's room: `backsplash Tall (Kitchen), 4" (Bath)` (2026-12-24, checker 0.51).
- **The list and the photos say the same.** Every label in the list is a mark on its area's photo, for the same finding, and no photo has a mark that is not in the list. So the photos are drawn with Moraware's answer, as the check is; those of a drawing with a finding the AI review lowered are drawn again after it (a note: no pin, no ring, no dashes, no "!", no amber number, no zoomed photo; a CHECK: a CHECK's color); the other pins keep their numbers, so a hole in them is fine. A finding with no place on the drawing names no label. An overhang row from a note, whose amber number on the edge has no pin, names the letter of its area ("Front overhang B"). The chat gets the same photos.

- **The top:** "AI template check" (small, grey: the first text, so the inbox preview starts with it), the subject (large, bold), "This is an analysis by AI, not by a person. Reply if something looks off.", and one line: "3 drawings · 3 to look at · 1 question for [name]", or "All good". To look at: the CRITICAL and WARNING rows and the yellow overhang rows. Questions: the CHECK rows and the AI's questions. Below it only what is about the whole email: the Moraware line, a box left out of the drawing, and a question of the AI that names no area.
- **Then area by area** (2026-12-24), one per drawing: its big photo, a zoomed photo of each of its CRITICALs, then its checklist with its questions, as wide as the photo. The photo has the area's letter and name ("B · Kitchen"), from the file name, or the file name when it has no area in it. In the checklist the rows that apply, in this order:

| Row | From | ✓ value (one line) | Problem rows (a short note under the item) |
|---|---|---|---|
| Front overhang, Exposed end, Island overhang | R1, R1b, R1i | `1 1/2"`, each value once | ✕ `No overhang added at the front and right end`; ! `No cabinet line on the front. Overhang added?` (2026-12-24); ! off the standard, yellow, also for the notes: `Right end: 2" · max 1 1/8"` |
| Raised bar | R1r | `6" knee wall`, `3" and 1" past the knee wall` | ? looks like a raised bar |
| Corners | R6 | `radius where needed` | ! a square corner, where; ? a radius where none belongs |
| Wall | R2 | no ✓ row | ! out of square or a bump: where, how much |
| Waterfall | R10 | `left 36 5/8", middle 36 9/16", right 36 1/2"` (2026-12-26) | none |
| Sink, Sinks, Cooktop | R3, R3f | `EMG sink · box 35 3/8"`, `EMG sink (large rect)`, `2 · 1" lip (from your email) · both fit`, `drop-in · 3 1/16" to the front · 2" to the wall` | ✕ `Cut-out 7/8" from the right panel, 1 9/16" from the left. Needs 2 1/8": 1/8" reveal + 1" lip (both assumed) + 1" for the anchors; on its base 1 1/8"` (2026-12-26); ! under 3/4" for the anchors (a vanity, the shop's own sinks); ? `[name], please advise the sink lip: customer's sink. Will it sit on its base?`; ? a green box at the wall: is it the sink cabinet?; ! `center 1 3/8" left of the middle of the sink cabinet: is that right?` (R3c) |
| Outlets | R3, R9 | `3 × 2 1/2" × 4"`; on a full-height splash with their heights above the counter | ✕ `One is 1 3/8" from the right end. It needs 2", or the stone may crack there`; ! `Not at the same height: 6 1/16" to 6 3/8" above the counter. Measured right?` (2026-12-26) |
| Range opening | R7 | `30" front, middle and rear` | ! narrower than the range |
| Installation gap | R4 | `1/16"`, `1/16" and 3/32" at the sides`: stays beside a problem row | ! `Top edge: 3/16" · should be 1/16" to 1/8"`; ! `No black line on the back and right end. Installation gap added: 1/16", 1/8" or none?` |
| Polish | R5, R9 | `right end, top; top edge 17", from where the red ends` (a full-height splash) | ✕ `Top edge, right end: the last 1 3/8" past the upper cabinet is red. Nothing covers it: polish it too?` (2026-12-26); ! `1/2" of the outline is drawn black: polished?` (a WARNING since 2026-12-16) |
| Splashes | splashes | `3 × 4"`, only those 2" to 6" tall | ✕ `Length 22 1/4" → 23 3/4"` |
| Flat edge, Edge profile | R8 | `1 1/2" each end`; a profile only as the templater names it, with his words (Task 47) | none |
| Mitered edges | R10 | `island and 4 miters 2 15/16": both sides of all 8 joints match, 45°` | ! `53 1/8" · its other side is not in this drawing: where is it?`; ! `53 1/8" and 53 11/16": the two sides must be the same`; ! `Front edge: the cabinet is 1" behind it, at least 1 1/4" needed for the miter` (2026-12-26) |
| Drawing | R0 and the rest | no ✓ row | by level |

- **Marks:** ✓ green; ! amber; ✕ red; ? blue. A problem row has a light background in its colour and its labels after the item, in grey (the letter of the area, the number of the mark on its photo). The same finding on several tops is one row with all its labels ("A2, B1, C2, C3"; a run within one letter "C1–C3"). The same number at several edges is one row too (2026-12-24, checker 0.50): "✕ Front overhang (B1–B4): 3/4" at 4 edges · standard 1 1/2""; every pin stays on the photo, and one zoomed photo stands for them all (2026-12-26). Notes and information get no row: they only give the ✓ values. The two overhang rows show the good values beside a problem; any other item has either its ✓ row or its problem rows.
- **The levels are the final ones,** after the AI review: it may lower a finding (lowered to a note, it leaves the email) but never raise one.
- **Each note is short,** about 70 characters (the row that asks for the installation gap of several walls: 90 at most), written for the email where the finding is made, not cut from the report's title. It names an edge, never a piece's size.
- **The photos are in the email, not attached,** each at the full width of the message, up to 1,000 px. (From 2026-12-10 to 2026-12-23 the whole checklist came first and the drawings after it.)
- **Questions:** up to three of the AI review's questions for the templater, each in the checklist of the area it is about (the review begins it with the area's name), and only from a review that passed the code's checks. None when the review is off or failed.
  - **Never a repeat of the checklist** (2026-12-11): in the five test emails most questions asked again what a checklist row already asks, with its F number. A question asks only about what no finding covers, and when nothing is left it asks nothing; a question that names a finding is dropped by the code. A good one: which stone thickness was deducted where a splash meets a raised bar (*Job S*).
  - **Never about a door casing** (the shop, 2026-12-11, on *Job Q*: "It always clear the door casing so such kind of question should not be asked"): never ask whether a top, an overhang or a cut-out clears a door or window casing or trim. Dropped by the code too.
  - **Never about a seating overhang** (over 7"; from 6" on a peninsula or an island), nor its shape. Dropped by the code when the email has one.
  - **Never a label, never which of our sinks** (2026-12-12): a question that names a label ("A1", "Kitchen A1") is dropped as one that names an F number; so is one that asks which of the shop's sinks goes in a box (*Job Q*: "which of our sinks goes there (large rect, small rect or other)?").
  - **Never whose a sink is, nor how it is held** (2026-12-26, checker 0.52). In a test email the review asked whether the large sink was the customer's too, "or is it one of ours?", under a list that said "2 customer's sinks": the drawing says whose it is (R3). Whether a sink sits on its base the Sink row asks itself, where it counts (R3f). Dropped by the code; the faucet's holes, a window sill, a drain board and what else is new about a sink may still be asked.
  - **The footer:** "A1, B2…: the letter is the area, the number the mark on its photo."
  - **Never asked either** (the shop, 2026-12-12, on the questions of the test emails): whether a wall or panel runs the full depth of an end (*Job Q*, *Job S*); whether levelling the cabinets after the template calls for a new check (*Job O*: "No, omit this one."); anything about a yellow edge, which has an appliance against it and gets a flat polish (*Job S*); black lines the templater left open, which are never a question or a warning except where the outline itself is open at an overhang (R0). The shop kept the others: what stands beside the end of a run, whether a bevel and a stone thickness are confirmed, which thickness was deducted from a splash, and whether the back edges were templated to the bare studs or the finished wall.
  - A finding is named as the email names it: "Kitchen F2", not "D1-F2".
- **Footer:** "F1, F2… are the labels on each drawing."
- **The plain-text version** has the same lines, one row per line, then "DRAWINGS" and each picture's caption in brackets: "[A · Kitchen 1/3 · A1, A2]".
- **Reference case** (*Job Q*, three drawings), as the shop was shown it by hand first (its words then; the Wall gap row is the Installation gap row now): "3 drawings · 3 to look at · 1 question for [name]". Kitchen: ✓ front overhang 1 1/2"; two yellow exposed ends (2" and 1 1/2", max 1"); ✓ raised bar, 6" knee wall; ✓ corners; ✓ sink, EMG sink · box 35 3/8"; ✓ range opening, 30" at 3 points; ? wall gap, no wall line on 4 tops (F3–F6); three pictures. Master: ✓ sinks, 2 · 1" lip (from your email) · both fit; ! wall gap, a wall line on 43% of the right end. Jack and Jill: all ✓.

## Replay of the 10 newest templates (2026-11-29)

18 DXF files and 6 photos from the templater's 10 newest emails with a DXF (4–25 Nov), excluding the 3 reference jobs. First pass: the agent's findings, with the ones checked by hand marked. Nothing was sent to anyone.

**What the replay fixed in the agent:**
- 3 files crashed it (no closed outline). It now reports them instead.
- A cabinet line drawn from edge to edge was taken for a mark, which gave 3 false "overhang not added" criticals.
- The installation gap was judged on its average, which corners pull up. Now the middle value.
- Fireplace jobs no longer get cabinet and sink checks.

**Possible real catches (to confirm):**

| Job | What the agent found | Checked by hand |
|---|---|---|
| Job D – master and guest, 38" vanity | Green front with no cabinet line: the same mistake as Job A | Picture |
| Job E – mil suite | Both front corners square, between polished edges | Raw coordinates |
| Job F (main file) | Outline of the largest top has a 1.1" gap; that top was not checked | Raw coordinates |
| Job D – kitchen and bar top; Job G – hearth | Installation gap 1/8" instead of 1/16" (fine: the shop, 2026-12-07, R4) | Checker only |
| Job H – master; Job D – 71 3/4" vanity | Vanity front overhang 1 1/2" instead of 3/4" | Checker only |
| Job F – drybar; Job G – bar | Bar front overhang 1 1/2" instead of 3/4" | Checker only |
| Job I – kitchen; Job J – kitchen | Kitchen exposed end 1 1/16" and 1 1/8" (limit 1") | Checker only |
| Job J – kitchen | Island drawn partly in magenta, a colour not in the legend | Raw coordinates |

**Where the agent is wrong or does not know yet:**
- **Square corner where a polished front meets a yellow end** (beside a range): 9 such corners in 4 jobs. Probably normal.
- **Square corners on cut-outs:** cooktop cut-outs, red cut-outs inside a sink box (drop-in sinks?), and one 30" × 17" undermount sink. 6 cut-outs in 5 jobs. (2026-12-04, the shop: a red cut-out is a cooktop "always most of the time".) Answered 2026-12-09: a red cut-out needs no radius (R6).
- **Raised bar tops** (Job F, Job D): a ledge with seating overhang on one side. The bar standard of 3/4" does not fit. Answered 2026-12-10 (R1r): the overhang past the knee wall is reported, not judged.
- **Curved bar ends** (Job G bar): the photo shows round end shelves, so no cabinet line at the ends is probably right.
- **Wall limits:** at the draft limits more than half the tops get a wall warning. Too noisy until the shop sets the limits. Set 2026-12-04 (R2): 6 of 31 tops.
- **Area names it does not know:** mud room, mil suite. Answered 2026-12-24 for the mud room: the kitchen's overhang (R1).
- **The templater's email text** is not used by the code yet. Examples the Claude step must read: "add a 4 in backsplash all around", "our single bowl r1", "3/8 in bevel on hearth. No need to stop polish", and on Job E that the customer decided not to do the fireplace surround.

## Open questions

1. **Yellow next to green.** Answered 2026-11-30: no radius where green meets yellow; yellow is an appliance edge (R6).
2. **Cut-out corners.** Answered 2026-12-09: "cook top cut out is always red lines (unpolished) so there should be never any radiuses" (R6).
3. **Black pieces in the outline.** What does a black corner or stub on the outline mean: polished or not? Answered 2026-12-07 for black between two green edges: read as green, no question; "We adjust it manually later" (R0).
4. **Magenta.** What does a magenta edge mean (Job J island)? Answered 2026-12-16 and 2026-12-24: "purple line is mitered edge. So it is always 2 sides" (R10).
5. **Vanity and bar fronts at 1 1/2".** Answered 2026-12-10: "lets keep 1.5" as a standard ovehang for both kitchen and vanities (for front). For sides standard is 3/4 to 1""; a bar has no set rule (R1).
6. **1/8" installation gap.** Answered 2026-12-07: "Installation gap can be 1/8 or 1/16 - it is not a warning but agent must just mention it and reflect on the drawing." Answered again 2026-12-23: anything from 1/16" to 1/8" is fine, and a wall with only a red line is a warning that asks (R4).
7. **Raised bar tops and fireplace pieces.** What should the agent check on them? Answered for fireplace pieces 2026-12-09: no radius, no cabinet lines, no installation gap; flat edge and bevel are measured (R8). Answered for raised bars 2026-12-10: a raised bar has no cabinet line ("of course there should not be a cabinet line"); the agent tells it from the drawing and the photos, and reports the overhang past the knee wall without judging it (R1r).
8. **Area names.** What job type are a mud room and a mil suite? Answered 2026-12-24 for the mud room, the laundry and the pieces beside a range: the kitchen's overhang; and a bench has none (R1). Open: a mil suite.
9. **Polished edge running into a wall with no radius.** The agent does not flag it. Is that right?
10. **Notch round a wall jog or column.** Answered 2026-12-07: "there should be never a radius when 2 red lines meet." No warning where two red edges meet (R6). *Job N* has such a step.
11. **Islands.** Answered in part (2026-11-30): the agent reports each island side and does not judge it. Correction: the island once listed here as 1 1/2" all round has 1 1/2" on two sides and 12" seating overhangs on the other two. Open: is there an island standard (non-seating sides 1 1/2"? 1"?) and a support limit?
12. **Wall limits.** Answered 2026-12-04: the shop asked for the limits to be set so there are fewer warnings; see R2.
13. **Sink setback.** Is 3 1/2" from the finished front edge the standard, and should the agent say the sink must move when the front edge is corrected? Partly answered 2026-12-04: the agent reports the front and back setback of every cut-out (R3s). There is no standard to check yet.
14. **Green edges with no cabinet behind them** (knee space, like the Job H vanity): how should the agent recognise them? Partly answered 2026-12-09: the end of an overhang, like the *Job M* kitchen bar's, is fine, and overhangs up to 8" are fine (R1).
15. **Island support.** Answered 2026-11-30: no reminder. Brackets or steel are decided on every job, from the stone and the overhang length.
16. **"Barely fits" (R3f).** Partly answered 2026-12-07: less than 3/4" between the sink's outer edge and a side panel is a warning, so the installers know the room for the anchors; and 2026-12-26 for a customer's sink in a kitchen: 1" for the anchors, less is an alarm. Open: is less than 1/2" the right point to tell them to put the sink in the cabinet first?
17. **A red cut-out inside a box** (*Job M* kitchen). Answered 2026-12-04: a red cut-out is a cooktop, "always most of the time", and the box round it is the cooktop's cabinet. Answered again 2026-12-11 for a sink: "If the sink cut out is red then it is a drop sink" (R3); and a small one is an outlet.
18. **The empty black box on the *Job M* kitchen's right leg.** Answered 2026-12-04: it is the sink. Empty, so it is an EMG sink, and the shop adds the cut-out.
19. **The stone's overhang over the sink, when the sink line isn't drawn.** Should the agent count it? On *Job N* it took the cutout as the sink's edge: 7/8" and 29/32" free. Answered 2026-12-09: "the green cut out is already cut out for sink - [the templater] templated it. He added minimal overhang alrady so stone is overhaning above sink lip. It is called reveal. No sure how much he added - normally is it 1/8 everywhere." The agent counts a 1/8" reveal when no sink line is drawn (R3, R3f).
