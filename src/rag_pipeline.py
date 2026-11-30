"""Module 1D: Core RAG Pipeline & Grounded Study Chatbot.

Combines hybrid vector retrieval, conversation memory, response style modes,
grounding confidence metrics, and inline `[Document, p. X]` citations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generator, Sequence

from src.llm_client import GeminiLLMClient
from src.vector_store import NumpyVectorStore, RetrievalResult


STUDY_MODES: dict[str, str] = {
    "Balanced Academic": (
        "Provide a clear, well-structured academic explanation grounded strictly in the provided context. "
        "Cite sources inline using [DocumentName, p. X]."
    ),
    "Exam-Ready Detailed": (
        "Write a comprehensive, university-exam-ready answer with clear headings, bullet points, "
        "formal definitions, complexity/formulas if present, and inline citations [DocumentName, p. X]."
    ),
    "Concise Revision": (
        "Provide a crisp, high-yield revision summary in 4-6 bullet points optimized for quick exam review. "
        "Include inline citations [DocumentName, p. X]."
    ),
    "ELI5 (Simple Intuition)": (
        "Explain the concept in simple, intuitive language with relatable analogies while staying faithful "
        "to the uploaded study material. Include inline citations [DocumentName, p. X]."
    ),
    "Formula & Key Terms": (
        "Extract key definitions, equations, theorems, properties, and compare-contrast tables from the context. "
        "Cite every point using [DocumentName, p. X]."
    ),
}


@dataclass
class RAGResponse:
    """Structured output of a RAG query."""

    answer: str
    sources: list[RetrievalResult] = field(default_factory=list)
    confidence: float = 0.0
    mode: str = "Balanced Academic"
    used_fallback: bool = False


class RAGPipeline:
    """End-to-end Retrieval-Augmented Generation pipeline."""

    SYSTEM_PROMPT = (
        "You are ScholarRAG Pro, an expert university academic tutor.\n"
        "RULES:\n"
        "1. Answer ONLY using the provided Context Excerpts from the student's uploaded documents.\n"
        "2. Always include exact inline citations in the format [DocumentName, p. X] for claims and facts.\n"
        "3. If the context does not contain enough information to answer completely, explicitly state what is "
        "missing instead of hallucinating.\n"
        "4. Use clean Markdown formatting (headings, bullet points, bold key terms, LaTeX math if helpful)."
    )

    def __init__(
        self,
        vector_store: NumpyVectorStore,
        llm_client: GeminiLLMClient,
    ) -> None:
        self.vector_store = vector_store
        self.llm_client = llm_client

    @staticmethod
    def _build_context_block(results: Sequence[RetrievalResult]) -> str:
        blocks: list[str] = []
        for idx, res in enumerate(results, start=1):
            c = res.chunk
            heading = f" | Section: {c.section_heading}" if c.section_heading else ""
            blocks.append(
                f"--- Excerpt {idx} | Source: {c.doc_name}, Page {c.page_number}{heading} "
                f"(Relevance: {res.score:.2f}) ---\n{c.text}"
            )
        return "\n\n".join(blocks)

    @staticmethod
    def _format_history(history: Sequence[dict] | None, max_turns: int = 4) -> str:
        if not history:
            return ""
        recent = history[-(max_turns * 2) :]
        lines = []
        for msg in recent:
            role = "Student" if msg.get("role") == "user" else "Tutor"
            content = str(msg.get("content", ""))[:450]
            lines.append(f"{role}: {content}")
        return "\n".join(lines)

    @staticmethod
    def _compute_confidence(results: Sequence[RetrievalResult]) -> float:
        if not results:
            return 0.0
        top_scores = [r.score for r in results[:3]]
        return round(min(1.0, max(0.0, sum(top_scores) / len(top_scores))), 3)

    def retrieve(
        self,
        query: str,
        top_k: int = 6,
        doc_names: Sequence[str] | None = None,
        history: Sequence[dict] | None = None,
    ) -> list[RetrievalResult]:
        """Retrieve relevant chunks, enriching short follow-up queries with recent context."""
        effective_query = query.strip()
        if history and len(effective_query.split()) <= 5:
            prev_user = [m["content"] for m in history if m.get("role") == "user"]
            if prev_user:
                effective_query = f"{prev_user[-1]} {effective_query}"

        return self.vector_store.search(
            query=effective_query,
            top_k=top_k,
            doc_names=doc_names,
        )

    def _build_prompt(
        self,
        query: str,
        results: Sequence[RetrievalResult],
        mode: str,
        history: Sequence[dict] | None,
    ) -> str:
        mode_guidance = STUDY_MODES.get(mode, STUDY_MODES["Balanced Academic"])
        context_block = self._build_context_block(results)
        history_block = self._format_history(history)

        parts = [f"Response Mode Instructions: {mode_guidance}"]
        if history_block:
            parts.append(f"Recent Conversation:\n{history_block}")
        parts.append(f"Retrieved Context Excerpts:\n{context_block}")
        parts.append(f"Student Question: {query}")
        return "\n\n".join(parts)

    def _extractive_fallback(self, query: str, results: Sequence[RetrievalResult]) -> str:
        """Structured extractive summary used when no Gemini API key is set."""
        if not results:
            return (
                "No relevant passages were found in the uploaded documents. "
                "Please upload PDFs or load the Demo Course Pack in the Knowledge Base tab."
            )
        lines = [
            f"> **Offline Extractive Mode** *(Add your `GEMINI_API_KEY` in the sidebar for full Gemini 4 synthesis)*\n",
            f"### Top Relevant Excerpts for: *\"{query}\"*\n",
        ]
        for idx, res in enumerate(results[:4], start=1):
            c = res.chunk
            lines.append(
                f"{idx}. **{c.section_heading or c.doc_name}** {c.citation} *(score: {res.score:.2f})*\n"
                f"   > {c.text}\n"
            )
        return "\n".join(lines)

    def answer(
        self,
        query: str,
        top_k: int = 6,
        doc_names: Sequence[str] | None = None,
        mode: str = "Balanced Academic",
        history: Sequence[dict] | None = None,
    ) -> RAGResponse:
        """Run full RAG pipeline synchronously."""
        results = self.retrieve(query, top_k=top_k, doc_names=doc_names, history=history)
        confidence = self._compute_confidence(results)

        if not results:
            return RAGResponse(
                answer="I couldn't find any indexed content matching your query. Upload PDFs or load the Demo Course Pack first.",
                sources=[],
                confidence=0.0,
                mode=mode,
                used_fallback=True,
            )

        if not self.llm_client.is_configured:
            return RAGResponse(
                answer=self._extractive_fallback(query, results),
                sources=results,
                confidence=confidence,
                mode=mode,
                used_fallback=True,
            )

        prompt = self._build_prompt(query, results, mode, history)
        answer_text = self.llm_client.generate_text(
            prompt=prompt,
            system_instruction=self.SYSTEM_PROMPT,
            max_output_tokens=2048,
        )
        return RAGResponse(
            answer=answer_text,
            sources=results,
            confidence=confidence,
            mode=mode,
            used_fallback=False,
        )

    def stream_answer(
        self,
        query: str,
        top_k: int = 6,
        doc_names: Sequence[str] | None = None,
        mode: str = "Balanced Academic",
        history: Sequence[dict] | None = None,
    ) -> tuple[Generator[str, None, None], list[RetrievalResult], float, bool]:
        """Run retrieval immediately and return a token stream generator + metadata."""
        results = self.retrieve(query, top_k=top_k, doc_names=doc_names, history=history)
        confidence = self._compute_confidence(results)

        if not results or not self.llm_client.is_configured:
            fallback_text = self._extractive_fallback(query, results)

            def _single():
                yield fallback_text

            return _single(), results, confidence, True

        prompt = self._build_prompt(query, results, mode, history)
        gen = self.llm_client.stream_text(
            prompt=prompt,
            system_instruction=self.SYSTEM_PROMPT,
            max_output_tokens=2048,
        )
        return gen, results, confidence, False
