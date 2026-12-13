# CNC check rulebook

What the CNC check looks for in the files the CNC programmer sends to the saw, before anything is cut. Built from the shop's own list of mistakes and from ten sample programs. Version 0.1 (2026-12-13): the checks that need only the program and its layout. The checks that need the templater's drawing (the sink, tall splashes, the radius on exposed corners) come in the next step.

The people: **the templater** measures the job and draws the template; **the CNC programmer** lays the pieces out on a slab in the CAM and posts a program; **the operator** runs it on the saw. "The shop" below is the shop's owner, who set the limits.

## How the check works

- **It reads two files:** the program the saw runs (`.mpf`) and the layout saved beside it (`.dxf`, same file name). The CAM's own drawing (`.asd`) cannot be read without the CAM; it is kept for the record and never read.
- **Every finding is a measurement made by code.** There is no AI in this check. The same two files always give the same report.
- **Levels,** as in the template check: CRITICAL, WARNING, CHECK, NOTE, INFO. A CHECK is a question; a NOTE is worth knowing; INFO is what was measured where nothing is wrong.
- **A program with no layout** is still checked: the program itself and the order of its cuts. A NOTE says that the checks which need the pieces did not run. A layout with no program is listed and not checked.
- **It never guesses.** A line of the program it does not know is kept as a NOTE with its line number, nothing in it is acted on, and reading goes on.
- **Not checked at this stage:** edge colours and polish marks (the shop, 2026-12-12: polishing is done by hand after the pieces come off the table), and the X and # marks in the layout.

## The two files

### The program

Text in a Siemens-style dialect, written by the CAM's post for the machine. In the order the machine runs it:

- **A header:** the file's name, when it was created, the post and its version, the CAM's version, and the time the program was sent to the saw.
- **The thickness:** one line, `SJ1_THICKNESS(1.25)`.
- **The blade section.** Each cut is a rapid move to its start, a plunge to 1/8" below the slab, and one straight cut. A miter cut is one line that gives its start, its end, its feeds, the thickness, the angle and the depth.
- **The waterjet section.** First every pierce (a hole made before a run starts there). Then every run: jet on, a chain of straight moves and arcs, jet off. The programmed path is the stone's edge; the control offsets the jet to the left (`G41`) or the right (`G42`) of its travel.
- **The end:** pump stop, park, `M30`.

### The layout

A minimal DXF that strict readers refuse, so the check has its own tolerant reader.

- **Pieces:** lines, arcs, circles and polylines on the piece layers. A piece is a closed outline. A cut-out is a closed outline lying inside a piece.
- **The slab.** In a slab job it is the scanned outline on its own layer, with the slab's ID. In a remnant job the CNC programmer draws the slab on the piece layers: it is the one outline that holds all the others, with its lower left corner at 0,0 (the shop, 2026-12-12: "0,0 is the lower-left corner of the slab").
- **Texts:** part numbers, marks, and notes for the operator such as "Seam" or "For Layout Only". The notes are copied into the report.
- **A shape with the text "For Layout Only" inside it** is not a piece of this program.
- **Ends of lines within 0.002" of each other are one corner.** An outline left open by 1/2" or less is closed for the checks, and A7 reports the gap.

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

The two routine jet-OFF lines before each tool change are not a finding: an OFF counts only when cutting moves were made with the jet off.

### The program against the layout

