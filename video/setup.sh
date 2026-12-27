#!/bin/sh
# Mac / Linux：在这个文件夹里运行  sh setup.sh
set -e; cd "$(dirname "$0")"
command -v uv >/dev/null || { echo '还没有 uv（安装 Python 环境的小工具）。Mac 运行 brew install uv；Linux 见 https://docs.astral.sh/uv/'; exit 1; }
[ -d venv ] || uv venv --python 3.13 venv
uv pip install --python venv/bin/python -r requirements.txt
venv/bin/python film.py prepare --local-only
echo '本地素材已准备好。要合成全片，请先运行 ./film prepare 下载航拍片段。'
