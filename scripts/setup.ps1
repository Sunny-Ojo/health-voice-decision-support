<#
.SYNOPSIS
    One-time interactive Docker bootstrap for Health Worker Voice Decision Support.
.DESCRIPTION
    Checks Docker/Compose availability, collects API keys securely without overwriting
    existing secrets, validates port availability with automatic fallback suggestions,
    generates .env files, and builds/starts the stack with persistent guideline storage.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$BackendEnvPath = Join-Path $RepoRoot "backend\.env"
$BackendExamplePath = Join-Path $RepoRoot "backend\.env.example"
$FrontendEnvPath = Join-Path $RepoRoot "frontend\.env.local"
$RootEnvPath = Join-Path $RepoRoot ".env"

function Write-Header([string]$Text) {
    Write-Host ""
    Write-Host "=== $Text ===" -ForegroundColor Cyan
}

function Read-SecretPlain([string]$Prompt) {
    $secure = Read-Host -Prompt $Prompt -AsSecureString
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        return [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

function Get-EnvMap([string]$Path) {
    $map = [ordered]@{}
    if (-not (Test-Path $Path)) { return $map }
    foreach ($line in (Get-Content $Path)) {
        if ($line -match '^\s*#' -or $line -notmatch '=') { continue }
        $idx = $line.IndexOf('=')
        $key = $line.Substring(0, $idx).Trim()
        $val = $line.Substring($idx + 1).Trim()
        if ($key) { $map[$key] = $val }
    }
    return $map
}

function Test-PortAvailable([int]$Port) {
    try {
        $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Port)
        $listener.Start()
        $listener.Stop()
        return $true
    } catch {
        return $false
    }
}

function Find-NextFreePort([int]$StartPort) {
    $candidate = $StartPort + 1
    while ($candidate -lt 65535) {
        if (Test-PortAvailable $candidate) { return $candidate }
        $candidate++
    }
    return $StartPort + 1
}

function Prompt-Port([string]$Label, [int]$DefaultPort) {
    while ($true) {
        $raw = Read-Host "$Label port [$DefaultPort]"
        $port = if ([string]::IsNullOrWhiteSpace($raw)) { $DefaultPort } else { 0 }
        if ($port -eq 0 -and -not [int]::TryParse($raw, [ref]$port)) {
            Write-Host "Please enter a valid numeric port (1024-65535)." -ForegroundColor Yellow
            continue
        }
        if ($port -lt 1024 -or $port -gt 65535) {
            Write-Host "Please choose a port between 1024 and 65535." -ForegroundColor Yellow
            continue
        }
        if (Test-PortAvailable $port) {
            Write-Host "Port $port is available." -ForegroundColor Green
            return $port
        }
        $suggested = Find-NextFreePort $port
        Write-Host "Port $port is currently in use. Suggested free port: $suggested" -ForegroundColor Yellow
        $DefaultPort = $suggested
    }
}

function Upsert-EnvValue([string]$Path, [string]$Key, [string]$Value) {
    $lines = if (Test-Path $Path) { @(Get-Content $Path) } else { @() }
    $updated = $false
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match "^\s*$([regex]::Escape($Key))=") {
            $lines[$i] = "$Key=$Value"
            $updated = $true
        }
    }
    if (-not $updated) {
        $lines += "$Key=$Value"
    }
    Set-Content -Path $Path -Value $lines -Encoding UTF8
}

# 1. Check Docker & Docker Compose availability
Write-Header "1. Checking Docker & Docker Compose"
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "Docker CLI not found. Install Docker Desktop: https://www.docker.com/products/docker-desktop/" -ForegroundColor Red
    Write-Host "No Docker? Run locally without Docker using Option B in README.md (uv + Node + PostgreSQL)." -ForegroundColor Yellow
    exit 1
}
docker compose version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Compose v2 ('docker compose') is required." -ForegroundColor Red
    exit 1
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker daemon is not running. Please start Docker Desktop and re-run this script." -ForegroundColor Red
    exit 1
}
Write-Host "Docker and Docker Compose are ready." -ForegroundColor Green

# 2. Configure provider & API keys (preserving existing secrets)
Write-Header "2. Provider & API Key Setup (Gemini default — zero-cost local dev)"
if (-not (Test-Path $BackendEnvPath)) {
    Copy-Item $BackendExamplePath $BackendEnvPath
}
$existing = Get-EnvMap $BackendEnvPath

