$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run uv sync first; see README.md.' }
if (-not (Test-Path 'frontend\dist\index.html')) { throw 'Build the explorer first: npm --prefix frontend run build' }
& '.\.venv\Scripts\python.exe' -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
