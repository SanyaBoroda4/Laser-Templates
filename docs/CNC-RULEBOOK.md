# CNC check rulebook

What the CNC check looks for in the files the CNC programmer sends to the saw, before anything is cut. Built from the shop's own list of mistakes and from ten sample programs. Version 0.2 (2026-12-13): the checks that need only the program and its layout, and the checks that need the templater's drawing: each piece is found in the stored templates by its shape, and then the sink, the tall splashes and the radius on exposed corners are checked against what the templater drew.

The people: **the templater** measures the job and draws the template; **the CNC programmer** lays the pieces out on a slab in the CAM and posts a program; **the operator** runs it on the saw. "The shop" below is the shop's owner, who set the limits.

## How the check works

- **It reads two files:** the program the saw runs (`.mpf`) and the layout saved beside it (`.dxf`, same file name). Of the CAM's own drawing (`.asd`), which cannot be opened without the CAM, it reads two things and nothing else: the blade's record (P9) and the texts with their places (Task 73).
- **It is given two more things when they exist:** the stored templates, as the facts the template checker wrote for each (see "The link to the templater's drawings"), and what the programs before this one cut. It never reads a template's own file.
- **Every finding is a measurement made by code.** There is no AI in this check. The same input always gives the same report.
- **Levels,** as in the template check: CRITICAL, WARNING, CHECK, NOTE, INFO. A CHECK is a question; a NOTE is worth knowing; INFO is what was measured where nothing is wrong.
- **A program with no layout** is still checked: the program itself and the order of its cuts. A NOTE says that the checks which need the pieces did not run. A layout with no program is listed and not checked.
- **It never guesses.** A line of the program it does not know is kept as a NOTE with its line number, nothing in it is acted on, and reading goes on.
- **Not checked at this stage:** edge colours and polish marks (the shop, 2026-12-12: polishing is done by hand after the pieces come off the table). The CNC programmer's X and # marks are read and shown since Task 73. Since Task 74 they say one thing more, where no drawing stands behind a piece: which of its corners need a radius (A9).

## The two files

### The program

Text in a Siemens-style dialect, written by the CAM's post for the machine. In the order the machine runs it:

- **A header:** the file's name, when it was created, the post and its version, the CAM's version, and the time the program was sent to the saw.
- **The thickness:** one line, `SJ1_THICKNESS(1.25)`.
- **The blade section.** Each cut is a rapid move to its start, a plunge to 1/8" below the slab, and one straight cut. A miter cut is one line that gives its start, its end, its feeds, the thickness, the angle and the depth.
- **The waterjet section.** First every pierce (a hole made before a run starts there). Then every run: jet on, a chain of straight moves and arcs, jet off. The programmed path is the stone's edge; the control offsets the jet to the left (`G41`) or the right (`G42`) of its travel.
- **The waterjet tilted to finish a mitered corner** (Task 62, 2026-12-16). Where a miter blade cut stops short of a corner, the CNC programmer finishes the corner with the waterjet tilted to 45.5° (his CAM draws it yellow). In the program it is one line, `SJ12_MITERCUT_WATERJET("G41", x1, y1, x2, y2, 12, 45.5, 0, 0, 1.25)`: a straight run from (x1, y1) to (x2, y2), on the side `G41` or `G42`, at the angle (45.5), through the thickness (1.25). The check reads it as a waterjet run that cuts through, tilted: S2 judges where it starts from its own start (every one in the study starts in a slot the blade already cut), S6 counts it as cutting through, the step list names it "waterjet 45.5°", the record keeps its angle and side, and the sheet's key says "waterjet at 45.5°: steps …, tilted to finish a mitered corner". Before, it was a line the reader did not know (P8), so S6 said such corners were not cut through: four false S6 corners on one kitchen (*Job U*). `SJ16_ARC_MITER_SET(1)` stands right before a waterjet run whose moves carry the tilt (`SJ15_MITER_ANGLE(45.5)`, `A45.5`) and `SJ16_ARC_MITER_SET(0)` right after it: a setting with no motion. The reader takes both as known lines, and the run's tilt as its angle.
- **A pause** (Task 73, 2026-12-22; 6 of 303 programs have one): `MSG ("Remove leftover - Paused - Press Cycle Start to continue")` and `SJ8_PAUSEMACHINE`. The machine waits while the operator takes stone off the table. See "A pause of the program", below.
- **The end:** pump stop, park, `M30`.

### The layout

A minimal DXF that strict readers refuse, so the check has its own tolerant reader.

