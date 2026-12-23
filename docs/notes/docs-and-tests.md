# The docs, the README's pictures and the tests

Moved here from `CLAUDE.md`, word for word (Task 72, 2026-12-21). Read it before you change this part; the rules that always hold are in `CLAUDE.md`. A new detail goes here, not there.

- `tests/synthetic.py`, `tests/test_checker.py`, `tests/test_service.py`, `tests/test_store.py`, `tests/test_inbox.py`, `tests/test_courier.py`, `tests/test_review.py`, `tests/test_markup.py`, `tests/test_email_note.py`, `tests/test_live_email.py` (the answer to the templater, and every label of its list on its pictures), `tests/test_whatsapp.py`: made-up drawings and tests. Run `python -m pytest tests`. The review tests use a fake client; no test calls the API.
- `docs/RULEBOOK.md` (redacted rulebook), `docs/CNC-RULEBOOK.md` (the CNC check's rules, redacted), `docs/ARCHITECTURE.md` (how the agent runs).
- `README.md` and its pictures in `docs/img/` (Task 40, 2026-12-15), drawn by `docs/readme_images.py`: the hero (`HERO_NUMBERS`: real numbers, updated with the page), the architecture in two SVGs (dark and light, shown with `<picture>`), a program's cuts as a GIF (`cuts`, with the CNC check's own reading) and a chat message as the shop sees it (`chat`). Real programs, templates and messages are given on the command line from copies with every name taken out; nothing real is kept here. Every number on the page must be true when it is pushed. The privacy scan cannot read the text inside a picture: look at each one before it is committed (it refuses `.jpg`, so pictures here are PNG, GIF or SVG). `docs/` is not deployed.

## The tests in parallel (Task 72, 2026-12-21)

- `python tests/run_all.py`: 1,549 tests in 3 min 43 s on a PC with 22 processors; one after another they take 17 to 25 minutes. It runs `pytest -n auto --dist load --maxschedchunk 1 -m "not serial"`, then `pytest -m serial`.
- **What holds it back:** nearly every test starts checkers of its own (Python with shapely and matplotlib), and the virus scanner looks at each file they open. So `-n auto` is two thirds of the processors (`tests/conftest.py`): 14 were the best of 22, and 20 were slower than 6 on two typical files.
- **The order:** `conftest.py` hands the courier's tests, which mostly wait, out between the others, the two longest first. It changes no test.
- **Five tests are `serial`:** they make, or count, the installer's trial task, and Windows has one list of tasks for the whole PC.
- **What makes a test fail beside others:**
  - it looks through all processes, tasks or windows of the PC for something a neighbour makes too (the courier's made-up key is one per test process for that reason);
  - it uses a fixed port, folder or name;
  - it hangs on a pause about as long as a tick of Windows' clock (15.6 ms): one courier test had a gap of 0.02 s between files, took 26 s or 113 s, and sometimes sent them in another order. Its gap is 0 now; the gap itself has a test of its own.
