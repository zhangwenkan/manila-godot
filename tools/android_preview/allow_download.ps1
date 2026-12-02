param(
    [Parameter(Mandatory=$true)][string]$PythonExe,
    [Parameter(Mandatory=$true)][string]$LocalAddress
)
$ErrorActionPreference = 'Stop'
# Run with elevation only when this dedicated local download service is wanted.
$ruleName = 'Manila Android Preview Download'
if (-not (Test-Path -LiteralPath $PythonExe)) { throw 'Python executable not found.' }
$ip = [Net.IPAddress]::Parse($LocalAddress)
if ($ip.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) { throw 'Use the private LAN IPv4 address.' }
$bytes = $ip.GetAddressBytes()
if (-not ($bytes[0] -eq 10 -or ($bytes[0] -eq 172 -and $bytes[1] -ge 16 -and $bytes[1] -le 31) -or ($bytes[0] -eq 192 -and $bytes[1] -eq 168))) { throw 'Use an RFC1918 private LAN address.' }
if (Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue) {
    throw 'The download rule already exists. Inspect it before changing its scope.'
}
New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 -LocalAddress $LocalAddress -RemoteAddress LocalSubnet -Program $PythonExe -Profile Private | Select-Object DisplayName,Enabled,Direction,Action
