param(
    [Parameter(Mandatory=$true)][string]$IsaacSimPath,
    [string]$Config = "configs/isaac_sim.yaml",
    [string]$Output = "runs/isaac_demo"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $IsaacSimPath "python.bat"
if (-not (Test-Path -LiteralPath $Python)) { throw "未找到 $Python；请传入 Isaac Sim 4.5 安装根目录" }
& $Python (Join-Path $Root "scripts\isaac_entry.py") --config $Config --output $Output
exit $LASTEXITCODE
