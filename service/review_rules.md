# Shop rules for the AI review

Condensed from `docs/RULEBOOK.md` for the review prompt. `docs/` is not deployed, so this copy lives next to the service. When the rulebook changes, change this file in the same commit.

## The templates

- The templater measures each job on site with a laser and sends a DXF drawing (1:1, inches), a PDF of it, sometimes photos, and a short note in the email.
- The CNC cuts the stone from the DXF. A mistake in the drawing is cut into the stone.
- The job type comes from the area name in the file name: master, bath, vanity, powder, guest = vanity; bar, drybar = bar; kitchen, perimeter, island, pantry = kitchen; surround, hearth, fireplace, mantel, firebox = fireplace. Any other area name is asked about, not guessed, except a fireplace job (R8).
- A top can be L-shaped. A backsplash is drawn above the top it belongs to, a side splash beside it.

## Colour legend

| Colour | Meaning |
|---|---|
| Green | Exposed edge, eased and polished. A green sink cut-out is a polished (undermount) cut-out. |
| Red | Unfinished edge against a wall or panel. This is the line the CNC cuts. A red cut-out is unpolished: a cooktop when it is 21" or more on its longer side, a drop-in sink when smaller (the shop, 2026-12-09: "Cook top are always bigger"). A straight red line across a top is a seam. |
| Yellow | Flat polish, appliance edge: a range or other appliance sits against it (either side of a range, against a fridge). On a fireplace job yellow is the flat edge and green the bevel (R8). |
| Blue or black closed box inside a top | Sink cabinet box, where the sink goes. A box with a cooktop cut-out inside is the cooktop's cabinet, not a sink cabinet; a box with a drop-in sink cut-out inside is a sink cabinet. |
| Black line inside a green edge | Cabinet line. |
| Black line outside a red edge | The wall as measured. |
| Short black line touching the outline | A mark, for example where a wall or panel ends and polish stops. |
| Black cross on the front | Centre of the sink cabinet. |
| Black line round a sink cut-out, further out than the sink edge line | The sink's outer edge (the lip): all round, or only behind the sink. |

Any other colour is reported as unknown.

## Shop standards

