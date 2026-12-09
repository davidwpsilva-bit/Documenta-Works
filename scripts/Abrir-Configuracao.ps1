$ErrorActionPreference = 'Stop'
$launcher = Join-Path $env:USERPROFILE 'AppData\Local\DocumentaWorks\bin\documenta-works.cmd'
if (-not (Test-Path -LiteralPath $launcher)) {
    Write-Host 'Instale primeiro com Install-DocumentaWorks.ps1 --web.'
    exit 1
}
& $launcher setup-web
exit $LASTEXITCODE
