<p align="center">
  <img src="docs/img/hero.png" alt="Laser-Templates: three AI agents that check every countertop job before the stone is cut" width="100%">
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Claude Opus 5.5" src="https://img.shields.io/badge/Claude-Opus%205.5-D97757?logo=anthropic&logoColor=white">
  <img alt="Azure" src="https://img.shields.io/badge/Azure-App%20Service%20%2B%20Blob%20Storage-0078D4?logo=microsoftazure&logoColor=white">
  <img alt="n8n" src="https://img.shields.io/badge/n8n-workflows-EA4B71?logo=n8n&logoColor=white">
  <img alt="PowerShell 5.1" src="https://img.shields.io/badge/PowerShell-5.1-5391FE?logo=powershell&logoColor=white">
  <img alt="tests" src="https://img.shields.io/badge/tests-3%2C067-2ea44f">
  <img alt="status" src="https://img.shields.io/badge/status-production%20beta-orange">
</p>

**Laser-Templates checks a stone countertop job at every hand-off, before anything is cut.** A laser templater measures the cabinets and walls and emails a drawing; a CNC programmer lays the pieces out on a slab and sends a program to the saw; an operator cuts. A mistake at any step is cut into the stone. Three agents watch the whole path: one checks each template the moment it is emailed, one checks each saw program the moment it is saved, and one reads the whole job's record to say whose a problem is and what to ask them. Built for one shop, EMG (Eugene's Marble & Granite) in Charleston, SC, and running there since December 2026 (beta).

## At a glance

| Number | Where it comes from |
|---|---|
| **147** templates measured | every drawing in the templater's emails since mid-September 2026, each stored with its facts |
| **305** saw programs checked | every complete program from the saw's PC but one test piece: 159 live, all 305 in an offline study |
| **17 s** from a saved program to the chat | measured when the courier's install was rehearsed: files saved, checked, message in the shop's chat |
| **26¢** and **40 s** of AI per template email | medians of 12 test emails; two Claude calls, on average 47,000 tokens in and 3,200 out |
| **13 of 16** orchestrator answers passed its code gate | replayed on 16 real programs with findings: 3 answers were stopped by code, **4¢** per program |
| **19** template rules, **33** CNC checks | every finding carries its numbers; the rulebooks say where each figure came from |
| **49 of 49** emails matched to the job the shop named | the templater's last 50 emails, each marked by the shop (one left open): 44 were right by name and address alone, all 49 once the date of the template visit on the CRM's calendar decides; read only |
| **3,067** tests | made-up drawings and programs; no test calls the API, the CRM or the cloud |

## How the three agents work together

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/architecture-dark.svg">
  <img alt="The three agents: the template agent and the CNC agent write into one job record; the orchestrator reads it and posts to the shop's chat" src="docs/img/architecture-light.svg" width="100%">
</picture>

- **Template agent**, once per email. n8n picks up the templater's email (the DXF, a PDF, photos, a note). Code measures every edge of the drawing: the overhang past the cabinet line, the installation gap at each wall, walls out of square, the sinks, every corner's radius, the splashes. Then two Claude calls: a **job reader** describes the job from the note, the photos and the drawing pictures, and a **reviewer** judges the findings with the shop's rules. A **code gate** checks both answers before anything is used. Out comes the answer to the templater, area by area: one big photo with every finding marked on it, a zoomed photo of each critical one, and a short checklist. The shop's chat gets the same photos and a summary.
- **CNC agent**, once per program. A small courier on the saw's PC uploads each file the moment the CNC programmer saves it. The agent reads the program and its layout, puts every cut in machine order and runs 33 checks: the round blade's slot running into the next piece, a piece too close to the slab's edge, a waterjet that starts in solid stone, a cut-out finished after its piece is free. It finds each piece in the templater's drawing by its shape alone, so it can check the sink against the cabinet and the wall, the radius at every corner, a piece laid out mirrored. Every program of the shop's own jobs gets a message with a photo of its whole slab, its sheet and its report, clean or not, and a critical finding is never held back, not even for a file saved before the courier was watching. The programs of the shop's other managers, for whom no template comes in, are checked too, for the shop's WhatsApp group, with what the CRM's forms and any drawing at hand say, and each report names what it could not check. **No AI: every finding is measured.**
- **Orchestrator agent**, once per finding. Every message of the CNC inbox passes through one place. When a program of the shop's own job has a critical finding or a warning, Claude gets the findings and **four read-only tools** over the job record (the template, the program's check, the area's checklist, the program's history) and answers in a fixed schema: whose it is (the templater, the CNC programmer, the operator, or unclear), why, the question to ask, and how urgent. Code checks the answer (every number must come from a tool or a finding, every finding it cites must exist), and three lines go under the message. Nothing is ever sent to anyone but the shop.
- **The job record** is how they coordinate. The agents never call each other: each writes what it measured into one store and reads what the others wrote, and every step is logged as an event.

