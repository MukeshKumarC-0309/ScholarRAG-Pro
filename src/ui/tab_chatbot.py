"""Module 5B: Grounded RAG Study Chatbot UI."""

from __future__ import annotations

import streamlit as st

from src.rag_pipeline import RAGPipeline, STUDY_MODES
from src.ui.styles import confidence_badge
from src.vector_store import NumpyVectorStore


def _export_chat_markdown(messages: list[dict]) -> str:
    lines = ["# ScholarRAG Pro - Study Chat Transcript\n"]
    for msg in messages:
        role = "Student" if msg["role"] == "user" else "ScholarRAG Tutor"
        lines.append(f"## {role}\n\n{msg['content']}\n")
    return "\n---\n".join(lines)


def render_chatbot_tab(
    vector_store: NumpyVectorStore,
    rag_pipeline: RAGPipeline,
    top_k: int = 6,
) -> None:
    st.subheader("Grounded Academic RAG Chatbot")

    if vector_store.total_chunks == 0:
        st.warning(
            "No documents indexed yet. Click Load Demo Course Pack at the top or upload PDFs in Knowledge Base."
        )
        return

    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = []
    if "chat_bookmarks" not in st.session_state:
        st.session_state["chat_bookmarks"] = []

    if st.session_state["chat_bookmarks"]:
        with st.expander(f"Saved Study Bookmarks ({len(st.session_state['chat_bookmarks'])})", expanded=False):
            for b_idx, bm in enumerate(st.session_state["chat_bookmarks"]):
                st.markdown(f"**{b_idx + 1}. {bm['title']}**")
                st.markdown(bm["content"])
                st.divider()

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.5, 2.0, 0.85, 0.75])
        with c1:
            study_mode = st.selectbox("Response Mode", options=list(STUDY_MODES.keys()), index=0)
        with c2:
            all_docs = [d.doc_name for d in vector_store.documents.values()]
            selected_docs = st.multiselect(
                "Scope to Documents (empty = all)",
                options=all_docs,
                default=[],
            )
        with c3:
            st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
            st.download_button(
                "Export Chat",
                data=_export_chat_markdown(st.session_state["chat_messages"]),
                file_name="ScholarRAG_Chat_Notes.md",
                mime="text/markdown",
                disabled=not st.session_state["chat_messages"],
                width="stretch",
            )
        with c4:
            st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
            if st.button("Clear", width="stretch"):
                st.session_state["chat_messages"] = []
                st.rerun()

    if not st.session_state["chat_messages"]:
        st.markdown("#### Suggested Study Questions")
        starters = [
            "Explain AVL Tree rotations and compare them with Red-Black Trees.",
            "What are Coffman's 4 conditions for deadlock and how does Banker's Algorithm help?",
            "Distinguish between 3NF, BCNF, and Strict 2PL with examples.",
            "Summarize the Master Theorem cases and compare Merge Sort vs QuickSort.",
        ]
        s_cols = st.columns(2)
        for idx, q in enumerate(starters):
            if s_cols[idx % 2].button(q, key=f"starter_{idx}", width="stretch"):
                st.session_state["pending_chat_prompt"] = q
                st.rerun()

    for m_idx, msg in enumerate(st.session_state["chat_messages"]):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                if msg.get("sources"):
                    conf = msg.get("confidence", 0.0)
                    st.markdown(
                        f"{confidence_badge(conf)} "
                        f'<span class="badge badge-blue">{msg.get("mode", "Balanced Academic")}</span>'
                        f'<span class="badge badge-slate">{len(msg["sources"])} Sources Cited</span>',
                        unsafe_allow_html=True,
                    )
                act1, act2, act3 = st.columns([1.2, 1.3, 1.3])
                if act1.button("Save Bookmark", key=f"bm_{m_idx}", width="stretch"):
                    prev_q = (
                        st.session_state["chat_messages"][m_idx - 1]["content"][:80]
                        if m_idx > 0
                        else "Saved Note"
                    )
                    st.session_state["chat_bookmarks"].append(
                        {"title": prev_q, "content": msg["content"]}
                    )
                    st.toast("Saved to Study Bookmarks!")
                if act2.button("Explain Simpler", key=f"sim_{m_idx}", width="stretch"):
                    st.session_state["pending_chat_prompt"] = "Explain the previous answer in simpler terms with an intuitive analogy."
                    st.rerun()
                if act3.button("Key Exam Points", key=f"ex_{m_idx}", width="stretch"):
                    st.session_state["pending_chat_prompt"] = "Summarize the previous topic into 5 crisp exam-ready bullet points."
                    st.rerun()
                if msg.get("sources"):
                    with st.expander("View Retrieved Source Evidence & Page References"):
                        for src in msg["sources"]:
                            dense = src.get("dense_score", src["score"])
                            lex = src.get("lexical_score", 0.0)
                            st.markdown(
                                f"""
                                <div class="citation-card">
                                    <strong>{src['citation']}</strong> - <em>{src['section']}</em>
                                    <span class="badge badge-teal" style="float:right;">Hybrid {src['score']:.2f}</span>
                                    <div style="font-size:0.76rem; color:#94a3b8; margin-top:0.2rem;">
                                        Semantic: {dense:.2f} | Lexical BM25: {lex:.2f}
                                    </div>
                                    <div style="margin-top:0.4rem;">{src['snippet']}</div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )

    user_prompt = st.chat_input("Ask anything from your uploaded PDFs, notes, or PYQs...")
    if not user_prompt and st.session_state.get("pending_chat_prompt"):
        user_prompt = st.session_state.pop("pending_chat_prompt")

    if user_prompt:
        st.session_state["chat_messages"].append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            try:
                token_gen, results, confidence, used_fallback = rag_pipeline.stream_answer(
                    query=user_prompt,
                    top_k=top_k,
                    doc_names=selected_docs or None,
                    mode=study_mode,
                    history=st.session_state["chat_messages"][:-1],
                )
                full_response = st.write_stream(token_gen)
            except Exception as exc:
                full_response = f"Error calling Gemini API: `{exc}`"
                results, confidence = [], 0.0
                st.error(full_response)

            serialized_sources = [
                {
                    "citation": r.chunk.citation,
                    "section": r.chunk.section_heading or "General",
                    "score": r.score,
                    "dense_score": r.dense_score,
                    "lexical_score": r.lexical_score,
                    "snippet": r.chunk.text[:420] + ("..." if len(r.chunk.text) > 420 else ""),
                }
                for r in results
            ]

            if serialized_sources:
                st.markdown(
                    f"{confidence_badge(confidence)} "
                    f'<span class="badge badge-blue">{study_mode}</span>'
                    f'<span class="badge badge-slate">{len(serialized_sources)} Sources Cited</span>',
                    unsafe_allow_html=True,
                )
                with st.expander("View Retrieved Source Evidence & Page References"):
                    for src in serialized_sources:
                        st.markdown(
                            f"""
                            <div class="citation-card">
                                <strong>{src['citation']}</strong> - <em>{src['section']}</em>
                                <span class="badge badge-teal" style="float:right;">Hybrid {src['score']:.2f}</span>
                                <div style="font-size:0.76rem; color:#94a3b8; margin-top:0.2rem;">
                                    Semantic: {src['dense_score']:.2f} | Lexical BM25: {src['lexical_score']:.2f}
                                </div>
                                <div style="margin-top:0.4rem;">{src['snippet']}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

        st.session_state["chat_messages"].append(
            {
                "role": "assistant",
                "content": full_response,
                "sources": serialized_sources,
                "confidence": confidence,
                "mode": study_mode,
            }
        )
