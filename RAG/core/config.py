from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------
# Project directories
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BASE_DIR.parent

DATA_DIR = Path(os.getenv("AURA_DATA_DIR", str(BASE_DIR / "data"))).resolve()
WORKSPACES_DIR = DATA_DIR / "workspaces"
CONVERSATIONS_DIR = DATA_DIR / "conversations"
DB_PATH = Path(os.getenv("AURA_DB_PATH", str(DATA_DIR / "aura.db"))).resolve()
FRONTEND_DIST_DIR = REPO_ROOT / "frontend" / "dist"

# ---------------------------------------------------------
# AI / RAG configuration
# ---------------------------------------------------------

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").strip().lower()
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()

EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "auto").strip().lower()
GEMINI_EMBEDDING_MODEL = os.getenv(
    "GEMINI_EMBEDDING_MODEL",
    "text-embedding-004",
).strip()

TOP_K = max(1, min(int(os.getenv("TOP_K", "6")), 20))
HYBRID_ALPHA = max(0.0, min(float(os.getenv("HYBRID_ALPHA", "0.62")), 1.0))
CHUNK_SIZE = max(200, min(int(os.getenv("CHUNK_SIZE", "900")), 4000))
CHUNK_OVERLAP = max(0, min(int(os.getenv("CHUNK_OVERLAP", "180")), 1000))
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "50")) * 1024 * 1024
MAX_REWRITE_RETRIES = int(os.getenv("MAX_REWRITE_RETRIES", "1"))
RELEVANCE_THRESHOLD = float(os.getenv("RELEVANCE_THRESHOLD", "0.14"))
OCR_DPI = max(150, min(int(os.getenv("OCR_DPI", "240")), 400))
OCR_LANG = os.getenv("OCR_LANG", "eng").strip()

# ---------------------------------------------------------
# Server & security configuration
# ---------------------------------------------------------

APP_NAME = "AURA"
APP_TAGLINE = "Intelligence, Grounded."
APP_VERSION = "1.0.0"

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
    ).split(",")
    if o.strip()
]

RATE_LIMIT_REQUESTS_PER_MINUTE = int(os.getenv("RATE_LIMIT_RPM", "120"))

SUPPORTED_EXTENSIONS = {
    ".pdf": "pdf",
    ".txt": "text",
    ".md": "markdown",
    ".docx": "docx",
    ".csv": "csv",
    ".json": "json",
    ".html": "html",
    ".htm": "html",
    # Direct scanned image / screenshot OCR
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".tif": "image",
    ".tiff": "image",
    ".bmp": "image",
}

# ---------------------------------------------------------
# Create required directories
# ---------------------------------------------------------

for _dir in (DATA_DIR, WORKSPACES_DIR, CONVERSATIONS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)