<details>
<summary>The same diagram as text (Mermaid)</summary>

```mermaid
flowchart LR
    G[Gmail<br/>the templater's email] --> N[n8n] --> T[Template agent<br/>measure · Claude reader · Claude reviewer · code gate]
    T --> E[Email to the templater]
    P[Saw's PC<br/>AlphaCAM program + layout] --> C[Courier<br/>PowerShell] --> K[CNC agent<br/>33 checks, no AI]
    T --> R[(Job record<br/>Azure Blob Storage)]
    K --> R
    R --> O[Orchestrator agent<br/>Claude + read-only tools · code gate]
    K -- events --> O
    O --> TG[Telegram<br/>the shop's chat]
    W[n8n watchdog] --> K
    M[Moraware CRM<br/>read only] --> T
```
</details>

## See it work: one real job, start to finish

Job A is a real job from December 2026: a kitchen and two bathroom vanities. Every name, address and note is taken out; the slab ID is real.

**1. The templater's drawings, checked.** Each area is one big photo, as the template check's email shows it: everything the templater drew, with what the check measured right at its place. The kitchen: 1 1/2" past the cabinet line at every front, a 30" range opening measured in three spots, 2" at an exposed end where 1 1/8" is the most, a raised bar on its knee wall, a sink 9/16" off the middle of its cabinet. The dashes are walls with no wall line, so the templater is asked what installation gap was added there.

<p align="center"><img src="docs/img/job-a-template-kitchen.png" alt="Job A's kitchen: the whole area in one photo, with ten pins" width="85%"></p>

The master vanity: the 1/16" installation gap at every wall, the 4" splashes, each sink 4" from the front edge, 6" and 5 7/8" from the wall. Two pins ask whether the sinks are meant to sit 5/8" and 3/4" off the middle of their cabinets. The other two, as the photo is made from the drawing alone, ask for the sink lips; the templater's email gave them (1").

<img src="docs/img/job-a-template.png" alt="Job A's master vanity: the whole area in one photo, with four pins" width="100%">

Under each photo stands its checklist, with the questions. Only a critical finding also gets a zoomed photo.

**2. The CNC programmer's layout.** The pieces nested on the slab in AlphaCAM: blade paths cyan, waterjet red, the saw table's zones 1 to 5.

| AlphaCAM | The pieces on the saw's table |
|---|---|
| <img src="docs/img/job-a-alphacam.png" alt="AlphaCAM with Job A's layout"> | <img src="docs/img/job-a-alphacam-closeup.png" alt="Job A's layout on the saw's table"> |

**3. The CNC check's sheet.** The courier sends the program and its layout the moment they are saved. The CNC agent puts the 36 steps in machine order and finds all four pieces in the templater's drawing by shape alone, each within 0.001". Nothing to report: the sinks sit 5 13/16" and 5 15/16" from the top's cut edge at the wall (a vanity needs 5"), every corner of the cut-outs has its R 1 3/4", and the 139 3/4" × 52 3/4" left-over is kept for another job.

<img src="docs/img/job-a-cnc-sheet.png" alt="The CNC check's sheet of Job A's master vanity program" width="100%">

**4. Every cut, in order.** The same program as the agent reads it: 18 blade cuts, 5 pierces and 13 waterjet runs. Each piece turns green when it is cut free.

<img src="docs/img/job-a-cuts.gif" alt="Job A's master vanity program, cut by cut" width="100%">

**5. When something is off.** The same job's kitchen program had four findings. The L-shaped top was laid 3/32" from the slab's edge, so on steps 1 and 2 part of the blade would run off the stone, and the sink sat 5 3/8" from the back wall.

<img src="docs/img/job-a-kitchen-sheet.png" alt="The CNC check's sheet of Job A's kitchen program, four findings marked" width="100%">

The shop's chat gets the findings in plain words. The orchestrator adds the last three lines: whose it is, why, and the question for the CNC programmer.

<p align="center"><img src="docs/img/job-a-chat.png" alt="The chat message for Job A's kitchen program with the orchestrator's lines" width="500"></p>

