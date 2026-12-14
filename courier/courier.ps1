<#
The file courier: watches one folder and uploads every new or changed .mpf, .dxf and .asd to the checker service.

    powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File courier.ps1 [-Root <its folder>]

Started by Windows Task Scheduler (install.cmd sets that up). Windows PowerShell 5.1; nothing is installed.

The rules it never breaks (it runs on the PC that runs the saw):
  1. It only reads. It never writes, renames, moves or deletes anything in the watched folder, and it opens files with
     full sharing, so it can never block the program that saves them.
  2. Outbound HTTPS only, to the one address in site.json. It opens no port. A redirect is never followed.
  3. It stays out of the way: below-normal priority, no window, no sound. (The task starts it so that none can show:
     common.ps1, Get-CourierStart.)
  4. It changes nothing else: no update by itself, no download, no other program started. What it writes (its ledger,
     its state, its log) lies in its own data folder.
  5. The key is read from a file encrypted with Windows' data protection. It is never logged.
  6. One copy at a time: a second start ends at once.
  7. A file name that comes back from the service (resend) is looked up in its own list of the watched folder. It is
     never used as a path, and a name that is not on the list is ignored.

What it does:
  - Windows tells it when a file in the folder changes; it also lists the folder every 10 seconds (every 5 on a network
    folder), which is the truth, so a missed notice costs seconds.
  - A file is sent when its size and change time have stayed the same for 2 seconds and it can be opened: read once,
    its SHA-256 worked out, uploaded, the receipt's SHA-256 compared, then written into the ledger.
  - The same bytes saved again are not sent. A file over 20 MB is skipped and named in the heartbeat.
  - When the service or the internet is down it keeps trying, with waits that grow from 5 seconds to 5 minutes.
  - A heartbeat every 60 seconds, and at once ("the folder is quiet") when a batch of uploads is through.
  - The first day: the files changed in the last 30 days (the newest 400) are sent one a second, marked "initial"; older
    files are only noted in the ledger.
#>
param([string]$Root = "")

$ErrorActionPreference = "Stop"
Set-StrictMode -Version 2
if (-not $Root) { $Root = $PSScriptRoot }
. (Join-Path $PSScriptRoot "common.ps1")
$Paths = Get-CourierPaths $Root

function Write-Log([string]$Text) {
    # One text file a day. Times, counts, errors: never the key, never file contents.
    try {
        if (-not [IO.Directory]::Exists($Paths.Logs)) { [void][IO.Directory]::CreateDirectory($Paths.Logs) }
        $file = Join-Path $Paths.Logs ("courier-" + (Get-Date).ToString("yyyy-MM-dd") + ".log")
        [IO.File]::AppendAllText($file, (Get-Date).ToString("yyyy-MM-dd HH:mm:ss") + " " + $Text + "`r`n", [Text.Encoding]::UTF8)
    } catch { }
}

function Remove-OldLogs {
    try {
        $limit = (Get-Date).AddDays(-14)
        foreach ($f in (New-Object IO.DirectoryInfo($Paths.Logs)).GetFiles("courier-*.log")) {
            if ($f.LastWriteTime -lt $limit) { $f.Delete() }
        }
    } catch { }
}

