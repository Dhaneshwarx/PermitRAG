param([switch]$CheckOnly)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$record = Join-Path $projectRoot 'logs\web-server.pid'
if (-not (Test-Path -LiteralPath $record)) {
    Write-Output 'No recorded background server. Stop a foreground server with Ctrl+C in its terminal.'
    exit 0
}
$serverPidValue = 0
if (-not [int]::TryParse((Get-Content -LiteralPath $record -Raw).Trim(), [ref]$serverPidValue)) {
    throw 'Invalid server process record; nothing stopped.'
}
$parent = Get-CimInstance Win32_Process -Filter "ProcessId = $serverPidValue"
if (-not $parent) {
    Write-Output 'The recorded server has already stopped.'
    exit 0
}
$expectedPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if ($parent.ExecutablePath -ne $expectedPython -or $parent.CommandLine -notmatch 'run_web_server\.py\s+--workspace\s+') {
    throw 'Recorded process does not match this project server; nothing stopped.'
}
$children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $serverPidValue")
$consoleHostPath = Join-Path ([Environment]::GetFolderPath('System')) 'conhost.exe'
$serverChildren = @()
foreach ($child in $children) {
    # Windows may attach a console host to the virtual-environment launcher.
    # Leave that system process alone; it exits when its console is released.
    if ($child.Name -eq 'conhost.exe' -and $child.ExecutablePath -eq $consoleHostPath) {
        continue
    }
    if ($child.Name -ne 'python.exe' -or $child.CommandLine -notmatch 'run_web_server\.py\s+--workspace\s+') {
        throw 'Unexpected child process; nothing stopped.'
    }
    $serverChildren += $child
}
if ($CheckOnly) {
    $targetIds = @($serverChildren | ForEach-Object { $_.ProcessId }) + @($parent.ProcessId)
    Write-Output ('Verified PermitRAG processes: ' + ($targetIds -join ', ') + '. Check only; nothing stopped.')
    exit 0
}
foreach ($child in $serverChildren) { Stop-Process -Id $child.ProcessId -ErrorAction SilentlyContinue }
Stop-Process -Id $parent.ProcessId -ErrorAction SilentlyContinue
Write-Output 'Stopped the recorded PermitRAG background server.'
