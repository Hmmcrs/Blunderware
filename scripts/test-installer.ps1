# Only run in a disposable, freshly provisioned GitHub-hosted runner.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Requires a disposable GitHub-hosted runner'
}
$install = Join-Path $env:LOCALAPPDATA 'Programs\Blunderware'
$data = Join-Path $env:LOCALAPPDATA 'Blunderware'
if ((Test-Path $install) -or (Test-Path $data)) { throw 'Existing installation or settings' }
function Start-CheckedPackage([string]$File, [string]$Argument) {
    $job = Start-Process -FilePath $File -ArgumentList $Argument -PassThru -WindowStyle Hidden
    if (!$job.WaitForExit(120000) -or $job.ExitCode -ne 0) { throw "Failed to run $File" }
}
$setup = Join-Path (Split-Path $PSScriptRoot) 'release\Blunderware-Setup.exe'
Start-CheckedPackage $setup '/S'
Start-CheckedPackage "$install\Blunderware.exe" '--check-engine'
New-Item $data -ItemType Directory -Force | Out-Null
Set-Content "$data\config.json" '{"depth":11}' -Encoding ascii
Set-Content "$install\keep.txt" 'user data'
Start-CheckedPackage $setup '/S'
if ((Get-Content "$data\config.json" | ConvertFrom-Json).depth -ne 11) { throw 'Settings lost' }
Start-CheckedPackage "$install\Uninstall.exe" '/S'
for ($i=0; $i -lt 60 -and (Test-Path "$install\Blunderware.exe"); $i++) { Start-Sleep 1 }
if ((Test-Path "$install\Blunderware.exe") -or !(Test-Path "$install\keep.txt")) {
    throw 'Removal failed or user file lost'
}
