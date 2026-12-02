[CmdletBinding()]
param([ValidateSet('Prepare','Apply','Verify','Restore')][string]$Mode = 'Verify')
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$recordDir = Join-Path $PSScriptRoot 'pagefile-migration-20261128'
$backupPath = Join-Path $recordDir 'before.json'
$mmPath = 'SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management'
$ccPath = 'SYSTEM\CurrentControlSet\Control\CrashControl'
$desiredPages = [string[]]@('C:\pagefile.sys 2048 2048', 'D:\pagefile.sys 32768 32768')
$targets = @(
    @{Path=$mmPath; Name='PagingFiles'},
    @{Path=$ccPath; Name='DedicatedDumpFile'},
    @{Path=$ccPath; Name='DumpFileSize'}
)
function Save-Json($Path, $Value) {
    $Value | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $Path -Encoding UTF8
}
function Read-Value([string]$Path, [string]$Name) {
    $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($Path)
    try {
        $exists = $key.GetValueNames() -contains $Name
        $kind = $null
        $value = $null
        if ($exists) {
            $kind = $key.GetValueKind($Name).ToString()
            $value = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        }
        return [pscustomobject]@{Path=$Path; Name=$Name; Exists=$exists; Kind=$kind; Value=$value}
    } finally { $key.Dispose() }
}
function Write-SavedValue($entry) {
    $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($entry.Path, $true)
    try {
        if (!$entry.Exists) { $key.DeleteValue($entry.Name, $false); return }
        $kind = [Microsoft.Win32.RegistryValueKind][Enum]::Parse([Microsoft.Win32.RegistryValueKind], $entry.Kind)
        $value = $entry.Value
        if ($kind -eq [Microsoft.Win32.RegistryValueKind]::MultiString) { $value = [string[]]$value }
        if ($kind -eq [Microsoft.Win32.RegistryValueKind]::DWord) { $value = [int]$value }
        $key.SetValue($entry.Name, $value, $kind)
    } finally { $key.Dispose() }
}
function Get-State {
    $cs = Get-CimInstance Win32_ComputerSystem
    $os = Get-CimInstance Win32_OperatingSystem
    return [pscustomobject]@{
        Time=(Get-Date -Format o)
        BootTime=$os.LastBootUpTime.ToString('o')
        AutomaticManagedPagefile=[bool]$cs.AutomaticManagedPagefile
        TotalPhysicalMemory=[long]$cs.TotalPhysicalMemory
        Values=@($targets | ForEach-Object { Read-Value $_.Path $_.Name })
        CrashDumpEnabled=(Read-Value $ccPath 'CrashDumpEnabled')
        DumpFile=(Read-Value $ccPath 'DumpFile')
        ExistingPageFiles=(Read-Value $mmPath 'ExistingPageFiles')
        ActiveUsage=@(Get-CimInstance Win32_PageFileUsage | Select-Object Name,AllocatedBaseSize,CurrentUsage,PeakUsage)
        ConfiguredSettings=@(Get-CimInstance Win32_PageFileSetting | Select-Object Name,InitialSize,MaximumSize)
        Volumes=@(Get-Volume -DriveLetter C,D | Select-Object DriveLetter,FileSystem,DriveType,HealthStatus,SizeRemaining,Size)
    }
}
function Assert-Admin {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Administrator elevation is required.' }
}
function Assert-Idle {
    $queue = Invoke-RestMethod -Uri 'http://127.0.0.1:8190/queue' -TimeoutSec 5
    if (@($queue.queue_running).Count -ne 0 -or @($queue.queue_pending).Count -ne 0) { throw 'ComfyUI queue is not idle.' }
}
function Assert-Desired($state) {
    if ($state.AutomaticManagedPagefile) { throw 'Automatic pagefile management remains enabled.' }
    $values = $state.Values
    if ($values[0].Kind -ne 'MultiString' -or (($values[0].Value -join '|') -cne ($desiredPages -join '|'))) { throw 'Pagefile configuration mismatch.' }
    if ($values[1].Kind -ne 'String' -or $values[1].Value -cne 'D:\DedicatedDump.sys') { throw 'Dedicated dump path/type mismatch.' }
    if ($values[2].Kind -ne 'DWord' -or [int]$values[2].Value -ne 33025) { throw 'Dedicated dump size/type mismatch.' }
    if ([int]$state.CrashDumpEnabled.Value -ne 2) { throw 'Kernel dump setting changed.' }
}
function Restore-Original($before) {
    Get-CimInstance Win32_ComputerSystem | Set-CimInstance -Property @{AutomaticManagedPagefile=[bool]$before.AutomaticManagedPagefile} | Out-Null
    foreach ($entry in $before.Values) { Write-SavedValue $entry }
    $restored = Get-State
    if (($restored.Values | ConvertTo-Json -Depth 6 -Compress) -cne ($before.Values | ConvertTo-Json -Depth 6 -Compress)) { throw 'Rollback registry verification failed.' }
    if ($restored.AutomaticManagedPagefile -ne $before.AutomaticManagedPagefile) { throw 'Rollback auto-management verification failed.' }
    Save-Json (Join-Path $recordDir 'restored.json') $restored
}
New-Item -ItemType Directory -Path $recordDir -Force | Out-Null
if ($Mode -eq 'Prepare') {
    if (Test-Path -LiteralPath $backupPath) { throw 'Immutable backup already exists; inspect it before proceeding.' }
    Assert-Idle
    $before = Get-State
    if (!$before.AutomaticManagedPagefile -or ($before.Values[0].Value -join '|') -cne '?:\pagefile.sys') { throw 'The original automatic configuration changed.' }
    if ($before.Values[1].Exists -or $before.Values[2].Exists) { throw 'A dedicated dump configuration already exists.' }
    if ([int]$before.CrashDumpEnabled.Value -ne 2) { throw 'Original dump mode is not kernel.' }
    Save-Json $backupPath $before
    Write-Output ('Prepared backup: ' + $backupPath)
    exit 0
}
if (!(Test-Path -LiteralPath $backupPath)) { throw 'Prepare must run first.' }
$before = Get-Content -LiteralPath $backupPath -Raw | ConvertFrom-Json
if ($Mode -eq 'Verify') {
    $state = Get-State
    Assert-Desired $state
    $isNewBoot = ([DateTimeOffset]$state.BootTime).UtcDateTime.Ticks -ne ([DateTimeOffset]$before.BootTime).UtcDateTime.Ticks
    $activeC = @($state.ActiveUsage | Where-Object Name -eq 'C:\pagefile.sys')
    $activeD = @($state.ActiveUsage | Where-Object Name -eq 'D:\pagefile.sys')
    $activeMatch = $activeC.Count -eq 1 -and $activeD.Count -eq 1 -and $state.ActiveUsage.Count -eq 2 -and $activeC[0].AllocatedBaseSize -eq 2048 -and $activeD[0].AllocatedBaseSize -eq 32768
    $dedicatedFile = [ordered]@{Path='D:\DedicatedDump.sys';Exists=$false;Length=$null;ExpectedBytes=(33025L*1MB);SizeMatches=$false;ReadError=$null}
    try {
        $dumpItem = Get-Item -LiteralPath 'D:\DedicatedDump.sys' -Force -ErrorAction Stop
        $dedicatedFile.Exists = $true
        $dedicatedFile.Length = $dumpItem.Length
        $dedicatedFile.SizeMatches = $dumpItem.Length -ge (33025L*1MB)
    } catch { $dedicatedFile.ReadError = $_.Exception.Message }
    $report = [ordered]@{Time=(Get-Date -Format o);ConfigurationVerified=$true;NewBoot=$isNewBoot;ActivePagefilesMatch=$activeMatch;DedicatedDumpFile=$dedicatedFile;RebootRequired=(!$isNewBoot);NeedsInvestigation=($isNewBoot -and (!$activeMatch -or !$dedicatedFile.SizeMatches));State=$state}
    Save-Json (Join-Path $recordDir 'verification.json') $report
    $report | ConvertTo-Json -Depth 12
    exit 0
}
Assert-Admin
if ($Mode -eq 'Restore') { Restore-Original $before; Write-Output 'Original settings restored. No restart performed.'; exit 0 }
Assert-Idle
$current = Get-State
if (($current.Values | ConvertTo-Json -Depth 6 -Compress) -cne ($before.Values | ConvertTo-Json -Depth 6 -Compress)) { throw 'Settings changed since backup; apply cancelled.' }
if ($current.AutomaticManagedPagefile -ne $before.AutomaticManagedPagefile) { throw 'Automatic setting changed since backup.' }
if (($current.CrashDumpEnabled | ConvertTo-Json -Compress) -cne ($before.CrashDumpEnabled | ConvertTo-Json -Compress) -or ($current.DumpFile | ConvertTo-Json -Compress) -cne ($before.DumpFile | ConvertTo-Json -Compress)) { throw 'Crash dump settings changed since backup.' }
$driveD = @($current.Volumes | Where-Object DriveLetter -eq 'D')[0]
if ($driveD.FileSystem -ne 'NTFS' -or $driveD.HealthStatus -ne 0 -and $driveD.HealthStatus -ne 'Healthy') { throw 'D volume is not healthy NTFS.' }
if ([long]$driveD.SizeRemaining -lt ((32768L+33025L)*1MB+8GB)) { throw 'D has insufficient space for the approved configuration and an 8 GiB reserve.' }
if (Test-Path -LiteralPath 'D:\DedicatedDump.sys') { throw 'D:\DedicatedDump.sys already exists; will not overwrite.' }
try {
    Write-SavedValue ([pscustomobject]@{Path=$ccPath;Name='DedicatedDumpFile';Exists=$true;Kind='String';Value='D:\DedicatedDump.sys'})
    Write-SavedValue ([pscustomobject]@{Path=$ccPath;Name='DumpFileSize';Exists=$true;Kind='DWord';Value=33025})
    Get-CimInstance Win32_ComputerSystem | Set-CimInstance -Property @{AutomaticManagedPagefile=$false} | Out-Null
    Write-SavedValue ([pscustomobject]@{Path=$mmPath;Name='PagingFiles';Exists=$true;Kind='MultiString';Value=$desiredPages})
    $after = Get-State
    Assert-Desired $after
    if (($after.DumpFile | ConvertTo-Json -Compress) -cne ($before.DumpFile | ConvertTo-Json -Compress)) { throw 'Dump output path changed unexpectedly.' }
    Save-Json (Join-Path $recordDir 'applied.json') ([ordered]@{Status='configured_pending_restart';Time=(Get-Date -Format o);RebootPerformed=$false;State=$after})
    Write-Output 'Approved settings written and verified. Restart is required; no restart performed.'
} catch {
    $applyError = $_.Exception.Message
    $rollbackError = $null
    try { Restore-Original $before } catch { $rollbackError = $_.Exception.Message }
    Save-Json (Join-Path $recordDir 'failed.json') ([ordered]@{Time=(Get-Date -Format o);ApplyError=$applyError;RollbackError=$rollbackError})
    throw ('Apply failed: ' + $applyError + '; rollback error: ' + $rollbackError)
}
