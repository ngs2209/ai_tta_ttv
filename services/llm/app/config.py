MODEL        = "qwen3:8b"
MAX_TOKENS   = 500        # was 250 — Tamil needs much more
TEMPERATURE  = 0.4
MAX_HISTORY  = 20

EMBED_MODEL     = "all-MiniLM-L6-v2"
CHROMA_DIR      = "app/chroma_db"
COLLECTION_NAME = "faq"
TOP_K           = 3
MIN_SCORE       = 0.4