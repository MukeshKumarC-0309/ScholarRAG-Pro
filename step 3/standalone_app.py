"""Step 3 â€” Standalone Streamlit App for Question Paper Generation.

Run independently via:
    streamlit run "step 3/standalone_app.py"
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure local imports inside `step 3/` resolve regardless of working directory
STEP3_DIR = Path(__file__).resolve().parent
if str(STEP3_DIR) not in sys.path:
    sys.path.insert(0, str(STEP3_DIR))

import pymupdf as fitz
import streamlit as st
from dotenv import load_dotenv

from models import StudyChunk
from paper_generator import StandalonePaperGenerator
from pyq_analyzer import extract_topics
from ui_question_paper import render_step3_ui

load_dotenv()

st.set_page_config(
    page_title="Step 3 â€” Question Paper Generator",
    page_icon="ðŸ“",
    layout="wide",
)


DEMO_STUDY_CHUNKS = [
    StudyChunk(
        doc_name="Data_Structures_Notes.pdf",
        page_number=1,
        section_heading="Asymptotic Analysis & Master Theorem",
        text=(
            "Big-O O(g(n)) gives an asymptotic upper bound, Omega(g(n)) gives a lower bound, and Theta(g(n)) "
            "gives a tight bound. The Master Theorem solves T(n) = aT(n/b) + f(n) across three cases. "
            "Merge Sort satisfies T(n) = 2T(n/2) + O(n) -> Theta(n log n); QuickSort averages O(n log n) "
            "but has O(n^2) worst-case complexity."
        ),
        topics=["Asymptotic Analysis", "Master Theorem", "Merge Sort"],
    ),
    StudyChunk(
        doc_name="Data_Structures_Notes.pdf",
        page_number=2,
        section_heading="AVL Trees, Red-Black Trees & Heaps",
        text=(
            "AVL Trees enforce balance factor BF = height(left) - height(right) in {-1, 0, +1} using LL, RR, "
            "LR, and RL rotations in O(1) pointer updates, guaranteeing O(log n) search, insert, and delete. "
            "Binary Heaps support O(n) bottom-up build-heap and O(log n) insert/extract-min."
        ),
        topics=["AVL Trees", "Rotations", "Binary Heaps"],
    ),
    StudyChunk(
        doc_name="Operating_Systems_Notes.pdf",
        page_number=1,
        section_heading="CPU Scheduling & Deadlocks",
        text=(
            "CPU Scheduling compares FCFS (Convoy Effect), SJF/SRTF (minimum average waiting time, risk of starvation), "
            "and Round Robin (fair time quantum q). Coffman's four necessary deadlock conditions are Mutual Exclusion, "
            "Hold and Wait, No Preemption, and Circular Wait. Banker's Algorithm avoids deadlock via safe-state checks."
        ),
        topics=["CPU Scheduling", "Deadlock", "Banker Algorithm"],
    ),
    StudyChunk(
        doc_name="DBMS_Notes.pdf",
        page_number=1,
        section_heading="Normalization, ACID & B+ Trees",
        text=(
            "Normalization progresses through 1NF, 2NF, 3NF (no transitive dependencies), and BCNF (every non-trivial "
            "FD X -> A has X as a superkey). Transactions enforce ACID via Write-Ahead Logging and Strict 2PL. "
            "B+ Trees store data pointers in linked leaf nodes for high fan-out and fast range scans."
        ),
        topics=["Normalization", "ACID Transactions", "B+ Trees"],
    ),
]

DEMO_PYQ_CHUNKS = [
    StudyChunk(
        doc_name="CS301_Endsem_PYQ_2025.pdf",
        page_number=1,
        doc_type="pyq",
        section_heading="Endsem 2025",
        text=(
            "SECTION A - Short Answer (5 x 2 = 10 Marks)\n"
            "Q1. Define Big-O, Omega, and Theta notations. [2 Marks]\n"
            "Q2. State Coffman's four necessary conditions for deadlock. [2 Marks]\n"
            "Q3. Distinguish between 3NF and BCNF. [2 Marks]\n"
            "SECTION B - Analytical (4 x 5 = 20 Marks)\n"
            "Q4. Solve T(n) = 2T(n/2) + n using the Master Theorem. [5 Marks]\n"
            "Q5. Explain AVL Tree LL, RR, LR, and RL rotations with examples. [5 Marks]\n"
            "Q6. Compare FCFS, SJF, and Round Robin CPU scheduling. [5 Marks]\n"
            "SECTION C - Long Descriptive (2 x 10 = 20 Marks)\n"
            "Q7. Explain ACID properties, Strict 2PL, and B+ Tree indexing in DBMS. [10 Marks]"
        ),
    )
]


def _extract_chunks_from_upload(uploaded_file, doc_type: str) -> list[StudyChunk]:
    raw = uploaded_file.getvalue()
    name = uploaded_file.name
    chunks: list[StudyChunk] = []
    if name.lower().endswith(".pdf"):
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            for p_idx, page in enumerate(pdf, start=1):
                txt = (page.get_text("text") or "").strip()
                if txt:
                    chunks.append(
                        StudyChunk(
                            doc_name=name,
                            page_number=p_idx,
                            text=txt,
                            doc_type=doc_type,
                            topics=extract_topics(txt, top_n=4),
                        )
                    )
    else:
        txt = raw.decode("utf-8", errors="ignore").strip()
        if txt:
            chunks.append(
                StudyChunk(
                    doc_name=name,
                    page_number=1,
                    text=txt,
                    doc_type=doc_type,
                    topics=extract_topics(txt, top_n=6),
                )
            )
    return chunks


def main() -> None:
    st.title("Step 3 - Standalone Question Paper Generator")
    st.caption("Independent copy of Step 3 components: Midsem/Endsem Generation, PYQ Mock Analysis, Answer Key & PDF Export.")

    st.session_state.setdefault("s3_study_chunks", [])
    st.session_state.setdefault("s3_pyq_chunks", [])

    with st.sidebar:
        st.markdown("## Gemini API Settings")
        model = st.selectbox(
            "Gemini Model",
            ["gemini-4-hydrogen", "gemini-4-argon", "gemini-4-neon", "gemini-3.5-flash-lite"],
        )
        server_key = os.getenv("GEMINI_API_KEY", "").strip()
        if server_key and server_key != "your_gemini_api_key_here":
            st.success("Server API key active")
            override_key = st.text_input("Override API Key (optional)", value="", type="password")
            api_key = override_key.strip() or server_key
        else:
            api_key = st.text_input("Gemini API Key", value="", type="password").strip()
        st.divider()
        st.markdown("## Upload Source Material")
        study_uploads = st.file_uploader(
            "Study Material (PDF/TXT/MD)", type=["pdf", "txt", "md"], accept_multiple_files=True
        )
        pyq_uploads = st.file_uploader(
            "Previous Year Papers / PYQs (Optional)", type=["pdf", "txt", "md"], accept_multiple_files=True
        )
        if st.button("Load Uploaded Files", width="stretch", disabled=not (study_uploads or pyq_uploads)):
            for f in study_uploads or []:
                st.session_state["s3_study_chunks"].extend(_extract_chunks_from_upload(f, "study_material"))
            for f in pyq_uploads or []:
                st.session_state["s3_pyq_chunks"].extend(_extract_chunks_from_upload(f, "pyq"))
            st.success("Files loaded!")
            st.rerun()

        if st.button("Load Built-In Demo Notes + PYQ", width="stretch"):
            st.session_state["s3_study_chunks"] = list(DEMO_STUDY_CHUNKS)
            st.session_state["s3_pyq_chunks"] = list(DEMO_PYQ_CHUNKS)
            st.success("Demo Course Notes + PYQ loaded!")
            st.rerun()

        st.divider()
        st.metric("Study Chunks", len(st.session_state["s3_study_chunks"]))
        st.metric("PYQ Chunks", len(st.session_state["s3_pyq_chunks"]))

    generator = StandalonePaperGenerator(api_key=api_key, model=model)
    render_step3_ui(
        study_chunks=st.session_state["s3_study_chunks"],
        pyq_chunks=st.session_state["s3_pyq_chunks"],
        generator=generator,
    )


if __name__ == "__main__":
    main()
