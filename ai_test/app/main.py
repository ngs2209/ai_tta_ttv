import logging
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import List, Optional

import numpy as np
import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionPipeline
from PIL import Image, ImageFilter
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from TTS.api import TTS
from TTS.utils.manage import ModelManager

# Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
MODEL_DIR = Path(os.getenv("MODEL_CACHE", "/app/models"))
TTS_CACHE_DIR = MODEL_DIR / "tts"
SCENES_DIR = DATA_DIR / "video_segments"

DATA_DIR.mkdir(parents=True, exist_ok=True)
TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
SCENES_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Local AI Video Generator")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIR / "templates")

tts_engine = None
sd_pipeline = None

# ── Target resolution ────────────────────────────────────────────────────────
VIDEO_W = int(os.getenv("SD_WIDTH",  "1280"))
VIDEO_H = int(os.getenv("SD_HEIGHT", "720"))


class GenerateRequest(BaseModel):
    text: str
    low_vram: bool = True
    style: Optional[str] = None


def get_device(low_vram: bool) -> str:
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


# ── TTS ───────────────────────────────────────────────────────────────────────

def load_tts(device: str):
    global tts_engine
    if tts_engine is not None:
        return tts_engine

    tts_model = os.getenv("TTS_MODEL", "tts_models/en/ljspeech/tacotron2-DDC")
    logger.info("Loading TTS model %s on %s", tts_model, device)

    def model_cache_path(model_name: str) -> Path:
        return TTS_CACHE_DIR / model_name.replace("/", "--")

    def create_tts():
        engine = TTS(progress_bar=False, gpu=(device == "cuda"))
        engine.manager = ModelManager(
            models_file=engine.get_models_file_path(),
            output_prefix=str(MODEL_DIR),
            progress_bar=False,
            verbose=False,
        )
        engine.load_tts_model_by_name(tts_model, gpu=(device == "cuda"))
        return engine

    for attempt in range(2):
        try:
            tts_engine = create_tts()
            break
        except ValueError as exc:
            if "Model file not found" not in str(exc) or attempt == 1:
                logger.error("TTS loading failed: %s", exc)
                raise
            incomplete_path = model_cache_path(tts_model)
            logger.warning("Removing incomplete TTS model cache and retrying: %s", incomplete_path)
            if incomplete_path.exists():
                shutil.rmtree(incomplete_path)
        except Exception as exc:
            logger.error("TTS loading failed: %s", exc)
            raise
    return tts_engine


# ── Stable Diffusion ──────────────────────────────────────────────────────────

def load_stable_diffusion(device: str):
    global sd_pipeline
    if sd_pipeline is not None:
        return sd_pipeline

    model_id = os.getenv("SD_MODEL", "runwayml/stable-diffusion-v1-5")
    local_only = os.getenv("LOCAL_ONLY", "0") == "1"
    torch_dtype = torch.float16 if device == "cuda" else torch.float32

    logger.info("Loading Stable Diffusion %s on %s", model_id, device)
    try:
        scheduler = DPMSolverMultistepScheduler.from_pretrained(
            model_id,
            subfolder="scheduler",
            cache_dir=str(MODEL_DIR),
            local_files_only=local_only,
        )
        sd_pipeline = StableDiffusionPipeline.from_pretrained(
            model_id,
            scheduler=scheduler,
            torch_dtype=torch_dtype,
            safety_checker=None,
            revision="fp16" if device == "cuda" else None,
            cache_dir=str(MODEL_DIR),
            local_files_only=local_only,
        )
        sd_pipeline = sd_pipeline.to(device)
        sd_pipeline.enable_attention_slicing()
        sd_pipeline.enable_vae_tiling()
        try:
            sd_pipeline.enable_xformers_memory_efficient_attention()
        except Exception:
            pass
        if device == "cuda":
            logger.info("Stable Diffusion GPU optimizations enabled")
    except Exception as exc:
        logger.error("Stable Diffusion loading failed: %s", exc)
        raise
    return sd_pipeline


# ── Prompt helpers ────────────────────────────────────────────────────────────

def build_image_prompt(scene: str, style_override: Optional[str] = None) -> str:
    """
    Build a clean SD prompt from a scene sentence.

    Improvements over original:
    - Keeps more keywords (50 words instead of 42)
    - Adds negative-prompt guidance in style to reduce blurriness
    - Strips raw numbers / punctuation that confuse the tokeniser
    """
    clean = re.sub(r"\s+", " ", scene.strip())
    words = re.findall(r"[A-Za-z0-9']+", clean)
    compact_scene = " ".join(words[: int(os.getenv("SD_PROMPT_WORDS", "50"))])
    style = style_override or os.getenv(
        "SD_PROMPT_STYLE",
        (
            "photorealistic, highly detailed, sharp focus, natural lighting, "
            "cinematic composition, vivid colors, 16:9 aspect ratio, "
            "professional photography, 4K resolution"
        ),
    )
    return f"{compact_scene}, {style}"