<sub>The message as the CNC inbox builds it, with every name taken out. The check ran on December 14 with CNC check 0.2, when the limit behind a kitchen sink was 5 1/2" (as it is again since 0.26, with a stone splash). The orchestrator's lines are its real answer from a replay over that stored check on December 15: it read the template and the program through its tools, and the replay sent nothing.</sub>

<!-- Photos of the shop: when docs/img/photos/ holds them (see the README there), show them here, e.g.
<p align="center">
  <img src="docs/img/photos/saw.png" width="32%"> <img src="docs/img/photos/slabs.png" width="32%"> <img src="docs/img/photos/top.png" width="32%">
</p>
-->

## Engineering highlights

- **Code measures, Claude judges, code checks Claude.** Every number comes from geometry in code (`checker/`, `cnc/`), and the same file always gives the same report. Claude reads what code cannot: the templater's note, the photos, the job's story. A gate in code checks every AI answer before it is used: it refuses finding IDs that do not exist and numbers no measurement gave, never lets a critical finding be lowered, and caps the lengths (`service/review.py`, `service/orchestrator.py`).
- **Three agents, one job record, events.** No agent calls another. The template agent writes each drawing's facts, the CNC agent writes each program and its result, the inbox turns each finding into an event, and the orchestrator reads the whole story through read-only tools (`service/store.py`, `service/inbox.py`, `service/orchestrator.py`).
- **Replay before a rule ships.** Every rule change is run against 59 real templates and 10 real saw programs, kept in a private repo with their accepted reports, and 20 mistakes planted in real programs must still be caught. A changed report must be explained before the baseline moves.
- **A store you can run twice.** Files are kept under their SHA-256. A record is written only if nobody changed it since it was read, every handler gives the same result when run twice, and the service signs in with its managed identity: no key and no connection string anywhere.
- **A courier that cannot hurt the saw's PC.** Windows PowerShell 5.1 under Task Scheduler, with no window on the screen. It only reads the folder, opening files with full sharing, and only sends to one HTTPS address. A heartbeat and an n8n watchdog notice when it stops. A ledger on the PC and the content-addressed store make every upload safe to repeat, and older files come on request at 30 a minute (`courier/`).
- **Bounded AI.** The orchestrator gets 60 s and 10 cents per event and the review 120 s. A failed or slow AI call never stops the code-only result from going out.
- **Private by default.** No real drawing or program is in this repo. A privacy scan runs before every commit here, and the logs carry counts, sizes and timings, never a name.

## Tech stack

| Part | Built with |
|---|---|
| Measuring | Python 3.12, ezdxf, Shapely |
| Pictures | Matplotlib (a layout engine of its own: no two lines cross, and no text lies on a line), Pillow |
| AI | Claude Opus 5.5 through the Anthropic SDK: structured outputs, strict tool use |
| Service | FastAPI under gunicorn on Azure App Service (Linux) |
| Job record | Azure Blob Storage, signed in with a managed identity |
| Automation | n8n Cloud: the Gmail trigger, Telegram, WhatsApp through a gateway, a schedule as the courier's watchdog |
| Courier | Windows PowerShell 5.1 and Task Scheduler |
| Tests | pytest, fake Claude clients, a small CAM that writes made-up saw programs |

## Run it

```bash
pip install -r requirements.txt
python -m pytest tests                                                  # 3,067 tests; the courier's need Windows
python tests/run_all.py                                                 # the same in parallel (pip install -r requirements-dev.txt)

python checker/template_check.py "jane doe - kitchen_Exploded View.dxf" [email.txt]
python checker/markup.py out "jane doe - kitchen_Exploded View.dxf"      # out/photo-0.png and the full-size sheet, out/markup-0.png
python checker/template_check.py "jane doe - kitchen_Exploded View.dxf" --facts > facts.json
python cnc/cnc_check.py program.mpf layout.dxf --templates facts.json --picture sheet.png
python docs/readme_images.py hero                                       # the pictures of this page are drawn by code
```

The job type (vanity, bar, kitchen, laundry, bench, fireplace and so on) comes from the area name in the file name, `customer - area_Exploded View.dxf`. `--json` gives the findings as data, with the text report inside. Set `TEMPLATER_NAME` and `CNC_PROGRAMMER_NAME` to have reports name the people.

<details>
<summary>The web service on your own machine</summary>