function Get-Iso([DateTime]$t) { return $t.ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ") }

# ---------------------------------------------------------------------------------------------------------------------
# start: one copy, the settings, the key, the ledger
# ---------------------------------------------------------------------------------------------------------------------
try {
    $site = Read-CourierJson $Paths.Site
    $settings = Read-CourierJson $Paths.Settings
} catch {
    Write-Log ("stopped: site.json or settings.json cannot be read (" + $_.Exception.Message + ")")
    exit 2
}
$TaskName = [string]$site["task"]
$mine = $false
try {
    $mutex = New-Object Threading.Mutex($false, ("Global\file-courier-" + ($TaskName -replace "[^A-Za-z0-9]", "-")))
    $mine = $mutex.WaitOne(0)
} catch [Threading.AbandonedMutexException] {
    $mine = $true                                      # the copy before this one was stopped hard: this one takes over
} catch {
    $mine = $false                                     # a copy under another account holds it
}
if (-not $mine) {
    Write-Log "a second copy was started and ended at once: one is running"
    exit 0
}
try { [Diagnostics.Process]::GetCurrentProcess().PriorityClass = [Diagnostics.ProcessPriorityClass]::BelowNormal } catch { }

# Under a user account the task starts the courier through a launcher that shows no window (common.ps1,
# Get-CourierStart). When the task is stopped, Windows ends that launcher and not what it started: so the courier
# watches its launcher and ends with it. Started by anything else (the system account's task, a test) it watches nothing.
$Launcher = $null
try {
    $self = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $PID) -ErrorAction Stop
    $above = Get-Process -Id $self.ParentProcessId -ErrorAction Stop
    if (@("conhost", "wscript") -contains $above.ProcessName.ToLowerInvariant()) { $Launcher = $above }
} catch { }
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }

$Service = ([string]$site["service"]).TrimEnd("/")
if (-not (Test-CourierService $Service)) {
    Write-Log "stopped: the service's address in site.json is not an https address"
    exit 2
}
$Folder = [string]$settings["folder"]
$Test = ($settings["test"] -eq $true)
$Pc = $env:COMPUTERNAME
try {
    $Key = Read-CourierKey $Paths.Key
} catch {
    Write-Log "stopped: the key file cannot be read by this account. Run install.cmd again."
    exit 2
}

function Get-Setting([string]$Name, [double]$Default) {
    if ($settings.ContainsKey($Name) -and $settings[$Name] -ne $null) { return [double]$settings[$Name] }
    return $Default
}
$Network = Test-CourierNetworkPath $Folder
$StableS = Get-Setting "stable_s" 2.0                 # a file is sent when it has not changed for this long
$ListEveryS = Get-Setting "list_s" $(if ($Network) { 5.0 } else { 10.0 })
$HeartbeatS = Get-Setting "heartbeat_s" 60.0
$InitialGapS = Get-Setting "initial_gap_s" 1.0        # the first-day files go one a second
$InitialDays = Get-Setting "initial_days" 30.0
$InitialMost = [int](Get-Setting "initial_most" 400)
$WaitMinS = Get-Setting "retry_min_s" 5.0
$WaitMaxS = Get-Setting "retry_max_s" 300.0

function Read-Ledger {
    if ([IO.File]::Exists($Paths.Ledger)) {
        try {
            $l = Read-CourierJson $Paths.Ledger
            if ($l["schema"] -ne 1 -or -not ($l["files"] -is [hashtable])) { throw "not a ledger" }
            return $l
        } catch {
            # put aside, and a new one is started: sending a file twice does no harm, the service keeps the same bytes once
            $aside = $Paths.Ledger + ".broken-" + (Get-Date).ToString("yyyyMMdd-HHmmss")
            try { [IO.File]::Move($Paths.Ledger, $aside) } catch { }
            Write-Log "the ledger could not be read: it was put aside and a new one started"
        }
    }
    return @{ schema = 1; created = (Get-Iso ([DateTime]::UtcNow)); chosen = $false; initial_done = $false; files = @{} }
}

function Save-Ledger { Write-CourierJson $Paths.Ledger $Ledger }

if (-not [IO.Directory]::Exists($Paths.Data)) { [void][IO.Directory]::CreateDirectory($Paths.Data) }
$Ledger = Read-Ledger
Remove-OldLogs

