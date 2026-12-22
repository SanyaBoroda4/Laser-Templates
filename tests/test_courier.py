"""Tests of the file courier (courier/courier.ps1): the real script, started under Windows PowerShell 5.1 against a
temporary folder and a small web server on this PC that plays the checker service.

Windows only (the courier is a Windows program); everywhere else these tests are skipped. Made-up files only. After
every test the watched folder is compared with what the test itself put there: the courier must never create, change or
delete anything in it.

One test runs for 30 minutes (300 files at random times, the service failing now and then). It runs only when the
environment variable COURIER_SOAK is 1.
"""
import ctypes
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the courier is a Windows program")

ROOT = Path(__file__).resolve().parent.parent
COURIER = ROOT / "courier"
POWERSHELL = shutil.which("powershell.exe") or r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
KEY = f"courier-key-made-up-for-the-tests-{os.getpid():010d}"      # one of its own per test process: a test looks for it on every command line of the PC
NO_WINDOW = 0x08000000


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------------------------------------------------
# a stand-in for the service: the two courier routes, with the answers a test asks for
# ---------------------------------------------------------------------------------------------------------------------
class Service:
    def __init__(self):
        self.lock = threading.Lock()
        self.uploads, self.beats, self.refused = [], [], []
        self.fail = []               # the answers for the next uploads, one each: 500, 422, ...
        self.fail_all = None         # every request gets this answer while it is set
        self.resend = []             # names the next heartbeat's answer asks for again
        self.hold = None             # an Event: an upload waits for it before it is answered
        self.down = False            # nothing answers: also a connection that is still open is dropped
        self.arrived = threading.Event()
        self.server = None
        self.port = None
        self.start()

    def start(self):
        service = self
        self.down = False

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def answer(self, status, body):
                data = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                if service.down:                         # as when the service or the internet is gone
                    self.close_connection = True
                    return
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                head = {k.lower(): v for k, v in self.headers.items()}
                if head.get("x-courier-key") != KEY:
                    with service.lock:
                        service.refused.append((self.path, head.get("x-courier-key")))
                    return self.answer(401, dict(detail="missing or wrong X-Courier-Key"))
                if service.fail_all:
                    return self.answer(service.fail_all, dict(detail="made up"))
                if self.path == "/cnc/files":
                    service.arrived.set()
                    if service.hold is not None:
                        service.hold.wait(30)
                    with service.lock:
                        status = service.fail.pop(0) if service.fail else 200
                    if status != 200:
                        return self.answer(status, dict(detail="made up"))
                    name = unquote(head.get("x-file-name", ""), errors="strict")
                    if not name:
                        return self.answer(400, dict(detail="the file's name is missing, or it is not a .mpf, .dxf or .asd"))
                    if sha(body) != head.get("x-file-sha256"):
                        return self.answer(422, dict(detail="damaged"))
                    with service.lock:
                        new = not any(u["sha256"] == sha(body) for u in service.uploads)
                        service.uploads.append(dict(name=name, sha256=sha(body), size=len(body), pc=head.get("x-courier-pc"),
                                                    mtime=head.get("x-file-mtime"), initial=head.get("x-file-initial") == "1",
                                                    test=head.get("x-courier-test") == "1", at=time.monotonic()))
                    return self.answer(200, dict(ok=True, sha256=sha(body), new=new, test=False))
                if self.path == "/cnc/heartbeat":
                    beat = json.loads(body.decode("utf-8"))
                    with service.lock:
                        beat["_test"] = head.get("x-courier-test") == "1"
                        beat["_at"] = time.monotonic()
                        service.beats.append(beat)
                        again, service.resend = service.resend, []
                    return self.answer(200, dict(ok=True, resend=again, test=False))
                return self.answer(404, dict(detail="not found"))

            def do_GET(self):
                if service.down:
                    self.close_connection = True
                    return
                return self.answer(200 if self.path == "/health" else 404, dict(ok=True))

        class Quiet(ThreadingHTTPServer):
            def handle_error(self, request, client_address):          # a courier that is killed drops its connection
                pass

        self.server = Quiet(("127.0.0.1", self.port or 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.down = True
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def names(self):
        with self.lock:
            return [u["name"] for u in self.uploads]

    def last_beat(self):
        with self.lock:
            return self.beats[-1] if self.beats else None


def couriers_running(root) -> list:
    """The numbers of the PowerShell processes that run the courier.ps1 of this folder."""
    out = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                          "Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | ForEach-Object { [string]$_.ProcessId + '|' + $_.CommandLine }"],
                         capture_output=True, text=True, creationflags=NO_WINDOW).stdout
    mine = str(Path(root) / "courier.ps1").lower()
    return [int(line.split("|", 1)[0]) for line in out.splitlines() if "|" in line and mine in line.lower()]


