import requests
import tempfile
import os
import subprocess

# ─── Service URLs ─────────────────────────────────────
STT_URL = "http://localhost:8001"
LLM_URL = "http://localhost:8003"
TTS_URL = "http://localhost:8002"

SESSION_ID = "pipeline_session_001"

# ─── STT ──────────────────────────────────────────────
def transcribe(audio_path: str) -> str:
    print(f"[STT] Transcribing: {audio_path}")
    with open(audio_path, "rb") as f:
        files = {"file": (os.path.basename(audio_path), f, "audio/wav")}
        data  = {"language": "auto", "decoder": "ctc"}
        res   = requests.post(f"{STT_URL}/transcribe", files=files, data=data)
    result = res.json()
    if "error" in result:
        raise Exception(f"STT error: {result['error']}")
    return result["transcription"]

# ─── LLM ──────────────────────────────────────────────
def get_reply(user_text: str) -> dict:
    print(f"[LLM] Thinking...")
    res  = requests.post(
        f"{LLM_URL}/chat",
        json={"session_id": SESSION_ID, "message": user_text}
    )
    return res.json()

# ─── TTS ──────────────────────────────────────────────
def speak(text: str):
    print(f"[TTS] Synthesizing...")
    res = requests.post(
        f"{TTS_URL}/synthesize",
        json={"text": text},
        stream=True
    )
    if not res.ok:
        print(f"[TTS] Error: {res.text}")
        return

    # Save to temp wav and play
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        for chunk in res.iter_content(chunk_size=4096):
            f.write(chunk)
        out_wav = f.name

    # Windows playback
    os.startfile(out_wav)

    # Linux: subprocess.run(["aplay", out_wav])
    # Mac:   subprocess.run(["afplay", out_wav])

# ─── Health check ─────────────────────────────────────
def check_services():
    services = {
        "LLM  (8003)": f"{LLM_URL}/health",
        "STT  (8001)": f"{STT_URL}/health",
        "TTS  (8002)": f"{TTS_URL}/health",
    }
    print("Checking services...")
    all_ok = True
    for name, url in services.items():
        try:
            r = requests.get(url, timeout=3)
            print(f"  {name} — status code: {r.status_code} — body: {r.text}")
        except Exception as e:
            print(f"  {name} — EXCEPTION: {type(e).__name__}: {e}")
            all_ok = False
    print()
    return all_ok

# ─── Main Loop ────────────────────────────────────────
def run_voice_assistant():
    print("=" * 50)
    print("  IVR Voice Assistant — Pipeline Test")
    print("=" * 50)

    if not check_services():
        print("Some services are offline. Start all 3 services first.")
        return

    print("Ready! Press Ctrl+C to quit.\n")

    while True:
        print("-" * 40)
        choice = input("Press Enter to type | type 'audio' to use audio file: ").strip().lower()

        if choice == "audio":
            audio_path = input("Enter audio file path: ").strip()
            if not os.path.exists(audio_path):
                print("File not found.")
                continue
            try:
                user_text = transcribe(audio_path)
                print(f"[STT] You said: {user_text}")
            except Exception as e:
                print(f"[STT] Failed: {e}")
                continue
        else:
            user_text = input("You: ").strip()
            if not user_text:
                continue

        # LLM
        try:
            result = get_reply(user_text)
            reply  = result.get("reply", "No reply")
            print(f"[LLM] Priya: {reply}")
            print(f"      Emotion: {result.get('emotion')} | Lang: {result.get('detected_language')}")
            if result.get("faq_matches"):
                print(f"      FAQ matches: {len(result['faq_matches'])}")
        except Exception as e:
            print(f"[LLM] Failed: {e}")
            continue

        # TTS
        try:
            speak(reply)
        except Exception as e:
            print(f"[TTS] Failed: {e}")

if __name__ == "__main__":
    run_voice_assistant()