# Laser-Templates

A checker for countertop templates. A stone shop gets a DXF drawing for every job from its laser templater, and the CNC cuts the stone from that drawing. A mistake in the drawing gets cut into the stone: an overhang left off, a corner with no radius, a wall badly out of square. This project reads each template as soon as it is emailed and reports what it finds before the job goes to the saw.

Built for EMG (Eugene's Marble & Granite), Charleston, SC. **Status: beta.** The measuring code works on real templates; the email trigger, the Telegram report and the learning loop are being built.

![Corner check on a made-up drawing](docs/img/corner-check-demo.png)

## How it works

```mermaid
flowchart LR
    A[New email from the templater<br/>DXF, PDF, photos] --> B[n8n<br/>trigger, files]
    B --> C[Measure<br/>Python, rules R0–R8]
    C --> D[Judge<br/>Claude reads email + photos]
    D --> E[Assemble<br/>code checks every number]
    E --> F[Telegram group<br/>report + drawings]
    F -- reply to a finding --> G[(Lessons)]
    G --> D
```

**Measuring is code; judgment is Claude.** A DXF is a list of lines with exact coordinates in inches. The checker reads them and does the arithmetic: green edge to black cabinet line is the overhang, wall line to red line is the installation gap, and so on. The same file always gives the same numbers, to a thousandth of an inch.

Claude then reads what code can't: the templater's notes, the job photos, and the lessons the shop has confirmed. It can explain a finding or lower a warning, with the reason shown. It never types a measurement: the report prints the numbers straight from the checker, and code checks Claude's part before anything is posted.

## Rules

| Rule | What it checks |
|---|---|
| R0 Drawing | Every piece outline closes. A closed black outline outside every piece (a knee wall drawn beside a bar, a wall area) is listed with its size and keeps its own labels. Pieces with no finish colour, and colours outside the legend, are asked about; a black piece between two green edges is read as green. A straight red line across a top is a seam: left out of the outline and listed (asked about when it stops short of the edge); a loose stub under 1/2" is left out and noted. |
| R1 Overhang | Every polished edge has a cabinet line behind it at the shop standard (a cabinet line that drops along part of an edge, at a dishwasher, is still the cabinet line; the step is reported): 1 1/2" on a kitchen's or a vanity's front, 3/4" to 1" on an exposed end; a bar has no set rule, so its overhangs are reported, not judged. On the picture an overhang off its standard is yellow. A polished edge with no cabinet line means the overhang was never added. A short green end inside a front's overhang (a seating overhang carried past a wall) is the end of that overhang, not a missing cabinet line. Islands are not judged against those standards: the overhang on each side is reported, seating sides labelled. Any other overhang over 8" is shown as a dimension on the picture and in the post (R1b). |
| R1r Raised bars | A top no more than 18" deep, polished on every long side, with nothing inside but its knee wall, is a raised bar on a half wall: no cabinet line needed and nothing judged. Confirmed by the knee wall drawn inside it (the overhang past it is reported), a knee wall outline drawn beside it, or a word (raised, bar top, knee wall …); with only the shape it is asked about. |
| R2 Walls | Out of square, not straight, and bumps inside 6", on every unfinished edge. Warning at 1/2" out of square, a 3/8" straight-cut gap or a 7/32" bump; note from 1/8". A wall that meets the front at an angle (a top that narrows on purpose) is measured against its own straight line only. Not checked on fireplace jobs. |
| R3 Sinks | Whose sink (empty cabinet box, library cut-out or a shop sink's name typed in it, or templated on site), whether the lip size is given (if not, the templater is asked by name), cabinet width, overhang over the sink. Sink fit (R3f, draft): the sink's outer size against the space between the cabinet's side panels; a sink that does not fit, runs past a panel line, or has under 3/4" on a side (the room for the anchors) is reported, with how far to move the cut-out and, under 1/2", a line for the installers: put the sink in the cabinet before the countertop goes on. A red cut-out 21" or more long is a cooktop, and a box round it is the cooktop's cabinet, not a sink cabinet; a smaller one is a drop-in sink (only checked for fitting between the panels). With the lip stated and no sink line drawn, the usual 1/8" reveal is added to the sink's size. Setbacks (R3s): every cut-out's distance from the finished front edge and from the wall, for information. |
| R4 Installation gap | The cut line sits 1/16" or 1/8" inside the measured wall: both are fine, and the gap is written along the edge and in the post. Any other gap is a warning. A red step under 2" at the end of a wall is not judged. |
| R5 Polish | Where polish runs and stops, and how much there is, to the 1/16". Where a wall ends part-way along an edge (red turning green), how much to polish past it, every time and in the chat post; a black stretch in that place is asked about. |
| R6 Corners | No square corner, outside or inside, except where two red (unfinished) edges meet and on a red cut-out (cooktop or drop-in sink): there is never a radius there. One drawn where two red edges meet, or on a cooktop cut-out, is asked about. |
| R7 Range opening | Two yellow (appliance) edges facing each other 20–60" apart: the opening measured at the back, the middle and the front, with the standard range width it is for (24", 30", 36", 48", 60"); asked about when they differ by 1/8" or more, a warning when it is 1/16" or more narrower than that width. |
| R9 Full-height splashes | A tall splash instead of tile: told from the area name ("full height", "fh", "tall splash", "backsplash") or the email subject. No radius checks, no cabinet line or sink; its bottom edge stands on the counter, so it is no wall. Its size and polish in the post. |
| R8 Fireplace jobs | A hearth, surround or mantel: told from the area name in the file name, or, when there is none, from the email subject or text, or from the shape of a surround (an upside-down U round the opening, red only at the feet), never when the drawing shows a cabinet. No radius checks, nothing about cabinet lines, no installation gap, no range opening. Yellow is the flat edge and green the bevel: each flat stretch, where flat turns into bevel along an edge, and the totals per piece, in the report, on the picture and one line per piece in the post. |

Notes the templater writes on the drawing (anything that is not a dimension, a piece label or a lip note) are copied word for word into the report and the post. Every splash's height is written on the picture and listed in the post.

The full rulebook, with the reasoning behind each rule and the open questions, is in [docs/RULEBOOK.md](docs/RULEBOOK.md). The service design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**Colour legend** of the templates: green = polished edge, red = unfinished edge against a wall (the CNC cut line), yellow = flat polish, appliance edge (a range or other appliance sits against it), blue or black box = sink cabinet, black line inside a top = cabinet line, black line outside a red edge = the wall as measured.

## The CNC check

A second check, for the next stage: the program the CNC programmer sends to the saw (a sawjet: a blade and a waterjet) and the layout saved beside it. It reads both files, works out the order of the cuts, and looks for what would spoil stone or stop the job before anything is cut. All of it is measured by code; there is no AI in it.

| Checks | What they look for |
|---|---|
| P1–P8, the program | No thickness, a program that does not end cleanly, a blade cut at the wrong depth, a sideways rapid with the head low, a jet ON without its OFF, unusual feeds, lines the reader does not know |
| C1–C6, the program against the layout | The round blade's slot on the top face cutting into the next piece (it runs 4.3" past the end of a cut in 1 1/4" stone), a waterjet start or a pierce on a piece, the jet offset to the wrong side, a piece outside the slab, a blade line not half a blade outside its edge |
| S1–S7, the order of the cuts | A blade cut after the waterjet has started, a run that starts in solid stone, a cut-out finished after its piece is free, a piece or cut-out that is not cut free when the program ends, an outline no cut touches |
| A2–A8, the shop's own list | A waterjet start too close to the edge of a hole, pieces too close for two blade cuts, a blade cut into a left-over worth saving, open lines in the layout, a piece laid so close to the slab's edge that the blade runs half off the stone |
| T1–T3, A1, A6, A9, against the templater's drawing | Each piece is found in the stored templates by its shape (file names do not link them). Then: a piece laid out as a mirror image, a sink cut-out too close to a cabinet panel or the back wall, a tall splash cut together with the counters, a square corner where the template check's rule asks for a radius, and a piece that an earlier program already cut |

Each program gets a report and one sheet: every cut numbered in machine order, the blade's slots, and a mark at each finding; on a piece found in a template also the colours of the templater's edges, the sink cabinet with the measured distances, and the radius at every corner that needs one. The rules, the machine's numbers and the results on ten sample programs are in [docs/CNC-RULEBOOK.md](docs/CNC-RULEBOOK.md). The checker and its tests are here; the route into the service comes next.

**How the two checks work together.** They do not send each other messages. Each writes what it measured into one job record, and reads what the other wrote (`service/store.py`): every template the service checks is kept there with its facts, each file under its SHA-256, each record written only if nobody changed it meanwhile, with an event log of what happened. The store is a folder on one PC or a container in cloud blob storage that the service signs in to with its own identity: no key anywhere. It gets 5 seconds and can never fail a check.

The link needs no second reading of a template: the template checker writes the facts of each drawing in its own run (`--facts`), and the CNC check reads only those. An area often takes several programs, because its pieces do not fit on one slab: the check keeps a checklist of each template (which program cuts which piece, what is not programmed yet) from the records of the programs before.

The service checks each program as it arrives: a small courier on the saw's PC uploads each file the moment the CNC programmer saves it (`courier/`: a PowerShell script started by Windows Task Scheduler, which only ever reads that folder), the service checks the program when it is complete (in a process of its own, with the few stored templates that can fit and what earlier programs of the same area cut), and the shop gets a chat message with the picture and the report when there is a mistake or a warning, about half a minute after the save. A program saved again gets a message only when something changed: what is fixed, what is still there, what is new. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), "The CNC inbox".

```bash
python cnc/cnc_check.py program.mpf layout.dxf                      # the report
python cnc/cnc_check.py program.mpf layout.dxf --json --picture sheet.png
python cnc/cnc_check.py folder-of-programs                         # each program with the layout of the same name
python checker/template_check.py template.dxf --facts > facts.json  # what the CNC check needs to know of a template
python cnc/cnc_check.py program.mpf layout.dxf --templates facts.json --so-far cut-so-far.json
```

## Run it

```bash
pip install -r requirements.txt
python checker/template_check.py "jane doe - kitchen_Exploded View.dxf" [email.txt]
python checker/markup.py out "jane doe - kitchen_Exploded View.dxf"      # out/markup-0.png (+ out/detail.png)
python checker/markup.py out --email-pictures "jane doe - kitchen_Exploded View.dxf"   # + out/email-0-1.png …: one per group of tops, its notes on the right
python -m pytest tests
```

The job type (vanity, bar, kitchen, fireplace) comes from the area name in the file name, `customer - area_Exploded View.dxf` (a fireplace job also from the email or the shape, R8). The email file may start with a `Subject: …` line; the service writes one. Set `TEMPLATER_NAME` to have reports name the templater. Add `--json` to get the findings as JSON, with the text report inside.

### The web service, locally

The automation calls the checker over HTTP (`service/app.py`, FastAPI). To run it on your own machine, from the repo root:

```bash
CHECKER_API_KEY=dev-only-key uvicorn service.app:app --port 8000
# Windows PowerShell:  $env:CHECKER_API_KEY="dev-only-key"; uvicorn service.app:app --port 8000

curl http://127.0.0.1:8000/health
curl -H "X-Api-Key: dev-only-key" \
     -F "files=@jane doe - kitchen_Exploded View.dxf" \
     --form-string "subject=Jane Doe kitchen" --form-string "email_text=sink lip 1 inch" \
     http://127.0.0.1:8000/check
```

The answer holds the findings per drawing, a short Telegram message, the email to the templater (a short checklist per drawing with its pictures inside; with an `email` block in the request, the whole message for the Gmail API), the full text report, one high-resolution markup picture per drawing (every finding numbered as in the message, overhangs, island sides, sink cabinet sizes and the free space round the sink, polish where the wall ends) and, only when there is a real problem to see up close, one close-up picture. In the cloud it runs under gunicorn: `gunicorn -w 2 -k uvicorn.workers.UvicornWorker -t 180 service.app:app`, with the key in the app settings. The request and response are described in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#the-service-contract).

**AI review.** With `ANTHROPIC_API_KEY` set, the service reviews each email with Claude in three parts (model `claude-opus-5-5` unless `REVIEW_MODEL` says otherwise). A job reader (`service/reader.py`) gets the templater's note, up to six photos and the markup picture of each drawing, and describes the job as a whole: the room, which wall each top runs along, what each top is (a raised bar on a half wall, a counter on cabinets), what the photos show, and what they leave open. A reviewer (`service/review.py`) then judges the checker's findings with the shop's rules, that reading and the checklist rows the templater's email will show: a short summary, a plain-words note on the findings that need one, and at most three questions. Code checks both answers before anything is used. A finding ID that does not exist is dropped, a critical finding is never lowered and nothing is raised, a note with a length the checker did not measure is replaced, so every number in the post still comes from the checker, and a question that repeats what the checklist already says, or asks what the shop never wants asked, is dropped. If the reader fails, a single call does the whole review instead (`REVIEW_MODE=single` always does); if the review fails or takes longer than 120 s, the code-only result goes out with one line saying why. Without a key the review is off and the post says so. Details in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#the-ai-review).

## Repository layout

```
checker/template_check.py     the checker: reads the DXF, runs R0–R8, prints the report
checker/markup.py             the pictures: one markup sheet per drawing, close-ups only for real problems, pictures for the email
checker/evidence_corners.py   the older corner-check picture (the image above; the service no longer sends it)
cnc/cnc_check.py              the CNC check: reads a saw program and its layout, prints the report (--json, --picture)
cnc/mpf.py, cnc/layout.py     its readers: the program, and the layout (a tolerant DXF reader)
cnc/sequence.py, cnc/checks.py   the order of the cuts, and the checks P, C, S and A
cnc/template.py, cnc/link.py     the facts of the stored templates; the link of each piece to its template by shape
cnc/template_checks.py, cnc/areas.py   the checks against the templater's drawing; one area cut in several programs
cnc/machine.py, cnc/limits.py    the machine's numbers, and the shop's figures
cnc/report.py, cnc/picture.py    the report and the data; the sheet
service/app.py                web service: POST /check (multipart) or /check-json (base64) with the files, get findings back
service/store.py              the job record: what the template check and the CNC check leave for each other (a folder, or blob storage)
service/inbox.py              the CNC inbox: files from the saw's PC, the check when a program is complete, the message to the shop
courier/                      the file courier for the saw's PC (Windows PowerShell 5.1): courier.ps1, install, status, uninstall
service/review.py             AI review: runs the job reader and the reviewer; code checks both answers
service/reader.py             AI review, part 1: the job reader (photos, drawing pictures, the note)
service/review_rules.md       the rulebook, condensed, for the reviewer
service/reader_guide.md       how to read the drawings and emails, for the job reader
service/photos.py             resizes job photos for the review (run in its own process)
tests/synthetic.py            made-up drawings used by the tests
tests/test_checker.py         checker tests
tests/test_service.py         service tests
tests/test_store.py           job record tests: both backends, two writers at once, a store that fails or is slow
tests/test_review.py          AI review tests (fake API client, no network)
tests/cnc_synthetic.py        made-up saw programs and layouts: a small CAM for the tests
tests/test_cnc.py             CNC check tests
tests/test_cnc_templates.py   the CNC check against made-up templates: the link, the sink, tall splashes, the radius, the areas
docs/RULEBOOK.md              rules, reasoning, open questions
docs/CNC-RULEBOOK.md          the CNC check's rules, the machine's numbers, results on the sample programs
docs/ARCHITECTURE.md          how the agent runs
```

## Data

Real templates are customer data and are not in this repository. The tests use made-up drawings, and the rulebook replaces job names with letters. API keys and bot tokens live in the deployment settings, never in the code.