def wait_for(what, seconds=30.0, every=0.1):
    """Waits until `what()` is true; returns whether it became true in time."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(every)
    return bool(what())


# ---------------------------------------------------------------------------------------------------------------------
# the courier under test
# ---------------------------------------------------------------------------------------------------------------------
class Courier:
    def __init__(self, tmp_path, service, **settings):
        self.root = tmp_path / "courier"
        self.folder = tmp_path / "watched"
        self.service = service
        self.proc = None
        shutil.copytree(COURIER, self.root)
        self.folder.mkdir()
        (self.root / "data").mkdir()
        self.task = f"File Courier test {os.getpid()}-{random.randrange(10 ** 9)}"
        (self.root / "site.json").write_text(json.dumps(dict(service=f"http://127.0.0.1:{service.port}", task=self.task,
                                                             install_dir=str(self.root))), encoding="utf-8")
        self.settings = dict(dict(folder=str(self.folder), test=False, heartbeat_s=4, list_s=3), **settings)
        self.write_settings()
        run = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                              f". '{self.root / 'common.ps1'}'; Save-CourierKey (ConvertTo-SecureString '{KEY}' -AsPlainText -Force) "
                              f"'{self.root / 'data' / 'key.bin'}'"], capture_output=True, text=True, creationflags=NO_WINDOW)
        assert run.returncode == 0, run.stderr
        self.expected = {}           # what the test itself put into the watched folder: name -> bytes

    def write_settings(self):
        (self.root / "settings.json").write_text(json.dumps(self.settings), encoding="utf-8")

    def start(self):
        self.proc = subprocess.Popen([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                                      str(self.root / "courier.ps1"), "-Root", str(self.root)],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        return self

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(10)
        self.proc = None

    def put(self, name, data: bytes, mtime=None):
        path = self.folder / name
        path.write_bytes(data)
        if mtime is not None:
            os.utime(path, (mtime, mtime))
        self.expected[name] = data
        return path

    def log(self) -> str:
        logs = sorted((self.root / "data" / "logs").glob("courier-*.log")) if (self.root / "data" / "logs").is_dir() else []
        return "".join(p.read_text(encoding="utf-8-sig") for p in logs)

    def _read(self, name) -> dict:
        for _ in range(50):                              # the courier may be putting a new one in place this instant
            try:
                return json.loads((self.root / "data" / name).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                time.sleep(0.1)
        return json.loads((self.root / "data" / name).read_text(encoding="utf-8"))

    def ledger(self) -> dict:
        return self._read("ledger.json")

    def state(self) -> dict:
        return self._read("state.json")

    def folder_is_untouched(self):
        """Nothing was created, changed or deleted in the watched folder but by the test itself."""
        have = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        assert sorted(have) == sorted(self.expected), (sorted(have), sorted(self.expected))
        assert have == self.expected


@pytest.fixture
def service():
    s = Service()
    yield s
    s.stop()


@pytest.fixture
def courier(tmp_path, service):
    made = []

    def make(**settings):
        c = Courier(tmp_path, service, **settings)
        made.append(c)
        return c
    yield make
    for c in made:
        errors = b""
        if c.proc is not None and c.proc.poll() is not None:
            errors = c.proc.stderr.read()
        c.stop()
        left = couriers_running(c.root)                  # a courier a test started through a task must be gone with the task
        for number in left:
            subprocess.run(["taskkill", "/PID", str(number), "/F"], capture_output=True, creationflags=NO_WINDOW)
        assert left == [], "a courier was still running after its test"
        c.folder_is_untouched()
        assert KEY not in c.log(), "the key is in the log"
        assert b"Exception" not in errors and b"Error" not in errors, errors.decode("utf-8", "replace")[:2000]


# ---------------------------------------------------------------------------------------------------------------------
# sending
# ---------------------------------------------------------------------------------------------------------------------
def test_a_new_file_arrives_once_complete_with_the_right_sha(courier, service):
    c = courier().start()
    assert wait_for(lambda: service.last_beat() is not None, 20), "no heartbeat"
    data = os.urandom(200_000)
    t0 = time.monotonic()
    c.put("Demo kitchen.mpf", data)
    assert wait_for(lambda: service.names() == ["Demo kitchen.mpf"], 20)
    (up,) = service.uploads
    assert (up["sha256"], up["size"], up["initial"], up["test"]) == (sha(data), len(data), False, False)
    assert up["pc"] == os.environ["COMPUTERNAME"] and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", up["mtime"])
    assert 2.0 <= up["at"] - t0 < 8.0                                         # after its two quiet seconds, and soon
    # the heartbeat that follows at once says the folder is quiet
    assert wait_for(lambda: service.last_beat()["settled"] and service.last_beat()["files"], 10)
    beat = service.last_beat()
    assert beat["_at"] - up["at"] < 3.0 and beat["waiting"] == 0 and beat["pc"] == up["pc"] and beat["folder"] == str(c.folder)
    assert beat["files"] == [dict(name="Demo kitchen.mpf", size=len(data), mtime=up["mtime"], sha256=sha(data), sent=True)]
    assert beat["version"] == "1.0" and beat["last_error"] is None and beat["initial_done"] is True and beat["_test"] is False
    time.sleep(6)
    assert service.names() == ["Demo kitchen.mpf"]                            # once
    entry = c.ledger()["files"]["demo kitchen.mpf"]
    assert (entry["sha256"], entry["size"], entry["note"]) == (sha(data), len(data), None) and entry["sent"]
    state = c.state()
    assert (state["files"], state["waiting"], state["settled"], state["uploaded"], state["last_heartbeat_status"]) == (1, 0, True, 1, 200)
    # other files in the folder are none of its business
    c.put("notes.txt", b"not a program")
    c.put("Demo kitchen.bak", b"a backup")
    time.sleep(6)
    assert service.names() == ["Demo kitchen.mpf"] and len(service.last_beat()["files"]) == 1


def test_names_with_spaces_commas_an_apostrophe_and_other_letters(courier, service):
    c = courier().start()
    names = ["3012 Jörg & Zoë O'Neil, Kitchen, Master Bath 2 – küche.mpf", "3012 Jörg & Zoë O'Neil, Kitchen, Master Bath 2 – küche.dxf",
             "Привет, мир #1 (2).ASD"]
    for n in names:
        c.put(n, n.encode("utf-8") * 50)
    assert wait_for(lambda: len(service.names()) == 3, 25)
    assert sorted(service.names()) == sorted(names)
    assert wait_for(lambda: service.last_beat()["settled"] and len(service.last_beat()["files"]) == 3, 10)
    assert sorted(f["name"] for f in service.last_beat()["files"]) == sorted(names)


def test_a_file_written_slowly_is_sent_once_after_it_is_finished(courier, service):
    c = courier().start()
    assert wait_for(lambda: service.last_beat() is not None, 20)
    path = c.folder / "Slow.mpf"
    parts = [os.urandom(30_000) for _ in range(10)]
    with open(path, "wb") as fh:
        for part in parts:                               # five seconds of writing
            fh.write(part)
            fh.flush()
            os.fsync(fh.fileno())
            time.sleep(0.5)
    done = time.monotonic()
    c.expected["Slow.mpf"] = b"".join(parts)
    assert wait_for(lambda: service.names() == ["Slow.mpf"], 20)
    assert service.uploads[0]["sha256"] == sha(b"".join(parts)) and service.uploads[0]["at"] >= done
    time.sleep(5)
    assert service.names() == ["Slow.mpf"]


def test_a_save_by_temporary_file_and_rename_is_sent_once(courier, service):
    c = courier().start()
    assert wait_for(lambda: service.last_beat() is not None, 20)
    tmp = c.folder / "Demo vanity.mpf.tmp"
    tmp.write_bytes(b"half ")
    time.sleep(0.5)
    tmp.write_bytes(b"the whole program")
    os.replace(tmp, c.folder / "Demo vanity.mpf")
    c.expected["Demo vanity.mpf"] = b"the whole program"
    assert wait_for(lambda: service.names() == ["Demo vanity.mpf"], 20)
    time.sleep(5)
    assert service.names() == ["Demo vanity.mpf"] and service.uploads[0]["sha256"] == sha(b"the whole program")


def test_the_same_content_saved_again_is_not_sent_and_changed_content_is(courier, service):
    c = courier().start()
    c.put("Demo.mpf", b"version one")
    assert wait_for(lambda: len(service.uploads) == 1, 25)
    time.sleep(1.5)
    c.put("Demo.mpf", b"version one")                   # saved again: a new time, the same bytes
    os.utime(c.folder / "Demo.mpf", None)
    time.sleep(7)
    assert len(service.uploads) == 1
    ticks = c.ledger()["files"]["demo.mpf"]["ticks"]
    c.put("Demo.mpf", b"version two")
    assert wait_for(lambda: len(service.uploads) == 2, 20)
    assert [u["sha256"] for u in service.uploads] == [sha(b"version one"), sha(b"version two")]
    # (the courier writes its ledger after the service's receipt: a moment after the service has the file)
    assert wait_for(lambda: c.ledger()["files"]["demo.mpf"]["ticks"] != ticks, 10)
    # an empty file is not sent, and is sent when it has content; a file over 20 MB is skipped and named
    c.put("Empty.dxf", b"")
    c.put("Huge.asd", b"x" * (20 * 1024 * 1024 + 1))
    assert wait_for(lambda: (service.last_beat()["last_error"] or "").startswith("a file over 20 MB was skipped: Huge.asd"), 25)
    assert len(service.uploads) == 2 and service.last_beat()["settled"] is True
    assert {f["name"]: f["sent"] for f in service.last_beat()["files"]} == {"Demo.mpf": True, "Empty.dxf": False, "Huge.asd": False}
    c.put("Empty.dxf", b"now it has content")
    assert wait_for(lambda: len(service.uploads) == 3, 20) and service.uploads[2]["name"] == "Empty.dxf"


# ---------------------------------------------------------------------------------------------------------------------
# never in the way of the program that saves the files
# ---------------------------------------------------------------------------------------------------------------------
def _open_exclusive(path):
    """Opens a file as a program that shares it with nobody (CreateFile with no sharing). Returns the handle."""
    GENERIC_READ, GENERIC_WRITE, OPEN_EXISTING = 0x80000000, 0x40000000, 3
    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    handle = k32.CreateFileW(str(path), GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None)
    assert handle not in (None, ctypes.c_void_p(-1).value), "could not open the file exclusively"
    return handle


def test_a_file_held_open_by_another_program_is_sent_after_it_is_released(courier, service):
    c = courier().start()
    assert wait_for(lambda: service.last_beat() is not None, 20)
    path = c.put("Held.mpf", b"a program that is still open in the CAM")
    handle = _open_exclusive(path)
    try:
        time.sleep(7)
        assert service.names() == []                     # it cannot be opened: it waits
        assert wait_for(lambda: service.last_beat()["waiting"] == 1 and service.last_beat()["settled"] is False, 8)
    finally:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
    assert wait_for(lambda: service.names() == ["Held.mpf"], 15)


def test_the_program_that_saves_is_never_blocked(courier, service):
    """While the courier reads and uploads, another program writes to the same files and renames them, again and again.
    The courier opens files with full sharing, so none of that may ever fail."""
    c = courier(list_s=1).start()
    assert wait_for(lambda: service.last_beat() is not None, 20)
    big = os.urandom(3_000_000)
    names = [f"Busy {k}.mpf" for k in range(4)]
    for n in names:
        c.put(n, big)
    failures, rounds = [], 0
    end = time.monotonic() + 20
    while time.monotonic() < end:
        for n in names:
            path, other = c.folder / n, c.folder / (n + ".renamed")
            try:
                with open(path, "ab") as fh:             # write to it
                    fh.write(b"more")
                os.replace(path, other)                  # rename it away and back
                os.replace(other, path)
                data = path.read_bytes()
                os.remove(path)                          # delete it and save it again
                path.write_bytes(data)
                c.expected[n] = data
            except OSError as exc:
                failures.append(f"{n}: {exc}")
        rounds += 1
        time.sleep(0.05)
    assert failures == [] and rounds > 20
    assert wait_for(lambda: service.last_beat()["settled"] and {u["name"] for u in service.uploads} == set(names), 40)
    final = {n: sha(c.expected[n]) for n in names}
    assert {f["name"]: f["sha256"] for f in service.last_beat()["files"]} == final      # the last state of each arrived


# ---------------------------------------------------------------------------------------------------------------------
# when the service is not there
# ---------------------------------------------------------------------------------------------------------------------
def test_the_service_answering_500_and_422_once_everything_arrives_afterwards_once(courier, service):
    service.fail = [500, 422, 503]
    c = courier(retry_min_s=1, retry_max_s=4).start()
    files = {f"Job {k}.mpf": os.urandom(5000) for k in range(4)}
    for n, d in files.items():
        c.put(n, d)
    assert wait_for(lambda: len(service.uploads) == 4, 60)
    assert sorted(service.names()) == sorted(files) and service.fail == []
    assert wait_for(lambda: service.last_beat()["settled"] and service.last_beat()["last_error"] is None, 20)
    time.sleep(5)
    assert len(service.uploads) == 4
    assert "upload failed (500)" in c.log() and "trying again in" in c.log()


def test_the_service_down_for_a_minute_everything_arrives_afterwards_once(courier, service):
    c = courier().start()                                # the real waits: 5 s, 10 s, 20 s, 40 s ...
    assert wait_for(lambda: service.last_beat() is not None, 20)
    service.stop()                                       # nothing listens: connection refused
    files = {f"Job {k}.dxf": os.urandom(4000) for k in range(5)}
    for n, d in files.items():
        c.put(n, d)
    time.sleep(60)
    assert service.uploads == []
    state = c.state()
    assert state["last_heartbeat_status"] == 0 or state["retry_in_s"] > 0 or "failed" in (state["last_error"] or "")
    service.start()                                      # the same address again
    assert wait_for(lambda: len(service.uploads) == 5, 90)
    assert sorted(service.names()) == sorted(files)
    assert wait_for(lambda: service.last_beat()["settled"], 30)
    time.sleep(6)
    assert len(service.uploads) == 5
    assert c.proc.poll() is None                         # it never stopped


def test_a_key_the_service_does_not_accept(courier, service, tmp_path):
    c = courier(retry_min_s=1, retry_max_s=3)
    run = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                          f". '{c.root / 'common.ps1'}'; Save-CourierKey (ConvertTo-SecureString 'another-key-that-the-service-does-not-know' "
                          f"-AsPlainText -Force) '{c.root / 'data' / 'key.bin'}'"], capture_output=True, text=True, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr
    c.start()
    c.put("Demo.mpf", b"a program")
    assert wait_for(lambda: len(service.refused) >= 2, 30)
    assert service.uploads == [] and service.beats == []
    assert wait_for(lambda: "the service does not accept the key (401)" in c.log(), 10) and c.proc.poll() is None
    assert "another-key-that-the-service-does-not-know" not in c.log()


def test_the_courier_killed_in_the_middle_of_an_upload_and_started_again(courier, service):
    c = courier().start()
    files = {f"Job {k}.mpf": os.urandom(8000) for k in range(3)}
    for n, d in files.items():
        c.put(n, d)
    assert wait_for(lambda: len(service.uploads) == 1, 25)
    service.hold = threading.Event()                     # the next upload hangs at the service
    service.arrived.clear()
    assert service.arrived.wait(20)
    c.stop()                                             # killed while it waits for the receipt
    service.hold.set()
    service.hold = None
    time.sleep(1)
    held = len(service.uploads)                          # the service did get that file whole
    assert held == 2
    c.start()
    assert wait_for(lambda: {u["name"] for u in service.uploads} == set(files) and service.last_beat()["settled"], 40)
    # nothing lost; and only the file that was in flight came twice: the service holds its bytes already
    names = service.names()
    twice = [n for n in set(names) if names.count(n) > 1]
    assert len(names) == 4 and twice == [service.uploads[1]["name"]]
    assert {u["name"]: u["sha256"] for u in service.uploads} == {n: sha(d) for n, d in files.items()}


def test_a_broken_ledger_is_put_aside_and_a_new_one_started(courier, service):
    c = courier()
    c.put("Demo.mpf", b"a program")
    (c.root / "data" / "ledger.json").write_text('{"schema": 1, "files": {"demo.mpf": {"name": "Demo', encoding="utf-8")   # a torn file
    c.start()
    assert wait_for(lambda: service.names() == ["Demo.mpf"], 25)
    assert service.uploads[0]["initial"] is True          # a new ledger: as on the first day
    aside = list((c.root / "data").glob("ledger.json.broken-*"))
    assert len(aside) == 1 and aside[0].read_text(encoding="utf-8").endswith('"Demo')
    # (the service has the file a moment before the courier has its receipt, and writes it into the ledger)
    assert wait_for(lambda: c.ledger()["files"]["demo.mpf"]["sha256"] == sha(b"a program"), 10)
    assert "the ledger could not be read: it was put aside and a new one started" in c.log()


# ---------------------------------------------------------------------------------------------------------------------
# what the service asks for again
# ---------------------------------------------------------------------------------------------------------------------
def test_resend_only_for_a_file_of_the_watched_folder(courier, service, tmp_path):
    c = courier().start()
    c.put("Have.mpf", b"the service lost this one")
    c.put("Other.dxf", b"and has this one")
    outside = tmp_path / "outside.mpf"
    outside.write_bytes(b"not in the watched folder")
    assert wait_for(lambda: len(service.uploads) == 2 and service.last_beat()["settled"], 25)
    service.resend = ["Have.mpf", "..\\outside.mpf", str(outside), "..\\courier\\data\\key.bin", "C:\\Windows\\win.ini", "have.MPF.", "", 7,
                      str(c.folder / "Other.dxf")]
    assert wait_for(lambda: len(service.uploads) == 3, 25)
    assert service.uploads[2]["name"] == "Have.mpf" and service.uploads[2]["sha256"] == sha(b"the service lost this one")
    time.sleep(8)
    assert len(service.uploads) == 3                      # and nothing else, whatever the answer named
    assert "the service asked for 1 file(s) again" in c.log()


# ---------------------------------------------------------------------------------------------------------------------
# the first day
# ---------------------------------------------------------------------------------------------------------------------
def test_the_first_day_sends_the_last_thirty_days_and_only_notes_the_rest(courier, service):
    c = courier(initial_gap_s=0, heartbeat_s=3)          # no gap: 0.02 s is one tick of the clock, and the order hung on it
    now = time.time()
    for k in range(500):                                 # 100 of the last 30 days, 400 older
        age = (k % 100) * 0.29 + 0.01 if k < 100 else 31 + (k % 400) * 0.5
        c.put(f"Job {k:03d}.mpf", b"program %d" % k, mtime=now - age * 86400)
    c.start()
    assert wait_for(lambda: len(service.uploads) == 100, 120)
    assert wait_for(lambda: service.last_beat()["initial_done"] is True and service.last_beat()["settled"], 20)
    assert all(u["initial"] for u in service.uploads) and {u["name"] for u in service.uploads} == {f"Job {k:03d}.mpf" for k in range(100)}
    order = [u["mtime"] for u in service.uploads]
    assert order == sorted(order)                         # the oldest first
    assert any(b["initial_done"] is False for b in service.beats[:-1])
    beat = service.last_beat()
    assert len(beat["files"]) == 500 and sum(f["sent"] for f in beat["files"]) == 100
    assert all(f["sha256"] is None and f["sent"] is False for f in beat["files"] if int(f["name"][4:7]) >= 100)
    notes = [e["note"] for e in c.ledger()["files"].values()]
    assert notes.count("seen") == 400 and notes.count(None) == 100
    # a file saved today is today's work: sent at once, not marked initial; an old file that changes is sent too
    c.put("Job 499.mpf", b"saved again today")
    c.put("New today.mpf", b"new")
    assert wait_for(lambda: len(service.uploads) == 102, 20)
    assert [(u["name"], u["initial"]) for u in sorted(service.uploads[100:], key=lambda u: u["name"])] == [("Job 499.mpf", False), ("New today.mpf", False)]
    assert "the first day: 100 files of the last 30 days will be sent, 400 older ones are only noted" in c.log()


def test_of_the_first_day_at_most_the_newest_are_sent_one_at_a_time(courier, service):
    c = courier(initial_most=5, initial_gap_s=1.0)
    now = time.time()
    for k in range(12):
        c.put(f"Job {k:02d}.mpf", b"program %d" % k, mtime=now - (k + 1) * 3600)
    c.start()
    assert wait_for(lambda: len(service.uploads) == 5, 40)
    assert {u["name"] for u in service.uploads} == {f"Job {k:02d}.mpf" for k in range(5)}       # the five newest
    gaps = [b["at"] - a["at"] for a, b in zip(service.uploads, service.uploads[1:])]
    assert min(gaps) >= 0.9                               # one a second
    time.sleep(5)
    assert len(service.uploads) == 5


def test_an_older_file_that_was_only_noted_is_sent_when_the_service_asks_for_it(courier, service):
    """The shop asks for older files: the service names them in a heartbeat's answer, as it does for a file it lost.
    The courier needs nothing new for that. It looks each name up in its own list of the folder and sends the file,
    also one it had only noted on its first day."""
    c = courier(initial_gap_s=0.02, heartbeat_s=3)
    now = time.time()
    c.put("Recent.mpf", b"recent", mtime=now - 3600)
    for k in range(4):
        c.put(f"Old {k}.mpf", b"old program %d" % k, mtime=now - (40 + k) * 86400)
    c.put("Old 0.dxf", b"its layout", mtime=now - 40 * 86400)
    c.put("Old 0.asd", b"its drawing", mtime=now - 40 * 86400)
    c.start()
    assert wait_for(lambda: len(service.uploads) == 1 and service.last_beat()["initial_done"] is True and service.last_beat()["settled"], 40)
    listed = {f["name"]: f for f in service.last_beat()["files"]}
    assert len(listed) == 7 and all(f["sent"] is False and f["sha256"] is None for n, f in listed.items() if n != "Recent.mpf")
    service.resend = ["Old 0.mpf", "Old 0.dxf", "Old 0.asd", "Old 3.mpf"]
    assert wait_for(lambda: len(service.uploads) == 5, 30)
    asked = {u["name"]: u for u in service.uploads[1:]}
    assert sorted(asked) == ["Old 0.asd", "Old 0.dxf", "Old 0.mpf", "Old 3.mpf"]
    for name, u in asked.items():
        # as the service tells an asked-for file: not of the first day, the file's own bytes, and the size and change time it was listed with
        assert u["initial"] is False and u["sha256"] == sha(c.expected[name])
        assert (u["size"], u["mtime"]) == (listed[name]["size"], listed[name]["mtime"])
    assert wait_for(lambda: service.last_beat()["settled"] and sum(f["sent"] for f in service.last_beat()["files"]) == 5, 20)
    after = {f["name"]: f for f in service.last_beat()["files"]}
    assert all(after[n]["sha256"] == sha(c.expected[n]) for n in asked)       # the heartbeat says so: this is how the service knows it arrived
    assert sorted(n for n, f in after.items() if not f["sent"]) == ["Old 1.mpf", "Old 2.mpf"]
    time.sleep(6)
    assert len(service.uploads) == 5                      # the other old files stay where they are
    assert "the service asked for 4 file(s) again" in c.log()
    ledger = c.ledger()["files"]
    assert ledger["old 0.mpf"]["note"] is None and ledger["old 0.mpf"]["sent"] and ledger["old 1.mpf"]["note"] == "seen"


def test_a_test_courier_marks_every_request(courier, service):
    c = courier(test=True).start()
    c.put("Demo.mpf", b"a program")
    assert wait_for(lambda: len(service.uploads) == 1 and service.last_beat()["settled"], 25)
    assert service.uploads[0]["test"] is True and all(b["_test"] for b in service.beats)


# ---------------------------------------------------------------------------------------------------------------------
# one copy, and the key
# ---------------------------------------------------------------------------------------------------------------------
def test_a_second_copy_ends_at_once(courier, service):
    c = courier().start()
    assert wait_for(lambda: service.last_beat() is not None, 20)
    second = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(c.root / "courier.ps1"),
                             "-Root", str(c.root)], capture_output=True, timeout=30, creationflags=NO_WINDOW)
    assert second.returncode == 0 and second.stderr == b""
    assert c.proc.poll() is None and "a second copy was started and ended at once" in c.log()
    c.put("Demo.mpf", b"a program")
    assert wait_for(lambda: service.names() == ["Demo.mpf"], 20)          # the first one works on


def test_the_key_is_in_no_log_no_command_line_and_not_in_the_tasks_definition(courier, service):
    c = courier().start()
    c.put("Demo.mpf", b"a program")
    assert wait_for(lambda: len(service.uploads) == 1 and service.last_beat()["settled"], 25)
    lines = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                            "Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | ForEach-Object { $_.CommandLine }"],
                           capture_output=True, text=True, creationflags=NO_WINDOW).stdout
    assert str(c.root) in lines and KEY not in lines                          # its own command line is there, the key is not
    for path in c.root.rglob("*"):                                            # nor in anything it wrote, readable or not
        if path.is_file():
            assert KEY.encode() not in path.read_bytes() and KEY.encode("utf-16-le") not in path.read_bytes(), path.name
    xml = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                          f". '{c.root / 'common.ps1'}'; Get-CourierTaskXml 'powershell.exe' '-NoProfile -File \"C:\\x\\courier.ps1\"' 'SYSTEM' '' 'made up'"],
                         capture_output=True, text=True, creationflags=NO_WINDOW).stdout
    assert "<UserId>S-1-5-18</UserId>" in xml and "<BootTrigger>" in xml and "PT5M" in xml and "<Interval>PT1M</Interval>" in xml
    assert "IgnoreNew" in xml and KEY not in xml and "key" not in xml.lower()
    # the key file is sealed: it cannot be read as text, and the script reads it back
    sealed = (c.root / "data" / "key.bin").read_bytes()
    assert KEY.encode() not in sealed and len(sealed) > len(KEY)
    back = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                           f". '{c.root / 'common.ps1'}'; (Read-CourierKey '{c.root / 'data' / 'key.bin'}').Length"],
                          capture_output=True, text=True, creationflags=NO_WINDOW)
    assert back.stdout.strip() == str(len(KEY))


def test_the_scripts_are_plain_ascii_and_windows_powershell_5_1_reads_them():
    """Windows PowerShell reads a script with no byte order mark in the PC's own code page: one fancy dash breaks it."""
    for path in sorted(COURIER.glob("*.ps1")) + sorted(COURIER.glob("*.cmd")):
        data = path.read_bytes()
        assert all(b < 128 for b in data), f"{path.name} has a character that is not plain ASCII"
    for path in sorted(COURIER.glob("*.ps1")):
        run = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                              f"$e = $null; [void][Management.Automation.Language.Parser]::ParseFile('{path}', [ref]$null, [ref]$e); $e.Count; $e | ForEach-Object {{ $_.Message }}"],
                             capture_output=True, text=True, creationflags=NO_WINDOW)
        assert run.stdout.split()[:1] == ["0"], f"{path.name}: {run.stdout}"
    version = subprocess.run([POWERSHELL, "-NoProfile", "-Command", "$PSVersionTable.PSVersion.Major"], capture_output=True, text=True,
                             creationflags=NO_WINDOW).stdout.strip()
    assert version == "5"