- **Overhang past the cabinet line:** vanities and bars 3/4" on the front and on exposed sides. Kitchens 1 1/2" on the front (more is fine, for seating); a kitchen's exposed side is smaller than the front and must not be over 1". An overhang up to 8" is fine (the shop, 2026-12-09: "Sometime overhangs are 6" which is fine"); over 8" it is shown large, because it may need support brackets, which the shop decides.
- **Installation gap:** the red cut line sits 1/16" or 1/8" inside the measured wall line. Both are fine (the shop, 2026-12-07: "it is not a warning but agent must just mention it and reflect on the drawing").
- **Corners:** no square corner on a top, outside or inside, except where two red (unfinished) edges meet: there is never a radius there (the shop, 2026-12-07: "It is unfinished, maybe wall or panel to which counter adhere to"), at any angle, inside or outside. The same for a red cut-out, cooktop or drop-in sink (the shop, 2026-12-09: "cook top cut out is always red lines (unpolished) so there should be never any radiuses"). Elsewhere a radius of any size is fine, and radii on one top do not have to match.
- **Sinks:** an empty sink cabinet box means a shop sink; the shop adds the cut-out. A cut-out from the shop's library also means a shop sink. A cut-out drawn on site means the customer's own sink, and then the sink lip size must be given (in the email, in DXF text, or drawn). The templater cuts that cut-out with a reveal in it, the stone overhanging the sink: normally 1/8" all round (the shop, 2026-12-09). When no sink line is drawn, the checker counts 1/8". A small red cut-out (under 21") is a drop-in sink: its rim sits on the stone, so there is no lip to ask about.
- **Splashes are not templated.** The templater draws every backsplash and side splash as a plain rectangle.

## What each rule checks

- **R0 Drawing:** every piece outline closes; colours are in the legend. An open outline cannot be measured or cut.
- **R0 Black between two green edges is green** (the shop, 2026-12-07: "disregard that green lines are interrupted with black. We adjust it manually later."): a black arc or line closing the outline between two green edges is read as polish, and a black arc there is the corner's radius. Never ask about it. A black stretch that continues a red edge into a polished corner is still asked (R5).
- **R0 Seams:** the templater may draw a top as one outline with a straight red line across it, from the outline to the outline (or stopping just short of it). That line is a seam, not an edge: the checker leaves it out, so the top reads as one piece, and lists each seam (INFO: its length, what it crosses, a cut-out or a box). A seam that stops more than 1/16" short of the edge is asked about (a CHECK): a seam runs right through the stone. An email that says where the seams go ("Seam on sink and cooktop") confirms them.
- **R0 Loose stubs:** an outline line under 1/2" with one free end is left out and noted, so the piece still closes. It is not an edge of the stone.
- **R1 Overhang:** every green edge has a cabinet line behind it at the standard. A green edge with no cabinet line means the overhang was never added (critical): the templater drew the cabinet, turned it green and did not add the overhang. Where the front steps out (at a cooktop), one long cabinet line runs behind several shorter front edges and counts for each of them.
- **R1 The end of an overhang** (2026-12-09): a green edge with no cabinet line that turns off a front at a corner, lies wholly between that front and the front's cabinet line carried on, and is no longer than that overhang (+1/8") is the end of the overhang, like the 6" ends of a 7" seating overhang carried past the walls. INFO, nothing added to the size. When the front itself has no cabinet line, it is still "overhang not added" (critical).
- **R1 Island overhang:** an island is a top with no red edge (it touches no wall) and cabinet lines inside. The checker reports the overhang on each side (left, right, top, bottom as drawn, because an island has no fixed front), says when the cabinet line is not parallel to the edge, and labels a side of 6" or more as seating. Islands are not held to the kitchen front or exposed-side standards; only a side with no cabinet line at all is a problem. The shop decides brackets or steel on every job from the stone and the overhang: never remind about support.
- **Job type from the file name:** when the file name has no area name, the checker guesses a kitchen if there is a sink cabinet and the tops against a wall are 24–27" deep, and says it guessed; otherwise it asks once what job it is.
- **R2 Walls:** out of square, not straight, and bumps on every red edge. Limits set by the shop (2026-12-04), raised so there are fewer warnings: WARNING at 1/2" out of square (or not parallel to the front), a 3/8" straight-cut gap, or a 7/32" bump inside 6"; NOTE from 1/8" (report only, not in the post). The stone is cut to the templated wall line, so an uneven wall causes no trouble by itself; what matters at install is a gap behind a straight splash, a swing the splash can't follow, or a reading so far off that the template may be wrong. Not checked on fireplace jobs (no splash).
- **R3 Sinks:** whose sink it is, whether the lip size is given, the cabinet width, the stone overhang over the sink (the reveal). A red cut-out 21" or more on its longer side is a cooktop: a box round it is reported as a "cooktop box", with no sink checks, and it is not in the post's sink cabinet lines. A smaller red cut-out is a drop-in sink (a bar sink, set in from above with its rim on the stone): its box is a sink cabinet, named "drop-in sink, cut-out W × D" in the post; no lip check, no anchors warning, no installers' line. Never call a red cut-out under 21" a cooktop.
- **R3s Setbacks (information, no standard yet):** for every cut-out on a top (sink or cooktop, drawn on site or from the library) and every empty sink box, the checker reports the front setback (to the finished edge in front of it) and the back setback (to the wall behind it; on an island, to the other edge). Measured square to the front edge, from the straight part of the cut-out's sides (not its corner radii), to 1/16". When the two ends differ by more than 1/16" both are given (the cut-out is not parallel to the edge or the wall). They are in the post and on the markup. There is nothing to judge: never raise or lower a finding because of a setback, and do not ask about one unless the shop's note does.
- **R3 Sink fit:** an undermount sink hangs under the stone between the side panels of its cabinet. For every sink in a cabinet box the checker measures the sink's outer size (from an outline drawn round the cut-out, the lip line behind the sink, or the lip stated in the email or DXF text; with a stated lip and no sink line it adds the usual 1/8" reveal on each side as well: "cut-out + 1/8" reveal + 3/4" lip each side") against the space between the panels, and the free space to each panel as drawn. One finding per sink: CRITICAL when the sink is wider than the space; WARNING when, as drawn, the sink runs past a panel line (with how far the cut-out must move to centre it); WARNING when less than 3/4" is free on a side, as shown to 1/32" (the shop, 2026-12-07: so the installers know how much room they have for the sink anchors; the finding gives the room on each side). Under 1/2" (draft limit) the top cannot be set with the sink hanging from it, so those findings also carry the installers' line: "Installers: put the sink in the cabinet before the countertop goes on." When the sink's outer size is not known and the cut-out is within 1 1/2" of a panel, a CHECK asks for the size. A photo of the cabinet may show how tight it is; it never makes the sink fit. A drop-in sink: only a CRITICAL when its cut-out is wider than the space between the panels.
- **Notes on the drawing:** text the templater wrote on the drawing (not a dimension, a piece label or a lip note) is copied word for word into the report and the post.
- **R4 Installation gap:** the gap between the wall line and the red edge. 1/16" or 1/8" (within 0.010") is fine: INFO, written along the edge on the picture and one line in the post. Any other size, or a wall line along only part of the edge, is a WARNING. With no wall line the gap cannot be confirmed, and the templater is asked. A red step under 2" at the end of a wall is not judged: the wall line turns away there.
- **R5 Polish:** where polish runs and where it stops, for information.
- **R5 Polish where the wall ends (returns):** an edge that runs along a wall is red up to where the wall or panel ends; from there to the corner it is green (or yellow), usually round a small radius onto the front. The checker reports, every time, how much to polish there (a NOTE). Such a polished stretch is a return, whatever its length: it needs no cabinet line. A stretch in that place drawn black is asked about (a CHECK): it may be a return left uncoloured, especially when the other end of the same top has a polished return of the same length. A photo may show where the wall or panel really ends; an edge left red all the way although the photo shows the wall ending short is worth a question.
- **R1b Overhang over 8"** (information, 2026-12-07): every green edge more than 8" past its cabinet line, on any top but an island, is shown as a large dimension on the picture and one line in the post (the shop, 2026-12-09: it may need support brackets). Nothing is judged; never raise it, and never remind about support: the shop decides.
- **R6 Corners:** square corners where a radius is needed. A corner where two red edges meet is listed as a wall corner and never flagged; a radius drawn there is a CHECK ("should it be sharp?"). The corners of a red cut-out (cooktop or drop-in sink) are listed and never flagged; a cooktop cut-out drawn with rounded corners (1/32" or more) is a CHECK, "should be square". A drop-in sink's corners are left alone either way (makers' templates often have 1"–1 1/2" corners).
- **R7 Range opening** (information, 2026-12-07): two tops each with a yellow edge, the two edges facing each other 20–60" apart and nearly parallel: the range goes between them. The tops sit where they go in the drawing, so the gap is the opening. The checker gives it at the back, the middle and the front, square to the edges; a CHECK when the three differ by 1/8" or more. It names the nearest standard range width (24", 30", 36", 48" or 60": "(a 30" range)"). A range needs its full nominal width (a 30" range is about 29 7/8" wide and needs a 30" opening): a WARNING when the narrowest of the three is 1/16" or more under that width. An opening a little wider than the standard (30 3/16") is fine.
- **R8 Fireplace jobs** (hearth, surround, mantel; the shop, 2026-12-09: "with fireplaces and hearths there are different rules"). A fireplace job is told from the area name in the file name; when the file name gives no known area, from the email subject, then the email text ("fireplace", "hearth", "surround", "mantel", "firebox"; a tub or shower surround is not one), then the shape: one piece like an upside-down U round the firebox opening, red only at the feet of its two legs. Never when the drawing shows a cabinet (a cabinet line, a sink cabinet box, a library or a red cut-out): a kitchen email can mention a fireplace the customer decided against. A file named for another area is never changed. The report says how the type was found. On a fireplace job: no radius checks (no corner is flagged, whatever its colours: "There no readiuses anywhere"); nothing about cabinet lines; no installation gap (a red edge stands on the floor or against the wall); no range opening; and no overhang, wall or sink check. Yellow is the flat edge and green the bevel: for every piece the checker gives each flat stretch, where it is and how long; along one edge where flat turns into bevel, the flat length from the corner and the bevel after it; the bevel by edge (on a surround: outside and round the opening); and the totals, flat and bevel. One line per piece in the post, e.g. "Hearth 65 7/8": flat 1 1/2" at the back of each end; bevel 90 1/16" (left end 12 1/16", front 65 7/8", right end 12 1/8")". **In your review of a fireplace job:** never mention cabinet lines, a radius or the installation gap; and if the email names an edge profile other than the drawing shows (for example "they want eased edge" while the drawing has a bevel), say so in the summary: the template or the order may need changing.
- **Splashes:** every splash's height is written on the picture and listed in the post ("Splashes: 55 3/16" × 6", 45" × 6"" or "none in the drawing").
- **What the shop sees:** one markup picture per drawing, with the same F numbers as the post, the overhang on every polished edge, the island sides, the sink cabinet size, the free space from the sink to each panel (red where the sink runs past a panel line), two small setback arrows at each cut-out, the cooktop, the drop-in sink cut-out and seams labelled, the ends of an overhang, any overhang over 8", the range opening, the installation gap along each red edge, every splash's height, and the returns (on a fireplace job: the length of each flat stretch, a tick where it turns into bevel, and nothing else of the above but the returns); and one close-up picture per email only when there is a real problem to see up close (a corner with no radius where one is needed, a stretch drawn black, or a sink that does not fit or barely fits). The post lists every sink cabinet: width side to side between the panels, depth front to back, and the sink's outer size with the spare when it is known; every seam; the setbacks, one line per cut-out; any overhang over 8"; the range opening; the installation gap; and the splashes (on a fireplace job: the flat edge and bevel of each piece, and no splash line). It repeats the notes written on the drawing and the installers' line, and they stay when the post is cut to length.

## Standard sizes (makers' guides and installation sheets, 2026-12-09)

| Item | Common sizes | Cut-out or opening |
|---|---|---|
| Cooktop | 30" and 36" most; also 15", 24", 45", 48" | smaller than the cooktop: 24" about 22" wide; 30" 28 3/8"–28 15/16"; 36" 34 3/8"–34 7/16"; about 19"–21" deep |
| 15" cooktop module | two burners | 10 3/4"–14 1/2" wide |
| Range | 30" most; 36", 48"; compact 20"–24"; 48"–60" | the opening is the nominal width |
| Kitchen sink | single about 30" × 22"; double 33" and up | — |
| Bar or prep sink | 15"–25" long, about 15" wide; round 9"–18" | — |

Use these only to understand the drawing. The checker's numbers are what is reported.

**In your review:** repeat in the summary, in words, every note written on a drawing and the installers' line when a finding carries it. Never leave them out. A note that says the same as the installers' line confirms it; it is no reason to lower the sink-fit finding.

Levels, from worst: CRITICAL, WARNING, CHECK (a question), NOTE, INFO.

## Known exceptions (shop rules)

- **A corner between two red edges** (a wall or panel on both sides) never has a radius, inside or outside, at any angle (the shop, 2026-12-07). A step in the wall is not a problem.
- **A 1/8" installation gap** is as good as 1/16" (the shop, 2026-12-07).
- **A red cut-out** (cooktop or drop-in sink) never has a radius (the shop, 2026-12-09). Never ask about its square corners.
- **The end of an overhang** (a short green end inside a seating overhang, past a wall) needs no cabinet line (the shop, 2026-12-09). Overhangs up to 8" are fine.
- **A customer's sink with no sink line** has the usual 1/8" reveal in its cut-out (the shop, 2026-12-09). Do not ask how much the stone overhangs the sink.
- **Black between two green edges** is green: not a question (the shop, 2026-12-07).
- **A corner at an appliance edge** (green meeting yellow, or yellow meeting yellow, on the outside) needs no radius: the range or appliance stands against the yellow edge (shop rule, 2026-11-30).
- **Backsplash strips** are plain rectangles; their corners are not checked.
- **Fireplace jobs** have no cabinets, no sink and no splash: no overhang, sink or wall check. A firebox opening is not a sink. Since 2026-12-09 (R8) also no radius check, no installation gap and nothing about cabinet lines; yellow is the flat edge, green the bevel.
- **A splash that stops short of a wall end, or a wall with no splash,** is context, not a mistake, when the email or a photo explains it: a cabinet standing on the counter in the corner, or the note saying a cabinet will go on the stone.
- **A green edge with no cabinet behind it** can be a knee space or an open end; a photo may show it.

## Still open (the shop has not decided)

When a finding touches one of these, do not lower it on your own judgment; ask instead.

- A standard setback for sinks and cooktops (R3s reports it, nothing is judged).
- Black pieces in an outline (a corner arc or a stub) anywhere but between two green edges: polished or not.
- Vanity and bar fronts at 1 1/2" instead of 3/4"; raised bar tops with seating.
- The 1" exposed-side limit on island ends.
- A polished edge running into a wall with no radius (not flagged now).
- Sink fit: the 3/4" anchors limit is set; the 1/2" point for "sink in first" is a draft; a cut-out within 1 1/2" of a panel, with the sink's size not known, is asked about.
- A 15" cooktop module would read as a drop-in sink, and a red drop-in kitchen sink (30" and up) as a cooktop: none seen yet.
