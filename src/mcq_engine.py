"""Module 4A: Grounded MCQ Generation & Quiz Evaluation Engine.

Generates high-quality Multiple Choice Questions strictly grounded in uploaded
study materials (or targeted at weak topics), with hints, detailed explanations,
Bloom's tags, and exact [Document, Page] references.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Literal, Sequence

from pydantic import BaseModel, Field

from src.document_processor import DocumentChunk
from src.llm_client import GeminiLLMClient
from src.vector_store import NumpyVectorStore


MCQDifficulty = Literal["Easy", "Medium", "Hard", "Mixed"]
MCQStyle = Literal["Mixed", "Conceptual", "Application", "Scenario / Numerical"]


class MCQQuestion(BaseModel):
    """A single grounded Multiple Choice Question."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    question: str = Field(description="Clear, unambiguous multiple-choice question stem.")
    options: list[str] = Field(
        description="Exactly 4 concise answer choices (without A/B/C/D prefixes).",
        min_length=4,
        max_length=4,
    )
    correct_index: int = Field(
        ge=0, le=3, description="0-based index of the single correct option (0=A, 1=B, 2=C, 3=D)."
    )
    explanation: str = Field(
        description="Detailed explanation of why the correct option is right and distractors are wrong."
    )
    hint: str = Field(default="", description="Short conceptual nudge without giving away the answer.")
    topic: str = Field(description="Concise topic name (2-5 words) for weak-topic analytics.")
    difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    bloom_level: str = "Understand"
    source_doc: str = Field(description="Exact source document filename.")
    source_page: int = Field(default=1, description="1-based page number in source_doc.")


class _LLMMCQPayload(BaseModel):
    questions: list[MCQQuestion]


class MCQQuiz(BaseModel):
    """A complete generated quiz session."""

    quiz_id: str = Field(default_factory=lambda: f"QUIZ-{uuid.uuid4().hex[:8].upper()}")
    title: str = "Practice Quiz"
    difficulty: str = "Mixed"
    style: str = "Mixed"
    focus_topics: list[str] = Field(default_factory=list)
    questions: list[MCQQuestion] = Field(default_factory=list)
    used_fallback: bool = False
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class QuestionOutcome(BaseModel):
    """Per-question evaluation result."""

    question_id: str
    question_text: str
    topic: str
    difficulty: str
    selected_index: int | None
    correct_index: int
    is_correct: bool
    source_doc: str
    source_page: int
    explanation: str