# ---------------------------------------------------------------------------------------------------------------------
# install, status, uninstall (what can be tried without administrator rights; the install itself is rehearsed by hand)
# ---------------------------------------------------------------------------------------------------------------------
def ps(command, timeout=120):
    return subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", command],
                          capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW)


SEEN = Path(__file__).with_name("windows_seen.ps1")


def windows_seen() -> set:
    """Every visible console or terminal window on the screen, and every Windows Terminal process (tests/windows_seen.ps1)."""
    out = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SEEN)],
                         capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
    assert out.returncode == 0, out.stderr
    return {line.strip() for line in out.stdout.splitlines() if line.strip()}


class NoWindow:
    """While a test starts something under the signed-in user's own account, no console or terminal window may appear
    on that user's screen: `-WindowStyle Hidden` is not enough where Windows Terminal is the default terminal. look()
    is called while the thing runs; leaving the block looks once more and fails if anything new was seen.
    (A terminal the person at the PC opens just then is taken for one, too.)"""

    def __enter__(self):
        self.before, self.new = windows_seen(), set()
        return self

    def look(self, times=1, every=0.5):
        for k in range(times):
            self.new |= windows_seen() - self.before
            if k + 1 < times:
                time.sleep(every)

    def __exit__(self, kind, *rest):
        self.look()
        if kind is None:
            assert not self.new, f"a console or terminal window appeared: {sorted(self.new)}"
        return False