```bash
CHECKER_API_KEY=dev-only-key uvicorn service.app:app --port 8000
# Windows PowerShell:  $env:CHECKER_API_KEY="dev-only-key"; uvicorn service.app:app --port 8000

curl http://127.0.0.1:8000/health
curl -H "X-Api-Key: dev-only-key" \
     -F "files=@jane doe - kitchen_Exploded View.dxf" \
     --form-string "subject=Jane Doe kitchen" --form-string "email_text=sink lip 1 inch" \
     http://127.0.0.1:8000/check
```

The answer holds the findings per drawing, the chat summary, the email to the templater (area by area its photo and its checklist), the same photos for the chat, the full report and one full-size sheet per drawing. With `ANTHROPIC_API_KEY` set, each email is reviewed by Claude (`claude-opus-5-5` unless `REVIEW_MODEL` says otherwise); without it, the review is off and the summary says so. The CNC inbox (`/cnc/files`, `/cnc/heartbeat`, `/cnc/watch`, `/cnc/status`) and the job record are switched on by settings. The contract, every setting and every route are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
</details>

## Roadmap

- **Moraware lookups** (live): each email's job found in the shop's CRM by its name, its address and the date of its template visit on the CRM's calendar, and its forms read (backsplash, sink, edge, material), read only, so that the sink rule knows whether a stone splash or tile goes behind the sink. A job with no template date near the email is named as "not sure" and nothing is taken from it. Next: a drawing sent again days after its template.
- **WhatsApp** (live since December 2026): the CNC check's reports also in the shop's WhatsApp group, a short text with the job's CRM link, then the sheet and every close-up at twice the density; each chat with its own tries.
- **Every manager's jobs** (live since December 2026, in WhatsApp): every program is checked, whoever's job it is. With no template, its job is found in the CRM by the program's file name, and the job's forms and files and other templaters' drawings stand in; each report says what it had and what it could not check. Next: those drawings straight from the managers' emails.
- **The answer by email** (live since December 2026): the check answers the templater in his own thread, with the team in copy: of each area its photo, its checklist and the questions, a sink's lip that is not written among them.
- **What the templater writes later** (built in December 2026, not switched on yet): his words in a thread after his drawings, such as a sink's lip or "it sits on its base", are kept with the drawings, and the CNC check counts with them. He gets no answer to them.
- **Telegram replies as verdicts**: a reply to a finding (right, wrong, already fixed) becomes a lesson that the reviewer and the orchestrator read next time.

## The rules

