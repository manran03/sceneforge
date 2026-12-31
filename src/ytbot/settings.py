from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from ytbot.paths import SETTINGS_PATH, ensure_dirs

SD_MODELS = [
    ("Lykon/dreamshaper-8", "DreamShaper 8 (default quality)"),
    ("stabilityai/sd-turbo", "SD-Turbo (fastest)"),
    ("SG161222/Realistic_Vision_V5.1_noVAE", "Realistic Vision V5.1"),
]


@dataclass
class Settings:
    sd_model: str = "Lykon/dreamshaper-8"
    sd_steps: int = 20
    sd_guidance: float = 7.0
    sd_device: str = "auto"
    ffmpeg_encoder: str = "h264_nvenc"
    ffmpeg_fallback: str = "libx264"
    default_voice_en: str = "en-US-AndrewNeural"
    default_voice_hi: str = "hi-IN-MadhurNeural"
    default_privacy: str = "unlisted"
    extra: dict = field(default_factory=dict)


def load_settings() -> Settings:
    ensure_dirs()
    if not SETTINGS_PATH.exists():
        s = Settings()
        save_settings(s)
        return s
    raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    known = {k: v for k, v in raw.items() if k in Settings.__dataclass_fields__}
    return Settings(**known)


def save_settings(settings: Settings) -> None:
    ensure_dirs()
    SETTINGS_PATH.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