def is_admin():
    return ps(f". '{COURIER / 'common.ps1'}'; . '{COURIER / 'setup.ps1'}'; Test-CourierAdmin").stdout.strip() == "True"


def test_after_the_install_a_normal_user_cannot_change_the_folder_or_read_the_key(courier, service):
    c = courier()
    load = f". '{c.root / 'common.ps1'}'; . '{c.root / 'setup.ps1'}'; "
    try:
        admin = is_admin()
        owners = "$true" if admin else "$false"          # only an administrator can hand the folder to the administrators
        done = ps(load + f"Set-CourierAcl '{c.root}' ''; (Test-CourierAcl '{c.root}' '' {owners}) -join '|'")
        assert done.returncode == 0 and done.stdout.strip() == "" and done.stderr == "", done.stdout + done.stderr      # nothing wrong with it
        if not admin:                                    # ... and without those rights the check says who still owns it
            owned = ps(load + f"(Test-CourierAcl '{c.root}' '') -join '|'").stdout.strip().split("|")
            assert len(owned) == 3 and all(line.endswith("owns it and could change its rights") for line in owned)
        listing = ps(f"(Get-Acl -LiteralPath '{c.root}').Access | ForEach-Object {{ $_.IdentityReference.Value + '=' + $_.FileSystemRights }}").stdout
        assert "BUILTIN\\Users=ReadAndExecute, Synchronize" in listing and "FullControl" in listing and listing.count("=") == 3
        if not is_admin():                               # this very process is such a normal user
            for target in (c.root / "courier.ps1", c.root / "new file.txt", c.root / "data" / "ledger.json"):
                with pytest.raises(PermissionError):
                    target.write_bytes(b"changed")
            with pytest.raises(PermissionError):
                (c.root / "data" / "key.bin").read_bytes()
            assert (c.root / "courier.ps1").read_bytes() == (COURIER / "courier.ps1").read_bytes()      # reading is fine
        # a folder that lets Users write is found out
        ps(f"icacls '{c.root}' /grant '*S-1-5-32-545:(OI)(CI)M' | Out-Null")
        wrong = ps(load + f"(Test-CourierAcl '{c.root}' '' $false) -join '|'").stdout
        assert "S-1-5-32-545 may change it" in wrong
        # the task runs as a signed-in user: that user may write into data, and read the key, and nothing more
        me = ps("[Security.Principal.WindowsIdentity]::GetCurrent().Name").stdout.strip()
        done = ps(load + f"Set-CourierAcl '{c.root}' '{me}'; (Test-CourierAcl '{c.root}' '{me}' {owners}) -join '|'")
        assert done.returncode == 0 and done.stdout.strip() == "" and done.stderr == "", done.stdout + done.stderr
        (c.root / "data" / "ledger.json").write_text("{}", encoding="utf-8")
        assert len((c.root / "data" / "key.bin").read_bytes()) > 40
        if not is_admin():
            with pytest.raises(PermissionError):
                (c.root / "courier.ps1").write_bytes(b"changed")
    finally:
        ps(f"icacls '{c.root}' /reset /T /C /Q | Out-Null")                  # the test's own folder: back to normal, to clear it away
    c.root.joinpath("new file.txt").write_bytes(b"x")                        # it is an ordinary folder again


