[CmdletBinding()]
param(
    [switch]$ForceRebuild
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$ComposeFile = Join-Path $ProjectRoot 'infrastructure\docker-compose.yml'
$EnvFile = Join-Path $ProjectRoot '.env'
$ProjectName = 'microstar-store'
$StoreUrl = 'http://127.0.0.1:3000/'
$ComposeBase = @('compose', '--project-directory', $ProjectRoot, '-f', $ComposeFile, '-p', $ProjectName)
$script:TranscriptStarted = $false

function Write-Step([string]$Message) { Write-Host "`n[ MICROSTAR ] $Message" -ForegroundColor Cyan }
function Write-Ok([string]$Message) { Write-Host "[ OK ] $Message" -ForegroundColor Green }
function Stop-StartupTranscript {
    if ($script:TranscriptStarted) {
        try { Stop-Transcript | Out-Null } catch { }
        $script:TranscriptStarted = $false
    }
}

# Docker writes normal diagnostics to STDERR for some expected checks (for example,
# image inspect when an image is absent). Windows PowerShell can turn native STDERR
# into terminating errors when ErrorActionPreference is Stop. Temporarily use Continue,
# merge the streams, and determine success from Docker's actual exit code instead.
function Invoke-Docker {
    param(
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [switch]$AllowFailure,
        [switch]$Quiet
    )

    $previousPreference = $ErrorActionPreference
    $commandOutput = @()
    $exitCode = 0
    try {
        $ErrorActionPreference = 'Continue'
        if ($Quiet) {
            $commandOutput = @(& docker @Arguments 2>&1)
            $exitCode = $LASTEXITCODE
        }
        else {
            & docker @Arguments 2>&1 | ForEach-Object { Write-Host ([string]$_) }
            $exitCode = $LASTEXITCODE
        }
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }

    if ($null -eq $exitCode) { $exitCode = 0 }
    if ($exitCode -ne 0 -and -not $AllowFailure) {
        $details = ''
        if ($Quiet -and $commandOutput.Count -gt 0) {
            $details = ' Details: ' + (($commandOutput | ForEach-Object { [string]$_ }) -join ' ')
        }
        throw "Docker command failed (exit $exitCode): docker $($Arguments -join ' ').$details"
    }
    return [int]$exitCode
}

function Invoke-Compose {
    param([Parameter(Mandatory = $true)][string[]]$Arguments, [switch]$AllowFailure, [switch]$Quiet)
    $dockerArgs = $ComposeBase + $Arguments
    return Invoke-Docker -Arguments $dockerArgs -AllowFailure:$AllowFailure -Quiet:$Quiet
}

function Test-DockerImage([string]$Image) {
    # --format returns a simple image ID when present. The expected non-zero exit for
    # a missing image is handled quietly and never aborts the startup script.
    $code = Invoke-Docker -Arguments @('image', 'inspect', '--format', '{{.Id}}', $Image) -AllowFailure -Quiet
    return ($code -eq 0)
}

function Ensure-DockerImage([string]$Label, [string]$Image) {
    Write-Step "Checking $Label image ($Image)..."
    if (Test-DockerImage $Image) {
        Write-Ok "Image is available: $Image"
        return
    }
    Write-Host "Image $Image is not cached locally; downloading it now..." -ForegroundColor Yellow
    Invoke-Docker -Arguments @('pull', $Image) | Out-Null
    if (-not (Test-DockerImage $Image)) { throw "Docker reported a successful pull, but image $Image is still unavailable." }
    Write-Ok "Image downloaded and verified: $Image"
}

function Get-LatestSourceWriteUtc {
    param([Parameter(Mandatory = $true)][string[]]$RelativePaths)

    $latest = [DateTime]::MinValue
    foreach ($relativePath in $RelativePaths) {
        $fullPath = Join-Path $ProjectRoot $relativePath
        if (-not (Test-Path -LiteralPath $fullPath)) { continue }

        $files = @()
        if (Test-Path -LiteralPath $fullPath -PathType Leaf) {
            $files = @(Get-Item -LiteralPath $fullPath -ErrorAction SilentlyContinue)
        }
        else {
            $files = @(Get-ChildItem -LiteralPath $fullPath -File -Recurse -Force -ErrorAction SilentlyContinue | Where-Object {
                $_.FullName -notmatch '(?i)[\\/](node_modules|\.next|\.git|__pycache__|\.pytest_cache)([\\/]|$)'
            })
        }

        foreach ($file in $files) {
            if ($file.LastWriteTimeUtc -gt $latest) { $latest = $file.LastWriteTimeUtc }
        }
    }
    return $latest
}

function Get-DockerImageCreatedUtc([string]$Image) {
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = @(& docker image inspect --format '{{.Created}}' $Image 2>&1)
        $code = $LASTEXITCODE
    }
    finally { $ErrorActionPreference = $previousPreference }

    if ($code -ne 0 -or $output.Count -eq 0) { return [DateTime]::MinValue }
    $createdText = (($output | ForEach-Object { [string]$_ }) -join '').Trim()
    try {
        return ([DateTimeOffset]::Parse($createdText, [Globalization.CultureInfo]::InvariantCulture)).UtcDateTime
    }
    catch { return [DateTime]::MinValue }
}

