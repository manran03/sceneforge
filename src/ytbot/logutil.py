from __future__ import annotations

import logging
import sys
from pathlib import Path

from ytbot.paths import LOGS, ensure_dirs


def setup_logging() -> logging.Logger:
    ensure_dirs()
    logger = logging.getLogger("ytbot")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fh = logging.FileHandler(LOGS / "studio.log", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger
