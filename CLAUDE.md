# Laser-Templates (public repo)

Countertop template checker. Reads the DXF a laser templater sends after each job and reports mistakes before the stone is cut. This repo is public and part of a portfolio.

This file has the rules, the commands and where things are. **How each part works, its traps and its history are in `docs/notes/`: read a part's note before you change that part, and write new details there, not here** (Task 72: this file stays under 10 KB).

## Never put in this repo

- Customer names, addresses or job names (the rulebook uses Job A, Job B …).
- Real templates: DXF, PDF or photos from jobs. Tests use the made-up drawings from `tests/synthetic.py`.
- Staff names or emails. The templater is "the templater", the shop owner is "the shop".
- Chat IDs, bot names, Azure resource names, n8n URLs, API keys, tokens. Secrets live in deployment settings only.

Real files, the full rulebook and the job history live in the private repo `laser-templates-private` (next to this folder). Before every commit here, run its privacy scan:

```
python ../laser-templates-private/tools/privacy_scan.py .
```

Do not commit if it reports anything.

The scan knows names, not every number: invent house, slab and job numbers too. Real programs and layouts (`.mpf`, `.asd`) never come here either. In this repo the people are "the templater", "the CNC programmer", "the operator" and "the shop"; a deployment names them with settings.

## Layout

| Part | What it does | Its note |
|---|---|---|
| `checker/` | The template check: `template_check.py` (the rules, the report, the facts for the CNC check), `markup.py` (the pictures), `marks.py` (what is drawn on them), `canvas.py` (where every pin and text goes, the painting), `closer.py` (a full drawing's empty bands shortened), `fonts/`, `email_rows.py` (the email's rows), `legend.py` (another program's drawing in the shop's legend) | `docs/notes/checker.md` |
| `cnc/` | The CNC check: the program and the layout sent to the saw, against the stored templates. No AI. Its pictures have a layout code of their own (`placing.py`) | `docs/notes/cnc.md` |
| `service/` | The web service: `app.py` (routes), `review.py` and `reader.py` (AI review), `store.py` (the job record), `later.py` (what the templater writes after his drawings), `inbox.py` (files from the saw, the messages), `whatsapp.py`, `orchestrator.py`, `moraware.py`, `others.py`, `email_note.py`, `cutouts.py`, `sink_wall.py` | `docs/notes/service.md` |
| `courier/` | The file courier on the saw's PC. Not part of the deployed service | `docs/notes/courier.md` |
| `docs/` | `RULEBOOK.md` and `CNC-RULEBOOK.md` (the rules, redacted), `ARCHITECTURE.md` (routes, records, every setting), the README's pictures. Not deployed | `docs/notes/docs-and-tests.md` |
| `tests/` | Made-up drawings (`synthetic.py`), made-up programs (`cnc_synthetic.py`), what is wrong on a drawn picture (`painted.py`) and the tests. Not deployed | the same |

```
python checker/template_check.py <dxf> [email.txt] [--json | --facts]
python checker/markup.py <out_dir> [--email email.txt] <dxf> [<dxf> ...]
python cnc/cnc_check.py <program.mpf> [<layout.dxf>] [--json] [--picture <png>] [--templates <facts...>]
python -m service.email_preview <dxf…> [--email email.txt] [--subject "…"] [--live] --out email.html
```

## Rules that always hold

**Every check**
- Every finding carries its numbers and its place (`at`), measured where the finding is made. The same files give the same report: no clock time and no folder path in it.
- A fault in the pictures, the facts, the job record, the AI or Moraware never fails a check and never holds a message back.
- Logs carry counts, sizes and timings: never a file name, a customer's name, contents or a key.

**Template check**
- `VERSION` goes up with every change that people can see (a finding, its level, its words, a picture, the form of the email or the post), and the docstring's line with it: the shop looks at tests of a new number before it goes live. `FACTS_VERSION` goes up when a field of the facts changes its meaning.
- Which corners need a radius is decided in one place, `corner_asks()`; which purple edges are joined, and what hangs from a top there, in `miter_joints()`. A rule about tops on cabinets asks `p.hangs` first.
- A new CRITICAL, WARNING or CHECK needs its `email=mail(...)` form (a test checks).
- **On a picture** no two lines of the check's cross, no text lies on a line, a finding's pin stands on the very line it is about, and no piece has its size, but a splash 2" to 6" tall its height; the words don't have one either (`email_rows.named`). A new mark is a method of `marks.Plan` that gives the canvas its spots; it paints nothing itself. On an area's photo no text is under 18 px where the email is 1,000 px wide, but a farmhouse sink's words in its notch and a cut-out's radius inside it. A new field of the result that holds a place goes into `closer.py`'s lists.
- It is the "installation gap", never just "gap" or "wall gap" (R4), with one number everywhere (`gap_text`). What hangs from a top at a mitered edge is a "miter" in all that people read, never an "apron" (`SAID`; the code and the facts keep that name).

