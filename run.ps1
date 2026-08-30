# Lanzador de VozFlow. Pasa cualquier argumento al modulo:
#   .\run.ps1
#   .\run.ps1 --check
#   .\run.ps1 --file audio.wav
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
    Write-Host "No existe el venv. Crealo con:" -ForegroundColor Yellow
    Write-Host "  python -m venv .venv"
    Write-Host "  .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
    exit 1
}

$env:PYTHONPATH = Join-Path $root "src"
& $py -m vozflow @args
