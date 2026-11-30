"""Module 1A: Embedding Engine using Sentence Transformers & NumPy.

Provides L2-normalized float32 embeddings with SentenceTransformer (`all-MiniLM-L6-v2`)
and a fast deterministic NumPy hashed-n-gram fallback if model weights cannot be loaded.
"""

from __future__ import annotations

import hashlib
import re
from typing import Sequence
import numpy as np


class EmbeddingEngine:
    """Wrapper around SentenceTransformer with NumPy normalization and offline fallback."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", fallback_dim: int = 384) -> None:
        self.model_name = model_name
        self.fallback_dim = fallback_dim
        self._model = None
        self._backend: str = "uninitialized"
        self._load_error: str | None = None

    @property
    def backend_name(self) -> str:
        if self._backend == "uninitialized":
            self._ensure_loaded()
        return self._backend

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def _ensure_loaded(self) -> None:
        if self._backend != "uninitialized":
            return
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
            self._backend = f"SentenceTransformer ({self.model_name})"
        except Exception as exc:  # pragma: no cover - graceful offline fallback
            self._model = None
            self._backend = "NumPy Hashed TF-IDF Fallback"
            self._load_error = str(exc)

    def _fallback_encode(self, texts: Sequence[str]) -> np.ndarray:
        """Deterministic feature-hashed n-gram embedding in NumPy."""
        vectors = np.zeros((len(texts), self.fallback_dim), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            tokens = re.findall(r"[a-z0-9]+", text.lower())
            features = list(tokens) + [
                f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)
            ]
            for feat in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                h_val = int.from_bytes(digest[:4], "little")
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                bucket = h_val % self.fallback_dim
                vectors[row_idx, bucket] += sign
        return self.l2_normalize(vectors)

    @staticmethod
    def l2_normalize(matrix: np.ndarray) -> np.ndarray:
        arr = np.asarray(matrix, dtype=np.float32)
        if arr.ndim == 1:
            norm = np.linalg.norm(arr)
            return arr / norm if norm > 1e-12 else arr
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms > 1e-12, norms, 1.0)
        return arr / norms

    def encode(self, texts: Sequence[str], batch_size: int = 32) -> np.ndarray:
        """Encode a sequence of texts into L2-normalized (N, D) float32 NumPy array."""
        if not texts:
            return np.zeros((0, self.fallback_dim), dtype=np.float32)

        self._ensure_loaded()
        if self._model is not None:
            embs = self._model.encode(
                list(texts),
                batch_size=batch_size,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            return np.asarray(embs, dtype=np.float32)

        return self._fallback_encode(texts)

    def encode_query(self, query: str) -> np.ndarray:
        """Encode a single query string into a 1D L2-normalized float32 vector."""
        return self.encode([query])[0]
