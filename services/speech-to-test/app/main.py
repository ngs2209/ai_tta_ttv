from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
import shutil
import os

from app.transcription import transcribe, INDIC_LANGUAGES

app = FastAPI(
    title="STT Service",
    description="Whisper + ai4bharat speech-to-text",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],       # tighten this in production
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str = Form(default="auto"),
    decoder: str = Form(default="ctc"),
):
    file_path = f"app/uploads/{file.filename}"
    os.makedirs("app/uploads", exist_ok=True)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        text = transcribe(file_path, language=language, decoder=decoder)

        return {
            "transcription": text,        # ← was "transcript", now matches frontend
            "language": language,
            "model": "whisper" if language == "en" else "ai4bharat-indic-conformer"
        }

    except ValueError as e:
        return {"error": str(e)}

    except Exception as e:
        return {"error": str(e)}

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "models": ["whisper", "ai4bharat-indic-conformer"]
    }