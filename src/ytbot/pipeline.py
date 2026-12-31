from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from ytbot.images import first_frame_thumb, generate_scenes, unload_diffusion
from ytbot.paths import FAILED, OUTPUT, TEMP, ensure_dirs
from ytbot.render import canvas, render_video
from ytbot.schema import parse_scenes_json
from ytbot.settings import load_settings
from ytbot.store import add_video, next_queued_job, update_job
from ytbot.tts import synthesize_scenes

log = logging.getLogger("ytbot")


def process_job(job: dict) -> int:
    """Render one job end-to-end. Returns video id."""
    ensure_dirs()
    settings = load_settings()
    job_id = int(job["id"])
    work = TEMP / f"job_{job_id}"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    update_job(job_id, status="running", error=None)

    try:
        scenes = parse_scenes_json(job["scenes_json"])
        mode = job["mode"]
        voice = job["voice"]

        update_job(job_id, status="running")
        narrations = [s.narration for s in scenes]
        vo = synthesize_scenes(narrations, voice, work / "audio", mode)

        size = canvas(mode)
        prompts = [s.image for s in scenes]
        images = generate_scenes(settings, prompts, size, work / "scenes")

        out = OUTPUT / f"video_{job_id}.mp4"
        render_video(
            settings,
            images,
            vo.audio_path,
            mode,
            out,
            scene_durations=vo.scene_durations,
        )

        thumb = first_frame_thumb(images[0], OUTPUT / f"video_{job_id}_thumb.jpg")
        vid = add_video(
            job_id=job_id,
            title=job["title"],
            mode=mode,
            language=job["language"],
            voice=voice,
            description=job.get("description") or "",
            tags=job.get("tags") or "[]",
            scenes_json=job["scenes_json"],
            video_path=str(out),
            thumb_path=str(thumb),
            duration_s=vo.duration_s,
        )
        update_job(job_id, status="done")
        shutil.rmtree(work, ignore_errors=True)
        return vid
    except Exception as exc:  # noqa: BLE001
        unload_diffusion()
        update_job(job_id, status="failed", error=str(exc))
        fail_dir = FAILED / f"job_{job_id}"
        fail_dir.mkdir(parents=True, exist_ok=True)
        (fail_dir / "error.txt").write_text(str(exc), encoding="utf-8")
        (fail_dir / "scenes.json").write_text(job["scenes_json"], encoding="utf-8")
        (fail_dir / "meta.json").write_text(
            json.dumps({k: job[k] for k in ("title", "mode", "language", "voice")}, indent=2),
            encoding="utf-8",
        )
        raise


def run_next_job() -> int | None:
    job = next_queued_job()
    if not job:
        return None
    return process_job(job)
