from __future__ import annotations

import gc
import threading
from pathlib import Path

from PIL import Image

from ytbot.settings import Settings

NEGATIVE = (
    "text, watermark, logo, letters, words, subtitle, collage, split screen, "
    "low quality, blurry, deformed, extra limbs, ugly"
)

_PIPE = None
_PIPE_KEY = ""
_LOCK = threading.Lock()


def _native_size(out: tuple[int, int]) -> tuple[int, int]:
    w, h = out
    if h > w:
        return (576, 1024)
    return (1024, 576)


def _unload_unlocked() -> None:
    global _PIPE, _PIPE_KEY
    if _PIPE is None:
        return
    try:
        del _PIPE
    except Exception:
        pass
    _PIPE = None
    _PIPE_KEY = ""
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def unload_diffusion() -> None:
    with _LOCK:
        _unload_unlocked()


def _load_pipe(settings: Settings):
    global _PIPE, _PIPE_KEY
    import torch
    from diffusers import AutoPipelineForText2Image

    key = f"{settings.sd_model}|{settings.sd_device}"
    if _PIPE is not None and _PIPE_KEY == key:
        return _PIPE

    _unload_unlocked()
    device = settings.sd_device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    try:
        pipe = AutoPipelineForText2Image.from_pretrained(
            settings.sd_model,
            torch_dtype=dtype,
            use_safetensors=True,
            safety_checker=None,
        )
    except TypeError:
        pipe = AutoPipelineForText2Image.from_pretrained(
            settings.sd_model,
            torch_dtype=dtype,
            use_safetensors=True,
        )
    try:
        pipe = pipe.to(device)
    except Exception:
        pipe.enable_model_cpu_offload()
    if hasattr(pipe, "enable_attention_slicing"):
        pipe.enable_attention_slicing()
    _PIPE = pipe
    _PIPE_KEY = key
    return pipe


def generate_scene_image(
    settings: Settings,
    prompt: str,
    size: tuple[int, int],
    dest: Path,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    gen_w, gen_h = _native_size(size)
    turbo = "turbo" in settings.sd_model.lower()
    steps = 4 if turbo else settings.sd_steps
    guidance = 0.0 if turbo else settings.sd_guidance
    kwargs = {
        "prompt": f"cinematic still photo, highly detailed, {prompt}",
        "negative_prompt": NEGATIVE,
        "width": gen_w,
        "height": gen_h,
        "num_inference_steps": steps,
        "guidance_scale": guidance,
    }
    with _LOCK:
        pipe = _load_pipe(settings)
        image = pipe(**kwargs).images[0]
    image = image.resize(size, Image.Resampling.LANCZOS)
    dest = dest.with_suffix(".png")
    image.save(dest)
    return dest


def generate_scenes(
    settings: Settings,
    prompts: list[str],
    size: tuple[int, int],
    job_dir: Path,
) -> list[Path]:
    paths: list[Path] = []
    for i, prompt in enumerate(prompts):
        paths.append(generate_scene_image(settings, prompt, size, job_dir / f"scene_{i:02d}"))
    unload_diffusion()
    return paths


def first_frame_thumb(image: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(image).convert("RGB")
    im = im.resize((1280, 720))
    im.save(dest)
    return dest
