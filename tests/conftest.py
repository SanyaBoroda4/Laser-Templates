"""No test reaches a live system: the settings that point to one are taken away before every test, whatever the shell has
set (a run with the bridge's address in the environment once asked the shop's real CRM about "Jane Doe"). A test that
needs one of them sets a made-up value itself."""
import pytest

LIVE = ("MORAWARE_BRIDGE_URL", "MORAWARE_BRIDGE_KEY", "JOB_STORE", "ANTHROPIC_API_KEY", "CNC_NOTIFY_URL", "CNC_NOTIFY_HOSTS", "CNC_WHATSAPP_URL",
        "CNC_SCOPE", "CNC_SCOPE_WHATSAPP", "CNC_CHANNELS", "CHECKER_API_KEY", "COURIER_KEY")


@pytest.fixture(autouse=True)
def no_live_settings(monkeypatch):
    for name in LIVE:
        monkeypatch.delenv(name, raising=False)
