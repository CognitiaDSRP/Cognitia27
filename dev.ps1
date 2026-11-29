# Catalyst Local Dev Helper Scripts
# Run from the project root: d:\Projects\Catalyst

# =============================================================================
# Start local environment (run once per dev session)
# =============================================================================
function Start-CatalystLocal {
    Write-Host "Starting Supabase local stack..." -ForegroundColor Cyan
    supabase start
    Write-Host ""
    Write-Host "Starting FastAPI backend (local profile)..." -ForegroundColor Cyan
    docker compose --profile local up --build -d
    Write-Host ""
    Write-Host "Local environment is up:" -ForegroundColor Green
    Write-Host "  FastAPI Swagger:   http://localhost:8000/docs"
    Write-Host "  Supabase Studio:   http://localhost:54323"
    Write-Host "  Supabase API:      http://localhost:54321"
    Write-Host "  Supabase Postgres: localhost:54322  (user: postgres, pass: postgres)"
}

# =============================================================================
# Stop local environment
# =============================================================================
function Stop-CatalystLocal {
    Write-Host "Stopping FastAPI backend..." -ForegroundColor Cyan
    docker compose --profile local down
    Write-Host "Stopping Supabase local stack..." -ForegroundColor Cyan
    supabase stop
    Write-Host "Done." -ForegroundColor Green
}

# =============================================================================
# Run Alembic migrations against LOCAL Supabase postgres
# (runs on HOST, not inside Docker — requires Python venv or global install)
# =============================================================================
function Invoke-LocalMigrations {
    Write-Host "Running Alembic migrations against LOCAL Supabase..." -ForegroundColor Cyan
    $env:DATABASE_URL = "postgresql+psycopg://postgres:postgres@127.0.0.1:54322/postgres"
    $env:SUPABASE_URL = "http://127.0.0.1:54321"
    $env:SUPABASE_JWT_SECRET = "super-secret-jwt-token-with-at-least-32-characters-long"
    Push-Location backend
    alembic upgrade head
    Pop-Location
    Write-Host "Migrations complete." -ForegroundColor Green
}

# =============================================================================
# Run Alembic migrations against HOSTED Supabase postgres
# WARNING: This touches production. Requires .env.supabase to be fully filled in.
# =============================================================================
function Invoke-HostedMigrations {
    Write-Host "WARNING: This will run migrations against HOSTED Supabase!" -ForegroundColor Red
    $confirm = Read-Host "Type 'yes' to continue"
    if ($confirm -ne "yes") { Write-Host "Aborted."; return }
    # Load from .env.supabase
    Get-Content backend\.env.supabase | Where-Object { $_ -match '^\s*[^#]' } | ForEach-Object {
        $parts = $_ -split '=', 2
        if ($parts.Count -eq 2) { [System.Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim()) }
    }
    Push-Location backend
    alembic upgrade head
    Pop-Location
}

# =============================================================================
# Check Alembic migration state against local Supabase
# =============================================================================
function Get-MigrationStatus {
    $env:DATABASE_URL = "postgresql+psycopg://postgres:postgres@127.0.0.1:54322/postgres"
    $env:SUPABASE_URL = "http://127.0.0.1:54321"
    $env:SUPABASE_JWT_SECRET = "super-secret-jwt-token-with-at-least-32-characters-long"
    Push-Location backend
    alembic current
    alembic heads
    Pop-Location
}

# =============================================================================
# Create a local test user via the Supabase local Admin API
# =============================================================================
function New-LocalTestUser {
    param(
        [string]$Email = "test@example.com",
        [string]$Password = "TestPassword123!"
    )
    Write-Host "Creating test user: $Email" -ForegroundColor Cyan
    $body = @{
        email = $Email
        password = $Password
        email_confirm = $true
    } | ConvertTo-Json
    $response = Invoke-RestMethod `
        -Uri "http://127.0.0.1:54321/auth/v1/admin/users" `
        -Method POST `
        -Headers @{ "apikey" = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZS1kZW1vIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImV4cCI6MTk4MzgxMjk5Nn0.EGIM96RAZx35lJzdJsyH-qQwv8Hj04zWl196z2-SBc0"; "Content-Type" = "application/json"; "Authorization" = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZS1kZW1vIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImV4cCI6MTk4MzgxMjk5Nn0.EGIM96RAZx35lJzdJsyH-qQwv8Hj04zWl196z2-SBc0" } `
        -Body $body
    Write-Host "User created: $($response.id)" -ForegroundColor Green
}

# =============================================================================
# Get an access token for a local test user
# =============================================================================
function Get-LocalAccessToken {
    param(
        [string]$Email = "test@example.com",
        [string]$Password = "TestPassword123!"
    )
    $body = @{ email = $Email; password = $Password } | ConvertTo-Json
    $response = Invoke-RestMethod `
        -Uri "http://127.0.0.1:54321/auth/v1/token?grant_type=password" `
        -Method POST `
        -Headers @{ "apikey" = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZS1kZW1vIiwicm9sZSI6ImFub24iLCJleHAiOjE5ODM4MTI5OTZ9.CRFA0NiK7W9fDQAanRwnnq851eDejqAfNzgTtjsuNd8"; "Content-Type" = "application/json" } `
        -Body $body
    Write-Host "Access token (copy this for Authorization header):" -ForegroundColor Green
    Write-Host $response.access_token
    return $response.access_token
}

Write-Host "Catalyst local dev helpers loaded." -ForegroundColor Green
Write-Host "Commands: Start-CatalystLocal, Stop-CatalystLocal, Invoke-LocalMigrations, Get-MigrationStatus, New-LocalTestUser, Get-LocalAccessToken"
