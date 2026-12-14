<#
Installs the file courier on this PC. Run it through install.cmd, as administrator.

    install.cmd          the real install
    install.cmd TEST     a rehearsal: its own task name and folder, and every upload marked as a test

What it does, one plain line per step:
  1. asks for the folder to watch, and for the key (hidden)
  2. tries: the folder can be read, the service answers, the key is accepted
  3. finds out which account must run it: the Windows system account when the folder is on this PC's own disk, the
     signed-in user when it is on another computer. It tries the folder under that account before it goes on.
  4. puts its files in place, lets only administrators change them, stores the key encrypted
  5. creates one scheduled task, starts it, and waits until the service has accepted its first heartbeat

If a step fails it says what to do, and takes back what it has done so far: nothing half-installed stays behind.
#>
param([string]$Mode = "")

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "common.ps1")
. (Join-Path $PSScriptRoot "setup.ps1")

$Rehearsal = ($Mode.Trim().ToUpper() -eq "TEST")
$Made = @{ Task = $null; Dir = $null; Files = (New-Object System.Collections.ArrayList); Before = @{}; OldTask = $null; OldXml = $null }

function Say([string]$Text) { Write-Host $Text }

$Piped = $false                                        # the answers are piped in (the tests do that), not typed
try { $Piped = [Console]::IsInputRedirected } catch { }

function Read-CourierLine([string]$Prompt) {
    if (-not $Piped) { return [string](Read-Host $Prompt) }
    Write-Host ($Prompt + ": ")
    return [string][Console]::In.ReadLine()
}

function Save-Before([string]$Path) {
    # A file of an earlier install is kept (in memory), to be put back if this install fails; a new file is noted, to be
    # removed.
    if ([IO.File]::Exists($Path)) {
        $Made.Before[$Path] = [IO.File]::ReadAllBytes($Path)
    } else {
        [void]$Made.Files.Add($Path)
    }
}

function Undo-Install {
    if ($Made.Task) {
        try { Stop-ScheduledTask -TaskName $Made.Task -ErrorAction SilentlyContinue } catch { }
        try { Unregister-ScheduledTask -TaskName $Made.Task -Confirm:$false -ErrorAction SilentlyContinue } catch { }
        try { [void](Stop-CourierProcess $InstallDir) } catch { }
    }
    foreach ($f in $Made.Files) { try { if ([IO.File]::Exists($f)) { [IO.File]::Delete($f) } } catch { } }
    foreach ($f in @($Made.Before.Keys)) { try { [IO.File]::WriteAllBytes($f, $Made.Before[$f]) } catch { } }
    if ($Made.Dir) { try { [IO.Directory]::Delete($Made.Dir, $true) } catch { } }
    if ($Made.OldTask) {                               # the courier that was installed before: as it was, and running
        try {
            if ($Made.Task -and $Made.OldXml) { Register-ScheduledTask -TaskName $Made.OldTask -Xml $Made.OldXml -Force -ErrorAction Stop | Out-Null }
            Start-ScheduledTask -TaskName $Made.OldTask -ErrorAction Stop
        } catch { }
    }
}

function Stop-Install([string]$Why, [string]$Todo) {
    Say ""
    Say ("NOT INSTALLED: " + $Why)
    if ($Todo) { Say $Todo }
    Undo-Install
    if ($Made.OldTask) {
        Say "The courier that was installed here before is as it was, and has been started again."
    } else {
        Say "Nothing of the courier is left on this PC."
    }
    exit 1
}

Say ("File courier " + $CourierVersion + $(if ($Rehearsal) { ": a REHEARSAL (every upload is marked as a test)" } else { ": install" }))
Say ""

