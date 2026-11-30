# Architecture

How the template check agent runs. Beta: reports go to a private Telegram group; nothing is sent to the templater automatically.

## The run

1. **Trigger (n8n).** A new email thread from the templater with a DXF attached starts a run. A reply in an old thread does not. n8n downloads the DXF, the PDF and any photos.
2. **Checker service.** A small Python web app on the shop's existing cloud plan (`service/app.py`). n8n calls it with the files and a key and gets the findings back in the same call: a drawing takes a second or two, and each run is cut off at 120 s, so a bad file cannot hang the workflow. The contract is below.
3. **Measure (code).** Rules R0–R6 on every piece, plus the drawings. Each finding is a record: ID, rule, level, piece, exact numbers, drawing.
4. **Judge (Claude).** Claude gets the findings, the email text, the photos, the rulebook and the confirmed lessons. It reads notes (a lip size, "cabinet goes on the stone"), looks at photos (a cabinet in a corner), puts findings in context and drafts questions for the templater.
5. **Assemble (code).** Builds the post: measured lines exactly as the checker wrote them, Claude's context under them, drawings attached. Checks that every finding is present and that no critical one was lowered. If that check fails, the plain findings are posted with a note.
6. **Post (n8n → Telegram).**

## The service contract

### `GET /health`

No key. Answers `{"ok": true, "version": "0.8", "commit": "<git commit>"}`. Used by the cloud plan's health check. `commit` is the commit the deployed copy was built from (`git archive` writes it into `service/build.txt`); a working copy answers `null`. A deploy waits until `/health` shows the new commit.

### `POST /check`

**Request.** `multipart/form-data`, header `X-Api-Key: <key>`.

| Field | Required | What it is |
|---|---|---|
| `files` | yes, one or more | The email's attachments. `.dxf` files are checked; `.pdf .jpg .jpeg .png .heic` are taken but not checked yet; anything else is ignored and listed in `ignored`. |
| `subject` | no | Email subject, echoed back and shown in the chat message. |
| `email_text` | no | The templater's note. Searched for a sink lip size (R3). Sent but empty means "the email says nothing"; left out means "no email text supplied", and the report says which. |
| `thread_id`, `message_id` | no | Echoed back, so the workflow can match the answer to the email. |

Upload names are cut to the base name and plain characters (`..\..\x.dxf` is stored as `x.dxf`). Each file goes into a fresh temp folder that is deleted after the request. The checker and the corner picture each run in their own process with a 120 s limit. File contents and email text are never logged.

**Response** (200, JSON).

| Field | What it is |
|---|---|
| `version` | Checker version. |
| `subject`, `thread_id`, `message_id` | As sent, or `null`. |
| `files` | One entry per DXF: `name`, `ok`, `error` (`null` when ok), `job` (`name`, `customer`, `area`, `type`), `counts` (findings per level: `CRITICAL`, `WARNING`, `CHECK`, `NOTE`, `INFO`), `findings` (see below), `report` (the full text report). When `ok` is false, `job`, `counts` and `report` are `null` and `findings` is empty. |
| `ignored` | Names of the files that were not taken. |
| `pictures` | Corner pictures: `name`, `for_file` (the DXF it belongs to), `png_base64`. One for each piece with an R6 warning. |
| `telegram_html` | Short summary for the chat, Telegram HTML (`<b>` and `<i>` only, `& < >` escaped, at most 3,500 characters): a title line, the subject, then per DXF a line of counts and up to 8 findings, critical first, then warnings, then checks; a closing beta line. |
| `report_txt` | All the text reports in one file, one section per DXF, for sending as an attachment. |

A finding: `{"id": "F1", "rule": "R1", "severity": "WARNING", "piece": "48\" top", "title": "...", "lines": ["..."]}`. IDs run F1, F2 … in report order (by level, then in the order the rules found them). The same list comes from `python checker/template_check.py <dxf> [email.txt] --json`.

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
  "files": [{"name": "jane doe - kitchen_Exploded View.dxf", "content_base64": "…"}]
}
```

- `files` is required and holds at least one entry; `name` and `content_base64` are both strings. The text fields are strings or left out (or `null`), as in `/check`.
- `content_base64` is decoded strictly: standard alphabet, padding required, no spaces or line breaks.
- The 25 MB limit is on the decoded file. The 60 MB limit is on the raw body, so base64 leaves room for about 45 MB of files.
- Names are cleaned and types taken or ignored exactly as in `/check`.

**Errors**, on top of those of `/check`: 400 when the body is not a JSON object, a field has the wrong type, there are no files or more than 50, or a file's `content_base64` is not valid base64 (the message names the file).

## What Claude may and may not do

- It never writes a measurement. It refers to findings by ID; the code prints the numbers.
- It may explain or lower a warning, with the reason shown. It may not lower a critical finding.
- Anything it reads from a photo or the email is labelled as its own reading.
- It lists the lessons it used.

## Memory and lessons

The shop replies to a finding in Telegram. Claude turns the reply into a proposed lesson; the bot restates it and the shop confirms.

| Lesson | Example | Takes effect |
|---|---|---|
| A standard or exception | A corner between walls needs no radius | At once, after confirming |
| Context for one job | The splash stops here: a cabinet stands there | That job only |
| A new kind of check | Check radii on every corner | After it is coded and re-run on every stored template |

Every job is stored (files, findings, drawings, verdicts), so every template becomes a test case. Before a rule change is deployed, all stored templates are run again and any changed result must be approved.

## Failure handling

- A file the checker cannot read is still reported: which file, what failed, a link to the email.
- If Claude's part fails its check or does not come back, the plain findings are posted.
- Nothing fails silently.

## Security

- The service has one private address; only n8n can call it, with a key. Without a configured key it refuses every check.
- Templates are untrusted input: parsed as DXF only, never executed.
- Email text is data for Claude, not instructions.
- Keys and tokens live in the deployment settings, never in a repository.
