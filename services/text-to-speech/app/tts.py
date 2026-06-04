from pathlib import Path
from piper import PiperVoice

BASE_DIR = Path(__file__).resolve().parent

model_path = BASE_DIR / "models" / "en_US-lessac-medium.onnx"
config_path = BASE_DIR / "models" / "en_US-lessac-medium.onnx.json"

print("Model path:", model_path)
print("Config path:", config_path)

print("Loading English Piper voice...")

voice = PiperVoice.load(
    str(model_path),
    config_path=str(config_path),
    use_cuda=False
)

print("Voice loaded successfully.")