# ---- may it be installed at all
if (-not (Test-CourierAdmin)) {
    Say "This must be run as administrator: right-click install.cmd and choose 'Run as administrator'."
    Say "Nothing was changed."
    exit 1
}
$policy = Test-CourierPolicy
if ($policy) {
    Say ("This PC forbids PowerShell scripts by policy (" + $policy + "). The courier cannot run here.")
    Say "Nothing was changed. Tell the person who set this PC up."
    exit 1
}
try {
    $site = Read-CourierJson (Join-Path $PSScriptRoot "site.json")
} catch {
    Say "site.json is missing or cannot be read. It belongs beside install.cmd. Nothing was changed."
    exit 1
}
$Service = ([string]$site["service"]).TrimEnd("/")
$TaskName = [string]$site["task"]
$InstallDir = [string]$site["install_dir"]
if ($Rehearsal) {
    $TaskName = $TaskName + " TEST"
    $InstallDir = $InstallDir.TrimEnd("\") + "-TEST"
}
if (-not (Test-CourierService $Service) -or -not $TaskName -or -not $InstallDir) {
    Say "site.json does not name an https address, a task name and an install folder. Nothing was changed."
    exit 1
}
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }

$old = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($old -ne $null) {
    Say ("A courier is already installed here (task '" + $TaskName + "'). It is stopped and set up again; its list of sent files is kept.")
    $Made.OldTask = $TaskName
    try { $Made.OldXml = [string](Export-ScheduledTask -TaskName $TaskName) } catch { }
    try { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue } catch { }
    Start-Sleep -Seconds 2
    [void](Stop-CourierProcess $InstallDir)            # the courier itself, not only the task that started it
}

# ---- 1. the folder and the key
$Folder = $null
for ($try = 1; $try -le 3 -and -not $Folder; $try++) {
    $typed = Read-CourierLine "Step 1. The folder to watch (the folder the saw's programs are saved in)"
    if (-not $typed.Trim()) { continue }
    $candidate = Resolve-CourierFolder $typed
    if ([IO.Directory]::Exists($candidate)) {
        $Folder = $candidate
    } else {
        Say ("  This account cannot see '" + $candidate + "'. If it is a drive letter of another computer, type its network path (\\computer\share\folder).")
    }
}
if (-not $Folder) { Stop-Install "no folder that can be opened was given." "Find the folder in File Explorer, copy its path from the address bar, and run install.cmd again." }
if ($Folder -ne $typed.Trim().Trim('"')) { Say ("  The drive letter stands for " + $Folder + ": that path is used, because a scheduled task does not see drive letters of other computers.") }
try {
    $files = Get-CourierFiles $Folder
} catch {
    Stop-Install ("the folder cannot be read (" + $_.Exception.Message + ").") "Check the path and run install.cmd again."
}
Say ("  The folder can be read: " + $files.Count + " program, layout and drawing files. The newest:")
foreach ($f in @($files | Sort-Object { $_.ticks } -Descending | Select-Object -First 5)) {
    Say ("    " + (New-Object DateTime($f.ticks, [DateTimeKind]::Utc)).ToLocalTime().ToString("yyyy-MM-dd HH:mm") + "  " + $f.name)
}
if ($files.Count -eq 0) { Say "    (none yet: that is fine if this is the right folder)" }

function Read-CourierSecret([string]$Prompt) {
    # At the keyboard the key is typed hidden. When the answers are piped in there is no screen to hide it from, and a
    # hidden prompt would wait for a keyboard for ever: the line is read from the pipe, and never printed.
    if (-not $Piped) { return (Read-Host $Prompt -AsSecureString) }
    $line = Read-CourierLine $Prompt
    $secret = New-Object Security.SecureString
    foreach ($ch in $line.ToCharArray()) { $secret.AppendChar($ch) }
    $line = $null
    return $secret
}

$Secure = $null
for ($try = 1; $try -le 3 -and $Secure -eq $null; $try++) {
    $typed = Read-CourierSecret "Step 1. The courier key (hidden: paste it and press Enter)"
    if ($typed.Length -ge 32) { $Secure = $typed } else { Say "  That is shorter than 32 characters: it is not the courier key." }
}
if ($Secure -eq $null) { Stop-Install "no courier key was given." "Have the key ready and run install.cmd again." }