$Seen = @{}                # the folder as last listed: lower-case name -> name, size, ticks
$Pending = @{}             # files that are not sent yet: lower-case name -> size, ticks, since
$Started = [DateTime]::UtcNow
$NextList = [DateTime]::MinValue
$NextBeat = [DateTime]::MinValue
$NextInitial = [DateTime]::MinValue
$RetryAt = [DateTime]::MinValue
$WaitS = 0.0
$LastError = $null
$ListNote = $null
$ListFailed = $false
$BatchSent = 0
$UploadedTotal = 0
$LastBeatOk = $null
$LastBeatStatus = $null
$LastBeatLogged = [DateTime]::MinValue
$LastHousekeeping = [DateTime]::UtcNow
$Watcher = $null
$StateFailed = $false
$Tidy = $false
$LastTidy = [DateTime]::UtcNow

Write-Log ("started: version " + $CourierVersion + ", " + $(if ($Network) { "a network folder" } else { "a folder on this PC" }) +
           $(if ($Test) { ", test uploads" } else { "" }) + ", " + $Ledger["files"].Count + " files in the ledger")

# ---------------------------------------------------------------------------------------------------------------------
# noticing: Windows' own notices, and the plain listing
# ---------------------------------------------------------------------------------------------------------------------
function Stop-Watcher {
    foreach ($id in @("courier.fs.created", "courier.fs.changed", "courier.fs.renamed", "courier.fs.error")) {
        try { Unregister-Event -SourceIdentifier $id -ErrorAction SilentlyContinue } catch { }
    }
    if ($script:Watcher -ne $null) { try { $script:Watcher.Dispose() } catch { } }
    $script:Watcher = $null
}

function Start-Watcher {
    Stop-Watcher
    try {
        $w = New-Object IO.FileSystemWatcher($Folder)
        $w.IncludeSubdirectories = $false
        $w.NotifyFilter = [IO.NotifyFilters]::FileName -bor [IO.NotifyFilters]::LastWrite -bor [IO.NotifyFilters]::Size
        $w.InternalBufferSize = 65536
        Register-ObjectEvent -InputObject $w -EventName Created -SourceIdentifier "courier.fs.created" | Out-Null
        Register-ObjectEvent -InputObject $w -EventName Changed -SourceIdentifier "courier.fs.changed" | Out-Null
        Register-ObjectEvent -InputObject $w -EventName Renamed -SourceIdentifier "courier.fs.renamed" | Out-Null
        Register-ObjectEvent -InputObject $w -EventName Error -SourceIdentifier "courier.fs.error" | Out-Null
        $w.EnableRaisingEvents = $true
        $script:Watcher = $w
    } catch {
        Stop-Watcher                                   # the listing alone still finds everything
    }
}

function Test-Done($e, $f) {
    # Nothing is left to do for this file: the ledger knows it as it is now.
    if ($e -eq $null -or $e["resend"] -eq $true) { return $false }
    if ([long]$e["size"] -ne $f.size -or [string]$e["ticks"] -ne [string]$f.ticks) { return $false }
    return ($e["sent"] -ne $null -or $e["note"] -ne $null)
}

function Select-FirstDay {
    # The first day: what changed in the last 30 days is sent (the newest 400), the rest is only noted.
    $cut = [DateTime]::UtcNow.AddDays(-$InitialDays).Ticks
    $recent = @($Seen.Values | Where-Object { $_.ticks -ge $cut } | Sort-Object { $_.ticks } -Descending | Select-Object -First $InitialMost)
    $take = @{}
    foreach ($f in $recent) { $take[$f.name.ToLowerInvariant()] = $true }
    foreach ($k in @($Seen.Keys)) {
        $f = $Seen[$k]
        if ($take.ContainsKey($k)) {
            $Ledger["files"][$k] = @{ name = $f.name; size = $f.size; ticks = [string]$f.ticks; sha256 = $null; sent = $null; initial = $true; note = $null; resend = $false }
        } else {
            $Ledger["files"][$k] = @{ name = $f.name; size = $f.size; ticks = [string]$f.ticks; sha256 = $null; sent = $null; initial = $false; note = "seen"; resend = $false }
        }
    }
    $Ledger["chosen"] = $true
    if ($recent.Count -eq 0) { $Ledger["initial_done"] = $true }
    Save-Ledger
    Write-Log ("the first day: " + $recent.Count + " files of the last " + [int]$InitialDays + " days will be sent, " + ($Seen.Count - $recent.Count) + " older ones are only noted")
}

