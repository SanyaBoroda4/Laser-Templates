<#
Says how the file courier is doing: is its task running, when did the service last accept a heartbeat, how many files
are waiting, and the last 20 lines of its log. It only reads. Run it through status.cmd.
#>
param([string]$Root = "")

$ErrorActionPreference = "Stop"
if (-not $Root) { $Root = $PSScriptRoot }
. (Join-Path $PSScriptRoot "common.ps1")
$paths = Get-CourierPaths $Root

function Say([string]$Text) { Write-Host $Text }
function Get-Local([string]$Iso) {
    if (-not $Iso) { return "never" }
    try { return ([DateTime]::Parse($Iso, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)).ToLocalTime().ToString("yyyy-MM-dd HH:mm:ss") } catch { return $Iso }
}

try {
    $site = Read-CourierJson $paths.Site
    $settings = Read-CourierJson $paths.Settings
} catch {
    Say "The courier is not installed in this folder (site.json or settings.json is missing). Run install.cmd as administrator."
    exit 1
}
$task = [string]$site["task"]
Say ("File courier " + $CourierVersion + $(if ($settings["test"] -eq $true) { " (a rehearsal: test uploads)" } else { "" }))
Say ("  watches: " + $settings["folder"])
Say ("  runs as: " + $(if ($settings["account"] -eq "SYSTEM") { "the Windows system account, from the moment the PC is switched on" } else { [string]$settings["user"] + ", from sign-in" }))

$state = $null
try { $state = Read-CourierJson $paths.State } catch { }
$alive = $false                                        # its own process, by the number it wrote into its state
if ($state -ne $null -and $state["pid"]) {
    try { $alive = ((Get-Process -Id ([int]$state["pid"]) -ErrorAction Stop).ProcessName -like "powershell*") } catch { }
}
$running = $false
try {
    $t = Get-ScheduledTask -TaskName $task -ErrorAction Stop
    $info = Get-ScheduledTaskInfo -TaskName $task -ErrorAction SilentlyContinue
    $running = ([string]$t.State -eq "Running")
    Say ("  task '" + $task + "': " + $(if ($running) { "RUNNING" } else { "NOT RUNNING (" + $t.State + "). Windows starts it again within five minutes." }) +
         $(if ($info -and $info.LastRunTime) { ", last started " + $info.LastRunTime.ToString("yyyy-MM-dd HH:mm:ss") } else { "" }))
} catch {
    # Windows shows a task of the system account only to administrators: the courier's own process tells instead
    $running = $alive
    if ($alive) {
        Say ("  the courier is RUNNING (process " + $state["pid"] + "). Its task '" + $task + "' cannot be seen by this account: for the task itself, run status.cmd as administrator.")
    } else {
        Say ("  the courier is NOT RUNNING, and its task '" + $task + "' cannot be seen by this account: it is removed, or only administrators see it.")
        Say "  Run status.cmd as administrator. If the task is there, Windows starts the courier again within five minutes."
    }
}

try {
    if ($state -eq $null) { throw "no state yet" }
    $age = $null
    if ($state["last_heartbeat_ok"]) { $age = ([DateTime]::UtcNow - [DateTime]::Parse($state["last_heartbeat_ok"], [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)).TotalMinutes }
    Say ("  last heartbeat the service accepted: " + (Get-Local $state["last_heartbeat_ok"]) + $(if ($age -ne $null -and $age -gt 3 -and $running) { "   <-- more than 3 minutes ago" } else { "" }))
    Say ("  files in the folder: " + $state["files"] + "; waiting to be sent: " + $state["waiting"] + "; sent since it started: " + $state["uploaded"])
    if ($state["initial_done"] -ne $true) { Say "  the first-day files are still being sent" }
    if ($state["last_error"]) { Say ("  last problem: " + $state["last_error"] + $(if ($state["retry_in_s"] -gt 0) { " (trying again in " + $state["retry_in_s"] + " s)" } else { "" })) }
    if ($state["list_note"]) { Say ("  note: " + $state["list_note"]) }
} catch {
    Say "  it has not written its state yet (it writes it with its first heartbeat)"
}

Say ""
Say "The last 20 lines of its log:"
try {
    $log = Get-ChildItem -LiteralPath $paths.Logs -Filter "courier-*.log" -ErrorAction Stop | Sort-Object LastWriteTime | Select-Object -Last 1
    if ($log) { Get-Content -LiteralPath $log.FullName -Tail 20 | ForEach-Object { Say ("  " + $_) } } else { Say "  (no log yet)" }
} catch {
    Say "  (no log yet)"
}
exit 0
