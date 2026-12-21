# Ujuzi.Space - Hackathon Demo & Cloudflare Tunnel Runner
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "  Ujuzi.Space - Hackathon Demo & Cloudflare Tunnel Runner" -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host ""

$workspace = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $workspace

$env:DJANGO_SETTINGS_MODULE = "config.settings.dev"

$pythonExe = "python"
if (Test-Path "$workspace\venv\Scripts\python.exe") {
    $pythonExe = "$workspace\venv\Scripts\python.exe"
}

# Verify cloudflared
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] cloudflared is not installed or not in PATH." -ForegroundColor Red
    Write-Host "Please download it from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
    exit 1
}

# Prompt for seeding
$seedChoice = Read-Host "Do you want to reset and seed canonical demo accounts for judges? (y/N)"
if ($seedChoice -match "^[yY]$") {
    Write-Host "[*] Seeding canonical test accounts..." -ForegroundColor Green
    & $pythonExe manage.py seed_canonical_data --settings=config.settings.dev --reset
}

Write-Host ""
Write-Host "[*] Starting Django server in background on port 8000..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$workspace'; `$env:DJANGO_SETTINGS_MODULE = 'config.settings.dev'; & '$pythonExe' manage.py runserver 127.0.0.1:8000"

Start-Sleep -Seconds 3

Write-Host ""
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "[*] Launching Cloudflare Tunnel..." -ForegroundColor Yellow
Write-Host "[*] Look for your public HTTPS '.trycloudflare.com' link below:" -ForegroundColor Yellow
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host ""

cloudflared tunnel --url http://127.0.0.1:8000
