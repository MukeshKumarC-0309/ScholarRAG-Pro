"""Central configuration for ScholarRAG Pro."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
VECTOR_STORE_DIR = DATA_DIR / "vector_store"
SAMPLE_DOCS_DIR = DATA_DIR / "sample_docs"
EXPORT_DIR = DATA_DIR / "exports"
ANALYTICS_DB_PATH = DATA_DIR / "analytics.db"

for _dir in (DATA_DIR, UPLOAD_DIR, VECTOR_STORE_DIR, SAMPLE_DOCS_DIR, EXPORT_DIR):
    _dir.mkdir(parents=True, exist_ok=True)


# Current Gemini 4 & 3.5 models (per Google GenAI SDK)
AVAILABLE_GEMINI_MODELS = [
    "gemini-4-hydrogen",
    "gemini-4-argon",
    "gemini-4-neon",
    "gemini-3.5-flash-lite",
]

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_DEFAULT_MODEL", "gemini-4-hydrogen")
if DEFAULT_GEMINI_MODEL not in AVAILABLE_GEMINI_MODELS:
    DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"

DEFAULT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")


@dataclass
class AppConfig:
    """Runtime configuration parameters."""

    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = DEFAULT_GEMINI_MODEL
    embedding_model: str = DEFAULT_EMBEDDING_MODEL

    # Chunking defaults
    chunk_size: int = 850
    chunk_overlap: int = 160
    min_chunk_chars: int = 80

    # Retrieval defaults
    top_k: int = 6
    hybrid_alpha: float = 0.72  # Weight for dense semantic score (1 - alpha for BM25)
    mmr_lambda: float = 0.75    # Relevance vs diversity trade-off
    min_similarity: float = 0.15

    # UI / Branding
    app_title: str = "ScholarRAG Pro"
    app_subtitle: str = "AI Academic RAG Tutor, Exam Paper Generator & Adaptive Quiz Analytics"
