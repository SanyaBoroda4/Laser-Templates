# What install.ps1 and uninstall.ps1 share: who may touch the courier's folder, and trying a folder under an account.
# Windows PowerShell 5.1, plain ASCII.

$CourierAdmins = New-Object Security.Principal.SecurityIdentifier("S-1-5-32-544")     # Administrators
$CourierSystem = New-Object Security.Principal.SecurityIdentifier("S-1-5-18")         # the Windows system account
$CourierUsers = New-Object Security.Principal.SecurityIdentifier("S-1-5-32-545")      # Users

function Test-CourierAdmin {
    $me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    return $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Test-CourierPolicy {
    # A policy of the PC that forbids scripts: its name, or $null. It is never worked around.
    foreach ($scope in @("MachinePolicy", "UserPolicy")) {
        $p = [string](Get-ExecutionPolicy -Scope $scope)
        if ($p -eq "Restricted" -or $p -eq "AllSigned") { return ($scope + " = " + $p) }
    }
    return $null
}

function New-CourierRule($Who, [string]$Rights, [bool]$Folder) {
    $inherit = [Security.AccessControl.InheritanceFlags]::None
    if ($Folder) { $inherit = [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit }
    return New-Object Security.AccessControl.FileSystemAccessRule($Who, [Security.AccessControl.FileSystemRights]$Rights, $inherit,
                                                                  [Security.AccessControl.PropagationFlags]::None, [Security.AccessControl.AccessControlType]::Allow)
}

function Set-CourierOwner([string]$Path, [bool]$Folder) {
    # The owner of a file can always change who may touch it: it must be the administrators. An installer that runs as
    # administrator may set that; without those rights the owner stays, and Test-CourierAcl says so.
    try {
        if ($Folder) {
            $sec = New-Object Security.AccessControl.DirectorySecurity
            $sec.SetOwner($CourierAdmins)
            [IO.Directory]::SetAccessControl($Path, $sec)
        } else {
            $sec = New-Object Security.AccessControl.FileSecurity
            $sec.SetOwner($CourierAdmins)
            [IO.File]::SetAccessControl($Path, $sec)
        }
    } catch { }
}

function Set-CourierAcl([string]$Root, [string]$RunUser) {
    # Only administrators (and the system account) can change the courier's folder: the task may run as the system
    # account, so a script any user could edit would hand that user the PC. Everyone may read the scripts, the state and
    # the log; only the account that runs the courier, and administrators, may read the key.
    # RunUser: the Windows user the task runs as, when it is not the system account. It may write into data\ only.
    $paths = Get-CourierPaths $Root
    $user = $null
    if ($RunUser) { $user = (New-Object Security.Principal.NTAccount($RunUser)).Translate([Security.Principal.SecurityIdentifier]) }

    $acl = New-Object Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    $acl.AddAccessRule((New-CourierRule $CourierAdmins "FullControl" $true))
    $acl.AddAccessRule((New-CourierRule $CourierSystem "FullControl" $true))
    $acl.AddAccessRule((New-CourierRule $CourierUsers "ReadAndExecute" $true))
    [IO.Directory]::SetAccessControl($Root, $acl)
    Set-CourierOwner $Root $true

    if (-not [IO.Directory]::Exists($paths.Data)) { [void][IO.Directory]::CreateDirectory($paths.Data) }
    $data = New-Object Security.AccessControl.DirectorySecurity
    $data.SetAccessRuleProtection($true, $false)
    $data.AddAccessRule((New-CourierRule $CourierAdmins "FullControl" $true))
    $data.AddAccessRule((New-CourierRule $CourierSystem "FullControl" $true))
    $data.AddAccessRule((New-CourierRule $CourierUsers "ReadAndExecute" $true))
    if ($user -ne $null) { $data.AddAccessRule((New-CourierRule $user "Modify" $true)) }
    [IO.Directory]::SetAccessControl($paths.Data, $data)
    Set-CourierOwner $paths.Data $true

    if ([IO.File]::Exists($paths.Key)) {
        $key = New-Object Security.AccessControl.FileSecurity
        $key.SetAccessRuleProtection($true, $false)
        $key.AddAccessRule((New-CourierRule $CourierAdmins "FullControl" $false))
        $key.AddAccessRule((New-CourierRule $CourierSystem "FullControl" $false))
        if ($user -ne $null) { $key.AddAccessRule((New-CourierRule $user "Read" $false)) }
        [IO.File]::SetAccessControl($paths.Key, $key)
        Set-CourierOwner $paths.Key $false
    }
}

function Test-CourierAcl([string]$Root, [string]$RunUser, [bool]$Owners = $true) {
    # What is wrong with who may touch the courier's folder: a list of plain lines, empty when all is as it must be.
    # Owners: also that each is owned by the administrators or the system account (an owner can change the rights).
    $paths = Get-CourierPaths $Root
    $user = $null
    if ($RunUser) { $user = (New-Object Security.Principal.NTAccount($RunUser)).Translate([Security.Principal.SecurityIdentifier]) }
    $writes = [Security.AccessControl.FileSystemRights]"WriteData, AppendData, WriteExtendedAttributes, WriteAttributes, Delete, DeleteSubdirectoriesAndFiles, ChangePermissions, TakeOwnership"
    $wrong = New-Object System.Collections.ArrayList
    $items = @(@{ Path = $Root; Folder = $true; UserMayWrite = $false; Key = $false },
               @{ Path = $paths.Data; Folder = $true; UserMayWrite = $true; Key = $false })
    if ([IO.File]::Exists($paths.Key)) { $items += @{ Path = $paths.Key; Folder = $false; UserMayWrite = $false; Key = $true } }
    foreach ($item in $items) {
        if ($item.Folder) { $acl = [IO.Directory]::GetAccessControl($item.Path) } else { $acl = [IO.File]::GetAccessControl($item.Path) }
        if (-not $acl.AreAccessRulesProtected) { [void]$wrong.Add($item.Path + ": it still takes rights from the folder above") }
        $owner = $acl.GetOwner([Security.Principal.SecurityIdentifier])
        if ($Owners -and $owner -ne $CourierAdmins -and $owner -ne $CourierSystem) { [void]$wrong.Add($item.Path + ": " + $owner.Value + " owns it and could change its rights") }
        $full = @{}
        foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
            if ($rule.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) { continue }
            $who = $rule.IdentityReference
            if (($rule.FileSystemRights -band [Security.AccessControl.FileSystemRights]::FullControl) -eq [Security.AccessControl.FileSystemRights]::FullControl) { $full[$who.Value] = $true }
            if ($who -eq $CourierAdmins -or $who -eq $CourierSystem) { continue }
            $mine = ($user -ne $null -and $who -eq $user)
            if ($item.Key -and -not $mine) { [void]$wrong.Add($item.Path + ": " + $who.Value + " may read the key") }
            if (($rule.FileSystemRights -band $writes) -ne 0 -and -not ($mine -and $item.UserMayWrite)) {
                [void]$wrong.Add($item.Path + ": " + $who.Value + " may change it")
            }
        }
        # the two that must have it in hand: without their rules the folder has no rules at all, or other ones
        if (-not $full.ContainsKey($CourierAdmins.Value)) { [void]$wrong.Add($item.Path + ": the administrators do not have it in full") }
        if (-not $full.ContainsKey($CourierSystem.Value)) { [void]$wrong.Add($item.Path + ": the system account does not have it in full") }
    }
    return ,$wrong.ToArray()
}

function Stop-CourierProcess([string]$Root) {
    # After its task was stopped: makes sure the courier's own process has ended. It is the PowerShell process whose
    # number the courier wrote into its state, and only when that process really runs this folder's courier.ps1.
    # Returns $true when no such process is left.
    $number = 0
    try { $number = [int](Read-CourierJson (Get-CourierPaths $Root).State)["pid"] } catch { return $true }
    $script = (Join-Path $Root "courier.ps1").ToLowerInvariant()
    for ($i = 0; $i -lt 20; $i++) {
        $p = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $number) -ErrorAction SilentlyContinue
        if ($p -eq $null -or [string]$p.Name -notlike "powershell*" -or -not ([string]$p.CommandLine).ToLowerInvariant().Contains($script)) { return $true }
        if ($i -ge 8) { try { Stop-Process -Id $number -Force -ErrorAction Stop } catch { } }     # it had four seconds to end by itself
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Resolve-CourierFolder([string]$Folder) {
    # A drive letter that is mapped to another computer, as its network path: a scheduled task does not see mapped
    # drives. Anything else as it is.
    $Folder = $Folder.Trim().Trim('"')
    if ($Folder -match "^[A-Za-z]:") {
        try {
            $disk = Get-CimInstance Win32_LogicalDisk -Filter ("DeviceID='" + $Folder.Substring(0, 2).ToUpper() + "'") -ErrorAction Stop
            if ($disk -ne $null -and $disk.DriveType -eq 4 -and $disk.ProviderName) {
                return ($disk.ProviderName.TrimEnd("\") + $Folder.Substring(2))
            }
        } catch { }
    }
    return $Folder
}

function Test-CourierAccount([string]$Folder, [string]$Account, [string]$UserId) {
    # Can this account list the folder? Tried for real: a scheduled task that runs once under the account, lists the
    # folder and writes what it saw into a file. The task and the file are removed again. Returns "OK <n files>" or
    # "NO <why>".
    $id = [Guid]::NewGuid().ToString("N").Substring(0, 10)
    $task = "File Courier probe " + $id
    $out = Join-Path $env:PUBLIC ("file-courier-probe-" + $id + ".txt")
    $q = { param($s) $s.Replace("'", "''") }
    $code = "try { `$n = @([IO.Directory]::GetFiles('" + (& $q $Folder) + "')).Count; [IO.File]::WriteAllText('" + (& $q $out) + "', 'OK ' + `$n) } " +
            "catch { [IO.File]::WriteAllText('" + (& $q $out) + "', 'NO ' + `$_.Exception.Message) }"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
    $vbs = Join-Path $env:PUBLIC ("file-courier-probe-" + $id + ".vbs")
    $start = Get-CourierStart ("-NoProfile -NonInteractive -EncodedCommand " + $encoded) $Account $vbs     # no window on the user's screen
    $xml = Get-CourierTaskXml $start.Command $start.Arguments $Account $UserId "a one-off look at a folder"
    $result = "NO the look did not answer within 40 seconds"
    try {
        if ($start.Vbs) { [IO.File]::WriteAllText($vbs, $start.Vbs, [Text.Encoding]::ASCII) }
        Register-ScheduledTask -TaskName $task -Xml $xml -Force -ErrorAction Stop | Out-Null
        Start-ScheduledTask -TaskName $task -ErrorAction Stop
        for ($i = 0; $i -lt 80; $i++) {
            if ([IO.File]::Exists($out)) {
                Start-Sleep -Milliseconds 300
                $result = [IO.File]::ReadAllText($out).Trim()
                break
            }
            Start-Sleep -Milliseconds 500
        }
    } catch {
        $result = "NO " + $_.Exception.Message
    } finally {
        try { Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue } catch { }
        try { if ([IO.File]::Exists($out)) { [IO.File]::Delete($out) } } catch { }
        try { if ([IO.File]::Exists($vbs)) { [IO.File]::Delete($vbs) } } catch { }
    }
    return $result
}