The colours of a template: green is a polished edge, red an unfinished edge against a wall (the CNC's cut line), yellow a flat polish or an appliance edge, a blue or black box a sink cabinet (or, longer than 48", the cabinet under the top), a black line inside a top the cabinet line, a black line outside a red edge the wall as measured.

<details>
<summary><b>The template check: 19 rules, R0 to R10</b></summary>

| Rule | What it checks |
|---|---|
| R0 Drawing | Every piece outline closes. A closed black outline outside every piece (a knee wall drawn beside a bar, a wall area) is listed with its size and keeps its own labels. Pieces with no finish colour, and colours outside the legend, are asked about; a black piece between two green edges is read as green. A straight red line across a top is a seam: left out of the outline and listed (asked about when it stops short of the edge); a loose stub under 1/2" is left out and noted. |
| R1 Overhang | Every polished edge has a cabinet line behind it at the shop standard (a cabinet line that drops along part of an edge, at a dishwasher, is still the cabinet line; the step is reported): 1 1/2" on a kitchen's or a vanity's front, 3/4" to 1" on an exposed end (up to 1 1/8" is fine there); a bar has no set rule, so its overhangs are reported, not judged. A polished edge with no cabinet line: the overhang was never added where the top is only as deep as a bare cabinet; everywhere else the templater is asked. Where a top goes round the end of a wall its edge is flush with the wall's other face: no overhang there. Islands are not judged against those standards: the overhang on each side is reported, seating sides labelled (R1i). Any other overhang over 8" is shown as a dimension (R1b). |
| R1r Raised bars | A top no more than 18" deep, polished on every long side, with nothing inside but its knee wall, is a raised bar on a half wall: no cabinet line needed and nothing judged. Confirmed by the knee wall drawn inside it, a knee wall outline drawn beside it, or a word (raised, bar top, knee wall …); with only the shape it is asked about. |
| R2 Walls | Out of square, not straight, and bumps inside 6", on every unfinished edge. Warning at 1/2" out of square, a 3/8" straight-cut gap or a 7/32" bump; note from 1/8". A wall that meets the front at an angle is measured against its own straight line only. Not checked on fireplace jobs. |
| R3 Sinks | Whose sink (an empty cabinet box, a library cut-out or a shop sink's name typed in it, or templated on site), whether the lip is written for that room, in the email or on the drawing (if not, the templater is always asked: no drawn line answers it), the cabinet width, the overhang over the sink. Sink fit (R3f): a customer's undermount sink in a kitchen needs 2 1/8" from its cut-out to each side panel of its cabinet, with a 1" lip: room for the installers' anchors, or 1 1/8" when it sits on its base. Less is critical, and the finding says what it counted, the reveal and the lip, and which of them is only assumed. Every other sink: its outer size against the space between the panels. The sink's center (R3c): the middle of its cut-out, or the line the templater drew for it, against the middle of its cabinet; more than 1/4" off is a warning. Setbacks (R3s): every cut-out's distance from the finished front edge and from the wall. A red cut-out 21" or more long is a cooktop; a smaller one a drop-in sink. |
| R3w Sink and wall | The back of an undermount sink against the finished wall, the templater's black line where he drew one: 5 1/2" with a stone splash or when it is not known, 4 3/4" with tile, 5" in a vanity, so the faucet and its handle have room. What goes on the wall comes from the drawing, the email, then the job's form in the shop's CRM. When a photo shows bare studs behind a sink, the templater is asked to confirm he allowed the usual 1/2" for the sheetrock; the wall stays where he drew it. |
| R4 Installation gap | The cut line sits 1/16" to 1/8" inside the measured wall, and every wall shows its number. Another size is a warning, and so is every wall with only a cut line and no wall line: the templater is asked whether 1/16", 1/8" or none was added there. |
| R5 Polish | Where polish runs and stops, and how much there is, to the 1/16". Where a wall ends part-way along an edge (red turning green), how much to polish past it (R5a); a black stretch in that place is asked about. On a tall splash the email gives a length only where the color changes along an edge; its top edge left rough past the upper cabinet, at a polished end, is critical. |
| R6 Corners | No square corner, outside or inside, except where two red (unfinished) edges meet and on a red cut-out (a cooktop or drop-in sink): there is never a radius there. |
| R7 Range opening | Two yellow (appliance) edges facing each other 20–60" apart: the opening measured at the back, the middle and the front, with the standard range width it is for; asked about when they differ by 1/8" or more. |
| R8 Fireplace jobs | A hearth, surround or mantel, told from the area name, the email or the shape of a surround. No radius checks, no cabinet lines, no installation gap. On the hearth yellow is the flat edge and green the eased polish: an edge profile (a bevel) only where the templater names one, shown with his own words, and a question when his words leave it open. |
| R9 Full-height splashes | A tall splash instead of tile, told from the area name, the email subject or its shape (outlets, 8" or more tall). No radius checks, no cabinet line or sink; its bottom edge stands on the counter. A bottom line drawn a little past the corners is read between the edges, an outlet is never a piece, and the height is the one over most of its length. Every other red edge has its installation gap checked as on a top (R4). Its outlets stand at one height above the counter (more than 1/16" apart is a warning) and 2" or more from the splash's end, a window or a seam: less is critical, because the stone may crack there. The post and the email give every installation gap, what is polished and each outlet's place; the pictures show the templater's black lines just outside the edges. |
| R10 Mitered edges | A purple edge is cut at 45° and is one of two sides that are joined on site. Each is matched with its other side: the edge drawn facing it, the ends of two miters at a corner, an edge as long as it, or one in another drawing of the email. No other side, or two sides of different length, is a warning. What hangs from a top there is a miter or a waterfall, never a splash or a top with a missing overhang. The cabinet stays 1 1/4" or more behind a mitered edge, or the miter cannot be attached: less is a warning. A waterfall's height is given at both sides and in the middle. |

<img src="docs/img/corner-check-demo.png" alt="The corner check on a made-up drawing" width="70%">

The full rulebook, with the reasoning behind each rule and the open questions: [docs/RULEBOOK.md](docs/RULEBOOK.md).
</details>

<details>
<summary><b>The CNC check: 33 checks, no AI</b></summary>

| Checks | What they look for |
|---|---|
| P1–P8, the program | No thickness, a program that does not end cleanly, a blade cut at the wrong depth, a sideways rapid with the head low, a jet ON without its OFF, unusual feeds, lines the reader does not know |
| C1–C6, the program against the layout | The round blade's slot on the top face cutting into the next piece (it runs 4.3" past the end of a cut in 1 1/4" stone), a waterjet start or a pierce on a piece, the jet offset to the wrong side, a piece outside the slab, a blade line not half a blade outside its edge |
| S1–S7, the order of the cuts | A run that starts in solid stone, a cut-out finished after its piece is free, a piece or cut-out that is not cut free when the program ends, an outline no cut touches |
| A2–A8, A12, the shop's own list | Two mitered pieces that meet but are programmed for different stone, a waterjet start too close to the edge of a hole, pieces too close for two blade cuts, a blade cut into a left-over worth saving, open lines in the layout, a piece laid so close to the slab's edge that the blade runs off the stone |
| T1–T4, A1, A6, A9, against the templater's drawing | Each piece found in the stored templates by its shape. Then: a piece laid out as a mirror image, a sink cut-out too close to a cabinet panel or the back wall, a tall splash cut together with the counters, a square corner where the template check asks for a radius (with no drawing: where the CNC programmer's own marks say that two polished edges meet), a piece an earlier program already cut, a program taken for the shop's job by its name only |
| M1–M2, a job with no template | The stone left behind a sink, whichever side the wall is on, against what a faucet and the splash need; three faucet holes against the spread the CRM's form gives |

