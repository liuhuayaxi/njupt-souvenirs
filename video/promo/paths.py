"""Shared locations for the film tools, including subprocesses started from another directory."""

import os
from pathlib import Path

VIDEO = Path(__file__).resolve().parents[1]
ROOT = VIDEO.parent
BUILD_DIR = Path(os.environ.get("PROMO_BUILD", VIDEO / "build")).resolve()
BOARDS = VIDEO / "promo" / "boards.npz"
