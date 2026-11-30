"""Module 5A: Knowledge Base & Multi-PDF Document Management UI."""

from __future__ import annotations

from collections import Counter

import plotly.express as px
import streamlit as st

from config import SAMPLE_DOCS_DIR
from src.document_processor import DocumentProcessor
from src.sample_data import generate_demo_pdfs
from src.ui.styles import render_kpi_card
from src.vector_store import NumpyVectorStore


DOC_TYPE_LABELS = {
    "study_material": "Study Material / Notes / Textbook",
    "pyq": "Previous Year Question Paper (PYQ)",
    "syllabus": "Course Syllabus",
}


def load_demo_pack_into_store(
    vector_store: NumpyVectorStore,
    chunk_size: int = 850,
    chunk_overlap: int = 160,
) -> int:
    demo_files = generate_demo_pdfs(SAMPLE_DOCS_DIR)
    processor = DocumentProcessor(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    existing_hashes = {d.file_hash for d in vector_store.documents.values()}
    total_added = 0
    for fname, raw_bytes, dtype in demo_files:
        fhash = processor.compute_hash(raw_bytes)
        if fhash in existing_hashes:
            continue
        rec, chunks = processor.process_bytes(raw_bytes, fname, doc_type=dtype)
        vector_store.add_documents([rec], chunks)
        existing_hashes.add(fhash)
        total_added += 1
    return total_added


def render_documents_tab(
    vector_store: NumpyVectorStore,
    chunk_size: int = 850,
    chunk_overlap: int = 160,
) -> None:
    st.subheader("Knowledge Base & Multi-PDF Ingestion")
    st.caption(
        "Upload multiple PDFs, lecture notes, textbooks, or PYQs. Every chunk retains its exact "
        "document name, page number, section heading, and auto-extracted topics."
    )

    col_upload, col_demo = st.columns([2.1, 1.0], gap="large")

    with col_upload:
        with st.container(border=True):
            st.markdown("#### Upload Course Documents")
            doc_type = st.selectbox(
                "Document Category",
                options=list(DOC_TYPE_LABELS.keys()),
                format_func=lambda k: DOC_TYPE_LABELS[k],
                help="Tagging past exam papers as 'PYQ' unlocks PYQ Pattern Analysis & Mock Paper Generation.",
            )
            uploaded_files = st.file_uploader(
                "Drag & drop one or more PDF / TXT / MD files",
                type=["pdf", "txt", "md"],
                accept_multiple_files=True,
            )

            if st.button(
                "Process & Index Uploaded Files",
                type="primary",
                disabled=not uploaded_files,
                width="stretch",
            ):
                processor = DocumentProcessor(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
                existing_hashes = [d.file_hash for d in vector_store.documents.values()]
                payload = [(f.name, f.getvalue()) for f in uploaded_files]

                with st.spinner(f"Extracting text, chunking & embedding {len(payload)} file(s)..."):
                    records, chunks, skipped = processor.process_multiple(
                        payload, doc_type=doc_type, existing_hashes=existing_hashes
                    )
                    if chunks:
                        vector_store.add_documents(records, chunks)

                if records:
                    st.success(
                        f"Indexed {len(records)} document(s) into {len(chunks)} searchable chunks."
                    )
                if skipped:
                    st.info(f"Skipped duplicate file(s): {', '.join(skipped)}")
                st.rerun()

    with col_demo:
        with st.container(border=True):
            st.markdown("#### Quick Start Demo Pack")
            st.markdown(
                "Load 4 realistic university PDFs (**DSA**, **Operating Systems**, **DBMS**, and **CS301 Endsem PYQ 2025**) "
                "to explore RAG Chat, Exam Generation, PYQ Mocks & MCQ Analytics immediately."
            )
            if st.button("Load Demo Course Pack", type="primary", width="stretch", key="kb_load_demo"):
                with st.spinner("Generating & indexing Demo Course Pack PDFs..."):
                    total_added = load_demo_pack_into_store(vector_store, chunk_size, chunk_overlap)
                if total_added:
                    st.success(f"Loaded {total_added} demo PDF(s) into the Knowledge Base.")
                else:
                    st.info("Demo Course Pack is already indexed.")
                st.rerun()

            if vector_store.total_documents > 0:
                if st.button("Clear Entire Knowledge Base", width="stretch"):
                    vector_store.clear()
                    st.warning("Knowledge Base cleared.")
                    st.rerun()

    st.divider()

    if not vector_store.documents:
        st.markdown(
            """
            <div class="empty-state-box">
                <h3>Your Knowledge Base is Ready</h3>
                <p>Upload your course PDFs above or click <strong>Load Demo Course Pack</strong> to unlock visual corpus maps, cited RAG chat, exam paper generation, and interactive quizzes.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    total_pages = sum(d.total_pages for d in vector_store.documents.values())
    total_words = sum(d.total_words for d in vector_store.documents.values())
    pyq_count = sum(1 for d in vector_store.documents.values() if d.doc_type == "pyq")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Indexed Documents", vector_store.total_documents, "Active in vector store", "blue")
    with k2:
        render_kpi_card("Total Pages", total_pages, f"{total_words:,} words extracted", "teal")
    with k3:
        render_kpi_card("Searchable Chunks", vector_store.total_chunks, "Hybrid Dense + BM25", "purple")
    with k4:
        render_kpi_card("PYQ Papers", pyq_count, "Exam pattern intelligence", "amber")

    ch1, ch2 = st.columns([1.15, 1.0])
    with ch1:
        doc_rows = [
            {
                "Document": d.doc_name.replace(".pdf", ""),
                "Chunks": d.total_chunks,
                "Category": d.doc_type.replace("_", " ").title(),
            }
            for d in vector_store.documents.values()
        ]
        fig_docs = px.bar(
            doc_rows,
            x="Chunks",
            y="Document",
            color="Category",
            orientation="h",
            title="Indexed Chunks per Document",
            template="plotly_dark",
            color_discrete_map={
                "Study Material": "#38bdf8",
                "Pyq": "#a78bfa",
                "Syllabus": "#2dd4bf",
            },
        )
        fig_docs.update_layout(
            height=300,
            margin=dict(l=10, r=10, t=40, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_docs, width="stretch")

    with ch2:
        topic_counter: Counter[str] = Counter()
        for c in vector_store.chunks:
            for t in c.topics:
                topic_counter[t] += 1
        top_topics = topic_counter.most_common(10)
        if top_topics:
            fig_topics = px.bar(
                x=[cnt for _, cnt in top_topics],
                y=[name for name, _ in top_topics],
                orientation="h",
                title="Top Auto-Detected Course Topics",
                labels={"x": "Chunk Mentions", "y": "Topic"},
                template="plotly_dark",
                color_discrete_sequence=["#818cf8"],
            )
            fig_topics.update_layout(
                height=300,
                margin=dict(l=10, r=10, t=40, b=10),
                yaxis=dict(autorange="reversed"),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_topics, width="stretch")

    st.markdown("### Indexed Document Library")
    docs_list = list(vector_store.documents.items())
    for i in range(0, len(docs_list), 2):
        row_cols = st.columns(2)
        for col, (doc_id, rec) in zip(row_cols, docs_list[i : i + 2]):
            badge_cls = (
                "badge-purple"
                if rec.doc_type == "pyq"
                else ("badge-teal" if rec.doc_type == "syllabus" else "badge-blue")
            )
            topic_pills = "".join(
                f'<span class="badge badge-slate">{t}</span>' for t in rec.topics[:6]
            )
            with col:
                with st.container(border=True):
                    c_info, c_act = st.columns([4.2, 1.1])
                    with c_info:
                        st.markdown(
                            f"**{rec.doc_name}**  \n"
                            f'<span class="badge {badge_cls}">{rec.doc_type.replace("_", " ").title()}</span>',
                            unsafe_allow_html=True,
                        )
                        st.caption(
                            f"{rec.total_pages} pages  |  {rec.total_chunks} chunks  |  {rec.total_words:,} words"
                        )
                    with c_act:
                        if st.button("Remove", key=f"rm_{doc_id}", width="stretch"):
                            vector_store.remove_document(doc_id)
                            st.rerun()
                    if topic_pills:
                        st.markdown(topic_pills, unsafe_allow_html=True)

    with st.expander("Live Hybrid Semantic Search Playground (Dense + BM25)", expanded=False):
        q_search = st.text_input(
            "Search across all indexed PDFs",
            placeholder="e.g., AVL tree rotation, Banker's Algorithm, BCNF, Master Theorem...",
            key="kb_live_search",
        )
        if q_search.strip():
            hits = vector_store.search(q_search.strip(), top_k=5)
            if not hits:
                st.info("No matching passages found.")
            else:
                for h in hits:
                    st.markdown(
                        f"""
                        <div class="citation-card">
                            <strong>{h.chunk.citation}</strong> - <em>{h.chunk.section_heading or 'General'}</em>
                            <span class="badge badge-teal" style="float:right;">Hybrid {h.score:.2f}</span>
                            <div style="font-size:0.75rem;color:#94a3b8;margin-top:0.15rem;">
                                Semantic: {h.dense_score:.2f} | BM25 Lexical: {h.lexical_score:.2f}
                            </div>
                            <div style="margin-top:0.35rem;">{h.chunk.text[:440]}{'...' if len(h.chunk.text) > 440 else ''}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    with st.expander("Inspect Extracted Chunks & Page Provenance"):
        doc_filter = st.selectbox(
            "Filter chunks by document",
            options=["All Documents"] + [d.doc_name for d in vector_store.documents.values()],
        )
        filtered = (
            vector_store.chunks
            if doc_filter == "All Documents"
            else [c for c in vector_store.chunks if c.doc_name == doc_filter]
        )
        st.caption(f"Showing first {min(15, len(filtered))} of {len(filtered)} chunks.")
        for c in filtered[:15]:
            st.markdown(
                f"**{c.citation}** - *{c.section_heading or 'General'}* "
                f"({c.word_count} words | Topics: {', '.join(c.topics[:3])})"
            )
            st.text(c.text[:450] + ("..." if len(c.text) > 450 else ""))
