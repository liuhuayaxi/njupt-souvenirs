# Windows：在这个文件夹里右键“在终端中打开”，运行  powershell -ExecutionPolicy Bypass -File setup.ps1
$ErrorActionPreference = 'Stop'; Set-Location $PSScriptRoot
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { Write-Host '还没有 uv（安装 Python 环境的小工具）。请先运行： winget install --id astral-sh.uv  然后重新打开终端再来一次'; exit 1 }
if (-not (Test-Path venv)) { uv venv --python 3.13 venv; if ($LASTEXITCODE) { exit 1 } }
uv pip install --python venv\Scripts\python.exe -r requirements.txt; if ($LASTEXITCODE) { exit 1 }
$env:PYTHONUTF8 = 1; venv\Scripts\python.exe film.py prepare --local-only; if ($LASTEXITCODE) { exit 1 }
Write-Host "`n本地素材已准备好。要合成全片，请先运行 .\film.cmd prepare 下载航拍片段。"
