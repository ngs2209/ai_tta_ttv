from transformers import AutoModel
import whisper
import librosa
import torch

# ── Load AI4Bharat (Indic languages) ─────────────────────────
print("Loading AI4Bharat Indic Conformer...")
indic_model = AutoModel.from_pretrained(
    "ai4bharat/indic-conformer-600m-multilingual",
    trust_remote_code=True
)
print("Indic model loaded.")

# ── Load Whisper (English) ────────────────────────────────────
print("Loading Whisper model for English...")
whisper_model = whisper.load_model("base")   # options: tiny, base, small, medium, large
print("Whisper model loaded.")

# ── Supported Indic language codes ───────────────────────────
INDIC_LANGUAGES = {
    "as", "bn", "brx", "doi", "kok", "gu", "hi", "kn",
    "ks", "mai", "ml", "mr", "mni", "ne", "or", "pa",
    "sa", "sat", "sd", "ta", "te", "ur"
}

def detect_language(audio_path: str) -> str:
    """Use Whisper to auto-detect language from audio."""
    print("Auto-detecting language...")
    audio = whisper.load_audio(audio_path)
    audio = whisper.pad_or_trim(audio)
    mel   = whisper.log_mel_spectrogram(audio).to(whisper_model.device)
    _, probs = whisper_model.detect_language(mel)
    detected = max(probs, key=probs.get)
    print(f"Detected language: {detected}")
    return detected

def transcribe(audio_path: str, language: str = "auto", decoder: str = "ctc") -> str:

    # ── Auto detect language first ────────────────────────────
    if language == "auto":
        language = detect_language(audio_path)
        print(f"Auto-detected language: {language}")

    # ── Route to correct model based on detected/given language
    if language == "en":
        # Whisper for English
        print("Using Whisper for English transcription...")
        result = whisper_model.transcribe(audio_path, language="en")
        return result["text"].strip()

    elif language in INDIC_LANGUAGES:
        # AI4Bharat for Tamil, Hindi, Telugu etc.
        print(f"Using AI4Bharat for language: {language}")
        audio, sr = librosa.load(audio_path, sr=16000, mono=True)
        print(f"Audio loaded — duration: {len(audio)/sr:.2f}s")
        wav = torch.tensor(audio).unsqueeze(0)
        result = indic_model(wav, language, decoder)
        return result

    else:
        # Unknown language — fallback to Whisper with auto detect
        print(f"Unknown language '{language}' — falling back to Whisper auto")
        result = whisper_model.transcribe(audio_path)
        return result["text"].strip()