param([string]$GodotExe = $env:GODOT_EXE)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
if (-not $GodotExe) {
    $GodotExe = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Godot_v4.7.2-stable_win64.exe/Godot_v4.7.2-stable_win64.exe'
}
$pack = Join-Path $projectRoot '.godot/android-preview/package-resources.zip'
$log = Join-Path $projectRoot '.godot/android-preview/isolated-smoke.log'
$isolated = Join-Path ([IO.Path]::GetTempPath()) ('manila-package-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $isolated | Out-Null
$engineArgs = @('--headless', '--path', ('"' + $isolated + '"'), '--main-pack', ('"' + $pack + '"'), '--script', ('"' + (Join-Path $PSScriptRoot 'smoke_package.gd') + '"'), '--quit-after', '900', '--log-file', ('"' + $log + '"'))
# Both --path and cwd must be outside the source tree: missing APK assets can
# otherwise silently resolve from the developer's checkout.
$process = Start-Process -FilePath $GodotExe -WorkingDirectory $isolated -ArgumentList $engineArgs -WindowStyle Hidden -PassThru
if (-not $process.WaitForExit(120000)) {
    $process.Kill()
    throw 'Isolated package smoke timed out.'
}
$output = Get-Content -LiteralPath $log -Raw
if ($process.ExitCode -ne 0 -or $output -match 'SCRIPT ERROR|ERROR:' -or $output -notmatch 'ANDROID_PACKAGE_SMOKE_OK') {
    throw "Isolated APK resource verification failed. See $log"
}
Write-Output 'Isolated APK resources: main scene, terrain, ships, characters, videos and sailing passed.'