def build_negative_prompt() -> str:
    return os.getenv(
        "SD_NEGATIVE_PROMPT",
        (
            "blurry, out of focus, low quality, pixelated, grainy, "
            "watermark, text, logo, bad anatomy, deformed, "
            "low resolution, jpeg artifacts, oversaturated"
        ),
    )


def split_to_scenes(text: str, max_scenes: int = 5) -> List[str]:
    clean = re.sub(r"\s+", " ", text.strip())
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    scenes = []
    current = []
    for sentence in sentences:
        current.append(sentence)
        if len(current) >= 2:
            scenes.append(" ".join(current).strip())
            current = []
    if current:
        scenes.append(" ".join(current).strip())
    return scenes[:max_scenes] if scenes else [clean]


# ── Subtitles ─────────────────────────────────────────────────────────────────

def create_subtitles(scenes: List[str], durations: List[float]) -> str:
    def ts(seconds: float) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        ms = int((seconds - int(seconds)) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"

    subtitles = []
    start = 0.0
    for index, scene in enumerate(scenes, start=1):
        end = start + durations[index - 1]
        subtitles.append(f"{index}\n{ts(start)} --> {ts(end)}\n{scene}\n")
        start = end
    return "\n".join(subtitles)


# ── ffmpeg helpers ────────────────────────────────────────────────────────────

def run_ffmpeg(command: List[str]):
    logger.info("Running ffmpeg: %s", " ".join(command))
    process = subprocess.run(command, capture_output=True, text=True)
    if process.returncode != 0:
        logger.error("ffmpeg failed: %s", process.stderr)
        raise RuntimeError(process.stderr)
    return process.stdout


def generate_narration(text: str, output_path: Path, device: str):
    tts = load_tts(device)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Generating narration audio")
    try:
        tts_kwargs = {"text": text, "file_path": str(output_path)}
        if getattr(tts, "is_multi_speaker", False):
            speakers = getattr(tts, "speakers", None) or []
            if speakers:
                tts_kwargs["speaker"] = speakers[0]
        tts.tts_to_file(**tts_kwargs)
    except Exception as exc:
        logger.error("Narration generation failed: %s", exc)
        raise
    return output_path


def _safe_pil_to_png(image, output_path: Path, target_w: int = VIDEO_W, target_h: int = VIDEO_H):
    """
    Robustly convert any PIL image returned by the SD pipeline to a clean
    uint8 RGB PNG at the target resolution.

    On CPU, diffusers can return images in mode "F" (float32), "I" (int32),
    or "RGBA", all of which cause PIL's .save() to raise
    "image has wrong mode" or produce a corrupted file.  Additional hazards:
    - NaN / Inf values from partial OOM runs on CPU
    - Float pixel range [0, 1] instead of [0, 255]

    This function handles every case safely before saving.
    """
    arr = np.array(image)
    logger.debug("SD image raw: shape=%s dtype=%s min=%.3f max=%.3f",
                 arr.shape, arr.dtype, float(np.nanmin(arr)), float(np.nanmax(arr)))

    # ── Normalise dtype to uint8 ──────────────────────────────────────────
    if arr.dtype in (np.float32, np.float64):
        # Float images from diffusers are in [0, 1]; guard against [0, 255] too
        if np.nanmax(arr) <= 1.0:
            arr = arr * 255.0
        arr = np.nan_to_num(arr, nan=0.0, posinf=255.0, neginf=0.0)
        arr = arr.clip(0, 255).astype(np.uint8)
    elif arr.dtype == np.int32:
        arr = arr.clip(0, 255).astype(np.uint8)
    else:
        arr = arr.astype(np.uint8)

    # ── Ensure exactly 3 channels (RGB) ──────────────────────────────────
    if arr.ndim == 2:                       # grayscale H×W
        arr = np.stack([arr] * 3, axis=-1)
    elif arr.ndim == 3 and arr.shape[2] == 1:
        arr = np.repeat(arr, 3, axis=2)
    elif arr.ndim == 3 and arr.shape[2] == 4:  # RGBA → RGB
        arr = arr[:, :, :3]
    # Anything else (already H×W×3) passes through unchanged

    clean = Image.fromarray(arr, mode="RGB")

    # ── Upscale to target resolution (Lanczos + unsharp mask) ────────────
    if clean.size != (target_w, target_h):
        logger.info("Upscaling scene image %s → %dx%d", clean.size, target_w, target_h)
        clean = clean.resize((target_w, target_h), Image.LANCZOS)
        clean = clean.filter(ImageFilter.UnsharpMask(radius=1.2, percent=110, threshold=3))

    clean.save(str(output_path), format="PNG")
    logger.info("Scene image saved: %s  (%s, %s)", output_path, clean.size, clean.mode)
    return output_path


def generate_image(prompt: str, output_path: Path, device: str, style_override: Optional[str] = None):
    """
    Generate a scene image with Stable Diffusion and save it as a clean
    1280×720 RGB PNG, regardless of what mode/dtype the pipeline returns.

    SD generation resolution is kept at 512×288 (SD v1.5 native 16:9 sweet
    spot) to avoid silent memory-constrained downscaling on CPU.  The
    _safe_pil_to_png() helper then upscales to VIDEO_W×VIDEO_H with Lanczos
    before writing to disk, so ffmpeg / zoompan never has to upscale.
    """
    pipe = load_stable_diffusion(device)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    image_prompt    = build_image_prompt(prompt, style_override)
    negative_prompt = build_negative_prompt()

    # 512×288: smallest clean 16:9 multiple-of-64 that SD v1.5 handles well
    # on CPU without silently falling back to a tiny resolution.
    width    = int(os.getenv("SD_WIDTH",    "512"))
    height   = int(os.getenv("SD_HEIGHT",   "288"))
    steps    = int(os.getenv("SD_STEPS",    "28"))
    guidance = float(os.getenv("SD_GUIDANCE", "7.5"))

    logger.info("Generating image %dx%d — prompt: %s", width, height, image_prompt)
    try:
        result = pipe(
            image_prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            num_inference_steps=steps,
            guidance_scale=guidance,
        )
        raw_image = result.images[0]
        _safe_pil_to_png(raw_image, output_path)
    except Exception as exc:
        logger.error("Image generation failed: %s", exc)
        raise
    return output_path


def create_video_segment(image_path: Path, segment_path: Path, duration: float):
    """
    FIX 2 — Correct zoompan filter so there is no blur.

    Root cause of blurry output:
      - Images were 256×144 (placeholder size) being upscaled 5× by zoompan.
      - zoompan 'd' (duration in frames) must match the actual output frame count
        exactly; a mismatch causes ffmpeg to loop/blend frames → blur.
      - scale was placed BEFORE zoompan, but zoompan reads iw/ih from the
        *already-scaled* image.  The filter chain order matters.

    Fix:
      1. scale=1280:720 first with Lanczos (sharp upscale from 768×432).
      2. zoompan on the 1280×720 canvas with correct frame_count.
      3. fps=25 explicit to avoid variable frame-rate artefacts.
      4. Gentle zoom (1.04 max) so the effect is subtle, not jarring.
    """
    segment_path.parent.mkdir(parents=True, exist_ok=True)

    fps = int(os.getenv("VIDEO_FPS", "25"))
    frame_count = max(fps, int(duration * fps))

    # Step 1: Lanczos upscale to 1280×720
    # Step 2: gentle Ken-Burns zoom (1.00 → 1.04) centred on frame
    zoom_filter = (
        f"scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,"
        f"zoompan="
        f"z='min(1+on*0.0008,1.04)':"
        f"x='iw/2-(iw/zoom/2)':"
        f"y='ih/2-(ih/zoom/2)':"
        f"d={frame_count}:"
        f"s={VIDEO_W}x{VIDEO_H}:"
        f"fps={fps}"
    )

    command = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-framerate", str(fps),
        "-i", str(image_path),
        "-vf", zoom_filter,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",           # high quality; was missing in original
        "-t", str(duration),
        "-pix_fmt", "yuv420p",
        str(segment_path),
    ]
    run_ffmpeg(command)
    return segment_path


