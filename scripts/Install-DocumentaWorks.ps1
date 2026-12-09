$ErrorActionPreference = 'Stop'
# No execution-policy change, administrator request or silent dependency install.
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Host 'Python 3.12+ ausente. Solicite instalação pelo canal aprovado da TI.'
    exit 1
}
& $python.Source (Join-Path $PSScriptRoot 'bootstrap_install.py') @args
exit $LASTEXITCODE
