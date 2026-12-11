[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$BackupDir = Join-Path $ProjectRoot 'backups'
$EnvFile = Join-Path $ProjectRoot '.env'
$ComposeFile = Join-Path $ProjectRoot 'infrastructure\docker-compose.yml'
$Stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$DbPlain = Join-Path $BackupDir ".microstar-$Stamp.dump.tmp"
$MediaPlain = Join-Path $BackupDir ".microstar-media-$Stamp.tar.gz.tmp"
$DbEncrypted = Join-Path $BackupDir "microstar-$Stamp.dump.age"
$MediaEncrypted = Join-Path $BackupDir "microstar-media-$Stamp.tar.gz.age"

if (-not (Test-Path -LiteralPath $EnvFile)) { throw '.env not found. Start MICROSTAR once to create it.' }
$EnvValues = @{}
foreach ($Line in Get-Content -LiteralPath $EnvFile -Encoding UTF8) {
    if ($Line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') { $EnvValues[$matches[1]] = $matches[2].Trim().Trim('"').Trim("'") }
}
$Recipient = [string]$EnvValues['BACKUP_AGE_RECIPIENT']
if ([string]::IsNullOrWhiteSpace($Recipient) -or $Recipient -notmatch '^age1[0-9a-z]+$') {
    throw 'Set BACKUP_AGE_RECIPIENT in .env to an age public key (age1...).'
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker CLI was not found.' }
if (-not (Get-Command age -ErrorAction SilentlyContinue)) { throw 'age was not found. Install age before creating encrypted backups.' }
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$Common = @('--project-directory', $ProjectRoot, '--env-file', $EnvFile, '-f', $ComposeFile, '-p', 'microstar-store')
try {
    $Docker = (Get-Command docker).Source
    $DbArgs = @('compose') + $Common + @('exec', '-T', 'db', 'sh', '-c', 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"')
    $DbLine = (($DbArgs | ForEach-Object { '"' + ([string]$_).Replace('"','\"') + '"' }) -join ' ')
    $Process = Start-Process -FilePath $Docker -ArgumentList $DbLine -NoNewWindow -Wait -PassThru -RedirectStandardOutput $DbPlain
    if ($Process.ExitCode -ne 0 -or -not (Test-Path $DbPlain) -or (Get-Item $DbPlain).Length -eq 0) { throw 'PostgreSQL dump failed or was empty.' }

    $MediaArgs = @('run', '--rm', '--network', 'none', '--read-only', '-v', 'microstar-store_microstar_media:/data:ro', 'alpine:3.21', 'tar', '-czf', '-', '-C', '/data', '.')
    $MediaLine = (($MediaArgs | ForEach-Object { '"' + ([string]$_).Replace('"','\"') + '"' }) -join ' ')
    $Process = Start-Process -FilePath $Docker -ArgumentList $MediaLine -NoNewWindow -Wait -PassThru -RedirectStandardOutput $MediaPlain
    if ($Process.ExitCode -ne 0 -or -not (Test-Path $MediaPlain) -or (Get-Item $MediaPlain).Length -eq 0) { throw 'Media archive failed or was empty.' }

    & age -r $Recipient -o $DbEncrypted $DbPlain
    if ($LASTEXITCODE -ne 0) { throw 'Could not encrypt PostgreSQL backup.' }
    & age -r $Recipient -o $MediaEncrypted $MediaPlain
    if ($LASTEXITCODE -ne 0) { throw 'Could not encrypt media backup.' }
    Write-Host "Encrypted database backup: $DbEncrypted" -ForegroundColor Green
    Write-Host "Encrypted media backup:    $MediaEncrypted" -ForegroundColor Green
}
finally {
    Remove-Item -LiteralPath $DbPlain, $MediaPlain -Force -ErrorAction SilentlyContinue
}