class QuizEvaluation(BaseModel):
    """Summary evaluation of a completed quiz attempt."""

    quiz_id: str
    title: str
    total_questions: int
    correct_count: int
    score_pct: float
    duration_seconds: float
    topic_scores: dict[str, dict[str, float]] = Field(default_factory=dict)
    difficulty_scores: dict[str, dict[str, float]] = Field(default_factory=dict)
    outcomes: list[QuestionOutcome] = Field(default_factory=list)
    completed_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class MCQGenerator:
    """Generates grounded MCQs and evaluates quiz responses."""

    SYSTEM_INSTRUCTION = (
        "You are an expert university assessment designer. Generate challenging, unambiguous "
        "Multiple Choice Questions (4 options each, exactly 1 unambiguously correct answer) "
        "strictly grounded in the provided study material excerpts. Avoid trivial wording giveaways. "
        "Provide realistic distractors, a helpful hint, a clear explanation, a clean short `topic` label "
        "(2-4 words) for analytics tracking, and exact `source_doc` + `source_page`."
    )

    def __init__(
        self,
        vector_store: NumpyVectorStore,
        llm_client: GeminiLLMClient,
    ) -> None:
        self.vector_store = vector_store
        self.llm_client = llm_client

    def _select_chunks(
        self,
        num_questions: int,
        selected_docs: Sequence[str] | None = None,
        focus_topics: Sequence[str] | None = None,
    ) -> list[DocumentChunk]:
        max_chunks = min(20, max(8, num_questions + 4))
        if focus_topics:
            results = self.vector_store.search(
                query=" ".join(focus_topics),
                top_k=max_chunks,
                doc_names=selected_docs,
                doc_types=["study_material", "syllabus"],
                use_mmr=True,
                mmr_lambda=0.65,
            )
            if results:
                return [r.chunk for r in results]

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

    def _offline_fallback_quiz(
        self,
        chunks: Sequence[DocumentChunk],
        num_questions: int,
        difficulty: MCQDifficulty,
        style: MCQStyle,
        focus_topics: Sequence[str],
        title: str,
    ) -> MCQQuiz:
        """Deterministic grounded MCQ builder when no Gemini API key is configured."""
        questions: list[MCQQuestion] = []
        all_topics = [
            (c.topics[0] if c.topics else c.section_heading or "Core Concept")
            for c in chunks
        ]
        unique_topics = list(dict.fromkeys(all_topics)) or [
            "Algorithmic Complexity",
            "Memory Management",
            "Database Normalization",
            "Concurrency Control",
        ]

        diff_cycle: list[Literal["Easy", "Medium", "Hard"]] = (
            ["Easy", "Medium", "Hard"] if difficulty == "Mixed" else [difficulty]  # type: ignore[list-item]
        )

        for idx in range(num_questions):
            chunk = chunks[idx % len(chunks)]
            sentences = [
                s.strip()
                for s in re.split(r"(?<=[.!?])\s+", chunk.text)
                if len(s.strip()) > 45
            ]
            fact = sentences[idx % len(sentences)] if sentences else chunk.text[:220]
            topic = (chunk.topics[0] if chunk.topics else chunk.section_heading) or "Core Concepts"
            diff = diff_cycle[idx % len(diff_cycle)]

            # Build 3 plausible distractors from other chunks/topics
            other_facts: list[str] = []
            for offset in range(1, min(len(chunks), 6)):
                other_chunk = chunks[(idx + offset) % len(chunks)]
                o_sents = [
                    s.strip()
                    for s in re.split(r"(?<=[.!?])\s+", other_chunk.text)
                    if len(s.strip()) > 40
                ]
                cand = o_sents[0] if o_sents else other_chunk.text[:140]
                if cand != fact and cand not in other_facts:
                    other_facts.append(cand[:150] + ("..." if len(cand) > 150 else ""))
                if len(other_facts) == 3:
                    break

            while len(other_facts) < 3:
                other_facts.append(
                    f"An unrelated property outside {unique_topics[(idx + len(other_facts) + 1) % len(unique_topics)]}."
                )

            correct_opt = fact[:150] + ("..." if len(fact) > 150 else "")
            correct_idx = idx % 4
            options = other_facts[:3]
            options.insert(correct_idx, correct_opt)

            questions.append(
                MCQQuestion(
                    id=f"mcq_{idx + 1}_{uuid.uuid4().hex[:4]}",
                    question=(
                        f"According to {chunk.doc_name} (Section: {chunk.section_heading or 'Notes'}), "
                        f"which statement accurately describes {topic}?"
                    ),
                    options=options,
                    correct_index=correct_idx,
                    explanation=(
                        f"Directly supported by {chunk.citation}: \"{fact}\" "
                        "(Offline demo mode — add GEMINI_API_KEY for rich Gemini 4 crafted MCQs)."
                    ),
                    hint=f"Review page {chunk.page_number} of {chunk.doc_name} under '{chunk.section_heading}'.",
                    topic=topic,
                    difficulty=diff,
                    bloom_level="Understand" if diff == "Easy" else ("Apply" if diff == "Medium" else "Analyze"),
                    source_doc=chunk.doc_name,
                    source_page=chunk.page_number,
                )
            )

        return MCQQuiz(
            title=title,
            difficulty=difficulty,
            style=style,
            focus_topics=list(focus_topics),
            questions=questions,
            used_fallback=True,
        )

    def generate_quiz(
        self,
        num_questions: int = 8,
        difficulty: MCQDifficulty = "Mixed",
        style: MCQStyle = "Mixed",
        selected_docs: Sequence[str] | None = None,
        focus_topics: Sequence[str] | None = None,
        title: str = "Adaptive Practice Quiz",
    ) -> MCQQuiz:
        """Generate a grounded MCQ quiz from uploaded study material."""
        focus_list = list(focus_topics or [])
        chunks = self._select_chunks(num_questions, selected_docs, focus_list)
        if not chunks:
            raise ValueError(
                "No study material found. Please upload PDFs or load the Demo Course Pack first."
            )

        if not self.llm_client.is_configured:
            return self._offline_fallback_quiz(
                chunks=chunks,
                num_questions=num_questions,
                difficulty=difficulty,
                style=style,
                focus_topics=focus_list,
                title=title,
            )

        context_str = "\n\n".join(
            f"[Doc: {c.doc_name} | Page: {c.page_number} | Section: {c.section_heading}]\n{c.text}"
            for c in chunks
        )
        topic_directive = (
            f"Focus strongly on these target topics: {', '.join(focus_list)}."
            if focus_list
            else "Distribute questions evenly across all topics in the excerpts."
        )
        prompt = (
            f"Create exactly {num_questions} multiple-choice questions.\n"
            f"- Difficulty setting: {difficulty}\n"
            f"- Question style: {style}\n"
            f"- {topic_directive}\n"
            f"- Ensure each question has 4 distinct options and exact `source_doc` and `source_page`.\n\n"
            f"STUDY MATERIAL EXCERPTS:\n{context_str}"
        )

        payload = self.llm_client.generate_structured(
            prompt=prompt,
            response_model=_LLMMCQPayload,
            system_instruction=self.SYSTEM_INSTRUCTION,
            max_output_tokens=5120,
        )

        return MCQQuiz(
            title=title,
            difficulty=difficulty,
            style=style,
            focus_topics=focus_list,
            questions=payload.questions[:num_questions],
            used_fallback=False,
        )

    @staticmethod
    def evaluate_quiz(
        quiz: MCQQuiz,
        user_answers: dict[str, int | None],
        duration_seconds: float = 0.0,
    ) -> QuizEvaluation:
        """Score a completed quiz and compute topic & difficulty breakdowns."""
        outcomes: list[QuestionOutcome] = []
        topic_stats: dict[str, dict[str, float]] = {}
        diff_stats: dict[str, dict[str, float]] = {}
        correct_count = 0

        for q in quiz.questions:
            selected = user_answers.get(q.id)
            is_correct = selected is not None and selected == q.correct_index
            if is_correct:
                correct_count += 1

            t_bucket = topic_stats.setdefault(q.topic, {"correct": 0.0, "total": 0.0})
            t_bucket["total"] += 1.0
            if is_correct:
                t_bucket["correct"] += 1.0

            d_bucket = diff_stats.setdefault(q.difficulty, {"correct": 0.0, "total": 0.0})
            d_bucket["total"] += 1.0
            if is_correct:
                d_bucket["correct"] += 1.0

            outcomes.append(
                QuestionOutcome(
                    question_id=q.id,
                    question_text=q.question,
                    topic=q.topic,
                    difficulty=q.difficulty,
                    selected_index=selected,
                    correct_index=q.correct_index,
                    is_correct=is_correct,
                    source_doc=q.source_doc,
                    source_page=q.source_page,
                    explanation=q.explanation,
                )
            )

        for bucket in list(topic_stats.values()) + list(diff_stats.values()):
            bucket["accuracy"] = round(
                (bucket["correct"] / bucket["total"]) * 100.0 if bucket["total"] else 0.0, 1
            )

        total = len(quiz.questions)
        score_pct = round((correct_count / total) * 100.0 if total else 0.0, 1)

        return QuizEvaluation(
            quiz_id=quiz.quiz_id,
            title=quiz.title,
            total_questions=total,
            correct_count=correct_count,
            score_pct=score_pct,
            duration_seconds=round(duration_seconds, 1),
            topic_scores=topic_stats,
            difficulty_scores=diff_stats,
            outcomes=outcomes,
        )
