from __future__ import annotations

from pathlib import Path

from moviepy import AudioFileClip, CompositeVideoClip, ImageClip, concatenate_videoclips, vfx

from ytbot.settings import Settings

# Soft edge fades (keeps total length = sum of scene audio durations).
FADE_S = 0.35
# Ken Burns zoom range on top of cover-fit scale.
ZOOM_A = 1.0
ZOOM_B = 1.14


def canvas(mode: str) -> tuple[int, int]:
    return (1080, 1920) if mode == "shorts" else (1920, 1080)


def _ken_burns_clip(img: Path, duration: float, w: int, h: int, index: int) -> CompositeVideoClip:
    """Cover-fit still with slow zoom/pan; direction alternates per scene."""
    base = ImageClip(str(img)).with_duration(duration)
    # Oversample so we can crop while zooming.
    cover = max(w / base.w, h / base.h) * 1.22
    base = base.resized(cover)

    style = index % 4
    # zoom in / zoom out / pan horizontal / pan vertical
    if style == 0:
        z0, z1 = ZOOM_A, ZOOM_B
        dx0, dx1, dy0, dy1 = 0.0, 0.0, 0.0, 0.0
    elif style == 1:
        z0, z1 = ZOOM_B, ZOOM_A
        dx0, dx1, dy0, dy1 = 0.0, 0.0, 0.0, 0.0
    elif style == 2:
        z0, z1 = 1.06, 1.06
        dx0, dx1 = -0.04, 0.04
        dy0, dy1 = 0.0, 0.0
    else:
        z0, z1 = 1.06, 1.06
        dx0, dx1 = 0.0, 0.0
        dy0, dy1 = -0.03, 0.03

    def frame_transform(get_frame, t):
        import numpy as np

        progress = 0.0 if duration <= 0 else min(max(t / duration, 0.0), 1.0)
        z = z0 + (z1 - z0) * progress
        dx = dx0 + (dx1 - dx0) * progress
        dy = dy0 + (dy1 - dy0) * progress
        frame = get_frame(t)
        fh, fw = frame.shape[:2]
        # zoom via crop of center region then resize back — done via slice scale
        zw, zh = int(fw / z), int(fh / z)
        zw = max(zw, w)
        zh = max(zh, h)
        cx = fw / 2 + dx * fw
        cy = fh / 2 + dy * fh
        x1 = int(np.clip(cx - zw / 2, 0, max(fw - zw, 0)))
        y1 = int(np.clip(cy - zh / 2, 0, max(fh - zh, 0)))
        crop = frame[y1 : y1 + zh, x1 : x1 + zw]
        # nearest-neighbor-ish via simple resize with numpy (PIL would be slower to import per frame)
        # Use moviepy's resize on a tiny clip instead — but we're in transform.
        from PIL import Image

        img = Image.fromarray(crop)
        img = img.resize((w, h), Image.Resampling.LANCZOS)
        return np.asarray(img)

    moved = base.transform(frame_transform, apply_to=["mask"])
    # Ensure exact canvas size for concatenate
    moved = moved.with_duration(duration)
    return CompositeVideoClip([moved.with_position("center")], size=(w, h)).with_duration(duration)


def _soft_edges(clip, index: int, total: int):
    effects = []
    fade = min(FADE_S, max(clip.duration * 0.2, 0.05))
    if index > 0:
        effects.append(vfx.FadeIn(fade))
    if index < total - 1:
        effects.append(vfx.FadeOut(fade))
    if effects:
        return clip.with_effects(effects)
    return clip


def render_video(
    settings: Settings,
    images: list[Path],
    audio_path: Path,
    mode: str,
    dest: Path,
    scene_durations: list[float] | None = None,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    w, h = canvas(mode)

    audio = AudioFileClip(str(audio_path))
    total = float(audio.duration)
    n = max(len(images), 1)

    if scene_durations and len(scene_durations) == n:
        durs = [max(float(d), 0.5) for d in scene_durations]
        # Scale slightly if float rounding drifts from combined audio length
        sum_d = sum(durs)
        if sum_d > 0 and abs(sum_d - total) > 0.05:
            scale = total / sum_d
            durs = [d * scale for d in durs]
    else:
        each = max(total / n, 1.2)
        durs = [each] * n

    clips = []
    for i, img in enumerate(images):
        c = _ken_burns_clip(img, durs[i], w, h, i)
        c = _soft_edges(c, i, n)
        clips.append(c)

    video = concatenate_videoclips(clips, method="compose").with_audio(audio)
    video = video.with_duration(total)
    try:
        video.write_videofile(
            str(dest),
            fps=30,
            codec=settings.ffmpeg_encoder,
            audio_codec="aac",
            threads=4,
            logger=None,
            ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
        )
    except Exception:
        video.write_videofile(
            str(dest),
            fps=30,
            codec=settings.ffmpeg_fallback,
            audio_codec="aac",
            threads=4,
            logger=None,
            ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
        )
    audio.close()
    video.close()
    for c in clips:
        try:
            c.close()
        except Exception:
            pass
    if not dest.exists() or dest.stat().st_size < 10_000:
        raise ValueError("render produced tiny file")
    return dest
