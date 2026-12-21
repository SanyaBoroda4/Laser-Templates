"""No test reaches a live system: the settings that point to one are taken away before every test, whatever the shell has
set (a run with the bridge's address in the environment once asked the shop's real CRM about "Jane Doe"). A test that
needs one of them sets a made-up value itself."""
import os

import pytest

LIVE = ("MORAWARE_BRIDGE_URL", "MORAWARE_BRIDGE_KEY", "JOB_STORE", "ANTHROPIC_API_KEY", "CNC_NOTIFY_URL", "CNC_NOTIFY_HOSTS", "CNC_WHATSAPP_URL",
        "CNC_SCOPE", "CNC_SCOPE_WHATSAPP", "CNC_CHANNELS", "CHECKER_API_KEY", "COURIER_KEY")


def pytest_configure(config):
    config.addinivalue_line("markers", "serial: fails when other tests run beside it (say why); tests/run_all.py runs it on its own, "
                                       "after the parallel run")


# ---- in parallel only (pytest-xdist, tests/run_all.py)
WAITS = "test_courier"               # its tests mostly wait: for a file to settle, for a service that is down for a minute
FIRST = ("test_the_service_down_for_a_minute", "test_the_install_from_start_to_finish")       # the longest two of all


def pytest_xdist_auto_num_workers(config):
    """`-n auto`: two thirds of the processors. More make it slower: every test starts checkers of its own, and the virus scanner
    looks at each (measured on 22 processors: 14 the best, 20 slower than 6)."""
    return max(2, (os.cpu_count() or 2) * 2 // 3)


def pytest_collection_modifyitems(config, items):
    """The order in which the tests are handed out, and nothing else: the tests that wait go between the others, the longest first,
    so that they cost no time and none of them is left for the end."""
    if not hasattr(config, "workerinput"):
        return
    waiting = [i for i in items if i.path.stem == WAITS]
    others = [i for i in items if i.path.stem != WAITS]
    if not waiting or not others:
        return
    waiting.sort(key=lambda i: not i.name.startswith(FIRST))             # stable: the rest stay as they stand in the file
    step = max(1, len(others) * 6 // 10 // len(waiting))
    order = waiting[:len(FIRST)]
    rest = waiting[len(FIRST):]
    for k, item in enumerate(others):
        if rest and k % step == 0:
            order.append(rest.pop(0))
        order.append(item)
    items[:] = order + rest


@pytest.fixture(autouse=True)
def no_live_settings(monkeypatch):
    for name in LIVE:
        monkeypatch.delenv(name, raising=False)
