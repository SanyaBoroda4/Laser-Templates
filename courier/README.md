# The file courier

A small program for the PC that runs the saw. It watches the folder the CNC programmer's files are saved in and uploads every new or changed `.mpf`, `.dxf` and `.asd` to the checker service (`service/inbox.py`: `POST /cnc/files`, `POST /cnc/heartbeat`). The service checks each complete program and tells the shop when there is a mistake.

It is a Windows PowerShell 5.1 script started by Windows Task Scheduler. Windows 10 has both, so nothing is installed on the saw's PC: one folder and one scheduled task.

Nothing in these scripts names a shop, an address, a folder or a key. Those come from `site.json` (copy `site.example.json`) and from the questions `install.cmd` asks.

## The rules it never breaks

1. **It only reads.** It never writes, renames, moves or deletes anything in the watched folder. It opens files for reading with full sharing (others may read, write and delete), so it can never block the program that saves them or the saw's own software.
2. **Outbound HTTPS only.** It opens no port and talks only to the address in `site.json`. TLS 1.2 or newer, the certificate checked as Windows checks it, the PC's proxy settings used, a redirect never followed.
3. **It stays out of the way.** Below-normal priority, a small and steady memory, no window, no sound, no popup. Under the system account there is no screen at all. Under a signed-in user the task starts it through the console host with no window (`conhost.exe --headless`; on a Windows 10 older than 1809 through the script host, hidden): `-WindowStyle Hidden` alone is not enough, because a PC whose default terminal is Windows Terminal ignores it and opens a window. The installer's own look at the folder is started the same way.
4. **It changes nothing else.** No update by itself, no download, no other program started. What it writes (its ledger, its state, its log) lies in its own `data` folder.
5. **The key** is asked for at install with a hidden prompt and stored encrypted with Windows' data protection, in a file only the account that runs the courier and administrators can read. It is never in a log, on a command line or in the scheduled task's definition.
6. **One copy at a time.** A second start ends at once.
7. **Only administrators can change its folder.** The task may run as the Windows system account, so a script any user could edit would hand that user the PC. The installer sets the folder's permissions and checks them.
8. **The service cannot make it read anything else.** A name in a heartbeat's `resend` is looked up in the courier's own list of the watched folder. It is never used as a path, and a name that is not on the list is ignored.

## What it does

- **Noticing a file:** Windows' own file notices wake it, normally within a second. The plain listing of the folder is the truth: every 10 seconds on the PC's own disk, every 5 on a network folder, every second while something is waiting, and at once when the notices report an error. A listing that takes more than 2 seconds makes it list less often, and the heartbeat says so.
- **Sending a file:** when its size and change time have stayed the same for 2 seconds and it can be opened. Read once, its SHA-256 worked out, uploaded, the receipt's SHA-256 compared, then written into the ledger. A file over 20 MB is skipped and named in the heartbeat; an empty file is sent when it has content.
- **The same bytes saved again** (a new time, the same SHA-256): the ledger is updated and nothing is sent.
- **The ledger** (`data\ledger.json`): per file its size, change time, SHA-256 and when it was sent. Written to a temporary file and then put in place, so a power cut cannot leave half a ledger. A ledger that cannot be read is put aside and a new one is started: sending a file twice does no harm.
- **When the service or the internet is down:** it keeps trying, with waits that grow from 5 seconds to 5 minutes, today's work first and the oldest change first. Nothing is dropped.
- **The heartbeat:** every 60 seconds, and at once with `settled` when a batch of uploads is through. It lists what the courier sees in the folder. Files the answer names in `resend` are sent again: one the service has lost, or an older one the shop asked for.
- **Starting up:** it lists the folder and sends whatever changed while it was off.
- **The first day:** the files changed in the last 30 days (the newest 400 at most, the oldest first, one a second) are sent marked `initial`; older files are only noted in the ledger. Then the heartbeat says `initial_done`. An older file is sent when it is saved again, or when the service names it in `resend` (the shop can ask for older files from its own PC: `docs/ARCHITECTURE.md`, "Older files on request").
- **Its log** (`data\logs`, one text file a day, 14 days kept): times, counts, errors. Never the key, never file contents.

## Which account runs it

- **The folder is on the PC's own disk:** the task runs as the Windows system account and starts with Windows, before anyone signs in.
- **The folder is on another computer** (a network path, or a drive letter mapped to one): the system account usually cannot open it. The task then runs as the Windows user who is signed in and starts at sign-in. A drive letter is turned into its network path at install, because a scheduled task does not see mapped drives.
- The installer finds out which case it is by trying the folder under the account (a one-off scheduled task that lists it), and says in one sentence what it chose and why. If neither works, it changes nothing.

## The files

| File | What it is |
|---|---|
| `courier.ps1` | the courier |
| `common.ps1` | what the scripts share: reading and writing JSON, the key, one request to the service, the task's definition |
| `setup.ps1` | for install and uninstall: the folder's permissions, trying a folder under an account |
| `install.cmd`, `install.ps1` | the install, as administrator. `install.cmd TEST` is a rehearsal: its own task name and folder, every upload marked as a test |
| `status.cmd`, `status.ps1` | is the task running, the last accepted heartbeat, files waiting, the last 20 log lines |
| `uninstall.cmd`, `uninstall.ps1` | stops and removes the scheduled task; deletes nothing else |
| `site.example.json` | the service's address, the task's name, the install folder: copy to `site.json` |

`settings.json` (written by the installer) holds the folder to watch. A few timings can be set there for the tests (`stable_s`, `list_s`, `heartbeat_s`, `initial_gap_s`, `initial_days`, `initial_most`, `retry_min_s`, `retry_max_s`); the installer never writes them.

## Tests

`tests/test_courier.py` starts the real script under Windows PowerShell 5.1 against a temporary folder and a small web server on the same PC that plays the service. After every test the watched folder is compared with what the test put there. Windows only. One test runs for 30 minutes and is skipped unless `COURIER_SOAK=1`.