function Update-Listing {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    try {
        $files = Get-CourierFiles $Folder
    } catch {
        if (-not $script:ListFailed) { Write-Log ("the folder cannot be listed (" + $_.Exception.GetType().Name + ")") }
        $script:ListFailed = $true
        $script:LastError = "the folder cannot be listed"
        return
    }
    if ($script:ListFailed) { Write-Log "the folder can be listed again"; $script:ListFailed = $false; $script:LastError = $null }
    $took = $watch.Elapsed.TotalSeconds
    if ($took -gt 2.0) {                               # a slow folder is listed less often, and the heartbeat says so
        $script:ListEveryS = [Math]::Min(120.0, [Math]::Max($script:ListEveryS * 2, 4 * $took))
        $script:ListNote = "listing the folder takes " + [Math]::Round($took, 1) + " s: it is listed every " + [int]$script:ListEveryS + " s"
    }
    $now = [DateTime]::UtcNow
    $found = @{}
    foreach ($f in $files) { $found[$f.name.ToLowerInvariant()] = $f }
    $script:Seen = $found
    if ($Ledger["chosen"] -ne $true) { Select-FirstDay }
    foreach ($k in @($Pending.Keys)) { if (-not $found.ContainsKey($k)) { $Pending.Remove($k) } }
    foreach ($k in $found.Keys) {
        $f = $found[$k]
        $e = $Ledger["files"][$k]
        if (Test-Done $e $f) {
            if ($Pending.ContainsKey($k)) { $Pending.Remove($k) }
            continue
        }
        $was = $Pending[$k]
        if ($was -eq $null -or $was.size -ne $f.size -or $was.ticks -ne $f.ticks) {
            $Pending[$k] = @{ size = $f.size; ticks = $f.ticks; since = $now }
            if ($e -ne $null -and $e["initial"] -eq $true -and $e["sent"] -eq $null -and ([long]$e["size"] -ne $f.size -or [string]$e["ticks"] -ne [string]$f.ticks)) {
                $e["initial"] = $false                 # saved again before it was sent: today's work, not the first-day batch
            }
        }
    }
}

# ---------------------------------------------------------------------------------------------------------------------
# sending
# ---------------------------------------------------------------------------------------------------------------------
function Set-Failed([string]$Why) {
    # The service or the internet is down: wait, longer each time, and try again. Nothing is dropped.
    $script:WaitS = [Math]::Min($WaitMaxS, [Math]::Max($WaitMinS, $script:WaitS * 2))
    $script:RetryAt = [DateTime]::UtcNow.AddSeconds($script:WaitS)
    if ($script:LastError -ne $Why) { Write-Log ($Why + ": trying again in " + [int]$script:WaitS + " s") }
    $script:LastError = $Why
    Write-State                                        # status.cmd shows it at once, not at the next heartbeat
}

function Set-Note($k, $f, [string]$Note) {
    $e = $Ledger["files"][$k]
    $sha = $null
    if ($e -ne $null) { $sha = $e["sha256"] }
    $Ledger["files"][$k] = @{ name = $f.name; size = $f.size; ticks = [string]$f.ticks; sha256 = $sha; sent = $null; initial = $false; note = $Note; resend = $false }
    [void]$Pending.Remove($k)
    Save-Ledger
}

function Test-InitialLeft {
    foreach ($e in $Ledger["files"].Values) {
        if ($e["initial"] -eq $true -and $e["sent"] -eq $null -and $e["note"] -eq $null) { return $true }
    }
    return $false
}

