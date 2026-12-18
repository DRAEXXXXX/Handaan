<#
.SYNOPSIS
    Starts Handaan FastAPI backend in production-like mode on Windows alongside private Ollama.
.DESCRIPTION
    Binds Uvicorn to 0.0.0.0:8000 (without --reload) and verifies local Ollama (127.0.0.1:11434).
    Run Cloudflare Tunnel separately as a Windows service (`cloudflared service install <TOKEN>`)
    or in another terminal (`cloudflared tunnel --url http://127.0.0.1:8000`).
#>

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$VenvPython = Join-Path $BackendDir "venv\Scripts\python.exe"
$VenvUvicorn = Join-Path $BackendDir "venv\Scripts\uvicorn.exe"

if (-not (Test-Path $VenvUvicorn)) {
    throw "Uvicorn not found at $VenvUvicorn. Create backend\venv first."
}

# Ensure Ollama binds privately on localhost only
$env:OLLAMA_HOST = "127.0.0.1:11434"
try {
    $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
    Write-Host "[OK] Ollama is reachable privately at http://127.0.0.1:11434" -ForegroundColor Green
} catch {
    Write-Warning "Ollama is not responding on http://127.0.0.1:11434. Start Ollama (`ollama serve`) or ensure SLM_STRICT_MODE=false."
}

Set-Location $BackendDir
Write-Host "Starting Handaan FastAPI on 0.0.0.0:8000..." -ForegroundColor Cyan
& $VenvUvicorn main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
