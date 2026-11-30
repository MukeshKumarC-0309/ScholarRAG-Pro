"""Module 3A: PYQ (Previous Year Question Paper) Analyzer.

Extracts question patterns, marks distributions, recurring high-weightage topics,
section structures, and Bloom's taxonomy profiles from uploaded PYQ documents.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Sequence

from src.document_processor import DocumentChunk, DocumentProcessor
from .models import PYQAnalysis


BLOOM_VERBS: dict[str, tuple[str, ...]] = {
    "Remember": ("define", "state", "list", "name", "identify", "recall", "what is"),
    "Understand": ("explain", "describe", "discuss", "distinguish", "summarize", "illustrate", "why"),
    "Apply": ("solve", "calculate", "compute", "apply", "demonstrate", "trace", "implement"),
    "Analyze": ("compare", "contrast", "analyze", "differentiate", "examine", "evaluate complexity"),
    "Evaluate": ("evaluate", "justify", "critique", "assess", "prove", "verify"),
    "Create": ("design", "construct", "formulate", "propose", "develop", "architect"),
}


class PYQAnalyzer:
    """Analyzes previous-year exam papers to guide realistic mock paper generation."""

    QUESTION_LINE_RE = re.compile(
        r"^(?:Q\.?\s*\d+[\.\):]?|\d+[\.\)])\s+(.+)$", re.IGNORECASE
    )
    MARKS_RE = re.compile(
        r"[\[\(]\s*(\d+)\s*(?:marks?|m)\s*[\]\)]", re.IGNORECASE
    )
    SECTION_RE = re.compile(
        r"^(SECTION\s+[A-Z0-9].{0,90})$", re.IGNORECASE
    )

    def analyze_chunks(self, pyq_chunks: Sequence[DocumentChunk]) -> PYQAnalysis:
        """Analyze a collection of PYQ DocumentChunks."""
        if not pyq_chunks:
            return PYQAnalysis()

        pyq_files = sorted({c.doc_name for c in pyq_chunks})
        full_text = "\n".join(c.text for c in pyq_chunks)
        lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]

        questions: list[str] = []
        marks_counter: Counter[str] = Counter()
        bloom_counter: Counter[str] = Counter()
        sections: list[str] = []

        for line in lines:
            sec_m = self.SECTION_RE.match(line)
            if sec_m and sec_m.group(1) not in sections:
                sections.append(sec_m.group(1))

            q_m = self.QUESTION_LINE_RE.match(line)
            if q_m:
                q_body = line.strip()
                questions.append(q_body)
                for m_match in self.MARKS_RE.findall(q_body):
                    marks_counter[f"{m_match} Marks"] += 1
                bloom = self._classify_bloom(q_body)
                bloom_counter[bloom] += 1

        # Fallback if PDF text merged questions onto single lines
        if not questions:
            inline_qs = re.findall(r"(Q\d+\.?\s+[^Q\n]{15,240})", full_text)
            for q in inline_qs:
                questions.append(q.strip())
                for m_match in self.MARKS_RE.findall(q):
                    marks_counter[f"{m_match} Marks"] += 1
                bloom_counter[self._classify_bloom(q)] += 1

        topic_text = "\n".join(questions) if questions else full_text
        raw_topics = DocumentProcessor.extract_topics(topic_text, top_n=12)
        lower_corpus = topic_text.lower()
        topic_freq: list[tuple[str, int]] = []
        for topic in raw_topics:
            freq = max(1, lower_corpus.count(topic.lower()))
            topic_freq.append((topic, freq))
        topic_freq.sort(key=lambda x: x[1], reverse=True)

        return PYQAnalysis(
            pyq_files=pyq_files,
            detected_questions_count=len(questions),
            marks_pattern=dict(marks_counter.most_common()),
            top_recurring_topics=topic_freq[:10],
            bloom_distribution=dict(bloom_counter.most_common()),
            section_summary=sections[:8],
            sample_questions=questions[:12],
        )

    @staticmethod
    def _classify_bloom(question_text: str) -> str:
        lower = question_text.lower()
        for level, verbs in BLOOM_VERBS.items():
            if any(v in lower for v in verbs):
                return level
        return "Understand"
