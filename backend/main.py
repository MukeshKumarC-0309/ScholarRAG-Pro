"""ScholarRAG Pro — FastAPI Backend Server.

Exposes clean REST and SSE streaming endpoints powering the React + TypeScript
frontend across all 5 modules (RAG Pipeline, Multi-PDF Processing, Question Paper
Studio, Interactive MCQ Quiz, and Performance Analytics).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import (
    ANALYTICS_DB_PATH,
    AVAILABLE_GEMINI_MODELS,
    AppConfig,
    DEFAULT_EMBEDDING_MODEL,
    SAMPLE_DOCS_DIR,
    VECTOR_STORE_DIR,
)
from src.analytics_engine import AnalyticsEngine
from src.document_processor import DocumentProcessor
from src.embeddings import EmbeddingEngine
from src.llm_client import GeminiLLMClient
from src.mcq_engine import MCQDifficulty, MCQGenerator, MCQQuiz, MCQStyle
from src.question_paper import (
    DifficultyDistribution,
    ExamType,
    GeneratedPaper,
    PaperConfig,
    PaperExporter,
    PYQAnalyzer,
    QuestionPaperGenerator,
    SectionBlueprint,
    get_default_blueprint,
)
from src.rag_pipeline import RAGPipeline, STUDY_MODES
from src.sample_data import generate_demo_pdfs
from src.vector_store import NumpyVectorStore


app = FastAPI(
    title="ScholarRAG Pro API",
    version="2.0.0",
    description="Full-stack Academic RAG Tutor, Exam Paper Studio & Adaptive Quiz Analytics API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Core singleton services
cfg = AppConfig()
embedder = EmbeddingEngine(model_name=DEFAULT_EMBEDDING_MODEL)
vector_store = NumpyVectorStore(embedding_engine=embedder, persist_dir=VECTOR_STORE_DIR)
analytics_engine = AnalyticsEngine(db_path=ANALYTICS_DB_PATH)

runtime_state: dict = {
    "api_key": cfg.gemini_api_key,
    "model": cfg.gemini_model,
    "papers": {},   # paper_id -> GeneratedPaper
    "quizzes": {},  # quiz_id -> MCQQuiz
}


def get_llm_client() -> GeminiLLMClient:
    return GeminiLLMClient(
        api_key=runtime_state["api_key"],
        model=runtime_state["model"],
    )


# ---------- Request Schemas ----------

class SettingsRequest(BaseModel):
    api_key: str = ""
    model: str = "gemini-4-hydrogen"


class ChatRequest(BaseModel):
    query: str
    mode: str = "Balanced Academic"
    top_k: int = 6
    doc_names: list[str] = Field(default_factory=list)
    history: list[dict] = Field(default_factory=list)


class GeneratePaperRequest(BaseModel):
    exam_type: ExamType = "Endsem"
    course_title: str = "Computer Science Core"
    course_code: str = "CS301"
    institution: str = "Department of Computer Science & Engineering"
    duration_minutes: int = 180
    easy_pct: int = 30
    medium_pct: int = 45
    hard_pct: int = 25
    sections: list[SectionBlueprint] = Field(default_factory=list)
    selected_docs: list[str] = Field(default_factory=list)
    focus_topics: list[str] = Field(default_factory=list)
    pyq_guided: bool = True


class GenerateQuizRequest(BaseModel):
    num_questions: int = Field(default=6, ge=3, le=20)
    difficulty: MCQDifficulty = "Mixed"
    style: MCQStyle = "Mixed"
    selected_docs: list[str] = Field(default_factory=list)
    focus_topics: list[str] = Field(default_factory=list)
    title: str = "Adaptive Practice Quiz"


class SubmitQuizRequest(BaseModel):
    quiz_id: str
    answers: dict[str, int | None]
    duration_seconds: float = 0.0


# ---------- System & Settings ----------

@app.get("/api/health")
def health():
    llm = get_llm_client()
    kpis = analytics_engine.get_overview_kpis()
    return {
        "status": "ok",
        "gemini_configured": llm.is_configured,
        "model": runtime_state["model"],
        "available_models": AVAILABLE_GEMINI_MODELS,
        "study_modes": list(STUDY_MODES.keys()),
        "embedding_backend": embedder.backend_name,
        "total_documents": vector_store.total_documents,
        "total_chunks": vector_store.total_chunks,
        "total_quizzes": kpis["total_quizzes"],
        "avg_score": kpis["avg_score"],
    }


@app.post("/api/settings")
def update_settings(req: SettingsRequest):
    runtime_state["api_key"] = req.api_key.strip()
    if req.model in AVAILABLE_GEMINI_MODELS:
        runtime_state["model"] = req.model
    llm = get_llm_client()
    return {
        "gemini_configured": llm.is_configured,
        "model": runtime_state["model"],
    }


# ---------- Module 2: Documents ----------

@app.get("/api/documents")
def list_documents():
    docs = [d.to_dict() for d in vector_store.documents.values()]
    total_pages = sum(d["total_pages"] for d in docs)
    total_words = sum(d["total_words"] for d in docs)
    pyq_count = sum(1 for d in docs if d["doc_type"] == "pyq")

    topic_counter: Counter[str] = Counter()
    for c in vector_store.chunks:
        for t in c.topics:
            topic_counter[t] += 1

    sample_chunks = [
        {
            "chunk_id": c.chunk_id,
            "doc_name": c.doc_name,
            "doc_type": c.doc_type,
            "page_number": c.page_number,
            "section_heading": c.section_heading,
            "topics": c.topics,
            "word_count": c.word_count,
            "text": c.text[:480] + ("..." if len(c.text) > 480 else ""),
        }
        for c in vector_store.chunks[:40]
    ]

    return {
        "documents": docs,
        "stats": {
            "total_documents": len(docs),
            "total_pages": total_pages,
            "total_chunks": vector_store.total_chunks,
            "total_words": total_words,
            "pyq_count": pyq_count,
        },
        "top_topics": [{"topic": t, "count": cnt} for t, cnt in topic_counter.most_common(12)],
        "all_topics": vector_store.get_all_topics(),
        "chunks_preview": sample_chunks,
    }


@app.post("/api/documents/upload")
async def upload_documents(
    files: list[UploadFile] = File(...),
    doc_type: Literal["study_material", "pyq", "syllabus"] = Form("study_material"),
    chunk_size: int = Form(850),
    chunk_overlap: int = Form(160),
):
    processor = DocumentProcessor(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    existing_hashes = [d.file_hash for d in vector_store.documents.values()]
    payload: list[tuple[str, bytes]] = []
    for f in files:
        raw = await f.read()
        payload.append((f.filename or "untitled.pdf", raw))

    try:
        records, chunks, skipped = processor.process_multiple(
            payload, doc_type=doc_type, existing_hashes=existing_hashes
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if chunks:
        vector_store.add_documents(records, chunks)

    return {
        "indexed_count": len(records),
        "chunks_added": len(chunks),
        "skipped": skipped,
        "documents": [r.to_dict() for r in records],
    }


@app.post("/api/documents/demo")
def load_demo_course_pack():
    demo_files = generate_demo_pdfs(SAMPLE_DOCS_DIR)
    processor = DocumentProcessor(chunk_size=cfg.chunk_size, chunk_overlap=cfg.chunk_overlap)
    existing_hashes = {d.file_hash for d in vector_store.documents.values()}
    added = 0
    chunks_added = 0

    for fname, raw_bytes, dtype in demo_files:
        fhash = processor.compute_hash(raw_bytes)
        if fhash in existing_hashes:
            continue
        rec, chunks = processor.process_bytes(raw_bytes, fname, doc_type=dtype)
        vector_store.add_documents([rec], chunks)
        existing_hashes.add(fhash)
        added += 1
        chunks_added += len(chunks)

    return {"indexed_count": added, "chunks_added": chunks_added}


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str):
    if not vector_store.remove_document(doc_id):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"removed": doc_id}


@app.delete("/api/documents")
def clear_documents():
    vector_store.clear()
    return {"cleared": True}


# ---------- Module 1: RAG Chatbot ----------

def _serialize_sources(results) -> list[dict]:
    return [
        {
            "citation": r.chunk.citation,
            "doc_name": r.chunk.doc_name,
            "page_number": r.chunk.page_number,
            "section": r.chunk.section_heading or "General",
            "score": round(r.score, 3),
            "dense_score": round(r.dense_score, 3),
            "lexical_score": round(r.lexical_score, 3),
            "snippet": r.chunk.text[:440] + ("..." if len(r.chunk.text) > 440 else ""),
        }
        for r in results
    ]


@app.post("/api/chat")
def chat_sync(req: ChatRequest):
    rag = RAGPipeline(vector_store=vector_store, llm_client=get_llm_client())
    resp = rag.answer(
        query=req.query,
        top_k=req.top_k,
        doc_names=req.doc_names or None,
        mode=req.mode,
        history=req.history,
    )
    return {
        "answer": resp.answer,
        "confidence": resp.confidence,
        "mode": resp.mode,
        "used_fallback": resp.used_fallback,
        "sources": _serialize_sources(resp.sources),
    }


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest):
    rag = RAGPipeline(vector_store=vector_store, llm_client=get_llm_client())
    token_gen, results, confidence, used_fallback = rag.stream_answer(
        query=req.query,
        top_k=req.top_k,
        doc_names=req.doc_names or None,
        mode=req.mode,
        history=req.history,
    )
    sources = _serialize_sources(results)

    def event_stream():
        meta = {
            "type": "meta",
            "confidence": confidence,
            "mode": req.mode,
            "used_fallback": used_fallback,
            "sources": sources,
        }
        yield f"data: {json.dumps(meta)}\n\n"
        try:
            for chunk in token_gen:
                yield f"data: {json.dumps({'type': 'token', 'text': chunk})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# ---------- Module 3: Question Paper Studio ----------

@app.get("/api/papers/pyq-analysis")
def get_pyq_analysis():
    pyq_chunks = vector_store.get_chunks_by_filter(doc_types=["pyq"])
    if not pyq_chunks:
        return {"has_pyq": False, "analysis": None}
    analysis = PYQAnalyzer().analyze_chunks(pyq_chunks)
    return {"has_pyq": True, "analysis": analysis.model_dump()}


@app.get("/api/papers/blueprint/{exam_type}")
def get_paper_blueprint(exam_type: ExamType):
    dur, sections = get_default_blueprint(exam_type)
    return {
        "exam_type": exam_type,
        "duration_minutes": dur,
        "sections": [s.model_dump() for s in sections],
    }


@app.post("/api/papers/generate")
def generate_paper(req: GeneratePaperRequest):
    pyq_chunks = vector_store.get_chunks_by_filter(doc_types=["pyq"])
    pyq_analysis = PYQAnalyzer().analyze_chunks(pyq_chunks) if (req.pyq_guided and pyq_chunks) else None

    config = PaperConfig(
        exam_type=req.exam_type,
        course_title=req.course_title,
        course_code=req.course_code,
        institution=req.institution,
        duration_minutes=req.duration_minutes,
        difficulty=DifficultyDistribution(
            easy_pct=req.easy_pct,
            medium_pct=req.medium_pct,
            hard_pct=req.hard_pct,
        ),
        sections=req.sections,
        focus_topics=req.focus_topics,
        pyq_guided=req.pyq_guided,
    )
    gen = QuestionPaperGenerator(vector_store=vector_store, llm_client=get_llm_client())
    try:
        paper = gen.generate(
            config=config,
            selected_docs=req.selected_docs or None,
            pyq_analysis=pyq_analysis,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    runtime_state["papers"][paper.paper_id] = paper
    data = paper.model_dump()
    data["difficulty_breakdown"] = paper.difficulty_breakdown()
    data["bloom_breakdown"] = paper.bloom_breakdown()
    data["topic_marks_breakdown"] = paper.topic_marks_breakdown()
    return data


@app.get("/api/papers/{paper_id}/export/{fmt}")
def export_paper(paper_id: str, fmt: Literal["pdf", "answer_key_pdf", "markdown", "json"]):
    paper: GeneratedPaper | None = runtime_state["papers"].get(paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found. Generate a paper first.")

    prefix = f"{paper.course_code}_{paper.exam_type.replace(' ', '_')}"
    if fmt == "pdf":
        pdf_bytes = PaperExporter.to_pdf_bytes(paper, include_answers=False)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{prefix}_Paper.pdf"'},
        )
    if fmt == "answer_key_pdf":
        pdf_bytes = PaperExporter.to_pdf_bytes(paper, include_answers=True)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{prefix}_AnswerKey.pdf"'},
        )
    if fmt == "markdown":
        md = PaperExporter.to_markdown(paper, include_answers=True)
        return Response(
            content=md.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{prefix}_Full.md"'},
        )
    return Response(
        content=PaperExporter.to_json(paper).encode("utf-8"),
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{prefix}.json"'},
    )


# ---------- Module 4: MCQ & Analytics ----------

@app.post("/api/quiz/generate")
def generate_quiz(req: GenerateQuizRequest):
    gen = MCQGenerator(vector_store=vector_store, llm_client=get_llm_client())
    try:
        quiz = gen.generate_quiz(
            num_questions=req.num_questions,
            difficulty=req.difficulty,
            style=req.style,
            selected_docs=req.selected_docs or None,
            focus_topics=req.focus_topics or None,
            title=req.title,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    runtime_state["quizzes"][quiz.quiz_id] = quiz
    return quiz.model_dump()


@app.post("/api/quiz/submit")
def submit_quiz(req: SubmitQuizRequest):
    quiz: MCQQuiz | None = runtime_state["quizzes"].get(req.quiz_id)
    if quiz is None:
        raise HTTPException(status_code=404, detail="Quiz session not found.")

    evaluation = MCQGenerator.evaluate_quiz(
        quiz=quiz,
        user_answers=req.answers,
        duration_seconds=req.duration_seconds,
    )
    analytics_engine.record_evaluation(evaluation)
    return evaluation.model_dump()


@app.get("/api/analytics/overview")
def analytics_overview():
    return {
        "kpis": analytics_engine.get_overview_kpis(),
        "history": analytics_engine.get_attempt_history(),
        "difficulty_breakdown": analytics_engine.get_difficulty_breakdown(),
        "topic_mastery": [asdict(m) for m in analytics_engine.get_topic_mastery()],
        "weak_topics": [asdict(w) for w in analytics_engine.get_weak_topics(threshold=75.0)],
    }


@app.post("/api/analytics/revision-plan")
def generate_revision_plan():
    items = analytics_engine.generate_revision_recommendations(
        vector_store=vector_store,
        llm_client=get_llm_client(),
        max_topics=5,
    )
    return {"items": [asdict(i) for i in items]}


@app.delete("/api/analytics")
def clear_analytics():
    analytics_engine.clear_history()
    return {"cleared": True}


# ---------- Serve Built React Frontend (SPA) ----------
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))

