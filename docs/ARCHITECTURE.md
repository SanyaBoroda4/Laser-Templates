# Architecture

How the template check agent runs. Beta: reports go to a private Telegram group; nothing is sent to the templater automatically.

## The run

1. **Trigger (n8n).** A new email thread from the templater with a DXF attached starts a run. A reply in an old thread does not. n8n downloads the DXF, the PDF and any photos.
2. **Checker service.** A small Python web app on the shop's existing cloud plan. n8n calls it with the files and a key; it answers at once and posts the finished report back to an n8n webhook, so a slow run cannot time out the workflow.
3. **Measure (code).** Rules R0–R6 on every piece, plus the drawings. Each finding is a record: ID, rule, level, piece, exact numbers, drawing.
4. **Judge (Claude).** Claude gets the findings, the email text, the photos, the rulebook and the confirmed lessons. It reads notes (a lip size, "cabinet goes on the stone"), looks at photos (a cabinet in a corner), puts findings in context and drafts questions for the templater.
5. **Assemble (code).** Builds the post: measured lines exactly as the checker wrote them, Claude's context under them, drawings attached. Checks that every finding is present and that no critical one was lowered. If that check fails, the plain findings are posted with a note.
6. **Post (n8n → Telegram).**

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

- The service has one private address; only n8n can call it, with a key.
- Templates are untrusted input: parsed as DXF only, never executed.
- Email text is data for Claude, not instructions.
- Keys and tokens live in the deployment settings, never in a repository.
