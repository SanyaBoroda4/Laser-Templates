# What the courier, its installer and its status script share. Windows PowerShell 5.1: no newer syntax or cmdlets.
# Plain ASCII only: Windows PowerShell reads a script without a byte order mark in the PC's own code page.

$CourierVersion = "1.0"
$CourierTypes = @(".mpf", ".dxf", ".asd")
$CourierMaxBytes = 20MB

Add-Type -AssemblyName System.Security
Add-Type -AssemblyName System.Web.Extensions

function New-CourierSerializer {
    $s = New-Object System.Web.Script.Serialization.JavaScriptSerializer
    $s.MaxJsonLength = 268435456
    $s.RecursionLimit = 64
    return $s
}

function ConvertTo-CourierTable($value) {
    # What the JSON reader gives back (dictionaries, arrays), as hashtables and arrays.
    if ($value -is [System.Collections.IDictionary]) {
        $t = @{}
        foreach ($k in @($value.Keys)) { $t[[string]$k] = ConvertTo-CourierTable $value[$k] }
        return $t
    }
    if ($value -is [System.Collections.IEnumerable] -and -not ($value -is [string])) {
        $list = New-Object System.Collections.ArrayList
        foreach ($v in $value) { [void]$list.Add((ConvertTo-CourierTable $v)) }
        return ,$list.ToArray()
    }
    return $value
}

function Read-CourierJson([string]$Path) {
    # A JSON file as a hashtable. Throws when the file is missing or is not JSON.
    $text = [IO.File]::ReadAllText($Path, [Text.Encoding]::UTF8)
    $data = (New-CourierSerializer).DeserializeObject($text)
    if (-not ($data -is [System.Collections.IDictionary])) { throw "not a JSON object" }
    return ConvertTo-CourierTable $data
}

function ConvertTo-CourierJson($value) {
    return (New-CourierSerializer).Serialize($value)
}

function Write-CourierJson([string]$Path, $value) {
    # Written to a temporary file and then put in place in one step: a power cut cannot leave half a file.
    $tmp = $Path + ".part"
    [IO.File]::WriteAllText($tmp, (ConvertTo-CourierJson $value), (New-Object Text.UTF8Encoding($false)))
    if ([IO.File]::Exists($Path)) {
        [IO.File]::Replace($tmp, $Path, [NullString]::Value)
    } else {
        [IO.File]::Move($tmp, $Path)
    }
}

function Get-CourierPaths([string]$Root) {
    $data = Join-Path $Root "data"
    return @{
        Root     = $Root
        Site     = Join-Path $Root "site.json"          # the service's address, the task's name, the install folder
        Settings = Join-Path $Root "settings.json"      # the folder to watch, written by the installer
        Data     = $data                                # everything the courier itself writes
        Key      = Join-Path $data "key.bin"
        Ledger   = Join-Path $data "ledger.json"
        State    = Join-Path $data "state.json"
        Logs     = Join-Path $data "logs"
    }
}

function Test-CourierService([string]$Url) {
    # The service's address: https, or http on this PC itself (the tests, and a rehearsal against a local copy).
    try { $u = [Uri]$Url } catch { return $false }
    if (-not $u.IsAbsoluteUri -or $u.UserInfo) { return $false }
    if ($u.Scheme -eq "https") { return $true }
    return ($u.Scheme -eq "http" -and ($u.Host -eq "127.0.0.1" -or $u.Host -eq "localhost"))
}

$CourierEntropy = [Text.Encoding]::ASCII.GetBytes("file-courier key v1")

function Save-CourierKey([Security.SecureString]$Secure, [string]$Path) {
    # The key, encrypted with Windows' data protection for this PC. Who may read the file is set by the installer:
    # the account that runs the courier, and administrators.
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try {
        $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }
    $bytes = [Text.Encoding]::UTF8.GetBytes($plain)
    $plain = $null
    $sealed = [Security.Cryptography.ProtectedData]::Protect($bytes, $CourierEntropy, [Security.Cryptography.DataProtectionScope]::LocalMachine)
    [Array]::Clear($bytes, 0, $bytes.Length)
    [IO.File]::WriteAllBytes($Path, $sealed)
}

