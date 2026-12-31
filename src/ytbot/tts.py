from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

import edge_tts
from moviepy import AudioFileClip, concatenate_audioclips


@dataclass
class SceneVoiceover:
    audio_path: Path
    duration_s: float
    scene_durations: list[float]


async def _synthesize(text: str, voice: str, out: Path) -> None:
    communicate = edge_tts.Communicate(text, voice)
    with out.open("wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])


def synthesize_scenes(
    narrations: list[str],
    voice: str,
    work_dir: Path,
    mode: str,
) -> SceneVoiceover:
    """TTS each scene separately so image timing can match narration length."""
    work_dir.mkdir(parents=True, exist_ok=True)
    if not narrations:
        raise ValueError("no narrations")

    scene_paths: list[Path] = []
    scene_durs: list[float] = []
    for i, text in enumerate(narrations):
        text = (text or "").strip()
        if not text:
            raise ValueError(f"scene {i} has empty narration")
        path = work_dir / f"voice_{i:02d}.mp3"
        asyncio.run(_synthesize(text, voice, path))
        if not path.exists() or path.stat().st_size < 500:
            raise ValueError(f"TTS empty for scene {i}")
        dur = _probe_duration(path)
        if dur < 0.4:
            raise ValueError(f"scene {i} audio too short ({dur:.2f}s)")
        scene_paths.append(path)
        scene_durs.append(dur)

    clips = [AudioFileClip(str(p)) for p in scene_paths]
    combined = concatenate_audioclips(clips)
    out = work_dir / "voice.mp3"
    combined.write_audiofile(str(out), logger=None)
    total = float(combined.duration)
    for c in clips:
        c.close()
    combined.close()

    lo, hi = (8, 62) if mode == "shorts" else (60, 30 * 60)
    if total < lo or total > hi:
        raise ValueError(f"voiceover duration {total:.1f}s outside {lo}-{hi}s for {mode}")
    return SceneVoiceover(out, total, scene_durs)


def _probe_duration(path: Path) -> float:
    import subprocess

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if p.returncode != 0:
        return max(1.0, path.stat().st_size / 16000)
    return float(p.stdout.strip() or "0")