function Test-ImageNeedsBuild {
    param(
        [Parameter(Mandatory = $true)][string]$Image,
        [Parameter(Mandatory = $true)][string[]]$SourcePaths
    )

    $created = Get-DockerImageCreatedUtc $Image
    if ($created -eq [DateTime]::MinValue) { return $true }
    $latestSource = Get-LatestSourceWriteUtc -RelativePaths $SourcePaths
    if ($latestSource -eq [DateTime]::MinValue) { return $false }

    # Ignore tiny filesystem timestamp differences introduced by ZIP extraction.
    return ($latestSource -gt $created.AddSeconds(3))
}

function New-RandomHex([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($buffer) } finally { $rng.Dispose() }
    return ([BitConverter]::ToString($buffer)).Replace('-', '').ToLowerInvariant()
}

function New-FernetKey {
    $buffer = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($buffer) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($buffer).Replace('+', '-').Replace('/', '_')
}

function Read-EnvFile {
    $values = @{}
    if (Test-Path -LiteralPath $EnvFile) {
        foreach ($line in Get-Content -LiteralPath $EnvFile -Encoding UTF8) {
            if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$') {
                $key = $matches[1]
                $value = $matches[2].Trim()
                if (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'"))) {
                    $value = $value.Substring(1, $value.Length - 2)
                }
                $values[$key] = $value
            }
        }
    }
    return $values
}

function Save-EnvFile($Values) {
    $preferred = @('APP_ENV','SESSION_SECRET','MFA_ENCRYPTION_KEY','LOCK_ADMIN_MFA','POSTGRES_DB','POSTGRES_USER','POSTGRES_PASSWORD','POSTGRES_APP_USER','POSTGRES_APP_PASSWORD','POSTGRES_MIGRATION_USER','POSTGRES_MIGRATION_PASSWORD','DATABASE_URL','MIGRATION_DATABASE_URL','REDIS_PASSWORD','REDIS_URL','TRUSTED_PROXY_CIDRS','DB_POOL_SIZE','DB_MAX_OVERFLOW','DB_POOL_TIMEOUT','DB_STATEMENT_TIMEOUT_MS','MEDIA_DIR','MAX_UPLOAD_MB','FRONTEND_ORIGIN','STORE_NAME','STORE_PHONE','STORE_EMAIL','STORE_ADDRESS','STORE_MAP_URL','STORE_FACEBOOK_URL','STORE_WHATSAPP_URL','SITE_DOMAIN')
    $lines = @()
    foreach ($key in $preferred) {
        if ($Values.ContainsKey($key)) { $lines += "$key=$($Values[$key])" }
    }
    foreach ($key in ($Values.Keys | Where-Object { $_ -notin $preferred } | Sort-Object)) {
        $lines += "$key=$($Values[$key])"
    }
    $encoding = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($EnvFile, (($lines -join "`r`n") + "`r`n"), $encoding)
}

