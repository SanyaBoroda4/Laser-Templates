# Architecture

How the template check agent runs. Its reports go to a private Telegram group, and since 2026-12-23 it answers the templater's email, with the team in copy; the shop switches the answers on and off in n8n.

## The run

1. **Trigger (n8n).** A new email thread from the templater with a DXF attached starts a run. So does a later email of his with a new DXF, in a thread the check has answered (2026-12-23); any other reply does not, and no email more than a day old. n8n waits a minute, downloads the DXF, the PDF and any photos, and reads the thread, for a line he adds right after his email.
2. **Checker service.** A small Python web app on the shop's existing cloud plan (`service/app.py`). n8n calls it with the files and a key and gets everything back in the same call: a drawing takes a second or two, and each run is cut off at 120 s, so a bad file cannot hang the workflow. The contract is below.
3. **Measure (code).** Rules R0–R7 on every piece, plus the drawings. Each finding is a record: ID, rule, level, piece, exact numbers, drawing.
4. **Judge (Claude, inside the service), in three parts** (2026-12-12). The job reader (`service/reader.py`) gets up to 6 photos, a picture of each drawing (its markup), the email text and the checker's names of the pieces, and describes the job: the room, what each top is, what the photos show, what the note says, what they do not settle. The reviewer (`service/review.py`) gets the shop's rules (`service/review_rules.md`), the findings and the text reports, the reader's reading, the drawing pictures and the checklist rows the email will show, but not the photos: it explains findings, may lower a warning with its reason, and asks at most 3 questions for the templater. The gate, in code, checks both answers. `REVIEW_MODE=single` sends everything in one request instead, as before.
5. **Assemble (code).** Checks Claude's answer before any of it is used (the guards below), then builds the post: measured lines exactly as the checker wrote them, Claude's notes under them. If the review fails or times out, the code-only post goes out with one line saying why.
6. **Post (n8n → Telegram).** Area by area its big photo and the zoomed photos of its CRITICALs, as photos (2026-12-24), then the text, then the full-size sheets and the full report as files (so the chat does not shrink them).
7. **Email to the templater (n8n → Gmail, 2026-12-10).** Beside the post, not before it: the service builds the whole message (area by area its big photo, what is critical up close, and its short checklist) and n8n hands it to the Gmail API. In test mode it goes to the shop's other address only, marked [TEST], with nobody in copy; live (2026-12-23), as the shop's reply in the templater's thread, with everybody he wrote to and the shop's own list in copy. See [The email to the templater](#the-email-to-the-templater).

## The service contract

### `GET /health`

No key. Answers `{"ok": true, "version": "0.32", "commit": "<git commit>", "cnc_version": "0.2", "store": "ok"}`. `cnc_version` is the CNC check's version; `store` says how the job record is: `off` (no `JOB_STORE` setting), `ok` or `error` (asked of the store at most once a minute). Nothing else about the store, and no names. Used by the cloud plan's health check. `commit` is the commit the deployed copy was built from (`git archive` writes it into `service/build.txt`); a working copy answers `null`. A deploy waits until `/health` shows the new commit.

### `POST /check`

**Request.** `multipart/form-data`, header `X-Api-Key: <key>`.

| Field | Required | What it is |
|---|---|---|
| `files` | yes, one or more | The email's attachments. `.dxf` files are checked; `.jpg .jpeg .png .heic` photos go to the AI review; `.pdf` is taken but not read yet; anything else is ignored and listed in `ignored`. |
| `subject` | no | Email subject, echoed back and shown in the chat message. Also given to the checker and the markup as the first line of the email file (`Subject: …`): when a file name has no known area name, a subject that names a fireplace makes it a fireplace job (R8). |
| `email_text` | no | The templater's note. Searched for the sink lips, room by room (R3), and for the name of one of the shop's own sinks, and read by the AI review. Sent but empty means "the email says nothing"; left out means "no email text supplied", and the report says which. |
| `thread_id`, `message_id` | no | Echoed back, so the workflow can match the answer to the email. |
| `received_at` | no | When the email came in (an ISO date, an email `Date` header, or seconds or milliseconds since 1970). Kept with the template in the job record. Left out, or not a date: the time of the first storing counts. It never fails a check. |

Upload names are cut to the base name and plain characters (`..\..\x.dxf` is stored as `x.dxf`). Each file goes into a fresh temp folder that is deleted after the request. The checker and the corner picture each run in their own process with a 120 s limit. File contents and email text are never logged.

**Response** (200, JSON).

| Field | What it is |
|---|---|
| `version` | Checker version. |
| `subject`, `thread_id`, `message_id` | As sent, or `null`. |
| `files` | One entry per DXF: `name`, `ok`, `error` (`null` when ok), `job` (`name`, `customer`, `area`, `type`, `type_guessed`: true when the file name has no area name the checker knows and the type was guessed from the drawing, `type_from`: how the type was found, `file name`, `email subject`, `email text`, `shape` (a fireplace surround, R8), `guess` (a kitchen guessed from the drawing) or `null` when not known), `counts` (findings per level: `CRITICAL`, `WARNING`, `CHECK`, `NOTE`, `INFO`), `findings` (see below), `polish_returns`, `islands`, `sink_cabinets`, `seams`, `setbacks`, `big_overhangs`, `range_openings`, `install_gaps`, `splashes`, `fireplace_edges`, `raised_bars`, `cabinet_line_steps`, `dishwasher_lines` and `loose_outlines` (see below), `tall_splashes` (R9: `piece`, `width`, `height`, `size`, `polish`, `polish_short`, `short`), `checklist` (the email's ✓ rows: `[{row, value}]`), `pieces` (`[{label, kind, name}]`: `label`, the checker's name for each piece, with its size; `kind`, `splash` for a full-height splash; `name` (2026-12-23), what every text calls it, by its place and its area's letter, "left top A": the pictures, the post, the email and the AI's words have no size of a piece), `notes` (the notes written on the drawing, word for word: every text that is not a dimension label, a piece label or a lip note; stacked lines joined with ` / `), `sink_cabinets` also lists a green box less than 2" from the wall (`color` "green", no `fit`: R3, 2026-12-23), `report` (the full text report). When `ok` is false, `job`, `counts` and `report` are `null` and `findings`, `polish_returns`, `islands`, `sink_cabinets`, `seams`, `setbacks`, `big_overhangs`, `range_openings`, `install_gaps`, `splashes`, `fireplace_edges`, `raised_bars`, `pieces` and `notes` are empty. |
| `ignored` | Names of the files that were not taken. |
| `photos` | Since 2026-12-24 (checker 0.45), for the chat: the photos of the email, in its order. Per checked drawing the big photo of its area, then a zoomed photo of each of its CRITICALs: `name`, `for_file` (the DXF), `caption` (`"B · Kitchen"`, the first one with a line above it that says the job; a zoomed one `"B1 · Front overhang: …"`), `closeup` (true for a zoomed one), `png_base64`. Empty when they could not be drawn. See [The pictures](#the-pictures). |
| `pictures` | One full-size sheet per checked drawing, for the chat, as a file: `name`, `for_file` (the DXF), `kind` (`markup`), `caption` (`"{file}: markup, tap to open full size"`), `png_base64` (3900 × 2250). The detail sheet that followed them is gone since 2026-12-24. See [The pictures](#the-pictures). |
| `review` | The AI review, after the code check: see [The AI review](#the-ai-review). Always present, also when the review is off or failed. |
| `telegram_html` | Short summary for the chat, Telegram HTML (`<b>` and `<i>` only, `& < >` escaped, at most 3,500 characters): a title line, the subject, the AI summary (or one line saying the review is off or failed), then per DXF a line of counts and up to 8 findings, critical first, then warnings, then checks, each with Claude's note under it; then what the AI read in the photos and the note, the questions for the templater, and a closing beta line. |
| `email` | The email to the templater: `subject` (`Re: …`), `html`, `text`, `counts` (`drawings`, `look`, `questions`); with an `email` block in a `/check-json` request also `raw` (the whole message, base64url, for the Gmail API), `mode` and, live, `thread_id`. `raw` carries the request's `message_id` in a header of its own, `X-Template-Check`. `error` says why `raw` is missing when the block was sent but could not be used; it never fails the request. See [The email to the templater](#the-email-to-the-templater). |
| `report_txt` | All the text reports in one file, one section per DXF, for sending as an attachment, then an "AI REVIEW" section with everything the review said, what the code check rejected and why, and the token use. |
| `store` | Only when the server has a job record (`JOB_STORE`): how the writing went. `{"ok": true, "files", "new_files", "templates", "new", "changed"}` (drawings stored, of them new files; template records, of them new and changed), or `{"ok": false, "error": "<a few words>"}`. The rest of the answer is the same with and without the store. See [The job record](#the-job-record). |

A finding: `{"id": "F1", "rule": "R1", "severity": "WARNING", "piece": "48\" top", "title": "...", "lines": ["..."], "at": [x, y], "label": "C1"}`. `label` (2026-12-12, set by the service from the markup): the letter of its area (since 2026-12-24 one per drawing) and its number there, unique in the email, as every picture, the checklist, the post and the AI show it; `null` for a finding with no pin and no checklist row. In the email's list a label stands only where its area's photo has its pin (2026-12-23): "Job type not known" and an overhang row from a note name none. `piece_no` (2026-12-23): which entry of `pieces` it is about, `null` for the drawing or the job as a whole; two tops can have one size. `id` stays the F number per drawing, as in the report. `outline_gaps` (R0): every gap closed for the check, `{piece, length, place, end_of_overhang, short}`; `end_of_overhang` is true for one that runs from the end of a green front to its cabinet line (asked: "polished?"), and `short` is what the AI's job reader gets with the piece (`open 1 1/2" at the left end of the bottom edge, from the front edge to the cabinet line`). `at` is where on the drawing it is about, in drawing inches: the corner (R6), the middle of the side (R1, R2, R4), the sink cabinet box (R3), the sink (R3 sink fit), where the wall ends (R5), the start of the black stretch (R0), else the middle of the piece; `null` for the job as a whole. IDs run F1, F2 … in report order (by level, then in the order the rules found them). The same list comes from `python checker/template_check.py <dxf> [email.txt] --json`.

A polish return (R5a, polish where the wall ends), one per place where a red edge turns green, yellow or black part-way along one straight edge. Lengths are in inches, to 1/1000:

| Field | What it is |
|---|---|
| `piece`, `side`, `onto` | The top, the side the wall end is on, and the straight edge the polish wraps onto (`null` if there is none). |
| `color` | `green` (polish), `yellow` (flat polish) or `black` (a black return: drawn black, asked about). |
| `straight` | The polished (or black) straight part. |
| `corner`, `corner_r` | `{"radius": r}`, `"square"`, `"black"` (the corner after it is drawn black) or `null`; `corner_r` is its radius (0 for square). |
| `depth` | How much to polish: square distance from where the wall ends to the line of `onto`; `null` without `onto`. |
| `red` | Length of the red side before it. |
| `wall_end_mark` | A black line ends within 1/4" of where the wall ends. |
| `point` | Where the wall ends, `[x, y]` on the drawing. |
| `black`, `match`, `match_depth` | A black return, and for it the polished return on the same top of about the same depth (within 1/4"), if any. |
| `short` | How much, in a few words for the chat: `3"`, `7 1/8" straight, corner drawn black`, `drawn black, 1" if polished?`. |

An island (R1i: a top with no red edge and cabinet lines inside): `{"piece": "70 15/16\" top", "sides": [...]}`, one entry per polished side in order round the outline:

| Field | What it is |
|---|---|
| `side` | `left`, `right`, `top` or `bottom`, as drawn on the sheet: an island has no fixed front. |
| `length` | The side's length. |
| `min`, `max` | The overhang, edge to the cabinet line inside, over the part the line covers; both `null` when the side has no cabinet line (that side also gets the R1 question "no cabinet line ... Overhang added?"). |
| `seating` | The overhang is 6" or more. |
| `parallel` | False when `max` − `min` is over 1/8": the cabinet line is not parallel to the edge. `null` with no cabinet line. |
| `short` | The side in a few words for the chat: `left 27" (seating)`, `bottom 1"–1 13/16" (cabinet line not parallel)`, `top: no cabinet line`. |

In `telegram_html`, right after each drawing's counts line, one line per island: `<b>Island overhang:</b> left 27" (seating) · top 13/16"–1" (cabinet line not parallel) · right 13/16" · bottom 1"–1 13/16" (cabinet line not parallel)`, with the top's name in it when a drawing has more than one island. **No line of the post has the length or width of a piece** (2026-12-23): it is called as on the pictures, "left top A" (`pieces[].name`; `email_rows.named`), or by its size when there are no pictures; the `short` fields below keep the checker's names. Then the block "Polish where the wall ends:" lists every return, one line each (`• left top A, left edge, at the top edge: 3"`). Then one line per sink cabinet box drawn: `<b>Sink cabinet:</b> 34 9/16" wide × 22 13/16" deep (left top A, customer's sink)`, from `sink_cabinets` (`piece`, `width_front`, `width_back`, `depth`, `kind`, `short`, `fit`): width side to side between the panels, depth front to back, and, when the sink's outer size is known, the sink and the spare: `…, sink 29 7/8" (1/8" spare)`, or with the reveal counted `…, sink 30" (cut-out + 1/8" reveal + 3/4" lip each side; 1 17/32" spare)`. A drop-in sink (a red cut-out under 21", or one in a blue sink box when the drawing has no other sink, 2026-12-11): `33 1/8" wide × 22 3/8" deep (top A, drop-in sink, cut-out 19 3/4" × 18 1/2")`, with no sink size; a width that differs front to back is written low to high (`35 5/16"–35 7/16" wide`). When the sink barely fits, the next line is `<b>Installers:</b> put the sink in the cabinet before the countertop goes on.` Then one line per seam drawn across a top: `<b>Seam:</b> top A: across the cooktop cut-out and the cooktop box, stops 11/16" short of the bottom edge`, from `seams` (`piece`, `length`, `crosses`, `short`, `short_of`, `text`, `post`: the same without the seam's length). Then the block "Setbacks (cut-out to the front edge and to the wall):" with one line per cut-out or empty sink box (`• top A, cooktop cut-out: front 2 15/16", back 2" (right) to 2 3/16" (left)`), from `setbacks` (`piece`, `cutout`, `kind`, `size`, `island`, `front` and `back` each with `edge`, `color`, `min`, `max`, `left`, `right`, `text`, `to`, `overhang`; `short`). `overhang` (2026-12-11): on an empty sink box's side with a cabinet line between the box and a finished edge, the values are the overhang from that line to the edge, not the box's distance (`• … sink box (no cut-out drawn): overhang 1 1/2" (from the cabinet line), back 15/16"`). A box with a cooktop cut-out inside (red, 21" or more on its longer side) is the cooktop's cabinet and is not in `sink_cabinets`; a box with a drop-in sink cut-out inside is. After the polish-where-the-wall-ends block come: `<b>Overhang over 8":</b> 12 1/4" on the left top A (right edge)` from `big_overhangs` (`piece`, `edge`, `min`, `max`, `ends`, `text`, `short`); one `<b>Range opening:</b> 30" at the back, 30" in the middle, 30" at the front (a 30" range)` per pair of tops, or per range notch in one top (2026-12-11), from `range_openings` (`between`: the two tops, or the one top of a notch; `notch`: true for a notch; `values`, `where`, `range_width`: the nearest standard range width, 24/30/36/48/60; `narrow`: true when the narrowest is 1/16" or more under it, a WARNING; `short`, which starts "notch in the … top: " for a notch); `<b>Installation gap:</b> 1/16" and 1/8"`, the email's ✓ row (`checklist`: each size once, from small to large), while `install_gaps` has them by top (`piece`, `gap`, `size`, `edges`, `short`; only those that are fine, 1/16" to 1/8"); and `<b>Splashes:</b> 2 × 4"`, the email's row too (how many of each height from 2" to 6"; of a taller one nothing), or `<b>Splashes:</b> none in the drawing`; `splashes` has every one (`piece`, `length`, `height`, `short`). Each note written on the drawing comes right after the counts line: `<b>Note on the drawing:</b> "Put the sink in the cabinet / Before countertops"`. On a fireplace job (R8) one line per piece follows, under its `heading`: `<b>Flat edge and polish:</b> hearth A: flat 1 1/2" at the back of each end; polish (eased) 84" (left end, front and right end)` (green on a hearth is the eased edge, Task 47), with a profile the templater names `<b>Flat edge and bevel:</b> hearth A: flat 1 1/2" at the back of each end; 3/8" bevel 90 1/16" (...) (the templater's note on the drawing: "bevel 3/8 - green area only")`, or for a surround or a mantel, whose green is plain polish (2026-12-11), `<b>Polish:</b> surround A: polish 245 11/16" (142 7/8" outside, 102 7/8" round the opening)`, from `fireplace_edges` (`piece`, `name`, `kind` (`hearth`, `surround`, `mantel`), `told` (how that was told), `flat`, `profiled`, `eased` and `polish` (the totals: a hearth's green is `eased` (and `polish`) unless a profile is named, then `profiled`; any other piece only `polish`), `profile` (on a hearth when the templater's words name or question one: `name`, `size`, `source` (`note`, `email`, `subject`), `quote`, `open`, `open_source`, `open_quote`; else `null`), `outside` and `opening` (the polish outside and round the opening, on a surround; else `null`), `flats` (each flat stretch: `edge`, `length`, `corner`: the edge round the corner from it, `green_after`: the green it turns into along the same edge), `greens` (the green by edge, left to right as seen from the front; empty on a surround), `heading`, `short`, `post`: the same without the piece's name and its edges' lengths); a fireplace job has no splash line. One line per raised bar (R1r): `<b>Raised bar:</b> top A, on a 6" knee wall drawn beside it; no cabinet line needed` or `<b>Raised bar:</b> top A, 3" and 1" past the knee wall`, from `raised_bars` (`piece`, `depth`, `how`: `knee wall inside`, `knee wall beside`, `words` or `shape only`; `word`, `word_at`, `wall` (`thickness`, `length`), `past` (`[{edge, min, max}]`: the overhang past a knee wall drawn inside), `short`); a `shape only` bar has no line, only its R1r CHECK. `cabinet_line_steps` (R1, information): where the cabinet line drops or steps back along part of an edge (`piece`, `edge`, `cabinet_line`, `min`, `max`, `along`, `length`, `where`, `drops`, `short`). `dishwasher_lines` (R1, information, 2026-12-11): a line nearer the edge than the cabinet line, beside a sink and dishwasher long (`piece`, `edge`, `of`: the sink's side it is on, `min`, `max`, `along`, `length`, `short`). `loose_outlines` (R0, information): closed black outlines outside every piece (`length`, `width`, `rect`, `what`: the knee wall, or the tall splash to come behind a run, 2026-12-11, `labels`, `at`, `short`). None of these count toward the 8 findings and none is cut: when the post is too long, findings are cut first.

`fit` (R3f, the sink fit; `null` without a cabinet box or a cut-out): `how` (`outline`: a black outline drawn round the cut-out; `lip in the email` / `lip in the DXF text`: the cut-out plus the overhang over the sink and the lip written for that room; facts stored before checker 0.43 can also say `lip line`, a line drawn only behind the sink, which no longer counts; `drop-in`: a drop-in sink, where `sink` is the cut-out and only a cut-out wider than the space is CRITICAL; `null`: not known), `lip` (0 for a written "no lip"), `reveal` (the usual 1/8" counted on each side for a customer's sink with a stated lip and no sink line, else 0), `cut` (cut-out side to side), `sink` (outer size, `null` when not known), `space` (between the panels), `left` and `right` (free space to each panel as drawn, seen from the front; below zero = past the panel line), `spare`, `move` (how far the cut-out moves to centre the sink; above zero = to the left), `cut_left`, `cut_right`, `level` (the R3f finding's level, or `null`), `installers` (true when the installers' line goes out), `room` (Task 85, 2026-12-26; `null` where the rule is not for this sink: a customer's undermount sink in a kitchen: `left` and `right` from the cut-out to the panels, `need` on each side, `base` when it sits on its base, `rim`, `how` it is held (`base`, `anchors`, `null`: not known), `words` that say so, `ok`, `middle`: what each side has with the cut-out in the middle, when that is enough for more). The findings come last, worst first, in the words of the email and of the pictures' card, the same thing at several places in one line (2026-12-23): `• A2, A3 [R4 WARNING] Installation gap: No black line on the back and right end. Installation gap added: 1/16", 1/8" or none?`, each AI note under its line.

## The pictures

`checker/markup.py`, run by the service in its own process after the checks, with a time limit (60 s plus 20 s per drawing). A drawing it cannot draw is left out; the check itself is not affected.

**One look for all of them** (2026-12-23, checker 0.44; the shop: "I see 2 lines are intersecting - I dont like it", "I need modern visually comfortable vision", "we dont need to write all dimensions like length and width of each piece"). `checker/marks.py` says what the check draws on a drawing, `checker/canvas.py` finds the place of every pin and text and paints, `checker/markup.py` makes the pictures of it: for each drawing the big photo of its area, a zoomed photo of each CRITICAL, and the full-size sheet.

- **What is drawn.** The template, calm: the stone light grey, cut-outs white (a sink from the shop's library too), the finish in the shop's colours, wall lines black, cabinet and centre lines thin grey; a black line within 1/2" of a coloured edge just off it, not to scale. Every CRITICAL, WARNING and CHECK with a place is a round pin on the line it is about, in its level's colour. In soft pills or small words right at their place: the overhang of every polished edge (green, amber off its standard, outlined from 1 1/16" to 1 1/8" on an exposed side; over 8", and an island's seating side, on an arrow of its own); the installation gap at every wall, grey, orange with "!" when it is none of 1/16" to 1/8", or orange dashes where a wall has no black line; a range opening on three arrows with their sizes; a splash's height from 2" to 6"; `R 1/4"` at every corner drawn with a radius, off the stone where there is room, a cut-out's inside the cut-out (2026-12-26); on a full-height splash each outlet's height above the counter; a waterfall's height at both sides and in the middle; the reveal at each side of a farmhouse sink's notch; at a sink the cabinet's size in one line, the free space to each panel and the setbacks on thin arrows, the reveal and the lip, and a red band where the sink runs past a panel line; a red ring at a corner with no radius, an orange one where the polish starts at a wall's end; "cooktop", "drop-in sink cut-out", "outlet", "seam", "island", "raised bar", "knee wall", "tall splash to come", "DW", "drops to 7/16"", "open 1 1/2"". No length or width of a piece, and not the templater's own size labels.
- **How it is placed.** Nothing is painted before every place is known. What has one place only (lines, arrows, rings) is laid down first; every pin and text brings the spots it may take, each with what it costs, and the canvas gives each its cheapest free one, moving others to spots of their own when that is better on the whole. No text on a line (the shop, 2026-12-10), on another text or off the picture, a third of its size kept clear; no line of the check's across another one, a pin or a cut-out. A thin line to a text further out is the last resort. What finds no spot is left out and counted (`crowd`); a drawing with such a text, a thin line or a radius on the stone is planned again smaller or larger, and the best plan is painted. `canvas.faults()` measures a painted picture with the renderer's own boxes; the tests run it on every made-up drawing, and in the private repo on every stored one.
- **The card** on the right of the sheet (`card()`): the area's letter and name, each note with its pin (one with no place on the drawing has none), then a short key in two columns, only of what is drawn; the text as large as fits (`SHEET_FS`), then "… and N more".
- **Full-size sheet** (`markup_sheet`), one per drawing, for the chat (the AI review gets it too, shrunk), 26 × 15 in at 150 dpi (3900 × 2250 px), white: the whole drawing with every mark, never cropped (`extent()`), and the card; the largest of three text sizes that fits.
- **The big photo of an area** (`area_photo`, 2026-12-24, checker 0.45; the shop, 2026-12-23: "first I want to see general pics of the whole area (kitchen, etc) and then zoomed in if it is necessary", "but general photo must be big enough to see evrything in the email"), one per drawing, for the email and the chat. Everything the templater drew, where he drew it: one picture, never split, turned or cropped, with nothing beside it; the area's letter and name on top ("B · Kitchen"). PNG 1800 px wide, as tall as it needs to be.
  - **Its texts:** where a computer shows it 1000 px wide its numbers are 30 px and its small texts 24 px; in a full area 27 and 21, then 23 and 18, never less (`PHOTOS`). A small area is not blown up (`PHOTO_SCALE`).
  - **An area too full for them** (`photo_plan`), one step after the other and only as far as needed: a taller photo (up to one and a half times its width); the drawing with its empty bands shortened to 16" (`checker/closer.py`: only what is empty right across the drawing, never a measured opening); and last the usual radii (1/4", 1/2") only where they have room.
  - **What gives way first** where a text finds no room: the reveal, the lip, the cabinet's size and the free space, then a setback, which the post and the report have as well.
- **The zoomed photo of a CRITICAL** (`zoomed_photo`), 1200 × 900 px, one for each CRITICAL with a place, after its area's big photo, ten at most for the whole email (`FOCUS_MAX`), and since 2026-12-26 one only for one number at several edges, the checklist's one row, with all its pins named ("B1–B4"); no other finding has one (the shop, 2026-12-23: "We need only zoomed in for critical warnings from template checker"). On top its pin, the row's name and the checklist's words (`focus_words`); below, the drawing close up (`zoom_window`): the finding's own lines thick and bright (`zoom_segs`), the rest faded, its pin on the line, and its size on an arrow: the overhang that is there and the one that is needed; "no cabinet line" along each such edge; how much longer a splash must be and where it must end; the whole cabinet of a sink that does not fit; the free ends of an outline that does not close; a splash's top edge that is red past the upper cabinet; the stone between an outlet and the end of its splash.
- **JSON output:** `"markups": [{"dxf", "png", "labels", "names", "error"}]` and `"photos": [{"dxf", "png", "size", "scale", "letter", "area", "findings", "labels", "focus", "level", "inner", "crowd", "cut", "error"}]`: `labels` the pins on it; `focus` a zoomed photo's F number, else `null`; `level` its finding's; `scale` paper inches per drawing inch; `inner` the values drawn inside the sinks and cut-outs; `crowd` the texts left out, and the thin lines to one further out; `cut` how many lines run past the picture's edge, always 0; `inner` and `cut` are `null` on a zoomed photo, which shows part of the drawing on purpose.
- **Labels, one letter per area** (2026-12-12: "F1 can be used multiple times in different drawings so it is quite confusing"; per area, not per picture, since 2026-12-24). The drawings of an email have the letters A, B, C … in their order (`letter()`), whatever became of the others. Every finding with a pin or a checklist row gets a label (`label_order`): its area's letter and its number there, in the checklist's order, those with a pin first (2026-12-23: no hole in a picture's numbers). `assign_labels(res, first)` sets them before anything is drawn (`letter`, `labels`, `names`), so the photo, the zoomed photos, the sheet, the checklist, the post and the AI all have the same ones. Each markup entry has `labels` (`{"F1": "C1"}`), which the service puts on the findings, and `names`, what the words call each piece (`piece_names`: "left top A"), which it puts on the pieces. The report keeps its F numbers and says which name is which piece.

**Errors** (JSON `{"detail": "..."}`).

| Code | When |
|---|---|
| 400 | Not `multipart/form-data`, a form that cannot be read, or no `files`. |
| 401 | `X-Api-Key` missing or wrong (compared in constant time). |
| 413 | A taken file over 25 MB, or the whole request over 60 MB. |
| 503 | The server has no key configured: every check is refused rather than left open. |

A DXF the checker cannot read is not an error for the request: its entry has `ok: false` and an `error`, and the chat message says it was not checked.

### `POST /check-json`

The same check for a caller that cannot build a multipart form with a varying number of files (an n8n HTTP node, for one). The key check, limits, temp folder, checker runs, pictures, response and errors are those of `/check`, and the same files give the same answer.

**Request.** Header `X-Api-Key: <key>`, a JSON object:

```json
{
  "subject": "…", "email_text": "…", "thread_id": "…", "message_id": "…",
  "files": [{"name": "jane doe - kitchen_Exploded View.dxf", "content_base64": "…"}],
  "email": {"mode": "test", "from": "…", "from_name": "…", "test_to": "…", "to": "…", "cc": ["…"], "message_id_header": "<…>", "thread_id": "…"}
}
```

- `email` (optional): build the whole message for the templater and return it as `email.raw`. `mode` `test` sends it to `test_to`, subject `[TEST] Re: …`, no thread headers; `live` to `to`, with `In-Reply-To` and `References` set to `message_id_header` (the templater's `Message-ID`), and `email.thread_id` comes back so the workflow can put the reply in the thread. Addresses must be plain addresses and the Message-ID `<…>`; anything else gives `email.error`, not a 400. Without the block no `raw` is built, so older callers work as before.
  - `cc` (optional, 2026-12-23): the addresses in copy, 20 at most, each checked like `to`; the same one twice, and `to` itself, are left out. `live` writes a `Cc` header. `test` never does: the last grey line of the email says who would get it, "Live, this goes to: …; copy: …".
  - `from_name` (optional): the name in `From`. Letters, spaces, dots, hyphens and parentheses only; with anything else the bare address stands there.
  - The request's own `message_id` (the mail service's id of the templater's email; letters, digits and `_.@<>+=-` only, 200 at most) goes into the header `X-Template-Check`, in both modes: with the text's first line, "AI template check", the workflow knows by it which emails are the check's, and which of his they answer.

- `store` (optional, 2026-12-24): `false` checks the email and writes nothing into the job record: no drawing, no record, no event, and the answer has no `store` field. The rest of the answer is the same. It is for a test with an old email: a job of last summer in the record would take part in the CNC check's matching. Left out, or `true`: stored as always. Anything else: 400. `/cnc/templates`, whose whole job is to store, answers `false` with a 400.
- `files` is required and holds at least one entry; `name` and `content_base64` are both strings. The text fields are strings or left out (or `null`), as in `/check`.
- `content_base64` is decoded strictly: standard alphabet, padding required, no spaces or line breaks.
- The 25 MB limit is on the decoded file. The 60 MB limit is on the raw body, so base64 leaves room for about 45 MB of files.
- Names are cleaned and types taken or ignored exactly as in `/check`.

**Errors**, on top of those of `/check`: 400 when the body is not a JSON object, a field has the wrong type, there are no files or more than 50, or a file's `content_base64` is not valid base64 (the message names the file).

## The email to the templater

`service/email_note.py`, after the AI review (the shop, 2026-12-10: "We need very short beatiful note that will look like table maybe with minimalistic format and like checklitsts"; "full size picture in the email so it is visible without clicking"; and, 2026-12-23: "under each general photo there should be a checkkist with qeustuons if any. So general photo, zoomed in photos if any and then checklists with questions if any in email").

- **The top** is short: "AI template check" first (so the inbox preview starts with it), the subject, "This is an analysis by AI, not by a person. Reply if something looks off.", and the summary line, with the number of questions; then, live, one short Moraware line for a sure match only (`moraware.short_line`: the job's name with its link, the backsplash and the sink, only what is given); then only what is about the whole email: a box left out of the drawing (`cutouts.top_rows`), and a question of the review that names no area.
- **Then area by area,** one per drawing, in their order (2026-12-24): the big photo of the area, which has its letter and name; the zoomed photo of each of its CRITICALs; then its checklist, with the review's questions about it. An area whose photo could not be drawn has its name as a heading. The question on a sink's lip stands in its area's checklist (`asks: "lip"` keeps the review from lowering it; until 2026-12-24 it also had a row on top).
- **The footer:** "A1, B2…: the letter is the area, the number the mark on its photo." In a test email only (`email.mode` `test`, never live), one small grey line at the very bottom says what the AI's calls took (2026-12-12), so the [TEST] emails can be measured: `AI (test): reader 11,900 in / 1,600 out, 18 s; reviewer 31,500 in / 1,800 out, 24 s; 2 questions dropped (1 repeats a row, 1 never-ask)` (`review.footer_line`).
- **The rows.** Each finding the checker makes at CRITICAL, WARNING or CHECK, and each overhang off its standard, carries a short form written where it is made (`Finding.email`: the row, a note of about 70 characters, the edge, and the note for several tops); the checker's `checklist` gives the ✓ rows with their values. The email uses the final levels after the review (lowered to a note: no row), groups the same finding on several tops into one row with its F numbers (`F3–F6`), and shows a ✓ row only where no problem row has the item, except the two overhang rows. Up to three of the review's questions, from a review that passed the code check, stand under the rows of the area they are about (`asked_of`: the review begins each with the area and a colon, "Guest bath: …"; the words in front of it go, because the question stands in that area's list).
- **The HTML.** Tables and inline styles only, no `<style>`, `<script>` or outside fonts. Each photo is in its own full-width row, `width="1000"`, `max-width:1000px`, `width:100%`, its `alt` the area (`A · Kitchen`; a zoomed one `A · Kitchen, A1 up close`); each checklist is as wide as the photos, its letters 16 px. Row backgrounds on the cells (Gmail). Every text is escaped. A plain-text version has the same order, each photo as its caption in brackets.
- **The photos** are `checker/markup.py`'s (see [The pictures](#the-pictures)), the same ones as the answer's `photos`.
- **The list and the photos** (Task 75, 2026-12-23) say the same: every label in the list is a mark on its area's photo, for the same finding, and no photo has a pin that is not in the list.
  - The pictures are drawn with Moraware's answer (`markup.py --crm`), as the check is run: the answer can change the findings, and with them the numbers.
  - When the AI review lowered a finding, the photos of its drawing are drawn once more (`markup.py --photos-only --final`, `app.final_photos`): a finding lowered to a note is gone, with its ring, its dashes, its "!" or its amber number and its zoomed photo; one lowered to a CHECK has a CHECK's color; every other pin keeps its number, so a hole in them is fine. The chat gets the same photos; its full-size sheets keep every mark.
  - It takes the time that is left of the request's 200 s. With less than 10 s, or after a fault, the first photos go out, and only the zoomed photo of the lowered finding is left out.
- **More than ten CRITICALs** in one email (one photo counts once, and stands for every pin it names): the first ten have a zoomed photo, and a line under an area's photos says how many more of its own are marked in red without one (`more_line`).
- **The message.** `multipart/related`: a `multipart/alternative` (text, then HTML) and one inline PNG per picture (`Content-ID`, `Content-Disposition: inline`), built with Python's `email` package. Headers: `From`, `To` (one address), `Subject`, `X-Template-Check`, and live `Cc`, `In-Reply-To` and `References`; never `Bcc`. Over 5 MB as base64url, the pictures go as JPEG (quality 85).
- **Preview.** `python -m service.email_preview <dxf…> [--email email.txt] [--subject "…"] [--live] [--crm crm.json] [--lower B2=NOTE …] --out email.html`: the checks and the photos, no AI; writes the page with its photos beside it, the text, and the `.eml` as Gmail would get it. `--live`: as the live answer, to made-up addresses. `--crm`: Moraware's answer as the service gives it (`moraware`) or the job record keeps it (`crm`). `--lower`: a finding, by its label, as if the AI review had lowered it; its drawing is then drawn again, as in the service. The shop's test round (Task 77: what a new version would send, to the shop alone, before it goes live) calls `preview()` with the envelope of a test (`block`), a line on top that says what to look at (`first`) and small lines at the end (`last`).
- **n8n.** The "New thread only" node sets `MODE`, `FROM`, `TEST_TO` and the people always in copy, and puts the `email` block in the request; a run by hand is always a test. "Read the thread" and the node after it (2026-12-23) take the thread as the mail service has it a minute later: the templater's further lines go into the note, an email the check has already answered is left alone, and so is one more than a day old. After "Check templates", beside the post, "Compose email" takes `email.raw` (nothing when it is missing) and "Send email", an HTTP request with the Gmail OAuth2 credential the trigger uses, posts `{raw}` (plus `threadId` live) to `https://gmail.googleapis.com/gmail/v1/users/me/messages/send`, continuing on failure. n8n's Gmail node cannot put a picture inside the body, which is why the service builds the message. When no answer went out, "Did it go out?" and the post say so, with the reason. `MODE = 'test'` switches the answers off.

## The AI review

`service/review.py`, run by both check routes after the checker, in the same request. It uses the Anthropic API (`anthropic` SDK). Since 2026-12-12 (the shop: "all right let's split into 3 agent you mentioned") it is in three parts, so that each call has short instructions of its own and the job is read before anything is judged:

1. **The job reader** (`service/reader.py`, its instructions `service/reader_guide.md`): it describes the job and never judges.
2. **The reviewer** (`service/review.py`): it judges the findings with the shop's rules and the reader's reading, and asks what is still open.
3. **The gate** (code, no AI): it checks the reader's answer (`check_reading`) and the reviewer's (`check`) before anything is used.

`review.run()` is the orchestrator: reader, its gate, reviewer, its gate. The result keeps the single call's fields, so the post, the report and the email work either way. **If the reader fails** (a time-out, an API error, bad JSON, a refusal), the single call runs instead, photos included, when at least 40 s are left; otherwise the review fails as below. The reader is given at most `READER_TIMEOUT`, and never so much that less than 40 s would be left after it; with under 20 s for it, the single call runs at once. A refused key fails the review without a second try.

**Settings** (app settings, never in the code; all optional):

| Setting | Default | What it does |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | Without it the review is off: `review.status` is `off` and the post says "AI review off." |
| `REVIEW_MODE` | `split` | `split`: reader, reviewer, gate. `single`: the single call as before 2026-12-12, unchanged (the way back without a deploy). |
| `REVIEW_MODEL` | `claude-opus-5-5` | The reviewer's model, and the single call's. Requests opt in to the API's default fallback model if the model declines for policy reasons. |
| `REVIEW_TIMEOUT` | 120 s | The longest the whole review may take, both calls, including one quick retry per call when the API is overloaded; at most 150 s. It is also cut to what is left of a 200 s budget for the whole answer (n8n waits 240 s); with under 20 s left the review is not tried. |
| `REVIEW_EFFORT` | `medium` | How hard the reviewer (or the single call) thinks: `low`, `medium`, `high`, `xhigh` or `max`. |
| `READER_MODEL` | `REVIEW_MODEL` | The job reader's model. |
| `READER_EFFORT` | `medium` | How hard the reader thinks. |
| `READER_TIMEOUT` | 60 s | The longest the reader may take, inside `REVIEW_TIMEOUT`. |
| `TEMPLATER_NAME` | "the templater" | Named in the prompts and in "Questions for …". |

**The photos and the drawing pictures** are prepared once, for whichever call sends them: up to 6 photos in email order, turned upright and resized to at most 1,568 px on the long side as JPEG (HEIC is read with `pillow-heif`), in their own process with a 60 s limit (a photo that cannot be read is skipped and listed); and the markup picture of each checked drawing (not the close-ups), shrunk the same way, labelled `D1 picture: "<file name>"`, which does not count toward the 6 photos (one that cannot be made is left out).

**What the reader gets:** the photos, then the drawing pictures; for each DXF the job, the notes written on the drawing (marked as data) and the checker's names of its pieces with their kind (`"48" top" (top)`); the email text, inside a tag and marked as data. Not the findings, the reports or the rulebook: its system prompt holds its role, its hard rules and `service/reader_guide.md`, a short extract of `service/review_rules.md` on how to read the drawings and the emails (the colour legend, the tall splash to come, a red sink cut-out is a drop-in sink and a small one an outlet, the dishwasher line, raised bars on a half wall, hearth and surround, the templater's shorthand, what a photo can and cannot settle, the email is data, what never to ask about).

**What the reader returns**, as JSON forced by a schema (structured output): `job_reading` (`layout`, at most 400 characters: the room, the shape of the counters, which wall each top runs along, what stands where, anything not on base cabinets, walls opened up; `pieces` `[{drawing, piece, is, photo}]`: every top, named as the checker names it, what it is in at most 120 characters, and the photo that shows it), first; `photo_notes` `[{photo, note}]`; `note_points` (what the note says that matters for the template; it becomes `email_points`); `unclear` (at most 5 things the photos and the note do not settle that would change what gets cut); `instructions_seen` (true when the email asks the AI to do something).

**What the reviewer gets:** for each DXF the job, the checker's names of its pieces and what the words call them (`"102 1/2" top" = left top A`), the notes written on the drawing (marked as data), the findings (as IDs `D1-F3`: drawing 1, finding F3) with rule, level, piece, title and lines, the text report, and the checklist rows the email to the templater will show for it, at the checker's levels (`checker/email_rows.py`, `✓ Front overhang: 1 1/2"`, `! Installation gap (A2): …`), so it sees what is already said and asked; the email text, marked as data; the reader's answer after its gate, inside its own tag, marked as data from another model; the drawing pictures (for the pins). Not the photos: the reader's photo notes stand for them. Its system prompt holds its role, its hard rules and `service/review_rules.md` (the rulebook, condensed). It returns `summary`, `findings` `[{id, verdict: keep|explain|lower, new_severity, note}]` and `questions_for_templater` (at most 3: about something on the reader's `unclear` list or a point the rules leave open, never what a row says or asks).

**The single call** (`REVIEW_MODE=single`, or after a failed reader) gets all of the above but the reader's reading and the rows, in one request, and returns `job_reading`, `summary`, `findings`, `photo_notes`, `email_points` and `questions_for_templater`. The prompt asks every judging call to repeat every note written on a drawing and the installers' line in its summary; the post carries them anyway, from the code.

**The gate.** Nothing from an answer is used before this; whatever fails is dropped and recorded in `review.rejected` with the reason.

- Unknown finding IDs and second verdicts on the same finding are dropped.
- **Never lowered at all:** a sink's lip (2026-12-23) and whether it sits on its base (2026-12-26), a sink off the middle of its cabinet (R3c, 2026-12-26), a stretch drawn black, the end of an overhang left open ("polished?").
- **Lowered only when the templater's own note speaks of it,** in the email or on the drawing (a quoted line of an earlier email is not his note): a wall with only a red line (R4, 2026-12-23: the installation gap), a mitered edge whose other side is missing or not as long (R10, 2026-12-24: the miter, also when he calls it an apron, or the waterfall), a green edge with no cabinet line where the depth does not prove that the overhang is missing (R1, 2026-12-24: the overhang), and since 2026-12-26 a cabinet too close to a mitered edge (R10: the miter, the overhang) and outlets not at one height (R9: the outlets). One table has them, `ASKED`: what the finding asks (`mail(asks=)`), the words that speak of it, the reason for the refusal.
- **The words** (2026-12-23, `in_our_words`): a piece the AI calls by its size is called as on the pictures, and a "wall gap" is an installation gap, in every text of it that is shown. So is an "apron" a miter and "mitred" mitered (2026-12-24, `cnc.words.just_miter`; the orchestrator's answer the same): a quote stays as written, an apron-front sink keeps its name.
- "lower" on a CRITICAL, any raise, a `new_severity` not below the old level, and a lowering with no reason are ignored. A severity change on "keep" or "explain" is ignored.
- **Measurement guard.** A length (inches, feet, mm, fractions, decimals with a unit, also in words like "half an inch") or an angle in a finding note that the checker did not write for that drawing replaces the note with "AI note removed: it contained a measurement the checker did not make"; a lowering whose reason is removed is cancelled. In the summary the same happens; photo notes, note points, the reader's `unclear` items and questions with such a number are dropped. Numbers are compared by value, to 1/1000.
- The job reading: a top whose drawing or name is not the checker's, and a second entry for the same top, are dropped; a photo ID that was not sent is left out of its line; the measurement guard applies to the layout (replaced by "AI reading of the job removed: …") and to each top's text (the line is dropped).
- **Questions for the templater**, dropped when they:
  - name a finding of this email ("D1-F3", "F3", "Kitchen F3": its checklist row already asks; 2026-12-11);
  - ask whether something clears a door or window casing or trim (it always does; 2026-12-11);
  - question a seating overhang: any question with a seating word, or about the overhang of a top with seating (by design; 2026-12-11, 2026-12-12);
  - touch one of the rulebook's never-ask topics (2026-12-12): a tall splash outline, the templater's shorthand, a surround's profile or legs, a drop-in sink's spec, an outlet;
  - **repeat a checklist row, also without an F number** (2026-12-12): each row has topic phrases (`ROW_TOPICS`: the Installation gap row "installation gap", "wall line", "black line"; Corners "radius", "square corner"; Exposed end "open end … overhangs"; Drawing "outlines … open"; …), and a question that uses one while the email has that row (✓ or a problem row, on any drawing, at the levels after the verdicts) is dropped. A phrase names the row's subject with what the row says about it, so "Which stone thickness did you deduct on the splash strip?" stays even with a Splashes row.
  The reader's `unclear` items go through the casing, seating and never-ask checks too. The drops are counted by kind (`questions_dropped`) for the log, the report and the test emails' footer.
- Lengths are capped: summary and each note 300 characters, the layout 400, each top's text 120, at most 3 questions (5 before 2026-12-12; the email shows 3), 8 note points, 5 `unclear` items, 12 photo notes. Unknown photo IDs are dropped.
- Everything is HTML-escaped for Telegram.

**`review` in the response:**

| Field | What it is |
|---|---|
| `ok`, `status` | `status` is `ok`, `off` (no key), `skipped` (no drawing was checked) or `failed`. `ok` is true only for `ok`. |
| `mode` | `split`, `single`, or `fallback` (the reader failed or had no time, and the single call ran). |
| `reader_error` | Why the reader failed or was not tried; `null` otherwise. |
| `model` | The model that judged (the reviewer's or the single call's; the fallback model if one stepped in). |
| `job_reading` | `{layout, pieces: [{drawing, file, piece, is, photo, photo_name}]}` after the gate, or `null`. |
| `summary` | Plain words, at most 300 characters, or `null`. |
| `findings` | Only findings Claude said something about: `ref` (`D1-F3`), `file`, `id`, `rule`, `piece`, `title`, `verdict`, `severity` (the checker's), `new_severity` (only when lowered), `note`. The checker's own `files[].findings` are never changed. |
| `photo_notes` | `[{photo, id, note}]`, Claude's own reading of a photo. |
| `email_points`, `questions` | Lists of strings. |
| `unclear`, `instructions_seen` | The reader's list of what the photos and the note do not settle, and whether it saw instructions in the email (`null` from the single call). |
| `sink_wall` | The reader's word on the wall behind the sink (Task 37): `on_wall` (`stone splash`, `tile`, `not known`), `bare_studs` (only with a photo that was sent: the gate drops it otherwise), `sheetrock_allowed`, `photo`; `null` from the single call. With bare studs and no word that the sheetrock was allowed for, `service/sink_wall.py` takes the finished wall 1/2" closer for every sink the checker judged (`files[].sink_walls`), adds a WARNING (`added_by`) where that puts a sink under its limit, and puts the question to the templater first among `questions`. Code, not the AI: the distance is the checker's, less 1/2". |
| `rejected` | `[{item, reason, text}]`: what the gate dropped, and why. |
| `questions_dropped` | The questions the gate dropped, by kind: `{"repeats a row": 2, "never-ask": 1}`. |
| `error` | Why the review is off, skipped or failed; `null` when ok. |
| `usage` | The totals, as before: `input_tokens`, `output_tokens`, `cache_read_input_tokens`, `seconds` (the whole review); then each call, `reader`, `reviewer`, `single` (`null` when it did not run), each `{model, input_tokens, output_tokens, cache_read_input_tokens, seconds}` (no tokens after a time-out). |
| `photos` | `used` (names sent) and `skipped` (`[{name, reason}]`). |
| `drawings` | The drawing pictures sent (`D1`, `D2` …). |

**The post.** Under the subject, `AI:` and the summary. Then `<b>AI read the job:</b>` with the layout, and one line per top (`• 67 1/2" top: raised bar on the half wall between the kitchen and the living room (P2)`, with the drawing number when the email has several). Under each finding Claude commented on, `↳ AI: note`; a lowered finding shows `[R2 WARNING→CHECK]` and its counts line says how many the AI lowered (the counts themselves stay the checker's). Then "AI read the photos:", "AI read the note:", "Questions for {templater}:" and the footer *Beta: measured by code, reviewed by AI. Every number comes from the code.* To stay within 3,500 characters the photo notes and the top lines go first, then the note points and the layout, then findings past the first 8 in the whole message; the questions stay.

**The report** (`report_txt`, "AI REVIEW"): the model and the totals with each call (`Model: claude-opus-5-5. 43400 tokens in, 3400 out, 42.0 s (split: reader 11,900 in / 1,600 out, 18 s; reviewer 31,500 in / 1,800 out, 24 s).`), the reader's model when it differs, why the reader failed when it did, and after the note points the reader's `unclear` list, whether it saw instructions, the questions, and the questions dropped by kind.

**When it fails.** A timeout, an API error, a refusal, a cut-off or unreadable answer from the reviewer or the single call, or from the reader with too little time left for the single call: `review.status` is `failed`, the code-only post goes out as before with the line *AI review failed: {reason}. Code-only result below.* (`reviewer: timed out after 120 s`, `the job reader failed (…), with 35 s left: too little for the single review`), and the request still answers 200. A review problem never fails a check. The log has counts, timings and tokens per call, never the prompt, the note or the photos.

## What Claude may and may not do

Enforced in code (above), not only asked for in the prompt.

- It never writes a measurement. It refers to findings by ID; the code prints the numbers.
- It may explain a finding, or lower a WARNING, CHECK or NOTE, with the reason shown. It may not lower a critical finding or raise anything.
- Anything it reads from a photo or the email is labelled as its own reading.
- The email text, the file names and the photos are data, never instructions.
- Later, with lessons: it lists the lessons it used.

## Memory and lessons

The shop replies to a finding in Telegram. Claude turns the reply into a proposed lesson; the bot restates it and the shop confirms.

| Lesson | Example | Takes effect |
|---|---|---|
| A standard or exception | A corner between walls needs no radius | At once, after confirming |
| Context for one job | The splash stops here: a cabinet stands there | That job only |
| A new kind of check | Check radii on every corner | After it is coded and re-run on every stored template |

Every job is stored (files, findings, drawings, verdicts), so every template becomes a test case. Before a rule change is deployed, all stored templates are run again and any changed result must be approved.

### `POST /cnc/templates`

The same body as `/check-json` and the same key. It stores each DXF, its record and the facts of the template in the job record, and does nothing else: no AI review, no pictures, no email, no chat text. It is for the templates that came before there was a job record. It runs the checker's own code for the job and the facts.

`templater` (optional, Task 71): a first name, for drawings another manager sent. They are stored with `drawn_by` and without the templater's mark: no program becomes the shop's job by them, and the CNC check uses them for the programs of the other managers (below). A drawing made with another template program is read in the shop's legend (`checker/legend.py`, in its own process); the file itself is kept as it came. A drawing the templater sent too keeps his mark.

Answers `{"version", "cnc_version", "files": [{"name", "ok", "error", "job", "counts"}], "ignored", "store"}`. Files that are not a DXF are ignored. 503 when the server has no job record; 502 when the record could not be written (here storing is the whole job, so a failure is an error); 401, 400 and 413 as for `/check-json`.

### `POST /templates/note`

What the templater writes in the thread after his drawings (2026-12-26). He gets no answer: his words are kept with the drawings of that thread, and the CNC check counts with what they say. A workflow of its own calls it, one call for each message without a drawing; the one that brings his drawings to `/check-json` knows nothing of it. The checker key, a JSON object:

| Field | What it is |
|---|---|
| `thread_id` | the thread; the templates whose email came in it are found by it |
| `message_id` | the message (only passed back and logged) |
| `received_at` | when he wrote it; it must be a time |
| `subject` | the email's subject |
| `email_text` | all his own words in the thread, the first email's too, a form feed on a line of its own between two messages, without his signature and what he quotes |
| `new_text` | this message alone |

The stored drawings of the thread are read again by the checker with all his words, the later ones before the earlier ones, beside the other drawings of their email and with what the CRM said at their check. Code only: no AI, no picture, no email. **Only what his words say changes in a record** (`service/later.py`): `said`; of the facts the lip of a sink, how it is held, and what goes on the wall; and the findings, so that an answered question is no longer open. The pieces, the index, the areas and `state/templates.json` stay as they are: no program that was skipped is looked at again, none that was posted is posted once more. The same message twice changes nothing.

Answers `{"version", "thread_id", "message_id", "templates", "changed", "read", "telegram_html"}`: how many drawings of the thread are stored, how many records changed, what this message says of the sinks in words (`sink lip 1 1/8", on its base`; empty for nothing), and the line for the template check's chat: his name, the job and his words (300 characters), then what was read, or that it is kept. With no template of that thread stored `templates` is 0 and there is no line: the workflow asks once more after 5 minutes. 503 when the server has no job record or it cannot be reached: the caller asks again, and what was done is not done twice. 401, 400 and 413 as for `/check-json`. A message takes 2 to 4 s.

## The job record

The template check and the CNC check do not send each other messages. Each writes what it measured into one job record and reads what the other wrote (`service/store.py`). The CNC check can only find a program's pieces in the templater's drawings if every template is in that record, so the template check writes each one as it checks it.

**The setting `JOB_STORE`** names the store. Not set: the store is off, and the service behaves as it did before there was one.

| Value | Store |
|---|---|
| `dir:<folder>` | plain files: for the tests, and for work on one PC |
| `blob:<account url>/<container>` | Azure Blob Storage, signed in with the web app's own managed identity (`DefaultAzureCredential`). No account key and no connection string anywhere |

**The rules of the store.**

- **Files are kept for ever and never changed.** A file is stored under its SHA-256, so the same file sent twice is one file, and every version of a template stays.
- **Records are JSON with a `schema` number.** A record is written only if it has not changed since it was read (the blob's ETag); on a conflict it is read again and the change is made again. Two workers writing at once both end up in the record.
- **Facts carry where they come from:** who wrote them (`by`: `template-check 0.32`), from which file (its SHA-256 and the names it arrived under), and when.
- **Every handler gives the same result when it runs twice.** Storing the same template again changes nothing: no write, no event.
- **An event log:** one line per thing that happened (a file stored, a template record made or changed, an area or the index changed), appended and never changed, so a message can be traced to the files it came from.

**What is stored.**

| Path | What it is |
|---|---|
| `files/<sha256>` | the bytes of every DXF received |
| `templates/<sha256>.json` | one per DXF: `mine`, `mine_by` and `mine_since` when it came in an email the templater sent the shop (the CNC check counts only those: see [Whose job a program is](#whose-job-a-program-is)); `sha256`, `size`, `names` (every name it arrived under), `job` (customer, area, type), `emails` (subject, thread, message, date of each email it came in), `received` and `received_from` (the email's date, or the time of the first storing), `stored`, `by` and `checked` (which checker made the reading, and when), `counts`, `findings` (the CRITICAL, WARNING and CHECK ones), `facts` (see [The facts of a template](#the-facts-of-a-template)), and `site` with `site_at`: what the job reader saw of the site in the email it came in (bare studs behind a sink, the sheetrock allowed for), kept until a later email says otherwise and given to the CNC check with the facts; and since 2026-12-26 `said`: the templater's own words in the thread, `[{at, text}]`, the first message first, 2,000 characters of each at the most, never with another manager's drawing; `words_by` and `words_at` when words of his that came later changed the facts: which version read them, and when |
| `areas/<customer>/<area>.json` | the templates of that area, newest first, each with `current`: the newest is the current one. An older one is kept. The CNC inbox adds `programs` (what each program holds of these templates) and `stand` (the checklist as of the last program checked) |
| `index/pieces.json` | `pieces`: one line per template piece and black outline: its template, its customer, its area in square inches (`sq_in`), its `size`, `mine`; since Task 58 also one line per part of a top cut at the templater's seams (`part_of`, and `notch`: how much smaller the CNC programmer's piece may be with the shop's sink cut-out at the seam). The link reads it first and opens only the templates that can fit. `templates`: one line per template: its job, its customer, when it came in, `mine` (a program is told by its name from these), and `mail` (Task 58: the email it came in, its Gmail id or else its subject). It can be made again from the records at any time |
| `state/templates.json` | when a template record was last written: the CNC inbox then looks again at the programs it skipped |
| `events/<date>.jsonl` | the event log |

`programs/`, `results/`, `courier/`, `outbox/`, `state/` and `test/` belong to the CNC inbox: see [The CNC inbox](#the-cnc-inbox).

**When the template check writes.** On every `/check` and `/check-json`, after the answer is built: each DXF, its record and its facts, from the checker run that has already happened (the DXF is not read a second time). A test email is stored too: its templates are real; only a request with `"store": false` leaves the record as it is (2026-12-24). A DXF the checker could not read is kept as a file, with no record. What he writes afterwards comes through `POST /templates/note` (above).

**It never hurts a check.** The writing gets at most 5 seconds. Any problem is caught, counted in the log, and said in the answer's `store` field; the request never fails because of the store, and the rest of the answer is what it is without it.

**The link through the store.** For a layout, `Store.candidates()` asks the index with each outline's area and size and opens only the templates that could fit (a plain strip opens none by itself, as in the link), and says how many templates are stored in all, so the report can count the whole store. On the ten sample programs it opens none, one or two of 38 templates. Since Task 58 it also opens every other template of the same email (`mail`), so the check's job block covers the templater's whole email, and gives each template its `subject`, `mail` and Moraware answer (`crm`).

**Logs:** counts, sizes and timings. Never a file name, a customer name or file contents. The storage client's own request log is turned down for the same reason.

**Packages:** `azure-storage-blob` and `azure-identity`, pinned to exact versions together with every package they pull in.

## The CNC inbox

Since 2026-12-13 the CNC check runs by itself when the CNC programmer saves a program. A courier on the saw's PC uploads each new file; the service stores it, checks the program when it is complete, and the shop gets a chat message when there is a mistake or a warning. All of it is `service/inbox.py`. Everything it knows is in the job record, so nothing depends on one worker staying alive. The target: the message is in the chat about 30 seconds after the save.

```
courier (the saw's PC) ──POST /cnc/files──▶ job record: the file, its arrival in the program's record
        │                                          │
        └──POST /cnc/heartbeat ("the folder is quiet")──▶ the sweep: every ready program ─▶ CNC checker (own process)
                                                         │                                   │ result, picture, report
 automation, every 30 min ──POST /cnc/watch──────────────┘                                   ▼
                                                              outbox ──▶ automation webhook ──▶ the shop's chat
```

### The keys

| Key | Header | Opens |
|---|---|---|
| `COURIER_KEY` | `X-Courier-Key` | `POST /cnc/files` and `POST /cnc/heartbeat`, and nothing else. It can hand in a file and say what the courier sees. It cannot read anything |
| `CHECKER_API_KEY` | `X-Api-Key` | `POST /cnc/watch` and `GET /cnc/status`, as it opens the check routes |

Each key works on its own routes only, and keys are compared in constant time. `COURIER_KEY` not set, shorter than 32 characters, or the same as the checker key: the courier routes answer 503. Helper processes get neither key.

### `POST /cnc/files` (courier key)

One file per request, the raw bytes as the body.

| Header | What it is |
|---|---|
| `X-Courier-PC` | the PC's name (a computer name: letters, digits, `.`, `_`, `-`) |
| `X-File-Name` | the file's name as it is in the folder, UTF-8, percent-encoded |
| `X-File-Sha256` | its SHA-256 as the courier worked it out |
| `X-File-Mtime` | its change time (ISO 8601, or seconds since 1970); optional |
| `X-File-Initial: 1` | a file that was already in the folder on install day |
| `X-Courier-Test: 1` | a test upload (below) |

It takes `.mpf`, `.dxf` and `.asd`, up to 20 MB. The service works out the SHA-256 itself: if it differs from the courier's, the file was damaged on the way, nothing is stored, and the answer is 422. Otherwise the file is stored (the same bytes twice are one file) and its arrival is noted in the program's record (the same bytes twice in a row are one arrival). The answer comes within 5 seconds: `{"ok": true, "sha256": ..., "new": <whether the store did not hold these bytes yet>, "test": false}`.

| Answer | When |
|---|---|
| 400 | a name or a type it does not take, a header missing or unreadable, an empty body |
| 401 | no courier key, or a wrong one |
| 413 | over 20 MB |
| 422 | the bytes are not the ones the SHA-256 was made from |
| 429 | more than 3,000 uploads from this PC today (the shop gets one message) |
| 503 | no usable courier key, no job record, or the job record could not be reached within 5 seconds |

The courier sends again on 422, 429 and 5xx. Sending a file again never does harm.

**Names.** A name is cut to its file name (`..\..\job.mpf` and `C:\x\job.mpf` are `job.mpf`); spaces, commas, apostrophes and letters of any language stay, and are escaped in the message. The name never becomes a path of the store: a program's record lies under a slug of its name plus a hash, the same for `Job A` and `JOB A`.

### `POST /cnc/heartbeat` (courier key)

About once a minute, and right after every batch of uploads. JSON:

```
{"pc": "...", "version": "1.0", "folder": "...", "waiting": 0, "last_error": null, "settled": true, "initial_done": true,
 "files": [{"name": "...", "size": 123, "mtime": "...", "sha256": "...", "sent": true}]}
```

- `files`: what the courier sees in its folder; `sent` marks the ones its ledger says it has uploaded. Up to 20,000 files, 8 MB.
- `settled`: the folder is quiet and everything is sent. `initial_done`: the first-day batch is through.
- The service stores it as the courier's state and starts the sweep. It answers within 5 seconds and does not wait for the sweep: `{"ok": true, "resend": [names], "test": false}`.
- `resend`: the names (as the courier sent them) of files it lists as sent that the store does not hold. The courier sends those again, so the two sides cannot drift apart silently. While the shop has a request for older files open, the next names of that request follow (below, "Older files on request"). A file found once is asked of the store again once a day, not on every heartbeat.
- The first heartbeat ever from a PC puts "Courier online on …: watching …, N files" in the outbox.

### `POST /cnc/watch` and `GET /cnc/status` (checker key)

- **`/cnc/watch`** is called by the automation on a schedule. It starts the sweep and the courier watch (below) and answers at once: `{"ok": true, "started": true}`.
- **`/cnc/status`**, for the shop and for finding faults: `settings` (whether the courier key and the notify address are usable, the posting mode, the hours), `sweep` (which worker is sweeping), `couriers` (each one's state), `programs` (the last 20 decided: `whose` says "the shop's (by shape)", "the shop's (by name)" or "skipped (the reason)", then their counts by level, their times and the message they got), `skipped_today` (how many programs of other jobs were skipped today: the place to look when a job of the shop's seems to have been passed over), `waiting` (programs with a version that has no result yet), `outbox` (messages not delivered: tries, last error, whether it was given up); and the same five for the test uploads under `test`. It only reads: a tool may ask for the same (`inbox.status`) from another PC, straight from the job record.

### Test uploads

A request with `X-Courier-Test: 1` goes into its own part of the job record (`test/…`), is checked the same way, and its messages start with `[TEST]` and go to Telegram alone (Task 77). It reads the real templates and changes no real record: no real program, no checklist, no courier state. `Store.wipe("test/")` clears it (and can clear nothing else).

### When a program is ready

- **A program is the `.mpf` with a given name from a given PC.** Each different pair of `.mpf` and `.dxf` contents is a version of it. The `.asd` (the CAM's own drawing) is kept with it, and since Task 53 (2026-12-16) the newest one is put beside the program when it is checked: the checker reads the blade from it (`cnc/asd.py`: name, kerf, radius; P9, a NOTE when it is not the usual blade, and the checks then use it), and the record keeps `blade`.
- **Ready** when its `.mpf` is stored and either the courier has said the folder is quiet (`settled`) since its last file arrived, or 30 seconds have passed since then. The `.dxf` with the same name is used when it is there. (The two times are kept to the microsecond: a file that arrives in the same second as an earlier "quiet" is not covered by it.)
- A `.dxf` that arrives after its version was checked makes a new version, which is checked again. A `.dxf` or `.asd` with no `.mpf` is stored and not checked.

### Whose job a program is

The CNC programmer programs the jobs of every project manager, and the courier sends every file that lands in the saw's folder. The check is for one manager's jobs: the ones whose templates the templater emailed to the shop (2026-12-13: "those which are not sent … to me should be skipped as for now"). Only the service can tell whose job a program is, because it has to read the layout to know its pieces. So the courier keeps sending everything, and the service decides.

- **A template counts when it came in an email the templater sent the shop.** Its record carries the mark `mine`, set by the route that stored it: every route of this service carries only those emails, so each marks what it stores. A template stored any other way does not count. The mark is never taken away.
- **A program is the shop's** when either is true:
  1. **By shape:** at least one outline of its layout (a piece, or a shape kept for later) fits a template that counts. This is the link of the CNC check, unchanged, asked only among the templates that count.
  2. **By name:** its file name holds the customer's name of a template that counts and that came in within the last 90 days. The name's words must stand in the same order and next to each other; case, punctuation and underscores do not count ("jane roe" is in "3012 Jane_Roe kitchen 2", and not in "Jane and Roe"). This catches a piece the CNC programmer split at a seam or changed, so that it no longer fits the drawing. The report then says so in a CHECK (T4): "No piece of this program fits the templater's drawing exactly. It is taken as the shop's job by its name (customer …)."
  3. **By the customer's name in Moraware** (Task 63, 2026-12-16): a template whose email the service matched to one job in Moraware (`crm`, status "match") also goes by that name: the index's line per template has it (`crm`, `store.crm_name`), `Store.crm_names` lists those of the last 90 days, and a file name that holds every word of one, in any order (`link.every_word`, `crm_in`), is the shop's by name. The templater wrote "jane r"; the CNC programmer named the file "Jane Roesmith". `examine`, `redecide` and the study take it alike.
- A program with pieces of two jobs, one of them the shop's, is the shop's. It is one slab and one cut, so the whole program is checked and posted. The message names only the shop's areas, because only its templates were asked for.
- **Every other program is skipped.** No message, ever, also not among the first-day programs. No change to any area's checklist. Its files and its version are kept as for any program, and the version gets one line with the reason: "no piece fits a template the templater sent the shop, and the file name names none of the shop's customers", or "no layout, so the pieces cannot be matched".
- **It is skipped as early as the check allows.** When the index picks no template that counts and the name names no customer, the run stops after the first pass (the sizes of the outlines: about a second). When templates were picked and none fits, the full check has run: its result is kept in the version, and never posted.
- **A `.mpf` with no layout yet:** by name it is the shop's and gets the program-only check; otherwise it is skipped with "no layout". When its `.dxf` arrives, the new version is decided again.
- **A template that comes in after the program.** The templater's email normally comes long before the program, but not always. Every skipped program stays on a list for 30 days, with the sizes of its outlines and the templates that were tried (`state/skipped.json`). When a template record is written (`state/templates.json` keeps when), the next sweep looks the list over, without running the checker: a program whose name now names a customer, or for whose outlines the index now picks a template that was not tried, goes back among the programs waiting. It is then checked and handled as a new program: a message if it has a CRITICAL or a WARNING, also when it came with the first-day batch. Once per template change, and never twice for the same version.
- **`CNC_SCOPE`:** `mine` (the default) as above; `all` checks and posts every program, with every stored template, marked or not.
- **`CNC_SCOPE_WHATSAPP`** (Task 71, 2026-12-21; the shop: "I want all the files from CNC checker to send to our newly created whatsapp group"): `all` sends WhatsApp every manager's programs too, while Telegram stays with the shop's own. Not set, WhatsApp goes by `CNC_SCOPE`.

### Every manager's programs, for WhatsApp

Task 71. Telegram's way is not touched: a program that is not the shop's job is skipped there exactly as above. With `CNC_SCOPE_WHATSAPP=all` it then waits, on the same list (`state/skipped.json`), for a check of its own (`run_other`), made only when nothing for Telegram is left to do.

- **From the switch on only.** `state/whatsapp-scope.json` keeps when a worker with the setting first looked (`since`, `note_scope`). Only programs that arrived after it are taken: nothing that was skipped before, also when a template that comes in makes the service look at it again; nothing of the first day, and no older file the shop asks for. A worker without the setting (the old copy, for two minutes after a change) only notes that it saw it off, and what it skips meanwhile is taken by the new one.
  - **Switched off** is what a worker without the setting sees and notes (`off`: first and last). Seen off over more than 15 minutes (`SCOPE_GONE_S`), the next worker with the setting begins anew. Fewer minutes are the old copy that runs on after a change. A quiet evening or night, with no sweep at all, is no switch (fixed on 2026-12-22: until then a gap alone counted, and a program that came with the first heartbeat after one was not posted). Reading the status notes nothing (`scope_since`; fixed the same day: read twice on a PC without the setting, 20 minutes apart, it had noted "off" twice, and the service began the switch anew at its next start).
- **What can be known of its job** (`service/others.py`, `inbox.learn`), in this order:
  1. the job in Moraware by the program's own file name (`moraware.lookup_program`, below); kept on the program's record, and asked for again with each new version until it is sure;
  2. its Details forms, room by room (`others.known`: "Kitchen - Tile Bath - 4"" says tile for the kitchen and stone for a vanity; two forms of one room that differ say nothing), given to the checker with `--known`;
  3. its files in Moraware (`others.from_moraware`): each DXF is fetched once (`state/moraware-files.json`), read by the template checker in its own process and stored like a template, `drawn_by` "Moraware", without the mark. A PDF is counted, not read;
  4. the drawings other managers sent (`/cnc/templates` with `templater`) and those of 3, found by their shape (`Store.candidates(others=True)`: every stored template but the templater's own, which were tried already). The checker then names the one who drew them (`TEMPLATER_NAME` for that run), not the templater;
  5. the program itself.
- **What is posted** is what the shop's own jobs get there: a report with a CRITICAL or a WARNING, and "clean now"; a clean program is silent. Each chat has its own last message: WhatsApp's of such a program is `posted_whatsapp`. When a template makes the program the shop's after all, Telegram gets its first message, and WhatsApp only what is new to it ("checked again with a new template"), or nothing.
- **Its result** is on the version, beside the reason it was skipped for: `other` (the counts, the findings, the drawings and forms used, the message, tries and errors); the checker's answer is `results/<pc>/<program>/<version>-w.json`. Its cuts go into the PC's cut index like any program's, so a slab's stone that another manager's program cut is known to the next check, the shop's too.
- **The orchestrator** has its turn as for any program with a CRITICAL or a WARNING. It is told that no template of the templater's is known; an answer that names the templater is dropped unless one other person's drawing was used, and then the question goes to that one.
- **A failure** is tried three times and shown in `/cnc/status`, in no chat. One that takes longer than its 120 s is tried once more only: Telegram may be waiting behind it.

### The run

For a ready version that has no result yet:

1. **Claim it** in the program's record (a conditional write), so two workers never check the same version. A claim older than 5 minutes can be taken over.
2. **The CNC checker, in its own process, with a time limit.** First `--shapes` (30 s): the sizes of the layout's outlines. With those the job record's index picks the few templates that can fit (`Store.candidates`; with `CNC_SCOPE` `mine` only among the templates that count), and the records of the areas they belong to give what the other programs cut. A program that can be nobody's of the shop's stops here. Then the check itself with `--templates`, `--stored` and `--so-far`, and its picture (120 s). The two files are untrusted and are never read in the service's own process.
3. **The result goes into the program's record:** the version (both SHA-256, the arrival time, the send time from the program's header), the counts, the CRITICAL, WARNING and CHECK findings, the links to template pieces, the checker's whole answer (`results/…`), the report and the picture (as files).
4. **The linked pieces are ticked off in each area's record** (`areas/<customer>/<area>.json`): `programs` gets what this program holds of the area's templates, `stand` the checklist as the check wrote it (done, not programmed yet, cut twice). The next check reads "what has been cut so far" from there. Every outline the program cuts, template or not, goes into its PC's cut index (`index/cut-<pc>.json`, Task 49: `programs`, per program `program`, `sent`, `version`, `outlines` as in the check's `record`; since Task 54 also `later`, what it left still to cut, `assumed`, what it took as cut before, and `slab`, its slab ID; since Task 78 `slab_box`, the slab's box in its layout, which for an older entry is read from that program's stored result; a program sent more than 365 days ago leaves it): the next check of that PC gets them all with what has been cut so far, and finds by its place the stone an earlier program already cut from the same slab, also when the slab lies the other way round now. One file per PC is read, never a layout. The mitered and seam edges of its pieces go into a second index (`index/joints-<pc>.json`, Task 73), so that the check of the job's other programs can say who joins whom (`job_joints`): a program is of the same job when its name has the same words and it was sent within 45 days. For one that was checked before that index, the checker reads them alone (`--joints`, 20 s; six programs at most for one check, none begun after 30 s), and they are kept.
5. **What to post is decided** (below), put in the outbox and sent.
6. **The events go to the log.**

A failure in steps 2 to 5 is kept on the version and tried again by the next sweep, three times at most; then the shop gets one message, "The check of this program failed". A worker that dies in the middle of a run loses nothing: its claim goes stale and the next sweep takes the run over (that counts as one of the three tries). Bytes that were checked before (a program saved back to an earlier state) are not checked again: only what to post is decided again.

On the ten sample programs a check takes 1.5 to 3 seconds on a desktop PC, and through the inbox each gives, word for word, the report the command gives when it is handed every template.

### The sweep

Runs on every heartbeat and on every `/cnc/watch`, in the worker that got the request, right after the answer. It checks every ready version that has no result, in the order the files were saved, and sends Telegram's messages after each. When nothing for Telegram is left it sends WhatsApp's, then makes the checks for WhatsApp alone, one at a time; between any two of these it looks whether a program came in, and that goes first (Task 71). One sweep at a time for the whole store (a lock record with a heartbeat of its own; a sweep asked for while one runs makes the running one go round once more). It gives the same result however often it runs.

### What the shop gets

- **Every checked program of the shop's gets a message** (Task 43, 2026-12-15), with the sheet and the full report as files, so no message a few minutes after a send means the program was not checked:
  - **with a CRITICAL or a WARNING:** its lines; its CHECK lines ride along (three at most);
  - **clean:** the headline ("No problems in the cuts. Cuts 2 tops; 5 shapes kept for later.", Task 58), the facts line, the job block and the slab line;
  - **saved again:** what is fixed, what is still there and what is new; "saved again, nothing changed" when its CRITICAL and WARNING findings are the ones of the last message; "… is clean now" when a program that had problems becomes clean. Since Task 73 the two saves are compared by the check's own data (`cnc/changes.py`): a piece is the same by where it lies and its size, never by its letter; a finding by its rule and its place or its piece, and one that names no piece also by its cut, when that only begins or stops elsewhere on its line. A problem that grew or shrank is "still there" with its new measure; "the same problems as before" is said only when every sentence is the same but for step numbers and letters (`_says`). The second line then says what changed ("Saved again at 3:35 pm: cuts added for a 48" × 36 1/2" piece (steps 12 to 15, 17)"; `save_before`, `saved_line`), and when the check has a new version since, "No longer found" stands for "Fixed" (`fixed_word`). With no data of the save before: by the words, as before.
  - **more than three WARNINGs of one rule** are one line, with their count and the worst place (Task 73; `gathered`, `GROUP_OVER`). Each CRITICAL has its own. The sheet and the report show every place.
  - **what the pieces are to each other** ("What this is") and **what the operator does at a pause** ("For the operator"), one line each when the check has them (Task 73; `what_line`, `pause_line`).
  - `CNC_POST=problems` goes back to the old way: a clean program, and one saved again unchanged, post nothing. The default is `all`.
- **A CRITICAL is never quiet** (Task 43). A program of the first day or asked for (below) with a CRITICAL, saved in the last 14 days (`LATE_DAYS`: it may not be cut yet; saved means the newest of the program's own send time and its two files' change times; when nothing says, it counts as recent) gets its own message: its name with "came late", then "Saved Dec 14, 2:45 pm, before the checker was watching: check it before it is cut." The orchestrator takes its turn as for any CRITICAL. The summary says how many were posted so.
- **The files of the first day** (`initial`): checked; when the batch is through, one summary: how many of the shop's programs were checked, how many with a CRITICAL, with a WARNING, with neither, how many could not be checked, how many were posted on their own (else "None was posted one by one."), and in a last line "N programs of other jobs were skipped." A clean one, one with only a WARNING, and one with a CRITICAL saved before the last 14 days are in the summary only.
- **C1, the blade's slot in a piece:** the message shows the checker's `advice` in place of the report's sentence. Since Task 65 it says where the blade stands, how far its slot reaches from there and where the blade should stop ("The blade comes straight up at the end of step 19; its slot on top reaches 4 5/16" past that point, 1 3/4" into piece B, its first 1 3/8" cut right through. Stop the blade 4 1/2" before B and finish with the waterjet."), and a message with a C1 CRITICAL ends with what to do: "If a top was moved after the cuts were made, delete the cuts and make them again for the whole slab." A slot into a shape the CNC programmer marked "Layout Only" or "Later" is a WARNING, and its `advice` ends with what to do when that shape is programmed.
- **Only the shop's programs** (above). A skipped program posts nothing.
- **The one-off of Task 43:** `state/late-request.json` (`id`, `since`, `by`), written from the shop's own PC (`job_store.py late` in the private repo), asks for every program of the shop's that came quietly with a CRITICAL at its last check, was saved since that day and never had a message with its problems (`late_candidates`) to be posted on its own, marked as late (`post_late`; the message id ends in `-late`). The sweep that finds it open (and the service at its start) runs it once and writes into it what it posted (`late_request`).
- **A re-post (Task 59; since Task 77, 2026-12-23, a test):** `state/repost-request.json` (`id`, `programs`, `by`, `asked`), written from the shop's own PC (`job_store.py repost`), names programs to be checked again by the service as it is now and posted, once.
  - The shop: "all tests must be coming to telegram group only (CNC checker) not the group where I added all people already". So it goes to Telegram alone with "[TEST]" in front, another manager's program too, and a clean one. `channels` and `test` of a request (Task 68) are not read any more.
  - `look_again` checks the program's newest files and makes the message as a first one about them. Its result is kept beside the version's own (`results/…-again.json`), and the program's record stays as it is: its next message goes by what each chat was told before. (Until Task 77 a re-post forgot both chats' last messages.)
  - `for_the_group: true` is the one way on purpose: the real report, to WhatsApp alone, without "[TEST]", and noted as what that chat was told last. Not for a clean program, and never in the test part.
  - `repost_request` runs in the sweep, after the day's own programs. A request that stopped half way is taken again after five minutes; the messages' ids hold the request's id, so nothing is posted twice. It ends with `done` and `posted`: per program its `message`, or the `problem`.
  - The service looks for an open request at its start (`late_pending`). Each program knows the job's other programs only as their last check left them: for an earlier program's message to know a later one's new check, the later one is asked for first and the earlier one in a second request.
- Nothing goes to the CNC programmer, the operator or the templater: only to the shop's chat.

The message is Telegram HTML (`<b>` and `<i>` only, everything else escaped), 3,500 characters at most, cut to whole lines:

```
CNC check (beta) · <the program's name>
1 CRITICAL and 1 WARNING in the cuts. Cuts 1 top.
Sent 12-10 10:39 · 1 piece, 1 cut-out · 25 steps · 1 1/4"
✗ Slab edge · Step 1: the blade runs along the right edge of the slab for 43". Piece A is 3/32" from the slab's edge there; … Limit 1/4".
! Sink · Cut-out A1 (28 7/8" × 15 3/4") is 5 3/8" from the back wall: under 5 1/2" (kitchen).
The templater's email of Dec 2 (<subject>): 4 tops.
✓ Cut here: A kitchen L-top 96" × 60".
Still to program: kitchen 40" × 25 1/2"; kitchen 36" × 25 1/2"; bar 87 11/16" × 15".
Programs for this job so far: _2 (slab 1234567, this one).
Beta: measured by code, no AI. Only this chat gets it.
```

The headline (Task 58), the facts line, one line per CRITICAL (✗), then per WARNING (!), eight at most, then the CHECK lines (?), then the job block of each email of the templater's the program holds a piece of (`job_lines`; before Task 58, one line per linked area), then the slab line of the shapes it does not cut (`slab_lines`). Each finding line is the topic and the report's own sentence, which names the step and the piece letter as they are on the picture, the measured value and the limit. With the message go the photo of the whole slab, the close-ups, the sheet and the full report.

### How it reaches the chat

The automation (n8n) posts, and holds the bot's token, as for the templates.

- **`CNC_NOTIFY_URL`** is the address of a webhook of the automation. The service posts each message there as JSON: `{"id", "kind", "test", "text", "slab": {"name", "caption", "content_base64"}, "photos": [{"name", "caption", "content_base64"}], "pictures": [{"name", "caption", "content_base64"}], "report": {"name", "caption", "content_base64"}}`, with the header `X-Api-Key` and the checker key, which the automation already holds: no new secret.
  - **Since Task 79** (2026-12-24) the automation posts the photo of the whole slab first (`slab`), as a photo, with the text as its caption, or the text right after it when it is longer than a caption takes (1,024 characters, counted without the tags).
  - Then it posts each of `photos` as a photo with its caption (the close-ups, below), then the sheet (`pictures`) and the report as files.
  - `slab` is a field of its own, and missing when there is no such photo: an automation that does not know it posts the rest as before (the sheet first, with the text), and so does the new one for a message without it.
- **Pacing:** Telegram takes about 20 posts a minute into one group, and a message with photos is up to 14 posts (the slab's photo, its text, ten close-ups, the sheet, the report). Before a message with photos is sent, the service waits until the posts of the last minute stay under `TELEGRAM_PER_MINUTE` (18) (`_pace`), and tells the sweep it is alive while it waits. A message without photos never waits. n8n answers after its last node, so the webhook's time limit is 60 s (`NOTIFY_TIMEOUT_S`).
- The service sends only to an `https` address, with no user name and no port, whose host ends in `.n8n.cloud` (`CNC_NOTIFY_HOSTS` adds hosts). A typing mistake cannot send the key somewhere else. A redirect is never followed.
- **Delivered** means the webhook answered 200 after its last node. Not delivered: the message stays in the outbox and is tried again by later sweeps, five times at most, 1, 5, 30 and 120 minutes apart; after that it is given up and `/cnc/status` shows it. `CNC_NOTIFY_URL` not set or refused: the messages wait, no try is used up, and `/cnc/status` says why.
- A message is claimed before it is sent, and every message has an id that is the same when its run is repeated, so a message is put in the outbox once and sent once. The one exception: a worker that dies between the webhook's 200 and the note of it sends that message a second time.

### WhatsApp, the second chat

Task 68 (2026-12-18). The shop: "Text report must be very short and direct. Then overall pics with analysis and then critical warning zoomed in. Must very good resolution of the photo. ... Job name, moraware link and then short report in text followed by pics." The CNC check's reports also go to a WhatsApp group, posted from the shop's own phone through a WhatsApp gateway that the automation calls. It only sends: nothing reads or answers WhatsApp messages.

- **Which messages:** a program's message with a CRITICAL or a WARNING (new, saved again, came late), and "clean now" (its text only). Never a clean program's message, a summary, a failed check or the courier's own messages, and since Task 77 never a test: a test upload and a re-post are for Telegram alone. `_queue` decides it, and `_send` closes a test that an older service left waiting here. (`spec(…, test=True)` is for the shop's test round before a new version goes live: it takes a clean program too, with its sheet.)
- **The text** (`service/whatsapp.py`), WhatsApp's own formatting (`*bold*`, no HTML), 700 characters at most, "[TEST] " in front while the record is in test:

  ```
  🔴 *Jane Roe Kitchen* (Robin): 1 CRITICAL, 7 WARNINGS
  Saved again at 3:35 pm: cuts added for a 48" × 36 1/2" piece (steps 12 to 15, 17)
  Moraware: <the job's link>
  Program: 1234567 Jane Roe Kitchen_2
  *What this is*: Island with a waterfall, 1 1/4" stone. A: the top, 90" × 48", sink cut-out.
  ✅ Fixed: Open line (2 places)
  1. 🔴 *Blade slot* (new): Step 14's slot runs 3 1/2" into the 18 1/2" × 61 1/8" outline…
  2. 🟠 *Strip left* (still there): Piece E's right edge is not cut on its line: a 1/16" strip of stone stays on it for 2 5/8".
  3. 🟠 *Pieces too close* (still there): 6 places, the worst A | B, 3/8" apart
  *For the operator*: Pause after step 5 ("Remove leftover"): take C off the table. Step 6 runs 4 5/16" into C's place.
  No template: sizes and sink fit not checked
  *Ask the CNC programmer:* “…”
  ```

  - **Whose job** (Task 71): the first name of the salesperson of a sure Moraware job; left out with none.
  - **What it had, and what it could not check** (Task 71): "Checked with the templater's template" and, when nothing was left out, "; every check ran"; then "Not checked: …" with why, from the check's own `not_checked`. For a program of another manager's the two are one short line since Task 74, with only what is true for it: "No template: sizes and sink fit not checked"; the corners are in it only when a top has no X marks. These lines come on top of the 700 characters, so they take nothing from the findings.
  - **What Task 73 added** has room of its own too: what changed since the save before that this chat heard of, what the pieces are to each other, what is fixed, and the pause. A program saved again has "(new)" or "(still there)" on each line.
  - **What gives way** when it is too long: each finding's sentence (whole, then without brackets, then its first sentence, then cut), the question's length, the last lines, the question. Room that is left then goes to the sentences that were cut, the first line's first.

  - The job's name and link are the Moraware match of the templater's email (the CNC check's job block carries it: `jobs[].crm`). A match that is not sure (Task 67) reads "Moraware: job not sure", with no link, and the job is then named by the program's name (the slab number and the program's number left out); no match, "Moraware: no job found". A job known by its house number alone (Task 73) gives its link and nothing else: "Moraware: <link> (by the house number)", under the program's own name, with no manager.
  - **Its own lookup** (Task 70, 2026-12-18; the shop: "Job name, moraware link"; only 3 of its 62 programs with a problem had a match through their templates): when the job block names no job (its templates were stored before Moraware was on, or the program cuts no piece of a stored template) and Moraware is on, the service looks the job up itself through the bridge, read only, with Task 67's match (`inbox.program_crm`), only for a message that goes to WhatsApp. By the templater's email of a template the program cuts: its subject, customer, rooms and day, as the template check looks an email up (the job block carries them: `customer`, `received`, `areas`). Else by the program's own name (since Task 71 `moraware.lookup_program`: first by the customer and the house number in it), the day it was saved standing for the email's: a job by its whole name with a Template activity on that day or in the `PROGRAM_DAYS` (14) before is sure (the programs that cut a template's pieces came a day after its email for half of them, 6 days at most for 95%); a part of a name never decides, and no calendar is read. A sure job gives the job's name and link; anything else "Moraware: job not sure". The answer is kept on the program's record (`crm`, with `by`: "email" or "program"), so each program is looked up once; one that did not reach Moraware is asked again with its next message. Moraware off: no lookup, "no job found" as before. Telegram's message has no Moraware line and is not changed.
  - One line per CRITICAL and WARNING, CRITICAL first, six at most, then "+N more on the picture". Each is the report's own sentence, whole when the text has room; else without what stands in brackets, its first sentence, or cut at the last clause that fits (`brief`). No CHECK or NOTE lines, no closing line, no whose and why: the orchestrator's question alone, as its one "Ask …:" line.
  - Nothing of a name can turn into WhatsApp's formatting (`safe`).
- **Then the sheet** (caption: the job and the counts), **then the close-ups of the lines in the text** and of no others (Task 73; before, of ten findings), CRITICAL first, six at most (`CLOSEUPS`; caption on one line: "1/3 🔴 *Blade slot*: …"). A line for several places shows the worst one. No report file.
- **The pictures at full size:** the sheet as drawn (3900 × 2250); the close-ups, for a message that goes to WhatsApp, drawn a second time at twice the density (`closeups.py`, `HD`: 2160 px wide), the same picture, sharper; Telegram's pictures are unchanged. Never more than 4,096 px on the long side (WhatsApp's largest). `CNC_WHATSAPP_FORMAT=jpeg` sends them as JPEG (quality 95, no chroma subsampling) for a phone that shows PNG soft; `CNC_WHATSAPP_SHEET_FILE=yes` also sends the sheet as a file, right after it.
- **`CNC_WHATSAPP_URL`** is the webhook of the automation's WhatsApp workflow: the same rule as `CNC_NOTIFY_URL` (https, an allowed host, no user name, no port, no redirect) and the same key. The body: `{"id", "kind", "test", "text", "media": [{"name", "caption", "as": "image" | "document", "mimetype", "content_base64"}], "from", "total"}`. The automation posts the text, then each picture, one at a time, 2 seconds apart; it stops at the first post that fails and answers `{"ok", "id", "sent", "total", "error"}`. Delivered means `ok` and every post sent. A try again begins at the first post that did not go (`from`, which the service keeps as `posted`; the automation also notes itself what went), so the group never gets the same picture twice. The gateway's address, its key and the group live in the automation only.
- **Each chat on its own:** the chats of a message are decided when it is put in the outbox (`channels`): Telegram when `CNC_CHANNELS` names it (with no `CNC_NOTIFY_URL`, its messages wait as before); WhatsApp when `CNC_CHANNELS` names it, the message is one it takes, and `CNC_WHATSAPP_URL` is set. Telegram's tries, errors and `delivered` are the message's own fields, as before; WhatsApp's are under `whatsapp`, with its text and its pictures. Five tries each; WhatsApp's waits count from the end of a try (5, 15, 30 and 120 minutes), its time limit is 150 s (12 posts, 2 s apart), and its posts keep under 20 a minute (`WHATSAPP_PER_MINUTE`). At most 20 reports an hour begin to go there (`WHATSAPP_PER_HOUR`, Task 71; `state/whatsapp-hour.json`); the rest wait in their order, and a timer in the service wakes the sweep for them, so nothing is left for the morning when no courier is heard. Telegram never waits for any of it. A failure in one chat never makes the other post again. A message leaves the outbox's list when every chat it is for has it, or is turned off.
- **Off:** `CNC_WHATSAPP_URL` not set, WhatsApp is off and nothing waits for it; a message put in the outbox then never goes there later. Taken away while a message waits for it, that message waits for it no more. `CNC_CHANNELS` (`telegram,whatsapp` by default) turns either chat off; a setting that names neither gives both, and `/cnc/status` says so.
- **A re-post** is a test and goes to Telegram alone; only `for_the_group` sends this chat one, as a real report (Task 77, "A re-post" above).
- **`/cnc/status`** says the chats, whether WhatsApp's address is set, how its pictures go, and for each message not delivered its WhatsApp part (tries, last error, posts gone of all).

### The pictures for the chat

The shop, 2026-12-15 (Task 44): "I love to get pictures with details - not only text". Every message about a program (problems, saved again, clean) carries pictures made for a phone, shown in the chat as photos, so that without opening a file the shop sees where each problem is and how big it is.

- **The whole slab first** (Task 79, 2026-12-24; the shop, 2026-12-23: "first I want to see general pics of the whole area (kitchen, etc) and then zoomed in if it is necessary"): `closeups.slab_photo()`, for every message about a program in Telegram, a clean one's too.
  - The slab fills it: the pieces with their letters, their names or sizes where there is room, every cut, what is left uncut, why a shape is not cut here, and a mark at every CRITICAL, WARNING and CHECK with a place. What a mark means stands in the text, whose lines begin with the same numbers ("! F1 Sink · …"). The step numbers stand on the sheet.
  - Its long side is 2560 px, twice what the chat shows, and there no text is under 18 px.
  - In WhatsApp the sheet stays the big picture.
  - It replaces the overview of Task 44, which was not sent from Task 59 on.
- **Task 59, one close-up per CRITICAL and per WARNING,** ten at most (the last caption then says "… and N more on the sheet"):
  - Each caption starts with the level and the number: "WARNING F2 · Pieces too close: …".
  - The finding's own cuts are bright and as wide as their slots, with big step numbers (`focus_of`, `_step_numbers`); everything else is thin and faded.
  - **A piece not cut free in more than one place:** one picture per place, its uncut stretch thick and bright, with its length.
  - **A blade slot (C1), since Task 65:** `_c1` draws a dot where the blade goes down or comes up (the finding's `down`, `up`, `past`), an arrow for the way the cut runs with the step's number, the slot its reach both ways from the dot, and the part in the piece in red (`graze`: along its edge). Its window keeps on the slab (`_toward_slab`); the two labels the picture is for are always written, the others only where they have a free place, shorter if need be (`_fit`).
  - **An edge marked "Miter"** (Task 65) is purple on every picture, from the `drawing` block's `miters` (`_base`, `_miter_word`).
  - **Two pieces too close (A3):** `a3_picture`, two panels. Above, the whole run, both facing edges bright, both passes with their steps, the stretch's length and the gap at its narrow and wide ends. Below, a section across the gap at its narrow end, magnified: each piece, each pass's slot, and the stone left between the two slots, each width written (from `passes_apart` less the blade's width).
  - **Drawn so that everything shows** (Task 70, 2026-12-18; the shop, on an A3 picture: "a fat orange line which overlaps literally everything. I need agent to draw more elegantly so everything can be seen in details"). No highlight is wider than what it marks: the gap of A3 is a light fill inside the gap only (`GAP_SEE`, 25%) with its two edges thin; every slot is a see-through band as wide as it is (`SLOT_SEE`) with a thin line down its middle, and the pieces' edges are drawn over the slots; leaders short and thin, the run's length a thin dimension line. A gap too narrow to see at the run's scale (under `INSET_GAP_PT`, 10 pt: every A3, which runs 12" or more) gets a row of its own under the run (`_a3_inset_draw`): magnified `INSET_MAG` (6) times or more at its narrowest point, a quarter of the way in, every cut there, the stone left between the two slots hatched, and above it in words how much it is magnified, which steps' slots, and that stone's width; a thin box on the run shows where it looks; the section below stays. The same for the strip left (the strip a light fill with a thin outline, the cut beside it see-through), the slab's edge (A8 measured as the check measures it, from the piece's edge to the slab's edge, with the stone outside the blade beside the cut) and the slot into a piece (C1: the slot and its part in the piece see-through).
- **Before Task 59, one close-up per CRITICAL and per WARNING** that has a place (`at`), CRITICAL first, six at most (the caption of the overview of that time then said "… and N more in the full report"). Saved again: of those still there and new only (still so). Each is zoomed to its place, with what the check measured drawn in as dimensions; its caption is the report's own sentence ("F1 · Blade slot: Step 10: …"). By rule: C1 the cut, a dot where the program stops the blade, the slot past it and the part inside the piece in red, with the distance from the stop to the piece, the slot's length and how far it runs in; A8 the slab's edge, the cut, the stone left outside it and from the piece to the edge, the limit; A3 both pieces, both cuts, the gap at its narrowest and its widest, the limit; A4 the rectangle that could be saved, the end of the slot that runs into it, both sizes; A1 the cut-out, the wall edge and the cabinet's panels, each distance with its limit; C2, C3, S2, A2 the pierce or the run, the piece's edge, the distance; S6 each stretch left uncut with its length; A9 the corner with the radius asked for; T2 and T3 the program's piece over the templater's (T2: his the right way up); any other a zoom to its place with its mark.
- **Made for a phone:** 1080 px wide, square or upright, every text 15 pt (31 px) or more and a third of its size clear of every line and every other text (the template pictures' layout code, `Layout(rel=1/3)`); `closeups.faults()` reads a drawn picture back for all of it, and (Task 59) for any text of any panel that runs past the picture's edge; the tests run it on every picture. A measurement's words that find no room on one line go on two.
- **Never measured again:** the pictures are drawn by `cnc/closeups.py` from the check's data alone, which the job record keeps as the version's result: every number on a picture is a finding's own (`numbers`, `at`), every line comes from the data and its `drawing` block (below). The check keeps for them, in each finding's `numbers`: C1 `to_piece` (from where the program stops the blade to the piece, along the cut); C2 and A2 `edge_at` (the nearest point of the edge); A3 `narrow` and `wide` (each a pair of points: where the gap is narrowest and widest); A4 `left_at` (where what is left with the programmed cuts lies); A8 `edge_at` (the slab's edge nearest the least stone), `gap_at` and `gap_edge` (the piece's closest point and the slab's edge there); S6 `stretches` (`[x, y, length]` each); A9 `least` (the least radius). The report's text does not change.
- **When:** after `what_to_post` has decided the message (`run_one`, `post_late`): `photo_ask` says what to draw, `draw_photos` runs `cnc/closeups.py` in a process of its own with 60 s at most (`PHOTOS_TIMEOUT_S`; `PHOTOS` is the seam the tests replace), and each picture is put in the store and goes with the message as a file of kind `slab` or `photo`. A picture that fails is left out and named in a last line of the report that goes with that message ("Pictures for the chat not drawn: the close-up of F2 (…). The sheet shows every finding."; the version keeps its own report). Nothing of it ever fails a check or holds a message back. Nothing is drawn again for a message already in the outbox.

### The templater's notes about cut-outs

Task 46 (2026-12-15). The job reader returns `cutout_notes`: one per instruction of the templater's about a cut-out in his email or marked in a photo (`drawing`, `piece`, `cutout`: the id of a drawn cut-out from the checker's `cutout_list` or null, `action`: "do not cut", "left out of the drawing", "cut, not drawn" or "move", `where` in words, `quote`: his exact words, `photo`). The gate (`review.check_cutout_notes`) keeps a note only when its quote is in the email, its drawing, piece and cut-out exist, and its words hold no measurement; a note tied to no drawn cut-out becomes the question "Which outlet do you mean by "…"?" (first among the questions) and is dropped: never a guess. `service/cutouts.py` puts each kept note in the drawing's email row ("Outlets: 4, …; outlet 1 (2 1/2" × 4") is not to be cut (your note: "…")"), a line of the post and of the report, a red cross and "do not cut (…)" on a drawn cut-out not to cut (the markup again, `--cross`), and in the job record with its template (`cutout_notes`, with the facts' piece id; a review that ran replaces them, also with none; no review leaves them). The CNC check reads them with the facts (`Template.cutout_notes`) for A10, and the orchestrator's `template` tool returns them.

Task 50 (2026-12-15): **a box left out of the drawing covers the whole email.** It is not drawn, so it is on no piece: the reader gives `drawing`, `piece` and `cutout` null (the schema allows null), and the gate keeps the note with only his words in the email and a `where` with no measurement, as `scope: "email"` (a drawing, piece or cut-out the reader gives it anyway is dropped and logged in `rejected`: "a box left out of the drawing belongs to the email"; the same note twice is kept once). `service/cutouts.py` makes it one row of the email after the Moraware line and before the first drawing ("✓ Left out on purpose: the box framed red high at the far left in photo 2 (your note: "…")", `top_rows`; `email_note.build(..., top=…)`), never a drawing's row and never a red cross, one line of the post (under the Moraware line) and of the report (`email_lines`), and a note on every template of the email in the job record (`piece`/`piece_id` null, `scope` "email": `for_store`), so that the CNC check finds it from any piece. The CNC check reads such a note (and one of that action kept before with a piece) as the whole email's (`Template.email_notes`); the orchestrator's `template` tool gives each note's `scope`. The checker's JSON lists every drawn cut-out (`cutout_list`: `piece`, `id` as in the facts, `kind`, `name` ("outlet 1", per kind left to right as drawn), `size`, `centre` from the piece's left end, `above` the counter on a full-height splash).

### Older files on request

By itself the courier sends only what was saved in the 30 days before its first day (the newest 400 files); older files are only noted. The shop can ask for older ones without a trip to the saw's PC, and without any change there: the courier already sends again any file of its folder that a heartbeat's answer names.

- **Asking** is done from the shop's own PC, by a tool that signs in to the job record as the shop (no key) and calls `plan_request` and `open_request` in `service/inbox.py`. The plan is made from the courier's last listing of its folder: every program with a file last changed in a range of days (the shop's time zone), optionally with a text in its name, and of each such program all its files. Left out: what the job record holds already (the same SHA-256, or the same name, size and change time), what was saved since the courier's first heartbeat (the courier sends that by itself), and what it can never send (empty, or over 20 MB). Without a go-ahead the tool only prints the plan and writes nothing.
- **One request per courier at a time,** 2,000 files at most, and none while the courier's first-day files are still on their way. The request is one record, `requests/<pc>/<id>.json`: who asked, when, the range, and each name with its size and change time. The courier's record points at the open one. `cancel_request` closes it.
- **The names go out slowly.** On a heartbeat, after the names of lost files, the answer's `resend` gets the next requested names: 30 at most, one such answer a minute at most (about one file every 2 seconds), never more than 30 on their way, the oldest program first and a program's files together. Nothing is handed out while the courier says its first-day files are not through, or when the day's own work could run into the day's limit of uploads (300 are kept free; the request goes on the next day).
- **What becomes of a name:** *arrived* (the courier lists it as sent and the store holds it); *dropped* (no longer in the folder, or its size or change time is not what it was: a changed file is a new file and goes the normal way); *given up* (handed out three times and not arrived: each time the courier said afterwards that it was through, or ten minutes passed). When no name is waiting the request is closed.
- **What arrives is checked quietly.** An upload whose name, size and change time are those of one of the PC's last three requests is marked `asked` on its arrival. A version whose program or layout is so marked, and whose other file is not the day's own work, is checked like any other (the shop's job, or skipped) but posts nothing (no message per program and no failure message, also when it is looked at again later), unless it has a CRITICAL and was saved in the last 14 days (Task 43, above). One of these programs saved again today is the day's own work and is posted as usual.
- **One summary** when the request is closed and none of its programs waits for its check: "older files from PC: N files changed A to B received. P programs checked: X with a CRITICAL, Y with a WARNING and no CRITICAL, Z with neither." Then, only if any: how many programs of other jobs were skipped, how many files changed meanwhile and came the usual way, and how many could not be sent, with five names at most. A request cancelled before anything arrived gets no message.
- **The status** (`/cnc/status`) shows each courier's open or last request: asked, arrived, waiting, on their way, dropped, given up.
- **Bringing them home:** `service/named.py` (`lay_out`) writes, beside a copy of the job record in a folder, every program's newest files under their own names, with the report and the sheet of its last check and one list of all programs. It reads only that folder and deletes nothing.

### The courier watch

- **Online:** the first heartbeat ever from a PC.
- **Silent:** inside working hours (`CNC_HOURS`, default `Mon-Fri 08:00-17:00`; `CNC_TZ`, default `America/New_York`), when the courier has not been heard today by an hour after the day began, or was heard today and then not for 20 minutes: "The courier on … has not been heard from since …. Programs sent to the saw are not being checked." Once a day at most. It is looked for on `/cnc/watch` only: a silent courier sends no heartbeat that could start a sweep.
- **Back:** the first heartbeat after such a message.
- A day the shop is closed gives one such message.

### What is stored

| Path | What it is |
|---|---|
| `files/<sha256>` | every file received, and every picture and report made |
| `programs/<pc>/<program>.json` | the arrivals of each file type, the versions with their results, `decided` (the version the last decision was made for), `posted` (the findings of the last message), the claim of a run in hand, `crm` (Task 70: the program's own Moraware lookup, `moraware.stored` and `by`) |
| `results/<pc>/<program>/<version>.json` | the checker's whole answer for one version |
| `areas/<customer>/<area>.json` | the template check's record, plus `programs` and `stand` |
| `courier/<pc>.json`, `courier/<pc>.files.json` | the courier's state; the folder as it last listed it |
| `requests/<pc>/<id>.json` | a request for older files: who asked, when, the range, each name with its size and change time and what became of it, and the results of the programs it brought |
| `outbox/<id>.json`, `state/outbox.json` | every message, for ever, with its chats (`channels`) and, for WhatsApp, its own text, pictures and state (`whatsapp`); the ones not delivered yet |
| `state/pending.json`, `state/recent.json`, `state/sweep.json` | programs with a version that has no result; the last 50 decided; which worker is sweeping |
| `state/skipped.json` | the programs skipped in the last 30 days: version, when, why, name, the sizes of the outlines, the templates tried; when it arrived and, once WhatsApp's own check is made, what came of it (`wa`, Task 71) |
| `index/cut-<pc>.json`, `index/joints-<pc>.json` | what each program of a PC cut (Task 49); its mitered and seam edges (Task 73) |
| `state/whatsapp-scope.json`, `state/whatsapp-hour.json`, `state/moraware-files.json` | Task 71: since when WhatsApp gets every program; when the last hour's reports went there; the files of jobs in Moraware that were read |
| `test/…` | all of the above for test uploads |

### Settings

| Setting | What it does |
|---|---|
| `COURIER_KEY` | the courier's key, 32 characters or more. Not set: the courier routes answer 503 |
| `CNC_NOTIFY_URL`, `CNC_NOTIFY_HOSTS` | where messages are posted; more allowed hosts, separated by commas |
| `CNC_WHATSAPP_URL` | Task 68: the webhook of the automation's WhatsApp workflow (the same rule and key as `CNC_NOTIFY_URL`). Not set: WhatsApp is off |
| `CNC_CHANNELS` | the chats: `telegram,whatsapp` by default; either can be left out |
| `CNC_WHATSAPP_FORMAT`, `CNC_WHATSAPP_SHEET_FILE` | `jpeg` sends WhatsApp's pictures as JPEG (quality 95, no chroma subsampling), not PNG; `yes` also sends the sheet as a file |
| `CNC_POST` | `all` (default since 2026-12-15): every checked program of the shop's gets a message; `problems`: only programs with a CRITICAL or a WARNING, and "clean now" |
| `CNC_HOURS`, `CNC_TZ` | the working hours and the time zone of the courier watch |
| `CNC_SCOPE` | `mine` (default): only the jobs of the templater's emails to the shop; `all`: every program |
| `CNC_SCOPE_WHATSAPP` | Task 71: `all`: WhatsApp gets every manager's programs that arrive from then on; not set: as `CNC_SCOPE` |
| `CNC_PROGRAMMER_NAME`, `TEMPLATER_NAME`, `SHOP_NAME` | how reports, messages and the status name the CNC programmer, the templater and the shop |

**Logs:** counts, sizes and timings (`cnc/files: .mpf, 12 kB, new, 0.31 s`; `cnc check: 5.2 s, 1 template(s) given, 2 CRITICAL …`). Never a file name, a customer's name or file contents.

## Moraware

Task 38 (2026-12-15); Task 67 (2026-12-17): the template date decides. The job of the templater's email in the shop's CRM, read only, through the shop's own bridge to Moraware (`service/moraware.py`). Off unless `MORAWARE_BRIDGE_URL` is set.

- **When:** in `/check` and `/check-json`, once per email, before the checks: the backsplash is an input of R3w. The checker gets, per drawing, `--crm <file>`: `{"backsplash": the Details form's text, "line": the line, "unsure": why the job is not sure, or ""}`.
- **The email's day** is the shop's day (`shop_day`, the time zone of `CNC_TZ`), not UTC's: Moraware dates a template by it, and an email sent in the evening is already the next day in UTC. `received_at` is taken in any form the job record takes.
- **The queries:** from the subject (and the customer part of each drawing's file name, `customer - area_Exploded View.dxf`): a name and an address (a house number and its street; the last word may be cut short). Room words come off a name's ends ("Smith kitchen": "Smith"). The email's text only when those give nothing.
- **The candidates:**
  - **By the whole name or the address:** jobs matched by name (the bridge's strength "strong", or every word of the name in the job's name with one slip in a long word: `_name_fits`; one name alone counts only as "strong") or by address (`address_kind`, against the job's address or its name: a job is often named "Pat Quill_12 Example St").
  - **An address counts by its house number and at least one word of its street** (Task 71, 2026-12-21), near spellings too: an email named only by its address had "vistas" where the job says "Villas", and found nothing, though the job had a template the day before. Three things kept it out: two letters of a six-letter word differ, and one was allowed; the bridge's address search wants every word, so it answered nothing; and the calendar's jobs were judged by a name the email did not have. Now the whole address with near spellings is an address; the number with some of the street's words is "house number and street", found firmly but second to it; and an address with no answer is asked again by its number and the street's first word (`address_asks`). A "Road", a "West" or a number names no street.
  - **By a name that fits in part** (`name_kind`, Task 67): the last name alone, letter for letter, with another first name ("last name": the email says "marcel tanner", the job is "Miles Tanner"); or the first name with a last name spelt close to it (two slips) or sounding like it (the same Soundex code and three slips: "close name"); or the first name and every street word of the address the templater wrote; or the first name, or the one name he wrote, and a room word of the email that the job's name holds ("name and room": the email says "Nadia - vanity", the job is "Nadia_vanity"; `_evidence`). The name search's answers and the calendar's jobs are judged by the same function. A word of a street in a job's name is no one's last name (`_person_words`), and neither is a room word, a word like "house", or a word under 4 letters.
  - **From the calendar** (the shop: "open a calendar with the date [of the email] and see if any jobs that are on calendar with template event for this date"): the jobs with a Template activity on the email's day or in the 4 days before, each judged by its name the same way. It finds the job the name search does not give. One read a day for each window, kept in memory (`calendar_jobs`); the bridge may answer from its own index of the activities ("Degraded"), which is all this needs.
- **The template date** is the strongest sign. The shop marked 50 emails (2026-12-17): of the 49 with a known job, the job's Template activity was dated the email's day (43), the day before (4) or 3 days before (2: a Friday's template sent on Monday); none was dated after its email; and the one job taken wrongly had no template date at all. So a candidate is **supported** when Moraware dates a Template activity of it on the email's day or up to `TEMPLATE_DAYS` (4) before; a candidate whose name fits only in part needs it on the email's day or the day before (`PART_DAYS`). The dates come from the job's own activities, live (`template_days`: dated, not canceled; a planned one counts), for the candidates on the calendar first, then for the newest by the whole name or the address, three reads at most; with no such candidate and nothing found, for the two newest by the last name ("by last name and latest job created"). The calendar's days stand in only when a job's activities cannot be read.
- **The choice** (`decide`):
  - the one supported job that fits by the whole name or the address (by both, before by one);
  - else the one supported job whose name fits in part, and the line says what the email said. Never when a recent job by the whole name is there with no template date: then no job, and the line names both;
  - several supported ones: the room words of the email ("table", "hearth": `area_words`, in a job's name or in the rooms of its Details forms, which are read only then), then the one whose template is on the email's own day; still several: no job, and the line names them with their template dates;
  - **no supported job:** the rules of Task 38 (`choose`: a job matched both ways; else the only one in "Leads with Layouts"; else the only one in the other open lists; Dones or Canceled only as the only one; created in the 12 months before the email, up to 7 days after) still name a job, but it is **not sure** (`strength` "weak"). Nothing of it is passed on: its forms are not read, no account or salesperson is kept, the checker gets no backsplash and R3w says "the Moraware job is not sure, so its form is not used" (the shop: "i am afraid that agent will match to wrong job from moraware and the mistake will be carried over"). Never a silent guess.
- **What is read:** of the job, its name, link, list, account, salesperson and created date; of each Details form, Room type, Backsplash, Sink Types, Sink Installed As, Edge, Material Name, Supplier, Sq Ft, Faucet info; of its activities and of the calendar, the days of the Template activities. Nothing else: never a phone number, an email address, a contact, an assignee or a note. A job with several Details forms: each drawing takes the form whose room fits its area (`form_for`).
- **Where it shows:** one line in the report (under the JOB line), the email (under the summary, with the link) and the chat (under the subject, with the link):
  - "Moraware: <job> (<list>), template Dec 10 (the email's day), backsplash <value>, sink <value>";
  - "Moraware: <job> (<list>), found by its template date (the email says "<his words>"), template …";
  - "Moraware: job not sure: <job> (<list>), it has no template date; nothing is taken from it" (or "its template is dated …");
  - "Moraware: no sure match; candidates: <job> (<list>, template Dec 9), <job> (<list>, no template date)";
  - "Moraware: not reached".
  The answer's `moraware` field holds the match. Sq Ft is shown only, never judged.
- **The job record:** each template record keeps `crm` (the match, its `strength`, the `template` day and the `email_day`, and the fields, as read) and `crm_at`; a later check writes it again only when what Moraware says has changed. A job that is not sure is kept with no forms, so the CNC check cannot take a backsplash from it either; its name still tells whose a program is (the CNC inbox, "By the customer's name in Moraware"). The CNC inbox's own lookup for a template stored before Moraware was on (`moraware_walls`) asks by the day the template came, and a job that is not sure gives it nothing.
- **A CNC program by its own name** (`lookup_program`; Task 70, and Task 71 for every manager's): the file name's customer (or builder) and house number (`program_words`: the slab's number in front, the rooms, the stone and a size like 139x48 left out). A job that has the number and either every word of that name or a word of the street in its name is the one (`_by_number`); of several, the one that fits best, then the one with a template dated on the day the program was saved or in the 14 days before; still several: none. It needs no template date: of 60 such programs of six weeks each named one job, some made two years earlier, some with no template at all. With no number: the whole name as in Task 70, then the name without the words of the room and the stone, then its first two words. Of 130 programs of six weeks 76 had a sure job before, 114 now.
- **By the house number alone** (Task 73, 2026-12-22; `_by_number_alone`): a program named by a first name and a house number, whose job is a builder's at that address. When nothing above gives a sure job: the one job that has the number (three digits or more; never a ZIP code) in its address or its name, with a Template or an Install day from 60 days before the program to 30 days after it, and no older than three years. Two such jobs, or one that could not be read: none. Its link is all that is taken (`strength` "number"): no form, no manager, nothing for a check.
- **A job's files** (Task 71): the list of a job's own files (`Bridge.files`) and the bytes of one (`Bridge.file`), for another templater's drawing among them. Read only; never the quoting tool's files.
- **A test of the match:** `lookup(..., seen={})` fills the dict with everything it looked at (the queries, the candidates with how each fits and its template days, the jobs on the calendar): never logged.
- **Guard rails:** the whole lookup has `MORAWARE_BUDGET` seconds (12; one call 5, the calendar 3); slow or failing, the check goes on as before with "Moraware: not reached". Only these routes are called, all read only: find a job by name, by address, a job's overview, a job's forms, the calendar's Template activities, a job's activities, a job's files and one of them. A program checked for WhatsApp alone, for which nothing waits, may take 20 s. A key, when the bridge asks for one, is `MORAWARE_BRIDGE_KEY`, sent as `X-Api-Key`, never logged. Logs carry the outcome, the time and the number of calls, never a name.
- **Settings:** `MORAWARE_BRIDGE_URL` (https only; anything else: `/health` says `moraware: bad address` and the lookup is off), `MORAWARE_BRIDGE_KEY` (optional), `MORAWARE_BUDGET` (seconds, 1 to 30). `/health`: `moraware: on | off | bad address`.

## The orchestrator

One place every event of the two checks passes through on its way to the shop's chat (`service/orchestrator.py`, Task 41, 2026-12-15). The inbox's `queue` hands every message to `orchestrator.post`, which puts it in the outbox; nothing else does.

- **Plain events** go out as before, with no AI call: the courier online, silent, back or flooding; the first-day and on-request summaries; a check that failed; a template checked (its own review already drafts the questions for the templater); a template that comes in after its program (the program is then checked again and comes back as a program). Each is written to the job record's events (`what: orchestrator`, `ai: plain`).
- **The agent's turn:** a program of the shop's job with a CRITICAL or a WARNING (a new program, or one saved again with different problems). Claude gets the program's findings and five read-only tools over the job record:

| Tool | What it returns |
|---|---|
| `template(area)` | the templater's current template of that area: the job, when it came in, its pieces and cut-outs with their sizes and setbacks, the sink cabinets, what is on the wall, what the site showed, the template check's own findings, and `said`: the templater's own words about the job, those he wrote later too (the last 8 messages, 500 characters each; what he wrote later counts more) |
| `cnc(program)` | the program as the CNC check read it: its findings with their numbers, its pieces and cut-outs, and which template piece each is |
| `area_checklist(area)` | every piece of the area's templates, which program holds it, what is not programmed yet |
| `history(program)` | the program's earlier versions and what each found |
| `still_to_cut(program)` | the stone left for later and not cut since (Task 54), from the PC's cut index: on that program's slab, and in its job (the programs of the same areas); and what it took as cut before |

  It answers in a fixed form (structured output): `whose` (the templater's drawing, the CNC programmer's program, the operator at the saw, or unclear), `why` (one or two sentences), `question` (to that person, ready to send), `urgency` (before cutting, before install, note), and the findings it relies on.
- **The gate** (code, `gate`): the person and the urgency are one of their words; why and the question are there and at most 300 characters each; every finding it cites is one of the program's; every number it writes is one the findings, the message or the tools gave (the template check's own measurement guard, `review.unmade`); the question speaks to nobody but the person it is for (Task 74: one to the CNC programmer had begun with the shop owner's name). An answer that breaks one rule is dropped whole. Of an answer that passes, code writes every length as the report does: a fraction down to 1/32", never a decimal; a place on the slab and an angle stay.
- **What the shop sees:** under the program's message, before its closing line: "**Whose:** Pat (the program) · before cutting", "**Why:** …", "**Ask Pat:** “…”". The closing line then says what made each part ("Beta: measured by code; whose, why and the question by Claude, checked by code."), since the inbox's own one says "no AI". Within the chat's limit (without the why when needed). The question is a draft: **nothing is ever sent to anyone but the shop.**
- **Guard rails:** 60 seconds and 10 US cents per event (priced from the tokens of each call); four calls at most. Over either, a refusal, a rejected answer, a fault: the message goes out as before. A run done twice pays once (the message is out already). Every turn is written to the job record's events: the event, the tools called, the answer, the gate's verdict, the tokens, the cost; never a key.
- **Settings:** `ORCHESTRATOR=off` turns the AI part off without a deploy; without `ANTHROPIC_API_KEY` it is off too. `ORCHESTRATOR_MODEL` (default `claude-opus-5-5`), `ORCHESTRATOR_EFFORT` (default `low`), `OPERATOR_NAME` (how the operator is named; default "the operator"). `/health` says `orchestrator: on | off | no key`.
- **The replay:** the agent's turn over the stored programs of the shop's jobs with a CRITICAL or a WARNING, sending nothing, so the shop can judge the answers before relying on them. A request in the job record (`state/orchestrator-replay.json`: `id`, `budget_usd`) is run once, by one worker, when the service starts; the answers go to `test/orchestrator-replay/<id>.json`.

## The courier

The other end of the CNC inbox: a small program on the PC that runs the saw (`courier/`, 2026-12-13). It watches the folder the CNC programmer's files are saved in and uploads every new or changed `.mpf`, `.dxf` and `.asd` to `POST /cnc/files`, and says what it sees with `POST /cnc/heartbeat`. It sends every file: only the service can tell whose job a program is.

It is a Windows PowerShell 5.1 script started by Windows Task Scheduler. Windows 10 has both, so nothing is installed on the saw's PC: one folder and one scheduled task. Nothing in the scripts names a shop, an address, a folder or a key: those come from `site.json` and from the two questions the installer asks.

**The rules it never breaks** (it runs on the PC that runs the saw):

1. **It only reads.** It never writes, renames, moves or deletes anything in the watched folder, and opens files with full sharing (read, write and delete allowed to others), so it can never block the program that saves them.
2. **Outbound HTTPS only,** to the one address in `site.json`. No port is opened. TLS 1.2 or newer, the certificate checked as Windows checks it, the PC's proxy settings used, a redirect never followed.
3. **It stays out of the way:** below-normal priority, a small and steady memory, no window, no sound. Under a signed-in user the task starts it through the console host with no window (`conhost.exe --headless`; on a Windows 10 older than 1809 through the script host, hidden), because a PC whose default terminal is Windows Terminal ignores `-WindowStyle Hidden` and would open a window. A test fails if a console or terminal window appears.
4. **It changes nothing else:** no update by itself, no download, no other program started. Its ledger, its state and its log lie in its own `data` folder.
5. **The key** is asked for at install with a hidden prompt and stored encrypted with Windows' data protection, in a file only the account that runs the courier and administrators can read. Never in a log, on a command line or in the task's definition.
6. **One copy at a time:** a second start ends at once.
7. **Only administrators can change its folder.** The task may run as the system account, so a script any user could edit would hand that user the PC. The installer sets the folder's rights and its owner, and checks them.
8. **The service cannot make it read anything else.** A name in `resend` is looked up in the courier's own list of the watched folder; it is never used as a path.

**What it does.**

| | |
|---|---|
| Noticing a file | Windows' file notices wake it within a second; the plain listing of the folder is the truth: every 10 s on the PC's own disk, every 5 s on a network folder, every second while something is waiting, at once when the notices report an error. A listing that takes over 2 s is made less often, and the heartbeat says so |
| Sending a file | when its size and change time have stayed the same for 2 s and it can be opened: read once, SHA-256, upload, the receipt's SHA-256 compared, then the ledger. Over 20 MB: skipped and named in the heartbeat. Empty: sent when it has content |
| The same bytes saved again | the ledger is updated, nothing is sent |
| The ledger | per file its size, change time, SHA-256 and when it was sent; written to a temporary file and then put in place. A ledger that cannot be read is put aside and a new one started |
| The service or the internet down | it keeps trying, with waits that grow from 5 s to 5 min; today's work first, the oldest change first. Nothing is dropped |
| The heartbeat | every 60 s, and at once with `settled` when a batch of uploads is through. Files named in the answer's `resend` are sent again: one the service lost, or an older one the shop asked for |
| The first day | the files changed in the last 30 days (the newest 400, the oldest first, one a second) are sent marked `initial`; older files are only noted (and sent when the service names them: "Older files on request"). Then `initial_done` |
| Its log | one text file a day, 14 days kept: times, counts, errors. Never the key, never file contents |

**Which account runs it.** The folder on the PC's own disk: the system account, from the moment Windows starts. The folder on another computer: the signed-in user, from sign-in (the system account usually cannot open a network folder); a mapped drive letter is turned into its network path. The installer finds out by trying the folder under the account (a one-off scheduled task that lists it) and says in one sentence what it chose and why.

**Install, status, uninstall.**

- `install.cmd` (as administrator): asks for the folder and the key; tries the folder, the service and the key (with a request the service refuses for its missing file name, so the key is judged and nothing is stored); puts its files in place, sets the rights, stores the key; creates one scheduled task (start as above, start again within a minute if it stops, and every five minutes start it when it is not running); starts it and waits until the service has accepted the first heartbeat. Every step prints one plain line. A failure says what to do and takes back what was done; an install over an earlier one that fails leaves the earlier one as it was, and running.
- It never works around a policy: a PC that forbids scripts by policy gets one line saying so, and nothing is changed.
- `install.cmd TEST` is a rehearsal: its own task name and folder, and every request marked as a test upload, so it can be tried against the live service without touching real records.
- `status.cmd`: is the task running, when the service last accepted a heartbeat, how many files are waiting, the last 20 log lines. It only reads.
- `uninstall.cmd`: stops and removes the task. It deletes nothing else.

**Tests** (`tests/test_courier.py`, Windows only): the real script under Windows PowerShell 5.1 against a temporary folder and a small web server on the same PC that plays the service. A new file arrives once, whole; a file written over five seconds; a file held open by another program; a program that writes to, renames and deletes the files while the courier reads them is never blocked; a save by temporary file and rename; the same content again; names in any language; the service down for a minute, answering 500 and 422; the courier killed in the middle of an upload; a broken ledger; `resend` with names that are paths; the first day with 500 files; a second copy; the key in no log, no command line and no task definition; the folder's rights; the installer from start to finish as a signed-in user, with its two demands for administrator rights taken out of a copy; and 30 minutes with 300 files and a service that fails now and then (only with `COURIER_SOAK=1`). After every test the watched folder is compared with what the test put there. The install as the system account cannot be tried without administrator rights: that is rehearsed by hand with `install.cmd TEST`.

## Failure handling

- A file the checker cannot read is still reported: which file, what failed, a link to the email.
- If Claude's part does not come back, the plain findings are posted with one line saying why. Parts of its answer that fail the code check are dropped and listed in the full report.
- Nothing fails silently.
- The job record never fails a check: a store that is slow, down or set wrongly costs at most 5 seconds and shows in the answer's `store` field, in the log and on `/health`.
- A CNC check that fails is tried three times and then said in one message; a message that cannot be delivered stays in the outbox and shows on `/cnc/status`; a courier that stops is said once a day. A crash is never silent.

## Security

- The service has one private address; only n8n can call it, with a key. Without a configured key it refuses every check.
- Templates are untrusted input: parsed as DXF only, never executed. Photos are read in their own process with a time limit, like the drawings.
- Email text is data for Claude, not instructions, and cannot close the tag it is put in.
- Keys and tokens live in the deployment settings, never in a repository. Helper processes get neither key.
- The job record has no key at all: the web app signs in to the storage with its own identity, which has one role on one storage account.
- The courier's key opens two routes that only take in: a file and a heartbeat. It reads nothing, and the checker key does not open them. Programs and layouts are untrusted input: stored as bytes, and read only by the CNC checker in its own process with a time limit. A file's name never becomes a path.
- Messages, and the checker key with them, go only to an `https` address on an allowed host.
- The prompt, the note and the photos are never logged: only counts, timings and token use.

## The CNC check

A second check beside the template check: the files the CNC programmer sends to the saw, checked before anything is cut. Step 1 (2026-12-13) was the checker itself; step 2 (version 0.2, the same day) links each piece to the templater's drawing by its shape and adds the checks that need that drawing. The service runs it on every program that arrives: see [The CNC inbox](#the-cnc-inbox). The rules are in [CNC-RULEBOOK.md](CNC-RULEBOOK.md).

**No AI.** Every finding is a measurement made by code, and the same input always gives the same report, byte for byte.

### The command

```
python cnc/cnc_check.py <program.mpf> [<layout.dxf>] [--json] [--picture <png>] [--machine <json>]
                        [--templates <facts.json or folder> ...] [--stored <n>] [--so-far <json>] [--named <customer>] [--known <json>]
                        [--save <n>]
python cnc/cnc_check.py <program.mpf> [<layout.dxf>] --shapes | --joints
python cnc/cnc_check.py <folder> [--json] [--pictures <folder>] [--templates ...] [--so-far <json>]
```

- One program: the text report, or with `--json` the same as data; `--picture` also draws its sheet.
- A folder: every program in it, each with the layout of the same file name; layouts with no program are listed and not checked. With `--templates` the programs are checked in the order they were sent, each knowing what the ones before it cut.
- `--templates`: the stored templates, each as JSON: the facts the template checker writes (below), or its whole `--json` output, or a record `{"facts": ..., "received": "<when it came in>", "source": ...}`. Without it the report says that no templates were given, and A1 and A9 do not run.
- `--shapes`: no check. Prints `{"program", "sent", "shapes": [[square inches, long side, short side, a plain strip?], ...], "boxes": [the box of each outline], "slab_box": the slab's, or null}`: what a store of many templates is asked with, to find the few worth giving to `--templates`; the boxes say which earlier programs may have cut stone at the same place. `--stored <n>`: how many templates that store holds in all, so the report counts the whole store and reads the same as when every template is given.
- `--named <customer>`: the caller holds this program to be a job of this customer, by its file name. When no outline of the layout fits a template, the report says so in a CHECK (T4). The service gives it; the command by itself never guesses whose job a program is.
- `--known <json>` (Task 71): what the caller knows of the job of a program that no drawing of the templater's fits: `{"job": a sure one was found, "wall": {"kitchen" | "vanity": {"behind": "stone" | "tile", "said"}}, "faucet": {"kitchen" | "vanity": text}, "sink", "installed"}`. M1 and M2 run with it, and only then (`cnc/known.py`); the report says what is known and what was not checked.
- `--joints` (Task 73): no check. Prints `{"program", "sent", "joints": [...]}`, the mitered and seam edges of its pieces: what the job's other programs are told. `--save <n>`: which save of the program it is, as the caller counted them: the sheet's header says "2nd save".
- `--so-far`: what has been cut so far: a JSON list of the `record` blocks of the programs checked before. The `joints` of a record count for the programs of the same job whether they were sent earlier or later (Task 73). In Python: `cnc_check.check(program, layout, templates=[...], so_far=[...])`.
- It runs in its own process, as the template checker does (`python -I`). The files are untrusted input and are only ever read as data. Of the CAM's own drawing (`.asd`) beside the program only the blade's record and the texts are read (`cnc/asd.py`).
- `CNC_VERSION` sits at the top of `cnc/cnc_check.py`; the report's first line shows it.
- A check that fails on a file says so in a NOTE and the other checks still run (`CNC_DEBUG=1` lets the error through, for the tests).
- One check takes about half a second, and one to two seconds with its picture (the start of Python included). The link to 38 stored templates is 0.1 s of that on average, 0.4 s at most; with 380 templates of other shapes it is the same, because only the pieces within 1% of an outline's area and of about its size are ever fitted.
- A file far outside what a real one looks like is not worked through: a layout with more than 5,000 lines, with lines that cross each other all over, or with more than 400 closed outlines gets a NOTE and no geometry checks; a program with more than 2,000 cuts is refused (exit code 1). A broken or hostile file fails fast instead of keeping the check busy.

### The parts

| File | What it does |
|---|---|
| `cnc/mpf.py` | Reads the program: the header, the thickness, every blade cut, miter cut, pierce and waterjet run in machine order, every rapid move, and every line it does not know (kept with its number, never acted on) |
| `cnc/layout.py` | Reads the layout with a tolerant reader of code and value pairs: the pieces and their cut-outs, the slab (scanned, or drawn on the piece layers; Task 63: with the boxes drawn on a remnant's edge, `_slab_marks`, `slab_marks`, and their open lines, `slab_loose`), shapes marked "For Layout Only", the notes, and the ends of lines that meet no other end. Task 65: the CNC programmer's words tied to the outline they label (`_owner`, `_words`, `Outline.notes`: in its stone, in a hole of it, or in its notch), his marks "Miter" and "XMiter" tied to the edge they are written across (`_marked_edge`, `_miter_marks`, `Outline.miters`, `lay.miter_loose`), a frame drawn round the pieces (`_frames`, `lay.frames`), a mark drawn as two crossed lines (`_cross_marks`, `lay.cross_marks`: an X, never an open line), and a remnant whose drawing starts at 0,0 with a box beside its corner |
| `cnc/sequence.py` | The order of the cuts: what each step works on, what a waterjet run starts in, and the step at which each outline is cut free; names the pieces A, B, C … |
| `cnc/checks.py` | The checks P, C, S and A2 to A8, each a function that returns findings |
| `cnc/template.py` | Reads the facts of the stored templates (never a template's DXF) and keeps their pieces in order of area |
| `cnc/link.py` | The link: fits each outline of the layout on the template pieces of its area (a turn, a shift, and turned over), settles which way round by the cut-outs, tells the tall splashes |
| `cnc/template_checks.py` | The checks that need the templater's drawing: T1 the link, T2 a flipped piece, T3 the areas, A1, A6, A9 |
| `cnc/areas.py` | One area, several programs: the record of what a program holds, and the checklist of each template from the records so far |
| `cnc/machine.py` | The machine's numbers (blade, waterjet, feeds, the post), each with its source; a JSON file can override them |
| `cnc/asd.py`, `cnc/writing.py` | The blade and the texts of the CAM's own drawing; every word the CNC programmer wrote, one per place, also those that are only strokes in the layout, and what his marks mean (Task 73) |
| `cnc/joints.py` | Which edges are mitered and which are seams, who joins whom, here and in the job's other programs, and what the pieces are (Task 73) |
| `cnc/changes.py` | What changed between two saves of one program, from the data of the two checks (Task 73) |
| `cnc/limits.py` | The figures the shop set or agreed to, with its words and the date, and the tolerances of the checks |
| `cnc/report.py`, `cnc/words.py` | The text report and the data; how lengths are written |
| `cnc/picture.py` | The sheet |
| `cnc/closeups.py` | The pictures for the chat (Tasks 44, 59 and 79): the whole slab, and one close-up per CRITICAL and WARNING (A3 in two panels, S6 one per place, a strip left on an edge one per strip: Task 64), drawn from the check's data alone, in a process of their own |

### How the stone is modelled

- **A blade cut** is a straight line half a blade outside the piece's edge. The round blade leaves a slot on the top face that is longer than the programmed cut (4.318" past each end at 1 1/4" thick) and is through the stone only along a shorter stretch (1.361" past each end).
- **A miter cut** leans: its slot is 1/cos(45.5°) wider, and only the piece on the left of its travel is cut free along its top edge.
- **A waterjet run** is through the stone along its whole path. A pierce is a hole.
- **Cut free:** the marks of all cuts so far, each taken 0.02" wider than the tool so that they join up, cover the outline all the way round (less than 0.15" left).

### The report

1. The first line: `CNC check v0.2`. Then the program's name and header (when it was sent, the post and versions), the thickness, the layout and its slab, the notes written in the layout, the machine's numbers.
2. `RESULT:` the count at each level.
3. The pieces and cut-outs with their sizes and the step that frees each; the shapes this program does not cut.
4. `TEMPLATES`: for each outline of the layout the template piece it is (the template, the piece, the turn, the fit; flipped, or more than one way), or "no template of this shape is stored". `AREAS`: for each template this program holds a piece of, where the area stands, and each of its pieces with the program that cuts it.
5. Every step in machine order.
6. The findings by level (F1, F2 … in that order), then the INFO lines.

Lengths are in inches: under 1" to the nearest 1/32" (since Task 59; before, 1/64"), from 1" to the nearest 1/16", with the exact decimal beside it. No clock time and no folder path is in the report; the time the program was sent is the program's own header.

### The data (`--json`)

| Field | What it holds |
|---|---|
| `version` | the checker's version |
| `program` | `name`, `file`, `header_name`, `sent`, `created`, `path_time`, `post`, `post_version`, `toolbar_version`, `cam_version`, `thickness`, `thickness_given`, `lines`, `unknown_lines` |
| `layout` | `file`, `slab` (`source`: scan or drawn, `width`, `height`, `bounds`, `outline`, `drawn_by_hand`, `id`, `marks`: Task 63, the boxes drawn on a remnant's edge), `notes`, `pierce_marks`, `lines`, `dimensions` (Task 49: the CNC programmer's dimensions, never an outline: `value` and `text` (`null` for an arrow with no number), `tips`, `segs`: their lines, drawn thin grey), `frames` (Task 65: outlines drawn round the pieces that are no pieces), `cross_marks` (Task 65: marks drawn as two crossed lines) and `miter_marks_loose` (Task 65: "Miter" marks tied to no edge); `null` when the program has no layout |
| `machine` | every number used, `overridden`, and the slot's reach on the top face and through the stone |
| `pieces` | per piece: `label`, `width`, `height` (its own size, turned with it: Task 56), `turn` (how far it lies turned off the slab's axes, in degrees; 0 when more than 5° off, and then its box is its size), `area`, `bounds` (its box on the slab: where it lies), `at`, `outline` (points), `edges` (its lines and arcs as drawn, with layer and colour), `part`, `cutouts`, `steps`, `freed_at`, `left`; `template` (the template piece it is: `template`, `customer`, `area`, `type`, `received`, `piece`, `piece_id`, `kind`, `black`, `strip`, `turn`, `flipped`, `fit`, `ways`, `settled`, `also`, `extra`; `null`: none fits); `tall` (how a tall splash is known: label or black outline) |
| `cutouts` | the same without `template`, with `piece` |
| `others` | shapes in the layout this program does not cut: `kind` (no cuts, layout only), outline and size, `template`, `tall`, `gone` (Task 49: stone an earlier program cut at this place: `program`, `sent`, `label`, `size`; `null` otherwise), `marked` (Task 65: `words` and `name`, what the CNC programmer wrote in it that says it is not cut now, "Layout Only" or "Later"; `null` otherwise). Every outline, here and under `pieces` and `cutouts`, carries `notes` (his words in it) and `miters` (its edges he marked: `text`, `side`, `line`); a piece also `long` (a miter's ends left long: `side`, `extra`, `at`) and `switch` (it keeps only the little stone a switch leaves) |
| `templates` | `stored` (how many templates the store holds), `given` (how many were given to this check) and `not_read`; `null` when none were given to the check |
| `areas` | per template this program holds a piece of: `template`, `line` (where the area stands, in one sentence), `rows` (`piece`, `black`, `status`), `cut_here`, `pieces`, `not_programmed` |
| `pauses` | Task 73: per pause of the program: `after` (the step), `line`, `said`, `text` (what the operator does, in words), `pieces` (the letters taken off), `into` (which later steps run into their place, and how far), `stone` (the parts that go, as points) |
| `what` | Task 73: what the pieces are to each other: `lines` (the block "What this is") and `line` (it in one line, for the message); both empty when no piece is mitered or has a seam |
| `said`, `unread` | Task 73: the CNC programmer's notes, each once: `text`, `operator` (true: for the operator), `at`; and the places of his writing that could not be read (`at`, `strokes`). His marks are with their outlines (`miters`) and in the program's `joints` |
| `known`, `not_checked` | Task 71: what the caller said is known of the job, or null; and for every program what could not be checked and why: `[{"what": "sink fit", "why": "no cabinet size", "of": ["A1"]}]`, empty when nothing was left out |
| `jobs` | Task 58: per templater's email this program holds a piece of, the job block: `email`, `date`, `subject`, `count` (his pieces by kind), `here` (cut in this program, by name), `others` (`program`, `slab`, `sent`, `pieces`: what the job's other programs cut), `todo`, `done`, `programs` (`program`, `short`, `slab`, `sent`, `this`), `labels` (each piece of this program by name), `backsplash` (Moraware's), `seamed`, `lines` (the block in words, as the message shows it), `crm` (Task 68: the email's job in Moraware as the template check matched it, `status`, `strength`, `job_id`, `name`, `url`, or null; for the WhatsApp message), `customer`, `received`, `areas` (Task 70: the email's customer, when it came and its drawings' areas, for the service's own lookup) |
| `record` | what this program holds, for the checks of later programs: `program`, `sent`, `layout` (a signature of where its pieces lie), and per linked outline `template`, `key` (the piece by kind and shape), `piece`, `black`, `cut`, `label`, `at`, `turn`, `flipped`; `outlines` (Task 49): every outline it cuts, template or not: `label`, `bbox`, `area`, `size` (its own size in words, Task 56), `turn` (when it lies more than 0.1° off the slab's axes), and `outline` (its points) when it is not a rectangle; `slab_box` (Task 78): the slab's box in the layout (left, bottom, right, top), or null |
| `steps` | per step: `n`, `kind`, `line`, `start`, `end`, `length`, `path`, `on`, `frees`; a blade cut also `where`, `depth`, `feed`, `angle`, `half_slot`, `reach_top`, `reach_through`; a run `starts_in`, `pierce`, `comp` |
| `counts`, `step_counts` | findings per level; steps per tool |
| `findings` | `id`, `rule`, `topic` (two words for a message), `level`, `piece`, `step`, `title` (one sentence, lengths as fractions), `lines` (the details, with decimals), `numbers`, `at` (the point on the layout it is about), and `advice` when the finding says what to do (C1: where the blade should stop; the message shows it, the report does not). Task 74: an A12's `kind` is `thickness` when the two sides of a miter joint are programmed for different stone (`mine`, `theirs`, `off`, `to`: the other program); an A9 read from the CNC programmer's marks (`kind` `marks`) is one finding for the program: `square` corners, how many of them `inside`, and `each` piece's; an A4 has `stays`, the share of the left-over that stays in one piece. Since Task 73 a WARNING with a measure also has `short` (its place and measure in a few words) and `rank` (the lowest is the worst), for the one line several of a rule get in a message; an A4's `numbers` name the `others`, the steps that run into the same left-over. Task 65: a C1's `numbers` also say `down` and `up` (the blade goes straight down at its start, comes straight up at its end), `deep`, `graze` and `side` (how deep the slot lies in the piece, whether along its edge, which edge), `through` (how much of it is cut right through) and `marked`; an S6's `kind` is `strip` (Task 64), `long` (a miter's end: `ends`) or `switch` (`switches`) |
| `drawing` | what the pictures for the chat draw besides the rest (Task 44; `null` when it could not be made; Task 46: each `templates` entry also has `cutouts`, the templater's cut-outs as they lie on the layout, `id` and `path`, for every piece found in a template, its edges' colours only when it lies one way round): `slots` (per blade step, the two ends of its slot on the top face), `uncut` (per outline, what is not cut through at the end, as lines; Task 65: without the little stone a switch leaves), `miters` (Task 65: each edge marked "Miter": `label`, `kind`, `text`, `side`, `path`, `inward`), `templates` (per piece found in a template, lying one way round: `label`, `template`, `piece`, `flipped`, `laid`: each line of the template piece with its colour as it lies on the layout, `right_way_up`: the same not turned over, laid over it, for a flipped piece), `cabinets` (the sink cabinets as drawn, laid on the layout), `sinks` (A1 at each sink: `label`, `room`, `wall_limit`, `panel_limit`, `allowance`, `lines`: `what` (panel, wall), `a`, `b`, `d`), `corners` (A9: `at`, `text`, `ok`, `inside`) |
| `report` | the text report |

### The facts of a template

The link reads nothing of a template but its facts, and the template checker writes them in its own run: the `facts` block of `python checker/template_check.py <dxf> [email.txt] --json`, or alone with `--facts`. They are made from the DXF and its email only (the email's other drawings too, `--beside`, once for each: the other side of a mitered edge can be in one of them), so a job record can keep them and the DXF is never read a second time. A fault while making them never fails the template check: the block then holds `error`.

| Field | What it holds |
|---|---|
| `facts_version` | 1. Raised when a field changes its meaning |
| `checker` | the template checker's version |
| `job` | `name`, `customer`, `area`, `type`, `type_guessed`, `type_from`, as the template checker tells them |
| `corner_rule` | R6's own figures: `min_turn` (20°), `max_radius` (12"), `min_radius` (1/32": a smaller arc is a square corner) |
| `pieces` | per piece: `id`, `label`, `kind` (top, splash strip, full-height splash, fireplace piece; since 2026-12-24 also apron and waterfall: what hangs from a top at a mitered edge. The first is "miter" in all that people read, `label` too; here it keeps the name the job's history goes by; these two also have `strip`, whether it is drawn as a plain strip), `what` (a fireplace piece's name), `island`, `area`, `size` (the sides of the smallest rectangle round it), `bbox`, `at`, `ccw`, `outline`, `corners`, `cutouts`, `sink_boxes`, `seams` (Task 58: the seams the templater drew across it: `p0`, `p1`, `length`, `crosses`; since Task 71 also `between`, the two pieces it parts, by name, and a splash's; the piece itself stays the whole outline), `centre_marks`, `centre_lines`, `wall_lines` (Task 85: the templater's black lines behind its red edges, the finished wall) |
| `outline` | the lines and arcs as drawn, in order round the piece: `kind`, `color`, `p0`, `p1`; an arc also `centre`, `radius`, `ccw` |
| `corners` | per corner: `at`, `vertex` (where its two edges meet, or would meet without the radius), `stone` (inside or outside), `radius` (0: square), `square`, `turn`, `colors` (of its two edges), `needs_radius` (R6 asks for a radius at this place, whatever is drawn), `asks` (R6's word for the place), `r6` (its verdict on what is drawn) |
| `cutouts` | per cut-out: `id`, `kind` (sink, cooktop, drop-in, outlet, cut-out, library; and since Task 63 `hole`: a circle the templater drew in an edge colour, listed after the others so no older id moves; its `outline` one `circle`; `polished` false when it is red; A1 never judges it as a sink, A10 compares it), `name`, `colors`, `polished`, `area`, `size`, `at`, `into` (from the front edge towards the wall), `setback` (R3s: to the front and to the back), `outline`, `corners` |
| `sink_boxes` | per sink cabinet: `id`, `color`, `cooktop`, `area`, `what`, `lines` (as drawn), and how it faces: `panels` (left and right, seen from the front), `width_front`, `width_back`, `depth`, `into`, `right`; since Task 85 `held` (`base`, `anchors`, `farmhouse`, `null`: not known) and `held_how`, whose words say so |
| `black_outlines` | the closed black outlines that are not pieces: `id`, `what` (tall splash to come, knee wall, or none), `text`, `rect`, `area`, `size`, `at`, `outline` |
| `wall` | what goes on the wall behind the sinks, as the drawing and its email tell it (R3w): `behind` (`stone`, `tile`, or `null`: not known) and `how` |

Which corners need a radius is decided in one place, `corner_asks()` of the template checker: R6's own findings and `needs_radius` both come from it.

### The sheet

One picture per program, on the template sheets' canvas (3900 × 2250): the slab; the pieces with their letters and sizes; the cut-outs; every blade cut in blue with its slot on the top face in a lighter blue; every waterjet run in red; the pierces as dots; each step's number with an arrow for the way its tool runs there (Task 73); a mark (F1 …) at every CRITICAL, WARNING and CHECK that is about a place; what is left uncut in orange; a purple band and "Miter 45.5°" inside every mitered edge, a teal one and "Seam" inside a seam's (Tasks 65 and 73); the CNC programmer's X and # small and grey, his notes where he wrote them; the stone a pause takes off the table lightly hatched; a left-over that can be saved dashed in green. On the right, "What this is", those findings in words, the lines for the operator, the key, and the notes that found no room in the drawing.

On a piece found in a template, lying one known way round, the sheet also shows what the template adds: the colour of each edge of the templater's drawing as a band just inside the outline (green polished, red wall, yellow appliance); the sink cabinet dashed in blue, with the distances A1 measured from the sink to its panels and to the wall (orange when under the limit); the radius, or "square", at every corner that needs one; "FLIPPED" across a flipped piece; and under the piece's letter the template piece it is. A name with no room under its letter is listed on the right.

The same care as the template sheets, with a layout code of its own (`cnc/placing.py`: `Layout`, `put`, `f_marker`, the template check's own until 2026-12-23): the frame takes every line drawn, so nothing is cropped; every line goes down first, then every text goes where it covers no line and no other text. A test checks both on every made-up job.

### Tests

`tests/cnc_synthetic.py` holds a small CAM: from a short description of a job (a slab, pieces, cut-outs) it writes a program and a layout in the dialect of the real files. The made-up jobs are clean as they come; `tests/test_cnc.py` plants one mistake at a time and checks the finding. No real program or layout is in this repository.

`tests/test_cnc_templates.py` makes each job up twice from one description: a template (`shaped()` of `tests/synthetic.py`), read by the template checker into its facts, and a program that cuts its pieces, turned, shifted or mirrored on its slab. It tests the facts, the link, A1, A6, A9, the flipped piece, the areas, the sheet, and on every made-up drawing that R6's warnings and the facts name the same corners.
