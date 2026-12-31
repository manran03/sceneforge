from __future__ import annotations

VOICES: dict[str, list[tuple[str, str]]] = {
    "en": [
        ("en-US-AndrewNeural", "Andrew (US male)"),
        ("en-US-JennyNeural", "Jenny (US female)"),
        ("en-US-GuyNeural", "Guy (US male)"),
        ("en-GB-SoniaNeural", "Sonia (UK female)"),
    ],
    "hi": [
        ("hi-IN-MadhurNeural", "Madhur (Hindi male)"),
        ("hi-IN-SwaraNeural", "Swara (Hindi female)"),
    ],
}


def voices_for(language: str) -> list[tuple[str, str]]:
    return list(VOICES.get(language, VOICES["en"]))


def default_voice(language: str) -> str:
    opts = voices_for(language)
    return opts[0][0]
