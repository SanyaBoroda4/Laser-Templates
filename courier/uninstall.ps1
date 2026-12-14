<#
Removes the file courier: stops its scheduled task and deletes the task. It deletes nothing else: its folder can then
be deleted by hand. Run it through uninstall.cmd, as administrator.
#>
param([string]$Root = "")

$ErrorActionPreference = "Stop"
if (-not $Root) { $Root = $PSScriptRoot }
. (Join-Path $PSScriptRoot "common.ps1")
. (Join-Path $PSScriptRoot "setup.ps1")

function Say([string]$Text) { Write-Host $Text }

if (-not (Test-CourierAdmin)) {
    Say "This must be run as administrator: right-click uninstall.cmd and choose 'Run as administrator'."
    Say "Nothing was changed."
    exit 1
}
try {
    $site = Read-CourierJson (Get-CourierPaths $Root).Site
} catch {
    Say "site.json is missing in this folder: this is not an installed courier. Nothing was changed."
    exit 1
}
$task = [string]$site["task"]
$found = Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
if ($found -eq $null) {
    Say ("There is no task '" + $task + "' on this PC: the courier is not installed, or was removed before.")
} else {
    try { Stop-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue } catch { }
    Start-Sleep -Seconds 2
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
    if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) {
        Say ("The task '" + $task + "' could not be removed. Open Task Scheduler and delete it there.")
        exit 1
    }
    if (-not (Stop-CourierProcess $Root)) {
        Say ("The task '" + $task + "' is removed, but the courier's process is still running. Restart the PC: it will not start again.")
        exit 1
    }
    Say ("The task '" + $task + "' is stopped and removed. The courier no longer runs and will not start again.")
}
Say ("Nothing else was deleted. The folder " + $Root + " can now be deleted by hand.")
exit 0