def test_install_and_uninstall_change_nothing_without_administrator_rights(courier, service):
    if is_admin():
        pytest.skip("run as administrator: the refusal cannot be seen")
    c = courier()
    before = sorted(p.name for p in c.root.rglob("*"))
    for script in ("install.ps1", "uninstall.ps1"):
        run = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(c.root / script)],
                             capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
        assert run.returncode == 1 and "This must be run as administrator" in run.stdout and "Nothing was changed." in run.stdout, run.stdout + run.stderr
    assert sorted(p.name for p in c.root.rglob("*")) == before
    assert ps(f"@(Get-ScheduledTask -TaskName '{c.task}' -ErrorAction SilentlyContinue).Count").stdout.strip() == "0"


def test_the_status_says_how_the_courier_is_doing(courier, service):
    c = courier().start()
    c.put("Demo.mpf", b"a program")
    assert wait_for(lambda: len(service.uploads) == 1 and service.last_beat()["settled"], 25)
    run = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(c.root / "status.ps1")],
                         capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
    out = run.stdout
    assert run.returncode == 0, out + run.stderr
    # no task here (the test started it): as for a task of the system account, which a normal user cannot see, its own process tells
    assert "File courier 1.0" in out and f"watches: {c.folder}" in out and f"the courier is RUNNING (process {c.proc.pid})." in out
    assert "cannot be seen by this account: for the task itself, run status.cmd as administrator." in out
    assert re.search(r"last heartbeat the service accepted: \d{4}-\d\d-\d\d \d\d:\d\d:\d\d", out)
    assert "files in the folder: 1; waiting to be sent: 0; sent since it started: 1" in out
    assert "The last 20 lines of its log:" in out and "heartbeat accepted: 1 files in the folder, 1 sent since the last one, 0 waiting" in out
    assert KEY not in out
    c.stop()                                             # and when it has stopped
    out = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(c.root / "status.ps1")],
                         capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW).stdout
    assert "the courier is NOT RUNNING" in out and "Windows starts the courier again within five minutes." in out
    # in a folder that holds no courier it says so
    empty = c.root.parent / "empty"
    empty.mkdir()
    for name in ("status.ps1", "common.ps1"):
        shutil.copy(COURIER / name, empty / name)
    run = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(empty / "status.ps1")],
                         capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
    assert run.returncode == 1 and "The courier is not installed in this folder" in run.stdout


