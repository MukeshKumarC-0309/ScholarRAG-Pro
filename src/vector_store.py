"""Module 1B: NumPy Hybrid Vector Store with BM25, MMR, Filtering & Persistence.

Stores dense float32 embeddings in NumPy arrays alongside DocumentChunk metadata,
supports fast cosine similarity + BM25 hybrid retrieval, Maximal Marginal Relevance
(MMR) diversification, and automatic disk persistence.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from src.document_processor import DocumentChunk, DocumentRecord
from src.embeddings import EmbeddingEngine


@dataclass
class RetrievalResult:
    """A retrieved chunk along with its relevance scores."""

    chunk: DocumentChunk
    score: float
    dense_score: float
    lexical_score: float


class NumpyVectorStore:
    """Persistent NumPy-backed hybrid vector database."""

    def __init__(
        self,
        embedding_engine: EmbeddingEngine,
        persist_dir: Path | None = None,
    ) -> None:
        self.embedding_engine = embedding_engine
        self.persist_dir = Path(persist_dir) if persist_dir else None

        self.embeddings: np.ndarray | None = None  # shape: (N, D)
        self.chunks: list[DocumentChunk] = []
        self.documents: dict[str, DocumentRecord] = {}

        # BM25 cached index
        self._tokenized_chunks: list[list[str]] = []
        self._df: Counter[str] = Counter()
        self._avgdl: float = 1.0

        if self.persist_dir:
            self.load()

    @property
    def total_chunks(self) -> int:
        return len(self.chunks)

    @property
    def total_documents(self) -> int:
        return len(self.documents)

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    def _rebuild_bm25(self) -> None:
        self._tokenized_chunks = [self._tokenize(c.text) for c in self.chunks]
        self._df = Counter()
        total_len = 0
        for toks in self._tokenized_chunks:
            total_len += len(toks)
            for term in set(toks):
                self._df[term] += 1
        self._avgdl = (total_len / len(self.chunks)) if self.chunks else 1.0

    def _bm25_scores(self, query: str, k1: float = 1.5, b: float = 0.75) -> np.ndarray:
        n_docs = len(self.chunks)
        if n_docs == 0:
            return np.zeros(0, dtype=np.float32)

        q_terms = self._tokenize(query)
        scores = np.zeros(n_docs, dtype=np.float32)
        if not q_terms:
            return scores

        for idx, doc_toks in enumerate(self._tokenized_chunks):
            if not doc_toks:
                continue
            tf_map = Counter(doc_toks)
            dl = len(doc_toks)
            denom_norm = k1 * (1.0 - b + b * (dl / max(self._avgdl, 1e-6)))
            doc_score = 0.0
            for term in q_terms:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                df = self._df.get(term, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                doc_score += idf * ((tf * (k1 + 1.0)) / (tf + denom_norm))
            scores[idx] = doc_score

        max_score = float(scores.max()) if scores.size else 0.0
        if max_score > 1e-9:
            scores = scores / max_score
        return scores

    def add_documents(
        self,
        records: Sequence[DocumentRecord],
        chunks: Sequence[DocumentChunk],
    ) -> int:
        """Embed and append new chunks and document records."""
        if not chunks:
            return 0

        texts = [c.text for c in chunks]
        new_embs = self.embedding_engine.encode(texts)

        if self.embeddings is None or self.embeddings.size == 0:
            self.embeddings = new_embs
        else:
            if new_embs.shape[1] != self.embeddings.shape[1]:
                # Dimension mismatch (e.g. switched embedding backend): re-embed all
                all_texts = [c.text for c in self.chunks] + texts
                self.embeddings = self.embedding_engine.encode(all_texts)
            else:
                self.embeddings = np.vstack([self.embeddings, new_embs])

        self.chunks.extend(chunks)
        for rec in records:
            self.documents[rec.doc_id] = rec

        self._rebuild_bm25()
        self.save()
        return len(chunks)

    def remove_document(self, doc_id: str) -> bool:
        """Remove a document and all its chunks from the vector store."""
        if doc_id not in self.documents:
            return False

        keep_indices = [i for i, c in enumerate(self.chunks) if c.doc_id != doc_id]
        self.chunks = [self.chunks[i] for i in keep_indices]
        if self.embeddings is not None:
            if keep_indices:
                self.embeddings = self.embeddings[keep_indices]
            else:
                self.embeddings = None
        del self.documents[doc_id]
        self._rebuild_bm25()
        self.save()
        return True

    def clear(self) -> None:
        """Clear all indexed documents and vectors."""
        self.embeddings = None
        self.chunks = []
        self.documents = {}
        self._tokenized_chunks = []
        self._df = Counter()
        self._avgdl = 1.0
        self.save()

    def get_all_topics(self, doc_type: str | None = None) -> list[str]:
        """Return deduplicated list of topics across indexed documents."""
        counts: Counter[str] = Counter()
        for rec in self.documents.values():
            if doc_type and rec.doc_type != doc_type:
                continue
            for topic in rec.topics:
                counts[topic] += 1
        return [t for t, _ in counts.most_common(30)]

    def get_chunks_by_filter(
        self,
        doc_names: Iterable[str] | None = None,
        doc_types: Iterable[str] | None = None,
    ) -> list[DocumentChunk]:
        """Return all chunks matching optional document name/type filters."""
        name_set = set(doc_names) if doc_names else None
        type_set = set(doc_types) if doc_types else None
        out: list[DocumentChunk] = []
        for c in self.chunks:
            if name_set is not None and c.doc_name not in name_set:
                continue
            if type_set is not None and c.doc_type not in type_set:
                continue
            out.append(c)
        return out

    def search(
        self,
        query: str,
        top_k: int = 6,
        doc_names: Sequence[str] | None = None,
        doc_types: Sequence[str] | None = None,
        hybrid_alpha: float = 0.72,
        use_mmr: bool = True,
        mmr_lambda: float = 0.75,
        min_score: float = 0.05,
    ) -> list[RetrievalResult]:
        """Hybrid dense + BM25 search with optional MMR diversification."""
        if not self.chunks or self.embeddings is None or self.embeddings.size == 0:
            return []

        name_set = set(doc_names) if doc_names else None
        type_set = set(doc_types) if doc_types else None

        valid_mask = np.array(
            [
                (name_set is None or c.doc_name in name_set)
                and (type_set is None or c.doc_type in type_set)
                for c in self.chunks
            ],
            dtype=bool,
        )
        if not valid_mask.any():
            return []

        q_vec = self.embedding_engine.encode_query(query)
        if q_vec.shape[0] != self.embeddings.shape[1]:
            # Re-encode existing chunks if backend changed
            self.embeddings = self.embedding_engine.encode([c.text for c in self.chunks])

        dense_scores = np.clip(self.embeddings @ q_vec, -1.0, 1.0)
        # Normalize cosine [-1, 1] -> [0, 1]
        dense_norm = (dense_scores + 1.0) * 0.5
        bm25_scores = self._bm25_scores(query)

        combined = hybrid_alpha * dense_norm + (1.0 - hybrid_alpha) * bm25_scores
        combined = np.where(valid_mask, combined, -1.0)

        candidate_count = min(int(valid_mask.sum()), max(top_k * 3, 18))
        candidate_indices = np.argsort(combined)[::-1][:candidate_count].tolist()
        candidate_indices = [i for i in candidate_indices if combined[i] >= min_score]
        if not candidate_indices:
            # Always return best matches even if low similarity
            candidate_indices = np.argsort(combined)[::-1][: min(top_k, int(valid_mask.sum()))].tolist()

        if not use_mmr or len(candidate_indices) <= 1:
            selected = candidate_indices[:top_k]
        else:
            selected = self._mmr_select(
                candidate_indices=candidate_indices,
                relevance_scores=combined,
                top_k=top_k,
                mmr_lambda=mmr_lambda,
            )

        return [
            RetrievalResult(
                chunk=self.chunks[idx],
                score=float(combined[idx]),
                dense_score=float(dense_scores[idx]),
                lexical_score=float(bm25_scores[idx]),
            )
            for idx in selected
        ]

    def _mmr_select(
        self,
        candidate_indices: list[int],
        relevance_scores: np.ndarray,
        top_k: int,
        mmr_lambda: float,
    ) -> list[int]:
        """Select top_k diverse yet relevant indices via Maximal Marginal Relevance."""
        assert self.embeddings is not None
        selected: list[int] = [candidate_indices[0]]
        remaining = candidate_indices[1:]

        while len(selected) < top_k and remaining:
            best_idx = remaining[0]
            best_mmr = -1e9
            sel_vecs = self.embeddings[selected]

            for cand in remaining:
                cand_vec = self.embeddings[cand]
                redundancy = float(np.max(sel_vecs @ cand_vec))
                mmr_val = mmr_lambda * float(relevance_scores[cand]) - (1.0 - mmr_lambda) * redundancy
                if mmr_val > best_mmr:
                    best_mmr = mmr_val
                    best_idx = cand

            selected.append(best_idx)
            remaining.remove(best_idx)

        return selected

    def save(self) -> None:
        """Persist embeddings and metadata to disk."""
        if not self.persist_dir:
            return
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        meta_path = self.persist_dir / "metadata.json"
        vec_path = self.persist_dir / "embeddings.npz"

        payload = {
            "documents": {k: v.to_dict() for k, v in self.documents.items()},
            "chunks": [c.to_dict() for c in self.chunks],
        }
        meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        if self.embeddings is not None and self.embeddings.size > 0:
            np.savez_compressed(vec_path, embeddings=self.embeddings)
        elif vec_path.exists():
            vec_path.unlink()

    def load(self) -> bool:
        """Load persisted embeddings and metadata from disk if available."""
        if not self.persist_dir:
            return False
        meta_path = self.persist_dir / "metadata.json"
        vec_path = self.persist_dir / "embeddings.npz"
        if not meta_path.exists():
            return False

        try:
            payload = json.loads(meta_path.read_text(encoding="utf-8"))
            self.documents = {
                k: DocumentRecord.from_dict(v)
                for k, v in payload.get("documents", {}).items()
            }
            self.chunks = [DocumentChunk.from_dict(c) for c in payload.get("chunks", [])]
            if vec_path.exists():
                data = np.load(vec_path)
                self.embeddings = data["embeddings"].astype(np.float32)
            elif self.chunks:
                self.embeddings = self.embedding_engine.encode([c.text for c in self.chunks])
            else:
                self.embeddings = None
            self._rebuild_bm25()
            return True
        except Exception:
            self.documents = {}
            self.chunks = []
            self.embeddings = None
            return False
