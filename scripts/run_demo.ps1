param(
    [string]$Config = "configs/default.yaml",
    [string]$Output = "runs/demo",
    [ValidateSet("rule", "react")][string]$Mode = "rule",
    [switch]$Video
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) { throw "请先运行 scripts\setup_env.ps1" }
$Arguments = @("-m", "g1_greenhouse_agent", "run", "--config", $Config, "--output", $Output, "--mode", $Mode)
if ($Video) { $Arguments += "--video" }
& $Python @Arguments
exit $LASTEXITCODE
