param(
    [Parameter(Mandatory=$true)][string]$RunDir,
    [Parameter(Mandatory=$true)][string]$Output
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) { throw "请先运行 scripts\setup_env.ps1" }
& $Python -m g1_greenhouse_agent replay --run-dir $RunDir --output $Output
exit $LASTEXITCODE