$existingGemini = if ($existing.Contains("GEMINI_API_KEY")) { $existing["GEMINI_API_KEY"] } else { "" }
$hasGeminiSecret = (-not [string]::IsNullOrWhiteSpace($existingGemini)) -and ($existingGemini -ne "your-gemini-api-key-here")

if ($hasGeminiSecret) {
    Write-Host "Existing GEMINI_API_KEY found in backend/.env — keeping it untouched." -ForegroundColor Green
} else {
    Write-Host "Get a free Gemini API key at: https://aistudio.google.com/apikey" -ForegroundColor DarkGray
    $gemKey = Read-SecretPlain "Enter GEMINI_API_KEY (input hidden, leave blank to skip)"
    if (-not [string]::IsNullOrWhiteSpace($gemKey)) {
        Upsert-EnvValue $BackendEnvPath "GEMINI_API_KEY" $gemKey
    }
}

$existingOpenAI = if ($existing.Contains("OPENAI_API_KEY")) { $existing["OPENAI_API_KEY"] } else { "" }
$hasOpenAISecret = -not [string]::IsNullOrWhiteSpace($existingOpenAI)
if ($hasOpenAISecret) {
    Write-Host "Existing OPENAI_API_KEY found in backend/.env — keeping it untouched." -ForegroundColor Green
} else {
    $configureOpenAI = Read-Host "Configure optional OpenAI adapters (GPT / Whisper / TTS)? [y/N]"
    if ($configureOpenAI -match '^(y|yes)$') {
        $oaKey = Read-SecretPlain "Enter OPENAI_API_KEY (input hidden)"
        if (-not [string]::IsNullOrWhiteSpace($oaKey)) {
            Upsert-EnvValue $BackendEnvPath "OPENAI_API_KEY" $oaKey
            $useOpenAIDefault = Read-Host "Switch default LLM/ASR/TTS providers to OpenAI now? [y/N]"
            if ($useOpenAIDefault -match '^(y|yes)$') {
                Upsert-EnvValue $BackendEnvPath "LLM_PROVIDER" "openai"
                Upsert-EnvValue $BackendEnvPath "EMBEDDING_PROVIDER" "openai"
                Upsert-EnvValue $BackendEnvPath "ASR_PROVIDER" "openai"
                Upsert-EnvValue $BackendEnvPath "TTS_PROVIDER" "openai"
            }
        }
    }
}

# 3. Port selection with live availability check
Write-Header "3. Selecting Application & Database Ports"
$frontendPort = Prompt-Port "Frontend PWA" 3000
$backendPort = Prompt-Port "Backend FastAPI" 8000
$postgresPort = Prompt-Port "PostgreSQL DB" 5432

Set-Content -Path $RootEnvPath -Value @(
    "# Generated by scripts/setup.ps1 (Docker Compose port bindings)"
    "FRONTEND_PORT=$frontendPort"
    "BACKEND_PORT=$backendPort"
    "POSTGRES_PORT=$postgresPort"
) -Encoding UTF8

Upsert-EnvValue $BackendEnvPath "DATABASE_URL" "postgresql+psycopg://healthvoice:healthvoice@localhost:$postgresPort/healthvoice"
Upsert-EnvValue $FrontendEnvPath "NEXT_PUBLIC_API_URL" "http://localhost:$backendPort"
Write-Host "Environment files prepared (existing secrets preserved)." -ForegroundColor Green

# 4. Build and start with Docker Compose
Write-Header "4. Building & Starting Containers (with persistent guideline storage)"
Push-Location $RepoRoot
try {
    docker compose up -d --build
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Docker Compose failed to start. Check 'docker compose logs' for details." -ForegroundColor Red
        exit 1
    }
} finally {
    Pop-Location
}

Write-Header "Ready!"
Write-Host "Frontend PWA : http://localhost:$frontendPort" -ForegroundColor Green
Write-Host "Backend API  : http://localhost:$backendPort/api/v1/health" -ForegroundColor Green
Write-Host "API Docs     : http://localhost:$backendPort/docs" -ForegroundColor Green
Write-Host ""
Write-Host "Subsequent startup : docker compose up -d" -ForegroundColor DarkGray
Write-Host "Stop containers    : docker compose down" -ForegroundColor DarkGray
Write-Host "View logs          : docker compose logs -f" -ForegroundColor DarkGray
