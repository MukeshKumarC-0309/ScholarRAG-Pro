"""Module 4B: Quiz Performance Analytics, Weak-Topic Identification & Personalized Revision Engine.

Persists quiz history in SQLite, computes difficulty-weighted topic mastery,
identifies weak topics, retrieves exact revision pages from the vector store,
and synthesizes personalized revision roadmaps with Gemini API.
"""

from __future__ import annotations

from contextlib import contextmanager
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from src.llm_client import GeminiLLMClient
from src.mcq_engine import QuizEvaluation
from src.vector_store import NumpyVectorStore


DIFFICULTY_WEIGHTS = {"Easy": 1.0, "Medium": 1.25, "Hard": 1.5}


@dataclass
class TopicMastery:
    """Mastery metrics for a single academic topic."""

    topic: str
    attempts: int
    correct: int
    accuracy_pct: float
    weighted_mastery_pct: float
    status: str  # "Critical" | "Needs Practice" | "Proficient" | "Mastered"
    source_refs: list[str] = field(default_factory=list)


@dataclass
class RevisionPlanItem:
    """Actionable revision recommendation for a weak topic."""

    topic: str
    mastery_pct: float
    status: str
    priority: str
    recommended_pages: list[str]
    action_plan: str


class AnalyticsEngine:
    """SQLite-backed learning analytics and personalized revision recommender."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS quiz_attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    quiz_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    total_questions INTEGER NOT NULL,
                    correct_count INTEGER NOT NULL,
                    score_pct REAL NOT NULL,
                    duration_seconds REAL NOT NULL,
                    completed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS question_responses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    attempt_id INTEGER NOT NULL,
                    question_id TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    is_correct INTEGER NOT NULL,
                    source_doc TEXT NOT NULL,
                    source_page INTEGER NOT NULL,
                    answered_at TEXT NOT NULL,
                    FOREIGN KEY (attempt_id) REFERENCES quiz_attempts(id) ON DELETE CASCADE
                );
                """
            )

    def record_evaluation(self, evaluation: QuizEvaluation) -> int:
        """Save a completed quiz attempt and all per-question responses."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO quiz_attempts
                    (quiz_id, title, total_questions, correct_count, score_pct, duration_seconds, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    evaluation.quiz_id,
                    evaluation.title,
                    evaluation.total_questions,
                    evaluation.correct_count,
                    evaluation.score_pct,
                    evaluation.duration_seconds,
                    evaluation.completed_at,
                ),
            )
            attempt_id = int(cur.lastrowid)
            conn.executemany(
                """
                INSERT INTO question_responses
                    (attempt_id, question_id, topic, difficulty, is_correct, source_doc, source_page, answered_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        attempt_id,
                        o.question_id,
                        o.topic,
                        o.difficulty,
                        1 if o.is_correct else 0,
                        o.source_doc,
                        o.source_page,
                        evaluation.completed_at,
                    )
                    for o in evaluation.outcomes
                ],
            )
            return attempt_id

    def get_overview_kpis(self) -> dict:
        """Compute global dashboard KPIs."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_quizzes,
                    COALESCE(SUM(total_questions), 0) AS total_questions,
                    COALESCE(SUM(correct_count), 0) AS total_correct,
                    COALESCE(AVG(score_pct), 0.0) AS avg_score,
                    COALESCE(MAX(score_pct), 0.0) AS best_score
                FROM quiz_attempts
                """
            ).fetchone()

        total_q = int(row["total_questions"])
        overall_acc = round((int(row["total_correct"]) / total_q) * 100.0, 1) if total_q else 0.0
        return {
            "total_quizzes": int(row["total_quizzes"]),
            "total_questions": total_q,
            "total_correct": int(row["total_correct"]),
            "avg_score": round(float(row["avg_score"]), 1),
            "best_score": round(float(row["best_score"]), 1),
            "overall_accuracy": overall_acc,
        }

    def get_attempt_history(self, limit: int = 30) -> list[dict]:
        """Return chronological list of recent quiz attempts."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, quiz_id, title, total_questions, correct_count, score_pct, duration_seconds, completed_at
                FROM quiz_attempts
                ORDER BY id ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_difficulty_breakdown(self) -> list[dict]:
        """Return accuracy grouped by difficulty level."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    difficulty,
                    COUNT(*) AS attempts,
                    SUM(is_correct) AS correct
                FROM question_responses
                GROUP BY difficulty
                """
            ).fetchall()
        out = []
        for r in rows:
            attempts = int(r["attempts"])
            correct = int(r["correct"])
            out.append(
                {
                    "difficulty": r["difficulty"],
                    "attempts": attempts,
                    "correct": correct,
                    "accuracy_pct": round((correct / attempts) * 100.0, 1) if attempts else 0.0,
                }
            )
        order = {"Easy": 0, "Medium": 1, "Hard": 2}
        out.sort(key=lambda x: order.get(x["difficulty"], 99))
        return out

    def get_topic_mastery(self) -> list[TopicMastery]:
        """Calculate difficulty-weighted mastery and status for every tested topic."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT topic, difficulty, is_correct, source_doc, source_page
                FROM question_responses
                """
            ).fetchall()

        buckets: dict[str, dict] = {}
        for r in rows:
            topic = r["topic"]
            b = buckets.setdefault(
                topic,
                {"attempts": 0, "correct": 0, "w_total": 0.0, "w_correct": 0.0, "refs": set()},
            )
            w = DIFFICULTY_WEIGHTS.get(r["difficulty"], 1.0)
            b["attempts"] += 1
            b["w_total"] += w
            if int(r["is_correct"]) == 1:
                b["correct"] += 1
                b["w_correct"] += w
            b["refs"].add(f"{r['source_doc']} (p. {r['source_page']})")

        mastery_list: list[TopicMastery] = []
        for topic, b in buckets.items():
            acc = round((b["correct"] / b["attempts"]) * 100.0, 1) if b["attempts"] else 0.0
            w_acc = round((b["w_correct"] / b["w_total"]) * 100.0, 1) if b["w_total"] else 0.0
            if w_acc < 50.0:
                status = "Critical"
            elif w_acc < 75.0:
                status = "Needs Practice"
            elif w_acc < 90.0:
                status = "Proficient"
            else:
                status = "Mastered"

            mastery_list.append(
                TopicMastery(
                    topic=topic,
                    attempts=b["attempts"],
                    correct=b["correct"],
                    accuracy_pct=acc,
                    weighted_mastery_pct=w_acc,
                    status=status,
                    source_refs=sorted(b["refs"]),
                )
            )

        # Weakest topics first
        mastery_list.sort(key=lambda m: (m.weighted_mastery_pct, -m.attempts))
        return mastery_list

    def get_weak_topics(self, threshold: float = 75.0) -> list[TopicMastery]:
        """Return topics with weighted mastery below `threshold`."""
        return [m for m in self.get_topic_mastery() if m.weighted_mastery_pct < threshold]

    def generate_revision_recommendations(
        self,
        vector_store: NumpyVectorStore,
        llm_client: GeminiLLMClient,
        max_topics: int = 5,
    ) -> list[RevisionPlanItem]:
        """Generate grounded, personalized revision recommendations for weak topics."""
        weak = self.get_weak_topics(threshold=75.0)[:max_topics]
        if not weak:
            return []

        plan_items: list[RevisionPlanItem] = []
        for item in weak:
            priority = "High Priority" if item.status == "Critical" else "Medium Priority"
            retrieved = vector_store.search(
                query=item.topic,
                top_k=3,
                doc_types=["study_material", "syllabus"],
            )
            rec_pages = sorted(
                set(item.source_refs)
                | {f"{r.chunk.doc_name} (p. {r.chunk.page_number})" for r in retrieved}
            )

            if llm_client.is_configured and retrieved:
                excerpts = "\n\n".join(
                    f"[{r.chunk.doc_name}, p. {r.chunk.page_number}] {r.chunk.text}"
                    for r in retrieved
                )
                prompt = (
                    f"The student scored {item.weighted_mastery_pct}% mastery on '{item.topic}' "
                    f"({item.correct}/{item.attempts} correct).\n"
                    f"Using ONLY the study excerpts below, write a concise 3-bullet personalized "
                    f"revision plan: (1) core concept to review, (2) common pitfall/exam nuance, "
                    f"(3) quick active-recall exercise. Cite [Doc, p. X].\n\n{excerpts}"
                )
                try:
                    action_plan = llm_client.generate_text(
                        prompt=prompt,
                        system_instruction="You are a supportive, concise academic study coach.",
                        max_output_tokens=420,
                    )
                except Exception:
                    action_plan = self._fallback_revision_text(item, retrieved)
            else:
                action_plan = self._fallback_revision_text(item, retrieved)

            plan_items.append(
                RevisionPlanItem(
                    topic=item.topic,
                    mastery_pct=item.weighted_mastery_pct,
                    status=item.status,
                    priority=priority,
                    recommended_pages=rec_pages,
                    action_plan=action_plan,
                )
            )

        return plan_items

    @staticmethod
    def _fallback_revision_text(item: TopicMastery, retrieved) -> str:
        snippet = (
            f"Key passage to re-read from **{retrieved[0].chunk.citation}**: "
            f"\"{retrieved[0].chunk.text[:240]}...\""
            if retrieved
            else "Re-read your notes on this topic and summarize core definitions from memory."
        )
        return (
            f"- **Focus Area:** Your mastery on **{item.topic}** is currently **{item.weighted_mastery_pct}%** "
            f"({item.correct}/{item.attempts} correct).\n"
            f"- **Targeted Reading:** {snippet}\n"
            f"- **Next Step:** Launch a 5-question targeted quiz on *{item.topic}* after reviewing the cited pages."
        )

    def clear_history(self) -> None:
        """Reset all quiz analytics records."""
        with self._connect() as conn:
            conn.execute("DELETE FROM question_responses")
            conn.execute("DELETE FROM quiz_attempts")