@pytest.mark.serial          # it counts the probe tasks of the whole PC, and an install test beside it makes one of its own
def test_a_folder_is_tried_under_the_account_that_will_run_the_courier(courier, service):
    """The installer's look at the folder: a scheduled task that runs once under the account. Tried here under the
    signed-in user (the system account needs administrator rights). The task is gone afterwards."""
    c = courier()
    for k in range(3):
        c.put(f"Job {k}.mpf", b"x")
    me = ps("[Security.Principal.WindowsIdentity]::GetCurrent().Name").stdout.strip()
    load = f". '{c.root / 'common.ps1'}'; . '{c.root / 'setup.ps1'}'; "
    with NoWindow() as screen:                           # the look runs on the user's own screen: nothing may show there
        assert ps(load + f"Test-CourierAccount '{c.folder}' 'USER' '{me}'").stdout.strip() == "OK 3"
        screen.look()
        missing = ps(load + f"Test-CourierAccount '{c.folder / 'not there'}' 'USER' '{me}'").stdout.strip()
    assert missing.startswith("NO ")
    assert ps("@(Get-ScheduledTask -TaskName 'File Courier probe*' -ErrorAction SilentlyContinue).Count").stdout.strip() == "0"
    # a path pasted with its quotes and spaces round it is taken as the path
    assert ps(load + "Resolve-CourierFolder (' ' + [char]34 + 'C:/Some Folder/programs' + [char]34 + ' ')").stdout.strip() == "C:/Some Folder/programs"
    assert ps(load + r"(Test-CourierNetworkPath '\\saw-pc\programs'), (Test-CourierNetworkPath 'C:\programs')").stdout.split() == ["True", "False"]
    assert ps(load + "(Test-CourierService 'https://checker.example'), (Test-CourierService 'http://checker.example'), "
              "(Test-CourierService 'http://127.0.0.1:8000'), (Test-CourierService 'https://user:pw@checker.example'), "
              "(Test-CourierService 'ftp://checker.example')").stdout.split() == ["True", "False", "True", "False", "False"]


def test_under_a_user_account_the_task_starts_it_so_that_no_window_can_show(courier):
    """`-WindowStyle Hidden` is not enough: a PC whose default terminal is Windows Terminal ignores it. Under a signed-in
    user the task starts PowerShell through the console host with no window; on a Windows 10 older than 1809, which has
    no such host, through the script host, hidden. Under the system account there is no screen at all."""
    c = courier()
    load = f". '{c.root / 'common.ps1'}'; "
    show = "$s.Command; $s.Arguments; [string]$s.Vbs"
    now = ps(load + "$s = Get-CourierStart '-NoProfile -File \"C:\\x y\\courier.ps1\"' 'USER' 'C:\\x y\\start-hidden.vbs'; " + show).stdout.splitlines()
    assert now[0].lower().endswith("\\system32\\conhost.exe") and now[1] == '--headless powershell.exe -NoProfile -File "C:\\x y\\courier.ps1"'
    assert [line for line in now[2:] if line.strip()] == []                                  # no script is needed
    old = ps(load + "$s = Get-CourierStart '-NoProfile -File \"C:\\x y\\courier.ps1\"' 'USER' 'C:\\x y\\start-hidden.vbs' 17134; " + show).stdout.splitlines()
    assert old[0] == "wscript.exe" and old[1] == '//B //Nologo "C:\\x y\\start-hidden.vbs"'
    assert old[2].startswith("' Starts the file courier with no window")
    assert old[3] == 'CreateObject("WScript.Shell").Run "powershell.exe -NoProfile -File ""C:\\x y\\courier.ps1""", 0, True'
    system = ps(load + "$s = Get-CourierStart '-NoProfile -File x.ps1' 'SYSTEM' ''; " + show).stdout.splitlines()
    assert system[:2] == ["powershell.exe", "-NoProfile -File x.ps1"]
    for name in ("install.ps1", "setup.ps1", "common.ps1"):                                     # and nothing relies on the hidden style any more
        assert "-WindowStyle" not in (COURIER / name).read_text(encoding="ascii").replace('"-WindowStyle Hidden" is not enough', "")


