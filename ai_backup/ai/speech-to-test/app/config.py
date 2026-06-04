from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

MODEL_NAME = "ai4bharat/indic-conformer-600m-multilingual"

SAMPLE_RATE = 16000
LANGUAGE = "ta"
DECODER = "ctc"