Each program gets a report and one sheet: every cut numbered in machine order, the blade's slots, a mark at each finding, and on a piece found in a template the colours of the templater's edges, the sink cabinet with the measured distances, and the radius at every corner that needs one. The rules, the machine's numbers and the results on ten sample programs: [docs/CNC-RULEBOOK.md](docs/CNC-RULEBOOK.md).
</details>

## Repository layout

<details>
<summary>What is where</summary>

```
checker/template_check.py     the template check: reads the DXF, runs R0–R10, prints the report (--json, --facts)
checker/markup.py             the pictures: each area's big photo, a zoomed photo of each critical finding, the full-size sheet
checker/marks.py, checker/canvas.py   what the check draws on a drawing; where every pin and text goes, and the painting
checker/closer.py             a full drawing with its empty bands shortened, so that its texts stay readable
checker/fonts/                the pictures' typeface (Inter, SIL Open Font License)
checker/email_rows.py         the email's checklist rows in words
checker/legend.py             another template program's drawing, written again in the shop's legend
cnc/cnc_check.py              the CNC check: reads a saw program and its layout, prints the report (--json, --picture)
cnc/mpf.py, cnc/layout.py     its readers: the program, and the layout (a tolerant DXF reader)
cnc/sequence.py, cnc/checks.py   the order of the cuts, and the checks P, C, S and A
cnc/template.py, cnc/link.py     the facts of the stored templates; each piece found in its template by shape
cnc/template_checks.py, cnc/areas.py   the checks against the templater's drawing; one area cut in several programs
cnc/known.py                  a program with no template: what can be judged, and what was not checked
cnc/machine.py, cnc/limits.py    the machine's numbers, and the shop's figures, each with its source
cnc/report.py, cnc/picture.py    the report and the data; the sheet
cnc/closeups.py, cnc/placing.py  the photo of the whole slab and the close-ups of the findings; where the sheet's texts go
service/app.py                the web service: /check, /check-json, /cnc/templates, /templates/note and the CNC inbox's routes
service/review.py, service/reader.py   the AI review: the job reader, the reviewer and the gate
service/orchestrator.py       the orchestrator: every message of the CNC inbox, Claude's turn with read-only tools, its gate
service/inbox.py              the CNC inbox: files from the saw's PC, the check when a program is complete, the message
service/others.py             a job with no template: the CRM's forms and files, other templaters' drawings
service/whatsapp.py           the CNC message for WhatsApp: a short text, the sheet, the close-ups at twice the density
service/store.py              the job record: a folder or Azure Blob Storage behind one interface
service/later.py              what the templater writes after his drawings, kept with them for the CNC check
service/sink_wall.py          the sink against the back wall, after the job reader has seen the walls
service/moraware.py           the email's job in the shop's CRM, read only, through the shop's bridge
service/email_note.py         the email to the templater: area by area its photo and its checklist; the message for the Gmail API
courier/                      the file courier for the saw's PC (Windows PowerShell 5.1)
tests/                        3,067 tests on made-up drawings (synthetic.py) and made-up saw programs (cnc_synthetic.py)
docs/                         the rulebooks, the architecture, and the code that draws this page's pictures
```
</details>

## Data

Real templates and saw programs are customer data and are not in this repository: the tests use made-up drawings and programs, the rulebooks call jobs Job A, Job B …, and the pictures above were made from copies with every name taken out. API keys and tokens live in the deployment settings, never in the code.
