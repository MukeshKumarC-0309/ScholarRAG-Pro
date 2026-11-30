"""Module 3B: Question Paper, PYQ Mock Paper & Answer Key Generator.

Generates structured Midsem, Endsem, Unit Quiz, Custom, and PYQ-based Mock Papers
with configurable marks distribution, difficulty ratios, Bloom's taxonomy tags,
optional internal choices (OR), complete model answers, and step-by-step marking rubrics.
"""

from __future__ import annotations

import uuid
from typing import Sequence

from pydantic import BaseModel, Field

from src.document_processor import DocumentChunk
from src.llm_client import GeminiLLMClient
from src.vector_store import NumpyVectorStore
from .models import (
    GeneratedPaper,
    MarkingPoint,
    PaperConfig,
    PaperSection,
    PYQAnalysis,
    QuestionItem,
    get_default_blueprint,
)


class _LLMPaperPayload(BaseModel):
    """Structured schema requested from Gemini API."""

    general_instructions: list[str] = Field(
        description="4-6 clear university exam instructions for students."
    )
    sections: list[PaperSection] = Field(
        description="All configured sections with exact question counts and marks."
    )


class QuestionPaperGenerator:
    """Orchestrates grounded exam paper and answer key generation."""

    SYSTEM_INSTRUCTION = (
        "You are an expert university professor and exam-board paper setter. "
        "Generate rigorous, unambiguous, well-balanced academic examination questions strictly grounded "
        "in the provided course study material excerpts. Every question MUST cite its exact `source_doc` "
        "and `source_page` from the provided excerpts, include a thorough `model_answer`, key technical terms, "
        "and a `marking_rubric` whose point values sum exactly to the question's allocated marks."
    )

    def __init__(
        self,
        vector_store: NumpyVectorStore,
        llm_client: GeminiLLMClient,
    ) -> None:
        self.vector_store = vector_store
        self.llm_client = llm_client

    def _gather_study_context(
        self,
        config: PaperConfig,
        selected_docs: Sequence[str] | None = None,
        pyq_analysis: PYQAnalysis | None = None,
        max_chunks: int = 18,
    ) -> list[DocumentChunk]:
        """Select diverse, high-coverage study material chunks for paper generation."""
        query_terms: list[str] = []
        if config.focus_topics:
            query_terms.extend(config.focus_topics)
        if config.pyq_guided and pyq_analysis and pyq_analysis.top_recurring_topics:
            query_terms.extend([t for t, _ in pyq_analysis.top_recurring_topics[:8]])

        if query_terms:
            results = self.vector_store.search(
                query=" ".join(query_terms),
                top_k=max_chunks,
                doc_names=selected_docs,
                doc_types=["study_material", "syllabus"],
                use_mmr=True,
                mmr_lambda=0.65,
            )
            chunks = [r.chunk for r in results]
            if chunks:
                return chunks

        # Broad stratified sampling across all study material chunks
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

    def _build_prompt(
        self,
        config: PaperConfig,
        chunks: Sequence[DocumentChunk],
        pyq_analysis: PYQAnalysis | None = None,
    ) -> str:
        section_specs = []
        q_start = 1
        for sec in config.sections:
            q_end = q_start + sec.num_questions - 1
            choice_note = (
                "Include an internal 'OR' alternative question in `or_alternative` for every question."
                if sec.has_internal_choice
                else "Leave `or_alternative` as empty string."
            )
            section_specs.append(
                f"- {sec.title}: {sec.num_questions} questions (Q{q_start}..Q{q_end}), "
                f"{sec.marks_per_question} marks each (subtotal {sec.section_marks} marks), "
                f"style: {sec.question_type}. {choice_note}"
            )
            q_start = q_end + 1

        context_blocks = [
            f"[Doc: {c.doc_name} | Page: {c.page_number} | Section: {c.section_heading}]\n{c.text}"
            for c in chunks
        ]

        pyq_block = ""
        if config.pyq_guided and pyq_analysis and pyq_analysis.detected_questions_count > 0:
            top_topics = ", ".join(
                f"{t} (freq={f})" for t, f in pyq_analysis.top_recurring_topics[:8]
            )
            sample_qs = "\n".join(f"  * {q}" for q in pyq_analysis.sample_questions[:8])
            pyq_block = (
                "\n\nPREVIOUS YEAR QUESTION PAPER (PYQ) INTELLIGENCE:\n"
                f"- Recurring High-Weightage Topics: {top_topics}\n"
                f"- Historical Marks Pattern: {pyq_analysis.marks_pattern}\n"
                f"- Sample Past Questions (match rigor & style, DO NOT copy verbatim — create fresh variations):\n{sample_qs}\n"
            )

        focus_note = (
            f"Prioritize these topics: {', '.join(config.focus_topics)}."
            if config.focus_topics
            else "Ensure balanced coverage across all provided units and documents."
        )

        return (
            f"Generate a complete university {config.exam_type} examination paper for:\n"
            f"- Course: {config.course_title} ({config.course_code})\n"
            f"- Institution: {config.institution}\n"
            f"- Duration: {config.duration_minutes} minutes | Total Marks: {config.total_marks}\n"
            f"- Difficulty Target: Easy {config.difficulty.easy_pct}%, "
            f"Medium {config.difficulty.medium_pct}%, Hard {config.difficulty.hard_pct}%\n"
            f"- Topic Coverage: {focus_note}\n\n"
            f"EXACT SECTION BLUEPRINT (follow counts and marks strictly):\n"
            + "\n".join(section_specs)
            + pyq_block
            + "\n\nCOURSE STUDY MATERIAL EXCERPTS:\n"
            + "\n\n".join(context_blocks)
        )

    def _offline_fallback_paper(
        self,
        config: PaperConfig,
        chunks: Sequence[DocumentChunk],
        pyq_analysis: PYQAnalysis | None,
    ) -> GeneratedPaper:
        """Build a clean, grounded exam paper locally when no Gemini API key is configured."""
        sections_out: list[PaperSection] = []
        q_counter = 1
        chunk_list = list(chunks)

        # Build difficulty schedule matching requested percentages
        total_qs = sum(s.num_questions for s in config.sections)
        n_easy = round(total_qs * config.difficulty.easy_pct / 100)
        n_hard = round(total_qs * config.difficulty.hard_pct / 100)
        n_med = max(0, total_qs - n_easy - n_hard)
        diff_pool = (["Easy"] * n_easy) + (["Medium"] * n_med) + (["Hard"] * n_hard)
        while len(diff_pool) < total_qs:
            diff_pool.append("Medium")

        bloom_by_diff = {
            "Easy": "Remember",
            "Medium": "Apply",
            "Hard": "Analyze",
        }
        prompt_templates = {
            "Easy": "Define and explain the core concepts of {topic} as covered in {heading}.",
            "Medium": "Analyze how {topic} operates in {heading}, illustrating with key rules, steps, or examples.",
            "Hard": "Critically evaluate {topic} within {heading}, comparing trade-offs, edge cases, and design implications.",
        }

        for sec in config.sections:
            sec_questions: list[QuestionItem] = []
            for _ in range(sec.num_questions):
                chunk = chunk_list[(q_counter - 1) % len(chunk_list)]
                alt_chunk = chunk_list[q_counter % len(chunk_list)]
                diff = diff_pool[(q_counter - 1) % len(diff_pool)]
                topic = (chunk.topics[0] if chunk.topics else chunk.section_heading) or "Core Concepts"
                heading = chunk.section_heading or chunk.doc_name

                q_text = prompt_templates[diff].format(topic=topic, heading=heading)
                or_alt = ""
                if sec.has_internal_choice:
                    alt_topic = (alt_chunk.topics[0] if alt_chunk.topics else alt_chunk.section_heading) or "Key Mechanisms"
                    or_alt = (
                        f"Explain and contrast the mechanisms behind {alt_topic} "
                        f"in the context of {alt_chunk.section_heading or alt_chunk.doc_name}."
                    )

                marks = sec.marks_per_question
                rubric = [
                    MarkingPoint(criterion="Accurate core definition and conceptual foundation", marks=round(marks * 0.4, 1)),
                    MarkingPoint(criterion="Detailed mechanism / derivation / structured explanation", marks=round(marks * 0.4, 1)),
                    MarkingPoint(criterion="Examples, complexity/properties, and clarity", marks=round(marks - round(marks * 0.4, 1) * 2, 1)),
                ]

                sec_questions.append(
                    QuestionItem(
                        q_number=f"Q{q_counter}",
                        question_text=q_text,
                        marks=marks,
                        difficulty=diff,  # type: ignore[arg-type]
                        bloom_level=bloom_by_diff[diff],  # type: ignore[arg-type]
                        topic=topic,
                        source_doc=chunk.doc_name,
                        source_page=chunk.page_number,
                        or_alternative=or_alt,
                        model_answer=f"Grounded Reference ({chunk.citation}): {chunk.text}",
                        key_terms=chunk.topics[:4],
                        marking_rubric=rubric,
                    )
                )
                q_counter += 1

            choice_instr = (
                "Attempt either part of each question where 'OR' is provided."
                if sec.has_internal_choice
                else "All questions in this section are compulsory."
            )
            sections_out.append(
                PaperSection(
                    title=sec.title,
                    instructions=f"{choice_instr} Each question carries {sec.marks_per_question} marks.",
                    marks_per_question=sec.marks_per_question,
                    questions=sec_questions,
                )
            )

        return GeneratedPaper(
            paper_id=f"PAPER-{uuid.uuid4().hex[:8].upper()}",
            exam_type=config.exam_type,
            course_title=config.course_title,
            course_code=config.course_code,
            institution=config.institution,
            duration_minutes=config.duration_minutes,
            total_marks=config.total_marks,
            general_instructions=[
                f"Answer all sections within {config.duration_minutes} minutes.",
                "Figures to the right indicate full marks.",
                "Support your answers with neat diagrams, equations, or complexity analysis wherever applicable.",
                "Offline template mode used — add GEMINI_API_KEY for rich Gemini 4 authored exam papers.",
            ],
            sections=sections_out,
            pyq_aligned=bool(config.pyq_guided and pyq_analysis and pyq_analysis.detected_questions_count > 0),
            used_fallback=True,
        )

    def generate(
        self,
        config: PaperConfig,
        selected_docs: Sequence[str] | None = None,
        pyq_analysis: PYQAnalysis | None = None,
    ) -> GeneratedPaper:
        """Generate a complete exam paper + answer key + marking rubric."""
        if not config.sections:
            dur, default_secs = get_default_blueprint(config.exam_type)
            config.duration_minutes = dur
            config.sections = default_secs

        chunks = self._gather_study_context(
            config=config,
            selected_docs=selected_docs,
            pyq_analysis=pyq_analysis,
        )
        if not chunks:
            raise ValueError(
                "No study material chunks available. Please upload PDFs or load the Demo Course Pack first."
            )

        if not self.llm_client.is_configured:
            return self._offline_fallback_paper(config, chunks, pyq_analysis)

        prompt = self._build_prompt(config, chunks, pyq_analysis)
        payload = self.llm_client.generate_structured(
            prompt=prompt,
            response_model=_LLMPaperPayload,
            system_instruction=self.SYSTEM_INSTRUCTION,
            max_output_tokens=6144,
        )

        computed_marks = sum(sec.total_marks for sec in payload.sections) or config.total_marks
        return GeneratedPaper(
            paper_id=f"PAPER-{uuid.uuid4().hex[:8].upper()}",
            exam_type=config.exam_type,
            course_title=config.course_title,
            course_code=config.course_code,
            institution=config.institution,
            duration_minutes=config.duration_minutes,
            total_marks=computed_marks,
            general_instructions=payload.general_instructions,
            sections=payload.sections,
            pyq_aligned=bool(config.pyq_guided and pyq_analysis and pyq_analysis.detected_questions_count > 0),
            used_fallback=False,
        )