**CNC check**
- Code measures every finding, no AI. `CNC_VERSION` and the docstring's line go up together, with every change that people can see, as `VERSION` does.
- Every figure the shop set is in `cnc/limits.py`, with its words and the date. Every number of the machine is in `cnc/machine.py`, with its source. Nowhere else.
- A piece is named by its own size, `Outline.own`; never write `size(*r.outline.size)` for a piece. Lengths go through `cnc/words.py: inch`.
- `cnc/template.py` reads stored facts: it opens no template's DXF and holds no rule of the template check. `cnc/closeups.py` draws from the check's data and never measures.
- A new check is one function in its list, a row in `docs/CNC-RULEBOOK.md`, and a test with a planted mistake and its clean twin.

**Service**
- It never parses a drawing or a program itself: the checkers run in processes of their own.
- The job record: files stay for ever under their SHA-256; a record changes only through `Store.update`; every handler gives the same result when it runs twice, with the same message ids. Test uploads (`X-Courier-Test: 1`) stay in `test/` and change no real record.
- Every chat message goes through `inbox.queue`, and each chat has its own tries. Telegram gets only the shop's own jobs, and every test. A test (a test upload, a re-post, "[TEST]") never goes to WhatsApp. Nothing for WhatsApp may slow Telegram down.
- Moraware is read only, and only the fields in `FIELDS`: never a contact or a note. A job counts only when it is sure (the template date decides); else the text says "job not sure" and nothing is taken from it.
- Code checks every AI answer: no finding raised, no CRITICAL lowered, no number of its own, no question on a never-ask topic.
- `X-Api-Key` is `CHECKER_API_KEY`, `X-Courier-Key` is `COURIER_KEY`; neither opens the other's routes, and with a key not set its routes refuse everyone.
- `service/review_rules.md` and `service/reader_guide.md` are read by the live service at run time: never move or rename them.

**Courier**
- Windows PowerShell 5.1 and plain ASCII only, with long, distinct names at script level. It only reads the watched folder, and never logs the key.

## Tests

- **While you work:** only the test files of the code you changed, for example `python -m pytest tests/test_moraware.py`; a long file with `-n 8`.
- **Once, before a commit that will be deployed:** everything, in parallel: `python tests/run_all.py`. It runs the tests side by side, then those marked `serial` on their own, at low priority.
- Install once: `pip install -r requirements-dev.txt`.
- A test that fails only in parallel gets `@pytest.mark.serial` and one line that says why. Never change what a test checks for that.
- No test reaches a live system (`tests/conftest.py`). One that needs a setting makes up a value itself.
- The private replays and the CNC study: only when a rule of `checker/` or `cnc/` changed (see the private repo).

## How rules change

1. A rule change starts from a case: the shop answers a question or corrects a finding.
2. Change the checker. Keep it deterministic: the same file always gives the same report. Every finding carries its numbers.
3. Add or update a test in `tests/test_checker.py` with a made-up drawing that shows the case.
4. Run the tests ("Tests", above), then the private replay: `python ../laser-templates-private/tools/replay.py`. Every changed report must be explained before `--accept`.
5. Update `docs/RULEBOOK.md` here (redacted) and the full rulebook in the private repo. **Keep `service/review_rules.md` and `service/reader_guide.md` in step with `docs/RULEBOOK.md`, in the same commit:** they are what Claude reads in the review (the reviewer the rules, the job reader the guide to reading the drawings and emails), and `docs/` is not deployed.

## Conventions

- Python 3.12, dependencies in `requirements.txt` (ezdxf, shapely, matplotlib, pytest; the service adds fastapi, anthropic, pillow, pillow-heif, and for the job record azure-storage-blob and azure-identity), pinned for the service. A new service package is pinned to an exact version together with everything it pulls in (`pip freeze` before and after).
- Units are inches. Lengths in reports are rounded to 1/16" unless the rule needs more.
- Levels: CRITICAL, WARNING, CHECK, NOTE, INFO.
- Every number in `README.md` must be true when it is pushed. Look at every new picture before it is committed: the scan cannot read text inside one.
