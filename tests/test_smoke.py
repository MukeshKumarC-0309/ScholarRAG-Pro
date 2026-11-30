"""End-to-end smoke test verifying all 5 modules AND standalone `step 3/` copy."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.analytics_engine import AnalyticsEngine
from src.document_processor import DocumentProcessor
from src.embeddings import EmbeddingEngine
from src.llm_client import GeminiLLMClient
from src.mcq_engine import MCQGenerator
from src.question_paper import (
    DifficultyDistribution,
    PaperConfig,
    PaperExporter,
    PYQAnalyzer,
    QuestionPaperGenerator,
    get_default_blueprint,
)
from src.rag_pipeline import RAGPipeline
from src.sample_data import generate_demo_pdfs
from src.vector_store import NumpyVectorStore


def test_full_pipeline() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        pdf_dir = tmp_path / "pdfs"
        vs_dir = tmp_path / "vector_store"
        db_path = tmp_path / "analytics.db"

        # 1. Module 2: Generate & Process multiple PDFs
        demo_pdfs = generate_demo_pdfs(pdf_dir)
        assert len(demo_pdfs) == 4, "Expected 4 demo PDFs"

        processor = DocumentProcessor(chunk_size=750, chunk_overlap=120)
        embedder = EmbeddingEngine(model_name="all-MiniLM-L6-v2")
        # Use fallback if offline/fast CI or real SentenceTransformer if cached
        store = NumpyVectorStore(embedding_engine=embedder, persist_dir=vs_dir)

        for fname, raw_bytes, dtype in demo_pdfs:
            rec, chunks = processor.process_bytes(raw_bytes, fname, doc_type=dtype)
            assert rec.total_pages >= 1
            assert len(chunks) >= 1
            assert all(c.doc_name == fname and c.page_number >= 1 for c in chunks)
            store.add_documents([rec], chunks)

        assert store.total_documents == 4
        assert store.total_chunks > 4

        # Verify persistence reload
        reloaded = NumpyVectorStore(embedding_engine=embedder, persist_dir=vs_dir)
        assert reloaded.total_documents == 4
        assert reloaded.total_chunks == store.total_chunks

        # 2. Module 1: Hybrid Retrieval + RAG Pipeline
        hits = reloaded.search("AVL tree rotations and balance factor", top_k=4)
        assert len(hits) >= 1
        assert "Data_Structures" in hits[0].chunk.doc_name

        llm = GeminiLLMClient(api_key="", model="gemini-4-hydrogen")
        rag = RAGPipeline(vector_store=reloaded, llm_client=llm)
        resp = rag.answer("Explain Coffman's deadlock conditions")
        assert resp.answer and len(resp.sources) >= 1
        assert resp.confidence > 0

        # 3. Module 3: PYQ Analysis + Question Paper Generation + Exporters
        pyq_chunks = reloaded.get_chunks_by_filter(doc_types=["pyq"])
        pyq_analysis = PYQAnalyzer().analyze_chunks(pyq_chunks)
        assert pyq_analysis.detected_questions_count >= 10
        assert len(pyq_analysis.top_recurring_topics) >= 3

        dur, secs = get_default_blueprint("Midsem")
        cfg = PaperConfig(
            exam_type="Midsem",
            course_title="CS Core",
            course_code="CS301",
            duration_minutes=dur,
            difficulty=DifficultyDistribution(easy_pct=30, medium_pct=50, hard_pct=20),
            sections=secs,
            pyq_guided=True,
        )
        paper_gen = QuestionPaperGenerator(vector_store=reloaded, llm_client=llm)
        paper = paper_gen.generate(cfg, pyq_analysis=pyq_analysis)
        assert paper.total_marks == 30
        assert paper.pyq_aligned is True
        assert sum(len(s.questions) for s in paper.sections) == 9

        pdf_paper = PaperExporter.to_pdf_bytes(paper, include_answers=False)
        pdf_key = PaperExporter.to_pdf_bytes(paper, include_answers=True)
        assert pdf_paper.startswith(b"%PDF")
        assert pdf_key.startswith(b"%PDF")
        assert len(PaperExporter.to_markdown(paper, include_answers=True)) > 200
        assert paper.paper_id in PaperExporter.to_json(paper)

        # 4. Module 4: MCQ Generation + Evaluation + SQLite Analytics + Revision Plan
        mcq_gen = MCQGenerator(vector_store=reloaded, llm_client=llm)
        quiz = mcq_gen.generate_quiz(num_questions=5, difficulty="Mixed")
        assert len(quiz.questions) == 5

        # Intentionally answer only first 2 correctly to trigger weak-topic detection
        answers = {
            q.id: (q.correct_index if i < 2 else (q.correct_index + 1) % 4)
            for i, q in enumerate(quiz.questions)
        }
        evaluation = MCQGenerator.evaluate_quiz(quiz, answers, duration_seconds=42.5)
        assert evaluation.correct_count == 2
        assert evaluation.score_pct == 40.0

        analytics = AnalyticsEngine(db_path=db_path)
        analytics.record_evaluation(evaluation)
        kpis = analytics.get_overview_kpis()
        assert kpis["total_quizzes"] == 1
        assert kpis["total_questions"] == 5

        weak = analytics.get_weak_topics(threshold=75.0)
        assert len(weak) >= 1

        rev_plan = analytics.generate_revision_recommendations(reloaded, llm, max_topics=3)
        assert len(rev_plan) >= 1
        assert all(item.action_plan for item in rev_plan)

        print("PASS: Modules 1, 2, 3, 4 end-to-end verification succeeded!")


def test_standalone_step3() -> None:
    step3_dir = ROOT / "step 3"
    assert step3_dir.is_dir(), "step 3 folder missing"
    sys.path.insert(0, str(step3_dir))

    import models as s3_models
    import pyq_analyzer as s3_pyq
    import paper_generator as s3_gen
    import exporters as s3_exp

    study = [
        s3_models.StudyChunk(
            doc_name="OS.pdf",
            page_number=1,
            section_heading="Deadlocks",
            text="Coffman's four conditions: Mutual Exclusion, Hold and Wait, No Preemption, Circular Wait.",
            topics=["Deadlock", "Coffman Conditions"],
        )
    ]
    pyq = [
        s3_models.StudyChunk(
            doc_name="PYQ_2025.pdf",
            page_number=1,
            doc_type="pyq",
            text="Q1. State Coffman's four conditions for deadlock. [2 Marks]\nQ2. Explain Banker's Algorithm. [5 Marks]",
        )
    ]

    analysis = s3_pyq.PYQAnalyzer().analyze_chunks(pyq)
    assert analysis.detected_questions_count == 2

    dur, secs = s3_models.get_default_blueprint("Endsem")
    cfg = s3_models.PaperConfig(exam_type="Endsem", duration_minutes=dur, sections=secs, pyq_guided=True)
    paper = s3_gen.StandalonePaperGenerator(api_key="").generate(cfg, study, pyq_analysis=analysis)
    assert paper.total_marks == 70
    assert s3_exp.PaperExporter.to_pdf_bytes(paper, include_answers=True).startswith(b"%PDF")

    # Verify standalone_app.py and app.py syntax cleanly
    for py_file in [ROOT / "app.py", step3_dir / "standalone_app.py", step3_dir / "ui_question_paper.py"]:
        spec = importlib.util.spec_from_file_location("check_mod", py_file)
        assert spec is not None
        source = py_file.read_text(encoding="utf-8")
        compile(source, str(py_file), "exec")

    print("PASS: Standalone `step 3/` verification succeeded!")


if __name__ == "__main__":
    test_full_pipeline()
    test_standalone_step3()
    print("ALL CHECKS PASSED!")