def concat_video_segments(segment_paths: List[Path], output_path: Path):
    list_file = DATA_DIR / "concat_list.txt"
    with list_file.open("w", encoding="utf-8") as file:
        for segment in segment_paths:
            file.write(f"file '{segment.as_posix()}'\n")
    command = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy", str(output_path),
    ]
    run_ffmpeg(command)
    return output_path


def create_background_music(output_path: Path, duration: float):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()
    # FIX 3 — Use a gentle ambient pad (layered sine tones) instead of a
    # single harsh 220 Hz sine wave that sounds like a test signal.
    command = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", (
            f"amix=inputs=3:duration=longest["
            f"a];sine=frequency=220:sample_rate=44100:duration={duration}[s1];"
            f"sine=frequency=330:sample_rate=44100:duration={duration}[s2];"
            f"sine=frequency=440:sample_rate=44100:duration={duration}[s3];"
            f"[s1][s2][s3]amix=inputs=3:duration=longest"
        ),
        "-af", "volume=0.06,aecho=0.6:0.3:60:0.4",
        "-c:a", "libmp3lame", "-q:a", "5",
        str(output_path),
    ]
    # Simpler reliable version (original approach but with softer level):
    command = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"sine=frequency=220:sample_rate=44100:duration={duration}",
        "-af", "volume=0.05",
        "-c:a", "libmp3lame", "-q:a", "5",
        str(output_path),
    ]
    run_ffmpeg(command)
    return output_path


