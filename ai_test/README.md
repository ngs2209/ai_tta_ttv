# Local AI Video Pipeline

A complete local AI pipeline for Windows 11 + Docker Desktop that builds a 720p video from user text input.

## What it does
- Accepts text input in a browser UI
- Generates narration audio with Coqui TTS
- Splits text into short visual scenes
- Generates matching AI images using Stable Diffusion
- Creates pan/zoom video clips for each scene
- Builds subtitles from the text
- Combines audio, images, subtitles, and optional ambient music into a final MP4

## Project files
- `Dockerfile` — container image with Python, CUDA, FFmpeg, and model dependencies
- `docker-compose.yml` — build/run service with GPU support
- `app/main.py` — FastAPI backend and pipeline
- `app/templates/index.html` — frontend UI
- `app/static/styles.css` — simple styling
- `requirements.txt` — Python packages
- `data/` — generated video assets and final MP4 outputs
- `models/` — cached model weights for offline use

## Requirements
- Windows 11 with Docker Desktop installed
- NVIDIA GTX 1650 4GB with proper NVIDIA driver
- WSL2 enabled or Docker Desktop with GPU support
- At least 8GB RAM available for Docker

## Setup and install
1. Open the project in VS Code.
2. If Docker Desktop is not running, start it.
3. Open a terminal in the workspace root.

Build the image:
```bash
docker compose build
```

Run the application with GPU support:
```bash
docker compose up --build
```

If your environment cannot provide GPU access, remove the GPU flags and run:
```bash
docker compose up --build
```

## Verify CUDA inside container
Run:
```bash
docker compose run --rm app python -c "import torch; print('cuda', torch.cuda.is_available()); print(torch.version.cuda)"
```

## Local app access
Open your browser and visit:

`http://localhost:8000`

## Example prompts
- "A cozy cabin scene at sunrise with warm lighting and soft clouds."
- "A futuristic city street with neon signs and rain at night."
- "A calm forest stream with sunlight filtering through tall trees."

## Test the API
Use curl:
```bash
curl -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"text": "A calm lake at sunset. The water reflects orange skies.", "low_vram": true}'
```

## Output files
Generated files appear in `data/` inside the container and on your host if using the volume mount.
- `data/final.mp4`
- `data/narration.wav`
- `data/video_segments/`
- `data/subtitles.srt`

## Watch generated videos
Open `http://localhost:8000/videos` to browse and play generated MP4 files in the browser.

## GPU and low VRAM tips
- GTX 1650 4GB is limited. Keep the prompt short.
- Use `LOW_VRAM=1` to enable model optimizations.
- Avoid large batch sizes; the pipeline runs one image at a time.
- Keep output resolution at 720p.

## Troubleshooting
- If container fails on `torch` install, verify Docker Desktop GPU support and CUDA driver.
- If model downloads fail, check network connectivity and allow Docker to download weights.
- If audio generation is slow, set `low_vram` to `true`.
- If the final video is too large, reduce `-crf` in the ffmpeg command or shorten scenes.

## Windows / VS Code Notes
- Use the VS Code Docker extension to inspect container logs.
- Open `app/main.py` and `app/templates/index.html` to customize prompts and visuals.
- The app is beginner-friendly and designed for local development.

## Notes
- This pipeline is built for local, offline execution after the first model download.
- The first run may take extra time while model weights are cached in `models/`.
- You can customize the Stable Diffusion prompt style via `SD_PROMPT_STYLE`; the default is now generic and should stay relevant to your text.
