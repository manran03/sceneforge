"""Launch JSON Video Studio."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ytbot.paths import ensure_dirs
from ytbot.ui.app import run_app


def main() -> int:
    ensure_dirs()
    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
