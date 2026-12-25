param(
    [string]$Config = "configs/default.yaml",
    [string]$Output = "runs/benchmark",
    [int]$Runs = 12,
    [int]$Seed = 1000
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) { throw "请先运行 scripts\setup_env.ps1" }
& $Python -m g1_greenhouse_agent benchmark --config $Config --output $Output --runs $Runs --seed $Seed --modes rule react
exit $LASTEXITCODE