function Read-CourierKey([string]$Path) {
    $sealed = [IO.File]::ReadAllBytes($Path)
    $bytes = [Security.Cryptography.ProtectedData]::Unprotect($sealed, $CourierEntropy, [Security.Cryptography.DataProtectionScope]::LocalMachine)
    $key = [Text.Encoding]::UTF8.GetString($bytes)
    [Array]::Clear($bytes, 0, $bytes.Length)
    return $key
}

function Test-CourierNetworkPath([string]$Folder) {
    # A folder on another computer: a \\server\share path, or a drive letter mapped to one.
    if ($Folder.StartsWith("\\")) { return $true }
    try {
        $root = [IO.Path]::GetPathRoot($Folder)
        return ((New-Object IO.DriveInfo($root)).DriveType -eq [IO.DriveType]::Network)
    } catch {
        return $false
    }
}

function Get-CourierFiles([string]$Folder) {
    # The files of the three types in the folder itself (no sub-folders): name, size, change time. Only reads.
    $out = New-Object System.Collections.ArrayList
    $dir = New-Object IO.DirectoryInfo($Folder)
    foreach ($f in $dir.EnumerateFiles()) {
        if ($CourierTypes -contains $f.Extension.ToLowerInvariant()) {
            [void]$out.Add(@{ name = $f.Name; size = [long]$f.Length; ticks = [long]$f.LastWriteTimeUtc.Ticks })
        }
    }
    return ,$out.ToArray()
}

function Read-CourierFile([string]$Path) {
    # Read once, with full sharing: another program may write, rename or delete the file meanwhile, and is never blocked.
    $share = [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete
    $fs = New-Object IO.FileStream($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, $share)
    try {
        $len = $fs.Length
        if ($len -gt $CourierMaxBytes) { throw "too big" }
        $bytes = New-Object byte[] $len
        $got = 0
        while ($got -lt $len) {
            $n = $fs.Read($bytes, $got, $len - $got)
            if ($n -le 0) { break }
            $got += $n
        }
        if ($got -ne $len) { throw "the file changed while it was read" }
        return ,$bytes
    } finally {
        $fs.Dispose()
    }
}

function Get-CourierSha256([byte[]]$Bytes) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        return -join ($sha.ComputeHash($Bytes) | ForEach-Object { $_.ToString("x2") })
    } finally {
        $sha.Dispose()
    }
}

function Invoke-CourierRequest([string]$Method, [string]$Url, [hashtable]$Headers, [byte[]]$Body, [string]$ContentType, [int]$TimeoutMs) {
    # One request to the service. Returns Status (0: no answer) and Text. Never follows a redirect; the certificate is
    # checked as Windows checks it; the PC's proxy settings are used.
    $resp = $null
    try {
        $req = [Net.HttpWebRequest][Net.WebRequest]::Create($Url)
        $req.Method = $Method
        $req.AllowAutoRedirect = $false
        $req.Timeout = $TimeoutMs
        $req.ReadWriteTimeout = $TimeoutMs
        $req.UserAgent = "file-courier/" + $CourierVersion
        $req.ServicePoint.Expect100Continue = $false
        foreach ($k in $Headers.Keys) { $req.Headers[$k] = [string]$Headers[$k] }
        if ($Body -ne $null) {
            $req.ContentType = $ContentType
            $req.ContentLength = $Body.Length
            $stream = $req.GetRequestStream()
            try { $stream.Write($Body, 0, $Body.Length) } finally { $stream.Dispose() }
        }
        try {
            $resp = $req.GetResponse()
        } catch [Net.WebException] {
            $resp = $_.Exception.Response
            if ($resp -eq $null) { return @{ Status = 0; Text = "no answer (" + $_.Exception.Status + ")" } }
        }
        $status = [int]$resp.StatusCode
        $reader = New-Object IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)
        try {
            $buf = New-Object char[] 65536
            $n = $reader.ReadBlock($buf, 0, $buf.Length)
            $text = New-Object string($buf, 0, $n)
        } finally {
            $reader.Dispose()
        }
        return @{ Status = $status; Text = $text }
    } catch {
        return @{ Status = 0; Text = "no answer (" + $_.Exception.GetType().Name + ")" }
    } finally {
        if ($resp -ne $null) { $resp.Close() }
    }
}