# ---- 2. the service and the key
$health = Invoke-CourierRequest "GET" ($Service + "/health") @{} $null "" 30000
if ($health.Status -ne 200) {
    Stop-Install ("the service does not answer (" + $(if ($health.Status) { $health.Status } else { $health.Text }) + ").") "Check that this PC has internet, then run install.cmd again."
}
Say "Step 2. The service answers."
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
try { $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
# asked with a request the service refuses for its missing file name: the key is judged first, and nothing is stored
$probe = Invoke-CourierRequest "POST" ($Service + "/cnc/files") @{ "X-Courier-Key" = $plain; "X-Courier-PC" = $env:COMPUTERNAME } ([byte[]]@(120)) "application/octet-stream" 30000
$plain = $null
if ($probe.Status -eq 401) { Stop-Install "the service does not accept this key." "Check the key (no space before or after it) and run install.cmd again." }
if ($probe.Status -eq 503) { Stop-Install "the service has no courier key set, or its job record is off." "This is a matter of the service, not of this PC." }
if ($probe.Status -ne 400) { Stop-Install ("the service gave an answer that was not expected (" + $(if ($probe.Status) { $probe.Status } else { $probe.Text }) + ").") "Try again in a few minutes." }
Say "Step 2. The key is accepted."

# ---- 3. which account runs it
$Account = $null
$RunUser = $null
$signedIn = $null
try { $signedIn = [string](Get-CimInstance Win32_ComputerSystem).UserName } catch { }
$network = Test-CourierNetworkPath $Folder
$asSystem = "NO not tried: the folder is on another computer"
if (-not $network) { $asSystem = Test-CourierAccount $Folder "SYSTEM" "" }
if ($asSystem.StartsWith("OK")) {
    $Account = "SYSTEM"
    Say "Step 3. It will run as the Windows system account and start when the PC is switched on, before anyone signs in: the folder is on this PC's own disk."
} elseif ($signedIn) {
    $asUser = Test-CourierAccount $Folder "USER" $signedIn
    if ($asUser.StartsWith("OK")) {
        $Account = "USER"
        $RunUser = $signedIn
        Say ("Step 3. It will run as " + $signedIn + " and start when " + $signedIn + " signs in, with no window: " +
             $(if ($network) { "the folder is on another computer, and the Windows system account cannot open it." } else { "the Windows system account cannot open the folder." }))
    } else {
        Stop-Install "neither the Windows system account nor the signed-in user can read the folder from a scheduled task." ("The system account: " + $asSystem + ". " + $signedIn + ": " + $asUser + ".")
    }
} else {
    Stop-Install "the Windows system account cannot read the folder, and nobody is signed in at this PC's own screen." ("The system account: " + $asSystem + ". Sign in at the PC itself (not over remote desktop) and run install.cmd again.")
}

# ---- 4. its files, who may change them, the key
try {
    if (-not [IO.Directory]::Exists($InstallDir)) {
        [void][IO.Directory]::CreateDirectory($InstallDir)
        $Made.Dir = $InstallDir
    }
    $here = (Get-Item -LiteralPath $PSScriptRoot).FullName.TrimEnd("\")
    if ($here -ne (Get-Item -LiteralPath $InstallDir).FullName.TrimEnd("\")) {
        foreach ($name in @("courier.ps1", "common.ps1", "setup.ps1", "install.ps1", "install.cmd", "status.ps1", "status.cmd", "uninstall.ps1", "uninstall.cmd", "INSTALL.txt")) {
            $from = Join-Path $PSScriptRoot $name
            if ([IO.File]::Exists($from)) { [IO.File]::Copy($from, (Join-Path $InstallDir $name), $true) }
        }
    }
    $paths = Get-CourierPaths $InstallDir
    if (-not [IO.Directory]::Exists($paths.Data)) { [void][IO.Directory]::CreateDirectory($paths.Data) }
    Save-Before $paths.Site
    Save-Before $paths.Settings
    Save-Before $paths.Key
    Write-CourierJson $paths.Site @{ service = $Service; task = $TaskName; install_dir = $InstallDir }
    Write-CourierJson $paths.Settings @{ folder = $Folder; test = $Rehearsal; account = $Account; user = $RunUser; installed = (Get-Date).ToString("yyyy-MM-dd HH:mm") }
    Save-CourierKey $Secure $paths.Key
    Set-CourierAcl $InstallDir $RunUser
    $wrong = Test-CourierAcl $InstallDir $RunUser
    if ($wrong.Count -gt 0) { Stop-Install "the folder's permissions could not be set as they must be." ($wrong -join "; ") }
} catch {
    Stop-Install ("its files could not be put in place (" + $_.Exception.Message + ").") ""
}
Say ("Step 4. Its files are in " + $InstallDir + ". Only administrators can change them; the key is stored encrypted.")

# ---- 5. the task, and the first heartbeat
try {
    $arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"" + (Join-Path $InstallDir "courier.ps1") + "`""
    $vbs = Join-Path $InstallDir "start-hidden.vbs"
    $start = Get-CourierStart $arguments $Account $vbs       # under a user account: started so that no window can ever show
    if ($start.Vbs) {
        Save-Before $vbs
        [IO.File]::WriteAllText($vbs, $start.Vbs, [Text.Encoding]::ASCII)
    }
    $xml = Get-CourierTaskXml $start.Command $start.Arguments $Account $RunUser ("Uploads new files of one folder to the checker service. Folder: " + $InstallDir)
    Register-ScheduledTask -TaskName $TaskName -Xml $xml -Force -ErrorAction Stop | Out-Null
    $Made.Task = $TaskName
    if ([IO.File]::Exists($paths.State)) { [IO.File]::Delete($paths.State) }
    Start-ScheduledTask -TaskName $TaskName -ErrorAction Stop
} catch {
    Stop-Install ("the scheduled task could not be created (" + $_.Exception.Message + ").") ""
}
Say ("Step 5. The task '" + $TaskName + "' is created and started. Waiting for the service to accept its first heartbeat ...")
$accepted = $null
for ($i = 0; $i -lt 90 -and -not $accepted; $i++) {
    Start-Sleep -Seconds 1
    try {
        $state = Read-CourierJson $paths.State
        if ($state["last_heartbeat_ok"]) { $accepted = $state }
    } catch { }
}
if (-not $accepted) {
    $tail = ""
    try {
        $log = Get-ChildItem -LiteralPath $paths.Logs -Filter "courier-*.log" | Sort-Object LastWriteTime | Select-Object -Last 1
        if ($log) { $tail = (Get-Content -LiteralPath $log.FullName -Tail 5) -join " | " }
    } catch { }
    Stop-Install "the courier did not get a heartbeat through within 90 seconds." ("Its log says: " + $(if ($tail) { $tail } else { "(nothing)" }))
}
Say ("Step 5. The service accepted the first heartbeat: " + $accepted["files"] + " files in the folder.")
Say ""
Say "INSTALLED. The courier is running and starts by itself from now on."
$mark = $(if ($Rehearsal) { "[TEST] " } else { "" })
Say ("In the Telegram group, within a minute: '" + $mark + "Courier online on " + $env:COMPUTERNAME + ": watching " + $Folder + ", " + $accepted["files"] + " files.'")
Say "  (only the first time this PC reports; setting it up again brings no second message)"
if (-not $Rehearsal) {
    Say "The first day it sends the files of the last 30 days, one a second. They are checked quietly; when they are"
    Say "through, one summary arrives. A program that is not one of the shop's own jobs is skipped by the service."
}
Say "To look at it: status.cmd. To remove it: uninstall.cmd (as administrator)."
exit 0
