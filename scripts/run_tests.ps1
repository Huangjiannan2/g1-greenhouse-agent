param([switch]$Coverage)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) { throw "请先运行 scripts\setup_env.ps1" }
if ($Coverage) { & $Python -m pytest --cov=g1_greenhouse_agent --cov-report=term-missing }
else { & $Python -m pytest -q }
exit $LASTEXITCODE
