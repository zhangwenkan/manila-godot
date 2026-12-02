param(
    [string]$GodotExe = $env:GODOT_EXE,
    [string]$AndroidSdk = $env:ANDROID_HOME,
    [string]$OutputName = 'manila-preview-v2.apk'
)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
if (-not $GodotExe) {
    $GodotExe = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Godot_v4.7.2-stable_win64.exe/Godot_v4.7.2-stable_win64.exe'
}
if (-not (Test-Path -LiteralPath $GodotExe)) { throw 'Set GODOT_EXE or pass -GodotExe.' }
$template = Join-Path $projectRoot '.godot/android-preview/toolchain/android_debug.apk'
if (-not (Test-Path -LiteralPath $template)) { throw 'Missing verified Godot 4.7.2 Android template. See docs/android-preview.md.' }
$buildRoot = Join-Path $projectRoot 'builds/android'
New-Item -ItemType Directory -Force -Path $buildRoot | Out-Null
if ([IO.Path]::GetFileName($OutputName) -ne $OutputName -or -not $OutputName.EndsWith('.apk')) {
    throw 'OutputName must be an APK filename without a directory.'
}
$apk = Join-Path $buildRoot $OutputName
$log = Join-Path $projectRoot '.godot/android-preview/export.log'
$engineArgs = @('--headless', '--path', ('"' + $projectRoot + '"'), '--log-file', ('"' + $log + '"'), '--export-debug', '"Android Phone Preview"', ('"' + $apk + '"'))
$exportProcess = Start-Process -FilePath $GodotExe -ArgumentList $engineArgs -WindowStyle Hidden -PassThru -Wait
if ($exportProcess.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $apk)) { throw "Export failed. See $log" }
if ($AndroidSdk) {
    $signer = Join-Path $AndroidSdk 'build-tools/36.0.0/apksigner.bat'
    if (Test-Path -LiteralPath $signer) {
        & $signer verify --verbose $apk
        if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed.' }
    }
}
Get-Item -LiteralPath $apk | Select-Object FullName,Length,LastWriteTime
Get-FileHash -LiteralPath $apk -Algorithm SHA256
