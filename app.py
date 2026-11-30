"""ScholarRAG Pro — Streamlit Cloud-Ready Application Entrypoint.

Dynamic dark cosmic glassmorphism UI with interactive neural constellation
background, clean icon-free typography (zero mojibake), st.secrets support
for Streamlit Community Cloud, and all 5 integrated modules.
"""

from __future__ import annotations

import streamlit as st

from config import (
    ANALYTICS_DB_PATH,
    AVAILABLE_GEMINI_MODELS,
    AppConfig,
    DEFAULT_EMBEDDING_MODEL,
    VECTOR_STORE_DIR,
)
from src.analytics_engine import AnalyticsEngine
from src.embeddings import EmbeddingEngine
from src.llm_client import GeminiLLMClient
from src.rag_pipeline import RAGPipeline
from src.ui.styles import inject_styles, render_hero, render_workflow_stepper
from src.ui.tab_chatbot import render_chatbot_tab
from src.ui.tab_dashboard import render_dashboard_tab
from src.ui.tab_documents import load_demo_pack_into_store, render_documents_tab
from src.ui.tab_mcq_quiz import render_mcq_quiz_tab
from src.ui.tab_question_paper import render_question_paper_tab
from src.ui.tab_study_tools import render_study_tools_tab
from src.vector_store import NumpyVectorStore


st.set_page_config(
    page_title="ScholarRAG Pro - Academic RAG & Exam Studio",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _get_default_api_key(fallback: str) -> str:
    """Read GEMINI_API_KEY from Streamlit Cloud secrets if configured, else env."""
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
        if secret_key:
            return str(secret_key)
    except Exception:
        pass
    return fallback


@st.cache_resource(show_spinner="Initializing embedding engine & vector store...")
def load_core_services(embedding_model: str):
    embedder = EmbeddingEngine(model_name=embedding_model)
    store = NumpyVectorStore(embedding_engine=embedder, persist_dir=VECTOR_STORE_DIR)
    analytics = AnalyticsEngine(db_path=ANALYTICS_DB_PATH)
    return embedder, store, analytics


def main() -> None:
    inject_styles()
    cfg = AppConfig()
    default_key = _get_default_api_key(cfg.gemini_api_key)
    embedder, vector_store, analytics_engine = load_core_services(DEFAULT_EMBEDDING_MODEL)

    # Sidebar Configuration
    with st.sidebar:
        st.markdown("## ScholarRAG Pro")
        st.caption("Academic RAG Tutor, Exam Studio & Adaptive Quiz Suite")
        st.divider()

        st.markdown("### Gemini API Settings")
        selected_model = st.selectbox(
            "Gemini Model",
            options=AVAILABLE_GEMINI_MODELS,
            index=AVAILABLE_GEMINI_MODELS.index(cfg.gemini_model),
        )

        if default_key:
            st.success(f"Gemini Live ({selected_model}) - Server key active")
            with st.expander("Override with your own API key (optional)", expanded=False):
                user_override_key = st.text_input(
                    "Custom Gemini API Key",
                    value="",
                    type="password",
                    placeholder="Leave blank to use server key",
                )
            api_key = user_override_key.strip() or default_key
        else:
            api_key = st.text_input(
                "Gemini API Key",
                value="",
                type="password",
                placeholder="Paste your Gemini API key...",
                help="Works in Offline Demo Mode if left blank.",
            ).strip()
            if api_key:
                st.success(f"Gemini Live ({selected_model})")
            else:
                st.info("Offline Demo Mode - paste key for Gemini 4")

        llm_client = GeminiLLMClient(api_key=api_key, model=selected_model)

        st.divider()
        st.markdown("### RAG & Chunking Controls")
        top_k = st.slider("Top-K Retrieved Chunks", 2, 12, cfg.top_k)
        chunk_size = st.slider("Chunk Size (chars)", 400, 1400, cfg.chunk_size, step=50)
        chunk_overlap = st.slider("Chunk Overlap (chars)", 50, 300, cfg.chunk_overlap, step=20)

        st.divider()
        st.markdown("### Workspace Status")
        st.caption(f"Embeddings: {embedder.backend_name}")
        c_s1, c_s2 = st.columns(2)
        c_s1.metric("Docs", vector_store.total_documents)
        c_s2.metric("Chunks", vector_store.total_chunks)

        kpis = analytics_engine.get_overview_kpis()
        c_s3, c_s4 = st.columns(2)
        c_s3.metric("Quizzes", kpis["total_quizzes"])
        c_s4.metric("Avg Score", f"{kpis['avg_score']}%")

    status_pill = (
        f"Gemini Live | {selected_model}"
        if llm_client.is_configured
        else "Offline Demo Mode Active"
    )
    render_hero(cfg.app_title, cfg.app_subtitle, status_pill=status_pill)

    if vector_store.total_documents == 0:
        ob1, ob2 = st.columns([3.2, 1.2])
        ob1.info(
            "New here? Click Load Demo Course Pack to index 4 sample university PDFs "
            "(DSA, Operating Systems, DBMS & CS301 PYQ 2025) and unlock all tabs immediately."
        )
        if ob2.button("Load Demo Course Pack", type="primary", width="stretch", key="top_load_demo"):
            with st.spinner("Generating & indexing Demo Course Pack..."):
                load_demo_pack_into_store(vector_store, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
            st.rerun()

    rag_pipeline = RAGPipeline(vector_store=vector_store, llm_client=llm_client)

    tab_docs, tab_chat, tab_paper, tab_quiz, tab_study, tab_dash = st.tabs(
        [
            "Knowledge Base",
            "RAG Study Chatbot",
            "Question Paper Studio",
            "Interactive MCQ Quiz",
            "Flashcards & Cheat Sheet",
            "Performance Dashboard",
        ]
    )

    with tab_docs:
        render_workflow_stepper(
            has_docs=vector_store.total_documents > 0,
            has_chat=bool(st.session_state.get("chat_messages")),
            has_paper=st.session_state.get("generated_paper") is not None,
            has_quiz=kpis["total_quizzes"] > 0,
        )
        render_documents_tab(
            vector_store=vector_store,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    with tab_chat:
        render_chatbot_tab(
            vector_store=vector_store,
            rag_pipeline=rag_pipeline,
            top_k=top_k,
        )

    with tab_paper:
        render_question_paper_tab(
            vector_store=vector_store,
            llm_client=llm_client,
        )

    with tab_quiz:
        render_mcq_quiz_tab(
            vector_store=vector_store,
            llm_client=llm_client,
            analytics_engine=analytics_engine,
        )

    with tab_study:
        render_study_tools_tab(
            vector_store=vector_store,
            llm_client=llm_client,
        )

    with tab_dash:
        render_dashboard_tab(
            vector_store=vector_store,
            llm_client=llm_client,
            analytics_engine=analytics_engine,
        )


if __name__ == "__main__":
    main()
