from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass
class Scene:
    image: str
    narration: str


def parse_scenes_json(raw: str) -> list[Scene]:
    """Accept {\"scenes\": [...]} or a bare array of scene objects."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("scenes JSON is empty")
    try:
        data: Any = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON: {exc}") from exc

    if isinstance(data, dict):
        if "scenes" not in data:
            raise ValueError('JSON object must contain a "scenes" array')
        items = data["scenes"]
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError("JSON must be an object with scenes or an array")

    if not isinstance(items, list) or not items:
        raise ValueError("scenes must be a non-empty array")

    scenes: list[Scene] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"scene {i} must be an object")
        image = str(item.get("image") or "").strip()
        narration = str(item.get("narration") or "").strip()
        if not image:
            raise ValueError(f"scene {i} missing image")
        if not narration:
            raise ValueError(f"scene {i} missing narration")
        scenes.append(Scene(image=image, narration=narration))
    return scenes


def scenes_to_json(scenes: list[Scene]) -> str:
    return json.dumps(
        {"scenes": [{"image": s.image, "narration": s.narration} for s in scenes]},
        ensure_ascii=False,
        indent=2,
    )


def full_narration(scenes: list[Scene]) -> str:
    return " ".join(s.narration.strip() for s in scenes)