try {
    # Keep a local diagnostic log so a future startup failure can be diagnosed
    # without asking the user to reconstruct the console output.
    try {
        $logDirectory = Join-Path $ProjectRoot 'logs'
        New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
        Start-Transcript -Path (Join-Path $logDirectory 'startup.log') -Append -Force | Out-Null
        $script:TranscriptStarted = $true
    }
    catch {
        Write-Host "[WARNING] Could not start startup log: $($_.Exception.Message)" -ForegroundColor Yellow
    }

    Write-Step 'Checking Docker prerequisites...'
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker CLI was not found. Install Docker Desktop and make sure docker.exe is available in PATH.'
    }
    Invoke-Docker -Arguments @('compose', 'version') | Out-Null
    if (-not (Test-Path -LiteralPath $ComposeFile)) { throw "Docker Compose file was not found: $ComposeFile" }

    Write-Step 'Preparing local environment configuration...'
    $envValues = Read-EnvFile
    if (-not $envValues.ContainsKey('APP_ENV')) { $envValues['APP_ENV'] = 'development' }
    if (-not $envValues.ContainsKey('SESSION_SECRET') -or $envValues['SESSION_SECRET'].Length -lt 32 -or $envValues['SESSION_SECRET'] -match '(?i)replace|change|example|dev-only') {
        $envValues['SESSION_SECRET'] = New-RandomHex 48
    }
    if (-not $envValues.ContainsKey('POSTGRES_DB') -or [string]::IsNullOrWhiteSpace($envValues['POSTGRES_DB'])) { $envValues['POSTGRES_DB'] = 'microstar' }
    if (-not $envValues.ContainsKey('POSTGRES_USER') -or [string]::IsNullOrWhiteSpace($envValues['POSTGRES_USER'])) { $envValues['POSTGRES_USER'] = 'microstar' }
    if (-not $envValues.ContainsKey('POSTGRES_PASSWORD') -or [string]::IsNullOrWhiteSpace($envValues['POSTGRES_PASSWORD']) -or $envValues['POSTGRES_PASSWORD'] -match '(?i)replace|change|example|placeholder') {
        $envValues['POSTGRES_PASSWORD'] = New-RandomHex 24
    }
    if (-not $envValues.ContainsKey('POSTGRES_APP_USER') -or [string]::IsNullOrWhiteSpace($envValues['POSTGRES_APP_USER'])) { $envValues['POSTGRES_APP_USER'] = 'microstar_app' }
    if (-not $envValues.ContainsKey('POSTGRES_APP_PASSWORD') -or [string]::IsNullOrWhiteSpace($envValues['POSTGRES_APP_PASSWORD']) -or $envValues['POSTGRES_APP_PASSWORD'] -match '(?i)replace|change|example|placeholder') {
        $envValues['POSTGRES_APP_PASSWORD'] = New-RandomHex 24
    }
    if (-not $envValues.ContainsKey('POSTGRES_MIGRATION_USER') -or [string]::IsNullOrWhiteSpace($envValues['POSTGRES_MIGRATION_USER'])) { $envValues['POSTGRES_MIGRATION_USER'] = 'microstar_migrator' }
    if (-not $envValues.ContainsKey('POSTGRES_MIGRATION_PASSWORD') -or [string]::IsNullOrWhiteSpace($envValues['POSTGRES_MIGRATION_PASSWORD']) -or $envValues['POSTGRES_MIGRATION_PASSWORD'] -match '(?i)replace|change|example|placeholder') {
        $envValues['POSTGRES_MIGRATION_PASSWORD'] = New-RandomHex 24
    }
    if (-not $envValues.ContainsKey('REDIS_PASSWORD') -or [string]::IsNullOrWhiteSpace($envValues['REDIS_PASSWORD']) -or $envValues['REDIS_PASSWORD'] -match '(?i)replace|change|example|placeholder') {
        $envValues['REDIS_PASSWORD'] = New-RandomHex 32
    }
    if (-not $envValues.ContainsKey('MFA_ENCRYPTION_KEY') -or [string]::IsNullOrWhiteSpace($envValues['MFA_ENCRYPTION_KEY']) -or $envValues['MFA_ENCRYPTION_KEY'] -match '(?i)replace|change|example|placeholder') {
        $envValues['MFA_ENCRYPTION_KEY'] = New-FernetKey
    }
    if (-not $envValues.ContainsKey('LOCK_ADMIN_MFA')) {
        $envValues['LOCK_ADMIN_MFA'] = 'false'
    }
    if (-not $envValues.ContainsKey('TRUSTED_PROXY_CIDRS')) { $envValues['TRUSTED_PROXY_CIDRS'] = '172.16.0.0/12,127.0.0.1/32,::1/128' }
    if (-not $envValues.ContainsKey('DB_POOL_SIZE')) { $envValues['DB_POOL_SIZE'] = '5' }
    if (-not $envValues.ContainsKey('DB_MAX_OVERFLOW')) { $envValues['DB_MAX_OVERFLOW'] = '10' }
    if (-not $envValues.ContainsKey('DB_POOL_TIMEOUT')) { $envValues['DB_POOL_TIMEOUT'] = '30' }
    if (-not $envValues.ContainsKey('DB_STATEMENT_TIMEOUT_MS')) { $envValues['DB_STATEMENT_TIMEOUT_MS'] = '15000' }
    if (-not $envValues.ContainsKey('MEDIA_DIR')) { $envValues['MEDIA_DIR'] = '/app/media' }
    if (-not $envValues.ContainsKey('MAX_UPLOAD_MB')) { $envValues['MAX_UPLOAD_MB'] = '5' }
    if (-not $envValues.ContainsKey('FRONTEND_ORIGIN')) { $envValues['FRONTEND_ORIGIN'] = $StoreUrl.TrimEnd('/') }
    if (-not $envValues.ContainsKey('STORE_NAME')) { $envValues['STORE_NAME'] = 'MICROSTAR INFORMATIQUE' }
    if (-not $envValues.ContainsKey('STORE_PHONE')) { $envValues['STORE_PHONE'] = '0798943931' }
    if (-not $envValues.ContainsKey('STORE_EMAIL')) { $envValues['STORE_EMAIL'] = 'microstar14@yahoo.fr' }
    if (-not $envValues.ContainsKey('STORE_ADDRESS')) { $envValues['STORE_ADDRESS'] = 'Route de Sougueur, Hôtel Bouazza, Tiaret, Algérie' }
    if (-not $envValues.ContainsKey('STORE_MAP_URL')) { $envValues['STORE_MAP_URL'] = 'https://maps.app.goo.gl/oznHtwtzVtQjqjHZA' }
    if (-not $envValues.ContainsKey('STORE_FACEBOOK_URL')) { $envValues['STORE_FACEBOOK_URL'] = 'https://www.facebook.com/share/19ySr3FoAJ/' }
    if (-not $envValues.ContainsKey('STORE_WHATSAPP_URL')) { $envValues['STORE_WHATSAPP_URL'] = 'https://wa.me/213798943931' }
    # Remove retired settings that are no longer used by the application.
    $envValues.Remove('PUBLIC_BASE_URL') | Out-Null
    $envValues.Remove('STORE_WEBSITE_URL') | Out-Null

    # Rebuild only the internal Docker URL from the preserved credentials. Both the
    # username and password are URI-escaped so reserved characters cannot break it.
    $encodedPassword = [System.Uri]::EscapeDataString([string]$envValues['POSTGRES_APP_PASSWORD'])
    $encodedUser = [System.Uri]::EscapeDataString([string]$envValues['POSTGRES_APP_USER'])
    $encodedMigrationPassword = [System.Uri]::EscapeDataString([string]$envValues['POSTGRES_MIGRATION_PASSWORD'])
    $encodedMigrationUser = [System.Uri]::EscapeDataString([string]$envValues['POSTGRES_MIGRATION_USER'])
    $encodedDatabase = [System.Uri]::EscapeDataString([string]$envValues['POSTGRES_DB'])
    $dbUser = [string]$envValues['POSTGRES_USER']
    $dbName = [string]$envValues['POSTGRES_DB']
    $envValues['DATABASE_URL'] = "postgresql+psycopg://${encodedUser}:${encodedPassword}@db:5432/${encodedDatabase}"
    $envValues['MIGRATION_DATABASE_URL'] = "postgresql+psycopg://${encodedMigrationUser}:${encodedMigrationPassword}@db:5432/${encodedDatabase}"
    $redisPassword = [System.Uri]::EscapeDataString([string]$envValues['REDIS_PASSWORD'])
    $envValues['REDIS_URL'] = "redis://:${redisPassword}@redis:6379/0"
    Save-EnvFile $envValues
    Write-Ok 'The .env file is ready. Existing store settings and database credentials were preserved.'

    Write-Step 'Starting Docker Desktop if the engine is not running...'
    $engineReady = ((Invoke-Docker -Arguments @('info') -AllowFailure -Quiet) -eq 0)
    if (-not $engineReady) {
        $desktopPaths = @()
        if ($env:ProgramFiles) { $desktopPaths += (Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe') }
        if ($env:LOCALAPPDATA) { $desktopPaths += (Join-Path $env:LOCALAPPDATA 'Programs\Docker\Docker\Docker Desktop.exe') }
        if ($env:ProgramW6432) { $desktopPaths += (Join-Path $env:ProgramW6432 'Docker\Docker\Docker Desktop.exe') }
        $desktopExe = $desktopPaths | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if (-not $desktopExe) { throw 'Docker Desktop is not running and its executable could not be found. Start Docker Desktop manually, then run MICROSTAR again.' }
        Write-Host 'Launching Docker Desktop...' -ForegroundColor Yellow
        Start-Process -FilePath $desktopExe | Out-Null
        for ($i = 1; $i -le 90; $i++) {
            Start-Sleep -Seconds 2
            if ((Invoke-Docker -Arguments @('info') -AllowFailure -Quiet) -eq 0) { $engineReady = $true; break }
            if ($i % 5 -eq 0) { Write-Host "Waiting for Docker engine... ($($i * 2)s)" -ForegroundColor Yellow }
        }
    }
    if (-not $engineReady) { throw 'Docker engine did not become ready within 180 seconds. Open Docker Desktop and check its status.' }
    Write-Ok 'Docker engine is ready.'

    # Explicitly validate/pull every external image needed by Compose and both
    # Dockerfiles. Missing images are normal and must never stop the launcher.
    $requiredImages = @(
        [pscustomobject]@{ Label = 'PostgreSQL'; Image = 'postgres:17-alpine' },
        [pscustomobject]@{ Label = 'Redis'; Image = 'redis:7-alpine' },
        [pscustomobject]@{ Label = 'Python build'; Image = 'python:3.13-slim-bookworm' },
        [pscustomobject]@{ Label = 'Node.js build'; Image = 'node:22-alpine' }
    )
    foreach ($entry in $requiredImages) { Ensure-DockerImage -Label $entry.Label -Image $entry.Image }

    # These fixed external volume names deliberately reuse the existing store data.
    # No command in this script removes volumes or deletes database contents.
    Write-Step 'Checking persistent Docker volumes...'
    Invoke-Docker -Arguments @('volume', 'create', 'microstar-store_postgres_data') | Out-Null
    Invoke-Docker -Arguments @('volume', 'create', 'microstar-store_microstar_media') | Out-Null
    Write-Ok 'Persistent database and media volumes are available.'

    Write-Step 'Starting PostgreSQL and Redis...'
    Invoke-Compose -Arguments @('up', '-d', 'db', 'redis') | Out-Null

    $dbReady = $false
    for ($i = 1; $i -le 60; $i++) {
        $code = Invoke-Compose -Arguments @('exec', '-T', 'db', 'pg_isready', '-U', $dbUser, '-d', $dbName) -AllowFailure -Quiet
        if ($code -eq 0) { $dbReady = $true; break }
        Start-Sleep -Seconds 2
        if ($i % 5 -eq 0) { Write-Host "Waiting for PostgreSQL... ($($i * 2)s)" -ForegroundColor Yellow }
    }
    if (-not $dbReady) {
        Invoke-Compose -Arguments @('logs', '--tail', '60', 'db') -AllowFailure | Out-Null
        throw 'PostgreSQL did not become ready. The database volume was preserved; inspect the db logs above.'
    }
    Write-Ok 'PostgreSQL is accepting connections.'

    $redisReady = $false
    for ($i = 1; $i -le 30; $i++) {
        $redisCode = Invoke-Compose -Arguments @('exec', '-T', 'redis', 'sh', '-c', 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli ping') -AllowFailure -Quiet
        if ($redisCode -eq 0) { $redisReady = $true; break }
        Start-Sleep -Seconds 2
    }
    if (-not $redisReady) { throw 'Redis did not become ready. Inspect: docker compose logs redis' }
    Write-Ok 'Redis is ready.'

    Write-Step 'Synchronizing the PostgreSQL bootstrap password...'
    $syncCode = Invoke-Compose -Arguments @('exec', '-T', 'db', 'psql', '-U', $dbUser, '-d', $dbName, '-v', 'ON_ERROR_STOP=1', '-f', '/scripts/sync-bootstrap-password.sql') -AllowFailure -Quiet
    if ($syncCode -ne 0) { throw 'Could not synchronize the PostgreSQL bootstrap password. Check database role permissions.' }
    Write-Step 'Creating or synchronizing the restricted PostgreSQL application role...'
    Invoke-Compose -Arguments @('run', '--rm', 'db-init') | Out-Null
    Write-Ok 'Restricted runtime and migration database roles are ready; the API role has no schema ownership or DDL privileges.'

    # Build only when an image is missing or one of its own source files changed.
    # This is the biggest startup-time saving on repeat launches. Pass -ForceRebuild
    # (or run RUN-MICROSTAR.bat --rebuild) to rebuild both services explicitly.
    $backendNeedsBuild = $ForceRebuild -or (Test-ImageNeedsBuild -Image 'microstar-backend:local' -SourcePaths @('backend', 'database', 'infrastructure\Dockerfile.backend', '.dockerignore'))
    if ($backendNeedsBuild) {
        Write-Step 'Building FastAPI backend image...'
        Invoke-Compose -Arguments @('build', 'backend') | Out-Null
        Write-Ok 'Backend image built successfully.'
    }
    else {
        Write-Ok 'Backend image is up to date; skipping the build.'
    }

    $frontendNeedsBuild = $ForceRebuild -or (Test-ImageNeedsBuild -Image 'microstar-frontend:local' -SourcePaths @('frontend', 'infrastructure\Dockerfile.frontend', '.dockerignore'))
    if ($frontendNeedsBuild) {
        Write-Step 'Building Next.js frontend image...'
        Invoke-Compose -Arguments @('build', 'frontend') | Out-Null
        Write-Ok 'Frontend image built successfully.'
    }
    else {
        Write-Ok 'Frontend image is up to date; skipping the build.'
    }

    Write-Step 'Starting FastAPI and Next.js services...'
    Invoke-Compose -Arguments @('up', '-d', '--no-build', 'backend', 'frontend') | Out-Null

    Write-Step 'Waiting for the storefront and API to become healthy...'
    $ready = $false
    for ($i = 1; $i -le 180; $i++) {
        try {
            $response = Invoke-WebRequest -Uri $StoreUrl -UseBasicParsing -TimeoutSec 4
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) { $ready = $true; break }
        }
        catch { }
        if ($i % 15 -eq 0) {
            Write-Host "Still starting MICROSTAR... ($($i)s elapsed)" -ForegroundColor Yellow
            if ($i -eq 60 -or $i -eq 120) {
                Write-Host 'Recent application logs:' -ForegroundColor Yellow
                Invoke-Compose -Arguments @('logs', '--tail', '35', 'db-migrate', 'backend', 'frontend') -AllowFailure | Out-Null
            }
        }
        Start-Sleep -Seconds 1
    }

    if (-not $ready) {
        Write-Host "`n--- Recent container logs ---" -ForegroundColor Red
        Invoke-Compose -Arguments @('logs', '--tail', '100', 'db-migrate', 'frontend', 'backend', 'db', 'redis') -AllowFailure | Out-Null
        throw 'MICROSTAR did not pass its HTTP startup check within 180 seconds. Review the logs above and logs\startup.log.'
    }

    Write-Ok 'MICROSTAR is ready.'
    Write-Host "`nStorefront: $StoreUrl" -ForegroundColor Green
    Write-Host 'Admin:      http://127.0.0.1:3000/admin/login' -ForegroundColor Green
    Write-Host 'API docs:   http://127.0.0.1:3000/api/docs' -ForegroundColor Green
    try {
        Start-Process -FilePath $StoreUrl | Out-Null
        Write-Ok 'Your default browser has been opened automatically.'
    }
    catch {
        Write-Host "[WARNING] The store is running, but the browser could not be opened automatically: $($_.Exception.Message)" -ForegroundColor Yellow
    }
    Stop-StartupTranscript
    exit 0
}
catch {
    Write-Host "`n[ STARTUP FAILED ] $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Your database and media volumes were not deleted. Do not run docker compose down -v.' -ForegroundColor Yellow
    if ($script:TranscriptStarted) { Write-Host 'Diagnostic log: logs\startup.log' -ForegroundColor Yellow }
    Stop-StartupTranscript
    exit 1
}
