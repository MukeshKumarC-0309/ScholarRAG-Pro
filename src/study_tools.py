"""Module 4C: Interactive Flashcards & Exam Cheat-Sheet Generator.

Generates active-recall flashcard decks and structured high-yield revision
cheat sheets strictly grounded in the uploaded PDFs, with exact page citations.
"""

from __future__ import annotations

import io
import re
from typing import Sequence
from xml.sax.saxutils import escape

from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from src.document_processor import DocumentChunk
from src.llm_client import GeminiLLMClient
from src.vector_store import NumpyVectorStore


class FlashcardItem(BaseModel):
    """Single active-recall study flashcard."""

    front: str = Field(description="Concise question, term, or prompt on the front of the card.")
    back: str = Field(description="Clear, exam-ready explanation, formula, or answer on the back.")
    topic: str = Field(description="Short topic label.")
    source_doc: str = Field(description="Exact uploaded document filename.")
    source_page: int = Field(default=1, description="1-based page number.")


class _LLMFlashcardPayload(BaseModel):
    cards: list[FlashcardItem]


class StudyToolsEngine:
    """Generates active-recall flashcards and 1-page exam cheat sheets."""

    def __init__(
        self,
        vector_store: NumpyVectorStore,
        llm_client: GeminiLLMClient,
    ) -> None:
        self.vector_store = vector_store
        self.llm_client = llm_client

    def _select_chunks(
        self,
        selected_docs: Sequence[str] | None = None,
        focus_topics: Sequence[str] | None = None,
        max_chunks: int = 12,
    ) -> list[DocumentChunk]:
        if focus_topics:
            hits = self.vector_store.search(
                query=" ".join(focus_topics),
                top_k=max_chunks,
                doc_names=selected_docs,
                doc_types=["study_material", "syllabus"],
                use_mmr=True,
            )
            if hits:
                return [h.chunk for h in hits]

        pool = self.vector_store.get_chunks_by_filter(
            doc_names=selected_docs,
            doc_types=["study_material", "syllabus"],
        )
        if not pool:
            pool = self.vector_store.get_chunks_by_filter(doc_names=selected_docs)
        if len(pool) <= max_chunks:
            return pool
        step = max(1, len(pool) // max_chunks)
        return pool[::step][:max_chunks]

    def generate_flashcards(
        self,
        num_cards: int = 8,
        selected_docs: Sequence[str] | None = None,
        focus_topics: Sequence[str] | None = None,
    ) -> tuple[list[FlashcardItem], bool]:
        chunks = self._select_chunks(selected_docs, focus_topics, max_chunks=max(10, num_cards))
        if not chunks:
            raise ValueError("No study material indexed yet. Upload PDFs or load the Demo Course Pack.")

        if not self.llm_client.is_configured:
            cards: list[FlashcardItem] = []
            for idx in range(num_cards):
                ch = chunks[idx % len(chunks)]
                topic = (ch.topics[0] if ch.topics else ch.section_heading) or "Core Concept"
                sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ch.text) if len(s.strip()) > 35]
                answer = " ".join(sents[:2]) if sents else ch.text[:260]
                cards.append(
                    FlashcardItem(
                        front=f"What are the key principles of {topic} ({ch.section_heading or ch.doc_name})?",
                        back=answer,
                        topic=topic,
                        source_doc=ch.doc_name,
                        source_page=ch.page_number,
                    )
                )
            return cards, True

        ctx = "\n\n".join(
            f"[Doc: {c.doc_name} | Page: {c.page_number} | Section: {c.section_heading}]\n{c.text}"
            for c in chunks
        )
        focus = f"Focus on topics: {', '.join(focus_topics)}." if focus_topics else "Cover diverse high-yield concepts."
        prompt = (
            f"Create exactly {num_cards} active-recall university study flashcards strictly from these excerpts.\n"
            f"{focus}\n"
            f"Each card must have a sharp `front` question/prompt, a crisp exam-ready `back` answer, "
            f"`topic`, and exact `source_doc` + `source_page`.\n\n{ctx}"
        )
        payload = self.llm_client.generate_structured(
            prompt=prompt,
            response_model=_LLMFlashcardPayload,
            system_instruction="You are an expert academic memory coach creating high-yield flashcards.",
            max_output_tokens=3072,
        )
        return payload.cards[:num_cards], False

    def generate_cheat_sheet(
        self,
        title: str = "High-Yield Exam Revision Sheet",
        selected_docs: Sequence[str] | None = None,
        focus_topics: Sequence[str] | None = None,
    ) -> tuple[str, bool]:
        chunks = self._select_chunks(selected_docs, focus_topics, max_chunks=14)
        if not chunks:
            raise ValueError("No study material indexed yet. Upload PDFs or load the Demo Course Pack.")

        if not self.llm_client.is_configured:
            lines = [f"# {title}\n", "*Generated in Offline Summary Mode - add GEMINI_API_KEY for full Gemini 4 synthesis.*\n"]
            for ch in chunks[:8]:
                lines.append(f"### {ch.section_heading or ch.doc_name} {ch.citation}")
                lines.append(f"- **Key Topics:** {', '.join(ch.topics[:5])}")
                lines.append(f"- {ch.text[:320]}...\n")
            return "\n".join(lines), True

        ctx = "\n\n".join(
            f"[{c.doc_name}, p. {c.page_number} | {c.section_heading}]\n{c.text}"
            for c in chunks
        )
        focus = f"Prioritize: {', '.join(focus_topics)}." if focus_topics else "Cover all core units."
        prompt = (
            f"Create a structured, high-yield university exam cheat sheet titled '{title}'.\n"
            f"{focus}\n"
            f"Organize into:\n"
            f"1. Core Definitions & Concepts\n"
            f"2. Key Formulas, Theorems & Time/Space Complexities\n"
            f"3. Compare & Contrast Quick Tables\n"
            f"4. Common Exam Traps & Must-Remember Rules\n"
            f"Cite exact sources inline as [DocName, p. X].\n\n{ctx}"
        )
        md = self.llm_client.generate_text(
            prompt=prompt,
            system_instruction="You are an expert professor writing a crisp last-minute exam cheat sheet.",
            max_output_tokens=3072,
        )
        return md, False

    @staticmethod
    def cheat_sheet_to_pdf(title: str, markdown_text: str) -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=0.7 * inch,
            rightMargin=0.7 * inch,
            topMargin=0.65 * inch,
            bottomMargin=0.65 * inch,
        )
        styles = getSampleStyleSheet()
        h1 = ParagraphStyle("CSH1", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#0f172a"), spaceAfter=8)
        h2 = ParagraphStyle("CSH2", parent=styles["Heading3"], fontSize=11, textColor=colors.HexColor("#0369a1"), spaceBefore=8, spaceAfter=4)
        body = ParagraphStyle("CSBody", parent=styles["BodyText"], fontSize=9.5, leading=13.5, spaceAfter=3)

        story = [Paragraph(escape(title), h1), Spacer(1, 4)]
        for raw_line in markdown_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            clean = escape(line.replace("**", "").replace("`", ""))
            if line.startswith("#"):
                story.append(Paragraph(clean.lstrip("#").strip(), h2))
            else:
                story.append(Paragraph(clean, body))
        doc.build(story)
        return buf.getvalue()
