param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Path,

    [switch]$UnsignedOnly,

    [switch]$Verify
)

$ErrorActionPreference = 'Stop'

function Find-SignTool {
    if ($env:SIGNTOOL_PATH -and (Test-Path -LiteralPath $env:SIGNTOOL_PATH)) {
        return $env:SIGNTOOL_PATH
    }
    $cmd = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    $kitsRoot = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin'
    if (Test-Path -LiteralPath $kitsRoot) {
        $found = Get-ChildItem -Path $kitsRoot -Filter signtool.exe -Recurse -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match '\\x64\\signtool\.exe$' } |
            Sort-Object FullName -Descending |
            Select-Object -First 1
        if ($found) {
            return $found.FullName
        }
    }
    throw 'signtool.exe não encontrado. Instale o Windows SDK ou defina SIGNTOOL_PATH.'
}

function Invoke-SignTarget {
    param(
        [string]$SignTool,
        [string]$FilePath
    )

    $timestampUrl = if ($env:SIGN_TIMESTAMP_URL) { $env:SIGN_TIMESTAMP_URL } else { 'http://timestamp.acs.microsoft.com' }
    $signArgs = @('sign', '/v', '/fd', 'SHA256', '/tr', $timestampUrl, '/td', 'SHA256')

    if ($env:SIGN_DLIB_PATH -and $env:SIGN_METADATA_PATH) {
        if (-not (Test-Path -LiteralPath $env:SIGN_DLIB_PATH)) {
            throw "SIGN_DLIB_PATH não encontrado: $($env:SIGN_DLIB_PATH)"
        }
        if (-not (Test-Path -LiteralPath $env:SIGN_METADATA_PATH)) {
            throw "SIGN_METADATA_PATH não encontrado: $($env:SIGN_METADATA_PATH)"
        }
        $signArgs += @('/dlib', $env:SIGN_DLIB_PATH, '/dmdf', $env:SIGN_METADATA_PATH)
    } elseif ($env:SIGN_PFX) {
        if (-not (Test-Path -LiteralPath $env:SIGN_PFX)) {
            throw "SIGN_PFX não encontrado: $($env:SIGN_PFX)"
        }
        $signArgs += @('/f', $env:SIGN_PFX)
        if ($env:SIGN_PFX_PASSWORD) {
            $signArgs += @('/p', $env:SIGN_PFX_PASSWORD)
        }
    } else {
        throw 'Configure SIGN_DLIB_PATH + SIGN_METADATA_PATH (Microsoft Artifact Signing) ou SIGN_PFX.'
    }

    $signArgs += $FilePath

    & $SignTool @signArgs
    if ($LASTEXITCODE -ne 0) {
        throw "signtool.exe falhou (exit $LASTEXITCODE) ao assinar: $FilePath"
    }

    if ($Verify) {
        $sig = Get-AuthenticodeSignature -LiteralPath $FilePath
        if ($sig.Status -ne 'Valid') {
            throw "Assinatura inválida em ${FilePath}: Status=$($sig.Status) ($($sig.StatusMessage))"
        }
    }
}

$resolved = (Resolve-Path -LiteralPath $Path).Path
$signTool = Find-SignTool

if (Test-Path -LiteralPath $resolved -PathType Container) {
    $extensions = @('.exe', '.dll', '.pyd')
    $files = Get-ChildItem -LiteralPath $resolved -Recurse -File |
        Where-Object { $extensions -contains $_.Extension.ToLowerInvariant() }
    $signedCount = 0
    foreach ($file in $files) {
        if ($UnsignedOnly) {
            $existing = Get-AuthenticodeSignature -LiteralPath $file.FullName
            if ($existing.Status -eq 'Valid') {
                continue
            }
        }
        Write-Host "Assinando: $($file.FullName)"
        Invoke-SignTarget -SignTool $signTool -FilePath $file.FullName
        $signedCount++
    }
    Write-Host "Total de binários assinados na pasta: $signedCount"
} else {
    if ($UnsignedOnly) {
        $existing = Get-AuthenticodeSignature -LiteralPath $resolved
        if ($existing.Status -eq 'Valid') {
            Write-Host "Já possui assinatura válida (ignorado): $resolved"
            exit 0
        }
    }
    Invoke-SignTarget -SignTool $signTool -FilePath $resolved
}
