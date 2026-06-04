from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import asyncio
import wave
import io

from app.tts import voice

app = FastAPI(
    title="TTS Service",
    description="Piper text-to-speech",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class TextRequest(BaseModel):
    text: str

def _synthesize(text: str) -> io.BytesIO:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        # set_wav_format=True → Piper sets channels, sampwidth, framerate automatically
        voice.synthesize_wav(text, wf, set_wav_format=True)
    buffer.seek(0)
    return buffer

@app.post("/synthesize")
async def synthesize(request: TextRequest):
    loop = asyncio.get_event_loop()
    buffer = await loop.run_in_executor(None, _synthesize, request.text)
    return StreamingResponse(
        buffer,
        media_type="audio/wav",
        headers={"Content-Disposition": "attachment; filename=output.wav"}
    )
    
@app.post("/speak")                # ← keep old route too, for backward compat
async def speak(request: TextRequest):
    return await synthesize(request)

@app.get("/health")               
async def health():
    return {"status": "ok", "engine": "piper"}