function Send-Files {
    $now = [DateTime]::UtcNow
    if ($now -lt $RetryAt) { return }
    $ready = New-Object System.Collections.ArrayList
    foreach ($k in $Pending.Keys) {
        $wait = $Pending[$k]
        if (($now - $wait.since).TotalSeconds -lt $StableS) { continue }
        $e = $Ledger["files"][$k]
        $first = ($e -ne $null -and $e["initial"] -eq $true -and $e["sent"] -eq $null)
        [void]$ready.Add(@{ k = $k; first = $first; ticks = $wait.ticks })
    }
    if ($ready.Count -eq 0) { return }
    # today's work before the first-day batch; within each, the oldest change first
    $order = @($ready | Sort-Object @{ Expression = { $_.first } }, @{ Expression = { $_.ticks } })
    $budget = [Diagnostics.Stopwatch]::StartNew()
    foreach ($r in $order) {
        if ($budget.Elapsed.TotalSeconds -gt 8) { break }  # back to the loop: a notice or the heartbeat may be due
        $k = $r.k
        if (-not $Seen.ContainsKey($k) -or -not $Pending.ContainsKey($k)) { continue }
        $f = $Seen[$k]
        if ($r.first -and [DateTime]::UtcNow -lt $NextInitial) { continue }
        if ($f.size -gt $CourierMaxBytes) {
            Set-Note $k $f "too big"
            $script:LastError = "a file over 20 MB was skipped: " + $f.name
            Write-Log ("skipped, over 20 MB: " + $f.name)
            continue
        }
        if ($f.size -eq 0) { Set-Note $k $f "empty"; continue }    # sent when it has content
        $path = Join-Path $Folder $f.name
        try {
            $bytes = Read-CourierFile $path
            $info = New-Object IO.FileInfo($path)
            if ($info.Length -ne $f.size -or $info.LastWriteTimeUtc.Ticks -ne $f.ticks -or $bytes.Length -ne $f.size) { throw "changed" }
        } catch {
            # held by the program that is saving it, changed meanwhile, or gone: looked at again on the next listing
            $Pending[$k] = @{ size = $f.size; ticks = $f.ticks; since = [DateTime]::UtcNow }
            $script:NextList = [DateTime]::MinValue
            continue
        }
        $sha = Get-CourierSha256 $bytes
        $e = $Ledger["files"][$k]
        if ($e -ne $null -and $e["sha256"] -eq $sha -and $e["sent"] -ne $null -and $e["resend"] -ne $true) {
            $e["size"] = $f.size; $e["ticks"] = [string]$f.ticks       # the same bytes saved again: nothing is sent
            [void]$Pending.Remove($k)
            Save-Ledger
            continue
        }
        $headers = @{ "X-Courier-Key" = $Key; "X-Courier-PC" = $Pc; "X-File-Name" = [Uri]::EscapeDataString($f.name); "X-File-Sha256" = $sha
                      "X-File-Mtime" = (New-Object DateTime($f.ticks, [DateTimeKind]::Utc)).ToString("yyyy-MM-ddTHH:mm:ssZ") }
        if ($r.first) { $headers["X-File-Initial"] = "1" }
        if ($Test) { $headers["X-Courier-Test"] = "1" }
        $answer = Invoke-CourierRequest "POST" ($Service + "/cnc/files") $headers $bytes "application/octet-stream" 120000
        $bytes = $null
        if ($answer.Status -eq 200) {
            $receipt = $null
            try { $receipt = (New-CourierSerializer).DeserializeObject($answer.Text) } catch { }
            if ($receipt -eq $null -or [string]$receipt["sha256"] -ne $sha) { Set-Failed "the service's receipt does not match the file"; return }
            $Ledger["files"][$k] = @{ name = $f.name; size = $f.size; ticks = [string]$f.ticks; sha256 = $sha; sent = (Get-Iso ([DateTime]::UtcNow))
                                      initial = $r.first; note = $null; resend = $false }
            [void]$Pending.Remove($k)
            if ($r.first) {
                $script:NextInitial = [DateTime]::UtcNow.AddSeconds($InitialGapS)
                if (-not (Test-InitialLeft)) { $Ledger["initial_done"] = $true; Write-Log "the first-day files are through" }
            }
            Save-Ledger
            $script:BatchSent += 1
            $script:UploadedTotal += 1
            $script:WaitS = 0.0
            if ($script:LastError -ne $null -and $script:LastError -notlike "a file over*") { $script:LastError = $null }
        } elseif ($answer.Status -eq 400 -or $answer.Status -eq 413) {
            Set-Note $k $f ("refused " + $answer.Status)   # not tried again until the file changes
            $script:LastError = "the service refused a file (" + $answer.Status + "): " + $f.name
            Write-Log ("refused by the service (" + $answer.Status + "): " + $f.name)
        } elseif ($answer.Status -eq 401) {
            Set-Failed "the service does not accept the key (401)"
            return
        } else {
            Set-Failed ("upload failed (" + $(if ($answer.Status) { $answer.Status } else { $answer.Text }) + ")")
            return
        }
    }
    if ($Ledger["initial_done"] -ne $true -and $Ledger["chosen"] -eq $true -and -not (Test-InitialLeft)) { $Ledger["initial_done"] = $true; Save-Ledger }
}