def test_started_by_task_scheduler_it_runs_hidden_and_starts_again_when_it_stops(courier, service):
    """The scheduled task as the installer makes it for a signed-in user, registered here under a test name: Windows
    starts the courier, it uploads, a second start of the task changes nothing, and the task is removed again."""
    c = courier()
    me = ps("[Security.Principal.WindowsIdentity]::GetCurrent().Name").stdout.strip()
    load = f". '{c.root / 'common.ps1'}'; "
    arguments = f"-NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"\"{c.root / 'courier.ps1'}\"\""
    try:
        with NoWindow() as screen:                       # from the start of the task until it has worked: no window
            made = ps(load + f"$start = Get-CourierStart \"{arguments}\" 'USER' '{c.root / 'start-hidden.vbs'}'; "
                      f"$xml = Get-CourierTaskXml $start.Command $start.Arguments 'USER' '{me}' 'a test'; "
                      f"Register-ScheduledTask -TaskName '{c.task}' -Xml $xml -Force | Out-Null; Start-ScheduledTask -TaskName '{c.task}'")
            assert made.returncode == 0, made.stderr
            screen.look(times=6)
            c.put("Demo.mpf", b"a program")
            assert wait_for(lambda: len(service.uploads) == 1 and service.last_beat()["settled"], 40)
        assert ps(f"[string](Get-ScheduledTask -TaskName '{c.task}').State").stdout.strip() == "Running"
        definition = ps(f"Export-ScheduledTask -TaskName '{c.task}'").stdout
        assert "courier.ps1" in definition and KEY not in definition
        assert "conhost.exe" in definition and "--headless powershell.exe" in definition and "WindowStyle" not in definition
        ps(f"Start-ScheduledTask -TaskName '{c.task}'")                       # a second start: the one that runs goes on alone
        time.sleep(4)
        running = ps("Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | ForEach-Object { $_.CommandLine }").stdout
        assert running.count(str(c.root / "courier.ps1")) == 1
        status = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(c.root / "status.ps1")],
                                capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW).stdout
        assert f"task '{c.task}': RUNNING" in status
        # stopping the task stops the courier: Windows ends only the launcher, and the courier ends with it
        (number,) = couriers_running(c.root)
        ps(f"Stop-ScheduledTask -TaskName '{c.task}'")
        assert wait_for(lambda: couriers_running(c.root) == [], 15), f"the courier (process {number}) outlived its task"
        assert "its task was stopped: the courier stops with it" in c.log()
        # ... and Windows starts it again (here: started again by hand, as the five-minute trigger would)
        ps(f"Start-ScheduledTask -TaskName '{c.task}'")
        assert wait_for(lambda: len(couriers_running(c.root)) == 1, 20)
    finally:
        ps(f"Stop-ScheduledTask -TaskName '{c.task}' -ErrorAction SilentlyContinue; Unregister-ScheduledTask -TaskName '{c.task}' -Confirm:$false "
           "-ErrorAction SilentlyContinue")
        wait_for(lambda: couriers_running(c.root) == [], 15)
    assert ps(f"@(Get-ScheduledTask -TaskName '{c.task}' -ErrorAction SilentlyContinue).Count").stdout.strip() == "0"


def _installer(tmp_path, service, lift_the_gate=True):
    """A copy of the courier as it comes out of the zip, with a site.json that names the stand-in service and a
    folder of the test as the install folder. The install needs administrator rights (to run as the system account and
    to hand the folder to the administrators). The tests do not have them, so in THIS COPY ONLY those two demands are
    taken out: everything else of the installer runs as it is, in the case "the folder cannot be opened by the system
    account, so the courier runs as the signed-in user"."""
    unzipped, target = tmp_path / "unzipped", tmp_path / "installed"
    shutil.copytree(COURIER, unzipped)
    task = f"File Courier install-test {os.getpid()}-{random.randrange(10 ** 9)}"
    (unzipped / "site.json").write_text(json.dumps(dict(service=f"http://127.0.0.1:{service.port}", task=task, install_dir=str(target))),
                                        encoding="utf-8")
    if lift_the_gate:
        for name in ("install.ps1", "uninstall.ps1"):
            text = (unzipped / name).read_text(encoding="ascii")
            assert text.count("if (-not (Test-CourierAdmin)) {") == 1
            text = text.replace("if (-not (Test-CourierAdmin)) {", "if ($false) {")
            if name == "install.ps1":
                assert text.count("$wrong = Test-CourierAcl $InstallDir $RunUser") == 1
                text = text.replace("$wrong = Test-CourierAcl $InstallDir $RunUser", "$wrong = Test-CourierAcl $InstallDir $RunUser $false")
            (unzipped / name).write_text(text, encoding="ascii")
    return unzipped, target, task


def _run_script(path, *args, typed=""):
    return subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path), *args], input=typed, capture_output=True,
                          text=True, timeout=240, creationflags=NO_WINDOW)


def test_the_install_from_start_to_finish_as_the_signed_in_user(tmp_path, service):
    if is_admin():
        pytest.skip("run as administrator: this would install as the system account")
    unzipped, target, task = _installer(tmp_path, service)
    watched = tmp_path / "watched folder"
    watched.mkdir()
    for k in range(7):
        (watched / f"Job {k}.mpf").write_bytes(b"program %d" % k)
        os.utime(watched / f"Job {k}.mpf", (time.time() - k * 3600, time.time() - k * 3600))
    before = {p.name: p.read_bytes() for p in watched.iterdir()}
    task = task + " TEST"
    target = Path(str(target) + "-TEST")
    try:
        with NoWindow() as screen:                       # the installer's look at the folder and the courier's own start
            run = _run_script(unzipped / "install.ps1", "TEST", typed=f"{watched}\n{KEY}\n")
            screen.look(times=4)
        out = run.stdout
        assert run.returncode == 0, out + run.stderr
        for line in ("a REHEARSAL (every upload is marked as a test)", "The folder can be read: 7 program, layout and drawing files. The newest:",
                     "Job 0.mpf", "Step 2. The service answers.", "Step 2. The key is accepted.",
                     "Step 3. It will run as ", " signs in, with no window: the Windows system account cannot open the folder.",
                     f"Step 4. Its files are in {target}. Only administrators can change them; the key is stored encrypted.",
                     f"Step 5. The task '{task}' is created and started.", "Step 5. The service accepted the first heartbeat: 7 files in the folder.",
                     "INSTALLED.", "[TEST] Courier online on "):
            assert line in out, line + "\n" + out
        assert "Job 5.mpf" not in out and KEY not in out and KEY not in run.stderr            # the five newest only; the key is never shown
        # what it put in place: its files, the key sealed, the settings, a task that runs it hidden
        assert sorted(p.name for p in target.iterdir()) == ["common.ps1", "courier.ps1", "data", "install.cmd", "install.ps1", "settings.json",
                                                             "setup.ps1", "site.json", "status.cmd", "status.ps1", "uninstall.cmd", "uninstall.ps1"]
        settings = json.loads((target / "settings.json").read_text(encoding="utf-8"))
        assert (settings["folder"], settings["test"], settings["account"]) == (str(watched), True, "USER") and settings["user"]
        assert json.loads((target / "site.json").read_text(encoding="utf-8"))["task"] == task
        assert KEY.encode() not in (target / "data" / "key.bin").read_bytes()
        definition = ps(f"Export-ScheduledTask -TaskName '{task}'").stdout
        assert str(target / "courier.ps1") in definition and "--headless powershell.exe" in definition and KEY not in definition
        # the first day: the seven files of the last 30 days are sent, marked as initial and as test uploads
        wait_for(lambda: len(service.uploads) >= 7 and service.last_beat()["initial_done"], 120)
        log = "".join(p.read_text(encoding="utf-8-sig") for p in sorted((target / "data" / "logs").glob("courier-*.log")))
        assert sorted(service.names()) == [f"Job {k}.mpf" for k in range(7)] and service.last_beat()["initial_done"], (service.names(), log)
        assert all(u["initial"] and u["test"] for u in service.uploads) and all(b["_test"] for b in service.beats)
        # a normal user cannot change the scripts any more
        with pytest.raises(PermissionError):
            (target / "courier.ps1").write_bytes(b"changed")
        # status, then a second install over the first (the ledger is kept: nothing is sent again), then uninstall
        status = _run_script(target / "status.ps1").stdout
        assert f"task '{task}': RUNNING" in status and "files in the folder: 7; waiting to be sent: 0" in status and "runs as: " in status
        # (an administrator may write into the folder; this test may not, so for the installs that follow the test's
        # own folder is opened up again first)
        ps(f"icacls '{target}' /reset /T /C /Q | Out-Null")
        # an install over the first one that fails (a wrong key) leaves the first as it was, and running
        beats = len(service.beats)
        failed = _run_script(unzipped / "install.ps1", "TEST", typed=f"{watched}\na-key-the-service-does-not-know-0123456789\n")
        assert failed.returncode == 1 and "A courier is already installed here" in failed.stdout, failed.stdout + failed.stderr
        assert "NOT INSTALLED: the service does not accept this key." in failed.stdout
        assert "The courier that was installed here before is as it was, and has been started again." in failed.stdout
        assert wait_for(lambda: len(service.beats) > beats, 30) and service.refused[-1][0] == "/cnc/files"       # it still has its own key
        assert not list(target.rglob("*.before"))
        # ... and one that goes through keeps the ledger: nothing is sent again
        again = _run_script(unzipped / "install.ps1", "TEST", typed=f"{watched}\n{KEY}\n")
        assert again.returncode == 0 and "A courier is already installed here" in again.stdout and "INSTALLED." in again.stdout, again.stdout + again.stderr
        assert not list(target.rglob("*.before"))
        time.sleep(8)
        assert len(service.uploads) == 7
        assert len(couriers_running(target)) == 1         # one courier, whatever was installed over what
        gone = _run_script(target / "uninstall.ps1")
        assert gone.returncode == 0 and f"The task '{task}' is stopped and removed." in gone.stdout, gone.stdout + gone.stderr
        assert couriers_running(target) == []            # the courier itself has stopped, not only its task
        assert f"The folder {target} can now be deleted by hand." in gone.stdout and target.is_dir()      # it deletes nothing itself
        assert ps(f"@(Get-ScheduledTask -TaskName '{task}' -ErrorAction SilentlyContinue).Count").stdout.strip() == "0"
        assert "is not installed, or was removed before" in _run_script(target / "uninstall.ps1").stdout
    finally:
        ps(f"Stop-ScheduledTask -TaskName '{task}' -ErrorAction SilentlyContinue; Unregister-ScheduledTask -TaskName '{task}' -Confirm:$false "
           "-ErrorAction SilentlyContinue")
        wait_for(lambda: couriers_running(target) == [], 15)
        for number in couriers_running(target):
            subprocess.run(["taskkill", "/PID", str(number), "/F"], capture_output=True, creationflags=NO_WINDOW)
        if target.is_dir():
            ps(f"icacls '{target}' /reset /T /C /Q | Out-Null")
    assert {p.name: p.read_bytes() for p in watched.iterdir()} == before               # the watched folder is as it was
    assert ps("@(Get-ScheduledTask -TaskName 'File Courier probe*' -ErrorAction SilentlyContinue).Count").stdout.strip() == "0"