- **Pieces:** lines, arcs, circles and polylines on the piece layers. A piece is a closed outline. A cut-out is a closed outline lying inside a piece.
- **The slab.** In a slab job it is the scanned outline on its own layer, with the slab's ID. In a remnant job the CNC programmer draws the slab on the piece layers: it is the one outline that holds all the others, with its lower left corner at 0,0 (the shop, 2026-12-12: "0,0 is the lower-left corner of the slab"), or with the slab's ID written inside it and in none of the outlines it holds (Task 49: one was drawn 0.17" left of 0,0).
- **Boxes drawn on a remnant's edge** (Task 63, 2026-12-16; the shop: "[the CNC programmer] dropp [Job T] to CNC folder but agents never worked on this one"). The CNC programmer drew a remnant with no slab number, 132" × 38 1/2" from 0,0, on the piece layer, and five rectangles on its edge with it (10 1/2" × 8", 7" × 11", 7" × 8" and two of 2 1/2" × 5": its uneven corners). The outline the reader found round the remnant went round those boxes, so the remnant was taken for a piece, the job's five pieces for its cut-outs, and the boxes for pieces that fit no template: the program was skipped as another manager's, with 30 CRITICALs it did not have. Now a closed outline outside the biggest one that shares at least 1" of its outline with it (or with a box already found: boxes side by side), and along which the program cuts less than a quarter of its own, is a box of the remnant's drawing: the remnant is the slab, the boxes are no pieces and their stone is not the slab's (the left-over leaves them out), and the open ends of the remnant's own lines are no open outlines (A7). Since Task 65 the remnant's drawing as a whole may start at 0,0: a leftover drawn from x = 1 1/2", with a 1 1/2" × 27" box beside its lower left corner that starts at 0,0, is the slab too (it was read as a piece, its four strips as its cut-outs, with 13 false CRITICALs). The report says it: "Slab: 132" × 38 1/2", drawn on the piece layers; with 5 boxes drawn on its edge (…): part of its drawing, not pieces". When the program's cuts are not known (the layout read alone), nothing changes.
- **Texts:** part numbers, marks, and notes for the operator such as "Seam" or "For Layout Only". The notes are copied into the report.
- **A shape with the text "For Layout Only" inside it** is not a piece of this program.
- **The CNC programmer's words are tied to the outline they label** (Task 65, 2026-12-17). A fireplace surround was marked "FPL Surround" and "Layout Only" in its opening, so in a hole of its outline, and was read as a piece with no label. Now a word belongs to the smallest outline it is written in, its holes too (a hole passes the words to its outer outline). A word in no outline at all belongs to the one outline whose box holds it, when that outline has a notch (its area under 95% of its own box). "Layout Only" in a hole or a notch makes the outline a shape for the layout only when the program cuts along less than a quarter of it; in its own stone, always, as before. Marks ("X", "#"), part numbers and the slab's ID are no words.
- **His edge marks "Miter" and "XMiter"** (Task 65; the shop, 2026-12-17: "all 4 edges are cut under 45 degree and it is clearly stated as text "MIter" on each edge ... I want agent to read such kind of thinga and pull that info and then ... pain those stone edges into pink or purple as it is 45 degree cut").
  - His CAM writes such a mark at the middle of an edge, 0.98" in from it, 1.38" tall, turned so that its letters stand up towards the edge and cross it. Where he moved the edge afterwards (a miter's allowance), the mark stayed: in 290 programs the edge is 0.73" to 1.37" from the mark, and the nearest edge is not always the right one (in a strip under 2" wide the far edge is nearer).
  - So a mark names the edge straight "up" from where it is written, in the outline that holds it, within the letters' height plus 1". With no edge that way: the nearest edge within 1", of that outline or, written in none, of the nearest. A mark that names no edge is listed in an INFO line and drawn nowhere.
  - A mark cut short ("Mit") is none. "X" alone and "#" mean something else ("Every word he wrote", below).
  - Each marked edge is its whole straight side. The report's piece list has them ("A  …  · marked "Miter" on all 4 edges"), the sheet and the close-ups draw them purple, and A12 (below) names them in every message and warns of a marked edge that is cut straight.
- **Every word he wrote** (Task 73, 2026-12-22; the shop: "agent also needs to pick up all possible information from [the CNC programmer's] files too. ... I want agent to reflect same text as in asd file - in particular where is the seam line and where is the miter").
  - **Three sources, one word per place:** the TEXT of the layout; the texts of the `.asd` beside it, with their places; and words that are only strokes in the layout. A word he types by hand is one of those: it has no place in the `.asd` (its insertion point is 0,0), and the layout has it as yellow lines. Of the 475 hand-typed words in 303 programs 467 are read from their strokes. Until then such words were missed in 116 programs.
  - **Yellow strokes are writing, on whatever layer:** lines and arcs in colour 2, none longer than 1 1/2", that hang together with no longer line. They are never an open line, a piece or a hole. In *Job Y* he had broken the word "Miter" up before he saved again, and its strokes stood on a piece layer: fifteen false A7 WARNINGs. In the 303 programs that is 39 strokes in three programs (one "Miter", nine "X"), and no real outline. Writing that cannot be read is one line in the report's text, never a finding.
  - **What his marks mean,** compared with the templater's colours in the 65 programs that have his template:

    | Mark | Meaning | Proof |
    |---|---|---|
    | X | an exposed, polished edge | 333 of 342 marks lie on his green edges |
    | # | an edge next to an appliance | 44 of 46 lie on yellow edges |
    | none | a wall | only 7 of 558 red edges have a mark |
    | Seam, or S alone | the edge meets another piece | S (Task 74): on the two ends of splash strips that meet |
    | Miter, XMiter | the edge is cut at 45° | |

  - X and # are shown, small and grey, one per straight edge and none at a rounded corner. They bring no finding of their own; where no drawing stands behind a piece, two edges with an X need a radius where they meet (A9, Task 74).
  - **All his other words are notes,** and are shown where he wrote them. Those for the operator (with an arrow, or one of the words move, use, keep, check, block, remove, pause: "Move Slab 6" --->", "Keep cutoff for miters") come first, under "For the operator". Not notes: a part's own name, the slab's ID, numbers alone, the table's own letters and numbers, the title block of a template program.
- **How the CAM draws a miter is no outline either** (Task 73). Layer MITER (27 of 303 programs) has one line along the edge where the blade comes out below, at thickness × tan 45.5° (1.272" for 1 1/4" stone), and nine lines of hatching. Layer WATERJETMITERLAYER (7 programs) has three lines as short across an edge the waterjet miters. Both make their edge a mitered one. Layers BLADE_MITER and WATERJET_MITER are the table's limits for tilted cuts, no edges.
- **A frame drawn round the pieces is not a piece** (Task 65). One layout had a 177" × 51 1/2" outline on the piece layers, on a 137" slab, with ten pieces inside it. Read as a piece, it made every piece its cut-out and every sink cut-out a piece: 41 false C1 CRITICALs (every blade cut read as a slot into a piece), 22 false C3, a C5 and 41 C6. A top outline that holds other outlines, along which the program cuts nothing (under 2% of its outline) and that does not fit on the slab (2% of it or more lies outside the slab's own, scanned outline) is a frame: what it holds are the pieces, a NOTE says so, and the report's Layout lines name it.
- **A mark drawn as two crossed lines is not an open outline** (Task 65; the shop, 2026-12-17: "Sometime I see you confuse some remarks with cutting lines"). Two layouts have the CAM's "X" edge marks as geometry on the piece layer, not as text: two lines 1 1/4" long that cross at their middles. Each was read as two open outlines ("An outline in the layout is open: a gap of 23/32" …"): 18 false A7 WARNINGs. Two straight lines of the same length, no longer than 2", that cross within 0.05" of both their middles at 30° or more, with no end on any other line, are a mark: taken out before the outlines are looked for, and said in one INFO line. A crossed pair with an end on an outline, of different lengths, or longer, stays an open line.
- **Sizes: a piece is named by its own size** (Task 56, 2026-12-16; the shop: "ok" to naming every piece by its own size). The CNC programmer lays pieces a little turned on the slab, and a turned piece's box on the slab's axes is bigger than the piece: 0.2° on a 74 5/8" × 40 9/16" island makes a box of 74 3/4" × 40 13/16". So every line that names a piece or a cut-out by its size gives its own size: its box turned with it. The turn is the direction most of its straight edges run in (edges of 1" or more, by their length; arcs never count, so a round hole is never turned), up to 5°. Further off, it is not a piece laid a little turned, and its box is its size. That holds for the findings and the message, the report and the sheet's labels, the orchestrator's data, and the record. The box on the slab stays where it is the point: where a piece lies, the left-over rectangles, the distances to the slab's edge. An outline turned more than 0.1° has its turn in the report's piece list ("A   74 5/8" × 40 9/16" (turned 0.2°)") and in the record, never in a message. The link to the templater's drawings does not change.
- **Ends of lines within 0.002" of each other are one corner.** An outline left open by 1/2" or less is closed for the checks, and A7 reports the gap.
- **The CNC programmer's dimensions are not outlines** (Task 49, 2026-12-15). He measures in the layout itself: a number (TEXT on a layer named like DIMENSIONS) and its lines on the piece layers: two arrows whose tips are that number apart (within 0.005"), a short shaft from each tip, and an extension line across each tip. His CAM draws an arrowhead 4" long and 1.334" wide; a shaft through it splits it in two halves. The reader takes these lines out before it looks for outlines, so they are never an open end (A7), a piece, a cut-out, an outlet or an outline with no cuts (S7), never something a slot runs into (C1, A1, A3), and the pictures draw them thin and grey. A shaft may go on as a leader toward the number (an elbow: up to 3 lines and 12" in all, ending free). An arrow of that size with no number near is taken too when it sits on a shaft of its own (whose ends meet no other line) and no cut of the program runs along that shaft; an open line that a cut runs along stays an A7 WARNING. A shaft or an extension line whose end meets another line (an outline's corner) is never taken. Since Task 51 (2026-12-16; the shop: "There is nothing wrong with it and I would not even give damn note about that") no line names them, in the report or a message; the record keeps them (`layout.dimensions`).
- **A cut-out the template program drew on its own layer** (Task 51). The CNC programmer's drawing may carry over the edge layers of the templater's other program (`GREEN_EASED`, `RED_UNFINISHED`, `ORANGE_FLAT_POLISHED`, `YELLOW_DESIGNERS_EDGE`, `ORCHID_MITER`; of these, only `GREEN_EASED` is in the layouts so far). A closed outline on one is read as a cut-out when it lies inside a piece, clear of its other cut-outs, and the waterjet cuts round it (its runs within 0.1" of it along 80% of it or more): the oval sink of a powder vanity. An INFO says so.
- **A top left on the template program's layer** (Task 71, 2026-12-21). One top of a remnant's five stood on `GREEN_EASED`, not on the piece layers. So its sink hole was read as a piece cut on the wrong side and the top itself as a left-over worth saving: five CRITICALs and two WARNINGs, all false. Now a closed outline on such a layer that the program's cuts follow along 60% of it or more, the blade's line just outside it along at least a quarter, is a piece, and what lies in it is its cut-out. (The blade tells the two apart: it runs half its width outside a piece, never outside a hole.) An INFO says so.
- **A hole cut on its own** (Task 51; the shop: "Pierce is inside as basically the cut out is the garbage"). A closed outline that lies in no piece, has no cut-outs, is cut by the waterjet alone, whose first run starts at a pierce inside it and whose runs are offset into it, is the drop, not a piece: "Cut-out 1 (16 1/8" × 11 1/8"): a hole cut on its own." It is numbered, with no piece's letter, and A2 and C3 judge it as a hole.
- **Stone already cut from this slab** (Task 49). An outline this program does not cut is stone already cut when an earlier program (sent before this one, under another name) has the same outline at the same place, its box within 0.01" and its area within 0.5%, and cut it. Then a slot into it is C1 INFO ("Step 12's slot runs 1 3/16" into where the 25 3/8" × 34 3/8" piece was cut on Dec 10 ("Job A slab"): that stone is gone."), the outline is S7 INFO, and the sheet draws it dashed grey, "cut Dec 10". What each program cut is in the job record (the PC's cut index, below); a layout moved as a whole matches nothing, one turned with its slab does:
  - **The slab may lie the other way round on the table** (Task 78, 2026-12-24). A left-over had been turned since an earlier program cut it. The seven pieces that program took from it were read as stone still to cut, and three slots into them were CRITICALs, all false. So the layout is also looked at turned by 180° about the slab's middle, the whole of it, never a single piece. That counts when the slab has the same size (within 0.01"), two or more of the outlines this program does not cut lie, turned, on pieces that one earlier program cut (the same tolerances), and more of them than not turned. Then all that reads what was cut or left follows (C1, S7, A11, A13, the sheet), and one A11 INFO says so: "The slab lies the other way round than in "Job A slab", which cut these 7 pieces." Of 305 real programs one lies so. A piece that was cut twice stays a T3 WARNING.
  - **What this cannot see:** a program that cut one piece alone (one outline that fits is no proof), and a slab drawn in another size since. A slot into such stone stays CRITICAL, the safe side.

## The machine's numbers

They sit in one place in the code (`cnc/machine.py`), each with its source, and a small JSON file can override them, so a new blade needs no code change. The report says when they were overridden.

| What | Value | Source |
|---|---|---|
| Blade | 14.94" across (radius 7.4685"), 0.135" thick | the blade's definition in the CAM |
| Blade line | 0.0675" (half the blade) outside the piece's edge, in the waste | every sample program |
| Blade depth | 1/8" below the slab | every sample program |
| Slot on the top face | reaches past the programmed end of a cut by `sqrt(2·R·h − h²)`, h = thickness + 1/8": **4.318"** at 1 1/4" thick | the geometry of a round blade |
| Slot through the stone | 1.361" past the programmed end | the same, at the bottom face |
| The CAM's stop-short | it keeps the slot on the top face 1/4" clear of every other piece: a cut stops 4.568" short at 1 1/4" thick | measured in the CAM's drawings (4.57, and 4.46 at 30 mm) |
| Miter cut | 45.5°; its line 0.096" outside the top edge; the kept piece on the left of travel; slot 5.05" past the end | eight cuts in one program: the least certain part |
| Waterjet | 0.08" wide, its centre 0.04" outside the edge | the waterjet's definition in the CAM |
| Usual feeds | blade 110, miter 45, waterjet 12, plunge 10 in/min; 1700 rpm | every sample program |

**Why the blade's size matters.** With a 16" blade the slot runs 0.17" further and 0.08" of the CAM's 1/4" margin is left. An 18" blade would cut about 0.2" into the next piece. The check must be told the blade that is on the machine.

## The order of the cuts

The shop, 2026-12-12: "Very important for agent to understand the sequence of call cuts".

- **A step** is one blade cut, one miter cut, one pierce or one waterjet run, numbered in machine order from 1.
- **For every step** the report gives its number and tool, where it starts and ends, its length, the piece or cut-out it works on, and for a waterjet run what it starts in: a slot already cut, its pierce, or solid stone.
- **An outline is cut free** at the step after which the cuts go through the stone all the way round it (less than 0.15" of it left). A blade cut goes through only along its bottom slot, which is shorter than its slot on the top face. A miter cut frees only the piece on its left.
- **Names.** The pieces this program cuts are A, B, C … by size, the largest first. Pieces of the same size (areas within 1/2 sq in) are named by where they lie, the one nearest the lower left corner first, so that a re-saved layout keeps its letters. Cut-outs are A1, A2 … by their piece, left to right. Every finding names its step and its letter, and the picture shows the same.

In all ten sample programs the machine order is: every blade cut (miter cuts among them), then every pierce, then every waterjet run.

## The checks

### The program alone

| ID | Finding | Level |
|---|---|---|
| P1 | No thickness line. The checks then take 1 1/4". Also: two different thicknesses in one program | WARNING |
| P2 | The post, its version, the toolbar's version or the CAM's version differs from the sample programs' | NOTE |
| P3 | The program does not end with pump stop, park and `M30` | WARNING |
| P4 | A blade cut whose depth is not 1/8" below the slab | WARNING |
| P5 | A rapid move sideways with the head lower than the slab top + 1/4" | CRITICAL |
| P6 | A jet ON without its OFF. Or moves at cutting feed with the jet off: an ON is missing, and the head would trace the cut without cutting it | CRITICAL |
| P7 | A feed or the spindle speed is not the usual one | NOTE (the shop has set no limits) |
| P8 | A line the reader does not know. A blade plunge with no cut after it | NOTE |
| P9 | The blade, read from the CAM's own drawing (.asd) beside the program (Task 53; the shop, 2026-12-16: "[the CNC programmer] changes all the settings in case we change the blade"): each tool record holds its name twice, 260 bytes apart, its width 556 bytes after the first name and a blade's radius 564 (checked against the CAM's own dumps of 93 drawings). Another blade than the usual one: the checks use it (the slot's reach, A3, A8 …) | NOTE: "Blade in the CNC programmer's file: NAME, kerf 0.125", radius 7" (usual: 9/64" kerf, 7.4685" radius). The checks use the CNC programmer's." The usual one, or no .asd or no blade in it: INFO. The record keeps the blade |

The two routine jet-OFF lines before each tool change are not a finding: an OFF counts only when cutting moves were made with the jet off.

### The program against the layout

| ID | Finding | Level |
|---|---|---|
| C1 | The blade's slot on the top face cuts into a piece | CRITICAL |
| | The slot cuts into a shape that is in the layout and not cut by this program and is still to cut (Task 54, below): "Step 4's slot runs 3" into the 56" × 16" piece left for the second part of the job (not cut in this program): it would be spoiled." | CRITICAL |
| | ... and the CNC programmer marked that shape "Layout Only" ("For Layout Only") or "Later" ("BCK Later"), in any case (Task 65; the shop, 2026-12-17: "the left piece ... is not cut right now but will be programmed later. Agent should show it as warning but not critical and advise that there will be cuts which may affect piece to be cut later as we don't know exact measurments of that piece"): "Step 10's slot runs 3 13/16" into the 'Layout Only' outline (FPL Surround, 54" × 52 1/2"). It is not cut in this program and its real size is not known yet: when it is programmed, keep it clear of this slot, or move it." "Later" is the planning side's reading of that answer. Any other shape still to cut stays CRITICAL (the shop, same day, on an unmarked one: "if the blade cut goes a little bit on blue piece then it must be critical warning") | WARNING |
| | ... into stone an earlier program on this slab cut (Task 49), or taken as cut before (Task 54) | INFO: in the report and the record, never in a message |
| | The slot runs into stone an earlier program already cut from this slab (Task 49) | INFO |
| | The slot runs into an outline whose piece comes from another slab (Task 74, A13 below) | nothing: that stone is free |
| | The least room straight ahead of a slot's end, and beside a slot | INFO |
| C2 | A waterjet start or a pierce on a piece | CRITICAL |
| | The same on a shape not cut by this program | WARNING |
| C3 | The jet offset to the piece's side: `G41` or `G42` wrong for the direction of travel. The piece comes out 0.08" too small there | CRITICAL |
| C5 | A piece, or part of one, outside the slab outline | CRITICAL |
| C6 | A blade line that is not half a blade outside its edge (a miter cut: 0.096"), by more than 0.01": the piece comes out the wrong size | WARNING, with the amount |

- **C1 is the shop's check 5:** "blade leave cuts (4 or 5\"?) so this cut may touch next piece. This is very painful - we need to avoid that for sure."
  - A slot counts as cutting into a piece when it covers more than 0.002 sq in of the piece taken 0.01" smaller, so a slot that runs flush along an edge does not count.
  - On the samples the room straight ahead of a slot's end is 0.26" to 0.30" at its tightest: the CAM's 1/4" margin and nothing more.
  - **What to do, in the chat (2026-12-15).** A program was cut with four such slots, 1 3/16" to 1 3/4" into two tops: a top had been moved 2" after its cuts were made, and the cuts did not move with it (the CAM works out where the blade stops when it makes the cuts). So the message about a C1 says, for a slot past an end of its cut, where the blade stands, how far its slot reaches from there and where the blade should stop (the sentence below, since Task 65). The stop is the slot's reach with 1/16" to spare, rounded up to the next 1/4". Every message with a C1 CRITICAL ends with "If a top was moved after the cuts were made, delete the cuts and make them again for the whole slab." The report has the first sentence too; the whole advice is in the finding's data (`advice`).
  - **Where the blade goes down** (Task 65, 2026-12-17). The shop looked at two such cuts in the CAM and saw their arrows point away from the piece: "are you sure that blade is cutting towards blue piece? ... I see some arrovs along that cut and they are pointint to the right, not left." The arrows are right, and so is the finding. The program lowers the blade straight down at the cut's start (a `G1 … Z-0.125` with no move sideways) and lifts it straight up at its end (a `G0 … Z3.25` at the same point). At full depth a round blade cuts the top of the stone its reach (4 5/16" at 1 1/4") to both sides of where it stands, whichever way it then moves: the slot reaches back behind the start too.
    - At a start: "The blade goes straight down at the start of step 14; its slot on top reaches 4 5/16" back from there, 3 1/2" along the bottom edge of the 18 1/2" × 61 1/8" outline, under 1/32" (0.0279) into it. Start the blade 4 1/2" away from it and finish that end with the waterjet."
    - At an end: "The blade comes straight up at the end of step 12; its slot on top reaches 4 5/16" past that point, 3 13/16" along the top edge of the 'Layout Only' outline (FPL Surround, 54" × 52 1/2"), up to 1/16" (0.0522) into it. It is not cut in this program …"
    - A slot that lies in the piece by less than its own width runs along its edge, and the sentence says how deep ("along the bottom edge of …, up to …"). One that lies in it full width runs into it, and the sentence says how much of that the blade cuts right through (the slot is through the stone for 1 3/8" past the cut's end): "3 7/8" into the 22 11/16" × 32 5/16" outline, its first 29/32" cut right through."
    - A cut with no plunge line of its own, or a blade lifted while it moves away, is said as before: "Step 4 runs to (50.00, 28.07); its slot on top reaches 4 5/16" past it, …".
- **C6** looks at a blade cut in nine places along it, against the edge it runs along there. Where a cut runs on past its own edge (to the slab's edge, or past a slight kink) it has no edge and is not judged. The line is off when it is off in more than half of the places judged.

### The order of the cuts

| ID | Finding | Level |
|---|---|---|
| S1 | A blade cut after the waterjet has started | INFO: one line in the report, "The blade and the waterjet take turns: …" (Task 65; the shop, 2026-12-17: "where the waterjet switches to blade or vice versa - there is should not be a warning a note"; "it is not even a note. It is jsut normal fabrication process"; a WARNING before) |
| S2 | A waterjet run that starts in solid stone: not in a slot already cut and not at a pierce made before it | CRITICAL |
| S3 | A cut-out finished after its piece is already cut free | INFO: one line in the report, with no mark and no picture (Task 87; the shop, 2026-12-30, on a vanity's sink and on the drain hole of a vessel sink, both cut by the waterjet: "There should be no warning"; "This alarm is irrelevant"). It was a WARNING from 2026-12-16 on, by a misreading: the shop's "This should be a rule" of that day was about the pierce inside the cut-out, which is A2 |
| S5 | A piece cut free by the blade, before the waterjet starts | INFO (Task 87: the same order, told from the piece's side; a NOTE before) |
| S6 | An outline that is not cut free when the program ends: where, and how many inches are left. Since Task 64 a piece held only by a strip of stone narrower than the waterjet, cut off at both ends, is said plainly instead ("Strip left", below) | WARNING |
| | ... a miter whose end is left long (Task 65, below) | NOTE |
| | ... only the little stone a switch between the blade and the waterjet leaves (Task 65, below) | INFO, with no mark on the sheet and no picture |
| S7 | An outline in the layout that no cut touches, with no "For Layout Only" label, and fitting no black outline of a stored template; since Task 54 with what it is: cut before, still to cut (and why) or taken as cut before | INFO: in the report and the record, never a warning or a question (the shop, 2026-12-16: "they were just a part of layout so no any notes at all should be given"; a CHECK before). Since Task 58 the message has one plain line of fact for these shapes, with their sizes (see "The message") |
| | A cut-out of a piece this program cuts, with no cuts of its own | INFO, as above |
| | An outline with no cuts that an earlier program cut at the same place (stone already cut, Task 49) | INFO |
| | (An outline with the label, or one that fits a black outline of a template, is a tall splash: A6 speaks of it.) | |

**S6, a strip left on an edge** (Task 64, 2026-12-17; the shop, on *Job T*'s niche: "I dont understand the sense of the warning").

- **The case:** two niche pieces lie one blade's width apart (0.135"). The CNC programmer left the gap to the waterjet, and the run goes up one piece's edge only. The jet cuts 0.08" wide, on that piece's side of the gap, so 0.055" of stone is never cut along 2 7/16" of the other piece's edge. Cuts cross that strip at both ends, so the piece does come off the table, with the strip stuck to it: someone grinds it off, or it breaks off rough.
- **How it is found:** the stone left when the program ends is split where the cuts went through. A piece whose part of the stone holds nothing but strips along its edge, each narrower than the waterjet (measured from the piece's line to the real cut beside it: the waterjet on the side its compensation puts it), is this kind. More stone than that (a cut missing, two pieces still joined, a wider strip) stays "not cut free".
- **The words:** "Piece C's left edge is not cut on its line: a 1/16" strip (0.055") of stone stays on it for 2 7/16"." Then: "Step 28 cuts along E's edge only, and E and C are one blade-width apart (0.135"). Cut that gap with one blade pass, or run the waterjet along C's edge too." The report adds where, the cuts across its ends, and why it matters. The message shows both sentences; its topic is "Strip left". Still a WARNING.
- **Its picture:** the strip in orange with its width, the cut beside it at its real width with its step and the piece it runs along, and the piece's edge.

**S6 and A3, a technical seam** (Task 70, 2026-12-18; the shop, on two strip WARNINGs of *Job W*: "This is tecnhical seam programmed when blade or waterjet just make one piece seamed. The only thing is that blade eats some thickness of the material so this eaten thickness must be eqaually added to 2 seamed pieces (half and half). So these 2 warnings should not appear at all").

- **What it is:** two pieces that face each other across one straight cut, at most the blade's slot plus 1/32" apart, their facing edges parallel, and one of these: the CNC programmer wrote "Seam" by the cut (within 3" of it), or the two are one piece of the templater's (two parts of one of his tops at his seam, or their union, with the gap or without it, is one of his pieces within the slot's width).
- **The templater's seams, however he draws them** (Task 71, 2026-12-21): the template check now reads a seam whose ends meet the outline in the middle of a line, one on a splash, and one that ends on a window; a template is cut at them here as there, so two pieces that meet at one are its technical seam.
- **What it changes:** no "strip left" and no "not cut free" on the seam's own edges (their lines are not drawn orange), no finding about the seam cut's own slot, and no pieces-too-close (A3) for the two. One INFO line, in the report only: "Seam: A | D (technical seam, 25 5/8")."
- **Not a seam:** two pieces the templater drew apart (*Job T*'s niche: two of his pieces side by side, one blade apart): their strip stays a WARNING. A pierce too close to the seam's pieces is judged as any pierce (*Job W*'s stays a WARNING).

**S6, a miter's end left long** (Task 65, 2026-12-17). A program cut an island mitered all round and its four miters (strips 2 7/8" wide, each with a mitered long edge), and left five of their eight ends uncut: the miters come off 7/8" to 1 5/8" longer than drawn, and one as a single strip 11" and 32" past its two ends. The shop: "I knwow we cut it that way and everything was ok."

- **The rule:** S6 is a NOTE, not a WARNING, when all of this holds:
  - the piece is a strip no wider than 3", at least twice as long as wide;
  - its long edge is a miter: a tilted cut of this program (the blade, or the waterjet at an angle) runs along it, or the CNC programmer marked it "Miter";
  - what is not cut of it is its end (or both ends), nothing along its length;
  - the stone that holds it is the strip itself, run on past that end as far as the cuts that cross it further on, or the slab's edge: it is free, and longer.
- **The words:** "D comes off 1 5/8" long at its right end: cut to length by hand (the shop cuts miter ends to fit)." The report's piece list says "comes off 1 5/8" long at its right end (that end is not cut)" in place of "NOT cut free".
- **Anything else stays a WARNING:** a strip wider than 3" (two miters 3 1/16" wide and one 3 1/8" wide come off long the same way: left as they were, for the shop to say), a strip with no mitered long edge, and an end past which nothing frees the strip.

**A switch between the blade and the waterjet is no finding** (Task 65, 2026-12-17). The shop, after a message with two warnings at the place where the waterjet took over from the blade: "Where needed blade switches to waterjet. Pay attention please where right after blade it switches to watejet as you give some weird warnings." And: "where the waterjet switches to blade or vice versa - there is should not be a warning a note"; "I mean it is not even a note. It is jsut normal fabrication process".

- **What the switch itself causes is no WARNING, no NOTE and no picture:**
  - a blade cut after the waterjet has started (S1): an INFO line;
  - a pierce on a blade cut's line, where the waterjet takes over from the blade (A2, below);
  - the little stone left where one tool stops and the other starts: stone on an edge for 1/2" or less, with the end of a blade cut's cut through the stone and a waterjet run both within 1/2" of it. One INFO line: "Piece J (11 7/8" × 4"): 1/4" around (40.38, 5.61), where waterjet step 54 takes over from blade step 12, a little stone is left on its edge. A switch between the blade and the waterjet: normal." The piece list says "cut free, but for 1/4" (0.2434) where the waterjet takes over from the blade", and the sheet does not draw it orange.
- **What is not the switch keeps its level:**
  - a blade slot into another piece is still CRITICAL: the blade went on too long before the switch;
  - an edge left uncut along its length is still a WARNING: the strip of Task 64 (the waterjet finishing a one-blade gap along one piece's edge only, for 1 5/8" to 5 15/16" in the programs so far);
  - a pierce beside a blade cut's line, or more than 1/2" past the end of its slot, is judged as any pierce in the waste.
- **The audit** (290 programs, from the study's own files): every CRITICAL, WARNING and NOTE within 1/2" of a place where the waterjet takes over from the blade or hands over to it, and every one about a drawn line that no step cuts.
  - **The switch itself, gone:** two pierces on a blade's line, three slivers of 1/4" to 3/8", and the three order warnings (S1).
  - **Real at their levels, kept (23 findings at a switch):** blade slots into an outline (one CRITICAL, two WARNINGs on a shape marked "Layout Only"); the blade beside the slab's edge (four, A8); two pieces too close (one, A3); 12 strips of 1 5/8" to 5 15/16" in 9 programs; and four pieces "not cut free" for 2 3/16" to 26 5/16" (three of them the same thing as the strips, worded differently).
  - **Kept and marked for the shop to look at (four):** pierces that stand beside a blade cut's slot, 0.05" to 0.1" from its side, 7/32" to 5/16" from a finished edge. They are not on the blade's line, and the run each starts crosses the slot.
  - **Not a cut line, gone:** the frame (64 CRITICAL and 49 WARNING in one program, now 10 and 1), the leftover with a box beside its corner (13 and 13, now 0 and 4), and the X marks drawn as crossed lines (18 A7 WARNINGs in two programs).

### A pause of the program

Task 73, 2026-12-22. *Job Y*'s first report called a slot into a piece CRITICAL that the operator had taken off the table two steps before, at the program's own pause ("Remove leftover").

- **The rule:** from the pause on, every part of the slab that no later step cuts is off the table. A part stays when a later step's line runs more than 1/4" in it.
- **No finding then:** a later slot into its place is not C1 and not A4, a start or a pierce there is not C2 or S2, and A3 says nothing of the neighbour that is gone.
- **What the reader gets instead,** without a level: "Pause after step 5 ("Remove leftover"): take C and the strip beside it off the table. Step 6 runs 4 5/16" into C's place." In the report, on the sheet under "For the operator" with that stone lightly hatched, and as one line in the message.
- **What stays:** a pass that runs along an earlier open slot with less than a blade's width of stone between them (A3). It has stone on one side only, whoever is off the table.
- A message to the operator with no pause after it stays a line the reader does not know (P8). A pause with no message counts as one.
- In the six programs with a pause nine C1, one A3 and two A4 went, and every other finding stayed.

### The shop's own list

The shop listed nine mistakes to catch (2026-12-12). Six of them need only these two files. A1 (the sink against the cabinet and the wall), A6 (tall splashes) and A9 (a radius on every exposed corner) need the templater's drawing: they follow in "The checks against the templater's drawing". A5 is C1; the second half of A7 is S6.

**A2. Faucet holes, oval sinks, outlets: the waterjet must come to the edge slowly.**

- The shop: "It start cutting with waterject right on the edge of the hole of oval sink outer edge and stone can chip so we always need a piece so waterjet will come slowly to the edge."
- For every closed outline cut by the waterjet alone: its first run starts at least 1/2" from the finished edge. In a hole under 1 1/4" across it starts at the hole's centre.
- A cut-out whose first run starts on its edge (within 0.02") or outside it, with no pierce inside the drop → CRITICAL (Task 51; the shop, 2026-12-16: "a waterjet starts with a pierce inside the cut out and then moves towards the edge of the cut out ... If there is no pierce and waterjet starts drilling right on the edge then it is a critical warning"): "Cut-out A1 (2 1/2" × 4") on piece A: the waterjet starts on its edge, with no pierce inside. The stone chips there: pierce inside the cut-out and lead in." S2 leaves that run to A2.
- A pierce inside the drop but closer than 1/2" to the edge → WARNING, with the distance (a piece's outline: a start closer than 1/2" → WARNING, as before). A start in solid stone with no pierce, well inside the drop, is S2's.
- A start where the stone is already cut through (in a slot) pierces nothing and is not flagged.
- **Every pierce in the waste, not only in a cut-out's drop** (Task 61; the shop, 2026-12-16: "when we start cutting with waterjet right away it can chip the stone as it is kind shooting into the stone. And with cut outs it is clear but also we need to avoid start cutting with waterjet anything without pierce (not cut outs), anything. it shall start with pierce and then approach the stone cut and start cutting actual cuts"). A pierce outside every piece, cut-out and shape kept for later, and not in a slot the blade already cut, is at least 1/2" from the finished edge of every piece this program cuts; nearer → WARNING, with the distance: "Step 49: the waterjet pierces 1/4" (0.2354) from piece A's edge. Pierce at least 1/2" away in the waste and lead in, or the stone can chip there." Its picture shows the pierce, the piece's edge and the distance. With none nearer, one INFO line gives the nearest. A pierce on a piece stays C2's, one inside a cut-out A2's own above, a run that starts in solid stone with no pierce S2's: those three are unchanged.
- **A pierce on a blade cut's line, where the waterjet takes over, is the switch itself** (Task 65; the shop, 2026-12-17: "It is jsut normal fabrication process"). The blade came down a one-blade gap between two pieces and stopped where its slot on top would have run into the piece below; the waterjet pierced on the blade's own line, 9/32" past the end of that slot, in a corridor 27/32" wide (7/16" from the piece below), and ran back up the gap. No place on that line is 1/2" from every piece. So a pierce that stands in a blade cut's slot on the top face, or within 1/2" past its end, no further than 0.01" beside the slot, is not asked for a distance: one INFO line names it ("2 pierces stand on a blade cut's line, where the waterjet takes over from the blade: step 19 and 20, on the line of step 11."). A pierce beside the line, or further past the slot, is judged as before.
- **The 1/2" is not confirmed by the shop.** It was put in by the planning side; the CNC programmer's own pierces sit about 1 1/4" from the edge.
- **Every run moves away before it stops** (Task 73; the shop, 2026-12-22: "it looks like waterjet always goes a little bit away after it finishes the cut - so we need to check it for every waterjet cut so it safely going away"). After its last cut the jet moves away from the stone, and only then goes off: straight runs and tilted ones.
  - Fine: where it goes off, its middle is at least 0.05" from every finished edge, and it cuts into no finished stone on the way. Usual is a move of 1/16" sideways.
  - No move away → WARNING. It goes off in finished stone or against it, or cuts into it on the way → CRITICAL: "Step 75: on its way out, after its cut, the waterjet runs 1/32" into piece C."
  - Only pieces and cut-outs this program cuts count. A mitered corner that is one line of the program (`SJ12_MITERCUT_WATERJET`) says nothing of its way out: the machine makes it.
  - When all is well, one INFO line, on the sheet too: "Waterjet: all 6 runs move away before they stop."
  - In 303 programs: 3,098 runs, 19 of them such one-line corners. Each of the others moves away, and two of them wrongly: *Job Z*'s tilted run that touches its neighbour, and a test piece.

**A3. Pieces too close for two blade cuts.**

- The shop: "Very often [the CNC programmer] places pieces in the lay out too close to each other and when blade start cutting and approaching area where the 2 pieces are too close it may slide away." His OK to 5/8": 2026-12-12.
- Looked at: every pair of pieces with facing straight edges that are parallel within about 1°, side by side for 1" or more, with no other piece between them. What counts is the stretch where the blade cuts along both edges; under 3" it is not counted.

| Distance between the pieces | Verdict |
|---|---|
| One blade pass whose slot makes the edges of both pieces (a common cut; the pieces one blade, 0.135", apart) | NOTE, naming the step (Task 51; the shop, 2026-12-16: "that`s not a critical warning but agent can make a regular note") |
| Two passes, under two blades (under 0.265"): the two slots overlap, so on the second pass the blade has stone on one side only | CRITICAL |
| Two passes, under 5/8", side by side for 12" or more, the blade on both edges along at least half of that | WARNING |
| 5/8" or more | ok |

- A pass makes an edge where the side of its slot lies within 0.01" of it. Since Task 51 the words say what the program does: "Pieces B and D are 3/16" apart for 25 9/16". The CNC programmer cuts each edge with its own pass (steps 39 and 50), about 1/16" apart, so the second pass trims a 1/16" strip with part of the blade in the first slot. A common cut would be one pass, with the pieces 0.135" apart." The passes' distance is measured where each makes its own edge.
- **Two slots that overlap, in new words** (Task 73, 2026-12-22): they say what the later pass does. "Step 7 trims only 1/16" to 5/32" off A's left edge, for 26 11/16", right beside step 1's open slot: the blade has stone on one side only and can slide off." The level is the same.

**A4. Save the left-over.**

- The shop: "whenever there is a piece at least 36\" by 23\" that can be saved we need to avoid cut so agent will need to check the lay out and measure possible left overs pieces and then check if he programmed that way that blade will stop and switch to waterjet."
- The left-over is the slab, 1/4" in from its edge, minus the pieces and minus every other shape in the layout (the ones no cut touches and the ones marked "For Layout Only"). The check finds the largest free rectangle of at least 36" × 23", either way round, parallel to the table, on a 1/4" grid.
- A blade cut whose slot on the top face runs into that rectangle further than the blade runs past the end of a cut (4.32" in 1 1/4" stone): the cut itself crosses the left-over → CRITICAL (Task 51; the shop, 2026-12-16: "a big piece is really spoiled with that cut"): "Step 4 cuts down from the slab's top edge to B, 31 1/4" through the 54" × 32 1/4" left-over: 46 1/2" × 34 1/4" is left in one piece."
- Only the blade's overrun runs into it → WARNING, with the step and both sizes: what could be saved, and what is left with the programmed cuts.
- **Nearly all of it stays → a NOTE** (Task 74, 2026-12-22; the shop, asked whether a slot of the blade's normal 3 to 4 inches is still a warning when 80% or more of the left-over stays in one piece: "No, only a note on the sheet"). No cut goes through it, and the biggest piece that stays has 80% or more of its area and is still 36" × 23" or more. The note is on the sheet, in grey, and in the report: no line in a message, no close-up. In 303 programs 78 of the 83 WARNINGs are such notes. What stays a WARNING: less than 80% is left (60% and 79% in two of them), or nothing worth saving (three).
- **One finding per left-over** (Task 73, 2026-12-22; the shop: "it has so many noise and fake warnings"): at its highest level, for the step that spoils most of it, the others named: "Left-over 139 1/2" × 46 1/2": step 2 cuts 28 5/8" through it (step 4 runs 1 5/8" into it too)." The report has each step's own words. In 303 programs that makes 95 findings of 228.
- The cuts still leave a left-over of the same size → no finding (an INFO says so).
- Otherwise INFO: the size of the left-over, or "nothing of 36\" × 23\" or more".

**A7. No open lines.**

- The shop: "sometime [the templater] leave sone lines disconnected - and [the CNC programmer] can miss it too so agent must be sure that all line are connected and there are not interruptions."
- A line or arc on the piece layers whose end meets no other end within 0.002" → WARNING, with the place and the gap. An end that stops on the middle of another line is a WARNING too.
- The other half of this check is S6: every outline is cut all the way round.
- The strokes of a word are no lines of an outline (Task 73: "Every word he wrote", above).

**A12. Miters: every 45° cut named, and the templater's purple edges** (Task 53, 2026-12-16; the shop: "I need agent to distinguis cuts under 45 degree either it is miter or waterfalls ... In the report nothing says that it is 45 degree").

- **One INFO line per mitered piece, in every message:** "Miters: A's right edge, 45 1/16", step 1 (45.5°). A (36 7/8" × 31 9/16") is a waterfall or panel." Which edge: the program's tilted step, along that side of the piece as it lies on the table.
- **What it is for:** the templater's template it is (its name says waterfall; he drew the edge purple), else its shape: narrower than 8", mitered along its long side: a mitered edge strip; mitered on every side: mitered all round (to its miters); 12" or more each way, no longer than 48", one mitered edge: a waterfall or panel; 18" or deeper, mitered at an end: the counter's end of a miter joint.
- **Against the templater's drawing** (a piece found in his template): a 45° cut along an edge he did not draw purple → CRITICAL (that edge cannot be made square again); a purple edge the program cuts square, with no tilted cut along it → WARNING (it can still be mitered). A rectangle can lie more ways than one in his template: a finding stands only when every way gives it. So on a strip that fits both ways round (a miter), a 45° cut along the wrong long edge is not caught (turned round, that edge is the purple one); two mitered long edges where he drew one are.
- **What he drew hanging from a top is called so** (2026-12-24, version 0.24; the shop: "purple line is mitered edge. So it is always 2 sides"). The template check matches every purple edge with the one it is joined to and names what hangs there a miter or a waterfall (rule R10 of its rulebook). The job block, the checklists and the message say it: "waterfall 53 3/4" × 36 1/2"", "miter 135 1/4" × 14 15/16"" (one with a deeper part), where they said "top"; a plain strip with a purple edge was told apart before. Both are the second part of the job (A13), and an island's miter is no stone splash behind a sink. What was cut before is found again: the record of the job keeps a piece under the word it had. **"Miter", never "apron"** (the same day, version 0.25; the shop: "dont call it apron. Just Miter"): in the job block, the checklists, the pictures and the messages, in what an older record says of a piece left for later, and in the AI's answers. An apron-front sink is a kind of sink and keeps its name.
- **The CNC programmer's marks** (Task 65, 2026-12-17; "The layout", above). One more INFO line for the program, in every message, names every edge he marked, on the pieces it cuts and on the outlines it does not: "Miter marks · The CNC programmer marked 16 edges "Miter": A all 4 edges; D its left, top and right edges; …"; "… marked 4 edges "XMiter": the 18 1/2" × 61 1/8" outline (not cut here) all 4 edges."
  - **A marked edge cut straight is a WARNING** (Task 73, 2026-12-22; a CHECK before, so it never reached WhatsApp), one per piece: "B's top edge, 48", is marked "Miter", but step 14 cuts it straight, at 90°. The edge it joins is mitered (the job's other program, step 5)." An edge is cut straight when cuts with the tool upright make half of it or more and tilted cuts (the blade, or the waterjet at an angle) less than half. An edge no cut makes is S6's, not this.
  - In 290 programs: 112 marks in 21 programs, every one tied to an edge; two CHECKs (a panel marked "XMiter" on all four edges and mitered on one; a miter strip's end marked "Miter" that the waterjet cuts upright). In 303 programs, with the words read since Task 73: three WARNINGs: that panel, that strip's end (*Job Z*) and *Job Y*'s waterfall leg.
- **Mitered edges, seams, and who joins whom** (Task 73, 2026-12-22; the shop, on two red lines beside each other: "It is the cut under 45 degree. ... It is island with damn waterfall and thickness of the stone is 1.25"").
  - **A mitered edge** has a tilted cut along it (the blade, or the waterjet at an angle), or the CAM's drawn miter, or his word. All of them get the purple edge and "Miter 45.5°"; "Miter" alone when no cut there is tilted. **A seam edge** has his word "Seam".
  - **Two edges are one joint** when both are mitered, or both are seams, and their lengths agree within 1/4": first in this program, then in the other programs of the same job. With two possible partners none is named. A program is of the same job when its name has the same words and it was sent within 45 days. A joint with a piece of another program is named from 12" on, and never with a second copy of the same piece.
  - **What a piece is:** as above, and one more: a piece 30" to 44" across the joint, joined to a top by a miter, is a waterfall leg. A top with a leg and X on both long sides is an island with a waterfall.
  - **"What this is":** five short lines at most, at the head of the sheet's findings, in the report, and one of them in the message: "Island with a waterfall, 1 1/4" stone. A: the top, 89 7/8" × 48", sink cut-out. B: the waterfall leg at A's right end, 36 1/2" × 48". A | B: mitered seam, 48" (steps 4 and 3)."
- **Two thicknesses in one joint** (Task 74, 2026-12-22; the shop, asked whether two mitered pieces that meet and are programmed for different stone need a warning: "Yes, a warning"). Two mitered edges that are one joint, in this program or with another program of the job, and the two are set for thicknesses more than 1/16" apart → WARNING, in the program that is checked, against the newest save of the other one: "A's left edge (step 4) joins B of Kitchen_2. This program is set for 1 3/8" stone, Kitchen_2 for 1 1/4". A 45° cut lands about 1/8" off when the thickness is 1/8" off."
  - Why: the line of a tilted cut on the top face moves by the difference × tan 45.5°.
  - The thickness is the tilted cut's own, else the program's. A program that gives none is not compared.
- **Sizes:** what a mitered piece is for is judged on its own size, its box turned with it when it lies a little off the slab's axes (`own_size`, up to `TURNED_MAX`, 5°), and since Task 56 the words give that size too, as every line of the report does.

**A13. The job's memory: what was cut, and what is still to cut** (Task 54, 2026-12-16; the shop: "I need agent to keep some kind of memory of what is cutted for the job what will be cutted"; "wherever the job is done in 2 parts (first counters and then backsplashes) then we cut it in 2 steps. First counters always, Then backsplashes. ... Another scenario is when we do waterfalls"; "Regarding pieces that are not cut they were just a part of layout so no any notes at all should be given").

- **Each outline this program does not cut is one of four** (`checks.later`, `r.later`):
  - **cut before:** an earlier program on this slab cut it (A11's `gone`);
  - **still to cut:** a note of the CNC programmer's inside it says later ("BCK Later"); or an earlier program left it for later; or it is the second part of the job while this program cuts the first. The second part is a splash (a strip up to 8" deep, a tall splash, a piece of the templater's splash template) or a waterfall (its template's name, or a piece this program miters as a waterfall or panel); the first part is a counter (a top of his template, or 18" deep or more). Anything else is still to cut too: the safe side;
  - **taken as cut before:** a counter while this program cuts only the second part ("First counters always"). It is not proven, and the record says so;
  - **from another slab** (Task 74, 2026-12-22): the CNC programmer wrote inside it that the piece comes from another one ("This BCK from" with "the blue slab" under it). The shop, asked whether cuts may run into its place: "Yes, that stone is free". So no C1, no C2, no A3 for that outline, and no A4 for the stone in it. The sheet keeps its dashed outline, "from another slab" with its size, and his words; the message says "its place on this slab is free". "From this slab" and "from the same slab" free nothing. A piece an earlier program left for later and that now comes from another slab is no longer waited for.
- **What the message says:** nothing about an outline with no cuts. A blade slot into stone still to cut is a C1 CRITICAL; into stone cut before or taken as cut before, an INFO the record keeps. The left-over (A4) leaves out every outline with no cuts, as before.
- **The record** keeps, by slab, what this program left still to cut (`later`: each outline's box, area, size, why, and the program that first left it), what it took as cut before (`assumed`), its slab ID (`slab`) and since Task 78 the slab's box (`slab_box`: how big it is, and where its middle lies); the inbox keeps them in the PC's cut index.
- **A later program** that cuts stone left for later (the same outline at the same place, as A11 matches, or turned with its slab, Task 78): one INFO line per program that left it, which the chat shows with a tick: "✓ Cuts the 4 pieces left for later on Dec 3 ("…"): 56" × 16", 12" × 40" twice, 32" × 4"." One that lays a piece over such stone and does not cut that outline: WARNING, "Piece A lies over the 56" × 16" piece left for later on Dec 3 ("…"). Was the plan changed?", only for a program shown to be on this slab (one of its outlines is in this layout, or the same slab ID). A piece the operator takes off the table mid-program is not known to the check (the shop: rare).
- **The orchestrator's record tool** `still_to_cut(program)` answers what is still to cut on that program's slab and in its job.

**A11. A piece over stone already cut out** (Task 49, 2026-12-15).

- The shop's case: a program for splashes showed, in its layout, the two outlines an earlier program had cut from the same slab five days before. The check read them as outlines with no cuts and a slot into one of them as stone kept for later.
- An earlier program is on this slab when one of its cut outlines is one of this layout's outlines (stone already cut, above; on a slab that was turned since it takes two, Task 78, and its stone is missing where it lies now). A piece of this program that lies over any outline that program cut, by more than the blade's width (0.135"), is cut from stone that is no longer there → CRITICAL: "Piece A lies over stone cut out on Dec 10 in "Job A slab": 64 sq in of it is missing."
- A piece that covers nearly the same stone as a piece that program cut (85% of the larger of the two) is that piece programmed again at the same place (a strip made 2" shorter, say): it is taken, as T3 takes a program posted again, for one whose first cut was not made, and said in an INFO.

**A8. A piece laid too close to the edge of the slab.**

- The shop: "when [the CNC programmer] places piece need to be cut very close to the edge of the slab ... when we were cutting blade went off. it was passing to close to the edge of the slab." His OK to 1/4" and 1/2": 2026-12-12.
- Why the blade goes off: it is 0.135" thick and its centre runs 0.0675" outside the piece. With the piece closer than that to the slab's edge, the blade has stone on one side only and is pushed sideways.
- For every blade cut the check steps along it every 0.1" and counts the points where the nearest slab edge runs within 20° of the cut. A cut that leaves through the slab's edge at a steep angle is not counted.
- **Only where the blade cuts a piece's edge** (Task 70, 2026-12-18; the shop, on two WARNINGs of *Job V*: "the blade is already not cutting the piece B. So the blade leave piece B and we dont carry if it is too close to slab edge ... Blade already left the actual piece and from that point we dont care if it is too close to slab outer edge"). A point counts only when a piece's edge lies along the slot there (within 1/16" of the slot's side). The stretch of a cut that runs on through the waste to the slab's edge counts for nothing, however close to the edge it runs. The distance is measured along the piece: from the piece's edge to the slab's edge, where the blade cuts it.

| The piece's edge to the slab's edge, where the blade cuts it, along 3" or more | Verdict |
|---|---|
| under 1/4" | CRITICAL |
| under 3/8" (1/2" until Task 70; the shop, 2026-12-18) | WARNING |
| 3/8" or more | ok |

- The message names the step, the piece and which of its edges, the distance along the piece, and how far: "Step 3 cuts B's right edge 13/32" from the slab's edge, along 6", with 1/4" of stone outside the blade there. Limit 3/8"." A CRITICAL adds for how many inches part of the blade is off the slab. Its picture measures the same distance, from the piece's edge to the slab's edge.
- In the study of every program (Task 70): two WARNINGs of *Job V* went (the closest edge of B is 13/32" from the slab's edge, and the blade was near the edge only past B, in the waste).
- A slab outline drawn by hand (9 points or fewer, its size on a 1/4" grid) adds a NOTE: the real edge may be closer still.
- No slab outline in the layout → INFO: cannot be checked.

## The link to the templater's drawings

Three of the shop's checks need to know what the templater drew: where the cabinet and the wall are, which black outlines are tall splashes, which edges are polished. File names do not link a program to a template: one program can hold pieces of two customers, and two programs with the same words in their names can hold different areas. The shapes do: the CNC programmer lays out the templater's geometry as it is, so each of his pieces fits one of the templater's pieces to a thousandth of an inch.

- **What the check is given:** the facts of every stored template. The template checker writes them in its own run (the `facts` block of its data): each piece with its outline as drawn and the colour of every edge, every corner with its radius and whether rule R6 asks for a radius there, every cut-out and what it is, the sink cabinets with their lines, the closed black outlines. The CNC check reads those facts and never the template's file, and no rule of the template check is written a second time.
- **A match:** the same area within 1%, then a rigid fit of the outer outline: a turn and a shift. The fit is the mean distance between the two outlines; within 0.01" it is a match. On the samples every match is within 0.001".
- **Cut-outs are no part of the fit.** The CNC programmer adds sinks the templater left out, and a radius where the templater drew a square corner.
- **Two pieces of one drawing with the same outline** (Task 71, 2026-12-21), an island cut in half by a seam, say: their cut-outs say which is which, before the fit does. The CNC programmer adds half the blade to a part at a seam, so sometimes only the wrong half still fits. Then nothing is claimed of its cut-outs (A10 INFO); before, the sink of the one half was "not in the drawing".
- **A top cut at the templater's seams** (Task 58, 2026-12-16; the shop: "I know there must be 2 slabs and more pieces to cut").
  - The template checker writes the seams he drew across a top into its facts.
  - The CNC check splits the top there, and each part is a template piece of its own: "top 119 7/16" × 110 3/4" (part 1 of 3, at the seams)".
    - Each seam is carried on across the top to its edges, so a seam that stops 11/16" short of an edge still splits the top.
    - A cut-out a seam runs through (a cooktop opening) becomes a notch in the parts on both sides, as the CNC programmer cuts them.
  - **Where a seam runs through a sink cabinet with no cut-out drawn,** the shop adds the sink cut-out at the seam, half in each part. A part then fits a piece that has the part's stone less what lies inside that cabinet:
    - no stone of the piece outside the part (1 sq in at most);
    - nothing missing outside the cabinet;
    - the rest of the outline within 0.01".
  - A part keeps what of the top lies on it: the edges of its outline with their colours, the corners, and the cut-outs and sink cabinets whole inside it. One a seam runs through belongs to neither part.
  - A seamed top counts as programmed when all its parts are, in one program or several.
- **Flipped (T2, CRITICAL):** a piece that fits only as a mirror image was turned over in the layout. It would be cut with its polished face down.
- **An outline that fits in more than one way** (a true rectangle fits turned half round, and mirrored):
  - of the ways that fit equally well by the mean, the ones with the least of the largest distance are kept. One rounded corner hardly moves the mean; it moves the largest distance by 0.1".
  - then the cut-outs decide: the way in which the templater's cut-outs land exactly on the layout's, else roughly, else the way that puts a cut-out the CNC programmer added inside a sink cabinet the templater drew. Cut-outs that agree only in a mirrored fit: flipped.
  - when nothing settles it, every way is kept. A check then works out its answer for each way: the same answer every way is reported; different answers are not judged, and the report says why (T1, INFO).
- **Plain strips** (a rectangle up to 8" wide) fit any strip of their size. A strip is linked only to a template that another piece of the same program is linked to, or whose customer's name is in the program's name. Otherwise it stays unlinked.
- **Black outlines** are matched the same way, as their own class: a shape of the layout that fits one of the templater's closed black outlines is that outline.
- **Several templates fit** (a corrected template, or two templates with a piece in common): the one another piece of this program matched, then the newest. The others are named ("also fits …").
- **One template piece twice in one program** (T1, CHECK): a spare, or laid out by mistake?
- **A program taken by its name** (T4, CHECK): the service checks only the jobs whose templates the templater emailed to the shop (below). A program whose file name holds such a customer's name, and of which no outline fits a template, is still that customer's job: a piece split at a seam or changed no longer fits the drawing. The report says: "No piece of this program fits the templater's drawing exactly. It is taken as the shop's job by its name (customer …)." The checks against the template did not run on it, and the CHECK says so.
- **No template fits:** "no template of this shape is stored". The checks below then say "not judged" for that piece, as INFO. Nothing is guessed.
- **The report** names, for each outline of the layout, the template, the piece, the turn in degrees, flipped or not, and the fit.

### The checks against the templater's drawing

**A1. The sink cut-out against the cabinet and the back wall.**

- The shop: "agent needs to give a warning when after [the CNC programmer] programs sink and there is less then 2" between the start cut out to the cabinet panel." And: "It is applicable to kitchen. But let`s go down from 6" to 5.5" For the vanity it should give warning if it is less than 5" from the back wall to start cut out."

- **Since 2026-12-26 (version 0.26) the numbers are the template check's of the same day,** R3f and R3w. The shop: "if the distance between the panel and start sink cut out is less than 2 1/8" then it may not enough space for installers to install anchors. It is applicable to undermound sinks with lips 1". If the sink is still undermount but sitting on the base then 1 1/8" disrtance is good as installers dont need extra 1" for anchors installation. Also this rule is not applicable to farmhouse sink"; to the wall: "Adjust", with 5 1/2", 4 3/4" and 5"; and from the templater's black line: "if there is no black line then obviously agent will need to measure from red line". The numbers as they are written, to 1/16", decide, in both checks.
- From 2026-12-14 to then the back wall followed the template check's rule R3w (the shop: "The minimum distance between undermount start of sink cutout from the back to the finished wall ... is 5 3/4"", so that 4 1/2" is left for the faucet in front of a stone splash; tile is 3/8" thick; "Keep 5" for the vanity"; when nothing says what goes on the wall, a stone splash is assumed and said).

| Room | Cut-out to a cabinet panel | Cut-out to the finished back wall |
|---|---|---|
| Kitchen | under the stone over the sink + its lip + 1" for the anchors, **2 1/8"** with a 1" lip → CRITICAL; on its base without the 1", **1 1/8"** → CRITICAL | under **5 1/2"** with a stone splash or when not known, under **4 3/4"** with tile → WARNING |
| Vanity | reported, not judged (the shop has not said) | under 5" → WARNING, whatever is on the wall |

- **The room for the sink's anchors** (Task 52, 2026-12-16; the numbers since 2026-12-26). The shop: "agent must assume it is regular sink lip 1"". What the cut-out needs to the nearer panel: the stone over the sink (as the templater drew it, else 1/8"), the sink's lip (as he wrote it, or an outline drawn round the cut-out, which is the rim itself; else 1") and 1" for the anchors. Less → CRITICAL, with the sum: "Sink A1 is 1 7/16" from the right panel of the sink cabinet: it needs 2 1/8": 1/8" reveal + 1" lip (both assumed) + 1" for the anchors. The templater gave no lip, so the usual 1" is taken: the lip ends 9/32" from the panel. If it sits on its base, 1 1/8" is enough. Check the sink and the cabinet before cutting." Left and right are seen from the cabinet's front. The separate warning under 2" is gone: 2 1/8" is more, and on its base a sink needs less. (Before: 1/4" of stone when none was drawn, and 3/4" for the anchors.)
  - **What it counts, it says** (2026-12-26, version 0.27), in the template check's own words. The shop, to a zoomed photo of the template check: "the truth is that countertop overhangs 1/8 from where the sink lip start. [...] state that he assuemd the reveal is 1/8 and based on that he made all the calculations. Overall agent must keep that in mind always as well as CNC checker". The numbers had the reveal in them already; the message did not say so. A lip the templater gave: "1/8" reveal (assumed) + 3/4" lip"; a reveal he drew has no "(assumed)"; an outline round the cut-out: "7/8" to the sink's outline". The close-up: `1 7/16" to the panel: 1/8" reveal + 1" lip, 9/32" for the anchors (need 1")`. No level and no number changed.
  - **Where the lip comes from:** the template's facts, which have what the templater wrote in his email or on the drawing; and, since 0.27, what he writes later in the same thread (`POST /templates/note`, once the shop has switched its workflow on). A program that comes after that is checked with it: with "1 1/8, on its base" a sink 1 7/16" from its panel is fine. One that was posted before is not checked and not posted again.
  - **How the sink is held** comes from the template's facts (`held`, `held_how`): the templater's words, or the form in the shop's CRM for a farmhouse sink. On its base it needs no anchors; a farmhouse sink is not judged against the panels. Facts of before 2026-12-26 say nothing of it: then the text names both numbers.
  - **For every sink of a kitchen,** also one of the shop's own: here the cut-out is the CNC programmer's.
- **What is on the wall:** a stone splash when the template's drawing or email says so (its facts' `wall`), when the template has splash pieces or the tall splash to come, or when this program cuts splash strips that are in no template (strips cut for that top). Tile when the template's drawing or email says tile and no stone splash is known. Then, when the template says nothing, the job's backsplash in Moraware (Task 52): the CNC inbox asks the shop's CRM, read only, for a template that keeps no Moraware answer of its own (tile is tile; 4", 6", full height or tall is stone; empty is not known), and the line says so ("tile, from Moraware"). Since Task 67 (2026-12-17) the job is asked for by the day the template came, and a job that is not sure (the CRM has no template date for it near that day) gives nothing: "nothing says what goes on the wall (the Moraware job is not sure)". Otherwise not known, or Moraware not reached: a stone splash is assumed, and said.
- **Bare studs:** the wall is where the templater drew it (2026-12-15: he always allows the 1/2" of the sheetrock). What the job reader saw (bare studs behind a sink in the template's photos, kept with the template as `site`) no longer moves it; the template check asks him to confirm, once per email. From 2026-12-14 to 2026-12-15 the finished wall was taken 1/2" closer here.

- **Which cut-outs:** every sink cut-out of the program. One the templater drew polished (green) is a sink. One the CNC programmer added inside a sink cabinet the templater drew is a sink. One the templater drew red is a cooktop, a drop-in sink or an outlet, as the template checker says: not checked here.
- **The room** is the template's job type (kitchen, vanity). With no such type, a piece up to 23" deep is judged as a vanity, a deeper one as a kitchen, and the report says so.
- **How it measures:** the templater's piece is laid on the piece of the layout, and the cut-out is measured inside the templater's drawing: to the two side panels of the sink cabinet as drawn, to the finished wall behind the sink (the templater's black line where the template's facts have it, `wall_lines`, up to 1 1/2" behind the red edge and behind at least half of the cut-out; else the red edge), to the polished edge in front of it. The closest point counts. When the wall is not parallel to the cut-out, both ends of the cut-out's back edge are given ("5 3/8" to 5 1/2"").
- **Reported every time, as INFO:** the distances, the limit with what is on the wall, the cabinet's width between the panels, and the distance to the front edge. The lines say what is left for the faucet in front of what is on the wall.
- **No red edge behind the sink** (an island): the back is not judged. No cabinet drawn round the sink: the panels are not judged.
- **A cut-out the templater drew that is missing in the layout, and one the CNC programmer added outside every sink cabinet:** A10's since 2026-12-15 (below), as WARNINGs. A sink cabinet with no cut-out in the layout is said as INFO.
- Why: the installers need room between the panel and the sink's lip, and the faucet and its handle need room behind the sink.

**A10. The cut-outs as the templater drew them, and his notes about them** (Task 46, 2026-12-15). Since Task 63 (2026-12-16) his round holes count as drawn cut-outs: *Job T*'s niche has four of 1 3/8", drawn as circles, which the program cuts as drawn; before, A10 took them for cut-outs he had not drawn. A round hole is never judged as a sink (A1).

- The shop: "He mentioned that one outlet must be omitted on the far left. So it mean both agents needs to communicate it and when [the CNC programmer] sends file we need to see clearly that outlet is removed in cutting file." On that job the shop settled it: the templater had left the box he framed in a photo out of the drawing on purpose, so the program had nothing to leave out.
- **His notes:** the template check's job reader lists each instruction of the templater's about a cut-out, from his email and the photos: a drawn cut-out not to cut, a box left out of the drawing on purpose, one to move (one to cut that is not drawn, and any note it cannot tie to a drawn cut-out, becomes a question to him). The code keeps a note only with his own words from the email; the job record keeps the notes with the template, and the CNC check reads them with its facts.
- **For every piece of the program found in a template,** each cut-out he drew, numbered per kind left to right as he drew it ("outlet 3"):
  - cut, the same size and in the same place within 1/16" → as drawn (a sink: cut; A1 judges it against its cabinet and the wall);
  - not cut, or not in the layout → WARNING: "He drew outlet 3 (4 5/16" × 4", centre 92 1/4" from the left end) on piece A; the program has no cut-out there: will it be cut on site?";
  - cut more than 1/16" from where he drew it, or another size → WARNING;
  - one he said not to cut: not cut → as he wrote; cut → CRITICAL, with his words;
  - one he said to move, cut where it is drawn → WARNING, with his words.
- **A cut-out the program cuts that he did not draw** (outside every sink cabinet) → WARNING; CHECK when he wrote to move one; CRITICAL when he left a box out of the drawing on purpose (below), with his words.
- **A box he left out of the drawing on purpose covers his whole email** (Task 50, 2026-12-15; the shop: "yes", to "a box left out of the drawing is not drawn, so the AI should not have to guess which piece it is on"). The note is kept on every template of that email with no piece, and covers every piece of the program found in one of them: a cut-out he did not draw on any of them → CRITICAL: "Cut-out A7 (2 1/2" × 4") on piece A is not in the templater's drawing, and the templater left a box out of the drawing on purpose: "Ignored red outlet in the drawing." Don't cut it until the templater says so." (his words give no place, so any added cut-out may be that box). A note of that kind kept before with a piece is read the same way.
- **One line per program for such a note (INFO), first:** "The templater left one box out of the drawing on purpose ("Ignored red outlet in the drawing."): nothing added on A, B or C." (or "cut-out A7 added on A, nothing added on B or C").
- **One line per piece (INFO):** "Outlets on piece A (full-height splash 110 3/16" × 40 3/4"): 4 of 4 as the templater drew them, nothing added." Every message about the program carries the program's line and the line of each piece with his notes or covered by a note of the whole email, also when the program is clean, marked ✓ or ✗, and the pieces' pictures come first: the piece with each cut-out marked ✓ or ✗ (the program's line has none).

**A6. Tall splashes must not be cut together with the counters.**

- The shop: "Tall splashes may be in the lay out for visual but agent must actually check if tall splashes ace gonna be cut together with counter or not."
- **A tall splash is** a shape with the label "For Layout Only", or a shape that fits one of the templater's closed black outlines. (The template checker reads one kind of black outline as a knee wall, not a tall splash; the report then calls it that. It is not stone to cut either way.)
- **It is cut by this program** when it is cut free, or when a cut runs along it that runs along no piece being cut: a cut of its own, not its neighbour's.
- Cut, in a program that cuts any other piece → WARNING: "tall splash … is cut together with the counters". Cut by a program that cuts nothing else → INFO. Not cut → INFO: "tall splash … is in the layout and is not cut".
- An outline with no cuts, no label and no template stays the S7 CHECK.

**A9. A radius on every exposed corner.**

- The shop: "another thing which [the CNC programmer] can miss - radiuses on exposed sides ( green lines from [the templater's] dxf). So agent must pass info to new agent where are exposed sides and when [the CNC programmer] sends files to CNC we must be sure that he added radiuses where [the templater] missed it."
- **The corners that need one are R6's,** read from the template's facts: an outside corner between two polished edges; any inside corner on a top unless both edges are red; every corner of a polished sink cut-out. A sink the CNC programmer added inside a sink cabinet counts as polished.
- **Never asked:** where a polished edge meets a wall or an appliance edge, between two red edges, on a red cut-out, on a splash strip, on a full-height splash, on a fireplace piece. For such a piece one INFO line says why its corners were not checked.
- **The verdict,** with the corner found in the layout through the fit and its radius read from the arc drawn there:
  - an arc of 1/32" or more (R6's own figure) → ok. Where the templater drew that corner square: "added by the CNC programmer".
  - square in the layout → WARNING, saying which: the templater drew a radius and it is gone, or the templater drew it square and none was added.
  - the corner is not there in the layout (the outline differs at that place) → CHECK.
- Only the presence of a radius is checked, as in R6. No smallest size.
- **Where no drawing stands behind a piece, the CNC programmer's marks say which corners those are** (Task 74, 2026-12-22; the shop: "if the corner is squared and lines are green (exposed) then radiuses are must - it cant be squared - the question is cnc checker smart enough to understand where is the wall and where are exposed sides if there are no initial dxf files with right colors"). X is the templater's green, # his yellow, no mark his red. The rule: "square corners stay square if 2 red lines are connecting, or 2 yellow line, But if 2 green lines a connecting radius must be programmed".

  | The two edges | A square corner (no arc of 1/32" or more) |
  |---|---|
  | X and X, an outside corner or an inside one | WARNING |
  | no mark and no mark; # and # | nothing |
  | X and no mark; X and # | nothing (R6: a wall or an appliance) |
  | Seam or Miter with anything | nothing |

  - **How well the marks say it,** measured with the rule's own code on the 46 programs that have both the marks and the templater's drawing: of his 118 corners between two green edges they find 110, and of the 118 corners they call exposed 110 are green and green in his drawing. In 303 programs: 236 square corners between two exposed edges, in 79 of them.
  - **Not looked at,** as in R6: a splash (a strip up to 6 1/2" wide, or a program whose name or a piece whose note says backsplash, BCK, splash or full height), a fireplace piece (fireplace, FP, hearth, surround, mantel, firebox), a waterfall leg.
  - An edge with both an X and a # counts as one next to an appliance. A mark written at an angle to its edge belongs to the rounded corner beside it.
  - **One finding per program,** the piece with the most first: "8 exposed corners are square and need a radius: A (4), C (3), B (1)." What is square in another manager's drawing goes into the same line. On the sheet each corner has the small "square" label, and the finding has one close-up.
  - A top with no X at all: one INFO line, "no X marks: corners not checked".
  - A radius made by hand after the saw does not count: it must be programmed, by the templater or by the CNC programmer.
- **R6 has one source.** A test runs on every made-up drawing, and the replay on every stored template: the corners the facts name as needing a radius and drawn square are exactly the corners R6 warns about.

### A program with no template of the templater's

Task 71, 2026-12-21; the shop: "agent does not have initial template files and maybe moraware job will be hard to find but still I want all jobs to be analyzed to the best of agent knowledge using all possible resources". Another manager's program gets every check of the program alone, as always. What a drawing would say comes from elsewhere, or is said to be missing:

- **Another templater's drawing** that reached the shop, or a DXF among the job's files in Moraware, is used as the templater's own are: the link, the sink, the corners, the cut-outs. A drawing made with another template program names what each edge is by its layer (`RED_UNFINISHED`, `GREEN_EASED`, `ORANGE_FLAT_POLISHED`, `ORCHID_MITER`, `GRAY_SEAM` …) and is read in the shop's legend (`checker/legend.py`; its walls and dimensions are left out, that program draws both with the same lines). On a real splash program five pieces of five were found in such a drawing, three of them at its seams, within 0.0002". A9 asks for a radius at his exposed corners too, in one line per piece for the corners he drew square himself (he draws a radius where he wants one); a radius he drew that is gone in the program is a line of its own.
- **The forms of the job in Moraware** (given to the check with `--known`) say what goes on the wall and what the faucet is. Two checks need them, and run only for such a program:

| Rule | What | Level |
|---|---|---|
| M1 | **The stone behind a sink.** No drawing says on which side of a top the wall is, so the deeper side of an undermount sink's cut-out is taken as the back. When even that side has less than A1 asks for (a kitchen: 5 1/2" with a stone splash or 4 3/4" with tile, by the form's Backsplash, a stone splash when it says nothing; a vanity: 5"), no way round has enough. Not for a cooktop's cut-out (19" deep or more; 18" with square corners), a drop-in, or a piece whose wall a drawing gives (A1) | WARNING; else INFO |
| M2 | **Three faucet holes in a row** (1" to 2" across, evenly spaced, within 6" of a sink) against the form's Faucet info: another spread than it gives (8" or 4", by more than 1/2"), or a row of three where it says a single one | WARNING; the same spread: INFO |

- **What could not be checked is said, with why:** "sink fit (no cabinet size)", "sizes (no template)", "corners (no X marks)", "the pieces and the slab (no layout came with the program)". The data has it for every program (`not_checked`); the report's text only for one checked this way. In WhatsApp it is one short line (Task 74): "No template: sizes and sink fit not checked".
- On 300 programs M1 speaks on 11 of 182 sinks and M2 on none.

### One area, several programs

- The shop: "[The templater] always sends a dxf with a all files for one area but [the CNC programmer] very often has to send 2 or more files for the same area as all pieces simply dont fit on one slab so agent must understand that it may take separatr few files from [the CNC programmer] to cut all pieces that are in [the templater's] initial dxf."
- **The checklist of an area** is every piece of one template and the program that cuts it:

| A piece is | It is shown as |
|---|---|
| cut in one program | done, with the program's name and the time it was sent |
| in no program yet | "not programmed yet": a status, never a warning (the shop has not said when, if ever, it should become one) |
| cut in two different programs | WARNING on the later one (T3): "piece … was already cut in program …" |
| in a program sent again under its own name | the later one takes the earlier one's place |
| in a program under another name, in the same place on the slab | the same layout posted again: INFO, not a second cut |

- **With each program the report says where each of its areas stands** (T3, INFO), for example: "kitchen: this program cuts 2 of the 4 tops. 1 was cut in "…". 1 is not programmed yet."
- **The logic takes "what has been cut so far" as its input:** the records of the programs checked before, one per program, written by the check itself (the `record` block of its data). A piece is known in them by its template's name and its shape, not by its number in one file, so a corrected template keeps the pieces that did not change.
- **The job block** (Task 58, 2026-12-16; the shop: "Absolutely no info. And I know there must be 2 slabs and more pieces to cut."). Every message of a program linked to the templater's templates says what the program means for his whole email. That covers every drawing of the email, also one with no piece in this program:
  - "the templater's email of Sep 19 (Job A - part 1): 4 tops."
  - "✓ Cut here: A kitchen bar 87 11/16" × 15"; B kitchen 39 3/16" × 25 3/4"."
  - "In _4 (slab 1234567, Dec 16 10:07): kitchen L-top 119 7/16" × 110 3/4" (in 3 pieces); wet bar 70 3/16" × 26"." For a program sent before this one: "Programmed before in _2 (…): …".
  - "Still to program: …", or "Every top of the templater's email is now in a program."
  - "Programs for this job so far: _2 (slab 1234560, this one), _4 (slab 1234567, Dec 16 10:07)."

  The rules:
  - **The job's programs:** those that hold pieces of the email, before or after this one, or whose name names its customer. Each is shown by what tells it apart from the others ("_2", "_4"), its slab ID and when it was sent.
  - **A piece's name:** the drawing's area, the top's shape when that tells it (an L-top: one inside corner between two edges 6" long or more), and the templater's size.
  - **The service gives the check every drawing of the email:** the templates that share the email of a template the layout's outlines pick.
  - **The block takes the place of the per-template lines (T3) in the message;** the report keeps them.

## Whose job a program is

- The shop (2026-12-13): "as for a new agent will process only that files (jobs), that are sent to my email from [the templater]. Because there also other managers and [the CNC programmer] sends [the operator] many jobs and not all of them are mine so those which are not sent by [the templater] to me should be skipped as for now."
- **A template counts** when it came in an email the templater sent the shop.
- **A program is the shop's** by shape (an outline of its layout fits a template that counts) or by name (its file name holds the customer's name of such a template of the last 90 days: the words in the same order, next to each other).
- **The customer's name in Moraware counts too** (Task 63, 2026-12-16). The templater writes a customer as he likes ("jane r"); the CNC programmer may name the file with the name the CRM has ("Jane Roesmith"). A template whose email the service matched to one job in Moraware keeps that name, and a file name that holds every word of it, in any order, names the shop's customer. *Job T*'s program was skipped for this, and for its remnant (above).
- **Two jobs on one slab,** one of them the shop's: the whole program is checked. It is one slab and one cut.
- **Every other program is skipped:** no report is posted, no checklist changes; the reason is kept with the program.
- **A template that comes in later** makes the service look again at the programs it skipped in the last 30 days.
- "As for now": the service has a switch (`CNC_SCOPE`) that checks every program again without new code.
- **WhatsApp gets every manager's programs** (Task 71, 2026-12-21; the shop: "I want all the files from CNC checker to send to our newly created whatsapp group"). Telegram stays with the shop's own. Such a program is checked with all that can be found of its job ("A program with no template of the templater's", above), and what is posted is the same: a report with a CRITICAL or a WARNING, and "clean now". Only what arrives after the switch; at most 20 reports an hour.
- The command itself checks whatever it is given. Whose job a program is belongs to the service: see ARCHITECTURE.md, "Whose job a program is".

## The message

Task 58, 2026-12-16; the shop: "WHat the hell is this. Absolutely no info."

- **The headline says what happened,** never "nothing to look at":
  - "No problems in the cuts. Cuts 2 tops; 5 shapes kept for later."
  - With problems: "2 WARNINGs in the cuts. Cuts 2 tops (the L-top in 3 pieces) and 3 more pieces (69 1/2" × 4", 4" × 26", 4" × 25 1/2"); 1 shape kept for later."
  - It says "tops" when every piece of the templater's it cuts is a top, else "pieces"; the pieces of no drawing of his email follow, by their own size (six at most).
  - A seamed top with only some of its parts here: "Cuts 1 top (1 of the top's 2 pieces)."
- **The job block** (above), in every message of a program linked to the templater's templates, clean or not.
  - The same piece named twice is named once, counted: "2 × kitchen miter 40 9/16" × 2 7/8"".
  - A seamed top whose parts are in different programs says which part is where: "A kitchen 96" × 25 1/2", part 1 of 2 (at the templater's seams)"; "Still to program: kitchen 96" × 25 1/2", part 2 of 2".
- **One plain line for the shapes this program does not cut,** by Task 54's class, with their sizes:
  - "Kept for later on this slab: 5 shapes (119 9/16" × 40 1/4", …); no cut runs into them."
  - If a slot runs into one: "a slot runs into one: see above" (that is a C1 CRITICAL; since Task 65 a C1 WARNING when the shape is marked "Layout Only" or "Later").
  - "Taken as cut before on this slab: …".
  - "Already cut on Dec 10 (…): …".
  - **A hint for tall splashes:** splash-sized shapes on a job whose Moraware backsplash is Tall add "(the tall splashes? Moraware: backsplash Tall)". Splash-sized means none deeper than 48" and one 24" long or more.
  - **The shop's Q7 ("no any notes at all") now means** no warning or question about such shapes. This one fact line stays (the shop, 2026-12-16, 10:05).
- **The sheet names the pieces:**
  - each piece of the templater's drawings: "A · kitchen bar 87 11/16" × 15"";
  - each shape kept for later, with its size: "later · 19" × 15"".
  - Since Task 64 a name with no room inside its piece stands right above or below it, with no line; with no room there either, the piece keeps its letter and the name goes to the panel on the right ("E = niches 10 5/8" × 4"").
- **Purple and teal on the sheet** (Task 65; Task 73): a mitered edge has a purple band just inside it and "Miter 45.5°" along it, a seam edge a teal one and "Seam", on a piece this program cuts and on an outline it does not. His X and # are small and grey.
- **One line per cause in a message** (Task 73, 2026-12-22; the shop: "absolute noise and should be avoided for future"): more than three WARNINGs of one rule are one line, with their count and the worst place: "Pieces too close: 6 places, the worst A | B, 3/8" apart". Each CRITICAL keeps its own line. The sheet and the report show every place.
- **A program that was saved again** (Task 73). *Job Y* was saved twice within six minutes, the second time with the cuts of one more piece. That piece took the letter of another, and the same two problems were listed as "Fixed" and as "New".
  - A piece is known by its place and its size, never by its letter or its steps; a finding by its rule and its place or its piece.
  - The second line says what changed: "Saved again at 3:35 pm: cuts added for a 48" × 36 1/2" piece (steps 12 to 15, 17)". Then what is fixed, and "(new)" or "(still there)" on each line. When the check itself has a newer version since, "No longer found" stands for "Fixed".
  - A problem that grew is still there. A cut of *Job Y* was begun 4 1/2" further on, and its slot ran 8 13/16" into an outline kept for later, 4 5/16" before: that is "(still there)" with the new depth, not one problem fixed and another new.
  - A pause that was put in or taken out comes first in that line. In stone of another thickness, a cut that only stops a little earlier or later on its own line is the same cut (the slot past its end has another length there): *Job Y*'s other program, saved again the next morning for 1 3/8" stone in place of 1 1/4", differed in 14 of its 18 cuts, and three of them were really cut differently.
  - The sheet's header says "sent Dec 21, 3:35 pm · 2nd save".
  - No message waits for a next save: 6 of 212 programs were saved twice.
- **An arrow beside every step number** (Task 73; the shop, 2026-12-22: "So small arrows next to each cut number is a must"): the way the blade or the waterjet runs there, in the cut's colour. Number and arrow are one label and cover no line and no text.
  - It is tried in two sizes. Where a sheet would lose a number that has room without its arrow, all its numbers stand as before and small arrow heads lie on the cuts (7 of 302 sheets).
  - The label of a run under 4" may stand a little past its end.
  - On 302 sheets, 154 of about 8,200 numbers find no room; without arrows it was 197. The close-ups stay as they are.
- **The sheet's numbers** (Task 64, 2026-12-17; the shop: "this is way too oversaturated pic. You decided to outline each cut with arrows and now I cant see anything. Maybe number of cut can be close to actual cuts with smaller font"):
  - Each step's number is 70% of its old size and stands right beside its own cut: a blade cut's at its middle first, a waterjet run's next to the run.
  - A pierce has no number of its own: its dot shows it, and the run it starts has the number.
  - No number stands further than 1" (on the slab's scale) from its cut, none covers another number, a piece's name or a finding's mark, and none stands in a piece its step does not cut unless right beside the cut. A number with no such place is left to the report, and the key names it: "steps 30 and 36: no room beside the cut, see the report".
  - A cut-out's size goes inside it, else right beside it; same-size cut-outs in a row get one label, "B1–B4: 4 holes 1 3/8" × 1 3/8"" (outside their piece, level with the row, when the piece has no room).
  - The marks of the findings are placed last, so their arrows keep clear of every number. A corner's radius stays within 2" of its corner.

## Fractions

Task 59, 2026-12-16; the shop: "I dont want to fractions in 64. Better in 1/32."

- **Under 1",** to the nearest 1/32". **From 1",** to the nearest 1/16". No word or picture of the check has a 64th.
- **A value under 1/32"** reads "under 1/32"" with its decimal, always: "under 1/32" (0.0225)".
- **A measured value beside its limit gets its decimal** when its fraction would read as the limit itself, or past it: "1/2" (0.492)" against a 1/2" limit. So do the gap of A3, the stone outside the blade and the piece's distance to the slab's edge of A8, and the distances of A1 to the panels, the wall and the anchors.
- **The usual blade** is written as a decimal, "0.135" kerf": 1/32" cannot tell 0.135" from 1/8".
- **Where the two slots of A3 overlap,** the picture says what they need: "two slots need 0.27"".

## The pictures for the chat

**Since Task 79** (2026-12-24; the shop, 2026-12-23: "The only one thing I hate that both telegrams and test emails dont provide in the very beginning the general big photo with all the areas. … first I want to see general pics of the whole area (kitchen, etc) and then zoomed in if it is necessary"), a message comes in Telegram in this order:
1. **The whole slab as a big photo,** with the message's text as its caption; a text too long for a caption (1,024 characters) comes right after it.
   - It is made for the chat: the slab fills it. The pieces with their letters, every cut, what is left uncut, why a shape is not cut here, and a mark at every CRITICAL, WARNING and CHECK with a place.
   - The findings stand in the text, not beside the slab. Each line begins with the number of its mark: "! F1 Sink · …".
   - No step numbers: they stand on the full-size sheet. Nothing on it is smaller than 18 px as the chat shows it.
2. **Then one picture per CRITICAL and WARNING,** ten at most, CRITICAL first (Task 59, 2026-12-16; the shop: "all warnings separate pics zoomed in and lines highlighted even better for clarity"); past ten, the last caption says how many more are on the sheet.
   - Each picture is zoomed to its finding. The finding's own cuts are drawn bright, as wide as their slots, with big step numbers; everything else is thin and faded.
   - Each caption starts with the level and the number: "WARNING F2 · Pieces too close: …".
   - The labels are big enough to read on a phone; a long one with no room on one line goes on two.
   - **A piece not cut free in more than one place** gets one picture per place, its uncut stretch thick and bright, with its length.
   - **A blade slot (C1)** shows, since Task 65: a dot where the blade goes straight down ("blade goes down here") or comes straight up ("blade comes up here"); an arrow for the way the cut runs, as the CAM draws it, with the step's number; the slot on the top face drawn its reach both ways from the dot, the part behind a start labelled "slot reaches back 4 5/16"" (past an end: "slot reaches 4 5/16" past the end"); and the part in the piece in red, with how far it runs along its edge or into it. An outline marked "Layout Only" says so inside it. The window keeps on the slab, so a cut along the slab's edge leaves room for the words.
   - **An edge marked "Miter"** is purple on every close-up, just inside its outline, and the longest one in the picture says "marked "Miter"" where there is room.
   - **A strip left on an edge** (Task 64) gets one picture per strip, zoomed in so that the strip shows: the strip in orange, "1/16" strip left (0.055")"; the cut beside it at its real width, "step 28: waterjet along E"; the piece's edge, "C's left edge".
   - **Two pieces too close (A3) get two panels:**
     - above, the whole run: both pieces' facing edges along the close stretch, both passes with their step numbers, the stretch's length, the gap at its narrow and at its wide end;
     - below, a section across the gap at its narrow end, magnified: each piece's edge, each pass's slot (the blade's width), and the strip of stone left between the two slots, each width written on it ("stone left between the two slots: under 1/32" (0.022") to 1/16" (0.077")"). That strip is the point of the warning.
3. **Then the full-size sheet and the full report,** as files.

**WhatsApp** keeps its order: the short text, the sheet as a big picture, then the close-ups of the lines in the text, six at most (Task 73).

**From Task 59 to Task 79** the sheet came first, as a file, with the text as its caption ("first these 2 files attached like main reports. Then all warnings separate pics zoomed in").

**Before Task 59:**

Since Task 44 (2026-12-15: "I love to get pictures with details - not only text") every message about a program carries, after its text, pictures made for a phone: the slab with a mark at every CRITICAL and WARNING (a green tick where a problem of the last message is fixed), then a close-up of each CRITICAL and WARNING that has a place, six at most, CRITICAL first, each zoomed to its place with what the check measured drawn in, under the report's own sentence. They are drawn from the check's data alone and never measure: every number on them is a finding's own. Which picture each rule gets: [ARCHITECTURE.md](ARCHITECTURE.md#the-pictures-for-the-chat).

## What these files cannot show

- **A wrong thickness.** A program that says 3/4" for a 1 1/4" job reads as a correct program for 3/4" stone. Catching it needs the job's material.
- **Most about a piece whose template is not stored.** Its size, its corners, its sink's cabinet and whether it is a tall splash are not judged; the stone behind its sink is (M1), when the program is checked with what is known of its job.
- **What the operator changes at the machine,** and whether a note in the layout was followed.

## On the ten sample programs

Ten programs from two days of work, nine of them with a layout. Letters stand for the programs.

| Program | Steps (blade / miter / pierce / waterjet) | At CRITICAL, WARNING or CHECK |
|---|---|---|
| A: a vanity top with two sinks and three splash strips | 36 = 18 / 0 / 5 / 13 | none. A left-over of 139 3/4" × 52 3/4" can be saved; no blade cut runs into it. All four pieces are one vanity template's. A1: the sinks are 5 15/16" and 5 13/16" from the wall → ok |
| B: a vanity top with one sink and three strips | 30 = 18 / 0 / 3 / 9 | none. NOTE: a 4" strip is cut free by the blade. All four pieces are another vanity template's. A1: 6" to 6 1/16" from the wall → ok |
| C: an L-shaped kitchen top with a sink, on a remnant | 25 = 15 / 0 / 0 / 10 | **A8 CRITICAL** twice and **A8 WARNING** once: the piece is 3/32" and 1/16" from the slab's edges, and for 18" and 8" part of the blade is off the slab. This is the job where the blade went off. NOTE: the slab outline was drawn by hand. **A1 WARNING:** the sink the CNC programmer added is 5 3/8" to 5 1/2" from the back wall, under 5 1/2" (to the panels 2 5/8" and 3 13/16" → ok). A9: both corners that need a radius have one |
| D: two tops on a remnant, one blade apart | 11 = 9 / 0 / 0 / 2 | none. A3: one shared cut along 25 9/16" → ok. Both tops are the kitchen template's; A9: the one corner that needs a radius has it |
| E: two pieces, and three outlines with no cuts | 24 = 13 / 0 / 1 / 10 | none. The three outlines with no cuts fit the kitchen template's three black outlines → A6 INFO (they were S7 CHECKs in version 0.1). One of the two pieces is another customer's full-height splash |
| F: a mitered top with its miters, and other pieces | 53 = 25 / 8 / 5 / 15 | **S6 WARNING** twice: the mitered top (8 15/16" of its outline not cut through) and one strip (4 15/16") are not cut free. **A3 WARNING** twice: pieces 17/32" and 9/16" apart for 18 3/4" and 31 5/8". Two shapes are marked "For Layout Only" |
| G: a backsplash with three outlets | 25 = 10 / 0 / 6 / 9 | none. S3 INFO: the three outlets are finished after the piece is free. A2: pierced 1.19" to 1.24" from the edge → ok |
| H: a backsplash with one outlet | 11 = 6 / 0 / 2 / 3 | none. A2: 1.23" → ok |
| I: a vanity top, a curved piece and three strips | 53 = 28 / 0 / 0 / 25 | **A3 CRITICAL:** two strips 1/4" to 19/32" apart for 44 1/2", the blade on both edges along 40". **A3 WARNING:** the top and the curved piece 9/32" to 13/32" apart. **A8 WARNING:** a strip's end 13/32" from the slab's edge |
| J: a kitchen, program only | 34 = 22 / 0 / 0 / 12 | none. NOTE: no layout with this name |

- **C1:** in the nine programs with a layout, no slot cuts into a piece.
- **A7:** no open line in any of the layouts.
- **A8:** in the seven other programs with a slab outline the closest piece edge is 0.98" to 2.42" from the slab's edge.
- **Dimensions and stone already cut (Task 49):** in the program for the splashes of Job A the CNC programmer measured two lengths in the layout (1.514" and 11.382", each within 1/32" of a polished length the templater drew), and the layout still showed the two outlines cut five days before from the same slab. Read as dimensions and as stone already cut, its 8 A7 WARNINGs and 6 of its S7 CHECKs go away (they were the dimensions), and the C1 WARNING and the 2 other S7 CHECKs (the stone cut five days before) are INFO. With the dimension's lines gone, the slab's lower left corner (25 1/2" × 41 1/2") is free, and A4 sees five slots run into it.
- **The link:** with 38 stored templates, 13 pieces in five programs (A to E) were found, each within 0.001", and the three black outlines in E's layout. No piece of the other programs fits a stored template: their checks against the template say "not judged". The four tops of the kitchen template are cut in three programs (C, D, E); no piece is cut twice, none is flipped.
- **A9:** six corners of the matched tops need a radius and all six have one; so do the four corners of each of the four sinks. In the 38 templates 125 corners need a radius by R6, and the templater drew 8 of them square (in four templates): those are the corners where the check waits for the CNC programmer's radius.

## Planted mistakes

Copies of three of the real programs with one thing changed. The made-up jobs of the tests carry the same mistakes.

| Planted mistake | Caught by |
|---|---|
| The blade pushed on into an inside corner | C1 CRITICAL |
| A waterjet start moved onto the piece | C2 CRITICAL (and C3, S2) |
| The offset side flipped on one run | C3 CRITICAL |
| A waterjet run deleted | S6 WARNING: 7 1/16" not cut through |
| A rapid move at Z0.5 | P5 CRITICAL |
| A blade line moved 0.135" onto the piece | C1 CRITICAL (and C6) |
| A pierce deleted | S2 CRITICAL |
| The sink runs moved to the end of the program | nothing: a cut-out after its piece is normal (Task 87; S3 says it in an INFO line) |
| A blade cut deleted | S6 WARNING: 20 1/2" not cut through |
| A blade cut moved behind the waterjet | nothing: a switch back to the blade is normal fabrication (Task 65; S1 says it in an INFO line) |
| An outlet run started 0.04" from its edge | A2 WARNING |
| A blade cut made 30" longer, into a left-over | A4 CRITICAL (Task 51: the cut itself goes through it): 97 1/2" × 52 3/4" left of 139 3/4" × 52 3/4" |
| A top 0.17" from the slab's edge | A8 CRITICAL |
| A top 0.42" from the slab's edge | A8 WARNING |
| Thickness 0.75 in the program of a 1 1/4" job | not caught: see "What these files cannot show" |
| The layout mirrored: the L-shaped top turned over | T2 CRITICAL: flipped compared with the template |
| A 1/4" radius at the end of the L made square in the layout | A9 WARNING: the templater drew R 1/4", it is gone |
| The 1/2" radius at the inside corner made square | A9 WARNING |
| One corner of the sink the CNC programmer added made square | A9 WARNING: 1 corner is square |
| The sink moved 2" along its cabinet | A1 CRITICAL: 21/32" from a panel, 2 1/8" needed |
| A dimension drawn in the layout, its number 20" from its line | nothing: one INFO line (Task 49) |
| A piece laid over stone an earlier program cut from the slab | A11 CRITICAL |
| A slot into stone an earlier program cut, the slab turned by 180° since | nothing: INFO lines (C1 CRITICAL when that piece was left there, or the slab has another size) |
| The pause taken out of a program whose later slot runs into the place of a piece that is off the table | C1 CRITICAL (nothing with the pause: Task 73) |
| A waterjet run that goes off on the piece's edge, or on the piece's side of it | A2 WARNING, A2 CRITICAL |
| An edge marked "Miter" cut with the blade upright | A12 WARNING |
| The word "Miter" as yellow strokes on a piece layer | nothing: read as the word (Task 73) |
| A top with no template, X on two edges that meet, the corner square | A9 WARNING (nothing with its radius, or with one of the marks away) |
| Two mitered pieces that join, one programmed for 1 1/2" stone, the other for 1 1/4" | A12 WARNING |
| A slot into an outline with "from the blue slab" in it | nothing: its place is free (C1 without the words) |
| A slot of 4" into a left-over of which 80% or more stays | A4 NOTE |

The made-up jobs carry the rest: the templater forgot a radius and the CNC programmer added it (ok) or did not (WARNING); a tall splash cut with a counter (WARNING), not cut (INFO), cut alone (INFO); a piece cut in two programs (WARNING); a program sent again, and the same layout under another name (no warning).

## Open questions

For the CNC programmer:

1. (Answered by the shop on 2026-12-30: a cut-out finished after its piece is cut free, S3, is normal.)
2. A piece cut free by the blade while the blade itself still cuts its sink (3 of 306 programs): is that a problem? Until the shop says so, the check says nothing.
3. The mitered set that the program does not cut free (program F): is it finished by hand on purpose?
4. Miter cuts: always 45.5°, and is the kept piece always on the left of the blade's travel?
5. Is the blade in the CAM (14.94" across, 0.135" thick) the blade on the machine? Who changes it there when the blade is replaced?

For the shop:

6. A2: is 1/2" the right smallest distance from a waterjet start to the finished edge?
7. A1 on a vanity: is the room between the sink and a cabinet panel to be judged, and from what distance? (On 2026-12-26 the shop gave the numbers of a kitchen's.)
8. A1 on a bar: a bar is neither a kitchen nor a vanity in the template check. It is judged by the piece's depth for now (up to 23": as a vanity).
9. A cut-out the templater drew that is not in the layout is asked about, a cooktop's too. Are cooktop cut-outs always programmed, or sometimes left for the installers?
10. A sink cabinet with no cut-out in the layout is only reported. Should it be a question?
11. A black outline the template check reads as a knee wall is treated like a tall splash: it must not be cut with the counters. Is that right?
12. "Not programmed yet": should it ever become a warning (the day before the install, for example)?
13. M1 on an island: with no wall behind its sink, how much does the faucet need? With no drawing the check cannot tell an island from a run, and asks for the splash's thickness too.
