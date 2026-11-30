# 🎓 ScholarRAG Pro — Academic RAG Tutor, Exam Paper Generator & Adaptive Quiz Analytics

A full-fledged, upscaled academic study platform built with **Python, Streamlit, PyMuPDF, Sentence Transformers, NumPy, ReportLab, Plotly, SQLite, and the Google Gemini API (`google-genai` SDK)**.

---

## Architecture & Module Breakdown

| Module | Components | Key Files |
| --- | --- | --- |
| **1. Core RAG Pipeline** | SentenceTransformer (`all-MiniLM-L6-v2`) L2-normalized embeddings, persistent NumPy Hybrid Vector Store (**Dense Cosine + BM25 + MMR diversification**), Gemini 4 Interactions API (`gemini-4-hydrogen`) with streaming & Pydantic structured outputs, multi-turn grounded study chatbot with inline `[DocName, p. X]` citations & 5 study modes. | `src/embeddings.py`, `src/vector_store.py`, `src/llm_client.py`, `src/rag_pipeline.py` |
| **2. Document Processing** | Multi-PDF ingestion via **PyMuPDF (`fitz`)**, SHA-256 deduplication, page-level text cleaning, section heading detection, sentence-aware overlapping chunking, topic extraction, document role tagging (`Study Material` / `PYQ` / `Syllabus`), and 1-click Demo Course Pack PDF generator. | `src/document_processor.py`, `src/sample_data.py` |
| **3. Question Paper Generation** | Midsem, Endsem, Unit Quiz, Custom & **PYQ-Guided Mock Paper** generation; configurable difficulty sliders & section/marks blueprints; internal `OR` choices; Bloom's taxonomy tagging; full **Answer Keys & Marking Rubrics**; print-ready **PDF, Markdown & JSON** exports. *(Also copied standalone in `step 3/`.)* | `src/question_paper/` & `step 3/` |
| **4. MCQ Generation & Analytics** | Grounded MCQ generation with hints, explanations & page citations; interactive quiz runner with progress & timer; SQLite analytics (`data/analytics.db`); difficulty-weighted **Weak-Topic Identification**; AI **Personalized Revision Recommendations** with exact page pointers & 1-click remedial quizzes. | `src/mcq_engine.py`, `src/analytics_engine.py` |
| **5. Frontend & UI** | Modern tabbed Streamlit interface with custom styling, Knowledge Base manager, streaming RAG Chatbot, Exam Paper Studio, Interactive MCQ Quiz, and Plotly Performance Dashboard. | `app.py`, `src/ui/` |

---

## Quick Start (Full-Stack React + FastAPI — Recommended)

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Build or run the React + TypeScript + Tailwind frontend:**
   ```bash
   cd frontend && npm install && npm run build && cd ..
   ```
3. **Start the FastAPI backend (serves both the REST/SSE API and the React SPA):**
   ```bash
   uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
   Then open **`http://localhost:8000`** in your browser! *(For frontend hot-reload during development, also run `npm run dev` in `frontend/` and open `http://localhost:5173`.)*

---

## Alternative: Streamlit & Standalone Step 3

- **Streamlit version:** `streamlit run app.py`
- **Standalone Step 3 (Question Paper Generation) copy:** `streamlit run "step 3/standalone_app.py"`
- **Configure Gemini API Key:** Add `GEMINI_API_KEY` in `.env` or click **API Key / Demo Mode** in the top header.
