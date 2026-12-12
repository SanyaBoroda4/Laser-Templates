# Laser-Templates (public repo)

Countertop template checker. Reads the DXF a laser templater sends after each job and reports mistakes before the stone is cut. This repo is public and part of a portfolio.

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

## Layout

- `checker/template_check.py`: reads the DXF, runs rules R0–R9, prints the report. Command: `python checker/template_check.py <dxf> [email.txt] [--json]`. `VERSION` sits at the top; keep the docstring line in step.
- `checker/markup.py`: the pictures for the chat. `python checker/markup.py <out_dir> [--email email.txt] <dxf> [<dxf> ...]` writes one markup sheet per drawing (3900 × 2250: the template, every CRITICAL/WARNING/CHECK numbered F1… at its `at`, overhangs, islands, sink cabinets, setback arrows at every cut-out, returns) and `detail.png` only when there is an R6 warning, a stretch drawn black, or an R3f sink-fit critical or warning; with `--email-pictures` also `email-<n>-<g>.png`, one per group of tops for the email to the templater (1800 px wide, landscape: a group at least 1.25 times as tall as wide is drawn from a turned copy of the result, `turned()`; add a new point field of the result to `TURN_POINTS`, else it is not turned with the drawing; the drawing on the left two thirds, labels 22 pt, and a panel on the right, `email_panel()`: the notes of the checklist rows with an F number on the picture and the key of what `draw_marks` drew; what the sheet draws inside the sinks too, at 16 pt, else a close-up of each sink after its group, `sink_windows()`; every text a third of its size clear, `Layout(rel=…)`; a crowded picture drawn again smaller, `EMAIL_SHRINK`, and a group of tops still crowded split, `groups(pairs=False)`; never cropped: the sheet frames every line, `extent()`, a group's picture takes its lines whole, `group_extent()`, and a line into another group's tops joins the groups; `cut_count()` counts lines past a picture's edge, a test keeps it 0). No text on a line: `Layout` reads every line drawn on the axes as an obstacle, so draw the lines before the texts and write every text through `label()`, `put()` or `draw_dims()`; `text_clashes()` checks a drawn sheet (a test runs it on every made-up drawing; on an email picture with `rel=1/3`, the gap). A value drawn inside a sink goes through `within()` in `draw_marks`, so the email picture can tell when one does not fit. Every Finding carries `at` (where on the drawing it is about), set where the finding is made. Labels (2026-12-12): one letter per email picture for the whole email, each finding its picture's letter and a number ("C1"), assigned while the email pictures are drawn (`email_pictures(..., first)` sets `res["labels"]`; `assign_labels` without them), then used by the sheet, the panels and the close-ups; the service puts them on the findings (`label`, `give_labels`), and the checklist, the captions, the post and the AI show them. The report keeps F numbers.
- `checker/evidence_corners.py`: the older corner-check picture, kept for the README image; the service no longer calls it.
- `service/app.py`: FastAPI service for n8n (`GET /health`, `POST /check` multipart, `POST /check-json` base64; one shared path). `service/build.txt` gets the commit hash from `git archive` (export-subst) so `/health` can show what is deployed. Runs `template_check.py` and `markup.py` in subprocesses. Contract in `docs/ARCHITECTURE.md`. Needs `CHECKER_API_KEY` in the environment, or every check is refused.
- `checker/email_rows.py`: the email's checklist rows in words (`drawing_rows`), shared by the email and the email pictures' panel so both say the same; plain Python (the service imports it as `checker.email_rows`).
- `service/email_note.py`: the email to the templater: a short checklist per drawing (✓ rows from the checker's `checklist`, problem rows from each finding's `email` form, written where the finding is made with `mail()`), at the levels after the AI review, then the pictures for a phone, each under its caption; and the whole MIME message for the Gmail API (`email.raw`) when the request has an `email` block. `python -m service.email_preview <dxf…> [--email email.txt] [--subject "…"] --out email.html` shows it without the service (writes .html, .txt and .eml). A new CRITICAL, WARNING or CHECK needs an `email=mail(...)` form (a test checks every made-up drawing).
- `service/review.py`: the AI review (Claude via the `anthropic` SDK), run by both check routes: the orchestrator (`run()`), the reviewer and the gate. In three parts (2026-12-12): the job reader (`service/reader.py`, its instructions `service/reader_guide.md`) reads the photos, the drawing pictures and the note and describes the job, never judging; the reviewer judges the findings with the rules, the reader's reading and the checklist rows the email will show (no photos); the gate checks both answers in code (unknown IDs, no lowering a CRITICAL, no raises, measurement guard, length limits; questions that name a finding, repeat a checklist row by its topic phrases (`ROW_TOPICS`), ask about a door casing, question a seating overhang or touch a never-ask topic (`NEVER_ASK`) are dropped, at most 3 kept). A failed reader falls back to the single call (`REVIEW_MODE=single` runs only that); a failure never fails the request. The result keeps the single call's fields; `usage` has the totals and each call. A test email ends with one grey line of what each call took (`footer_line`). Settings: `ANTHROPIC_API_KEY` (absent = review off), `REVIEW_MODE`, `REVIEW_MODEL`, `REVIEW_TIMEOUT` (both calls), `REVIEW_EFFORT`, `READER_MODEL`, `READER_EFFORT`, `READER_TIMEOUT`. Logs only counts, timings and tokens. `service/photos.py` resizes the photos in its own process. `service/review_rules.md` is the rulebook, condensed, for the reviewer; `service/reader_guide.md` a short extract of it for the reader.
- `tests/synthetic.py`, `tests/test_checker.py`, `tests/test_service.py`, `tests/test_review.py`, `tests/test_markup.py`, `tests/test_email_note.py`: made-up drawings and tests. Run `python -m pytest tests`. The review tests use a fake client; no test calls the API.
- `docs/RULEBOOK.md` (redacted rulebook), `docs/ARCHITECTURE.md` (how the agent runs).

## How rules change

1. A rule change starts from a case: the shop answers a question or corrects a finding.
2. Change the checker. Keep it deterministic: the same file always gives the same report. Every finding carries its numbers.
3. Add or update a test in `tests/test_checker.py` with a made-up drawing that shows the case.
4. Run `python -m pytest tests`, then the private replay: `python ../laser-templates-private/tools/replay.py`. Every changed report must be explained before `--accept`.
5. Update `docs/RULEBOOK.md` here (redacted) and the full rulebook in the private repo. **Keep `service/review_rules.md` and `service/reader_guide.md` in step with `docs/RULEBOOK.md`, in the same commit:** they are what Claude reads in the review (the reviewer the rules, the job reader the guide to reading the drawings and emails), and `docs/` is not deployed.

## Conventions

- Python 3.12, dependencies in `requirements.txt` (ezdxf, shapely, matplotlib, pytest; the service adds fastapi, anthropic, pillow, pillow-heif), pinned for the service.
- Units are inches. Lengths in reports are rounded to 1/16" unless the rule needs more.
- Levels: CRITICAL, WARNING, CHECK, NOTE, INFO.
