"""Module 5F: Interactive 3D Flashcards & Exam Cheat-Sheet Studio UI."""

from __future__ import annotations

import html
import streamlit as st

from src.llm_client import GeminiLLMClient
from src.study_tools import FlashcardItem, StudyToolsEngine
from src.vector_store import NumpyVectorStore


def render_study_tools_tab(
    vector_store: NumpyVectorStore,
    llm_client: GeminiLLMClient,
) -> None:
    st.subheader("Flashcards & Exam Cheat-Sheet Studio")
    st.caption(
        "Turn your uploaded PDFs into interactive active-recall flashcards and downloadable "
        "high-yield revision cheat sheets with exact page citations."
    )

    if vector_store.total_chunks == 0:
        st.warning(
            "No documents indexed yet. Click Load Demo Course Pack at the top or upload PDFs in Knowledge Base."
        )
        return

    all_docs = [d.doc_name for d in vector_store.documents.values() if d.doc_type != "pyq"] or [
        d.doc_name for d in vector_store.documents.values()
    ]
    all_topics = vector_store.get_all_topics()
    engine = StudyToolsEngine(vector_store=vector_store, llm_client=llm_client)

    sub_fc, sub_cs = st.tabs(["Interactive Flashcards", "Exam Cheat-Sheet Compiler"])

    # ---- Sub-tab 1: Interactive Flashcards ----
    with sub_fc:
        with st.container(border=True):
            c1, c2, c3 = st.columns([1.0, 1.4, 1.4])
            num_cards = c1.slider("Deck Size", min_value=4, max_value=16, value=6)
            sel_docs = c2.multiselect("Source Docs (empty = all)", options=all_docs, default=[], key="fc_docs")
            sel_topics = c3.multiselect("Focus Topics (optional)", options=all_topics, default=[], key="fc_topics")

            if st.button("Generate Flashcard Deck", type="primary", width="stretch"):
                with st.spinner("Building active-recall flashcard deck..."):
                    try:
                        cards, fallback = engine.generate_flashcards(
                            num_cards=num_cards,
                            selected_docs=sel_docs or None,
                            focus_topics=sel_topics or None,
                        )
                        st.session_state["fc_deck"] = cards
                        st.session_state["fc_idx"] = 0
                        st.session_state["fc_flipped"] = False
                        st.session_state["fc_ratings"] = {}
                        st.session_state["fc_fallback"] = fallback
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Flashcard generation failed: {exc}")

        deck: list[FlashcardItem] = st.session_state.get("fc_deck", [])
        if deck:
            idx = int(st.session_state.get("fc_idx", 0)) % len(deck)
            flipped = bool(st.session_state.get("fc_flipped", False))
            ratings: dict[int, str] = st.session_state.setdefault("fc_ratings", {})
            card = deck[idx]

            mastered_cnt = sum(1 for r in ratings.values() if r == "Easy")
            st.progress(
                (idx + 1) / len(deck),
                text=f"Card {idx + 1} of {len(deck)}  |  Rated: {len(ratings)}/{len(deck)}  |  Mastered: {mastered_cnt}",
            )

            side_label = "ANSWER / EXPLANATION" if flipped else "QUESTION / PROMPT (Click Flip Card)"
            card_body = html.escape(card.back if flipped else card.front)
            side_cls = "flashcard-box flipped" if flipped else "flashcard-box"

            st.markdown(
                f"""
                <div class="{side_cls}">
                    <div class="flashcard-meta">
                        <span class="badge badge-blue">{html.escape(card.topic)}</span>
                        <span class="badge badge-slate">[{html.escape(card.source_doc)}, p. {card.source_page}]</span>
                    </div>
                    <div class="flashcard-side-tag">{side_label}</div>
                    <div class="flashcard-text">{card_body}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            n1, n2, n3 = st.columns([1, 1.4, 1])
            if n1.button("Previous Card", width="stretch"):
                st.session_state["fc_idx"] = (idx - 1) % len(deck)
                st.session_state["fc_flipped"] = False
                st.rerun()
            if n2.button("Flip Card", type="primary", width="stretch"):
                st.session_state["fc_flipped"] = not flipped
                st.rerun()
            if n3.button("Next Card", width="stretch"):
                st.session_state["fc_idx"] = (idx + 1) % len(deck)
                st.session_state["fc_flipped"] = False
                st.rerun()

            if flipped:
                st.caption("Rate your recall confidence:")
                r1, r2, r3 = st.columns(3)
                for col, label in [(r1, "Again"), (r2, "Good"), (r3, "Easy")]:
                    if col.button(f"Mark: {label}", key=f"rate_{idx}_{label}", width="stretch"):
                        ratings[idx] = label
                        st.session_state["fc_idx"] = (idx + 1) % len(deck)
                        st.session_state["fc_flipped"] = False
                        st.rerun()

    # ---- Sub-tab 2: Exam Cheat-Sheet Compiler ----
    with sub_cs:
        with st.container(border=True):
            c1, c2, c3 = st.columns([1.4, 1.2, 1.2])
            sheet_title = c1.text_input("Cheat Sheet Title", value="CS Core High-Yield Exam Revision Sheet")
            cs_docs = c2.multiselect("Source Docs (empty = all)", options=all_docs, default=[], key="cs_docs")
            cs_topics = c3.multiselect("Focus Topics (optional)", options=all_topics, default=[], key="cs_topics")

            if st.button("Compile Revision Cheat Sheet", type="primary", width="stretch"):
                with st.spinner("Synthesizing definitions, formulas, tables & exam traps..."):
                    try:
                        md, _ = engine.generate_cheat_sheet(
                            title=sheet_title,
                            selected_docs=cs_docs or None,
                            focus_topics=cs_topics or None,
                        )
                        st.session_state["cheat_sheet_md"] = md
                        st.session_state["cheat_sheet_title"] = sheet_title
                    except Exception as exc:
                        st.error(f"Cheat sheet generation failed: {exc}")

        cs_md: str | None = st.session_state.get("cheat_sheet_md")
        if cs_md:
            cs_title = st.session_state.get("cheat_sheet_title", "Revision_Cheat_Sheet")
            d1, d2 = st.columns(2)
            d1.download_button(
                "Download Cheat Sheet (PDF)",
                data=StudyToolsEngine.cheat_sheet_to_pdf(cs_title, cs_md),
                file_name=f"{cs_title.replace(' ', '_')}.pdf",
                mime="application/pdf",
                width="stretch",
            )
            d2.download_button(
                "Download Cheat Sheet (Markdown)",
                data=cs_md,
                file_name=f"{cs_title.replace(' ', '_')}.md",
                mime="text/markdown",
                width="stretch",
            )
            with st.container(border=True):
                st.markdown(cs_md)