function Get-CourierStart([string]$Arguments, [string]$Account, [string]$VbsPath, [int]$Build = 0) {
    # How a scheduled task starts Windows PowerShell with these arguments so that no window can ever show.
    #   as the system account: there is no screen at all, PowerShell is started as it is
    #   as a signed-in user:   through the console host with no window (conhost.exe --headless, Windows 10 1809 and
    #                          newer). "-WindowStyle Hidden" is not enough: a PC whose default terminal is Windows
    #                          Terminal ignores it and opens a window. On an older Windows 10 the script host starts it
    #                          hidden, from a two-line script the caller writes to VbsPath (Vbs holds its text).
    # Returns Command, Arguments and Vbs (the script's text, or $null when none is needed).
    if ($Account -eq "SYSTEM") { return @{ Command = "powershell.exe"; Arguments = $Arguments; Vbs = $null } }
    $conhost = Join-Path $env:SystemRoot "System32\conhost.exe"
    if ($Build -le 0) { $Build = [Environment]::OSVersion.Version.Build }      # (a test names an older Windows)
    if ($Build -ge 17763 -and [IO.File]::Exists($conhost)) {
        return @{ Command = $conhost; Arguments = ("--headless powershell.exe " + $Arguments); Vbs = $null }
    }
    $quote = [string][char]34
    $line = "powershell.exe " + $Arguments
    $text = "' Starts the file courier with no window, and waits for it." + "`r`n" +
            "CreateObject(" + $quote + "WScript.Shell" + $quote + ").Run " + $quote + $line.Replace($quote, $quote + $quote) + $quote + ", 0, True" + "`r`n"
    return @{ Command = "wscript.exe"; Arguments = ("//B //Nologo " + $quote + $VbsPath + $quote); Vbs = $text }
}

function Get-CourierTaskXml([string]$Command, [string]$Arguments, [string]$Account, [string]$UserId, [string]$Description) {
    # The scheduled task: start with Windows (as SYSTEM) or at sign-in (as the signed-in user), start again within a
    # minute if it stops, and every five minutes start it when it is not running. No key is in it.
    $esc = { param($s) [Security.SecurityElement]::Escape($s) }
    if ($Account -eq "SYSTEM") {
        $principal = "<Principal id=`"Author`"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal>"
        $start = "<BootTrigger><Enabled>true</Enabled><Delay>PT30S</Delay></BootTrigger>"
    } else {
        $principal = "<Principal id=`"Author`"><UserId>" + (& $esc $UserId) + "</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal>"
        $start = "<LogonTrigger><Enabled>true</Enabled><UserId>" + (& $esc $UserId) + "</UserId><Delay>PT30S</Delay></LogonTrigger>"
    }
    $from = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss")
    return @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>$(& $esc $Description)</Description></RegistrationInfo>
  <Triggers>
    $start
    <TimeTrigger><Repetition><Interval>PT5M</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition><StartBoundary>$from</StartBoundary><Enabled>true</Enabled></TimeTrigger>
  </Triggers>
  <Principals>$principal</Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>true</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure><Interval>PT1M</Interval><Count>999</Count></RestartOnFailure>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>$(& $esc $Command)</Command><Arguments>$(& $esc $Arguments)</Arguments></Exec>
  </Actions>
</Task>
"@
}
