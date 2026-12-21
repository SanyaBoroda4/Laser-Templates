"""The whole test suite, in parallel:   python tests/run_all.py [-n 14] [more pytest options]

First every test that may run beside others, side by side (pytest-xdist: `pip install -r requirements-dev.txt`), then the
tests marked `serial`, one after another. The same tests with the same checks as `python -m pytest tests`, only sooner.
Everything runs at below-normal priority, so that the PC stays usable meanwhile. Ends with exit code 1 when a test failed.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

TESTS = Path(__file__).resolve().parent
NO_TESTS = 5                     # pytest's exit code when it finds no test: there may be none marked `serial`


def run(options: list) -> int:
    low = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)          # Windows; what the tests start takes it over
    return subprocess.run([sys.executable, "-m", "pytest", TESTS.name, "-q", "--no-header", *options], cwd=TESTS.parent, creationflags=low).returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-n", default="auto", help="how many processes (auto: two thirds of the processors, see conftest.py)")
    args, more = ap.parse_known_args()
    t0 = time.monotonic()
    beside = run(["-n", args.n, "--dist", "load", "--maxschedchunk", "1", "-m", "not serial", *more])      # one test at a time, in conftest's order
    alone = run(["-m", "serial", *more])
    failed = beside != 0 or alone not in (0, NO_TESTS)
    print(f"{'FAILED' if failed else 'All passed'} in {time.monotonic() - t0:.0f} s"
          + (" (no test is marked `serial`)." if alone == NO_TESTS else "."))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