| ID | Finding | Level |
|---|---|---|
| C1 | The blade's slot on the top face cuts into a piece | CRITICAL |
| | The slot cuts into a shape that is in the layout and not cut by this program: stone kept for later | WARNING |
| | The least room straight ahead of a slot's end, and beside a slot | INFO |
| C2 | A waterjet start or a pierce on a piece | CRITICAL |
| | The same on a shape not cut by this program | WARNING |
| C3 | The jet offset to the piece's side: `G41` or `G42` wrong for the direction of travel. The piece comes out 0.08" too small there | CRITICAL |
| C5 | A piece, or part of one, outside the slab outline | CRITICAL |
| C6 | A blade line that is not half a blade outside its edge (a miter cut: 0.096"), by more than 0.01": the piece comes out the wrong size | WARNING, with the amount |

- **C1 is the shop's check 5:** "blade leave cuts (4 or 5\"?) so this cut may touch next piece. This is very painful - we need to avoid that for sure."
  - A slot counts as cutting into a piece when it covers more than 0.002 sq in of the piece taken 0.01" smaller, so a slot that runs flush along an edge does not count.
  - On the samples the room straight ahead of a slot's end is 0.26" to 0.30" at its tightest: the CAM's 1/4" margin and nothing more.
- **C6** looks at a blade cut in nine places along it, against the edge it runs along there. Where a cut runs on past its own edge (to the slab's edge, or past a slight kink) it has no edge and is not judged. The line is off when it is off in more than half of the places judged.

### The order of the cuts

| ID | Finding | Level |
|---|---|---|
| S1 | A blade cut after the waterjet has started | WARNING |
| S2 | A waterjet run that starts in solid stone: not in a slot already cut and not at a pierce made before it | CRITICAL |
| S3 | A cut-out finished after its piece is already cut free | CHECK (the CNC programmer has not said whether it matters) |
| S5 | A piece cut free by the blade, before the waterjet starts | NOTE |
| S6 | An outline that is not cut free when the program ends: where, and how many inches are left | WARNING |
| S7 | An outline in the layout that no cut touches, with "For Layout Only" inside it | INFO |
| | The same with no label: a piece that was left out, or stone kept for later? | CHECK |
| | A cut-out of a piece this program cuts, with no cuts of its own | CHECK |

### The shop's own list

The shop listed nine mistakes to catch (2026-12-12). Six of them need only these two files. A1 (the sink against the cabinet and the wall), A6 (tall splashes) and A9 (a radius on every exposed corner) need the templater's drawing and are not in this version. A5 is C1; the second half of A7 is S6.

**A2. Faucet holes, oval sinks, outlets: the waterjet must come to the edge slowly.**

- The shop: "It start cutting with waterject right on the edge of the hole of oval sink outer edge and stone can chip so we always need a piece so waterjet will come slowly to the edge."
- For every closed outline cut by the waterjet alone: its first run starts at least 1/2" from the finished edge. In a hole under 1 1/4" across it starts at the hole's centre.
- A start closer than 1/2", with or without a pierce → WARNING, with the distance. A start in solid stone with no pierce is S2 as well.
- A start where the stone is already cut through (in a slot) pierces nothing and is not flagged.
- **The 1/2" is not confirmed by the shop.** It was put in by the planning side; the CNC programmer's own pierces sit about 1 1/4" from the edge.

**A3. Pieces too close for two blade cuts.**

- The shop: "Very often [the CNC programmer] places pieces in the lay out too close to each other and when blade start cutting and approaching area where the 2 pieces are too close it may slide away." His OK to 5/8": 2026-12-12.
- Looked at: every pair of pieces with facing straight edges that are parallel within about 1°, side by side for 1" or more, with no other piece between them. What counts is the stretch where the blade cuts along both edges; under 3" it is not counted.

| Distance between the pieces | Verdict |
|---|---|
| Exactly one blade (0.135") with one shared cut | ok |
| Under two blades (under 0.265"): the two slots overlap, so on the second pass the blade has stone on one side only | CRITICAL |
| Under 5/8", side by side for 12" or more, the blade on both edges along at least half of that | WARNING |
| 5/8" or more | ok |

**A4. Save the left-over.**

- The shop: "whenever there is a piece at least 36\" by 23\" that can be saved we need to avoid cut so agent will need to check the lay out and measure possible left overs pieces and then check if he programmed that way that blade will stop and switch to waterjet."
- The left-over is the slab, 1/4" in from its edge, minus the pieces and minus every other shape in the layout (the ones no cut touches and the ones marked "For Layout Only"). The check finds the largest free rectangle of at least 36" × 23", either way round, parallel to the table, on a 1/4" grid.
- A blade cut whose slot on the top face runs into that rectangle → WARNING, with the step and both sizes: what could be saved, and what is left with the programmed cuts.
- Otherwise INFO: the size of the left-over, or "nothing of 36\" × 23\" or more".

**A7. No open lines.**

- The shop: "sometime [the templater] leave sone lines disconnected - and [the CNC programmer] can miss it too so agent must be sure that all line are connected and there are not interruptions."
- A line or arc on the piece layers whose end meets no other end within 0.002" → WARNING, with the place and the gap. An end that stops on the middle of another line is a WARNING too.
- The other half of this check is S6: every outline is cut all the way round.

**A8. A piece laid too close to the edge of the slab.**

- The shop: "when [the CNC programmer] places piece need to be cut very close to the edge of the slab ... when we were cutting blade went off. it was passing to close to the edge of the slab." His OK to 1/4" and 1/2": 2026-12-12.
- Why the blade goes off: it is 0.135" thick and its centre runs 0.0675" outside the piece. With the piece closer than that to the slab's edge, the blade has stone on one side only and is pushed sideways.
- For every blade cut the check steps along it every 0.1" and counts the points where the nearest slab edge runs within 20° of the cut. A cut that leaves through the slab's edge at a steep angle is not counted.

| The piece's edge to the slab's edge, along 3" or more | Stone left outside the blade | Verdict |
|---|---|---|
| under 1/4" | under 1/8", or none | CRITICAL |
| under 1/2" | under 3/8" | WARNING |
| 1/2" or more | 3/8" or more | ok |

- The message names the step, the piece, the side of the slab, the piece's closest distance on that side, and for how many inches part of the blade is off the slab (from 1/2" on).
- A slab outline drawn by hand (9 points or fewer, its size on a 1/4" grid) adds a NOTE: the real edge may be closer still.
- No slab outline in the layout → INFO: cannot be checked.

## What these two files cannot show

- **A wrong thickness.** A program that says 3/4" for a 1 1/4" job reads as a correct program for 3/4" stone. Catching it needs the job's material.
- **Whether a sink sits right, whether a tall splash is cut with the counters, whether an exposed corner has its radius.** These need the templater's drawing (the next step).
- **What the operator changes at the machine,** and whether a note in the layout was followed.

## On the ten sample programs

Ten programs from two days of work, nine of them with a layout. Letters stand for the programs.

| Program | Steps (blade / miter / pierce / waterjet) | At CRITICAL, WARNING or CHECK |
|---|---|---|
| A: a vanity top with two sinks and three splash strips | 36 = 18 / 0 / 5 / 13 | none. A left-over of 139 3/4" × 52 3/4" can be saved; no blade cut runs into it |
| B: a vanity top with one sink and three strips | 30 = 18 / 0 / 3 / 9 | none. NOTE: a 4" strip is cut free by the blade |
| C: an L-shaped kitchen top with a sink, on a remnant | 25 = 15 / 0 / 0 / 10 | **A8 CRITICAL** twice and **A8 WARNING** once: the piece is 5/64" and 1/16" from the slab's edges, and for 18" and 8" part of the blade is off the slab. This is the job where the blade went off. NOTE: the slab outline was drawn by hand |
| D: two tops on a remnant, one blade apart | 11 = 9 / 0 / 0 / 2 | none. A3: one shared cut along 25 9/16" → ok |
| E: two pieces, and three outlines with no cuts | 24 = 13 / 0 / 1 / 10 | **S7 CHECK** three times: three outlines have no cuts and no label |
| F: a mitered top with its apron strips, and other pieces | 53 = 25 / 8 / 5 / 15 | **S6 WARNING** twice: the mitered top (8 15/16" of its outline not cut through) and one strip (4 15/16") are not cut free. **A3 WARNING** twice: pieces 17/32" and 9/16" apart for 18 3/4" and 31 5/8". Two shapes are marked "For Layout Only" |
| G: a backsplash with three outlets | 25 = 10 / 0 / 6 / 9 | **S3 CHECK:** the three outlets are finished after the piece is free. A2: pierced 1.19" to 1.24" from the edge → ok |
| H: a backsplash with one outlet | 11 = 6 / 0 / 2 / 3 | none. A2: 1.23" → ok |
| I: a vanity top, a curved piece and three strips | 53 = 28 / 0 / 0 / 25 | **A3 CRITICAL:** two strips 1/4" to 19/32" apart for 44 1/2", the blade on both edges along 40". **A3 WARNING:** the top and the curved piece 9/32" to 25/64" apart. **A8 WARNING:** a strip's end 27/64" from the slab's edge |
| J: a kitchen, program only | 34 = 22 / 0 / 0 / 12 | none. NOTE: no layout with this name |

- **C1:** in the nine programs with a layout, no slot cuts into a piece.
- **A7:** no open line in any of the layouts.
- **A8:** in the seven other programs with a slab outline the closest piece edge is 0.98" to 2.42" from the slab's edge.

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
| The sink runs moved to the end of the program | S3 CHECK |
| A blade cut deleted | S6 WARNING: 20 1/2" not cut through |
| A blade cut moved behind the waterjet | S1 WARNING |
| An outlet run started 0.04" from its edge | A2 WARNING |
| A blade cut made 30" longer, into a left-over | A4 WARNING: 97 1/2" × 52 3/4" left of 139 3/4" × 52 3/4" |
| A top 0.17" from the slab's edge | A8 CRITICAL |
| A top 0.42" from the slab's edge | A8 WARNING |
| Thickness 0.75 in the program of a 1 1/4" job | not caught: see "What these two files cannot show" |

## Open questions

For the CNC programmer:

1. A cut-out finished after its piece is cut free (S3): does it matter?
2. A piece cut free by the blade while other cuts follow (S5): is a loose piece on the table a problem?
3. The mitered set that the program does not cut free (program F): is it finished by hand on purpose?
4. Miter cuts: always 45.5°, and is the kept piece always on the left of the blade's travel?
5. Is the blade in the CAM (14.94" across, 0.135" thick) the blade on the machine? Who changes it there when the blade is replaced?

For the shop:

6. A2: is 1/2" the right smallest distance from a waterjet start to the finished edge?
7. An outline with no cuts and no label (S7): once the templater's drawing can be looked up, a tall splash sketched there answers it. Until then it is a question.