@pytest.mark.serial          # the installer's look at the folder is a task on the PC, and the long install test beside it counts those
@pytest.mark.parametrize("typed, said, todo", [
    ("{missing}\n\n\n", "NOT INSTALLED: no folder that can be opened was given.", "copy its path from the address bar"),
    ("{watched}\nshort\nshort\nshort\n", "NOT INSTALLED: no courier key was given.", "That is shorter than 32 characters"),
    ("{watched}\na-key-the-service-does-not-know-0123456789\n", "NOT INSTALLED: the service does not accept this key.", "no space before or after it"),
])
def test_an_install_that_cannot_go_on_says_why_and_leaves_nothing_behind(tmp_path, service, typed, said, todo):
    if is_admin():
        pytest.skip("run as administrator")
    unzipped, target, task = _installer(tmp_path, service)
    watched = tmp_path / "watched"
    watched.mkdir()
    run = _run_script(unzipped / "install.ps1", typed=typed.format(watched=watched, missing=tmp_path / "not there"))
    assert run.returncode == 1 and said in run.stdout and todo in run.stdout, run.stdout + run.stderr
    assert "Nothing of the courier is left on this PC." in run.stdout
    assert not target.exists() and ps(f"@(Get-ScheduledTask -TaskName '{task}' -ErrorAction SilentlyContinue).Count").stdout.strip() == "0"
    assert service.uploads == [] and service.beats == []


@pytest.mark.serial          # the installer's look at the folder is a task on the PC, and the long install test beside it counts those
def test_an_install_with_the_service_down_or_a_wrong_site_file(tmp_path, service):
    if is_admin():
        pytest.skip("run as administrator")
    unzipped, target, task = _installer(tmp_path, service)
    watched = tmp_path / "watched"
    watched.mkdir()
    service.stop()
    run = _run_script(unzipped / "install.ps1", typed=f"{watched}\n{KEY}\n")
    assert run.returncode == 1 and "NOT INSTALLED: the service does not answer" in run.stdout and not target.exists(), run.stdout + run.stderr
    (unzipped / "site.json").write_text(json.dumps(dict(service="http://checker.example", task=task, install_dir=str(target))), encoding="utf-8")
    run = _run_script(unzipped / "install.ps1", typed=f"{watched}\n{KEY}\n")
    assert run.returncode == 1 and "site.json does not name an https address" in run.stdout and "Nothing was changed." in run.stdout
    (unzipped / "site.json").unlink()
    run = _run_script(unzipped / "install.ps1", typed=f"{watched}\n{KEY}\n")
    assert run.returncode == 1 and "site.json is missing" in run.stdout


# ---------------------------------------------------------------------------------------------------------------------
# thirty minutes of work (only with COURIER_SOAK=1)
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.skipif(os.environ.get("COURIER_SOAK") != "1", reason="30 minutes: set COURIER_SOAK=1")
def test_thirty_minutes_three_hundred_files_and_a_service_that_fails_now_and_then(courier, service):
    c = courier(heartbeat_s=20, list_s=10).start()
    assert wait_for(lambda: service.last_beat() is not None, 20)
    rng = random.Random(33)
    minutes = float(os.environ.get("COURIER_SOAK_MINUTES", "30"))
    times = sorted(rng.uniform(0, minutes * 60 - 90) for _ in range(300))
    start = time.monotonic()
    memory, next_sample, next_fault = [], 30.0, rng.uniform(40, 120)

    def working_set():
        out = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", f"(Get-Process -Id {c.proc.pid}).WorkingSet64"],
                             capture_output=True, text=True, creationflags=NO_WINDOW).stdout.strip()
        return int(out) if out.isdigit() else None

    k = 0
    while time.monotonic() - start < minutes * 60:
        t = time.monotonic() - start
        while k < len(times) and times[k] <= t:
            ext = (".mpf", ".dxf", ".asd")[k % 3]
            c.put(f"Soak {k:03d}{ext}", os.urandom(rng.randrange(2_000, 400_000)))
            k += 1
        if t >= next_fault:                              # the service fails now and then
            kind = rng.choice(["500", "422", "down"])
            if kind == "down":
                service.fail_all = 503
                threading.Timer(rng.uniform(5, 25), lambda: setattr(service, "fail_all", None)).start()
            else:
                service.fail += [int(kind)] * rng.randrange(1, 3)
            next_fault = t + rng.uniform(40, 150)
        if t >= next_sample:
            memory.append(working_set())
            next_sample = t + 60
        time.sleep(0.5)
    service.fail_all = None
    assert k == 300
    assert wait_for(lambda: service.last_beat()["settled"] and len({u["name"] for u in service.uploads}) == 300, 420)
    assert c.proc.poll() is None
    names = service.names()
    assert len(names) == 300, f"{len(names)} uploads for 300 files"      # every file once
    assert {u["name"]: u["sha256"] for u in service.uploads} == {n: sha(d) for n, d in c.expected.items()}
    samples = [m for m in memory if m]
    early, late = samples[2:7], samples[-5:]
    assert len(samples) >= 10 and max(late) < 1.3 * max(early) + 10_000_000, f"memory grew: {early} -> {late}"
    print(f"\nsoak: {len(service.beats)} heartbeats, {len(names)} uploads, memory each minute in MB: {[m // 1048576 for m in samples]}")
