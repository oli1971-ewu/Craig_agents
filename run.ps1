# PeopleOrbitAI — start Nell & Finn agent server (Windows)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".env")) {
    Write-Host "WARNING: .env not found. Copy .env.example to .env and set GEMINI_API_KEY" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Starting PeopleOrbitAI agents API on http://127.0.0.1:8000/" -ForegroundColor Green
Write-Host "API docs available at http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host ""

python -m uvicorn api_server:app --reload --host 127.0.0.1 --port 8000