function Write-State {
    try {
        Write-CourierJson $Paths.State @{
            version = $CourierVersion; pid = $PID; started = (Get-Iso $Started); test = $Test; network = $Network
            files = $Seen.Count; waiting = $Pending.Count; settled = ($Pending.Count -eq 0); initial_done = ($Ledger["initial_done"] -eq $true)
            uploaded = $UploadedTotal; last_error = $LastError; list_note = $ListNote; list_every_s = $ListEveryS
            written = (Get-Iso ([DateTime]::UtcNow)); last_heartbeat_status = $LastBeatStatus; last_heartbeat_ok = $LastBeatOk
            retry_in_s = [int][Math]::Max(0.0, ($RetryAt - [DateTime]::UtcNow).TotalSeconds)
        }
        $script:StateFailed = $false
    } catch {
        if (-not $script:StateFailed) { Write-Log ("the state file could not be written (" + $_.Exception.Message + ")") }
        $script:StateFailed = $true
    }
}

function Send-Heartbeat {
    $now = [DateTime]::UtcNow
    if ($now -lt $RetryAt) { return }
    $files = New-Object System.Collections.ArrayList
    foreach ($k in $Seen.Keys) {
        $f = $Seen[$k]
        $e = $Ledger["files"][$k]
        $sha = $null
        $sent = $false
        if ($e -ne $null) {
            $sha = $e["sha256"]
            $sent = ($e["sent"] -ne $null -and $e["resend"] -ne $true -and [long]$e["size"] -eq $f.size -and [string]$e["ticks"] -eq [string]$f.ticks)
        }
        [void]$files.Add(@{ name = $f.name; size = $f.size; mtime = (New-Object DateTime($f.ticks, [DateTimeKind]::Utc)).ToString("yyyy-MM-ddTHH:mm:ssZ")
                            sha256 = $sha; sent = $sent })
    }
    $say = $LastError
    if ($ListNote -ne $null) { $say = $(if ($say) { $say + "; " } else { "" }) + $ListNote }
    $body = @{ pc = $Pc; version = $CourierVersion; folder = $Folder; files = $files.ToArray(); waiting = $Pending.Count; last_error = $say
               settled = ($Pending.Count -eq 0); initial_done = ($Ledger["initial_done"] -eq $true) }
    $headers = @{ "X-Courier-Key" = $Key }
    if ($Test) { $headers["X-Courier-Test"] = "1" }
    $bytes = [Text.Encoding]::UTF8.GetBytes((ConvertTo-CourierJson $body))
    $answer = Invoke-CourierRequest "POST" ($Service + "/cnc/heartbeat") $headers $bytes "application/json; charset=utf-8" 60000
    $script:LastBeatStatus = $answer.Status
    $script:NextBeat = [DateTime]::UtcNow.AddSeconds($HeartbeatS)
    if ($answer.Status -eq 200) {
        $first = ($script:LastBeatOk -eq $null)
        $script:LastBeatOk = Get-Iso ([DateTime]::UtcNow)
        $script:WaitS = 0.0
        $asked = 0
        try {
            $reply = (New-CourierSerializer).DeserializeObject($answer.Text)
            foreach ($name in @($reply["resend"])) {
                # looked up in the list of the watched folder: never used as a path, and a name that is not on it is ignored
                if (-not ($name -is [string])) { continue }
                $k = $name.ToLowerInvariant()
                if ($Seen.ContainsKey($k) -and $Seen[$k].name -eq $name -and $Ledger["files"][$k] -ne $null) {
                    $Ledger["files"][$k]["resend"] = $true
                    $asked += 1
                }
            }
        } catch { }
        if ($asked -gt 0) {
            Save-Ledger
            $script:NextList = [DateTime]::MinValue
            Write-Log ("the service asked for " + $asked + " file(s) again")
        }
        if ($first -or ($now - $LastBeatLogged).TotalMinutes -ge 15 -or $BatchSent -gt 0) {
            Write-Log ("heartbeat accepted: " + $Seen.Count + " files in the folder, " + $BatchSent + " sent since the last one, " + $Pending.Count + " waiting")
            $script:LastBeatLogged = $now
        }
        if ($BatchSent -gt 0) { $script:Tidy = $true }
        $script:BatchSent = 0
    } elseif ($answer.Status -eq 401) {
        Set-Failed "the service does not accept the key (401)"
    } else {
        Set-Failed ("heartbeat failed (" + $(if ($answer.Status) { $answer.Status } else { $answer.Text }) + ")")
    }
    Write-State
}

