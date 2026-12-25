param([string]$Python = "python")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not (Test-Path -LiteralPath ".venv\Scripts\python.exe")) {
    & $Python -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -e ".[dev,video]"
Write-Host "环境就绪：$Root\.venv"
