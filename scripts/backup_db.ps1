<#
.SYNOPSIS
    Automated database backup routine (Windows PowerShell) for PostgreSQL Docker or local SQLite DB.
#>
param(
    [string]$BackupDir = ".\backups",
    [int]$RetentionDays = 14
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$Timestamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")

$DockerAvailable = Get-Command docker -ErrorAction SilentlyContinue
$PostgresRunning = $false
if ($DockerAvailable) {
    $Containers = docker ps --format "{{.Names}}" 2>$null
    if ($Containers -contains "monitor_postgres") {
        $PostgresRunning = $true
    }
}

if ($PostgresRunning) {
    $PgUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "postgres" }
    $PgDb = if ($env:POSTGRES_DB) { $env:POSTGRES_DB } else { "server_monitor_db" }
    $OutFile = Join-Path $BackupDir "postgres_backup_$Timestamp.sql"
    Write-Host "Backing up PostgreSQL container 'monitor_postgres' -> $OutFile"
    docker exec monitor_postgres pg_dump -U $PgUser $PgDb | Out-File -FilePath $OutFile -Encoding utf8
}
elseif (Test-Path ".\server_monitor_dev.db") {
    $OutFile = Join-Path $BackupDir "sqlite_backup_$Timestamp.db"
    Write-Host "Backing up local SQLite database -> $OutFile"
    Copy-Item ".\server_monitor_dev.db" $OutFile
}
else {
    throw "No running monitor_postgres container or local server_monitor_dev.db found."
}

$Cutoff = (Get-Date).AddDays(-$RetentionDays)
Get-ChildItem -Path $BackupDir -File | Where-Object { $_.LastWriteTime -lt $Cutoff } | Remove-Item -Force
Write-Host "Backup completed successfully."
