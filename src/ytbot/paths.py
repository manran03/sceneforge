from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SECRETS = DATA / "secrets"
LOGS = DATA / "logs"
TEMP = ROOT / "temp"
OUTPUT = ROOT / "output"
FAILED = ROOT / "failed"
DB_PATH = DATA / "studio.sqlite3"
SETTINGS_PATH = DATA / "settings.json"


def ensure_dirs() -> None:
    for p in (DATA, SECRETS, LOGS, TEMP, OUTPUT, FAILED):
        p.mkdir(parents=True, exist_ok=True)
