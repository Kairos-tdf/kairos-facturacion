param([string]$DumpPath)
$ErrorActionPreference = 'Stop'
$workspace = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $workspace
try {
    $backupRoot = [System.IO.Path]::GetFullPath((Join-Path $workspace 'backups'))
    if (-not $DumpPath) {
        $name = (Get-Content -LiteralPath (Join-Path $backupRoot 'last-success.txt') -Raw).Trim()
        $DumpPath = Join-Path $backupRoot $name
    }
    $resolvedDump = [System.IO.Path]::GetFullPath($DumpPath)
    if (-not $resolvedDump.StartsWith($backupRoot + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase) -or [System.IO.Path]::GetExtension($resolvedDump) -ne '.dump') {
        throw 'El dump debe estar dentro de la carpeta backups del proyecto.'
    }
    if (-not (Test-Path -LiteralPath $resolvedDump -PathType Leaf)) { throw 'No existe el dump.' }
    $verifyDb = 'kairos_restorecheck_' + [guid]::NewGuid().ToString('N')
    & docker compose cp $resolvedDump "db:/tmp/${verifyDb}.dump"
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo copiar el dump al contenedor.' }
    & docker compose exec -T -e "VERIFY_DATABASE=$verifyDb" db sh /ops/verify-restore.sh "/tmp/${verifyDb}.dump"
    if ($LASTEXITCODE -ne 0) { throw 'La restauración de prueba falló.' }
    ('Verificada: ' + (Get-Date -Format o) + [Environment]::NewLine + [System.IO.Path]::GetFileName($resolvedDump)) | Set-Content -LiteralPath (Join-Path $backupRoot 'restore-check-last.txt')
} finally { Pop-Location }
