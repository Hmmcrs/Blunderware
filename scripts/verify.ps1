$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$release = Join-Path $root release
$version = (Get-Content "$release/packages.json" -Raw | ConvertFrom-Json).version
foreach ($file in 'Blunderware-Setup.exe','Blunderware.exe') {
    if ((Get-Item "$release/$file").VersionInfo.ProductVersion -ne $version) { throw "Version mismatch in $file" }
}
$sums = Get-Content "$release/SHA256SUMS.txt"
$required = @('Blunderware-Setup.exe', 'Blunderware.exe', 'Blunderware-Windows-x64.zip')
if (Test-Path "$release/Corresponding-Source.zip") { $required += 'Corresponding-Source.zip' }
if (Compare-Object $required @($sums | ForEach-Object { ($_ -split '  ', 2)[1] })) {
    throw 'Missing or unexpected release entries'
}
foreach ($line in $sums) {
    $sha, $name = $line -split '  ', 2
    if ((Get-FileHash "$release/$name").Hash -ne $sha) { throw "Bad checksum for $name" }
}
Write-Output "Validated $version and package hashes."
