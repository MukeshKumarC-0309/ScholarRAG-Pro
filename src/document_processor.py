"""Module 2: Document Processing Pipeline.

Handles multi-PDF ingestion via PyMuPDF (fitz), page-level text extraction,
section heading detection, sentence-aware overlapping chunking, topic extraction,
and strict preservation of document names and page references.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Iterable, Sequence

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    fitz = None


STOPWORDS = frozenset({
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "into", "their", "they",
    "them", "which", "when", "where", "what", "who", "how", "why", "also", "more",
    "most", "such", "than", "then", "there", "these", "those", "been", "being",
    "each", "other", "some", "only", "very", "used", "using", "uses", "use",
    "between", "through", "during", "before", "after", "above", "below", "under",
    "over", "about", "against", "within", "without", "because", "while", "should",
    "could", "would", "may", "might", "must", "shall", "one", "two", "three",
    "first", "second", "third", "new", "data", "page", "chapter", "unit", "section",
    "example", "note", "figure", "table", "given", "following", "based", "called",
    "known", "type", "types", "system", "systems", "process", "value", "values",
})


@dataclass
class DocumentChunk:
    """A single indexed text chunk with full source provenance."""

    chunk_id: str
    doc_id: str
    doc_name: str
    doc_type: str  # "study_material" | "pyq" | "syllabus"
    page_number: int
    total_pages: int
    chunk_index: int
    text: str
    section_heading: str = ""
    topics: list[str] = field(default_factory=list)
    word_count: int = 0
    char_count: int = 0

    @property
    def citation(self) -> str:
        """Human-readable citation label."""
        return f"[{self.doc_name}, p. {self.page_number}]"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DocumentChunk":
        return cls(**data)


@dataclass
class DocumentRecord:
    """Metadata summary for an ingested document."""

    doc_id: str
    doc_name: str
    doc_type: str
    file_hash: str
    total_pages: int
    total_chunks: int
    total_words: int
    topics: list[str] = field(default_factory=list)
    ingested_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DocumentRecord":
        return cls(**data)


class DocumentProcessor:
    """Processes multiple PDFs / text files into provenance-rich chunks."""

    HEADING_PATTERNS = (
        re.compile(r"^(?:UNIT|CHAPTER|MODULE|PART|SECTION)\s*[\dIVX]+[:.\-\s]+(.+)$", re.I),
        re.compile(r"^\d+(?:\.\d+){0,2}\s+([A-Z][A-Za-z0-9\s,&()/\-]{3,75})$"),
        re.compile(r"^([A-Z][A-Z0-9\s,&()/\-]{4,60})$"),
    )

    def __init__(
        self,
        chunk_size: int = 850,
        chunk_overlap: int = 160,
        min_chunk_chars: int = 80,
    ) -> None:
        self.chunk_size = max(200, chunk_size)
        self.chunk_overlap = min(chunk_overlap, self.chunk_size // 2)
        self.min_chunk_chars = min_chunk_chars

    @staticmethod
    def compute_hash(raw_bytes: bytes) -> str:
        return hashlib.sha256(raw_bytes).hexdigest()[:16]

    @staticmethod
    def clean_text(text: str) -> str:
        """Normalize whitespace and repair hyphenated line breaks."""
        if not text:
            return ""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # Fix line-break hyphenations like "algo-\nrithm"
        text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
        # Collapse excessive spaces while keeping paragraph breaks
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def detect_heading(self, text: str, fallback: str = "") -> str:
        """Extract the most likely section heading from the start of a page/chunk."""
        for line in text.splitlines()[:10]:
            stripped = line.strip()
            if not stripped or len(stripped) < 4 or len(stripped) > 90:
                continue
            for pat in self.HEADING_PATTERNS:
                m = pat.match(stripped)
                if m:
                    heading = stripped if len(stripped) <= 75 else m.group(1).strip()
                    if not heading.isdigit():
                        return heading.title() if heading.isupper() else heading
        return fallback

    @staticmethod
    def extract_topics(text: str, top_n: int = 6) -> list[str]:
        """Extract salient domain keywords/topics from text using unigrams & bigrams."""
        tokens = re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", text.lower())
        filtered = [t for t in tokens if t not in STOPWORDS and not t.isdigit()]
        if not filtered:
            return []

        unigram_counts = Counter(filtered)
        bigrams = [
            f"{filtered[i]} {filtered[i + 1]}"
            for i in range(len(filtered) - 1)
            if filtered[i] != filtered[i + 1]
        ]
        bigram_counts = Counter(bigrams)

        scored: list[tuple[str, float]] = []
        for phrase, count in bigram_counts.most_common(top_n * 2):
            if count >= 2:
                scored.append((phrase.title(), count * 2.2))
        for word, count in unigram_counts.most_common(top_n * 2):
            if len(word) >= 4:
                scored.append((word.title(), float(count)))

        scored.sort(key=lambda x: x[1], reverse=True)
        seen: set[str] = set()
        topics: list[str] = []
        for label, _ in scored:
            key = label.lower()
            if key not in seen and not any(key in s for s in seen):
                seen.add(key)
                topics.append(label)
            if len(topics) >= top_n:
                break
        return topics

    @staticmethod
    def split_into_sentences(text: str) -> list[str]:
        """Split text into sentences while respecting paragraphs and bullet points."""
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        units: list[str] = []
        for para in paragraphs:
            if len(para) <= 220:
                units.append(para)
                continue
            sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])", para)
            for s in sents:
                s = s.strip()
                if s:
                    units.append(s)
        return units

    def chunk_page_text(self, page_text: str) -> list[str]:
        """Chunk a single page's text with sentence awareness and overlap."""
        cleaned = self.clean_text(page_text)
        if not cleaned:
            return []
        if len(cleaned) <= self.chunk_size:
            return [cleaned] if len(cleaned) >= self.min_chunk_chars else [cleaned]

        units = self.split_into_sentences(cleaned)
        chunks: list[str] = []
        current: list[str] = []
        current_len = 0

        for unit in units:
            unit_len = len(unit)
            if unit_len > self.chunk_size:
                # Flush current buffer before slicing an oversized paragraph
                if current:
                    chunks.append(" ".join(current).strip())
                    current, current_len = [], 0
                start = 0
                while start < unit_len:
                    end = min(start + self.chunk_size, unit_len)
                    piece = unit[start:end].strip()
                    if piece:
                        chunks.append(piece)
                    if end >= unit_len:
                        break
                    start = max(end - self.chunk_overlap, start + 1)
                continue

            if current_len + unit_len + 1 > self.chunk_size and current:
                chunk_text = " ".join(current).strip()
                if chunk_text:
                    chunks.append(chunk_text)
                # Build overlap tail from end of current units
                overlap_units: list[str] = []
                overlap_len = 0
                for prev in reversed(current):
                    if overlap_len + len(prev) + 1 <= self.chunk_overlap:
                        overlap_units.insert(0, prev)
                        overlap_len += len(prev) + 1
                    else:
                        break
                current = overlap_units
                current_len = overlap_len

            current.append(unit)
            current_len += unit_len + 1

        if current:
            tail = " ".join(current).strip()
            if tail:
                if chunks and len(tail) < self.min_chunk_chars:
                    chunks[-1] = f"{chunks[-1]} {tail}".strip()
                else:
                    chunks.append(tail)

        return chunks

    def extract_pdf_pages(self, raw_bytes: bytes, doc_name: str) -> list[tuple[int, str]]:
        """Extract (1-based page_number, text) tuples from PDF bytes using PyMuPDF."""
        if fitz is None:
            raise RuntimeError(
                "PyMuPDF (fitz) is not installed. Run `pip install pymupdf`."
            )
        pages: list[tuple[int, str]] = []
        with fitz.open(stream=raw_bytes, filetype="pdf") as pdf:
            for idx, page in enumerate(pdf, start=1):
                # 'text' preserves natural reading order across columns/blocks
                raw_text = page.get_text("text") or ""
                cleaned = self.clean_text(raw_text)
                if cleaned:
                    pages.append((idx, cleaned))
        return pages

    def process_bytes(
        self,
        raw_bytes: bytes,
        doc_name: str,
        doc_type: str = "study_material",
    ) -> tuple[DocumentRecord, list[DocumentChunk]]:
        """Process a single PDF, TXT, or MD file from raw bytes."""
        file_hash = self.compute_hash(raw_bytes)
        doc_id = f"{Path(doc_name).stem[:32]}_{file_hash[:8]}"
        ext = Path(doc_name).suffix.lower()

        if ext == ".pdf":
            pages = self.extract_pdf_pages(raw_bytes, doc_name)
        elif ext in {".txt", ".md"}:
            decoded = raw_bytes.decode("utf-8", errors="ignore")
            cleaned = self.clean_text(decoded)
            pages = [(1, cleaned)] if cleaned else []
        else:
            raise ValueError(f"Unsupported file format '{ext}' for {doc_name}. Use PDF, TXT, or MD.")

        total_pages = max((p for p, _ in pages), default=0)
        chunks: list[DocumentChunk] = []
        all_text_parts: list[str] = []
        current_heading = Path(doc_name).stem.replace("_", " ").title()
        chunk_counter = 0

        for page_num, page_text in pages:
            all_text_parts.append(page_text)
            current_heading = self.detect_heading(page_text, fallback=current_heading)
            page_chunks = self.chunk_page_text(page_text)

            for text in page_chunks:
                chunk_counter += 1
                chunk_topics = self.extract_topics(text, top_n=4)
                chunk = DocumentChunk(
                    chunk_id=f"{doc_id}_p{page_num}_c{chunk_counter}",
                    doc_id=doc_id,
                    doc_name=doc_name,
                    doc_type=doc_type,
                    page_number=page_num,
                    total_pages=total_pages,
                    chunk_index=chunk_counter,
                    text=text,
                    section_heading=current_heading,
                    topics=chunk_topics,
                    word_count=len(text.split()),
                    char_count=len(text),
                )
                chunks.append(chunk)

        full_text = "\n".join(all_text_parts)
        doc_topics = self.extract_topics(full_text, top_n=8)
        record = DocumentRecord(
            doc_id=doc_id,
            doc_name=doc_name,
            doc_type=doc_type,
            file_hash=file_hash,
            total_pages=total_pages,
            total_chunks=len(chunks),
            total_words=len(full_text.split()),
            topics=doc_topics,
        )
        return record, chunks

    def process_file(
        self,
        file_path: str | Path,
        doc_type: str = "study_material",
    ) -> tuple[DocumentRecord, list[DocumentChunk]]:
        path = Path(file_path)
        return self.process_bytes(path.read_bytes(), path.name, doc_type=doc_type)

    def process_multiple(
        self,
        files: Sequence[tuple[str, bytes]],
        doc_type: str = "study_material",
        existing_hashes: Iterable[str] = (),
    ) -> tuple[list[DocumentRecord], list[DocumentChunk], list[str]]:
        """Process multiple uploaded files, skipping exact duplicates."""
        known_hashes = set(existing_hashes)
        records: list[DocumentRecord] = []
        all_chunks: list[DocumentChunk] = []
        skipped: list[str] = []

        for filename, raw_bytes in files:
            fhash = self.compute_hash(raw_bytes)
            if fhash in known_hashes:
                skipped.append(filename)
                continue
            record, chunks = self.process_bytes(raw_bytes, filename, doc_type=doc_type)
            known_hashes.add(fhash)
            records.append(record)
            all_chunks.extend(chunks)

        return records, all_chunks, skipped