# ---------------------------------------------------------------------------------------------------------------------
# the loop
# ---------------------------------------------------------------------------------------------------------------------
Start-Watcher
while ($true) {
    try {
        [void](Wait-Event -Timeout 1)                  # a notice from Windows, or a second has passed
        if ($Launcher -ne $null -and $Launcher.HasExited) {
            Write-Log "its task was stopped: the courier stops with it"
            exit 0
        }
        $noticed = $false
        $lost = $false
        foreach ($ev in @(Get-Event)) {
            if ($ev.SourceIdentifier -eq "courier.fs.error") { $lost = $true } elseif ($ev.SourceIdentifier -like "courier.fs.*") { $noticed = $true }
            Remove-Event -EventIdentifier $ev.EventIdentifier -ErrorAction SilentlyContinue
        }
        $now = [DateTime]::UtcNow
        if ($Watcher -eq $null -or $lost) { Start-Watcher }
        if ($noticed -or $lost -or $now -ge $NextList) {
            Update-Listing
            # while something is waiting it is looked at every second; a quiet folder is listed at its own pace
            $NextList = [DateTime]::UtcNow.AddSeconds($(if ($Pending.Count -gt 0) { 1.0 } else { $ListEveryS }))
        }
        Send-Files
        $now = [DateTime]::UtcNow
        if ($now -ge $NextBeat -or ($BatchSent -gt 0 -and $Pending.Count -eq 0)) { Send-Heartbeat }
        if ($Tidy -or ($now - $LastTidy).TotalMinutes -ge 10) {
            [GC]::Collect()                            # a small and steady memory: what a batch of files took is given back
            $Tidy = $false
            $LastTidy = $now
        }
        if (($now - $LastHousekeeping).TotalHours -ge 6) {
            Remove-OldLogs
            $LastHousekeeping = $now
        }
    } catch {
        Write-Log ("an error, the courier goes on: " + $_.Exception.GetType().Name + ": " + $_.Exception.Message)
        Start-Sleep -Seconds 2
    }
}