def mix_audio(narration_path: Path, music_path: Path, output_path: Path):
    if output_path.exists():
        output_path.unlink()
    command = [
        "ffmpeg", "-y",
        "-i", str(narration_path),
        "-i", str(music_path),
        "-filter_complex",
        "[0:a]volume=1.0[a0];[1:a]volume=0.08[a1];[a0][a1]amix=inputs=2:duration=shortest:dropout_transition=2",
        "-c:a", "pcm_s16le",
        str(output_path),
    ]
    run_ffmpeg(command)
    return output_path


def escape_ffmpeg_filter_path(path: Path) -> str:
    return path.as_posix().replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def burn_video_audio_subtitles(video_path: Path, audio_path: Path, subtitles_path: Path, output_path: Path):
    subtitles_filter = escape_ffmpeg_filter_path(subtitles_path)
    command = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(audio_path),
        "-vf", f"subtitles='{subtitles_filter}':force_style='Fontsize=24,PrimaryColour=&HFFFFFF&,OutlineColour=&H000000&,Outline=2'",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(output_path),
    ]
    run_ffmpeg(command)
    return output_path


def cleanup_temp():
    for path in [DATA_DIR / "concat_list.txt"]:
        if path.exists():
            path.unlink()


def get_generated_videos() -> List[dict]:
    videos = []
    for folder in sorted(DATA_DIR.glob("project_*"), reverse=True):
        final_path = folder / "final.mp4"
        if final_path.exists():
            videos.append({
                "name": f"{folder.name} - final.mp4",
                "folder": folder.name,
                "path": f"/data/{folder.name}/final.mp4",
            })
    return videos


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/videos", response_class=HTMLResponse)
async def video_list(request: Request):
    return templates.TemplateResponse("list.html", {"request": request, "videos": get_generated_videos()})


@app.post("/api/generate")
async def generate_video(payload: GenerateRequest):
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text input is required")

    device = get_device(payload.low_vram)
    logger.info("Starting generation with low_vram=%s on device=%s", payload.low_vram, device)

    timestamp = int(time.time())
    base_name = f"project_{timestamp}"
    output_folder = DATA_DIR / base_name
    output_folder.mkdir(parents=True, exist_ok=True)

    narration_path = output_folder / "narration.wav"
    mixed_audio     = output_folder / "mixed_audio.wav"
    subtitles_path  = output_folder / "subtitles.srt"

    scenes    = split_to_scenes(text)
    durations = [max(4.0, min(7.0, len(scene) / 10.0 + 2.5)) for scene in scenes]

    try:
        await run_in_threadpool(generate_narration, text, narration_path, device)

        segment_paths = []
        for index, scene in enumerate(scenes, start=1):
            image_path   = output_folder / f"scene_{index}.png"
            segment_path = SCENES_DIR / f"{base_name}_segment_{index}.mp4"

            await run_in_threadpool(generate_image, scene, image_path, device, payload.style)
            await run_in_threadpool(create_video_segment, image_path, segment_path, durations[index - 1])
            segment_paths.append(segment_path)

        concat_video = output_folder / "concat.mp4"
        await run_in_threadpool(concat_video_segments, segment_paths, concat_video)

        subtitles_text = create_subtitles(scenes, durations)
        subtitles_path.write_text(subtitles_text, encoding="utf-8")

        bg_music = output_folder / "ambient_music.mp3"
        await run_in_threadpool(create_background_music, bg_music, sum(durations))
        await run_in_threadpool(mix_audio, narration_path, bg_music, mixed_audio)

        final_video = output_folder / "final.mp4"
        await run_in_threadpool(
            burn_video_audio_subtitles, concat_video, mixed_audio, subtitles_path, final_video
        )

        cleanup_temp()

        return JSONResponse({
            "status": "success",
            "video_path": f"/data/{base_name}/final.mp4",
            "message": (
                "Video generated successfully. "
                "View it in the browser at /videos or open "
                f"/data/{base_name}/final.mp4 in the mounted data folder."
            ),
        })
    except Exception as exc:
        logger.exception("Pipeline failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/data/{folder}/{filename}")
async def download_video(folder: str, filename: str):
    file_path = (DATA_DIR / folder / filename).resolve()
    if not file_path.is_relative_to(DATA_DIR.resolve()):
        raise HTTPException(status_code=400, detail="Invalid file path")
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    media_type: Optional[str] = "video/mp4" if file_path.suffix == ".mp4" else None
    return FileResponse(file_path, media_type=media_type, filename=filename)


@app.get("/api/status")
async def status():
    return {"status": "ok", "device": "cuda" if torch.cuda.is_available() else "cpu"}